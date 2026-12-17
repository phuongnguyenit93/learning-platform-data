# Nâng cấp Room khi A và B cùng có N01 và tài khoản A còn lệnh R1 chưa gửi

**Chương:** Nâng cấp dữ liệu  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ với Room, đồng bộ offline bằng WorkManager, kiểm thử trên thiết bị và phát hành an toàn.  
**Trọng tâm:** **Migration Room không được làm mất hoặc trộn dữ liệu theo tài khoản**. Nếu tài khoản **A** và **B** đều có ghi chú mã **N01**, trong khi **A** còn thao tác **R1** chờ gửi, nâng cấp cấu trúc database phải giữ nguyên cả hai ghi chú, giữ đúng quyền sở hữu của R1 và cho phép đồng bộ tiếp sau khi app khởi động lại.

Điểm khó của bài không nằm ở câu `ALTER TABLE`. Một ứng dụng Android offline-first có thể đang tồn tại **hai loại dữ liệu** tại thời điểm người dùng cập nhật app: dữ liệu ghi chú đã lưu trong Room và **ý định ghi chưa được server xác nhận**, ví dụ thao tác sửa, tạo hoặc xóa trong hàng đợi. Nếu migration bỏ hàng đợi, ứng dụng có thể thông báo một bản sửa đã được lưu dù nó chưa từng đến server. Nếu migration ghép hai ghi chú cùng mã `N01` thành một, app có thể làm lộ nội dung giữa tài khoản A và B.

Bài sử dụng **một kịch bản giả định có khai báo rõ schema và giá trị minh họa**, vì đề bài chỉ cung cấp ba định danh **A**, **B**, **N01** và **R1**, chưa cung cấp bản schema thực tế, nội dung lệnh R1 hoặc server contract. Các số phiên bản, timestamp, payload và ETag ở dưới là dữ kiện **phục vụ bài học**, không được suy diễn thành sự thật của một hệ thống có sẵn. Khi triển khai trên project thật, cần thay toàn bộ giả định bằng **schema export từ các phiên bản đã phát hành** và quy tắc đồng bộ của backend.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **migration schema SQLite/Room** với **đồng bộ dữ liệu từ thiết bị lên server**.
2. Hiểu tại sao `noteId = "N01"` không định danh duy nhất một ghi chú khi dữ liệu của **nhiều tài khoản** nằm trong cùng database.
3. Mô hình hóa khóa chính tổng hợp `(accountId, noteId)` và giới hạn mọi thao tác đọc/ghi theo tài khoản.
4. Viết một `Migration(1, 2)` thủ công có **tạo bảng mới → sao chép dữ liệu → thay bảng → tạo index**, phù hợp trường hợp đổi khóa chính.
5. Giữ nguyên `operationId="R1"`, `accountId="A"`, `noteId="N01"`, payload, version gốc và trạng thái **PENDING** qua migration.
6. Giải thích tính **transactional** của migration và cách rollback khi có dữ liệu không tương thích.
7. Đưa migration vào `Room.databaseBuilder(...).addMigrations(...)` và không dùng destructive fallback cho dữ liệu người dùng.
8. Viết kiểm thử nâng cấp từ database v1 có A/N01, B/N01 và R1 sang v2; xác nhận **đủ hai note, đủ một R1, không trộn dữ liệu**.
9. Tiếp tục gửi R1 bằng WorkManager sau nâng cấp, chỉ với phiên đăng nhập của **A** và cùng idempotency key.
10. Nhận diện trường hợp không thể migration an toàn nếu schema cũ **không lưu accountId của R1** và cả A, B đều có N01.
11. Lập kế hoạch rollout, logging và xử lý sự cố migration khi phát hành ứng dụng qua Google Play.

**Kiến thức cần có:** Kotlin `data class`, Room `@Entity`/`@Dao`/`@Database`, SQL cơ bản, coroutine, WorkManager và khái niệm lưu operation offline. Bài tập chủ yếu kiểm thử persistence, không yêu cầu viết màn hình Compose hoàn chỉnh.

## 2. Hiểu đúng tình huống A, B, N01 và R1

### 2.1. Giả định minh họa được công bố trước

Trong bài này:

- **A** và **B** là **hai tài khoản khác nhau** trên cùng một thiết bị đã từng đăng nhập; không phải hai điện thoại cùng một tài khoản.
- Cả A và B đều có một ghi chú với `noteId = "N01"`. Hai ghi chú là **hai tài nguyên độc lập**, dù dùng chung mã note trong namespace của từng tài khoản.
- **R1** là mã duy nhất của **một operation UPDATE** do tài khoản A tạo khi offline để sửa **A/N01**. R1 chưa được server xác nhận; ví dụ vẫn ở trạng thái `PENDING`.
- Phiên bản Room cũ là **v1**. Phiên bản ứng dụng mới dùng Room schema **v2**.
- Database v1 **đã lưu được accountId cho cả notes và pending operations**; nếu dữ liệu thật không có thông tin đó, xem mục “thiếu provenance” — không được đoán chủ sở hữu từ `N01`.
- Mục tiêu nâng cấp là thay khóa chính surrogate `localRowId` của note bằng khóa tổng hợp `(accountId, noteId)`, thêm `serverRevision` tùy chọn và index cho hàng đợi, **không** thay đổi ý nghĩa của R1.

Dữ liệu cụ thể để viết test:

| Bảng v1 | Giá trị |
| --- | --- |
| `notes` hàng 1 | `localRowId=11`, `accountId="A"`, `noteId="N01"`, `title="Ghi chú A"`, `body="Bản A sửa offline"` |
| `notes` hàng 2 | `localRowId=12`, `accountId="B"`, `noteId="N01"`, `title="Ghi chú B"`, `body="Nội dung riêng B"` |
| `pending_ops` hàng 1 | `operationId="R1"`, `accountId="A"`, `noteId="N01"`, `kind="UPDATE"`, `state="PENDING"` |
| Payload R1 | `{"body":"Bản A sửa offline"}` |
| Điều kiện server của R1 | `baseEtag='"s5"'`, chỉ là ví dụ một ETag được lưu nguyên vẹn |
| Thời điểm ví dụ | Note A: `1000 ms`; note B: `2000 ms`; R1 tạo lúc `3000 ms` |

Các mốc 1000/2000/3000 là số **milliseconds giả lập** phục vụ SQL test, không phải ngày lịch thực. Tình huống có **hai tài khoản**, không tự biến chúng thành hai thiết bị của cùng tài khoản.

### 2.2. Trạng thái trước và sau nâng cấp

```text
DATABASE v1                               DATABASE v2
────────────                               ───────────
notes:                                     notes:
 localRowId | accountId | noteId            PK(accountId,noteId) | body
     11     |    A      |  N01               (A,N01)           | Bản A sửa offline
     12     |    B      |  N01               (B,N01)           | Nội dung riêng B

pending_ops:                               pending_ops:
 operationId | accountId | noteId           operationId | accountId | noteId
     R1      |     A     |  N01                 R1      |     A     |  N01
 kind=UPDATE, state=PENDING                kind=UPDATE, state=PENDING
 payload={"body":"Bản A sửa offline"}       payload giữ nguyên
 baseEtag="s5"                             baseEtag giữ nguyên
```

**Không được cho ra kết quả v2 như sau:**

```text
notes:
  N01 -> chỉ còn bản của A hoặc chỉ còn bản của B
pending_ops:
  R1 -> noteId=N01 nhưng mất accountId
```

Đó là dấu hiệu migration đã **đánh đồng hai namespace tài khoản**.

### 2.3. Bất biến bắt buộc (invariants)

Sau migration, những điều sau phải đồng thời đúng:

| Mã | Điều kiện đúng | Cách kiểm tra |
| --- | --- | --- |
| **I1** | Hai note `(A,N01)` và `(B,N01)` cùng tồn tại | `SELECT COUNT(*) FROM notes WHERE noteId='N01'` bằng **2** |
| **I2** | Nội dung A/N01 không biến thành nội dung B/N01 | Query có đủ accountId và noteId |
| **I3** | R1 vẫn có một hàng, `state=PENDING` | Query `pending_ops` theo `operationId='R1'` |
| **I4** | R1 vẫn trỏ `(A,N01)`, không trỏ B/N01 | Kiểm tra `accountId` và `noteId` của R1 |
| **I5** | Payload R1, baseEtag và operationId được giữ nguyên | So sánh dữ liệu trước/sau |
| **I6** | Không sinh operation mới trong migration | Số operation không đổi |
| **I7** | Migration thất bại thì không để database nửa v1 nửa v2 | Migration chạy trong transaction |
| **I8** | Worker không gửi R1 khi hiện tại đang đăng nhập B | Lọc và kiểm tra danh tính account trước khi gọi API |
| **I9** | Sau nâng cấp, query lấy note chỉ dùng cặp `(accountId,noteId)` | DAO yêu cầu cả hai khóa |
| **I10** | Migration không tự đánh dấu R1 đã gửi | R1 chỉ được ACK sau kết quả server hợp lệ |

Các bất biến về **quyền sở hữu** và **operation pending** quan trọng ít nhất ngang với việc Room xác nhận schema đúng.

## 3. Migration schema không phải đồng bộ server

Hai tiến trình thường bị nhầm:

| Phân biệt | Room migration | Offline synchronization |
| --- | --- | --- |
| Khi nào | Khi ứng dụng mở database có `@Database.version` cao hơn schema đang có | Khi app chạy và có điều kiện, thường do WorkManager |
| Đầu vào | Database SQLite đang có trên thiết bị | Outbox, nguồn local, API server |
| Kết quả | Schema/data local được chuyển đổi sang cấu trúc mới | Server nhận operation, client nhận ACK/change events |
| Công cụ chính | `Migration`, `SQLiteConnection`, schema export, test migration | Repository, DAO, WorkManager, Retrofit/HTTP |
| Có mạng không? | **Không cần** | Thường cần mạng để gửi/nhận |
| Có được xóa R1 vì nâng cấp thành công? | **Không** | Chỉ loại R1 sau ACK đúng contract |
| Atomicity | Nằm trong SQLite transaction của migration | Chỉ đảm bảo từng transaction local/server; mạng không có giao dịch SQLite chung |

```text
Cài bản APK mới
      |
      v
Room.open("learning-notes.db")
      |
      v
MIGRATION_1_2 (LOCAL, KHÔNG HTTP)
      |
      +-- giữ note (A,N01)
      +-- giữ note (B,N01)
      +-- giữ R1 PENDING của A
      |
      v
App khởi động, Repository/DAO đọc v2
      |
      v
WorkManager xét tài khoản và điều kiện mạng
      |
      +-- đang login B?  KHÔNG gửi R1
      |
      +-- login A?      Có thể upload R1
                             |
                             v
                        Server ACK
                             |
                             v
                        Room transaction đổi trạng thái R1
```

Không thực hiện HTTP trong `Migration.migrate`. Migration cần nhanh, xác định, dựa vào dữ liệu local và có thể rollback; request mạng có thể timeout, cần auth hoặc không được phép xảy ra trước khi app/UI sẵn sàng. **Giữ operation trong Room** cho đến khi tầng đồng bộ xử lý.

## 4. Schema v1: phải hiểu chính xác bản đã phát hành

### 4.1. Minh họa schema cũ

Kịch bản giả định v1 có hai bảng:

```sql
CREATE TABLE IF NOT EXISTS notes (
    localRowId INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    accountId TEXT NOT NULL,
    noteId TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    modifiedAtEpochMs INTEGER NOT NULL,
    deletedAtEpochMs INTEGER
);

CREATE UNIQUE INDEX IF NOT EXISTS
    index_notes_accountId_noteId
ON notes(accountId, noteId);

CREATE TABLE IF NOT EXISTS pending_ops (
    operationId TEXT NOT NULL PRIMARY KEY,
    accountId TEXT NOT NULL,
    noteId TEXT NOT NULL,
    kind TEXT NOT NULL,
    payloadJson TEXT NOT NULL,
    baseEtag TEXT,
    createdAtEpochMs INTEGER NOT NULL,
    state TEXT NOT NULL
);
```

Điểm tinh tế:
- `notes.localRowId` là **khóa kỹ thuật cục bộ**, khác `noteId` của API.
- Index unique `(accountId,noteId)` đã ngăn hai bản ghi trùng trong **cùng tài khoản**, nhưng A/N01 và B/N01 đều hợp lệ.
- `pending_ops` có khóa riêng `operationId`. Nó **không** liên kết operation bằng `localRowId`, nên có thể giữ nguyên bảng khi thay primary key của notes.
- Mỗi operation giữ đủ `accountId` và `noteId`, vì chỉ lưu `N01` sẽ không chỉ rõ thuộc A hay B.
- `baseEtag` lưu ETag của phiên bản server mà operation dựa trên; **không** tự chuyển nó thành revision local.

Đây là schema **dựng để học migration**. Schema thực tế phải lấy từ **Room exported schema** của bản đã phát hành. Không thể dựa vào tên field trong entity mới để đoán chắc bản v1 đã chứa cột gì.

### 4.2. Nếu v1 lưu chỉ một khóa noteId toàn cục?

Nếu v1 có `PRIMARY KEY(noteId)` **và chỉ một database chung**, SQLite không thể có **hai hàng** A/N01 và B/N01 đồng thời trong cùng bảng. Khi đề bài nói “A và B cùng có N01”, bắt buộc làm rõ dữ liệu nằm ở **hai database tách biệt**, lưu local surrogate khác, hay có trùng ID ở những nơi khác.

Không nên vội tạo migration “thêm accountId mặc định A cho tất cả note” để thỏa yêu cầu. Nó có thể làm dữ liệu B bị gắn sai cho A. Phương án an toàn cần nguồn ownership có chứng cứ (cột accountId, database file theo account, metadata được persist), hoặc dừng nâng cấp/đưa record mơ hồ vào quy trình reconciliation được thiết kế trước. **Không thể khôi phục thông tin chưa từng được lưu chỉ bằng đổi schema.**

### 4.3. R1 có đủ định danh chưa?

Một operation cũ nên có ít nhất:
- `operationId` ổn định, ví dụ `R1`;
- `accountId` là **A**;
- `noteId` là **N01**;
- `kind` như `UPDATE` (giả định minh họa của bài);
- payload cần để thực hiện request;
- `baseEtag` hoặc điều kiện phiên bản nếu API yêu cầu;
- `state = PENDING`, chưa ACK;
- timestamp/tổ chức thứ tự để gửi nhất quán.

Nếu `pending_ops` v1 **thiếu accountId** trong khi A và B cùng có N01, không đủ cơ sở để quyết định R1 của ai chỉ từ `noteId`. Không được tự nối R1 với bản ghi đầu tiên trả về từ SQLite hoặc tài khoản hiện đang đăng nhập. Xem mục 13 về cách giữ operation không xác định thay vì gửi sai tài khoản.

## 5. Thiết kế schema v2: khóa tổng hợp để tách tài khoản

Mục tiêu v2:
- `notes` bỏ `localRowId` và dùng **`PRIMARY KEY(accountId,noteId)`**;
- thêm `serverRevision TEXT NULL` để chuẩn bị lưu version/ETag server của note, nhưng **không tự bịa version** cho dữ liệu cũ;
- giữ cấu trúc và **toàn bộ dữ liệu** của `pending_ops`;
- thêm index hỗ trợ đọc note và outbox theo tài khoản.

### 5.1. Entity của notes sau nâng cấp

```kotlin
package com.example.learning.migrations

import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [
        Index(value = ["accountId", "modifiedAtEpochMs"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val modifiedAtEpochMs: Long,
    val deletedAtEpochMs: Long? = null,
    val serverRevision: String? = null
)
```

**Vì sao không dùng chỉ `noteId` làm primary key?** Vì `N01` là duy nhất **trong tài khoản**, không nhất thiết trên toàn bộ hệ thống. Trong v2, `(A,N01)` khác `(B,N01)` theo ngữ nghĩa của khóa chính SQL và `equals` của cặp ID.

### 5.2. Entity cho hàng đợi chưa gửi

```kotlin
package com.example.learning.migrations

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "pending_ops",
    indices = [
        Index(value = ["accountId", "state", "createdAtEpochMs"])
    ]
)
data class PendingOpEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val noteId: String,
    val kind: String,
    val payloadJson: String,
    val baseEtag: String?,
    val createdAtEpochMs: Long,
    val state: String
)
```

**Operation ID khác note ID.** `R1` là **một yêu cầu** tác động lên `(A,N01)`; nó không phải một ghi chú tên R1. Một note có thể có nhiều operation qua thời gian. Với hệ thống cho phép nhiều operation pending trên cùng note, cần thứ tự/compaction và policy conflict rõ ràng; bài này có một operation để tập trung vào migration.

**Index** mới giúp Worker lọc `accountId`, `state` và sắp xếp theo `createdAtEpochMs`. Index **không** quyết định ai sở hữu operation; ownership là giá trị dữ liệu và phải được xác thực ở repository/backend.

### 5.3. DAO v2: mọi query note phải mang accountId

```kotlin
package com.example.learning.migrations

import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId AND noteId = :noteId LIMIT 1"
    )
    suspend fun getNote(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        "SELECT * FROM notes WHERE accountId = :accountId " +
        "AND deletedAtEpochMs IS NULL " +
        "ORDER BY modifiedAtEpochMs DESC, noteId ASC"
    )
    fun observeVisibleNotes(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        "UPDATE notes SET body = :newBody, " +
        "modifiedAtEpochMs = :nowEpochMs " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND deletedAtEpochMs IS NULL"
    )
    suspend fun updateBody(
        accountId: String,
        noteId: String,
        newBody: String,
        nowEpochMs: Long
    ): Int
}

@Dao
interface PendingOpDao {
    @Query(
        "SELECT * FROM pending_ops " +
        "WHERE accountId = :accountId AND state = 'PENDING' " +
        "ORDER BY createdAtEpochMs ASC, operationId ASC"
    )
    suspend fun listPending(
        accountId: String
    ): List<PendingOpEntity>

    @Query(
        "SELECT * FROM pending_ops " +
        "WHERE accountId = :accountId AND operationId = :operationId " +
        "LIMIT 1"
    )
    suspend fun getOperation(
        accountId: String,
        operationId: String
    ): PendingOpEntity?

    @Query(
        "UPDATE pending_ops SET state = 'ACKED' " +
        "WHERE accountId = :accountId AND operationId = :operationId " +
        "AND state = 'PENDING'"
    )
    suspend fun acknowledge(
        accountId: String,
        operationId: String
    ): Int
}
```

**Không viết** `SELECT * FROM notes WHERE noteId = :noteId LIMIT 1` cho một app đa tài khoản. Với hai hàng cùng `N01`, câu query đó không xác định tài khoản nào được chọn; nếu dùng trong UI, nó có thể hiển thị nhầm dữ liệu B cho A.

`updateBody` chỉ minh họa account-scoped SQL, **chưa** chứa kiểm tra phiên bản/ETag hoặc ghi outbox. Với tính năng sửa offline production, repository phải ghi nội dung và operation vào Room trong **một transaction**, hoặc dùng một chính sách khác được kiểm thử. Không lấy đoạn UPDATE đơn giản này để thay toàn bộ quy trình đồng bộ.

### 5.4. RoomDatabase version 2

```kotlin
package com.example.learning.migrations

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        PendingOpEntity::class
    ],
    version = 2,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun pendingOpDao(): PendingOpDao
}
```

`version = 2` báo cho Room rằng schema mong đợi đã đổi. Chỉ tăng version **không tự chuyển dữ liệu**; cần khai báo migration path 1 → 2.

## 6. Thiết lập Room 2.8 và SQLite Driver

Để minh họa nhất quán, bài dùng **Room 2.8.5** và **AndroidX SQLite 2.7.1** — các bản ổn định được liệt kê trong release notes tại thời điểm soạn bài. Room 2.8 yêu cầu Android **minSdk 23 trở lên**. Nếu project đang dùng Room 3.x, package/namespace và chữ ký migration khác; **không trộn code Room 2** với `androidx.room3`.

Trong `app/build.gradle.kts`, bổ sung các phần cần thiết vào project Kotlin/Compose hiện có:

```kotlin
plugins {
    // Các plugin Android/Kotlin/Compose hiện có giữ nguyên.
    id("com.google.devtools.ksp")
    id("androidx.room")
}

android {
    defaultConfig {
        minSdk = 23
    }
}

room {
    schemaDirectory("$projectDir/schemas")
}

dependencies {
    val roomVersion = "2.8.5"
    implementation("androidx.room:room-runtime:$roomVersion")
    ksp("androidx.room:room-compiler:$roomVersion")
    androidTestImplementation("androidx.room:room-testing:$roomVersion")

    // Driver Android dùng trong migration và database builder.
    implementation("androidx.sqlite:sqlite-framework:2.7.1")
}
```

Plugin `com.google.devtools.ksp` phải có version tương thích Kotlin/AGP; plugin `androidx.room` được khai báo version phù hợp Room ở root Gradle hoặc Version Catalog. Đoạn này **không** tự cấp version cho plugin và **không** phải một `build.gradle.kts` hoàn chỉnh. Nếu dự án đã cấu hình alias/plugin tương đương, dùng cấu hình sẵn có thay vì apply hai lần.

### 6.1. Export schema là điều kiện kiểm thử migration

Trong phát hành thật, hãy:
1. Bật `exportSchema=true`.
2. Dùng Room Gradle plugin/processor option để xuất schema JSON.
3. **Giữ file schema của v1 đã phát hành** trong source control.
4. Xuất schema v2 sau khi đổi entity.
5. Cấu hình test assets để `MigrationTestHelper` tải đúng schema của cả hai phiên bản.

Không “tái tạo” schema v1 bằng cách chạy annotation processor trên entity v2 rồi đổi số version; như vậy sẽ mất bằng chứng chính xác về cấu trúc cũ. Room có thể validate schema sau migration, nhưng **chỉ các test dữ liệu** mới chứng minh A/N01, B/N01 và R1 được bảo toàn.

### 6.2. Vì sao bài chọn manual migration?

Room có `@AutoMigration` cho các thay đổi schema đơn giản, nhưng thay khóa chính từ `localRowId` sang **`(accountId,noteId)`**, dựng lại bảng và kiểm soát outbox là thay đổi cần logic SQL có chủ đích. Dùng **manual `Migration(1, 2)`** để xem rõ mỗi bước, xác nhận không gộp theo `noteId`.

## 7. Manual Migration(1, 2): copy đúng và giữ R1

### 7.1. Nguyên tắc “không đụng bảng nào không cần đổi”

Trong trường hợp minh họa:
- **notes** cần được tạo lại vì primary key đổi.
- **pending_ops** có cùng các cột trước/sau; ta **không DROP/DELETE/RECREATE** bảng này.
- Chỉ thêm **index** cho pending_ops ở v2.
- Không đổi `state`, không bỏ `payloadJson`, không tự sửa `accountId` của R1.
- Không gửi HTTP, không lấy access token, không start WorkManager trong migration.

### 7.2. Code dùng SQLiteConnection của Room 2.8

Tạo `NotesMigrations.kt`:

```kotlin
package com.example.learning.migrations

import androidx.room.migration.Migration
import androidx.sqlite.SQLiteConnection
import androidx.sqlite.execSQL

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(connection: SQLiteConnection) {

        // Tạo bảng notes mới bằng khóa tổng hợp.
        connection.execSQL(
            """
            CREATE TABLE IF NOT EXISTS notes_new (
                accountId TEXT NOT NULL,
                noteId TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                modifiedAtEpochMs INTEGER NOT NULL,
                deletedAtEpochMs INTEGER,
                serverRevision TEXT,
                PRIMARY KEY(accountId, noteId)
            )
            """.trimIndent()
        )

        // Sao chép đầy đủ cả A/N01 và B/N01.
        // Không GROUP BY noteId, không dùng INSERT OR REPLACE.
        connection.execSQL(
            """
            INSERT INTO notes_new (
                accountId,
                noteId,
                title,
                body,
                modifiedAtEpochMs,
                deletedAtEpochMs,
                serverRevision
            )
            SELECT
                accountId,
                noteId,
                title,
                body,
                modifiedAtEpochMs,
                deletedAtEpochMs,
                NULL
            FROM notes
            """.trimIndent()
        )

        // Chỉ xóa bảng notes cũ sau khi INSERT ở trên thành công.
        connection.execSQL("DROP TABLE notes")
        connection.execSQL("ALTER TABLE notes_new RENAME TO notes")

        // Index phải khớp @Entity ở version 2.
        connection.execSQL(
            """
            CREATE INDEX IF NOT EXISTS
                index_notes_accountId_modifiedAtEpochMs
            ON notes(accountId, modifiedAtEpochMs)
            """.trimIndent()
        )

        // Không chỉnh dữ liệu pending_ops; chỉ thêm index.
        connection.execSQL(
            """
            CREATE INDEX IF NOT EXISTS
                index_pending_ops_accountId_state_createdAtEpochMs
            ON pending_ops(accountId, state, createdAtEpochMs)
            """.trimIndent()
        )
    }
}
```

**Những điểm cần soi kỹ:**

1. `CREATE TABLE notes_new` tạo đúng cột, nullability và **composite primary key** mà entity mới mong đợi.
2. `INSERT INTO ... SELECT` chép **mọi hàng**, không chỉ note của tài khoản đang đăng nhập. Migration là chuyển đổi storage, không phải một màn hình đăng nhập.
3. `serverRevision = NULL` cho dữ liệu cũ vì không có trường tương đương trong v1. Không tự gán `"s5"` từ R1 vào note A/N01: `baseEtag` của một operation là điều kiện của một request, chưa chắc là current revision của note local.
4. `DROP TABLE notes` chỉ thực hiện **trong transaction** của migration. Nếu câu insert/constraint/DDL thất bại, Room rollback; không còn trạng thái bảng mới nửa vời.
5. Không thay tên bảng `pending_ops`, nên operation **R1** còn nguyên dữ liệu. Tạo index không chuyển owner hoặc làm operation được ACK.
6. Tên index phải khớp phần khai báo `@Entity(indices=...)`, nếu không Room có thể báo lỗi schema validation.
7. Method `migrate(connection: SQLiteConnection)` là kiểu API của **Room 2.8** với AndroidX SQLiteDriver; ở Room 3, chữ ký migration là **suspend**, và package import khác. Không sao chép lẫn hai đời API.

Room gọi migration **trong transaction**; bạn không cần mở/commit transaction thủ công trong `migrate`. Không có DAO được Room tạo sẵn để gọi bên trong migration vì database đang được đổi schema.

### 7.3. Tại sao không dùng INSERT OR REPLACE?

Đoạn code nguy hiểm:

```sql
-- SAI: coi noteId là duy nhất toàn bộ database.
INSERT OR REPLACE INTO notes_new(noteId, title, body)
SELECT noteId, title, body FROM notes;
```

Nó có thể khiến hai hàng cùng `N01` đè lên nhau nếu notes_new có primary key chỉ là `noteId`. **Vấn đề không thể chữa bằng cách chọn REPLACE thay vì ABORT**; phải xác định khóa nghiệp vụ đúng: `(accountId, noteId)`.

Trong ví dụ đúng, nếu v1 có hai hàng **cùng accountId và noteId** do thiếu unique constraint hoặc dữ liệu lỗi, câu INSERT sẽ báo lỗi primary key, khiến migration rollback. Điều này tốt hơn là âm thầm chọn một bản rồi làm mất bản còn lại. Cần kế hoạch hòa giải trước khi cho phép migration tạo dữ liệu mới.

### 7.4. Vì sao giữ nguyên pending_ops thay vì xóa rồi rebuild?

Nếu xóa `pending_ops` và chỉ copy note, R1 biến mất:
- app vẫn thấy `body = "Bản A sửa offline"` trong Room;
- nhưng backend không biết phiên bản sửa ấy;
- A có thể bị server overwrite vào lần download tiếp theo;
- người dùng tưởng thao tác đã hoàn tất.

Để giữ R1:
- không xóa pending_ops chỉ vì migration;
- không đổi `operationId="R1"`;
- không đổi `state="PENDING"` thành `SENT`/`ACKED`;
- không đổi `accountId` từ A thành tài khoản đang login;
- không sửa `baseEtag` theo `serverRevision` mới thêm;
- không sinh operation thứ hai giống R1 trong migration.

Một **index** mới trên pending_ops không thay đổi số dòng, vì thế là cách mở rộng nhẹ và kiểm thử được.

### 7.5. Transaction và crash consistency

Trình tự migration logic:

```text
BEGIN (do Room quản lý)
   CREATE notes_new
   COPY tất cả notes
   DROP notes cũ
   RENAME notes_new -> notes
   CREATE indexes
   validate schema
COMMIT nếu thành công
ROLLBACK nếu có lỗi
```

Đừng viết code xóa file database khi migration ném exception, hoặc dùng `fallbackToDestructiveMigration()` như một “cách dự phòng” cho app ghi chú thật. Nó có thể khiến **A/N01, B/N01 và R1 mất vĩnh viễn** nếu dữ liệu chưa được đồng bộ server.

Nếu dữ liệu không có accountId/không thể ánh xạ, báo lỗi có kiểm soát hoặc trì hoãn nâng cấp theo thiết kế sản phẩm; không cố thay thế bằng một tài khoản mặc định để qua bước validate.

## 8. Đăng ký migration trong Room database builder

Sau khi nâng cấp entity và viết `MIGRATION_1_2`, ứng dụng phải dùng đúng **tên file database cũ** và đăng ký migration khi tạo instance.

```kotlin
package com.example.learning.migrations

import android.content.Context
import androidx.room.Room
import androidx.sqlite.driver.AndroidSQLiteDriver

fun createNotesDatabase(context: Context): NotesDatabase =
    Room.databaseBuilder(
        context.applicationContext,
        NotesDatabase::class.java,
        "learning-notes.db"
    )
        .setDriver(AndroidSQLiteDriver())
        .addMigrations(MIGRATION_1_2)
        .build()
```

Nếu app v1 sử dụng file `"learning-notes.db"`, v2 **bắt buộc mở đúng file đó** để migration chạy. Đổi sang `"notes-v2.db"` có thể khiến Room tạo database **rỗng**, rồi nhóm phát triển hiểu nhầm rằng migration đã thành công dù không hề mở dữ liệu A, B và R1 cũ.

### 8.1. Khi nào migration được chạy?

- Thiết bị đã cài bản app v1 và chứa database version 1.
- Người dùng cập nhật ứng dụng có `@Database(version = 2)`.
- Room mở file database tồn tại, phát hiện cần tăng version.
- Room tìm đường đi `1 → 2` đã đăng ký, thực thi SQL migration và validate schema.
- Nếu thành công, mã DAO version 2 bắt đầu được sử dụng.

Nếu người dùng cài app **mới hoàn toàn**, Room tạo schema v2 trực tiếp; không cần chạy `MIGRATION_1_2` vì không có file v1 để chuyển đổi. Vì thế **cần hai loại test**: nâng cấp từ dữ liệu cũ và cài mới từ database trống.

### 8.2. Không đánh đồng “đã tạo database mới” với “đã migrate”

Sau nâng cấp, có thể kiểm tra `PRAGMA user_version` và dữ liệu thực tế, nhưng **user_version=2 chưa đủ**. Một database mới tạo cũng có version 2. Test đúng phải chứng minh:
- tồn tại hai hàng A/N01 và B/N01;
- nội dung tương ứng được giữ;
- R1 vẫn pending của A;
- schema v2 và indices đã được tạo.

**Không sử dụng**:

```kotlin
Room.databaseBuilder(
    context,
    NotesDatabase::class.java,
    "learning-notes.db"
)
    .fallbackToDestructiveMigration()
    .build()
```

Đây là **ví dụ không nên áp dụng** cho cơ sở dữ liệu có ghi chú hoặc lệnh offline chưa gửi. Nếu thiếu migration path, fallback có thể xóa/recreate bảng và làm mất cả R1, không có cách chắc chắn server khôi phục lại bản sửa chưa từng được upload.

### 8.3. Không tạo database nhiều lần trong Compose

Database nên nằm trong **application-level dependency container**, ví dụ Hilt `@Singleton`, để ViewModel/Repository dùng chung đúng dữ liệu. Không gọi `createNotesDatabase` trong thân composable vì mỗi lần recomposition có thể mở thêm database object và làm rối luồng ứng dụng.

Sơ đồ:

```text
Application / Hilt SingletonComponent
      |
      v
NotesDatabase v2
      |
      +-- NoteDao ------> NotesRepository ----> ViewModel ----> Compose
      |
      +-- PendingOpDao -> SyncCoordinator ----> WorkManager
```

Room migration xử lý lúc mở database; không cần tự gọi `MIGRATION_1_2.migrate(...)` bên trong Activity/ViewModel.

## 9. Những cách migration sai dẫn đến mất dữ liệu

### 9.1. Sai: lấy noteId làm khóa duy nhất

```sql
-- SAI cho app có hai tài khoản cùng noteId.
CREATE TABLE notes_new (
    noteId TEXT NOT NULL PRIMARY KEY,
    accountId TEXT NOT NULL,
    body TEXT NOT NULL
);
```

Vì A/N01 và B/N01 dùng chung noteId, lệnh copy sẽ:
- lỗi `UNIQUE constraint failed` nếu dùng INSERT thông thường; hoặc
- làm mất một note nếu người viết dùng `INSERT OR REPLACE` để “cho qua lỗi”.

Khóa đúng trong tình huống này: **`PRIMARY KEY(accountId, noteId)`**.

### 9.2. Sai: lọc theo tài khoản đang đăng nhập khi copy

```sql
-- SAI: migration chỉ giữ dữ liệu tài khoản đang dùng.
INSERT INTO notes_new(...)
SELECT ...
FROM notes
WHERE accountId = 'A';
```

Nếu B cũng từng đăng nhập trên thiết bị, hàng B/N01 sẽ bị loại mất. Migration phải chuyển **toàn bộ dữ liệu hợp lệ** trong database. UI và DAO **mới** sẽ lọc tài khoản ở lúc đọc/ghi, không phải thay đổi dữ liệu của tài khoản khác lúc nâng cấp schema.

### 9.3. Sai: tự thêm accountId vào R1 theo noteId

```text
R1.noteId = N01
Tìm ghi chú WHERE noteId = N01 LIMIT 1
Chọn accountId của hàng tìm được
```

Nếu cả A và B có N01, cách này không xác định được owner; thứ tự hàng SQLite không bảo đảm tài khoản nào xuất hiện đầu tiên. Có thể đưa nội dung A lên API dưới token B — **lỗi ranh giới bảo mật**.

### 9.4. Sai: xóa pending_ops vì app đã có cấu trúc mới

```sql
-- SAI nếu R1 chưa được gửi:
DELETE FROM pending_ops;
```

Đổi schema không phải ACK từ server. Việc R1 chưa gửi là một **state nghiệp vụ có giá trị**, cần sống qua cập nhật ứng dụng và lần khởi động mới.

### 9.5. Sai: đánh dấu R1 là đã đồng bộ

```sql
-- SAI:
UPDATE pending_ops SET state='ACKED';
```

R1 không trở thành ACK chỉ vì bản app mới đọc được nó. Chỉ coordinator xử lý được response server phù hợp mới được cập nhật state theo một transaction Room.

### 9.6. Sai: migration dùng tài nguyên mạng

```kotlin
// KHÔNG đưa các lời gọi sau vào Migration.migrate:
api.updateNote(...)
workManager.enqueue(...)
authRepository.refreshToken()
```

Migration cần hoàn tất nhanh, có tính xác định và không phụ thuộc mạng. R1 được gửi **sau khi** schema v2 mở thành công và một phiên đăng nhập A hợp lệ có thể cung cấp credential.

### 9.7. Sai: đổi ID operation khi update app

```text
v1: R1 = một operation sửa N01 của A
v2: migration sinh UUID mới R2 cho cùng nội dung
```

Nếu server có thể đã xử lý R1 nhưng ACK bị mất, operation mới R2 có thể tạo một tác động thứ hai hoặc gặp conflict khác. Giữ **operationId ổn định** xuyên migration và xuyên retry là quy tắc thiết yếu của outbox.

## 10. Sau migration: tiếp tục đồng bộ R1 bằng đúng tài khoản A

### 10.1. Migration không tự chạy Worker thay người dùng

Sau khi Room mở thành công, ứng dụng có thể:
1. Khôi phục phiên đăng nhập hiện tại.
2. Xác định accountId của phiên đó từ hệ thống xác thực.
3. Đọc pending operations **chỉ thuộc tài khoản đó**.
4. Lập lịch WorkManager nếu có operation cần xử lý và mạng phù hợp.
5. Dùng operationId và baseEtag cũ cho HTTP request.
6. Chỉ ghi ACK sau server xác nhận theo contract.

Nếu phiên hiện tại là **B**, R1 phải **vẫn nằm chờ** trong database của A, không bị gửi với token B và không bị xóa. Khi người dùng đăng nhập A trở lại, coordinator có thể tìm và gửi R1.

### 10.2. HTTP request minh họa cho R1

R1 được **giả định là UPDATE** của A/N01. Khi đã có credential A, một request có thể là:

```http
PATCH /v1/notes/N01 HTTP/1.1
Authorization: Bearer <access-token-cua-A>
If-Match: "s5"
Idempotency-Key: R1
Content-Type: application/json

{"body":"Bản A sửa offline"}
```

- `If-Match: "s5"` từ `baseEtag` **đã lưu trong R1**; không tự cập nhật sau migration.
- `Idempotency-Key: R1` giữ nguyên khi retry timeout, lỗi mạng hay app restart.
- Backend xác định **tài khoản A qua token** và chỉ thao tác trong namespace của A. Nó không được dựa vào noteId N01 đơn lẻ trên toàn hệ thống.
- Đây là **hợp đồng API đề xuất**. Response có thể là 200/204 cho thành công, 412 nếu ETag stale, 401 cho phiên hết hạn… tùy backend đã định nghĩa.

Nếu response là `412 Precondition Failed`, không tự thay `"s5"` bằng ETag mới rồi gửi lại nội dung R1. Cần giữ state xung đột để người dùng hoặc quy tắc merge của sản phẩm quyết định; quan trọng là **R1 không biến mất** khi server chưa chấp nhận.

### 10.3. Repository phải lọc accountId theo credential

Ví dụ một coordinator được thiết kế để không truyền R1 sang tài khoản khác:

```kotlin
package com.example.learning.migrations

interface ActiveAccount {
    suspend fun currentAccountId(): String?
}

class PendingSyncSelector(
    private val activeAccount: ActiveAccount,
    private val dao: PendingOpDao
) {
    suspend fun pendingForSignedInAccount(): List<PendingOpEntity> {
        val signedIn = activeAccount.currentAccountId()
            ?: return emptyList()

        return dao.listPending(signedIn)
            .filter { it.accountId == signedIn }
    }
}
```

Đoạn trên chỉ là **lớp chọn operation**, không thực hiện HTTP. `filter` ở Kotlin là lớp phòng vệ bổ sung; **điều kiện quan trọng nhất nằm ở SQL DAO**:

```sql
SELECT *
FROM pending_ops
WHERE accountId = :accountId
  AND state = 'PENDING'
ORDER BY createdAtEpochMs ASC, operationId ASC;
```

Trong sản phẩm thật, cần kiểm tra lại phiên đăng nhập **ngay trước mỗi request** và xử lý thay đổi tài khoản trong khi Worker đang chạy. Credential phải phù hợp owner của operation; không lấy một token mới của B rồi gọi API cho operation của A.

### 10.4. Tại sao không gửi toàn bộ pending_ops sau upgrade?

Ứng dụng đa tài khoản có thể giữ operation của nhiều phiên cũ. Câu query:

```sql
SELECT * FROM pending_ops WHERE state='PENDING';
```

trả cả thao tác chưa gửi của A và tài khoản khác. Nếu WorkManager chỉ có token B, gửi toàn bộ là **sai**. Cần:
- scope dữ liệu pending theo accountId;
- credential tương ứng với accountId;
- chính sách giữ hoặc xóa local data khi logout;
- không gửi dữ liệu A qua credential B;
- tránh log payload và access token.

Điều này vẫn đúng nếu hai tài khoản trùng noteId N01; note ID không bao giờ đủ để quyết định owner.

### 10.5. WorkManager và giới hạn “chính xác một lần”

WorkManager thích hợp với đồng bộ offline vì có thể lập lịch lại và retry. Nhưng **WorkManager không hứa HTTP được gửi đúng một lần**. Giả sử server đã cập nhật A/N01 nhưng điện thoại mất mạng trước khi nhận response. R1 vẫn PENDING; Worker gửi lại **cùng operationId=R1**. Backend phải có xử lý idempotency hoặc định nghĩa rõ semantics của mutation để tránh duplicate side effects.

Có thể mô tả pipeline:

```text
WorkManager Worker
    |
    v
Xác nhận tài khoản đang hoạt động = A
    |
    v
PendingOpDao.listPending("A")
    |
    v
Đọc R1, giữ payload/baseEtag/operationId nguyên
    |
    v
PATCH với token A, Idempotency-Key R1
    |
    +-- 2xx theo contract -> Room transaction ACK R1
    |
    +-- 412/409 -> giữ R1, đánh dấu CONFLICT cần xử lý
    |
    +-- 401 -> không gửi tiếp, chờ auth hợp lệ của A
    |
    +-- timeout/5xx/429 -> giữ R1, retry/backoff
```

### 10.6. ACK trong Room phải đúng cặp account + operation

DAO có method:

```kotlin
@Query(
    "UPDATE pending_ops SET state = 'ACKED' " +
    "WHERE accountId = :accountId AND operationId = :operationId " +
    "AND state = 'PENDING'"
)
suspend fun acknowledge(
    accountId: String,
    operationId: String
): Int
```

Nếu trả `1`, operation đã được cập nhật từ PENDING sang ACKED. Nếu trả `0`, phải kiểm tra vì operation có thể bị xử lý bởi worker khác hoặc không thuộc account. Không được “ACK tất cả operation có noteId = N01”, vì sẽ tác động nhầm tới tài khoản khác.

Trong ứng dụng production, thao tác ACK thường đi cùng việc cập nhật server revision của note bằng **Room transaction**. Nhưng phản hồi server phải được ánh xạ theo **(accountId,noteId)** và operation ID, tránh ghi version của A/N01 lên B/N01.

## 11. Kiểm tra dữ liệu trước và sau migration

Một migration được Room xác nhận schema đúng vẫn có thể **làm mất dữ liệu nghiệp vụ** nếu câu SQL sai logic. Cần kiểm tra cả cardinality lẫn ownership, payload và state.

### 11.1. Những truy vấn SQL nên có trong test

**Kiểm tra hai note trùng ID nhưng khác account:**

```sql
SELECT accountId, noteId, title, body
FROM notes
WHERE noteId = 'N01'
ORDER BY accountId;
```

Kết quả kỳ vọng:

```text
A | N01 | Ghi chú A | Bản A sửa offline
B | N01 | Ghi chú B | Nội dung riêng B
```

**Kiểm tra tổng số note có N01:**

```sql
SELECT COUNT(*) FROM notes WHERE noteId = 'N01';
-- Kỳ vọng: 2
```

**Kiểm tra R1:**

```sql
SELECT operationId, accountId, noteId, kind, payloadJson,
       baseEtag, state
FROM pending_ops
WHERE operationId = 'R1';
```

Kỳ vọng operation A/N01, `kind=UPDATE`, payload ban đầu, `baseEtag='"s5"'` và `state='PENDING'`.

**Kiểm tra không tạo operation bản sao:**

```sql
SELECT COUNT(*)
FROM pending_ops
WHERE accountId = 'A' AND noteId = 'N01';
-- Với bộ dữ kiện ví dụ: 1
```

**Kiểm tra schema có composite key:**

```sql
PRAGMA table_info('notes');
```

Trong SQLite, cột `accountId` và `noteId` phải có thứ tự `pk` tương ứng **1** và **2**. `localRowId` không còn trong schema v2 theo giả định bài này.

### 11.2. Kiểm tra bản ghi theo đúng owner

```sql
SELECT body FROM notes
WHERE accountId='A' AND noteId='N01';

SELECT body FROM notes
WHERE accountId='B' AND noteId='N01';
```

Hai kết quả **khác nhau**. Không lấy `SELECT body ... WHERE noteId='N01' LIMIT 1` để “chứng minh A/N01 còn”, vì không xác định account được đọc.

### 11.3. Kiểm tra toàn bộ dữ liệu, không chỉ R1

Ngoài tình huống chính, bộ migration test cần thêm:
- A/N02 và B/N03 với noteId khác;
- note đã xóa mềm có `deletedAtEpochMs != null`;
- nhiều operation pending cùng account, khác thời điểm;
- operation đã ACK trong v1 (không được tự biến thành PENDING);
- tên/nội dung có dấu tiếng Việt, dấu nháy đơn và ký tự Unicode;
- database v1 rỗng;
- số lượng bản ghi lớn để phát hiện query quá chậm;
- một bản v1 lỗi có cặp `(accountId,noteId)` trùng, nếu hệ thống thật từng cho phép.

Nếu còn bảng khác dùng foreign key đến `notes.localRowId`, migration v1 → v2 **không thể chỉ áp dụng SQL ở mục 7**. Cần thiết kế chuyển khóa các bảng liên quan, kiểm tra referential integrity và test riêng. Bài mẫu chủ động giả định **không có foreign key phụ thuộc localRowId**.

### 11.4. Test tiêu cực: chỉ có noteId không đủ để ghép R1

Giả sử bảng cũ `pending_ops` **không có accountId**:

```text
pending_ops:
R1 | noteId=N01 | kind=UPDATE | state=PENDING

notes:
A | N01
B | N01
```

Không có cách duy nhất để xác định R1 thuộc A hay B từ hai bảng này. Nếu không có thêm provenance được lưu ở local DB/file/account partition hoặc record signed khác, **không được gắn R1 ngẫu nhiên**.

Đây là **một tình huống dữ liệu khác**, không áp dụng cho schema giả định đủ thông tin của phần code. Nó cần thiết kế khôi phục riêng thay vì chỉ “thêm accountId NOT NULL DEFAULT 'A'”.

## 12. Kiểm thử MigrationTestHelper từ v1 sang v2

AndroidX Room cung cấp `MigrationTestHelper`. Nó tạo database ở **schema phiên bản cũ**, chạy các migration được đăng ký, rồi kiểm tra schema mới. Tuy nhiên, để biết migration có giữ dữ liệu hay không, **phải tự seed dữ liệu v1 và truy vấn sau khi migrate**.

### 12.1. Những điều kiện trước khi copy code test

- Project có `androidx.room:room-testing` trong `androidTestImplementation`.
- Có AndroidX Test/JUnit 4/coroutines-test và test runner phù hợp.
- Exported schema JSON **v1** được tạo từ một bản thực sự có schema ở mục 4, được lưu trong thư mục schema assets của test. Không tạo schema v1 giả từ entity v2.
- Exported schema **v2** tồn tại và tương ứng với `@Database(version = 2)`, entity và index ở mục 5.
- Nếu cấu hình Room Gradle Plugin, đường schema đã được đưa vào AndroidTest assets đúng theo plugin/version dự án.
- Test chạy trên emulator/thiết bị; đây là ví dụ **Room 2.8 + SQLiteDriver**, không phải chữ ký Room 3.

### 12.2. Test giữ cả hai ghi chú và R1

Tạo file `src/androidTest/java/com/example/learning/migrations/NotesMigrationTest.kt`:

```kotlin
package com.example.learning.migrations

import androidx.room.testing.MigrationTestHelper
import androidx.sqlite.SQLiteConnection
import androidx.sqlite.driver.AndroidSQLiteDriver
import androidx.sqlite.execSQL
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesMigrationTest {
    private val instrumentation =
        InstrumentationRegistry.getInstrumentation()

    private val dbFile = instrumentation.targetContext
        .getDatabasePath("notes-migration-test.db")

    @get:Rule
    val helper = MigrationTestHelper(
        instrumentation = instrumentation,
        databaseClass = NotesDatabase::class,
        driver = AndroidSQLiteDriver(),
        file = dbFile
    )

    private fun count(db: SQLiteConnection, sql: String): Long =
        db.prepare(sql).use { stmt ->
            check(stmt.step())
            stmt.getLong(0)
        }

    private fun text(db: SQLiteConnection, sql: String): String =
        db.prepare(sql).use { stmt ->
            check(stmt.step())
            stmt.getText(0)
        }

    @Test
    fun migrate1To2PreservesBothN01AndPendingR1() = runTest {
        // Helper tạo schema V1 từ JSON export của bản cũ.
        val old = helper.createDatabase(1)
        try {
            old.execSQL(
                """
                INSERT INTO notes(
                    localRowId, accountId, noteId, title, body,
                    modifiedAtEpochMs, deletedAtEpochMs
                ) VALUES
                    (11,'A','N01','Ghi chú A','Bản A sửa offline',1000,NULL),
                    (12,'B','N01','Ghi chú B','Nội dung riêng B',2000,NULL)
                """.trimIndent()
            )
            old.execSQL(
                """
                INSERT INTO pending_ops(
                    operationId,accountId,noteId,kind,payloadJson,
                    baseEtag,createdAtEpochMs,state
                ) VALUES (
                    'R1','A','N01','UPDATE',
                    '{"body":"Bản A sửa offline"}',
                    '"s5"',3000,'PENDING'
                )
                """.trimIndent()
            )
        } finally {
            old.close()
        }

        // Helper chạy MIGRATION_1_2 và validate schema V2.
        val migrated = helper.runMigrationsAndValidate(
            version = 2,
            migrations = listOf(MIGRATION_1_2)
        )
        try {
            assertEquals(
                2L,
                count(migrated, "SELECT COUNT(*) FROM notes WHERE noteId='N01'")
            )
            assertEquals(
                "Bản A sửa offline",
                text(
                    migrated,
                    "SELECT body FROM notes " +
                    "WHERE accountId='A' AND noteId='N01'"
                )
            )
            assertEquals(
                "Nội dung riêng B",
                text(
                    migrated,
                    "SELECT body FROM notes " +
                    "WHERE accountId='B' AND noteId='N01'"
                )
            )
            assertEquals(
                1L,
                count(
                    migrated,
                    "SELECT COUNT(*) FROM pending_ops " +
                    "WHERE operationId='R1' AND accountId='A' " +
                    "AND noteId='N01' AND kind='UPDATE' " +
                    "AND state='PENDING'"
                )
            )
            assertEquals(
                """{"body":"Bản A sửa offline"}""",
                text(
                    migrated,
                    "SELECT payloadJson FROM pending_ops " +
                    "WHERE operationId='R1'"
                )
            )
            assertEquals(
                "\"s5\"",
                text(
                    migrated,
                    "SELECT baseEtag FROM pending_ops " +
                    "WHERE operationId='R1'"
                )
            )
            assertEquals(
                1L,
                count(
                    migrated,
                    "SELECT COUNT(*) FROM pending_ops"
                )
            )
            assertEquals(
                2L,
                count(
                    migrated,
                    "SELECT COUNT(*) FROM notes " +
                    "WHERE noteId='N01' AND serverRevision IS NULL"
                )
            )
        } finally {
            migrated.close()
        }
    }
}
```

**Điều test chứng minh:**
- hai hàng cùng N01 nhưng khác account còn nguyên;
- note A không bị ghi đè bằng nội dung note B;
- R1 còn đúng một hàng của A/N01;
- `payloadJson` và `baseEtag` giữ nguyên;
- R1 chưa bị chuyển sang ACKED;
- trường `serverRevision` mới được để **null**, không bịa một server version.

**Điều test chưa chứng minh:** Worker thực sự gửi đúng token A, HTTP 412 được xử lý hợp lệ hay dữ liệu server đã đồng bộ. Các tính chất đó cần integration/contract test ở những tầng tương ứng.

### 12.3. Vì sao không viết v1 bằng entity v2 trong test?

Khi `MigrationTestHelper.createDatabase(1)` mở schema v1, DAO được compiler sinh từ **entity v2** có khóa tổng hợp và trường `serverRevision`. Gọi DAO v2 để seed database v1 là sai vì chúng không có cùng schema.

Vì thế test dùng **SQL v1 trực tiếp** qua `SQLiteConnection`, chỉ sau migration mới có thể dùng DAO v2. Đây là lý do dữ liệu fixture phải đi qua con đường thật của bản cũ, không đi tắt bằng Room DAO mới.

### 12.4. Kiểm thử cài mới và đường nâng cấp nhiều phiên bản

Ngoài 1 → 2:
- **Fresh install v2:** tạo RoomDatabase trực tiếp, kiểm tra composite key và index hoạt động.
- **Re-open v2:** đóng database đã migrate, mở lại bằng builder có `addMigrations`, kiểm tra R1 không bị tạo trùng hoặc tự đổi state.
- **Version chain:** nếu sản phẩm có v1 → v2 → v3, test đầy đủ từ **v1 lên phiên bản mới nhất**, không chỉ v2 → v3.
- **Không cùng một ID toàn cục:** chèn cùng noteId N01 vào hai account trên v2, kiểm tra vẫn được.
- **Unique trong cùng account:** cố chèn A/N01 lần hai, phải bị constraint từ chối nếu không có policy upsert.
- **Account isolation:** DAO `observeVisibleNotes("B")` không bao giờ hiển thị body của A/N01; `listPending("B")` không trả R1.
- **Dữ liệu bất thường:** accountId trống, payload invalid, duplicate logical key hoặc thiếu metadata phải có chính sách phát hiện và xử lý rõ.

Nếu migration chạm tới dữ liệu người dùng, nên test cả cài mới lẫn cập nhật từ nhiều đường phát hành cũ được hỗ trợ.

### 12.5. Kiểm thử schema khác kiểm thử nghiệp vụ

| Test | Room/SQLite xác nhận | Việc cần assert thêm |
| --- | --- | --- |
| `runMigrationsAndValidate` | Schema cuối phù hợp Room entity mới | **Không tự đảm bảo** R1 còn nguyên |
| SELECT COUNT | Số hàng | Không đủ nếu dữ liệu A/B bị hoán đổi |
| SELECT theo owner | Truy vấn tách A/N01 và B/N01 | So sánh content/metadata đúng |
| R1 state check | Operation tồn tại | Xác minh account, note, kind, payload, baseEtag |
| WorkManager integration | Job được lập lịch | Kiểm tra auth account A, retry và ACK |
| Backend contract test | API xử lý operation | Không ghi trùng request, không cho sửa sai tài khoản |

Để tự tin phát hành, cần kết hợp **test schema + test dữ liệu + test account isolation + test đồng bộ**.

## 13. Khi dữ liệu v1 thiếu thông tin để gắn R1 với A

### 13.1. Không suy owner từ noteId

Giả sử thực tế:
- bảng notes cũ chứa A/N01 và B/N01;
- hàng outbox R1 chỉ có `noteId='N01'` và `payloadJson`;
- không có `accountId`, partition identifier hay account provenance được lưu kèm.

Khi đó migration không thể biết R1 thuộc account nào. **Không được**:
- mặc định R1 là của account A vì A đang đăng nhập;
- đọc một note `LIMIT 1` theo N01 để gán owner;
- gửi R1 vào tất cả tài khoản rồi “xem tài khoản nào thành công”;
- xóa R1 để việc migration qua validation;
- biến R1 thành ACKED mà chưa gọi server.

### 13.2. Hướng xử lý an toàn

Cách giải quyết tùy sản phẩm, nhưng có thể:
1. Dừng rollout hoặc giữ database nguyên trạng nếu migration không thể xác định ownership.
2. Nếu có nguồn provenance **đáng tin và đã được persist** (ví dụ database file riêng mỗi tài khoản, bảng mapping ký bởi phiên đăng nhập cũ), dùng nguồn đó để ánh xạ theo quy tắc kiểm thử được.
3. Nếu không có nguồn đáng tin, sao lưu **raw operation** vào một vùng **quarantine local** có kiểm soát truy cập (chỉ khi migration đã được thiết kế schema và privacy phù hợp), đánh dấu `NEEDS_RECONCILIATION`, **không tự gửi**.
4. Cho người dùng/đội vận hành một quy trình đối chiếu tài khoản, giải quyết nội dung và xác nhận theo quyền hợp lệ.
5. Không đưa payload nhạy cảm vào log phân tích để “đoán owner”.

Những bước này là **phương án kiến trúc**, không phải đoạn migration SQL ở mục 7 có thể tự xử lý. Trên app đã phát hành, thiết kế recovery phải có trước khi migration làm biến mất định danh cũ.

### 13.3. Trường hợp không được thay đổi ý nghĩa R1

Ở bộ dữ kiện giả định của bài, R1 **là UPDATE**. Nếu hệ thống thật định nghĩa R1 là `DELETE`, `CREATE` hoặc một operation phức tạp có nhiều bước, phải tôn trọng **kind thực tế**; migration chỉ nên giữ raw command hoặc chuyển đổi contract khi đã có spec. Đổi R1 từ DELETE sang UPDATE vì code mới chỉ biết UPDATE là **lỗi dữ liệu**, dù schema Room không báo lỗi.

## 14. Phát hành migration an toàn trên Android

### 14.1. Trước khi phát hành

- Lưu và kiểm tra schema export **v1**; xác nhận schema thật giống dữ liệu mẫu hoặc điều chỉnh migration cho khớp.
- Xác minh có đủ account provenance cho notes và pending operations.
- Lập test fixture có **A/N01**, **B/N01** và **R1 PENDING của A**, giữ đúng payload.
- Test migration trên nhiều bản Android/thiết bị đại diện; chú ý tốc độ với database lớn.
- Kiểm tra migration có đường đi từ **mọi phiên bản Room đã từng phát hành mà app còn hỗ trợ**.
- Kiểm thử offline hoàn toàn (máy không có mạng) để chứng minh migration không phụ thuộc server.
- Kiểm tra schema cuối bằng Room, số hàng và dữ liệu thực tế.
- Kiểm tra auth khi người dùng chuyển tài khoản và Worker khởi động lại.

### 14.2. Trong rollout

Với phát hành trên Google Play, cân nhắc **staged rollout** và theo dõi:
- lỗi Room migration/schema validation;
- thời gian mở database đầu tiên;
- số operation pending trước/sau khi nâng cấp (chỉ metadata, không log payload);
- tỷ lệ operation bị giữ PENDING lâu và lỗi retry;
- lỗi 401/409/412 trong đồng bộ, phân chia theo category an toàn;
- dấu hiệu cặp accountId/noteId bị thiếu hoặc duplicate không hợp lệ.

Không log nội dung ghi chú, bearer token, ETag nhạy cảm, hoặc mã định danh tài khoản rõ ràng vào telemetry nếu không có nhu cầu và kiểm soát phù hợp.

### 14.3. Nếu migration thất bại?

Một migration lỗi phải **không xóa dữ liệu cũ**. Ở tầng ứng dụng:
1. Không gọi destructive fallback để “cho app mở”.
2. Bắt và ghi nhận lỗi **metadata an toàn**, báo trạng thái cần khắc phục.
3. Cân nhắc cơ chế hỗ trợ xuất/khôi phục dữ liệu theo chính sách bảo mật đã định.
4. Phát hành bản sửa migration sau khi có test fixture tái hiện.
5. Nhớ rằng đưa APK cũ trở lại **không nhất thiết** đọc được database mới đã nâng version. Rollback phiên bản ứng dụng và rollback database là hai việc khác nhau.

### 14.4. Crash giữa lúc migration và giữa lúc gửi R1

Hai tình huống độc lập:

- **Crash trong migration:** SQLite transaction của migration rollback; nếu chưa commit, dữ liệu v1 vẫn cần được bảo vệ và sẽ được xử lý lại theo quy trình mở database.
- **Crash sau migration nhưng trước upload R1:** database v2 đã có A/N01, B/N01 và R1 PENDING; Worker có thể tiếp tục về sau.
- **Crash sau khi server xử lý R1 nhưng trước ACK local:** R1 vẫn PENDING; retry phải giữ `operationId="R1"` và server xử lý idempotent.
- **Crash sau ACK:** R1 có state ACKED (hoặc được loại khỏi outbox theo chính sách) và local state liên quan đã được ghi transaction; không tự gửi lại operation cũ.

Các tình huống cần test riêng, không giả định một giao dịch SQLite có thể bao trùm cả database local và HTTP server.

## 15. Lỗi thường gặp khi nâng cấp Room đa tài khoản

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Sau nâng cấp chỉ còn một note `N01` | Dùng `noteId` làm khóa duy nhất hoặc `INSERT OR REPLACE` | Chọn `PRIMARY KEY(accountId,noteId)`; kiểm tra cardinality 2 |
| A đọc được nội dung ghi chú của B | Query DAO chỉ có `WHERE noteId=:noteId` | Bắt buộc filter `accountId` cho mọi query note |
| R1 biến mất sau upgrade | Migration/drop table hoặc destructive fallback xóa outbox | Giữ `pending_ops`, test payload/state/operationId |
| R1 bị chuyển sang ACKED dù chưa gửi | Migration “dọn” hàng đợi | Không biến trạng thái đồng bộ trong schema migration |
| R1 bị gửi bằng token B | Worker lấy mọi pending ops nhưng auth hiện tại là B | Chỉ sync operations thuộc account đang xác thực và recheck account trước HTTP |
| R1 trở thành operation mới R2 | Worker/migration tạo idempotency key mới | Giữ operationId ổn định qua migration và retry |
| App mở database mới trống | Tên file DB đổi giữa v1 và v2 | Dùng chính tên DB của bản phát hành cũ |
| `Migration didn't properly handle...` | SQL tạo cột/index/nullability khác entity v2 | So sánh Room exported schema, sửa DDL cho khớp |
| `A migration from 1 to 2 was required` | Quên `addMigrations(MIGRATION_1_2)` hoặc chưa có đường đi | Đăng ký đầy đủ các migration được hỗ trợ |
| Test migration báo không tìm thấy schema v1 | Chưa export/check in file schema lịch sử | Lấy schema từ bản đã phát hành, cấu hình test assets |
| Dữ liệu tồn tại nhưng `PRIMARY KEY` copy lỗi | Dữ liệu legacy có cặp `(accountId,noteId)` trùng | Không silently REPLACE; xử lý duplicate có chủ đích trước rollout |
| Index bị Room báo lệch | Tên hoặc thứ tự cột index khác `@Entity` | Khai báo cùng index trong entity và migration |
| R1 không gửi sau khi A đăng nhập | Không có trigger WorkManager sau upgrade/login | Khi auth A hợp lệ, kiểm tra outbox rồi lập lịch sync |
| R1 bị server trả 412 | ETag đã lỗi thời hoặc đối tượng bị đổi từ nơi khác | Giữ operation ở trạng thái xung đột, không tự nâng version rồi retry |
| R1 gửi thành công hai lần với hai side effect | Backend thiếu idempotency hoặc Worker đổi key | Dùng cùng `R1` và backend contract chống lặp |
| App crash giữa migration và bảng mới còn dở | Migration làm thay đổi ngoài transaction hoặc fallback/side effect khác | Dùng Room migration transaction, không tự chạy mã DB ngoài quy trình |
| ServerRevision mới không giống A/B mong đợi | Migration tự lấy `baseEtag` của R1 làm revision hiện tại | Để nullable nếu không có bằng chứng server revision chính xác |
| Lúc logout dữ liệu A biến mất không rõ lý do | Chính sách xóa local data lẫn với migration schema | Tách trách nhiệm migration khỏi policy logout; lưu/giải quyết outbox an toàn |
| Room 2.x code không biên dịch khi dùng Room 3 | Trộn `androidx.room` và `androidx.room3`, signature migrate khác | Chọn đúng version/package và theo tài liệu migration tương ứng |
| Test xanh nhưng release vẫn làm mất ghi chú | Test chỉ xác minh schema, không seed A/B/R1 | Test dữ liệu thực với cả cặp account và operation pending |

**Hướng điều tra hiệu quả:** (1) xác minh tên DB được mở, (2) schema export v1 và v2, (3) số hàng trước/sau, (4) mapping `accountId/noteId`, (5) pending operations và payload, (6) đường migration được đăng ký, (7) tài khoản auth khi Worker chạy. Không bắt đầu bằng việc đổi sang `REPLACE` hay destructive fallback.

## 16. Bài tập thực hành: bảo toàn N01 và R1 khi nâng cấp Room

**Tình huống:** Một thiết bị Android đã từng được sử dụng bởi hai tài khoản A và B. Cả hai có ghi chú tên ID N01 nhưng nội dung khác nhau. Tài khoản A sửa offline và lưu một thao tác đồng bộ R1 chưa gửi; ngay sau đó người dùng cập nhật ứng dụng từ schema Room v1 sang v2.

### 16.1. Dữ kiện

**Schema trước nâng cấp (v1):**
- `notes`: `localRowId` làm primary key, các cột `accountId`, `noteId`, `title`, `body`, `modifiedAtEpochMs`, `deletedAtEpochMs`.
- `pending_ops`: `operationId` làm primary key, các cột `accountId`, `noteId`, `kind`, `payloadJson`, `baseEtag`, `createdAtEpochMs`, `state`.
- Có unique index trên `notes(accountId,noteId)`.
- Không có foreign key từ bảng khác đến `localRowId` (giả định để bài tập đủ dữ kiện).

**Bản ghi chính:**

| Hàng | accountId | noteId | Nội dung | Các dữ kiện khác |
| --- | --- | --- | --- | --- |
| Note 1 | A | N01 | “Bản A sửa offline” | `localRowId=11`, `modifiedAtEpochMs=1000` |
| Note 2 | B | N01 | “Nội dung riêng B” | `localRowId=12`, `modifiedAtEpochMs=2000` |
| Operation | A | N01 | R1 sửa bản A | `operationId=R1`, `kind=UPDATE`, `payloadJson={"body":"Bản A sửa offline"}`, `baseEtag='"s5"'`, `createdAtEpochMs=3000`, `state=PENDING` |

**Mục tiêu v2:**
- `notes` dùng `PRIMARY KEY(accountId,noteId)`;
- thêm `serverRevision TEXT NULL`;
- giữ toàn bộ `pending_ops`;
- index mới `notes(accountId,modifiedAtEpochMs)` và `pending_ops(accountId,state,createdAtEpochMs)`;
- không thực hiện mạng trong migration.

Mốc thời gian 1000/2000/3000 đều là milliseconds giả lập; không cần chuyển sang ngày lịch trong bài làm.

### 16.2. Phần A — thiết kế và viết migration

1. Vẽ hai bảng trước/sau, khoanh rõ khóa cũ và khóa mới.
2. Khai báo `NoteEntity` với composite key và `PendingOpEntity` với `operationId`.
3. Viết `@Database(version=2, exportSchema=true)` có cả hai entities.
4. Viết `MIGRATION_1_2` theo thứ tự: tạo `notes_new`, copy hai note, drop bảng notes cũ, rename bảng, tạo index.
5. Giải thích vì sao câu copy **không dùng** `GROUP BY noteId` hoặc `INSERT OR REPLACE`.
6. Đảm bảo migration **không** UPDATE/DELETE các hàng trong `pending_ops`.
7. Đăng ký migration bằng builder cùng tên file database mà app v1 sử dụng.
8. Không dùng destructive migration fallback.

### 16.3. Phần B — kiểm thử dữ liệu

1. Dùng schema export v1 và `MigrationTestHelper` để tạo database cũ.
2. Seed hai note và một operation R1 theo dữ kiện.
3. Chạy migration, validate schema v2.
4. Kiểm tra `COUNT(noteId='N01') == 2`.
5. Kiểm tra query `(A,N01)` trả “Bản A sửa offline”.
6. Kiểm tra query `(B,N01)` trả “Nội dung riêng B”.
7. Kiểm tra R1 vẫn có đúng `operationId`, `accountId`, `noteId`, `kind`, `payloadJson`, `baseEtag`, `state`.
8. Kiểm tra số operation vẫn là **1**, chưa phát sinh R2.
9. Đóng database đã migrate rồi mở lại v2; dữ liệu vẫn còn.
10. Test tạo database v2 hoàn toàn mới, có thể chèn A/N01 và B/N01 như hai note độc lập.

### 16.4. Phần C — tiếp tục sync R1

1. Giả lập **đang đăng nhập B** sau nâng cấp. Xác nhận `listPending("B")` **không** trả R1.
2. Đổi sang **đăng nhập A**. Xác nhận `listPending("A")` có R1.
3. Gửi PATCH cho A/N01 với `If-Match: "s5"` và `Idempotency-Key: R1`.
4. Giả lập mất response sau khi server đã commit; thử lại **R1**, không tạo R2.
5. Khi server trả ACK hợp lệ, chuyển R1 sang ACKED qua Room transaction.
6. Giả lập HTTP 412, bảo đảm R1 không bị ACK và bản A/N01 không bị ghi đè bằng dữ liệu không kiểm soát.
7. Xác minh không có request nào dành cho B/N01 được phát từ R1.

**Lưu ý:** Các bài test phần C cần một mock backend hoặc contract test giả lập, không thể chỉ chạy `MigrationTestHelper` để xác minh HTTP/auth.

### 16.5. Các ca độc lập để tự phân tích

**Ca 1 — Thiếu accountId trong R1:** `pending_ops` chỉ còn `R1,N01,UPDATE`. Trong khi A và B cùng N01, có thể tự gắn R1 vào A không? **Không**; cần nguồn provenance độc lập hoặc chiến lược quarantine/reconciliation.

**Ca 2 — Trùng logical key trong cùng tài khoản:** Dữ liệu cũ có **hai hàng A/N01** do index bị thiếu. `INSERT INTO notes_new` gặp lỗi composite key. Có được sửa bằng `REPLACE` không? **Không** nếu chưa có chính sách xác định bản nào là dữ liệu đúng và cách bảo toàn outbox.

**Ca 3 — B đang đăng nhập khi app mới khởi động:** R1 thuộc A vẫn PENDING. Không gửi bằng token B; không coi app upgrade là ACK.

**Ca 4 — Server đã nhận R1 nhưng ACK bị mất:** R1 vẫn PENDING local. Retry cùng idempotency key, backend cần giữ kết quả operation/semantics phù hợp.

**Ca 5 — R1 thực tế là DELETE thay vì UPDATE:** Không sửa nghĩa của operation chỉ vì bài mẫu dùng UPDATE. Migration phải bảo toàn kind/payload thực; tầng đồng bộ xử lý theo contract tương ứng.

Các ca này **độc lập**: không cộng dồn tình huống duplicate key với tình huống thiếu owner vào cùng một dữ kiện khi không được yêu cầu.

### 16.6. Bảng tự đánh giá

| Tiêu chí | Kết quả cần đạt |
| --- | --- |
| Hiểu scope | A và B là hai tài khoản; hai cặp `(A,N01)` và `(B,N01)` khác nhau |
| Schema v2 | Composite primary key gồm `accountId`, `noteId` |
| Dữ liệu note | Cả hai ghi chú còn và nội dung không hoán đổi |
| Dữ liệu outbox | R1 còn một hàng, thuộc A/N01, giữ payload/baseEtag |
| Trạng thái sync | R1 vẫn PENDING cho đến khi có ACK thực |
| Atomicity | Migration không để schema nửa v1/nửa v2 sau lỗi |
| Security | Không gửi operation A với token B |
| Room | Đăng ký migration path, schema validation đúng |
| Test | Seed v1 thật, migrate, assert dữ liệu và reopen |
| Rollout | Không dùng destructive fallback cho dữ liệu chưa đồng bộ |

### 16.7. Gợi ý đối chiếu sau khi tự làm

Truy vấn xác nhận quan trọng nhất:

```sql
SELECT accountId, noteId, body
FROM notes
WHERE noteId = 'N01'
ORDER BY accountId;

SELECT operationId, accountId, noteId, state
FROM pending_ops
WHERE operationId = 'R1';
```

Kết quả đúng:

```text
A | N01 | Bản A sửa offline
B | N01 | Nội dung riêng B

R1 | A | N01 | PENDING
```

**Chú ý:** Hai query trên chỉ chứng minh ID, owner, body và state; để chứng minh **không mất payload, baseEtag hoặc số operation**, phải có các assertion bổ sung như test ở mục 12. Không đánh đồng “nhìn thấy R1” với “giữ nguyên 100% dữ liệu R1”.

## 17. Câu hỏi tự kiểm tra

**1. Tại sao hai tài khoản A và B có thể cùng có noteId N01?**  
Vì noteId có thể chỉ duy nhất **trong namespace của tài khoản**. Cần cặp `(accountId,noteId)` để định danh tài nguyên trong database dùng chung.

**2. Room migration khác với gửi R1 lên server thế nào?**  
Migration đổi schema và bảo toàn dữ liệu local. R1 được đồng bộ qua Repository/WorkManager sau khi database mở và có credential A hợp lệ.

**3. Khi nào dùng manual Migration thay AutoMigration?**  
Khi cần chuyển đổi phức tạp như thay primary key, tạo lại bảng, copy dữ liệu có điều kiện hoặc giữ ranh giới nghiệp vụ mà auto migration không mô tả đầy đủ.

**4. Vì sao không dùng noteId làm primary key của v2?**  
Vì A/N01 và B/N01 sẽ xung đột. Một hàng có thể bị mất hoặc migration thất bại.

**5. Nếu CREATE notes_new thành công nhưng INSERT copy thất bại, điều gì bảo vệ database?**  
Room chạy migration trong SQLite transaction; lỗi phải rollback thay vì để database nửa cũ nửa mới.

**6. Có nên copy chỉ dữ liệu của tài khoản đang đăng nhập?**  
Không. Migration là chuyển đổi toàn bộ dữ liệu local; UI/DAO mới mới là nơi filter theo account.

**7. Vì sao R1 còn PENDING sau khi schema nâng từ 1 lên 2?**  
Vì nâng cấp thành công không phải server ACK. R1 chưa gửi hoặc chưa được xác nhận nên trạng thái đồng bộ không được tự đổi.

**8. Có nên gán `serverRevision="s5"` cho A/N01 từ baseEtag của R1?**  
Không mặc định. Base ETag là điều kiện cho thao tác R1, không nhất thiết là trạng thái server mới nhất của note.

**9. Tại sao phải giữ operationId R1 không thay bằng UUID mới khi Worker chạy lại?**  
Để cùng request logic có thể được backend nhận biết khi retry, đặc biệt nếu ACK cũ bị mất.

**10. Nếu B đang đăng nhập và WorkManager tìm thấy R1, phải làm gì?**  
Không gửi R1 bằng token B. Giữ R1 trong outbox của A cho đến khi có credential A đúng và chính sách cho phép xử lý.

**11. Nếu R1 thiếu accountId nhưng A và B đều có N01, có thể đoán owner từ hàng đầu tiên không?**  
Không. Thứ tự hàng không tạo provenance. Cần nguồn xác thực khác hoặc quarantine/reconciliation.

**12. `runMigrationsAndValidate` có tự chứng minh payload R1 không bị sửa không?**  
Không. Nó validate schema; cần query/assert dữ liệu payload/ETag/owner/state trước và sau.

**13. Nếu dùng `fallbackToDestructiveMigration` để tránh crash, nguy cơ gì?**  
Room có thể xóa dữ liệu và tạo lại schema, làm mất note và R1 chưa được gửi.

**14. Phải làm gì khi có một bảng khác foreign key vào `notes.localRowId`?**  
Thiết kế migration bổ sung cho các khóa liên quan, bảo đảm integrity và test đúng bản legacy; không copy rồi drop notes một cách mù quáng.

**15. Nếu app cài mới và tạo database v2, migration 1→2 có chạy không?**  
Không. Fresh install tạo schema v2 trực tiếp; vẫn cần kiểm thử đường này.

**16. R1 nhận HTTP 412 có thể tự động retry với server ETag mới không?**  
Không theo chính sách thận trọng. 412 là xung đột phiên bản cần xử lý; không tự ghi đè thay đổi của nơi khác.

**17. Nếu server đã xử lý R1 rồi timeout, WorkManager có đảm bảo exactly once không?**  
Không. Cần retry cùng R1 và backend idempotency/contract để không gây tác dụng phụ trùng.

**18. Vì sao không nên đổi tên file database khi nâng cấp?**  
Vì app có thể mở một DB v2 rỗng thay vì migrate file v1 cũ, khiến dữ liệu có vẻ “biến mất”.

**19. Khi phát hành Google Play, có nên test đường nâng cấp từ mọi bản cũ được hỗ trợ không?**  
Có. Một người dùng có thể bỏ qua nhiều bản cập nhật; cần đủ migration paths và test version chain.

**20. Sau migration thành công, có thể thông báo “đã đồng bộ R1” chưa?**  
Chưa. Điều duy nhất được xác nhận là database local đã được đổi schema; đồng bộ còn phụ thuộc worker, auth và response server.

## 18. Tài liệu tham khảo chính thức

- [Android Developers — Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions): manual/auto migration, schema export, transaction và kiểm thử.
- [Android Developers — Room Migration API](https://developer.android.com/reference/kotlin/androidx/room/migration/Migration): `migrate(SQLiteConnection)`, `migrate(SupportSQLiteDatabase)` và vòng đời transaction trên Room 2.x.
- [Android Developers — MigrationTestHelper](https://developer.android.com/reference/kotlin/androidx/room/testing/MigrationTestHelper): tạo schema cũ, chạy migration và validate schema.
- [AndroidX Room release notes](https://developer.android.com/jetpack/androidx/releases/room): version 2.8.5 và thay đổi version/driver.
- [Android Developers — Migrate Room 2.x to 3.0](https://developer.android.com/training/data-storage/room/migration-2-to-3): khác biệt namespace/API và SQLiteDriver, tránh trộn version.
- [Android Developers — Room entities](https://developer.android.com/training/data-storage/room/defining-data): composite primary key, indices, entity mapping.
- [Android Developers — Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): truy vấn có bind parameters và cập nhật dữ liệu.
- [AndroidX SQLite release notes](https://developer.android.com/jetpack/androidx/releases/sqlite): phiên bản AndroidSQLiteDriver và các thay đổi liên quan.
- [Android Developers — AndroidSQLiteDriver API](https://developer.android.com/reference/kotlin/androidx/sqlite/driver/AndroidSQLiteDriver): cấu hình driver Android.
- [Android Developers — Offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): queued writes, outbox, WorkManager và chiến lược đồng bộ.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững, retry và constraints.
- [Android Developers — Data layer architecture](https://developer.android.com/topic/architecture/data-layer): repository và nguồn dữ liệu local.
- [SQLite — CREATE TABLE](https://www.sqlite.org/lang_createtable.html): composite primary key, constraints và bảng SQLite.
- [SQLite — ALTER TABLE](https://www.sqlite.org/lang_altertable.html): thao tác đổi tên bảng và giới hạn đổi cấu trúc.
- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): atomicity và rollback.

**Điều cần ghi nhớ:** **Nâng cấp schema Room không được làm thay đổi chủ sở hữu dữ liệu hoặc xóa mất ý định offline của người dùng.** Khi A và B cùng có `N01`, định danh đúng là **`(accountId,noteId)`**; khi A có operation `R1` chưa gửi, migration phải **giữ nguyên R1, accountId A, payload, baseEtag và trạng thái PENDING**. Dùng manual `Migration(1,2)` để chuyển bảng notes trong transaction, giữ outbox nguyên vẹn, validate bằng `MigrationTestHelper` **và các assertion dữ liệu**, rồi để WorkManager tiếp tục gửi R1 với credential A sau nâng cấp. Không dùng destructive fallback hoặc lấy tài khoản hiện tại để tự suy đoán ownership.





