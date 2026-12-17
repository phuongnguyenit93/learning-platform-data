# Kiểm thử các đường nâng cấp từ nhiều phiên bản đã phát hành

Một ứng dụng ghi chú Android dùng **Room** có thể đã được phát hành qua Google Play nhiều lần. Người dùng A cập nhật ứng dụng đều đặn, nhưng người dùng B có thể giữ một phiên bản cũ nhiều tháng rồi mới cập nhật trực tiếp lên bản mới nhất. Cả hai đều mong **những ghi chú đã lưu trên thiết bị vẫn còn nguyên**.

Một migration thành công từ **v4 → v5** không tự chứng minh rằng người dùng đang ở **v1** có thể mở được cơ sở dữ liệu sau khi cập nhật thẳng lên **v5**. Ứng dụng phải có **đường nâng cấp (migration path)** phù hợp từ mọi schema cũ còn được hỗ trợ, và mỗi đường cần được kiểm chứng.

Bài thuộc chương **Nâng cấp dữ liệu** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển Android bằng **Kotlin và Jetpack Compose**, dùng ViewModel/Flow, lưu dữ liệu bằng Room, hoạt động khi mất mạng và đồng bộ bằng WorkManager, kiểm thử trên thiết bị trước khi phát hành Google Play. Trọng tâm ở đây là **kiểm thử các đường nâng cấp Room từ nhiều phiên bản đã phát hành**, kết hợp kiểm tra schema, dữ liệu, logic nghiệp vụ và hành vi thực tế của ứng dụng.

> **Phiên bản tham khảo ngày 15/12/2026:** Ví dụ mã chính dùng họ `androidx.room:room-*:2.8.5` cùng `SupportSQLiteDatabase` và overload tương ứng của `MigrationTestHelper`. Room 2.8.x yêu cầu Android **minSdk 23**. Room 3.x là nhánh artifact/API riêng (ví dụ `androidx.room3:room3-testing`) và có hướng dẫn `SQLiteConnection`/`SQLiteDriver` mới; **không trộn API hoặc phụ thuộc Room 2 với Room 3 trong cùng đoạn ví dụ**. Hãy chọn một bộ phiên bản đồng nhất cho dự án và đối chiếu tài liệu của nhánh đó.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **phiên bản phát hành ứng dụng** và **version schema Room**.
2. Lập danh sách các **schema đã từng đến tay người dùng**, thay vì chỉ giữ schema mới nhất.
3. Xây **đồ thị đường migration** từ các phiên bản cũ tới schema hiện hành.
4. Thiết kế ma trận test `v1 → v5`, `v2 → v5`, `v3 → v5`, `v4 → v5`, cùng các bước liền kề.
5. Hiểu vai trò của JSON **exported schema** và vì sao phải giữ chúng trong version control.
6. Cấu hình `room-testing`, `MigrationTestHelper` và assets schema cho instrumented tests.
7. Tạo database có cấu trúc **đúng phiên bản cũ** trước khi chạy migration.
8. Seed dữ liệu với những cột thực sự tồn tại ở phiên bản đó; không dùng DAO mới cho schema cũ.
9. Chạy `runMigrationsAndValidate` và hiểu giới hạn của bước kiểm tra schema.
10. Viết **data assertions** để kiểm tra nội dung, số dòng, ID, trạng thái archived, owner và pending-sync.
11. Kiểm thử trường hợp có **manual migration**, **auto migration** và đường migration tắt.
12. Xác minh ứng dụng thật đăng ký đầy đủ migration trong `Room.databaseBuilder`.
13. Phát hiện trường hợp migration báo thành công nhưng dữ liệu bị đổi sai, mất ghi chú hoặc mất trạng thái đồng bộ.
14. Kiểm tra các điều kiện biên như Unicode, ghi chú rỗng, bản nháp offline, database lớn và nâng cấp thất bại.
15. Lập kế hoạch CI/release để phiên bản mới không làm mất dữ liệu của người dùng đã bỏ qua nhiều bản cập nhật.

**Kiến thức trước bài:** Kotlin, Room `@Entity`/`@Database`/`@Dao`, SQL `ALTER TABLE`/`CREATE INDEX`, JUnit4 và khái niệm Android instrumented test. Không cần có server thật để thực hành; dữ liệu được tạo cục bộ.

## 2. Vì sao test một migration liền kề là chưa đủ?

Giả sử lịch phát hành có năm phiên bản schema:

```text
v1 ──1→2──► v2 ──2→3──► v3 ──3→4──► v4 ──4→5──► v5
│             │             │             │
└─────────────┴─────────────┴─────────────┴──► bản hiện tại
      Người dùng có thể cập nhật từ bất kỳ phiên bản nào
```

Một người dùng đang ở v1 có thể tải bản ứng dụng mới nhất chứa Room schema v5. Room cần tìm được một chuỗi migration từ **version trong file database trên máy** đến **version của code hiện hành**.

Ví dụ chuỗi bình thường:

```text
v1 → v2 → v3 → v4 → v5
v2      → v3 → v4 → v5
v3           → v4 → v5
v4                → v5
```

Không có bước “bắt buộc phải cài bản ứng dụng v2, v3, v4” để Room chạy migration. Điều cần là bản ứng dụng v5 **đóng gói đủ mã migration** để mở file database cũ.

### 2.1. Khác biệt giữa app version và DB version

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `versionCode` của ứng dụng | 101, 108, 120 | Dùng để quản lý bản phát hành/cập nhật ứng dụng. |
| `@Database(version = ...)` | 1, 2, 3, 4, 5 | Phiên bản của **schema** database Room. |
| `PRAGMA user_version` | 3 | Version schema được ghi trong file SQLite hiện có. |
| JSON schema export | `3.json` | Mô tả schema do Room compiler tạo tại phiên bản tương ứng. |
| `Migration(3, 4)` | 3 → 4 | Một cạnh nâng cấp giữa hai phiên bản database. |

Một bản cập nhật app có thể **không thay đổi schema**, do đó `versionCode` tăng nhưng Room database version giữ nguyên. Ngược lại, mỗi khi schema cần thay đổi tương thích Room, cần quản lý tăng version và migration đúng.

**Không suy ra schema version từ tên APK, tên nhánh Git hoặc versionCode**. Hãy dựa trên `@Database(version)` và schema đã thực sự phát hành.

### 2.2. Rủi ro nếu chỉ kiểm tra v4 → v5

- Migration `1 → 2` bị xóa khi dọn mã vì “quá cũ”.
- Schema export `1.json` không còn trong repository.
- Bước `2 → 3` dùng một cột chỉ được thêm từ v3, nên lỗi khi nâng từ v2.
- Một đường tắt `1 → 5` được thêm nhưng làm mất dữ liệu.
- Room tìm được một chuỗi migration khác với chuỗi mà nhóm đã test.
- Việc thêm cột mới có default đúng ở v4 → v5 nhưng những bản ghi từ v1 lại bị diễn giải sai nghiệp vụ.

Do đó, mỗi phiên bản cũ **đang được hỗ trợ** cần có ít nhất một bài test nâng lên bản hiện tại, cùng các test liền kề và test dữ liệu quan trọng.

## 3. Tình huống xuyên suốt: sổ tay v1 đến v5

Chúng ta dùng **schema giả định** của ứng dụng sổ tay. Những phiên bản dưới đây là **dữ liệu học tập**, không phải lịch phát hành của một ứng dụng thật.

| DB version | Thay đổi đã phát hành | Cột/index mới |
| --- | --- | --- |
| **v1** | Ghi chú cơ bản. | `id`, `title`, `body`, `updatedAtMillis`. |
| **v2** | Người dùng có thể lưu trữ ghi chú. | Thêm `isArchived INTEGER NOT NULL DEFAULT 0`. |
| **v3** | Sổ tay có phạm vi chủ sở hữu. | Thêm `ownerId TEXT NOT NULL DEFAULT 'local'`. |
| **v4** | Tối ưu danh sách của một owner. | Thêm index `idx_notes_owner_recent`. |
| **v5** | Theo dõi bản ghi đang chờ đồng bộ. | Thêm `pendingSync INTEGER NOT NULL DEFAULT 1`. |

**Giả định nghiệp vụ bắt buộc cho bài mẫu:**

- Trước v3, toàn bộ ghi chú được xem là dữ liệu của một hồ sơ cục bộ tên `local`; đó chỉ là tên phân vùng **trong app mẫu**, **không cấp quyền máy chủ**.
- v5 đánh dấu **các ghi chú cũ là đang chờ xử lý đồng bộ** bằng giá trị `1`, để không âm thầm khẳng định chúng đã được server xác nhận. Trước khi thực sự tải lên server, app phải có xác thực/quyền, idempotency và chính sách import/sync phù hợp.
- `id` của mỗi ghi chú là duy nhất và **không đổi** trong toàn bộ lịch sử.
- `updatedAtMillis` là số nguyên `Long` biểu diễn thời gian sửa; các giá trị 100, 200, 300 trong dữ liệu test là **số minh họa**, không phải thời gian thực.

### 3.1. Schema hình dung ở mỗi bản

**v1**:

```sql
CREATE TABLE notes (
    id TEXT NOT NULL PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    updatedAtMillis INTEGER NOT NULL
);
```

**v2** bổ sung:

```sql
ALTER TABLE notes
ADD COLUMN isArchived INTEGER NOT NULL DEFAULT 0;
```

**v3** bổ sung:

```sql
ALTER TABLE notes
ADD COLUMN ownerId TEXT NOT NULL DEFAULT 'local';
```

**v4** bổ sung:

```sql
CREATE INDEX idx_notes_owner_recent
ON notes(
    ownerId ASC,
    isArchived ASC,
    updatedAtMillis DESC,
    id DESC
);
```

**v5** bổ sung:

```sql
ALTER TABLE notes
ADD COLUMN pendingSync INTEGER NOT NULL DEFAULT 1;
```

Đây là mô tả ý tưởng để hiểu lịch sử. Khi kiểm thử bằng `MigrationTestHelper`, hãy **dùng exported schema v1..v5 thật** do Room tạo ở từng phiên bản, không viết lại schema cũ “theo trí nhớ” rồi xem đó là bản đã phát hành.

### 3.2. Ý nghĩa dữ liệu sau mỗi bước

| Bước | Bất biến cần giữ |
| --- | --- |
| v1 → v2 | Mọi ghi chú còn nguyên; `isArchived = false` cho ghi chú v1. |
| v2 → v3 | Trạng thái archived của v2 giữ nguyên; `ownerId = "local"` cho bản ghi cũ. |
| v3 → v4 | Nội dung, owner và archived không thay đổi; index được thêm đúng. |
| v4 → v5 | Ghi chú vẫn còn; `pendingSync = true` cho bản ghi đã tồn tại theo chính sách bài. |
| Bất kỳ v1..v4 → v5 | ID, tiêu đề, body, updated time, các trường đã tồn tại ở nguồn được giữ; các default mới đúng. |

**Lưu ý:** Nếu ứng dụng thật có dữ liệu đã sync, gán tất cả `pendingSync = 1` có thể gây yêu cầu đồng bộ lại. Ví dụ cố ý chọn chính sách bảo thủ để dạy kiểm thử default; sản phẩm phải dùng dữ kiện thực tế để quyết định trạng thái và tránh upload trùng, không copy máy móc.

## 4. Lập đồ thị và ma trận đường nâng cấp

Với schema v5 là đích, các đường cần test gồm:

| Test ID | File bắt đầu | Các cạnh phải khả dụng | Đích |
| --- | --- | --- | --- |
| **UP-01** | v1 | 1→2, 2→3, 3→4, 4→5 | v5 |
| **UP-02** | v2 | 2→3, 3→4, 4→5 | v5 |
| **UP-03** | v3 | 3→4, 4→5 | v5 |
| **UP-04** | v4 | 4→5 | v5 |
| **ADJ-12** | v1 | 1→2 | v2 |
| **ADJ-23** | v2 | 2→3 | v3 |
| **ADJ-34** | v3 | 3→4 | v4 |
| **ADJ-45** | v4 | 4→5 | v5 |

### 4.1. Vì sao cần cả UP và ADJ?

- **ADJ tests** giúp xác định **bước nào** bị lỗi, ví dụ bước thêm index `3→4`.
- **UP tests** kiểm tra việc **xâu chuỗi**, đường đi Room chọn, tác động của các giá trị default và khả năng mở trực tiếp từ bản cũ lên bản hiện tại.
- Một bước riêng thành công không bảo đảm việc ghép tất cả bước sẽ giữ đúng ý nghĩa dữ liệu.
- Một test v1→v5 thành công không chứng minh v3→v5 thành công nếu dữ liệu/schema nguồn v3 khác v1.

### 4.2. Về đường tắt trực tiếp

Room cho phép các migration không nhất thiết chỉ tiến một version. Ví dụ app có:

```kotlin
Migration(2, 5)
```

Khi Room tìm đường từ v2 đến v5, nó **có thể dùng migration 2→5 trực tiếp** thay vì 2→3→4→5. Với các cạnh như vậy, ma trận phải xem xét **đường thực sự được Room chọn** khi đăng ký tất cả migration.

```mermaid
flowchart LR
  V1["v1"] --> V2["v2"]
  V2 --> V3["v3"]
  V3 --> V4["v4"]
  V4 --> V5["v5"]
  V2 -. "đường tắt 2→5" .-> V5
```

**Không test duy nhất đường có lợi nhất trên giấy rồi bỏ đường runtime dùng.** Một test sử dụng đúng `Room.databaseBuilder(...).addMigrations(...)` của sản phẩm sẽ giúp phát hiện khác biệt.

### 4.3. Khi nào có thể ngừng hỗ trợ một version?

Chỉ sau một **quyết định sản phẩm có dữ liệu và chính sách rõ ràng** về những bản cũ không còn đường nâng cấp trực tiếp, chẳng hạn có quy trình xuất/import dữ liệu thay thế, chiến lược nâng nhiều chặng hoặc chính sách khác được thông báo. **Không đơn giản xóa migration cũ vì code đã lâu**; người dùng có thể đã lâu không cập nhật và vẫn có bản nháp chưa đồng bộ.

## 5. Chất lượng migration phải đo ở ba mức

Một test migration đầy đủ xem ít nhất ba lớp:

1. **Schema đúng:** bảng, cột, nullable/default, khóa chính, index, foreign key khớp với schema đích.
2. **Dữ liệu đúng:** số hàng, ID, tiêu đề, body, trạng thái archived/owner/sync, định dạng và quan hệ không bị đổi sai.
3. **Ứng dụng dùng được:** Room DAO, ViewModel/Flow và Compose đọc được ghi chú sau nâng cấp; WorkManager không tự đồng bộ sai tài khoản hoặc làm mất bản nháp.

`MigrationTestHelper.runMigrationsAndValidate` xử lý kiểm tra **schema đích**. Bạn vẫn phải viết **assertion về dữ liệu** và đôi khi cần bài kiểm thử mở database qua cấu hình sản xuất.

### 5.1. “App không crash” là kiểm tra yếu

Giả sử migration chạy:

```sql
UPDATE notes SET title = '';
```

Sau đó schema vẫn đúng: mọi cột, kiểu dữ liệu và index đều còn. Room có thể mở DB không báo lỗi schema nhưng **toàn bộ tiêu đề ghi chú đã mất**.

Vì vậy, test phải đọc lại các bản ghi được seed và so sánh giá trị, không chỉ thấy lệnh migration không ném exception.

### 5.2. Phải kiểm tra cả các giá trị mặc định

Nếu thêm cột không null:

```sql
ALTER TABLE notes
ADD COLUMN pendingSync INTEGER NOT NULL DEFAULT 1;
```

bản ghi cũ cần nhận `pendingSync = 1` theo giả định bài. Nếu migration viết nhầm `DEFAULT 0`, DB vẫn có thể mở được trong một cấu hình schema không được validate đúng, nhưng ứng dụng có thể kết luận “Đã đồng bộ” sai.

Dữ liệu `false/true`, `NULL`, chuỗi Unicode, ID và timestamp là các **bất biến nghiệp vụ** cần được assert.

## 6. Export schema: bằng chứng lịch sử để kiểm thử

Room có thể xuất schema thành tệp JSON ở thời điểm compile, ví dụ:

```text
schemas/
  com.example.notebook.data.NotesDatabase/
    1.json
    2.json
    3.json
    4.json
    5.json
```

Đường dẫn thực tế tùy package, build variant và cấu hình Room Gradle plugin. File `1.json` cần phản ánh **schema đã phát hành v1**, không phải schema v5 được chỉnh sửa rồi đổi tên thành 1.

**Giữ schema JSON trong version control** để:

- Tái tạo database ở một version cũ cho `MigrationTestHelper`.
- Đối chiếu schema giữa các bản phát hành.
- Cung cấp cơ sở cho auto migrations.
- Review những thay đổi như đổi nullable/default, index, khóa ngoại.
- Chạy test migration trên CI kể cả khi source code Entity cũ không còn.

### 6.1. Cấu hình Room Gradle Plugin (Room 2.8.5)

Ví dụ Kotlin DSL **lược giản**, giả định root đã khai báo plugin versions và module đã có Android/Kotlin/KSP:

```kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.devtools.ksp")
    id("androidx.room")
}

room {
    schemaDirectory("$projectDir/schemas")
}

android {
    sourceSets.getByName("androidTest")
        .assets.srcDir("$projectDir/schemas")
}

dependencies {
    val roomVersion = "2.8.5"

    implementation("androidx.room:room-runtime:$roomVersion")
    implementation("androidx.room:room-ktx:$roomVersion")
    ksp("androidx.room:room-compiler:$roomVersion")
    androidTestImplementation(
        "androidx.room:room-testing:$roomVersion"
    )
}
```

**Không sao chép nguyên block này rồi bỏ qua cấu hình plugin ở root và Android test runner.** Nó chỉ minh họa các thành phần liên quan tới migration. `room { schemaDirectory(...) }` phụ thuộc Room Gradle Plugin, không phải block trong `android { ... }`.

Đối với source/test Android, dự án còn cần `androidx.test:runner`, `androidx.test.ext:junit` và JUnit phù hợp. Nếu dùng `runTest` thì cần `kotlinx-coroutines-test`; các test đồng bộ bên dưới không yêu cầu nó.

### 6.2. Vì sao dùng `androidTestImplementation`?

Ví dụ Room 2.x dùng `MigrationTestHelper` cùng `SupportSQLiteDatabase` trong **instrumented test**: chạy trên Android emulator hoặc thiết bị và sử dụng SQLite Android thực tế.

`testImplementation` là scope test JVM cục bộ, có thể phù hợp một số configuration/SQLiteDriver mới hoặc Robolectric. **Không trộn scope theo trí nhớ**: với test Android instrumentation trong bài này, dùng `androidTestImplementation` và đặt class dưới `src/androidTest`.

### 6.3. Schema trong assets của test

`MigrationTestHelper` cần đọc các JSON lịch sử từ assets hoặc một schema directory được cấu hình tương thích. Nếu thiếu `1.json`, lỗi sẽ xảy ra khi yêu cầu tạo DB v1, dù mã migration v1→v2 vẫn tồn tại.

Các schema phải ở đúng vị trí mà helper có thể đọc được. Với build flavors, xác nhận schema directory cho variant đang test và tránh để `debug` nhầm schema của `release`.

### 6.4. Không chỉnh schema JSON cũ bằng tay

Một thao tác không hợp lệ:

1. V5 thiếu `1.json`.
2. Nhóm copy `5.json` thành `1.json`.
3. Test tạo “v1” nhưng thật ra có schema v5.
4. Migration chạy trên một nền sai hoặc test không còn ý nghĩa.

**Cách đúng:** truy xuất lại schema từ bản build/tag đã phát hành hoặc fixture database thật có nguồn gốc rõ; sau đó đưa nó vào quy trình version control/test. Nếu không thể phục hồi dữ liệu/schema lịch sử, cần báo thiếu coverage; không tự chế một lịch sử giả rồi tuyên bố test v1 đã đạt.

## 7. Entity đích ở Room schema v5

Với lịch sử v1..v5 đã chọn, Entity hiện tại:

```kotlin
import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [
        Index(
            value = [
                "ownerId",
                "isArchived",
                "updatedAtMillis",
                "id"
            ],
            orders = [
                Index.Order.ASC,
                Index.Order.ASC,
                Index.Order.DESC,
                Index.Order.DESC
            ],
            name = "idx_notes_owner_recent"
        )
    ]
)
data class NoteEntity(
    @PrimaryKey
    val id: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,

    @ColumnInfo(defaultValue = "0")
    val isArchived: Boolean = false,

    @ColumnInfo(defaultValue = "'local'")
    val ownerId: String = "local",

    @ColumnInfo(defaultValue = "1")
    val pendingSync: Boolean = true
)
```

**Hai kiểu default khác nhau:**

- `val isArchived = false` là default của **Kotlin constructor** khi bạn tự tạo object.
- `@ColumnInfo(defaultValue = "0")` là default thuộc **SQLite schema**, cần khớp SQL `ALTER TABLE`.

Với một migration, default SQL mới quyết định giá trị của **các hàng đã tồn tại**. Không xem default parameter của Kotlin là cách Room tự backfill toàn bộ bảng.

### 7.1. Vì sao mặc định `ownerId = "local"` cần giải thích?

Vì các bản v1/v2 không có tài khoản trong schema, ví dụ chọn namespace `local` để bảo toàn ghi chú cũ và tránh vô tình gán cho một người dùng cloud. Sau upgrade, quy trình đăng nhập/import phải xử lý dữ liệu cũ có chủ ý.

Với sản phẩm thực tế, **không gán toàn bộ dữ liệu cũ cho user đang đăng nhập ở thời điểm nâng cấp** nếu không có bằng chứng quyền sở hữu. Trường `ownerId` liên quan phạm vi dữ liệu và bảo mật, không chỉ kỹ thuật schema.

### 7.2. Khai báo Room database hiện hành

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 5,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

`NotesDao` là DAO trong dự án (ở mục tích hợp sau). Đây là **bản v5 duy nhất** mà source app đang build; các schema cũ được giữ qua JSON export, không cần tạo năm `@Database` production song song.

## 8. Viết từng manual migration đầy đủ

Các migration sau dùng **Room 2.x với `SupportSQLiteDatabase`**, phù hợp khi database builder dùng đường `SupportSQLiteOpenHelper` như ví dụ trong bài.

```kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            ALTER TABLE notes
            ADD COLUMN isArchived INTEGER NOT NULL DEFAULT 0
            """.trimIndent()
        )
    }
}

val MIGRATION_2_3 = object : Migration(2, 3) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            ALTER TABLE notes
            ADD COLUMN ownerId TEXT NOT NULL DEFAULT 'local'
            """.trimIndent()
        )
    }
}

val MIGRATION_3_4 = object : Migration(3, 4) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            CREATE INDEX IF NOT EXISTS idx_notes_owner_recent
            ON notes(
                ownerId ASC,
                isArchived ASC,
                updatedAtMillis DESC,
                id DESC
            )
            """.trimIndent()
        )
    }
}

val MIGRATION_4_5 = object : Migration(4, 5) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            ALTER TABLE notes
            ADD COLUMN pendingSync INTEGER NOT NULL DEFAULT 1
            """.trimIndent()
        )
    }
}
```

### 8.1. Tại sao chia thành những migration liền kề?

- Mỗi thay đổi schema có phiên bản và mục đích rõ.
- Dễ kiểm tra từng bước và tìm lỗi.
- Có thể ghép đường 1→5, 2→5, 3→5, 4→5.
- Những người dùng bỏ qua nhiều APK vẫn có thể mở database cũ bằng cùng bản app mới nhất.

**Không xóa `MIGRATION_1_2` chỉ vì `@Database(version = 5)`**. Mã này vẫn cần thiết khi còn người dùng có file DB v1 và không có đường thay thế tương đương.

### 8.2. Không dùng tên cột hiện tại trong SQL của schema cũ

Ví dụ sai trong `MIGRATION_1_2`:

```sql
UPDATE notes
SET pendingSync = 1;
```

vì v1 chưa có `pendingSync`. Mỗi migration phải dùng cấu trúc **có thật ở version bắt đầu**, thay đổi nó theo hợp đồng đến version kết thúc và không phụ thuộc cột chỉ xuất hiện ở phiên bản sau.

### 8.3. Giữ SQL migration độc lập với constants dễ thay đổi

Tài liệu Room khuyến cáo viết **câu SQL đầy đủ** trong migration thay vì ghép từ constant tên bảng/cột dùng chung với Entity hiện tại. Một refactor đổi tên property ở v6 không được vô tình sửa lại logic lịch sử v1→2.

Migration đã phát hành là một **hợp đồng lịch sử**. Khi cần thay đổi cách nâng từ một phiên bản cũ, phải có test rõ, xem tác động tới người dùng và không làm mất đường nâng cấp đã hoạt động.

### 8.4. Migrations và transaction

Room mở database và chạy các migration trong quy trình nâng schema có quản lý giao dịch phù hợp. Đừng tự gọi nhiều thao tác không được kiểm soát ở ngoài đường mở database rồi coi chúng là một migration nguyên tử. SQL nên **idempotency-aware ở mức thiết kế**, nhưng không giả định `ALTER TABLE ADD COLUMN` chạy nhiều lần trên cùng schema mà không lỗi.

`IF NOT EXISTS` với `CREATE INDEX` không thay thế schema validation: index cùng tên nhưng sai định nghĩa có thể bị bỏ qua nếu bạn không kiểm tra.

## 9. Đăng ký toàn bộ đường migration cho ứng dụng

Tập hợp các bước:

```kotlin
import androidx.room.migration.Migration

val ALL_MIGRATIONS: Array<Migration> = arrayOf(
    MIGRATION_1_2,
    MIGRATION_2_3,
    MIGRATION_3_4,
    MIGRATION_4_5
)
```

Đăng ký vào builder dùng thực tế:

```kotlin
import android.content.Context
import androidx.room.Room

fun provideNotesDatabase(context: Context): NotesDatabase {
    return Room.databaseBuilder(
        context.applicationContext,
        NotesDatabase::class.java,
        "notes.db"
    )
        .addMigrations(*ALL_MIGRATIONS)
        .build()
}
```

Đối tượng database nên được tạo ở app-level container/DI phù hợp, **không** tạo lại mỗi lần `@Composable` recompose hoặc một màn hình mở ra.

### 9.1. Test code có migration chưa chắc builder sản xuất có

Một lỗi điển hình:

- Instrumented test gọi `runMigrationsAndValidate(..., *ALL_MIGRATIONS)` và PASS.
- App production tạo Room bằng một builder khác, quên `addMigrations`.
- Người dùng đang ở v1 cập nhật lên v5 và gặp lỗi “migration required”.

Vì vậy cần một **bài test mở thật bằng builder của ứng dụng**, hoặc cấu hình cung cấp cùng tập migration từ một nơi đáng tin cậy.

### 9.2. Không dùng destructive migration làm lối thoát mặc định

`fallbackToDestructiveMigration` có thể cho Room tái tạo database khi thiếu migration theo điều kiện cấu hình, gây mất ghi chú cục bộ và bản nháp chưa đồng bộ. Với một sổ tay offline-first, mất dữ liệu là hậu quả nghiêm trọng.

Bài chọn **không bật destructive fallback**. Nếu có đường nâng cấp không được hỗ trợ, ứng dụng cần được phát hiện trước phát hành và có phương án sản phẩm rõ ràng thay vì âm thầm xóa bản ghi.

## 10. Chuẩn bị `MigrationTestHelper` trong `androidTest`

Lớp test nằm ở nguồn instrumented tests, ví dụ `src/androidTest/java/.../NotesMigrationTest.kt`.

```kotlin
import androidx.room.testing.MigrationTestHelper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesMigrationTest {

    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        NotesDatabase::class.java
    )

    private val migrations = ALL_MIGRATIONS

    // Các @Test tiếp theo đặt trong class này.
}
```

Đây là constructor `MigrationTestHelper` dành cho **Room 2.x Android với `SupportSQLiteDatabase`**. Không trộn nó với overload nhận `SQLiteDriver` rồi lại gọi hàm khác dạng trả `SQLiteConnection`.

### 10.1. `createDatabase(name, version)` làm gì?

```kotlin
val db = helper.createDatabase("migration-v1", 1)
```

Helper đọc **schema export version 1** và tạo DB có cấu trúc v1. Nhờ đó bài test không cần chứa class `NoteEntityV1` hoặc RoomDatabase v1 đang build song song.

Sau khi tạo DB cũ, hãy:

1. Chèn dữ liệu thử bằng **SQL phù hợp với version cũ**.
2. Đóng kết nối.
3. Gọi helper chạy migration tới version mới.
4. Đọc lại và assert dữ liệu.

**Đừng dùng `NotesDao` v5 để seed DB v1**: DAO được compiler sinh cho schema v5, còn v1 chưa có owner/archived/pending columns.

### 10.2. `runMigrationsAndValidate` kiểm tra gì?

Với overload đang dùng:

```kotlin
helper.runMigrationsAndValidate(
    databaseName,
    5,
    true,
    *ALL_MIGRATIONS
)
```

- `databaseName`: cùng tên DB đã tạo bằng `createDatabase`.
- `5`: schema đích.
- `true`: trong overload này, kiểm tra chặt hơn việc có table ngoài schema khai báo (`validateDroppedTables`).
- `*ALL_MIGRATIONS`: các migration mà thuật toán chọn đường có thể dùng.

Room sẽ chạy các bước cần thiết và **xác minh schema kết thúc** khớp schema export đích. Nhưng helper **không biết** rằng `title = "Họp nhóm"` là dữ liệu phải bảo toàn, nên bạn phải assert riêng.

### 10.3. `validateDroppedTables = true` có giống runtime hoàn toàn không?

Không nhất thiết. Khi true, helper có thể coi bảng ngoài schema khai báo là lỗi; tài liệu Room mô tả hành vi runtime cho phép bỏ qua một số bảng ngoài danh sách ở một số cấu hình. Đây là chế độ test chặt hữu ích để phát hiện bảng dư sau migration.

Nếu ứng dụng có bảng/trigger ngoài Room được quản lý có chủ ý, cần xem xét kỳ vọng và chọn chế độ validation phù hợp; đừng đơn giản chuyển thành `false` để che việc migration để lại bảng tạm sai.

## 11. Test đường v1 → v5 với dữ liệu thật của schema cũ

Khai báo test trong class ở mục 10:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue

@Test
fun version1To5_preservesLegacyNote() {
    val dbName = "migration-from-v1"

    helper.createDatabase(dbName, 1).apply {
        execSQL(
            """
            INSERT INTO notes(
                id, title, body, updatedAtMillis
            ) VALUES (?, ?, ?, ?)
            """.trimIndent(),
            arrayOf(
                "note-01",
                "Ghi chú tiếng Việt",
                "Bản nháp chưa đồng bộ",
                100L
            )
        )
        close()
    }

    helper.runMigrationsAndValidate(
        dbName,
        5,
        true,
        *migrations
    ).use { db ->
        db.query(
            """
            SELECT id, title, body, updatedAtMillis,
                   isArchived, ownerId, pendingSync
            FROM notes
            WHERE id = ?
            """.trimIndent(),
            arrayOf("note-01")
        ).use { cursor ->
            assertTrue(cursor.moveToFirst())
            assertEquals("note-01", cursor.getString(0))
            assertEquals("Ghi chú tiếng Việt", cursor.getString(1))
            assertEquals(
                "Bản nháp chưa đồng bộ",
                cursor.getString(2)
            )
            assertEquals(100L, cursor.getLong(3))
            assertEquals(0, cursor.getInt(4))
            assertEquals("local", cursor.getString(5))
            assertEquals(1, cursor.getInt(6))
            assertEquals(false, cursor.moveToNext())
        }
    }
}
```

### 11.1. Test trên thực sự chứng minh những gì?

- Có thể **tạo DB v1** từ schema đã export.
- Room tìm được đường đi từ **1 → 5** trong tập migration.
- Schema sau nâng cấp đáp ứng validation của Room.
- Bản ghi cũ không bị xóa.
- Unicode tiếng Việt và body không bị mất.
- `updatedAtMillis` giữ giá trị.
- Cột mới `isArchived` nhận `0` (false).
- `ownerId` nhận `"local"`.
- `pendingSync` nhận `1` (true) theo chính sách bài.
- Không xuất hiện bản ghi trùng với `id = "note-01"` trong query kết quả.

### 11.2. Chưa chứng minh những gì?

Bài test **chưa** chứng minh:

- Ứng dụng với database lớn nâng cấp nhanh.
- Toàn bộ ghi chú của tất cả owner được bảo toàn.
- Mọi foreign key/trigger/index đều đúng về dữ liệu nghiệp vụ.
- Một bản APK cũ thực sự ghi cùng schema/export mà test đang đọc.
- ViewModel/Compose mở đúng màn hình sau nâng cấp.
- WorkManager đồng bộ an toàn với server.

Cần thêm các lớp test ở những mục tiếp theo; **một test PASS không thay thế ma trận**.

## 12. Tạo dữ liệu seed đúng cho từng phiên bản

Mỗi DB version **có tập cột khác nhau**. Nếu bạn seed dữ liệu v2 bằng câu lệnh chèn `ownerId`, test sẽ thất bại trước khi migration chạy — lỗi fixture chứ không phải lỗi migration.

Chúng ta quy định **một bản ghi đại diện riêng cho từng ca**:

| Version bắt đầu | ID | Title | archived có từ nguồn? | owner có từ nguồn? |
| --- | --- | --- | --- | --- |
| v1 | `note-01` | Ghi chú tiếng Việt | Chưa có | Chưa có |
| v2 | `note-02` | Đã lưu trữ | **1** | Chưa có |
| v3 | `note-03` | Ghi chú tài khoản A | **0** | `user-a` |
| v4 | `note-04` | Ghi chú tài khoản B | **1** | `user-b` |

Sau nâng lên v5:

| Ca | isArchived | ownerId | pendingSync |
| --- | --- | --- | --- |
| v1→5 | 0 | `local` | 1 |
| v2→5 | 1 | `local` | 1 |
| v3→5 | 0 | `user-a` | 1 |
| v4→5 | 1 | `user-b` | 1 |

**Không cộng dồn** các dữ liệu của bốn ca khi so sánh: mỗi ca tạo file database riêng. Một người dùng thật có thể có nhiều dòng; bài thử sau có thể mở rộng seed nhiều dòng trong *mỗi* nguồn độc lập.

### 12.1. Hàm seed có nhận biết schema version

```kotlin
import androidx.sqlite.db.SupportSQLiteDatabase

fun seedOneLegacyNote(
    db: SupportSQLiteDatabase,
    fromVersion: Int
) {
    when (fromVersion) {
        1 -> db.execSQL(
            """
            INSERT INTO notes(
                id, title, body, updatedAtMillis
            ) VALUES (?, ?, ?, ?)
            """.trimIndent(),
            arrayOf(
                "note-01",
                "Ghi chú tiếng Việt",
                "Bản nháp v1",
                100L
            )
        )

        2 -> db.execSQL(
            """
            INSERT INTO notes(
                id, title, body, updatedAtMillis,
                isArchived
            ) VALUES (?, ?, ?, ?, ?)
            """.trimIndent(),
            arrayOf(
                "note-02",
                "Đã lưu trữ",
                "Nội dung v2",
                200L,
                1
            )
        )

        3 -> db.execSQL(
            """
            INSERT INTO notes(
                id, title, body, updatedAtMillis,
                isArchived, ownerId
            ) VALUES (?, ?, ?, ?, ?, ?)
            """.trimIndent(),
            arrayOf(
                "note-03",
                "Ghi chú tài khoản A",
                "Nội dung v3",
                300L,
                0,
                "user-a"
            )
        )

        4 -> db.execSQL(
            """
            INSERT INTO notes(
                id, title, body, updatedAtMillis,
                isArchived, ownerId
            ) VALUES (?, ?, ?, ?, ?, ?)
            """.trimIndent(),
            arrayOf(
                "note-04",
                "Ghi chú tài khoản B",
                "Nội dung v4",
                400L,
                1,
                "user-b"
            )
        )

        else -> error(
            "Version nguồn chưa có fixture: " + fromVersion
        )
    }
}
```

**Đặc điểm:**

- `v1` chỉ dùng bốn cột thực sự có từ v1.
- `v2` đã có `isArchived` nhưng chưa có `ownerId`.
- `v3/v4` có owner; vẫn chưa có `pendingSync`.
- Mỗi ca seed một bản ghi với giá trị nhận biết được.
- Dùng `execSQL(sql, bindArgs)` thay cho phép cộng chuỗi với input người dùng; tránh SQL injection và lỗi escaping.

### 12.2. Vì sao không dùng một câu `INSERT INTO notes VALUES (...)`?

Khi số cột thay đổi giữa các version, `INSERT ... VALUES` không nêu tên cột dễ bị lỗi sai số lượng/thứ tự và khó đọc khi migration mở rộng.

**Luôn ghi rõ tên cột** trong fixture lịch sử:

```sql
INSERT INTO notes(id, title, body, updatedAtMillis)
VALUES (?, ?, ?, ?);
```

Nhờ vậy bạn nhìn ngay được fixture v1 hợp lệ hay đang vô tình dùng cột của version sau.

## 13. Test mọi version cũ lên version hiện hành

Thêm một test chạy trên **bốn database riêng**. Đây là trọng tâm của bài:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue

@Test
fun everyReleasedSchemaUpgradesToVersion5() {
    for (fromVersion in 1..4) {
        val dbName = "upgrade-from-v" + fromVersion

        helper.createDatabase(
            dbName,
            fromVersion
        ).apply {
            seedOneLegacyNote(this, fromVersion)
            close()
        }

        helper.runMigrationsAndValidate(
            dbName,
            5,
            true,
            *migrations
        ).use { db ->
            db.query(
                """
                SELECT id, title, body,
                       isArchived, ownerId,
                       pendingSync, updatedAtMillis
                FROM notes
                """.trimIndent()
            ).use { cursor ->
                assertTrue(
                    "v" + fromVersion + " phải còn một note",
                    cursor.moveToFirst()
                )

                val expectedId = "note-0" + fromVersion
                assertEquals(
                    expectedId,
                    cursor.getString(0)
                )

                // Bản ghi cũ chưa từng có pendingSync:
                assertEquals(1, cursor.getInt(5))

                // Chỉ có đúng một dòng trong mỗi fixture.
                assertEquals(false, cursor.moveToNext())
            }
        }
    }
}
```

Test này bảo đảm **mỗi version bắt đầu có đường nâng lên v5**, nhưng nó chỉ assert một phần dữ liệu. Cần mở rộng kiểm tra archived/owner/title/body/timestamp cho từng ca bằng kỳ vọng ở mục 12.

### 13.1. Vì sao file name phải khác cho mỗi ca?

`MigrationTestHelper.createDatabase(name, version)` có thể xóa/tạo lại file database theo tên được truyền. Nếu dùng một tên cho nhiều ca rồi quên cô lập hoặc seed lại, test có thể bị phụ thuộc trạng thái của lượt chạy trước.

Cách rõ ràng là dùng:

```text
upgrade-from-v1
upgrade-from-v2
upgrade-from-v3
upgrade-from-v4
```

Mỗi test có tên và fixture riêng, dễ đọc log khi một version bị lỗi.

### 13.2. Một vòng lặp test chưa phải report chi tiết

JUnit báo một test `everyReleasedSchemaUpgradesToVersion5` PASS/FAIL. Nếu v3 thất bại, log exception phải giúp biết **version nguồn**; nên thêm message/đặt tên có ngữ cảnh.

Nếu dự án cần báo cáo độc lập mỗi version trong CI, tạo **bốn @Test** riêng hoặc dùng JUnit parameterized tests, thay vì một vòng lặp duy nhất. Bài chọn vòng lặp để dễ thấy nguyên tắc không bỏ sót version.

### 13.3. Bổ sung assertion theo phiên bản

```kotlin
private fun expectedArchive(fromVersion: Int): Int =
    when (fromVersion) {
        1 -> 0
        2 -> 1
        3 -> 0
        4 -> 1
        else -> error("Unsupported source version")
    }

private fun expectedOwner(fromVersion: Int): String =
    when (fromVersion) {
        1, 2 -> "local"
        3 -> "user-a"
        4 -> "user-b"
        else -> error("Unsupported source version")
    }
```

Trong test v1..v4 ở trên, khi cursor đang ở dòng đầu, bổ sung:

```kotlin
assertEquals(
    expectedArchive(fromVersion),
    cursor.getInt(3)
)
assertEquals(
    expectedOwner(fromVersion),
    cursor.getString(4)
)
```

Các assertion này là **đoạn mở rộng đặt trước `cursor.moveToNext()`** của test mục 13, không phải một chương trình Kotlin riêng. Chúng xác nhận default và dữ liệu đã có trước migration không bị đổi sai.

## 14. Kiểm thử từng bước liền kề để tìm lỗi

Test mọi nguồn lên đích giúp bảo đảm đường dài, nhưng nếu `v1→5` lỗi, bạn cần biết **cạnh nào** bị hỏng.

### 14.1. Kiểm tra bước thêm cột archived

```kotlin
@Test
fun migration1To2_addsArchivedWithoutLosingNotes() {
    val dbName = "adjacent-1-2"

    helper.createDatabase(dbName, 1).apply {
        seedOneLegacyNote(this, 1)
        close()
    }

    helper.runMigrationsAndValidate(
        dbName,
        2,
        true,
        MIGRATION_1_2
    ).use { db ->
        db.query(
            "SELECT title, isArchived FROM notes"
        ).use { cursor ->
            assertTrue(cursor.moveToFirst())
            assertEquals(
                "Ghi chú tiếng Việt",
                cursor.getString(0)
            )
            assertEquals(0, cursor.getInt(1))
            assertEquals(false, cursor.moveToNext())
        }
    }
}
```

### 14.2. Kiểm tra bước thêm index 3→4

```kotlin
@Test
fun migration3To4_keepsRowsAndCreatesIndex() {
    val dbName = "adjacent-3-4"

    helper.createDatabase(dbName, 3).apply {
        seedOneLegacyNote(this, 3)
        close()
    }

    helper.runMigrationsAndValidate(
        dbName,
        4,
        true,
        MIGRATION_3_4
    ).use { db ->
        db.query(
            "PRAGMA index_list('notes')"
        ).use { cursor ->
            val nameColumn = cursor.getColumnIndexOrThrow("name")
            var found = false

            while (cursor.moveToNext()) {
                if (cursor.getString(nameColumn) ==
                    "idx_notes_owner_recent"
                ) {
                    found = true
                }
            }

            assertTrue("Thiếu index v4", found)
        }

        db.query(
            "SELECT title, ownerId FROM notes"
        ).use { cursor ->
            assertTrue(cursor.moveToFirst())
            assertEquals(
                "Ghi chú tài khoản A",
                cursor.getString(0)
            )
            assertEquals("user-a", cursor.getString(1))
        }
    }
}
```

### 14.3. Còn 2→3 và 4→5 thì sao?

Tạo thêm hai test tương tự:

- **2→3:** assert bản ghi `note-02` còn archived = 1 và ownerId mới = `local`.
- **4→5:** assert bản ghi `note-04` còn ownerId = `user-b`, archived = 1, pendingSync mới = 1.

Không chỉ kiểm tra trường vừa thêm; ghi chú cũ phải **giữ các trường đã có**. Một migration có thể thêm cột đúng nhưng làm mất các dòng nếu viết sai SQL.

### 14.4. Test liền kề chưa đủ khi có đường tắt

Nếu đăng ký thêm `MIGRATION_2_5`, test `2→3`, `3→4`, `4→5` đều có thể PASS, nhưng runtime chọn `2→5` làm thay đổi khác. Vì vậy **ma trận test tất cả version nguồn tới version hiện tại** luôn cần được cập nhật khi đồ thị migration thay đổi.


## 15. Test mở database bằng đường xây dựng của ứng dụng

`MigrationTestHelper` bảo đảm một tập migration đủ để đưa schema cũ tới schema đích. Nhưng app có thể đang đăng ký migration ở **một nơi khác**, hoặc dùng những builder khác nhau cho debug/release.

Một kiểm thử bổ sung quan trọng:

1. Tạo DB v2 từ exported schema.
2. Seed ghi chú archived với các giá trị đã biết.
3. Đóng kết nối.
4. Mở **file đó** thông qua `Room.databaseBuilder` theo cấu hình thực tế.
5. Truy vấn qua DAO hoặc SupportSQLite và xác minh dữ liệu.

### 15.1. Ví dụ mở lại DB bằng Room thực

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue

@Test
fun runtimeBuilderOpensVersion2Database() {
    val context =
        ApplicationProvider.getApplicationContext<Context>()
    val dbName = "runtime-from-v2"

    helper.createDatabase(dbName, 2).apply {
        seedOneLegacyNote(this, 2)
        close()
    }

    val db = Room.databaseBuilder(
        context,
        NotesDatabase::class.java,
        dbName
    )
        .addMigrations(*ALL_MIGRATIONS)
        .build()

    try {
        // Dùng SupportSQLite backend của bài Room 2.x.
        db.openHelper.readableDatabase.query(
            "SELECT id, title, isArchived, ownerId, pendingSync FROM notes"
        ).use { cursor ->
            assertTrue(cursor.moveToFirst())
            assertEquals("note-02", cursor.getString(0))
            assertEquals("Đã lưu trữ", cursor.getString(1))
            assertEquals(1, cursor.getInt(2))
            assertEquals("local", cursor.getString(3))
            assertEquals(1, cursor.getInt(4))
        }
    } finally {
        db.close()
    }
}
```

Đây là một **instrumented test**. Kết nối `readableDatabase` và query đồng bộ cần chạy ngoài main/UI thread của ứng dụng sản xuất; Android test runner trong ví dụ thực thi thân test ngoài luồng UI theo cấu hình thông thường. Không sao chép query đồng bộ này vào `@Composable`.

**Khuyến nghị mở rộng:** Đừng copy cấu hình builder trong test theo trí nhớ. Tạo **factory dùng chung** cho app và test, cho phép tiêm tên file database/test directory nếu cần, để đảm bảo test sử dụng đúng danh sách migration mà bản phát hành đóng gói.

### 15.2. Test runtime khác helper ở đâu?

| `MigrationTestHelper` | Mở qua `Room.databaseBuilder` |
| --- | --- |
| Tạo đúng schema cũ từ JSON. | Sử dụng cách ứng dụng tạo Room thực. |
| Có overload validate schema đích. | Room thực thi migration khi mở DB. |
| Dễ thử trực tiếp từng cạnh hoặc ma trận. | Dễ phát hiện builder thiếu migration, sai DB name/driver. |
| Dùng SQL để seed DB cũ. | Có thể dùng DAO mới sau khi nâng cấp thành công. |
| Không tự kiểm tra mọi hành vi UI. | Có thể nối tiếp kiểm thử DAO/Flow/Compose. |

**Nên có cả hai.** Một bộ test chạy `runMigrationsAndValidate` bằng tay nhưng app không đăng ký migration trong builder vẫn có thể để lọt lỗi phát hành.

### 15.3. Nếu app dùng `SQLiteDriver` mới

Room 2.7+ và các nhánh mới có API `SQLiteConnection`/`SQLiteDriver`; `MigrationTestHelper` cũng có constructor nhận driver/file và overload `createDatabase(version)`, `runMigrationsAndValidate(version, migrations)` trả `SQLiteConnection`.

**Đừng sử dụng `database.openHelper` từ ví dụ SupportSQLite khi runtime thật đã chuyển hoàn toàn sang một driver không có đường tương thích thích hợp.** Khi chọn driver mới, hãy viết lại cả test helper lẫn cách truy cập database theo API cùng nhánh, đồng thời cân nhắc wrapper tương thích nếu dự án đang chuyển đổi dần.

Ví dụ định hướng theo tài liệu mới:

```kotlin
// Phác thảo API cho cách tiếp cận SQLiteDriver,
// không ghép với overload SupportSQLite ở các mục trước:
//
// val helper = MigrationTestHelper(
//     instrumentation = instrumentation,
//     databaseClass = NotesDatabase::class,
//     driver = AndroidSQLiteDriver(),
//     file = instrumentation.targetContext
//         .getDatabasePath("driver-migration-test")
// )
// val old = helper.createDatabase(1)
// old.close()
// val upgraded = helper.runMigrationsAndValidate(
//     5,
//     listOf(MIGRATION_1_2, MIGRATION_2_3,
//            MIGRATION_3_4, MIGRATION_4_5)
// )
// upgraded.close()
```

Mẫu trong comment chỉ để **phân biệt họ API**, không phải test hoàn chỉnh chạy cùng những migration dùng `SupportSQLiteDatabase` ở mục 8. Tham khảo tài liệu tương ứng trước khi chọn driver và implement signature `Migration.migrate`.

## 16. Auto migration và manual migration trong cùng lịch sử

Room có hai cách tạo migration:

- **Manual migration:** bạn viết SQL/logic để thay đổi schema và dữ liệu.
- **Auto migration:** Room compiler sinh một phần migration từ schema lịch sử, có thể dùng `AutoMigrationSpec` để giải quyết rename/delete hoặc các trường hợp mơ hồ.

Ví dụ **thay thế** bước `4→5` bằng auto migration (không dùng đồng thời với manual của bài nếu không có mục đích đặc biệt):

```kotlin
import androidx.room.AutoMigration
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 5,
    exportSchema = true,
    autoMigrations = [
        AutoMigration(from = 4, to = 5)
    ]
)
abstract class AutoMigrationNotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

Đây là **biến thể độc lập để học khái niệm**, không phải lớp bạn cần thêm song song vào bản chạy chính. Nó chỉ có thể biên dịch nếu schema export version 4/5 và thay đổi thực tế được Room hỗ trợ.

### 16.1. Phải có schema lịch sử để sinh auto migration

Room không thể suy ra cấu trúc v4 nếu bạn chỉ có Kotlin Entity v5. Auto migration cần dữ liệu schema của hai phía; mất `4.json` có thể làm compiler không tạo được migration.

### 16.2. Khi nào auto migration không đủ?

Các trường hợp cần cân nhắc manual SQL hoặc `AutoMigrationSpec`:

- Đổi tên bảng/cột mà compiler chưa biết nên hiểu là rename hay delete/add.
- Chia một bảng thành hai bảng.
- Gộp nhiều cột hoặc chuyển dữ liệu phức tạp.
- Biến đổi kiểu dữ liệu kèm validation.
- Ánh xạ ownerId theo quy tắc không thể suy ra từ schema.
- Tính pendingSync từ các trạng thái cũ thay vì một default chung.

**Một auto migration tạo schema đúng không bảo đảm backfill hợp nghĩa.** Bạn vẫn cần data assertions như manual migration.

### 16.3. Manual và auto có cùng cạnh thì sao?

Khi cùng khai báo migration thủ công và tự động cho một cặp version, **Room ưu tiên manual migration**. Vì vậy:

1. Kiểm tra đồ thị migration mà bản app đăng ký.
2. Test với **cấu hình thực sự chạy**.
3. Không cho rằng test auto migration đang được dùng nếu runtime có manual migration cùng cạnh.
4. Khi xóa manual để chuyển sang auto, chạy lại toàn bộ test từ các version cũ.

### 16.4. `AutoMigrationSpec` không phải biện pháp sửa dữ liệu tùy tiện

`@RenameColumn`/`@DeleteColumn` giúp Room hiểu các thay đổi schema mơ hồ; `onPostMigrate` có thể thực hiện công việc bổ sung theo API tương ứng. Nhưng một việc như chuẩn hóa ID hoặc hợp nhất dữ liệu nhiều bảng cần được thiết kế và kiểm thử riêng, không lén chuyển nghiệp vụ phức tạp vào hook mà không có fixture.

## 17. Data assertions: những bất biến không được bỏ qua

Sau một migration, schema có thể đúng nhưng **nội dung đã sai**. Hãy xây bộ assertion theo nghiệp vụ, không chỉ `COUNT(*) > 0`.

### 17.1. So sánh số lượng và tập ID

Trước migration, seed:

```text
note-01
note-02
note-03
```

Sau migration, kiểm tra:

- Số bản ghi còn là **3**.
- Tập ID là `{note-01, note-02, note-03}`.
- Không có ID trùng, ID bị đổi hoặc bản ghi tự sinh ngoài ý định.
- Mọi bản ghi có nội dung tương ứng.

SQL có thể dùng:

```sql
SELECT COUNT(*) FROM notes;
SELECT id FROM notes ORDER BY id;
SELECT COUNT(DISTINCT id) FROM notes;
```

Với `id` là PRIMARY KEY, SQLite đã cưỡng chế uniqueness, nhưng kiểm tra tập ID vẫn giúp phát hiện một bản ghi bị xóa và một bản ghi khác được thêm, làm `COUNT(*)` không đổi.

### 17.2. Bảo toàn Unicode và nội dung đa dòng

Một fixture cần có:

```text
Tiêu đề: "Kế hoạch học Kotlin – buổi sáng"
Nội dung:
"Dòng một: tiếng Việt có dấu.
Dòng hai: thử emoji 🌿 và ký tự Unicode."
```

Khi migration có rename/copy table, SQL sai có thể làm mất dấu, bỏ dòng, cắt chuỗi hoặc thay null/empty. Hãy so sánh **đúng chuỗi**, không chỉ kiểm tra không rỗng.

### 17.3. Null và chuỗi rỗng không giống nhau

Nếu phiên bản cũ từng cho phép `body = NULL`, phiên bản mới chuyển thành `NOT NULL`, cần chính sách:

- Đổi null thành chuỗi rỗng có được chấp nhận không?
- Có giữ thông tin “không có body” riêng không?
- Có bản ghi nào không thể migrate vì schema có ràng buộc mới không?
- Có cần ghi lại số lượng bản ghi đã backfill không?

Không tự gán `DEFAULT ''` rồi xem như đúng cho mọi cột. Default phải phản ánh nghiệp vụ; một migration có thể hợp lệ về SQLite nhưng sai hợp đồng dữ liệu.

**Trong bài mẫu v1**, `body` đã `NOT NULL` nên không có ca null từ v1. Đây là ví dụ mở rộng khi ứng dụng thật có lịch sử khác.

### 17.4. Kiểm tra archived, owner và pendingSync

Với ví dụ v1..v5:

| Dữ liệu nguồn | Sau nâng cấp v5 | Vì sao quan trọng |
| --- | --- | --- |
| v1 chưa có isArchived | `false` | Không tự ẩn ghi chú cũ. |
| v2 có archived = true | Vẫn `true` | Không làm mất lựa chọn của người dùng. |
| v3 có ownerId = user-a | Vẫn `user-a` | Không trộn dữ liệu giữa tài khoản. |
| v4 có ownerId = user-b | Vẫn `user-b` | Giữ danh tính phân vùng. |
| v1..v4 chưa có pendingSync | `true` theo giả định bài | Không đánh dấu “đã đồng bộ” khi thiếu xác nhận. |

Không được kết luận “mọi thứ bình thường” nếu số hàng đúng nhưng tất cả `isArchived` đều chuyển về 0, vì UI sẽ hiển thị lại các ghi chú người dùng đã lưu trữ.

### 17.5. Kiểm tra thời gian và thứ tự

- `updatedAtMillis` vẫn giữ giá trị cũ.
- Index thêm ở v4 không sửa timestamp.
- Query danh sách sau nâng cấp cần `ORDER BY updatedAtMillis DESC, id DESC` nếu sản phẩm yêu cầu thứ tự ổn định.
- Dữ liệu có hai ghi chú cùng timestamp phải dùng tie-breaker theo ID.

Một test migration không chỉ cần verify dữ liệu SQL, mà có thể kiểm tra DAO mới hiển thị danh sách theo chính sách hiện hành.

## 18. Schema validation không phải kiểm thử hành vi của ứng dụng

Room có thể xác minh cấu trúc schema khớp JSON cuối, nhưng **ViewModel/Compose và WorkManager có thể dùng dữ liệu sai cách** sau upgrade.

### 18.1. Từ database lên DAO

DAO hiện hành:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
          AND isArchived = 0
        ORDER BY updatedAtMillis DESC, id DESC
        """
    )
    fun observeActiveNotes(
        ownerId: String
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE id = :id
        LIMIT 1
        """
    )
    suspend fun findById(id: String): NoteEntity?
}
```

Sau migration, những truy vấn này phải đọc được record mới theo owner. Nhưng một ghi chú v1 sẽ có `ownerId = "local"` chứ **không tự** chuyển sang `user-a` khi người dùng đăng nhập.

Nếu UI chỉ query `ownerId = "user-a"` sau nâng cấp, ghi chú local có thể **không hiển thị** dù bản ghi vẫn còn trong Room. Đây là lỗi **chính sách hiển thị/import**, không phải dữ liệu bị mất vật lý.

### 18.2. Từ Room `Flow` tới ViewModel/Compose

```mermaid
flowchart TD
    A["File Room schema v1/v2/v3/v4"] --> B["Migration path → schema v5"]
    B --> C["Room DAO / Flow"]
    C --> D["NotesViewModel"]
    D --> E["Jetpack Compose list/detail"]
    B --> W["WorkManager sync policy"]
    W --> F["Backend với kiểm tra quyền / idempotency"]
```

Một bài test tích hợp nên xác nhận:

1. Mở DB cũ qua builder thật.
2. Room DAO mới đọc được ghi chú.
3. ViewModel phát trạng thái có dữ liệu.
4. Compose hiển thị đúng nội dung và trạng thái archived.
5. Nếu dữ liệu nằm trong phân vùng `local`, UI có cách hiển thị/chuyển đổi theo chính sách đã định.
6. Worker không gửi bản ghi cũ lên sai tài khoản chỉ vì `pendingSync = true`.

### 18.3. Không tự động enqueue WorkManager khi migration chạy

Migration thực hiện công việc **nâng schema và dữ liệu cục bộ**. Nó không nên:

- Bắt đầu đồng bộ mạng dài hạn.
- Tạo UI/Activity.
- Phụ thuộc token từ một màn hình đang mở.
- Gửi dữ liệu lên server trước khi database đã mở thành công.
- Lặp lại công việc nền không có idempotency.

Khi app hoàn tất nâng cấp và dữ liệu đã sẵn sàng, các tầng phù hợp mới quyết định khi nào enqueue unique work để đồng bộ.

## 19. Trường hợp âm tính: migration sai phải bị phát hiện

Kiểm thử tốt không chỉ bao gồm đường thành công. Hãy thử những lỗi có khả năng xuất hiện khi refactor hoặc viết SQL.

| Mã | Lỗi cố ý | Loại test nên phát hiện |
| --- | --- | --- |
| NEG-01 | Thiếu `MIGRATION_1_2` nhưng vẫn yêu cầu v1→5. | Không tìm được đường migration. |
| NEG-02 | `MIGRATION_2_3` thêm `ownerId` nullable thay vì NOT NULL. | Schema validation v3/v5. |
| NEG-03 | `MIGRATION_4_5` dùng `DEFAULT 0` thay cho 1. | Schema validation/default và data assertion. |
| NEG-04 | `MIGRATION_3_4` tạo index sai tên hoặc sai hướng. | Schema validation/PRAGMA index. |
| NEG-05 | SQL làm rỗng tất cả title nhưng giữ schema. | **Data assertion**, không chỉ schema. |
| NEG-06 | Thao tác copy bảng quên một số dòng archived. | Count/ID/archived assertions. |
| NEG-07 | Bật destructive fallback và quên migration. | Runtime upgrade test/data preservation. |
| NEG-08 | Tạo DB v1 bằng schema mới giả danh. | Kiểm tra exported schema lịch sử. |
| NEG-09 | Test truyền đủ migrations nhưng production builder không đăng ký. | Runtime-builder test. |
| NEG-10 | Test chỉ v1→5; v3→5 không có/không được kiểm. | Ma trận bắt đầu từ mọi version. |
| NEG-11 | Chuyển ownerId cũ thành user hiện tại mà không có quyền. | Assertion quyền/phân vùng và test nghiệp vụ. |
| NEG-12 | Worker sync đánh dấu dữ liệu đã đẩy dù server lỗi. | Sync integration test, không chỉ Room schema. |

### 19.1. Ví dụ cố ý thiếu cạnh

```kotlin
// MÔ PHỎNG THIẾU CẠNH 1→2, KHÔNG DÙNG PRODUCTION.
val incomplete = arrayOf(
    MIGRATION_2_3,
    MIGRATION_3_4,
    MIGRATION_4_5
)

// Nếu xuất phát từ v1, không có đường 1→5.
// Test phải kỳ vọng nâng cấp thất bại, không âm thầm
// mở database rỗng.
```

Có thể dùng một test âm tính để xác nhận hệ thống không chấp nhận tập migration thiếu cạnh. Tuy nhiên, **đừng phụ thuộc nguyên văn exception message**: thông điệp và loại ngoại lệ cụ thể có thể khác theo Room version/driver. Quan trọng là không có một đường nâng cấp hợp lệ bị bỏ qua mà dữ liệu người dùng bị xóa im lặng.

### 19.2. Vì sao không coi crash là “test hữu ích nhất”?

Nếu app mở DB cũ rồi crash vì thiếu migration, ít nhất dữ liệu có thể vẫn còn trên đĩa, nhưng người dùng không sử dụng được ứng dụng. Đó **không phải kết quả phát hành chấp nhận được**.

Test âm tính giúp xác nhận guard/diagnostic; còn mục tiêu chính của release là mọi đường nâng cấp được hỗ trợ đều PASS trước khi phát hành.

### 19.3. Đừng dùng `DROP TABLE` để chữa schema mismatch

Nếu schema không khớp, nguyên nhân có thể là thiếu cột/index, sai default hoặc migration áp dụng nhầm phiên bản. Thay bằng:

```sql
DROP TABLE notes;
```

để tạo bảng mới có thể làm mất toàn bộ ghi chú. Không sửa lỗi này bằng “xóa database và thử lại” trừ khi bạn đang làm trên **database test tạm** và không phải dữ liệu người dùng.

## 20. Nhiều bảng, khóa ngoại và dữ liệu quan hệ

Ví dụ sổ tay cơ bản chỉ có bảng `notes`. Nhưng ứng dụng thực tế có thể có:

- `folders`: thư mục ghi chú.
- `tags`: nhãn.
- `note_tag_cross_ref`: bảng liên kết nhiều–nhiều.
- `attachments`: tệp đính kèm và metadata.
- `sync_queue`: hàng đợi thao tác cần đồng bộ.

Khi thay schema, test cần **bảo toàn quan hệ**, không chỉ bảng `notes`.

### 20.1. Một migration tách bảng

Giả sử phiên bản cũ có cột `folderName` ngay trên `notes`. Phiên bản mới tách thành:

```text
folders(id, name)
notes(id, folderId, ...)
```

Một migration đúng cần:

1. Tạo bảng `folders` với schema đúng.
2. Chèn các folder tương ứng từ giá trị cũ.
3. Tạo bảng notes mới với `folderId`.
4. Sao chép từng ghi chú sang đúng folder.
5. Kiểm tra không mất ghi chú nào và không có tham chiếu folder không tồn tại.
6. Xử lý giá trị folder rỗng/null theo chính sách.
7. Tạo lại index, trigger và foreign keys đúng.
8. Chỉ loại bảng cũ khi dữ liệu đã được chuyển an toàn trong migration transaction.

Test phải seed ít nhất hai folder và nhiều note ở nguồn, rồi assert mapping từng note sau nâng cấp.

### 20.2. PRAGMA và truy vấn kiểm tra integrity

```sql
PRAGMA foreign_key_check;
PRAGMA integrity_check;
PRAGMA index_list('notes');
PRAGMA table_info('notes');
PRAGMA user_version;
```

Ý nghĩa:

- `foreign_key_check` tìm vi phạm quan hệ khóa ngoại.
- `integrity_check` kiểm tra tính nhất quán cấu trúc SQLite theo phạm vi lệnh.
- `index_list` liệt kê chỉ mục.
- `table_info` xem cột và default/nullable.
- `user_version` là version schema SQLite đang ghi nhận.

**Không dùng kết quả `integrity_check = ok` làm bằng chứng mọi dữ liệu nghiệp vụ chính xác.** Một ghi chú bị đổi tiêu đề trái ý vẫn có thể là dữ liệu SQLite hoàn toàn hợp lệ.

### 20.3. Khóa ngoại và thứ tự migration

Khi bảng mới có foreign key, bạn phải có thứ tự tạo/copy dữ liệu thích hợp. Room/SQLite có thể áp dụng transaction, foreign key enforcement và các thao tác rebuild table theo ngữ cảnh. Không tự bật/tắt `PRAGMA foreign_keys` trong migration mà không hiểu cách SQLite thực thi bên trong transaction.

Với migration thay đổi foreign key phức tạp, hãy nghiên cứu chiến lược `CREATE TABLE new + INSERT SELECT + DROP/RENAME` theo hướng dẫn SQLite, và kiểm tra `foreign_key_check` sau nâng cấp.

## 21. Trường hợp dữ liệu biên và quy mô lớn

**Fixture một dòng** rất tốt để dạy API, nhưng không đủ để chứng minh migration an toàn với dữ liệu thật.

### 21.1. Danh sách dữ liệu biên cần thử

| Dữ liệu | Nguy cơ |
| --- | --- |
| 0 ghi chú | Migration giả định luôn có dòng sẽ lỗi. |
| 1 ghi chú | Kiểm tra trường hợp tối thiểu. |
| 10.000+ ghi chú | Migration có thể chậm, tăng I/O/dung lượng. |
| Body rất dài | Tốn bộ nhớ khi copy hoặc tạo bảng mới. |
| Tiếng Việt có dấu và emoji | Encode/copy sai gây mất dữ liệu. |
| Body rỗng hợp lệ | Không được tự biến thành null/lỗi. |
| Timestamp trùng nhau | Không mất thứ tự ổn định theo ID. |
| Ghi chú archived | Không bị reset sai trạng thái. |
| Ghi chú pending sync | Không bị đánh dấu đã sync hoặc xóa. |
| Nhiều owner | Không trộn quyền sở hữu. |
| Attachment có đường dẫn | Không làm mất tham chiếu tới tệp. |
| Database gần đầy dung lượng | CREATE INDEX/copy bảng có thể thất bại. |

### 21.2. Đo migration trên DB lớn

Chạy trên các **database test/fixture**, không tự động thử trên dữ liệu người dùng thật khi chưa có quy trình sao lưu/phục hồi:

- Lập một bộ dữ liệu có kích thước giống người dùng thực.
- Tạo database tại v1, v2, v3, v4 bằng bản schema tương ứng.
- Đo thời gian mở/migrate lên v5.
- Kiểm tra dung lượng file, bộ nhớ và I/O.
- Thử thiết bị Android/tốc độ lưu trữ khác nhau trong phạm vi hỗ trợ.
- Đánh giá thời gian cold start: việc mở database có thể xảy ra trước khi UI hiện.
- Ghi thời gian, cấu hình thiết bị, version SQLite/Room và số hàng.

**Không báo “nhanh hơn X%” nếu chưa thực sự đo.** Bài hướng dẫn phương pháp, không cung cấp kết quả benchmark giả.

### 21.3. Transaction không làm biến mất yêu cầu về dung lượng

Một migration có thể được thực thi trong transaction để tránh nửa chừng làm hỏng schema, nhưng việc sao chép bảng/tạo index vẫn cần dung lượng tạm hoặc WAL/journal tùy chế độ.

Nếu thiết bị gần đầy:

- Migration có thể thất bại khi không còn chỗ ghi.
- Ứng dụng phải xử lý việc không mở được DB một cách có kiểm soát.
- Không được tự xóa bản nháp để “giải phóng” trước khi có quyết định người dùng/chính sách phù hợp.
- Trước release, cần kiểm tra tỷ lệ người dùng có file DB lớn và thiết kế đường nâng cấp có chi phí chấp nhận được.

### 21.4. Kiểm tra khi migration bị gián đoạn

Có thể mô phỏng app process bị kết thúc khi nâng cấp trong môi trường test riêng, nhưng kết quả phụ thuộc SQLite journal/transaction và thời điểm ngắt. Kỳ vọng cơ bản là không có **cơ sở dữ liệu ở trạng thái nửa schema** mà app vẫn xem như hợp lệ.

Tránh thiết kế migration dài có side effect ngoài database (gửi mạng, xóa file đính kèm) nếu những side effect đó không rollback cùng transaction.

## 22. File DB thật của bản phát hành và schema JSON: dùng cả hai

`MigrationTestHelper` tạo DB cũ **từ schema JSON**, rất tốt để kiểm thử đường cấu trúc. Nhưng đôi khi database thật của người dùng cũ có chi tiết lịch sử mà fixture mô phỏng chưa phản ánh:

- SQLite trigger được tạo ở runtime.
- Dữ liệu đi qua một bug cũ.
- Một quá trình migration cũ chỉ chạy ở một số thiết bị.
- Văn bản/kiểu dữ liệu thực tế khác dữ liệu seed mẫu.
- Có cột hoặc index do SQL thủ công tạo không được quản lý đúng.

### 22.1. Vì sao nên có golden fixtures?

Một **golden database fixture** là file SQLite được tạo bằng bản ứng dụng phát hành cũ, chứa **dữ liệu test tổng hợp** đã biết. Khi chạy test, copy fixture vào thư mục test rồi mở bằng code app hiện hành.

Ưu điểm:

- Phản ánh trạng thái database mà một bản build cũ thật sự tạo.
- Bổ sung cho schema JSON, nhất là với lịch sử phức tạp.
- Phát hiện khác biệt phát sinh từ logic runtime cũ.

Nhược điểm:

- Phải duy trì fixture theo version/variant.
- File fixture có thể lớn và cần quy trình bảo mật.
- Không thay thế schema export hoặc test từng edge.

**Tuyệt đối không dùng database sao chép từ thiết bị người dùng có dữ liệu riêng tư** làm fixture đưa vào repository/CI. Chỉ dùng dữ liệu tổng hợp hoặc đã được xử lý theo quy trình cho phép, bảo đảm không còn thông tin nhận dạng.

### 22.2. Bài test từ file cũ thực

Quy trình:

1. Dùng APK/bản source cũ trong môi trường test, tạo ghi chú tổng hợp.
2. Đóng app/database đúng cách rồi lưu fixture test.
3. Tại test của bản mới, copy fixture thành file DB thử nghiệm.
4. Mở bằng `Room.databaseBuilder` hiện hành, cùng migration thật.
5. Đọc dữ liệu, kiểm tra schema và bất biến.
6. Đảm bảo fixture DB không bị sửa trực tiếp trong repository sau mỗi lần chạy.

Nếu app dùng SQLite WAL, quá trình chụp/copy cần có quy trình SQLite backup/checkpoint phù hợp để không lấy file DB thiếu các giao dịch còn trong WAL. Không chỉ copy file `.db` trong lúc ứng dụng đang ghi.

### 22.3. Thử cả cài mới và nâng cấp

Một bản app mới có hai con đường tạo DB:

- **Fresh install:** Room tạo trực tiếp schema v5.
- **Upgrade install:** Room nâng schema v1/v2/v3/v4 lên v5.

Hai database sau khi mở cần đáp ứng **cùng schema v5**, dù dữ liệu bên trong khác nhau. Test “cài mới v5” không thay thế test “upgrade từ v1/v2/v3/v4”.

## 23. Bản nháp, dữ liệu offline và WorkManager sau nâng cấp

Nâng schema thành công phải giữ đúng trạng thái nghiệp vụ. Với ứng dụng ghi chú offline-first:

```text
Room v1..v4
  └── ghi chú chưa chắc đã đồng bộ
         │
         ▼
Room migration → v5
         │
         ├── giữ nội dung và ID
         ├── giữ archived/owner khi đã có
         └── gán pendingSync theo chính sách cũ→mới
                    │
                    ▼
            Repository/WorkManager
            quyết định lúc đồng bộ
```

### 23.1. Không đồng nhất “migration xong” và “đã đồng bộ”

Một DB chuyển từ `user_version = 2` sang `5` không có nghĩa nội dung đã được gửi lên server. `pendingSync` là **trạng thái riêng**, và WorkManager có thể thực thi sau khi app mở, có kết nối và người dùng đã xác thực.

### 23.2. Đừng gán dữ liệu cũ vào tài khoản hiện tại thiếu xác minh

Nếu v1/v2 chưa có ownerId, ví dụ đặt `local`. Sau khi người dùng đăng nhập, ứng dụng có thể cung cấp một quy trình **import/sync có xác nhận** để đưa dữ liệu vào tài khoản phù hợp. Migration schema không nên tự động tuyên bố mọi ghi chú lịch sử thuộc tài khoản đang đăng nhập trên thiết bị dùng chung.

### 23.3. WorkManager có thể chạy lại

Một worker có thể được retry hoặc được lên lịch lại. Nếu `pendingSync = true` với nhiều ghi chú cũ, backend cần cơ chế idempotent/upsert theo ID hoặc hợp đồng tương ứng để tránh tạo ghi chú trùng khi retry.

Migration test cần xác nhận dữ liệu chưa bị đánh dấu `pendingSync = false` một cách sai lệch; **sync test** riêng cần xác nhận gửi lên server đúng một nghiệp vụ dù worker có thể thực thi lại.

### 23.4. Room Flow không phải test migration

`Flow<List<NoteEntity>>` của DAO sẽ đọc dữ liệu từ database sau khi Room mở thành công. Nhưng một test chỉ kiểm tra “Flow phát ra list không rỗng” không đủ vì có thể:

- Thiếu ghi chú archived.
- Sai owner.
- Title/body bị sửa.
- PendingSync bị reset.
- ID bị đổi.

Hãy assert dữ liệu ở tầng SQL/DAO trước, rồi mới test ViewModel và Compose ở cấp tích hợp.

## 24. Ma trận kiểm thử phát hành và CI

Một bản phát hành có Room schema v5 nên có **gate kiểm thử** rõ trước khi phát hành lên Google Play.

### 24.1. Ma trận đề xuất

| ID | Xuất phát | Đích | Phạm vi |
| --- | --- | --- | --- |
| U1 | schema v1 | v5 | Toàn bộ chuỗi, data preservation. |
| U2 | schema v2 | v5 | Archived giữ nguyên. |
| U3 | schema v3 | v5 | Owner giữ nguyên. |
| U4 | schema v4 | v5 | Index/schema và pendingSync. |
| E12 | v1 | v2 | Default archived. |
| E23 | v2 | v3 | Default owner. |
| E34 | v3 | v4 | Index đúng, dữ liệu nguyên. |
| E45 | v4 | v5 | Default pending sync. |
| R2 | v2 | v5 | Mở lại bằng builder production. |
| F5 | Cài mới | v5 | Schema mới tạo đúng. |
| M1 | v1/v2/v3/v4 | v5 | Không mất ID, body, owner, archived. |
| L1 | DB lớn | v5 | Theo dõi thời gian, dung lượng, lỗi I/O. |
| D1 | Dữ liệu Unicode/empty | v5 | Bảo toàn byte/text theo hợp đồng. |
| O1 | Dữ liệu offline | v5 | Không đồng bộ sai, không mất bản nháp. |
| X1 | Thiếu cạnh (trong test âm tính) | v5 | Không được coi upgrade rỗng là thành công. |

Đây là các test **có mục đích khác nhau**. Không gộp hết vào một `@Test` duy nhất khiến khó xác định version nào hỏng.

### 24.2. Chạy ở giai đoạn nào?

- **Khi thay đổi Entity/DAO/schema:** chạy unit tests và migration tests.
- **Trước merge:** CI kiểm tra schema JSON mới có trong diff, không bị ghi đè schema cũ.
- **Trước release candidate:** instrumented migration matrix trên môi trường Android phù hợp.
- **Khi thêm migration đường tắt:** chạy lại mọi start version để xem đường Room chọn.
- **Khi đổi driver/Room version:** chạy lại cùng ma trận vì API migration, query planner hoặc semantics schema validation có thể thay đổi.
- **Trước rollout rộng:** test upgrade từ APK cũ trên thiết bị QA với dữ liệu tổng hợp, kể cả trường hợp không có mạng.

### 24.3. Nguồn version nào được đưa vào ma trận?

Nguồn danh sách nên đến từ **lịch sử schema đã phát hành thực tế** và chính sách hỗ trợ của sản phẩm, không chỉ các version còn được nhắc trong code hiện tại.

Một bảng review có thể ghi:

```text
DB version | Release đã có | Schema JSON | Fixture | Test → latest
1          | Có            | Có          | Có      | PASS
2          | Có            | Có          | Có      | PASS
3          | Có            | Có          | Có      | PASS
4          | Có            | Có          | Có      | PASS
5          | Bản mới       | Có          | Fresh   | PASS
```

**PASS ở đây chỉ là định dạng bảng mẫu**, không phải kết quả kiểm thử thực tế của dự án đang biên soạn. Khi chưa chạy test, phải ghi `NOT RUN`/`PENDING` trung thực.

### 24.4. Thực hành review migration như code quan trọng

Một checklist review có thể yêu cầu:

- SQL đúng schema nguồn và schema đích.
- Không có `DROP TABLE` không được giải thích.
- Không có destructive fallback với dữ liệu không thể phục hồi.
- Default và backfill có lý do nghiệp vụ.
- Migration được thêm vào tập dùng bởi app.
- Exported schema cũ giữ nguyên; schema mới được commit.
- Test các đường từ bản cũ còn hỗ trợ tới bản hiện hành.
- Có kiểm tra dữ liệu, không chỉ schema.
- Có phương án khôi phục khi một release candidate lỗi.
- Có đánh giá ảnh hưởng performance và offline-sync.

## 25. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Test tạo v1 thất bại vì không có schema. | Thiếu `1.json` trong assets/schema history. | Khôi phục schema export lịch sử; cấu hình đường dẫn cho helper. |
| Test 4→5 PASS, 1→5 FAIL. | Thiếu/sai migration 1→2 hoặc bước trước 4. | Kiểm tra đồ thị đường đi và các test ADJ. |
| Mọi test helper PASS nhưng app update crash. | Builder production không đăng ký cùng migration. | Dùng factory cấu hình chung và runtime-builder test. |
| Room báo schema mismatch. | Sai nullable/default/index/foreign key/table. | So sánh Entity/schema JSON/SQL migration đúng version. |
| Schema đúng nhưng ghi chú rỗng. | Migration làm mất dữ liệu hoặc test chưa có assertion. | Seed dữ liệu có ý nghĩa và assert giá trị sau upgrade. |
| Archived mất sau v2→5. | Backfill/UPDATE reset trạng thái cũ. | Assert archived, không áp default lên dữ liệu đã tồn tại. |
| Owner user-a thành local. | Migration gán owner bất kể bản ghi đã có owner. | Chỉ default cho bản ghi từ schema chưa có owner. |
| App hiển thị không có ghi chú sau upgrade. | UI chỉ query owner cloud, còn ghi chú cũ ở `local`. | Kiểm tra dữ liệu Room và chính sách import/display. |
| Ghi chú chưa sync bị đánh dấu synced. | Default pendingSync sai. | Kiểm tra bất biến dữ liệu và sync policy. |
| Migration auto không chạy như nghĩ. | Manual migration cùng cạnh được ưu tiên. | Xem config và test đúng đường được chọn. |
| Migration đường tắt thay đổi kết quả. | Room dùng 2→5 thay vì chuỗi 2→3→4→5. | Test tất cả nguồn với bộ migration thực tế. |
| Chỉ có test từ v1. | Bỏ qua điểm xuất phát v2/v3/v4. | Ma trận theo mọi version đã phát hành. |
| Test giả lập v1 nhưng chứa cột v5. | Tạo fixture từ schema sai. | Dùng helper với `1.json` thật, seed theo cột v1. |
| Khi upgrade, database biến mất. | Destructive migration được bật. | Tắt fallback nếu không có phương án dữ liệu an toàn; thêm migration. |
| DB lớn upgrade rất lâu. | Copy bảng/index tốn I/O; thiết bị gần đầy. | Đo trên fixture lớn, tối ưu SQL và kế hoạch release. |
| Một vài bản ghi mất quan hệ folder. | Copy table/join sai mapping. | Test foreign key, tập ID và toàn vẹn quan hệ. |
| Test phụ thuộc thứ tự chạy. | Các ca dùng chung DB name/fixture và không reset. | Mỗi ca DB riêng, đóng connection, seed độc lập. |
| CI PASS nhưng bản release khác build variant. | Schema assets/build flavor khác nhau. | Xác minh schema theo variant được phân phối. |
| Test chạy bằng Room 3 code trên Room 2 dependencies. | Trộn artifact/API khác nhánh. | Đồng bộ một phiên bản/họ API, dùng helper overload phù hợp. |
| Báo đã đồng bộ khi mới migrate DB. | Lẫn nâng schema với xác nhận server. | Đồng bộ và quyền sở hữu có chính sách riêng. |

### 25.1. Quy trình chẩn đoán theo thứ tự

Nếu người dùng nâng app và gặp lỗi liên quan Room:

1. File DB cũ có `PRAGMA user_version` bằng bao nhiêu?
2. Phiên bản đó đã từng được phát hành không?
3. Có schema JSON/fixture đáng tin cho version nguồn không?
4. Room database hiện hành đang ở version nào?
5. Đồ thị migration có đường từ version nguồn tới đích không?
6. Runtime builder có đăng ký đủ migrations không?
7. Có đường tắt được chọn thay chuỗi liền kề không?
8. SQL nào lỗi, thuộc cạnh nào?
9. Schema validation báo sai cột/default/index/foreign key gì?
10. Bản ghi có còn nguyên khi query trực tiếp SQLite không?
11. Nếu còn dữ liệu, UI đang lọc theo owner/archived đúng không?
12. PendingSync có phản ánh chính sách dữ liệu offline không?
13. Có dùng destructive fallback hoặc đường DB khác không?
14. Nếu chỉ lỗi trên thiết bị thật, khác biệt Android/SQLite/driver/schema variant là gì?
15. Có đủ dung lượng và kết nối file/WAL hợp lệ trong quá trình mở DB không?

Tách các bước này giúp không nhầm **mất vật lý dữ liệu**, **mismatch schema**, **thiếu migration** và **UI lọc sai**.

## 26. Bài thực hành: kiểm thử từ bốn bản cũ lên bản hiện tại

**Bối cảnh:** Nhóm phát triển ứng dụng sổ tay Android đã phát hành Room DB v1, v2, v3 và v4. Bản sắp phát hành dùng **Room schema v5**. Yêu cầu là bảo đảm cập nhật trực tiếp từ **bất kỳ phiên bản cũ nào** vẫn giữ nguyên ghi chú và trạng thái liên quan.

**Giả định:** Sử dụng các bảng/cột và chính sách default đã mô tả ở mục 3. Các con số timestamp là **giá trị giả định**.

### 26.1. Dữ liệu seed của các ca độc lập

| Ca | Source version | Ghi chú | Tiêu đề | isArchived ở nguồn | ownerId ở nguồn |
| --- | --- | --- | --- | --- | --- |
| C1 | v1 | `note-01` | Ghi chú tiếng Việt | Chưa có cột | Chưa có cột |
| C2 | v2 | `note-02` | Đã lưu trữ | 1 | Chưa có cột |
| C3 | v3 | `note-03` | Ghi chú tài khoản A | 0 | `user-a` |
| C4 | v4 | `note-04` | Ghi chú tài khoản B | 1 | `user-b` |

Tương ứng:

- `updatedAtMillis` của `note-01` = **100**.
- `updatedAtMillis` của `note-02` = **200**.
- `updatedAtMillis` của `note-03` = **300**.
- `updatedAtMillis` của `note-04` = **400**.
- `body` lần lượt là `"Bản nháp v1"`, `"Nội dung v2"`, `"Nội dung v3"`, `"Nội dung v4"`.
- Tất cả DB nguồn chưa có `pendingSync`.
- Trong chính sách ví dụ, nâng lên v5 gán `pendingSync = 1` cho hàng cũ.

**Mỗi ca C1..C4 có một file DB riêng.** Không gom bốn hàng vào cùng một DB v1 rồi gọi đó là “test nhiều phiên bản”.

### 26.2. Nhiệm vụ bắt buộc

1. Liệt kê các thay đổi schema giữa v1, v2, v3, v4 và v5.
2. Vẽ đồ thị migration; chỉ rõ các cạnh cần thiết.
3. Kiểm tra `1.json` đến `5.json` có tồn tại và phản ánh đúng lịch sử.
4. Cấu hình `androidTest` và `room-testing` cùng họ Room 2.x đang dùng.
5. Khai báo bốn manual migration `MIGRATION_1_2`, `MIGRATION_2_3`, `MIGRATION_3_4`, `MIGRATION_4_5`.
6. Đăng ký `ALL_MIGRATIONS` trong builder production.
7. Tạo DB từ v1 bằng `MigrationTestHelper`, seed `note-01`, nâng tới v5.
8. Đọc lại id, title, body, timestamp, archived, owner, pendingSync.
9. Lặp lại cho v2, v3 và v4 với fixture tương ứng.
10. Thử ít nhất hai bước liền kề riêng (ví dụ 1→2 và 3→4).
11. Mở một DB cũ qua `Room.databaseBuilder` như app production.
12. Kiểm tra tên index v4 vẫn có ở v5 bằng `PRAGMA index_list`.
13. Bổ sung dữ liệu body nhiều dòng và tiếng Việt có dấu.
14. Thử ca thiếu một migration (chỉ trên DB test) để hiểu thông báo lỗi.
15. Xác nhận không dùng destructive fallback.
16. Giải thích Room/Flow/Compose vẫn đọc cùng dữ liệu sau nâng cấp, và tại sao WorkManager không được tự gửi dữ liệu sai owner.
17. Mô tả cách mở rộng test với DB lớn và golden fixture từ bản cũ.

### 26.3. Bảng ghi kết quả

| ID | Đường nâng cấp | Kỳ vọng | Quan sát thực | PASS/FAIL |
| --- | --- | --- | --- | --- |
| UP-01 | v1→v5 | `note-01` còn; archived=0, owner=local, pending=1. | [Điền] | [Điền] |
| UP-02 | v2→v5 | `note-02` còn; archived=1, owner=local, pending=1. | [Điền] | [Điền] |
| UP-03 | v3→v5 | `note-03` còn; archived=0, owner=user-a, pending=1. | [Điền] | [Điền] |
| UP-04 | v4→v5 | `note-04` còn; archived=1, owner=user-b, pending=1. | [Điền] | [Điền] |
| ADJ-12 | v1→v2 | Thêm archived=0; không mất note. | [Điền] | [Điền] |
| ADJ-23 | v2→v3 | Thêm owner=local; archived giữ nguyên. | [Điền] | [Điền] |
| ADJ-34 | v3→v4 | Có index; note/owner giữ nguyên. | [Điền] | [Điền] |
| ADJ-45 | v4→v5 | pendingSync=1; dữ liệu giữ nguyên. | [Điền] | [Điền] |
| PRO-02 | v2→v5 qua builder thật | App mở được, DAO đọc đúng dữ liệu. | [Điền] | [Điền] |
| ERR-01 | v1→v5 thiếu 1→2 | Phát hiện không có đường nâng cấp. | [Điền] | [Điền] |
| DATA-01 | Dữ liệu Unicode | Không mất dấu, body nguyên. | [Điền] | [Điền] |
| DATA-02 | Nhiều dòng cùng ID set | Không xóa, không nhân bản. | [Điền] | [Điền] |
| FRESH-05 | DB v5 mới | Schema mới khớp exported schema. | [Điền] | [Điền] |
| PERF-05 | DB lớn | Đo thời gian/dung lượng; không bịa số liệu. | [Điền] | [Điền] |

**Đánh giá độc lập:** UP-01 không được coi là bằng chứng cho UP-02. ADJ-12 không tự chứng minh đường v1→v5 nếu một cạnh sau đó hỏng.

### 26.4. Tiêu chí hoàn thành

- Có ma trận từ **mọi phiên bản cũ được hỗ trợ** lên bản hiện tại.
- Có schema JSON lịch sử đúng, không tạo giả từ version mới.
- Fixtures sử dụng những cột có thật ở version nguồn.
- Migrations đủ cạnh, đúng SQL và được đăng ký vào builder ứng dụng.
- `runMigrationsAndValidate` PASS schema target.
- Test so sánh dữ liệu thực tế: ID, title, body, archived, owner, pendingSync, timestamp.
- Có test mở database cũ qua runtime builder, không chỉ dùng helper riêng.
- Không bật destructive migration để che thiếu cạnh.
- Tách test schema, data, app behavior, performance và offline sync.
- Báo cáo trung thực test nào đã chạy, test nào chưa chạy.
- Có kế hoạch bổ sung version v6 vào ma trận mà không bỏ rơi v1..v4.

### 26.5. Khi phát hành v6, cần cập nhật gì?

Giả sử bản tiếp theo thêm schema v6:

1. Export `6.json`.
2. Viết migration `5→6` hoặc auto migration có spec phù hợp.
3. Đăng ký migration mới vào builder.
4. Mở rộng test source versions: **v1, v2, v3, v4, v5 → v6**.
5. Chạy lại test toàn bộ các đường tới latest.
6. Test riêng `5→6`.
7. Bổ sung fixture nếu v5 có một trạng thái nghiệp vụ mới cần giữ.
8. Cập nhật golden DB fixtures/test trên device nếu cần.
9. Xác minh schema v1..v5 **không bị thay đổi hồi tố**.

**Không chỉ đổi hằng số `LATEST = 6`** mà quên cập nhật đích của assertions và coverage.

## 27. Câu hỏi tự kiểm tra

1. Vì sao người dùng có thể cập nhật từ Room schema v1 trực tiếp lên v5 mà không cài từng APK trung gian?
2. `versionCode` khác `@Database(version)` như thế nào?
3. Vì sao test v4→v5 thành công chưa bảo đảm v1→v5?
4. `MigrationTestHelper.createDatabase("db", 1)` cần thông tin gì để dựng schema v1?
5. Vì sao phải lưu `1.json` ngay cả khi code hiện tại là Room v5?
6. Tại sao không dùng `NotesDao` v5 để chèn dữ liệu vào database v1?
7. `runMigrationsAndValidate` bảo đảm được schema hay toàn bộ ý nghĩa dữ liệu?
8. Vì sao phải kiểm tra title/body sau migration, không chỉ `COUNT(*)`?
9. Trong ví dụ, v2→v5 phải giữ giá trị isArchived nào cho `note-02`?
10. Trong ví dụ, v3→v5 phải giữ ownerId của `note-03` là gì?
11. Trong ví dụ, tại sao `pendingSync` của bản ghi cũ nhận 1?
12. Có nên dùng chính sách pendingSync=1 của bài cho mọi sản phẩm thật mà không kiểm tra dữ liệu không?
13. `Room.databaseBuilder(...).addMigrations` có vai trò gì mà helper test riêng không thể thay thế?
14. Khi thêm `Migration(2, 5)`, test đường 2→3→4→5 có còn đủ không?
15. Khi auto và manual migration trùng cùng một cạnh, Room ưu tiên loại nào?
16. Vì sao việc đổi tên một cột có thể cần `AutoMigrationSpec`?
17. Một index đúng nhưng tiêu đề bị xóa rỗng có được phát hiện nếu chỉ validate schema không?
18. `PRAGMA foreign_key_check` kiểm tra điều gì?
19. `PRAGMA integrity_check` có bảo đảm archived/owner đúng nghiệp vụ không?
20. Vì sao tạo DB v5 mới chưa thể chứng minh upgrade từ v1 đúng?
21. Vì sao migration trên file DB rất lớn có thể chậm dù SQL đúng?
22. Nếu không đủ chỗ lưu khi tạo index, hệ thống có thể gặp gì?
23. Có nên dùng dữ liệu cá nhân thật của người dùng đưa vào CI fixture không?
24. WorkManager có nên gọi server trực tiếp ngay trong callback migration không?
25. Nếu ghi chú v1 sau upgrade thuộc ownerId=local nhưng UI chỉ query user-a, ghi chú đã chắc chắn bị xóa chưa?
26. Vì sao test source v1..v4 nên dùng những file DB riêng?
27. Khi cập nhật lên v6, ma trận test cần thay đổi thế nào?
28. “Schema validation PASS” có đồng nghĩa “đã hoàn thành Content QA và production rollout” không?

### 27.1. Gợi ý tự đối chiếu

1. Room chạy chuỗi migration có sẵn trong bản app mới trên file DB của người dùng.
2. App version quản lý phát hành; Room version quản lý schema SQLite.
3. Các cạnh sớm hơn có thể thiếu/sai; đường dài và dữ liệu nguồn khác.
4. JSON schema export của version 1 và cấu hình assets/schema path đúng.
5. Để tái dựng database cũ, test đường nâng cấp và auto migration.
6. DAO v5 đòi schema v5; v1 chưa có các cột mới.
7. Schema; dữ liệu nghiệp vụ cần assertions riêng.
8. Count đúng nhưng giá trị có thể bị đổi sai/mất nội dung.
9. `isArchived = 1`.
10. `ownerId = "user-a"`.
11. Đó là default backfill được chọn có chủ đích để không coi là đã sync.
12. Không; cần chính sách theo dữ liệu, xác thực, idempotency và hợp đồng server.
13. Đảm bảo runtime biết cách mở DB cũ; test nên dùng cấu hình giống app.
14. Không; runtime có thể chọn đường tắt 2→5.
15. Manual migration.
16. Room cần biết rename hay delete+add.
17. Không; phải assert title/body.
18. Các vi phạm quan hệ foreign key.
19. Không; integrity của SQLite khác bất biến nghiệp vụ.
20. Fresh install không thực thi các cạnh migration lịch sử.
21. Phải đọc/ghi nhiều dữ liệu, tạo index hoặc copy bảng.
22. Migration có thể lỗi, app không mở được DB; cần xử lý và test trước release.
23. Không; dùng dữ liệu tổng hợp hoặc quy trình dữ liệu được cho phép.
24. Không; tách nâng schema cục bộ khỏi công việc nền sau đó.
25. Chưa; có thể còn trong Room nhưng bị lọc theo owner khác.
26. Độc lập dữ liệu/version, tránh thứ tự test ảnh hưởng kết quả.
27. Thêm 5→6 và các đường v1..v5→6, cập nhật fixtures và assertions.
28. Không; còn cần test nghiệp vụ, hiệu năng, thiết bị và quy trình release.

## 28. Ghi nhớ

- **Test migration là kiểm thử cả đồ thị nâng cấp**, không chỉ bước liền kề mới nhất.
- **Schema Room version khác versionCode APK**. Người dùng có thể bỏ qua nhiều bản ứng dụng nhưng vẫn cần nâng trực tiếp file database của họ.
- **Giữ exported schema JSON của mọi version đã phát hành**, đúng lịch sử và được version control.
- **`MigrationTestHelper` tạo DB từ schema cũ**, chạy migration và xác minh schema mới; bản ghi phải được seed bằng SQL hợp lệ cho version nguồn.
- **Luôn có data assertions**: ID, tiêu đề, body, timestamp, owner, archived và pendingSync.
- **Test 1→latest, 2→latest, …, (latest−1)→latest**, cùng test các cạnh riêng để chẩn đoán.
- **Kiểm tra builder thật**: một tập migration trong test không giúp app nếu production quên đăng ký.
- **Auto migration cũng cần test**; manual cùng cạnh có thể được Room ưu tiên.
- **Đừng dùng destructive migration để che lỗi** trong ứng dụng sổ tay có dữ liệu cục bộ không thể phục hồi.
- **Migration thành công không có nghĩa đồng bộ thành công**. Room, ViewModel/Flow, Compose và WorkManager có trách nhiệm riêng.
- **Schema đúng chưa chắc dữ liệu đúng**: đối chiếu những bất biến nghiệp vụ và kiểm thử file DB thật khi cần.
- **Trước phát hành**, cần thêm test trên dữ liệu lớn, thiết bị mục tiêu, các đường nâng từ APK cũ và các tình huống lỗi.
- Mỗi khi tăng Room schema lên version mới, **cập nhật ma trận và chạy lại toàn bộ đường được hỗ trợ**.

### Tài liệu tham khảo chính thức

- [Android Developers — Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions).
- [Android Developers — Room release notes (2.8.x)](https://developer.android.com/jetpack/androidx/releases/room).
- [Android Developers — MigrationTestHelper API reference (Room 2.x)](https://developer.android.com/reference/kotlin/androidx/room/testing/MigrationTestHelper).
- [Android Developers — Migration API reference](https://developer.android.com/reference/kotlin/androidx/room/migration/Migration).
- [Android Developers — Define data using Room entities](https://developer.android.com/training/data-storage/room/defining-data).
- [Android Developers — Access data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data).
- [Android Developers — Test and debug your Room database](https://developer.android.com/training/data-storage/room/testing-db).
- [Android Developers — Save and manage local data](https://developer.android.com/topic/architecture/data-layer).
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- [SQLite — ALTER TABLE](https://www.sqlite.org/lang_altertable.html).
- [SQLite — PRAGMA statements](https://www.sqlite.org/pragma.html).
- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html).
