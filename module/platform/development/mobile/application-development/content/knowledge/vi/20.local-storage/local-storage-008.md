# Migration schema và kiểm thử dữ liệu qua nhiều phiên bản

Một bản cập nhật ứng dụng có thể thay đổi giao diện trong vài giây, nhưng cơ sở dữ liệu trên thiết bị đã tồn tại **nhiều tháng hoặc nhiều năm**: có phiếu khảo sát chưa đồng bộ, ảnh được liên kết với bản ghi, lịch sử thao tác và dữ liệu mà người dùng tin rằng đã được lưu. Nếu phiên bản mới thay đổi tên cột, kiểu dữ liệu hay quan hệ bảng mà không có đường **migration** phù hợp, ứng dụng có thể không mở được database, xóa dữ liệu để “khắc phục”, tạo bản ghi trùng hoặc khiến trạng thái đồng bộ sai.

**Migration schema** là quá trình đưa cấu trúc dữ liệu từ phiên bản cũ sang phiên bản mới một cách có kiểm soát. Nhưng **schema hợp lệ không đồng nghĩa dữ liệu đúng**: migration thành công về mặt SQL vẫn có thể làm mất ghi chú, nhầm mã tài khoản hoặc đánh dấu một phiếu chưa upload thành “đã đồng bộ”. Vì vậy bài này tập trung vào **thiết kế đường nâng cấp, bảo toàn bất biến dữ liệu, kiểm thử nhiều điểm xuất phát và triển khai an toàn**.

Bài **“Migration schema và kiểm thử dữ liệu qua nhiều phiên bản”** thuộc chương **Lưu trữ cục bộ**, trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: phát triển, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, có lưu ngoại tuyến, vòng đời ứng dụng, quyền truy cập, tác vụ nền, và cân nhắc giải pháp đa nền tảng khi phù hợp. Các công cụ minh họa là **SQLite, Android Room 2.x/3.x, Core Data, SwiftData và tệp JSON versioned**. Mọi dữ liệu phiếu, tài khoản và đường dẫn API trong bài là **giả định học tập**.

> **Nguyên tắc:** Không phát hành migration chỉ vì ứng dụng mở được trên database trống. Phải chứng minh **bản dữ liệu thật từ những phiên bản đang lưu hành** được chuyển sang schema mới mà vẫn giữ đúng định danh, quyền sở hữu, nội dung, quan hệ và trạng thái công việc đang chờ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **application version**, **database schema version**, **file format version**, **business data version** và **server API version**.
2. Lập sơ đồ các đường nâng cấp và chọn phạm vi phiên bản cũ mà sản phẩm còn hỗ trợ.
3. Phân biệt migration **schema** (DDL), migration **dữ liệu** (backfill/transform), data repair và đồng bộ với server.
4. Viết migration Room cho một thay đổi đơn giản và hiểu khác biệt API Room 2.x với Room 3.x.
5. Áp dụng nguyên tắc **expand → backfill → contract**, bảo vệ ràng buộc, transaction, FK/index và dữ liệu offline.
6. Biết khi nào SwiftData lightweight migration phù hợp, khi nào dùng `SchemaMigrationPlan` hoặc Core Data mapping migration.
7. Xây test **1→2, 2→3, 1→3, nhiều phiên bản → latest**, so sánh database nâng cấp với tạo mới, kiểm tra dữ liệu và fault injection.
8. Xử lý process death, storage full, crash giữa migration, backup/restore, rollback, app downgrade và multi-account isolation.
9. Thiết kế kế hoạch phát hành, giám sát tỷ lệ migration failure và recovery **không âm thầm xóa dữ liệu người dùng**.
10. Phân loại các giới hạn: Android/iOS native, dữ liệu dạng file, schema của local database, hợp đồng đồng bộ và yêu cầu khi dùng KMP.

## 2. Năm loại “version” thường bị đánh đồng

| Loại version | Ví dụ | Ai quản lý? | Ý nghĩa |
| --- | --- | --- | --- |
| **App release** | Android `versionCode=125`, iOS `CFBundleShortVersionString=4.2` | Release pipeline | Bản ứng dụng phân phối |
| **Schema database** | `dbVersion=3`, `PRAGMA user_version=3` | Room/SQLite/Core Data/SwiftData | Cấu trúc persistence |
| **File format** | `"formatVersion": 2` trong JSON nháp | File repository | Cách mã hóa một tệp |
| **Record/business revision** | `draft.localRevision=8` | Domain/repository | Một bản ghi đã được sửa bao nhiêu lần |
| **Server API schema** | `/v1/drafts`, contract ID/JSON | Backend/API | Format và semantics khi đồng bộ |

**Không dùng app versionCode làm schema version**. Một bản phát hành có thể không đổi schema; ngược lại một bản phát hành có thể triển khai nhiều migration steps. `localRevision` dùng để tránh **lost update** giữa hai editor, hoàn toàn khác `database.version` dùng cho schema.

### 2.1. Vì sao cài mới và cập nhật khác nhau?

~~~mermaid
flowchart TD
    Fresh["Cài mới ứng dụng v4"] --> Latest["Tạo schema DB v4"]
    Old1["Người dùng đang ở DB v1"] --> M12["Migration 1 → 2"]
    M12 --> M23["Migration 2 → 3"]
    M23 --> M34["Migration 3 → 4"]
    Old2["Người dùng đang ở DB v2"] --> M23
    Old3["Người dùng đang ở DB v3"] --> M34
    M34 --> LatestOpen["Mở DB theo model v4"]
    Latest --> Checks["Cùng bất biến và logic dữ liệu"]
    LatestOpen --> Checks
~~~

Một ứng dụng có thể chạy đúng khi tạo database v4 mới, nhưng thất bại với người dùng đã có database v1, v2 hoặc v3. **Đường nâng cấp phải là đối tượng kiểm thử**, không chỉ schema cuối.

### 2.2. Migration không phải đồng bộ server

Nếu người dùng offline và có 12 phiếu `PENDING`, migration có nhiệm vụ giữ bản ghi và outbox. Nó **không tự cần gửi HTTP** để hoàn tất migration schema, vì:

- Thiết bị có thể không có mạng khi ứng dụng mở lần đầu sau update.
- Authorization token có thể hết hạn hoặc phiên đã bị thu hồi.
- Nếu migration phụ thuộc backend, app có thể không mở database khi server gặp sự cố.
- Migration có thể chạy trong transaction; gọi network trong transaction làm chậm/không chắc chắn và khó rollback.

Khi cần thay đổi payload đồng bộ, migration local nên **chuyển format trong storage** theo contract, sau đó SyncCoordinator xử lý mạng bằng retry/idempotency riêng.

## 3. Tình huống xuyên suốt: FieldNotes nâng từ schema v1 lên v4

Giả định một ứng dụng khảo sát hiện trường có dữ liệu local theo phiên bản:

| Schema | Cấu trúc chính | Thay đổi mong muốn |
| --- | --- | --- |
| **v1** | `drafts(id, account_id, note, synced)` | Bản nháp đơn giản, `synced` kiểu 0/1 |
| **v2** | Thêm `priority INTEGER NOT NULL DEFAULT 0` | Ưu tiên theo 0/1/2 |
| **v3** | Thay `synced` bằng `sync_status` và `local_revision` | Chuyển Boolean thành `PENDING/SYNCED`, chuẩn bị concurrency |
| **v4** | Bảng `attachments` và `draft_outbox`, FK + index | Ảnh/file và công việc đồng bộ ngoại tuyến có metadata riêng |

Dữ liệu mẫu **cố ý có hai tài khoản** để phát hiện lỗi rò account:

| Record v1 | account_id | note | synced | Kỳ vọng sau v4 |
| --- | --- | --- | --- | --- |
| `F-204` | `test-A` | “Kiểm tra kho” | 0 | note giữ nguyên, PENDING, priority=0 |
| `F-205` | `test-A` | “Đã chụp ảnh đầu ca” | 1 | note giữ nguyên, SYNCED |
| `F-204-B` | `test-B` | “Chỉ của B” | 0 | Không bị gộp/hiện dưới A |
| `F-206` | `test-A` | Chuỗi Unicode “Đường ống 🚰” | 0 | Bảo toàn Unicode và độ dài |

**Các bất biến bảo toàn** sau migration:

- Số phiếu trước/sau bằng nhau, trừ khi tài liệu migration **cố ý** biến đổi và có bằng chứng hợp lệ.
- Mỗi `id + account_id` giữ đúng quan hệ chủ sở hữu; **ID không tự chứng minh authorization**.
- Nội dung ghi chú tiếng Việt/emoji, chuỗi rỗng, timestamp hợp lệ giữ nguyên ý nghĩa.
- `synced=0 → PENDING`, `synced=1 → SYNCED` theo mapping được sản phẩm phê duyệt, không đảo ngược.
- `priority=0` cho dữ liệu cũ là **mặc định nghiệp vụ được chấp thuận**, không chọn bừa để qua NOT NULL.
- Chưa có ảnh/outbox thì không tự tạo job upload giả. Nếu v1 đã có pending operation ở nơi khác, phải thiết kế import riêng.
- Schema và indices/FKs cuối hợp lệ; query/DAO của phiên bản mới đọc được các bản ghi đã migrate.

### 3.1. “Không mất dữ liệu” phải đo được

Một test chỉ assert `COUNT(*)=4` là chưa đủ: có thể cả bốn note đã bị ghi thành chuỗi rỗng. Cần test **giá trị từng field**, mapping status, quan hệ FK, bản ghi theo tài khoản, thứ tự khi cần, checksums với file lớn, và **logical invariants** trong domain.

## 4. Migration là một đường biến đổi có hợp đồng

Một migration step lý tưởng có thể được mô tả:

~~~text
Input:
    schema version = n
    dữ liệu tuân theo các constraint của v(n)
    đủ disk space/keys/resources

Operation:
    schema and data transforms trong cơ chế nhất quán
    giữ định danh, ownership, revision và pending work

Output:
    schema version = n+1
    schema khớp định nghĩa mục tiêu
    mọi invariant nghiệp vụ đã công bố còn đúng

Failure:
    không nói thành công
    hạn chế phá dữ liệu cũ; có recovery path
~~~

### 4.1. Schema migration và data migration

| Kiểu thay đổi | Ví dụ | Rủi ro |
| --- | --- | --- |
| Thêm nullable field | `attachment_description TEXT` | Thấp nhưng cần UI fallback |
| Thêm NOT NULL với default | `priority INTEGER NOT NULL DEFAULT 0` | Default phải có nghĩa nghiệp vụ |
| Đổi tên field | `note → description` | Công cụ có thể hiểu thành drop + add |
| Tách cột | `full_name → first_name/last_name` | Không luôn chia chính xác được |
| Tách bảng | `drafts.attachment_json → attachments` | Quan hệ, orphan, JSON parse |
| Đổi kiểu | `timestamp TEXT → INTEGER` | Đơn vị và timezone, overflow |
| Tạo UNIQUE index | `account_id + server_id` | Có thể fail vì dữ liệu trùng cũ |
| Bật FK và CASCADE | `attachments.draft_id` | Có thể xóa dữ liệu nếu cascade sai |
| Thay schema outbox | `payload_v1 → payload_v2` | Có thể gửi operation trùng hoặc mất job |
| Xóa field/bảng | `legacy_flag` | Không hồi phục khi rollback nếu không backup |

Một thao tác SQL `ALTER TABLE` có thể hoàn tất nhưng **không kiểm chứng được ý nghĩa nghiệp vụ** của mapping. Tách mapping rules thành requirement/test cases có phiên bản và có người duyệt.

### 4.2. Nguyên tắc repeatable, deterministic, fail-safe

- Với cùng input hợp lệ, kết quả migration phải có ý nghĩa **nhất quán**. Tránh dựa vào thời điểm hiện tại, random, network response hoặc locale không kiểm soát.
- Nếu migration nằm trong transaction, một lỗi giữa chừng phải cho phép database **rollback** theo cơ chế DB/framework; không đặt “migration đã xong” bằng cờ tự viết trước khi toàn bộ biến đổi hoàn tất.
- Nếu migration chạy lại sau sự cố hoặc qua một updater orchestration khác, cần có cơ chế phân biệt **đã áp dụng** và **chưa áp dụng**, tránh cập nhật dữ liệu hai lần.
- Không thay thế bảng bằng `DROP TABLE + CREATE TABLE` chỉ vì nhanh, nếu chưa có kế hoạch chuyển dữ liệu và xác nhận bất biến.

## 5. Đồ thị nâng cấp và đường đi từ mọi phiên bản còn hỗ trợ

Giả sử production còn người dùng lưu DB v1, v2, v3, còn app mới dùng v4:

~~~text
v1 ---[MIGRATION_1_2]---> v2
v2 ---[MIGRATION_2_3]---> v3
v3 ---[MIGRATION_3_4]---> v4

Cần có:
v1 -> v2 -> v3 -> v4
v2 -------> v3 -> v4
v3 ------------> v4
Cài mới -----------> v4
~~~

Một hệ thống có thể có direct migration `v1→v4`. Nếu có, phải xác định **đường nào framework chọn** và test đường thực tế, không chỉ viết đủ migration objects mà không đăng ký.

### 5.1. Khi cần giữ đường nâng cấp cũ?

- Android: user có thể bỏ qua một hoặc nhiều bản phát hành rồi cập nhật thẳng bản mới; **không thể dựa vào việc mọi người đã chạy v2 trước v3**.
- iOS: App Store update cũng có thể nhảy nhiều phiên bản; Core Data/SwiftData cần source models/version mapping tương ứng.
- Cloud backup/restore có thể mang database từ bản cũ sang sau này, tùy policy restore/key/schema.
- Một beta build có thể đi trước production; người dùng quay về stable tạo tình huống database **mới hơn binary**.

Nếu quyết định ngừng hỗ trợ migration từ phiên bản quá cũ, phải có **chính sách sản phẩm**: export/recovery/reauth, hỗ trợ người dùng hoặc giao diện chặn với giải thích. **Không chọn fallback xóa database âm thầm** để “đỡ phải hỗ trợ upgrade”.

## 6. Expand → Backfill → Contract cho thay đổi phức tạp

Một migration lớn nên cân nhắc ba pha:

~~~mermaid
flowchart LR
    Expand["EXPAND: thêm schema mới còn tương thích"] -->
    Backfill["BACKFILL: chuyển và xác minh dữ liệu cũ"]
    Backfill --> Dual["READ/WRITE policy: nguồn dữ liệu thống nhất"]
    Dual --> Contract["CONTRACT: bỏ field cũ khi an toàn"]
    Contract --> Audit["Kiểm chứng sau phát hành"]
~~~

- **Expand:** thêm cột/bảng nullable hoặc có default an toàn; app chưa phải phụ thuộc 100% vào field mới.
- **Backfill:** chuyển dữ liệu cũ theo rule đã test; khống chế transaction/batches và phát hiện lỗi.
- **Read/write policy:** nếu có giai đoạn cả schema cũ và mới cùng tồn tại, xác định trường nào là **source of truth**, tránh dual-write diverge.
- **Contract:** chỉ xóa field cũ sau khi app và test đảm bảo không còn ai phụ thuộc, **đặc biệt nếu có downgrade/beta**.
- **Audit:** kiểm tra row count, checksum, orphan, pending sync/revisions, thời gian migrate và sự cố.

Đây là pattern chiến lược, không nhất thiết phải phát hành ba bản app cho một thay đổi nhỏ. Với database local, đôi khi nhiều pha có thể chạy trong một transaction theo giới hạn DB; nhưng ý tưởng **thêm trước, chuyển và kiểm chứng, rồi mới bỏ** vẫn hữu ích.

### 6.1. Dữ liệu lớn không nên migrate theo kiểu “đọc tất cả vào RAM”

Một app có thể có 100.000 ghi chú hay hàng GB ảnh. Khi cần backfill:

- Ưu tiên SQL `UPDATE`/`INSERT ... SELECT` chạy trong DB khi phù hợp.
- Nếu transform phức tạp, duyệt theo cursor/primary key hoặc theo batch có checkpoint nhất quán.
- Không cache cả bảng thành list rồi viết từng row qua UI thread.
- Tránh gọi HTTP trong migration; không cần cả mạng mới mở được dữ liệu cũ.
- Khi migration quá dài, đánh giá khả năng startup blocking và phân tách bước **schema bắt buộc trước khi đọc** với **background backfill có kiểm soát sau khi app mở**. Chỉ tách khi hệ thống có trạng thái trung gian an toàn để cả code cũ/mới hiểu được.

## 7. SQLite: kiểm soát version, transaction và integrity

SQLite là tầng lưu trữ của Room và nhiều store iOS. Không phải API nào cũng cho app tự sửa schema trực tiếp, nhưng hiểu SQLite giúp chẩn đoán migration.

~~~sql
PRAGMA user_version;
PRAGMA foreign_key_check;
PRAGMA integrity_check;
PRAGMA table_info('drafts');
PRAGMA index_list('drafts');
~~~

- `PRAGMA user_version` là số nguyên application-managed trong SQLite; **Room/framework** có thể quản lý nó, đừng tự sửa khi đang dùng Room/Core Data như một database owner.
- `foreign_key_check` phát hiện FK violations.
- `integrity_check` hỗ trợ kiểm tra tính toàn vẹn thấp tầng, **không chứng minh dữ liệu đã chuyển đúng ý nghĩa**.
- `table_info`/`index_list` giúp xem schema nhưng không thay kiểm tra exact schema do framework.
- Với SQLite, DDL thông thường có thể nằm trong transaction; **không đặt những lời khuyên về transaction của database khác áp vô điều kiện lên SQLite**.

### 7.1. Bảng v1 minh họa

~~~sql
CREATE TABLE drafts (
    id TEXT NOT NULL PRIMARY KEY,
    account_id TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    synced INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_drafts_account
    ON drafts(account_id);
~~~

Ví dụ chọn `id` globally unique trong database; vì test có hai account nên dùng `F-204-B` cho B. Nếu sản phẩm cho phép ID trùng giữa account, thiết kế key nên là `PRIMARY KEY(account_id,id)` hoặc key surrogate và index unique tương ứng; migration không được tự biến hai record cùng ID thành một.

### 7.2. Thêm cột có nghĩa nghiệp vụ

~~~sql
ALTER TABLE drafts
ADD COLUMN priority INTEGER NOT NULL DEFAULT 0;
~~~

SQLite có thể điền giá trị 0 cho các row cũ khi đọc theo schema. Việc thêm cột là dễ về mặt cấu trúc, **nhưng giá trị 0 phải được product/domain quy định là ưu tiên mặc định**, không phải giá trị “unknown” vốn làm sai business logic. Test cả row cũ lẫn row tạo mới.

## 8. Chọn chiến lược migration phù hợp từng lớp dữ liệu

| Lớp dữ liệu | Công cụ/chiến lược | Kiểm chứng quan trọng |
| --- | --- | --- |
| Android Room 2.x | `@AutoMigration`/`Migration`/`MigrationTestHelper` phiên bản 2.x | Old schema JSON, latest schema, dữ liệu |
| Android Room 3.x | SQLiteDriver + `suspend migrate(SQLiteConnection)` | Chính xác package/API phiên bản 3.x |
| iOS Core Data | Model version + lightweight inference; mapping khi phức tạp | Migration từ store file cũ, dữ liệu |
| iOS SwiftData | `VersionedSchema` + `SchemaMigrationPlan` | Container mở lại store cũ, custom transforms |
| SQLite tự quản lý | `PRAGMA user_version` + transaction scripts | FK/index/integrity và path graph |
| JSON/file | Field `formatVersion`, decoder versioned + atomic replace | Old fixtures, unknown fields, corrupt/truncated |
| Android DataStore | Preferences type/key transforms theo DataMigration khi phù hợp | Re-run/failure semantics, migrated values |
| iOS UserDefaults | Key rename/default/migration guard nhỏ | Không ghi đè user preferences hiện hữu |
| File ảnh/attachment | Metadata version, chuyển path/ID/checksum | File tồn tại, quyền đọc, orphan cleanup |
| Offline outbox | Payload/version/operation ID migration | Không mất job và không gửi duplicate |

**Không dùng cùng một “migration util” cho mọi loại dữ liệu** nếu không có chung contract. Một bản nháp SQLite, cache HTTP, token ở Keychain và file ảnh có ràng buộc dữ liệu khác nhau; migration chỉ cần chạy trên thứ được **giữ bền vững** và cần tương thích.

## 9. Android Room: hiểu version 2.x và 3.x trước khi sao chép mã

Các ứng dụng Android đã phát hành có thể vẫn dùng Room **2.x**, trong khi Room **3.x** đã chuyển sang package `androidx.room3` với mô hình Kotlin-first và SQLiteDriver. Không được trộn một mẫu `SupportSQLiteDatabase` đời cũ với `suspend migrate(SQLiteConnection)` của Room 3.x rồi cho rằng sẽ build.

| Khía cạnh | Room 2.x | Room 3.x |
| --- | --- | --- |
| Package nền | `androidx.room` | `androidx.room3` |
| Runtime artifact | `androidx.room:room-runtime` | `androidx.room3:room3-runtime` |
| Migration interface | Tùy 2.x version/driver: `SupportSQLiteDatabase` hoặc `SQLiteConnection` | `SQLiteConnection`, `suspend fun migrate` |
| SQLite layer | Có compatibility SupportSQLite; driver API ở bản mới | `SQLiteDriver` APIs là nền tảng |
| Codegen | KSP/KAPT tùy version | KSP, Kotlin-first |
| Migration test artifact | `room-testing` | `room3-testing` |
| Tư liệu schema | JSON exported schema | JSON exported schema |
| Cách phát hiện mismatch | Framework validate schema version cuối | Framework validate schema version cuối |
| Chính sách mất dữ liệu | Không nên dùng destructive fallback cho user content | Giống vậy |

Tài liệu chính thức: [Android — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions), [Android — Upgrade Room 2.x to 3.0](https://developer.android.com/training/data-storage/room/migration-2-to-3). Phần code kế tiếp dùng **Room 3.x + `androidx.sqlite.async.executeSQL`**; nếu dự án dùng Room 2.x, phải chuyển imports, migration API và test helper theo đúng version của project.

### 9.1. Giữ exported schema trong version control

~~~kotlin
// Phần quan trọng của Room schema ở version 2:
// đây là minh họa cho app đã có entity DraftEntity.
@Database(
    entities = [DraftEntity::class],
    version = 2,
    exportSchema = true
)
abstract class AppDatabase : RoomDatabase() {
    abstract fun draftDao(): DraftDao
}
~~~

Khi đổi phiên bản lên 3/4, lưu **các JSON schema lịch sử** cho 1, 2, 3, 4 trong kho mã nguồn. Room dùng lịch sử này để xây/test auto migrations; nếu trước đây `exportSchema=false` và các schema cũ không có, **không tự tưởng Room có thể tái tạo chính xác cấu trúc cũ** từ entity hiện tại. Cần khôi phục fixtures/schema từ artifact release cũ hoặc database mẫu có nguồn gốc đáng tin.

Với Room 3 Gradle plugin, cấu hình kiểu:

~~~kotlin
// build.gradle.kts - snippet, yêu cầu plugin version
// tương thích với các Room 3.x dependencies.
plugins {
    id("androidx.room3")
}

room3 {
    schemaDirectory("$projectDir/schemas")
}
~~~

Đây là **snippet** để tích hợp vào Gradle module thật, không phải file build hoàn chỉnh. Với nhiều flavor/build variant có schema khác nhau, cấu hình schema directory theo variant; đừng để demo schema vô tình trộn vào production schema.

### 9.2. Chọn auto migration khi nào?

Room có `@AutoMigration(from=..., to=...)` cho những schema changes có thể suy luận. Với rename/delete cột hoặc bảng, framework có thể yêu cầu `AutoMigrationSpec` và annotations chỉ dẫn tương ứng để tránh hiểu nhầm rename thành drop + add. Khi cần **biến đổi giá trị nghiệp vụ**, ví dụ Boolean `synced` sang status enum hoặc tách JSON đính kèm thành bảng, **manual migration** hoặc giai đoạn backfill có kiểm soát thường rõ và dễ audit hơn.

**Không có chuyện auto migration tự biết mapping “synced=0 → PENDING”** nếu không chỉ dẫn đầy đủ. Dù framework tự sinh SQL hợp lệ, test domain invariants vẫn phải do ứng dụng thực hiện.

## 10. Room 3: migration v1 → v2 thêm cột NOT NULL

Giả sử Room 3 database có `drafts` như mục 7 và migration cần thêm `priority` với default 0:

~~~kotlin
import androidx.room3.migration.Migration
import androidx.sqlite.SQLiteConnection
import androidx.sqlite.async.executeSQL

val MIGRATION_1_2 = object : Migration(1, 2) {
    override suspend fun migrate(
        connection: SQLiteConnection
    ) {
        connection.executeSQL(
            """
            ALTER TABLE drafts
            ADD COLUMN priority INTEGER NOT NULL DEFAULT 0
            """.trimIndent()
        )
    }
}
~~~

**Code dùng Room 3.x** và SQLite driver API (`androidx.room3.migration.Migration`, `androidx.sqlite.async.executeSQL`); trước khi build, đối chiếu artifact/version chính thức đang dùng. Nếu triển khai Room 2.x với legacy SQLite support, function thường là `override fun migrate(db: SupportSQLiteDatabase)` và `db.execSQL(...)` — không dùng `suspend` chỉ vì thấy ở Room 3.

### 10.1. Đồng nhất schema mới với entity

~~~kotlin
// Room 3.x annotations; mẫu chỉ có entity.
@Entity(
    tableName = "drafts",
    indices = [Index(value = ["account_id"],
                     name = "idx_drafts_account")]
)
data class DraftEntityV2(
    @PrimaryKey val id: String,
    @ColumnInfo(name = "account_id")
    val accountId: String,
    @ColumnInfo(defaultValue = "''")
    val note: String,
    @ColumnInfo(defaultValue = "0")
    val synced: Int,
    @ColumnInfo(defaultValue = "0")
    val priority: Int = 0
)
~~~

Đoạn này minh họa entity **phiên bản v2** để hiểu cột, không có nghĩa app production phải giữ class tên `DraftEntityV2` trong database latest. Đối với Room 3.x cần imports từ `androidx.room3.Entity`, `Index`, `PrimaryKey`, `ColumnInfo` và mapping chính xác tên cột/nullable/default theo schema export. **Default Kotlin (`=0`) không tự thay thế SQL default**: schema migration và entity `@ColumnInfo(defaultValue="0")`/generated schema phải đồng nhất khi framework yêu cầu. Nếu Room validator báo mismatch, kiểm tra exported JSON và expected schema trước khi bypass validation.

### 10.2. Test dữ liệu cũ

Ví dụ dữ liệu đã persist ở v1:

~~~text
drafts:
  ("F-204", "test-A", "Kiểm tra kho", 0)
  ("F-205", "test-A", "Đã chụp ảnh", 1)
  ("F-204-B", "test-B", "Chỉ của B", 0)
~~~

Sau migration v1→v2:

- `COUNT(*)=3`.
- Mọi record giữ `id, account_id, note, synced`.
- `priority=0` ở tất cả row cũ.
- DAO của v2 truy vấn được theo `account_id`.
- Index `idx_drafts_account` vẫn tồn tại và đúng theo expected schema.

**Không test một bảng trống** rồi kết luận data migration đã an toàn.

## 11. Room 3: v2 → v3 chuyển Boolean thành status và revision

Đây là một **data migration**: xóa `synced`, thêm `sync_status` và `local_revision`, giữ priority. Nếu SQLite version/constraint không cho sửa trực tiếp theo cách mong muốn, dùng pattern **create-copy-drop-rename** với transaction do Room migration runner quản lý.

~~~sql
-- Thực hiện trong migration transaction.
CREATE TABLE drafts_new (
    id TEXT NOT NULL PRIMARY KEY,
    account_id TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    priority INTEGER NOT NULL DEFAULT 0,
    sync_status TEXT NOT NULL DEFAULT 'PENDING',
    local_revision INTEGER NOT NULL DEFAULT 0
);

INSERT INTO drafts_new (
    id, account_id, note, priority,
    sync_status, local_revision
)
SELECT
    id, account_id, note, priority,
    CASE
        WHEN synced = 1 THEN 'SYNCED'
        ELSE 'PENDING'
    END,
    0
FROM drafts;

DROP TABLE drafts;
ALTER TABLE drafts_new RENAME TO drafts;

CREATE INDEX idx_drafts_account
    ON drafts(account_id);
~~~

**Lưu ý khi dựng lại bảng:**

- SQL trên assume `synced` chỉ có 0/1; nếu old DB có 2, NULL hoặc dữ liệu bị hỏng, `ELSE 'PENDING'` che lỗi. Nếu cần nghiêm ngặt, **đếm/kiểm tra invalid values** trước khi copy, trả lỗi có kiểm soát hoặc mapping rõ.
- Nếu v2 có trigger, unique constraint, foreign key, index khác, view hay FTS, phải tái tạo theo **schema đầy đủ**. Không chép mỗi ba cột trong ví dụ rồi vô tình xóa index/trigger production.
- `DROP TABLE drafts` có thể tương tác với foreign keys; lựa chọn thứ tự/temporary FK settings phải theo data model thực và transaction plan. Không tự `PRAGMA foreign_keys=OFF` rồi bỏ kiểm tra `foreign_key_check`.
- `local_revision=0` là default của v3 theo bài toán; nếu v2 đã có revision ở một nơi khác, phải migrate từ nguồn đó, không reset.
- SQLite transaction bảo vệ biến đổi trong một DB file theo atomicity thích hợp, nhưng **không bao trùm file ảnh hoặc server API**.

### 11.1. Kotlin wrapper cho các bước SQL

~~~kotlin
import androidx.room3.migration.Migration
import androidx.sqlite.SQLiteConnection
import androidx.sqlite.async.executeSQL

val MIGRATION_2_3 = object : Migration(2, 3) {
    override suspend fun migrate(
        connection: SQLiteConnection
    ) {
        connection.executeSQL(
            """
            CREATE TABLE drafts_new (
                id TEXT NOT NULL PRIMARY KEY,
                account_id TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                priority INTEGER NOT NULL DEFAULT 0,
                sync_status TEXT NOT NULL DEFAULT 'PENDING',
                local_revision INTEGER NOT NULL DEFAULT 0
            )
            """.trimIndent()
        )
        connection.executeSQL(
            """
            INSERT INTO drafts_new
              (id, account_id, note, priority,
               sync_status, local_revision)
            SELECT id, account_id, note, priority,
              CASE WHEN synced = 1
                   THEN 'SYNCED'
                   ELSE 'PENDING'
              END, 0
            FROM drafts
            """.trimIndent()
        )
        connection.executeSQL("DROP TABLE drafts")
        connection.executeSQL(
            "ALTER TABLE drafts_new RENAME TO drafts"
        )
        connection.executeSQL(
            """
            CREATE INDEX idx_drafts_account
            ON drafts(account_id)
            """.trimIndent()
        )
    }
}
~~~

**Đây là bài tập trên schema minh họa**, không phải copy/paste vào database production có foreign keys/triggers/column constraints khác. Room có thể validation fail nếu entity v3 `@ColumnInfo`/index/default không chính xác; đó là **tín hiệu cần sửa migration** chứ không phải lý do bật destructive fallback.

### 11.2. Tại sao không chỉ đổi tên thuộc tính Kotlin?

Nếu đổi field Kotlin từ `synced` sang `syncStatus`, Room có thể hiểu như cột cũ bị bỏ và cột mới được thêm, hoặc tạo schema không tương thích tùy mapping. **Migration phải thể hiện rõ transformation**. Khi giữ nguyên cột SQL nhưng đổi tên property Kotlin, `@ColumnInfo(name="...")` có thể map, nhưng đó là lựa chọn kiến trúc khác với thay đổi schema thật.

### 11.3. Dữ liệu outbox không được tự trở thành synced

Nếu `synced=0` ở v2 nghĩa “chưa gửi”, chuyển sang `PENDING` là hợp lý. Nhưng nếu `synced=0` có thể có trạng thái “gửi lỗi vĩnh viễn” hoặc “conflict”, mapping một chiều có thể thiếu thông tin. Cần quyết định theo semantics thực của v2, **không dựa chỉ vào kiểu dữ liệu SQLite**.

## 12. Room 3: v3 → v4 thêm attachment/outbox và ràng buộc

Ở v4, product muốn tách metadata ảnh và công việc đồng bộ ra bảng riêng. Ví dụ SQL:

~~~sql
CREATE TABLE attachments (
    id TEXT NOT NULL PRIMARY KEY,
    draft_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    file_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    checksum TEXT,
    FOREIGN KEY(draft_id)
        REFERENCES drafts(id)
        ON DELETE CASCADE
);

CREATE INDEX idx_attachments_draft
    ON attachments(draft_id);

CREATE TABLE draft_outbox (
    operation_id TEXT NOT NULL PRIMARY KEY,
    draft_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    payload_version INTEGER NOT NULL,
    state TEXT NOT NULL DEFAULT 'PENDING',
    FOREIGN KEY(draft_id)
        REFERENCES drafts(id)
        ON DELETE CASCADE
);

CREATE INDEX idx_outbox_state
    ON draft_outbox(state);
~~~

Đây là schema **học tập**: `drafts.id` globally unique theo giả định v1. Trong app cho phép cùng ID giữa tài khoản, FK chỉ `draft_id` sẽ không đủ để bảo vệ account: cần composite key/FK hoặc surrogate unique ID và constraint rõ. **Không thiết kế cross-account references chỉ vì SQL tạo bảng thành công.**

### 12.1. Không tự sinh outbox trùng

Có thể tempting tạo một `draft_outbox` row cho mọi `draft.sync_status='PENDING'`:

~~~sql
-- Chỉ là ý tưởng cần được product xác minh:
INSERT INTO draft_outbox(
    operation_id, draft_id, account_id,
    payload_version, state
)
SELECT
    'migration-' || id, id, account_id,
    1, 'PENDING'
FROM drafts
WHERE sync_status = 'PENDING';
~~~

**Không áp dụng bừa bãi** nếu v3 đã có queue ở một bảng/file khác, hoặc server đã xử lý operation mà client chưa nhận ack. Trước khi backfill outbox, cần xác định nguồn sự thật, operation identity/idempotency, revision và payload. Một migration có thể dùng `INSERT ... SELECT` an toàn khi domain contract và test chứng minh không tạo duplicate; ngược lại nên tạo cơ chế reconciliation sau mở DB.

### 12.2. File ảnh không nằm trong transaction SQLite

Nếu attachment metadata chuyển path file từ `legacy/photos/` sang `attachments/`, transaction DB không tự bao gồm filesystem. Dùng chiến lược **staged copy → fsync/checksum khi cần → atomic rename → metadata update → cleanup**, với trạng thái trung gian và recovery. **Không xóa file gốc trước khi xác nhận file mới đã được ghi/kiểm chứng**.

### 12.3. FK/CASCADE thay đổi ý nghĩa nghiệp vụ

`ON DELETE CASCADE` xóa metadata ảnh khi draft bị xóa. Điều đó không tự xóa bytes của ảnh trong app-private file và cũng có thể xóa metadata cần audit. Cần test referential integrity, file cleanup và chính sách lưu trữ; CASCADE không phải câu trả lời mặc định.

## 13. Room AutoMigration: dùng khi thay đổi có thể suy luận

Ví dụ app chỉ thêm một trường đơn giản trong phiên bản 4→5, có schema lịch sử được export:

~~~kotlin
@Database(
    entities = [
        DraftEntity::class,
        AttachmentEntity::class,
        DraftOutboxEntity::class
    ],
    version = 5,
    autoMigrations = [
        AutoMigration(from = 4, to = 5)
    ],
    exportSchema = true
)
abstract class AppDatabase : RoomDatabase()
~~~

`DraftEntity`, `AttachmentEntity` và `DraftOutboxEntity` là các model latest do dự án định nghĩa; đoạn minh họa **không đủ để biên dịch độc lập**. Danh sách entities phải bao gồm **tất cả bảng mà phiên bản mới tiếp tục sử dụng**, đặc biệt không bỏ quên outbox cũ. Auto migration dựa vào schema trước/sau đã export; khi rename/drop hoặc dữ liệu cần chuyển có điều kiện, Room có thể yêu cầu `AutoMigrationSpec` hay manual migration.

### 13.1. Rename phải có bằng chứng

~~~text
v4: drafts.note
v5: drafts.description

Hai cách nhìn khác nhau:
A. Đổi tên một cột, giữ nguyên bytes.
B. Xóa cột note, thêm description rỗng.
~~~

Compiler/generator không thể tự đoán ý định nghiệp vụ trong mọi trường hợp. Một specification kiểu `@RenameColumn` (khi phiên bản Room hỗ trợ và syntax đúng) có thể giải thích rename. Luôn **test dữ liệu**, vì một migration tự động có thể đúng về cấu trúc nhưng mapping field mà product mong muốn lại khác.

### 13.2. Manual migration và auto migration cùng đường

Nếu đăng ký manual và auto migration trùng start/end version, Room ưu tiên manual path theo tài liệu. Trong review, cần biết migration nào **thật sự được chọn**; không viết một test cho auto path rồi dùng manual ở production.

## 14. Kiểm thử Room migration bằng MigrationTestHelper

Room cung cấp helper để **tạo database ở một schema version cũ từ exported schema**, chèn dữ liệu giả, chạy migrations và validate schema mới. Nhưng có hai việc tách biệt:

1. `runMigrationsAndValidate`/open latest DB chứng minh **hình dạng schema** mà Room mong đợi.
2. Assertions ở application/test chứng minh **giá trị dữ liệu** chưa bị sai hoặc mất.

### 14.1. Test một bước với Room 3.x

Ví dụ skeleton sử dụng Room 3.x APIs (`androidx.room3.testing.MigrationTestHelper`, `AndroidSQLiteDriver`). Tài liệu/constructor có thể thay đổi theo minor version; cần dùng imports/dependencies đúng phiên bản và JUnit runner:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class DraftMigrationTest {
    private val instrumentation =
        InstrumentationRegistry.getInstrumentation()

    private val dbName = "draft-migration-test"

    @get:Rule
    val helper = MigrationTestHelper(
        instrumentation = instrumentation,
        databaseClass = AppDatabase::class,
        driver = AndroidSQLiteDriver(),
        file = instrumentation.targetContext
            .getDatabasePath(dbName)
    )

    @Test
    fun migrate1To2_preservesRowsAndDefault() = runTest {
        val old = helper.createDatabase(1)
        old.execSQL(
            """
            INSERT INTO drafts(id, account_id, note, synced)
            VALUES ('F-204', 'test-A', 'Kiểm tra kho', 0)
            """.trimIndent()
        )
        old.close()

        val migrated =
            helper.runMigrationsAndValidate(
                2, listOf(MIGRATION_1_2)
            )

        migrated.prepare(
            """
            SELECT note, synced, priority
            FROM drafts
            WHERE id = 'F-204'
            """.trimIndent()
        ).use { statement ->
            assertTrue(statement.step())
            assertEquals("Kiểm tra kho", statement.getText(0))
            assertEquals(0L, statement.getLong(1))
            assertEquals(0L, statement.getLong(2))
            assertFalse(statement.step())
        }
        migrated.close()
    }
}
~~~

Các extension `execSQL`, `prepare`, `getText/getLong` thuộc SQLite driver/Kotlin bindings phù hợp; cần imports, JUnit4, coroutines test và versioned schema assets. **Đây là mã mẫu để tích hợp**, không cam kết biên dịch với mọi tổ hợp Room 2/3 và Gradle. Nếu đang dùng Room 2.x `SupportSQLiteDatabase`, hãy dùng helper constructor/API tương ứng, không sao chép `SQLiteConnection` style không phù hợp.

### 14.2. Test từ phiên bản đầu đến bản cuối

~~~kotlin
val all = listOf(
    MIGRATION_1_2,
    MIGRATION_2_3,
    MIGRATION_3_4
)

// Với database v1 đã chèn đủ fixture:
// helper.runMigrationsAndValidate(4, all)
// Sau đó assert note, priority, status,
// revision, attachment/outbox và FK/index.
~~~

Mọi đường `1→4`, `2→4`, `3→4` cần được kiểm tra, **không chỉ 3 bước kế tiếp riêng lẻ**. Nếu thiếu migration `2→3`, người dùng ở v1 có thể crash dù test `3→4` thành công.

### 14.3. Fresh install parity

So sánh hai database:

~~~text
A: fresh install → latest schema v4
B: old v1 fixture → migrations → latest schema v4

Check:
    schema tables/columns/defaults/nullability/indexes/FKs
    DAO queries and entity mapping
    cùng bất biến của những record hợp lệ
    không có orphan/trùng operation
~~~

**Không kỳ vọng bytes của hai file SQLite giống nhau**: page layout, freelist, auto-vacuum, write history và sqlite_version có thể khác. So sánh **logical schema** và dữ liệu có ý nghĩa.

### 14.4. Không chỉ tin JSON schema export

Có thể có một database v1 được phát hành trước khi exported schema được lưu đầy đủ, hoặc user có data corruption do bug cũ. Dùng fixture **từ binary release thực tế** (đã tạo từ test data, không dùng dữ liệu cá nhân), kiểm tra old store metadata và so với schema history. Nếu tình huống không tái tạo được từ helper, cần integration tests mở file cũ thực tế.

## 15. Bài toán 2.x → 3.x: upgrade thư viện không thay database version tự động

Khi một dự án chuyển **Room library từ 2.x sang 3.x**, đây là thay đổi runtime/package/API; **không mặc định đồng nghĩa database schema version tăng**. Có thể giữ schema v4 và thay mã xây database, imports, migration class API, SQLiteDriver và dependencies — nhưng phải chứng minh mở được file v4 được phát hành bằng Room 2.x mà không phá schema.

### 15.1. Lộ trình an toàn

1. Ở Room 2.x hiện hành, chuẩn hóa DAOs thành `suspend`, chuyển dần sang SQLiteDriver và migration APIs hiện đại nơi có hỗ trợ.
2. Lưu/export schema JSON và bộ fixture database đã phát hành.
3. Chuyển `androidx.room` → `androidx.room3`, KSP, migration/callback `suspend` và `SQLiteConnection`.
4. Test **mở file DB tạo bởi Room 2.x** bằng Room 3.x mới.
5. Nếu đồng thời đổi schema, làm các migration business theo version riêng và test old→latest.
6. Thử backup/restore, thiết bị cũ/target SDK và library converters theo đúng dependency matrix.

Không nên gộp một upgrade thư viện quy mô lớn với schema drop/rename, login overhaul và encryption migration trong cùng release nếu có thể tách để giảm không gian rủi ro.

### 15.2. Đọc lỗi mismatch như một tín hiệu

Nếu Room báo `Migration didn't properly handle ...` hoặc expected/actual schema khác nhau:

- Xem tên bảng/cột/`NOT NULL`/default/index/FK bị mismatch.
- Đối chiếu exported schema JSON phiên bản nguồn và đích.
- Xác minh bạn đang dùng đúng migration object và database file.
- Sửa SQL/annotation để khớp model cuối.
- **Không bật `fallbackToDestructiveMigration()` để ứng dụng mở được**, vì điều đó có thể xóa các bản nháp chưa đồng bộ.

## 16. iOS Core Data: versioned models và lightweight migration

**Core Data** hỗ trợ lưu các model versions trong `.xcdatamodeld`, có thể suy ra một số phép biến đổi schema qua **lightweight migration**. App phải giữ những phiên bản model cần thiết để nhận biết store cũ; không sửa một model duy nhất rồi giả định mọi file cũ đều tương thích.

| Loại thay đổi | Có thể suy ra tự động? | Điểm kiểm tra |
| --- | --- | --- |
| Thêm attribute optional | Thường có | Default/fallback khi đọc |
| Nonoptional → optional | Thường có | Validation domain |
| Rename property/entity | Có thể dùng **Renaming ID** | Không hiểu nhầm thành drop + add |
| Thêm attribute required | Phụ thuộc default/mapping | Old records có giá trị gì? |
| Split/merge một entity | Thường cần mapping/custom | Primary IDs, relationships, duplicates |
| Thay type/date encoding | Có thể cần manual transform | Timezone/overflow |
| Tạo uniqueness constraint | Có thể fail với duplicates cũ | Dedup policy và data audit |
| Thay delete rules | Có thể thay ý nghĩa business | Không làm mất file/child records |

### 16.1. Cấu hình automatic/lightweight khi mở store

~~~swift
import CoreData

func makeFieldNotesContainer() -> NSPersistentContainer {
    let container = NSPersistentContainer(
        name: "FieldNotes"
    )

    for description in container.persistentStoreDescriptions {
        description.shouldMigrateStoreAutomatically = true
        description.shouldInferMappingModelAutomatically = true
    }

    container.loadPersistentStores { _, error in
        if let error {
            // Demo: production cần báo lỗi startup/recovery.
            // Không tự xóa persistent store.
            print("Store migration unavailable: \(error)")
        }
    }
    return container
}
~~~

**Sườn minh họa:** properties phải được đặt trước `loadPersistentStores`, model cũ/mới đúng bundle và version. Production phải **đợi load completion** trước khi cho UI coi DB Ready, ghi telemetry đã sanitized và có recovery khi fail. `print` không thích hợp nếu error chứa đường dẫn/tên file nhạy cảm. Không tự tạo một Core Data store rỗng để che store bị lỗi.

### 16.2. Rename, mapping model và heavyweight migration

Đổi `note` → `description` có thể giữ dữ liệu nếu Core Data model đích dùng **Renaming ID** từ thuộc tính cũ và migration phù hợp. Trường hợp phải split `fullName` thành hai fields hoặc tách một entity sang nhiều tables có thể cần mapping models, `NSMigrationManager` hoặc staged/manual policy.

Một quy trình manual nên:

1. Xác định source model bằng metadata store, destination model và mapping.
2. Tạo **destination store ở vị trí tạm**, không xóa source.
3. Migrate, kiểm tra số lượng/identity/relationships và dữ liệu cụ thể.
4. Chỉ khi migration thành công và store đích mở được, chuyển sang destination.
5. Có recovery khi disk full, crash hoặc source store bị hỏng.

**Không sửa trực tiếp raw SQL trên Core Data SQLite file** như cách dùng SQLite tự quản lý, vì Core Data còn quản lý metadata, object IDs và mapping nội bộ.

## 17. SwiftData: VersionedSchema, SchemaMigrationPlan và custom stage

**SwiftData** có mặt từ iOS 17, dùng `VersionedSchema` xác định từng model version, `SchemaMigrationPlan` khai báo các stages và `MigrationStage.lightweight/custom`.

### 17.1. Hai version schema giả định

~~~swift
import Foundation
import SwiftData

enum FieldSchemaV1: VersionedSchema {
    static var versionIdentifier: Schema.Version {
        Schema.Version(1, 0, 0)
    }
    static var models: [any PersistentModel.Type] {
        [Draft.self]
    }

    @Model
    final class Draft {
        var id: String
        var note: String

        init(id: String, note: String) {
            self.id = id
            self.note = note
        }
    }
}

enum FieldSchemaV2: VersionedSchema {
    static var versionIdentifier: Schema.Version {
        Schema.Version(2, 0, 0)
    }
    static var models: [any PersistentModel.Type] {
        [Draft.self]
    }

    @Model
    final class Draft {
        var id: String
        var note: String
        var priority: Int?

        init(
            id: String,
            note: String,
            priority: Int? = nil
        ) {
            self.id = id
            self.note = note
            self.priority = priority
        }
    }
}
~~~

Mỗi version giữ type `Draft` riêng trong namespace để vẫn mô tả chính xác bản cũ. Thêm field **optional** giúp giảm rủi ro dữ liệu cũ không có giá trị; nếu sản phẩm đòi priority nonoptional, cần backfill/default được kiểm chứng.

### 17.2. Migration plan và ModelContainer

~~~swift
enum FieldMigrationPlan: SchemaMigrationPlan {
    static var schemas: [any VersionedSchema.Type] {
        [FieldSchemaV1.self, FieldSchemaV2.self]
    }

    static var stages: [MigrationStage] {
        [
            .lightweight(
                fromVersion: FieldSchemaV1.self,
                toVersion: FieldSchemaV2.self
            )
        ]
    }
}

func openMigratedContainer() throws -> ModelContainer {
    try ModelContainer(
        for: FieldSchemaV2.Draft.self,
        migrationPlan: FieldMigrationPlan.self
    )
}
~~~

`ModelContainer` có thể throw nếu không thể migrate. Ứng dụng thật cần cấu hình store URL/`ModelConfiguration`, account/CloudKit policy và handling error ở composition root, **không coi lỗi là lý do tạo store trống**.

### 17.3. Custom migration là code nghiệp vụ, không phải phép màu

~~~swift
// Skeleton: FieldSchemaV3 phải được định nghĩa ở app.
enum FieldMigrationPlanV3: SchemaMigrationPlan {
    static var schemas: [any VersionedSchema.Type] {
        [
            FieldSchemaV1.self,
            FieldSchemaV2.self,
            FieldSchemaV3.self
        ]
    }

    static var stages: [MigrationStage] {
        [
            .lightweight(
                fromVersion: FieldSchemaV1.self,
                toVersion: FieldSchemaV2.self
            ),
            .custom(
                fromVersion: FieldSchemaV2.self,
                toVersion: FieldSchemaV3.self,
                willMigrate: { context in
                    // Fetch source version models, validate,
                    // deduplicate / transform theo rule thật.
                },
                didMigrate: nil
            )
        ]
    }
}
~~~

Đây là skeleton **không compile độc lập** vì chưa định nghĩa `FieldSchemaV3` và chưa cài đặt transform. Những model type truy cập được ở `willMigrate`/`didMigrate` theo stage có giới hạn: không assume luôn fetch được model cũ ở giai đoạn sau hoặc thêm constraint uniqueness rồi mới xử lý duplicate. Tài liệu Apple về [SchemaMigrationPlan](https://developer.apple.com/documentation/swiftdata/schemamigrationplan) và [MigrationStage](https://developer.apple.com/documentation/swiftdata/migrationstage) cần được đối chiếu với Xcode/iOS target thực tế.

### 17.4. Nếu đồng bộ qua CloudKit

Một thiết bị khác có thể vẫn offline với schema cũ. Local migration **không tự đảm bảo** model giữa các thiết bị nhất quán, không thay đổi constraints của CloudKit, không giải quyết sync conflicts. Cần kiểm tra compatibility của schema changes với CloudKit/SwiftData sync theo cấu hình sử dụng. Nếu app không bật sync, không nên gán thêm yêu cầu CloudKit một cách vô cớ.

## 18. Test Core Data/SwiftData với file store cũ

Cần dùng **fixture database từ bản app cũ** (dữ liệu test, không PII), không chỉ tạo model mới trong memory.

~~~text
Fixtures:
  FieldNotes-v1-sample.sqlite
  FieldNotes-v2-sample.sqlite
  FieldNotes-v3-sample.sqlite

For each:
  1. Copy fixture into isolated test directory.
  2. Ensure SQLite WAL sidecars/checkpoint consistency.
  3. Open with latest Core Data/SwiftData model.
  4. Assert row counts, IDs, account, notes, status.
  5. Fetch using current repository/model APIs.
  6. Close, reopen, repeat assertions.
~~~

### 18.1. XCTest skeleton với NSPersistentContainer

~~~swift
import CoreData
import XCTest

final class CoreDataMigrationTests: XCTestCase {
    func testOpenV1StoreWithCurrentModel() throws {
        let oldURL = try XCTUnwrap(
            Bundle(for: Self.self).url(
                forResource: "FieldNotes-v1-sample",
                withExtension: "sqlite"
            )
        )

        let directory = FileManager.default.temporaryDirectory
            .appendingPathComponent(
                UUID().uuidString,
                isDirectory: true
            )
        try FileManager.default.createDirectory(
            at: directory,
            withIntermediateDirectories: true
        )
        defer {
            try? FileManager.default.removeItem(
                at: directory
            )
        }

        let currentURL = directory
            .appendingPathComponent("test.sqlite")
        try FileManager.default.copyItem(
            at: oldURL,
            to: currentURL
        )

        let container = NSPersistentContainer(
            name: "FieldNotes"
        )
        let description = NSPersistentStoreDescription(
            url: currentURL
        )
        description.shouldMigrateStoreAutomatically = true
        description.shouldInferMappingModelAutomatically = true
        container.persistentStoreDescriptions = [
            description
        ]

        let done = expectation(
            description: "Store loaded"
        )
        var loadError: Error?
        container.loadPersistentStores { _, error in
            loadError = error
            done.fulfill()
        }
        wait(for: [done], timeout: 20)
        XCTAssertNil(loadError)

        // Add real fetch/assertions for data and relations.
        // Load success alone is NOT enough.
    }
}
~~~

Fixture cần nằm trong target và nhất quán với `FieldNotes.xcdatamodeld`. Nếu SQLite dùng WAL, **không copy chỉ file .sqlite khi còn uncheckpointed transactions**; cần fixture đã checkpoint hoặc bundle sidecars nhất quán. Test không dùng production app container/CloudKit.

### 18.2. Kiểm thử SwiftData

Tạo fixture **bằng ứng dụng/model v1 thực sự**, copy sang test container, mở với `ModelContainer(for: migrationPlan: configurations:)` trỏ đến store đó, rồi fetch bằng model đích. Kiểm tra cả lỗi khi store chứa duplicate, invalid values và storage không đủ. Chạy trên OS hỗ trợ SwiftData và deployment target thực tế; in-memory container không chứng minh migration disk.

## 19. File JSON có version cũng cần migration

Không phải mọi bản nháp đều ở DB. Một ứng dụng có thể lưu JSON trong Application Support/Documents; cần trường format version riêng:

~~~json
{"formatVersion":1,"id":"F-204","accountId":"test-A","note":"Kiểm tra kho","synced":false}
~~~

Mục tiêu:

~~~json
{"formatVersion":2,"id":"F-204","accountId":"test-A","note":"Kiểm tra kho","syncStatus":"PENDING","priority":0,"localRevision":0}
~~~

### 19.1. Pure function migrate một record

~~~swift
import Foundation

struct DraftFileV1: Decodable {
    let formatVersion: Int
    let id: String
    let accountId: String
    let note: String
    let synced: Bool
}

struct DraftFileV2: Codable {
    let formatVersion: Int
    let id: String
    let accountId: String
    let note: String
    let syncStatus: String
    let priority: Int
    let localRevision: Int
}

enum FileMigrationError: Error {
    case unsupportedVersion
}

func migrateFile(
    _ old: DraftFileV1
) throws -> DraftFileV2 {
    guard old.formatVersion == 1 else {
        throw FileMigrationError.unsupportedVersion
    }

    return DraftFileV2(
        formatVersion: 2,
        id: old.id,
        accountId: old.accountId,
        note: old.note,
        syncStatus: old.synced ? "SYNCED" : "PENDING",
        priority: 0,
        localRevision: 0
    )
}
~~~

Pure transform dễ test Unicode, empty note, account và status. Tách logic mapping khỏi **file I/O và commit**.

### 19.2. Commit file an toàn

~~~text
Read and validate source version
    -> Decode old DTO, check account and invariants
    -> Transform into target DTO
    -> Encode to temporary file near destination
    -> Re-open/validate output and size
    -> Atomic replace file where supported
    -> Update manifest/index consistently
    -> Cleanup temporary files on success
~~~

Foundation `Data.write(options: .atomic)` giúp giảm partial write với **một tệp**, không tạo transaction cho nhiều tệp + SQLite database. Nếu metadata ảnh nằm trong DB nhưng file ảnh ở filesystem, cần staged copy/checksum/reconciliation. Không xóa nguồn trước khi xác minh đích.

## 20. Preferences migration: DataStore và UserDefaults

Android DataStore có cơ chế `DataMigration<T>` khi cần chuyển preferences hoặc dữ liệu schema. Migration nên idempotent, không ghi đè setting người dùng đã chọn ở phiên bản mới, và hiểu semantics của `shouldMigrate`, `migrate`, `cleanUp` theo library version.

Một mapping thuần để test:

~~~kotlin
data class OldPrefs(val wifiOnly: Boolean)
data class NewPrefs(val networkPolicy: String)

fun convert(old: OldPrefs) = NewPrefs(
    networkPolicy = if (old.wifiOnly) {
        "UNMETERED_ONLY"
    } else {
        "ANY_VALID_NETWORK"
    }
)
~~~

Với iOS UserDefaults, migration key nhỏ nên có marker và logic idempotent:

~~~swift
func migratePreferences(_ defaults: UserDefaults) {
    let marker = "settingsV2Migrated"
    guard !defaults.bool(forKey: marker) else {
        return
    }

    if defaults.object(forKey: "networkPolicy") == nil {
        let oldValue = defaults.bool(
            forKey: "wifiOnly"
        )
        defaults.set(
            oldValue ? "UNMETERED_ONLY" : "ANY",
            forKey: "networkPolicy"
        )
    }
    defaults.set(true, forKey: marker)
}
~~~

Đây là một bài toán preference đơn giản. `UserDefaults` không phải transaction atomic cho nhiều keys, nên phải test interrupted execution. Nếu việc **không tồn tại** `wifiOnly` khác `false`, dùng `object(forKey:)` để phân biệt. Không đưa bản nháp lớn hoặc credential plaintext vào UserDefaults/DataStore chỉ vì muốn một migration dễ viết.

## 21. Backup, restore và dữ liệu mang từ máy cũ

Migration không chỉ chạy khi user bấm Update. **Backup/restore** có thể đưa database đời cũ vào app mới, hoặc mang ciphertext sang thiết bị không có key cũ.

| Tình huống | Vấn đề | Phương án kiểm thử |
| --- | --- | --- |
| Android app v1 backup → app v4 restore | DB v1 phải có đường 1→4 | Test restore fixture theo policy |
| SQLite đang ghi WAL | Copy thiếu `-wal` có thể không đủ dữ liệu | Backup/snapshot/checkpoint nhất quán |
| Encrypted DB restore máy khác | Keystore key không luôn được di chuyển | Backup exclusion/key recovery/reauth |
| iOS app container restore | Store cũ + Core Data/SwiftData metadata | Versioned models và plan |
| iOS device locked | File protection/Keychain chưa đọc được | Không nhầm inaccessible với corrupt |
| App Group/extension | Nhiều processes truy cập store | Interprocess coordination/version check |
| Cloud sync | Thiết bị offline còn model cũ | Backward-compatibility strategy |
| Beta → stable | DB mới hơn binary | Downgrade policy |
| Uninstall/reinstall | Local data có thể bị xóa | Không tự hứa backup |

Dữ liệu **cache** có thể tái tải thường không cần bảo toàn như **bản nháp chưa upload**. Nếu phải giải phóng dung lượng, ưu tiên cache trước, không xóa draft/outbox.

Không đưa cả DB ciphertext và encryption key vào một backup không bảo vệ chỉ vì muốn restore dễ. Chính sách sao lưu là bài toán **data classification + security + product recovery**, không thuần là schema conversion.

## 22. Lỗi giữa migration: transaction, disk full và recovery

Các tình huống cần thiết kế:

- Process bị OS kill khi đang rebuild table.
- Thiết bị hết dung lượng trong `INSERT ... SELECT` hoặc tạo index.
- DB file bị lỗi, thiếu quyền đọc/ghi, key chưa được unlock.
- Legacy row chứa dữ liệu sai, duplicates hoặc FK không hợp lệ.
- Migration quá lâu gây startup freeze/ANR.
- Store mở được nhưng file ảnh/attachment metadata không còn khớp.

### 22.1. Transaction chỉ bảo vệ đúng phạm vi

~~~mermaid
sequenceDiagram
    participant App as Startup
    participant DB as SQLite/Room/Core Data
    participant FS as Attachment files
    App->>DB: Open old persistent store
    App->>DB: Begin migration transaction
    DB->>DB: Schema and data transform
    alt Succeeded
        DB->>DB: Validate then commit
        DB-->>App: Store ready
        App->>FS: Reconcile files outside DB transaction
    else Failed
        DB->>DB: Rollback when supported
        DB-->>App: Migration error
        App->>App: Recovery UI, no silent erase
    end
~~~

SQLite DDL thường có thể chạy trong transaction; framework quản lý commit/rollback. **Một transaction SQL không tự bao trùm file ảnh, Keychain/Keystore hoặc HTTP side effects**. Nếu orchestration gồm nhiều stores/steps thì cần checkpoint/recovery idempotent.

### 22.2. Retry chỉ khi hiểu lỗi

| Lỗi | Hành vi an toàn |
| --- | --- |
| Disk full | Giữ store cũ, hướng dẫn giải phóng dung lượng, retry |
| File locked vì process khác | Chờ/giới hạn deadline và điều phối owner |
| Thiếu model version cũ | Sửa binary/release, không retry vô hạn |
| UNIQUE constraint fail vì duplicates | Data repair/merge theo business policy |
| File ảnh mất permission | Đánh dấu thiếu attachment, cho chọn lại |
| Keychain/Keystore temporarily unavailable | Chờ unlock, không coi là corrupt |
| Dữ liệu thực sự corrupt | Giữ nguyên và đưa vào recovery/export/support |
| Process chết giữa SQLite transaction | Kiểm tra rollback và re-open, không mặc định đã commit |

**Anti-pattern:**

~~~text
try open(oldDatabase)
catch:
    deleteDatabase()
    createNewDatabase()
    showHome()
~~~

Với app có draft chưa đồng bộ, đây là **mất dữ liệu âm thầm**. Phương án tốt hơn:

~~~text
Migration succeeded  -> Ready after commit and validation
Temporary failure    -> Retry or explain what user can do
Irrecoverable issue  -> Keep source data intact;
                        offer safe recovery/export/support
~~~

Với cache thuần có thể tái tạo, destructive fallback đôi khi được chấp thuận theo scope rõ, **không dùng chung** cho user-generated content.

## 23. Downgrade và rollback phát hành

**Rollback app binary không tự rollback database**. App v4 đã migrate schema v3→v4; người dùng cài lại app v3 có thể không đọc được DB v4.

| Phương án | Lợi ích | Rủi ro |
| --- | --- | --- |
| Không hỗ trợ downgrade | Dễ định nghĩa policy | Phải chặn/giải thích “database mới hơn app” |
| Forward-compatible expand | App cũ và mới đọc một tập schema trong rollout | Không phải framework nào cũng hỗ trợ |
| Backup trước bước destructive | Có điểm phục hồi | Snapshot cũ, tốn dung lượng, encryption |
| Reverse migration `v4→v3` | Cho phép binary cũ đọc lại | Không luôn đảo ngược vì mất field/semantics |
| Expand/backfill/contract qua releases | Trì hoãn drop schema cũ | Dual-read/write tăng complexity |
| Tải lại server data | Phục hồi record đã SYNCED | Không cứu draft local PENDING |

Không đợi xảy ra sự cố mới hỏi “có rollback được không”. Migration có thể **không đảo ngược được** nếu đã xóa field hoặc gộp thông tin. Dừng staged rollout chỉ ngăn thêm thiết bị update; **không đảo ngược schema trên những thiết bị đã migrate**. Hotfix phải đọc được store đang tồn tại, hoặc có recovery path được phê duyệt.

## 24. Bảo mật và quyền riêng tư trong migration

### 24.1. Không làm lộ credential

Một migration có thể đi qua dữ liệu riêng tư, local auth state, hình ảnh và file paths. Không đưa refresh token/plain secret vào exported schema fixtures, logs, screenshots, WorkManager input hoặc temp file không bảo vệ. Credential nên dùng Android Keystore-backed strategy hoặc iOS Keychain theo threat model.

### 24.2. Account/tenant partition

Nếu v1 chưa lưu account owner, migration không được gán mọi draft cũ cho account vừa login **một cách võ đoán**. Có thể phải quarantine record chưa xác định owner và yêu cầu recovery. Một bản ghi test-A không được xuất hiện ở UI test-B chỉ vì app mở được DB v4.

### 24.3. Encryption/key rotation khác schema migration

- Đổi cột SQL **không tự** mã hóa database.
- Re-encrypt/key rotation có thể cần copy store và key access policy.
- Ciphertext backup có thể không mở được khi Keystore/Keychain access class không tương thích môi trường restore.
- Không giữ key trong DB cần chính key đó để giải mã.
- Khi data retention yêu cầu xóa, migration không được hồi sinh records đã bị xóa trước đó.

### 24.4. File ảnh và URI permission

Android `content://` URI có thể có quyền truy cập giới hạn; iOS security-scoped bookmark/file permission có lifecycle riêng. Nếu chuyển attachment từ legacy URI sang app-private file, xác minh bytes thật đã được copy, checksum/size đúng và link metadata hợp lệ. Nếu không có quyền đọc, giữ draft và hiển thị “Cần chọn lại tệp”, **không tự xóa cả phiếu**.

## 25. Offline-first: migration outbox và operation chưa đồng bộ

Một app khảo sát có thể còn `PENDING` operations sau vài tuần offline. Nếu outbox payload đổi version trong lúc nâng cấp, phải giữ **operation ID, account, base revision, trạng thái retry và tính idempotent**. Không “dọn” các job chưa hoàn tất khi thêm bảng outbox mới.

Ví dụ một operation trước thay đổi:

~~~json
{
  "payloadVersion": 1,
  "operationId": "op-731",
  "draftId": "F-204",
  "note": "Kiểm tra kho",
  "retryCount": 2
}
~~~

Sau upgrade:

~~~json
{
  "payloadVersion": 2,
  "operationId": "op-731",
  "draftId": "F-204",
  "accountId": "test-A",
  "baseRevision": 7,
  "note": "Kiểm tra kho",
  "retryCount": 2
}
~~~

**Không chỉ tự thêm `accountId=test-A` và `baseRevision=7` như ví dụ nếu dữ liệu cũ không chứng minh hai giá trị đó**. Nếu v1 outbox không biết account/revision, cần nguồn tin cậy hoặc policy chặn/reconcile. Bài tập đưa giá trị giả chỉ để chỉ ra điểm cần xác minh.

### 25.1. Những câu hỏi về migration outbox

1. Operation ID giữ nguyên hay đổi? Nếu backend dùng idempotency key, đổi ID có thể tạo duplicate.
2. Status `PENDING` có nghĩa chưa gửi hay chưa nhận ack? Tách outcome unknown.
3. `baseRevision` tìm ở đâu? Nếu không có, không bịa version mới.
4. Retry count/backoff có giữ không để tránh tạo thác requests?
5. Ack đến muộn từ revision cũ được map thế nào?
6. App mới và background worker/process cũ có thể mở store cùng lúc không?
7. Account logout trong khi migration đang chạy phải chặn rò dữ liệu ra sao?

### 25.2. Không gọi HTTP trong transaction schema migration

~~~mermaid
flowchart TD
    Upgrade["App upgrade"] --> Local["Local schema + payload migration"]
    Local --> Validate["Check IDs, account, revision"]
    Validate --> Ready["Database Ready"]
    Ready --> Worker["Schedule network sync"]
    Worker --> Auth{"Current session matches account?"}
    Auth -->|"Yes"| API["Send idempotent operation"]
    Auth -->|"No"| Hold["Keep PENDING, require re-auth"]
    API --> Ack["Ack correct operation + revision"]
    Ack --> Synced["Mark only matching record SYNCED"]
~~~

Không phải có mạng mới migrate được local schema. Backend ack revision 7 **không được** đánh dấu local revision 8 là SYNCED. Migration không tự biến pending work thành server-confirmed work.

## 26. Phát hành có cổng kiểm tra và khả năng phục hồi

| Gate | Cần có | Bằng chứng |
| --- | --- | --- |
| Design | Sơ đồ version graph, mapping, invalid-data policy | Review được phê duyệt |
| Schema | Bảng/cột/FK/index/default chính xác | Exported JSON/models |
| Data | Bất biến, mapping và số liệu kiểm chứng | Fixture assertions |
| Automation | Test các source versions còn hỗ trợ | Test matrix CI |
| Failure injection | Disk full, process crash, partial file | Recovery tests |
| Performance | Không ANR/OOM trên DB lớn | Benchmarks với data giả |
| Security | Backup, keys, account, PII, offline outbox | Privacy/security review |
| Release | Signed build trên device đại diện | QA device run |
| Staged rollout | Failure metrics theo version/OS | Monitoring dashboard |
| Rollback | Kế hoạch hotfix đọc được DB đã migrate | Runbook |

### 26.1. Startup migration có thể chặn UI

Nếu DB cần migrate trước khi repository hoạt động, app có thể hiển thị **“Đang cập nhật dữ liệu cục bộ”** cùng progress có ý nghĩa, không vô hạn. Không thực hiện toàn bộ backfill dữ liệu lớn hoặc copy ảnh trên Main/UI thread. Nếu tách backfill ra background, schema trung gian phải **đọc và ghi được một cách đúng đắn** cho cả dữ liệu đã và chưa chuyển, có checkpoint và không phát dữ liệu sai.

Khi process bị kill giữa transaction, lần mở tiếp theo phải rollback/retry theo khả năng framework. Không hiển thị 100% trước khi commit và kiểm tra store sẵn sàng.

### 26.2. Metrics không ghi PII

~~~text
migration.start(source=2,target=4)
migration.step.completed(from=2,to=3)
migration.step.completed(from=3,to=4)
migration.success(durationMs=...)
migration.failed(step="2-3", category="constraint")
migration.recovery_shown(category="disk_full")
migration.invariant_failure(code="orphan_attachment")
~~~

Tránh log note text, token, raw account IDs, đường dẫn riêng tư, ảnh hoặc SQL dump có dữ liệu người dùng. Dùng mã lỗi ổn định, timings và source→target version, thiết bị/OS ở mức cần thiết theo privacy policy.

## 27. Ma trận kiểm thử qua nhiều phiên bản

Một matrix thực tế bao gồm **schema, dữ liệu, đường đi, OS, failure và offline state**:

| Test | Dữ liệu đầu vào | Điều phải chứng minh |
| --- | --- | --- |
| Cài mới v4 | DB trống | Schema latest, DAO hoạt động |
| 1→2 | v1 có synced 0/1 | Priority mặc định 0, note giữ |
| 2→3 | v2 có các status cũ | PENDING/SYNCED và revision đúng |
| 3→4 | v3 có nhiều account | FK/index/attachments/outbox đúng |
| 1→4 | v1 có Unicode/empty notes | Mọi step, không mất dữ liệu |
| 2→4 | v2 có account A/B | Không nhầm owner |
| 3→4 | v3 có pending operations | Không tự mark SYNCED |
| Fresh v4 vs migrated v4 | Cùng logical records | Bất biến/schema tương đương |
| Unique duplicate legacy | Rows trùng theo constraint mới | Merge/error policy rõ |
| Null/unknown enum | Old data không sạch | Map/fail an toàn, không silently drop |
| Dataset 100k rows | DB lớn | Thời gian hợp lý, không OOM/ANR |
| Disk full | Không còn chỗ copy | Recovery không xóa source |
| Process killed mid-migration | Đang trong transaction | Reopen/rollback hoặc recovery đúng |
| Kill giữa copy file | File ảnh và metadata | Không mất original, dọn orphan |
| Core Data source model v1 | Store v1 thật | Migrate rồi fetch current model |
| SwiftData v1→latest | Store tạo bởi schema cũ | Migration plan hoạt động |
| Encrypted backup restore | Key unavailable | Giải thích/recovery, không wipe |
| Downgrade v4→v3 | DB mới hơn binary | Guard/policy rõ ràng |
| Logout A/login B | Data A còn local | B không thấy A |
| Offline → online sau app update | Outbox old payload | Không gửi duplicate |
| Relaunch sau migration thành công | Schema latest đã commit | Không backfill lần hai |
| Nhiều Android/iOS versions | Device/simulator matrix | Hành vi hỗ trợ được chứng minh |

### 27.1. Fixture nên được tạo như thế nào?

- Dùng **binary hoặc schema version cũ thật** để tạo database/file fixtures có provenance.
- Lưu source version, app build, OS, SQLite/driver, checksum và cách tạo fixture.
- Có fixture trống và fixture chứa dữ liệu giả đủ dạng: Unicode, missing, duplicates, accounts, pending/outbox, attachments.
- Với SQLite/WAL, snapshot phải nhất quán; không copy mỗi main file khi transaction chưa checkpoint.
- Không đưa production customer database dump vào CI/repository.
- Đo trên dữ liệu lớn có hình dạng giống production nhưng hoàn toàn **synthetic**.

### 27.2. Property-based/metamorphic tests hữu ích

Ngoài fixtures cố định, có thể tạo nhiều tổ hợp record hợp lệ:

~~~text
For all valid v1 records:
  migrate(v1) -> v4
  count(v4) == count(v1)
  identity(v4) == identity(v1)
  note(v4) == note(v1)
  status(v4) == mapping(synced(v1))
  priority(v4) == 0

After reopening v4:
  same observable business values
~~~

Tính chất này có thể được kiểm tra bằng generator/fuzzer ở unit/integration layer. Nó giúp phát hiện Unicode/empty/length/duplicates cases mà một fixture ba row không bao phủ. **Không tự test với dữ liệu người dùng thật**.

## 28. Case Study: nâng cấp FieldNotes v1 → v4 có bản nháp offline

### 28.1. Bài toán

Một nhân viên chuẩn bị bản app mới. Database v1 được tạo bởi release cũ; app mới dùng schema v4. Dữ liệu đầu vào gồm bốn row:

~~~text
drafts v1
id        account_id   note                 synced
F-204     test-A       Kiểm tra kho          0
F-205     test-A       Đã chụp ảnh đầu ca    1
F-204-B   test-B       Chỉ của B            0
F-206     test-A       Đường ống 🚰          0
~~~

Kế hoạch:

- **1→2:** thêm `priority INTEGER NOT NULL DEFAULT 0`.
- **2→3:** chuyển `synced` sang `sync_status` và `local_revision`.
- **3→4:** tạo `attachments`, `draft_outbox` và FK/index; **không tự upload**.
- **Latest:** Android Room 3.x và iOS model tương ứng trên hệ riêng, mỗi platform có test migration của chính mình. Đây không phải cùng một SQLite file di chuyển trực tiếp giữa hai hệ điều hành.

### 28.2. Expected output có thể assert

| id | account_id | note | priority | sync_status | local_revision |
| --- | --- | --- | --- | --- | --- |
| F-204 | test-A | Kiểm tra kho | 0 | PENDING | 0 |
| F-205 | test-A | Đã chụp ảnh đầu ca | 0 | SYNCED | 0 |
| F-204-B | test-B | Chỉ của B | 0 | PENDING | 0 |
| F-206 | test-A | Đường ống 🚰 | 0 | PENDING | 0 |

Ở v4, `attachments` và `draft_outbox` có thể **trống hợp lệ** trong fixture này nếu v1 không có metadata job/file cần nhập. Không tự sinh một operation ID giả và đánh dấu đồng bộ. Nếu sản phẩm có outbox v1 tồn tại ở một nơi khác, đó là fixture và data migration bổ sung **phải được đặc tả riêng**.

### 28.3. Assertion kế hoạch

~~~text
ASSERT COUNT(drafts) = 4
ASSERT COUNT(DISTINCT id) = 4
ASSERT note(F-206) = "Đường ống 🚰"
ASSERT account(F-204-B) = "test-B"
ASSERT priority(all records) = 0
ASSERT status(F-205) = "SYNCED"
ASSERT status(F-204) = "PENDING"
ASSERT status(F-204-B) = "PENDING"
ASSERT status(F-206) = "PENDING"
ASSERT local_revision(all records) = 0
ASSERT foreign_key_check() has no violations
ASSERT expected indices and constraints present
ASSERT opening latest DAO/repository succeeds
ASSERT close/reopen retains same business values
~~~

**Các câu ASSERT là contract test dạng pseudocode**, không phải syntax SQLite/Room hoặc XCTest được copy trực tiếp. Kiểm chứng phải đọc từ DB version mới thực sự sau migrate.

### 28.4. Khi v2 có dữ liệu sai

Giả sử một v2 legacy row có `synced=2`. Câu `CASE WHEN synced=1 THEN SYNCED ELSE PENDING END` sẽ chuyển thành PENDING, có thể che bug. Các lựa chọn:

1. **Strict:** fail migration với error recoverable để sản phẩm sửa data policy.
2. **Quarantine:** giữ raw value trong audit/recovery table riêng, không đưa vào sync trực tiếp.
3. **Approved fallback:** map 2 thành status rõ nếu biết ngữ nghĩa từ release cũ, kèm test.
4. **Do not silently drop row** để thỏa constraint mới.

Tùy domain, cần thống kê số bản ghi bất thường trong telemetry nhưng không log nội dung note hoặc PII.

### 28.5. Nếu thiếu dung lượng ở bước 2→3

- Nếu migration nằm trong transaction, SQLite phải rollback theo cơ chế thích hợp, và framework báo failure.
- App không được đánh dấu schema v3/v4 là ready.
- User thấy thông báo có thể khắc phục (giải phóng dung lượng, thử lại) hoặc recovery path.
- Không xóa v1/v2 file hoặc tạo DB mới rỗng để qua startup.
- Test ở lần mở sau cùng file cũ: có thể retry theo policy và vẫn giữ F-204/F-205.

### 28.6. Nếu phải rollback binary sau khi một nhóm đã migrate

Không chỉ revert app v4 về v3: DB v4 có tables/FKs mới, model v3 có thể không mở. Cần phát hành hotfix biết schema v4, hoặc backup/reverse migration có thiết kế và test. Dữ liệu offline không thể “tải lại từ server” nếu chưa từng được upload.

### 28.7. Nhận xét khác biệt Android/iOS

| Mối quan tâm | Android | iOS |
| --- | --- | --- |
| Schema source | Room exported JSON/SQLite DB release cũ | Core Data model versions/SwiftData VersionedSchema |
| Migration runner | Room migrations/SQLiteDriver | Core Data/SwiftData frameworks |
| Test fixtures | MigrationTestHelper + old binary DB test | Old persistent stores + XCTest |
| Atomicity | SQLite transaction khi phù hợp | Persistent store migration stage/manager |
| File attachment | App-private path/content URI grants | App container/security-scoped access |
| Background sync | WorkManager/outbox | Background URLSession/BackgroundTasks phù hợp |
| Encryption key | Keystore-backed strategy | Keychain/file protection |
| Các bất biến nghiệp vụ | Cùng mục tiêu; test theo domain | Cùng mục tiêu; test theo domain |

**Bài học:** khác API ở mỗi hệ điều hành, nhưng **bản ghi hợp lệ, quyền sở hữu, trạng thái offline và cam kết đã lưu** phải được giữ nhất quán.

## 29. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Thay bằng |
| --- | --- | --- |
| Tăng DB version nhưng không có migration path | App crash khi người dùng bỏ qua release | Path graph từ mọi source còn hỗ trợ |
| Chỉ test cài mới v4 | Không phát hiện lỗi old schema | Migration helper + old store fixtures |
| Assert row count là đủ | Note/status/owner có thể sai dù count đúng | Field-level/domain assertions |
| `DROP TABLE` rồi tạo lại không copy | Mất dữ liệu | Create-copy-validate-swap transaction |
| `fallbackToDestructiveMigration` cho user drafts | Xóa offline data | Recovery path và migration đầy đủ |
| Room 2.x imports trộn với Room 3.x | Build/runtime lỗi | Version-specific APIs và tests |
| Không export Room schema history | Không tạo old versions/test auto migration | Persist schema JSON theo release |
| Đổi tên field mà coi là add/drop | Mất hoặc reset giá trị | Rename mapping/spec rõ |
| Backfill dùng giá trị random/today | Dữ liệu không nhất quán | Deterministic mapping |
| Default NOT NULL chọn chỉ để qua SQL | Nghĩa nghiệp vụ sai | Default được product duyệt |
| Bỏ FK/index/triggers khi rebuild | Orphans, query chậm/khác behavior | Tái tạo schema đầy đủ |
| Đặt HTTP sync trong DB migration | Startup phụ thuộc mạng | Persist local, sync sau bằng outbox |
| Không migrate pending operations | Mất dữ liệu chưa gửi | Outbox payload versioning |
| Reset idempotency key của operation cũ | Duplicate server side effects | Giữ ID, đối soát |
| Gán old draft cho active account | Rò quyền riêng tư | Recover/partition theo owner |
| Di chuyển file ảnh rồi xóa nguồn trước | Mất file khi crash | Stage-copy-validate-rename-cleanup |
| Copy SQLite main file khi WAL chưa checkpoint | Fixture/backup thiếu dữ liệu | Snapshot nhất quán |
| Chạy migration dài trên Main/UI thread | ANR, perceived frozen | Background work/ready-state UX |
| Tạo SQLite DB mới sau Core Data load failure | Người dùng thấy dữ liệu biến mất | Recoverable error and preserve store |
| SwiftData custom stage fetch model sai version | Runtime migration failure | Source/destination model-aware stages |
| Chỉ dùng in-memory test cho Core Data | Không thử file migration thực | Store fixture from release cũ |
| Đưa token/PII vào test fixture | Rò dữ liệu | Synthetic data/Keychain policy |
| Không nghĩ tới downgrade | Binary cũ không đọc DB mới | Planned rollback strategy |
| “Dừng rollout” coi như đã rollback DB | Thiết bị đã migrate vẫn ở schema mới | Hotfix capable of opening new schema |
| Không thử disk full | Có thể mất/không mở data | Fault injection và recovery |
| Migration thành công nhưng không reopen | Lỗi metadata/invariants ẩn | Close/reopen assertions |

## 30. Bài tập thực hành

**Bài A — Phân loại version.** App release `4.2` dùng database schema `3`, server REST v1 và draft revision 9. Hãy giải thích ý nghĩa từng version và vì sao không nên dùng app version để xác định schema.

**Bài B — Graph migration.** App mới dùng DB v5, hiện còn người dùng ở v1, v2, v3 và v4. Bạn có `MIGRATION_1_2`, `MIGRATION_2_3`, `MIGRATION_4_5`. Thiếu điều gì, ai bị ảnh hưởng và cần test những đường nào?

**Bài C — SQL transform.** Với v2 có `synced INTEGER NOT NULL`, hãy thiết kế mapping sang `sync_status`, nêu xử lý values 0,1,2, và kế hoạch preserve data.

**Bài D — Room 2.x vs 3.x.** Tại sao một `Migration` nhận `SupportSQLiteDatabase` không thể copy thẳng vào dự án Room 3.x? Phân biệt `SQLiteConnection`, `suspend migrate`, KSP và dependencies.

**Bài E — Schema validation và data assertions.** `runMigrationsAndValidate` cho v1→v4 báo PASS, nhưng note F-204 bị trống. Điều gì còn thiếu trong test? Viết ít nhất bốn assertions trên fixture có Unicode và nhiều account.

**Bài F — Core Data rename.** v1 có field `note`, v2 dùng `description`. Nêu khi nào lightweight migration có thể dùng Renaming ID, khi nào cần mapping/manual.

**Bài G — SwiftData custom migration.** Cần thêm uniqueness constraint cho một field từng chứa duplicates. Vì sao migrate lightweight trực tiếp có thể fail? Đề xuất trình tự deduplicate và test.

**Bài H — JSON file version.** Viết mapping `formatVersion=1` có `synced:Bool` thành `formatVersion=2` có `syncStatus:String`. Nêu cách ghi file atomic, test partial crash và không xóa nguồn sớm.

**Bài I — Outbox.** Một operation `op-731` chưa nhận server ack, app mới đổi payload. Có nên sinh operation ID mới? Nếu backend đã xử lý nhưng ack mất, migration cần bảo vệ điều gì?

**Bài J — Backup/restore.** Android encrypted DB được backup sang máy khác nhưng Keystore key không restore được. User muốn tiếp tục dùng draft offline. Đề xuất chính sách backup, recovery và bảo mật đã được thiết kế trước.

**Bài K — Downgrade.** Một nhóm đã mở app v4 và DB v4, phát hiện bug, công ty muốn quay binary về v3. Vì sao chỉ rollback APK/IPA chưa đủ? Chọn hotfix, reverse migration hoặc policy hỗ trợ và giải thích đánh đổi.

**Bài L — Test matrix.** Với schema v1–v4, liệt kê test fresh install, mọi source→latest, OS/device, disk full, process kill, account switch, file permission và data integrity.

**Bài M — Performance.** DB có 100.000 records và ảnh 2 GB. Một developer đọc toàn bộ rows vào RAM để map từng note. Hãy đề xuất SQL/batch/checkpoint/performance test hợp lý, phân biệt schema migration cần trước startup với backfill có thể trì hoãn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** App release 4.2 là binary; DB schema 3 là layout local; API v1 là server contract; draft revision 9 là business record version. Chúng thay đổi độc lập.
- **B:** Thiếu đường v3→v4; người dùng v1, v2, v3 không tới được v5. Test 1→5, 2→5, 3→5, 4→5 và fresh v5, cùng mỗi step.
- **C:** 0→PENDING, 1→SYNCED nếu business contract xác nhận; 2→validation/quarantine/approved mapping; không âm thầm mất row.
- **D:** Room 3.x nằm trong `androidx.room3`, dùng SQLiteDriver, `suspend migrate(SQLiteConnection)`, KSP. Chọn đúng API theo version; migration library upgrade không nhất thiết tăng DB version.
- **E:** Schema validation không khẳng định data semantics. Assert note, owner, sync status, priority, revision, FK/index và close/reopen. Unicode F-206 phải còn.
- **F:** Renaming ID giúp Core Data infer rename khi model/conditions cho phép; split/complex transform cần mapping/manual test.
- **G:** Constraint mới fail nếu old data trùng. Deduplicate theo rule nghiệp vụ trước khi áp unique, giữ ID/relationships, test nhiều fixtures.
- **H:** Pure mapping, output version=2, note/id/account giữ nguyên, atomic temp replace và re-read; không commit nhiều tệp như transaction chỉ với Data.write.
- **I:** Giữ operation ID theo idempotency contract. Không tự báo SYNCED hoặc gửi duplicate khi outcome unknown; reconcile with server.
- **J:** Backup policies phải xét khả năng khôi phục key; có thể exclude ciphertext và yêu cầu reauth/server rehydrate. Không hứa khôi phục draft offline khi không có key/backup hợp lệ.
- **K:** DB đã migrate không tự quay về. Hotfix phải đọc v4; reverse migration chỉ khi không mất thông tin, hoặc policy cấm downgrade có giải thích.
- **L:** Mỗi source version→latest, fresh install, data fixtures, failure injection, device matrix, account isolation, background/outbox và disk issues.
- **M:** Không load all rows/ảnh vào RAM; SQL transforms/batches theo primary key, isolate files, đo disk/RAM/duration và dùng intermediate safe state nếu backfill tách khỏi startup.

</details>

## 31. Checklist review trước phát hành

**Đặc tả và version history**

- [ ] Có schema version riêng, không phụ thuộc app release version.
- [ ] Đã ghi mọi source versions còn người dùng và các đường nâng cấp đến latest.
- [ ] Room exported JSON/Core Data/SwiftData versioned models được giữ đúng lịch sử.
- [ ] Có kế hoạch xử lý database source quá cũ hoặc mới hơn binary.
- [ ] Mọi field rename/drop/NOT NULL/default/unique đều có business rule được duyệt.

**Triển khai migration**

- [ ] Đúng API Room 2.x hay 3.x; không trộn SQLiteDriver/SupportSQLite sai version.
- [ ] Migrations chạy trong transaction/consistency strategy phù hợp framework.
- [ ] Rebuild table giữ indices, FKs, triggers, views và các defaults được dự kiến.
- [ ] Không destructive fallback cho bản nháp hoặc outbox của người dùng.
- [ ] File attachment dùng staged copy/checksum và reconciliation.
- [ ] Credential có Keychain/Keystore policy, không bị log/backed up sai.
- [ ] Không gọi network trong schema migration; offline vẫn mở được DB.
- [ ] Không reset operation IDs hoặc đồng bộ trạng thái giả.
- [ ] Multiple accounts/tenants không bị lẫn dữ liệu sau update.

**Kiểm thử tự động**

- [ ] Fresh install latest schema chạy bình thường.
- [ ] Test mọi source→latest và individual migration steps.
- [ ] Schema validation PASS **và** dữ liệu field-level assertions PASS.
- [ ] Có old real-store fixtures, không chỉ in-memory fixtures.
- [ ] Có Unicode/empty/NULL/duplicate/invalid enum và nhiều accounts.
- [ ] Có test FK/index, close/reopen, DAO/model mapping.
- [ ] Có test disk full, process kill, retry và interrupted file update.
- [ ] Có test pending outbox, operation ID, server ack revision.
- [ ] Có test backup/restore và downgrade policy theo phạm vi hỗ trợ.
- [ ] Có test performance với dataset đủ lớn và dữ liệu synthetic.

**Phát hành/vận hành**

- [ ] UI có state updating/recovery đúng, không vô hạn spinner hoặc wipe.
- [ ] Có staged rollout và telemetry source→target, fail categories, duration.
- [ ] Có hotfix/rollback plan cho DB đã migrate.
- [ ] Release/TestFlight-like build đã chạy test migration trên device thật đại diện.
- [ ] Team support có hướng dẫn bảo vệ/khôi phục dữ liệu khi migration lỗi.
- [ ] Không đưa production PII/credentials vào fixtures/CI artifacts.
- [ ] Việc migration hoàn tất không bị đồng nhất với việc server đã nhận outbox.
- [ ] Product xác nhận dữ liệu nào có thể xóa/khôi phục và retention policy.

## 32. Tổng kết

- **Migration schema là một hợp đồng bảo toàn dữ liệu**, không chỉ tăng version hoặc chạy vài dòng `ALTER TABLE`.
- **Dữ liệu nhiều phiên bản phải có đường nâng cấp rõ**: 1→2→3→4, 2→3→4, 3→4 và fresh latest đều cần kiểm thử.
- **Schema validation không đủ**: phải chứng minh note, account, revision, sync status, FK/index và file references vẫn đúng.
- **Room 2.x và 3.x có API migration khác nhau**; Core Data lightweight inference và SwiftData `SchemaMigrationPlan` cũng cần kiểm tra theo phiên bản/giới hạn cụ thể.
- **Migration file và database không tự nằm trong cùng một transaction**; dùng staged copy, checksum và recovery cho attachment.
- **Offline outbox là dữ liệu nghiệp vụ**: operation ID, retry state và idempotency không được phá hủy khi thay schema.
- **Disk full, process kill, backup/restore và downgrade** phải có kịch bản recovery đã thiết kế; không xóa database âm thầm.
- **Đặc tả và kiểm thử bằng fixtures cũ** là bằng chứng mạnh nhất cho khả năng upgrade; test database trống không thay được dữ liệu đã phát hành.
- **Rollout và rollback phải nhìn vào schema đã có trên thiết bị**, không chỉ binary version trên cửa hàng ứng dụng.

Mục tiêu cuối cùng không phải “migration chạy xong”, mà là **người dùng mở phiên bản mới và thấy đúng dữ liệu họ đã lưu, kể cả bản nháp ngoại tuyến chưa từng tới server**.

## Tài liệu tham khảo chính thức

- Android Developers — [Migrate Room databases between versions](https://developer.android.com/training/data-storage/room/migrating-db-versions).
- Android Developers — [Migrate from Room 2.x to Room 3.0](https://developer.android.com/training/data-storage/room/migration-2-to-3).
- Android Developers — [Room 3.x releases](https://developer.android.com/jetpack/androidx/releases/room3).
- Android Developers — [Room persistence library](https://developer.android.com/training/data-storage/room).
- Android Developers — [MigrationTestHelper (Room 3.x)](https://developer.android.com/reference/androidx/room3/testing/MigrationTestHelper).
- Android Developers — [MigrationTestHelper (Room 2.x)](https://developer.android.com/reference/androidx/room/testing/MigrationTestHelper).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [DataStore](https://developer.android.com/topic/libraries/architecture/datastore).
- Android Developers — [WorkManager for persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Android Developers — [Android Keystore System](https://developer.android.com/privacy-and-security/keystore).
- SQLite — [ALTER TABLE](https://www.sqlite.org/lang_altertable.html).
- SQLite — [PRAGMA statements](https://www.sqlite.org/pragma.html).
- SQLite — [Transactions](https://www.sqlite.org/lang_transaction.html).
- SQLite — [SQLite backup API](https://www.sqlite.org/backup.html).
- Apple Developer — [Core Data](https://developer.apple.com/documentation/coredata).
- Apple Developer — [Migrating your data model automatically](https://developer.apple.com/documentation/coredata/migrating-your-data-model-automatically).
- Apple Developer — [NSMigrationManager](https://developer.apple.com/documentation/coredata/nsmigrationmanager).
- Apple Developer — [SwiftData](https://developer.apple.com/documentation/swiftdata).
- Apple Developer — [VersionedSchema](https://developer.apple.com/documentation/swiftdata/versionedschema).
- Apple Developer — [SchemaMigrationPlan](https://developer.apple.com/documentation/swiftdata/schemamigrationplan).
- Apple Developer — [MigrationStage](https://developer.apple.com/documentation/swiftdata/migrationstage).
- Apple Developer — [ModelContainer](https://developer.apple.com/documentation/swiftdata/modelcontainer).
- Apple Developer — [FileManager](https://developer.apple.com/documentation/foundation/filemanager).
- Apple Developer — [Keychain Services](https://developer.apple.com/documentation/security/keychain-services).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
