# Lưu schema Room theo phiên bản để có thể đối chiếu

Khi phát triển ứng dụng Android bằng **Kotlin, Jetpack Compose và Room**, cơ sở dữ liệu trên thiết bị thường tồn tại lâu hơn một lần cập nhật ứng dụng. Người dùng có thể tạo ghi chú khi mất mạng, chờ **WorkManager** đồng bộ sau hoặc lưu một bản nháp chưa bao giờ được gửi lên server. Nếu phiên bản tiếp theo thay đổi bảng, cột hay khóa ngoại, chỉ sửa các lớp `@Entity` trong mã Kotlin là **không đủ** để chuyển đổi database đã nằm trên thiết bị.

Room có cơ chế **xuất schema** (*exported schema*) dưới dạng tệp JSON **theo từng version của `@Database`**. Khi giữ các tệp JSON này trong hệ thống quản lý phiên bản như Git, đội phát triển có thể đối chiếu schema đã phát hành với schema mới, phân biệt thay đổi dự kiến và thay đổi ngoài ý muốn, đồng thời dùng chúng làm dữ liệu nền cho kiểm thử migration. Bài thuộc chương **Nâng cấp dữ liệu** này tập trung vào quy trình lưu, kiểm tra và sử dụng lịch sử schema Room; ví dụ xuyên suốt là ứng dụng ghi chú Android có ViewModel/Flow, Room làm nguồn dữ liệu cục bộ và công việc nền chỉ chạy sau khi database mở thành công.

## 1. Mục tiêu học tập và phạm vi

Sau bài học, bạn có thể:

1. Giải thích khác nhau giữa **Entity Kotlin hiện tại**, **schema SQLite đã cài trên thiết bị**, **tệp schema JSON do Room xuất**, và **migration**.
2. Bật `exportSchema = true` trên `@Database` và cấu hình vị trí lưu JSON bằng **Room Gradle Plugin** hoặc tùy chọn **KSP** phù hợp với dự án.
3. Tạo, giữ và commit `1.json`, `2.json` theo từng phiên bản thay vì ghi đè hoặc chỉ lưu bản mới nhất.
4. Đọc bản diff để phát hiện thay đổi cột, giá trị mặc định, khóa chính, index, foreign key và identity hash.
5. Viết một migration v1 → v2 và dùng `MigrationTestHelper` để kiểm tra schema cùng dữ liệu của bản cũ.
6. Phân biệt **manual migration**, **auto migration** và **schema history**; hiểu tại sao một tệp JSON không tự nâng cấp dữ liệu trên thiết bị.
7. Thiết kế quy trình review/CI để phát hiện schema thay đổi ngoài ý muốn mà không xóa dữ liệu offline của người dùng.

**Tình huống:** bản v1 của ứng dụng có bảng `notes(id, title)`; bản v2 thêm `createdAtMs` kiểu `Long`, không nullable, mặc định `0` cho các ghi chú cũ. Đây là ví dụ độc lập để học lưu schema, **không yêu cầu sửa module đã triển khai**, và không giả định một dự án đang sử dụng chính xác tên package hoặc các phiên bản thư viện dưới đây. Mã minh họa dùng API Room 2.x trên Android với Gradle Kotlin DSL; khi làm dự án thật hãy dùng bộ phiên bản AGP/Kotlin/KSP/Room tương thích.

## 2. Tại sao phải lưu lịch sử schema?

Room giúp kiểm tra cấu trúc bảng thông qua Entity, DAO và mã sinh khi build. Nhưng database cài trên thiết bị là một **tệp SQLite có trạng thái lịch sử**: nó có thể được tạo bằng APK v1 từ nhiều tháng trước và phải mở được bằng APK v2, v3 hay v4 trong tương lai.

```text
Thời điểm T1 — phát hành v1
  Kotlin @Entity v1 + @Database(version=1)
              │ build
              ├── Room xuất schemas/.../1.json  ──► lưu vào Git
              └── App v1 tạo notes.db trên máy người dùng

Thời điểm T2 — phát hành v2
  Kotlin @Entity v2 + @Database(version=2)
              │ build
              ├── Room xuất schemas/.../2.json  ──► lưu vào Git
              └── App v2 cần MIGRATION_1_2 để nâng notes.db v1

Lịch sử schema: 1.json + 2.json
                    │
                    └── MigrationTestHelper so sánh cấu trúc
                         và xác minh dữ liệu được giữ lại
```

| Thành phần | Chứa gì? | Có tự chuyển đổi database đã cài không? |
| --- | --- | --- |
| `NoteEntity.kt` ở nhánh hiện tại | Kiểu/cột Room mong muốn tại **version mới nhất**. | Không. |
| Database SQLite trên thiết bị | Bảng và **dữ liệu thật** mà người dùng đã tạo. | Không tự đổi chỉ vì source đổi. |
| `schemas/.../1.json` | Mô tả schema đã xuất cho Room database **version 1**. | Không, là tài liệu máy đọc được. |
| `schemas/.../2.json` | Mô tả schema kỳ vọng cho **version 2**. | Không. |
| `Migration(1, 2)` hoặc auto migration | Quy tắc biến đổi cấu trúc/dữ liệu từ v1 lên v2. | Có, khi đăng ký và thực thi thành công lúc mở database. |
| `MigrationTestHelper` | Công cụ tạo DB cũ từ schema và kiểm tra nâng cấp. | Chỉ trong phạm vi test; không nâng DB production. |

**Điểm cần nhớ:** lưu JSON là cách **giữ bằng chứng cấu trúc của từng version**. Nó cho biết Room đã kỳ vọng bảng nào, nhưng không bảo đảm rằng migration đúng hoặc dữ liệu offline còn nguyên; việc đó cần **migration và kiểm thử thực tế**.

### 2.1. Version Room không phải version APK

Số `@Database(version = 2)` thuộc **schema database**, không nhất thiết trùng `versionCode`/`versionName` của ứng dụng trên Google Play. Một đợt phát hành chỉ đổi Compose UI có thể không đổi database version; ngược lại một lần sửa cấu trúc lưu trữ có thể yêu cầu tăng database version trong cùng đợt nâng cấp ứng dụng.

Không tăng version chỉ vì build đã chạy thêm lần nữa. Cần tăng khi **schema thực tế thay đổi** và có đường di chuyển dữ liệu thích hợp, đồng thời giữ các bản JSON đã được phát hành trước đó.

## 3. Ví dụ schema Room ở phiên bản 1

V1 chỉ lưu hai thuộc tính: ID duy nhất và tiêu đề ghi chú.

```kotlin
// com.example.notes.data.local.NoteEntity.kt — bản v1
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String
)
```

```kotlin
// com.example.notes.data.local.NotesDatabase.kt — bản v1
package com.example.notes.data.local

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

DAO tối giản để hoàn chỉnh ví dụ:

```kotlin
// com.example.notes.data.local.NoteDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeNotes(): Flow<List<NoteEntity>>

    @Insert
    suspend fun insert(note: NoteEntity)
}
```

Các phần quan trọng:

- `@Database(version = 1)`: đây là **schema version** Room sẽ dùng cho database.
- `exportSchema = true`: yêu cầu Room xuất schema phục vụ lịch sử và công cụ kiểm thử. Với một số phiên bản Room, đây cũng là giá trị mặc định, nhưng khai báo tường minh giúp người đọc hiểu chủ đích.
- `NoteDao` là API thao tác; schema JSON chủ yếu mô tả **cấu trúc database**, không phải toàn bộ nội dung hàm Kotlin hoặc quy trình nghiệp vụ.
- Việc có `exportSchema = true` **chưa đủ** nếu compiler không biết **đường dẫn xuất schema**; phần tiếp theo cấu hình đường dẫn đó.

## 4. Cấu hình nơi lưu schema trong Gradle Kotlin DSL

Nên chọn **một** cách cấu hình phù hợp phiên bản Room/build đang dùng, tránh trộn hai cơ chế đặt đường dẫn không nhất quán. Đường dẫn trong ví dụ là thư mục `schemas` nằm trong **module Android sở hữu RoomDatabase** (ví dụ `app/schemas`), không phải một đường dẫn ngẫu nhiên trong thư mục `build` dễ bị dọn khi clean.

### 4.1. Cách A — Room Gradle Plugin

Với dự án đang dùng **Room Gradle Plugin** ở phiên bản hỗ trợ, cấu hình Kotlin DSL:

```kotlin
// app/build.gradle.kts — các đoạn liên quan, không phải file build đầy đủ
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.devtools.ksp")
    id("androidx.room")
}

room {
    schemaDirectory("$projectDir/schemas")
}

dependencies {
    implementation("androidx.room:room-runtime:<room-version>")
    ksp("androidx.room:room-compiler:<room-version>")
    androidTestImplementation("androidx.room:room-testing:<room-version>")
}
```

Các version của plugin Android, Kotlin, KSP và Room cần được **khai báo ở cấu hình plugin/version catalog của dự án**, với Room Gradle Plugin tương thích Room runtime/compiler; ký hiệu `<room-version>` chỉ là chỗ cần thay bằng version thật. Đoạn trên **không được sao chép nguyên xi** để build vì còn thiếu namespace/SDK/test runner và quản lý plugin versions của dự án.

Ưu điểm của plugin là quản lý schema directory phù hợp các biến thể build (variant) và tích hợp với tác vụ build của Room. Đừng giả định đường dẫn chính xác tới từng file JSON ở mọi flavor sẽ luôn giống nhau: hãy **kiểm tra output thực được tạo**, đặc biệt khi dùng product flavors/multiple database modules.

### 4.2. Cách B — truyền `room.schemaLocation` cho KSP

Trong dự án **không sử dụng Room Gradle Plugin** nhưng dùng KSP, có thể cấu hình compiler argument:

```kotlin
// app/build.gradle.kts — phương án thay thế A
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.devtools.ksp")
}

ksp {
    arg("room.schemaLocation", "$projectDir/schemas")
}

dependencies {
    implementation("androidx.room:room-runtime:<room-version>")
    ksp("androidx.room:room-compiler:<room-version>")
    androidTestImplementation("androidx.room:room-testing:<room-version>")
}
```

Đây là **phương án thay thế**, không cộng dồn với plugin ở mục 4.1 nếu không có lý do và hiểu rõ cách phiên bản công cụ xử lý đường dẫn. Dự án dùng KAPT/Java annotation processor có thể cần truyền processor option theo cách khác; đừng sao chép cú pháp `ksp { ... }` vào dự án không áp dụng KSP.

### 4.3. Đưa schema vào test assets

Để `MigrationTestHelper` tạo database phiên bản cũ từ schema đã xuất, test cần truy cập các JSON ấy. Với cấu hình Room/Android test thường gặp:

```kotlin
// Đặt bên trong android { ... } của app/build.gradle.kts
sourceSets.getByName("androidTest") {
    assets.srcDir("$projectDir/schemas")
}
```

Vị trí và cách nối assets phụ thuộc version plugin, source set và module thực tế; có cấu hình Room Gradle Plugin quản lý phần input cần thiết cho test. Điều cần xác minh là **test instrumentation thực sự tìm được JSON cũ** ở đường dẫn phù hợp, không chỉ thấy file tồn tại trong Git. Nếu test báo thiếu `1.json`, hãy kiểm tra schema directory và asset packaging trước khi giả định migration SQL sai.

### 4.4. Những gì cần có trong kho mã

Ví dụ cấu trúc sau khi build v1:

```text
app/
├── build.gradle.kts
├── schemas/
│   └── com.example.notes.data.local.NotesDatabase/
│       └── 1.json
└── src/
    ├── main/java/com/example/notes/data/local/
    │   ├── NoteEntity.kt
    │   ├── NoteDao.kt
    │   └── NotesDatabase.kt
    └── androidTest/java/com/example/notes/data/local/
        └── NotesMigrationTest.kt   (sẽ viết ở mục 9)
```

Tùy Room Plugin, module, package, build variant hoặc cách truyền schema directory, đường dẫn thực tế có thể bổ sung thư mục con. Hãy dùng **đường dẫn mà Room thực sự tạo**, không tự tạo giả `1.json` bằng tay chỉ để giống sơ đồ.

## 5. Xuất schema v1 và lưu vào Git

Khi đang ở source **v1** với `@Database(version = 1)`, chạy tác vụ build/compile của module có annotation processing Room. Ví dụ trong terminal tại thư mục gốc dự án Android:

```bash
# Linux/macOS. Trên Windows PowerShell thường dùng .\gradlew thay vì ./gradlew.
./gradlew :app:assembleDebug
```

Khi compiler Room đã được cấu hình đúng, thư mục schema có thể chứa:

```text
app/schemas/
└── com.example.notes.data.local.NotesDatabase/
    └── 1.json
```

Mở file **đã xuất** để xác minh đúng database và version; không có lỗi build nghĩa là chưa chắc đã xuất vào **đúng đường dẫn bạn định đưa vào Git**. Nếu thư mục `schemas/` đang bị `.gitignore` bỏ qua, cần chỉnh quy ước quản lý file của dự án để những schema được track theo chính sách; **không** chọn đường dẫn nằm trong `build/` vì `clean` sẽ xóa.

Có thể dùng Git để ghi nhận:

```bash
git status --short
git add app/schemas
git diff --cached -- app/schemas
```

Các lệnh là **minh họa thao tác cho người học**; bài học này không thực thi lệnh trên dự án. Hãy xác minh đường dẫn schema trên module thực tế trước khi chạy. Mục tiêu của commit đầu tiên là có thể tìm lại chính xác **schema đã được build và phát hành cho version 1**.

### 5.1. Giữ đủ các phiên bản đã phát hành

Sau lần nâng cấp đầu tiên:

```text
app/schemas/
└── com.example.notes.data.local.NotesDatabase/
    ├── 1.json  # lịch sử từ bản v1
    └── 2.json  # schema bản v2
```

**Không ghi đè `1.json` bằng cấu trúc v2.** Nếu JSON của v1 bị chỉnh để “khớp phiên bản mới”, bạn đánh mất bằng chứng về database thật mà người dùng v1 đã cài. Ngoài ra, migration test dùng schema v1 đó làm điểm xuất phát; sửa sai file cũ có thể khiến test xanh trên một database **không giống bản đã phát hành**.

Khi một tính năng không đổi schema thì không cần tạo số version mới. Khi thêm v3, dự án tiếp tục giữ `1.json, 2.json, 3.json` để có đường nâng cấp qua nhiều bản.

### 5.2. Nếu v1 đã phát hành nhưng chưa từng lưu schema?

Đây là tình huống thường gặp khi đội phát triển chỉ bắt đầu cấu hình exportSchema ở v3:

1. Tìm **mã nguồn/tag build của bản v1 đã phát hành** theo quy trình quản lý phiên bản nội bộ, đúng phiên bản Room compiler và cấu hình Entity của thời điểm đó.
2. Có thể build lại bản v1 để Room xuất `1.json` nếu còn đủ nguồn và công cụ phù hợp, rồi so sánh schema được sinh với **database v1 thực tế** trong một môi trường kiểm thử có kiểm soát.
3. Không dựng thủ công JSON v1 từ trí nhớ, không sao chép `3.json` rồi đổi trường `version` thành 1.
4. Nếu không tái dựng đáng tin cậy, ghi rõ khoảng trống lịch sử và thiết kế kiểm thử nâng cấp dựa trên một database fixture thực của phiên bản cũ khi phù hợp; không tuyên bố đã có “schema v1 chính xác” nếu không có bằng chứng.

**Giới hạn bảo mật:** schema JSON mô tả cấu trúc và không chứa **các hàng ghi chú của người dùng**, nhưng tên bảng/cột có thể tiết lộ kiến trúc nội bộ. Hãy tuân theo chính sách quản lý source của dự án; không commit database file từ thiết bị thật hoặc dữ liệu cá nhân chỉ để lưu lịch sử schema.

## 6. Thay đổi v2: thêm cột có giá trị mặc định tương thích

Yêu cầu mới: để sắp xếp ghi chú nhất quán, bảng `notes` cần một cột `createdAtMs` không nullable. Người dùng v1 đã có ghi chú nhưng **chưa có cột này**; khi nâng cấp, những bản ghi cũ cần nhận một giá trị hợp lệ. Trong bài chọn `0L` như giá trị kế thừa có chủ đích (nghĩa là **chưa xác định thời điểm tạo lịch sử**), không giả mạo rằng mọi ghi chú cũ vừa được tạo hôm nay.

### 6.1. Cập nhật Entity v2

```kotlin
// com.example.notes.data.local.NoteEntity.kt — bản v2
package com.example.notes.data.local

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    @ColumnInfo(defaultValue = "0")
    val createdAtMs: Long = 0L
)
```

Phân biệt **hai loại giá trị mặc định**:

| Cấu hình | Áp dụng ở đâu? | Tác dụng |
| --- | --- | --- |
| `createdAtMs: Long = 0L` | Constructor Kotlin. | Cho phép mã Kotlin tạo `NoteEntity(id,title)` mà không truyền cột mới. |
| `@ColumnInfo(defaultValue = "0")` | **Schema SQLite** Room kỳ vọng. | Khai báo default của cột khi SQLite insert mà không chỉ định cột; phù hợp SQL migration có `DEFAULT 0`. |
| `ALTER TABLE ... DEFAULT 0` | Trong migration từ database v1. | Tạo cột không-null và gán giá trị tương thích cho hàng v1 khi cấu trúc được nâng cấp. |

Chỉ thêm mặc định ở constructor Kotlin **không tự thêm DEFAULT vào schema SQLite**. Nếu v2 schema JSON ghi một giá trị mặc định nhưng câu SQL migration tạo cột thiếu hoặc khác default, Room có thể phát hiện **schema mismatch** khi mở database. Ngược lại, thêm default vào SQL nhưng annotation/schema hiện tại không mô tả tương thích cũng có thể tạo khác biệt.

### 6.2. Tăng version database

```kotlin
// com.example.notes.data.local.NotesDatabase.kt — bản v2
package com.example.notes.data.local

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 2,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

Với ví dụ này, `NoteDao` từ v1 vẫn có thể quan sát danh sách. Nếu muốn hiển thị theo thời gian tạo, cần thay `ORDER BY` phù hợp; mọi thay đổi logic truy vấn cần được test, nhưng bản thân SQL truy vấn của DAO **không nhất thiết xuất hiện đầy đủ** trong JSON schema như cấu trúc bảng.

### 6.3. Manual migration v1 → v2

Ví dụ Room 2.x với `androidx.room.migration.Migration` và `SupportSQLiteDatabase`:

```kotlin
// com.example.notes.data.local.Migrations.kt
package com.example.notes.data.local

import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            ALTER TABLE notes
            ADD COLUMN createdAtMs INTEGER NOT NULL DEFAULT 0
            """.trimIndent()
        )
    }
}
```

Room cần biết đường nâng cấp khi mở database cũ:

```kotlin
// Composition root/Application (đoạn tạo database ví dụ)
val database = Room.databaseBuilder(
    applicationContext,
    NotesDatabase::class.java,
    "notes.db"
)
    .addMigrations(MIGRATION_1_2)
    .build()
```

Trong snippet tạo database, cần import `androidx.room.Room` và các class phù hợp package. Đăng ký `MIGRATION_1_2` ở nơi xây dựng database thật; chỉ khai báo `val MIGRATION_1_2` mà không đăng ký thì không bảo đảm đường nâng cấp sẽ được sử dụng.

**Ngữ nghĩa lưu dữ liệu:** `ALTER TABLE` bổ sung cột, giữ `id` và `title` hiện có. Những hàng cũ có `createdAtMs = 0`; những hàng mới do app v2 tạo cần được cấp thời gian hợp lệ theo quy tắc sản phẩm, thay vì mặc định 0 mãi mãi. Đối với cột phức tạp hơn hoặc cần backfill dữ liệu, migration có thể cần nhiều bước/transaction và một chính sách chuyển đổi rõ ràng.

**Không dùng** `fallbackToDestructiveMigration()` để tránh viết migration nếu bảng chứa dữ liệu người dùng tạo offline. Tùy cấu hình, destructive migration có thể xóa và tái tạo các bảng, làm mất ghi chú, tệp đính kèm hoặc outbox chưa đồng bộ.

### 6.4. Sinh schema v2 mà không xóa v1

Sau khi source thay đổi và version tăng thành 2, build module với cùng cấu hình xuất schema. Mong đợi thư mục history có thêm `2.json` trong khi `1.json` **không đổi**.

```bash
./gradlew :app:assembleDebug
git status --short
git diff -- app/schemas
```

Nếu `git diff` báo `1.json` thay đổi khi bạn chỉ định làm migration v1→v2, phải điều tra: compiler version khác, cấu hình exporter khác, schema v1 trước đó chưa chính xác, hay file cũ bị ghi đè. **Không chấp nhận đổi file lịch sử chỉ để làm sạch diff** khi chưa biết tác động tới các bản phát hành.

## 7. Đọc và so sánh 1.json với 2.json

Schema JSON do Room xuất là **tệp máy sinh**, không phải tài liệu nên tự viết tay. Cấu trúc chính xác có thể khác theo phiên bản Room; một số trường thường gặp là `formatVersion`, thông tin `database.version`/`identityHash`, `entities`, các cột/fields, primary key, indices, foreign keys, views và setup queries.

Ví dụ **trích đoạn minh họa**, đã lược bỏ nhiều trường, **không phải file JSON hoàn chỉnh để đưa cho Room đọc**:

```json
{
  "formatVersion": 1,
  "database": {
    "version": 2,
    "identityHash": "<generated-hash>",
    "entities": [
      {
        "tableName": "notes",
        "fields": [
          { "fieldPath": "id", "columnName": "id", "affinity": "INTEGER" },
          { "fieldPath": "title", "columnName": "title", "affinity": "TEXT" },
          {
            "fieldPath": "createdAtMs",
            "columnName": "createdAtMs",
            "affinity": "INTEGER",
            "notNull": true,
            "defaultValue": "0"
          }
        ]
      }
    ]
  }
}
```

Chú thích `<generated-hash>` chỉ là placeholder; hãy xem giá trị thực được Room sinh. Trường JSON thực tế có thể bổ sung `createSql`, `indices`, `foreignKeys`, `primaryKey` và nhiều metadata khác. Không tự biên tập JSON để ép một identity hash.

### 7.1. Bảng đối chiếu dự kiến

| Khía cạnh | Schema v1 | Schema v2 | Kết luận review |
| --- | --- | --- | --- |
| Database version | 1 | 2 | Tăng đúng một bước theo kế hoạch. |
| Bảng `notes` | Có | Có | Không đổi tên bảng. |
| Cột `id` | INTEGER, primary key | Giữ nguyên | Giữ danh tính ghi chú. |
| Cột `title` | TEXT, không-null | Giữ nguyên | Không mất tiêu đề cũ. |
| Cột `createdAtMs` | Không có | INTEGER, NOT NULL, DEFAULT 0 | Thay đổi cấu trúc có migration. |
| Khóa chính | `id` | `id` | Không thay khóa trong ví dụ này. |
| Foreign key/index | Không thêm | Không thêm | Nếu diff phát sinh ngoài dự kiến, cần điều tra. |
| Identity hash | Hash v1 | Hash v2 | Thường thay khi schema thay đổi; không sửa tay. |

**Identity hash không phải công cụ diff duy nhất.** Hash giúp Room phát hiện sự khác nhau của cấu trúc kỳ vọng, nhưng một hash khác **không giải thích** cột/index nào đổi và một hash bằng nhau không phải bằng chứng mọi dữ liệu nghiệp vụ đều hợp lệ. Người review cần đọc phần cấu trúc cụ thể và kết quả migration test.

### 7.2. Những thay đổi cần đặc biệt chú ý

- **Đổi tên cột/bảng:** phải quyết định giữ dữ liệu qua `ALTER TABLE ... RENAME ...` hoặc rebuild, và cập nhật truy vấn/khóa ngoại. Không coi đổi tên property Kotlin luôn giống đổi tên cột SQLite.
- **Thay nullable/NOT NULL:** dữ liệu cũ có thể có null; cần phương án backfill và kiểm tra tương thích.
- **Đổi defaultValue:** constructor Kotlin và SQL schema có thể khác nhau; cần đối chiếu cả annotation, migration và JSON.
- **Đổi primary key/unique index:** cần xem dữ liệu cũ có vi phạm ràng buộc mới hay không; chuyển đổi khóa thường không chỉ một lệnh ALTER TABLE.
- **Thêm/sửa foreign key:** phải kiểm tra bản ghi con mồ côi, chiến lược CASCADE/RESTRICT, thứ tự rebuild và index.
- **Thay TypeConverter:** schema SQLite có thể trông không đổi nhưng **cách diễn giải dữ liệu** thay đổi (ví dụ thời gian lưu giây thành mili giây). Đây là migration dữ liệu/semantic mà diff JSON có thể **không tự phát hiện**.
- **Thêm view/FTS/table phụ trợ:** cấu trúc cần được xuất và migration kiểm tra theo các API Room tương ứng.

Chẳng hạn nếu đổi lưu `createdAtMs` từ giây sang mili giây nhưng cả hai đều là INTEGER, một JSON schema diff đơn thuần có thể không phát hiện lỗi logic. Cần ghi rõ chuyển đổi giá trị, test với dữ liệu cũ và bảo đảm ứng dụng không nhân thời gian hai lần.

## 8. Lưu schema để kiểm thử migration, không chỉ để đọc diff

Điểm mạnh của lịch sử JSON là có thể dùng `1.json` làm mô tả để tạo **database ở phiên bản cũ** trong môi trường thử nghiệm, đưa dữ liệu mẫu vào rồi áp dụng migration đến schema mới. Công cụ `MigrationTestHelper` của `androidx.room:room-testing` hỗ trợ quy trình này.

```text
Tài sản test: schemas/.../1.json
             │
             ▼
MigrationTestHelper.createDatabase(..., version=1)
             │
             ├── Tạo bảng notes v1
             └── INSERT ghi chú cũ (id=42, title="Kế hoạch offline")
             │
             ▼
runMigrationsAndValidate(..., version=2, MIGRATION_1_2)
             │
             ├── Thực thi ALTER TABLE thêm createdAtMs
             ├── Đối chiếu schema tạo được với Room schema v2
             └── SELECT kiểm tra ghi chú cũ còn nguyên
```

Đây là lý do quan trọng để **không xóa `1.json`** sau khi lên v2: nếu thiếu đầu vào mô tả bản cũ, công cụ không thể tái hiện đúng cấu trúc cần nâng cấp.

### 8.1. Chuẩn bị dependencies và assets

Thông thường module chứa migration test cần:

```kotlin
// app/build.gradle.kts — các đoạn minh họa
dependencies {
    androidTestImplementation(
        "androidx.room:room-testing:<room-version>"
    )
    androidTestImplementation(
        "androidx.test.ext:junit:<androidx-junit-version>"
    )
}

android {
    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }
    sourceSets.getByName("androidTest") {
        assets.srcDir("$projectDir/schemas")
    }
}
```

Thay các placeholder version bằng dependency thật, cấu hình `androidTestImplementation` và runner theo project. Không khai báo hai khối `android` tách biệt theo cách mâu thuẫn với file build đang có; hãy **ghép các đoạn tương ứng vào cấu hình hiện hữu**. Nếu plugin Room của dự án đã thiết lập schema assets, kiểm tra trước khi thêm đường dẫn trùng.

### 8.2. Test nâng cấp v1 → v2 và kiểm tra dữ liệu

Ví dụ instrumented test chạy trên emulator/thiết bị dùng cách khởi tạo `MigrationTestHelper` của Room 2.x:

```kotlin
// src/androidTest/.../NotesMigrationTest.kt
package com.example.notes.data.local

import androidx.room.testing.MigrationTestHelper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesMigrationTest {
    private val testDbName = "notes-migration-test"

    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        NotesDatabase::class.java
    )

    @Test
    fun migrate1To2_preservesOldNotesAndAddsDefaultColumn() {
        // Dùng schema JSON v1 đã xuất, KHÔNG tạo từ Entity v2.
        helper.createDatabase(testDbName, 1).apply {
            execSQL(
                "INSERT INTO notes (id, title) " +
                    "VALUES (42, 'Ke hoach offline')"
            )
            close()
        }

        // Đối chiếu cấu trúc sau khi chạy migration với schema v2.
        helper.runMigrationsAndValidate(
            testDbName,
            2,
            true,
            MIGRATION_1_2
        ).use { db ->
            db.query(
                "SELECT id, title, createdAtMs " +
                    "FROM notes WHERE id = 42"
            ).use { cursor ->
                assertTrue(cursor.moveToFirst())
                assertEquals(42L, cursor.getLong(0))
                assertEquals(
                    "Ke hoach offline",
                    cursor.getString(1)
                )
                assertEquals(0L, cursor.getLong(2))
                assertEquals(false, cursor.moveToNext())
            }
        }
    }
}
```

Mã dùng chuỗi ASCII trong câu `INSERT` để giữ minh họa SQL đơn giản; app thực tế phải dùng bind arguments và kiểm tra Unicode khi lưu nội dung ghi chú. Các overload/constructor của `MigrationTestHelper` có thể khác ở phiên bản Room mới hơn; hãy dùng chữ ký được phiên bản thư viện đã chọn hỗ trợ, nhưng **giữ nguyên mục tiêu test**: tạo đúng v1 từ schema đã xuất, migrate lên v2 và đối chiếu.

**Điều được xác nhận:**

1. `1.json` có thể tạo được database ở version 1.
2. Migration thực sự thêm `createdAtMs` và tạo cấu trúc hợp lệ theo Room v2 (với tham số kiểm tra dropped tables phù hợp).
3. Hàng ghi chú ID 42 vẫn giữ `title`; giá trị mới có `createdAtMs = 0`.
4. Test **không** chỉ xác nhận “câu ALTER TABLE không lỗi”; nó truy vấn dữ liệu sau khi nâng cấp.

### 8.3. `runMigrationsAndValidate` không tự kiểm tra mọi giá trị

Tham số kiểm tra schema cho biết cấu trúc sau migration có tương thích Room kỳ vọng. Nó không tự đánh giá rằng mọi tiêu đề, owner, bản nháp hay version nghiệp vụ còn đúng. Vì vậy với thay đổi có biến đổi dữ liệu, cần **assert nội dung cụ thể**.

Ví dụ nếu v3 tách bảng `notes` thành `notes` và `note_tags`, schema có thể đúng nhưng quan hệ ghi chú–nhãn bị sai nếu SQL chuyển dữ liệu thiếu. Test cần dữ liệu v2 có nhiều ghi chú/nhãn rồi assert các quan hệ sau migration. Nếu có foreign key, hãy test tính toàn vẹn bằng các case parent/child phù hợp; nếu có dữ liệu offline pending, phải kiểm tra outbox/pending không bị mất.

### 8.4. Kiểm tra đường nâng cấp từ phiên bản rất cũ

Người dùng không bắt buộc cập nhật ứng dụng qua từng release. Ví dụ v1 lên v4 trực tiếp; Room cần tìm một **đường migration hợp lệ**, chẳng hạn `1 → 2 → 3 → 4`, hoặc một migration khác được khai báo có chủ đích.

| Thiết bị hiện tại | APK mới | Đường cần kiểm tra |
| --- | --- | --- |
| DB v1 | DB v2 | `1 → 2` |
| DB v1 | DB v3 | `1 → 2 → 3` hoặc đường trực tiếp được cấu hình. |
| DB v2 | DB v3 | `2 → 3` |
| DB v1 | DB v4 | Đường từ v1 đến v4 với tất cả bước tương thích. |

Không chỉ test `v3→v4` khi bản phát hành mới có v4. Một người dùng còn giữ app từ v1 có thể nhảy thẳng lên bản hiện tại; schema history là đầu vào để tái hiện trường hợp đó.

## 9. Auto migration cũng cần schema history

Room có cơ chế **auto migration** cho một số thay đổi schema mà compiler có đủ thông tin để sinh phép chuyển đổi. Điểm quan trọng của bài là: compiler cần biết cả **schema nguồn** và **schema đích**, nên lịch sử JSON càng có giá trị.

Với ví dụ v1→v2 chỉ thêm cột không nullable có default, một phương án **thay thế manual migration** là:

```kotlin
// Ví dụ PHƯƠNG ÁN KHÁC, không đặt cùng cấu hình manual
// khi không có mục tiêu rõ ràng cho việc chọn migration.
import androidx.room.AutoMigration
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 2,
    exportSchema = true,
    autoMigrations = [AutoMigration(from = 1, to = 2)]
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

Phương án auto yêu cầu:

- `NoteEntity` v2 mô tả `createdAtMs` với `@ColumnInfo(defaultValue = "0")` theo quy tắc compiler hỗ trợ.
- `1.json` **chính xác** đã được tạo và sẵn cho compiler tại đường dẫn schema.
- Build sử dụng phiên bản Room và processor hỗ trợ auto migration.
- Có test kiểm chứng dữ liệu và schema sau khi chuyển đổi, **không mặc định auto nghĩa là an toàn mọi tình huống**.

Nếu thay đổi có ý nghĩa mơ hồ, như **đổi tên cột**, compiler thường không thể tự biết đó là rename hay xóa cột cũ rồi tạo cột mới. Có những trường hợp dùng `AutoMigrationSpec` và annotation như `@RenameColumn`; với việc gom nhiều bảng, backfill dữ liệu, sửa nội dung hoặc đổi quy tắc khóa, thường cần manual migration và kế hoạch test dữ liệu.

| Loại thay đổi | Cơ hội dùng auto migration | Điều phải kiểm tra |
| --- | --- | --- |
| Thêm cột nullable hoặc có SQL default phù hợp. | Có thể, tùy Room version và ràng buộc. | Default, notNull, test dữ liệu cũ. |
| Đổi tên cột/bảng. | Cần hướng dẫn rõ qua spec nếu được hỗ trợ. | Không được làm mất dữ liệu vì compiler hiểu nhầm rename thành drop/add. |
| Đổi kiểu/ý nghĩa cột. | Không nên mặc định tự động. | Chuyển đổi dữ liệu và logic TypeConverter. |
| Đổi khóa chính ghép, foreign key phức tạp. | Thường cần thiết kế migration rõ. | Dữ liệu cũ, unique collisions, child/parent, transaction. |
| Chuyển dữ liệu giữa nhiều bảng. | Thường cần manual SQL/nghiệp vụ. | Mọi quan hệ và dòng dữ liệu cũ được bảo toàn. |

**Chọn một con đường có chủ đích cho mỗi cặp version.** Trong ví dụ học tập, mục 6–8 dùng `MIGRATION_1_2` manual để giải thích SQL; mục 9 minh họa **lựa chọn khác**, không có nghĩa ứng dụng mẫu cần đăng ký cả auto và manual cho cùng `1→2`.

## 10. Quy trình review schema bằng Git và kiểm tra ở CI

Một pull request sửa schema thường cần gồm **cả source mới, migration và JSON mới**; người review cần đủ ba phần để đối chiếu:

```text
Pull request "Add createdAtMs to notes"
├── NoteEntity.kt       thêm cột/SQL default
├── NotesDatabase.kt    version: 1 → 2
├── Migrations.kt       MIGRATION_1_2
├── schemas/.../
│   ├── 1.json          giữ NGUYÊN bản đã phát hành
│   └── 2.json          tệp mới do Room sinh
└── NotesMigrationTest.kt
    └── kiểm tra schema + bản ghi v1 sau nâng cấp
```

### 10.1. Checklist cho người review

1. **Phạm vi:** file nào thực sự đổi schema; có vượt phạm vi chức năng không?
2. **Version:** `@Database.version` tăng đúng? Có JSON version mới đúng package/database?
3. **Lịch sử:** `1.json` từ bản phát hành cũ có bị chỉnh/xóa không?
4. **Cấu trúc:** diff JSON có đúng thay đổi đã dự định về cột, NOT NULL, default, index, FK, PK?
5. **Đường nâng cấp:** migration có được đăng ký vào cách tạo DB production không? Có đường từ các version vẫn còn được hỗ trợ?
6. **Dữ liệu:** test có kiểm chứng những hàng cũ/nháp/outbox quan trọng hay chỉ kiểm tra schema hash?
7. **Môi trường:** cấu hình Gradle/test assets có nhất quán giữa máy dev và CI không?
8. **Rủi ro:** nếu lỗi khi nâng cấp, người dùng bị mất gì? Có phương án rollback/roll-forward và giám sát lỗi?

### 10.2. Phát hiện schema chưa được commit

Ở CI, có thể build đúng module/variant rồi kiểm tra thư mục schema không xuất hiện thay đổi **chưa có trong commit**:

```bash
# Lệnh minh họa chạy trong checkout của pull request.
./gradlew :app:assembleDebug

# Kiểm tra file đã theo dõi có bị compiler viết khác đi:
git diff --exit-code -- app/schemas

# Kiểm tra cả tệp schema mới chưa được theo dõi:
git status --short -- app/schemas
```

Ý nghĩa là: sau khi build mã của PR, các JSON sinh ra phải **trùng với những JSON mà PR đã commit**. Nếu PR có `2.json` mới và đã commit đúng, checkout của CI đã chứa file đó nên build không phải tạo ra một diff mới. Chú ý `git diff --exit-code` không tự bắt **untracked files**; phải kiểm tra `git status` hoặc một rule tương đương, nếu không một tệp schema mới có thể bị bỏ quên.

Không lắp lệnh CI vào dự án mà chưa xem cách CI đang chọn variant/build flavor và đường schema thực. Với flavor khác nhau có DB khác nhau, job chỉ build Debug có thể **không phát hiện** schema chỉ dùng trong một flavor chưa được build. Cần liệt kê các database/variant thuộc phạm vi sản phẩm.

### 10.3. Khi hai nhánh cùng thay đổi schema

Hai nhóm có thể cùng lấy database v2 làm nền rồi tạo hai migration `2→3` khác nhau. Nếu merge cả hai nhánh mà không thống nhất, dễ có **hai ý nghĩa schema cho cùng số version 3**:

```text
Nhánh A: 2 → 3 (thêm createdAtMs)
Nhánh B: 2 → 3 (thêm isPinned)

Khi merge: KHÔNG giữ hai 3.json khác nhau hoặc chép đè tùy ý.
Cần thống nhất schema mới, version sequence và migration paths.
```

Khi resolve, xác định **những bản schema nào đã phát hành** và những bản nào mới chỉ tồn tại ở nhánh chưa phát hành. Với nhánh chưa phát hành, có thể tái tổ chức version/migration có kiểm soát; với version đã có người dùng, không được viết lại lịch sử. Chạy lại migration test từ tất cả version được hỗ trợ trước khi merge.

## 11. Nhiều module, build variant và đường dẫn schema

Trong một ứng dụng lớn, RoomDatabase có thể nằm ở `:core:database` thay vì `:app`. Khi đó Gradle plugin và schema directory nên được cấu hình ở **module có `@Database` và compiler Room**, không nhất thiết ở module Compose UI.

```text
project-root/
├── app/
│   └── build.gradle.kts
├── core/database/
│   ├── build.gradle.kts
│   ├── schemas/
│   │   └── com.example.notes.data.local.NotesDatabase/
│   │       ├── 1.json
│   │       └── 2.json
│   └── src/
│       ├── main/.../NotesDatabase.kt
│       └── androidTest/.../NotesMigrationTest.kt
└── feature/notes/
    └── src/main/.../NotesScreen.kt
```

Trong cấu trúc này, schema của `NotesDatabase` thuộc module `:core:database` và test của module ấy cần quyền đọc `core/database/schemas`. Không sao chép JSON sang nhiều module khác nhau rồi quản lý thủ công các bản lệch nhau.

### 11.1. Cần kiểm tra điều gì khi có flavors?

| Trường hợp | Nguy cơ | Cách xác minh |
| --- | --- | --- |
| Chỉ có một RoomDatabase cho mọi variant. | JSON có thể được sinh ở đường dẫn riêng theo plugin/variant. | Kiểm tra output thật của các variant hỗ trợ và quy tắc commit. |
| Flavor demo/pro dùng Entity khác nhau. | Cùng database class/version nhưng schema khác khiến lịch sử mơ hồ. | Thiết kế tên database/phiên bản/đường export rõ cho từng variant; test các đường nâng cấp thực tế. |
| Debug có thêm bảng test. | JSON debug khác release, nhưng chỉ build debug khi review. | Chạy build/test variant release hoặc variant chịu trách nhiệm schema phát hành. |
| Nhiều `@Database` class trong một module. | Đối chiếu nhầm `1.json` của hai database. | Nhìn đúng package + tên class trong đường xuất, version riêng mỗi DB. |
| Chuyển package/đổi tên class Database. | Đường JSON thay đổi dù DB file trên thiết bị không đổi. | Lập kế hoạch lịch sử/migration test cho lớp mới; không xóa bằng chứng schema đã phát hành. |
| Chuyển KAPT sang KSP hoặc nâng Room compiler. | JSON có thể khác định dạng/metadata hoặc đường export. | Build từ trạng thái sạch có kiểm soát và review diff; không coi mọi khác biệt là lỗi ứng dụng. |

Không tự động kết luận có lỗi migration chỉ vì **thứ tự các property trong JSON đổi** do serializer/compiler. Nhưng nếu thay đổi làm khác `createSql`, default, khóa chính, FK hoặc trường liên quan identity hash, phải điều tra. Cũng không được bỏ qua diff với lý do “chỉ đổi compiler” nếu thật ra cấu trúc SQLite thay đổi.

### 11.2. Schema history và ổn định của build

Một kết quả build có thể được tin cậy hơn khi:

1. Room runtime/compiler/plugin version được quản lý nhất quán trong version catalog hoặc cấu hình build.
2. Schema output directory là đường dẫn **cố định trong repository**, không phụ thuộc đường dẫn tạm của máy người phát triển.
3. Build process không tạo ra nhiều vị trí schema cạnh tranh hoặc ghi đè cùng tên file trong các variant không tương thích.
4. JSON lịch sử cũ được commit và có thể truy xuất trong CI/test asset.
5. CI phát hiện thay đổi JSON ngoài dự kiến sau khi build trong môi trường có thể tái lập.

Khi dùng `room.schemaLocation` ở KSP, nhớ rằng đó là **processor option** được cấu hình cho đúng module/source set; khi dùng Room Gradle Plugin hãy ưu tiên cơ chế của plugin nếu bộ phiên bản hỗ trợ. Không suy rằng chỉ đặt một thư mục tên `schemas` trong dự án là Room sẽ tự ghi vào đó.

## 12. Schema history trong ứng dụng ghi chú offline-first

Một ứng dụng Android có thể dùng Room làm **nguồn sự thật cục bộ** để Compose hiển thị dữ liệu qua ViewModel và Flow. Khi mạng không có, người dùng tạo/sửa ghi chú, còn WorkManager lên lịch đồng bộ ở thời điểm thích hợp:

```text
Compose NotesScreen
         │ callback Lưu
         ▼
ViewModel → NotesRepository
                 │
                 ▼
          Room database
           ├── notes
           ├── attachments
           └── pending_operations / outbox
                 │
                 ▼
         WorkManager sync khi có điều kiện
                 │
                 ▼
              Backend
```

Khi nâng cấp app, **database Room phải được mở và migration thành công** trước khi những thành phần phụ thuộc vào schema mới có thể truy vấn một cách an toàn. Lỗi migration có thể khiến ứng dụng không tải được danh sách, trong khi những hàng ghi chú hoặc outbox có thể là **bản sao duy nhất** của thay đổi offline.

### 12.1. Đừng để migration làm mất outbox

Giả sử bản v2 sau này thêm bảng `pending_operations`, mỗi hàng biểu diễn một thao tác tạo/sửa/xóa cần gửi lên server. Khi v3 đổi cấu trúc bảng ghi chú, migration cần kiểm tra:

- Mỗi operation cũ vẫn tham chiếu đúng ghi chú/tài khoản sau khi chuyển đổi.
- Không vô tình `DROP` bảng outbox hoặc để foreign key `CASCADE` xóa các tombstone cần đồng bộ.
- Dữ liệu đã được server xác nhận và dữ liệu **chưa xác nhận** có trạng thái khác nhau rõ ràng.
- Một Worker chạy sau nâng cấp dùng schema mới, không giả định các cột cũ đã bị bỏ.
- Xóa hoặc đổi tài khoản sau nâng cấp không đưa operations của tài khoản A sang tài khoản B.

Tệp schema JSON **chỉ cho thấy cấu trúc outbox**. Nó không tự bảo đảm rằng migration giữ từng operation và trạng thái đồng bộ. Cần test dữ liệu với số lượng, phiên bản và quan hệ cụ thể.

### 12.2. Chọn giá trị mặc định theo ý nghĩa nghiệp vụ

Trong ví dụ, `createdAtMs = 0` cho ghi chú v1 là lựa chọn minh họa, có thể phù hợp nếu UI hiểu “chưa biết thời điểm tạo”. Nhưng một cột như `isSynced: Boolean = false` hoặc `ownerAccountId` cần cân nhắc sâu hơn:

| Cột mới | Mặc định dễ gây sai | Điều cần xác định trước migration |
| --- | --- | --- |
| `createdAtMs` | Dùng `System.currentTimeMillis()` cho mọi ghi chú cũ, giả lịch sử tạo. | Có timestamp thực trong dữ liệu cũ không? Nếu không, UI xử lý “không rõ” ra sao? |
| `isSynced` | Gán `true` cho dữ liệu chưa từng gửi lên server. | Có thể suy ra từ outbox/server version không? |
| `accountId` | Gán tài khoản đang đăng nhập cho mọi ghi chú cũ. | Có nguồn xác định owner đáng tin cậy không? |
| `deletedAtMs` | Gán hiện tại cho tất cả hàng cũ. | Bản ghi nào thực sự đã xóa? Tombstone có tồn tại không? |
| `serverVersion` | Gán một số giả rồi coi như backend đã xác nhận. | Cần cơ chế đối soát/nullable/unknown state nào? |

**Nguyên tắc:** migration phải chuyển đổi dữ liệu theo **ý nghĩa** chứ không chỉ làm schema validator hài lòng. Nếu thiếu dữ kiện để suy owner hoặc trạng thái sync, cần bảo toàn dữ liệu và thiết kế quy trình xử lý an toàn; không “chữa lỗi” bằng default gây mất quyền hoặc mất dữ liệu.

### 12.3. Liên hệ với việc phát hành qua Google Play

Khi phát hành bản mới, người dùng có thể nâng cấp **trực tiếp từ một phiên bản rất cũ** hoặc đang có dữ liệu offline chưa đồng bộ. Vì thế trước khi phát hành:

1. Đảm bảo các schema JSON **của version đã phát hành** còn trong source.
2. Có migration path từ các version cũ mà sản phẩm vẫn cần hỗ trợ.
3. Kiểm thử trên database có nhiều dòng, quan hệ, index và dữ liệu chưa đồng bộ; không chỉ một database rỗng.
4. Có chiến lược giám sát lỗi mở database, lỗi migration và dữ liệu tồn đọng sau nâng cấp.
5. Khi cần rollback phiên bản ứng dụng, nhớ rằng **Room không tự hỗ trợ downgrade dữ liệu** chỉ vì APK cũ được cài lại. Một migration tiến có thể làm schema không còn tương thích mã cũ; cần chính sách rollout/roll-forward và rollback dựa trên tính tương thích dữ liệu.

**Lưu ý:** schema JSON không phải backup của dữ liệu người dùng. Commit `1.json` và `2.json` không giúp khôi phục một ghi chú offline đã bị xóa; việc bảo toàn nội dung cần migration đúng, test có dữ liệu và chính sách sao lưu/khôi phục phù hợp.

## 13. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Khai báo `exportSchema=true` nhưng không cấu hình schema directory. | Không có JSON trong vị trí mong đợi; auto migration/test thiếu đầu vào. | Chọn Room Gradle Plugin hoặc KSP option đúng và kiểm tra file được tạo. |
| Lưu schema trong `build/` rồi chỉ giữ trên máy cá nhân. | Clean/CI làm mất lịch sử và không thể đối chiếu. | Xuất vào thư mục ổn định trong repo, commit JSON. |
| Chỉ giữ `2.json`, xóa `1.json`. | Không tái hiện được chính xác database đã phát hành v1 cho test. | Giữ đầy đủ các schema version cần hỗ trợ. |
| Sửa tay `1.json` để khớp Entity v2. | Lịch sử giả, test xuất phát từ schema không đúng bản thật. | Giữ file cũ bất biến; sinh v2 bằng Room compiler. |
| Đổi Entity nhưng quên tăng `@Database.version`. | Schema kỳ vọng khác DB cũ, lỗi kiểm tra khi mở. | Tăng version có chủ đích và viết migration. |
| Tăng version nhưng không có migration path. | Mở DB cũ có thể lỗi hoặc mất dữ liệu khi fallback destructive. | Đăng ký manual/auto migrations, test từ version cũ. |
| Chỉ đổi mặc định Kotlin, không khai báo default SQLite. | Schema và SQL migration không thống nhất. | Dùng `@ColumnInfo(defaultValue=...)` và SQL `DEFAULT` tương thích khi cần. |
| Dùng `fallbackToDestructiveMigration()` vì test migration fail. | Có nguy cơ xóa dữ liệu người dùng/offline pending. | Sửa migration và test dữ liệu thật, không phá database để qua test. |
| Migration test chỉ check “không crash”. | Dữ liệu cũ có thể bị chuyển sai mà vẫn đúng schema. | Assert bản ghi, khóa ngoại, owner, outbox và giá trị mặc định. |
| Bản JSON có cùng version nhưng hai cấu trúc khác nhau sau merge. | Không có lịch sử nhất quán cho bản phát hành. | Điều phối version/nhánh, giữ bản đã phát hành bất biến. |
| Chỉ test từ v2 lên v3. | Người dùng từ v1 cập nhật thẳng v3 có thể lỗi. | Test đường nâng cấp từ các version cũ hỗ trợ. |
| Nhầm `versionCode` của app với database version. | Tăng version DB vô ích hoặc bỏ sót migration. | Theo dõi schema version độc lập. |
| Thay TypeConverter mà schema JSON không đổi rồi bỏ test. | Mất ý nghĩa dữ liệu dù cột SQLite vẫn cùng type. | Test migration dữ liệu/semantics và ranh giới đọc ghi. |
| Bỏ qua file schema sinh thêm trong CI vì chỉ dùng `git diff`. | Không thấy JSON chưa được track. | Kiểm tra cả untracked files bằng `git status` hoặc rule tương đương. |
| Room schema history được xem như backup. | Không thể phục hồi các hàng ghi chú đã mất. | Có chính sách backup/dữ liệu bền riêng, tránh destructive migration. |

## 14. Bài thực hành: lưu và đối chiếu hai phiên bản Room

**Đề bài.** Một ứng dụng ghi chú Android Kotlin/Compose đang dùng Room. Database v1 có bảng:

```sql
CREATE TABLE notes (
    id INTEGER NOT NULL PRIMARY KEY,
    title TEXT NOT NULL
);
```

Trong bản v1 đã phát hành, thiết bị của người dùng có hai bản ghi:

| id | title |
| ---: | --- |
| 7 | Kế hoạch offline |
| 8 | Danh sách việc cần làm |

Yêu cầu của bản v2: bổ sung cột `createdAtMs INTEGER NOT NULL DEFAULT 0`. Các hàng cũ phải **giữ nguyên `id` và `title`**, có `createdAtMs=0` để biểu diễn thời gian tạo chưa xác định. Sau khi nâng cấp, ứng dụng tạo ghi chú mới có thể truyền timestamp thực theo chính sách sản phẩm.

### 14.1. Nhiệm vụ

1. Viết `NoteEntity` và `NotesDatabase` của **version 1**, bật `exportSchema=true`. Giải thích vì sao Room cần compiler option/Gradle Plugin để xuất JSON đến đúng thư mục.
2. Chọn **một** cấu hình xuất schema: Room Gradle Plugin với `schemaDirectory` hoặc KSP với `room.schemaLocation`. Đường dẫn dự kiến là `app/schemas` của module sở hữu DB.
3. Giả sử build v1 đã hoàn tất, trình bày cấu trúc folder chứa `1.json` và những file cần commit. Vì sao không được sửa lại `1.json` sau khi phát hành?
4. Viết Entity v2 với `createdAtMs: Long`, SQL default 0 và constructor default cần thiết. Tăng `@Database(version=2)`.
5. Viết `MIGRATION_1_2` dùng `ALTER TABLE` thích hợp. Phân biệt **giá trị mặc định Kotlin** và **giá trị mặc định SQLite**.
6. Sinh `2.json`, dùng Git diff lập một bảng chỉ ra **thay đổi dự kiến** ở version/cột/default và **những gì phải giữ nguyên** như primary key.
7. Viết instrumented test dùng `MigrationTestHelper` tạo DB v1 và insert hai bản ghi của đề. Chạy migration lên v2, assert cả hai bản ghi còn nguyên và `createdAtMs=0`. Giải thích test schema và test dữ liệu khác nhau thế nào.
8. Giả sử một nhóm đề xuất dùng `@AutoMigration(from=1,to=2)`. Nêu điều kiện cần có về `1.json`, default và cách không đăng ký trùng đường migration.
9. Một developer xóa `1.json` vì cho rằng `2.json` đã là schema hiện tại. Hãy mô tả hậu quả đối với lịch sử/review/test và cách sửa an toàn khi v1 đã phát hành.
10. Giả sử sau này v3 thay đổi TypeConverter từ giây sang mili giây nhưng giữ cột INTEGER. Vì sao chỉ so sánh hai JSON schema có thể không phát hiện lỗi chuyển đổi dữ liệu?

### 14.2. Gợi ý tự đối chiếu

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Schema version 1 | `@Database(version=1, exportSchema=true)` và `1.json` được Room sinh. |
| Cấu hình Gradle | Chỉ một cơ chế xuất nhất quán, thư mục cố định được version control. |
| Dữ liệu v1 | Hai hàng ID 7/8 cùng tiêu đề ban đầu; không bị test tạo lại từ Entity v2. |
| Entity v2 | `@ColumnInfo(defaultValue="0") val createdAtMs: Long = 0L`. |
| Migration SQL | `ALTER TABLE notes ADD COLUMN createdAtMs INTEGER NOT NULL DEFAULT 0`. |
| Lịch sử file | Giữ `1.json` nguyên vẹn; thêm `2.json` đúng database class/version. |
| Schema diff | Thêm đúng cột `createdAtMs` và tăng version; PK `id` và cột `title` không đổi. |
| Migration test | Sau nâng cấp có đủ hai bản ghi, ID/tiêu đề cũ nguyên vẹn, `createdAtMs=0`. |
| Auto migration | Cần lịch sử schema và thay đổi được compiler hỗ trợ; test vẫn bắt buộc. |
| TypeConverter | Có thể cần biến đổi **nội dung** dù schema cột vẫn là INTEGER. |

### 14.3. Một bài kiểm tra riêng cho trường hợp sai

Để luyện cách chẩn đoán, giả sử Entity v2 khai báo:

```kotlin
@ColumnInfo(defaultValue = "0")
val createdAtMs: Long = 0L
```

nhưng một lập trình viên viết migration sai:

```sql
-- Sai trong ví dụ này: không tương thích với NOT NULL
-- cho bảng có dữ liệu cũ, và không có DEFAULT như schema v2.
ALTER TABLE notes ADD COLUMN createdAtMs INTEGER;
```

Khi kiểm tra sau nâng cấp, cấu trúc không khớp với Entity v2: cột vừa thêm cho phép null và không có SQL default. Test có thể chỉ ra sự khác biệt schema, đồng thời dữ liệu cũ không nhận giá trị 0 như hợp đồng đã định. Cần **sửa migration SQL** và kiểm thử lại với database v1, không chữa bằng cách chỉnh tay `1.json` hoặc hạ yêu cầu NOT NULL một cách vô thức.

Một trường hợp độc lập khác là thêm `NOT NULL` nhưng **không có DEFAULT** vào bảng v1 đã có hai hàng; SQLite không thể thỏa điều kiện giá trị cho các hàng cũ theo cách `ALTER TABLE ADD COLUMN` thông thường. Thiết kế migration phải xác định giá trị hợp lệ hoặc dùng chiến lược rebuild/backfill phù hợp.

## 15. Quy trình rút gọn trước khi bàn giao thay đổi schema

Đối với một pull request của ứng dụng ghi chú, có thể dùng checklist sau:

1. **Ghi rõ schema cũ:** database class, version, JSON đã phát hành, các bảng/bản ghi quan trọng.
2. **Xác định schema mới:** Entity, cột, constraints, index, foreign key, SQL default và thay đổi cách diễn giải dữ liệu.
3. **Chọn migration:** manual hoặc auto phù hợp, có đường nâng cấp từ các version còn được hỗ trợ.
4. **Cấu hình export:** vị trí schema cố định, được build bằng Room compiler/Gradle Plugin của module thực tế.
5. **Sinh schema mới:** build và xác nhận đúng `N.json`; **không sửa những JSON lịch sử cũ**.
6. **Đối chiếu bằng Git:** thay đổi nào dự kiến, thay đổi nào bất ngờ; kiểm tra cả file đã theo dõi và untracked.
7. **Chạy migration tests:** dùng schema cũ tạo DB có dữ liệu, nâng cấp và assert cả cấu trúc lẫn nội dung.
8. **Đánh giá offline-first:** ghi chú chưa đồng bộ, outbox, đính kèm, tài khoản, quyền truy cập và worker nền không bị ảnh hưởng sai.
9. **Kiểm tra CI/variant:** tất cả database và build variant phát hành cần có schema/history và kiểm thử phù hợp.
10. **Review trước release:** chỉ kết luận an toàn sau khi có đường nâng cấp đúng, kết quả test đạt và phương án theo dõi lỗi nâng cấp trong thực tế.

**Kết luận:** `@Database(exportSchema = true)` và thư mục `schemas` được quản lý bằng Git không phải thao tác phụ, mà là **hồ sơ cấu trúc của database đã phát hành**. Giữ từng `N.json` giúp đội phát triển biết chính xác Room mong đợi điều gì ở mỗi phiên bản, review được thay đổi và dùng `MigrationTestHelper` để tái hiện database cũ. Khi kết hợp schema history với migration có chủ đích, kiểm thử dữ liệu offline và kiểm soát bản phát hành, ứng dụng Android có thể nâng cấp Room mà không dựa vào phỏng đoán hay đánh đổi ghi chú của người dùng.
