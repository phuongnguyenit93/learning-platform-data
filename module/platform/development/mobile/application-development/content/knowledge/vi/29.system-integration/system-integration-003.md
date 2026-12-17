# Tích hợp file picker và quyền truy cập tệp theo phạm vi

Một kỹ thuật viên dùng ứng dụng **FieldNotes** để lập phiếu kiểm tra thiết bị. Khách hàng đã cung cấp tệp **bien-ban-kiem-tra.pdf** trên iCloud Drive hoặc Google Drive. Kỹ thuật viên muốn chọn tệp đó, đính kèm bản sao vào ghi chú **N-102** để xem offline, và sau khi ký biên bản, xuất báo cáo **N-102-final.pdf** trở lại thư mục do họ chọn. Một giải pháp lấy đường dẫn tuyệt đối tới Downloads, đọc toàn bộ storage hay giữ mãi một URL của nhà cung cấp cloud có thể hoạt động trên một máy thử rồi lỗi quyền, rò dữ liệu hoặc mất nội dung ở thiết bị khác.

**File picker của hệ điều hành** giải quyết một nhu cầu cụ thể: cho người dùng **tự chọn tệp hoặc vị trí lưu**, qua đó cấp quyền **trong phạm vi lựa chọn** cho ứng dụng. Trên Android, cơ chế chủ đạo là **Storage Access Framework (SAF)** với **content URI** và các grants tạm thời hoặc có thể duy trì; với ảnh/video có **Android Photo Picker** riêng. Trên iOS/iPadOS, **Files / document picker**, SwiftUI **fileImporter/fileExporter**, và **security-scoped URLs** cho phép làm việc với tài liệu bên ngoài sandbox; nếu giữ quyền lâu hoặc chỉnh trực tiếp tệp gốc phải quản lý **bookmarks, file coordination và vòng đời truy cập**.

Bài thuộc chương **Tích hợp hệ điều hành** trong module **MOBILE_APPLICATION_DEVELOPMENT**, tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK native; hiểu vòng đời, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời đánh giá khi nào dùng giải pháp đa nền tảng. Ví dụ xuyên suốt dùng **FieldNotes** là ứng dụng giả định. Tất cả tên tệp/ID trong bài đều là fixture, không phải tài liệu thực của người học.

> **Luận điểm cốt lõi:** một URI/URL trả từ picker là **khả năng truy cập có giới hạn**, không phải tên đường dẫn vĩnh viễn hay giấy phép đọc cả thiết bị. Việc **picker trả về thành công** chưa chứng minh tệp đã đọc xong, đã được nhập an toàn, đính kèm đã lưu bền vững hoặc đã đồng bộ với server.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Chọn đúng **Android SAF / Android Photo Picker / iOS document picker / app-private storage** theo tác vụ.
2. Phân biệt **import một bản sao**, **open/edit in place**, **export/save as**, **share with another app** và **directory access**.
3. Giải thích nguyên tắc **least privilege**, user consent qua picker, sandbox và sự khác nhau giữa **Android URI grant** với **iOS security-scoped URL**.
4. Dùng Android **ActivityResultContracts.OpenDocument, GetContent, CreateDocument, OpenDocumentTree** và chọn **PickVisualMedia** khi cần ảnh/video.
5. Truy cập **content URI** qua ContentResolver và OpenableColumns, không giả URI là đường dẫn filesystem.
6. Yêu cầu **takePersistableUriPermission** đúng trường hợp, quyền READ/WRITE phù hợp và phục hồi khi tài liệu bị xóa, đổi nhà cung cấp hoặc revoke.
7. Hiểu giới hạn Android 11+ đối với **root storage/Download/Android/data/Android/obb** khi chọn thư mục hoặc tệp bằng SAF.
8. Xử lý đọc/ghi theo **stream**, kiểm MIME/size/file signature, giới hạn tài nguyên và lưu staging an toàn.
9. Tạo **FileProvider** khi chia sẻ tệp nội bộ Android mà không mở quyền đọc toàn bộ app storage.
10. Dùng SwiftUI **fileImporter, fileExporter** hoặc UIKit **UIDocumentPickerViewController**, chọn kiểu nội dung phù hợp qua UTType.
11. Quản lý **startAccessingSecurityScopedResource/stopAccessingSecurityScopedResource**, bookmarks và scope khi tài liệu iOS ở ngoài sandbox.
12. Dùng **NSFileCoordinator/UIDocument**, xử lý iCloud Drive/Files providers, file đang tải về, xung đột chỉnh sửa và quyền hết hiệu lực.
13. Thiết kế **offline-first import/export** có trạng thái Partial/Staged/Validated/SavedLocally/Synced rõ ràng.
14. Bảo vệ tệp nhạy cảm khỏi path traversal, giả MIME, malware/parser bugs, account switch, link leak và ghi đè bản gốc.
15. Viết ma trận kiểm thử thực tế và bài tập FieldNotes có đáp án, gồm từ chối picker, đổi quyền, provider mất mạng và process death.

## 2. Quyết định thao tác trước khi chọn API

Không bắt đầu bằng việc xin READ_MEDIA_IMAGES hoặc MANAGE_EXTERNAL_STORAGE. Hãy hỏi: **người dùng muốn làm gì với tài liệu?**

| Nhu cầu của FieldNotes | Android thường phù hợp | iOS/iPadOS thường phù hợp | Có cần truy cập rộng? |
|---|---|---|---|
| Chọn một PDF để đính kèm **bản sao** | ACTION_OPEN_DOCUMENT hoặc GetContent theo lifetime | fileImporter/UIDocumentPicker để nhận file rồi copy | **Không** |
| Chọn vài ảnh minh chứng | **Photo Picker / PickVisualMedia** | **PhotosPicker/PHPicker** theo mục đích | **Không** cần quyền toàn thư viện cho picker |
| Mở PDF từ Files/Drive rồi chỉnh **ngay tài liệu gốc** | ACTION_OPEN_DOCUMENT với quyền write phù hợp, provider supports | Open-in-place + security-scoped URL + file coordination | Chỉ tệp đã chọn |
| Xuất biên bản PDF từ app | **ACTION_CREATE_DOCUMENT** | **fileExporter/UIDocumentPicker export** | Chỉ tệp/vị trí xuất được chọn |
| Chọn một thư mục để quản lý bộ tệp | **ACTION_OPEN_DOCUMENT_TREE** nếu feature thực sự cần | Document browser/picker phù hợp và scope theo API | Chỉ thư mục/URL được cấp |
| Chia sẻ một tệp nội bộ cho mail/chat | ACTION_SEND + **FileProvider** | **ShareLink/UIActivityViewController** | Chỉ tệp chia sẻ |
| Lưu bản ghi chú riêng tư/offline của app | App-private files/database | App container Documents/Application Support/Caches tùy retention | Không cần picker |
| Quét toàn bộ ổ đĩa tìm mọi PDF | Không phù hợp với ứng dụng ghi chú thông thường | Không có quyền sandbox mặc định để làm việc đó | Phải thiết kế lại feature |

### 2.1. Copy và open in place là hai kiến trúc khác nhau

**Import copy**: ứng dụng đọc tài liệu đã chọn, tạo **bản sao do app sở hữu**, validate, commit metadata rồi về sau chỉ đọc bản sao riêng. Khi đó sửa file gốc **không tự cập nhật bản sao**, và app không cần giữ grant với nguồn cho mỗi lần mở ghi chú.

**Open in place**: ứng dụng **giữ tham chiếu** tới tài liệu ở nhà cung cấp ngoài app và mở/chỉnh trực tiếp. Đây là use case editor/document-based app, cần duy trì scope, phối hợp ghi, kiểm conflicts, move/delete/revoke và offline availability.

**Export**: ứng dụng tạo nội dung riêng **hoàn chỉnh trước** rồi yêu cầu user chọn nơi lưu. Việc tạo tài liệu ngoài sandbox có thể bị lỗi/partial và không nhất thiết là atomic transaction.

**Share**: ứng dụng cho app khác đọc/copy một tệp do mình sở hữu, thường qua một share sheet hoặc URI grant có thời hạn. Nó **không đồng nghĩa** sửa file gốc hoặc upload server.

### 2.2. Cây quyết định

~~~text
Bạn chỉ cần dùng nội dung tệp một lần?
  -> Picker + đọc stream + copy vào app-private staging.
  -> Validate, commit bản sao, đóng quyền nguồn.

Bạn là trình soạn thảo phải cập nhật đúng tệp ở Files/Drive?
  -> Open-in-place với quyền ghi có thật.
  -> Duy trì scoped access + file coordination + conflict UX.

User muốn lưu một PDF mới ra ngoài?
  -> CreateDocument/fileExporter; chuẩn bị bản hoàn chỉnh trước.

User muốn gửi tệp cho app khác?
  -> Android FileProvider ACTION_SEND hoặc iOS share sheet.

Bạn cần duyệt hàng trăm tệp trong một thư mục?
  -> Chỉ xin quyền thư mục đã chọn nếu feature thật sự cần;
     cân nhắc limits, cloud provider, pagination/độ trễ.
~~~

### 2.3. Không xin permission vượt nhu cầu

Android SAF với user-selected document thường **không yêu cầu quyền truy cập toàn bộ external storage**. iOS document picker cũng không cho quyền đọc toàn bộ Files/iCloud Drive. Một vài trường hợp truy cập thư viện ảnh bằng MediaStore/Photos có quyền khác, nhưng khi chỉ cần chọn 2 ảnh đính kèm thì picker mới là phương án ít quyền hơn.

## 3. Khác biệt hệ điều hành: không hoán đổi grant và scope

| Khái niệm | Android | iOS/iPadOS |
|---|---|---|
| Đối tượng picker trả về | Thường **content URI** qua Intent/ActivityResultContract | **URL**, có thể là **security-scoped URL** |
| Cơ chế quyền | URI permission flags do OS grant cho app, có thể persist khi được hỗ trợ | Sandbox extension/security scope; gọi start/stop và có thể tạo bookmark |
| Đọc tệp | ContentResolver input stream/file descriptor | Foundation FileHandle/URL, UIDocument, NSFileCoordinator |
| Ghi tệp | ContentResolver output stream/file descriptor nếu provider hỗ trợ | File coordination/UIDocument/export URL |
| Đường dẫn tuyệt đối | Không bảo đảm có hoặc có ý nghĩa | URL file có thể là cloud-coordinated/ngoài sandbox, không lưu trần vĩnh viễn |
| Lâu dài | takePersistableUriPermission **khi grant cho phép** | Bookmark data/security scope + resolve/re-authorization theo API |
| Tệp bị chuyển/xóa | Persisted grant không cứu URI đã invalid | Bookmark có thể stale/không resolve, cần user chọn lại |
| Cloud provider offline | Có thể throw/null stream/metadata chưa có | File Provider/iCloud có thể cần download/coordination, không có file ngay |
| Quota | Grants persisted có giới hạn; Photo Picker media grants có limit riêng | Số resources security-scoped mở cùng lúc có giới hạn tài nguyên |
| Vòng đời | URI grant không đồng nghĩa DB đã lưu | Scope start không đồng nghĩa file copy/commit thành công |

### 3.1. URI/URL là tên định danh, không phải ownership

~~~text
Android:
  content://com.android.providers.downloads.documents/document/...
  Không phải: /storage/emulated/0/Download/file.pdf

iOS:
  Security-scoped file URL từ Files provider.
  Có thể trỏ tới tài liệu remote/offline placeholder.
  Không phải path được phép đọc mãi trong mọi process.

Cả hai:
  Picker selection -> capability -> I/O -> validation -> commit.
  Không có bước nào tự cấp quyền vượt phạm vi đã chọn.
~~~

### 3.2. Quyền theo thao tác

- **READ**: đọc tệp user đã cấp; không suy quyền WRITE.
- **WRITE**: phải được OS/provider cho phép, khác với khả năng mở tệp để xem.
- **CREATE**: tạo document được user chọn vị trí, không có nghĩa sửa mọi tệp trong thư mục cha.
- **TREE**: quyền với cây được chọn (và child documents theo provider), không có quyền mọi thư mục của thiết bị.
- **SHARE**: bên nhận được quyền tạm thời với **URI/URL được chia sẻ**, không phải toàn bộ files của app.
- **PERSIST**: kéo dài một scope/grant theo điều kiện API, **không ngăn user xóa tệp hoặc thu hồi**.

## 4. Bài toán xuyên suốt FieldNotes và ranh giới tin cậy

Giả định FieldNotes có ghi chú **N-102** và người dùng muốn đính kèm **bien-ban-kiem-tra.pdf** được lưu ở nhà cung cấp tùy chọn (Downloads, Drive, Files hoặc iCloud Drive).

### 4.1. Yêu cầu nghiệp vụ

1. Người dùng nhấn **“Đính kèm tài liệu”** và chọn một PDF.
2. App chỉ đọc **tệp được chọn**, không quét các tài liệu khác của user.
3. App tạo **bản sao riêng tư để dùng offline**; kích thước/loại file cần được kiểm.
4. Trong lúc nhập, UI có tiến trình **Đang nhập**, có thể hủy trước commit.
5. Khi file và DB metadata bền vững, UI báo **“Đã lưu trên thiết bị”**.
6. Upload server là tác vụ khác; chỉ báo **“Đã đồng bộ”** sau server ACK được ghi.
7. Nếu tệp gốc bị xóa sau import, bản sao đã lưu **vẫn có thể mở**.
8. Nếu user chọn **“Xuất báo cáo”**, tạo PDF hoàn chỉnh trong app rồi mở picker chọn nơi lưu.
9. Nếu user từ chối picker/hết quyền/provider mất mạng, UI có lỗi rõ, **không tự xin toàn bộ storage**.
10. Khi đổi tài khoản, không để bản sao, metadata, notification hay share URI của account A lộ cho B.

### 4.2. Trạng thái một attachment

~~~text
NotSelected
  -> PickerOpen
      -> Cancelled (không tạo attachment)
      -> Selected(sourceRef)
          -> Reading / CopyingToStaging
              -> ValidationFailed / SourceUnavailable / Cancelled
              -> Staged
                  -> Validated
                      -> CommittingLocalMetadata
                          -> SavedLocally
                              -> OutboxPending
                                  -> ServerAcknowledged
                                      -> Synced

Export flow:
  SourceNoteReady
    -> GenerateReportToPrivateStaging
    -> ValidateReport
    -> PickerChooseDestination
      -> Cancelled / DestinationGranted
          -> CopyToDestination / VerifyIfPossible
              -> Exported / ExportFailedNeedsReview
~~~

**Cancelled** không đồng nghĩa **PermissionDenied**. Nếu user đóng picker không chọn tệp, app không nên báo “Bạn không cho phép truy cập file”. **Selected** không đồng nghĩa **SavedLocally**. Khi copy bị lỗi, giữ/clean staging theo chính sách và không tạo outbox upload tệp thiếu bytes.

### 4.3. Một nguyên tắc kiểm toán

Tệp đã nhập thành công chỉ khi có **cùng attachmentId** liên kết với bản sao **có thể mở lại** và metadata **DB committed**. URI gốc không phải bằng chứng rằng app sẽ đọc được vào tuần sau. Export thành công cũng không đồng nghĩa người dùng đã gửi tệp cho người khác.

## 5. Android scoped storage và SAF: chọn đúng Intent

**Storage Access Framework (SAF)** có từ Android 4.4/API 19 cho việc tương tác documents providers theo lựa chọn user; hành vi bị siết với một số vùng trên Android 11/API 30 trở lên. Nó hoạt động với nhà cung cấp cục bộ hoặc cloud, theo MIME/capability.

| Intent / ActivityResultContract | Dùng khi nào | Quyền/lifetime cần hiểu |
|---|---|---|
| **ACTION_GET_CONTENT / GetContent** | Lấy nội dung để nhập **một lần** | URI grant tạm; không dựa vào persist như OpenDocument |
| **ACTION_OPEN_DOCUMENT / OpenDocument** | Mở một/tập document, có thể cần **giữ tham chiếu** | Có thể persist URI grant do provider/Intent cung cấp |
| **ACTION_CREATE_DOCUMENT / CreateDocument** | User chọn nơi tạo **tệp mới** | Ghi đúng URI đích; provider có thể không hỗ trợ ghi theo mode mong muốn |
| **ACTION_OPEN_DOCUMENT_TREE / OpenDocumentTree** | User chọn **thư mục** để app quản lý bộ files | Scope chỉ cây được chọn, có Android 11+ hạn chế |
| **ACTION_OPEN_DOCUMENT** + MIME *image* | Được phép nếu thật cần document semantics | Với ảnh/video phổ thông, ưu tiên Photo Picker |
| **PickVisualMedia / Android Photo Picker** | Chọn ảnh/video minh chứng | User-selected media grants, không cần quyền đọc cả thư viện |
| **MediaStore** | Thao tác media collection thuộc mục đích khác picker | Permission/model riêng theo OS, không thay SAF |
| **MANAGE_EXTERNAL_STORAGE** | Quản lý file toàn bộ thiết bị trong use case rất đặc biệt | Không phù hợp FieldNotes, Google Play policy nghiêm ngặt |

### 5.1. Android 11+ có các khu vực bị hạn chế

Với target Android 11+ theo quy định áp dụng, **ACTION_OPEN_DOCUMENT_TREE** không cho user chọn một số root volumes và toàn bộ **Download directory** làm cây; **Android/data** và **Android/obb** cũng bị hạn chế. Không xem các vị trí bị mờ trong picker là lỗi UI cần tự bypass bằng hardcoded paths.

**Lưu ý khác biệt:** Không thể chọn **cả thư mục Download** để cấp quyền tree theo quy định trên, **nhưng** chọn **một file đơn lẻ nằm trong Downloads** bằng ACTION_OPEN_DOCUMENT có thể hợp lệ. Không cấm mọi file Downloads chỉ vì không được cấp toàn bộ cây.

### 5.2. Không dùng đường dẫn storage truyền thống

~~~text
SAI:
  val path = uri.path
  val file = File(path!!)
  // Mở /storage/emulated/0/... bằng suy diễn.

ĐÚNG:
  contentResolver.openInputStream(uri)
  contentResolver.openFileDescriptor(uri, "r")
  Query provider metadata qua ContentResolver.
~~~

Một URI từ Google Drive, Downloads, USB hoặc app FileProvider có thể không có path filesystem truy cập trực tiếp. Chuyển URI thành File bằng cách tách chuỗi path không phải “tối ưu hóa” mà là phá abstraction provider.

### 5.3. File manager không phải một app ghi chú thông thường

Đừng xin MANAGE_EXTERNAL_STORAGE, READ_MEDIA_IMAGES hoặc quyền toàn thư viện để import **một tệp PDF user vừa chọn**. Với ảnh/video, Photo Picker thường đủ; với PDF, SAF cho người dùng kiểm soát đúng tài liệu. Quyền broad chỉ cân nhắc khi sản phẩm thật sự cần và policy/OS cho phép, không vì developer muốn tránh picker.

## 6. Android: mở picker bằng Activity Result API

AndroidX **ActivityResultContracts** giúp đăng ký hợp đồng nhận kết quả theo lifecycle, thay cho việc tự quản lý requestCode/onActivityResult thủ công. App dùng Activity/Fragment hoặc Compose. Contract phải phản ánh **mục tiêu dữ liệu**, không phải chỉ vì chúng đều trả về Uri.

### 6.1. Kotlin Compose: chọn một PDF để import

~~~kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AddPdfButton(
    onSelected: (Uri) -> Unit,
    onCancelled: () -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri == null) {
            onCancelled()
        } else {
            onSelected(uri)
        }
    }

    Button(
        onClick = {
            picker.launch(arrayOf("application/pdf"))
        }
    ) {
        Text("Đính kèm PDF")
    }
}
~~~

**Mẫu UI chưa nhập file**: callback chỉ nhận URI rồi chuyển cho owner/repository. Trong app thật, onSelected kiểm quyền, copy qua ContentResolver trên dispatcher I/O, cập nhật trạng thái và tránh giữ job lâu trong Composable khi màn hình bị hủy. User bấm Cancel là nhánh hợp lệ, không cần báo lỗi.

### 6.2. Nhiều định dạng tài liệu

~~~kotlin
val picker = registerForActivityResult(
    ActivityResultContracts.OpenDocument()
) { uri ->
    if (uri != null) {
        // Document import owner xử lý.
    }
}

// Khi user chọn:
picker.launch(
    arrayOf(
        "application/pdf",
        "text/plain",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
)
~~~

Đây là đoạn code **đặt trong ComponentActivity/Fragment ở đúng scope**, không phải file Kotlin độc lập. MIME filter trong picker **không thay validation** khi mở bytes thực.

### 6.3. GetContent khác OpenDocument

~~~kotlin
val getContent = registerForActivityResult(
    ActivityResultContracts.GetContent()
) { uri: Uri? ->
    if (uri != null) {
        // Dùng sớm để copy vào app-private storage.
        // Không kỳ vọng grant có thể persist lâu dài.
    }
}

getContent.launch("application/pdf")
~~~

Nếu chỉ nhập một lần vào staging và không cần mở tài liệu gốc, GetContent có thể phù hợp. Nếu muốn **mở lại cùng document sau restart** và provider hỗ trợ, OpenDocument + persistable URI grant phù hợp hơn. Không gọi takePersistableUriPermission một cách mù cho GetContent.

### 6.4. Multiple selection

~~~kotlin
val openMany = registerForActivityResult(
    ActivityResultContracts.OpenMultipleDocuments()
) { uris: List<Uri> ->
    // Empty list nếu user hủy.
    // Xử lý từng URI, giới hạn tổng count/size.
    // Báo partial failures theo từng attachment.
}

openMany.launch(arrayOf("application/pdf"))
~~~

Không import 200 tệp cùng lúc chỉ vì picker hỗ trợ multi-select. FieldNotes có thể quy định **tối đa 5 tệp/lượt**, kiểm từng stream và cập nhật progress. Không xóa 4 tệp đã lưu chỉ vì tệp thứ 5 cloud provider lỗi, trừ khi có chính sách **all-or-nothing** và rollback thiết kế rõ.

### 6.5. Lifecycle và registration timing

- Đăng ký Activity Result launchers **một lần theo lifecycle**, không tạo khi callback background mới đến.
- Kết quả có thể tới sau configuration change/process restore; owner cần biết **noteId/session gốc**, không gắn nhầm vào ghi chú khác.
- Khi user đổi account/xóa ghi chú lúc picker đang hiện, kết quả đến muộn phải bị **bỏ hoặc quarantine**.
- Không giữ Activity/Context reference trong worker/coroutine dài.
- Nếu picker/provider/OS cancel, không tạo attachment hoặc server outbox.

## 7. Android: URI grant tạm, persistable và thu hồi

Android SAF có thể cấp **URI permission grant** cho tệp/cây user chọn. Quyền này **không đồng nghĩa permanent ownership**; provider có thể bị gỡ, tài liệu xóa/chuyển, app reset hoặc user thu hồi. **Persistable URI permission** dùng khi thật sự cần mở lại URI qua restart.

### 7.1. Chỉ giữ quyền đọc nếu chỉ import

~~~kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri

fun persistReadAccessIfOffered(
    context: Context,
    uri: Uri
): Boolean {
    return try {
        context.contentResolver.takePersistableUriPermission(
            uri,
            Intent.FLAG_GRANT_READ_URI_PERMISSION
        )
        true
    } catch (error: SecurityException) {
        // Provider/result không trao persistable READ grant,
        // hoặc quyền đã bị revoke.
        false
    }
}
~~~

Hàm chỉ gọi với URI từ **ACTION_OPEN_DOCUMENT** hoặc picker có persistable grant khi feature cần giữ nguồn. Nếu FieldNotes **copy vào app-private storage ngay**, thường không cần giữ grant lâu. ActivityResultContract chỉ trả Uri, không cho trực tiếp Intent flags; chỉ xin READ/WRITE **khi thật sự được grant** và bắt SecurityException.

### 7.2. Persist READ không cấp WRITE

~~~text
User chọn N-102-source.pdf bằng OpenDocument.
App được đọc, gọi persist READ.

Sau reboot:
  Có thể mở cùng URI nếu grant còn hiệu lực
  và provider/file vẫn tồn tại.

Không được suy:
  App có quyền ghi đè source.pdf.
  App có quyền đọc file bên cạnh source.pdf.
  App giữ quyền dù tệp bị xóa/move/revoked.
~~~

Nếu cần sửa file gốc, kiểm **write grant và provider capability**. Chỉ gọi takePersistableUriPermission với flags đã được cấp, không luôn OR READ|WRITE. Provider read-only không trở thành writable chỉ vì app xin WRITE.

### 7.3. Kiểm grants đã lưu

~~~kotlin
import android.content.Context
import android.net.Uri

fun hasPersistedReadGrant(
    context: Context,
    target: Uri
): Boolean {
    return context.contentResolver
        .persistedUriPermissions
        .any { grant ->
            grant.uri == target && grant.isReadPermission
        }
}
~~~

**Grant tồn tại không bảo đảm file mở được**. Phải xử lý FileNotFoundException, SecurityException, provider unavailable, cloud offline và I/O. Khi user xóa liên kết hoặc chuyển sang import copy, dùng **releasePersistableUriPermission** đúng flags khi phù hợp; đừng giữ grants không có mục đích.

### 7.4. Lưu URI ra sao?

Với open-in-place, có thể lưu URI string, documentId/attachmentId, account scope, permission mode, provider authority, revision và timestamp trong app-private DB; khi mở lại parse URI và **kiểm grant + thử I/O thật**. Không log raw URI vì có thể chứa định danh user.

Với **import copy**, chỉ giữ app-private attachmentId/path nội bộ; nguồn ngoài sandbox không cần nằm trong backend hoặc logs nếu không phục vụ mục đích.

### 7.5. Khi user xóa/logout

- Dừng job còn trỏ tới URI nguồn và chặn callback đến muộn.
- Cập nhật metadata theo account/session và gỡ liên kết.
- Release persistable grant nếu đã lấy và không còn dùng.
- Xóa bản sao/staging theo retention policy.
- Không để URI nguồn đã chọn ở account A tự mở trong account B.

**Giải phóng grant không tự xóa bản sao nội bộ**, đó là hai tài nguyên khác nhau cần xử lý riêng.

## 8. Android ContentResolver: metadata, MIME và stream

**ContentResolver** truy cập bytes/metadata từ một **content provider**. Tệp có thể ở Download cục bộ, Drive remote, USB hoặc provider độc quyền. Không có guarantee mọi URI hỗ trợ seek, size, rename, thumbnail hay mở trực tiếp từ File(path).

### 8.1. Đọc metadata nếu provider có

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import android.provider.OpenableColumns

data class PickedFileInfo(
    val displayName: String?,
    val reportedSize: Long?,
    val reportedMime: String?
)

fun readPickedFileInfo(
    resolver: ContentResolver,
    uri: Uri
): PickedFileInfo {
    var name: String? = null
    var size: Long? = null

    resolver.query(
        uri,
        arrayOf(
            OpenableColumns.DISPLAY_NAME,
            OpenableColumns.SIZE
        ),
        null,
        null,
        null
    )?.use { cursor ->
        if (cursor.moveToFirst()) {
            val nameIndex = cursor.getColumnIndex(
                OpenableColumns.DISPLAY_NAME
            )
            val sizeIndex = cursor.getColumnIndex(
                OpenableColumns.SIZE
            )
            if (nameIndex >= 0 && !cursor.isNull(nameIndex)) {
                name = cursor.getString(nameIndex)
            }
            if (sizeIndex >= 0 && !cursor.isNull(sizeIndex)) {
                size = cursor.getLong(sizeIndex)
            }
        }
    }

    return PickedFileInfo(
        displayName = name,
        reportedSize = size,
        reportedMime = resolver.getType(uri)
    )
}
~~~

**SIZE có thể null/không chính xác** và MIME chỉ là lời khai từ provider. Display name là **untrusted input**: không ghép thành filesystem path, không chạy như shell command, không render HTML không escape. Repository tự tạo tên local dựa trên **attachmentId**, còn display name (sau sanitize) chỉ để UI.

### 8.2. Copy theo stream với byte limit

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.io.FileNotFoundException

fun copyDocumentWithLimit(
    resolver: ContentResolver,
    source: Uri,
    staging: File,
    maxBytes: Long
): Long {
    require(maxBytes > 0)
    var written = 0L

    try {
        val input = resolver.openInputStream(source)
            ?: throw FileNotFoundException("Document stream unavailable")

        input.use { sourceStream ->
            staging.outputStream().buffered().use { output ->
                val buffer = ByteArray(64 * 1024)
                while (true) {
                    val n = sourceStream.read(buffer)
                    if (n < 0) break
                    if (n == 0) continue

                    if (written > maxBytes - n) {
                        throw IllegalArgumentException(
                            "Document exceeds import limit"
                        )
                    }

                    output.write(buffer, 0, n)
                    written += n
                }
            }
        }
        return written
    } catch (error: Exception) {
        staging.delete()
        throw error
    }
}
~~~

Snippet minh họa **streaming, byte limit, cleanup khi lỗi**, chưa có hash/timeout/cancellation/content validation/DB transaction. Staging phải nằm trong **app-private directory** do repository tạo với ID an toàn, không phải tên file từ provider. Chạy I/O trên dispatcher phù hợp, tránh ANR. Một stream liên tục trả 0 mà không kết thúc cần timeout/cancellation trong production.

### 8.3. Không suy metadata là nội dung thật

Một tệp khai MIME PDF có thể là HTML/ZIP/executable hoặc PDF hỏng. Sau copy, kiểm:
- byte count thực, ngưỡng max và nonempty;
- magic bytes/signature và parser đáng tin, không chỉ filename;
- PDF page/readability, encrypted/password status theo policy;
- zip decompression bomb, nested documents, path traversal khi giải nén;
- checksum/hashing để đối soát upload;
- không tự thực thi macro/script hoặc render tài liệu bằng WebView thiếu sandbox.

**Không đọc nguyên tệp lớn vào RAM** chỉ để thử định dạng. Với PDF/Office cần seek, copy vào staging rồi parse ở nơi có khả năng truy cập File/descriptor ổn định. Nếu provider không có mạng, báo **SourceUnavailable/Retry** thay vì “Bạn từ chối quyền” khi permission vẫn hợp lệ.

### 8.4. Virtual documents và provider-specific data

Một vài documents providers trả tài liệu **ảo** có thể convert sang các MIME khác, không hỗ trợ openInputStream raw file. Nếu cần hỗ trợ, kiểm DocumentsContract.Document.FLAG_VIRTUAL_DOCUMENT và dùng **getStreamTypes/openTypedAssetFileDescriptor** theo loại provider báo. Nếu FieldNotes chỉ import PDF bytes, có thể fallback “Nhà cung cấp chưa xuất PDF trực tiếp; hãy xuất ra PDF rồi chọn lại”. Không lấy URI path làm đường tắt.

### 8.5. Không ghi I/O dài trên UI thread

ContentResolver query/openInputStream có thể gọi cloud provider và block lâu. Dùng coroutine **Dispatchers.IO** (Android), progress, timeout, cancel và bounded concurrency. Nếu user rời màn hình, **durable import owner** phải có policy rõ: hủy import và xóa staging, hoặc tiếp tục trong điều kiện OS cho phép. Không để ViewModelScope job giả “sống qua process death”.

## 9. Android OpenDocumentTree: scope thư mục có giới hạn

Chỉ xin **directory tree grant** nếu người dùng muốn app quản lý nhiều tệp trong **một thư mục cụ thể**. Với chỉ một PDF cho N-102, quyền cả cây là **rộng hơn cần thiết**.

### 9.1. Activity Result tree picker

~~~kotlin
import android.net.Uri
import androidx.activity.result.contract.ActivityResultContracts

val treePicker = registerForActivityResult(
    ActivityResultContracts.OpenDocumentTree()
) { treeUri: Uri? ->
    if (treeUri != null) {
        // Check account/feature still enabled.
        // Persist read/write only when actual grants allow.
        // Use DocumentFile on selected tree.
    }
}

// Khi user bấm "Liên kết thư mục":
treePicker.launch(null)
~~~

Đoạn code nằm **trong Activity/Fragment scope**, không phải top-level expression. Nếu user hủy, không tự giữ quyền cũ hơn cần thiết.

### 9.2. Dùng DocumentFile thay File(path)

~~~kotlin
import android.content.Context
import android.net.Uri
import androidx.documentfile.provider.DocumentFile

fun findReportInSelectedTree(
    context: Context,
    treeUri: Uri,
    reportName: String
): DocumentFile? {
    val tree = DocumentFile.fromTreeUri(
        context,
        treeUri
    ) ?: return null

    // reportName được chuẩn hóa như tên, không phải path.
    return tree.findFile(reportName)
}
~~~

DocumentFile hỗ trợ listFiles/createFile/delete/renameTo tùy provider, nhưng **không tương đương POSIX filesystem**: seek/rename/overwrite/metadata có thể không hỗ trợ; listFiles trên cloud tốn network. Kiểm Document flags và kết quả thực.

### 9.3. Android 11+ vùng bị giới hạn

Không được dùng ACTION_OPEN_DOCUMENT_TREE để xin root internal/SD card được coi đáng tin hoặc **toàn thư mục Download** theo target/OS áp dụng. Android/data và Android/obb cũng bị hạn chế. Nếu user chỉ muốn chọn **một tệp ở Downloads**, ACTION_OPEN_DOCUMENT vẫn có thể phù hợp. Không làm UI “chọn root storage” nhưng chọn button luôn disabled trên OS mới.

### 9.4. Duyệt thư mục lớn

Một thư mục cloud có 10.000 tài liệu có thể làm listFiles block, nghẽn RAM/network và đọc metadata nhạy cảm. Thiết kế **limit count/depth, lazy enumeration, progress/cancel, background thread**. Không upload mọi file khi user chỉ cho xem danh sách. Khi chuyển account hoặc tắt tính năng, release grant đúng lúc.

### 9.5. Write/delete trong cây do user chọn

Chỉ create/delete/rename khi người dùng biết và provider grants hợp lệ. Không xóa cả tree như cache của ứng dụng, không ghi đè file quan trọng chỉ vì tên trùng. Với user-owned documents, xác nhận thao tác destructive và có recovery UX.

## 10. Android Photo Picker: chọn media khác quyền đọc cả thư viện

Khi FieldNotes cần **2 ảnh hoặc một video** làm minh chứng, ưu tiên **Android Photo Picker** (qua ActivityResultContracts.PickVisualMedia/PickMultipleVisualMedia) thay vì READ_MEDIA_IMAGES/VIDEO toàn thư viện nếu không cần scan media library. AndroidX có thể dùng **system picker hoặc fallback thích hợp** tùy thiết bị/versions.

### 10.1. Kotlin PickVisualMedia

~~~kotlin
import android.net.Uri
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

val pickPhoto = registerForActivityResult(
    ActivityResultContracts.PickVisualMedia()
) { uri: Uri? ->
    if (uri != null) {
        // Copy bytes vào app-private staging nếu cần offline.
    }
}

// Khi user nhấn "Thêm ảnh":
pickPhoto.launch(
    PickVisualMediaRequest(
        ActivityResultContracts.PickVisualMedia.ImageOnly
    )
)
~~~

Code này là đoạn Activity/Fragment mẫu; Compose có thể dùng rememberLauncherForActivityResult. Không giả Photo Picker trả raw filesystem path hoặc quyền đọc các ảnh chưa chọn.

### 10.2. Media grants có thời hạn

Theo tài liệu Android, Photo Picker thường cấp quyền truy cập media **tạm thời**, và khi import/upload lâu có thể dùng **takePersistableUriPermission(READ)** cho URI hỗ trợ. **Đừng mặc định mọi fallback picker có cùng semantics**: kiểm API/version/permissions thực, xử lý SecurityException. Android Photo Picker có giới hạn persisted media grants (tài liệu hiện mô tả **5.000**) và hệ thống có thể loại grant cũ khi vượt; không lưu hàng chục nghìn grants thay bản sao local.

### 10.3. Photo Picker không giống ACTION_OPEN_DOCUMENT

- **Photo Picker:** UX tối ưu chọn ảnh/video đã được user cấp, không đọc cả gallery.
- **SAF OpenDocument:** document/file provider với khả năng mở/persist document URI.
- **MediaStore query:** duyệt/chỉnh media collection; quyền/chính sách khác.
- **Camera capture:** có permission/runtime/storage flow khác, không thay selection bằng picker.

Nếu user cần chọn một PDF, **không dùng Photo Picker**; nếu user cần ảnh từ gallery, không xin toàn storage chỉ để lấy 1 ảnh.

### 10.4. Media file có thể là remote/transcoded

Ảnh/video có thể ở cloud provider, đã qua chỉnh sửa hoặc cần transcoding theo phiên bản. MIME và size trước read không chắc tương đương bytes cuối. Tính dung lượng upload/copy theo bytes thực, verify metadata, xử lý cancelled/download unavailable, không upload raw EXIF location nếu không có lý do sản phẩm/consent.

## 11. Android: export PDF qua ACTION_CREATE_DOCUMENT

User chọn **“Xuất N-102-final.pdf”**: app tạo báo cáo hoàn chỉnh **trong app-private staging**, validate rồi mở hệ thống Save As. Android SAF trả **URI của tệp mới** người dùng chọn; không cần ghi vào thư mục Downloads bằng hardcoded path.

### 11.1. Launch CreateDocument

~~~kotlin
import android.net.Uri
import androidx.activity.result.contract.ActivityResultContracts

val createPdf = registerForActivityResult(
    ActivityResultContracts.CreateDocument("application/pdf")
) { destination: Uri? ->
    if (destination != null) {
        // Write fully generated private PDF to destination URI.
    }
}

// Người dùng chọn Xuất báo cáo:
createPdf.launch("N-102-final.pdf")
~~~

Với ACTION_CREATE_DOCUMENT, nếu cùng tên đã tồn tại, system picker có thể **tự thêm số** vào tên tạo mới; không coi đây là overwrite an toàn. **Tên user chọn không nhất thiết là tên cuối** provider tạo, cần đọc metadata nếu muốn hiển thị chính xác.

### 11.2. Ghi stream ra URI đích

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.io.FileNotFoundException

fun exportPdfToUri(
    resolver: ContentResolver,
    generatedPdf: File,
    destination: Uri
) {
    val output = resolver.openOutputStream(
        destination,
        "wt" // Write/truncate khi provider hỗ trợ.
    ) ?: throw FileNotFoundException("Cannot write document")

    generatedPdf.inputStream().buffered().use { input ->
        output.use { target ->
            input.copyTo(target, bufferSize = 64 * 1024)
            target.flush()
        }
    }
}
~~~

**Provider-specific:** mode “wt” có thể không được hỗ trợ; fallback/mode/overwrite phải được thiết kế và test với Files/Drive/Downloads provider thực. Ghi stream ra provider không tự có giao dịch atomic giữa bytes/metadata/DB. Khi stream lỗi, tệp đích có thể **partial**; UI báo **Xuất thất bại/cần kiểm tra tệp đã tạo**, không tự khẳng định tệp đã được xóa sạch. Với provider cho phép đọc lại, thử reopen/check size/hash; nếu không thể verify, minh bạch giới hạn.

### 11.3. Không báo Exported lúc user vừa chọn vị trí

~~~text
PDF content ready (app-private, validated)
    -> User chọn nơi lưu qua picker
    -> DestinationUri granted
    -> Output stream opened
    -> All bytes written and stream closed successfully
    -> Optional verify/readback
    -> Exported

Nếu user Cancel:
    -> Không có file mới được export theo app transaction.
Nếu write fail:
    -> Không báo success; có thể có partial destination.
~~~

Có thể save một copy theo tên khác, nhưng không âm thầm overwrite tài liệu cũ. Nếu user cần sửa báo cáo đã tồn tại, đó là **OpenDocument với write scope**, bài toán khác CreateDocument.

## 12. Android: chia sẻ tệp riêng tư qua FileProvider

Khi FieldNotes có PDF trong app-private directory và user bấm **Chia sẻ**, app khác không thể đọc đường dẫn nội bộ. **FileProvider** sinh content URI và cấp **READ grant tạm** cho app nhận. Đây là luồng share, không phải import và không phải backend upload.

### 12.1. Provider declaration mẫu

~~~xml
<application>
    <provider
        android:name="androidx.core.content.FileProvider"
        android:authorities="com.example.fieldnotes.files"
        android:exported="false"
        android:grantUriPermissions="true">
        <meta-data
            android:name="android.support.FILE_PROVIDER_PATHS"
            android:resource="@xml/file_paths" />
    </provider>
</application>
~~~

Trong build thật, thay authority minh họa bằng authority **duy nhất khớp applicationId** (thường dùng manifest placeholder của Gradle). Cấu hình file_paths.xml là resource ứng dụng chỉ công khai **thư mục chia sẻ tối thiểu**, không công khai root app files. Đây là **mẫu trong bài**, không tạo file XML khác ngoài hai file được giao.

### 12.2. Phạm vi FileProvider paths

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="shareable_reports"
        path="shareable_reports/" />
</paths>
~~~

Directory shareable_reports nên chứa các **bản xuất đã kiểm**, không trộn database/secrets. FileProvider chỉ chỉ định **file nào có thể được chia sẻ**, không cấp quyền đọc toàn bộ storage hoặc mọi file khác của app.

### 12.3. ACTION_SEND với READ grant

~~~kotlin
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun shareReport(
    context: Context,
    reportFile: File
) {
    val uri = FileProvider.getUriForFile(
        context,
        context.packageName + ".files",
        reportFile
    )

    val send = Intent(Intent.ACTION_SEND).apply {
        type = "application/pdf"
        putExtra(Intent.EXTRA_STREAM, uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    context.startActivity(
        Intent.createChooser(send, "Chia sẻ biên bản")
    )
}
~~~

Mẫu giả định reportFile nằm đúng shareable_reports và user có quyền share. Không sinh URI từ path untrusted. Với nhiều recipients/ClipData, cấp grant theo contract, test với ứng dụng nhận. Không dùng file:// URI/Uri.fromFile để share ra app khác; content URI grants mới giải quyết quyền theo phạm vi.

### 12.4. Share không xác nhận bên nhận đã gửi

Mở share sheet thành công **không có nghĩa** app nhận đã upload hoặc người dùng phía kia đã đọc. Không gán Synced/Delivered khi ACTION_SEND chooser đóng. Nếu FieldNotes cần audit gửi báo cáo, đó là workflow server/email riêng với acknowledgement thực.

### 12.5. Vòng đời tệp tạm chia sẻ

Tệp shareable có thể là bản sao tạm theo retention; không xóa ngay khi chooser đóng (app nhận có thể chưa đọc), cũng không giữ mãi. Thiết kế cleanup TTL, user intent, tránh lộ bản sao nhạy cảm trong cache không kiểm soát.

## 13. Android: import offline-first không nhầm URI với attachment

Nếu FieldNotes chỉ lưu content URI vào database rồi coi đó là attachment, nó có thể **không mở được offline** khi cloud provider thiếu mạng hoặc grant bị thu hồi. Phương án phù hợp cho phiếu N-102 là **copy và validate tệp vào app-private staging**.

### 13.1. Luồng import

~~~mermaid
flowchart TD
    U["User chọn PDF"] --> P["SAF Document URI"]
    P --> S["ContentResolver stream"]
    S --> B["Private staging file"]
    B --> V{"Validate bytes, size, MIME, parser"}
    V -- "Fail" --> Q["Quarantine/cleanup + error UI"]
    V -- "Pass" --> F["Managed attachment storage"]
    F --> DB["DB metadata + outbox transaction"]
    DB --> L["SavedLocally, offline preview"]
    L --> W["OS-scheduled upload worker"]
    W --> ACK["Server ACK persisted"]
    ACK --> SYNC["Synced"]
~~~

**Source URI chỉ ở đầu pipeline.** Sau import copy, attachment được định danh bằng attachmentId và bản sao riêng, không cần quay lại nhà cung cấp ngoài mỗi lần mở.

### 13.2. Mốc commit

~~~text
T0 User nhấn Đính kèm.
T1 Picker trả URI.
T2 App đọc stream, copy staging.
T3 Bytes validate, hash hoàn tất.
T4 Bản sao chuyển sang managed app file.
T5 DB metadata + outbox commit.
T6 UI báo SavedLocally.
T7 Worker upload cùng operationID ổn định.
T8 Server ACK được ghi local.
T9 UI báo Synced.

Không báo SavedLocally tại T1/T2.
Không báo Synced tại T7 nếu chưa ACK.
~~~

### 13.3. Filesystem và DB không chung một transaction

DB transaction không rollback file copy/rename. Một chiến lược:
1. viết staging file theo UUID nội bộ;
2. hash/validate, đảm bảo durability theo yêu cầu hệ điều hành;
3. chuyển file trong cùng managed volume phù hợp;
4. commit metadata + outbox;
5. lỗi giữa chừng → quarantine/NeedsReconciliation;
6. app restart → quét orphans trong phạm vi app, đối chiếu DB theo attachmentId;
7. không xóa nguồn user-owned vì import copy thất bại.

**Không hứa mọi file move đều atomic**, nhất là cloud provider. File operations cần thiết kế theo nguồn và test sau power loss/process death.

### 13.4. Metadata minh họa

~~~text
Attachment:
  attachmentId: ATT-N102-01
  noteId: N-102
  accountScope: USER-A
  displayName: bien-ban-kiem-tra.pdf
  mimeValidated: application/pdf
  byteSize: 4200000
  sha256: <digest placeholder>
  localFileKey: attachments/ATT-N102-01.bin
  storageState: SavedLocally
  createdAt: local/server clock theo policy

UploadOutbox:
  operationId: UP-ATT-N102-01
  attachmentId: ATT-N102-01
  status: pending
~~~

ByteSize ở đây là fixture. DisplayName không dùng làm path thực; localFileKey thuộc app. Không gửi filename/URI thô vào analytics nếu không phục vụ mục đích.

### 13.5. Upload resume khác URI grant resume

Khi bản sao đã commit tại T5, WorkManager upload từ app-private storage, **không cần grant URI nguồn**. Nếu process chết trước khi copy hoàn tất, grant tạm có thể mất; khi đó cần user chọn lại hoặc dùng persisted grant hợp lệ, không tự suy WorkManager có quyền mở tài liệu ngoài sau reboot.

## 14. Android: lỗi thực tế và fallback theo nguyên nhân

### 14.1. Provider có metadata nhưng bytes không tải được

UI nói “Không tải được tài liệu từ nhà cung cấp; kiểm tra mạng hoặc tải tệp về thiết bị”. Không hiển thị “Thiếu quyền storage” khi nguyên nhân là cloud offline, không tự xin MANAGE_EXTERNAL_STORAGE.

### 14.2. Tài liệu bị xóa hoặc chuyển chỗ

FileNotFoundException hoặc SecurityException -> **SourceUnavailable / PermissionLost**; user chọn lại. Nếu đã nhập bản sao trước đó, attachment vẫn mở offline theo quyền account.

### 14.3. File khai nhỏ nhưng thực vượt giới hạn

OpenableColumns.SIZE có thể sai. Giới hạn **actual bytes** khi đọc, kiểm disk space, không tải vô hạn. Nếu quá giới hạn, xóa staging và không commit attachment giả.

### 14.4. PDF có mật khẩu, corrupt hoặc sai định dạng

Dùng parser/validation tin cậy, không coi MIME/extension là nội dung thật. Cho người dùng đổi file hoặc nhập password qua flow phù hợp, không log mật khẩu, không thực thi script/macro.

### 14.5. Account đổi khi picker còn mở

Callback được kiểm **selectionSessionId, noteId, accountScope**. Nếu A logout rồi B login, không tự đính tệp đã chọn của A vào B; xóa preview/copy tạm nhạy cảm theo policy.

### 14.6. Hết dung lượng và process death

Disk full giữa chừng hoặc app chết trước DB commit -> **NeedsReconciliation**, không báo SavedLocally. Lúc app mở lại, đối soát staged/managed files với DB, kiểm hash và account ownership; đừng tạo attachment hoàn tất chỉ từ filename tồn tại.

### 14.7. Export provider chỉ cho ghi, không cho đọc lại

Close output thành công là bằng chứng đã ghi stream theo contract, **không tự chứng minh remote file đã verify**. Nếu provider không cho readback, UI nói đúng mức xác nhận; không hứa checksum đã kiểm hoặc xóa partial khi không có bằng chứng.

## 15. iOS: chọn Files/document picker theo nhu cầu

iOS/iPadOS dùng app sandbox; user có thể chọn tài liệu từ **Files, iCloud Drive hoặc File Provider extension**. **SwiftUI fileImporter/fileExporter** dùng cùng nguyên tắc, còn **UIDocumentPickerViewController** phục vụ UIKit và tích hợp chuyên biệt.

### 15.1. Bảng chọn API

| API | Use case | Lưu ý |
|---|---|---|
| **SwiftUI fileImporter** | Chọn một/nhiều documents từ Files | Security-scoped URL, start/stop |
| **SwiftUI fileExporter** | Export FileDocument/Transferable tùy SDK | User chọn đích và provider |
| **UIDocumentPickerViewController** | UIKit import/open/export theo UTType | Copy hoặc open-in-place |
| **UIDocumentBrowserViewController** | App document-based có browser | Không cần cho một attachment PDF |
| **PhotosPicker/PHPicker** | Ảnh/video từ photo library | Không giống Files picker |
| **UIDocument/NSFileCoordinator** | Chỉnh sửa tài liệu ngoài sandbox | Conflict, coordination và scope |
| **UIActivityViewController / ShareLink** | Chia sẻ tài liệu qua app khác | Không phải backend upload |
| **App container** | Giữ copy offline riêng tư | Không cần external security scope |

### 15.2. Dùng UTType

PDF dùng **UTType.pdf**, text dùng **UTType.plainText**. Allowed types giúp picker lọc lựa chọn, nhưng không xác nhận file bytes hợp lệ hoặc parser an toàn. Tệp từ cloud có thể là dữ liệu chuyển đổi.

### 15.3. SwiftUI fileImporter

~~~swift
import SwiftUI
import UniformTypeIdentifiers

struct AddReportView: View {
    @State private var isPicking = false

    var body: some View {
        Button("Đính kèm PDF") {
            isPicking = true
        }
        .fileImporter(
            isPresented: $isPicking,
            allowedContentTypes: [.pdf]
        ) { result in
            switch result {
            case .success(let url):
                // App-level import coordinator sẽ
                // mở security scope trong thời gian copy.
                ImportCoordinator.shared.importPickedUrl(url)

            case .failure(let error):
                ImportCoordinator.shared.reportPickerError(error)
            }
        }
    }
}
~~~

**ImportCoordinator** là type giả định chưa định nghĩa; cần viết implementation và cách dispatch I/O đúng Swift concurrency/actor isolation. fileImporter có overload **onCancellation**: cancel không nhất thiết gọi callback failure. Không giữ URL trong @State rồi tùy lúc dùng mà không mở scope.

### 15.4. Chọn nhiều tệp

SwiftUI fileImporter có **allowsMultipleSelection: true** với overload trả nhiều URLs. Mỗi URL phải được mở scope, giới hạn size/count, validate riêng. Một item lỗi không tự xóa các item đã commit thành công trừ khi product có all-or-nothing policy.

### 15.5. UIKit UIDocumentPickerViewController

~~~swift
import UIKit
import UniformTypeIdentifiers

final class PdfDocumentPickerCoordinator:
    NSObject, UIDocumentPickerDelegate {

    func makePicker() -> UIDocumentPickerViewController {
        let picker = UIDocumentPickerViewController(
            forOpeningContentTypes: [.pdf],
            asCopy: true
        )
        picker.allowsMultipleSelection = false
        picker.delegate = self
        return picker
    }

    func documentPicker(
        _ controller: UIDocumentPickerViewController,
        didPickDocumentsAt urls: [URL]
    ) {
        guard let url = urls.first else { return }
        // Validate account/note/selection session.
        // Copy into app-private staging then validate.
    }

    func documentPickerWasCancelled(
        _ controller: UIDocumentPickerViewController
    ) {
        // Không có attachment, không báo permission denied.
    }
}
~~~

Chọn **asCopy: true** biểu thị mục đích nhập bản sao; **asCopy: false** dùng open-in-place khi thật sự muốn chỉnh tài liệu gốc. Kiểm API/deployment target của project và lifetime URL thực. Không nhầm lựa chọn Files provider với quyền sửa tất cả file ở iCloud Drive.

### 15.6. Provider trả URL nhưng chưa có bytes

File ở iCloud Drive có thể chưa tải local; picker success **không chứng minh copy hoàn tất**. Nếu offline, app có thể phải cho retry hoặc yêu cầu user tải trước. Chỉ báo SavedLocally sau khi bytes đã được copy/validate và DB commit.

## 16. iOS security-scoped URL: mở/đóng đúng vòng đời

FileImporter/document picker trả URL tới tài liệu bên ngoài sandbox. Khi cần truy cập, gọi **startAccessingSecurityScopedResource()** rồi **stopAccessingSecurityScopedResource()** sau khi đọc/ghi. Apple cảnh báo giữ scopes vô hạn có thể leak **kernel resources** khiến app không mở được tài liệu mới trước khi relaunch.

### 16.1. Copy với NSFileCoordinator

~~~swift
import Foundation

enum PickedDocumentError: Error {
    case securityScopeUnavailable
}

func copyExternalDocument(
    from sourceURL: URL,
    to privateStagingURL: URL
) throws {
    let granted = sourceURL.startAccessingSecurityScopedResource()
    guard granted else {
        throw PickedDocumentError.securityScopeUnavailable
    }
    defer {
        sourceURL.stopAccessingSecurityScopedResource()
    }

    let coordinator = NSFileCoordinator(filePresenter: nil)
    var coordinationError: NSError?
    var copyError: Error?

    coordinator.coordinate(
        readingItemAt: sourceURL,
        options: [],
        error: &coordinationError
    ) { coordinatedURL in
        do {
            try FileManager.default.copyItem(
                at: coordinatedURL,
                to: privateStagingURL
            )
        } catch {
            copyError = error
        }
    }

    if let error = coordinationError { throw error }
    if let error = copyError { throw error }
}
~~~

Hàm **minh họa** cho **external-picked URL**. Cần chuẩn bị staging path unique, chạy off main thread, kiểm bytes/size/cancel/error, xử lý provider và DB transaction. Với URL app-private không cần scope, startAccessing có thể trả false dù đọc được; hàm này cố ý chỉ hỗ trợ external URL. NSFileCoordinator giúp đọc nhất quán với file đang được apps khác ghi, không bảo đảm network availability.

### 16.2. Không stop trước khi Task copy xong

~~~text
SAI:
  startAccessing
  Task { copyFileAsync() }
  stopAccessing ngay
  -> Task có thể chạy sau khi scope bị đóng.

ĐÚNG:
  Import owner giữ scope trong toàn bộ thời gian I/O.
  defer/finally release sau khi copy hoàn tất.
  Không giữ scope suốt app session chỉ vì URL còn ở UI.
~~~

### 16.3. Copy, edit in place, preview

- **Import copy:** copy từ external URL vào app-private, release scope, dùng attachment copy.
- **Open in place:** giữ scope khi document editor hoạt động, phối hợp đọc/ghi với NSFileCoordinator hoặc UIDocument, giải quyết conflicts.
- **Preview:** QuickLook/UIDocument cần owner hợp lệ; không để URL security-scoped trần trong view lâu.
- **Export:** tạo file trong app rồi mở picker đích, không nhầm external source URL làm destination.

### 16.4. Scope không là account authorization

OS cho phép mở selected URL **không nghĩa** user FieldNotes đang login đúng account/tenant. Callback muộn sau logout phải bị kiểm accountScope/noteId; không dùng permission OS để vượt business ACL.

## 17. iOS bookmarks: lưu tham chiếu, không lưu raw URL vĩnh viễn

Nếu một feature document-based cần mở lại tệp gốc sau restart, **URL.path từ picker không phải hợp đồng truy cập lâu dài**. Apple khuyến nghị tạo **bookmark** khi quyền phù hợp đang active; lần sau resolve bookmark và **mở lại security scope**. Bookmarks có thể stale hoặc invalid nếu provider mất, file bị move/delete hoặc user thu hồi quyền.

### 17.1. Tạo bookmark data từ external-picked URL

~~~swift
import Foundation

func makePickedDocumentBookmark(
    _ sourceURL: URL
) throws -> Data {
    let granted = sourceURL.startAccessingSecurityScopedResource()
    guard granted else {
        throw PickedDocumentError.securityScopeUnavailable
    }
    defer {
        sourceURL.stopAccessingSecurityScopedResource()
    }

    return try sourceURL.bookmarkData(
        options: [],
        includingResourceValuesForKeys: nil,
        relativeTo: nil
    )
}
~~~

Code này dùng options hỗ trợ iOS; **không copy option chỉ có ở macOS** như withSecurityScope sang project iOS nếu compiler không hỗ trợ. Test restore/bookmark với **iOS deployment target, Files providers và SDK thực**; bookmark lưu thành công không bảo đảm file sẽ tồn tại hoặc khả năng mở lại ở mọi môi trường.

### 17.2. Resolve bookmark và kiểm stale

~~~swift
import Foundation

func resolvePickedDocumentBookmark(
    _ data: Data
) throws -> (url: URL, isStale: Bool) {
    var stale = false

    let url = try URL(
        resolvingBookmarkData: data,
        options: [],
        relativeTo: nil,
        bookmarkDataIsStale: &stale
    )

    return (url: url, isStale: stale)
}
~~~

Sau resolve, caller phải **startAccessingSecurityScopedResource** khi đọc/ghi và stop khi hoàn thành. Nếu stale, thử refresh bookmark khi truy cập còn hợp lệ hoặc yêu cầu **user chọn lại**, không giả cũ vẫn dùng được. Nếu không resolve được, hiển thị trạng thái **LinkedDocumentUnavailable**, không xóa attachment copy trước đó.

### 17.3. Khi nào không cần bookmark?

FieldNotes chỉ muốn copy một PDF làm attachment offline → **không cần giữ external bookmark**. Chỉ dùng nếu ứng dụng phải **giữ liên kết/chỉnh đúng file gốc**. Giữ bookmarks không có mục đích làm tăng privacy exposure và phức tạp account logout/deletion.

### 17.4. Bookmark là dữ liệu nhạy cảm

Bookmark có thể chứa metadata về đường dẫn/provider. Lưu ở storage riêng theo account, mã hóa phù hợp, không log base64 bookmark hoặc upload ngầm tới backend. Khi user xóa liên kết, xóa bookmark/stop access; không sử dụng bookmark account A khi login B.

## 18. iOS Files, iCloud Drive và NSFileCoordinator

Tài liệu được chọn qua Files có thể tồn tại trên iCloud hoặc một File Provider khác, hiện chỉ là placeholder chờ download, đang bị app khác chỉnh sửa hoặc đã chuyển chỗ. **NSFileCoordinator** giúp phối hợp truy cập; **NSFilePresenter** giúp ứng dụng quan sát thay đổi ở tài liệu ngoài sandbox.

### 18.1. Khi nào coordinate?

~~~text
Files provider đang ghi/tải bản mới của báo-cáo.pdf.
FieldNotes muốn copy hoặc chỉnh cùng file.

Không coordination:
  Có thể đọc file giữa chừng hoặc ghi đè phiên bản khác.

Có coordination:
  Hệ thống điều phối đọc/ghi theo provider khả dụng.
  App vẫn phải xử lý network, errors và conflicts.
~~~

Khi import một bản sao, **coordinate READ trong lúc copy** rồi release scope. Khi open/edit in place, dùng **UIDocument hoặc NSFileCoordinator + file presenter** với conflict handling; không tự ghi thẳng lên URL ngoài sandbox từ detached Task tùy tiện.

### 18.2. UIDocument có thể giảm trách nhiệm thủ công

Đối với document editor, **UIDocument** tích hợp file coordination/file presenter và có thể tự quản lý security-scoped URLs trong luồng hỗ trợ. FieldNotes chỉ đính kèm PDF để đọc thì chưa cần một document editor. Nếu feature mở/chỉnh tệp gốc, cần lifecycle open/close, autosave, versions và UI chọn giữ bản nào khi conflict.

### 18.3. Cloud offline và tài liệu chưa materialize

Picker success chỉ có nghĩa user đã chọn URL. Khi copy cần:
- progress “Đang tải tài liệu từ Files/iCloud”;
- chấp nhận provider có thể block/download qua mạng;
- timeout/cancel rõ ràng, không ANR hay block main actor;
- size/hash/content validation sau khi bytes thật có;
- nếu offline, user có thể chọn tệp đã tải local hoặc thử lại sau;
- không báo “permission denied” khi thực chất provider chưa có file.

### 18.4. File bị chuyển/xóa hoặc nhà cung cấp bị gỡ

URL/bookmark có thể không còn hợp lệ. Khi mở lại, thử **coordinated access** và handle errors; không coi bookmark resolve thành công là đủ. Một **bản sao app-private đã commit** vẫn có thể mở độc lập với provider nguồn.

### 18.5. Cloud conflict không được giải bằng ghi đè âm thầm

Nếu hai app cùng sửa cùng tài liệu gốc, cần conflict resolution: tạo bản sao, hỏi user, hợp nhất theo data model hoặc save versions. Không tự “last write wins” khi tài liệu có giá trị pháp lý. Với FieldNotes import copy, không tự push annotation ngược vào tệp của khách hàng.

## 19. iOS fileExporter và chia sẻ báo cáo

Sau khi FieldNotes tạo PDF hoàn chỉnh, người dùng có thể chọn nơi lưu qua **SwiftUI fileExporter** hoặc UI document picker UIKit. Điều này **khác** chia sẻ qua **ShareLink/UIActivityViewController** và khác upload tới backend.

### 19.1. FileDocument minh họa cho một PDF nhỏ

~~~swift
import SwiftUI
import UniformTypeIdentifiers

struct PdfReportDocument: FileDocument {
    static var readableContentTypes: [UTType] { [.pdf] }

    var bytes: Data

    init(bytes: Data) {
        self.bytes = bytes
    }

    init(configuration: ReadConfiguration) throws {
        guard let data = configuration.file.regularFileContents else {
            throw CocoaError(.fileReadCorruptFile)
        }
        self.bytes = data
    }

    func fileWrapper(
        configuration: WriteConfiguration
    ) throws -> FileWrapper {
        FileWrapper(regularFileWithContents: bytes)
    }
}
~~~

Đoạn này hợp với **PDF kích thước nhỏ**, chưa phải đường xử lý PDF 500 MB. Với file lớn, dùng app-private staging/streaming/document representation theo SDK phù hợp, không giữ toàn bộ bytes trong SwiftUI State/Data gây memory pressure. FileDocument object được tạo từ **dữ liệu đã validate của báo cáo**, không nhập untrusted bytes không kiểm soát.

### 19.2. SwiftUI fileExporter

~~~swift
import SwiftUI
import UniformTypeIdentifiers

struct ExportReportView: View {
    @State private var isExporting = false

    // Fixture PDF bytes được tạo trước trong app-private storage.
    @State private var document: PdfReportDocument?

    var body: some View {
        Button("Xuất PDF") {
            isExporting = true
        }
        .disabled(document == nil)
        .fileExporter(
            isPresented: $isExporting,
            document: document,
            contentType: .pdf,
            defaultFilename: "N-102-final"
        ) { result in
            switch result {
            case .success(let url):
                // Kết quả Save As của picker/provider.
                // Không giữ URL trần để truy cập vĩnh viễn.
                ExportCoordinator.shared.didExport(to: url)

            case .failure(let error):
                ExportCoordinator.shared.didFail(error)
            }
        }
    }
}
~~~

**ExportCoordinator** là abstraction giả định; để chạy, view phải được cấp **document đã chuẩn bị** và implementation thực, có xử lý actor/concurrency. Một số overload fileExporter có onCancellation, khi user hủy không coi là lỗi quyền. **Picker callback success không tự xác nhận provider cloud đã upload mọi bytes tới server khác**; UI cần nói đúng mức bảo đảm.

### 19.3. Chia sẻ khác export

- **fileExporter:** user chọn nơi tạo/cất tệp, có kết quả lưu theo API.
- **ShareLink/UIActivityViewController:** user chọn app nhận tệp, không xác nhận bên nhận đã gửi hoặc đọc.
- **Backend upload:** app gửi tệp tới API có authorization, idempotency và server ACK.
- **QuickLook preview:** người dùng xem tài liệu, không sửa/commit nguồn.

Không hiển thị **“Đã gửi cho khách hàng”** ngay khi share sheet mở, hoặc **“Đã đồng bộ”** khi chỉ export file ra Files.

### 19.4. File export hỏng/partial

Dù API chọn nơi lưu, provider có thể đầy disk, hết mạng, từ chối ghi hoặc xung đột tên. Cần xử lý failure/cancel và nếu có thể verify output bytes. Không xóa bản PDF chuẩn bị trong app-private storage trước khi người dùng xác nhận export thành công.

## 20. Ảnh/video trên iOS: PhotosPicker không đồng nhất document picker

Nếu FieldNotes cần **2 ảnh minh chứng** từ Photos library, dùng **PhotosPicker** (SwiftUI) hoặc PHPicker khi phù hợp để user chọn ảnh, không đòi toàn quyền Photos library. **PhotosPicker item transfer/loadTransferable** có mô hình dữ liệu/scope khác URL của Files picker; không gọi startAccessingSecurityScopedResource trên mọi ảnh chỉ vì iOS cũng có security scope cho documents.

### 20.1. Bảng khác nhau

| Nhu cầu | iOS | Android |
|---|---|---|
| Chọn PDF từ Files/Drive | fileImporter/UIDocumentPicker | SAF OpenDocument/GetContent |
| Chọn ảnh từ Photos | PhotosPicker/PHPicker | Android Photo Picker/PickVisualMedia |
| Quản lý ảnh toàn thư viện | PhotoKit authorization theo feature | MediaStore/READ_MEDIA theo OS/feature |
| Xuất PDF mới | fileExporter | CreateDocument |
| Chỉnh trực tiếp external document | Security scope + UIDocument/coordination | OpenDocument URI WRITE grant/provider |
| Chia sẻ PDF app-private | ShareLink/UIActivityViewController | FileProvider + ACTION_SEND |

### 20.2. Least privilege cho ảnh riêng tư

Ảnh có thể chứa **EXIF GPS, mặt người, thiết bị công trường, thông tin hợp đồng**. Khi user chỉ chọn 2 ảnh, đừng tự thu cả thư viện hoặc upload EXIF không liên quan. Khi import xong, đưa ảnh vào account-scoped attachment storage, chỉ sync sau user action và privacy policy.

### 20.3. Permission bị từ chối không được khóa toàn app

Nếu user không cho full Photos library access, vẫn có thể dùng system picker theo khả năng OS hoặc nhập tài liệu PDF từ Files. Đừng dùng một lời nhắc “Cho phép toàn bộ ảnh để tiếp tục” cho tính năng chỉ cần hai ảnh; kiểm khác biệt giữa picker grants và API duyệt library.

## 21. FileAccessCoordinator: chia sẻ nghiệp vụ, giữ adapter OS riêng

Android và iOS không có cùng cơ chế quyền tệp; nhưng quy tắc **import, validate, commit local, export và sync** có thể thống nhất. Với Kotlin Multiplatform, Flutter, React Native hay hai ứng dụng native, chia sẻ contract/UX/tests, còn **ContentResolver/URI grants** và **security-scoped URL/NSFileCoordinator** do adapters native sở hữu.

### 21.1. Kiến trúc theo trách nhiệm

~~~mermaid
flowchart TD
    UI["User chọn Đính kèm / Xuất"] --> PICK["Native picker"]
    PICK --> SCOPE["ScopedAccess adapter"]
    SCOPE --> STAGE["Private staging"]
    STAGE --> VAL["Byte limit + parser validation"]
    VAL --> REPO["Attachment repository"]
    REPO --> DB["Local DB + outbox"]
    DB --> WORK["OS-scheduled upload"]
    WORK --> API["Authenticated backend"]
    REPO --> EXP["Native export / share"]
    EXP --> DEST["User-selected destination"]
~~~

Native picker quản lý lifecycle/selection callback; scoped adapter quản lý quyền READ/WRITE và scope; AttachmentRepository sở hữu app-private file/DB; upload worker chỉ dùng **local validated copy**, không đòi picker hoặc nguồn cloud còn hoạt động.

### 21.2. Domain contract độc lập nền tảng

~~~kotlin
data class AttachmentSelection(
    val selectionId: String,
    val noteId: String,
    val accountScope: String,
    val expectedMime: String,
    val createdAtMillis: Long
)

sealed interface ImportOutcome {
    data class SavedLocally(
        val attachmentId: String,
        val byteSize: Long,
        val checksum: String
    ) : ImportOutcome

    data class Cancelled(
        val selectionId: String
    ) : ImportOutcome

    data class Failed(
        val selectionId: String,
        val reason: ImportFailure
    ) : ImportOutcome
}

enum class ImportFailure {
    PERMISSION_LOST,
    SOURCE_UNAVAILABLE,
    UNSUPPORTED_FORMAT,
    FILE_TOO_LARGE,
    STORAGE_FULL,
    ACCOUNT_CHANGED,
    INTEGRITY_FAILURE
}
~~~

Đây là **contract**, không là implementation Android/iOS. Không gửi Android URI sang iOS hoặc iOS bookmark sang server như thể đó là một file có thể truy cập trên hệ thống khác.

### 21.3. Các bất biến quan trọng

1. Không đính attachment thuộc tài khoản A vào tài khoản B sau late picker callback.
2. Không báo SavedLocally chỉ từ URI/URL picker trả.
3. Không báo Synced nếu chưa ghi server ACK.
4. Không đọc thêm file ngoài phạm vi user chọn.
5. Không biến displayName của provider thành local path/shell command.
6. Không giữ quyền nguồn khi feature đã hoàn thành import copy.
7. Không tự ghi đè/xóa tệp gốc của user trong luồng import copy.
8. Không upload bytes chưa validate hoặc vượt size policy.
9. Không gửi raw URI/bookmark lên backend như file content.
10. Khi picker callback tới, kiểm selectionId, noteId, accountScope, revision.
11. Khi export fail, không xóa PDF nội bộ đã chuẩn bị.
12. Khi multi-select, thống nhất partial success vs all-or-nothing policy.

### 21.4. Dedupe và idempotency

Một selection có thể được handle lại khi Activity/scene khôi phục. Dùng **selectionId + importOperationId** để không tạo hai attachment từ một thao tác. Nhưng **user chọn cùng tệp hai lần một cách chủ động** vẫn là hai thao tác; không nhất thiết dedupe theo checksum.

### 21.5. Import copy phù hợp sync nền

Luồng đúng: user chọn tệp → native scope đọc/copy staging → validate/commit local → **đóng quyền nguồn** → worker upload private copy → server ACK. Luồng sai là worker sau vài ngày mới mở **external URI/Files URL** đã mất grant và đánh dấu thành công vì một path vẫn nằm trong DB.

## 22. Vòng đời, concurrency và background work

### 22.1. Những scope khác nhau

| Tài nguyên | Owner | Điều kiện kết thúc |
|---|---|---|
| Picker UI | Activity/Fragment/SwiftUI View | User chọn/hủy |
| Selection identity | Import coordinator | Matched callback/invalidation |
| Android URI grant | OS + app | Expire/revoke/release |
| iOS security scope | I/O owner/UIDocument | Sau đọc/ghi, stop |
| Private staging | Attachment repository | Commit/cleanup/reconcile |
| Metadata + outbox | Local DB | Commit/retention |
| Upload worker | OS scheduling + sync layer | Server ACK/cancel |
| Export destination | Native export owner | Stream closed/failed |
| Share grant | OS/share target | Hết grant lifetime |

### 22.2. Không trông cậy detached jobs sống qua process death

**Android ViewModelScope/GlobalScope** không cấp quyền chạy nền bền vững; **WorkManager** có thể upload khi đã có private file nhưng không tạo URI grant mới. **iOS Task.detached** không cấp background execution; một Task dùng external URL sau khi scope bị release có thể fail. Lưu **file thực ở app-private storage trước** và dùng OS-supported background transfer cho sync.

### 22.3. Hai chiến lược import hợp lệ

**Import ngay:** user chọn → copy khi scope active → validate/DB commit → release scope → upload sau.

**Giữ liên kết gốc:** user bật tính năng link source → Android takePersistableUriPermission hoặc iOS bookmark khi hỗ trợ → mỗi lần mở lại thử access thật → nếu stale/revoked/offline thì yêu cầu **Chọn lại**. Không coi link source là bản sao offline.

### 22.4. Cancellation và partial state

~~~text
Cancel picker:
  Không có source, không tạo attachment.

Cancel đang copy:
  Close stream/security scope, cleanup staging.
  Không xóa các attachments đã commit.

Process death:
  Reconcile staging và DB khi app mở lại.
  Không dùng quyền source đã hết một cách âm thầm.

Cancel export:
  Giữ PDF source trong app-private storage.

Export ghi lỗi giữa chừng:
  Destination có thể partial; báo NeedsReview.
~~~

### 22.5. Giới hạn tài nguyên

Với nhiều video/tệp lớn, giới hạn count/total bytes/simultaneous streams/parser threads, có progress và cancellation. Không làm I/O provider trên main thread/actor, không gọi listFiles trên cloud với 50.000 items rồi đợi UI vô hạn.

## 23. Security: tệp user chọn vẫn là dữ liệu không tin cậy

Một tệp do user chọn không mặc định là **an toàn**. Filename, MIME, metadata, PDF/Office parser, cloud provider và share targets đều là bề mặt tấn công.

### 23.1. Threat model

| Nguy cơ | Thiết kế giảm thiểu |
|---|---|
| Filename chứa path traversal/slashes | App tự tạo UUID local filename, sanitize display |
| MIME giả PDF | Kiểm signature, format parser |
| File quá lớn/zip bomb | Streaming byte limit, decompression ratio/count limit |
| Parser bị lỗi/khai tràn RAM | Parser cập nhật, resource budget và quarantine |
| Grant revoked giữa copy | Catch I/O/SecurityException, không commit partial |
| Content URI/URL chứa identifier | Không log raw URI/bookmark |
| iOS scope leak | Mỗi start có stop, defer/finally |
| Account A sang B | Per-account attachment/selection isolation |
| FileProvider cấp root quá rộng | File paths nhỏ, temporary READ |
| Macro/script trong tài liệu | Không execute, dùng parser safe |
| Ghi đè file user | Import copy default, write chỉ khi user chọn |
| Dữ liệu local nhạy cảm | Sandbox + encryption/protection theo policy |
| Backup không phù hợp | Xem file backup/retention/exclusion |
| Analytics lưu tên tệp mật | Redact và retention theo policy |

### 23.2. OS permission khác account authorization

Một user có thể chọn PDF bằng Files, nhưng không có quyền upload PDF đó vào tài khoản doanh nghiệp khác. Ứng dụng phải kiểm **account, tenant, note ACL và data classification** trước commit/upload. OS chỉ trả lời “ứng dụng có thể đọc bytes này không?”, không xác nhận “user có thể đăng nó ở server nào?”.

### 23.3. Không lộ qua preview/metadata

Thumbnail, filename, EXIF GPS và PDF metadata có thể tiết lộ khách hàng. Khi logout, clear sensitive previews/caches; không cho app-switcher/analytics/logs giữ dữ liệu lâu trái policy. Với báo cáo private, cân nhắc lock screen redaction và file protection.

### 23.4. Source không thuộc app

Import copy **không xóa hoặc rename source**. Open-in-place cần write grant, version/conflict control và xác nhận các thao tác destructive. Share app-private file chỉ cấp URI theo scope, không expose toàn bộ app directory.

### 23.5. Dữ liệu offline

App-private storage trên Android/iOS có sandbox nhưng không tự tương đương yêu cầu tổ chức ở mọi mức. Cân nhắc encryption at rest, Android Keystore/iOS Keychain, backup exclusions, retention/account deletion và server authorization. Không hardcode secrets/tài liệu thật trong app resources.

## 24. Đối chiếu Android–iOS: tương đồng ở nghiệp vụ, khác ở API

| Mục đích | Android native | iOS native | Nguyên tắc chung |
|---|---|---|---|
| Chọn PDF một lần | GetContent/OpenDocument | fileImporter/UIDocumentPicker asCopy | Copy riêng khi cần offline |
| Giữ liên kết nguồn | OpenDocument + persisted grant khi có | Bookmark + security scope | Có thể mất quyền, reselect |
| Chọn ảnh | Android Photo Picker | PhotosPicker/PHPicker | Không xin cả thư viện |
| Xuất PDF mới | CreateDocument | fileExporter | Chuẩn bị bản hoàn chỉnh trước |
| Chỉnh tài liệu gốc | OpenDocument WRITE + provider checks | Open in place + NSFileCoordinator/UIDocument | User intent và conflict handling |
| Quản lý thư mục | OpenDocumentTree với restrictions | Document browser/picker scope | Chỉ vùng user cấp |
| Chia sẻ tệp app | FileProvider + ACTION_SEND | ShareLink/UIActivityViewController | Share không là server delivery |
| Đọc metadata | ContentResolver/OpenableColumns | URL resource values/UTType | Metadata untrusted |
| Copy file offline | Input/output streams | File coordination + private copy | Byte limit/hash/DB commit |
| Quyền lâu dài | takePersistableUriPermission | Bookmark + scoped access | Vẫn có thể revoke/moved |
| Cloud offline | Content provider unavailable | File Provider/iCloud placeholder | Không báo false success |
| Background upload | OS worker đọc private copy | OS background transfer từ private copy | Không phụ thuộc picker UI |
| Account switch | URI/DB owner guard | URL/bookmark/DB owner guard | Không lộ source A cho B |

### 24.1. Những cặp không tương đương

~~~text
Android content URI          != iOS security-scoped URL
Persisted Android URI grant  != iOS bookmark data
FileProvider share URI       != UIDocumentPicker import URL
Android Photo Picker         != SAF OpenDocument
iOS PhotosPicker             != fileImporter
OpenDocumentTree             != permission to scan whole device
CreateDocument URI           != guaranteed atomic export
Picker returned URL/URI      != file fully imported
Share sheet dismissed        != recipient read
SavedLocally                 != Synced
~~~

### 24.2. Framework đa nền tảng vẫn cần native adapter

Một bridge Flutter/KMP/React Native có thể trả URI/URL trừu tượng; nhưng app vẫn cần **Android lifecycle/ContentResolver URI grants** và **iOS security-scoped resources/NSFileCoordinator**. Không dùng một đường API chung giả đồng nhất lifetime, provider errors hoặc quyền WRITE. Unit tests domain có thể share, nhưng hardware/cloud provider tests phải chạy riêng.

### 24.3. Source link hay bản sao là lựa chọn sản phẩm

Nếu phiếu cần **bằng chứng tại thời điểm ký**, import copy + checksum để cố định bản đính kèm phù hợp. Nếu product là một document editor cần live source trên Drive/Files, giữ link/bookmark có ý nghĩa nhưng cần quyền, conflicts, cloud availability và version UX. Không giao quyết định này cho plugin picker mặc định.

## 25. UI, khả năng từ chối quyền và accessibility

### 25.1. Trạng thái lỗi dễ hiểu

| Sự kiện | User-facing state | Không được làm |
|---|---|---|
| User hủy picker | “Chưa chọn tài liệu” hoặc im lặng | Báo permission denied |
| Grant mất | “Không còn quyền truy cập; chọn lại” | Xin all-files access |
| Cloud offline | “Chưa tải được tệp từ nhà cung cấp” | Báo PDF corrupt |
| Size vượt policy | “Tệp quá lớn để nhập” | Tạo attachment 0 B |
| MIME/file hỏng | “Không thể mở định dạng này” | Tin đuôi filename |
| Disk full | “Không đủ dung lượng để lưu bản sao” | Xóa phiếu đã commit |
| Account đổi trong lúc chọn | “Đã hủy đính kèm do phiên thay đổi” | Gắn file vào B |
| Bookmark stale | “Cần chọn lại tài liệu gốc” | Truy cập path cũ mãi |
| Export write fail | “Không thể hoàn tất xuất tệp” | Gọi Exported |
| Export bị hủy | “Đã hủy xuất” | Xóa PDF nội bộ |
| Upload chưa có ACK | “Đã lưu trên máy, chờ đồng bộ” | Báo Synced |

### 25.2. Tiến trình phải theo bước

~~~text
"Đang lấy tài liệu từ nhà cung cấp..."
"Đang sao chép tệp..."
"Đang kiểm tra định dạng..."
"Đang lưu trên thiết bị..."
"Đã lưu trên thiết bị"
"Đang chờ đồng bộ"
"Đã đồng bộ"
"Đang tạo PDF để xuất"
"Đang ghi tệp vào nơi bạn chọn"
"Đã xuất" hoặc "Cần kiểm tra tệp đích"
~~~

Nếu provider không báo size, dùng **indeterminate progress**, không tự hiển thị 100% từ metadata giả. Với VoiceOver/TalkBack, trạng thái phải được đọc bằng text/semantics, không chỉ spinner hay biểu tượng màu.

### 25.3. Cancel không làm mất ghi chú

User đóng picker mà không chọn gì vẫn có thể lưu ghi chú text. Nếu iCloud/Drive chưa đăng nhập, user có thể chọn file local hoặc thêm vào sau. Không bắt người dùng cấp quyền toàn storage/Photos để dùng chức năng chính.

### 25.4. Xác nhận thao tác destructive

Khi user yêu cầu sửa trực tiếp/xóa tài liệu trong directory tree, phải giải thích quyền và hậu quả. **Import copy không tự xóa source**. Export không tự ghi đè file có cùng tên khi API tạo bản mới; nếu cần replace, có xác nhận và version/recovery policy.

### 25.5. Multi-select partial failures

Với 5 PDFs: 3 valid, 1 cloud offline, 1 quá lớn. UI cần nói **3 đã lưu, 2 chưa nhập** theo policy và cho retry chọn lại đúng hai tệp. Không biến tất cả thành một notification “Đã nhập 5 tệp” hoặc bỏ các bản đã commit không có lý do.

## 26. Ma trận kiểm thử Android, iOS và nghiệp vụ

Đây là **kế hoạch kiểm thử**, không phải kết quả đã chạy. Mỗi ca cần build/SDK/device/provider/permission settings, steps, expected, observed và evidence. Tests giả/fake provider chỉ chứng minh domain logic; cần thiết bị thật với Google Drive, Downloads, Files/iCloud hoặc provider doanh nghiệp theo phạm vi được phép.

### 26.1. Android — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **A01** | OpenDocument chọn PDF từ Downloads | ContentResolver đọc bytes; không lấy file path |
| **A02** | User Cancel picker | Không có attachment hoặc lỗi permission giả |
| **A03** | GetContent một lần, app restart | Không trông chờ persist grant |
| **A04** | OpenDocument takePersistable READ grant hợp lệ | Mở lại URI sau restart nếu nguồn còn |
| **A05** | takePersistableUriPermission không được provider cho | Catch SecurityException, reselect/copy fallback |
| **A06** | Persisted grant nhưng nguồn bị xóa | SourceUnavailable, không hiển thị SavedLocally giả |
| **A07** | Không có WRITE grant, cố ghi tệp gốc | Từ chối, không chỉnh file user |
| **A08** | Provider MIME PDF nhưng bytes không đúng | ValidationFailed, không upload |
| **A09** | Provider SIZE null/sai | Kiểm bytes thực và giới hạn |
| **A10** | PDF 500 MB, copy trên UI thread | Test phát hiện ANR; chuyển sang bounded I/O |
| **A11** | Android 11+ chọn root/Download tree | OS restriction, UI chọn cách khác |
| **A12** | Chọn một file trong Downloads | OpenDocument hợp lệ theo policy |
| **A13** | DocumentFile provider không hỗ trợ rename | Hiện failure, không giả đã đổi |
| **A14** | Photo Picker user chọn 2 ảnh | Chỉ 2 URI, không đọc whole gallery |
| **A15** | Photo Picker media grant hết hạn khi upload trễ | Persist theo API hợp lệ hoặc upload từ private copy |
| **A16** | CreateDocument user Cancel | Không Exported, giữ PDF private |
| **A17** | Output provider lỗi sau khi ghi 40% | Không Exported; cảnh báo partial |
| **A18** | FileProvider share qua app mail | Temporary READ URI, không raw file:// |
| **A19** | App logout A, callback picker tới B | Không đính file A vào B |
| **A20** | Process kill giữa staging và DB commit | Startup reconciliation, không fake SavedLocally |

### 26.2. iOS — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **I01** | fileImporter chọn PDF local Files | Scope active khi copy, private attachment valid |
| **I02** | User Cancel Files picker | Không tạo attachment/permission error |
| **I03** | iCloud URL chưa tải bytes, offline | SourceUnavailable/retry, không false save |
| **I04** | Security scope start success | stop được gọi khi I/O kết thúc |
| **I05** | Security scope leaked qua 50 imports | Test phát hiện resource leak, cleanup đúng |
| **I06** | Task được launch rồi scope đóng sớm | Test phát hiện race và sửa lifetime |
| **I07** | Bookmark resolve sau restart | Access lại theo permission/provider, không tin path trần |
| **I08** | Bookmark stale khi file moved | Rebookmark/reselect, không đọc file sai |
| **I09** | Provider bị gỡ khỏi Files | UI unavailable, giữ imported copies |
| **I10** | asCopy true và nguồn thay đổi sau import | Private copy không tự đổi |
| **I11** | Open in place hai app cùng sửa file | NSFileCoordinator/UIDocument conflict path |
| **I12** | NSFileCoordinator báo lỗi | Có error UI, không tự ghi đè |
| **I13** | File dài 1 GB được đọc vào Data | Test memory pressure, dùng streaming |
| **I14** | fileExporter user Cancel | PDF private vẫn giữ |
| **I15** | fileExporter/provider write fail | Không Exported thành công giả |
| **I16** | ShareLink mở share sheet | Không đánh dấu recipient đã đọc |
| **I17** | PhotosPicker 2 ảnh | Không cần quyền full Photos library |
| **I18** | App chuyển account trong picker | Session guard chặn nhầm attachment |
| **I19** | Apple File Provider trả display name độc hại | Sanitize, local safe filename |
| **I20** | VoiceOver khi cloud offline | Error/progress/nút Chọn lại đọc được |

### 26.3. Nghiệp vụ, offline và bảo mật — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **B01** | Picker trả URI/URL, file chưa copy | Không có SavedLocally |
| **B02** | Copy 100% nhưng parser invalid | Không commit attachment |
| **B03** | File/staging có bytes, DB commit fail | Reconcile, không báo đã lưu |
| **B04** | DB commit và private file hợp lệ | SavedLocally; nguồn bị xóa vẫn mở được |
| **B05** | Outbox pending không có mạng | Không báo Synced |
| **B06** | Server ACK ghi local | Chỉ lúc đó mới Synced |
| **B07** | Upload retry cùng operationID | Không duplicate attachment server |
| **B08** | Process chết sau copy trước outbox | Reconcile đúng orphan/metadata |
| **B09** | User chọn cùng PDF hai lần chủ ý | Theo product policy, không dedupe mù bằng hash |
| **B10** | Tên file có dấu slash/Unicode/traversal | Không dùng trực tiếp làm local path |
| **B11** | File khai nhỏ nhưng stream rất lớn | Dừng ở actual byte limit |
| **B12** | ZIP bomb giả PDF trong file picker | Parser/security checks ngăn |
| **B13** | Cloud provider offline 1 ngày | Không xóa user note, fallback chọn lại |
| **B14** | Account A attachment, B login | Không xem preview/local file của A |
| **B15** | User xóa source file sau import copy | Private attachment vẫn có |
| **B16** | User export xong nhưng share bị hủy | Exported không đồng nghĩa Shared |
| **B17** | Raw URI/bookmark/filename vào analytics | Privacy review block release |
| **B18** | User yêu cầu xóa linked source reference | Release scope/grant và dọn metadata |
| **B19** | Android/iOS bridge trả selected file | Không giả same permissions/lifetime |
| **B20** | Tài liệu có khách hàng nhạy cảm | Access control, backup/retention/data classification |

**Tổng 60 ca**: A01–A20, I01–I20, B01–B20. Đây chỉ là ma trận, **không phải PASS report**. Thêm tests thiết bị/profiles/providers thật theo tổ chức khi release.

### 26.4. Hồ sơ test chuẩn

~~~text
TEST_ID          : FILE-B14
BUILD            : [version]
OS_DEVICE        : [Android/iOS, build]
PROVIDER         : [Downloads/Drive/Files/iCloud]
SOURCE_FIXTURE   : benign PDF, 2 MB
NOTE             : N-102
ACCOUNT_BEFORE   : USER-A
ACCOUNT_AFTER    : USER-B
ACTION           : Pick from A -> logout -> callback B
EXPECTED         : no B attachment, no A preview
OBSERVED         : [điền sau khi chạy]
EVIDENCE         : redacted local DB, UI capture, safe logs
STATUS           : NOT_RUN
~~~

Không lưu raw file nội bộ, token provider hay thông tin khách hàng trong test report nếu không có lý do và kiểm soát riêng.

### 26.5. Test giả và thực khác nhau

Unit fake ContentResolver/URL scope có thể test callback, dedupe/ACL/staging; **không chứng minh cloud provider sẽ có bytes offline hoặc security-scoped bookmarks luôn resolve**. Instrumentation/physical tests phải kiểm real picker, providers, OS restrictions, app restart, account switch, cancellation và storage-full (trong môi trường test an toàn).

## 27. Bài tập FieldNotes: nhập, mở lại và xuất tài liệu theo phạm vi

### 27.1. Dữ kiện và chính sách chung

FieldNotes cho phép người dùng **USER-A** đính tài liệu vào ghi chú **N-102** và xuất báo cáo PDF. Tất cả tệp/ID trong bài là fixture **giả định**; không dùng file thật của người học.

**Quy tắc đã cho:**
- Android dùng SAF và Android Photo Picker theo loại tệp; iOS dùng Files picker/SwiftUI fileImporter hoặc PhotosPicker theo loại.
- File import được **copy vào app-private storage**, không chỉnh file nguồn.
- Mỗi file hợp lệ có **một attachmentId** và **một upload outbox operationId** sau local commit.
- Giới hạn mỗi attachment là **12 MiB**, tính bằng actual bytes (1 MiB = 1.048.576 bytes).
- Một file chỉ trở thành **SavedLocally** sau khi bytes đầy đủ, validation và DB commit thành công.
- Một file chỉ thành **Synced** khi server ACK ghi local; không suy từ enqueue.
- User có thể Cancel picker; đó không phải permission denial.
- **Các ca A, B, C độc lập**; không cộng dồn kết quả hoặc trạng thái giữa các ca.

### 27.2. Ca A — nhập năm tài liệu, hai lỗi khác nhau

USER-A đang mở **N-102**, chọn **5 PDFs** bằng system picker. Các kết quả sau được cho sẵn:

| Tệp | Actual bytes | Tình trạng nguồn và validation | DB/outbox |
|---|---:|---|---|
| **F1: inspection.pdf** | **2 MiB** | Stream đọc đủ, PDF hợp lệ | Commit thành công |
| **F2: checklist.pdf** | **3 MiB** | Stream đọc đủ, PDF hợp lệ | Commit thành công |
| **F3: photos-report.pdf** | **5 MiB** | Stream đọc đủ, PDF hợp lệ | Commit thành công |
| **F4: large-annex.pdf** | **14 MiB** | Stream có bytes nhưng vượt max 12 MiB | Không commit |
| **F5: cloud-only.pdf** | Không biết | Cloud provider offline, không mở được stream | Không commit |

**Không có server ACK nào trong Ca A.** Người dùng chưa logout và chưa chọn lại các file lỗi. Chính sách là **partial success**: file nào hợp lệ/commit xong được giữ, file lỗi không rollback file hợp lệ khác.

**Câu hỏi Ca A:**
1. Có bao nhiêu tệp SavedLocally?
2. Tổng dung lượng các attachment hợp lệ bằng bao nhiêu MiB và bytes?
3. Có bao nhiêu upload outbox operations pending theo quy tắc bài?
4. Có tệp nào được gọi Synced chưa?
5. F4 là lỗi permission hay size? F5 là lỗi permission hay provider availability?
6. Có được lấy filename của F5 làm bằng chứng file đã import không?
7. Nếu UI đang ở 60% progress của F4 rồi quá max bytes, phải hiển thị gì?
8. Android/iOS nên mở lại F5 bằng cách nào khi user có mạng hoặc quyền nguồn mất?

### 27.3. Ca B — đã nhập bản sao nhưng nguồn bị xóa

Đây là ca **độc lập**. USER-A chọn **bien-ban-kiem-tra.pdf** từ một provider cloud. App đã copy đủ **4 MiB**, verify sha256, commit **ATT-N102-1** và outbox **UP-ATT-N102-1** vào local DB. **Chưa có server ACK**. Sau đó:

~~~text
T0 User chọn file gốc qua picker.
T1 File được copy/validate/DB commit -> SavedLocally.
T2 Android: user xóa document nguồn trên Drive.
   iOS: user move document nguồn trên Files provider
   làm bookmark cũ không resolve được.
T3 Mạng bị ngắt.
T4 User mở lại ATT-N102-1 khi đang offline.
T5 User yêu cầu "Mở lại tài liệu gốc".
~~~

**Câu hỏi Ca B:**
1. Ở T4, app có nên mở được bản attachment riêng không?
2. Android persisted URI grant nếu còn record có cứu source đã xóa không?
3. iOS bookmark resolve stale/failed có tự mất bản sao private không?
4. Ở T5, UI cần xử lý ra sao nếu không truy cập nguồn được?
5. Có được xóa ATT-N102-1 vì source bên ngoài biến mất không?
6. Khi mạng trở lại, worker upload tệp nào?
7. Từ SavedLocally tới Synced cần bằng chứng gì?

### 27.4. Ca C — xuất một PDF bị gián đoạn và đổi tài khoản

Ca này **không kế thừa A/B**. FieldNotes đã tạo **N-102-final.pdf** kích thước **8 MiB** trong app-private storage, hash đã validate. USER-A mở **Save As** chọn cloud provider và nhận destination URI/URL có write scope đúng. Provider báo lỗi khi app đã cố ghi **6 MiB** trong số 8 MiB; **không xác nhận tệp đích đầy đủ**. Sau đó USER-A logout và USER-B login trên cùng thiết bị.

**Câu hỏi Ca C:**
1. Theo bytes được cho, ứng dụng đã cố ghi bao nhiêu phần trăm PDF trước lỗi?
2. Có được báo **Exported** hoặc **Synced** không?
3. Có được xóa private PDF vì đã “gửi được 6 MiB” không?
4. App có được tự ý overwrite file cùng tên ở cloud provider khi retry không?
5. Nếu USER-B nhấn “Xem báo cáo xuất gần đây”, có được xem tài liệu USER-A không?
6. Nếu user chỉ muốn chia sẻ cho app mail, nên dùng API nào trên Android/iOS thay vì Save As?
7. Sự kiện share sheet đóng có đủ bằng chứng email đã gửi không?
8. Nếu provider chỉ cho phép WRITE mà không cho READ để verify, UI nên dùng trạng thái gì sau một lần ghi **thành công** trong biến thể thử khác?

### 27.5. Yêu cầu thực hành tổng hợp

Ngoài trả lời ba ca, hãy nộp:
1. Sơ đồ lựa chọn Android OpenDocument/GetContent/CreateDocument/OpenDocumentTree/Photo Picker.
2. Bảng đối chiếu iOS fileImporter/fileExporter/UIDocumentPicker/PhotosPicker.
3. Code Android activity-result callback gắn selection session.
4. Mẫu ContentResolver stream với maxBytes và cleanup.
5. Phương án persist READ grant Android chỉ khi có use case dài hạn và grant hợp lệ.
6. Mẫu Swift start/stop security scope và file coordination.
7. Giải thích bookmark stale và cách user chọn lại.
8. Thiết kế import copy vs edit-in-place với hành vi nguồn cập nhật.
9. Tách app-private attachment, source URI/URL và export destination.
10. Mô hình DB/outbox và idempotency khi upload retry.
11. Tính phép cộng MiB/bytes của Ca A, phân biệt provider availability vs permission.
12. Tính tỷ lệ Ca C và thiết kế UI ExportFailedNeedsReview.
13. Chọn ít nhất **12 test cases** từ mục 26, có Expected/Observed và evidence.
14. Nêu hai tình huống Android 11+ directory restrictions khác việc chọn file đơn lẻ.
15. Viết threat model filename/mime/zip bomb/shared URI/lockscreen.
16. Thiết kế fallback khi user từ chối picker hoặc provider offline.
17. Phân biệt app-private save, export, share và server sync.
18. Đề xuất policy giải phóng grants/bookmarks khi logout/xóa tài liệu.
19. Chứng minh plugin đa nền tảng không thay native scope/lifecycle.
20. Viết ít nhất 10 release gates ngăn rò dữ liệu và sai trạng thái.

### 27.6. Tiêu chí đáp án

Không cộng dồn các ca. Ở A, **chỉ ba PDF đã copy, validate và commit** thành attachment. Ở B, bản sao private đã commit độc lập với source. Ở C, **attempted bytes không bằng completed export**, và logout phải bảo vệ dữ liệu private. Đề không đưa số lần retry, server ACK hay thời gian provider sync; không tự bịa những kết quả đó.

## 28. Đáp án tham khảo và thang đánh giá

### 28.1. Ca A: ba bản sao hợp lệ, hai lỗi độc lập

| Chỉ tiêu | Đáp án |
|---|---|
| **SavedLocally** | **3 attachments**: F1, F2, F3 |
| **Valid file total** | **2 + 3 + 5 = 10 MiB** |
| **Valid file bytes** | **10 × 1.048.576 = 10.485.760 bytes** |
| **Upload outbox pending** | **3 operationIds** |
| **Synced** | **0** vì chưa có server ACK |
| **F4 error** | **FileTooLarge**: 14 MiB vượt max 12 MiB |
| **F5 error** | **SourceUnavailable/ProviderOffline**, không tự coi permission denied |
| **No imported file** | F4 và F5, không có metadata SavedLocally |

Với F4, dừng streaming khi vượt limit, cleanup staged bytes và UI “Tệp vượt giới hạn 12 MiB”, không dùng percent progress để hứa đã lưu. Với F5, khi có mạng, cho retry import nếu nguồn còn grant/URL hợp lệ; nếu permission đã mất hoặc provider changed, **user chọn lại**. Tên file từ picker không tạo file content.

### 28.2. Ca B: bản sao sống độc lập với nguồn

**T4:** ATT-N102-1 là private validated copy **4 MiB** đã commit, nên vẫn mở được offline nếu app storage/account hợp lệ, dù nguồn đã bị xóa/move.

**Android:** persisted grant chỉ duy trì quyền với URI còn hợp lệ, **không tái tạo file gốc** nếu tài liệu bị xóa/chuyển.

**iOS:** bookmark stale/failed không xóa bản sao app-private. Ở T5, app báo **“Không thể mở nguồn; chọn lại tài liệu”**, không tự đọc path cũ. Không xóa ATT-N102-1 chỉ vì external document biến mất; giữ theo retention/user choice.

**Sync:** worker tải lên từ **private ATT-N102-1**, không cần source grant. Chỉ khi server ACK được ghi local mới được đổi Synced; trước đó state vẫn SavedLocally/OutboxPending.

### 28.3. Ca C: 6 trên 8 MiB chưa phải export hoàn thành

**Phép tính:** **6 ÷ 8 × 100% = 75%** bytes đã được app cố ghi theo đề, **không phải 75% dữ liệu đã được provider commit bền vững**.

Do write fail và không có verify, trạng thái đúng là **ExportFailedNeedsReview**. Không báo Exported hay Synced; không xóa private PDF 8 MiB. Destination trên provider có thể partial hoặc rollback theo provider, **không tự khẳng định một trong hai**.

User muốn retry có thể chọn vị trí mới, lưu bản có tên khác hoặc xử lý overwrite theo API/explicit confirmation. Không tự ghi đè tài liệu cũ. Khi USER-B login, không được xem report của A: local attachment/export metadata, cache, recent list và share URI phải tách account.

**Chia sẻ:** Android dùng FileProvider + ACTION_SEND, iOS dùng ShareLink/UIActivityViewController. Share sheet đóng **không xác nhận mail đã gửi hay người nhận đã đọc**. Trong biến thể write success nhưng provider **không cho readback**, UI chỉ nói trạng thái đã ghi theo kết quả API/provider; không tự gắn nhãn **VerifiedExport** nếu chưa kiểm.

### 28.4. Tóm tắt đáp án

~~~text
Ca A:
  5 selected
  3 valid/committed
  2 not imported
  10 MiB = 10.485.760 bytes
  3 outbox pending, 0 Synced

Ca B:
  ATT-N102-1 private copy = 4 MiB, SavedLocally
  Source deleted/moved -> source link unavailable
  Private copy can still open offline
  Upload from private copy, Synced only after server ACK

Ca C:
  8 MiB private PDF generated
  6 MiB attempted write -> 75% attempted
  Provider failed -> 0 confirmed complete exports
  Keep private PDF; account B cannot access A
  Share sheet is not proof of recipient delivery
~~~

### 28.5. Thang đánh giá

| Nhóm | Trọng số | Đạt khi |
|---|---:|---|
| **API picker/permissions** | 20% | Chọn đúng SAF/Photo Picker/fileImporter/bookmarks |
| **Scoped access/lifecycle** | 20% | Persist/start-stop/coordination và stale grant |
| **Offline data correctness** | 25% | 3/10 MiB, 0 Synced, source-copy độc lập |
| **Export/sharing correctness** | 15% | 75% attempted không là Exported; share != send |
| **Privacy/account/security** | 10% | Không lộ A sang B, input untrusted |
| **Testing/accessibility** | 10% | Expected/Observed, cloud/device thực, fallback |

Tổng **100%**. Một bài không đạt nếu mặc định **picker chọn URI = file đã lưu**, xóa bản sao private khi nguồn bị xóa hoặc để USER-B xem tài liệu đã nhập bởi USER-A.

## 29. Anti-patterns cần tránh

1. **Xin MANAGE_EXTERNAL_STORAGE** chỉ để import một PDF user chọn.
2. **Xin quyền toàn thư viện ảnh** chỉ để chọn hai ảnh minh chứng khi Photo Picker đủ.
3. **Coi URI từ SAF là path filesystem thực** rồi dùng File(uri.path).
4. **Parse content URI để tìm /storage/emulated/0** rồi đọc bằng File trực tiếp.
5. **Coi GetContent grant là persistable OpenDocument grant** trên mọi provider.
6. **Gọi takePersistableUriPermission với WRITE** dù chỉ được cấp READ.
7. **Coi persisted URI grant là quyền vĩnh viễn** dù source bị move/delete.
8. **Giữ toàn bộ URI grants không có mục đích**, không release khi xóa liên kết.
9. **Cho OpenDocumentTree quét root storage/Download** trên target Android 11+ như thể không có restrictions.
10. **Dùng directory tree grant** để đọc một tệp khi quyền đó quá rộng.
11. **Giả DocumentFile luôn hỗ trợ rename/overwrite/seek như POSIX**.
12. **Query listFiles hàng chục nghìn entries trên UI thread**, gây ANR/cloud abuse.
13. **Tin OpenableColumns.SIZE là bytes thật** và bỏ giới hạn stream.
14. **Tin MIME/extension PDF là nội dung an toàn**, không parser validation.
15. **Ghép displayName của provider vào local path**, gây path traversal/collision.
16. **Đọc toàn bộ file vài GB vào memory** chỉ để import một attachment.
17. **Bỏ qua virtual documents**, crash khi provider không có raw input stream.
18. **Dùng raw file:// hoặc Uri.fromFile để chia sẻ** thay FileProvider.
19. **Cấu hình FileProvider path root quá rộng**, mở file secrets cho share targets.
20. **Chia sẻ FileProvider URI không cấp READ grant** hoặc cấp WRITE ngoài ý user.
21. **Xem ACTION_SEND share chooser đóng là file đã gửi/được đọc**.
22. **Ghi ra CreateDocument URI mà không close/kiểm lỗi output stream**.
23. **Tự overwrite tài liệu user chọn** khi API CreateDocument vốn tạo file mới.
24. **Coi output stream closed là cloud file đã được verify hash** trên mọi provider.
25. **Báo SavedLocally ngay khi picker trả URI**, chưa copy/validate/commit.
26. **Báo Synced khi worker enqueue**, chưa có server ACK.
27. **Không reconcile staged/orphan files sau process death**, tạo records trỏ file mất.
28. **Không cleanup partial staging khi user Cancel** khiến đầy storage.
29. **Xóa nguồn tài liệu sau import copy** dù user không yêu cầu.
30. **Để picker callback sau logout đính file của A vào B**.
31. **Dùng UIDocumentPickerViewController như quyền đọc toàn iCloud Drive**.
32. **Lưu URL.path từ Files provider làm reference vĩnh viễn**, bỏ bookmarks.
33. **Gọi startAccessingSecurityScopedResource nhưng không stop**, leak kernel resources.
34. **Start scope, launch detached Task rồi stop ngay**, task mất quyền trước khi đọc.
35. **Coi bookmarkData resolve được là chắc file còn**, bỏ xử lý stale.
36. **Dùng macOS-only bookmark options trong code iOS** không kiểm SDK.
37. **Không dùng NSFileCoordinator/UIDocument khi edit external file**, làm xung đột.
38. **Tự viết đè document iCloud trong lúc app khác sửa**, không conflict UX.
39. **Coi fileImporter success là cloud bytes đã có offline**.
40. **Dùng PhotosPicker như Files picker hoặc ngược lại** cho sai media/content type.
41. **Lưu raw URI/bookmark/filename nhạy cảm trong analytics** không có privacy review.
42. **Sử dụng app-private attachment của account A trong B** do cache không scope.
43. **Dùng picker result làm căn cứ cấp quyền server** không xác thực tenant/ACL.
44. **Đặt tất cả file trong backup không có retention policy** dù dữ liệu bí mật.
45. **Coi workflow Share/Export/Upload là một trạng thái thành công duy nhất**.
46. **Gộp partial multi-select failures thành “Đã nhập tất cả”**, không nói đúng file nào lỗi.
47. **Chạy WorkManager/Task.detached từ picker như quyền background vĩnh viễn**.
48. **Không test cloud offline/provider revoke/app restart** và chỉ dùng file local nhỏ.
49. **Chỉ test Android emulator rồi tuyên bố iOS security scopes hoàn hảo**.
50. **Đánh dấu PASS cho bài kiểm thử chưa chạy**, chỉ dựa kỳ vọng từ mẫu code.

## 30. Checklist thiết kế và phát hành

### 30.1. Chọn API và user intent

- [ ] Đã phân biệt import copy, linked document, edit in place, export và share.
- [ ] Chọn đúng Android SAF/Photo Picker/iOS fileImporter/PhotosPicker.
- [ ] Không xin broad storage/photo access khi picker đủ.
- [ ] UI cho user Cancel mà không khóa ghi chú chính.
- [ ] Cần giữ nguồn lâu có opt-in/UX rõ, không tự động giữ grant/bookmark.
- [ ] Chỉ chọn directory tree khi feature quản lý cả thư mục thật.
- [ ] Không hứa instant availability cho tài liệu cloud.
- [ ] Không dùng URI/URL provider như account authorization.

### 30.2. Android SAF và Media

- [ ] Activity Result launcher gắn lifecycle, session/note/account ID hợp lệ.
- [ ] OpenDocument/GetContent/CreateDocument/OpenDocumentTree đúng tình huống.
- [ ] Android 11+ restrictions root/Download/Android/data/Android/obb đã test.
- [ ] ContentResolver xử lý URI không phải File path.
- [ ] Query OpenableColumns và getType chỉ như metadata gợi ý.
- [ ] Byte limit dựa bytes thật, có parser/signature validation.
- [ ] Persist READ/WRITE chỉ khi provider grant phù hợp.
- [ ] URI grants được release khi không còn use case.
- [ ] Re-select path khi grant mất, source moved/deleted hoặc provider offline.
- [ ] DocumentFile capability/rename/delete/write errors được kiểm.
- [ ] Virtual documents có fallback nếu chưa hỗ trợ.
- [ ] Photo Picker grants/lifetime có copy hoặc persist đúng API.
- [ ] CreateDocument output được write/close/check; không claim atomic provider.
- [ ] FileProvider authority/path scope nhỏ, share có temporary READ grant.
- [ ] Merged manifest/targets không chứa broad storage quyền thừa.

### 30.3. iOS Files và security scope

- [ ] fileImporter/UIDocumentPicker/UTType phù hợp use case.
- [ ] UIKit delegate/SwiftUI callback quản lý Cancel riêng error.
- [ ] External security-scoped URL được start trước I/O, stop khi xong.
- [ ] Không stop scope trước khi async Task hoàn tất.
- [ ] NSFileCoordinator hoặc UIDocument dùng đúng với tài liệu ngoài sandbox.
- [ ] Bookmark tạo từ scope hợp lệ; resolve/stale có reselect.
- [ ] Không dùng URL.path external làm persistent path trần.
- [ ] Provider cloud offline/placeholder/removed có fallback.
- [ ] Edit in place có conflict/version Save As UX.
- [ ] ExportFileDocument/fileExporter có completion/cancel/failure policy.
- [ ] ShareLink/UIActivityViewController không bị nhầm với backend upload.
- [ ] PhotosPicker/PhotoKit permissions được chọn theo mức tối thiểu.
- [ ] I/O lớn ở background execution context phù hợp, không block main actor.
- [ ] Tài liệu tài khoản cũ/bookmark/preview được xử lý khi logout.

### 30.4. Offline correctness và privacy

- [ ] Attachment tạo ID riêng, tên file local không đến từ untrusted filename.
- [ ] Import có staging, byte limit, hash, validation và DB commit.
- [ ] SavedLocally chỉ sau file/DB hợp lệ.
- [ ] Outbox dùng operationID/idempotency để retry.
- [ ] Synced chỉ sau server ACK ghi local.
- [ ] Có reconciliation cho staged files, orphan và metadata hỏng.
- [ ] Quyền file source có thể mất mà private copy vẫn mở offline.
- [ ] Không xóa/move source user-owned trong import copy.
- [ ] Export failure không xóa private PDF, partial destination được báo đúng.
- [ ] Local files được phân account/tenant; stale callbacks bị chặn.
- [ ] Có quy định mã hóa, backup, retention, xóa, không log raw URI/bookmark.
- [ ] Preview/thumbnail/PDF metadata không lộ qua analytics hoặc UI tài khoản khác.
- [ ] Share grants chỉ cho file người dùng đã chọn và thời hạn thích hợp.
- [ ] Không chạy parser không tin cậy với quyền/chức năng vượt cần thiết.

### 30.5. Test coverage và release gates

- [ ] Có ma trận Android/iOS/API levels/Xcode SDK/nhà cung cấp Files.
- [ ] Có unit tests cho session guard, cancel, MIME/byte limit, idempotency.
- [ ] Có Android tests cho persist/revoke URI grant và document tree restrictions.
- [ ] Có iOS tests cho start/stop scope, bookmark stale và NSFileCoordinator.
- [ ] Có integration tests với Downloads, Drive, Files/iCloud, provider offline.
- [ ] Có process death/restart/reconciliation/disk-full tests.
- [ ] Có test multi-select partial failures và thông điệp accessibility.
- [ ] Có test FileProvider share URI và iOS share sheet.
- [ ] Test report có Expected, Observed, evidence; không giả PASS.
- [ ] **Chặn release** nếu app xin broad file/photo access không có use case hợp lệ.
- [ ] **Chặn release** nếu file nguồn bị overwrite/delete ngoài ý user.
- [ ] **Chặn release** nếu private file account A lộ qua account B.
- [ ] **Chặn release** nếu raw external URI/bookmark/credential xuất hiện trong logs trái policy.
- [ ] **Chặn release** nếu app báo SavedLocally khi chỉ nhận picker URL/URI.
- [ ] **Chặn release** nếu upload chưa ACK mà UI đã báo Synced.
- [ ] **Chặn release** nếu iOS security scope leak khiến không thể mở tệp tiếp.
- [ ] **Chặn release** nếu file corrupt/ZIP bomb/untrusted metadata có thể vượt parser/size limits.
- [ ] **Chặn release** nếu app không có fallback khi cloud offline/permission revoked.
- [ ] **Chặn release** nếu không bảo vệ process death khiến mất bản ghi đã commit.

## 31. Tài liệu chính thức và cách cập nhật kiến thức

Các trang dưới đây giúp kiểm **API, permission, file provider, SDK và giới hạn OS**, không chứng minh bản build cụ thể đã hoạt động trên thiết bị thật. Tham khảo tài liệu phù hợp với **targetSdk, AndroidX Activity/DocumentFile versions, iOS deployment target và Xcode SDK** đang dùng.

### 31.1. Android / AndroidX

- [Access documents and other files from shared storage — Android Developers](https://developer.android.com/training/data-storage/shared/documents-files)
- [Storage updates in Android 11: document access restrictions](https://developer.android.com/about/versions/11/privacy/storage)
- [Android Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker)
- [ActivityResultContracts API](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts)
- [ActivityResultContracts.OpenDocument](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.OpenDocument)
- [ActivityResultContracts.OpenDocumentTree](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.OpenDocumentTree)
- [ContentResolver API](https://developer.android.com/reference/android/content/ContentResolver)
- [DocumentsContract API](https://developer.android.com/reference/android/provider/DocumentsContract)
- [DocumentFile API](https://developer.android.com/reference/androidx/documentfile/provider/DocumentFile)
- [Sharing files via FileProvider](https://developer.android.com/training/secure-file-sharing)
- [Share files via content URIs and grants](https://developer.android.com/training/secure-file-sharing/share-file)
- [Scoped storage overview](https://developer.android.com/training/data-storage)
- [Android Play policy: broad All files access](https://support.google.com/googleplay/android-developer/answer/10467955)

### 31.2. Apple / iOS

- [SwiftUI fileImporter](https://developer.apple.com/documentation/swiftui/view/fileimporter)
- [SwiftUI fileExporter](https://developer.apple.com/documentation/swiftui/view/fileexporter)
- [UIDocumentPickerViewController](https://developer.apple.com/documentation/uikit/uidocumentpickerviewcontroller)
- [Working with security-scoped URLs — NSURL](https://developer.apple.com/documentation/foundation/nsurl)
- [Accessing documents via document picker](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/DocumentPickerProgrammingGuide/AccessingDocuments/AccessingDocuments.html)
- [NSFileCoordinator](https://developer.apple.com/documentation/foundation/nsfilecoordinator)
- [NSFilePresenter](https://developer.apple.com/documentation/foundation/nsfilepresenter)
- [UIDocument](https://developer.apple.com/documentation/uikit/uidocument)
- [FileDocument protocol](https://developer.apple.com/documentation/swiftui/filedocument)
- [Uniform Type Identifiers](https://developer.apple.com/documentation/uniformtypeidentifiers)
- [PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker)
- [Sharing content and activities](https://developer.apple.com/documentation/uikit/uiactivityviewcontroller)
- [File Provider](https://developer.apple.com/documentation/fileprovider)

### 31.3. Khi SDK hoặc chính sách thay đổi

1. So Android targetSdk và AndroidX contracts với phạm vi picker/grants thực.
2. Kiểm Android 11+ tree selection restrictions và Photo Picker grant lifetime.
3. Rà ContentResolver provider error cases, stream modes và DocumentFile flags.
4. So iOS target/Xcode với fileImporter/fileExporter/UIDocumentPicker overloads.
5. Kiểm bookmark security scope API có trên iOS, không nhầm macOS option.
6. Đánh giá File Provider/iCloud offline, NSFileCoordinator conflict và kernel scope resources.
7. So schema local attachment/outbox với process death tests.
8. Kiểm privacy policy, backup/retention và account deletion.
9. Test lại source deleted, bookmark stale, permission revoked, disk full và provider timeout.
10. Lưu evidence Expected/Observed và known limitations theo OS/provider.

**Kết luận:** Tích hợp file picker đúng không phải đọc một đường dẫn rồi xem như sở hữu tệp. **Android SAF và Photo Picker** cấp quyền cho các URI do người dùng chọn, còn **iOS Files/document picker** cung cấp URL trong phạm vi sandbox/security scope, có thể cần bookmark và file coordination. Ở cả hai nền tảng, **import copy, mở chỉnh tài liệu gốc, export và share là những thao tác khác nhau**, có mức quyền, thời hạn và khả năng phục hồi khác nhau. Một thiết kế FieldNotes đáng tin phải **chỉ đọc/ghi trong phạm vi được cấp, kiểm bytes thực, giữ bản sao offline khi cần, bảo vệ tài khoản, giải phóng quyền đúng lúc, xử lý cloud provider lỗi và không báo SavedLocally/Synced khi chưa có bằng chứng**. Đó là điều kiện cốt lõi trước khi phát hành.
