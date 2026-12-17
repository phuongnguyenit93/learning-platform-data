# Nhập và xuất ghi chú mà không phụ thuộc đường dẫn tệp thật

> **Chương:** DataStore và tệp  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình bằng ViewModel/Flow, lưu ghi chú với Room, đồng bộ offline thông qua WorkManager, kiểm thử trên thiết bị và phát hành qua Google Play.

Người dùng muốn **xuất các ghi chú ra một tệp JSON** để giữ bản sao, rồi **nhập lại từ tệp** trên thiết bị khác. Trên Android, họ có thể chọn một tài liệu trong thư mục Downloads, trên thiết bị USB hoặc ở một nhà cung cấp lưu trữ đám mây. Ứng dụng không nên giả định mọi tài liệu đều có đường dẫn thật dạng `/storage/emulated/0/Download/notes.json` hoặc có thể mở bằng `File(uri.path!!)`. Đường dẫn hiển thị trong trình chọn tài liệu có thể không đại diện cho một file hệ thống mà tiến trình app được phép truy cập.

Giải pháp phù hợp là **Storage Access Framework (SAF)**: để hệ thống hiển thị trình chọn tài liệu, nhận một **`Uri`** đại diện cho tài liệu được chọn và dùng **`ContentResolver`** để mở luồng đọc/ghi. Với Kotlin/Jetpack Compose, bạn có thể dùng `ActivityResultContracts.OpenDocument` và `ActivityResultContracts.CreateDocument` thay cho việc tự xử lý `startActivityForResult` đã cũ.

Bài xây dựng một luồng import/export có chủ đích: **Room là nguồn dữ liệu ghi chú**, JSON là định dạng sao lưu trao đổi, DataStore chỉ giữ những tùy chọn nhỏ nếu cần. Tệp nhập được kiểm tra định dạng/kích thước/phiên bản trước khi ghi Room bằng transaction. Nếu người dùng hủy trình chọn, bị từ chối quyền, tệp không hợp lệ hoặc nhà cung cấp gặp lỗi, ứng dụng không được làm mất dữ liệu cũ.

> **Phạm vi ví dụ:** Dữ liệu và tên `ghi-chu-backup.json` là giả định học tập. Bản sao lưu JSON phiên bản `1` chỉ chứa `title`, `content`, `isPinned` và `updatedAtMillis`; **không giữ ID nội bộ Room**. Chính sách nhập trong bài là **thêm bản sao mới** vào database hiện có, không ghi đè hoặc xóa ghi chú. Vì vậy nhập cùng tệp hai lần có thể tạo bản sao trùng. Bài sẽ nói rõ cách thiết kế import idempotent khi sản phẩm cần; không giả vờ đã giải quyết vấn đề đó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đường dẫn file thật**, **`content://` URI** và quyền truy cập do người dùng cấp thông qua SAF.
2. Sử dụng `OpenDocument` để chọn tệp JSON cần nhập và `CreateDocument` để chọn nơi/tên tệp xuất, không tự dự đoán đường dẫn Downloads.
3. Đọc và ghi qua `ContentResolver.openInputStream()` / `openOutputStream()`; đóng stream đúng cách và xử lý lỗi I/O.
4. Thiết kế một định dạng JSON có `format`, `schemaVersion`, giới hạn kích thước và quy tắc kiểm tra dữ liệu trước khi ghi Room.
5. Thực hiện import trong Room transaction để không nhập được một nửa tập ghi chú khi có lỗi ghi.
6. Kết nối service import/export với ViewModel và Jetpack Compose qua Activity Result APIs, hiển thị trạng thái chờ/thành công/lỗi/hủy.
7. Giải thích khi nào cần `takePersistableUriPermission()` và tại sao lưu chuỗi URI vào DataStore **không tự giữ quyền đọc file**.
8. Kiểm thử tệp không hợp lệ, người dùng hủy, quyền bị thu hồi, file đám mây, nhập lặp và sai phiên bản sao lưu.
9. Biết khi nào nên dùng Room, DataStore, SAF, MediaStore hay WorkManager trong kiến trúc Android.

## 1. Vì sao không phụ thuộc đường dẫn tệp thật?

Một đường dẫn truyền thống là chuỗi trỏ tới file trên filesystem:

```text
/storage/emulated/0/Download/ghi-chu-backup.json
```

Trong các phiên bản Android hiện đại, **scoped storage** giới hạn cách app truy cập bộ nhớ chung. Hơn nữa, tài liệu được chọn có thể đến từ một **DocumentsProvider** ở đám mây hoặc nguồn nội dung không có đường dẫn filesystem ổn định mà ứng dụng biết được.

Một URI từ SAF có thể trông như:

```text
content://com.android.providers.downloads.documents/document/...
```

Đây chỉ là **ví dụ cấu trúc URI**; chuỗi và authority thực tế tùy nhà cung cấp. URI là định danh để giao tiếp với `ContentResolver`, **không phải đường dẫn POSIX**. `uri.path` thường là phần định danh nội bộ của provider; không được đưa nó vào `File(uri.path!!)` để thử mở file.

| Cách làm | Kết quả/rủi ro | Kết luận |
| --- | --- | --- |
| `File("/sdcard/Download/notes.json")` | Phụ thuộc đường dẫn và quyền truy cập filesystem, dễ sai trên thiết bị/provider khác. | Không dùng làm thiết kế import/export cho tài liệu người dùng chọn. |
| `File(uri.path!!)` | Nhầm path component trong content URI với đường dẫn thật. | **Sai về mô hình** với `content://`. |
| `ContentResolver.openInputStream(uri)` | Yêu cầu provider mở luồng đọc theo quyền đã cấp. | Phù hợp cho import từ SAF. |
| `ContentResolver.openOutputStream(uri, "wt")` | Yêu cầu provider mở luồng ghi, thường với ý định truncate. | Phù hợp cho export; phải xử lý lỗi/khác biệt provider. |
| `DocumentsContract` / `DocumentFile` | Làm việc với metadata, document/tree URI theo hợp đồng. | Hữu ích khi cần thao tác nâng cao, không thay thế quyền URI. |
| `Environment.getExternalStorageDirectory()` để viết trực tiếp | API/cơ chế legacy và chính sách truy cập bị hạn chế. | Không dùng cho ví dụ chia sẻ JSON hiện đại. |

### Người dùng chọn tài liệu, ứng dụng dùng quyền theo URI

```mermaid
flowchart LR
    A["Compose: Nhập ghi chú"] --> B["SAF OpenDocument"]
    B --> C["Người dùng chọn tài liệu"]
    C --> D["content:// Uri + quyền đọc"]
    D --> E["ContentResolver InputStream"]
    E --> F["Đọc JSON và kiểm tra"]
    F --> G["Room transaction"]
    G --> H["ViewModel / Flow / Compose"]
```

Ở chiều xuất:

```mermaid
flowchart LR
    A["Compose: Xuất ghi chú"] --> B["SAF CreateDocument"]
    B --> C["Người dùng chọn nơi lưu"]
    C --> D["content:// Uri + quyền ghi"]
    D --> E["Room snapshot + JSON"]
    E --> F["ContentResolver OutputStream"]
    F --> G["Tài liệu do provider quản lý"]
```

**Nhà cung cấp có thể ở local hoặc cloud.** App không cần biết và không nên giả định file nằm trên phân vùng nội bộ nào. Khi tài liệu ở cloud, việc đọc/ghi có thể chậm hoặc thất bại do mạng, hạn ngạch hoặc tài khoản provider, dù chính ứng dụng của bạn không gọi HTTP trực tiếp.

## 2. Chọn API đúng: OpenDocument và CreateDocument

Android cung cấp nhiều Intent/action liên quan đến tài liệu. Với ví dụ này, chọn:

| Nhu cầu | Contract / action | Kết quả | Lưu ý |
| --- | --- | --- | --- |
| Người dùng chọn tệp có sẵn để nhập | `ActivityResultContracts.OpenDocument` / `ACTION_OPEN_DOCUMENT` | `Uri?` | Truy cập theo quyền được cấp cho tài liệu được chọn. |
| Người dùng tạo/chọn đích cho tệp JSON xuất | `ActivityResultContracts.CreateDocument("application/json")` / `ACTION_CREATE_DOCUMENT` | `Uri?` | Có thể đề xuất tên file, nhưng provider/người dùng quyết định tên và nơi lưu. |
| Chọn thư mục và làm việc với nhiều tệp lâu dài | `OpenDocumentTree` / `ACTION_OPEN_DOCUMENT_TREE` | Tree `Uri?` | Không cần cho thao tác import/export **một** tệp; quyền khác và phạm vi rộng hơn. |
| Chọn nội dung dùng một lần, không nhất thiết duy trì quyền | `GetContent` / `ACTION_GET_CONTENT` | `Uri?` | Phù hợp cho một số use case; bài dùng `OpenDocument` để mô tả rõ document grant. |
| Đọc/ghi ảnh/video trong thư viện media | Photo Picker, `MediaStore` | URI media | Khác với tệp JSON của ghi chú; không dùng MediaStore làm giải pháp mặc định cho backup JSON. |

**Không cần yêu cầu quyền truy cập toàn bộ bộ nhớ** như `MANAGE_EXTERNAL_STORAGE` cho thao tác chọn một JSON bằng SAF. Không phải dùng `READ_MEDIA_IMAGES`/`READ_MEDIA_VIDEO` hoặc `READ_EXTERNAL_STORAGE` chỉ để mở tài liệu người dùng chọn qua `OpenDocument`. Trên thiết bị thích hợp, nhà cung cấp tài liệu và trình chọn hệ thống tự cung cấp cơ chế cấp quyền theo URI.

Khai báo contract trong Compose:

```kotlin
val importLauncher = rememberLauncherForActivityResult(
    contract = ActivityResultContracts.OpenDocument()
) { uri: Uri? ->
    if (uri != null) {
        viewModel.importFrom(uri)
    } else {
        viewModel.onPickerCancelled()
    }
}

val exportLauncher = rememberLauncherForActivityResult(
    contract = ActivityResultContracts.CreateDocument("application/json")
) { uri: Uri? ->
    if (uri != null) {
        viewModel.exportTo(uri)
    } else {
        viewModel.onPickerCancelled()
    }
}
```

Đây là **phần thân của một `@Composable`**, giả sử đã có `viewModel` và imports `rememberLauncherForActivityResult`, `ActivityResultContracts`, `Uri`. Định nghĩa `ViewModel` và hàm composable hoàn chỉnh sẽ có ở mục 8–9.

Khi mở trình chọn:

```kotlin
importLauncher.launch(arrayOf("application/json"))
exportLauncher.launch("ghi-chu-backup.json")
```

`OpenDocument` lọc theo MIME type; một số provider có thể gắn MIME type khác cho JSON, nên tài liệu hợp lệ có thể không hiện nếu lọc quá chặt. Có thể mở rộng bộ lọc khi sản phẩm cần (ví dụ `"application/json"` và `"text/plain"`) nhưng **vẫn kiểm tra nội dung/định dạng** sau khi chọn. Extension `.json` hay MIME type do provider khai báo **không phải bằng chứng tệp đáng tin cậy**.

### Khi người dùng bấm Hủy

Callback nhận `uri = null`. Đó là thao tác bình thường: **không xóa ghi chú, không tạo trạng thái lỗi mạng, không cố mở stream**. Tùy UX có thể giữ màn hình ở trạng thái Idle hoặc hiện lời nhắc “Đã hủy chọn tệp”.

## 3. Hiểu Uri, ContentResolver và phạm vi quyền

Sau khi nhận được một `Uri` từ SAF, các API cơ bản là:

```kotlin
val resolver: ContentResolver = context.contentResolver

val input: InputStream =
    resolver.openInputStream(uri)
        ?: throw IOException("Không thể mở luồng đọc")

input.use { stream ->
    // Đọc và kiểm tra nội dung JSON.
}
```

Và xuất:

```kotlin
val output: OutputStream =
    resolver.openOutputStream(uri, "wt")
        ?: throw IOException("Không thể mở luồng ghi")

output.use { stream ->
    stream.write(jsonBytes)
    stream.flush()
}
```

`openInputStream` hoặc `openOutputStream` có thể ném `FileNotFoundException`/`IOException`/`SecurityException` tùy nguồn và quyền; một số API cũng có thể trả `null`. Dùng `use` để đóng stream kể cả khi xảy ra lỗi. **Không gọi `readBytes()` vô giới hạn** đối với tài liệu không đáng tin hoặc không có giới hạn kích thước: một tệp do người dùng chọn có thể quá lớn so với bộ nhớ app.

### Quyền tạm thời và quyền có thể duy trì

SAF có thể cấp quyền đọc/ghi URI thông qua kết quả chọn tài liệu. Với việc **đọc/ghi ngay lập tức** trong callback/UI workflow, thường **không cần lưu quyền lâu dài**. Nếu ứng dụng thực sự muốn **mở lại đúng URI này sau khi tiến trình bị hủy, khởi động máy, hoặc WorkManager chạy muộn**, phải cân nhắc quyền duy trì:

```kotlin
// Chỉ làm khi nghiệp vụ thật sự cần đọc lại tài liệu đã chọn.
try {
    context.contentResolver.takePersistableUriPermission(
        uri,
        Intent.FLAG_GRANT_READ_URI_PERMISSION
    )
} catch (e: SecurityException) {
    // Provider/URI hoặc grant hiện tại không hỗ trợ quyền
    // được yêu cầu; cần phương án UX khác.
}
```

Đoạn này dành cho URI chọn bằng `OpenDocument` có khả năng grant phù hợp, không mặc định áp dụng cho bất kỳ `content://` URI nào. Muốn giữ quyền **ghi** phải có quyền ghi và dùng `Intent.FLAG_GRANT_WRITE_URI_PERMISSION` phù hợp; không xin cả hai khi thao tác chỉ cần một. Grant có thể bị thu hồi hoặc tài liệu có thể bị xóa/di chuyển, do vậy khi truy cập lại vẫn phải xử lý lỗi.

**Lưu ý:** `takePersistableUriPermission` không phải lời hứa tài liệu tồn tại mãi mãi. Nếu người dùng thay đổi quyền truy cập cloud, xóa file hoặc gỡ ứng dụng, URI cũ có thể không còn đọc được. Khi không cần giữ quyền nữa, nên giải phóng bằng `releasePersistableUriPermission(...)` theo API/permission đã giữ.

### URI string trong DataStore không đồng nghĩa được cấp quyền

Giả sử bạn lưu `uri.toString()` vào Preferences DataStore. Sau restart, `Uri.parse(savedString)` chỉ khôi phục **định danh**, không tự cấp quyền truy cập. Nếu muốn lưu URI để đồng bộ về sau, phải thiết kế **cả quyền duy trì** và xử lý trường hợp provider không hỗ trợ/đã thu hồi. Với một lần import/export được người dùng chủ động kích hoạt, đơn giản hơn là sử dụng URI ngay khi nhận và **không lưu URI**.

## 4. Room, DataStore và tệp JSON đảm nhận ba trách nhiệm khác nhau

Trong dự án Android của module, có thể nhìn ba tầng như sau:

| Nhu cầu | Công cụ phù hợp | Tránh nhầm |
| --- | --- | --- |
| Lưu từng ghi chú để có thể thêm/sửa/xóa, tìm kiếm và quan sát qua Flow | **Room** + DAO/repository | Không dùng DataStore thay một database quan hệ lớn. |
| Lưu tùy chọn nhỏ như “chỉ hiển thị ghi chú đã ghim”, “dạng xuất mặc định” | **Preferences DataStore** hoặc Proto DataStore | Không đặt hàng nghìn ghi chú vào một key string khổng lồ. |
| Người dùng chọn một tệp để nhập/xuất hoặc chia sẻ backup | **SAF + ContentResolver + JSON/định dạng có version** | Không suy đường dẫn file từ content URI. |
| Đồng bộ ghi chú khi offline lên máy chủ | **Room outbox + WorkManager** theo thiết kế | Không biến thao tác chọn tệp một lần thành Worker nếu không cần. |
| Tạo bản sao lưu riêng tư có thể phục hồi | File được chọn qua SAF, với cơ chế bảo vệ phù hợp dữ liệu nhạy cảm | Không coi JSON plaintext là tệp mã hóa. |

Ví dụ app có tùy chọn “bộ lọc mặc định là ghi chú ghim”: DataStore thích hợp vì đó là một giá trị nhỏ. Còn **nội dung ghi chú** được quản lý ở Room, khi xuất thì repository/DAO chụp dữ liệu và tạo bản sao lưu theo schema. File JSON là **đầu ra của thao tác** chứ không trở thành nguồn sự thật hoạt động liên tục cho UI.

### Đừng cho phép backup chứa dữ liệu nhạy cảm ngoài ý muốn

Một tệp backup có thể bị người dùng chia sẻ qua email/Drive hoặc đồng bộ bên ngoài ứng dụng. Nếu ghi chú có dữ liệu riêng tư, cần thông báo rằng **bản JSON trong bài là văn bản đọc được, không mã hóa**. Với sản phẩm thực tế, cân nhắc mã hóa đầu-cuối, mật khẩu hoặc công cụ xuất được bảo vệ theo yêu cầu; không tự đặt tên tệp chứa email, token, địa chỉ hay ID người dùng.

## 5. Định nghĩa định dạng sao lưu có phiên bản

Tệp JSON ví dụ chứa một wrapper nhận diện và danh sách ghi chú:

```json
{
  "format": "android-notes-backup",
  "schemaVersion": 1,
  "exportedAtMillis": 1765800000000,
  "notes": [
    {
      "title": "Ôn Kotlin",
      "content": "Học coroutine và StateFlow",
      "isPinned": true,
      "updatedAtMillis": 1765500000000
    },
    {
      "title": "Kiểm thử Room",
      "content": "Viết test migration",
      "isPinned": false,
      "updatedAtMillis": 1765586400000
    }
  ]
}
```

Đây là **dữ liệu mẫu**. Các mốc timestamp tính bằng millisecond từ Unix epoch và không phải hạn dùng hay SLA. Không gắn chúng với lịch thực tế của người dùng.

| Trường | Kiểu | Quy định trong ví dụ |
| --- | --- | --- |
| `format` | String | Chính xác `"android-notes-backup"` để phân biệt với JSON khác. |
| `schemaVersion` | Int | Hiện chỉ hỗ trợ version **1**. Version khác phải được xử lý có chủ đích. |
| `exportedAtMillis` | Long | Thời điểm tạo file, metadata, không thay timestamp từng ghi chú. |
| `notes` | Array | Tối đa **2.000** ghi chú trong bài; không vượt giới hạn kích thước file. |
| `title` | String | Không rỗng/toàn khoảng trắng; tối đa **120 đơn vị `String.length` của Kotlin** trong ví dụ. |
| `content` | String | Có thể rỗng; tối đa **10.000 đơn vị `String.length` của Kotlin**. |
| `isPinned` | Boolean | Chỉ true/false, không nhận `"true"` dạng chuỗi. |
| `updatedAtMillis` | Long | Số không âm, giữ nguyên khi nhập. |

**Giới hạn minh họa:** tệp tối đa **2 MiB (2 × 1024 × 1024 byte UTF-8)**, tối đa 2.000 ghi chú, tiêu đề tối đa 120 và nội dung tối đa 10.000 theo `String.length`. Ở Kotlin, `String.length` đếm đơn vị UTF-16, không đồng nhất số ký tự mà người dùng nhìn thấy với emoji/tổ hợp Unicode. Nếu phải đồng bộ giới hạn với backend, hai bên cần thống nhất cách đếm.

### Vì sao không đưa ID của Room vào tệp?

`NoteEntity.id` trong ví dụ là khóa chính `Long` tự sinh trên từng thiết bị. Thiết bị A có ghi chú ID 7 và thiết bị B cũng có ID 7 cho một ghi chú khác. Giữ nguyên ID nội bộ khi import dễ xung đột hoặc vô tình ghi đè ghi chú hiện có.

Bài chọn export **dữ liệu có thể mang theo**, không export `id`. Khi nhập, Room cấp **ID mới** cho các bản sao; nếu nhập lại cùng file, các bản sao mới vẫn được thêm lần nữa. Nếu sản phẩm cần import không trùng, phải thiết kế một **portable stable ID** độc lập với khóa chính Room (ví dụ UUID được lưu cùng ghi chú), định nghĩa policy merge/upsert và kiểm thử xung đột. **Không dùng tiêu đề làm khóa duy nhất**: hai ghi chú khác nhau có thể cùng tiêu đề.

### Phân biệt schema backup với Room schema

`schemaVersion = 1` trong JSON là version của **định dạng trao đổi**, không phải `@Database(version = 1)` của Room và cũng không phải version của API server. Khi Room thêm cột hoặc đổi cấu trúc nội bộ, backup JSON **không nhất thiết phải đổi version** nếu định dạng trao đổi giữ nguyên. Ngược lại, thay ý nghĩa trường backup có thể cần tăng backup `schemaVersion` dù Room không thay đổi.

## 6. Thiết lập Room và DTO cho quá trình nhập/xuất

Trong ví dụ độc lập, Room lưu năm trường của ghi chú. DAO cung cấp **truy vấn chụp danh sách để xuất** và thao tác **chèn nhiều ghi chú** khi nhập.

### 6.1. Entity, DAO và database minh họa

```kotlin
// data/local/NoteEntity.kt
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0L,
    val title: String,
    val content: String,
    val isPinned: Boolean,
    val updatedAtMillis: Long
)
```

```kotlin
// data/local/NotesDao.kt
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface NotesDao {
    @Query("SELECT * FROM notes ORDER BY id ASC")
    suspend fun getAllForExport(): List<NoteEntity>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertAll(notes: List<NoteEntity>): List<Long>

    @Query("SELECT COUNT(*) FROM notes")
    suspend fun countNotes(): Int
}
```

Ví dụ khai báo database cho **một app demo tạo mới**, không phải yêu cầu đặt lại version của database đang có dữ liệu:

```kotlin
// data/local/NotesDatabase.kt
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

Nếu project thật đã có `NotesDatabase`/`NoteDao` với version khác, **giữ nguyên cấu trúc và đường migration hiện có**, chỉ bổ sung các phương thức DAO thích hợp. Ví dụ không yêu cầu sửa schema Room vì nhập/xuất dùng các trường đã có. Không tạo `Room.databaseBuilder` mới trong mỗi Composable hoặc mỗi lần chọn file; dùng database singleton qua dependency injection/container.

`@Insert(onConflict = OnConflictStrategy.ABORT)` cùng `db.withTransaction { ... }` ở mục 7 bảo đảm **một lô nhập được chèn nguyên khối hoặc rollback khi có lỗi SQL**. `id = 0L` được Room hiểu là ID chưa cấp cho khóa `autoGenerate=true` trong ví dụ: khi chèn, DB cấp ID mới.

### 6.2. DTO JSON tách khỏi NoteEntity

```kotlin
// data/transfer/BackupModels.kt
import kotlinx.serialization.Serializable

@Serializable
data class PortableNote(
    val title: String,
    val content: String,
    val isPinned: Boolean,
    val updatedAtMillis: Long
)

@Serializable
data class NotesBackupEnvelope(
    val format: String,
    val schemaVersion: Int,
    val exportedAtMillis: Long,
    val notes: List<PortableNote>
)

class InvalidBackupException(
    message: String
) : Exception(message)
```

Không sử dụng `@Serializable` trực tiếp trên Room entity rồi xuất nguyên đối tượng nếu bạn chưa xác định schema backup: entity có thể thêm `localId`, trạng thái pending, token hoặc metadata nội bộ trong tương lai. DTO riêng giúp file mang đi giữa thiết bị **ổn định và an toàn hơn** khi database thay đổi.

Tất cả trường trong `NotesBackupEnvelope` đều **bắt buộc**. Nếu file thiếu `schemaVersion`, client không được tự giả định đó là version 1. Nếu file mang version 2 mà app chỉ biết version 1, phải dừng nhập với thông báo phù hợp, không thử đoán cách giải mã.

## 7. Đọc/ghi JSON an toàn: codec và service dùng ContentResolver

Tách logic thành hai trách nhiệm: **`NotesBackupCodec`** kiểm tra/mã hóa/giải mã định dạng sao lưu, có thể unit test không cần Android; còn **`NotesTransferService`** làm việc với `Uri`, `ContentResolver` và Room.

Các đoạn code dùng Kotlin Serialization, AndroidX Room và Kotlin Coroutines. Dự án cần plugin/dependency tương thích; ví dụ không ghim một version Gradle/Room cụ thể.

### 7.1. Codec: kiểm tra format, version và kích thước

```kotlin
// data/transfer/NotesBackupCodec.kt
import java.nio.ByteBuffer
import java.nio.charset.CharacterCodingException
import java.nio.charset.CodingErrorAction
import java.nio.charset.StandardCharsets
import kotlinx.serialization.SerializationException
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

class NotesBackupCodec(
    private val json: Json = Json {
        ignoreUnknownKeys = false
        encodeDefaults = true
    }
) {
    companion object {
        const val FORMAT = "android-notes-backup"
        const val SCHEMA_VERSION = 1
        const val MAX_BYTES = 2 * 1024 * 1024
        const val MAX_NOTES = 2_000
        const val MAX_TITLE_LENGTH = 120
        const val MAX_CONTENT_LENGTH = 10_000
    }

    fun encode(entities: List<NoteEntity>): ByteArray {
        val notes = entities.map { entity ->
            PortableNote(
                title = entity.title,
                content = entity.content,
                isPinned = entity.isPinned,
                updatedAtMillis = entity.updatedAtMillis
            )
        }
        validateNotes(notes)

        val envelope = NotesBackupEnvelope(
            format = FORMAT,
            schemaVersion = SCHEMA_VERSION,
            exportedAtMillis = System.currentTimeMillis(),
            notes = notes
        )
        val bytes = json.encodeToString(envelope)
            .toByteArray(Charsets.UTF_8)

        if (bytes.size > MAX_BYTES) {
            throw InvalidBackupException(
                "Bản sao lưu vượt giới hạn 2 MiB"
            )
        }
        return bytes
    }

    fun decode(bytes: ByteArray): List<NoteEntity> {
        if (bytes.size > MAX_BYTES) {
            throw InvalidBackupException(
                "Tệp nhập vượt giới hạn 2 MiB"
            )
        }

        val text = try {
            StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString()
        } catch (e: CharacterCodingException) {
            throw InvalidBackupException(
                "Tệp không phải UTF-8 hợp lệ"
            )
        }

        val envelope = try {
            json.decodeFromString<NotesBackupEnvelope>(text)
        } catch (e: SerializationException) {
            throw InvalidBackupException(
                "JSON không đúng định dạng sao lưu ghi chú"
            )
        }

        if (envelope.format != FORMAT) {
            throw InvalidBackupException(
                "Tệp không phải bản sao lưu của ứng dụng"
            )
        }
        if (envelope.schemaVersion != SCHEMA_VERSION) {
            throw InvalidBackupException(
                "Phiên bản sao lưu chưa được hỗ trợ"
            )
        }
        if (envelope.exportedAtMillis < 0L) {
            throw InvalidBackupException(
                "Thời điểm tạo bản sao lưu không hợp lệ"
            )
        }
        validateNotes(envelope.notes)

        // Không nhập ID thiết bị nguồn; Room cấp ID mới.
        return envelope.notes.map { note ->
            NoteEntity(
                id = 0L,
                title = note.title,
                content = note.content,
                isPinned = note.isPinned,
                updatedAtMillis = note.updatedAtMillis
            )
        }
    }

    private fun validateNotes(notes: List<PortableNote>) {
        if (notes.size > MAX_NOTES) {
            throw InvalidBackupException(
                "Tối đa 2.000 ghi chú mỗi bản sao lưu"
            )
        }

        notes.forEachIndexed { index, note ->
            val position = index + 1
            if (note.title.isBlank() ||
                note.title.length > MAX_TITLE_LENGTH
            ) {
                throw InvalidBackupException(
                    "Tiêu đề ghi chú $position không hợp lệ"
                )
            }
            if (note.content.length > MAX_CONTENT_LENGTH) {
                throw InvalidBackupException(
                    "Nội dung ghi chú $position quá dài"
                )
            }
            if (note.updatedAtMillis < 0L) {
                throw InvalidBackupException(
                    "Thời gian ghi chú $position không hợp lệ"
                )
            }
        }
    }
}
```

**Những bảo vệ đã có:**

- Không tin phần mở rộng `.json`; kiểm tra **format/version/schema**.
- UTF-8 sai bị từ chối thay vì âm thầm thay ký tự.
- Mỗi ghi chú có đủ trường và đúng kiểu; `"isPinned": "true"` (chuỗi) không hợp lệ.
- Giới hạn **2 MiB** và **2.000 ghi chú**, kiểm tra chiều dài trường và timestamp.
- Toàn bộ dữ liệu được kiểm tra **trước khi** chèn Room.
- Không nhập ID local từ file; `id = 0L` giúp Room cấp ID mới.

Vì file tối đa 2 MiB, việc giữ byte trong RAM để parse là chấp nhận được cho demo. Nếu sản phẩm cần nhập hàng trăm MB/ảnh đính kèm, phải dùng streaming parser và chiến lược transaction/phục hồi có kiểm soát; **không dùng `readBytes()` vô giới hạn**.

### 7.2. Service: mở URI, giới hạn byte và ghi Room theo transaction

```kotlin
// data/transfer/NotesTransferService.kt
import android.content.ContentResolver
import android.net.Uri
import androidx.room.withTransaction
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.io.InputStream
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext

class NotesTransferService(
    private val resolver: ContentResolver,
    private val database: NotesDatabase,
    private val dao: NotesDao,
    private val codec: NotesBackupCodec = NotesBackupCodec()
) {
    suspend fun exportTo(uri: Uri): Int =
        withContext(Dispatchers.IO) {
            val notes = dao.getAllForExport()
            val bytes = codec.encode(notes)

            val output = resolver.openOutputStream(uri, "wt")
                ?: throw IOException("Không mở được tệp xuất")

            output.use { stream ->
                var offset = 0
                while (offset < bytes.size) {
                    currentCoroutineContext().ensureActive()
                    val length = minOf(8192, bytes.size - offset)
                    stream.write(bytes, offset, length)
                    offset += length
                }
                stream.flush()
            }
            notes.size
        }

    suspend fun importFrom(uri: Uri): Int =
        withContext(Dispatchers.IO) {
            val input = resolver.openInputStream(uri)
                ?: throw IOException("Không mở được tệp nhập")

            val bytes = input.use { readLimited(it) }
            val notes = codec.decode(bytes)

            database.withTransaction {
                dao.insertAll(notes)
            }
            notes.size
        }

    private suspend fun readLimited(input: InputStream): ByteArray {
        val output = ByteArrayOutputStream()
        val buffer = ByteArray(8192)

        while (true) {
            currentCoroutineContext().ensureActive()
            val count = input.read(buffer)
            if (count == -1) break
            if (count == 0) continue

            if (output.size() + count > NotesBackupCodec.MAX_BYTES) {
                throw InvalidBackupException(
                    "Tệp nhập vượt giới hạn 2 MiB"
                )
            }
            output.write(buffer, 0, count)
        }
        return output.toByteArray()
    }
}
```

**Import theo đúng thứ tự:** mở stream từ URI; đọc theo block có kiểm tra kích thước; kiểm tra toàn bộ JSON và version bằng codec; sau đó mới chèn qua `database.withTransaction`. Nếu nội dung không hợp lệ thì không có hàng nào được chèn. Nếu thao tác SQL thất bại, transaction rollback. Ghi chú cũ không bị xóa theo chính sách append.

**Export theo đúng thứ tự:** lấy ghi chú từ DAO; tạo byte JSON và kiểm tra kích thước; sau khi người dùng chọn đích, mở stream và ghi theo block; đóng luồng bằng `use`. Mọi thao tác trên tệp đều qua `ContentResolver`, không qua `File(uri.path)`.

**Giới hạn của nhà cung cấp tài liệu:** ghi ra SAF không có cùng transaction với Room. Nếu provider mất kết nối hoặc đầy bộ nhớ khi đang ghi, tài liệu đã chọn có thể rỗng hay chỉ chứa một phần nội dung. Mode `"wt"` yêu cầu ghi/truncate nhưng khả năng hỗ trợ cụ thể tùy provider. Không được báo xuất thành công khi có lỗi ghi/đóng luồng; cũng không tự xóa một URI khi chưa biết quyền và tác động của việc xóa.

### 7.3. Luồng I/O, cancellation và tiến trình bị hủy

`withContext(Dispatchers.IO)` đưa đọc/ghi ra khỏi main thread. `ensureActive()` kiểm tra cancellation giữa các block, nhưng một lời gọi `InputStream.read()` hay `OutputStream.write()` đang block có thể không ngừng ngay lập tức. Với tác vụ lớn/chạy nền cần thêm thiết kế progress, timeout, retry và cách khôi phục theo provider.

Bài giới hạn 2 MiB và thao tác ngắn trong ViewModel; không cần WorkManager cho mỗi lần người dùng chủ động chọn tệp. Nếu chọn URI để dùng **sau khi app restart**, cần xử lý quyền duy trì như mục 3 và phòng trường hợp người dùng xóa file hoặc thu hồi grant.

### 7.4. Import lặp và khóa chính

Bản sao lưu không chứa ID Room, nên import luôn tạo **bản ghi mới với ID mới**. Nhập cùng file hai lần có thể tạo hai bộ ghi chú; không thể dựa vào tiêu đề để xác định bản ghi trùng. Muốn thêm chế độ merge/replace phải định nghĩa portable ID, quy tắc conflict, màn xác nhận và sao lưu trước thay đổi, không âm thầm gọi `deleteAll()`.

## 8. ViewModel: trạng thái tiến trình và lỗi có thể hiểu được

ViewModel nhận `NotesTransferService` qua một factory hoặc dependency injection; không giữ tham chiếu tới Activity hay gọi `ContentResolver` trực tiếp từ composable. `Uri` được truyền qua lời gọi khi người dùng đã chọn tài liệu.

### 8.1. Mô hình trạng thái

```kotlin
// ui/TransferUiState.kt
enum class TransferKind {
    IMPORT,
    EXPORT
}

sealed interface TransferUiState {
    data object Idle : TransferUiState

    data class Working(
        val kind: TransferKind
    ) : TransferUiState

    data class Completed(
        val kind: TransferKind,
        val count: Int
    ) : TransferUiState

    data class Failed(
        val kind: TransferKind,
        val message: String
    ) : TransferUiState
}
```

`Completed(EXPORT, 2)` chỉ được phát sau khi `exportTo` không ném lỗi; `Completed(IMPORT, 2)` chỉ được phát sau khi transaction Room hoàn tất. `Idle` cũng phù hợp khi người dùng hủy trình chọn. Trong sản phẩm đa ngôn ngữ, thông báo tốt hơn nên được biểu diễn bằng mã lỗi/resource thay vì chuỗi cứng; bài dùng message để minh họa.

### 8.2. ViewModel xử lý hai thao tác

```kotlin
// ui/NotesTransferViewModel.kt
import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NotesTransferViewModel(
    private val service: NotesTransferService
) : ViewModel() {
    private val _uiState = MutableStateFlow<TransferUiState>(
        TransferUiState.Idle
    )
    val uiState: StateFlow<TransferUiState> = _uiState.asStateFlow()

    fun importFrom(uri: Uri) {
        start(TransferKind.IMPORT) {
            service.importFrom(uri)
        }
    }

    fun exportTo(uri: Uri) {
        start(TransferKind.EXPORT) {
            service.exportTo(uri)
        }
    }

    fun onPickerCancelled() {
        if (_uiState.value !is TransferUiState.Working) {
            _uiState.value = TransferUiState.Idle
        }
    }

    private fun start(
        kind: TransferKind,
        operation: suspend () -> Int
    ) {
        // Gọi từ main thread qua callback UI;
        // đặt Working đồng bộ để chống nhấn lặp.
        if (_uiState.value is TransferUiState.Working) return
        _uiState.value = TransferUiState.Working(kind)

        viewModelScope.launch {
            try {
                val count = operation()
                _uiState.value = TransferUiState.Completed(
                    kind = kind,
                    count = count
                )
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (invalid: InvalidBackupException) {
                _uiState.value = TransferUiState.Failed(
                    kind,
                    invalid.message ?: "Định dạng sao lưu không hợp lệ"
                )
            } catch (permission: SecurityException) {
                _uiState.value = TransferUiState.Failed(
                    kind,
                    "Không còn quyền truy cập tài liệu đã chọn"
                )
            } catch (io: IOException) {
                _uiState.value = TransferUiState.Failed(
                    kind,
                    "Không thể đọc/ghi tài liệu từ nhà cung cấp"
                )
            } catch (unexpected: Exception) {
                // App thực cần log lỗi có redaction, không lộ dữ liệu.
                _uiState.value = TransferUiState.Failed(
                    kind,
                    "Thao tác chưa hoàn tất, vui lòng thử lại"
                )
            }
        }
    }
}
```

**Quy tắc ở đây:**

- `start` đổi sang Working **ngay trong callback UI**, nên hai lần nhấn liên tiếp không kích hoạt hai job song song khi cùng ViewModel còn sống.
- `viewModelScope` quản lý vòng đời thao tác. Nếu ViewModel bị clear, coroutine bị hủy và `CancellationException` phải được **ném tiếp**, không biến thành “tệp lỗi”.
- `InvalidBackupException` cho người dùng biết file không hợp lệ/không được hỗ trợ; `SecurityException` cho biết thiếu grant; `IOException` là nhóm lỗi stream/provider.
- Lỗi unexpected được map thành thông điệp an toàn. Trong dự án thực, cần ghi log dạng đã loại dữ liệu nhạy cảm để đội phát triển điều tra, không nuốt lỗi lập trình trong tất cả đường code không có quan sát.
- `Uri` chỉ được sử dụng trong thao tác hiện tại. Nếu WorkManager tiếp tục sau khi tiến trình chết, cách tổ chức này **chưa đủ** vì cần duy trì grant, metadata công việc và trạng thái bền vững.
- Phép lưu Room diễn ra sau validation và trong transaction; màn hình báo “Import lỗi” không có nghĩa dữ liệu cũ bị xóa. Ngược lại, xuất lỗi có thể để lại **tệp dở** tại đích mà người dùng chọn; không hứa tệp đó đã an toàn.

## 9. Jetpack Compose: chọn file bằng ActivityResultContracts

Đây là màn hình tích hợp route đơn giản. Nó có **hai launcher** tách biệt, vì import cần quyền đọc của tài liệu có sẵn còn export cần quyền ghi tài liệu mà người dùng tạo/chọn qua hệ thống.

```kotlin
// ui/NotesTransferRoute.kt
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesTransferRoute(
    viewModel: NotesTransferViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val busy = state is TransferUiState.Working

    val importLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri == null) {
            viewModel.onPickerCancelled()
        } else {
            viewModel.importFrom(uri)
        }
    }

    val exportLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.CreateDocument(
            "application/json"
        )
    ) { uri: Uri? ->
        if (uri == null) {
            viewModel.onPickerCancelled()
        } else {
            viewModel.exportTo(uri)
        }
    }

    Column(modifier = Modifier.padding(16.dp)) {
        Text("Nhập và xuất ghi chú")

        Button(
            enabled = !busy,
            onClick = {
                importLauncher.launch(
                    arrayOf("application/json")
                )
            }
        ) {
            Text("Nhập từ tệp JSON")
        }

        Button(
            enabled = !busy,
            onClick = {
                exportLauncher.launch("ghi-chu-backup.json")
            }
        ) {
            Text("Xuất sang tệp JSON")
        }

        when (val current = state) {
            TransferUiState.Idle ->
                Text("Chọn thao tác để bắt đầu.")

            is TransferUiState.Working -> {
                CircularProgressIndicator()
                Text(
                    if (current.kind == TransferKind.IMPORT) {
                        "Đang đọc và kiểm tra bản sao lưu..."
                    } else {
                        "Đang ghi bản sao lưu..."
                    }
                )
            }

            is TransferUiState.Completed -> {
                val action = if (
                    current.kind == TransferKind.IMPORT
                ) "Đã nhập" else "Đã xuất"
                Text("$action ${current.count} ghi chú.")
            }

            is TransferUiState.Failed ->
                Text("Không hoàn tất: ${current.message}")
        }
    }
}
```

Mã thuộc một app Compose đã cấu hình Material 3, `lifecycle-runtime-compose`, AndroidX Activity Result và ViewModel injection. Tạo `NotesTransferViewModel` bằng Hilt hoặc `viewModel(factory = ...)` với `NotesTransferService` nhận `ContentResolver` từ application context và **database singleton**; không khởi tạo trực tiếp database mới trong thân composable.

### Điều gì xảy ra khi người dùng thao tác?

| Hành động | API được dùng | Kết quả UI/DB |
| --- | --- | --- |
| Bấm Nhập | `OpenDocument.launch(arrayOf("application/json"))` | Hệ thống mở picker, chưa có thay đổi Room. |
| Chọn một JSON hợp lệ chứa 2 ghi chú | Callback có `Uri`, gọi `viewModel.importFrom(uri)` | Codec kiểm tra, Room transaction append 2 bản ghi; UI Completed(IMPORT, 2). |
| Bấm Hủy ở picker | Callback nhận `null` | Chuyển Idle, không đọc stream, không ghi DB. |
| Chọn file sai schema | Codec ném `InvalidBackupException` | Failed; **không chèn một phần**. |
| Bấm Xuất | `CreateDocument.launch("ghi-chu-backup.json")` | Hệ thống chọn nơi lưu, URI mới chỉ được biết sau thao tác. |
| Provider cho ghi thành công | `openOutputStream` + ghi JSON | Completed(EXPORT, số ghi chú được export). |
| Provider thu hồi quyền hoặc lỗi I/O | `SecurityException`/`IOException` | Failed; dữ liệu Room vẫn giữ nguyên. |

**Không dựa vào vị trí chọn file:** người dùng có thể chọn Documents, Downloads, USB, Drive hay provider khác. UI không cần hỏi “Đường dẫn của file là gì?”, không cần quyền đọc tất cả ảnh/tài liệu, và không tự đọc `uri.path`.

**Một giới hạn UX cần rõ ràng:** với `CreateDocument`, provider có thể đã tạo tài liệu từ lúc người dùng xác nhận chọn đích, trước khi app ghi payload. Nếu service thấy backup quá lớn và từ chối xuất, một tài liệu rỗng có thể vẫn tồn tại. Với sản phẩm yêu cầu trải nghiệm chặt chẽ hơn, có thể **kiểm tra quy mô/snapshot trước khi mở picker** và xác minh kết quả ghi, nhưng vẫn cần xử lý trường hợp provider lỗi và thay đổi dữ liệu giữa lúc chuẩn bị/ghi.

## 10. DataStore dùng ở đâu trong luồng nhập/xuất?

Tên chương là **DataStore và tệp**, nhưng hai khái niệm không thay thế nhau. Với thao tác import/export, bạn không bắt buộc dùng DataStore. Nó chỉ có ích nếu app cần nhớ **tùy chọn nhỏ** như định dạng xuất ưa thích hoặc **thời điểm xuất thành công gần nhất**.

Ví dụ Preferences DataStore ghi metadata sau khi đã export thành công:

```kotlin
// data/settings/NotesPreferences.kt
import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.notesPreferences by preferencesDataStore(
    name = "notes_preferences"
)

private val LAST_EXPORT_AT = longPreferencesKey("last_export_at")

class NotesPreferences(context: Context) {
    private val appContext = context.applicationContext

    val lastExportAtMillis: Flow<Long?> =
        appContext.notesPreferences.data.map { preferences ->
            preferences[LAST_EXPORT_AT]
        }

    suspend fun markExportCompleted() {
        appContext.notesPreferences.edit { preferences ->
            preferences[LAST_EXPORT_AT] =
                System.currentTimeMillis()
        }
    }
}
```

**Khi nào cập nhật?** Chỉ sau `service.exportTo(uri)` trả về không có lỗi. Metadata này nói **ứng dụng đã hoàn tất một lần gọi ghi**, không chứng minh nhà cung cấp cloud đã đồng bộ tài liệu sang máy khác. Nếu ghi metadata DataStore bị lỗi sau khi file đã xuất xong, **không nên đổi trạng thái export thành thất bại** chỉ vì metadata phụ chưa lưu được; cần xử lý riêng theo mức độ quan trọng của dữ liệu.

**Không dùng DataStore để:**

- Lưu nguyên `List<NoteEntity>` như JSON lớn thay cho Room;
- Lưu toàn bộ byte file backup làm một key chuỗi;
- Thay quyền truy cập vào `content://` bằng một `Uri.toString()`;
- Duy trì công việc đồng bộ đang chờ ngoài vòng đời màn hình nếu ứng dụng đã có Room outbox/WorkManager.

Cũng không nên tạo nhiều instance DataStore độc lập dùng cùng tên file trong một process. Delegate `preferencesDataStore` nên được khai báo một lần ở cấp module/package phù hợp để các thành phần dùng chung.

### Nếu cần ghi lại URI để tái xuất trong tương lai

Đây là một **tính năng khác** với xuất file một lần. Lúc đó cần đồng thời bảo đảm: URI được người dùng chọn thông qua contract phù hợp, có persistable write grant được cấp và lưu hợp lệ, đã gọi `takePersistableUriPermission` với quyền tương ứng, thông tin URI được ghi ở nơi phù hợp, tài liệu vẫn còn và provider vẫn chấp nhận ghi. Khi thiếu một điều kiện, phải mở lại picker hoặc yêu cầu người dùng chọn đích khác. **Đừng suy rằng URI string trong DataStore tự cho quyền mở file.**

## 11. Xử lý quyền, lỗi và dữ liệu không đáng tin cậy

### 11.1. Phân biệt những trường hợp thất bại

| Tình huống | Dấu hiệu | Hành vi phù hợp |
| --- | --- | --- |
| Người dùng nhấn Hủy ở picker | `Uri? = null` | Giữ Room nguyên vẹn; trở về Idle, không báo “file hỏng”. |
| Không được cấp quyền hoặc quyền bị thu hồi | `SecurityException` khi mở URI | Báo không truy cập được; đề nghị chọn lại file hoặc cấp quyền. |
| File đã bị xóa, provider offline/hết quota | `FileNotFoundException`, `IOException` hoặc provider error | Báo lỗi đọc/ghi; không suy đường dẫn thay thế. |
| File JSON sai định dạng | `InvalidBackupException` sau decode | Không ghi vào Room; thông báo file không hợp lệ. |
| Schema backup version 2, app chỉ hỗ trợ version 1 | `schemaVersion != 1` | Từ chối có chủ đích, hướng dẫn dùng bản app hỗ trợ. |
| File trên 2 MiB | `readLimited`/`encode` vượt giới hạn | Dừng thao tác và báo giới hạn; không đọc vào RAM vô hạn. |
| Một ghi chú có tiêu đề rỗng | `validateNotes` phát hiện | Hủy **toàn bộ** import trước transaction. |
| Room không thể ghi do database lỗi | Exception trong `withTransaction` | Transaction rollback; không báo “đã nhập một phần”. |
| Thao tác bị hủy do màn bị đóng | `CancellationException` | Truyền tiếp cancellation; không phát thành công giả. |
| Xuất ghi file thất bại sau khi tạo tài liệu | Error giữa `write`/`close` | Có thể có file dở; khuyến nghị tạo/xuất lại, không báo thành công. |

Không log **nguyên JSON backup**, nội dung ghi chú, token hoặc tên đường dẫn provider vào bản release. Có thể log nhóm lỗi, kích thước tối đa, loại thao tác và request/trace ID nội bộ (nếu có), đã loại bỏ dữ liệu riêng tư.

### 11.2. Bảo vệ ứng dụng trước nội dung độc hại

Tệp được người dùng chọn không có nghĩa nó đáng tin. Kiểm soát các điểm sau:

1. **Giới hạn tài nguyên:** số byte, số phần tử, độ dài chuỗi và thời gian xử lý; không đọc toàn bộ file khổng lồ rồi mới kiểm tra.
2. **Kiểm tra cấu trúc:** bắt buộc `format`/`schemaVersion`, kiểu Boolean, số timestamp; không đoán trường thiếu là hợp lệ.
3. **Không nhập dữ liệu thực thi:** không đọc nội dung JSON rồi biến thành HTML có script, câu SQL ghép chuỗi hoặc lệnh shell.
4. **Không dùng tên file trong JSON để tạo path**: phiên bản bài không chứa đường dẫn, không khai thác được biến thể path traversal trong import. Nếu mở rộng sang ZIP/tệp đính kèm, cần kiểm tra riêng `../` và tên entry.
5. **Phân quyền và tài khoản:** tệp JSON không phải bằng chứng người dùng có quyền truy cập dữ liệu server của ghi chú. Những ID server hoặc thông tin từ file bên ngoài không được tin để vượt qua xác thực ở repository/API.
6. **Bảo vệ khi chia sẻ:** backup JSON plaintext chứa thông tin mà người dùng đã nhập. Nếu có ghi chú nhạy cảm, cân nhắc mã hóa hoặc cảnh báo rõ trước khi chia sẻ ra ngoài sandbox ứng dụng.

### 11.3. Nhập có ảnh hưởng WorkManager không?

Nếu app có cơ chế đồng bộ offline, ghi chú import theo chính sách **tạo bản ghi local mới** có thể cần **đánh dấu pending upload**, tương tự người dùng tạo ghi chú từ UI. Mẫu `NotesDao.insertAll` trong bài chỉ chèn bản ghi; nó **chưa** thêm outbox đồng bộ.

Trong sản phẩm offline-first, nên mở rộng `NotesTransferService.importFrom` để trong **cùng Room transaction**:

- Chèn ghi chú và nhận ID local mới;
- Tạo pending operation cho từng ghi chú, dùng operation ID riêng để đồng bộ;
- Không đưa ID local của thiết bị nguồn vào payload server;
- Đặt `isPinned` theo file và dựa vào hợp đồng API để gửi trường tương ứng;
- Chỉ báo `Synced` sau khi server thật sự xác nhận, khác `ImportedLocally`.

Nếu nguồn dữ liệu từ tệp có thể đã được đồng bộ ở tài khoản này, phải xác định chính sách merge/idempotency, nếu không có thể tạo note server trùng. **SAF chỉ giải quyết cách đọc file; không tự giải quyết đồng bộ hay xung đột.**

### 11.4. Khi nào dùng WorkManager cho import/export?

Nếu người dùng chỉ chọn một file JSON nhỏ và cần kết quả ngay, ViewModel/coroutine là đủ. Nếu phải xử lý nhiều GB hoặc tiếp tục sau khi app rời màn, cân nhắc WorkManager, nhưng khi đó phải giải quyết:

- **Quyền URI bền vững:** không chỉ lưu string path; cần persistable grant nếu dùng lại URI về sau.
- **Trạng thái công việc:** lưu loại thao tác, tài liệu, schema, thời điểm và policy retry ở nguồn bền vững phù hợp.
- **Idempotency:** Worker có thể bị chạy lại; import theo append sẽ tạo trùng nếu retry sau một lần đã commit. Thiết kế operation ID/stable ID/transaction marker trước khi dùng WorkManager.
- **Provider cloud:** URI vẫn có thể bị thu hồi/không sẵn sàng, retry phải có giới hạn và giải thích được.
- **Khả năng hủy và tiến độ:** kết quả chưa hoàn tất không được báo thành công, file export dở cần UX phù hợp.

Không dùng WorkManager để “chữa” thiếu transaction Room hoặc thiếu quyền URI. Đồng bộ backend qua WorkManager của ứng dụng là **luồng nghiệp vụ khác** với việc người dùng chọn một file để xuất.

## 12. Kiểm thử nhập/xuất không dựa vào đường dẫn cố định

Để kiểm tra đúng bài học, cần thử **hai tầng**: codec/Room để chứng minh giữ và chuyển dữ liệu đúng; SAF/provider/Compose để chứng minh URI và quyền được sử dụng đúng. Một unit test codec chạy trên JVM không chứng minh người dùng có thể chọn tệp trong Google Drive; ngược lại, chỉ chọn tệp thành công trên emulator không chứng minh import sẽ rollback khi một ghi chú sai.

### 12.1. Unit test định dạng JSON độc lập Android

Do `NotesBackupCodec` không phụ thuộc `ContentResolver`, có thể kiểm thử bằng JUnit4:

```kotlin
// test/NotesBackupCodecTest.kt
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class NotesBackupCodecTest {
    private val codec = NotesBackupCodec()

    @Test
    fun roundTrip_preservesValuesButNotLocalId() {
        val original = NoteEntity(
            id = 42L,
            title = "Ôn Kotlin",
            content = "StateFlow và Room",
            isPinned = true,
            updatedAtMillis = 1765500000000L
        )

        val encoded = codec.encode(listOf(original))
        val restored = codec.decode(encoded).single()

        assertEquals(0L, restored.id)
        assertEquals(original.title, restored.title)
        assertEquals(original.content, restored.content)
        assertEquals(original.isPinned, restored.isPinned)
        assertEquals(
            original.updatedAtMillis,
            restored.updatedAtMillis
        )
    }

    @Test
    fun unsupportedVersion_isRejected() {
        val bytes = """
            {
              "format": "android-notes-backup",
              "schemaVersion": 2,
              "exportedAtMillis": 1765800000000,
              "notes": []
            }
        """.trimIndent().toByteArray(Charsets.UTF_8)

        assertThrows(InvalidBackupException::class.java) {
            codec.decode(bytes)
        }
    }

    @Test
    fun overSizeLimit_isRejectedBeforeParsing() {
        val tooBig = ByteArray(
            NotesBackupCodec.MAX_BYTES + 1
        )

        assertThrows(InvalidBackupException::class.java) {
            codec.decode(tooBig)
        }
    }

    @Test
    fun invalidNoteBlocksEntireBackup() {
        val bytes = """
            {
              "format": "android-notes-backup",
              "schemaVersion": 1,
              "exportedAtMillis": 1765800000000,
              "notes": [
                {
                  "title": "Ghi chú hợp lệ",
                  "content": "A",
                  "isPinned": false,
                  "updatedAtMillis": 100
                },
                {
                  "title": "   ",
                  "content": "B",
                  "isPinned": false,
                  "updatedAtMillis": 200
                }
              ]
            }
        """.trimIndent().toByteArray(Charsets.UTF_8)

        assertThrows(InvalidBackupException::class.java) {
            codec.decode(bytes)
        }
    }
}
```

Test dùng JUnit4 có `assertThrows` (thường là JUnit 4.13+). Nếu dự án đã dùng `kotlin.test.assertFailsWith`, có thể dùng theo cấu hình test tương ứng. Các ca kiểm tra này không cần thiết bị hoặc HTTP.

**Kết quả cần rút ra:** round-trip giữ `title`, `content`, `isPinned` và `updatedAtMillis`; **không giữ `id` local**. Khi file có version không hỗ trợ, vượt dung lượng hoặc chỉ một hàng sai, toàn bộ decode bị từ chối trước khi có tác động database.

### 12.2. Test transaction Room

Trong một instrumentation test với `Room.inMemoryDatabaseBuilder` hoặc một database test cách ly, thiết lập ban đầu:

```text
Room trước import:
  ID 7  | Ghi chú đang có | pinned=false

Backup JSON version 1:
  Ôn Kotlin      | pinned=true
  Kiểm thử Room  | pinned=false

Room sau import hợp lệ:
  ID 7   | Ghi chú đang có | pinned=false
  ID mới | Ôn Kotlin      | pinned=true
  ID mới | Kiểm thử Room  | pinned=false
```

Đặt một test tương ứng trong `runTest`/thiết bị có Room test environment:

```kotlin
// Phần thân test, giả sử đã tạo db/dao và codec.
val oldCount = dao.countNotes()
val imported = codec.decode(validBackupBytes)

db.withTransaction {
    dao.insertAll(imported)
}

assertEquals(oldCount + 2, dao.countNotes())
```

Đây là **phần thân test**, không phải test class chạy độc lập: cần khởi tạo `db: NotesDatabase`, `dao: NotesDao`, `validBackupBytes`, import `androidx.room.withTransaction` và `assertEquals`. Ngoài việc đếm, nên query các bản ghi và assert tiêu đề, nội dung, cờ ghim/timestamp theo mẫu.

Để chứng minh rollback thực tế, thiết kế một ca có ràng buộc SQL khiến một insertion trong batch thất bại và xác minh **số hàng/giá trị trước và sau như nhau**. Tránh chỉ dùng JSON sai để chứng minh rollback SQL: JSON sai đã bị codec từ chối **trước transaction**, nó kiểm tra validation chứ chưa kiểm tra transaction.

### 12.3. Kiểm thử SAF/Compose trên thiết bị

Các tình huống sau cần kiểm tra trên emulator hoặc thiết bị có DocumentsProvider phù hợp:

| Ca | Thao tác | Điều phải xác minh |
| --- | --- | --- |
| Xuất tệp vào Downloads | Chọn Xuất → nơi lưu → tên JSON | Provider tạo tài liệu; mở lại được bằng `OpenDocument`. |
| Nhập tệp vừa xuất | Chọn Nhập → chọn JSON đã xuất | Các note mới được tạo với giá trị đúng; note cũ vẫn còn. |
| Chọn tệp ở nhà cung cấp cloud | Chọn một provider đã đăng nhập | Không yêu cầu đường dẫn vật lý; xử lý provider/network lỗi. |
| Người dùng hủy picker | Mở rồi nhấn Hủy | Callback URI null; số note Room không đổi. |
| Chọn file không đúng MIME lọc | Một file JSON gắn MIME lạ | Picker có thể không hiển thị file; xử lý chính sách lọc hoặc hướng dẫn user. |
| Chọn file mang JSON khác | Dùng một JSON không có đúng `format` | Từ chối nhập, không ghi Room. |
| Chọn file không phải UTF-8 | Dữ liệu có byte không hợp lệ | Từ chối có giải thích. |
| File vượt 2 MiB | Dùng tệp lớn hơn giới hạn của bài | Dừng đọc; không đọc tất cả vào RAM. |
| Nhập hai lần | Chọn lại file hợp lệ hai lượt | Bản sao được thêm lần hai theo append policy; UI không tuyên bố dedup. |
| Thu hồi quyền | Chọn URI rồi làm grant không còn hợp lệ | `SecurityException`/lỗi truy cập được hiển thị, không crash. |
| Xuất bị gián đoạn | Provider hết dung lượng hoặc mất kết nối | Không báo Completed; cảnh báo khả năng file dở. |
| Xoay màn hình giữa thao tác | Đổi cấu hình lúc service đang chạy | Không tạo import trùng vì launcher/recomposition; giữ trạng thái có chủ đích. |
| Background rồi quay lại | Rời màn khi job còn chạy | Trạng thái/cancellation theo ViewModel scope; không suy rằng mọi job đã chạy xong. |

**Đặc biệt:** thử một provider **không phải local filesystem**. Nếu code lén dùng `File(uri.path!!)`, lỗi có thể chỉ bộc lộ trên một số provider. Bài kiểm thử phải chứng minh code vẫn đọc/ghi được bằng ContentResolver mà không cần biết tên thư mục/đường dẫn thật.

### 12.4. Tự kiểm tra round-trip

Mẫu kiểm tra xuyên suốt:

1. Tạo hai ghi chú trong Room, một ghim và một không ghim.
2. Xuất JSON qua `CreateDocument`.
3. Mở file bằng `OpenDocument`, parse lại bằng codec, kiểm tra `schemaVersion = 1`, tiêu đề và trạng thái ghim.
4. Nhập vào một database test khác để tránh trùng lặp.
5. Kiểm tra số lượng, trường nội dung, timestamp và các ID local **mới**.
6. Chọn file giả lỗi version; khẳng định database không đổi.
7. Hủy picker và xác nhận không có thay đổi database.

Kiểm thử round-trip không cần lấy `Uri.path` hoặc `File.absolutePath`. Mọi thao tác với tài liệu SAF đều thông qua URI và ContentResolver.

## 13. Lỗi thường gặp khi dùng DataStore, Room và SAF

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `FileNotFoundException` dù file hiện trong picker | Dùng `File(uri.path)` hoặc quyền URI đã mất. | Dùng ContentResolver và kiểm tra grant/provider. |
| File ở Drive không mở được bằng file path | URI không trỏ tới filesystem app truy cập trực tiếp. | Đọc `openInputStream(uri)`; không suy path. |
| Picker không hiện JSON | Provider gắn MIME khác `application/json`. | Cân nhắc bộ lọc MIME rộng hơn, nhưng luôn xác thực nội dung. |
| Import crash khi tệp sai JSON | Parse trực tiếp không catch validation/converter error. | Codec có format/version/schema validation và lỗi hiển thị rõ. |
| Import được một nửa rồi lỗi | Chèn nhiều batch không dùng transaction chung. | Validate trước; dùng `Room.withTransaction` cho lô nhỏ theo chính sách. |
| Import xóa hết ghi chú cũ | Gọi `deleteAll()`/replace không được yêu cầu. | Chọn append hoặc thiết kế mode replace có xác nhận/backup. |
| Nhập hai lần thành dữ liệu trùng | Tệp không có stable ID và import dùng append. | Giải thích chính sách; muốn dedup phải thiết kế stable ID/merge. |
| Xuất được 0 byte nhưng UI báo thành công | Bỏ qua lỗi stream hoặc trả success trước `close`. | Dùng `use`, đợi ghi/đóng xong, xử lý provider error. |
| Xuất có file dở sau khi mất mạng | Nhà cung cấp tài liệu không có transaction Room. | Cảnh báo thao tác lỗi, đề nghị chọn xuất lại và xác minh file. |
| App báo mất quyền sau restart | Chỉ lưu chuỗi URI, không có persistable grant. | Nếu cần mở lại, giữ grant đúng quyền hoặc yêu cầu user chọn lại. |
| App đòi `MANAGE_EXTERNAL_STORAGE` | Đang giải quyết bài toán SAF bằng quyền toàn bộ filesystem. | Bỏ quyền rộng, dùng OpenDocument/CreateDocument. |
| UI đứng hình khi nhập | Đọc JSON và ghi file trên main thread. | Dùng coroutine `Dispatchers.IO`, giới hạn byte. |
| Input hàng trăm MB gây OOM | Dùng `readBytes()` không giới hạn. | Giới hạn file/streaming parse và số ghi chú. |
| File lạ có `schemaVersion=2` được nhập sai | Bỏ qua version hoặc ép dữ liệu sang version 1. | Từ chối rõ hoặc thêm migration định dạng backup. |
| WorkManager nhập lại cùng file tạo note trùng | Worker có thể chạy lại, policy append không idempotent. | Lưu operation ID/stable IDs và transaction marker, quyền URI lâu dài. |
| DataStore chứa JSON lớn khiến app chậm | Dùng DataStore thay Room hoặc file backup. | Để note ở Room, JSON ở file SAF, DataStore giữ prefs nhỏ. |
| Ghi chú import không lên server | Chỉ insert Room, chưa tạo outbox đồng bộ. | Trong app offline-first, thêm pending operations cùng transaction. |
| Compose hiển thị số note cũ sau import | UI giữ một list riêng không quan sát Room. | DAO Flow → repository → ViewModel StateFlow → `collectAsStateWithLifecycle`. |

## 14. Thực hành: chuyển ghi chú sang thiết bị khác bằng URI

**Bối cảnh:** Ứng dụng ghi chú Android có Room, Jetpack Compose và ViewModel. Người dùng muốn sao lưu rồi nhập ghi chú qua một tệp JSON. Tài liệu được chọn bằng Storage Access Framework, có thể ở Downloads hoặc provider cloud. Không biết trước đường dẫn vật lý và **không được dựa vào `uri.path`**.

Trên thiết bị đích, Room ban đầu có hai ghi chú:

| ID local | Tiêu đề | Đã ghim |
| ---: | --- | --- |
| 7 | Danh sách mua sắm | Không |
| 12 | Kế hoạch tuần | Có |

Người dùng chọn tệp `ghi-chu-backup.json` chứa nội dung đúng định dạng:

```json
{
  "format": "android-notes-backup",
  "schemaVersion": 1,
  "exportedAtMillis": 1765800000000,
  "notes": [
    {
      "title": "Ôn Kotlin",
      "content": "Học StateFlow và coroutine",
      "isPinned": true,
      "updatedAtMillis": 1765500000000
    },
    {
      "title": "Kiểm thử Room",
      "content": "Viết test migration",
      "isPinned": false,
      "updatedAtMillis": 1765586400000
    }
  ]
}
```

Quy tắc thực hành: file UTF-8, tối đa **2 MiB**, tối đa **2.000 ghi chú**; tiêu đề không rỗng và không quá 120 đơn vị Kotlin `String.length`, content tối đa 10.000 đơn vị, timestamp không âm. File chỉ có **backup schemaVersion = 1**; chính sách nhập là **append**, không ghi đè/xóa ghi chú cũ. Room cấp ID mới cho mọi ghi chú nhập. Những tình huống ghi là **độc lập** nếu đề không nói tiếp từ tình huống trước.

### Yêu cầu

1. Chọn hai contract Activity Result phù hợp với **Nhập** và **Xuất** tệp JSON, kèm loại dữ liệu nhận được từ callback và hành vi khi callback là null.
2. Người dùng chọn file từ một nhà cung cấp cloud. Viết hai câu Kotlin mở stream đọc và stream ghi qua URI. Giải thích tại sao `File(uri.path!!)` không đúng.
3. Từ JSON trên, phân biệt `format`, `schemaVersion` và `id` Room. Khi nhập, có nên giữ ID 7/12 trong tệp hoặc tự cấp ID giống thiết bị nguồn không?
4. Sau **một lần nhập thành công**, Room có bao nhiêu ghi chú? Những giá trị nào của hai ghi chú cũ phải giữ nguyên? Hai ghi chú mới có trạng thái ghim gì?
5. Nếu người dùng nhập **cùng một file hai lần liên tiếp**, Room sẽ có bao nhiêu ghi chú theo append policy? Để tránh trùng theo nghiệp vụ cần bổ sung thông tin/quy tắc gì?
6. Một tệp có hai ghi chú, ghi chú đầu hợp lệ, ghi chú thứ hai có `title = "   "`. Sau một lần nhập từ trạng thái Room ban đầu, số ghi chú còn bao nhiêu? Nêu thứ tự **validation → transaction**.
7. Nhà cung cấp trả file 3 MiB. Vì sao không nên dùng `readBytes()` trước rồi mới kiểm tra kích thước? Viết điều kiện từ chối trong loop đọc theo block.
8. Người dùng bấm **Hủy** trong trình chọn xuất. Có cần chạy `openOutputStream` hoặc đánh dấu Completed không? Vì sao?
9. Người dùng muốn app tự xuất lại vào cùng file sau khi khởi động máy. Nếu đã lưu `uri.toString()` trong DataStore, có đủ không? Cần những điều kiện gì?
10. Khi xuất ghi file bị mất kết nối ở giữa, có thể có tài liệu không hoàn chỉnh không? Ứng dụng cần hiển thị và xử lý ra sao?
11. Nếu Room là nguồn sự thật và WorkManager phụ trách đồng bộ lên server, import hai ghi chú mới phải làm gì thêm để chúng được upload bền vững khi offline?
12. Nêu ít nhất **sáu ca kiểm thử** bao gồm provider cloud, tệp sai version, quyền bị thu hồi, nhập lặp và kiểm tra transaction rollback.
13. Chỉ ra một dữ liệu nên lưu trong **DataStore**, một dữ liệu nên lưu trong **Room**, và một dữ liệu nên lưu trong **tệp JSON SAF**. Giải thích sự khác biệt.

### Tự đối chiếu

**1. Chọn tệp:** dùng `ActivityResultContracts.OpenDocument()` với `launch(arrayOf("application/json"))` để nhập, `ActivityResultContracts.CreateDocument("application/json")` với `launch("ghi-chu-backup.json")` để xuất. Callback là `Uri?`; `null` nghĩa người dùng hủy, không thay đổi database.

**2. Stream qua URI:**

```kotlin
val input = context.contentResolver.openInputStream(uri)
    ?: throw IOException("Không mở được luồng đọc")

val output = context.contentResolver.openOutputStream(uri, "wt")
    ?: throw IOException("Không mở được luồng ghi")
```

Đây là **hai tình huống riêng** (nhập đọc, xuất ghi), không mở hai stream trên cùng tài liệu cùng lúc. Dùng `use` để đóng; thực hiện I/O ở `Dispatchers.IO`. `File(uri.path!!)` không hợp lệ vì `content://` URI không biểu diễn filesystem path có thể truy cập trực tiếp.

**3. Version và ID:** `format` nhận diện tệp backup, `schemaVersion=1` là phiên bản định dạng JSON. `NoteEntity.id` là ID local của Room, **không có trong tệp** và được cấp mới ở thiết bị đích. Không chuyển ID Room thiết bị A sang thiết bị B rồi ghi đè bản ghi B.

**4. Sau một lần nhập:** Room có **4 ghi chú**. Hai ghi chú cũ vẫn giữ nguyên ID 7, 12 và nội dung/trạng thái đã ghim của chúng. Hai ghi chú mới là “Ôn Kotlin” (`true`) và “Kiểm thử Room” (`false`) với ID tự cấp mới; timestamp/content giống JSON đã được kiểm tra.

**5. Nhập hai lần:** Room có **6 ghi chú** (2 ban đầu + 2 từ lần nhập thứ nhất + 2 từ lần nhập thứ hai). Để nhập idempotent cần stable ID mang theo, quy tắc merge/upsert, quản lý version/xung đột hoặc operation ID rõ ràng. Tiêu đề không phải khóa an toàn.

**6. Tệp có một title sai:** bộ kiểm tra từ chối toàn bộ tệp **trước khi mở transaction**, Room vẫn có **2 ghi chú** ban đầu. Nếu lỗi xảy ra trong lúc chèn DB, `withTransaction` cần rollback toàn bộ batch. Hai lớp bảo vệ khác nhau.

**7. Giới hạn 2 MiB:** đọc theo buffer và từ chối trước khi tổng byte vượt ngưỡng:

```kotlin
if (bytesSoFar + readCount > 2 * 1024 * 1024) {
    throw InvalidBackupException("Tệp quá lớn")
}
```

`bytesSoFar` và `readCount` là biến trong vòng lặp đọc. Phải kiểm tra trong lúc đọc, tránh đưa file 3 MiB/3 GiB vào RAM rồi mới báo lỗi; không tin kích thước metadata do provider đưa nếu nó có thể thiếu.

**8. Hủy picker:** callback URI null, chỉ đưa UI về Idle hoặc một trạng thái “Đã hủy”; không mở stream, không tạo kết quả thành công giả và không chạm Room.

**9. Mở lại sau restart:** `Uri.toString()` chỉ lưu định danh. Cần grant đọc/ghi phù hợp, persistable permission khi provider hỗ trợ, `takePersistableUriPermission` và đường xử lý khi quyền/tài liệu bị thu hồi. Nếu không có grant, phải mời user chọn lại.

**10. Export gặp lỗi:** có thể có file rỗng hoặc ghi dở trong provider. UI hiển thị Failed, thông báo thao tác chưa hoàn tất và cho phép xuất lại. Không tuyên bố đã sao lưu thành công, không tự xóa một file ở URI chưa xác minh quyền/tác động.

**11. Đồng bộ offline:** app thật cần transaction ghi note mới **cùng pending operation/outbox** để Worker có đủ dữ liệu upload. Ghi Room thành công là `ImportedLocally`, không đồng nghĩa `Synced`. Retry cần idempotency để không tạo bản server trùng.

**12. Test:** codec round-trip; version lạ bị từ chối; JSON thiếu field; file quá 2 MiB; picker bị hủy; URI trên cloud provider; SecurityException khi thu hồi quyền; nhập 2 lần ra 6 bản ghi; validation một note sai để số hàng không đổi; Room constraint failure để chứng minh transaction rollback; mất mạng giữa lúc xuất; kiểm tra không có code dùng path cố định.

**13. Phân vai:** DataStore lưu `lastExportAtMillis` hoặc tùy chọn bộ lọc; Room lưu từng `NoteEntity` và pending đồng bộ; tệp SAF lưu JSON backup version 1 để người dùng chọn nơi cất/đem qua thiết bị khác. Cả ba không thay thế quyền URI.

## Ghi nhớ

**Nhập/xuất một tệp do người dùng chọn không cần biết đường dẫn vật lý của nó.** Dùng `OpenDocument`/`CreateDocument` để nhận `Uri`, sau đó `ContentResolver.openInputStream()`/`openOutputStream()` để đọc/ghi stream. Không đưa `uri.path` vào `File` và không xin quyền truy cập toàn bộ bộ nhớ chỉ để thao tác với một JSON.

Khi chuyển ghi chú, **Room** giữ dữ liệu ứng dụng; **JSON backup có format/version** là định dạng trao đổi; **DataStore** chỉ lưu tùy chọn nhỏ nếu cần. Giới hạn byte, validate toàn bộ tệp, chèn trong Room transaction và định nghĩa rõ chính sách append/merge giúp không làm mất dữ liệu cũ. Nếu app còn đồng bộ offline qua WorkManager, import phải được tích hợp với outbox/idempotency; xuất qua SAF có thể để lại tệp dở khi provider lỗi nên chỉ báo thành công sau khi ghi kết thúc không lỗi.

### Tài liệu tham khảo chính thức

- [Android Developers — Access documents and other files from shared storage](https://developer.android.com/training/data-storage/shared/documents-files): Storage Access Framework, chọn/mở/tạo tài liệu và quyền URI.
- [Android Developers — Get a result from an activity](https://developer.android.com/training/basics/intents/result): Activity Result APIs, launcher và cách xử lý callback.
- [AndroidX — ActivityResultContracts.OpenDocument](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.OpenDocument): contract chọn tài liệu để đọc.
- [AndroidX — ActivityResultContracts.CreateDocument](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.CreateDocument): contract tạo/chọn tài liệu đích.
- [Android — ContentResolver](https://developer.android.com/reference/android/content/ContentResolver): `openInputStream`, `openOutputStream` và quyền URI.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): Preferences/Proto DataStore cho dữ liệu nhỏ và Flow.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): Entity, DAO, transaction và quan sát thay đổi.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room là nguồn dữ liệu, WorkManager và đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững, constraint và retry.
- [Kotlin — Serialization](https://kotlinlang.org/docs/serialization.html): DTO `@Serializable` và JSON có schema.
- [Android Developers — Test Jetpack Compose apps](https://developer.android.com/develop/ui/compose/testing): kiểm thử hành vi màn hình bằng Compose UI testing.
