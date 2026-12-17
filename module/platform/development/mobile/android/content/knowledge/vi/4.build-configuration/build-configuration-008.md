# Cấu hình xử lý mã sinh bằng KSP cho thư viện cần dùng

Khi phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**, nhiều thư viện sử dụng annotation hoặc khai báo kiểu để tạo thêm mã nguồn trong quá trình build. Ví dụ, với **Room**, bạn khai báo `@Entity`, `@Dao` và `@Database`; công cụ xử lý mã sinh sẽ kiểm tra cấu trúc và tạo mã triển khai cần thiết để Room làm việc với SQLite. Bạn không phải tự viết các lớp triển khai được sinh ra đó.

**Kotlin Symbol Processing (KSP)** là cơ chế xử lý biểu tượng mã Kotlin dành cho các thư viện có hỗ trợ. Bài này hướng dẫn cách **cấu hình KSP trong Gradle**, thêm processor đúng module, chạy bản dựng, kiểm tra mã được sinh và xử lý các lỗi cấu hình phổ biến. Room là ví dụ xuyên suốt; nguyên tắc tương tự có thể áp dụng cho các thư viện khác khi tài liệu của thư viện xác nhận hỗ trợ KSP.

Đây là chủ đề thuộc chương **Cấu hình bản dựng** của module phát triển ứng dụng Android. Kiến thức này đặc biệt hữu ích khi dự án phát triển từ một màn hình Compose đơn giản thành ứng dụng có ViewModel, Room, đồng bộ dữ liệu ngoại tuyến, tác vụ WorkManager và nhiều module.

## 1. Mục tiêu và kiến thức cần có

Sau bài học, bạn có thể:

1. Giải thích KSP, KSP Gradle plugin và **symbol processor** của thư viện khác nhau thế nào.
2. Xác định module nào cần áp dụng KSP và dependency nào phải đặt trong cấu hình `ksp(...)`.
3. Cấu hình Gradle Kotlin DSL cho một dự án Android dùng Room và kiểm tra output mã sinh.
4. Nhận biết các ràng buộc phiên bản giữa Kotlin, KSP, Gradle, Android Gradle Plugin (AGP) và thư viện dùng processor.
5. Phân biệt các lỗi thiếu processor, processor không hỗ trợ KSP, plugin không tương thích và schema Room không được xuất.
6. Áp dụng quy tắc tổ chức tương tự với dự án nhiều module mà không cấu hình processor ở nơi không cần.

**Điều kiện đầu vào:** Dự án Android đã đồng bộ và build được với Android Studio; bạn biết cơ bản về `build.gradle.kts`, dependencies và plugin Gradle. Có thể thực hành trên một module ứng dụng `:app` hoặc module Android library dành riêng cho Room. Không cần thiết lập Compose hay ViewModel mới chỉ để kiểm tra KSP.

## 2. KSP giải quyết vấn đề gì?

Giả sử một dự án có khai báo Room:

```kotlin
@Entity(tableName = "tasks")
data class TaskEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val title: String
)

@Dao
interface TaskDao {
    @Query("SELECT * FROM tasks ORDER BY id DESC")
    fun observeTasks(): Flow<List<TaskEntity>>
}
```

Đây chỉ là **khai báo** cấu trúc dữ liệu và giao diện DAO. Để Room thực thi truy vấn và ánh xạ kết quả SQLite sang đối tượng Kotlin, Room cần mã triển khai được tạo trong lúc build. Phần mã sinh này được tạo bởi **Room compiler** thông qua công cụ xử lý được hỗ trợ.

Có ba khái niệm cần tách bạch:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **KSP** | API/hạ tầng cho phép processor đọc thông tin biểu tượng mã Kotlin và tạo output ở giai đoạn build. | Xử lý các annotation `@Dao` hoặc `@Database`. |
| **KSP Gradle plugin** | Tích hợp KSP vào hệ thống Gradle và tạo các task/configuration cần thiết. | Plugin id `com.google.devtools.ksp`. |
| **Symbol processor của thư viện** | Mã do chính thư viện cung cấp để đọc khai báo và tạo các lớp hỗ trợ cụ thể. | Artifact `androidx.room:room-compiler` của Room. |

**Chỉ áp dụng KSP Gradle plugin chưa đủ để sinh mã Room.** Bạn còn phải thêm đúng artifact processor vào cấu hình `ksp(...)` và có khai báo Room hợp lệ trong module được xử lý.

Ngược lại, chỉ thêm `room-compiler` bằng `implementation(...)` cũng không cấu hình nó làm processor cho KSP. Trong ví dụ Room, dependency thời gian chạy và dependency xử lý mã có hai mục đích khác nhau.

### 2.1. Luồng xử lý trong bản dựng

```mermaid
flowchart TD
    A["Mã Kotlin: @Entity, @Dao, @Database"] --> B["Task KSP của module"]
    C["KSP Gradle plugin"] --> B
    D["Room compiler trong ksp(...)"] --> B
    B --> E["Kiểm tra khai báo + sinh mã nguồn"]
    E --> F["Các bước biên dịch Kotlin/Java tiếp theo"]
    F --> G["Bản dựng Android qua Gradle + AGP"]
    G --> H["APK / AAB / AAR tùy module và task"]
```

Trong quy trình này, **Gradle** tổ chức task, **Gradle Wrapper** khởi chạy đúng phiên bản Gradle của dự án, **AGP** cung cấp mô hình build Android và **KSP Gradle plugin** gắn công đoạn xử lý biểu tượng vào bản dựng. **Room compiler** cung cấp logic đặc thù của Room.

KSP không tự thay thế Kotlin compiler, Room runtime, AGP hoặc cơ chế đóng gói ứng dụng. Mã sinh chỉ là một phần của quá trình build.

## 3. KSP, KAPT và annotation processing khác nhau thế nào?

Trong dự án Kotlin, bạn có thể gặp các tên sau:

| Giải pháp | Dùng khi nào? | Điểm cần nhớ |
| --- | --- | --- |
| **KSP** | Thư viện có processor hỗ trợ KSP; thường là lựa chọn phù hợp cho mã Kotlin. | Processor được đưa vào `ksp(...)`; plugin là `com.google.devtools.ksp`. |
| **KAPT** | Thư viện dùng annotation processor Java/Javac nhưng chưa có cách xử lý phù hợp bằng KSP. | Sử dụng `kapt(...)` và plugin KAPT phù hợp với cấu hình Kotlin của dự án. |
| **Java annotation processing** | Dự án/nguồn Java dùng processor theo mô hình Java. | Có thể gặp `annotationProcessor(...)` trong Gradle. |
| **Không cần processor** | Thư viện chỉ cần API/runtime bình thường. | Thêm `implementation(...)` hoặc cấu hình dependency khác theo mục đích; không tự thêm KSP. |

KSP được thiết kế để truy cập thông tin biểu tượng Kotlin mà không cần dựa vào cách tạo Java stubs của KAPT. Trong các trường hợp phù hợp, điều đó có thể giảm chi phí xử lý mã, nhưng **không có bảo đảm rằng mọi project dùng KSP đều build nhanh hơn**; kết quả phụ thuộc processor, nguồn mã, mức độ incremental và môi trường.

Có thể dùng **KSP và KAPT trong cùng một dự án** nếu hai thư viện khác nhau cần hai cơ chế khác nhau. Tuy nhiên, không nên cấu hình **cùng một processor Room** vào cả `ksp(...)` lẫn `kapt(...)` trong cùng module vì dễ làm việc sinh mã trùng lặp hoặc gây lỗi.

**Quy tắc lựa chọn:** Trước khi thêm processor, đọc hướng dẫn chính thức của **đúng thư viện và đúng phiên bản** đang dùng để xác nhận processor hỗ trợ KSP hay yêu cầu cách tích hợp khác. Không phải annotation nào cũng làm phát sinh mã và không phải thư viện dùng annotation nào cũng cần KSP.

## 4. Chuẩn bị: chọn phiên bản tương thích

KSP có phiên bản riêng và phải tương thích với công cụ Kotlin của dự án. Các đời phát hành KSP có cách quản lý phiên bản, cơ chế xử lý và yêu cầu Kotlin khác nhau; không nên áp dụng một công thức ghép số phiên bản cố định cho mọi bản KSP.

Trước khi chỉnh file, kiểm tra:

1. **Phiên bản Kotlin/cách tích hợp Kotlin** của dự án: plugin Kotlin Android riêng hoặc cơ chế Kotlin tích hợp của AGP đang dùng.
2. **Phiên bản KSP** phù hợp với Kotlin và bộ công cụ build trên thực tế.
3. **Gradle và AGP** theo cặp tương thích, cùng **JDK** mà bản dựng yêu cầu.
4. **Phiên bản Room** (hoặc thư viện khác) hỗ trợ processor KSP và có API bạn cần.
5. **Repository** để Gradle tìm plugin và artifact, thông thường gồm Google Maven và Maven Central theo hướng dẫn của thư viện.

Ví dụ vị trí cần xem trong dự án dùng Version Catalog:

```text
MyAndroidProject/
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/gradle-wrapper.properties
├── settings.gradle.kts
├── build.gradle.kts
└── app/build.gradle.kts
```

| Thông số | Thường được khai báo ở đâu? | Không nên nhầm với |
| --- | --- | --- |
| Gradle distribution | `gradle/wrapper/gradle-wrapper.properties` | Phiên bản KSP. |
| AGP | Root build script hoặc Version Catalog | Phiên bản Kotlin/Room. |
| Kotlin | Plugin/version hoặc cơ chế tích hợp Kotlin của AGP | Phiên bản Kotlin nhúng trong Gradle Kotlin DSL. |
| KSP | Plugin declaration hoặc Version Catalog | `room-compiler`. |
| Room | Version Catalog/dependencies/plugin Room | Phiên bản Gradle. |

**Không sao chép mù quáng các số phiên bản từ bài viết cũ.** Trong phần thực hành sau, ký hiệu `<KSP_VERSION>` và `<ROOM_VERSION>` là chỗ bạn **phải thay bằng phiên bản hợp lệ** theo dự án, sau khi xem tài liệu tương thích. Các chuỗi placeholder không phải dependency có thể tải thật.

Với Android Studio và AGP mới, cách áp dụng plugin Kotlin có thể thay đổi. Vì vậy các ví dụ bên dưới chỉ **thêm các dòng liên quan KSP/Room** vào cấu hình Android/Kotlin đã hoạt động của bạn, thay vì giả định tất cả dự án dùng cùng một mẫu `plugins`.

## 5. Cấu hình KSP cho Room bằng Gradle Version Catalog

Đây là cách dễ theo dõi khi dự án có nhiều dependency hoặc nhiều module. Bạn có thể dùng cách khai báo plugin trực tiếp không qua catalog, nhưng chỉ cần **một** cách quản lý phiên bản nhất quán.

Giả sử module ứng dụng tên `:app` và đã sử dụng Gradle Kotlin DSL.

### Bước 1 — Khai báo phiên bản và alias

Trong `gradle/libs.versions.toml`, **bổ sung** các khóa sau vào những bảng tương ứng đã có sẵn. Nếu các bảng `[versions]`, `[plugins]`, `[libraries]` đã tồn tại, thêm khóa bên trong chúng, **không tạo bảng trùng tên**.

```toml
[versions]
# Thay các chuỗi placeholder bằng phiên bản tương thích thực tế.
room = "<ROOM_VERSION>"
ksp = "<KSP_VERSION>"

[plugins]
ksp = { id = "com.google.devtools.ksp", version.ref = "ksp" }
room = { id = "androidx.room", version.ref = "room" }

[libraries]
room-runtime = { module = "androidx.room:room-runtime", version.ref = "room" }
room-compiler = { module = "androidx.room:room-compiler", version.ref = "room" }
```

Trong ví dụ:

- `libs.plugins.ksp` đại diện KSP Gradle plugin.
- `libs.plugins.room` đại diện **Room Gradle plugin**, dùng để hỗ trợ cấu hình Room, đặc biệt đường dẫn lưu schema. Đây là **plugin khác với KSP**.
- `libs.room.runtime` là API/runtime Room.
- `libs.room.compiler` là processor Room được gắn vào KSP.

Nếu tên alias đã tồn tại với ý nghĩa khác trong dự án, hãy dùng tên không trùng và cập nhật các tham chiếu tương ứng. Dự án có thể không dùng Room Gradle plugin; khi đó cách cấu hình schema được trình bày ở mục 6.

### Bước 2 — Khai báo plugin ở root

Nếu dự án đang tập trung quản lý plugin ở root, bổ sung vào khối `plugins` của `build.gradle.kts` **ở thư mục gốc**:

```kotlin
plugins {
    // Các alias plugin khác của dự án vẫn giữ nguyên.
    alias(libs.plugins.ksp) apply false
    alias(libs.plugins.room) apply false
}
```

`apply false` có nghĩa plugin được khai báo/giải quyết phiên bản cho build nhưng chưa được áp dụng vào **root project**. Module xử lý annotation sẽ áp dụng plugin cụ thể ở bước tiếp theo.

Không bắt buộc mọi dự án đều có dòng khai báo plugin ở root: có thể dùng `pluginManagement` hoặc cơ chế version catalog phù hợp. Vấn đề cần bảo đảm là **plugin version được giải quyết đúng** và plugin **được áp dụng vào module sở hữu nguồn mã cần xử lý**.

### Bước 3 — Áp dụng plugin trong module chứa Room

Trong `app/build.gradle.kts`, thêm plugin KSP và, nếu chọn sử dụng, Room Gradle plugin vào khối `plugins` sẵn có:

```kotlin
plugins {
    // Giữ các plugin Android/Kotlin/Compose hiện có của module.
    alias(libs.plugins.ksp)
    alias(libs.plugins.room)
}
```

Tiếp theo, thêm các dependency:

```kotlin
dependencies {
    // Room API và runtime được đóng gói cùng ứng dụng khi cần.
    implementation(libs.room.runtime)

    // Room compiler chạy trong giai đoạn KSP; không phải runtime library.
    ksp(libs.room.compiler)
}
```

Đây là **đoạn bổ sung**, không phải toàn bộ tệp `app/build.gradle.kts`. Dự án còn cần plugin `com.android.application`, cấu hình `android { ... }`, Kotlin/Compose và dependencies khác tùy kiến trúc đã dùng.

Nếu bạn sử dụng Room với Kotlin coroutines và `Flow`, giữ các dependency coroutine phù hợp với dự án. Tùy phiên bản Room, một số API từng nằm trong artifact `room-ktx` có thể đã được chuyển vào `room-runtime`; hãy tra tài liệu phiên bản Room bạn chọn trước khi thêm `room-ktx`. **Room không được tạo ra bằng cách thêm Compose hay WorkManager vào `ksp(...)`.**

### Bước 4 — Cấu hình xuất schema Room

Room có thể xuất thông tin schema thành file JSON. Các file này hữu ích để theo dõi lịch sử cấu trúc database và kiểm thử migration sau này.

Với **Room Gradle plugin** đã áp dụng ở bước 3, thêm vào `app/build.gradle.kts`:

```kotlin
room {
    schemaDirectory("$projectDir/schemas")
}
```

Thư mục `schemas` sẽ chứa các file schema được sinh theo phiên bản database và cấu hình variant thích hợp. Đường dẫn/tổ chức chính xác phụ thuộc Room và plugin. Bạn nên **lưu schema vào version control** nếu dự án cần theo dõi migration.

Trong source Kotlin, bật export:

```kotlin
@Database(
    entities = [TaskEntity::class],
    version = 1,
    exportSchema = true
)
abstract class TaskDatabase : RoomDatabase() {
    abstract fun taskDao(): TaskDao
}
```

Ở đây `exportSchema = true` là chủ đích xuất schema; đường dẫn nhận schema được cấu hình bởi Room Gradle plugin. Nếu thư viện hoặc module không dùng Room thì không cần áp dụng Room Gradle plugin chỉ vì nó dùng KSP cho processor khác.

### 5.1. Phân biệt cấu hình plugin và processor

Một lỗi phổ biến là thêm KSP plugin nhưng quên `ksp(libs.room.compiler)`. Hãy đối chiếu:

| Dòng cấu hình | Vai trò | Nếu thiếu |
| --- | --- | --- |
| `alias(libs.plugins.ksp)` | Cho Gradle biết module cần thực hiện KSP. | Configuration/task KSP của module có thể không được tạo. |
| `implementation(libs.room.runtime)` | Thêm Room API/runtime để source app tham chiếu và sử dụng. | Các type Room có thể không resolve hoặc thiếu thư viện lúc chạy. |
| `ksp(libs.room.compiler)` | Nạp Room processor cho bước xử lý biểu tượng. | Mã triển khai Room có thể không được sinh. |
| `alias(libs.plugins.room)` | Áp dụng plugin hỗ trợ Room build, bao gồm cấu hình schema. | Nếu dùng `room { ... }`, DSL đó không có; có thể dùng cách cấu hình schema khác theo Room. |
| `room { schemaDirectory(...) }` | Chỉ định nơi lưu schema cho Room plugin. | Không có cấu hình thư mục schema theo cách dùng plugin này. |

## 6. Cách cấu hình không dùng Room Gradle plugin

Nếu thư viện hoặc phiên bản Room của bạn dùng cách truyền tùy chọn cho processor, một ví dụ giản lược là:

```kotlin
plugins {
    // Các plugin Android/Kotlin hiện có vẫn được giữ.
    alias(libs.plugins.ksp)
}

dependencies {
    implementation(libs.room.runtime)
    ksp(libs.room.compiler)
}

ksp {
    arg("room.schemaLocation", "$projectDir/schemas")
}
```

**Chỉ dùng một cách cấu hình vị trí xuất schema Room cho cùng mục đích.** Khi đã sử dụng Room Gradle plugin với `room { schemaDirectory(...) }`, thông thường không cần tự thêm `room.schemaLocation` như trên.

Ở dự án lớn, việc khai báo đường dẫn output trực tiếp trong `arg(...)` có thể không mang đầy đủ metadata đầu vào/đầu ra cho tác vụ Gradle, từ đó ảnh hưởng đến cache hoặc incremental build. Room Gradle plugin hỗ trợ việc quản lý schema theo variant và là hướng nên ưu tiên khi đáp ứng được yêu cầu phiên bản của dự án. Nếu dùng tùy chọn processor thủ công, hãy làm theo hướng dẫn chính thức của Room/KSP về khai báo đường dẫn và các Gradle task liên quan.

Một số processor có **tên argument riêng** và hoàn toàn không dùng `room.schemaLocation`. Không sao chép khối `ksp { arg(...) }` của Room sang thư viện khác nếu tài liệu của thư viện không yêu cầu.

## 7. Ví dụ đầy đủ về nguồn mã Room để kiểm tra KSP

Sau khi cấu hình build, hãy tạo các khai báo Kotlin trong **module đã áp dụng KSP**. Đây là ví dụ tối thiểu về một danh sách công việc cục bộ, phù hợp cho một ứng dụng Compose có màn hình danh sách và ViewModel.

### 7.1. Entity

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "tasks")
data class TaskEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0,
    val title: String,
    val isDone: Boolean = false
)
```

Annotation `@Entity` báo cho Room rằng `TaskEntity` đại diện cho bảng `tasks`; `@PrimaryKey` mô tả cột khóa chính. Định nghĩa này chưa tự chạy SQL hoặc tự tạo database.

### 7.2. DAO

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface TaskDao {
    @Query("SELECT * FROM tasks ORDER BY id DESC")
    fun observeTasks(): Flow<List<TaskEntity>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(task: TaskEntity)
}
```

Room compiler phân tích annotation trên DAO, đối chiếu tên bảng/cột và tạo mã thực thi tương ứng. `Flow` cho phép tầng ViewModel quan sát thay đổi dữ liệu theo mô hình phản ứng, hữu ích cho Jetpack Compose; ví dụ này không bắt buộc phải viết ViewModel mới.

### 7.3. Database

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [TaskEntity::class],
    version = 1,
    exportSchema = true
)
abstract class TaskDatabase : RoomDatabase() {
    abstract fun taskDao(): TaskDao
}
```

Đặt `TaskEntity`, `TaskDao` và `TaskDatabase` trong source set phù hợp, thông thường `src/main/java/...` hoặc `src/main/kotlin/...` của module.

Sau khi build thành công, Room sẽ cung cấp mã triển khai cần thiết, ví dụ một lớp nội bộ được sinh có tên liên quan `TaskDatabase_Impl`. **Không tự viết hoặc sửa lớp sinh mã**, cũng không nên import trực tiếp implementation đó vào code nghiệp vụ.

### 7.4. Sử dụng Room runtime

Ví dụ khởi tạo database từ application context:

```kotlin
import android.content.Context
import androidx.room.Room

fun createTaskDatabase(context: Context): TaskDatabase =
    Room.databaseBuilder(
        context.applicationContext,
        TaskDatabase::class.java,
        "tasks.db"
    ).build()
```

Trong ứng dụng thực, nên quản lý instance database theo vòng đời ứng dụng, thường thông qua dependency injection hoặc một provider có vòng đời phù hợp. Không tạo database mới mỗi lần Compose recomposition. Việc truy cập DAO có thể dùng coroutine và `Flow`; không thực hiện truy vấn blocking trên main thread.

Room runtime sử dụng các lớp được sinh trong quá trình build. Nếu processor chưa chạy đúng, bạn có thể thấy lỗi build hoặc lỗi runtime liên quan implementation database bị thiếu. Đó là lúc cần quay lại phần cấu hình KSP và logs.

## 8. Build và quan sát kết quả mã được sinh

Sau khi lưu cấu hình và nguồn mã:

1. Dùng **Sync Project with Gradle Files** trong Android Studio.
2. Kiểm tra Build Output; nếu Sync lỗi, xử lý plugin version, repository hoặc DSL trước khi truy lỗi nguồn Kotlin.
3. Chạy task build phù hợp. Trên Windows PowerShell, ở thư mục gốc project:

```powershell
.\gradlew.bat :app:assembleDebug --stacktrace
```

Trên macOS/Linux:

```bash
./gradlew :app:assembleDebug --stacktrace
```

Đổi `:app` thành đường dẫn module thực nếu project không dùng tên này. Khi build thành công, các task KSP tương ứng với nguồn mã/variant thường được chạy theo đồ thị task của Gradle.

### 8.1. Tìm task KSP

Để xem các task mà module hỗ trợ, có thể chạy:

```powershell
.\gradlew.bat :app:tasks --all
```

Bạn có thể thấy các tên task có tiền tố `ksp`, chẳng hạn một dạng `kspDebugKotlin` trong một số cấu hình Android/Kotlin. **Tên task thực tế phụ thuộc loại module, phiên bản plugin, target và variant**; không nên xem một tên mẫu là yêu cầu cố định cho tất cả dự án. Dùng `tasks --all` hoặc Gradle task tree trong IDE để xác minh.

### 8.2. Tìm output sinh mã

Output KSP nằm dưới **thư mục build của module**, thường gặp cấu trúc như:

```text
app/
└── build/
    └── generated/
        └── ksp/
            └── debug/
                ├── kotlin/
                └── java/
```

Đây là ví dụ bố cục thư mục, không phải hợp đồng đường dẫn bất biến. Với các plugin hoặc build variant khác, vị trí output có thể thay đổi. Tìm các file có tên liên quan Room database/DAO; sự xuất hiện và tên file cụ thể phụ thuộc phiên bản và cách sinh mã.

**Không chỉnh sửa file trong `build/generated/...`:** đây là output trung gian, có thể bị tái tạo hoặc xóa trong lần build tiếp theo. Nếu cần đổi truy vấn, schema hay mapper, sửa source `@Dao`/`@Entity`/`@Database` và chạy lại build.

### 8.3. Kiểm tra kết quả đúng

Một lần build đủ điều kiện xác nhận KSP hoạt động khi:

- Module áp dụng KSP plugin và cấu hình processor hợp lệ.
- Task build debug hoàn tất mà không có lỗi xử lý annotation.
- Các khai báo Room được compiler chấp nhận; code sinh được tích hợp vào quá trình biên dịch.
- Nếu đã bật xuất schema, file schema JSON xuất hiện ở đường dẫn đã cấu hình.
- Ứng dụng có thể khởi tạo Room database và thực thi DAO trên thiết bị/emulator khi thực hành runtime.

**Sync thành công không đủ** để kết luận mã Room được tạo đúng. Tương tự, có file trong `build/generated` từ bản dựng cũ không chứng minh rằng lần build hiện tại đã chạy processor. Để kiểm tra, xem output của task hiện tại và thay đổi nhỏ có chủ đích trong source rồi build lại khi cần.

## 9. Tổ chức KSP trong dự án nhiều module

Giả sử bạn tách ứng dụng thành:

```text
MyAndroidProject/
├── app/
│   └── build.gradle.kts
├── core/
│   └── database/
│       ├── build.gradle.kts
│       └── src/main/kotlin/.../
└── gradle/
    └── libs.versions.toml
```

Trong ví dụ, khai báo `@Entity`, `@Dao` và `@Database` nằm trong module `:core:database`, một **Android library module**. Lúc này:

- Áp dụng **KSP** và khai báo `ksp(libs.room.compiler)` trong `:core:database`, nơi Room annotations cần được xử lý.
- Khai báo `implementation(libs.room.runtime)` trong module database, cùng Room Gradle plugin và schema location nếu sử dụng.
- Module `:app` tham chiếu `implementation(project(":core:database"))` và dùng API mà module database công khai.
- Không cần tự động áp dụng KSP ở `:app` chỉ vì app **phụ thuộc** vào database module. Chỉ áp dụng khi chính `:app` cũng có mã cần processor xử lý.

Ví dụ phần phụ thuộc app:

```kotlin
dependencies {
    implementation(project(":core:database"))
}
```

**Cần phân biệt nơi có mã nguồn annotation với nơi tiêu thụ thư viện.** Nếu `@Database` trong `:core:database`, đặt processor Room ở module đó. Nếu annotation ở nhiều module và processor yêu cầu xử lý riêng cho từng module, cấu hình KSP trong từng module liên quan.

Một cơ chế plugin version tập trung không có nghĩa plugin đã được **apply** vào mọi module. Root có `alias(libs.plugins.ksp) apply false` chỉ là bước chuẩn bị; mỗi module cần áp dụng thật nếu có mã phải xử lý.

## 10. Cấu hình KSP cho thư viện khác Room

Các thư viện có thể sử dụng mã sinh cho mục đích khác nhau, chẳng hạn DI, serialization hoặc adapter. Tuy nhiên, **đường dẫn dependency và processor artifact là đặc thù của từng thư viện và từng phiên bản**.

Cách quyết định:

1. Xác nhận thư viện có **processor hỗ trợ KSP** cho version đang dùng hay không.
2. Xác định dependency **runtime/API** và dependency **processor** chính xác.
3. Áp dụng plugin KSP trong module chứa mã cần xử lý.
4. Đặt artifact processor vào `ksp("group:artifact:version")` hoặc alias tương đương theo tài liệu.
5. Bổ sung các plugin/argument/thư mục output riêng nếu thư viện yêu cầu.
6. Build và kiểm tra mã sinh hoặc tác dụng được tài liệu thư viện mô tả.

Ví dụ **khái niệm**, chưa chỉ định artifact thật:

```kotlin
dependencies {
    implementation("group.example:library-runtime:<LIB_VERSION>")
    ksp("group.example:library-processor:<LIB_VERSION>")
}
```

Đây **không phải** tọa độ Maven có thể sử dụng; chúng minh họa rằng hai dependency có mục đích riêng. Nếu thư viện không công bố processor tương thích KSP, không tự đoán tên artifact bằng cách thêm hậu tố `-compiler`, `-ksp` hoặc `-processor`.

Ví dụ các thư viện trong ứng dụng:

| Thư viện/nhóm tính năng | Có tự động cần KSP không? | Cách quyết định |
| --- | --- | --- |
| **Room** | Cần processor khi khai báo Room database/DAO/entity theo hướng dẫn Room; có thể dùng KSP. | Dùng `room-compiler` ở `ksp(...)` khi chọn nhánh KSP. |
| **Hilt / dependency injection** | Có thể cần processor, nhưng còn có plugin và dependency khác. | Theo tài liệu Hilt đúng phiên bản; processor và plugin Hilt không phải một. |
| **Moshi code generation** | Có thể có processor phục vụ adapter sinh mã. | Xác nhận cấu hình KSP và artifact codegen cho phiên bản Moshi đang dùng. |
| **Jetpack Compose UI** | Viết `@Composable` không có nghĩa phải thêm KSP. | Dùng cơ chế Compose compiler phù hợp Kotlin/AGP. |
| **ViewModel** | Sử dụng ViewModel thông thường không đòi KSP. | Xem dependency AndroidX cần dùng; KSP chỉ xuất hiện nếu thư viện processor khác yêu cầu. |
| **WorkManager** | Chỉ khai báo Worker thông thường không đòi KSP. | Cấu hình WorkManager runtime; nếu dùng integration sinh mã đặc thù thì theo tài liệu integration đó. |

Đừng gộp tất cả dependency processor vào `implementation(...)`; cũng đừng dùng `ksp(...)` cho mọi thư viện chỉ vì ứng dụng có áp dụng plugin KSP.

## 11. Lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Nơi kiểm tra và cách xử lý |
| --- | --- | --- |
| `Unresolved reference: ksp` trong Gradle Kotlin DSL | Module chưa apply plugin KSP hoặc alias/plugin không được giải quyết. | Kiểm tra `plugins` tại **đúng module**, plugin id, alias và phiên bản. |
| Gradle không tìm thấy `com.google.devtools.ksp` | Phiên bản plugin không có, repository cấu hình thiếu hoặc vấn đề mạng/proxy. | Kiểm tra `pluginManagement.repositories` và bản KSP đã chọn. |
| Lỗi Kotlin/KSP không tương thích | KSP không hỗ trợ phiên bản Kotlin/toolchain hiện tại. | Đối chiếu release notes/compatibility của KSP, Kotlin, AGP; cập nhật theo bộ tương thích. |
| Room type compile được nhưng lỗi thiếu database implementation khi chạy | Room processor không được chạy hoặc không tạo được mã; có thể có output cũ gây hiểu nhầm. | Xem `ksp(libs.room.compiler)`, task KSP, annotation errors và output build hiện tại. |
| Báo lỗi SQL từ `@Query` | Tên bảng/cột, kiểu trả về, schema hoặc khai báo DAO sai. | Đọc lỗi **Room processor** ở Build Output; sửa mã nguồn thay vì tắt KSP. |
| Không thấy file schema JSON | Chưa bật export, đường dẫn schema sai, plugin Room chưa áp dụng hoặc build chưa chạy processor thành công. | Kiểm tra `exportSchema`, `room { schemaDirectory(...) }` và task build. |
| `Unresolved reference: room` trong Gradle | Dùng `room { }` nhưng chưa áp dụng Room Gradle plugin hoặc version không phù hợp. | Kiểm tra `alias(libs.plugins.room)` trong module và version Room plugin. |
| Lỗi duplicate generated class / duplicate processor | Đã cấu hình trùng processor ở KSP và KAPT hoặc giữ cấu hình cũ sau migration. | Kiểm tra `dependencies` và plugin áp dụng; giữ cơ chế xử lý phù hợp. |
| Build tại máy cá nhân thành công nhưng CI thất bại | Khác JDK, Gradle/AGP/KSP, cache, SDK, repository, secret hoặc nguồn dependency. | Dùng Wrapper, kiểm tra toolchain CI và chạy cùng task; xem log lỗi đầu tiên. |
| `kspDebugKotlin` không thấy trong task list | Module/variant khác, tên task thay đổi hoặc plugin chưa áp dụng. | Dùng `:module:tasks --all` và xác định module chứa annotation. |
| Chỉ thay đổi `build/generated` rồi nội dung biến mất | Đang sửa output tự sinh. | Chỉnh source hoặc option của processor; build lại để tạo output mới. |

### 11.1. Quy trình tìm lỗi có thứ tự

Khi build lỗi sau khi thêm thư viện dùng KSP, hãy xử lý theo thứ tự:

1. **Lỗi phân giải plugin:** Gradle có tải/nhận KSP Gradle plugin và Room plugin được không?
2. **Lỗi tương thích:** Kotlin, KSP, Gradle, AGP và JDK có tương thích không?
3. **Lỗi dependency:** `room-runtime` và `room-compiler` có đúng group/artifact/version không? Processor có trong `ksp(...)`?
4. **Lỗi annotation/source:** `@Entity`, `@Dao`, `@Database` và câu SQL có hợp lệ không?
5. **Lỗi output/packaging:** Build task có chạy, schema có được xuất, class sinh có được biên dịch và đóng gói không?
6. **Lỗi runtime:** Nếu build thành công nhưng app gặp lỗi, xem Logcat và stack trace để phân biệt lỗi Room do dữ liệu/logic với lỗi thiếu implementation.

Đừng dùng `clean` hoặc xóa toàn bộ cache như giải pháp mặc định. Nếu build vẫn dùng output cũ và đã xác định cache là yếu tố cần kiểm tra, có thể chạy build lại theo cơ chế Gradle phù hợp, nhưng trước tiên cần đọc lỗi và kiểm tra cấu hình nguồn.

### 11.2. Phân biệt lỗi plugin và lỗi processor

Ví dụ:

- Thông báo **Plugin [id: 'com.google.devtools.ksp', version: ...] was not found** xuất hiện trước khi processor chạy. Bạn cần sửa **plugin/repositories/version**.
- Thông báo liên quan **Room compiler** và câu lệnh SQL hoặc thiếu primary key cho `@Entity` có nghĩa processor đã tham gia kiểm tra và phát hiện lỗi **mã khai báo**.
- Thông báo **Unresolved reference: TaskDatabase_Impl** thường đến từ việc cố gọi một class sinh mã trực tiếp; Room application code nên dùng `Room.databaseBuilder` với type `TaskDatabase`, không gọi implementation nội bộ.
- Nếu app build thành công nhưng database không khởi tạo được, điều tra stack trace và xác nhận mã Room được sinh/thêm vào bản dựng hiện tại. Đừng kết luận ngay đó là lỗi KSP nếu nguyên nhân thực là migration không hợp lệ hoặc đường dẫn database.

## 12. Incremental build, schema và quy trình nhóm

Cấu hình KSP cần hoạt động tốt trên máy phát triển và CI, đặc biệt khi Room database tăng phiên bản.

### 12.1. Incremental build

KSP hỗ trợ một số cơ chế tăng tốc và xử lý tăng dần, nhưng kết quả phụ thuộc cả processor và cách quản lý input/output. Khi một annotation thay đổi, phần mã được sinh liên quan có thể phải được tạo lại; task khác sau đó biên dịch output mới.

Một số lưu ý:

- Không lưu mã `build/generated` thủ công vào repository; thường chỉ cần commit source và cấu hình build.
- Không phụ thuộc vào đường dẫn output nội bộ cố định trong script tự viết nếu không có lý do rõ ràng và kiểm tra phiên bản.
- Không vô hiệu hóa caching/incremental trên toàn dự án chỉ để bỏ qua lỗi processor; chẩn đoán nguồn lỗi trước.
- Đặt bộ plugin và processor đúng module giúp hạn chế công việc thừa trong bản dựng nhiều module.

### 12.2. Xuất schema để quản lý migration

Với Room, **schema JSON là ngoại lệ hữu ích** so với những file mã sinh khác: nên lưu để theo dõi lịch sử database, hỗ trợ kiểm thử migration. Khi version database tăng từ `1` lên `2`, cần:

1. Thay đổi `@Entity`, `@Database(version = 2)` và migration theo yêu cầu.
2. Build để Room compiler kiểm tra cấu trúc và tạo schema tương ứng.
3. Xem thay đổi trong thư mục schema đã cấu hình; lưu schema được dự án cần.
4. Viết/chạy kiểm thử migration để bảo đảm dữ liệu cũ được chuyển đúng khi nâng cấp app.

**Chỉ xuất schema không tự tạo migration an toàn cho mọi thay đổi.** Bạn cần định nghĩa đường di chuyển dữ liệu phù hợp hoặc sử dụng auto-migration trong những trường hợp Room hỗ trợ, rồi kiểm thử với dữ liệu thực tế.

### 12.3. CI

Một CI build Android có thể dùng Gradle Wrapper để chạy:

```bash
./gradlew :app:assembleDebug :app:testDebugUnitTest
```

Task kiểm thử chính xác phụ thuộc module và build variants. CI cần JDK/SDK phù hợp, repository truy cập được và bộ dependency/plugin đồng bộ với source. Wrapper chọn Gradle distribution, **không tự đảm bảo phiên bản KSP, Kotlin, Room hoặc Android SDK đúng**.

Với cấu hình dùng Version Catalog, cập nhật version cho plugin/processor ở nơi chung và review thay đổi file schema tương ứng. Tránh cài đặt một KSP version ngoài tầm quản lý của repository chỉ trên một máy.

## 13. Bài thực hành tự làm

### Bài A — Thêm KSP cho Room

**Đầu vào:** Một dự án Android Kotlin đã build thành công, có `:app` hoặc một Android library module tương ứng; project dùng Gradle Kotlin DSL. Bạn chọn các phiên bản Kotlin/AGP/KSP/Room thực tế tương thích, không sử dụng placeholder trong cấu hình cuối cùng.

**Yêu cầu thực hiện:**

1. Xác định module sẽ chứa `TaskEntity`, `TaskDao`, `TaskDatabase`.
2. Bổ sung alias/version KSP và Room vào Version Catalog hiện có, không tạo bảng TOML trùng tên.
3. Apply KSP trong module chứa Room annotation; thêm `implementation(room-runtime)` và `ksp(room-compiler)` theo alias đã đặt.
4. Nếu dự án hỗ trợ Room Gradle plugin, cấu hình `schemaDirectory` và bật `exportSchema`.
5. Tạo ba khai báo Room ở mục 7, đồng bộ Gradle rồi build bằng Wrapper.
6. Ghi lại task KSP chạy trong Build Output, kết quả build, vị trí schema và vị trí mã được sinh.
7. Giải thích vì sao module sử dụng `TaskDatabase` nhưng không khai báo Room annotation mới có thể không cần apply KSP.

Ghi kết quả theo bảng:

| Tiêu chí | Kết quả cần ghi |
| --- | --- |
| Module chứa annotation | [Tên module] |
| Phiên bản Kotlin/AGP/KSP/Room | [Các giá trị thực từ dự án] |
| Tệp áp dụng plugin KSP | [Đường dẫn `build.gradle.kts`] |
| Dependency processor | [Artifact nằm trong `ksp(...)`] |
| Task và trạng thái build | [Task thực tế, PASS/FAIL] |
| Vị trí mã sinh | [Đường dẫn thực tế nếu có] |
| Vị trí schema | [Đường dẫn và file JSON nếu có] |

**Tiêu chí hoàn thành:** Project build thành công, Room annotation được processor xử lý, mã cần thiết được sinh, schema được xuất nếu đã cấu hình và bạn giải thích được mỗi thay đổi Gradle phục vụ thành phần nào.

### Bài B — Chọn cấu hình đúng

Cho ba tình huống độc lập:

1. Module `:core:database` có khai báo `@Database`, nhưng `:app` chỉ dùng API từ module đó. Cả hai module có cần `ksp(libs.room.compiler)`?
2. Bạn đã apply `com.google.devtools.ksp` nhưng quên `ksp(libs.room.compiler)`, trong khi đã thêm `implementation(libs.room.runtime)`. Có thể coi Room compiler đã được cấu hình đúng không?
3. Một thư viện xử lý annotation chỉ công bố hướng dẫn KAPT cho phiên bản bạn đang dùng. Bạn có nên tự đổi dependency của nó sang `ksp(...)` không?

**Gợi ý tự đối chiếu:**

- (1) Cấu hình processor ở module chứa annotations cần được xử lý. Module `:app` không tự động cần KSP chỉ vì phụ thuộc vào module database.
- (2) Không. KSP Gradle plugin và Room compiler là hai thành phần khác nhau; cần khai báo processor vào configuration KSP.
- (3) Không nên tự giả định hỗ trợ KSP. Kiểm tra tài liệu và bản cập nhật thư viện; chỉ chuyển khi processor phù hợp đã được cung cấp.

## 14. Ghi nhớ

- **KSP Gradle plugin** gắn bước xử lý mã vào build; **processor của thư viện** mới chứa logic sinh mã đặc thù.
- Room thường cần đồng thời **runtime dependency** trong `implementation(...)` và **compiler dependency** trong `ksp(...)` nếu dùng KSP.
- Áp dụng KSP trong **module chứa mã cần xử lý**, không bắt buộc tại mọi module của ứng dụng.
- **Room Gradle plugin** là plugin khác với KSP, hữu ích để khai báo và quản lý đường dẫn schema; file JSON schema nên được quản lý khi cần migration.
- Kiểm tra **tính tương thích Kotlin–KSP–AGP–Gradle–JDK–Room** trước khi đổi phiên bản; tránh suy ra compatibility chỉ từ chuỗi số.
- Khi gặp lỗi, phân biệt **plugin resolution**, **processor dependency**, **annotation/source**, **generated output** và **runtime**.

### Tài liệu tham khảo chính thức

- [Kotlin Symbol Processing — Tổng quan và hướng dẫn](https://kotlinlang.org/docs/ksp-overview.html).
- [KSP — Quickstart](https://kotlinlang.org/docs/ksp-quickstart.html).
- [KSP — GitHub và hướng dẫn phiên bản](https://github.com/google/ksp).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
- [Android Developers — Room release notes](https://developer.android.com/jetpack/androidx/releases/room).
- [Android Developers — Cấu hình build](https://developer.android.com/build).
