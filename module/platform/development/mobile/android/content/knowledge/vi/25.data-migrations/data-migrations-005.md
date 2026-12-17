# Di chuyển bản nháp và hàng đợi lệnh cùng dữ liệu chính

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao nâng cấp cơ sở dữ liệu **Room** phải bảo toàn **bản ghi chính, bản nháp chưa hoàn tất và hàng đợi lệnh đồng bộ**, thay vì chỉ di chuyển bảng ghi chú.
2. Phân tích một phiên bản cơ sở dữ liệu cũ, thiết kế schema mới và lập **bản đồ chuyển đổi dữ liệu** rõ ràng cho cả ba nhóm bảng.
3. Viết một `Migration(1, 2)` của Room để đổi khóa ghi chú, thêm trạng thái cho bản nháp, bổ sung phiên bản payload của lệnh đồng bộ và bảo toàn các ID quan trọng.
4. Phân biệt lệnh **PENDING**, **SENDING** và **RECONCILE**; tránh gửi lặp một thao tác có thể đã được server xử lý trước khi ứng dụng nâng cấp.
5. Tích hợp migration với **Repository, ViewModel, Kotlin Flow, Jetpack Compose và WorkManager** trong ứng dụng hoạt động ngoại tuyến.
6. Viết **migration test** với schema phiên bản cũ, dữ liệu mẫu và kiểm tra cả nội dung lẫn bất biến sau nâng cấp.
7. Lập kế hoạch nâng cấp nhiều phiên bản, xử lý trường hợp schema không tương thích, không phá dữ liệu người dùng và có phương án phát hành an toàn.

## 1. Vấn đề: ghi chú còn nhưng công việc chưa gửi bị mất

Ứng dụng sổ tay Android xây bằng **Kotlin, Jetpack Compose, ViewModel, Room và WorkManager** có thể hoạt động offline. Người dùng không nhất thiết đợi mạng để sửa ghi chú.

Giả sử trước khi ứng dụng nâng cấp, thiết bị đang có ba nhóm dữ liệu:

- **Dữ liệu chính:** ghi chú số 42, đã có bản sao trong Room.
- **Bản nháp:** nội dung người dùng đang chỉnh sửa nhưng chưa xác nhận hoàn tất.
- **Hàng đợi lệnh (outbox):** lệnh cập nhật ghi chú đã lưu tại thiết bị, chờ gửi lên máy chủ khi có mạng.

Ứng dụng bản mới đổi schema Room để hỗ trợ nhiều tài khoản, trạng thái đồng bộ chi tiết và phiên bản định dạng lệnh.

Nếu migration chỉ đổi bảng `notes` mà xóa hoặc bỏ qua `note_drafts` và `outbox_commands`, người dùng có thể gặp tình huống:

- Ghi chú 42 vẫn hiển thị, nhưng **bản nháp chưa lưu** biến mất.
- Bản sửa ngoại tuyến đã nằm trong Room, nhưng **lệnh gửi lên server** không còn.
- Worker đọc payload theo định dạng mới trong khi queue còn **payload cũ**, rồi đánh dấu lỗi hoặc bỏ lệnh.
- Lệnh được gửi trước khi app nâng cấp có trạng thái `SENDING`; bản mới gửi lại mà không kiểm tra, làm thay đổi dữ liệu lần thứ hai.
- Dữ liệu của tài khoản A bị truy vấn nhầm khi người dùng chuyển sang B.

**Nguyên tắc bài học:** một lần nâng cấp dữ liệu thành công phải giữ **đồng thời nội dung, ngữ cảnh sở hữu, thứ tự/định danh lệnh và khả năng tiếp tục đồng bộ**. Việc SQLite mở được bảng mới chỉ là điều kiện kỹ thuật đầu tiên.

## 2. Ba nhóm dữ liệu phải được xem là một bài toán nhất quán

| Nhóm | Vai trò | Trường cần đặc biệt bảo toàn | Điều gì sẽ sai nếu bỏ qua? |
| --- | --- | --- | --- |
| `notes` | Ghi chú đã lưu tại thiết bị | Account, ID, nội dung, thời gian, trạng thái đồng bộ | Mất sửa đổi hoặc đọc sai tài khoản |
| `note_drafts` | Bản nhập chưa hoàn tất | Draft ID, nội dung, note liên quan (nếu có), thời gian sửa | Người dùng mất văn bản chưa xác nhận |
| `outbox_commands` | Danh sách thao tác cần đồng bộ | Command ID, account, note ID, payload, thứ tự, tình trạng gửi | Bỏ sót hoặc gửi trùng lệnh lên server |

Ba bảng này có **vòng đời khác nhau**:

- Ghi chú chính cần tồn tại lâu dài cho tới khi có thao tác xóa/lưu trữ theo nghiệp vụ.
- Bản nháp có thể bị hủy theo ý người dùng, nhưng **không nên mất chỉ vì ứng dụng đổi phiên bản**.
- Lệnh outbox chỉ được kết thúc sau khi chính sách đồng bộ xác nhận hoàn tất, hoặc khi người dùng/ứng dụng xử lý rõ ràng một lỗi vĩnh viễn.

Vì thế không có quy tắc đơn giản kiểu “bảng chính quan trọng, những bảng khác có thể tạo lại”.

### Một bất biến quan trọng

Nếu trước nâng cấp có một thao tác ghi chú ngoại tuyến **chưa được server xác nhận**, sau nâng cấp phải còn đủ thông tin để:

1. Xác định thao tác thuộc tài khoản nào.
2. Biết nó tác động đến ghi chú/bản nháp nào.
3. Giải mã payload theo định dạng đã lưu.
4. Phân biệt có thể gửi ngay hay phải đối soát.
5. Tránh xóa nội dung cục bộ trước khi được xác nhận.

## 3. Ví dụ xuyên suốt: từ schema v1 sang schema v2

Bài này dùng một ví dụ **giả định, tự chứa**, không phải schema thực tế của một dự án đang chạy.

### Schema v1

```text
notes
  noteId (PK)
  accountId
  title
  body
  updatedAtMillis
  syncPending (0/1)

note_drafts
  draftId (PK)
  accountId
  noteId (nullable)
  title
  body
  updatedAtMillis

outbox_commands
  commandId (PK)
  accountId
  noteId (nullable)
  commandType
  payloadJson
  createdAtMillis
  status: PENDING | SENDING | DONE | FAILED
```

Giả định v1 đã lưu `accountId` trên **cả ba bảng**, nhưng bảng `notes` dùng khóa chính đơn `noteId`. Điều này không phù hợp nếu nhiều tài khoản có cùng ID ghi chú. Phiên bản 2 sẽ dùng khóa kết hợp `(accountId, noteId)`.

### Dữ liệu trước nâng cấp

| Bảng | ID | Tài khoản | Nội dung hoặc thao tác | Trạng thái |
| --- | --- | --- | --- | --- |
| `notes` | note 42 | A | “Ôn Kotlin”, nội dung “Flow và Room” | `syncPending=1` |
| `note_drafts` | draft-17 | A | Bản nháp sửa note 42: “Ôn Kotlin nâng cao” | Bản nháp hiện hành |
| `outbox_commands` | cmd-7 | A | UPDATE note 42, payload JSON v1 | `SENDING` |
| `outbox_commands` | cmd-8 | A | TAG_ADD cho note 42, payload JSON v1 | `PENDING` |

**Hai lệnh `cmd-7` và `cmd-8` có thể phụ thuộc thứ tự.** Nếu server đã nhận lệnh `cmd-7` nhưng kết nối đứt trước khi client ghi trạng thái DONE, không thể tự giả định lệnh đó chưa chạy.

### Schema v2

```text
notes
  accountId + noteId (composite PK)
  title, body, updatedAtMillis
  syncState: SYNCED | PENDING | ...

note_drafts
  draftId (PK)
  accountId, noteId?, title, body, updatedAtMillis
  draftStatus: ACTIVE | ...

outbox_commands
  commandId (PK)
  accountId, noteId?, commandType, payloadJson
  payloadVersion
  createdAtMillis, status, attemptCount
```

Các thay đổi cần giữ dữ liệu:

- `notes.syncPending=1` chuyển thành `syncState='PENDING'`; `0` chuyển thành `'SYNCED'`.
- `notes` đổi khóa đơn thành khóa tổng hợp, không tạo ID mới tùy tiện.
- Mỗi draft giữ `draftId`, `accountId`, `noteId` và toàn bộ nội dung; thêm `draftStatus='ACTIVE'`.
- Mỗi outbox command giữ nguyên `commandId`, payload và thời điểm tạo; đặt `payloadVersion=1` vì đó là định dạng dữ liệu cũ.
- Lệnh cũ `SENDING` được chuyển thành `RECONCILE` — **cần đối soát**, không gửi lại ngay.
- Lệnh `PENDING` tiếp tục là `PENDING`; `DONE` và `FAILED` được giữ để xử lý theo chính sách.
- `attemptCount=0` là số đếm **kể từ schema v2** trong ví dụ, **không phải** tuyên bố lệnh chưa từng được thử ở v1.

### Sơ đồ chuyển đổi

```mermaid
flowchart LR
    subgraph Old["Room v1"]
      N1["notes<br/>syncPending 0/1"]
      D1["note_drafts<br/>chưa có draftStatus"]
      Q1["outbox_commands<br/>JSON cũ, SENDING/PENDING"]
    end
    subgraph New["Room v2"]
      N2["notes<br/>PK(accountId,noteId)<br/>syncState"]
      D2["note_drafts<br/>giữ toàn bộ bản nháp<br/>draftStatus=ACTIVE"]
      Q2["outbox_commands<br/>payloadVersion=1<br/>SENDING → RECONCILE"]
    end
    N1 --> N2
    D1 --> D2
    Q1 --> Q2
    New --> W["Worker mới đọc payload v1<br/>chỉ xử lý lệnh an toàn"]
```

**Cảnh báo:** sơ đồ không có bước “gọi API” trong lúc `Migration.migrate()`. Migration SQLite phải là thao tác cục bộ và kiểm soát được; không phụ thuộc mạng, không đợi đăng nhập và không khởi chạy WorkManager trong transaction.

## 4. Chốt bản đồ ánh xạ trước khi viết SQL

Bảng ánh xạ giúp code migration không bỏ sót dữ liệu.

| V1 | V2 | Quy tắc |
| --- | --- | --- |
| `notes.noteId` | `notes.noteId` | Giữ nguyên giá trị |
| `notes.accountId` | `notes.accountId` | Giữ nguyên, không gắn tài khoản hiện đang login |
| `notes.syncPending=0` | `notes.syncState='SYNCED'` | Chỉ khi giá trị cũ hợp lệ |
| `notes.syncPending=1` | `notes.syncState='PENDING'` | Giữ trạng thái chưa gửi |
| `note_drafts.draftId` | `note_drafts.draftId` | Giữ ID để tìm lại bản nháp |
| `note_drafts.title/body` | Cùng trường | Không xóa, cắt ngắn hay tự chuyển ngôn ngữ |
| Không có `draftStatus` | `note_drafts.draftStatus` | Đặt `'ACTIVE'` cho draft hiện có |
| `outbox_commands.commandId` | Cùng trường | Giữ nguyên; có thể là khóa idempotency |
| `outbox_commands.payloadJson` | Cùng trường | Giữ bytes/chuỗi JSON v1 |
| Không có `payloadVersion` | `payloadVersion` | Đặt `1` cho dữ liệu cũ |
| `status='SENDING'` | `status='RECONCILE'` | Chưa biết server đã xử lý hay chưa |
| `status='PENDING'` | Cùng giá trị | Tiếp tục chờ theo thứ tự/điều kiện |
| Không có `attemptCount` | `attemptCount` | Đặt 0, vì v1 không lưu số lần thử |
| `createdAtMillis` | Cùng trường | Giữ thứ tự FIFO theo nghiệp vụ |

### Đừng sửa chữa ngầm các giá trị không nhận diện

Nếu ở v1 có `syncPending=7` vì cơ sở dữ liệu bị lỗi, việc dùng `CASE ELSE 'SYNCED'` sẽ **đánh dấu nhầm là đã đồng bộ**. Ở migration thận trọng, hãy kiểm tra dữ liệu bất thường và có chiến lược an toàn: dùng trạng thái cần kiểm tra hoặc thất bại có kiểm soát, không tự đánh mất dấu vết pending.

Trong ví dụ thực thi ở phần sau, `syncPending` được giả định là **chỉ 0 hoặc 1** theo invariant v1. Nếu giả định này không được bảo đảm, cần bổ sung quy tắc xử lý và test trước khi phát hành.

## 5. Định nghĩa Entity v2 cho cả ba bảng

### 5.1. Bảng notes

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "updatedAtMillis"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: Long,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val syncState: String
)
```

`syncState` dùng String để minh họa migration SQL. Trong ứng dụng lớn, có thể dùng enum với `TypeConverter` được kiểm thử, nhưng converter phải ánh xạ **ổn định** với các giá trị đã lưu và không được thay ngữ nghĩa tùy tiện giữa các phiên bản.

### 5.2. Bảng note_drafts

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "note_drafts",
    indices = [
        Index(value = ["accountId", "noteId"])
    ]
)
data class NoteDraftEntity(
    @PrimaryKey val draftId: String,
    val accountId: String,
    val noteId: Long?,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val draftStatus: String
)
```

`noteId` được phép null vì bản nháp cho một ghi chú mới có thể **chưa có ID từ server**. Không xóa bản nháp có `noteId=null` chỉ vì không tìm thấy ghi chú chính.

### 5.3. Bảng outbox_commands

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "outbox_commands",
    indices = [
        Index(value = ["accountId", "status", "createdAtMillis"])
    ]
)
data class OutboxCommandEntity(
    @PrimaryKey val commandId: String,
    val accountId: String,
    val noteId: Long?,
    val commandType: String,
    val payloadJson: String,
    val payloadVersion: Int,
    val createdAtMillis: Long,
    val status: String,
    val attemptCount: Int
)
```

Dữ liệu outbox không chỉ có thao tác UPDATE. Một lệnh CREATE có thể có `noteId=null` trước khi server cấp ID; payload/commandId phải đủ để định danh một thao tác cũ và đối soát với server.

### Vì sao không khai báo foreign key đơn giản từ mọi draft/command đến notes?

Trong dữ liệu ngoại tuyến, có thể có:

- Bản nháp tạo ghi chú mới **chưa có hàng notes chính thức**.
- Lệnh CREATE chưa được server xác nhận, chưa biết remote ID.
- Lệnh DELETE còn trong outbox trong khi ghi chú đã bị ẩn/xóa cục bộ.
- Một bản ghi thuộc tài khoản khác có cùng noteId.

Nếu thêm `FOREIGN KEY(noteId) REFERENCES notes(noteId)` một cách đơn giản, schema có thể từ chối dữ liệu hợp lệ hoặc ghép sai tài khoản. Bài minh họa **chưa tạo foreign key giữa ba bảng**, và sẽ kiểm tra liên kết ở tầng nghiệp vụ.

Trong sản phẩm thật, nên thiết kế **local stable ID** và khóa ngoại tổng hợp hoặc ràng buộc phù hợp với chính sách tạo/xóa; đó là một thay đổi schema khác cần migration và test riêng.

## 6. Khai báo database v2 và đường migration rõ ràng

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        NoteDraftEntity::class,
        OutboxCommandEntity::class
    ],
    version = 2,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun draftDao(): NoteDraftDao
    abstract fun outboxDao(): OutboxDao
}
```

Ở đây `NoteDao`, `NoteDraftDao` và `OutboxDao` là các interface DAO do ứng dụng khai báo; ví dụ về truy vấn sẽ xuất hiện ở các phần sau. Để biên dịch dự án hoàn chỉnh, cần khai báo chúng, dependency Room và processor KSP/KAPT tương ứng.

**Vì sao bật exportSchema?** Room xuất schema JSON theo từng version để so sánh và kiểm thử migration. Trong ví dụ, **schema v1 đã phải được xuất từ bản v1 trước đây**; một dự án chỉ bắt đầu ở v2 không thể tự tái tạo chính xác schema lịch sử bằng cách đoán.

### Không sử dụng fallback phá hủy dữ liệu người dùng

Sai cho một ứng dụng có nháp và outbox:

```kotlin
// Không dùng bừa bãi trong ứng dụng thật:
Room.databaseBuilder(context, NotebookDatabase::class.java, "notebook.db")
    .fallbackToDestructiveMigration()
    .build()
```

Fallback phá hủy có thể **xóa dữ liệu cục bộ** khi không tìm thấy đường migration. Người dùng sẽ mất bản nháp và thao tác chưa đồng bộ dù giao diện sau nâng cấp có thể vẫn khởi động bình thường.

Với hệ thống ghi chú offline-first, thiếu migration là **lỗi cần phát hiện trước khi phát hành** hoặc được xử lý qua một quy trình phục hồi có kiểm soát, không phải lý do để mặc định xóa database.

## 7. Migration v1 → v2: tạo bảng mới và sao chép đầy đủ

Vì bảng notes đổi **primary key**, chỉ dùng `ALTER TABLE ... ADD COLUMN` không đủ. Ta cần tạo bảng v2 mới, sao chép và biến đổi dữ liệu, rồi thay bảng.

Room hỗ trợ migration thủ công thông qua `Migration`. Mẫu dưới sử dụng API cổ điển `SupportSQLiteDatabase` của Room/AndroidX SQLite.

```kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        // 1. Bảng ghi chú chính.
        db.execSQL(
            """
            CREATE TABLE notes_new (
                accountId TEXT NOT NULL,
                noteId INTEGER NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                updatedAtMillis INTEGER NOT NULL,
                syncState TEXT NOT NULL,
                PRIMARY KEY(accountId, noteId)
            )
            """.trimIndent()
        )

        db.execSQL(
            """
            INSERT INTO notes_new (
                accountId, noteId, title, body,
                updatedAtMillis, syncState
            )
            SELECT
                accountId, noteId, title, body,
                updatedAtMillis,
                CASE
                    WHEN syncPending = 1 THEN 'PENDING'
                    WHEN syncPending = 0 THEN 'SYNCED'
                    ELSE 'PENDING'
                END
            FROM notes
            """.trimIndent()
        )

        db.execSQL("DROP TABLE notes")
        db.execSQL("ALTER TABLE notes_new RENAME TO notes")
        db.execSQL(
            """
            CREATE INDEX index_notes_accountId_updatedAtMillis
            ON notes(accountId, updatedAtMillis)
            """.trimIndent()
        )

        // 2. Bản nháp chưa hoàn tất.
        db.execSQL(
            """
            CREATE TABLE note_drafts_new (
                draftId TEXT NOT NULL PRIMARY KEY,
                accountId TEXT NOT NULL,
                noteId INTEGER,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                updatedAtMillis INTEGER NOT NULL,
                draftStatus TEXT NOT NULL
            )
            """.trimIndent()
        )

        db.execSQL(
            """
            INSERT INTO note_drafts_new (
                draftId, accountId, noteId, title,
                body, updatedAtMillis, draftStatus
            )
            SELECT
                draftId, accountId, noteId, title,
                body, updatedAtMillis, 'ACTIVE'
            FROM note_drafts
            """.trimIndent()
        )

        db.execSQL("DROP TABLE note_drafts")
        db.execSQL(
            "ALTER TABLE note_drafts_new RENAME TO note_drafts"
        )
        db.execSQL(
            """
            CREATE INDEX index_note_drafts_accountId_noteId
            ON note_drafts(accountId, noteId)
            """.trimIndent()
        )

        // 3. Hàng đợi lệnh: giữ nguyên commandId và JSON cũ.
        db.execSQL(
            """
            CREATE TABLE outbox_commands_new (
                commandId TEXT NOT NULL PRIMARY KEY,
                accountId TEXT NOT NULL,
                noteId INTEGER,
                commandType TEXT NOT NULL,
                payloadJson TEXT NOT NULL,
                payloadVersion INTEGER NOT NULL,
                createdAtMillis INTEGER NOT NULL,
                status TEXT NOT NULL,
                attemptCount INTEGER NOT NULL
            )
            """.trimIndent()
        )

        db.execSQL(
            """
            INSERT INTO outbox_commands_new (
                commandId, accountId, noteId, commandType,
                payloadJson, payloadVersion, createdAtMillis,
                status, attemptCount
            )
            SELECT
                commandId, accountId, noteId, commandType,
                payloadJson, 1, createdAtMillis,
                CASE
                    WHEN status = 'SENDING' THEN 'RECONCILE'
                    WHEN status IN ('PENDING', 'DONE', 'FAILED')
                        THEN status
                    ELSE 'RECONCILE'
                END,
                0
            FROM outbox_commands
            """.trimIndent()
        )

        db.execSQL("DROP TABLE outbox_commands")
        db.execSQL(
            "ALTER TABLE outbox_commands_new RENAME TO outbox_commands"
        )
        db.execSQL(
            """
            CREATE INDEX index_outbox_commands_accountId_status_createdAtMillis
            ON outbox_commands(accountId, status, createdAtMillis)
            """.trimIndent()
        )
    }
}
```

### Những điều migration đã làm

- Thay **cả ba bảng**, không chỉ bảng ghi chú chính.
- Giữ nguyên `accountId`, ID, tiêu đề, nội dung, timestamp và JSON cũ.
- Tạo đúng các index mà Entity v2 đã khai báo.
- Tránh tạo `AUTOINCREMENT` hoặc tự cấp `noteId` mới trong quá trình chuyển đổi.
- Chuyển trạng thái lệnh đang gửi sang `RECONCILE` để tránh Worker mới gửi lại ngay.
- Mã hóa `payloadVersion=1` để Worker mới vẫn biết cách đọc lệnh cũ.
- Giữ cả lệnh `DONE`/`FAILED` thay vì tự dọn chúng trong migration.

### Các giả định bắt buộc

Đoạn code chỉ đúng nếu schema **v1 thực tế** có chính xác những bảng/cột và kiểu được mô tả ở mục 3. Không dùng đoạn này với database khác tên trường hoặc ràng buộc nếu chưa sửa cho khớp.

Các giá trị `syncPending` khác 0/1 được chuyển thành `PENDING` theo lựa chọn **thận trọng không đánh dấu nhầm là SYNCED**. Tuy nhiên nếu dữ liệu v1 có giá trị lạ, cần test và chính sách xử lý dữ liệu bẩn, không chỉ dựa vào trường hợp mặc định.

Các câu `DROP TABLE` là một phần của cách **sao chép-bảng** trong migration đã được thiết kế và kiểm thử. Không chạy những câu này riêng lẻ trên dữ liệu thật. Đặc biệt, nếu v1 có **trigger, view, foreign key hoặc index khác** chưa liệt kê ở ví dụ, phải đưa chúng vào kế hoạch chuyển đổi; không được bỏ qua.

### Về transaction

Trong đường nâng cấp schema tiêu chuẩn qua Room/SQLiteOpenHelper, migration được thực hiện trong quá trình nâng cấp database có kiểm soát transaction. Không tự chèn `BEGIN TRANSACTION` tùy tiện bên trong `migrate()` để tạo transaction lồng nhau.

Phải **kiểm thử trường hợp lỗi giữa các bước** và xác nhận dữ liệu v1 không bị để ở trạng thái nửa chuyển đổi. Transaction SQLite không bao trùm file ảnh/tài liệu ngoài database hoặc lời gọi server; vì thế **không làm I/O mạng, không xóa file ngoài, không enqueue worker** trong migration.

## 8. Đăng ký migration khi mở database

```kotlin
import android.content.Context
import androidx.room.Room

fun createNotebookDatabase(
    context: Context
): NotebookDatabase =
    Room.databaseBuilder(
        context.applicationContext,
        NotebookDatabase::class.java,
        "notebook.db"
    )
        .addMigrations(MIGRATION_1_2)
        .build()
```

**Cách sử dụng đúng:** tạo database theo app scope qua dependency injection hoặc provider được quản lý. Không tạo mới `Room.databaseBuilder()` trong mỗi composable, mỗi hàng `LazyColumn` hay mỗi lần WorkManager chạy một dòng lệnh.

Khi một thiết bị có database version 1 mở app version 2, Room cần tìm đường đi từ 1 đến 2. Nếu không có migration hợp lệ, mở database có thể thất bại. Nếu dùng destructive fallback, dữ liệu có nguy cơ bị xóa, nên bài này cố ý **không bật fallback phá hủy**.

### Kiểm tra schema Room sau migration

Room có cơ chế kiểm tra schema khi mở database đã migrate. Các điểm dễ gây mismatch:

- `NOT NULL` trong SQL không khớp với nullability của Entity.
- Tên bảng/tên cột hoặc loại dữ liệu khác nhau.
- Index khai báo trong `@Entity(indices=...)` nhưng không tạo lại trong SQL.
- `PRIMARY KEY` chưa khớp khóa đơn/khóa kết hợp.
- Default value hoặc foreign key ở schema thật chưa được tái tạo.

Một bài test chỉ thấy `migrate()` không ném exception **chưa đủ**. Phải dùng schema validation và truy vấn kiểm tra dữ liệu sau nâng cấp.

## 9. Kiểm tra bất biến dữ liệu trước và sau migration

Bản đồ chuyển đổi cần đi kèm các phép kiểm tra có thể tự động hóa.

| Bất biến | Trước (v1) | Sau (v2) | Nếu sai |
| --- | --- | --- | --- |
| Số bản ghi notes | `COUNT(notes)` | Bằng trước | Có thể mất/nhân đôi ghi chú |
| Số bản nháp | `COUNT(note_drafts)` | Bằng trước | Mất văn bản chưa hoàn tất |
| Số lệnh outbox | `COUNT(outbox_commands)` | Bằng trước | Bỏ sót hoặc tạo lệnh |
| Note A/42 | ID và nội dung ban đầu | Vẫn đọc được bằng (A,42) | Mất hoặc lộ dữ liệu |
| Draft draft-17 | Tiêu đề/body chưa hoàn tất | Nội dung nguyên vẹn, ACTIVE | Mất bản nháp |
| Command cmd-7 | ID/payload v1, SENDING | ID/payload v1, RECONCILE | Có nguy cơ gửi trùng |
| Command cmd-8 | ID/payload v1, PENDING | ID/payload v1, PENDING | Mất thao tác chờ |
| Account | A/B ban đầu | Không đổi | Có thể đọc/sync sai người dùng |
| createdAtMillis | Thứ tự cũ | Giữ timestamp | Lệnh xử lý sai thứ tự |
| payloadVersion | V1 chưa có | 1 | Worker không biết codec đúng |

### Vì sao chỉ kiểm COUNT chưa đủ?

Hai bảng đều có hai hàng nhưng nội dung có thể đã bị tráo:

```text
Trước: cmd-7 → UPDATE note 42
       cmd-8 → TAG_ADD note 42

Sau:   cmd-7 → TAG_ADD note 42
       cmd-8 → UPDATE note 42
```

`COUNT(*)` vẫn bằng 2, nhưng **ngữ nghĩa queue đã sai**. Test cần kiểm **commandId → accountId, noteId, commandType, payloadJson, createdAtMillis, status** theo từng hàng.

Với bản nháp, không chỉ kiểm `draftId` còn tồn tại; phải xác minh **title, body và liên kết tới ghi chú** không bị cắt ngắn hoặc lẫn tài khoản.

## 10. SQL kiểm tra nhanh sau khi nâng cấp

Có thể dùng các truy vấn này trong bài test hoặc công cụ kiểm tra cục bộ cho bản sao database:

```sql
-- Số lượng cả ba nhóm dữ liệu:
SELECT COUNT(*) FROM notes;
SELECT COUNT(*) FROM note_drafts;
SELECT COUNT(*) FROM outbox_commands;

-- Đọc ghi chú cần giữ:
SELECT accountId, noteId, title, body, syncState
FROM notes
WHERE accountId = 'A' AND noteId = 42;

-- Đọc bản nháp chưa hoàn tất:
SELECT draftId, accountId, noteId, title, body, draftStatus
FROM note_drafts
WHERE draftId = 'draft-17';

-- Kiểm lệnh từng ID:
SELECT commandId, accountId, noteId, commandType,
       payloadJson, payloadVersion, createdAtMillis, status
FROM outbox_commands
WHERE commandId IN ('cmd-7', 'cmd-8')
ORDER BY createdAtMillis, commandId;

-- Kiểm trạng thái chưa được biết cách xử lý:
SELECT status, COUNT(*) FROM outbox_commands
GROUP BY status;
```

Trong thực tế, nếu có foreign key, chạy `PRAGMA foreign_key_check` trên bản nâng cấp để kiểm tra vi phạm. Với ví dụ này chưa khai báo foreign key giữa ba bảng, nên cần **kiểm tra liên kết logic** riêng thay vì hiểu việc `foreign_key_check` không trả kết quả là mọi reference đều hợp lệ.

Không ghi dữ liệu nhạy cảm từ cơ sở dữ liệu thực ra log công khai chỉ để chứng minh migration đúng; dùng dữ liệu giả trong bài test.

## 11. Payload outbox: chuyển schema không đồng nghĩa đổi định dạng JSON

`outbox_commands.payloadJson` là dữ liệu nghiệp vụ được lưu bền vững. Ví dụ lệnh UPDATE v1:

```json
{
  "noteId": 42,
  "title": "Ôn Kotlin",
  "body": "Flow và Room"
}
```

Ở ứng dụng v2, API có thể yêu cầu thêm `baseRevision` hoặc `operationId`. Nếu migration giữ nguyên payload cũ nhưng Worker v2 **chỉ biết parse JSON v2**, lệnh cũ vẫn bị kẹt.

Một hướng hợp lệ là **version hóa payload**:

```kotlin
sealed interface DecodedCommand {
    data class UpdateNoteV1(
        val noteId: Long,
        val title: String,
        val body: String
    ) : DecodedCommand

    data class UnsupportedVersion(
        val version: Int
    ) : DecodedCommand
}
```

Ý tưởng giải mã:

```kotlin
fun decodeCommand(
    command: OutboxCommandEntity,
    decoderV1: (String) -> DecodedCommand.UpdateNoteV1
): DecodedCommand =
    when (command.payloadVersion) {
        1 -> decoderV1(command.payloadJson)
        else -> DecodedCommand.UnsupportedVersion(
            command.payloadVersion
        )
    }
```

Trong ví dụ trên, `decoderV1` là **hàm giải mã được đưa vào**; mã chưa triển khai parser JSON, chưa xác thực payload hoặc hỗ trợ các `commandType` khác. Ứng dụng thật phải kết hợp **version + commandType**, bắt lỗi decode, xác minh account/note và tạo request server theo hợp đồng.

**Không dùng `String.replace()` để “nâng cấp JSON” tùy tiện**, vì cùng một từ có thể xuất hiện trong nội dung người dùng. Nếu buộc phải đổi định dạng payload ngay trong migration, phải parse theo schema cũ, chuyển đổi đầy đủ, giữ ID/idempotency key và kiểm thử dữ liệu biên.

## 12. Lệnh SENDING sau khi nâng cấp: đối soát trước khi gửi lại

Một lệnh có thể ở trạng thái `SENDING` vì ứng dụng đã gửi request đi nhưng chưa ghi lại kết quả. Ví dụ:

```text
T1: Room ghi cmd-7 = SENDING
T2: Worker gửi UPDATE /v1/notes/42
T3: Server xử lý thành công
T4: Mất kết nối trước khi Android nhận response
T5: Người dùng cập nhật ứng dụng lên v2
```

Ở thời điểm T5, Room vẫn ghi `SENDING`, nhưng **không thể biết chắc server đã xử lý hay chưa**.

Nếu migration đổi thẳng thành `PENDING` và Worker mới gửi lại, một thao tác không idempotent có thể gây tác dụng lặp. Vì vậy ví dụ chuyển thành `RECONCILE`.

| Status v2 | Ý nghĩa | Worker có được gửi ngay? |
| --- | --- | --- |
| `PENDING` | Đã xếp hàng, chưa có dấu hiệu đang gửi | Có thể, sau khi kiểm tra account, thứ tự và payload |
| `RECONCILE` | Trạng thái gửi trước đây không chắc chắn | **Không tự gửi lại** nếu chưa có cơ chế idempotency/đối soát |
| `DONE` | Đã được xác nhận hoàn tất theo trạng thái cũ | Không gửi lại |
| `FAILED` | Lỗi theo chính sách cũ | Không retry vô hạn; cần đọc nguyên nhân |
| Trạng thái lạ | Dữ liệu cần rà soát | Không tự gửi; xử lý an toàn |

**Một chiến lược đối soát:** nếu backend hỗ trợ khóa `Idempotency-Key` và truy vấn trạng thái thao tác theo `commandId`, client có thể xác nhận lệnh cũ đã được xử lý hay chưa. Nếu backend không hỗ trợ, cần quy trình theo nghiệp vụ: kiểm tra revision/tình trạng server, tránh tự động nhân đôi tác dụng.

**Quan trọng:** `commandId` giữ nguyên **chỉ giúp ích** nếu server thực sự có cơ chế idempotency hoặc tra cứu kết quả theo khóa đó. Không thể đạt “exactly once” chỉ bằng lưu ID trong Room.

## 13. DAO v2: không để Worker bỏ qua lệnh cần đối soát

Sau migration, bản ghi `cmd-7` có `status='RECONCILE'`, còn `cmd-8` có `status='PENDING'`. Nếu Worker chỉ truy vấn tất cả các hàng PENDING rồi gửi ngay `cmd-8`, thứ tự thao tác đối với ghi chú 42 có thể bị đảo.

Ví dụ, lệnh `cmd-8` thêm một thẻ cho ghi chú, nhưng lệnh `cmd-7` cập nhật nội dung hoặc revision của ghi chú đó chưa được đối soát. Tùy hợp đồng server, gửi `cmd-8` trước có thể tạo xung đột hoặc trạng thái sai.

### Cách đơn giản: chặn cả queue của tài khoản khi còn RECONCILE

Đây là lựa chọn **bảo thủ để bảo toàn thứ tự** trong một ứng dụng sổ tay nhỏ:

```kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface OutboxDao {

    @Query(
        """
        SELECT * FROM outbox_commands
        WHERE accountId = :accountId
          AND status = 'PENDING'
          AND NOT EXISTS (
              SELECT 1
              FROM outbox_commands
              WHERE accountId = :accountId
                AND status = 'RECONCILE'
          )
        ORDER BY createdAtMillis ASC, commandId ASC
        LIMIT :limit
        """
    )
    suspend fun nextReadyCommands(
        accountId: String,
        limit: Int
    ): List<OutboxCommandEntity>

    @Query(
        """
        UPDATE outbox_commands
        SET status = 'SENDING',
            attemptCount = attemptCount + 1
        WHERE accountId = :accountId
          AND commandId = :commandId
          AND status = 'PENDING'
        """
    )
    suspend fun claimPending(
        accountId: String,
        commandId: String
    ): Int

    @Query(
        """
        SELECT * FROM outbox_commands
        WHERE accountId = :accountId
          AND status = 'RECONCILE'
        ORDER BY createdAtMillis, commandId
        """
    )
    suspend fun commandsToReconcile(
        accountId: String
    ): List<OutboxCommandEntity>
}
```

**Đọc logic:**

- `nextReadyCommands` chỉ trả lệnh PENDING nếu **không có bất kỳ lệnh RECONCILE nào** của cùng account. Cách này có thể làm những lệnh không phụ thuộc bị chờ lâu, nhưng tránh bỏ qua lệnh chưa rõ kết quả.
- `ORDER BY createdAtMillis, commandId` xác định thứ tự ổn định khi timestamp trùng nhau.
- `claimPending()` chỉ đổi trạng thái nếu hàng còn PENDING. Kết quả 1 nghĩa là nhận claim; 0 nghĩa là không còn phù hợp.
- `commandsToReconcile` phục vụ bước hỏi server/đối soát trước khi tiếp tục queue.

**Đây chưa phải một outbox processor hoàn chỉnh**: truy vấn chọn và claim ở hai lời gọi riêng có khoảng thời gian tranh chấp. Hệ thống cần đưa việc chọn–claim vào một transaction phù hợp hoặc sử dụng cơ chế claim nguyên tử có kiểm soát; còn cần chính sách exclusive worker cho mỗi tài khoản.

Một kiến trúc lớn hơn có thể xử lý queue song song theo từng note/aggregate nếu xác định được quan hệ phụ thuộc. Nhưng không được đánh đổi thứ tự nghiệp vụ chỉ để làm queue chạy nhanh hơn.

### Khi lệnh mới chuyển sang SENDING rồi app chết

Ở runtime v2, nếu Worker đã claim một lệnh rồi ứng dụng bị kết thúc, hàng vẫn có thể là `SENDING`. Migration chỉ chuyển **các hàng SENDING từ v1 sang v2 một lần**. Sau đó, recovery ở v2 cũng phải có chính sách nhận diện lệnh gửi dở và chuyển sang **RECONCILE** khi xác định không còn Worker hợp lệ sở hữu lệnh.

Không đổi mọi hàng SENDING ngay khi bất kỳ màn hình mở: có thể một Worker khác đang chạy. Ứng dụng thực tế nên có **lease/attempt ID/lastAttemptAtMillis** cùng quy tắc claim/recovery hoặc unique work và kiểm soát tiến trình phù hợp. Những trường đó là phần mở rộng schema tiếp theo, không có sẵn trong Entity v2 minh họa.

## 14. Bản nháp sau nâng cấp: mở lại đúng màn hình và đúng tài khoản

Bản nháp `draft-17` đã được giữ nguyên. Khi người dùng mở màn sửa ghi chú của A, Repository có thể quan sát draft theo ID:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDraftDao {

    @Query(
        """
        SELECT * FROM note_drafts
        WHERE accountId = :accountId
          AND draftId = :draftId
          AND draftStatus = 'ACTIVE'
        LIMIT 1
        """
    )
    fun observeActiveDraft(
        accountId: String,
        draftId: String
    ): Flow<NoteDraftEntity?>

    @Query(
        """
        SELECT * FROM note_drafts
        WHERE accountId = :accountId
          AND draftStatus = 'ACTIVE'
        ORDER BY updatedAtMillis DESC, draftId
        """
    )
    fun observeDrafts(accountId: String): Flow<List<NoteDraftEntity>>
}
```

Ở màn sửa, ViewModel đọc dữ liệu từ Repository/Room và phát lại UI state:

```kotlin
sealed interface DraftUiState {
    data object Loading : DraftUiState
    data object NotFound : DraftUiState

    data class Editing(
        val draftId: String,
        val title: String,
        val body: String
    ) : DraftUiState
}
```

Điểm cần tránh:

- **Không** tự mở bản nháp tài khoản A nếu người dùng đang đăng nhập B.
- **Không** coi `noteId=null` là lỗi migration; đó có thể là nháp ghi chú mới.
- **Không** tự đánh dấu nháp đã gửi lên server chỉ vì app đổi version.
- **Không** xóa nháp khi WorkManager xử lý một lệnh thành công nếu nháp đó còn là dữ liệu người dùng đang sửa.
- **Không** tự hợp nhất nội dung draft vào `notes` nếu người dùng chưa xác nhận lưu hoặc chính sách sản phẩm chưa quy định.

### Bản nháp và dữ liệu chính có thể khác nhau

Sau migration:

```text
notes (A, 42): "Ôn Kotlin"
note_drafts draft-17: "Ôn Kotlin nâng cao"
```

Điều đó **không phải lỗi**. Đây là hai trạng thái có ý nghĩa khác nhau: bản ghi chính đã lưu và bản nháp đang chỉnh sửa. Migration không nên tự chọn bản nào “đúng hơn” nếu không có thông tin nghiệp vụ.

## 15. Kết nối Room Flow với ViewModel và Jetpack Compose

Sau khi Room mở database v2 thành công, ViewModel có thể quan sát ghi chú và bản nháp qua Repository như trước. UI không cần biết mỗi hàng vừa được di chuyển từ v1.

```mermaid
flowchart TB
    DB["Room v2: notes + drafts + outbox"]
    DB --> R["Repository: observe notes/drafts"]
    R --> VM["ViewModel: StateFlow"]
    VM --> UI["Compose: collectAsStateWithLifecycle"]
    DB --> OUT["Outbox processor"]
    OUT --> WM["WorkManager khi có mạng"]
    WM --> API["Backend"]
    API --> WM
    WM --> DB
```

Ví dụ tầng Repository:

```kotlin
import kotlinx.coroutines.flow.Flow

interface DraftRepository {
    fun observeDraft(
        accountId: String,
        draftId: String
    ): Flow<NoteDraftEntity?>
}
```

ViewModel chuyển Flow thành UI state:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

class DraftViewModel(
    repository: DraftRepository,
    accountId: String,
    draftId: String
) : ViewModel() {

    val uiState: StateFlow<DraftUiState> =
        repository.observeDraft(accountId, draftId)
            .map { draft ->
                if (draft == null) {
                    DraftUiState.NotFound
                } else {
                    DraftUiState.Editing(
                        draftId = draft.draftId,
                        title = draft.title,
                        body = draft.body
                    )
                }
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = DraftUiState.Loading
            )
}
```

Trong Compose:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun DraftRoute(viewModel: DraftViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        DraftUiState.Loading -> Text("Đang mở bản nháp...")
        DraftUiState.NotFound -> Text("Không tìm thấy bản nháp.")

        is DraftUiState.Editing -> {
            Text(current.title)
            Text(current.body)
        }
    }
}
```

Ví dụ giao diện chỉ **đọc** bản nháp, chưa có biểu mẫu sửa. Ở màn hình thật, trạng thái nhập tạm thời phải được hoist và ghi trở lại Room theo chính sách autosave phù hợp. Không copy toàn bộ Entity sang `remember` rồi bỏ qua lần cập nhật tiếp theo từ Room.

**Lưu ý:** ViewModel có constructor tham số, vì thế dự án cần factory hoặc dependency injection (Hilt/Koin hoặc factory thích hợp) để tạo và scope đúng theo destination/graph. Chuỗi thông báo phải chuyển sang resource khi phát hành.

### Không hiển thị migration như một trạng thái “đồng bộ xong”

Khi app mở database lần đầu sau nâng cấp, Room có thể phải chạy migration trước khi DAO đọc. UI có thể hiển thị splash/loading trong lúc khởi tạo, nhưng việc **schema migration thành công** không có nghĩa đã kết nối Internet hay đã gửi xong outbox.

- **Database migrated**: dữ liệu local đã được chuyển sang schema mới.
- **Local note saved**: thao tác đã commit vào Room.
- **Server synchronized**: backend đã xác nhận, Repository cập nhật trạng thái.
- **Conflict needs attention**: một lệnh hoặc bản ghi chưa thể tự đối soát.

Đây là bốn khái niệm khác nhau, không nên gộp thành một dấu tích xanh.

## 16. WorkManager phải được thiết kế cho dữ liệu cũ còn tồn tại

Một Worker phiên bản mới có thể được hệ thống khởi chạy sau khi người dùng cập nhật ứng dụng. Worker phải dùng cùng `NotebookDatabase` với migration `1→2` đã đăng ký. Trong quá trình mở database, Room thực hiện migration cần thiết **trước khi DAO xử lý dữ liệu**.

### Quy tắc xử lý queue sau nâng cấp

1. Đọc tài khoản sở hữu command, không lấy tài khoản mới đang đăng nhập rồi gán cho lệnh cũ.
2. Đảm bảo có đường giải mã `payloadVersion=1`.
3. Đối soát `RECONCILE` trước khi gửi lệnh phụ thuộc phía sau.
4. Chỉ claim/gửi `PENDING` khi quy tắc thứ tự và quyền xác thực cho phép.
5. Gửi đúng idempotency key và phiên bản API nếu contract yêu cầu.
6. Khi server xác nhận thành công, cập nhật Room **theo accountId và commandId**; không xóa bản ghi từ một tài khoản khác.
7. Khi server trả 409/412, giữ dữ liệu chưa gửi, đánh dấu conflict để người dùng xử lý.
8. Khi 429/503/mất mạng, backoff/retry có giới hạn và giữ command trong storage.
9. Không dùng `Result.success()` chỉ vì Worker khởi chạy được; cần xác nhận tiến độ theo hợp đồng công việc.
10. Không xóa outbox toàn bộ khi login token hết hạn.

### Hàng đợi lệnh và dữ liệu chính phải được commit nhất quán

Khi người dùng sửa ghi chú ngoại tuyến, một thao tác nghiệp vụ có thể cần:

- Cập nhật bảng `notes` với `syncState='PENDING'`.
- Tạo lệnh outbox tương ứng.
- Có thể cập nhật hoặc giữ bản nháp theo chính sách đã xác nhận.

Nếu các thay đổi này là **một nghiệp vụ nguyên tử**, dùng transaction khi ghi:

```kotlin
import androidx.room.withTransaction

suspend fun saveNoteAndQueue(
    database: NotebookDatabase,
    note: NoteEntity,
    command: OutboxCommandEntity
) {
    require(note.accountId == command.accountId)

    database.withTransaction {
        database.noteDao().upsert(note)
        database.outboxDao().insert(command)
    }
}
```

Để snippet biên dịch, DAO cần khai báo ví dụ:

```kotlin
@Dao
interface NoteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(command: OutboxCommandEntity)
}
```

Các khai báo DAO này chỉ mô tả phương thức phục vụ ví dụ ghi; **không phải khai báo bổ sung đồng thời với interface OutboxDao khác ở mục 13**. Trong dự án thật hãy **gộp các phương thức vào cùng một interface**, không khai báo trùng tên `OutboxDao`. Cần các import `androidx.room.Dao`, `androidx.room.Upsert`, `androidx.room.Insert` và `androidx.room.OnConflictStrategy`.

**Điểm mấu chốt:** nếu ghi note thành công nhưng insert command thất bại, transaction phải rollback cả hai. Nếu không, UI có thể hiển thị “đã lưu và chờ đồng bộ” nhưng outbox không có lệnh để gửi.

### Ghi transaction không chứa request mạng

Không làm:

```kotlin
database.withTransaction {
    // Không chờ gọi API mạng lâu ở đây:
    // val result = api.updateNote(...)
    // ...
}
```

Thay vào đó commit dữ liệu cục bộ và lệnh outbox nhanh, rồi để WorkManager gửi sau. Database transaction cần nhỏ, có thể kiểm thử, không phụ thuộc điều kiện mạng.

### WorkManager không phải bảng outbox

WorkManager có database/scheduler nội bộ cho **yêu cầu chạy công việc**. Bảng `outbox_commands` của ứng dụng chứa **thao tác nghiệp vụ chưa đồng bộ**. Nâng schema app Room không đồng nghĩa tự nâng nội dung bảng WorkManager, và cũng không nên xóa các work request hiện có để “làm sạch” migration.

Có thể dùng **unique work theo tài khoản** để giảm Worker trùng, nhưng vẫn cần idempotency và kiểm soát claim vì công việc có thể khởi chạy lại sau crash/retry.

## 17. Xử lý lệnh và payload không còn được hỗ trợ

Giả sử Worker v2 nhận lệnh từ v1:

```text
commandId: cmd-7
commandType: UPDATE
payloadVersion: 1
payloadJson: {"noteId":42,"title":"Ôn Kotlin"}
status: RECONCILE
```

Cần phân biệt ba việc:

**Giải mã:** đọc được nội dung `payloadVersion=1` mà không làm mất trường.

**Đối soát:** xác định server đã xử lý `cmd-7` chưa hoặc có thể gửi lại an toàn theo idempotency contract không.

**Thực thi:** chỉ gửi lệnh khi có đủ quyền và thỏa điều kiện thứ tự/revision, sau đó ghi trạng thái thành công vào Room.

Nếu một định dạng v1 **không thể đọc** ở mã v2, không nên:

- Bỏ hàng vì “không hỗ trợ”.
- Thay payload trống rồi cho worker chạy.
- Đánh dấu DONE dù server chưa xác nhận.
- Chuyển toàn bộ queue thành PENDING và hy vọng server sẽ chấp nhận.

Thay vào đó, cần **migrate payload có kiểm chứng** hoặc giữ logic đọc v1. Trạng thái không hỗ trợ nên được ghi nhận, có cách phục hồi theo nghiệp vụ và không để hệ thống retry không giới hạn.

### Có nên mã hóa toàn bộ payload thành JSON string dài hạn?

Có thể phù hợp với một outbox versioned, nhưng cần chú ý:

- Schema version và `commandType` phải được lưu độc lập để chọn decoder.
- Phải giới hạn kích thước payload; hình ảnh/dữ liệu lớn nên dùng file nội bộ có ID ổn định.
- Payload có dữ liệu nhạy cảm phải được bảo vệ theo chính sách lưu trữ ứng dụng.
- Nếu mã hóa/encryption key thay đổi, migration phải tính đến khả năng đọc dữ liệu cũ.
- Với lệnh liên quan đến file, không xóa file cũ trước khi queue được cập nhật và server xác nhận.

## 18. Kiểm thử migration bằng MigrationTestHelper

**Migration test không chỉ kiểm tra câu SQL chạy được.** Nó cần bắt đầu từ **schema v1 thật đã xuất**, chèn dữ liệu đặc trưng và thử nâng lên v2.

### Chuẩn bị kiểm thử

Giả sử dự án đã cấu hình:

- `exportSchema = true` trong các phiên bản Room.
- KSP/KAPT xuất file schema JSON vào đường dẫn quản lý của dự án.
- Các schema lịch sử, đặc biệt **v1**, được giữ trong kho mã nguồn và đóng gói vào Android test assets theo cấu hình Room.
- Thư viện `androidx.room:room-testing`, AndroidX Test và test runner phù hợp.

**Không dựng thủ công một schema “v1 tưởng tượng” khi kiểm thử một app đã phát hành.** Phải dùng đúng schema được xuất từ phiên bản app thực tế. Trong bài này, schema v1 là **giả định của ví dụ**, và test được viết dựa trên giả định đó.

### Mẫu test nâng cấp có dữ liệu đủ ba bảng

```kotlin
import androidx.room.migration.Migration
import androidx.room.testing.MigrationTestHelper
import androidx.sqlite.db.framework.FrameworkSQLiteOpenHelperFactory
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookMigrationTest {

    private val dbName = "notebook-migration-test"

    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        NotebookDatabase::class.java,
        FrameworkSQLiteOpenHelperFactory()
    )

    @Test
    fun migrateAllThreeTablesWithoutLosingUnsyncedData() {
        helper.createDatabase(dbName, 1).apply {
            execSQL(
                """
                INSERT INTO notes (
                    noteId, accountId, title, body,
                    updatedAtMillis, syncPending
                )
                VALUES (42, 'A', 'Ôn Kotlin', 'Flow và Room', 1000, 1)
                """.trimIndent()
            )

            execSQL(
                """
                INSERT INTO note_drafts (
                    draftId, accountId, noteId, title,
                    body, updatedAtMillis
                )
                VALUES (
                    'draft-17', 'A', 42,
                    'Ôn Kotlin nâng cao', 'Bản nháp chưa hoàn tất', 1200
                )
                """.trimIndent()
            )

            execSQL(
                """
                INSERT INTO outbox_commands (
                    commandId, accountId, noteId, commandType,
                    payloadJson, createdAtMillis, status
                )
                VALUES (
                    'cmd-7', 'A', 42, 'UPDATE',
                    '{"noteId":42,"title":"Ôn Kotlin"}',
                    1300, 'SENDING'
                )
                """.trimIndent()
            )

            execSQL(
                """
                INSERT INTO outbox_commands (
                    commandId, accountId, noteId, commandType,
                    payloadJson, createdAtMillis, status
                )
                VALUES (
                    'cmd-8', 'A', 42, 'TAG_ADD',
                    '{"noteId":42,"tag":"android"}',
                    1400, 'PENDING'
                )
                """.trimIndent()
            )

            close()
        }

        val migrated = helper.runMigrationsAndValidate(
            dbName,
            2,
            true,
            MIGRATION_1_2
        )

        migrated.query(
            """
            SELECT title, body, syncState
            FROM notes
            WHERE accountId='A' AND noteId=42
            """.trimIndent()
        ).use { cursor ->
            assertTrue(cursor.moveToFirst())
            assertEquals("Ôn Kotlin", cursor.getString(0))
            assertEquals("Flow và Room", cursor.getString(1))
            assertEquals("PENDING", cursor.getString(2))
        }

        migrated.query(
            """
            SELECT title, body, draftStatus
            FROM note_drafts
            WHERE draftId='draft-17'
            """.trimIndent()
        ).use { cursor ->
            assertTrue(cursor.moveToFirst())
            assertEquals("Ôn Kotlin nâng cao", cursor.getString(0))
            assertEquals("Bản nháp chưa hoàn tất", cursor.getString(1))
            assertEquals("ACTIVE", cursor.getString(2))
        }

        migrated.query(
            """
            SELECT commandId, payloadJson, payloadVersion, status
            FROM outbox_commands
            ORDER BY createdAtMillis, commandId
            """.trimIndent()
        ).use { cursor ->
            assertTrue(cursor.moveToFirst())
            assertEquals("cmd-7", cursor.getString(0))
            assertEquals(
                """{"noteId":42,"title":"Ôn Kotlin"}""",
                cursor.getString(1)
            )
            assertEquals(1, cursor.getInt(2))
            assertEquals("RECONCILE", cursor.getString(3))

            assertTrue(cursor.moveToNext())
            assertEquals("cmd-8", cursor.getString(0))
            assertEquals(1, cursor.getInt(2))
            assertEquals("PENDING", cursor.getString(3))

            assertTrue(!cursor.moveToNext())
        }

        migrated.close()
    }
}
```

### Test này thực sự kiểm tra điều gì?

- Mở database với **schema v1 từ file JSON đã xuất**.
- Chèn một ghi chú chưa đồng bộ, một draft, hai lệnh có trạng thái khác nhau.
- Chạy `MIGRATION_1_2` và xác minh **schema v2** bằng `runMigrationsAndValidate`.
- Kiểm tra nội dung ghi chú và draft không thay đổi.
- Kiểm tra `cmd-7` không bị chuyển thành PENDING; payload cũ giữ nguyên và `payloadVersion=1`.
- Kiểm tra `cmd-8` vẫn PENDING và thứ tự lệnh được giữ.
- Không cần kết nối server thật hoặc chạy Worker để chứng minh phần **SQLite migration**.

**Quan trọng:** các overload của `MigrationTestHelper` có thể thay đổi theo phiên bản Room. Ví dụ dùng API test dựa trên `SupportSQLiteOpenHelper`; nếu dự án sử dụng API SQLiteDriver mới, cần chọn constructor tương thích với version Room đang dùng. Bản chất test vẫn là **schema lịch sử → migration → validate → assert dữ liệu**.

### Test nên kiểm tra thêm index và dữ liệu nhiều tài khoản

Ngoài test phía trên:

1. Kiểm Room schema validator đã thấy các index khai báo trong Entity v2.
2. Sau nâng cấp, thêm `notes(accountId='B', noteId=42)`; phải được phép nếu khóa v2 thật sự là tổng hợp, không ghi đè A/42.
3. Kiểm query danh sách theo account A chỉ trả dữ liệu A.
4. Kiểm một draft có `noteId=null` vẫn tồn tại.
5. Kiểm một lệnh có trạng thái không biết được chuyển thành `RECONCILE` theo quy tắc.
6. Kiểm timestamp rất lớn/Unicode tiếng Việt/emoji/nội dung nhiều dòng không bị cắt.
7. Kiểm test không phụ thuộc thứ tự chạy test khác; database test có tên riêng hoặc được dọn theo test framework.

## 19. Thử các bất biến lỗi: dữ liệu lạ và migration không hoàn tất

Một migration thực tế cần kiểm tra cả dữ liệu **không đẹp**:

| Tình huống v1 | Kết quả hoặc quyết định an toàn |
| --- | --- |
| Có draft `noteId = null` | Giữ lại; đó có thể là nháp tạo ghi chú mới |
| Có command `SENDING` | Chuyển `RECONCILE`; không tự resend |
| Có command `DONE` | Giữ trạng thái; không tự enqueue |
| Có command status lạ | Chuyển `RECONCILE` để kiểm tra, không mất ID/payload |
| Có `syncPending=7` | Không đánh dấu SYNCED; xử lý theo chính sách thận trọng và báo dữ liệu không hợp lệ |
| Có title/body tiếng Việt, emoji | Giữ nguyên nội dung |
| Có command JSON v1 không parse được | Không xóa; đưa vào trạng thái cần xử lý |
| Không có bản ghi trong drafts | Migration vẫn tạo bảng mới rỗng |
| Không có bản ghi trong outbox | Migration vẫn tạo bảng/index đúng |
| Thiếu schema v1 đã export | Test không thể xác minh lịch sử một cách tin cậy |
| Migration SQL thất bại giữa chừng | Không được có database nửa v1, nửa v2 được coi là nâng cấp thành công |

### Kiểm tra nguyên tử và cơ chế phục hồi

Vì SQLite transaction không bao trùm file ngoài DB, nếu upgrade còn liên quan tới ảnh đính kèm:

- **Không xóa file cũ trước khi commit metadata mới**.
- Nếu phải chuyển tệp, dùng quy trình có thể chạy lại (*idempotent*) và dấu mốc hoàn tất.
- Cân nhắc thực hiện bước chuyển file sau schema migration qua một tác vụ được kiểm soát, nhưng **không chạy đồng bộ ngay nếu chưa đủ điều kiện quyền/mạng**.
- Kiểm tra trường hợp tiến trình chết giữa lúc copy tệp. Có thể tồn tại cả file cũ và file mới tạm thời; không nên làm mất bản duy nhất.
- Dùng checksum/độ dài/URI có thể đọc để xác minh trước khi dọn bản cũ.

### Không nên thử "sửa" database người dùng bằng destructive fallback

Nếu phát hiện dữ liệu không tuân thủ schema, lựa chọn hợp lý phụ thuộc sản phẩm: giữ bản sao để chẩn đoán, đưa ra cơ chế export/khôi phục hoặc phát hành migration sửa riêng. Không tự gỡ schema migration rồi bật `fallbackToDestructiveMigration()` vì cách đó đặc biệt nguy hiểm với draft và queue ngoại tuyến.

## 20. Lộ trình nâng cấp qua nhiều phiên bản

Thực tế ứng dụng có thể phát hành v1, v2, v3, v4. Người dùng không nhất thiết cập nhật qua từng bản: có người đi **thẳng từ v1 lên v4**.

Room cần đường migration phù hợp, ví dụ:

```text
v1 -- MIGRATION_1_2 --> v2
v2 -- MIGRATION_2_3 --> v3
v3 -- MIGRATION_3_4 --> v4

Thiết bị v1 mở app v4: v1 → v2 → v3 → v4
```

Nếu có một migration trực tiếp v1→v4 được kiểm thử, cũng có thể đăng ký theo chính sách dự án. Nhưng **không được ngầm giả định chỉ cần migrate phiên bản gần nhất**.

### Quy tắc khi thay schema outbox tiếp

Giả sử v3 thêm `lastAttemptAtMillis` để phục hồi lệnh SENDING sau crash:

- Lệnh của v1 đi qua v2 với `payloadVersion=1` rồi tiếp tục qua v3.
- `commandId` và `accountId` phải giữ nguyên trong mọi bước.
- Migration v2→v3 phải đặt mặc định cho `lastAttemptAtMillis` có ý nghĩa rõ, không tự bịa rằng một lệnh SENDING mới được thử lúc hiện tại.
- WorkManager phiên bản mới phải xử lý dữ liệu đến từ **mọi đường migration được hỗ trợ**, không chỉ dữ liệu tạo mới trên v3.

### Trường hợp AutoMigration

Room có tính năng **AutoMigration** cho những thay đổi schema mà Room có thể suy luận an toàn. Tuy nhiên bài này có chuyển đổi **dữ liệu nghiệp vụ**:

- `syncPending` boolean → `syncState` string.
- `SENDING` → `RECONCILE`.
- Thêm `payloadVersion=1`.
- Đổi primary key từ một cột sang hai cột.

Vì vậy cần migration thủ công hoặc phối hợp một migration được chỉ rõ/kiểm thử đầy đủ. **Không coi AutoMigration có thể tự đoán ngữ nghĩa của hàng đợi chưa gửi.**

## 21. Triển khai trên thiết bị và rủi ro lúc mở app lần đầu

Ngay sau khi cập nhật app, thao tác mở Room v2 đầu tiên có thể kích hoạt migration. Với database lớn, việc copy bảng có thể tốn thời gian/đĩa.

### Những điều cần xem xét trước phát hành

- **Bản sao thử nghiệm của database v1:** có đủ dữ liệu thường gặp và ca kích thước lớn.
- **Dung lượng trống:** kỹ thuật tạo bảng mới có thể tạm chiếm thêm dung lượng trong lúc copy.
- **Hiệu năng mở app:** không chặn main thread bằng truy vấn nặng, đặc biệt trong splash/editor.
- **Khôi phục sau lỗi:** nếu nâng cấp thất bại, không báo ghi chú bị xóa mà không kiểm tra dữ liệu.
- **Tương thích Android:** test trên các phiên bản API tối thiểu/thiết bị mục tiêu, cấu hình Room/KSP thực tế.
- **Tương thích nhiều tài khoản:** không tự lấy “tài khoản đang đăng nhập” để thay cột accountId trong hàng cũ.
- **Chính sách mạng:** không gọi server giữa migration; worker tiếp tục khi DB sẵn sàng và điều kiện hợp lệ.
- **Phát hành dần:** theo dõi crash/error khi mở database và trạng thái queue mà không đưa nội dung ghi chú nhạy cảm vào telemetry.

### Có cần màn hình “Đang nâng cấp dữ liệu” không?

Có thể hữu ích nếu dữ liệu lớn. Nhưng UI không được giả định `Migration.migrate()` có callback tiến độ từng dòng sẵn có; cần thiết kế phần khởi tạo ứng dụng và phản hồi UX hợp lý.

Không thông báo “đã đồng bộ xong” khi vừa migrate. Người dùng có thể vẫn có lệnh PENDING/RECONCILE và ứng dụng đang offline.

## 22. Những lỗi thường gặp

| Sai lầm | Tác hại | Cách khắc phục |
| --- | --- | --- |
| Chỉ migrate `notes`, bỏ `note_drafts` | Mất bản nháp chưa lưu | Di chuyển cả dữ liệu nghiệp vụ liên quan |
| Xóa toàn bộ outbox để “làm sạch” | Bỏ thao tác đã commit local nhưng chưa sync | Giữ command, payload, account và status |
| Gắn lại `commandId` mới | Idempotency key cũ không còn giá trị | Giữ ID ổn định qua mọi migration |
| Tự gửi lại `SENDING` | Có thể tạo tác dụng lặp | Chuyển `RECONCILE`, đối soát |
| Đổi payload JSON nhưng không lưu version | Worker không thể đọc lệnh cũ | `payloadVersion` và decoder tương thích |
| Đổi accountId theo người đang login | Ghi chú/lệnh có thể thuộc sai người | Giữ owner cũ, dùng danh tính đáng tin |
| Quên index trong bảng mới | Room schema validation không khớp hoặc chậm | Tạo lại index theo Entity v2 |
| Dùng `INSERT OR REPLACE` bừa bãi | Có thể che lỗi khóa và ghi đè dữ liệu | Dùng INSERT thường, test uniqueness |
| Giữ các Foreign Key cũ khi đổi PK mà không kiểm tra | Hỏng liên kết, migration lỗi | Thiết kế lại FK và kiểm tra dữ liệu |
| Mở database mà không đăng ký `MIGRATION_1_2` | Không có đường nâng cấp hợp lệ | `addMigrations()` đầy đủ |
| Bật destructive fallback | Có thể mất dữ liệu offline | Không dùng mặc định cho dữ liệu người dùng |
| Chỉ test số hàng | Payload/ID/status vẫn có thể sai | Assert nội dung và invariant |
| Chỉ test từ v2 sạch | Không kiểm tra nâng cấp v1 thật | MigrationTestHelper với schema lịch sử |
| Test thiếu command `SENDING` | Bỏ sót tình huống gửi trùng | Dùng fixture SENDING/RECONCILE |
| Worker chỉ xử lý PENDING không xét RECONCILE | Lệnh đến sau vượt qua lệnh cũ | Chặn/đối soát theo dependency |
| Worker gửi token B cho outbox A | Rò rỉ chéo tài khoản | Scope lệnh, token và queue theo account |
| Đưa API request vào migration | Phụ thuộc mạng, khó rollback | Migration chỉ xử lý dữ liệu cục bộ |
| Xóa file ảnh ngoài DB trong transaction | File không rollback cùng SQLite | Thiết kế bước chuyển file riêng an toàn |
| Dùng migration để tự “lưu” mọi draft thành note | Thay đổi ý định người dùng | Giữ draft độc lập tới khi người dùng xác nhận |

## 23. Bài thực hành: nâng cấp sổ tay khi đang mất mạng

Giả sử thiết bị đang ở **database v1** và **không có mạng**. Người dùng có dữ liệu:

| Bảng | ID | Account | Dữ liệu | Trạng thái v1 |
| --- | --- | --- | --- | --- |
| `notes` | 42 | A | “Ôn Kotlin”; body “Flow và Room” | `syncPending=1` |
| `notes` | 84 | A | “Ghi chú đã đồng bộ” | `syncPending=0` |
| `note_drafts` | draft-17 | A | noteId 42, title “Ôn Kotlin nâng cao” | Bản nháp chưa hoàn tất |
| `note_drafts` | draft-new | A | noteId null, title “Ghi chú mới” | Bản nháp tạo mới |
| `outbox_commands` | cmd-7 | A | UPDATE note 42, payload JSON v1 | `SENDING` |
| `outbox_commands` | cmd-8 | A | TAG_ADD note 42, payload JSON v1 | `PENDING` |

Giả định:

- Tất cả ID và account trong bảng là dữ liệu riêng biệt; **không cộng dồn** các tình huống độc lập.
- `cmd-7` được tạo trước `cmd-8`. Server có thể **đã nhận cmd-7** trước khi mất kết nối.
- v2 phải có `notes` khóa kết hợp `(accountId, noteId)`, `draftStatus`, `payloadVersion`, `attemptCount`.
- Không có yêu cầu xóa dữ liệu hoặc tự xác nhận bản nháp đã hoàn tất.
- Sau nâng cấp, WorkManager vẫn chưa có mạng để đồng bộ.

### Câu A — bảo toàn ba nhóm

Sau migration, số bản ghi `notes`, `note_drafts` và `outbox_commands` phải là bao nhiêu? Có được xóa `draft-new` vì `noteId=null` không?

### Câu B — ánh xạ trạng thái ghi chú

Hai note 42 và 84 nhận `syncState` gì?

### Câu C — bản nháp

Bản nháp `draft-17` và `draft-new` nhận `draftStatus` gì? Tiêu đề và body có được tự gộp vào `notes` không?

### Câu D — outbox đang gửi

Lệnh `cmd-7` được đổi status thành gì? Vì sao không chuyển thẳng sang PENDING? `commandId` và `payloadJson` có đổi không?

### Câu E — thứ tự xử lý

Sau migration, `cmd-8` vẫn PENDING. Worker có nên gửi `cmd-8` trước khi giải quyết `cmd-7` không? Nếu đang dùng chính sách chặn queue theo account ở mục 13, kết quả truy vấn lệnh sẵn sàng sẽ thế nào?

### Câu F — payload version

Lệnh `cmd-8` có JSON v1, nhưng Worker v2 chỉ biết định dạng v2. Có thể đánh dấu DONE hay xóa lệnh để tránh lỗi không? Phương án nào phù hợp?

### Câu G — kết quả Room và UI khi offline

Sau migration, màn Compose có thể hiển thị ghi chú 42 và 84 từ Room không? Việc không có mạng có làm Room query Flow lỗi mặc định không? UI nên báo trạng thái nào cho ghi chú 42?

### Câu H — kiểm thử

Liệt kê tối thiểu sáu assertion cần có trong một migration test bảo đảm không mất dữ liệu và không tự gửi trùng.

### Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **2 notes, 2 drafts, 2 commands**. Giữ `draft-new` vì null noteId là hợp lệ với bản nháp ghi chú mới. |
| **B** | Note 42 → **PENDING**; note 84 → **SYNCED**. |
| **C** | Cả hai draft → **ACTIVE**; giữ title/body nguyên trạng. Không tự chuyển nội dung bản nháp thành note đã lưu. |
| **D** | `cmd-7` → **RECONCILE**. Server có thể đã xử lý, nên không retry mù. Giữ nguyên `commandId` và payload JSON cũ. |
| **E** | **Không tự gửi vượt** lệnh trước có thể phụ thuộc. Với quy tắc chặn toàn account khi còn RECONCILE, `nextReadyCommands("A", ...)` trả **danh sách rỗng** cho tới khi đối soát xong. |
| **F** | Không được xóa hoặc đánh dấu DONE. Giữ `payloadVersion=1` và hỗ trợ decoder v1, hoặc chuyển đổi payload có kiểm chứng với khả năng khôi phục. |
| **G** | Có: Room lưu dữ liệu local và Flow quan sát được sau migration. Mạng lỗi không khiến Room tự lỗi mặc định. Note 42 được hiển thị là **đã lưu trên thiết bị, chờ đồng bộ**, không phải “đã đồng bộ”. |
| **H** | Ít nhất: đếm 2/2/2; note 42 PENDING; note 84 SYNCED; hai draft giữ nội dung/ID; cmd-7 RECONCILE và payload nguyên; cmd-8 PENDING; payloadVersion=1; account giữ A; thứ tự theo createdAt; schema v2 validate; không đổi commandId. |

### Bài tập nâng cao

Viết thêm một test với **tài khoản B** sau khi migrate:

1. Thêm một note `(B,42)` vào v2.
2. Kiểm query `(A,42)` và `(B,42)` trả hai nội dung khác nhau.
3. Kiểm worker của A không lấy command của B.
4. Tạo lệnh của B với `status='PENDING'` và xác nhận RECONCILE của A **không chặn** queue B.
5. Mô phỏng backend trả “cmd-7 đã xử lý” và chuyển trạng thái cmd-7 sang DONE theo transaction.
6. Kiểm queue A được phép xét `cmd-8` sau khi rào cản RECONCILE đã được giải quyết.
7. Mô phỏng Worker bị dừng sau khi claim một lệnh mới v2; thiết kế quy tắc khôi phục SENDING an toàn, không tạo commandId mới.

## 24. Checklist trước khi phát hành migration

- [ ] Có schema JSON lịch sử v1 đúng bản đã phát hành và Entity/schema v2 cuối cùng.
- [ ] Đã liệt kê **tất cả bảng dữ liệu nghiệp vụ** gồm notes, drafts, outbox và các bảng liên quan khác nếu sản phẩm có.
- [ ] Mỗi cột được map rõ ràng; account/ID/title/body/timestamp/payload không mất.
- [ ] Khóa chính, nullability, index và foreign key khớp schema Room v2.
- [ ] Mọi command cũ giữ commandId và payloadVersion thích hợp.
- [ ] `SENDING` từ v1 được chuyển sang trạng thái cần đối soát, không gửi lại mù.
- [ ] Worker có decoder cho payload cũ hoặc đường nâng payload được kiểm thử.
- [ ] Outbox được scope theo account và có chính sách thứ tự/claim.
- [ ] Thay đổi ghi chú + tạo lệnh outbox dùng transaction khi thuộc một nghiệp vụ nguyên tử.
- [ ] WorkManager không được gọi từ trong schema migration và không dùng token của tài khoản khác.
- [ ] Không bật destructive fallback cho dữ liệu người dùng chưa đồng bộ.
- [ ] Test dùng schema cũ đã export, không chỉ database mới.
- [ ] Test bảo toàn số bản ghi **và nội dung**, kể cả Unicode, null noteId, command SENDING.
- [ ] Test nâng cấp qua mọi đường từ các phiên bản app còn được hỗ trợ.
- [ ] Test khi không có mạng: Room vẫn đọc dữ liệu, draft vẫn tồn tại, queue vẫn chờ.
- [ ] Test mở app lần đầu trên thiết bị ít dung lượng và dữ liệu lớn.
- [ ] Có chính sách xử lý lỗi nâng cấp và dữ liệu cần đối soát.
- [ ] Có kế hoạch theo dõi lỗi mà không log nội dung ghi chú hoặc token riêng tư.

## 25. Ghi nhớ

- Một migration an toàn trong ứng dụng sổ tay ngoại tuyến phải xem **notes, drafts và outbox** là ba phần của **cùng một bài toán toàn vẹn dữ liệu**.
- **Không mất bản nháp** là yêu cầu độc lập với việc ghi chú chính còn hay không. Draft có thể chứa nội dung chưa xác nhận và có `noteId=null`.
- Hàng đợi lệnh giữ **commandId, accountId, payload, thứ tự và trạng thái**. Một lệnh `SENDING` có thể đã được server xử lý dù app chưa nhận phản hồi.
- Chuyển `SENDING → RECONCILE` và giữ `payloadVersion=1` giúp Worker mới không tự gửi lại payload cũ sai cách.
- Khi đổi primary key và cấu trúc nhiều bảng, dùng migration có kiểm soát, kiểm schema/index và dữ liệu sau chuyển. Không mặc định destructive migration.
- **Room transaction** bảo vệ thay đổi database có tính nguyên tử; **file ngoài DB và request mạng không cùng transaction**.
- **Room Flow + ViewModel StateFlow + Compose** tiếp tục phản ánh dữ liệu đã di chuyển; **WorkManager** xử lý đồng bộ khi điều kiện hợp lệ.
- Test migration phải bắt đầu từ **schema lịch sử và dữ liệu đặc trưng**, xác minh cả ba bảng, từng hàng lệnh, quyền sở hữu và khả năng phục hồi.
- Công việc nâng cấp thành công về mặt schema **không đồng nghĩa** hàng đợi đã đồng bộ server.

### Tài liệu tham khảo

- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): manual/auto migrations, đăng ký đường nâng cấp.
- [Android Developers — Test and debug Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions#test): MigrationTestHelper và schema lịch sử.
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room): Entity, DAO, RoomDatabase và schema.
- [Android Developers — Room transaction](https://developer.android.com/reference/kotlin/androidx/room/RoomDatabase): transaction và cơ chế quản lý database.
- [Android Developers — Save data in a local database](https://developer.android.com/training/data-storage/room): dữ liệu bền vững, thao tác đọc/ghi.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền đáng tin cậy theo ràng buộc.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): Repository, UI state và nguồn dữ liệu.
- [Android Developers — Kotlin Flow](https://developer.android.com/kotlin/flow): luồng quan sát dữ liệu và lifecycle.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): phương thức, idempotency và phản hồi HTTP.
