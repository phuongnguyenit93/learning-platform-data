# Giới hạn thao tác đọc ghi và phạm vi xuất của provider

Trong ứng dụng Android dùng **Kotlin và Jetpack Compose**, người dùng có thể tạo ghi chú, đính kèm tệp, lưu dữ liệu ngoại tuyến bằng **Room**, đồng bộ với **WorkManager** và chia sẻ một ghi chú dưới dạng PDF cho ứng dụng khác. Thao tác chia sẻ tưởng như chỉ cần chọn tệp rồi gửi `Uri`, nhưng phía nhận có thể là một ứng dụng ngoài sự kiểm soát của chúng ta. Nếu cấu hình provider quá rộng hoặc cấp quyền ghi không cần thiết, ứng dụng nhận có thể truy cập ngoài phạm vi tài liệu người dùng định chia sẻ, sửa nội dung, hoặc tiếp tục sử dụng dữ liệu sau khi người gửi tưởng rằng đã “thu hồi quyền”.

Bài thuộc chương **Chia sẻ an toàn** giải thích cách **giới hạn thao tác đọc/ghi** và **phạm vi xuất dữ liệu của ContentProvider/FileProvider**. Mục tiêu là chỉ cho phép ứng dụng nhận đọc **bản xuất cụ thể, có chủ đích**, không lộ database, tệp khác hay các ghi chú của tài khoản khác. Ví dụ xuyên suốt: tài khoản `acct-A` chọn xuất ghi chú `note-42` thành PDF; ứng dụng tạo một bản sao chia sẻ trong vùng được phép và gửi qua Android Sharesheet. Nội dung bài kết nối với ViewModel/Compose, Room, phiên đăng nhập và công việc nền, nhưng **không đánh đồng quyền truy cập URI với quyền backend**.

## 1. Mục tiêu và giả định bảo mật

Sau bài học, bạn có thể:

1. Phân biệt **`android:exported`**, quyền `readPermission/writePermission` và **quyền URI tạm thời** như `FLAG_GRANT_READ_URI_PERMISSION`.
2. Khai báo `FileProvider` với `exported="false"`, `grantUriPermissions="true"` và danh sách đường dẫn XML **chỉ bao phủ thư mục xuất**.
3. Tạo tệp xuất riêng biệt, dùng `FileProvider.getUriForFile()` và `ACTION_SEND`/`EXTRA_STREAM`/`ClipData` để chia sẻ **chỉ quyền đọc**.
4. Phân biệt **chia sẻ sang ứng dụng khác** với **xuất ra vị trí do người dùng chọn qua SAF `ACTION_CREATE_DOCUMENT`**.
5. Thiết kế `ContentProvider` chỉ đọc với `openFile()` từ chối `"w"`/`"rw"` và giới hạn ID tệp, không ánh xạ `uri.path` thành đường dẫn tùy ý.
6. Hiểu vì sao không được dùng `root-path`/mở toàn bộ cache, không cấp `WRITE` khi chỉ gửi PDF và không xem revoke URI là cách xóa bản sao bên nhận.
7. Phối hợp export với **phiên tài khoản**, trạng thái ghi chú trong Room, Compose và WorkManager mà không để callback/worker xuất nhầm tài khoản.
8. Kiểm thử **ứng dụng nhận được cấp quyền** và **ứng dụng không được cấp quyền**, cả thao tác đọc, ghi, path traversal, cleanup và rò rỉ metadata.

**Giả định để học:** một ghi chú có `accountId="acct-A"`, `noteId="note-42"`. Người dùng đã đăng nhập hợp lệ, yêu cầu **chia sẻ một bản PDF chỉ đọc**. PDF được tạo từ bản dữ liệu mà tầng repository cho phép xuất; ứng dụng nhận không được quyền sửa Room hay đọc các tệp khác. Các mã ID, gói ứng dụng, giới hạn kích thước trong ví dụ là dữ liệu minh họa; khi triển khai thực tế phải căn theo chính sách bảo mật và hợp đồng sản phẩm.

## 2. Mô hình đe dọa: “chỉ chia sẻ một tệp” nghĩa là gì?

Trước khi viết intent, hãy xác định ranh giới tin cậy:

```text
                     ỨNG DỤNG GỬI (tin cậy trong phạm vi app)
┌──────────────────────────────────────────────────────────────┐
│ Room: notes, attachments, account/session, outbox            │
│                                                              │
│ Người dùng chọn: xuất note-42 của acct-A                     │
│             │                                                │
│             ▼                                                │
│ Kiểm tra phiên + quyền xuất + lọc trường nhạy cảm            │
│             │                                                │
│             ▼                                                │
│ Tạo snapshot PDF trong filesDir/share_outgoing/<random>.pdf  │
│             │                                                │
│             ▼                                                │
│ FileProvider: content://.../outgoing/<random>.pdf             │
└─────────────┬────────────────────────────────────────────────┘
              │ ACTION_SEND + READ URI grant
              ▼
   Android Sharesheet → ỨNG DỤNG NHẬN (không mặc nhiên tin cậy)
              │
              ├── Có thể đọc URI đã được cấp.
              ├── KHÔNG được mở các URI khác chưa cấp.
              ├── KHÔNG được ghi ngược vào bản gốc.
              └── Có thể lưu/copy bản nhận theo khả năng của nó.
```

**Tài sản cần bảo vệ:** bản nháp chưa được người dùng chọn, ghi chú tài khoản khác, file database Room, token phiên, cấu hình DataStore, attachment gốc, metadata của tên tệp và nội dung PDF chưa biên tập. **Tác nhân không tin cậy** gồm ứng dụng bên nhận, một ứng dụng khác đoán URI, hoặc ứng dụng vô tình/ác ý nhận share intent. **Ranh giới** là URI grant cụ thể và các kiểm tra của hệ điều hành/provider.

### 2.1. Những bất biến phải giữ

1. **Chỉ xuất dữ liệu người dùng đã chọn:** không đưa cả thư mục ghi chú hay toàn bộ database cho ứng dụng nhận; chỉ tạo bản xuất với trường, phạm vi account/note và định dạng đã cho phép.
2. **Quyền tối thiểu:** chia sẻ PDF để đọc thì chỉ cấp READ; không kèm `FLAG_GRANT_WRITE_URI_PERMISSION`.
3. **Provider không mở toàn bộ ứng dụng:** chỉ định thư mục riêng cho bản xuất; không cấu hình root path hoặc chia sẻ trực tiếp tệp Room/token.
4. **Không mặc định tin target:** Sharesheet có thể đưa tệp tới ứng dụng do người dùng chọn; ứng dụng gửi không còn kiểm soát mọi bản sao sau khi target đã đọc.
5. **Không có đặc quyền ngoài backend:** URI grant không thay xác thực/authorization của API cloud, và quyền xem note trong UI không tự cho phép xuất mọi nội dung.
6. **Dữ liệu đầu ra đã hoàn tất trước share:** không cho đọc bản PDF đang được ghi một nửa; không thay nội dung phía dưới cùng một URI sau khi chia sẻ mà không có hành động rõ.
7. **Khi hủy share không kết luận file đã bị xóa ở mọi nơi:** cần dọn file của app theo chính sách, còn ứng dụng nhận có thể đã có bản copy.

### 2.2. Ba khái niệm thường bị nhầm

| Khái niệm | Là gì? | Không có nghĩa là gì? |
| --- | --- | --- |
| `android:exported="false"` trên provider | Provider không mở các lời gọi thông thường của ứng dụng ngoài qua cơ chế exported. | Không được cấp URI riêng: app vẫn có thể chia sẻ URI với grant hợp lệ. |
| `android:grantUriPermissions="true"` | Cho phép cấp quyền URI theo cơ chế Android cho đối tượng nhận phù hợp. | Tự động chia sẻ mọi URI; app vẫn phải chủ động gửi và grant. |
| `FLAG_GRANT_READ_URI_PERMISSION` trong intent | Cho phép app nhận được Android cấp quyền đọc tới URI liên quan của lần chia sẻ. | Quyền ghi, quyền liệt kê cả thư mục hoặc quyền đọc mọi tệp cùng authority. |

**Kết luận ban đầu:** phạm vi xuất phải được giới hạn **từ dữ liệu nghiệp vụ, thư mục FileProvider, URI cụ thể, bit quyền và thời gian xử lý**. Chỉ đặt một flag trong intent không thay được các lớp còn lại.

## 3. Content URI, quyền đọc/ghi và lifetime của grant

URI như `content://com.example.notes.fileprovider/exports/a1b2.pdf` chỉ là **định danh tài nguyên**, không phải một file path cho mọi ứng dụng. Bên nhận truy cập qua `ContentResolver`; Android/provider kiểm tra quyền tương ứng, và provider quyết định tài nguyên nào thực sự được cung cấp.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Scheme | `content://` | Truy cập qua ContentProvider, không phải đường dẫn file tuyệt đối. |
| Authority | `com.example.notes.fileprovider` | Định danh provider của ứng dụng gửi. |
| URI path | `/exports/a1b2.pdf` | Định danh tương đối do provider ánh xạ; không được tự hiểu là `/storage/...`. |
| READ grant | `FLAG_GRANT_READ_URI_PERMISSION` | Cho phép mở luồng đọc trong phạm vi URI được cấp. |
| WRITE grant | `FLAG_GRANT_WRITE_URI_PERMISSION` | Cho phép thao tác ghi ở phạm vi phù hợp **nếu** provider hỗ trợ; không cấp khi chỉ share PDF đọc. |
| Persistable grant | SAF `ACTION_OPEN_DOCUMENT` trong trường hợp hợp lệ | Loại quyền có thể giữ lâu dài theo điều kiện; **không mặc nhiên có** với FileProvider share. |

### 3.1. READ không phải WRITE

Đối với bản xuất PDF:

- Ứng dụng nhận dùng `contentResolver.openInputStream(uri)` để đọc nội dung.
- Không cấp `WRITE` vì mục đích không phải để ứng dụng nhận chỉnh sửa bản sao trong vùng app gửi.
- Bên nhận cố `openOutputStream(uri)` hoặc `openFileDescriptor(uri,"rw")` phải **không được sửa dữ liệu** theo mô hình đã chọn, nhờ không có quyền ghi và/hoặc provider chỉ đọc.
- Không thử sửa bằng `java.io.File(uri.path)`: phần path của URI content không phải file path hợp lệ ở process nhận.

**Giới hạn thực tế:** nếu cấp quyền READ tới một tệp, ứng dụng nhận có thể **copy toàn bộ bytes** vào nơi nó kiểm soát. Thu hồi quyền sau đó chỉ ảnh hưởng quyền truy cập nguồn theo hệ thống, **không thu hồi các bản copy đã được tạo**. Đừng hứa “chỉ xem một lần” nếu không có một giao thức đặc biệt và threat model khác.

### 3.2. URI grant thường là tạm thời

Khi gửi `ACTION_SEND` với URI và READ flag, Android cấp quyền tạm cho thành phần nhận được khởi chạy theo cơ chế tương ứng. Tuổi thọ cụ thể liên quan đến lifecycle hoạt động/khả năng grant của hệ thống; **không lập kế hoạch dữ liệu dài hạn dựa vào grant share tạm**. Nếu bên nhận cần một bản dài hạn, họ có thể **copy tệp** theo chính sách của họ, hoặc người dùng chọn một luồng xuất/lưu khác.

Không dùng `takePersistableUriPermission()` trên một URI FileProvider vừa gửi để kỳ vọng nó trở thành quyền SAF lâu dài. Persistable access thuộc các intent/provider có hỗ trợ thích hợp, điển hình `ACTION_OPEN_DOCUMENT`; share intent chỉ đọc **không tự là persistable grant**.

### 3.3. Phân biệt `exported` với URI grant

Một provider đặt `exported="true"` có thể cho phép ứng dụng khác **tiếp cận provider ở phạm vi rộng hơn** tùy permission và implementation; chỉ dựa vào “không ai biết authority” là không an toàn. Với mục đích xuất tệp cho target được chọn, cấu hình thích hợp thường là **`exported="false"` + `grantUriPermissions="true"`**; Android vẫn cho target truy cập URI cụ thể đã được cấp, trong khi truy cập không có grant bị chặn.

Không đặt provider public chỉ để “Sharesheet đọc được”. Nếu có yêu cầu xuất một ContentProvider công khai cho đối tác được phép, cần thiết kế **permission/authorization riêng** chứ không gỡ mọi rào chắn của provider hiện có.

## 4. Chọn kênh xuất phù hợp: Sharesheet hay SAF?

Mục đích người dùng quyết định API:

| Hành động người dùng | Cách Android phù hợp | Quyền và kết quả |
| --- | --- | --- |
| **Gửi một PDF sang email, chat, trình đọc** | `ACTION_SEND`/Sharesheet + `FileProvider`. | Cấp READ tạm cho URI bản xuất; người nhận có thể lưu copy. |
| **Gửi nhiều tệp** | `ACTION_SEND_MULTIPLE` + danh sách URI/`ClipData` + READ flag. | Cấp quyền đọc cho từng URI được đưa vào share; không gửi cả thư mục. |
| **Lưu một bản PDF vào nơi người dùng chọn** | SAF `ACTION_CREATE_DOCUMENT` / `ActivityResultContracts.CreateDocument`. | Ứng dụng ghi vào URI đích do người dùng chọn; không cần chia sẻ FileProvider nội bộ cho app nhận. |
| **Chọn tệp bên ngoài để app đọc lâu dài** | SAF `ACTION_OPEN_DOCUMENT`, xử lý persistable READ nếu hợp lệ. | App **nhận** quyền từ provider ngoài; khác với việc **xuất** tệp của chính app. |
| **Gắn ảnh từ thư viện theo cơ chế chọn ảnh** | Android Photo Picker khi phù hợp. | Cấp quyền đọc ảnh được chọn; không nên mở rộng quyền file tùy tiện. |
| **Tích hợp với đối tác cần API riêng** | ContentProvider có contract/permission/URI scope rõ. | Cần thiết kế mã đọc/ghi, metadata, auth và test cross-app. |

**Điểm khác nhau quan trọng:** `CreateDocument` là luồng **app đang ghi một bản mới do người dùng chỉ định đích**; `ACTION_SEND` là luồng **app cấp cho bên khác quyền đọc một URI thuộc app**. Không dùng `FileProvider` như cách giả lập nút “Save as...” khi hệ thống đã có SAF phù hợp.

## 5. FileProvider: giới hạn cả provider lẫn thư mục được xuất

`androidx.core.content.FileProvider` là lựa chọn thông dụng để chia sẻ file của ứng dụng với các app khác thông qua `content://` và quyền URI tạm. Nó ánh xạ **những thư mục được phép** tới các root ảo được khai báo bằng XML. Đây là một **allowlist thư mục**, vì vậy phải đặt thư mục xuất ở vị trí riêng, không cho lộ cả cây dữ liệu nội bộ.

### 5.1. Một thư mục chỉ chứa bản xuất

Giả sử ứng dụng lưu:

```text
app-private filesDir/
├── documents/                   ← bản gốc, KHÔNG chia sẻ
├── auth/                        ← cấu hình bí mật, KHÔNG chia sẻ
├── internal_state/              ← dữ liệu nội bộ, KHÔNG chia sẻ
└── share_outgoing/              ← CHỈ các bản đã chuẩn bị để xuất
    ├── 3a9c...e2.pdf
    └── 8bd1...ab.pdf
```

Khi người dùng bấm **Chia sẻ**, repository tạo một **bản PDF hoàn chỉnh** trong `filesDir/share_outgoing/` rồi mới lấy URI. Không chuyển thẳng đường dẫn một attachment gốc, tệp database Room hoặc file cache của phiên đăng nhập. Nội dung bản xuất phải được lọc/biên tập theo chính sách trước khi nằm trong vùng có thể chia sẻ.

### 5.2. Khai báo provider trong AndroidManifest.xml

```xml
<!-- app/src/main/AndroidManifest.xml — bên trong <application> -->
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="com.example.notes.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/share_file_paths" />
</provider>
```

Ý nghĩa:

- `android:name` trỏ tới AndroidX FileProvider.
- `android:authorities` phải **khớp chính xác** với chuỗi dùng trong `FileProvider.getUriForFile()`. Ví dụ chọn package ID giả `com.example.notes`; sản phẩm thật nên tạo authority duy nhất theo application ID/variant để tránh collision, và phải nhất quán cả manifest lẫn Kotlin.
- `android:exported="false"`: không công khai provider cho các app bên ngoài gọi tùy ý.
- `android:grantUriPermissions="true"`: hỗ trợ cấp quyền URI cho recipient theo share intent.
- Metadata `android.support.FILE_PROVIDER_PATHS` trỏ tới allowlist thư mục.

**Không** đổi `exported` thành `true` chỉ vì ứng dụng nhận báo thiếu quyền: nguyên nhân thường là URI chưa được gắn đúng vào intent/ClipData hoặc thiếu READ grant. Giải quyết bằng cấp quyền tối thiểu, không bằng mở public cả provider.

### 5.3. File paths XML chỉ cho đúng vùng xuất

```xml
<!-- app/src/main/res/xml/share_file_paths.xml -->
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="exports"
        path="share_outgoing/" />
</paths>
```

Theo cấu hình này, FileProvider có thể ánh xạ những tệp **nằm dưới** `filesDir/share_outgoing/`. Nó không tự cấp quyền cho mọi tệp ở đó: vẫn cần tạo URI và cấp grant phù hợp cho bên nhận. Tuy nhiên, nếu ứng dụng tạo grant cho một tệp khác trong cùng folder, FileProvider **có khả năng** phục vụ tệp đó. Do đó bảo vệ cần nằm ở **cả bước lựa chọn file và phát grant**, không chỉ XML.

Tránh những cấu hình quá rộng:

```xml
<!-- CẢNH BÁO: ví dụ cấu hình KHÔNG nên dùng cho chia sẻ ghi chú -->
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <!-- Có thể đưa cả vùng rộng của filesystem vào phạm vi export. -->
    <root-path name="everything" path="." />
    <!-- Bao phủ nhiều tệp app không muốn chia sẻ. -->
    <files-path name="all_private_files" path="." />
</paths>
```

Ngay cả khi provider không exported, một lỗi code cấp grant nhầm tệp trong cấu hình quá rộng có thể làm lộ dữ liệu. Không dùng `root-path`, `external-path` bao trùm bộ nhớ công cộng hoặc `files-path path="."` chỉ để “chữa” lỗi `getUriForFile` ném `IllegalArgumentException`; hãy **di chuyển bản xuất vào đúng folder allowlist**.

### 5.4. FileProvider paths không phải bộ lọc “chỉ PDF”

`<files-path path="share_outgoing/">` giới hạn **đường dẫn**, không tự kiểm tra định dạng tệp hoặc nội dung. Nếu ứng dụng vô tình lưu JSON chứa token vào folder này rồi cấp URI, FileProvider không tự phân biệt “đây không phải PDF”. Cần thêm kiểm soát:

- Chỉ tạo tệp từ **generator PDF có kiểm soát**, không dựa vào extension `.pdf` của đầu vào chưa kiểm tra.
- Giới hạn các loại bản xuất theo chức năng và chính sách, không cho caller tùy ý chọn đường dẫn.
- Đặt tên không chứa email, mã tài khoản, title nhạy cảm hoặc path do người dùng nhập.
- Dùng MIME type `application/pdf` khi gửi để recipient hiểu định dạng; MIME chỉ là metadata, không thay xác minh nội dung.
- Kiểm tra cả những tệp phụ sinh ra trong quá trình tạo PDF (thumbnails, ảnh, log), không bỏ chúng trong cùng thư mục được chia sẻ nếu không cần.

## 6. Chuẩn bị bản PDF chỉ đọc, hoàn chỉnh rồi mới cấp URI

Tầng export nên nhận **định danh account/note của thao tác người dùng** và truy cập repository đã kiểm tra quyền; không nhận một `File(path)` bất kỳ từ deep link. Dữ liệu nguồn có thể đến từ Room, nhưng phải bảo đảm đúng tài khoản và phân loại private/public của ghi chú.

### 6.1. Tách thao tác chuẩn bị bản xuất khỏi thao tác chia sẻ

Ví dụ tầng dữ liệu để nhận nội dung xuất:

```kotlin
// com.example.notes.share.ExportSource.kt
package com.example.notes.share

data class ExportableNote(
    val accountId: String,
    val noteId: String,
    val titleForPdf: String,
    val bodyForPdf: String
)

interface ExportSource {
    // Chỉ trả dữ liệu khi account hiện hành đúng,
    // ghi chú tồn tại và người dùng có quyền xuất.
    suspend fun authorizedSnapshot(
        accountId: String,
        noteId: String
    ): ExportableNote
}

interface PdfRenderer {
    // Ví dụ dùng byte array cho bài đơn giản;
    // tệp lớn nên xuất theo stream có giới hạn.
    suspend fun render(note: ExportableNote): ByteArray
}
```

**Hợp đồng quan trọng:** `authorizedSnapshot()` không được chỉ `SELECT * FROM notes WHERE noteId = :noteId`; phải lọc đúng `accountId` từ phiên đáng tin và kiểm tra quyền nghiệp vụ. Một backend đang offline có thể không được truy vấn tức thì: chính sách phải quy định việc xuất nội dung đã cache có cần online authorization/reauth hay không. Không tự giả định mọi ghi chú cache đều được phép chia sẻ.

### 6.2. Repository ghi một tệp riêng biệt bằng tên ngẫu nhiên

```kotlin
// com.example.notes.share.PdfExportRepository.kt
package com.example.notes.share

import android.content.Context
import android.net.Uri
import androidx.core.content.FileProvider
import java.io.File
import java.io.IOException
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class ReadyPdfExport(
    val uri: Uri,
    val mimeType: String = "application/pdf",
    val safeDisplayName: String = "ghi-chu.pdf"
)

class PdfExportRepository(
    private val context: Context,
    private val source: ExportSource,
    private val renderer: PdfRenderer
) {
    suspend fun prepare(
        accountId: String,
        noteId: String
    ): ReadyPdfExport = withContext(Dispatchers.IO) {
        val snapshot = source.authorizedSnapshot(
            accountId = accountId,
            noteId = noteId
        )
        check(snapshot.accountId == accountId)
        check(snapshot.noteId == noteId)

        val bytes = renderer.render(snapshot)
        // Giới hạn ví dụ 10 MiB; điều chỉnh theo sản phẩm.
        require(bytes.isNotEmpty() &&
            bytes.size <= 10 * 1024 * 1024) {
            "PDF export size is invalid"
        }

        val directory = File(
            context.filesDir, "share_outgoing"
        )
        check(directory.isDirectory || directory.mkdirs()) {
            "Cannot create export directory"
        }

        val randomName = UUID.randomUUID().toString()
            .replace("-", "")
        val temporary = File(directory, randomName + ".part")
        val finalFile = File(directory, randomName + ".pdf")

        try {
            temporary.outputStream().use { output ->
                output.write(bytes)
                output.flush()
            }
            if (!temporary.renameTo(finalFile)) {
                throw IOException("Failed to finalize PDF export")
            }
        } catch (error: Exception) {
            temporary.delete()
            finalFile.delete()
            throw error
        }

        // Phải khớp authority trong AndroidManifest.xml.
        val uri = FileProvider.getUriForFile(
            context,
            context.packageName + ".fileprovider",
            finalFile
        )
        ReadyPdfExport(uri = uri)
    }
}
```

Đây là ví dụ giới hạn nội dung cho bài học:

- `PdfRenderer` là giao diện cho **bộ tạo PDF thực**, không phải mã tạo PDF hoàn chỉnh. Một sản phẩm có PDF lớn nên **ghi stream** tới tệp tạm, giới hạn số byte và cleanup trên lỗi; không `readBytes()` hoặc giữ nhiều bản trong RAM.
- Tệp có tên **UUID không chứa thông tin cá nhân**. Nó được tạo trong thư mục allowlist và chỉ đưa URI cho recipient khi file đã được finalize.
- Đổi tên tệp tạm sang `.pdf` trong **cùng thư mục** tránh tình trạng recipient đọc một file PDF đang viết. Mẫu `renameTo` chỉ được chấp nhận nếu thành công; trong code production nên kiểm tra thêm semantics filesystem và cleanup khi fail.
- Vùng `share_outgoing` **không chứa** bản ghi Room gốc, token hay các file nội bộ khác. Nếu vô tình lưu tệp mật ở đây, XML path không ngăn được việc cấp grant cho tệp đó.
- Nếu `getUriForFile()` lỗi do authority hoặc đường dẫn, **không** mở rộng allowlist sang toàn bộ `filesDir` để chữa tạm. Sửa cấu hình/đường dẫn đúng và dọn tệp đã tạo theo chính sách.
- Tệp xuất vẫn tồn tại trong app-private storage cho tới khi app xóa; **việc share không tự xóa file sau khi target đọc**.

**Giới hạn chủ động:** ví dụ `prepare()` chưa thực thi quota tổng của thư mục, dọn file bỏ dở khi crash, kiểm soát nhiều xuất đồng thời, kiểm tra bản PDF có hợp lệ về cấu trúc hay xử lý content encryption. Những điều đó cần thêm trong sản phẩm thật; không xem `.pdf` là bằng chứng dữ liệu an toàn chỉ vì extension đúng.

### 6.3. Vì sao không truyền một đường dẫn thô?

Một mẫu nên tránh:

```kotlin
// SAI: file:// path lộ cấu trúc filesystem và có thể bị Android chặn.
// val uri = Uri.fromFile(File(context.filesDir, "my-secret.pdf"))
// intent.putExtra(Intent.EXTRA_STREAM, uri)
```

Thay bằng `FileProvider.getUriForFile()`, tách rõ vùng được xuất và dùng grant tối thiểu. Ứng dụng nhận không cần hoặc không nên biết absolute path của tệp trong process gửi.

## 7. Sharesheet: cấp READ cho URI cụ thể, không cấp WRITE

Sau khi repository trả về `ReadyPdfExport`, Activity có thể tạo share intent. Hãy nhớ đây là **side effect** xuất phát từ thao tác người dùng. Không gọi `startActivity()` trực tiếp từ thân Composable trong mỗi recomposition.

### 7.1. ACTION_SEND với EXTRA_STREAM và ClipData

```kotlin
// com.example.notes.share.ShareIntentFactory.kt
package com.example.notes.share

import android.content.ClipData
import android.content.Intent

fun pdfShareIntent(export: ReadyPdfExport): Intent =
    Intent(Intent.ACTION_SEND).apply {
        type = export.mimeType

        // Tài liệu đính kèm theo contract ACTION_SEND.
        putExtra(Intent.EXTRA_STREAM, export.uri)

        // Khai báo chính URI được cấp quyền; hữu ích cho
        // hệ thống và recipient ở các luồng giao nhận khác nhau.
        clipData = ClipData.newRawUri(
            "PDF export", export.uri
        )

        // Chỉ READ: không kèm FLAG_GRANT_WRITE_URI_PERMISSION.
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
```

Trong Activity:

```kotlin
// Được gọi sau khi đã prepare và người dùng xác nhận chia sẻ.
val sendIntent = pdfShareIntent(readyPdfExport)
val chooser = Intent.createChooser(
    sendIntent,
    "Chọn ứng dụng nhận PDF"
)
startActivity(chooser)
```

`Intent.createChooser()` dùng Android Sharesheet cho người dùng chọn target; trong luồng này, cờ READ và `ClipData` được khai báo trên **intent nguồn** để hệ thống cấp quyền cho URI được share. Không phát broadcast tùy tiện chứa `uri.toString()` hoặc ghi URI lên clipboard như cách thay thế chia sẻ có kiểm soát.

**Vì sao thêm cả `EXTRA_STREAM` và `ClipData`?** `ACTION_SEND` sử dụng `EXTRA_STREAM` theo hợp đồng trao đổi dữ liệu. `ClipData` làm URI mà hệ thống dùng để xét grant rõ ràng, giúp xử lý việc cấp quyền phù hợp khi intent được chuyển tiếp qua chooser/target. Đây không phải hai tệp khác nhau; cả hai cùng tham chiếu **một bản PDF**.

### 7.2. Nguyên tắc không cấp quyền ghi

Các dòng sau **không thuộc cấu hình share PDF chỉ đọc**:

```kotlin
// KHÔNG làm trong luồng chia sẻ chỉ đọc:
// sendIntent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
// sendIntent.addFlags(
//     Intent.FLAG_GRANT_READ_URI_PERMISSION or
//     Intent.FLAG_GRANT_WRITE_URI_PERMISSION
// )
```

Không có nhu cầu cho recipient chỉnh sửa tệp PDF trong thư mục riêng của ứng dụng gửi. Nếu chức năng sản phẩm là “mở để chỉnh sửa” và cho phép ghi ngược, cần một contract riêng, quyền ghi được người dùng chủ động chấp thuận, xử lý conflict và kiểm tra mức độ tin cậy. **Đừng tái sử dụng** thao tác READ-only share với cờ WRITE tùy tiện.

### 7.3. Nhiều tệp: mỗi URI phải được phép riêng

Khi người dùng chọn nhiều PDF, có thể dùng `ACTION_SEND_MULTIPLE` với `ArrayList<Uri>` và `ClipData` chứa **đúng tập URI**. Không cấp quyền trên một URI thư mục rồi hy vọng recipient chỉ đọc hai file người dùng chọn. Ví dụ phần dựng ClipData:

```kotlin
// Snippet nằm trong nơi đã có val files: List<ReadyPdfExport>
// và đã xác minh toàn bộ file thuộc phạm vi người dùng chọn.
import android.content.ClipData
import android.content.Intent
import android.net.Uri

val uris = ArrayList<Uri>(files.map { it.uri })
require(uris.isNotEmpty())
val clip = ClipData.newRawUri("Export 1", uris.first())
uris.drop(1).forEach { uri ->
    clip.addItem(ClipData.Item(uri))
}

val multiIntent = Intent(Intent.ACTION_SEND_MULTIPLE).apply {
    type = "application/pdf"
    putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris)
    clipData = clip
    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
}
```

**Thận trọng:** mỗi URI phải đến từ repository đã kiểm tra account/note và quyền xuất. Nếu một trong ba tệp không được phép chia sẻ, không được âm thầm đưa nó vào danh sách chỉ vì ở cùng thư mục. Thêm nhiều URI làm tăng phạm vi lộ dữ liệu; UI nên hiển thị số lượng và loại tệp sắp gửi trước khi xác nhận.

### 7.4. Chia sẻ cho package cụ thể

Khi tích hợp với ứng dụng đối tác đã biết trước, một intent **explicit** vẫn có thể cấp READ URI theo nguyên tắc trên. Với các API cần gọi `Context.grantUriPermission(targetPackage, uri, READ)` trực tiếp, chỉ cấp cho **package đã xác minh mục tiêu thực sự** và chỉ đúng URI/bit cần thiết. Không quét danh sách tất cả app rồi grant cho toàn bộ chỉ để tránh lỗi `SecurityException`.

Với phần lớn hành động “Chia sẻ...” dành cho người dùng, Sharesheet + READ grant qua intent là lựa chọn dễ kiểm soát hơn việc cấp quyền thủ công cho mọi handler. Nếu có lý do phải cấp grant thủ công, cần ghi nhận cách thu hồi và kiểm thử phạm vi, vì quyền được cấp trực tiếp có thể có vòng đời khác grant liên quan đến Activity nhận.

### 7.5. Người nhận thử mở tệp

Ứng dụng nhận được URI và dùng `ContentResolver` như sau:

```kotlin
// Chạy bên app nhận, trong luồng có grant từ share intent.
// Không gọi File(uri.path).
import android.content.Context
import android.net.Uri
import java.io.FileNotFoundException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun readSharedPdfHeader(
    context: Context,
    uri: Uri
): ByteArray = withContext(Dispatchers.IO) {
    val stream = context.contentResolver.openInputStream(uri)
        ?: throw FileNotFoundException("Provider returned no stream")
    stream.use { input ->
        val buffer = ByteArray(16)
        val count = input.read(buffer)
        if (count < 0) byteArrayOf()
        else buffer.copyOf(count)
    }
}
```

Ví dụ chỉ đọc **tối đa 16 byte** làm bằng chứng stream mở được. Đây không phải parser PDF hoặc cách xác minh nội dung an toàn. App nhận cần kiểm tra dữ liệu đầu vào, kích thước, định dạng, MIME type và tránh đọc vô hạn vào RAM; **ngay cả URI được cấp bởi một provider có vẻ hợp lệ vẫn là input không tin cậy**.

## 8. “Xuất bản sao ra Downloads” là SAF CreateDocument, không phải FileProvider

Nếu người dùng muốn lưu PDF vào một vị trí họ chọn (Documents, thư mục cloud, vùng được quản lý bởi provider khác), luồng thích hợp thường là **Storage Access Framework** qua `ACTION_CREATE_DOCUMENT` hoặc `ActivityResultContracts.CreateDocument("application/pdf")`.

### 8.1. Chọn đích để ghi một bản mới

```kotlin
// Bên trong một Composable; dữ liệu PDF đã được chuẩn bị
// ở tầng use case, không block main khi ghi.
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts

val savePdfLauncher = rememberLauncherForActivityResult(
    contract = ActivityResultContracts.CreateDocument(
        "application/pdf"
    ),
    onResult = { targetUri ->
        // Null: người dùng hủy chọn đích, không có tệp để ghi.
        // URI != null: gửi URI vào ViewModel/use case để ghi PDF.
        if (targetUri != null) {
            onSaveToSelectedDestination(targetUri)
        }
    }
)

// Gọi chỉ từ một nút/hành động:
// savePdfLauncher.launch("ghi-chu.pdf")
```

Đây là snippet ghép vào màn hình: `onSaveToSelectedDestination` là callback use case chưa được khai báo ở đây. Không chuyển URI này thành File path cục bộ bằng `File(uri.path)`. Đây là **URI đích do bên ngoài quản lý**, không phải URI do FileProvider nội bộ xuất.

### 8.2. Ghi bằng ContentResolver trên dispatcher IO

```kotlin
// com.example.notes.share.SafPdfWriter.kt
package com.example.notes.share

import android.content.Context
import android.net.Uri
import java.io.FileNotFoundException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class SafPdfWriter(
    private val context: Context
) {
    suspend fun write(
        destination: Uri,
        pdfBytes: ByteArray
    ) = withContext(Dispatchers.IO) {
        require(pdfBytes.isNotEmpty())
        val output = context.contentResolver
            .openOutputStream(destination, "w")
            ?: throw FileNotFoundException(
                "Document provider did not return an output stream"
            )
        output.use { stream ->
            stream.write(pdfBytes)
            stream.flush()
        }
    }
}
```

**Quyền ghi ở đây khác FileProvider share:** người dùng đã chọn đích từ SAF, và app có quyền theo grant từ picker để ghi bản mới. Không có lý do cấp WRITE cho một recipient bên ngoài đối với bản PDF nội bộ của app. `"w"` là chế độ mở stream do provider đích xử lý; tính năng truncate/overwrite của mode có thể khác theo provider, vì vậy app phải kiểm thử cách xử lý khi ghi không thành công, dung lượng thiếu hoặc provider cloud bị mất mạng. Nếu cần bảo đảm snapshot không bị viết nửa, thiết kế cơ chế staging/commit nếu provider hỗ trợ.

### 8.3. Kết quả “user hủy” khác lỗi I/O

- Nếu `CreateDocument` trả `null`, user không chọn đích. **Không ghi**, không gọi đó là lỗi quyền.
- Nếu có URI nhưng `openOutputStream` lỗi, phải báo **xuất chưa hoàn tất**, tránh thông báo “Đã lưu vào Downloads”.
- Sau khi ghi thành công, file đã thuộc nơi do người dùng chọn. Việc app xóa cache `share_outgoing` **không xóa bản SAF vừa lưu**.
- Không mặc định quyền SAF có thể dùng mãi sau reboot; nếu cần ghi lại sau nhiều phiên, xem contract/persistable grant phù hợp và xử lý quyền riêng. Một lần xuất tại foreground thường không cần giữ quyền lâu dài.

### 8.4. Khác biệt về mục tiêu bảo mật

`ACTION_SEND`: người dùng **trao bản sao hoặc quyền đọc tạm** cho một app nhận; việc app nhận làm với bytes sau đó nằm ngoài quyền kiểm soát của app gửi.

`ACTION_CREATE_DOCUMENT`: người dùng **chọn nơi lưu một bản mới**, app là tác nhân **ghi vào URI đích**. App vẫn phải bảo vệ nội dung nguồn khi tạo PDF; không coi vị trí được chọn là không thể rò rỉ dữ liệu nếu đó là provider cloud hoặc vùng dùng chung.

## 9. ContentProvider tùy biến: từ chối ghi ở tầng provider

Khi `FileProvider` và cơ chế READ grant đã đáp ứng yêu cầu, **không cần tự viết provider**. Nhưng một sản phẩm có thể muốn một hợp đồng riêng, ví dụ `content://.../exports/<id>`, không tiết lộ tên file thật và **từ chối toàn bộ chế độ ghi, insert/update/delete** dù có ai đó gọi API ngoài dự kiến.

Một custom provider có thể làm được điều này, nhưng nó tạo thêm bề mặt code bảo mật cần kiểm tra. Không đổi sang `exported="true"` để app ngoài gọi dễ hơn; dùng grant URI cụ thể như FileProvider.

### 9.1. Manifest của provider chỉ đọc

```xml
<!-- Bên trong <application>; authority là ví dụ cố định -->
<provider
    android:name=".share.ReadOnlyExportProvider"
    android:authorities="com.example.notes.readonly"
    android:exported="false"
    android:grantUriPermissions="true" />
```

Nó là **provider khác** với FileProvider ở mục 5. Có thể giữ **một trong hai cách**, không cần cả hai để gửi một PDF. Bản production phải bảo đảm authority tương ứng application ID/variant và URI do app tạo thực sự trỏ đến provider dự định.

### 9.2. Định dạng URI và tên file không lấy từ path tùy ý

Ví dụ custom URI:

```text
content://com.example.notes.readonly/exports/3a9c...e2
                                   └── ID ngẫu nhiên hợp lệ
```

Không cho caller đặt URI như:

```text
content://com.example.notes.readonly/exports/../../auth/token.json
content://com.example.notes.readonly/exports/../../../databases/notes.db
```

Provider phải **phân tích URI thành các segment có cấu trúc**, validate ID và ánh xạ ID tới file trong thư mục được phép. Dùng `File(uri.path)`, `File(baseDir, uri.lastPathSegment)` mà không validate, hoặc chấp nhận `../` từ input có thể tạo lỗi truy cập ngoài thư mục (*path traversal*).

### 9.3. Ví dụ chỉ cho phép openFile(..., "r")

```kotlin
// com.example.notes.share.ReadOnlyExportProvider.kt
package com.example.notes.share

import android.content.ContentProvider
import android.content.ContentValues
import android.database.Cursor
import android.database.MatrixCursor
import android.net.Uri
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import java.io.File
import java.io.FileNotFoundException

class ReadOnlyExportProvider : ContentProvider() {
    private val validId = Regex("[0-9a-f]{32}")

    override fun onCreate(): Boolean = true

    private fun resolve(uri: Uri): File {
        if (uri.authority != "com.example.notes.readonly") {
            throw FileNotFoundException("Unknown authority")
        }
        val parts = uri.pathSegments
        if (parts.size != 2 || parts[0] != "exports") {
            throw FileNotFoundException("Unknown export path")
        }
        val id = parts[1]
        if (!validId.matches(id)) {
            throw FileNotFoundException("Invalid export ID")
        }

        val app = context
            ?: throw FileNotFoundException("Provider is not ready")
        val root = File(
            app.filesDir, "share_outgoing"
        ).canonicalFile
        val candidate = File(root, id + ".pdf").canonicalFile

        // Phòng trường hợp symbolic link hoặc mapping không dự kiến.
        if (candidate.parentFile != root ||
            !candidate.isFile) {
            throw FileNotFoundException("Export unavailable")
        }
        return candidate
    }

    override fun getType(uri: Uri): String? =
        if (uri.authority == "com.example.notes.readonly" &&
            uri.pathSegments.size == 2 &&
            uri.pathSegments[0] == "exports" &&
            validId.matches(uri.pathSegments[1])
        ) "application/pdf" else null

    override fun openFile(
        uri: Uri,
        mode: String
    ): ParcelFileDescriptor {
        if (mode != "r") {
            throw FileNotFoundException(
                "Read-only exports do not support writing"
            )
        }
        return ParcelFileDescriptor.open(
            resolve(uri),
            ParcelFileDescriptor.MODE_READ_ONLY
        )
    }

    override fun query(
        uri: Uri,
        projection: Array<out String>?,
        selection: String?,
        selectionArgs: Array<out String>?,
        sortOrder: String?
    ): Cursor {
        val file = resolve(uri)
        val cols = projection ?: arrayOf(
            OpenableColumns.DISPLAY_NAME,
            OpenableColumns.SIZE
        )
        // Chỉ hỗ trợ metadata phổ biến, không tiết lộ path thật.
        require(cols.all {
            it == OpenableColumns.DISPLAY_NAME ||
                it == OpenableColumns.SIZE
        }) { "Unsupported query projection" }

        val cursor = MatrixCursor(cols)
        cursor.addRow(
            cols.map { col ->
                when (col) {
                    OpenableColumns.DISPLAY_NAME -> "ghi-chu.pdf"
                    OpenableColumns.SIZE -> file.length()
                    else -> null
                }
            }.toTypedArray()
        )
        return cursor
    }

    override fun insert(
        uri: Uri,
        values: ContentValues?
    ): Uri? = throw UnsupportedOperationException("Read-only")

    override fun delete(
        uri: Uri,
        selection: String?,
        selectionArgs: Array<out String>?
    ): Int = throw UnsupportedOperationException("Read-only")

    override fun update(
        uri: Uri,
        values: ContentValues?,
        selection: String?,
        selectionArgs: Array<out String>?
    ): Int = throw UnsupportedOperationException("Read-only")
}
```

**Ranh giới của ví dụ:**

- `exported=false` và `grantUriPermissions=true` để Android quản lý khả năng truy cập **từ bên ngoài** thông qua URI grant. Code `openFile` chỉ nhận `"r"`, và các API ghi ném lỗi.
- Đường dẫn thật luôn sinh từ **ID 32 chữ hex hợp lệ** trong `filesDir/share_outgoing/`; không dùng đường dẫn do caller chỉ định. `canonicalFile` và kiểm tra `parentFile` nhằm ngăn chuyển file ra ngoài root qua symlink/mapping bất thường.
- `query` chỉ tiết lộ display name chung và size, không tiết lộ đường dẫn nội bộ hay tiêu đề ghi chú. Provider sản phẩm thật phải cân nhắc metadata có nhạy cảm không; ngay cả kích thước tệp cũng có thể tiết lộ thông tin.
- `getType` chỉ trả MIME generic theo dạng path. Không dùng response này như kiểm tra đầy đủ người dùng đã được cấp quyền hay PDF có nội dung hợp lệ.
- Đây là **minh họa các method lõi**; code production còn cần xử lý authority theo build variant, concurrency, URI/cursor contracts với client, quyền gọi provider và kiểm thử toàn diện. Nếu đã dùng FileProvider đúng cách, một custom provider thường là tăng độ phức tạp không cần thiết.

### 9.4. Sinh URI cho custom provider chỉ sau khi kiểm tra quyền xuất

```kotlin
import android.net.Uri

fun exportUriForValidatedId(id: String): Uri {
    require(Regex("[0-9a-f]{32}").matches(id))
    return Uri.Builder()
        .scheme("content")
        .authority("com.example.notes.readonly")
        .appendPath("exports")
        .appendPath(id)
        .build()
}
```

Hàm này chỉ **định dạng URI**, không cấp quyền. Caller phải bảo đảm ID vừa được repository cấp cho một bản PDF hợp lệ và **người dùng đã yêu cầu export**. Sau đó cùng sử dụng `ACTION_SEND`, `ClipData` và `FLAG_GRANT_READ_URI_PERMISSION` như mục 7. Không xuất một endpoint có thể lấy arbitrary ID bằng deep link rồi tự tạo grant mà không kiểm tra account/note/snapshot.

### 9.5. Khi nào cần `readPermission`/`writePermission`?

Với provider **không exported** chỉ cấp URI tạm cho một bản chia sẻ, không nhất thiết phải khai báo permission chữ ký phức tạp chỉ để thực hiện ACTION_SEND. Với một API provider **có chủ đích mở cho đối tác**:

- `android:permission` có thể bảo vệ tổng thể, hoặc dùng `android:readPermission` và `android:writePermission` để tách mức quyền.
- Nếu tạo permission tùy chỉnh, phải xác định **protectionLevel** và ai được phép cài/dùng; signature permission phù hợp hơn với tích hợp giữa ứng dụng cùng nhà phát hành khi hợp đồng yêu cầu.
- `android:pathPermission` và các rule grant theo path có thể giới hạn thêm, nhưng regex/path URI **không thay** xác thực người gọi, kiểm tra operation và danh sách ID hợp lệ.
- Một provider exported phải được xem như **bề mặt API bên ngoài** có khả năng bị gọi không hợp lệ. Không dựa vào việc đường dẫn “khó đoán” như hàng rào duy nhất.

**Không biến custom provider thành một HTTP API backend mini** mà không có thiết kế permission, ownership, audit và xử lý thay đổi quyền. Trường hợp chỉ cần user gửi PDF qua Sharesheet nên dùng FileProvider và URI grant tạm.

## 10. Giới hạn phạm vi dữ liệu trước khi tạo tệp

Việc bảo vệ URI là **quá muộn** nếu bản PDF đã chứa dữ liệu không được phép xuất. Một ghi chú có thể có nhiều trường: title, body, nhãn “riêng”, ảnh đính kèm, danh sách người chia sẻ, ID của ghi chú khác, lịch sử chỉnh sửa, thông tin người dùng và dữ liệu chưa gửi lên server.

### 10.1. Kiểm tra phạm vi account, note và loại dữ liệu

Repository xuất phải xét:

1. **Tài khoản đang hoạt động** thật từ session/DI, không tin `accountId` lấy thẳng từ deep link hay form.
2. **Quyền xuất** theo ứng dụng và backend khi yêu cầu, phân biệt quyền xem và quyền chia sẻ (ví dụ một note được chia sẻ view-only có thể không cho xuất attachment).
3. **Ghi chú hiện tại** có thuộc account/tài nguyên được phép và người dùng đã chọn đúng note không.
4. **Chính sách riêng tư**: nếu ghi chú riêng cần BiometricPrompt trước khi export, xác thực lại phải xảy ra ở foreground trước thao tác tạo bản xuất. Không biến việc UI đã xem trước đó thành quyền xuất vô hạn.
5. **Trường được đưa vào bản xuất**: có đưa ảnh, metadata, lịch sử và nội dung chưa đồng bộ không? Phải rõ trên giao diện, không âm thầm gộp dữ liệu khác.
6. **Trạng thái offline**: bản local có thể khác bản server. Nếu xuất bản đang offline, thông báo rõ **“Bản đang lưu trên thiết bị”**, không gọi nó là bản đã xác nhận trên máy chủ.

### 10.2. Ví dụ sai do thiếu lọc tài khoản

```kotlin
// DAO sai về scope trong ứng dụng nhiều tài khoản:
// @Query("SELECT * FROM notes WHERE noteId = :noteId")
// suspend fun find(noteId: String): NoteEntity?

// DAO tốt hơn về scope:
// @Query("""
//     SELECT * FROM notes
//     WHERE accountId = :accountId AND noteId = :noteId
// """)
// suspend fun find(accountId: String, noteId: String): NoteEntity?
```

Ngay cả truy vấn có `accountId` vẫn cần xác minh ID từ session đã xác thực và quyền nghiệp vụ. Room là cache nội bộ; nếu tài khoản A đã logout và B login, worker dùng toàn bộ cache theo noteId có thể xuất nhầm dữ liệu A nếu không khóa route/repository theo account.

### 10.3. Loại bỏ metadata và nội dung ngoài ý định

Khi tạo PDF từ note:

- Không nhét access token, device ID, đường dẫn local, nội dung debug hoặc JSON đối tượng Room vào PDF.
- Nếu định dạng xuất có metadata author/creator/title, xác định những trường nào được phép lộ; tránh title riêng của người dùng khi không cần.
- Không dùng tên file `“bi-mat-tai-chinh-acct-A.pdf”` khiến thông tin bị lộ trên Sharesheet dù recipient chưa mở file; dùng tên chung hoặc tên đã được người dùng xác nhận.
- Nếu kèm ảnh, chỉ kèm những ảnh được người dùng chọn và có quyền truy cập/phân phối; không tự lấy toàn bộ album.
- Nếu người dùng chọn “Xuất phần đã biên tập”, bản PDF phải thực sự loại bỏ dữ liệu nhạy cảm khỏi bytes; đặt một ô đen trong lớp hiển thị **chưa chắc** đã xóa text/metadata gốc khỏi tài liệu.
- Nếu ứng dụng mã hóa note at rest, một bản xuất PDF thường là **plaintext đã giải mã**. Đây là quyết định có rủi ro cao hơn: cần xác nhận, thời điểm tạo và chính sách dọn bản xuất.

### 10.4. Khả năng bị suy từ URI và file size

Một URI share có authority và tên file chung vẫn có thể cho thấy ứng dụng nguồn nào đã chia sẻ, và recipient thấy kích thước/loại tệp. Không đưa email, số điện thoại, account ID, note ID gốc hoặc dữ liệu có thể đoán dễ vào tên file/path nếu không cần. Dùng ID ngẫu nhiên khó đoán giúp tránh suy đoán nội dung qua path, nhưng **không thay kiểm tra grant của Android**.

## 11. Vòng đời file xuất và URI grant: thu hồi đúng nghĩa

Tạo xong tệp PDF, mở Sharesheet, rồi người dùng chọn ứng dụng nhận là một chuỗi **bất đồng bộ**. Không có một callback chung đáng tin để ứng dụng gửi biết **“tất cả app nhận đã đọc xong và đã xóa mọi bản copy”**. Vì vậy phải phân biệt:

1. **Bản nguồn nằm trong vùng app gửi:** app kiểm soát lúc tạo và lúc xóa file trong `share_outgoing`.
2. **Quyền truy cập URI do Android cấp:** hệ thống theo dõi grant; app có thể thu hồi phù hợp hoặc grant tự hết hạn theo vòng đời, nhưng có thể ảnh hưởng recipient đang dùng.
3. **Bản sao bên app nhận:** sau khi app nhận đọc và lưu bytes, app gửi **không thể xóa từ xa** chỉ bằng revoke.

### 11.1. Timeline của một lần chia sẻ

| Thời điểm | Sự kiện | Những gì app kiểm soát | Điều chưa thể khẳng định |
| --- | --- | --- | --- |
| T0 | Người dùng chọn “Chia sẻ ghi chú”. | Xác minh account, note và quyền xuất. | Target nào sẽ nhận. |
| T1 | Tạo PDF trong tệp tạm. | Tạo snapshot, kiểm tra kích thước, hoàn tất file. | Recipient đã thấy dữ liệu. |
| T2 | Lấy URI và mở Sharesheet với READ flag. | Chỉ cấp URI cụ thể qua intent. | Người dùng đã chọn target hay đã hủy. |
| T3 | Recipient được mở sau lựa chọn. | Hệ thống kiểm tra quyền đọc URI; provider phục vụ dữ liệu. | Recipient có giữ/copy nội dung hay không. |
| T4 | User quay về ứng dụng gửi. | Có thể cập nhật UI, lập kế hoạch dọn tệp. | Không thể suy recipient “đã đọc xong” chỉ từ `onResume()`. |
| T5 | Tệp bản xuất đã quá thời gian giữ theo chính sách. | Dọn đúng bản xuất do app quản lý nếu không còn consumer hợp lệ. | Dọn file nguồn không xóa bản đã copy sang nơi khác. |

**Thận trọng với dọn sớm:** nếu xóa file ngay khi Activity share quay về foreground, một recipient có thể vẫn mở URI bất đồng bộ và gặp `FileNotFoundException`. Nếu thu hồi URI grant ngay sau `startActivity(chooser)`, recipient có thể không kịp đọc. Cleanup phải căn vào **vòng đời sử dụng hợp lý**, và nếu cần tính năng chia sẻ bền vững phải thiết kế giao thức/vùng lưu phù hợp.

### 11.2. Giữ file bao lâu và dọn thế nào?

Một ứng dụng có thể chọn chính sách **thư mục bản xuất tạm**, ví dụ:

- Tạo một bản PDF mới cho mỗi hành động chia sẻ đã xác nhận; **không tái sử dụng** cùng URI để thay nội dung của một ghi chú khác.
- Lưu một manifest nội bộ (có thể trong Room) gồm `exportId`, accountId, thời điểm tạo, trạng thái đang chia sẻ và thông tin cleanup cần thiết; không để recipient đọc bảng này.
- Cấp URI chỉ khi file đã hoàn chỉnh; các file `.part` hoặc export lỗi không bao giờ được đưa vào intent.
- Dọn các bản đã cũ **sau khoảng thời gian hợp lý theo sản phẩm**, và tránh xóa bản mà một consumer hợp pháp còn cần. Một khoảng như 24 giờ chỉ là **giả định chính sách**, không phải thời hạn Android tự bảo đảm.
- Nếu bị crash trước cleanup, một tác vụ WorkManager hoặc quá trình khởi động sau có thể dọn những bản export đã quá hạn.
- Nếu người dùng đăng xuất, cần xử lý **bản xuất plaintext của account cũ** theo chính sách: dừng các export đang chuẩn bị, không cho phiên mới nhận URI cũ, và dọn khi an toàn. Không gán logout thành quyền thu hồi được bản copy bên recipient.

**Không lấy mỗi `File.lastModified()` làm bằng chứng bảo mật:** đồng hồ có thể thay đổi và một file có thể vẫn đang được recipient mở. Muốn quản lý nghiêm, lưu trạng thái export/đang sử dụng bền, cân nhắc bản đã xác nhận gửi và chính sách sau khi người dùng chia sẻ; vẫn không thể thu hồi bytes mà recipient đã copy.

### 11.3. API revoke và giới hạn của nó

Khi có lý do thu hồi quyền đã cấp, app có thể dùng API tương ứng:

```kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri

fun revokeReadGrantWhenSafe(
    context: Context,
    uri: Uri
) {
    context.revokeUriPermission(
        uri, Intent.FLAG_GRANT_READ_URI_PERMISSION
    )
}
```

**Chỉ gọi khi chính sách biết không còn recipient hợp pháp cần truy cập URI đó.** Thu hồi bằng URI/bit có thể ảnh hưởng mọi recipient còn dựa vào grant tương ứng, đặc biệt nếu nhiều luồng chia sẻ cùng một URI; không gọi từ `onStop()` một cách mù quáng. Một stream đã được mở trước đó hoặc bản sao đã lưu có thể không bị “xóa” chỉ vì revoke. Không diễn giải API này như lệnh remote wipe.

Nếu app có chủ đích dùng `Context.grantUriPermission(packageName, uri, mode)`, nên lưu lại phạm vi grant nào do ứng dụng phát và có kế hoạch thu hồi. Không tự thu hồi **toàn bộ grant của mọi URI** trong app khi chỉ một lần chia sẻ kết thúc.

### 11.4. Người dùng hủy Sharesheet thì sao?

Mở Sharesheet **không tương đương** recipient đã lấy file. Người dùng có thể đóng chooser mà chưa chọn ứng dụng, chọn một ứng dụng nhưng không hoàn tất thao tác gửi, hoặc chọn một target xử lý bất đồng bộ. Không xóa ghi chú nguồn hay đánh dấu “Đã gửi thành công” chỉ vì `startActivity()` trả về hoặc Activity resumed.

Đối với bản xuất vừa tạo mà người dùng hủy, có thể đưa vào danh sách cleanup theo chính sách. Nếu sản phẩm cần xác nhận chuyển giao có kiểm chứng, phải dùng **giao thức/SDK/endpoint của dịch vụ nhận** có ACK rõ, không dựa vào việc Sharesheet đóng.

### 11.5. Quyền cấp tạm không phải cam kết kiểm soát sau chia sẻ

| Mong muốn sản phẩm | Điều thực tế có thể làm |
| --- | --- |
| “Chỉ app được chọn đọc PDF của tôi.” | Cấp READ URI grant thông qua intent cho target do Android lựa chọn; không công khai provider. |
| “Bên nhận không được sửa bản gốc.” | Không cấp WRITE; dùng FileProvider/read-only provider, xuất snapshot riêng. |
| “Sau một phút PDF biến mất khỏi mọi nơi.” | **Không bảo đảm** qua URI revoke; recipient đã copy bytes có thể giữ lại. |
| “Xóa note khỏi Room làm mọi bản PDF bên ngoài biến mất.” | **Không đúng**; export đã được tạo/copy là một đối tượng khác. |
| “Không ai có thể chia sẻ lại.” | Không thể bảo đảm bằng một READ URI grant nếu recipient có thể đọc bytes. |
| “Tài khoản B không được đọc export của A trong app gửi.” | Kiểm tra scope trong repository, route và lifecycle; khóa/dọn bản xuất khi chuyển phiên. |

## 12. Compose, ViewModel và WorkManager: ranh giới trách nhiệm

Khi người dùng bấm nút **Chia sẻ** trong Compose, không nên vừa đọc Room, vừa tạo PDF nặng, vừa gọi `startActivity()` trực tiếp trên main thread. Một thiết kế có thể tách:

```text
Compose button
    │ onClick
    ▼
ViewModel: xác nhận target/session + trạng thái Preparing
    │
    ▼
Export use case (suspend)
    ├── kiểm tra quyền theo account/note
    ├── lấy snapshot Room đã cho phép
    ├── PDF renderer trên dispatcher phù hợp
    └── PdfExportRepository.prepare → content URI hoàn chỉnh
    │
    ▼
ViewModel xác minh account/session/route vẫn hợp lệ
    │
    ▼
One-time UI effect yêu cầu host mở Sharesheet
    │
    ▼
Activity gọi startActivity(Intent.createChooser(...))
```

### 12.1. Một UI state có thể kiểm thử

```kotlin
// com.example.notes.share.ShareUiState.kt
package com.example.notes.share

sealed interface ShareUiState {
    data object Idle : ShareUiState
    data object Preparing : ShareUiState
    data class Failed(val message: String) : ShareUiState
}

sealed interface ShareUiEffect {
    data class OpenSharesheet(
        val export: ReadyPdfExport
    ) : ShareUiEffect
}
```

Không đưa toàn bộ bytes PDF vào `StateFlow` của Compose. Một lần chuẩn bị tệp có thể lâu, và PDF là dữ liệu nhạy cảm: nên đi qua repository và chỉ phát một **one-shot effect** với URI đã kiểm tra.

### 12.2. ViewModel kiểm tra phiên **sau** thao tác bất đồng bộ

Giả sử người dùng tài khoản A bấm Chia sẻ, repository đang tạo PDF, rồi người dùng chuyển sang B. Nếu coroutine hoàn tất và ViewModel vẫn phát effect cũ, Activity của B có thể mở Sharesheet chứa dữ liệu A. Cần ghi lại **identity của phiên tại thời điểm bắt đầu**, rồi so lại ngay trước khi phát effect.

```kotlin
// com.example.notes.share.ShareNoteViewModel.kt
package com.example.notes.share

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.launch

data class SessionSnapshot(
    val accountId: String,
    val generation: Long
)

interface ShareSessionProvider {
    fun current(): SessionSnapshot?
}

class ShareNoteViewModel(
    private val sessions: ShareSessionProvider,
    private val exports: PdfExportRepository
) : ViewModel() {
    private val _state =
        MutableStateFlow<ShareUiState>(ShareUiState.Idle)
    val state: StateFlow<ShareUiState> = _state.asStateFlow()

    private val effectsChannel =
        Channel<ShareUiEffect>(Channel.BUFFERED)
    val effects = effectsChannel.receiveAsFlow()

    fun share(noteId: String) {
        if (_state.value is ShareUiState.Preparing) return
        val startedFrom = sessions.current() ?: run {
            _state.value = ShareUiState.Failed(
                "Hãy đăng nhập để chia sẻ ghi chú"
            )
            return
        }

        // Khóa nút ngay trước khi lên lịch coroutine để tránh hai
        // lần nhấn liên tiếp tạo hai bản xuất cùng lúc.
        _state.value = ShareUiState.Preparing
        viewModelScope.launch {
            try {
                val ready = exports.prepare(
                    startedFrom.accountId, noteId
                )
                // Session generation phân biệt cả logout/login lại
                // cùng account.
                if (sessions.current() != startedFrom) {
                    _state.value = ShareUiState.Failed(
                        "Phiên đã thay đổi; vui lòng chọn chia sẻ lại"
                    )
                    // Export mới tạo phải được dọn theo chính sách.
                    return@launch
                }
                effectsChannel.send(
                    ShareUiEffect.OpenSharesheet(ready)
                )
                _state.value = ShareUiState.Idle
            } catch (cancelled: CancellationException) {
                _state.value = ShareUiState.Idle
                throw cancelled
            } catch (error: Exception) {
                _state.value = ShareUiState.Failed(
                    "Không thể chuẩn bị bản PDF để chia sẻ"
                )
            }
        }
    }
}
```

**Ranh giới cần bổ sung ở sản phẩm:** code kiểm tra session sau `prepare()`, nhưng nếu người dùng **đổi route/note trong cùng phiên** khi export đang chạy, cũng phải có `requestId/route generation` hoặc cancel operation rồi kiểm tra lại trước effect; không chỉ dựa vào account. Một effect có thể còn trong Channel khi Activity tạm dừng: host cần **kiểm tra phiên/route lần cuối trước khi startActivity** hoặc hủy effect khi target đổi, tránh dùng một URL export cũ.

Nếu phiên đổi trước khi share, tệp đã chuẩn bị có thể đang nằm ở `share_outgoing`; repository cần cơ chế **dọn bản xuất bị bỏ dở** đúng phạm vi, nhưng không xóa file mà một target đã nhận/grant vẫn cần. Đây là bài toán cleanup tách khỏi quyền mở ghi chú.

### 12.3. Compose tạo hành động chứ không tự render PDF

```kotlin
// com.example.notes.share.ShareButton.kt
package com.example.notes.share

import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun ShareButton(
    noteId: String,
    viewModel: ShareNoteViewModel
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val preparing = state is ShareUiState.Preparing

    Button(
        enabled = !preparing,
        onClick = { viewModel.share(noteId) }
    ) {
        Text(if (preparing) "Đang chuẩn bị PDF" else "Chia sẻ PDF")
    }
}
```

Host Activity/route collect `viewModel.effects` trong lifecycle phù hợp và gọi `startActivity(Intent.createChooser(pdfShareIntent(export), ...))` **một lần cho một effect**. Không gọi phương thức chia sẻ từ thân Composable hoặc `LaunchedEffect(noteId)` chỉ vì note thay đổi; export phải là hành động có chủ đích của người dùng.

### 12.4. WorkManager có vai trò gì?

WorkManager phù hợp cho **tác vụ nền có thể trì hoãn** như đồng bộ ghi chú/outbox, hoặc cleanup các tệp xuất tạm theo chính sách; nó không phải cách tốt để mở Android Sharesheet khi không có Activity/nguời dùng.

| Công việc | Thành phần phù hợp | Lưu ý an toàn |
| --- | --- | --- |
| Người dùng nhấn “Chia sẻ PDF” và chọn target. | Foreground ViewModel/use case + Activity Sharesheet. | Cần thao tác chủ động; kiểm tra session/route trước effect. |
| Sinh PDF nhỏ từ snapshot đã được phép. | Coroutine IO/default dispatcher tùy renderer, repository. | Không block main; giới hạn thời gian/dung lượng. |
| Đồng bộ ghi chú với backend khi offline. | WorkManager + Room outbox + server idempotency. | Không suy URI share grant thành authorization backend. |
| Dọn các bản xuất quá hạn. | WorkManager hoặc cơ chế cleanup khi app khởi chạy. | Không bảo đảm giờ chạy chính xác; không xóa file còn cần dùng. |
| Xuất PDF cần xác thực sinh trắc học tương tác. | Foreground Activity/Fragment trước export, nếu chính sách bắt buộc. | Worker nền không tự hiện BiometricPrompt hoặc bypass Keystore. |

**Không gửi nguyên PDF qua WorkManager InputData**: dữ liệu WorkManager có giới hạn kích thước và không phải kho lưu tệp lớn. Nếu một tác vụ lâu thật sự cần xử lý export, chỉ truyền ID nhỏ và đọc dữ liệu bền phù hợp từ Room/file; nhưng không tự mở Sharesheet khi worker chạy nền.

## 13. Kiểm thử quyền truy cập thật bằng hai ứng dụng

Kiểm thử bảo mật provider có hai phía: **ứng dụng gửi** cấu hình scope/grant đúng và **ứng dụng nhận** có thực sự bị Android giới hạn như thiết kế. Một unit test chỉ gọi `FileProvider.getUriForFile()` chưa chứng minh hệ thống không cho app khác ghi hoặc đọc tệp khi **không có grant**.

### 13.1. Kịch bản test không tự cho kết quả đúng từ nội bộ app

Chuẩn bị **hai ứng dụng thử độc lập**:

- **Sender:** app ghi chú `com.example.notes`, FileProvider `exported=false`, allowlist chỉ `filesDir/share_outgoing/`, có dữ liệu thử `acct-A/note-42`.
- **Receiver:** app nhận thuộc một package/UID khác, có UI hoặc test instrumentation để nhận `Intent.ACTION_SEND`, mở `ContentResolver` và thử đọc/ghi. Nó **không** được khai báo cùng UID hoặc chạy trong process ứng dụng gửi, vì như vậy không đo đúng ranh giới liên ứng dụng.

Ứng dụng nhận thử các thao tác:

| Thao tác nhận | Khi có READ grant cho URI PDF | Khi không có grant |
| --- | --- | --- |
| `openInputStream(uri)` đối với PDF đã gửi. | **Đọc được** nếu file còn và provider sẵn sàng. | **Bị từ chối** theo cơ chế quyền đối với app ngoài không được cấp. |
| `openFileDescriptor(uri, "r")` cho cùng PDF. | Đọc được theo hợp đồng. | Không có quyền đọc. |
| `openOutputStream(uri)` hoặc `openFileDescriptor(uri,"rw")`. | **Không được phép sửa**, vì chỉ cấp READ; custom provider còn từ chối mode ghi. | Không có quyền tương ứng. |
| Mở URI của một PDF khác trong cùng folder nhưng **chưa cấp grant**. | **Bị từ chối**; READ grant cho file A không ngầm cấp file B. | Bị từ chối. |
| Mở `content://.../databases/notes.db` hoặc path ngoài allowlist. | **Không thể lấy URI hợp lệ qua FileProvider** hoặc provider phải từ chối. | Bị từ chối. |
| Gọi `insert/update/delete` của provider chỉ đọc. | Không được hỗ trợ hoặc bị từ chối. | Không có quyền/bị từ chối. |

**Kiểm thử phải dùng app receiver thực sự không tin cậy**. Nếu test gọi `ContentResolver` từ chính process/UID sender, nó có thể có quyền rộng hơn và không thể dùng để chứng minh người ngoài đã bị hạn chế.

### 13.2. Kiểm tra allowlist FileProvider bằng instrumented test

Một test chạy **trong app gửi** kiểm tra XML paths:

```kotlin
// src/androidTest/.../ShareFileProviderScopeTest.kt
package com.example.notes.share

import android.content.Context
import androidx.core.content.FileProvider
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ShareFileProviderScopeTest {
    private val context =
        ApplicationProvider.getApplicationContext<Context>()
    private val authority =
        context.packageName + ".fileprovider"

    @Test
    fun outgoingPdfGetsContentUri() {
        val directory = File(
            context.filesDir, "share_outgoing"
        ).apply { mkdirs() }
        val file = File(directory, "scope-test.pdf")
        file.writeBytes(byteArrayOf(1, 2, 3))
        try {
            val uri = FileProvider.getUriForFile(
                context, authority, file
            )
            assertEquals("content", uri.scheme)
        } finally {
            file.delete()
        }
    }

    @Test
    fun fileOutsideOutgoingDirectoryIsNotExportable() {
        val file = File(
            context.filesDir, "internal-do-not-share.txt"
        )
        file.writeText("test-only")
        try {
            assertThrows(IllegalArgumentException::class.java) {
                FileProvider.getUriForFile(
                    context, authority, file
                )
            }
        } finally {
            file.delete()
        }
    }
}
```

**Phạm vi của test:** nó chứng minh provider **không ánh xạ được file ngoài XML root** thông qua helper với cấu hình được cài trên thiết bị. Nó **không chứng minh** app receiver không có quyền ghi; điều đó cần kiểm thử cross-app ở mục 13.3. `assertThrows` cần phiên bản JUnit hỗ trợ; nếu công cụ test dự án cũ không có, dùng cơ chế assert exception tương đương. File test chỉ chứa bytes giả, không dùng token hoặc dữ liệu người dùng.

### 13.3. App nhận có READ grant và bị từ chối WRITE

Trong ứng dụng nhận, sau khi người dùng chọn app này từ Sharesheet, Activity nhận intent và lấy URI từ `EXTRA_STREAM` hoặc `ClipData`. Một đoạn test chức năng:

```kotlin
// Pseudocode chạy trong receiver app có grant được truyền bằng intent.
// val uri = intent.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)
//     ?: intent.clipData?.getItemAt(0)?.uri
//     ?: error("Missing shared URI")
//
// // Với READ grant hợp lệ:
// contentResolver.openInputStream(uri)?.use { input ->
//     assert(input.read() >= 0)
// } ?: error("Provider returned no stream")
//
// // Với read-only share: thao tác WRITE phải thất bại
// // bằng SecurityException/FileNotFoundException hoặc lỗi tương ứng.
// val writeSucceeded = runCatching {
//     contentResolver.openFileDescriptor(uri, "rw")?.use { fd ->
//         // Đọc kết quả mở descriptor, KHÔNG ghi bytes thật vào file.
//     } ?: error("No writable descriptor")
// }.isSuccess
// check(!writeSucceeded)
```

**Đây là pseudocode kiểm thử**, không phải đoạn mã production gọi thật các bước assert trên dữ liệu người dùng. Receiver test phải xác minh các exception từ hệ thống/provider theo API level, tránh đòi một chuỗi lỗi cố định. Nếu mode `"rw"` được mở thành công trái dự kiến, đó là một **lỗi phân quyền cần điều tra**, dù test chưa viết bytes.

Để thử **không có grant**, receiver chạy một case riêng cố mở URI được biết của một bản xuất thử mà không được gửi intent cấp quyền. Điều này cần thiết lập riêng vì nếu trước đó receiver đã nhận URI hợp lệ và grant còn sống, kết quả sẽ bị nhiễu. Không dùng `adb shell content query` như bằng chứng duy nhất: shell có thể có identity/quyền khác app nhận.

### 13.4. Ma trận kiểm thử end-to-end

| Ca | Thiết lập | Điều cần chứng minh |
| --- | --- | --- |
| A — Share một PDF | A chọn note-42, chuẩn bị bản xuất. | Chỉ một URI trỏ tới bản hoàn chỉnh, app receiver đọc được. |
| B — Không có grant | App C khác chưa được chọn, biết hoặc đoán URI. | C không đọc được file chỉ vì biết URI. |
| C — Quyền WRITE bị thiếu | Receiver có READ grant. | Receiver không mở được output stream/write descriptor để sửa nguồn. |
| D — File ngoài allowlist | Sender cố `getUriForFile` cho Room database/tệp auth. | Không tạo được URI hợp lệ cho file đó. |
| E — URI tệp khác cùng folder | Receiver có READ grant chỉ cho file A. | Không mở file B chưa grant. |
| F — MIME và bytes | User gửi PDF. | Intent có `application/pdf` và bản thực tế là PDF đã render, không lộ metadata ngoài chủ đích. |
| G — Hủy Sharesheet | User không chọn recipient. | Không báo gửi thành công; bản tạm có cleanup phù hợp. |
| H — Target đọc chậm | Recipient mở file sau khi chooser chuyển giao. | Sender không xóa/revoke quá sớm khiến đọc hợp lệ thất bại. |
| I — Recipient đã copy | Sau khi recipient lưu copy, sender revoke/delete bản export. | Bản copy không tự biến mất; UI/chính sách không hứa remote wipe. |
| J — Đổi account | A chuẩn bị PDF, session chuyển sang B trước khi mở Sharesheet. | Không phát effect chứa dữ liệu A vào màn B. |
| K — Deep link sai note/account | B cố yêu cầu xuất note-42 của A. | Repository từ chối; không tạo file xuất. |
| L — Offline note mới sửa | Note trong Room pending chưa lên server. | User hiểu bản xuất là snapshot local, không được gắn nhãn server-confirmed sai. |
| M — Tệp nhiều/đính kèm | User chọn hai PDF. | Chỉ hai URI được grant, không nguyên thư mục chứa các tệp khác. |
| N — File PDF vượt giới hạn | Renderer trả output quá mức hoặc lỗi. | Không gọi share intent; cleanup file tạm và báo lỗi. |
| O — SAF CreateDocument | User chọn URI đích và app ghi bản mới. | Ghi qua ContentResolver, không lẫn với READ-only grant của FileProvider. |
| P — SAF hủy | Picker trả null. | Không ghi vào URI nào; không đánh dấu “Đã xuất”. |
| Q — Provider tùy biến | Receiver thử query/openFile/insert/update/delete. | Chỉ metadata an toàn + đọc được URI grant; mọi hành vi ghi bị từ chối. |
| R — URI path giả mạo | Truy cập `../` hoặc ID không đúng định dạng. | Provider từ chối, không ánh xạ ra ngoài folder. |
| S — File cleanup | Export quá hạn, không còn consumer hợp pháp theo chính sách. | Xóa đúng bản thuộc app; không xóa tệp nguồn hoặc bản SAF đã lưu. |
| T — Backups/logging | App tạo export rồi crash. | Không lộ body/token qua tên file, log; có quy trình dọn file bỏ dở. |

### 13.5. Quy tắc PASS/FAIL

**PASS** khi app nhận chỉ đọc được **đúng tài liệu đã grant**, thao tác ghi và truy cập tài liệu khác bị từ chối, file xuất chứa **đúng phạm vi dữ liệu đã duyệt**, và đóng Sharesheet không làm ứng dụng khẳng định gửi thành công sai. Nếu chỉ thấy chooser mở được, chưa đủ PASS về quyền, vì target có thể không mở được stream hoặc provider đang vô tình cho WRITE.

**FAIL** nếu một app nhận không có grant vẫn đọc được file, READ grant cho tệp A cho phép mở tệp B, URI từ note A xuất hiện trong màn tài khoản B hoặc recipient sửa được file nguồn trong luồng chỉ đọc.

**INCONCLUSIVE** nếu chưa thử với app receiver UID khác, chưa kiểm tra đường dẫn ngoài allowlist, hoặc chỉ có ảnh chụp chooser mà không có bằng chứng thao tác ContentResolver thật.

## 14. Các sai lầm thường gặp khi giới hạn quyền provider

| Sai lầm | Nguy cơ | Hướng khắc phục |
| --- | --- | --- |
| Đặt `android:exported="true"` cho FileProvider chỉ để recipient mở được. | Mở rộng phạm vi truy cập provider hoặc cấu hình FileProvider không hợp lệ. | `exported=false` + `grantUriPermissions=true` + READ flag trong share intent. |
| Dùng `root-path path="."` hoặc `files-path path="."`. | Một bug cấp grant có thể làm lộ file ngoài phạm vi bản xuất. | Allowlist đúng `share_outgoing/`, tách thư mục chứa secret/Room. |
| Lưu PDF bản xuất chung với database/token rồi cấp URI tùy ý. | Recipient có thể được grant file sai. | Đặt bản xuất trong folder riêng, chỉ chứa artifact đã duyệt. |
| Dùng `Uri.fromFile()` và `file://` để gửi app ngoài. | Lộ path thật, không dùng đúng cơ chế URI permission; Android có thể từ chối. | Dùng `FileProvider.getUriForFile()` và `content://`. |
| Đặt READ và WRITE flags dù chỉ gửi PDF đọc. | Bên nhận có thể sửa bản nguồn nếu provider hỗ trợ ghi. | Chỉ `FLAG_GRANT_READ_URI_PERMISSION`. |
| Gửi URI qua extra string, quên `EXTRA_STREAM`/`ClipData`/flag. | Bên nhận không có grant phù hợp hoặc không tìm được tài liệu. | Dùng ACTION_SEND contract và READ grant có URI phù hợp. |
| Cấp `grantUriPermission` thủ công cho mọi package tìm thấy. | Nhiều app không được người dùng chọn có thể nhận quyền. | Để Sharesheet cấp grant cho target, hoặc grant explicit đúng package được phép. |
| Cấp grant cho cả thư mục hoặc dùng prefix grant tùy tiện. | Recipient có thể đọc thêm URI con không được chọn. | Cấp từng URI file riêng, không mở rộng prefix khi không có nhu cầu rõ. |
| Coi tên URI ngẫu nhiên là lớp bảo mật duy nhất. | App đoán được URI nếu thiếu kiểm tra quyền hoặc có lộ qua log. | Bảo vệ bằng exported=false, URI grant và kiểm soát provider. |
| Tạo URI cho đường dẫn do deep link cung cấp. | Path traversal hoặc xuất nhầm file nội bộ. | Validate ID và ánh xạ qua repository/allowlist, không nhận file path tùy ý. |
| Custom provider mở cả `"rw"` khi sản phẩm chỉ cho đọc. | Recipient có thể thay bản đã chia sẻ. | Chỉ cho `mode="r"`, từ chối insert/update/delete. |
| Custom provider trả toàn bộ cursor/schema metadata. | Lộ tên gốc, account, path hoặc thông tin không cần thiết. | Chỉ trả MIME và metadata tối thiểu cần cho client. |
| Dùng `File(uri.path)` ở app nhận. | URI không phải filesystem path, lỗi hoặc truy cập sai chỗ. | `ContentResolver.openInputStream/openFileDescriptor`. |
| Render tệp từ dữ liệu sai account vì DAO chỉ lọc noteId. | Có thể xuất ghi chú của người khác. | Kiểm tra session account + note ownership + export policy. |
| Gửi nguyên đối tượng Room thành JSON/PDF. | Có thể kèm token, metadata nội bộ, phiên bản chưa được phép. | Tạo `ExportableNote`/DTO chỉ chứa trường được xuất. |
| Metadata/tên tệp chứa title riêng hoặc email. | Rò nội dung qua Sharesheet/file name trước khi recipient mở PDF. | Tên trung tính, ID ngẫu nhiên, metadata được kiểm soát. |
| Tạo PDF bất đồng bộ rồi không kiểm tra lại phiên. | Khi A logout và B login, hiệu ứng share của A có thể đến muộn. | Gắn generation/account/route với yêu cầu, kiểm tra trước phát effect và startActivity. |
| Gọi startActivity trong thân Composable. | Recomposition có thể kích hoạt share nhiều lần. | Chỉ gọi ở handler effect/sự kiện user một lần. |
| Ghi PDF trực tiếp vào tên file cuối khi còn đang render. | Receiver có thể đọc tệp thiếu dữ liệu. | Ghi tạm, hoàn tất rồi mới công khai URI. |
| Xóa tệp ngay khi người dùng rời Sharesheet. | Receiver đọc bất đồng bộ có thể nhận FileNotFound. | Cleanup theo trạng thái/thời hạn hợp lý, không thu hồi sớm. |
| Nghĩ revoke grant sẽ xóa bản copy bên recipient. | Người dùng hiểu sai quyền riêng tư của share. | Giải thích bản đã copy không bị thu hồi; không hứa remote wipe. |
| Dùng `ACTION_SEND` để thay cho “Lưu vào thư mục” khi user muốn chọn đích. | UX không đúng và không rõ ai sở hữu file. | SAF `CreateDocument` + `ContentResolver.openOutputStream`. |
| Dùng `MANAGE_EXTERNAL_STORAGE` hoặc broad storage permission cho share file riêng. | Quyền rộng không cần thiết, tăng rủi ro riêng tư. | FileProvider cho app-private export; SAF cho vị trí do user chọn. |
| Đưa PDF vào WorkManager `InputData` hoặc gọi Sharesheet từ Worker nền. | Vượt giới hạn dữ liệu, vi phạm tương tác foreground. | WorkManager chỉ chạy tác vụ nền phù hợp; UI share ở Activity. |
| Xem `WorkInfo.SUCCEEDED` là bằng chứng recipient đã lưu PDF. | WorkManager không quan sát kết quả của bên nhận. | Chỉ xác nhận thao tác mà app/backend có ACK thực, không suy từ chooser. |
| Unit test trong UID sender rồi kết luận app ngoài không được ghi. | Quyền của chính app có thể khác app nhận. | Test cross-app từ package/UID riêng thật. |

## 15. Bài thực hành: chia sẻ PDF chỉ đọc, không mở phạm vi provider

**Đề bài và bối cảnh.** Ứng dụng Android Kotlin/Compose quản lý ghi chú với Room. Người dùng đang đăng nhập `acct-A`, chọn ghi chú `note-42` để chia sẻ PDF. Một bản PDF giả định đã được renderer tạo thành công. FileProvider có cấu hình:

```xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="com.example.notes.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/share_file_paths" />
</provider>
```

```xml
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path name="exports" path="share_outgoing/" />
</paths>
```

Hai tệp thử đã có **đường dẫn hợp lệ** trong app:

| ID | Vị trí | Mục đích |
| --- | --- | --- |
| A | `filesDir/share_outgoing/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.pdf` | Bản PDF được người dùng chọn để chia sẻ. |
| B | `filesDir/share_outgoing/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb.pdf` | Một bản PDF khác, người dùng **không chọn**. |

Ngoài ra còn có `filesDir/internal_state/auth.json`, là **tệp nhạy cảm không được xuất**. App recipient `com.example.receiver` là một package/UID khác, chưa được cấp bất kỳ grant nào trước khi bài bắt đầu.

**Các ca dưới đây độc lập**. Mỗi ca cần reset trạng thái grant/phiên của receiver khi cần; không cộng dồn một grant của ca trước vào ca sau rồi kết luận app không có grant vẫn đọc được.

### 15.1. Ca A — Chỉ chia sẻ PDF A cho recipient

User nhấn **Chia sẻ** cho tệp A. Ứng dụng gọi `FileProvider.getUriForFile()` để lấy URI A, rồi mở Sharesheet.

1. Trong manifest, vì sao `exported=false` vẫn hợp lý khi cần gửi URI tới app khác?
2. Nêu tối thiểu ba dữ kiện cần đưa vào `ACTION_SEND`: MIME, URI đính kèm và loại grant.
3. Có nên thêm `FLAG_GRANT_WRITE_URI_PERMISSION` khi sản phẩm chỉ cho recipient đọc PDF?
4. Receiver được grant READ cho URI A. Nó có được mặc nhiên mở URI B không? Vì sao?
5. Receiver cố `openFileDescriptor(uriA,"rw")`. Kết quả kỳ vọng là gì?
6. Nếu recipient copy toàn bộ PDF A vào bộ nhớ của họ, app gửi có thể thu hồi bản copy đó bằng `revokeUriPermission()` không?

### 15.2. Ca B — Một deep link cố yêu cầu tệp ngoài phạm vi

Trong ca riêng, app nhận deep link có tham số `path="../../internal_state/auth.json"` hoặc một URI tự dựng trỏ tới dữ liệu nội bộ.

1. Có được truyền thẳng giá trị `path` vào `FileProvider.getUriForFile()` sau khi ghép vào `filesDir` không?
2. Tại sao XML `files-path path="share_outgoing/"` giúp hạn chế tác động của lỗi?
3. Nếu lập trình viên “chữa” lỗi bằng `root-path path="."`, rủi ro gì tăng lên?
4. Đề xuất một API repository chỉ nhận `(accountId,noteId)` và trả bản xuất đã được cho phép, thay vì nhận tùy ý `File`.
5. Trong custom provider, `openFile(uri,"w")`, `insert()` và `delete()` nên làm gì nếu thiết kế chỉ đọc?

### 15.3. Ca C — Người dùng muốn lưu một bản mới ra Documents

Đây là trường hợp độc lập với ACTION_SEND. Người dùng chọn **“Lưu bản PDF...”** và muốn tự chọn vị trí trên thiết bị/cloud.

1. Nên dùng `ACTION_SEND` hay `ACTION_CREATE_DOCUMENT`?
2. Với Compose, contract `ActivityResultContracts.CreateDocument("application/pdf")` trả về giá trị gì nếu user hủy?
3. Khi có URI đích, ghi bằng API nào và nên chạy trên dispatcher nào?
4. Quyền WRITE vào URI đích được lấy bằng cách nào? Có liên quan tới việc cấp `WRITE` cho receiver của FileProvider không?
5. Sau khi ghi bản SAF thành công, xóa file trong `share_outgoing` có làm mất bản ở vị trí người dùng chọn không?

### 15.4. Ca D — Đổi tài khoản khi PDF đang tạo

Ứng dụng `acct-A` bấm chia sẻ `note-42`. Renderer đang tạo PDF; trước khi hoàn tất, người dùng logout A và login `acct-B`. Sau đó coroutine trả về `ReadyPdfExport` của A.

1. Có được tự phát effect mở Sharesheet trên màn B không?
2. Nêu ít nhất ba dữ kiện cần gắn với yêu cầu export ban đầu để chống kết quả đến muộn.
3. Nếu người dùng đã đổi sang ghi chú khác **trong cùng tài khoản A**, chỉ kiểm tra `accountId` có đủ không?
4. PDF của A đã tạo nhưng chưa được chia sẻ phải được xử lý thế nào?
5. Nếu ghi chú riêng yêu cầu xác thực lại trước khi xuất, có được để WorkManager tự hiện BiometricPrompt khi chạy nền không?

### 15.5. Ca E — Quyền tạm, cleanup và nhận định sai về bảo mật

Độc lập với các ca trên, user đã gửi PDF A cho app nhận; recipient có READ grant. Receiver đọc và **lưu một bản copy**. Sau đó sender gọi `revokeUriPermission(uriA, READ)` và xóa file A trong vùng `share_outgoing`.

1. Có thể khẳng định bản copy trong app receiver biến mất không?
2. Nếu sender xóa file ngay sau `startActivity(chooser)`, recipient đọc chậm có thể gặp vấn đề gì?
3. “Recipient không còn grant” khác “recipient chưa từng nhận bytes” như thế nào?
4. Vì sao cần lưu/export log và cleanup có phạm vi, không xóa bừa mọi file xuất cùng account?
5. Nên kiểm thử điều gì bằng **app receiver thật**, thay vì chỉ bằng unit test trong sender?

### 15.6. Gợi ý tự đối chiếu

| Ca/câu hỏi | Kết quả mong đợi |
| --- | --- |
| A — Manifest | `exported=false` ngăn mở rộng provider; `grantUriPermissions=true` cho phép cấp URI tạm đúng target. |
| A — Share intent | `ACTION_SEND`, MIME `application/pdf`, `EXTRA_STREAM`/`ClipData` URI A, chỉ `FLAG_GRANT_READ_URI_PERMISSION`. |
| A — URI B | Không có READ grant cho B, recipient **không được đọc B** chỉ vì đọc được A. |
| A — WRITE | Không cấp WRITE, thao tác mở descriptor ghi của receiver phải thất bại. |
| A — Revoke | Không xóa bản copy recipient đã lưu. |
| B — Deep link/path | Không tin path, không chia sẻ file ngoài allowlist; repository dùng account/note và authorization. |
| B — Cấu hình quá rộng | `root-path`/`files-path path="."` làm tăng nguy cơ lộ dữ liệu khi grant nhầm. |
| B — Provider chỉ đọc | `openFile(...,"r")`, `insert/update/delete` từ chối; validate ID, không dùng uri.path như file path. |
| C — Lưu PDF | `CreateDocument`, null là hủy; dùng `ContentResolver.openOutputStream` ở IO dispatcher. |
| C — Quyền ghi | Quyền trên URI đích SAF **khác** READ-only FileProvider share; file đích là bản sao khác. |
| D — Đổi account | Không phát effect cũ; so phiên/generation/account/route/request ID trước và sau chuẩn bị. |
| D — File chưa gửi | Đánh dấu/dọn theo chính sách bảo mật, không tự mở khi session đổi. |
| D — WorkManager | Không hiện prompt nền hoặc bypass khóa giải mã; chỉ xử lý dữ liệu được phép. |
| E — Cleanup | Không khẳng định remote wipe; dọn không quá sớm, không xóa tệp gốc. |
| E — Cross-app test | Receiver có READ chỉ đọc A, WRITE thất bại, URI B/không grant bị từ chối. |

### 15.7. Checklist trước khi phát hành

1. **Phạm vi nghiệp vụ:** chỉ export note/attachment đã được chọn và được phép trong đúng session/account.
2. **Dữ liệu trước share:** loại bỏ trường không cần, metadata nhạy cảm, secrets và bản nháp ngoài phạm vi.
3. **Provider manifest:** `exported=false`, `grantUriPermissions=true` và authority duy nhất, khớp code.
4. **Paths XML:** chỉ một thư mục bản xuất riêng; không dùng root-path hoặc mở toàn bộ filesDir/cache.
5. **File export:** tên ngẫu nhiên, ghi hoàn tất trước getUriForFile, giới hạn size và cleanup lỗi.
6. **Read-only grant:** `ACTION_SEND` với URI, MIME, `ClipData` và READ flag; không kèm WRITE.
7. **Custom provider nếu cần:** validate URI, mở `"r"`, từ chối insert/update/delete và query metadata tối thiểu.
8. **SAF đúng mục đích:** CreateDocument cho xuất tới nơi user chọn; không nhầm với share READ-only.
9. **Phiên bất đồng bộ:** kiểm tra session generation, account, route, requestId ở thời điểm phát effect.
10. **Dọn và revoke:** không quá sớm, hiểu grant chỉ quản lý quyền truy cập nguồn và không remote wipe bản copy.
11. **Nền và sync:** WorkManager không tự bật Sharesheet/BiometricPrompt trong nền, không cần broad storage permission cho app-private export.
12. **Kiểm thử đối kháng:** ứng dụng nhận khác UID, đọc có grant/không grant, WRITE bị từ chối, traversal và metadata.
13. **Kiểm thử vòng đời:** người dùng hủy chooser, đổi tài khoản, process death giữa export, cleanup sau khởi động.
14. **Thông điệp trung thực:** mở Sharesheet chưa chứng minh recipient đã nhận; không gắn nhãn “đã gửi thành công” quá sớm.

**Kết luận:** chia sẻ an toàn không chỉ là tạo một URI. Ứng dụng Android phải giới hạn **nội dung được phép xuất**, **thư mục FileProvider có thể phục vụ**, **URI cụ thể cấp cho bên nhận**, **bit quyền READ/WRITE**, và **vòng đời của bản xuất**. Cấu hình `FileProvider` không exported cùng grant đọc tạm thường đủ cho việc gửi một bản PDF qua Sharesheet; khi người dùng muốn lưu vào Documents thì dùng SAF CreateDocument. Custom provider chỉ đọc cần từ chối ghi ở tầng API và xác minh mọi URI. Phối hợp những lớp này với session/account, Room, Compose và kiểm thử cross-app giúp người dùng chia sẻ đúng tài liệu đã chọn mà không vô tình mở quyền truy cập vào phần còn lại của ứng dụng.
