# Phân biệt tệp riêng của ứng dụng với bộ nhớ dùng chung

Ứng dụng ghi chú học tập trên Android cần lưu nhiều dạng dữ liệu: **bản nháp đang sửa**, ảnh đính kèm, tệp tạm để xem trước và một bản xuất `.txt` mà người học muốn gửi cho giáo viên. Nếu đặt tất cả vào thư mục **Downloads** vì “dễ tìm”, nội dung riêng tư có thể trở nên dễ truy cập ngoài ứng dụng. Nếu ngược lại chỉ lưu trong `filesDir`, người học sẽ không nhìn thấy bản xuất qua trình quản lý tệp như họ mong muốn.

Vấn đề không đơn thuần là đường dẫn tệp. Trên Android, phải phân biệt **tệp riêng của ứng dụng (app-specific storage)** với **bộ nhớ dùng chung (shared storage)**, đồng thời hiểu một khu vực riêng khác là **internal hay external**, tệp có được giữ qua gỡ cài đặt không, và ứng dụng cần sử dụng **đường dẫn File** hay **`content://` URI**.

Bài thuộc chương **DataStore và tệp** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: phát triển Android bằng **Kotlin và Jetpack Compose**, tổ chức ViewModel và luồng dữ liệu, lưu thông tin có cấu trúc bằng **Room**, đồng bộ ngoại tuyến với **WorkManager**, kiểm thử trên thiết bị và phát hành qua **Google Play**. Trọng tâm là **chọn đúng nơi lưu và quyền truy cập của tệp**, không coi DataStore, Room và mọi thư mục tệp là các lựa chọn thay thế tương đương.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Phân biệt **internal app-specific files**, **internal cache**, **external app-specific files/cache** và **shared storage**.
2. Giải thích vì sao `getExternalFilesDir()` **vẫn thuộc ứng dụng**, không đồng nghĩa tệp đã nằm trong một bộ sưu tập chia sẻ cho người dùng.
3. Chọn đúng API cho một yêu cầu: `filesDir`, `cacheDir`, `MediaStore`, **Storage Access Framework (SAF)**, **Android Photo Picker** hoặc **FileProvider**.
4. Viết Kotlin đọc/ghi một bản nháp riêng tư và **xuất tệp bằng `ActivityResultContracts.CreateDocument`** mà không cần xin quyền truy cập toàn bộ bộ nhớ.
5. Xử lý `content://` URI qua `ContentResolver`, không ép URI thành filesystem path; kiểm tra đầu vào khi nhập tệp.
6. Hiểu việc **gỡ cài đặt**, xóa dữ liệu, cache eviction và **Auto Backup** ảnh hưởng tới từng loại tệp ra sao.
7. Phân biệt **Preferences/Proto DataStore** với **Room** và **tệp tài liệu**, lựa chọn theo cấu trúc và vòng đời dữ liệu.
8. Kết nối luồng xuất/nhập với **ViewModel/Compose**, lưu cục bộ bằng **Room**, và đồng bộ qua **WorkManager** mà không làm lộ bản nháp.

## 2. Ba câu hỏi phải trả lời trước khi ghi một tệp

Mỗi lần lưu tệp, hãy quyết định ba thuộc tính:

- **Ai cần truy cập?** Chỉ chính ứng dụng, một ứng dụng nhận được người dùng chọn, hay người dùng/ứng dụng khác có thể tìm và mở trong bộ sưu tập chung?
- **Tệp cần sống bao lâu?** Chỉ trong phiên làm việc, qua lần mở lại ứng dụng, hay ngay cả khi ứng dụng tạo ra nó bị gỡ cài đặt?
- **Dữ liệu có cấu trúc và truy vấn được không?** Danh sách ghi chú cần lọc/sắp xếp và quan sát bằng Flow thường thuộc **Room**; tùy chọn nhỏ có thể dùng **DataStore**; nội dung tệp lớn/định dạng tài liệu cần API tệp.

Ví dụ ứng dụng ghi chú:

| Dữ liệu | Nhu cầu | Lựa chọn ban đầu |
| --- | --- | --- |
| Bản nháp `note-17` chưa được xuất | Riêng tư, app đọc/ghi | `filesDir` hoặc Room draft nếu cần truy vấn/giao dịch |
| Danh sách ghi chú, revision, trạng thái sync | Truy vấn, cập nhật transaction, Flow | **Room** |
| Chế độ sắp xếp, tùy chọn giao diện | Một vài key-value bền vững | **Preferences DataStore** |
| Ảnh PDF/thumbnail tạm để xem trước | Có thể tạo lại, không quan trọng nếu bị xóa | `cacheDir` |
| Tệp đính kèm lớn chỉ ứng dụng sử dụng | Riêng của app, cần dung lượng | `filesDir` hoặc `getExternalFilesDir()` sau khi xét tính khả dụng |
| Bản `note-17.txt` người học muốn giữ trong Downloads | Người dùng chọn lưu, tồn tại ngoài đời app | **SAF CreateDocument** hoặc **MediaStore.Downloads** phù hợp |
| Ảnh/video người dùng chọn để đính kèm | Chọn theo hành động người dùng | **Android Photo Picker** hoặc SAF |
| Bản ghi chú riêng được chia sẻ tạm cho app khác | Cấp quyền đọc tạm thời, không công khai toàn thư mục | **FileProvider** + `content://` URI |

Không phải mọi ô trong bảng đều chỉ có một cách đúng. Điều quan trọng là **lựa chọn phù hợp yêu cầu**, biết rõ giới hạn phiên bản Android, và **không ghi dữ liệu riêng tư vào bộ nhớ dùng chung một cách vô tình**.

## 3. Bản đồ các vùng lưu trữ Android

~~~mermaid
flowchart TD
    A["Dữ liệu ứng dụng cần lưu"] --> B{"Có cần người dùng/app khác thấy?"}
    B -->|"Không"| C{"Có thể tạo lại?"}
    C -->|"Có"| D["App-specific cache: cacheDir / externalCacheDir"]
    C -->|"Không"| E["App-specific persistent: filesDir / getExternalFilesDir"]
    B -->|"Có"| F{"Chủ động chọn tài liệu hoặc vị trí?"}
    F -->|"Có"| G["Storage Access Framework: Open/CreateDocument"]
    F -->|"Không, là media app xuất bản"| H["MediaStore: Images/Video/Audio/Downloads"]
    E --> I["FileProvider khi cần chia sẻ TẠM thời"]
    I --> J["content URI + quyền được cấp giới hạn"]
    G --> K["ContentResolver đọc/ghi content URI"]
    H --> K
~~~

**Hai trục dễ nhầm nhất:**

1. **App-specific hay shared** là về **phạm vi sử dụng/quyền**.
2. **Internal hay external** là về **khu vực lưu trữ** và tính khả dụng; `external` không bắt buộc là thẻ SD tháo rời và cũng không tự động là một thư mục public.

### Bảng so sánh nhanh

| Khu vực | API ví dụ | Ai thường truy cập? | Khi gỡ ứng dụng | Quyền truy cập dung lượng rộng? |
| --- | --- | --- | --- | --- |
| **Internal app-specific files** | `context.filesDir`, `openFileOutput` | Ứng dụng sở hữu (sandbox) | Thường bị xóa | Không |
| **Internal app-specific cache** | `context.cacheDir` | Ứng dụng sở hữu | Bị xóa; còn có thể bị hệ thống dọn sớm | Không |
| **External app-specific files** | `context.getExternalFilesDir(null)` | Khu vực gắn với app; mức truy cập khác theo Android version/volume | Thường bị xóa cùng app | Không cần quyền storage truyền thống cho thư mục riêng trên Android 4.4+ |
| **External app-specific cache** | `context.externalCacheDir` | Khu vực cache của app trên external storage | Có thể bị xóa sớm; không được coi là bền vững | Không cần quyền rộng |
| **Shared media** | `MediaStore.Images/Video/Audio` | Các app theo quy tắc truy cập media của Android | **Không mặc định xóa** chỉ vì app tạo bị gỡ | Tạo media của app không cần quyền đọc mọi media trên Android hiện đại; đọc của app khác tùy API |
| **Shared documents/Downloads** | SAF, `MediaStore.Downloads` | Người dùng chọn và các app được cấp quyền | Thường vẫn còn | SAF cấp quyền vào URI được chọn, không phải toàn bộ ổ |

Từ “thường” là có chủ ý: các chính sách **backup/restore, quản trị thiết bị, clear data, thiết bị cũ hoặc bộ nhớ rời** có ngoại lệ. Đừng dùng bảng như một bảo đảm tuyệt đối về giữ dữ liệu.

## 4. Internal app-specific storage: riêng tư theo sandbox

Khi ghi vào `context.filesDir` hoặc dùng `openFileOutput(..., MODE_PRIVATE)`, tệp nằm trong vùng dữ liệu riêng của ứng dụng. Trên Android thông thường, ứng dụng khác không được duyệt trực tiếp thư mục này chỉ vì nó biết đường dẫn.

Đặc điểm:

- **Không cần xin quyền storage** để ứng dụng đọc/ghi tệp của chính nó.
- Dữ liệu được giữ qua việc **đóng/mở ứng dụng**, không bị xóa chỉ vì người dùng nhấn Home.
- Khi **uninstall** hoặc **Clear storage/Clear data**, dữ liệu app-specific có thể bị xóa. Nếu người dùng muốn một bản xuất tồn tại độc lập, `filesDir` không phải đích xuất đúng.
- Được bảo vệ bởi **app sandbox và các cơ chế Android**, nhưng không nên coi thư mục này là “kho bí mật đã mã hóa end-to-end”. Cần chính sách dữ liệu và bảo mật riêng cho thông tin có độ nhạy cao.
- Tệp app-specific không tự hiển thị như một tài liệu trong Downloads; để người dùng chia sẻ, hãy dùng **SAF/FileProvider** tùy mục đích.

### Lưu bản nháp bằng Kotlin

Ví dụ cố định `note-17` để tránh vấn đề đường dẫn từ tên do người dùng nhập. Trong code thật, mọi ID dùng để đặt tên tệp phải được **chuẩn hóa và kiểm tra an toàn**, không ghép tùy ý chuỗi có dấu `../`.

~~~kotlin
import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.FileNotFoundException

class PrivateDraftStore(
    private val context: Context
) {
    private val draftFileName = "draft-note-17.txt"

    suspend fun save(text: String) = withContext(Dispatchers.IO) {
        context.openFileOutput(
            draftFileName,
            Context.MODE_PRIVATE
        ).use { output ->
            output.write(text.toByteArray(Charsets.UTF_8))
        }
    }

    suspend fun readOrNull(): String? =
        withContext(Dispatchers.IO) {
            try {
                context.openFileInput(draftFileName)
                    .bufferedReader(Charsets.UTF_8)
                    .use { reader -> reader.readText() }
            } catch (_: FileNotFoundException) {
                null // Chưa có bản nháp.
            }
        }
}
~~~

Ở ví dụ trên:

- `MODE_PRIVATE` là chế độ file riêng ứng dụng. `openFileOutput` với chế độ này **thay thế nội dung file khi mở để ghi**, không phải append tự động.
- `use` đóng luồng khi thành công hoặc lỗi.
- `Dispatchers.IO` giúp tránh đọc/ghi tệp trong callback UI trên main thread.
- `FileNotFoundException` được hiểu là *chưa có bản nháp*, không phải mọi lỗi đọc đều có thể bỏ qua. Nếu thiếu dung lượng, không có quyền hệ thống hoặc I/O lỗi, cần xử lý riêng theo quy tắc ứng dụng.
- Bản nháp chưa được mã hóa riêng trong ví dụ; đừng dùng nó để lưu token xác thực hoặc nội dung nhạy cảm vượt chính sách bảo vệ của app.

**Cảnh báo về ghi đè:** Mã đơn giản chưa bảo đảm **atomic replace** nếu tiến trình kết thúc giữa chừng. Với nội dung bắt buộc không được mất, cân nhắc **Room transaction**, `AtomicFile` (khi phù hợp) hoặc cơ chế temp-file + commit được kiểm thử. Không coi việc gọi `openFileOutput` là một transaction.

### Tệp ở các thư mục con

Nếu một feature cần nhiều đính kèm, có thể tạo thư mục con dưới `filesDir` và dùng `File` cùng API đọc/ghi. Tránh nhận trực tiếp “đường dẫn muốn ghi” từ deep link hay body request. Luôn giới hạn đường dẫn dưới một root app-specific và kiểm tra đầu vào để không có **path traversal**.

## 5. CacheDir: chỉ dành cho dữ liệu có thể mất

`cacheDir` là vùng **cache riêng ứng dụng**. Hệ thống có thể xóa tệp cache khi cần dung lượng; người dùng cũng có thể xóa cache qua Settings. Vì thế, nơi này phù hợp cho:

- thumbnail tạo lại từ ảnh gốc;
- dữ liệu download tạm có thể tải lại;
- bản render xem trước PDF;
- tệp trung gian có thể xây dựng lại từ Room.

Không phù hợp cho **bản nháp duy nhất chưa Save**, `outbox` đồng bộ offline hoặc bất kỳ dữ liệu nào người dùng sẽ mất vĩnh viễn nếu cache biến mất.

~~~kotlin
import android.content.Context
import java.io.File

fun previewFile(context: Context): File {
    // Tệp tạm có thể bị xóa bất cứ lúc nào; code phải sẵn sàng tạo lại.
    return File(context.cacheDir, "preview-note-17.txt")
}
~~~

Không dùng `cacheDir` như nơi “tạm lưu nhưng chắc chắn còn ngày mai”. Cache vốn có semantics **evictable**. Ứng dụng cũng nên tự dọn những tệp trung gian không còn cần thiết, tránh chỉ trông chờ hệ thống.

## 6. External app-specific storage: external nhưng vẫn thuộc ứng dụng

Một hiểu lầm phổ biến: “lưu trong `getExternalFilesDir` thì người dùng có thể mở qua mọi file manager”. **Không đúng như một quy tắc chung**.

`context.getExternalFilesDir(null)` trả vùng app-specific trên **shared/external storage volume**. Trên Android hiện đại với scoped storage, các app khác không thể tùy ý duyệt khu vực app-specific của app khác, và quyền truy cập thay đổi theo API/device. Khu vực này thường được xóa khi ứng dụng bị gỡ cài đặt. Nó không phải **Downloads chung** hay **Documents do người dùng chọn**.

~~~kotlin
import android.content.Context
import android.os.Environment
import java.io.File
import java.io.IOException

fun externalPrivatePreview(context: Context): File {
    val directory = context.getExternalFilesDir(null)
        ?: throw IOException("External app-specific storage không khả dụng")

    val state = Environment.getExternalStorageState(directory)
    if (state != Environment.MEDIA_MOUNTED) {
        throw IOException("Bộ nhớ external hiện không cho phép ghi")
    }

    return File(directory, "preview-note-17.txt")
}
~~~

**Những điều cần nhớ:**

- `external` có thể là một phân vùng được **emulate** trong bộ nhớ thiết bị, không nhất thiết là thẻ SD.
- External volume có thể **không sẵn sàng**; một số API có thể trả null, `MEDIA_MOUNTED_READ_ONLY` hoặc trạng thái khác.
- `getExternalFilesDir(null)` phù hợp nếu ứng dụng muốn giữ file riêng tương đối lớn hoặc cần dùng một khu vực external app-specific. Không dùng nó làm phương án “xuất tài liệu cho người dùng”.
- Trên Android 4.4+ ứng dụng thường không cần quyền storage truyền thống để truy cập **thư mục external app-specific của chính mình**. Những quy tắc broad storage của thiết bị/Android cũ là vấn đề khác.
- Không nhầm với `Environment.getExternalStorageDirectory()` rồi tự ghi vào đường dẫn public bất kỳ: scoped storage giới hạn kiểu truy cập đường dẫn rộng này trên Android mới.

### External cache

`context.externalCacheDir` là một vùng **cache** trên external volume, có thể không khả dụng. Nó càng không phải nơi tin cậy để giữ dữ liệu duy nhất hoặc outbox. Mọi logic dựa vào tệp tại đây phải xử lý mất tệp hoặc mất volume.

## 7. Bộ nhớ dùng chung: chọn theo loại dữ liệu và hành động người dùng

**Shared storage** phục vụ dữ liệu người dùng muốn nhìn thấy hoặc đưa cho app khác, chẳng hạn ảnh chụp, video, audio hay tài liệu được xuất. Nó có cơ chế truy cập **khác với app-specific storage**.

Ba hướng thường gặp:

1. **`MediaStore`** để thêm hoặc truy cập media (Images, Video, Audio) và một số loại nội dung như Downloads theo API được hỗ trợ.
2. **Storage Access Framework (SAF)** để người dùng chọn **một tài liệu hiện có** hoặc **vị trí/tên tạo tài liệu mới**.
3. **Android Photo Picker** để người dùng chọn ảnh/video cụ thể mà không cho ứng dụng quyền đọc toàn bộ thư viện media.

| Nhiệm vụ | API nên xem xét | Vì sao |
| --- | --- | --- |
| Lưu ảnh người dùng muốn xuất vào thư viện ảnh | `MediaStore.Images` | Xuất bản media vào bộ sưu tập chung |
| Lưu video/audio vào thư viện chung | `MediaStore.Video/Audio` | Đúng loại media, có metadata |
| Tạo file text người dùng đặt tên và chọn nơi lưu | **`ACTION_CREATE_DOCUMENT` / CreateDocument contract** | Để người dùng chọn tài liệu và cấp quyền đúng URI |
| Mở file `.txt` hoặc `.json` người dùng chọn | **`ACTION_OPEN_DOCUMENT` / OpenDocument contract** | Không cần duyệt toàn bộ thư mục |
| Chọn ảnh/video đính kèm | **Photo Picker** | Quyền vào những media đã chọn |
| Chọn một folder để làm việc với nhiều tài liệu | **`ACTION_OPEN_DOCUMENT_TREE`** khi cần | Có giới hạn truy cập cây, nhiều hạn chế kể từ Android 11 |
| Chia sẻ tệp riêng cho một app nhận | **`FileProvider` + ACTION_SEND** | Cấp quyền `content://` tạm cho người nhận |

**Đừng xin quyền truy cập “tất cả tệp” (`MANAGE_EXTERNAL_STORAGE`)** chỉ để xuất một ghi chú hoặc cho người học chọn một file. Quyền này có yêu cầu nền tảng và chính sách Google Play nghiêm ngặt, không phù hợp cho chức năng ghi chú thông thường.

## 8. Scoped storage và quyền truy cập phải xét theo Android version

Các quy tắc đã thay đổi qua nhiều phiên bản Android, vì vậy không nên đưa ra một câu “mọi app đều cần `READ_EXTERNAL_STORAGE`” hoặc “mọi app đều đọc được Downloads”.

| Tình huống | Cách tiếp cận hiện đại |
| --- | --- |
| App đọc/ghi `filesDir`, `cacheDir` | Không cần quyền storage |
| App đọc/ghi vùng `getExternalFilesDir` của **chính mình** | Thường không cần storage permission trên Android 4.4+ |
| App thêm media **do mình tạo** vào MediaStore trên Android 10+ | Thường không cần quyền đọc thư viện media của người khác |
| App muốn người dùng chọn ảnh/video | Dùng **Photo Picker** thay vì yêu cầu broad media access |
| App muốn chọn/mở một tài liệu cụ thể | Dùng **SAF**; người dùng cấp quyền cho URI được chọn |
| App muốn đọc nhiều ảnh/video của ứng dụng khác | Cần hiểu quyền media hiện hành, gồm `READ_MEDIA_IMAGES`/`READ_MEDIA_VIDEO` và truy cập theo lựa chọn trên các API mới |
| App muốn đọc audio của ứng dụng khác | Xem `READ_MEDIA_AUDIO` khi phạm vi thực sự cần |
| App muốn truy cập tệp tùy ý trong thư mục public | Không được mặc định quyền từ `File` path; dùng SAF hoặc API theo loại dữ liệu |
| App truy cập thư mục tài liệu được người dùng chọn | SAF tree picker có những giới hạn về vị trí và quyền; không coi nó là toàn quyền |

Android 13 phân tách một số quyền media (`READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO`, `READ_MEDIA_AUDIO`); Android 14 bổ sung cơ chế truy cập ảnh/video theo vùng chọn cho các luồng tương ứng. **Không triển khai một bảng permission cố định mà bỏ qua `targetSdk`, phiên bản hệ điều hành, loại media và UX lựa chọn**. Với ứng dụng ghi chú có nút “Thêm ảnh”, Photo Picker thường đơn giản và ít xâm lấn hơn xin quyền xem cả thư viện.

**Điểm mấu chốt:** Có quyền với **một `content://` URI do người dùng chọn** khác với quyền duyệt toàn bộ shared storage. Đây là lợi thế quan trọng của SAF và Photo Picker.

## 9. SAF CreateDocument: người dùng quyết định bản xuất nằm ở đâu

Khi người học nhấn “Xuất ghi chú”, ứng dụng nên để họ chọn **tên tài liệu và vị trí lưu**. `ActivityResultContracts.CreateDocument("text/plain")` là cách phù hợp trong Compose.

Hợp đồng này gọi trình chọn tài liệu của hệ thống để tạo tài liệu. Sau khi người dùng hoàn thành, callback trả về **`Uri?`**:

- `uri == null`: họ đã hủy, không tạo tệp.
- `uri != null`: ứng dụng có quyền ghi tài liệu được chọn theo grant của hệ thống; dùng **`ContentResolver.openOutputStream`**, không tự tìm `File(path)`.
- Không cần `WRITE_EXTERNAL_STORAGE` hoặc quyền “all files” để ghi vào tài liệu mà người dùng vừa chọn bằng SAF.
- Nếu ghi thất bại, hiển thị lỗi; không tuyên bố “đã xuất thành công” chỉ vì picker trả URI.

### Ví dụ Compose: xuất note-17.txt thành text

~~~kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.getValue
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.IOException

@Composable
fun ExportNoteButton(
    exportText: String,
    notifyResult: (String) -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    // Dùng nội dung hiện tại tại thời điểm callback trả URI.
    val latestText by rememberUpdatedState(exportText)

    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("text/plain")
    ) { uri: Uri? ->
        if (uri != null) {
            scope.launch {
                try {
                    withContext(Dispatchers.IO) {
                        val output =
                            context.contentResolver.openOutputStream(uri, "wt")
                                ?: throw IOException("Không thể mở tệp xuất")

                        output.bufferedWriter(Charsets.UTF_8).use { writer ->
                            writer.write(latestText)
                        }
                    }
                    notifyResult("Đã xuất tệp")
                } catch (cancelled: CancellationException) {
                    throw cancelled
                } catch (_: Exception) {
                    notifyResult("Không thể xuất ghi chú")
                }
            }
        }
    }

    Button(
        onClick = { launcher.launch("note-17.txt") }
    ) {
        Text("Xuất ghi chú")
    }
}
~~~

Trong ví dụ, `latestText` là giá trị đang có khi người dùng **hoàn thành chọn vị trí**. Nếu yêu cầu phải xuất **snapshot đúng lúc nhấn nút**, hãy giữ một snapshot thuộc ViewModel/use case tại lúc bắt đầu và dùng nó khi viết; không chỉ trông chờ capture một biến có thể thay đổi trong lúc hệ thống hiển thị picker.

**Giới hạn cần biết:**

- `openOutputStream(uri, "wt")` yêu cầu provider hỗ trợ mode write/truncate; nhà cung cấp tài liệu không nhất thiết hỗ trợ mọi mode. Phải xử lý lỗi provider; không mặc định file luôn có sẵn hoặc write luôn thành công.
- Với nội dung lớn, viết theo dòng/stream trong `Dispatchers.IO` thay vì đưa toàn bộ tài liệu dài vào một state của Composable.
- Tệp sau khi chọn được tạo trong **bộ nhớ mà người dùng quyết định**, có thể là provider cloud chứ không phải một đường dẫn tệp cục bộ.
- Người dùng đang **chủ động xuất dữ liệu**; đây là sự kiện có ý nghĩa riêng tư. Không tự xuất bản nháp vào shared storage chỉ vì Room vừa phát update.
- Nếu một provider tạo tài liệu nhưng ghi bị lỗi, có thể còn một file rỗng/bị ghi dở; tùy provider và UX, cần cân nhắc cách báo lỗi/dọn tệp qua API hợp lệ. Đừng giả định có filesystem path để xóa trực tiếp.

## 10. MediaStore: xuất bản media hoặc tệp trong Downloads

`MediaStore` cung cấp các collection để ứng dụng quản lý media, và trên Android 10+ có cơ chế cho tệp Downloads phù hợp. Với ứng dụng ghi chú, SAF **thường rõ ràng hơn** nếu người dùng muốn chọn nơi xuất. Nhưng nếu sản phẩm có nút “Lưu bản xuất vào Downloads” với hành vi cố định, có thể cân nhắc **`MediaStore.Downloads`** theo API.

### Ví dụ Android 10+ đưa tệp text vào Downloads

~~~kotlin
import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import androidx.annotation.RequiresApi
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException

@RequiresApi(Build.VERSION_CODES.Q)
suspend fun saveToSharedDownloads(
    context: Context,
    noteText: String
): Uri = withContext(Dispatchers.IO) {

    val resolver = context.contentResolver
    val collection = MediaStore.Downloads.getContentUri(
        MediaStore.VOLUME_EXTERNAL_PRIMARY
    )

    val values = ContentValues().apply {
        put(MediaStore.MediaColumns.DISPLAY_NAME, "note-17.txt")
        put(MediaStore.MediaColumns.MIME_TYPE, "text/plain")
        put(
            MediaStore.MediaColumns.RELATIVE_PATH,
            Environment.DIRECTORY_DOWNLOADS + "/StudyNotes"
        )
        put(MediaStore.MediaColumns.IS_PENDING, 1)
    }

    val uri = resolver.insert(collection, values)
        ?: throw IOException("Không tạo được bản xuất trong Downloads")

    try {
        val output = resolver.openOutputStream(uri, "w")
            ?: throw IOException("Không mở được output stream")

        output.bufferedWriter(Charsets.UTF_8).use {
            it.write(noteText)
        }

        val ready = ContentValues().apply {
            put(MediaStore.MediaColumns.IS_PENDING, 0)
        }
        if (resolver.update(uri, ready, null, null) != 1) {
            throw IOException("Không hoàn tất được bản xuất")
        }
        uri
    } catch (problem: Exception) {
        // Chỉ xóa chính item vừa tạo nếu ghi thất bại;
        // không xóa file nào khác trong shared storage.
        try { resolver.delete(uri, null, null) } catch (_: Exception) {}
        throw problem
    }
}
~~~

Mã này được giới hạn ở **API 29+** vì `MediaStore.Downloads`/`IS_PENDING` tương ứng với scoped storage Android 10. Khi triển khai cho API thấp hơn, chọn đường xử lý tương thích riêng — thường SAF cho bản xuất do người dùng chọn. Đừng chạy lại cùng đoạn mã trên mọi Android version rồi bắt exception như một chiến lược tương thích.

**Sự khác nhau với SAF:**

- **SAF:** người dùng xác định đích lưu, tên file/provider (có thể local/cloud).
- **MediaStore.Downloads:** ứng dụng yêu cầu tạo một mục trong Downloads dùng chung theo vị trí và metadata được phép.
- Cả hai đều trả **`Uri`**. Không cần chuyển thành `/storage/emulated/0/...` để tiếp tục đọc/ghi qua `ContentResolver`.
- `IS_PENDING = 1` trong lúc ghi và `0` sau khi hoàn tất giúp tránh xuất hiện tệp chưa ghi xong với các ứng dụng khác trong phạm vi API hỗ trợ. Nó **không bảo đảm** mọi provider hoặc trường hợp crash đều sẽ tự dọn mục pending; ứng dụng nên có cơ chế dọn/sửa tình trạng dở nếu thực tế yêu cầu.
- Nếu tên file đã tồn tại, provider có thể xử lý trùng tên theo quy tắc riêng; đừng giả định được ghi đè tài liệu trước hoặc dùng tên làm ID duy nhất.

## 11. Đọc tài liệu bằng SAF OpenDocument

Khi người học chọn “Nhập tệp ghi chú”, ứng dụng không cần quét toàn bộ bộ nhớ. Dùng `ActivityResultContracts.OpenDocument()` để họ chọn một tài liệu cụ thể:

~~~kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.launch

@Composable
fun ImportNoteButton(onPicked: suspend (Uri) -> Unit) {
    val scope = rememberCoroutineScope()

    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) {
            scope.launch { onPicked(uri) }
        }
    }

    Button(
        onClick = { launcher.launch(arrayOf("text/plain")) }
    ) {
        Text("Nhập ghi chú")
    }
}
~~~

Ở đây `onPicked` là hàm use case do ViewModel/ứng dụng cung cấp: **đọc URI, giới hạn kích thước, kiểm tra nội dung, rồi cập nhật Room** khi hợp lệ. Trong ví dụ, phần đọc bằng ContentResolver nằm ở **data/use-case layer** (mục tiếp theo), không phải code trong Composable.

**Nếu cần truy cập cùng tài liệu về sau:** Với các URI từ `ACTION_OPEN_DOCUMENT` được phép persist, ứng dụng có thể gọi `ContentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)` khi có grant phù hợp và giữ URI trong storage quản lý. Không gọi bừa cho mọi URI trả về từ Photo Picker, ACTION_GET_CONTENT hay provider tùy ý — không phải nguồn nào cũng hỗ trợ persistable grants. Kể cả đã persist, tài liệu vẫn có thể bị người dùng xóa/di chuyển, provider không khả dụng hoặc quyền bị thu hồi.

## 12. ContentResolver: không biến content URI thành File path

Một URI dạng:

~~~text
content://com.example.documents/document/abc%3A123
~~~

không phải một đường dẫn filesystem mà ứng dụng được phép tự mở bằng `File(uri.path)`. Nó có thể trỏ tới provider cloud, tài liệu ảo, bộ nhớ từ ứng dụng khác hoặc MediaStore.

**Không làm:**

~~~kotlin
// PHẢN VÍ DỤ — URI content:// không tương đương File path.
val file = java.io.File(uri.path ?: "")
val bytes = file.readBytes()
~~~

**Làm:** dùng `ContentResolver` để mở stream và giới hạn dữ liệu. Ví dụ nhập text tối đa **512 KiB**, không đọc toàn bộ file không giới hạn vào RAM:

~~~kotlin
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.io.IOException

private const val MAX_IMPORT_BYTES = 512 * 1024

suspend fun readImportedText(
    context: Context,
    uri: Uri
): String = withContext(Dispatchers.IO) {
    val input = context.contentResolver.openInputStream(uri)
        ?: throw IOException("Không mở được tài liệu")

    input.use { stream ->
        val output = ByteArrayOutputStream()
        val chunk = ByteArray(8192)
        var total = 0

        while (true) {
            val size = stream.read(chunk)
            if (size < 0) break
            total += size
            if (total > MAX_IMPORT_BYTES) {
                throw IOException("Tệp nhập vượt giới hạn 512 KiB")
            }
            output.write(chunk, 0, size)
        }

        output.toString(Charsets.UTF_8.name())
    }
}
~~~

**Không tin mù quáng tệp được chọn:**

- MIME filter trong picker chỉ hỗ trợ UX; provider/extension không bảo đảm nội dung đúng định dạng.
- Một chuỗi `.json` hay `.txt` có thể chứa dữ liệu sai, rất dài, Unicode không hợp lệ hoặc payload do bên khác kiểm soát.
- Với JSON, parser cần validate schema, field bắt buộc, kích thước, ID và trùng lặp; không lưu thẳng vào Room nếu dữ liệu chưa hợp lệ.
- Nếu nhập tệp nén, cần giới hạn cả số byte giải nén, tránh archive/zip bombs và path traversal; đừng tự giải nén mọi entry ra đường dẫn lấy từ tên archive.
- Tệp nhập không phải thứ tự động có quyền đồng bộ lên server: hãy yêu cầu hành động rõ và áp dụng quy tắc riêng tư của ứng dụng.

**Trường hợp cần kiểm tra lâu dài:** Nếu chỉ mở tài liệu một lần để nhập nội dung vào Room, không cần giữ quyền truy cập URI mãi mãi. Chỉ persist grant khi tính năng thực sự cần **liên kết với tài liệu bên ngoài** sau này.

## 13. Photo Picker: chọn ảnh/video mà không đọc cả thư viện

Đối với ảnh đính kèm, Android Photo Picker là lựa chọn ưu tiên trong nhiều trường hợp: người dùng chỉ cấp quyền vào **media đã chọn**, thay vì app xin khả năng duyệt toàn bộ thư viện.

Ví dụ Compose với Activity Result contract:

~~~kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AddImageButton(onSelected: (android.net.Uri) -> Unit) {
    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) onSelected(uri)
    }

    Button(
        onClick = {
            picker.launch(
                PickVisualMediaRequest(
                    ActivityResultContracts.PickVisualMedia.ImageOnly
                )
            )
        }
    ) {
        Text("Chọn ảnh đính kèm")
    }
}
~~~

Photo Picker và các hợp đồng liên quan có phiên bản Android/AndroidX hỗ trợ cụ thể; trên thiết bị thiếu picker hệ thống, thư viện có thể có cơ chế fallback tương thích. **Không coi mọi URI từ fallback đều có cùng semantics về persistable grant**. Khi một ảnh cần được sử dụng **lâu dài trong ghi chú** hoặc Worker chạy về sau, kiểm tra cơ chế giữ quyền URI được hỗ trợ; phương án bền vững khác là **sao chép nội dung đã được người dùng chọn vào app-specific storage** (với kiểm soát dung lượng/bảo mật) và giữ tham chiếu phù hợp trong Room.

Nếu chỉ dùng URI quyền tạm mà Worker được lên lịch vài giờ sau mới đọc, Worker có thể gặp `SecurityException` hoặc provider không còn cung cấp dữ liệu. **Chọn media không đồng nghĩa ứng dụng sở hữu tệp media hoặc quyền đọc vĩnh viễn.**

## 14. FileProvider: chia sẻ tệp riêng mà không công khai thư mục

Giả sử ghi chú có một bản xuất tạm ở `filesDir/exports/note-17.txt`. Người học muốn gửi bản này cho ứng dụng email. Không nên gửi một URL `file://` vì ứng dụng nhận thường không có quyền đọc file riêng; cách chia sẻ đường dẫn tệp cũ cũng có thể gây `FileUriExposedException` trên Android hiện đại.

**`FileProvider`** cung cấp `content://` URI tới những tệp nằm trong các đường dẫn được cho phép. Ứng dụng nhận chỉ được cấp **quyền đọc tạm** với tệp được chia sẻ, không có quyền duyệt cả `filesDir`.

Ví dụ cấu hình trong `AndroidManifest.xml`, nằm bên trong phần tử `application`:

~~~xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
~~~

Đường dẫn được phép trong `res/xml/file_paths.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path name="shared_exports" path="exports/" />
</paths>
~~~

**Giới hạn đúng thư mục `exports/`**, thay vì cấp quyền đến toàn bộ `filesDir` hoặc dùng `root-path` mở rộng quá mức.

### Gửi URI cho ứng dụng nhận

~~~kotlin
import android.content.ClipData
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun sharePrivateExport(context: Context, file: File) {
    // Tiền điều kiện: file đã được tạo bởi app
    // trong filesDir/exports, không lấy File từ đường dẫn user nhập.
    val uri = FileProvider.getUriForFile(
        context,
        context.packageName + ".fileprovider",
        file
    )

    val sendIntent = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newRawUri("Ghi chú", uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    context.startActivity(
        Intent.createChooser(sendIntent, "Chia sẻ ghi chú")
    )
}
~~~

Khi tích hợp, caller phải bảo đảm file thuộc `filesDir/exports`, đã được ghi hoàn chỉnh, và **chỉ chia sẻ sau hành động người dùng**. Không gọi `sharePrivateExport` trong `onBindViewHolder` hay thân Composable.

Có ba trường hợp **khác nhau**:

- **Lưu riêng:** file ở app-specific storage; chỉ ứng dụng sở hữu quản lý.
- **Chia sẻ tạm:** FileProvider cấp URI/quyền cho bên nhận, file gốc **vẫn nằm trong app-specific storage**.
- **Xuất tài liệu lâu dài:** SAF/MediaStore tạo một bản trong shared storage/provider mà người dùng có thể quản lý sau khi gỡ ứng dụng.

Nếu một bản ghi chú tạm trong `exports` không còn cần thiết, phải có chính sách cleanup. **Không xóa tức thì ngay sau khi mở chooser** vì ứng dụng nhận có thể chưa đọc xong.

## 15. DataStore, Room và tệp: phân biệt theo cách truy cập

Vì chương học tên **DataStore và tệp**, cần đặt DataStore vào đúng vai trò. **Preferences DataStore** lưu key-value nhỏ bằng Flow/coroutines; **Proto DataStore** lưu cấu hình có kiểu bằng serializer; **Room** phù hợp dữ liệu có cấu trúc, truy vấn và giao dịch; **tệp** phù hợp nội dung dạng bytes/tài liệu.

| Yêu cầu | Giải pháp ban đầu | Lý do |
| --- | --- | --- |
| Tùy chọn sắp xếp theo ngày | Preferences DataStore | Key-value nhỏ, có Flow |
| Cấu hình typed theo schema | Proto DataStore | Dữ liệu nhỏ, có serializer |
| Ghi chú, revision, outbox, tìm kiếm | Room | Truy vấn, index, transaction, DAO Flow |
| File PDF/TXT/ảnh riêng cho app | App-specific files | Bytes/file, có quyền riêng |
| Tạo tài liệu người dùng chọn nơi lưu | SAF CreateDocument | URI do người dùng chọn |
| Xuất ảnh/video vào thư viện | MediaStore | Bộ sưu tập media |
| Chọn ảnh/video đính kèm | Photo Picker | Cấp quyền đúng media |
| Chia sẻ tạm tệp riêng | FileProvider | URI và grant có giới hạn |

**DataStore thường có tệp backing trong vùng dữ liệu riêng của app**, nhưng ứng dụng phải đọc/ghi qua API DataStore, không tự sửa tệp đó bằng `FileOutputStream`. Có tệp bên dưới **không biến DataStore thành nơi xuất tài liệu**.

### Ví dụ Preferences DataStore

~~~kotlin
import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import java.io.IOException

// Khai báo một lần ở top-level, không tạo DataStore mới mỗi lần gọi.
val Context.studySettings: DataStore<Preferences> by
    preferencesDataStore(name = "study_settings")

class SettingsRepository(private val context: Context) {
    private val SORT_NEWEST = booleanPreferencesKey("sort_newest")

    val sortNewestFirst: Flow<Boolean> =
        context.studySettings.data
            .catch { error ->
                if (error is IOException) emit(emptyPreferences())
                else throw error
            }
            .map { prefs -> prefs[SORT_NEWEST] ?: true }

    suspend fun setSortNewestFirst(enabled: Boolean) {
        context.studySettings.edit { prefs ->
            prefs[SORT_NEWEST] = enabled
        }
    }
}
~~~

`DataStore.edit` quản lý việc ghi preference; không sửa backing file bằng APIs riêng. Một Flow cấu hình có thể được ViewModel chuyển thành `StateFlow` cho Compose, nhưng **không nhồi hàng nghìn ghi chú thành một JSON preference**. Nếu cần thêm tìm kiếm/phân trang/giao dịch, dùng Room.

**Bảo mật:** đừng lưu Bearer token thô vào Preferences DataStore chỉ vì nó là internal app-specific file. Xem xét yêu cầu mã hóa, quản lý khóa và Android Keystore theo threat model thực tế.

## 16. Lưu ghi chú bằng Room, đồng bộ WorkManager, xuất bằng SAF

**Save** và **Export** là hai ý định khác nhau:

- **Save:** ghi nội dung, revision và pending/outbox bằng Repository/Room.
- **Export:** tạo bản sao theo lựa chọn của người học bằng SAF/MediaStore.
- **Sync:** WorkManager xử lý việc gửi thay đổi đã commit lên server khi có điều kiện, không phụ thuộc màn Compose đang hiện.

~~~mermaid
flowchart TD
    A["Compose: sửa note-17"] --> B["ViewModel: Save"]
    B --> C["Repository: Room + outbox transaction"]
    C --> D["Room Flow → ViewModel StateFlow"]
    D --> E["UI: Đã lưu cục bộ / Chờ đồng bộ"]
    C --> F["WorkManager đọc pending"]
    F --> G["Server xác nhận"]
    G --> H["Repository cập nhật Room"]
    H --> D
    A --> I["Người học nhấn Xuất"]
    I --> J["SAF CreateDocument"]
    J --> K["ContentResolver ghi vào URI đã chọn"]
~~~

**Không lưu outbox vào Downloads**. Nếu tệp pending nằm trong vùng public, người dùng hoặc ứng dụng khác có thể xóa/sửa nó, dẫn tới đồng bộ thất bại. Với tệp đính kèm chờ upload, Room có thể giữ metadata và trạng thái, còn bytes nằm trong **app-specific persistent storage**:

~~~text
Room:
  note_id = note-17
  attachment_id = att-9
  relative_path = attachments/att-9.bin
  upload_state = PENDING

filesDir:
  attachments/att-9.bin

WorkManager:
  đọc hàng pending từ Room
  → mở bytes ở filesDir
  → gửi lên server
  → xác nhận rồi đánh dấu hoàn tất
~~~

Tệp đính kèm pending **không nên nằm trong `cacheDir` nếu nó là bản duy nhất**. Nếu Worker chạy sau vài giờ, URI Photo Picker chỉ có grant tạm có thể đã hết hạn: hoặc giữ quyền theo cơ chế được hỗ trợ, hoặc **sao chép ảnh đã chọn vào app-specific persistent storage** trước khi lên lịch.

**Không truyền toàn bộ bytes qua `WorkManager.Data`**, vốn dành cho tham số tương đối nhỏ và có giới hạn kích thước. Worker nên nhận ID hàng đợi rồi đọc dữ liệu bền vững.

Filesystem + Room không có một transaction bao trùm đơn giản. Cần thiết kế staging/commit/cleanup để metadata Room không trỏ tới một tệp chưa ghi xong; lỗi lúc ghi bytes hoặc mất nguồn phải được xử lý. Không giả định “đã tạo file” đồng nghĩa “đã có bản ghi Room thành công”.

## 17. Khi uninstall, clear data hoặc restore thì còn gì?

| Tình huống | App-specific files | Cache | Shared document do người dùng tạo |
| --- | --- | --- | --- |
| Đóng/mở app | Thường còn | Có thể còn, nhưng không được hứa | Thường còn |
| Xoay máy | Nội dung file không tự xóa | Không bị xóa chỉ vì xoay | Không phụ thuộc Composition |
| Hệ thống dọn cache | Thường còn | **Có thể mất** | Không phải cache của app |
| Người dùng Clear cache | Thường còn | Bị xóa | Thường không bị Clear cache tác động |
| Người dùng Clear storage/data | Bị xóa | Bị xóa | Thường vẫn còn trong provider/bộ sưu tập riêng |
| Gỡ ứng dụng | Thường bị xóa | Bị xóa | Thường vẫn còn nếu thật sự được xuất ra shared |
| Cài lại, restore backup | **Có điều kiện**, không mặc định có | Không phải nguồn phục hồi | Không tự nhập ngược vào app |
| Người dùng xóa tài liệu hoặc mất tài khoản cloud | Tùy trường hợp | Có thể mất | **Có thể mất** |

### Auto Backup không phải bảo đảm tuyệt đối

Android có cơ chế Auto Backup/restore, nhưng dữ liệu được sao lưu tùy **backup rules, Android version, cấu hình app, quota, chính sách thiết bị và tài khoản**. Một số thư mục cache/no-backup được loại trừ theo cơ chế hệ thống. Vì thế:

- Không hứa mọi tệp `filesDir` sẽ được restore khi cài lại.
- Không dùng `cacheDir` để giữ dữ liệu bắt buộc phải khôi phục.
- Dùng `noBackupFilesDir` cho dữ liệu không phù hợp sao lưu, nhưng nó vẫn thuộc app-specific và có thể bị xóa khi uninstall.
- Với thông tin nhạy cảm, xác định chính sách **data extraction/backup rules** và chiến lược khóa mã hóa.
- Chỉ thử backup/restore bằng dữ liệu giả trên thiết bị cho phép.

Nếu sản phẩm hứa “ghi chú không mất khi gỡ cài đặt”, chỉ lưu `filesDir` không đủ. Cần đồng bộ/backup được thiết kế, hoặc hướng người dùng xuất tài liệu ra nơi họ quản lý. Ngược lại, một bản export ở Downloads **không tự tái nhập** vào Room sau khi cài lại ứng dụng.

## 18. An toàn khi nhập, xuất và chia sẻ tệp

Một ghi chú có thể chứa thông tin riêng tư; vùng lưu trữ và quyền URI chỉ là **một phần** của bảo vệ dữ liệu.

1. Mặc định giữ ghi chú chưa xuất trong Room/app-specific persistent storage.
2. Chỉ xuất/chia sẻ khi có ý định người dùng rõ ràng; cho người học biết phạm vi chia sẻ.
3. Không log token, nội dung ghi chú, tên tệp nhạy cảm, raw URI hoặc đường dẫn đầy đủ vào Logcat/analytics.
4. Mọi URI từ bên ngoài có thể bị thu hồi, provider không khả dụng, hoặc nội dung sai MIME.
5. Giới hạn số byte, validation định dạng, kiểm soát filename/path traversal khi nhập.
6. Không tự xin `MANAGE_EXTERNAL_STORAGE` để giải quyết lỗi quyền của một `content://` URI.
7. Chú ý tệp lưu trên thiết bị ngoài vẫn có chính sách truy cập khác nhau giữa Android version; không coi external là an toàn hơn internal.
8. Có chính sách dọn bản xuất tạm/preview và kiểm soát việc backup các bản sao.
9. Giữ tệp pending cho WorkManager đến khi upload được xác nhận; không xóa ngay sau enqueue.
10. Nếu tài liệu nhạy cảm cần mã hóa, phải thiết kế quản lý khóa, khôi phục, khả năng mở bằng app khác và UX; không coi Android sandbox là mã hóa nội dung cho mọi trường hợp.

### URI mất quyền không đồng nghĩa thiếu quyền toàn bộ ổ

Nếu `openInputStream(uri)` ném `SecurityException`, nguyên nhân có thể là grant đã hết hoặc bị người dùng thu hồi. Cách xử lý hợp lý là **yêu cầu chọn lại tài liệu** hoặc dùng persistable grant khi nguồn hỗ trợ. Xin quyền đọc tất cả media không tự sửa được quyền vào một URI từ DocumentsProvider.

Nếu `getExternalFilesDir` trả null, nguyên nhân có thể là volume không khả dụng; xin `READ_MEDIA_IMAGES` không làm volume đó trở lại.

## 19. Ma trận kiểm thử lưu trữ

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Ghi `draft-note-17.txt` vào `filesDir` | Đọc lại được, không cần storage permission |
| T02 | Đóng rồi mở app | Bản nháp persistent vẫn có |
| T03 | Ghi bị lỗi giữa chừng | Không tuyên bố bản mới đã commit nếu chưa có cơ chế atomic |
| T04 | Hệ thống/QA dọn cache | Preview có thể mất, ghi chú đã Save vẫn còn |
| T05 | `getExternalFilesDir(null) == null` | App xử lý không khả dụng thay vì crash |
| T06 | External volume read-only | Không cố ghi, có thông báo/fallback |
| T07 | Hủy SAF CreateDocument | Không báo “đã xuất”, không ghi file |
| T08 | Provider cho phép viết | Ghi đúng bytes qua `ContentResolver` |
| T09 | Provider không hỗ trợ mode ghi | Có thông báo lỗi; không tự truy cập File path |
| T10 | Chọn tài liệu `text/plain` nhỏ | Validate xong mới import vào Room |
| T11 | Nhập file trên **512 KiB** | Bị từ chối có kiểm soát |
| T12 | URI bị thu hồi permission | Xử lý `SecurityException`, chọn lại |
| T13 | Photo Picker chọn ảnh | Chỉ URI ảnh được chọn, không duyệt gallery |
| T14 | Worker chạy muộn sau khi chọn ảnh | Bytes hoặc quyền đọc còn hợp lệ |
| T15 | FileProvider chia sẻ `exports/` | App nhận mở được tệp được cấp, không duyệt cả filesDir |
| T16 | FileProvider nhận file ngoài paths | Không cấp URI cho file ngoài vùng cho phép |
| T17 | Room lưu và outbox pending khi offline | Không tạo bản private trong Downloads |
| T18 | Compose bị đóng khi Worker chạy | Worker dựa vào dữ liệu bền, không cần UI |
| T19 | Clear cache | Không mất bản nháp persistent |
| T20 | Uninstall | App-specific thường bị xóa, shared export thường còn |
| T21 | Restore theo policy | Không tự giả định mọi file được backup |
| T22 | Tên file nhập có `../` | Không dùng tên đó làm đường dẫn tùy ý |
| T23 | Thiết bị API thấp và API mới | Scoped storage/quyền chạy đúng theo version |
| T24 | Font scale lớn/TalkBack | Nút Xuất/Nhập/Chia sẻ có tên, trạng thái rõ |

**Tách các loại test:** unit test cho quyết định lưu ở đâu và kiểm tra định dạng; instrumented test cho filesystem/ContentResolver; UI test cho Cancel và permission flow; integration test cho Room/WorkManager; thử nhiều Android API/targetSdk và provider. Không dùng screenshot UI như bằng chứng toàn bộ quyền/backup đều đúng.

## 20. Những lỗi thường gặp

| Sai lầm | Hậu quả | Thay thế |
| --- | --- | --- |
| Coi `getExternalFilesDir` là public Downloads | Người dùng không tìm thấy bản xuất | SAF/MediaStore |
| Lưu bản nháp duy nhất vào `cacheDir` | Cache bị xóa làm mất dữ liệu | filesDir/Room draft |
| Tự xuất note vào Downloads ở mỗi lần Save | Tạo bản sao riêng tư không có ý định chia sẻ | Xuất chỉ khi người dùng yêu cầu |
| Dùng `File(uri.path)` với `content://` | Không đọc được, lỗi quyền | ContentResolver |
| Xin quyền all-files để chọn một tài liệu | Quá rộng, có thể không phù hợp chính sách Play | SAF OpenDocument |
| Xin quyền toàn bộ thư viện chỉ để chọn một ảnh | Không cần thiết, xâm lấn | Photo Picker |
| Quên kiểm tra external volume null/state | Crash khi volume không sẵn | Null + mounted check |
| Đặt filename từ `title` hoặc dữ liệu tùy ý | Path traversal, đè file | ID được validate/filename an toàn |
| Đọc file không giới hạn bằng `readBytes()` | Có thể hết RAM | Streaming + giới hạn bytes |
| Worker giữ URI quyền tạm | Lỗi đọc khi chạy muộn | Copy file private/persist grant hợp lệ |
| Dùng DataStore như cơ sở dữ liệu hàng nghìn ghi chú | Khó query và transaction | Room |
| Gửi bytes tệp lớn bằng WorkManager.Data | Vượt giới hạn Data | ID tham chiếu tới file/Room |
| Chia sẻ URI `file://` | Sai cơ chế cấp quyền | FileProvider |
| Config FileProvider toàn filesystem | Cấp quyền quá rộng | Giới hạn files-path |
| Coi internal file luôn được backup | Restore thiếu/sai dữ liệu | Backup rules + test |
| Xóa tệp pending ngay khi enqueue | Worker không còn bytes để upload | Dọn sau xác nhận |
| Ghi tệp lớn trên main thread | Giật UI/ANR | Dispatchers.IO + stream |

## 21. Bài thực hành: ghi chú riêng nhưng có thể xuất

**Tình huống:** trong ứng dụng “Study Notes”, người học đang có:

| Dữ kiện | Giá trị |
| --- | --- |
| `noteId` | `note-17` |
| Tiêu đề | “Kotlin và Flow” |
| Draft chưa Save | “Room phát dữ liệu khi danh sách thay đổi.” |
| Preview | `preview-note-17.txt`, có thể tạo lại |
| Đính kèm | `photo-17.jpg` từ Photo Picker |
| Bản xuất | `note-17.txt`, người dùng chọn nơi lưu |
| Mạng | Offline |
| Đồng bộ | Một outbox row đang `PENDING` |

**Yêu cầu trải nghiệm:** bản nháp không bị xuất tự động; preview có thể mất; nhấn Xuất mở SAF; ảnh cần upload về sau phải còn quyền/bytes; WorkManager gửi bản đã lưu khi có mạng; dữ liệu chưa xuất phải giữ riêng tư.

**Bài tập thực hiện:**

1. Đặt bản nháp, preview, ảnh đính kèm, metadata, tùy chọn sắp xếp và bản export vào các vùng/API phù hợp. Giải thích từng lựa chọn.
2. Viết hàm lưu bản nháp riêng tư qua `openFileOutput(..., MODE_PRIVATE)`.
3. Viết nút Compose dùng `ActivityResultContracts.CreateDocument("text/plain")` và xử lý `uri == null`.
4. Viết hàm đọc tài liệu từ `Uri` với giới hạn **512 KiB** và validate trước khi import Room.
5. Nêu hai điểm khác giữa `getExternalFilesDir()` và `MediaStore.Downloads`.
6. Giải thích vì sao URI Photo Picker không mặc định là quyền đọc mãi mãi cho Worker.
7. Nêu manifest + paths XML cần thiết để FileProvider chia sẻ riêng `exports/`.
8. Đề xuất test cho Clear cache, Uninstall, Android versions, provider mất quyền và offline sync.
9. Phân biệt hành động **Save**, **Export** và **Sync**.
10. Giải thích vì sao DataStore không thay Room và không phải API cho bản export.

### Đáp án và tự đối chiếu

| Dữ liệu | Lựa chọn hợp lý | Lý do |
| --- | --- | --- |
| Bản nháp chưa Save | **filesDir hoặc Room draft** | Riêng tư, bền hơn cache |
| Preview có thể dựng lại | **cacheDir** | Mất không gây mất dữ liệu gốc |
| Metadata ảnh | **Room** | Ràng buộc noteId, upload state |
| Bytes ảnh upload muộn | **App-specific persistent file**, hoặc grant được giữ hợp lệ | Worker đọc được khi cần |
| Bản xuất note-17.txt | **SAF CreateDocument** | Người dùng chọn nơi lưu |
| Tùy chọn sắp xếp | **Preferences DataStore** | Key-value nhỏ và Flow |
| Ghi chú đã Save, pending/outbox | **Room** | Transaction và dữ liệu nguồn |
| Bản chia sẻ một lần | **FileProvider** | URI và quyền đọc tạm |

**Sau Cancel SAF:** callback trả null, không ghi và không báo đã xuất. **Sau khi provider cho URI:** chỉ báo thành công sau khi ghi/đóng stream hoàn tất; không mở bằng `File(uri.path)`.

**External app-specific so với Downloads:** cùng có thể ở volume gọi là “external”, nhưng khu vực `getExternalFilesDir` vẫn nằm trong vòng đời app và không phải bản public; mục MediaStore.Downloads là tài liệu thuộc bộ sưu tập dùng chung.

**Ảnh và WorkManager:** không để bản ảnh duy nhất ở cache nếu cần upload sau nhiều giờ; quyền URI được chọn có thể hết, nên phải có giải pháp bền vững phù hợp. Không nhét ảnh vào `WorkManager.Data`.

**Quyền riêng tư:** nội dung chưa xuất nằm trong Room/app-specific. Không log nội dung, token, URI hoặc path nhạy cảm. Không dùng broad storage permission khi SAF/Photo Picker đủ đáp ứng.

### Mở rộng: xuất sao lưu ZIP

Nếu muốn xuất nhiều ghi chú thành một `.zip`, cần stream dữ liệu và giới hạn dung lượng, tránh đưa token hoặc credentials vào gói, xử lý lỗi ghi giữa chừng và xác minh filename trong các entry khi nhập để tránh path traversal. Chọn SAF CreateDocument để người dùng kiểm soát bản sao lưu; nếu yêu cầu mã hóa, thiết kế quản lý khóa và khả năng khôi phục. **Xuất thành công không đồng nghĩa pending outbox đã được đồng bộ lên server.**

## 22. Tài liệu chính thức

- [Android Developers — Data and file storage](https://developer.android.com/training/data-storage): tổng quan cách chọn khu vực lưu.
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific): filesDir, cacheDir, getExternalFilesDir, quyền và vòng đời.
- [Android Developers — Shared storage](https://developer.android.com/training/data-storage/shared): MediaStore, documents và scoped storage.
- [Android Developers — Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files): OpenDocument/CreateDocument, quyền URI.
- [Android Developers — Shared media](https://developer.android.com/training/data-storage/shared/media): MediaStore và quyền media.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): lựa chọn ảnh/video.
- [Android Developers — Secure file sharing](https://developer.android.com/training/secure-file-sharing): FileProvider, content URI và grant.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): Preferences/Proto DataStore.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): ghi chú và outbox dữ liệu có cấu trúc.
- [Android Developers — Back up user data](https://developer.android.com/identity/data/autobackup): chính sách Auto Backup.
- [Android Developers — Offline-first](https://developer.android.com/topic/architecture/data-layer/offline-first): dữ liệu bền và retry.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền.

**Tổng kết:** “Tệp riêng của ứng dụng” **không đồng nghĩa** “tệp chỉ ở internal storage”; `getExternalFilesDir` vẫn là vùng riêng app, còn `cacheDir` chỉ thích hợp cho dữ liệu có thể mất. **SAF và MediaStore** dành cho tài liệu/media trong bộ nhớ dùng chung, **FileProvider** cấp quyền tạm để chia sẻ file riêng, còn **DataStore** lưu preferences, không thay thế Room hay tài liệu xuất. Với ứng dụng ghi chú Android Kotlin/Compose, hãy giữ dữ liệu riêng ở **Room/app-specific persistent storage**, chỉ tạo bản xuất theo hành động người dùng và bảo đảm **WorkManager** có dữ liệu tồn tại đủ lâu để đồng bộ khi offline.



