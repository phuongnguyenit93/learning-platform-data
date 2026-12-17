# Thiết kế database cục bộ cùng migration qua nhiều phiên bản

Ứng dụng di động thường sống lâu hơn một lần cài đặt. Người dùng có thể bỏ qua nhiều bản phát hành, lưu hàng nghìn ghi chú offline, cập nhật ứng dụng sau nhiều tháng và vẫn mong dữ liệu cũ được giữ nguyên. Vì vậy thiết kế database cục bộ không dừng ở việc tạo bảng đầu tiên: nhóm phải định nghĩa schema version, migration path, data backfill, transaction, recovery, compatibility và kiểm thử nâng cấp từ những phiên bản thực tế.

Dự án thực hành này xây dựng database cho FieldLog — ứng dụng ghi nhận công việc hiện trường có note, attachment và đồng bộ offline. Người học thiết kế schema từ v1 đến v4, triển khai migration liên tiếp, bảo toàn dữ liệu và kiểm thử các đường nâng cấp khác nhau trên Android/iOS.

Bài thuộc chương **Dự án thực hành** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng. Đề bài trực tiếp là **“Thiết kế database cục bộ cùng migration qua nhiều phiên bản”**.

> **Nguyên tắc dự án:** schema version là hợp đồng dữ liệu; migration phải có thứ tự, transaction và test fixtures; dữ liệu cũ phải được giữ hoặc chuyển đổi theo policy rõ; không coi rollback app version là đồng nghĩa rollback database; chỉ phát hành khi mọi upgrade path được hỗ trợ đã có evidence.

Tên bảng, IDs, dữ liệu và account trong bài là fixture tổng hợp. SQL/Kotlin/Swift snippets minh họa thiết kế, chưa được build hoặc chạy trong repository này. SPECIAL_NOTE được Prime truyền rỗng.

## 1. Mục tiêu học tập

Sau dự án, người học có thể:

1. Chuyển yêu cầu offline-first thành relational schema.
2. Xác định primary key, foreign key, unique/check constraints và indexes.
3. Thiết kế schema version v1–v4 có migration path rõ.
4. Viết migration additive và migration cần backfill/rebuild.
5. Bảo toàn note, attachment metadata, outbox và account scope.
6. Phân biệt schema migration với data migration và file migration.
7. Dùng Room Migration trên Android.
8. Dùng Core Data/SwiftData versioning và migration trên iOS.
9. Xử lý transaction, foreign keys, indexes và SQLite PRAGMA.
10. Kiểm thử upgrade từ mọi phiên bản được hỗ trợ.
11. Thiết kế backup/recovery, crash safety và app downgrade policy.
12. Chuẩn bị release gate và telemetry cho migration production.

## 2. Project brief: FieldLog Local Database

### 2.1. Bối cảnh

FieldLog là ứng dụng cho nhân viên hiện trường. Người dùng tạo note, thêm ảnh, đánh dấu trạng thái và đồng bộ với server. Mạng có thể mất trong thời gian dài. Local database là nguồn dữ liệu để UI đọc và cập nhật; outbox giữ những mutation cần gửi sau.

Database được phát hành theo nhiều phiên bản app. Một thiết bị có thể đang ở schema cũ và nâng cấp thẳng lên bản mới sau khi bỏ qua một hoặc nhiều release.

### 2.2. Vai trò dữ liệu

| Entity | Vai trò |
|---|---|
| Note | Nội dung công việc hiện trường |
| Attachment | Metadata và liên kết file ảnh |
| OutboxOperation | Mutation chờ gửi/đang retry |
| Account scope | Cô lập dữ liệu local theo người dùng |
| Sync cursor | Vị trí delta sync do server cấp |

File ảnh được lưu trong app sandbox; database chỉ lưu metadata và relative file key. Không lưu raw access token trong database.

### 2.3. Yêu cầu nghiệp vụ

- Tạo/sửa/xóa note offline.
- Mỗi note thuộc một account.
- Note có title, body, status, timestamps và revision.
- Attachment liên kết với note và có upload state.
- Xóa offline tạo tombstone.
- Outbox giữ operation ID/idempotency key ổn định qua retry.
- Sync cursor chỉ advance sau khi page đã commit local.
- App restart không làm mất dữ liệu đã commit.
- Migration không xóa note/attachment/outbox hợp lệ.
- Account cũ không bị tự động gán sang account mới khi nâng cấp.

### 2.4. Non-functional requirements

- Không mất dữ liệu khi migration fail.
- Migration hoàn tất trước khi app đọc schema mới.
- Transaction atomic ở mức migration step.
- Index hỗ trợ query list theo account/status/update time.
- File migration có reconciliation vì filesystem không cùng transaction với SQLite.
- Migration phải chạy được trên các phiên bản OS/database engine được hỗ trợ.
- Có backup/recovery policy trước destructive migration.

### 2.5. Ngoài phạm vi

- Cloud database/server schema migration.
- Realtime collaboration.
- End-to-end encrypted database engine.
- Media transcoding pipeline.
- Multi-tenant organization admin.

Không mở rộng scope trước khi schema v1–v4 và migration tests hoàn tất.

## 3. Quyết định kiến trúc database

### 3.1. Local relational database

Database quan hệ phù hợp với note, attachment metadata, outbox và foreign key constraints. SQLite là lựa chọn phổ biến trên thiết bị di động. Android có thể dùng Room làm abstraction trên SQLite; iOS có thể dùng Core Data/SQLite hoặc SwiftData tùy deployment target và nhu cầu migration. Cả hai platform cần giữ cùng business semantics, không bắt buộc dùng cùng ORM.

### 3.2. Domain model không phụ thuộc ORM

Domain layer nên định nghĩa Note, Attachment và OutboxOperation bằng model độc lập. Room entities, Core Data NSManagedObject hoặc SwiftData @Model là persistence representations. Mapper chuyển đổi giữa persistence và domain.

### 3.3. Chọn Room trên Android

Room cung cấp compile-time query validation, DAO, entities và versioned migrations. Database version phải tăng khi schema thay đổi. Migration object mô tả từng bước từ version cũ sang mới; destructive fallback chỉ được dùng khi dữ liệu thực sự có thể xóa theo product policy, không dùng mặc định cho app offline-first.

### 3.4. Chọn Core Data hoặc SwiftData trên iOS

Core Data hỗ trợ model versioning, lightweight migration và custom migration. SwiftData có VersionedSchema và SchemaMigrationPlan cho các version schema. Chọn một persistence stack cho app; không trộn hai ORM cùng quản lý một database nếu không có kiến trúc rõ. Nếu deployment target cần hỗ trợ không phù hợp SwiftData, Core Data/SQLite adapter có thể là lựa chọn.

### 3.5. Shared contract, native migration

Business contract có thể giống nhau: note fields và status semantics, attachment ownership, outbox operation lifecycle, account isolation và migration acceptance/invariants.

Nhưng migration scripts/ORM model declarations có thể khác Android/iOS. Chạy cùng data fixtures và assertions ở hai platform để chứng minh kết quả tương đương.

### 3.6. Version policy

- Mỗi schema version có một định nghĩa bất biến.
- Mỗi migration có source version và target version rõ.
- Upgrade chain đi theo thứ tự liên tiếp.
- Không chỉnh sửa migration đã phát hành; tạo migration mới.
- App mới có thể hỗ trợ upgrade từ một tập phiên bản cũ được công bố.
- Downgrade app cần policy riêng; không giả migration ngược tự động.

## 4. Schema roadmap v1–v4

### 4.1. Tổng quan phiên bản

| Version | Thay đổi | Lý do |
|---|---|---|
| v1 | Bảng notes cơ bản | MVP tạo và đọc note |
| v2 | Thêm priority, bảng attachments | Ưu tiên và ảnh minh chứng |
| v3 | Account scope, server revision, tombstone, outbox | Offline sync và account isolation |
| v4 | Upload metadata, tags và index mới | Upload retry và phân loại note |

### 4.2. Quy ước dữ liệu

- IDs dùng UUID string dạng canonical.
- Timestamps lưu UTC epoch milliseconds (INTEGER).
- Status dùng stable enum code, không lưu localized label.
- Size lưu byte (INTEGER).
- Booleans lưu INTEGER 0/1 trong SQLite.
- Nullable chỉ dùng khi trạng thái “chưa có” là hợp lệ.
- Default value phải có ý nghĩa cho record cũ.

### 4.3. Schema v1

```sql
CREATE TABLE notes (
    id TEXT NOT NULL PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL
        CHECK (status IN ('OPEN', 'IN_PROGRESS', 'DONE')),
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);

CREATE INDEX notes_updated_at_idx
    ON notes(updated_at DESC);
```

V1 chỉ chứa note. Không có account scope hoặc attachment table. Khi migration lên v3, các record cũ phải được đặt vào legacy local scope thay vì tự gán cho account đang đăng nhập.

### 4.4. Schema v2

```sql
ALTER TABLE notes
    ADD COLUMN priority INTEGER NOT NULL DEFAULT 0;

CREATE TABLE attachments (
    id TEXT NOT NULL PRIMARY KEY,
    note_id TEXT NOT NULL,
    local_path TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL,
    FOREIGN KEY(note_id) REFERENCES notes(id)
        ON DELETE CASCADE
);

CREATE INDEX attachments_note_id_idx
    ON attachments(note_id);
```

Priority mặc định 0 cho note cũ. Attachment table bắt đầu rỗng; migration không tự tạo file ảnh. Foreign key phải được bật và kiểm tra trong runtime connection.

### 4.5. Schema v3

```sql
ALTER TABLE notes
    ADD COLUMN account_id TEXT NOT NULL DEFAULT 'legacy-local';
ALTER TABLE notes
    ADD COLUMN server_revision INTEGER;
ALTER TABLE notes
    ADD COLUMN deleted_at INTEGER;

CREATE INDEX notes_account_updated_idx
    ON notes(account_id, updated_at DESC);

CREATE TABLE outbox_operations (
    id TEXT NOT NULL PRIMARY KEY,
    account_id TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    operation_type TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at INTEGER,
    state TEXT NOT NULL
);

CREATE INDEX outbox_ready_idx
    ON outbox_operations(state, next_attempt_at, created_at);
```

legacy-local là namespace cô lập cho dữ liệu chưa có account mapping. Không tự gán note cũ vào account đầu tiên đăng nhập vì điều đó có thể làm lộ dữ liệu hoặc chuyển nhầm ownership. Product cần flow claim/import dữ liệu legacy có xác nhận rõ.

### 4.6. Schema v4

```sql
ALTER TABLE attachments
    ADD COLUMN content_hash TEXT;
ALTER TABLE attachments
    ADD COLUMN upload_state TEXT NOT NULL DEFAULT 'LOCAL_ONLY';

CREATE TABLE tags (
    id TEXT NOT NULL PRIMARY KEY,
    name TEXT NOT NULL,
    normalized_name TEXT NOT NULL UNIQUE
);

CREATE TABLE note_tag_links (
    note_id TEXT NOT NULL,
    tag_id TEXT NOT NULL,
    PRIMARY KEY(note_id, tag_id),
    FOREIGN KEY(note_id) REFERENCES notes(id)
        ON DELETE CASCADE,
    FOREIGN KEY(tag_id) REFERENCES tags(id)
        ON DELETE CASCADE
);

CREATE INDEX note_tag_links_tag_idx
    ON note_tag_links(tag_id);
```

V4 bổ sung hash/upload state và tags. Attachment cũ nhận LOCAL_ONLY để có thể upload sau. Tags và links bắt đầu rỗng; migration không suy diễn tags từ note body.

### 4.7. Schema version table

Room/Core Data/SwiftData quản lý schema version theo cơ chế riêng. Nếu dùng SQLite thuần, có thể dùng PRAGMA user_version hoặc metadata table, nhưng phải chọn một nguồn version authority duy nhất. Không để app code ghi version number trước khi transaction migration commit thành công.

## 5. Migration plan qua nhiều phiên bản

### 5.1. Upgrade graph

```mermaid
flowchart LR
  V1["Schema v1<br/>notes"]
  V2["Schema v2<br/>priority + attachments"]
  V3["Schema v3<br/>account + outbox"]
  V4["Schema v4<br/>upload metadata + tags"]
  V1 -->|"M1_2"| V2
  V2 -->|"M2_3"| V3
  V3 -->|"M3_4"| V4
```

Nếu thiết bị đang ở v1 và cập nhật thẳng lên app v4, migration runner phải chạy M1_2, M2_3 rồi M3_4 theo thứ tự. Không viết logic chỉ giả định user luôn cài từng bản app liên tiếp.

### 5.2. Migration 1 → 2

Thay đổi:

- Thêm priority với default 0.
- Tạo attachments.
- Tạo index theo note_id.

Invariant sau migration:

- Số note không đổi.
- Title/body/status/timestamps giữ nguyên.
- Priority của record cũ bằng 0.
- Attachment table rỗng.
- Index tồn tại.

### 5.3. Migration 2 → 3

Thay đổi:

- Thêm account_id với legacy-local.
- Thêm server_revision và deleted_at nullable.
- Tạo outbox và index.

Invariant:

- Note cũ giữ nguyên dữ liệu.
- Mọi note cũ nằm trong legacy-local scope.
- Không tự tạo outbox operation giả.
- Server revision/deleted_at của note cũ là null.
- Không có account mới nào nhìn thấy dữ liệu legacy trước khi claim flow xác nhận.

### 5.4. Migration 3 → 4

Thay đổi:

- Thêm content_hash nullable.
- Thêm upload_state default LOCAL_ONLY.
- Tạo tags và note_tag_links.

Invariant:

- Attachment cũ có upload_state LOCAL_ONLY.
- content_hash null cho file chưa được hash.
- Tags/link table rỗng.
- Note, attachment, outbox và account ownership không đổi.

### 5.5. Skip-version upgrade

Với database v1 nâng thẳng lên app v4:

1. Kiểm schema version hiện tại.
2. Chạy migration 1→2.
3. Xác nhận migration step commit.
4. Chạy migration 2→3.
5. Xác nhận account legacy scope.
6. Chạy migration 3→4.
7. Kiểm schema v4 và invariants.
8. Chỉ sau đó mới mở repository dùng schema v4.

Không chạy nhiều migration trong một chuỗi không có transaction/recovery boundary rõ.

### 5.6. Fresh install

Fresh install tạo trực tiếp schema mới nhất v4. Không cần tạo v1 rồi migrate qua các phiên bản nếu framework cho phép create current schema. Nhưng test migration chain vẫn cần fixture của v1/v2/v3.

### 5.7. Migration registry bất biến

Mỗi migration ID cần:

- Source version.
- Target version.
- SQL/model change.
- Data transform.
- Postconditions.
- Test fixture.
- Owner/release version.

Không chỉnh sửa migration đã phát hành để “sửa lại lịch sử”. Nếu logic cũ sai, thêm migration mới khắc phục từ version hiện tại.

## 6. Transaction, foreign keys và data safety

### 6.1. Atomic migration

Migration step nên chạy trong transaction nếu database engine/ORM hỗ trợ. Nếu một statement fail, transaction rollback để app không mở database ở trạng thái nửa schema. Một số thao tác SQLite/DDL có semantics riêng theo engine/version; xác minh transaction behavior trên driver thực tế.

### 6.2. Foreign key enforcement

SQLite foreign key constraints cần được bật trên connection theo cấu hình driver. Sau migration chạy foreign_key_check hoặc cơ chế tương đương trong test/debug. Không chỉ khai báo REFERENCES rồi giả định mọi connection đều enforce.

### 6.3. Referential integrity

- Attachment phải trỏ tới note tồn tại.
- NoteTagLink phải trỏ tới note và tag tồn tại.
- Outbox aggregate ID phải trỏ tới domain aggregate hoặc tombstone hợp lệ.
- Delete policy phải thống nhất với pending outbox.
- File deletion không tự động theo DB cascade nếu cần upload/recovery.

### 6.4. Default values

Default là quyết định nghiệp vụ cho record cũ. Priority = 0 và upload_state = LOCAL_ONLY có semantics rõ. Không đặt default tùy tiện như DONE hoặc SYNCED chỉ để migration pass.

### 6.5. Nullability

Nullable phù hợp khi chưa có server revision/hash/deleted timestamp. Nếu field bắt buộc sau migration, phải có backfill xác định trước khi áp NOT NULL constraint. Không backfill bằng empty string nếu empty không có ý nghĩa hợp lệ.

### 6.6. Indexes

Tạo index theo query patterns thực tế:

- Notes theo account + updated_at.
- Attachments theo note_id.
- Outbox theo state + next_attempt_at + created_at.
- Note tags theo tag_id.

Index tăng write/storage cost. Dùng EXPLAIN QUERY PLAN và dữ liệu gần production để xác nhận query. Không tạo index cho mọi column.

### 6.7. Destructive migration

Không dùng destructive migration trong app có offline data trừ khi product chấp nhận mất dữ liệu và có backup/recovery rõ. Room fallbackToDestructiveMigration hoặc drop/recreate schema có thể xóa local notes/outbox. Đây không phải cách sửa migration thiếu.

## 7. Migration trên Android với Room

### 7.1. Entity version mới nhất

Room entities mô tả schema hiện tại; database version trong @Database phải khớp schema target:

```kotlin
@Entity(
    tableName = "notes",
    indices = [
        Index(value = ["updated_at"]),
        Index(value = ["account_id", "updated_at"])
    ]
)
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,
    val status: String,
    @ColumnInfo(name = "created_at") val createdAt: Long,
    @ColumnInfo(name = "updated_at") val updatedAt: Long,
    val priority: Int = 0,
    @ColumnInfo(name = "account_id") val accountId: String,
    @ColumnInfo(name = "server_revision") val serverRevision: Long?,
    @ColumnInfo(name = "deleted_at") val deletedAt: Long?
)
```

Entity snippet chỉ minh họa fields; cần khai báo default values, foreign keys, indices, attachment/outbox/tag entities và schema annotations khớp chính xác SQL. Room schema export là evidence để review migration.

### 7.2. Migration 1 → 2

```kotlin
val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE notes " +
            "ADD COLUMN priority INTEGER NOT NULL DEFAULT 0"
        )
        db.execSQL(
            """
            CREATE TABLE IF NOT EXISTS attachments (
                id TEXT NOT NULL PRIMARY KEY,
                note_id TEXT NOT NULL,
                local_path TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL,
                FOREIGN KEY(note_id) REFERENCES notes(id)
                    ON DELETE CASCADE
            )
            """.trimIndent()
        )
        db.execSQL(
            "CREATE INDEX IF NOT EXISTS attachments_note_id_idx " +
            "ON attachments(note_id)"
        )
    }
}
```

Ví dụ cần khớp schema export Room. Migration SQL phải được kiểm tra bằng MigrationTestHelper; CREATE TABLE IF NOT EXISTS không thay thế validation schema vì có thể che một table đã tồn tại nhưng sai cấu trúc.

### 7.3. Migration 2 → 3

```kotlin
val MIGRATION_2_3 = object : Migration(2, 3) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE notes ADD COLUMN " +
            "account_id TEXT NOT NULL DEFAULT 'legacy-local'"
        )
        db.execSQL(
            "ALTER TABLE notes ADD COLUMN server_revision INTEGER"
        )
        db.execSQL(
            "ALTER TABLE notes ADD COLUMN deleted_at INTEGER"
        )
        db.execSQL(
            "CREATE INDEX notes_account_updated_idx " +
            "ON notes(account_id, updated_at DESC)"
        )
        db.execSQL(
            """
            CREATE TABLE outbox_operations (
                id TEXT NOT NULL PRIMARY KEY,
                account_id TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                operation_type TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                attempt_count INTEGER NOT NULL DEFAULT 0,
                next_attempt_at INTEGER,
                state TEXT NOT NULL,
                UNIQUE(idempotency_key)
            )
            """.trimIndent()
        )
        db.execSQL(
            "CREATE INDEX outbox_ready_idx ON " +
            "outbox_operations(state, next_attempt_at, created_at)"
        )
    }
}
```

Đây là migration minh họa; Room schema validation có thể yêu cầu index/unique constraint được khai báo đúng trong entity annotations. Test từ exported v2 schema là bắt buộc.

### 7.4. Migration 3 → 4

```kotlin
val MIGRATION_3_4 = object : Migration(3, 4) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE attachments ADD COLUMN content_hash TEXT"
        )
        db.execSQL(
            "ALTER TABLE attachments ADD COLUMN " +
            "upload_state TEXT NOT NULL DEFAULT 'LOCAL_ONLY'"
        )
        db.execSQL(
            """
            CREATE TABLE tags (
                id TEXT NOT NULL PRIMARY KEY,
                name TEXT NOT NULL,
                normalized_name TEXT NOT NULL,
                UNIQUE(normalized_name)
            )
            """.trimIndent()
        )
        db.execSQL(
            """
            CREATE TABLE note_tag_links (
                note_id TEXT NOT NULL,
                tag_id TEXT NOT NULL,
                PRIMARY KEY(note_id, tag_id),
                FOREIGN KEY(note_id) REFERENCES notes(id)
                    ON DELETE CASCADE,
                FOREIGN KEY(tag_id) REFERENCES tags(id)
                    ON DELETE CASCADE
            )
            """.trimIndent()
        )
        db.execSQL(
            "CREATE INDEX note_tag_links_tag_idx " +
            "ON note_tag_links(tag_id)"
        )
    }
}
```

### 7.5. Đăng ký migration

```kotlin
Room.databaseBuilder(
    context,
    FieldLogDatabase::class.java,
    "fieldlog.db"
)
    .addMigrations(
        MIGRATION_1_2,
        MIGRATION_2_3,
        MIGRATION_3_4
    )
    .build()
```

Đăng ký đủ chain cho mọi source version được hỗ trợ. Không thêm destructive fallback chỉ để tránh crash khi thiếu migration; build/release phải fail hoặc migration phải được triển khai trước.

### 7.6. Export schema

Bật Room schema export và commit JSON schema snapshots theo version. Dùng snapshots làm fixture/review artifacts; không sửa file export thủ công để làm test pass. Migration test phải tạo database theo schema cũ thực tế.

### 7.7. MigrationTestHelper

Dùng Room testing support để tạo database version cũ, insert fixture, đóng database, mở bằng current database builder và assert data/schema. Kiểm tất cả columns, indices, foreign keys và defaults. Chạy test cho từng migration edge và các skip-version path.

## 8. Migration trên iOS với Core Data hoặc SwiftData

### 8.1. Chọn một persistence stack

**Core Data** phù hợp khi cần deployment target rộng, model versioning trưởng thành và migration control chi tiết. **SwiftData** phù hợp với app mới trên OS target tương thích và tích hợp SwiftUI. Nếu dùng SQLite trực tiếp, team tự chịu trách nhiệm schema version, SQL migrations, concurrency và recovery.

Không để Core Data và SwiftData cùng ghi một file store. Không dùng migration tự động mà không kiểm dữ liệu thực tế.

### 8.2. Core Data model versions

Tạo model versions riêng:

- FieldLog v1: Note entity.
- FieldLog v2: priority và Attachment entity/relationship.
- FieldLog v3: accountID, serverRevision, deletedAt và OutboxOperation.
- FieldLog v4: upload metadata, Tag và NoteTag relationship.

Chọn current model version trong model bundle. Giữ model cũ trong .xcdatamodeld; không sửa trực tiếp model đã phát hành rồi kỳ vọng Core Data hiểu đó là version cũ.

### 8.3. Lightweight migration

Core Data có thể suy luận một số thay đổi đơn giản như thêm attribute optional/default hoặc relationship phù hợp. Bật automatic/inferred migration theo cấu hình persistent store khi schema change thực sự được hỗ trợ. Kiểm fixture database cũ để chứng minh inference đúng; không suy ra mọi migration additive đều tự động an toàn.

### 8.4. Custom migration

Dùng mapping model/NSMigrationManager hoặc custom migration policy khi cần:

- Transform status/enum values.
- Split/merge entities.
- Recompute normalized fields.
- Reconcile relationship.
- Backfill dữ liệu từ nhiều thuộc tính.

Custom migration cần test từ từng source model version và giữ invariant. Không gọi network hoặc phụ thuộc login state trong migration.

### 8.5. SwiftData VersionedSchema

SwiftData hỗ trợ versioned schema và migration plan. Ví dụ khái niệm:

```swift
enum FieldLogSchemaV1: VersionedSchema {
    static var versionIdentifier =
        Schema.Version(1, 0, 0)
    static var models: [any PersistentModel.Type] {
        [NoteRecord.self]
    }
}

enum FieldLogSchemaV2: VersionedSchema {
    static var versionIdentifier =
        Schema.Version(2, 0, 0)
    static var models: [any PersistentModel.Type] {
        [NoteRecord.self, AttachmentRecord.self]
    }
}
```

Đây là ví dụ cấu trúc, không phải schema đầy đủ của project. Mỗi version phải có model type versioned riêng; không reuse một mutable @Model class rồi thay đổi nó qua thời gian và kỳ vọng migration engine tái tạo schema lịch sử.

### 8.6. SwiftData migration plan

Migration plan mô tả schema versions và stages:

```swift
enum FieldLogMigrationPlan: SchemaMigrationPlan {
    static var schemas: [any VersionedSchema.Type] {
        [
            FieldLogSchemaV1.self,
            FieldLogSchemaV2.self
            // Add V3 and V4 schemas in the real project.
        ]
    }

    static var stages: [MigrationStage] {
        [
            .lightweight(
                fromVersion: FieldLogSchemaV1.self,
                toVersion: FieldLogSchemaV2.self
            )
        ]
    }
}
```

Đoạn code chỉ minh họa cách khai báo stage. Project cần thêm V3/V4 và custom stages nếu transformation không thể suy luận. Kiểm API signature theo deployment target/Xcode version đang dùng.

### 8.7. Core Data/SwiftData invariants

- Note IDs không đổi.
- Account scope không bị gán sai.
- Attachment relationships còn hợp lệ.
- Outbox operation/idempotency keys không đổi.
- Optional fields/default values đúng.
- Deleted/tombstone state được giữ.
- Tag relationships không duplicate.
- Fetch predicates và indexes phù hợp.

### 8.8. File store và external binary data

Nếu Core Data/SwiftData lưu external binary storage hoặc file URL references, migration phải kiểm file thật còn tồn tại và mapping không trỏ tới sandbox path cũ. Không assume database migration tự di chuyển file ngoài database.

## 9. Data migration, backfill và normalization

### 9.1. Schema migration khác data migration

Schema migration thay đổi cấu trúc bảng/model. Data migration chuyển đổi giá trị hoặc relationships trong các record đã có. Một release có thể cần cả hai. Ví dụ thêm cột upload_state là schema change; xác định state ban đầu LOCAL_ONLY cho mọi attachment cũ là data backfill.

### 9.2. Backfill phải deterministic

Một backfill cần:

- Input fields xác định.
- Transformation rule rõ.
- Output có thể kiểm.
- Idempotency hoặc chạy trong transaction.
- Không phụ thuộc network/current account.
- Có strategy với invalid/unknown values.

Không dùng wall clock hiện tại làm timestamp của toàn bộ record cũ nếu không có requirement.

### 9.3. Unknown enum values

Nếu status cũ có value ngoài OPEN/IN_PROGRESS/DONE, migration phải có policy:

- Map sang UNKNOWN/NEEDS_REVIEW nếu schema hỗ trợ.
- Giữ raw legacy value trong column riêng.
- Ghi migration issue để user/admin xử lý.

Không âm thầm map mọi giá trị lạ thành DONE hoặc xóa record.

### 9.4. Normalization

Nếu v4 cần normalized_name cho tag, backfill bằng normalization rule được version hóa. Xác định Unicode normalization, case folding và locale independence. Unique constraint có thể phát hiện tag trùng sau normalization; migration phải merge/link hoặc báo lỗi theo policy, không drop dữ liệu tùy tiện.

### 9.5. Batching large migrations

Với database lớn, một transaction migration quá dài có thể block launch hoặc tăng risk. Cân nhắc expand-and-contract:

1. Thêm field/table mới.
2. App đọc cả cũ và mới trong giai đoạn tương thích nếu cần.
3. Backfill theo batch có checkpoint.
4. Validate counts/checksums.
5. Chuyển read/write sang schema mới.
6. Chỉ drop legacy fields trong release sau khi không còn consumer.

Đừng mở database cho code mới khi backfill bắt buộc chưa hoàn tất. Có trạng thái migration-in-progress rõ và recovery.

### 9.6. Idempotent backfill

Backfill có thể dùng marker/checkpoint hoặc điều kiện chỉ cập nhật rows chưa được chuyển. Nếu process crash giữa chừng, lần chạy sau không tạo duplicate records hoặc thay đổi kết quả đã đúng.

### 9.7. Large table/index creation

Index build có thể tốn thời gian. Đo trên data volume gần production; kiểm lock/contention. Nếu migration cần nhiều phút, cân nhắc staged migration và progress UX thay vì để launch treo không giải thích.

## 10. Filesystem migration và attachment integrity

### 10.1. Database và file không có transaction chung

SQLite transaction không bao gồm file copy/move. Vì vậy migration attachment path phải dùng protocol riêng:

- Tạo staging copy.
- Validate file size/type/checksum.
- Commit metadata/path mapping.
- Promote file.
- Persist completion marker.
- Cleanup staging/orphan files sau xác minh.

### 10.2. Path strategy

Database nên lưu opaque asset ID hoặc relative path dưới app-owned root, không lưu absolute sandbox path lâu dài nếu path có thể đổi sau restore/container migration. Resolver xây path từ trusted root và validate traversal.

### 10.3. Checksum và file integrity

Hash có thể dùng để phát hiện corruption/duplicate. V4 thêm content_hash nullable; backfill hash có thể tốn CPU/I/O nên cân nhắc chạy theo batch hoặc lazy compute, không block launch nếu không cần.

### 10.4. Missing/orphan files

Sau migration:

- DB row có file thiếu → mark recoverable missing state.
- File có DB row không tồn tại → orphan; cleanup theo retention policy.
- Upload đang active → không xóa file.
- Account scope không khớp → inaccessible, không attach sang account khác.

### 10.5. Backup and restore

Kiểm backup/restore có bao gồm database và attachments tương ứng không. Nếu database backup mà file không có, attachment metadata phải thể hiện missing/re-downloadable. Nếu file restore mà DB không có row, reconciliation xử lý orphan. Không assume backup engine giữ nguyên atomic pair.

## 11. Crash safety, recovery và downgrade policy

### 11.1. Migration crash

Test process bị kill:

- Trước khi migration bắt đầu.
- Giữa các statements trong transaction.
- Sau migration commit nhưng trước app initialization.
- Giữa backfill batches.
- Sau file copy nhưng trước DB metadata commit.

Sau restart, migration engine phải xác định version thực tế và tiếp tục an toàn hoặc fail có recovery path. Không ghi version mới trước khi schema/data đã sẵn sàng.

### 11.2. Migration lock

Chỉ một migration runner được phép nâng schema. Không mở nhiều database handles/processes cùng migrate. Nếu app extension/background worker cũng mở database, phối hợp initialization và migration gate trước khi cho chúng truy cập.

### 11.3. Backup trước destructive transform

Với migration rebuild/drop column hoặc data transform khó đảo ngược, xác định backup/snapshot strategy. Backup phải nằm trong protected storage và có retention/cleanup policy. Không tạo bản copy database đang ghi mà không dùng SQLite backup-safe mechanism hoặc quiesce writes.

### 11.4. App downgrade

Một app version cũ có thể không hiểu schema mới. Policy có thể:

- Chặn downgrade nếu database đã nâng version.
- Giữ backward-compatible schema trong release window.
- Có export/restore path rõ ràng.

Không tự chạy migration ngược vì data mới có thể không biểu diễn được trong schema cũ. Store rollback app binary không tự rollback local database.

### 11.5. Recovery mode

Nếu migration thất bại:

- Không xóa database tự động.
- Giữ bản gốc/backup nếu policy có.
- Ghi diagnostic code và schema version.
- Chặn repository dùng schema không hợp lệ.
- Cung cấp recovery/support flow.
- Không gửi dữ liệu local ra server khi schema chưa được xác minh.

### 11.6. Corrupt database

Phân biệt migration failure với corruption. Có thể integrity check, backup restore hoặc export recoverable rows tùy engine. Không tự drop database khi gặp lỗi open. Mọi data-loss action cần policy/consent và telemetry không chứa nội dung riêng tư.

## 12. Kiểm thử migration

### 12.1. Migration test khác CRUD test

CRUD test kiểm schema hiện tại. Migration test tạo database từ schema cũ có dữ liệu thực tế, chạy upgrade, rồi kiểm schema mới và dữ liệu sau transform. Chỉ test create-current-schema không chứng minh thiết bị cũ upgrade an toàn.

### 12.2. Golden database fixtures

Lưu fixtures:

```text
Tests/
  Fixtures/
    database-v1.db
    database-v2.db
    database-v3.db
  Expected/
    v1-to-v4-notes.json
    v1-to-v4-attachments.json
    v3-to-v4-outbox.json
```

Fixtures phải được tạo từ schema đã phát hành hoặc SQL snapshot có version control. Ghi checksum, source app/schema version và synthetic data description. Không chứa production/user data.

### 12.3. Test từng migration edge

Chạy riêng v1→v2, v2→v3 và v3→v4. Mỗi test assert schema, row counts, defaults, relationships, indexes, foreign keys và sample values.

### 12.4. Test skip-version path

Chạy v1→v4, v2→v4 và v3→v4. Xác minh migration runner tự thực hiện toàn bộ edge còn thiếu. Nếu một source version không được hỗ trợ, app phải fail có recovery/upgrade policy rõ thay vì mở database sai schema.

### 12.5. Test fresh install

Tạo database mới nhất v4 và kiểm schema, indexes/constraints, tables rỗng theo mong đợi, foreign keys active và version marker đúng.

### 12.6. Test data preservation

Chụp snapshot logic trước migration: IDs, titles, body, statuses, timestamps, attachments, outbox, account scopes. Sau migration so sánh các invariant. Không chỉ so row count; row count giống nhau vẫn có thể dữ liệu bị đổi sai.

### 12.7. Test backfill

Kiểm legacy account scope, priority default, attachment upload_state default, null hash/revision, tag normalization/unique behavior và invalid legacy enum values.

### 12.8. Test foreign keys

Kiểm orphan attachment/link không thể tạo, cascade delete theo policy và foreign_key_check không trả violations. Nếu engine/ORM quản lý cascade khác nhau, test cả database-level và application-level behavior.

### 12.9. Test transaction rollback

Inject failure ở giữa migration. Sau failure, database phải ở source schema/version hợp lệ hoặc recovery state đã document; không ở trạng thái nửa migration. Chạy lại migration và xác minh hoàn tất an toàn.

### 12.10. Test process death

Dùng instrumentation/process kill hoặc test harness thích hợp để dừng app giữa migration/backfill. Sau relaunch, xác minh migration runner phục hồi và không duplicate data.

### 12.11. Test large datasets

Fixture lớn gần mức production: row count lớn, nhiều attachments, outbox backlog và index build. Đo duration, memory, I/O, lock time và startup impact. Test nhỏ không phản ánh migration hàng trăm nghìn records.

### 12.12. Test file/database consistency

Sau migration đối chiếu attachment metadata với filesystem. Test missing file, orphan file, partial copy, duplicate hash và cleanup failure.

## 13. Room migration tests trên Android

### 13.1. MigrationTestHelper

Dùng Room MigrationTestHelper với exported schemas:

```kotlin
helper.createDatabase(TEST_DB, 1).apply {
    execSQL(
        """
        INSERT INTO notes(
            id, title, body, status, created_at, updated_at
        ) VALUES (
            'note-001', 'Legacy note', 'Old body',
            'OPEN', 1000, 2000
        )
        """.trimIndent()
    )
    close()
}

val migrated = helper.runMigrationsAndValidate(
    TEST_DB,
    4,
    true,
    MIGRATION_1_2,
    MIGRATION_2_3,
    MIGRATION_3_4
)
```

Ví dụ rút gọn; API signature/constructor phụ thuộc Room testing version. Test thật cần assert row values/defaults/indices/foreign keys và đóng database sau test.

### 13.2. Test từ mọi version

Tạo test helper nhận source version và migration list phù hợp. Không chỉ test latest-1. Thiết bị có thể ở v1/v2 nếu app đã bị bỏ qua nhiều release.

### 13.3. Schema validation

Room so entity schema với database sau migration. Nếu index/default/foreign key mismatch, migration test phải fail. Không bỏ qua validation vì runtime query có vẻ chạy.

### 13.4. DAO regression

Sau migration, chạy DAO queries: observe notes theo account/status, insert/update/delete note, query attachments theo note, claim outbox ready operations và query tags/links.

Schema đúng nhưng DAO query sai vẫn làm app lỗi sau upgrade.

### 13.5. Android device considerations

Kiểm SQLite version/API levels được support, transaction behavior, low storage và process kill. Test instrumented trên emulator và physical device khi cần; ghi Android API/device identity.

## 14. Core Data/SwiftData migration tests trên iOS

### 14.1. Core Data model fixtures

Tạo store fixtures bằng từng model version hoặc migration test harness. Mở store cũ với current model/migration options và assert entities/attributes/relationships sau migration.

### 14.2. Lightweight migration test

Kiểm migration inferred với fixture v1/v2. Đừng chỉ bật automatic migration rồi kiểm app launch; assert mọi giá trị và relationship cũ được giữ.

### 14.3. Custom mapping tests

Nếu transform status, split entities hoặc backfill account, chạy custom migration trên fixture và assert mapping deterministic. Invalid legacy data cần policy rõ.

### 14.4. SwiftData migration plan tests

Tạo ModelContainer với schema version cũ và migration plan, chạy upgrade tới current schema. Kiểm data, relationship, defaults và query behavior. Test API/OS versions thuộc deployment matrix.

### 14.5. File URL tests

Kiểm file nằm trong app sandbox sau migration, path mapping hợp lệ, file protection phù hợp và app restart vẫn đọc được. Không assume database migration tự move external files.

### 14.6. XCTest simulator/device

Simulator phù hợp với migration schema và phần lớn data logic. Physical device có thể cần để xác minh storage pressure, file protection, background access và restore behavior.

## 15. CI matrix và release gate cho database migration

### 15.1. Android lane

- Compile Room entities/DAOs.
- Run unit/DAO tests.
- Run migration fixture tests từ v1/v2/v3.
- Run instrumented database tests trên API levels hỗ trợ.
- Export schema artifacts.

### 15.2. iOS lane

- Build Core Data/SwiftData model.
- Run migration tests từ mọi model version.
- Run XCTest trên simulator.
- Run disk-backed persistence tests.
- Kiểm file/relationship recovery.

### 15.3. Shared migration invariants

Cả hai platform dùng cùng logical fixtures và expected outputs:

- Note IDs/fields không mất.
- Legacy account scope đúng.
- Attachment metadata đúng.
- Outbox operations không duplicate.
- Tombstone/revision giữ nguyên.
- Tag/link integrity đúng.

Implementation có thể khác; expected domain result phải tương đương.

### 15.4. CI release gate

Không phát hành nếu:

- Có source schema version được hỗ trợ nhưng thiếu migration path.
- Migration test fail trên Android hoặc iOS.
- Foreign key/data integrity fail.
- Test mất dữ liệu hoặc đổi account ownership.
- Migration duration vượt budget đã đặt.
- Recovery/backup policy chưa rõ cho destructive transform.

### 15.5. Versioned artifacts

Lưu Room schema JSON snapshots, Core Data/SwiftData model version metadata, golden database fixtures/checksums, migration test reports, app commit/build/toolchain version và duration/memory metrics.

Không upload database chứa dữ liệu thật. Fixtures phải synthetic và scrubbed.

### 15.6. Upgrade testing trên release candidate

Tạo bản app cũ cài với fixture v1/v2/v3, sau đó cài đè release candidate và mở app. Kiểm startup, migration, note list, attachment preview, outbox state và app restart. Đây là upgrade test end-to-end; migration unit test không thay nó.

## 16. Migration performance và observability

### 16.1. Duration budget

Đặt budget theo kích thước database/thiết bị mục tiêu. Đo p50/p95 migration time trên fixture nhỏ/vừa/lớn. Không dùng máy developer mạnh làm đại diện thiết bị cấu hình thấp.

### 16.2. Progress

Migration nhỏ có thể chạy trong startup gate. Backfill lớn có thể cần progress state, staged migration hoặc background processing sau schema expand. Không để app query field mới trước khi backfill hoàn tất.

### 16.3. Telemetry an toàn

Ghi source/target schema version, app version/platform/OS, migration ID, duration, success/failure category, rows processed (count only) và recovery action.

Không log note title/body, attachment path, account email hoặc database row contents.

### 16.4. Failure classification

Phân biệt unsupported source version, SQL/schema mismatch, constraint violation, disk full/I/O error, corrupt database, file migration failure và timeout/process termination. Mỗi nhóm có recovery/support action khác nhau.

### 16.5. Rollout monitoring

Theo dõi migration success rate theo app version/OS/schema source. Nếu một migration có failure spike, có thể dừng rollout app version mới, nhưng không thể giả định downgrade binary sẽ downgrade database. Cần recovery/compatibility plan.

## 17. Bài thực hành A–L

Các nhánh dưới đây là tình huống độc lập, không cộng dồn dữ kiện. IDs và records là synthetic. Với mỗi nhánh, xác định schema version, migration, data invariants, recovery và tests trước khi đọc phần tự đối chiếu.

### 17.1. Nhánh A — Thêm cột priority

**Đề:** FieldLog v1 có 10.000 notes. V2 thêm priority bắt buộc, giá trị mặc định theo nghiệp vụ là 0.

**Tự đối chiếu:** Add column với NOT NULL và default phù hợp; kiểm tất cả records cũ có priority 0; không rewrite title/body/status/timestamps. Test fixture v1 và schema validation.

### 17.2. Nhánh B — Tạo bảng attachments

**Đề:** V2 thêm attachments nhưng user v1 chưa có ảnh.

**Tự đối chiếu:** Tạo table/index/foreign key; table rỗng sau migration; không tạo dummy attachment. Kiểm foreign key enforcement và cascade policy.

### 17.3. Nhánh C — Thêm account scope cho dữ liệu legacy

**Đề:** V1 không có account_id. User hiện đăng nhập account B nhưng note cũ được tạo trước khi app có authentication.

**Tự đối chiếu:** Không gán note cũ cho account B tự động. Gán legacy-local scope; thiết kế flow claim/import có xác nhận và server authorization riêng.

### 17.4. Nhánh D — Outbox và idempotency

**Đề:** V3 thêm outbox; một số note đã tồn tại offline từ v1/v2.

**Tự đối chiếu:** Không tự tạo operation cho mọi note cũ nếu không có policy sync. Định nghĩa migration/initial sync strategy; operation ID/idempotency key phải ổn định.

### 17.5. Nhánh E — V4 thêm upload_state

**Đề:** Attachments v2 không có upload state. V4 cần retry upload.

**Tự đối chiếu:** Backfill LOCAL_ONLY cho attachment cũ; content_hash có thể null và được compute lazy/batch. Test retry không tạo duplicate upload.

### 17.6. Nhánh F — Tag normalization trùng

**Đề:** V4 chuẩn hóa tag names; dữ liệu cũ có "Safety", "safety" và biến thể Unicode tương đương.

**Tự đối chiếu:** Định nghĩa normalization/case-folding không phụ thuộc locale. Resolve duplicate tags/link relationships trong migration; không xóa tags mà không merge links.

### 17.7. Nhánh G — App bị kill giữa migration

**Đề:** Process bị terminate khi migration 2→3 đang tạo outbox table.

**Tự đối chiếu:** Dùng transaction/engine guarantees. Sau restart, database ở v2 hợp lệ hoặc v3 hoàn chỉnh; không có schema marker v3 với table thiếu. Test kill/reopen.

### 17.8. Nhánh H — File ảnh nằm ngoài database

**Đề:** V2 attachment records lưu absolute sandbox path; V4 cần relative asset key.

**Tự đối chiếu:** Database transaction không cover file move. Dùng staging/copy, validate, update metadata, promote và reconciliation. Test missing/orphan file.

### 17.9. Nhánh I — Room migration thiếu edge

**Đề:** Room có MIGRATION_1_2 và MIGRATION_3_4 nhưng thiếu 2→3. User v1 update lên v4.

**Tự đối chiếu:** Không dùng destructive fallback. Bổ sung edge migration và test skip-version v1→v4; release gate phải phát hiện thiếu path.

### 17.10. Nhánh J — Core Data model đã phát hành bị sửa trực tiếp

**Đề:** Developer sửa model V2 thành schema mới rồi app không nhận diện store của user.

**Tự đối chiếu:** Giữ model version đã phát hành bất biến; tạo model version mới và migration mapping. Test fixture store V2 thật.

### 17.11. Nhánh K — Migration mất nhiều phút

**Đề:** V4 cần hash hàng trăm nghìn ảnh và làm app launch timeout trên thiết bị thấp.

**Tự đối chiếu:** Không hash mọi file trong blocking startup transaction. Dùng expand-and-contract, backfill batch/lazy, checkpoint và progress; chỉ cho feature phụ thuộc hash hoạt động khi backfill xong.

### 17.12. Nhánh L — Downgrade app sau schema v4

**Đề:** User cài app v4 rồi cài lại app v2; database v4 có tags/outbox mới.

**Tự đối chiếu:** App v2 không tự hiểu schema v4. Chọn downgrade policy: block, compatible schema window hoặc export/restore. Không chạy reverse migration mất dữ liệu ngầm.

### 17.13. Phiếu ghi quyết định

```text
STUDY: PRACTICE-PROJECTS-005
SCENARIO: [A-L]
SOURCE SCHEMA:
  [...]
TARGET SCHEMA:
  [...]
SCHEMA CHANGE:
  [...]
DATA BACKFILL:
  [...]
INVARIANTS:
  [...]
TRANSACTION / RECOVERY:
  [...]
ANDROID MIGRATION:
  [...]
IOS MIGRATION:
  [...]
FIXTURE / TEST EVIDENCE:
  [...]
KNOWN LIMITATIONS:
  [...]
```

Một phương án tốt nêu rõ source/target version, transformation, invariants và recovery; không chỉ đưa câu lệnh ALTER TABLE.

## 18. Ma trận 80 ca kiểm thử migration DB

Các mã **DBM-01…DBM-80** là test designs, chưa được thực thi. Trạng thái mặc định là NOT_RUN. Mỗi test cần ghi platform, source/target schema, app build, fixture, expected/observed và evidence. Chỉ đánh PASS khi test chạy thật.

### 18.1. Schema và migration chain (DBM-01…DBM-16)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **DBM-01** | Fresh install v4 | Current schema được tạo đúng | Schema |
| **DBM-02** | v1 → v2 | Priority default 0, attachment table tồn tại | Migration |
| **DBM-03** | v2 → v3 | Account/revision/tombstone/outbox đúng | Migration |
| **DBM-04** | v3 → v4 | Hash/upload state/tags đúng | Migration |
| **DBM-05** | v1 → v4 | Chain chạy đủ 3 edge theo thứ tự | Upgrade |
| **DBM-06** | v2 → v4 | Chain chạy 2→3→4 | Upgrade |
| **DBM-07** | v3 → v4 | Edge migration chạy đúng | Upgrade |
| **DBM-08** | Unsupported source version | Fail có recovery, không mở sai schema | Compatibility |
| **DBM-09** | Migration registry | Mọi source version supported có path | Registry |
| **DBM-10** | Migration đã phát hành bị đổi | CI/review phát hiện snapshot drift | Governance |
| **DBM-11** | Room schema export | Entity schema khớp SQL migration | Android |
| **DBM-12** | Core Data model version | Current model đúng và model cũ còn | iOS |
| **DBM-13** | SwiftData schema plan | Version/stage đầy đủ | iOS |
| **DBM-14** | Version marker update | Chỉ update sau migration commit | Safety |
| **DBM-15** | Foreign keys enabled | Constraint được enforce | Integrity |
| **DBM-16** | Index existence | Indexes/query plan đúng | Performance |

### 18.2. Data preservation và backfill (DBM-17…DBM-32)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **DBM-17** | Legacy note count | Row count giữ nguyên | Preservation |
| **DBM-18** | Note IDs | IDs không đổi | Preservation |
| **DBM-19** | Title/body Unicode | Nội dung giữ nguyên | Preservation |
| **DBM-20** | Status values hợp lệ | Status giữ nguyên | Backfill |
| **DBM-21** | Unknown status value | Policy rõ, không xóa record | Backfill |
| **DBM-22** | Priority default | Note cũ nhận 0 | Default |
| **DBM-23** | Legacy account scope | Note cũ thành legacy-local | Security |
| **DBM-24** | Account B login | Không tự nhận dữ liệu legacy | Isolation |
| **DBM-25** | Server revision | Cột cũ null đúng | Backfill |
| **DBM-26** | Deleted timestamp | Cột cũ null đúng | Backfill |
| **DBM-27** | Attachment upload state | Record cũ LOCAL_ONLY | Backfill |
| **DBM-28** | Attachment content hash | Null cho file chưa hash | Backfill |
| **DBM-29** | Tag normalization duplicate | Merge/link theo policy | Data |
| **DBM-30** | Note-tag relationships | Không orphan/duplicate | Integrity |
| **DBM-31** | Outbox IDs/idempotency | Không duplicate key | Integrity |
| **DBM-32** | Tombstone/revision | Không bị mất qua migration | Preservation |

### 18.3. Transaction, crash và filesystem (DBM-33…DBM-48)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **DBM-33** | SQL statement fail giữa transaction | Rollback source schema | Transaction |
| **DBM-34** | Process kill trước migration | Database vẫn mở được | Recovery |
| **DBM-35** | Process kill giữa migration | Source hoặc target schema hợp lệ | Recovery |
| **DBM-36** | Process kill sau commit | Target schema/version đúng | Recovery |
| **DBM-37** | Backfill crash giữa batch | Resume không duplicate | Recovery |
| **DBM-38** | Hai migration runners | Chỉ một runner có quyền | Concurrency |
| **DBM-39** | Background worker mở DB sớm | Bị chặn đến khi migration xong | Lifecycle |
| **DBM-40** | Disk full | Recovery state rõ, không drop DB | I/O |
| **DBM-41** | DB corruption | Corruption path riêng, không auto-delete | Recovery |
| **DBM-42** | Attachment file missing | Recoverable missing state | Filesystem |
| **DBM-43** | Orphan file | Cleanup theo retention | Filesystem |
| **DBM-44** | Copy file partial | Staging cleanup/retry | Filesystem |
| **DBM-45** | DB metadata commit fail | File không thành orphan vĩnh viễn | Filesystem |
| **DBM-46** | Path traversal input | Resolver reject | Security |
| **DBM-47** | File checksum mismatch | Asset integrity error | Integrity |
| **DBM-48** | Backup database/file mismatch | Reconciliation phát hiện | Backup |

### 18.4. Android/iOS platform migration tests (DBM-49…DBM-64)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **DBM-49** | Room MigrationTestHelper v1→v2 | Schema/data đúng | Android |
| **DBM-50** | Room MigrationTestHelper v1→v4 | Full chain pass | Android |
| **DBM-51** | Room schema validation | Không mismatch | Android |
| **DBM-52** | Room DAO regression | Query/insert/update đúng | Android |
| **DBM-53** | Android low storage migration | Error/recovery an toàn | Android |
| **DBM-54** | Android process death | Upgrade resume/reopen | Android |
| **DBM-55** | Core Data lightweight migration | Fixture giữ data | iOS |
| **DBM-56** | Core Data custom mapping | Transformation đúng | iOS |
| **DBM-57** | SwiftData V1→V2 | Migration stage pass | iOS |
| **DBM-58** | SwiftData V1→V4 | Full plan pass | iOS |
| **DBM-59** | iOS model version history | Model cũ không bị overwrite | iOS |
| **DBM-60** | iOS file URL mapping | File vẫn đọc được | iOS |
| **DBM-61** | iOS app restart sau migration | Store mở đúng | iOS |
| **DBM-62** | iOS device storage pressure | Failure/recovery rõ | iOS |
| **DBM-63** | Shared logical fixture Android/iOS | Expected domain values tương đương | Parity |
| **DBM-64** | Native ORM query regression | Repository contract giữ nguyên | Parity |

### 18.5. Performance, release và governance (DBM-65…DBM-80)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **DBM-65** | Large dataset migration | Duration trong budget | Performance |
| **DBM-66** | Index build | Lock/startup time đo được | Performance |
| **DBM-67** | Batched backfill | Progress/checkpoint đúng | Performance |
| **DBM-68** | Memory pressure | Không OOM trên device target | Performance |
| **DBM-69** | Migration telemetry | Không chứa PII/row content | Privacy |
| **DBM-70** | Migration failure metric | Source/target/error category đủ | Observability |
| **DBM-71** | App downgrade sau v4 | Policy được enforce | Compatibility |
| **DBM-72** | Old app không hiểu new schema | Không mở store sai version | Compatibility |
| **DBM-73** | Release candidate upgrade | Cài đè và migrate thành công | Release |
| **DBM-74** | Fresh install current schema | Không chạy chain cũ không cần thiết | Release |
| **DBM-75** | CI Android lane | Migration suite required | CI |
| **DBM-76** | CI iOS lane | Migration suite required | CI |
| **DBM-77** | Fixture checksum drift | CI/review phát hiện | Governance |
| **DBM-78** | Migration ID/owner missing | Release checklist fail | Governance |
| **DBM-79** | Rollout migration failure spike | Stop/mitigation trigger | Operations |
| **DBM-80** | Final migration sign-off | Evidence và limitations được ghi | Governance |

### 18.6. Mẫu báo cáo test

```text
TEST ID: DBM-xx
SOURCE VERSION: [...]
TARGET VERSION: [...]
PLATFORM / OS / DEVICE: [...]
APP BUILD / ORM / DB ENGINE: [...]
FIXTURE CHECKSUM: [...]
EXPECTED / OBSERVED: [...]
STATUS: PASS / FAIL / NOT_RUN / BLOCKED / N/A
EVIDENCE: [...]
DATA PRESERVATION / LIMITATION: [...]
OWNER: [...]
```

Không đánh PASS cho test design chưa chạy. Simulator/JVM pass không thay physical-device test khi migration phụ thuộc storage pressure, file protection hoặc OS behavior.

## 19. Checklist thiết kế, migration và release

### 19.1. Schema design

- [ ] Domain entities và ownership rõ.
- [ ] Primary/foreign keys ổn định.
- [ ] Nullability/default values có semantics.
- [ ] Enum lưu stable code, không lưu localized label.
- [ ] Timestamps có unit/timezone rõ.
- [ ] Index dựa trên query patterns.
- [ ] Account scope được enforce trong repository.
- [ ] File metadata tách khỏi binary content.
- [ ] Outbox/idempotency/tombstone được thiết kế.
- [ ] Schema version và migration owner được ghi.

### 19.2. Migration implementation

- [ ] Migration graph không thiếu edge.
- [ ] Migration đã phát hành bất biến.
- [ ] Upgrade chain chạy được khi skip nhiều release.
- [ ] Data backfill deterministic/idempotent.
- [ ] Transaction/rollback semantics được kiểm.
- [ ] Foreign key/index/default schema khớp ORM.
- [ ] Legacy data không bị gán nhầm account.
- [ ] File migration có staging/reconciliation.
- [ ] Destructive transform có backup/recovery policy.
- [ ] App downgrade policy được công bố.

### 19.3. Android/iOS

- [ ] Room exported schemas và MigrationTestHelper pass.
- [ ] Core Data model versions/SwiftData migration plan pass.
- [ ] DAO/repository queries chạy sau migration.
- [ ] Shared logical fixtures cho kết quả tương đương.
- [ ] iOS/Android device constraints được kiểm.
- [ ] App extension/background access không mở DB trước migration gate.

### 19.4. Testing/release

- [ ] Fixture v1/v2/v3 có checksum/version.
- [ ] Mỗi migration edge được test.
- [ ] Skip-version paths được test.
- [ ] Fresh install current schema được test.
- [ ] Crash/rollback/large data/file integrity được test.
- [ ] CI có Android và iOS required jobs.
- [ ] Migration duration/memory nằm trong budget.
- [ ] Telemetry không chứa PII.
- [ ] Release candidate upgrade test pass.
- [ ] Recovery/support runbook có owner.

## 20. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ test fresh install | Bỏ sót thiết bị schema cũ | Golden DB fixtures và upgrade tests |
| Chỉ tạo migration từ latest-1 | User bỏ qua nhiều release không nâng cấp được | Test mọi source version supported |
| Sửa migration đã phát hành | History không còn tái lập | Thêm migration mới |
| Dùng destructive fallback để tránh viết migration | Mất offline data/outbox | Implement path và recovery |
| Add NOT NULL không default/backfill | Migration fail trên table có rows | Default hoặc backfill trước |
| Default value không đúng nghiệp vụ | Dữ liệu cũ mang meaning sai | Xác định invariant/default rõ |
| Tự gán legacy rows cho account hiện tại | Data leak/cross-account ownership | Legacy scope và explicit claim |
| Không bật foreign keys | Orphan rows | Enable/check constraints |
| Chỉ kiểm row count | Field values có thể bị đổi/mất | Compare full logical snapshots |
| Không test invalid enum | App crash khi decode | Unknown value policy |
| Hash tất cả file khi startup | Launch chậm/OOM | Batch/lazy backfill |
| Giả filesystem và DB cùng transaction | Orphan/missing attachments | Staging và reconciliation |
| Lưu absolute sandbox paths | Path stale sau restore/move | Opaque IDs/relative paths |
| Advance cursor trước local commit | Mất server changes | Atomic apply/cursor checkpoint |
| Không giữ idempotency key | Duplicate outbox side effects | Persist key qua retry |
| Tạo outbox giả cho mọi note legacy | Upload dữ liệu ngoài ý muốn | Explicit initial sync policy |
| Không kiểm schema export Room | Runtime schema mismatch | MigrationTestHelper/schema snapshots |
| Chỉ bật Core Data inferred migration | Transform phức tạp bị sai | Custom mapping và fixtures |
| Reuse một SwiftData model mutable qua versions | Không tái tạo được history | VersionedSchema model types |
| Không test Core Data relationship | Broken references | Assert relationships/foreign keys |
| Migration runner chạy đồng thời | Lock/race/corruption risk | Single migration gate |
| Background worker mở DB sớm | Query schema cũ trong lúc migrate | Gate all DB consumers |
| Ghi version marker trước commit | App tưởng schema mới dù chưa xong | Update atomically sau success |
| Không test process kill | Nửa migration/recovery fail | Kill/relaunch tests |
| Không có backup trước rebuild | Khó phục hồi data | Snapshot/backup-safe strategy |
| Giả downgrade app tự downgrade DB | Old app đọc schema mới | Downgrade policy rõ |
| Log SQL row values | PII leak | Log migration ID/count/error code |
| Test chỉ trên máy mạnh | Không thấy storage/time pressure | Low-end device/large fixture |
| Bỏ migration telemetry | Không phát hiện release failure | Source/target/version/duration metrics |
| CI skip iOS migration | iOS store có thể hỏng | Required platform jobs |
| Sửa golden fixture không review | Mất regression evidence | Checksum/version/fixture ownership |
| N/A thay cho BLOCKED | Che target chưa kiểm | Trạng thái và approval rõ |

## 21. Milestones, deliverables và rubric

### 21.1. Milestone 0 — Domain và schema design

Deliverables:

- Entity relationship diagram.
- Data dictionary.
- Schema v1–v4 SQL snapshots.
- Query/index rationale.
- Account/file ownership policy.

Exit criteria: reviewer hiểu mọi field, constraint và default.

### 21.2. Milestone 1 — V1 database và repository

Thực hiện note CRUD, repository contract, local persistence và fixture seed. Exit criteria: data tồn tại sau app restart, account scope/ID rules được test.

### 21.3. Milestone 2 — V2 attachments

Thực hiện priority, attachment metadata, foreign keys và file storage. Exit criteria: attachment relationship đúng, file có owner và cleanup.

### 21.4. Milestone 3 — V3 offline sync

Thực hiện account scope, server revision, tombstone và outbox. Exit criteria: legacy data vào legacy-local; outbox idempotent; không cross-account leakage.

### 21.5. Milestone 4 — V4 tags/upload metadata

Thực hiện content hash/upload state/tags/link table và indexes. Exit criteria: backfill defaults và unique normalization behavior được test.

### 21.6. Milestone 5 — Android/iOS migration

Thực hiện Room migrations và Core Data/SwiftData migration plan. Exit criteria: cùng logical fixtures có kết quả tương đương trên hai nền tảng.

### 21.7. Milestone 6 — Reliability/performance

Thực hiện crash injection, large fixtures, process death, backup/recovery, file reconciliation và migration telemetry. Exit criteria: duration/recovery trong budget đã định.

### 21.8. Milestone 7 — Release readiness

Thực hiện CI required checks, upgrade install tests, downgrade policy, support runbook và migration sign-off. Exit criteria: không có source version supported thiếu migration path.

### 21.9. Deliverables

1. ERD và data dictionary.
2. Schema snapshots v1–v4.
3. Android Room entities/DAOs/migrations.
4. iOS Core Data model versions hoặc SwiftData schemas/plan.
5. Migration test fixtures và checksums.
6. MigrationTestHelper/XCTest reports.
7. Data preservation/invariant report.
8. File migration/reconciliation design.
9. CI matrix và artifacts.
10. ADR, risk register và recovery runbook.
11. Demo upgrade từ v1/v2/v3 lên v4.
12. Known limitations và downgrade policy.

Không nộp database chứa dữ liệu người dùng, token, signing secrets hoặc ảnh thật.

### 21.10. Rubric đánh giá

| Tiêu chí | Trọng số | Bằng chứng |
|---|---:|---|
| Schema/domain design | 20% | ERD, constraints, indexes, ownership |
| Migration correctness | 25% | v1→v4 chain, backfill, skip-version |
| Data preservation/recovery | 20% | Fixtures, transaction, crash/file tests |
| Android/iOS implementation | 15% | Room và Core Data/SwiftData migrations |
| Testing/CI/observability | 15% | Reports, required jobs, telemetry |
| Documentation/demo | 5% | ADR, runbook, upgrade demo |

Hard gates: không mất dữ liệu đã commit, không gán legacy data sai account, không foreign-key corruption, không mở database khi migration chưa xong và không phát hành khi source version được hỗ trợ thiếu migration path. Điểm số không bù hard gate fail.

## 22. Câu hỏi tự kiểm tra

1. Vì sao database cục bộ cần schema version?
2. Schema migration khác data migration ở điểm nào?
3. Vì sao phải test nâng cấp từ database cũ thay vì chỉ fresh install?
4. Primary key và foreign key bảo vệ invariant nào?
5. Khi nào column nên nullable và khi nào cần default?
6. Vì sao không lưu localized status label trong database?
7. Timestamp cần định nghĩa unit/timezone thế nào?
8. V1→v2 cần giữ những note fields nào?
9. Priority default 0 có ý nghĩa nghiệp vụ gì?
10. Attachment metadata và binary file nên được lưu ở đâu?
11. Vì sao foreign key enforcement cần được kiểm trên SQLite connection?
12. Account scope legacy-local ngăn rủi ro nào?
13. Vì sao không tự gán dữ liệu cũ cho account đầu tiên đăng nhập?
14. Outbox cần idempotency key để làm gì?
15. Tombstone giúp đồng bộ delete offline thế nào?
16. Server revision hỗ trợ optimistic concurrency ra sao?
17. V4 upload_state mặc định LOCAL_ONLY có ý nghĩa gì?
18. Vì sao migration không tự suy diễn tags từ note body?
19. Migration chain khác một migration trực tiếp v1→v4 như thế nào?
20. Thiết bị bỏ qua nhiều app releases được nâng cấp ra sao?
21. Vì sao migration đã phát hành phải bất biến?
22. Fresh install current schema khác upgrade path thế nào?
23. Khi nào dùng Room Migration trên Android?
24. MigrationTestHelper chứng minh điều gì?
25. Vì sao Room schema JSON snapshots cần được lưu?
26. Core Data lightweight migration phù hợp thay đổi nào?
27. Khi nào cần custom mapping model/NSMigrationManager?
28. SwiftData VersionedSchema và SchemaMigrationPlan có vai trò gì?
29. Vì sao không sửa trực tiếp model version đã phát hành?
30. Transaction migration bảo vệ database ra sao?
31. Nếu process bị kill giữa migration thì app cần đảm bảo gì?
32. Vì sao version marker chỉ được update sau commit?
33. Backfill deterministic và idempotent nghĩa là gì?
34. Unknown enum value cần được xử lý thế nào?
35. Expand-and-contract giúp migration lớn ra sao?
36. Vì sao không hash hàng trăm nghìn ảnh trong startup transaction?
37. Database và filesystem không cùng transaction tạo rủi ro gì?
38. Staging/promote/reconciliation bảo vệ attachment ra sao?
39. Absolute sandbox path có thể trở thành stale khi nào?
40. Backup database và file cần consistency check gì?
41. App downgrade khác database downgrade như thế nào?
42. Vì sao destructive fallback nguy hiểm với offline-first app?
43. Migration lock cần phối hợp background workers ra sao?
44. Test skip-version path nên gồm những source versions nào?
45. Vì sao row count không đủ chứng minh data preservation?
46. Cần kiểm những indexes/foreign keys/defaults nào sau migration?
47. Android/iOS có thể dùng ORM khác nhau mà vẫn giữ cùng semantics thế nào?
48. Migration telemetry nên ghi gì và không nên ghi gì?
49. Những điều kiện nào phải chặn release candidate?
50. Evidence nào đủ để kết luận schema v4 an toàn cho thiết bị đang ở v1, v2 hoặc v3?

## 23. Kết luận: migration là một phần của thiết kế dữ liệu

Database cục bộ là nơi giữ dữ liệu mà người dùng tin tưởng ứng dụng sẽ không làm mất. Khi schema thay đổi, migration phải giữ nguyên business meaning, ownership, relationships, pending operations và file references. Một thiết kế tốt bắt đầu bằng schema version bất biến, migration chain rõ, default/backfill có semantics và constraints phù hợp.

FieldLog Local Database đi từ v1 notes, v2 attachments, v3 account scope/outbox và v4 upload metadata/tags. Android có thể triển khai bằng Room migrations; iOS có thể dùng Core Data model versions, SwiftData VersionedSchema hoặc SQLite adapter. Persistence stack khác nhau nhưng expected domain invariants phải tương đương. Fixtures từ schema đã phát hành, test từng edge, skip-version paths, crash recovery và release-candidate upgrade mới tạo bằng chứng đáng tin cậy.

Migration không chỉ là SQL ALTER TABLE. Filesystem, backup, account ownership, process death, app downgrade, background workers, startup performance và telemetry đều thuộc cùng bài toán. Không dùng destructive fallback để che migration thiếu; không tự gán dữ liệu legacy; không chạy migration lớn trên startup mà chưa đo; không mở repository trước khi schema hợp lệ.

Ma trận **80 ca DBM-01…DBM-80**, **12 nhánh thực hành A–L**, **milestones 0–7**, **rubric** và **50 câu hỏi tự kiểm tra** là kế hoạch học tập/kiểm thử, chưa được thực thi. SQL/Kotlin/Swift snippets là ví dụ thiết kế, chưa build hoặc chạy trên thiết bị. Người học cần hoàn thiện migration code, tạo fixtures từ schema thực, chạy Android/iOS integration tests và lưu reports trước khi tuyên bố release-ready. Content QA/refactor chuyên môn thuộc các bước tiếp theo của quy trình.

**Nguyên tắc cuối:** mọi schema change phải có migration path, mọi data transform phải có invariant, mọi file reference phải có recovery, mọi platform phải có test evidence và mọi release phải biết rõ những database version nào được hỗ trợ.
