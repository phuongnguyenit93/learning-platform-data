# Integration test cho database, transaction và migration

Một unit test có thể chứng minh rằng hàm SaveNote gọi repository đúng một lần. Nhưng điều đó **chưa chứng minh** ghi chú đã lưu được xuống SQLite, hai bản ghi phải lưu cùng nhau đã commit nguyên tử, foreign key có hiệu lực, dữ liệu vẫn còn sau khi ứng dụng bị kết thúc, hoặc phiên bản mới mở được database do bản phát hành cũ tạo. Những câu hỏi đó thuộc phạm vi **integration test cho database, transaction và migration**.

Trong ứng dụng di động, database thường vừa là **nguồn dữ liệu offline** vừa là ranh giới bền vững trước network, lifecycle và cập nhật ứng dụng. Android có thể dùng **SQLite trực tiếp hoặc Jetpack Room**; iOS có thể dùng **SwiftData, Core Data hoặc SQLite qua một thư viện phù hợp**. Các lớp abstraction giúp giảm boilerplate, nhưng **không thay bằng chứng từ một persistent store và migration path có thật**.

Bài thuộc chương **Kiểm thử logic và dữ liệu** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, hiểu vòng đời, quyền truy cập, offline storage, tác vụ nền và đánh giá khi nào giải pháp đa nền tảng là phù hợp. Chúng ta dùng ứng dụng giả định **FieldNotes**: kỹ thuật viên **USER-A** thuộc tổ chức **ORG-1** tạo ghi chú **N-102**, đính tệp **ATT-7** và lưu offline; khi có mạng, outbox đồng bộ với server. **USER-B** thuộc **ORG-2** không được đọc N-102. Các ID, schema và số liệu trong phần thực hành là **fixtures học tập**, không phải dữ liệu sản phẩm thật.

**Trọng tâm:** một integration test chất lượng phải thao tác với **database implementation thật** (hoặc thành phần thật phù hợp phạm vi), chạy thao tác nghiệp vụ, đọc lại dữ liệu và kiểm **cả trạng thái tồn tại lẫn trạng thái không được phép tồn tại** sau thành công, lỗi, retry, process death và migration. Mã ví dụ dùng kiểu/phiên bản API đại diện: cần điều chỉnh dependency, version, Xcode/Android SDK và schema thực trước khi biên dịch.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **unit, repository integration, database migration, process-restart, API integration và end-to-end** tests; không kết luận quá mức từ một fake DAO.
2. Xác định **data invariants** cho ghi chú, attachments, account ownership, outbox và version.
3. Tạo deterministic database fixtures và kiểm schema constraints, foreign keys, uniqueness, indexes, defaults và row mapping.
4. Viết integration test cho **SQLite và Jetpack Room**, không lạm dụng mock database.
5. Kiểm **Room @Transaction và withTransaction**, commit/rollback, lỗi trong bước giữa và retries.
6. Phân biệt **in-memory database** với **file-backed database**, và chọn đúng loại cho persistence, WAL và process-death tests.
7. Kiểm migration Room theo từng cạnh **v1→v2, v2→v3**, nhiều bước **v1→v3** và data preservation.
8. Dùng exported schemas, migration test helper và kiểm actual schema, không chỉ xác minh version number đã tăng.
9. Kiểm iOS **SwiftData ModelContainer/ModelContext** và **Core Data NSPersistentContainer/NSManagedObjectContext** với persistent stores phù hợp.
10. Phát hiện khi một lệnh **save()** thành công ở context chưa đồng nghĩa durable commit trên disk hoặc backend sync.
11. Thiết kế transaction **local record + outbox event** nhất quán để app offline không mất việc cần đồng bộ.
12. Kiểm **WAL, concurrent writers, snapshot reads, optimistic revision, uniqueness, deadlocks/busy errors** theo database engine.
13. Thực hiện fault injection an toàn: exception giữa transaction, full disk, kill/reopen, corrupt fixture và migration failure.
14. Xây downgrade/rollback strategy không làm mất dữ liệu người dùng khi nâng ứng dụng.
15. Rà encryption/backup/account isolation khi schema chứa dữ liệu riêng tư.
16. Lập test matrix cho Android/iOS, version/schema edge, network state, dữ liệu cũ và OS lifecycle.
17. Tính đúng kết quả ba bài thực hành độc lập, đặc biệt **số row phải commit/rollback**, **đường migration** và **số mutation đồng bộ duy nhất**.
18. Đặt **release gates** cho migration phá dữ liệu, cross-account leak và offline write bị thất lạc.

## 2. Integration test là gì, và không phải là gì?

| Loại test | Thành phần thật | Điều chứng minh được | Điều không chứng minh tự động |
|---|---|---|---|
| **Unit test** | Hàm/domain logic, DAOs giả | Quy tắc validate/tính toán | SQLite constraint/migration thực |
| **Repository integration** | Repository + Room/SwiftData/Core Data store | ORM mapping, SQL, transaction qua tầng dữ liệu | App restart trên thiết bị thật nếu in-memory |
| **Database file test** | SQLite file-backed store thực | Commit bền sau close/reopen, indexes/schema | Server đã nhận upload |
| **Migration test** | Database fixture phiên bản cũ + migration thực | Nâng schema, bảo toàn row theo contract | Người dùng đã update thành công mọi thiết bị |
| **Concurrency test** | Nhiều contexts/connections/coroutines | Race và isolation theo engine | Mọi lịch interleaving có thể xảy ra |
| **Process-restart test** | Cài app với persistent file, kill/relaunch | Hồi phục sau lifecycle/process death | Crash giữa đúng byte đang fsync nếu chưa fault-inject |
| **API integration** | DB + backend/test server | Idempotency, auth, server ACK | UI TalkBack/VoiceOver dùng được |
| **End-to-end** | Client, OS, network, backend | Toàn bộ đường đi được chọn | Không có bug ở mọi OS/version khác |

**Ví dụ phân biệt:** FakeNoteDao.insert(N-102) trả OK trong unit test chứng minh được business layer gọi đúng fake. Nó **không chứng minh** notes.note_id đang có unique constraint trong SQLite thật. Một Room in-memory test có thể xác minh constraint và rollback thực, nhưng **không thể chứng minh file còn tồn tại sau process death**, vì chính dữ liệu in-memory sẽ biến mất khi process kết thúc.

### 2.1. Đơn vị quan sát phải được nêu trước

Một integration test có thể đòi:
- trả về lỗi đúng loại;
- sau lỗi, **không có partial rows**;
- sau thành công, **cả note và outbox đều tồn tại**;
- reopen file vẫn thấy cùng revision/attachment metadata;
- migration giữ note ID và data typed values;
- account B không được truy cập dữ liệu A;
- retry cùng operation ID không thêm record trùng.

Không chỉ assert SaveNote không throw, vì dữ liệu có thể thiếu, bị sửa sai hoặc vẫn thuộc phiên cũ.

### 2.2. Database thật không nhất thiết cần backend thật

Để test rollback repository, có thể dùng **SQLite file in temp directory** và fake network scheduler. Để test server ACK/idempotency, cần thêm backend staging hoặc contract test server. Chọn scope theo claim; đừng gắn nhãn “end-to-end PASS” cho một in-memory DAO test.

### 2.3. Test harness khác môi trường production

Một database test sử dụng **test process/profile, temporary path, fake authentication tokens và data fixtures**; không bao giờ xóa database người dùng thật để tạo trạng thái sạch. Nếu test chạy trong app sandbox/emulator, phải kiểm đang dùng **test build/application ID/container** riêng trước khi tạo/xóa tệp.

## 3. Mô hình dữ liệu FieldNotes và các bất biến

Giả sử app lưu metadata dưới SQLite/Room/Core Data/SwiftData với các thực thể khái niệm:

| Entity | Khóa | Trường quan trọng | Invariant |
|---|---|---|---|
| **accounts** | account_id | tenant_id, display_name | Phân biệt A/ORG-1 và B/ORG-2 |
| **notes** | note_id + account_id theo policy | title, revision, updated_at_utc, sync_state | Không trùng cùng owner; revision tăng có điều kiện |
| **attachments** | attachment_id | note_id, account_id, local_file_key, checksum, bytes | Không mồ côi; file thuộc cùng owner với note |
| **outbox** | operation_id | account_id, note_id, operation_type, payload_ref, state | Retry cùng operation ID không tạo mutation mới |
| **schema_meta** | engine-managed version hoặc metadata | schema version | Migration paths có thể kiểm |
| **sync_checkpoints** | owner/scope | server_cursor, last_ack_at | Cursor chỉ tiến sau dữ liệu được commit phù hợp |

### 3.1. Quy tắc ghi chú và outbox

Khi USER-A lưu N-102 offline, nghiệp vụ cần **trong cùng một transaction local**:
1. Insert/update notes với revision mới.
2. Insert outbox có operation_id duy nhất.
3. Commit cả hai hoặc rollback cả hai.

**Bất biến T1:** note revision saved và outbox event for that revision phải cùng hiện diện hoặc cùng vắng mặt. Nếu app ghi note thành công nhưng chết trước khi ghi outbox, ghi chú có thể **không bao giờ lên server**. Nếu app ghi outbox mà note chưa tồn tại, worker có thể gửi payload sai.

### 3.2. Quy tắc attachment

**Bất biến T2:** attachment row không được trỏ note_id không tồn tại trong cùng account; local_file_key được tạo an toàn bởi app, không phải raw external provider path. Nếu metadata DB commit trước khi bytes file durable, file/DB có thể lệch; integration test cần verify **chuỗi staging→file ready→DB commit→reconciliation**, không tuyên bố SQLite transaction tự bao trùm filesystem.

### 3.3. Quy tắc phiên bản

**Bất biến M1:** sau nâng database v1→v3, mọi note vẫn giữ note_id, account owner, title, numeric data và UTC instant theo contract; field mới có default/backfill xác định. Nếu một row không đáp ứng constraint mới, migration phải có **quy tắc xử lý được duyệt** hoặc fail an toàn, không silently drop.

### 3.4. Quy tắc account

**Bất biến S1:** USER-B không được đọc/ghi N-102 của USER-A ở UI/cache/repository/backend, dù biết note_id hoặc operation ID. DB constraints bảo vệ consistency nhưng **không thay tenant authorization ở server**; integration tests nên kiểm cả repository scoping và API auth ở tầng riêng.

### 3.5. Trạng thái phải phân biệt

~~~text
New draft
  -> SavedLocally (DB transaction committed)
  -> OutboxPending
  -> UploadAttempting
  -> ServerAcknowledged
  -> Synced

Failure examples:
  DB transaction rolled back -> NOT SavedLocally
  File staged but DB failed  -> reconcile staging, NOT SavedLocally
  API timeout after server commit -> retry same operationId
  Server denied after account switch -> needs owner reauth/review
~~~

Một test không được assert Synced khi chỉ thấy outbox worker đã được enqueue. Server ACK là tầng khác với local commit.

## 4. Thiết kế test từ invariants thay vì từ từng phương thức

### 4.1. Chọn scenario theo contract

| Requirement | Happy path | Failure path | Boundary path |
|---|---|---|---|
| Note + outbox atomic | Cả hai commit | Exception trước outbox → cả hai vắng | Retry operation ID |
| Attachment ownership | A đính vào note A | Đính file A vào note B → reject | Note bị xóa cùng lúc |
| Foreign key | FK tới note tồn tại | FK thiếu → constraint error | Cascade/restrict có chủ đích |
| Revision | v1→v2 hợp lệ | Stale writer v1 → conflict | Hai writers cùng revision |
| Migration | v1→v2→v3 | Dirty data vi phạm NOT NULL | Skip version/multi-hop |
| File durability | Close/reopen row còn | Full disk trước commit | Kill giữa staging |
| Account privacy | A xem N-102 | B đọc cache N-102 → denied | Logout/login khi worker pending |
| Outbox sync | Server ACK marks synced | Timeout/retry đúng ID | Duplicate response/delivery |

### 4.2. Arrange – Act – Assert phải kiểm database state

~~~text
Arrange:
  Temp DB v2, USER-A, N-102 revision 3.
  Outbox UP-102-4 chưa tồn tại.

Act:
  Repository.saveRevisionAndEnqueue(
      note=N-102 revision 4, operation=UP-102-4
  )

Assert:
  Database note revision = 4.
  Exactly one outbox row UP-102-4.
  Owner scope = USER-A / ORG-1.
  State = SavedLocally/OutboxPending, NOT Synced.

Failure variation:
  Throw after note update, before outbox insert.
  Assert note revision remains 3, outbox count 0.
~~~

### 4.3. Không giả lập chính phần cần test

Nếu muốn kiểm UNIQUE constraint, phải dùng database có **thật constraint và SQL engine**. Mock dao.insert luôn trả ID sẽ che bug. Nếu muốn test Core Data migration, phải có **store file ở model version cũ**, không chỉ tạo NSManagedObject mới rồi đổi một biến version.

### 4.4. Test fixture phải có bằng chứng nguồn gốc

Phiên bản v1 fixture tốt nên được **tạo bằng schema/model v1 được chốt từ release** hoặc file snapshot đã kiểm và lưu trong test assets. Không tự viết một SQL file “trông giống v1” mà chưa đối chiếu exported schema/model; migration có thể PASS trên fixture giả nhưng FAIL trên DB người dùng thật.

### 4.5. Test cả trường hợp dữ liệu không tồn tại

Một assertion kiểu “sau Save có 1 note” không đủ nếu có:
- 2 outbox events giống nhau;
- attachment mồ côi;
- note B bị ghi nhầm;
- revision không đúng;
- file local thiếu nhưng metadata báo Ready;
- trạng thái Synced giả khi chưa có ACK.

Cần assert **count và tập bản ghi đúng owner**, record không mong đợi = 0, không chỉ một dòng trả về đúng.

## 5. Tầng lưu trữ, DB engine và loại test harness

### 5.1. Android

- **SQLite/Room in-memory:** nhanh, kiểm SQL mapping, constraints và transaction logic; đóng DB là mất dữ liệu.
- **Room file-backed trong application test context:** kiểm open/close/reopen, path, schema, migrations, indexes, WAL behavior tùy setup.
- **Instrumentation test trên thiết bị/emulator:** dùng Android framework/SQLite implementation và lifecycle thực hơn JVM fake.
- **JVM tests:** phù hợp domain logic, fake DAO hoặc môi trường database được cấu hình; không suy chúng giống Room trên Android nếu chưa chạy actual Room engine.
- **MigrationTestHelper:** hỗ trợ tạo database tại schema version cũ và validate khi nâng version, theo AndroidX Room/testing API tương ứng.

### 5.2. iOS/iPadOS

- **SwiftData in-memory ModelContainer:** nhanh để kiểm model context/fetch/predicate/relationships ở API level hỗ trợ; không chứng minh persistent file migration.
- **SwiftData file-backed ModelContainer:** kiểm reopen, schema evolution/migration plan và các bất biến persistence.
- **Core Data NSPersistentContainer + in-memory store:** unit-like integration cho contexts và relationships; không chứng minh on-disk migration.
- **Core Data SQLite persistent store tại temporary URL:** kiểm existing stores, mapping/migration, concurrency, reopen và recovery.
- **SQLite qua thư viện native:** kiểm SQL và transaction thật, nhưng library migration API khác Room/SwiftData; cần adapter tests tương ứng.

### 5.3. Không đồng nhất API ORM với SQLite schema

Room có **exported schema JSON, Room migrations, DAO code generation**. SwiftData dùng **@Model, ModelContainer, VersionedSchema/SchemaMigrationPlan** theo SDK. Core Data dùng **managed object models, persistent store coordinator và mapping models**. Các lớp đều có thể dựa SQLite storage, nhưng **cách định nghĩa schema, validate migration và manage contexts khác nhau**. Không lấy Room MigrationTestHelper rồi giả iOS cũng có một công cụ API giống hệt.

### 5.4. “Production-like” là lựa chọn có giải thích

Test DB đúng production hơn khi dùng cùng:
- schema, indexes, constraints, foreign key rules;
- journal mode/transaction semantics quan trọng;
- encryption/file protection nếu product sử dụng;
- serialization/coders/mapping layers;
- account scoping/cursor logic;
- transaction API và error handling.

Nhưng đừng ép mọi unit test dùng file-backed DB chậm; phân bố scope theo mục đích và chạy migration/restart tests trong release matrix.

### 5.5. Cơ chế lifecycle cần owner rõ

Một database có thể được mở bởi activity/view/screen, worker hoặc process-level repository. Test nên kiểm:
- connection/database được đóng khi hết test;
- mọi transaction đã hoàn tất/cancel trước cleanup;
- repository không giữ reference của **account A** sang **session B**;
- một in-memory database không vô tình được tạo mới cho từng screen và mất note;
- một file-backed database không bị giữ handle trong lần migration sau.

Nếu unit test giả clock hoặc repository implementation không khớp runtime, kết luận phải giới hạn theo tầng test.

## 6. SQLite thật: constraints, transactions và PRAGMA

Room, Core Data và nhiều adapters dùng SQLite hoặc lưu trữ dựa vào database engine. Những tính chất cơ bản cần phân biệt:

- **PRIMARY KEY / UNIQUE:** ngăn định danh hoặc operation IDs trùng theo thiết kế.
- **NOT NULL / CHECK:** chống ghi dữ liệu vi phạm cấu trúc, nhưng không tự thay domain validation.
- **FOREIGN KEY:** nếu được khai báo **và enforcement đang bật trên connection**, ngăn orphan/cascade theo định nghĩa.
- **Transaction:** tập SQL operations commit cùng nhau hoặc rollback cùng nhau trong phạm vi cùng database connection và engine.
- **Index:** tăng hiệu quả một tập query; ảnh hưởng tốc độ ghi/size.
- **Journal/WAL:** cơ chế atomicity/concurrent readers/writers và recovery, không phải server backup.
- **Schema version:** chỉ dẫn cho migration runner; version tăng không có nghĩa dữ liệu được chuyển đúng.

### 6.1. Schema SQL minh họa

~~~sql
PRAGMA foreign_keys = ON;

CREATE TABLE accounts (
    account_id TEXT PRIMARY KEY,
    tenant_id  TEXT NOT NULL
);

CREATE TABLE notes (
    account_id TEXT NOT NULL,
    note_id TEXT NOT NULL,
    title TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision >= 1),
    updated_at_utc_ms INTEGER NOT NULL,
    PRIMARY KEY (account_id, note_id),
    FOREIGN KEY (account_id)
        REFERENCES accounts(account_id)
        ON DELETE RESTRICT
);

CREATE TABLE outbox (
    operation_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    note_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    operation_type TEXT NOT NULL,
    state TEXT NOT NULL,
    FOREIGN KEY (account_id, note_id)
        REFERENCES notes(account_id, note_id)
        ON DELETE RESTRICT
);

CREATE INDEX idx_outbox_owner_state
    ON outbox(account_id, state);
~~~

Đây là **schema tối giản phục vụ test**, không phải bản production của FieldNotes. Một số ORM có mapping/index/foreign-key clauses riêng. **PRAGMA foreign_keys** là cài đặt theo **connection** ở SQLite; migration fixture/test harness cần đảm bảo trạng thái đúng, không nghĩ câu lệnh tạo FK tự động bật enforcement cho mọi connection. Ứng dụng nên để ORM/framework quản lý theo contract của nó, không tùy tiện đổi PRAGMA giữa transaction.

### 6.2. Kiểm constraint thật

~~~sql
INSERT INTO accounts(account_id, tenant_id)
VALUES ('USER-A', 'ORG-1');

INSERT INTO notes(
    account_id, note_id, title, revision, updated_at_utc_ms
) VALUES (
    'USER-A', 'N-102', 'Kiểm tra máy', 1, 1790000000000
);

-- Lần thứ hai cùng composite PK phải fail:
INSERT INTO notes(
    account_id, note_id, title, revision, updated_at_utc_ms
) VALUES (
    'USER-A', 'N-102', 'Bản trùng', 1, 1790000000001
);

-- Khi foreign_keys=ON, orphan outbox phải fail:
INSERT INTO outbox(
    operation_id, account_id, note_id, revision,
    operation_type, state
) VALUES (
    'UP-ORPHAN', 'USER-A', 'N-NOT-EXIST', 1,
    'UPSERT', 'PENDING'
);
~~~

**Không chạy hai lệnh cố ý thất bại trong một setup fixture chung** nếu test harness sẽ dừng ngay ở lỗi đầu tiên. Mỗi negative assertion cần bắt expected exception riêng, rồi **query lại database state** xem có partial rows. Đảm bảo test db được reset giữa cases để không phụ thuộc thứ tự chạy.

### 6.3. Kết quả cần đo sau lỗi constraint

Với duplicate note insert: vẫn có đúng **một** row USER-A/N-102, title/revision vẫn là dữ liệu ban đầu theo conflict algorithm của statement. Với orphan outbox insert: **không có UP-ORPHAN**. Nếu dùng INSERT OR REPLACE/UPSERT, phải định nghĩa semantics và test riêng vì nó có thể thay đổi/xóa row theo conflict strategy, không mặc định giống INSERT thông thường.

### 6.4. Foreign key chưa đủ để bảo vệ tenant

Composite FK (account_id, note_id) giúp hạn chế outbox trỏ sang note của owner khác; nhưng SQL caller có thể dùng account ID B giả, hoặc cả note và outbox B là dữ liệu không được phép truy cập từ server. **Backend object authorization** vẫn cần được test. SQLite constraint là lớp consistency, không phải identity provider.

### 6.5. Kiểm index ngoài việc query trả đúng

Query không có index vẫn có thể trả dữ liệu đúng nhưng quá chậm với 100.000 outbox rows. Tạo fixtures cỡ hợp lý, dùng **EXPLAIN QUERY PLAN** hoặc tracing do engine cho phép, kiểm index được dùng khi cần, và đo latency với ngân sách performance. Không hardcode exact query planner output cho mọi SQLite/OS version; so objective “không full scan dữ liệu lớn trong đường P0” theo policy và chú giải plan thực tế.

## 7. Android Jetpack Room: schema và DAO như contract có thể test

**Room** cung cấp annotation mapping, DAO, transaction API, schema validation và migration framework. Một DAO được compiler chấp nhận vẫn có thể chứa **query sai owner, conflict strategy sai, thiếu index hoặc lỗi mapping nullable**. Integration test cần khởi tạo database thật và thực hiện truy vấn qua chính DAO mà app dùng.

### 7.1. Entity minh họa có khóa owner rõ

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import androidx.room.ForeignKey

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val revision: Long,
    val updatedAtUtcMillis: Long
)

@Entity(
    tableName = "outbox",
    foreignKeys = [
        ForeignKey(
            entity = NoteEntity::class,
            parentColumns = ["accountId", "noteId"],
            childColumns = ["accountId", "noteId"],
            onDelete = ForeignKey.RESTRICT
        )
    ],
    indices = [Index(value = ["accountId", "noteId"])]
)
data class OutboxEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val noteId: String,
    val revision: Long,
    val type: String,
    val state: String
)
~~~

Các tên cột do **Room naming/mapping** quyết định; ví dụ SQLite ở mục 6 dùng snake_case là **schema khái niệm độc lập**, không khẳng định hai schema có thể thay nhau trực tiếp. Nếu project đang dùng Room v1 với tên cột snake_case hoặc khai báo @ColumnInfo, cần kiểm **exported schema thật** và migration tương ứng. Kotlin entity này không có đủ app business fields.

### 7.2. DAO cho kiểm optimistic revision

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface NoteDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(note: NoteEntity)

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        "UPDATE notes SET title = :newTitle, " +
        "revision = revision + 1, " +
        "updatedAtUtcMillis = :updatedAt " +
        "WHERE accountId = :accountId " +
        "AND noteId = :noteId " +
        "AND revision = :expectedRevision"
    )
    suspend fun updateIfRevision(
        accountId: String,
        noteId: String,
        expectedRevision: Long,
        newTitle: String,
        updatedAt: Long
    ): Int
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(event: OutboxEntity)

    @Query(
        "SELECT * FROM outbox WHERE operationId = :operationId"
    )
    suspend fun find(operationId: String): OutboxEntity?

    @Query("SELECT COUNT(*) FROM outbox")
    suspend fun total(): Int
}
~~~

Trong test, **affectedRows = 1** là bằng chứng update đúng revision; **affectedRows = 0** có thể là stale revision, note không tồn tại hoặc owner không khớp. Cần phân loại domain error theo contract, không mặc nhiên tạo note mới khi 0 row. Nếu dùng OnConflictStrategy.REPLACE thay ABORT, đã thay đổi nghiệp vụ: có thể tạo trigger/cascade behavior không mong muốn; test phải nêu rõ.

### 7.3. RoomDatabase cấu hình schema export

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, OutboxEntity::class],
    version = 3,
    exportSchema = true
)
abstract class FieldDb : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): OutboxDao
}
~~~

Đây là **v3 minh họa**; schema v1/v2 của bài migration sẽ được mô tả riêng. Cần cấu hình **schema export directory** trong KSP/KAPT/Room Gradle plugin tùy project, kiểm JSON versioned schemas vào source control khi đó là chính sách build. Không tin annotation version=3 tự chuyển file v1 lên v3.

### 7.4. Vì sao cần test SQL thật?

- Query thiếu accountId vẫn compile và trả note cùng ID của user khác.
- Thay ABORT bằng REPLACE có thể làm mất row/relationship.
- Thiếu @Index khiến offline outbox query chậm trên dữ liệu lớn.
- Entity nullable sai với NOT NULL thực có thể crash khi đọc row cũ.
- TypeConverters có thể chuyển epoch seconds↔milliseconds sai 1.000 lần.
- Relation query thiếu @Transaction hoặc order mapping không nhất quán khi đọc nhiều bảng.

Một mock DAO trả dữ liệu đã viết sẵn không phát hiện được phần lớn trường hợp này.

## 8. Android: transaction nguyên tử giữa note revision và outbox

### 8.1. Repository dùng db.withTransaction

~~~kotlin
import androidx.room.withTransaction

class RevisionConflict : RuntimeException()

class FieldRepository(
    private val db: FieldDb
) {
    suspend fun saveRevisionAndEnqueue(
        accountId: String,
        noteId: String,
        expectedRevision: Long,
        newTitle: String,
        updatedAtUtcMillis: Long,
        operationId: String
    ) {
        db.withTransaction {
            val changed = db.noteDao().updateIfRevision(
                accountId = accountId,
                noteId = noteId,
                expectedRevision = expectedRevision,
                newTitle = newTitle,
                updatedAt = updatedAtUtcMillis
            )

            if (changed != 1) {
                throw RevisionConflict()
            }

            db.outboxDao().insert(
                OutboxEntity(
                    operationId = operationId,
                    accountId = accountId,
                    noteId = noteId,
                    revision = expectedRevision + 1,
                    type = "UPSERT",
                    state = "PENDING"
                )
            )
        }
    }
}
~~~

**Bất biến:** update note và insert outbox thực hiện trong **cùng Room database transaction**. Nếu constraint trên operationId gây lỗi hoặc code throw trước commit, cả hai phải rollback. Repository chỉ sử dụng cùng db instance; không mở một SQLite connection khác cho outbox mà không tham gia cùng transaction.

### 8.2. Negative test khi outbox insert thất bại

Arrange: note USER-A/N-102 revision=3; outbox đã có operationId **UP-COLLIDE** nhưng thuộc một event cũ hợp lệ. Act: gọi saveRevisionAndEnqueue với expectedRevision=3 và **UP-COLLIDE**. DAO note đã update revision 4 trong transaction, rồi outbox insert vi phạm PRIMARY KEY. Expected:
- repository throw lỗi constraint/domain wrapper phù hợp;
- note revision **vẫn là 3** sau rollback;
- existing UP-COLLIDE **không đổi**;
- không có event revision 4 mới;
- không hiển thị SavedLocally cho lần Save bị lỗi.

**Test không cần giả SQLException**: tạo một real primary-key collision để SQLite/Room tự phát lỗi, rồi đọc lại cả hai bảng.

### 8.3. Room @Transaction khác transaction giữa nhiều database

Room hỗ trợ **@Transaction** cho DAO methods (tùy method signature) và **withTransaction** cho code repository cần nhiều DAO. Nó đảm bảo atomicity trong **một RoomDatabase/connection transaction**, không tự gộp file system, OS preferences, hai SQLite files hoặc server API vào một atomic unit.

### 8.4. Concurrency: hai update cùng expectedRevision

~~~text
DB: N-102 revision=3.

Writer W1: expectedRevision=3, title="Phiên bản A".
Writer W2: expectedRevision=3, title="Phiên bản B".

Expected:
  Exactly one writer affects 1 row and commits revision=4.
  Other writer affects 0 rows -> RevisionConflict.
  Exactly one matching outbox event for revision=4.
  Final title matches the winning writer.
~~~

Room/SQLite serialize writes ở engine level, nhưng **check + update trong code không nguyên tử nếu nằm ngoài transaction**. Dùng SQL conditional update theo revision (như trên) và withTransaction để chặn lost updates; test repeated runs/interleavings, không dựa vào delay ngẫu nhiên để giả lỗi đã được chứng minh hết.

### 8.5. UI không được hiểu return của hàm như server sync

Khi withTransaction hoàn thành, đây là **local commit**. WorkManager có thể được enqueue sau transaction, hoặc một worker định kỳ đọc outbox; không gắn **Synced** từ kết quả local. Nếu enqueue worker fail tạm nhưng outbox đã commit, recovery scanner/worker phải có cách quét lại PENDING; test cả trường hợp này.

## 9. Android Room in-memory integration test: nhanh nhưng có giới hạn

### 9.1. Chuẩn bị fixture bằng AndroidX Test

~~~kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class FieldRepositoryRoomTest {
    private lateinit var db: FieldDb

    @Before
    fun setUp() {
        val context = ApplicationProvider
            .getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context,
            FieldDb::class.java
        ).build()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun successfulSaveAlsoCreatesOutbox() = runBlocking {
        db.noteDao().insert(
            NoteEntity(
                accountId = "USER-A",
                noteId = "N-102",
                title = "Ban đầu",
                revision = 3,
                updatedAtUtcMillis = 100L
            )
        )
        FieldRepository(db).saveRevisionAndEnqueue(
            accountId = "USER-A",
            noteId = "N-102",
            expectedRevision = 3,
            newTitle = "Đã kiểm tra",
            updatedAtUtcMillis = 200L,
            operationId = "UP-102-4"
        )
        val note = db.noteDao().find("USER-A", "N-102")
        val outbox = db.outboxDao().find("UP-102-4")

        assertNotNull(note)
        assertEquals(4L, note!!.revision)
        assertEquals("Đã kiểm tra", note.title)
        assertNotNull(outbox)
        assertEquals("USER-A", outbox!!.accountId)
        assertEquals(4L, outbox.revision)
    }
}
~~~

Đây là **instrumented test skeleton**: cần test dependencies, Room generated code/KSP, Main dispatcher/test isolation phù hợp và test sourceSet đúng. Hàm **runBlocking** có thể dùng trong test đồng bộ được điều khiển, **không phải mẫu gọi blocking trên main thread của ứng dụng**. Nên thêm assert outbox total = 1 và negative test dùng expect-throws phù hợp framework.

### 9.2. In-memory test chứng minh những gì?

Nếu Room DAO dùng SQLite engine thật, test chứng minh insert/update/query mappings, constraints và transaction logic trong setup này. Nó **không chứng minh**:
- dữ liệu còn sau process death;
- WAL/file locking và corruption recovery từ tệp thật;
- migrate file cũ lên v3;
- encryption/backups;
- cross-process ContentProvider access;
- background worker được OS chạy sau restart.

### 9.3. Không đặt transaction mock ở giữa

Một test repository dùng FakeDatabaseTransaction { body() } không rollback thực khi throw. Nó có thể kiểm rằng code gọi transaction wrapper, nhưng không phải integration test rollback. Dùng Room/SQLite thật cho mục tiêu atomicity, rồi **query lại state sau exception**.

### 9.4. Teardown và data isolation

Đóng DB trong @After, dùng fixture IDs riêng, không dựa vào thứ tự test methods. Nếu test mutates singleton repository/shared DB, cần reset đủ state và dispatcher. Khi dùng in-memory shared cache/connection, kiểm setup không tạo hai database khác nhau vô tình trong một transaction test.

### 9.5. Negative test phải bắt lỗi thật

~~~text
Arrange:
  N-102 revision 3.
  Existing outbox UP-COLLIDE.

Act:
  Save revision 4 with operationId=UP-COLLIDE.

Assert:
  Operation throws.
  N-102 remains revision 3.
  Existing outbox row unchanged.
  No revision-4 outbox row.
~~~

Đừng chỉ viết assertThrows rồi kết thúc; điều cần chứng minh là **rollback của cả update đã chạy trước lỗi**, không phải riêng việc DAO phát exception.

## 10. Android file-backed tests: mở lại, journaling và tiến trình

### 10.1. File-backed test thật sự khác in-memory

Với Room, tạo **database file trong test-only context** dưới tên riêng cho từng test, thao tác DAO, đóng handle, mở lại cùng tên, rồi đối soát:
- row và content còn đúng;
- revision, account, outbox operation ID không bị reset;
- schema version và indexes phù hợp;
- journal/WAL được framework quản lý;
- file cleanup chỉ diễn ra **sau khi tất cả DB handles đóng**.

Không dùng **fallbackToDestructiveMigration** để “test mở thành công” nếu product phải bảo toàn notes. Không xóa thư mục application production hoặc DB của user trong instrumentation tests.

### 10.2. Android file-backed test: ghi, đóng, mở lại, kiểm tra

~~~kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class FileBackedPersistenceTest {

    @Test
    fun noteSurvivesDatabaseReopen() = runBlocking {
        // Chỉ chạy trong app ID/container dành riêng cho tests.
        val context = ApplicationProvider
            .getApplicationContext<Context>()
        val name = "test-fieldnotes-" +
            UUID.randomUUID().toString() + ".db"

        val first = Room.databaseBuilder(
            context, FieldDb::class.java, name
        ).build()

        try {
            first.noteDao().insert(
                NoteEntity(
                    accountId = "USER-A",
                    noteId = "N-102",
                    title = "Bản lưu bền",
                    revision = 3,
                    updatedAtUtcMillis = 100L
                )
            )
        } finally {
            first.close()
        }

        val reopened = Room.databaseBuilder(
            context, FieldDb::class.java, name
        ).build()

        try {
            val note = reopened.noteDao()
                .find("USER-A", "N-102")

            assertNotNull(note)
            assertEquals(3L, note!!.revision)
            assertEquals("Bản lưu bền", note.title)
        } finally {
            reopened.close()
            context.deleteDatabase(name)
        }
    }
}
~~~

**Đây là integration test skeleton cho dữ liệu trên đĩa**, có thứ tự **seed/commit → close → reopen → query/assert → close/cleanup**. Test thêm outbox và các quan hệ tương ứng khi chứng minh bất biến T1. Dùng **test-only package/container**; nếu mở DB thất bại trước đoạn finally thứ hai, harness hoàn chỉnh còn phải cleanup trong outer finally. Không tự coi một close/reopen test là process-kill/crash-recovery test.

### 10.3. Process death không giống close()

Gọi database.close() bình thường làm framework flush/cleanup theo hợp đồng. **Process death** có thể xảy ra khi operation đang chạy, trước hay sau commit; cần test riêng trên app test build bằng cơ chế test harness/OS instrumentation phù hợp và xác định checkpoint. Không gọi kill process không kiểm soát trong cùng test runner rồi báo PASS khi runner bị kill.

### 10.4. WAL và file cleanup

SQLite có thể dùng Write-Ahead Logging, đi kèm các file WAL/SHM và checkpoint. Test không được:
- copy riêng file .db khi còn connection đang ghi và coi đó là snapshot nhất quán;
- xóa .db-wal hoặc .db-shm để “giải phóng dung lượng” khi DB đang mở;
- phụ thuộc WAL luôn bật trong mọi OS/ORM config;
- coi WAL là bảo đảm dữ liệu sống qua mọi kiểu hỏng phần cứng.

Khi test backup/restore, dùng API/qui trình snapshot an toàn khi engine hỗ trợ; kiểm DB thực tế mở được và dữ liệu nhất quán **sau restore**.

### 10.5. Khi nào cần thiết bị thật?

File locking, encryption hardware, low storage, app background restrictions và reboot có thể hành xử khác emulator. Ít nhất một đường release P0 về **offline save + reopen + migration** nên chạy trên thiết bị đại diện theo policy. Device lab tests phải ghi **model, OS patch, build, journal config, schema-from-version và checkpoint kết thúc**.

## 11. Android Room migration: mô hình v1, v2, v3

Giả định cấu trúc lịch sử độc lập với schema entities ví dụ ở mục 7. Cụ thể:
- **v1:** bảng notes có account_id, note_id, title, revision; không có updated_at_utc_ms.
- **v2:** bổ sung cột updated_at_utc_ms với default **0** để tương thích rows cũ. Số 0 là **sentinel “chưa biết thời điểm”**, không phải thời gian thực của ghi chú.
- **v3:** thêm bảng outbox với primary key operation_id và foreign key tới notes; tạo index account_id + state.

### 11.1. Đồ thị migration

~~~mermaid
flowchart LR
    V1["v1: notes"] -->|"MIGRATION_1_2"| V2["v2: add updatedAt"]
    V2 -->|"MIGRATION_2_3"| V3["v3: add outbox"]
    V1 -.->|"optional direct 1_3"| V3
~~~

Nếu app có v1, v2 đang ở ngoài thị trường và phát hành v3, phải chứng minh **v1→v2→v3** và **v2→v3**. Một test chỉ tạo database v3 mới không chạy migration, kể cả Room open thành công.

### 11.2. Room Migration API minh họa

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE notes ADD COLUMN " +
            "updated_at_utc_ms INTEGER NOT NULL DEFAULT 0"
        )
    }
}

val MIGRATION_2_3 = object : Migration(2, 3) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            CREATE TABLE IF NOT EXISTS outbox (
              operation_id TEXT NOT NULL PRIMARY KEY,
              account_id TEXT NOT NULL,
              note_id TEXT NOT NULL,
              revision INTEGER NOT NULL,
              state TEXT NOT NULL,
              FOREIGN KEY(account_id, note_id)
                REFERENCES notes(account_id, note_id)
                ON DELETE RESTRICT
            )
            """.trimIndent()
        )
        db.execSQL(
            "CREATE INDEX IF NOT EXISTS idx_outbox_owner_state " +
            "ON outbox(account_id, state)"
        )
    }
}
~~~

**Đây là Room/SupportSQLiteDatabase API family**, phù hợp với nhiều ví dụ Room 2.x; các phiên bản Room mới có migration API nhận **SQLiteConnection** thay vì SupportSQLiteDatabase, nên code cần chỉnh theo dependency và compiler. Các SQL statements chỉ hợp lệ nếu **schema thực v1/v2 có đúng tên cột, composite PK, FK và target exported schema**. Nếu v3 entity còn thêm các cột như operation_type, migration này **phải được mở rộng** mới pass schema validation. Đây là minh họa hành trình, không là migration hoàn chỉnh trùng schema Room ví dụ ở mục 7.

### 11.3. Default 0 phải có ý nghĩa nghiệp vụ

Khi v1 chưa lưu timestamp, migration không thể tự đoán thời điểm người dùng đã ghi note. Default 0 là sentinel:
- khi hiển thị, dùng “Không rõ thời điểm” hoặc fallback đã duyệt;
- khi sync, không giả thời điểm 1970 là thời điểm cập nhật;
- khi test, so rằng các notes cũ đều có updated_at=0 sau migration;
- note tạo mới sau v2 phải có timestamp hợp lệ từ application logic.

Không dùng một script UPDATE tất cả rows với now() rồi báo “đã bảo toàn thời gian”, vì timestamp sẽ bị bịa.

### 11.4. Schema mismatch phải là test failure

Room có thể validate entity schema khi open sau migration. Nếu migration tạo index khác tên, type hoặc nullability không khớp target, open nên fail và test ghi **FAIL**. Không tắt schema validation hoặc dùng destructive fallback để che bug. Nếu target v3 là Room entity như mục 7, cần exported JSON và SQL mapping khớp thật.

### 11.5. Một bản nâng cấp có thể cần backfill dữ liệu thực

Thêm ownerId NOT NULL khi v1 không có owner không thể dùng arbitrary owner “USER-A” cho toàn bộ notes. Cần **source mapping được chứng minh, migration policy, quarantine/repair** và tests cho rows thiếu owner. Nếu không thể xác định tenant, chặn migration/đưa ra recovery path thay vì gán đại gây lộ dữ liệu.

## 12. Android MigrationTestHelper và golden schema tests

### 12.1. Hai nguồn dữ liệu phải được giữ riêng

- **Historical schema fixture:** đại diện file/schema do release cũ tạo, có row values cũ đáng tin.
- **Target exported schema:** được Room compiler tạo cho version hiện tại, là hợp đồng shape của database sau migration.

Một migration test tốt phải mở file v1/v2, chạy đúng migration path, **kiểm target schema và actual content**. Nó không thay production migration registration: app builder ở release cũng phải addMigrations tương ứng.

### 12.2. Pseudocode test flow với MigrationTestHelper

~~~text
@Test migration_1_to_3_preserves_notes():
  legacyDb = migrationHelper.createDatabase(TEST_DB, version=1)
  insert USER-A/N-102 title="Kiểm tra máy" revision=3
  insert USER-A/N-103 title="Ảnh nhiệt" revision=1
  close legacyDb

  upgraded = migrationHelper.runMigrationsAndValidate(
      TEST_DB,
      targetVersion=3,
      validateDroppedTables=true,
      MIGRATION_1_2,
      MIGRATION_2_3
  )

  assert PRAGMA user_version == 3
  assert notes count == 2
  assert N-102 title/revision unchanged
  assert updated_at_utc_ms == 0 for old notes
  assert outbox table exists and count == 0
  assert expected foreign key/index present
  assert PRAGMA foreign_key_check returns no violations
  close upgraded
~~~

**Pseudocode cố ý không chốt constructor/API signatures** của MigrationTestHelper vì AndroidX Room testing và driver API khác theo version. Test thật cần dùng constructor/method phù hợp dependency và schema assets trong androidTest. Quan trọng là **đúng fixture, đường migration, query dữ liệu và validation**, không chỉ việc helper trả object.

### 12.3. Unit tests cho từng cạnh migration

| Test ID | Input | Path | Expected |
|---|---|---|---|
| M-12-01 | File schema v1 | v1→v2 | updated_at=0, note nguyên vẹn |
| M-12-02 | File schema v2 | v2→v3 | notes nguyên vẹn, outbox rỗng |
| M-12-03 | File schema v1 | v1→v2→v3 | Tất cả bất biến cùng đúng |
| M-12-04 | File schema v3 | Open v3 | Không migration, dữ liệu không đổi |
| M-12-05 | v1 có Unicode/NULL legacy | v1→v3 | Policy backfill/failure rõ |
| M-12-06 | v2 có nhiều account | v2→v3 | Owner không bị gán chéo |
| M-12-07 | v1 có 20.000 rows | v1→v3 | Không OOM, duration trong budget |
| M-12-08 | v1 thiếu index/triggers dự kiến | v1→v3 | Schema validation đúng target |
| M-12-09 | v1 có row corrupt/constraint mismatch | v1→v3 | Fail safe/recovery, không silent loss |
| M-12-10 | v1 schema không khớp release thật | Test fixture verification | Test bị fail, không đưa vào production |

### 12.4. Export schemas và CI diff

**exportSchema = true** phải đi cùng build configuration lưu schema JSON và review diff. Khi entity đổi, CI có thể cảnh báo migration path thiếu; nhưng **schema diff không chứng minh data backfill đúng**, phải có integration tests với fixture cũ. Một thay đổi như rename column có thể được framework hỗ trợ bằng auto migration với spec; cần test dữ liệu sau rename chứ không tin compile thành công là đủ.

### 12.5. Auto migration không có nghĩa an toàn cho dữ liệu tùy ý

Room có hỗ trợ **auto migrations** cho một số schema changes theo version, có thể cần RenameColumn/DeleteColumn specs. Nếu thay đổi **semantic meaning** của field (ví dụ integer seconds thành milliseconds), DDL auto change không giải quyết data transformation. Với business data, viết manual migration/backfill và tests để bảo đảm typed values không sai 1.000 lần.

### 12.6. Registration là một phần integration contract

~~~kotlin
val db = Room.databaseBuilder(
    testContext,
    FieldDb::class.java,
    "fieldnotes-migration-test.db"
)
.addMigrations(MIGRATION_1_2, MIGRATION_2_3)
.build()
~~~

Code trên chỉ minh họa registration, **chưa phải test** và chưa đảm bảo các migration khớp target Room schema của project. Tránh enable **fallbackToDestructiveMigration** như cách “sửa migration fail”; với FieldNotes điều đó có thể xóa toàn bộ notes offline chưa sync.

## 13. Chứng minh migration bảo toàn dữ liệu chứ không chỉ chạy xong

### 13.1. Schema shape không là toàn bộ sự thật

Một migration có thể tạo đúng table, index, constraint nhưng:
- mất note N-103 vì join sai;
- chuyển owner A sang B;
- biến timestamp milliseconds thành seconds;
- làm tròn Decimal/BigDecimal thành binary floating-point;
- biến null “unknown” thành empty string “đã nhập”;
- mất diacritics/emoji;
- xóa outbox operations đang Pending;
- reset revision về 1;
- đổi sync state Pending thành Synced.

Test cần assert **row count, stable IDs, owner scope, typed values, relationships, state và checksum** theo fixture.

### 13.2. Checksum không thay semantic assertions

Checksum của raw database file thường thay sau migration là điều bình thường; file pages, WAL hoặc schema thay đổi. Có thể tính **checksum canonical business records** (stable ordering + stable serialized fields), nhưng vẫn cần assert fields quan trọng riêng. **Không hash raw SQLite file rồi coi khác hash nghĩa là mất dữ liệu**.

### 13.3. Migration test cho Unicode/large text

Legacy fixtures cần:
- title tiếng Việt **“Báo cáo đo nhiệt độ”**;
- note có emoji/mixed script/RTL;
- string dài, blank string, null nếu schema cũ cho phép;
- integer near 32-bit boundary và epoch milliseconds;
- attachments nhiều bản, FK cascade/restrict;
- stale/pending outbox entries;
- accounts A và B có cùng note local ID nếu schema dùng composite owner key.

Nếu fixture toàn ASCII title “test” và chỉ một note, migration dễ PASS trong lab nhưng fail với dữ liệu sản xuất.

### 13.4. Trình tự migration và transaction boundary

Trong SQLite, nhiều DDL operations có thể chạy trong transaction; Room runner thường quản lý migration transaction theo framework. Test phải quan sát **database state sau lỗi**, không giả toàn bộ file copy/backup hoặc external files cũng rollback theo DB. Đặc biệt:
- Nếu migration chạm **file attachment bên ngoài DB**, cần hai-phase/backfill/reconcile.
- Nếu migration cần gọi network, **không đưa network request không idempotent vào transaction SQLite**.
- Nếu migration chạy lâu và app bị kill, trên reopen phải có **consistent old/new state hoặc migration retry/recovery** theo framework/policy.
- Nếu migration không thể thành công, **giữ file cũ để người dùng không mất dữ liệu**, hoặc có approved rollback path.

### 13.5. Multi-hop và skipped versions

App Store/Play không bảo đảm người dùng cài mọi phiên bản trung gian. Người dùng có thể đi **v1→v4**, bỏ v2 và v3. Test supported migration graph từ **tất cả schema releases còn có người dùng** tới target, không chỉ v(N−1)→vN. Nếu product chính thức không hỗ trợ một version quá cũ, cần thông báo/backup/import strategy, không xóa local dữ liệu âm thầm.

### 13.6. Migrations có thể có preconditions

Nếu v2 có dữ liệu mâu thuẫn với constraint v3, phải có policy: normalize, dedupe với conflict resolution, quarantine, hoặc fail với recovery. Không tự dùng “DELETE duplicates” mà thiếu business proof. Nên test:
- exactly one duplicate key;
- duplicate cùng owner khác revision;
- dữ liệu orphan do schema cũ không enforce FK;
- invalid enum status;
- dữ liệu nhạy cảm thuộc user đã logout.

## 14. Query plan, foreign keys, WAL và concurrency

### 14.1. Foreign keys phải test trong đúng connection

~~~sql
PRAGMA foreign_keys;
PRAGMA foreign_key_list(outbox);
PRAGMA foreign_key_check;
PRAGMA index_list(outbox);
PRAGMA user_version;
PRAGMA integrity_check;
~~~

**PRAGMA foreign_key_check** trả rows khi vi phạm, **integrity_check** thường trả text chỉ ra kết quả; cần parse/cấu trúc assertion phù hợp, không giả mọi PRAGMA trả một Boolean. Với Room hoặc Core Data, framework có thể tự quản lý SQLite connection và schema: chỉ sử dụng direct PRAGMA khi integration test harness có connection đúng và được API cho phép.

### 14.2. WAL snapshot khác read committed giả định

SQLite WAL cho phép **một writer tại một thời điểm** và readers có thể đọc snapshot nhất quán trong nhiều điều kiện. Một reader transaction bắt đầu trước commit có thể tiếp tục thấy **phiên bản cũ** đến khi kết thúc snapshot; không viết test đòi mọi reader đang mở nhìn ngay update mới sau commit. Cần phân biệt transaction mới, connection mới và pending checkpoints.

### 14.3. Concurrency test có barrier, không chỉ sleep

~~~text
Setup:
  N-102 revision 3.
  Two writers W1/W2 share expectedRevision=3.

Barrier:
  Both receive initial revision=3.
  Release both update attempts.

Expected:
  Exactly 1 commit revision=4.
  Exactly 1 conflict.
  Exactly 1 outbox event revision=4.
  No partial rows.
~~~

Để test deterministic, dùng test dispatchers/barriers/semantics phù hợp thay vì sleep 100ms và hy vọng race xảy ra. Trên SQLite có thể gặp SQLITE_BUSY/LOCKED hoặc timeouts do connection config; test quy định **retry/backoff hoặc domain conflict behavior**, không giả mọi engine luôn tự retry.

### 14.4. Lock timeout không được đổi thành success

Một transaction bị SQLite busy và fail có thể **chưa commit**. UI không được báo SavedLocally nếu repository chưa xác minh commit. Nếu retry, cùng operation ID/idempotency constraints phải ngăn duplicate events. Lock contention nên có telemetry an toàn và giới hạn retries, không spin vô hạn trên UI thread.

### 14.5. Performance budgets cần có dữ liệu thử đại diện

Với 1 note, mọi query nhanh; với 50.000 notes và 200.000 outbox rows, thiếu index có thể làm worker scan quá nhiều. Test query plan/index và đo latency theo ngân sách do nhóm định nghĩa, có warm/cold runs. Không dùng thời gian trên CI runner không ổn định để khẳng định mọi máy production đạt 50ms; theo dõi distribution và device class.

### 14.6. Transaction boundaries không vượt sang server

Trong lúc DB transaction đang giữ write lock, không nên thực hiện HTTP upload có độ trễ bất định; điều đó làm tăng lock contention và không tạo distributed atomicity. Đúng hơn: **commit note+outbox local**, worker đọc pending event, gọi API có idempotency key, sau server ACK **transactional update local status**. Test cả timeout **sau server commit nhưng trước client nhận ACK**.

## 15. Android: process death và persistent recovery harness

### 15.1. Những thời điểm cần test

| Checkpoint | Hành vi chết/restart | Expected sau reopen |
|---|---|---|
| Trước bắt đầu transaction | Kill app | Không có note/revision mới |
| Sau update nhưng trước outbox insert | Exception/controlled termination trước commit | Không có partial note update |
| Sau insert outbox, trước commit | Kill process an toàn trong test harness | DB consistent theo engine commit outcome |
| Sau local DB commit, trước enqueue worker | Kill app | Outbox pending vẫn tồn tại, scheduler có thể phục hồi |
| Sau API server commit, trước local ACK | Timeout/kill | Retry same operation ID, server không duplicate |
| Sau ACK local commit | Kill/relaunch | Synced đúng source/owner và revision |
| Trong migration file cũ | Controlled interruption | Không silent data loss, reopen/retry hoặc error/recovery |
| Trong file staging | Kill trước metadata commit | Reconcile orphan, không SavedLocally giả |

### 15.2. Không giết chính instrumentation runner một cách mù

Dùng **test orchestrator, separate process helper, external driver hoặc staged integration automation** để điều khiển app process và đọc lại state từ phiên khởi chạy tiếp theo. Nếu test tự kill runner, việc runner mất kết quả **không phải PASS**. Trước khi test destructively, xác nhận test app ID/container riêng.

### 15.3. Không có single atomic transaction cho DB và file

~~~text
T0 Copy attachment bytes into app-private staging.
T1 Verify bytes/checksum.
T2 Atomically promote file to managed path (when filesystem permits).
T3 DB transaction: insert attachment metadata + outbox event.
T4 DB commit.
T5 Show SavedLocally.
T6 Background worker uploads private file.
~~~

Nếu process chết tại T2/T3, có thể còn **orphan managed file** chưa có DB record. Reconciler đối chiếu known files/DB theo account/checksum/policy và xử lý, không tự tuyên bố SavedLocally chỉ vì file tồn tại. **Atomic rename** không bảo đảm cross-filesystem và không thay DB transaction; cần test cùng filesystem/capabilities thật.

### 15.4. Storage full là lỗi bền vững, không chỉ message

Ở low-storage test fixture:
- khi insert note/outbox fail, không báo Save success;
- rollback không làm mất note revision trước đó;
- errors có retry/cleanup hợp lý;
- không xóa tệp người dùng để “giải phóng” dung lượng;
- telemetry không log sensitive payload;
- sau khi giải phóng disk, retry có đúng idempotency.

### 15.5. Persistent storage vẫn cần backup strategy

SQLite WAL/transactions bảo vệ một lớp atomicity, nhưng không thay backup trước **destructive schema change** hoặc recovery khi device storage hỏng. Migration test phải có **retention/backup restoration** theo privacy policy; không upload private DB lên external debug server để “giúp test” mà thiếu authorization.

## 16. iOS SwiftData: kiểm ModelContainer và ModelContext

**SwiftData** (trên iOS/iPadOS phiên bản hỗ trợ, bắt đầu từ iOS 17) dùng **@Model, ModelContainer, ModelContext** và hệ thống schema/migration theo SDK. Test phải phân biệt **in-memory model behavior** với **file-backed persistent behavior**. SwiftData và Core Data có thể sử dụng SQLite-backed storage nhưng là **hai API với cơ chế model và migration riêng**.

### 16.1. Model tối giản có khóa scoped

~~~swift
import Foundation
import SwiftData

@Model
final class NoteRecord {
    @Attribute(.unique)
    var scopedID: String

    var title: String
    var revision: Int
    var updatedAtUTC: Date

    init(
        scopedID: String,
        title: String,
        revision: Int,
        updatedAtUTC: Date
    ) {
        self.scopedID = scopedID
        self.title = title
        self.revision = revision
        self.updatedAtUTC = updatedAtUTC
    }
}
~~~

**scopedID** trong ví dụ có thể là canonical key chứa account ID + note ID đã encode an toàn. Đây là cách minh họa identity trong SwiftData, **không chứng minh .unique trên một property đã tạo multi-column relational constraint giống composite primary key Room**. Nếu mô hình cần composite uniqueness, tenant ownership hoặc secure account separation, phải thiết kế/test explicit ở repository và storage/backend theo khả năng SDK.

### 16.2. In-memory container test

~~~swift
import XCTest
import SwiftData

@MainActor
final class NoteSwiftDataTests: XCTestCase {
    func testSavingAndFetching() throws {
        let config = ModelConfiguration(
            isStoredInMemoryOnly: true
        )
        let container = try ModelContainer(
            for: NoteRecord.self,
            configurations: config
        )

        let context = ModelContext(container)
        context.insert(
            NoteRecord(
                scopedID: "USER-A:N-102",
                title: "Đo nhiệt",
                revision: 3,
                updatedAtUTC: Date(timeIntervalSince1970: 100)
            )
        )

        try context.save()

        let stored = try context.fetch(
            FetchDescriptor<NoteRecord>()
        )
        XCTAssertEqual(stored.count, 1)
        XCTAssertEqual(stored.first?.revision, 3)
    }
}
~~~

Ví dụ **trên SDK có SwiftData**, chưa cấu hình mọi actor/test runner. Nó chứng minh model insert/save/fetch trong **in-memory container**; không xác nhận dữ liệu sau uninstall, file-backed migrations hoặc app kill. Đọc từ **cùng ModelContext** sau save có thể hưởng object identity/cache; với durability, mở context/container mới trên file-backed store.

### 16.3. Kiểm rõ trạng thái trước và sau save

Một object được insert trong ModelContext có thể xuất hiện trong fetch/observation trước khi persistent save. Đừng assert “fetch thấy object” và kết luận DB commit. Test cần:
1. Insert hoặc mutate.
2. Thử transaction/revert/error path theo API supported.
3. Gọi save và kiểm error.
4. Đóng/release context khi phù hợp.
5. Mở context/container mới **trên cùng file store**.
6. Query state thật và compare fields.

### 16.4. Batch updates và concurrency

SwiftData có cơ chế ModelContext confinement/actor isolation; các phiên bản mới có **@ModelActor** và cách dùng background context phù hợp. Không gửi một mutable @Model instance qua Task.detached tự do mà không xét Swift concurrency. Test actor isolation/merge, stale context, conflicts và transaction boundaries theo API cụ thể; dùng persistent identifiers/value snapshots để truyền giữa actors khi phù hợp.

### 16.5. SwiftData transaction không là network transaction

Nếu app tạo NoteRecord và OutboxRecord trong một context transaction/save, xác nhận hai records có durable outcome phù hợp với store behavior. Nhưng không tự bao gồm upload HTTPS hoặc file attachment ngoài container. Mỗi domain operation nên có **durable outbox ID**, worker/sync engine dùng idempotency và owner scope, giống Android.

### 16.6. Xử lý khi một model không mở được do migration

Nếu SwiftData model mới không tương thích với persistent store cũ và migration plan không đủ, app có thể fail container initialization. Bắt error và cung cấp **recovery/backup/support path**, không tự xóa store để tạo container mới. Tests phải **mở file do schema v1 tạo**, không chỉ tạo DB v3 trực tiếp.

## 17. SwiftData: VersionedSchema và migration plan có kiểm chứng

### 17.1. Sơ đồ phiên bản

~~~text
Version 1:
  Note (scopedID, title, revision)

Version 2:
  Note + updatedAtUTC (nullable/default policy)

Version 3:
  Note + OutboxRecord + relationship/owner mapping

Supported upgrade paths:
  v1 -> v2 -> v3
  v2 -> v3
  v3 -> v3 (no-op open)

Potential unsupported downgrade:
  v3 -> v1 (requires explicit product policy)
~~~

**SchemaMigrationPlan** có thể khai báo các versioned schemas và migration stages **lightweight/custom**. Một migration custom có thể cần đọc model ở đúng thời điểm willMigrate/didMigrate, nên phải kiểm API/limitations **đúng iOS/Xcode SDK**. Không tự copy Room SQL ALTER TABLE sang SwiftData hay giả schema inference có thể chuyển mọi semantic transform.

### 17.2. Mẫu test plan file-backed

~~~text
Arrange:
  Use test-only temporary file-backed ModelContainer
  built with V1 model and known records.
  Close/release V1 store connections.

Act:
  Open same persistent store with V3 model and
  declared SchemaMigrationPlan.

Assert:
  Container opens without error.
  Note IDs/owners/titles/revisions preserved.
  updatedAtUTC follows approved backfill rule.
  New Outbox collection starts empty where expected.
  No records unexpectedly dropped or reassigned.
  Reopen as V3 again -> stable, no duplicate backfill.
~~~

Để tạo fixture chuẩn, dùng **versioned model definitions của các releases** hoặc V1 fixture đã được kiểm. Test file URL/temp directory phải là riêng cho mỗi run, không ghi đè project/app database.

### 17.3. Lightweight migration chỉ cho biến đổi đủ đơn giản

Thêm thuộc tính tùy chọn, một số đổi tên hay relationship change có thể được framework hỗ trợ theo policy/version, nhưng **không biến một chuỗi date locale thành UTC instant chính xác nếu không có nguồn timezone**. Nếu migration thêm thuộc tính owner mà old records không có owner, phải có kế hoạch mapping hợp lệ/quarantine; không gán USER-A cho mọi item.

### 17.4. Test từng bước và nhiều bước

- V1→V2: field new default/nullable và typed values.
- V2→V3: Outbox model, relationships/indices được framework hỗ trợ.
- V1→V3: đi qua các stages hoặc plan tương ứng.
- V3 reopen: không backfill lại.
- Legacy dirty records: behavior được duyệt.
- Interrupted migration: reopen/retry/error path.
- Full disk/missing store permissions: không silently reset.
- Cross-account fixture: owner không bị thay.

### 17.5. Schema chỉ là một phần contract

Ngay cả khi ModelContainer mở thành công, cần query **tập dữ liệu canonical** và compare. SwiftData có thể có thay đổi underlying storage layout; **không assert bảng SQLite nội bộ tên chính xác** nếu không được Apple tài liệu hóa như API ổn định. Kiểm qua ModelContext/API hoặc migration hooks mà SDK hỗ trợ.

### 17.6. Khi dùng đa nền tảng

Nếu ứng dụng có business/domain logic chia sẻ qua Kotlin Multiplatform hoặc Flutter, **SwiftData migration không thể dùng thay Room migration**. Có thể chia sẻ **invariant fixtures và acceptance criteria**, nhưng engine schema/migration thực phải được test riêng bằng iOS harness. Không lấy kết quả SQL của Android làm bằng chứng Apple model evolution hoạt động.

## 18. iOS Core Data: context, persistent store và save semantics

**Core Data** có managed object model, persistent store coordinator, NSManagedObjectContext và các store types; SQLite persistent store thường được dùng cho on-disk data. Một **context có pending changes** không tương đương transaction đã ghi xuống persistent store; nếu context là child của parent, save ở child có thể chỉ đẩy thay đổi lên parent.

### 18.1. In-memory hay SQLite store?

| Core Data test store | Thử được | Không suy ra |
|---|---|---|
| **NSInMemoryStoreType** | Object mapping/validation/context lifecycle | SQLite schema/index/migration từ file thật |
| **NSSQLiteStoreType tệp test** | Persistence, close/reopen, migration, store errors | App server sync |
| **Child/parent contexts** | Save propagation/merge/conflicts | Mọi context đã persisted sau child save |
| **Background context** | perform/merge/concurrency | Main actor tự cập nhật nếu chưa merge |
| **Historical .momd fixture** | Model-version compatibility/migration | All real-world bad data đã được cover |

### 18.2. Tạo persistent container trỏ file test

~~~swift
import CoreData
import Foundation

func makeTestContainer(
    model: NSManagedObjectModel,
    fileURL: URL
) -> NSPersistentContainer {
    let container = NSPersistentContainer(
        name: "FieldNotes",
        managedObjectModel: model
    )

    let description = NSPersistentStoreDescription(
        url: fileURL
    )
    description.type = NSSQLiteStoreType
    description.shouldMigrateStoreAutomatically = true
    description.shouldInferMappingModelAutomatically = true
    container.persistentStoreDescriptions = [description]

    return container
}

// Caller must loadPersistentStores, wait for completion,
// handle errors, perform transactions, then tear down.
// Do not run against a user's production file URL.
~~~

**Hàm mới chỉ cấu hình, chưa load store**, nên không chứng minh container ready. Test cần dùng XCTest expectation/async boundary đúng để đợi **loadPersistentStores** callback trước khi fetch. Cần xóa/cleanup test-only SQLite/WAL/SHM files sau khi store disconnected, không delete file còn được coordinator sử dụng.

### 18.3. Kiểm save và rollback thực

~~~text
Arrange:
  Temporary SQLite Core Data store, Note N-102 revision 3.

Act:
  context.perform { mutate revision to 4 }
  Inject validation error before save / context.rollback()

Assert:
  Context pending changes discarded.
  New context or reopen file reads revision 3.
  No outbox event from failed operation.

Happy path:
  Save context then fully persist to store.
  Open new context/reopen and verify revision 4 plus outbox.
~~~

Với parent-child contexts, có thể cần **save child và save parent** mới tới persistent store. Một test chỉ hỏi chính child context sau save không chứng minh durability. Sử dụng **perform / performAndWait** trên context queue theo Apple APIs, không thao tác managed objects qua bất kỳ thread tùy ý.

### 18.4. Optimistic concurrency

Core Data có merge policies và version/conflict behavior. Nếu context A/B cùng sửa N-102, test:
- điều gì thắng theo merge policy;
- có mất bản chỉnh sửa hay không;
- revision domain có được so sánh;
- khi conflict, UI/outbox có dùng dữ liệu hợp lệ;
- background context changes được merge lên viewContext như thiết kế.

Không gọi last-writer-wins là đúng trừ khi business đã chấp nhận việc mất update. Một merge policy được đặt thành mặc định vẫn cần test với dữ liệu/relations thật.

### 18.5. Core Data relationship rules và account

Core Data relationship inverse/delete rules (nullify/cascade/deny) phải được test với object graph thật. Đừng dựa vào một FK giả trong SQL mà model không khai báo. Nếu xóa Note N-102, attachment metadata và file bytes xử lý theo approved retention; Core Data cascade object không tự xóa file ngoài store.

### 18.6. Migration lightweight và mapping

Core Data có thể tự suy mapping cho một số **lightweight migrations**, nhưng thay đổi phức tạp cần mapping model/custom migration. Test các **released model versions**, file stores thật, backfill values, indexes/uniqueness constraints và error recovery. Việc mở database bằng model mới và có loadPersistentStores success không đủ nếu một note bị mất attachment hay account mapping đổi.

## 19. iOS SQLite trực tiếp hoặc thư viện DB: test rõ transaction ownership

Một số ứng dụng dùng **SQLite3, GRDB, FMDB hoặc một adapter khác** thay SwiftData/Core Data. Tên API và thread confinement khác nhau, nhưng các bất biến giống nhau.

### 19.1. SQLite transaction khái niệm

~~~sql
BEGIN IMMEDIATE;

UPDATE notes
SET title = 'Đã đo lại',
    revision = revision + 1
WHERE account_id = 'USER-A'
  AND note_id = 'N-102'
  AND revision = 3;

-- Application must verify changes() == 1
-- and abort on conflict BEFORE inserting outbox.

INSERT INTO outbox (
    operation_id, account_id, note_id, revision, state
) VALUES (
    'UP-102-4', 'USER-A', 'N-102', 4, 'PENDING'
);

COMMIT;
~~~

SQL này là **một đường happy path** với legacy snake_case schema ở mục 6, không phải code tự kiểm affected rows. Trong ứng dụng, nếu UPDATE changes() != 1, phải **ROLLBACK** trước INSERT/COMMIT. Test retry/conflict/duplicate và parameterized statements, tránh nối untrusted title vào SQL. Nếu một câu SQL thất bại, caller phải xử lý rollback/connection state đúng; không luôn tự kết luận engine đã rollback toàn transaction cho mọi loại lỗi.

### 19.2. Isolation test có nhiều connections

Tạo hai connections đến **cùng file test**, bật foreign key enforcement, thực hiện reader snapshot và writer transaction theo SQLite version/journal mode được định nghĩa. Assertions:
- không đọc partial two-row update;
- writer thứ hai không tự ghi chồng revision trái policy;
- sau commit, new read transaction thấy durable state;
- exception/rollback để lại old state;
- test handles đóng/cleanup đúng.

### 19.3. Serial execution không tự đồng nghĩa correctness

Một DB actor hoặc serial queue giúp tránh một số races, nhưng **không chứng minh account A không bị gán vào B, operation ID unique hay migration bảo toàn data**. Luôn test domain invariants ở tầng repository, không chỉ kiểm queue có chạy tuần tự.

### 19.4. Cross-process/file coordination

SQLite file trong app sandbox không được tùy tiện chia sẻ cho extension/process khác mà không có storage/security architecture đúng. Nếu App Group cho extension cùng truy cập, phải kiểm concurrency, data protection, account ownership và lifecycle trên thiết bị thật. Không suy in-memory SwiftData tests bao phủ interprocess SQLite locking.

### 19.5. Chọn thư viện theo nhu cầu

Nếu cần SQL schema kiểm soát chặt, nhiều complex migrations hoặc deterministic transaction APIs, thư viện SQLite wrapper có thể phù hợp. Nếu dùng native object models, SwiftData/Core Data có lợi thế tích hợp OS. Quyết định không thay yêu cầu: **test trên store thật, migrate file cũ, kiểm readback và xử lý failure**.

## 20. Transactional outbox: giao dịch local và hiệu lực đồng bộ

Trong app offline-first, mục tiêu của **transactional outbox** là không làm mất ý định đồng bộ sau khi dữ liệu local đã được commit. Ghi note và event outbox **trong cùng database transaction**; background worker đọc các events chưa gửi, gọi API idempotent, rồi ghi nhận ACK thành công theo **giao dịch riêng**.

### 20.1. Ba thời điểm commit không được đồng nhất

~~~mermaid
sequenceDiagram
    participant U as User
    participant DB as Local DB
    participant W as Background worker
    participant API as Server API
    U->>DB: Save Note N-102 + Outbox UP-102-4
    DB-->>U: Local transaction COMMITTED
    Note over U,DB: SavedLocally / Pending
    W->>DB: Read pending UP-102-4
    DB-->>W: Payload + owner
    W->>API: Send with operationId
    API->>API: Verify ACL, idempotent commit
    API-->>W: Server ACK
    W->>DB: Mark op acknowledged in transaction
    DB-->>U: Synced
~~~

**Local transaction committed**, **HTTP request sent**, **server commit** và **local ACK recorded** là bốn điểm khác nhau. Tách chúng trong database schema, test fixtures và UI state.

### 20.2. Test 1: rollback nếu không tạo được outbox

Fixture: N-102 revision 3, outbox có UP-COLLIDE. Repository thử revision 4 với cùng operationId đã tồn tại. Expected: **note vẫn revision 3**, số outbox không đổi, không có “SavedLocally” mới. Không chỉ assert có exception.

### 20.3. Test 2: worker bị kill trước request

Local DB đã commit revision 4 và UP-102-4. Worker được schedule nhưng process chết trước HTTP call. Sau restart: note vẫn revision 4; outbox row vẫn PENDING; worker/scanner có thể tiếp tục, không cần user nhập note lại.

### 20.4. Test 3: server đã commit, response bị mất

~~~text
T0 Local DB: note revision 4, outbox UP-102-4 PENDING.
T1 Worker sends UP-102-4 to server.
T2 Server authenticates USER-A, commits once.
T3 Network drops server ACK.
T4 Worker retries SAME UP-102-4.
T5 Server idempotency detects duplicate, returns prior result.
T6 Local DB marks UP-102-4 ACKNOWLEDGED.
~~~

Expected: **một business mutation trên server**, **một outbox row** và **một local state Synced**. Nếu client tạo operation ID mới mỗi retry, server có thể xử lý như yêu cầu mới; integration tests phải bắt bug đó.

### 20.5. Test 4: ACK của revision cũ đến sau revision mới

Nếu user lưu revision 5 trong lúc revision 4 đang upload, một ACK cho UP-102-4 **không được gắn cả N-102 là Synced phiên bản 5**. Local reducer phải so revision/operation identity:
- event revision 4 → Acked;
- event revision 5 → Pending;
- note display → đang chờ đồng bộ revision 5.

Đừng dùng một cờ global isSynced=true mỗi khi nhận bất kỳ ACK nào.

### 20.6. Test 5: account changed giữa retries

Nếu A logout rồi B login, worker của UP-102-4 thuộc account A **không được dùng token B**. Database owner fields + authenticated request policy phải được kiểm cùng nhau. Nếu B biết operation ID, backend vẫn phải từ chối mutate N-102. Một transaction local có foreign key hợp lệ **không thay backend ACL**.

## 21. Fault injection: lỗi được kiểm có điểm đặt và bằng chứng

### 21.1. Error injection tốt cần checkpoint

Trong một chuỗi Save:
1. Validate input.
2. Begin database transaction.
3. Update note.
4. Insert outbox.
5. Commit.
6. Schedule background sync.

Chọn fault point **sau bước 3 trước bước 4** bằng một test hook/phương thức injection do repository kiểm soát. Throw runtime exception; sau đó query DB mới để chứng minh rollback. Một fault point **sau commit, trước scheduler** phải giữ dữ liệu và outbox tồn tại, không rollback ngược.

### 21.2. Bảng failure injection

| Điểm chèn lỗi | Expected state | Quan sát |
|---|---|---|
| Trước begin transaction | Old note, no new outbox | No rows changed |
| Sau update note, trước outbox insert | Rollback note | Revision cũ, event 0 |
| Insert outbox vi phạm unique | Rollback cả update | Existing row intact |
| Commit trả lỗi | Không báo SavedLocally; reconcile commit outcome nếu không chắc | Reopen/verify DB |
| Sau commit, trước schedule | Note+outbox tồn tại | Worker scanner tìm pending |
| Giữa upload HTTP | May have server commit | Same operation ID retry |
| Sau server ACK, trước local ACK transaction | Local Pending; server committed | Retry, local converge |
| DB full trong migration | Old or recoverable state | No silent destructive reset |
| File copy dở | Staging orphan, DB chưa hoàn tất | Cleanup/quarantine |
| Account A logout | Pending owned by A | No token B used |

### 21.3. Commit outcome có thể chưa biết ở tầng caller

Trong trường hợp error/timeouts xảy ra sát thời điểm commit hoặc process chết, client không nên **đoán** chắc chắn success/failure từ một exception đơn lẻ nếu engine/caller có trạng thái không chắc. Thay vì tạo lại operation ID, reopen/đọc lại **business key và DB state** để điều tra. Với SQLite transaction thường rollback khi transaction chưa commit, nhưng fault injection/OS power-loss và file system I/O cần phân biệt dựa contract engine.

### 21.4. Test lỗi không được phá sản phẩm thật

- Chạy trên test package/simulator và temporary storage.
- Có fixture DB copy được từ golden schema, không dùng DB cá nhân.
- Fault injection chỉ bật trong test build hoặc controlled DI, không có secret debug trigger trong release.
- Khi dùng disk-full hoặc kill/reboot, giữ test device/driver riêng và capture outcome sau khởi động.
- Không cố làm hỏng storage thật/hệ thống ngoài phạm vi test.

### 21.5. Có sự khác biệt giữa throw và process death

Throw Java/Kotlin/Swift trong transaction có thể kích hoạt rollback có kiểm soát. Process bị kill đột ngột không chạy defer/finally của application code; **database engine tự chịu trách nhiệm journal/recovery** trong phạm vi bảo đảm của nó. Cần test cả hai, không gọi một assertThrows là đã chứng minh crash recovery.

### 21.6. Không dùng sleep để tạo lỗi concurrency

Một integration test dùng delay ngẫu nhiên có thể PASS 100 lần rồi FAIL production. Dùng **barrier, fake clock, injected failure hooks, deterministic dispatchers và explicit transaction boundaries**. Với OS process death, ghi checkpoint trước kill và kiểm readback ở process kế tiếp, không dựa vào thời gian chờ mơ hồ.

## 22. Schema evolution, downgrade và rollback khi release lỗi

### 22.1. Migration là một đồ thị, không phải một hàm duy nhất

Giả sử v1, v2 đã từng phát hành và v3 là release mới:
- v1→v2;
- v2→v3;
- v1→v3 qua hai bước;
- v3 reopen sau update;
- v3→v2 **không tự có đường** nếu không được thiết kế.

Một người dùng có thể rollback app binary từ version mới về cũ qua device management, app reinstall/backup hoặc pipeline doanh nghiệp. Không nên tuyên bố “downgrade được” chỉ vì build cũ khởi chạy được: **schema v3 có thể khiến binary v2 không đọc được**, và chạy v2 rồi auto-drop database là mất offline data.

### 22.2. Rollback strategy có những lựa chọn nào?

| Chiến lược | Điều kiện hợp lệ | Rủi ro cần test |
|---|---|---|
| **Forward fix** | Release mới vá lỗi migration | Phiên cũ vẫn không mở DB |
| **Block downgrade + hướng dẫn update** | Data v3 không tương thích v2 | Người dùng bị kẹt nếu không có cập nhật |
| **Backward-compatible schema period** | Additive changes/no destructive rewrite | App cũ đọc/ghi fields thế nào |
| **Backup trước migration** | Có space, encryption/retention policy | Backup restore và dữ liệu mới bị mất |
| **Custom downgrade migration** | Có contract reverse transform rõ | Không thể đảo thông tin đã mất |
| **Export/import dữ liệu có kiểm soát** | Recovery workflow được duyệt | Ownership, schema versions và duplicates |

**Không sử dụng fallback destructive** làm rollback strategy cho app chứa ghi chú offline quan trọng. Xóa database có thể phá cả dữ liệu chưa sync; một backup cũng có thể chứa dữ liệu nhạy cảm không được đưa ra cloud tùy tiện.

### 22.3. Expand-and-contract khi schema thay đổi lớn

Nếu cần rename fields hoặc tách một bảng lớn:
1. **Expand:** thêm cấu trúc mới tương thích, backfill an toàn, code có thể đọc schema cũ/mới khi cần.
2. **Migrate:** chuyển dữ liệu, kiểm counts/IDs/checksums trong test.
3. **Switch readers/writers:** dùng schema mới sau khi các version supported được tính đến.
4. **Contract:** bỏ field cũ khi không còn app version cần, với migration/recovery policy.

Mobile có thể có nhiều app versions đang chạy; server API cần backwards compatibility riêng. **Không copy chiến lược DB server sang SQLite mobile một cách máy móc** vì app binary không tự được deploy đồng thời.

### 22.4. Data migration không thể đảo hoàn hảo trong mọi trường hợp

Chuyển từ string chứa tên tự do sang enum có thể làm mất nội dung gốc; truncate decimal precision cũng vậy. Một downgrade không thể tái tạo dữ liệu đã xóa. Test phải xác định **non-reversible migration** và product UX, thay vì viết reverse SQL giả. Với notes riêng tư, cần bảo toàn nguồn hoặc có export/backup được người dùng cho phép.

### 22.5. Schema version khác app release version

App 5.4 có thể dùng schema v3; app 5.5 cũng có thể v3. Migration chỉ khi schema version thay đổi, nhưng test nên cover **app binary upgrade path** vì DAO/data semantics có thể đổi dù schema giữ nguyên. Không dùng build number làm SQLite PRAGMA user_version tùy tiện khi ORM quản lý version.

### 22.6. Release gating cho migration lỗi

Nếu một **supported old DB** có note không thể mở bằng release mới, hoặc migration mất owner/outbox/revision mà không có approved recovery, **NO-GO**. “Tạo fresh install v3 PASS” không bù migration test v1→v3 FAIL.

## 23. Mã hóa, backup, privacy và migration của dữ liệu nhạy cảm

### 23.1. Bảo mật storage tác động trực tiếp đến test

FieldNotes có thể lưu customer photos, signatures, measurements, access tokens hoặc tài liệu phải giữ kín. Dù dùng Room/Core Data/SwiftData, test DB cần đảm bảo:
- file/key material đúng protected storage;
- backup policy phù hợp product/privacy;
- account scopes khi logout;
- không log plaintext row/file contents;
- old encrypted store mở được sau nâng app/keys;
- failed key unlock/migration không tự xóa file;
- device restore không gắn dữ liệu A cho B.

### 23.2. Encryption migration là một bài riêng

Nếu app chuyển từ plain SQLite sang encrypted SQLite/library khác:
- xác định cách migrate/copy dữ liệu khi key material available;
- tạo golden legacy plain DB chứa fixture giả;
- run migration, verify decrypted logical records và schema;
- kiểm file cũ/staging cleanup theo retention;
- kiểm không có plaintext temporary files còn lại sau success;
- khi thiếu key/disk, fail safe/recovery;
- test app update, logout, backup restore, device key availability;
- không tự tin **database version migration** đã kiểm **encryption format migration**.

### 23.3. Keychain/Keystore không là database migration

Android Keystore/iOS Keychain lưu/giữ key material, có lifecycle/backup/account nuances riêng. Một local DB encrypted với key cũ có thể không mở sau restore nếu key không được backup/migrated theo policy. Cần test với **thiết bị/vòng đời phù hợp**, không dùng fixed test key trong production rồi gọi là bảo mật.

### 23.4. Backup có thể vi phạm tenant isolation

Nếu app dùng chung DB nhiều accounts, một backup chứa cả A/B khi user B đang active không tự được coi an toàn. Khi restore, phải kiểm account/tenant binding, server authorization, retention, and revoked sessions. Không tự upload toàn DB lên CI logs hoặc crash reporting để debug migration.

### 23.5. Fixture chứa dữ liệu giả nhưng vẫn giống ca thực

Để test Unicode, large attachments, token redaction, tenant ownership, dùng data **tổng hợp**, không dùng khách hàng thật. Snapshot/golden files cần version control và access theo test policy; nếu có secrets cố ý trong fixture để test scanner, dùng giả không thể đăng nhập bất kỳ dịch vụ nào.

### 23.6. Debug release phải được tách

Test bản release build về file protection, logging flags và app sandbox. Không bật destructive debug bypass, all-files permission hoặc console dump raw rows để phục vụ test production. Một framework migration pass ở debug mode không tự xác nhận store encryption/backup policy đúng trên thiết bị người dùng.

## 24. Integration test cho account isolation và dữ liệu nhiều tenant

### 24.1. Cùng note ID, khác owner

Nếu app cho các tenant tạo note IDs cục bộ không bảo đảm duy nhất toàn cục, hai notes có thể cùng noteId **N-102** nhưng khác account/tenant. Một query **SELECT * FROM notes WHERE note_id = :id** không có owner có thể trả nhầm record. Test cần tạo:
- USER-A/ORG-1/N-102 title “Phiếu A”;
- USER-B/ORG-2/N-102 title “Phiếu B”;
- repository find(account A, id N-102) chỉ trả A;
- repository find(account B, id N-102) chỉ trả B;
- outbox A không trỏ note B dù IDs giống nhau.

Composite PK/FK có thể tăng consistency, nhưng **server ACL vẫn độc lập**.

### 24.2. Logout và callback muộn

~~~text
T0 USER-A đang lưu N-102 revision 3 -> 4.
T1 DB commits note + outbox owner=A.
T2 A logout, B login.
T3 Observer/worker callback from A arrives.
T4 UI displays B's note list.

Expected:
  No A record/thumbnail rendered in B's UI.
  No A queued event uploaded under B's token.
  No A state mistaken for B's Synced.
  A's unsynced data preserved/recoverable per policy.
~~~

Một Room Flow/SwiftData observation có thể tiếp tục emit dữ liệu thuộc query trước logout nếu owner không đổi/cancel đúng. Test bằng **real repository subscription/ModelContext** theo lifecycle, không chỉ mock business flag currentUser.

### 24.3. Kiểm local data ownership và backend ACL ở hai tầng

- **Local DB integration:** DAO/repository bắt accountScope, read/write/query đúng owner.
- **Backend API integration:** token B bị từ chối GET/PATCH/attachment của A, dù biết IDs.
- **Sync integration:** outbox event owner A không được gửi bằng session B.
- **UI integration:** local cached rows A không leak trong UI B, kể cả sau cold start.
- **Migration integration:** old owner mapping không bị reset/gán toàn bộ rows cho account đang active.

Không đánh dấu PASS end-to-end khi chỉ backend trả denied nhưng UI từng hiển thị cached attachment của A.

### 24.4. User đổi tenant trong cùng account

Một account có thể thuộc hai tổ chức, nhưng ghi chú cụ thể cần scope **tenantId + accountId + noteId** hoặc authorization tương đương. Test chuyển active organization khi background worker đang chạy; không suy cùng user login thì được phép upload vào tenant mới. Outbox operation lưu tenant owner bất biến từ lúc tạo.

### 24.5. Migrations phải bảo toàn ownership

Một migration v1→v3 thêm tenant_id vào notes cần lấy nguồn dữ liệu hợp lệ hoặc chặn/resolve, không mặc định tenant hiện đang được chọn. Test fixture nhiều accounts có cùng note ID, unique constraints và outbox pending. Nếu migration gộp hai notes vào một, đây là **P0 data integrity/privacy**.

### 24.6. Xóa account khác xóa cache

Khi user chủ động xóa tài khoản, dữ liệu retention/deletion thực hiện theo policy và server response; khi chỉ logout, app có thể giữ encrypted account-scoped offline drafts để login lại. Test hai workflow riêng, không viết một cleanup method xóa mọi notes vô điều kiện gây mất dữ liệu.

## 25. Deterministic fixtures, test lifecycle và CI

### 25.1. Không dựa vào wall clock thật hoặc mạng ngẫu nhiên

Sử dụng:
- **FakeClock** cho timestamps/expiry khi test domain, với một số integration tests dùng native UTC types thật.
- **Fixed account/tenant IDs** không chứa thông tin thật.
- **Fixed database schema fixtures v1/v2** được generate từ historical release.
- **Controlled network fake/staging** cho timeout, duplicate ACK và retry.
- **Barriers/test dispatchers** cho concurrency; không chỉ Thread.sleep.
- **Temporary database file unique per case** và cleanup sau close.
- **Fixed operation IDs** cho idempotency/collision scenarios.
- **Resource limits and known sizes** cho large data/perf tests.

### 25.2. Test suite phân tầng

| Tầng | Chạy khi | Trọng tâm | Typical runtime |
|---|---|---|---|
| **Unit domain** | Mỗi PR | Revision math, validation, conflict rules | Nhanh |
| **Room/SwiftData in-memory integration** | Mỗi PR | DAO mapping, relationships, rollback | Nhanh–trung bình |
| **File-backed/reopen** | PR hoặc merge | Persistent data, sync states, indices | Trung bình |
| **Migration old-schema matrix** | Mỗi PR thay schema, nightly/release | v1/v2→current, data preservation | Trung bình–chậm |
| **Concurrency/fault injection** | Merge/nightly, release candidate | Deadlock/race, partial writes | Trung bình–chậm |
| **Process-death/low disk device** | Release milestones | OS lifecycle, WAL/recovery, files | Chậm/thiết bị riêng |
| **Server sync integration** | Backend/mobile merge | Idempotency, tenant ACL, server ACK | Trung bình |
| **Production monitoring** | Staged rollout | Migration failures/crashes/disk usage | Không thay test trước release |

**Typical runtime** ở bảng là tương đối; không bịa mốc giây cho mọi thiết bị. Chọn ngân sách CI theo dữ liệu thực và mức độ rủi ro.

### 25.3. Độc lập giữa các test cases

Mỗi case phải có:
- database temp path/unique name;
- schema fixture version rõ;
- startup sequence rõ;
- migrations registered đúng;
- seed records/expected counts;
- teardown handle;
- không dùng static singleton chia DB giữa tests trừ khi scoped;
- test clock/network fake được reset;
- no reliance on test order.

Nếu test A PASS riêng nhưng FAIL khi chạy sau B, đó là **test isolation bug** hoặc production state leak cần điều tra. Không fix bằng cách đổi thứ tự tests cho CI xanh.

### 25.4. Không xóa expected failures trong test run

Lỗi migration expected khi đưa dirty fixture phải được assert và đi kèm **old file retained/recovery path**. Test không được chỉ ignore exception rồi ghi PASS nếu DB bị xóa. Mọi outcome phân biệt:
- PASS: đã chạy đúng môi trường và observed đạt tất cả invariants;
- FAIL: đã chạy nhưng dữ liệu sai;
- BLOCKED: không chạy được vì setup/dependency;
- NOT_RUN: chưa thực hiện;
- FLAKY: kết quả bất ổn, cần điều tra;
- N/A: thực sự không áp dụng và có lý do.

### 25.5. Seed data không phải dữ liệu của người dùng thật

Cần dữ liệu phong phú: nhiều account, Unicode/RTL, null/empty, 0/negative/large numeric, UTC near day boundary, duplicate keys, orphan legacy rows, large attachments metadata, pending outbox. Nhưng tạo bằng **fixtures giả**. Không trích export production DB rồi commit vào repo public để test migration nếu có PII.

### 25.6. CI schema gate

Khi PR đổi Room entity, SwiftData model hoặc Core Data model:
1. Compare schema/model versions và migration registrations.
2. Compile/type-check target APIs.
3. Run fixture generator/validate historical schemas theo quy trình.
4. Run edge migration tests.
5. Run canonical row readback/constraints/integrity checks.
6. Run account isolation/in-memory transaction tests.
7. Mark failures rõ, không dùng destructive fallback.
8. Attach redacted logs/schema diff/result.
9. Khi P0 FAIL, block release.
10. Theo dõi migration duration/size trên device classes.

### 25.7. Flaky concurrency test không tự thành PASS

Một race xuất hiện 1/100 lần nhưng gây mất ghi chú phải được điều tra như lỗi nghiêm trọng. “Rerun đã xanh” không sửa root cause. Dùng deterministic barriers, captures of operation IDs, transaction checkpoints và SQLite busy/locking traces phù hợp; không log full customer payload.

## 26. Lập coverage theo risks, schema versions và đường dữ liệu

### 26.1. Coverage obligation khác test execution

Một obligation như **DB-ATOMIC-01: note+outbox luôn commit hoặc rollback cùng nhau** có thể yêu cầu:
- Room in-memory happy/failure;
- Room file-backed reopen;
- SwiftData/Core Data corresponding actual implementation;
- process death/restore on device;
- server duplicate ACK integration.

Chỉ khi **những required executions theo support policy** đều PASS mới gọi obligation verified. Số lượng tests không thay chất lượng.

### 26.2. Ma trận lựa chọn platform × schema version

| Obligation | Android | iOS | Backend | Version path |
|---|---|---|---|---|
| Note+outbox atomicity | Room withTransaction | SwiftData/Core Data transaction | N/A | Current schema |
| Old data migration | Room exported schema + helper | VersionedSchema/Core Data model | Optional API compatibility | v1→current, v2→current |
| Restart/persistence | File-backed SQLite + device | Persistent container + device | N/A | Current |
| Idempotent sync | Room outbox | iOS local outbox | Server idempotency | Current |
| Account isolation | DAO scope + UI | Repository scope + UI | Object ACL | Old+current owner |
| Index/large dataset | SQLite plan | Persistent query performance | API search plan | Current |
| Encryption/backup | Android storage/Keystore | File protection/Keychain | Backup policy | Old+current |

Không cần nhân mọi version, device, network state cho mọi test; chọn **đường có bug classes khác nhau** và mô tả gaps. Migration v1→v3 là một obligation riêng dù fresh install v3 PASS.

### 26.3. Quy tắc ưu tiên P0/P1/P2

| Priority | Ví dụ | Release decision |
|---|---|---|
| **P0** | Mất offline note khi update, cross-account leak, unauthorized sync, destructive fallback không được duyệt | **NO-GO** |
| **P1** | Migration chậm vượt launch budget, outbox retry delay nhiều giờ, nullable field làm crash luồng quan trọng | Fix/approved risk disposition |
| **P2** | Query màn hiếm chậm có workaround, secondary index chưa tối ưu | Backlog và monitor theo policy |

Một lỗi migration ảnh hưởng **một cohort nhỏ** vẫn có thể P0 nếu làm mất dữ liệu khách hàng. Không dùng tỷ lệ code coverage 95% để hợp thức hóa destructive reset.

### 26.4. Các chỉ số cần ghi

- **Required migration paths tested / required paths**.
- **Required invariants verified / obligations**.
- **Rows before/after** theo type/account, không chỉ tổng.
- **Outbox operations pending/acknowledged** theo owner.
- **Corruption/integrity violations** sau reopen.
- **Database open/migration duration** trên device class.
- **Unexpected destructive migration count**.
- **Cross-account access violations**.
- **Recovery success** sau process kill/failed migration.
- **Known untested paths** và lý do.

### 26.5. Dùng test report thay kết luận cảm tính

Một report tốt nêu file fixture version, application build, ORM/SQLite version, OS, data size, migrations registered, expected rows, observed rows, transaction error/commit state, security scope và evidence. “Migration passed” không đủ nếu thực ra test chỉ tạo DB mới hoặc không assert dữ liệu.

### 26.6. Release decision là phép AND của các gate

Ví dụ:
- **Schema gate:** tất cả supported v1/v2→current paths PASS.
- **Atomicity gate:** transaction rollback/readback PASS.
- **Privacy gate:** A/B isolation PASS.
- **Durability gate:** persistent reopen và critical recovery PASS.
- **Sync gate:** idempotency và no-false-Synced PASS.

**GO** chỉ khi mọi gate bắt buộc đạt; weighted test count không thể bù một P0 FAIL/NOT_RUN/BLOCKED theo policy.

## 27. Ma trận 60 ca kiểm thử database, transaction và migration

Đây là **kế hoạch kiểm thử**, không phải báo cáo kết quả đã chạy. Mỗi ca cần **build/ORM-SDK version, source schema version, DB fixture, platform/OS, steps, Expected, Observed, evidence và outcome**. Đặc biệt, các ca **P0 mất dữ liệu/quyền truy cập trái account** không được đánh dấu PASS chỉ từ một fake DAO.

### 27.1. Android Room/SQLite — 20 ca

| ID | Rủi ro / Trường hợp | Expected |
|---|---|---|
| **A01** | In-memory Room insert/query N-102 | Mapping typed fields đúng, đúng owner |
| **A02** | Duplicate note primary key | Constraint error, old row unchanged |
| **A03** | Outbox trỏ note không tồn tại, FK bật | Insert fail, không orphan |
| **A04** | Save note revision 3→4 và outbox UP-102-4 | Cả hai commit, OutboxPending |
| **A05** | Outbox operationId collision sau note update | Rollback note revision vẫn 3 |
| **A06** | Stale expectedRevision từ hai writers | Một update thắng, một conflict, một event |
| **A07** | USER-A và B cùng noteId N-102 | Query scoping không lấy nhầm owner |
| **A08** | Room in-memory đóng/mở mới | Không giả dữ liệu bền qua reopen |
| **A09** | Room file-backed close/reopen | Note+outbox còn nguyên |
| **A10** | Process death sau commit, trước schedule WorkManager | Outbox còn pending và được scan lại |
| **A11** | Process kill trước transaction commit | Không partial revision/outbox |
| **A12** | Migration Room v1→v2 | Old rows giữ title/revision; new default 0 |
| **A13** | Migration Room v2→v3 | Outbox table/index/FK đúng, no drop |
| **A14** | Migration Room v1→v2→v3 | Data preservation + schema validation |
| **A15** | Legacy Unicode/large dataset qua v1→v3 | Không mất dấu/record; thời gian hợp lý |
| **A16** | Migration thiếu index/NOT NULL target | Test phát hiện schema mismatch |
| **A17** | PRAGMA foreign_key_check/integrity_check | Không có violations theo engine contract |
| **A18** | SQLite WAL/snapshot reader và concurrent writer | Không dirty/partial read, đúng isolation |
| **A19** | Full disk khi save/migration | Không false SavedLocally, recovery khả dụng |
| **A20** | Encrypted DB/open sau app update hoặc key unavailable | Theo policy, không destructive reset |

### 27.2. iOS SwiftData/Core Data/SQLite — 20 ca

| ID | Rủi ro / Trường hợp | Expected |
|---|---|---|
| **I01** | SwiftData in-memory ModelContext insert/save/fetch | Typed fields đúng, scoped ID |
| **I02** | SwiftData context unsaved changes vs new context | Không coi unsaved object là persisted |
| **I03** | File-backed ModelContainer close/reopen | Note vẫn tồn tại chính xác |
| **I04** | SwiftData V1→V2 migration plan | New field/backfill đúng, note IDs giữ |
| **I05** | SwiftData V2→V3 Outbox model | Owner/relationship và data ổn |
| **I06** | SwiftData V1→V3 nhiều bước | Không mất note, idempotent reopen |
| **I07** | SwiftData migration gặp dirty legacy record | Fail/recovery an toàn, không auto-clear |
| **I08** | SwiftData model context ở khác actor | Không race/update stale trái policy |
| **I09** | Core Data NSInMemoryStoreType query/validation | Object graph đúng, chưa claim persistence |
| **I10** | Core Data NSSQLiteStoreType close/reopen | Durable row values/owner giữ nguyên |
| **I11** | Core Data child context save chưa parent save | Không claim disk commit từ child |
| **I12** | Core Data rollback sau validation error | Reopen thấy old revision, no partial outbox |
| **I13** | Core Data background context conflict/merge | Không mất update không được duyệt |
| **I14** | Core Data v1 model→v3 persistent store migration | Dữ liệu/relationships nguyên vẹn |
| **I15** | Core Data relationship delete rules | Không orphan hoặc cascade ngoài policy |
| **I16** | SQLite trực tiếp BEGIN IMMEDIATE/rollback | Note+outbox cùng rollback |
| **I17** | Multiple SQLite connections/WAL trên file iOS | Snapshot/locking đúng journal mode |
| **I18** | iOS app termination giữa save/restart | Không partial/false local success |
| **I19** | File protection/key unavailable sau device lock | Lỗi an toàn, không ghi dữ liệu hỏng |
| **I20** | SwiftData/Core Data account switch trong fetch/callback | Không đọc dữ liệu A ở session B |

### 27.3. Nghiệp vụ/offline/server/schema — 20 ca

| ID | Rủi ro / Trường hợp | Expected |
|---|---|---|
| **B01** | Save N-102 note+outbox cùng transaction | Atomicity bất biến T1 |
| **B02** | DB failure sau note trước outbox | Rollback cả hai, không SavedLocally |
| **B03** | Attachment file staged nhưng DB không commit | Reconcile orphan, không fake ready |
| **B04** | DB commit nhưng process chết trước enqueue | Pending event recoverable |
| **B05** | API server commit rồi client timeout | Retry cùng operationId, một mutation server |
| **B06** | Duplicate ACK/late ACK cho revision cũ | Không đánh revision mới là Synced |
| **B07** | Server denies outbox owner đã revoke | Không commit cross-tenant, local NeedsReview |
| **B08** | USER-A logout/B login, outbox A còn pending | Không dùng token B upload A |
| **B09** | B GET/PATCH N-102 của A dù biết ID | Denied, no secret/no side effect |
| **B10** | Migration v1→v3 giữ hai accounts cùng noteId | Không gộp/gán nhầm owner |
| **B11** | Migration v1 cũ thiếu timestamp | Sentinel/backfill đúng, không bịa time |
| **B12** | Migration type seconds→milliseconds | Value được chuyển đúng x1000 |
| **B13** | Migration old nullable→new required | Dữ liệu thiếu được xử lý theo policy |
| **B14** | v3 DB mở bằng v2 binary/downgrade scenario | Block/recovery, không xóa notes |
| **B15** | Backup/restore DB có WAL/encryption | Data và owner intact; không plaintext leak |
| **B16** | UTF-8/emoji/RTL title qua migration | Không mất/chuyển nghĩa |
| **B17** | 50k notes + 200k outbox events query | Query plan/index/perf đáp ứng budget |
| **B18** | Tenant-scoped delete/logout/cache | Không xóa nhầm unsynced user data |
| **B19** | Transaction failure + retry same operation ID | Không duplicate/grant false Sync |
| **B20** | Supported old-schema P0 migration FAIL/NOT_RUN | **NO-GO**, fresh v3 PASS không bù |

**Tổng 60 ca:** A01–A20, I01–I20, B01–B20. Một test fixture chỉ cover Room in-memory không thể được dùng để tuyên bố các ca **file-backed, migration, Core Data hoặc device restart** đã đạt. Trước release, đánh dấu **NOT_RUN** nếu chưa thực thi thật.

### 27.4. Hồ sơ test execution

~~~text
TEST_ID                : B05
RELEASE_BUILD          : [version/build hash]
PLATFORM               : Android or iOS + backend
OS_AND_DB_ENGINE       : [OS patch, Room/Core Data/SQLite version]
SCHEMA_FROM_TO         : v2 -> v3, or current
FIXTURE                : USER-A, N-102, UP-102-4
DB_KIND                : file-backed test store
PRECONDITION           : N-102 revision 4; outbox pending
ACTION                 : server commits; response dropped; retry
EXPECTED_SERVER        : one business mutation, same operationId
EXPECTED_LOCAL         : outbox one row, eventually Acked
OBSERVED               : [fill after executing]
EVIDENCE               : [redacted row counts/API trace]
OUTCOME                : NOT_RUN
~~~

### 27.5. Phương pháp thu bằng chứng

- **Room/SQLite:** query actual tables, row count, constraint errors, schema diff, PRAGMA khi hợp lệ.
- **SwiftData/Core Data:** fetch qua native models/contexts, persistent store metadata và reopen tests; không dựa tên bảng SQLite nội bộ chưa được công bố.
- **Migration:** source fixture fingerprint/version, destination schema, rows before/after, model identifiers, no silent reset.
- **Concurrency:** barrier schedule, winners/conflicts, error codes, repeatability.
- **Offline sync:** operation IDs, outbox states, server idempotency results và actor/account ownership.
- **Recovery:** process checkpoint, app reinstall/launch state, logs redacted, rollback/error UI.

Không đưa raw customer notes, device auth tokens hay encryption keys vào test report. Bằng chứng cần **đủ tái hiện lỗi** mà không tự gây lộ dữ liệu.

### 27.6. Không đếm synthetic success như production evidence

Unit fake API trả ACK sẽ giúp kiểm reducer, nhưng không chứng minh server thật đã commit idempotent. Migration helper validate schema không tự chứng minh data migration semantic. SwiftData in-memory fetch PASS không tương đương app update và persistent store open PASS. Report phải chỉ ra **tầng bằng chứng** và phần còn thiếu.

## 28. Bài tập FieldNotes: transaction, migration và retry khi ACK bị mất

### 28.1. Quy ước và ranh giới dữ liệu

Ba ca **A, B, C hoàn toàn độc lập**. Các số liệu, account IDs, operation IDs, schema versions, thời điểm và kết quả store/backend **chỉ là giả định học tập**. Không cộng outbox rows hoặc số notes từ Ca A sang B/C. Nếu một tình huống không nói server đã ACK, **không tự suy có ACK**. Không có user data thực trong bài.

**Các quy tắc được cung cấp:**
1. Mỗi SaveRevision là một **transaction local** gồm conditional update note theo expectedRevision và insert outbox event.
2. Nếu bất kỳ statement trong transaction thất bại, **toàn transaction rollback**.
3. Operation ID có unique constraint ở database và là idempotency key trên server.
4. State **SavedLocally/OutboxPending** chỉ chứng minh local commit; **Synced** yêu cầu ACK của đúng revision/event.
5. DB migration giữ note IDs/account owners/titles/revisions; field cũ không có thời điểm thì default **0 = unknown**, không bịa ngày.
6. Các fixture migration dùng **một database riêng cho mỗi đường thử**, tuyệt đối không cộng số records giữa chúng.
7. Foreign key luôn được test với enforcement phù hợp trên mỗi connection/engine.
8. Product policy: **P0 mất note, mất owner, rò tenant hoặc hủy database không được duyệt → NO-GO**.
9. Khi server commit nhưng response bị mất, client retry **cùng operationId**, không tạo request ID mới.
10. Mọi test case ban đầu là **NOT_RUN** cho tới khi thực thi; phần đáp án là suy luận từ dữ kiện đề.

### 28.2. Ca A — một rollback, một commit, một stale writer

DB v3 (giả định dùng đúng SQLite transaction API) ban đầu có:

| Bảng | Record | Owner | Giá trị |
|---|---|---|---|
| **notes** | N-102 | USER-A | revision=3, title “Bản gốc” |
| **notes** | N-103 | USER-A | revision=1, title “Ảnh nhiệt” |
| **outbox** | UP-102-3 | USER-A | N-102 revision=3, Pending |
| **outbox** | UP-103-1 | USER-A | N-103 revision=1, Pending |

Thực hiện lần lượt các thao tác **trên cùng DB**:
1. **S1:** Save N-102 với expectedRevision=3, title “Lần đo 4”, operationId **UP-103-1**. Update note tạm thành revision 4, nhưng insert outbox trùng primary key đang tồn tại; transaction **throw và rollback**.
2. **S2:** Retry Save N-102 với expectedRevision=3, title “Lần đo 4”, operationId **UP-102-4** mới; mọi statement và commit **thành công**.
3. **S3:** Một stale writer khác thử N-102 expectedRevision=3, title “Ghi đè sai”, operationId **UP-STALE**; conditional update affectedRows=0 → **RevisionConflict và rollback**, không insert outbox.
4. Đóng file-backed DB và mở lại thành công. Không có worker hoặc server ACK xảy ra trong Ca A.

**Câu hỏi Ca A:**
1. Sau S1, revision/title của N-102 là gì?
2. Sau cả ba thao tác và reopen, N-102 có revision/title gì?
3. Có bao nhiêu note rows và outbox rows tồn tại?
4. Có bao nhiêu **outbox rows mới** so với ban đầu? Operation ID nào?
5. Có bao nhiêu transaction Save commit thành công và bao nhiêu rollback?
6. UP-103-1 có bị ghi đè/xóa vì S1 thất bại không?
7. Có được báo N-102 đã Synced không, vì sao?
8. Nếu S1/S2 được chạy bằng mock DAO không có unique constraint, bài test sẽ thiếu chứng cứ gì?

### 28.3. Ca B — ba fixture độc lập nâng schema

Release mới cần schema **v3**. Có ba file fixture riêng biệt:

| Fixture | Version ban đầu | Nội dung trước mở | Đường chạy cần test |
|---|---:|---|---|
| **DB-OLD-1** | **v1** | **7 notes** (USER-A: 4, USER-B: 3), chưa có updated_at_utc_ms, chưa có outbox | **v1→v2→v3** |
| **DB-OLD-2** | **v2** | **5 notes**, đã có updated_at_utc_ms chính xác, chưa có outbox | **v2→v3** |
| **DB-NEW-3** | **v3** | **11 notes**, **2 outbox PENDING** | **v3→v3 reopen** |

Quy tắc migration:
- **v1→v2:** thêm updated_at_utc_ms, giá trị default **0** cho mỗi note cũ; 0 nghĩa “unknown”.
- **v2→v3:** thêm bảng outbox và index, không tự tạo event cho notes cũ.
- Migration không xóa/sửa note ID, owner, title, revision hoặc timestamp đã tồn tại ở v2/v3.
- DB-OLD-1 có cùng noteId **N-102** ở USER-A và USER-B nhưng composite key owner khác nhau. Đây là dữ liệu **hợp lệ**.
- Không có error/invalid fixture trong ba đường thử, và cả ba **mở thành công** theo giả định đề.

**Câu hỏi Ca B:**
1. Có bao nhiêu **required source-version paths** cần kiểm?
2. DB-OLD-1 chạy bao nhiêu migration edges, DB-OLD-2 bao nhiêu, DB-NEW-3 bao nhiêu?
3. Sau mở v3, mỗi database có bao nhiêu note rows và outbox rows?
4. Với 7 notes DB-OLD-1, updated_at_utc_ms bằng bao nhiêu và có nghĩa gì?
5. 5 timestamps đúng của DB-OLD-2 có được đổi sang current time không?
6. Hai N-102 khác owner có được gộp thành một row không?
7. Nếu migration DB-OLD-1 bị FAIL mất dữ liệu nhưng DB-OLD-2 và DB-NEW-3 PASS, release GO hay NO-GO?
8. Một fresh-install v3 PASS có đủ thay v1→v3 migration test không?
9. Nếu chỉ query user_version=3 sau nâng cấp, còn thiếu những nhóm assertion nào?

### 28.4. Ca C — server commit một lần, ACK của revision cũ đến muộn

Ca này độc lập A/B. USER-A có N-102 revision **4** đã local commit, outbox **UP-102-4 Pending**. Server chưa ghi mutation revision 4 tại T0.

~~~text
T0  Local DB:
    N-102 revision 4
    UP-102-4 PENDING
    (one outbox row)

T1  Worker gửi UP-102-4 đến server.
    Server xác minh USER-A/ORG-1 rồi commit revision 4
    đúng một lần, nhưng HTTP ACK bị mất.

T2  Worker retry lần thứ 1 cùng UP-102-4.
    Server nhận duplicate, trả prior result;
    response lại bị mất.

T3  User lưu N-102 revision 5 thành công trong một
    transaction local mới, outbox UP-102-5 PENDING.
    Chưa gửi UP-102-5 lên server.

T4  Worker retry lần thứ 2 cùng UP-102-4.
    Server thấy duplicate và trả ACK thành công.
    Local DB đánh dấu UP-102-4 ACKNOWLEDGED.
    UP-102-5 vẫn PENDING.

T5  App close/reopen local DB. Không có ACK nào khác.
~~~

**Câu hỏi Ca C:**
1. Có bao nhiêu lần gửi HTTP của UP-102-4 (tính cả lần đầu)?
2. Server có bao nhiêu **unique business commits** từ UP-102-4?
3. Sau T5, local có bao nhiêu outbox rows, với trạng thái từng row?
4. Current local revision của N-102 là bao nhiêu? Server revision theo đề là bao nhiêu?
5. Có được hiển thị toàn N-102 là Synced ở revision 5 không?
6. Nếu client tạo operationId khác ở T2/T4, có thể xảy ra điều gì?
7. Nếu người dùng logout A và login B trước T4, worker có được dùng token B tiếp tục UP-102-4 không?
8. Cần những integration tests nào ở local DB và backend để xác minh tính idempotent?

### 28.5. Đầu ra thực hành cần nộp

Ngoài trả lời ba ca độc lập, hãy nộp:
1. Data invariant table cho notes/outbox/attachment/owner.
2. Kotlin Room schema/DAO và repository withTransaction tương tự mục 7–8.
3. Một rollback integration test dùng real constraint collision.
4. Một optimistic concurrency test có barrier và expected affectedRows.
5. Một file-backed close/reopen test thực, không in-memory.
6. Một bảng migration fixture v1/v2/v3 có expected counts/values.
7. Mẫu MigrationTestHelper hoặc harness theo Room version đang dùng.
8. Một SwiftData ModelContext test in-memory và một file-backed reopen test.
9. Một Core Data test child/parent context persistence hoặc rollback phù hợp.
10. Kiểm SQLITE foreign_key_check/integrity_check khi API/engine cho phép.
11. Mô tả failure injection sau update trước outbox insert.
12. Mô hình local SavedLocally/OutboxPending/ServerAcknowledged/Synced.
13. Một server API idempotency test với cùng operationId retry.
14. Một account switch test: outbox A không dùng token B.
15. Một release NO-GO decision khi migration phá note.
16. Chọn **ít nhất 12 ca** từ ma trận 60 ở mục 27, có Expected/Observed/evidence.
17. Giải thích vì sao mock DAO/pass không thay SQLite real test.
18. Giải thích vì sao DB transaction không bao trùm tệp attachment ngoài DB.
19. Kế hoạch backup/encryption migration nếu product áp dụng.
20. Checklist phát hành có ít nhất 10 release gates P0/P1.

### 28.6. Giới hạn của đề

Không tự thêm note, outbox hoặc server ACK ngoài timeline đã cho. **Ca A là local transaction/reopen**, **Ca B là ba database riêng** và **Ca C là một local DB + server idempotency timeline**. Các phép tính phải giữ đúng đơn vị và stage; không cộng 7+5+11 notes rồi nói một database có 23 notes.

## 29. Đáp án tự đối chiếu: đúng commit, đúng migration, đúng ACK

### 29.1. Ca A: transaction rollback bảo vệ revision 3

**Sau S1:** UPDATE đã chạy nhưng INSERT outbox bị trùng UP-103-1; transaction rollback toàn bộ. N-102 **vẫn revision 3**, title **“Bản gốc”**. UP-103-1 cũ vẫn tồn tại nguyên vẹn; transaction không được thay/consume nó.

**Sau S2:** UPDATE đúng expectedRevision=3 và INSERT UP-102-4 đều commit; N-102 thành **revision 4**, title **“Lần đo 4”**. Outbox thêm **một** row UP-102-4.

**Sau S3:** stale writer expectedRevision=3 gặp DB revision=4 → affectedRows=0, throw RevisionConflict và không insert UP-STALE. Sau close/reopen, note/outbox giữ dữ liệu đã commit ở S2.

| Chỉ tiêu | Kết quả Ca A |
|---|---:|
| Notes ban đầu | **2** |
| Outbox ban đầu | **2** |
| Save transactions thử | **3** |
| Committed Save transactions | **1** (S2) |
| Rolled-back Save transactions | **2** (S1, S3) |
| Notes sau reopen | **2** |
| Outbox sau reopen | **3** |
| Outbox rows mới | **1**, UP-102-4 |
| Revision N-102 sau reopen | **4** |
| Revision N-103 sau reopen | **1** |
| Synced events mới | **0** |

Nếu unit fake DAO không enforce **unique operationId**, S1 có thể trông thành công và che bug; nếu transaction wrapper giả không rollback, note có thể lên revision 4 dù outbox fail. Cần **SQLite/Room real engine** và assert state sau lỗi.

### 29.2. Ca B: ba đường kiểm độc lập, không cộng rows

| Fixture | Path | Số migration edges | Notes sau open v3 | Outbox sau open v3 | Kết quả field thời gian |
|---|---|---:|---:|---:|---|
| **DB-OLD-1** | v1→v2→v3 | **2** | **7** | **0** | 7 rows updated_at=0 (unknown) |
| **DB-OLD-2** | v2→v3 | **1** | **5** | **0** | 5 timestamps giữ nguyên |
| **DB-NEW-3** | v3→v3 | **0** | **11** | **2** Pending | Timestamps/records giữ nguyên |

**Có 3 required source-version paths**, tương ứng ba source schemas v1, v2, v3. Nếu xét **tổng số edges được thi hành trên ba test runs**, đó là 2 + 1 + 0 = **3**, nhưng **không phải một migration chain đơn cho một DB**.

**DB-OLD-1** chứa hai note ID N-102 thuộc A và B: cả hai phải giữ **tách theo composite owner**, không gộp và không gán nhầm owner. **0 timestamp** được hiểu là “không biết thời điểm”, không phải “được tạo lúc 1970” trong business UI. Đối với **DB-OLD-2**, migration v2→v3 không được cập nhật timestamps thành current time.

Nếu v1→v3 giả định FAIL làm mất dữ liệu, **NO-GO** theo P0 policy, dù hai fixture khác PASS. Fresh v3 open PASS chỉ chứng minh path **v3→v3**, không thay path nâng v1/v2.

**Chỉ kiểm user_version=3 là thiếu**:
- row count, stable IDs, title/revision;
- account/tenant mapping;
- typed timestamps và defaults;
- relationship/index/FK/NOT NULL checks;
- outbox rows pending được giữ đúng;
- Unicode/large data preservation;
- reopen idempotence và non-destructive failure.

### 29.3. Ca C: client gửi ba lần, server commit một lần

**HTTP attempts cho UP-102-4:** T1 lần đầu, T2 retry 1, T4 retry 2 → **3 lần gửi**. Server thực hiện **một** unique business commit ở T1; T2/T4 là duplicate đã được idempotency nhận biết, không tạo mutation mới.

Sau T5:
- local N-102 **revision 5**;
- server N-102 theo dữ kiện **revision 4**;
- local **UP-102-4 ACKNOWLEDGED**;
- local **UP-102-5 PENDING**;
- **2 outbox rows**;
- không có server ACK cho revision 5.

| Chỉ tiêu | Kết quả Ca C |
|---|---:|
| HTTP attempts UP-102-4 | **3** |
| Unique server commits UP-102-4 | **1** |
| Local outbox row count | **2** |
| Acknowledged outbox rows | **1** |
| Pending outbox rows | **1** |
| Local note revision | **5** |
| Server note revision | **4** |
| Note revision 5 Synced? | **Không** |

**Không được** hiển thị toàn note là Synced chỉ vì ACK của UP-102-4 đến, bởi UP-102-5 mới chưa upload. Nếu client tạo ID khác ở T2/T4, server có thể coi đó là operations mới và duplicate business changes. Nếu A logout và B login, worker phải **pause/quarantine/chờ A reauth** theo policy, không gửi outbox A bằng token B.

Test cần kiểm:
1. Local DB transactional update, outbox counts và revision-scoped ACK reducer.
2. API idempotency trên server (same operationId → một mutation).
3. Client timeout/retry giữ operation ID.
4. Account ownership khi login switch.
5. Durable DB reopen sau ACK/kill process.

### 29.4. Tóm tắt ba ca

~~~text
CA A — Transactions:
  Start: 2 notes, 2 outbox, N-102 revision 3.
  S1 collision -> rollback, revision still 3.
  S2 success   -> revision 4, +1 outbox.
  S3 stale     -> rollback.
  End: 2 notes, 3 outbox, 1 committed / 2 rolled back.
  No server ACK -> no new Synced.

CA B — Migration paths (three separate files):
  V1: 7 notes -> V3: 7 notes, 0 outbox, timestamps 0.
  V2: 5 notes -> V3: 5 notes, 0 outbox, times preserved.
  V3: 11 notes, 2 outbox -> same after reopen.
  Required source paths = 3, migration edges = 2/1/0.
  P0 loss on any required path -> NO-GO.

CA C — Retry:
  T1/T2/T4 = 3 HTTP attempts for SAME operation ID.
  Server commits once.
  Local revision 5, server revision 4.
  Outbox: 1 ACK + 1 Pending = 2.
  Revision 5 is NOT Synced.
~~~

### 29.5. Thang đánh giá

| Nhóm | Tỷ lệ | Đạt khi |
|---|---:|---|
| Transaction semantics và row counts | 25% | Ca A đúng rollback/commit và 2/3 rows |
| Migration paths/data integrity | 25% | Ca B đúng 3 paths, 2/1/0 edges và 7/5/11 |
| Outbox/server ACK idempotency | 20% | Ca C đúng 3 attempts, 1 commit, rev5 Pending |
| Native Android/iOS test architecture | 15% | Room và SwiftData/Core Data không bị đánh đồng |
| Security/offline/recovery evidence | 10% | Account isolation, no destructive fallback |
| Report clarity và nguồn test | 5% | Expected/Observed khác fixture conclusions |

Tổng **100%**. Không đạt nếu **cộng rows từ ba fixtures độc lập**, coi local commit là server Synced, bỏ migration v1 hoặc coi “test nhận exception” là chứng cứ rollback mà không query database sau lỗi.

## 30. Những anti-pattern cần tránh

1. **Chỉ mock DAO/repository rồi tuyên bố đã kiểm database**, không chạy SQL engine thật.
2. **Coi compile Room/SwiftData/Core Data thành công là migration pass**, không mở file cũ.
3. **Chỉ assert Save không throw**, không query lại rows và outbox.
4. **Chỉ assert exception xảy ra**, không kiểm rollback của update đã thực hiện trước đó.
5. **Đặt note và outbox ở hai giao dịch riêng**, tạo khoảng trống mất sự kiện sync.
6. **Gọi HTTP API trong SQLite transaction** và cho rằng đã tạo distributed atomicity.
7. **Gắn Synced ngay sau local DB commit**, không chờ server ACK.
8. **Tạo operation ID mới mỗi retry**, mất idempotency.
9. **Gộp ACK cũ cho revision 4 vào trạng thái revision 5**, báo đã đồng bộ sai.
10. **Không kiểm owner trong outbox**, để worker của A dùng token B.
11. **Query note theo noteId trần**, không có account/tenant scope.
12. **Coi foreign key là backend authorization**, bỏ object-level ACL.
13. **Tắt PRAGMA foreign_keys khi test rồi nói orphan constraint PASS**.
14. **Chỉ kiểm primary key constraint trong fake repository**, che SQLite behavior.
15. **Dùng OnConflictStrategy.REPLACE để né uniqueness lỗi**, có thể thay/xóa dữ liệu ngoài ý muốn.
16. **Đọc hai contexts/instances khác nhau rồi suy giống transaction boundary**, không hiểu isolation.
17. **Không dùng conditional revision update**, làm mất dữ liệu khi hai writers race.
18. **Chỉ sleep ngẫu nhiên để test concurrency**, không kiểm lịch interleaving.
19. **Coi SQLite_BUSY/LOCKED là Save success**, không đọc commit outcome.
20. **Không giới hạn transaction duration**, giữ write lock trong khi upload.
21. **Coi Room in-memory test chứng minh process restart**, dù dữ liệu mất khi process kết thúc.
22. **Coi SwiftData in-memory ModelContainer chứng minh disk migration**, chưa có file.
23. **Đọc lại object trong cùng context rồi gọi dữ liệu durable**, chưa save/reopen.
24. **Coi Core Data child context save là persistent store commit**, quên parent context.
25. **Truyền NSManagedObject/SwiftData @Model mutable qua task tùy ý**, bỏ concurrency isolation.
26. **Bỏ qua legacy schema fixture**, chỉ tạo database version hiện tại từ đầu.
27. **Tự viết file schema cũ không khớp release thật**, migration test xanh giả.
28. **Không lưu Room exported schemas/SwiftData model versions**, thiếu nguồn kiểm đúng.
29. **Chỉ test migration v2→v3**, bỏ người dùng đang ở v1.
30. **Chỉ assert user_version tăng**, không kiểm row IDs, owners, timestamps và indexes.
31. **Dùng fallbackToDestructiveMigration để release app ghi chú offline**, xóa dữ liệu không được duyệt.
32. **Coi auto migration đủ cho chuyển đổi semantic values**, như epoch seconds→milliseconds.
33. **Backfill updatedAt bằng now() khi không có dữ kiện**, bịa lịch sử người dùng.
34. **Thêm tenantId bằng account đang login hiện tại**, gán nhầm dữ liệu cũ.
35. **Silent DELETE duplicated rows trong migration**, làm mất business records.
36. **Coi downgrade luôn tương thích**, không test binary cũ mở schema mới.
37. **Xóa database vì một lần open fail**, không backup/diagnosis/recovery.
38. **Không kiểm WAL/SHM khi copy test DB**, lấy snapshot không nhất quán.
39. **Xóa file WAL khi DB còn mở**, gây rủi ro hỏng dữ liệu.
40. **Coi raw SQLite DB checksum thay đổi là data loss**, không so canonical business records.
41. **Ghi attachment metadata commit trước khi file bytes sẵn**, báo SavedLocally giả.
42. **Coi DB transaction tự rollback file copy/rename**, bỏ reconciliation.
43. **Không test full disk/permission denied/kill during migration**, chỉ happy path.
44. **Không phân biệt debug và release encryption/backup policy**, che key availability errors.
45. **Dùng customer database thật làm CI fixture**, lộ dữ liệu nhạy cảm.
46. **Log raw access token/attachment bytes trong failure trace**, gây security incident.
47. **Một test flaky P0 chỉ cần rerun PASS rồi bỏ qua**, che race mất ghi chú.
48. **Cộng row counts của các fixture độc lập**, báo kết quả migration sai.
49. **Dùng tỷ lệ coverage cao để bù một P0 data-loss failure**, phá release gate.
50. **Đánh dấu test NOT_RUN thành PASS vì sample code “trông đúng”**, không có execution evidence.

## 31. Checklist xây dựng và phát hành integration tests

### 31.1. Xác định phạm vi và contract

- [ ] Chỉ rõ entities, owner keys, relationships, revisions, states và constraints.
- [ ] Có invariants cho atomic note + outbox và account isolation.
- [ ] Phân biệt SavedLocally, OutboxPending, ServerAcknowledged, Synced.
- [ ] Liệt kê versions đã phát hành và supported upgrade graph.
- [ ] Có source-of-truth fixture/schema cho mỗi old version.
- [ ] Định nghĩa lỗi dữ liệu cũ và approved backfill/quarantine policy.
- [ ] Có transaction rollback criteria và commit readback.
- [ ] Có handling khi server ACK mất hoặc duplicate.
- [ ] Định nghĩa file staging và DB metadata consistency/reconciliation.
- [ ] Phân quyền P0/P1 theo impact mất dữ liệu, sai tenant và outage.

### 31.2. Android Room/SQLite

- [ ] Room entities/DAO/TypeConverters được test qua real SQLite engine.
- [ ] Note PK/account scope và outbox operationId UNIQUE có test duplicate.
- [ ] FK enforcement được xác nhận đúng connection/ORM behavior.
- [ ] DAO conditional revision update có affectedRows assertions.
- [ ] withTransaction/@Transaction gói đúng các DAO operations.
- [ ] Exception giữa update và outbox insert rollback toàn bộ.
- [ ] Có test concurrency hai writers expectedRevision giống nhau.
- [ ] In-memory tests không được dùng để claim persistence sau process death.
- [ ] File-backed close/reopen data test dùng test-only path.
- [ ] Có tests WAL/snapshot/locking trên profile phù hợp.
- [ ] Room exported schemas/JSON được lưu và versioned đúng policy.
- [ ] Mọi Migration cạnh và multi-hop supported được đăng ký.
- [ ] MigrationTestHelper/real fixture validate schema và row preservation.
- [ ] Không bật destructive fallback ngoài approved use case rõ.
- [ ] Index/query plan/performance budget được kiểm với data size đại diện.
- [ ] Full disk, kill, service restart và device class tests có evidence.
- [ ] WorkManager/worker đọc pending outbox sau restart, không giả enqueue đồng nghĩa sync.

### 31.3. iOS SwiftData/Core Data/SQLite

- [ ] SwiftData @Model schema/ModelContext fetch/save được test đúng actor.
- [ ] Có SwiftData in-memory smoke và file-backed reopen test riêng.
- [ ] VersionedSchema/SchemaMigrationPlan được test với historical model/store.
- [ ] Migration lightweight/custom giữ IDs, typed values, owner, relationships.
- [ ] Không coi @Model object còn trong context là persisted sau save thất bại.
- [ ] Core Data NSInMemoryStoreType và NSSQLiteStoreType được phân biệt scope.
- [ ] NSPersistentContainer loadPersistentStores đã completed trước test assertions.
- [ ] Child/parent context save propagation được test nếu sản phẩm sử dụng.
- [ ] perform/performAndWait và merge policy test theo context confinement.
- [ ] NSManagedObject relationship/delete rules đúng business policy.
- [ ] Core Data model v1/v2→current file migration được kiểm data preservation.
- [ ] SQLite wrapper transaction/fault injection có rollback/readback thực.
- [ ] File protection/Keychain, backup/restore và account scope được kiểm.
- [ ] App termination/background execution không tạo partial writes.
- [ ] SwiftData/Core Data internals không bị giả ổn định như public SQL schema.

### 31.4. Offline/backend và bảo mật

- [ ] Local note+outbox commit trước khi worker upload.
- [ ] Outbox records có operationId, account owner, note revision.
- [ ] Server kiểm auth/tenant ACL ở mọi mutation.
- [ ] Retry giữ operationId, server idempotency chống duplicate.
- [ ] Client ACK reducer gắn đúng operation/revision, không last-event-wins.
- [ ] Callback/worker account A không dùng token account B.
- [ ] Old account data không hiển thị sau switch, kể cả cache/observers.
- [ ] File staging/quarantine/reconcile xử lý process death.
- [ ] Bản ghi lỗi DB không được hiện SavedLocally giả.
- [ ] Backup/encryption migration có key/retention/recovery policy.
- [ ] Không log dữ liệu khách hàng, access token, private file bytes.
- [ ] Stale server authorization không được vượt bằng local cache.
- [ ] Test fixture có Unicode/RTL, large data, duplicate/orphan legacy values.
- [ ] Có quyền phục hồi/repair khi không thể migrate old DB.

### 31.5. CI, QA evidence và release gates

- [ ] Test file path/schema fixture version và expected rows được ghi rõ.
- [ ] Mỗi test có build hash, ORM/SQLite version, OS và data setup.
- [ ] Test outcomes là PASS/FAIL/BLOCKED/NOT_RUN/FLAKY/N/A theo nghĩa thật.
- [ ] Có unit, in-memory integration, file-backed, migration và process-restart layers.
- [ ] Có CI gate mỗi khi schema/mapping/TypeConverter thay đổi.
- [ ] Có golden fixtures từ ít nhất mọi version được hỗ trợ migrate.
- [ ] Có data preservation và owner scope readback chứ không chỉ version check.
- [ ] Có injection tests cho rollback, disk full, kill, HTTP timeout và duplicate ACK.
- [ ] Test retries không nhân bản mutation hoặc outbox rows.
- [ ] Test reports và logs đã redacted, không chạm production DB.
- [ ] P0 flaky/fail được điều tra, không chỉ rerun PASS.
- [ ] **Chặn release** nếu mất ghi chú/attachment/outbox pending trên migration.
- [ ] **Chặn release** nếu transaction trả SavedLocally nhưng chỉ commit một nửa.
- [ ] **Chặn release** nếu USER-B đọc/ghi được data USER-A.
- [ ] **Chặn release** nếu worker USER-A dùng token USER-B.
- [ ] **Chặn release** nếu destructive reset có thể xóa offline unsynced data trái policy.
- [ ] **Chặn release** nếu supported old-version migration P0 FAIL/NOT_RUN/BLOCKED.
- [ ] **Chặn release** nếu server ACK cũ làm revision mới Synced giả.
- [ ] **Chặn release** nếu encryption/key migration làm mất quyền mở data.
- [ ] **Chặn release** nếu chưa có recovery path cho migration fail dữ liệu quan trọng.

### 31.6. Báo cáo mẫu trước release

~~~text
Release candidate: RC-7
Schema target    : v3
Supported sources: v1, v2, v3
Android          : Room in-memory / file-backed / migration
iOS              : SwiftData or Core Data actual store paths
Backend          : API idempotency/tenant ACL test environment
Required P0      : atomicity, old-schema migration,
                   privacy, offline pending recovery
Test outcomes    : [fill actual PASS/FAIL/BLOCKED/NOT_RUN]
Evidence         : [redacted row comparisons and logs]
GO/NO-GO         : [decision with owners and reason]
~~~

Không tự điền PASS chỉ vì bài hướng dẫn có sample code. **STEP kiểm thử thực tế** cần chạy đúng build/device/store và ghi observed; tài liệu này là kiến thức thiết kế test, không phải execution log.

## 32. Tài liệu chính thức và cách đối chiếu SDK

Các đường dẫn dưới đây là nguồn đối chiếu API, transaction semantics và migration testing. Đây **không phải bằng chứng** code trong bài đã chạy thành công trên bản build cụ thể. Tùy AndroidX Room, SQLite, SwiftData, Core Data, iOS/Xcode và version của hệ điều hành, signatures, behavior và tính năng hỗ trợ có thể khác; cần kiểm **dependency và deployment target thật**.

### 32.1. Android Room và AndroidX Testing

- [Save data in a local database using Room — Android Developers](https://developer.android.com/training/data-storage/room)
- [Test and debug your database — Android Developers](https://developer.android.com/training/data-storage/room/testing-db)
- [Migrate your Room database — Android Developers](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Define and test automatic migrations — Android Developers](https://developer.android.com/training/data-storage/room/migrating-db-versions#automigrations)
- [Room migrations reference](https://developer.android.com/reference/androidx/room/migration/Migration)
- [MigrationTestHelper reference](https://developer.android.com/reference/androidx/room/testing/MigrationTestHelper)
- [RoomDatabase reference](https://developer.android.com/reference/androidx/room/RoomDatabase)
- [RoomDatabase.withTransaction](https://developer.android.com/reference/kotlin/androidx/room/package-summary#withTransaction(androidx.room.RoomDatabase,kotlin.coroutines.SuspendFunction1))
- [Room release notes](https://developer.android.com/jetpack/androidx/releases/room)
- [WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android app data storage overview](https://developer.android.com/training/data-storage)

### 32.2. SQLite engine semantics

- [SQLite transactions](https://www.sqlite.org/lang_transaction.html)
- [SQLite foreign key support](https://www.sqlite.org/foreignkeys.html)
- [SQLite PRAGMA reference](https://www.sqlite.org/pragma.html)
- [SQLite Write-Ahead Logging](https://www.sqlite.org/wal.html)
- [SQLite isolation in SQLite](https://www.sqlite.org/isolation.html)
- [SQLite conflict resolution](https://www.sqlite.org/lang_conflict.html)
- [SQLite ON CONFLICT UPSERT syntax](https://www.sqlite.org/lang_upsert.html)
- [SQLite query planner overview](https://www.sqlite.org/queryplanner.html)
- [SQLite EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html)
- [SQLite backup API](https://www.sqlite.org/backup.html)
- [SQLite atomic commit](https://www.sqlite.org/atomiccommit.html)

### 32.3. Apple SwiftData, Core Data và dữ liệu bảo vệ

- [SwiftData framework — Apple Developer](https://developer.apple.com/documentation/swiftdata)
- [ModelContainer — SwiftData](https://developer.apple.com/documentation/swiftdata/modelcontainer)
- [ModelContext — SwiftData](https://developer.apple.com/documentation/swiftdata/modelcontext)
- [VersionedSchema — SwiftData](https://developer.apple.com/documentation/swiftdata/versionedschema)
- [SchemaMigrationPlan — SwiftData](https://developer.apple.com/documentation/swiftdata/schemamigrationplan)
- [Core Data framework — Apple Developer](https://developer.apple.com/documentation/coredata)
- [NSPersistentContainer](https://developer.apple.com/documentation/coredata/nspersistentcontainer)
- [NSPersistentStoreDescription](https://developer.apple.com/documentation/coredata/nspersistentstoredescription)
- [NSManagedObjectContext](https://developer.apple.com/documentation/coredata/nsmanagedobjectcontext)
- [Core Data model versioning and data migration](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/CoreDataVersioning/Articles/Introduction.html)
- [Core Data concurrency](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/CoreData/Concurrency.html)
- [Apple Platform Security](https://support.apple.com/guide/security/welcome/web)
- [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain-services)

### 32.4. Security, offline correctness và API boundaries

- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/)
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/)
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
- [Android security best practices](https://developer.android.com/privacy-and-security/security-best-practices)
- [Android Keystore system](https://developer.android.com/privacy-and-security/keystore)
- [Apple application security](https://developer.apple.com/documentation/security)

### 32.5. Quy trình khi thư viện hoặc schema thay đổi

1. So **Android Room/SQLite version** với driver API và MigrationTestHelper signature thực; không copy một snippet Room 2.x sang Room phiên bản khác nếu compiler thay đổi.
2. Kiểm exported schemas/Room build plugin và migration registration của **tất cả supported old versions**.
3. Kiểm SQLite FK enforcement, WAL/journal mode, query plan và transaction semantics theo database đang được dùng.
4. So **SwiftData deployment target, VersionedSchema/SchemaMigrationPlan** và model evolution API với Xcode release hiện tại.
5. Với Core Data, xác nhận managed object model versions, mapping policy, persistent store type và save/merge behavior thật.
6. Chạy các test dùng **old fixture từ release thật**, bao gồm Unicode, nhiều owner và pending outbox, không chỉ fresh database.
7. Kiểm commit, rollback, process death, storage full và backup/restore trên các thiết bị đại diện.
8. Kiểm encryption/key availability/retention trước khi lưu dữ liệu khách hàng.
9. Rà API idempotency và tenant ACL khi outbox schema/operation IDs thay đổi.
10. Lưu report Expected/Observed/evidence/known limitations và quyết định GO/NO-GO theo release policy.

### 32.6. Mười câu hỏi tự kiểm trước release

1. **Nếu insert outbox fail, note revision có rollback không?** Phải có test với lỗi thật và DB readback.
2. **Room in-memory test có chứng minh dữ liệu sống qua process death không?** Không; dùng file-backed/device test.
3. **Core Data child save có luôn là disk commit không?** Không; phụ thuộc context topology.
4. **SwiftData ModelContext fetch thấy object có là durable proof không?** Không nếu chưa save/reopen theo store contract.
5. **Đã tăng schema version thì migration đúng không?** Không; phải kiểm dữ liệu và constraints.
6. **Một DB v1 có được update thẳng lên v3 khi app cũ bỏ qua v2 không?** Có thể khi có migration path đúng; cần test.
7. **Một unsupported downgrade có được xóa DB để app mở không?** Không nếu product còn unsynced dữ liệu quan trọng mà chưa có approved recovery.
8. **Local commit có nghĩa server đã đồng bộ không?** Không; phải có ACK đúng event/revision.
9. **Dùng token B để upload outbox A nhưng server từ chối có coi toàn luồng đúng không?** Không; worker ownership đã sai và có risk leak.
10. **60 ca trong ma trận đồng nghĩa đã PASS 60 test không?** Không; cần thực thi và ghi observed.

**Kết luận:** Integration test cho **database, transaction và migration** phải kiểm **bằng chứng trạng thái thật** trên Android/iOS, không chỉ behavior của mock hoặc sự xuất hiện của một object trong bộ nhớ. Room, SwiftData, Core Data và SQLite có API khác nhau, nhưng cùng cần chứng minh **row ownership đúng, constraints có hiệu lực, local Save nguyên tử, dữ liệu bền sau reopen, migration bảo toàn dữ liệu từ mọi version được hỗ trợ và outbox có thể retry đúng operation ID**. Khi lỗi, hệ thống phải **rollback hoặc phục hồi có kiểm soát**, không báo SavedLocally/Synced giả, không xóa dữ liệu offline để né migration và không đưa tài liệu của USER-A sang USER-B. Đây là ranh giới cốt lõi để ứng dụng di động đáng tin cậy khi mất mạng, đổi phiên bản và chạy trên thiết bị thực.
