# Khai báo quyền và tính năng phần cứng phù hợp chức năng

> **Học phần:** Manifest và tài nguyên  
> **Phạm vi:** Phát triển ứng dụng Android bằng Kotlin và Jetpack Compose. Các ví dụ nối việc khai báo Manifest với màn hình ViewModel, dữ liệu Room, tác vụ đồng bộ ngoại tuyến dùng WorkManager, kiểm thử trên thiết bị và khả năng phân phối ứng dụng qua Google Play.

## 1. Tình huống thực tế và mục tiêu

Giả sử xây dựng ứng dụng **ghi chú thực địa**. Người dùng có thể viết ghi chú, đính kèm ảnh, tùy chọn chụp ảnh bằng camera, gắn vị trí gần đúng và đồng bộ ghi chú lên máy chủ khi có mạng. Ứng dụng có thể chạy trên máy tính bảng không có camera hoặc thiết bị không có GPS.

Nếu khai báo camera là **phần cứng bắt buộc** mặc dù thao tác chụp ảnh chỉ là tính năng tùy chọn, Google Play có thể lọc ứng dụng khỏi những thiết bị không có camera. Nếu quên yêu cầu quyền camera lúc chạy, tính năng chụp có thể thất bại. Ngược lại, yêu cầu quyền truy cập toàn bộ thư viện ảnh chỉ để người dùng chọn một ảnh sẽ tạo ra phạm vi truy cập quá rộng.

Sau bài học, người học cần có khả năng:

1. Phân biệt **quyền truy cập** (`<uses-permission>`) và **yêu cầu tính năng/phần cứng** (`<uses-feature>`).
2. Chuyển yêu cầu nghiệp vụ thành danh sách quyền tối thiểu và khả năng thiết bị cần kiểm tra.
3. Khai báo đúng vị trí trong `AndroidManifest.xml`, hiểu `android:required` và tác động đến lọc thiết bị trên Google Play.
4. Kết hợp khai báo Manifest với **kiểm tra và yêu cầu quyền lúc chạy** trong Kotlin/Jetpack Compose.
5. Chọn cách không cần quyền rộng khi có API phù hợp, xử lý trường hợp người dùng từ chối hoặc thiết bị thiếu phần cứng.
6. Kiểm tra **Merged Manifest**, thử chức năng trên thiết bị hoặc emulator và rà soát quyền trước khi phát hành.

## 2. Hai câu hỏi khác nhau: ứng dụng được làm gì và thiết bị có gì?

| Khái niệm | Khai báo / API | Trả lời câu hỏi | Ví dụ |
|---|---|---|---|
| **Permission** | `<uses-permission>` trong Manifest; một số quyền còn phải xin lúc chạy | “Ứng dụng được phép truy cập tài nguyên hay chức năng được bảo vệ nào?” | `android.permission.CAMERA`, `android.permission.RECORD_AUDIO` |
| **Hardware/software feature** | `<uses-feature>`; `PackageManager.hasSystemFeature(...)` | “Thiết bị cần hoặc có khả năng gì?” | `android.hardware.camera.any`, `android.hardware.microphone`, `android.hardware.location.gps` |
| **Khả năng thực tế tại thời điểm dùng** | Kiểm tra phần cứng, quyền, trạng thái dịch vụ và ngoại lệ API | “Có thực hiện được tính năng ngay bây giờ không?” | Có camera nhưng đã bị từ chối quyền; có GPS nhưng dịch vụ vị trí đang tắt |

**Khai báo quyền không đồng nghĩa quyền đã được cấp.** Với quyền nhạy cảm, ứng dụng còn phải kiểm tra và yêu cầu quyền tại thời điểm người dùng thực hiện chức năng. **Khai báo `<uses-feature>` không tự cấp quyền** và `android:required="false"` không biến tính năng phần cứng thành có sẵn.

Hai vấn đề khác nhau cũng có thể xuất hiện đồng thời: thiết bị không có camera, hoặc có camera nhưng người dùng không cấp quyền. Luồng UI phải xử lý riêng hai trường hợp đó.

### Một ví dụ dễ nhầm

```xml
<uses-permission android:name="android.permission.CAMERA" />
<uses-feature
    android:name="android.hardware.camera.any"
    android:required="false" />
<uses-feature
    android:name="android.hardware.camera"
    android:required="false" />
<uses-feature
    android:name="android.hardware.camera.autofocus"
    android:required="false" />
```

Đoạn trên nói rằng ứng dụng **có chức năng** sử dụng camera, nhưng camera và tự động lấy nét không phải điều kiện để cài ứng dụng. Việc làm rõ cả feature camera truyền thống và autofocus giúp tránh một số yêu cầu phần cứng bị suy ra từ permission. Khi chạy chức năng tự điều khiển camera (ví dụ CameraX), ứng dụng vẫn cần quyền camera theo cơ chế của Android.

## 3. Từ chức năng sản phẩm đến quyền và phần cứng

Không nên lập danh sách permission bằng cách sao chép mọi quyền từ một ứng dụng mẫu. Hãy bắt đầu từ hành vi mà người dùng thực sự sử dụng:

| Chức năng trong ứng dụng ghi chú | Quyền hoặc API cần cân nhắc | Tính năng phần cứng | Lưu ý thiết kế |
|---|---|---|---|
| Tạo và đọc ghi chú trong **Room** của ứng dụng | Không cần quyền lưu trữ công khai chỉ để dùng cơ sở dữ liệu riêng | Không có yêu cầu camera/GPS | Room lưu vào bộ nhớ thuộc phạm vi ứng dụng. |
| **Đồng bộ** đến API máy chủ, kể cả qua WorkManager | `INTERNET`; `ACCESS_NETWORK_STATE` nếu mã cần quan sát trạng thái mạng qua API tương ứng | Kết nối mạng không phải yêu cầu `<uses-feature>` chung cho mọi app | `INTERNET` là quyền normal, không xuất hiện hộp thoại xin quyền runtime. |
| **Chọn một ảnh có sẵn** bằng Android Photo Picker | Thông thường không cần `READ_MEDIA_IMAGES` hoặc quyền đọc toàn bộ thư viện | Không yêu cầu camera | Người dùng chọn ảnh cụ thể, app nhận quyền truy cập URI được chọn theo cơ chế picker. |
| **Chụp ảnh trực tiếp bằng CameraX** | `CAMERA` và yêu cầu runtime khi cần | `android.hardware.camera.any` (tùy chọn nếu app vẫn dùng được khi không có camera) | Khác với việc chỉ mở app camera hệ thống qua Intent phù hợp. |
| **Gắn vị trí gần đúng** khi người dùng chọn | `ACCESS_COARSE_LOCATION` và yêu cầu runtime | Không nên mặc định bắt buộc GPS | Vị trí gần đúng có thể dùng nhiều nguồn; vẫn cần xử lý khi vị trí không sẵn có. |
| **Vị trí chính xác** nếu có nhu cầu nghiệp vụ rõ ràng | `ACCESS_FINE_LOCATION` cùng `ACCESS_COARSE_LOCATION` khi yêu cầu chính xác trên Android 12+ | GPS có thể là một nguồn nhưng không phải lúc nào cũng bắt buộc | Người dùng có thể chỉ cho phép vị trí gần đúng; cần đường đi thay thế. |
| **Hiện thông báo không được miễn trừ** | `POST_NOTIFICATIONS` và yêu cầu runtime từ Android 13 (API 33) | Không yêu cầu phần cứng chuyên biệt | Không đòi quyền thông báo chỉ để chạy WorkManager. |
| **Ghi âm** nếu người dùng bật tính năng đó | `RECORD_AUDIO` và yêu cầu runtime | `android.hardware.microphone` tùy mức độ bắt buộc | Đừng xin microphone cho chức năng chỉ chụp ảnh tĩnh. |

Các quyền Bluetooth, NFC, vị trí nền, truy cập toàn bộ tệp hoặc báo thức chính xác **không thuộc mặc định** của một ứng dụng ghi chú. Chỉ thêm khi có chức năng, API và lý do rõ ràng.

**Nguyên tắc quyền tối thiểu:** nếu tính năng có thể triển khai bằng Photo Picker, Storage Access Framework hoặc một API giao quyền truy cập theo thao tác người dùng, ưu tiên phạm vi truy cập hẹp đó. Dùng `MANAGE_EXTERNAL_STORAGE` hay quyền đọc toàn thư viện để chọn một ảnh đơn lẻ là không phù hợp.

## 4. Vị trí của khai báo trong AndroidManifest.xml

Các thẻ `<uses-permission>` và `<uses-feature>` là **phần tử con trực tiếp của `<manifest>`**, thường đặt trước `<application>`. Chúng không nằm trong `<activity>` hoặc `<service>`.

Ví dụ rút gọn cho ứng dụng ghi chú có đồng bộ, chụp ảnh tùy chọn và thông báo:

```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <!-- Đồng bộ dữ liệu: không yêu cầu hộp thoại runtime. -->
    <uses-permission android:name="android.permission.INTERNET" />

    <!-- Chỉ cần nếu app tự truy cập camera, ví dụ qua CameraX. -->
    <uses-permission android:name="android.permission.CAMERA" />

    <!-- Thông báo ứng dụng: cần xử lý runtime trên Android 13+. -->
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />

    <!-- Camera là chức năng tùy chọn, không loại thiết bị không có camera. -->
    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />
    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />
    <uses-feature
        android:name="android.hardware.camera.autofocus"
        android:required="false" />

    <application
        android:label="@string/app_name"
        android:theme="@style/Theme.FieldNotes">
        <!-- Activity và các thành phần khác của ứng dụng. -->
    </application>
</manifest>
```

Trong ví dụ, `@string/app_name` và `@style/Theme.FieldNotes` là tài nguyên **giả định đã tồn tại** trong dự án; tên phải thay theo tài nguyên thực tế. `<application>` được rút gọn để tập trung vào permission và feature; một app thật phải khai báo các thành phần phù hợp với cấu hình của dự án.

Nếu ứng dụng **không thực hiện chụp ảnh trực tiếp**, hãy bỏ `CAMERA` và feature camera khỏi ví dụ. Nếu không dùng thông báo, bỏ `POST_NOTIFICATIONS`. Việc chỉ có nút đính kèm ảnh bằng Photo Picker không tự tạo nhu cầu có quyền camera.

### Một biến thể cho vị trí

Nếu người dùng chỉ cần địa điểm gần đúng để gắn thẻ ghi chú:

```xml
<uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
```

Nếu tính năng cốt lõi bắt buộc phải có GPS, có thể khai báo rõ:

```xml
<uses-feature
    android:name="android.hardware.location.gps"
    android:required="true" />
```

Nhưng nếu **vị trí chỉ là tùy chọn**, không khai báo GPS là bắt buộc; trường hợp thực sự sử dụng tính năng GPS không bắt buộc có thể đặt `android:required="false"`. Quyền vị trí và GPS không tương đương nhau: GPS là một nguồn xác định vị trí, còn vị trí gần đúng có thể khả dụng trên thiết bị không có GPS. Chỉ dùng `required="true"` khi ứng dụng thực sự không thể cung cấp mục đích chính nếu thiếu tính năng đó.

## 5. `android:required` và việc lọc thiết bị trên Google Play

Hai cách khai báo sau có ý nghĩa phân phối khác nhau:

```xml
<!-- Ứng dụng không có giá trị sử dụng khi thiếu NFC. -->
<uses-feature
    android:name="android.hardware.nfc"
    android:required="true" />

<!-- Ứng dụng vẫn sử dụng được nếu không có microphone. -->
<uses-feature
    android:name="android.hardware.microphone"
    android:required="false" />
```

Trong `<uses-feature>`, `android:required` mặc định là `true` nếu bỏ trống. Trên Google Play, feature bắt buộc là một trong các điều kiện lọc thiết bị tương thích. Vì vậy, phải chủ động gắn `required="false"` cho tính năng tùy chọn.

**Điểm tinh vi:** Google Play có thể **suy ra yêu cầu phần cứng** từ một số quyền được khai báo. Ví dụ, permission liên quan camera có thể khiến cửa hàng xem camera là điều kiện tương thích nếu không được khai báo feature tương ứng rõ ràng. Khi camera không bắt buộc, hãy khai báo đúng các feature camera liên quan với `required="false"` để không vô tình hạn chế thiết bị. Với ứng dụng dùng camera nhưng không cần lấy nét tự động, có thể làm rõ thêm:

```xml
<uses-feature
    android:name="android.hardware.camera"
    android:required="false" />
<uses-feature
    android:name="android.hardware.camera.autofocus"
    android:required="false" />
```

`android.hardware.camera` biểu thị camera hướng sau trong hệ thống feature truyền thống, còn `android.hardware.camera.any` nói chung về khả năng có camera. Hãy dùng tên feature đúng với ràng buộc kỹ thuật thật của ứng dụng và kiểm tra tập feature/thiết bị tương thích sau khi build. Đặt `required="false"` **không bảo đảm** một API camera hoạt động trên thiết bị không có camera; nó chỉ tránh tuyên bố phần cứng đó là yêu cầu cài đặt.

### Manifest không phải nguồn quyết định duy nhất

Khả năng phát hành còn phụ thuộc những yếu tố khác như `minSdk`, ABI, screen/device form factor, quy định phiên bản Android và các bộ lọc trong Google Play Console. `uses-feature` chỉ là một phần của câu chuyện phân phối. Ngoài ra, Android có thể cho phép cài trực tiếp một APK trong điều kiện khác với bộ lọc tương thích của Google Play; do đó vẫn cần kiểm tra phần cứng **lúc chạy**.

## 6. Quyền normal, runtime và các loại quyền đặc biệt

Không phải quyền nào trong Manifest cũng mở hộp thoại:

| Nhóm | Cơ chế điển hình | Ví dụ | Việc cần làm |
|---|---|---|---|
| **Normal permission** | Hệ thống cấp theo quá trình cài đặt khi được khai báo | `INTERNET`, `ACCESS_NETWORK_STATE` | Khai báo khi cần; không gọi runtime permission dialog cho `INTERNET`. |
| **Dangerous/runtime permission** | Với Android 6.0+ và app nhắm SDK tương ứng, cần xin lúc chạy | `CAMERA`, `RECORD_AUDIO`, vị trí | Khai báo Manifest, kiểm tra trạng thái, xin đúng lúc, xử lý từ chối/thu hồi. |
| **Special app access / quyền có cơ chế riêng** | Nhiều trường hợp yêu cầu luồng cài đặt và kiểm tra riêng | Quyền truy cập toàn bộ tệp, vẽ trên ứng dụng khác, báo thức chính xác | Không giả định `RequestPermission` thông thường giải quyết được. |
| **Quyền có điều kiện theo phiên bản** | Cách cấp và phạm vi thay đổi theo API level | `POST_NOTIFICATIONS` từ API 33, nhóm Bluetooth gần trên API 31+ | Phân nhánh và kiểm thử theo thiết bị, API, `targetSdk`. |

Ví dụ, `POST_NOTIFICATIONS` là quyền runtime đối với thông báo không được miễn trừ trên Android 13+; ở phiên bản thấp hơn, ứng dụng không gọi hộp thoại runtime cho quyền này. Đối với Android 13+, thời điểm và hành vi hiển thị hộp thoại còn chịu ảnh hưởng của phiên bản `targetSdk` và trạng thái quyền. Luôn đọc và kiểm tra hành vi theo API mục tiêu của ứng dụng.

Quyền vị trí phải bám nhu cầu chính xác thực sự. Trên Android 12+ (API 31+), khi cần yêu cầu **vị trí chính xác**, ứng dụng phải tuân theo cơ chế yêu cầu phù hợp cho cả `ACCESS_FINE_LOCATION` và `ACCESS_COARSE_LOCATION`; người dùng có thể chỉ chọn vị trí gần đúng. Không thiết kế logic ép người dùng bật vị trí chính xác để dùng một chức năng vốn chỉ cần vị trí gần đúng.

Quyền có thể được thu hồi trong Settings hoặc bị hệ thống đặt lại theo điều kiện của phiên bản Android. Vì thế, **kiểm tra lại trước khi truy cập** thay vì lưu mãi một cờ Boolean như `permissionGranted = true` trong ViewModel.

## 7. Quy trình yêu cầu quyền phù hợp với chức năng

Một luồng người dùng tốt bắt đầu khi họ **chủ động mở tính năng cần quyền**:

```mermaid
flowchart TD
    A[Người dùng nhấn Chụp ảnh] --> B{Thiết bị có camera?}
    B -- Không --> C[Ẩn hoặc vô hiệu hóa chức năng; gợi ý chọn ảnh]
    B -- Có --> D{Đã có quyền CAMERA?}
    D -- Có --> E[Mở chức năng chụp ảnh]
    D -- Chưa --> F[Giải thích ngắn lý do cần camera rồi yêu cầu quyền]
    F --> G{Người dùng cho phép?}
    G -- Có --> E
    G -- Không --> H[Thông báo không thể chụp; vẫn cho phép chọn ảnh]
```

Thứ tự thực hành:

1. **Kiểm tra năng lực thiết bị** trước, nhất là khi feature được khai báo tùy chọn.
2. **Kiểm tra quyền hiện tại** bằng API phù hợp (`ContextCompat.checkSelfPermission`).
3. **Xin quyền tại thời điểm sử dụng** (đối với dangerous permission), qua Activity Result API. Có thể giải thích ngắn trước khi hỏi nếu người dùng chưa rõ lý do.
4. **Phản hồi theo kết quả**: chỉ chạy tính năng được bảo vệ khi quyền đã cấp; khi từ chối, cung cấp phương án khác nếu có.
5. **Kiểm tra lại sau thay đổi vòng đời** trước lần truy cập tiếp theo; đừng mặc định quyết định cấp quyền có hiệu lực mãi mãi.

`ActivityCompat.shouldShowRequestPermissionRationale(...)` có thể giúp quyết định khi nào nên trình bày giải thích, nhưng kết quả `false` **không chỉ có nghĩa** người dùng đã chọn “không hỏi lại”; nó cũng có thể xảy ra trước lần xin quyền đầu tiên. Không suy luận trạng thái một cách máy móc. Nếu hệ thống không còn hiện hộp thoại sau nhiều lần từ chối, có thể hướng dẫn người dùng tự mở phần quyền ứng dụng trong Settings khi thật sự cần; không ép hoặc lặp yêu cầu liên tục.

## 8. Ví dụ Kotlin và Jetpack Compose: chụp ảnh là chức năng tùy chọn

Giả sử app sử dụng CameraX ở một màn hình khác. Mẫu sau **chỉ điều phối việc kiểm tra năng lực và yêu cầu quyền**, chưa triển khai pipeline camera. Dự án cần AndroidX Activity Compose, Core và Compose Material 3 tương ứng:

```kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun CameraAction(
    onOpenCamera: () -> Unit,
    onChooseExistingPhoto: () -> Unit
) {
    val context = LocalContext.current
    val hasCamera = context.packageManager.hasSystemFeature(
        PackageManager.FEATURE_CAMERA_ANY
    )
    var permissionDenied by rememberSaveable { mutableStateOf(false) }

    val cameraPermissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted ->
        permissionDenied = !granted
        if (granted) onOpenCamera()
    }

    Column {
        if (hasCamera) {
            Button(onClick = {
                val granted = ContextCompat.checkSelfPermission(
                    context,
                    Manifest.permission.CAMERA
                ) == PackageManager.PERMISSION_GRANTED

                if (granted) {
                    onOpenCamera()
                } else {
                    cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
                }
            }) {
                Text("Chụp ảnh")
            }

            if (permissionDenied) {
                Text("Chưa được cấp quyền camera. Bạn vẫn có thể chọn ảnh.")
            }
        } else {
            Text("Thiết bị không có camera phù hợp.")
        }

        Button(onClick = onChooseExistingPhoto) {
            Text("Chọn ảnh có sẵn")
        }
    }
}
```

**Giải thích:** `hasSystemFeature` giúp quyết định có hiển thị nút camera hay không. `checkSelfPermission` xác nhận quyền hiện tại. `rememberLauncherForActivityResult` liên kết yêu cầu quyền với vòng đời Activity Result, còn `onOpenCamera` chỉ được gọi khi đã có quyền. Nếu người dùng từ chối hoặc máy không có camera, chức năng **chọn ảnh** vẫn hoạt động. Khai báo `required="false"` cho các feature camera liên quan trong Manifest cần đi kèm kiểm tra quyền này, đặc biệt khi phân phối qua Google Play.

Trong ứng dụng thật, cần xử lý bổ sung lỗi mở camera, khả năng camera đang bị tiến trình khác chiếm, chuyển giữa các trạng thái vòng đời, camera bị vô hiệu hóa bởi cài đặt quyền riêng tư và khả năng phần cứng thay đổi. Không nên để callback của Compose mặc định rằng `onOpenCamera()` chắc chắn luôn thành công.

**Không gọi `cameraPermissionLauncher.launch(...)` trong phần thân Composable** vì recomposition có thể xảy ra nhiều lần. Ở đây việc yêu cầu quyền được kích hoạt bằng sự kiện `Button.onClick`, và phản hồi được nhận trong callback đã đăng ký.

## 9. Chọn ảnh có sẵn: Photo Picker thay cho quyền đọc thư viện rộng

Nếu ứng dụng chỉ cần người dùng chọn ảnh từ thư viện, Android Photo Picker cho phép nhận **URI của nội dung người dùng chọn** mà không đòi quyền đọc toàn bộ thư viện. Ví dụ với AndroidX Activity Result API:

```kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun PickNotePhoto(onPicked: (Uri) -> Unit) {
    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri != null) onPicked(uri)
    }

    Button(onClick = {
        picker.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }) {
        Text("Đính kèm ảnh từ thư viện")
    }
}
```

Khi `uri == null`, người dùng có thể đã đóng picker mà không chọn ảnh; đó là kết quả hợp lệ, không nên xem như lỗi quyền. Việc đọc nội dung URI thực hiện qua `ContentResolver` theo quyền được cấp cho ảnh đó. Nếu cần xử lý ảnh sau khi công việc nền chạy hoặc sau khi khởi động lại, cần thiết kế vòng đời quyền truy cập URI đúng với hợp đồng API đang dùng, hoặc **sao chép tệp được chọn vào bộ nhớ riêng của ứng dụng** khi thích hợp.

Các phiên bản Android và AndroidX có thể dùng cơ chế picker hoặc fallback khác nhau. Không vì vậy mà thêm `READ_MEDIA_IMAGES` cho mọi ứng dụng: chỉ khai báo quyền truy cập phương tiện rộng khi nghiệp vụ thực sự cần và cách truy cập được Android hỗ trợ.

## 10. Quyền vị trí: chính xác, gần đúng và khi chạy nền

Với ứng dụng ghi chú thực địa, người dùng có thể muốn gắn khu vực gần đúng vào ghi chú. Nếu vậy, thường chỉ cần `ACCESS_COARSE_LOCATION`. Nếu nghiệp vụ yêu cầu tọa độ có độ chính xác cao hơn, cân nhắc `ACCESS_FINE_LOCATION` theo nhu cầu thật và giải thích cho người dùng.

Ví dụ Manifest cho tính năng vị trí chính xác (chỉ sử dụng **khi thực sự có chức năng** này):

```xml
<uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
```

Trên Android 12+ khi xin vị trí chính xác, ứng dụng cần yêu cầu quyền vị trí theo cơ chế dành cho cả coarse và fine; hệ thống cho phép người dùng chọn **Approximate** thay vì **Precise**. Nếu được cấp coarse nhưng không được cấp fine, có thể tiếp tục chức năng không đòi tọa độ chính xác.

| Khả năng và trạng thái | Hành vi mong muốn |
|---|---|
| Đã cấp vị trí gần đúng, người dùng gắn thẻ khu vực | Sử dụng độ chính xác được cấp; tránh hiển thị vị trí như thể chính xác tới từng mét. |
| Đã cấp vị trí chính xác, chức năng thực sự cần | Truy vấn vị trí theo API và phạm vi cho phép; vẫn xử lý lỗi hoặc kết quả không có vị trí. |
| Người dùng từ chối quyền | Cho phép nhập địa điểm thủ công hoặc bỏ qua thẻ vị trí. |
| GPS hoặc dịch vụ vị trí không khả dụng | Thông báo trạng thái, cung cấp đường đi thay thế; không coi permission được cấp là bảo đảm có tọa độ. |

`ACCESS_BACKGROUND_LOCATION` là phạm vi quyền riêng, nhạy cảm hơn nhiều so với truy cập khi người dùng đang tương tác với màn hình. Không thêm nó chỉ vì ứng dụng có WorkManager hoặc cần đồng bộ ghi chú ở nền. Đồng bộ bản ghi Room qua mạng **không đồng nghĩa** theo dõi vị trí nền. Nếu thực sự cần thu thập vị trí khi ứng dụng không hiển thị, phải thiết kế luồng yêu cầu riêng theo phiên bản Android và tuân thủ các hạn chế, chính sách phân phối liên quan.

## 11. Quyền khác theo phiên bản Android: không khai báo theo thói quen

Một vài ví dụ cần phân biệt:

| Nhu cầu cụ thể | Điều cần biết |
|---|---|
| Thông báo trên Android 13+ | Với thông báo không được miễn trừ, cần khai báo `POST_NOTIFICATIONS` và xử lý quyền runtime. Các phiên bản thấp hơn không dùng cùng hộp thoại này. |
| Truy cập ảnh/video trong thư viện | Android 13 có các quyền phương tiện như `READ_MEDIA_IMAGES` và `READ_MEDIA_VIDEO` cho trường hợp thực sự cần đọc rộng. Android 14 bổ sung cơ chế truy cập ảnh/video do người dùng chọn với quyền tương ứng. Nếu chỉ chọn vài ảnh, ưu tiên Photo Picker. |
| Kết nối hoặc quét Bluetooth trên Android 12+ | Tùy thao tác và SDK, có thể cần `BLUETOOTH_SCAN`, `BLUETOOTH_CONNECT` cùng cơ chế runtime; không mặc định xin vị trí nếu chức năng Bluetooth không cần. |
| Dùng cảm biến NFC | Xem xét `android.permission.NFC` và `android.hardware.nfc` khi thực sự đọc/ghi NFC. Quyết định `required` dựa trên ứng dụng có chạy được khi thiếu NFC không. |
| Ghi âm hoặc video có âm thanh | `RECORD_AUDIO` là quyền nhạy cảm, phải xin đúng lúc nếu app tự thu âm; không khai báo chỉ vì thiết bị có microphone. |
| Đọc thư viện theo cách cũ trên các API cũ | Chỉ thêm quyền cũ và giới hạn SDK khi có đường đi tương thích thực tế cần thiết; không sao chép `READ_EXTERNAL_STORAGE` vào mọi ứng dụng mới. |

**Về `android:maxSdkVersion`:** `<uses-permission>` có thể dùng thuộc tính này để giới hạn những phiên bản Android mà ứng dụng tuyên bố cần một quyền. Ví dụ chỉ để minh họa cú pháp trong nhánh hỗ trợ legacy:

```xml
<!-- Chỉ dùng nếu có đường truy cập ảnh cũ cần quyền này trên API <= 32. -->
<uses-permission
    android:name="android.permission.READ_EXTERNAL_STORAGE"
    android:maxSdkVersion="32" />
```

Điều đó **không phải** cách tự động cấp quyền trên Android cũ, không mở rộng được API mới, và không cần thiết nếu ứng dụng chỉ dùng Photo Picker phù hợp. Quyết định chính xác phải dựa trên thư viện và luồng truy cập thực tế của dự án.

Các hành vi permission phụ thuộc cả **API thiết bị** lẫn **`targetSdk`/thư viện**. Khi nâng phiên bản mục tiêu phát hành, cần chạy lại ma trận kiểm thử thay vì giả định mọi hộp thoại và cơ chế cấp quyền vẫn như cũ.

## 12. Liên hệ với WorkManager, Room và quy trình đồng bộ offline

Trong ứng dụng lưu ghi chú offline:

1. Người dùng viết ghi chú; dữ liệu được lưu vào **Room** trong bộ nhớ ứng dụng. Không cần xin quyền đọc bộ nhớ công khai vì chỉ sử dụng database riêng.
2. Khi cần đẩy ghi chú lên server, ứng dụng có thể sử dụng **WorkManager** với điều kiện có mạng, ví dụ `NetworkType.CONNECTED`.
3. Tác vụ đồng bộ dùng quyền `INTERNET` theo Manifest để gọi API, và phải xử lý lỗi mạng, xác thực, trùng lặp, retry. Điều kiện có mạng không bảo đảm request sẽ thành công.
4. Nếu muốn thông báo cho người dùng sau khi đồng bộ, phân biệt nhu cầu gửi thông báo với bản thân việc chạy Worker. Chỉ xin `POST_NOTIFICATIONS` khi chức năng hiển thị thông báo tương ứng đòi quyền theo phiên bản thiết bị.

Minh họa cách đặt ràng buộc mạng của một request WorkManager:

```kotlin
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

// Trong lớp điều phối thích hợp, đã có Context 'context'
// và một SyncNotesWorker được định nghĩa trong project:
val constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()

val syncRequest = OneTimeWorkRequestBuilder<SyncNotesWorker>()
    .setConstraints(constraints)
    .build()

WorkManager.getInstance(context).enqueue(syncRequest)
```

Ví dụ này không phải triển khai toàn bộ Worker và không cần camera, microphone hoặc vị trí. WorkManager chọn thời điểm thực thi theo ràng buộc và chính sách lập lịch; quyền `INTERNET` chỉ cho phép tạo kết nối mạng, **không** đảm bảo công việc có mạng tại mọi thời điểm.

Nếu một tác vụ cần **foreground service** và truy cập tài nguyên nhạy cảm ở nền, còn phải xét các loại foreground service, quyền tương ứng, hạn chế khởi chạy theo API/targetSdk và trạng thái người dùng. Không sử dụng foreground service chỉ để tránh thiết kế WorkManager đúng cho đồng bộ trì hoãn được.

## 13. Kiểm tra Merged Manifest trước khi phát hành

Ứng dụng Android thường có nhiều nguồn Manifest: main source set, product flavor, build type và thư viện phụ thuộc. Build tools **hợp nhất** chúng thành Manifest cuối cùng. Vì vậy, quyền thực sự có trong APK/AAB có thể khác với nội dung bạn tự nhập trong `src/main/AndroidManifest.xml`.

Ví dụ, một thư viện SDK có thể đóng góp quyền hoặc feature vào Manifest. Cần kiểm tra kết quả cuối cùng và tìm nguồn gốc khai báo trước khi quyết định giữ hay gỡ.

Quy trình:

1. Trong Android Studio, mở `AndroidManifest.xml` và dùng tab **Merged Manifest** của biến thể build đang xem. Xác nhận quyền, feature, `required`, `maxSdkVersion` và nguồn đóng góp.
2. Kiểm tra cấu hình build flavor/debug/release nếu dự án có nhiều biến thể. Một quyền chỉ dùng ở debug không nên vô tình xuất hiện trong bản release.
3. Đối chiếu các quyền được hợp nhất với **chức năng đã triển khai thật**, đặc biệt quyền nhạy cảm. Nếu có quyền ngoài dự kiến, tìm thành phần thư viện đóng góp và đánh giá có cần cấu hình lại merger hoặc thư viện hay không.
4. Kiểm tra gói cuối cùng trước khi đưa lên Google Play; chú ý danh sách thiết bị tương thích và các yêu cầu khai báo/chính sách đối với quyền nhạy cảm nếu áp dụng.

**Không xóa quyền theo cách mù quáng** vì một thư viện có thể đang cần nó cho chức năng thực tế. Xóa quyền cũng không thay thế việc xóa mã gọi API hoặc thiết kế lại luồng chức năng. Ngược lại, nếu SDK chỉ dùng một phần tùy chọn, cấu hình build và manifest merger có thể giúp giữ danh sách quyền đúng nhu cầu.

### `minSdk`, `targetSdk` và `compileSdk` không phải `uses-feature`

| Thiết lập | Vai trò chính |
|---|---|
| `minSdk` | Mức Android tối thiểu mà ứng dụng hỗ trợ. |
| `targetSdk` | Phiên bản Android mà ứng dụng tuyên bố nhắm tới; ảnh hưởng đến nhiều hành vi tương thích và permission. |
| `compileSdk` | Bộ API Android dùng để biên dịch mã nguồn. |
| `<uses-feature>` | Công bố yêu cầu hoặc khả năng phần cứng/phần mềm ảnh hưởng đến tương thích thiết bị. |

Không dùng `minSdk` để thể hiện ứng dụng cần camera; không dùng `uses-feature` để cấp quyền camera. Mỗi cơ chế trả lời một câu hỏi khác nhau.

## 14. Kiểm thử trên thiết bị và emulator

Không chỉ kiểm tra rằng một nút hoạt động khi mọi quyền đã được cấp. Hãy thử **cả trạng thái thiếu phần cứng lẫn thiếu quyền**, đồng thời xác nhận những chức năng khác vẫn dùng được.

| Kịch bản | Thao tác kiểm thử | Kết quả cần thấy |
|---|---|---|
| Thiết bị có camera, chưa cấp `CAMERA` | Nhấn **Chụp ảnh** lần đầu | Hệ thống có thể hiển thị yêu cầu quyền theo điều kiện phiên bản; không mở camera trước khi được cấp. |
| Người dùng từ chối `CAMERA` | Chọn **Không cho phép** | Ứng dụng không crash; có giải thích phù hợp và vẫn cho chọn ảnh từ thư viện. |
| Thiết bị/emulator không có camera phù hợp | Mở màn hình đính kèm ảnh | Không giả định camera có sẵn; vẫn có phương án thay thế khi hỗ trợ. |
| Đã cấp quyền rồi thu hồi trong Settings | Quay lại ứng dụng và nhấn **Chụp ảnh** | Ứng dụng kiểm tra lại và không truy cập camera khi thiếu quyền. |
| Từ chối vị trí | Gắn vị trí cho ghi chú | Có thể bỏ qua hoặc nhập địa điểm thủ công; không chặn lưu ghi chú. |
| Không có mạng | Lưu ghi chú và tạo công việc đồng bộ | Dữ liệu vẫn lưu trong Room; công việc có điều kiện mạng không đồng nghĩa đồng bộ tức thì. |
| Android 13+ chưa cấp thông báo | Thử chức năng thông báo | Có xử lý quyền theo OS và trạng thái; việc ghi/lưu đồng bộ không bị phụ thuộc sai vào quyền thông báo. |
| Bản build release | Xem **Merged Manifest** và khả năng Play phân phối | Quyền và feature khớp chức năng, không chặn thiết bị vì tính năng tùy chọn. |

Một số lệnh ADB hữu ích khi bạn có thiết bị/emulator và package name cụ thể:

```bash
# Liệt kê các feature mà thiết bị báo cáo.
adb shell pm list features

# Xem chi tiết gói đã cài, gồm các mục liên quan permissions.
adb shell dumpsys package com.example.fieldnotes

# Minh họa thu hồi quyền camera đã cấp, khi API/trạng thái gói cho phép.
adb shell pm revoke com.example.fieldnotes android.permission.CAMERA
```

Thay `com.example.fieldnotes` bằng application ID thật. Lệnh thu hồi quyền chỉ dùng trong môi trường kiểm thử được phép, và có thể không thành công nếu app chưa khai báo/chưa được cấp quyền hoặc điều kiện thiết bị không phù hợp. Lệnh `pm list features` xem khả năng phần cứng do hệ thống công bố; nó không chứng minh tất cả thiết bị ngoại vi đang hoạt động đúng ở thời điểm chạy.

Để đo chất lượng trải nghiệm, kiểm tra cả thời điểm ứng dụng hiện hộp thoại quyền, việc người dùng quay lại màn hình, thông báo lỗi khi từ chối và trạng thái dữ liệu trong ViewModel sau khi Activity được tạo lại. Không để yêu cầu permission bị phát lại ngoài ý muốn do Compose recomposition.

## 15. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách chỉnh |
|---|---|---|
| App không hiển thị trên Play ở một số thiết bị thiếu camera | Camera hoặc autofocus vô tình được khai báo/suy ra là **required** | Đối chiếu Merged Manifest và các feature được suy ra, đặt `required="false"` đúng với tính năng tùy chọn. |
| Có `CAMERA` trong Manifest nhưng chức năng không mở được | Chưa xin quyền runtime, quyền bị thu hồi hoặc camera không khả dụng | Kiểm tra hardware/permission, xử lý Activity Result và lỗi mở camera. |
| App hỏi quyền camera dù chỉ chọn ảnh có sẵn | Chọn API quá rộng hoặc sao chép permission không cần thiết | Dùng Photo Picker; bỏ quyền không còn phục vụ chức năng. |
| Kết nối mạng thất bại dù đã có `INTERNET` | Không có mạng, sai endpoint, lỗi TLS, token hoặc server | Kiểm tra lỗi kết nối thực tế; quyền chỉ cho phép dùng mạng. |
| Đồng bộ bị treo khi offline | Chưa xử lý điều kiện mạng hoặc retry đúng | Dùng WorkManager/Constraints, lưu dữ liệu trong Room, phân loại lỗi tạm thời. |
| Xin quyền thông báo ở mọi API | Không phân biệt cách cấp quyền theo phiên bản Android | Xử lý theo OS API level và trạng thái thực tế. |
| Người dùng đã từ chối vẫn thấy màn hình trống | UI phụ thuộc hoàn toàn một khả năng tùy chọn | Thêm trạng thái giải thích và đường đi không cần quyền/phần cứng. |
| Manifest nguồn trông đúng nhưng APK có quyền lạ | Thư viện hoặc biến thể build đóng góp quyền | Kiểm tra Merged Manifest, xác định thư viện/variant nguồn. |

## 16. Bài tập thực hành

### Bài 1 — Quyền tối thiểu cho ứng dụng ghi chú

Một ứng dụng cho phép người dùng soạn văn bản lưu bằng Room, đồng bộ khi có mạng và **chọn ảnh có sẵn qua Photo Picker**. Ứng dụng không trực tiếp chụp ảnh, không thu âm, không lấy vị trí và không hiển thị thông báo.

Hãy quyết định:

1. Những permission nào cần thiết cho ba chức năng nói trên?
2. Có cần `CAMERA`, `READ_MEDIA_IMAGES`, `MANAGE_EXTERNAL_STORAGE` hoặc `POST_NOTIFICATIONS` không?
3. Có cần khai báo camera là feature bắt buộc trên Play không?

### Bài 2 — Camera chỉ có trên một số thiết bị

Một ứng dụng ghi chú có nút **Chụp ảnh** tùy chọn qua CameraX, nhưng vẫn dùng đầy đủ các chức năng ghi chú khi không có camera.

1. Viết `<uses-permission>` và `<uses-feature>` liên quan.
2. Mô tả xử lý tại thời điểm người dùng nhấn nút khi quyền đã cấp, chưa cấp, hoặc thiết bị thiếu camera.
3. Giải thích vì sao chỉ khai báo `android:required="false"` là chưa đủ để tính năng camera hoạt động.

### Bài 3 — Vị trí và đồng bộ khi offline

Ứng dụng giao hàng ghi địa điểm **gần đúng** của điểm giao khi tài xế chủ động nhấn **Gắn vị trí**. Sau đó đơn hàng được lưu trong Room và đẩy lên máy chủ qua WorkManager khi có kết nối. Nếu không lấy được vị trí, người dùng được nhập địa chỉ bằng tay.

1. Cần quyền vị trí nào cho bước gắn vị trí gần đúng?
2. Có bắt buộc phải có GPS và `ACCESS_BACKGROUND_LOCATION` không?
3. Quyền nào phục vụ gọi API đồng bộ, và WorkManager giải quyết phần nào?

### Bài 4 — Phát hiện lỗi cấu hình

Xét Manifest rút gọn:

```xml
<uses-permission android:name="android.permission.CAMERA" />
<uses-feature android:name="android.hardware.camera" />
```

Sản phẩm lại mô tả rằng camera chỉ là tiện ích tùy chọn. Hãy nêu **ít nhất hai vấn đề** có thể phát sinh khi phát hành hoặc khi chạy, rồi đề xuất cách sửa ở Manifest và Kotlin.

### Gợi ý tự đối chiếu

**Bài 1.** Room trong bộ nhớ riêng không cần quyền lưu trữ công khai. Đồng bộ cần `INTERNET` (và `ACCESS_NETWORK_STATE` nếu app tự truy vấn trạng thái mạng qua API cần quyền đó). Photo Picker chọn ảnh người dùng cấp quyền truy cập theo phạm vi ảnh cụ thể, thông thường không cần bốn quyền được hỏi. Nếu không dùng camera, cũng không cần công bố camera là tính năng bắt buộc.

**Bài 2.** Khai báo `CAMERA`; camera là tính năng tùy chọn nên dùng feature tương ứng như `android.hardware.camera.any` với `required="false"`, đồng thời kiểm tra các feature camera liên quan được suy ra ở Merged Manifest/Play. Lúc chạy, kiểm tra phần cứng, quyền, xin quyền khi cần và chỉ gọi API chụp sau khi được cấp. `required="false"` chỉ là tín hiệu tương thích thiết bị; nó không tự tạo camera hoặc cấp quyền.

**Bài 3.** `ACCESS_COARSE_LOCATION` có thể đáp ứng nhu cầu vị trí gần đúng. Không mặc định bắt buộc GPS; không cần quyền vị trí nền chỉ để đồng bộ ghi chú. `INTERNET` phục vụ gọi server; WorkManager với ràng buộc kết nối giúp lên lịch đồng bộ khi có điều kiện. Khi vị trí bị từ chối, vẫn cho nhập địa chỉ thủ công.

**Bài 4.** `<uses-feature android:name="android.hardware.camera" />` mặc định `required="true"`, có thể khiến Google Play lọc thiết bị không có camera sau; quyền camera còn cần xử lý lúc chạy. Nếu camera thật sự tùy chọn, đặt `required="false"` cho feature phù hợp và rà soát feature được suy ra; trong Kotlin kiểm tra `hasSystemFeature`, quyền đã cấp, trạng thái phần cứng và có fallback chọn ảnh.

## 17. Danh sách rà soát trước khi đóng bài

- [ ] Mỗi permission trong Merged Manifest đều có chức năng thật đang sử dụng.
- [ ] Quyền normal và quyền runtime được phân biệt; không gọi hộp thoại quyền cho `INTERNET`.
- [ ] Tính năng phần cứng tùy chọn được khai báo `required="false"` khi cần, không vô tình chặn thiết bị trên Play.
- [ ] Kiểm tra khả năng thiết bị và quyền ngay trước lúc truy cập; có cách xử lý khi thiếu hoặc bị từ chối.
- [ ] Khi có thể, dùng Photo Picker hoặc API cấp quyền truy cập hẹp thay cho quyền đọc toàn thư viện.
- [ ] Đã kiểm tra hành vi trên các API level mục tiêu, nhất là vị trí, Bluetooth, ảnh và thông báo.
- [ ] Đồng bộ ngoại tuyến có lưu trữ bền vững, ràng buộc mạng và xử lý lỗi phù hợp; không xin thêm quyền vị trí hay camera chỉ vì có Worker.
- [ ] Đã kiểm tra Merged Manifest cho biến thể release và đối chiếu thiết bị tương thích trước khi phát hành Google Play.

**Điểm cần nhớ:** `<uses-permission>` tuyên bố **loại tài nguyên được bảo vệ mà ứng dụng muốn truy cập**; `<uses-feature>` tuyên bố **khả năng thiết bị cần hoặc có thể được tận dụng**. Cả hai phải bắt nguồn từ chức năng thực tế, và vẫn cần kiểm tra khả năng sử dụng tại thời điểm chạy. Cách thiết kế này giúp ứng dụng Kotlin/Jetpack Compose hoạt động ổn định hơn trên nhiều thiết bị, tôn trọng lựa chọn quyền riêng tư của người dùng và tránh những ràng buộc phân phối không cần thiết.
