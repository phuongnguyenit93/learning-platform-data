# Hiểu sandbox ứng dụng và phạm vi truy cập dữ liệu

## 1. Vì sao sandbox là kiến thức nền của lập trình Android?

Một ứng dụng Android không thể tùy ý truy cập cơ sở dữ liệu, ảnh riêng, token hoặc tệp của ứng dụng khác. Hệ điều hành sử dụng **sandbox**, quyền truy cập và giao diện chia sẻ có kiểm soát để giới hạn phạm vi mỗi ứng dụng được đọc, ghi hoặc cung cấp dữ liệu. Vì vậy, việc chọn nơi lưu ảnh biên bản, tệp offline, thông tin người dùng hoặc tài liệu họ chọn là một **quyết định kiến trúc và bảo mật**, không chỉ là chọn thư mục cho thuận tiện.

Trong chương **Nền tảng Android** thuộc module **MOBILE_APPLICATION_DEVELOPMENT**, bài học đặt cơ chế sandbox trong toàn bộ quá trình thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS. Phạm vi trực tiếp là **Android SDK gốc**; nếu xây thêm bản iOS hoặc dùng Flutter, React Native hay Kotlin Multiplatform, đội ngũ vẫn phải dùng API/quy tắc sandbox riêng của mỗi hệ điều hành. Nội dung cũng liên hệ đến **vòng đời ứng dụng, quyền thiết bị, lưu trữ ngoại tuyến và tác vụ nền**, vì một yêu cầu truy cập dữ liệu có thể thất bại khi quyền bị thu hồi, ứng dụng bị kết thúc hoặc nội dung trên thiết bị không còn nữa.

Kết thúc bài, người học có thể:

- Giải thích cách **Linux UID, quyền hệ thống, tiến trình và ContentProvider** cùng tạo ranh giới sandbox trên Android.
- Phân biệt **internal app-specific storage**, **external app-specific storage**, **cache**, **shared media** và **tài liệu do người dùng lựa chọn**.
- Chọn giữa **Room/SQLite, DataStore, MediaStore, Storage Access Framework (SAF), Photo Picker và FileProvider** theo nhu cầu nghiệp vụ.
- Mở tệp được cấp quyền bằng `content://` URI, chia sẻ đúng một tài nguyên thay vì làm lộ toàn bộ thư mục.
- Thiết kế quy tắc dữ liệu offline, backup, mã hóa, retry và ma trận kiểm thử các tình huống quyền/lifecycle.

## 2. Sandbox bảo vệ dữ liệu ở ranh giới nào?

### 2.1. UID, tiến trình và hệ thống tệp

Trong cấu hình Android thông thường, hệ thống gán cho mỗi ứng dụng một **UID Linux riêng** trong phạm vi người dùng thiết bị. Tệp private của ứng dụng có owner/quyền cho phép UID liên quan truy cập, kết hợp với SELinux và các giới hạn hệ điều hành khác. Một ứng dụng không tự mở được đường dẫn private của ứng dụng khác dù biết chính xác tên package và tên tệp.

~~~mermaid
flowchart LR
    A["Ứng dụng giao nhận: UID A"] --> FA["Private files / DB / cache của A"]
    B["Ứng dụng hỗ trợ: UID B"] --> FB["Private files / DB / cache của B"]
    A -. "Không đọc trực tiếp" .-> FB
    B -. "Không đọc trực tiếp" .-> FA
    A -->|URI grant hoặc permission phù hợp| P["ContentProvider / dịch vụ Android"]
    B -->|URI grant hoặc permission phù hợp| P
    P --> D["Tài nguyên được chủ sở hữu cho phép"]
~~~

Các giới hạn cần hiểu đúng:

- **Package name là định danh ứng dụng**, không phải mật khẩu hoặc quyền cho phép đọc tệp ứng dụng khác.
- Hai app dùng cùng SDK hoặc cùng nhà phát triển không mặc nhiên chia sẻ UID, database và token. Cơ chế `sharedUserId` cũ không nên được chọn làm thiết kế mới.
- Khi thiết bị có **nhiều Android user hoặc work profile**, cùng package vẫn có dữ liệu riêng theo hồ sơ; không suy ra rằng hai hồ sơ có chung `filesDir`.
- App có đặc quyền hệ thống, root, lỗ hổng bảo mật hoặc debug đặc biệt có thể nhìn thấy nhiều dữ liệu hơn. Sandbox là lớp bảo vệ trọng yếu, **không phải cam kết chống mọi hình thức xâm nhập thiết bị**.
- Quyền truy cập dữ liệu qua **SDK, IPC, Intent, ContentProvider** có thể được hệ thống cho phép trong phạm vi có kiểm soát; sandbox không cấm mọi hình thức chia sẻ.

### 2.2. Truy cập qua ContentProvider khác truy cập đường dẫn

Một app muốn xem ảnh của app khác không nên đọc đường dẫn `/data/user/0/...`. Thay vào đó, ứng dụng cung cấp dữ liệu (hoặc dịch vụ hệ thống) phát hành một URI dạng `content://authority/path`. Bên nhận dùng `ContentResolver` và quyền được cấp để đọc nội dung.

Đây là phân biệt cốt lõi:

| Truy cập trực tiếp | Truy cập thông qua provider |
| --- | --- |
| Mở đường dẫn tệp bằng quyền của tiến trình | Gửi URI đến hệ thống/provider có thẩm quyền |
| Bị chặn nếu UID không có quyền trên file | Có thể được cho phép đối với URI cụ thể |
| Dễ phụ thuộc cấu trúc thư mục vật lý | Không cần biết tệp nằm ở thư mục nào hay nằm trên cloud |
| Không phù hợp để app A gửi private file cho app B | Phù hợp khi chủ sở hữu cấp URI grant đọc/ghi theo nhu cầu |

**Biết URI chưa chắc đọc được nội dung**: provider có thể yêu cầu permission, URI grant có thể hết hiệu lực, tài liệu bị xóa hoặc dịch vụ không còn hoạt động.

## 3. Lập bảng phân loại dữ liệu trước khi chọn API lưu trữ

Câu hỏi lựa chọn không phải “file nằm trên bộ nhớ trong hay SD?”, mà là **ai sở hữu, ai cần truy cập, cần giữ bao lâu, có được sao lưu hay chia sẻ không?**

| Nơi lưu hoặc API | Phạm vi chủ yếu | Vòng đời / rủi ro | Nhu cầu phù hợp |
| --- | --- | --- | --- |
| `filesDir`, `openFileOutput` | Tệp riêng theo sandbox app | Thường bị xóa khi gỡ app/xóa dữ liệu; backup tùy quy tắc | Bản nháp, biên bản và tệp nội bộ |
| `cacheDir` | Cache nội bộ của app | Hệ thống có thể xóa trước khi gỡ | Thumbnail, phản hồi có thể dựng lại |
| `noBackupFilesDir` | Dữ liệu riêng không được đưa vào Auto Backup | Vẫn bị xóa nếu app bị gỡ/xóa dữ liệu | Nội dung không nên được backup |
| Room/SQLite | Database trong vùng private | Cần migration, transaction và backup policy | Đơn hàng offline, outbox, metadata |
| DataStore/Preferences | Cấu hình nhỏ, private | Không thích hợp thay database phức tạp | Tùy chọn, cài đặt ứng dụng |
| `getExternalFilesDir(null)` | External app-specific storage | Có thể không sẵn có; thường bị xóa khi gỡ app | Tệp lớn riêng cho app, không cần xuất vào media chung |
| `externalCacheDir` | Cache của app trên external storage | Có thể bị xóa/không sẵn có | Nội dung cache không phải bản duy nhất |
| `MediaStore` | Bộ sưu tập ảnh, video, audio do hệ thống quản lý | Tài nguyên chia sẻ với các ứng dụng được cho phép | Ảnh/video người dùng muốn xuất vào thư viện chung |
| Photo Picker | Người dùng chọn media cụ thể | URI/quyền có thể bị thu hồi hoặc không còn hợp lệ | Đính kèm một hoặc vài ảnh |
| SAF | Người dùng chọn tài liệu hoặc vị trí lưu | Provider có thể trên máy/cloud; có lỗi I/O hoặc quyền | Nhập PDF, chọn file CSV, xuất tài liệu |
| ContentProvider | Dữ liệu do provider xuất theo hợp đồng | Phụ thuộc exported, permission, grant và phiên bản | Trao đổi dữ liệu giữa các ứng dụng |

**Internal/external là tên vùng lưu trữ theo API Android**, không phải tiêu chí “trong máy” hay “ngoài thẻ SD”. Trên thiết bị hiện đại, external storage có thể là vùng mô phỏng nằm trên bộ nhớ tích hợp, với quyền truy cập thay đổi theo hệ điều hành.

Với dữ liệu chứa thông tin cá nhân, token hay biên bản chưa gửi, ưu tiên **vùng riêng của ứng dụng** và mô hình hóa chính sách bảo vệ/khôi phục. Với nội dung mà người dùng muốn truy cập ngoài ứng dụng, đánh giá MediaStore hoặc bộ chọn tài liệu thay vì buộc nó nằm mãi trong `filesDir`.

## 4. Lưu trữ riêng trong sandbox: internal files, cache, DB

### 4.1. Những API thường dùng

- `context.filesDir`: thư mục các tệp private cần tồn tại qua việc đóng/mở ứng dụng trong điều kiện bình thường.
- `context.openFileOutput(name, Context.MODE_PRIVATE)`: mở tệp private để ghi. `MODE_PRIVATE` chỉ là chế độ truy cập, **không phải cơ chế mã hóa tệp**.
- `context.openFileInput(name)`: đọc nội dung tệp private.
- `context.cacheDir`: cache nội bộ có thể bị hệ thống dọn khi thiếu dung lượng; không dùng để giữ bản ghi duy nhất.
- `context.noBackupFilesDir`: vùng private tránh đưa dữ liệu vào Auto Backup; không đồng nghĩa bảo đảm tồn tại vĩnh viễn.
- **Room/SQLite**: phù hợp khi cần danh sách, quan hệ, transaction, migration, trạng thái đồng bộ.
- **DataStore**: thích hợp lưu preferences hoặc dữ liệu quy mô nhỏ theo kiểu thiết kế tương ứng; không thay thế cơ chế quản lý bản ghi/tệp lớn.

Các API app-private nói trên không cần xin quyền đọc toàn bộ external media chỉ để app đọc dữ liệu của chính mình. Nhưng **lỗi đọc/ghi vẫn có thể xảy ra** do hết dung lượng, file hỏng, thiết bị bị khóa hoặc lifecycle làm gián đoạn tác vụ.

### 4.2. Kotlin: lưu ghi chú ở vùng riêng

Ví dụ minh họa dữ liệu UTF-8 nhỏ, không chứa mã hóa, không phải hệ thống giao dịch bền vững hoàn chỉnh:

~~~kotlin
import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.FileNotFoundException

class PrivateNoteStore(private val context: Context) {
    private val name = "proof-note.txt"

    suspend fun save(text: String) = withContext(Dispatchers.IO) {
        context.openFileOutput(name, Context.MODE_PRIVATE).use { stream ->
            stream.write(text.toByteArray(Charsets.UTF_8))
        }
    }

    suspend fun read(): String? = withContext(Dispatchers.IO) {
        try {
            context.openFileInput(name).bufferedReader(Charsets.UTF_8).use {
                it.readText()
            }
        } catch (_: FileNotFoundException) {
            null
        }
    }
}
~~~

**Giải thích quyết định:**

1. `Dispatchers.IO` chuyển thao tác I/O có thể chặn luồng khỏi UI thread.
2. `use` đóng stream ngay cả khi lỗi xảy ra trong quá trình đọc/ghi.
3. Trả `null` chỉ khi tệp chưa tồn tại; **không** biến mọi lỗi I/O thành “không có ghi chú”.
4. Ghi tệp trực tiếp có thể tạo nội dung dở dang nếu process chết giữa chừng. Với dữ liệu quan trọng hãy xem xét ghi tệp tạm rồi thay thế an toàn, hoặc lưu dữ liệu có cấu trúc bằng transaction database.
5. Nếu có nhiều bản ghi, không ghi đè lên cùng `proof-note.txt`; dùng ID và lược đồ quản lý dữ liệu rõ.

**An toàn đường dẫn:** không dùng tên tệp do URI/Intent/người dùng đưa vào để nối trực tiếp `../` và tạo đường dẫn. Ứng dụng nên tạo ID/tên tệp riêng, xác minh đường dẫn mục tiêu thuộc thư mục được phép. Sandbox không thay việc kiểm tra input ở bên trong cùng ứng dụng.

### 4.3. Dữ liệu cần xem khi offline

Một ứng dụng giao hàng có thể lưu **đơn hàng và trạng thái gửi trong Room**, **ảnh biên bản trong tệp app-private**, **thumbnail trong cache**. App không nên lưu “ảnh duy nhất cần gửi” ở `cacheDir` bởi cache có thể bị xóa, khiến hàng đợi đồng bộ không còn tài liệu đính kèm.

## 5. External app-specific storage và scoped storage

### 5.1. External app-specific không phải thư viện ảnh công khai

~~~kotlin
import android.content.Context
import java.io.File

fun makeTemporaryExportFolder(context: Context): File? {
    val root = context.getExternalFilesDir(null) ?: return null
    val destination = File(root, "temporary-exports")
    return if (destination.isDirectory || destination.mkdirs()) {
        destination
    } else {
        null
    }
}
~~~

Thư mục trả về do hệ thống lựa chọn, có thể là external storage mô phỏng, và có thể không sẵn có. Khi app bị gỡ, dữ liệu app-specific tại đó **thường bị xóa**; không thiết kế sự tồn tại lâu dài của hồ sơ người dùng dựa vào nơi này. So với internal app-specific, external storage không nên được xem là lựa chọn mặc định cho nội dung nhạy cảm vì các đặc tính truy cập/khả dụng khác nhau theo phiên bản và thiết bị.

### 5.2. Scoped storage và thay đổi qua các phiên bản Android

Từ Android 10/API 29, Android giới thiệu mô hình **scoped storage** đối với shared/external storage. Trên Android 11/API 30 và những phiên bản mới hơn, các hạn chế này được áp dụng rộng hơn cho ứng dụng nhắm tới API mới.

Hướng dùng thay thế:

| Nhu cầu | API nên xem xét |
| --- | --- |
| Lưu bản nháp/DB riêng | `filesDir`, Room/SQLite |
| Lưu tệp cache app | `cacheDir` |
| Chọn một ảnh cụ thể từ bộ sưu tập | **Photo Picker** |
| Nhập PDF/CSV của người dùng | **SAF** qua `ACTION_OPEN_DOCUMENT` |
| Tạo media người dùng nhìn thấy trong thư viện | **MediaStore** |
| Chia sẻ một tệp app-private | **FileProvider** + `content://` URI grant |

Một số cờ tương thích cũ như `requestLegacyExternalStorage` từng phục vụ giai đoạn chuyển tiếp, nhưng không phải giải pháp mở lại toàn bộ quyền file trên các Android mới. `WRITE_EXTERNAL_STORAGE` cũng không cấp quyền truy cập tùy ý vào toàn bộ shared storage trên những phiên bản hiện đại.

**Tránh xin `MANAGE_EXTERNAL_STORAGE`** cho ứng dụng thông thường chỉ để duyệt thư mục; đây là quyền đặc biệt có phạm vi và chính sách phân phối rất chặt, không phù hợp với tính năng “chọn một ảnh” hay “mở một PDF”.

### 5.3. Quyền đọc media là một vấn đề riêng

Ở Android 13/API 33, các permission đọc media được phân theo loại như `READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO` và `READ_MEDIA_AUDIO`. Android 14/API 34 còn có mô hình cấp quyền chỉ với **ảnh/video người dùng chọn**, gắn với `READ_MEDIA_VISUAL_USER_SELECTED` trong những luồng cần xử lý quyền ảnh/video theo hợp đồng OS.

Điều đó **không có nghĩa mọi app đều cần xin các permission này**. Nếu chỉ cần một hoặc vài ảnh do người dùng chủ động chọn, Photo Picker thường giảm phạm vi quyền tốt hơn. Ứng dụng tự xây gallery/bộ quản lý media cần xử lý các trạng thái toàn bộ, một phần, từ chối, thu hồi theo Android và `targetSdk` tương ứng.

Đừng dùng permission cũ `READ_EXTERNAL_STORAGE` như công thức chung cho mọi phiên bản Android; hoạt động của nó phụ thuộc OS và target. Cũng đừng nhầm quyền đọc media với quyền vào **app-private storage của một ứng dụng khác**.

## 6. Photo Picker: chọn ít, không xin quyền rộng

Giả sử màn hình biên bản chỉ cần ảnh do nhân viên chọn. Photo Picker cung cấp trải nghiệm để người dùng lựa chọn media cụ thể và trả về `content://` URI. AndroidX Activity có contract hỗ trợ luồng này và có thể sử dụng phương án tương thích tùy phiên bản thư viện/thiết bị.

~~~kotlin
import android.net.Uri
import androidx.activity.ComponentActivity
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

class PickProofPhotoActivity : ComponentActivity() {
    private val picker =
        registerForActivityResult(ActivityResultContracts.PickVisualMedia()) {
            uri: Uri? ->
            if (uri != null) {
                // Chuyển URI đến repository/importer để đọc qua ContentResolver.
                // Nếu cần đồng bộ ngày khác, lưu bản sao được phép dùng
                // vào app-private storage.
            } else {
                // Người dùng hủy chọn: đây không phải lỗi.
            }
        }

    fun choosePhoto() {
        picker.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }
}
~~~

**Vì sao không giữ mỗi chuỗi URI trong DB rồi coi là ảnh đã lưu?**

- URI là một **tham chiếu tới nội dung do provider quản lý**, không phải bản sao nội dung thuộc app.
- Quyền truy cập có thể phụ thuộc picker/provider, bị thu hồi hoặc không còn phù hợp khi app restart.
- Tệp nguồn có thể bị di chuyển, xóa hoặc trở nên không sẵn có.
- Nếu biên bản phải đồng bộ sau nhiều ngày, nên **sao chép dữ liệu cần thiết vào vùng riêng**, hoặc chủ động quản lý quyền URI lâu dài khi API/provider cho phép và thiết kế thực sự cần.

Khi import, đọc theo luồng và giới hạn kích thước. Không tin tên file, phần mở rộng hoặc MIME do provider trả về là bằng chứng tuyệt đối; cần kiểm tra dữ liệu thực và xử lý rủi ro bộ nhớ nếu ảnh có độ phân giải rất lớn. Xem xét EXIF và metadata nhạy cảm trước khi tải lên máy chủ hoặc chia sẻ.

## 7. Storage Access Framework: mở tài liệu theo sự lựa chọn của người dùng

### 7.1. SAF giải quyết việc gì?

Nếu người dùng muốn nhập một **PDF** hoặc chọn vị trí lưu tài liệu mới, app không nên dò thư mục `/sdcard/Documents` hoặc xin quyền toàn bộ bộ nhớ. SAF để hệ thống hiển thị bộ chọn và trả lại URI từ document provider; tài liệu có thể nằm ở bộ nhớ cục bộ hoặc dịch vụ cloud.

Các hành động phổ biến:

- `ACTION_OPEN_DOCUMENT`: chọn một tài liệu và có thể giữ quyền URI lâu dài nếu provider/hệ thống hỗ trợ.
- `ACTION_CREATE_DOCUMENT`: tạo một tài liệu ở nơi người dùng lựa chọn và ghi qua URI.
- `ACTION_OPEN_DOCUMENT_TREE`: người dùng cấp quyền trên cây tài liệu được phép; không phải toàn bộ hệ thống tệp. Một số vị trí nhạy cảm bị Android hạn chế.
- `ACTION_GET_CONTENT`: chọn nội dung cho nhu cầu nhận tạm thời; không nên mặc định URI từ luồng này có persistable grant.

### 7.2. Kotlin: mở PDF bằng Activity Result API

~~~kotlin
import android.content.Intent
import android.net.Uri
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class ImportPdfActivity : ComponentActivity() {

    private val openPdf =
        registerForActivityResult(ActivityResultContracts.OpenDocument()) {
            uri: Uri? ->
            if (uri != null) {
                try {
                    contentResolver.takePersistableUriPermission(
                        uri,
                        Intent.FLAG_GRANT_READ_URI_PERMISSION
                    )
                } catch (_: SecurityException) {
                    // Không giữ được grant: có thể copy tệp ngay vào
                    // vùng app-private nếu quy trình cần độ bền.
                }
                // Gửi uri cho lớp xử lý import; không đọc file lớn ở UI callback.
            }
        }

    fun selectPdf() {
        openPdf.launch(arrayOf("application/pdf"))
    }

    suspend fun readSmallDocument(uri: Uri): ByteArray =
        withContext(Dispatchers.IO) {
            contentResolver.openInputStream(uri)?.use { it.readBytes() }
                ?: throw java.io.FileNotFoundException("Không thể mở tài liệu")
        }
}
~~~

Ví dụ `readSmallDocument` **chỉ dành cho tệp nhỏ**; với file lớn, hãy copy theo khối và áp dụng giới hạn dung lượng. `takePersistableUriPermission` không luôn thành công: cần có quyền URI tương ứng do hệ thống/provider cấp; ngay cả khi đã giữ grant, tệp có thể bị xóa hoặc provider mất kết nối. Việc đọc thực tế **vẫn phải bắt lỗi**.

### 7.3. URI là hợp đồng truy cập, không phải đường dẫn

Tránh cách làm “convert content URI thành absolute file path” bằng cách suy từ cột dữ liệu, rồi dùng `java.io.File`. Provider có thể không lưu dữ liệu ở một file mà app nhìn thấy; cloud provider có thể stream nội dung theo yêu cầu. Cách đúng là `ContentResolver.openInputStream(uri)` hoặc API phù hợp cho loại tài nguyên.

**Tôn trọng lựa chọn người dùng:** được cấp một tệp không đồng nghĩa được tự ý duyệt các tệp khác trong cùng thư mục hoặc gửi nội dung đó đến backend ngoài ngữ cảnh nghiệp vụ.

## 8. FileProvider: chia sẻ một tệp riêng ra ngoài sandbox

### 8.1. Không đưa `file://` của thư mục private vào Intent

Một đường dẫn như `file:///data/user/0/com.example.delivery/files/proof.jpg` không giúp app nhận vượt qua quyền UID. Trên Android mới, chia sẻ `file://` cũng có thể bị chặn. Dùng **`content://` URI** và cấp quyền truy cập cụ thể.

Giả sử ảnh cần chia sẻ được lưu tại `filesDir/shared/proof-17.jpg`. Để cấu hình AndroidX `FileProvider`, khai báo trong Android manifest:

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

Và `res/xml/file_paths.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path name="shared_proof" path="shared/" />
</paths>
~~~

Chỉ phần `shared/` được ánh xạ theo mẫu này. **Không khai báo toàn bộ root private** nếu ứng dụng chỉ cần chia sẻ ảnh đã được người dùng chọn. Ứng dụng phải cài dependency FileProvider/AndroidX tương ứng và kiểm tra cấu hình sau khi merge manifest.

### 8.2. Kotlin: cấp quyền đọc tạm thời

~~~kotlin
import android.content.ClipData
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun shareProof(context: Context, photo: File) {
    // photo phải nằm trong filesDir/shared/ và đã được xác thực.
    val uri = FileProvider.getUriForFile(
        context,
        context.packageName + ".fileprovider",
        photo
    )

    val intent = Intent(Intent.ACTION_SEND).apply {
        type = "image/jpeg"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newUri(
            context.contentResolver, "Ảnh biên bản", uri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    context.startActivity(
        Intent.createChooser(intent, "Chia sẻ biên bản")
    )
}
~~~

**Ý nghĩa an toàn:**

1. App khác nhận URI tới **một tệp được chọn**, không được cấp quyền tùy ý trên `filesDir` hoặc database.
2. `FLAG_GRANT_READ_URI_PERMISSION` cấp quyền đọc trong phạm vi/thời hạn hệ thống quản lý; không dùng quyền ghi nếu bên nhận chỉ cần xem.
3. FileProvider có `android:exported="false"` vẫn hỗ trợ URI grant phù hợp, không mở công khai mọi file.
4. Người nhận có thể **sao chép** nội dung sau khi đã được cấp đọc. Thu hồi grant về sau không thu hồi được bản sao đó; vì vậy cần xác nhận chia sẻ dữ liệu nhạy cảm.
5. Nội dung ảnh/tên tệp/EXIF cần được kiểm tra trước khi đưa ra khỏi app.

Khi tự xây `ContentProvider`, phải xem kỹ `android:exported`, permission, xác thực caller, đường URI và kiểm tra phạm vi từng truy vấn; không tạo API “đọc tất cả đơn hàng” mà bất kỳ ứng dụng nào cũng truy cập được.

## 9. Quyền runtime, component export và sandbox không thay thế nhau

| Cơ chế | Kiểm soát gì? | Ví dụ |
| --- | --- | --- |
| **App sandbox / UID** | Truy cập trực tiếp tệp, tiến trình của app | App B không mở trực tiếp DB riêng của app A |
| **Manifest permission** | Tuyên bố app cần quyền cho một API | `INTERNET`, `CAMERA`, `ACCESS_FINE_LOCATION` |
| **Runtime permission** | Người dùng phê duyệt quyền nhạy cảm khi cần | Camera, vị trí, quyền media theo Android tương ứng |
| **Special app access** | Quyền đặc biệt có luồng/phạm vi riêng | Một số quyền quản lý thiết bị hoặc tệp rất rộng |
| **Component export** | Thành phần nào có thể được app khác gọi | Activity, Service, Receiver, Provider |
| **URI grant** | Quyền chỉ trên URI cụ thể | Tệp được chọn qua SAF hoặc ảnh do FileProvider cung cấp |
| **Server authorization** | Tài khoản được phép đọc/sửa dữ liệu backend nào | Nhân viên A không được đọc đơn của nhân viên B |

`INTERNET` là permission được khai báo trong manifest, **không phải prompt runtime giống CAMERA**. Quyền mạng không cho app đọc file riêng của ứng dụng khác. Ngược lại, ứng dụng có thể đọc/ghi `filesDir` của chính mình mà không cần xin quyền đọc media rộng.

### 9.1. Quyền thiết bị luôn có thể thay đổi

Người dùng có thể từ chối, thu hồi quyền hoặc chỉ cấp một phạm vi hạn chế tùy Android version. Một app được cấp quyền hôm qua không được phép dựa mãi vào biến `hasPermission = true` trong bộ nhớ. Khi quay lại từ Settings, chuyển nền hoặc chuẩn bị dùng camera/vị trí/media, cần đánh giá lại điều kiện thực tế và xử lý lỗi khi mở tài nguyên.

**Chưa cấp quyền** không đồng nghĩa **máy không có phần cứng**; **người dùng hủy chọn ảnh** cũng không phải lỗi hệ thống. UI nên đưa ra hướng phục hồi tương ứng.

### 9.2. Thành phần exported là bề mặt tấn công

Một Activity/Service/BroadcastReceiver/ContentProvider chỉ dành cho app nên tránh export không cần thiết. Với ứng dụng target Android 12/API 31 trở lên, component có intent filter thuộc phạm vi áp dụng cần khai báo rõ `android:exported`. Tuy nhiên đặt `exported="true"` không khiến một component an toàn: phải kiểm tra input từ Intent, danh tính/permission của caller khi phù hợp và authorization với bản ghi cần truy cập.

Sandbox không thay kiểm tra dữ liệu từ những điểm vào được phép: deep link, Intent, `ContentProvider` và URI đều có thể mang input không đáng tin.

## 10. Mã hóa dữ liệu, Direct Boot và khóa thiết bị

### 10.1. File private không tự là “dữ liệu đã mã hóa bằng ứng dụng”

`MODE_PRIVATE` giới hạn chế độ truy cập, không tự tạo khóa mã hóa riêng cho tệp. Thiết bị Android hiện đại có các cơ chế mã hóa hệ thống, nhưng ứng dụng có dữ liệu nhạy cảm vẫn cần **mô hình đe dọa và chính sách bảo vệ** riêng, bao gồm backup, tài khoản, log, thiết bị bị mất và chia sẻ dữ liệu.

Khi phải mã hóa dữ liệu ở tầng ứng dụng:

- Dùng Android Keystore và cơ chế mã hóa đáng tin cậy phù hợp yêu cầu, không hard-code khóa trong APK.
- Xem xét trạng thái khóa khi backup/restore hoặc thay thiết bị; dữ liệu mã hóa mà không có khóa hợp lệ có thể không khôi phục được.
- Không ghi token, ảnh, vị trí GPS, địa chỉ hay nội dung hồ sơ nguyên vẹn vào log/crash report.
- Xác định khi nào cần xóa dữ liệu lúc đăng xuất, thay tài khoản hoặc hết thời hạn giữ.
- Nếu dùng thư viện mã hóa, cần theo dõi khả năng tương thích SDK, migration và tình trạng bảo trì thực tế.

### 10.2. Credential-encrypted và device-encrypted data

Trên thiết bị Android dùng file-based encryption, dữ liệu có thể thuộc:

- **Credential-encrypted (CE) storage:** thông thường gắn với việc người dùng đã mở khóa; phù hợp cho phần lớn dữ liệu ứng dụng.
- **Device-encrypted (DE) storage:** có thể sẵn trong chế độ **Direct Boot** trước khi người dùng mở khóa, với chức năng và cấu hình phù hợp.

Nếu một thành phần cần Direct Boot, Android cung cấp API như `createDeviceProtectedStorageContext()` và các quy tắc `directBootAware` tương ứng. **Không chuyển hồ sơ nhân viên, token hay ảnh biên bản nhạy cảm sang DE chỉ để chạy trước lúc mở khóa**. Khi thiết bị mới khởi động, một số dữ liệu CE chưa sẵn và worker phải xử lý trạng thái này thay vì coi là database đã mất.

## 11. Backup, restore và dữ liệu khi gỡ cài đặt

**Dữ liệu lưu trong sandbox không đồng nghĩa “chắc chắn không được sao lưu”.** Hành vi backup/restore phụ thuộc phiên bản Android, cơ chế sao lưu, cấu hình như `android:allowBackup` và các quy tắc backup/data extraction. Sao lưu cloud và chuyển thiết bị có thể khác nhau theo chính sách hệ thống/nhà sản xuất. Cần kiểm thử hành vi thực của các môi trường mục tiêu.

Xây chính sách theo từng loại:

| Dữ liệu | Chính sách nên làm rõ |
| --- | --- |
| Cache và thumbnail | Có thể xóa/tạo lại, thường không cần backup |
| Token phiên đăng nhập | Không coi restore như còn phiên hợp lệ; xử lý khóa, hết hạn và loại trừ khi phù hợp |
| Bản nháp offline | Có được backup không, có cần người dùng biết khi gỡ app không? |
| Outbox chưa gửi | Cần tránh restore rồi gửi trùng, hoặc gỡ app mất biên bản chưa đồng bộ |
| Dữ liệu đã được server xác nhận | Sau restore phải đối chiếu lại quyền tài khoản và trạng thái server |
| Cấu hình thiết bị/khóa | Một số thông tin chỉ hợp lệ trên thiết bị nguồn, cần được khởi tạo lại |

Các tình huống khác nhau:

1. **Cập nhật app:** dữ liệu thường được giữ, nhưng migration schema/format phải an toàn.
2. **Xóa dữ liệu app:** dữ liệu private bị xóa, không thể giả định khôi phục từ cache.
3. **Gỡ và cài lại:** dữ liệu app-specific thường bị xóa; yêu cầu bền vững qua gỡ app phải có chiến lược riêng như server/backup và kiểm tra quyền.
4. **Restore sang thiết bị khác:** token/khóa có thể không còn hợp lệ; không được tự động tin state “Đã gửi” mà không có dữ liệu/ACK thẩm quyền.
5. **Đổi tài khoản trong cùng app:** Android không tự tách DB theo tài khoản nghiệp vụ; ứng dụng phải thực thi phân vùng/xóa/khóa truy cập phù hợp.

`noBackupFilesDir` được thiết kế để tránh Auto Backup cho dữ liệu trong đó, **không bảo vệ dữ liệu khỏi bị xóa lúc gỡ cài đặt**.

## 12. Offline, outbox và giới hạn vòng đời Android

Một ứng dụng giao hàng có thể hỗ trợ tạo biên bản khi mất kết nối. Cần phân biệt rõ:

- **Đã ghi vào DB/tệp trên máy:** ứng dụng sở hữu dữ liệu cục bộ.
- **Đã xếp hàng đợi đồng bộ:** outbox có bản ghi pending và operation ID.
- **Đang gửi:** worker đã bắt đầu thao tác mạng; việc này chưa chứng minh server đã nhận.
- **Đã xác nhận bởi server:** backend trả ACK đáng tin, được lưu lại trong repository.
- **Không chắc server đã nhận:** timeout có thể xảy ra sau khi server xử lý, do đó phải truy vấn hoặc retry an toàn với ID cũ.

~~~mermaid
flowchart TD
    U["Nhân viên tạo biên bản"] --> IMP["Nhập ảnh qua Picker/SAF hoặc Camera"]
    IMP --> CP["Copy dữ liệu cần giữ vào app-private files"]
    CP --> REPO["Repository"]
    REPO --> DB["Room: metadata + outbox"]
    DB --> V["UI: Đã lưu / Chờ đồng bộ"]
    DB --> W["WorkManager: công việc có thể hoãn"]
    W --> API["Backend"]
    API -->|ACK theo operation ID| DB
    DB -->|Quan sát kết quả| V
    REPO --> F["FileProvider nếu người dùng chủ động chia sẻ"]
~~~

**Quan trọng:** transaction trong Room/SQLite có thể bao phủ việc thêm bản ghi + outbox **trong cùng database**, nhưng không tự bảo đảm thao tác ghi **file ảnh** và database là một transaction nguyên tử chung. Cần quy trình staged write, kiểm tra tệp đã hoàn tất, commit metadata/outbox rồi dọn tệp mồ côi nếu lỗi hoặc process bị kết thúc. Không chuyển UI sang “Đã lưu” trước mốc bền vững mà sản phẩm định nghĩa.

WorkManager phù hợp với nhiều công việc nền có thể hoãn và lặp lại, nhưng **không bảo đảm chạy ngay đúng thời điểm**. Khi app mở lại hoặc máy có mạng, repository phải đọc trạng thái outbox để tiếp tục; không phụ thuộc một coroutine trong ViewModel còn tồn tại.

### Tại sao sandbox không tự bảo vệ dữ liệu giữa hai tài khoản?

Ứng dụng trên cùng Android user vẫn dùng một UID dù nhân viên đăng xuất tài khoản A và đăng nhập B. Nếu app chỉ dựa vào sandbox, người B có thể thấy cache/biên bản của A qua giao diện sai. Cần chính sách dữ liệu theo account, authorization server, trạng thái outbox khi đăng xuất và xóa/giữ dữ liệu theo quy trình.

## 13. Kiểm thử phạm vi truy cập trên Android thật

| Tình huống | Thao tác | Điều kiện đạt |
| --- | --- | --- |
| Private file | Lưu ghi chú rồi restart app | File vẫn đọc được, không cần quyền media rộng |
| Cache bị xóa | Xóa cache hoặc giả lập dọn cache | Không mất biên bản nghiệp vụ duy nhất |
| Storage đầy | Fake repository gây lỗi I/O hoặc kiểm thử thiết bị | Không báo đã lưu nếu ghi thất bại |
| App khác mở private DB | Dùng app thử không có quyền trên máy bình thường | Không đọc bằng đường dẫn private trực tiếp |
| Chọn một ảnh | Photo Picker rồi hủy chọn | Chỉ xử lý URI đã chọn; hủy không tính là lỗi |
| URI bị thu hồi/mất file | Chọn tài liệu rồi xóa/thu hồi quyền | Báo thiếu quyền/không tìm thấy, có cách chọn lại |
| SAF provider trên cloud offline | Chọn tài liệu, sau đó mất mạng | Xử lý lỗi stream, không giả định file local |
| Chia sẻ tệp | FileProvider cấp một URI ảnh cho app nhận | App nhận chỉ đọc được tài nguyên đã cấp |
| Partial media access | Android có trạng thái quyền media một phần | UI xử lý phạm vi được cấp, không lấy tệp ngoài quyền |
| Gỡ ứng dụng | Có bản ghi offline rồi gỡ/cài lại | Không cam kết tồn tại nếu không có backup/server |
| Cập nhật app | Di chuyển dữ liệu từ schema cũ | Migration bảo toàn bản ghi dự kiến |
| Backup/restore | Kiểm thử theo cấu hình và OS mục tiêu | Không restore secret sai chính sách, outbox không tạo trùng |
| Khóa máy/Direct Boot | Reboot, chưa unlock | Không coi dữ liệu CE chưa khả dụng là đã mất |
| Kill process khi pending | Lưu outbox, dừng app, mở lại | Pending còn và retry không làm trùng |
| Nhiều Android user/work profile | Cài app ở hai profile | Tách dữ liệu theo hồ sơ, không trộn bản ghi |
| Thu hồi quyền | Thu hồi camera/media trong Settings rồi trở lại | Kiểm tra lại, không dùng cờ quyền cũ |

Có thể xem dữ liệu ứng dụng trong quá trình debug bằng Android Studio Device Explorer hoặc lệnh `run-as` dành cho bản app **debuggable**, ví dụ:

~~~bash
adb shell run-as com.example.delivery ls files
~~~

`run-as` thường không cho thao tác như vậy với bản production không debuggable. Công cụ kiểm thử/debug đặc biệt không chứng minh ứng dụng khác bình thường có quyền đọc mọi tệp private.

Cần ghi rõ thiết bị, Android version, `targetSdk`, trạng thái user/profile, quyền media đã cấp và vòng đời app khi báo một lỗi. Một phép thử pass trên emulator không bảo đảm mọi camera, thẻ nhớ, provider cloud hay điều kiện chạy nền hoạt động giống thiết bị thật.

## 14. Bài tập thực hành: lưu và chia sẻ biên bản giao hàng

### Dữ kiện giả định

Một ứng dụng Android cho nhân viên giao nhận có bốn chức năng: xem danh sách đơn đã lưu, chọn/chụp ảnh biên bản, lưu offline và chủ động chia sẻ một ảnh cho bộ phận hỗ trợ. Mỗi biên bản có ID như `proof-17`; hệ thống dùng operation ID `op-17` ổn định cho việc gửi máy chủ và hỗ trợ chống gửi trùng. Ảnh và bản ghi **phải còn sau khi app bị hệ điều hành kết thúc**, nhưng không yêu cầu đọc toàn bộ thư viện ảnh.

Khi nhân viên nhấn “Lưu” trong lúc mất mạng, ứng dụng ghi biên bản vào kho private và xếp outbox. Máy chủ chỉ trả biên nhận `BB-204` sau khi nhận đúng biên bản. Một tình huống **độc lập** xảy ra khi người dùng thu hồi quyền media hoặc tài liệu được chọn không còn nữa.

### Yêu cầu bài làm

1. Chọn nơi lưu cho **metadata biên bản**, **tệp ảnh cần đồng bộ**, **thumbnail**, **outbox** và **tệp chia sẻ tạm**, giải thích vì sao chúng không nên cùng lưu một nơi.
2. Vẽ luồng nhập ảnh bằng Photo Picker; giải thích tại sao chỉ lưu URI vào database chưa chắc đủ cho đồng bộ nhiều ngày sau.
3. Viết kế hoạch đọc URI qua `ContentResolver`, giới hạn file lớn, kiểm tra dữ liệu, lưu private và xử lý provider báo lỗi.
4. Thiết kế `FileProvider` để chỉ cấp quyền đọc ảnh `proof-17` được chia sẻ, không cấp quyền đọc database và ảnh của các biên bản khác.
5. Phân biệt UI “Đã lưu trên thiết bị”, “Chờ đồng bộ”, “Đang gửi”, “Đã gửi theo biên nhận BB-204” và “Chưa gửi được”.
6. Mô tả điều gì phải xảy ra khi mất mạng, khi process bị kill, khi retry sau timeout chưa rõ server đã nhận hay chưa, và khi người dùng đổi tài khoản.
7. Lập ít nhất tám test: private access, Photo Picker cancel, URI revoked, storage full, FileProvider share, restart, outbox retry, backup/restore.

### Gợi ý tự đối chiếu

| Thành phần | Phương án phù hợp |
| --- | --- |
| Metadata và outbox | Room/SQLite trong vùng riêng với transaction và operation ID |
| Ảnh cần đồng bộ | Bản sao app-private được ghi theo quy trình an toàn |
| Thumbnail | Cache vì có thể sinh lại |
| Chọn ảnh | Photo Picker, không đòi quyền đọc toàn bộ thư viện |
| Nhập PDF | SAF qua `ACTION_OPEN_DOCUMENT` |
| Chia sẻ một ảnh | FileProvider + `content://` URI + quyền đọc tạm |
| Đồng bộ | Worker quan sát outbox; retry với `op-17`, đối chiếu ACK |
| Gỡ app/đổi tài khoản | Quy tắc dữ liệu và cảnh báo phù hợp; không giả định sandbox giải quyết chính sách nghiệp vụ |

Gợi ý nhằm kiểm tra cách chọn API và trách nhiệm dữ liệu, không thay thế kiểm thử trên thiết bị Android mục tiêu.

## 15. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| “Có storage permission thì đọc được mọi file.” | Scoped storage và sandbox vẫn có hiệu lực | Chọn API với phạm vi thích hợp, xin quyền tối thiểu |
| “External = thẻ SD công khai.” | External có thể là storage mô phỏng, có giới hạn theo OS | Dùng `Context` và API hệ thống, không suy theo tên |
| Đọc một `content://` URI như đường dẫn file | Provider có thể nằm ở cloud hoặc không có file path công khai | Đọc/ghi qua `ContentResolver` |
| Lưu URI picker rồi coi đã sở hữu ảnh | Grant/tệp nguồn có thể biến mất | Lưu bản sao private hoặc quản lý grant bền vững khi được phép |
| Để biên bản duy nhất trong cache | Cache có thể bị hệ thống dọn | Ghi bền vững vào files/database |
| Chia sẻ `file://` hoặc export toàn bộ provider | Đọc không được hoặc lộ dữ liệu vượt phạm vi | FileProvider và URI grant hẹp |
| Coi `MODE_PRIVATE` là mã hóa riêng | Chế độ truy cập không thay thế mã hóa | Áp dụng Keystore/mã hóa khi mô hình đe dọa đòi hỏi |
| Báo “Đã gửi” ngay sau lưu local | Server có thể chưa nhận | Hiển thị pending cho đến khi có ACK |
| Retry tạo ID mới khi timeout | Server có thể tạo biên bản trùng | Operation ID ổn định, đối chiếu và idempotency |
| Coi backup luôn hoạt động | Có chính sách/OS/quota/khóa khác nhau | Cấu hình và kiểm thử backup/restore |
| Tin sandbox tự tách dữ liệu theo account | Cùng app vẫn dùng chung UID/kho private | Kiểm soát account và quy tắc xóa/giữ dữ liệu |

## 16. Câu hỏi tự kiểm tra

1. Vì sao biết package name của một app không giúp app khác đọc được database private của nó?
2. `filesDir` khác `cacheDir` ở đặc tính nào quan trọng đối với dữ liệu offline?
3. Nếu chỉ cần người dùng chọn một ảnh, API nào thường phù hợp hơn xin quyền toàn bộ media?
4. URI do SAF trả về có phải luôn là absolute path của một tệp trên thiết bị không?
5. Vì sao quyền URI được giữ bền vững vẫn không bảo đảm tệp đọc được mãi?
6. Vì sao `FileProvider` với quyền đọc tạm thích hợp hơn gửi `file://` private?
7. Dữ liệu trong `filesDir` có chắc chắn được restore sau khi gỡ và cài lại không?
8. Nếu app lưu ảnh và metadata vào hai nơi, transaction database có tự bao phủ file ảnh không?
9. Khi người dùng chuyển từ tài khoản A sang B trong cùng app, Android có tự chia dữ liệu nghiệp vụ cho hai tài khoản không?
10. Khi lưu offline thành công nhưng chưa có ACK server, nên hiện trạng thái nào?

**Đáp án định hướng:** (1) ranh giới UID/sandbox; (2) cache có thể bị dọn, dữ liệu nghiệp vụ cần nơi bền vững hơn; (3) Photo Picker; (4) không, dùng ContentResolver; (5) quyền có thể bị thu hồi/tệp/provider thay đổi; (6) URI grant đúng tài nguyên, không lộ cả thư mục; (7) không thể khẳng định, cần server/backup policy; (8) không, phải xử lý giao dịch file+DB riêng; (9) không, app phải thiết kế; (10) đã lưu/chờ đồng bộ, không báo server success.

## 17. Checklist trước khi phát hành

- [ ] Mọi dữ liệu được phân loại theo chủ sở hữu, độ nhạy cảm, thời gian giữ, sao lưu và nhu cầu chia sẻ.
- [ ] Bản nháp, ảnh cần đồng bộ, DB và outbox không phụ thuộc `cacheDir` hay file tạm có thể mất.
- [ ] App chỉ xin quyền media/storage cần thiết; ưu tiên Photo Picker và SAF cho file do người dùng chọn.
- [ ] URI được xử lý bằng ContentResolver, giới hạn kích thước và kiểm tra lỗi/mất quyền khi dùng.
- [ ] FileProvider chỉ cho phép các đường dẫn chia sẻ xác định và cấp quyền đọc đúng phạm vi.
- [ ] Không export component/provider nội bộ nếu không cần; mọi input từ Intent/URI được kiểm tra.
- [ ] Dữ liệu nhạy cảm có quy tắc mã hóa, logging, backup, restore và xóa rõ ràng.
- [ ] Trạng thái tài khoản nghiệp vụ và phạm vi quyền backend được kiểm tra riêng, không dựa vào sandbox.
- [ ] Copy file, commit DB/outbox, retry và xóa file mồ côi có đường phục hồi khi app bị kết thúc.
- [ ] UI phân biệt đã lưu local, pending, đang gửi và ACK server; không báo thành công quá sớm.
- [ ] Kiểm thử nhiều Android version, các trạng thái permission/media, provider/cloud và thiết bị thật.
- [ ] Sao lưu, gỡ app, đăng xuất, work profile và restore không làm lộ hay trộn dữ liệu trái chính sách.
- [ ] Nếu phát triển song song iOS/đa nền tảng, thiết kế adapter riêng theo API sandbox, quyền và lifecycle của từng hệ điều hành.

**Kết luận:** sandbox Android giúp cách ly các ứng dụng theo UID, nhưng bản thân nó không quyết định dữ liệu nên lưu ở đâu hoặc chia sẻ với ai. Hãy chọn **app-private storage cho dữ liệu riêng, URI và picker cho lựa chọn của người dùng, FileProvider cho chia sẻ có kiểm soát, và repository/outbox bền vững cho offline**. Đây là cơ sở để ứng dụng đáng tin cậy khi phiên bản Android, quyền truy cập, kết nối và vòng đời thay đổi.

