# Kiểm tra API availability và viết đường đi tương thích

## 1. Vì sao “SDK có API” chưa đủ để sử dụng?

Một ứng dụng di động có thể biên dịch thành công nhưng vẫn gặp lỗi khi mở trên thiết bị cũ, trên máy thiếu phần cứng, khi người dùng từ chối quyền hoặc khi hệ điều hành giới hạn tác vụ nền. Chẳng hạn, một ứng dụng giao hàng muốn quét mã kiện bằng camera: máy có thể không có camera thích hợp, camera bị chính sách thiết bị vô hiệu hóa, quyền chưa được cấp, hoặc thư viện quét chỉ hỗ trợ một phần phiên bản hệ điều hành mà sản phẩm dự định phát hành.

Trong chương **Dự án và SDK** của module **MOBILE_APPLICATION_DEVELOPMENT**, việc kiểm tra *API availability* giúp đội ngũ thiết kế, kiểm thử và phát hành trên **Android/iOS** có căn cứ. Việc này liên quan trực tiếp đến SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và quyết định dùng giải pháp đa nền tảng. Mục tiêu là xây dựng **đường đi tương thích**: nếu tính năng hiện đại sử dụng được thì khai thác; nếu không, người dùng vẫn có cách hoàn tất công việc trong giới hạn an toàn và nghiệp vụ.

Sau bài học, người học có thể:

- Phân biệt **API xuất hiện trong SDK**, **API tồn tại ở phiên bản hệ điều hành đang chạy**, **khả năng thực tế của thiết bị**, **quyền sử dụng**, **entitlement/chính sách** và **điều kiện vận hành**.
- Kiểm tra availability bằng Kotlin/Android SDK và Swift/iOS SDK mà không gọi nhầm API mới ở máy cũ.
- Thiết kế nhánh tương thích, phản hồi giao diện và lỗi có ý nghĩa thay vì để ứng dụng crash hoặc kẹt loading.
- Đóng gói phần khác biệt vào adapter để lớp nghiệp vụ hoạt động nhất quán trên Android/iOS, kể cả khi dùng Flutter, React Native hoặc Kotlin Multiplatform.
- Lập ma trận phiên bản thiết bị và kiểm thử được cả nhánh chính lẫn nhánh fallback trước khi phát hành.

## 2. Availability là tập hợp nhiều điều kiện độc lập

Để sử dụng một tính năng, cần đi qua nhiều lớp điều kiện:

| Lớp kiểm tra | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Compile-time availability** | SDK dùng để biên dịch có định nghĩa API không? Cấu hình build có cho gọi đúng không? | Biên dịch tham chiếu một class được thêm ở Android API mới hoặc iOS mới |
| **Runtime OS availability** | Phiên bản Android/iOS thực sự chạy có cung cấp API đó không? | Tính năng UI chỉ có từ iOS 16, notification channel từ Android 8.0/API 26 |
| **Hardware/device capability** | Máy có linh kiện/dịch vụ phù hợp và nó có sẵn sàng không? | Camera, NFC, BLE, sinh trắc học, GPS, bộ nhớ còn trống |
| **Permission và lựa chọn người dùng** | Ứng dụng đã khai báo đúng và được cấp quyền ở thời điểm cần dùng chưa? | Camera, vị trí, micro, Bluetooth, thông báo |
| **Entitlement/chính sách/phân phối** | App có được hệ điều hành/cửa hàng cho phép dùng khả năng đó trong tình huống hiện tại không? | App Group, background mode, SDK thiết bị, hạn chế theo loại ứng dụng |
| **Điều kiện vận hành** | Mạng, tài khoản, phiên đăng nhập, dịch vụ bên thứ ba và vòng đời app có cho phép hoàn tất việc không? | Yêu cầu đồng bộ chưa thể chạy khi offline hoặc app bị OS tạm dừng |

**Công thức tư duy:** một tính năng chỉ *khả dụng để thực thi lúc này* khi các điều kiện bắt buộc của chính tình huống ấy được thỏa mãn. Không phải mọi tính năng đều cần đủ sáu lớp: ví dụ, hiển thị dữ liệu offline không cần mạng đang hoạt động, trong khi gửi dữ liệu lên máy chủ cần mạng và quyền của tài khoản.

Ba cặp khái niệm rất dễ nhầm:

- **Có API không đồng nghĩa có phần cứng:** class dùng NFC có thể được biên dịch trên dự án nhưng thiết bị không có NFC.
- **Có phần cứng không đồng nghĩa được cấp quyền:** máy có camera nhưng người dùng có thể từ chối quyền; quyền có thể bị thu hồi khi app đang mở.
- **Đăng ký tác vụ nền không đồng nghĩa tác vụ đã chạy:** Android/iOS có quyền hoãn, giới hạn hoặc hủy công việc theo điều kiện hệ thống.

Khi đánh giá, hãy xác định **chức năng thực tế** trước, rồi mới chọn cách kiểm tra. Một lời gọi kiểm tra phiên bản OS riêng lẻ hiếm khi đủ cho mọi tính năng.

## 3. Từ yêu cầu sản phẩm đến hợp đồng khả năng

Trước khi viết điều kiện `if`, cần dịch mô tả tính năng thành những tình huống cụ thể. Ví dụ “Ứng dụng có thể gửi biên bản kèm ảnh” có thể được tách thành:

1. Người dùng chụp ảnh mới bằng camera.
2. Người dùng chọn ảnh đã có bằng bộ chọn hệ thống.
3. Ứng dụng lưu ảnh và bản ghi vào vùng lưu trữ được quản lý.
4. Ứng dụng gửi dữ liệu khi có mạng; nếu offline thì giữ hàng đợi.
5. UI xác nhận mốc **đã lưu cục bộ** hay **đã được máy chủ xác nhận**.

Năm yêu cầu trên có **điều kiện availability khác nhau**. Nếu không có camera, người dùng vẫn có thể chọn ảnh có sẵn hoặc nhập thông tin theo phương án nghiệp vụ cho phép. Nếu mất mạng, nên tiếp tục lưu offline. Nếu bộ lập lịch nền không thực thi ngay, phải phục hồi đồng bộ khi có điều kiện thay vì coi dữ liệu đã mất.

Lập danh mục trước khi code:

| ID | Chức năng | Điều kiện bắt buộc | Đường chính | Đường thay thế khi không khả dụng |
| --- | --- | --- | --- | --- |
| CAP-01 | Quét mã kiện | Có camera/thiết bị quét và quyền cần thiết | Quét trực tiếp | Nhập mã thủ công nếu quy trình chấp nhận |
| CAP-02 | Đính kèm ảnh bằng chứng | Có nguồn ảnh hợp lệ | Camera hoặc bộ chọn ảnh được hỗ trợ | Chọn ảnh từ hệ thống; nếu không thể thì thông báo giới hạn |
| CAP-03 | Xác thực sinh trắc học | Hỗ trợ sinh trắc học và đã đăng ký, quyền truy cập hợp lệ | Xác thực sinh trắc | Phương thức xác thực khác đã được hệ thống bảo mật chấp nhận |
| CAP-04 | Báo đơn mới | Dịch vụ push, cấu hình ứng dụng, sự cho phép của người dùng | Push notification | Hộp việc trong app cập nhật khi mở/làm mới |
| CAP-05 | Đồng bộ biên bản | Outbox bền vững, đường mạng và trạng thái tài khoản hợp lệ | Worker/đồng bộ được OS cho phép | Giữ pending và tiếp tục khi app hoạt động |
| CAP-06 | Đọc nhiệt độ từ cảm biến BLE | Thiết bị tương thích, quyền, giao thức, kết nối | Adapter BLE | Hướng dẫn kết nối lại hoặc quy trình đo thay thế đã phê duyệt |

**Định nghĩa điều kiện chặn:** nếu một chức năng bắt buộc không có fallback đáp ứng nghiệp vụ (ví dụ cần NFC chuyên biệt để xác thực vật lý), cần ghi rõ **“thiết bị/OS này không được hỗ trợ cho luồng đó”**. Không hạ thấp yêu cầu bảo mật hay giả mạo dữ liệu chỉ để duy trì hình thức giao diện.

## 4. Android: phân biệt compileSdk, minSdk, targetSdk và API runtime

### 4.1. Các phiên bản Android phục vụ mục đích khác nhau

| Thiết lập | Ý nghĩa | Có bảo đảm runtime hỗ trợ API mới? |
| --- | --- | --- |
| `compileSdk` | Bộ Android API dùng để **biên dịch** và kiểm tra mã | **Không**; máy chạy có thể cũ hơn |
| `minSdk` | API level thấp nhất ứng dụng tuyên bố hỗ trợ khi cài đặt | **Không**; chỉ cho biết ngưỡng thấp nhất |
| `targetSdk` | Mức Android mà ứng dụng tuyên bố hướng đến, ảnh hưởng một số hành vi và chính sách tương thích | **Không**; không nâng phiên bản OS thật |
| `Build.VERSION.SDK_INT` | API level của hệ điều hành trên thiết bị đang chạy | **Có thể dùng để chặn một lời gọi đòi API level cụ thể**, nhưng không kiểm tra phần cứng/quyền |
| `@RequiresApi` | Chú thích cho công cụ kiểm tra/lint rằng code yêu cầu ngưỡng API | **Không** thay thế kiểm tra runtime trước khi gọi |

Giả sử ứng dụng có `minSdk = 23` và dùng `compileSdk` đủ mới để tham chiếu `NotificationChannel` (được thêm ở API 26). Mã vẫn phải đi qua nhánh kiểm tra `SDK_INT >= 26` nếu có ý định chạy trên Android 6/API 23.

### 4.2. Gọi API mới trong một nhánh được bảo vệ

Ví dụ tạo **notification channel** trên Android 8.0/API 26 trở lên:

~~~kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

fun ensureOrdersChannel(context: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val manager = context.getSystemService(NotificationManager::class.java)
        val channel = NotificationChannel(
            "orders",
            "Thông báo đơn hàng",
            NotificationManager.IMPORTANCE_DEFAULT
        )
        manager.createNotificationChannel(channel)
    }
    // API < 26: Android không có NotificationChannel.
}
~~~

Ở phiên bản Android cũ hơn API 26, không gọi constructor hoặc phương thức mới. Ở phiên bản mới, tạo channel đúng lúc; việc tạo channel **không tự cấp quyền hiển thị thông báo** và không bảo đảm push đến nơi. Lớp gửi thông báo cần xử lý thêm runtime permission từ Android 13/API 33, quyền bật/tắt thông báo của người dùng và channel bị chặn.

Thêm một ví dụ minh họa vai trò của `@RequiresApi`:

~~~kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build
import androidx.annotation.RequiresApi

@RequiresApi(Build.VERSION_CODES.O)
private fun createOrdersChannel26(context: Context) {
    val channel = NotificationChannel(
        "orders",
        "Đơn mới",
        NotificationManager.IMPORTANCE_DEFAULT
    )
    context.getSystemService(NotificationManager::class.java)
        .createNotificationChannel(channel)
}

fun setupNotificationChannel(context: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        createOrdersChannel26(context)
    }
}
~~~

**Lưu ý:** việc một phương thức được chú thích `@RequiresApi` không tự chặn crash nếu người gọi bỏ qua kiểm tra. Bộ kiểm tra của Android Studio có thể chỉ ra nguy cơ gọi API sai ngưỡng; vẫn cần có test runtime ở thiết bị thấp hơn.

### 4.3. Ngoại lệ khi dùng thư viện tương thích

AndroidX có nhiều API tương thích giúp một thao tác hoạt động trên phạm vi OS rộng hơn. Tuy nhiên:

- Không có thư viện nào “biến” mọi API hệ điều hành mới thành API cũ.
- Một AndroidX API có thể chọn implementation khác ở từng OS, hoặc fallback có khả năng hạn chế.
- **Core library desugaring** hỗ trợ một tập API ngôn ngữ/thư viện Java trên nền tảng cũ; nó không bổ sung tùy ý camera, BLE, NFC hay API của framework Android.
- Có những API được phát hành qua **Android SDK Extensions** hoặc dịch vụ có thể cập nhật độc lập; chỉ đọc `SDK_INT` có thể không mô tả hết availability. Kiểm tra cơ chế availability riêng được tài liệu API đó yêu cầu.
- SDK dựa vào **Google Play services** không mặc định chạy trên mọi thiết bị Android; cần kiểm tra service availability và có đường thay thế nếu sản phẩm hỗ trợ máy không có dịch vụ đó.

Không thay guard bằng một nhận định chung “dùng AndroidX thì luôn chạy ở minSdk”. Cần kiểm tra **tính năng cụ thể**, phiên bản thư viện và thiết bị mục tiêu.

## 5. Android: capability và permission là kiểm tra tiếp theo

### 5.1. Camera có thể không tồn tại hoặc không sẵn sàng

Đoạn Kotlin sau phân biệt **không có camera** và **cần quyền** cho luồng chụp/preview trực tiếp:

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

enum class CameraGate {
    READY,
    NEEDS_PERMISSION,
    NO_CAMERA
}

fun inspectCamera(context: Context): CameraGate {
    val hasCamera = context.packageManager.hasSystemFeature(
        PackageManager.FEATURE_CAMERA_ANY
    )

    if (!hasCamera) return CameraGate.NO_CAMERA

    val granted = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED

    return if (granted) CameraGate.READY
           else CameraGate.NEEDS_PERMISSION
}
~~~

Đây là **đánh giá sơ bộ** cho việc sử dụng camera trực tiếp; trong dự án phải khai báo quyền `android.permission.CAMERA` khi API chụp yêu cầu quyền, sau đó yêu cầu quyền runtime theo quy tắc hệ điều hành. Camera vẫn có thể bị ứng dụng khác chiếm giữ, bị vô hiệu hóa hoặc không mở được: việc **mở camera thực tế** vẫn cần xử lý lỗi từ SDK. Nếu dùng công cụ chọn ảnh hệ thống, luồng đó có cơ chế truy cập khác và **không mặc nhiên cần quyền CAMERA**.

Khai báo optional hardware trong manifest cho ứng dụng có fallback, ví dụ:

~~~xml
<uses-permission android:name="android.permission.CAMERA" />
<uses-feature
    android:name="android.hardware.camera"
    android:required="false" />
~~~

Một số permission có thể khiến công cụ phân phối suy ra yêu cầu phần cứng; cần khai báo `uses-feature` và kiểm tra bộ lọc phân phối tương ứng để tránh vô tình loại máy không có camera trong khi app hỗ trợ nhập mã thủ công. Tùy tính năng, cần rà soát camera trước/sau, autofocus hoặc các capability chi tiết hơn; `FEATURE_CAMERA_ANY` chỉ trả lời có camera nào đó hay không.

### 5.2. Kiểm tra permission không đồng nghĩa được phép thực hiện mọi hành vi

Ví dụ Android 13/API 33 có runtime permission cho thông báo, nhưng trạng thái hiển thị cuối cùng còn liên quan đến người dùng và channel. Hàm sau minh họa lớp kiểm tra quyền chung; app cần xin quyền ở thời điểm phù hợp và kiểm tra channel riêng khi gửi trên một channel cụ thể:

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

fun canShowAppNotifications(context: Context): Boolean {
    val permissionGranted =
        Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED

    return permissionGranted &&
        NotificationManagerCompat.from(context).areNotificationsEnabled()
}
~~~

Đây là một phép kiểm tra **khả năng thông báo ở cấp app**, chưa khẳng định channel cụ thể được bật, push token đã đăng ký hay hệ thống sẽ phân phối thông báo. Với Android 13+ phải khai báo/quản lý `POST_NOTIFICATIONS` phù hợp với cấu hình ứng dụng; các phiên bản trước vẫn có thể bị người dùng chặn thông báo trong cài đặt. Với ứng dụng dùng target API đặc biệt, hành vi permission có thể khác theo chính sách tương thích.

### 5.3. Kiểm tra sinh trắc học hoặc BLE

Không đoán “có cảm biến vân tay thì đăng nhập được”. AndroidX Biometric có API như `BiometricManager.canAuthenticate(...)` để hỏi về cơ chế xác thực cụ thể, bao gồm khả năng thiết bị hỗ trợ, đã đăng ký dữ liệu sinh trắc và các điều kiện hiện tại. Với BLE, kiểm tra feature Bluetooth, adapter/trạng thái bật, permission theo phiên bản Android và kết nối thực tế đến thiết bị. Trạng thái **Bluetooth có bật** vẫn không bảo đảm thiết bị cảm biến nằm trong phạm vi hoặc hỗ trợ giao thức.

Thông tin permission nên đưa về một kết quả có cấu trúc, thay vì chỉ dùng Boolean `hasPermission`: ví dụ `notDetermined`, `denied`, `restricted`, `unavailable`, `ready` hoặc trạng thái riêng cần xử lý theo SDK.

## 6. iOS: deployment target, kiểm tra phiên bản và chú thích availability

### 6.1. Build trên SDK mới, chạy trên iOS cũ

Trong Xcode, ứng dụng thường biên dịch với iOS SDK của phiên bản Xcode đang dùng nhưng đặt **deployment target** thấp hơn. Khi muốn sử dụng API được thêm sau deployment target, Swift cần nhánh bảo vệ.

- `#available(iOS 16.0, *)` là **kiểm tra availability theo hệ điều hành đang chạy**, đồng thời giúp compiler hiểu một API mới chỉ được dùng trong nhánh thích hợp.
- `@available(iOS 16.0, *)` là **chú thích khai báo** rằng một kiểu/hàm cần ngưỡng OS đó; người gọi vẫn phải vào nhánh hợp lệ.
- Khi cần nhánh “API không có trên iOS X”, cú pháp `#unavailable(iOS 16.0)` có thể tiện trong điều kiện phù hợp với phiên bản Swift sử dụng.
- SDK có thể đánh dấu API `deprecated` hoặc `unavailable` theo nền tảng. API bị deprecated vẫn có thể dùng được ở một số phiên bản nhưng cần kế hoạch thay thế; unavailable nghĩa là không được dùng trong phạm vi được khai báo.

### 6.2. Ví dụ: UI mới từ iOS 16, UI tương thích từ iOS 14

Ví dụ một màn hình UIKit dùng `UIHostingConfiguration` trên iOS 16+ để hiển thị SwiftUI trong cell, nhưng vẫn chạy được trên iOS 14 bằng `UIListContentConfiguration`:

~~~swift
import UIKit
import SwiftUI

func configureCell(_ cell: UITableViewCell, title: String) {
    if #available(iOS 16.0, *) {
        cell.contentConfiguration = UIHostingConfiguration {
            Text(title)
        }
    } else {
        var configuration = cell.defaultContentConfiguration()
        configuration.text = title
        cell.contentConfiguration = configuration
    }
}
~~~

**Điều kiện của ví dụ:** deployment target từ iOS 14 trở lên và project được biên dịch bằng iOS SDK có định nghĩa `UIHostingConfiguration`. Hai nhánh thực hiện cùng nhiệm vụ “hiển thị nhãn trong cell”, nhưng công nghệ bên trong khác nhau. Không viết lời gọi `UIHostingConfiguration` ở bên ngoài `#available` nếu ứng dụng còn hỗ trợ iOS thấp hơn 16.

Khi một màn hình SwiftUI mới cần API hiện đại, có thể tách một `View` thành kiểu `@available(iOS 16.0, *)` rồi dùng nó chỉ trong nhánh `#available`; cách này tránh đặt thuộc tính kiểu mới ngay trong phần khai báo phải compile cho iOS thấp.

### 6.3. Kiểm tra API không bảo đảm hardware/permission

Trên iOS, kiểm tra phiên bản không thay thế các API như `UIImagePickerController.isSourceTypeAvailable(.camera)` hoặc `AVCaptureDevice.authorizationStatus(for:)` khi cần camera trực tiếp. Một ví dụ có phản hồi tách biệt:

~~~swift
import UIKit
import AVFoundation

enum CameraAccessState {
    case ready
    case needsPermission
    case denied
    case restricted
    case noCamera
    case unavailable
}

func inspectCamera() -> CameraAccessState {
    guard UIImagePickerController.isSourceTypeAvailable(.camera) else {
        return .noCamera
    }

    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized:
        return .ready
    case .notDetermined:
        return .needsPermission
    case .denied:
        return .denied
    case .restricted:
        return .restricted
    @unknown default:
        return .unavailable
    }
}
~~~

Khi state là `needsPermission`, gọi API yêu cầu quyền tại đúng thời điểm tương tác theo quy tắc SDK, nhận kết quả rồi **kiểm tra lại**. Ứng dụng sử dụng camera cần mô tả mục đích truy cập phù hợp trong cấu hình quyền riêng tư của target (ví dụ `NSCameraUsageDescription`). Nếu không có mô tả bắt buộc, ứng dụng có thể gặp lỗi nghiêm trọng khi xin quyền. Một thiết bị có camera nhưng camera đang bị dùng hoặc quyền chính sách quản lý thiết bị chặn vẫn cần xử lý lỗi khi bắt đầu phiên chụp.

Trong nhiều luồng chỉ **chọn ảnh đã có**, các bộ chọn ảnh hệ thống như `PHPickerViewController` (iOS 14+) hoặc `PhotosPicker` trong SwiftUI (iOS 16+) là lựa chọn phù hợp và không đòi mở quyền truy cập toàn bộ thư viện như một luồng đọc ảnh tùy ý. Chọn bộ chọn theo deployment target và xử lý hủy chọn, ảnh bị xóa hoặc không tải được.

### 6.4. Entitlements, capabilities và cửa hàng ứng dụng

Một API có trong iOS SDK vẫn có thể cần **capability**, **entitlement**, dịch vụ Apple hoặc cấu hình liên quan như Associated Domains, App Groups, push notification hay background modes. Cấu hình signing, provisioning và Bundle ID phải khớp với khả năng cần phát hành. Không tự thêm một entitlement vào file rồi coi là hệ thống đã chấp thuận.

Cũng cần phân biệt các điều kiện chính sách: chế độ nền và quyền nhạy cảm chỉ được sử dụng theo mục đích hợp lệ; API không mở quyền chạy tùy ý liên tục chỉ vì app có khả năng đăng ký background task.

## 7. “Feature detection” và “version detection”: nên ưu tiên cách nào?

**Version detection** hỏi OS có đạt ngưỡng chứa API hay không. **Feature/capability detection** hỏi thiết bị/dịch vụ có thực hiện được tác vụ cần thiết ngay lúc này không.

| Yêu cầu | Kiểm tra phiên bản thích hợp? | Cần kiểm tra bổ sung? |
| --- | --- | --- |
| Gọi class Android được thêm ở API 26 | Có, chặn lời gọi dưới API 26 | Kiểm tra điều kiện riêng nếu tính năng cần |
| Sử dụng `UIHostingConfiguration` iOS 16+ | Có, `#available(iOS 16.0, *)` | Có thể cần xét cách hiển thị, cấu hình UI, vòng đời |
| Bật camera | Không đủ | Có camera, permission, trạng thái SDK, lỗi mở phiên |
| Đọc NFC | Không đủ | Thiết bị hỗ trợ NFC/tag, quyền/entitlement, giao thức, màn hình/OS |
| Xác thực sinh trắc | Không đủ | Có thiết lập, đăng ký sinh trắc, policy và phản hồi xác thực |
| Đồng bộ lúc nền | Không đủ | Công việc hợp lệ, điều kiện scheduler, kết nối, tài khoản, app lifecycle |
| Kết nối Google Play services | Không đủ | Dịch vụ có mặt, phiên bản đáp ứng, tình trạng khả dụng |
| Phân phối plugin BLE | Không đủ | Native SDK tương thích, thiết bị đối tác, firmware, permission, phần cứng |

**Kinh nghiệm:** dùng kiểm tra phiên bản để bảo vệ lời gọi API có ngưỡng OS; sau đó kiểm tra các điều kiện còn lại theo tài liệu API. Chọn “feature detection” khi có một API thực sự mô tả capability, nhưng đừng gọi bất kỳ API nào chỉ để “thử” nếu việc đó có thể yêu cầu quyền, làm gián đoạn thiết bị hoặc tạo side effect không mong muốn.

Không nên duy trì các bảng “có camera ở tất cả điện thoại từ năm X” làm căn cứ: thông số phần cứng, chính sách nhà sản xuất và quyền người dùng có thể khác.

## 8. Thiết kế đường đi tương thích theo giá trị nghiệp vụ

Có nhiều kiểu fallback. Phải chọn theo **kết quả người dùng cần**, không chỉ làm ứng dụng “không crash”.

| Chiến lược | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Native alternative** | Dùng API có sẵn ở OS thấp hơn để đạt kết quả tương đương | `UIHostingConfiguration` trên iOS mới, `defaultContentConfiguration` trên iOS 14/15 |
| **Compatibility library** | Dùng API AndroidX hoặc thư viện được duy trì để chọn implementation phù hợp | Bộ chọn ảnh/điều hướng tương thích nhiều API level |
| **Workflow fallback** | Đổi cách thao tác để hoàn tất nghiệp vụ | Không mở được camera → nhập mã, chọn ảnh từ hệ thống |
| **Graceful degradation** | Bớt tiện ích bổ trợ nhưng giữ tính năng chính | Tắt preview động, vẫn xem ảnh đã chụp |
| **Offline fallback** | Dùng dữ liệu cục bộ và ghi yêu cầu pending | Không có mạng → lưu biên bản vào outbox rồi đồng bộ sau |
| **Server-side support** | Đưa xử lý phù hợp lên backend nếu có quyền, mạng và không làm lộ dữ liệu trái chính sách | Server tạo thumbnail thay cho xử lý ảnh quá nặng trên thiết bị |
| **Unsupported state** | Nói rõ tác vụ không thể thực hiện trong điều kiện hiện có | Thiếu phần cứng bắt buộc → giải thích yêu cầu thiết bị tương thích |

Một fallback chất lượng đáp ứng bốn điều kiện:

1. **Rõ ràng:** người dùng biết khả năng nào đang bị hạn chế và vẫn làm được gì.
2. **An toàn:** không vượt quyền, không tạo thông tin giả, không thay thế xác thực mạnh bằng cách yếu trái chính sách.
3. **Khôi phục được:** khi quyền/mạng/thiết bị sẵn sàng trở lại, người dùng có thể thử lại mà không mất dữ liệu.
4. **Kiểm thử được:** có tiêu chí đạt/không đạt cho nhánh chính và nhánh thay thế.

Ví dụ “tính năng chụp ảnh không dùng được” có thể có ba xử lý khác nhau: cho chọn ảnh trong thư viện nếu nghiệp vụ chấp nhận, cho người dùng nhập bằng chứng văn bản nếu phù hợp, hoặc chặn xác nhận và hướng dẫn dùng thiết bị hỗ trợ nếu quy trình bắt buộc ảnh chụp trực tiếp. **Không coi mọi fallback có vẻ tiện là tương đương nghiệp vụ.**

## 9. Kiến trúc: giấu khác biệt SDK sau một hợp đồng khả năng

Nếu mỗi màn hình tự kiểm tra OS version và quyền, code dễ lặp, không thống nhất và khó kiểm thử. Một thiết kế tốt có lớp tương tác thiết bị có ranh giới rõ:

~~~mermaid
flowchart TD
    U["Người dùng yêu cầu chức năng"] --> V["UI nhận event và hiển thị state"]
    V --> C["Use case / capability facade"]
    C --> G{"Khả năng dùng được?"}
    G -->|Đạt| P["Đường thực thi ưu tiên"]
    G -->|Thiếu điều kiện| F{"Có fallback được chấp nhận?"}
    F -->|Có| A["Đường tương thích hoặc quy trình thay thế"]
    F -->|Không| X["Thông báo không hỗ trợ và lý do"]
    P --> R["Kết quả / lỗi thực tế"]
    A --> R
    R --> V
~~~

Một API nội bộ nên trả về **trạng thái có nghĩa**, không chỉ Boolean “supported”.

~~~kotlin
sealed interface CapabilityResult {
    data object Ready : CapabilityResult

    data class PermissionRequired(
        val explanation: String
    ) : CapabilityResult

    data class Unavailable(
        val reason: String,
        val fallback: String?
    ) : CapabilityResult

    data class TemporarilyUnavailable(
        val reason: String
    ) : CapabilityResult
}

interface CodeScanningCapability {
    fun inspect(): CapabilityResult
    suspend fun scan(): ScanResult
}

sealed interface ScanResult {
    data class Code(val value: String) : ScanResult
    data object Cancelled : ScanResult
    data class Failed(val reason: String) : ScanResult
}
~~~

Đây là **hợp đồng ví dụ**, chưa phải implementation CameraX/AVFoundation. `scan()` vẫn cần xác minh lại quyền và trạng thái thiết bị ở **thời điểm thực thi**, vì điều kiện có thể thay đổi sau `inspect()`.

Nguyên tắc áp dụng:

- **UI/ViewModel:** hiển thị loading, cần quyền, không có phần cứng, lỗi hoặc kết quả; chuyển thao tác thành event.
- **Use case:** quyết định fallback nào đáp ứng nghiệp vụ; ví dụ mã nhập thủ công có hợp lệ không.
- **Platform adapter:** gọi SDK Android/iOS, kiểm tra API/permission/capability và xử lý lỗi từ thiết bị.
- **Repository:** lưu dữ liệu cần sống qua restart, hàng đợi đồng bộ, trạng thái được server xác nhận.
- **Feature flag/config:** quản lý bật/tắt khả năng theo sản phẩm; không thay thế kiểm tra OS và permission.

Nếu tầng chia sẻ là Kotlin Multiplatform, có thể dùng interface chung và các implementation riêng. Flutter có thể dùng platform channels/plugin; React Native dùng native modules/bridge. **Không một framework chia sẻ mã nào tự loại bỏ sự khác biệt của SDK gốc**, nhất là NFC, BLE, camera và tác vụ nền.

## 10. Ba thời điểm phải kiểm tra: trước, trong và sau khi gọi API

### 10.1. Trước thao tác: kiểm tra và hướng dẫn

Ví dụ người dùng bấm “Quét mã”: xác định thiết bị hỗ trợ camera, OS/SDK phù hợp và quyền đang ở trạng thái nào. Nếu chưa cấp quyền, giải thích lý do rồi đưa người dùng vào luồng xin quyền **do họ chủ động kích hoạt**. Nếu không có camera, hiện nút “Nhập mã thủ công” theo hợp đồng sản phẩm.

### 10.2. Trong thao tác: không tin kiểm tra cũ

Từ lúc kiểm tra đến lúc mở camera, ứng dụng có thể bị chuyển nền, quyền bị thu hồi hoặc camera bị ứng dụng khác sử dụng. Trình thực thi vẫn phải xử lý exception/callback lỗi của SDK. Các lỗi sau có cách xử lý khác nhau:

| Tình huống | Xử lý |
| --- | --- |
| Quyền đã bị từ chối/thu hồi | Dừng phiên, hướng dẫn cấp quyền hoặc fallback |
| Camera đang bị chiếm/không thể mở | Hiển thị “Không mở được camera”, cho thử lại; không khẳng định máy không có camera |
| Người dùng hủy thao tác | Trả kết quả `Cancelled`, không hiển thị lỗi hệ thống |
| Thiết bị không có phần cứng | Dẫn đến quy trình thay thế hoặc trạng thái không hỗ trợ |
| SDK yêu cầu API cao hơn | Không được đi vào nhánh gọi API; dùng adapter khác hoặc thông báo không hỗ trợ |
| Callback trả dữ liệu lỗi | Kiểm tra/validate dữ liệu trước khi lưu hoặc gửi |

### 10.3. Sau thao tác: chỉ báo thành công khi kết quả xác thực

Ví dụ người dùng chụp ảnh biên bản offline: camera đã chụp thành công **chưa** có nghĩa ảnh đã được lưu, càng không có nghĩa server đã nhận. UI nên đi qua các mốc **đã chụp → đang lưu → đã lưu trên thiết bị → chờ đồng bộ → server xác nhận**. Mỗi mốc có một nguồn dữ liệu đáng tin.

Availability còn cần được đánh giá lại khi app trở lại từ nền, khi người dùng đổi cài đặt quyền, khi BLE ngắt kết nối hoặc sau một lần cập nhật hệ điều hành. Không dùng kết quả inspect được lưu trong RAM như trạng thái vĩnh viễn.

## 11. Thư viện, SDK bên thứ ba và plugin đa nền tảng

**Một plugin đã cài thành công không bảo đảm API bên trong hỗ trợ mọi OS và thiết bị.** Trước khi chọn giải pháp, cần xem xét:

| Hạng mục | Câu hỏi kiểm tra |
| --- | --- |
| SDK version | Thư viện hỗ trợ `minSdk`/iOS deployment target nào, cần `compileSdk`/Xcode/Swift phiên bản nào? |
| Platform requirements | Có phụ thuộc Google Play services, Apple entitlement, framework động, CPU architecture hoặc thiết bị được chứng nhận không? |
| Plugin maintenance | Bản phát hành có cập nhật với OS/toolchain mục tiêu không? Ai duy trì khi plugin ngừng hoạt động? |
| Permission and privacy | SDK cần quyền nào, thu thập dữ liệu gì, có yêu cầu mô tả quyền/chính sách hay privacy manifest phù hợp không? |
| Background and lifecycle | SDK có duy trì kết nối hoặc phục hồi công việc theo OS thật không? Có API hủy và cleanup không? |
| Error handling | Trả lỗi gì khi thiếu hardware, permission, không có mạng hoặc API bị hạn chế? |
| Fallback strategy | Có implementation native thay thế hoặc quy trình người dùng phù hợp không? |
| Testing | Có thể dùng fake, simulator và thiết bị thật để tái hiện cả success/error/unsupported không? |

Nếu SDK thiết bị chỉ hỗ trợ Android, không nên mô tả sản phẩm “hỗ trợ BLE trên cả Android/iOS” mà không có bằng chứng từ SDK/giao thức trên iOS. Nếu một plugin không có đường fallback nhưng tính năng bắt buộc trên iOS cũ, có thể viết native adapter riêng, thay plugin, nâng mức OS hỗ trợ hoặc điều chỉnh yêu cầu sản phẩm.

Phân biệt **không hỗ trợ vì thư viện** và **không hỗ trợ vì OS/phần cứng**: trường hợp đầu có thể giải quyết bằng implementation khác; trường hợp sau có thể không tồn tại đường thay thế hợp pháp/khả thi.

## 12. Tránh ba lỗi tương thích phổ biến trong build và phát hành

### 12.1. Biên dịch thành công không bảo đảm cài đặt/phát hành

Trên Android, `minSdk` và khai báo `uses-feature` có thể tác động khả năng cài hoặc phân phối tới thiết bị. Với iOS, deployment target và các cấu hình yêu cầu thiết bị, entitlement hoặc loại app ảnh hưởng phạm vi phát hành. Trước khi cam kết thiết bị hỗ trợ, kiểm tra **cả build metadata, chính sách phân phối và hành vi thực tế**.

### 12.2. Lỗi API ẩn trong luồng ít dùng

Một API mới có thể chỉ bị gọi khi mở menu phụ, nhấn notification, chạy dịch vụ nền hoặc khi người dùng từ chối quyền lần đầu. Vì thế smoke test trên máy mới sau màn hình đăng nhập thường không phát hiện. Cần có test cho **đường chạy có ngưỡng API**, **đường fallback**, **hủy tác vụ** và **trở về từ background**.

### 12.3. Nâng targetSdk/deployment target có thể thay đổi hành vi

Tăng `targetSdk` không tự cho thêm API runtime trên máy cũ nhưng có thể làm thay đổi một số yêu cầu permission, xử lý tác vụ nền và chính sách tương thích trên Android. Nâng **minSdk** hoặc iOS deployment target lại trực tiếp thu hẹp số thiết bị được hỗ trợ. Khi nâng phiên bản SDK hoặc OS mục tiêu, phải rà soát lại ma trận khả năng và chạy regression ở các máy quan trọng.

Không dựa vào một chú thích `@RequiresApi`, một cấu hình `minSdk` hoặc một khẳng định “plugin hỗ trợ iOS” như bằng chứng đủ để phát hành.

## 13. Thiết kế ma trận kiểm thử availability

Kiểm thử phải phủ cả đường chính và đường tương thích; không chỉ kiểm tra API bằng một đoạn code tĩnh.

| Nhóm thử | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| API thấp nhất Android | Android ở `minSdk` hỗ trợ, camera có hoặc không | Không crash vì API mới; nhánh tương thích xuất hiện |
| Android đủ ngưỡng API mới | Android 8.0+/API 26 nếu dùng NotificationChannel | Tạo channel khi thích hợp; quyền và delivery được xử lý riêng |
| Android có quyền mới | Android 13+/API 33 đối với notification permission | Xin/kiểm tra quyền đúng; từ chối vẫn dùng được luồng nghiệp vụ chính |
| iOS thấp hơn API mới | iOS 14/15 trong ví dụ UI cell | Hiển thị bằng `defaultContentConfiguration`; không gọi API iOS 16 |
| iOS có API mới | iOS 16+ trong ví dụ UI cell | Dùng `UIHostingConfiguration` mà không làm sai UI/accessibility |
| Không có camera | Thiết bị/test double xác định không có camera | Hiển thị nhập mã/chọn ảnh nếu nghiệp vụ cho phép |
| Quyền bị từ chối | Từ chối camera rồi quay lại màn hình | Không mở camera, có thông điệp và đường phục hồi |
| Thu hồi quyền khi app nền | Cấp rồi thu hồi từ Settings | App kiểm tra lại, không dùng cờ đã cấp cũ |
| Không có mạng, còn cache | Tắt mạng và mở lại màn hình đơn | Vẫn xem cache với nhãn dữ liệu cũ, không nhầm thành empty |
| Lưu offline rồi restart | Tạo biên bản, thoát app, mở lại | Outbox vẫn pending, không tạo bản ghi trùng |
| Nền bị OS hoãn | Yêu cầu đồng bộ, khóa màn hình | Không hiển thị đã gửi cho đến khi có ACK thực |
| Plugin/native adapter lỗi | Fake ném lỗi hoặc thiết bị ngắt kết nối | Có trạng thái lỗi, retry/fallback rõ, không crash |

**Chọn thiết bị kiểm thử theo phạm vi đã cam kết**, không lấy các API level trong bảng ví dụ làm toàn bộ ma trận dự án. Ngoài OS version, cần các kiểu máy/hãng sản xuất, bộ nhớ, cấu hình điện năng, loại camera/BLE/NFC, cấu hình quyền và bản firmware quan trọng.

### 13.1. Unit test và test tích hợp có nhiệm vụ khác nhau

- **Unit test:** kiểm tra điều kiện lựa chọn nhánh, ánh xạ lỗi, state machine và chính sách fallback bằng fake capability adapter. Không cần thiết bị thật.
- **Instrumentation/UI test:** xác nhận navigation, request permission, thông báo trạng thái, fallback khi quyền bị từ chối.
- **Thiết bị thật:** chứng minh camera/BLE/NFC, quyền, background, pin, push và các tính năng hạn chế có hoạt động đúng trong môi trường thực.
- **Kiểm thử phát hành:** rà soát manifest/entitlement, app ID, provisioning, min/target/compile settings và phạm vi phân phối.

Ví dụ giả lập ra quyết định có thể kiểm thử đơn giản:

~~~kotlin
enum class ScanRoute { CAMERA, MANUAL, UNSUPPORTED }

fun decideScanRoute(
    cameraAvailable: Boolean,
    manualEntryAllowed: Boolean
): ScanRoute =
    when {
        cameraAvailable -> ScanRoute.CAMERA
        manualEntryAllowed -> ScanRoute.MANUAL
        else -> ScanRoute.UNSUPPORTED
    }
~~~

Hàm này **chỉ** lựa chọn đường đi theo dữ kiện đã được kiểm chứng bên ngoài. Nó không thay việc xin permission hoặc gọi camera SDK. Kiểm thử tối thiểu cả ba nhánh: camera sẵn sàng → CAMERA; không có camera nhưng được nhập tay → MANUAL; không có camera và không được nhập tay → UNSUPPORTED.

### 13.2. Đo thêm hành vi và chi phí fallback

Ngoài pass/fail, theo dõi theo chính sách riêng tư của sản phẩm: tỷ lệ người dùng phải dùng đường thay thế, số lần bị từ chối quyền, tỷ lệ scan thành công, thời gian từ mở camera tới nhận mã, backlog đồng bộ và lỗi SDK theo phiên bản OS. Không đưa dữ liệu nhạy cảm hay mã tài khoản đầy đủ vào log. Các số liệu giúp quyết định có tiếp tục hỗ trợ một OS cũ hay không.

## 14. Thực hành: ứng dụng giao nhận trên Android và iOS

### Bối cảnh và dữ kiện

Một nhóm phát triển ứng dụng **MOBILE_APPLICATION_DEVELOPMENT** cho nhân viên giao nhận bằng Android Kotlin và iOS Swift. Đây là **bài tập giả định**, không phải mô tả một hệ thống triển khai thực tế.

Tính năng:

1. Quét mã đơn bằng camera; nếu thiết bị không có camera, nhóm cho phép **nhập mã thủ công**.
2. Trên màn hình danh sách iOS, nhóm muốn dùng kiểu cell SwiftUI qua `UIHostingConfiguration` khi có thể, và vẫn hỗ trợ iOS 14/15.
3. Android cần tạo notification channel trên API 26+, và kiểm tra quyền hiển thị thông báo trên Android 13+.
4. Nhân viên có thể chụp hoặc chọn ảnh biên bản, lưu bản ghi **offline**, rồi đồng bộ khi có mạng.
5. Khi người dùng từ chối camera, họ vẫn có thể nhập mã; quyền camera không được tự động yêu cầu lại liên tục.
6. Mốc “Đã gửi” chỉ xuất hiện sau ACK của máy chủ. Yêu cầu gửi có mã ổn định `op-17`; sau timeout phải đối chiếu hoặc retry với chính ID đó.

Nhóm đặt Android `minSdk = 23`, dùng `compileSdk` đủ mới để tham chiếu các API có trong ví dụ và iOS deployment target là iOS 14. Các ngưỡng đây là dữ liệu bài tập, không phải đề xuất chính sách hỗ trợ dành cho mọi ứng dụng.

### Yêu cầu bài làm

1. Lập bảng cho **CAP-01 đến CAP-05** (quét mã, UI cell, notification, ảnh biên bản, đồng bộ) gồm: ngưỡng API nếu có, phần cứng/dịch vụ, permission, đường chính, fallback và điều kiện phải chặn.
2. Viết mã giả hoặc Kotlin cho kiểm tra `SDK_INT` khi tạo notification channel; giải thích vì sao `@RequiresApi` riêng lẻ không đủ.
3. Viết Swift dùng `#available(iOS 16.0, *)` với đường UI tương thích iOS 14/15; cho biết điều kiện build cần có.
4. Mô tả luồng người dùng khi camera **không có**, khi **chưa cấp quyền**, khi **đã từ chối quyền**, và khi **mở camera thất bại dù kiểm tra trước đó báo sẵn sàng**.
5. Chỉ rõ nơi lưu ảnh, biên bản, outbox và operation ID để còn sau app restart; phân biệt “đã lưu local” với “đã gửi server”.
6. Đề xuất ít nhất **sáu test** gồm OS thấp/cao, permission, thiết bị thiếu phần cứng, offline, restart và retry; cho biết test nào buộc dùng thiết bị thật.

### Gợi ý tự đối chiếu

- Android API 26 trở lên mới dùng `NotificationChannel`; thông báo còn phụ thuộc quyền người dùng và cấu hình channel. iOS 16+ có thể dùng `UIHostingConfiguration`, iOS 14/15 dùng cách cấu hình cell tương thích.
- Kiểm tra phiên bản chỉ bảo vệ lệnh gọi API mới; camera phải qua kiểm tra phần cứng, quyền và kết quả mở thực tế.
- Khi không có camera, nhập mã thủ công chỉ hợp lệ vì **đề bài cho phép**; không tự coi nhập mã tương đương bằng chứng ảnh bắt buộc trong nghiệp vụ khác.
- Khi quyền chưa cấp, giải thích và xin khi người dùng yêu cầu; khi đã từ chối, hiển thị hướng dẫn/phương án thay thế, không tự kích hoạt prompt lặp vô hạn.
- Bản ghi offline phải được ghi bền vững cùng hàng đợi; thành công local không phải xác nhận server. Sau timeout, retry với `op-17` có cơ chế chống trùng và đối chiếu kết quả.
- Kiểm thử OS ngưỡng thấp/cao có thể dùng thiết bị thật hoặc môi trường giả lập phù hợp ở một số tình huống; kiểm chứng camera/BLE và background ở môi trường thực cần thiết bị thật.

## 15. Các sai lầm thường gặp

| Sai lầm | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| “Compile được nghĩa là chạy được” | Crash trên OS cũ hoặc thiếu SDK runtime | Bảo vệ API theo OS, kiểm tra dependency và chạy test thiết bị thấp |
| Coi `targetSdk` là phiên bản OS của máy | Nhánh runtime sai | Dùng thông tin OS đang chạy; tách compile/min/target |
| Chỉ dùng `@RequiresApi`, không guard khi gọi | API mới vẫn bị gọi ở máy cũ | Bọc trong điều kiện runtime và test nhánh thấp |
| Chỉ kiểm tra OS version trước khi mở camera | Không xử lý permission hoặc thiếu hardware | Kiểm tra feature, quyền và lỗi thực tế khi mở SDK |
| “Có plugin” = “mọi thiết bị đều hỗ trợ” | Lỗi native, không có entitlement hoặc không có Play services | Đọc yêu cầu plugin, kiểm chứng adapter trên OS/thiết bị mục tiêu |
| Xin quyền ngay khi mở app và lặp sau khi từ chối | UX kém, vi phạm kỳ vọng người dùng | Xin đúng thời điểm, giải thích quyền và cung cấp đường thay thế |
| Fallback bằng dữ liệu giả hoặc bỏ qua xác thực | Sai dữ liệu nghiệp vụ/bảo mật | Chỉ chấp nhận đường thay thế được nghiệp vụ/pháp lý phê duyệt |
| Dùng push làm nguồn sự thật duy nhất | Mất thông báo dẫn tới bỏ lỡ nghiệp vụ | Danh sách trong app và đối chiếu server khi hoạt động |
| Coi đăng ký background job là đã gửi xong | Hiển thị success sai, mất hoặc trùng dữ liệu | Outbox bền vững, idempotency và ACK từ server |
| Chỉ thử trên máy mới nhất | Bỏ sót nhánh fallback, quyền và thiết bị khác | Ma trận OS/hardware/permission, test nhánh thấp và thiết bị thật |

## 16. Checklist trước khi chấp nhận một SDK hoặc API mới

- [ ] Tên API và phiên bản được giới thiệu đã được xác minh theo tài liệu của **phiên bản SDK đang dùng**.
- [ ] Phân biệt `compileSdk`, `minSdk`, `targetSdk` trên Android; build SDK và deployment target trên iOS.
- [ ] Mọi lời gọi API mới ở runtime đều có bảo vệ/kiến trúc tương thích phù hợp, không chỉ chú thích cho lint.
- [ ] Đã kiểm tra hardware/feature, permission và trạng thái dịch vụ ở đúng thời điểm sử dụng.
- [ ] Entitlement, manifest, usage description, signing, phân phối và chính sách cửa hàng được rà soát nếu có liên quan.
- [ ] AndroidX/Play services/SDK bên thứ ba hoặc plugin đa nền tảng có phạm vi hỗ trợ và cơ chế lỗi rõ ràng.
- [ ] Đường fallback bảo toàn ý nghĩa nghiệp vụ; nếu không có đường an toàn, UI nói rõ tính năng không được hỗ trợ.
- [ ] Phần khác biệt được đặt ở platform adapter, các màn hình không lặp điều kiện phiên bản OS khắp nơi.
- [ ] Khi quyền bị thu hồi, thiết bị mất kết nối hoặc app chuyển nền, trạng thái được kiểm tra lại và lỗi có thể phục hồi.
- [ ] Các tác vụ nền và offline không dựa vào lời hứa chạy đúng giờ; có dữ liệu bền vững và xác nhận từ hệ thống có thẩm quyền.
- [ ] Có test nhánh chính/fallback, OS thấp/cao, quyền bị từ chối, không có hardware, request đến muộn và khởi động lại.
- [ ] Có bằng chứng kiểm thử trên thiết bị thật cho các tình huống phần cứng và vòng đời quan trọng.

**Điểm cần nhớ:** availability không phải một điều kiện `if` duy nhất. Đối với một API hay SDK mới, hãy kiểm tra **khả năng biên dịch, phiên bản OS, phần cứng, quyền, điều kiện nền tảng và trạng thái vận hành**, rồi viết đường đi tương thích có ý nghĩa với người dùng. Khi giới hạn không thể khắc phục, báo rõ điều kiện không hỗ trợ; khi có fallback, kiểm thử nó như một phần chính thức của ứng dụng Android/iOS.

