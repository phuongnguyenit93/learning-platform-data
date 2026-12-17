# Intent tường minh, intent ngầm định và trao đổi dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của `Intent` trong việc yêu cầu Android thực hiện hành động và kết nối các thành phần ứng dụng.
2. Phân biệt **intent tường minh** (*explicit intent*) và **intent ngầm định** (*implicit intent*), chọn đúng loại theo mục đích.
3. Chuyển dữ liệu nhỏ bằng `extras`, lấy kết quả từ một màn hình khác bằng **Activity Result API** và chia sẻ tệp thông qua URI.
4. Hiểu cách Android tìm component qua **intent filter**, action, data, MIME type và category.
5. Thiết kế luồng Intent an toàn khi có ứng dụng bên ngoài, quyền truy cập, thay đổi vòng đời, dữ liệu ngoại tuyến và phiên bản Android khác nhau.

Trong **MOBILE_APPLICATION_DEVELOPMENT**, Android là một nền tảng có các thành phần như `Activity`, `Service` và `BroadcastReceiver`. `Intent` là một đối tượng thông điệp diễn tả **ý định thực hiện hành động**: mở màn hình, yêu cầu ứng dụng khác xem một liên kết, chia sẻ nội dung, hoặc gửi một broadcast được hệ thống cho phép. Hiểu Intent giúp lập trình viên kết hợp SDK gốc với luồng nghiệp vụ, quyền và vòng đời ứng dụng một cách đúng đắn.

> **Ý chính:** Intent là yêu cầu điều hướng hoặc giao tiếp giữa component. Nó không phải cơ sở dữ liệu, không đảm bảo hành động sẽ thành công, và không tự cấp quyền truy cập cho nội dung được gửi.

## 1. Intent là gì và gồm những thông tin nào?

Một `Intent` có thể mô tả:

| Thành phần | Mục đích | Ví dụ |
| --- | --- | --- |
| **Component** | Chỉ định cụ thể component nhận yêu cầu. | `DetailActivity::class.java`. |
| **Action** | Mô tả thao tác muốn thực hiện. | `Intent.ACTION_VIEW`, `Intent.ACTION_SEND`. |
| **Data / URI** | Định danh dữ liệu cần xử lý. | `https://…`, `content://…`. |
| **MIME type** | Cho hệ thống/ứng dụng biết loại dữ liệu. | `text/plain`, `image/jpeg`, `application/pdf`. |
| **Category** | Bổ sung đặc tính cần có của nơi nhận. | `Intent.CATEGORY_BROWSABLE`. |
| **Extras** | Mang dữ liệu bổ sung theo cặp khóa–giá trị. | Mã phiếu, tiêu đề, tùy chọn hiển thị. |
| **Flags** | Điều chỉnh cách mở hoặc xử lý yêu cầu. | Cấp quyền đọc URI tạm thời, điều hướng task/back stack. |

Không phải Intent nào cũng cần đủ mọi trường. Chẳng hạn, mở một màn hình trong app có thể chỉ cần component và ID phiếu; chia sẻ văn bản cần action, MIME type và extra phù hợp.

### 1.1. Luồng tổng quát

```mermaid
flowchart TD
    A["Component phát Intent"] --> B{"Chỉ định component nhận?"}
    B -->|Có| C["Explicit Intent"]
    B -->|Không| D["Implicit Intent"]
    C --> E["Android kiểm tra khả năng khởi chạy và quyền"]
    D --> F["Hệ thống tìm app/component phù hợp intent filter"]
    F --> G{"Có handler khả dụng?"}
    G -->|Không| H["Báo không có ứng dụng hỗ trợ / xử lý lỗi"]
    G -->|Có| E
    E --> I["Component nhận xử lý dữ liệu và thực hiện hành động"]
    I --> J["Có thể trả kết quả, cập nhật trạng thái hoặc hoàn tất"]
```

Sơ đồ giản lược thao tác khởi chạy `Activity`. Các loại component khác như Service hoặc BroadcastReceiver có API, điều kiện khởi chạy và giới hạn nền riêng; không được suy rằng mọi component có thể gọi theo một cách giống nhau.

## 2. Intent tường minh: biết rõ component đích

**Explicit Intent** chỉ định component cụ thể, thường qua lớp Kotlin/Java trong cùng ứng dụng. Đây là lựa chọn mặc định khi mở màn hình nội bộ mà chương trình biết chính xác nơi đến.

Ví dụ trong ứng dụng quản lý kho, người dùng chọn một phiếu để xem chi tiết:

```kotlin
// Bên trong một Activity, khi người dùng chọn phiếu:
val openDetail = Intent(this, DetailActivity::class.java).apply {
    putExtra(DetailActivity.EXTRA_DOCUMENT_ID, documentId)
}
startActivity(openDetail)
```

Ở màn hình nhận:

```kotlin
class DetailActivity : AppCompatActivity() {
    companion object {
        const val EXTRA_DOCUMENT_ID =
            "com.example.inventory.extra.DOCUMENT_ID"
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val documentId = intent.getLongExtra(EXTRA_DOCUMENT_ID, -1L)
        if (documentId <= 0L) {
            // Dữ liệu không hợp lệ: kết thúc và trả về màn hình trước.
            finish()
            return
        }

        // Dùng documentId để tải phiếu từ repository.
        // Không lấy toàn bộ dữ liệu nghiệp vụ từ extras làm nguồn sự thật.
    }
}
```

Đoạn mã giả định có `documentId: Long` hợp lệ, project đã khai báo `AppCompatActivity` và `DetailActivity` trong manifest. Nhờ truyền **ID**, màn hình chi tiết có thể truy vấn lại dữ liệu cục bộ, xử lý thay đổi và khôi phục sau khi tiến trình bị hệ điều hành kết thúc.

Một intent đến component cụ thể **không tự bỏ qua quy tắc exported hoặc permission**: Android vẫn kiểm tra điều kiện truy cập. Bên trong cùng app, Activity nội bộ có thể đặt `android:exported="false"`; nếu muốn app bên ngoài khởi chạy component thì cần chủ động thiết kế giao diện và giới hạn truy cập.

### 2.1. Khai báo Activity trong AndroidManifest.xml

```xml
<application ...>
    <!-- Màn hình khởi chạy từ launcher. -->
    <activity
        android:name=".MainActivity"
        android:exported="true">
        <intent-filter>
            <action android:name="android.intent.action.MAIN" />
            <category android:name="android.intent.category.LAUNCHER" />
        </intent-filter>
    </activity>

    <!-- Chỉ các component thuộc ứng dụng có thể mở theo cách thông thường. -->
    <activity
        android:name=".DetailActivity"
        android:exported="false" />
</application>
```

Đây là **một phần manifest**, các thành phần khác của file đã được lược bỏ. Đối với ứng dụng đặt `targetSdk` từ Android 12 (API 31) trở lên, những component có `intent-filter` phải khai báo tường minh thuộc tính `android:exported`. Trên các cấu hình hiện đại, không nên dựa vào giá trị mặc định để quyết định component có thể được ứng dụng ngoài gọi hay không.

### 2.2. Khi nào dùng explicit intent?

- Mở Activity đã biết trong ứng dụng: danh sách → chi tiết → chỉnh sửa.
- Khởi chạy một component đã biết từ SDK hoặc ứng dụng khác, **nếu component được công khai và cho phép bên gọi truy cập**.
- Tránh đặt các hành động nội bộ nhạy cảm cho hệ thống tự tìm ứng dụng nhận không mong muốn.

Tuy nhiên, biết tên lớp đích không đồng nghĩa với việc có thể khởi chạy một component của app khác. Package có thể chưa cài, tên lớp có thể thay đổi, component có thể không exported hoặc yêu cầu permission. Với thao tác liên ứng dụng thông thường (chia sẻ, mở liên kết), nên ưu tiên action/URI chuẩn hơn là hard-code tên Activity của một app cụ thể.

## 3. Intent ngầm định: mô tả việc cần làm

**Implicit Intent** không chỉ rõ lớp component nhận. Nó mô tả **action**, kiểu dữ liệu và/hoặc URI để Android tìm Activity có thể đáp ứng. Nếu có nhiều lựa chọn, hệ thống có thể đưa ra trình chọn hoặc áp dụng ứng dụng mặc định theo thiết lập người dùng.

### 3.1. Mở một địa chỉ web

```kotlin
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri

val url = Uri.parse("https://developer.android.com")
val viewIntent = Intent(Intent.ACTION_VIEW, url)

try {
    startActivity(viewIntent)
} catch (e: ActivityNotFoundException) {
    // Thông báo cho người dùng không tìm thấy ứng dụng xử lý.
}
```

Đây là yêu cầu mở URL, **không cam kết URL được tải thành công hoặc có kết nối mạng**. Khi URI được tạo từ dữ liệu người dùng/máy chủ, phải kiểm tra scheme, host và ý nghĩa nghiệp vụ. Đừng tin một chuỗi bất kỳ rồi khởi chạy các scheme đặc biệt không được dự định hỗ trợ.

### 3.2. ACTION_SEND: chia sẻ văn bản

```kotlin
val shareIntent = Intent(Intent.ACTION_SEND).apply {
    type = "text/plain"
    putExtra(Intent.EXTRA_SUBJECT, "Thông tin phiếu kiểm kê")
    putExtra(Intent.EXTRA_TEXT, "Mã phiếu: PK-001")
}

val chooser = Intent.createChooser(shareIntent, "Chia sẻ phiếu bằng")
try {
    startActivity(chooser)
} catch (e: ActivityNotFoundException) {
    // Không có hoạt động chia sẻ phù hợp.
}
```

`Intent.createChooser` cung cấp giao diện chọn ứng dụng đích khi phù hợp, giúp người dùng chủ động quyết định gửi dữ liệu cho ai. Khi người dùng chọn ứng dụng khác, **nội dung đã chia sẻ sẽ vượt khỏi phạm vi kiểm soát của app nguồn**; không tự động chia sẻ token, thông tin cá nhân hoặc dữ liệu doanh nghiệp nhạy cảm.

Nếu muốn chia sẻ nhiều tệp, có thể dùng `ACTION_SEND_MULTIPLE` và dữ liệu URI tương ứng. Đối với một tệp, dùng `ACTION_SEND` với `Intent.EXTRA_STREAM` và loại MIME đúng. Việc chia sẻ tệp cần xem thêm **quyền URI tạm thời** ở phần sau.

### 3.3. Action phổ biến

| Action | Ý nghĩa | Dữ liệu thường đi kèm |
| --- | --- | --- |
| `Intent.ACTION_VIEW` | Xem nội dung bằng ứng dụng hỗ trợ. | `Uri` với scheme hợp lệ, có thể kèm MIME type. |
| `Intent.ACTION_SEND` | Chia sẻ một nội dung. | MIME type, `EXTRA_TEXT` hoặc `EXTRA_STREAM`. |
| `Intent.ACTION_SEND_MULTIPLE` | Chia sẻ nhiều nội dung. | Danh sách `Uri`, quyền đọc cần thiết. |
| `Intent.ACTION_DIAL` | Hiển thị giao diện quay số. | URI dạng `tel:`; không tự gọi điện. |
| `Intent.ACTION_GET_CONTENT` | Cho người dùng chọn một mục nội dung. | MIME type hoặc bộ lọc nội dung. |
| `Intent.ACTION_OPEN_DOCUMENT` | Cho người dùng chọn tài liệu qua Storage Access Framework. | MIME type, tùy chọn loại tệp; có cơ chế quyền truy cập URI phù hợp. |

Không gộp nhầm `ACTION_DIAL` với `ACTION_CALL`: thao tác gọi trực tiếp có điều kiện quyền và hành vi khác. Tương tự, **GET_CONTENT** và **OPEN_DOCUMENT** khác nhau về mục đích và khả năng duy trì quyền truy cập; đối với tài liệu cần sử dụng lâu dài, hãy chọn Storage Access Framework phù hợp.

## 4. Android tìm ứng dụng đích qua intent-filter như thế nào?

Khi một Activity công khai muốn nhận implicit intent, ứng dụng khai báo **intent filter** trong manifest. Hệ thống xét action, data/MIME type và category để tìm component tương thích.

Ví dụ một Activity được thiết kế để nhận văn bản chia sẻ từ app khác:

```xml
<activity
    android:name=".ReceiveTextActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.SEND" />
        <category android:name="android.intent.category.DEFAULT" />
        <data android:mimeType="text/plain" />
    </intent-filter>
</activity>
```

Trong `ReceiveTextActivity`, vẫn phải kiểm tra intent thực tế:

```kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)

    val isTextShare =
        intent.action == Intent.ACTION_SEND &&
        intent.type == "text/plain"

    if (!isTextShare) {
        finish()
        return
    }

    val text = intent.getStringExtra(Intent.EXTRA_TEXT)
        ?.takeIf { it.length <= 10_000 }

    if (text == null) {
        finish()
        return
    }

    // Kiểm tra nội dung và hiển thị cho người dùng trước khi ghi lưu.
}
```

Mức `10_000` ký tự là giới hạn **minh họa** để buộc có kiểm tra kích thước, không phải ngưỡng của Android. Activity đã `exported="true"` phải coi dữ liệu từ bên ngoài là **không đáng tin cậy**, kiểm tra định dạng, giới hạn và quyền trước khi dùng. Intent filter giúp hệ thống định tuyến, **không phải cơ chế xác thực hoặc cấp quyền truy cập nghiệp vụ**.

### 4.1. Action, category và data cần khớp

- Khi gọi `startActivity()` với implicit intent, hệ thống chỉ xét các Activity đáp ứng điều kiện intent resolution; danh mục `DEFAULT` có vai trò đặc biệt đối với Activity cần khởi chạy theo cách này.
- MIME type phải phù hợp với khả năng xử lý; khai báo `text/plain` không có nghĩa app hiểu được mọi nội dung văn bản.
- URI với scheme/host/path cần khai báo tương ứng; nhầm dữ liệu `https://` với `content://` có thể khiến bộ lọc không khớp.
- Có nhiều Activity phù hợp không có nghĩa ứng dụng được chọn sẽ luôn là ứng dụng bạn dự đoán: người dùng và cài đặt mặc định ảnh hưởng kết quả.

### 4.2. Không có ứng dụng xử lý và package visibility

Một implicit intent có thể **không có handler**. Hãy chuẩn bị thông báo cho người dùng, tùy chọn khác hoặc luồng không phụ thuộc vào app ngoài. Có thể kiểm tra khả năng xử lý bằng `resolveActivity()`/`queryIntentActivities()`, nhưng từ Android 11 trở lên, **package visibility** có thể giới hạn danh sách ứng dụng mà chương trình truy vấn. Vì vậy:

- Đừng giả định danh sách truy vấn rỗng luôn đồng nghĩa `startActivity()` chắc chắn thất bại.
- Với các truy vấn ứng dụng cần thiết, xem xét khai báo `<queries>` đúng phạm vi và hạn chế của phiên bản Android.
- Dùng `try/catch ActivityNotFoundException` quanh luồng khởi chạy thích hợp để có đường xử lý lỗi thực tế.
- Không xin quyền truy vấn tất cả gói chỉ để thực hiện một intent chia sẻ phổ biến.

## 5. Trao đổi dữ liệu giữa các Activity bằng extras

`extras` là dữ liệu đính kèm Intent theo khóa, thường gồm số, chuỗi, Boolean, `Bundle`, `Parcelable`, các đối tượng/kiểu được hỗ trợ hoặc mảng có kích thước hợp lý.

### 5.1. Dùng khóa có tên rõ ràng và cùng kiểu

```kotlin
object DocumentContract {
    const val EXTRA_ID = "com.example.inventory.extra.ID"
    const val EXTRA_READ_ONLY = "com.example.inventory.extra.READ_ONLY"
}

val intent = Intent(this, DetailActivity::class.java).apply {
    putExtra(DocumentContract.EXTRA_ID, 1042L)
    putExtra(DocumentContract.EXTRA_READ_ONLY, true)
}
startActivity(intent)

// Tại Activity nhận:
val id = intent.getLongExtra(DocumentContract.EXTRA_ID, -1L)
val readOnly = intent.getBooleanExtra(
    DocumentContract.EXTRA_READ_ONLY,
    false
)
```

Ưu tiên **ID hoặc tham số nhỏ**, rồi đọc dữ liệu từ repository/database/API. Điều này giúp:

- Không chuyển cả danh sách lớn qua Android Binder.
- Giảm rủi ro dữ liệu bị cũ khi hai màn hình cùng thay đổi.
- Phục hồi đúng khi Activity được tạo lại hoặc khi tiến trình bị hệ điều hành chấm dứt.
- Có một **nguồn dữ liệu chính** thay vì các bản sao truyền tay qua nhiều màn hình.

### 5.2. Đối tượng có cấu trúc: Parcelable hay Serializable?

Trong Android, `Parcelable` được thiết kế cho việc truyền dữ liệu qua IPC/Bundle, thường phù hợp cho cấu trúc nhỏ. Kotlin có thể dùng `@Parcelize` với plugin `kotlin-parcelize`:

```kotlin
import android.os.Parcelable
import kotlinx.parcelize.Parcelize

@Parcelize
data class DocumentSummary(
    val id: Long,
    val title: String,
    val pendingSync: Boolean
) : Parcelable

val openDetail = Intent(this, DetailActivity::class.java).apply {
    putExtra("com.example.inventory.extra.SUMMARY",
        DocumentSummary(1042L, "Phiếu kho", true))
}
```

Ở Activity nhận, với Android 13 (API 33) trở lên, có overload lấy dữ liệu theo class:

```kotlin
val summary: DocumentSummary? =
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        intent.getParcelableExtra(
            "com.example.inventory.extra.SUMMARY",
            DocumentSummary::class.java
        )
    } else {
        @Suppress("DEPRECATION")
        intent.getParcelableExtra(
            "com.example.inventory.extra.SUMMARY"
        )
    }
```

Các đoạn mã giả định ứng dụng đã nhập những lớp Android cần thiết và cấu hình plugin Parcelize. Khi dùng AndroidX, có thể chọn các API tương thích theo version đang dùng. `Serializable` đôi khi có ích cho mô hình dữ liệu đơn giản nhưng không nên mặc định dùng cho payload lớn hay nội dung từ nguồn không tin cậy. Dù dùng Parcelable, **vẫn phải xác thực cấu trúc, quyền truy cập và dữ liệu nghiệp vụ**.

### 5.3. Giới hạn kích thước Intent

Extras được truyền qua cơ chế giao tiếp của Android có giới hạn kích thước giao dịch; gửi bitmap, PDF, danh sách dài hoặc đối tượng lớn có thể gây `TransactionTooLargeException` hoặc lỗi vòng đời không mong muốn. Không có một ngưỡng “an toàn tuyệt đối” áp dụng cho mọi giao dịch vì bộ đệm IPC được dùng chung và phụ thuộc ngữ cảnh.

**Không nên làm:**

```kotlin
// Ví dụ phản mẫu: không gửi mảng bytes lớn trong extras.
intent.putExtra("pdfBytes", hugePdfBytes)
```

**Nên làm:** lưu file vào vùng thích hợp, chuyển `content:// URI` kèm quyền đọc có giới hạn; hoặc chỉ truyền ID và để component nhận tải dữ liệu từ repository.

## 6. Nhận dữ liệu kết quả bằng Activity Result API

Một màn hình thường cần **mở màn hình khác và nhận kết quả**, ví dụ: “Mở chỉnh sửa phiếu → người dùng bấm Lưu → cập nhật màn hình danh sách”. AndroidX **Activity Result API** là cách tiếp cận được khuyến nghị thay cho luồng `startActivityForResult()/onActivityResult()` cũ.

### 6.1. Activity gọi màn hình chỉnh sửa

```kotlin
class DocumentListActivity : AppCompatActivity() {
    private val editLauncher =
        registerForActivityResult(
            ActivityResultContracts.StartActivityForResult()
        ) { result ->
            if (result.resultCode == Activity.RESULT_OK) {
                val updatedId = result.data?.getLongExtra(
                    "com.example.inventory.extra.UPDATED_ID", -1L
                ) ?: -1L
                if (updatedId > 0L) {
                    // Tải lại dữ liệu từ repository theo updatedId.
                    refreshDocument(updatedId)
                }
            }
        }

    private fun openEditor(documentId: Long) {
        val request = Intent(this, EditDocumentActivity::class.java)
            .putExtra("com.example.inventory.extra.ID", documentId)
        editLauncher.launch(request)
    }

    private fun refreshDocument(id: Long) {
        // Ví dụ: gọi view model/repository để lấy trạng thái mới.
    }
}
```

Ở Activity chỉnh sửa:

```kotlin
// Chỉ gọi sau khi repository đã xác nhận ghi dữ liệu thành công.
val resultData = Intent().putExtra(
    "com.example.inventory.extra.UPDATED_ID",
    savedDocumentId
)
setResult(Activity.RESULT_OK, resultData)
finish()

// Nếu người dùng hủy: setResult(Activity.RESULT_CANCELED); finish()
```

Code trên minh họa luồng kết quả; `openEditor()` cần được gọi từ thao tác UI thực tế, còn `setResult(...)` phải được đặt trong phương thức của Activity chỉnh sửa và sau bước lưu thành công. Màn hình gọi **không tự có dữ liệu mới** khi nhận `RESULT_OK`; nó cần cập nhật hoặc tải lại trạng thái chính.

### 6.2. Vì sao dùng Activity Result API?

- Có API đăng ký callback gắn với `LifecycleOwner` phù hợp.
- Contract diễn tả rõ loại đầu vào/đầu ra: ví dụ khởi chạy Activity, chọn ảnh, yêu cầu quyền.
- Giảm phụ thuộc vào mã `requestCode` và xử lý tập trung trong `onActivityResult()`.
- Hỗ trợ các luồng hệ thống như chọn ảnh hoặc tài liệu qua contract tương ứng.

Tuy nhiên, **callback không thay cho việc lưu trạng thái bền vững**. Nếu Activity bị tạo lại, cần đăng ký launcher theo cách ổn định trong vòng đời, dùng `SavedStateHandle`/`onSaveInstanceState` cho UI state thích hợp và repository cho dữ liệu nghiệp vụ. Khi đồng thời có nhiều launcher, giữ thứ tự đăng ký và contract ổn định theo hướng dẫn AndroidX.

### 6.3. Những kết quả không nên tin tuyệt đối

- `RESULT_OK` từ một Activity **của app khác** chỉ phản ánh kết quả do app ấy báo; không tự xác thực nội dung.
- Dữ liệu Intent trả về có thể thiếu hoặc có định dạng khác kỳ vọng; phải kiểm tra null/type/URI.
- Người dùng có thể hủy, quay lại hoặc hệ điều hành ngắt luồng.
- Có thể không cần nhận cả payload: nếu dữ liệu được lưu trong repository, chỉ trả ID và tải lại.

## 7. Chia sẻ file an toàn bằng content URI và FileProvider

Đối với ảnh, biên bản PDF hoặc file xuất từ ứng dụng, **không chuyển đường dẫn file riêng tư dạng `file://`** cho ứng dụng ngoài. Hãy cung cấp **`content:// URI`** thông qua `ContentProvider`, thường là AndroidX `FileProvider`, kèm quyền đọc tạm thời.

### 7.1. Cấu hình FileProvider

Ví dụ một phần `AndroidManifest.xml`:

```xml
<application ...>
    <provider
        android:name="androidx.core.content.FileProvider"
        android:authorities="${applicationId}.fileprovider"
        android:exported="false"
        android:grantUriPermissions="true">
        <meta-data
            android:name="android.support.FILE_PROVIDER_PATHS"
            android:resource="@xml/share_paths" />
    </provider>
</application>
```

Tạo tệp resource `res/xml/share_paths.xml` theo phạm vi thư mục ứng dụng **được phép chia sẻ**:

```xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <!-- Chỉ các file trong filesDir/exports/ được chia sẻ qua provider này. -->
    <files-path name="exports" path="exports/" />
</paths>
```

`android:authorities` phải khớp với authority dùng khi tạo URI, đồng thời phải duy nhất trong các ứng dụng được cài trên thiết bị. Dùng placeholder `${applicationId}` giúp authority thích ứng với variant có `applicationIdSuffix`. Không cấu hình đường dẫn mở rộng không cần thiết như toàn bộ thư mục gốc chỉ vì tiện thử nghiệm.

### 7.2. Chia sẻ PDF qua Sharesheet

```kotlin
import android.content.ClipData
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

// File đã được tạo trước đó trong filesDir/exports/.
val pdfFile = File(filesDir, "exports/report.pdf")
if (pdfFile.isFile) {
    val contentUri = FileProvider.getUriForFile(
        this,
        "${packageName}.fileprovider",
        pdfFile
    )

    val send = Intent(Intent.ACTION_SEND).apply {
        type = "application/pdf"
        putExtra(Intent.EXTRA_STREAM, contentUri)
        clipData = ClipData.newUri(
            contentResolver, "report.pdf", contentUri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    startActivity(Intent.createChooser(send, "Chia sẻ báo cáo"))
}
```

Đây là ví dụ cho app dùng đúng cấu hình FileProvider ở trên; các thao tác tạo file, bắt lỗi `getUriForFile()`, tìm ứng dụng chia sẻ, giới hạn dung lượng và bảo vệ nội dung cần được bổ sung theo sản phẩm. `FLAG_GRANT_READ_URI_PERMISSION` cấp quyền đọc URI theo phạm vi và vòng đời được Android quản lý; nó không đồng nghĩa ứng dụng nhận được quyền xem mọi file khác.

**Không đưa dữ liệu nhạy cảm vào file chia sẻ nếu người dùng chưa có quyền và chưa chủ động chọn thao tác chia sẻ.** Sau khi người dùng xuất file cho app ngoài, ứng dụng nguồn không kiểm soát cách bên nhận lưu, tải lên hoặc chuyển tiếp bản sao.

### 7.3. Chọn file từ thiết bị và quyền duy trì

Khi người dùng cần **chọn tài liệu** từ nơi lưu trữ do hệ thống cung cấp, nên cân nhắc **Storage Access Framework**:

- Chọn một file để sử dụng tức thời: contract hỗ trợ `GetContent` hoặc hành động phù hợp.
- Chọn tài liệu để tiếp tục đọc trong các phiên sau: `OpenDocument` và **persistable URI permission** khi nguồn URI và API cho phép.
- Không giả định URI sau chọn chính là đường dẫn ổ đĩa thật hoặc có thể truy cập mãi mãi.

Ví dụ với AndroidX Activity Result Contract:

```kotlin
private val openPdf =
    registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            try {
                contentResolver.takePersistableUriPermission(
                    uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION
                )
            } catch (e: SecurityException) {
                // Một số provider/luồng không cấp quyền persistable như kỳ vọng.
            }

            // Lưu uri.toString() nếu nghiệp vụ cần sử dụng lại.
            // Khi dùng lại, vẫn phải xử lý file đã bị xóa hoặc quyền bị thu hồi.
        }
    }

private fun choosePdf() {
    openPdf.launch(arrayOf("application/pdf"))
}
```

Các phương thức trên nằm trong Activity/Fragment có đăng ký launcher đúng vòng đời. Việc giữ URI không đồng nghĩa file luôn tồn tại; ứng dụng phải xử lý tài liệu bị xóa, quyền bị thu hồi và lỗi đọc stream. Khi chọn file qua Photo Picker hoặc contract khác, chính sách cấp quyền có thể khác; phải theo hợp đồng API đang dùng.

## 8. Deep link và App Links: một ứng dụng có thể được mở từ URL

Một **deep link** cho phép một đường dẫn điều hướng vào màn hình hoặc nội dung trong ứng dụng. Android hỗ trợ khai báo intent filter cho URI. Nếu cần liên kết web đáng tin cậy trỏ về app, **Android App Links** hỗ trợ xác minh quan hệ giữa website và ứng dụng.

Ví dụ khai báo một Activity xử lý liên kết web:

```xml
<activity
    android:name=".WebLinkActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="inventory.example.com" />
    </intent-filter>
</activity>
```

`inventory.example.com` là **domain minh họa**. Để App Links được xác minh thực sự, domain phải được đội sở hữu và cấu hình tệp Digital Asset Links (`assetlinks.json`) hợp lệ trên máy chủ, phù hợp package name và chữ ký của app. Chỉ thêm `android:autoVerify="true"` vào manifest **không bảo đảm hệ thống sẽ mở link bằng ứng dụng**.

Ở Activity nhận cần phân tích URI, xác định đường dẫn được cho phép và kiểm tra quyền người dùng:

```kotlin
val uri: Uri? = intent?.data
val validHost =
    uri?.scheme == "https" && uri.host == "inventory.example.com"

if (!validHost) {
    finish()
    return
}

val segments = uri.pathSegments
val documentId =
    if (segments.size == 2 && segments[0] == "documents") {
        segments[1].toLongOrNull()
    } else null

if (documentId == null || documentId <= 0L) {
    finish()
    return
}

// Yêu cầu đăng nhập/quyền xem phiếu từ lớp nghiệp vụ trước khi hiển thị.
```

Ví dụ giả định URL dạng `https://inventory.example.com/documents/1042`. **Deep link không chứng minh người dùng có quyền mở một phiếu.** Phải xác thực phiên và kiểm tra quyền với repository/máy chủ; không tin ID hoặc tham số URL chỉ vì link đến từ một app đã biết.

Khi người dùng chưa đăng nhập, có thể dẫn đến màn hình đăng nhập và lưu lại **đích điều hướng đã được kiểm tra** để tiếp tục sau khi xác thực. Nếu một link nhận từ ứng dụng ngoài được gửi tiếp vào component nội bộ, tránh chuyển tiếp nguyên vẹn Intent chưa được kiểm tra.

## 9. Bảo mật Intent và ranh giới tin cậy

### 9.1. Mối nguy thường gặp

| Rủi ro | Ví dụ | Cách giảm rủi ro |
| --- | --- | --- |
| **Component exported ngoài ý muốn** | Activity nội bộ cho phép app khác mở màn hình thao tác đặc quyền. | Đặt `exported=false` cho component chỉ dùng nội bộ; kiểm tra manifest cuối sau khi merge. |
| **Tin extras từ bên ngoài** | Một app khác gửi ID phiếu hoặc tham số cho phép thay đổi dữ liệu. | Kiểm tra dữ liệu, xác thực phiên, kiểm tra quyền trên thực thể và không tin cờ `isAdmin`. |
| **Lộ dữ liệu khi dùng implicit intent** | Gửi báo cáo có thông tin khách hàng cho app đích không mong muốn. | Chỉ chia sẻ theo hành động chủ động, xem nội dung trước khi gửi, giới hạn dữ liệu. |
| **Lộ quyền URI** | Cấp quyền đọc cả thư mục nội bộ hoặc gửi URI cho bên không cần. | FileProvider giới hạn đường dẫn, chỉ cấp quyền cần thiết và kiểm tra nội dung. |
| **Intent redirection** | Nhận một Intent lồng nhau từ app ngoài rồi khởi chạy ngay với quyền của app mình. | Kiểm tra và dựng lại Intent từ dữ liệu đã xác minh; không chuyển tiếp component/flags/URI tùy ý. |
| **Payload quá lớn** | Truyền ảnh/PDF qua extras làm vượt bộ đệm IPC. | Gửi URI hoặc ID; giới hạn kích thước và định dạng dữ liệu. |
| **Nhầm quyền hệ thống và quyền nghiệp vụ** | App có quyền camera nên tưởng được truy cập dữ liệu của mọi tài khoản. | Kiểm tra quyền Android và phân quyền nghiệp vụ như hai lớp riêng. |

### 9.2. Intent có phải là kênh riêng tư?

**Không nên coi extras của Intent là nơi lưu bí mật.** Trong app nội bộ, Intent có thể đi qua vòng đời và hệ thống debug; ở ranh giới liên ứng dụng, bên nhận có thể đọc dữ liệu được cấp. Không đưa access token, mật khẩu, private key hoặc thông tin cá nhân không cần thiết vào intent.

Nếu phải truyền tham chiếu đến một thao tác nhạy cảm, dùng ID vô hại và thực hiện kiểm tra quyền tại component nhận. Việc một component có thể được khởi chạy **không chứng minh** caller có quyền với thực thể được yêu cầu.

### 9.3. PendingIntent: lưu ý khi hệ thống/app khác sẽ kích hoạt hành động

`PendingIntent` là một **token** cho phép hệ thống hoặc ứng dụng khác thực hiện một Intent thay mặt app tạo token vào thời điểm sau, ví dụ chạm thông báo. Đây không phải Intent thông thường:

- Ưu tiên **explicit intent** nhắm tới component đã biết.
- Chọn `FLAG_IMMUTABLE` khi nội dung PendingIntent không cần bên nhận sửa; chỉ dùng `FLAG_MUTABLE` khi chức năng thực sự cần và đáp ứng yêu cầu nền tảng.
- Kết hợp cờ cập nhật như `FLAG_UPDATE_CURRENT` theo ý nghĩa mong muốn; không tái sử dụng token cho hai thao tác nhạy cảm khác nhau mà thiếu phân biệt.
- Không gửi dữ liệu bí mật hoặc cấp quyền quá rộng chỉ vì PendingIntent được kích hoạt từ thông báo.

Ví dụ mở màn hình xem phiếu khi người dùng chạm notification:

```kotlin
val destination = Intent(this, DetailActivity::class.java)
    .putExtra(DetailActivity.EXTRA_DOCUMENT_ID, documentId)

val pending = PendingIntent.getActivity(
    this,
    documentId.toInt(),  // Ví dụ requestCode: phải bảo đảm tính duy nhất phù hợp.
    destination,
    PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
)
```

Đoạn code giả định `documentId` đã được kiểm tra và lớp đã nhập `PendingIntent`. Trong ứng dụng thực tế phải thiết kế requestCode/Intent identity hợp lý (không mặc định `Long.toInt()` là duy nhất cho mọi ID), đồng thời kiểm tra trạng thái đăng nhập khi mở phiếu. Với notification tạo back stack phức tạp hoặc deep link, cần dùng cách dựng điều hướng phù hợp với kiến trúc ứng dụng.

## 10. Intent với vòng đời, quyền và dữ liệu offline

Intent giúp khởi chạy component, nhưng **không đảm bảo component sống mãi**. Khi ứng dụng chuyển nền, Android có thể chấm dứt tiến trình để thu hồi tài nguyên. Nếu mọi dữ liệu chỉ tồn tại trong extras hoặc biến của Activity, quá trình đồng bộ hoặc chỉnh sửa có thể mất trạng thái quan trọng.

### 10.1. Phân loại dữ liệu theo thời gian cần tồn tại

| Loại dữ liệu | Cách xử lý phù hợp |
| --- | --- |
| Tham số điều hướng nhỏ | Intent extras: ID phiếu, chế độ hiển thị, lựa chọn tạm. |
| Trạng thái UI tạm thời | `savedInstanceState`, `SavedStateHandle` khi thích hợp, kết hợp với trạng thái từ view model. |
| Dữ liệu nghiệp vụ phải còn sau khi app bị đóng | Cơ sở dữ liệu, file hoặc repository được thiết kế lưu bền vững. |
| File lớn cần app khác đọc | `content:// URI` và quyền truy cập tạm thời hoặc cơ chế lựa chọn tài liệu thích hợp. |
| Công việc đồng bộ cần chạy khi điều kiện cho phép | Thiết kế hàng đợi bền vững và cơ chế background work phù hợp với giới hạn Android. |

**Ví dụ:** nhân viên kiểm kê tạo một phiếu khi không có mạng, bấm Lưu rồi mở màn hình chi tiết. Intent chỉ cần mang `documentId`. Repository lấy phiếu đã được ghi cục bộ và hiển thị “Đã lưu trên thiết bị · Chờ đồng bộ”. Khi mạng trở lại, bộ đồng bộ gửi dữ liệu từ hàng đợi bền vững; Intent không phải bộ lập lịch tác vụ và không bảo đảm lịch chạy nền chính xác.

### 10.2. Phân biệt quyền gọi component với quyền truy cập tài nguyên

- Gọi **camera trực tiếp bằng SDK** có thể cần quyền theo API/phiên bản Android; mở một ứng dụng camera khác bằng Intent có hợp đồng và quyền riêng. Không suy rằng mọi luồng mở camera phải xin một loại quyền giống nhau.
- Đọc **content URI** do app khác cấp phải tuân theo quyền mà provider và người dùng cho phép. Không tự chuyển URI thành đường dẫn file hệ thống.
- Khi mở màn hình từ deep link, kiểm tra đăng nhập/phân quyền dù Intent filter và App Links đã khớp.
- Tác vụ nền phải tuân thủ giới hạn hệ điều hành; không coi `startService()` là giải pháp chung để chạy liên tục, nhất là trên các phiên bản Android hiện đại.

### 10.3. Giao tiếp với Service và BroadcastReceiver

Intent còn có thể được dùng với `startService()`, `bindService()` hoặc `sendBroadcast()` trong ngữ cảnh phù hợp. Tuy nhiên:

- Các phiên bản Android hiện đại có **giới hạn thực thi nền**; không nên khởi chạy Service thông thường từ nền nếu điều kiện nền tảng không cho phép.
- **Foreground service** có điều kiện sử dụng, permission và loại dịch vụ được kiểm soát; không phải cách né mọi giới hạn nền.
- Đối với việc trì hoãn/sắp lịch đồng bộ bền vững, xem xét **WorkManager** khi phù hợp.
- BroadcastReceiver đăng ký trong manifest hoặc lúc runtime có ràng buộc và giới hạn riêng. Không phát broadcast chứa thông tin nhạy cảm theo cách các app không mong muốn có thể nhận.

Mục đích của bài là chọn và truyền Intent chính xác; chi tiết kiến trúc service/background work cần học và kiểm thử theo API được dự án hỗ trợ.

## 11. Tình huống xuyên suốt: ứng dụng kiểm kê kho

Một ứng dụng Android cho nhân viên kho có bốn thao tác: chọn phiếu, chỉnh sửa, chia sẻ bản PDF và mở phiếu từ liên kết trong email. Đội yêu cầu làm việc ngoại tuyến và lưu trạng thái khi người dùng rời màn hình.

| Bước | Chọn API/Intent | Dữ liệu truyền | Điều kiện và phản hồi |
| --- | --- | --- | --- |
| Chọn một phiếu từ danh sách | Explicit Intent → `DetailActivity` | ID phiếu dạng `Long`. | Tải dữ liệu từ repository; xử lý ID không hợp lệ. |
| Chỉnh sửa và bấm Lưu | Activity Result API → `EditDocumentActivity` | ID khi mở; ID vừa cập nhật khi trả kết quả. | Chỉ trả `RESULT_OK` sau khi ghi thành công; màn hình trước tải lại dữ liệu. |
| Chia sẻ phiếu PDF | Implicit `ACTION_SEND` và Sharesheet | MIME `application/pdf`, `content:// URI`. | FileProvider cấp quyền đọc đúng phạm vi; người dùng chọn app đích. |
| Mở link từ email | `ACTION_VIEW` tới Activity nhận link đã khai báo filter. | URI có đường dẫn chứa ID phiếu. | Kiểm tra scheme/host, phiên đăng nhập, quyền xem phiếu; App Links cần xác minh website. |
| Mất mạng trong lúc sửa | Ghi repository; Intent chỉ điều hướng. | ID và trạng thái hiển thị. | Giữ phiếu trong DB, hiển thị chờ đồng bộ; WorkManager nếu phù hợp. |

### 11.1. Tách các lớp trách nhiệm

```mermaid
flowchart LR
    A["Danh sách"] -->|Explicit Intent + ID| B["Màn hình chi tiết"]
    B -->|Activity Result| C["Màn hình chỉnh sửa"]
    C -->|Ghi dữ liệu| D["Repository / DB offline"]
    D -->|Trạng thái hiện tại| B
    B -->|ACTION_SEND + content URI| E["Ứng dụng nhận chia sẻ"]
    F["Link đã được xác minh"] -->|ACTION_VIEW| G["Kiểm tra đăng nhập / quyền"]
    G --> B
    D -->|Hàng đợi bền vững| H["Bộ đồng bộ khi hệ thống cho phép"]
```

Mỗi đường truyền có nhiệm vụ riêng:

- **Intent:** đưa người dùng đến đúng component hoặc yêu cầu app ngoài thực hiện một hành động.
- **Extras:** mang tham số nhỏ và kết quả nhỏ.
- **Repository/database:** giữ dữ liệu thật, đủ bền để khôi phục.
- **FileProvider/content URI:** chia sẻ file an toàn theo quyền có giới hạn.
- **Lớp phân quyền:** kiểm tra người dùng được phép xem/sửa/chia sẻ nội dung.
- **Bộ đồng bộ:** xử lý dữ liệu ngoại tuyến theo giới hạn của Android.

Nhờ phân tách này, một deep link được mở sau khi người dùng đăng nhập lại vẫn có thể lấy đúng phiếu từ nguồn dữ liệu chính; bản PDF chia sẻ không cần truyền cả file qua extras; và Activity được tạo lại không làm mất nội dung đã ghi.

## 12. Kiểm thử và tìm lỗi liên quan đến Intent

### 12.1. Ma trận tình huống nên kiểm thử

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Intent nội bộ thiếu ID hoặc ID sai kiểu/giá trị. | Không crash, từ chối điều hướng hoặc hiển thị lỗi rõ ràng. |
| Mở cùng một phiếu nhiều lần rồi quay lại. | Back stack và trạng thái màn hình hợp lý, không tạo giao dịch trùng. |
| Người dùng hủy màn hình chỉnh sửa. | Trả `RESULT_CANCELED`; không hiện thông báo đã lưu thành công. |
| Màn hình chỉnh sửa lưu thất bại. | Không trả `RESULT_OK` sai sự thật; giữ dữ liệu để thử lại. |
| Không có ứng dụng xử lý action ngầm định. | Không crash; có phản hồi và phương án khác khi thích hợp. |
| Chia sẻ PDF, sau đó chọn app ngoài. | App đích mở được đúng file; không truy cập được file không được cấp. |
| Mở deep link từ app ngoài với ID phiếu không thuộc tài khoản. | Bị chặn bởi kiểm tra phân quyền, không rò rỉ dữ liệu. |
| Mất mạng giữa lúc lưu và mở chi tiết. | Thấy phiếu cục bộ và trạng thái chờ đồng bộ, không nhầm đã gửi máy chủ. |
| Xoay màn hình, chuyển nền, hủy tiến trình và mở lại. | Khôi phục điều hướng/trạng thái theo thiết kế; không phụ thuộc dữ liệu chỉ có ở RAM. |
| Android 11+ với ứng dụng nhận bị giới hạn package visibility. | Luồng xử lý không suy sai từ truy vấn danh sách ứng dụng; có xử lý lỗi khởi chạy. |
| Android target API 31+ có Activity khai báo intent filter. | Manifest ghi `android:exported` rõ ràng; app build/cài được theo yêu cầu hệ thống. |

### 12.2. Dùng ADB để kiểm tra intent filter

Khi đã cài bản thử nghiệm Android và có thiết bị/emulator, có thể dùng Android Debug Bridge để gửi intent kiểm thử. Ví dụ minh họa:

```bash
adb shell am start \
  -a android.intent.action.VIEW \
  -d "https://inventory.example.com/documents/1042"
```

Lệnh có thể mở browser hoặc ứng dụng theo trạng thái App Links/default handler thực tế; **không chứng minh App Links đã được xác minh** chỉ bằng việc Activity có phản hồi. Có thể dùng công cụ kiểm tra trạng thái domain verification và cài đặt mở link của hệ thống theo bản Android đang thử.

Đối với exported Activity nhận text, cũng có thể gửi một `ACTION_SEND` với MIME type và extra theo các tùy chọn ADB hỗ trợ. Để xác minh an toàn, cần thử input thiếu, URI sai, dữ liệu dài và hành vi khi app không có quyền.

### 12.3. Checklist chẩn đoán khi Intent không hoạt động

1. Component đích có tồn tại và được khai báo đúng trong manifest cuối cùng không?
2. Với explicit Intent: tên lớp/package, trạng thái `exported` và permission có cho phép caller này không?
3. Với implicit Intent: action, category, scheme, host/path và MIME type có khớp filter không?
4. Có ứng dụng xử lý không? Có bị ảnh hưởng bởi package visibility hoặc thiết lập mặc định của người dùng không?
5. Payload `extras` có đúng key và kiểu dữ liệu; dữ liệu quá lớn hay null không?
6. Với file: URI có dạng `content://`, authority và đường dẫn FileProvider có khớp, quyền đọc được cấp thích hợp chưa?
7. Với deep link: domain có được xác minh, URL được kiểm tra, người dùng đã đăng nhập và đủ quyền chưa?
8. Với kết quả Activity: launcher/callback đã đăng ký đúng vòng đời, có hủy hoặc tạo lại Activity giữa chừng không?
9. Nếu lỗi chỉ xuất hiện ở release: manifest sau merge, shrinker, signing, backend và library có khác debug không?

## 13. Bài tập áp dụng

**Đề bài:** Xây dựng luồng cho một ứng dụng Android ghi nhận việc giao hàng. Người giao hàng có thể xem danh sách, mở chi tiết đơn, cập nhật trạng thái “Đã giao”, đính kèm ảnh và chia sẻ biên nhận PDF. Khi mất mạng, thông tin phải được lưu trên thiết bị và đồng bộ lại sau đó. Một đối tác có thể gửi liên kết `https://delivery.example.com/orders/123` để người dùng mở đơn nếu đã đăng nhập.

Hãy thực hiện:

1. Chọn **explicit** hoặc **implicit intent** cho từng thao tác: mở chi tiết, mở màn hình chỉnh sửa, chia sẻ PDF, mở liên kết.
2. Viết hợp đồng `extras` gồm key, kiểu và ý nghĩa cho việc mở chi tiết; giải thích vì sao không gửi toàn bộ ảnh qua Intent.
3. Vẽ luồng Activity Result API khi người dùng lưu thành công, hủy hoặc ghi thất bại; xác định thời điểm được trả `RESULT_OK`.
4. Nêu cấu hình tối thiểu của FileProvider để chia sẻ file PDF trong thư mục xuất đã giới hạn.
5. Mô tả ít nhất năm kịch bản kiểm thử, trong đó phải có mất mạng, app ngoài không hỗ trợ ACTION_SEND, deep link tới đơn không có quyền, và tạo lại Activity.
6. Giải thích cách giải quyết tình huống hệ điều hành dừng app trước khi hoàn tất đồng bộ.

### Gợi ý tự đối chiếu

- Mở màn hình nội bộ nên dùng **explicit intent** và truyền **ID đơn**. Dữ liệu đơn hàng và ảnh lưu trong repository/file, không dựa vào extras để bảo tồn nghiệp vụ.
- Màn hình chỉnh sửa dùng **Activity Result API**; chỉ trả `RESULT_OK` khi thao tác ghi đã thành công theo hợp đồng nghiệp vụ. Nếu chỉ ghi trên máy trong lúc offline thì kết quả phải thể hiện rõ mức **đã lưu cục bộ**, tránh hiểu là đã đồng bộ.
- Chia sẻ PDF dùng `ACTION_SEND` với MIME `application/pdf`, `content URI` và quyền đọc tạm thời; để người dùng chủ động chọn app nhận.
- Deep link phải kiểm tra URL, trạng thái đăng nhập và quyền truy cập đơn; khai báo intent filter không tự tạo lớp bảo mật.
- Đồng bộ cần hàng đợi bền vững và cơ chế chạy phù hợp với giới hạn Android. Khi app mở lại, lấy trạng thái từ database và tiếp tục theo quy tắc gửi lại an toàn.

## 14. Checklist trước khi sử dụng Intent trong dự án Android

- [ ] Đã xác định component hoặc hành động cần thực hiện; chọn explicit/implicit intent theo ranh giới ứng dụng.
- [ ] Màn hình nội bộ chỉ truyền ID và tham số gọn nhẹ, không chuyển dữ liệu lớn trong extras.
- [ ] Mọi dữ liệu nhận từ app bên ngoài đều được kiểm tra kiểu, kích thước, quyền và mục đích.
- [ ] Activity Result API được dùng cho các luồng cần nhận kết quả, xử lý thành công/hủy/lỗi riêng.
- [ ] Manifest khai báo component và `android:exported` theo ý định, đặc biệt với intent filter.
- [ ] Implicit Intent có cách xử lý khi không có ứng dụng phù hợp và khi người dùng chọn handler khác.
- [ ] Chia sẻ file dùng content URI/nguồn cấp quyền phù hợp, giới hạn thư mục FileProvider và quyền đọc.
- [ ] Deep link/App Links được cấu hình đúng, có xác minh domain khi cần và kiểm tra quyền trước khi hiển thị dữ liệu.
- [ ] Không truyền token, mật khẩu hoặc dữ liệu bí mật không cần thiết trong Intent.
- [ ] Dữ liệu offline được lưu bền vững; tác vụ nền tuân thủ giới hạn Android và không dựa vào Activity còn sống.
- [ ] Đã kiểm thử trên thiết bị/phiên bản Android mục tiêu, kiểm thử debug và release với các luồng quan trọng.

**Ghi nhớ:** **Explicit Intent** nói rõ *ai* sẽ nhận yêu cầu; **Implicit Intent** mô tả *việc gì* cần làm để hệ thống tìm nơi xử lý; **extras, URI và Activity Result API** giúp truyền tham số/kết quả phù hợp. Thiết kế Intent tốt luôn đi cùng **phân quyền, vòng đời, dữ liệu bền vững và kiểm thử thực tế**, đặc biệt trong ứng dụng Android cần hoạt động ngoại tuyến hoặc liên kết với ứng dụng khác.
