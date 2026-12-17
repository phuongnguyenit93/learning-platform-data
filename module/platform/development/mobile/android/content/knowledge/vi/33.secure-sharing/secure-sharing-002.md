# Nhận nội dung từ Sharesheet và kiểm tra kiểu cùng kích thước

## Mục tiêu học tập

Trong chương **Chia sẻ an toàn** của chương trình **Phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**, bài này hướng dẫn cách để một ứng dụng **Sổ tay học tập** nhận văn bản, ảnh hoặc PDF khi người dùng chọn **Chia sẻ** từ ứng dụng khác qua Android Sharesheet; kiểm tra định dạng và kích thước **trước khi** nhập dữ liệu vào Room hoặc đồng bộ lên server.

Sau bài này, bạn có thể:

1. Phân biệt ứng dụng **gửi** (sender), **Sharesheet** và ứng dụng **nhận** (share target).
2. Khai báo Activity nhận `Intent.ACTION_SEND` và `ACTION_SEND_MULTIPLE` bằng intent filter và `android:exported` phù hợp.
3. Lấy text từ `Intent.EXTRA_TEXT`, URI từ `Intent.EXTRA_STREAM` và `ClipData`; xử lý trùng lặp và số lượng tệp tối đa.
4. Hiểu `content://`, `ContentResolver`, URI grant tạm thời và vì sao **không** tin đường dẫn, tên file hay cờ permission như sự xác nhận nội dung hợp lệ.
5. Phân biệt MIME do intent/provider khai báo với **kiểu dữ liệu nhận diện từ byte thực**, áp dụng **allowlist**.
6. Kiểm tra metadata `OpenableColumns.SIZE` như một **gợi ý**, rồi giới hạn kích thước thật bằng cách **đếm byte trong lúc đọc stream**.
7. Lưu file tạm vào thư mục riêng của ứng dụng, xóa file dở dang khi lỗi, giới hạn **từng tệp lẫn tổng dung lượng**.
8. Phòng chống giả MIME, file giả đuôi mở rộng, ảnh có kích thước pixel quá lớn, text không hợp lệ và PDF chưa được kiểm tra cấu trúc.
9. Hiển thị màn hình preview/xác nhận trong Compose; không tự động upload hoặc làm thay đổi ghi chú của tài khoản chỉ vì có Intent từ ứng dụng khác.
10. Kết nối với ViewModel, Room và WorkManager mà không dựa vào URI grant có thể hết hiệu lực khi tiến trình bị hủy.
11. Kiểm thử bằng fake `ContentProvider`, Activity intent tests và trường hợp provider khai sai kích thước.
12. Giải bài tập tính số byte được phép nhập và xác định từng loại dữ liệu phải từ chối.

**Tình huống:** người học đang đọc tài liệu trong trình duyệt hoặc đang xem ảnh. Họ nhấn **Chia sẻ → Sổ tay học tập** để đưa đoạn ghi chú, một ảnh JPEG/PNG hoặc một tệp PDF vào sổ tay đang mở. Những ứng dụng khác có thể gửi dữ liệu rất lớn, định dạng sai, URI không đọc được hoặc thông tin MIME không đúng. Ứng dụng của chúng ta phải xử lý chúng như **đầu vào không đáng tin**.

> **Giới hạn minh họa của bài:**
> - Tối đa **5 tệp** trong một lượt chia sẻ.
> - Tối đa **10 MiB/tệp** trong giai đoạn sao chép stream.
> - Tối đa **20 MiB tổng** cho tất cả tệp của một lượt.
> - Sau khi nhận diện loại: **text/plain ≤ 256 KiB**, **PDF ≤ 8 MiB**, **PNG/JPEG ≤ 10 MiB**.
> - Với ảnh: chiều rộng/cao tối đa **8.000 px**, tổng pixel tối đa **25 triệu**.
> - `1 KiB = 1.024 byte`; `1 MiB = 1.048.576 byte`.
>
> Đây là **chính sách ví dụ để học bảo mật và xử lý tài nguyên**, không phải giới hạn mặc định của Android. Ứng dụng thật cần chọn giới hạn dựa trên sản phẩm, bộ nhớ thiết bị, backend và loại dữ liệu được hỗ trợ.

---

## 1. Sharesheet hoạt động như thế nào?

### 1.1. Ba vai trò

~~~mermaid
sequenceDiagram
    participant Sender as App gửi
    participant System as Android Sharesheet
    participant Notebook as App Sổ tay
    participant Provider as ContentProvider
    Sender->>System: ACTION_SEND / SEND_MULTIPLE + MIME
    System->>Notebook: Launch exported share target
    Notebook->>Notebook: Đọc Intent, lấy Uri và text
    Notebook->>Provider: ContentResolver.openInputStream(content://...)
    Provider-->>Notebook: Byte stream (grant tạm thời)
    Notebook->>Notebook: Đếm byte, xác minh loại, lưu private
    Notebook-->>Notebook: Preview / người dùng xác nhận
~~~

- **Sender** tạo Intent chia sẻ: hành động, loại MIME, nội dung text hoặc URI.
- **Android Sharesheet** giúp người dùng chọn đích nhận. Đây **không phải bộ kiểm duyệt byte** của tệp.
- **Share target** nhận Intent trong một Activity được Android khởi chạy.
- **ContentProvider** của sender hoặc bên khác cung cấp byte từ `content://...` khi người nhận mở stream.
- **Người dùng** vẫn cần xem và xác nhận **đưa nội dung vào ghi chú nào**, nhất là khi ứng dụng có nhiều tài khoản.

### 1.2. ACTION_SEND và ACTION_SEND_MULTIPLE

| Thành phần | Đầu vào thường gặp | Ví dụ |
|---|---|---|
| `Intent.ACTION_SEND` | Một text hoặc URI | Người dùng chia sẻ một đoạn giải thích Kotlin |
| `Intent.EXTRA_TEXT` | `CharSequence` | “Khái niệm ViewModel…” |
| `Intent.EXTRA_STREAM` | `Uri` | `content://provider/item/42` |
| `Intent.ACTION_SEND_MULTIPLE` | Nhiều URI | Chia sẻ ba ảnh từ thư viện |
| `Intent.EXTRA_STREAM` trong MULTIPLE | `ArrayList<Uri>` | Ba URI tương ứng |
| `Intent.clipData` | Danh sách `ClipData.Item` | URI kèm grant |
| `Intent.type` | MIME do sender khai báo | `image/jpeg`, `application/pdf`, `text/plain` |
| `FLAG_GRANT_READ_URI_PERMISSION` | Dấu hiệu grant đọc URI | Không bảo đảm provider sẽ cấp byte thành công |

Lưu ý: có sender gán **cả** `ClipData` và `EXTRA_STREAM` cho **cùng một URI**. Nếu nối hai danh sách mà không loại trùng, ứng dụng có thể nhập một file hai lần và tính sai quota.

### 1.3. Dữ liệu đầu vào không đáng tin

Tất cả những thứ sau đều có thể sai hoặc bị thao túng:

- `Intent.type = "image/png"` nhưng stream bắt đầu bằng byte của PDF.
- `OpenableColumns.SIZE = 1024` nhưng stream thực dài 14 MiB.
- `OpenableColumns.DISPLAY_NAME = "../../notes.db"`.
- URI có scheme `file://`, `http://` hoặc `content://` nhưng không có quyền đọc.
- Tệp tên `photo.jpg` thực sự chứa nội dung khác hoặc file ảnh có kích thước giải nén khổng lồ.
- `EXTRA_TEXT` chứa HTML/Unicode control characters, URL độc hại hoặc nội dung rất dài.
- `ACTION_SEND_MULTIPLE` có vài chục URI hoặc các URI trùng nhau.
- Provider trả dữ liệu chậm, lỗi giữa stream hoặc trả khác metadata.

**Đừng xác thực bằng đuôi tệp**. Tên tệp và MIME là **gợi ý**; byte thực mới cung cấp bằng chứng về định dạng, và ngay cả nhận diện magic bytes **không đồng nghĩa tệp hoàn toàn an toàn**.

---

## 2. Khai báo Activity nhận Sharesheet trong AndroidManifest

### 2.1. Activity phải exported để ứng dụng khác chọn

~~~xml
<application
    ...>

    <activity
        android:name=".sharing.ShareImportActivity"
        android:exported="true">

        <intent-filter>
            <action android:name="android.intent.action.SEND" />
            <category android:name="android.intent.category.DEFAULT" />
            <data android:mimeType="text/plain" />
            <data android:mimeType="image/*" />
            <data android:mimeType="application/pdf" />
        </intent-filter>

        <intent-filter>
            <action android:name="android.intent.action.SEND_MULTIPLE" />
            <category android:name="android.intent.category.DEFAULT" />
            <data android:mimeType="text/plain" />
            <data android:mimeType="image/*" />
            <data android:mimeType="application/pdf" />
        </intent-filter>
    </activity>

</application>
~~~

**Giải thích:**

- `android:exported="true"` cho phép Android/ứng dụng khác khởi chạy Activity theo Intent filter. Android 12+ yêu cầu explicit `android:exported` cho component có intent filter.
- `CATEGORY_DEFAULT` cần cho implicit intents phù hợp.
- MIME trong manifest giúp Android **tìm target**, không phải validator.
- Ví dụ chấp nhận `image/*` ở tầng routing nhưng importer chỉ hỗ trợ **PNG và JPEG**. Nếu sender gửi WebP/GIF, màn hình nhận phải **từ chối an toàn** hoặc có luồng hỗ trợ riêng.
- `ACTION_SEND_MULTIPLE` không có nghĩa phải cho phép số lượng vô hạn. App tự áp giới hạn 5 file.

### 2.2. Vì sao phải đặc biệt cẩn thận với exported Activity?

Activity nhận chia sẻ là **entry point đến từ bên ngoài ứng dụng**. Một app khác có thể chủ động gửi explicit Intent vào Activity, không cần người dùng thực sự nhấn Sharesheet. Vì vậy:

1. Validate `intent.action`, `intent.type` và mọi extras.
2. Không tin đây là yêu cầu đã được người dùng xác nhận nhập dữ liệu.
3. Không chạy tác vụ nhạy cảm chỉ vì Activity nhận Intent.
4. Không tự thay đổi account, đồng bộ server hoặc xóa note.
5. Hiển thị preview và yêu cầu người dùng chọn vị trí nhập.
6. Không dùng Uri/file name làm path trong `filesDir`.

**Intent filter không tạo lớp bảo mật cho dữ liệu được chia sẻ.** Validation nằm trong code nhận.

### 2.3. Có cần quyền READ_MEDIA_IMAGES hay READ_EXTERNAL_STORAGE không?

Thông thường, **không** cần xin quyền đọc toàn bộ thư viện chỉ để đọc một `content://` URI được sender **cấp quyền đọc tạm thời** qua Sharesheet. Bạn gọi `ContentResolver.openInputStream(uri)` và hệ thống kiểm tra quyền URI đó.

- `READ_MEDIA_IMAGES` là quyền đọc thư viện ảnh theo trường hợp khác, không phải yêu cầu mặc định của Share target.
- `READ_EXTERNAL_STORAGE` có quy tắc tùy Android version và không nên được dùng như giải pháp “sửa” mọi lỗi URI.
- Không gọi API lấy đường dẫn filesystem gốc từ `_data` hay tự chuyển `content://` thành đường dẫn tuyệt đối.
- Khi không có grant hoặc provider từ chối, bắt `SecurityException`/`FileNotFoundException`, hiển thị lỗi phù hợp.

### 2.4. Quyền URI tạm thời không phải lưu vĩnh viễn

Sharesheet thường cấp **temporary read grant** trong vòng đời phù hợp của Activity/task nhận. **Không giả định** có thể dùng URI đó trong Worker sau vài giờ.

`takePersistableUriPermission()` thường áp dụng với URI từ **Storage Access Framework**, ví dụ `ACTION_OPEN_DOCUMENT` khi Intent có cờ persistable phù hợp. **Không tự gọi** phương thức này cho mọi URI Sharesheet: nó có thể ném `SecurityException` và grant chia sẻ thông thường không được bảo đảm persistable.

**Chiến lược bài học:** đọc/copy stream đã được cấp quyền **sớm** trong lúc nhận, giới hạn dung lượng, xác minh, lưu private và đưa **file private đã copy** vào bước nhập tiếp theo. Nếu process chết trước khi copy hoàn tất, không tự giả định URI grant vẫn còn: yêu cầu người dùng chia sẻ lại.

---

## 3. Thiết kế pipeline nhận dữ liệu

### 3.1. Không đưa input thẳng vào Room hay server

~~~mermaid
flowchart TD
    Intent[Intent từ app khác] --> Parse[Parse action, text, Uri list]
    Parse --> Count{<=5 URI?}
    Count -->|Không| Reject[Từ chối và giải thích]
    Count -->|Có| Grant{content URI đọc được?}
    Grant -->|Không| Reject
    Grant -->|Có| Hint[Size/MIME hints, không hoàn toàn tin]
    Hint --> Copy[Stream copy có hard byte limit]
    Copy -->|Quá quota hoặc IO lỗi| Cleanup[Xóa file tạm]
    Copy -->|Đủ| Magic[Kiểm tra magic bytes/UTF-8]
    Magic -->|Không hợp lệ| Cleanup
    Magic -->|Đủ| Safety[Pixel bounds, PDF policy, text controls]
    Safety -->|Không đạt| Cleanup
    Safety -->|Đạt| Stage[Private staged files]
    Stage --> Preview[Compose preview + account confirmation]
    Preview -->|Cancel| Cleanup
    Preview -->|Confirm| Import[Room transaction, note metadata]
    Import --> Worker[WorkManager sync bản đã nhập]
~~~

### 3.2. Danh mục được hỗ trợ

| Kiểu nhập | MIME cho phép | Byte xác minh | Giới hạn |
|---|---|---|---|
| Text thuần | `text/plain` | UTF-8 strict, không byte NUL | 256 KiB |
| Ảnh PNG | `image/png` | Chữ ký 8 byte + metadata decoder | 10 MiB, ≤25 triệu pixel |
| Ảnh JPEG | `image/jpeg` | Header JPEG + metadata decoder | 10 MiB, ≤25 triệu pixel |
| PDF | `application/pdf` | `%PDF-` ở đầu file, sau đó cần parser/scan trước khi tin | 8 MiB |
| HTML/SVG | Không trong ví dụ | Có thể mang script/active content | Từ chối |
| ZIP/APK/EXE | Không trong ví dụ | Có thể chứa payload nguy hiểm/zip bomb | Từ chối |
| GIF/WebP/HEIC | Không trong ví dụ | Cần policy và validator riêng | Từ chối |
| HTTP URL | Không tự tải từ `EXTRA_TEXT` | URL có thể độc hại | Chỉ hiện text, không fetch |

Mã minh họa chỉ đánh giá **định dạng ban đầu** và giới hạn tài nguyên. PDF hợp lệ thật sự cần parser/renderer an toàn, kiểm tra cấu trúc, hạn mức khi render và quét nội dung theo mức rủi ro. **Magic bytes không phải antivirus**.

### 3.3. Chính sách kích thước trước/sau

Giả sử hệ thống báo `SIZE = 3 MiB` cho một PNG. Ta có thể dùng dữ liệu đó để **từ chối nhanh** nếu lớn hơn giới hạn. Nhưng một provider khác có thể nói 3 MiB mà stream ra 14 MiB: quota **phải áp khi copy**.

~~~text
declaredSize == null hoặc -1
    → KHÔNG tự cho qua vô hạn; stream có hard limit.

declaredSize > MAX
    → Reject sớm (metadata gợi ý quá lớn).

declaredSize <= MAX
    → Vẫn đếm từng byte; reject nếu vượt hard limit.

actualSize > perTypeLimit
    → Reject dù declaredSize/extension nói hợp lệ.

sum(actualSize) > totalLimit
    → Reject toàn bộ lượt nhập theo policy.
~~~

Các giới hạn là byte nhị phân (MiB), không dùng “MB” mơ hồ theo số thập phân.

---

## 4. Đọc EXTRA_TEXT và URI từ Intent đúng API level

### 4.1. Model dữ liệu đầu vào

~~~kotlin
import android.net.Uri

data class ShareCandidates(
    val uris: List<Uri>,
    val plainText: String?
)

class InvalidSharedInput(
    message: String
) : IllegalArgumentException(message)

private const val MAX_SHARED_ITEMS = 5
private const val KIB = 1024L
private const val MIB = 1024L * KIB
private const val MAX_TEXT_BYTES = 256L * KIB
private const val MAX_STREAM_BYTES = 10L * MIB
private const val MAX_TOTAL_BYTES = 20L * MIB
private const val MAX_PDF_BYTES = 8L * MIB
~~~

### 4.2. Truy cập URI extras tương thích Android 13+

Android 13 (API 33) giới thiệu typed getters cho Parcelable. Khi hỗ trợ SDK cũ, có thể có nhánh dùng overload deprecated. Các hàm sau chỉ làm nhiệm vụ **đọc dữ liệu từ Intent**, không cấp thêm quyền và không xác nhận file an toàn.

~~~kotlin
import android.content.Intent
import android.net.Uri
import android.os.Build

@Suppress("DEPRECATION")
private fun streamUri(intent: Intent): Uri? =
    if (Build.VERSION.SDK_INT >= 33) {
        intent.getParcelableExtra(
            Intent.EXTRA_STREAM,
            Uri::class.java
        )
    } else {
        intent.getParcelableExtra<Uri>(
            Intent.EXTRA_STREAM
        )
    }

@Suppress("DEPRECATION")
private fun streamUriList(intent: Intent): List<Uri> =
    if (Build.VERSION.SDK_INT >= 33) {
        intent.getParcelableArrayListExtra(
            Intent.EXTRA_STREAM,
            Uri::class.java
        ).orEmpty()
    } else {
        intent.getParcelableArrayListExtra<Uri>(
            Intent.EXTRA_STREAM
        ).orEmpty()
    }
~~~

Nếu sender cố ý tạo Parcelable malformed, Android có thể ném exception khi deserialize. Activity boundary nên bắt lỗi dạng input/cannot parse và hiển thị từ chối an toàn; đừng crash cả ứng dụng hoặc log raw extras.

### 4.3. Parser ACTION_SEND/SEND_MULTIPLE

~~~kotlin
import android.content.ContentResolver
import android.content.Intent
import android.net.Uri
import java.nio.charset.StandardCharsets

fun parseIncomingShare(intent: Intent): ShareCandidates {
    val action = intent.action
    if (
        action != Intent.ACTION_SEND &&
        action != Intent.ACTION_SEND_MULTIPLE
    ) {
        throw InvalidSharedInput("Unsupported share action")
    }

    val collected = linkedSetOf<Uri>()

    // ClipData có thể chứa chính URI đã ở EXTRA_STREAM.
    intent.clipData?.let { clip ->
        if (clip.itemCount > MAX_SHARED_ITEMS) {
            throw InvalidSharedInput("Too many attachments")
        }
        repeat(clip.itemCount) { index ->
            clip.getItemAt(index).uri?.let(collected::add)
        }
    }

    when (action) {
        Intent.ACTION_SEND -> {
            streamUri(intent)?.let(collected::add)
        }
        Intent.ACTION_SEND_MULTIPLE -> {
            streamUriList(intent).forEach(collected::add)
        }
    }

    if (collected.size > MAX_SHARED_ITEMS) {
        throw InvalidSharedInput("Too many attachments")
    }

    collected.forEach { uri ->
        if (uri.scheme != ContentResolver.SCHEME_CONTENT) {
            throw InvalidSharedInput("Only content URIs accepted")
        }
    }

    val text = intent.getCharSequenceExtra(
        Intent.EXTRA_TEXT
    )?.toString()?.takeIf { it.isNotBlank() }

    if (text != null) {
        val textOnlyMime = intent.type
            ?.substringBefore(';')
            ?.trim()
            ?.lowercase()

        if (
            collected.isEmpty() &&
            textOnlyMime !in setOf("text/plain", "text/*")
        ) {
            throw InvalidSharedInput(
                "Text-only share must declare plain text"
            )
        }

        if (
            text.any { ch ->
                ch == '\u0000' ||
                    (
                        Character.isISOControl(ch) &&
                        ch != '\n' &&
                        ch != '\r' &&
                        ch != '\t'
                    )
            }
        ) {
            throw InvalidSharedInput(
                "Shared text has disallowed controls"
            )
        }
    }

    if (
        text != null &&
        text.toByteArray(StandardCharsets.UTF_8).size >
            MAX_TEXT_BYTES
    ) {
        throw InvalidSharedInput("Shared text is too large")
    }

    if (collected.isEmpty() && text == null) {
        throw InvalidSharedInput("Nothing to import")
    }

    return ShareCandidates(
        uris = collected.toList(),
        plainText = text
    )
}
~~~

**Đọc mã:**

- `ACTION_SEND` lấy một `EXTRA_STREAM`, `ACTION_SEND_MULTIPLE` lấy nhiều URI.
- `ClipData` cũng có thể chứa URI; dùng `linkedSetOf` để giữ thứ tự và **loại trùng**.
- `Uri.scheme` phải là `content`. Đây là chính sách receiver: không nhận `file://`, `http://` hoặc đường dẫn trần.
- `EXTRA_TEXT` chuyển về String thuần, không giữ `Spanned`/HTML như nội dung có thể thực thi.
- Text có giới hạn **byte UTF-8**, không chỉ giới hạn `String.length` (một ký tự Unicode có thể chiếm nhiều byte).
- Với text-only, Intent phải khai `text/plain` hoặc `text/*`; code còn loại byte NUL/ký tự điều khiển không được hỗ trợ. Khai MIME đúng chưa thay thế bước xác minh nội dung.
- Nếu Intent chứa cả text và file, text là **đoạn mô tả riêng**, không tự cộng nó vào body note khi chưa có consent.
- Parser **không tin** MIME từ `intent.type` và không tự tải URL tìm thấy trong text.

**Một góc cạnh:** ví dụ đọc URI từ `ClipData` và `EXTRA_STREAM`. Nếu một sender gửi nhiều URI qua các vị trí khác với hợp đồng Android Sharesheet chuẩn, không tự mở mọi field không rõ. Mở rộng parser chỉ khi có contract và test cụ thể.

### 4.4. Ngăn import lặp khi Activity nhận Intent mới

Nếu ứng dụng dùng `launchMode="singleTop"` hoặc navigation tái sử dụng Activity, Intent mới có thể tới qua `onNewIntent`. Khi đó:

~~~kotlin
override fun onNewIntent(intent: Intent) {
    super.onNewIntent(intent)
    setIntent(intent)
    // Gửi intent vào handler có quy tắc cancel/queue rõ.
    handleIncomingIntent(intent)
}
~~~

Không nên gọi `handleIncomingIntent` đồng thời nhiều lần rồi tự động lưu cùng dữ liệu hai lần. UI phải quản lý **mỗi lượt chia sẻ như một import session riêng**, có trạng thái `Processing / Preview / Confirmed / Rejected`.

---

## 5. URI grant: chỉ đọc qua ContentResolver

### 5.1. Đọc input stream không cần file path thật

~~~kotlin
val uri: Uri = ...
val stream = context.contentResolver.openInputStream(uri)
    ?: throw InvalidSharedInput("Cannot open stream")

stream.use { input ->
    // Đọc byte với hạn mức, không tin size của provider.
}
~~~

`content://` không phải đường dẫn filesystem. Không làm:

~~~kotlin
// SAI: không thể dùng uri.path làm file thực.
val file = File(uri.path!!)
val bytes = file.readBytes()
~~~

Ngoài sai về URI model, code này còn tạo cơ hội path traversal, access denied hoặc đọc nhầm file local.

### 5.2. Temporary grant không phải persisted permission

~~~text
Sharesheet:
  Sender cấp FLAG_GRANT_READ_URI_PERMISSION cho URI
  → Receiver có thể đọc trong phạm vi grant hợp lệ.

ACTION_OPEN_DOCUMENT (SAF):
  Hệ thống có thể cấp persistable read permission
  → App mới có thể takePersistableUriPermission
     nếu Intent/cờ grant thật sự cho phép.
~~~

Không tự gọi `takePersistableUriPermission` cho URI từ `ACTION_SEND`. Nó không biến temporary grant thành vĩnh viễn. Nếu app cần xử lý sau khi Activity kết thúc, **copy vào app-private storage khi quyền còn hiệu lực**.

### 5.3. Worker không nên giữ raw share URI làm công việc nền

Sai:

~~~kotlin
// SAI cho share URI tạm thời:
val workData = workDataOf(
    "shared_uri" to uri.toString()
)
workManager.enqueue(/* đọc URI vài giờ sau */)
~~~

Nếu quyền đọc hết hạn hoặc sender không còn cung cấp dữ liệu, Worker sẽ lỗi; dữ liệu người dùng tưởng đã được nhập lại mất. Đúng hơn:

~~~text
Sharesheet URI
     ↓ (sao chép ngay; byte/quota/format validation)
Private staged File
     ↓ (người dùng xem preview và xác nhận)
Room metadata + private file reference của app
     ↓
WorkManager xử lý phần đã được app sở hữu
~~~

Việc copy vào private file **không tự đồng nghĩa người dùng đã đồng ý upload**. Consent và account binding vẫn bắt buộc.

---

## 6. Đọc MIME và SIZE từ provider như dữ liệu không tin cậy

### 6.1. ContentResolver.getType

~~~kotlin
val providerMime: String? =
    context.contentResolver.getType(uri)
~~~

Provider MIME có thể là `image/png`, `application/pdf`, `text/plain`, `application/octet-stream` hoặc `null`. Nó là **thông tin do provider cung cấp**.

`Intent.type` cũng không phải bằng chứng. Ví dụ `intent.type = "image/*"` chỉ là tiêu chí route; file thực có thể không phải ảnh.

### 6.2. Đọc SIZE từ OpenableColumns

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import android.provider.OpenableColumns

fun readReportedSize(
    resolver: ContentResolver,
    uri: Uri
): Long? {
    val projection = arrayOf(OpenableColumns.SIZE)

    return resolver.query(
        uri, projection, null, null, null
    )?.use { cursor ->
        if (!cursor.moveToFirst()) {
            return@use null
        }
        val column = cursor.getColumnIndex(
            OpenableColumns.SIZE
        )
        if (column < 0 || cursor.isNull(column)) {
            return@use null
        }
        cursor.getLong(column).takeIf { it >= 0L }
    }
}
~~~

**Không giả định `OpenableColumns.SIZE` luôn có hoặc chính xác.** Cột có thể thiếu, `null`, `-1` hoặc provider báo sai. Query cũng có thể lỗi do permission/provider. Nếu query metadata thất bại nhưng stream vẫn đọc được, ứng dụng có thể chọn bỏ qua hint và **dựa vào giới hạn copy thật**; nếu lỗi quyền, từ chối phù hợp.

### 6.3. Lỗi hay gặp

~~~kotlin
// SAI: declaredSize <= 10MiB không chứng minh stream <= 10MiB.
if ((readReportedSize(resolver, uri) ?: 0L) <= MAX_STREAM_BYTES) {
    val allBytes = resolver.openInputStream(uri)!!.readBytes()
    save(allBytes)
}
~~~

`readBytes()` có thể cấp phát bộ nhớ không giới hạn so với dữ liệu provider trả về. Thay bằng **vòng đọc buffer nhỏ + kiểm tra byte tích lũy**. `SIZE` chỉ giúp reject sớm khi quá lớn, không thay kiểm tra byte thật.

---

## 7. Bounded streaming: đếm byte ngay khi copy

### 7.1. Model file đã staging

~~~kotlin
import java.io.File

enum class AcceptedMediaType(
    val mime: String,
    val maxBytes: Long
) {
    TEXT("text/plain", MAX_TEXT_BYTES),
    PNG("image/png", MAX_STREAM_BYTES),
    JPEG("image/jpeg", MAX_STREAM_BYTES),
    PDF("application/pdf", MAX_PDF_BYTES)
}

data class StagedAttachment(
    val privateFile: File,
    val mediaType: AcceptedMediaType,
    val sizeBytes: Long
)

class SharedFileTooLarge(
    message: String
) : IllegalArgumentException(message)
~~~

App thật không nên lưu tên/path do sender khai báo. `privateFile` nằm trong thư mục của ứng dụng, tên sinh ngẫu nhiên để tránh collision/path traversal.

### 7.2. Tạo thư mục riêng trong noBackupFilesDir

~~~kotlin
import android.content.Context
import java.io.File

fun shareStagingDirectory(context: Context): File {
    val dir = File(context.noBackupFilesDir, "inbox_shared")
    if (!dir.isDirectory && !dir.mkdirs()) {
        throw IllegalStateException(
            "Cannot create private inbox directory"
        )
    }
    return dir
}
~~~

`noBackupFilesDir` là nơi tệp **không tự được đưa vào backup thông thường**. Khác `cacheDir`, file có thể được giữ qua restart để người dùng xác nhận nhập; nó cũng **không tự hết hạn**, nên app phải có chính sách xóa khi hủy/import xong/logout, và dọn file `.part` mồ côi sau crash.

### 7.3. Sao chép theo quota, không tải toàn bộ vào RAM

~~~kotlin
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream

suspend fun copyIntoPrivateStage(
    context: Context,
    uri: Uri,
    remainingTotalBudget: Long
): Pair<File, Long> = withContext(Dispatchers.IO) {

    if (uri.scheme != "content") {
        throw InvalidSharedInput("Unsupported URI scheme")
    }

    val cap = minOf(
        MAX_STREAM_BYTES,
        remainingTotalBudget
    )
    if (cap <= 0) {
        throw SharedFileTooLarge("Total quota exceeded")
    }

    // Metadata chỉ dùng reject nhanh. Không dùng để
    // bỏ vòng kiểm tra kích thước thực bên dưới.
    val declared = try {
        readReportedSize(context.contentResolver, uri)
    } catch (security: SecurityException) {
        throw security
    } catch (badMetadata: IllegalArgumentException) {
        null
    }

    if (declared != null && declared > cap) {
        throw SharedFileTooLarge(
            "Provider reports oversized attachment"
        )
    }

    val folder = shareStagingDirectory(context)
    val partial = File.createTempFile(
        "share_",
        ".part",
        folder
    )

    try {
        var copied = 0L
        var emptyReads = 0
        val resolver = context.contentResolver
        val input = resolver.openInputStream(uri)
            ?: throw InvalidSharedInput(
                "Cannot open shared content stream"
            )

        input.use { source ->
            FileOutputStream(partial).use { target ->
                val buffer = ByteArray(8 * 1024)

                while (true) {
                    currentCoroutineContext().ensureActive()

                    val count = source.read(buffer)
                    if (count < 0) break
                    if (count == 0) {
                        emptyReads++
                        if (emptyReads >= 16) {
                            throw java.io.IOException(
                                "Provider stream made no progress"
                            )
                        }
                        continue
                    }
                    emptyReads = 0

                    // So sánh theo phép trừ để tránh overflow.
                    if (count.toLong() > cap - copied) {
                        throw SharedFileTooLarge(
                            "Actual stream exceeds byte cap"
                        )
                    }

                    target.write(buffer, 0, count)
                    copied += count.toLong()
                }
            }
        }

        if (copied == 0L) {
            throw InvalidSharedInput("Empty shared file")
        }

        partial to copied
    } catch (error: Throwable) {
        partial.delete() // không để file dở dang khi lỗi.
        throw error
    }
}
~~~

**Điểm cần hiểu:**

- Buffer **8 KiB**; không tạo `ByteArray(fileSize)`.
- `cap = min(10 MiB, remainingTotalBudget)` đặt hạn mức tệp và tổng.
- Mỗi lần đọc so sánh `count > cap - copied` **trước khi ghi**, vì provider có thể tiếp tục gửi dữ liệu.
- Nếu vượt, ném lỗi, đóng stream và xóa file tạm.
- `currentCoroutineContext().ensureActive()` giúp dừng ở các vòng đọc khi coroutine bị hủy. Một lời gọi `source.read()` của provider có thể vẫn block và không tự bị ngắt ngay; cần chính sách timeout/giới hạn tác vụ và xét API hỗ trợ cancellation nếu nhà cung cấp chậm.
- Nếu provider liên tục trả `read() == 0` mà không tiến triển, importer dừng sau một số lượt thay vì quay vòng CPU vô hạn.
- `partial` là tên random private, không sử dụng `DISPLAY_NAME`.
- Nếu process bị kill đột ngột, `catch/finally` có thể **không chạy**; phải có dọn các file `.part` mồ côi khi app khởi động.

### 7.4. Tránh hiểu nhầm quota

Nếu còn đúng **2 MiB** trong tổng 20 MiB, file kế tiếp chỉ được phép **2 MiB**, dù hạn mức per-file là 10 MiB. Nếu stream vượt 2 MiB, lượt nhập phải dừng/từ chối theo policy. **Không** dựa vào `MAX_STREAM_BYTES` riêng lẻ rồi quên tổng.

### 7.5. Đảm bảo không biến lỗi thành nhập nửa chừng

Khi nhận nhiều tệp:

~~~text
File #1: được stage thành công.
File #2: vượt quota.
File #3: chưa đọc.

Chính sách all-or-nothing:
  → Xóa cả file #1 đã stage.
  → Báo import thất bại, không ghi Room.
  → Không để một phần dữ liệu tự xuất hiện trong note.
~~~

Nếu sản phẩm chọn “nhập những file hợp lệ, báo file còn lại lỗi”, phải có UX cho người dùng xác nhận **partial import**. Ví dụ bài này chọn **all-or-nothing** để dễ chứng minh tính nhất quán.

---

## 8. Kiểm tra MIME dựa trên byte, không dựa vào đuôi file

### 8.1. Magic bytes phổ biến

| Định dạng | Các byte nhận diện ở đầu file (hex / text) |
|---|---|
| PNG | `89 50 4E 47 0D 0A 1A 0A` |
| JPEG | `FF D8 FF` (phải kiểm tra decoder tiếp) |
| PDF | `%PDF-` (ASCII bytes) |
| UTF-8 text | **Không có signature chung**; kiểm tra UTF-8 nghiêm ngặt, control bytes, giới hạn size |

`EXTRA_STREAM` có thể chỉ chứa URI, không có file extension. Nếu provider khai báo `image/png` nhưng byte là PDF, **không được coi đó là ảnh PNG**.

### 8.2. Allowlist MIME với generic hints

Một policy thực tế:

- Hint `null`, `application/octet-stream`, `*/*` có thể được coi là **không biết rõ**, sau đó xác minh bằng magic.
- `image/*` chỉ tương thích với PNG/JPEG trong bài.
- `text/plain` phải tương thích với text, không phải PDF hay image.
- `application/pdf` phải trùng PDF.
- Hint cụ thể khác loại phát hiện → **reject** dù extension nói gì.

Ví dụ từ chối:

~~~text
Intent.type = image/png
ContentResolver.getType(uri) = image/png
Actual first bytes = %PDF-
→ Reject: declared image, actual PDF.
~~~

### 8.3. Validation cần nhiều lớp

**PNG/JPEG:** magic bytes giúp nhận dạng bước đầu, sau đó đọc **image bounds** bằng decoder mà chưa phân bổ bitmap đầy đủ. Kiểm tra width, height, tổng pixel để tránh decode/hiển thị ảnh khổng lồ.

**PDF:** `%PDF-` chỉ là bước đầu; một file chứa header hợp lệ vẫn có thể **bị hỏng, có JavaScript/active content, hoặc tốn tài nguyên**. Nếu cần xem trước PDF, sử dụng renderer/parser an toàn có giới hạn trang, bộ nhớ/thời gian và xử lý lỗi. Không tải PDF lên server ngay khi mới thấy chữ `%PDF-`.

**Text:** kiểm tra số byte thật, UTF-8 với `CodingErrorAction.REPORT` và từ chối byte NUL; không đưa HTML text vào `WebView.loadData()` như code đáng tin.

---

## 9. Mã xác minh signature, MIME và cấu trúc cơ bản

### 9.1. Đọc phần đầu file đủ 8 byte

~~~kotlin
import java.io.File
import java.io.FileInputStream

fun readPrefix(file: File, count: Int = 8): ByteArray {
    require(count in 1..64)
    val buffer = ByteArray(count)
    var used = 0

    FileInputStream(file).use { input ->
        while (used < buffer.size) {
            val n = input.read(
                buffer, used, buffer.size - used
            )
            if (n < 0) break
            if (n == 0) continue
            used += n
        }
    }
    return buffer.copyOf(used)
}

fun ByteArray.startsWithBytes(
    prefix: IntArray
): Boolean =
    size >= prefix.size &&
        prefix.indices.all { index ->
            (this[index].toInt() and 0xFF) == prefix[index]
        }
~~~

Đây là **file private đã copy với hạn mức**, không phải mở lại URI của sender để sniff lần thứ hai. Kiểm tra trên cùng file bytes đã được lưu giúp tránh trạng thái metadata/stream thay đổi giữa hai lần đọc URI bên ngoài.

### 9.2. UTF-8 strict và giới hạn control characters

~~~kotlin
import java.io.File
import java.nio.ByteBuffer
import java.nio.charset.CharacterCodingException
import java.nio.charset.CodingErrorAction
import java.nio.charset.StandardCharsets

fun isSafePlainUtf8(file: File): Boolean {
    if (
        file.length() <= 0L ||
        file.length() > MAX_TEXT_BYTES
    ) {
        return false
    }

    return try {
        val text = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(
                ByteBuffer.wrap(file.readBytes())
            )
            .toString()

        text.isNotEmpty() &&
            text.none { ch ->
                ch == '\u0000' ||
                    (
                        Character.isISOControl(ch) &&
                        ch != '\n' &&
                        ch != '\r' &&
                        ch != '\t'
                    )
            }
    } catch (badText: CharacterCodingException) {
        false
    }
}
~~~

Trong hàm này, `readBytes()` được dùng **chỉ sau khi đã xác nhận file ≤256 KiB**; đây là khác biệt quan trọng với việc gọi `readBytes()` tùy tiện trên URI từ ứng dụng khác.

Kiểm tra UTF-8 không có nghĩa text là đáng tin về nội dung. URL, Markdown, mã nguồn và ký tự Unicode có thể vẫn chứa liên kết lừa đảo hoặc thủ thuật hiển thị. Render dạng plain text và không tự chạy code, không tự gọi mạng theo URL tìm thấy.

### 9.3. MIME hint compatibility

~~~kotlin
import java.util.Locale

fun matchesMimeHint(
    hint: String?,
    actual: AcceptedMediaType
): Boolean {
    val value = hint
        ?.substringBefore(';')
        ?.trim()
        ?.lowercase(Locale.ROOT)

    return when (value) {
        null, "", "*/*", "application/octet-stream" ->
            true

        "image/*" ->
            actual == AcceptedMediaType.PNG ||
                actual == AcceptedMediaType.JPEG

        "text/*" ->
            actual == AcceptedMediaType.TEXT

        else -> value == actual.mime
    }
}
~~~

Quy tắc chủ ý **bảo thủ**:

- `image/png` khai báo nhưng thực là PDF: từ chối.
- `image/*` khai báo và thực là JPEG: chấp nhận nếu JPEG hợp lệ.
- `application/octet-stream` do provider báo, bytes đúng PNG và intent đúng image/png: có thể chấp nhận.
- MIME chưa biết nhưng bytes là text UTF-8: ví dụ **không tự suy text** nếu không có ít nhất một hint dạng `text/plain` hoặc `text/*`.
- Một số provider trả alias MIME khác tiêu chuẩn; nếu muốn hỗ trợ alias, thêm allowlist và test riêng chứ không cho qua mọi mismatch.

### 9.4. Bước nhận diện loại từ byte đầu

~~~kotlin
fun guessAllowedType(
    file: File,
    intentMime: String?,
    providerMime: String?
): AcceptedMediaType {
    val header = readPrefix(file)

    val isPng = header.startsWithBytes(
        intArrayOf(
            0x89, 0x50, 0x4E, 0x47,
            0x0D, 0x0A, 0x1A, 0x0A
        )
    )
    val isJpeg = header.startsWithBytes(
        intArrayOf(0xFF, 0xD8, 0xFF)
    )
    val isPdf = header.startsWithBytes(
        intArrayOf(0x25, 0x50, 0x44, 0x46, 0x2D)
    )

    val expectedText =
        intentMime?.startsWith("text/") == true ||
            providerMime?.startsWith("text/") == true

    val actual = when {
        isPng -> AcceptedMediaType.PNG
        isJpeg -> AcceptedMediaType.JPEG
        isPdf -> AcceptedMediaType.PDF

        expectedText && isSafePlainUtf8(file) ->
            AcceptedMediaType.TEXT

        else -> throw InvalidSharedInput(
            "Unrecognized or disallowed content"
        )
    }

    if (
        !matchesMimeHint(intentMime, actual) ||
        !matchesMimeHint(providerMime, actual)
    ) {
        throw InvalidSharedInput("MIME type mismatch")
    }

    if (file.length() > actual.maxBytes) {
        throw SharedFileTooLarge(
            "Actual file exceeds its media type limit"
        )
    }

    return actual
}
~~~

**Điểm đáng chú ý:** code không dùng `DISPLAY_NAME` hoặc đuôi `.jpg`/`.pdf` để quyết định loại file. File có header JPEG chỉ mới vượt qua **bước nhận diện sơ bộ**; decoder/bounds check ở dưới vẫn phải chạy.

### 9.5. Giới hạn pixel của PNG/JPEG

~~~kotlin
import android.graphics.BitmapFactory
import java.io.File

private const val MAX_IMAGE_EDGE = 8_000
private const val MAX_IMAGE_PIXELS = 25_000_000L

fun validateImageBounds(
    file: File,
    type: AcceptedMediaType
) {
    require(
        type == AcceptedMediaType.PNG ||
            type == AcceptedMediaType.JPEG
    )

    val options = BitmapFactory.Options().apply {
        inJustDecodeBounds = true
    }

    // Chỉ đọc dimensions; không dựng bitmap đầy đủ.
    BitmapFactory.decodeFile(
        file.absolutePath,
        options
    )

    val width = options.outWidth
    val height = options.outHeight
    val decodedMime = options.outMimeType

    val mimeMatches = decodedMime == type.mime
    val validDimensions =
        width > 0 &&
            height > 0 &&
            width <= MAX_IMAGE_EDGE &&
            height <= MAX_IMAGE_EDGE &&
            width.toLong() * height.toLong() <=
                MAX_IMAGE_PIXELS

    if (!mimeMatches || !validDimensions) {
        throw InvalidSharedInput(
            "Image format or dimensions not allowed"
        )
    }
}
~~~

Ví dụ: PNG chỉ **2 MiB trên đĩa** nhưng kích thước `12.000 × 10.000 px` sẽ bị từ chối, vì khi decode/render có thể cần rất nhiều RAM. Không quyết định an toàn chỉ từ kích thước file nén.

`inJustDecodeBounds=true` thường tránh cấp phát toàn bộ bitmap, nhưng một codec vẫn phải xử lý header/metadata không đáng tin. Nếu cần ảnh lớn, có thể resize/decode sampling sau khi check; việc đọc ảnh đầy đủ phải có giới hạn tài nguyên riêng.

### 9.6. Kiểm tra PDF bằng parser có giới hạn

Magic `%PDF-` là điều kiện cần theo hợp đồng **strict PDF-at-offset-zero** của ví dụ, nhưng **chưa đủ** để xác nhận PDF hợp lệ. Có thể dùng `PdfRenderer` để kiểm tra cấu trúc cơ bản trên file riêng đã copy, với hạn trang:

~~~kotlin
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import java.io.File

private const val MAX_PDF_PAGES = 100

fun validatePdfStructure(file: File) {
    ParcelFileDescriptor.open(
        file,
        ParcelFileDescriptor.MODE_READ_ONLY
    ).use { descriptor ->
        PdfRenderer(descriptor).use { renderer ->
            val count = renderer.pageCount

            if (count !in 1..MAX_PDF_PAGES) {
                throw InvalidSharedInput(
                    "PDF page count is not allowed"
                )
            }
        }
    }
}
~~~

`PdfRenderer` yêu cầu tệp phù hợp và có thể ném lỗi khi PDF hỏng/không hỗ trợ. Một số PDF hợp lệ có header không nằm đúng byte 0 hoặc cần password; ví dụ **cố ý không hỗ trợ** những trường hợp đó để giảm độ phức tạp. Parser/renderer có thể vẫn gặp tệp gây tốn CPU hoặc lỗ hổng từ native code. Cần cập nhật nền tảng/thư viện, giới hạn thời gian/bộ nhớ và kiểm tra nội dung theo threat model; đừng coi `pageCount` là antivirus.

### 9.7. Hàm validation cho một staged file

~~~kotlin
import java.io.File

fun validateStagedFile(
    file: File,
    intentMime: String?,
    providerMime: String?
): AcceptedMediaType {
    val detected = guessAllowedType(
        file,
        intentMime,
        providerMime
    )

    when (detected) {
        AcceptedMediaType.PNG,
        AcceptedMediaType.JPEG ->
            validateImageBounds(file, detected)

        AcceptedMediaType.PDF ->
            validatePdfStructure(file)

        AcceptedMediaType.TEXT ->
            check(isSafePlainUtf8(file))
    }

    return detected
}
~~~

Đối với tệp PDF phức tạp hoặc renderer lỗi, caller cần từ chối và dọn file tạm. **Không** catch lỗi validation rồi vẫn trả `AcceptedMediaType.PDF`.

---

## 10. Import nhiều file theo chính sách all-or-nothing

### 10.1. Model kết quả đã được kiểm tra

~~~kotlin
data class PreparedShare(
    val attachments: List<StagedAttachment>,
    val plainText: String?
) {
    val totalAttachmentBytes: Long =
        attachments.sumOf { it.sizeBytes }
}
~~~

Tất cả `attachments` ở đây là **bản copy riêng trong app**, không còn là URI bên ngoài. Tuy nhiên chúng vẫn chỉ là **dữ liệu staging**, chưa đồng nghĩa người dùng đã xác nhận lưu vào sổ tay hoặc upload.

### 10.2. Orchestrator bảo đảm dọn file khi có lỗi

~~~kotlin
import android.content.Context
import android.content.Intent
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.util.UUID

class IncomingShareImporter(
    private val context: Context
) {

    suspend fun prepare(
        intent: Intent
    ): PreparedShare = withContext(Dispatchers.IO) {
        val inputs = parseIncomingShare(intent)
        val staged = mutableListOf<StagedAttachment>()
        var consumed = 0L

        try {
            for (uri in inputs.uris) {
                val providerMime =
                    context.contentResolver.getType(uri)

                val (partial, size) =
                    copyIntoPrivateStage(
                        context,
                        uri,
                        remainingTotalBudget =
                            MAX_TOTAL_BYTES - consumed
                    )

                try {
                    val type = validateStagedFile(
                        file = partial,
                        intentMime = intent.type,
                        providerMime = providerMime
                    )

                    val ready = File(
                        partial.parentFile,
                        "import_${UUID.randomUUID()}.bin"
                    )

                    if (!partial.renameTo(ready)) {
                        throw IllegalStateException(
                            "Could not finalize imported file"
                        )
                    }

                    staged += StagedAttachment(
                        privateFile = ready,
                        mediaType = type,
                        sizeBytes = size
                    )
                    consumed += size
                } catch (error: Throwable) {
                    partial.delete()
                    throw error
                }
            }

            PreparedShare(
                attachments = staged.toList(),
                plainText = inputs.plainText
            )
        } catch (error: Throwable) {
            // Nếu file thứ 3 lỗi, xóa cả file thứ 1 và 2.
            staged.forEach { it.privateFile.delete() }
            throw error
        }
    }
}
~~~

**Các ràng buộc:**

- `parseIncomingShare` giới hạn số URI.
- `copyIntoPrivateStage` giới hạn byte thật của từng stream theo ngân sách tổng.
- `validateStagedFile` nhận diện MIME, per-type quota, image dimensions/PDF.
- `renameTo` chuyển file `.part` sang tên riêng sau validation. Tệp vẫn ở private directory, không lấy tên từ sender.
- `PreparedShare` chỉ được trả khi mọi tệp đều đạt.
- Bất kỳ lỗi nào trong một file phải dọn những file đã staged **trong lượt đó**.
- Nếu process bị kill đột ngột, exception handler không được đảm bảo chạy; cần dọn file mồ côi theo chính sách ở phần 12.

**Một giới hạn quan trọng:** filesystem và Room **không nằm trong một transaction nguyên tử**. Nếu cần giữ import qua crash trong thời gian người dùng đang xem preview, thiết kế thêm bảng `pending_imports` theo state `STAGING/READY/CONFIRMED` rồi có reconciliation/cleanup. Code ví dụ chỉ mô tả đường chuẩn prepare thành công hoặc throw.

### 10.3. Không xử lý text tùy tiện như attachment

`EXTRA_TEXT` có thể chỉ là caption cho ảnh hoặc một URL. Trong ví dụ, `PreparedShare.plainText` là một phần riêng của preview, **chưa tự ghi vào body**. Người dùng có thể chọn:

- Dùng text làm ghi chú mới.
- Dùng text như mô tả cho ảnh.
- Không nhập text, chỉ nhập ảnh.
- Hủy toàn bộ.

Trước khi lưu text, áp cùng giới hạn `MAX_TEXT_BYTES` và policy kiểm tra control characters. Khi hiển thị HTML/Markdown từ ứng dụng khác, luôn coi đó là nội dung, không là code tin cậy.

### 10.4. Nếu provider metadata khai SIZE quá nhỏ?

~~~text
Provider:
  OpenableColumns.SIZE = 10_000 bytes
  Stream thực = 11 MiB

Pipeline:
  10_000 <= 10 MiB → vượt qua preflight
  copy 8 KiB mỗi lượt
  khi vượt cap 10 MiB → throw
  file .part bị xóa
  không có PreparedShare
~~~

Nếu importer chỉ tin `SIZE` và gọi `readBytes()`, tệp này có thể tiêu tốn RAM không kiểm soát.

---

## 11. UX: preview và xác nhận trước khi nhập vào ghi chú

### 11.1. Vì sao Sharesheet click chưa đủ consent?

Một exported Activity có thể được khởi chạy bởi app bên ngoài qua Intent. Người dùng có thể chưa biết ứng dụng sẽ thêm ảnh vào **sổ tay hoặc tài khoản nào**. Vì vậy receiver nên hiển thị:

1. Dữ liệu nào đã được nhận và nhận diện?
2. Tổng số tệp, tổng kích thước, kiểu MIME thật?
3. Text/caption có đi cùng không?
4. Tài khoản hiện hành nào và sổ tay đích nào?
5. Hành động **Nhập vào sổ tay** / **Hủy**.

**Không tự upload dữ liệu nhạy cảm chỉ vì Activity được mở.** Sau khi người dùng xác nhận mới tạo note/attachment metadata và enqueue công việc đồng bộ theo phiên hợp lệ.

### 11.2. Trạng thái cho ViewModel/Compose

~~~kotlin
sealed interface ShareImportUiState {
    data object Idle : ShareImportUiState
    data object Reading : ShareImportUiState

    data class Preview(
        val fileCount: Int,
        val totalBytes: Long,
        val mediaTypes: List<String>,
        val hasText: Boolean
    ) : ShareImportUiState

    data class Error(
        val code: String
    ) : ShareImportUiState

    data object Imported : ShareImportUiState
}
~~~

Model UI **không** chứa raw content URI hay file path. ViewModel/repository giữ `PreparedShare` ở tầng nghiệp vụ và có policy cleanup, còn Compose chỉ hiển thị metadata đã được kiểm tra. Nếu cần preview ảnh, xây route lấy file private qua API nội bộ, không đưa path vào public Intent.

### 11.3. Compose screen minh họa

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ShareImportScreen(
    state: ShareImportUiState,
    onImport: () -> Unit,
    onCancel: () -> Unit
) {
    Column {
        when (state) {
            ShareImportUiState.Idle -> {
                Text("Chưa có nội dung chia sẻ.")
            }
            ShareImportUiState.Reading -> {
                Text("Đang kiểm tra nội dung chia sẻ…")
                CircularProgressIndicator()
            }
            is ShareImportUiState.Preview -> {
                Text(
                    "${state.fileCount} tệp hợp lệ, " +
                        "${state.totalBytes} byte."
                )
                Text(
                    "Định dạng: " +
                        state.mediaTypes.joinToString()
                )
                if (state.hasText) {
                    Text("Có nội dung văn bản kèm theo.")
                }
                Button(onClick = onImport) {
                    Text("Nhập vào sổ tay")
                }
                Button(onClick = onCancel) {
                    Text("Hủy")
                }
            }
            is ShareImportUiState.Error -> {
                Text("Không thể nhập nội dung đã chia sẻ.")
                Text("Mã lỗi: ${state.code}")
                Button(onClick = onCancel) {
                    Text("Đóng")
                }
            }
            ShareImportUiState.Imported -> {
                Text("Nội dung đã được lưu trên thiết bị.")
            }
        }
    }
}
~~~

Trong sản phẩm thật, dùng `stringResource`, định dạng số byte thân thiện (KiB/MiB), TalkBack, cảnh báo PDF lớn và thông báo chi tiết vừa đủ không rò URI hoặc file name nhạy cảm.

### 11.4. Xác nhận theo đúng account/session epoch

Một tình huống quan trọng:

~~~text
T0: Activity nhận share khi account A đang đăng nhập.
T1: Đang đọc file từ provider.
T2: Người dùng logout A, login B.
T3: File đã stage xong, người dùng nhấn "Nhập".
~~~

Nếu app tự chọn **account hiện tại B** ở T3, dữ liệu được chia sẻ khi A đang dùng có thể vô tình được nhập vào B. Cách xử lý:

- Chụp `expectedAccountId` và `sessionEpoch` khi bắt đầu lượt nhập.
- Khi người dùng nhấn xác nhận, so sánh lại với session hiện hành.
- Nếu khác, **không tự nhập vào tài khoản mới**; hủy/giữ staging theo policy và yêu cầu người dùng xác nhận lại có chủ đích.
- Nếu app chưa đăng nhập, có thể yêu cầu đăng nhập trước khi import, nhưng cần chọn account và xác nhận lại đích.
- Transaction Room ghi note/attachment/outbox theo **accountId được xác nhận**, không dùng biến current account ở các bước không đồng bộ một cách tùy tiện.

### 11.5. Lưu Room và WorkManager sau xác nhận

~~~text
Người dùng nhấn Import
     ↓
Kiểm tra account + session epoch + staged files còn tồn tại
     ↓
Room transaction:
  - Tạo note metadata / attachment records
  - Nếu có sync: ghi outbox operation
     ↓
Commit local thành công
     ↓
WorkManager enqueue account-scoped sync
     ↓
UI: "Đã lưu trên thiết bị, đang chờ đồng bộ"
~~~

Đừng gọi `WorkManager` với `content://` URI từ sender. Worker nên tham chiếu **private staged file đã được quản lý** qua Room metadata theo account, không tham chiếu file chưa có quyền hoặc file đang bị dọn.

Nếu process chết sau khi Room commit trước enqueue, **startup recovery** phải quét outbox bền vững để lập lịch lại. Nếu Room row trỏ đến file bị thiếu sau crash hoặc cleanup, báo lỗi rõ và không đánh dấu sync thành công. Đây là vấn đề transaction xuyên filesystem/Room cần thiết kế hơn là bỏ qua.

---

## 12. Vòng đời Activity, cleanup và quyền riêng tư

### 12.1. Xử lý Intent trong lifecycle thích hợp

Một phác thảo Activity:

~~~kotlin
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch

class ShareImportActivity : ComponentActivity() {

    // Với app thật, inject importer và ViewModel qua DI.
    private lateinit var importer: IncomingShareImporter

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        importer = IncomingShareImporter(applicationContext)

        // setContent { ShareImportScreen(...) }
        // ViewModel giữ state để tránh xử lý lại khi xoay màn hình.
        if (savedInstanceState == null) {
            handleIncomingIntent(intent)
        }
    }

    private fun handleIncomingIntent(incoming: Intent) {
        lifecycleScope.launch {
            try {
                val prepared = importer.prepare(incoming)
                // Đưa prepared sang ViewModel/repository có quản lý
                // ownership và cleanup; hiển thị Preview.
            } catch (bad: InvalidSharedInput) {
                // Hiển thị lỗi đầu vào không hợp lệ.
            } catch (denied: SecurityException) {
                // Không có quyền đọc URI này.
            } catch (io: java.io.IOException) {
                // Provider stream hoặc storage lỗi.
            }
        }
    }
}
~~~

Code trên là **skeleton minh họa**: project cần wiring Compose/ViewModel, parse/gửi state, xử lý action xác nhận và `onNewIntent` nếu dùng launch mode tái sử dụng Activity. Không chỉ khai báo Manifest rồi cho rằng mọi intent mới tự xử lý đúng.

### 12.2. Xoay màn hình hoặc process death

- **Configuration change:** nên giữ import state trong ViewModel, không gọi importer lần hai vô ích.
- **Process death giữa copy:** coroutine `finally` có thể không chạy; để lại `share_....part`. Startup cleanup xử lý các file cũ.
- **Process death sau khi stage trước confirm:** có thể còn file `import_....bin` nhưng không có ViewModel state. Cần một bảng pending import/reconciliation nếu muốn resume; nếu không, xác định file mồ côi và dọn an toàn.
- **Process death trước khi sao chép xong:** không giả định temporary URI grant vẫn dùng lại được; yêu cầu chia sẻ lại.
- **Sau confirm:** file và metadata phải có lifecycle quản lý, không được xóa theo cleanup dành cho `STAGING`.

### 12.3. Cleanup có điều kiện

~~~text
File trong thư mục inbox_shared:

share_<random>.part
  → luôn là file copy dở; có thể xóa sau khi
    chắc chắn không có import session đang dùng.

import_<random>.bin
  → có thể đang đợi preview hoặc đã được
    Room metadata tham chiếu. KHÔNG xóa theo
    đuôi file đơn thuần nếu đã confirm.

Cleanup:
  - xóa phần .part mồ côi quá tuổi/policy;
  - đối chiếu .bin với pending_imports/attachments;
  - không xóa attachment đang chờ WorkManager upload;
  - xóa khi người dùng Cancel hoặc logout theo policy;
  - tránh log raw path/URI của dữ liệu chia sẻ.
~~~

**Không làm** `listFiles().forEach(File::delete)` ngay khi ứng dụng khởi động: có thể xóa attachment đã confirm nhưng chưa upload. Nếu cần quản lý nhiều giai đoạn, dùng bảng state (`STAGING`/`READY`/`CONFIRMED`) và chỉ dọn những file được chứng minh không còn tham chiếu.

### 12.4. Khi tệp nhạy cảm

Ảnh, PDF hoặc text có thể chứa thông tin cá nhân/định danh. Biện pháp:

- Staging dưới app-private storage; không đặt file vào public Downloads/MediaStore nếu không có lý do và consent.
- `noBackupFilesDir` giúp tránh backup tự động cho tệp tạm.
- Không log `Uri` gốc, tên file, body text hoặc nội dung PDF.
- Không truyền local private path qua exported Activity hay public Intent.
- Không upload khi chưa có xác nhận.
- Không giữ file sau khi import bị hủy; có chính sách retention rõ.
- Nếu chia sẻ tiếp ra ngoài, dùng **FileProvider** và cấp quyền URI riêng trong **luồng outbound**, không gửi `file://`; việc đó khác với bài nhận inbound này.

### 12.5. Khi user chia sẻ HTML/SVG

`EXTRA_HTML_TEXT` hoặc URI `image/svg+xml` không được đưa vào `WebView`/`loadDataWithBaseURL` như nội dung tin cậy. HTML/SVG có thể chứa script, liên kết ngoài hoặc nội dung active. Nếu sản phẩm cần hỗ trợ, phải thiết kế sanitization/render sandbox và chính sách network; bài này **từ chối** các loại đó và chỉ hiển thị text thuần.

---

## 13. Kiểm thử parser Intent và phân loại dữ liệu

### 13.1. Unit test: URI trong ClipData và EXTRA_STREAM chỉ được tính một lần

~~~kotlin
import android.content.ClipData
import android.content.Intent
import android.net.Uri
import org.junit.Assert.assertEquals
import org.junit.Test

class IncomingShareParserTest {

    @Test
    fun duplicateUriInClipAndStream_countedOnce() {
        val uri = Uri.parse(
            "content://sample.provider/images/42"
        )

        val input = Intent(Intent.ACTION_SEND).apply {
            type = "image/png"
            putExtra(Intent.EXTRA_STREAM, uri)
            clipData = ClipData.newRawUri("shared", uri)
        }

        val parsed = parseIncomingShare(input)

        assertEquals(1, parsed.uris.size)
        assertEquals(uri, parsed.uris.single())
    }
}
~~~

Bộ test này có thể chạy bằng Robolectric hoặc Android instrumented test. URI mẫu chỉ dùng để test **parser**, không cần mở provider.

### 13.2. Test giới hạn số URI

~~~kotlin
@Test(expected = InvalidSharedInput::class)
fun sixUniqueUrisAreRejected() {
    val uris = ArrayList(
        (1..6).map { id ->
            Uri.parse(
                "content://sample.provider/items/$id"
            )
        }
    )
    val input = Intent(
        Intent.ACTION_SEND_MULTIPLE
    ).apply {
        type = "image/*"
        putParcelableArrayListExtra(
            Intent.EXTRA_STREAM,
            uris
        )
    }

    parseIncomingShare(input)
}
~~~

Nếu ClipData có hơn 5 mục thô, parser từ chối ngay; các URI trùng lặp giữa ClipData và EXTRA_STREAM được loại bằng set. Đối với `EXTRA_STREAM`, mã ví dụ giới hạn số URI **sau de-duplicate**; production nên chặn cả số entries thô trước khi xử lý, để sender không dùng số lượng lớn URI trùng nhau làm tốn tài nguyên.

### 13.3. Test không cho phép URI scheme khác content

~~~kotlin
@Test(expected = InvalidSharedInput::class)
fun fileUriIsRejected() {
    val input = Intent(Intent.ACTION_SEND).apply {
        type = "image/jpeg"
        putExtra(
            Intent.EXTRA_STREAM,
            Uri.parse(
                "file:///sdcard/Download/photo.jpg"
            )
        )
    }

    parseIncomingShare(input)
}
~~~

Không dùng `File(uri.path!!)` để đọc một nội dung mà sender truyền đến. Chính sách receiver chỉ cho `content://` với `ContentResolver` và grant hợp lệ.

### 13.4. Text Unicode phải được đo bằng byte

~~~kotlin
@Test(expected = InvalidSharedInput::class)
fun multibyteTextAbove256KiBIsRejected() {
    val text = "😀".repeat(70_000)
    // Một emoji này chiếm 4 byte UTF-8.
    // 70.000 * 4 = 280.000 byte > 262.144 byte.

    val input = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_TEXT, text)
    }

    parseIncomingShare(input)
}
~~~

Chỉ giới hạn số ký tự Kotlin String không đủ; chữ có dấu/emoji thường có số byte UTF-8 khác số code units.

### 13.5. Test giả MIME

Fixture tệp private có:

~~~text
Intent.type = image/png
ContentResolver.getType(uri) = image/png
OpenableColumns.SIZE = 512 KiB
Actual stream starts with: 25 50 44 46 2D   (%PDF-)
Actual size: 512 KiB
~~~

Mong đợi:

- Sao chép 512 KiB có thể thành công nếu dưới hạn mức.
- `guessAllowedType` nhận diện PDF từ bytes.
- `matchesMimeHint("image/png", PDF)` là false.
- Import phải reject, xóa file staging.
- Không sửa extension/ép file PDF vào bitmap decoder để làm cho qua.

### 13.6. File chỉ có header JPEG không phải JPEG hợp lệ

Một file chỉ chứa `FF D8 FF` có thể vượt bước nhận diện magic nhưng `BitmapFactory.inJustDecodeBounds` không trả width/height hợp lệ. `validateImageBounds` phải từ chối; không ghi note/attachment row hoặc WorkManager task mới.

---

## 14. Instrumented test bằng fake ContentProvider

### 14.1. Tại sao phải cố tình cho provider khai sai?

Một bộ test chỉ dùng các ảnh bình thường không chứng minh importer chống được ContentProvider gian dối. Hãy có fake provider phát sinh:

- `SIZE = 1024` nhưng stream ra 11 MiB.
- `SIZE = null` hoặc không có cột.
- `DISPLAY_NAME = "../../secret.db"`.
- `getType() = "image/png"` nhưng stream chứa PDF.
- Stream trả lỗi `IOException` sau 500 KiB.
- `openInputStream` bị từ chối do không có grant.
- Ảnh kích thước byte nhỏ nhưng pixel rất lớn.
- Một URI có trong cả ClipData và EXTRA_STREAM.

### 14.2. Provider khai 1 KiB nhưng gửi 11 MiB

~~~text
Fake provider query:
  OpenableColumns.SIZE = 1024 bytes

Fake provider openInputStream:
  Gửi 11 MiB bằng các chunk 8 KiB

Receiver:
  Hard cap = 10 MiB
  Metadata check có thể cho qua lúc đầu
  Copy loop đếm byte thật
  Khi stream vượt 10.485.760 byte -> THROW
  File .part xóa, không có PreparedShare
~~~

Có thể tạo fake provider được đăng ký trong Android test manifest, cho `openFile` trả `ParcelFileDescriptor.createPipe()` và ghi từng chunk nhỏ thay vì cấp phát nguyên `ByteArray(11MiB)`. Assert file private **không** bao giờ có kích thước lớn hơn hard cap sau exception.

### 14.3. Provider không báo SIZE

~~~text
ContentResolver.query -> null
hoặc Cursor không có OpenableColumns.SIZE.

openInputStream -> PNG hợp lệ 2 MiB.
~~~

Mong đợi: vẫn copy có giới hạn, kiểm tra PNG signature/bounds và nhập được nếu toàn bộ policy đạt. Không xem null SIZE là 0 byte rồi tự cho qua một stream vô hạn.

### 14.4. Stream lỗi giữa chừng

~~~text
InputStream đọc được 500 KiB,
sau đó read(...) ném IOException.
~~~

Kỳ vọng `copyIntoPrivateStage` đóng stream/xóa .part; orchestrator dọn các staged files trước đó của batch; UI hiển thị lỗi, Room/outbox không có bản nhập mới. Nếu process chết hẳn thay vì ném IOException, cần startup cleanup vì `catch/finally` không chắc chạy.

### 14.5. Ma trận kiểm tra byte và decoder

| Dữ kiện | Kỳ vọng |
|---|---|
| PNG đúng magic, đúng MIME, 4.000 × 3.000 px | Pass nếu size hợp lệ |
| MIME image/png nhưng bytes PDF | Reject mismatch |
| Provider MIME application/octet-stream, bytes PNG | Có thể pass nếu intent hint không mâu thuẫn |
| JPEG chỉ có FF D8 FF | Reject do decoder không xác nhận |
| PDF có %PDF- nhưng cấu trúc hỏng | Reject khi parser fail |
| PDF hợp lệ 120 trang | Reject theo policy tối đa 100 trang |
| Text MIME text/plain nhưng UTF-8 sai | Reject |
| Text chứa NUL | Reject |
| WebP/GIF tuy khai image/* | Reject vì không trong allowlist |

### 14.6. Test tổng dung lượng all-or-nothing

~~~text
File 1: 7 MiB (pass)
File 2: 9 MiB (pass, đã dùng 16 MiB)
File 3: 5 MiB (chỉ còn quota 4 MiB)
~~~

File 3 bị dừng ngay khi vượt ngân sách còn lại. Importer xóa cả staged file 1 và 2; không có kết quả nửa vời.

---

## 15. Kiểm thử vòng đời và tài khoản

### 15.1. Share ở A nhưng Confirm khi đã sang B

~~~text
T0: Session A/epoch7.
T1: ACTION_SEND image/jpeg được nhận.
T2: Staging hoàn tất, đang preview.
T3: Người dùng logout A, login B/epoch8.
T4: Nhấn "Nhập vào sổ tay".
~~~

Receiver/Repository phải chặn nhập tự động vào B. Người dùng chọn lại tài khoản/đích một cách có chủ đích hoặc hủy; file staging được giữ/dọn theo chính sách.

### 15.2. Process death giữa copy

~~~text
File share_<uuid>.part đã có 2 MiB.
OS kill process; finally không được đảm bảo gọi.
App khởi động lại:
  - File .part không được coi là attachment hợp lệ.
  - Dọn orphan theo state/tuổi và file đang được sử dụng.
  - Nếu URI grant đã hết, yêu cầu người dùng chia sẻ lại.
~~~

Đừng test process death bằng cách uninstall/clear storage, vì chúng xóa chính các file cần kiểm tra.

### 15.3. Process death sau Confirm

Nếu Room metadata/outbox đã commit và private file vẫn tồn tại:

- Worker đọc private file của app, **không dùng share URI**.
- File có record `CONFIRMED` không bị cleanup như staging.
- Nếu file bị mất hoặc hash không khớp, báo lỗi; không ACK giả.
- Nếu Room commit trước khi WorkManager enqueue rồi process chết, startup re-arm lập lịch từ outbox.
- Nếu logout, dừng work/ẩn cache theo account, không dùng credential tài khoản khác.

### 15.4. Exported Activity có thể nhận explicit Intent

Test gửi trực tiếp một explicit Intent vào `ShareImportActivity`, không qua UI Sharesheet. Assert mọi quy trình validation/preview/confirm vẫn bắt buộc; không có Room mutation hoặc upload trước khi người dùng xác nhận. Kiểm tra log không chứa URI/file name/text nhạy cảm.

---

## 16. Ma trận nghiệm thu

| Mã | Tình huống | Kết quả |
|---|---|---|
| SS-01 | ACTION_SEND text/plain | Kiểm tra text và byte UTF-8 |
| SS-02 | ACTION_SEND image/png | Mở content URI qua resolver |
| SS-03 | ACTION_SEND_MULTIPLE | Tối đa 5 URI theo policy |
| SS-04 | Trùng URI trong ClipData/EXTRA_STREAM | Không nhập trùng |
| SS-05 | Sáu URI khác nhau | Reject |
| SS-06 | URI file:// hoặc http:// | Reject |
| SS-07 | Content URI không có read grant | Báo lỗi quyền, không crash |
| SS-08 | Provider thiếu SIZE | Vẫn áp hard byte limit |
| SS-09 | SIZE = 1 KiB nhưng stream 11 MiB | Dừng khi vượt 10 MiB |
| SS-10 | Provider ném IOException giữa stream | Dọn .part, không partial import |
| SS-11 | Đầu batch đạt, file sau lỗi | Cleanup toàn batch |
| SS-12 | PNG header và decoder hợp lệ | Có thể pass |
| SS-13 | Intent image/png, bytes PDF | Reject MIME mismatch |
| SS-14 | JPEG 9 MiB, 10.000 × 5.000 px | Reject pixel bounds |
| SS-15 | PDF 9 MiB | Reject per-type 8 MiB |
| SS-16 | PDF 7 MiB, 60 trang hợp lệ | Có thể pass |
| SS-17 | PDF header hợp lệ, cấu trúc hỏng | Reject |
| SS-18 | Text 300 KiB UTF-8 | Reject |
| SS-19 | Text chứa byte NUL/invalid UTF-8 | Reject |
| SS-20 | WebP/GIF được khai image/* | Reject khi chưa hỗ trợ |
| SS-21 | DISPLAY_NAME có ../../ | Không được dùng làm path |
| SS-22 | Tổng stream 21 MiB | Reject, all-or-nothing |
| SS-23 | File hợp lệ đúng bằng 10 MiB | Có thể pass nếu type/pixel/tổng đạt |
| SS-24 | File rỗng 0 byte | Reject |
| SS-25 | SIZE âm/null | Không coi là kích thước thật |
| SS-26 | Có EXTRA_TEXT + EXTRA_STREAM | Text/caption riêng, không tự nhập |
| SS-27 | Xoay màn hình | Không import lặp cùng Intent |
| SS-28 | Process chết giữa copy | Dọn .part mồ côi |
| SS-29 | Process chết sau stage | Dọn/reconcile .bin |
| SS-30 | Process chết sau confirm | Giữ file được Room tham chiếu |
| SS-31 | WorkManager chạy sau grant hết hạn | Dùng private file |
| SS-32 | Nhận ở A, confirm ở B | Không nhập tự động sang B |
| SS-33 | Explicit Intent gọi exported Activity | Vẫn validate/consent |
| SS-34 | User Cancel | Dọn staging |
| SS-35 | User Confirm | Room/outbox đúng account |
| SS-36 | Crash sau Room commit trước enqueue | Startup re-arm |
| SS-37 | Logging URI/text/file name | Không rò input nhạy cảm |
| SS-38 | URI sharesheet không persistable | Không takePersistableUriPermission mù |
| SS-39 | HTML/SVG active content | Reject hoặc xử lý riêng có sandbox |
| SS-40 | Provider dữ liệu chậm | Giới hạn tài nguyên và xử lý cancel |

Một test chỉ kiểm tra `intent.type == "image/png"` chưa chứng minh gì về byte, kích thước, decoder hay quyền truy cập thực. Cần test cả URI grants, parser, stream size, format, lifecycle và account confirmation.

---

## 17. Bài thực hành: ba ảnh và kiểm soát tổng kích thước

### 17.1. Đề bài

Ứng dụng Sổ tay áp dụng chính sách:

~~~text
MAX_ITEMS = 5
MAX_STREAM_BYTES = 10 MiB/tệp
MAX_TOTAL_BYTES = 20 MiB/lượt
MAX_TEXT_BYTES = 256 KiB
MAX_PDF_BYTES = 8 MiB
MAX_IMAGE_EDGE = 8.000 px
MAX_IMAGE_PIXELS = 25.000.000
1 MiB = 1.048.576 byte
~~~

Người học dùng `ACTION_SEND_MULTIPLE` chia sẻ ba ảnh. Hai URI đầu có trong cả `ClipData` và `EXTRA_STREAM`, nhưng sau khi loại trùng có đúng **3 URI**.

| File | Intent MIME | Provider MIME | SIZE khai báo | Byte thực | Kích thước pixel |
|---|---|---|---:|---:|---|
| A | `image/*` | `image/png` | 4 MiB | **6 MiB** | 4.000 × 3.000 |
| B | `image/*` | `image/jpeg` | `null` | **9 MiB** | 3.000 × 3.000 |
| C | `image/*` | `image/png` | 512 KiB | **4 MiB** | 2.500 × 2.500 |

Giả định byte signature đúng, `BitmapFactory` xác nhận MIME/width/height, file không hỏng, không có lỗi permission/I/O và người dùng vẫn đăng nhập **A/epoch7**. Chưa có thao tác xác nhận import.

### 17.2. Câu hỏi

1. Có bao nhiêu URI khác nhau cần copy? Có tính URI trùng hai lần không?
2. File A có bị reject chỉ vì SIZE khai 4 MiB mà byte thật 6 MiB không?
3. File B không báo SIZE; app được đọc stream vô hạn không?
4. File nào vượt giới hạn per-file 10 MiB?
5. File nào vượt 8.000 px/cạnh hoặc 25 triệu pixel?
6. Sau khi copy file A, ngân sách tổng còn bao nhiêu?
7. Sau khi copy file B, ngân sách tổng còn bao nhiêu?
8. Tổng số byte sau A, B, C là bao nhiêu? Còn dư quota không?
9. Sau bước validation, app đã được tự upload ba file chưa?
10. Nếu process chết trong lúc copy file B, cleanup/restart nên làm gì?

### 17.3. Đáp án tính toán

| File | Byte thực | Pixel thực | Kết quả |
|---|---|---|---|
| A | 6 MiB | 4.000 × 3.000 = **12 triệu pixel** | Đạt |
| B | 9 MiB | 3.000 × 3.000 = **9 triệu pixel** | Đạt |
| C | 4 MiB | 2.500 × 2.500 = **6,25 triệu pixel** | Đạt |

Tính quota:

~~~text
A = 6 MiB
B = 9 MiB
C = 4 MiB
-----------
Tổng = 19 MiB
     = 19 × 1.048.576
     = 19.922.944 byte

Hạn tổng = 20 MiB
         = 20.971.520 byte

Còn dư  = 1 MiB = 1.048.576 byte
~~~

**Giải thích:**

- Ba URI duy nhất, không import trùng từ ClipData.
- A được chấp nhận về size: metadata khai thấp nhưng **byte thật 6 MiB ≤10 MiB**.
- B không có SIZE vẫn phải đếm byte, không đọc vô hạn.
- Mỗi file ≤10 MiB và số pixel/cạnh đều dưới hạn.
- Sau A còn **14 MiB**.
- Sau A+B còn **5 MiB**.
- Sau A+B+C còn **1 MiB**.
- **Đạt bước validation/staging, chưa được tự upload**. Cần preview, account/destination confirmation và Room transaction.

### 17.4. Biến thể độc lập 1: C thành 6 MiB

Giữ A = 6 MiB, B = 9 MiB. Đổi file C thành 6 MiB, format/pixel hợp lệ.

~~~text
A+B = 15 MiB
Quota còn = 5 MiB
C gửi = 6 MiB
Tổng dự định = 21 MiB > 20 MiB
~~~

**Đáp án:** `copyIntoPrivateStage` cho C phải nhận `remainingTotalBudget=5 MiB` và từ chối ngay khi stream vượt mức đó. Theo all-or-nothing, xóa staging cả file A/B; không tạo import thành công một phần.

### 17.5. Biến thể độc lập 2: C là PDF giả PNG

C vẫn chỉ 4 MiB; `intent.type=image/*`, provider khai `image/png` nhưng bytes đầu là `%PDF-`.

**Đáp án:** nhận diện thực là PDF, không khớp MIME image. **Reject**, dù nhỏ hơn giới hạn PDF 8 MiB; size đạt không làm mismatch thành hợp lệ. Không đổi extension để lừa decoder.

### 17.6. Biến thể độc lập 3: text và đổi tài khoản

Một Intent `ACTION_SEND` chỉ chứa `EXTRA_TEXT = "😀" lặp 70.000 lần`; người dùng logout A/7 và login B/8 trong lúc preview.

~~~text
70.000 × 4 byte/emoji = 280.000 byte
MAX_TEXT_BYTES = 256 × 1.024 = 262.144 byte
~~~

**Đáp án:** reject text vì vượt giới hạn byte. Với một text khác hợp lệ, khi account đổi từ A/7 sang B/8 trước Confirm, vẫn phải xác minh lại đích; không tự nhập vào B chỉ vì B là current account.

### 17.7. Biến thể độc lập 4: PDF 9 MiB

Sender khai `application/pdf`, SIZE 3 MiB, byte stream 9 MiB và bắt đầu bằng `%PDF-`.

**Đáp án:** file có thể được copy trong hard cap chung 10 MiB, **nhưng** sau nhận diện PDF vượt giới hạn riêng **8 MiB** nên phải reject và dọn staging. Nếu PDF 7 MiB mà parser mở lỗi hoặc `pageCount=120`, cũng reject.

### 17.8. Năm ca test tối thiểu

1. URI lặp giữa ClipData và EXTRA_STREAM chỉ tính một lần.
2. Fake provider nói SIZE 1 KiB nhưng stream 11 MiB: hard cap và cleanup đúng.
3. MIME image/png nhưng bytes PDF: reject và không có Room metadata.
4. Batch A 6 MiB, B 9 MiB, C 6 MiB: fail khi quota 20 MiB bị vượt, all-or-nothing.
5. Chuẩn bị import ở A/7 nhưng Confirm khi B/8: không nhập vào B ngoài ý muốn.

Các test bổ sung nên có file URL scheme, text UTF-8 invalid, JPEG bị hỏng, ảnh pixel bomb, PDF malformed, process death và quyền URI grant hết hạn.

---

## 18. Những sai lầm cần tránh

| Sai lầm | Tác hại | Cách sửa |
|---|---|---|
| Tin `Intent.type` hoặc `DISPLAY_NAME` | File giả loại/đuôi | Sniff bytes, không dùng tên làm path |
| Tin `OpenableColumns.SIZE` | Provider báo thấp gây OOM | Streaming hard limit |
| Dùng `readBytes()` trực tiếp trên URI | Bộ nhớ không giới hạn | Buffer nhỏ, giới hạn Long |
| Chỉ kiểm per-file | Tổng lượt có thể quá lớn | Remaining total budget |
| Không giới hạn số URI | Tốn CPU/IO | Max items + raw count |
| Không loại URI trùng | Duplicate import | LinkedHashSet |
| Chấp nhận `file://` và đọc path | Access/path traversal | Chỉ content URI qua ContentResolver |
| Tìm filesystem path từ `_data` | Sai Storage Access Model | Mở ContentResolver stream |
| Dùng tên sender để đặt file private | `../`, collision | Tên random do app sinh |
| Chỉ magic header là đủ | Ảnh/PDF hỏng hoặc bom tài nguyên | Decoder/parser + limits |
| Gọi takePersistableUriPermission trên share | Có thể SecurityException | Chỉ dùng với SAF grant hợp lệ |
| Cho WorkManager giữ raw share URI | Temporary grant hết hạn | Copy private trước |
| Process kill thì tin finally đã chạy | File .part mồ côi | Startup cleanup/reconciliation |
| Cleanup xóa cả files đã Confirm | Mất file chưa upload | State tracking + Room metadata |
| Exported Activity nhận Intent là đã consent | Tự lưu/upload không mong muốn | Preview + Confirm |
| Khi Confirm dùng account mới bất kỳ | Dữ liệu A đi vào B | Account/session epoch check |
| Hiển thị HTML/SVG như nội dung tin cậy | Active content/script | Plain text hoặc sandbox riêng |
| Test chỉ bằng ảnh bình thường | Không thấy provider gian dối | Fake provider, fault injection |
| Xoay màn hình rồi nhập lại | Duplicate | ViewModel one-shot share state |
| Log nội dung URI/tệp | Lộ dữ liệu nhạy cảm | Redact logs |

---

## 19. Checklist hoàn thành

- [ ] Manifest khai báo exported receiver Activity cho ACTION_SEND/SEND_MULTIPLE và MIME phù hợp.
- [ ] Parser phân biệt EXTRA_TEXT, EXTRA_STREAM và ClipData; xử lý URI trùng.
- [ ] Kiểm tra số URI không vượt 5 và từ chối scheme ngoài content.
- [ ] Không mặc định cần READ_MEDIA_IMAGES/READ_EXTERNAL_STORAGE để dùng URI đã có grant.
- [ ] Không cố lưu persistable permission cho sharesheet grant tạm.
- [ ] Không tự suy đường dẫn filesystem từ content URI.
- [ ] SIZE và MIME provider chỉ là hint, không phải kết quả xác thực.
- [ ] Vòng stream copy đếm byte thật bằng buffer hữu hạn.
- [ ] Hạn từng file, tổng batch và theo loại đều được áp bằng Long.
- [ ] Tên private file được sinh random, không dùng DISPLAY_NAME.
- [ ] Text được kiểm tra byte UTF-8 và control characters.
- [ ] PNG/JPEG được xác minh magic, decode bounds và giới hạn pixel.
- [ ] PDF được xác minh thêm bằng parser/renderer và policy trang/size.
- [ ] Mỗi lỗi/cancel dọn staged files toàn batch theo all-or-nothing.
- [ ] Có kế hoạch cleanup file .part sau process death.
- [ ] File đã Confirm không bị xóa như staging mồ côi.
- [ ] Share target luôn có bước preview, Confirm và Cancel.
- [ ] Không tự upload dữ liệu khi mới nhận Intent.
- [ ] Confirm kiểm tra lại account và session epoch.
- [ ] Room/outbox theo account; WorkManager dùng file app-private.
- [ ] Có test mismatch MIME, provider nói sai SIZE và stream lỗi.
- [ ] Có test quota 20 MiB/tối đa 5 file và text 256 KiB.
- [ ] Có test Pixel bounds, PDF parser, UTF-8 invalid và URI permission.
- [ ] Có test explicit Intent đến exported Activity, rotation và process death.
- [ ] Không log raw content URI, file name, body text hoặc nội dung tài liệu.

**Kết luận:** nhận chia sẻ qua Android Sharesheet an toàn không chỉ là lấy một `Uri` từ `EXTRA_STREAM`. Ứng dụng cần **giới hạn đầu vào**, dùng đúng `ContentResolver` và temporary grant, **đếm byte thật khi copy**, xác minh MIME bằng byte và decoder, kiểm soát pixel/PDF, quản lý file private và cleanup, rồi **yêu cầu người dùng xác nhận** trước khi đưa dữ liệu vào Room/WorkManager của đúng tài khoản. Tách rõ các bước **nhận → kiểm tra → staging → preview → xác nhận → lưu local → đồng bộ** giúp tránh OOM, nhập sai định dạng, duplicate và rò thông tin.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Receive simple data from other apps](https://developer.android.com/training/sharing/receive)
- [Android Developers — Send simple data to other apps](https://developer.android.com/training/sharing/send)
- [Android Developers — Android Sharesheet](https://developer.android.com/training/sharing/send#why-to-use-the-android-sharesheet)
- [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters)
- [Android Developers — Content providers](https://developer.android.com/guide/topics/providers/content-providers)
- [Android Developers — ContentResolver](https://developer.android.com/reference/android/content/ContentResolver)
- [Android Developers — OpenableColumns](https://developer.android.com/reference/android/provider/OpenableColumns)
- [Android Developers — URI permission grants](https://developer.android.com/guide/topics/providers/content-provider-basics)
- [Android Developers — Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files)
- [Android Developers — Android Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker)
- [Android Developers — BitmapFactory.Options](https://developer.android.com/reference/android/graphics/BitmapFactory.Options)
- [Android Developers — PdfRenderer](https://developer.android.com/reference/android/graphics/pdf/PdfRenderer)
- [Android Developers — App-specific files](https://developer.android.com/training/data-storage/app-specific)
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — UI state and ViewModel](https://developer.android.com/topic/architecture/ui-layer)
- [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Testing Compose](https://developer.android.com/develop/ui/compose/testing)
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
