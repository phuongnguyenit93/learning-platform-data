# Xử lý từ chối, thu hồi và quyền chỉ được cấp tạm thời

Một ứng dụng Android có thể hoạt động bình thường khi người dùng cấp quyền camera, microphone, vị trí, thông báo hoặc chọn ảnh. Nhưng điều gì xảy ra nếu người dùng nhấn **“Không cho phép”**, chỉ cho phép **“Lần này”**, chuyển từ vị trí **chính xác** sang **ước lượng**, cấp quyền xem **một số ảnh**, hoặc vào Settings thu hồi quyền trong lúc tác vụ đang chờ gửi bằng WorkManager?

Lỗi thường gặp là coi quyền như một cờ `hasPermission=true` được lưu vĩnh viễn trong `DataStore` hoặc được giữ trong `ViewModel` từ lần khởi động trước. Android cho phép quyền thay đổi **ngoài ứng dụng**, có những grant chỉ sống ngắn, và có những khả năng truy cập phụ thuộc **trạng thái foreground**. Một `CoroutineWorker` thức dậy sau khi người dùng đã rời màn hình không được dùng kết quả kiểm tra quyền cũ để mở camera, đọc ảnh chưa được cấp phép hoặc lấy vị trí.

Bài **“Xử lý từ chối, thu hồi và quyền chỉ được cấp tạm thời”** thuộc chương **Quyền và tích hợp thiết bị** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Ta xây luồng xin quyền bằng **Kotlin, Jetpack Compose, Activity Result API, ViewModel/StateFlow**, kết nối với **Room, WorkManager** khi có tác vụ nền, và kiểm thử các trường hợp người dùng từ chối hoặc thay đổi quyết định.

> **Nguyên tắc nền tảng:** Quyền là **trạng thái của hệ thống tại thời điểm sử dụng**, không phải một lời hứa tồn tại mãi. Chỉ yêu cầu quyền khi tính năng cần; nếu không có quyền, ứng dụng phải có hành vi thay thế hợp lý; khi quay lại từ Settings hoặc foreground, **kiểm tra lại**. Với tác vụ nền, không tự bật hộp thoại cấp quyền và không suy rằng grant cũ còn hiệu lực.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt quyền được khai báo trong Manifest, quyền runtime, special app access, quyền URI do picker cấp và quyền **while-in-use**.
2. Hiểu rõ `PackageManager.PERMISSION_GRANTED` chỉ là **ảnh chụp ở thời điểm kiểm tra**, không là trạng thái bền vững.
3. Xử lý ba kết quả khi xin quyền: **granted**, **denied**, và **UI/permission không thay đổi** trong các cơ chế có lựa chọn đóng.
4. Hiểu `ActivityCompat.shouldShowRequestPermissionRationale()` và giới hạn của nó; không đồng nhất `false` với “từ chối vĩnh viễn”.
5. Viết Composable có `rememberLauncherForActivityResult` để yêu cầu một quyền **từ hành động người dùng**, không gọi `launch()` khi mỗi lần recomposition.
6. Hiển thị lý do xin quyền với lựa chọn **Tiếp tục không cấp**, không ép người dùng liên tục.
7. Mở trang App Settings bằng intent khi cần và **đọc lại quyền ở `ON_RESUME`**.
8. Giải thích **one-time permission** cho camera/microphone/location từ Android 11.
9. Xử lý trường hợp process bị hệ thống kết thúc khi quyền bị thu hồi hoặc độ chính xác vị trí bị giảm.
10. Phân biệt `ACCESS_COARSE_LOCATION` và `ACCESS_FINE_LOCATION` khi Android 12 cho phép chọn vị trí gần đúng.
11. Không trộn yêu cầu quyền vị trí foreground với background trong cùng lần xin trên target Android 11+.
12. Ưu tiên **Photo Picker** cho đính kèm ảnh để không phải xin quyền đọc cả thư viện.
13. Xử lý Android 14 **Selected Photos Access** và quyền xem ảnh có thể bị giới hạn theo tập người dùng chọn.
14. Xử lý URI chỉ được cấp **tạm thời**; lưu bản sao được phép vào private storage hoặc persist URI grant khi thực sự hỗ trợ.
15. Xử lý `POST_NOTIFICATIONS` trên Android 13 mà không vô hiệu hóa chức năng lưu ghi chú nếu bị từ chối.
16. Kiểm tra permission/foreground prerequisites trước khi sử dụng camera, vị trí hay microphone trong service, không chỉ ở màn hình.
17. Thiết kế ViewModel state và repository trả **kết quả có nghĩa** khi không đủ quyền, thay vì crash hoặc vòng retry.
18. Tách việc **lưu note vào Room** khỏi yêu cầu truy cập thiết bị; WorkManager không được tự hiển thị runtime permission dialog.
19. Thiết kế kiểm thử API-level, Settings revoke, one-time grant, auto-reset, partial photo, background transitions và process recreation.
20. Có checklist giảm quyền, bảo vệ dữ liệu và quy tắc tiếp tục công việc sau khi quyền thay đổi.

## 2. Tình huống xuyên suốt: ứng dụng ghi chú có ảnh và vị trí

Giả sử Notes Offline có các tính năng:

| Mã | Tính năng | Nhu cầu dữ liệu | Phương án nên dùng |
| --- | --- | --- | --- |
| N1 | Tạo/sửa ghi chú văn bản | Nội dung nhập trong Compose | Room; **không cần** camera/vị trí |
| N2 | Chụp ảnh đính kèm | Camera vào lúc user chạm nút | Camera permission hoặc capture contract phù hợp |
| N3 | Chọn ảnh có sẵn | Một tệp ảnh do user chọn | **Photo Picker**, không đọc cả thư viện |
| N4 | Gắn vị trí tương đối cho ghi chú | Vị trí xấp xỉ là đủ | Chỉ `ACCESS_COARSE_LOCATION` nếu phù hợp |
| N5 | Gắn vị trí rất chính xác (tùy chọn) | Cần độ chính xác cao có giải thích | Xin `FINE` + `COARSE` khi thật cần |
| N6 | Gửi mutation còn chờ khi có mạng | Note + tệp app đã lưu bền | Room outbox + WorkManager |
| N7 | Thông báo đồng bộ hoàn tất | Notification không phải chức năng cốt lõi | `POST_NOTIFICATIONS` trên API 33+ nếu cần |

Dữ kiện để dùng xuyên bài:

- User **A** tạo ghi chú `N01` và chọn một ảnh bằng Photo Picker.
- Người dùng có thể cấp camera **“Chỉ lần này”**, từ chối vị trí hoặc thu hồi quyền trong Settings.
- Ứng dụng có thể lưu `content://...` URI của ảnh, nhưng URI đó **không mặc nhiên truy cập được mãi**.
- Một tác vụ upload được trì hoãn đến khi có mạng; trong lúc chờ, app có thể bị kill hoặc user thay đổi permission.
- Khi user không cấp quyền vị trí, note text vẫn phải lưu được; trường vị trí trở thành “không có dữ liệu” **theo lựa chọn user**, không bị tự thay bằng tọa độ giả.

### 2.1. Các kết quả phải khác nhau

```text
Chọn "Lưu" ghi chú văn bản:
  -> Room transaction thành công
  -> UI "Đã lưu trên thiết bị"
  -> KHÔNG yêu cầu camera/vị trí

Chọn "Gắn vị trí":
  -> Check quyền hiện tại
  -> Nếu có coarse: lấy vị trí gần đúng
  -> Nếu bị từ chối: hiển thị lý do và "Bỏ qua"
  -> Không xóa bản nháp, không crash

Chọn "Đính kèm ảnh":
  -> Mở Photo Picker theo ý định user
  -> Nếu chọn URI: mở/copy khi còn quyền
  -> Nếu hủy: không thêm ảnh
  -> Nếu URI hết hiệu lực: yêu cầu chọn lại, không retry mù

WorkManager chạy sau đó:
  -> Đọc Room và bản sao nội bộ (nếu đã lưu)
  -> Không bật system permission dialog
  -> Thiếu quyền/URI: giữ trạng thái cần người dùng
```

## 3. Năm dạng cấp quyền và quyền truy cập cần phân biệt

| Cơ chế | Ví dụ | Cách kiểm tra/nhận | Thời hạn |
| --- | --- | --- | --- |
| **Normal permission** | Một số quyền ít nhạy cảm như `INTERNET` | Manifest và nền tảng cấp theo nhóm | Không dùng runtime permission dialog như quyền nguy hiểm |
| **Dangerous runtime permission** | `CAMERA`, `RECORD_AUDIO`, `ACCESS_COARSE_LOCATION` | `checkSelfPermission` và Activity Result request | Có thể bị từ chối/thu hồi/reset |
| **One-time permission** | Camera/mic/location từ Android 11 | Runtime request với “Only this time” | Tạm thời, phụ thuộc vòng đời |
| **Special app access** | Overlay, exact alarm, quản lý toàn bộ tệp trong use case đặc biệt | Settings + API kiểm tra riêng | Không dùng `RequestPermission` như dangerous runtime |
| **URI-specific grant** | Photo Picker hoặc SAF trả `content://` | Grant qua picker/intent, truy cập `ContentResolver` | Tạm thời hoặc persist được theo contract |

Ngoài các nhóm đó còn **while-in-use**: quyền có thể được cấp cho app *khi đang được sử dụng* nhưng app **không** được truy cập tài nguyên nhạy cảm từ mọi trạng thái background.

### 3.1. Runtime grant khác capability thực tế

Ví dụ app nhận:

```kotlin
ContextCompat.checkSelfPermission(
    context,
    Manifest.permission.CAMERA
) == PackageManager.PERMISSION_GRANTED
```

Điều đó không có nghĩa có thể tự mở camera từ một `CoroutineWorker` vào đêm hôm sau. Với while-in-use permission, app có thể không còn đáp ứng điều kiện truy cập nếu đang background; Android 14+ còn kiểm tra prerequisite khi tạo một số foreground services. Nền tảng có thể thu hồi quyền ngoài luồng ứng dụng hoặc kill process khi thay đổi quyền.

### 3.2. Khả năng truy cập URI không nằm trong một Boolean CAMERA

Một ảnh do user chọn bằng Photo Picker thường không đòi quyền `READ_MEDIA_IMAGES`, nhưng bạn vẫn chỉ được truy cập **URI đã được cấp**, trong thời hạn của URI grant. Không suy “camera granted” ⇒ đọc được tất cả ảnh; cũng không suy “READ_MEDIA_IMAGES denied” ⇒ URI đã chọn bằng Photo Picker không dùng được.

## 4. Diễn biến permission theo Android version

| Android | API | Thay đổi người học cần nhớ |
| --- | ---: | --- |
| Android 6.0 | 23 | Mô hình runtime request cho dangerous permissions |
| Android 10 | 29 | Background location có quyền riêng cho use case phù hợp |
| Android 11 | 30 | Camera/mic/location có **Only this time**; auto-reset unused runtime permissions trong điều kiện áp dụng; từ chối nhiều lần có thể làm hệ thống không hiện dialog |
| Android 12 | 31 | User có thể chọn **Approximate** thay vì Precise; cần xin COARSE + FINE cùng lúc nếu xin precise |
| Android 13 | 33 | `POST_NOTIFICATIONS` runtime permission; `READ_MEDIA_IMAGES/VIDEO` khi app thực sự cần thư viện media rộng |
| Android 14 | 34 | Selected Photos Access, `READ_MEDIA_VISUAL_USER_SELECTED` cho custom gallery; stricter checks cho FGS cần while-in-use |
| Android 15+ | 35+ | Tiếp tục tuân lựa chọn/thu hồi và kiểm soát quyền; cần test behavior changes theo device + target SDK |
| Android 16–17 | 36–37 | Quy tắc permission và device API tiếp tục cập nhật: kiểm tra tài liệu riêng của phiên bản, không suy grant là vĩnh viễn |

**Đừng chỉ nhìn phiên bản máy:** Một số thay đổi được gate bởi `targetSdk`, một số áp cho app chạy trên OS tương ứng. Ví dụ Android 14 Selected Photos Access có các nhánh compatibility tùy target và việc khai báo permission.

Nguồn chính: [Request runtime permissions](https://developer.android.com/training/permissions/requesting), [Android 11 privacy/permissions](https://developer.android.com/about/versions/11/privacy/permissions), [Location access at runtime](https://developer.android.com/develop/sensors-and-location/location/permissions/runtime), [Selected Photos Access](https://developer.android.com/about/versions/14/changes/partial-photo-video-access).

## 5. Permission không phải state lưu bền

Một phản ví dụ:

```kotlin
// SAI: DataStore không phải nguồn sự thật của quyền OS.
val cameraAllowed = dataStore.data.first()
    .get(CAMERA_WAS_GRANTED_LAST_WEEK) ?: false

if (cameraAllowed) {
    cameraApi.open() // Có thể SecurityException.
}
```

Giá trị trong DataStore có thể còn `true` sau khi:

- User vào Settings → **Deny**.
- User từng chọn **Only this time** và phiên được cấp đã kết thúc.
- Android auto-reset permission khi app không dùng trong thời gian dài.
- User hạ vị trí từ **Precise** xuống **Approximate**.
- Chế độ Selected Photos thay đổi danh sách được truy cập.
- Process bị kill rồi được khởi động lại bằng WorkManager.

**Nguồn sự thật permission:** hệ thống Android tại thời điểm kiểm tra, kết hợp **loại access** và **runtime context**. DataStore có thể lưu **lựa chọn UI không nhạy cảm** như “đã xem màn giải thích” hoặc “người dùng thích chọn ảnh”, nhưng không dùng làm bằng chứng đang có quyền.

### 5.1. Check → use không phải transaction nguyên tử

```text
T1  App gọi checkSelfPermission(CAMERA) -> GRANTED
T2  User/OS thu hồi quyền hoặc app rời foreground
T3  App gọi API camera -> có thể thất bại
```

Không có “khóa permission” giữa T1 và T3. Cần:

1. Kiểm tra sát thao tác nhạy cảm.
2. Thiết kế thao tác để có thể bị từ chối/thất bại.
3. Bắt các lỗi bảo mật theo loại API ở ranh giới phù hợp.
4. Giữ dữ liệu nghiệp vụ bền vững và UI phản hồi đúng, không đưa ra dữ liệu giả.

## 6. Máy trạng thái xin quyền ở mức ứng dụng

Một mô hình có ích để **thiết kế UX**:

```mermaid
flowchart TD
    A[User chọn tính năng cần quyền] --> B{Kiểm tra quyền lúc này}
    B -- Có và đủ phạm vi --> C[Thử dùng API thiết bị]
    C --> D{API thực hiện được?}
    D -- Có --> E[Trả dữ liệu cho Repository]
    D -- Không --> F[Giảm cấp chức năng / recheck]
    B -- Chưa có --> G{Hệ thống khuyên giải thích?}
    G -- Có --> H[Giải thích ngắn + Bỏ qua]
    G -- Không --> I[Yêu cầu từ user action nếu hợp lý]
    H -- User đồng ý thử --> I
    H -- Bỏ qua --> J[Feature tắt, app vẫn dùng]
    I --> K{Kết quả hệ thống}
    K -- Granted --> B
    K -- Denied / unchanged --> L[Hiển thị lý do, đường khác, Settings]
    L --> J
    F --> J
    M[App ON_RESUME / user thay đổi Settings] --> B
```

### 6.1. Đừng gọi mọi denied là “vĩnh viễn”

Một permission có thể đang `DENIED` vì:

- Chưa từng xin từ cài đặt mới.
- User vừa từ chối một lần.
- User từ chối nhiều lần và hệ thống hạn chế hiện dialog.
- User chọn “Don’t ask again” trên bản Android có tùy chọn đó.
- Quyền bị thu hồi từ Settings hoặc auto-reset.
- Chế độ kiểm soát thiết bị/enterprise policy không cho phép.

Chỉ một kết quả `checkSelfPermission == DENIED` **không nói lý do nào đang xảy ra**. UI không nên đưa ra một chẩn đoán chắc chắn về quyết định của user chỉ từ Boolean đó.

### 6.2. Không có trạng thái “permanently denied” chuẩn từ `shouldShow...`

`ActivityCompat.shouldShowRequestPermissionRationale()` trả Boolean về **có nên hiển thị giải thích hay không** theo trạng thái hệ thống. `false` có thể xuất hiện **trước lần xin đầu tiên** lẫn **sau khi hệ thống không còn hiển thị dialog do từ chối nhiều lần**. Do vậy:

```kotlin
// SAI:
val permanentlyDenied =
    !ActivityCompat.shouldShowRequestPermissionRationale(
        activity,
        Manifest.permission.CAMERA
    )
```

**Cách tốt:** xem `shouldShow...` là tín hiệu cho UX rationale. Sau denied, vẫn có đường “Tiếp tục không sử dụng tính năng”, có thể đưa Settings như một lựa chọn có giải thích. Không tự mở Settings ngay sau khi bị từ chối, không spam dialog trong vòng lặp.

## 7. Yêu cầu quyền đúng ngữ cảnh và tránh xin quá rộng

Android khuyên **minimize permission requests**. Mỗi quyền cần gắn với một hành động mà user hiểu.

| Mục tiêu | Đề xuất | Không nên |
| --- | --- | --- |
| Chọn ảnh đính kèm note | Photo Picker | Xin toàn bộ `READ_MEDIA_IMAGES` chỉ để chọn một ảnh |
| Chụp ảnh bằng camera trong app | Request `CAMERA` đúng lúc tính năng cần | Xin CAMERA ngay khi mở app mà chưa dùng |
| Ghi âm bằng micro | Request `RECORD_AUDIO` trước khi bắt đầu ghi | Request tự động từ WorkManager |
| Gắn vị trí khu vực | Chỉ COARSE nếu đủ | Xin FINE bắt buộc khi không cần |
| Thông báo sync | Xin `POST_NOTIFICATIONS` có giải thích khi cần | Không cấp thì chặn lưu note |
| Upload note đã ở Room | Không cần sensor permission | Tìm cách lấy camera/mic trong sync Worker |

### 7.1. Một quyền bị từ chối không đồng nghĩa app không dùng được

Ví dụ user không muốn ghi vị trí:

- Vẫn tạo ghi chú N01.
- Field location = null hoặc trạng thái rõ “Không gắn vị trí”.
- Vẫn lưu Room và đồng bộ nội dung note hợp lệ.
- Có thể hiển thị nút “Thêm vị trí” nếu user muốn thử lại sau.

Không dùng tọa độ `(0,0)` hay tọa độ gần nhất trong cache để “lấp chỗ trống” khi không có quyền; dữ liệu đó không phản ánh lựa chọn thực tế của user.

## 8. Manifest: chỉ khai báo quyền mà tính năng thật sự cần

Ví dụ ứng dụng có một tính năng chụp trong-app, lựa chọn vị trí gần đúng và thông báo tùy chọn:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission
        android:name="android.permission.INTERNET" />

    <uses-permission
        android:name="android.permission.CAMERA" />

    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />

    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <application>
        <!-- Hoạt động, provider và service thật của dự án -->
    </application>
</manifest>
```

**Không có** `READ_MEDIA_IMAGES` ở đây vì N3 dùng Photo Picker. Nếu chỉ dùng camera app ngoài qua một Activity Result contract phù hợp, có thể tránh việc tự điều khiển camera và trong một số cách triển khai tránh phải request `CAMERA`; kiểm tra contract/manifest thực tế. Chỉ khai báo `ACCESS_FINE_LOCATION` nếu tính năng thật sự cần vị trí chính xác.

### 8.1. Khai báo không có nghĩa đã được cấp

`CAMERA` là dangerous permission: Manifest là điều kiện khai báo, không thay `RequestPermission` trên Android có runtime permissions. `INTERNET` là normal permission và không cần runtime dialog như CAMERA.

### 8.2. Khác nhau giữa minSdk, targetSdk và runtime

- `minSdk`: máy thấp nhất có thể cài app.
- `compileSdk`: API dùng khi biên dịch.
- `targetSdk`: mức tương thích/hành vi được áp theo nhiều quy định.
- `Build.VERSION.SDK_INT`: OS của máy thật.

Với `POST_NOTIFICATIONS`, app chỉ xin qua runtime prompt trên Android 13+ trong điều kiện phù hợp; máy cũ không có permission này theo cùng mô hình. Nếu app target thấp, thời điểm hệ thống hiện notification prompt có thể khác.

## 9. Jetpack Compose: xin CAMERA từ nút bấm, không từ recomposition

### 9.1. Activity Result API là đường chuẩn

Trong Compose, `rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission())` gắn launcher với thành phần UI và callback khi hệ thống có kết quả. Launcher nên được khai báo ổn định **trong composition**, nhưng chỉ `launch` khi user thực sự yêu cầu một tính năng hoặc trong effect có chủ đích sau composition. **Không** gọi `launch` trực tiếp trong thân Composable mỗi lần render.

### 9.2. Composable cho CAMERA có xử lý từ chối

Ví dụ nhận `ComponentActivity` từ route đang được quản lý. Callback `onCaptureRequested` phải **kiểm tra lại quyền trước camera API thực**; ví dụ này tập trung vào UI permission, không chứa CameraX implementation.

```kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner

@Composable
fun CameraPermissionPanel(
    activity: ComponentActivity,
    onCaptureRequested: () -> Unit,
    onOpenSettings: () -> Unit
) {
    val lifecycleOwner = LocalLifecycleOwner.current

    fun cameraAllowed(): Boolean =
        ContextCompat.checkSelfPermission(
            activity,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

    var granted by remember {
        mutableStateOf(cameraAllowed())
    }
    var showRationale by remember {
        mutableStateOf(false)
    }
    var wasDeniedInThisPanel by remember {
        mutableStateOf(false)
    }

    val requestCamera =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { accepted ->
            granted = cameraAllowed()
            if (accepted && granted) {
                onCaptureRequested()
            } else {
                wasDeniedInThisPanel = true
                showRationale = false
            }
        }

    // User quay lại từ Settings hoặc hệ thống
    // đã thay đổi quyền trong lúc app khác mở.
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver {
            _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                granted = cameraAllowed()
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
        }
    }

    Column {
        Text(
            if (granted) {
                "Camera hiện được phép khi app đủ điều kiện."
            } else {
                "Bạn có thể chụp ảnh hoặc bỏ qua."
            }
        )

        Button(onClick = {
            granted = cameraAllowed()

            when {
                granted -> onCaptureRequested()

                ActivityCompat
                    .shouldShowRequestPermissionRationale(
                        activity,
                        Manifest.permission.CAMERA
                    ) -> {
                    showRationale = true
                }

                else -> {
                    requestCamera.launch(
                        Manifest.permission.CAMERA
                    )
                }
            }
        }) {
            Text("Chụp ảnh")
        }

        if (showRationale) {
            Text(
                "Camera chỉ dùng để chụp ảnh gắn ghi chú. " +
                    "Bạn vẫn có thể lưu ghi chú không có ảnh."
            )
            Button(onClick = {
                showRationale = false
                requestCamera.launch(
                    Manifest.permission.CAMERA
                )
            }) {
                Text("Thử cấp quyền")
            }
            TextButton(onClick = {
                showRationale = false
            }) {
                Text("Tiếp tục không có ảnh")
            }
        }

        if (wasDeniedInThisPanel && !granted) {
            Text(
                "Chưa có quyền camera. " +
                    "Bạn có thể bỏ qua hoặc thay đổi " +
                    "quyền từ cài đặt ứng dụng."
            )
            TextButton(onClick = onOpenSettings) {
                Text("Mở cài đặt ứng dụng")
            }
        }
    }
}
```

**Giới hạn có chủ ý:**

- `wasDeniedInThisPanel` là trạng thái **UX của panel hiện tại**, **không** chứng minh user đã bị chặn hỏi “vĩnh viễn”.
- Có thể người dùng nhấn “Chụp ảnh” lại khi hệ thống không hiện dialog; app cần cho đường tiếp tục không có ảnh/Settings. Không gọi request tự động liên tục.
- `cameraAllowed()` chỉ kiểm tra runtime grant; camera có thể không sẵn vì app không visible, thiết bị không có camera, privacy toggle đang tắt, camera đang bị app khác chiếm, hoặc lỗi phần cứng. `onCaptureRequested` phải xử lý chúng.
- Trên một số thay đổi permission, hệ thống **kill process**; code `ON_RESUME` không phải lời hứa luôn có callback trong process cũ. Cần xử lý khởi động lại như trạng thái hoàn toàn mới.
- Không lưu `granted` vào Room/DataStore như quyền vĩnh viễn.

### 9.3. Đường xử lý thích hợp với CameraX

Màn CameraX hoặc adapter camera nên:

1. Đọc grant sát lúc `bindToLifecycle`/mở camera.
2. Nếu không có quyền, trả kết quả **NeedsPermission** thay vì crash.
3. Nếu đang dùng CameraX và lifecycle sang background, tuân ràng buộc while-in-use; không mặc định một Worker có thể mở camera.
4. Xử lý `SecurityException`, `CameraUnavailableException` hoặc các lỗi cụ thể của API/camera hardware tại boundary thích hợp.
5. Không tự bắt đầu chụp ảnh trở lại sau process recreation nếu user chưa xác nhận hành động.

## 10. Đưa người dùng đến App Settings một cách minh bạch

Sau các lần denied, UI có thể có nút “Mở cài đặt ứng dụng” do **người dùng chủ động** bấm.

```kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings

fun openAppDetailsSettings(context: Context) {
    val intent = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS
    ).apply {
        data = Uri.fromParts(
            "package",
            context.packageName,
            null
        )
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }
    context.startActivity(intent)
}
```

**Không** tự động mở Settings trong callback `denied`; điều đó làm mất quyền lựa chọn của người dùng. Khi quay lại app, **không lấy việc Settings Activity đóng làm bằng chứng đã cấp quyền**; hãy chạy `checkSelfPermission`/kiểm tra API tương ứng trong `ON_RESUME`.

### 10.1. Tại sao không dùng result của Settings để suy được cấp?

Màn Settings không phải runtime `RequestPermission` callback có kết quả `granted/denied` trực tiếp cho app của bạn. User có thể xem rồi thoát, có thể cấp một phần quyền, hoặc chọn lại trạng thái cũ. Vì vậy kết quả chuẩn vẫn là **recheck**.

### 10.2. “Don't ask again” và lựa chọn của người dùng

Android 11 có hành vi khiến dialog không tiếp tục xuất hiện sau khi user nhấn Deny nhiều lần cho một quyền, tương tự ý nghĩa “don't ask again”. Đừng cố làm hiện lại dialog bằng loop. Nếu tính năng thật sự cần quyền, cung cấp **hướng dẫn Settings tự nguyện**, giải thích chính xác phần bị giới hạn và những gì vẫn sử dụng được.

## 11. Android 11: quyền “Chỉ lần này” cho camera, microphone và vị trí

Từ Android 11 (API 30), khi xin quyền location, camera hoặc microphone, user có thể chọn **Only this time**. Đó là **grant có thời hạn**, không phải “grant đến khi app được uninstall”.

### 11.1. Grant kéo dài bao lâu?

Tài liệu Android mô tả tình huống:

- Khi Activity vẫn visible, app có thể truy cập dữ liệu trong phạm vi grant.
- Sau khi app xuống background, grant có thể tiếp tục **một thời gian ngắn** theo hành vi hệ thống.
- Nếu app khởi chạy **foreground service hợp lệ khi Activity còn visible**, có trường hợp quyền tiếp tục khả dụng cho đến khi service dừng.
- Khi user thu hồi one-time permission, process có thể bị **hệ thống kết thúc**; app không được tiếp tục truy cập dữ liệu đó.
- Không có khoảng thời gian cố định mà app được phép tự giả định cho mọi thiết bị/phiên.

**Không** dựa vào một timer của app để giữ grant hoặc suy “mình còn 10 phút” sau khi user rời màn.

### 11.2. Ví dụ thao tác ghi âm

```text
t0  User mở màn ghi âm
t1  App request RECORD_AUDIO
t2  User chọn "Only this time"
t3  App bắt đầu ghi khi đủ quyền/lifecycle
t4  User kết thúc ghi, app lưu file local hợp lệ
t5  User rời app; grant tạm thời có thể kết thúc
t6  WorkManager sync file đã lưu từ private storage

Tại t6, Worker KHÔNG cần RECORD_AUDIO
để upload file âm thanh mà app đã lưu hợp lệ.
```

Nếu file âm thanh chưa được ghi trước khi grant hết, Worker **không** được tự mở microphone để “hoàn tất phần ghi” khi app background. Ghi nhận trạng thái chưa hoàn tất, yêu cầu người dùng mở tính năng lại.

### 11.3. Không chuyển one-time thành “always allow” bằng cách lưu flag

```kotlin
// PHẢN VÍ DỤ:
prefs["microphone_forever_allowed"] = true
```

Không có cách hợp lệ để ứng dụng tự chuyển grant one-time thành quyền lâu dài mà không theo lựa chọn của hệ thống và người dùng.

## 12. Thu hồi quyền khi app không sử dụng: auto-reset và process death

Android 11 bổ sung cơ chế **tự đặt lại dangerous runtime permissions** khi app không được dùng trong thời gian dài, trong các điều kiện target/platform tương ứng. Android/Google Play services có các cơ chế hỗ trợ trên nhiều phiên bản; behavior chính xác tùy nền tảng và cấu hình.

### 12.1. Những gì có thể xảy ra

```text
Tháng trước:
  CAMERA = GRANTED
  App lưu một bản ghi "đã grant" trong RAM

Sau một thời gian dài không dùng:
  Hệ thống reset CAMERA -> DENIED

Lần mở lại:
  ViewModel mới
  checkSelfPermission(CAMERA) -> DENIED
  UI không tự bật camera, user được giải thích khi cần
```

Nếu user thu hồi quyền khi app đang sống, Android có thể kết thúc process. Mọi dữ liệu chỉ nằm trong RAM sẽ mất; vì vậy **draft note** và **mutation sync** phải được ghi bền vững trong Room khi nghiệp vụ yêu cầu.

### 12.2. Phục hồi không đồng nghĩa xin lại tất cả quyền ở startup

Khi app mở lại:

1. Khôi phục note/draft hợp lệ từ Room.
2. Không tự request hàng loạt CAMERA/RECORD_AUDIO/LOCATION.
3. Khi user chọn chức năng cần quyền, kiểm tra trạng thái thực và chỉ xin quyền đó.
4. Đường đồng bộ Room/WorkManager không cần camera/mic/location nếu tác vụ chỉ upload dữ liệu đã lưu.
5. Nếu còn URI chưa được cấp quyền, hiển thị “Cần chọn lại ảnh” thay vì giả định auto-reset là một lỗi mạng.

### 12.3. One-time permission bị thu hồi và callback

Nếu process chết khi permission bị thu hồi, `ActivityResultCallback` cũ có thể không còn chạy trong process đã bị kill. Đừng đặt toàn bộ tính đúng của repository vào callback đó. Những thao tác quan trọng phải được **persist trước**, và khi khởi động lại UI đọc source-of-truth mới.


## 13. Android 12: vị trí gần đúng khác vị trí chính xác

Từ Android 12 (API 31), người dùng có thể cho app truy cập **Approximate** thay vì **Precise**, kể cả khi app đã request `ACCESS_FINE_LOCATION`. Với Notes Offline, nếu tính năng “gắn khu vực” chỉ cần vị trí gần đúng, hãy chỉ request `ACCESS_COARSE_LOCATION`. Nếu một tính năng thật sự cần tọa độ chính xác, request `FINE + COARSE` cùng lúc.

### 13.1. Vì sao không request chỉ FINE trên Android 12?

Tài liệu Android lưu ý: trên một số phiên bản Android 12, request chỉ `ACCESS_FINE_LOCATION` có thể bị hệ thống **bỏ qua**; khi app target 31+, logcat có thể báo cần request cùng `ACCESS_COARSE_LOCATION`.

```kotlin
// KHI THẬT SỰ CẦN CHÍNH XÁC:
val locationPermissions = arrayOf(
    Manifest.permission.ACCESS_FINE_LOCATION,
    Manifest.permission.ACCESS_COARSE_LOCATION
)
```

Nếu chỉ cần gần đúng:

```kotlin
// TỐT HƠN cho use case không cần vị trí chính xác:
val locationPermissions = arrayOf(
    Manifest.permission.ACCESS_COARSE_LOCATION
)
```

### 13.2. Đọc kết quả theo mức khả năng

Đừng kiểm tra mỗi `FINE` rồi coi là “không có vị trí” khi `COARSE` đã được cấp.

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

enum class ForegroundLocationAccess {
    PRECISE,
    APPROXIMATE,
    NONE
}

fun currentLocationAccess(
    context: Context
): ForegroundLocationAccess {
    val fine = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    val coarse = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    return when {
        fine -> ForegroundLocationAccess.PRECISE
        coarse -> ForegroundLocationAccess.APPROXIMATE
        else -> ForegroundLocationAccess.NONE
    }
}
```

Trên Android 12+, khi user chọn Approximate, `COARSE` có thể được cấp còn `FINE` bị từ chối. Khi đó:

- Được cung cấp tính năng gắn **khu vực** nếu dữ liệu gần đúng đủ ý nghĩa.
- Không được tự đổi nhãn thành “Vị trí chính xác”.
- Nếu thật cần precise, có thể **giải thích ngữ cảnh rồi xin nâng cấp**, với quyền từ chối.
- Không tự request lại liên tục để ép user chọn precise.

**Chú ý:** `ForegroundLocationAccess.PRECISE` mô tả **mức permission grant**, không bảo đảm mọi GPS fix thực tế có accuracy trong vài mét. Vẫn phải kiểm tra `Location.accuracy`/độ cũ và chất lượng vị trí nhận được từ provider.

### 13.3. Composable request nhiều quyền

```kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.core.content.ContextCompat
import androidx.compose.ui.platform.LocalContext

@Composable
fun PreciseLocationPermissionButton(
    onReady: (ForegroundLocationAccess) -> Unit
) {
    val context = LocalContext.current
    var lastObserved by remember {
        mutableStateOf(currentLocationAccess(context))
    }

    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { _ ->
        // Không suy chỉ từ map callback: đọc trạng thái
        // hiện tại, vì user có thể cấp riêng COARSE.
        lastObserved = currentLocationAccess(context)
        onReady(lastObserved)
    }

    Button(onClick = {
        lastObserved = currentLocationAccess(context)

        if (lastObserved ==
            ForegroundLocationAccess.PRECISE
        ) {
            onReady(lastObserved)
        } else {
            launcher.launch(
                arrayOf(
                    Manifest.permission.ACCESS_FINE_LOCATION,
                    Manifest.permission.ACCESS_COARSE_LOCATION
                )
            )
        }
    }) {
        Text(
            when (lastObserved) {
                ForegroundLocationAccess.PRECISE ->
                    "Đã cho phép vị trí chính xác"
                ForegroundLocationAccess.APPROXIMATE ->
                    "Thử nâng cấp vị trí chính xác"
                ForegroundLocationAccess.NONE ->
                    "Cho phép gắn vị trí"
            }
        )
    }
}
```

**Giới hạn:** Đoạn mã minh họa request nhiều quyền, không bao gồm rationale/Settings/lifecycle recheck đầy đủ như panel CAMERA ở phần 9. `onReady(NONE)` không được gọi API location; `onReady(APPROXIMATE)` chỉ được sử dụng luồng có thể làm việc với vị trí gần đúng. Với N4 chỉ cần COARSE, nên có một button khác chỉ request COARSE; không dùng panel “Precise” này cho mọi ghi chú.

### 13.4. Hạ từ Precise xuống Approximate ở Settings

Khi user giảm độ chính xác trong Settings, Android có thể **restart process** của app. Vì vậy:

- Không kỳ vọng `StateFlow` cũ nhận một callback “permission changed” trong process đã chết.
- Room lưu draft/outbox trước là điều kiện bảo vệ dữ liệu.
- Trong process mới, kiểm tra lại `FINE/COARSE` rồi chọn khả năng tương ứng.
- Không rehydrate một `Location` chính xác cũ và gắn nhãn mới khi không còn quyền/trạng thái phù hợp.
- Nếu cần giữ dữ liệu vị trí đã thu thập hợp lệ từ trước, phải có chính sách retention/privacy rõ; việc thu hồi permission không tự có nghĩa server đã xóa bản ghi cũ.

## 14. Vị trí foreground và background cần xin riêng

`ACCESS_BACKGROUND_LOCATION` không phải “một quyền phụ nhỏ” để request ngay từ startup. Trên Android 10+ có mô hình background location riêng; với app target API 30+ việc request **foreground + background cùng lần** không hợp lệ theo cơ chế Android 11.

### 14.1. Luồng đúng

```mermaid
flowchart TD
    A[User chọn tính năng vị trí] --> B[Request/kiểm tra COARSE hoặc FINE foreground]
    B --> C{Foreground granted?}
    C -- Không --> D[Không sử dụng vị trí, app vẫn dùng]
    C -- Có --> E[Thực hiện tính năng foreground]
    E --> F{Có nhu cầu background thật sự, cốt lõi?}
    F -- Không --> G[Không request BACKGROUND_LOCATION]
    F -- Có --> H[Giải thích lợi ích và privacy]
    H --> I[Luồng background-location phù hợp OS]
    I --> J{Được cấp background?}
    J -- Có --> K[Truy cập theo policy/OS + kiểm tra khi dùng]
    J -- Không --> L[Giữ chức năng foreground]
```

Ở Android 11+ có tình huống người dùng cần vào **Settings** để bật “Allow all the time”; không giả định một request runtime đơn lẻ sẽ luôn hiện lựa chọn background như máy cũ. Điều kiện Google Play với background location cũng nghiêm ngặt cho các use case thực sự cần.

### 14.2. Đồng bộ Room không cần background location

N6 chỉ gửi dữ liệu note đã lưu. Nếu note đã có tọa độ do user gắn khi ứng dụng foreground, Worker upload dữ liệu đó từ Room mà **không cần xin `ACCESS_BACKGROUND_LOCATION`** để làm lại thao tác sensor.

Đừng yêu cầu quyền vị trí mọi lúc chỉ để WorkManager có thể hoạt động khi app đóng. **Quyền truy cập mạng và quyền vị trí là hai vấn đề khác nhau.**

## 15. Photo Picker: chọn đúng một ảnh, không xin toàn bộ thư viện

Với tính năng đính kèm một ảnh, [Android Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker) là lựa chọn ưu tiên: hệ thống cung cấp **URI của ảnh người dùng chọn** mà app không phải xin quyền đọc tất cả ảnh/video.

### 15.1. Compose với `PickVisualMedia`

```kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AddPhotoButton(
    onSelected: (Uri) -> Unit,
    onCancelled: () -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) {
            onSelected(uri)
        } else {
            onCancelled()
        }
    }

    Button(onClick = {
        launcher.launch(
            PickVisualMediaRequest(
                ActivityResultContracts
                    .PickVisualMedia.ImageOnly
            )
        )
    }) {
        Text("Chọn ảnh đính kèm")
    }
}
```

Khi user cancel, `uri == null` không phải exception. Không tạo một attachment row rỗng, không tự request `READ_MEDIA_IMAGES` vì user đã hủy picker.

### 15.2. Photo Picker availability và fallback

`ActivityResultContracts.PickVisualMedia` chọn Photo Picker khi có; AndroidX có đường fallback như `ACTION_OPEN_DOCUMENT` trên thiết bị không hỗ trợ. Hành vi cụ thể phụ thuộc version AndroidX và tính khả dụng picker/module trên thiết bị. Ứng dụng phải test cả nơi có picker và nơi dùng fallback.

Không giả định mọi máy Android cũ đều có UI picker giống nhau, hoặc mọi URI từ provider khác nhau có cùng lifecycle.

### 15.3. URI chỉ biểu thị quyền đọc file được chọn

Một URI:

```text
content://media/picker/.../1000000342
```

không phải đường dẫn filesystem có thể ép `File(uri.path)` để đọc. Dùng `ContentResolver.openInputStream(uri)` theo URI grant hiện tại. Tên/authority là opaque, không suy owner hoặc MIME chắc chắn chỉ từ chuỗi.

**Không đưa URI permission grant vào DataStore như một token vĩnh viễn.** Lưu URI để tham chiếu không có nghĩa hệ thống sẽ giữ quyền đọc nó mãi.

## 16. Android 14: ảnh “Selected Photos” không phải toàn quyền thư viện

Với một ứng dụng tự xây màn gallery bằng MediaStore và request các quyền đọc ảnh/video trên Android 14 (API 34), người dùng có thể chọn **chỉ một tập ảnh/video** thay vì cấp quyền toàn bộ thư viện.

### 16.1. Ba khả năng cần phân biệt

| Trạng thái | Ý nghĩa cho custom gallery |
| --- | --- |
| Full access | Đọc loại media phù hợp trong phạm vi quyền đầy đủ đã cấp |
| Partial access | Chỉ truy cập tập media người dùng chọn; có thể đổi hoặc hết hiệu lực |
| Denied | Không đọc ảnh/video theo quyền đó; chọn Photo Picker hoặc giải thích |

Ở Android 14 với target 34+, quyền `READ_MEDIA_VISUAL_USER_SELECTED` giúp ứng dụng **quản lý luồng chọn lại (reselection)** khi tự duy trì custom gallery. Nếu app chưa hỗ trợ, có chế độ compatibility mà full media permission có thể được cấp **tạm thời trong session** với dữ liệu chỉ được chọn, rồi bị thu hồi khi app background.

### 16.2. Manifest cho custom gallery (chỉ nếu thật sự cần)

```xml
<!-- Ví dụ chỉ khi tự xây gallery cần đọc MediaStore. -->
<uses-permission
    android:name="android.permission.READ_EXTERNAL_STORAGE"
    android:maxSdkVersion="32" />

<uses-permission
    android:name="android.permission.READ_MEDIA_IMAGES" />

<uses-permission
    android:name="android.permission.READ_MEDIA_VIDEO" />

<uses-permission
    android:name="android.permission.READ_MEDIA_VISUAL_USER_SELECTED" />
```

Đây không phải Manifest mặc định cho Notes Offline sử dụng Photo Picker. Khi chỉ chọn vài ảnh qua Photo Picker, **không cần khai báo ba quyền media trên**.

### 16.3. Query permission thực thay vì tin cache

Ví dụ khi custom gallery chỉ có ảnh:

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

enum class ImageLibraryAccess {
    FULL_OR_COMPAT_SESSION,
    SELECTED_ONLY,
    NONE
}

fun currentImageLibraryAccess(
    context: Context
): ImageLibraryAccess {
    fun granted(permission: String): Boolean =
        ContextCompat.checkSelfPermission(
            context,
            permission
        ) == PackageManager.PERMISSION_GRANTED

    return when {
        Build.VERSION.SDK_INT >= 34 -> {
            when {
                granted(
                    Manifest.permission.READ_MEDIA_IMAGES
                ) -> ImageLibraryAccess.FULL_OR_COMPAT_SESSION

                granted(
                    Manifest.permission
                        .READ_MEDIA_VISUAL_USER_SELECTED
                ) -> ImageLibraryAccess.SELECTED_ONLY

                else -> ImageLibraryAccess.NONE
            }
        }

        Build.VERSION.SDK_INT >= 33 -> {
            if (granted(
                Manifest.permission.READ_MEDIA_IMAGES
            )) {
                ImageLibraryAccess.FULL_OR_COMPAT_SESSION
            } else {
                ImageLibraryAccess.NONE
            }
        }

        else -> {
            if (granted(
                Manifest.permission.READ_EXTERNAL_STORAGE
            )) {
                ImageLibraryAccess.FULL_OR_COMPAT_SESSION
            } else {
                ImageLibraryAccess.NONE
            }
        }
    }
}
```

**Cảnh báo về compatibility mode:** `FULL_OR_COMPAT_SESSION` được đặt tên cố ý để tránh tuyên bố mọi URI đều truy cập được. Kết quả `READ_MEDIA_IMAGES` có thể phản ánh **temporary session grant** trong một số chế độ tương thích Android 14. Hàm trên là snapshot quyền theo API nhưng **không đủ để suy quyền truy cập media vĩnh viễn hoặc tất cả file**. Nếu app kiểm soát re-selection, cần request đúng nhóm media + `READ_MEDIA_VISUAL_USER_SELECTED` theo hướng dẫn version/target và đánh giá trạng thái thật sau result. Không lưu Enum `FULL_OR_COMPAT_SESSION` qua background/process restart.

### 16.4. Refresh khi quay về foreground

Android khuyên custom gallery:

- Recheck permission ở `onResume`.
- Query lại `MediaStore`, không tin danh sách thumbnail cũ.
- Cho phép user chọn thêm/đổi tập ảnh qua thao tác rõ.
- Xử lý URI không còn truy cập được, dù file từng hiển thị.
- Không coi danh sách rỗng là “thư viện thiết bị trống” khi chỉ có partial/denied grant.

**Trình bày UX:** “Bạn chỉ đang chia sẻ các ảnh đã chọn” tốt hơn là “Không có ảnh nào”.

## 17. URI grant tạm thời và tác vụ tải lên bằng WorkManager

### 17.1. Trường hợp hỏng: chỉ enqueue URI

```text
t0  User chọn ảnh -> app nhận URI
t1  App ghi chuỗi URI vào Room
t2  App đóng / device restart / grant hết hạn
t3  Worker nhận mạng, mở URI
t4  SecurityException hoặc FileNotFoundException
```

Một URI string **không đủ** làm chứng minh app còn quyền đọc. Việc upload image vài ngày sau càng không được dựa trên grant session.

### 17.2. Hai phương án dữ liệu bền hơn

**Phương án A — sao chép nội dung đã được cấp vào app-private storage trước khi enqueue:**

1. User chọn ảnh.
2. App mở URI khi grant hợp lệ, copy vào file riêng account được quản lý.
3. Ghi metadata của private file và mutation upload vào Room transaction phù hợp.
4. Worker đọc **file app sở hữu**, không cần grant Photo Picker lúc đó.
5. Khi account bị xóa, dọn file/private attachment cùng outbox theo chính sách.

**Phương án B — persist URI permission khi provider và flow hỗ trợ:**

- Với picker/SAF được hỗ trợ, dùng `takePersistableUriPermission` khi có quyền persist và chỉ cho đúng mode grant.
- Không chắc mọi provider/URI đều hỗ trợ; xử lý exception.
- Khi không còn cần, gọi `releasePersistableUriPermission` phù hợp.
- Ngay cả persisted grant vẫn phải xử lý file bị user xóa/chuyển hoặc provider không còn khả dụng.

### 17.3. Hàm copy URI vào private file có xử lý lỗi

Ví dụ helper chạy ngoài main thread. Caller phải cấp `directoryKey` nội bộ hợp lệ của account và chọn một thư mục nằm **trong `filesDir`**, không tự nối chuỗi từ URI/filename do provider cung cấp.

```kotlin
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileNotFoundException
import java.io.IOException
import java.util.UUID

sealed interface AttachmentImport {
    data class Saved(
        val file: File
    ) : AttachmentImport

    data object PermissionLost : AttachmentImport
    data object MissingSource : AttachmentImport

    data class OtherFailure(
        val reason: String
    ) : AttachmentImport
}

suspend fun importPhotoIntoPrivateStorage(
    context: Context,
    uri: Uri,
    directoryKey: String
): AttachmentImport = withContext(Dispatchers.IO) {
    require(
        Regex("acct_[a-f0-9]{32}")
            .matches(directoryKey)
    )

    val directory = File(
        context.filesDir,
        "account-attachments/" + directoryKey
    )

    if (!directory.exists() &&
        !directory.mkdirs()
    ) {
        return@withContext AttachmentImport.OtherFailure(
            "Không tạo được thư mục"
        )
    }

    val output = File(
        directory,
        UUID.randomUUID().toString() + ".jpg"
    )

    try {
        val source = context.contentResolver
            .openInputStream(uri)
            ?: return@withContext
                AttachmentImport.MissingSource

        source.use { input ->
            output.outputStream().use { target ->
                input.copyTo(target)
            }
        }

        AttachmentImport.Saved(output)
    } catch (denied: SecurityException) {
        output.delete()
        AttachmentImport.PermissionLost
    } catch (missing: FileNotFoundException) {
        output.delete()
        AttachmentImport.MissingSource
    } catch (io: IOException) {
        output.delete()
        AttachmentImport.OtherFailure(
            "Không thể sao chép ảnh"
        )
    }
}
```

**Giới hạn triển khai quan trọng:**

- Ví dụ giả định ảnh đầu ra mang đuôi `.jpg`; app thật phải xác minh MIME/định dạng, dung lượng tối đa, nội dung không an toàn, không đổi đuôi giả theo ý thích.
- Nên ghi vào **file tạm**, fsync/rename phù hợp, rồi mới tạo row Room tham chiếu, và có dọn orphan nếu process chết giữa file copy và Room commit.
- Không xóa tệp nguồn do user chọn; chỉ quản lý bản sao trong private storage.
- Nếu user chuyển account giữa copy, cần bảo vệ account ownership/generation; không để ảnh A được lưu vào thư mục B.
- Sau khi import thành công mới enqueue upload mutation. Nếu import thất bại, giữ draft và hiển thị “Chọn lại ảnh”, không enqueue đường dẫn không tồn tại.
- Không xuất `File` nội bộ/đường dẫn vào logs hoặc URL từ xa một cách tùy tiện.

### 17.4. Persist URI grant khi phù hợp

```kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri

fun tryPersistReadPermission(
    context: Context,
    uri: Uri
): Boolean {
    return try {
        context.contentResolver
            .takePersistableUriPermission(
                uri,
                Intent.FLAG_GRANT_READ_URI_PERMISSION
            )
        true
    } catch (denied: SecurityException) {
        false
    } catch (invalid: IllegalArgumentException) {
        false
    }
}
```

Theo tài liệu Photo Picker, có trường hợp app cần persist media URI grant cho tác vụ lâu dài; nhưng điều này vẫn tùy URI/provider contract, và không loại bỏ việc kiểm tra quyền tại lúc sử dụng. Nếu không persist được, **không tự tuyên bố đã có quyền vĩnh viễn**.

## 18. Android 13: POST_NOTIFICATIONS là quyền tùy chọn cho nhiều tính năng

Trên Android 13 (API 33)+, một app gửi non-exempt notifications cần `POST_NOTIFICATIONS` theo quy định. Với Notes Offline:

- User từ chối notification **không** có nghĩa không được lưu note vào Room.
- WorkManager có thể tiếp tục sync theo điều kiện nền; UI mở app có thể tự đọc Room để hiện trạng thái.
- Nếu notification cần để đáp ứng một loại foreground service, cần tuân rule FGS riêng; **user từ chối POST_NOTIFICATIONS không mặc định cấm khởi chạy mọi FGS**.
- Người dùng có thể tắt notifications ở cấp app hoặc channel trong Settings sau khi từng grant.
- Các notification có exception đặc biệt theo loại (ví dụ media/call) không phải lý do để Notes Offline giả dạng loại đó.

### 18.1. Composable xin quyền thông báo

```kotlin
import android.Manifest
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun EnableSyncNotificationsButton(
    onPermissionResult: (Boolean) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        onPermissionResult(granted)
    }

    Button(onClick = {
        if (Build.VERSION.SDK_INT >= 33) {
            launcher.launch(
                Manifest.permission.POST_NOTIFICATIONS
            )
        } else {
            // API cũ không có runtime request tương tự.
            // Vẫn có thể bị user tắt notifications.
            onPermissionResult(true)
        }
    }) {
        Text("Bật thông báo đồng bộ")
    }
}
```

**Lưu ý:** `onPermissionResult(true)` trên API cũ ở ví dụ chỉ báo **không cần xin runtime permission theo cách API 33**, **không chứng minh notifications thực sự được bật**. Để biết khả năng gửi notification, dùng `NotificationManagerCompat.areNotificationsEnabled()` và chính sách channel/runtime tương ứng.

### 18.2. Kiểm tra khả năng thông báo thực tế

```kotlin
import android.content.Context
import androidx.core.app.NotificationManagerCompat

fun notificationsEnabled(context: Context): Boolean {
    return NotificationManagerCompat
        .from(context)
        .areNotificationsEnabled()
}
```

Với một notification channel riêng cho sync, kiểm tra trạng thái channel nếu UX cần chi tiết. Không dùng mỗi `POST_NOTIFICATIONS == GRANTED` rồi suy mọi channel đều phát được thông báo.

## 19. Camera/microphone privacy toggles và quyền sử dụng khi foreground

Một camera request được grant có thể vẫn thất bại vì:

- User bật privacy toggle chặn camera hoặc microphone ở cấp thiết bị.
- App rời foreground; while-in-use permission không còn hiệu lực cho việc truy cập tài nguyên từ nền như mong muốn.
- Camera/microphone bị app khác giữ; phần cứng đang lỗi.
- Permission bị thay đổi/thu hồi trong Settings.
- Foreground service type và runtime prerequisites không hợp lệ.

**Kết luận:** Permission check là **điều kiện cần**, không phải cam kết thiết bị sẽ trả dữ liệu. Ở boundary CameraX/MediaRecorder/LocationManager cần xử lý kết quả lỗi cụ thể và phục hồi UI.

### 19.1. Android 14 và foreground services

Một app target 34+ trên Android 14+ muốn tạo foreground service type `camera`/`microphone`/`location` cần đúng Manifest permissions và while-in-use conditions. `checkSelfPermission()==GRANTED` khi app background **không tự chứng minh** hiện có thể dùng tài nguyên.

Android có thể ném `SecurityException` ngay lúc tạo FGS khi không đáp ứng prerequisite. Đừng cố xin permission từ Worker/Service background bằng runtime dialog, và không chọn type sai để “vượt rào”.

Nguồn: [Restrictions on starting FGS from background](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start).

### 19.2. App không cần vừa đang sync vừa mở camera

WorkManager upload tệp **đã được app lưu hợp pháp**. Không có lý do gọi lại CameraX trong Worker chỉ để tái tạo ảnh một lần nữa. Tách **thu thập dữ liệu foreground theo permission** khỏi **đồng bộ dữ liệu bền vững ở background**.

## 20. Quyền đặc biệt không đi qua RequestPermission

Một số khả năng của Android không phải dangerous runtime permission bình thường, ví dụ:

- Quyền hiển thị trên ứng dụng khác (overlay);
- Truy cập toàn bộ tệp ở những use case rất hẹp;
- Exact alarm access trong những trường hợp OS yêu cầu;
- Quản lý các thiết lập đặc biệt khác.

Không viết:

```kotlin
// PHẢN VÍ DỤ: không dùng như một dangerous permission.
launcher.launch("android.permission.SYSTEM_ALERT_WINDOW")
```

Đúng là dùng **Settings intent và API truy vấn đặc biệt** theo tài liệu từng loại, giải thích quyền chỉ khi tính năng cốt lõi thật sự cần, rồi kiểm tra lại khi user trở về app. Một số quyền phải đáp ứng chính sách Google Play riêng. Notes Offline upload ghi chú không cần overlay, all-files access hay exact alarm chỉ để gửi Room outbox.

## 21. Chặn tác vụ nền khi thiếu quyền, không đặt vòng retry vô hạn

Giả sử user đã chọn ảnh nhưng app **chưa copy** được vào private storage. Một WorkManager upload chạy sau khi URI grant hết hạn có thể nhận `SecurityException`. Đây không phải lỗi “server 503” và **không** nên trả `Result.retry()` mỗi 30 giây vô thời hạn.

### 21.1. Mô hình trạng thái attachment

```kotlin
sealed interface AttachmentReadiness {
    data class Ready(
        val localFileId: String
    ) : AttachmentReadiness

    data object NeedsUserReselection :
        AttachmentReadiness

    data object Importing : AttachmentReadiness

    data class Failed(
        val message: String
    ) : AttachmentReadiness
}
```

Với một outbox command chứa file:

| Điều kiện | Xử lý |
| --- | --- |
| File private còn, đúng account và đọc được | Gửi theo WorkManager |
| URI grant bị mất nhưng file private đã copy xong | **Không cần** URI để upload bản copy |
| Chỉ còn URI không đọc được | Lưu `NEEDS_RESELECT`/tương đương, thông báo user sau khi mở app |
| User từ chối thêm ảnh | Vẫn lưu note text, không bắt ép |
| Server tạm lỗi, payload đã sẵn sàng | Retry có backoff/idempotency |
| Credential tài khoản đã logout | `NEEDS_AUTH`, không dùng token account khác |
| WorkManager bị stop trong lúc gửi | Giữ outbox và đối soát kết quả remote chưa rõ |

### 21.2. Quyền được cấp tạm thời không phải constraint WorkManager

`Constraints.NetworkType.CONNECTED` là điều kiện mạng, không tự kiểm tra quyền camera, microphone hoặc URI grant. WorkManager không có built-in “wait until user grants CAMERA” constraint để bật permission prompt. Muốn tiếp tục khi cần user:

1. Persist trạng thái nghiệp vụ `NEEDS_USER_ACTION`/`NEEDS_RESELECT` trong Room.
2. Worker kết thúc lượt có chủ đích, không làm vòng retry vô hạn.
3. Khi app foreground và user chọn lại ảnh/cấp quyền, cập nhật file/mutation theo transaction phù hợp.
4. Scheduler đánh thức Worker sau khi dữ liệu đã sẵn sàng và auth hợp lệ.

**Không** dùng `Result.failure()` để xóa mutation khỏi Room: WorkRequest và outbox là hai lớp riêng.

## 22. Room: lưu note text được ngay cả khi không cấp quyền thiết bị

### 22.1. Entity ghi chú với dữ liệu tùy chọn

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "local_notes",
    primaryKeys = ["accountId", "noteId"]
)
data class LocalNoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val latitude: Double?,
    val longitude: Double?,
    val locationAccuracyMeters: Float?,
    val localRevision: Long,
    val dirty: Boolean
)
```

Nếu user không cấp location, lưu `latitude=null, longitude=null` và trạng thái feature-level phù hợp. Đừng gắn một tọa độ giả, và không ép app phải có location để tạo note.

### 22.2. Đặc tả Repository

```kotlin
interface NotesRepository {
    suspend fun saveText(
        accountId: String,
        noteId: String,
        title: String,
        body: String
    )

    suspend fun attachImportedPhoto(
        accountId: String,
        noteId: String,
        localFileId: String
    )

    suspend fun attachLocation(
        accountId: String,
        noteId: String,
        latitude: Double,
        longitude: Double,
        accuracyMeters: Float
    )
}
```

**Ranh giới trách nhiệm:**

- UI/Android adapter lấy vị trí/ảnh **khi được phép**.
- Repository chỉ nhận **dữ liệu đã thu thập hợp lệ** và ghi Room theo đúng account.
- Khi permission denied, UI **không** gọi `attachLocation` với dữ liệu tự chế.
- Khi đã có file private, upload Worker không phụ thuộc vào quyền Photo Picker gốc.
- Các mutation tạo trong Room phải có `mutationId`/sequence/payload snapshot để sync an toàn.

### 22.3. Không kết hợp xóa quyền và xóa dữ liệu đã lưu một cách mù

User thu hồi CAMERA hoặc LOCATION không tự gửi yêu cầu xóa những ghi chú đã được lưu hợp lệ trước đó khỏi server. Nếu sản phẩm có chính sách “xóa dữ liệu vị trí đã lưu” thì cần một **hành động riêng**, scope rõ và đồng bộ thay đổi xóa theo hợp đồng server. Tránh suy từ permission revocation rằng tất cả dữ liệu đã thu thập trước đây được phép/không được phép giữ theo bất kỳ quy tắc duy nhất; quyền và retention là các lớp khác nhau.

## 23. ViewModel: biểu diễn permission như trạng thái quan sát được nhưng có hạn

### 23.1. UI state giàu ngữ nghĩa

```kotlin
sealed interface DeviceFeatureUiState {
    data object Idle : DeviceFeatureUiState

    data object Checking :
        DeviceFeatureUiState

    data class Available(
        val detail: String
    ) : DeviceFeatureUiState

    data class PermissionRequired(
        val explanation: String
    ) : DeviceFeatureUiState

    data class Limited(
        val detail: String
    ) : DeviceFeatureUiState

    data class NeedsSettings(
        val explanation: String
    ) : DeviceFeatureUiState

    data class Error(
        val message: String
    ) : DeviceFeatureUiState
}
```

Không định nghĩa UI state `PermissionAlwaysGranted` chỉ vì một lần callback `RequestPermission(true)`: quyền one-time có thể hết hoặc bị thu hồi trước lần thao tác sau.

### 23.2. ViewModel giữ ý định, Android UI kiểm tra quyền

```kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

class AttachmentViewModel : ViewModel() {
    private val mutableState =
        MutableStateFlow<DeviceFeatureUiState>(
            DeviceFeatureUiState.Idle
        )

    val uiState: StateFlow<DeviceFeatureUiState> =
        mutableState

    fun onPermissionDeclined() {
        mutableState.value =
            DeviceFeatureUiState.PermissionRequired(
                "Bạn vẫn có thể lưu ghi chú " +
                    "không có ảnh."
            )
    }

    fun onPhotoImported() {
        mutableState.value =
            DeviceFeatureUiState.Available(
                "Ảnh đã được sao chép vào ứng dụng."
            )
    }

    fun onSourceUnavailable() {
        mutableState.value =
            DeviceFeatureUiState.NeedsSettings(
                "Ảnh đã chọn không còn truy cập được. " +
                    "Bạn có thể chọn lại."
            )
    }
}
```

**Lưu ý:** ViewModel giữ thông điệp/ý định UI. Khi user nhấn lại tính năng, Compose/adapter **vẫn phải đọc quyền của hệ thống**. `StateFlow.value=Available` không cấp camera permission hoặc URI grant cho Worker.

### 23.3. One-shot action không đặt bừa trong composition

Không viết:

```kotlin
// PHẢN VÍ DỤ:
@Composable
fun BadScreen() {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { }
    launcher.launch(Manifest.permission.CAMERA)
}
```

Thân Composable có thể chạy lại rất nhiều lần và launcher chưa chắc đã đăng ký sẵn khi gọi trực tiếp. Gọi từ `onClick` hoặc một effect có kiểm soát sau composition với state sự kiện rõ.

## 24. Kiến trúc tách UI permission và background work

```mermaid
flowchart TD
    U[User chọn chụp/chọn ảnh/gắn vị trí] --> G[UI permission/Picker gate]
    G -->|Granted & đủ lifecycle| DEV[Android Camera/Location/ContentResolver]
    G -->|Denied| FALL[Giữ note text, chọn cách khác]
    DEV -->|Có dữ liệu hợp lệ| R[Repository]
    R --> TX[Room transaction]
    TX --> NOTE[(Local notes + attachments)]
    TX --> OUT[(Outbox mutations)]
    OUT --> WM[WorkManager có network constraints]
    WM --> WORK[CoroutineWorker]
    WORK --> CHECK[Kiểm tra file private + auth + outbox state]
    CHECK -->|Ready| API[Upload API + ACK]
    CHECK -->|Source missing| NEED[Persist NeedsReselection]
    API --> OUT
    NEED --> OUT
    NOTE --> FLOW[Room Flow]
    OUT --> FLOW
    FLOW --> UI[Compose render theo state]
    FALL --> UI
```

### 24.1. Vì sao đường đi này có khả năng phục hồi?

- Nếu CAMERA chỉ được cấp một lần, app vẫn giữ file đã chụp vào storage do app quản lý (nếu đã lưu).
- Nếu Media URI hết hiệu lực, có thể chỉ cần chọn lại ảnh thay vì mất cả note.
- Nếu user tắt notification, dữ liệu vẫn sync khi WorkManager cho phép; chỉ khả năng thông báo thay đổi.
- Nếu permission bị revoke/OS kill process, draft/outbox còn trong Room.
- Nếu server timeout sau khi nhận mutation, lưu trạng thái UNCERTAIN và đối soát; không gắn việc này vào CAMERA permission.
- Nếu user chuyển account A → B, Worker A không dùng token B để gửi file A.

### 24.2. Không đòi user cấp quyền “để sync dữ liệu đã lưu”

Nếu đã có một file nội bộ hoặc dữ liệu note trong Room, upload thường không cần quyền camera/location/media chỉ để đọc **dữ liệu do ứng dụng sở hữu**. Xin lại quyền vào mỗi lần sync là dấu hiệu kiến trúc chưa tách thu thập dữ liệu và đồng bộ.

## 25. Quyết định ở ranh giới API: check, try, recover

Một hệ thống vững không coi permission như `Boolean` gắn với suốt lifecycle; nó mô tả **các kết quả** của thao tác device API.

### 25.1. Result cho một operation

```kotlin
sealed interface DeviceOperationResult<out T> {
    data class Success<T>(
        val value: T
    ) : DeviceOperationResult<T>

    data object NeedsPermission :
        DeviceOperationResult<Nothing>

    data object TemporarilyUnavailable :
        DeviceOperationResult<Nothing>

    data class Failed(
        val safeMessage: String
    ) : DeviceOperationResult<Nothing>
}
```

### 25.2. Adapter kiểm tra trước khi mở thiết bị

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

interface CameraSession {
    suspend fun takePhoto(): ByteArray
}

suspend fun tryTakePhoto(
    context: Context,
    camera: CameraSession
): DeviceOperationResult<ByteArray> {
    val granted = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED

    if (!granted) {
        return DeviceOperationResult.NeedsPermission
    }

    return try {
        DeviceOperationResult.Success(
            camera.takePhoto()
        )
    } catch (security: SecurityException) {
        DeviceOperationResult.NeedsPermission
    } catch (
        unavailable: android.hardware.camera2.CameraAccessException
    ) {
        DeviceOperationResult.TemporarilyUnavailable
    }
}
```

**Đây là boundary minh họa**, không phải CameraX/camera2 implementation hoàn chỉnh. Trong production phải xử lý cancellation (`CancellationException` được propagate), giới hạn bộ nhớ (không bắt buộc đọc cả ảnh vào ByteArray), lỗi I/O và điều kiện lifecycle/foreground. Không bắt mọi exception rồi kết luận “người dùng đã từ chối” — camera cũng có thể hỏng hoặc bị chiếm.

### 25.3. User đã cấp quyền nhưng thao tác vẫn bị chặn

Khi gặp lỗi `SecurityException`, có thể recheck permission và đưa UI về flow quyền, **nhưng đừng retry tự động mở thiết bị liên tục**. Nếu có lỗi thiết bị khác (camera in use), hiển thị “Camera tạm không khả dụng” thay vì ép người dùng cấp thêm quyền vô ích.

## 26. Không có quyền và không có dữ liệu là hai trạng thái khác nhau

Một note chưa gắn vị trí có thể vì:

- User chọn **Bỏ qua** dù quyền đang có.
- User từ chối permission.
- User cấp approximate nhưng tính năng optional precise không được thực hiện.
- Location provider chưa có fix.
- GPS tắt.
- App bị kill giữa lúc lấy dữ liệu.
- Kết quả đã lấy bị từ chối lưu vì account thay đổi.

Không tự chuyển tất cả thành một thông báo “Permission denied” — có thể làm user hiểu sai hoặc kích hoạt xin quyền không cần thiết.

Một state gợi ý:

```kotlin
enum class LocationFieldStatus {
    NOT_REQUESTED,
    OMITTED_BY_USER,
    WAITING_FOR_PERMISSION,
    WAITING_FOR_FIX,
    ATTACHED_APPROXIMATE,
    ATTACHED_PRECISE,
    UNAVAILABLE
}
```

**Đây là state nghiệp vụ có thể lưu nếu thật cần**, khác với việc lưu `permissionGranted=true` để làm nguồn sự thật của OS. Cần tránh lưu trạng thái quá chi tiết/nhạy cảm nếu không phục vụ trải nghiệm thật.


## 27. Tách decision logic khỏi Android để test nhanh

Permission request thuộc Android framework, nhưng quyết định **nên làm gì khi có/không có khả năng truy cập** có thể tách thành pure Kotlin.

### 27.1. Chính sách vị trí theo capability

```kotlin
enum class LocationGoal {
    OPTIONAL_APPROXIMATE,
    REQUIRES_PRECISE
}

sealed interface LocationDecision {
    data object UseApproximate : LocationDecision
    data object UsePrecise : LocationDecision
    data object ExplainAndRequest : LocationDecision
    data object OfferPreciseUpgrade : LocationDecision
}

fun decideLocation(
    access: ForegroundLocationAccess,
    goal: LocationGoal
): LocationDecision =
    when (goal) {
        LocationGoal.OPTIONAL_APPROXIMATE ->
            when (access) {
                ForegroundLocationAccess.PRECISE,
                ForegroundLocationAccess.APPROXIMATE ->
                    LocationDecision.UseApproximate

                ForegroundLocationAccess.NONE ->
                    LocationDecision.ExplainAndRequest
            }

        LocationGoal.REQUIRES_PRECISE ->
            when (access) {
                ForegroundLocationAccess.PRECISE ->
                    LocationDecision.UsePrecise

                ForegroundLocationAccess.APPROXIMATE ->
                    LocationDecision.OfferPreciseUpgrade

                ForegroundLocationAccess.NONE ->
                    LocationDecision.ExplainAndRequest
            }
    }
```

Đối với `OPTIONAL_APPROXIMATE`, nếu máy có FINE, ta vẫn **chủ động chỉ cần độ chính xác xấp xỉ** cho chức năng — không thu thập quá mức chỉ vì hệ thống đã grant nhiều hơn.

### 27.2. Pure unit tests

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class LocationDecisionTest {

    @Test
    fun approximateGrantedStillSupportsBasicFeature() {
        val result = decideLocation(
            access =
                ForegroundLocationAccess.APPROXIMATE,
            goal = LocationGoal.OPTIONAL_APPROXIMATE
        )

        assertEquals(
            LocationDecision.UseApproximate,
            result
        )
    }

    @Test
    fun approximateDoesNotBecomePrecise() {
        val result = decideLocation(
            access =
                ForegroundLocationAccess.APPROXIMATE,
            goal = LocationGoal.REQUIRES_PRECISE
        )

        assertEquals(
            LocationDecision.OfferPreciseUpgrade,
            result
        )
    }

    @Test
    fun deniedDoesNotCreateFakeCoordinates() {
        val result = decideLocation(
            access = ForegroundLocationAccess.NONE,
            goal = LocationGoal.OPTIONAL_APPROXIMATE
        )

        assertEquals(
            LocationDecision.ExplainAndRequest,
            result
        )
    }

    @Test
    fun preciseCanSatisfyPreciseFeature() {
        assertEquals(
            LocationDecision.UsePrecise,
            decideLocation(
                access = ForegroundLocationAccess.PRECISE,
                goal = LocationGoal.REQUIRES_PRECISE
            )
        )
    }
}
```

Những test này xác minh **decision logic**, không thể chứng minh Android thật hiển thị dialog, user chọn option nào hoặc permission bị OS thu hồi. Phần sau cần test instrumentation/UI trên thiết bị/emulator.

### 27.3. Vì sao pure tests vẫn hữu ích?

Khi feature phình to, nhiều class có thể gọi `checkSelfPermission` riêng và tự hiểu “COARSE=GRANTED nhưng FINE=DENIED” khác nhau. Một policy chung giúp:

- Unit test dễ dàng cho những tình huống bị giới hạn.
- Không lẫn requirement “độ chính xác cao” với permission callback Boolean.
- Tách rõ hành động **xin quyền** khỏi hành động **sử dụng dữ liệu**.
- Không biến failure của framework thành bug nghiệp vụ hoặc dữ liệu sai.

## 28. Android instrumentation: kiểm tra quyền thật khi Activity foreground

### 28.1. Test helper đọc current grant

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

fun isCameraGranted(context: Context): Boolean =
    ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED
```

Trong instrumentation test, có thể assert giá trị này với permission đã được thiết lập **từ shell/Settings test fixture**. Tránh để test tự đoán trạng thái permission từ lần chạy trước của emulator.

### 28.2. Một test cần điều kiện đầu vào kiểm soát được

Ví dụ test đơn vị “camera denied dẫn tới fallback”:

```text
Fixture:
  DEVICE=API 30
  targetSdk=30
  CAMERA đã revoke bởi ADB trước khi bắt đầu test
  Feature note text N01 đã có trong Room

Steps:
  1. Mở editor N01.
  2. Nhấn "Chụp ảnh".
  3. Nếu hệ thống hiển thị prompt, chọn Deny.
  4. Kiểm tra UI có lựa chọn lưu không ảnh.
  5. Nhấn Lưu text.

Asserts:
  - Không crash
  - Không tạo ảnh giả
  - Note text được lưu trong Room
  - Nút Settings/Bỏ qua có UX hợp lý
```

Với runtime dialog của hệ thống, test UI có thể cần UI Automator để tương tác với dialog ngoài Compose hierarchy. Text/nút system dialog khác theo locale, API và ROM; ưu tiên selector tài nguyên/harness phù hợp, không phụ thuộc tuyệt đối vào chuỗi tiếng Anh trên mọi máy.

### 28.3. Phân biệt kiểm thử “denied” và “don't ask again”

Một lần Deny sau cài mới không giống trạng thái hệ thống không còn hiển thị prompt sau nhiều lần từ chối. Cần test riêng:

- Lần đầu chưa request.
- Deny một lần rồi vào lại tính năng.
- Deny lần hai/hệ thống không hiện dialog nữa khi áp dụng.
- Regrant bằng Settings.
- Revoke bằng Settings.
- Process chết rồi mở lại.

**Không** assert “`shouldShowRequestPermissionRationale()==false` nghĩa permanently denied” trong unit/instrumentation test; logic đó sai về ý nghĩa API.

### 28.4. Test `ON_RESUME` recheck

```text
Trạng thái ban đầu:
  CAMERA=GRANTED, UI hiển thị nút Chụp

Test:
  1. Mở App Settings từ nút UI.
  2. User/ADB đổi CAMERA thành DENIED.
  3. Quay về app hoặc khởi động lại nếu bị kill.

Kỳ vọng:
  - UI không tiếp tục coi CAMERA được cấp
  - Nhấn Chụp không mở camera ngay
  - Có đường bỏ qua hoặc xin lại khi user chọn
  - Note N01 trong Room vẫn còn
```

Nếu permission revoke làm process bị kill thì test phải xử lý **launch mới**, không chờ một callback của instance Activity cũ.

## 29. Test one-time permission và process death

### 29.1. One-time là trạng thái runtime không phải clock ứng dụng

Một test Android 11+:

1. App vừa cài hoặc đã reset permission, user mở màn ghi âm N01.
2. User chọn `RECORD_AUDIO → Only this time`.
3. Trong lúc màn visible, app ghi một đoạn âm thanh và lưu thành file private A:N01.
4. User rời app/đóng màn.
5. Quyền one-time có thể hết theo chính sách nền tảng; không tự đặt giả định “sau đúng 60 giây” trên mọi máy.
6. Lần tiếp theo user mở tính năng ghi âm, app **check lại** permission và request đúng lúc nếu cần.
7. WorkManager upload file private đã lưu, **không cần mở microphone**.

**Asserts quan trọng:** file chỉ được upload nếu đã được lưu hợp lệ, không có `GlobalScope` cố ghi âm sau khi Activity đóng, không có quyền microphone được lưu như `foreverGranted=true`.

### 29.2. Test khi revocation kill process

```text
t0: ViewModel có state "đang ghi âm".
t1: Room đã lưu note text + metadata hợp lệ.
t2: User thu hồi RECORD_AUDIO trong Settings.
t3: OS có thể kết thúc process.
t4: Người dùng mở lại app.
```

Kỳ vọng ở t4:

- Draft text vẫn lấy được từ Room.
- Không tự mở micro trong process mới.
- UI nói rõ phần ghi âm trước đó có/không có file đã lưu.
- Nếu bản ghi chưa hoàn tất và file không hợp lệ, repository dọn orphan/hiển thị lỗi.
- Không coi permission revoked là trigger tự động xóa note/server data.

### 29.3. Test fallback khi device không có sensor

Ngay cả khi permission được cấp, thiết bị có thể không có camera/không hỗ trợ microphone path muốn dùng. Cần test `PackageManager.hasSystemFeature` hoặc adapter tương đương, xử lý exception, và đưa user về tính năng ghi chú text — không đổ lỗi “Bạn đã từ chối quyền” khi vấn đề là phần cứng.

## 30. Kiểm thử Media URI và Photo Picker

### 30.1. Photo Picker: chọn, hủy, mất quyền

| Ca | Hành động | Kết quả cần xác minh |
| --- | --- | --- |
| P01 | User nhấn Chọn ảnh và chọn một ảnh | Có URI, import vào private file thành công |
| P02 | User đóng Photo Picker không chọn | Callback null, note vẫn nguyên, không có attachment rỗng |
| P03 | Import URI khi quyền còn | File app-private tồn tại, metadata đúng account |
| P04 | URI mất quyền trước import | Trả `PermissionLost`, không enqueue file hỏng |
| P05 | Ảnh bị xóa từ provider | Trả `MissingSource`/I/O phù hợp, user có thể chọn lại |
| P06 | Process chết sau copy nhưng trước Room insert | Cơ chế dọn orphan hoặc commit/recovery có mục đích |
| P07 | WorkManager thức dậy sau 2 ngày | Đọc private file, không xin quyền media lại |
| P08 | User chuyển A → B khi import A | Không lưu file A vào không gian B |
| P09 | Tài khoản A bị xóa local | Dọn private attachment/URI grant theo policy |
| P10 | App dùng custom gallery Android 14 | Partial access và reselection hoạt động |
| P11 | App chuyển foreground→background | Không tin URI/session grant cũ |
| P12 | AndroidX picker fallback qua SAF | Đúng access/grant lifecycle, không phụ thuộc implementation cố định |

### 30.2. Fake ContentResolver adapter

Để test không cần ảnh thật, đưa việc đọc URI vào interface:

```kotlin
interface UriContentReader {
    suspend fun readBytes(
        uri: String
    ): ByteArray
}

sealed interface ImportOutcome {
    data class Imported(
        val localFileId: String
    ) : ImportOutcome

    data object NeedsReselection : ImportOutcome
    data object StorageUnavailable : ImportOutcome
}
```

Test `UriContentReader` fake ném `SecurityException` tại thời điểm đọc, không ném ngay lúc URI được chọn. Điều đó mô phỏng đúng race “URI từng được cấp, nhưng Worker chạy muộn đã mất quyền”. Implementation production có thể stream file thay vì trả ByteArray lớn.

### 30.3. Kiểm tra cấp quyền persist

Nếu sản phẩm chọn `takePersistableUriPermission`:

- Test với URI thực sự hỗ trợ persist và URI không hỗ trợ.
- Không ghi nhận `persisted=true` khi method ném `SecurityException`.
- Tránh tích lũy vô hạn persisted grants; release những grant không còn dùng.
- Tạo kế hoạch phục hồi khi file từ provider đã bị xóa dù grant còn.
- Kiểm tra quyền URI **tại thời điểm mở stream**, không chỉ lúc ghi URI vào Room.

## 31. ADB: tái hiện revoke, reset và grant trên emulator

Các lệnh dưới đây **để người học thử trên emulator/thiết bị test**, không phải lệnh đã chạy đối với repository trong bước viết bài. Thay `com.example.notes` bằng package ID thật và bảo đảm permission có trong Manifest.

### 31.1. Xem trạng thái package và permission flags

```bash
adb shell getprop ro.build.version.sdk
adb shell dumpsys package com.example.notes
```

Trong `dumpsys package`, tìm `runtime permissions` và permission flags như `user-set`/`user-fixed` khi có. Flags là dữ liệu chẩn đoán, không phải API để app runtime kết luận chắc chắn mọi “permanently denied” state của user.

### 31.2. Revoke và grant CAMERA

```bash
adb shell pm revoke com.example.notes android.permission.CAMERA
adb shell pm grant com.example.notes android.permission.CAMERA
```

Một số thiết bị/permission/policy có thể từ chối lệnh hoặc yêu cầu app đã khai báo quyền/đã cài đúng target; đọc thông báo shell thay vì giả định thành công.

### 31.3. Đưa runtime permission về trạng thái request mới

```bash
adb shell pm revoke com.example.notes android.permission.CAMERA
adb shell pm clear-permission-flags com.example.notes android.permission.CAMERA user-set
adb shell pm clear-permission-flags com.example.notes android.permission.CAMERA user-fixed
```

Khi dùng những lệnh này, **emulator nên thuộc bộ test độc lập**: thay flags làm ảnh hưởng những test kế tiếp. Nên reset/khởi tạo fixture rõ trước mỗi tình huống, không coi state từ test trước là mặc định.

### 31.4. Simulate notification scenarios trên Android 13+

Các lệnh minh họa theo hướng dẫn Android:

```bash
adb shell pm revoke com.example.notes android.permission.POST_NOTIFICATIONS
adb shell pm clear-permission-flags com.example.notes android.permission.POST_NOTIFICATIONS user-set
adb shell pm clear-permission-flags com.example.notes android.permission.POST_NOTIFICATIONS user-fixed
```

Sau đó kiểm tra cả `NotificationManagerCompat.areNotificationsEnabled()` và UI trạng thái đồng bộ. Nếu user từ chối notification, **Room note vẫn phải lưu được**.

### 31.5. Test thay đổi permission từ Settings thật

ADB `pm grant/revoke` có ích, nhưng không thay hoàn toàn UX kiểm thử. Để xác minh màn hệ thống, hãy:

1. Mở App Details Settings từ nút UI.
2. Thay quyền CAMERA/LOCATION/NOTIFICATIONS.
3. Quay lại app.
4. Xác nhận app recheck ở ON_RESUME hoặc sau process recreation.
5. Đảm bảo không hiện lỗi/ảnh/note của account khác.
6. Thực hiện tính năng thật để phát hiện `SecurityException` xảy ra giữa check và use.

### 31.6. Test one-time bằng tương tác hệ thống

Lựa chọn “Only this time” có thể không được tái tạo đầy đủ chỉ bằng `pm grant`. Nên dùng UI Automator/manually trên emulator đúng Android 11+, kiểm tra sau khi app rời foreground và process restart. Không đặt timer cứng trong test để giả lập thời điểm grant hết theo OS.

## 32. Ma trận nghiệm thu theo hành vi và phiên bản

| Mã | Device/target | Tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| R01 | API 23+ | Camera chưa xin lần nào | Không tự ghi là permanently denied |
| R02 | API 23+ | User Deny camera | Có fallback, note text còn |
| R03 | API 30+, target phù hợp | User Deny nhiều lần | Không spam dialog, có Settings tự nguyện |
| R04 | API 30+ | Camera Only this time | Không giữ flag grant vĩnh viễn |
| R05 | API 30+ | Mic Only this time | Hết grant không tiếp tục ghi âm nền |
| R06 | API 30+ | User revoke permission từ Settings | Recheck/khởi động lại an toàn |
| R07 | API 30+, target >=30 | App lâu không dùng, auto-reset | Tính năng xin lại khi user chủ động |
| R08 | API 31+ | User chọn Approximate | COARSE granted, FINE denied, feature gần đúng vẫn chạy |
| R09 | API 31+ | User giảm Precise→Approximate | Process recreation, no stale precise state |
| R10 | API 31+ | App chỉ request FINE | Test phát hiện request không phù hợp; sửa COARSE+FINE |
| R11 | API 30+, target >=30 | Xin foreground+background location đồng thời | Không hợp lệ; phải xin từng bước |
| R12 | API 33+, target 33+ | POST_NOTIFICATIONS denied | Vẫn lưu và sync note, UI có trạng thái |
| R13 | API 33+ | User tắt notifications từ Settings | areNotificationsEnabled() phản ánh thay đổi |
| R14 | API 34+, target 34+ | Selected Photos Access | Chỉ query ảnh được phép |
| R15 | API 34+, target 34+ | Media reselection | Refresh danh sách ở onResume |
| R16 | API 34+ | Partial session grant hết sau background | Không dùng cache permission cũ |
| R17 | API có Photo Picker | User chọn ảnh | Không request broad media permission |
| R18 | Fallback SAF | URI chỉ có quyền cần thiết | Open stream/copy/persist khi phù hợp |
| R19 | Mọi API hỗ trợ | Photo Picker cancel | Note không mất, không tạo file rỗng |
| R20 | Nhiều API | URI grant hết trước upload | NeedsReselection, không retry vô hạn |
| R21 | API 34+, target 34+ | Camera FGS từ background thiếu prerequisite | Xử lý SecurityException/đổi flow đúng |
| R22 | Mọi API hỗ trợ | Sensor privacy toggle bật | Không coi là user denied mãi mãi |
| R23 | Mọi API | WorkManager sync private file | Không xin CAMERA/LOCATION trong Worker |
| R24 | Mọi API | WorkManager stop sau request remote | Không tự ACK, idempotency/đối soát |
| R25 | Mọi API | Logout A, B foreground | Worker A không dùng token B |
| R26 | Mọi API | A/B cùng noteId | File/Room scope riêng |
| R27 | Mọi API | Denied ở N4, text N1 vẫn lưu | Không có tọa độ giả |
| R28 | Mọi API | Permission revoked khi app có draft | Draft còn sau process recreation |
| R29 | Mọi API | Settings return không cấp quyền | UI vẫn denied, không mở API |
| R30 | Mọi API | Biến `shouldShow...` trả false | Không suy chắc “permanent denial” |
| R31 | API 33+ | FGS và notification denied | Phân biệt FGS lifecycle với notification drawer |
| R32 | Mọi API | Thử lại sau user chọn thêm ảnh | Mutation được reschedule khi file sẵn sàng |
| R33 | Mọi API | Kiểm tra font lớn/TalkBack | Thông điệp quyền dễ hiểu, có nút Bỏ qua |
| R34 | Nhiều OEM | Sensor/API thất bại dù granted | Không crash, có fallback |

**Đánh giá PASS:** Không chỉ kiểm tra system dialog đã xuất hiện. Phải kiểm tra **dữ liệu nghiệp vụ**, quyền hiện tại, trạng thái UI, khả năng phục hồi và không làm mất bản sửa của người dùng.

## 33. Bài thực hành: người dùng thay đổi quyết định về quyền

### 33.1. Dữ kiện chung

Notes Offline có tài khoản **A**, ghi chú `N01` chứa tiêu đề “Lập trình Android”, được lưu trong Room. Các tính năng N1–N7 đúng như phần 2.

**Giả định dùng chung cho các ca:**

- Room note text là nguồn sự thật local; việc thiếu quyền camera/mic/location **không** ngăn user lưu N01.
- WorkManager chỉ gửi mutation note/tệp đã sẵn sàng; không tự request runtime permission.
- Credential để sync của A được quản lý riêng; không dùng token của tài khoản khác.
- Một URI picker không tự mang quyền truy cập vĩnh viễn.
- Không có bản sao ảnh/tọa độ giả định ngoài dữ kiện **đã nêu**.
- Các ca **A–H hoàn toàn độc lập**; mỗi ca bắt đầu lại từ N01 ban đầu, không cộng dồn kết quả.
- Nếu có thay đổi server, chỉ coi ACK sau khi server xác nhận đúng mutation. Không suy từ một permission callback.

### 33.2. Ca A — Android 11, CAMERA chỉ “lần này”

```text
Device: Android 11 / API 30
targetSdk: 30
User:
  t0 mở app, bấm "Chụp ảnh"
  t1 chọn CAMERA -> Only this time
  t2 chụp thành công, file được lưu vào private storage
  t3 app xuống background
  t4 WorkManager upload file ở t3+2 giờ, có mạng
```

**Câu hỏi:** (1) App có được persist `cameraForeverGranted=true` không? (2) Worker có cần request CAMERA lại để upload private file không? (3) Nếu user quay lại chụp ảnh ngày hôm sau thì phải làm gì?

### 33.3. Ca B — Android 12, user cấp vị trí gần đúng

```text
Device: Android 12 / API 31
targetSdk: 31
App request cả FINE + COARSE cho tính năng Precise.
User chọn Approximate.
Permission snapshot:
  COARSE=GRANTED
  FINE=DENIED
N01 chỉ cần ghi "khu vực hiện tại" (N4).
```

**Câu hỏi:** (4) N4 có thể hoạt động với COARSE không? (5) Có được ghi nhãn “vị trí chính xác” vào note không? (6) Nếu tính năng khác thật sự cần Precise thì yêu cầu lại thế nào?

### 33.4. Ca C — Android 13, user từ chối notification

```text
Device: Android 13 / API 33
targetSdk: 33
POST_NOTIFICATIONS=DENIED
User nhấn Lưu N01; mạng hoạt động.
WorkManager được phép chạy theo policy.
```

**Câu hỏi:** (7) N01 có được lưu Room không? (8) WorkManager có thể sync mà không hiển thị notification thường không? (9) Có được coi FGS bất hợp lệ chỉ vì POST_NOTIFICATIONS denied không?

### 33.5. Ca D — Android 14, selected photos trong custom gallery

```text
Device: Android 14 / API 34
targetSdk: 34
Ứng dụng có custom MediaStore gallery (không dùng Photo Picker).
Thiết bị có 10 ảnh do các app khác tạo.
User cho phép ứng dụng chọn 2 ảnh A1, A2.
Lúc đầu app hiển thị 2 ảnh.
Sau đó user vào Settings và thay đổi lựa chọn
để chỉ còn ảnh A2.
```

**Câu hỏi:** (10) Có được hiển thị 10 ảnh vì từng request READ_MEDIA_IMAGES không? (11) Khi onResume, app cần làm gì? (12) Nếu URI A1 không còn access thì Worker làm gì?

### 33.6. Ca E — Photo Picker và một URI hết hiệu lực

```text
Device: Android 14 / API 34
targetSdk: 34
User chọn ảnh P1 qua Photo Picker.
App chỉ lưu chuỗi content:// URI vào Room.
App KHÔNG copy file, KHÔNG persist URI grant.
Hai ngày sau app/process được khôi phục,
Worker dùng ContentResolver.openInputStream(uri)
và nhận SecurityException.
```

**Câu hỏi:** (13) Worker có nên Result.retry liên tục không? (14) Có thể phục hồi bằng cách nào? (15) Hãy nêu hai kiến trúc bền vững hơn trước khi enqueue upload.

### 33.7. Ca F — revoke MICROPHONE khi đang ghi âm

```text
Device: Android 11+ / API 30+
User đã cấp RECORD_AUDIO và đang ghi N01.
Trước đó N01 text đã được Room commit.
User thu hồi RECORD_AUDIO trong Settings.
Android kết thúc process của ứng dụng.
```

**Câu hỏi:** (16) Một callback cũ có chắc được gọi để hoàn tất file không? (17) Sau restart, đâu là dữ liệu có thể tin? (18) App có tự yêu cầu microphone ngay lúc mở lại không?

### 33.8. Ca G — từ chối nhiều lần

```text
Device: Android 11 / API 30
targetSdk: 30
User đã nhấn Deny CAMERA nhiều lần.
App thấy:
  CAMERA=DENIED
  shouldShowRequestPermissionRationale()=false
```

**Câu hỏi:** (19) Có thể khẳng định chắc “permanently denied” chỉ từ false không? (20) UI nên đưa lựa chọn nào? (21) Có nên tự mở Settings khi user vừa nhấn Deny không?

### 33.9. Ca H — Android 14 camera service ở background

```text
Device: Android 14 / API 34
targetSdk: 34
CAMERA đã được user cho phép while-in-use.
App đang background, không có exemption hợp lệ.
WorkManager muốn khởi tạo camera FGS để chụp thêm
một ảnh mới cho note N01 mà user không yêu cầu.
```

**Câu hỏi:** (22) Vì sao `checkSelfPermission(CAMERA)==GRANTED` chưa đủ? (23) Ngoại lệ nào có thể xảy ra? (24) Kiến trúc phù hợp với việc sync note là gì?

### 33.10. Câu hỏi tổng hợp

25. Nếu N01 đã lưu text nhưng thiếu location, có được gửi mutation note text không?
26. Vì sao `READ_MEDIA_IMAGES=DENIED` không tự chứng minh URI của Photo Picker đã chọn không đọc được?
27. Có nên lưu permission granted Boolean trong DataStore để Worker dùng ngày hôm sau không?
28. Sau user mở Settings rồi quay về, app nên dựa vào callback result của Settings hay kiểm tra lại hệ thống?
29. Nêu ít nhất **10 test độc lập** phải pass trước khi phát hành.
30. Phân biệt một trường hợp **permission denied**, một trường hợp **không có tài nguyên**, một trường hợp **timeout server**; tại sao không retry chúng giống nhau?

### 33.11. Đáp án tham khảo

<details>
<summary>Xem lời giải cho tám ca độc lập và câu hỏi tổng hợp</summary>

**1.** Không. One-time grant có thời hạn; không được lưu `cameraForeverGranted=true` làm nguồn quyền.

**2.** Không. File private đã được ghi hợp pháp ở t2, Worker chỉ cần quyền của app để đọc file đó và gửi API; không mở camera lại.

**3.** Khi user chủ động bấm Chụp lần sau, kiểm tra `CAMERA` hiện tại và xin đúng ngữ cảnh nếu chưa granted; không coi grant cũ còn.

**4.** Có. N4 chỉ cần vị trí khu vực và `COARSE=GRANTED`; vẫn phải kiểm tra provider/accuracy thực tế.

**5.** Không. Permission snapshot chỉ cho Approximate, không ghi nhãn Precise hoặc tự dùng tọa độ cache chính xác không còn phù hợp.

**6.** Giải thích lý do cần chính xác và request lại **FINE + COARSE cùng một lần** nếu user muốn. Không ép và không request liên tục.

**7.** Có. Lưu text vào Room không phụ thuộc notification runtime permission.

**8.** Có thể sync trong WorkManager theo constraints/policy. Các thông báo non-exempt bị hạn chế khi permission denied; UI có thể cập nhật từ Room khi mở app.

**9.** Không. POST_NOTIFICATIONS denied không mặc định cấm mọi foreground service; FGS có rule riêng về type, khởi chạy, quyền/notification và Task Manager.

**10.** Không. Custom gallery chỉ được truy cập tập được cấp, ở đây A1/A2 ban đầu, không phải cả 10 ảnh.

**11.** Recheck permission và query lại MediaStore/tập selected; sau khi Settings đổi chọn, chỉ hiển thị A2, không dùng cache ảnh A1 như đang được phép.

**12.** Nếu không còn URI grant và chưa có private copy, Worker lưu `NEEDS_RESELECT`/tương đương và chờ user chọn lại. Không retry I/O lỗi quyền vô hạn.

**13.** Không. `SecurityException` do thiếu URI permission không được chữa bằng network retry/backoff đơn thuần.

**14.** Cho user chọn lại P1 bằng picker và import khi grant hợp lệ; có thể xem cơ chế persist nếu picker/provider hỗ trợ.

**15.** Hai hướng: copy ảnh vào app-private trước khi enqueue; hoặc dùng persisted URI grant đúng contract và xử lý file bị mất. Dù theo cách nào cũng kiểm tra access tại lúc thực thi.

**16.** Không chắc. Khi permission bị revoke, Android có thể kill process, callback in-memory chưa kịp hoàn tất.

**17.** Nội dung đã commit vào Room và file private **đã được ghi hoàn tất** (nếu có). Không tin một biến `isRecording=true` còn trong RAM sau process death.

**18.** Không. Chỉ xin micro khi user chủ động mở tính năng ghi âm và app xác định quyền cần thiết.

**19.** Không. `shouldShowRequestPermissionRationale()==false` có thể xuất hiện trước request đầu tiên hoặc trong nhiều trạng thái khác, không là chứng cứ duy nhất cho “permanently denied”.

**20.** Giải thích tính năng, cho phép “Tiếp tục không chụp”, và có nút “Mở App Settings” do user chọn. Không spam permission dialog.

**21.** Không. Tự mở Settings ngay sau Deny không tôn trọng lựa chọn của user; chỉ mở từ hành động có chủ ý.

**22.** CAMERA là while-in-use capability; app background không đương nhiên có quyền truy cập camera ngay khi mở FGS. Android 14+ kiểm tra prerequisite của FGS.

**23.** Có thể gặp `SecurityException` khi tạo camera FGS không đáp ứng while-in-use requirements; ngoài ra còn hạn chế start FGS từ background. Không đổi service type sai để né.

**24.** Khi user còn foreground và chủ động chọn chụp, thực hiện camera action đúng quyền; lưu file private vào Room/metadata, rồi WorkManager upload file đó, không mở camera từ background.

**25.** Có. N01 text vẫn được lưu/sync với location absent theo policy; không gắn tọa độ giả.

**26.** Photo Picker cấp **URI-specific grant** không phụ thuộc vào broad media library permission. Cần thử mở URI theo grant cụ thể, xử lý hết hạn.

**27.** Không. Chỉ lưu UI preference/history không mang tính bảo đảm; worker recheck điều kiện và dùng dữ liệu private đã lưu nếu có.

**28.** Recheck `checkSelfPermission` hoặc API dành cho special access/URI tại thời điểm hợp lý, đặc biệt `ON_RESUME` và trước use; Settings không trả permission grant đáng tin chỉ qua việc đóng màn.

**29.** Ví dụ: first request; Deny; Deny nhiều lần; one-time CAMERA; one-time MIC; Settings revoke; auto-reset; Android 12 COARSE-only; Settings Precise→Approximate; Photo Picker cancel; lost URI grant; partial media + reselection; denied notification; camera FGS background; process death; WorkManager upload private file.

**30.** Permission denied: không truy cập, hỏi lại đúng lúc/UX fallback; không có tài nguyên: kiểm tra provider/hardware hoặc yêu cầu user chọn file khác; timeout server: xử lý tính bất định của request, ACK/idempotency/retry theo contract. Retry y hệt cả ba có thể dẫn tới spam dialog, lặp lỗi quyền hoặc trùng side effect server.

</details>

## 34. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Lưu `permissionGranted=true` trong DataStore | Dùng grant đã bị revoke | Recheck hệ thống trước use |
| `shouldShow... == false` ⇒ permanently denied | Sai với first request | Xem là gợi ý rationale, không chẩn đoán chắc |
| Xin CAMERA ngay khi app mở | Prompt không có ngữ cảnh | Xin khi user bấm Chụp |
| Xin lại quyền mỗi recomposition | Spam dialog hoặc runtime error | Launcher ổn định, launch từ event/effect rõ |
| Tự mở Settings sau Deny | Ép user, UX xấu | Nút Settings tự nguyện |
| Không có nút Bỏ qua | Tính năng phụ chặn toàn app | Graceful degradation |
| Chỉ xét FINE, bỏ qua COARSE | Vị trí gần đúng bị coi là denied | Phân biệt capability |
| Android 12 chỉ request FINE | Request có thể bị bỏ qua | Request FINE+COARSE nếu cần precise |
| Request foreground+background location cùng lúc | Không hợp lệ target Android 11+ | Xin tăng dần |
| Lưu grant “Only this time” vô hạn | Camera/mic/location bị lỗi sau background | Recheck theo lifecycle |
| Dùng `StateFlow.value=Available` làm permission | ViewModel stale | Adapter đọc hệ thống khi thực thi |
| Worker bật dialog permission | Background không có UI hợp lệ | UI foreground xử lý, Worker chờ |
| WorkManager muốn mở camera để upload ảnh | Phụ thuộc sensor không cần thiết | Upload private file đã được chụp |
| Xin READ_MEDIA_IMAGES chỉ để chọn một ảnh | Quá rộng và khó xử lý | Photo Picker |
| Lưu string URI rồi coi là file vĩnh viễn | Mất access sau process restart | Copy hoặc persist grant đúng contract |
| Dùng `File(uri.path)` để mở content URI | Không phải filesystem path | ContentResolver |
| Không xử lý Photo Picker cancel | Tạo row file rỗng | Null là hủy, không enqueue |
| Coi partial gallery là full | Hiển thị/truy cập file không được phép | Selected Photos + recheck |
| Cache gallery qua background rồi không refresh | Hiển thị file stale/không hợp lệ | Requery ở onResume |
| `SecurityException` bị retry như HTTP 503 | Vòng retry vô ích | NeedsUserAction/reselect |
| Không xử lý process death sau revoke | Mất draft in-memory | Room draft/outbox |
| Permission denied ⇒ tạo tọa độ (0,0) | Dữ liệu sai | Nullable/explicit omitted |
| POST_NOTIFICATIONS denied ⇒ không lưu note | Tính năng cốt lõi bị chặn sai | Tách notification khỏi sync |
| `POST_NOTIFICATIONS` granted ⇒ mọi channel bật | Sai trạng thái notification | areNotificationsEnabled/channel check |
| CAMERA granted ⇒ FGS camera chạy nền | Android 14+ có while-in-use restrictions | Foreground lifecycle/type/exemption phù hợp |
| Dùng token B để sync note A | Rò/sai tài khoản | Credential scoped theo mutation.accountId |
| Lấy URI từ account A để upload dưới B | Phạm vi dữ liệu sai | Account generation/storage scope |
| Không test app sau Settings | UI giữ permission cũ | Test ON_RESUME/process recreation |
| Chỉ test một API level | Bỏ sót One-time/Approximate/Partial access | Matrix 23/30/31/33/34+ |
| Log full URI/ảnh/location/token khi lỗi | Rò dữ liệu riêng tư | Telemetry tối thiểu và an toàn |

## 35. Checklist triển khai và nghiệm thu

- [ ] Mỗi quyền được gắn với **một tính năng cụ thể**, không xin vượt nhu cầu.
- [ ] Đã phân biệt normal, runtime, special access, URI grant và while-in-use.
- [ ] Manifest chỉ khai báo quyền phục vụ tính năng thật.
- [ ] Không coi permission granted Boolean là dữ liệu bền vững.
- [ ] Recheck trước thao tác nhạy cảm và khi UI trở về foreground.
- [ ] Activity Result launcher được tạo ổn định, launch từ user event.
- [ ] Không request permission trong thân Composable khi recomposition.
- [ ] Có rationale theo `shouldShowRequestPermissionRationale` khi phù hợp.
- [ ] Không suy `shouldShow... == false` là “permanently denied” chắc chắn.
- [ ] User có đường **Bỏ qua** và tính năng cốt lõi vẫn hoạt động nếu có thể.
- [ ] Không spam request hoặc tự mở Settings ngay khi Deny.
- [ ] Settings action do user chọn, sau đó kiểm tra lại khi resume.
- [ ] Android 11 one-time CAMERA/MIC/LOCATION được test.
- [ ] Auto-reset unused permissions và permission revoke được test.
- [ ] Process death sau revoke không làm mất draft/outbox.
- [ ] Android 12 phân biệt FINE/COARSE; ưu tiên coarse nếu đủ.
- [ ] Nếu cần precise, request FINE+COARSE cùng lần trên Android 12+.
- [ ] Background location chỉ xin khi có use case thực sự và theo luồng riêng.
- [ ] Android 13 POST_NOTIFICATIONS denied không chặn lưu note.
- [ ] Đã kiểm tra areNotificationsEnabled và channel khi gửi thông báo.
- [ ] Photo Picker được ưu tiên cho ảnh đính kèm.
- [ ] Photo Picker cancel giữ nguyên note, không enqueue attachment rỗng.
- [ ] URI `content://` được đọc bằng ContentResolver.
- [ ] URI grant tạm thời không bị coi là persist vĩnh viễn.
- [ ] Có phương án copy private hoặc persist URI grant khi hỗ trợ.
- [ ] Xử lý lỗi copy, file bị xóa và orphans sau process death.
- [ ] Android 14 Selected Photos Access/compat mode được test khi dùng custom gallery.
- [ ] Requery gallery khi onResume, không tin list cache cũ.
- [ ] Không tự đọc media ngoài tập ảnh được user chia sẻ.
- [ ] Camera/mic privacy toggles và unavailable hardware có fallback.
- [ ] FGS while-in-use permission và background restrictions được kiểm tra.
- [ ] Không dùng Worker mở Camera/Mic hoặc bật permission dialog.
- [ ] Room note text được commit dù user từ chối quyền không thiết yếu.
- [ ] Location field bị bỏ qua không bị thay bằng tọa độ giả.
- [ ] Mutation/outbox có account scope, sequence và payload snapshot.
- [ ] WorkManager đọc private file đã lưu, không phụ thuộc grant đã hết.
- [ ] Thiếu URI/permission được persist thành NeedsUserAction, không retry vô hạn.
- [ ] Server timeout được xử lý bằng idempotency/ACK, không trộn với lỗi quyền.
- [ ] Logout/chuyển account không dùng token/tệp sai account.
- [ ] Unit test permission decision policy đã pass.
- [ ] Instrumentation test Deny, Settings, one-time, process recreation đã pass.
- [ ] Test MediaStore partial access và Photo Picker fallback đã pass.
- [ ] Test file-backed Room persistence và WorkManager recovery phù hợp.
- [ ] Test trên API 23/30/31/33/34+ và phiên bản đích trước khi nâng targetSdk.
- [ ] UI dễ hiểu với font lớn, TalkBack và ngôn ngữ của người dùng.
- [ ] Không log URI nhạy cảm, tọa độ thật, ảnh raw hay token.
- [ ] Đã rà soát chính sách Google Play cho quyền nhạy cảm trước phát hành.

## 36. Tài liệu tham khảo chính thức

- [Android Developers — Permissions overview](https://developer.android.com/guide/topics/permissions/overview): các nhóm quyền, nguyên tắc cấp phát.
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting): check, rationale, request, grant/deny, one-time và reset.
- [Android Developers — Minimize permission requests](https://developer.android.com/privacy-and-security/minimize-permission-requests): giảm phạm vi truy cập và ưu tiên picker.
- [Android Developers — Permissions updates in Android 11](https://developer.android.com/about/versions/11/privacy/permissions): one-time, auto-reset, denied multiple times.
- [Android Developers — Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions): background/foreground và accuracy.
- [Android Developers — Request location at runtime](https://developer.android.com/develop/sensors-and-location/location/permissions/runtime): precise/approximate, COARSE+FINE, downgrade.
- [Android Developers — Android 13 notification permission for Compose](https://developer.android.com/develop/ui/compose/notifications/notification-permission): `POST_NOTIFICATIONS`, dialog và notification state.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker): `PickVisualMedia`, temporary access, persisted URI grant, fallback.
- [Android Developers — Selected Photos Access](https://developer.android.com/about/versions/14/changes/partial-photo-video-access): partial gallery, reselect, compatibility mode.
- [Android Developers — Android 14 changes](https://developer.android.com/about/versions/14/behavior-changes-14): selected media, behavior by target.
- [Android Developers — FGS restrictions and while-in-use](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start): quyền sử dụng camera/mic/location trong background.
- [Android Developers — Compose Activity Result integration](https://developer.android.com/develop/ui/compose/libraries): `rememberLauncherForActivityResult`, effects.
- [Android Developers — Activity Result API](https://developer.android.com/training/basics/intents/result): hợp đồng kết quả hoạt động, lifecycle.
- [Android Developers — ContentResolver](https://developer.android.com/reference/android/content/ContentResolver): mở content URI stream và quản lý URI permissions.
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider): cách chọn file, permission grant, persist.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent work và retry.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu note/outbox bền vững.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): quản lý UI state theo lifecycle.
- [Android Developers — State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state): quan sát dữ liệu và recomposition.
- [Kotlin — Coroutine cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html): xử lý cancellation khi Activity/Worker dừng.

**Ghi nhớ:** Người dùng có quyền **từ chối, thay đổi hoặc thu hồi quyền** và Android có thể cấp một số quyền **chỉ trong thời gian ngắn**. Hãy kiểm tra quyền **đúng lúc cần**, dùng `rememberLauncherForActivityResult` từ hành động user, hiển thị rationale/Settings mà không ép buộc, cho phép lưu ghi chú khi thiếu quyền không thiết yếu, ưu tiên Photo Picker, và **copy/persist URI** đúng cách trước khi WorkManager cần đọc tệp sau này. **Room bảo vệ bản sửa, WorkManager điều phối đồng bộ, hệ thống Android quyết định quyền tại thời điểm sử dụng** — không một Boolean trong ViewModel/DataStore có thể thay thế điều đó.

