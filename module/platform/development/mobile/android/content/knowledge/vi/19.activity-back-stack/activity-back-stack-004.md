# Nhận kết quả bằng Activity Result API

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **Activity Result API** giải quyết bài toán gửi yêu cầu tới một Activity hoặc thành phần hệ thống và nhận kết quả khi người dùng quay về.
2. Phân biệt **ActivityResultContract**, **ActivityResultLauncher**, callback kết quả và **ActivityResultRegistry**; biết vì sao các API mới thay cho cách dùng `startActivityForResult()`/`onActivityResult()` cũ.
3. Sử dụng `rememberLauncherForActivityResult()` trong **Jetpack Compose** để chọn ảnh, mở tài liệu và nhận quyền truy cập, với cơ chế xử lý **hủy thao tác**.
4. Sử dụng `registerForActivityResult()` trong `ComponentActivity` hoặc Fragment, và xây dựng **contract tùy chỉnh** khi cần nhận kết quả từ một Activity khác thuộc ứng dụng.
5. Hiểu ảnh hưởng của **vòng đời, thay đổi cấu hình, process death và task/back stack** tới việc nhận kết quả; lưu những dữ liệu đầu vào quan trọng trước khi mở Activity ngoài.
6. Đưa URI hoặc ID kết quả qua **ViewModel → Repository → Room** một cách an toàn và không để **WorkManager** phụ thuộc vào quyền truy cập tạm thời dễ hết hạn.
7. Kiểm tra kết quả thành công, hủy, bị từ chối quyền, lỗi nhà cung cấp nội dung và các trường hợp Activity bị tái tạo.

## 1. Bối cảnh: đính kèm ảnh vào một ghi chú

Bạn đang xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, với danh sách ghi chú qua **ViewModel + Flow**, dữ liệu lưu trong **Room** và WorkManager đồng bộ khi có mạng. Người dùng mở màn hình sửa ghi chú và nhấn **Đính kèm ảnh**.

Thao tác này có nhiều bước:

1. Ứng dụng yêu cầu hệ thống hoặc một ứng dụng khác cho người dùng chọn ảnh.
2. Giao diện chọn ảnh hiện lên, có thể nằm trong Activity khác hoặc giao diện hệ thống.
3. Người dùng chọn ảnh **hoặc hủy**.
4. Hệ thống trả kết quả về ứng dụng.
5. Ứng dụng đọc URI nhận được, kiểm tra và nhập ảnh vào vùng lưu trữ do mình quản lý.
6. Repository cập nhật Room; màn hình ghi chú hiển thị tệp đính kèm. Khi offline, WorkManager có thể đồng bộ tệp đã nhập sau đó.

**Vấn đề quan trọng:** ứng dụng không thể giả định lúc gọi mở trình chọn ảnh là đã có ảnh. Kết quả đến **sau**, hoặc không có vì người dùng hủy. Nó cũng không đồng nghĩa URI được chọn có thể đọc mãi mãi.

Activity Result API tách **việc khởi chạy yêu cầu** khỏi **callback tiếp nhận kết quả**, đồng thời tích hợp với lifecycle nhằm giảm lỗi do Activity/Fragment bị tạo lại.

## 2. Bốn thành phần cốt lõi của Activity Result API

| Thành phần | Nhiệm vụ | Ví dụ |
| --- | --- | --- |
| **ActivityResultContract<I, O>** | Mô tả kiểu **đầu vào I**, cách khởi chạy và kiểu **đầu ra O** | `GetContent`: MIME type → `Uri?` |
| **ActivityResultLauncher<I>** | Đối tượng dùng để gọi `launch(input)` | `launcher.launch("image/*")` |
| **Callback kết quả** | Nhận giá trị `O` khi yêu cầu hoàn tất | `{ uri: Uri? -> ... }` |
| **ActivityResultRegistry** | Quản lý đăng ký, khóa callback và phân phối kết quả theo vòng đời | Hạ tầng mà ComponentActivity/Fragment sử dụng |

Sơ đồ:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Compose / Activity
    participant L as ActivityResultLauncher
    participant EXT as Activity hệ thống/ứng dụng ngoài
    participant R as ActivityResultRegistry

    U->>UI: Bấm "Đính kèm ảnh"
    UI->>L: launch("image/*")
    L->>EXT: Khởi chạy yêu cầu
    EXT-->>R: Trả kết quả hoặc hủy
    R-->>UI: Callback Uri? khi phù hợp lifecycle
    UI->>UI: Xử lý URI, lỗi hoặc null
```

### Đâu là khác biệt với cách cũ?

Trước đây, ứng dụng có thể gọi `startActivityForResult(intent, requestCode)` rồi xử lý `onActivityResult(requestCode, resultCode, data)`. Cách này buộc lập trình viên tự phân nhánh mã yêu cầu và quản lý nhiều kiểu kết quả tại một callback lớn.

**Activity Result API** thay thế phần lớn nhu cầu đó bằng các contract định kiểu rõ ràng:

```kotlin
// Định kiểu đầu vào và đầu ra ngay tại nơi đăng ký.
ActivityResultContracts.GetContent()      // String -> Uri?
ActivityResultContracts.OpenDocument()    // Array<String> -> Uri?
ActivityResultContracts.RequestPermission() // String -> Boolean
ActivityResultContracts.TakePicture()     // Uri -> Boolean
```

Các contract ở trên **không phải mọi loại thao tác**. Chúng là những lựa chọn tiêu biểu; mỗi contract có hợp đồng và yêu cầu quyền riêng.

### Điểm liên quan tới activity back stack

Khi một Activity khác được mở, Activity hiện tại có thể tạm dừng hoặc dừng, tùy giao diện được hiển thị. Khi người dùng hoàn tất hoặc nhấn Back, kết quả có thể được gửi về bên khởi chạy. **Nhấn Back không có nghĩa thao tác thành công**: với nhiều contract, callback nhận `null` hoặc `false`.

Việc Activity quay lại foreground và việc business action hoàn tất là **hai sự kiện khác nhau**. Không gọi “Đã đính kèm ảnh” chỉ vì `onResume()` chạy.

## 3. Ví dụ Compose cơ bản: chọn một ảnh

Trong Compose, sử dụng `rememberLauncherForActivityResult()` tại vị trí composition ổn định:

```kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ChooseImageButton(
    onImageChosen: (Uri) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        if (uri != null) {
            onImageChosen(uri)
        }
        // null: người dùng hủy hoặc không có nội dung được trả.
    }

    Button(
        onClick = {
            launcher.launch("image/*")
        }
    ) {
        Text("Chọn ảnh")
    }
}
```

**Đọc mã:**

- `GetContent()` nhận chuỗi MIME type `"image/*"`.
- `launcher.launch(...)` bắt đầu yêu cầu khi người dùng bấm nút.
- Callback trả `Uri?`. Chỉ khi khác null mới gọi `onImageChosen`.
- Không ghi ảnh vào Room hoặc tuyên bố chọn thành công **trước** callback.
- Không cần kiểm tra kết quả trong `onActivityResult()` của Activity.

**Đây mới là bước chọn URI**. Nếu ảnh cần tồn tại sau khi ứng dụng khởi động lại hoặc được WorkManager tải lên sau đó, phải xử lý quyền đọc và lưu trữ ở các phần tiếp theo.

### Không gọi launch ngay trong phần thân composable

Sai:

```kotlin
@Composable
fun WrongPicker() {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.GetContent()
    ) { /* ... */ }

    // KHÔNG gọi:
    // launcher.launch("image/*") // chạy khi Compose dựng nội dung.
}
```

Compose có thể **recompose** nhiều lần. Gọi `launch()` ngay trong phần thân có thể lặp yêu cầu, và launcher chưa chắc đã đăng ký xong tại thời điểm đó. Thông thường, hãy launch từ **`onClick`**; với trường hợp cần khởi chạy tự động có chủ đích, dùng side effect phù hợp sau khi composition đã được thiết lập và phải ngăn việc khởi chạy lặp.

## 4. Vòng đời của launcher trong Compose

`rememberLauncherForActivityResult()` quản lý việc đăng ký launcher tương ứng vòng đời composition. Callback dùng để phản ứng khi kết quả được phân phối.

### Quy tắc thực hành

1. **Đăng ký ở vị trí ổn định:** khai báo launcher trong một composable route-level hoặc thành phần màn hình luôn tồn tại khi thao tác có thể đang chờ.
2. **Đừng đăng ký có điều kiện rồi mong kết quả đến một callback đã bị loại:** nếu composable chứa launcher biến mất, đăng ký có thể bị dọn. Xác định owner đúng cho tình huống sử dụng.
3. **Không đổi loại contract tùy tiện giữa một yêu cầu đang chạy:** nếu thao tác đổi loại đầu vào/đầu ra, hãy tổ chức các launcher riêng, ổn định.
4. **Không gọi `unregister()` trên launcher do `rememberLauncherForActivityResult()` quản lý:** thư viện chịu trách nhiệm đăng ký và dọn phù hợp.
5. **Không lưu launcher trong ViewModel:** launcher thuộc tầng Android UI; ViewModel nhận sự kiện đã được chuẩn hóa như “người dùng chọn URI này”.

Nếu Activity bị tái tạo trong khi UI ngoài đang mở, hệ thống Activity Result có cơ chế giữ và phân phối kết quả trong những tình huống lifecycle được hỗ trợ. Điều này **không** có nghĩa toàn bộ state nghiệp vụ hoặc URI còn quyền đọc sẽ tự tồn tại qua mọi kiểu process death.

### Callback đến muộn và màn hình đã chuyển

Một kết quả chọn ảnh có thể đến sau khi người dùng quay về danh sách hoặc thay đổi ghi chú đang sửa. Vì vậy callback không nên lấy **“ghi chú hiện đang chọn”** từ một biến toàn cục không kiểm soát. Cần giữ ID của **giao dịch chọn ảnh cụ thể** hoặc ràng buộc thao tác với editor có vòng đời rõ ràng.

Ví dụ: người dùng mở ghi chú 101, bấm Chọn ảnh, rồi chuyển sang ghi chú 102 trong khi trình chọn ảnh đang mở. Nếu callback chỉ gọi `viewModel.addImageToCurrentNote(uri)`, tệp của 101 có thể bị gắn nhầm vào 102. Phần sau sẽ xây dựng cách giữ ngữ cảnh đúng.

## 5. Chọn API phù hợp: ảnh, tài liệu, quyền và Activity khác

| Nhu cầu | Contract phổ biến | Đầu vào → Đầu ra | Ghi chú |
| --- | --- | --- | --- |
| Chọn một nội dung qua provider | `GetContent` | MIME `String` → `Uri?` | Quyền đọc trả về thường mang tính tạm thời. |
| Mở tài liệu muốn tiếp tục truy cập sau này | `OpenDocument` | MIME `Array<String>` → `Uri?` | Có thể xin **persistable URI permission** khi provider/hệ thống hỗ trợ. |
| Photo Picker do hệ thống cung cấp | `PickVisualMedia` | `PickVisualMediaRequest` → `Uri?` | Nên ưu tiên khi chỉ cần chọn ảnh/video. |
| Chụp ảnh vào URI đích do app tạo | `TakePicture` | `Uri` → `Boolean` | Phải chuẩn bị URI và nơi lưu đầu ra trước khi launch. |
| Xin một quyền nguy hiểm | `RequestPermission` | Tên permission `String` → `Boolean` | Phải có quyền được khai báo và giải thích lý do khi thích hợp. |
| Chạy một Activity và lấy result Intent | `StartActivityForResult` | `Intent` → `ActivityResult` | Dùng khi cần đọc `resultCode`/`data`. |
| Giao tiếp có cấu trúc với Activity của chính app | Custom `ActivityResultContract<I, O>` | Kiểu riêng → kiểu riêng | Đóng gói logic create/parse rõ ràng. |

**Không xin quyền đọc toàn bộ thư viện ảnh chỉ để chọn một ảnh qua Photo Picker.** Nên dùng giải pháp phạm vi quyền hẹp nhất phù hợp. Quyền `READ_MEDIA_IMAGES` hay các quyền media khác có quy định theo phiên bản Android và mục đích sử dụng; chúng không phải điều kiện mặc định để chọn một ảnh bằng Photo Picker.

## 6. Photo Picker với PickVisualMedia

Khi nhu cầu là **chọn một ảnh hoặc video từ thiết bị**, Photo Picker là lựa chọn phù hợp. Activity Result contract có thể sử dụng cơ chế tương thích trên môi trường được hỗ trợ:

```kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun PickPhotoButton(
    onPhotoSelected: (Uri) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri != null) {
            onPhotoSelected(uri)
        }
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
        Text("Đính kèm ảnh")
    }
}
```

Một số điểm cần hiểu:

- Contract trả về **URI** của nội dung được chọn, không nhất thiết là đường dẫn file có thể đọc bằng `File(uri.path)`.
- Ở những cấu hình nền tảng không hỗ trợ Photo Picker gốc, Activity Result library có thể dùng cơ chế thay thế theo tài liệu và phiên bản AndroidX đang dùng.
- URI có thể chỉ đi kèm **quyền đọc được cấp cho lần chọn**, không nên tự giả định WorkManager sẽ còn quyền ở một phiên khác.
- Nếu phải lưu lâu dài, nên **copy dữ liệu vào vùng private của ứng dụng** hoặc sử dụng quyền đọc bền vững đúng cách theo contract/provider.

Một API gần tên là `PickMultipleVisualMedia()` dành cho nhiều ảnh; khi xử lý nhiều URI, cần giới hạn số lượng và kích thước tổng, đồng thời xử lý trường hợp người dùng chọn ít hơn mong đợi.

## 7. Mở tài liệu và quyền đọc bền vững với OpenDocument

Khi người dùng chọn tài liệu PDF hoặc ảnh mà ứng dụng cần **mở lại sau khi khởi động lại**, dùng `OpenDocument` với Storage Access Framework:

```kotlin
import android.content.Intent
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

@Composable
fun OpenDocumentButton(
    onDocumentChosen: (uri: Uri, persisted: Boolean) -> Unit
) {
    val resolver = LocalContext.current.contentResolver

    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) {
            val persisted = try {
                resolver.takePersistableUriPermission(
                    uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION
                )
                true
            } catch (error: SecurityException) {
                false
            }

            onDocumentChosen(uri, persisted)
        }
    }

    Button(
        onClick = {
            launcher.launch(
                arrayOf("application/pdf", "image/*")
            )
        }
    ) {
        Text("Mở tài liệu")
    }
}
```

### Phân biệt quyền tạm và quyền bền vững

- `OpenDocument` sử dụng cơ chế chọn tài liệu cho phép ứng dụng xin giữ quyền truy cập URI qua lần khởi động khác, nếu tài liệu/provider hỗ trợ.
- `takePersistableUriPermission()` cố giữ quyền **đọc** đối với URI đã chọn; không nên yêu cầu quyền **ghi** nếu ứng dụng chỉ cần đọc.
- Nếu không thể giữ quyền, callback ví dụ báo `persisted=false`; ứng dụng có thể **nhập/copy nội dung ngay khi còn quyền tạm**, hoặc thông báo cần chọn lại tài liệu sau.
- Ngay cả khi đã lấy persistable grant thành công, file vẫn có thể bị người dùng xóa, di chuyển hoặc quyền bị thu hồi. Khi mở lại phải xử lý `SecurityException`, `FileNotFoundException` và I/O error.
- Khi không còn cần tài liệu đã cấp quyền bền vững, ứng dụng nên có chính sách **releasePersistableUriPermission** tương ứng để không giữ các grant không cần thiết.

**Quan trọng:** `GetContent` và `PickVisualMedia` không nên bị mặc định coi là có cùng chế độ lưu quyền với `OpenDocument`. Hãy kiểm tra hợp đồng API và thực tế URI/provider trước khi thiết kế công việc chạy nền.

### Vì sao không lưu URI rồi dùng File(uri.path)?

Một URI dạng:

```text
content://com.example.provider/document/12345
```

không phải đường dẫn file trực tiếp trong filesystem của ứng dụng. `uri.path` chỉ là đường dẫn **bên trong cấu trúc URI của provider**. Để đọc nội dung, dùng `ContentResolver.openInputStream(uri)` hoặc API tương ứng; không dựng `File(uri.path)` rồi giả định quyền đọc.

## 8. RequestPermission: callback trả Boolean, không phải dữ liệu nghiệp vụ

Nếu ứng dụng thật sự cần quyền nguy hiểm (ví dụ quyền micro để **ghi âm bằng API trực tiếp**), dùng `RequestPermission`:

```kotlin
import android.Manifest
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AskMicrophoneButton(
    onGranted: () -> Unit,
    onDenied: () -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted: Boolean ->
        if (granted) {
            onGranted()
        } else {
            onDenied()
        }
    }

    Button(
        onClick = {
            launcher.launch(Manifest.permission.RECORD_AUDIO)
        }
    ) {
        Text("Cho phép dùng micro")
    }
}
```

Để mẫu này hoạt động trong ứng dụng thật, quyền `android.permission.RECORD_AUDIO` phải được khai báo trong manifest, và yêu cầu quyền cần đặt đúng ngữ cảnh người dùng hiểu lý do. Android có các quy tắc khác nhau theo phiên bản nền tảng/target SDK; khi bị từ chối hoặc người dùng chọn không hỏi lại, cần đưa ra hướng giải quyết phù hợp.

**Giá trị `granted=true` chỉ có nghĩa quyền vừa được chấp thuận theo cơ chế hệ thống.** Nó không xác nhận đã ghi âm thành công. Trạng thái “Đã lưu bản ghi âm” chỉ được báo sau khi thao tác ghi file/Room thành công.

### Trường hợp không cần yêu cầu quyền rộng

Nếu chỉ muốn chọn ảnh, **Photo Picker** hoặc `GetContent` thường đáp ứng mà không cần quyền truy cập toàn bộ thư viện. Tránh yêu cầu `READ_MEDIA_IMAGES` chỉ để mở một picker, vì người dùng có thể từ chối quyền không cần thiết.

## 9. TakePicture: chuẩn bị URI trước khi mở máy ảnh

Contract `ActivityResultContracts.TakePicture()` có kiểu đầu vào là **URI nơi ứng dụng muốn nhận ảnh**, kiểu đầu ra là **Boolean** cho biết camera báo đã chụp thành công. URI phải được tạo trước khi mở camera.

Một cách phổ biến là tạo file trong thư mục cache của ứng dụng và chia sẻ URI thông qua **FileProvider**, không chia sẻ `file://` trực tiếp.

```kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.FileProvider
import java.io.File

@Composable
fun CapturePhotoButton(
    onCaptured: (Uri) -> Unit
) {
    val context = LocalContext.current

    // Lưu URI đang chờ để chịu được tái tạo cấu hình phù hợp.
    var pendingUriText by rememberSaveable {
        mutableStateOf<String?>(null)
    }

    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.TakePicture()
    ) { success ->
        val uri = pendingUriText?.let(Uri::parse)
        pendingUriText = null

        if (success && uri != null) {
            onCaptured(uri)
        }
    }

    Button(
        onClick = {
            val outputDir = File(
                context.cacheDir,
                "captures"
            ).apply { mkdirs() }

            val file = File.createTempFile(
                "capture_",
                ".jpg",
                outputDir
            )

            val uri = FileProvider.getUriForFile(
                context,
                context.packageName + ".fileprovider",
                file
            )

            pendingUriText = uri.toString()
            launcher.launch(uri)
        }
    ) {
        Text("Chụp ảnh")
    }
}
```

Đoạn mã minh họa luồng **đầu ra do app tạo**. Trước khi dùng cần cấu hình provider đúng với các đường dẫn được chia sẻ, và xử lý ngoại lệ khi không có camera, tạo file thất bại hoặc không thể mở camera. Nếu người dùng hủy, file cache trống/dư có thể cần được xóa theo chính sách của ứng dụng.

### Cấu hình FileProvider minh họa

Trong thẻ application của AndroidManifest:

```xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">

    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
```

Với `res/xml/file_paths.xml`:

```xml
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <cache-path
        name="captures"
        path="captures/" />
</paths>
```

`authorities` của provider phải khớp phần `context.packageName + ".fileprovider"` trong Kotlin; khi app dùng `applicationId` có hậu tố flavor, cần kiểm tra giá trị build thực tế. Trong dự án đang sử dụng `FileProvider` khác, nên tích hợp với provider hiện có thay vì tạo nhiều provider trùng authority.

### Vì sao rememberSaveable chỉ là một phần giải pháp?

`pendingUriText` có thể hỗ trợ phục hồi URI chờ qua thay đổi cấu hình khi saved state được lưu và khôi phục. Nhưng điều đó **không bảo đảm** ảnh vẫn tồn tại trong cache hoặc callback chắc chắn quay về sau mọi kiểu process death.

Với chức năng ảnh quan trọng, cần chiến lược làm sạch file cache, lưu định danh thao tác, kiểm tra file có nội dung thật sau kết quả `success`, và chỉ chuyển ảnh sang storage bền vững khi đã xác minh nó có thể đọc được.

## 10. Nhận kết quả từ Activity khác thuộc chính ứng dụng

Không phải ứng dụng nào cũng chỉ có một Activity. Đôi khi một màn hình legacy được viết dưới dạng `EditNoteActivity`. Caller muốn mở Activity đó với `noteId` và nhận `savedNoteId` sau khi người dùng lưu.

### Dùng StartActivityForResult

```kotlin
import android.app.Activity
import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

@Composable
fun OpenLegacyEditorButton(
    noteId: Long,
    onSaved: (Long) -> Unit
) {
    val context = LocalContext.current

    val editorLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            val id = result.data
                ?.getLongExtra("saved_note_id", -1L) ?: -1L

            if (id > 0L) {
                onSaved(id)
            }
        }
        // RESULT_CANCELED: không báo đã lưu.
    }

    Button(
        onClick = {
            val intent = Intent(
                context,
                EditNoteActivity::class.java
            ).putExtra("note_id", noteId)

            editorLauncher.launch(intent)
        }
    ) {
        Text("Mở trình sửa cũ")
    }
}
```

Trong `EditNoteActivity`, **chỉ sau khi Repository/Room xác nhận lưu thành công** mới trả về:

```kotlin
import android.app.Activity
import android.content.Intent

// Bên trong EditNoteActivity, sau khi save thật sự hoàn tất:
setResult(
    Activity.RESULT_OK,
    Intent().putExtra("saved_note_id", savedNoteId)
)
finish()
```

Nếu người dùng nhấn Back hoặc đóng màn hình trước khi lưu, thường trả kết quả hủy, không tự phát `RESULT_OK`.

### Khi nào không cần Activity Result API?

Với kiến trúc **single-Activity + Navigation Compose**, nhiều màn hình chỉ là các composable destination trong cùng Activity. Chuyển từ editor về danh sách không nhất thiết cần Activity Result API; có thể:

- Ghi nội dung vào **Room** rồi để danh sách quan sát `Flow` cập nhật.
- Trả về ID kết quả qua cơ chế state/navigation phù hợp khi có lý do nghiệp vụ.
- Dùng `popBackStack()` để điều hướng, không tạo một Activity riêng chỉ để nhận kết quả.

**Đừng trộn lẫn hai khái niệm:** `ActivityResultLauncher` phục vụ yêu cầu tương tác với Activity/contract bên ngoài luồng hiện tại; navigation back stack nội bộ là một cơ chế khác.

## 11. Custom ActivityResultContract: đóng gói đầu vào/đầu ra

Khi một Activity trả kết quả có cấu trúc, custom contract giúp các màn hình caller không phải lặp logic Intent extra.

Ví dụ contract nhận ID ghi chú cần sửa và trả `Long?`:

```kotlin
import android.app.Activity
import android.content.Context
import android.content.Intent
import androidx.activity.result.contract.ActivityResultContract

class EditNoteContract : ActivityResultContract<Long, Long?>() {

    override fun createIntent(
        context: Context,
        input: Long
    ): Intent {
        return Intent(
            context,
            EditNoteActivity::class.java
        ).putExtra("note_id", input)
    }

    override fun parseResult(
        resultCode: Int,
        intent: Intent?
    ): Long? {
        if (resultCode != Activity.RESULT_OK) {
            return null
        }

        val savedId = intent
            ?.getLongExtra("saved_note_id", -1L) ?: -1L

        return savedId.takeIf { it > 0L }
    }
}
```

Gọi từ Compose:

```kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun EditNoteButton(
    noteId: Long,
    onNoteSaved: (Long) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        contract = EditNoteContract()
    ) { savedId: Long? ->
        savedId?.let(onNoteSaved)
    }

    Button(onClick = { launcher.launch(noteId) }) {
        Text("Sửa ghi chú")
    }
}
```

Ưu điểm:

- Caller chỉ biết `Long` đầu vào và `Long?` đầu ra.
- Kiểm tra `resultCode`, xử lý Intent và lọc ID không hợp lệ được đặt trong contract.
- Dễ xây dựng test cho `parseResult()` với các kết quả thành công/hủy khác nhau.

**Giới hạn:** vì `Long? = null` đại diện cả hủy và dữ liệu trả về không hợp lệ, nếu UX phải phân biệt các lỗi, nên thiết kế kiểu đầu ra giàu thông tin hơn (ví dụ sealed result) và giữ thông báo lỗi nghiệp vụ tại nguồn phù hợp. Contract không làm sai dữ liệu thành đúng chỉ nhờ ép kiểu.

## 12. registerForActivityResult trong ComponentActivity và Fragment

Nếu đang viết UI ngoài Compose hoặc cần tích hợp một Activity/Fragment hiện có, đăng ký launcher bằng `registerForActivityResult()`.

Ví dụ Activity:

```kotlin
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class AttachmentActivity : ComponentActivity() {

    private val selectImage = registerForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        if (uri != null) {
            onImageReturned(uri)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Tại sự kiện người dùng bấm chọn ảnh:
        // selectImage.launch("image/*")
    }

    private fun onImageReturned(uri: Uri) {
        // Gửi sang tầng xử lý nhập tệp / ViewModel.
    }
}
```

### Quy tắc đăng ký theo lifecycle

- Đăng ký launcher **nhất quán mỗi lần Activity/Fragment được tạo**. Đừng đặt lệnh `registerForActivityResult()` trong handler click hoặc một nhánh có điều kiện thay đổi giữa các lần khôi phục.
- Nếu có nhiều launcher trong cùng một Activity/Fragment, duy trì **thứ tự đăng ký ổn định** để các kết quả đang chờ được phân phối đúng sau khi tạo lại.
- Không được `launch()` khi caller còn chưa đến trạng thái lifecycle cho phép; bình thường launch trong callback thao tác người dùng sau khi màn hình sẵn sàng.
- Fragment nên đăng ký trước lúc bước vào trạng thái hoạt động; thực hiện theo khuyến nghị của AndroidX thay vì đăng ký muộn trong click.
- Không giả định callback luôn được gọi **một lần duy nhất cho mọi kiểu thoát ứng dụng**, vì provider có thể hủy, tiến trình có thể bị kết thúc và người dùng có thể rời task.

### Activity Result Registry làm gì?

`ActivityResultRegistry` lưu khóa launcher và điều phối callback theo trạng thái lifecycle. Nó giúp hệ thống khôi phục đường phân phối kết quả khi Activity/Fragment được tạo lại trong những trường hợp được hỗ trợ. Nhưng Registry **không biết nghiệp vụ ghi chú, Room, quyền URI dài hạn hay tài khoản người dùng**.

Không thay Activity Result Registry bằng một singleton tự giữ callback Activity: singleton dễ giữ reference vòng đời cũ và không được tích hợp saved state chuẩn.

## 13. Quản lý URI trước khi lưu vào Room và dùng trong WorkManager

Một URI được trả về không phải tệp do ứng dụng sở hữu. Nếu WorkManager chạy sau hàng giờ hoặc sau khi ứng dụng khởi động lại, quyền đọc một URI tạm thời có thể không còn. Vì vậy cần quyết định **đường lưu trữ** trước khi ghi metadata.

| Nhu cầu | Cách xử lý hợp lý |
| --- | --- |
| Chỉ xem trước ảnh ngay lập tức | Dùng URI được cấp khi còn quyền; xử lý lỗi khi mở. |
| Ghi chú cần giữ ảnh lâu dài, kể cả offline | **Copy vào app-private storage**, sau đó lưu đường dẫn/ID nội bộ vào Room. |
| Tài liệu dùng lại từ provider ngoài | `OpenDocument` và persistable grant khi được hỗ trợ, hoặc nhập bản sao. |
| WorkManager tải ảnh lên server sau | Cho worker đọc **bản sao do app sở hữu** hoặc URI đã có quyền bền vững được kiểm chứng. |
| Xóa ghi chú hoặc thay ảnh | Dọn metadata Room, bản sao nội bộ và quyền provider còn giữ theo chính sách dữ liệu. |

### Lớp nhập tệp: chạy trên IO dispatcher

Đoạn ví dụ sau tạo **bản sao riêng trong thư mục filesDir**, giới hạn kích thước tối đa 10 MiB. Nó chỉ là bước copy: một ứng dụng phát hành còn cần xác minh định dạng thực, kiểm tra MIME và triển khai lưu metadata Room bằng transaction phù hợp.

```kotlin
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileNotFoundException
import java.io.IOException

suspend fun copyAttachmentToAppStorage(
    context: Context,
    noteId: Long,
    source: Uri
): String = withContext(Dispatchers.IO) {
    val dir = File(
        context.filesDir,
        "note_attachments"
    ).apply {
        if (!exists() && !mkdirs()) {
            throw IOException("Không tạo được thư mục tệp đính kèm.")
        }
    }

    val outputFile = File.createTempFile(
        "note_" + noteId + "_",
        ".bin",
        dir
    )

    try {
        val input = context.contentResolver.openInputStream(source)
            ?: throw FileNotFoundException("Không mở được URI đã chọn.")

        input.use { sourceStream ->
            outputFile.outputStream().use { targetStream ->
                val buffer = ByteArray(8 * 1024)
                val maxBytes = 10L * 1024L * 1024L
                var total = 0L

                while (true) {
                    val bytesRead = sourceStream.read(buffer)
                    if (bytesRead < 0) break
                    if (bytesRead == 0) continue

                    total += bytesRead
                    if (total > maxBytes) {
                        throw IOException("Tệp vượt giới hạn 10 MiB.")
                    }

                    targetStream.write(
                        buffer,
                        0,
                        bytesRead
                    )
                }

                if (total == 0L) {
                    throw IOException("Tệp rỗng.")
                }
            }
        }

        // Đây là đường dẫn của bản sao thuộc app, không phải URI nguồn.
        outputFile.absolutePath
    } catch (error: Exception) {
        outputFile.delete()
        throw error
    }
}
```

**Những điều code đã làm:**

- Đọc từ URI bằng `ContentResolver.openInputStream()`.
- Copy trên `Dispatchers.IO`, tránh chặn main thread khi ảnh/tài liệu lớn.
- Không tin `uri.path` là đường dẫn của tệp ngoài.
- Không dùng tên file do provider trả về để tạo đường dẫn filesystem trực tiếp.
- Giới hạn dữ liệu đọc thực tế thay vì chỉ tin metadata khai báo kích thước.
- Xóa file dở dang nếu copy thất bại.

**Những việc code chưa làm:** xác thực nội dung là ảnh hợp lệ, nhận diện loại tệp an toàn, xử lý biến thể ảnh/video theo yêu cầu, mã hóa dữ liệu nhạy cảm, thực hiện transaction liên kết file với Room và dọn file nếu **bước ghi Room sau đó** thất bại. Ứng dụng thực tế phải bổ sung.

### Chỉ báo đã lưu phải dựa trên kết quả thật

Luồng an toàn:

```text
Callback Uri
   |
   v
ViewModel: Importing
   |
   v
Repository: copy dữ liệu vào storage ứng dụng
   |
   v
Repository: ghi metadata trong Room
   |
   +-- Thành công --> UI: Đã đính kèm trên thiết bị
   |
   +-- Thất bại  --> UI: Nhập tệp lỗi, cho phép chọn lại
   |
   v
WorkManager: tải tệp nội bộ lên server khi có mạng
```

Không hiển thị “Đã đồng bộ” chỉ vì Activity Result trả URI. Ngay cả khi Room đã lưu thành công, điều đó chỉ xác nhận **lưu tại thiết bị**; server còn cần xác nhận đồng bộ.

## 14. Kết nối Activity Result với ViewModel và StateFlow

Một thiết kế tốt là composable nhận **state và callback**. UI giữ launcher; ViewModel sở hữu quá trình nhập tệp, kết quả và lỗi.

Mô hình:

```kotlin
sealed interface ImportStatus {
    data object Idle : ImportStatus
    data object Importing : ImportStatus

    data class Imported(
        val localAttachmentId: Long
    ) : ImportStatus

    data class Failed(
        val message: String
    ) : ImportStatus
}

data class NoteEditorUiState(
    val noteId: Long,
    val importStatus: ImportStatus = ImportStatus.Idle
)
```

Repository định nghĩa ranh giới nghiệp vụ:

```kotlin
import android.net.Uri

interface AttachmentRepository {
    suspend fun importAttachment(
        noteId: Long,
        source: Uri
    ): Long
}
```

Một ViewModel minh họa:

```kotlin
import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteAttachmentViewModel(
    private val repository: AttachmentRepository,
    noteId: Long
) : ViewModel() {

    private val _state = MutableStateFlow(
        NoteEditorUiState(noteId = noteId)
    )
    val state = _state.asStateFlow()

    fun onAttachmentSelected(uri: Uri) {
        // ViewModel thuộc đúng một noteId / destination entry.
        if (_state.value.importStatus == ImportStatus.Importing) {
            return
        }

        _state.update {
            it.copy(importStatus = ImportStatus.Importing)
        }

        val selectedNoteId = _state.value.noteId

        viewModelScope.launch {
            try {
                val attachmentId = repository.importAttachment(
                    selectedNoteId,
                    uri
                )

                _state.update {
                    it.copy(
                        importStatus = ImportStatus.Imported(attachmentId)
                    )
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _state.update {
                    it.copy(
                        importStatus = ImportStatus.Failed(
                            "Không thể thêm tệp. Hãy thử lại."
                        )
                    )
                }
            }
        }
    }
}
```

Trong ứng dụng, Repository nên nhận `Context` ở dạng **application context** qua dependency injection, để đọc ContentResolver và copy tệp. Không truyền Activity context vào ViewModel và lưu giữ nó lâu dài.

### Route Compose nhận callback

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteAttachmentRoute(
    viewModel: NoteAttachmentViewModel
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    ChooseImageButton(
        onImageChosen = viewModel::onAttachmentSelected
    )

    // Phần giao diện khác sử dụng state.importStatus để báo
    // Đang nhập / Đã đính kèm / Lỗi.
}
```

Mã `NoteAttachmentRoute` minh họa đường callback; UI hoàn chỉnh nên hiển thị trạng thái nhập, preview, nút thử lại, không xóa nội dung ghi chú khi nhập tệp thất bại.

### Bảo đảm đúng ghi chú và đúng tài khoản

Ở màn hình chi tiết, ViewModel nên gắn với **NavBackStackEntry** của ghi chú cụ thể và nhận ID từ route/Stored State hợp lệ. Nếu user chuyển sang ghi chú hoặc tài khoản khác khi trình chọn đang mở, callback cũ phải bị chặn hoặc ràng buộc với ID của yêu cầu gốc.

Đối với ứng dụng đa tài khoản, Repository còn phải xác minh quyền truy cập dữ liệu theo account hiện hành. **URI và noteId không phải bằng chứng ủy quyền.**

## 15. Activity Result API và back stack: những hành vi cần nắm

| Sự kiện | Điều có thể xảy ra | Cách xử lý đúng |
| --- | --- | --- |
| Mở trình chọn ảnh | UI ngoài phủ lên hoặc đưa Activity hiện tại sang pause/stop | Không coi việc mất focus là lỗi. |
| Người dùng chọn ảnh | Callback nhận `Uri` hợp lệ về mặt API | Kiểm tra URI, đọc thử/copy an toàn. |
| Người dùng nhấn Back trong picker | Callback có thể nhận `null` | Trở về editor, không báo thành công. |
| Mở Activity sửa ghi chú và nhấn Save | Bên được mở set `RESULT_OK`, kết quả được trả về caller | Chỉ set result sau commit thực tế. |
| Người dùng hủy editor riêng | `RESULT_CANCELED` hoặc output null | Giữ dữ liệu/UX theo quy tắc hủy. |
| Activity gốc xoay màn hình khi yêu cầu đang chạy | Activity có thể được tạo lại | Đăng ký launcher ổn định, khôi phục dữ liệu đầu vào cần thiết. |
| Hệ thống kết thúc tiến trình | Object ViewModel/Activity cũ không còn | Không giả định callback hoặc state cũ luôn đủ; dựa vào saved state/Room khi phù hợp. |
| Người dùng chuyển tài khoản khi picker mở | URI trả về có thể đến trong ngữ cảnh account khác | Ràng buộc yêu cầu với account/note hoặc hủy. |
| Tệp provider bị xóa trước khi import | Đọc URI thất bại | Xử lý `FileNotFoundException`, thông báo chọn lại. |
| WorkManager chạy sau khi quyền tạm đã hết | Worker không đọc được URI ngoài | Dùng file nội bộ hoặc persistable grant phù hợp. |

### Activity Result API có tự quản lý back stack của NavHost không?

**Không.** Registry quản lý yêu cầu/kết quả; `NavController` quản lý destination stack nội bộ. Sau khi chọn ảnh, bạn không cần `navigate("editor")` chỉ để “trở về” nếu editor vẫn đang hiển thị. Thao tác điều hướng chỉ thực hiện nếu có yêu cầu trải nghiệm riêng.

Với việc đi qua Activity khác, khi Activity đó `finish()`, hệ thống quản lý back stack Activity phù hợp. Nhưng app vẫn phải xử lý việc người dùng có thể quay lại một entry đã thay đổi hoặc một Activity caller đã được tái tạo.

## 16. Saved state, process death và dữ liệu đang chờ

Activity Result API có thể giữ trạng thái đăng ký trong các trường hợp Activity/Fragment được tạo lại; **đầu vào nghiệp vụ** thường không được tự khôi phục chỉ nhờ launcher.

Ví dụ `TakePicture`:

- URI đầu ra được tạo **trước khi mở camera**.
- Kết quả trả về là `Boolean`, không chứa lại URI đầu vào.
- Nếu app không giữ URI đang chờ, nhận `true` cũng không biết file nào được chụp.

Giải pháp đơn giản là lưu **URI đang chờ dưới dạng String nhỏ** bằng `rememberSaveable` hoặc `SavedStateHandle`, theo vòng đời owner và yêu cầu khôi phục.

Tương tự, khi chọn tệp cho ghi chú 101, nếu callback có thể đến sau khi màn hình bị tái tạo, cần có cách xác định **đúng noteId**. Hãy coi thông tin này là **pending operation state**, không lấy một ID mới từ một màn hình đã thay đổi.

### SavedStateHandle có thay được Room không?

**Không.** SavedStateHandle phù hợp với state nhỏ phục vụ khôi phục trong những trường hợp hệ thống có saved state; không phải nơi lưu ảnh, đường dẫn không đáng tin, nội dung dài hoặc dữ liệu phải tồn tại qua mọi lần khởi chạy.

Nếu người dùng yêu cầu “đã đính kèm là phải còn dù tắt/mở ứng dụng”, phải hoàn tất **copy file và commit Room** trước khi báo thành công.

### Lưu ý quyền URI sau process death

Ngay cả khi khôi phục được chuỗi URI, ứng dụng vẫn cần có quyền mở nội dung. Nếu provider không còn cấp quyền, `openInputStream()` có thể thất bại. Vì vậy **khôi phục URI text** và **khôi phục khả năng đọc nội dung** là hai điều khác nhau.

## 17. Bảo mật, riêng tư và dữ liệu không đáng tin

Activity Result trả một URI hoặc Intent do thành phần khác cung cấp. **Không coi kết quả là dữ liệu đáng tin hoàn toàn.**

- **Không tin đường dẫn hoặc tên file:** provider có thể trả tên rất dài, ký tự lạ hoặc MIME type không khớp nội dung.
- **Không tự tin kích thước:** kiểm tra số byte thực khi đọc/copy và giới hạn theo chính sách ứng dụng.
- **Không tin ID từ Intent ngoài:** đối chiếu quyền người dùng và dữ liệu Room/backend, đặc biệt với ghi chú thuộc nhiều tài khoản.
- **Không ghi URI chứa thông tin riêng tư vào log công khai** nếu không cần thiết; chỉ log dữ liệu chẩn đoán tối thiểu.
- **Không xuất file riêng tư qua file://**; dùng FileProvider và quyền chia sẻ URI được quản lý.
- **Không yêu cầu quyền rộng chỉ để chọn một file**, nếu SAF/Photo Picker đáp ứng.
- **Không chạy I/O trên main thread** trong callback Activity Result: đưa sang Repository/dispatcher phù hợp.
- **Không tự động gửi file lên server khi người dùng chưa xác nhận điều đó** nếu yêu cầu sản phẩm không cho phép.

**Kết quả chọn ảnh và kết quả nhập/lưu vào ứng dụng là hai trạng thái riêng.** Khi nhập gặp lỗi, người dùng phải biết “Chưa thêm được ảnh” và có lựa chọn thử lại.

## 18. Kiểm thử Activity Result mà không phụ thuộc hoàn toàn picker thật

UI test có thể kiểm tra nút và callback dưới dạng **giao diện tách rời**; instrumentation test kiểm tra tích hợp với Activity Result Registry/contract và provider.

### Test callback UI

Một composable thuần nhận callback:

```kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AddAttachmentAction(
    onClick: () -> Unit
) {
    Button(onClick = onClick) {
        Text("Thêm tệp")
    }
}
```

UI test xác nhận user bấm nút tạo đúng sự kiện:

```kotlin
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class AddAttachmentUiTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun clickRequestsAttachmentSelection() {
        var clicks = 0

        composeRule.setContent {
            AddAttachmentAction(
                onClick = { clicks++ }
            )
        }

        composeRule.onNodeWithText("Thêm tệp").performClick()

        composeRule.runOnIdle {
            assertEquals(1, clicks)
        }
    }
}
```

**Bài test này không tự mở picker hệ thống.** Nó chỉ xác nhận nút phát sự kiện. Nếu cần test contract/registry, hãy dùng Android instrumentation với ActivityResultRegistry giả hoặc tạo một Activity test trả Intent result có kiểm soát.

### Test custom contract parseResult

```kotlin
import android.app.Activity
import android.content.Intent
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class EditNoteContractTest {
    private val contract = EditNoteContract()

    @Test
    fun successfulResultReturnsSavedId() {
        val intent = Intent()
            .putExtra("saved_note_id", 42L)

        val result = contract.parseResult(
            Activity.RESULT_OK,
            intent
        )

        assertEquals(42L, result)
    }

    @Test
    fun canceledResultReturnsNull() {
        val result = contract.parseResult(
            Activity.RESULT_CANCELED,
            Intent().putExtra("saved_note_id", 42L)
        )

        assertNull(result)
    }

    @Test
    fun invalidIdReturnsNull() {
        assertNull(
            contract.parseResult(
                Activity.RESULT_OK,
                Intent().putExtra("saved_note_id", -1L)
            )
        )
    }
}
```

Các test dùng `Intent`/`Activity`; chạy chúng trong **instrumentation hoặc Robolectric** nếu JVM thuần không có Android runtime phù hợp. Unit test logic nghiệp vụ `importAttachment()` có thể dùng fake Repository/ContentResolver thích hợp, và nên kiểm tra exception cùng cleanup.

### Ma trận kiểm thử cần bao phủ

| Tình huống | Kỳ vọng |
| --- | --- |
| Chọn ảnh thành công | Callback nhận URI; ViewModel chuyển sang Importing, sau import thành Imported. |
| Nhấn Back trong picker | Callback null; không gắn bản ghi, không hiện “Đã lưu”. |
| Provider trả URI không đọc được | Có lỗi phù hợp, dữ liệu ghi chú cũ không mất. |
| Chọn file hơn giới hạn cho phép | Import thất bại, xóa file tạm, Room không gắn file dở dang. |
| `OpenDocument` có persistable grant | Có thể thử đọc lại sau lần khởi động tiếp theo. |
| `GetContent` URI chỉ có quyền tạm | Sau khi import file nội bộ, WorkManager vẫn đọc được bản sao. |
| `TakePicture` thành công | File đầu ra thuộc URI đã tạo và có dữ liệu hợp lệ. |
| Hủy `TakePicture` | Không gắn ảnh, dọn file cache dư. |
| Cho phép/không cho phép quyền microphone | Callback Boolean đúng, tính năng ghi âm chỉ chạy khi có quyền. |
| Activity khác trả `RESULT_OK`/CANCELED | Contract phân biệt thành công và hủy. |
| Xoay màn hình khi picker đang mở | Launcher đăng ký lại đúng; pending input được giữ khi có saved state. |
| Process death | Không giả định callback/URI vẫn hợp lệ; nội dung đã commit Room còn. |
| Đổi ghi chú hoặc tài khoản trong lúc picker mở | Không gắn tệp vào ghi chú/tài khoản khác. |
| Không có mạng | Import local vẫn thành công; worker đồng bộ sau khi có mạng. |

## 19. Những lỗi thường gặp và cách xử lý

| Lỗi | Vì sao sai? | Sửa thế nào? |
| --- | --- | --- |
| Gọi `launcher.launch()` trong thân composable | Có thể khởi chạy lại khi recomposition | Gọi trong onClick hoặc side effect có kiểm soát. |
| Đăng ký launcher khi người dùng vừa bấm nút | Trái hợp đồng đăng ký theo lifecycle | Đăng ký ổn định trước khi cần launch. |
| Không kiểm tra `uri == null` | Người dùng hủy vẫn bị coi là chọn thành công | Xử lý nhánh hủy riêng. |
| Chỉ kiểm tra `onResume()` để suy ra kết quả | Quay lại foreground không đồng nghĩa thành công | Dùng callback contract. |
| Dùng `File(uri.path)` | Content URI không phải file path trực tiếp | Dùng ContentResolver. |
| Lưu tạm URI từ GetContent rồi cho Worker đọc ngày sau | Quyền đọc có thể hết hạn | Copy app-private hoặc dùng grant bền vững hợp lệ. |
| Đổi sang ghi chú khác nhưng callback gắn vào ghi chú mới | Mất ngữ cảnh yêu cầu | Ràng buộc pending operation với noteId/owner. |
| Coi `RequestPermission(true)` là đã ghi âm | Quyền không phải kết quả I/O | Xác nhận ghi file/Room riêng. |
| Chỉ dựa vào `TakePicture(true)` mà không kiểm tra output | File có thể rỗng/hỏng hoặc cache đã mất | Xác minh file/URI trước khi dùng. |
| Gửi `RESULT_OK` trước khi lưu xong | Caller báo thành công sai | Set result sau commit Repository. |
| Truyền token vào result Intent hoặc route | Có thể lộ thông tin và tăng rủi ro | Chỉ truyền ID/kết quả tối thiểu. |
| Dùng launcher ở ViewModel | ViewModel bị gắn với UI lifecycle | UI giữ launcher, ViewModel nhận kết quả. |
| Không xử lý Activity tái tạo | Mất pending URI hoặc chọn nhầm noteId | SavedStateHandle/rememberSaveable cho dữ liệu nhỏ. |
| Coi Room và WorkManager có cùng vòng đời với picker | Worker có thể chạy lâu sau khi picker đóng | Lưu tệp nội bộ và trạng thái pending bền vững. |

## 20. Bài thực hành: đính kèm ảnh vào sổ tay ngoại tuyến

Giả sử ứng dụng có ghi chú **ID 42**, đã lưu trong Room. Người dùng có thể chọn ảnh, chụp ảnh hoặc mở PDF để đính kèm. Khi không có mạng, tệp phải được nhập vào app trước, rồi WorkManager đồng bộ sau.

Giả định trong bài:

- Ứng dụng chỉ chấp nhận **ảnh hoặc PDF**, mỗi tệp tối đa **10 MiB** sau khi đọc thực tế.
- Có thể có **một thao tác chọn tệp đang chờ** cho mỗi phiên editor.
- Người dùng có thể hủy picker mà không làm mất nội dung ghi chú.
- Nếu người dùng đổi sang ghi chú khác/tài khoản khác khi picker đang mở, kết quả cũ **không tự gắn vào ngữ cảnh mới**.
- Để tiếp tục sử dụng tệp sau khi ứng dụng đóng, ứng dụng ưu tiên **bản sao trong app-private storage** và lưu metadata Room.
- Tệp mới chỉ được báo “Đã đính kèm trên thiết bị” khi import và ghi Room đều thành công.

### Câu A — chọn contract

Chọn contract phù hợp trong bốn tình huống:

1. Chọn một ảnh bằng Photo Picker.
2. Mở tài liệu PDF mà ứng dụng muốn đọc lại từ provider sau khi khởi động lại.
3. Hỏi quyền sử dụng micro để ghi âm trực tiếp.
4. Mở `EditNoteActivity` và nhận ID ghi chú đã lưu.

### Câu B — xử lý hủy

Callback `GetContent` nhận `null`. Có nên gọi Repository và chuyển state sang Imported không? Điều gì xảy ra với dữ liệu ghi chú đang sửa?

### Câu C — tuổi thọ URI

Người dùng chọn ảnh `content://...`, sau đó app đóng, WorkManager chạy khi có Wi-Fi một giờ sau. Vì sao chỉ lưu URI trong Room có thể chưa đủ? Nêu một phương án an toàn.

### Câu D — kết quả camera

`TakePicture` trả `true`. Kết quả có chứa trực tiếp một đối tượng `Bitmap` hoặc toàn bộ bytes ảnh không? Ứng dụng lấy ảnh ở đâu? Thông tin nào nên được giữ qua tái tạo Activity?

### Câu E — Activity result

`EditNoteActivity` nhận `noteId=42`, người dùng lưu thành công rồi Activity `finish()`. Đoạn caller có `EditNoteContract` nên nhận kiểu gì? Nếu người dùng nhấn Back mà không lưu thì kết quả gì?

### Câu F — đổi tài khoản

Trong lúc trình chọn ảnh đang mở cho ghi chú 42 của tài khoản A, người dùng chuyển sang B. Callback trả URI sau đó. Có được tự gắn ảnh vào ghi chú ID 42 của B không? Vì sao?

### Câu G — kiểm thử

Liệt kê ít nhất năm trường hợp khác **happy path** cần test để kết quả nhận được an toàn qua lifecycle, I/O và đồng bộ nền.

### Đáp án tự đối chiếu

**A.**

| Tình huống | Contract |
| --- | --- |
| Chọn ảnh qua Photo Picker | `PickVisualMedia` |
| Mở PDF và xin quyền đọc bền vững | `OpenDocument` |
| Xin quyền micro | `RequestPermission` |
| Gọi EditNoteActivity và lấy kết quả | `StartActivityForResult` hoặc custom `EditNoteContract` |

**B.** Không. `null` nghĩa là không có URI được chọn; không được cập nhật Imported. Nội dung ghi chú trong editor được giữ nguyên. UI có thể lặng lẽ trở về trạng thái trước hoặc thông báo thao tác đã hủy tùy UX.

**C.** Một URI ngoài có thể chỉ được cấp quyền đọc tạm. Phương án phù hợp là **đọc bằng ContentResolver khi còn quyền**, copy vào **app-private storage**, sau đó chỉ lưu ID/path của bản sao nội bộ vào Room. WorkManager đọc bản sao ấy thay vì dựa vào grant tạm.

**D.** Contract trả Boolean báo camera cho biết chụp thành công; ảnh được ghi ở **output URI do ứng dụng cung cấp trước khi launch**. Cần giữ URI đó qua tái tạo nếu muốn xử lý callback đúng; sau đó kiểm tra file không rỗng và có nội dung phù hợp.

**E.** Với `EditNoteContract`, caller nhận `Long?`, ví dụ `42L` khi Activity trả `RESULT_OK` cùng `saved_note_id=42`. Nếu hủy hoặc kết quả không hợp lệ, callback nhận `null`.

**F.** **Không.** ID 42 có thể tồn tại ở cả A và B nhưng không cùng dữ liệu/quyền. Yêu cầu chọn file phải gắn với **account ID + note ID + phiên thao tác** hoặc bị hủy khi đổi người dùng; không đính kèm theo ngữ cảnh “hiện tại” mới.

**G.** Nên test ít nhất: hủy picker, URI provider không đọc được, file quá giới hạn, người dùng đổi account, thay noteId, xoay Activity khi picker đang mở, process death, quyền URI hết hạn và import offline trước khi WorkManager chạy. Ngoài ra kiểm tra cleanup file tạm khi lỗi.

### Bài tập mở rộng

Thiết kế state machine cho một thao tác nhập tệp:

```text
Idle
  |
  +-- Chọn tệp --> Picking
                        |
                        +-- Hủy ------> Idle
                        |
                        +-- Có URI ---> Importing
                                           |
                                           +-- Copy + Room OK ---> Imported
                                           |
                                           +-- Lỗi ------------> Failed
```

Thêm mã phiên `selectionId` và `noteId` để tránh gắn file sai ghi chú. Nếu người dùng nhấn **Chọn lại**, phải xác định rõ thao tác cũ bị hủy hay callback cũ còn có thể đến. Chỉ phát **Imported** khi Repository đã commit metadata Room. Nếu đồng bộ bằng WorkManager chưa thành công, UI nên ghi **“Đã lưu trên thiết bị · Chờ đồng bộ”** thay vì “Đã đồng bộ”.

## 21. Ghi nhớ

- **Activity Result API** gồm contract định kiểu, launcher và callback kết quả; dùng thay cách tự phân luồng `requestCode` cũ khi phù hợp.
- Trong **Compose**, đăng ký qua `rememberLauncherForActivityResult()` và gọi `launch()` từ hành động người dùng. Trong **Activity/Fragment**, dùng `registerForActivityResult()` với thứ tự đăng ký ổn định.
- **null/false/RESULT_CANCELED** phải được xử lý như kết quả hủy hoặc thất bại theo contract, không được coi là thành công.
- **Photo Picker, OpenDocument, GetContent, TakePicture và RequestPermission** có hợp đồng và yêu cầu lưu quyền khác nhau. Chọn đúng API cho mục đích.
- **URI content:// không phải đường dẫn File**. Dùng ContentResolver và giới hạn dữ liệu đọc; không tin hoàn toàn metadata từ provider.
- Nếu tệp cần tồn tại lâu hoặc được **WorkManager** xử lý, sử dụng bản sao do ứng dụng sở hữu hoặc quyền URI bền vững đã được cấp hợp lệ, rồi lưu metadata trong **Room**.
- **Launcher thuộc UI lifecycle; ViewModel nhận sự kiện đã được chuẩn hóa** và Repository chịu trách nhiệm nhập, lưu hoặc đồng bộ.
- **Task/back stack và Activity Result không phải một cơ chế**; nhận callback không tự động quyết định điều hướng NavHost.
- Thử cả **thành công, hủy, lỗi I/O, tái tạo Activity, process death, đổi tài khoản, mất mạng và callback đến muộn** trước khi phát hành.

### Tài liệu tham khảo chính thức

- [Android Developers — Get a result from an activity](https://developer.android.com/training/basics/intents/result): Activity Result API và lifecycle.
- [Android Developers — Activity Result Contracts](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts): danh sách contract và chữ ký kiểu.
- [Android Developers — rememberLauncherForActivityResult](https://developer.android.com/reference/kotlin/androidx/activity/compose/package-summary#rememberLauncherForActivityResult(androidx.activity.result.contract.ActivityResultContract,kotlin.Function1)): launcher trong Compose.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh/video theo quyền hẹp.
- [Android Developers — Access documents and other files](https://developer.android.com/training/data-storage/shared/documents-files): Storage Access Framework và URI.
- [Android Developers — Share files using FileProvider](https://developer.android.com/training/secure-file-sharing/setup-sharing): chia sẻ file theo URI an toàn.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): state, rememberSaveable và recomposition.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): metadata và dữ liệu bền vững.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền có điều kiện.
