# Giữ hoặc thu hồi quyền URI theo thời gian sử dụng

Trong một ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, người dùng có thể chọn tệp PDF đính kèm vào ghi chú, mở ảnh từ một ứng dụng lưu trữ đám mây hoặc xuất bản sao dữ liệu qua trình chọn tệp của hệ thống. Kết quả thường là một **`content:// URI`**, không phải đường dẫn tuyệt đối đến tệp. Việc có chuỗi URI không tự chứng minh ứng dụng còn quyền đọc hoặc sửa nội dung đó sau vài phút, sau khi Activity đóng hay khi **WorkManager** chạy một tác vụ nhập tệp vào ngày hôm sau.

Bài thuộc chương **DataStore và tệp** hướng dẫn tổ chức **vòng đời quyền truy cập URI**: nhận quyền tạm thời khi người dùng chọn, chủ động lưu quyền (*persist*) nếu nguồn hỗ trợ, lưu tham chiếu trong **DataStore**, kiểm tra quyền khi sử dụng, phối hợp với công việc nền và **thu hồi quyền khi không cần**. Ví dụ xuyên suốt là tính năng **“Đính kèm PDF vào ghi chú”** của ứng dụng Android có ViewModel, Room và đồng bộ offline-first. Room có thể lưu metadata đính kèm, nhưng không thay quyền truy cập do Android và nhà cung cấp tệp cấp.

## 1. Mục tiêu và tình huống học tập

Sau bài học, bạn có thể:

1. Phân biệt **URI**, quyền đọc/ghi tạm thời, **persistable URI permission** và quyền đã được lưu qua lần khởi động ứng dụng.
2. Sử dụng **Storage Access Framework (SAF)** với `ACTION_OPEN_DOCUMENT`, lấy đúng cờ quyền trong kết quả và gọi `ContentResolver.takePersistableUriPermission()` khi hợp lệ.
3. Giải thích tại sao **lưu chuỗi URI trong DataStore không đồng nghĩa lưu quyền**; hai thao tác thuộc hai hệ thống khác nhau.
4. Dùng `ContentResolver.persistedUriPermissions` để kiểm tra grant đã giữ, rồi thử mở `InputStream` thật để phát hiện tệp biến mất/quyền bị thay đổi.
5. Thiết kế chính sách **giữ, làm mới hoặc thu hồi** quyền theo phiên sử dụng, công việc WorkManager, đổi tài khoản và hành động xóa đính kèm.
6. Xử lý `SecurityException`, `FileNotFoundException` và `IOException` mà không mặc định mọi lỗi đều là “người dùng thu hồi quyền”.
7. Lập ma trận kiểm thử Compose/SAF, process death, reboot, nhà cung cấp tệp, worker nền và các tình huống quyền bị thu hồi.

**Dữ liệu ví dụ:** người dùng chọn `document.pdf` từ nhà cung cấp tài liệu bằng trình chọn hệ thống; ứng dụng cần đọc tệp lúc xem trước và có thể để **WorkManager** nhập nội dung khi đủ điều kiện. URI giả định `content://com.example.documents/document/42` chỉ để minh họa, **không trỏ đến tệp thực**. Không coi URI này là khóa truy cập toàn cục; quyền được quản lý riêng theo ứng dụng/nhà cung cấp.

## 2. URI không phải đường dẫn file và cũng không phải giấy phép vĩnh viễn

Một URI kiểu `content://...` xác định một tài nguyên mà **ContentProvider** quản lý. Ứng dụng mở tài nguyên qua `ContentResolver`, ví dụ `openInputStream(uri)`, không dùng `File(uri.path)` rồi đọc trực tiếp từ filesystem. Tệp có thể nằm trong bộ nhớ thiết bị, ổ đĩa đám mây hoặc nhà cung cấp quản lý riêng; Android chỉ trao cho app quyền theo **phạm vi và thời hạn** đã cấp.

| Khái niệm | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| **URI** | Định danh tài liệu/ảnh do provider cung cấp. | Không chứng minh app có quyền đọc, tệp còn tồn tại hoặc ở một đường dẫn cố định. |
| **Temporary URI grant** | Quyền được cấp tạm trong một ngữ cảnh tương tác/intent. | Không bảo đảm còn dùng được sau khi ngữ cảnh cấp quyền kết thúc, process chết hay reboot. |
| **Persistable URI grant** | Khả năng được phép gọi `takePersistableUriPermission()` để giữ grant lâu hơn. | Không phải mọi URI `content://` đều hỗ trợ; phải có quyền được cấp hợp lệ. |
| **Persisted URI permission** | Quyền đã được hệ thống lưu qua lời gọi `takePersistableUriPermission()` thành công. | Không bảo đảm tệp không bị xóa/chuyển, provider luôn online hoặc người dùng không thể thu hồi. |
| **DataStore Preferences** | Lưu URI dạng text và lựa chọn của app trên bộ nhớ ứng dụng. | **Không cấp, giữ hay gia hạn** permission ở mức Android. |
| **Room** | Lưu metadata và trạng thái import/sync theo tài khoản. | Không thay quyền Android do ContentProvider cấp và không thay authorization backend. |

Phân biệt **mức quyền**: `FLAG_GRANT_READ_URI_PERMISSION` cho đọc, `FLAG_GRANT_WRITE_URI_PERMISSION` cho ghi. Nếu chỉ cần nhập PDF, **chỉ giữ quyền đọc**; không xin/giữ quyền ghi chỉ vì provider có thể cung cấp. Quyền ghi còn phụ thuộc khả năng chỉnh sửa của tài liệu/provider; cờ quyền không tự bảo đảm mọi thao tác ghi đều thành công.

### 2.1. Tại sao không sử dụng `file://` hoặc đường dẫn nhận từ URI?

Một URI do SAF trả về **không được biến thành path** bằng cách cắt `uri.path`. Path là phần định danh theo quy ước của provider, không nhất thiết là đường dẫn file thật mà app truy cập được. Đúng hơn:

```kotlin
// Đúng: đọc qua provider đang nắm tài nguyên.
val stream = context.contentResolver.openInputStream(uri)

// Sai: xem path của content URI như đường dẫn filesystem.
// val file = File(uri.path!!)
// val bytes = file.readBytes()
```

Quyền truy cập từ SAF được cấp bởi một **hành động người dùng** và cơ chế quản lý URI permission của Android. Không tự thử đọc các URI của ứng dụng khác không được cấp, không suy đoán document ID hay dùng quy tắc “đoán path”.

## 3. Các cách chọn tệp và phạm vi quyền khác nhau

| Cách chọn | Mục đích phổ biến | Điều cần biết về việc giữ quyền |
| --- | --- | --- |
| `Intent.ACTION_OPEN_DOCUMENT` | Người dùng chọn một **tài liệu** để app mở lại sau này. | Hỗ trợ mô hình **persistable grants** của SAF; app cần gọi `takePersistableUriPermission()` nếu định sử dụng lâu dài. |
| `Intent.ACTION_CREATE_DOCUMENT` | Người dùng tạo một tài liệu đích để app ghi/xuất dữ liệu. | Có thể nhận quyền đọc/ghi phù hợp và giữ grant khi hợp lệ; phải kiểm tra cờ nhận được. |
| `Intent.ACTION_OPEN_DOCUMENT_TREE` | Người dùng chọn **một cây thư mục** để thao tác nhiều tệp. | Grant cho cây có phạm vi khác một tệp đơn; cần chính sách giới hạn, chỉ giữ khi thật sự cần. |
| `Intent.ACTION_GET_CONTENT` | Người dùng lấy một tệp/đoạn dữ liệu **cho phiên sử dụng hiện tại**. | Không giả định kết quả hỗ trợ giữ quyền qua reboot; nếu cần lâu dài, ưu tiên `ACTION_OPEN_DOCUMENT` hoặc sao chép vào bộ nhớ riêng theo chính sách. |
| Android Photo Picker | Chọn ảnh/video qua trình chọn phù hợp nền tảng. | Có cơ chế grant riêng; một số luồng hỗ trợ giữ quyền dài hơn, nhưng **không tự giả định** giống mọi kết quả SAF. Kiểm tra API/triển khai thực tế. |
| URI từ `ACTION_SEND`/`FileProvider` | Chia sẻ tệp giữa ứng dụng. | Thường là quyền tạm theo intent; không tự gọi take-persistable trừ khi nguồn **thực sự cấp grant đó**. |

**Nguyên tắc chọn API:** muốn tiếp tục đọc tài liệu được người dùng chọn ở nhiều phiên sử dụng, nên bắt đầu với `ACTION_OPEN_DOCUMENT`. Muốn nhận nội dung một lần rồi tự quản lý bản sao, có thể **sao chép dữ liệu vào bộ nhớ app** khi grant tạm còn hợp lệ, sau đó đóng stream và không cần giữ quyền URI ngoài. Hai mô hình này có chi phí lưu trữ và yêu cầu bảo mật khác nhau.

### 3.1. Luồng giữ quyền đọc cho PDF

```text
Người dùng nhấn "Chọn PDF"
          │
          ▼
ACTION_OPEN_DOCUMENT + CATEGORY_OPENABLE + application/pdf
          │
          ▼
Hệ thống trả URI + cờ quyền thực sự được cấp
          │
          ▼
Kiểm tra có READ grant, người dùng đã chọn thành công
          │
          ▼
takePersistableUriPermission(uri, READ)
          │ thành công → hệ thống ghi persisted grant
          ▼
DataStore lưu URI của tài liệu đã chọn
          │
          ▼
Mỗi lần sử dụng: kiểm tra grant → openInputStream thật
          │
          ├── đọc được → xem/nhập/sync theo chính sách
          └── lỗi → thông báo, cho chọn lại hoặc xử lý retry phù hợp
```

**Thứ tự quan trọng:** lưu text URI trong DataStore **trước khi giữ grant** có thể để lại một tham chiếu mà app không còn khả năng đọc. Ưu tiên gọi `takePersistableUriPermission()` thành công rồi mới lưu URI bền vững; nếu thao tác DataStore sau đó thất bại, cần chính sách dọn grant mới để tránh giữ quyền thừa.

## 4. Compose: mở hệ thống chọn tài liệu và nhận cờ quyền

Ví dụ dưới đây dùng `ActivityResultContracts.StartActivityForResult` thay vì `OpenDocument` để có **Intent kết quả cùng các cờ grant**. Điều này đặc biệt hữu ích khi cần phân biệt đọc và ghi. `Intent.ACTION_OPEN_DOCUMENT` cùng `CATEGORY_OPENABLE` mở tài liệu mà app có thể đọc qua stream:

```kotlin
// com.example.notes.ui.PickPdfButton.kt
package com.example.notes.ui

import android.app.Activity
import android.content.Intent
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun PickPdfButton(
    onPicked: (uri: Uri, grantedFlags: Int) -> Unit,
    onInvalidResult: () -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.StartActivityForResult()
    ) { result ->
        val intent = result.data
        val uri = intent?.data
        val flags = intent?.flags ?: 0

        if (result.resultCode == Activity.RESULT_OK &&
            uri != null &&
            flags and Intent.FLAG_GRANT_READ_URI_PERMISSION != 0
        ) {
            onPicked(uri, flags)
        } else if (result.resultCode == Activity.RESULT_OK) {
            // Không lưu một URI chưa có quyền đọc hợp lệ.
            onInvalidResult()
        }
        // RESULT_CANCELED là người dùng hủy thao tác, không phải lỗi.
    }

    Button(
        onClick = {
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "application/pdf"
            }
            launcher.launch(intent)
        }
    ) {
        Text("Chọn PDF")
    }
}
```

Từ kết quả, mã ứng dụng có thể giữ **chỉ cờ đọc**:

```kotlin
val readFlag = Intent.FLAG_GRANT_READ_URI_PERMISSION
if (grantedFlags and readFlag != 0) {
    contentResolver.takePersistableUriPermission(uri, readFlag)
}
```

Thường ứng dụng gọi đoạn này trong repository/service quản lý quyền, không gọi trực tiếp trong Composable khi muốn test và quản lý lỗi một cách nhất quán.

### 4.1. Không xin quyền ghi chỉ vì muốn “phòng xa”

Nếu ứng dụng cần cập nhật một tài liệu đã tồn tại, phải kiểm tra cả **quyền được cấp** và **khả năng chỉnh sửa tài liệu**. Ví dụ `grantedFlags and FLAG_GRANT_WRITE_URI_PERMISSION != 0` mới cho phép cân nhắc gọi `takePersistableUriPermission(uri, WRITE)`. Đối với tính năng chỉ nhập PDF để đọc, việc giữ WRITE là dư thừa.

Nếu `takePersistableUriPermission()` ném `SecurityException`, grant hiện tại **không được phép giữ**, đã mất hiệu lực hoặc cờ yêu cầu không phù hợp. Không retry vô hạn cùng URI mà không có tương tác người dùng; hãy thông báo rõ ràng, đề nghị chọn lại bằng SAF hoặc sao chép dữ liệu trong phiên còn quyền (nếu hợp đồng tính năng cho phép). **Không suy rằng mọi URI `content://` có thể được persist.**

### 4.2. Một API gọn hơn và giới hạn của nó

`ActivityResultContracts.OpenDocument()` có thể được dùng như một cách gọn để chọn tài liệu theo MIME types:

```kotlin
val launcher = rememberLauncherForActivityResult(
    ActivityResultContracts.OpenDocument()
) { uri: Uri? ->
    // Contract trả Uri?, không trả toàn bộ result Intent.flags.
    // Nếu feature cần kiểm chứng read/write flag chính xác,
    // dùng StartActivityForResult như ví dụ ở trên.
}
```

Khi dùng `OpenDocument`, ví dụ đọc-only có thể yêu cầu `takePersistableUriPermission(uri, FLAG_GRANT_READ_URI_PERMISSION)` và xử lý `SecurityException` nếu không có grant thích hợp. Tuy nhiên, không thể lấy trực tiếp các flag kết quả từ callback `Uri?` của contract này; cần biết giới hạn đó khi ứng dụng có các yêu cầu ghi hoặc provider đặc biệt.

## 5. Quyền URI thay đổi thế nào theo thời gian?

Quyền **tạm** và quyền **đã persist** có vòng đời khác nhau. Đặc biệt, việc ghi URI vào DataStore không tác động tới vòng đời nào trong hai loại quyền:

| Thời điểm / biến cố | Chỉ có grant tạm | Đã gọi `takePersistableUriPermission` thành công | Điều cần làm |
| --- | --- | --- | --- |
| Ngay sau người dùng chọn tài liệu | Thường có thể đọc theo grant vừa cấp. | Có thể đọc; quyền đã được hệ thống lưu. | Xác định app cần đọc một lần hay dùng lâu dài. |
| Activity đổi cấu hình/recompose | Grant tạm còn hay không phụ thuộc ngữ cảnh cấp quyền. | Persisted grant không phụ thuộc trạng thái Composable. | Không giữ InputStream hoặc FileDescriptor trong state UI. |
| Người dùng đóng màn/Task | Không mặc định grant còn cho một công việc tương lai. | Grant đã persist có thể tiếp tục dùng. | Nếu chỉ xử lý ngay, có thể copy vào app-private storage. |
| Process app bị hệ thống thu hồi | Không dựa vào grant tạm cho công việc sau đó. | Grant đã persist có thể được lấy lại khi process mới chạy. | Worker kiểm tra persisted grant và mở stream lại. |
| Thiết bị khởi động lại | Không dựa vào grant tạm. | Persisted grant thường vẫn tồn tại cho app. | Không suy từ DataStore: kiểm tra với resolver. |
| Người dùng thu hồi quyền qua provider/cài đặt | Không còn tin rằng vẫn truy cập được. | Grant có thể bị thu hồi, hoặc mở tài liệu vẫn có thể thất bại. | Xử lý `SecurityException` và yêu cầu chọn lại. |
| Tệp bị xóa, di chuyển hoặc provider thay đổi | URI có thể không mở được. | Grant còn trong danh sách cũng không bảo đảm tài liệu còn tồn tại. | Thử truy cập thật và xử lý lỗi. |
| Provider từ cloud mất mạng | Không thể tải tệp tại thời điểm đó. | Persisted grant không cấp kết nối mạng cho provider. | Phân biệt I/O tạm thời với lỗi quyền. |
| App gọi `releasePersistableUriPermission` | Grant tạm (nếu còn) không tự bị “đổi thành persist”. | App bỏ quyền đã giữ theo chế độ được release. | Chỉ release sau khi không còn consumer/job phụ thuộc. |
| Gỡ app / xóa dữ liệu app | Quyền của lần cài cũ không nên được xem còn hợp lệ. | Grant đã persist không phải quyền chuyển được sang lần cài mới. | Chọn lại; không phục hồi URI cũ rồi coi là đã có grant. |

**Quan trọng:** persisted grant là một **quyền truy cập có thể bị thu hồi**. Nó không tạo bản sao của tệp, không bảo đảm nội dung bất biến và không giải quyết đăng nhập vào nhà cung cấp đám mây. Sau khi tài liệu được chọn, provider có thể thay đổi nội dung mà không cần đổi URI. Nếu cần một bản nhập bất biến của tài liệu ở thời điểm T, ứng dụng phải **copy/đóng gói nội dung theo một quy trình rõ ràng** và ghi lại metadata/version theo yêu cầu sản phẩm.

### 5.1. Ba cách quản lý theo nhu cầu tính năng

| Chiến lược | Khi nào phù hợp | Chi phí/rủi ro |
| --- | --- | --- |
| **Chỉ dùng quyền tạm** | Người dùng chọn rồi xem/chuyển đổi ngay, không mở lại sau này. | Tác vụ nền trì hoãn không nên dựa vào grant tạm. |
| **Persist rồi giữ tới khi xong** | Import/upload có thể tiếp tục sau Activity đóng, process chết, reboot. | Cần theo dõi quyền đã giữ, dọn khi hoàn tất và xử lý thu hồi bất ngờ. |
| **Copy vào bộ nhớ app** | Muốn ứng dụng sở hữu một bản ổn định và kiểm soát sử dụng offline sau khi copy. | Tốn dung lượng, cần giới hạn kích thước, chính sách xóa/mã hóa/backup; giữ trách nhiệm bảo vệ bản sao. |

Ví dụ của bài chọn chiến lược **persist quyền đọc trong lúc xử lý nhập PDF**, sau đó thu hồi khi người dùng xóa liên kết hoặc công việc sử dụng URI ngoài đã kết thúc. Ứng dụng chỉ dùng file trong bộ nhớ riêng nếu đã copy hoàn toàn và được phép theo chính sách.

## 6. DataStore lưu tham chiếu, ContentResolver giữ quyền

DataStore Preferences phù hợp lưu một chuỗi URI và thời điểm ứng dụng ghi nhận lựa chọn. Nó không chứa đối tượng `InputStream` hay `ParcelFileDescriptor`; những tài nguyên đó phải được mở trong **lần sử dụng thực tế** và đóng ngay sau khi xong.

### 6.1. Khai báo DataStore Preferences một lần theo context

```kotlin
// com.example.notes.data.SelectedPdfStore.kt
package com.example.notes.data

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

private val Context.selectedPdfDataStore: DataStore<Preferences> by
    preferencesDataStore(name = "selected_pdf")

private object PdfKeys {
    val URI = stringPreferencesKey("uri")
    val SAVED_AT_MS = longPreferencesKey("saved_at_ms")
}

class SelectedPdfStore(
    context: Context
) {
    private val appContext = context.applicationContext
    private val resolver = appContext.contentResolver
    private val dataStore = appContext.selectedPdfDataStore
    private val mutex = Mutex()

    val selectedUri: Flow<Uri?> = dataStore.data.map { prefs ->
        prefs[PdfKeys.URI]?.let(Uri::parse)
    }

    fun hasPersistedRead(uri: Uri): Boolean =
        resolver.persistedUriPermissions.any { permission ->
            permission.uri == uri && permission.isReadPermission
        }

    suspend fun retainRead(uri: Uri, resultFlags: Int) {
        require(resultFlags and
            Intent.FLAG_GRANT_READ_URI_PERMISSION != 0) {
            "Intent result did not grant read access"
        }

        mutex.withLock {
            val readFlag = Intent.FLAG_GRANT_READ_URI_PERMISSION
            val existed = hasPersistedRead(uri)

            if (!existed) {
                // Có thể ném SecurityException nếu URI không persistable.
                resolver.takePersistableUriPermission(uri, readFlag)
            }

            try {
                // Chỉ lưu sau khi đã giữ được quyền đọc.
                dataStore.edit { prefs ->
                    prefs[PdfKeys.URI] = uri.toString()
                    prefs[PdfKeys.SAVED_AT_MS] =
                        System.currentTimeMillis()
                }
            } catch (failure: Exception) {
                // Nếu đây là grant MỚI do thao tác này giữ,
                // dọn best-effort khi DataStore không lưu thành công.
                if (!existed) {
                    runCatching {
                        resolver.releasePersistableUriPermission(
                            uri, readFlag
                        )
                    }
                }
                throw failure
            }
        }
    }

    // Chỉ gọi sau khi đã ngừng các consumer/worker dùng URI đó.
    suspend fun forgetAfterConsumersStopped() {
        mutex.withLock {
            val raw = dataStore.data.first()[PdfKeys.URI]
            dataStore.edit { prefs ->
                prefs.remove(PdfKeys.URI)
                prefs.remove(PdfKeys.SAVED_AT_MS)
            }

            raw?.let { rawUri ->
                val uri = Uri.parse(rawUri)
                if (hasPersistedRead(uri)) {
                    resolver.releasePersistableUriPermission(
                        uri, Intent.FLAG_GRANT_READ_URI_PERMISSION
                    )
                }
            }
        }
    }
}
```

**Cấu hình thư viện:** ví dụ dùng các artifact DataStore Preferences, Lifecycle/Compose và AndroidX Activity Result tương thích với dự án. Extension `preferencesDataStore` nên được khai báo **một lần ở phạm vi tệp**, không tạo nhiều instance DataStore trỏ vào cùng file trong các Composable/Activity. `SelectedPdfStore` nên được cung cấp ở phạm vi ứng dụng qua DI/container. `DataStore.edit()` là thao tác lưu bất đồng bộ có tính nguyên tử cho **file Preferences**, nhưng **không là transaction chung** với hệ thống cấp quyền của Android hay Room.

### 6.2. Những giới hạn chủ đích của mã ví dụ

Mẫu trên quản lý **một URI đang được chọn** và giả định repository là **chủ sở hữu duy nhất** của grant đó:

- Khi người dùng chọn URI mới, đoạn `retainRead()` **không tự thu hồi URI trước**. Cần một quy trình cleanup cho URI cũ **sau khi** chắc chắn không còn preview, import job hoặc feature khác sử dụng nó. Không tự quét toàn bộ `persistedUriPermissions` rồi release tất cả, vì những grant khác có thể thuộc feature khác.
- Nếu hai người dùng/feature cùng tham chiếu một URI, lời gọi `releasePersistableUriPermission()` của feature này có thể làm feature kia mất quyền đã persist. Hệ thống grant không tự triển khai **reference counting theo tính năng**; ứng dụng phải quản lý các tham chiếu/consumer hoặc sở hữu riêng cho từng chức năng.
- `Mutex` chỉ tuần tự hóa các lần gọi qua **cùng instance repository trong process**. Một worker, một Activity khác hoặc process khác không tự được bảo vệ bởi mutex đó. Nếu nhiều thành phần cần cùng thay đổi quyền, phải có một nơi điều phối duy nhất và dữ liệu trạng thái bền vững.
- Nếu tác vụ DataStore bị hủy **đúng lúc commit**, thao tác rollback quyền trong mã chỉ là best-effort, không phải transaction hai pha; phải có bước **reconcile** giữa grant đã persist và tham chiếu đã lưu khi khởi động/làm sạch.
- `forgetAfterConsumersStopped()` **không tự biết** WorkManager đã kết thúc; điều kiện trong tên hàm là **trách nhiệm của caller**. Cần kiểm tra/tracking công việc trước khi gọi.
- Nếu `releasePersistableUriPermission()` thất bại vì quyền đã bị hệ thống thu hồi, tham chiếu đã xóa khỏi DataStore và app cần ghi nhận trạng thái cleanup; không coi lỗi release là lý do phải mở lại tệp trái quyền.

**DataStore không mã hóa mặc định.** Một URI có thể chứa ID tài liệu hoặc thông tin nhạy cảm trong phần định danh; chỉ lưu dữ liệu tối thiểu, không đưa full URI lên log/analytics, và tuân theo chính sách backup/khôi phục. Sau restore sang thiết bị hoặc lần cài khác, chuỗi URI **không kéo theo Android grant**; khi khởi chạy phải kiểm tra quyền thực tế.

### 6.3. Vì sao không nên lưu “đã có quyền” bằng một boolean?

Một flag như `hasPermission=true` trong DataStore có thể trở nên sai sau khi người dùng thu hồi grant, provider xóa tài liệu hoặc app được khôi phục từ backup. **Nguồn kiểm tra quyền đã persist** là `ContentResolver.persistedUriPermissions`, và nguồn kiểm tra **truy cập thực tế** là việc mở tài liệu thành công. DataStore có thể lưu trạng thái UI như `importStatus`, nhưng không được coi đó là giấy phép bảo mật.

## 7. Kiểm tra quyền hiện tại rồi đọc tài liệu an toàn

Một bước kiểm tra đáng tin cậy có **hai tầng**:

1. Kiểm tra `persistedUriPermissions` để xác nhận app có grant đọc đã giữ (khi tính năng cần quyền bền vững).
2. **Thử mở stream thật** trong bối cảnh sử dụng. Provider có thể không còn tài liệu hoặc cần kết nối mạng dù grant vẫn được liệt kê.

Ví dụ hàm mở và đọc **một phần nhỏ** cho xem trước, không cấp phát bộ nhớ theo toàn bộ kích thước PDF:

```kotlin
// com.example.notes.data.PdfReader.kt
package com.example.notes.data

import android.content.Context
import android.net.Uri
import java.io.FileNotFoundException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class PdfReader(
    private val context: Context,
    private val store: SelectedPdfStore
) {
    suspend fun readHeader(uri: Uri): ByteArray =
        withContext(Dispatchers.IO) {
            check(store.hasPersistedRead(uri)) {
                "No persisted read grant: user must reselect"
            }

            val input = context.contentResolver.openInputStream(uri)
                ?: throw FileNotFoundException(
                    "Document provider returned no stream"
                )
            input.use { stream ->
                val buffer = ByteArray(16)
                val count = stream.read(buffer)
                if (count == -1) byteArrayOf()
                else buffer.copyOf(count)
            }
        }
}
```

Đoạn `readHeader()` dùng `InputStream.use` để đóng tài nguyên, chạy trên `Dispatchers.IO` để không chặn main thread. Kết quả chỉ là vài byte đầu, **không phải kiểm tra đầy đủ** PDF hoặc tính an toàn của nội dung; ứng dụng thực tế cần parse/validate theo định dạng và giới hạn kích thước, thời gian, tài nguyên giải nén.

**Hành vi lỗi:** `openInputStream()` có thể trả null hoặc ném `FileNotFoundException` nếu provider không mở được tài liệu; `SecurityException` có thể phản ánh thiếu quyền; `IOException` có thể là lỗi đọc hoặc cloud provider tạm không sẵn sàng. Kiểm tra quyền rồi mở stream **không nguyên tử**: grant có thể đổi ở khoảng giữa hai thao tác, nên **vẫn phải catch lỗi ngay tại thao tác đọc**.

### 7.1. Đọc nhiều dữ liệu: stream thay vì `readBytes()` không giới hạn

Khi nhập PDF lớn, không nên dùng `openInputStream(uri)!!.readBytes()` cho tệp không giới hạn kích thước. Đọc từng chunk và ghi vào file tạm của app, áp **giới hạn dung lượng**, xóa file tạm nếu thao tác thất bại, đồng thời không tin MIME type/extension là bằng chứng tệp hợp lệ.

```kotlin
// Minh họa vòng lặp copy có giới hạn khi stream đã được mở hợp lệ.
val buffer = ByteArray(16 * 1024)
var copied = 0L
while (true) {
    val count = input.read(buffer)
    if (count < 0) break
    copied += count
    if (copied > maxAllowedBytes) {
        throw java.io.IOException("Document exceeds allowed size")
    }
    output.write(buffer, 0, count)
}
```

Đây là snippet **bên trong hàm xử lý stream**, giả định `input` và `output` đã được mở với `use` và `maxAllowedBytes` được đặt theo sản phẩm. Cần cleanup khi lỗi và không ghi tùy tiện vào path dựa trên tên tệp từ provider. Nếu copy vào app-private storage thành công, **bản sao** thuộc vòng đời dữ liệu nội bộ; app có thể cân nhắc thu hồi grant URI ngoài khi không còn công việc khác cần nó.

## 8. ViewModel và Compose: giữ trạng thái giao diện, không giữ stream

Màn hình chỉ nên nhận **trạng thái lựa chọn** và callback. Repository quản lý DataStore/quyền, còn ViewModel gọi repository bằng coroutine. Khi user chọn tài liệu, một lỗi giữ quyền phải chuyển thành thông báo có thể hiểu được thay vì crash.

```kotlin
// com.example.notes.ui.PdfAccessViewModel.kt
package com.example.notes.ui

import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.SelectedPdfStore
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class PdfAccessViewModel(
    private val store: SelectedPdfStore
) : ViewModel() {
    val selectedUri = store.selectedUri.stateIn(
        viewModelScope,
        SharingStarted.WhileSubscribed(5_000),
        null
    )

    private val _message = MutableStateFlow<String?>(null)
    val message: StateFlow<String?> = _message.asStateFlow()

    fun onPdfChosen(uri: Uri, resultFlags: Int) {
        viewModelScope.launch {
            try {
                store.retainRead(uri, resultFlags)
                _message.value = "Đã ghi nhận tài liệu để dùng sau"
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (denied: SecurityException) {
                _message.value =
                    "Không giữ được quyền đọc. Hãy chọn lại tài liệu."
            } catch (error: Exception) {
                _message.value =
                    "Không lưu được lựa chọn tài liệu."
            }
        }
    }

    fun onInvalidSelection() {
        _message.value = "Không nhận được quyền đọc tài liệu"
    }
}
```

`selectedUri` chỉ là một URI để hiển thị lựa chọn; nó **không có nghĩa** quyền vẫn hợp lệ. Khi mở lại màn hình sau process death hoặc resume, tầng thực hiện đọc phải kiểm tra persisted grant và mở stream thật. Đối với ứng dụng có status phong phú, có thể dùng `sealed interface PdfAccessUiState` gồm `NoSelection`, `Checking`, `Ready`, `PermissionLost`, `DocumentUnavailable` và `TemporaryFailure` thay vì chỉ có một thông điệp.

### 8.1. Ghép vào màn hình Compose

```kotlin
// com.example.notes.ui.PdfImportScreen.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun PdfImportScreen(viewModel: PdfAccessViewModel) {
    val selected by viewModel.selectedUri.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            "Tài liệu đính kèm",
            style = MaterialTheme.typography.titleLarge
        )
        PickPdfButton(
            onPicked = viewModel::onPdfChosen,
            onInvalidResult = viewModel::onInvalidSelection
        )
        Text(
            if (selected == null) "Chưa chọn PDF"
            else "Đã lưu tham chiếu PDF"
        )
        message?.let { Text(it) }
    }
}
```

Ví dụ **không hiển thị raw URI** để tránh rò định danh tài liệu. Nếu cần tên file do người dùng hiểu được, có thể dùng `ContentResolver.query()` với `OpenableColumns.DISPLAY_NAME` khi còn quyền, xử lý cursor null/exception và không coi tên này là path an toàn. Đừng truy vấn provider liên tục trong từng lần Compose recomposition; để repository tải metadata bất đồng bộ rồi xuất state.

### 8.2. Không đưa InputStream vào ViewModel StateFlow

Một `InputStream`, `ParcelFileDescriptor` hoặc `Cursor` là tài nguyên cần đóng, không phù hợp làm `rememberSaveable`, DataStore value hay phần tử `StateFlow` sống theo UI. Thay vào đó, state chỉ giữ **URI/ID công việc/kết quả đọc** phù hợp; repository mở stream trong một thao tác giới hạn thời gian và đóng với `use`. Điều này tránh rò file descriptor và phụ thuộc Activity đã bị hủy.

## 9. WorkManager: quyền URI phải tồn tại đến lúc worker thực sự đọc

Giả sử người dùng chọn PDF lúc 10:00 nhưng thiết bị chỉ có Wi-Fi lúc 15:00. WorkManager có thể chạy upload/import khi điều kiện hệ thống phù hợp. Nếu app thu hồi quyền ngay sau khi người dùng đóng màn chọn tệp, worker lúc 15:00 có thể không mở được tài liệu.

```text
10:00   User chọn PDF bằng SAF
        ├── giữ persisted READ grant
        ├── DataStore/Room ghi tham chiếu + trạng thái Pending
        └── WorkManager enqueue operation có ID bền vững

10:05   Activity đóng / process bị thu hồi
        └── không release nếu worker còn cần đọc PDF bên ngoài

15:00   WorkManager chạy
        ├── lấy operation hiện hành từ Room/DataStore
        ├── kiểm tra persisted READ grant
        ├── openInputStream(uri) và xử lý theo giới hạn
        └── ghi trạng thái thành công/thất bại bền vững

15:xx   Không còn consumer/operation tham chiếu URI
        └── xóa tham chiếu + release persisted permission theo chính sách
```

**Nguyên tắc:** điều kiện kết thúc grant nên dựa trên **công việc còn cần truy cập tệp hay không**, không dựa vào `Activity.onStop()`, `Composable.DisposableEffect` hay việc user bấm Back. Các callback UI không bảo đảm work đã dừng và không có ý nghĩa đóng quyền cấp ở cấp ứng dụng.

### 9.1. Worker mở lại tài liệu đúng lúc chạy

Trong ứng dụng có nhiều đính kèm, nên lưu trong **Room** một operation ID, URI, account ID và trạng thái. Khi worker chạy, nó truy vấn operation và mở URI. Không giữ stream từ lúc user chọn cho tới lúc worker chạy.

Ví dụ rút gọn **phần đọc** trong một `CoroutineWorker`:

```kotlin
// com.example.notes.sync.ImportPdfWorker.kt — minh họa
package com.example.notes.sync

import android.content.Intent
import android.net.Uri
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import android.content.Context
import java.io.FileNotFoundException
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class ImportPdfWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val rawUri = inputData.getString(KEY_URI)
            ?: return Result.failure()
        val uri = Uri.parse(rawUri)

        val hasReadGrant = applicationContext.contentResolver
            .persistedUriPermissions
            .any { it.uri == uri && it.isReadPermission }

        if (!hasReadGrant) {
            // Cần tương tác người dùng để chọn lại.
            // Production: ghi reason/status vào Room trước khi kết thúc.
            return Result.failure()
        }

        return try {
            withContext(Dispatchers.IO) {
                val input = applicationContext.contentResolver
                    .openInputStream(uri)
                    ?: throw FileNotFoundException(
                        "Provider did not open selected document"
                    )
                input.use { stream ->
                    // Demo: đọc một phần, không phải toàn bộ import.
                    val header = ByteArray(8)
                    stream.read(header)
                }
            }
            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (denied: SecurityException) {
            // Grant đã mất / không còn hợp lệ: đừng retry vô hạn.
            Result.failure()
        } catch (missing: FileNotFoundException) {
            // Tệp có thể đã bị xóa, provider offline hoặc đường dẫn đổi.
            // Không tự kết luận đây là lỗi quyền.
            Result.failure()
        } catch (io: IOException) {
            // Chỉ retry khi chính sách coi lỗi I/O là tạm thời.
            Result.retry()
        }
    }

    companion object {
        const val KEY_URI = "document_uri"
    }
}
```

Đoạn worker chỉ mô tả **kiểm tra grant và đọc**; nó chưa tải PDF lên server hay commit dữ liệu Room, chưa có retry/backoff/tệp lớn. Nó vẫn minh họa ba điều thiết yếu: worker chỉ nhận **URI string**, kiểm tra grant **lúc doWork chạy**, rồi mở/đóng stream trong thao tác hiện hành. `Result.failure()` ở đây là trạng thái kỹ thuật; app production cần ghi **mã lý do dễ hiểu** vào Room để Compose hiển thị “Hãy chọn lại PDF” và tránh xóa công việc người dùng cần làm.

### 9.2. InputData chỉ mang thông tin nhỏ, không phải nội dung file

WorkManager `Data` có giới hạn kích thước; đừng nhét bytes của PDF lớn vào InputData. Có thể gửi **operation ID** rồi worker truy vấn URI, trạng thái và account từ Room. Cách đó dễ phối hợp với các bước import nhiều giai đoạn, phân biệt retry của cùng operation và biết chính xác **URI nào còn người dùng/worker đang sử dụng**.

Việc đưa URI vào InputData cũng không làm nó có quyền truy cập tự động. WorkManager chạy dưới quyền của ứng dụng nhưng vẫn phải có grant do hệ thống cấp hoặc một bản copy trong app-private storage. Nếu người dùng thu hồi quyền trong lúc chờ, không được dùng token/URI như cách vượt qua lựa chọn của họ.

### 9.3. Khi nào được release sau một worker?

Không đơn giản gọi `releasePersistableUriPermission()` trong `finally` của mọi worker. Nếu một upload thất bại tạm thời và WorkManager sẽ retry, release trong `finally` khiến **lần retry tiếp theo mất quyền**. Nếu hai worker cùng đọc một URI, worker A kết thúc không có nghĩa worker B đã xong.

Quy tắc đề xuất:

1. Ghi operation với trạng thái như `Pending`, `Running`, `NeedsUserAction`, `Succeeded` hoặc `Cancelled` ở nơi bền vững.
2. Nếu đang `Pending`/`Running` hoặc còn retry được dự kiến, **giữ quyền**.
3. Khi hoàn tất/huỷ **và** không còn operation hay màn hình nào tham chiếu URI, đánh dấu grant là có thể dọn.
4. Sau khi công việc thật sự dừng hoặc không còn sử dụng provider, xóa tham chiếu được quản lý và gọi `releasePersistableUriPermission` cho **đúng URI + chế độ quyền**.
5. Nếu app crash trước cleanup, thực hiện **reconcile** ở lần chạy tiếp theo để dọn các grant do app quản lý nhưng không còn được tham chiếu, thay vì release tất cả URI đang có.

Nếu muốn một bản sao ổn định, một chiến lược thay thế là **copy PDF vào bộ nhớ riêng trước khi enqueue**, xác nhận file copy hoàn tất rồi enqueue operation tham chiếu bản sao. Khi đó worker không còn phụ thuộc grant SAF dài hạn, nhưng cần bảo vệ và dọn bản sao theo chính sách riêng.

## 10. Thu hồi quyền đúng lúc: hai hệ thống phải được phối hợp

Khi người dùng bấm “Xóa tệp đính kèm”, có thể có hai đối tượng cần thay đổi:

- **Tham chiếu nghiệp vụ:** bản ghi đính kèm trong Room hoặc URI hiện được chọn trong DataStore.
- **Quyền hệ thống:** một persisted URI permission do `ContentResolver` đang giữ.

Hai đối tượng này **không phải cùng một transaction**. Đừng chỉ xóa DataStore và quên release quyền; cũng đừng release trước khi chắc chắn những công việc cần dùng URI đã dừng.

### 10.1. Quy trình “xóa đính kèm” an toàn

1. Người dùng yêu cầu xóa đính kèm; nếu có dữ liệu chưa đồng bộ hoặc công việc liên quan, UI phải giải thích hậu quả và xác nhận khi cần.
2. Đặt operation về trạng thái **không nhận thêm công việc đọc URI** và xử lý cancel/hoàn tất các worker đang chạy. Chỉ gọi `WorkManager.cancelWorkById()` **không bảo đảm** coroutine/stream đã đóng tại ngay thời điểm hàm trả; cần quan sát trạng thái kết thúc thích hợp.
3. Kiểm tra không còn consumer/ref khác dùng URI: preview, import job, attachment của tài khoản khác hoặc một tính năng khác.
4. Xóa tham chiếu khỏi Room/DataStore bằng thao tác bền vững; nếu còn bản ghi offline pending, tuân theo chính sách dữ liệu, không xóa mù.
5. Chỉ sau đó, release đúng quyền đã giữ qua `releasePersistableUriPermission(uri, FLAG_GRANT_READ_URI_PERMISSION)`.
6. Nếu release thất bại do grant đã bị thu hồi trước, không khôi phục một tham chiếu không còn hợp lệ; ghi nhận cleanup và giữ UI nhất quán.
7. Nếu hệ thống/crash ngắt quy trình giữa hai bước, lần chạy sau phải đối chiếu tham chiếu đã lưu và grant hệ thống để hoàn tất cleanup.

### 10.2. Cú pháp release và phân biệt READ/WRITE

```kotlin
// Chỉ gọi khi không còn tính năng hoặc worker nào cần grant này.
val readFlag = Intent.FLAG_GRANT_READ_URI_PERMISSION
val resolver = context.contentResolver
val isHeld = resolver.persistedUriPermissions.any { grant ->
    grant.uri == uri && grant.isReadPermission
}
if (isHeld) {
    resolver.releasePersistableUriPermission(uri, readFlag)
}
```

Nếu ứng dụng đã persist **cả READ lẫn WRITE**, việc release READ không đồng nghĩa mọi persisted grant của URI đó đã được gỡ. Cần theo dõi chính xác bit nào ứng dụng đang giữ và lý do cần từng bit. Mỗi lời gọi `takePersistableUriPermission()`/`releasePersistableUriPermission()` phải sử dụng tập flag cho chế độ quyền phù hợp, không truyền tùy tiện mọi flag của Intent như `NEW_TASK` hay `PERSISTABLE` vào tham số chế độ.

**Không release grant của feature khác** chỉ vì URI xuất hiện trong `persistedUriPermissions`. API này liệt kê grant ở **cấp ứng dụng**, không phân biệt “ai đang sở hữu” trong UI. Nếu nhiều tính năng dùng cùng URI, ứng dụng cần một bảng quản lý tham chiếu/owner và một chính sách cleanup tập trung.

## 11. Tài khoản, quyền riêng tư và các trường hợp đặc biệt

### 11.1. Grant URI thuộc ứng dụng, không tự thuộc tài khoản trong ứng dụng

Android cấp quyền cho ứng dụng/UID trong phạm vi hệ thống, **không tự biết** người dùng đang chọn tài khoản A hay B bên trong ứng dụng ghi chú. Vì vậy nếu DataStore toàn ứng dụng chứa URI do tài khoản A chọn, chuyển sang B rồi đọc lại URI ấy **có thể là lỗi cách ly dữ liệu**, dù `ContentResolver.persistedUriPermissions` vẫn liệt kê quyền.

Để an toàn hơn trong app nhiều tài khoản:

1. Lưu tham chiếu theo **accountId đã được xác thực** hoặc trong bảng Room `Attachment(accountId, noteId, uri, status)` với khóa/phạm vi rõ ràng. Đừng dùng URI làm khóa toàn cục cho mọi ghi chú nếu một tệp có thể được gắn ở các ngữ cảnh khác nhau.
2. Khi đổi tài khoản, ngừng hiển thị state/preview của A; worker của A không được dùng credential của B để gửi tài liệu.
3. Nếu cùng một URI được nhiều account/feature tham chiếu hợp lệ, dọn quyền theo **tất cả tham chiếu còn tồn tại**. Không thu hồi chỉ vì một account vừa logout trong khi một operation được người dùng cho phép vẫn cần tài liệu.
4. Nếu chính sách bảo mật yêu cầu xóa dữ liệu của A lúc logout, phải phân biệt **quyền truy cập bên ngoài** với **file sao chép/metadata ở bộ nhớ riêng**, và bảo vệ các dữ liệu này theo chính sách của tài khoản.
5. Không coi việc có persisted URI grant là **ủy quyền đọc/ghi dữ liệu backend**. API tải đính kèm lên ghi chú vẫn phải kiểm tra tài khoản và quyền thao tác ở server.

Ví dụ `SelectedPdfStore` ở phần trước có **một URI duy nhất**, chỉ phù hợp trình bày cơ chế. Trong app nhiều tài khoản/ghi chú, cần thay bằng cấu trúc lưu tham chiếu đa mục có khóa rõ, đồng thời có cơ chế quản lý grant chung. DataStore Preferences phù hợp cho lựa chọn đơn giản, còn Room thích hợp hơn nếu có quan hệ nhiều tệp, nhiều ghi chú, trạng thái WorkManager và quy tắc cleanup phức tạp.

### 11.2. Có quyền đọc không đồng nghĩa được phép sửa hoặc xóa tài liệu nguồn

Một ứng dụng chọn PDF để **đọc** không nên mở `OutputStream` và ghi đè tệp gốc. Nếu người dùng thật sự muốn cập nhật tài liệu do provider quản lý, cần:

- Một hành động UI có chủ đích và quyền **WRITE** được cấp hợp lệ.
- Kiểm tra khả năng ghi của tài liệu/provider theo API thích hợp, không chỉ dựa vào phần mở rộng `.pdf`.
- Xử lý I/O, mất mạng, conflict và việc provider không hỗ trợ thao tác như dự đoán.
- Không xem `releasePersistableUriPermission` là lệnh xóa tệp. Nó chỉ yêu cầu **bỏ quyền truy cập đã giữ**, không xóa tài liệu của người dùng khỏi nhà cung cấp.

Tương tự, nếu app dùng `ACTION_OPEN_DOCUMENT_TREE` để nhập cả thư mục, phạm vi truy cập có thể bao gồm nhiều tài liệu con. Chỉ giữ quyền cây khi có nhu cầu dài hạn, kiểm tra khả năng của từng tài liệu con và thu hồi khi người dùng ngừng liên kết. **Quyền một tệp đơn và quyền một cây không hoán đổi tùy ý**.

### 11.3. Provider có thể thay đổi mà URI vẫn tồn tại

Tài liệu từ nhà cung cấp đám mây có thể:

- Đổi nội dung sau khi app đã tạo bản xem trước.
- Chưa tải về cục bộ, cần mạng ở thời điểm `openInputStream()`.
- Được chủ sở hữu chuyển/xóa hoặc thay đổi quyền ngay cả khi app giữ grant từ Android.
- Trả nội dung có MIME type không đúng với tên/extension đã hiển thị.

Nếu cần **tính toàn vẹn** cho tài liệu lưu kèm ghi chú, ứng dụng có thể tính hash trên bản copy đã nhập, lưu phiên bản nhập và không lặng lẽ coi URI nguồn luôn trả cùng bytes. Khi thực hiện upload, cần chính sách giới hạn kích thước, chống zip bomb/định dạng nguy hiểm và bảo vệ dữ liệu nhạy cảm. Với tệp chỉ để đọc, không cần quyền ghi để tính hash.

### 11.4. Reboot, backup/restore và giới hạn bảo mật DataStore

Với grant đã persist thành công, việc process bị Android thu hồi hoặc reboot **không tự làm mất grant** theo cơ chế dự kiến của SAF. Tuy vậy:

- App có thể đã bị người dùng thu hồi quyền.
- Tệp hoặc tài khoản ở provider có thể không còn hợp lệ.
- Khôi phục DataStore qua backup lên thiết bị mới không tự khôi phục các grant URI cũ.
- Gỡ và cài lại ứng dụng không nên được coi là bảo toàn grants của lần cài trước.
- Lưu trực tiếp URI trong bản sao lưu hoặc log có thể rò thông tin về tài liệu.

Khi khởi động lại, app nên **đối chiếu URI lưu trong DataStore/Room với persisted grants**. Nếu không còn grant, chuyển sang trạng thái cần chọn lại; không lặp `takePersistableUriPermission()` trên một URI cũ **khi không còn một grant persistable tạm hợp lệ để take**.

## 12. Kiểm thử chính sách giữ/thu hồi bằng unit test và instrumented test

### 12.1. Tách quyết định “có được release chưa?” thành quy tắc thuần

Thay vì đặt `releasePersistableUriPermission()` rải rác trong Activity, PreviewScreen và Worker, viết một chính sách dựa trên **các tham chiếu/công việc đang sử dụng**. Ví dụ mô hình thuần Kotlin:

```kotlin
// com.example.notes.domain.GrantReleasePolicy.kt
package com.example.notes.domain

data class GrantUsage(
    val selectedInUi: Boolean,
    val activeReaders: Int,
    val pendingOperations: Int,
    val otherFeatureReferences: Int
)

fun mayReleasePersistedGrant(usage: GrantUsage): Boolean {
    require(usage.activeReaders >= 0)
    require(usage.pendingOperations >= 0)
    require(usage.otherFeatureReferences >= 0)

    return !usage.selectedInUi &&
        usage.activeReaders == 0 &&
        usage.pendingOperations == 0 &&
        usage.otherFeatureReferences == 0
}
```

Unit test không cần ContentResolver thật:

```kotlin
// src/test/.../GrantReleasePolicyTest.kt
package com.example.notes.domain

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class GrantReleasePolicyTest {
    @Test
    fun selectedDocumentMustRemainAccessible() {
        assertFalse(
            mayReleasePersistedGrant(
                GrantUsage(
                    selectedInUi = true,
                    activeReaders = 0,
                    pendingOperations = 0,
                    otherFeatureReferences = 0
                )
            )
        )
    }

    @Test
    fun pendingWorkerPreventsEarlyRelease() {
        assertFalse(
            mayReleasePersistedGrant(
                GrantUsage(
                    selectedInUi = false,
                    activeReaders = 0,
                    pendingOperations = 1,
                    otherFeatureReferences = 0
                )
            )
        )
    }

    @Test
    fun activeReaderOrAnotherFeaturePreventsRelease() {
        assertFalse(mayReleasePersistedGrant(GrantUsage(false, 1, 0, 0)))
        assertFalse(mayReleasePersistedGrant(GrantUsage(false, 0, 0, 1)))
    }

    @Test
    fun noRemainingConsumersAllowsCleanup() {
        assertTrue(mayReleasePersistedGrant(GrantUsage(false, 0, 0, 0)))
    }
}
```

Đây là **kiểm thử chính sách**, không phải kiểm thử hệ thống Android. Giá trị `activeReaders`, `pendingOperations`, `otherFeatureReferences` phải đến từ cơ chế quản lý tin cậy của app; không mặc định các số về 0 khi WorkManager không trả lời kịp. Với tác vụ bất đồng bộ, hãy tránh tình huống kiểm tra “không còn consumer” xong một job mới được enqueue **trước lúc release**: cần tuần tự hóa quyết định cuối trong lớp điều phối.

### 12.2. Kiểm thử quyền URI thực trên Android

Để xác minh SAF, test trên thiết bị/emulator có **nhà cung cấp tài liệu thực**. Một test tự động thông thường có thể dùng fake để kiểm tra mapping UI, nhưng **không thể mô phỏng chính xác hệ thống grant** chỉ bằng cách tạo `Uri.parse("content://...")`. Instrumented test có thể kết hợp một `ContentProvider` thử nghiệm cung cấp tài liệu theo contract phù hợp, hoặc chạy kiểm thử thủ công qua DocsUI; cần kiểm tra loại grant nhà cung cấp thực sự hỗ trợ.

| Ca thử | Chuẩn bị | Kỳ vọng |
| --- | --- | --- |
| A — Chọn PDF đọc-only | Mở SAF, người dùng chọn tài liệu hợp lệ. | Có URI và READ flag; `takePersistableUriPermission` thành công khi nguồn hỗ trợ. |
| B — Hủy picker | Người dùng bấm Back trong picker. | Không ghi URI mới, không báo lỗi giả. |
| C — Thiếu READ flag | Giả lập callback không có cờ đọc hoặc dùng nguồn không cấp. | Không lưu URI như thể quyền đã hợp lệ. |
| D — Chỉ grant tạm | Dùng một URI `GET_CONTENT` không persistable. | Không giả định `takePersistableUriPermission` thành công; đề nghị chọn lại hoặc copy ngay. |
| E — Không xin WRITE | Người dùng chọn PDF chỉ để nhập. | App chỉ giữ READ, không mở đầu ra hoặc sửa file gốc. |
| F — Process bị thu hồi | Đã persist, app bị hệ thống dừng rồi mở lại. | DataStore có URI; resolver còn grant; mở stream lại được nếu provider còn tệp. |
| G — Reboot | Có persisted grant và tài liệu vẫn tồn tại. | App kiểm tra lại và có thể đọc theo hợp đồng SAF. |
| H — Thu hồi quyền | Người dùng/provider thu hồi grant. | Tầng đọc báo thiếu quyền, UI yêu cầu chọn lại; không crash. |
| I — Xóa tài liệu nguồn | Provider bỏ tài liệu sau lúc chọn. | App xử lý FileNotFound/không có stream; không coi DataStore URI là bằng chứng tệp còn. |
| J — Provider cloud offline | Grant còn, mạng không sẵn sàng. | UI có thông điệp chưa đọc được; retry theo lỗi I/O tạm, không xóa nhầm quyền. |
| K — Worker chờ | Có operation Pending/Runnable dùng URI. | Không release khi người dùng đóng Activity hoặc bấm Back. |
| L — Worker hoàn tất | Không còn operation, preview hay consumer. | Xóa tham chiếu và release đúng grant, kiểm tra permission list. |
| M — Hai feature dùng chung URI | Còn một feature đang dùng. | Feature kia xong không tự thu hồi grant chung. |
| N — Đổi tài khoản | Account A chọn URI, chuyển sang B. | B không thấy nội dung/tên tài liệu A nếu không được cấp quyền nghiệp vụ. |
| O — Xóa/restore dữ liệu app | URI string còn từ backup hoặc được khôi phục. | Không mặc định có persisted grant; cho chọn lại nếu thiếu. |

**Đối chiếu sau release:** gọi `contentResolver.persistedUriPermissions` để xác minh cờ đọc của URI không còn được giữ **khi app đã release toàn bộ chế độ liên quan**. Không dùng việc mở được stream ngay sau release làm test duy nhất, vì một grant tạm hợp lệ khác có thể vẫn cho phép đọc trong ngữ cảnh hiện tại.

### 12.3. Kiểm thử race condition và thất bại từng bước

Trong môi trường thử nghiệm điều khiển được repository:

1. `takePersistableUriPermission` thành công nhưng `DataStore.edit` thất bại: chính sách cleanup grant mới hoạt động, không để một tham chiếu sai được xem như đã lưu.
2. Hai request chọn tệp đến gần nhau: chỉ một URI được chọn cuối cùng và grant cũ được xử lý theo trạng thái consumer, không thu hồi khi còn worker dùng.
3. Worker bắt đầu đọc đúng lúc người dùng muốn xóa đính kèm: bộ điều phối không release trước khi stream/operation dừng.
4. Một retry WorkManager được xếp lịch sau lỗi mạng: permission vẫn được giữ hoặc worker đã có bản copy an toàn trong app-private storage.
5. Người dùng thu hồi quyền giữa bước `hasPersistedRead()` và `openInputStream()`: ngoại lệ được xử lý, không crash.
6. App bị thu hồi process sau khi DataStore đã xóa tham chiếu nhưng trước khi release: lần chạy sau có cơ chế dọn grant còn sót **chỉ của feature được quản lý**.

**Lưu ý giới hạn:** unit test với fake permission adapter kiểm tra quyết định và side effect do app yêu cầu, nhưng **không chứng minh** Android thực sự cấp quyền bền qua reboot; kiểm tra đó cần môi trường hệ thống và nhà cung cấp tệp thật.

## 13. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách xử lý phù hợp |
| --- | --- | --- |
| Lưu URI vào DataStore rồi tin rằng quyền được lưu. | App có string URI nhưng không mở được khi công việc chạy sau. | Với SAF persistable, gọi `takePersistableUriPermission` trước, lưu tham chiếu sau và kiểm tra lại lúc đọc. |
| Dùng `ACTION_GET_CONTENT` cho tệp cần mở lại nhiều ngày sau. | Quyền thường chỉ phù hợp dùng tạm, có thể mất trước khi worker chạy. | Chọn `ACTION_OPEN_DOCUMENT` hoặc copy vào app-private storage khi grant còn hợp lệ. |
| Truyền mọi `Intent.flags` vào `takePersistableUriPermission`. | Cờ không phải READ/WRITE không có ý nghĩa cho API này; có thể lỗi. | Chỉ truyền bit READ/WRITE thật sự được cấp và cần giữ. |
| Xin hoặc giữ WRITE khi chỉ cần đọc PDF. | Quyền rộng hơn cần thiết, tăng rủi ro sửa nhầm tệp. | Áp dụng quyền tối thiểu: chỉ READ. |
| Gọi take-persistable trên bất kỳ `content://` nào. | `SecurityException` khi provider/nguồn không cho phép. | Hiểu loại intent/provider, xử lý thất bại; không giả định grant luôn persistable. |
| Dùng `File(uri.path)`. | Không đọc được tài liệu do provider quản lý; dễ nhầm path. | Dùng `ContentResolver.openInputStream/openFileDescriptor` theo API thích hợp. |
| Giữ InputStream trong singleton/ViewModel. | Rò descriptor, phụ thuộc phiên Activity/đọc lâu. | Mở tại thời điểm sử dụng, đóng qua `use`. |
| Dùng `readBytes()` cho file người dùng chọn mà không giới hạn. | Có thể hết RAM hoặc bị từ chối dịch vụ bởi tệp lớn. | Stream theo chunk, áp size limit/timeouts phù hợp. |
| Chỉ kiểm tra `persistedUriPermissions` rồi cho rằng tệp luôn đọc được. | Provider có thể đã xóa tệp, offline hoặc thu hồi quyền. | Mở stream thật và xử lý ngoại lệ ở điểm sử dụng. |
| Coi mọi `FileNotFoundException` là thiếu quyền. | Chẩn đoán sai khi tệp đã xóa/provider mất kết nối. | Phân loại theo nguyên nhân, cho chọn lại hoặc retry khi hợp lý. |
| Thấy `IOException` là xóa URI/thu hồi ngay. | Lỗi mạng tạm của provider có thể làm mất lựa chọn hữu ích. | Giữ tham chiếu và retry có giới hạn khi chính sách cho phép. |
| Gọi release trong `onStop()`/`onDestroy()`. | Worker hoặc màn hình khác mất quyền sớm. | Giải phóng theo trạng thái consumer/operation, không theo lifecycle của một màn hình. |
| Release trong `finally` sau lần worker lỗi nhưng còn retry. | Lượt retry không thể đọc lại tệp. | Chỉ release sau khi operation thật sự kết thúc và không còn ai cần URI. |
| Xóa DataStore nhưng quên release. | Ứng dụng giữ grant không còn cần, khó kiểm soát riêng tư. | Cleanup và reconcile có phạm vi owner rõ. |
| Release mọi URI trong `persistedUriPermissions` khi logout. | Tính năng khác có thể mất quyền hợp lệ. | Chỉ dọn grant thuộc tài liệu/operation không còn được tham chiếu. |
| Dùng DataStore chung cho mọi account mà không kiểm soát hiển thị. | Tài khoản B có thể thấy URI hoặc metadata của A. | Scope dữ liệu theo account, reset state UI khi chuyển phiên. |
| Cho rằng persisted grant là quyền upload vào ghi chú bất kỳ. | Thiếu backend authorization và làm lộ nội dung. | Backend tự kiểm tra account/note permissions mỗi request. |
| Lưu token/auth credential trong URI/analytics. | Rò bí mật qua log, backup hoặc liên kết được chia sẻ. | Giữ secrets trong hệ thống auth thích hợp, tránh log full URI. |
| Nghĩ release là xóa tài liệu nguồn. | Giao diện báo sai hoặc làm người dùng hiểu nhầm. | Giải thích release chỉ thu hồi **quyền app giữ**, không xóa file gốc. |
| Khôi phục DataStore từ backup rồi không xác minh grant. | URI cũ không thể mở trên máy/lần cài mới. | Kiểm tra persisted grant và yêu cầu user chọn lại khi cần. |

## 14. Bài thực hành: tài liệu PDF được chọn nhưng đồng bộ muộn

**Bối cảnh:** ứng dụng ghi chú Android dùng Kotlin/Compose. Người dùng tài khoản `acct-A` chọn một tài liệu qua `ACTION_OPEN_DOCUMENT` và gắn vào ghi chú `note-42`. Ứng dụng cần đọc PDF để tạo bản preview và upload bằng WorkManager khi có Wi-Fi. Để dễ kiểm tra, giả định mỗi thao tác sử dụng **cùng một URI** từ provider và backend đã kiểm tra quyền của tài khoản đối với ghi chú.

Các dữ kiện **độc lập**, không cộng dồn như một câu chuyện duy nhất:

| Ca | Thời điểm | Tình huống |
| --- | --- | --- |
| A | 09:00 | Picker trả URI và READ grant; provider cho phép persist. |
| B | 09:05 | Người dùng đóng màn ghi chú; upload đang Pending. |
| C | 12:00 | WorkManager bắt đầu, nhưng provider cloud mất mạng. |
| D | 14:00 | Trong một thử nghiệm độc lập, người dùng đã thu hồi quyền URI. |
| E | 15:00 | Một upload khác hoàn tất, không còn preview/job/feature dùng URI. |
| F | 16:00 | Tài khoản A đăng xuất, B đăng nhập; tệp của A vẫn có một operation Pending. |
| G | Sau reboot | DataStore còn URI string nhưng grant không có trong danh sách persisted. |

### 14.1. Yêu cầu thực hành

1. **Thiết kế luồng chọn PDF.** Viết intent dùng `ACTION_OPEN_DOCUMENT` và `CATEGORY_OPENABLE` cho MIME `application/pdf`; giải thích giá trị của `Intent.flags` và cách lấy READ flag từ result. Vì sao một `content:// URI` không đủ để đọc được tài liệu?
2. **Lưu URI đúng thứ tự.** Viết pseudocode: kiểm tra READ flag → `takePersistableUriPermission(uri, READ)` → DataStore lưu URI. Nêu cách xử lý khi lời gọi giữ quyền thành công nhưng `DataStore.edit` thất bại.
3. **Xem trước an toàn.** Viết hàm suspend mở stream qua `ContentResolver` trong IO dispatcher, dùng `use` và đọc tối đa một số byte có giới hạn. Xác định ít nhất ba loại lỗi có ý nghĩa khác nhau.
4. **Ca B — đóng màn khi worker còn chờ.** Có được gọi `releasePersistableUriPermission` trong `onStop()` không? Nêu bằng chứng app cần lưu để biết grant còn được worker sử dụng.
5. **Ca C — provider offline.** Worker có persisted grant nhưng `openInputStream()` ném `IOException`. Phân biệt lỗi I/O tạm với lỗi quyền; quyết định retry/failure theo chính sách và không lặp vô hạn.
6. **Ca D — người dùng thu hồi quyền.** Worker/UI nên phản hồi gì khi `SecurityException` xảy ra hoặc grant đã biến mất? Vì sao không thể tự gọi lại `takePersistableUriPermission` bằng URI string cũ khi không còn grant phù hợp?
7. **Ca E — upload đã hoàn tất.** Mô tả các bước cuối cùng để release: ngừng consumer, xác nhận không còn tham chiếu, xóa metadata đúng phạm vi, release READ, kiểm tra cleanup.
8. **Ca F — đổi tài khoản.** Đề xuất schema Room/operation sao cho công việc của `acct-A` không chạy với token của `acct-B`; giải thích vì sao grant Android còn tồn tại không đồng nghĩa B được phép xem PDF của A.
9. **Ca G — còn string nhưng mất grant.** Giải thích sự khác nhau giữa DataStore, danh sách persisted grant và thành công khi mở stream. UI nên cung cấp hành động nào?
10. **Kiểm thử.** Viết ít nhất bốn unit test cho chính sách `mayReleasePersistedGrant()`; lập kế hoạch instrumented/manual test cho chọn PDF, process death, reboot, thu hồi, provider bị xóa và hai công việc cùng dùng URI.

### 14.2. Gợi ý tự đối chiếu

| Câu hỏi | Kết quả kỳ vọng |
| --- | --- |
| Sau ca A | Nếu READ grant có thể persist và take thành công, hệ thống giữ quyền READ; DataStore chỉ lưu tham chiếu. |
| Ca B: Activity đóng | **Không release** khi WorkManager còn Pending và vẫn phải đọc tài liệu gốc. |
| Ca C: IOException | Không tự quy là permission revoked; retry có giới hạn nếu lỗi có khả năng tạm thời. |
| Ca D: grant bị thu hồi | Không tiếp tục đọc trái quyền; báo cần chọn lại/đăng nhập vào provider nếu phù hợp. |
| Ca E: không còn consumer | Xóa tham chiếu có kiểm soát, release READ đúng URI, reconcile nếu cleanup bị gián đoạn. |
| Ca F: tài khoản đổi | URI/operation gắn account; không dùng credential B cho A, không hiển thị nội dung A cho B. |
| Ca G: DataStore còn URI | Vẫn **chưa có quyền** nếu hệ thống không ghi nhận grant; cần user chọn lại. |
| InputStream | Chỉ mở tại lúc sử dụng, đọc có giới hạn, đóng bằng `use`; không giữ trong state UI. |
| So sánh grant với tệp thật | `persistedUriPermissions` kiểm tra quyền đã giữ; mở stream kiểm tra khả năng sử dụng thực tế. |
| Thu hồi grant | Không xóa tài liệu nguồn, chỉ bỏ quyền của ứng dụng đối với URI. |

### 14.3. Câu hỏi tư duy thêm: sao chép trước hay persist lâu dài?

Giả sử tài liệu có kích thước **8 MB**, app muốn upload sau một ngày nhưng provider có thể mất kết nối. Có hai lựa chọn:

**Phương án 1 — persist grant rồi upload URI nguồn khi WorkManager chạy.** Tiết kiệm dung lượng nội bộ, nhưng phụ thuộc quyền còn tồn tại, nhà cung cấp và nội dung có thể đã đổi. Cần xử lý URI bị thu hồi hoặc tệp mất.

**Phương án 2 — copy vào app-private storage ngay khi người dùng chọn.** Sau khi copy hoàn tất và đã có metadata bền vững, worker có thể upload bản copy dù provider không còn kết nối. Đổi lại, ứng dụng phải kiểm soát dung lượng, bảo mật file copy, cleanup khi xong và bảo đảm bản sao phù hợp ý muốn người dùng.

Không có một phương án đúng cho mọi sản phẩm. Hãy giải thích **tính nhất quán dữ liệu**, **chi phí lưu trữ**, **quyền riêng tư**, **offline behavior** và điều kiện release khác nhau. Tránh kết luận rằng lưu URI trong DataStore luôn tương đương với có bản sao cục bộ.

## 15. Tóm tắt quy trình triển khai đáng tin cậy

Để quản lý truy cập URI từ lúc chọn tới lúc thu hồi trong ứng dụng Android, hãy thực hiện theo thứ tự:

1. **Chọn nguồn đúng:** dùng SAF `ACTION_OPEN_DOCUMENT` khi cần mở tài liệu nhiều phiên; đừng mặc định `ACTION_GET_CONTENT` cấp quyền persistable.
2. **Chỉ xin quyền cần thiết:** READ cho nhập/xem, WRITE chỉ khi tính năng sửa tài liệu thật sự cần và được cấp.
3. **Giữ quyền đúng cơ chế:** dùng `takePersistableUriPermission(uri, modeFlags)` sau khi nhận grant phù hợp; xử lý `SecurityException`.
4. **Lưu tham chiếu riêng:** DataStore/Room giữ URI string, account/operation và trạng thái; lưu text **không đồng nghĩa cấp quyền**.
5. **Kiểm tra ngay khi dùng:** so khớp `persistedUriPermissions` và mở `InputStream` trong IO dispatcher, xử lý việc provider/xuất hiện của tài liệu có thể thay đổi.
6. **Không lệ thuộc Activity:** WorkManager mở lại stream khi chạy; ViewModel/Compose chỉ giữ state/callback, không giữ file descriptor.
7. **Phân biệt lỗi:** thiếu grant hoặc thu hồi cần chọn lại; provider không có tệp có thể cần người dùng can thiệp; I/O tạm có thể retry theo chính sách.
8. **Thu hồi có điều phối:** chờ mọi consumer và công việc liên quan kết thúc, xóa tham chiếu phù hợp, release đúng bit quyền, đối chiếu grant còn sót.
9. **Tách tài khoản và bảo vệ dữ liệu:** URI grant Android không phải authorization backend; không rò dữ liệu giữa các tài khoản hoặc qua log/backup.
10. **Kiểm thử trên thiết bị:** Unit test kiểm tra chính sách, nhưng quyền SAF sau reboot/thu hồi/provider không sẵn sàng cần bằng chứng trên môi trường Android thật.

**Kết luận:** một URI được lưu lâu dài chỉ là **địa chỉ**, còn quyền Android cho phép đọc/ghi phải được **nhận, giữ, kiểm tra và thu hồi** đúng thời điểm. DataStore thích hợp ghi nhớ tài liệu người dùng chọn, Room phù hợp lưu trạng thái nghiệp vụ/operation, Compose và ViewModel quản lý trải nghiệm, còn WorkManager xử lý tác vụ nền khi cần. Khi không nhầm lẫn URI string với persisted grant, không release sớm trong lifecycle UI và luôn kiểm tra truy cập thật, ứng dụng Android có thể dùng tệp an toàn qua nhiều phiên mà vẫn tôn trọng quyết định của người dùng.
