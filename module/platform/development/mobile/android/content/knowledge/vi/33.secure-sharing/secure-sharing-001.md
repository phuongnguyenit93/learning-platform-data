# Chia sẻ tệp ghi chú bằng FileProvider và quyền URI tạm thời

Người học dùng ứng dụng **Study Notes** trên Android, đã lưu ghi chú `note-17` trong **Room** và muốn gửi một bản văn bản cho ứng dụng email. Dữ liệu gốc của ghi chú cần tiếp tục nằm trong không gian riêng của ứng dụng; ứng dụng nhận chỉ được đọc **bản xuất được chọn**, trong **khoảng thời gian cần thiết**, chứ không được duyệt cơ sở dữ liệu Room hay toàn bộ thư mục riêng.

Đây là tình huống điển hình của **`FileProvider`**: ứng dụng tạo tệp xuất trong một thư mục được phép, chuyển tệp thành `content://` URI, đưa URI vào `Intent.ACTION_SEND` và cấp **`FLAG_GRANT_READ_URI_PERMISSION`** cho ứng dụng nhận. Android điều phối quyền URI tạm thời; ứng dụng không cần và không nên mở quyền truy cập toàn bộ bộ nhớ chỉ để chia sẻ một ghi chú.

Bài thuộc chương **Chia sẻ an toàn** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**, hướng tới phát triển Android bằng **Kotlin, Jetpack Compose, ViewModel, Flow và Room**, xử lý đồng bộ ngoại tuyến bằng **WorkManager**, kiểm thử trên thiết bị và phát hành qua **Google Play**. Trọng tâm bài này là ranh giới **từ tệp riêng → FileProvider → quyền đọc URI tạm thời → ứng dụng nhận**, với bài thực hành và kiểm thử bảo mật cụ thể.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn sẽ có thể:

1. Giải thích tại sao không được gửi đường dẫn `file://` của một tệp riêng và vì sao `FileProvider` dùng `content://` URI.
2. Cấu hình `<provider>` trong Manifest với `android:exported="false"`, `android:grantUriPermissions="true"` và **authority không xung đột**.
3. Giới hạn `res/xml/*_paths.xml` vào đúng thư mục tệp xuất; phân biệt `cache-path`, `files-path` và các vùng khác.
4. Tạo một bản xuất UTF-8 từ ghi chú Room, không chia sẻ database, token, outbox hoặc đường dẫn do người dùng tùy ý cung cấp.
5. Tạo `Intent.ACTION_SEND` với `EXTRA_STREAM`, `ClipData`, MIME type phù hợp và `FLAG_GRANT_READ_URI_PERMISSION`.
6. Phân biệt **quyền truy cập URI được hệ thống cấp tạm** với quyền tệp, quyền bộ nhớ rộng và quyền URI có thể lưu lâu dài từ SAF.
7. Đặt việc xuất/chia sẻ vào một **hành động rõ ràng trên UI Compose** và xử lý đúng khi tệp chưa ghi xong, người dùng hủy chooser hoặc chuyển tài khoản.
8. Thiết kế chính sách dọn tệp xuất **không xóa quá sớm** và không để bản sao dữ liệu riêng tư tích tụ mãi.
9. Kiểm thử ứng dụng nhận đọc được đúng tệp, không đọc tệp khác; phát hiện các lỗi cấu hình provider và cấp quyền quá rộng.
10. Chọn `FileProvider`, SAF hoặc MediaStore cho đúng nhu cầu người dùng.

## 2. Kịch bản nhất quán: người dùng chia sẻ note-17

**Dữ liệu giả lập tự chứa**, dùng xuyên suốt bài:

| Thuộc tính | Giá trị |
| --- | --- |
| Ứng dụng gửi | `com.example.studynotes` |
| Tài khoản đã mở khóa hợp lệ | `scope-A` |
| Ghi chú | `note-17` |
| Tiêu đề | “Kotlin Flow và Room” |
| Nội dung cần xuất | “Quan sát dữ liệu cục bộ bằng Flow.” |
| Tệp xuất tạm | Một tệp `note-*.txt` trong `cacheDir/share/note_exports/` |
| Provider authority | `com.example.studynotes.noteexports` |
| Định dạng | UTF-8, `text/plain` |
| Hành động người dùng | Nhấn “Chia sẻ ghi chú”, chọn ứng dụng nhận |
| Mạng | Có thể offline; chia sẻ tệp cục bộ không cần upload |
| Dữ liệu không đưa vào tệp | Bearer token, refresh token, outbox, server revision nội bộ |

Luồng mong muốn:

~~~text
Room note-17 thuộc scope-A
       ↓ người dùng chủ động nhấn Chia sẻ
Repository kiểm tra quyền đọc/xuất của scope-A
       ↓
Tạo snapshot nội dung ghi chú
       ↓
Ghi xong file private cacheDir/share/note_exports/note-*.txt
       ↓
FileProvider.getUriForFile(...)
       ↓
content://com.example.studynotes.noteexports/note_exports/note-*.txt
       ↓
ACTION_SEND + EXTRA_STREAM + ClipData + GRANT_READ_URI_PERMISSION
       ↓
Android Sharesheet / chooser
       ↓
Ứng dụng nhận mở contentResolver.openInputStream(uri)
       ↓
Chỉ đọc đúng tệp được cấp quyền tạm
~~~

Tệp trên chỉ là **bản sao để chia sẻ**. Ghi chú gốc vẫn ở Room, và outbox đồng bộ bằng WorkManager vẫn mang dữ liệu riêng. **Gửi tệp qua Android Sharesheet không đồng nghĩa server đã xác nhận đồng bộ ghi chú** và không sửa `syncedLocalRevision`.

## 3. Mô hình bảo mật: bốn ranh giới cần hiểu

| Ranh giới | Chủ sở hữu | Điều được phép |
| --- | --- | --- |
| **Room và app-specific storage** | Ứng dụng Study Notes | Đọc/ghi theo quyền nội bộ, session/account |
| **FileProvider paths XML** | Ứng dụng Study Notes cấu hình | Định nghĩa thư mục tệp *có thể* chuyển thành URI chia sẻ |
| **Một URI được cấp đọc** | Hệ thống Android điều phối grant | Ứng dụng nhận đọc *mục cụ thể* theo grant, không tự truy cập cả thư mục |
| **Người nhận sau khi đọc nội dung** | Ứng dụng nhận | Có thể lưu/copy/chuyển tiếp nội dung đã nhận tùy hành vi của họ |

Điểm cuối thường bị bỏ qua: **quyền URI tạm thời không phải cơ chế DRM**. Nó giới hạn việc **đọc lại file gốc qua URI**, nhưng một ứng dụng nhận đã đọc bytes có thể lưu bản sao riêng hoặc gửi đi nơi khác. Vì vậy ứng dụng gửi phải cho người dùng biết họ đang chia sẻ nội dung gì và lựa chọn người nhận, không gợi ý rằng Android có thể thu hồi mọi bản sao sau khi người nhận đã đọc.

**Các nguyên tắc trước khi viết code:**

- **Dữ liệu gốc riêng tư:** lưu ghi chú bằng Room hoặc app-specific persistent storage, không đưa toàn bộ database vào Sharesheet.
- **Tệp xuất riêng:** tạo bản tạm chỉ chứa những trường được người dùng chọn để chia sẻ.
- **Đường dẫn giới hạn:** `FileProvider` chỉ ánh xạ thư mục xuất, không cấu hình root bao trùm filesystem.
- **Grant tối thiểu:** cấp **quyền đọc**, không cấp quyền ghi nếu chỉ gửi văn bản.
- **Thời gian ngắn:** Android quản lý grant tạm; ứng dụng có vòng đời dọn tệp tạm phù hợp.
- **Không tin người nhận:** kiểm tra cả hành vi có ứng dụng nhận không hợp lệ, hủy hoặc chưa kịp đọc.

## 4. Vì sao không chia sẻ `file://` hoặc đường dẫn tuyệt đối?

Ví dụ không nên dùng:

~~~kotlin
// PHẢN VÍ DỤ: URI dạng file:// cho private app file.
val file = File(context.filesDir, "exports/note-17.txt")
val uri = Uri.fromFile(file)
val send = Intent(Intent.ACTION_SEND).apply {
    type = "text/plain"
    putExtra(Intent.EXTRA_STREAM, uri)
}
context.startActivity(send)
~~~

Vấn đề:

1. `file://` tiết lộ cấu trúc đường dẫn trên filesystem và không tự tạo quyền truy cập cho ứng dụng nhận.
2. Bên nhận không thể đọc được tệp riêng chỉ vì biết đường dẫn.
3. Android hiện đại hạn chế việc đưa file URI qua ranh giới ứng dụng; có thể gặp `FileUriExposedException` khi ứng dụng chia sẻ file URI sai cách.
4. Bất kỳ giải pháp “cấp quyền đọc toàn bộ storage” nào cũng không cần thiết và phá nguyên tắc quyền tối thiểu.

**Đúng:** chuyển file private được cho phép thành `content://` URI bằng `FileProvider.getUriForFile(...)`. URI này là một **định danh nội dung được ContentProvider phục vụ**, không phải đường dẫn được ứng dụng nhận chuyển thành `File(uri.path)`.

~~~text
Không nên:
  file:///data/user/0/com.example.studynotes/cache/share/.../note.txt

Nên dùng:
  content://com.example.studynotes.noteexports/note_exports/note-xxx.txt
~~~

URI minh họa chỉ mô tả cấu trúc; tên file thực sẽ do `File.createTempFile` tạo và authority phải trùng Manifest. Không hard-code URI trong sản phẩm vì tên file hoặc cấu hình path có thể đổi.

## 5. Khai báo FileProvider trong AndroidManifest.xml

Đầu tiên, thêm dependency AndroidX Core có `FileProvider` theo version catalog hoặc cấu hình Gradle dự án. Ví dụ cú pháp ý tưởng:

~~~kotlin
dependencies {
    implementation(libs.androidx.core.ktx)
}
~~~

`libs.androidx.core.ktx` là **alias minh họa**, chỉ dùng nếu version catalog thật có alias đó; nếu không, khai báo module `androidx.core:core`/`core-ktx` và version được dự án quản lý. Không cần storage permission rộng để cung cấp file thuộc app-specific cache.

Nên tạo một lớp con provider để Manifest tham chiếu rõ và thuận tiện với một số cấu hình thiết bị/thư viện:

~~~kotlin
package com.example.studynotes.sharing

import androidx.core.content.FileProvider

class NoteExportFileProvider : FileProvider()
~~~

Manifest, **bên trong thẻ `<application>`**:

~~~xml
<provider
    android:name=".sharing.NoteExportFileProvider"
    android:authorities="${applicationId}.noteexports"
    android:exported="false"
    android:grantUriPermissions="true">

    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/note_export_paths" />
</provider>
~~~

Giải thích từng thuộc tính:

| Thuộc tính | Vì sao cần? |
| --- | --- |
| `android:name` | Tên `FileProvider` subclass do app cung cấp |
| `android:authorities` | Phần authority xác định provider; dùng `${applicationId}` để tránh xung đột giữa package/flavor |
| `android:exported="false"` | Provider không cho app khác tự do gọi như exported provider |
| `android:grantUriPermissions="true"` | Cho phép grant quyền URI tạm cho ứng dụng khác |
| `android.support.FILE_PROVIDER_PATHS` | Resource định nghĩa những đường dẫn FileProvider được phép tạo URI |
| `@xml/note_export_paths` | XML chỉ ra thư mục chia sẻ, không phải nơi lưu toàn bộ dữ liệu riêng |

**Lưu ý Manifest merge:** nếu dùng product flavors/debug applicationIdSuffix, `${applicationId}` sẽ khớp ID cuối cùng của app; trong Kotlin, `context.packageName + ".noteexports"` phải tương ứng. Hai ứng dụng dùng cùng authority trên cùng thiết bị sẽ không cài đặt như mong muốn, vì thế tránh hard-code authority trùng giữa debug/release.

**Không đặt `android:exported="true"` để “giải quyết lỗi không nhận được URI”.** Grant có chủ đích qua Intent mới là cơ chế cho phép ứng dụng khác truy cập. Cũng không dùng permission all-files để sửa lỗi path configuration.

## 6. Giới hạn thư mục bằng `res/xml/note_export_paths.xml`

Định nghĩa một đường dẫn con **chỉ cho phép file export trong cache**:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <cache-path
        name="note_exports"
        path="share/note_exports/" />
</paths>
~~~

Theo cấu hình này, ứng dụng chỉ có thể lấy URI thông qua provider cho các file trong nhánh:

~~~text
context.cacheDir/
    share/
        note_exports/
            note-<random>.txt
~~~

**`name="note_exports"`** là thành phần đường dẫn URI đại diện cho root, không phải tên thư mục vật lý. **`path="share/note_exports/"`** là đường dẫn tương đối dưới `cacheDir`. Đừng nhầm path với URI path và đừng tự ghép chuỗi content URI.

### Các loại root của FileProvider

| Thẻ XML | Vị trí khái niệm | Ví dụ trường hợp phù hợp |
| --- | --- | --- |
| `<cache-path>` | `context.cacheDir` | **Bản xuất tạm** có thể tạo lại |
| `<files-path>` | `context.filesDir` | Tệp app-specific persistent cần chia sẻ |
| `<external-cache-path>` | `context.externalCacheDir` | Cache ngoài, cần kiểm storage availability |
| `<external-files-path>` | `context.getExternalFilesDir(null)` | Tệp riêng trên vùng external app-specific |
| `<external-media-path>` | `context.externalMediaDirs` | Một số nội dung media riêng của ứng dụng |
| `<external-path>` | Root vùng external storage theo cấu hình provider | Rất dễ cấp phạm vi quá rộng nếu cấu hình bất cẩn |
| `<root-path>` | Root filesystem | **Không nên mở cả filesystem cho tính năng chia sẻ ghi chú** |

**Chọn `<cache-path>` vì bản sao có thể tạo lại từ Room**, không phải vì cache an toàn để chứa bản nháp duy nhất. Nếu người dùng cần bản lưu vĩnh viễn trong Downloads hoặc cloud, **SAF CreateDocument** là một luồng khác, không phải lý do mở rộng FileProvider tới mọi thư mục.

### Phản ví dụ: mở quyền quá rộng

~~~xml
<!-- PHẢN VÍ DỤ: không đưa vào production. -->
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <root-path name="everything" path="/" />
    <files-path name="all_private_files" path="." />
</paths>
~~~

Một root được cấu hình rộng không có nghĩa mọi file tự động công khai ngay lập tức khi `exported=false`; nhưng nó tăng tập hợp các file **mà bug hoặc code khác có thể cấp URI**, gây hậu quả lớn khi file share helper nhận `File` sai. Tối thiểu hóa XML paths là **defense in depth**.

### Path không trỏ đến tệp ở ngoài root

Nếu helper truyền:

~~~kotlin
val outside = File(context.filesDir, "database-copy.db")
FileProvider.getUriForFile(
    context,
    context.packageName + ".noteexports",
    outside
)
~~~

với XML chỉ có `cache-path share/note_exports/`, việc tạo URI sẽ **không thành công** vì tệp ở ngoài root đã cấu hình. Đây là hành vi **cần kiểm bằng test**, không phải lỗi để sửa bằng cách thêm `<root-path>`.

Lưu ý API sẽ kiểm những đường dẫn hợp lệ theo cấu hình provider, nhưng helper vẫn phải **validate input và giới hạn API public**; không coi FileProvider là công cụ tự động lọc nội dung nhạy cảm nằm trong một tệp đúng path.

## 7. Xuất bản sao từ Room trước khi gọi Sharesheet

**Dữ liệu gốc ở Room, tệp gửi là snapshot tạm.** Người dùng phải được phép đọc/xuất ghi chú trong **scope tài khoản đang xử lý**, rồi mới tạo file.

Ví dụ model nghiệp vụ tối giản:

~~~kotlin
data class NoteSnapshot(
    val accountScopeKey: String,
    val noteId: String,
    val title: String,
    val content: String
)

interface NoteExportRepository {
    suspend fun getExportableNote(
        scopeKey: String,
        noteId: String
    ): NoteSnapshot?
}

interface NoteExportPolicy {
    suspend fun requireCanExport(scopeKey: String)
}
~~~

Repository thật có thể truy vấn `Room DAO` theo `(accountScopeKey, noteId)` và kiểm account/session/local unlock theo policy. Đừng tin `noteId` một mình nếu cả A và B có cùng `note-17`. Đừng truyền toàn bộ `NoteEntity` (kèm server token/revision/outbox metadata) cho một generic serializer rồi xuất tất cả fields.

### Hàm tạo bản xuất private trên Dispatchers.IO

~~~kotlin
import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException

class NoteTextExporter(
    private val context: Context,
    private val repository: NoteExportRepository,
    private val policy: NoteExportPolicy
) {
    suspend fun prepareShare(
        scopeKey: String,
        noteId: String
    ): File {
        // Kiểm tra quyền cho đúng tài khoản/ghi chú.
        policy.requireCanExport(scopeKey)
        val note = requireNotNull(
            repository.getExportableNote(scopeKey, noteId)
        ) {
            "Không tìm thấy ghi chú có quyền chia sẻ"
        }
        require(note.accountScopeKey == scopeKey)
        require(note.noteId == noteId)

        // Chỉ xuất những trường đã được người dùng cho phép.
        // Không lấy Bearer token, outbox, cache của tài khoản khác.
        val text = buildString {
            appendLine(note.title)
            appendLine()
            append(note.content)
            appendLine()
        }

        return withContext(Dispatchers.IO) {
            val directory = File(
                context.cacheDir,
                "share/note_exports"
            )
            check(directory.isDirectory || directory.mkdirs()) {
                "Không tạo được thư mục xuất tạm"
            }

            // Tên ngẫu nhiên, không chứa title/user input.
            val temp = File.createTempFile(
                "note-",
                ".txt",
                directory
            )

            try {
                temp.outputStream()
                    .bufferedWriter(Charsets.UTF_8)
                    .use { writer ->
                        writer.write(text)
                    }
                temp
            } catch (error: IOException) {
                temp.delete()
                throw error
            }
        }
    }
}
~~~

Trong Kotlin, `File.createTempFile` tạo tên duy nhất trong directory, giảm xung đột và tránh việc dùng tiêu đề chứa `../` làm đường dẫn. File được viết/đóng stream **trước** khi trả về. Nếu ghi thất bại thì xóa bản xuất chưa hoàn tất; không phát URI tới file lỗi.

**Giới hạn của ví dụ:** với ghi chú rất lớn hoặc ảnh/PDF, không nên dựng toàn bộ nội dung vào String rồi đổ một lần. Dùng stream/buffer, giới hạn kích thước, encoding đúng và xử lý hủy/cancellation. Nếu đây là một export có hậu quả riêng tư, có thể cho người học xem preview và xác nhận trước khi tạo tệp. Việc lấy snapshot và xuất có thể chịu race với chuyển account; trước khi mở chooser, tầng UI cần xác minh màn còn đang ở scope đã yêu cầu và policy cho phép.

**Không dùng bản nháp duy nhất trong `cacheDir`**: cache có thể bị hệ thống dọn. Chỉ tệp xuất *được tạo lại từ dữ liệu bền vững* mới thích hợp cho cache.

## 8. Tạo `content://` URI bằng `FileProvider.getUriForFile`

Sau khi tệp xuất đã được ghi thành công, lấy URI:

~~~kotlin
import android.content.Context
import android.net.Uri
import androidx.core.content.FileProvider
import java.io.File

fun uriForExport(
    context: Context,
    exportFile: File
): Uri {
    return FileProvider.getUriForFile(
        context,
        context.packageName + ".noteexports",
        exportFile
    )
}
~~~

Điều kiện:

1. `context.packageName + ".noteexports"` **trùng với `android:authorities` sau Manifest merge**.
2. `exportFile` nằm trong thư mục cho phép ở XML: `cacheDir/share/note_exports/`.
3. File đã tồn tại và ghi xong; đừng phát URI khi coroutine xuất còn chạy.
4. File sẽ được ứng dụng giữ đủ lâu để người nhận đọc qua ContentResolver.
5. Dữ liệu trong file đúng nội dung người dùng đã cho phép, không phải một file tùy ý chỉ vì nó nằm trong root được khai báo.

Nếu authority không khớp hoặc đường dẫn không thuộc paths, `getUriForFile` có thể ném exception; xử lý như **lỗi cấu hình/không thể chuẩn bị chia sẻ**, không “sửa” bằng cách công khai private directory hay đổi sang `Uri.fromFile`.

### Vì sao không ghép URI bằng String?

Không nên:

~~~kotlin
// PHẢN VÍ DỤ: tự đoán URI, không có provider mapping.
val uri = Uri.parse(
    "content://com.example.studynotes.noteexports/" +
        file.absolutePath
)
~~~

FileProvider sử dụng chiến lược ánh xạ root/path theo cấu hình, chuẩn hóa/encode URI và xử lý quyền. Đường dẫn trên filesystem không phải format public mà code khác được tự suy luận.

## 9. Cấp quyền đọc qua `ACTION_SEND`, `EXTRA_STREAM` và `ClipData`

Khi đã có URI hợp lệ, tạo Intent cho Android Sharesheet:

~~~kotlin
import android.app.Activity
import android.content.ClipData
import android.content.Intent
import android.net.Uri

fun openShareSheet(
    activity: Activity,
    exportUri: Uri
) {
    require(exportUri.scheme == "content")

    val send = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_STREAM, exportUri)

        // ClipData giúp hệ thống nhận biết URI cần cấp grant,
        // đặc biệt hữu ích khi hỗ trợ các Android version cũ.
        clipData = ClipData.newRawUri(
            "Ghi chú được chia sẻ",
            exportUri
        )

        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    val chooser = Intent.createChooser(
        send,
        "Chia sẻ ghi chú bằng"
    ).apply {
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    activity.startActivity(chooser)
}
~~~

**Tại sao đủ cả ba trường?**

| Thành phần | Vai trò |
| --- | --- |
| `ACTION_SEND` | Gửi một mục dữ liệu cho ứng dụng khác |
| `type = "text/plain"` | MIME khớp với bytes của file văn bản |
| `EXTRA_STREAM` | Chuyển URI của nội dung được gửi |
| `ClipData` | Đặt URI vào trường hệ thống có thể sử dụng khi cấp grant |
| `FLAG_GRANT_READ_URI_PERMISSION` | Cấp quyền đọc tạm qua Intent cho bên nhận |
| `Intent.createChooser` | Cho người dùng lựa chọn ứng dụng nhận, không tự chọn một app lạ |

**`FLAG_GRANT_READ_URI_PERMISSION` không phải permission ghi vào file.** Không thêm `FLAG_GRANT_WRITE_URI_PERMISSION` trừ khi chức năng thực sự yêu cầu và được thiết kế kỹ; với bản xuất TXT chỉ đọc, write grant là không cần thiết.

**Gửi một file không phải gửi text inline:** `EXTRA_TEXT` là chuỗi nội dung trực tiếp, còn `EXTRA_STREAM` là URI của tệp. Khi mục tiêu là chia sẻ **tệp**, sử dụng `EXTRA_STREAM` và MIME chuẩn. Có thể thêm `EXTRA_SUBJECT` nếu phù hợp ứng dụng nhận, nhưng tránh đưa tiêu đề ghi chú nhạy cảm vào extras khi người dùng không dự định chia sẻ thông tin đó.

### Bên nhận thực sự đọc file như thế nào?

Ứng dụng nhận `content://` URI không được dùng `File(uri.path)`. Khi được hệ thống cấp quyền tạm, nó có thể:

~~~kotlin
import android.content.Context
import android.net.Uri

fun readSharedText(
    context: Context,
    uri: Uri
): String {
    require(uri.scheme == "content")
    val stream = requireNotNull(
        context.contentResolver.openInputStream(uri)
    )
    return stream.bufferedReader(Charsets.UTF_8).use { it.readText() }
}
~~~

Ví dụ này chỉ minh họa cơ chế ContentResolver. Với file không tin cậy nhận từ ứng dụng khác, production phải **giới hạn số byte, kiểm loại nội dung, xử lý SecurityException/IOException và tránh đọc toàn file không giới hạn vào RAM**. Đối với ứng dụng gửi, không có nghĩa mọi ứng dụng nhận đều tuân theo cùng mã; một số ứng dụng có thể không xử lý MIME cụ thể.

## 10. Quyền URI tạm thời sống bao lâu và cần thu hồi ra sao?

Grant được cấp bằng **Intent URI permission flags** là **quyền truy cập tạm do Android quản lý**, gắn với việc xử lý intent/hoạt động nhận phù hợp. Quyền này không tự chuyển thành quyền đọc mọi file của provider và không phải một **persistable SAF grant**.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Study Notes
    participant P as FileProvider
    participant A as Android
    participant R as Ứng dụng nhận

    U->>S: Nhấn Chia sẻ note-17
    S->>S: Ghi xong file private export
    S->>P: getUriForFile(export)
    P-->>S: content URI
    S->>A: ACTION_SEND + URI + READ GRANT
    A->>U: Chọn ứng dụng nhận
    U->>A: Chọn ứng dụng R
    A->>R: Intent + grant tạm
    R->>P: openInputStream(content URI)
    P-->>R: Chỉ bytes file đã cấp
    R-->>U: Hiển thị/nhập nội dung
    Note over A,R: Quyền tạm được hệ thống quản lý theo vòng đời thành phần nhận
~~~

### Những điều cần phân biệt

- **Grant**: cho phép app nhận mở URI cụ thể, thường trong vòng đời hoạt động nhận theo cơ chế Android; không phải một con số phút cố định mà sender có thể tự dự đoán.
- **File**: bản tạm do Study Notes tạo ra vẫn nằm trên đĩa của Study Notes cho tới khi app/hệ thống xóa. Quyền hết hạn không tự đồng nghĩa file biến mất.
- **Bản sao của người nhận**: sau khi đọc, app nhận có thể đã tạo một bản copy của riêng mình; thu hồi quyền URI không thể thu hồi bản copy đó.
- **Persistable URI permission**: khả năng giữ quyền lâu hơn khi provider/Intent hỗ trợ, thường trong **Storage Access Framework**. Không cố gọi `takePersistableUriPermission()` lên FileProvider URI và giả định sẽ thành công.
- **Quyền đọc shared storage**: `READ_MEDIA_IMAGES`, `READ_EXTERNAL_STORAGE` hoặc `MANAGE_EXTERNAL_STORAGE` không cần cho thao tác share **một file thuộc cache riêng của chính app**.

### Có cần gọi `grantUriPermission` thủ công không?

Đối với luồng **ACTION_SEND** có URI, ClipData và `FLAG_GRANT_READ_URI_PERMISSION`, cách cấp grant qua Intent thường là đủ. `Context.grantUriPermission(targetPackage, uri, flags)` là API cấp grant cụ thể cho một package trong các trường hợp đặc biệt cần thiết; nó đòi hỏi quản lý target/thu hồi riêng, không nên tự cấp cho mọi ứng dụng có thể nhận.

**Không enumerating tất cả packages rồi cấp quyền từng app** chỉ vì muốn hiển thị Android Sharesheet. Nó mở rộng phạm vi người có thể đọc URI trước khi người dùng lựa chọn người nhận.

### Có nên revoke URI ngay sau khi mở Sharesheet?

**Không.** Việc gọi `revokeUriPermission` hoặc xóa file ngay sau `startActivity(chooser)` có thể làm ứng dụng nhận không kịp đọc. Người nhận có thể đọc muộn trong vòng đời hoạt động được cấp; launcher không đảm bảo app nhận đã mở/đọc xong.

Khi cần chủ động thu hồi các grant được cấp thủ công, ứng dụng có thể dùng `revokeUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)` ở một thời điểm do chính sách quản lý, nhưng phải hiểu rằng việc thu hồi **không hủy nội dung đã copy**. Với share qua Intent thông thường, ưu tiên grant tạm do hệ thống quản lý; app cần chính sách dọn bản xuất phù hợp và không tự đặt một timeout cố định làm chắc chắn “đã đọc xong”.

## 11. Compose và ViewModel: chia sẻ theo sự kiện người dùng

Trong ứng dụng dùng **Jetpack Compose**, hãy tách ba trách nhiệm: UI nhận sự kiện `Share`, use case đọc ghi chú đúng chủ sở hữu và chuẩn bị tệp, còn **Activity đang ở foreground** mở Sharesheet. Không được khởi chạy Intent trong mỗi lần recomposition.

~~~mermaid
flowchart LR
    U["Nhấn Chia sẻ note-17"] --> C["Compose onClick"]
    C --> V["ViewModel / Share use case"]
    V --> P{"Đủ quyền xuất scope-A?"}
    P -->|Không| X["Báo lỗi, không tạo tệp"]
    P -->|Có| R["Repository đọc snapshot Room"]
    R --> F["Dispatchers.IO: ghi file private"]
    F --> Q{"Scope vẫn hợp lệ?"}
    Q -->|Không| Z["Bỏ yêu cầu, dọn bản xuất"]
    Q -->|Có| I["FileProvider URI + Sharesheet"]
    I --> B["App nhận: grant READ tạm"]
~~~

Một Composable tối giản:

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ShareNoteButton(
    accountScopeKey: String,
    noteId: String,
    onShareClick: (scope: String, noteId: String) -> Unit
) {
    Button(
        onClick = {
            onShareClick(accountScopeKey, noteId)
        }
    ) {
        Text("Chia sẻ ghi chú")
    }
}
~~~

`onShareClick` là một callback **từ sự kiện click**, không phải mã chạy khi Compose dựng UI. Bản thực tế nên disable nút lúc `prepareShare` đang xử lý và thông báo thành công/lỗi rõ.

### Coordinator kiểm tra scope trước và sau I/O

~~~kotlin
import android.app.Activity
import kotlinx.coroutines.CancellationException
import java.io.File

interface SelectedAccountReader {
    suspend fun selectedScope(): String
}

sealed interface ShareOutcome {
    data object ChooserOpened : ShareOutcome
    data object ScopeChanged : ShareOutcome
    data object Failed : ShareOutcome
}

class NoteShareCoordinator(
    private val exporter: NoteTextExporter,
    private val accountReader: SelectedAccountReader,
    private val policy: NoteExportPolicy
) {
    suspend fun share(
        activity: Activity,
        scopeKey: String,
        noteId: String
    ): ShareOutcome {
        if (accountReader.selectedScope() != scopeKey) {
            return ShareOutcome.ScopeChanged
        }

        var export: File? = null
        var launched = false
        try {
            export = exporter.prepareShare(scopeKey, noteId)

            // Người dùng có thể chuyển sang B khi đang ghi A.
            if (accountReader.selectedScope() != scopeKey) {
                return ShareOutcome.ScopeChanged
            }

            policy.requireCanExport(scopeKey)
            val uri = uriForExport(activity, export)
            openShareSheet(activity, uri)
            launched = true
            return ShareOutcome.ChooserOpened
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: Exception) {
            // Phân loại exception thực tế ở data/UI layer.
            // Không log nội dung ghi chú hoặc raw URI.
            return ShareOutcome.Failed
        } finally {
            // Chỉ xóa khi chắc chắn CHƯA launch chooser.
            if (!launched) {
                export?.delete()
            }
        }
    }
}
~~~

Mẫu này dùng `NoteTextExporter`, `uriForExport` và `openShareSheet` đã định nghĩa ở mục 7–9. Khi tích hợp, foreground controller gọi `share` trong coroutine của lifecycle sau click, và chỉ gọi khi Activity đủ điều kiện hiển thị. Nếu user chuyển account ngay sau lần kiểm tra cuối, coordinator cần ràng buộc chính sách tới thời điểm phát Intent và khóa/cancel sự kiện share theo session. Nếu việc thu hồi quyền xảy ra đồng thời, hệ thống cần một authorization fence hoặc cơ chế đồng bộ ở domain layer; hai lần `if` không tự giải quyết mọi race.

**Cảnh báo quan trọng:** `ChooserOpened` **không** có nghĩa bên nhận đã đọc/lưu tệp. Nếu người dùng hủy Sharesheet, đó không phải lỗi Save hay lỗi đồng bộ, và không nên tự mở chooser lại.

### Không mở chooser lặp sau rotation/recomposition

Nếu lưu `exportUri` vào `StateFlow` mãi mãi, màn UI được tạo lại sau xoay có thể khởi chạy Intent lần hai. Nên sử dụng **one-shot UI event** hoặc foreground callback với tiêu chí xử lý một lần, thay vì:

~~~kotlin
// PHẢN VÍ DỤ: state cũ có thể bị xử lý lại khi recreate.
LaunchedEffect(viewModel.shareState.value) {
    viewModel.shareState.value.exportUri?.let { uri ->
        openShareSheet(activity, uri)
    }
}
~~~

Đối với dữ liệu riêng tư, mở Sharesheet bất ngờ là lỗi UX và có thể dẫn tới chia sẻ ngoài ý muốn.

## 12. Quản lý vòng đời bản xuất và dọn file an toàn

`cacheDir/share/note_exports/` chứa bản sao tạm. **Android có thể dọn cache**, nhưng không có cam kết hệ thống xóa file ngay sau khi người nhận đọc xong; vì vậy ứng dụng cần một chính sách riêng.

**Không xóa file ngay sau `startActivity(chooser)`.** Ví dụ:

~~~text
10:00:00 Study Notes tạo note-xyz.txt
10:00:01 Gọi startActivity(chooser), rồi xóa file ngay
10:00:03 App nhận mở ContentResolver.openInputStream(uri)
10:00:03 File đã biến mất → chia sẻ lỗi
~~~

Trong thực tế, không có callback chung đáng tin cậy từ Android Sharesheet cho biết **mọi ứng dụng nhận đã copy xong bytes**. Một chính sách hợp lý thường gồm:

1. Tệp xuất phải là **bản có thể tái tạo** từ Room, không phải bản dữ liệu duy nhất.
2. Giữ nó trong một khoảng retention do sản phẩm quyết định và kiểm thử, **không tuyên bố thời hạn đó bảo đảm tất cả app đã đọc xong**.
3. Cleanup các bản thực sự cũ ở lần chạy sau hoặc bằng công việc nền được điều phối, **không cleanup file đang chia sẻ**.
4. Nếu Android dọn cache trước khi app nhận đọc, có đường để người dùng xuất/chia sẻ lại.
5. Trên logout, chặn chia sẻ mới, dọn bản xuất cũ theo quyền riêng tư của sản phẩm; không thể thu hồi những bản sao app nhận đã lưu.

Mẫu cleanup best effort:

~~~kotlin
import android.content.Context
import java.io.File

fun cleanupExpiredNoteExports(
    context: Context,
    nowMillis: Long,
    retentionMillis: Long
): Int {
    require(retentionMillis > 0L)
    val folder = File(context.cacheDir, "share/note_exports")
    val entries = folder.listFiles() ?: return 0
    var deleted = 0

    for (file in entries) {
        if (!file.isFile) continue
        if (!file.name.startsWith("note-")) continue
        if (!file.name.endsWith(".txt")) continue

        val age = nowMillis - file.lastModified()
        if (age >= retentionMillis && age >= 0L) {
            if (file.delete()) deleted++
        }
    }
    return deleted
}
~~~

`retentionMillis` là **quyết định sản phẩm**, không có một số phút mặc định chính thức phù hợp với mọi app nhận. Mẫu trên không kiểm file đang được bên nhận mở; production có thể cần metadata chia sẻ/active-session và chính sách cleanup chặt hơn. Nếu tệp phải sống qua tác vụ lâu dài và không thể tái tạo, cân nhắc `filesDir/exports` với `<files-path>` hẹp và dọn theo vòng đời cụ thể, không dùng cache như nơi lưu duy nhất.

**Phân biệt:** thu hồi `revokeUriPermission` điều chỉnh quyền mở URI trong tương lai; xóa file loại bỏ bản xuất trên máy gửi; **không cách nào lấy lại bytes mà app nhận đã sao chép**.

## 13. Khi nào dùng FileProvider, SAF, MediaStore hoặc EXTRA_TEXT?

| Yêu cầu | API phù hợp | Vì sao |
| --- | --- | --- |
| Gửi một file TXT/PDF riêng qua email/chat | **FileProvider + ACTION_SEND** | Cho ứng dụng nhận đọc URI trong phạm vi quyền tạm |
| Người dùng muốn bản xuất lâu dài tại vị trí tự chọn | **SAF ACTION_CREATE_DOCUMENT** | Người dùng chọn đích, app ghi qua ContentResolver |
| Xuất ảnh/video vào thư viện chung | **MediaStore** theo loại media | Dữ liệu vào shared collection |
| Nhập tài liệu từ provider khác | **SAF ACTION_OPEN_DOCUMENT** | App được URI từ lựa chọn người dùng |
| Chọn ảnh/video để đính kèm | **Photo Picker** | Chỉ cấp media được chọn |
| Gửi text rất ngắn, không cần tệp | `ACTION_SEND + EXTRA_TEXT` | Chuyển chuỗi trực tiếp, không dùng FileProvider |
| Mở PDF tạm bằng ứng dụng xem | **FileProvider + ACTION_VIEW** | Grant đọc URI của PDF |
| Đồng bộ nội dung note lên server | **Repository + HTTPS/WorkManager** | HTTP API server không truy cập trực tiếp content:// URI |

**FileProvider không phải API xuất vĩnh viễn.** Một URI FileProvider vẫn trỏ tới tệp riêng của app gửi. Khi người dùng muốn tài liệu nằm lâu dài trong Downloads/cloud, dùng SAF hay API shared storage thích hợp.

**SAF persistable URI grant khác grant FileProvider.** `takePersistableUriPermission()` chỉ hợp lệ khi provider và intent cho phép quyền giữ lâu dài; không gọi nó lên FileProvider URI rồi cho rằng sẽ thành công.

## 14. Biến thể: ACTION_VIEW và gửi nhiều ghi chú

### Mở một file PDF thực sự

~~~kotlin
import android.app.Activity
import android.content.Intent
import android.net.Uri

fun openExportedPdf(
    activity: Activity,
    uri: Uri
) {
    val intent = Intent(Intent.ACTION_VIEW).apply {
        setDataAndType(uri, "application/pdf")
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    activity.startActivity(
        Intent.createChooser(intent, "Mở PDF bằng")
    )
}
~~~

**Không đổi đuôi `.txt` thành `.pdf` rồi khai MIME `application/pdf`.** Content phải là PDF hợp lệ, file phải được cấu hình trong FileProvider paths, và app nhận phải được grant đọc.

### Gửi nhiều file bằng ACTION_SEND_MULTIPLE

~~~kotlin
import android.app.Activity
import android.content.ClipData
import android.content.Intent
import android.net.Uri
import java.util.ArrayList

fun shareMultipleTextFiles(
    activity: Activity,
    uris: List<Uri>
) {
    require(uris.isNotEmpty())
    require(uris.all { it.scheme == "content" })

    val clip = ClipData.newRawUri(
        "Ghi chú 1",
        uris.first()
    )
    for (uri in uris.drop(1)) {
        clip.addItem(ClipData.Item(uri))
    }

    val send = Intent(Intent.ACTION_SEND_MULTIPLE).apply {
        type = "text/plain"
        putParcelableArrayListExtra(
            Intent.EXTRA_STREAM,
            ArrayList(uris)
        )
        clipData = clip
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    activity.startActivity(
        Intent.createChooser(send, "Chia sẻ ghi chú")
    )
}
~~~

Mọi URI phải tương ứng file hợp lệ **mà người dùng đã chủ động chọn chia sẻ**. Không tự lấy toàn bộ thư mục export, ghi chú của tài khoản khác hoặc tệp chứa token làm danh sách chỉ vì API hỗ trợ nhiều file. Grant đọc vẫn phải có phạm vi hẹp, không cấp WRITE nếu chỉ cần xem/nhận bản sao.

## 15. Các rủi ro bảo mật cần kiểm trước khi phát hành

### 15.1. Tên file và path traversal

~~~kotlin
// PHẢN VÍ DỤ: userProvidedTitle có thể chứa ../ hoặc slash.
val unsafe = File(
    context.cacheDir,
    "share/note_exports/$userProvidedTitle.txt"
)
~~~

Dùng `File.createTempFile("note-", ".txt", directory)` từ một thư mục cố định để tránh title nhạy cảm trong filename và ngăn người dùng chọn đường dẫn bất kỳ. Nếu phải xuất file có tên dễ đọc, tạo tên từ ID/sanitized title, kiểm độ dài và canonical path, không dùng input trực tiếp làm path.

### 15.2. XML paths quá rộng

`<root-path path="/">` hoặc `<files-path path=".">` khiến bug trong code cấp URI có thể vô tình đưa database backup, token storage hoặc file riêng khác ra ngoài. Giữ `cache-path` ở **một thư mục con dành riêng cho bản xuất**. `android:exported="false"` không phải lý do để bỏ kiểm phạm vi path.

### 15.3. Chia sẻ sai chủ tài khoản

Nếu cả A và B đều có `note-17`, một query theo noteId đơn lẻ có thể xuất sai nội dung. Query phải có `accountScopeKey`, kiểm local unlock và policy đọc/xuất. Nếu user chuyển A → B trong lúc chuẩn bị file, không được mở Sharesheet của A trên màn B khi policy không cho phép.

### 15.4. URI grant rộng quá mức

Không cấp `FLAG_GRANT_WRITE_URI_PERMISSION` nếu chỉ cần gửi nội dung. Không dùng `Context.grantUriPermission` cho danh sách tất cả ứng dụng có thể nhận; grant qua Intent và chooser thường đủ. Không dùng storage permission rộng để chữa lỗi provider.

### 15.5. Lộ dữ liệu qua tên file, extras và telemetry

Không log content ghi chú, token, path đầy đủ hoặc URI có định danh nhạy cảm. Không đặt tiêu đề ghi chú riêng tư vào tên tệp hoặc `EXTRA_SUBJECT` nếu chưa có chủ ý chia sẻ. Nếu cần phân tích lỗi, dùng nhóm sự kiện như `NOTE_SHARE_EXPORT_FAILED` hoặc `NOTE_SHARE_CHOOSER_OPENED`, không dump Intent/extras.

### 15.6. Bản sao của ứng dụng nhận

Ứng dụng nhận có thể lưu file vào cloud hoặc gửi tiếp cho người khác. `FileProvider` **không** kiểm soát hoạt động của app nhận sau khi đã đọc bytes. Với ghi chú nhạy cảm, nên cho preview và cảnh báo rõ trước khi người dùng chọn chia sẻ.

### 15.7. Lỗi quyền không phải lý do xin all-files access

Một lỗi `SecurityException` khi app nhận mở URI có thể do thiếu grant, hết grant hoặc provider/config sai. Không tự xin `MANAGE_EXTERNAL_STORAGE`, `READ_MEDIA_IMAGES` hoặc `READ_EXTERNAL_STORAGE` cho app gửi để “sửa”. Kiểm `ClipData`, Intent flags, authority, XML paths và tệp còn tồn tại.

### 15.8. Không nhầm “chia sẻ offline” và “đồng bộ offline”

Chia sẻ tệp cục bộ không cần mạng nếu dữ liệu có trong Room và policy cho phép. Nhưng:
- không tự đánh dấu `syncedLocalRevision` đã được server ACK;
- không chuyển nội dung sang server;
- không tự tạo backup vĩnh viễn;
- không cho phép bỏ qua account/biometric policy;
- không thể giao một URI FileProvider cho server HTTPS rồi yêu cầu server đọc như một URL.

## 16. Trạng thái giao diện và xử lý lỗi

| Sự kiện | Trải nghiệm phù hợp |
| --- | --- |
| Người học bấm Share | Bắt đầu prepare, có thể disable nút khi đang tạo tệp |
| Room không có ghi chú theo account | Không mở chooser; báo không tìm thấy |
| Account không được quyền xuất | Chặn và giải thích, không tạo file |
| Cache đầy/IO lỗi | Báo lỗi chuẩn bị tệp, không cấp URI |
| File ở ngoài XML root | Báo cấu hình chưa hợp lệ, không mở root rộng |
| Authority sai | Sửa Manifest/provider, không quay về file:// |
| Không có app nhận xử lý MIME | Thông báo hoặc xử lý ActivityNotFoundException |
| Chooser mở thành công | Có thể báo “Đã mở trình chia sẻ”, **không báo người nhận đã nhận thành công** |
| Người dùng hủy chooser | Không tự mở lại; giữ nội dung Room và sync state |
| App nhận đọc file chậm | Không xóa file ngay sau startActivity |
| Cache bị dọn trước khi bên nhận đọc | Người dùng có thể xuất/chia sẻ lại |
| UI đổi account khi đang chuẩn bị | Không phát intent chứa ghi chú của account cũ |
| Logout sau khi đã cấp quyền | Thực thi policy dọn/hạn chế grant trong tương lai, không thể thu hồi bản copy |
| WorkManager đang đồng bộ | Share không tự thay đổi trạng thái pending/synced |

**`ChooserOpened` không phải ACK nghiệp vụ**: người nhận có thể hủy, từ chối hoặc copy file theo cách riêng. Sự kiện chia sẻ cũng không phải `Result.success()` của WorkManager.

## 17. Đặt đúng vị trí trong kiến trúc offline-first

~~~mermaid
flowchart TD
    U["Compose: note-17"] --> V["ViewModel / UseCase"]
    V -->|"Save"| R["Repository"]
    R --> D[("Room notes + outbox")]
    D --> UI["Room Flow → ViewModel → Compose"]
    V -->|"Share action"| P["Check scope + export policy"]
    P --> E["Ghi file private trong cacheDir"]
    E --> FP["FileProvider content URI"]
    FP --> AS["ACTION_SEND + READ URI GRANT"]
    AS --> RX["Ứng dụng nhận đọc bản xuất"]
    D -->|"Pending operations"| W["WorkManager"]
    W <-->|"Authorized HTTPS"| S["Server"]
    W -->|"ACK/merge hợp lệ"| D
~~~

| Hành động | Mốc được xác nhận | Phạm vi |
| --- | --- | --- |
| **Save** | Room transaction commit | Nội dung ghi chú cục bộ |
| **Share** | Bản xuất xong và foreground mở Sharesheet | URI tệp được cấp grant tạm cho app nhận |
| **Export permanent** | Đã ghi qua SAF/MediaStore vào đích người dùng chọn | Bản chia sẻ/lưu lâu dài do người dùng quản lý |
| **Sync** | Server ACK operation + Room commit | Dữ liệu của app trên server |

Với một note offline, có thể **đã lưu cục bộ**, **còn pending sync** và **đã mở Sharesheet** — ba trạng thái này đều đúng cùng lúc. Không gộp chúng vào Boolean `isSaved` hoặc `isShared`.

**WorkManager không phải nơi tự mở Sharesheet.** Nếu một Worker chuẩn bị tài liệu để người dùng gửi về sau, hãy đợi action foreground hợp lệ để phát Intent có grant; không tự chọn app nhận khi người dùng chưa yêu cầu.

## 18. Checklist privacy với bản xuất và phiên tài khoản

1. Tệp export chỉ chứa trường mà người dùng dự định chia sẻ, không có token/outbox/revision nội bộ.
2. Mỗi Share action gắn với account scope và note ID, không đọc note khác owner.
3. Local unlock và quyền export được kiểm trước khi chuẩn bị file và ngay trước khi chia sẻ.
4. Tệp ở một folder private hẹp, FileProvider chỉ có root tương ứng.
5. URI được tạo bằng `FileProvider.getUriForFile`, không tự ghép String.
6. Intent có MIME đúng, `EXTRA_STREAM`, `ClipData` và grant READ.
7. Không cấp WRITE, không cấp grant cho tất cả packages chỉ để mở chooser.
8. Dữ liệu chứa thông tin riêng tư có preview/xác nhận thích hợp.
9. Sau logout, ngừng cấp URI mới; file cũ được dọn theo policy và không hứa thu hồi các bản copy đã gửi.
10. Không dọn bản xuất ngay khi mở chooser; có thời hạn giữ/dọn được test trên app nhận.
11. Không log nội dung, Bearer token, tên file nhạy cảm hoặc URI định danh.
12. Không phụ thuộc vào mạng/server để gửi bản ghi đã lưu local nếu policy cho phép.
13. Không nhầm chọn Share với Server ACK hoặc permanent export.
14. Khi nhập file nhận từ ngoài, hạn chế byte, validate MIME/data và xử lý lỗi quyền riêng.
15. Thử trên nhiều Android API và thiết bị thật, không suy một emulator đủ bao phủ.

## 19. Kiểm thử FileProvider: file hợp lệ và root bị từ chối

Test nội bộ của ứng dụng gửi phải chứng minh được hai điều: tệp thuộc thư mục XML được cấp URI `content://` và tệp ngoài root bị từ chối. Các test đó **chưa** kiểm tra permission của một ứng dụng nhận khác package.

Ví dụ instrumented JUnit dùng AndroidX Test:

~~~kotlin
import android.content.Context
import androidx.core.content.FileProvider
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

@RunWith(AndroidJUnit4::class)
class NoteFileProviderTest {

    private val context: Context
        get() = ApplicationProvider
            .getApplicationContext<Context>()

    private fun authority(): String =
        context.packageName + ".noteexports"

    @Test
    fun allowedExportHasContentUriAndCorrectText() {
        val dir = File(
            context.cacheDir,
            "share/note_exports"
        )
        check(dir.isDirectory || dir.mkdirs())
        val file = File.createTempFile("note-", ".txt", dir)

        try {
            file.writeText("Kotlin Flow và Room", Charsets.UTF_8)
            val uri = FileProvider.getUriForFile(
                context,
                authority(),
                file
            )

            assertEquals("content", uri.scheme)
            assertEquals(authority(), uri.authority)

            val actual = requireNotNull(
                context.contentResolver.openInputStream(uri)
            ).bufferedReader(Charsets.UTF_8).use {
                it.readText()
            }
            assertEquals("Kotlin Flow và Room", actual)
        } finally {
            file.delete()
        }
    }

    @Test
    fun fileOutsideDeclaredRootIsRejected() {
        val privateFile = File(
            context.filesDir,
            "not-for-sharing.txt"
        )
        try {
            privateFile.writeText("Không chia sẻ")
            try {
                FileProvider.getUriForFile(
                    context,
                    authority(),
                    privateFile
                )
                fail("File ngoài XML root phải bị từ chối")
            } catch (_: IllegalArgumentException) {
                // PASS: không thuộc cache-path cho phép.
            }
        } finally {
            privateFile.delete()
        }
    }
}
~~~

Hai test dựa vào provider/Manifest thật của ứng dụng, nên chạy khi AndroidX Core và AndroidX Test đã được cấu hình. Test thứ nhất sử dụng `ContentResolver` trong **cùng package sở hữu provider**, không chứng minh grant READ cấp cho bên nhận đã hoạt động.

### Kiểm thử liên ứng dụng mới chứng minh URI grant

Cần một **APK nhận thử nghiệm** có package khác sender, với Activity xử lý `ACTION_SEND`. Kiểm:

1. Sender tạo file `note-fixture.txt` hợp lệ, gửi Intent với `EXTRA_STREAM`, `ClipData` và `FLAG_GRANT_READ_URI_PERMISSION`. Receiver gọi `contentResolver.openInputStream(uri)` và đọc đúng bytes.
2. Receiver được trao URI fixture nhưng **không có grant tương ứng**; truy cập phải bị hệ thống từ chối. Test phải phân biệt lỗi permission với lỗi file không tồn tại.
3. Receiver có grant cho một tệp, không tự được mở **một tệp khác** trong thư mục private chỉ bằng cách đoán tên URI.
4. Khi sender xóa file export đúng chính sách, bên nhận không thể đọc lại bytes từ file đã bị xóa; tuy vậy **bản sao đã lưu bên nhận vẫn có thể tồn tại**.
5. Kiểm thử trên các Android API/targetSdk và các app nhận mà sản phẩm hỗ trợ; không chỉ một emulator.

Một test giả lập `grantUriPermission` bằng cách gọi ContentResolver trong **chính app gửi** không thay thế test thực sự khác UID/package.

## 20. Ma trận kiểm thử luồng chia sẻ

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Người dùng nhấn Share note-17 ở scope-A | Xuất đúng snapshot note của A |
| T02 | Room không có note theo owner | Không mở Sharesheet |
| T03 | Account chưa mở khóa hoặc không được export | Từ chối trước khi tạo URI |
| T04 | UI đổi A sang B trong khi prepare | Không mở Sharesheet A trên B |
| T05 | Cache đầy/IO error | Không share file ghi dở |
| T06 | Tạo tệp bằng title chứa `../` | Không dùng input làm path |
| T07 | File nằm đúng `cacheDir/share/note_exports` | FileProvider cấp content URI |
| T08 | File nằm trong `filesDir` ngoài XML root | `getUriForFile` bị từ chối |
| T09 | Authority Kotlin khác Manifest | Báo cấu hình sai; không fallback `file://` |
| T10 | Manifest `exported=false` | Bên khác không tự truy cập không có grant |
| T11 | XML có root quá rộng | Code review/test phát hiện cấu hình |
| T12 | Intent có URI và READ flag | Receiver đọc đúng một file |
| T13 | Thiếu grant flag | Integration test phát hiện lỗi đọc |
| T14 | Có ClipData và EXTRA_STREAM | URI được chuyển đúng qua Sharesheet |
| T15 | Receiver chỉ biết URI, không có grant | Không đọc được file riêng |
| T16 | Receiver có grant cho A, đoán file khác | Không đọc được file ngoài quyền |
| T17 | MIME text/plain đúng bytes TXT | Receiver nhận đúng loại dữ liệu |
| T18 | MIME PDF nhưng bytes chỉ là TXT | Bài test phát hiện sai format |
| T19 | Không có ứng dụng nhận | UI xử lý ActivityNotFoundException nếu phát sinh |
| T20 | Người dùng hủy Sharesheet | Không báo đã gửi thành công |
| T21 | Sender xóa file ngay sau chooser | Test cho thấy receiver đọc muộn có thể lỗi |
| T22 | Cleanup bản xuất cũ | Không xóa note gốc Room |
| T23 | Android dọn cache trước khi nhận | Cho phép export lại |
| T24 | URI grant tạm đã hết | Receiver không mặc định giữ quyền đọc |
| T25 | Chia sẻ khi offline | Không cần HTTP nếu Room/policy đủ điều kiện |
| T26 | WorkManager còn R1 pending | Share không tự đánh dấu synchronized |
| T27 | A và B có note-17 trùng ID | Không xuất nhầm dữ liệu giữa tài khoản |
| T28 | Hai lần recomposition | Không tự mở chooser hai lần |
| T29 | Chia sẻ nhiều file | Mọi URI phải được phép và được user chọn |
| T30 | Grant WRITE không cần thiết | Code review loại bỏ |
| T31 | Logout sau share | Ngừng share mới, không hứa xóa bản copy của receiver |
| T32 | Nội dung rất lớn | Stream/giới hạn dung lượng, không gây OOM |
| T33 | TalkBack và font scale lớn | Nút và trạng thái rõ, dùng được |
| T34 | Telemetry/Logcat | Không ghi token, raw URI, nội dung ghi chú |

**Chia theo lớp:** unit test cho business policy và xử lý tên; instrumented test cho FileProvider root/URI; cross-app test cho grant; Compose UI test cho click, cancel, đổi account; storage test cho cache và cleanup; review bảo mật cho Manifest, permissions và dữ liệu được chọn xuất.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gửi `Uri.fromFile(file)` | Receiver không có quyền, có thể bị chặn | `FileProvider.getUriForFile` |
| Receiver dùng `File(uri.path)` | Content URI không phải đường dẫn tệp | `ContentResolver.openInputStream` |
| `android:exported=true` để “sửa lỗi” | Mở bề mặt provider không cần thiết | `exported=false` + grant qua Intent |
| XML `root-path path="/"` | Có thể cấp file nhạy cảm ngoài ý muốn | Chỉ thư mục export hẹp |
| Filename lấy nguyên title | Lộ dữ liệu/path traversal | Tên ngẫu nhiên đã validate |
| Authority sai | Provider không tìm thấy | Dùng applicationId và packageName nhất quán |
| File nằm ngoài paths XML | Không tạo được URI | Sửa chính thư mục export |
| Thiếu `FLAG_GRANT_READ_URI_PERMISSION` | Receiver bị từ chối | Thêm grant READ |
| Thiếu `ClipData` | Grant trên một số API kém tương thích | Đưa URI vào ClipData |
| Cấp WRITE cho file chỉ đọc | Quyền không cần thiết | Chỉ cấp READ |
| Cấp grant thủ công cho mọi package | Mở rộng người có thể đọc | Dùng Sharesheet và URI grant |
| Xóa file ngay sau Sharesheet | App nhận mở trễ bị lỗi | Cleanup theo chính sách |
| Không bao giờ dọn file tạm | Tích tụ bản sao ghi chú riêng tư | Cleanup định kỳ |
| Xem cache là bản lưu vĩnh viễn | Có thể bị Android xóa | Nguồn gốc ở Room |
| ChooserOpened = file đã gửi thành công | Báo sai, sender không có ACK | Chỉ báo đã mở chooser |
| Gọi chia sẻ trong thân Compose | Chia sẻ lặp qua recomposition | Click event/one-shot flow |
| Chia sẻ scope A khi UI đã sang B | Rò dữ liệu chéo tài khoản | Kiểm owner và session |
| Export cả NoteEntity | Lộ revision/token/metadata | Chỉ xuất những trường được phép |
| Xin `MANAGE_EXTERNAL_STORAGE` | Quyền quá rộng, không giải quyết lỗi provider | FileProvider + read grant |
| Log raw URI/note text | Rò thông tin qua diagnostics | Telemetry đã giảm dữ liệu |
| Coi Share là đồng bộ server | Lệch pending outbox | WorkManager/ACK riêng |

**Thứ tự debug ngắn gọn:** kiểm file đã ghi/đóng, root XML, authority, MIME, `EXTRA_STREAM`, `ClipData`, flag READ, ứng dụng nhận và vòng đời file. Không mở quyền toàn bộ filesystem khi chỉ một bước cấu hình bị sai.

## 22. Bài thực hành: gửi note-17 an toàn

**Tình huống tự chứa:** Ứng dụng `com.example.studynotes` đang mở tài khoản `scope-A`. Hai tài khoản A và B đều có ghi chú cùng ID `note-17`, nhưng nội dung khác nhau.

| Dữ kiện | Giá trị |
| --- | --- |
| Note của A | Title “Kotlin Flow và Room”; content “Quan sát dữ liệu cục bộ bằng Flow.” |
| Note của B | Title “Kế hoạch riêng của B”; content “Không được chia sẻ từ tài khoản A.” |
| Quyền của A | Đã mở khóa local và được phép export |
| Outbox A | `R1(A)` đang PENDING vì mất mạng |
| Thư mục export | `cacheDir/share/note_exports/` |
| FileProvider authority | `com.example.studynotes.noteexports` |
| MIME | `text/plain`; nội dung UTF-8 |
| Người nhận | Ứng dụng email do người dùng chọn trong Sharesheet |

Timeline cơ sở:

~~~text
14:00  UI scope-A hiển thị note-17(A).
14:01  Người dùng bấm "Chia sẻ ghi chú".
       Repository chỉ đọc note-17 thuộc scope-A.
       Exporter ghi xong note-xyz.txt trong cacheDir.
14:02  FileProvider trả URI và Activity mở Sharesheet
       với EXTRA_STREAM, ClipData và READ grant.
14:03  Người dùng chọn ứng dụng email.
       App nhận đọc nội dung bằng ContentResolver.
14:04  Room vẫn chứa note A và R1(A) vẫn PENDING.
~~~

### Câu hỏi

1. Vẽ luồng từ Room qua file export, FileProvider, Intent đến ứng dụng nhận. Chốt kiểm quyền export nằm ở đâu?
2. Viết Manifest provider với `exported=false`, `grantUriPermissions=true`, authority đúng và metadata paths.
3. Viết XML chỉ cho phép `cacheDir/share/note_exports/`.
4. Viết Kotlin tạo tệp UTF-8 đã ghi/đóng xong; vì sao không đặt tên file bằng title thô?
5. Tạo `ACTION_SEND` gồm MIME, `EXTRA_STREAM`, `ClipData` và grant READ.
6. Vì sao không gửi `file://` hoặc yêu cầu receiver dùng `File(uri.path)`?
7. Cần xin `READ_MEDIA_IMAGES` hoặc `MANAGE_EXTERNAL_STORAGE` cho trường hợp này không?
8. Ở 14:02, có thể nói người nhận đã lưu tệp thành công chưa?
9. Ở 14:04, `R1(A)` có tự được server ACK không?
10. Thiết kế hai test: file trong root được cấp URI; file ngoài root bị từ chối.
11. Test với APK nhận khác package để chứng minh quyền URI tạm hoạt động thế nào?
12. Vì sao không xóa file ngay sau `startActivity(chooser)`? Khi nào nên cleanup?
13. Nếu selected account đổi sang B trong khi đang chuẩn bị tệp A, app nên làm gì?
14. Khi app nhận đã đọc bytes, FileProvider có thu hồi mọi bản sao không?
15. Nếu muốn lưu bản TXT vĩnh viễn trong Downloads, phải đổi sang API nào?

### Đáp án tự đối chiếu

| Thành phần | Đáp án đúng |
| --- | --- |
| Đọc dữ liệu | Repository query theo `(scope-A, note-17)` và kiểm quyền |
| Nội dung xuất | Chỉ title/content A đã chọn, không có note B/token/outbox |
| Vị trí tệp | `cacheDir/share/note_exports/note-xyz.txt` |
| XML | `<cache-path name="note_exports" path="share/note_exports/" />` |
| Manifest | Authority `${applicationId}.noteexports`, `exported=false`, `grantUriPermissions=true` |
| URI | `content://com.example.studynotes.noteexports/note_exports/note-xyz.txt` |
| Intent | `ACTION_SEND` + `EXTRA_STREAM` + `ClipData` + `text/plain` |
| Permission | `FLAG_GRANT_READ_URI_PERMISSION`, không cần WRITE |
| Receiver | `ContentResolver.openInputStream(uri)` |
| Broad storage permissions | **Không cần** |
| Sau mở chooser | Chưa có bằng chứng receiver đã lưu |
| Sau share | Outbox `R1(A)` vẫn PENDING, không tự synced |
| Cleanup | Giữ đủ lâu theo policy, không xóa ngay; dọn bản xuất cũ |
| Permanent export | **SAF ACTION_CREATE_DOCUMENT** |

**Diễn giải:** FileProvider ánh xạ URI tới file riêng có trong root cho phép; Android cấp quyền đọc URI cụ thể khi gửi qua Intent. Bên nhận không được truy cập toàn bộ private directory. Share không đồng nghĩa Save hay server sync. Khi app nhận đã sao chép dữ liệu, quyền tạm không thể thu hồi bản copy.

### Biến thể A — người dùng hủy Sharesheet

Thay bước 14:03 bằng thao tác Hủy. App không báo đã gửi, không tự mở lại chooser, không xóa ghi chú gốc và không đổi trạng thái `R1(A)`. File tạm có thể được dọn theo policy, không dọn mọi bản xuất khác vì một lần hủy.

### Biến thể B — người dùng chuyển sang scope-B khi đang export

Người dùng bấm Share trên A rồi đổi sang B trước khi file được ghi xong. Theo chính sách bài học, coordinator **không mở Sharesheet với dữ liệu A trên màn B**; dọn file chưa share và không tự lấy `note-17` của B để thay cho cùng request. Muốn chia sẻ B, cần một hành động Share mới trên B.

### Biến thể C — file nằm ngoài XML root

Code cố gửi `filesDir/secrets/private.txt` trong khi provider chỉ có `cache-path share/note_exports/`. `getUriForFile` phải từ chối. Không sửa bằng `<root-path path="/">` hay `Uri.fromFile`. Nếu phải chia sẻ thêm một loại file, xác định yêu cầu nghiệp vụ rồi cấp root hẹp riêng.

### Biến thể D — người dùng muốn lưu tài liệu vĩnh viễn

Thay “gửi ghi chú qua email” bằng “lưu note-17 thành TXT vào Downloads/cloud”. Dùng **SAF CreateDocument**, nhận URI do người dùng chọn rồi ghi nội dung qua ContentResolver; không dùng bản xuất cache của FileProvider làm bản backup lâu dài.

## 23. Checklist phát hành

| Hạng mục | Kiểm tra |
| --- | --- |
| Provider | Class/authority khớp Manifest cuối; không xung đột |
| Manifest | `exported=false`, `grantUriPermissions=true` |
| XML paths | Chỉ thư mục export, không root toàn filesystem |
| Nội dung | Không có token, outbox, dữ liệu account khác |
| File name | Không chứa title nhạy cảm hoặc `../` |
| I/O | Ghi/đóng file hoàn tất trước khi tạo URI |
| URI | `getUriForFile` tạo scheme content |
| Intent | MIME đúng, EXTRA_STREAM và ClipData |
| Grant | READ, không WRITE vô cớ |
| UI | Click rõ ràng, không chia sẻ trong recomposition |
| Account | Check scope owner và local access policy |
| Cleanup | Không xóa ngay sau chooser, có retention |
| UX | ChooserOpened khác receiver accepted |
| Đồng bộ | Share không làm outbox chuyển synced |
| Test | Root hợp lệ, root ngoài phạm vi, receiver khác package |
| Privacy | Không log content, token, URI nhạy cảm |
| Thiết bị | Test nhiều Android API và app nhận mục tiêu |
| Accessibility | Nút “Chia sẻ ghi chú” đọc được bằng TalkBack |

## 24. Tài liệu chính thức và tổng kết

- [Android Developers — Setting up file sharing](https://developer.android.com/training/secure-file-sharing/setup-sharing): FileProvider Manifest và XML shared paths.
- [Android Developers — Sharing a file](https://developer.android.com/training/secure-file-sharing/share-file): content URI, Intent và grant.
- [Android Developers — Requesting a shared file](https://developer.android.com/training/secure-file-sharing/request-file): đọc bằng ContentResolver.
- [AndroidX FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider): API, mapping root và quyền URI.
- [Android Developers — Sending simple data to other apps](https://developer.android.com/training/sharing/send): ACTION_SEND, EXTRA_STREAM, Sharesheet.
- [Android Developers — Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files): CreateDocument/OpenDocument.
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific): filesDir, cacheDir và vòng đời.
- [Android Developers — Shared storage](https://developer.android.com/training/data-storage/shared): tài liệu/media dùng chung.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices): cấp quyền tối thiểu.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu ghi chú cục bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ nền không liên quan việc chia sẻ tệp.
- [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state): sự kiện UI và recomposition.
- [Android Developers — Test apps](https://developer.android.com/training/testing): kiểm thử UI/instrumentation.

**Tổng kết:** Khi người dùng muốn gửi một file ghi chú, hãy **tạo bản xuất riêng đã ghi hoàn chỉnh**, giới hạn FileProvider trong **một folder export hẹp**, sinh URI bằng `FileProvider.getUriForFile`, rồi dùng **ACTION_SEND + EXTRA_STREAM + ClipData + quyền READ URI tạm thời**. Ứng dụng nhận được quyền đọc tệp đó, không được tự duyệt toàn bộ private storage. Không gửi `file://`, không cấp WRITE hay quyền bộ nhớ rộng, không xóa file ngay sau khi mở Sharesheet và không coi chooser là ACK nhận file hoặc đồng bộ server. Kiểm quyền tài khoản từ Room, chỉ chia sẻ theo click rõ ràng, dọn tệp theo chính sách và kiểm thử với app nhận khác package để giảm nguy cơ lộ dữ liệu.







