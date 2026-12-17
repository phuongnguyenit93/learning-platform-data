# Giảm phạm vi truy cập bằng bộ chọn hoặc API hệ thống phù hợp

## 1. Bài toán: muốn một bức ảnh, có cần quyền đọc cả thư viện?

Nhân viên A sử dụng ứng dụng giao nhận **Delivery** để xác nhận đơn **73**. Sau khi giao hàng, A muốn **chọn một ảnh chứng từ** và **đính kèm một PDF**. Ứng dụng cũng có tùy chọn **chọn một liên hệ** để điền thông tin người nhận và **chia sẻ biên nhận** ra ứng dụng khác.

Một cách triển khai quá rộng là xin quyền đọc toàn bộ ảnh, toàn bộ tệp, danh bạ ngay khi mở ứng dụng. Cách đó tạo nhiều rủi ro: người dùng có thể từ chối vì nhu cầu không tương xứng, sản phẩm phải giữ thêm dữ liệu không cần thiết, các bản backup/log có thể vô tình chứa PII và ứng dụng phải xử lý hàng loạt trạng thái permission theo phiên bản hệ điều hành.

Một cách phù hợp hơn: khi A nhấn **“Chọn ảnh”**, mở **Photo Picker** của Android hoặc **PhotosPicker/PHPicker** của iOS; khi nhấn **“Chọn PDF”**, dùng bộ chọn tài liệu hệ thống; khi muốn liên hệ, mở **contact picker**; khi muốn chia sẻ, dùng **share sheet**. Ứng dụng chỉ nhận tài nguyên hoặc trường dữ liệu mà người dùng đã chọn, trong giới hạn API và cơ chế cấp quyền tương ứng.

**Không có bộ chọn hệ thống nào bảo đảm mọi quyền đều không cần xin.** Nếu ứng dụng phải chụp ảnh trực tiếp trong camera do chính ứng dụng điều khiển, quét QR liên tục, đọc vị trí hiện tại hay truy vấn toàn bộ thư viện ảnh, nhu cầu và permission có thể khác. Chủ đề này là **“Giảm phạm vi truy cập bằng bộ chọn hoặc API hệ thống phù hợp”**, thuộc chương **“Quyền và riêng tư”**, module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử, phát hành ứng dụng Android/iOS bằng SDK gốc, làm việc với vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng.

**Tình huống và số hiệu A/B, đơn 73/91 trong bài là dữ liệu học tập giả định**, không phải chính sách hay endpoint có thật của một sản phẩm cụ thể.

### Mục tiêu

Sau bài học, người học có thể:

1. Giải thích nguyên tắc **least privilege/data minimization** và giới hạn của quyền do bộ chọn hệ thống cấp.
2. Chọn đúng Android Photo Picker, Storage Access Framework (SAF), contact picker, Sharesheet và API Android khác tùy thao tác.
3. Chọn iOS PhotosPicker/PHPicker, document picker, CNContactPickerViewController, share sheet và phân biệt với Photos/Contacts authorization rộng.
4. Đọc dữ liệu được chọn bằng **URI, item provider hoặc URL bảo vệ**, không suy ra đường dẫn thật hoặc quyền vĩnh viễn.
5. Quyết định khi nào nên **copy/stage**, khi nào có thể giữ URI grant hoặc security-scoped bookmark cho tác vụ ngoại tuyến/nền.
6. Tổ chức UX, account scope, dữ liệu nhạy, log, retention và xử lý từ chối/hủy.
7. Thiết kế test cho Android/iOS, thay đổi cấp quyền, process death, provider cloud, file lớn và bảo vệ tài khoản A/B.

## 2. Least privilege: quyền được xin là một phần của thiết kế sản phẩm

**Least privilege** nghĩa là ứng dụng chỉ có quyền cần thiết, trong **phạm vi nhỏ nhất và thời gian ngắn nhất**, để thực hiện thao tác mà người dùng thực sự yêu cầu. **Data minimization** là chỉ nhận, xử lý, giữ và chia sẻ lượng dữ liệu cần thiết; không chỉ là giảm số dialog xin permission.

| Nhu cầu | Quyền/khả năng rộng dễ bị xin quá mức | Hướng hẹp hơn |
| --- | --- | --- |
| Đính một ảnh từ thư viện | Truy cập đọc hàng loạt ảnh/video | Photo Picker cho ảnh người dùng chọn |
| Chọn một PDF hợp đồng | Truy cập rộng shared storage | SAF `ACTION_OPEN_DOCUMENT` hoặc iOS document picker |
| Chọn người nhận từ danh bạ | Đọc toàn bộ contacts | Contact picker trả một liên hệ đã chọn |
| Chia sẻ một biên nhận ra ứng dụng khác | Đòi quyền đọc bộ nhớ của app nhận | Android Sharesheet/iOS share sheet với đúng item |
| Nhập địa chỉ giao hàng | Đòi quyền vị trí chính xác ngay | Cho nhập địa chỉ/thả ghim hoặc chỉ xin vị trí khi user chọn |
| Đăng nhập | Thu trực tiếp mật khẩu và lưu trong app | System browser/auth session, passkeys/credential API phù hợp |
| Xem nội dung file do user cung cấp | Quét toàn bộ thư mục | Bộ chọn theo MIME/content type |
| Lưu một file vào vị trí user chỉ định | Xin quyền quản lý toàn bộ file | System create/save document flow |
| Camera quét mã liên tục | Dùng picker ảnh thay cho video live | Camera permission theo thời điểm cần; có fallback phù hợp |

**Giảm quyền chưa đủ nếu sản phẩm vẫn thu thập thừa.** Ví dụ picker trả ảnh EXIF có tọa độ hoặc một vCard có nhiều trường; repository vẫn phải kiểm soát trường nào được lấy, lưu và gửi server. Với ảnh chứng từ, nếu không cần vị trí GPS, nên loại bỏ metadata không cần thiết theo chính sách và khả năng xử lý nội dung.

### 2.1. Phân biệt bốn lớp “được phép”

1. **User intent:** người dùng chủ động bấm “Chọn PDF”.
2. **OS capability:** hệ điều hành cho app một URI/URL/item provider truy cập đúng tài nguyên.
3. **App policy:** tệp có hợp lệ với đơn 73, account A, loại MIME, size, retention không?
4. **Backend authorization:** token A có quyền upload chứng từ cho đơn 73 và server chấp nhận payload không?

Một picker có thể giải quyết **lớp 1–2**, nhưng **không** tự giải quyết lớp 3–4. Không thể chứng minh quyền server chỉ vì file đã được chọn thành công.

## 3. Quy trình quyết định: từ hành động hẹp đến runtime permission

~~~mermaid
flowchart TD
    N["User cần thao tác với dữ liệu thiết bị"] --> ONE{"Chỉ cần một/vài mục do user chọn?"}
    ONE -->|Có| PICK{"Có system picker/intent/API phù hợp?"}
    PICK -->|Có| OS["Gọi bộ chọn hoặc hệ thống thực hiện tác vụ"]
    PICK -->|Không| PERM["Thiết kế quyền tối thiểu theo OS"]
    ONE -->|Không| NEED{"Thật sự cần truy cập hàng loạt/liên tục?"}
    NEED -->|Không| REDESIGN["Thiết kế lại luồng để user chọn cụ thể"]
    NEED -->|Có| PERM
    OS --> USE["Đọc đúng tài nguyên/trường được cấp"]
    PERM --> PROMPT["Giải thích tại thời điểm cần + OS permission"]
    PROMPT --> USE
    USE --> VAL["Validate MIME/size/owner và yêu cầu server"]
    VAL --> RET["Giữ tối thiểu, cleanup theo retention"]
~~~

**Câu hỏi thiết kế** cần trả lời trước khi xin một quyền:

- Vì sao màn hình cần dữ liệu này ngay lúc này?
- Có thể để người dùng chọn mục cụ thể thay vì quét toàn bộ không?
- Cần đọc **một lần** hay cần đọc lại **sau process death/background**?
- Có cần giữ bản sao, hay có thể xử lý/truyền rồi xóa?
- Nếu user **Cancel** picker hoặc không cấp quyền, luồng chính còn hoạt động được không?
- Dữ liệu có thuộc tài khoản nào, có thể hiện ở màn hình khóa, notification hoặc log không?
- Có đường rút lại quyền, xóa tệp đã lưu và xử lý dữ liệu trên server không?

### 3.1. Cấp quyền tạm thời khác quyền tồn tại lâu dài

| Khả năng | Thường có ý nghĩa gì? | Không có nghĩa gì? |
| --- | --- | --- |
| URI grant từ một Android picker | App được đọc đúng URI theo thời hạn/cơ chế cấp | Toàn bộ thư viện/file system được mở |
| Persistable URI grant từ SAF khi được hỗ trợ | App có thể giữ quyền truy cập URI qua một số vòng đời | File luôn tồn tại, provider luôn online |
| iOS item provider của PhotosPicker | App nhận nội dung do user chọn | App có quyền liệt kê toàn bộ Photo Library |
| iOS security-scoped URL | App được truy cập tài nguyên đã chọn khi scope hợp lệ | Quyền không bao giờ bị thu hồi |
| Bản sao nằm trong sandbox app | App có thể đọc bản sao theo policy | Backend cho phép upload/hiển thị vô hạn |
| Full-library permission | Có quyền OS rộng hơn theo trạng thái được cấp | Được phép thu thập mọi ảnh cho mục đích khác |

Permission của OS không thay **minimization, consent/notice, retention** và authorization phía server.

## 4. Android Photo Picker: người dùng chọn ảnh/video cần dùng

Đối với trường hợp **chỉ chọn một hoặc vài ảnh/video**, Android Photo Picker thường phù hợp hơn yêu cầu quyền đọc toàn bộ media library. Jetpack Activity Result API cung cấp `ActivityResultContracts.PickVisualMedia` và `PickMultipleVisualMedia`, giảm code xử lý Intent/provider và có chiến lược fallback tùy khả năng hệ thống/thư viện.

- App yêu cầu **loại media** cần thiết: chỉ ảnh, chỉ video hoặc cả hai; không cần mặc định xin cả thư viện.
- Hệ điều hành/AndroidX cung cấp trải nghiệm chọn theo platform, không phải app được quyền tự duyệt mọi ảnh.
- Khi Photo Picker không khả dụng, đường AndroidX fallback có thể dùng bộ chọn tài liệu khác theo phiên bản thư viện/thiết bị. **Ngữ nghĩa quyền và khả năng giữ grant của fallback cần được test**, không được đoán chỉ từ giao diện.
- Không dùng `READ_MEDIA_IMAGES`/`READ_MEDIA_VIDEO` cho một thao tác chọn ảnh đơn lẻ nếu picker đáp ứng nhu cầu.
- Nếu tạo UI gallery riêng với đọc shared media, quyền Android 13+ và cơ chế **Selected Photos Access** trên Android 14+ có các trạng thái khác nhau; không giả định quyền rộng luôn là lựa chọn duy nhất.
- Khi chọn một ảnh, người dùng có thể **hủy**: callback trả `null` và không được tạo chứng từ “rỗng”.

### 4.1. Kotlin: Activity Result contract để chọn một ảnh

~~~kotlin
import android.net.Uri
import androidx.activity.ComponentActivity
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

class ProofActivity : ComponentActivity() {
    private val pickProofPhoto = registerForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { selectedUri: Uri? ->
        if (selectedUri == null) {
            // User hủy: giữ nguyên draft/outbox hiện tại.
            return@registerForActivityResult
        }
        // Đưa URI vào ViewModel/use case để validate + stage.
        // Không upload ngay trên main thread hoặc tin uri.path.
        onProofUriSelected(selectedUri)
    }

    private fun onProofUriSelected(uri: Uri) {
        // Phác thảo: thực hiện import/validation qua repository.
    }

    fun openProofPicker() {
        pickProofPhoto.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }
}
~~~

**Lưu ý:** ví dụ triển khai contract và callback, nhưng bỏ qua permission/file storage/backend. App thực cần đăng ký launcher **ổn định theo lifecycle**; không register lại mỗi lần Composable được recomposed. Trong Compose, `rememberLauncherForActivityResult` là đường API phù hợp để giữ launcher qua recomposition khi được dùng đúng vị trí.

### 4.2. Chỉ nhận media cần thiết

Với chứng từ ảnh, dùng `ImageOnly` thay vì `ImageAndVideo` nếu video không có trong yêu cầu. Khi hỗ trợ chọn nhiều ảnh, đặt số lượng tối đa theo UX/back-end contract; không coi số lượng request là giới hạn kích thước tổng. Mỗi URI vẫn cần validate, stage và cleanup độc lập, tránh giữ tất cả ảnh decoded vào RAM.

### 4.3. Không đồng nhất Photo Picker với media permission

Khi dùng Photo Picker, người dùng **chọn chính xác item**. Khi dùng permission đọc thư viện, app có khả năng **truy vấn bộ media** theo quyền đang cấp (toàn bộ hoặc selected-only tùy OS). Kiểm thử và thông điệp privacy phải phân biệt hai mô hình. Không diễn giải một URI được picker trả về là “người dùng đã cấp quyền truy cập ảnh vô thời hạn”.

## 5. Android: đọc content URI qua ContentResolver, không qua File(uri.path)

Một kết quả từ Photo Picker/SAF thường có dạng `content://...`. `uri.path` là đường dẫn logic của content provider, **không** là file path có thể mở bằng `java.io.File`. Nội dung có thể nằm trong kho ảnh hệ thống, cloud provider, ổ đĩa ảo hoặc storage có quyền hạn riêng.

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.io.FileNotFoundException

fun copyChosenUriIntoAppStorage(
    resolver: ContentResolver,
    uri: Uri,
    target: File
): Long {
    val input = resolver.openInputStream(uri)
        ?: throw FileNotFoundException("Provider không trả stream")

    var copied = 0L
    input.use { source ->
        target.outputStream().buffered().use { output ->
            val buffer = ByteArray(64 * 1024)
            while (true) {
                val count = source.read(buffer)
                if (count < 0) break
                if (count == 0) continue
                output.write(buffer, 0, count)
                copied += count
            }
        }
    }
    return copied
}
~~~

Đây là hàm **copy minh họa** để đọc qua `ContentResolver` mà không giữ cả file trong RAM. **Chưa phải importer production**: phải chọn target dưới thư mục app-private do app sinh, giới hạn số byte, kiểm tra size/MIME/chữ ký file nếu cần, đủ dung lượng, close/cleanup khi exception, stage vào file tạm rồi commit đổi tên/DB reference theo policy. Không dùng raw filename hoặc `uri.path` để xây đường dẫn đích.

### 5.1. MIME, metadata và provider cloud

- `ContentResolver.getType(uri)` có thể trả MIME hoặc `null`, không chứng minh file thực sự đúng loại.
- `OpenableColumns.DISPLAY_NAME` và `SIZE` có thể không có hoặc không đáng tin; file từ cloud có thể chỉ tải byte khi stream được mở.
- `InputStream` có thể chậm, fail giữa chừng hoặc không seek được. Không được `readBytes()` toàn bộ video/ảnh lớn để xử lý.
- Kết quả của picker không đồng nghĩa app được phép chỉnh sửa/xóa tệp gốc. Hạn chế hành vi theo grant.
- Nếu upload cần đọc nhiều lần sau reboot, cân nhắc **copy/stage** bản đã chọn và bảo vệ nó theo account, thay vì dựa vào provider/cloud luôn sẵn sàng.

### 5.2. Không tin tên hoặc loại file từ người chọn

Một URI có tên `proof.jpg` nhưng nội dung không phải ảnh. Nếu backend chỉ cho phép JPEG/PNG, ứng dụng có thể xác minh magic bytes, decode có giới hạn và từ chối file quá lớn; backend cũng phải kiểm tra độc lập. Filename từ provider không được nối thẳng vào directory path vì rủi ro traversal/overwrite.

## 6. Android Storage Access Framework: OpenDocument, GetContent và CreateDocument

Photo Picker là đường tốt cho ảnh/video. Với **PDF, tài liệu hoặc file loại khác**, Storage Access Framework và Activity Result contracts thích hợp hơn quyền đọc toàn bộ shared storage.

| Contract / Intent | Use case | Quyền và persistence cần chú ý |
| --- | --- | --- |
| `ActivityResultContracts.GetContent` / `ACTION_GET_CONTENT` | User chọn một dữ liệu để import/đọc ngắn hạn | Không tự giả định persistable grant |
| `ActivityResultContracts.OpenDocument` / `ACTION_OPEN_DOCUMENT` | User chọn tài liệu có thể cần truy cập lại | SAF thường hỗ trợ persist grant theo flags và provider |
| `OpenMultipleDocuments` | Chọn nhiều tài liệu loại cho phép | Mỗi URI cần xử lý riêng; số file/size policy |
| `CreateDocument` / `ACTION_CREATE_DOCUMENT` | User chọn nơi tạo/xuất một file | App ghi đúng URI được cấp, không xin quản lý toàn bộ disk |
| `OpenDocumentTree` / `ACTION_OPEN_DOCUMENT_TREE` | App thật sự cần làm việc với **một thư mục** | Quyền cây rộng hơn file đơn; tránh dùng nếu chỉ cần PDF |

**Quy tắc giảm quyền:** để chọn **một PDF**, dùng `OpenDocument(arrayOf("application/pdf"))` thay vì `OpenDocumentTree`. Chỉ xin một cây thư mục nếu tính năng đúng là quản lý tệp trong thư mục do user chọn; giải thích phạm vi lớn hơn.

### 6.1. Kotlin: chọn một PDF và thử giữ URI grant đúng khả năng

~~~kotlin
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class PdfImportActivity : ComponentActivity() {
    private val pickPdf = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri == null) return@registerForActivityResult

        // ACTION_OPEN_DOCUMENT có thể cung cấp quyền persist.
        // Đây là lựa chọn nếu thực sự cần đọc lại lâu dài.
        try {
            contentResolver.takePersistableUriPermission(
                uri,
                Intent.FLAG_GRANT_READ_URI_PERMISSION
            )
        } catch (e: SecurityException) {
            // Có thể provider/đường fallback không cho persist.
            // Không đánh dấu "đã giữ quyền" giả; ưu tiên copy
            // vào staging app-private hoặc báo cần chọn lại.
        }

        onPdfUriSelected(uri)
    }

    private fun onPdfUriSelected(uri: Uri) {
        // Validate + copy file qua ContentResolver trong IO.
        // Ràng buộc proof/order và account đang có quyền.
    }

    fun importPdf() {
        pickPdf.launch(arrayOf("application/pdf"))
    }
}
~~~

**Chỉ gọi `takePersistableUriPermission` khi kết quả/grant thực sự hỗ trợ và app cần giữ quyền.** Contract/intent/provider/version ảnh hưởng khả năng giữ quyền; đừng coi việc có URI tự động bảo đảm đã có persistable grant. Ví dụ `OpenDocument` là đường thường dùng cho long-term access; trong production có thể kiểm tra `Intent.flags` với API cung cấp Intent trực tiếp, xử lý lỗi và kiểm chứng sau restart.

### 6.2. Persist grant không bảo đảm tệp tồn tại

Ngay cả khi URI grant được giữ qua restart:

- User có thể chuyển, đổi tên hoặc xóa tài liệu.
- Provider cloud có thể offline hoặc yêu cầu đăng nhập lại.
- User có thể thu hồi quyền hoặc file không còn trong phạm vi được cấp.
- Cấp quyền đọc **không** mặc định cấp quyền ghi.
- URI không thể xem là một file system path ổn định tương đương file trong app sandbox.
- Khi không còn cần URI, app nên có chính sách **release** quyền đã persist và dọn local mapping theo retention.

Với một ảnh chứng từ quan trọng cần upload offline sau nhiều giờ, **stage thành file app-private có hash** thường dễ xác minh hơn phụ thuộc provider ngoài.

## 7. Android: chọn một liên hệ thay vì đọc cả danh bạ

Nếu ứng dụng chỉ cần người dùng **chọn một người nhận**, có thể dùng contact picker qua `ActivityResultContracts.PickContact`/`ACTION_PICK` thay vì xin `READ_CONTACTS` để đọc toàn bộ danh bạ.

~~~kotlin
import android.net.Uri
import android.provider.ContactsContract
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class RecipientActivity : ComponentActivity() {
    private val chooseContact = registerForActivityResult(
        ActivityResultContracts.PickContact()
    ) { contactUri: Uri? ->
        if (contactUri == null) return@registerForActivityResult

        val name = contentResolver.query(
            contactUri,
            arrayOf(ContactsContract.Contacts.DISPLAY_NAME_PRIMARY),
            null,
            null,
            null
        )?.use { cursor ->
            if (cursor.moveToFirst()) cursor.getString(0)
            else null
        }

        // Chỉ dùng tên nếu thật sự cần; không tự đọc toàn bộ
        // contacts hoặc đưa URI vào token/job của account khác.
        onRecipientSelected(name)
    }

    private fun onRecipientSelected(name: String?) {
        // Cần lựa chọn/validation theo nghiệp vụ.
    }

    fun openContactPicker() {
        chooseContact.launch(null)
    }
}
~~~

**Giới hạn:** URI kết quả cấp quyền truy cập hẹp tùy picker/provider; không tự ý dùng `ContactsContract.Contacts.CONTENT_URI` để đọc hàng loạt. Nếu cần chính xác một **số điện thoại**, có thể thiết kế picker cho bản ghi `CommonDataKinds.Phone` thay vì chỉ lấy display name; cần test contract trên các provider và xử lý liên hệ không có số. **Không đồng nghĩa** user chọn liên hệ là đã đồng ý upload toàn bộ vCard/danh bạ lên server.

### 7.1. Giới hạn trường và xử lý quyền

- Chỉ đọc tên/số do workflow yêu cầu; không lưu email, địa chỉ, ngày sinh nếu không cần.
- URI có thể không còn truy cập được sau lifecycle/restart; chỉ lưu thông tin đã được người dùng đồng ý nếu nghiệp vụ cần.
- Nếu không chọn ai, cho nhập thủ công tên/số; không chặn toàn app vì contact picker bị hủy.
- Server và app vẫn phải xác định quyền tài khoản A đối với đơn 73; thông tin từ danh bạ không phải xác minh danh tính người nhận.

## 8. Android Sharesheet: gửi đúng nội dung được chọn, không mở quyền file rộng

Nếu A muốn gửi biên nhận PDF qua một ứng dụng khác, Android `Intent.ACTION_SEND` + `Intent.createChooser` hoặc Sharesheet có thể chuyển **một URI được cấp quyền đọc tạm thời**. Không cần cấp quyền đọc toàn bộ thư mục xuất cho ứng dụng nhận.

~~~kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri

fun shareProofPdf(context: Context, contentUri: Uri) {
    val intent = Intent(Intent.ACTION_SEND).apply {
        type = "application/pdf"
        putExtra(Intent.EXTRA_STREAM, contentUri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        // ClipData tương ứng có thể cần cho compatibility.
    }
    context.startActivity(
        Intent.createChooser(intent, "Chia sẻ biên nhận")
    )
}
~~~

**Điều kiện:** `contentUri` phải là URI mà app thực sự có quyền cung cấp; đối với file app-private thường cần **FileProvider** đã khai báo với các đường dẫn **giới hạn hẹp** và cấp URI grant phù hợp. Không dùng `file://` public path hay `Uri.fromFile` để chia sẻ tệp nội bộ với app khác.

**Ranh giới riêng tư:** người dùng có thể cố ý chia sẻ PDF ra một ứng dụng không do Delivery kiểm soát. Trước share, nên cho biết file nào/đơn nào đang chia sẻ; chỉ chia sẻ nội dung được chọn, không đính kèm lịch sử tất cả đơn hoặc token vào intent extras. Sau khi dữ liệu đến ứng dụng nhận, Delivery **không thể tự bảo đảm** ứng dụng khác tuân retention của mình.

## 9. Khi Android vẫn cần runtime permission thay cho picker

Một số chức năng không thể giải quyết chỉ bằng bộ chọn nội dung: quét QR bằng camera live, ghi âm, dùng vị trí hiện tại, kết nối thiết bị gần hoặc hiển thị notification trên những Android version yêu cầu quyền. Hướng đúng không phải “tránh mọi permission bằng mọi giá”, mà là **xin đúng quyền cho tác vụ không có cơ chế ủy quyền hẹp thay thế**.

| Tính năng | Lựa chọn hạn chế phạm vi | Khi nào phải cân nhắc permission |
| --- | --- | --- |
| Chọn ảnh sẵn có | Photo Picker | Khi app có yêu cầu hợp lệ cần duyệt/media access rộng hơn |
| Chụp ảnh bằng app Camera ngoài | System capture intent/contract với URI output phù hợp | Cần xét khai báo CAMERA và điều kiện OS; đừng hứa luôn không cần permission |
| Quét QR liên tục trong app | Không thể thay hoàn toàn bằng chọn ảnh | CAMERA runtime khi mở tính năng |
| Điền địa chỉ | Nhập tay/thả ghim hoặc lựa chọn địa điểm từ provider | ACCESS_COARSE/FINE_LOCATION nếu cần vị trí thiết bị |
| Chọn một người nhận | Contact picker | READ_CONTACTS nếu có tính năng thật sự truy vấn toàn bộ danh bạ |
| Chọn một PDF | SAF OpenDocument | Không cần all-files access chỉ vì PDF |
| Thông báo đơn giao hàng | Cấu hình opt-in nội bộ | Android 13+ `POST_NOTIFICATIONS` theo quy định/platform exemptions |
| Lưu một file | SAF CreateDocument | Quyền quản lý file rộng chỉ cho use case đặc biệt được phép |

**Điểm quan trọng về camera:** nếu ứng dụng khai báo `android.permission.CAMERA` thì việc khởi chạy hệ thống chụp ảnh cũng có điều kiện permission trên những phiên bản Android; đừng coi dùng Intent là cách lách permission mà không kiểm thử manifest/API. Nếu app tự điều khiển camera qua CameraX/Camera2, xin quyền Camera tại thời điểm mở tính năng với rationale đúng.

### 9.1. Android Selected Photos Access và quyền theo phiên bản

Android 13+ có `READ_MEDIA_IMAGES`/`READ_MEDIA_VIDEO` cho việc truy cập media theo quyền; Android 14+ hỗ trợ **Selected Photos Access** trong các tình huống tự triển khai gallery và target SDK liên quan. Khi ứng dụng dùng picker chuẩn, không nên tự thêm các quyền này chỉ để nhận một ảnh. Nếu cần custom gallery, test ít nhất ba trạng thái: không có quyền, chỉ các ảnh được chọn, toàn thư viện; và khi user thay đổi selection trong Settings.

**Tránh công thức dựa riêng vào targetSdk:** hành vi permission còn phụ thuộc phiên bản OS, thư viện AndroidX, thiết kế picker và đường fallback. Kiểm tra hướng dẫn platform hiện hành lúc tích hợp và ghi API/targetSdk trong báo cáo test.

## 10. iOS PhotosPicker/PHPicker: lựa chọn ảnh mà không yêu cầu toàn thư viện

Trên iOS/iPadOS, **PhotosPicker** (SwiftUI) và **PHPickerViewController** (PhotosUI) cho phép user chọn ảnh/video bằng giao diện hệ thống. Với đường chọn media được thiết kế phù hợp, app được cung cấp **nội dung những item đã chọn** thông qua item provider/Transferable, không có quyền tự liệt kê mọi ảnh trong Photo Library chỉ vì dùng picker.

Điều này khác với **PhotoKit `PHPhotoLibrary` authorization**, vốn cần khi app truy cập thư viện ảnh qua API đọc/quản lý asset với mức quyền cụ thể. iOS cũng có **Limited Photos Library** khi user cấp quyền giới hạn trong luồng PhotoKit. Đừng xin full library permission trước khi mở PhotosPicker nếu sản phẩm chỉ cần user chọn một ảnh.

### 10.1. SwiftUI: chọn một ảnh qua PhotosPicker

~~~swift
import SwiftUI
import PhotosUI

struct ProofPickerView: View {
    @State private var selectedItem: PhotosPickerItem?
    @State private var status = "Chưa chọn ảnh"

    var body: some View {
        VStack {
            PhotosPicker(
                "Chọn ảnh chứng từ",
                selection: $selectedItem,
                matching: .images
            )

            Text(status)
                .accessibilityLabel(status)
        }
        .task(id: selectedItem) {
            guard let item = selectedItem else { return }
            do {
                // Minh họa cho ảnh nhỏ; file lớn cần cơ chế
                // truyền file/Transferable có giới hạn RAM.
                guard let bytes = try await item.loadTransferable(
                    type: Data.self
                ) else {
                    status = "Không đọc được ảnh đã chọn"
                    return
                }

                status = "Đã nhận ảnh: \(bytes.count) byte"
                // Production: validate, stage vào sandbox;
                // không log/đưa dữ liệu ảnh vào SwiftUI state.
            } catch {
                status = "Không thể nhập ảnh"
            }
        }
    }
}
~~~

**Giới hạn:** ví dụ sử dụng `Data` vì ngắn và dễ hiểu; **không dùng nó cho ảnh/video lớn không giới hạn**. Dùng Transferable/file-based import hoặc adapter có kiểm soát kích thước, đọc và xử lý ngoài UI main actor theo khả năng API; lưu vào staging app-private và cleanup khi lỗi. Với iOS deployment target cần kiểm tra PhotosPicker availability (SwiftUI PhotosPicker là API iOS 16+), không áp dụng code này nguyên xi cho mọi iOS cũ.

### 10.2. Người dùng hủy hoặc chọn lại

- Không có `selectedItem`: không tạo ảnh chứng từ giả, giữ bản nháp hợp lệ trước đó theo UX.
- User đổi lựa chọn nhanh: tác vụ import cũ có thể hoàn tất sau tác vụ mới. Kiểm tra **selection generation/identity** trước khi cập nhật preview/DB.
- Quyền của PhotosPicker không có nghĩa được xóa hay sửa ảnh gốc trong thư viện.
- Nếu app cần giữ ảnh để upload nền, **copy/stage** vào sandbox; không trông cậy item provider còn khả dụng sau app restart.
- EXIF và thông tin nhận diện cần được minimization theo business requirement; không tự đính kèm metadata địa điểm.

## 11. UIKit PHPickerViewController và vòng đời file tạm

UIKit có thể dùng `PHPickerViewController`; completion trả danh sách `PHPickerResult` với `NSItemProvider`. Đối với file, `loadFileRepresentation(forTypeIdentifier:completionHandler:)` có thể cung cấp **URL tạm trong thời gian callback**, nên nếu cần dùng sau đó phải **copy file trong callback** trước khi file tạm bị dọn.

~~~swift
import Foundation
import PhotosUI
import UniformTypeIdentifiers
import UIKit

final class ProofPickerCoordinator: NSObject,
    PHPickerViewControllerDelegate {

    var onStagedFile: ((URL) -> Void)?
    var onError: ((Error) -> Void)?

    func presentPicker(from controller: UIViewController) {
        var config = PHPickerConfiguration(
            photoLibrary: .shared()
        )
        config.filter = .images
        config.selectionLimit = 1

        let picker = PHPickerViewController(
            configuration: config
        )
        picker.delegate = self
        controller.present(picker, animated: true)
    }

    func picker(
        _ picker: PHPickerViewController,
        didFinishPicking results: [PHPickerResult]
    ) {
        picker.dismiss(animated: true)
        guard let provider = results.first?.itemProvider else {
            return // User cancelled.
        }

        provider.loadFileRepresentation(
            forTypeIdentifier: UTType.image.identifier
        ) { [weak self] temporaryURL, error in
            if let error {
                self?.onError?(error)
                return
            }
            guard let temporaryURL else { return }

            do {
                let dir = FileManager.default.urls(
                    for: .applicationSupportDirectory,
                    in: .userDomainMask
                )[0]
                let target = dir.appendingPathComponent(
                    UUID().uuidString + ".incoming"
                )
                // Copy khi temporaryURL còn tồn tại.
                try FileManager.default.copyItem(
                    at: temporaryURL,
                    to: target
                )
                self?.onStagedFile?(target)
            } catch {
                self?.onError?(error)
            }
        }
    }
}
~~~

**Đây là adapter minh họa**: cần kiểm tra actual provider UTI support, isolate concurrency/UI callbacks, bảo đảm không ghi đè file tồn tại, giới hạn byte, xử lý lỗi/dọn file staged, kiểm tra tính hợp lệ của nội dung và commit reference vào DB theo account. Closure `onStagedFile`/`onError` có thể được gọi từ background queue: **đưa thao tác UI về MainActor/main thread** trong integration; không sửa trực tiếp SwiftUI `@State` từ callback không xác định.

### 11.1. PHPicker không là PhotoKit toàn quyền

Đừng tự gọi `PHPhotoLibrary.requestAuthorization` để mở một `PHPicker` lựa chọn ảnh đơn lẻ. Nếu app có tính năng chỉnh sửa nhiều asset, quét mọi ảnh hoặc truy vấn album, đó là một nhu cầu khác, cần permission phù hợp và giải thích rõ. Khi user chỉ muốn một chứng từ, picker tránh được yêu cầu full library không tương xứng.

## 12. iOS document picker: mở đúng PDF thay vì cả kho tệp

iOS `UIDocumentPickerViewController` cho phép người dùng chọn tài liệu từ Files hoặc document provider. Tùy chế độ, app nhận **bản sao** hoặc **URL có quyền truy cập theo security scope**; không thể coi mọi URL từ Files là path nội bộ được đọc vô hạn.

- `forOpeningContentTypes` giới hạn content type (ví dụ `UTType.pdf`), không mặc định chọn mọi loại.
- `asCopy: true` (nếu phù hợp) yêu cầu đường import qua bản sao do hệ thống cấp; app vẫn phải stage, xác minh và lưu bền vững theo chính sách.
- `asCopy: false` thường trả URL của tài liệu gốc cần quyền/security scope khi truy cập ngoài sandbox; access phải được quản lý đúng.
- Với tài liệu bên ngoài, provider có thể offline, user thu hồi quyền hoặc file bị thay thế.
- Bộ chọn phù hợp hơn việc tự duyệt mọi thư mục người dùng.

### 12.1. Swift: khởi tạo bộ chọn PDF

~~~swift
import UniformTypeIdentifiers
import UIKit

func presentPdfDocumentPicker(
    from controller: UIViewController,
    delegate: UIDocumentPickerDelegate
) {
    let picker = UIDocumentPickerViewController(
        forOpeningContentTypes: [UTType.pdf],
        asCopy: true
    )
    picker.allowsMultipleSelection = false
    picker.delegate = delegate
    controller.present(picker, animated: true)
}
~~~

Mã chỉ tạo giao diện picker. `UIDocumentPickerDelegate` phải xử lý user Cancel và URL chọn được, verify/retain bản sao theo policy. Đừng giữ reference tới URL tạm mà không xác định file có còn tồn tại sau app restart.

### 12.2. Security-scoped access và bookmark

Khi nhận một URL bên ngoài sandbox từ chế độ **open in place**, có thể cần:

~~~swift
import Foundation

func readSecurityScopedDocument<T>(
    url: URL,
    operation: (URL) throws -> T
) throws -> T {
    let accessGranted = url.startAccessingSecurityScopedResource()
    defer {
        if accessGranted {
            url.stopAccessingSecurityScopedResource()
        }
    }
    // Nếu URL thuộc bên ngoài sandbox và access cần thiết
    // nhưng không được cấp, integration phải trả lỗi an toàn.
    return try operation(url)
}
~~~

**Không hiểu sai ví dụ:** `startAccessingSecurityScopedResource()` có thể trả false với URL không cần scope hoặc khi không được phép; một helper production phải biết **nguồn URL và yêu cầu truy cập**, không coi mọi false đều thành công hay thất bại. Nếu truy cập security-scoped URL ngoài sandbox mà không có quyền hợp lệ, không thử bỏ qua OS. Với file provider, dùng file coordination nếu API/workflow cần; khi cần đọc lại lâu dài, cân nhắc tạo **security-scoped bookmark** đúng khả năng API, lưu cẩn trọng và xử lý bookmark bị stale. Trong nhiều use case upload nền, **copy vào sandbox** an toàn/dễ quản lý hơn giữ quyền provider ngoài.

## 13. iOS CNContactPicker và UIActivityViewController

### 13.1. Chọn một contact thay vì yêu cầu toàn bộ Contacts

Khi app chỉ cần user chọn một liên hệ, **`CNContactPickerViewController`** cho phép chọn theo giao diện hệ thống mà không yêu cầu app có quyền liệt kê toàn bộ danh bạ. Đây là đường khác với `CNContactStore.requestAccess` để truy vấn Contacts rộng.

~~~swift
import Contacts
import ContactsUI
import UIKit

final class RecipientPickerCoordinator: NSObject,
    CNContactPickerDelegate {

    var onNameChosen: ((String) -> Void)?

    func present(from controller: UIViewController) {
        let picker = CNContactPickerViewController()
        picker.delegate = self
        controller.present(picker, animated: true)
    }

    func contactPicker(
        _ picker: CNContactPickerViewController,
        didSelect contact: CNContact
    ) {
        let name = [contact.givenName, contact.familyName]
            .filter { !$0.isEmpty }
            .joined(separator: " ")
        onNameChosen?(name)
    }

    func contactPickerDidCancel(
        _ picker: CNContactPickerViewController
    ) {
        // Không chọn gì; không tạo dữ liệu giả.
    }
}
~~~

**Chỉ lấy tên** là ví dụ minimization. Nếu cần số điện thoại, dùng selection mode/property phù hợp với `CNContactPickerViewController` và chỉ giữ trường người dùng xác nhận; không tự chuyển toàn bộ contact object/vCard lên server. Dữ liệu được cung cấp trong callback picker không chứng minh app có quyền truy vấn mọi liên hệ về sau.

### 13.2. Chia sẻ một tệp qua share sheet iOS

~~~swift
import UIKit

func shareReceipt(
    fileURL: URL,
    from presenter: UIViewController
) {
    let sheet = UIActivityViewController(
        activityItems: [fileURL],
        applicationActivities: nil
    )
    // iPad: phải cấu hình popoverPresentationController
    // sourceView/sourceRect hoặc barButtonItem phù hợp.
    presenter.present(sheet, animated: true)
}
~~~

`UIActivityViewController` là **share action có chủ đích**, không phải permission đọc toàn bộ filesystem. File nên nằm ở URL app có quyền đọc và bản copy được phép chia sẻ; kiểm tra đầu ra không chứa token, PII hoặc ảnh nhạy ngoài dự định. Khi chuyển tới ứng dụng nhận, Delivery không thể thu hồi mọi bản copy trên app khác.

## 14. Khi cần API truy cập trực tiếp thay vì picker, xin quyền đúng mức

Không nên ép mọi tính năng vào picker. Có những tác vụ cần API thiết bị trực tiếp:

| Nhu cầu | Bộ chọn/API hẹp nếu có | Khi cần authorization khác |
| --- | --- | --- |
| Một ảnh/video sẵn có | PhotosPicker/PHPicker | PhotoKit khi đọc/truy vấn/chỉnh sửa thư viện rộng |
| Một PDF từ Files | UIDocumentPicker | Security-scoped access nếu mở file ngoài sandbox |
| Chọn một liên hệ | CNContactPickerViewController | CNContactStore khi truy vấn/sync nhiều contacts |
| Camera live để quét QR | Không phải luồng chọn file | AVCapture/Camera permission và usage description |
| Ghi âm | Không có picker thay thế live microphone capture | Microphone permission + privacy notice |
| Vị trí hiện tại | Nhập tay, bản đồ chọn địa chỉ khi phù hợp | Core Location permission; ưu tiên when-in-use/độ chính xác phù hợp |
| Chia sẻ biên nhận | UIActivityViewController | Không cần quyền đọc toàn bộ Files để share một URL |
| Chọn thông tin đăng nhập | AuthenticationServices/passkey/system auth UI | Server-side login/authorization đúng contract |
| Xử lý tệp nền | Copy import vào app sandbox | File protection, session/keychain policy, không giả quyền vĩnh viễn |

Trên iOS, những API cần quyền camera, micro, location, Photos hoặc Contacts theo phương thức dùng phải khai báo **usage description** phù hợp trong Info.plist và xin permission theo quy tắc hệ điều hành. **Không thêm purpose string tùy tiện để che một quyền không sử dụng.** Nếu không có mô hình picker đáp ứng mục tiêu, xin quyền theo thời điểm user tương tác và cung cấp đường thay thế khi có thể.

### 14.1. Limited Photos và quyền có thể thay đổi

Với PhotoKit, user có thể cấp **limited library** thay vì full access. Ứng dụng phải xử lý tập tài nguyên được chọn, hướng mở quản lý lựa chọn theo API, và quyền bị đổi trong Settings. Không nên lách bằng cách hiện prompt lại liên tục hoặc coi trạng thái limited như “cần ép user cấp full”. Nếu chỉ cần ảnh chứng từ, PhotosPicker thường là đường rõ ràng hơn.

### 14.2. Vị trí và thời gian sử dụng

Trong một màn “Giao gần đây”, việc cho người dùng **nhập địa chỉ** có thể tránh hoàn toàn location permission. Nếu cần lấy tọa độ thiết bị, chọn độ chính xác và scope phù hợp, nêu rõ tác dụng, xử lý approximate/denied và không xin background location chỉ để điền một biểu mẫu. Một lựa chọn thay thế không phải lúc nào cũng đủ, nhưng **lý do xin quyền** phải gắn với tính năng cụ thể.

## 15. Sau khi chọn: giữ URI, giữ bookmark hay copy thành file riêng?

Việc “đã chọn thành công” thường diễn ra trong foreground, nhưng tải chứng từ có thể cần chạy **khi offline, sau khi người dùng rời màn hình hoặc sau process death**. Ứng dụng phải chủ động xác định **độ bền của nguồn** trước khi lên lịch.

| Nhu cầu sau picker | Android | iOS | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| Đọc ảnh một lần, xử lý ngay | `ContentResolver.openInputStream` | PhotosPicker `loadTransferable`/item provider | Đọc lỗi, user đổi chọn, file quá lớn |
| Giữ PDF để đọc lại từ provider | SAF OpenDocument + persist grant nếu được hỗ trợ | Open-in-place + security scope/bookmark nếu hợp lệ | Provider offline, URL stale, grant bị thu hồi |
| Upload nhiều giờ sau, cần retry | **Copy/stage vào app-private storage**, ghi manifest | **Copy/stage vào app sandbox**, ghi manifest | Quota/disk full, cleanup, owner/account |
| Xuất file cho user | SAF CreateDocument | Document export/share mechanism | Không ghi ngoài URL được cấp |
| Tải tệp lớn trong nền | App-private file + scheduler theo OS | App sandbox file + background URLSession khi thích hợp | Scheduler không chạy đúng giờ, file protection |
| Chia sẻ sang app khác | FileProvider URI + read grant/chooser | UIActivityViewController | Người nhận có thể giữ bản copy |
| Khả năng dùng lại lâu dài | Kiểm tra grant/provider mỗi lần | Kiểm tra bookmark/security scope/file tồn tại | “Đã lưu URI” không là quyền vĩnh viễn |

**Kết luận từ bảng:** một URI/URL được chọn không phải lời hứa bất biến. Nếu chức năng thực sự cần chạy ổn định sau process death, thường nên **tạo snapshot file** trong sandbox ứng dụng (đúng account, đúng retention) và xử lý thất bại rõ ràng, thay vì cố giữ quyền rộng hơn cần thiết.

### 15.1. Không giữ dữ liệu quá lâu chỉ vì đã copy

Copy vào app-private storage không làm privacy tự tốt hơn: bản sao lúc này nằm dưới trách nhiệm của app, có thể được backup hoặc giữ lâu. Chỉ stage nếu cần xử lý ổn định; sau server ACK và theo retention policy, dọn bản sao không còn dùng, quản lý bản nháp chưa upload khác read cache có thể tải lại. Nếu app xử lý chứng từ có địa chỉ/biển số/ảnh cá nhân, cần cân nhắc mã hóa, file protection, quota và cách user yêu cầu xóa.

### 15.2. Nhận quyền URI và xác thực nội dung là hai thao tác khác nhau

URI grant/NSItemProvider chỉ trả khả năng **đọc một nguồn**. Một tệp PDF vẫn có thể chứa malware, file giả MIME, tài liệu quá lớn hoặc nội dung sai nghiệp vụ. Backend phải kiểm tra lại loại file, kích thước, checksum, quyền người dùng và định danh đơn hàng, không chỉ chấp nhận `application/pdf` do client khai báo.

## 16. Quy trình import hẹp nhưng bền vững qua lifecycle

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as System picker
    participant C as Mobile client
    participant S as App-private staging
    participant DB as Local DB / Outbox
    participant API as Backend

    U->>C: Chọn đính kèm ảnh cho đơn 73
    C->>P: Mở picker chỉ nhận ảnh
    P-->>U: Hiển thị ảnh do OS/provider quản lý
    U->>P: Chọn một ảnh
    P-->>C: URI / item provider
    C->>C: Kiểm tra session A, type/size policy
    C->>S: Stream/copy vào file tạm
    S-->>C: File đã stage + size/checksum
    C->>DB: Commit file reference + outbox op-73
    DB-->>U: Đã lưu trên thiết bị
    Note over C,API: Có thể mất mạng/app vào nền
    C->>API: Upload từ staging bằng credential A
    API-->>C: Receipt BB-73
    C->>DB: Persist Confirmed(BB-73)
    DB-->>U: Đã gửi
~~~

**Điểm commit quan trọng:** callback picker chưa đồng nghĩa file đã nhập xong; file stage xong chưa đồng nghĩa outbox đã commit; byte upload 100% chưa đồng nghĩa backend đã trả receipt. UI cần phân biệt **Đang chọn**, **Đang nhập tệp**, **Đã lưu trên thiết bị**, **Đang gửi**, **Đã được xác nhận** và **Không thể truy cập nguồn**.

### 16.1. Tệp lưu offline là dữ liệu có owner

Trong Delivery, A chọn chứng từ `proof-73` cho đơn 73. Nếu B trở thành active account khi stream đang đọc, không được đặt file vào thư mục B hoặc dùng token B để upload. Use case import cần **snapshot account A/tenant/order** tại thời điểm bắt đầu; trước commit phải kiểm tra session/policy, và UI phải bỏ response về muộn nếu đang hiển thị B.

### 16.2. Thứ tự an toàn khi stage file và DB

1. Nhận URI/URL chỉ từ callback picker hợp lệ của thao tác user.
2. Xác định **account, order ID, MIME cho phép, size tối đa**, retention từ nghiệp vụ.
3. Mở stream/file provider trong cửa sổ được cấp quyền.
4. Đọc tuần tự vào tệp tạm app-owned, giới hạn byte trong lúc đọc kể cả khi size unknown.
5. Đóng tài nguyên và kiểm tra size/hash/định dạng thật; xóa tệp tạm khi lỗi.
6. Commit DB record/outbox reference trong transaction, chỉ sau khi file đã được stage hợp lệ.
7. Chuyển state UI sang “Đã lưu trên thiết bị”; enqueue background job theo OS policy nếu cần.
8. Khi server xác nhận, cập nhật receipt và cleanup theo retention, **không xóa bản nháp chưa ACK như một cache vô giá trị**.

**Không có transaction tự động bao trùm cả filesystem và Room/Core Data.** Cần kế hoạch xử lý file mồ côi sau crash và DB reference trỏ file bị mất. Tránh copy vào file public khác account hoặc lưu absolute path có thể thay khi restore.

## 17. Android: giới hạn byte ngay khi stream, không chỉ tin SIZE của provider

Dữ liệu từ cloud provider có thể không báo kích thước hoặc báo sai. Nếu backend cho ảnh chứng từ tối đa **15 MiB**, kiểm tra `OpenableColumns.SIZE` chỉ là bước hỗ trợ; importer phải đếm byte và dừng khi vượt giới hạn.

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.io.FileNotFoundException
import java.io.IOException

fun stageImageWithByteLimit(
    resolver: ContentResolver,
    source: Uri,
    temp: File,
    maxBytes: Long = 15L * 1024 * 1024
): Long {
    require(maxBytes > 0L)
    require(!temp.exists()) { "Tên file staging đã tồn tại" }

    var total = 0L
    try {
        val input = resolver.openInputStream(source)
            ?: throw FileNotFoundException("Không mở URI")
        input.use { stream ->
            temp.outputStream().buffered().use { output ->
                val buffer = ByteArray(64 * 1024)
                while (true) {
                    val read = stream.read(buffer)
                    if (read < 0) break
                    if (read == 0) continue

                    // Không overflow khi cộng byte từ stream.
                    if (read.toLong() > maxBytes - total) {
                        throw IOException("File vượt giới hạn")
                    }
                    output.write(buffer, 0, read)
                    total += read
                }
            }
        }
        return total
    } catch (e: Exception) {
        temp.delete() // Best effort; production log/cleanup an toàn.
        throw e
    }
}
~~~

**Giới hạn của ví dụ:** caller phải tạo `temp` trong thư mục riêng app, kiểm tra nguồn được phép đọc, không ghi file trên main thread, xử lý cancellation/cleanup, xác minh hình ảnh thật/EXIF, hash và commit manifest/DB. Hàm này **không** mã hóa, không tự cấp persistable URI grant và không tạo quyền server. Với zero-byte, cần policy rõ: một ảnh rỗng không phải chứng từ hợp lệ.

### 17.1. Vì sao đếm byte từ stream là bắt buộc?

Nếu provider trả `SIZE = null`, việc đọc vẫn có thể thành công. Nếu chỉ từ chối size unknown, app có thể loại tài liệu cloud hợp lệ; nếu đọc không giới hạn thì có nguy cơ đầy RAM/disk. Streaming với **giới hạn cứng** cho phép vừa hỗ trợ provider đa dạng vừa giới hạn tài nguyên. Với iOS item provider, áp dụng giới hạn tương tự khi copy file/stage bằng API phù hợp.

## 18. Android: giữ quyền tạm thời đúng trạng thái OS, không xin lại vô hạn

Vòng đời một URI đã chọn:

~~~mermaid
stateDiagram-v2
    [*] --> NotSelected
    NotSelected --> PickerOpen: User taps Choose
    PickerOpen --> NotSelected: Cancel
    PickerOpen --> GrantedTemporary: Selected URI
    GrantedTemporary --> Importing: Open stream
    GrantedTemporary --> PersistedGrant: SAF supports + policy needs
    Importing --> Staged: File copied/validated
    Importing --> NeedsReselect: Provider error/revoked grant
    PersistedGrant --> Importing: Reopen when allowed
    PersistedGrant --> NeedsReselect: Resource gone/revoked
    Staged --> Uploaded: Backend ACK
    Staged --> Pending: Offline / waiting
    Pending --> Uploaded: Authorized retry + ACK
    Uploaded --> Cleaned: Retention expiry
    NeedsReselect --> PickerOpen: User selects again
~~~

### 18.1. Không coi “permission revoked” là “file empty”

- Khi `SecurityException`/`FileNotFoundException` xuất hiện sau reboot/logout/provider change, báo **“Không còn truy cập được tài liệu; vui lòng chọn lại”** thay vì tự tạo chứng từ 0 byte.
- Không mở Settings và yêu cầu quyền toàn thư viện như cách chữa cho một URI grant đã hết hạn.
- Nếu file đã được stage đầy đủ, có thể **không cần** giữ quyền URI gốc nữa; giải phóng persist grant khi hợp lý.
- Nếu người dùng chọn lại file, kiểm tra source identity/hash/version theo nghiệp vụ; không âm thầm thay payload của operation ID đã gửi lên server nếu idempotency contract yêu cầu payload bất biến.
- Không thử lại vô hạn với URI không còn đọc được trong WorkManager; chuyển sang `NeedsFile`/user action.

### 18.2. App process death, force-stop và reboot khác nhau

Một URI grant có thể có vòng đời khác nhau theo API/platform. Chẳng hạn `takePersistableUriPermission` chỉ có tác dụng khi nguồn cung cấp quyền có thể persist; Photo Picker có cơ chế giữ grant theo tài liệu và phiên bản được hỗ trợ, nhưng **không nên giả định mọi fallback/provider giống SAF**. Kiểm thử thật sau process death, reboot và package force-stop riêng; khi cần kết quả chắc chắn cho upload nền, stage file trước.

Không dùng `ActivityScenario.recreate()` như bằng chứng đã thử process death. Activity recreate chỉ kiểm thử component instance, không chứng minh mọi URI/file/outbox còn sau hệ điều hành kết thúc process.

## 19. iOS: item provider, security scope, background và Data Protection

Một ảnh do PhotosPicker tải vào `Data` hoặc URL tạm từ `NSItemProvider` cần được xử lý **trong thời hạn** mà API cam kết. Nếu app chỉ giữ `PhotosPickerItem` trong `@State` rồi lên lịch upload khi app đã khởi động lại, item đó **không phải manifest bền vững**.

Trên iOS, cách phối hợp thường hợp lý:

1. Picker trả item do user chọn.
2. Importer copy/validate file dưới `Application Support` hoặc vị trí app-owned thích hợp.
3. Lưu owner, file ID, hash, size và operation ID trong persistent store; không serialize object `PhotosPickerItem` hoặc URL tạm vào UserDefaults như một credential.
4. Tạo `URLSessionUploadTask` từ file nếu tác vụ cần background transfer phù hợp.
5. Khi delegate callback đến sau relaunch, map task → account + operation ID, rồi verify server response/receipt.
6. Xóa staged file theo policy sau ACK, không xóa bản nháp offline chưa gửi.

**File protection:** nếu dữ liệu được bảo vệ bằng Data Protection class chỉ đọc khi máy đang mở khóa, background task lúc thiết bị khóa có thể không đọc được file/token. Không tự thay bằng class bảo vệ yếu hơn nếu không có threat model; có thể đợi unlock/retry khi điều kiện phù hợp.

### 19.1. Bookmarks: quyền vẫn có thể stale

Security-scoped bookmarks cho URL tài liệu ngoài sandbox có thể được tạo theo API hợp lệ trong những trường hợp cần truy cập lại. Khi resolve, cần kiểm tra **staleness** và xử lý việc phải cho user chọn lại. Một bookmark không làm tài liệu cloud luôn online hoặc không thể xóa. Với một chứng từ nhỏ cần upload một lần, copy vào app sandbox thường có đường kiểm thử đơn giản hơn.

### 19.2. User force-quit không phải OS termination

Background URLSession có thể tiếp tục và giao sự kiện cho app theo điều kiện hệ điều hành, nhưng iOS user force-quit có quy tắc khác OS kết thúc process vì tài nguyên. **Không hứa** sẽ được OS relaunch sau user force-quit để hoàn tất upload. Bài test về bền vững cần phân biệt cold relaunch do user với background relaunch do OS, và kiểm tra file/manifest đúng account sau đó.

## 20. Account A/B: OS grant cho ứng dụng, không cho user nội bộ

Android app sandbox và iOS app container chủ yếu tách **ứng dụng với ứng dụng**, không tự chia sẻ “grant A” và “grant B” cho hai tài khoản đăng nhập trong cùng app. Khi A chọn file, chính app thường giữ URI grant/file copy; B có thể đang dùng cùng UID/container sau khi switch.

| Lớp | Sai lầm dễ gặp | Ràng buộc cần có |
| --- | --- | --- |
| Picker callback | A chọn file nhưng callback tới sau khi B active | Snapshot owner A + account/epoch guard |
| File staging | Ghi tất cả vào `proof.jpg` chung | Namespace file ID theo account/tenant |
| Outbox | Worker đọc `currentToken` | Bind operation với credential A |
| UI preview | Thumbnail A vẫn hiện trong một frame của B | Privacy shell và clear/cancel preview |
| Local DB | `SELECT * FROM attachments` không lọc owner | Query/foreign key có account scope |
| Image cache | Cache key chỉ URL từ provider | Cache key có account/representation hoặc không cache |
| Reauth/logout | Logout A mà B vẫn đọc file A | Cleanup/retention policy của A |
| Share sheet | User B vô tình share PDF A còn mở | Xác minh owner/authorization tại thời điểm share |
| Backup/restore | App còn file A nhưng token A đã mất | Reauth/quarantine, không gán file A cho B |

### 20.1. Timeline minh họa: A chọn ảnh, B chuyển account

- T0: A active, mở Photo Picker cho đơn 73.
- T1: A chọn một ảnh, URI được trả về. Import task lưu `ownerAccount=A` và `orderId=73`.
- T2: B trở thành active trước khi stream copy xong.
- T3: Import A hoàn tất. **Có thể commit dưới owner A** nếu policy cho phép và nguồn/trạng thái còn hợp lệ, **không** cập nhật màn B hoặc tạo outbox dưới owner B.
- T4: Nếu A đã **logout/revoke**, không tự tiếp tục request A; xử lý stage/retention và WaitingForAuth theo policy.
- Nhánh khác: B thử mở chứng từ A qua một deep link; app cần chọn/reauth A và backend authorize, không dùng việc app có file làm bằng chứng quyền.

**Epoch guard** của UI ngăn response A hiển thị ở B; **owner guard** của repository/worker ngăn commit/upload sai scope. Cần cả hai, không dùng một Boolean `isLoggedIn` toàn cục.

## 21. Permission rationale và UX: hỏi đúng lúc, giải thích đúng mức

Một hệ thống picker tốt thường mở sau **hành động chủ động của user**. Không cần hiện dialog tự tạo “Cho phép đọc tất cả ảnh” trước khi mở Photo Picker, vì điều đó vừa gây hiểu nhầm vừa tạo friction.

### 21.1. Ba câu hỏi UI phải trả lời

1. **Vì sao cần dữ liệu?** “Chọn một ảnh làm chứng từ giao đơn 73”.
2. **Phạm vi nào?** “Chỉ ảnh bạn chọn”, không nói “Cho phép truy cập tất cả ảnh” nếu code dùng picker.
3. **Sau đó làm gì?** “Ảnh sẽ được lưu tạm để tải lên khi có mạng” nếu có offline queue, cùng policy lưu và xóa phù hợp.

Đừng quảng cáo “không lưu ảnh” nếu ứng dụng thực tế stage một bản vào app sandbox và giữ đến khi server ACK. Privacy copy phải tương ứng hành vi thật.

### 21.2. Cancel và Denied phải khác nhau

| Trạng thái | Ví dụ | UX hợp lý |
| --- | --- | --- |
| User Cancel picker | Không chọn ảnh | Giữ draft, không báo lỗi quyền |
| URI grant hết hạn | File từng chọn không đọc được | Chọn lại file / thử khi provider online |
| Runtime permission Denied | User không cho app dùng camera live | Giải thích tác động, cho cách thay thế |
| Permission permanently denied/Settings | OS không còn hiện prompt thông thường | Hướng đến Settings nếu thực sự cần, không lặp prompt |
| Media access limited | User chỉ cho phép một số ảnh | Xử lý subset, không ép full permission |
| File không hợp lệ | Tệp vượt 15 MiB/không đúng MIME | Thông báo lỗi dữ liệu, không nói quyền bị từ chối |
| Backend 403 | A không có quyền đơn 73 | Báo quyền nghiệp vụ, không dẫn user cấp Photo Library |
| App offline | Không gửi được lên server | “Đã lưu trên máy” nếu local commit thành công |

**Không được nhập nhằng lỗi picker với lỗi server**. Nếu backend trả 403, xin thêm quyền bộ nhớ sẽ không làm server cấp quyền xem đơn.

### 21.3. Accessibility, localization và thiết kế không cưỡng ép

- Nút chọn phải có label cụ thể: “Chọn một ảnh chứng từ”, “Chọn PDF”.
- Đừng chỉ dùng màu để phân biệt “Đã chọn”, “Đang nhập”, “Cần chọn lại”.
- TalkBack/VoiceOver cần nghe được tên/loại file đã chọn và thông điệp lỗi, tránh đọc đường dẫn dài hoặc token.
- Với font lớn, RTL, giao diện hệ thống có thể khác: UI app không dựa vào vị trí nút Cancel trong picker.
- Không tự mở liên tiếp permission dialog khi user vừa từ chối; cung cấp thao tác thủ công thay thế nếu có.
- Không giấu hậu quả chia sẻ: khi mở Sharesheet, nên nói rõ đang chia sẻ tài liệu nào.
- Tránh “dark patterns” như làm nút đồng ý toàn bộ quyền nổi bật bất hợp lý so với lựa chọn giới hạn.

## 22. Thiết kế tầng API độc lập picker để dễ kiểm thử và đa nền tảng

Nếu logic kinh doanh gọi trực tiếp `ActivityResultLauncher` hay `PHPickerViewController` từ repository, unit test và phục hồi offline sẽ khó. Tách ít nhất ba lớp:

~~~mermaid
flowchart LR
    UI["UI: Chọn ảnh/PDF/Contact"] --> PICK["Platform picker adapter"]
    PICK --> IMP["ImportUseCase: validate + stage"]
    IMP --> STORE["Scoped file + DB / manifest"]
    STORE --> OUT["Outbox / background transfer"]
    OUT --> API["Backend permission + validation"]
    UI --> VIEW["UI state / accessibility"]
    STORE --> VIEW
~~~

- **Picker adapter:** mở hệ thống, nhận result/cancel, chuyển thành handle có khả năng đọc trong cửa sổ quyền.
- **Import use case:** policy type/size/owner, stream, hash, stage, cleanup, transaction manifest.
- **Storage repository:** quản lý file ID, retention, account scope, outbox.
- **Background worker:** đọc file app-owned, dùng token đúng owner, không biết UI picker.
- **UI state owner:** loading/error/permission rationale, không giữ secrets và raw file bytes.
- **Backend:** authorize order, MIME/hash/size và idempotency cho upload.

### 22.1. Một policy thuần Kotlin để test không cần Android UI

~~~kotlin
data class ImportCandidate(
    val declaredMime: String?,
    val announcedSizeBytes: Long?
)

sealed interface ImportPreflight {
    data object CheckStream : ImportPreflight
    data object UnsupportedType : ImportPreflight
    data object TooLarge : ImportPreflight
}

fun preflightImage(
    candidate: ImportCandidate,
    maxBytes: Long = 15L * 1024 * 1024
): ImportPreflight {
    if (candidate.declaredMime != null &&
        candidate.declaredMime !in setOf(
            "image/jpeg", "image/png", "image/heic"
        )
    ) {
        return ImportPreflight.UnsupportedType
    }

    val size = candidate.announcedSizeBytes
    if (size != null && size > maxBytes) {
        return ImportPreflight.TooLarge
    }

    // MIME hoặc SIZE unknown vẫn có thể nhập.
    // Stream importer phải kiểm tra bytes và loại thật.
    return ImportPreflight.CheckStream
}
~~~

Preflight **không chứng minh nội dung hợp lệ**. Nếu MIME unknown, importer có thể kiểm tra byte signature/decoder ở tầng stream; nếu size unknown vẫn phải giới hạn khi copy. Không dựa vào `declaredMime` để bỏ qua server validation.

### 22.2. JUnit kiểm thử policy, không cần mở picker thật

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ImportPreflightTest {
    @Test
    fun acceptsUnknownSizeForStreamValidation() {
        assertEquals(
            ImportPreflight.CheckStream,
            preflightImage(
                ImportCandidate("image/jpeg", null)
            )
        )
    }

    @Test
    fun rejectsTooLargeAnnouncedFile() {
        assertEquals(
            ImportPreflight.TooLarge,
            preflightImage(
                ImportCandidate("image/png", 16L * 1024 * 1024)
            )
        )
    }

    @Test
    fun rejectsUnsupportedPdfForPhotoFlow() {
        assertEquals(
            ImportPreflight.UnsupportedType,
            preflightImage(
                ImportCandidate("application/pdf", 1024L)
            )
        )
    }
}
~~~

Tầng này dễ chạy nhanh trong CI nhưng **không chứng minh** `ContentResolver` trên cloud provider, provider trả size sai, OS picker Cancel, URI grant hay process death. Những phần đó cần integration/device test độc lập.

## 23. iOS: policy type/size và XCTest không phụ thuộc Photos Library

Tương tự Kotlin, iOS có thể kiểm thử chính sách trước khi gọi item provider. Test thuần dùng dữ liệu giả, không làm bẩn thư viện ảnh hoặc yêu cầu quyền trong CI.

~~~swift
import Foundation

enum CandidateDecision: Equatable {
    case inspectStream
    case unsupportedType
    case tooLarge
}

struct ImportPolicy {
    let maxBytes: Int64 = 15 * 1_048_576

    func check(
        declaredMime: String?,
        announcedBytes: Int64?
    ) -> CandidateDecision {
        if let declaredMime,
           !["image/jpeg", "image/png", "image/heic"]
                .contains(declaredMime) {
            return .unsupportedType
        }
        if let announcedBytes,
           announcedBytes > maxBytes {
            return .tooLarge
        }
        return .inspectStream
    }
}
~~~

~~~swift
import XCTest

final class ImportPolicyTests: XCTestCase {
    func testUnknownLengthStillRequiresStreamCheck() {
        let policy = ImportPolicy()
        XCTAssertEqual(
            policy.check(
                declaredMime: "image/jpeg",
                announcedBytes: nil
            ),
            .inspectStream
        )
    }

    func testKnownOversizeRejected() {
        let policy = ImportPolicy()
        XCTAssertEqual(
            policy.check(
                declaredMime: "image/png",
                announcedBytes: 16 * 1_048_576
            ),
            .tooLarge
        )
    }

    func testPdfNotAcceptedAsPhoto() {
        let policy = ImportPolicy()
        XCTAssertEqual(
            policy.check(
                declaredMime: "application/pdf",
                announcedBytes: 512
            ),
            .unsupportedType
        )
    }
}
~~~

**Các bài test trên không kiểm tra PhotosPicker/PHPicker, Photos authorization, iCloud provider, file coordination hay security-scoped bookmarks.** Chúng chỉ chứng minh đường quyết định preflight, cho phép test phần policy dùng chung với adapter native một cách riêng rẽ.

## 24. Test Android: picker, SAF, permission và content provider

### 24.1. Chọn lớp test đúng chức năng

| Lớp test | Mục tiêu | Cách thử |
| --- | --- | --- |
| Unit | Policy MIME/size/retention/account mapping | Kotlin pure JUnit, fake clock |
| UI/ViewModel | Chọn thành công/Cancel/error | Fake picker result và state reducer |
| Integration | `ContentResolver` đọc URI, stage file | Test provider/file URI với grant mô phỏng phù hợp |
| SAF/device | OpenDocument/selected PDF từ Downloads/cloud | Android emulator/thiết bị, provider thật |
| Photo Picker | Chỉ chọn media loại cho phép; cancel | ActivityResult instrumentation/manual |
| Persist grant | Grant tồn tại/hết hạn/thu hồi | Device test sau restart/reboot, Settings/provider |
| Background | WorkManager đọc staged file sau UI rời | WorkManager test và thiết bị thật |
| Security | B không đọc file A, URL/share không lộ secret | DB+file tests và backend permission |
| UX/accessibility | Rationale/Cancel/Retry rõ | Compose/Espresso + TalkBack |

### 24.2. Các fault injection quan trọng

1. User hủy Photo Picker → không tạo file rỗng, không enqueue outbox.
2. Provider trả content URI không có `SIZE`/`DISPLAY_NAME` → vẫn thử stream có giới hạn.
3. Provider ném `FileNotFoundException`/`SecurityException` khi mở → trạng thái `NeedsReselect`.
4. Stream trả 4 MiB rồi lỗi giữa chừng → xóa staging temp, không commit DB.
5. Provider báo 1 MiB nhưng thực phát 16 MiB → importer giới hạn 15 MiB và không giữ file quá mức.
6. App bị OS kill sau staging nhưng trước DB commit → cleanup/recovery file mồ côi.
7. DB commit xong, WorkManager chưa enqueue → scanner khôi phục job đúng owner.
8. Photo picker fallback không grant persistable URI → app không đánh dấu quyền đã giữ; stage hoặc chọn lại.
9. SAF OpenDocument lưu grant, user sau đó xóa file/cloud offline → lỗi đọc rõ, không tự xin all-files access.
10. B active, response picker của A đến muộn → không xuất ảnh A vào màn B.
11. App share file qua FileProvider → receiver đọc đúng một URI, không được truy cập toàn thư mục.
12. User đổi quyền Selected Photos Access trong Settings → màn gallery tùy biến xử lý subset, không crash.

**Hạn chế test automation:** system UI, third-party cloud providers và permission dialogs thay đổi theo API/OS/OEM. Đừng viết UI test dựa vào tọa độ chạm cố định trong picker hoặc text của hệ thống bằng một ngôn ngữ duy nhất. Ưu tiên platform test APIs/test providers, test runner cô lập và bổ sung manual/device test cho hệ sinh thái provider.

### 24.3. Kiểm tra permission thực sự cần thiết trong manifest

Nếu app chỉ dùng Photo Picker + OpenDocument + contact picker + share sheet, rà manifest để phát hiện **quyền rộng không còn dùng**. Tuy nhiên không xóa một permission đang phục vụ camera QR/định vị tính năng khác của ứng dụng mà chưa đánh giá tất cả flow. Kiểm tra manifest merged từ dependency và các mục disclosure/app store theo phiên bản release.

## 25. Test iOS: picker, file provider, limited library và URLSession

| Tầng | Nội dung kiểm thử | Bằng chứng |
| --- | --- | --- |
| Unit | Quyết định MIME/size/default, owner/retention | XCTest với fake |
| UI | PhotosPicker Cancel/chọn lại nhanh | SwiftUI/XCUITest/fake adapter |
| Photos integration | PHPicker item provider trả ảnh/video đúng lựa chọn | Thiết bị/simulator theo phiên bản |
| File lifecycle | `loadFileRepresentation` temp URL copy trong callback | File app-owned tồn tại sau callback |
| Document provider | PDF open-as-copy vs open-in-place | Provider Files/iCloud và offline case |
| Security scope | Start/stop access và stale bookmark | Test external file/reauth |
| Contact picker | Chỉ một contact được user chọn; Cancel | CNContactPicker UI + state fake |
| App Groups/storage | Không giữ ảnh/token sai container | File/Keychain/entitlement review |
| Background | URLSession file upload, app relaunch, device locked | Session/receipt/owner mapping |
| Authorization | Photos limited/denied nếu dùng PhotoKit; PHPicker không ép full | Permission states test |
| Accessibility | VoiceOver, Dynamic Type, localization và privacy | Device/manual XCUITest |

### 25.1. SwiftUI View test khác permission integration

Một XCUITest có thể assert sau khi chọn ảnh, màn hiện “Đã nhận ảnh” và “Đã lưu”, nhưng **chưa chứng minh** app chỉ sử dụng PhotosPicker chứ không tự truy vấn PhotoKit với quyền rộng. Cần thêm code review và kiểm tra API thực được gọi. Ngược lại, unit test `ImportPolicy` không chứng minh provider cloud có thể stream lại sau khi app restart.

### 25.2. Khi sử dụng iOS limited access

Nếu sản phẩm sử dụng PhotoKit full/limited permission, test: `.notDetermined`, `.limited`, `.authorized`, denied/restricted và user đổi lựa chọn được phép. **Không dùng những state này để ép một PhotosPicker item selection thành quyền toàn thư viện.** Với Contacts, contact picker không tương đương full Contacts permission state.

## 26. Ma trận 36 ca kiểm thử quyền tối thiểu và bộ chọn hệ thống

Các ca là **độc lập** trừ khi ghi rõ bước liên tiếp. Fixture: A có quyền đơn 73, B chỉ có quyền đơn 91; file ảnh tối đa **15 MiB**. Các lựa chọn OS/provider có thể khác theo version.

| ID | Điều kiện hoặc hành động | Kỳ vọng |
| --- | --- | --- |
| PR-01 | A chọn một ảnh qua Android Photo Picker | Không cần xin quyền đọc toàn thư viện chỉ cho tác vụ này |
| PR-02 | A hủy Android Photo Picker | Không tạo proof/outbox/file rỗng |
| PR-03 | Chọn video trong flow chỉ ảnh | Picker/filter không cho hoặc importer từ chối |
| PR-04 | Android Photo Picker fallback sang provider khác | App xử lý URI/permission theo contract thực |
| PR-05 | `content://` URI có `path` không mở được bằng File | Đọc qua ContentResolver |
| PR-06 | Provider không báo MIME/size | Import stream có giới hạn, validate nội dung |
| PR-07 | Provider báo size nhỏ nhưng stream vượt 15 MiB | Dừng/cleanup, không DB commit |
| PR-08 | Stream lỗi sau khi đã copy một phần | Temp xóa/quarantine, UI NeedsReselect/Retry |
| PR-09 | SAF OpenDocument chọn một PDF | Chỉ URI PDF được cấp, không mở quyền thư mục |
| PR-10 | SAF `takePersistableUriPermission` thất bại | Không đánh dấu grant bền vững giả |
| PR-11 | URI SAF từng persist nhưng tài liệu bị xóa | FileNotFound/NeedReselect rõ nghĩa |
| PR-12 | User chọn một contact qua Android PickContact | Không quét toàn contacts |
| PR-13 | User hủy contact picker | Giữ form/draft, có lựa chọn nhập tay |
| PR-14 | Share PDF bằng FileProvider/chooser | Receiver đọc đúng URI, không toàn app files |
| PR-15 | Android custom gallery chỉ được Selected Photos Access | Không coi là toàn thư viện |
| PR-16 | Android camera QR cần CAMERA permission | Xin đúng lúc và có denied fallback |
| PR-17 | iOS PhotosPicker chọn một ảnh | Không yêu cầu PhotoKit full library chỉ cho chọn ảnh |
| PR-18 | iOS PhotosPicker Cancel | Không tạo file/đưa UI sang Success |
| PR-19 | iOS chọn lại ảnh trước khi import cũ hoàn tất | Không hiện/lưu ảnh cũ cho lựa chọn mới |
| PR-20 | PHPicker temporary file URL hết hạn sau callback | File đã được copy trong callback nếu cần |
| PR-21 | iOS file từ provider chỉ online | Báo lỗi/chờ provider, không coi empty file |
| PR-22 | iOS document picker `asCopy=true` | Bản copy được stage theo policy |
| PR-23 | iOS open-in-place security scope mất quyền | Không bypass; chọn lại/reauth đúng |
| PR-24 | Security-scoped bookmark stale | Không coi bookmark là file luôn hợp lệ |
| PR-25 | iOS CNContactPicker chọn một người | Chỉ dùng trường cần, không query toàn danh bạ |
| PR-26 | iOS share sheet chọn một tài liệu | Không chia sẻ secret/đơn khác ngoài ý muốn |
| PR-27 | A chọn ảnh, B active trước khi callback hoàn tất | File/DB owner A; UI B không thấy ảnh A |
| PR-28 | A logout sau khi file đã stage | Giữ/xóa/đợi reauth theo retention, không gửi token B |
| PR-29 | Server trả 403 cho upload đơn 73 của B | Không biến thành permission Photo Library |
| PR-30 | App process death sau local DB/file commit | Import/outbox phục hồi đúng owner |
| PR-31 | Android URI grant hết sau reboot | Stage hoặc NeedReselect, không retry mù |
| PR-32 | iOS background upload file có Data Protection khóa | Chờ/unlock theo policy, không nới quyền tự động |
| PR-33 | App restore backup còn file A nhưng token A mất | Không hiển thị/tải bằng B, yêu cầu xác thực |
| PR-34 | VoiceOver/TalkBack và font lớn | Nhãn chọn/import/cancel/error có nghĩa |
| PR-35 | User chọn “Không cho phép” với permission thật | Có fallback, không dialog ép buộc |
| PR-36 | Security review manifest/Info.plist/privacy | Không xin rộng hoặc khai báo sai mục đích |

**Evidence cho từng ca:** OS/API/target SDK, picker contract, URI/URL provider loại gì, quyền/flags/scope, file size/hash, account/tenant/operation ID, session state, log đã redact, đường DB/outbox commit, UI label và kết quả backend. Không ghi toàn bộ ảnh/tài liệu cá nhân vào báo cáo QA.

## 27. Bài thực hành: giảm quyền khi tạo chứng từ giao hàng

### 27.1. Dữ kiện chung giả định

Ứng dụng Delivery có hai account trên **cùng thiết bị**:

- **A** được quyền cập nhật đơn **73**, tenant `org-1`; **B** được quyền đơn **91** và không có quyền đơn 73.
- User A có **một ảnh chứng từ** trong thư viện và **một PDF** từ Files/SAF. Chỉ cần user **chọn** từng file, không cần app quét toàn thư viện hay cả thư mục Downloads.
- Giới hạn ảnh của sản phẩm: **15 MiB = 15.728.640 byte**. PDF có giới hạn riêng được backend công bố; không tự dùng giới hạn ảnh cho mọi loại file.
- A cũng muốn **chọn một contact** để điền tên người nhận, và đôi khi **chia sẻ biên nhận**.
- Để hỗ trợ offline, sau khi import thành công app **stage ảnh/PDF trong sandbox, scope theo account A**, ghi manifest cùng outbox `op-73` rồi mới báo “Đã lưu trên thiết bị”.
- Backend chỉ cấp receipt `BB-73` cho upload được authorize và commit; callback picker hoặc progress 100% **không** tạo receipt.
- App phải hỗ trợ Android với Photo Picker + SAF, iOS với PhotosPicker/PHPicker + document picker, và không yêu cầu broad media/contacts permission chỉ cho các thao tác chọn.
- **Chính sách bài tập:** khi A switch sang B, import A đang chạy có thể hoàn tất vào repository A nếu quyền A vẫn hợp lệ nhưng không render ở UI B; khi A logout, job A tạm dừng chờ reauth. Các nhánh sau đây là **độc lập**, không phải một timeline gộp.

### 27.2. Các nhánh kiểm thử độc lập

- **Nhánh P1 — Happy path:** user A chọn ảnh 10 MiB, importer copy, validate và local DB commit; sau đó upload khi có mạng.
- **Nhánh P2 — Size unknown:** provider không báo `SIZE` nhưng stream thực 14 MiB; importer đếm trong lúc đọc, không từ chối chỉ vì unknown.
- **Nhánh P3 — Oversize:** provider báo 8 MiB nhưng stream thực 16 MiB; phải dừng ở ngưỡng 15 MiB, xóa tệp tạm, không tạo proof thành công.
- **Nhánh P4 — Permission revoked:** URI được chọn trước đó mất quyền sau restart; không cố đọc bằng all-files permission.
- **Nhánh P5 — Switch:** A đã chọn ảnh, B active trước khi callback/import hoàn tất; UI B không nhận ảnh A.
- **Nhánh P6 — Force-quit/OS kill:** đã commit staging+outbox, process bị kết thúc; recovery dựa file/DB, không dựa callback picker.
- **Nhánh P7 — Contact:** A chỉ chọn một người nhận; không cần toàn bộ danh bạ.
- **Nhánh P8 — Share:** user chia sẻ đúng PDF biên nhận đã được phép, không lộ các tài liệu khác.
- **Nhánh P9 — Backend denial:** B cố upload tài liệu cho đơn 73; backend trả 403, app không xin thêm quyền Photos/Files để “sửa lỗi”.
- **Nhánh P10 — iOS temp:** PHPicker trả temporary URL; cần copy trong callback, sau đó file app-owned đủ bền cho upload.

### 27.3. Nhiệm vụ người học

1. Vẽ luồng user intent → picker → import/stage → DB/outbox → backend và đánh dấu các **quyền được cấp** ở từng bước.
2. Lập bảng nhu cầu/chọn API cho ảnh, PDF, contact, share, QR camera và địa chỉ; trường hợp nào cần runtime permission thật?
3. Viết Android `PickVisualMedia` callback cho một ảnh, xử lý `null`, source URI và quyền hiện hành.
4. Viết Android `OpenDocument` nhận PDF và giải thích chính xác khi nào có thể `takePersistableUriPermission`.
5. Viết Kotlin importer streaming giới hạn 15 MiB; kiểm tra unknown SIZE, oversize, lỗi stream và cleanup.
6. Nêu lý do không sử dụng `File(uri.path)` với content URI.
7. Viết SwiftUI `PhotosPicker` hoặc UIKit `PHPicker`, xử lý temp file/Transferable và không dùng raw image bytes trong UI state.
8. Thiết kế iOS `UIDocumentPickerViewController` chọn PDF, so sánh `asCopy: true` và open in place, security scope/bookmark.
9. So sánh contact picker Android/iOS với quyền đọc toàn bộ Contacts; thiết kế fallback nhập tay.
10. Thiết kế share sheet Android FileProvider và iOS UIActivityViewController; kiểm tra file owner.
11. Cho A → B trước khi import hoàn tất, xây account/epoch guard và test UI không rò dữ liệu.
12. Cho OS process death sau local commit, mô tả cách reopen DB/staged file và retry bằng đúng `op-73`.
13. Chọn **ít nhất 18 ca PR-01…PR-36** để viết test plan, chia unit/UI/integration/device/security; nêu expected và evidence.
14. Viết một privacy statement ngắn đúng sự thật về ảnh được chọn, mục đích lưu tạm và thời gian xử lý theo policy bài tập.

### 27.4. Hướng tự đối chiếu

| Yêu cầu | Kết quả cần đạt |
| --- | --- |
| Chọn một ảnh | Photo Picker/PhotosPicker/PHPicker; không xin toàn thư viện chỉ vì một ảnh |
| Chọn một PDF | SAF OpenDocument hoặc iOS document picker |
| Chọn một contact | PickContact/CNContactPicker, chỉ trường cần |
| Chia sẻ file | Sharesheet/FileProvider hoặc UIActivityViewController |
| Nguồn Android | ContentResolver stream, không phải File(uri.path) |
| Nguồn iOS | Transferable/item provider hoặc security-scoped file theo mode |
| Size limit | 15 MiB = **15.728.640 byte**, enforce khi stream |
| P2 size unknown 14 MiB | Không từ chối do unknown; vẫn validate và stage |
| P3 file thực 16 MiB | Oversize, xóa temp, không local Success |
| P5 switch A → B | File/outbox owner A, không render dưới UI B |
| P6 process death | File+DB bền vững, picker callback không phải recovery source |
| P9 backend 403 | Lỗi quyền server, không phải lỗi quyền ảnh |
| Server ACK | Chỉ receipt `BB-73` mới được báo “Đã gửi” |
| Privacy | Không log token, full vCard, EXIF không cần hoặc file của account khác |

**Tiêu chí đạt:** ứng dụng có thể hoàn tất workflow chứng từ mà không yêu cầu quyền đọc toàn bộ thư viện ảnh, Files hay Contacts; xử lý đúng hủy/revocation/size unknown, vận hành ổn định khi offline và không trộn dữ liệu A/B.

## 28. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Xin permission toàn ảnh khi chỉ cần một ảnh | Quyền rộng, mất niềm tin/denial | Photo Picker/PhotosPicker |
| Xin `MANAGE_EXTERNAL_STORAGE` để lấy PDF | Phạm vi quá rộng, chính sách platform nghiêm | SAF OpenDocument |
| Xin READ_CONTACTS cho một contact | Truy cập toàn danh bạ không cần thiết | Android PickContact/CNContactPicker |
| Gọi `File(uri.path)` | Sai path/provider, mất quyền | ContentResolver |
| Dùng `readBytes()` cho video lớn | OOM, treo UI | Streaming/file-based import |
| Tin `SIZE`/MIME do provider báo | File hỏng/oversize/giả loại | Stream limit, inspect content |
| Lưu URI là xong, không test sau restart | Grant hết/Cloud offline | Persist khi hợp lệ hoặc stage file |
| `takePersistableUriPermission` với mọi URI | SecurityException/ảo tưởng quyền | Kiểm tra contract/grant, fallback an toàn |
| Mở OpenDocumentTree chỉ để chọn PDF | Cấp quyền quá rộng | Chọn một document |
| Giữ URL tạm của PHPicker sau callback | File biến mất | Copy trong callback |
| Coi PhotosPicker là quyền PhotoKit full | Xin quyền dư và hiểu sai | Item-based selection |
| Đưa raw token vào FileProvider/share extra | Lộ credential/PII | Chỉ chia sẻ tài liệu được phép |
| Dùng chung tên `proof.jpg` cho A/B | Ghi đè/rò dữ liệu | File owner opaque namespace |
| Worker A đọc token B | Upload sai account | Immutable owner + token provider |
| B active khi callback A về, update UI trực tiếp | Lộ dữ liệu trong một frame | Epoch/UI guard |
| Backend 403 thì xin lại Photos permission | Sai tầng lỗi | Reauth/authorization xử lý riêng |
| Cancel picker coi là lỗi nghiêm trọng | UX kém, mất draft | Cancel là trạng thái bình thường |
| Copy mọi ảnh rồi giữ vĩnh viễn | Tích lũy dữ liệu nhạy, backup | Retention/cleanup rõ |
| Test picker chỉ trên một emulator | Bỏ qua provider/OEM/OS khác | Provider/OS matrix |
| Dùng shortcut permission để bypass OS | Rủi ro bảo mật/chính sách | API hệ thống đúng contract |
| Không giới hạn size lúc stream | Cloud provider khiến disk full | Hard byte limit và staged temp |
| Xin quyền ngay onboarding | User chưa hiểu lý do | Just-in-time rationale |
| Một permission denied làm toàn app unusable | Không có đường thay thế | Graceful degradation |
| Nói “không lưu” dù có staged file | Privacy disclosure sai | Mô tả đúng hành vi |
| Kết luận OS picker thành công là server ACK | Báo “Đã gửi” giả | Outbox và receipt độc lập |

## 29. Checklist nghiệm thu và tài liệu chính thức

### 29.1. Checklist thiết kế/phát hành

- [ ] Mỗi tính năng nêu rõ dữ liệu cần, mục đích, loại, size, retention và owner.
- [ ] Đã ưu tiên picker hoặc system action khi chỉ cần một/vài tài nguyên user chọn.
- [ ] Android Photo Picker/SAF/Contacts picker/ShareSheet đúng use case, không xin broad permission không cần.
- [ ] Android `ContentResolver` xử lý content URI, source MIME/size unknown, lỗi provider và byte limits.
- [ ] SAF persist grant chỉ khi được hỗ trợ/cần thiết; có đường NeedReselect khi hết quyền.
- [ ] iOS PhotosPicker/PHPicker không ép PhotoKit full access cho thao tác chọn một ảnh.
- [ ] iOS item provider temporary file được copy kịp thời; security-scoped access/bookmark được dùng đúng khi open in place.
- [ ] iOS document picker chỉ nhận content type phù hợp và có xử lý Cancel/Cloud provider.
- [ ] Contact picker chỉ nhận trường cần; user có thể nhập tay nếu không chọn.
- [ ] Share flow cấp quyền URI/file đúng phạm vi, không phát tán file/token nhạy ngoài ý định.
- [ ] Runtime permissions thật được xin tại thời điểm cần, có usage descriptions/rationale đúng platform và đường từ chối.
- [ ] App không suy luận OS permission tương đương backend authorization.
- [ ] File staging được validate, hard limit theo byte, hash/checksum, cleanup và retention rõ.
- [ ] Dữ liệu offline/outbox và import task có account/tenant owner, không đọc current token toàn cục.
- [ ] UI có account epoch guard để response picker cũ không hiển thị ở tài khoản khác.
- [ ] Manifest/Info.plist và disclosure/policy tương ứng chức năng thật, không chỉ “không xin permission”.
- [ ] Đã test process death/restart, OS version/fallback, grant revoked, provider cloud offline và file quá lớn.
- [ ] Đã test TalkBack/VoiceOver, Dynamic Type, RTL, cancel/retry, Reduced Motion và consent UX.
- [ ] Log/telemetry/report không chứa credential, full payload ảnh/PDF, contact details hay URI nhạy.
- [ ] Với Flutter/React Native/KMP, plugin native thực sự dùng picker/file/permission đúng semantics trên từng OS.
- [ ] Đã thực hiện test unit, integration, device và backend authorization tương ứng với ma trận PR.

### 29.2. Câu hỏi tự kiểm tra

1. Vì sao một app chỉ cần một ảnh chứng từ không nên xin quyền đọc toàn thư viện?
2. Chọn qua Photo Picker có nghĩa app được xem mọi ảnh sau đó không?
3. Vì sao `content://...` không được mở bằng `File(uri.path)`?
4. Khi nào nên chọn `ACTION_OPEN_DOCUMENT` thay vì `ACTION_OPEN_DOCUMENT_TREE`?
5. Có thể gọi `takePersistableUriPermission` trên mọi URI bất kỳ không?
6. Nếu Android provider không báo `SIZE`, có buộc từ chối mọi tệp không?
7. Với app giới hạn 15 MiB, stream 16 MiB dù metadata báo 8 MiB phải xử lý thế nào?
8. Vì sao PDF đã chọn có thể không đọc được sau reboot dù app giữ URI string?
9. iOS PhotosPicker khác PhotoKit full-library authorization ở điểm nào?
10. Khi `loadFileRepresentation` trả URL tạm, app cần làm gì để dùng file sau callback?
11. Khi nào dùng `startAccessingSecurityScopedResource` và vì sao phải cân bằng `stopAccessing...`?
12. Chọn một người qua `CNContactPicker` có đồng nghĩa được đọc toàn bộ Contacts không?
13. User hủy picker có phải backend error hoặc permission denial không?
14. Nếu A chọn ảnh rồi B active, callback A có thể hiển thị trên màn B không?
15. Nếu picker thành công nhưng server trả 403, có nên xin Photo Library permission rộng hơn không?
16. Nút “Đã gửi” có thể hiển thị ngay khi file đã stage trong sandbox không?

**Đáp án định hướng:** (1) least privilege; (2) không, chỉ tài nguyên đã chọn; (3) URI provider không là file path; (4) khi chỉ cần một tài liệu; (5) không, phải có grant hỗ trợ; (6) không, đọc stream có giới hạn; (7) dừng và cleanup; (8) permission/provider/resource có thể đổi/hết; (9) item selection không cấp API đọc mọi asset; (10) copy/stage trong callback; (11) khi file ngoài sandbox cần security scope, kết thúc đúng lúc; (12) không; (13) không; (14) không, cần owner/epoch guard; (15) không, xử lý server authorization; (16) không, chỉ báo lưu offline cho tới khi có receipt.

### 29.3. Tài liệu nền tảng chính thức

- Android — [Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker): chọn ảnh/video và đường hỗ trợ qua AndroidX.
- Android — [Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider): `ACTION_OPEN_DOCUMENT`, `ACTION_CREATE_DOCUMENT`, `ACTION_OPEN_DOCUMENT_TREE` và URI grants.
- Android — [Access documents and other files](https://developer.android.com/training/data-storage/shared/documents-files): import/export file bằng API hệ thống.
- Android — [Activity Result APIs](https://developer.android.com/training/basics/intents/result): `registerForActivityResult` và lifecycle.
- Android — [Retrieve a list of contacts](https://developer.android.com/identity/providers/contacts-provider/retrieve-names): contact picker và truy vấn dữ liệu liên hệ.
- Android — [ContentResolver](https://developer.android.com/reference/android/content/ContentResolver): truy cập content URI bằng stream/query.
- Android — [Share simple data](https://developer.android.com/training/sharing/send): Android Sharesheet và Intent.
- Android — [FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider): cung cấp content URI đọc có cấp quyền thay vì raw file path.
- Android — [Permissions best practices](https://developer.android.com/training/permissions/usage-notes): yêu cầu quyền trong đúng ngữ cảnh và phạm vi.
- Android — [Selected Photos Access](https://developer.android.com/about/versions/14/changes/partial-photo-video-access): giới hạn tập media cho custom gallery khi API phù hợp.
- Apple — [PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker): SwiftUI photo selection.
- Apple — [PHPickerViewController](https://developer.apple.com/documentation/photosui/phpickerviewcontroller): UIKit system photo picker.
- Apple — [UIDocumentPickerViewController](https://developer.apple.com/documentation/uikit/uidocumentpickerviewcontroller): chọn và thao tác tài liệu.
- Apple — [Providing access to directories](https://developer.apple.com/documentation/foundation/nsurl/1417051-startaccessingsecurityscopedreso): security-scoped URL theo API.
- Apple — [CNContactPickerViewController](https://developer.apple.com/documentation/contactsui/cncontactpickerviewcontroller): chọn một liên hệ.
- Apple — [UIActivityViewController](https://developer.apple.com/documentation/uikit/uiactivityviewcontroller): share sheet.
- Apple — [Requesting access to protected resources](https://developer.apple.com/documentation/uikit/protecting-the-user-s-privacy): Info.plist usage descriptions và quyền OS.

**Kết luận:** **giảm phạm vi truy cập** là chọn đúng thời điểm, đúng dữ liệu và đúng API, không chỉ giảm số dialog cấp quyền. Android Photo Picker/SAF/contact picker/Sharesheet và iOS PhotosPicker/PHPicker/document picker/CNContactPicker/share sheet giúp người dùng chủ động chọn nội dung mà không phải mở toàn bộ thư viện. Nhưng picker **không thay thế** kiểm tra loại/kích thước tệp, quyền server, phân vùng A/B, xử lý URI/URL hết hạn, staging offline, tác vụ nền, retention và kiểm thử trên thiết bị thật. Khi mỗi lớp giữ đúng trách nhiệm, ứng dụng vừa thực hiện được nghiệp vụ vừa thu hẹp đáng kể bề mặt truy cập dữ liệu cá nhân.

