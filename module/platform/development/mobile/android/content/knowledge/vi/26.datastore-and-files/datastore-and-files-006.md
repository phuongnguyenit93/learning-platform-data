# Dùng Storage Access Framework để người dùng chọn tài liệu

> **Chương:** DataStore và tệp  
> **Ngữ cảnh:** Ứng dụng Android phát triển bằng Kotlin và Jetpack Compose cho phép người dùng chọn một tài liệu ghi chú từ ứng dụng Files, bộ nhớ thiết bị hoặc nhà cung cấp tài liệu đám mây. Ứng dụng cần hiển thị bản xem trước an toàn, có thể nhớ lựa chọn qua lần mở lại, nhưng không tự ý đọc toàn bộ bộ nhớ của thiết bị. Chúng ta sẽ sử dụng **Storage Access Framework (SAF)**, **Activity Result API**, **ContentResolver**, **ViewModel** và **Preferences DataStore**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tệp riêng của ứng dụng**, **MediaStore** và **Storage Access Framework**; chọn đúng cơ chế khi người dùng chủ động mở tài liệu.
2. Phân biệt **ACTION_GET_CONTENT**, **ACTION_OPEN_DOCUMENT**, **ACTION_CREATE_DOCUMENT** và **ACTION_OPEN_DOCUMENT_TREE** theo quyền truy cập và vòng đời dữ liệu.
3. Dùng **rememberLauncherForActivityResult** với **ActivityResultContracts.OpenDocument** để người dùng chọn tài liệu trong giao diện Jetpack Compose.
4. Xử lý kết quả **Uri?** khi người dùng chọn hoặc hủy; không chuyển content URI thành đường dẫn file giả định.
5. Đọc tên, kích thước và nội dung văn bản qua **ContentResolver**, sử dụng **Dispatchers.IO**, giới hạn kích thước bản xem trước và đóng stream.
6. Dùng **takePersistableUriPermission** khi nhà cung cấp cấp quyền phù hợp và lưu chuỗi URI bằng **DataStore** để thử mở lại sau khi Activity/process được tạo mới.
7. Xử lý trường hợp quyền bị thu hồi, tài liệu bị đổi/xóa, provider ngoại tuyến, MIME không phù hợp hoặc đọc stream thất bại.
8. Kiểm thử chọn tệp, hủy trình chọn, xoay màn hình, đóng/mở ứng dụng và thao tác trên các documents provider khác nhau.

**Đầu ra mong đợi:** một màn hình có nút **Chọn tài liệu**, hiển thị **tên tài liệu, MIME type, kích thước nếu có và tối đa 4.096 ký tự đầu**. Khi có quyền đọc được duy trì, màn hình có thể khôi phục URI từ DataStore để đọc lại tài liệu; nếu không còn quyền, ứng dụng yêu cầu người dùng chọn lại thay vì crash.

## 2. Vì sao ứng dụng không nên tự đoán đường dẫn tới tài liệu?

Giả sử người dùng chọn **ghi-chu.md** từ ứng dụng Files. Đường dẫn trả về có thể trông như:

~~~text
content://com.android.providers.downloads.documents/document/...
~~~

Hoặc URI thuộc một dịch vụ lưu trữ tài liệu khác:

~~~text
content://some.documents.provider/document/...
~~~

Đây là **content URI**, không phải một đường dẫn tuyệt đối như **/storage/emulated/0/Download/ghi-chu.md**. Thành phần cấp dữ liệu có thể là bộ nhớ thiết bị, một thư mục ảo hoặc tài liệu đám mây chưa được tải về đầy đủ.

~~~text
Người dùng bấm "Chọn tài liệu"
              │
              ▼
Android DocumentsUI / trình chọn tài liệu
              │
              ▼
Người dùng chọn một tài liệu
              │
              ▼
App nhận content:// URI và quyền URI phù hợp
              │
              ▼
ContentResolver
       ├── query(OpenableColumns) → tên/kích thước
       ├── getType(uri)           → MIME type
       └── openInputStream(uri)   → dữ liệu tài liệu
              │
              ▼
ViewModel cập nhật StateFlow
              │
              ▼
Compose hiển thị bản xem trước
~~~

**Không sử dụng File(uri.path)** để đọc content URI. Uri.path mô tả đường dẫn trong không gian của provider, không nhất thiết là đường dẫn vật lý trên thiết bị mà tiến trình của bạn được phép truy cập. Kể cả khi một URI tình cờ trỏ tới tệp nội bộ, dùng File thay ContentResolver có thể lỗi trên thiết bị, Android version hoặc nhà cung cấp khác.

## 3. SAF, tệp riêng của app và MediaStore khác nhau thế nào?

| Nhu cầu | API phù hợp thường dùng | Có cần người dùng chọn? |
| --- | --- | --- |
| Lưu trạng thái nhỏ: theme, lựa chọn tài liệu, cài đặt | **DataStore** | Không cần picker; dùng bộ nhớ riêng ứng dụng. |
| Lưu nhiều ghi chú có truy vấn và quan hệ | **Room** | Không cần picker nếu là dữ liệu do app quản lý. |
| Đọc/ghi tệp riêng trong filesDir | **File/Context.openFileInput** | Không, ứng dụng tự sở hữu vùng đó. |
| Người dùng muốn **mở một tài liệu tùy chọn** | **SAF ACTION_OPEN_DOCUMENT** | **Có**, người dùng chủ động cấp quyền cho URI. |
| Người dùng muốn **tạo một tài liệu để lưu ra nơi họ chọn** | **SAF ACTION_CREATE_DOCUMENT** | **Có**, người dùng chọn vị trí và tên. |
| Người dùng muốn cấp quyền **một cây thư mục** được phép chọn | **SAF ACTION_OPEN_DOCUMENT_TREE** | **Có**, với các hạn chế theo phiên bản Android. |
| Người dùng chọn ảnh/video trong luồng chọn media | **Photo Picker hoặc MediaStore** tùy yêu cầu | Có thể dùng Photo Picker thay SAF. |

**Không dùng SAF như cách lấy quyền quét toàn bộ ổ đĩa.** SAF cung cấp phạm vi truy cập gắn với lựa chọn của người dùng. Nhờ đó một ứng dụng ghi chú có thể đọc đúng tài liệu được chia sẻ mà không phải xin quyền đọc rộng rãi cho tất cả file.

### 3.1. So sánh những Intent và hợp đồng Activity Result

| Mục đích | Intent nền tảng | Activity Result contract thường dùng | Ý nghĩa quyền |
| --- | --- | --- | --- |
| Chọn nội dung để nhập/copy về app | ACTION_GET_CONTENT | **GetContent** | Thường là quyền tạm thời; không coi như quyền duy trì lâu dài. |
| Mở tài liệu do người dùng chọn | ACTION_OPEN_DOCUMENT | **OpenDocument** | Có thể yêu cầu **persistable URI permission** khi grant hỗ trợ. |
| Tạo tài liệu đầu ra | ACTION_CREATE_DOCUMENT | **CreateDocument** | Trả URI của tài liệu mới để ghi bằng ContentResolver. |
| Chọn một cây thư mục | ACTION_OPEN_DOCUMENT_TREE | **OpenDocumentTree** | Quyền cây thư mục có phạm vi, chịu giới hạn hệ thống/provider. |

**Nguyên tắc lựa chọn:** Trong bài này người dùng muốn mở và có thể đọc lại **một tài liệu** nên chọn **OpenDocument**, không phải GetContent. Nếu chỉ cần chọn ảnh làm avatar, Android Photo Picker thường thích hợp hơn; nếu đang tạo bản xuất ghi chú, sử dụng CreateDocument.

## 4. Quyền URI: tạm thời, duy trì lâu dài và thu hồi

Khi một ứng dụng nhận content URI từ SAF, Android có thể cấp quyền truy cập URI phù hợp với hành động của người dùng.

**Quyền tạm thời:** có hiệu lực theo grant mà hệ thống cấp; không được giả định ứng dụng còn mở được tài liệu mãi mãi sau khi task kết thúc hoặc thiết bị khởi động lại.

**Quyền duy trì (persistable):** Với một URI được trả từ **ACTION_OPEN_DOCUMENT**, ứng dụng có thể gọi **ContentResolver.takePersistableUriPermission()** để giữ quyền được cấp, theo các cờ **READ/WRITE** thực sự có sẵn. Nếu thành công, quyền có thể tồn tại qua việc đóng/mở app và reboot, nhưng người dùng, hệ thống hoặc provider vẫn có thể thu hồi quyền; tài liệu cũng có thể bị di chuyển/xóa.

~~~text
OpenDocument trả uri
         │
         ▼
App có quyền tạm thời để đọc
         │
         ├── takePersistableUriPermission(READ) thành công
         │       └── Có thể giữ quyền qua lần mở app kế tiếp
         │
         └── Bị từ chối/không hỗ trợ
                 └── Đọc được trong phiên hiện tại nếu grant còn,
                     KHÔNG lưu URI như thể được bảo đảm đọc về sau
~~~

**Chú ý quan trọng:** Quyền được duy trì là **quyền truy cập URI**, không phải bản sao nội dung. Lưu URI vào DataStore không tự cấp quyền; chỉ sau khi lấy được grant phù hợp ứng dụng mới nên coi URI đó là lựa chọn có thể thử khôi phục.

### 4.1. Không cần quyền đọc toàn bộ bộ nhớ cho một tài liệu được chọn

Với OpenDocument, ứng dụng thông thường **không cần xin READ_EXTERNAL_STORAGE, READ_MEDIA_IMAGES hay MANAGE_EXTERNAL_STORAGE** chỉ để đọc một URI do người dùng vừa chọn. Quyền truy cập cụ thể được cấp thông qua SAF.

**Không nên thêm MANAGE_EXTERNAL_STORAGE** để giải quyết lỗi mở content URI. Quyền này có phạm vi rất rộng và chịu chính sách giới hạn; lỗi đúng thường cần xử lý qua ContentResolver, provider, quyền URI hoặc contract picker.

### 4.2. READ không tự đồng nghĩa WRITE

Ứng dụng chỉ nên ghi vào URI nếu có **quyền ghi thật sự được cấp**. Trong ví dụ chọn tài liệu để xem, ta chỉ duy trì **FLAG_GRANT_READ_URI_PERMISSION**. Nếu muốn sửa tài liệu gốc, phải thiết kế một quy trình có quyền ghi, kiểm tra các cờ grant và xử lý khi provider không cho ghi.

**Đừng gọi takePersistableUriPermission(uri, READ | WRITE) một cách mù quáng.** Nếu một trong các quyền không được cấp, lệnh có thể ném SecurityException; điều đó không có nghĩa quyền đọc cũng không tồn tại.

## 5. Khởi chạy picker trong Jetpack Compose

**rememberLauncherForActivityResult** giúp composable đăng ký callback Activity Result theo lifecycle. Khi người dùng nhấn nút, gọi **launch()** với danh sách MIME type phù hợp.

~~~kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun PickTextDocumentButton(
    onSelected: (android.net.Uri?) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument(),
        onResult = onSelected
    )

    Button(
        onClick = {
            launcher.launch(
                arrayOf(
                    "text/plain",
                    "text/markdown",
                    "application/json"
                )
            )
        }
    ) {
        Text("Chọn tài liệu")
    }
}
~~~

**Tại sao MIME type quan trọng?**

- **text/plain:** văn bản thuần, thường có phần mở rộng .txt.
- **text/markdown:** tài liệu Markdown nếu provider khai báo kiểu này.
- **application/json:** tệp JSON nếu ứng dụng có khả năng đọc dưới dạng văn bản.
- ***/*:** có thể cho phép nhiều loại hơn, nhưng ứng dụng phải tự kiểm tra loại/nội dung sau khi chọn trước khi xử lý.

Danh sách MIME type chỉ giúp picker lọc tài liệu; đó **không phải một ranh giới bảo mật tuyệt đối**. Provider có thể trả MIME type thiếu hoặc không chính xác. Hãy xác minh kiểu dữ liệu thực tế trước khi parse nội dung (đặc biệt với các định dạng có cấu trúc, tệp nén hoặc đầu vào rất lớn).

### 5.1. Người dùng hủy chọn tài liệu

Callback của **OpenDocument** nhận **Uri?**. Khi người dùng nhấn Back hoặc Cancel trong picker, kết quả thường là **null**.

~~~kotlin
onResult = { uri ->
    if (uri == null) {
        // Người dùng hủy; không phải lỗi I/O.
    } else {
        // Tiếp tục xác minh quyền và đọc tài liệu.
    }
}
~~~

Nếu màn hình đang hiển thị một tài liệu cũ, thao tác hủy picker **không nhất thiết phải xóa lựa chọn cũ**. Đó là quyết định UX; ví dụ hoàn chỉnh giữ nguyên bản xem trước trước đó và chỉ cập nhật lời nhắc.

### 5.2. Phân biệt thời gian hiển thị picker và thời gian đọc dữ liệu

Trình chọn là một hoạt động hệ thống riêng; không nên cố chặn UI bằng vòng lặp đợi kết quả. Khi picker trả Uri, gửi sự kiện cho ViewModel; ViewModel đọc metadata và stream trên **Dispatchers.IO**, sau đó xuất **StateFlow** cho Compose.

**Không gọi openInputStream rồi readText toàn bộ ngay trong callback trên main thread**. Với provider đám mây hoặc tệp lớn, thao tác có thể chậm, gây jank hoặc ANR.

## 6. Đọc tài liệu thông qua ContentResolver

Sau khi nhận URI, ba câu hỏi thường cần trả lời là:

1. **Tài liệu này là gì?** Dùng **ContentResolver.getType(uri)** để tham khảo MIME type.
2. **Tên và kích thước là gì?** Dùng **ContentResolver.query** và những cột metadata mà provider thực sự trả về.
3. **Đọc dữ liệu bằng cách nào?** Dùng **openInputStream(uri)** rồi đóng stream bằng **use**.

### 6.1. Tên file chỉ là metadata

**OpenableColumns.DISPLAY_NAME** là tên hiển thị do provider cung cấp; **OpenableColumns.SIZE** có thể có hoặc không. Không dùng tên hiển thị để tạo đường dẫn rồi mở bằng **File**. Một số provider trả về tên khác với tên người dùng mong đợi, hoặc không biết chính xác kích thước tài liệu từ xa.

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import android.provider.OpenableColumns

data class DocumentMetadata(
    val displayName: String,
    val sizeBytes: Long?
)

fun readMetadata(
    resolver: ContentResolver,
    uri: Uri
): DocumentMetadata {
    val projection = arrayOf(
        OpenableColumns.DISPLAY_NAME,
        OpenableColumns.SIZE
    )

    resolver.query(uri, projection, null, null, null)?.use { cursor ->
        if (cursor.moveToFirst()) {
            val nameIndex = cursor.getColumnIndex(
                OpenableColumns.DISPLAY_NAME
            )
            val sizeIndex = cursor.getColumnIndex(
                OpenableColumns.SIZE
            )
            val name = if (nameIndex >= 0 && !cursor.isNull(nameIndex)) {
                cursor.getString(nameIndex)
            } else {
                "Tài liệu chưa có tên"
            }
            val size = if (sizeIndex >= 0 && !cursor.isNull(sizeIndex)) {
                cursor.getLong(sizeIndex)
            } else {
                null
            }
            return DocumentMetadata(name, size)
        }
    }
    return DocumentMetadata("Tài liệu chưa có tên", null)
}
~~~

**Không dựa vào getColumnIndexOrThrow** khi một cột không được provider trả về theo hợp đồng: truy vấn có thể thất bại nếu provider không hỗ trợ đầy đủ. Ví dụ kiểm tra index và xử lý metadata thiếu một cách an toàn.

### 6.2. Bản xem trước giới hạn 4.096 ký tự

Đối với tài liệu từ nhà cung cấp không đáng tin cậy hoặc từ xa, **không nên đọc toàn bộ file vào một String** chỉ để hiển thị vài dòng đầu. Ví dụ sau chỉ đọc tối đa **4.097 ký tự** để phát hiện còn dữ liệu sau giới hạn.

~~~kotlin
package com.example.safnotes

import android.content.ContentResolver
import android.net.Uri
import java.io.FileNotFoundException
import java.io.InputStreamReader
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class TextDocumentPreview(
    val uri: Uri,
    val displayName: String,
    val mimeType: String,
    val sizeBytes: Long?,
    val content: String,
    val wasTruncated: Boolean
)

class SafTextReader(
    private val resolver: ContentResolver
) {
    suspend fun preview(uri: Uri): TextDocumentPreview =
        withContext(Dispatchers.IO) {
            val mime = resolver.getType(uri) ?: "unknown"

            require(
                mime.startsWith("text/") || mime == "application/json"
            ) {
                "Chỉ hỗ trợ tài liệu văn bản và JSON."
            }

            val projection = arrayOf(
                android.provider.OpenableColumns.DISPLAY_NAME,
                android.provider.OpenableColumns.SIZE
            )
            var documentName = "Tài liệu chưa có tên"
            var documentSize: Long? = null

            resolver.query(uri, projection, null, null, null)?.use { cursor ->
                if (cursor.moveToFirst()) {
                    val nameCol = cursor.getColumnIndex(
                        android.provider.OpenableColumns.DISPLAY_NAME
                    )
                    val sizeCol = cursor.getColumnIndex(
                        android.provider.OpenableColumns.SIZE
                    )
                    if (nameCol >= 0 && !cursor.isNull(nameCol)) {
                        documentName = cursor.getString(nameCol)
                    }
                    if (sizeCol >= 0 && !cursor.isNull(sizeCol)) {
                        documentSize = cursor.getLong(sizeCol)
                    }
                }
            }

            val stream = resolver.openInputStream(uri)
                ?: throw FileNotFoundException(
                    "Provider không cung cấp InputStream."
                )

            val buffer = CharArray(4_097)
            var count = 0
            InputStreamReader(stream, Charsets.UTF_8).use { reader ->
                while (count < buffer.size) {
                    val read = reader.read(
                        buffer,
                        count,
                        buffer.size - count
                    )
                    if (read < 0) break
                    count += read
                }
            }

            TextDocumentPreview(
                uri = uri,
                displayName = documentName,
                mimeType = mime,
                sizeBytes = documentSize,
                content = String(buffer, 0, minOf(count, 4_096)),
                wasTruncated = count > 4_096
            )
        }
}
~~~

Đoạn ví dụ này **không tải toàn bộ nội dung** nếu tài liệu dài. Để hiển thị một bản xem trước, đó là lựa chọn an toàn hơn với file lớn. **InputStreamReader(...).use** đóng reader và stream ngay cả khi có lỗi.

**Giả định mã hóa:** ví dụ đọc **UTF-8**. Một tài liệu dùng UTF-16 hoặc encoding khác có thể hiển thị sai. Ứng dụng thật cần quy tắc mã hóa hoặc cơ chế phát hiện/chọn encoding nếu phải hỗ trợ nhiều định dạng; không tự coi mọi tài liệu văn bản đều là UTF-8.

**Giới hạn ký tự không phải giới hạn số byte tải qua mạng.** Decoder, buffering và provider có thể đọc nhiều hơn số byte tương ứng 4.097 ký tự; với tác vụ có quota dữ liệu nghiêm ngặt cần thêm giới hạn và cơ chế đo byte ở lớp input thích hợp. Khi provider chậm, việc đọc có thể tốn thời gian dù file nhỏ.

### 6.3. Những lỗi đọc tài liệu cần xử lý

| Tình huống | Biểu hiện | Phản hồi nên có |
| --- | --- | --- |
| Người dùng hủy picker | Uri null | Giữ nội dung cũ, thông báo đã hủy nếu cần. |
| Provider không còn cấp quyền | SecurityException | Yêu cầu chọn lại, không crash. |
| File bị xóa hoặc không còn tồn tại | FileNotFoundException hoặc lỗi truy cập | Hiển thị lỗi rõ ràng, cho chọn tệp khác. |
| Không kết nối dịch vụ đám mây | IOException hoặc lỗi provider | Thông báo không đọc được, gợi ý kiểm tra mạng/thử lại. |
| MIME type không phù hợp | IllegalArgumentException theo validator | Không cố parse dữ liệu nhị phân như văn bản. |
| Metadata không có SIZE | sizeBytes null | Hiển thị “Không rõ kích thước”, không lấy null làm 0 byte. |
| Tài liệu quá dài | wasTruncated = true | Báo rõ đang hiển thị bản xem trước bị cắt. |
| URI vẫn có grant nhưng nội dung thay đổi | Bản xem trước khác khi đọc lại | Đây có thể là tài liệu đã được sửa bởi ứng dụng khác; cân nhắc version/dấu thời gian. |

**Đừng hiển thị trực tiếp chi tiết exception nội bộ lên giao diện người dùng ở production** nếu nó có thể chứa URI hoặc thông tin nhạy cảm. Có thể ghi log debug với dữ liệu giả và hiển thị thông báo thân thiện để người dùng thử lại.

## 7. DataStore chỉ lưu URI; không thay thế quyền và dữ liệu tài liệu

Sau khi người dùng chọn tài liệu, ứng dụng có thể muốn ghi nhớ lựa chọn. Một chuỗi URI ngắn thích hợp với **Preferences DataStore**; **không lưu nội dung tài liệu dài vào một preference**.

~~~text
SAF OpenDocument trả URI
          │
          ▼
ContentResolver lấy quyền duy trì READ nếu được cấp
          │
          ├── Thành công
          │       │
          │       ▼
          │   DataStore lưu uri.toString()
          │       │
          │       ▼
          │   Lần sau: đọc URI → kiểm tra grant → mở lại
          │
          └── Không thành công
                  │
                  ▼
              Vẫn có thể đọc trong phiên nếu được cấp,
              nhưng KHÔNG hứa khôi phục lâu dài
~~~

DataStore lưu **dữ liệu lựa chọn**, còn Android quản lý **URI grant**. Khi app được khởi động lại, hai điều kiện cần đồng thời đúng:

1. DataStore còn ghi nhận URI.
2. Hệ thống vẫn cấp quyền đọc URI đó và provider còn cung cấp tài liệu.

Nếu thiếu một trong hai, cần để người dùng chọn lại.

### 7.1. Cài đặt DataStore cho lựa chọn một tài liệu

Với Preferences DataStore, dùng **preferencesDataStore** như một top-level extension của Context. Chỉ tạo **một instance DataStore cho cùng một file trong mỗi process**, không dựng DataStore mới ở mỗi lần recomposition.

~~~kotlin
package com.example.safnotes

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.documentSelectionDataStore by preferencesDataStore(
    name = "selected_document"
)

class DocumentSelectionStore(
    private val context: Context
) {
    private val selectedUriKey = stringPreferencesKey(
        "selected_document_uri"
    )

    val savedUri: Flow<String?> =
        context.documentSelectionDataStore.data.map { preferences ->
            preferences[selectedUriKey]
        }

    suspend fun save(uriString: String) {
        context.documentSelectionDataStore.edit { preferences ->
            preferences[selectedUriKey] = uriString
        }
    }

    suspend fun clear() {
        context.documentSelectionDataStore.edit { preferences ->
            preferences.remove(selectedUriKey)
        }
    }
}
~~~

**Tại sao chỉ dùng String?** URI có thể được chuyển sang chuỗi và khôi phục bằng **Uri.parse()**. Nội dung tài liệu không nằm trong DataStore; khi cần xem, ứng dụng dùng ContentResolver đọc URI đó. Với nhiều tài liệu, tìm kiếm, quan hệ hoặc trạng thái nghiệp vụ phức tạp, Room thường phù hợp hơn một preference đơn.

Ví dụ không xử lý tất cả lỗi DataStore; trong ứng dụng thật cần phân biệt **IOException** có thể đọc lỗi, corruption và thay đổi tài khoản. Đừng nuốt tùy ý mọi Exception khiến dữ liệu hỏng bị diễn giải là không có lựa chọn.

### 7.2. Kiểm tra quyền duy trì đang có

Android cho phép xem các URI đã được cấp quyền duy trì qua **ContentResolver.persistedUriPermissions**.

~~~kotlin
import android.content.ContentResolver
import android.net.Uri

fun hasPersistedReadPermission(
    resolver: ContentResolver,
    uri: Uri
): Boolean = resolver.persistedUriPermissions.any { permission ->
    permission.uri == uri && permission.isReadPermission
}
~~~

Hàm này kiểm tra quyền URI tại thời điểm gọi. **Nó không chứng minh tài liệu vẫn tồn tại** hoặc provider đang trực tuyến. Vì vậy, sau khi kiểm tra quyền, vẫn phải thực hiện truy vấn/đọc stream và xử lý lỗi.

## 8. Ví dụ hoàn chỉnh: ViewModel nhận URI, đọc và khôi phục lựa chọn

Từ phần này, ta nối các thành phần đã định nghĩa:

~~~text
MainActivity / Compose
    │
    ├── rememberLauncherForActivityResult(OpenDocument)
    │            │
    │            ▼
    │       Uri? từ picker
    │            │
    └────────────▼
        SafDocumentViewModel
            │
            ├── ContentResolver: giữ READ grant nếu được cấp
            │
            ├── SafTextReader: metadata + preview (IO)
            │
            ├── DocumentSelectionStore:
            │      lưu URI nếu đã giữ được quyền duy trì
            │
            └── StateFlow<DocumentUiState>
                       │
                       ▼
                 Compose vẽ UI
~~~

Mẫu này ưu tiên việc **hiển thị một tài liệu văn bản đơn**, không sửa file gốc. Nếu ứng dụng cần nhập toàn bộ nội dung rồi quản lý bằng Room, hãy thiết kế một lệnh nhập dữ liệu riêng, có kiểm soát kích thước, ghi Room bằng transaction và xử lý trường hợp nhập lại.

### 8.1. State màn hình và ViewModel

Tạo **SafDocumentViewModel.kt** trong cùng package với reader/store:

~~~kotlin
package com.example.safnotes

import android.app.Application
import android.content.Intent
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class DocumentUiState(
    val loading: Boolean = true,
    val uriString: String? = null,
    val displayName: String? = null,
    val mimeType: String? = null,
    val sizeBytes: Long? = null,
    val preview: String = "",
    val truncated: Boolean = false,
    val persistedRead: Boolean = false,
    val message: String = "Đang kiểm tra tài liệu đã chọn..."
)

class SafDocumentViewModel(
    application: Application
) : AndroidViewModel(application) {

    private val resolver = application.contentResolver
    private val selectionStore = DocumentSelectionStore(
        application.applicationContext
    )
    private val reader = SafTextReader(resolver)

    private val _uiState = MutableStateFlow(DocumentUiState())
    val uiState: StateFlow<DocumentUiState> =
        _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            restorePreviousSelection()
        }
    }

    private suspend fun restorePreviousSelection() {
        try {
            val saved = selectionStore.savedUri.first()

            if (saved.isNullOrBlank()) {
                _uiState.value = DocumentUiState(
                    loading = false,
                    message = "Chưa có tài liệu nào được chọn."
                )
                return
            }

            val uri = Uri.parse(saved)
            if (!hasPersistedReadPermission(resolver, uri)) {
                // DataStore còn URI nhưng hệ thống không còn quyền đọc.
                selectionStore.clear()
                _uiState.value = DocumentUiState(
                    loading = false,
                    message = "Quyền mở tài liệu cũ không còn. " +
                        "Hãy chọn tài liệu lại."
                )
                return
            }

            val document = reader.preview(uri)
            _uiState.value = toUiState(
                document = document,
                persisted = true,
                message = "Đã đọc lại tài liệu từ URI được lưu."
            )
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            // Provider có thể xóa file hoặc tạm không truy cập được.
            _uiState.value = DocumentUiState(
                loading = false,
                message = "Không mở được tài liệu đã lưu. " +
                    "Bạn có thể chọn lại hoặc thử sau."
            )
        }
    }

    fun onDocumentSelected(uri: Uri?) {
        if (uri == null) {
            _uiState.update {
                it.copy(message = "Bạn đã hủy chọn tài liệu.")
            }
            return
        }

        if (_uiState.value.loading) return

        _uiState.update {
            it.copy(
                loading = true,
                message = "Đang đọc tài liệu được chọn..."
            )
        }

        viewModelScope.launch {
            try {
                // Chỉ yêu cầu READ, không cố lấy WRITE khi chưa có grant.
                val persisted = try {
                    resolver.takePersistableUriPermission(
                        uri,
                        Intent.FLAG_GRANT_READ_URI_PERMISSION
                    )
                    true
                } catch (denied: SecurityException) {
                    // Vẫn có thể có quyền READ tạm thời cho lần chọn này.
                    hasPersistedReadPermission(resolver, uri)
                }

                val document = reader.preview(uri)
                val previousSavedUri = selectionStore.savedUri.first()

                if (persisted) {
                    // Chỉ ghi DataStore khi có quyền đọc duy trì.
                    selectionStore.save(uri.toString())
                } else {
                    // Không giữ URI cũ như thể là lựa chọn hiện tại.
                    selectionStore.clear()
                }

                // Dọn quyền cũ nếu đã thay tài liệu được chọn.
                if (
                    previousSavedUri != null &&
                    previousSavedUri != uri.toString()
                ) {
                    try {
                        resolver.releasePersistableUriPermission(
                            Uri.parse(previousSavedUri),
                            Intent.FLAG_GRANT_READ_URI_PERMISSION
                        )
                    } catch (denied: SecurityException) {
                        // Quyền cũ có thể đã bị thu hồi từ bên ngoài.
                    }
                }

                val message = if (persisted) {
                    "Đã chọn tài liệu và giữ quyền đọc để thử mở lại."
                } else {
                    "Đã đọc tài liệu, nhưng không giữ được quyền " +
                        "lâu dài. Lần sau có thể cần chọn lại."
                }

                _uiState.value = toUiState(
                    document = document,
                    persisted = persisted,
                    message = message
                )
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        loading = false,
                        message = "Không thể đọc tài liệu. " +
                            "Kiểm tra định dạng, quyền truy cập " +
                            "hoặc kết nối của provider rồi thử lại."
                    )
                }
            }
        }
    }

    fun readAgain() {
        if (_uiState.value.loading) return
        val saved = _uiState.value.uriString ?: return

        _uiState.update {
            it.copy(
                loading = true,
                message = "Đang đọc lại tài liệu..."
            )
        }
        viewModelScope.launch {
            try {
                val uri = Uri.parse(saved)
                val document = reader.preview(uri)
                _uiState.value = toUiState(
                    document = document,
                    persisted = hasPersistedReadPermission(
                        resolver, uri
                    ),
                    message = "Đã làm mới bản xem trước."
                )
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        loading = false,
                        message = "Không đọc lại được tài liệu. " +
                            "Tệp có thể đã đổi, bị xóa hoặc mất quyền."
                    )
                }
            }
        }
    }

    fun clearSelection() {
        if (_uiState.value.loading) return

        _uiState.update {
            it.copy(
                loading = true,
                message = "Đang bỏ lựa chọn..."
            )
        }
        viewModelScope.launch {
            try {
                val oldSaved = selectionStore.savedUri.first()
                selectionStore.clear()
                if (oldSaved != null) {
                    try {
                        resolver.releasePersistableUriPermission(
                            Uri.parse(oldSaved),
                            Intent.FLAG_GRANT_READ_URI_PERMISSION
                        )
                    } catch (denied: SecurityException) {
                        // Nếu quyền đã hết, không cần hủy lần nữa.
                    }
                }
                _uiState.value = DocumentUiState(
                    loading = false,
                    message = "Đã bỏ URI đã lưu và quyền đọc " +
                        "duy trì thuộc lựa chọn này (nếu có)."
                )
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        loading = false,
                        message = "Không xóa được lựa chọn đã lưu. " +
                            "Hãy thử lại."
                    )
                }
            }
        }
    }

    private fun toUiState(
        document: TextDocumentPreview,
        persisted: Boolean,
        message: String
    ): DocumentUiState = DocumentUiState(
        loading = false,
        uriString = document.uri.toString(),
        displayName = document.displayName,
        mimeType = document.mimeType,
        sizeBytes = document.sizeBytes,
        preview = document.content,
        truncated = document.wasTruncated,
        persistedRead = persisted,
        message = message
    )
}
~~~

**Điểm cần hiểu trong ViewModel:**

- **init** đọc URI từ DataStore và kiểm tra **persistedUriPermissions** trước khi mở lại tài liệu. Không chỉ lấy String rồi giả định còn quyền.
- **onDocumentSelected(null)** giữ nội dung đang xem và ghi nhận thao tác hủy, không coi đó là lỗi I/O.
- Khi nhận URI mới, ViewModel yêu cầu quyền READ duy trì, rồi đọc nội dung. Nếu provider chỉ cấp quyền tạm thời, màn hình vẫn có thể hiển thị tài liệu trong phiên hiện tại nhưng không lưu URI như một lựa chọn có thể phục hồi chắc chắn.
- Sau khi lựa chọn mới được lưu/xử lý, quyền duy trì của lựa chọn cũ được trả lại nếu không còn cần. Điều này giúp không tích lũy quyền tài liệu không sử dụng.
- **readAgain** đọc lại content URI khi người dùng yêu cầu; không lấy preview String cũ và giả định dữ liệu bên ngoài chưa đổi.
- **clearSelection** xóa URI khỏi DataStore, thử trả quyền duy trì và xóa trạng thái xem trước. Xóa lựa chọn **không xóa tài liệu gốc**.
- Công việc đọc chạy trong **viewModelScope**, còn **SafTextReader** chuyển việc I/O sang **Dispatchers.IO**. Xoay màn hình không đòi UI tạo lại request thủ công.

**Giới hạn chủ ý:** Ví dụ chỉ bắt **SecurityException** khi thử giữ quyền và khi trả quyền. Những lỗi khác ở provider, DataStore hoặc quá trình đọc đều được đưa về thông báo chung, chưa có chính sách retry chi tiết theo loại lỗi. Với sản phẩm thật, tách các loại lỗi phù hợp, bảo vệ dữ liệu khi chuyển tài khoản và cân nhắc việc đọc lại khi kết nối mạng được khôi phục.

### 8.2. Compose Activity và màn hình chọn tài liệu

Tạo **MainActivity.kt**:

~~~kotlin
package com.example.safnotes

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

class MainActivity : ComponentActivity() {
    private val vm: SafDocumentViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                SafDocumentScreen(vm)
            }
        }
    }
}

@Composable
private fun SafDocumentScreen(vm: SafDocumentViewModel) {
    val state by vm.uiState.collectAsStateWithLifecycle()

    val openLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument(),
        onResult = vm::onDocumentSelected
    )

    Scaffold { insets ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(insets)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Chọn tài liệu từ thiết bị",
                style = MaterialTheme.typography.headlineSmall
            )

            Button(
                enabled = !state.loading,
                onClick = {
                    openLauncher.launch(
                        arrayOf(
                            "text/plain",
                            "text/markdown",
                            "application/json"
                        )
                    )
                },
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Chọn tài liệu")
            }

            if (state.loading) {
                CircularProgressIndicator()
            }

            Text(state.message)

            if (state.displayName != null) {
                Text("Tên: " + state.displayName)
                Text("MIME: " + (state.mimeType ?: "Không rõ"))
                val sizeText = state.sizeBytes?.toString()
                    ?: "Không rõ"
                Text("Kích thước (byte): " + sizeText)
                Text(
                    if (state.persistedRead) {
                        "Quyền đọc lâu dài: có"
                    } else {
                        "Quyền đọc lâu dài: chưa giữ được"
                    }
                )

                Button(
                    onClick = vm::readAgain,
                    enabled = !state.loading,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Đọc lại tài liệu")
                }
                Button(
                    onClick = vm::clearSelection,
                    enabled = !state.loading,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Bỏ lựa chọn đã lưu")
                }

                Text("Bản xem trước tối đa 4.096 ký tự:")
                Text(state.preview)
                if (state.truncated) {
                    Text("Nội dung còn dài; đã rút gọn bản xem trước.")
                }
            }
        }
    }
}
~~~

### 8.3. Tạo dự án và các dependency cần thiết

Chọn dự án Android **Empty Activity** dùng Kotlin và Jetpack Compose. Sắp xếp ví dụ thành các file:

~~~text
app/src/main/java/com/example/safnotes/
    DocumentSelectionStore.kt
    SafTextReader.kt
    SafDocumentViewModel.kt
    MainActivity.kt
~~~

Những thư viện cần có:

| Thư viện | Vai trò |
| --- | --- |
| **androidx.activity:activity-compose** | Activity Result launcher và Compose trong Activity. |
| **androidx.lifecycle:lifecycle-viewmodel-ktx** | viewModelScope trong ViewModel. |
| **androidx.lifecycle:lifecycle-runtime-compose** | collectAsStateWithLifecycle(). |
| **androidx.datastore:datastore-preferences** | Lưu chuỗi URI trong DataStore. |
| **androidx.compose.material3:material3** | Nút, văn bản và giao diện Material 3. |
| **kotlinx-coroutines-android** | Coroutine trên Android; kết hợp dependencies phù hợp. |

Sử dụng phiên bản tương thích với cấu hình Kotlin/Android Gradle Plugin của dự án. Đây là phần chỉ dẫn dependencies chứ không cố định version có thể không còn phù hợp với môi trường hiện tại.

**Manifest của ví dụ không cần quyền truy cập bộ nhớ rộng.** Hoạt động chọn tài liệu do hệ thống cung cấp, và OpenDocument cho ứng dụng quyền trên URI đã chọn. Bản demo không cần quyền INTERNET; nếu chọn provider đám mây, provider có thể dùng mạng của nó để tải dữ liệu, còn ứng dụng chỉ giao tiếp qua ContentResolver.

### 8.4. Giới hạn của ví dụ hoàn chỉnh

Ví dụ cung cấp đường đi đầy đủ **picker → URI → ContentResolver → ViewModel → DataStore → UI** cho văn bản thuần. Nó **không**:

- Tự động giải mã mọi encoding, đọc định dạng Word/PDF hay phân tích JSON phức tạp.
- Bảo đảm provider đám mây luôn trực tuyến.
- Hỗ trợ chỉnh sửa và lưu đè tài liệu nguồn: mẫu chỉ xin READ.
- Cung cấp lịch sử nhiều tài liệu hoặc phân tách lựa chọn theo nhiều tài khoản.
- Ghi ghi chú vào Room; việc nhập dữ liệu vào Room là một thao tác riêng cần định nghĩa cách xử lý trùng và transaction.

**Đừng gọi bản demo là trình quản lý tệp đầy đủ.** Nó chỉ minh họa đúng hợp đồng truy cập một tài liệu được người dùng cho phép.

## 9. Tạo tài liệu đầu ra bằng ACTION_CREATE_DOCUMENT

Nếu ứng dụng muốn **xuất một ghi chú** ra tệp .txt ở vị trí người dùng tự chọn, đừng dùng OpenDocument để tìm một tài liệu ngẫu nhiên rồi ghi đè. Hãy dùng **ActivityResultContracts.CreateDocument** để trình chọn mở luồng tạo tài liệu.

~~~kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ExportNoteButton(
    onDestinationSelected: (Uri?) -> Unit
) {
    val createLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.CreateDocument(
            "text/plain"
        ),
        onResult = onDestinationSelected
    )

    Button(
        onClick = {
            createLauncher.launch("ghi-chu-xuat.txt")
        }
    ) {
        Text("Xuất ghi chú")
    }
}
~~~

Tên **ghi-chu-xuat.txt** chỉ là tên gợi ý; người dùng có thể đổi tên hoặc vị trí. **ACTION_CREATE_DOCUMENT không có nghĩa ứng dụng được phép ghi vào mọi tài liệu**; nó trả URI của tài liệu cụ thể mà người dùng vừa tạo.

### 9.1. Ghi dữ liệu qua ContentResolver

Từ callback, chuyển công việc ghi sang ViewModel/repository và Dispatchers.IO:

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun writeNewTextDocument(
    resolver: ContentResolver,
    uri: Uri,
    noteContent: String
) = withContext(Dispatchers.IO) {
    val stream = resolver.openOutputStream(uri, "w")
        ?: throw IOException("Provider không mở được OutputStream.")

    stream.bufferedWriter(Charsets.UTF_8).use { writer ->
        writer.write(noteContent)
    }
}
~~~

**Dùng use** để đóng writer/stream kể cả khi ghi thất bại. Nếu phương thức trả lỗi I/O, UI cần báo **xuất tài liệu thất bại**, không khẳng định tệp đã hoàn chỉnh.

Với một tài liệu mới được tạo qua CreateDocument, chế độ **"w"** phù hợp cho luồng ghi cơ bản. Nếu ứng dụng muốn **sửa hoặc ghi đè tài liệu đã tồn tại**, phải kiểm tra quyền WRITE và semantics của provider; mode **"w"** không được phép giả định luôn truncate nội dung cũ trên mọi provider. Một số provider hỗ trợ các mode như **"wt"** hoặc **"rwt"** cho hành vi truncate nhưng ứng dụng phải kiểm tra hợp đồng và xử lý khi provider không hỗ trợ.

**Tạo thành công một URI không đồng nghĩa ghi xong.** Chỉ báo “Đã xuất” khi **openOutputStream, write và close** hoàn tất không có ngoại lệ. Với tệp quan trọng, có thể cần xác minh thêm bằng mở lại/đọc kiểm tra và hợp đồng đồng bộ của nhà cung cấp.

### 9.2. CreateDocument khác lưu trong filesDir

| Mục đích | Vị trí lưu | Ai quản lý? |
| --- | --- | --- |
| Bản nháp tự động của ứng dụng | Room/filesDir hoặc nơi lưu nội bộ tương ứng | Ứng dụng quản lý dữ liệu của mình. |
| Bản xuất .txt người dùng chọn vị trí | URI do CreateDocument trả về | Người dùng và documents provider quản lý vị trí/tài liệu. |
| Chuỗi URI của bản xuất | DataStore nếu cần ghi nhớ và có quyền phù hợp | Chỉ là tham chiếu, không phải nội dung tệp. |

Không lấy URI của tài liệu vừa xuất làm đường dẫn ổn định cho mọi tài nguyên trong ứng dụng; người dùng có thể di chuyển, xóa hoặc thay đổi tài liệu bên ngoài.

## 10. Chọn thư mục bằng ACTION_OPEN_DOCUMENT_TREE

Khi ứng dụng cần truy cập **nhiều tài liệu trong một thư mục do người dùng chọn**, có thể sử dụng **ActivityResultContracts.OpenDocumentTree**. Quyền khi chọn một cây thư mục rộng hơn một URI đơn lẻ, vì vậy cần cân nhắc nhu cầu thực và giới hạn của Android.

~~~kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ChooseFolderButton(
    onFolderSelected: (Uri?) -> Unit
) {
    val treeLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocumentTree(),
        onResult = onFolderSelected
    )

    Button(
        onClick = { treeLauncher.launch(null) }
    ) {
        Text("Chọn thư mục")
    }
}
~~~

Đoạn trên mới **lấy tree URI**; nó không tự cho phép mọi thao tác trên tất cả thư mục của thiết bị. Ứng dụng phải xử lý null nếu người dùng hủy, giữ quyền đúng cờ được cấp và dùng API tài liệu thích hợp để liệt kê/tạo/mở tệp.

### 10.1. DocumentFile giúp làm việc với cây tài liệu

Jetpack cung cấp thư viện **androidx.documentfile:documentfile** để làm việc với URI tài liệu. Với quyền phù hợp:

~~~kotlin
import android.content.Context
import android.net.Uri
import androidx.documentfile.provider.DocumentFile

fun namesOfImmediateChildren(
    context: Context,
    treeUri: Uri
): List<String> {
    val folder = DocumentFile.fromTreeUri(context, treeUri)
        ?: return emptyList()

    return folder.listFiles()
        .take(20)
        .map { it.name ?: "(chưa có tên)" }
}
~~~

**Đây là ví dụ minh họa việc liệt kê một cấp**, giả định app đã nhận quyền đọc cần thiết. Với provider có rất nhiều tệp, **listFiles()** có thể thực hiện công việc đáng kể trước khi **take(20)** lọc kết quả; cách viết này **không phải kỹ thuật phân trang hoặc tối ưu thư mục lớn**. Hãy chuyển thao tác provider sang Dispatchers.IO, giới hạn công việc và thiết kế cơ chế duyệt phù hợp nếu cần xử lý thư mục lớn.

### 10.2. Giới hạn chọn thư mục trên Android hiện đại

Từ Android 11 (API 30) trở lên, SAF áp dụng những hạn chế khi chọn thư mục bằng **ACTION_OPEN_DOCUMENT_TREE**, bao gồm không cho yêu cầu quyền truy cập trực tiếp tới một số vị trí nhạy cảm hoặc gốc lưu trữ, và những giới hạn với Downloads hay thư mục của ứng dụng khác như **Android/data** và **Android/obb**.

**Không hướng dẫn người dùng né giới hạn hệ thống để chọn toàn bộ bộ nhớ**. Nếu mục tiêu chỉ là đọc một file, dùng **OpenDocument** thay vì xin quyền cả cây thư mục. Với những nhu cầu thư mục hợp lệ, thiết kế đường đi khi người dùng chỉ được chọn thư mục con hoặc một vị trí khác.

### 10.3. OpenDocument và OpenDocumentTree không đồng nhất

Một URI đơn lẻ cấp quyền cho **tài liệu cụ thể**; tree URI cho phép thao tác với những tài liệu con trong cây được cấp quyền theo hợp đồng provider. Không dùng **File(treeUri.path)** để tự dựng đường dẫn con. Để mở một tệp trong cây, dùng **DocumentFile.uri** và ContentResolver hoặc các API DocumentsContract theo đúng contract.

## 11. Documents provider có thể là đám mây, không phải ổ đĩa cục bộ

Một tài liệu SAF có thể đến từ:

- Ứng dụng Files/Downloads cung cấp tài liệu trên thiết bị.
- Nhà cung cấp có file lưu ở vị trí người dùng nhìn thấy trong giao diện tài liệu.
- Dịch vụ lưu trữ đám mây hoặc nhà cung cấp đồng bộ.
- Một provider ảo cung cấp nội dung qua stream, không có file vật lý mà app được quyền mở theo đường dẫn trực tiếp.

**Hệ quả đối với thiết kế:**

1. Không dùng **File** hoặc đường dẫn tuyệt đối làm nguồn dữ liệu chính.
2. **getType()** và **query()** có thể phải trao đổi với provider; chuyển việc I/O sang background.
3. URI có thể vẫn đúng nhưng tài liệu tạm thời không đọc được khi mất mạng.
4. **Size** có thể thiếu hoặc thay đổi; không đặt điều kiện rằng mọi tài liệu phải có kích thước xác định.
5. Nội dung có thể thay đổi do ứng dụng khác chỉnh sửa. Khi người dùng nhấn **Đọc lại**, phải đọc từ URI, không coi preview cũ là bản gốc hiện tại.
6. Khi provider thông báo tài liệu là **virtual document** (ví dụ một dạng tài liệu không trực tiếp có byte stream qua openInputStream), có thể cần dùng **openTypedAssetFileDescriptor()** cho định dạng mà provider hỗ trợ; không cố giả định luôn đọc được bằng openInputStream.

### 11.1. Khi provider offline

Giả sử người dùng chọn một file .txt từ một tài khoản lưu trữ đám mây. Ở lần mở sau, DataStore còn URI và quyền READ duy trì vẫn có trong hệ thống, nhưng mạng không khả dụng.

~~~text
DataStore có URI           → Có
persistedUriPermissions   → Có READ
Provider trả InputStream  → Lỗi vì offline

Kết luận: Không đọc được LÚC NÀY,
không có nghĩa URI đã vô hiệu hay tệp đã bị xóa.
~~~

Ứng dụng nên hiển thị thông báo phù hợp: **“Chưa đọc được tài liệu, kiểm tra kết nối hoặc thử lại”**. Nếu cần xem offline ổn định, hãy cung cấp một tùy chọn **nhập bản sao vào Room/filesDir** riêng, thông báo rõ đó là bản sao và xây dựng chính sách cập nhật/xung đột.

### 11.2. Lưu tệp gốc hay sao chép vào app?

| Chiến lược | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- |
| Giữ URI + quyền READ duy trì | Không nhân bản tài liệu; có thể đọc bản gốc mới nhất khi provider truy cập được. | Có thể mất quyền, provider offline hoặc file bị di chuyển/xóa. |
| Sao chép nội dung vào filesDir/Room | Có thể xem bản sao khi offline; app kiểm soát định dạng và thời điểm ghi. | Tốn dung lượng, cần xử lý nhập nhiều lần, cập nhật từ bản gốc và xóa dữ liệu khi người dùng yêu cầu. |
| Vừa giữ URI vừa nhập bản sao | Có đường dẫn tới gốc và khả năng làm việc offline. | Phải phân biệt bản gốc/bản sao, version, conflict và quyền truy cập. |

**Quan trọng:** Bản xem trước 4.096 ký tự ở demo **không phải bản sao đầy đủ**. Không ghi đoạn preview này vào Room rồi tuyên bố đã nhập toàn bộ tài liệu. Muốn nhập thật, cần một pipeline đọc có giới hạn dung lượng tổng, xử lý lỗi, transaction và lựa chọn UX cho tệp vượt ngưỡng.

## 12. Kiểm thử trên thiết bị và emulator

Chuẩn bị một Android emulator hoặc điện thoại với bản ứng dụng debug. Tạo một số **tài liệu giả** bằng ứng dụng Files hoặc một provider phù hợp:

~~~text
ghi-chu.txt
  Nội dung UTF-8: "Ôn Kotlin, Room và WorkManager"

ghi-chu.md
  Nội dung UTF-8: "# Ghi chú thử nghiệm"

du-lieu.json
  Nội dung UTF-8: {"title":"Ghi chú","version":1}

tap-tin-dai.txt
  Nội dung văn bản dài hơn 4.096 ký tự
~~~

Nếu thiết bị có nhiều nhà cung cấp tài liệu, hãy thử cả bộ nhớ cục bộ và tài liệu đám mây. **Không dùng tệp chứa mật khẩu, giấy tờ cá nhân hoặc dữ liệu thật** để kiểm thử.

### 12.1. Kịch bản chọn tệp cơ bản

1. Mở ứng dụng **SAF Notes** trong emulator.
2. Nhấn **Chọn tài liệu**. Xác minh trình chọn tài liệu của hệ thống được mở.
3. Chọn **ghi-chu.txt** trong một vị trí mà trình chọn cho phép.
4. Trở về ứng dụng, chờ chỉ báo tải kết thúc.
5. Kiểm tra **Tên**, **MIME**, **Kích thước** nếu provider trả về, và nội dung xem trước.
6. Nhấn **Đọc lại tài liệu**, xác minh nội dung không biến mất.
7. Mở trình chọn lần nữa rồi nhấn Back/Cancel; xác minh app không crash và bản xem trước cũ vẫn có thể được giữ.

**Kết quả kỳ vọng:** ứng dụng đọc tài liệu được chọn qua ContentResolver và xử lý null khi hủy. Không phải nhập đường dẫn file hoặc xin quyền truy cập toàn bộ bộ nhớ.

### 12.2. Xoay màn hình

1. Chọn **ghi-chu.md** và chờ bản xem trước.
2. Xoay máy dọc → ngang → dọc.
3. Kiểm tra tên, MIME và preview còn đúng.
4. Kiểm tra picker chỉ mở khi người dùng thực sự nhấn nút; không mở lại vì Compose recompose.

**Giải thích:** ViewModel giữ UI state qua thay đổi cấu hình thông thường. Activity Result callback được đăng ký theo lifecycle trong Compose; không cần tự giữ một reference tới Activity cũ.

### 12.3. Đóng và mở lại ứng dụng

1. Chọn một tài liệu mà provider cấp quyền READ duy trì.
2. Xác nhận UI thông báo **Quyền đọc lâu dài: có**.
3. Đóng ứng dụng hoặc kết thúc process trong môi trường test, rồi mở lại.
4. Đợi ViewModel đọc URI từ DataStore, kiểm tra persisted permission và mở stream.
5. Xác minh tài liệu vẫn đọc được **nếu provider còn tài liệu và quyền còn hiệu lực**.

Nếu URI vẫn nằm trong DataStore nhưng grant bị thu hồi, màn hình phải yêu cầu chọn lại. **Đừng hiểu “đã lưu trong DataStore” là điều kiện duy nhất để có thể mở lại**.

### 12.4. Thử thu hồi quyền đọc

Có thể làm điều này bằng cách người dùng hủy quyền truy cập tài liệu qua cơ chế hệ thống, tài liệu bị di chuyển/xóa trong provider hoặc dùng một provider test có khả năng thu hồi grant. Không tự ý phá hoại dữ liệu người dùng.

Kết quả mong đợi:

- Khi không còn grant, ứng dụng không crash hoặc tìm đường dẫn file để né quyền.
- Nếu app còn URI đã lưu mà không còn persisted READ, lần khôi phục thông báo phải chọn lại.
- Nếu grant còn nhưng tài liệu đã bị xóa/không truy cập được, ứng dụng phân biệt lỗi đọc với thao tác hủy picker.

### 12.5. Tài liệu đám mây và chế độ offline

1. Chọn một tài liệu thử từ provider đám mây nếu có.
2. Đọc thành công khi mạng hoạt động.
3. Chuyển sang không có mạng, nhấn **Đọc lại**.
4. Kiểm tra ứng dụng hiển thị lỗi có thể thử lại thay vì treo vô hạn hoặc coi tài liệu đã bị xóa chắc chắn.
5. Mở lại mạng và thử đọc lại.

**Kết quả phụ thuộc provider.** Một số dịch vụ đã cache nội dung nên vẫn đọc được offline, số khác trả lỗi. Không đặt một kỳ vọng duy nhất về khả năng offline cho mọi provider.

### 12.6. Tệp dài, MIME sai và encoding khác UTF-8

- Với tệp dài, preview chỉ hiển thị tối đa **4.096 ký tự**, kèm thông báo đã rút gọn nếu phát hiện còn nội dung.
- Với MIME không thuộc **text/** hoặc **application/json**, hàm đọc ở demo từ chối bằng lỗi có kiểm soát.
- Với tệp encoding khác UTF-8, preview có thể sai ký tự. Đây là giới hạn của demo, không phải lý do đổi ContentResolver sang File.
- Với metadata SIZE không có, UI hiển thị **Không rõ**, không hiển thị **0 byte** như một giá trị suy đoán.

### 12.7. Ma trận kiểm thử gợi ý

| Ca | Hành động/điều kiện | Trạng thái cần kiểm tra |
| --- | --- | --- |
| 01 | Chọn .txt UTF-8 từ Files | Callback có URI; tên, nội dung đọc được. |
| 02 | Nhấn Back/Cancel trong picker | Callback null; không crash, không mất dữ liệu cũ ngoài ý muốn. |
| 03 | Chọn .md hợp lệ | MIME phù hợp theo provider; preview hiển thị văn bản. |
| 04 | Chọn .json thử nghiệm | Dữ liệu được xem như văn bản; chưa parse JSON nghiệp vụ. |
| 05 | Chọn tệp lớn | Preview được cắt; không đọc toàn file vào RAM. |
| 06 | Chọn tài liệu không được hỗ trợ | Không cố đọc binary bằng parser văn bản. |
| 07 | Provider không có cột SIZE | Giao diện không hiển thị kích thước giả. |
| 08 | Xoay màn hình sau khi chọn | ViewModel giữ state; không bật lại picker ngoài ý muốn. |
| 09 | Đóng/mở app khi có persisted READ | DataStore khôi phục URI, ContentResolver mở lại nếu tài liệu còn. |
| 10 | URI còn nhưng quyền duy trì đã mất | Yêu cầu chọn lại; không cố truy cập ngoài phạm vi grant. |
| 11 | File được di chuyển/xóa | Có lỗi đọc được xử lý, không crash. |
| 12 | Provider đám mây offline | Có thông báo lỗi/thử lại hoặc đọc được cache tùy provider. |
| 13 | Chọn tài liệu mới sau tài liệu cũ | Trạng thái và DataStore chuyển sang tài liệu mới theo quyền. |
| 14 | Nhấn Bỏ lựa chọn | Xóa URI lưu, trả persisted grant cũ nếu có, không xóa file gốc. |
| 15 | Tạo tệp mới bằng CreateDocument | Dùng OutputStream ghi đúng nội dung; xử lý cancel/lỗi. |
| 16 | Chọn thư mục bằng OpenDocumentTree | Chỉ truy cập cây được cấp, không lách giới hạn Android 11+. |
| 17 | Provider trả URI không có đường dẫn vật lý | Đọc được bằng ContentResolver nếu provider hỗ trợ. |
| 18 | Quyền chỉ READ, thử sửa file gốc | Không ghi được hoặc phải yêu cầu quyền WRITE hợp lệ; không nâng quyền ngầm. |
| 19 | Process chết trong lúc preview | Không giả định operation đã hoàn tất; khi mở lại kiểm tra quyền/URI và xử lý lỗi. |
| 20 | Thiết bị khác, provider khác | Không dựa vào tiền tố URI hoặc một file path cố định. |

**Khi ghi biên bản**, ghi Android API level, phiên bản app debug, nhà cung cấp tài liệu, MIME thực tế, trạng thái quyền READ và hành vi sau từng thao tác. Không đưa content URI hoặc tên tệp nhạy cảm vào ảnh/log công khai.

## 13. Bảo mật và quyền riêng tư khi mở tài liệu người dùng

### 13.1. Nguyên tắc quyền tối thiểu

Chỉ yêu cầu **READ** nếu mục đích là đọc. Chỉ yêu cầu WRITE khi thực sự cần chỉnh sửa tài liệu. Khi không còn dùng một URI đã được duy trì, cân nhắc **releasePersistableUriPermission** theo đúng cờ.

**Không lấy việc người dùng chọn một tài liệu làm quyền truy cập toàn bộ tài khoản cloud hoặc tất cả file của họ.** App chỉ có quyền trên phạm vi URI đã được cấp theo hệ thống/provider.

### 13.2. Không log toàn bộ URI hoặc nội dung tệp

Một content URI hoặc tên file có thể chứa định danh của nhà cung cấp, tài khoản, đường dẫn tài liệu hoặc thông tin nội bộ khác. Nội dung tài liệu có thể là ghi chú riêng tư, thông tin tài chính hoặc dữ liệu nhạy cảm.

Nếu cần chẩn đoán lỗi:

- Dùng tệp giả trên máy test.
- Log một mã lỗi/loại provider và thời điểm ở mức cần thiết, tránh body tài liệu.
- Không ghi token, URI đầy đủ và nội dung văn bản vào crash report hoặc analytics theo mặc định.
- Hạn chế ảnh chụp màn hình hiển thị nội dung nhạy cảm trong báo cáo debug.
- Khi sao chép tài liệu vào vùng app, áp dụng chính sách lưu, xóa, backup và phân tách tài khoản của dữ liệu mới.

**Preferences DataStore không phải kho mã hóa bí mật theo mặc định.** Lưu URI không tương đương với lưu access token, nhưng URI vẫn có thể nhạy cảm tùy provider. Nếu dữ liệu có yêu cầu bảo mật cao, cần đánh giá cơ chế lưu và chính sách quyền riêng tư tương ứng.

### 13.3. Đọc tài liệu không đáng tin

Người dùng có thể chọn file rất lớn, sai MIME, chứa Unicode điều khiển, JSON lỗi hoặc nội dung được chế tạo để làm ứng dụng ngốn tài nguyên.

Trong demo, ta chỉ hiển thị văn bản giới hạn chiều dài. Nếu ứng dụng thực hiện parse/nhập nội dung:

1. Kiểm tra kích thước/byte và đặt giới hạn tổng.
2. Dùng parser phù hợp và xử lý lỗi cú pháp, không thực thi nội dung tài liệu như code.
3. Đọc trong background, áp dụng cancellation và tránh block main thread.
4. Không tin DISPLAY_NAME để tạo đường dẫn hệ thống hoặc chạy lệnh.
5. Nếu phát hiện MIME không nhất quán với nội dung, từ chối hoặc yêu cầu người dùng xác nhận định dạng theo chính sách.
6. Với các định dạng phức tạp như PDF/Office, dùng thư viện parser có bảo trì và sandbox thích hợp thay vì coi đó là tệp text.

### 13.4. Khi người dùng đăng xuất hoặc đổi tài khoản

Nếu ứng dụng có nhiều tài khoản, một URI đã chọn trong tài khoản A không nên tự động xuất hiện trong giao diện của B mà không có chính sách rõ.

Các lựa chọn:

- Lưu URI **theo account key**, và kiểm tra lại phiên/quyền trước khi hiển thị.
- Xóa URI và release grant khi đăng xuất nếu dữ liệu thuộc riêng phiên A.
- Chỉ giữ URI chung nếu đó thực sự là tài liệu thuộc phạm vi ứng dụng trên thiết bị, và người dùng đã hiểu rõ chính sách.

**Đừng đặt tên preference là selected_uri chung cho mọi tài khoản rồi tự suy luận rằng nội dung được phép chia sẻ qua các phiên.**

## 14. Lỗi thường gặp và cách sửa

### Lỗi 1 — Dùng File(uri.path) để mở content URI

~~~kotlin
// Không đúng cho content URI nói chung:
val file = java.io.File(uri.path.orEmpty())
val content = file.readText()
~~~

**Vì sao sai:** URI là định danh của documents provider, không phải đường dẫn file mà app có quyền truy cập trực tiếp. **Sửa:** dùng ContentResolver.openInputStream(uri).

### Lỗi 2 — Chọn GetContent rồi lưu URI như thể có quyền lâu dài

GetContent thường cung cấp quyền tạm thời phục vụ nhập nội dung. **Sửa:** nếu cần mở lại tài liệu trong tương lai, dùng OpenDocument và thử duy trì grant đúng cờ; nếu chỉ cần bản sao, đọc/nhập vào kho ứng dụng.

### Lỗi 3 — Lưu URI vào DataStore mà không giữ permission

Sau khi app khởi động lại, URI có thể vẫn là String hợp lệ nhưng ContentResolver không còn quyền truy cập. **Sửa:** chỉ ghi như một lựa chọn có thể phục hồi khi quyền persistable được cấp; khôi phục phải kiểm tra persistedUriPermissions.

### Lỗi 4 — Xin READ + WRITE dù chỉ được cấp READ

Hàm takePersistableUriPermission có thể ném SecurityException. **Sửa:** xin đúng các flag đã được cấp và cần dùng, theo trường hợp OpenDocument của bài chỉ cần READ.

### Lỗi 5 — Đọc toàn bộ tệp lớn trên main thread

Provider có thể chậm, tài liệu có thể rất lớn. **Sửa:** dùng Dispatchers.IO, đọc theo stream, đặt giới hạn kích thước, đóng stream bằng use.

### Lỗi 6 — Giả định OpenableColumns.SIZE luôn tồn tại

Provider có thể trả null hoặc không có cột. **Sửa:** kiểm tra index, isNull; UI hiển thị “Không rõ”.

### Lỗi 7 — Nhận null từ picker rồi báo “lỗi dữ liệu”

Người dùng hủy chọn là tình huống bình thường. **Sửa:** xử lý Uri? ngay trong callback, giữ lựa chọn cũ nếu phù hợp UX.

### Lỗi 8 — Gọi launcher.launch() trong thân composable

Recomposition có thể lặp lời gọi, mở picker nhiều lần ngoài ý muốn. **Sửa:** chỉ launch từ sự kiện người dùng như Button.onClick.

### Lỗi 9 — Giữ Uri rồi coi file không bao giờ thay đổi

Tài liệu thuộc provider có thể bị sửa/xóa. **Sửa:** khi cần dữ liệu mới phải đọc lại, xử lý lỗi provider và chính sách bản sao/cache riêng.

### Lỗi 10 — Dùng OpenDocumentTree thay cho một file đơn

Yêu cầu quyền thư mục rộng hơn nhu cầu, có thể bị hệ thống chặn ở vị trí nhạy cảm. **Sửa:** dùng OpenDocument cho một tài liệu, chỉ dùng OpenDocumentTree khi chức năng thật cần cả cây.

### Lỗi 11 — Ghi đè file mà không kiểm tra WRITE permission

Quyền READ không tự mang quyền WRITE; chế độ "w" của provider cũng không nhất thiết xóa nội dung cũ theo ý định. **Sửa:** dùng CreateDocument cho bản xuất mới, hoặc kiểm tra quyền và mode phù hợp khi cập nhật tài liệu gốc.

### Lỗi 12 — Tưởng tài liệu cloud là file luôn nằm trong bộ nhớ

Không phải content URI nào cũng có dữ liệu offline. **Sửa:** xử lý IOException, thử lại khi có mạng hoặc cung cấp tính năng nhập bản sao để dùng offline.

### Lỗi 13 — Nhầm bản xem trước với bản sao đầy đủ

Một preview 4.096 ký tự không đủ để khôi phục mọi nội dung. **Sửa:** dùng pipeline import riêng khi cần lưu toàn bộ tài liệu, với giới hạn và xác nhận ghi Room/filesDir.

### Lỗi 14 — Bỏ qua việc thu hồi grant không còn dùng

Ứng dụng thay tài liệu liên tục có thể giữ quá nhiều persisted grants mà không còn nhu cầu. **Sửa:** release grant của URI cũ khi không cần, theo đúng cờ được cấp và chính sách bảo tồn lựa chọn.

## 15. Bài tập thực hành

### Bài 1 — Chọn đúng cơ chế lưu trữ

Với mỗi nhu cầu, hãy chọn **DataStore, Room, filesDir, OpenDocument, CreateDocument, OpenDocumentTree hoặc Photo Picker** và giải thích ngắn:

1. Người dùng chọn một file .txt ở Downloads để xem nội dung.
2. Ứng dụng lưu theme sáng/tối.
3. Người dùng chọn nơi xuất bản sao ghi chú ra .txt.
4. Ứng dụng tự lưu hàng trăm ghi chú, hỗ trợ tìm kiếm theo tiêu đề.
5. Người dùng muốn cấp cho ứng dụng quyền duyệt nhiều file trong một thư mục riêng.
6. Người dùng chỉ muốn chọn ảnh làm avatar.

### Bài 2 — Phân tích kết quả Uri?

Người dùng đã chọn **ghi-chu.txt** và thấy preview. Sau đó họ nhấn **Chọn tài liệu**, mở picker nhưng chọn Cancel. Hãy mô tả callback nhận gì, có phải lỗi đọc tài liệu không, và có nên tự xóa preview cũ không.

### Bài 3 — Phát hiện bug đường dẫn

Đoạn code sau cố đọc một tài liệu do SAF trả về:

~~~kotlin
val path = uri.path ?: return
val content = java.io.File(path).readText()
~~~

Giải thích tại sao nó có thể hoạt động trong một thử nghiệm đơn lẻ nhưng thất bại với tài liệu cloud hoặc provider khác. Viết lại hướng tiếp cận đúng bằng ContentResolver và cho biết việc đọc nên chạy ở dispatcher nào.

### Bài 4 — Kiểm tra quyền lâu dài

Một ứng dụng:

1. Gọi OpenDocument.
2. Nhận URI và lưu uri.toString() vào DataStore.
3. Người dùng kết thúc ứng dụng rồi mở lại.
4. Ứng dụng gọi openInputStream trên URI đã lưu mà không kiểm tra permission.

Nêu lỗi trong quy trình trên. Viết thứ tự thao tác đúng từ nhận URI, yêu cầu persisted READ, lưu DataStore và khôi phục sau lần khởi động mới.

### Bài 5 — Quyền READ và WRITE

Người dùng chọn tài liệu để xem. Ứng dụng gọi:

~~~kotlin
resolver.takePersistableUriPermission(
    uri,
    Intent.FLAG_GRANT_READ_URI_PERMISSION or
        Intent.FLAG_GRANT_WRITE_URI_PERMISSION
)
~~~

Nếu provider chỉ cấp READ, có thể xảy ra điều gì? Hãy đề xuất cách xử lý khi chỉ cần xem, và cơ chế nào phù hợp khi cần xuất một tài liệu mới.

### Bài 6 — Tài liệu bị xóa hoặc provider offline

Sau khi quyền READ đã được duy trì và URI đã được lưu:

- Trường hợp A: người dùng xóa tài liệu khỏi provider.
- Trường hợp B: tài liệu còn trên dịch vụ đám mây nhưng đang mất mạng.
- Trường hợp C: hệ thống thu hồi persisted READ grant.

Hãy cho biết **persistedUriPermissions** và **DataStore** có thể cho biết gì, còn phải thử thao tác nào để phân biệt các trường hợp, và UI nên phản hồi ra sao.

### Bài 7 — Tài liệu dài và metadata thiếu

Provider trả tài liệu rất lớn, MIME là **text/plain** nhưng không trả **OpenableColumns.SIZE**. Ứng dụng cần xem trước tối đa 4.096 ký tự.

Hãy chọn cách đọc phù hợp, giải thích vì sao không gọi **readText()** trên toàn stream, vì sao sizeBytes nên nullable và cách báo nội dung đã bị cắt.

### Bài 8 — Tạo tài liệu thay vì sửa tài liệu cũ

Người dùng muốn xuất nội dung ghi chú hiện tại thành **bao-cao.txt** ở nơi họ chọn. Hãy viết các bước từ **CreateDocument("text/plain")**, nhập tên gợi ý, nhận URI, ghi qua OutputStream và thông báo thành công.

Điều gì xảy ra khi người dùng hủy picker? Tại sao không nên dùng đường dẫn File được suy từ URI mới?

### Bài 9 — Chọn thư mục đúng phạm vi

Một ứng dụng cần đọc nhiều báo cáo trong một thư mục người dùng chọn. Lập trình viên muốn dùng **OpenDocumentTree** rồi đệ quy toàn bộ bộ nhớ thiết bị, bao gồm **Android/data**.

Hãy chỉ ra những giả định sai về quyền và giới hạn Android. Đề xuất giải pháp thu hẹp phạm vi cho đúng nhu cầu, cùng chính sách xử lý thư mục lớn.

### Bài 10 — Nhập tài liệu vào Room để dùng offline

Người dùng chọn một file .txt từ provider cloud. Sản phẩm yêu cầu nội dung vẫn đọc được khi không có mạng và có thể đồng bộ qua WorkManager.

Hãy vẽ luồng dữ liệu từ **SAF → ContentResolver → kiểm tra giới hạn/parse → Room → Flow → ViewModel → Compose** và luồng WorkManager khi kết nối trở lại. Giải thích:

- URI với persisted grant có đủ để bảo đảm đọc offline không?
- Có được dùng preview 4.096 ký tự làm bản nhập đầy đủ không?
- Hai lần nhập cùng một tài liệu cần xử lý trùng bằng cách nào?
- Thế nào là “đã nhập vào Room” và “đã đồng bộ server”?

### Bài 11 — Thiết kế kiểm thử hồi quy

Tạo một bảng kiểm thử gồm ít nhất **8 tình huống**, trong đó bắt buộc có: chọn/hủy, xoay, khôi phục sau process restart, mất grant, cloud offline, tài liệu dài, MIME khác và bỏ lựa chọn. Với mỗi tình huống, ghi **đầu vào, bước thao tác, kết quả quan sát và lỗi cần ngăn**.

### Gợi ý tự đối chiếu

- **Bài 1:** OpenDocument cho .txt, DataStore cho theme, CreateDocument cho bản xuất, Room cho nhiều ghi chú, OpenDocumentTree cho cây do người dùng chọn, Photo Picker cho ảnh avatar.
- **Bài 2:** callback có thể nhận null, là thao tác hủy bình thường. Có thể giữ preview cũ vì người dùng chưa chọn tài liệu khác; không cần biến Cancel thành IOException.
- **Bài 3:** URI không phải file path. Dùng **contentResolver.openInputStream(uri)** và đọc stream trong **Dispatchers.IO** với use, giới hạn dữ liệu. Không suy ra đường dẫn từ uri.path.
- **Bài 4:** DataStore chỉ giữ chuỗi URI. Với OpenDocument, cố duy trì READ khi grant cho phép; sau khi có quyền bền mới lưu lựa chọn. Khi restore cần kiểm tra persistedUriPermissions và thực sự mở stream, xử lý khi tệp đã mất.
- **Bài 5:** yêu cầu thêm WRITE khi không được cấp có thể ném SecurityException. Chỉ xin READ khi xem. Muốn tạo bản xuất mới, dùng CreateDocument và openOutputStream của URI được trả.
- **Bài 6:** DataStore có thể còn URI trong cả ba trường hợp. Persisted grant có thể còn ở A/B nhưng không bảo đảm openInputStream thành công; ở C grant không còn. Cần thử đọc stream và xử lý FileNotFound/SecurityException/IOException theo provider, không tự khẳng định tất cả lỗi nghĩa là file đã xóa.
- **Bài 7:** đọc giới hạn bằng Reader/stream trong IO, có thêm một ký tự để xác định truncated. Không giả định SIZE có sẵn; hiển thị kích thước là “Không rõ” nếu provider không trả.
- **Bài 8:** CreateDocument mở picker, người dùng chọn tên/vị trí, URI trả về được dùng với ContentResolver.openOutputStream rồi ghi UTF-8 trong IO, dùng use; chỉ báo thành công sau khi ghi/close xong. Hủy trả null; không tự tạo File từ URI.
- **Bài 9:** tree grant chỉ áp dụng phạm vi được người dùng/hệ thống cho phép; Android 11+ chặn một số gốc/vị trí nhạy cảm. Chỉ duyệt cây cần dùng, không quét tùy tiện, xử lý danh sách lớn bằng cơ chế giới hạn/paging thích hợp.
- **Bài 10:** URI có thể trỏ tài liệu cloud nên không bảo đảm offline. Import thật phải đọc đủ nội dung trong giới hạn, ghi Room bằng transaction và có khóa/tài liệu gốc/phiên bản để xử lý nhập lại; preview không phải bản đầy đủ. WorkManager đồng bộ sau, tách trạng thái local-save và remote-sync.
- **Bài 11:** kết quả cần quan sát bao gồm trạng thái URI, persisted READ, Preview/metadata, lỗi provider, DataStore và hành vi sau khi tạo lại Activity/process. Không nhất thiết mọi provider sẽ giống nhau; phải ghi rõ môi trường.

## 16. Checklist trước khi phát hành

- [ ] Chọn **OpenDocument** cho một tài liệu cần đọc lại, không lạm dụng GET_CONTENT hoặc OpenDocumentTree.
- [ ] Dùng **rememberLauncherForActivityResult** và chỉ gọi launch từ tương tác người dùng.
- [ ] Xử lý null khi người dùng hủy picker, không crash.
- [ ] Chỉ chấp nhận kiểu dữ liệu phù hợp, không tin MIME/metadata một cách tuyệt đối.
- [ ] Đọc bằng **ContentResolver**, không dùng File(uri.path).
- [ ] Chuyển I/O sang Dispatchers.IO hoặc một luồng xử lý bất đồng bộ thích hợp.
- [ ] Đóng stream/cursor bằng use; giới hạn kích thước dữ liệu được đọc/giải mã.
- [ ] Dùng **takePersistableUriPermission** với đúng cờ quyền đã được cấp và cần sử dụng.
- [ ] Chỉ lưu URI làm lựa chọn lâu dài khi có persisted grant phù hợp.
- [ ] Khi khôi phục, kiểm tra grant và xử lý file đã xóa, provider offline hoặc quyền bị thu hồi.
- [ ] Khi đổi tài liệu/bỏ lựa chọn, trả grant cũ nếu không còn cần.
- [ ] Không tự xin quyền bộ nhớ rộng chỉ vì tính năng mở một tài liệu SAF.
- [ ] Nếu tạo tệp mới, dùng CreateDocument và kiểm tra ghi qua OutputStream hoàn tất.
- [ ] Nếu chọn thư mục, chỉ làm việc trong cây được cấp và tuân thủ hạn chế Android hiện đại.
- [ ] Không coi bản xem trước ngắn là bản import đầy đủ hoặc bản backup.
- [ ] Phân biệt **DataStore lưu URI**, **Room lưu dữ liệu ứng dụng** và **server lưu bản đồng bộ**.
- [ ] Dữ liệu riêng tư không bị log/export/sao chép ngoài chính sách đã công bố.
- [ ] Kiểm thử ít nhất hai nhà cung cấp tài liệu nếu ứng dụng nhắm tới nhiều nguồn lưu.
- [ ] Kiểm thử xoay màn hình, đóng/mở ứng dụng, mất mạng, mất quyền và tài liệu lớn.
- [ ] Kiểm tra lỗi/tính năng trên các phiên bản Android và thiết bị mục tiêu trước khi phát hành qua Google Play.

## 17. Tài liệu tham khảo

- **Android Developers — Access documents and other files from shared storage:** https://developer.android.com/training/data-storage/shared/documents-files
- **Android Developers — ActivityResultContracts.OpenDocument:** https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.OpenDocument
- **Android Developers — ActivityResultContracts.CreateDocument:** https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.CreateDocument
- **Android Developers — ActivityResultContracts.OpenDocumentTree:** https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.OpenDocumentTree
- **Android Developers — DataStore:** https://developer.android.com/topic/libraries/architecture/datastore
- **Android Developers — DocumentFile:** https://developer.android.com/reference/androidx/documentfile/provider/DocumentFile

Tên màn hình, vị trí nút trong DocumentsUI và mức hỗ trợ của một provider có thể khác giữa thiết bị, phiên bản Android và ứng dụng lưu trữ. Khi phát triển sản phẩm, xác minh API và hành vi thực tế trên các thiết bị mục tiêu thay vì dựa vào một đường dẫn hoặc một provider duy nhất.

## 18. Ghi nhớ

**Storage Access Framework là cơ chế để người dùng chủ động chọn tài liệu và cấp cho ứng dụng quyền truy cập trong phạm vi phù hợp.** Kết quả của OpenDocument là **content URI**, không phải đường dẫn file. Muốn đọc, hãy đi qua **ContentResolver**; muốn mở lại sau khi ứng dụng khởi động mới, phải duy trì được quyền URI phù hợp và lưu URI như một tham chiếu, ví dụ bằng **Preferences DataStore**.

Trong ứng dụng Kotlin và Jetpack Compose, hãy dùng **Activity Result API** cho picker, **ViewModel/StateFlow** để quản lý trạng thái, **Dispatchers.IO** để đọc stream có giới hạn và xử lý hủy/quyền/provider rõ ràng. Với nghiệp vụ nhập ghi chú để dùng offline, **Room** lưu bản sao có kiểm soát và **WorkManager** đồng bộ khi có mạng; đừng đánh đồng quyền đọc một tài liệu cloud với bản sao đã lưu trên thiết bị.

Thiết kế đúng phạm vi quyền, kiểm thử nhiều provider và xử lý tình huống tài liệu không còn khả dụng giúp ứng dụng tôn trọng dữ liệu người dùng, hoạt động ổn định và sẵn sàng cho kiểm thử trên thiết bị cũng như phát hành qua Google Play.
