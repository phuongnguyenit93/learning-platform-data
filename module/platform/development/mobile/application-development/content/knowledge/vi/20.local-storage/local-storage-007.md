# Transaction, chỉ mục và truy vấn không chặn giao diện

> **Chương:** Lưu trữ cục bộ  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc khi nào chọn giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **transaction** và bốn tính chất **ACID** khi ghi vào SQLite hoặc persistent store có hỗ trợ giao dịch.
2. Phân biệt **commit ở local**, **thay đổi trong UI**, **request mạng** và **xác nhận đồng bộ của server**; không báo đã lưu trước khi commit.
3. Thiết kế transaction ghi phiếu bảo trì, lịch sử chỉnh sửa và pending sync operation theo nguyên tắc **tất cả cùng thành công hoặc rollback**.
4. Xây chỉ mục cho lọc/sắp xếp và quan hệ khóa ngoại; phân tích **composite index**, leftmost-prefix và chi phí index.
5. Sử dụng **EXPLAIN QUERY PLAN** và phép đo trên dữ liệu đại diện để quyết định query/index, không chỉ dựa vào trực giác.
6. Dùng Android **Room suspend DAO, Flow và withTransaction** với ViewModel để không chặn main/UI thread.
7. Tổ chức iOS **Core Data private-queue context**, SQLite hoặc SwiftData model actor theo đúng actor/thread confinement.
8. Hiểu SQLite WAL, giới hạn số writer, lock contention, rollback, cancellation, pagination và N+1 queries.
9. Viết test cho lỗi giữa transaction, concurrency, migration, query performance, offline queue, account isolation và process death.
10. Hoàn thành bài thực hành có một timeline, xác định chính xác dữ liệu trước/sau commit, chỉ mục và phản hồi UI.

## 1. Bài toán: lưu một phiếu là ba bước nhưng chỉ được thành công cùng nhau

Ứng dụng bảo trì trên Android và iOS cho phép nhân viên ngoại tuyến sửa phiếu **#42**. Khi bấm **Lưu trên thiết bị**, yêu cầu là:

1. Cập nhật nội dung local của phiếu.
2. Thêm một bản ghi lịch sử chỉnh sửa.
3. Thêm một pending operation để đồng bộ khi có mạng.

Nếu mỗi bước độc lập và app bị tắt sau bước 1:

~~~text
tickets:       phiếu #42 có ghi chú mới
edit_history:  chưa có lịch sử chỉnh sửa
sync_queue:    chưa có operation để gửi server
~~~

App có thể hiện ghi chú mới sau khi mở lại, nhưng backend không bao giờ biết có nháp cần đồng bộ. Đây là lỗi tính nhất quán.

Giải pháp là một **local transaction**:

~~~mermaid
flowchart TD
    U["Người dùng nhấn Lưu"] --> V["Kiểm tra dữ liệu và quyền local"]
    V --> T["Bắt đầu transaction"]
    T --> A["Cập nhật phiếu"]
    A --> B["Thêm lịch sử"]
    B --> C["Thêm operation chờ đồng bộ"]
    C --> D{"Ba bước hợp lệ?"}
    D -->|"Có"| E["COMMIT"]
    D -->|"Không"| R["ROLLBACK"]
    E --> S["UI: Đã lưu trên thiết bị, chờ đồng bộ"]
    R --> F["UI: Chưa lưu được, giữ text để sửa/thử lại"]
~~~

**Transaction local không bao gồm HTTP request tới server.** Nếu sau commit thiết bị mất mạng, dữ liệu local vẫn tồn tại và queue vẫn pending; UI không được nói **Đã đồng bộ**.

### Những trở ngại riêng của mobile

- Activity/Fragment/SwiftUI View có thể bị tạo lại.
- Một lần ghi hoặc query dài có thể khiến thao tác chạm không phản hồi.
- Người dùng có thể bấm Lưu hai lần.
- Background worker đọc queue trong khi màn hình đang ghi.
- Hai tài khoản luân phiên trên cùng thiết bị phải được tách dữ liệu.
- Hệ điều hành có thể kết thúc process; không có callback “trước khi kill” được bảo đảm.

## 2. UI memory, local storage, HTTP cache và server không giống nhau

| Tầng | Chứa gì | Khi nào hoàn tất? | Độ bền |
|---|---|---|---|
| **UI state** | Text đang gõ, focus, loading | Khi người dùng nhập | Có thể mất nếu chưa save/restore |
| **Memory cache** | Snapshot/object tạm | Khi ghi vào RAM | Mất khi process death |
| **SQLite/Room/Core Data** | Phiếu, history, queue, metadata | Sau transaction commit | Bền qua process death thông thường; vẫn có rủi ro storage failure |
| **File storage** | Ảnh/tệp đính kèm | Khi I/O đạt hợp đồng bền vững | Không tự nằm trong transaction SQLite |
| **HTTP cache** | Response theo quy tắc HTTP | Theo cache policy | Có thể bị eviction |
| **Backend** | Trạng thái server authoritative | Khi backend xác nhận commit | Không phụ thuộc vòng đời UI |

Không dùng **remember**, **@State**, SharedPreferences, UserDefaults hoặc response cache thay thế transaction nhiều bảng.

Bản commit local vẫn cần đối phó với thiếu dung lượng, database corruption, migration lỗi, backup, thiết bị bị mất và chính sách dữ liệu của người dùng. Không hứa dữ liệu “không bao giờ mất” chỉ vì đã dùng SQLite.

## 3. Transaction là một đơn vị thao tác logic

Ví dụ SQL:

~~~sql
BEGIN IMMEDIATE;

UPDATE tickets
SET note = 'Đã thay bộ lọc',
    dirty = 1
WHERE account_id = 'worker-A'
  AND id = '42';

INSERT INTO edit_history (
    account_id, ticket_id, event_id, description
) VALUES (
    'worker-A', '42', 'edit-42-v3', 'Sửa ghi chú'
);

INSERT INTO sync_queue (
    operation_id, account_id, ticket_id, state
) VALUES (
    'op-42-v3', 'worker-A', '42', 'PENDING'
);

COMMIT;
~~~

Đây là **SQL minh họa**, các bảng cần có schema tương ứng. Khi một bước lỗi, phải thực hiện **ROLLBACK** thay vì COMMIT.

### BEGIN IMMEDIATE và quyền ghi

SQLite BEGIN IMMEDIATE cố gắng nhận quyền bắt đầu một write transaction ngay, thay vì chờ tới câu ghi đầu tiên như BEGIN deferred. Nó vẫn có thể gặp SQLITE_BUSY nếu writer khác đang giữ quyền.

Khi dùng **Room/Core Data**, ưu tiên API transaction của framework; không tự gửi BEGIN/COMMIT trên một connection mà framework đang quản lý.

### Bảo vệ dữ liệu đầu vào

**Không nối text người dùng vào chuỗi SQL.** Các giá trị tĩnh trên chỉ phục vụ minh họa. Code sản phẩm dùng **bound parameters**, Room @Query arguments hoặc SQLite prepared statements để tránh SQL injection.

## 4. ACID: bốn tính chất quan trọng

| Tính chất | Ý nghĩa | Trong bài toán phiếu |
|---|---|---|
| **Atomicity** | Toàn bộ bước commit hoặc rollback | Phiếu không có nội dung mới khi thiếu history/queue |
| **Consistency** | Giữ các ràng buộc database hợp lệ | Primary key, unique operation, foreign key |
| **Isolation** | Transaction đồng thời không thấy thay đổi dở dang theo isolation rules | Worker không đọc queue chưa commit |
| **Durability** | Commit có bảo đảm bền vững theo cấu hình storage/journal | Process death thông thường không xóa commit |

### 4.1. Atomicity không thay validation nghiệp vụ

Một transaction có thể commit cùng lúc ba giá trị **sai** về logic nếu app không kiểm tra. Database có thể enforce NOT NULL, UNIQUE, CHECK, FOREIGN KEY; quyền sửa phiếu trên server vẫn phải được server thực thi.

### 4.2. Isolation phụ thuộc engine

SQLite thường chỉ có **một writer tại một thời điểm**. Trong WAL mode, readers có thể đọc snapshot cũ ổn định trong lúc writer thao tác. Một reader trong transaction dài có thể không thấy bản mới cho tới khi kết thúc snapshot.

### 4.3. Durability không đồng nghĩa miễn nhiễm mọi hỏng hóc

Journal mode, synchronous setting, filesystem và mất điện đột ngột ảnh hưởng bảo đảm chi tiết. Không tự tắt fsync/synchronous để tăng tốc khi chưa hiểu yêu cầu dữ liệu và rủi ro.

## 5. Rollback khi lỗi ở bước cuối

~~~text
BEGIN
  UPDATE phiếu #42: OK
  INSERT lịch sử: OK
  INSERT queue: UNIQUE constraint violation
ROLLBACK
~~~

Sau rollback, **không thay đổi nào trong transaction được commit**. UI có thể giữ text người dùng vừa nhập, nhưng không được hiện **Đã lưu**.

Một lỗi phổ biến:

~~~text
transaction:
    update ticket
    try insert queue
    catch error:
        log and continue
    return success
~~~

Nếu block transaction trả success, framework có thể commit cả phần update và bỏ queue. **Đừng nuốt exception của bước bắt buộc.**

Cancellation cũng phải được xem theo contract của transaction API: nếu coroutine hủy trước commit, nó cần được truyền ra để rollback. Nếu commit đã hoàn tất trước khi UI bị hủy, đừng giả sử hủy màn hình có thể hoàn tác local commit.

## 6. SQLite Write-Ahead Logging (WAL)

~~~mermaid
flowchart LR
    R1["Reader A"] --> DB["SQLite snapshot"]
    R2["Reader B"] --> DB
    W["Writer"] --> WAL["WAL file"]
    WAL --> CK["Checkpoint"]
    CK --> DB
~~~

### WAL có ích gì?

- Writer ghi các thay đổi vào WAL.
- Các reader thường có thể đọc snapshot phù hợp song song với writer.
- Giảm nhiều dạng reader-writer contention so với rollback journal truyền thống.

### WAL không giải quyết gì?

- Không biến SQLite thành database có nhiều writer đồng thời không giới hạn.
- Không loại bỏ mọi SQLITE_BUSY/locked.
- Không khiến SELECT không có index tự chạy nhanh.
- Không tạo atomicity giữa database và HTTP/file system.
- Không bảo đảm UI sẽ nhận bản cập nhật mới ngay khi đang có một snapshot read transaction dài.

Một reader giữ transaction quá lâu có thể cản checkpoint và khiến WAL phình ra. Đóng cursor/transaction đúng vòng đời. Không tự giả định journal mode mặc định cố định giữa các phiên bản Room/iOS.

## 7. Giữ transaction ngắn, không chờ mạng trong DB transaction

Sai lầm:

~~~text
BEGIN transaction
  cập nhật phiếu
  upload ảnh qua HTTP (30 giây)
  thêm queue
COMMIT
~~~

Khi đó writer giữ tài nguyên DB suốt thời gian I/O mạng. Người dùng có thể thoát màn hình, network timeout, worker khác bị kẹt và UI có nguy cơ mất phản hồi.

### Thiết kế đúng hơn

1. Validate và chuẩn bị dữ liệu nặng **ngoài** transaction nếu phù hợp.
2. Trong transaction chỉ làm những bước database buộc phải cùng commit.
3. Không await HTTP, chờ dialog hay xử lý ảnh nặng trong transaction.
4. Dùng ràng buộc khóa chính/unique operation ID.
5. Xử lý busy/contention bằng cơ chế framework và retry giới hạn khi phù hợp; không spin trên main thread.
6. Không tự tách ba thao tác bắt buộc thành ba lần commit độc lập chỉ để giảm lock.

### File ảnh nằm ngoài transaction SQLite

Ghi file + COMMIT SQLite **không có atomicity chung**. Một cách thiết kế là lưu ảnh vào file tạm, xác minh metadata, commit reference/trạng thái pending vào DB và có recovery job để finalize hoặc dọn file orphan nếu app crash.

Không nói đổi tên file và commit DB sẽ luôn “cùng thành công hoặc cùng rollback”; chúng là hai hệ thống lưu trữ khác nhau.
## 8. Chỉ mục giúp tìm và sắp xếp dữ liệu như thế nào?

Một **chỉ mục (index)** là cấu trúc phụ trợ giúp SQLite tìm record hoặc duyệt dữ liệu theo một số thứ tự nhanh hơn. SQLite thường dùng B-tree indexes.

Ví dụ màn hình danh sách phiếu:

~~~sql
SELECT id, status, updated_at_ms
FROM tickets
WHERE account_id = ?
  AND status = ?
ORDER BY updated_at_ms DESC, id DESC
LIMIT 50;
~~~

Khi thiếu index phù hợp, engine có thể phải quét nhiều row rồi sắp xếp. Khi có index phù hợp, engine có thể lọc và dừng sớm hơn.

**Chỉ mục không phải phép màu:**

- Có chi phí INSERT, UPDATE, DELETE vì SQLite phải cập nhật thêm cấu trúc index.
- Chiếm disk, gây tăng thời gian tạo/migration khi bảng lớn.
- Planner có thể chọn full table scan nếu phần lớn row đều phải đọc.
- Query cần cột chưa nằm trong index vẫn có thể phải quay về bảng gốc.
- ORDER BY, LIKE, biểu thức và collation có thể hạn chế index.
- Index không thay thế transaction hoặc đồng bộ offline.

### Câu hỏi trước khi tạo index

1. Endpoint/UI nào gọi query thường xuyên?
2. WHERE gồm cột equality, range hay tìm chuỗi?
3. Có ORDER BY theo cột nào? ASC hay DESC?
4. Một account thường có bao nhiêu phiếu? Status nào phổ biến?
5. Query trả về bao nhiêu row, row có rộng không?
6. Dữ liệu được ghi bao nhiêu lần? Có index nào không phục vụ query thật?

Đừng kết luận “có index luôn O(log n)” cho mọi query: chi phí có thể bao gồm nhiều index entries, lookup row, sort, I/O và object decoding.

## 9. Composite index và leftmost-prefix

Giả sử bảng:

~~~sql
CREATE TABLE tickets (
    account_id TEXT NOT NULL,
    id TEXT NOT NULL,
    status TEXT NOT NULL,
    updated_at_ms INTEGER NOT NULL,
    note TEXT NOT NULL,
    dirty INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(account_id, id)
);
~~~

**Query A: tất cả phiếu của account, mới nhất trước.**

~~~sql
SELECT id, status, updated_at_ms
FROM tickets
WHERE account_id = ?
ORDER BY updated_at_ms DESC, id DESC
LIMIT 50;
~~~

**Query B: chỉ phiếu PENDING của account.**

~~~sql
SELECT id, status, updated_at_ms
FROM tickets
WHERE account_id = ?
  AND status = 'PENDING'
ORDER BY updated_at_ms DESC, id DESC
LIMIT 50;
~~~

Hai index có thể phù hợp:

~~~sql
CREATE INDEX idx_tickets_account_updated_id
ON tickets(account_id, updated_at_ms, id);

CREATE INDEX idx_tickets_account_status_updated_id
ON tickets(account_id, status, updated_at_ms, id);
~~~

Vì account_id được so sánh equality, SQLite có thể duyệt index theo chiều ngược để lấy updated_at_ms DESC và id DESC khi điều kiện/collation tương thích. Với ORDER BY nhiều cột có chiều hỗn hợp, phải xem định nghĩa index chi tiết.

### Nguyên tắc leftmost-prefix

Với index **(account_id, status, updated_at_ms, id)**:

- WHERE account_id = ? khớp tiền tố đầu.
- WHERE account_id = ? AND status = ? khớp hai cột đầu.
- WHERE status = ? mà thiếu account_id thường không tận dụng index tương tự, dù planner SQLite có thể áp dụng các tối ưu khác tùy version/thống kê.
- Lọc account_id rồi ORDER BY updated_at_ms có thể không hiệu quả vì status đứng giữa.

Vì vậy hai query shapes thực sự khác nhau có thể cần **hai index**, chứ không tạo hàng chục tổ hợp vô tội vạ.

### Covering index là gì?

Khi index chứa đủ các cột mà query cần, SQLite có thể phục vụ query từ index mà không phải lấy row từ bảng. Nhưng thêm ghi chú dài vào index chỉ để bao phủ mọi SELECT có thể làm index phình to và tăng chi phí ghi.

## 10. Index cho khóa ngoại và quan hệ cha–con

Một phiếu có nhiều lịch sử:

~~~sql
CREATE TABLE edit_history (
    account_id TEXT NOT NULL,
    ticket_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    description TEXT NOT NULL,
    created_at_ms INTEGER NOT NULL,
    PRIMARY KEY(account_id, event_id),
    FOREIGN KEY(account_id, ticket_id)
        REFERENCES tickets(account_id, id)
        ON DELETE RESTRICT
);
~~~

Index child:

~~~sql
CREATE INDEX idx_history_account_ticket_created
ON edit_history(account_id, ticket_id, created_at_ms);
~~~

Nếu child foreign-key columns không được index phù hợp, khi kiểm tra/xóa parent SQLite có thể phải scan nhiều child rows. Với bảng history lớn, đây là chi phí đáng kể.

**Không mặc định CASCADE cho mọi relation.** Với audit history, việc xóa parent kéo theo mất lịch sử có thể sai chính sách lưu trữ. Chọn RESTRICT, NO ACTION, CASCADE, SET NULL hoặc soft delete theo nghiệp vụ và khả năng truy xuất lịch sử.

## 11. Dùng EXPLAIN QUERY PLAN thay cho phỏng đoán

~~~sql
EXPLAIN QUERY PLAN
SELECT id, status, updated_at_ms
FROM tickets
WHERE account_id = 'worker-A'
  AND status = 'PENDING'
ORDER BY updated_at_ms DESC, id DESC
LIMIT 50;
~~~

Kế hoạch có thể cho thấy:

- **SEARCH ... USING INDEX ...**: đang sử dụng index.
- **SCAN ...**: đang quét.
- **USE TEMP B-TREE FOR ORDER BY**: cần sắp xếp tạm.
- **USING COVERING INDEX**: index có đủ thông tin để đọc.

Mô tả text có thể thay đổi giữa các phiên bản SQLite; đừng test bằng cách so sánh nguyên văn output planner.

### Quy trình kiểm chứng

1. Tạo fixture có số lượng phiếu, phân bố status/account và kích thước note gần thực tế.
2. Đo latency và EXPLAIN trước khi thêm index.
3. Thêm một index có căn cứ từ query shape.
4. Đo lại query latency và xem có còn sort tạm không.
5. Đo chi phí insert/update và dung lượng DB tăng.
6. Thử trên thiết bị thật có khả năng CPU/disk khác nhau.
7. Với nhiều thay đổi lớn, đánh giá lại thống kê/planner và migration.

**Full scan không luôn là sai** nếu query thực sự cần đọc phần lớn bảng. **Index được chọn cũng không luôn chứng minh nhanh** nếu phải fetch/decode quá nhiều row. Kết quả benchmark phải gắn với phiên bản SQLite, dataset và thiết bị.
## 12. Android Room: khai báo entity, index và foreign key

**Room** là lớp truy cập SQLite với hỗ trợ kiểm tra schema/truy vấn trong quá trình build. Ví dụ gồm phiếu bảo trì, lịch sử chỉnh sửa và hàng đợi đồng bộ.

### 12.1. Ticket entity

~~~kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "tickets",
    primaryKeys = ["accountId", "id"],
    indices = [
        Index(value = ["accountId", "updatedAtMs", "id"]),
        Index(
            value = ["accountId", "status", "updatedAtMs", "id"]
        )
    ]
)
data class TicketEntity(
    val accountId: String,
    val id: String,
    val status: String,
    val note: String,
    val updatedAtMs: Long,
    val localRevision: Long,
    val dirty: Boolean
)
~~~

Dùng primary key ghép **accountId/id** để tránh cùng ID phiếu ở hai tài khoản bị ghi đè vô ý. Nếu sản phẩm nhiều tenant, cần account/tenant scope chặt hơn theo hợp đồng quyền và schema.

### 12.2. Child history và index khóa ngoại

~~~kotlin
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index

@Entity(
    tableName = "edit_history",
    primaryKeys = ["accountId", "eventId"],
    foreignKeys = [
        ForeignKey(
            entity = TicketEntity::class,
            parentColumns = ["accountId", "id"],
            childColumns = ["accountId", "ticketId"],
            onDelete = ForeignKey.RESTRICT
        )
    ],
    indices = [
        Index(value = ["accountId", "ticketId", "createdAtMs"])
    ]
)
data class EditHistoryEntity(
    val accountId: String,
    val ticketId: String,
    val eventId: String,
    val description: String,
    val createdAtMs: Long
)
~~~

### 12.3. Pending operation có ID duy nhất

~~~kotlin
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "sync_operations",
    foreignKeys = [
        ForeignKey(
            entity = TicketEntity::class,
            parentColumns = ["accountId", "id"],
            childColumns = ["accountId", "ticketId"],
            onDelete = ForeignKey.RESTRICT
        )
    ],
    indices = [
        Index(value = ["accountId", "ticketId"]),
        Index(value = ["accountId", "state", "createdAtMs"])
    ]
)
data class SyncOperationEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val ticketId: String,
    val state: String,
    val payloadRef: String,
    val createdAtMs: Long
)
~~~

**Khóa operationId không bảo đảm backend idempotency** nếu server không chấp nhận/kiểm tra nó. Foreign key RESTRICT bảo vệ child khi parent bị xóa; retention policy thực tế phải được quyết định theo nhu cầu audit.

### 12.4. Room database

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        TicketEntity::class,
        EditHistoryEntity::class,
        SyncOperationEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class MaintenanceDatabase : RoomDatabase() {
    abstract fun ticketDao(): TicketDao
    abstract fun historyDao(): HistoryDao
    abstract fun syncDao(): SyncDao
}
~~~

**Điều kiện:** cần Room Runtime/Compiler/Kotlin integrations phù hợp, cấu hình KSP/KAPT và schemaLocation khi export schema. Version 1 chỉ dành cho ví dụ database mới, không tự đặt lại version của app đã phát hành.

## 13. DAO: bind parameters, suspend và Flow

### 13.1. Ticket DAO

~~~kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface TicketDao {
    @Query(
        "SELECT * FROM tickets " +
            "WHERE accountId = :accountId AND id = :ticketId " +
            "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        ticketId: String
    ): TicketEntity?

    @Query(
        "UPDATE tickets SET note = :note, dirty = 1, " +
            "localRevision = localRevision + 1, " +
            "updatedAtMs = :nowMs " +
            "WHERE accountId = :accountId AND id = :ticketId"
    )
    suspend fun updateDraft(
        accountId: String,
        ticketId: String,
        note: String,
        nowMs: Long
    ): Int

    @Query(
        "SELECT * FROM tickets " +
            "WHERE accountId = :accountId " +
            "ORDER BY updatedAtMs DESC, id DESC " +
            "LIMIT :maxCount"
    )
    fun observeLatest(
        accountId: String,
        maxCount: Int
    ): Flow<List<TicketEntity>>

    @Query(
        "SELECT * FROM tickets " +
            "WHERE accountId = :accountId AND status = :status " +
            "ORDER BY updatedAtMs DESC, id DESC " +
            "LIMIT :maxCount"
    )
    suspend fun latestByStatus(
        accountId: String,
        status: String,
        maxCount: Int
    ): List<TicketEntity>
}
~~~

Room bind giá trị accountId/status một cách phù hợp, không nối SQL từ text do người dùng nhập. **maxCount** phải bị giới hạn theo chính sách sản phẩm; không cho UI yêu cầu hàng triệu row.

**Flow** có thể chạy lại query khi table invalidation xảy ra. Nó không tự đồng nghĩa một event ứng với đúng một row, và một Flow trả hàng nghìn entity vẫn có chi phí mapping/render đáng kể. Một query đơn lẻ có thể dùng suspend function thay vì Flow.

### 13.2. History DAO và Sync DAO

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface HistoryDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(value: EditHistoryEntity)
}

@Dao
interface SyncDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(value: SyncOperationEntity)

    @Query(
        "SELECT * FROM sync_operations " +
            "WHERE accountId = :accountId AND state = 'PENDING' " +
            "ORDER BY createdAtMs ASC LIMIT :maxCount"
    )
    suspend fun nextBatch(
        accountId: String,
        maxCount: Int
    ): List<SyncOperationEntity>
}
~~~

**ABORT có chủ đích:** operation ID trùng gây lỗi để logic app xử lý theo idempotency policy, không tự thay thành REPLACE. SQLite REPLACE có thể mang hiệu ứng delete/insert và ảnh hưởng foreign keys/triggers.

## 14. RoomDatabase.withTransaction: commit ba bảng như một đơn vị

~~~kotlin
import androidx.room.withTransaction

data class LocalSaveReceipt(
    val accountId: String,
    val ticketId: String,
    val operationId: String
)

class TicketRepository(
    private val db: MaintenanceDatabase
) {
    suspend fun saveDraft(
        accountId: String,
        ticketId: String,
        note: String,
        eventId: String,
        operationId: String,
        nowMs: Long
    ): LocalSaveReceipt = db.withTransaction {
        val updated = db.ticketDao().updateDraft(
            accountId, ticketId, note, nowMs
        )
        check(updated == 1) {
            "Không tìm thấy phiếu đúng tài khoản."
        }

        db.historyDao().insert(
            EditHistoryEntity(
                accountId = accountId,
                ticketId = ticketId,
                eventId = eventId,
                description = "Cập nhật ghi chú",
                createdAtMs = nowMs
            )
        )

        db.syncDao().insert(
            SyncOperationEntity(
                operationId = operationId,
                accountId = accountId,
                ticketId = ticketId,
                state = "PENDING",
                payloadRef = "ticket:" + ticketId,
                createdAtMs = nowMs
            )
        )

        LocalSaveReceipt(
            accountId, ticketId, operationId
        )
    }
}
~~~

### Ngữ nghĩa

1. UPDATE không ảnh hưởng đúng một row → ném exception → rollback.
2. INSERT child sai foreign key/operation ID trùng → exception → rollback.
3. Block trả thành công → Room commit.
4. Chỉ sau khi saveDraft trả receipt mới được hiện **Đã lưu trên thiết bị — chờ đồng bộ**.
5. Không await HTTP hoặc thực hiện công việc CPU nặng trong transaction.
6. Nếu coroutine bị cancel trước commit, truyền cancellation đúng cho Room; không bắt rồi biến thành “save thành công”.

**Đây là skeleton:** payloadRef "ticket:" + ticketId chỉ minh họa. Một queue thật phải lưu snapshot hoặc revision cụ thể để worker không gửi nhầm nội dung mới nhất cho operationId cũ. Cần policy chống double submit, account/session generation, edit conflict, version và storage encryption.

### @Transaction DAO khác transaction của cả Flow

Room cũng có annotation **@Transaction** cho DAO methods hoặc truy vấn có quan hệ cần nhất quán. Nếu dùng @Transaction cho DAO method trả **Flow**, nó không có nghĩa database transaction mở suốt thời gian Flow được collect; transaction áp dụng cho việc thực hiện query/emission theo contract. Đừng giữ transaction mở suốt vòng đời màn hình.

## 15. Không chặn main thread: ViewModel và Room

Một luồng đề xuất:

~~~mermaid
sequenceDiagram
    participant UI as Compose/Android Views
    participant VM as ViewModel
    participant REP as Repository
    participant DB as Room/SQLite
    UI->>VM: Bấm Lưu
    VM->>VM: saving=true
    VM->>REP: suspend saveDraft
    REP->>DB: withTransaction, ba thao tác
    alt Commit thành công
        DB-->>REP: Receipt
        REP-->>VM: Thành công local
        VM-->>UI: Đã lưu trên thiết bị, chờ sync
    else Lỗi
        DB-->>REP: Exception, rollback
        REP-->>VM: Không có receipt
        VM-->>UI: Chưa lưu, giữ text đang nhập
    end
~~~

### Model trạng thái và xử lý Save event

~~~kotlin
sealed interface SaveStatus {
    data object Editing : SaveStatus
    data object Saving : SaveStatus
    data class SavedLocally(
        val operationId: String
    ) : SaveStatus
    data class Failed(val message: String) : SaveStatus
}

class TicketEditorViewModel(
    private val repository: TicketRepository
) : ViewModel() {
    private val _status =
        MutableStateFlow<SaveStatus>(SaveStatus.Editing)

    val status = _status.asStateFlow()
    private var saveJob: Job? = null

    fun save(
        accountId: String,
        ticketId: String,
        note: String,
        eventId: String,
        operationId: String,
        nowMs: Long
    ) {
        if (saveJob?.isActive == true) return

        saveJob = viewModelScope.launch {
            _status.value = SaveStatus.Saving
            try {
                val receipt = repository.saveDraft(
                    accountId, ticketId, note,
                    eventId, operationId, nowMs
                )
                _status.value = SaveStatus.SavedLocally(
                    receipt.operationId
                )
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _status.value = SaveStatus.Failed(
                    "Chưa lưu được trên thiết bị. Thử lại."
                )
            }
        }
    }
}
~~~

Cần import ViewModel, viewModelScope, StateFlow, MutableStateFlow, Job/launch và CancellationException; dependency injection/factory cấp repository. Ví dụ giả định sự kiện save được điều phối từ UI/main thread; khi có nhiều nguồn gọi, cần **mutex/single-flight** thay vì chỉ if(saveJob.isActive) có thể race.

**Một điểm tinh vi:** nếu người dùng tiếp tục gõ khi snapshot cũ đang được commit, receipt **không** chứng minh mọi ký tự vừa mới gõ đã lưu. State sản phẩm cần **draftRevision** và **savedRevision**, hoặc snapshot ID.

## 16. Đừng dùng runBlocking hoặc allowMainThreadQueries để né lỗi

~~~kotlin
// PHẢN VÍ DỤ trên main/UI thread:
runBlocking {
    repository.saveDraft(
        accountId, ticketId, note,
        eventId, operationId, nowMs
    )
}
~~~

Tránh **allowMainThreadQueries()** để làm cho query synchronous có vẻ “chạy được”. Ở database lớn hoặc disk chậm, nó có thể làm đơ UI/ANR.

### Có cần withContext(Dispatchers.IO) quanh mọi Room suspend query?

Room suspend DAO và Flow đã có cơ chế thực thi database bất đồng bộ riêng; **không cần mặc định bọc mọi Room suspend call trong withContext(IO)**. Nhưng:

- Blocking file I/O ngoài Room cần dispatcher thích hợp.
- CPU-heavy JSON/ảnh/chuyển đổi hàng nghìn object cần xử lý ngoài main thread.
- Không giữ DB transaction khi làm network/CPU nặng.
- Không đưa mutable UI state vào executor DB để cập nhật trực tiếp sai lifecycle.
- Thử trên thiết bị thật để đo frame drops/latency.

### Quan sát Flow đúng lifecycle

~~~kotlin
@Composable
fun TicketListRoute(
    viewModel: TicketListViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    TicketListScreen(state = state)
}
~~~

**Điều kiện:** cần lifecycle-runtime-compose, import compose/lifecycle tương ứng và các class ViewModel/Screen do ứng dụng cung cấp. `collectAsStateWithLifecycle` quản lý collection theo lifecycle; nó **không** tự tối ưu một query trả 20.000 row.

Với Fragment dùng Views, gắn collector vào **viewLifecycleOwner.repeatOnLifecycle** để không giữ reference tới View đã bị hủy.

## 17. Vì sao UI vẫn có thể chậm dù query ở background?

- SELECT tải hàng chục nghìn entity rồi map sang UI model trên main thread.
- RecyclerView/Compose không dùng lazy list/pagination.
- Render blob hoặc decode bitmap lớn trong lúc bind row.
- Với mỗi phiếu lại SELECT thêm tên thiết bị — **N+1 queries**.
- Flow invalidation khiến query rộng chạy lại liên tục.
- Background writer giữ transaction lâu và khiến Save chờ.
- Stable IDs, list diff hoặc key của item không nhất quán.

Cần tối ưu **query plan, số row, mapping/decoding, luồng dữ liệu và render** cùng lúc. Chữ suspend không phải giải pháp toàn diện cho mọi vấn đề hiệu năng.
## 18. Pagination: chỉ lấy dữ liệu đủ để hiển thị

Khi một tài khoản có hàng nghìn phiếu, không nên tải toàn bộ vào RAM để render một danh sách chỉ hiện vài chục row.

### 18.1. LIMIT/OFFSET

~~~sql
SELECT id, status, updated_at_ms
FROM tickets
WHERE account_id = ?
ORDER BY updated_at_ms DESC, id DESC
LIMIT 30 OFFSET 0;
~~~

Trang tiếp theo có thể dùng OFFSET 30, 60, 90... nhưng khi OFFSET lớn, SQLite có thể phải duyệt/bỏ qua nhiều row trước đó. Nếu có thay đổi giữa hai lần gọi, việc phân trang có thể lặp hoặc bỏ sót row.

### 18.2. Keyset/cursor pagination

Khi có sort key ổn định gồm updatedAtMs và id:

~~~sql
SELECT id, status, updated_at_ms
FROM tickets
WHERE account_id = ?
  AND (
      updated_at_ms < ?
      OR (updated_at_ms = ? AND id < ?)
  )
ORDER BY updated_at_ms DESC, id DESC
LIMIT 30;
~~~

Cursor gồm **giá trị updated_at_ms và id của item cuối trang trước**; câu query phải dùng cùng account, điều kiện lọc và thứ tự.

- Không chỉ dùng timestamp: hai phiếu có thể được cập nhật cùng millisecond.
- Nếu sort key thay đổi khi user chỉnh phiếu, các row có thể chuyển vị trí giữa hai trang; keyset giúp giảm chi phí OFFSET lớn nhưng **không tạo snapshot xuyên các lượt đọc**.
- Nếu muốn trải nghiệm lịch sử nhất quán trong một session, cần policy snapshot/version hoặc xử lý trùng/lặp ở UI.
- Tương tác với server pagination có contract riêng; local keyset không tự đồng nhất với cursor API server.

### 18.3. Room Paging 3

Một DAO có thể trả **PagingSource** thay vì List toàn bộ:

~~~kotlin
import androidx.paging.PagingSource
import androidx.room.Dao
import androidx.room.Query

@Dao
interface TicketPagingDao {
    @Query(
        "SELECT * FROM tickets " +
            "WHERE accountId = :accountId " +
            "ORDER BY updatedAtMs DESC, id DESC"
    )
    fun pagingSource(
        accountId: String
    ): PagingSource<Int, TicketEntity>
}
~~~

Kết hợp với Pager:

~~~kotlin
val pages = Pager(
    PagingConfig(pageSize = 30)
) {
    pagingDao.pagingSource(accountId)
}.flow.cachedIn(viewModelScope)
~~~

**Điều kiện:** có androidx.paging, Room Paging integration tương thích phiên bản và import Pager/PagingConfig/cachedIn. Đoạn này thuộc tầng repository/ViewModel; accountId phải được lấy từ owner tin cậy và thay đổi khi chuyển account.

**Paging không tự làm query sai index trở thành nhanh**. Cần xem query plan, sort key ổn định, mapping và chi phí mỗi page.

## 19. Tránh N+1 queries và lọc trên dữ liệu quá rộng

### N+1 là gì?

Giả sử danh sách hiển thị 50 phiếu. App chạy:

~~~text
1 SELECT: lấy 50 phiếu
50 SELECT: với mỗi phiếu tìm tên thiết bị
Tổng cộng: 51 lần query
~~~

Ở thiết bị chậm, nhiều lần lập statement/cursor/IO dù từng SELECT nhỏ vẫn gây giật.

### Một hướng dùng JOIN

Giả sử bảng devices có khóa theo account và device_id:

~~~sql
SELECT
    t.id,
    t.status,
    d.display_name
FROM tickets AS t
LEFT JOIN devices AS d
  ON d.account_id = t.account_id
 AND d.device_id = t.device_id
WHERE t.account_id = ?
ORDER BY t.updated_at_ms DESC, t.id DESC
LIMIT 50;
~~~

**Đây là ví dụ mở rộng giả định schema:** bảng tickets của phần 9 chưa có device_id; một app thực dùng JOIN phải khai báo cột này trong schema và migration. Cần index cho join keys, điều kiện và sort, và tránh duplicate rows khi quan hệ không phải one-to-one.

### Room @Relation

Room hỗ trợ kiểu dữ liệu quan hệ thông qua @Embedded/@Relation và @Transaction để query snapshot liên quan; framework có thể thực hiện nhiều câu SQL phía dưới. Không khẳng định mọi @Relation luôn tối ưu hơn một JOIN tùy query shape và số rows.

### Đừng kéo cả bảng để lọc bằng Kotlin/Swift

**Tránh:** SELECT * của mọi phiếu, rồi filter status và sort trên main thread.

**Nên:** dùng WHERE/ORDER BY/LIMIT trong SQL, chỉ chọn cột cần thiết khi phù hợp, có index theo truy vấn thực và đưa mapping nặng ra khỏi UI thread.

## 20. Tìm kiếm văn bản, LIKE và FTS

Một query tìm ghi chú:

~~~sql
SELECT * FROM tickets
WHERE note LIKE '%bộ lọc%';
~~~

Dấu wildcard ở đầu thường khiến B-tree index bình thường **không thể dùng để tìm tiền tố hữu ích**. Ngược lại, tìm theo prefix trong các điều kiện/collation phù hợp có thể tận dụng index.

Tìm kiếm nhiều từ/ngôn ngữ có thể cần **SQLite FTS** (Full-Text Search) hoặc một chỉ mục search chuyên dụng; việc thiết kế tokenizer và hỗ trợ tiếng Việt là một quyết định riêng.

### Lưu ý với FTS

- Có chi phí index/đồng bộ content table khi thêm, sửa, xóa phiếu.
- Tokenization cho tiếng Việt và dấu cần kiểm chứng; không mặc định kết quả giống search engine server.
- Không dùng FTS table chứa dữ liệu nhạy cảm mà bỏ qua encryption/retention policy.
- Một FTS query cần chuẩn hóa cú pháp, bound parameters hoặc API safe query, tránh cho text người dùng điều khiển trực tiếp cú pháp query nguy hiểm.
- Nếu chỉ tìm prefix mã thiết bị, một B-tree index đơn giản có thể phù hợp hơn FTS.

## 21. Giảm truy vấn trùng và quan sát theo lifecycle

Một màn hình có thể vô tình kích hoạt:

~~~text
Composable recomposes → tạo repository/Flow mới
    → collector mới
    → query mới
    → thêm một collector khác
~~~

Cách tổ chức tốt hơn:

1. Tạo repository/Room DB ở scope application/DI thích hợp.
2. ViewModel sở hữu nguồn Flow theo màn hình hoặc use case.
3. Compose dùng **collectAsStateWithLifecycle**; Fragment dùng **viewLifecycleOwner.repeatOnLifecycle**.
4. Khi search text thay đổi liên tục, debounce và chuyển query phù hợp bằng flatMapLatest/mapLatest hoặc một cơ chế hủy request cũ.
5. Dùng distinctUntilChanged khi dữ liệu/state equality thực sự phản ánh thay đổi có ý nghĩa; không áp một cách mù quáng lên tập dữ liệu quá lớn.
6. Không mở SQLite cursor và giữ xuyên suốt UI lifecycle.
7. Quan sát sự thay đổi dữ liệu từ database source of truth, không cập nhật hai bản sao state không đồng bộ.
8. Khi logout/switch account, hủy collection cũ và kiểm tra owner trước khi hiển thị.

### Debounce tìm kiếm: pseudocode

~~~text
queryInput StateFlow
    -> debounce(250ms) khi người dùng đang gõ
    -> distinctUntilChanged
    -> flatMapLatest { searchText ->
           DAO Flow/query theo account và searchText
       }
    -> UiState
~~~

**250 ms chỉ là giả định UX**, cần đo trên loại input, thiết bị và yêu cầu sản phẩm. Cancellation của collector không có nghĩa database sẽ rollback mọi thay đổi đã commit; search là hoạt động đọc, không nên dùng để điều khiển Save transaction.

## 22. iOS Core Data: context confinement và background task

**Core Data** không giống SQLite API thuần. Nó cung cấp object graph, managed objects, context, persistent store và change tracking. Khi dùng SQLite persistent store, Core Data vẫn có nhiều quy tắc của riêng nó.

### Hai loại context thường gặp

- **viewContext** từ NSPersistentContainer: được cấu hình cho giao diện/main queue; dùng với object graph nhỏ, fetch phù hợp và cập nhật UI.
- **Private-queue context**: dùng cho import, batch editing và I/O không nên giữ UI thread.

**NSManagedObject/NSManagedObjectContext không được tự ý chuyển qua thread/actor khác.** Nếu cần truyền định danh, dùng **NSManagedObjectID**, immutable value DTO hoặc fetch lại object trong context đích.

### Ví dụ ghi trên private context

Giả sử trong Core Data model đã có generated subclasses:

- MaintenanceTicketMO: accountId, ticketId, note, localRevision, dirty.
- TicketHistoryMO: accountId, ticketId, eventId, description.
- SyncOperationMO: operationId, accountId, ticketId, state.

~~~swift
import CoreData

func saveDraftInBackground(
    container: NSPersistentContainer,
    accountId: String,
    ticketId: String,
    note: String,
    eventId: String,
    operationId: String
) {
    container.performBackgroundTask { context in
        do {
            let request = NSFetchRequest<MaintenanceTicketMO>(
                entityName: "MaintenanceTicketMO"
            )
            request.fetchLimit = 1
            request.predicate = NSPredicate(
                format: "accountId == %@ AND ticketId == %@",
                accountId,
                ticketId
            )

            guard let ticket = try context.fetch(request).first
            else {
                throw NSError(
                    domain: "LocalStore",
                    code: 404
                )
            }

            ticket.note = note
            ticket.localRevision += 1
            ticket.dirty = true

            let history = TicketHistoryMO(context: context)
            history.accountId = accountId
            history.ticketId = ticketId
            history.eventId = eventId
            history.descText = "Cập nhật ghi chú"

            let operation = SyncOperationMO(context: context)
            operation.operationId = operationId
            operation.accountId = accountId
            operation.ticketId = ticketId
            operation.state = "PENDING"

            try context.save()
            // Phát kết quả hoặc thông báo thay đổi về
            // UI owner trên MainActor/main queue đúng contract.
        } catch {
            context.rollback()
            // Map lỗi sang domain error ở tầng repository.
        }
    }
}
~~~

**Điều kiện:** phải có Core Data model và subclasses được định nghĩa/đặt tên property đúng như ví dụ; tên **descText** là property giả định, không phải API của Core Data. Ví dụ cố ý lược callback/UI notification để tập trung vào **context confinement + save/rollback**, không phải feature hoàn chỉnh.

### Tại sao không làm trên viewContext?

Nếu thực hiện fetch rất lớn, chuẩn bị hàng nghìn managed objects hoặc save phức tạp trên main context, người dùng có thể thấy khựng khung hình. Private context cho phép thực thi theo queue riêng; nhưng **không** có nghĩa có thể dùng object lấy từ private context trực tiếp trong SwiftUI View.

### Save context có phải transaction nhiều bảng?

Với một context và SQLite persistent store, một lần **context.save()** có thể đưa thay đổi được quản lý trong save vào một đơn vị commit theo Core Data. Tuy nhiên không nên khẳng định atomicity xuyên **nhiều persistent stores, tệp ảnh, network hoặc nhiều lần context.save**. Nếu save thất bại, dùng rollback/điều phối đúng; unique constraints và mergePolicy cũng phải được cấu hình theo mô hình Core Data thật.

### Merge về UI

Có thể cấu hình viewContext.automaticallyMergesChangesFromParent = true khi phù hợp với persistent container. Với nhiều context, cần hiểu conflict policy và change notifications; đừng tự chuyển object của private context vào viewContext để hiển thị.

## 23. Fetch nhanh với Core Data

~~~swift
let request = NSFetchRequest<MaintenanceTicketMO>(
    entityName: "MaintenanceTicketMO"
)
request.predicate = NSPredicate(
    format: "accountId == %@ AND status == %@",
    accountId,
    "PENDING"
)
request.sortDescriptors = [
    NSSortDescriptor(
        key: "updatedAtMs",
        ascending: false
    ),
    NSSortDescriptor(
        key: "ticketId",
        ascending: false
    )
]
request.fetchLimit = 50
request.fetchBatchSize = 25
~~~

Cần gọi fetch trong **đúng context queue**. Property updatedAtMs, status và ticketId phải có trong Core Data model; request chỉ minh họa cấu hình.

**fetchLimit** hạn chế số object trả cho query; **fetchBatchSize** điều chỉnh batching/faulting theo Core Data. Chúng không thay thế index hoặc làm query sai model tự tối ưu. Nếu danh sách rất lớn, dùng pagination/NSFetchedResultsController (UIKit) hoặc kiến trúc state/fetch phù hợp với SwiftUI và Core Data.

### Index và uniqueness trên Core Data

Thiết lập indexes/uniqueness constraints trong **Core Data model/schema** theo các API/khả năng phiên bản sử dụng, thay vì chạy tùy tiện CREATE INDEX trực tiếp vào file SQLite mà Core Data quản lý. Khi model thay đổi, cần migration tương ứng. Dùng Instruments và SQLite tracing theo công cụ được hỗ trợ để hiểu hiệu năng, không sửa file store bên dưới khi app đang sử dụng.

## 24. SwiftData model actor và ranh giới phiên bản

**SwiftData** có ModelContainer, ModelContext và @Model, cùng khả năng model actor cho công việc tránh giữ UI executor trong những trường hợp hỗ trợ (iOS 17+ và deployment target thích hợp).

Khung ý tưởng:

~~~swift
import SwiftData

@ModelActor
actor TicketStoreActor {
    func saveChanges() throws {
        // Fetch/insert/update qua modelContext trong actor.
        // Mọi model phải thuộc context đúng.
        try modelContext.save()
    }
}
~~~

Đây là **khung API**, không phải ví dụ mô hình Ticket hoàn chỉnh; cần khai báo @Model entities và tạo actor với đúng ModelContainer. Không tạo actor mới cho từng query nếu việc đó phá ownership hoặc làm nặng khởi tạo.

### Giới hạn quan trọng

- Một actor bảo vệ truy cập vào state/context theo actor isolation; nó **không** khiến mọi save trở thành transaction xuyên tệp và API server.
- Không truyền SwiftData @Model object sống qua các actor một cách tùy tiện; dùng persistent identifiers/DTO và fetch lại trong context đích khi phù hợp.
- Những thay đổi chưa được save có vòng đời khác dữ liệu đã commit.
- SwiftData có giới hạn/khác biệt API theo phiên bản iOS; kiểm tra chính xác deployment target trước khi chọn cho app đang hỗ trợ iOS cũ.
- Nếu cần kiểm soát SQL/index ở mức thấp, có thể lựa chọn Core Data với model phù hợp hoặc SQLite trực tiếp qua một abstraction có quản lý concurrency rõ ràng.

**Khác với Room**, không nên tự cho rằng mọi annotation index/query của Room có bản dịch trực tiếp sang SwiftData. Thiết kế storage theo năng lực thực tế của framework.

## 25. SQLite trực tiếp trên iOS: một connection không nên dùng bừa nhiều queue

Khi dùng SQLite3 API trong Swift/Objective-C:

1. Mở database connection có owner rõ ràng.
2. Chuẩn bị statement bằng sqlite3_prepare_v2 hoặc API thích hợp.
3. Bind tham số qua sqlite3_bind_xxx, không nối user text vào SQL.
4. Step/finalize mọi statement, đóng cursor đúng lúc.
5. Điều phối connection/transaction trên serial executor hoặc một cơ chế synchronization an toàn theo SQLite threading mode thực tế.
6. Không chạy synchronous sqlite3_step của query dài trên main thread.
7. Dùng BEGIN/COMMIT/ROLLBACK đúng một connection, không trộn operation của hai transaction độc lập.
8. Kiểm tra return codes (SQLITE_BUSY, FULL, CONSTRAINT, IOERR...) và xử lý lỗi có căn cứ.
9. Không chờ HTTP hoặc UI interaction trong transaction.

### SQL transaction rõ ràng

~~~sql
BEGIN IMMEDIATE;

UPDATE tickets
SET note = ?,
    dirty = 1,
    local_revision = local_revision + 1
WHERE account_id = ?
  AND id = ?;

INSERT INTO edit_history (
    event_id, account_id, ticket_id, description
) VALUES (?, ?, ?, ?);

INSERT INTO sync_operations (
    operation_id, account_id, ticket_id, state
) VALUES (?, ?, ?, 'PENDING');

COMMIT;
~~~

**Đây là câu lệnh kế hoạch**, không được gửi toàn bộ với placeholder ? mà không bind tham số. Nếu statement nào thất bại, rollback transaction. Cần kiểm tra UPDATE thay đổi đúng một row và ràng buộc unique/foreign key của schema.

SQLite3 threading mode và việc một connection có được dùng song song không là vấn đề kỹ thuật riêng; ưu tiên **serial DB owner** với truy cập có kiểm soát thay vì dựa vào tình cờ mọi callback đến cùng thread.
## 26. Optimistic concurrency ngay trên database local

Transaction bảo đảm một nhóm thay đổi cùng commit, nhưng không tự quyết định ai được ghi đè khi **hai màn hình hoặc worker** cùng sửa một phiếu.

### Lost update

~~~text
T0: Editor A đọc phiếu #42, localRevision=5.
T1: Editor B đọc phiếu #42, localRevision=5.
T2: B ghi note mới, revision=6.
T3: A ghi note từ revision=5 mà không kiểm tra.
T4: Note của B bị ghi đè, dù từng transaction đều ACID.
~~~

### Kiểm tra phiên bản trong UPDATE

~~~sql
UPDATE tickets
SET note = ?,
    local_revision = local_revision + 1,
    dirty = 1
WHERE account_id = ?
  AND id = ?
  AND local_revision = ?;
~~~

Nếu số row bị ảnh hưởng là **1**, snapshot đầu vào khớp revision hiện tại. Nếu là **0**, phiếu đã đổi hoặc không tồn tại/khác account; repository cần đọc lại và đưa ra conflict policy, **không** tự chạy UPDATE bỏ điều kiện version.

### Room DAO mở rộng

~~~kotlin
@Query(
    "UPDATE tickets SET note = :newNote, " +
        "localRevision = localRevision + 1, dirty = 1 " +
        "WHERE accountId = :accountId AND id = :ticketId " +
        "AND localRevision = :expectedRevision"
)
suspend fun updateIfUnchanged(
    accountId: String,
    ticketId: String,
    expectedRevision: Long,
    newNote: String
): Int
~~~

**Đây là một phương thức DAO bổ sung** đặt trong TicketDao, không phải hàm top-level. Dùng kết quả row count trong **cùng transaction** với history và sync queue. Nếu return 0, ném domain conflict để rollback.

### Local revision khác server revision

- **localRevision** thay đổi mỗi lần app sửa local.
- **serverVersion/ETag** định danh bản remote mà server đã xác nhận.
- Khi sync, cần kiểm tra server version qua If-Match hoặc domain precondition theo API contract.
- Offline edit có thể tạo nhiều local revisions trước khi server chấp nhận.
- Không dùng localRevision=7 làm bằng chứng server cũng đang revision 7.

## 27. Hai worker cùng muốn lấy một pending operation

Một vấn đề khác: hai worker chạy gần nhau, đều đọc queue **PENDING**, rồi cùng upload một operation.

### Phản ví dụ

~~~text
Worker A: SELECT op-42-v3 WHERE state=PENDING
Worker B: SELECT op-42-v3 WHERE state=PENDING
Worker A: upload
Worker B: upload trùng
~~~

### Atomic claim

Trong transaction ngắn:

~~~sql
UPDATE sync_operations
SET state = 'IN_FLIGHT'
WHERE operation_id = ?
  AND account_id = ?
  AND state = 'PENDING';
~~~

Nếu row count = **1**, worker giành được operation; nếu 0, nó đã bị worker khác claim hoặc không còn hợp lệ. Việc claim phải nằm trong một write transaction hoặc một thao tác nguyên tử có điều kiện tương đương; không dùng SELECT rồi UPDATE tách rời mà không chống race.

**Không upload trong DB transaction.** Sau claim/commit, thực hiện HTTP request ở ngoài. Nếu process bị kill khi IN_FLIGHT, cần **lease/timeout và recovery policy** để đưa operation về trạng thái có thể đối soát mà không tạo trùng.

### Timeout sau server commit

Client timeout **không chứng minh server rollback**. Operation ID ổn định và backend idempotency/reconciliation cần được dùng khi retry; đừng tạo ID mới chỉ vì request trước không có response.

### Tài khoản

Worker chỉ claim operation có **ownerAccountId** phù hợp; trước network write cần session có quyền. Khi A logout và B login, operation A không được gửi bằng token B.

## 28. Migration: index/schema thay đổi sau khi đã phát hành

Thêm một index hoặc cột vào app đã có dữ liệu là **schema migration**, không chỉ chỉnh @Entity.

### Trên Android Room

Ví dụ phiên bản 1 sang 2 cần thêm index cho query danh sách:

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "CREATE INDEX IF NOT EXISTS " +
                "idx_tickets_account_updated_id " +
                "ON tickets(accountId, updatedAtMs, id)"
        )
    }
}
~~~

**Điều kiện:** đây là API migration kiểu Room/SQLite support tương ứng phiên bản Room của dự án; database schema v1 giả định đã có bảng tickets và chưa có index được nêu. Khi nâng version, cần cập nhật @Database(version=2), cấu hình addMigrations(MIGRATION_1_2), export schema và chạy migration tests. Nếu index đã có từ v1 như phần 12, **không cần tạo lại index đó**: ví dụ này mô tả **một nhánh nâng cấp giả định riêng** để học migration, không được chép thẳng vào cùng app demo mà không đối chiếu schema.

### Tránh giải pháp mất dữ liệu

**Không dùng fallbackToDestructiveMigration() vô điều kiện** cho một DB chứa phiếu offline chưa đồng bộ. Xóa database để đổi schema có thể làm mất bản nháp và operation queue chưa gửi.

### Khi index lớn được tạo

Tạo index có thể cần thời gian và disk tạm, đặc biệt trên máy cũ. Nên:

1. Tối giản số index cần tạo.
2. Kiểm tra dung lượng còn trống theo policy nếu dữ liệu lớn.
3. Không tạo index từ UI thread với SQLite blocking call.
4. Thử nâng cấp từ các phiên bản ứng dụng thực đã phát hành.
5. Kiểm tra row count/constraints và dữ liệu pending sau migration.
6. Có kế hoạch lỗi migration và phục hồi thay vì xóa DB.
7. Đo thời gian mở app lần đầu sau update trên thiết bị mục tiêu.

### Trên iOS

Core Data/SwiftData schema evolution có cơ chế migration riêng và giới hạn theo version; nếu dùng SQLite3 trực tiếp cần quản lý **PRAGMA user_version**, migration scripts/transaction và kiểm tra schema, không tự sửa file Core Data SQLite bằng raw SQL ngoài framework.

## 29. Bảo mật và phân vùng dữ liệu trên thiết bị

Một database nằm trong app sandbox **không tự đồng nghĩa được mã hóa ở cấp ứng dụng**. Quy tắc bảo vệ phụ thuộc OS file protection, Keystore/Keychain, mã hóa storage và threat model.

### Các dữ liệu khác nhau

| Dữ liệu | Cần cân nhắc |
|---|---|
| Danh mục công khai | Có thể cache đơn giản, nhưng vẫn kiểm tra integrity |
| Ghi chú phiếu bảo trì | Phân quyền account/tenant, retention, mã hóa khi cần |
| Ảnh hiện trường | Quyền truy cập file, metadata, backup và xóa |
| Access/refresh token | Android Keystore-backed secret store hoặc iOS Keychain thích hợp |
| Pending operation payload | Không lưu token; owner và revision rõ; mã hóa nếu nhạy cảm |
| Lịch sử/audit | Không tự CASCADE delete trái quy định lưu trữ |
| SQL diagnostics | Redact account data, note, token và file paths nhạy cảm |

### Mỗi query phải được scope

Nếu ứng dụng nhiều tài khoản:

~~~sql
SELECT id, status
FROM tickets
WHERE account_id = ?
ORDER BY updated_at_ms DESC;
~~~

Không chỉ query:

~~~sql
SELECT id, status FROM tickets;
~~~

rồi hy vọng UI tự ẩn những row của account khác. Ngoài query scoping, cần kiểm soát data access ở repository và policy xóa/cô lập khi logout.

### Biện pháp khác

- Xác minh owner trước khi worker gửi network write.
- Hủy/vô hiệu các query/observer cũ khi chuyển account.
- Không giữ khóa bí mật/plaintext token trong Room entity tùy tiện.
- Kiểm thử backup/restore khi Keystore key không được chuyển sang thiết bị mới.
- Không ghi raw SQL với input cá nhân vào log production.
- Xem xét chính sách ngăn snapshot màn hình nhạy cảm nếu sản phẩm yêu cầu.
- Server vẫn enforce quyền khi nhận sync, dù local DB đã cho ghi nháp.

## 30. Khi database báo lỗi: không đổ lỗi cho người dùng

| Nhóm lỗi | Điều có thể đã xảy ra | UX/recovery phù hợp |
|---|---|---|
| **UNIQUE/CONSTRAINT** | Dữ liệu trùng khóa hoặc vi phạm ràng buộc | Domain conflict cụ thể; không báo thiếu mạng |
| **FOREIGN KEY** | Parent không tồn tại hoặc quan hệ sai | Xác minh data flow/schema, rollback |
| **SQLITE_BUSY/LOCKED** | Contention/transaction giữ tài nguyên | Chờ/retry giới hạn theo contract; giảm transaction duration |
| **SQLITE_FULL** | Database không còn đủ dung lượng theo kết quả engine | Giữ text trên màn hình, hướng giải phóng dung lượng, không báo đã lưu |
| **SQLITE_IOERR** | I/O failure | Không tự suy mọi IOERR là hết dung lượng |
| **SQLITE_CORRUPT** | Database hỏng theo kết quả engine | Khóa thao tác nguy hiểm, recovery/backup policy |
| **Cancellation** | Caller/Job không còn cần kết quả, hoặc lifecycle đổi | Không hiện như lỗi mạng; kiểm tra transaction đã commit hay chưa |
| **Schema/migration lỗi** | App/DB version không tương thích hoặc migration sai | Không xóa nháp bằng fallback vô điều kiện |

SQLite extended error codes, Room exceptions và Core Data NSError có chi tiết riêng. Ánh xạ UI theo **bằng chứng thực**, không tự bịa nguyên nhân kỹ thuật từ exception chung.

### Khi Save thất bại

Thông điệp có ích:

> **Chưa lưu được phiếu trên thiết bị. Nội dung đang nhập vẫn ở màn hình này. Hãy thử lại; nếu lỗi tiếp diễn, kiểm tra dung lượng hoặc liên hệ hỗ trợ.**

Nếu app biết chắc SQLITE_FULL, có thể cụ thể:

> **Thiết bị không đủ dung lượng để lưu bản nháp. Giải phóng dung lượng rồi thử lại.**

Không được nói “Đã lưu” khi transaction rollback. Nếu text chỉ ở memory, **không hứa còn sau process death**.

## 31. Cancellation và process death quanh transaction

Có bốn thời điểm khác nhau:

~~~text
T0  User nhấn Lưu, ViewModel hiển thị Saving.
T1  DB transaction bắt đầu.
T2  DB COMMIT thành công.
T3  UI nhận receipt và hiển thị Đã lưu local.
~~~

### Nếu Activity/SwiftUI View biến mất trước T1?

Nếu Job/Task của màn hình bị hủy và local write chưa chạy, không có commit. App phải không tự hứa lưu. Với nhu cầu lưu bảo đảm sau khi user nhấn, có thể cần owner nghiệp vụ bền vững hơn UI và/hoặc cơ chế ghi nhận ý định nhanh trong local storage.

### Nếu bị hủy giữa T1 và T2?

Theo transaction API, cancellation có thể làm rollback nếu chưa commit. Cần dùng framework đúng contract; không nuốt CancellationException, không biến một trạng thái không chắc chắn thành “đã lưu”.

### Nếu process bị kill sau T2 nhưng trước T3?

Transaction đã commit, nhưng UI chưa kịp thông báo. Khi app mở lại, repository cần **đọc nguồn sự thật local** và phản ánh trạng thái thật, thay vì coi Save thất bại vì trước đó chưa thấy snackbar.

### Nếu user sửa thêm khi snapshot cũ đang lưu?

Receipt của revision cũ không có nghĩa revision mới đã được commit. Giữ **draftRevision/savedRevision** để UI nói đúng điều đã lưu.

### Không dựa vào onDestroy/onTerminate

Android onDestroy và các callback iOS scene/app không được bảo đảm chạy trước mọi kill/crash. **Không để việc ghi database duy nhất ở callback “ứng dụng sắp đóng”.**

## 32. Đo hiệu năng mà không khóa màn hình

### Android

- Dùng **System Trace/Perfetto** để quan sát main-thread stalls, frame timing và scheduling.
- Dùng **Database Inspector** hoặc công cụ SQLite phù hợp để xem bảng/query trong môi trường phát triển.
- Dùng Android **StrictMode** khi phù hợp để phát hiện disk/network access không nên xảy ra trên main thread.
- Dùng **Macrobenchmark** cho màn hình danh sách/lưu theo luồng người dùng và cold/warm start.
- Dùng EXPLAIN QUERY PLAN và DB fixture gần thực tế; phân biệt query latency với tổng thời gian render.

### iOS

- Dùng **Instruments — Time Profiler** và các công cụ Core Data/SQLite phù hợp để xem thời gian ở main thread và background queues.
- Xác minh fetch batch size, predicate, sort descriptors, faulting và object allocations.
- Kiểm tra Swift concurrency actor hops, private context execution và UI update.
- Thử trên thiết bị thật với dữ liệu lớn và chế độ tiết kiệm pin/background.

### Các chỉ số đáng đo

| Chỉ số | Câu hỏi |
|---|---|
| Transaction commit latency | Một thao tác Save chiếm bao lâu? |
| Query p50/p95/p99 | Tốc độ có ổn ở các máy chậm và khi data lớn? |
| Row count/query | Có đang đọc nhiều row không cần thiết? |
| Number of queries/screen | Có N+1 hoặc collector trùng không? |
| Main-thread blocked time | User có bấm/cuộn được khi DB làm việc? |
| Index size/write amplification | Index mới có làm ghi chậm hoặc DB lớn quá không? |
| WAL file growth/checkpoint | Có reader/transaction giữ quá lâu không? |
| Offline queue recovery | Sau crash có operation bị bỏ sót hoặc gửi trùng không? |
| Account isolation | Có row/ảnh/queue từ tài khoản khác lọt ra UI không? |

Không invent benchmark: nếu chưa đo, ghi **chưa đo** và nêu cách đo, không gán con số thành kết quả thực tế.
## 33. Chiến lược kiểm thử transaction và query trên thiết bị

Một test giao diện **bấm Lưu rồi thấy Snackbar** chưa chứng minh transaction có atomicity. Cần kết hợp nhiều mức kiểm thử:

### 33.1. Unit test logic thuần

- Tạo operation ID/revision, kiểm tra quyền sửa local, validate note.
- Map lỗi database thành domain errors phù hợp.
- Xử lý Save state **Saving → SavedLocally** chỉ khi repository trả receipt.
- Sau khi user sửa tiếp, savedRevision cũ không bị coi là bản mới đã lưu.

### 33.2. Integration test với database thật trong test

Trên Android có thể dùng Room **inMemoryDatabaseBuilder** cho nhiều test giao dịch nhanh. Nhưng cần kiểm tra thêm các tình huống trên disk để có evidence về **process death, WAL, file persistence và migration**.

Pseudocode một test rollback:

~~~text
Given:
  - tickets có phiếu #42, revision=5.
  - edit_history có 2 record liên quan #42.
  - sync_operations đã có operationId="op-existing".

When:
  - repository.saveDraft() được gọi với
    một eventId mới, nhưng operationId="op-existing".
  - SyncDao.insert gặp UNIQUE constraint.

Then:
  - saveDraft ném lỗi, không trả LocalSaveReceipt.
  - note/revision của #42 vẫn bằng trước transaction.
  - history count của #42 vẫn là 2.
  - sync queue không có operation mới.
  - UI không hiển thị "Đã lưu trên thiết bị".
~~~

Đoạn này là **test specification**, không phải mã JUnit độc lập. Khi triển khai, cần dùng fixture/DAO seed đủ dữ liệu và assertions trên snapshot sau rollback.

### 33.3. Test song song có điều khiển

- Hai Save cùng expectedRevision=5; chỉ một UPDATE conditional có thể ảnh hưởng một row, thao tác kia phải xử lý conflict.
- Một worker claim operation trước, worker khác thử claim cùng operation; đúng một claim thành công.
- Reader bắt đầu transaction snapshot, writer commit; reader không thấy một tổ hợp nửa mới/nửa cũ.
- Người dùng A logout và B login trong lúc response/worker cũ chạy; không có dữ liệu A xuất hiện ở phiên B.
- Cancellation đến trước và sau COMMIT: đối chiếu trạng thái DB thật, không suy từ việc UI bị hủy.

Dùng **barrier/scheduler có kiểm soát** trong concurrency tests. Không dựa vào Thread.sleep ngẫu nhiên rồi đánh dấu PASS vì không có lỗi trong một lần chạy.

### 33.4. Test trên disk và nâng cấp

- Tạo file database và commit, đóng/reopen database để đọc lại.
- Thử migration từ từng phiên bản schema đã phát hành, kiểm tra row count và indexes.
- Kiểm tra backup/restore theo policy, đặc biệt với encryption key trong Keystore/Keychain.
- Với SQLite lỗi storage full, dùng fixture/test environment cho phép giả lập hoặc dựa vào lỗi đã phân loại rõ; không làm đầy bộ nhớ máy người dùng ngoài chủ đích.
- Test khi process bị kill ở những mốc khác nhau bằng harness/instrumentation phù hợp, không chỉ gọi Activity.onDestroy.

## 34. Ma trận kiểm thử thực tế

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| LS-01 | Ba thao tác DB cùng thành công | Một commit; ticket/history/queue nhất quán |
| LS-02 | Lỗi ở UPDATE bước đầu | Rollback, không có history/queue mới |
| LS-03 | Lỗi ở INSERT history | UPDATE ticket rollback |
| LS-04 | Lỗi UNIQUE ở queue bước cuối | Ticket và history rollback |
| LS-05 | Foreign key tham chiếu parent không có | Không commit child không hợp lệ |
| LS-06 | UPDATE không tìm thấy account/ticket | Không trả receipt, rollback |
| LS-07 | Hai request Save cùng operation ID | Không tạo hai operation mới ngoài ý muốn |
| LS-08 | Save với expectedRevision đã cũ | UPDATE 0 row; hiện local conflict |
| LS-09 | Hai editor cùng revision ghi đồng thời | Không silently lost update |
| LS-10 | Worker đọc queue trước COMMIT | Không thấy partial operation chưa commit |
| LS-11 | Worker claim một operation hai lần | Chỉ một worker thắng |
| LS-12 | Worker crash khi IN_FLIGHT | Recovery/lease policy, không bỏ mất operation |
| LS-13 | Server commit nhưng HTTP timeout | Không kết luận fail; retry/đối soát theo idempotency |
| LS-14 | Local commit xong, UI task bị hủy | Lần mở lại đọc đúng bản đã commit |
| LS-15 | Hủy trước khi local transaction bắt đầu | Không tự báo đã lưu |
| LS-16 | Hủy khi transaction còn chạy | Theo contract rollback/cancel; không trả success giả |
| LS-17 | Process death trước COMMIT | Không có partial rows |
| LS-18 | Process death sau COMMIT | Database restore được bản đã lưu |
| LS-19 | Device hết dung lượng khi save | Lỗi đúng, giữ dữ liệu UI đang nhập |
| LS-20 | SQLite IOERR không rõ nguyên nhân | Không tự gọi là SQLITE_FULL |
| LS-21 | Transaction giữ lock lâu | Đo contention, không freeze main thread |
| LS-22 | WAL reader và writer song song | Reader thấy snapshot nhất quán |
| LS-23 | Reader giữ transaction lâu | Phát hiện checkpoint/WAL growth nếu có |
| LS-24 | Query có account/status index | Plan và latency hợp lý trên fixture lớn |
| LS-25 | Sort thiếu index phù hợp | Nhận ra temporary sort khi planner chọn |
| LS-26 | Tạo index mới trên bảng lớn | Đo migration time/disk |
| LS-27 | Thêm quá nhiều indexes | Đo chi phí insert/update tăng |
| LS-28 | Query account A trong DB có A và B | Không trả row B |
| LS-29 | User B login sau A | Không render/worker gửi dữ liệu A |
| LS-30 | Trang LIST có 10.000 phiếu | Không load/render toàn bộ một lúc |
| LS-31 | Offset sâu so với keyset | Đo latency và số rows cần quét |
| LS-32 | Hai row cùng updatedAtMs | ID tie-breaker cho thứ tự ổn định |
| LS-33 | Ghi giữa hai lượt pagination | Không giả định các trang là một snapshot duy nhất |
| LS-34 | Danh sách với tên thiết bị | Không tạo N+1 queries ngoài ý muốn |
| LS-35 | LIKE wildcard đầu chuỗi | Xem plan, không giả định B-tree tối ưu |
| LS-36 | Query FTS tiếng Việt | Kiểm chứng tokenizer, dấu và kỳ vọng tìm kiếm |
| LS-37 | Room Flow bị invalidation | UI phát snapshot mới, không phát bản nửa commit |
| LS-38 | Activity recreation/Fragment view destroy | Không giữ collector/view cũ |
| LS-39 | Compose recomposition | Không tạo DB/repository mới tùy ý |
| LS-40 | Core Data private context save | UI không bị chặn bởi fetch/write lớn |
| LS-41 | NSManagedObject truyền sai queue | Không thiết kế cross-thread object access |
| LS-42 | Core Data save lỗi | Context rollback, UI không báo thành công |
| LS-43 | SwiftData model actor được dùng | Context/actor isolation hợp lệ với OS target |
| LS-44 | SQLite3 statement lỗi giữa transaction | Rollback, finalize/cleanup statement |
| LS-45 | Migration Room v1 → v2 | Dữ liệu, foreign keys/indexes còn đúng |
| LS-46 | Migration thiếu disk hoặc lỗi schema | Không destructive wipe bản nháp |
| LS-47 | File ảnh commit lệch DB | Recovery dọn orphan/reconcile file metadata |
| LS-48 | Token/ảnh bí mật trong logs | Không lộ dữ liệu nhạy cảm |
| LS-49 | Font scale/TalkBack/VoiceOver | Thông báo lưu/chưa lưu rõ ràng |
| LS-50 | Background sync cần quyền server | Chỉ gửi bằng account và phiên đủ điều kiện |

**Không tự đánh dấu PASS khi chưa chạy.** Test báo cáo cần gồm build/OS, loại storage, dataset, size bảng, phiên bản SQLite/Room/iOS framework khi biết, query plan/trace cần thiết, kết quả quan sát và bằng chứng đã ẩn dữ liệu nhạy cảm.

## 35. Bài thực hành: rollback ở bước cuối, sau đó đồng bộ an toàn

**Bối cảnh giả định duy nhất:** nhân viên **worker-A** dùng app bảo trì ngoại tuyến trên Android hoặc iOS. Database local có ba bảng tickets, edit_history và sync_operations. Local DB dùng giao dịch để commit cả ba thay đổi; backend có hỗ trợ idempotency theo operation ID.

### 35.1. Dữ liệu ban đầu

Tại **10:00 ngày 15/12/2026 (giờ Việt Nam, UTC+7)**:

**Bảng tickets có đúng hai row thuộc worker-A:**

| id | note | localRevision | dirty | updatedAtMs |
|---|---|---:|---|---:|
| 42 | Chưa thay bộ lọc | 5 | false | 1000 |
| 99 | Chờ kiểm tra máy | 1 | false | 2000 |

**Bảng edit_history** có đúng **2 row**, đều thuộc phiếu #42, với hai event ID cũ khác các ID trong bài tập.

**Bảng sync_operations** có đúng **1 row**, operation ID **op-99-v1** thuộc phiếu #99, state **PENDING**.

Các giá trị updatedAtMs **1000, 2000, 3000** là số đồng hồ giả lập tăng dần trong fixture để kiểm tra sắp xếp, **không phải Unix epoch thực**. Hai phiếu cùng account worker-A; không có row nào của tài khoản khác trong dữ kiện ban đầu.

### 35.2. Một timeline liên tục

| Mốc | Giờ | Sự kiện |
|---|---|---|
| T0 | 10:00 | Database có trạng thái ban đầu như trên |
| T1 | 10:01 | A sửa text trên UI của phiếu #42 thành **Đã thay bộ lọc**, chưa bấm Lưu |
| T2 | 10:02 | Save attempt 1: transaction UPDATE #42 lên revision 6, INSERT history event **edit-42-v6**, rồi INSERT queue với operation ID **op-99-v1**; INSERT cuối vi phạm UNIQUE vì ID đã tồn tại; transaction rollback |
| T3 | 10:03 | UI vẫn giữ note **Đã thay bộ lọc**; A bấm Lưu lại, lần này transaction dùng event **edit-42-v6** và operation **op-42-v6**, updatedAtMs=3000; cả ba bước commit thành công |
| T4 | 10:04 | Worker claim **op-42-v6** bằng conditional UPDATE từ PENDING sang IN_FLIGHT và commit |
| T5 | 10:05 | Worker gửi op-42-v6; server commit nhưng response bị mất, client timeout; queue được đánh dấu **UNKNOWN_OUTCOME** theo policy |
| T6 | 10:06 | OS kết thúc process; app được mở lại và đọc local DB |
| T7 | 10:07 | Backend xác nhận **op-42-v6** đã xử lý; repository đặt row queue thành SYNCED và chỉ làm sạch dirty nếu localRevision vẫn là 6 |
| T8 | 10:08 | A logout, B login; UI thuộc account B, không có quyền xem data local của A |

**Giả định thêm:** không có thao tác ghi phiếu #42 khác trong các mốc trên; event/operation IDs đều ổn định như mô tả; server có giao thức nhận/đối soát cùng operation ID. Dữ liệu A có thể còn trên thiết bị sau T8 theo retention policy nhưng **phải bị cô lập/khóa khỏi B**.

### 35.3. Nhiệm vụ

1. Sau T1, DB đã thay note chưa? UI có quyền nói Đã lưu trên thiết bị không?
2. Sau T2, xác định **note, revision, dirty, updatedAtMs** của phiếu #42, và số row mỗi bảng.
3. Giải thích tại sao lỗi INSERT ở bước cuối vẫn rollback UPDATE và history.
4. Sau T3, tính lại số row của cả ba bảng và trạng thái phiếu #42.
5. Sau T3, truy vấn tất cả phiếu worker-A ORDER BY updatedAtMs DESC, id DESC trả phiếu nào trước?
6. Nêu các index phù hợp cho danh sách mọi phiếu của account và danh sách theo status.
7. Ở T4, nếu hai worker cùng claim op-42-v6, làm sao bảo đảm chỉ một worker thắng?
8. Ở T5, được phép đổi state sang SYNCED chưa? Có thể chắc chắn server chưa commit không?
9. Sau T6, repository nên hiển thị trạng thái phiếu và queue thế nào, bất kể UI cũ có kịp nhận receipt hay không?
10. Tại T7, điều kiện nào được dùng trước khi đặt dirty=false?
11. Tại T8, vì sao account B không thể lấy queue của A gửi với token B?
12. Viết pseudocode Room.withTransaction cho T3 và giải thích vì sao không gửi network trong transaction.
13. Thiết kế iOS Core Data equivalent với private context, một lần save và rollback khi lỗi.
14. Nêu sự khác nhau giữa localRevision=6 và server revision/ETag.
15. Thiết kế tối thiểu **8 test case** gồm rollback UNIQUE, commit, concurrent claim, timeout, process death, account switch, query plan và main-thread responsiveness.

### 35.4. Tự đối chiếu sau khi giải

<details>
<summary>Chỉ mở sau khi đã tự tính dữ liệu và thiết kế test</summary>

**1.** T1 chỉ đổi **UI state**. DB vẫn giữ note cũ, không có local commit và chưa được báo Đã lưu.

**2.** T2 rollback toàn bộ: phiếu #42 vẫn note **Chưa thay bộ lọc**, revision **5**, dirty **false**, updatedAtMs **1000**. Row counts giữ nguyên: tickets **2**, history **2**, queue **1**.

**3.** Ba thao tác nằm trong một transaction. INSERT trùng operation ID ném lỗi, block không trả thành công nên transaction rollback cả UPDATE và history.

**4.** T3 commit thành công: tickets **2** (vẫn hai phiếu), edit_history **3**, sync_operations **2**. Phiếu #42 có note **Đã thay bộ lọc**, revision **6**, dirty **true**, updatedAtMs **3000**. Queue gồm op-99-v1 và op-42-v6.

**5.** Danh sách sắp theo thời gian giảm dần: phiếu **#42** (3000) trước **#99** (2000).

**6.** Index (account_id, updated_at_ms, id) cho danh sách mọi phiếu; (account_id, status, updated_at_ms, id) khi còn lọc theo status. Đo EXPLAIN QUERY PLAN và write overhead trên fixture thật.

**7.** Conditional UPDATE chỉ chuyển PENDING → IN_FLIGHT nếu state vẫn đúng, dựa vào row count. Chỉ worker nhận row count 1 được upload. Xử lý lease/recovery nếu worker chết.

**8.** Ở T5 chưa có ack từ client, nên queue có thể ở UNKNOWN_OUTCOME; không báo SYNCED và không khẳng định server chưa nhận. Dùng lại operation ID để đối soát.

**9.** Sau T6 đọc lại DB: phiếu #42 đã lưu local, queue op-42-v6 vẫn tồn tại với trạng thái chưa có xác nhận (**UNKNOWN_OUTCOME**), UI không tự suy đã sync.

**10.** Chỉ xóa dirty nếu bản vừa được backend xác nhận khớp revision hiện tại; nếu user đã sửa revision mới, vẫn còn thay đổi chưa đồng bộ.

**11.** Operation có owner worker-A; auth token của worker-B không được dùng cho payload A. Storage, query, worker và permissions phải tách theo account.

**12.** Gói UPDATE + INSERT history + INSERT queue trong một Room.withTransaction; network upload nằm ngoài transaction để tránh giữ DB writer lock lâu và để queue bền vững.

**13.** Dùng NSPersistentContainer.performBackgroundTask, sửa các managed objects trong private context, save một lần, rollback nếu failure; không truy cập cùng NSManagedObject từ main queue.

**14.** Local revision là bộ đếm phiên bản trên thiết bị; backend revision/ETag chỉ có ý nghĩa khi server xác nhận và có thể khác. Không suy hai số phải bằng nhau.

**15.** Có thể chọn LS-04, LS-07, LS-11, LS-13, LS-18, LS-24, LS-29, LS-40. Không đánh dấu PASS nếu chưa chạy.

</details>
## 36. Checklist thiết kế trước khi phát hành

### Transaction và tính nhất quán

- [ ] Có danh sách cụ thể các thao tác phải commit/rollback cùng nhau.
- [ ] Dùng Room.withTransaction, Core Data context save hoặc SQLite transaction API phù hợp, không tự ghép nhiều lần save không có ranh giới.
- [ ] Bước ghi bắt buộc thất bại sẽ làm rollback, không bị catch rồi cho commit phần còn lại.
- [ ] Ràng buộc PRIMARY KEY, UNIQUE, NOT NULL và FOREIGN KEY phản ánh đúng domain.
- [ ] Có policy cho CASCADE/RESTRICT/soft delete và lịch sử audit.
- [ ] Không chờ HTTP, UI dialog hoặc xử lý ảnh nặng trong DB transaction.
- [ ] Không hứa file I/O và SQLite commit có atomicity xuyên hai hệ thống.
- [ ] Receipt chỉ được phát sau local commit, không trước đó.
- [ ] Có định nghĩa savedRevision/draftRevision để không báo revision mới đã lưu khi đang gõ.
- [ ] Có policy xử lý cancellation trước/trong/sau commit và process death.
- [ ] Có guard local optimistic revision nếu nhiều màn hình/worker có thể ghi cùng row.

### Index và truy vấn

- [ ] Index được chọn từ WHERE, JOIN, ORDER BY thực tế và khối lượng dữ liệu.
- [ ] Hiểu composite index và leftmost-prefix, không tạo index vô tội vạ.
- [ ] Foreign-key child columns có index phù hợp khi cần.
- [ ] Đã xem EXPLAIN QUERY PLAN và đo query latency trên fixture lớn.
- [ ] Có giới hạn số row và pagination/lazy list khi danh sách dài.
- [ ] Có tie-breaker trong ORDER BY để phân trang ổn định hơn.
- [ ] Không mắc N+1 queries hoặc lọc dữ liệu hàng nghìn row trên main thread.
- [ ] Search LIKE/FTS có chính sách tokenizer/collation và performance test.
- [ ] Đo chi phí write amplification và dung lượng index, không chỉ SELECT.

### Không chặn giao diện

- [ ] Android dùng suspend DAO/Flow và ViewModel scope đúng.
- [ ] Không dùng runBlocking hoặc allowMainThreadQueries trên UI chỉ để né kiến trúc.
- [ ] Compose collection gắn lifecycle, Fragment dùng viewLifecycleOwner.
- [ ] iOS Core Data thao tác nặng trên private-queue context; managed object không truyền sai queue.
- [ ] SwiftData model actor/context owner tuân phiên bản iOS hỗ trợ.
- [ ] SQLite3 direct access có queue/executor và statement lifecycle rõ.
- [ ] Mapping/decode/ảnh lớn không chiếm main thread khi render.
- [ ] Có đo dropped frames, main-thread blocking và transaction latency.

### Offline, bảo mật và vận hành

- [ ] Queue sync và local draft được ghi bền vững trong transaction phù hợp.
- [ ] Worker claim operation atomically, có recovery sau crash.
- [ ] Retry network dùng operation ID/idempotency hoặc đối soát phía server.
- [ ] Không coi local saved là server synced.
- [ ] Account/tenant scope có trong query, transaction và worker ownership.
- [ ] Không upload operation A bằng token B sau account switch.
- [ ] Keychain/Keystore/OS file protection/encryption được thiết kế theo threat model.
- [ ] Token/ghi chú/ảnh nhạy cảm không xuất hiện trong SQL logs.
- [ ] Migration không destructive wipe dữ liệu pending của người dùng.
- [ ] Error mapping phân biệt constraint, busy, full, I/O, corruption và cancellation.
- [ ] Đã test rollback từng bước, concurrency, process death, migration, offline và UI accessibility.
- [ ] Mọi ca chưa chạy ghi NOT RUN; không tuyên bố PASS dựa trên code ví dụ.

## 37. Tài liệu chính thức để đối chiếu

Cú pháp và phiên bản Room, Core Data, SwiftData, SQLite/OS có thể khác nhau theo dự án. Nên đối chiếu documentation cho phiên bản SDK/deployment target đang sử dụng và kiểm chứng bằng test; các ví dụ trong bài là **minh họa học thuật, chưa chạy build trong project**.

### SQLite

- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): BEGIN/COMMIT/ROLLBACK và quyền writer.
- [SQLite — Atomic Commit](https://www.sqlite.org/atomiccommit.html): nguyên lý commit bền vững trong SQLite.
- [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html): WAL, snapshots và checkpoint.
- [SQLite — Query Planner](https://www.sqlite.org/queryplanner.html): chọn kế hoạch truy vấn và indexes.
- [SQLite — EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html): đọc plan SEARCH/SCAN và temporary sort.
- [SQLite — CREATE INDEX](https://www.sqlite.org/lang_createindex.html): định nghĩa index, unique và cột trong index.
- [SQLite — Foreign Key Support](https://www.sqlite.org/foreignkeys.html): ràng buộc cha–con và index child.
- [SQLite — Result and Error Codes](https://www.sqlite.org/rescode.html): BUSY, FULL, CONSTRAINT, IOERR và các kết quả khác.

### Android

- [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room): thành phần Room, DAO và DB.
- [Android Developers — Accessing data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): suspend queries, Flow và query arguments.
- [Android Developers — Define relationships between objects](https://developer.android.com/training/data-storage/room/relationships): @Relation và @Transaction.
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): migration, schema và test upgrade.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, queue và sync.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững theo điều kiện.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): repository/ViewModel và phân lớp trách nhiệm.

### iOS

- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata): persistent store, managed objects và contexts.
- [Apple Developer — NSPersistentContainer](https://developer.apple.com/documentation/coredata/nspersistentcontainer): viewContext và performBackgroundTask.
- [Apple Developer — NSManagedObjectContext](https://developer.apple.com/documentation/coredata/nsmanagedobjectcontext): context confinement, save và rollback.
- [Apple Developer — Using Core Data in the Background](https://developer.apple.com/documentation/coredata/using-core-data-in-the-background): thực thi background và truyền object identifiers.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata): ModelContainer, ModelContext và các API lưu trữ.
- [Apple Developer — ModelActor](https://developer.apple.com/documentation/swiftdata/modelactor): actor isolation trong SwiftData.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): đo hiệu năng ứng dụng trên thiết bị.

## 38. Kết luận

**Một truy vấn không chặn giao diện chưa đủ nếu nó trả quá nhiều dữ liệu; một transaction đúng chưa đủ nếu API vẫn cập nhật sai quyền hoặc backend.** Thiết kế local storage trên Android/iOS phải kết hợp ba mục tiêu:

1. **Đúng dữ liệu:** transaction/constraints bảo đảm phiếu, lịch sử và queue local nhất quán; lỗi một bước làm rollback các bước phụ thuộc.
2. **Đúng hiệu năng:** chỉ mục phục vụ query shape thực, có pagination, tránh N+1, dùng query plan và đo latency trên dữ liệu/thiết bị đại diện.
3. **Đúng vòng đời và ownership:** Room suspend/Flow hoặc Core Data private context/SwiftData actor không chiếm main thread, biết khi nào local commit hoàn tất và phân biệt với việc server xác nhận đồng bộ.

Khi một thao tác lưu thành công, hãy thông báo **Đã lưu trên thiết bị — chờ đồng bộ**; khi thất bại, giữ dữ liệu để người dùng sửa/thử lại. Khi worker gửi dữ liệu, hãy dùng account đúng, operation ID ổn định và kiểm tra version; khi UI đọc dữ liệu, hãy dùng source of truth của repository thay vì một bản cache rời. **Transaction, chỉ mục và concurrency chỉ thực sự hữu ích khi ứng dụng vừa bảo vệ tính nhất quán vừa duy trì trải nghiệm tương tác mượt trên thiết bị thật.**
