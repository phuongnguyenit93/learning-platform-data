# Đọc ràng buộc phần cứng và phiên bản trước khi chọn tính năng

Trong phát triển Android, một tính năng có thể chạy tốt trên máy của lập trình viên nhưng không xuất hiện, bị từ chối quyền hoặc hoạt động kém trên thiết bị của người học. Vì vậy, trước khi chọn thư viện và xây dựng giao diện, cần xác định **thiết bị hỗ trợ gì**, **phiên bản hệ điều hành cho phép gì** và **ứng dụng phải làm gì khi điều kiện không đáp ứng**.

Bài này thuộc chương **Nền tảng Android** của lộ trình **Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose**. Các quyết định về phần cứng và phiên bản ảnh hưởng trực tiếp đến thiết kế màn hình với Compose và ViewModel, lưu trữ Room, đồng bộ ngoại tuyến bằng WorkManager, kiểm thử trên thiết bị và khả năng phân phối ứng dụng qua Google Play.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt yêu cầu cài đặt của ứng dụng với khả năng thực tế của thiết bị tại thời điểm chạy.
2. Đọc và giải thích `minSdk`, `targetSdk`, `compileSdk` và `Build.VERSION.SDK_INT`.
3. Kiểm tra sự hiện diện của phần cứng, quyền truy cập, tài nguyên và dịch vụ liên quan trước khi bật một tính năng.
4. Quyết định tính năng nào là bắt buộc, tính năng nào là tùy chọn và cách cung cấp phương án thay thế.
5. Thiết kế trạng thái giao diện, luồng dữ liệu và kế hoạch kiểm thử cho thiết bị có khả năng khác nhau.

## 2. “Máy cài được ứng dụng” khác “máy dùng được tính năng”

Giả sử ứng dụng học tập cần ba khả năng:

- Quét mã QR để điểm danh bằng camera.
- Nhắc lịch học bằng thông báo.
- Lưu bài học và gửi kết quả lên máy chủ sau khi có mạng.

Một máy Android có thể cài ứng dụng nhưng không có camera, người dùng có thể tắt thông báo, hoặc mạng có thể bị ngắt trong lúc nộp bài. Nếu coi mọi điều kiện đều mặc định có sẵn, ứng dụng dễ gặp lỗi hoặc khiến người dùng không thể hoàn thành tác vụ chính.

Hãy xem khả năng sử dụng một tính năng như một **tập hợp điều kiện**:

> **Khả dụng tại thời điểm sử dụng** = phiên bản/API phù hợp + phần cứng/dịch vụ có sẵn + quyền truy cập hợp lệ + trạng thái vận hành cho phép.

Đây là mô hình tư duy để kiểm tra, không phải công thức Android cung cấp sẵn. Một số điều kiện thay đổi trong suốt phiên làm việc: người dùng thu hồi quyền, tắt GPS, mất kết nối hoặc camera bị ứng dụng khác chiếm dụng.

Ví dụ, **có camera** và **được phép dùng camera** là hai thông tin độc lập. Kết quả kiểm tra phần cứng không thay thế bước yêu cầu quyền; quyền đã được cấp cũng không bảo đảm camera mở thành công.

## 3. Phân loại ràng buộc trước khi viết mã

| Nhóm ràng buộc | Câu hỏi cần trả lời | Cách quan sát | Ảnh hưởng đến quyết định |
|---|---|---|---|
| Phiên bản Android | API cần dùng xuất hiện từ phiên bản nào? | `minSdk`, `Build.VERSION.SDK_INT`, tài liệu API | Gọi API có điều kiện, dùng AndroidX hoặc chọn phương án thay thế |
| Hành vi theo mục tiêu ứng dụng | Khi đổi `targetSdk`, quyền và hành vi hệ thống có đổi không? | Cấu hình Gradle, tài liệu thay đổi hành vi | Điều chỉnh quyền, thông báo, tác vụ nền và kiểm thử hồi quy |
| Phần cứng | Camera, cảm biến, Bluetooth, GPS hoặc NFC có tồn tại không? | `PackageManager.hasSystemFeature()`; API chuyên biệt khi cần | Bật/tắt chức năng và thiết kế đường đi dự phòng |
| Quyền và cài đặt hệ thống | Người dùng đã cấp quyền? Dịch vụ có đang bật? | Permission API, trạng thái dịch vụ, kết quả từ hệ thống | Hiện yêu cầu quyền, giải thích hoặc cho phép thao tác thay thế |
| Bộ nhớ và hiệu năng | Thiết bị có bị hạn chế RAM, dung lượng hoặc năng lực xử lý? | `ActivityManager`, mức bộ nhớ, đo trên máy thực | Giảm kích thước ảnh, phân trang, hạn chế tác vụ nặng |
| Mạng và pin | Có thể truyền dữ liệu ngay lúc này không? | Trạng thái kết nối, phản hồi yêu cầu mạng, ràng buộc tác vụ | Lưu cục bộ và đồng bộ lại bằng WorkManager |
| Phân phối | Manifest có vô tình loại thiết bị khỏi Google Play không? | `uses-feature`, `minSdk`, ABI, Device Catalog | Điều chỉnh yêu cầu bắt buộc và kiểm tra nhóm máy tương thích |

**Thứ tự ưu tiên:** xác định điều kiện *bắt buộc cho mục tiêu sản phẩm* trước; các điều kiện khác nên được xử lý bằng phát hiện khả năng và phương án thay thế nếu hợp lý. Không nên loại bỏ cả một nhóm thiết bị chỉ vì một tiện ích phụ không khả dụng.

## 4. Đọc ràng buộc phiên bản Android

### 4.1. Ba giá trị SDK có vai trò khác nhau

Trong một module Android sử dụng Gradle Kotlin DSL:

~~~kotlin
android {
    compileSdk = 35

    defaultConfig {
        minSdk = 26
        targetSdk = 35
    }
}
~~~

Các số trên **chỉ minh họa một cấu hình**, không phải khuyến nghị phiên bản hoặc yêu cầu phát hành hiện hành. Khi bắt đầu dự án thực tế, hãy chọn phiên bản theo thư viện đang dùng, đối tượng thiết bị mục tiêu và chính sách Google Play tại thời điểm phát hành.

| Giá trị | Ý nghĩa thực tế | Điều không được suy ra |
|---|---|---|
| `minSdk` | Mức API Android thấp nhất mà gói ứng dụng tuyên bố hỗ trợ cài đặt | Không có nghĩa mọi phần cứng hoặc quyền trên máy đều sẵn có |
| `targetSdk` | Mức API mà ứng dụng nhắm tới; hệ điều hành có thể áp dụng các thay đổi hành vi tương ứng | Không giới hạn ứng dụng chỉ chạy trên Android đúng phiên bản này |
| `compileSdk` | Mức SDK được dùng khi biên dịch để tham chiếu API | Không tự làm API mới xuất hiện trên thiết bị cũ |

Nếu `minSdk = 26`, thiết bị chạy API 25 không đáp ứng mức cài đặt công bố. Nếu thiết bị chạy API 26 nhưng lập trình viên gọi một API chỉ có từ API 33 mà không kiểm tra phiên bản, ứng dụng vẫn có thể lỗi khi chạm đến nhánh mã đó.

### 4.2. Kiểm tra phiên bản ở thời điểm chạy

~~~kotlin
import android.os.Build

fun requiresNotificationRuntimePermission(): Boolean {
    return Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
}
~~~

`TIRAMISU` tương ứng Android 13 (API 33). Với các ứng dụng gửi thông báo thông thường, Android 13 trở lên sử dụng quyền runtime `POST_NOTIFICATIONS`, có những ngoại lệ do hệ thống quy định. Trên các phiên bản cũ hơn, không được yêu cầu runtime permission này theo cùng cách.

Các quy tắc khi kiểm tra phiên bản:

1. Dùng hằng `Build.VERSION_CODES` thay cho số không giải thích khi có thể.
2. Đặt lệnh gọi API mới **bên trong nhánh kiểm tra** hoặc dùng cơ chế tương thích của AndroidX.
3. Không dùng riêng `targetSdk` để quyết định thiết bị có hỗ trợ API hay không; cần xem phiên bản đang chạy và tài liệu API.
4. Với tính năng cập nhật qua Google Play services, AndroidX hoặc SDK Extension, kiểm tra **cơ chế cung cấp tính năng thực tế**, vì chỉ đọc API level có thể chưa đủ.
5. Không phỏng đoán khả năng từ tên máy hoặc phiên bản Android được hiển thị trong phần “Giới thiệu điện thoại”.

Một API xuất hiện trên Android mới không đồng nghĩa phiên bản cũ chắc chắn không thể cung cấp trải nghiệm tương đương. Ví dụ, AndroidX có thể cung cấp thành phần tương thích hoặc chọn triển khai thích hợp cho nhiều mức API. Phải đọc điều kiện hỗ trợ của từng thư viện, không giả định mọi tính năng AndroidX đều được backport hoàn toàn.

### 4.3. Phiên bản còn quyết định *hành vi*

Ngoài điều kiện “có API”, phiên bản Android và `targetSdk` ảnh hưởng đến các chính sách: quyền truy cập dữ liệu, thông báo, hoạt động nền, lưu trữ, khởi chạy dịch vụ và hành vi của hệ thống khi ứng dụng không ở foreground.

Vì vậy, mỗi lần tăng `targetSdk` cần có danh sách kiểm tra hồi quy. Cần thử luồng cấp/từ chối quyền, khởi chạy lại ứng dụng, thông báo, đồng bộ nền và khôi phục tác vụ sau khi tiến trình bị hủy. Không chỉ biên dịch thành công là đủ.

## 5. Đọc khả năng phần cứng và tài nguyên

### 5.1. Sử dụng API thiết bị thay vì tự lập danh sách hãng máy

Android cung cấp `PackageManager.hasSystemFeature()` để hỏi hệ thống về các tính năng phần cứng/phần mềm mà thiết bị khai báo. Ví dụ:

~~~kotlin
import android.app.ActivityManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build

data class DeviceCapabilities(
    val apiLevel: Int,
    val hasCamera: Boolean,
    val lowRamDevice: Boolean,
    val requiresNotificationPermission: Boolean
)

class DeviceCapabilityReader(
    private val context: Context
) {
    fun read(): DeviceCapabilities {
        val pm = context.packageManager
        val am = context.getSystemService(
            Context.ACTIVITY_SERVICE
        ) as ActivityManager

        return DeviceCapabilities(
            apiLevel = Build.VERSION.SDK_INT,
            hasCamera = pm.hasSystemFeature(
                PackageManager.FEATURE_CAMERA_ANY
            ),
            lowRamDevice = am.isLowRamDevice,
            requiresNotificationPermission =
                Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
        )
    }
}
~~~

Đoạn mã này dùng được với mức `minSdk = 26` minh họa ở trên. `FEATURE_CAMERA_ANY` cho biết thiết bị báo có ít nhất một camera, không cam kết camera ở mặt sau, hỗ trợ một độ phân giải nhất định hay có khả năng quét mã trong mọi hoàn cảnh.

Khi tính năng đòi hỏi năng lực cụ thể, hãy kiểm tra sâu hơn bằng API tương ứng. Chẳng hạn, nếu nhận diện mã QR cần lấy khung hình liên tục, kiểm tra khả năng mở camera và cấu hình luồng ảnh bằng CameraX/Camera2, đồng thời xử lý trường hợp mở camera thất bại. Với NFC, cảm biến hoặc Bluetooth, cần kiểm tra cả tính năng phần cứng và trạng thái dịch vụ.

`isLowRamDevice` là gợi ý hữu ích để giảm tiêu thụ tài nguyên, nhưng không phải thước đo hiệu năng tuyệt đối. Mọi lựa chọn về kích thước ảnh, danh sách lớn hoặc xử lý nền vẫn cần được thử trên thiết bị thật.

### 5.2. Khai báo `uses-feature` để không lọc nhầm thiết bị

Nếu quét QR là một **tiện ích tùy chọn** của ứng dụng học tập, manifest có thể khai báo:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.CAMERA" />

    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />

    <uses-feature
        android:name="android.hardware.camera.autofocus"
        android:required="false" />
</manifest>
~~~

`android:required="false"` cho biết ứng dụng có thể hoạt động khi thiếu tính năng được khai báo. Điều này đặc biệt quan trọng khi quyền hoặc thư viện khiến Google Play suy luận rằng một phần cứng là bắt buộc.

Tuy nhiên, khai báo tùy chọn trong manifest **không tự bảo vệ mã chạy**: vẫn phải kiểm tra khả năng thiết bị và cung cấp giao diện dự phòng. Ngược lại, đặt `required="true"` chỉ phù hợp khi toàn bộ chức năng cốt lõi thực sự không thể sử dụng nếu thiếu phần cứng đó.

*Lưu ý:* nếu sử dụng camera trực tiếp trong ứng dụng, cần kiểm tra và xin quyền `CAMERA` khi thích hợp. Một số luồng dùng ứng dụng camera bên ngoài qua intent có yêu cầu quyền khác; phải dựa vào cách tích hợp thực tế.

### 5.3. Năng lực thiết bị không phải nhãn cố định

Cùng một thiết bị có thể thay đổi trạng thái trong lúc ứng dụng chạy:

- Có camera nhưng quyền bị thu hồi trong Cài đặt.
- Có GPS nhưng dịch vụ định vị đang tắt.
- Có mạng nhưng máy chủ không thể truy cập hoặc yêu cầu thất bại.
- Có dung lượng lưu trữ nhưng không đủ chỗ tải một tệp bài giảng lớn.
- Có camera nhưng không mở được vì xung đột tài nguyên hoặc sự cố thiết bị.

Nên phân biệt **khả năng tương đối ổn định** (có phần cứng, API level) và **điều kiện động** (quyền, kết nối, tài nguyên, trạng thái dịch vụ). Đọc lại điều kiện động khi người dùng thực hiện tác vụ, khi ứng dụng quay về foreground hoặc sau lỗi liên quan.

## 6. Quyền truy cập là một phần của quyết định tính năng

Trước khi yêu cầu quyền, hãy trả lời:

1. Tác vụ có thực sự cần quyền này không?
2. Có thể hoàn thành tác vụ theo cách ít quyền hơn không?
3. Nếu người dùng từ chối, có thể tiếp tục bằng phương án thay thế nào?

Ví dụ với camera: người học có thể **quét mã QR** hoặc **nhập mã điểm danh thủ công**. Với nhắc lịch học: có thể gửi thông báo khi được phép, nhưng lịch học vẫn hiển thị bên trong ứng dụng khi thông báo bị tắt.

Đối với quyền runtime, luồng đúng là: giải thích lợi ích trong ngữ cảnh → yêu cầu quyền khi người dùng chọn hành động → đọc kết quả → cập nhật trạng thái UI → hỗ trợ từ chối và thay đổi quyền sau này. Trong Compose, có thể dùng `rememberLauncherForActivityResult` với `ActivityResultContracts.RequestPermission` và đưa kết quả về ViewModel hoặc thành phần quản lý trạng thái.

Đối với thông báo, phải xét cả phiên bản Android, quyền `POST_NOTIFICATIONS` khi áp dụng và lựa chọn bật/tắt thông báo của người dùng. Không nên coi một kết quả kiểm tra phiên bản là bằng chứng rằng thông báo chắc chắn sẽ được hiển thị.

## 7. Chuyển ràng buộc thành thiết kế tính năng

Một ma trận quyết định giúp cả nhóm sản phẩm và kỹ thuật thống nhất mức hỗ trợ:

| Nhu cầu của người học | Điều kiện cần kiểm tra | Khi điều kiện đáp ứng | Khi điều kiện thiếu |
|---|---|---|---|
| Điểm danh bằng QR | Camera khả dụng, có quyền, có thể mở luồng quét | Hiện nút “Quét mã” | Cho nhập mã hoặc phương thức điểm danh khác |
| Nhắc giờ học | Khả năng thông báo, quyền/cài đặt, hành vi nền | Đăng ký thông báo phù hợp | Hiện lịch và nhắc việc trong ứng dụng |
| Đọc bài khi mất mạng | Dữ liệu đã được lưu, còn dung lượng | Đọc từ Room/bộ nhớ cục bộ | Thông báo dữ liệu chưa tải và cho tải khi có mạng |
| Nộp bài và đồng bộ | Có dữ liệu chờ gửi, máy chủ phản hồi, mạng phù hợp | Gửi và xác nhận đồng bộ | Giữ thay đổi cục bộ, đánh dấu chờ đồng bộ |
| Xác thực sinh trắc học | Thiết bị, bộ cảm biến và cấu hình bảo mật đáp ứng | Hiện lựa chọn sinh trắc học | Dùng phương thức xác thực dự phòng phù hợp |
| Nội dung đồ họa nặng | RAM, GPU, khả năng giải mã/hiển thị | Hiện trải nghiệm đầy đủ | Dùng ảnh nhẹ, phân trang hoặc nội dung thay thế |

Không nhất thiết xóa hoàn toàn nút khi thiếu điều kiện. Với camera tồn tại nhưng chưa cấp quyền, một nút “Cho phép sử dụng camera” phù hợp hơn nút “Quét mã” bị vô hiệu hóa mà không giải thích. Với máy không có camera, hiển thị ngay cách nhập mã thủ công.

### 7.1. Biểu diễn trạng thái rõ ràng trong ViewModel và Compose

Đừng nén mọi trường hợp vào một Boolean `hasCamera`. Giao diện cần phân biệt ít nhất ba trạng thái:

~~~kotlin
enum class CameraState {
    UNAVAILABLE,
    NEEDS_PERMISSION,
    READY
}

data class AttendanceUiState(
    val cameraState: CameraState
)
~~~

Composable chỉ hiển thị dữ liệu và phát sự kiện:

~~~kotlin
@Composable
fun AttendanceScreen(
    state: AttendanceUiState,
    onScan: () -> Unit,
    onRequestCameraPermission: () -> Unit,
    onEnterCode: () -> Unit
) {
    Column {
        when (state.cameraState) {
            CameraState.READY -> {
                Button(onClick = onScan) {
                    Text("Quét mã QR")
                }
            }
            CameraState.NEEDS_PERMISSION -> {
                Text("Cấp quyền camera để quét mã QR.")
                Button(onClick = onRequestCameraPermission) {
                    Text("Cho phép camera")
                }
            }
            CameraState.UNAVAILABLE -> {
                Text("Thiết bị không có camera phù hợp.")
            }
        }

        OutlinedButton(onClick = onEnterCode) {
            Text("Nhập mã điểm danh")
        }
    }
}
~~~

Đây là **ví dụ phần UI**, chưa gồm import, cơ chế cấp quyền và triển khai quét mã hoàn chỉnh. Khi tích hợp thật:

- Lớp đọc khả năng thiết bị tạo ra dữ liệu mà ViewModel sử dụng; sự thay đổi của quyền phải làm mới `AttendanceUiState`.
- Sự kiện `onRequestCameraPermission` được Activity/Composable có lifecycle phù hợp xử lý bằng API xin quyền; chuyển kết quả về ViewModel.
- `onScan` phải tiếp tục xử lý lỗi lúc mở camera dù trạng thái trước đó là `READY`.
- Đường đi `onEnterCode` luôn khả dụng theo quy tắc nghiệp vụ, không phụ thuộc camera.

Thiết kế một chiều như vậy giúp kiểm thử giao diện với từng trạng thái giả lập và hạn chế việc Composable tự gọi nhiều API hệ thống khi recomposition.

### 7.2. Khi mạng không sẵn có: tách dữ liệu khỏi khả năng đồng bộ

Với ứng dụng học tập, khả năng mất mạng không nên làm mất nội dung vừa nhập. Có thể dùng Room làm nguồn dữ liệu cục bộ; khi người học hoàn thành bài, ghi kết quả và trạng thái “chờ đồng bộ” vào cơ sở dữ liệu trước. Một tiến trình nền sẽ gửi dữ liệu khi đủ điều kiện.

Ví dụ lên lịch bằng WorkManager:

~~~kotlin
val constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()

val request = OneTimeWorkRequestBuilder<UploadPendingResultsWorker>()
    .setConstraints(constraints)
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "upload-pending-results",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

`UploadPendingResultsWorker` trong ví dụ là Worker do dự án tự định nghĩa. Đoạn mã cần import và triển khai Worker thực tế. Ràng buộc `CONNECTED` giúp WorkManager chỉ chạy khi hệ thống báo có kết nối; nó **không** bảo đảm máy chủ phản hồi. Worker vẫn phải xử lý lỗi mạng, retry hợp lý, tránh gửi trùng và xác nhận kết quả từ máy chủ trước khi đánh dấu “đã đồng bộ”.

WorkManager không phải đồng hồ hẹn giờ chính xác, cũng không bảo đảm một tác vụ chạy ngay tại thời điểm ứng dụng muốn. Với việc nhắc lịch hoặc tác vụ nền, cần kiểm tra các giới hạn pin, quyền và chính sách chạy nền tương ứng phiên bản Android.

## 8. Quy trình chọn tính năng theo bằng chứng

~~~mermaid
flowchart TD
    A["Xác định nhu cầu cốt lõi"] --> B["Liệt kê API, phần cứng, quyền, mạng và tài nguyên cần dùng"]
    B --> C{"Điều kiện là bắt buộc?"}
    C -- "Có" --> D["Xác định minSdk và giới hạn thiết bị có căn cứ"]
    C -- "Không" --> E["Khai báo tùy chọn và thiết kế đường đi thay thế"]
    D --> F["Kiểm tra khả năng và điều kiện động lúc chạy"]
    E --> F
    F --> G{"Đủ điều kiện lúc sử dụng?"}
    G -- "Có" --> H["Bật tính năng, vẫn xử lý lỗi thực tế"]
    G -- "Không" --> I["Giải thích ngắn gọn và cung cấp phương án dự phòng"]
    H --> J["Kiểm thử theo ma trận thiết bị/phiên bản"]
    I --> J
~~~

Áp dụng quy trình qua sáu bước:

1. **Mô tả kết quả người dùng cần đạt** (ví dụ: điểm danh thành công), trước khi chọn công nghệ (camera quét QR).
2. **Tìm yêu cầu của API và SDK**, bao gồm mức Android tối thiểu, quyền, manifest và phụ thuộc thư viện.
3. **Xác định điều kiện bắt buộc hay tùy chọn** dựa trên khả năng hoàn thành tác vụ chính.
4. **Tạo đối tượng trạng thái khả năng** đưa vào ViewModel/UI; đọc lại điều kiện động đúng lúc.
5. **Thiết kế đường đi khi thiếu điều kiện**, có thông báo rõ, khôi phục được và không làm mất dữ liệu.
6. **Kiểm thử các trường hợp chéo** giữa phiên bản, phần cứng, quyền, mạng và giới hạn nền; kiểm tra khả năng phân phối trước phát hành.

## 9. Ví dụ tổng hợp: điểm danh và học ngoại tuyến

Một nhóm phát triển muốn hỗ trợ các máy Android từ API 26 trở lên (giả định của ví dụ) với ba chức năng: điểm danh QR, lưu tiến độ học và nhắc lịch.

| Thiết bị tình huống | Quan sát tại thời điểm dùng | Thiết kế nên cho phép |
|---|---|---|
| A: API 26, không camera, RAM hạn chế | Đủ mức SDK; không có phần cứng quét | Vào bài học bình thường, nhập mã điểm danh, ưu tiên nội dung nhẹ |
| B: API 33, có camera, chưa cấp quyền, đang mất mạng | Có phần cứng nhưng không có quyền; không thể gửi kết quả ngay | Giải thích và xin quyền nếu chọn quét; luôn cho nhập mã; lưu kết quả vào Room và chờ đồng bộ |
| C: Android mới hơn, có camera, đã từ chối thông báo | Camera khả dụng; thông báo không được phép | Điểm danh bằng camera; lịch học vẫn hiển thị trong app; không ép cấp quyền thông báo |

Điểm chính là **nhu cầu nghiệp vụ không thay đổi**: cả ba người học phải có cơ hội điểm danh và xem bài. Cách thực hiện linh hoạt theo điều kiện máy.

Một luồng dữ liệu gợi ý:

1. Repository lưu bài học/tiến độ vào Room, cung cấp `Flow` cho ViewModel.
2. ViewModel kết hợp trạng thái dữ liệu, khả năng thiết bị và trạng thái quyền thành `UiState`.
3. Compose hiển thị thao tác tương ứng, phát sự kiện khi người dùng chọn hành động.
4. Tác vụ đồng bộ sử dụng WorkManager và cập nhật bản ghi Room khi máy chủ xác nhận; UI tự phản ánh thay đổi.
5. Các lỗi mở camera, từ chối quyền, hết dung lượng hoặc gửi dữ liệu thất bại đều có trạng thái và thao tác khắc phục rõ ràng.

Không cần và cũng không nên kiểm tra mọi phần cứng ngay khi khởi động ứng dụng. Chỉ cần kiểm tra các điều kiện liên quan đến những chức năng đang cung cấp, và cập nhật khi hoàn cảnh thay đổi.

## 10. Ma trận kiểm thử tối thiểu

“Chạy trên emulator” chưa đủ để chứng minh tính năng thích hợp với nhóm máy người học sử dụng. Một kế hoạch kiểm thử có thể bắt đầu như sau:

| Trường hợp | Thao tác kiểm tra | Kết quả mong đợi |
|---|---|---|
| Mức SDK thấp nhất công bố | Cài và chạy trên máy/emulator ở `minSdk` | Không gọi API mới sai điều kiện; luồng chính hoàn thành |
| Phiên bản Android mới | Chạy với phiên bản hệ điều hành và `targetSdk` dự kiến phát hành | Quyền, thông báo và tác vụ nền hoạt động theo chính sách tương ứng |
| Không có phần cứng | Giả lập hoặc dùng máy không có camera/NFC tùy chức năng | Ứng dụng không crash; thấy phương án thay thế |
| Từ chối rồi thu hồi quyền | Từ chối ở hộp thoại, thu hồi qua Cài đặt, quay lại app | UI cập nhật và vẫn cho hoàn thành tác vụ hợp lệ |
| Hết mạng khi đang gửi | Ngắt mạng trước/trong khi đồng bộ | Dữ liệu không mất; trạng thái chờ gửi đúng; phục hồi khi có mạng |
| Máy RAM thấp / lưu trữ ít | Thử nội dung dài, ảnh và tệp tải xuống | Không OOM; thông báo và xử lý thất bại có kiểm soát |
| Tiến trình bị hủy / giới hạn nền | Đưa app vào nền, tái khởi chạy; áp dụng giới hạn pin phù hợp | Dữ liệu bền vững; công việc nền chạy lại theo hợp đồng WorkManager |
| Phân phối Google Play | Kiểm tra manifest, AAB và Device Catalog/Pre-launch report | Nhóm máy mục tiêu không bị lọc ngoài ý muốn |

Trên emulator có thể chủ động thay đổi API level, điều kiện mạng và một số thuộc tính thiết bị. Máy thật vẫn cần thiết để xác minh camera, cảm biến, tiêu hao pin và trải nghiệm hiệu năng. Khi có điều kiện, thử nhiều kích cỡ màn hình, chế độ xoay, thiết bị gập, quyền bị từ chối và các biến thể nhà sản xuất.

Trước khi đưa ứng dụng lên Google Play, cần kiểm tra lại **chính sách mức target API hiện hành**, cấu hình ABI nếu có thư viện native, các tính năng `uses-feature`, yêu cầu quyền, danh sách thiết bị tương thích và báo cáo kiểm thử phát hành. Những quy định này thay đổi theo thời gian; không dùng một con số phiên bản cố định trong tài liệu học làm chuẩn phát hành lâu dài.

## 11. Lỗi thường gặp và cách sửa

**Chỉ kiểm tra `SDK_INT` rồi bật tính năng camera.** Máy có thể dùng Android mới nhưng không có camera hoặc đã từ chối quyền. Hãy kiểm tra riêng phần cứng, quyền và kết quả mở thiết bị.

**Đưa mọi quyền và phần cứng vào manifest như yêu cầu bắt buộc.** Điều này có thể khiến Google Play loại những máy vẫn sử dụng được tác vụ cốt lõi. Xác định rõ chức năng tùy chọn và khai báo `required="false"` khi phù hợp.

**Ẩn toàn bộ chức năng khi mất mạng.** Người học vẫn có thể đọc tài liệu đã tải và hoàn thành tác vụ lưu cục bộ. Thiết kế Room, trạng thái chờ đồng bộ và xử lý xung đột theo nghiệp vụ.

**Dùng `compileSdk` cao rồi gọi API mới trên mọi phiên bản.** Biên dịch được không chứng minh API tồn tại ở runtime. Dùng kiểm tra phiên bản hoặc API tương thích.

**Chỉ thử đường đi thành công.** Khi cấp quyền, có camera và Wi-Fi ổn định, lỗi tương thích rất khó lộ ra. Các trường hợp từ chối quyền, không phần cứng, máy RAM thấp và mất mạng phải nằm trong tiêu chí hoàn thành tính năng.

**Lưu trạng thái khả năng một lần rồi không cập nhật.** Người dùng có thể đổi quyền hoặc kết nối khi app ở nền. Các điều kiện động cần được xác minh lại khi tiếp tục tác vụ.

## 12. Bài thực hành tự kiểm tra

**Bối cảnh.** Một ứng dụng học tập dự kiến hỗ trợ API 26 trở lên. Tính năng điểm danh sử dụng camera để đọc QR; nếu không thể quét, người học được nhập mã. Tiến độ học cần lưu khi mất mạng và tự gửi sau. Nhắc lịch học là tùy chọn.

**Yêu cầu:**

1. Lập bảng phân loại các điều kiện thành **phiên bản**, **phần cứng**, **quyền**, **trạng thái động** và **khả năng ngoại tuyến**.
2. Giải thích vì sao không được đặt `android.hardware.camera` thành yêu cầu bắt buộc nếu người học có thể nhập mã.
3. Thiết kế ít nhất ba trạng thái camera dùng cho `UiState`, kèm hành động hiển thị trong Compose.
4. Nêu cách Room và WorkManager phối hợp để không mất tiến độ học khi mạng biến mất.
5. Đề xuất ít nhất năm trường hợp kiểm thử, trong đó phải có máy không camera, Android 13 trở lên chưa cấp quyền thông báo, và gửi dữ liệu khi mất mạng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- `minSdk` loại trừ thiết bị có Android dưới mức hỗ trợ, nhưng không xác nhận camera hay mạng.
- Camera là thành phần tùy chọn; UI phải giữ đường đi “Nhập mã”.
- Ba trạng thái cơ bản: `UNAVAILABLE`, `NEEDS_PERMISSION` và `READY`; vẫn xử lý lỗi mở camera ở trạng thái `READY`.
- Ghi tiến độ vào Room trước, đánh dấu chờ gửi; WorkManager cố gắng đồng bộ khi đủ ràng buộc, kiểm tra phản hồi máy chủ trước khi hoàn tất.
- Kiểm thử cả trạng thái từ chối quyền, thu hồi quyền, thiếu phần cứng, API thấp nhất, API mới, mất mạng và giới hạn tác vụ nền.

</details>

## 13. Tài liệu tham khảo chính thức

- [Android Developers — `uses-feature` trong manifest](https://developer.android.com/guide/topics/manifest/uses-feature-element): ảnh hưởng đến yêu cầu phần cứng và lọc thiết bị.
- [Android Developers — PackageManager](https://developer.android.com/reference/android/content/pm/PackageManager): kiểm tra tính năng hệ thống.
- [Android Developers — Tổng quan quyền ứng dụng](https://developer.android.com/guide/topics/permissions/overview): cơ chế quyền và nguyên tắc xin quyền.
- [Android Developers — Quyền thông báo](https://developer.android.com/develop/ui/views/notifications/notification-permission): hành vi từ Android 13.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): lập lịch công việc bền vững theo ràng buộc.
- [Google Play Console Help — Mức API mục tiêu](https://support.google.com/googleplay/android-developer/answer/11926878): kiểm tra chính sách phát hành mới nhất.

**Ghi nhớ:** quyết định chọn tính năng phải xuất phát từ tác vụ của người học và được kiểm chứng bằng API/phần cứng/quyền thực tế. Một ứng dụng Android có độ tương thích tốt luôn có cách thông báo, khôi phục và tiếp tục công việc khi điều kiện thiết bị thay đổi.
