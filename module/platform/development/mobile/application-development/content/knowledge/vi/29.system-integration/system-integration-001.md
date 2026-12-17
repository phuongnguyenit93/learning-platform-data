# Nhận và chia sẻ nội dung bằng cơ chế hệ thống

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chia sẻ từ ứng dụng ra ngoài** với **nhận nội dung do ứng dụng khác gửi**, và phân biệt cả hai với **chọn tệp qua trình chọn của hệ điều hành**.
2. Giải thích vì sao đối tượng được truyền giữa ứng dụng là **Intent/URI/ClipData** trên Android hoặc **UTType/NSItemProvider/Transferable/file URL** trên iOS, không mặc nhiên là đường dẫn tệp thật.
3. Dùng **Android Sharesheet** với ACTION_SEND, ACTION_SEND_MULTIPLE, Intent.createChooser và EXTRA_TEXT/EXTRA_STREAM.
4. Chia sẻ tệp Android qua **FileProvider content:// URI** và quyền đọc tạm thời, không lộ file:// hoặc toàn bộ thư mục riêng.
5. Nhận Android share intents, kiểm tra action/MIME/count/URI, mở qua ContentResolver, đọc theo stream và lưu vào private staging.
6. Chọn đúng giữa **Photo Picker**, **ACTION_GET_CONTENT**, **ACTION_OPEN_DOCUMENT** và cơ chế persistable URI permission khi cần truy cập lâu dài.
7. Dùng **UIActivityViewController** và **SwiftUI ShareLink/Transferable** để chia sẻ văn bản, URL, tệp ra ngoài trên iOS.
8. Dùng **Share Extension**, NSExtensionContext, NSExtensionItem và NSItemProvider để nhận nội dung do ứng dụng khác chia sẻ trên iOS; chuyển giao an toàn qua **App Group**.
9. Nhập tệp từ **UIDocumentPicker/fileImporter**, quản lý **security-scoped URL**, bản sao tạm và lifecycle của provider.
10. Bảo đảm kiểm tra loại tệp, kích thước, checksum/metadata, quyền tài khoản, giữ bản nháp offline và không tự tải dữ liệu nhạy cảm lên server.
11. Thiết kế state machine, cơ chế chống callback về muộn sau đổi tài khoản, xử lý lỗi và kiểm thử đa nền tảng.
12. Nộp được sơ đồ luồng tương tác, mã nguồn ví dụ Kotlin/Swift, ma trận kiểm thử và checklist phát hành.

**Bối cảnh:** Chương **Tích hợp hệ điều hành** thuộc mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; dùng SDK gốc, vòng đời, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời biết giới hạn khi chọn giải pháp đa nền tảng. Không có SPECIAL_NOTE bổ sung.

**Tình huống xuyên suốt — FieldReports:** Nhân viên An dùng tài khoản A, tenant X, tạo báo cáo hiện trường R-104. An muốn nhận ba ảnh từ ứng dụng Photos, một PDF từ Files và một liên kết bản đồ do đồng nghiệp chia sẻ; An cũng muốn chia sẻ **bản tóm tắt đã được phép công bố** của R-104 cho người khác. Một video lớn có thể bị gửi tới ứng dụng bằng share sheet. Người dùng có thể khóa máy, thoát extension, đổi sang tài khoản Bình (B/Y) hoặc mất kết nối. **Nhận qua hệ thống không đồng nghĩa người dùng đồng ý upload lên server**, và **chia sẻ qua hệ thống không đồng nghĩa file đã đến người nhận**.

## 1. Tại sao không dùng một đường dẫn tệp cho mọi thao tác?

Một ứng dụng nhận Android URI dạng content:// từ Photos hoặc trình quản lý tệp. Lập trình viên đọc uri.path và thử tạo File(path); ứng dụng báo “Không tìm thấy tệp”. Trên iOS, một Share Extension nhận NSItemProvider, tạo URL tạm rồi lưu URL đó vào UserDefaults để app chính đọc ngày hôm sau; khi app chính mở, tệp không còn.

Cả hai thất bại vì đã nhầm:

- **Định danh/ticket truy cập tạm** do OS/provider cấp;
- **Đường dẫn filesystem** mà process có thể thực sự mở;
- **Tệp bản sao bền vững** do ứng dụng tự tạo trong sandbox;
- **Quyền đọc/ghi** có lifetime và scope nhất định.

**Nguyên tắc:** Hãy coi tài nguyên bên ngoài là một **dòng dữ liệu (stream) hoặc representation có quyền truy cập hữu hạn**. Khi cần lưu lâu dài/offline/background upload, nhập có kiểm soát vào app-private staging và ghi metadata trong durable store.

## 2. Ma trận tác vụ nhận và chia sẻ

| Ý định người dùng | Android | iOS |
| --- | --- | --- |
| Gửi đoạn văn bản/link ra ứng dụng khác | ACTION_SEND + EXTRA_TEXT + Sharesheet | UIActivityViewController hoặc ShareLink |
| Gửi ảnh/PDF ra ứng dụng khác | ACTION_SEND + EXTRA_STREAM + FileProvider URI | UIActivityViewController với file URL hoặc ShareLink + Transferable |
| Gửi nhiều ảnh | ACTION_SEND_MULTIPLE + URI list/ClipData | Activity items/Transferable phù hợp |
| Để ứng dụng nhận ảnh/PDF người dùng share từ app khác | Exported Activity + ACTION_SEND filter + ContentResolver | Share Extension + NSExtensionContext + NSItemProvider |
| Cho người dùng chọn một tài liệu | ActivityResultContracts.OpenDocument hoặc ACTION_OPEN_DOCUMENT | fileImporter hoặc UIDocumentPickerViewController |
| Chọn ảnh/video | Android Photo Picker | PhotosPicker/PHPickerViewController |
| Nhận một URL app-specific | Intent VIEW/App Links | Universal Links/open URL routing |
| Truy cập tài liệu bên ngoài dài hạn | Persistable document URI grant khi thực sự được cấp, hoặc copy riêng | Security-scoped access/bookmark khi phù hợp, hoặc copy riêng |
| Nhận tệp khi app chưa chạy | Activity lifecycle launch/onNewIntent | Share Extension chạy độc lập, hoặc universal-link app launch |
| Tiếp tục upload sau khi người dùng chọn | WorkManager/UIDT theo intent; durable file | Background URLSession hoặc API phù hợp; durable file |

**Không chọn API chỉ theo tên.** SHARE, PICK, OPEN và APP LINK là các hành động khác nhau về UX, scope và security contract.

## 3. Sơ đồ ranh giới tin cậy

~~~mermaid
flowchart TD
    SENDER["Ứng dụng khác hoặc hệ thống"] --> HANDLE["Intent/URI, NSItemProvider, Transferable"]
    HANDLE --> GATE["Kiểm tra action, loại, count, quota, nguồn"]
    GATE --> READ["Đọc representation bằng API hệ thống"]
    READ --> FILE["Staged private file, tên ngẫu nhiên"]
    FILE --> VALIDATE["Kiểm tra nội dung, metadata, checksum"]
    VALIDATE --> DB["Local DB commit, owner/account/tenant"]
    DB --> PREVIEW["Preview, chỉnh sửa, người dùng xác nhận"]
    PREVIEW --> OUTBOX["Upload outbox nếu người dùng chọn"]
    OUTBOX --> SERVER["Backend AuthN/AuthZ + ACK"]
    DB --> EXPORT["Sinh bản chia sẻ đã lọc nội dung"]
    EXPORT --> SHARE["System sharesheet + scoped access"]
    SHARE --> TARGET["Ứng dụng nhận do người dùng chọn"]
~~~

Các ranh giới phải giữ:

1. URI/NSItemProvider là dữ liệu **không tin cậy** cho dù xuất phát từ UI hệ thống.
2. MIME/type identifier là **gợi ý**, không thay kiểm tra chữ ký nội dung.
3. Metadata tên tệp/kích thước do provider trả có thể sai hoặc thiếu.
4. Người gửi bên ngoài không được quyết định account/tenant/report đích.
5. App phải có kiểm soát trước khi lưu, upload, cho người khác xem hoặc chia sẻ.
6. Mỗi tệp đã nhập phải có owner và lifetime riêng.
7. Chia sẻ không phải backend ACK, cũng không chứng minh người nhận đã đọc.

## 4. Từ vựng cơ bản: URI, MIME, UTType, provider, representation

| Thuật ngữ | Nền tảng | Ý nghĩa |
| --- | --- | --- |
| ACTION_SEND/ACTION_SEND_MULTIPLE | Android | Implicit Intent giao một/nhiều mục nội dung |
| EXTRA_TEXT/EXTRA_STREAM | Android | Nội dung văn bản hoặc URI đối tượng được chia sẻ |
| ClipData | Android | Mang nhiều item/URI, gắn grant flags |
| content:// | Android | URI tài nguyên do ContentProvider cấp |
| FileProvider | Android | ContentProvider có thể cấp URI đọc/ghi tạm cho file của app |
| ContentResolver | Android | Mở stream, file descriptor, query metadata từ provider |
| MIME | Android và Internet | Media type như image/jpeg, application/pdf |
| UTType | Apple | Uniform Type Identifier mô tả kiểu nội dung như .image, .pdf |
| NSItemProvider | Apple | Nhà cung cấp dữ liệu với một/nhiều representations, load async |
| Transferable | Apple | Protocol khai báo representations cho sharing/drag/paste |
| UIActivityViewController/ShareLink | Apple | UI hệ thống cho người dùng chọn cách chia sẻ |
| NSExtensionContext | Apple | Ngữ cảnh trao đổi giữa host app và extension |
| App Group | Apple | Container dùng chung với quyền đã cấu hình cho app và extension |
| Security-scoped URL | Apple | URL truy cập tài liệu ngoài sandbox cần quản lý scope |
| Durable staged file | Cả hai | Tệp riêng do app đã nhập, có thể phục hồi khi provider hết hạn |

**Đọc mô hình:** URI không phải tệp. NSItemProvider cũng không phải Data đã được nạp sẵn. Một provider có thể cung cấp PDF hoặc thumbnail cho cùng item, trả kết quả bất đồng bộ hoặc thất bại khi tệp ở cloud/offline.

## 5. Android: chia sẻ văn bản/link qua Sharesheet

Khi chia sẻ một đường dẫn công khai đến tài liệu hướng dẫn, hãy dùng ACTION_SEND và Intent.createChooser thay vì cố tự viết một danh sách ứng dụng.

~~~kotlin
import android.content.Context
import android.content.Intent

fun sharePublicReference(
    context: Context,
    publicHttpsUrl: String
) {
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_TEXT, publicHttpsUrl)
    }

    val chooser = Intent.createChooser(
        send,
        "Chia sẻ đường dẫn"
    )
    context.startActivity(chooser)
}
~~~

**Cẩn trọng:** publicHttpsUrl phải là URL đã được xác định là công khai, không chứa bearer token, signed URL nhạy cảm hoặc báo cáo nội bộ mà người nhận không được phép truy cập. Nếu dùng link report cần đăng nhập, backend vẫn phải xác minh quyền khi người nhận mở link. **Không nhầm** mở chooser với “gửi thành công”.

### 5.1. Không dựng danh sách ứng dụng thủ công nếu không cần

Android Sharesheet biết các targets khả dụng, policy và tình trạng thiết bị. Custom picker thường kém khả năng truy cập, không xử lý targets bị ẩn/disabled tốt và khó duy trì khi OS thay đổi.

### 5.2. Người dùng có thể hủy

Nếu user đóng Sharesheet, app không được báo “Bản tóm tắt đã được chuyển tới đồng nghiệp”. Ngay cả khi Android cung cấp một số callback/chooser insights, việc chọn target hoặc chuyển control không chứng minh nội dung đã được người nhận đọc hay backend ghi nhận.

## 6. Android: FileProvider tạo URI an toàn cho file riêng

Để chia sẻ một PDF đã được ứng dụng **xuất bản được phép** từ FieldReports, không truyền file://; dùng androidx.core.content.FileProvider với **đường dẫn hẹp**.

Ví dụ cấu hình manifest:

~~~xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="com.example.fieldreports.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/shared_paths" />
</provider>
~~~

File res/xml/shared_paths.xml:

~~~xml
<paths>
    <files-path
        name="share_exports"
        path="share_exports/" />
</paths>
~~~

**Không cấu hình path="." để xuất toàn bộ filesDir theo thói quen.** Đường dẫn share_exports chứa **derivative có chủ đích**, không chứa database, token, bản nháp gốc hoặc attachments chưa được duyệt. Authority phải khớp cấu hình thực tế; trong dự án nhiều flavors, dùng build configuration để tránh trùng với app khác.

### 6.1. Export snapshot trước khi share

Quy trình:

1. Kiểm tra An có quyền export R-104 trong trạng thái hiện tại.
2. Chọn trường được phép: summary, số hiệu báo cáo, kết luận được duyệt.
3. Loại GPS EXIF, thông tin nội bộ, nhận xét riêng tư và nội dung chưa được phép.
4. Sinh PDF/file trong app-private thư mục share_exports với tên ngẫu nhiên.
5. Dùng FileProvider.getUriForFile tạo content URI.
6. Cấp quyền **đọc tạm** qua Intent flags và ClipData.
7. Cho người dùng xem trước hoặc xác nhận nếu dữ liệu nhạy cảm.
8. Dọn export temp theo retention/quota sau khi không còn người nhận đang dùng; không xóa ngay khi Sharesheet đóng.

### 6.2. FileProvider không tự phân quyền theo báo cáo

FileProvider biết đường dẫn cho phép và URI grant, **không biết** tài khoản/tenant R-104. Policy nghiệp vụ phải được kiểm tra trước khi tạo file; tuyệt đối không coi một content URI là bằng chứng người nhận có quyền đọc report trên backend.

## 7. Kotlin: chia sẻ một PDF qua URI đọc tạm

~~~kotlin
import android.content.ClipData
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun shareApprovedPdf(
    context: Context,
    approvedExport: File
) {
    // Preconditions:
    // - file nằm trong filesDir/share_exports/
    // - nội dung đã lọc thông tin và user đã xác nhận
    val authority =
        context.packageName + ".fileprovider"
    val uri = FileProvider.getUriForFile(
        context,
        authority,
        approvedExport
    )

    val send = Intent(Intent.ACTION_SEND).apply {
        type = "application/pdf"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newRawUri(
            "FieldReports export",
            uri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    val chooser = Intent.createChooser(
        send,
        "Chia sẻ bản PDF"
    )
    context.startActivity(chooser)
}
~~~

**Giới hạn:** Ví dụ giả định file đã tồn tại và đã được phép export, authority khớp manifest. Production nên kiểm tra file canonical path thuộc share_exports, size/owner, tình trạng hiện tại và ActivityNotFoundException khi cần. Grant có thời hạn/lifecycle do Android quản lý; không cấp WRITE nếu chỉ cần READ, không gọi grantUriPermission cho mọi package cài đặt.

### 7.1. Tại sao có cả EXTRA_STREAM và ClipData?

EXTRA_STREAM là payload theo ACTION_SEND. ClipData giúp OS mang URI grants rõ ràng và tương thích với một số recipient/API level. Chia sẻ chỉ một URI đủ dùng một ClipData.newRawUri; nhiều mục cần danh sách theo đúng contract. Không đặt URI private trong EXTRA_TEXT vì người nhận sẽ coi đó là chữ chứ không được cấp grant đọc.

### 7.2. Không dùng Uri.fromFile

Với các thiết bị và target hiện đại, chia sẻ file:// qua Intent là cách làm không được khuyến nghị và có thể gây lỗi quyền/FileUriExposedException. Hãy dùng FileProvider content:// và grant hẹp.

## 8. Kotlin: chia sẻ nhiều ảnh qua ACTION_SEND_MULTIPLE

Khi An chọn ba ảnh đã được phép chia sẻ:

~~~kotlin
import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.net.Uri

fun shareSelectedImages(
    context: Context,
    exportUris: ArrayList<Uri>
) {
    require(exportUris.isNotEmpty())
    require(exportUris.size <= 10)

    val clip = ClipData.newRawUri(
        "FieldReports images",
        exportUris.first()
    )
    exportUris.drop(1).forEach { uri ->
        clip.addItem(ClipData.Item(uri))
    }

    val send = Intent(Intent.ACTION_SEND_MULTIPLE).apply {
        type = "image/*"
        putParcelableArrayListExtra(
            Intent.EXTRA_STREAM,
            exportUris
        )
        clipData = clip
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    context.startActivity(
        Intent.createChooser(
            send,
            "Chia sẻ ảnh đã chọn"
        )
    )
}
~~~

**Giới hạn:** exportUris phải là những content:// URI mà ứng dụng có quyền cấp quyền đọc, điển hình từ FileProvider của chính mình. Không nhận lại URI do một app khác cấp rồi tùy tiện chuyển tiếp nếu không có quyền hợp lệ. Giới hạn tối đa 10 chỉ là policy ví dụ của FieldReports, không phải giới hạn OS.

### 8.1. Mixed types cần suy nghĩ lại

Nếu chia sẻ cùng lúc JPEG + PDF, MIME tổng quát có thể là */* và số target phù hợp ít hơn. Thường UX tốt hơn khi cho user chọn “Chia sẻ ảnh” hoặc “Xuất gói tài liệu” với một định dạng rõ. Nếu vẫn dùng nhiều kiểu, recipient phải kiểm tra từng content URI, không tin MIME chung.

## 9. Android: nhận share bằng exported Activity có intent-filter

Nếu muốn FieldReports xuất hiện trong Sharesheet của ứng dụng khác, ứng dụng có thể khai báo một Activity nhận SEND:

~~~xml
<activity
    android:name=".integration.ReceiveShareActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.SEND" />
        <category android:name="android.intent.category.DEFAULT" />
        <data android:mimeType="image/*" />
        <data android:mimeType="application/pdf" />
        <data android:mimeType="text/plain" />
    </intent-filter>

    <intent-filter>
        <action
            android:name="android.intent.action.SEND_MULTIPLE" />
        <category android:name="android.intent.category.DEFAULT" />
        <data android:mimeType="image/*" />
    </intent-filter>
</activity>
~~~

**Security:** android:exported="true" có nghĩa **các app khác có thể gửi Intent tới Activity này**, không chỉ khi người dùng chọn từ Sharesheet. Do đó phải coi mọi extras/action/URI là dữ liệu không tin cậy. Không dùng filter broad */* nếu sản phẩm chưa có khả năng xử lý mọi loại file.

### 9.1. MIME filter là cơ chế discovery, không là bộ lọc bảo mật

Một app bên ngoài có thể gửi Intent tường minh tới exported Activity với type không khớp filter. Ngay cả khi system chooser chỉ hiển thị app cho image/*, Activity vẫn phải kiểm tra MIME, action, count, URI scheme và nội dung thực.

### 9.2. singleTop, onCreate và onNewIntent

Nếu Activity đã tồn tại hoặc có launchMode phù hợp, Android có thể giao Intent mới qua onNewIntent thay vì onCreate. Không xử lý một share bằng cách chỉ đọc Activity.intent ở lần đầu rồi bỏ qua các lần tiếp theo. Với Compose navigation, coordinator phải tránh import trùng khi onCreate/onNewIntent cùng được xử lý qua sai lifecycle.

## 10. Android: giải mã Intent đầu vào có giới hạn

Một parser an toàn chỉ lấy thông tin ban đầu, không tự upload:

~~~kotlin
import android.content.Intent
import android.net.Uri
import android.os.Build

data class IncomingShare(
    val action: String,
    val mimeHint: String?,
    val text: String?,
    val uris: List<Uri>
)

fun parseIncomingShare(
    intent: Intent
): IncomingShare? {
    val action = intent.action ?: return null
    if (action != Intent.ACTION_SEND &&
        action != Intent.ACTION_SEND_MULTIPLE
    ) return null

    val type = intent.type
    val text = intent.getStringExtra(Intent.EXTRA_TEXT)
        ?.take(8192)

    val items = mutableListOf<Uri>()

    fun safeUri(uri: Uri?) {
        if (uri != null && uri.scheme == "content") {
            if (items.size < 12 && uri !in items) {
                items += uri
            }
        }
    }

    if (Build.VERSION.SDK_INT >= 33) {
        safeUri(
            intent.getParcelableExtra(
                Intent.EXTRA_STREAM, Uri::class.java
            )
        )
        intent.getParcelableArrayListExtra(
            Intent.EXTRA_STREAM, Uri::class.java
        )?.forEach(::safeUri)
    } else {
        @Suppress("DEPRECATION")
        val one = intent.getParcelableExtra<Uri>(
            Intent.EXTRA_STREAM
        )
        safeUri(one)
        @Suppress("DEPRECATION")
        val many = intent.getParcelableArrayListExtra<Uri>(
            Intent.EXTRA_STREAM
        )
        many?.forEach(::safeUri)
    }

    intent.clipData?.let { clip ->
        for (index in 0 until minOf(clip.itemCount, 12)) {
            safeUri(clip.getItemAt(index).uri)
        }
    }

    if (items.isEmpty() && text.isNullOrBlank()) {
        return null
    }
    return IncomingShare(
        action, type, text, items
    )
}
~~~

**Mẫu còn cần tăng cường trước production:**

- Nếu sender gửi nhiều hơn policy cho phép, parser ví dụ đang **cắt danh sách**; product cần **thông báo từ chối toàn bộ hoặc yêu cầu chọn lại**, không lặng lẽ mất nội dung.
- Trên ACTION_SEND_MULTIPLE cần kiểm tra danh sách, mỗi loại media và ClipData toàn bộ; không chấp nhận hết chỉ vì intent.type == image/*.
- URI có thể thuộc provider chậm, lỗi hoặc malicious; chưa được mở trong parser.
- Với text, giới hạn length/URL scheme và chống injection khi render.
- Nếu nhận chỉ EXTRA_TEXT mà không có MIME phù hợp, validator cần quyết định có nhận hay không.
- Nếu API code nhận URI từ ACTION_GET_CONTENT, nó đi qua một entry point khác, không ép parser SEND nhận mọi action.

## 11. Android: ContentResolver thay vì File(uri.path)

Sau khi UI xác nhận muốn nhập, app dùng ContentResolver mở stream. Không assume URI có path thật, không dùng File(uri.path). Tài liệu có thể nằm trên cloud provider hoặc cung cấp generated representation.

~~~kotlin
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException
import java.util.UUID

suspend fun stageSharedContent(
    context: Context,
    source: Uri,
    maxBytes: Long = 100L * 1024L * 1024L
): File = withContext(Dispatchers.IO) {
    require(source.scheme == "content")
    val dir = File(context.filesDir, "incoming")
    if (!dir.exists() && !dir.mkdirs()) {
        throw IOException("Cannot make staging directory")
    }

    val partial = File(
        dir,
        UUID.randomUUID().toString() + ".partial"
    )
    var count = 0L

    try {
        val input = context.contentResolver
            .openInputStream(source)
            ?: throw IOException("Provider returned no stream")

        input.use { stream ->
            partial.outputStream().use { output ->
                val buffer = ByteArray(64 * 1024)
                while (true) {
                    val n = stream.read(buffer)
                    if (n == -1) break
                    count += n.toLong()
                    if (count > maxBytes) {
                        throw IOException("Input exceeds policy")
                    }
                    output.write(buffer, 0, n)
                }
            }
        }

        if (count == 0L) {
            throw IOException("Empty file not allowed")
        }
        partial
    } catch (error: Exception) {
        partial.delete()
        throw error
    }
}
~~~

**Đây là bước staging, không phải commit hoàn chỉnh.** Sau khi copy, cần kiểm tra file signature/MIME/metadata, rename thành stable staged filename và lưu local DB transaction theo account/tenant/report. Cần giải quyết cancellation, file permission, symlinks/path owner, storage quota, user notice, orphan cleanup và provider timeouts. Nếu caller cancel coroutine, blocking stream có thể không lập tức dừng; quản lý resource/cancellation và bounded IO ở tầng service.

### 11.1. Đừng tin content length từ provider

OpenableColumns.SIZE có thể null, sai hoặc được provider tính động. Đặt **giới hạn bytes thực tế đã đọc**, không chỉ check metadata trước khi mở stream.

### 11.2. Đọc provider ngoài main thread

Một ContentProvider có thể phải tải từ cloud, mở network hoặc decode on-demand. Đọc stream trên main thread gây ANR/jank. Đưa vào worker phù hợp; báo tiến độ và hỗ trợ user cancel theo use case.

## 12. Android: đọc metadata MIME, tên và kích thước

ContentResolver.getType(uri) và query OpenableColumns.DISPLAY_NAME/SIZE có ích cho preview, nhưng chỉ là thông tin **do provider trả**. Một extension .jpg có thể chứa HTML hoặc archive độc hại.

~~~kotlin
import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns

data class ProviderMetadata(
    val reportedMime: String?,
    val displayName: String?,
    val sizeHint: Long?
)

fun inspectProviderMetadata(
    context: Context,
    uri: Uri
): ProviderMetadata {
    val mime = context.contentResolver.getType(uri)
    var name: String? = null
    var size: Long? = null

    context.contentResolver.query(
        uri,
        arrayOf(
            OpenableColumns.DISPLAY_NAME,
            OpenableColumns.SIZE
        ),
        null, null, null
    )?.use { cursor ->
        if (cursor.moveToFirst()) {
            val nameCol = cursor.getColumnIndex(
                OpenableColumns.DISPLAY_NAME
            )
            val sizeCol = cursor.getColumnIndex(
                OpenableColumns.SIZE
            )
            if (nameCol >= 0 && !cursor.isNull(nameCol)) {
                name = cursor.getString(nameCol)
            }
            if (sizeCol >= 0 && !cursor.isNull(sizeCol)) {
                size = cursor.getLong(sizeCol)
            }
        }
    }
    return ProviderMetadata(mime, name, size)
}
~~~

**Metadata không được làm đường dẫn file.** Không ghép displayName vào filesDir; dùng UUID generated filename và lưu displayName chỉ để UI, có giới hạn length/escaping. Nếu provider trả size âm, quá lớn hoặc null, không dùng làm quyết định chấp nhận cuối; kiểm tra số bytes thật.

## 13. Android: Photo Picker, GetContent và OpenDocument khác nhau

| Cơ chế | Mục đích | Quyền/truy cập |
| --- | --- | --- |
| Android Photo Picker | User chọn ảnh/video, không cần quyền toàn bộ thư viện | Truy cập media được chọn theo grant/platform policy; có cơ chế persist khi hợp lệ |
| ACTION_GET_CONTENT / ActivityResultContracts.GetContent | User chọn một mục để nhập/copy | Thường grant tạm, không mặc định persist qua reboot |
| ACTION_OPEN_DOCUMENT / OpenDocument | User mở tài liệu có thể cần tham chiếu lâu dài | Có thể lấy persistable read grant khi URI/Intent cho phép |
| ACTION_CREATE_DOCUMENT | User chủ động chọn nơi xuất một file mới | URI writer theo quyền được cấp |
| ACTION_OPEN_DOCUMENT_TREE | User chọn thư mục | Quyền rộng hơn, chỉ dùng khi sản phẩm cần, có giới hạn OS |
| ACTION_SEND | App khác chủ động chia sẻ tới mình | URI grant theo sender Intent, thường tạm thời |
| FileProvider | App mình cấp URI cho app khác | Temporary grant theo Intent/ClipData |

**Lựa chọn cho FieldReports:** Chọn Photo Picker khi nhập ảnh/video; OpenDocument để chọn PDF cần đọc lại trong tương lai; nếu chỉ cần copy một lần, GetContent có thể đủ. **Với upload offline**, thiết kế đơn giản và bền vững thường là copy vào private staging ngay khi grant còn hiệu lực.

### 13.1. ActivityResultContracts.OpenDocument

~~~kotlin
import android.net.Uri
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class ImportDocumentActivity : ComponentActivity() {

    private val documentPicker =
        registerForActivityResult(
            ActivityResultContracts.OpenDocument()
        ) { selected: Uri? ->
            if (selected != null) {
                // Capture owner/account context at selection time.
                // Copy/validate in a lifecycle-independent repository.
                enqueueImportFromUri(selected)
            }
        }

    fun openPdfPicker() {
        documentPicker.launch(
            arrayOf("application/pdf")
        )
    }

    private fun enqueueImportFromUri(uri: Uri) {
        // App repository implementation required.
    }
}
~~~

**Mã minh họa UI launcher, không chứa import code.** Nếu cần giữ grant lâu dài, sử dụng takePersistableUriPermission khi được phép và quản lý releasePersistableUriPermission khi không dùng nữa. Không giả định mọi URI từ mọi picker cho phép persist.

### 13.2. Persistable grants có giới hạn

Khi Intent từ ACTION_OPEN_DOCUMENT cho phép persist, có thể gọi ContentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION); xử lý SecurityException. Photo Picker hiện đại cũng mô tả khả năng persist một số media grants và có giới hạn resource; cần đối chiếu OS API/version thực tế. **Grant có thể bị revoke hoặc tài liệu bị xóa/di chuyển**; lưu URI dài hạn không đảm bảo file luôn còn.

## 14. Khi nào không cần xin quyền storage toàn thư viện?

Một trong các lợi ích lớn của system picker là user **chọn đúng mục** cần chia sẻ. Không cần READ_MEDIA_IMAGES/READ_MEDIA_VIDEO hoặc quyền đọc broad storage chỉ để nhập hai ảnh được người dùng chọn qua Photo Picker/SAF.

Quy tắc quyền tối thiểu:

- Picker → chỉ đọc những URI được cấp.
- FileProvider → chỉ cấp URI share cụ thể, READ khi cần.
- Share Extension → chỉ đọc representations do host cung cấp.
- iOS document picker → security scope khi được OS cấp.
- App Group → chỉ extension/app cần chung dữ liệu, không mở cả sandbox.
- Không dùng accessibility service, clipboard polling hoặc MediaStore scan để “tìm tệp người dùng định gửi”.

**Nếu sản phẩm thực sự là thư viện ảnh cần truy cập nhiều media**, đó là use case khác cần phân tích quyền riêng. Không dùng nhu cầu nhập một file để biện minh cho broad permission.

## 15. iOS: UIActivityViewController chia sẻ qua giao diện hệ thống

Trên iOS, **UIActivityViewController** là giao diện hệ thống phổ biến để người dùng chọn hành động với văn bản, URL, file hoặc đối tượng mà provider hỗ trợ. App không tự động gửi dữ liệu tới một ứng dụng cụ thể, mà **người dùng chọn** đích.

Ví dụ chia sẻ đường dẫn tài liệu **được phép công bố**, không chứa token:

~~~swift
import UIKit

@MainActor
func presentPublicShare(
    from presenter: UIViewController,
    publicURL: URL,
    sourceView: UIView
) {
    let sheet = UIActivityViewController(
        activityItems: [publicURL],
        applicationActivities: nil
    )

    if let popover = sheet.popoverPresentationController {
        popover.sourceView = sourceView
        popover.sourceRect = sourceView.bounds
    }

    presenter.present(sheet, animated: true)
}
~~~

**Đặc biệt trên iPad:** Nếu dùng popover mà không cung cấp sourceView/sourceRect hoặc barButtonItem phù hợp, ứng dụng có thể gặp lỗi presentation. Trên iPhone cũng cần presenter hợp lệ đang hiển thị.

### 15.1. Completion handler không phải xác nhận người nhận đã lưu

UIActivityViewController.completionWithItemsHandler giúp app biết một hoạt động chia sẻ có được hoàn tất ở mức UI/framework hay không. Nó **không** chứng minh email đã đến, file đã được người nhận đọc, hay backend tạo quyền truy cập cho tài liệu. Nếu sản phẩm yêu cầu log hành động người dùng, mô tả là “Đã thực hiện chia sẻ bằng ứng dụng...” chứ không suy ra delivery chính xác.

### 15.2. Không chia sẻ private app container URL mà không suy nghĩ

Một file URL nằm trong private sandbox có thể được UIActivityViewController chuyển qua NSItemProvider/extension theo cơ chế hệ thống, nhưng nội dung cần tồn tại trong thời gian hoạt động chia sẻ và phải ở định dạng người nhận hiểu. Hãy **tạo export snapshot** tách biệt khỏi bản nháp gốc; tránh đưa file database/credential hoặc tài nguyên chưa được phép ra share sheet.

## 16. SwiftUI ShareLink và Core Transferable

**ShareLink** là thành phần SwiftUI đưa người dùng tới giao diện chia sẻ của hệ thống. Nó hoạt động với các kiểu tuân thủ **Transferable** như URL hoặc kiểu do ứng dụng khai báo.

~~~swift
import SwiftUI

struct SharedReferenceView: View {
    let publishedLink: URL

    var body: some View {
        ShareLink(
            "Chia sẻ đường dẫn công khai",
            item: publishedLink
        )
    }
}
~~~

Với URL private chỉ có tài khoản A truy cập, recipient khác có thể không xem được; việc ShareLink mở không tạo quyền backend mới. Nếu yêu cầu “Chia sẻ với đồng nghiệp”, cần **business-level sharing/invitation endpoint** với AuthZ, không chỉ gửi một deep link.

### 16.1. Mô tả file bằng FileRepresentation

Khi app xuất bản PDF được phép chia sẻ, có thể dùng Core Transferable:

~~~swift
import Foundation
import CoreTransferable
import UniformTypeIdentifiers
import SwiftUI

struct ShareableReportPdf: Transferable {
    let exportedURL: URL

    static var transferRepresentation:
        some TransferRepresentation {
        FileRepresentation(
            exportedContentType: .pdf
        ) { item in
            SentTransferredFile(item.exportedURL)
        }
    }
}

struct PdfExportView: View {
    let exportedURL: URL

    var body: some View {
        ShareLink(
            "Chia sẻ PDF",
            item: ShareableReportPdf(
                exportedURL: exportedURL
            )
        )
    }
}
~~~

**Điều kiện:** exportedURL phải trỏ tới tệp đã được render/filter, tồn tại, có quyền đọc và đúng dạng PDF. Nếu file cần tạo theo yêu cầu, chuẩn bị/copy vào export storage trước hoặc dùng representation async theo framework, với error handling và cancellation thích hợp. Không đồng nhất **Transferable representation được cung cấp** với **recipient đã nhận/đọc**.

### 16.2. Khi nào dùng ShareLink, khi nào UIActivityViewController?

- SwiftUI, item là URL/text/Transferable: ShareLink thường ngắn gọn.
- UIKit hoặc cần cấu hình share activities/presenter: UIActivityViewController.
- Cần nhận nội dung của app khác mà người dùng chia sẻ: **Share Extension**, không phải ShareLink.
- Cần một tài liệu từ Files: **fileImporter/UIDocumentPicker**, không phải ShareLink.

### 16.3. Preview và nhiều representations

Một Transferable có thể cung cấp nhiều kiểu; người nhận quyết định kiểu họ hỗ trợ. Nếu recipients không hiển thị khi chia sẻ hình ảnh model riêng, hãy xem **FileRepresentation** với UTType phù hợp. Đừng chỉ đưa binary Data chung rồi hy vọng mọi ứng dụng đoán được định dạng.

## 17. iOS: Share Extension nhận nội dung từ ứng dụng khác

Để FieldReports xuất hiện trong iOS Share Sheet như một đích nhận, tạo một **Share Extension target** với activation rules phù hợp. Khi An đang ở Photos hoặc Files, iOS mở giao diện extension do ứng dụng cung cấp **trong một tiến trình/sandbox riêng**; không phải UIViewController/SwiftUI Scene hiện có của ứng dụng chính.

Một Share Extension thường gặp:

1. Host app cung cấp NSExtensionContext với inputItems.
2. Mỗi NSExtensionItem có text và/hoặc attachments [NSItemProvider].
3. Extension kiểm tra type identifiers bằng UTType/hasItemConformingToTypeIdentifier.
4. Provider load file/data representation **bất đồng bộ**.
5. Extension copy dữ liệu cần giữ vào **App Group shared container** hoặc dùng cơ chế transfer hợp lệ khác.
6. Extension ghi durable pending import metadata; chỉ sau đó gọi completeRequest.
7. App chính khi chạy sẽ đọc pending import, kiểm tra account/tenant và hỏi user muốn nhập vào report nào.
8. Extension có thể bị OS chấm dứt bất kỳ lúc nào; app chính không được lệ thuộc vào process của extension còn sống.

### 17.1. Share Extension không được mặc nhiên đọc sandbox của ứng dụng chính

App và extension là những processes khác, không chia sẻ toàn bộ quyền/tài nguyên. **App Group entitlement** được cấu hình cho cả hai targets cho phép truy cập một container chung khi cần trao đổi file. Không lấy Documents path của app chính trong extension rồi giả định hai path trùng nhau.

### 17.2. Activation rule cần hẹp

Chỉ công bố nhận ảnh, PDF, URL/text theo use case và số items giới hạn. Share Extension activation rules làm OS quyết định extension có xuất hiện trước user hay không; tuy vậy app vẫn phải validate mọi input ở runtime.

## 18. Swift: duyệt NSExtensionItem và NSItemProvider

Một Share Extension có thể nhận nhiều attachments/representations. Đừng đọc giả định inputItems[0] luôn là UIImage hoặc NSString.

~~~swift
import Foundation
import UniformTypeIdentifiers

func imageProviders(
    from context: NSExtensionContext
) -> [NSItemProvider] {
    let inputs = context.inputItems
        .compactMap { $0 as? NSExtensionItem }

    let providers = inputs.flatMap { $0.attachments ?? [] }

    return providers.filter { provider in
        provider.hasItemConformingToTypeIdentifier(
            UTType.image.identifier
        )
    }
}
~~~

**Giới hạn của ví dụ:**

- Chỉ lọc kiểu ảnh, không hỗ trợ PDF, video hoặc URL.
- UTType.image là một kiểu tổng quát; provider có thể đề nghị nhiều concrete representations.
- Số provider items phải được cap; đừng nhận hàng nghìn files tự động.
- Dù provider nói image, file có thể corrupt/malicious; vẫn cần kiểm tra decoder/header.
- Không gọi loadItem rồi ép cast UIImage/Data cho video lớn mà không dự trù RAM.

### 18.1. loadFileRepresentation thay vì loadItem vào RAM

Khi mục lớn, NSItemProvider.loadFileRepresentation(forTypeIdentifier:completionHandler:) cung cấp file URL tạm theo contract. **Copy trong lifetime callback**, không giữ URL tạm để app chính đọc ở tương lai.

~~~swift
import Foundation
import UniformTypeIdentifiers

func stageIncomingPdf(
    provider: NSItemProvider,
    appGroupID: String,
    completion: @escaping (Result<URL, Error>) -> Void
) {
    let typeID = UTType.pdf.identifier
    guard provider.hasItemConformingToTypeIdentifier(
        typeID
    ) else {
        completion(.failure(NSError(
            domain: "FieldReportsImport",
            code: 1
        )))
        return
    }

    provider.loadFileRepresentation(
        forTypeIdentifier: typeID
    ) { tempURL, error in
        guard let tempURL else {
            completion(.failure(error ?? NSError(
                domain: "FieldReportsImport",
                code: 2
            )))
            return
        }
        guard let sharedRoot = FileManager.default
            .containerURL(
                forSecurityApplicationGroupIdentifier:
                    appGroupID
            )
        else {
            completion(.failure(NSError(
                domain: "FieldReportsImport",
                code: 3
            )))
            return
        }

        do {
            let inbox = sharedRoot.appendingPathComponent(
                "PendingShareImports",
                isDirectory: true
            )
            try FileManager.default.createDirectory(
                at: inbox,
                withIntermediateDirectories: true
            )
            let finalURL = inbox.appendingPathComponent(
                UUID().uuidString + ".pdf"
            )
            // Bắt buộc copy trong callback của provider.
            try FileManager.default.copyItem(
                at: tempURL,
                to: finalURL
            )
            completion(.success(finalURL))
        } catch {
            completion(.failure(error))
        }
    }
}
~~~

**Code chỉ stage một file PDF**; không phải Share Extension hoàn chỉnh. Phải có max bytes/quota trước và trong copy (đặc biệt với input không tin cậy), file protection, content validation, error UX, metadata owner, durable pending queue/transaction và cleanup orphan. App Group container tồn tại khi hai targets có entitlement tương ứng. **Đừng gọi completeRequest trước khi pending import đã durable** nếu muốn app chính xử lý sau.

### 18.2. Tại sao không tạo detached Task để copy sau callback?

Provider có thể thu hồi file URL tạm khi completion handler kết thúc. Nếu tạo Task rồi cho callback return, Task chạy sau có thể không còn quyền/truy cập. Copy đồng bộ trong callback hoặc dùng API contract bảo đảm file ownership khác theo tài liệu. Với file rất lớn, extension có thể bị time/memory limit; thiết kế pipeline import phù hợp và thông báo khi không thể bảo đảm.

## 19. Share Extension, App Group và hàng đợi nhập bền vững

Một pipeline an toàn hơn:

~~~mermaid
sequenceDiagram
    actor U as An
    participant HOST as Photos/Files
    participant EXT as FieldReports Share Extension
    participant PROV as NSItemProvider
    participant GRP as App Group container
    participant APP as FieldReports main app
    participant DB as Account-scoped Repository
    U->>HOST: Chọn một ảnh rồi Share
    HOST->>EXT: NSExtensionContext inputItems
    EXT->>PROV: loadFileRepresentation(UTType)
    PROV-->>EXT: Temporary file URL
    EXT->>GRP: Copy file + durable manifest
    EXT-->>HOST: completeRequest()
    Note over EXT,APP: Extension có thể kết thúc
    U->>APP: Mở FieldReports
    APP->>GRP: Claim pending import
    APP->>DB: Validate, choose owner/report, commit
    APP-->>U: Preview draft imported
~~~

### 19.1. Pending manifest cần gì?

~~~text
PendingShareImport:
    importId: UUID
    sourceKind: SHARE_EXTENSION
    contentTypeHint: UTType
    sharedFileRelativePath: opaque internal name
    byteCountObserved
    createdAt
    state: STAGING | READY_FOR_APP | CLAIMED |
           IMPORTED | REJECTED
    checksum? / validationVersion?
~~~

**Không tự gán accountId từ một global singleton trong extension**. Khi extension được mở, app chính có thể chưa chạy hoặc user đã logout. Nếu cần giới hạn theo account, lưu một account context được chứng minh và kiểm tra lại tại app chính; nếu không có, để pending unassigned và yêu cầu user chọn tài khoản/report hợp lệ.

### 19.2. App Group không tự giải quyết transaction

Copy file vào shared container và ghi manifest là hai operations khác nhau; process có thể chết giữa chừng. Dùng temp file + safe rename + SQLite/atomic manifest pattern và orphan recovery. Không coi UserDefaults(suiteName:) với một mảng filenames là transaction log đủ bền vững khi nhiều extensions/jobs cùng chạy.

### 19.3. Share Extension không nên tự upload âm thầm

Người dùng chọn “Share to FieldReports” thường chỉ thể hiện ý định **đưa nội dung vào ứng dụng**. Tự upload ngay từ extension khi chưa xác định account/tenant/report và chưa có consent rõ ràng là rủi ro. Nếu sản phẩm thực sự có hành động “Gửi trực tiếp”, phải thiết kế rõ người dùng chọn đích, quyền backend và background URLSession extension support theo contract riêng.

## 20. Share Extension lifecycle và hoàn tất đúng thời điểm

Một extension có thời gian và memory budget hạn chế, không thể giả định luôn mở app chính hay sống đủ lâu để xử lý video vài GB.

Các kết quả cần phân biệt:

- **CANCELLED_BY_USER:** user hủy trước khi chấp nhận.
- **STAGING_FAILED:** provider không trả file, hết disk hoặc quá quota.
- **DURABLE_STAGED:** file + manifest đã lưu trong App Group và có thể recover.
- **MAIN_APP_IMPORTED:** app chính kiểm tra owner/report và commit local DB.
- **SERVER_SYNCED:** backend đã xác nhận nếu user sau đó chọn upload.

Chỉ sau DURABLE_STAGED mới nên thông báo “Đã nhận vào hàng đợi nhập” (nếu ứng dụng hỗ trợ). **Không báo “Đã gửi lên server”** chỉ vì extension gọi completeRequest.

### 20.1. Kết thúc extension

~~~swift
import Foundation

func finishShareExtension(
    context: NSExtensionContext
) {
    context.completeRequest(
        returningItems: nil,
        completionHandler: nil
    )
}
~~~

Đây là helper chỉ gọi **sau** khi staging đã hoàn thành hoặc khi hợp đồng flow cho phép kết thúc mà không cần dữ liệu. Nếu phát sinh lỗi và người dùng muốn hủy, dùng cancelRequest(withError:) đúng contract/UX. Không gọi completeRequest khi còn file provider đang copy và không giữ context handler bất tận.

### 20.2. Không dựa vào auto-open app chính

Một Share Extension không mặc nhiên được phép khởi chạy ứng dụng container vào foreground. Hệ thống kiểm soát host/extension lifecycle. Nếu yêu cầu người dùng tiếp tục ở app chính, hiển thị chỉ dẫn phù hợp và để app phát hiện pending import khi user tự mở; không dùng private URL schemes hay API không công khai để lách giới hạn.

## 21. iOS Files: UIDocumentPicker và SwiftUI fileImporter

Khi user đã vào FieldReports và bấm “Thêm tài liệu PDF”, system Files picker là lựa chọn đúng; không cần một Share Extension chỉ để mở trình chọn file.

SwiftUI ví dụ:

~~~swift
import SwiftUI
import UniformTypeIdentifiers
import Foundation

struct AddDocumentView: View {
    @State private var showPicker = false

    var body: some View {
        Button("Chọn tài liệu") {
            showPicker = true
        }
        .fileImporter(
            isPresented: $showPicker,
            allowedContentTypes: [.pdf],
            allowsMultipleSelection: true
        ) { result in
            switch result {
            case .success(let urls):
                // Capture active account/report context
                // and copy files to app-private staging.
                // Handle security-scoped access and quotas.
                stageSelectedFiles(urls)
            case .failure:
                // Show cancellable/retry-safe error state.
                break
            }
        }
    }

    private func stageSelectedFiles(
        _ urls: [URL]
    ) {
        // Repository implementation required.
    }
}
~~~

**Đây là UI skeleton**; chưa implement streaming copy. Khi user chọn iCloud file chưa tải offline, file provider có thể cần network và trả lỗi. Không giả định File URL từ document picker vĩnh viễn còn quyền đọc.

### 21.1. Security-scoped resource

Khi cần đọc tài liệu ngoài sandbox do Files picker cấp, quản lý scope:

~~~swift
import Foundation

func copySelectedDocument(
    from sourceURL: URL,
    into destinationURL: URL
) throws {
    let allowed = sourceURL
        .startAccessingSecurityScopedResource()
    defer {
        if allowed {
            sourceURL.stopAccessingSecurityScopedResource()
        }
    }

    // Với URL được hệ thống chọn, provider có thể cấp
    // quyền khác nhau tùy copy/import/open mode.
    // Không assume allowed false luôn đồng nghĩa
    // không có quyền (inbox/file thuộc sandbox thì khác).
    try FileManager.default.copyItem(
        at: sourceURL,
        to: destinationURL
    )
}
~~~

**Cần tạo destination bằng tên nội bộ ngẫu nhiên**, trong private staging, không ghi đè file khác. Kiểm tra quota, file signature, format và owner trước local commit. Nếu app cần tham chiếu file ngoài sandbox lâu dài, cân nhắc security-scoped bookmark theo hợp đồng iOS; một cách dễ kiểm soát hơn cho offline attachment là **import copy bền vững**.

### 21.2. Open-in-place so với import-as-copy

UIDocumentPicker có thể mở tài liệu tại nguồn (open-in-place) hoặc import bản sao theo cấu hình. Với open-in-place, app có thể cần security-scoped access và file coordination, không giả định có quyền sửa hoặc giữ URL mãi. Với import copy, app sở hữu bản sao thích hợp cho offline staging nhưng phải quản quota và file protection.

## 22. PhotosPicker/PHPicker và ảnh/video dung lượng lớn

Trên iOS, PhotosPicker/PHPicker cho phép user chọn media cụ thể mà không cấp quyền duyệt toàn bộ thư viện. Kết quả có thể là **PhotosPickerItem/NSItemProvider**, không phải file gốc tự do truy cập trong sandbox.

~~~swift
import SwiftUI
import PhotosUI

struct SelectEvidencePhotosView: View {
    @State private var selected: [PhotosPickerItem] = []

    var body: some View {
        PhotosPicker(
            selection: $selected,
            maxSelectionCount: 5,
            matching: .images
        ) {
            Text("Chọn ảnh hiện trường")
        }
        .onChange(of: selected) { newItems in
            // Repository load items with quota/cancellation.
            // Do not decode full-resolution photo in UI.
            handleSelection(newItems)
        }
    }

    private func handleSelection(
        _ items: [PhotosPickerItem]
    ) {
        // Project-specific importer required.
    }
}
~~~

Với video lớn, **tránh loadTransferable(Data.self)** nếu nó làm giữ cả file trong RAM. Dùng file-backed Transferable representation hoặc NSItemProvider.loadFileRepresentation theo contract, staging vào app-private file, rồi xử lý nền khi user thực sự muốn.

### 22.1. iCloud/low storage

Ảnh trong thư viện có thể chỉ ở iCloud, không có dữ liệu đầy đủ offline. Cho user retry hoặc chọn ảnh khác, không tự giả file trống là import thành công. Trên Android Photo Picker cũng có thể gặp cloud media providers; xử lý streaming errors và network conditions.

## 23. iOS Universal Links, URL schemes và Open URL khác Share Extension

**Nhận một HTTPS URL** để mở báo cáo trong FieldReports có thể dùng **Universal Links**; còn **nhận ảnh/PDF từ Photos/Files trong Share Sheet** thường dùng Share Extension hoặc file picker.

| Tình huống | Đường đúng |
| --- | --- |
| Đồng nghiệp gửi link R-104 qua chat, bấm mở | Universal Link, verify associated domains và server AuthZ |
| Một app chọn Share ảnh tới FieldReports | Share Extension + NSItemProvider |
| User trong FieldReports chọn ảnh từ Photos | PhotosPicker |
| User trong FieldReports mở PDF trong Files | fileImporter/UIDocumentPicker |
| User copy văn bản rồi Paste trong FieldReports | PasteButton/clipboard theo user action |
| User chia sẻ tóm tắt từ FieldReports | ShareLink/UIActivityViewController |

**Không giả định** mọi PDF được gửi từ Share Sheet sẽ gọi application:openURL. Extension là process riêng; URL/app links có routing và trust boundary khác.

### 23.1. URL scheme không thay authenticated authorization

Một app bên ngoài có thể tạo URL chứa reportId bất kỳ. Router phải kiểm tra scheme/host/path/parameters, account/tenant/session generation và gọi backend để xác thực quyền, không chỉ điều hướng theo chuỗi ID. Không đưa access token hoặc thông tin khách hàng vào URL query.

### 23.2. Tránh pasteboard polling

iOS cung cấp PasteButton/Paste APIs theo ngữ cảnh user action. Không âm thầm đọc clipboard trên launch để “tìm nội dung chia sẻ”; việc đó có thể gây thông báo quyền riêng tư và làm người dùng bất an. Chỉ đọc khi user chủ động paste và validate nội dung như dữ liệu không tin cậy.

## 24. NSItemProvider: một mục có nhiều kiểu dữ liệu

Một provider có thể quảng bá UTType.image, .jpeg, .png, .pdf, .url, .plainText hay representation tùy ứng dụng. Chọn kiểu phục vụ nghiệp vụ và hiệu năng:

- Muốn lưu original file: ưu tiên file representation phù hợp.
- Muốn text URL: có thể load object/data đúng UTType và giới hạn length.
- Muốn preview: decode thumbnail size nhỏ, không kéo toàn ảnh 48 MP vào RAM.
- Muốn upload: stage bytes bền vững trên disk trước.
- Nếu provider trả lỗi/không có representation: hiển thị unsupported media, không crash.
- Nếu provider trả nhiều ảnh: giới hạn item count và tổng bytes.

**Không dựa vào file extension được provider báo để xác định nội dung là an toàn.** Kiểm tra magic bytes, decoder/header, compressed/uncompressed sizes, metadata và schema.

### 24.1. loadItem so với loadFileRepresentation

NSItemProvider.loadItem có thể trả các kiểu object khác nhau tùy provider/type; không nên ép một kiểu duy nhất mà không kiểm tra. Với file lớn, loadFileRepresentation giảm nhu cầu giữ toàn bộ bytes trong RAM và cung cấp URL tạm. Đừng chuyển tệp lớn sang String hoặc Data chỉ để truyền qua App Group UserDefaults.

## 25. Chia sẻ dữ liệu nhạy cảm: consent và xuất bản derivative

Trong FieldReports, có ba hình thức dễ nhầm:

1. **Chia sẻ link tới R-104:** Recipient có thể cần đăng nhập và được backend cấp quyền.
2. **Xuất một PDF tóm tắt đã lọc:** User chủ động gửi bản sao; recipient có thể giữ vĩnh viễn.
3. **Mời cộng tác viên vào R-104:** Thay đổi quyền backend, đòi hỏi hành động AuthZ riêng.

**Share sheet chỉ điều khiển việc truyền nội dung ở client**, không thay đổi database ACL. Một link không tự cấp quyền và một file export có thể được sao chép ngoài ứng dụng.

### 25.1. Những thông tin cần loại trước khi share

- GPS/EXIF không thuộc mục đích đã công bố;
- Ghi chú nội bộ, draft comments, token, signed URL;
- Ảnh chứng cứ chưa được duyệt chia sẻ;
- Tên khách hàng/địa chỉ/số điện thoại nếu policy yêu cầu ẩn;
- ID nội bộ có thể dùng để suy ra thông tin nhạy cảm;
- Metadata của PDF chứa author/path/project nội bộ;
- Watermark hoặc thông tin nguồn nếu nghiệp vụ quy định.

**Không có API share nào tự động thực thi privacy policy của FieldReports.** Trước khi mở Sharesheet phải tạo đúng artifact được phép.

## 26. App Group và dữ liệu giữa hai process: trách nhiệm bảo mật

Dùng App Group có nghĩa ứng dụng chính và extension **cùng có thể đọc một container nhất định**, không phải mọi thứ trong sandbox. Vì vậy:

- App Group ID phải cấu hình đúng cho cả app và extension, không cấp entitlement cho target không cần.
- Chỉ đưa vào App Group những files/metadata cần cho handoff.
- Thiết kế cleanup, TTL và quota; không để 10 GB exports tồn đọng.
- Không lưu access token dài hạn trong plaintext file của App Group.
- Nếu extension cần auth, thiết kế Keychain Access Group/keychain sharing phù hợp entitlement và policy, không copy token trực tiếp vào manifest.
- Một extension có thể bị system kill, vì vậy manifest phải recoverable, jobs idempotent.
- Hãy có lock/lease/transaction nếu app và extension cùng cập nhật pending queue.
- Không để extension ghi trực tiếp vào DB business đã mở bởi app chính nếu chưa giải quyết synchronization/migrations.
- Log của extension cũng phải tránh raw media, path nhạy cảm, customer PII.

### 26.1. Lỗi “copy xong nhưng chưa manifest”

Process của extension chết sau khi copy xong media vào App Group nhưng trước khi ghi pending record. Lần sau app chính có thể thấy orphan file. Có cơ chế quét, kiểm tra tuổi, so khớp importId và dọn an toàn; không tuyên bố file đã được nhập vào report khi transaction chưa commit.

### 26.2. Lỗi “manifest có nhưng file thiếu”

Manifest lưu READY trước khi file được di chuyển thành công, rồi process chết. App chính đọc READY nhưng đường dẫn không tồn tại. State machine phải validate file existence/digest và chuyển về NEEDS_RECOVERY/FAILED thay vì hiển thị “Đã nhập”.

## 27. Account isolation và callback đến trễ

An chọn ảnh và bắt đầu nhận vào R-104 thuộc A/X. Khi provider đang tải ảnh từ cloud, An logout và Bình login B/Y.

**Cấm:** Trong callback, lấy currentAccount tại thời điểm đó rồi gán ảnh An vào báo cáo của Bình.

Mỗi import session nên capture:

~~~text
ImportContext:
    importId
    sourceMechanism: SEND | PICKER | SHARE_EXTENSION
    intendedAccountId?
    intendedTenantId?
    intendedReportId?
    sessionGeneration?
    userConfirmedDestination: Boolean
    requestedAt
    importedFileRef?
    status: STAGING | WAITING_FOR_USER |
            VALIDATING | LOCAL_SAVED |
            CANCELED | REJECTED
~~~

Trước khi commit:

1. Kiểm tra import operation còn active và chưa bị cancel.
2. Tài khoản/tenant/report đích đã được người dùng chọn hoặc được xác định an toàn.
3. User hiện hành có quyền gắn attachment với report đó.
4. Nếu account/session generation thay đổi, **không tự đổi owner**. Chuyển WAITING_FOR_USER hoặc xóa file tạm theo policy.
5. Không dùng credential của Bình upload media vốn gắn A.
6. Kiểm tra backend AuthZ riêng khi thực sự đồng bộ.
7. Đừng hiển thị preview file An trong màn hình của Bình.

### 27.1. Share Extension khi không có account active

Extension có thể chạy khi app chưa mở hoặc không có phiên đăng nhập. Nhận file vào App Group pending unassigned, nhưng không tự chọn account gần nhất từ UserDefaults không bảo mật. Khi user vào app, xác thực, xem preview rồi chọn report hợp lệ.

### 27.2. Phân biệt user chọn “Share to FieldReports” và “Gửi lên server”

Lựa chọn của người dùng ở host Share Sheet chỉ cho phép **đưa nội dung tới extension**. Nếu sản phẩm tự upload, phải có UX và consent rõ về account/report/recipient; không coi share intent chung là lệnh tạo network transaction.

## 28. Phòng thủ trước dữ liệu không tin cậy

**Share/Pick từ ứng dụng khác không chứng minh nội dung an toàn.** Một app ngoài có thể gửi URI trỏ tới:

- Provider cố tình trả dữ liệu vô hạn hoặc kích thước sai.
- File PDF chứa active content, link lừa đảo hoặc cấu trúc quá lớn.
- Ảnh nén nhỏ nhưng khi decode có hàng trăm triệu pixels.
- Tệp ZIP giải nén ra nhiều GB hoặc có entry ../ thoát khỏi thư mục đích.
- File có tên ../../database.sqlite, null bytes, ký tự điều khiển hoặc Unicode gây nhầm lẫn.
- Một URL thuộc scheme file:, javascript:, intent: hoặc domain giả mạo.
- Provider trả lỗi SecurityException khi quyền vừa bị thu hồi.
- NSItemProvider quảng bá UTType.pdf nhưng trả tệp khác định dạng.
- Tệp hợp lệ nhưng chứa EXIF GPS hoặc thông tin nhạy cảm.

### 28.1. Quy tắc xác thực nhiều lớp

| Lớp | Kiểm tra | Tại sao |
| --- | --- | --- |
| Entry | ACTION/UTType/MIME/URI scheme, max count | Ngăn loại không hỗ trợ |
| Provider metadata | Display name/size/type chỉ làm hint | Tránh tin metadata dễ giả mạo |
| Read | Max bytes đọc thực, timeout/cancel, stream close | Chống cạn RAM/disk |
| File format | Magic bytes, parser/decoder đáng tin | Chặn spoofing extension |
| Resource budget | Pixel count, frame count, uncompressed size | Chống bomb |
| Sanitization | EXIF/metadata/active content policy | Giảm rò dữ liệu |
| Ownership | Account, tenant, report, session generation | Không nhận nhầm đích |
| Commit | File + DB/outbox atomic-enough + recovery | Chống mất bản nháp |
| Export | Chỉ bản derivative đã lọc có quyền chia sẻ | Không lộ bản gốc |
| Network | TLS, AuthN/AuthZ, canonical ACK | Đúng kết quả server |

### 28.2. URL text không mặc nhiên là deep link an toàn

Một text/plain từ Share Sheet có thể chứa URL. Parser nên chỉ nhận các schemes được sản phẩm hỗ trợ như https, giới hạn độ dài và đối chiếu host/path nếu dùng để mở một đối tượng FieldReports. Không mở tự động mọi URL; không tự fetch remote resource không rõ nguồn chỉ vì một app bên ngoài gửi link.

### 28.3. ZIP path traversal

Khi giải nén, normalize từng path và xác nhận nó nằm trong thư mục đích đã chọn, không dùng tên entry tuyệt đối hoặc ../. Đặt giới hạn tổng số entries, tổng bytes sau giải nén và từng entry; scan content theo policy trước khi coi package hoàn tất.

## 29. Offline-first: nhận vào app không phải upload thành công

Một user gửi ảnh vào FieldReports từ Photos khi không có Internet. Hành vi đúng:

1. App nhận Intent/NSItemProvider.
2. Đọc/copy vào private file hoặc App Group staging đúng lifetime.
3. Kiểm tra file và thông tin đi kèm.
4. User chọn tài khoản/report hoặc chấp nhận nhập thành bản nháp.
5. Ghi local attachment metadata và outbox nếu user đã đồng ý sync.
6. Hiển thị **Đã lưu trên thiết bị** chỉ sau local commit.
7. Lần upload sau dùng file-backed networking theo cơ chế hệ thống phù hợp.
8. Server AuthZ và ACK quyết định **Đã đồng bộ**.
9. Nếu response mất, giữ operation ID để reconcile, không tạo attachment trùng.
10. Dọn files theo retention khi không còn consumer/operation.

**Không xóa source staged file chỉ vì preview đã hiển thị**. Preview cache có thể bị evict; offline draft cần dữ liệu bền vững.

### 29.1. Import transaction khác share transaction

Chia sẻ file ra ngoài là **export**: app tạo một bản sao, cấp quyền truy cập có hạn. Nhận file là **import**: app tạo dữ liệu riêng, tự chịu trách nhiệm validation và persistence. Export không nên làm thay đổi trạng thái backend của report trừ khi user thực sự thực hiện hành động nghiệp vụ riêng.

### 29.2. Nếu user hủy giữa chừng

- Hủy trước khi đọc: bỏ qua, không tạo attachment.
- Hủy khi đang stage: close stream, cleanup partial nếu không còn tham chiếu.
- Hủy sau local commit: hỏi user có muốn xóa bản nháp hay chỉ đóng màn hình.
- Hủy upload: không giả server chưa nhận; nếu outcome không rõ, reconcile.
- Hủy Sharesheet: không coi file đã chia sẻ thành công; tệp export cần cleanup theo TTL chứ không xóa tức thì.

## 30. Vòng đời URI/URL và tiến trình

| Tình huống | Rủi ro | Thiết kế |
| --- | --- | --- |
| Android Activity recreate khi đang đọc URI | LifecycleScope bị cancel | Repository/coordinator quản import, lưu ID |
| Android process kill sau chọn từ picker | Temporary grant/source mất | Copy sớm; nếu chưa xong, yêu cầu user chọn lại |
| Android provider từ cloud không có mạng | openInputStream fail hoặc block | Retry/cancel rõ, không giả file trống |
| Android takePersistableUriPermission không hợp lệ | SecurityException | Bắt lỗi; copy riêng khi phù hợp |
| iOS Share Extension bị OS kill | Temp URL/extension RAM mất | Stage + manifest bền vững theo budget |
| iOS app chính chưa mở | Chưa có tài khoản/report | App Group pending; không auto upload |
| iOS security-scoped resource không còn | File không mở được | start/stop scope đúng, copy trong grant |
| iOS iCloud file chưa local | Provider load fail/đợi network | Hiển thị chọn lại/retry |
| User đổi account trong lúc callback tới | Media gán sai owner | Captured context + generation check |
| Thiết bị gần hết disk | Partial không thể ghi | Quota và cleanup theo journal |

**Không có một API cross-platform đảm bảo một URI/URL tạm còn hợp lệ vĩnh viễn.** Bắt đầu/hoàn tất access đúng scope và persist bytes hoặc quyền theo hệ điều hành khi thật sự cần.

## 31. Chống trùng lặp import và callback race

Một người dùng có thể:

- Chạm Share hai lần;
- Chọn ba ảnh trong nhiều lần;
- Android nhận cùng Intent qua onCreate và onNewIntent nếu routing sai;
- iOS extension callback về sau khi user đã bấm Cancel;
- App chính đọc cùng pending manifest từ App Group hai lần do relaunch;
- Server upload ACK mất khiến retry sinh operation mới.

### 31.1. Mẫu state machine cho import

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> STAGING: Accepted input
    STAGING --> VALIDATING: Bytes copied
    STAGING --> CANCELED: User cancels
    STAGING --> ERROR_RETRYABLE: Provider unavailable
    VALIDATING --> WAITING_FOR_USER: Needs account/report
    VALIDATING --> REJECTED: Unsafe/unsupported
    WAITING_FOR_USER --> LOCAL_COMMIT: User approves destination
    LOCAL_COMMIT --> LOCAL_SAVED: DB commit
    LOCAL_SAVED --> UPLOAD_PENDING: User requests sync
    UPLOAD_PENDING --> REMOTE_UNKNOWN: Server outcome unclear
    UPLOAD_PENDING --> SERVER_CONFIRMED: Canonical ACK
    REMOTE_UNKNOWN --> SERVER_CONFIRMED: Reconciled
    RECEIVED --> CANCELED: User dismisses
~~~

Dùng **importId** ổn định cho một lần import, file digest hoặc source identity để nhận biết nội dung nếu nghiệp vụ muốn chống trùng; không tự động hợp nhất hai attachments giống bytes khi người dùng có thể cố ý đính kèm cùng ảnh vào hai reports khác nhau.

### 31.2. Event owner

Một Android Activity nhận Intent nên chuyển ngay thành ImportCommand có operation ID và scoped owner, rồi chuyển qua repository. UI có thể đóng; khi process quay lại, repository nhận diện command state và không thực thi hai lần.

Trên iOS Share Extension, manifest có importId; app chính claim record bằng transaction/lease. Khi nhận provider callback trễ, nếu record đã CANCELED hoặc owner context khác, không hiển thị hoặc ghi DB.

## 32. Android và iOS: cùng domain, adapter khác nhau

| Vấn đề | Android adapter | iOS adapter |
| --- | --- | --- |
| Chia sẻ text/link | ACTION_SEND/chooser | ShareLink/UIActivityViewController |
| Chia sẻ file | FileProvider content:// + grants | FileRepresentation/UIActivityViewController |
| Nhận từ share sheet | Exported Activity, Intent extras/ClipData | Share Extension, NSExtensionContext/NSItemProvider |
| Chọn ảnh | Android Photo Picker | PhotosPicker/PHPicker |
| Chọn tài liệu | ACTION_OPEN_DOCUMENT/GetContent | fileImporter/UIDocumentPicker |
| File permission tạm | URI read/write flags | Security-scoped URL/provider lifetime |
| Quyền dài hạn | Persistable URI khi được cấp | Security-scoped bookmark khi phù hợp |
| App và extension | Activity/ContentProvider trong app process hoặc process component | App + Share Extension sandbox riêng |
| Chia sẻ dữ liệu giữa components | App-private repository/IPC URI | App Group container + manifest |
| Background sync | WorkManager/UIDT theo use case | URLSession background/BGTask phù hợp |
| Identity/ownership | Scoped local DB + backend AuthZ | Scoped local DB + backend AuthZ |
| Preview | BitmapFactory/ImageDecoder thumbnail | Image I/O/PhotosUI thumbnail |

Một ứng dụng Flutter/React Native/Kotlin Multiplatform có thể **chia sẻ state machine, validation policy, domain repository và API contract**, nhưng không xóa được sự khác nhau về Intent, Share Extension, content URI grants, App Groups và security-scoped URLs. Native bridging cần test riêng.

### 32.1. Những gì không nên chia sẻ bằng một abstraction quá chung

Một hàm universal getLocalPath(externalItem) sẽ thúc đẩy code sai trên cả hai OS: nhiều URI/NSItemProviders không có một local path ổn định. Abstraction nên là **openContentStream hoặc importToDurableFile** có maxBytes, cancellation và ownership context. Nếu cần tải document qua cloud, đưa lỗi/provider state lên domain layer thay vì trả file rỗng.

## 33. FieldReports: ba luồng tích hợp điển hình

### 33.1. Nhận ảnh vào báo cáo

An từ Photos chọn ba ảnh rồi Share to FieldReports. Android giao ACTION_SEND_MULTIPLE với content URIs; iOS mở Share Extension với NSItemProvider attachments. App stage files, kiểm tra size/type, rồi yêu cầu An xác nhận thêm vào R-104. Offline, trạng thái LOCAL_SAVED, không báo server đã biết.

### 33.2. Nhập tài liệu qua Files

An trong FieldReports bấm “Thêm PDF”. Android dùng OpenDocument, iOS fileImporter. Một PDF ở cloud chưa tải có thể cần chờ hoặc báo lỗi. Khi được đọc, app copy vào private storage, kiểm tra PDF hợp lệ và gắn metadata đúng owner/report.

### 33.3. Chia sẻ bản tóm tắt được phép

An bấm “Xuất tóm tắt”. App kiểm tra quyền, sinh PDF đã lọc thông tin nhạy cảm, cho An xem trước rồi mở Android Sharesheet hoặc iOS ShareLink/UIActivityViewController. Bản gốc R-104 không bị đưa trực tiếp cho app khác. Nếu recipient mở link report, backend vẫn thực hiện AuthZ.

### 33.4. Sơ đồ tổng hợp

~~~mermaid
sequenceDiagram
    actor U as An
    participant EXT as Photos/Files
    participant OS as Android Intent / iOS Share Extension
    participant REPO as ImportRepository
    participant FILE as Private/App Group staging
    participant DB as Local DB
    participant API as Backend
    U->>EXT: Chọn media và Share
    EXT->>OS: URI hoặc NSItemProvider
    OS->>REPO: Accepted input + importId
    REPO->>FILE: Bounded copy trong grant
    FILE-->>REPO: Staged file + metadata
    REPO->>REPO: Validate type/size/security
    U->>REPO: Xác nhận account A/X, R-104
    REPO->>DB: Commit attachment + operation
    DB-->>U: Đã lưu trên thiết bị
    Note over DB,API: Network sync là bước riêng
    DB->>API: Upload file-backed, đúng owner
    API-->>DB: Canonical result / reject
    DB-->>U: Đã đồng bộ chỉ sau ACK
~~~

## 34. Những anti-pattern cần phát hiện khi review

**A. Android File(uri.path):** content URI không tương ứng đường dẫn filesystem; dùng ContentResolver.

**B. Android file:// chia sẻ thẳng:** recipient thiếu quyền/OS chặn; dùng FileProvider.

**C. Android provider broad paths:** FileProvider expose cả filesDir; giảm xuống export subdirectory.

**D. Tin intent.mimeType:** MIME là hint, không phải kiểm tra nội dung hay bảo mật.

**E. android:exported=true không validate:** app bất kỳ có thể gọi Activity; kiểm tra mọi payload.

**F. Lưu temp URI vào DB không persist/copy:** grant hết hạn, background worker fail.

**G. Tải hết video vào ByteArray/Data:** tăng RAM không cần thiết; stream/copy có bound.

**H. iOS ShareLink dùng làm receiver:** ShareLink là outbound; nhận từ share sheet cần Share Extension.

**I. iOS Share Extension giả định app chính đang chạy:** process riêng, cần App Group handoff/recovery.

**J. NSItemProvider temp file được dùng sau callback:** file có thể bị thu hồi; copy trong callback.

**K. Không stopAccessingSecurityScopedResource:** rò tài nguyên/quyền scope, cần cân đối start/stop.

**L. Dùng provider displayName làm path:** có thể traversal/collision, dùng random filename.

**M. User chọn Share tức được phép upload:** consent/owner/report phải được xác định.

**N. Không kiểm tra EXIF hoặc PDF metadata:** xuất dữ liệu ngoài ý muốn.

**O. Share chooser hoàn tất tức recipient nhận/đọc:** không có bằng chứng delivery.

**P. Account B xử lý callback A:** vi phạm isolation; dùng captured owner và session generation.

**Q. Chỉ giữ bản nháp trong cache:** khi process kill/hết quota, file biến mất.

**R. Gửi link report mà coi là cấp quyền:** server phải authorize resource độc lập.

**S. Tạo custom chooser thay OS UI không cần thiết:** tăng rủi ro UX/accessibility và policy.

**T. Upload lại sau timeout bằng ID mới:** có thể nhân đôi; stable operation ID và reconciliation.

## 35. Ma trận 64 ca kiểm thử tích hợp hệ thống

Dùng mã ca để báo cáo; thiết bị thật và provider thật có thể có hành vi khác simulator/emulator. Mỗi ca cần ghi **nguồn nội dung, owner/account, quyền/grant, thao tác, kết quả expected, observed, thời gian và verdict**. Không log raw media hay token.

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **SYS01** | Android ACTION_SEND text/plain URL công khai | Android Sharesheet xuất hiện, user chọn target |
| **SYS02** | Android user hủy Sharesheet | App không nói recipient đã đọc |
| **SYS03** | Android gửi report private token trong EXTRA_TEXT | Privacy test FAIL, không cho export |
| **SYS04** | Android share một PDF từ FileProvider | Recipient mở được với temporary READ grant |
| **SYS05** | Android share file:// từ private storage | Anti-pattern bị test chặn |
| **SYS06** | Android FileProvider cấu hình path quá rộng | Security review FAIL |
| **SYS07** | Android FileProvider exported=true không cần thiết | Security review yêu cầu exported=false |
| **SYS08** | Android share URI thiếu GRANT_READ_URI_PERMISSION | Permission error được phát hiện |
| **SYS09** | Android share URI có ClipData nhưng không EXTRA_STREAM | Kiểm tra compatibility và contract, sửa sender |
| **SYS10** | Android ACTION_SEND_MULTIPLE ba JPEG | Receiver đọc đúng ba URIs có grant |
| **SYS11** | Android ACTION_SEND_MULTIPLE > policy item count | Từ chối/lựa chọn lại, không silently truncate |
| **SYS12** | Android sharesheet mixed image/PDF | MIME policy rõ, recipient hỗ trợ hoặc UI giải thích |
| **SYS13** | Android recipient Activity exported=true nhận explicit Intent độc hại | Parser/validator chặn, không commit |
| **SYS14** | Android ACTION_SEND với Intent.type giả PDF | File signature validation chặn |
| **SYS15** | Android ACTION_SEND EXTRA_STREAM null | Không crash, UX unsupported input |
| **SYS16** | Android ClipData chứa null/duplicate URI | Không nhập trùng vô tình, báo lỗi phù hợp |
| **SYS17** | Android nhận content URI và dùng File(uri.path) | Test phát hiện antipattern |
| **SYS18** | Android provider trả displayName ../../data.db | Dùng random internal filename |
| **SYS19** | Android provider trả SIZE null | Đo bytes thực, không false reject/success |
| **SYS20** | Android provider báo 2 MiB nhưng stream 200 MiB | Max bytes thực được thực thi |
| **SYS21** | Android provider ngắt stream giữa chừng | Partial cleanup, không local-saved |
| **SYS22** | Android provider cloud offline | Retry/UX rõ, không tạo file rỗng |
| **SYS23** | Android content:// grant bị thu hồi | Bắt SecurityException, cho user chọn lại |
| **SYS24** | Android API 33+ typed parcelable extra bất thường | Parser xử lý malformed input, không crash |
| **SYS25** | Android onCreate và onNewIntent nhận share trùng | Idempotent import command |
| **SYS26** | Android Activity recreate khi đang import | Repository có owner/operation state |
| **SYS27** | Android Photo Picker chọn một ảnh | Chỉ URI được user chọn, không yêu cầu broad storage |
| **SYS28** | Android GetContent dùng xong và grant hết | File đã copy riêng còn dùng offline |
| **SYS29** | Android OpenDocument persistable permission hợp lệ | Đọc lại được trong scope/OS policy |
| **SYS30** | Android takePersistableUriPermission trên grant không hợp lệ | Bắt lỗi, không giả persist thành công |
| **SYS31** | Android ACTION_CREATE_DOCUMENT chọn export path | Chỉ ghi file người dùng chọn, xử lý cancellation |
| **SYS32** | iOS UIActivityViewController chia sẻ URL public | System share sheet mở qua presenter hợp lệ |
| **SYS33** | iOS UIActivityViewController trên iPad không anchor | Test phát hiện thiếu popover anchor |
| **SYS34** | iOS user đóng Activity View mà không share | Không false delivery acknowledgment |
| **SYS35** | iOS ShareLink chia sẻ public HTTPS URL | Recipient chọn app/system target đúng |
| **SYS36** | iOS ShareLink FileRepresentation PDF | File hợp lệ, tồn tại trong lifetime share |
| **SYS37** | iOS ShareLink file đã bị dọn trước khi provider đọc | Test phát hiện lifecycle bug |
| **SYS38** | iOS Share Extension activation rule quá rộng | Chỉ hiển thị cho types/quantities phù hợp |
| **SYS39** | iOS Share Extension không có App Group entitlement | Không tự đọc sandbox app chính; lỗi rõ |
| **SYS40** | iOS NSItemProvider báo UTType.image nhưng trả invalid file | Reject bằng signature/decoder |
| **SYS41** | iOS provider có nhiều representations | Chọn representation đúng mục tiêu |
| **SYS42** | iOS loadFileRepresentation URL dùng sau callback | Test chặn stale URL |
| **SYS43** | iOS extension copy file trước callback return | File bền vững được lưu trong App Group |
| **SYS44** | iOS extension được host hủy giữa import | Không false success, partial được dọn |
| **SYS45** | iOS extension bị OS terminate sau copy, trước manifest | Orphan recovery đúng |
| **SYS46** | iOS manifest READY nhưng file chưa có | Không import, chuyển NEEDS_RECOVERY |
| **SYS47** | iOS extension hoàn tất request trước staging | Test fail, tránh mất dữ liệu |
| **SYS48** | iOS app chính mở khi extension không còn | Đọc pending import từ App Group |
| **SYS49** | iOS app không đăng nhập khi nhận Share Extension | Pending unassigned, không tự chọn owner |
| **SYS50** | iOS fileImporter chọn iCloud PDF chưa local | Chờ/fail có thể retry, không giả file sẵn |
| **SYS51** | iOS security-scoped URL không stop access | Test leak/resource lifecycle |
| **SYS52** | iOS bookmark hoặc tài liệu bên ngoài bị revoke | Bắt lỗi, yêu cầu chọn lại |
| **SYS53** | iOS PhotosPicker chọn video lớn | File-backed import, không load-all Data |
| **SYS54** | Android/iOS nhập JPEG nhỏ nén, decoded 100 MP | Pixel-count quota từ chối/thumbnail policy |
| **SYS55** | PDF có active content/file malformed | Parser/preview sandbox policy |
| **SYS56** | ZIP có ../ hoặc nhiều entry lớn | Chặn traversal/decompression bomb |
| **SYS57** | User cancel giữa streaming copy | Close source, clean partial, không commit |
| **SYS58** | Device hết dung lượng giữa import | Không báo LOCAL_SAVED; recovery file hợp lệ |
| **SYS59** | Process kill giữa rename và local DB commit | Journal/orphan recovery |
| **SYS60** | An A/X logout, Bình B/Y login khi provider callback đến muộn | Không gắn media A vào B |
| **SYS61** | User chọn Share to FieldReports nhưng chưa chọn report | Không tự upload |
| **SYS62** | Report bị thu hồi AuthZ sau khi user chọn share | Không export trái quyền; không mở content |
| **SYS63** | Export PDF có EXIF/GPS/metadata khách hàng | Privacy test FAIL, tạo derivative đã lọc |
| **SYS64** | Server nhận bytes nhưng ACK mất sau import/upload | REMOTE_UNKNOWN và reconcile stable operation ID |

### 35.1. Phân loại bộ thử

**Unit tests:** Parser action/URI/type/ClipData; chọn UTType; file name generator; quota; state reducer; owner/generation guards; link validation.

**Integration tests:** Android FileProvider grants; ContentResolver giả và provider thật; ActivityResult picker; iOS NSItemProvider file representation; App Group queue; local DB; file staging/recovery.

**Thiết bị thật:** Nhiều hãng Android và API levels; iPhone/iPad, iOS Files/iCloud, Photos; app còn foreground, bị kill hoặc mở qua Share Sheet; ngắt mạng, khóa thiết bị, hết disk.

**Bảo mật:** Explicit malicious Intent, provider size giả, MIME spoofing, path traversal, EXIF/GPS, private URL/token, account switch, backend AuthZ và xóa share export.

**Accessibility:** Android Sharesheet và iOS ShareLink thao tác qua TalkBack/VoiceOver; Dynamic Type, trạng thái loading/cancel, lỗi provider; người dùng phải thấy rõ “Nhập vào báo cáo nào?” và “Bạn sắp chia sẻ gì?”.

**Điều kiện PASS:** User lựa chọn đúng, nội dung được kiểm tra, dữ liệu không bị lộ, local commit bền vững, đường retry rõ và không báo sync/delivery giả. **Không lấy “OS đã mở share sheet” làm tiêu chí thành công duy nhất.**

## 36. Bài tập thực hành: FieldReports nhận và xuất nội dung từ hệ điều hành

### 36.1. Đề bài

An thuộc account A/tenant X, đang sửa báo cáo R-104 offline. Trong ứng dụng Photos, An chọn ba JPEG rồi dùng Share tới FieldReports. Từ Files, An nhập một PDF. Một ứng dụng bản đồ gửi URL đến vị trí công trường. Sau khi xem trước, An muốn xuất một bản PDF tóm tắt cho đồng nghiệp qua Android Sharesheet hoặc iOS ShareLink. Một tệp có thể nằm ở cloud, có thể lớn, và An có thể logout trước khi provider load xong. Bình đăng nhập sau đó.

Thiết kế lỗi hiện tại:

~~~text
onShareReceived(input):
    file = File(input.uri.path)
    name = input.providerDisplayName
    destination = filesDir + "/" + name
    bytes = readAllBytes(file)
    database.addAttachment(currentAccount, bytes)
    immediatelyUpload(currentToken, bytes)

onExportReport(reportId):
    file = internalDatabaseFile(reportId)
    intent = ACTION_SEND + file:// + GLOBAL_READ_PERMISSION
    showChooser()
    markReportSharedAndDelivered()

onIOSShareExtension:
    tempURL = provider.loadFileRepresentation()
    UserDefaults.shared["pendingURL"] = tempURL
    completeRequest()
    openHostAppImmediately()

onLogout:
    currentAccount = nextAccount
    keepAllImportCallbacks()
~~~

### 36.2. Nhiệm vụ

1. Chỉ ra ít nhất **18 lỗi** về quyền, filesystem, memory, process boundaries, consent và account isolation.
2. Lập ma trận chọn SEND, SEND_MULTIPLE, Photo Picker, OpenDocument/GetContent, UIActivityViewController, ShareLink và Share Extension.
3. Vẽ sơ đồ tiếp nhận ảnh vào R-104, có source grant, staging, validation, owner selection, local commit và upload tách riêng.
4. Viết Kotlin ACTION_SEND text và ACTION_SEND_MULTIPLE với URI grants.
5. Cấu hình Android FileProvider manifest và một path XML hẹp cho PDF export.
6. Viết Kotlin receiver Activity/exported intent filter, parser, clipData handling và ContentResolver streaming.
7. Giải thích vì sao content URI không được xử lý bằng File(uri.path).
8. Phân biệt Android GetContent, OpenDocument và Photo Picker; đề xuất khi nào persist grant và khi nào nên copy.
9. Viết Swift UIActivityViewController và ShareLink share link public hoặc PDF Transferable.
10. Phác thảo Share Extension NSExtensionContext/NSItemProvider với UTType filter và loadFileRepresentation.
11. Đề xuất App Group pending import schema, copy lifetime và crash recovery.
12. Viết fileImporter/UIDocumentPicker flow có security-scoped access.
13. Xử lý iOS video lớn mà không loadTransferable(Data.self) cho cả file.
14. Thiết kế sanitization cho EXIF GPS, PDF metadata, invalid MIME và ZIP traversal.
15. Xử lý nguồn nội dung bị thu hồi quyền hoặc ở cloud/offline.
16. Xử lý An logout/Bình login trước callback, không tự gán file cho B.
17. Giải thích vì sao Share Sheet completion không là bằng chứng người nhận đã đọc.
18. Thiết kế export policy: link với AuthZ khác file PDF có thể bị lưu ngoài hệ thống.
19. Tạo ma trận **ít nhất 30 ca SYS01–SYS64**, gồm Android grants, iOS extension lifecycle, oversized files, user cancel và account switching.
20. Xây dựng release gates cho bảo mật, durability, UX, performance và accessibility.

### 36.3. Mẫu bài nộp

~~~text
A. Intent/Share API decision matrix
    direction, source app, platform, content type,
    UI control, lifetime, required permission

B. Data contract
    importId, ownerAccount/tenant/report,
    original media type hint, observed size,
    staged file, state, consent, session generation

C. Interaction diagrams
    Android: Sharesheet → Intent → ContentResolver → DB
    iOS: Share Extension → NSItemProvider → App Group → DB
    Export: User approval → filtered file → system share UI

D. Security checklist
    type verification, quotas, filename handling,
    account isolation, EXIF/metadata, AuthZ

E. Test report
    SYSxx, OS/device, provider/app,
    action, expected outcome, observed result, verdict
~~~

### 36.4. Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi tự thiết kế xong</summary>

**Android:** ACTION_SEND/EXTRA_TEXT cho link, ACTION_SEND/EXTRA_STREAM cho file, ACTION_SEND_MULTIPLE cho danh sách. Dùng Intent.createChooser, FileProvider content URI và FLAG_GRANT_READ_URI_PERMISSION; receiver Activity exported phải validate Intent. Với tệp từ app khác, dùng ContentResolver.openInputStream, không File(uri.path). Photo Picker chọn ảnh, OpenDocument có thể cấp persistable grant; offline upload ưu tiên staging riêng.

**iOS:** ShareLink/UIActivityViewController là outbound. Share Extension là inbound từ host app, nhận NSExtensionContext/NSItemProvider; NSItemProvider loadFileRepresentation trả URL tạm cần copy trong callback. Dùng App Group handoff, không giả định extension mở app chính. fileImporter dùng security-scoped access theo scope, có thể copy vào private staging.

**Tính đúng:** Share/import không tự upload hoặc tạo backend permission. Khi logout đổi account, giữ owner bất biến; callback trễ không commit vào user mới. Chỉ báo LOCAL_SAVED sau local commit và SERVER_SYNCED sau canonical ACK.

**Bảo mật:** Tệp/digest/type được validate, dung lượng có bound, filename không làm path. Export là derivative đã lọc; link recipient phải được backend AuthZ.

</details>

## 37. Checklist trước khi phát hành

### 37.1. Intent và sharing API

- [ ] Chọn đúng cơ chế theo chiều nhận/chia sẻ/chọn file/mở link.
- [ ] Không tự dựng custom chooser khi OS Sharesheet đủ đáp ứng.
- [ ] ACTION_SEND text có MIME text/plain và EXTRA_TEXT đúng.
- [ ] ACTION_SEND file dùng EXTRA_STREAM chứa content URI đọc được.
- [ ] ACTION_SEND_MULTIPLE có URI list phù hợp và số items giới hạn.
- [ ] ClipData và FLAG_GRANT_READ_URI_PERMISSION được gắn đúng.
- [ ] Không phát tán file:// đường dẫn riêng.
- [ ] Android FileProvider exported=false và grantUriPermissions=true.
- [ ] FileProvider paths hẹp, không expose DB/token/whole filesDir.
- [ ] FileProvider authority khớp app ID/build flavors.
- [ ] Android recipient Activity có intent-filter MIME phù hợp, exported khi cần.
- [ ] Exported Activity validate explicit Intents, không tin chooser đã lọc.
- [ ] Android onCreate/onNewIntent không nhập lại trùng.
- [ ] URI scheme, ClipData, item count và file type đều được kiểm tra.
- [ ] Không dùng File(uri.path) cho content URI.
- [ ] ContentResolver IO chạy ngoài main thread và có cancellation.
- [ ] Provider displayName/size/type chỉ là hints.
- [ ] Tệp được copy vào private staging trước background work nếu cần.
- [ ] Android Photo Picker/GetContent/OpenDocument chọn theo mục đích.
- [ ] takePersistableUriPermission chỉ dùng khi grant hỗ trợ, có handling.
- [ ] Không xin broad media/storage permission chỉ cho một item picker.

### 37.2. iOS/SwiftUI/Share Extension

- [ ] UIActivityViewController có presenter phù hợp và anchor trên iPad.
- [ ] ShareLink item là Transferable representation có format rõ.
- [ ] FileRepresentation trỏ tới file export thật, còn tồn tại đủ lâu.
- [ ] Không coi share UI completion là recipient delivery proof.
- [ ] Có Share Extension khi thực sự cần nhận từ host share UI.
- [ ] Share Extension activation rules hẹp theo UTTypes/count.
- [ ] Input NSExtensionContext và NSItemProvider được validate.
- [ ] Không ép cast một input item thành UIImage/Data không kiểm soát.
- [ ] NSItemProvider loadFileRepresentation được copy trong callback.
- [ ] Không giữ temp file URL sang app chính mà không copy.
- [ ] App và extension có cùng App Group entitlement khi cần.
- [ ] App Group chỉ chứa pending files/metadata cần handoff.
- [ ] Pending queue có state/importId/recovery/TTL/quota.
- [ ] completeRequest chỉ sau khi lưu bền vững theo contract.
- [ ] Extension có đường hủy/lỗi và không tự hứa mở app chính.
- [ ] fileImporter/UIDocumentPicker dùng security-scoped access đúng.
- [ ] stopAccessingSecurityScopedResource cân bằng với start.
- [ ] iCloud/cloud documents unavailable được xử lý có retry.
- [ ] PhotosPicker không load video lớn vào Data RAM vô hạn.
- [ ] Universal Links/deep links được tách khỏi Share Extension.
- [ ] Không đọc clipboard âm thầm khi app launch.

### 37.3. Bảo mật và offline durability

- [ ] Input URI/UTType/MIME chỉ là hints, không là security proof.
- [ ] Kiểm tra signature/decoder, bytes thực, pixel count, frame count.
- [ ] Có quotas file count, size, aggregate bytes, decompressed size.
- [ ] Tên file do provider cấp không được ghép thành filesystem path.
- [ ] Giới hạn file type và URL scheme/host theo product policy.
- [ ] Có chống ZIP path traversal và decompression bomb.
- [ ] EXIF GPS, PDF metadata và nội dung cá nhân được lọc khi export.
- [ ] Không đưa internal database, keys, tokens hoặc raw customer data ra share.
- [ ] User xác nhận export hoặc nhập vào account/report thích hợp.
- [ ] Share-to-app không tự được coi là lệnh upload server.
- [ ] Staged files có owner, app-private storage, TTL/quota/retention.
- [ ] File move + DB commit có journal/orphan recovery.
- [ ] Import callback đến trễ không ghi vào account khác.
- [ ] Logout/switch làm cache/preview không lộ dữ liệu cũ.
- [ ] Backend kiểm tra AuthN/AuthZ khi upload/download/share link.
- [ ] Local saved và server synced là hai trạng thái riêng.
- [ ] Upload retry dùng stable operation ID khi remote outcome unknown.
- [ ] Log/analytics không chứa raw URI có token, file content, EXIF.
- [ ] Có privacy disclosure và data retention cho exports.

### 37.4. Kiểm thử và UX

- [ ] Có test Android file/URI grant trên thiết bị thật.
- [ ] Có test Android Activity launch và onNewIntent trong multi-task.
- [ ] Có test cloud provider và revoked URI access.
- [ ] Có test Android OpenDocument persist/reboot/restore.
- [ ] Có test FileProvider scope và exported receiver malicious Intent.
- [ ] Có test iOS Sharesheet trên iPhone và iPad.
- [ ] Có test iOS Share Extension host Photos, Files và cloud providers.
- [ ] Có test App Group entitlement/migration/crash handoff.
- [ ] Có test iOS security-scoped URL và temporary representation.
- [ ] Có test corrupt file, huge media, disk full và user cancellation.
- [ ] Có test account A logout/B login khi callback cũ về.
- [ ] Có test privacy của export PDF/link và mất AuthZ.
- [ ] Có test TalkBack/VoiceOver, cỡ chữ lớn, loading/progress/error.
- [ ] Không báo share thành công hay sync khi chưa đủ bằng chứng.
- [ ] Chỉ phát hành khi không có cross-account leak hoặc mất draft sau local commit.

## 38. Tài liệu tham khảo

Những API/contract dưới đây có thể thay đổi theo Android API level, targetSdk, AndroidX, iOS SDK, Xcode và loại file provider. Trước khi dùng mã vào production, đối chiếu tài liệu chính thức với target của dự án và thử trên thiết bị thật.

### 38.1. Android

1. [Android Developers — Send data to other apps](https://developer.android.com/training/sharing/send).
2. [Android Developers — Send data with Android Sharesheet](https://developer.android.com/develop/ui/compose/sharing/send).
3. [Android Developers — Receive data from other apps](https://developer.android.com/training/sharing/receive).
4. [Android Developers — Sharing files securely](https://developer.android.com/training/secure-file-sharing).
5. [Android Developers — Setting up file sharing](https://developer.android.com/training/secure-file-sharing/setup-sharing).
6. [Android Developers — Sharing files](https://developer.android.com/training/secure-file-sharing/share-file).
7. [Android Developers — Requesting a shared file](https://developer.android.com/training/secure-file-sharing/request-file).
8. [Android — FileProvider reference](https://developer.android.com/reference/androidx/core/content/FileProvider).
9. [Android — Intent reference](https://developer.android.com/reference/android/content/Intent).
10. [Android — ClipData reference](https://developer.android.com/reference/android/content/ClipData).
11. [Android — ContentResolver reference](https://developer.android.com/reference/android/content/ContentResolver).
12. [Android — ContentProvider reference](https://developer.android.com/reference/android/content/ContentProvider).
13. [Android — OpenableColumns](https://developer.android.com/reference/android/provider/OpenableColumns).
14. [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider).
15. [Android Developers — Activity result APIs](https://developer.android.com/training/basics/intents/result).
16. [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker).
17. [Android Developers — Access documents and other files](https://developer.android.com/training/data-storage/shared/documents-files).
18. [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific).
19. [Android Developers — Permissions best practices](https://developer.android.com/training/permissions/usage-notes).
20. [Android Developers — App Links](https://developer.android.com/training/app-links).
21. [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters).
22. [Android Developers — Secure inter-process communication](https://developer.android.com/privacy-and-security/security-tips).

### 38.2. Apple / iOS

23. [Apple — ShareLink](https://developer.apple.com/documentation/swiftui/sharelink).
24. [Apple — Core Transferable](https://developer.apple.com/documentation/coretransferable).
25. [Apple — Transferable](https://developer.apple.com/documentation/coretransferable/transferable).
26. [Apple — FileRepresentation](https://developer.apple.com/documentation/coretransferable/filerepresentation).
27. [Apple — UIActivityViewController](https://developer.apple.com/documentation/uikit/uiactivityviewcontroller).
28. [Apple — App and system extensions](https://developer.apple.com/documentation/technologyoverviews/app-extensions).
29. [Apple — Share Extension Programming Guide](https://developer.apple.com/library/archive/documentation/General/Conceptual/ExtensibilityPG/Share.html).
30. [Apple — NSExtensionContext](https://developer.apple.com/documentation/foundation/nsextensioncontext).
31. [Apple — NSExtensionItem](https://developer.apple.com/documentation/foundation/nsextensionitem).
32. [Apple — NSItemProvider](https://developer.apple.com/documentation/foundation/nsitemprovider).
33. [Apple — Uniform Type Identifiers](https://developer.apple.com/documentation/uniformtypeidentifiers).
34. [Apple — UIDocumentPickerViewController](https://developer.apple.com/documentation/uikit/uidocumentpickerviewcontroller).
35. [Apple — SwiftUI fileImporter](https://developer.apple.com/documentation/swiftui/view/fileimporter(ispresented:allowedcontenttypes:allowsmultipleselection:oncompletion:)).
36. [Apple — Providing access to directories](https://developer.apple.com/documentation/foundation/url/startaccessingsecurityscopedresource()).
37. [Apple — App Groups](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.security.application-groups).
38. [Apple — PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker).
39. [Apple — PhotosUI framework](https://developer.apple.com/documentation/photosui).
40. [Apple — Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains).
41. [Apple — Universal Links](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content).
42. [Apple — Background URLSession](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
43. [Apple — Protecting files with Data Protection](https://developer.apple.com/documentation/security/protecting-files-using-data-protection).
44. [Apple — Human Interface Guidelines: Share and action](https://developer.apple.com/design/human-interface-guidelines/sharing).

### 38.3. Bảo mật và giao thức

45. [OWASP MASVS — Platform Interaction](https://mas.owasp.org/MASVS/07-MASVS-PLATFORM/).
46. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
47. [OWASP MASVS — Privacy](https://mas.owasp.org/MASVS/08-MASVS-PRIVACY/).
48. [OWASP MASTG — Mobile Security Testing Guide](https://mas.owasp.org/MASTG/).
49. [IETF — HTTP Semantics RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
50. [IETF — URI Generic Syntax RFC 3986](https://www.rfc-editor.org/rfc/rfc3986).

## 39. Mười bất biến kiến trúc

**I1 — Intentional sharing:** Người dùng chọn nội dung/đích; ứng dụng không tự chia sẻ toàn bộ dữ liệu riêng.

**I2 — Scoped capability:** Một content URI/security-scoped URL chỉ là khả năng truy cập có lifetime và scope; không tự là đường dẫn bền vững.

**I3 — Untrusted input:** MIME/UTType/name/size từ provider là hints; nội dung cần validate và có limits.

**I4 — Durable import:** Nội dung cần offline/background phải được copy vào private staged file hoặc dùng persisted permission hợp lệ; phải có recoverability.

**I5 — Process separation:** iOS Share Extension không mặc nhiên chia sẻ sandbox/lifecycle của app chính; dùng App Group hoặc API chính thức.

**I6 — Export privacy:** Tài liệu chia sẻ là derivative được phép công bố, không trực tiếp là DB, token hoặc bản nháp chưa được duyệt.

**I7 — Owner immutability:** Account/tenant/report đích không bị đổi bởi callback đến muộn sau login/logout.

**I8 — Consent boundaries:** Share to app không đồng nghĩa upload lên server; mở Sharesheet không đồng nghĩa người nhận đã lưu.

**I9 — Server AuthZ:** Link report và attachment upload/download luôn có kiểm tra quyền nghiệp vụ riêng.

**I10 — Honest outcomes:** Local file saved, share activity completed và canonical backend ACK là những kết quả khác nhau, không nhập vào một trạng thái “SUCCESS”.

## 40. Kết luận và ghi nhớ

**Trên Android**, gửi text/file qua ACTION_SEND hoặc ACTION_SEND_MULTIPLE + Android Sharesheet; dùng FileProvider content:// URI và quyền đọc tạm khi xuất file. Khi nhận, coi exported Activity và mọi Intent là đầu vào không tin cậy, dùng ContentResolver để đọc stream, không dùng File(uri.path). Photo Picker, GetContent và OpenDocument phục vụ các nhu cầu chọn nội dung khác nhau và có quyền truy cập khác nhau.

**Trên iOS**, UIActivityViewController/ShareLink/Transferable dành cho chia sẻ ra ngoài; Share Extension + NSExtensionContext/NSItemProvider nhận nội dung từ host app, thường cần App Group để handoff bền vững. FileImporter/UIDocumentPicker dùng security-scoped access đúng scope; URL từ provider có thể là tạm thời và phải copy trong thời hạn được phép.

**Trên cả hai nền tảng**, hãy giữ ranh giới giữa **nhận**, **xác thực dữ liệu**, **lưu cục bộ**, **chia sẻ**, **đồng bộ server** và **mở nội dung được phân quyền**. Thiết kế này giúp FieldReports hoạt động offline, có thể phục hồi sau process death, tôn trọng quyết định của người dùng và không để báo cáo của tài khoản A bị lộ sang tài khoản B.
