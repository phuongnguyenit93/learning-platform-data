# Giải thích sandbox và định danh của ứng dụng Android

## Mục tiêu học tập

Khi xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, lập trình viên cần hiểu **ứng dụng nào đang chạy**, **dữ liệu thuộc về ứng dụng nào** và **đâu là ranh giới mà Android dùng để ngăn ứng dụng này truy cập tài nguyên của ứng dụng khác**. Hai khái niệm nền tảng là **application sandbox** (môi trường cách ly của ứng dụng) và **application identity** (định danh ứng dụng).

Sau bài học, bạn có thể:

- Giải thích vì sao hai ứng dụng thông thường không thể tự ý đọc tệp nội bộ hoặc cơ sở dữ liệu của nhau.
- Phân biệt **applicationId**, **namespace**, **UID Linux**, nhãn hiển thị và chứng chỉ ký ứng dụng.
- Mô tả điều gì xảy ra với định danh và dữ liệu khi cài đặt, cập nhật, gỡ cài đặt hoặc cài hai biến thể của cùng một dự án.
- Chọn cách lưu dữ liệu, cấp quyền và giao tiếp giữa ứng dụng phù hợp với mô hình bảo mật Android.
- Kiểm tra thực tế sandbox trên thiết bị hoặc trình giả lập bằng một số lệnh ADB.

## 1. Sandbox là gì? Định danh ứng dụng là gì?

**Sandbox** là tập hợp ranh giới bảo mật mà hệ điều hành tạo ra để một ứng dụng thông thường chỉ được sử dụng dữ liệu và tài nguyên mà nó có quyền truy cập. Theo mặc định, Android chạy mỗi ứng dụng dưới một **UID (User ID) Linux** riêng và cấp các vùng dữ liệu riêng. Nhân Linux kiểm tra quyền dựa trên danh tính tiến trình, quyền trên tệp và các quy tắc bảo mật khác; Android còn dùng **SELinux** để thực thi chính sách truy cập bắt buộc.

**Định danh ứng dụng** trả lời câu hỏi: hệ điều hành đang quản lý gói ứng dụng nào? Trong dự án Android hiện đại, **applicationId** là chuỗi định danh ổn định, ví dụ **com.example.privatejournal**. Khi cài đặt, Package Manager dùng định danh gói để quản lý ứng dụng và gán UID thích hợp; Android cũng dùng thông tin chữ ký để kiểm tra việc cập nhật ứng dụng.

Cần phân biệt ba tầng:

1. **Định danh gói:** **applicationId** giúp nhận biết ứng dụng được cài đặt.
2. **Định danh thực thi:** UID và ngữ cảnh bảo mật của tiến trình giúp hệ điều hành thực thi cách ly.
3. **Quyền truy cập được cấp:** permission, thành phần được xuất ra ngoài, URI grant và các cơ chế IPC quyết định ứng dụng có thể truy cập thêm tài nguyên nào.

Ví dụ: ứng dụng Nhật ký A lưu bản nháp trong thư mục nội bộ. Ứng dụng Thời tiết B có tên hiển thị giống A hoặc được viết bằng cùng ngôn ngữ Kotlin vẫn **không tự động** có quyền đọc bản nháp. Nếu A chủ động chia sẻ một bản nháp qua **FileProvider**, B có thể được cấp quyền đọc **đúng tài liệu đã chia sẻ** mà không được truy cập toàn bộ thư mục riêng của A.

~~~mermaid
flowchart TB
    PM["Package Manager<br/>applicationId, chữ ký, người dùng"]
    PM --> A["Ứng dụng A<br/>UID A, tiến trình A"]
    PM --> B["Ứng dụng B<br/>UID B, tiến trình B"]
    A --> AD["Dữ liệu riêng A<br/>files, Room, DataStore"]
    B --> BD["Dữ liệu riêng B"]
    A -- "IPC / content:// URI<br/>được cho phép" --> B
    K["Linux permissions + SELinux<br/>thực thi ranh giới"] -.-> A
    K -.-> B
~~~

**Điểm mấu chốt:** có cùng lập trình viên, giao diện hay tên ứng dụng không đồng nghĩa với có cùng sandbox.

## 2. Android thực thi cách ly bằng những lớp nào?

### 2.1. Linux UID và quyền truy cập tệp

Trên thiết bị thông thường, khi một ứng dụng mới được cài đặt, Android gán cho ứng dụng một UID trong phạm vi người dùng thiết bị tương ứng. Tiến trình ứng dụng hoạt động với quyền của UID đó. Các thư mục dữ liệu nội bộ được đặt quyền để UID khác không thể tùy ý đọc hoặc sửa.

Giả sử:

- A: **com.example.notes** có UID giả định **u0_a123**.
- B: **com.example.weather** có UID giả định **u0_a124**.
- A lưu dữ liệu trong thư mục riêng thông qua **Context.filesDir**.

B không thể đọc dữ liệu riêng của A chỉ bằng cách biết tên tệp hoặc đoán đường dẫn. UID minh họa ở trên chỉ là ví dụ; UID thực tế do Android cấp, có thể khác theo thiết bị, người dùng và lần cài đặt.

Không nên cố định đường dẫn kiểu **/data/user/0/com.example.notes/** trong mã nguồn. Hãy dùng các API như **filesDir**, **cacheDir**, **getDatabasePath()** và **getExternalFilesDir()** để hệ thống chọn đúng vị trí lưu trữ.

### 2.2. Ranh giới tiến trình, SELinux và dịch vụ hệ thống

Các ứng dụng thông thường chạy trong tiến trình riêng. Không gian địa chỉ bộ nhớ giữa các tiến trình không được tự động chia sẻ. Chính sách **SELinux** bổ sung những giới hạn truy cập bắt buộc ngay cả khi chỉ xét quyền tệp là chưa đủ. Hệ thống còn áp dụng các cơ chế hạn chế lời gọi hệ thống và quyền truy cập tài nguyên theo phiên bản Android.

Khi cần camera, vị trí, danh bạ hoặc một dịch vụ hệ thống khác, ứng dụng đi qua API hệ thống và phải thỏa mãn điều kiện truy cập tương ứng. Sandbox **không** có nghĩa ứng dụng được chạy trong một máy ảo độc lập với mọi ứng dụng khác, cũng **không** có nghĩa tất cả API hệ thống đều bị chặn.

Một ứng dụng có thể có nhiều tiến trình nhưng vẫn thuộc cùng định danh ứng dụng và thường dùng chung UID, ví dụ khi cấu hình **android:process**. Một ngoại lệ nâng cao là dịch vụ **isolatedProcess**, được hệ thống chạy bằng UID cô lập. Vì vậy, cần phân biệt **tiến trình** với **ứng dụng** và **UID**.

### 2.3. Sandbox mặc định và quyền được cấp thêm

Một số giao tiếp giữa ứng dụng là có chủ đích: mở màn hình chia sẻ, nhận kết quả từ ứng dụng chọn tệp, gọi một dịch vụ được công khai hoặc đọc dữ liệu qua **ContentProvider**. Android hỗ trợ giao tiếp liên tiến trình (IPC), thường dựa trên **Binder**. Mỗi giao diện phải xác định ai được gọi và dữ liệu nào được phép chuyển qua.

Permission không xóa bỏ sandbox. Ví dụ, được người dùng cấp quyền vị trí **không** khiến ứng dụng đọc được cơ sở dữ liệu Room riêng của ứng dụng khác. Ngược lại, một thành phần xuất ra ngoài cấu hình thiếu kiểm soát có thể vô tình làm lộ dữ liệu dù tệp gốc vẫn nằm trong thư mục nội bộ.

## 3. Phân biệt các loại định danh thường gặp

| Khái niệm | Dùng để làm gì? | Có phải khóa định danh bảo mật ổn định? |
|---|---|---|
| **applicationId** | Nhận biết gói ứng dụng khi cài đặt, cập nhật, phân phối trên Google Play. | Ổn định cho cùng sản phẩm; phải giữ nguyên khi phát hành bản cập nhật. |
| **namespace** | Xác định namespace của lớp **R** và các lớp được công cụ build sinh ra; tổ chức mã Kotlin/Java. | Không quyết định sandbox khi khác applicationId. |
| **package** trong mã Kotlin | Nhóm lớp và tên đầy đủ của class. | Không quyết định UID hay quyền truy cập dữ liệu. |
| **UID Linux** | Danh tính tiến trình để nhân hệ điều hành kiểm tra quyền. | Được gán khi cài đặt; không nên lưu làm định danh vĩnh viễn của người dùng hoặc ứng dụng. |
| **Chứng chỉ ký ứng dụng** | Cho phép Android kiểm tra nguồn gốc/chữ ký và tính tương thích khi cập nhật; hỗ trợ một số chính sách quyền dạng chữ ký. | Rất quan trọng với đường nâng cấp, nhưng bản thân chứng chỉ không khiến hai ứng dụng tự động chung sandbox. |
| **Tên hiển thị (app label)** | Tên người dùng nhìn thấy ở launcher và màn hình cài đặt. | Không: có thể trùng và thay đổi. |
| **Android ID / SSAID** | Một định danh hệ thống có phạm vi và chính sách riêng, dùng trong một số trường hợp nhận diện phiên bản cài đặt/thiết bị. | Không thay cho applicationId; trên Android 8.0+ phụ thuộc vào phạm vi gồm thiết bị, người dùng và khóa ký ứng dụng. |
| **ID tài khoản hoặc ID bản cài đặt do ứng dụng tạo** | Phục vụ nghiệp vụ, đăng nhập, đồng bộ hoặc phân tích với chính sách riêng. | Là định danh ở tầng sản phẩm, không phải định danh sandbox do Android cấp. |

Một số tài liệu dùng từ **package name** để chỉ applicationId của gói đã cài. Ví dụ, **Context.packageName** trả về applicationId thực tế của biến thể đang chạy. Ngược lại, dòng khai báo **package** trong tệp Kotlin và thuộc tính **namespace** của Gradle có thể khác.

Ví dụ cấu hình **app/build.gradle.kts**:

~~~kotlin
android {
    namespace = "com.example.journal"

    defaultConfig {
        applicationId = "com.example.privatejournal"
    }

    buildTypes {
        debug {
            applicationIdSuffix = ".debug"
        }
    }
}
~~~

Kết quả:

- Namespace mã nguồn dùng để truy cập **R**: **com.example.journal**.
- Bản release có applicationId: **com.example.privatejournal**.
- Bản debug có applicationId: **com.example.privatejournal.debug**.
- Bản debug và release có thể cùng được cài trên một thiết bị, nhưng **có hai sandbox và hai vùng dữ liệu riêng**, trừ khi được kết nối qua cơ chế chia sẻ hợp lệ.

Cùng một dự án Kotlin/Compose không làm hai bản cài đặt dùng chung Room database, DataStore hay tập tin nội bộ.

## 4. Định danh thay đổi thế nào trong vòng đời ứng dụng?

### Cài mới

Package Manager xác định gói ứng dụng, chữ ký và hồ sơ người dùng tương ứng, sau đó cấp danh tính thực thi phù hợp. Tệp và cơ sở dữ liệu thuộc về vùng dữ liệu của ứng dụng đó.

### Cập nhật

Bản cập nhật thông thường giữ **cùng applicationId** và có **chữ ký tương thích** theo quy tắc của Android (bao gồm cơ chế luân chuyển khóa ký được hỗ trợ, nếu có). Khi cập nhật hợp lệ, hệ thống giữ lại dữ liệu ứng dụng, UID và các quyền theo chính sách hệ điều hành. **versionCode** cũng phải đáp ứng quy tắc nâng phiên bản.

Nếu đổi **applicationId**, hệ thống xem đó là ứng dụng khác. Không có cơ chế tự động gán thư mục dữ liệu cũ cho gói mới. Nếu chữ ký không tương thích, bản APK mới thường không thể được cài đè như một bản cập nhật của cùng gói. Trên Google Play, cần hiểu thêm sự khác nhau giữa **upload key** và **app signing key** khi dùng Play App Signing.

### Gỡ cài đặt và cài lại

Gỡ ứng dụng thông thường làm mất dữ liệu app-specific trên thiết bị. Khi cài lại, UID có thể được cấp khác lần trước. Dữ liệu có thể được **khôi phục từ cơ chế sao lưu** nếu ứng dụng và thiết bị cho phép; dữ liệu trên máy chủ của sản phẩm cũng có thể tiếp tục tồn tại. Vì thế không dùng UID làm khóa tài khoản, không mặc định cài lại luôn là một người dùng mới.

### Nhiều người dùng hoặc hồ sơ công việc

Một applicationId có thể tồn tại ở **hồ sơ cá nhân** và **hồ sơ công việc** trên cùng thiết bị. Android cách ly dữ liệu theo người dùng/hồ sơ; hai bản cài không tự chia sẻ file riêng hoặc phiên đăng nhập chỉ vì tên gói giống nhau. Việc truyền dữ liệu qua ranh giới hồ sơ phụ thuộc chính sách hệ thống và cấu hình quản trị.

### Ngoại lệ lịch sử: sharedUserId

Manifest từng hỗ trợ **android:sharedUserId** để các gói có chữ ký đáp ứng điều kiện dùng chung UID. API này đã bị **deprecated** và không nên dùng cho dự án mới do gây vấn đề tương thích, cập nhật và bảo mật. Với hai ứng dụng độc lập cần chia sẻ dữ liệu, hãy dùng các giao diện IPC được cấp quyền rõ ràng.

## 5. Sandbox tác động đến lưu trữ như thế nào?

Với ứng dụng Kotlin/Compose sử dụng Room, DataStore và WorkManager, quyết định đặt dữ liệu ở đâu quan trọng không kém việc dựng giao diện.

| Nhu cầu | API/vị trí gợi ý | Quyền riêng tư và vòng đời |
|---|---|---|
| Bản nháp, tài liệu nội bộ cần lưu lâu | **Context.filesDir**, **openFileOutput()** | Vùng lưu trữ nội bộ riêng của ứng dụng; ứng dụng khác không được đọc trực tiếp theo mặc định. |
| Dữ liệu có cấu trúc của Room | **Room database** trong vùng dữ liệu ứng dụng | Thường là dữ liệu riêng; chia sẻ qua repository/API có kiểm soát khi cần. |
| Cấu hình nhỏ, trạng thái ứng dụng | **DataStore** trong bộ nhớ riêng | Cùng ranh giới truy cập của app; không mặc nhiên là kho dữ liệu đã mã hóa. |
| Dữ liệu tạm và ảnh cache | **Context.cacheDir** | Riêng tư nhưng có thể bị hệ thống xóa khi cần dung lượng. |
| Tệp app-specific dung lượng lớn | **getExternalFilesDir()** | Được dành cho ứng dụng, có thể mất khi tháo thiết bị lưu trữ; mức bảo vệ và khả năng truy cập thay đổi theo phiên bản Android. |
| Ảnh/video người dùng muốn lưu và dùng ngoài ứng dụng | **MediaStore**, nơi lưu trữ chia sẻ thích hợp | Được quản lý theo chính sách lưu trữ chia sẻ và quyền truy cập. |
| Tài liệu do người dùng chọn trong một ứng dụng khác | **Storage Access Framework** (ví dụ **ACTION_OPEN_DOCUMENT**) | Nhận **content URI** và quyền truy cập trong phạm vi lựa chọn của người dùng. |

**Room không tạo một sandbox mới:** Room chỉ là thư viện truy cập SQLite, dữ liệu được bảo vệ nhờ nơi lưu và quyền của ứng dụng. **ViewModel không phải ranh giới bảo mật:** nó quản lý trạng thái và luồng dữ liệu UI. **WorkManager không vượt sandbox:** công việc nền vẫn hoạt động trong ngữ cảnh và quyền của ứng dụng. Việc dùng mạng để đồng bộ khi mất kết nối đòi hỏi xác thực và phân quyền phía máy chủ; sandbox chỉ bảo vệ ranh giới cục bộ trên thiết bị.

### Ví dụ Kotlin: lưu bản nháp trong bộ nhớ nội bộ

~~~kotlin
import android.content.Context
import java.io.FileNotFoundException

class DraftStore(private val appContext: Context) {
    private val name = "draft.txt"

    fun save(text: String) {
        appContext.openFileOutput(name, Context.MODE_PRIVATE).use { stream ->
            stream.write(text.toByteArray(Charsets.UTF_8))
        }
    }

    fun load(): String? {
        return try {
            appContext.openFileInput(name)
                .bufferedReader(Charsets.UTF_8)
                .use { it.readText() }
        } catch (_: FileNotFoundException) {
            null
        }
    }
}
~~~

Tạo **DraftStore** bằng **applicationContext** trong tầng repository hoặc qua dependency injection; ViewModel gọi repository để tải và cập nhật trạng thái cho Compose. Hàm **openFileOutput()** ghi vào vùng riêng của ứng dụng, không cần xin quyền truy cập bộ nhớ ngoài. **MODE_PRIVATE** nói về chế độ truy cập tệp, **không có nghĩa nội dung được ứng dụng tự mã hóa**.

Với thông tin đặc biệt nhạy cảm, hãy cân nhắc mã hóa nội dung bằng khóa được quản lý phù hợp với **Android Keystore**, kiểm soát sao lưu và tránh ghi dữ liệu bí mật ra Logcat. Keystore bảo vệ khóa theo khả năng thiết bị; nó không tự mã hóa toàn bộ file khi bạn chỉ gọi **openFileOutput()**.

### Bộ nhớ ngoài và scoped storage

Tên gọi **external storage** không nhất thiết có nghĩa thẻ SD tháo rời; đó là loại vùng lưu trữ do Android quản lý. Trên Android hiện đại, **scoped storage** hạn chế quyền nhìn thấy tệp của ứng dụng khác. Tệp thuộc thư mục app-specific bên ngoài không nên được coi là lựa chọn bảo mật mạnh bằng bộ nhớ nội bộ cho dữ liệu bí mật. Với nội dung người dùng cần chia sẻ, hãy dùng **Photo Picker**, **MediaStore** hoặc **Storage Access Framework** theo loại tệp và tác vụ thay vì dựa vào đường dẫn hệ thống tự đoán.

## 6. Trao đổi dữ liệu giữa hai ứng dụng mà vẫn giữ sandbox

Sandbox cho phép chia sẻ có kiểm soát. Ba cơ chế thường gặp:

1. **Intent:** yêu cầu ứng dụng khác thực hiện một hành động, ví dụ chia sẻ văn bản hoặc mở một trang; dữ liệu trong Intent phải được xem là đầu vào không đáng tin.
2. **ContentProvider và content URI:** cung cấp dữ liệu có giao diện truy cập; quyền có thể dựa trên permission hoặc grant cho URI cụ thể.
3. **Bound Service/Binder:** gọi chức năng liên tiến trình; cần giới hạn quyền của bên gọi và kiểm tra dữ liệu nhận vào.

Cùng chữ ký không tự động làm hai ứng dụng dùng chung vùng dữ liệu. Nếu hai ứng dụng do cùng một tổ chức phát triển cần giao tiếp riêng, có thể thiết kế **signature-level permission** hoặc kiểm tra danh tính bên gọi theo yêu cầu nghiệp vụ; vẫn nên giữ phạm vi quyền nhỏ nhất.

### Ví dụ: chỉ chia sẻ một báo cáo qua FileProvider

Giả sử ứng dụng lưu file ở **filesDir/exports/report.txt**, và muốn gửi file này cho một ứng dụng khác. Cấu hình **FileProvider** trong **AndroidManifest.xml** (bên trong phần **application**):

~~~xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
~~~

Tạo tài nguyên **res/xml/file_paths.xml** trong dự án Android (đoạn minh họa, không phải đường dẫn dữ liệu trong bài học):

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path name="exports" path="exports/" />
</paths>
~~~

Tại thời điểm chia sẻ:

~~~kotlin
import android.content.ClipData
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun shareReport(context: Context) {
    val report = File(context.filesDir, "exports/report.txt")
    require(report.isFile) { "Chưa có báo cáo để chia sẻ" }

    val uri = FileProvider.getUriForFile(
        context,
        context.packageName + ".fileprovider",
        report
    )

    val intent = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newUri(context.contentResolver, "Báo cáo", uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    val chooser = Intent.createChooser(intent, "Chia sẻ báo cáo")
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    context.startActivity(chooser)
}
~~~

Ở manifest, **${applicationId}** là biến thế chỗ của Gradle **applicationId**, tương ứng với **context.packageName** tại runtime. **FileProvider** tạo URI dạng **content://...** và quyền đọc được cấp **tạm thời** cho ứng dụng nhận thông qua Intent. Tệp gốc vẫn nằm trong vùng riêng; ứng dụng nhận chỉ được đọc tệp được cấp quyền. Không nên truyền đường dẫn tệp riêng hoặc URI dạng **file://** với giả định ứng dụng khác sẽ mở được.

Phạm vi **files-path** ở ví dụ chỉ mở thư mục **exports/**. Tránh định nghĩa đường dẫn quá rộng như toàn bộ thư mục **filesDir** nếu ứng dụng chỉ cần chia sẻ một loại tài liệu. Ứng dụng nhận và dữ liệu chuyển đi phải được kiểm tra theo yêu cầu an toàn và quyền riêng tư.

### Ví dụ: người dùng chủ động cấp quyền chọn tài liệu

Với Compose, có thể dùng **rememberLauncherForActivityResult** cùng hợp đồng **OpenDocument**. Ứng dụng nhận URI thông qua lựa chọn của người dùng, không cần dò thư mục riêng của ứng dụng cung cấp:

~~~kotlin
@Composable
fun SelectPdfButton(onSelected: (Uri) -> Unit) {
    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri ->
        uri?.let(onSelected)
    }

    Button(onClick = { launcher.launch(arrayOf("application/pdf")) }) {
        Text("Chọn tệp PDF")
    }
}
~~~

Đoạn minh họa giả định đã import các API Compose, **Uri** và **ActivityResultContracts** tương ứng. Tầng xử lý có thể đọc qua **ContentResolver.openInputStream(uri)**. Nếu cần dùng URI trong thời gian dài, phải xem xét cơ chế giữ quyền (**takePersistableUriPermission**) khi nguồn dữ liệu và loại grant hỗ trợ.

## 7. Permission, exported component và ranh giới tin cậy

### Permission giải quyết việc gì?

Có thể phân biệt:

- **Quyền thông thường:** hệ thống có thể cấp khi cài đặt theo phân loại permission.
- **Quyền nguy hiểm:** cần cấp quyền trong lúc chạy trên các phiên bản Android áp dụng mô hình runtime permission, ví dụ vị trí hoặc camera.
- **Quyền đặc biệt hay theo chữ ký:** có cơ chế xét duyệt khác, chẳng hạn quyền quản lý đặc biệt và permission mức **signature**.

Permission chỉ cho phép **hành động hoặc API mà quyền đó chi phối**; nó không phải chìa khóa vạn năng mở toàn bộ sandbox của ứng dụng khác. Với ảnh và video, cần theo mô hình Photo Picker/MediaStore và permission phù hợp phiên bản Android thay vì mặc định xin quyền truy cập toàn bộ bộ nhớ.

### Cấu hình AndroidManifest.xml

**android:exported** quy định thành phần có thể được ứng dụng khác kích hoạt hay không. Activity launcher cần được xuất ra ngoài để hệ thống mở từ launcher. Các service/receiver/provider nội bộ nên tắt exported, nếu không có nhu cầu công khai.

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>

<service
    android:name=".InternalSyncService"
    android:exported="false" />
~~~

Từ Android 12 đối với ứng dụng target Android 12 trở lên, activity, service và receiver có intent filter phải khai báo rõ **android:exported**. Một thành phần exported là **điểm vào tin cậy cần kiểm soát**: cần kiểm tra đầu vào, xác thực/phân quyền nếu thích hợp, hạn chế hành động có thể gọi và tránh truyền dữ liệu nhạy cảm khi không cần thiết.

Ví dụ sai về thiết kế: tạo một exported service chỉ để ứng dụng Compose nội bộ gọi công việc đồng bộ. Nếu không có nhu cầu truy cập từ ngoài, service đó nên ở phạm vi nội bộ; WorkManager đã cung cấp cách quản lý tác vụ nền mà không cần tạo API công khai chỉ để chạy công việc.

## 8. Tình huống thực tế: ứng dụng ghi chú có đồng bộ ngoại tuyến

Giả sử ứng dụng **com.example.fieldnotes** có màn hình Compose cho người dùng viết ghi chú, lưu ngoại tuyến trong Room và đồng bộ bằng WorkManager khi có mạng.

**Luồng dữ liệu hợp lý:**

~~~mermaid
flowchart LR
    UI["Compose UI"] --> VM["ViewModel"]
    VM --> REPO["Repository"]
    REPO --> ROOM["Room<br/>dữ liệu riêng của app"]
    REPO --> WORK["WorkManager<br/>đồng bộ theo điều kiện mạng"]
    WORK --> API["API phía máy chủ<br/>xác thực + phân quyền"]
    REPO --> SHARE["FileProvider<br/>chỉ bản ghi chọn chia sẻ"]
    SHARE --> OTHER["Ứng dụng nhận"]
~~~

- **Khi tạo ghi chú:** UI chuyển thao tác tới ViewModel và repository; Room lưu trong vùng dữ liệu ứng dụng. Ứng dụng khác không thể tự mở file database riêng theo mặc định.
- **Khi mất mạng:** repository đọc dữ liệu cục bộ; WorkManager chờ điều kiện được phép chạy. Tác vụ nền không được thêm quyền đọc dữ liệu của ứng dụng khác chỉ vì chạy nền.
- **Khi đồng bộ:** thông tin xác thực và quyền trên máy chủ bảo vệ tài khoản; không coi applicationId hay UID là chứng cứ xác thực người dùng gửi lên server.
- **Khi chia sẻ:** xuất đúng ghi chú đã chọn thành file hoặc dữ liệu Intent, cấp quyền URI cụ thể và tránh đưa toàn bộ database ra ứng dụng ngoài.
- **Khi build debug và release:** nếu debug dùng applicationIdSuffix, hai bản cài có UID, Room và phiên đăng nhập cục bộ riêng. Muốn nhập dữ liệu từ bản này sang bản khác phải có chức năng xuất/nhập hoặc đồng bộ được thiết kế.

Nhìn từ góc độ bảo mật, **luồng dữ liệu** cần chỉ rõ: nguồn nào tin cậy, dữ liệu nằm ở đâu, ai được đọc và quyền được cấp trong bao lâu. Sandbox là nền tảng; thiết kế ứng dụng vẫn quyết định có vô tình chia sẻ quá mức hay không.

## 9. Quan sát sandbox trên thiết bị hoặc Android Emulator

Có thể tự kiểm tra trên một ứng dụng **debuggable** có applicationId ví dụ **com.example.privatejournal**. Chạy các lệnh sau trong terminal đã cấu hình ADB:

~~~bash
# Liệt kê gói và UID (hỗ trợ tùy phiên bản thiết bị)
adb shell pm list packages -U com.example.privatejournal

# Xem dữ liệu package do Package Manager quản lý
adb shell dumpsys package com.example.privatejournal

# Chỉ hoạt động với app debuggable được phép dùng run-as
adb shell run-as com.example.privatejournal ls files
~~~

Khi app có một file bản nháp trong **filesDir**, lệnh **run-as** có thể liệt kê file vì công cụ này chạy trong danh tính của **chính ứng dụng debug**. Điều đó **không chứng minh** ứng dụng thông thường khác có quyền đọc file. Với bản release không debuggable, **run-as** thường bị từ chối. Tên ứng dụng, UID, đường dẫn và câu trả lời của lệnh có thể khác theo thiết bị, phiên bản và cấu hình.

Một thí nghiệm có kiểm soát:

1. Tạo ứng dụng A với applicationId **com.example.sandboxa**; lưu file **secret.txt** bằng **openFileOutput()**.
2. Tạo ứng dụng B với applicationId **com.example.sandboxb**; thử dùng File API để mở trực tiếp file nội bộ của A dù biết đường dẫn. B thông thường nhận lỗi truy cập.
3. Từ A, chia sẻ **secret.txt** bằng FileProvider và URI grant tạm thời; B đọc được dữ liệu được chia sẻ khi được cấp grant.
4. Đổi applicationId của A thành **com.example.sandboxa.debug** rồi cài song song: bản mới có vùng dữ liệu khác. Đổi lại applicationId chưa phải là cách chuyển dữ liệu.
5. Thử cập nhật đúng gói bằng chữ ký tương thích: dữ liệu vẫn tồn tại, trừ trường hợp ứng dụng chủ động xóa hoặc áp dụng chính sách/migration khác.

Thử nghiệm nên thực hiện bằng dữ liệu giả trên Emulator. Không cần root máy hoặc cố vượt cơ chế bảo vệ của ứng dụng khác.

## 10. Những nhầm lẫn dễ gặp

| Nhận định | Kết luận đúng |
|---|---|
| “Hai ứng dụng cùng tác giả hoặc cùng chứng chỉ ký sẽ tự dùng chung file riêng.” | Sai. Mặc định chúng vẫn có sandbox riêng; chữ ký có vai trò trong cập nhật và có thể hỗ trợ quyền mức signature. |
| “Đổi namespace sẽ làm hệ điều hành tạo ứng dụng mới.” | Không nhất thiết. **applicationId** mới là định danh gói đã cài; nếu vẫn giữ applicationId thì việc đổi namespace không tự tạo sandbox mới. |
| “Được cấp quyền camera là có thể đọc file riêng của mọi ứng dụng.” | Sai. Quyền camera áp dụng cho camera, không mở quyền truy cập database hoặc filesDir của ứng dụng khác. |
| “Room mã hóa tự động mọi dữ liệu nhạy cảm.” | Sai. Room là tầng truy cập cơ sở dữ liệu; mã hóa nội dung và quản lý khóa là quyết định bổ sung. |
| “Đặt file trong thư mục nội bộ rồi gửi đường dẫn tuyệt đối là chia sẻ được.” | Sai. Ứng dụng nhận không có UID truy cập; nên dùng content URI và grant phù hợp. |
| “Chỉ cần chạy WorkManager trong tiến trình riêng sẽ vượt ranh giới sandbox.” | Sai. Tác vụ nền không tự có quyền mới; các tiến trình thông thường của cùng ứng dụng vẫn chịu chính sách bảo mật của ứng dụng. |
| “Gỡ ứng dụng rồi cài lại sẽ chắc chắn giữ nguyên UID.” | Sai. UID không phải mã định danh vĩnh viễn; sao lưu và dữ liệu từ server cần xét riêng. |
| “Sandbox tuyệt đối không thể bị phá vỡ.” | Sai. Đây là cơ chế giảm thiểu rủi ro ở mức hệ điều hành; lỗ hổng, thiết bị bị can thiệp, component exported cấu hình sai hoặc dữ liệu tự phát tán vẫn có thể gây lộ thông tin. |

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Một dự án đặt **namespace = "com.example.note"** nhưng **applicationId = "com.example.note.pro"**. Khi cài lên máy, định danh gói nào quyết định ứng dụng được nhận diện như một bản cài riêng?

**Câu 2.** Hai ứng dụng A và B có cùng chứng chỉ ký. B có thể trực tiếp đọc Room database trong **thư mục dữ liệu riêng** của A không? Nếu cần chia sẻ một bản ghi, nên tạo cơ chế nào?

**Câu 3.** Bản debug của ứng dụng có suffix **.debug**. Vì sao dữ liệu của bản release không tự hiện ở bản debug mặc dù UI, ViewModel và schema Room giống nhau?

**Câu 4.** Ứng dụng cần cho người dùng chọn một file PDF trong bộ nhớ được quản lý bởi ứng dụng khác. Nên tự dò đường dẫn file, yêu cầu quyền truy cập toàn bộ bộ nhớ hay dùng Storage Access Framework?

**Câu 5.** Sau khi cài APK mới cùng applicationId nhưng chữ ký không tương thích, tại sao không thể xem đó là bản cập nhật thông thường và mặc định giữ nguyên dữ liệu?

### Gợi ý tự đối chiếu

1. **com.example.note.pro** là applicationId của bản cài. Namespace phục vụ cấu trúc mã và các lớp được tạo khi build.
2. **Không** theo mặc định; dùng ContentProvider, FileProvider hoặc IPC với cơ chế quyền thích hợp.
3. Suffix tạo applicationId khác, được Package Manager quản lý như một ứng dụng riêng, có UID và dữ liệu riêng.
4. Dùng **ACTION_OPEN_DOCUMENT/OpenDocument** để nhận URI được cấp quyền; sau đó đọc qua ContentResolver.
5. Android cần kiểm tra chữ ký tương thích để bảo đảm gói cập nhật được chấp nhận; không thể chỉ giữ nguyên applicationId để vượt kiểm tra này.

## 12. Ghi nhớ khi triển khai ứng dụng Android

Khi xây dựng một tính năng mới, hãy tự hỏi theo thứ tự: **đang chạy dưới applicationId và UID nào → dữ liệu được lưu ở đâu → tiến trình/thành phần nào cần truy cập → cơ chế permission hoặc URI grant nào cấp đúng quyền → dữ liệu còn tồn tại bao lâu sau cập nhật, gỡ cài đặt hoặc khôi phục?**

Một ứng dụng Compose/Room/WorkManager tốt cần giữ dữ liệu riêng ở vùng riêng, chỉ mở các giao diện liên ứng dụng khi thực sự có nhu cầu, xác thực cả ở client và server theo đúng vai trò, và giữ **applicationId** ổn định trong vòng đời phát hành. Hiểu rõ sandbox và định danh giúp giải thích lỗi “đọc file bị từ chối”, “debug không thấy dữ liệu release”, “cập nhật APK thất bại” và “ứng dụng khác không mở được tệp” bằng đúng cơ chế Android.

### Tài liệu chính thức để đọc thêm

- [Android Open Source Project — Application Sandbox](https://source.android.com/docs/security/app-sandbox)
- [Android Developers — Configure the app module (applicationId và namespace)](https://developer.android.com/build/configure-app-module)
- [Android Developers — Access app-specific files](https://developer.android.com/training/data-storage/app-specific)
- [Android Developers — Sharing files securely](https://developer.android.com/training/secure-file-sharing)
- [Android Developers — Manifest element và sharedUserId](https://developer.android.com/guide/topics/manifest/manifest-element)
- [Android Developers — Android 12 exported component requirements](https://developer.android.com/about/versions/12/behavior-changes-12)

