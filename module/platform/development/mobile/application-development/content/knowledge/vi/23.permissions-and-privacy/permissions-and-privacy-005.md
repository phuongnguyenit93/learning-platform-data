# Quản lý quyền camera, microphone, ảnh, vị trí và thông báo

## 1. Bài toán: tính năng cần dữ liệu nhạy cảm nhưng không được mặc nhiên sở hữu dữ liệu đó

Một ứng dụng **Sổ tay hiện trường** cho phép kỹ thuật viên tạo báo cáo bằng ảnh, ghi một đoạn âm thanh ngắn, gắn vị trí kiểm tra và nhận thông báo khi quản lý phản hồi. Người dùng có thể đồng ý dùng camera nhưng từ chối microphone; chỉ muốn chọn **hai ảnh**, không cho đọc cả thư viện; cho vị trí **gần đúng**, không cho tọa độ chính xác; hoặc tắt tất cả thông báo. Ứng dụng vẫn phải hoạt động hợp lý, bảo vệ dữ liệu và không ép người dùng cấp quyền vượt mục đích.

Một sai lầm thường gặp là yêu cầu mọi quyền ngay khi mở ứng dụng rồi lưu một Boolean `permissionsGranted`. Trên Android/iOS hiện đại, quyền có nhiều **phạm vi, trạng thái, đường cấp và khả năng bị thay đổi**. Chẳng hạn:

- Camera và microphone là **hai quyền độc lập**, không tự cấp lẫn nhau.
- Chọn một ảnh bằng **system picker** thường **không cần** quyền đọc toàn bộ thư viện.
- Vị trí có thể là **khi đang sử dụng** hoặc **nền**, **chính xác** hoặc **gần đúng/giảm độ chính xác**.
- Thông báo có thể bị tắt ở mức ứng dụng, channel/category hay các lựa chọn biểu hiện; có push token **không đồng nghĩa** được phép hiển thị thông báo.
- Quyền được cấp hôm qua có thể đã bị **thu hồi, giới hạn, hết hiệu lực hoặc thay đổi trong Settings** hôm nay.

Bài thuộc chương **Quyền và riêng tư** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng. Chủ đề chính là **quản lý quyền như một phần của chức năng và niềm tin người dùng**, không chỉ là làm hiện hộp thoại hệ điều hành.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **quyền hệ điều hành**, **lựa chọn tài nguyên bằng picker**, **quyền truy cập dữ liệu từ backend** và **đồng ý xử lý dữ liệu** theo chính sách sản phẩm.
2. Lập ma trận mục đích → mức dữ liệu tối thiểu → Android Manifest/runtime API → iOS Info.plist/framework → phương án khi từ chối.
3. Yêu cầu quyền đúng thời điểm, chỉ xin **phạm vi hẹp nhất cần cho hành động** và không lặp prompt làm phiền.
4. Sử dụng Android **Activity Result API** cho camera/microphone và **Photo Picker**, phân biệt phiên bản Android 11/12/13/14+.
5. Sử dụng iOS **AVFoundation/AVFAudio**, **PhotosUI/PhotoKit**, **Core Location** và **UserNotifications** với trạng thái ủy quyền thực.
6. Xử lý **denied, restricted, permanently denied/không hiện lại prompt, one-time, partial, limited, approximate/reduced accuracy và thay đổi từ Settings**.
7. Thiết kế UX, quản lý lifecycle và background access không tự giả định rằng cấp quyền có nghĩa thao tác đã thành công.
8. Kiểm thử các tổ hợp quyền độc lập, phiên bản OS, account switching, tác vụ nền và dữ liệu nhạy cảm.

### 1.2. Tình huống minh họa và giới hạn

Sổ tay hiện trường có năm chức năng:

| Mã | Người dùng muốn làm gì? | Giới hạn dữ liệu hợp lý |
|---|---|---|
| **CAM** | Chụp ảnh thiết bị hỏng ngay trong ứng dụng. | Chỉ mở camera khi người dùng nhấn **Chụp ảnh**. |
| **MIC** | Ghi chú âm thanh tối đa 30 giây. | Chỉ thu khi người dùng nhấn **Ghi âm**; dừng và báo rõ khi quyền mất. |
| **PHOTO** | Đính kèm 1–3 ảnh có sẵn. | Chỉ nhận những ảnh **người dùng tự chọn**. |
| **LOC** | Gắn vị trí hiện trường vào báo cáo. | Ưu tiên vị trí **khi dùng**; chỉ cần độ chính xác đủ xác định khu vực. |
| **NOTIF** | Nhận thông báo khi báo cáo được xử lý. | Cho phép từ chối, xem trạng thái thủ công trong app. |

Các giới hạn 30 giây và 1–3 ảnh chỉ là **dữ kiện minh họa trong bài học**, không phải hạn mức hệ điều hành. Không có `SPECIAL_NOTE` hoặc `PRACTICE_CONTEXT` kèm theo đầu vào. Các mã CAM/MIC/PHOTO/LOC/NOTIF là nhãn để so sánh và luyện tập, không phải các permission constants.

## 2. Bốn khái niệm phải tách rời

| Lớp | Câu hỏi mà lớp đó trả lời | Ví dụ |
|---|---|---|
| **OS permission** | Ứng dụng có được dùng một năng lực/dữ liệu bị hệ điều hành bảo vệ không? | `CAMERA`, `RECORD_AUDIO`, location permission, `NSCameraUsageDescription`-gated access. |
| **Resource picker grant** | Người dùng đã chọn những tài nguyên cụ thể nào cho hành động này? | Android Photo Picker, iOS PhotosPicker/PHPicker. |
| **App/backend authorization** | Tài khoản này có quyền đưa ảnh/vị trí vào báo cáo nào không? | U-17 được sửa REPORT-101, không được đọc báo cáo của U-28. |
| **Privacy consent/policy** | Mục đích thu thập, xử lý, lưu/chia sẻ dữ liệu có minh bạch và đúng nghĩa vụ áp dụng không? | Thông báo dữ liệu vị trí, retention, delete/export, privacy disclosures. |

Ví dụ, người dùng cho phép truy cập vị trí trên iOS không có nghĩa **backend được tự do chia sẻ lịch sử vị trí cho đối tác**. Một app được camera permission không có quyền bypass server authorization. Ngược lại, một user được quyền sửa báo cáo trên backend vẫn có thể từ chối microphone và nhập ghi chú bằng bàn phím.

### 2.1. Quyền không bảo đảm thiết bị có phần cứng hoặc tài nguyên

`CAMERA` được cấp nhưng camera đang bị ứng dụng khác giữ, phần cứng hỏng hoặc device policy chặn. `RECORD_AUDIO` được cấp nhưng audio route/microphone bị tắt. Vị trí được cấp nhưng GPS chưa có fix. Thông báo được phép nhưng người dùng bật Focus/Do Not Disturb hoặc channel bị tắt. Vì vậy nghiệp vụ phải kiểm tra **kết quả thực tế** sau quyền, không chỉ `isGranted==true`.

### 2.2. Chọn phương án không cần xin quyền rộng trước

Trước khi thêm permission, hãy hỏi:

- Chỉ chọn một vài ảnh? → **Android Photo Picker** hoặc **iOS PhotosPicker/PHPicker**, thay vì đọc toàn bộ thư viện.
- Chỉ cần chụp một bức ảnh? → Có thể dùng **camera app qua system capture contract** nếu đáp ứng UX và bảo vệ URI, thay vì tự vận hành camera. Điều kiện permission của app gọi và app camera cần phân biệt theo API.
- Chỉ cần người dùng nhập địa chỉ? → Cho **nhập tay/chọn bản đồ** thay vì luôn yêu cầu vị trí chính xác.
- Chỉ cần user biết báo cáo đã được xử lý? → Có thể cung cấp **in-app status/inbox**, không biến permission thông báo thành điều kiện đăng nhập.
- Chỉ cần ghi chú bằng văn bản? → **Không xin microphone** trước khi user chọn ghi âm.

**Nguyên tắc:** nếu một tương tác do hệ điều hành trung gian có thể cung cấp đúng lượng dữ liệu người dùng chọn, nên đánh giá nó trước một quyền đọc rộng.

## 3. Quy trình ra quyết định xin quyền

~~~mermaid
flowchart TD
    START[User chọn chức năng] --> NEED{Có thực sự cần quyền OS?}
    NEED -->|Không: system picker hoặc manual input| OPEN[Mở picker / thao tác không cần quyền rộng]
    NEED -->|Có| STATUS[Kiểm tra trạng thái quyền hiện tại]
    STATUS --> GRANTED{Phạm vi đã cấp có đủ?}
    GRANTED -->|Có| RUN[Thực thi chức năng, kiểm tra kết quả]
    GRANTED -->|Không, chưa hỏi| WHY[Giải thích ngắn vì sao cần quyền]
    WHY --> PROMPT[Yêu cầu bằng API của OS]
    PROMPT --> RESULT{Kết quả OS}
    RESULT -->|Đủ quyền| RUN
    RESULT -->|Từ chối/giới hạn| FALLBACK[Fallback và đường vào Settings hợp lý]
    GRANTED -->|Denied/restricted| FALLBACK
    RUN --> OBSERVE[Nhận dữ liệu/chụp/ghi âm hoặc lỗi]
    OBSERVE -->|Hoàn tất| END[Trạng thái nghiệp vụ hợp lệ]
    OBSERVE -->|Quyền bị thu hồi hoặc tài nguyên lỗi| FALLBACK
~~~

**Không dùng một hộp thoại tự thiết kế giả giống permission dialog**. Hệ điều hành hiển thị permission prompt thật. App có thể hiển thị giải thích trước đúng ngữ cảnh, nhưng không nói “bắt buộc” nếu chức năng có đường dự phòng và không được gây nhầm lẫn về nguồn hộp thoại.

### 3.1. Mỗi lần xin quyền phải có mục đích người dùng vừa chọn

Không nên xin camera/microphone/location/notification trong `Application.onCreate` hoặc ngay lần mở đầu nếu chưa có lý do rõ. Nên:

1. Người dùng bấm **Chụp ảnh**.
2. Nếu chưa có quyền camera và app thực sự tự điều khiển camera, hiển thị giải thích ngắn.
3. Gọi API yêu cầu `CAMERA`.
4. Khi hệ điều hành trả trạng thái, chỉ mở camera nếu đủ quyền; nếu không, cung cấp **Đính kèm ảnh** hoặc mô tả bằng chữ.

Lời giải thích phải **khớp với việc app thực sự làm**. Đừng ghi “Chỉ dùng ảnh để tạo báo cáo” nếu sản phẩm còn upload ảnh để quảng cáo/phân tích mà người dùng không được thông báo.

### 3.2. Không lưu quyền như trạng thái vĩnh viễn

Đừng lưu `cameraAllowed=true` trong `SharedPreferences`/`UserDefaults` như nguồn sự thật lâu dài. Quyền có thể thay đổi trong Settings, bị OS auto-reset hoặc chuyển từ full sang partial. Chỉ cache state ngắn hạn để render nếu cần, **recheck trước khi dùng tài nguyên và khi app trở lại foreground**.

### 3.3. Không xin lại vô hạn

Khi user từ chối, không gọi permission request lặp trong `LaunchedEffect`, `onResume` hoặc vòng callback. Hãy giữ thao tác thay thế, cung cấp **Thử lại** chỉ khi người dùng chủ động bấm, và giải thích đường vào Settings nếu hệ điều hành không còn hiện prompt. Không dùng chiến thuật gây áp lực để ép cấp quyền.

## 4. Ma trận Android và iOS cho năm nhóm quyền

| Chức năng | Android: quyền/API chủ yếu | iOS/iPadOS: quyền/API chủ yếu | Đường giảm quyền |
|---|---|---|---|
| **Camera** | `android.permission.CAMERA` khi app dùng CameraX/Camera2; runtime request. | `NSCameraUsageDescription`; `AVCaptureDevice.authorizationStatus(for: .video)` và `requestAccess(for: .video)`. | Dùng camera app/system capture flow hoặc đính kèm ảnh đã có, tùy use case. |
| **Microphone** | `RECORD_AUDIO` runtime; MediaRecorder/AudioRecord/CameraX video có âm thanh theo cấu hình. | `NSMicrophoneUsageDescription`; `AVAudioApplication.requestRecordPermission()` (hệ điều hành hỗ trợ) hoặc AVFoundation audio access. | Ghi chú dạng text, video không âm thanh nếu sản phẩm cho phép. |
| **Ảnh có sẵn** | **Photo Picker** `PickVisualMedia` thường không cần `READ_MEDIA_IMAGES`; custom gallery cần media permissions tùy API. | **PhotosPicker/PHPicker** không cần full-library authorization cho ảnh người dùng chọn; PhotoKit dùng `PHPhotoLibrary` access levels. | Chỉ xem assets đã được chọn. |
| **Vị trí** | `ACCESS_COARSE_LOCATION`; `ACCESS_FINE_LOCATION` khi cần chính xác; background cần `ACCESS_BACKGROUND_LOCATION` theo version/policy. | `NSLocationWhenInUseUsageDescription`; `CLLocationManager` When In Use; Always cần key/cơ chế phù hợp; accuracy có reduced/full. | Địa chỉ nhập tay, vị trí gần đúng, lấy khi user bấm. |
| **Thông báo** | `POST_NOTIFICATIONS` runtime từ Android 13 khi áp dụng; `NotificationManager`/channels và `areNotificationsEnabled()`. | `UNUserNotificationCenter.requestAuthorization` + `getNotificationSettings`; APNs registration là bước khác. | In-app inbox, tự xem trạng thái báo cáo. |

**Không copy ma trận này thành một danh sách Manifest/Info.plist xin tất cả quyền.** Mỗi ứng dụng chỉ khai báo những quyền phù hợp chức năng **được triển khai thật**, cùng mô tả minh bạch. Các API và UX chịu ảnh hưởng của **OS version, target SDK, signing/entitlements, loại app, store policy và thiết bị**.

### 4.1. Tình huống quay video có tiếng

Nếu user bấm **Quay video có âm thanh** trong màn camera tự xây, app có thể cần **cả camera và microphone**. Nếu microphone bị từ chối nhưng camera được cấp:

- Nếu video không tiếng là chức năng hợp lệ, đề xuất **Quay không có âm thanh** với nhãn rõ.
- Nếu nghiệp vụ bắt buộc có âm thanh, không bắt đầu một phiên ghi âm sai trạng thái; giải thích và cho phép thử lại khi người dùng muốn.
- Không dùng một result `allGranted=false` để kết luận cả camera và microphone đều bị từ chối.

### 4.2. Quyền hệ điều hành không phải quyền truy cập network

Sau khi lấy ảnh, tọa độ hoặc ghi âm, upload sang server là một tác vụ khác. Backend phải xác minh session, account, kích thước, loại file, quyền lưu báo cáo và retention. Người dùng có thể từ chối microphone nhưng vẫn upload một file âm thanh tự chọn nếu sản phẩm có đường nhập hợp lệ — **không tự coi việc không có microphone permission là cấm mọi file âm thanh**.

## 5. Android: Manifest, runtime request và phiên bản hệ điều hành

Trên Android, một số quyền phải được khai báo trong `AndroidManifest.xml` và, nếu thuộc nhóm **dangerous runtime permission**, phải được kiểm tra/yêu cầu ở thời điểm dùng. Có những quyền không cần runtime prompt, và có những API cấp **quyền truy cập theo một URI/tài nguyên do user chọn** mà không đòi quyền đọc rộng.

### 5.1. Mẫu Manifest chỉ để nhận diện phạm vi

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <!-- Tự điều khiển camera/microphone khi thật sự dùng chúng -->
    <uses-permission android:name="android.permission.CAMERA" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />

    <!-- Chỉ khi feature cần vị trí khi dùng; fine là tùy chọn -->
    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />

    <!-- Notification runtime grant trên Android 13+ khi áp dụng -->
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />

    <!-- KHÔNG thêm ACCESS_BACKGROUND_LOCATION mặc định.
         Chỉ thêm sau khi được duyệt là tính năng nền bắt buộc. -->

    <application
        android:label="@string/app_name">
        <!-- Activities và cấu hình khác -->
    </application>
</manifest>
~~~

Đây là **ví dụ phạm vi cho một app đã quyết định có cả năm chức năng**, không phải Manifest đầy đủ chạy được. Không khai báo `READ_MEDIA_IMAGES`/`READ_EXTERNAL_STORAGE` chỉ vì app cần **đính kèm vài ảnh bằng Photo Picker**. Không khai báo quyền background location, record audio hoặc notification nếu tính năng liên quan không tồn tại/không còn sử dụng.

Một số dự án dùng thư viện bên thứ ba sẽ được merge thêm permissions vào Manifest. Trước khi phát hành cần kiểm tra **merged manifest** và loại bỏ quyền không phục vụ nhu cầu thực. `maxSdkVersion` cho quyền cũ phải phản ánh compatibility plan, không copy đại một mẫu đã lỗi thời.

### 5.2. Ma trận thay đổi đáng chú ý

| Android version | Điểm cần kiểm tra |
|---|---|
| **Android 6 / API 23+** | Runtime permission cho dangerous permissions, tách Manifest declaration và grant. |
| **Android 10 / API 29+** | Scoped storage và quy định background location thay đổi; viết media vào shared storage có trường hợp không cần storage permission. |
| **Android 11 / API 30+** | One-time grant cho camera/microphone/location; quyền có thể được reset khi app không dùng lâu; background location flow chặt hơn. |
| **Android 12 / API 31–32** | Người dùng có thể chọn approximate vs precise location; request fine/coarse cần thiết kế đúng; Privacy Dashboard/indicators. |
| **Android 13 / API 33+** | `POST_NOTIFICATIONS` runtime permission khi áp dụng; ảnh/video/audio đọc rộng có `READ_MEDIA_*` thay quyền đọc storage cũ. |
| **Android 14 / API 34+** | Selected Photos Access/partial media access đối với app yêu cầu đọc thư viện theo target SDK và cơ chế compatibility. |
| **Các bản mới hơn** | Permission controller, target-SDK behavior, foreground service/notification/media chính sách có thể tiếp tục đổi; kiểm tra tài liệu cho build target thực. |

**Phải xét đồng thời OS đang chạy và `targetSdkVersion`.** Ví dụ Android 13 có UX notification request thay đổi theo target, Android 14 partial photo access có behavior tùy target và declaration. Không viết một lệnh `if (Build.VERSION.SDK_INT >= 33)` rồi coi mọi permission thuộc cùng quy tắc.

### 5.3. Activity Result API

Android hiện đại khuyến nghị dùng `ActivityResultContracts.RequestPermission` / `RequestMultiplePermissions` thay cho callback thủ công trực tiếp ở hầu hết luồng Activity/Compose.

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun CameraPermissionButton(
    onReadyToCapture: () -> Unit,
    onDenied: () -> Unit
) {
    val context = LocalContext.current
    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) onReadyToCapture() else onDenied()
    }

    Button(onClick = {
        val granted = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

        if (granted) {
            onReadyToCapture()
        } else {
            launcher.launch(Manifest.permission.CAMERA)
        }
    }) {
        Text("Chụp ảnh hiện trường")
    }
}
~~~

**Tách hai bước:** callback trả `granted=true` cho phép tiếp tục **thử khởi động camera**, chưa phải ảnh đã chụp. `onReadyToCapture` phải do camera use case xử lý với lifecycle/CameraX và phát success/error riêng.

Mẫu code là composable nhỏ minh họa, production cần thêm rationale, state holder cho pending action, xử lý permission revocation, accessibility, threading và navigation khi Activity bị recreate. **Không gọi `launcher.launch()` trong thân Composable**; gọi từ user action hoặc một hiệu ứng được guard rõ, tránh prompt lặp khi recomposition.

### 5.4. Yêu cầu nhiều quyền không đồng nghĩa tất cả hoặc không có gì

~~~kotlin
val mediaPermissions = arrayOf(
    Manifest.permission.CAMERA,
    Manifest.permission.RECORD_AUDIO
)

// Ở một Activity/Composable có lifecycle owner và launcher:
val launcher = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestMultiplePermissions()
) { grantedMap ->
    val cameraAllowed =
        grantedMap[Manifest.permission.CAMERA] == true
    val microphoneAllowed =
        grantedMap[Manifest.permission.RECORD_AUDIO] == true

    // Camera true, mic false: xử lý riêng từng feature.
    updateCaptureCapabilities(
        cameraAllowed,
        microphoneAllowed
    )
}
~~~

`updateCaptureCapabilities` là callback/state-holder của dự án. Chỉ request **hai quyền cùng lúc khi cả hai thực sự cần cho hành động “Quay video có âm thanh”**. Không xin microphone cùng camera nếu người dùng chỉ muốn chụp ảnh tĩnh. Android permission APIs/OS có thể trình bày nhiều prompts; app phải xử lý kết quả từng quyền và không tự tạo vòng xin quyền mới khi có partial grant.

## 6. Android: xử lý denied, rationale, Settings và thu hồi

### 6.1. “Denied” có nhiều tình huống

| Trạng thái logic ở app | Ý nghĩa | Hành động đúng |
|---|---|---|
| Chưa quyết định (trước lần xin). | App chưa thử dùng capability. | Giải thích khi user chọn chức năng, request nếu cần. |
| Đã từ chối nhưng OS còn cho hỏi lại. | `checkSelfPermission` denied, `shouldShowRequestPermissionRationale` có thể true. | Giải thích ngắn, cho user chủ động request lại. |
| Không hiện lại prompt / bị policy chặn. | OS có thể không cho tiếp tục xin bằng cùng API. | Chức năng fallback, tùy chọn mở Settings. |
| One-time grant đã hết. | Quyền trước đây tạm được cấp. | Recheck ở lần dùng tiếp theo; dừng capture khi không có quyền. |
| OS auto-reset / user đổi Settings. | State từ lần chạy trước đã lỗi thời. | Recheck khi resume/before operation. |
| Quyền chỉ có ở phạm vi hẹp. | Ví dụ coarse location hoặc selected photos. | Chấp nhận phạm vi đó khi đủ, không coi là lỗi tuyệt đối. |

`shouldShowRequestPermissionRationale()` **không phải một API “isPermanentlyDenied” đáng tin cậy cho mọi trường hợp**. Nó có thể trả false khi app chưa từng xin quyền, khi user chọn không hiện lại, hoặc trong các trường hợp khác. Nếu UX cần phân biệt đã từng xin quyền, có thể lưu **dấu hiệu từng thực hiện request** cho lời giải thích UI, nhưng **không lưu “OS permission granted” làm nguồn thật**.

### 6.2. Mở trang Settings đúng mục đích

Sau khi user từ chối và không thể hiện prompt nữa, app có thể cho nút **“Mở cài đặt ứng dụng”** (không tự động điều hướng vào Settings khi user chưa đồng ý):

~~~kotlin
import android.content.Intent
import android.net.Uri
import android.provider.Settings

fun openAppSettings(context: Context) {
    val uri = Uri.parse("package:" + context.packageName)
    val intent = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
        uri
    )
    context.startActivity(intent)
}
~~~

Cần import `Context`, kiểm tra môi trường/Activity khi mở từ non-Activity context và có thể thêm flags phù hợp. Không hứa nút luôn mở thẳng **đúng toggle** trên mọi hãng Android. Khi user quay về từ Settings, **kiểm tra lại permission**, không dựa vào giả định họ đã bật quyền.

### 6.3. Thay đổi quyền trong lúc chức năng chạy

Hệ điều hành có thể kết thúc process hoặc ngừng cung cấp data khi quyền camera/microphone/location bị thu hồi. Vì vậy:

- CameraX/Camera2 session cần cleanup `bindToLifecycle`/`unbind` khi mất quyền hoặc màn rời foreground theo policy.
- MediaRecorder/AudioRecord cần stop/release an toàn khi permission/device state thay đổi.
- Location updates phải stop khi user tắt tính năng, logout, mất quyền hoặc đi khỏi lifecycle hợp lệ.
- Một coroutine/worker cũ **không** được tiếp tục thu thập dữ liệu chỉ vì flag `wasGranted` trong RAM.
- Khi trở lại foreground, recheck trước hành động mới; riêng kết quả URI của picker phải xử lý lỗi đọc/giới hạn quyền theo từng URI.

**Không** biến lỗi `SecurityException` thành crash sản phẩm khi có thể phân loại và hướng dẫn user, nhưng cũng không dùng catch exception để lén thử một API đòi quyền mà user đã từ chối.

## 7. Android: quyền camera và hai hướng chụp ảnh

### 7.1. Tự vận hành camera với CameraX

Nếu ứng dụng có màn camera riêng, overlay vị trí, khung lấy nét và tích hợp xử lý ảnh trực tiếp, có thể chọn CameraX. Luồng:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Compose/Activity
    participant P as Permission controller
    participant CX as CameraX
    participant DB as Local draft store
    U->>UI: Chạm Chụp ảnh
    UI->>P: Check CAMERA
    alt Chưa cấp
        P-->>UI: Request CAMERA từ OS
        U->>P: Chọn cấp hoặc từ chối
    end
    alt Được cấp
        UI->>CX: Bind camera use case với lifecycle
        CX-->>UI: Preview / capture result
        UI->>DB: Lưu file + metadata vào draft nếu thành công
        DB-->>U: Đã lưu ảnh trên thiết bị
    else Không được cấp
        UI-->>U: Cho chọn ảnh có sẵn / ghi mô tả
    end
~~~

Sử dụng `Preview`/`ImageCapture`/`LifecycleCameraController` theo API CameraX phiên bản dự án. **Quyền camera không tự bảo đảm ảnh được lưu**: storage đầy, capture lỗi hoặc Activity bị hủy vẫn có thể khiến operation thất bại. File ảnh/metadata phải được lưu bền vững theo yêu cầu offline-first và cleanup khi user hủy.

### 7.2. Dùng ứng dụng camera ngoài để chụp

Một lựa chọn khác là dùng `ActivityResultContracts.TakePicture` với một `content://` URI do ứng dụng quản lý thông qua `FileProvider`/MediaStore contract phù hợp. Hệ thống chuyển user sang camera app; app nhận Boolean/result, kiểm tra file và quyền truy cập URI.

~~~kotlin
val captureLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.TakePicture()
) { success ->
    if (success) {
        // Kiểm tra URI/file đã tạo, persist vào draft.
        onCaptureResult()
    } else {
        onCaptureCancelled()
    }
}

// Trong onClick, sau khi prepare một content URI hợp lệ:
// captureLauncher.launch(preparedContentUri)
~~~

`onCaptureResult`, `preparedContentUri` do dự án tạo; ví dụ chưa gồm `FileProvider` declaration, lifecycle URI, cleanup. Khi **chỉ gửi intent tới app camera riêng**, ứng dụng gọi thường **không cần tự có CAMERA permission để điều khiển camera**. Tuy nhiên nếu bạn **đã khai báo CAMERA nhưng chưa được cấp**, một số camera intent flows có thể gây `SecurityException` theo API/điều kiện; đừng khai báo quyền chỉ để gọi camera app ngoài. Luôn thử trên thiết bị mục tiêu và không giả định mọi device có camera handler.

### 7.3. Camera permission khác đọc thư viện ảnh

Chụp ảnh mới không tự cần đọc toàn bộ ảnh cũ. Nếu user muốn thêm ảnh có sẵn, **mở Photo Picker** như một hành động riêng. Một app yêu cầu CAMERA + READ_MEDIA_IMAGES cùng lúc chỉ vì nút “Đính kèm hình” có thể đang xin quá mức cần thiết.

### 7.4. Camera ở nền: không tự suy từ việc có quyền

Android hạn chế sử dụng camera/microphone từ background và foreground services theo OS/target SDK, khai báo service type, while-in-use restrictions và các điều kiện ngoại lệ. Một app sổ tay thông thường nên **chụp khi màn hình có ý định rõ và foreground**, không cố tự bật camera khi user rời app. Nếu sản phẩm có use case đặc biệt, phải đọc riêng hướng dẫn background restrictions/store policies chứ không chỉ thêm `FOREGROUND_SERVICE` là đủ.

## 8. Android: microphone, ghi âm và trạng thái hoạt động

### 8.1. Khi nào cần `RECORD_AUDIO`?

Một app **ghi âm trực tiếp** bằng `MediaRecorder`/`AudioRecord` hoặc ghi video có tiếng qua pipeline media phù hợp cần `android.permission.RECORD_AUDIO`. Nếu chỉ **phát lại một file âm thanh**, không cần xin microphone. Nếu người dùng import file âm thanh qua trình chọn tài liệu phù hợp, đó là luồng nhận **file do user chọn**, không phải microphone capture.

Luồng hợp lý cho MIC:

1. User nhấn **Ghi âm**; hiển thị thời lượng dự kiến và nơi lưu.
2. Check `RECORD_AUDIO`.
3. Nếu chưa có, giải thích và request từ hệ điều hành.
4. Chỉ khi granted và recorder khởi tạo thành công mới chuyển **Recording**.
5. Khi user dừng hoặc quyền/lifecycle thay đổi, stop/release resource; ghi file vào private app storage.
6. Nếu chức năng offline-first, lưu file + metadata vào draft/outbox; chỉ nói **Đã lưu trên thiết bị** sau local commit.

### 8.2. State machine recorder

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> CheckingPermission: User chọn ghi âm
    CheckingPermission --> AwaitingPermission: Chưa cấp
    CheckingPermission --> PreparingRecorder: Đã cấp
    AwaitingPermission --> PreparingRecorder: Granted
    AwaitingPermission --> Denied: Denied
    PreparingRecorder --> Recording: Recorder đã khởi tạo
    PreparingRecorder --> Failed: Device/IO lỗi
    Recording --> Saving: User dừng
    Recording --> Interrupted: Quyền/lifecycle/audio session thay đổi
    Saving --> Saved: File và metadata commit
    Saving --> Failed: Lỗi lưu
    Denied --> Idle: Chọn text thay thế
    Interrupted --> Idle: Cleanup
    Saved --> Idle
~~~

Một `permissionGranted` Boolean không đủ đại diện cho `Recording`. Nếu microphone được cấp nhưng recorder không start, app phải hiện lỗi thiết bị/IO chứ không âm thầm tạo file 0 byte rồi báo đã lưu.

### 8.3. Vòng đời và quyền riêng tư

- Ghi âm phải gắn với **thao tác rõ ràng**, có chỉ báo đang ghi và nút dừng dễ thấy.
- Android hiển thị **microphone privacy indicator** ở OS hỗ trợ; app cũng nên có trạng thái UI của chính mình.
- Không giữ recorder sống sau logout, sau chuyển account hoặc khi màn hình không còn có quyền làm việc theo product policy.
- Đừng upload audio thô vào analytics/crash report; đặt retention và quyền xóa rõ.
- Tôn trọng thiết bị audio input/mute và trạng thái microphone access ở OS mới; không dùng quyền OS để tránh thao tác người dùng.

### 8.4. One-time permission

Từ Android 11, người dùng có thể cấp camera/microphone/location **“Only this time”**. Khi session quyền tạm hết, app phải sẵn sàng xử lý denial hoặc process restart; không giả định quyền vẫn tồn tại khi user quay lại sau vài giờ. Đây là lý do **không lưu `micGranted=true` như một preference lâu dài**.

## 9. Android: ảnh — ưu tiên Photo Picker, chỉ xin quyền thư viện khi thật cần

### 9.1. Đính kèm vài ảnh không cần quét toàn bộ thư viện

Với chức năng PHOTO (chọn 1–3 ảnh minh họa), lựa chọn phù hợp là **Android Photo Picker** thông qua `ActivityResultContracts.PickVisualMedia` hoặc `PickMultipleVisualMedia`. App nhận **URI cho các ảnh user chọn**, không được toàn quyền duyệt ảnh khác.

~~~kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ChooseReportPhotos(
    onChosen: (List<Uri>) -> Unit
) {
    val chooser = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickMultipleVisualMedia(
            maxItems = 3
        )
    ) { uris ->
        // Không coi URI là một file path tự do.
        onChosen(uris.take(3))
    }

    Button(onClick = {
        chooser.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }) {
        Text("Chọn tối đa 3 ảnh")
    }
}
~~~

Với một ảnh, dùng `PickVisualMedia` và xử lý `Uri?` (null khi user hủy). Hợp đồng fallback của AndroidX có thể mở một picker phù hợp khi Photo Picker chuẩn không có; **mức giới hạn số lượng có thể khác nhau theo fallback**, nên tự validate danh sách và không dựa hoàn toàn vào `maxItems`. Kiểm tra phiên bản AndroidX Activity thực tế.

**Không khai báo `READ_MEDIA_IMAGES` chỉ vì dùng Photo Picker.** Nó là giải pháp chọn **những ảnh cụ thể người dùng cho phép**.

### 9.2. URI grant không phải quyền đọc ảnh vĩnh viễn

App nên dùng `ContentResolver.openInputStream(uri)`/API tương ứng để đọc nội dung, kiểm tra loại file, kích thước, quyền truy cập và xử lý `SecurityException`/`FileNotFoundException`. Nếu xử lý dài hạn hoặc background upload, có thể:

- **Sao chép vào private app storage** sau khi người dùng chọn và có chính sách giữ/xóa rõ; hoặc
- Xin giữ URI grant bằng `takePersistableUriPermission` **chỉ khi loại URI và contract thực tế hỗ trợ**.

Không biến URI `content://` thành filesystem path bằng `uri.path` hoặc suy rằng luôn tồn tại trong thư mục có thể đọc. Nếu user xóa ảnh nguồn, thu hồi quyền, xóa provider hoặc thiết bị đổi trạng thái, mở URI vẫn có thể lỗi. Với offline upload, copy nội dung được chọn vào app-owned file thường giúp kiểm soát bền vững hơn nhưng tăng trách nhiệm bảo vệ dữ liệu.

### 9.3. Khi app thực sự cần một gallery riêng

Ứng dụng quản lý ảnh chuyên nghiệp hoặc cần quét hàng nghìn assets có thể cần quyền đọc thư viện rộng. Khi đó:

| OS | Quyền liên quan khi cần đọc ảnh/video rộng | Lưu ý |
|---|---|---|
| Android 12L/API 32 trở xuống | `READ_EXTERNAL_STORAGE` theo target/OS thích hợp. | Không copy quyền storage cũ sang API 33+ như giải pháp duy nhất. |
| Android 13/API 33+ | `READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO` theo loại media thực sự cần. | Chỉ xin ảnh nếu không cần video; không xin audio cùng lúc vô cớ. |
| Android 14/API 34+ | Selected Photos Access có `READ_MEDIA_VISUAL_USER_SELECTED` khi dùng gallery custom và muốn xử lý chọn lại, tùy target SDK. | Phân biệt **full**, **partial** và **denied**; compatibility mode có hành vi tạm thời. |

Nếu user chỉ chọn một số ảnh trong Android 14, app **không được** biến “chỉ nhìn thấy 2 ảnh” thành “thư viện thực sự chỉ có 2 ảnh”. Cung cấp nút **“Chọn thêm ảnh”/“Quản lý ảnh được chia sẻ”** phù hợp với permission flow. Các grant partial có thể thay đổi khi app rời foreground, do đó **không lưu permanentlyGranted=true**.

### 9.4. Đọc ảnh khác ghi ảnh vào thư viện

Trên Android 10+ có các trường hợp **ghi media mới vào shared storage bằng MediaStore mà không cần xin quyền storage đọc rộng**. Nếu chỉ lưu ảnh do app tạo hoặc xuất một file do user chọn vị trí, nên xem xét MediaStore/Storage Access Framework đúng scope. Không xin `MANAGE_EXTERNAL_STORAGE` như đường tắt vì quyền này có phạm vi rộng và chịu hạn chế chính sách phân phối.

### 9.5. Khi ảnh chứa thông tin vị trí

Ảnh chụp có thể chứa EXIF GPS, người hoặc thông tin thiết bị. `ACCESS_MEDIA_LOCATION` liên quan truy cập metadata vị trí gốc của media trên Android trong một số tình huống; **không xin quyền này chỉ vì ảnh có thể có GPS**. Nếu nghiệp vụ không cần GPS, nên tránh đọc/upload metadata vị trí hoặc cân nhắc loại bỏ theo policy trước khi gửi.

## 10. Android: vị trí — coarse, fine, when-in-use và background

### 10.1. Lấy vị trí nào là đủ?

| Mục đích | Phạm vi dữ liệu nên cân nhắc |
|---|---|
| Xác định khu vực công tác hoặc thành phố. | **Approximate/coarse** thường đủ. |
| Điền tọa độ gần vị trí kiểm tra máy trong một khuôn viên. | Có thể cần fine, nhưng cần giải thích và cho phép user nhập tay. |
| Theo dõi hành trình thiết bị ngoài giờ làm việc. | **Background location**; là yêu cầu nhạy cảm, cần căn cứ nghiệp vụ, chính sách và UX riêng. |
| User chọn điểm trên bản đồ. | Có thể nhập/chạm bản đồ không cần lấy GPS của thiết bị. |

**Không xin `ACCESS_FINE_LOCATION` chỉ vì UI có bản đồ.** Hiển thị bản đồ hay cho người dùng chọn địa điểm bằng tay có thể không cần vị trí hiện tại.

### 10.2. Android 12+ cho chọn approximate

Nếu feature cần precise, trên Android 12+ nên yêu cầu **`ACCESS_FINE_LOCATION` cùng `ACCESS_COARSE_LOCATION`** theo hướng dẫn của Android, và chấp nhận khả năng user chỉ cấp approximate. Kiểm tra **từng kết quả**:

~~~kotlin
val requestLocation = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestMultiplePermissions()
) { result ->
    val precise = result[
        Manifest.permission.ACCESS_FINE_LOCATION
    ] == true
    val approximate = result[
        Manifest.permission.ACCESS_COARSE_LOCATION
    ] == true

    when {
        precise -> onLocationScopeChosen("precise")
        approximate -> onLocationScopeChosen("approximate")
        else -> onLocationScopeChosen("denied")
    }
}

// Chỉ trong thao tác người dùng yêu cầu vị trí:
// requestLocation.launch(
//     arrayOf(
//         Manifest.permission.ACCESS_COARSE_LOCATION,
//         Manifest.permission.ACCESS_FINE_LOCATION
//     )
// )
~~~

`onLocationScopeChosen` là callback/domain event ví dụ. Khi code request lại trên Android cũ, kiểm tra API/target compatibility. Nếu app chỉ cần coarse, **chỉ xin coarse**, không buộc user chọn precise rồi mới degrade. Khi user chỉ cho approximate, hãy dùng vị trí có độ chính xác thực tế phù hợp; nếu nghiệp vụ thật cần chính xác, cung cấp **nhập thủ công hoặc giải thích yêu cầu bổ sung** chứ không tự tuyên bố “thiếu quyền nên app vô dụng”.

### 10.3. Có location permission không có nghĩa nhận được tọa độ ngay

Sau grant, dùng API location phù hợp như **Fused Location Provider** (Google Play services nếu dự án chọn) hoặc Android LocationManager, kiểm tra error/timeout/last-known location age/accuracy. Một last-known fix có thể **cũ hoặc null**. Đừng điền vị trí chính xác vào biên bản chỉ vì `ACCESS_FINE_LOCATION` đã được cấp; cần xem `accuracy` và timestamp của fix.

Ví dụ domain model:

~~~kotlin
data class CapturedLocation(
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float?,
    val observedAtMillis: Long,
    val source: String
)

sealed interface LocationResult {
    data class Available(
        val value: CapturedLocation
    ) : LocationResult

    data object PermissionMissing : LocationResult
    data object ServiceUnavailable : LocationResult
    data object TimedOut : LocationResult
}
~~~

Không đồng nghĩa `accuracyMeters=10` là bảo đảm ở chính xác vị trí đó; đó là **ước lượng theo API/provider**. Kiểm tra policy về tọa độ đang dùng và có cho phép báo cáo với coarse accuracy không.

### 10.4. Background location là một quyết định riêng

Nếu sản phẩm thật sự phải nhận vị trí khi app không hiển thị, cần xét:

- `ACCESS_BACKGROUND_LOCATION` (Android 10+/API 29 theo cơ chế phù hợp) bên cạnh foreground location.
- Trên Android 11+ phải **xin foreground trước** và luồng nâng cấp background thường hướng người dùng đến **Settings**; không request foreground và background trong cùng prompt.
- Yêu cầu **prominent disclosure** và đáp ứng chính sách cửa hàng ứng dụng về background location; không coi câu “để cải thiện trải nghiệm” là một mục đích đủ cụ thể.
- Foreground service location type, while-in-use restriction, notifications/service policy ở OS/target mới; không dùng FGS để tự vượt giới hạn.
- Hiển thị rõ **khi nào bắt đầu/dừng tracking**, ai thấy dữ liệu, thời gian lưu và cơ chế xóa.

Với ứng dụng sổ tay chỉ cần gắn tọa độ khi người dùng bấm **“Lấy vị trí”**, **không có lý do mặc định để xin background location**.

### 10.5. Tọa độ là dữ liệu nhạy cảm

Tránh log raw lat/long trên crash/analytics, không lưu lịch sử vô thời hạn, không truy cập location trong vòng lặp để “test permission”. Nếu nhiều user dùng chung thiết bị, location gắn báo cáo cần owner và quyền truy cập backend. Nếu user nhập địa chỉ tay, **đánh dấu source=manual**, không trình bày như GPS verified.

## 11. Android: quyền thông báo và Notification Channels

### 11.1. Android 13+ thay đổi permission model

Từ Android 13/API 33, phần lớn **non-exempt notifications** yêu cầu quyền runtime `POST_NOTIFICATIONS` khi app áp dụng cơ chế này. App phải khai báo quyền trong Manifest và **chọn thời điểm xin** theo target SDK/OS behavior. Quyền này liên quan **hiển thị thông báo**, không phải quyền kết nối HTTP, không phải token push và không đồng nghĩa người dùng đã đăng ký mọi loại marketing.

Ở Android 8/API 26+, app còn cần **Notification Channel** cho notifications theo cơ chế đó; user có thể tắt cả app hoặc một channel riêng. Chỉ có `POST_NOTIFICATIONS=GRANTED` chưa đủ để khẳng định mọi thông báo đều xuất hiện.

### 11.2. Xin quyền thông báo khi có giá trị rõ

~~~kotlin
@Composable
fun EnableReportNotifications(
    onPermissionResult: (Boolean) -> Unit
) {
    val context = LocalContext.current
    val request = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { allowed ->
        onPermissionResult(allowed)
    }

    Button(onClick = {
        if (Build.VERSION.SDK_INT >= 33) {
            val granted = ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
            if (granted) {
                onPermissionResult(true)
            } else {
                request.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        } else {
            // Không có runtime POST_NOTIFICATIONS trên Android cũ;
            // vẫn kiểm tra settings/channel khi cần.
            onPermissionResult(
                NotificationManagerCompat.from(context)
                    .areNotificationsEnabled()
            )
        }
    }) {
        Text("Bật thông báo kết quả báo cáo")
    }
}
~~~

Imports cần bổ sung: `Build`, `Manifest`, `PackageManager`, `ContextCompat`, `NotificationManagerCompat` và Compose Activity Result. Đây là **sample tự chứa ở mức chức năng**, chưa tạo channel hoặc đăng ký FCM. `onPermissionResult(true)` chỉ có nghĩa **runtime grant hoặc app notifications enabled theo nhánh**, không phải chứng cứ channel tương ứng chưa bị tắt và thông báo đã được giao. Khi cần xác minh hiệu quả, kiểm tra `areNotificationsEnabled()` cùng `NotificationChannel.importance`, trạng thái app và khả năng của OS.

### 11.3. Tạo channel và xử lý trạng thái user chọn

~~~kotlin
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
    val channel = NotificationChannel(
        "report_updates",
        "Cập nhật báo cáo",
        NotificationManager.IMPORTANCE_DEFAULT
    ).apply {
        description = "Thông báo khi báo cáo đã được xử lý"
    }
    val manager = context.getSystemService(
        NotificationManager::class.java
    )
    manager.createNotificationChannel(channel)
}
~~~

Khi channel đã được tạo, mức quan trọng do user chỉnh có thể không bị app tùy ý nâng trở lại. Không tạo channel mới với ID khác để lách việc user đã tắt channel. Chọn channel/category theo **mục đích thực**, không chia quá nhiều khiến người dùng khó hiểu.

### 11.4. Từ chối thông báo không đồng nghĩa ứng dụng mất chức năng cốt lõi

Nếu user không cho notification, kết quả báo cáo vẫn xem được trong **in-app inbox/trạng thái báo cáo**. Server có thể tiếp tục xử lý job, nhưng **không được tuyên bố push đã được nhìn thấy**. Các ngoại lệ đối với foreground-service notifications và một số notification categories ở Android không phải lý do bỏ qua quyền cho thông báo thường; phải kiểm tra quy định OS/target riêng.

## 12. iOS/iPadOS: Info.plist purpose strings và API tương ứng

Trên iOS, nhiều quyền không nằm trong một Manifest có danh sách như Android; hệ điều hành kiểm tra **usage description keys trong Info.plist**, entitlement/capability khi cần và trạng thái ủy quyền của từng framework. **Thiếu key bắt buộc có thể khiến truy cập bị hệ thống từ chối hoặc app bị chấm dứt**, chứ không phải chỉ làm prompt ít đẹp hơn.

### 12.1. Bảng Info.plist và mục đích

| Quyền/chức năng | Info.plist key đáng chú ý | SDK chính |
|---|---|---|
| Camera tự chụp/quay. | `NSCameraUsageDescription`. | `AVCaptureDevice`, `AVCaptureSession`, `UIImagePickerController` khi dùng API cũ phù hợp. |
| Microphone capture. | `NSMicrophoneUsageDescription`. | `AVAudioApplication`/`AVAudioSession`, `AVFoundation`. |
| PhotoKit đọc/quản lý library. | `NSPhotoLibraryUsageDescription`. | `PHPhotoLibrary`, `PHAsset`. |
| Chỉ thêm ảnh vào Photos library. | `NSPhotoLibraryAddUsageDescription` cho access level tương ứng. | `PHPhotoLibrary`, add-only operations. |
| Location khi app đang dùng. | `NSLocationWhenInUseUsageDescription`. | `CLLocationManager`. |
| Location Always/background theo policy. | `NSLocationAlwaysAndWhenInUseUsageDescription` cùng những cấu hình/capabilities liên quan. | Core Location/background modes nếu đúng use case. |
| Xin full accuracy tạm thời. | `NSLocationTemporaryUsageDescriptionDictionary` với purpose key hợp lệ. | `requestTemporaryFullAccuracyAuthorization(withPurposeKey:)`. |
| Thông báo thông thường. | Không có `NSNotificationsUsageDescription` tương đương. | `UNUserNotificationCenter`; cần capability/entitlement riêng nếu dùng APNs remote push. |

Mô tả phải **đúng tính năng** và được localization phù hợp. Ví dụ:

~~~xml
<key>NSCameraUsageDescription</key>
<string>Chụp ảnh thiết bị để đính kèm báo cáo bạn đang tạo.</string>
<key>NSMicrophoneUsageDescription</key>
<string>Ghi ghi chú âm thanh khi bạn chọn bắt đầu ghi âm.</string>
<key>NSLocationWhenInUseUsageDescription</key>
<string>Điền vị trí hiện trường vào báo cáo khi bạn yêu cầu.</string>
~~~

Đây là fragment của `Info.plist`, **không phải tệp plist hoàn chỉnh**. Trong dự án Xcode mới, có thể cấu hình các giá trị qua Build Settings/target Info; vẫn phải xác minh **Info.plist cuối cùng trong app đã build** chứa usage descriptions chính xác.

### 12.2. Một permission prompt thường được ghi nhớ

Nhiều iOS system prompts, như camera/microphone/location/photo library, chỉ hiện theo trạng thái `notDetermined` hoặc khi hệ điều hành có đường nâng cấp quyền được hỗ trợ. Sau khi user đã `denied`, gọi request API liên tiếp **không đồng nghĩa một prompt mới sẽ xuất hiện**. Cần hiển thị fallback hoặc hướng dẫn mở Settings theo ý định user, thay vì gọi đi gọi lại trong `viewDidAppear`/SwiftUI `.task`.

### 12.3. Quyền OS có phạm vi chính xác

`NSCameraUsageDescription` không cho bạn đọc ảnh trong Photos; `NSPhotoLibraryUsageDescription` không cho ghi âm; `When In Use` location không tự cấp **Always**. Một app có quyền hiển thị notifications không mặc nhiên được tracking location background. **Mỗi chức năng cần quyết định quyền và purpose string riêng.**

## 13. iOS: quyền camera với AVFoundation

### 13.1. Kiểm tra trước, hỏi khi `notDetermined`

~~~swift
import AVFoundation

enum CameraAccessResult {
    case available
    case denied
    case restricted
}

func ensureCameraAccess() async -> CameraAccessResult {
    let status = AVCaptureDevice.authorizationStatus(
        for: .video
    )

    switch status {
    case .authorized:
        return .available

    case .notDetermined:
        let granted = await AVCaptureDevice.requestAccess(
            for: .video
        )
        return granted ? .available : .denied

    case .denied:
        return .denied

    case .restricted:
        return .restricted

    @unknown default:
        return .denied
    }
}
~~~

Chỉ gọi `ensureCameraAccess()` sau khi user chọn tính năng cần camera; khi trả `.available`, tiếp tục thiết lập `AVCaptureSession` và xử lý việc **có thiết bị camera, không bị chiếm dụng, đủ dung lượng, capture result thành công hay không**. Tránh hiển thị “Đã chụp ảnh” ngay khi người dùng chỉ cấp quyền.

### 13.2. Permission không thay quyền sở hữu session

`AVCaptureSession` là tài nguyên cần quản lý theo lifecycle; dừng khi người dùng rời chức năng, khi app mất điều kiện ghi hình hoặc khi user hủy. Một màn hình SwiftUI có thể tạo view model/coordinator giữ camera session, **không khởi tạo một session mới mỗi lần `body` chạy**. UI feedback cho VoiceOver và indicator đang dùng camera phải rõ.

### 13.3. Camera picker hệ thống

Nếu sản phẩm chỉ cần chọn ảnh có sẵn, ưu tiên **PhotosPicker/PHPicker**, không phải camera permission. Nếu dùng luồng `UIImagePickerController(sourceType: .camera)`, kiểm tra thiết bị camera khả dụng, usage description và các chi tiết delegate/presentation phù hợp. Không giả định camera picker và Photos library picker có cùng authorization semantics.

### 13.4. iPad và multiwindow

Khi app có nhiều window scenes, permission camera là quyền ở mức ứng dụng/OS, nhưng **capture session và presentation context** phải gắn đúng cửa sổ đang nhận thao tác. Không cho hai scene đồng thời mặc định sở hữu camera và không dùng singleton camera session bất chấp lifecycle để né xung đột.

## 14. iOS: quyền microphone với AVAudioApplication và AVFoundation

### 14.1. Microphone độc lập với camera

Nếu user chọn thu **audio-only**, không cần camera permission. Nếu user chọn video có tiếng, cần xem cả video và audio capture authorization. Từ iOS 17, API `AVAudioApplication.requestRecordPermission()` là một đường yêu cầu quyền ghi âm, với fallback `AVAudioSession` trên deployment targets cũ.

~~~swift
import AVFAudio

func ensureMicrophoneAccess() async -> Bool {
    if #available(iOS 17.0, *) {
        return await AVAudioApplication.requestRecordPermission()
    } else {
        return await withCheckedContinuation { continuation in
            AVAudioSession.sharedInstance()
                .requestRecordPermission { allowed in
                    continuation.resume(returning: allowed)
                }
        }
    }
}
~~~

Ví dụ này chỉ minh họa cách xin quyền theo version; production nên **kiểm tra trạng thái trước**, phân biệt `notDetermined`/`denied`/`granted`, tránh gọi API không cần thiết và xử lý policy dựa trên state. `AVCaptureDevice.authorizationStatus(for: .audio)`/`requestAccess(for: .audio)` là đường AVFoundation cũng hỗ trợ khi thu media, theo API cụ thể. **Đừng cho rằng hai đường audio permission là hai quyền độc lập**: chúng liên quan quyền truy cập microphone của ứng dụng.

### 14.2. Thiết kế phiên ghi âm

~~~text
User nhấn Ghi âm
  → Kiểm tra microphone authorization
  → Xin quyền nếu cần và được phép prompt
  → Cấu hình AVAudioSession category/mode phù hợp
  → Khởi tạo AVAudioRecorder hoặc capture pipeline
  → Hiển thị Recording + nút Dừng
  → Stop/finish file
  → Persist file + metadata vào report draft
  → Báo "Đã lưu trên thiết bị" sau local commit
~~~

Recorder có thể lỗi vì audio session bị gián đoạn, thiết bị Bluetooth thay đổi, call đến, disk đầy hoặc user hủy. **Không chỉ dựa vào `requestRecordPermission==true` để chuyển UI sang “đã ghi”**.

### 14.3. Vì sao không ghi âm nền mặc định?

Quyền microphone không đồng nghĩa quyền chạy **background audio recording** không giới hạn. Nếu nghiệp vụ thật cần ghi âm khi app sang nền, phải kiểm tra **Background Modes**, audio session category, các điều kiện thực thi của iOS và App Review/privacy policy. Ứng dụng sổ tay ghi chú ngắn nên mặc định **ngừng/đóng flow ghi** theo hành động user/lifecycle và thông báo rõ, không âm thầm thu khi user rời màn.

### 14.4. Không lưu âm thanh vào analytics

Audio có thể chứa tên, địa điểm, cuộc trò chuyện của người khác hoặc thông tin bí mật. Giới hạn dung lượng/thời lượng, phân vùng file theo account, mã hóa và retention theo policy, không log raw bytes hoặc transcript nhạy cảm. Nếu có chuyển giọng nói thành văn bản dùng dịch vụ mạng, đó là **dòng dữ liệu riêng** cần được giải thích minh bạch.

## 15. iOS: ảnh — PhotosPicker, PHPicker, PhotoKit và limited access

### 15.1. Chọn ảnh bằng PhotosPicker không phải xin toàn bộ thư viện

Với user chỉ cần chọn ảnh đính kèm, dùng `PhotosPicker` (SwiftUI) hoặc `PHPickerViewController` (UIKit) để trao **quyền đối với các mục người dùng chọn**. Không cần `PHPhotoLibrary.requestAuthorization(for: .readWrite)` chỉ để mở một system picker chọn vài ảnh.

~~~swift
import SwiftUI
import PhotosUI

struct AttachPhotosView: View {
    @State private var selectedItems: [PhotosPickerItem] = []

    var body: some View {
        PhotosPicker(
            selection: $selectedItems,
            maxSelectionCount: 3,
            matching: .images
        ) {
            Text("Chọn tối đa 3 ảnh")
        }
    }
}
~~~

Sau selection, một ViewModel/coordinator nên nhận items và dùng `loadTransferable(type:)` hoặc transfer API phù hợp để lấy dữ liệu cần thiết, kiểm tra lỗi và lưu bản sao đúng policy. **Không** cho rằng `PhotosPickerItem` là filesystem path bền vững; việc tải có thể thất bại, user có thể hủy hoặc không tải được asset từ provider/cloud trong thời gian offline.

### 15.2. PhotoKit để duyệt/quản lý thư viện rộng

Nếu app thật sự cần query assets trong Photos library, dùng `PHPhotoLibrary.authorizationStatus(for: .readWrite)` và request khi `notDetermined`:

~~~swift
import Photos

func requestPhotoLibraryReadWriteIfNeeded() async
    -> PHAuthorizationStatus {

    let current = PHPhotoLibrary.authorizationStatus(
        for: .readWrite
    )
    guard current == .notDetermined else {
        return current
    }
    return await PHPhotoLibrary.requestAuthorization(
        for: .readWrite
    )
}
~~~

Các trạng thái đáng chú ý:

| `PHAuthorizationStatus` | Ý nghĩa | UX |
|---|---|---|
| `.notDetermined` | Chưa có quyết định. | Hỏi lúc user chọn tính năng cần PhotoKit. |
| `.authorized` | Có quyền theo access level được yêu cầu. | Chỉ truy cập đúng mục đích khai báo. |
| `.limited` | Chỉ một tập assets do user chọn. | Hiển thị assets được phép, cho phép quản lý/chọn thêm bằng UI phù hợp. |
| `.denied` | User từ chối. | Fallback PhotosPicker hoặc mở Settings chủ động. |
| `.restricted` | Hệ thống/chính sách hạn chế. | Không spam request, báo giới hạn và fallback. |

`.limited` là **một kết quả hợp lệ**, không phải “grant thất bại”. App không nên hiển thị “Thư viện trống” nếu chỉ được truy cập 3 ảnh. Có API như `presentLimitedLibraryPicker(from:)` để người dùng thay đổi danh sách tài nguyên được phép trong luồng PhotoKit phù hợp; lựa chọn phải gắn ngữ cảnh, không liên tục ép nâng quyền.

### 15.3. Add-only khác read-write

Nếu app chỉ **lưu một ảnh do app tạo vào Photos library**, dùng mức `.addOnly` và `NSPhotoLibraryAddUsageDescription` khi API yêu cầu, thay vì mặc định xin quyền đọc toàn bộ album. Phần import ảnh có sẵn vẫn có thể dùng PhotosPicker. Một app có `.addOnly` **không được** suy ra có thể enumerate tài sản của user.

### 15.4. Cơ chế permission còn phụ thuộc cloud/provider

User chọn ảnh nằm trong iCloud Photos chưa tải về máy. Dù đã có picker grant, `loadTransferable` có thể cần mạng và có thể thất bại/đợi. Nếu sản phẩm cần làm việc offline, hãy **copy ảnh được chọn vào private app storage** khi đã tải thành công, kiểm tra dung lượng, owner và retention. Không báo “Ảnh sẵn sàng offline” khi mới chỉ có `PhotosPickerItem`.

### 15.5. Ảnh và EXIF

Khi xử lý ảnh, xác định có cần giữ metadata EXIF/GPS, ảnh gốc hay bản nén. Một bản chuyển `Data` sang `UIImage` rồi encode lại có thể làm mất metadata/định dạng; điều này có thể phù hợp hoặc không tùy nghiệp vụ. Với dữ liệu nhạy cảm, cần quyết định minh bạch chứ không giữ mọi EXIF theo mặc định.

## 16. iOS: vị trí với Core Location, When In Use, Always và accuracy

### 16.1. Trạng thái không chỉ là true/false

Trên iOS, `CLLocationManager.authorizationStatus` (hoặc API status theo version) có các kết quả quan trọng:

| Status | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| `.notDetermined` | Chưa quyết định. | Gọi `requestWhenInUseAuthorization()` sau user action. |
| `.authorizedWhenInUse` | Có thể dùng vị trí trong phạm vi khi app đang được sử dụng theo OS semantics. | Lấy fix theo nhu cầu, stop updates khi xong. |
| `.authorizedAlways` | Có permission ở phạm vi Always. | Chỉ dùng background location nếu chức năng, cấu hình và policy thật sự cần. |
| `.denied` | User từ chối hoặc Location Services bị tắt trong điều kiện tương ứng. | Nhập vị trí tay, hướng dẫn Settings nếu user muốn. |
| `.restricted` | Bị policy/thiết bị hạn chế. | Không lặp request; có fallback. |

**Đừng lẫn authorization scope với độ chính xác.** Ngay cả khi `authorizedWhenInUse`, user có thể bật **Precise Location Off**, làm `accuracyAuthorization` là `.reducedAccuracy`. Một ứng dụng chỉ cần khu vực làm việc thường nên **chấp nhận reduced accuracy**.

### 16.2. CLLocationManager với delegate

~~~swift
import CoreLocation
import Foundation

final class ReportLocationCoordinator: NSObject,
    CLLocationManagerDelegate {

    private let manager = CLLocationManager()
    var onStatus: ((CLAuthorizationStatus) -> Void)?

    override init() {
        super.init()
        manager.delegate = self
    }

    func requestLocationWhenNeeded() {
        let status = manager.authorizationStatus
        if status == .notDetermined {
            manager.requestWhenInUseAuthorization()
        } else {
            onStatus?(status)
        }
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        onStatus?(manager.authorizationStatus)
    }
}
~~~

Ví dụ minh họa permission coordination; **chưa bắt đầu nhận location**. Trong production, sau khi được cấp quyền, dùng `requestLocation()`/`startUpdatingLocation()` theo nhu cầu, triển khai `locationManager(_:didUpdateLocations:)`/`didFailWithError` và cleanup. UI updates cần chạy trên main thread/MainActor theo thiết kế concurrency, manager/delegate phải được giữ sống phù hợp. Không chỉ quan sát status rồi suy ra đã có GPS fix.

### 16.3. Reduced vs full accuracy

~~~swift
switch manager.accuracyAuthorization {
case .fullAccuracy:
    // Có thể yêu cầu fix với độ chính xác phù hợp mục đích.
    break
case .reducedAccuracy:
    // Tọa độ giảm độ chính xác; dùng khi nghiệp vụ cho phép.
    break
@unknown default:
    break
}
~~~

Nếu một thao tác thực sự cần full accuracy, Core Location có API `requestTemporaryFullAccuracyAuthorization(withPurposeKey:)` dùng **purpose key được khai báo trong `NSLocationTemporaryUsageDescriptionDictionary`**. Chỉ yêu cầu khi người dùng chọn chức năng đó, giải thích rõ lợi ích; không mặc định bị từ chối là lỗi không thể khắc phục. Full accuracy authorization cũng **không bảo đảm fix tức thì hoặc độ chính xác tuyệt đối**; cần kiểm tra metadata location.

### 16.4. Always/background location

`requestAlwaysAuthorization()` là cơ chế nâng phạm vi quyền theo behavior của iOS và điều kiện plist/background modes. Hệ thống có thể cấp quyền từng giai đoạn và người dùng có thể chọn các tùy chọn khác; **không viết code như thể một lời gọi chắc chắn tạo `authorizedAlways` ngay**. Chỉ yêu cầu khi có use case nền cụ thể mà user đã hiểu, đáp ứng khóa `NSLocationAlwaysAndWhenInUseUsageDescription` và cấu hình Background Modes thích hợp.

Trên iOS, When In Use location có những ngữ cảnh tiếp tục trong foreground/những phiên được hệ thống cho phép, nhưng không tương đương quyền Always để nhận dữ liệu vị trí bất kỳ lúc nào. Một app sổ tay lấy vị trí khi user bấm nút **không nên khai báo background location**.

### 16.5. Thay phương thức khi location unavailable

Nếu user không cấp quyền hoặc provider trả timeout, cho:

- Nhập tên cơ sở/khu vực bằng tay.
- Chọn điểm trên bản đồ mà không bắt buộc dùng GPS hiện tại.
- Gửi báo cáo không kèm tọa độ nếu business rule cho phép.
- Gắn nhãn **Vị trí tự nhập** hoặc **Vị trí gần đúng**; không báo GPS-verified nếu không có fix hợp lệ.

Nếu nghiệp vụ yêu cầu tọa độ vì an toàn, cần giải thích rõ **hành động nào bị chặn**, ai có quyền override và cách hỗ trợ; không lén bật tracking.

## 17. iOS: thông báo với UNUserNotificationCenter

### 17.1. Xin quyền khi có lý do hợp lý

`UNUserNotificationCenter` quản lý authorization cho alerts, sounds và badges. User có thể từ chối, cho phép, hoặc hệ thống có những trạng thái như **provisional/ephemeral** theo loại app và option. Remote notifications qua APNs cần **đăng ký với hệ thống và cấu hình signing/capability**, nhưng đăng ký APNs **khác** việc user cho phép alert.

~~~swift
import UserNotifications

func ensureReportNotificationPermission() async
    -> UNAuthorizationStatus {

    let center = UNUserNotificationCenter.current()
    let current = await center.notificationSettings()

    if current.authorizationStatus == .notDetermined {
        do {
            _ = try await center.requestAuthorization(
                options: [.alert, .sound, .badge]
            )
        } catch {
            // Mức authorization cần được đọc lại;
            // không đánh đồng exception với user denied.
        }
    }

    let updated = await center.notificationSettings()
    return updated.authorizationStatus
}
~~~

Mẫu dựa trên Swift concurrency APIs được SDK hỗ trợ; kiểm tra minimum deployment target và tình huống legacy callback API. Gọi từ **nút “Bật thông báo”** hoặc thời điểm user biết rõ giá trị, **không gọi tự động trong mọi SwiftUI `body`/.task**.

### 17.2. Các trạng thái thông báo

| `UNAuthorizationStatus` | Ý nghĩa UX |
|---|---|
| `.notDetermined` | Chưa được yêu cầu/ra quyết định. |
| `.denied` | Không được gửi alert/sound/badge theo quyền thông thường; có thể cung cấp Settings và in-app inbox. |
| `.authorized` | Được cấp ở mức nào đó; vẫn cần đọc chi tiết settings cho alert/sound/badge. |
| `.provisional` | Quyền gửi thông báo theo chế độ tạm/thụ động phù hợp API; không diễn giải như bật alert đầy đủ. |
| `.ephemeral` | Quyền tạm theo loại ứng dụng/tình huống hệ thống hỗ trợ. |

Kể cả `.authorized`, `UNNotificationSettings` còn có các thuộc tính alert/sound/badge settings. Người dùng có thể bật Focus, Scheduled Summary hoặc các cơ chế hạn chế trình bày, nên **“đã được cấp” không đồng nghĩa “user đã nhìn thấy”**.

### 17.3. Push token không phải sự cho phép theo mục đích

Một thiết bị có thể nhận APNs token khi đăng ký remote notifications nhưng người dùng không bật alert. App/backend nên lưu trạng thái subscription theo **account và mục đích**, không gửi marketing thay vì “cập nhật báo cáo” chỉ vì có token. Token có thể đổi; khi logout, phải cập nhật owner/subscription và không để thông báo nhạy cảm của U-17 hiển thị cho U-28 trên thiết bị chung.

### 17.4. Local notification và remote notification

- **Local notification** được app lập lịch trên thiết bị; cần authorization phù hợp cho kiểu trình bày.
- **Remote push** được gửi qua APNs và backend/provider; cần cấu hình Push Notifications capability/entitlement khi áp dụng, device registration và xử lý notification payload.
- **Silent/background pushes** có các cơ chế và giới hạn riêng, không phải cách bỏ qua lựa chọn tắt hiển thị thông báo, không bảo đảm background job chạy đúng giờ.
- Không đặt nội dung riêng tư đầy đủ của báo cáo trong push payload/notification preview theo mặc định; có thể dùng thông điệp trung tính **“Báo cáo của bạn có cập nhật”** và chỉ mở chi tiết sau xác thực.

### 17.5. Không có notification vẫn phải có đường cập nhật

Người dùng từ chối notification không có nghĩa báo cáo sẽ không được xử lý. Hãy cung cấp **màn hình trạng thái hoặc inbox trong ứng dụng**. Khi user quay lại từ Settings, query lại `notificationSettings()`; không dựa vào Boolean `hasPromptedNotifications` để suy ra được phép alert.

## 18. Mô hình trạng thái permission thống nhất cho UI đa nền tảng

Android và iOS khác API nhưng có thể cùng dùng một domain abstraction để hiển thị trạng thái đúng:

~~~text
PermissionCapability:
  NotRequested
  Requesting
  Granted(scope)
  Limited(scope)
  Denied(canRequestAgain?)
  Restricted
  Unavailable(noDeviceOrService)
  TemporarilyUnavailable

FeatureOperation:
  Idle
  Starting
  Active
  Completed(result)
  Cancelled
  Failed(reason)
~~~

**Hai state machines phải tách nhau.** `PermissionCapability.Granted` không bằng `FeatureOperation.Completed`. Một camera permission được cấp nhưng quá trình chụp vẫn có thể thất bại. Một Photo Picker hoạt động không có full-library grant nhưng vẫn cung cấp URI do user chọn.

### 18.1. Scope không thể nén thành Boolean

| Capability | Các phạm vi có ý nghĩa |
|---|---|
| Camera | Dùng camera tự vận hành, hoặc chỉ system capture flow. |
| Microphone | Được/không được ghi âm; active recording là state khác. |
| Ảnh Android | Picker-selected URI grants / full read / selected photos / denied. |
| Ảnh iOS | Picker-selected items / `.limited` / `.authorized` / `.addOnly` / denied. |
| Location Android | Coarse / fine / background (đủ điều kiện) / denied. |
| Location iOS | When In Use / Always kết hợp reduced/full accuracy / denied. |
| Notification Android | Runtime grant + app notification setting + channel importance. |
| Notification iOS | authorized/provisional/ephemeral/denied và alert/sound/badge settings. |

**Không xây enum `Granted/Denied` rồi cố thêm cờ lẻ cho mọi permission**, vì một số quyền có nhiều chiều độc lập (vị trí = scope thời gian × độ chính xác; notification = app × channel/type). Một mô hình cấu trúc rõ hơn giảm số lỗi điều kiện.

### 18.2. Quyền phải được xác minh ngay trước hành động nhạy cảm

Một flow an toàn:

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Checking: User chọn chức năng
    Checking --> Ready: Quyền hiện hành đủ
    Checking --> Requesting: Chưa cấp và có thể hỏi
    Checking --> Fallback: Denied / Restricted
    Requesting --> Ready: User cấp đủ phạm vi
    Requesting --> Fallback: Từ chối hoặc chỉ cấp phạm vi không đủ
    Ready --> Operating: Khởi tạo camera/mic/location...
    Operating --> Completed: API + persistence thành công
    Operating --> Interrupted: Quyền/thiết bị/lifecycle thay đổi
    Operating --> Failed: API/IO lỗi
    Fallback --> Idle: User chọn cách khác
    Interrupted --> Idle: Cleanup và thông báo
    Failed --> Idle: Retry chủ động
    Completed --> Idle
~~~

Với partial location hoặc photo access **đủ cho mục tiêu**, state có thể chuyển từ Requesting → Ready mà không cần full grant. **Fallback** không phải luôn là màn khóa chức năng; có thể là nhập văn bản, chọn ảnh, hoặc xem trạng thái trong app.

## 19. Vòng đời ứng dụng, điều hướng và callback đến muộn

### 19.1. Không ràng buộc permission prompt với một lần render

Compose có thể recompose; SwiftUI có thể tái tính `body`; Activity/scene có thể bị tái tạo. Nếu gọi requestPermission trực tiếp trong hàm render, app sẽ hỏi đi hỏi lại hoặc đụng race. Dùng **user-intent event → coordinator/state holder → platform permission adapter → kết quả → feature action**.

### 19.2. Operation ID ngăn callback cũ mở sai tính năng

Ví dụ người dùng nhấn **Ghi âm** rồi, trước khi chọn quyền, chuyển sang **Đính kèm ảnh**. Permission result microphone có thể về sau khi màn đã đổi. Không tự start audio recorder chỉ vì callback `granted=true`; coordinator phải đối chiếu **operation ID/owner/current screen**.

~~~text
MIC operation #7 được mở
  → OS permission sheet đang chờ
User chuyển sang PHOTO operation #8
  → #7 bị superseded
OS trả mic granted cho #7
  → cập nhật trạng thái quyền nếu cần
  → KHÔNG bắt đầu ghi âm khi #7 không còn là current intent
PHOTO #8 tiếp tục mở picker
~~~

OS permission có thể vẫn được cấp sau khi user chuyển màn; việc bỏ callback cũ không “thu hồi” quyền. Nhưng **bắt đầu sử dụng phần cứng** phải là hệ quả của ý định đang hợp lệ, không phải một callback không còn owner.

### 19.3. Process death, app resume, navigation

- Android: Activity Result contracts cần được đăng ký đúng lifecycle; navigation/state holder giữ ý định hợp lệ và bảo vệ operation khi host recreate. Không lưu raw ảnh/audio vào `SavedStateHandle`.
- iOS: camera/location managers và delegates phải có lifetime rõ; sau app resume cần đọc lại status cho feature tương ứng; callback delegate đến từ session cũ không được đổi UI màn mới.
- Sau OS process death, **permission grant không phải một Boolean do app phục hồi từ Bundle**. Recheck ở lần cần dùng; dữ liệu đã được app ghi bền vững vẫn được quản lý bởi repository/DB.
- Nếu user logout trong lúc capture/upload đang chạy, dừng những phần tác vụ thuộc tài khoản cũ theo policy; không cho callback cũ ghi vào bản nháp tài khoản mới.

### 19.4. Không nhầm callback grant với callback feature

~~~text
Permission callback:
  CAMERA_GRANTED / CAMERA_DENIED

Camera feature callback:
  CAPTURE_SAVED(fileId) / CAPTURE_CANCELLED / CAPTURE_FAILED

Server callback:
  ATTACHMENT_UPLOADED(attachmentId) / AUTH_ERROR / NETWORK_ERROR
~~~

Ba tầng có error semantics khác nhau. Camera granted không có nghĩa file đã được lưu; file đã lưu không có nghĩa server đã nhận; server nhận ảnh không có nghĩa tài khoản khác được xem ảnh đó.

## 20. Kiến trúc PermissionGateway: tách SDK, chính sách nghiệp vụ và UI

Khi app dùng cả Android và iOS hoặc có nhiều màn sử dụng cùng permission, nên chuẩn hóa **hợp đồng domain** thay vì cho mỗi màn tự gọi API hệ điều hành và tự phân loại denied:

~~~mermaid
flowchart LR
    UI[Compose / SwiftUI / UIKit] --> INTENT[User intent: camera, mic, photos, location, notif]
    INTENT --> COORD[Feature coordinator]
    COORD --> PERM[PermissionGateway interface]
    PERM --> ANDR[Android runtime / picker adapter]
    PERM --> IOS[iOS framework / picker adapter]
    COORD --> ACTION[Capture / Select / Locate / Schedule]
    ACTION --> REPO[Repository: private files / report]
    REPO --> SERVER[Backend theo account và quyền]
    ANDR --> PERM
    IOS --> PERM
    PERM --> COORD
~~~

**Đừng** đặt `CAMERA`, `NSCameraUsageDescription` hay `requestWhenInUseAuthorization()` vào domain module dùng chung. Domain chỉ cần biết capability/result có ý nghĩa; platform layer biết SDK và version. Với Kotlin Multiplatform, có thể chia sẻ contract, nhưng phần **OS permission prompt, ActivityResult registration, Info.plist, delegate, lifecycle** vẫn phải viết adapter native.

### 20.1. Domain model gợi ý

~~~kotlin
enum class Capability {
    CAMERA,
    MICROPHONE,
    PICK_PHOTOS,
    CURRENT_LOCATION,
    REPORT_NOTIFICATIONS
}

sealed interface CapabilityAccess {
    data object NotRequested : CapabilityAccess
    data object Requesting : CapabilityAccess

    // scope ví dụ: "coarse" / "precise" / "limited" / "full".
    data class Granted(
        val scope: String
    ) : CapabilityAccess

    data object Denied : CapabilityAccess
    data object Restricted : CapabilityAccess
    data object Unavailable : CapabilityAccess
}

sealed interface FeatureOutcome {
    data class Success(
        val localRecordId: String
    ) : FeatureOutcome

    data object Cancelled : FeatureOutcome
    data object PermissionUnavailable : FeatureOutcome
    data object DeviceUnavailable : FeatureOutcome
    data object LocalSaveFailed : FeatureOutcome
}
~~~

Đây là **kiểu minh họa**, không phải enum đủ mọi phạm vi. `PICK_PHOTOS` bằng system picker có thể trả **kết quả selection** mà **không cần runtime permission**; không nên ép nó qua hàm `request("READ_MEDIA_IMAGES")`. Tương tự, notification permission có scope/cài đặt nhiều chiều; production có thể dùng structured data classes thay `String`.

### 20.2. Tại sao PermissionGateway không nên hứa “await request” ở mọi nơi?

Một số permission APIs dựa trên callback/delegate được hệ điều hành quản lý, có ràng buộc Activity/scene và chủ sở hữu lifecycle. Một common interface `suspend fun requestPermission(...)` **không tự giải quyết** các chi tiết này:

- Android launcher phải được đăng ký đúng lifecycle, callback có thể đến sau Activity recreation.
- iOS `CLLocationManagerDelegate` / `ASAuthorizationControllerDelegate` (với các cơ chế khác) đòi owner sống đủ lâu; permission state có thể đổi ngoài callback hiện hành.
- Xin notification permission có thể yêu cầu kiểm tra **settings cuối cùng**, không chỉ Boolean callback.
- Một request có thể bị superseded bởi một intent khác trước khi user quyết định.

Kiến trúc nên bao gồm **platform adapter thực thi**, **coordinator quản lý intent**, **repository để persist dữ liệu kết quả** và **OS state refresh**. Không tạo một global permission queue mà mọi màn có thể lấy permission grant rồi tự chạy action cũ.

### 20.3. Lưu trạng thái nào qua process death?

| Trạng thái | Cách giữ |
|---|---|
| User chọn “muốn chụp ảnh” nhưng chưa có kết quả. | Có thể lưu một pending intent nhỏ với operation ID nếu có đường khôi phục hợp lệ; không tự mở camera sau cold start. |
| Quyền hiện hành của OS. | **Query lại qua platform API**; không lưu vĩnh viễn. |
| URI ảnh user đã chọn. | Quản lý theo loại URI grant; copy nội dung vào app storage nếu cần lâu dài. |
| File ảnh/audio đã tạo. | Private file storage + metadata có owner/retention. |
| Tọa độ đã được user chọn để gắn báo cáo. | Local draft/DB theo privacy policy; không tự tiếp tục tracking. |
| Đăng ký nhận thông báo theo sở thích. | Preference server/app riêng, nhưng OS permission phải query riêng. |
| Operation upload đang chờ. | Durable outbox, account ID, idempotency; không chỉ nhớ callback. |

Một `SavedStateHandle`/`rememberSaveable` có thể hỗ trợ khôi phục **ý định màn hình nhỏ**, không thay hệ thống quản lý quyền của OS hay database. Không lưu raw ảnh, audio, token hoặc full GPS history trong Bundle.

### 20.4. Chặn cập nhật từ account cũ

Giả sử U-17 bắt đầu chụp ảnh; permission prompt đang mở thì người dùng logout và U-28 login. Sau đó permission callback đến:

~~~text
operation = CaptureForReport(U-17, REPORT-101, nonce=7)
→ session U-17 bị hủy
→ U-28 login, session generation tăng
→ camera permission callback của operation nonce=7 về
→ PermissionGateway có thể cập nhật access của OS
→ FeatureCoordinator KHÔNG bắt đầu camera / lưu file
   vào report U-28 từ operation U-17.
~~~

Đây không chỉ là lỗi UI. Nếu một file đã được chụp từ trước, repository phải kiểm tra **owner khi commit**, không gán nó cho account hiện hành tùy tiện. Hệ điều hành cấp quyền **cho ứng dụng**, không cấp trực tiếp quyền backend cho một tài khoản cụ thể.

## 21. Thiết kế màn giải thích, xin lại quyền và phương án thay thế

### 21.1. Mỗi quyền cần một câu giải thích minh bạch

| Feature | Giải thích trước prompt (mẫu) | Khi user từ chối |
|---|---|---|
| Camera | “Dùng camera để chụp thiết bị và đính kèm báo cáo này.” | “Bạn có thể chọn ảnh có sẵn hoặc mô tả bằng chữ.” |
| Microphone | “Ghi âm tối đa 30 giây thành ghi chú cho báo cáo.” | “Bạn có thể nhập ghi chú bằng bàn phím.” |
| Photos | “Chọn tối đa 3 ảnh bạn muốn chia sẻ với báo cáo.” | “Bạn có thể bỏ qua ảnh hoặc thử chọn lại.” |
| Location | “Điền vị trí của báo cáo khi bạn bấm Lấy vị trí.” | “Bạn có thể nhập khu vực/địa chỉ bằng tay.” |
| Notification | “Nhận thông báo khi báo cáo của bạn có kết quả xử lý.” | “Bạn vẫn xem được kết quả trong ứng dụng.” |

Đây là **mẫu văn bản cần điều chỉnh theo tính năng thực**, không phải lời khuyên dùng một modal dài với năm permission checkboxes trước khi user thao tác.

### 21.2. Khi nào giải thích bằng UI riêng?

Một màn hoặc bottom sheet giải thích có ích khi user cần hiểu **vì sao chức năng này cần dữ liệu**, chẳng hạn location trong báo cáo công việc. Nhưng **rationale không nên trở thành một “dark pattern”**: không ẩn nút Bỏ qua, không liên tục chặn đường quay lại, không trình bày grant là “bắt buộc” khi có fallback.

Phần quan trọng nên ghi vào usage description/plist và Data Safety/Privacy disclosures theo chính sách phân phối. Chỉ hiện giải thích một lần có ý nghĩa trong ngữ cảnh, không tạo lớp prompt của app mỗi lần người dùng bấm nút.

### 21.3. Denied khác restricted

- **Denied**: user đã từ chối; có thể đổi trong Settings tùy loại permission/OS.
- **Restricted**: thiết bị, parental/MDM policy hoặc giới hạn hệ thống; user có thể **không có quyền tự đổi**.
- **Unsupported/no hardware**: device không có sensor/provider phù hợp; không thể sửa bằng bật Settings.
- **Limited/approximate**: đã có quyền **ở phạm vi hẹp**; app cần xem phạm vi đó có đủ không.

Hiển thị “Vào Settings để bật” cho một thiết bị **không có camera** là sai. Hãy có thông điệp và hành động phù hợp với từng kết quả.

### 21.4. UI cho người dùng đổi ý sau khi từ chối

Giữ một nút **“Thử lại”** khi system cho phép request lại, hoặc **“Mở cài đặt quyền”** khi cần. Luôn dùng **user-initiated click** để mở Settings, không tự nhảy khỏi app. Khi trở lại, query trạng thái permission, cập nhật nút và không auto-start ghi âm/camera nếu ý định cũ đã hết hiệu lực.

### 21.5. Accessibility

- **TalkBack/VoiceOver** đọc rõ tên nút và trạng thái: “Đã chọn 2 trên 3 ảnh”, “Vị trí gần đúng”, “Thông báo bị tắt”.
- Không chỉ biểu đạt bằng màu đỏ/xanh hay icon khóa; có text để user biết bước tiếp theo.
- Các mục nhập tay, fallback, retry/Settings phải dùng được khi tăng Dynamic Type/font scale, bàn phím hoặc Switch Control.
- Không dùng spinner vô hạn khi user đã đóng system picker; cancel trả UI về trạng thái trước đó.
- Hộp thoại hệ điều hành có focus riêng; app không tự overlay khác cạnh tranh focus/voice feedback.
- Khi location fix chậm, cho user tùy chọn **nhập tay** hoặc hủy, không khóa toàn bộ form.

### 21.6. Phân biệt thao tác user cancel với permission denied

User có thể **đóng Photo Picker mà không chọn ảnh**. Điều đó không có nghĩa họ đã từ chối quyền đọc toàn thư viện, vì app có thể chưa xin quyền đó. Tương tự, thoát camera app ngoài không chứng minh `CAMERA` bị denied. UX/log nên ghi `picker_cancelled`/`capture_cancelled` thay vì `permission_denied`.

## 22. Quyền riêng tư sau khi được cấp: giảm dữ liệu và bảo vệ vòng đời

Một app có thể xin quyền rất đúng mà vẫn xâm phạm riêng tư nếu thu quá nhiều dữ liệu, giữ quá lâu hoặc upload không phù hợp. **Quản lý permission** cần tiếp tục qua thu thập → xử lý → lưu → chia sẻ → xóa.

### 22.1. Dữ liệu và retention theo chức năng

| Loại dữ liệu | Giới hạn thu thập | Lưu và quyền truy cập | Xóa/retention |
|---|---|---|---|
| Ảnh camera | Chỉ ảnh user thực chụp/gắn vào báo cáo. | Private app storage, account/report owner; backend ACL. | Xóa bản tạm/ảnh hủy; giữ bản ghi theo policy. |
| Audio ghi chú | Chỉ lúc user bật record; có giới hạn thời lượng. | Private storage, không log transcript/raw bytes. | Cho user xóa trước khi gửi và xử lý remote deletion theo contract. |
| Ảnh Photo Picker | Chỉ các ảnh đã chọn. | Dùng URI grant đúng mục đích hoặc copy bảo vệ. | Không giữ snapshot cả thư viện; cleanup sau unlink. |
| Tọa độ | Chỉ fix cần để gắn báo cáo; độ chính xác tối thiểu. | Tránh raw location trong analytics; kiểm tra owner. | Không lưu lịch sử di chuyển khi không cần. |
| Notification token | Chỉ dùng để gửi cập nhật theo subscription. | Bảo vệ token/account binding, không đưa token vào deep link/log. | Cập nhật khi logout/unsubscribe/token rotation. |

Không hứa **remote deletion hoàn tất** khi thiết bị offline và chưa có server confirmation. Tương tự, tắt permission camera hôm nay **không tự xóa** những ảnh app đã lưu hôm qua; hai luồng quản lý là khác nhau và cần được giải thích nếu sản phẩm có dữ liệu nhạy cảm.

### 22.2. Tách quyền hệ điều hành khỏi sự đồng ý xử lý dữ liệu

User cho phép app dùng microphone để ghi **ghi chú cá nhân** không đồng nghĩa đồng ý gửi audio đến một dịch vụ cloud phân tích giọng nói. Nếu có speech-to-text/AI/transcription/đối tác, cần mô tả đường truyền, mục đích, retention và lựa chọn theo yêu cầu pháp lý, quyền riêng tư và chính sách cửa hàng ứng dụng áp dụng. Permission prompt của OS **không thay thế** mọi nghĩa vụ disclosure/consent.

### 22.3. Những việc không được làm trong analytics/log

Không mặc định ghi:

- Raw ảnh, audio, EXIF GPS, video frame, tọa độ chính xác, tên file nhạy cảm.
- Access/refresh tokens, device push tokens, full notification payload riêng tư.
- Toàn bộ permission request context gồm dữ liệu người dùng hoặc nội dung report.
- “Access denied” kèm nội dung bị cấm truy cập.
- List URI ảnh và đường dẫn private file của user vào crash telemetry.

Có thể đo **loại feature, loại kết quả, OS/API level, thời gian hoặc mã lỗi được phân loại** khi phù hợp chính sách, tránh dữ liệu nhận dạng. Ví dụ metric `photo_picker_cancelled_rate` hữu ích hơn log raw danh sách ảnh user đã chọn.

### 22.4. Data Safety và App Privacy disclosures

Trước phát hành:

- Android/Google Play: kiểm tra Data safety form, disclosure và các chính sách quyền nhạy cảm, đặc biệt background location, broad photo/media access, notification behavior và permissions do SDK bên thứ ba thêm vào.
- Apple/App Store: kiểm tra App Privacy details, purpose strings, entitlements và quy định xử lý dữ liệu riêng tư; tài liệu Privacy Manifest/required-reason APIs có thể áp dụng tùy SDK/API được dùng.
- Cả hai: nội dung mô tả phải **phù hợp hành vi app thật**, cả third-party SDK và backend. Không dùng “ứng dụng không thu thập dữ liệu” nếu ảnh/audio/vị trí được upload/retained.

Không giả định những nghĩa vụ này là bộ tiêu chuẩn pháp lý áp dụng cho mọi nơi. Khi sản phẩm xử lý dữ liệu trẻ em, y tế, nhân viên hoặc vị trí nhạy cảm, cần đánh giá thêm theo jurisdiction và quy định tổ chức.

### 22.5. Background và minh bạch hành vi

Nếu người dùng cho phép vị trí/microphone khi dùng app, điều đó **không tự cấp** mục đích giám sát liên tục trong nền. Một tính năng thật sự cần background phải có business justification, permission/capability đúng, UX chỉ báo hoạt động, nút tắt và test OS restrictions. Không dùng silent push, alarm hoặc service để lén khởi động phần cứng sau khi user rời màn.

## 23. Thiết kế error taxonomy và telemetry không làm lộ bí mật

### 23.1. Đừng gộp mọi lỗi về “permission_denied”

| Loại outcome | Ví dụ | Cách phản hồi |
|---|---|---|
| `not_requested` | User chưa bấm ghi âm. | Không hỏi trước; hiển thị tính năng bình thường. |
| `granted_full` | Camera permission granted. | Thử start camera, vẫn kiểm tra device/IO. |
| `granted_limited` | iOS Photos chỉ chia sẻ vài ảnh. | Hiển thị ảnh trong phạm vi; cho chọn thêm khi user muốn. |
| `granted_approximate` | Android/iOS location giảm độ chính xác. | Dùng coarse nếu đủ hoặc giải thích yêu cầu cao hơn. |
| `denied` | User từ chối microphone. | Text fallback; Settings nếu hợp lý. |
| `restricted` | Device policy không cho camera. | Hướng dẫn quản trị/không có fallback phần cứng. |
| `not_available` | Không có camera/mic/service location. | Không lặp prompt; báo thiết bị không sẵn sàng. |
| `user_cancelled` | Đóng photo picker. | Không tạo file, không báo permission denied. |
| `interrupted` | Recorder bị gián đoạn hoặc quyền bị thu hồi. | Cleanup, giữ dữ liệu đã commit. |
| `local_save_failed` | Hết dung lượng khi lưu ảnh/audio. | Không báo “đã lưu”; giữ input nếu có thể. |
| `server_upload_failed` | Mạng lỗi sau khi ảnh đã lưu local. | Giữ outbox và nói “chờ đồng bộ”. |

### 23.2. Mẫu event analytics không chứa nội dung

~~~text
event_type,feature,outcome,platform,os_major
permission_result,location,approximate,android,14
picker_result,photos,cancelled,ios,17
capture_result,camera,local_save_failed,android,13
notification_result,report_updates,denied,ios,17
~~~

**Các dòng trên là dữ liệu mô phỏng**, không phải telemetry thật. Ngay cả dữ liệu không có ID cá nhân vẫn phải tuân thủ policy consent và retention. Trong một số môi trường, sự kết hợp thời gian/thiết bị/feature vẫn có thể nhận dạng người dùng; vì vậy không mặc nhiên thu mỗi lần user từ chối.

### 23.3. Chỉ một hệ thống trạng thái quyết định hiển thị UX

Permission provider không được trực tiếp gọi navigation của mọi màn hình; UI coordinator chuyển outcome thành state. Nếu user deny rồi mở Settings, khi quay lại, coordinator **đọc lại permission** và quyết định thao tác nào còn cần user bấm. Backend upload failure thuộc repository/outbox, không đổ lỗi cho camera permission.

## 24. Kiểm thử quyền: ma trận trạng thái, hệ điều hành và lifecycle

### 24.1. Ma trận hành vi tối thiểu

| Ca | Nền tảng và điều kiện | Điều phải quan sát |
|---|---|---|
| **T01** | Android: camera chưa hỏi, user bấm Chụp. | Request đúng lúc, grant mới start CameraX, không tự báo đã chụp. |
| **T02** | Android: user deny camera. | Không khởi động CameraX; chọn ảnh có sẵn/text fallback được. |
| **T03** | Android: camera đã cấp nhưng capture lỗi/device busy. | Hiển thị lỗi thiết bị, không báo permission denied. |
| **T04** | Android 11+: one-time mic grant, sau đó OS thu hồi theo điều kiện. | Recheck trước ghi lần sau, không dùng flag cached, không crash. |
| **T05** | Android: camera granted, mic denied khi quay video. | Xử lý từng quyền; không ghi âm, có thông điệp/video silent fallback nếu policy cho phép. |
| **T06** | Android Photo Picker: chọn 2 ảnh rồi hoàn tất. | App chỉ đọc hai URI/asset đã chọn; không cần READ_MEDIA_IMAGES. |
| **T07** | Android Photo Picker: user hủy. | Kết quả trống/cancel; không coi library permission denied. |
| **T08** | Android 14+: app custom gallery dùng Selected Photos Access và user chọn partial. | Chỉ hiển thị selected assets; có đường reselect; sau resume recheck. |
| **T09** | Android 12+: user chỉ cho approximate location. | App nhận coarse, không đòi fine vô hạn; tọa độ có nhãn gần đúng. |
| **T10** | Android: user từ chối background location. | Foreground location được phép vẫn có thể dùng đúng scope; không có tracking nền trái ý. |
| **T11** | Android 13+: POST_NOTIFICATIONS denied. | Không spam permission prompt; in-app report status vẫn xem được. |
| **T12** | Android: app notification được cấp, channel report_updates bị tắt. | App không báo kênh này chắc chắn sẽ hiển thị thông báo. |
| **T13** | iOS: `AVCaptureDevice` camera `.denied`. | Không tự gọi capture; manual/picker fallback hoạt động. |
| **T14** | iOS: microphone `.restricted` hoặc denied. | Không khởi tạo recorder, chọn text fallback. |
| **T15** | iOS PhotosPicker: chọn 2 ảnh. | Không xin `PHPhotoLibrary.readWrite`; lưu dữ liệu đúng selected items. |
| **T16** | iOS PhotoKit `.limited`. | Không coi library trống/full; hiển thị tập được phép và quản lý selection đúng. |
| **T17** | iOS location `authorizedWhenInUse` và `reducedAccuracy`. | Tọa độ gần đúng hoặc nhập tay; không gọi Always không có lý do. |
| **T18** | iOS notifications `.provisional` hoặc denied. | UI phản ánh đúng scope, không coi là full alerts; xem báo cáo trong app. |
| **T19** | Cả hai: user đổi permission trong Settings rồi quay lại. | Recheck và cập nhật UI, không dùng permission cache cũ. |
| **T20** | Cả hai: đổi từ MIC sang PHOTO khi permission dialog đang chờ. | Callback MIC về trễ không tự bắt đầu ghi âm. |
| **T21** | Cả hai: U-17 logout/U-28 login khi capture/upload đang chờ. | Không lưu ảnh/audio/location của U-17 dưới tài khoản U-28. |
| **T22** | Cả hai: đang chụp/ghi âm thì app mất foreground/permission bị thu hồi. | Cleanup/stop an toàn, không phát file giả thành công. |
| **T23** | Cả hai: local storage hết dung lượng khi save media. | Không báo “Đã lưu”, có trạng thái LocalSaveFailed. |
| **T24** | Cả hai: offline khi upload ảnh đã tạo. | File local được giữ, outbox pending; không nhầm lỗi mạng với permission. |

**Kết quả kỳ vọng không phải kết quả đã chạy.** Một test không có OS thật có thể dùng fake adapter để kiểm tra state transitions; nhưng behavior system permission/picker phải được kiểm chứng trên thiết bị hoặc emulator/simulator đủ khả năng cho case đó.

### 24.2. Ma trận phiên bản Android

| Feature | API 30 (Android 11) | API 31/32 (Android 12) | API 33 (Android 13) | API 34+ (Android 14+) |
|---|---|---|---|---|
| Camera/mic runtime | One-time grant có thể có. | One-time; privacy indicators/dashboard. | Tiếp tục tuân lifecycle. | Kiểm tra target/FGS restrictions mới. |
| Chọn ảnh bằng picker | Có thể dùng AndroidX picker/fallback tùy thiết bị. | Tương tự. | System picker phổ biến. | Picker vẫn ưu tiên để tránh broad access. |
| Đọc gallery custom | Permission storage theo OS/target. | Permission storage theo OS/target. | `READ_MEDIA_IMAGES/VIDEO`. | Thêm partial selected photos behavior nếu áp dụng. |
| Location | When In Use/Background tách bước, one-time. | Có approximate/precise. | Có approximate/precise. | Có thêm quy định service/target phù hợp. |
| Notification | Không có POST_NOTIFICATIONS runtime. | Không có POST_NOTIFICATIONS runtime. | Có runtime request cho app áp dụng. | Có runtime request, channel/FGS policy tiếp tục cần xét. |

Không dùng bảng này để thay kiểm tra tài liệu Android cho **target SDK cụ thể**. Ví dụ selected photos behavior trên Android 14 chịu ảnh hưởng target 34+, declaration và compatibility mode. Test nên ghi **OS API + target SDK** để không nhầm hành vi.

### 24.3. Ma trận iOS/iPadOS

| Feature | Tối thiểu cần test | Điều cần chú ý |
|---|---|---|
| Camera | Quyền `notDetermined/authorized/denied/restricted`. | Camera device, interruptions, iPad window scene. |
| Microphone | Record permission và audio session. | iOS 17 `AVAudioApplication` vs API cũ; Bluetooth/call interruption. |
| Ảnh | `PhotosPicker` trên deployment targets hỗ trợ, `PHPicker` khi tương ứng. | User chọn item, limited PhotoKit, iCloud asset tải chậm/không mạng. |
| Location | `When In Use`, reduced/full accuracy, denial. | Một lần cấp quyền, Temporary Full Accuracy khi thật cần, Always flow riêng. |
| Notification | `notDetermined/authorized/denied/provisional`, settings. | APNs token khác user-visible permission; Focus/Summary không bảo đảm delivery. |
| Background/multiwindow | App suspend/terminate, scene change. | Không hứa background tracking/scheduled actions vượt điều kiện OS. |

Không assume iOS 17 là minimum deployment target của mọi app. Nếu sản phẩm hỗ trợ iOS cũ hơn, chọn APIs và availability guards đúng; nếu chỉ hỗ trợ OS mới hơn, bỏ nhánh legacy không cần nhưng giữ đúng permission semantics.

### 24.4. Test điều khiển kết quả bằng fake

Các domain tests có thể dùng một fake gateway thay system prompt:

~~~kotlin
class FakePermissionGateway {
    var camera: CapabilityAccess =
        CapabilityAccess.NotRequested
    var microphone: CapabilityAccess =
        CapabilityAccess.NotRequested

    fun cameraCanStart(): Boolean =
        camera is CapabilityAccess.Granted
}

// Pseudocode assert:
// gateway.camera = Denied; user presses Capture
// expected: no camera start, show picker/text fallback
// gateway.camera = Granted("camera")
// expected: attempt start camera, not report file-saved yet
// user switches to Photo while MIC result is pending
// expected: late MIC result cannot start recorder
~~~

Fake test bảo vệ **logic điều phối**, không chứng minh Android/iOS permission dialog sẽ hoạt động chính xác. Device/instrumentation tests vẫn cần kiểm tra Manifest/Info.plist, quyền đã bị thu hồi, selected photos và service access.

### 24.5. Không dùng một test profile cho mọi ca

Các ca deny/limited/granted là **các trạng thái đầu vào khác nhau**. Tạo test setup riêng hoặc reset permission bằng công cụ test cho từng ca; không nối kết quả C1 sang C2 rồi gán lỗi nhầm. Với iOS, một số prompts chỉ hiện một lần cho app installation/status, nên tester phải dùng môi trường/reset có kiểm soát và không tự kết luận “app không hiện prompt” là bug khi trạng thái OS không còn `notDetermined`.

## 25. Bài thực hành: thiết kế quyền cho Sổ tay hiện trường

### 25.1. Dữ kiện bài tập

Ứng dụng mẫu trên **Android 14/API 34, target SDK 34** và **iOS 17**. Tài khoản thử `U-17` đang tạo báo cáo `REPORT-101`; tài khoản `U-28` không có quyền sửa báo cáo đó. Đây là **dữ kiện giả định dùng để giải bài**, không phải hai thiết bị được khẳng định đã chạy thực tế.

Người dùng có năm thao tác:

1. **CAM:** chụp ảnh hiện trường khi bấm nút.
2. **MIC:** ghi chú âm thanh tối đa **30 giây**.
3. **PHOTO:** chọn tối đa **3 ảnh có sẵn**, không cần quét cả library.
4. **LOC:** gắn tên khu vực hoặc tọa độ khi user bấm, **chấp nhận vị trí gần đúng**.
5. **NOTIF:** nhận cập nhật khi báo cáo xử lý, nhưng có trang trạng thái trong app.

Chính sách giả định: không cần background camera/microphone/location; file ảnh/audio phải được lưu theo account vào private local storage trước khi đưa lên backend; không ghi raw audio/ảnh/tọa độ vào analytics. **Không cần xin READ_MEDIA_IMAGES hoặc PhotoKit readWrite cho luồng chọn ảnh hệ thống**.

### 25.2. Các ca độc lập cần giải

| Ca | Môi trường và hành động | Dữ liệu/kết quả đã cho |
|---|---|---|
| **C1** | Android: user nhấn CAM nhưng từ chối CAMERA. | Camera app-native không được cấp quyền. |
| **C2** | Android: MIC được cấp one-time, user ghi xong; sau đó OS thu hồi quyền trước lần ghi tiếp. | Không có quyền cho lần ghi tiếp. |
| **C3** | Android: PHOTO mở system picker và user chọn đúng **2 ảnh**. | Không yêu cầu quyền toàn thư viện. |
| **C4** | Android: LOC user chọn chỉ **approximate**. | App chấp nhận vị trí gần đúng cho báo cáo. |
| **C5** | Android: NOTIF bị denied; report vẫn được backend xử lý. | User vẫn có in-app status. |
| **C6** | iOS: CAMERA authorized, MICROPHONE denied; user muốn quay video có âm thanh. | Không được ghi âm; nghiệp vụ cho phép video không tiếng. |
| **C7** | iOS: PHOTO user chọn **2 ảnh** qua PhotosPicker. | App không có PhotoKit readWrite permission. |
| **C8** | iOS: LOC là `authorizedWhenInUse` với `reducedAccuracy`. | App chấp nhận khu vực gần đúng. |
| **C9** | iOS: notification status `.provisional`. | Không thể coi là full alert delivery. |
| **C10** | Cả hai: U-17 bắt đầu MIC rồi logout, U-28 login trước callback permission. | Không được tự bắt đầu recorder/lưu file dưới U-28. |

**Mỗi ca là một initial state độc lập**. Không tự suy ra vì C1 từ chối camera thì C6 cũng denied; không tự cộng số ảnh chọn ở C3 và C7 thành “4 ảnh cho báo cáo” vì hai ca khác môi trường.

### 25.3. Câu hỏi thực hành

1. Lập bảng **CAM/MIC/PHOTO/LOC/NOTIF** với permission tối thiểu, API Android/iOS và fallback cho từng thao tác.
2. Trong C1, khi user từ chối camera, app nên hiển thị gì và có được tự gọi lại `RequestPermission` ngay không?
3. Trong C2, tại sao không dựa vào flag `micGranted=true` lưu từ lượt trước? State recorder cần chuyển thế nào?
4. Trong C3, có nên thêm `READ_MEDIA_IMAGES` vào Manifest vì user đã chọn hai ảnh không? Vì sao?
5. Trong C4, app có cần thúc ép user nâng thành precise không? Cần ghi rõ điều gì về tọa độ?
6. Trong C5, kết quả backend có xem được khi notification denied không? Có nên hiện popup xin quyền mỗi lần user mở báo cáo không?
7. Trong C6, nêu các điều kiện để quay video **không tiếng** hợp lệ và UX phải nói gì.
8. Trong C7, nếu `PhotosPickerItem.loadTransferable` lỗi vì ảnh chưa được tải khỏi cloud khi offline, đó là permission denied hay lỗi tải tài nguyên?
9. Trong C8, có nên gọi `requestAlwaysAuthorization()` hoặc temporary full accuracy tự động không?
10. Trong C9, vì sao `.provisional` không đồng nghĩa âm thanh/banner đã được user cho phép đầy đủ?
11. Trong C10, cần kiểm tra những identity/owner nào trước khi khởi tạo recorder hoặc commit file?
12. Nêu những API/trạng thái phải **query lại khi app resume từ Settings**.
13. Tạo state diagram cho ít nhất một thao tác thu dữ liệu, tách OS grant khỏi feature success.
14. Nêu ít nhất **6 test bổ sung** không trùng với tình huống được cho, trong đó có revoke, partial photo, local save failure và callback đến muộn.
15. Đề xuất một mẫu log/metric **không ghi dữ liệu nhạy cảm**, phân biệt user cancel, permission denied, file save failure và upload failure.

### 25.4. Sản phẩm cần nộp

Bài làm gồm:

- Bảng đối chiếu **hai nền tảng** cho năm feature.
- Bảng C1–C10 nêu **permission state**, **feature outcome**, fallback và reason.
- Một sơ đồ tương tác hoặc state machine tách permission → action → persist.
- Ma trận test và quy tắc telemetry tối thiểu.

Đây là **bài tập thiết kế**; các kết quả ở mục 25.2 là **đầu vào giả định**, không phải chứng cứ đã thử trên Android/iOS thật. Người học nếu triển khai thực tế phải ghi OS version, target SDK, device/provider và trạng thái permission được đo, không bịa “PASS”.

## 26. Hướng giải tham khảo cho bài thực hành

### 26.1. Bảng lựa chọn permission tối thiểu

| Feature | Android | iOS | Fallback không ép quyền |
|---|---|---|---|
| CAM | `CAMERA` runtime khi CameraX tự vận hành; camera app ngoài theo capture contract nếu phù hợp. | `NSCameraUsageDescription` + `AVCaptureDevice` video authorization. | Đính kèm ảnh bằng picker hoặc mô tả text. |
| MIC | `RECORD_AUDIO` runtime và recorder có lifecycle rõ. | `NSMicrophoneUsageDescription` + AVAudioApplication/AVFoundation microphone authorization. | Ghi chú text. |
| PHOTO | `PickMultipleVisualMedia(3)`, không cần quyền media rộng cho system picker. | `PhotosPicker(maxSelectionCount: 3)`, không cần PhotoKit readWrite. | Bỏ qua ảnh hoặc thử chọn lại. |
| LOC | `ACCESS_COARSE_LOCATION` là đủ trong bài, không cần FINE/background. | When In Use + reduced accuracy được chấp nhận, không cần Always. | Nhập địa chỉ/khu vực. |
| NOTIF | Android 13+ `POST_NOTIFICATIONS` + app/channel settings; không chặn report workflow. | `UNUserNotificationCenter`, kiểm tra status/settings. | Trang trạng thái/in-app inbox. |

Trong bài giả định app **tự vận hành camera** ở CAM, nên `CAMERA` thực sự cần. Nếu nhóm đổi thiết kế sang camera app ngoài, hãy **xem lại Manifest và permission nhu cầu**, không giữ quyền không dùng. Nếu cần dùng microphone cho video, MIC và CAM phải được xử lý như hai outcomes.

### 26.2. Bảng đáp án C1–C10

| Ca | Permission/capability state | Feature outcome đúng | Fallback/ghi chú |
|---|---|---|---|
| **C1** | Android CAMERA denied. | Không bắt đầu camera app-native. | Ảnh có sẵn qua Photo Picker hoặc mô tả bằng chữ; không auto reprompt. |
| **C2** | Microphone grant cũ đã bị thu hồi trước action mới. | Không bắt đầu recording mới nếu check denied. | Có thể request lại khi user chủ động bấm; stop/cleanup đúng. |
| **C3** | Hai selected URI grants từ picker; không phải full-library grant. | Đọc/lưu **đúng 2 ảnh**, báo thành công chỉ sau khi save local. | Không thêm READ_MEDIA_IMAGES; kiểm tra URI/access/IO. |
| **C4** | Coarse/approximate. | Lấy vị trí gần đúng và ghi nhãn scope/accuracy; chỉ báo đã có vị trí khi nhận fix thật. | Nhập khu vực tay nếu API không trả được fix. |
| **C5** | POST_NOTIFICATIONS denied. | Không hứa notification delivery; report backend vẫn hoạt động. | In-app report status, không spam prompt. |
| **C6** | Camera authorized; microphone denied. | **Video silent** chỉ khi product hỗ trợ rõ; không ghi audio. | Nhãn “Quay không có âm thanh”; hoặc chọn ảnh/text. |
| **C7** | PhotosPicker selected items, không có PhotoKit readWrite. | Đọc/lưu đúng **2 ảnh** user chọn. | Nếu cloud asset chưa tải được: loading/error/retry, không nói OS denied. |
| **C8** | When In Use + reduced accuracy. | Gắn khu vực gần đúng hoặc tọa độ reduced phù hợp. | Không xin Always/precise không cần thiết. |
| **C9** | `UNAuthorizationStatus.provisional`. | Có thể có quiet/provisional delivery theo OS, không hứa banner/sound đầy đủ. | Xem status trong app; kiểm tra alert settings nếu cần. |
| **C10** | OS permission MIC có thể granted, nhưng **operation owner U-17 đã hết hiệu lực**. | Không bắt đầu recorder từ callback cũ, không lưu/đính file dưới U-28. | Flow generation và owner check, cleanup old operation. |

### 26.3. Tình huống Photo Picker không thể tải ảnh đã chọn

Ở C7, nếu `loadTransferable` thất bại khi offline do asset chưa nằm trên thiết bị, **không gán `permission_denied`**. App có quyền với mục user chọn nhưng không thể lấy bytes do cloud/provider/network. Điều đúng là:

1. Phân loại **resource temporarily unavailable** hoặc download error theo API.
2. Không đánh dấu ảnh đã đính kèm thành công nếu chưa persist nội dung cần thiết.
3. Giữ lựa chọn trong khả năng lifecycle còn hợp lệ, cho user thử lại hoặc chọn ảnh khác.
4. Với yêu cầu offline-first, chỉ báo **“Sẵn sàng ngoại tuyến”** sau khi đã có bản sao private local và metadata đúng owner.

### 26.4. Xử lý location reduced/approximate

Trong C4 và C8, app đã quyết định rằng **khu vực gần đúng là đủ**. Vì vậy không có lý do để buộc precise/full accuracy. Nếu dịch vụ location trả một vị trí có độ chính xác kém hơn mong muốn, app cần hiển thị metadata nguồn/độ chính xác phù hợp hoặc cho nhập tay; đừng nói “vị trí GPS chính xác” chỉ vì user cấp scope nào đó.

### 26.5. C10: operation owner là bảo vệ độc lập với OS permission

Một coordinator có thể lưu:

~~~text
PendingCaptureIntent:
  operationId = MIC-OP-7
  accountId = U-17
  reportId = REPORT-101
  sessionGeneration = 4
  feature = MICROPHONE
  status = WaitingForPermission

At callback:
  OS says microphone granted
  currentAccountId = U-28
  currentSessionGeneration = 5
  → stale operation ignored
  → no recorder started
  → no file committed to REPORT-101 under U-28
~~~

Đây là **mô hình logic**, không phải một object lưu credential hoặc permission grant cố định. Cần kiểm tra owner ở **điểm bắt đầu feature và điểm ghi dữ liệu**, vì operation có thể đổi chủ giữa hai bước async. Nếu user logout khi recorder đã active, coordinator phải dừng/cleanup theo policy, không đơn giản chờ callback.

### 26.6. Mẫu sơ đồ nộp

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Android Compose / iOS UI
    participant P as OS Permission/Picker
    participant F as Camera/Microphone/Photos/Location feature
    participant D as Private local data store
    participant B as Backend
    U->>UI: Chọn chức năng
    UI->>P: Query permission hoặc mở system picker
    alt Cấp đủ quyền / user chọn tài nguyên
        P-->>UI: Granted(scope) hoặc selected items
        UI->>UI: Kiểm tra operation owner hiện hành
        UI->>F: Bắt đầu thao tác
        alt Feature thành công
            F-->>UI: File/Location result
            UI->>D: Persist + gắn account/report
            D-->>UI: Local save ACK
            UI-->>U: Đã lưu trên thiết bị
            opt Có mạng và user đồng ý gửi
                UI->>B: Upload theo auth/backend policy
            end
        else Feature lỗi hoặc bị hủy
            F-->>UI: Cancelled / Failure
            UI-->>U: Giải thích + Retry/Fallback
        end
    else Denied/Restricted
        P-->>UI: Denied/Restricted
        UI-->>U: Fallback và Settings tự chọn nếu cần
    end
~~~

Sơ đồ nhấn mạnh **permission/picker result → feature result → local persist → server result** là những ranh giới khác nhau. Không có đường OS “granted” đi thẳng sang “đã lưu báo cáo”.

### 26.7. Bộ test bổ sung

Ngoài C1–C10 có thể kiểm thử độc lập:

- Android 14 custom-gallery partial photos: 2 ảnh được phép, reselect đổi thành 1 ảnh, app không truy cập asset cũ nếu grant đã mất.
- Android camera/mic one-time grant bị thu hồi rồi app quay lại foreground; không crash và không start capture cũ.
- iOS PhotoKit `.limited` và `.restricted`: không báo album trống vô căn cứ, có UX thay thế.
- iOS permission location bị tắt trong Settings khi đang dùng; stop updates, fallback manual.
- Android notification channel bị tắt dù POST_NOTIFICATIONS granted.
- iOS notification được authorize nhưng Focus/Scheduled Summary làm user không thấy banner ngay; không báo “push delivered and read”.
- Local disk full khi lưu ảnh đã chọn; không báo file saved.
- URI picker bị lỗi khi provider không khả dụng; phân biệt tài nguyên lỗi và permission denied.
- Logout U-17 trong lúc audio capture; chặn commit dưới U-28.
- Background restriction khiến upload chờ; không suy rằng permission camera đã mất.

### 26.8. Bảng log kết quả tối thiểu

~~~text
case_code,feature,outcome,platform,os_major
C1,camera,permission_denied,android,14
C3,photos,local_save_success,android,14
C5,notifications,permission_denied,android,14
C7,photos,resource_unavailable,ios,17
C10,microphone,stale_operation_ignored,ios,17
~~~

Các dòng là **ví dụ định dạng** và không phải dữ liệu chạy thật; **C7 resource_unavailable chỉ đúng nếu thực sự xảy ra lỗi cloud/resource**, không thay kết quả C7 ở bảng giả định cho mọi lần thử. Không ghi nội dung ảnh/ghi âm/tọa độ, account ID, token, URI hoặc report body vào log. Một nhóm có thể thêm timing/aggregated metrics nếu đã đánh giá privacy/retention theo môi trường phát hành.

## 27. Những sai lầm hay gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Xin tất cả quyền trong onboarding. | Người dùng không hiểu mục đích, tỷ lệ từ chối cao; quyền thừa. | Request đúng hành động, theo feature. |
| Lưu `isGranted=true` trong preferences rồi dùng mãi. | Quyền có thể bị reset/revoke/giới hạn. | Query OS trước khi dùng và khi app resume. |
| Gộp camera/mic/location/photos/notification vào một Boolean. | Không xử lý từng phạm vi/partial grant. | Structured capability states. |
| Trình bày permission grant là “đã hoàn thành feature”. | Camera chưa chụp, file chưa lưu nhưng UI báo thành công. | Tách OS grant → capture → persist → server ACK. |
| App chỉ cần chọn 1–3 ảnh vẫn yêu cầu đọc cả thư viện. | Thu thập quyền quá mức. | Android Photo Picker / iOS PhotosPicker/PHPicker. |
| Xem chọn ảnh bằng picker là grant thư viện vĩnh viễn. | URI/item lỗi khi app resume, file chưa lưu. | Đúng grant scope; copy vào private storage khi cần. |
| Android 14 user chọn partial ảnh nhưng app báo “thư viện rỗng”. | Hiển thị thiếu dữ liệu và sai sự thật. | Xem selected subset, cho reselect. |
| iOS PhotoKit `.limited` được coi là `.denied`. | User bị ép nâng full permission. | Coi limited là quyền hợp lệ khi đủ nhu cầu. |
| Tự đọc file path từ `content://` URI. | Không truy cập được file, lộ abstraction provider. | Dùng ContentResolver/URI grant, không suy path. |
| Cho camera permission nên tự đọc ảnh cũ. | Camera và photo library là các quyền khác nhau. | Tách CAM và PHOTO. |
| Quay video có tiếng khi mic denied. | Thu âm trái quyền hoặc lỗi pipeline. | Chỉ quay silent khi policy cho phép và UI nói rõ. |
| User chỉ cho coarse location, app loop xin fine. | Gây áp lực và làm hỏng UX. | Dùng coarse nếu đủ; fallback nhập tay. |
| Gọi background location cùng foreground trên Android 11+. | Luồng xin quyền không đúng policy/OS. | Yêu cầu theo giai đoạn và use case rõ. |
| Dùng When In Use trên iOS như Always. | Thu nền vượt phạm vi cấp quyền. | Tách scope thời gian/accuracy và background modes. |
| Gắn GPS vào báo cáo chỉ vì location permission granted. | Chưa có fix hoặc fix quá cũ. | Validate accuracy, age và nguồn. |
| Tắt notification nhưng app bắt user bật để đăng nhập. | Khóa chức năng không liên quan. | In-app inbox/fallback. |
| POST_NOTIFICATIONS granted nên coi channel chắc chắn bật. | User có thể tắt channel/app-level hoặc DND. | Kiểm tra từng channel/settings khi cần. |
| iOS `provisional` bị ghi là full alerts enabled. | Hứa banner/sound không có. | Đọc UNNotificationSettings và UX phù hợp. |
| Có APNs token nghĩa là user đã đồng ý mọi push. | Gửi thông báo trái mục đích. | Tách token, OS permission, subscription/consent. |
| Dùng `shouldShowRequestPermissionRationale()==false` làm chắc “never ask again”. | False còn xảy ra trước lần xin đầu. | Kết hợp lịch sử request/OS state cho UX, không suy diễn. |
| Auto-open Settings sau denied. | Xâm phạm quyền tự quyết định. | Nút tự chọn và fallback. |
| Gọi launcher trong thân Composable hoặc `.task` không guard. | Popup lặp khi recomposition/recreation. | User action + operation owner. |
| Callback permission đến muộn sau account switch vẫn start recorder. | Rò dữ liệu U-17 → U-28. | Generation/owner guard tại start và persist. |
| OS granted nhưng device unavailable thì crash. | Không có camera/mic/location fix. | Handle device/IO error độc lập. |
| Chụp ảnh thành công nhưng lưu thất bại vẫn báo “Đã lưu”. | Mất dữ liệu người dùng. | Kiểm tra file/DB commit. |
| Tắt permission được hiểu là đã xóa dữ liệu cũ. | Dữ liệu đã lưu vẫn tồn tại. | Data retention/deletion flow riêng. |
| Nhét raw GPS/ảnh/audio vào crash log. | Lộ dữ liệu nhạy cảm, ảnh hưởng compliance. | Thu tối thiểu outcome/status, redaction. |
| Android/iOS background task tự coi có permission sẽ chạy. | OS vẫn hạn chế background execution. | Thiết kế lifecycle, scheduler, explicit scope và test. |
| Chỉ test grant happy-path. | Bỏ deny, partial, revoke, restricted, Settings, race. | Ma trận T01–T24 và device tests. |

## 28. Checklist trước khi phát hành

### 28.1. Quyết định sản phẩm và mục đích thu thập

- [ ] Mỗi permission có **user action và mục đích được mô tả cụ thể**.
- [ ] Không yêu cầu camera/mic/location/notification ngay startup nếu không có bối cảnh thích hợp.
- [ ] Mỗi feature có **fallback** hoặc giải thích hậu quả nếu user từ chối.
- [ ] Ảnh có sẵn dùng Photo Picker/PhotosPicker khi chỉ cần selected assets; không giữ broad permission vô cớ.
- [ ] Location chỉ yêu cầu scope/accuracy cần thiết; có phương án nhập tay.
- [ ] Background location/audio/camera không được thêm như một quyền mặc định.
- [ ] Notification bị từ chối không ngăn user xem trạng thái trong app.
- [ ] Privacy/purpose strings và disclosures khớp dữ liệu thực thu/upload/lưu/chia sẻ.

### 28.2. Android Manifest và runtime flow

- [ ] Merged Manifest chỉ có các quyền thực sự dùng; xác minh quyền bị thư viện bổ sung.
- [ ] CameraX/self-capture có `CAMERA` nếu cần, external camera app flow đúng contract URI.
- [ ] Ghi âm có `RECORD_AUDIO`, runtime request và cleanup khi interrupted.
- [ ] Photo Picker dùng `PickVisualMedia`/`PickMultipleVisualMedia`; không xin `READ_MEDIA_IMAGES` chỉ vì picker.
- [ ] Custom gallery nếu có đã xử lý `READ_MEDIA_IMAGES/VIDEO` và Android 14 partial access theo OS/target.
- [ ] Android 12+ cho approximate/fine, không tự buộc user precise khi không cần.
- [ ] Background location nếu có được xin theo đúng giai đoạn, foreground services và store policy.
- [ ] Android 13+ `POST_NOTIFICATIONS` được xin đúng thời điểm; Android 8+ channel được tạo đúng mục đích.
- [ ] `NotificationManagerCompat.areNotificationsEnabled()` và channel setting được kiểm tra khi UX cần xác nhận khả năng hiện thông báo.
- [ ] `shouldShowRequestPermissionRationale` không được dùng như bằng chứng tuyệt đối “permanent denied”.
- [ ] ActivityResult launch từ user action, không từ recomposition; kết quả được kiểm tra owner.
- [ ] Quyền bị thu hồi/one-time expired không làm app crash hoặc tự tạo file rỗng.

### 28.3. iOS/iPadOS Info.plist và permission flow

- [ ] `NSCameraUsageDescription` và `NSMicrophoneUsageDescription` có mô tả đúng, được localization.
- [ ] PhotoKit đọc/quản lý thư viện nếu có dùng `NSPhotoLibraryUsageDescription` và `PHPhotoLibrary` access level đúng.
- [ ] Chỉ thêm ảnh vào library nếu có dùng `.addOnly`/`NSPhotoLibraryAddUsageDescription` thích hợp.
- [ ] PhotosPicker/PHPicker cho selected assets không kéo theo readWrite authorization vô lý.
- [ ] Limited Photo Library được xử lý như một khả năng hợp lệ và có cách chọn thêm.
- [ ] Core Location dùng `When In Use` khi đủ, `Always` chỉ với use case và Info.plist/background modes đúng.
- [ ] Reduced accuracy được chấp nhận hoặc có UI giải thích khi feature thật cần full accuracy.
- [ ] Temporary full accuracy nếu có dùng purpose key trong plist và chỉ yêu cầu theo action.
- [ ] UNUserNotificationCenter đọc authorizationStatus và alert/sound/badge settings; biết `provisional`/`ephemeral`.
- [ ] APNs/capability/token/subscription/consent không bị nhập thành một Boolean chung.
- [ ] Camera/mic/location managers/delegates có lifetime và cleanup đúng scene/lifecycle.
- [ ] SwiftUI `body` không tự tạo request permission hoặc start capture khi render lại.

### 28.4. Dữ liệu, bảo mật và tài khoản

- [ ] OS permission **không** được coi là backend authorization.
- [ ] Media/location gắn với đúng account/report owner khi lưu local và upload.
- [ ] Không có callback của phiên U-17 được phép ghi nhầm vào U-28.
- [ ] Private file storage, encryption/backup/retention/quota được quyết định theo threat model.
- [ ] Raw ảnh/audio/GPS/URI/credential/token không bị ghi vào analytics/log.
- [ ] Dữ liệu user đã tạo được xử lý khi permission bị tắt hoặc account logout; không xóa nhầm draft chưa sync.
- [ ] Background work tuân OS restrictions, không cố bypass bằng permission đã có.
- [ ] Permission denied/restricted được tách khỏi device unavailable, local save failure và network upload error.
- [ ] Backend ACL/authorization, object ownership và upload validation vẫn được triển khai.

### 28.5. Kiểm thử và vận hành

- [ ] Kiểm thử Android 11/12/13/14+ theo **OS API và targetSdkVersion** của build.
- [ ] Kiểm thử iOS deployment target được hỗ trợ, bao gồm API older/newer nếu có.
- [ ] Kiểm thử grant/deny/restricted/limited/partial/approximate/one-time/revoke.
- [ ] Kiểm thử lựa chọn hệ thống bị hủy và chọn đúng số ảnh, kể cả provider/cloud unavailable.
- [ ] Kiểm thử notification channel/Focus/Scheduled Summary khi phù hợp thay vì chỉ kiểm tra push token.
- [ ] Kiểm thử permission đổi khi app trở lại foreground từ Settings.
- [ ] Kiểm thử Activity recreation/scene change và callback đến muộn, không lặp prompt.
- [ ] Kiểm thử account switching và cleanup media operation giữa chừng.
- [ ] Kiểm thử file storage đầy hoặc local DB lỗi sau khi capture thành công.
- [ ] Kiểm thử accessibility với TalkBack/VoiceOver và font lớn.
- [ ] Kiểm tra chính sách store/disclosures/Info.plist/Manifest trước release theo phiên bản hiện hành.

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao app không nên xin camera, microphone, ảnh, vị trí và thông báo cùng lúc ngay khi đăng nhập?

**Câu 2.** Android app chỉ cần đính kèm hai ảnh từ thư viện. Có nhất thiết xin `READ_MEDIA_IMAGES` trên Android 13 không?

**Câu 3.** Trên iOS, `PhotosPicker` khác `PHPhotoLibrary.requestAuthorization(for: .readWrite)` như thế nào về phạm vi dữ liệu?

**Câu 4.** Camera permission đã granted nhưng API chụp ảnh trả lỗi. App có được báo “Đã lưu ảnh” không?

**Câu 5.** Có thể suy rằng user từ chối camera từ việc họ đóng camera app ngoài hoặc Photo Picker không?

**Câu 6.** Vì sao `shouldShowRequestPermissionRationale()==false` không đồng nghĩa chắc chắn “Never ask again”?

**Câu 7.** Android 11+ one-time permission cho camera/mic/location ảnh hưởng gì đến cách lưu permission state?

**Câu 8.** Trên Android 14, nếu user chỉ cho custom gallery nhìn vài ảnh, app nên xử lý tập ảnh như thế nào?

**Câu 9.** `ContentResolver.openInputStream(contentUri)` có thể thất bại dù user vừa chọn ảnh không? Có nên lấy `uri.path` làm file path không?

**Câu 10.** Vì sao truy cập `.limited` trong iOS PhotoKit không phải là `.denied`?

**Câu 11.** Khi app chỉ muốn thêm ảnh do chính app chụp vào iOS Photos library, nên cân nhắc access level nào?

**Câu 12.** Vì sao quay video có tiếng cần xem camera permission và microphone permission độc lập?

**Câu 13.** Tại sao app không được khởi tạo recorder khi chỉ biết `RECORD_AUDIO` đã được cấp vào lần chạy trước?

**Câu 14.** Khi nào Android nên xin `ACCESS_COARSE_LOCATION` thay vì luôn xin fine? Android 12+ có lựa chọn nào cho user?

**Câu 15.** Trên iOS, `authorizedWhenInUse` và `accuracyAuthorization.reducedAccuracy` có thể cùng tồn tại không?

**Câu 16.** Temporary full accuracy trên iOS có làm thay đổi When In Use thành Always không?

**Câu 17.** App có `ACCESS_BACKGROUND_LOCATION` trên Android là có thể định kỳ lấy GPS bất kỳ lúc nào không?

**Câu 18.** Từ Android 13, notification runtime permission có tên gì? Notification channel còn quan trọng không?

**Câu 19.** `UNAuthorizationStatus.provisional` có chứng minh người dùng sẽ nghe âm báo và thấy banner ngay không?

**Câu 20.** Có APNs/FCM push token có đồng nghĩa app được gửi mọi thông báo marketing hoặc notification đã được user đọc không?

**Câu 21.** Người dùng U-17 mở prompt microphone rồi logout; U-28 login trước callback granted. App phải kiểm tra điều gì?

**Câu 22.** Permission được cấp có đảm bảo local file được lưu thành công và backend đã nhận upload không?

**Câu 23.** Người dùng tắt permission camera. Những ảnh đã lưu local có tự biến mất không?

**Câu 24.** Nêu tối thiểu sáu tình huống test ngoài grant happy-path và một số liệu telemetry phù hợp không lộ dữ liệu nhạy cảm.

### 29.1. Gợi ý đáp án

1. Không có ngữ cảnh, xin quá mức, tạo áp lực và tăng rủi ro thu thập thừa. Xin từng quyền theo hành động, có giải thích và fallback.
2. **Không.** Dùng Android Photo Picker để user chọn 2 ảnh, không cần broad library permission cho flow đó.
3. PhotosPicker/PHPicker cung cấp selected items; PhotoKit readWrite cho phép thao tác với tập library trong phạm vi quyền granted/limited và cần mô tả đúng.
4. **Không.** Permission grant chỉ cho phép thử capture; phải có file/DB commit thành công mới báo local saved.
5. Không. Cancel của picker/camera flow là **user_cancelled**, không chứng minh OS permission denied.
6. Vì false có thể xảy ra **trước lần hỏi đầu**, sau một số kiểu denial hoặc do điều kiện khác. Không coi API này là detector tuyệt đối.
7. Quyền có thể hết; query OS ở lần dùng tiếp, không persist `granted=true` như nguồn thật.
8. Hiển thị selected assets trong phạm vi, có đường reselect khi cần, recheck khi resume; không coi những ảnh ngoài grant là dữ liệu trống.
9. Có. URI access có thể bị thu hồi/provider unavailable/file moved; dùng ContentResolver, không chuyển `content://` sang path tùy ý.
10. `.limited` vẫn cho app đọc tập user đã chọn. UX nên chấp nhận và cho quản lý selection thay vì ép full.
11. Cân nhắc `.addOnly` và `NSPhotoLibraryAddUsageDescription` theo API/contract, không xin readWrite khi không cần.
12. Camera video và microphone audio bảo vệ hai nguồn dữ liệu độc lập; user có thể cấp một và từ chối quyền kia.
13. Quyền có thể bị thu hồi/one-time hết và operation owner có thể đổi; recheck OS và feature state.
14. Coarse khi mục đích chỉ cần khu vực. Android 12+ user có thể chọn approximate thay precise.
15. **Có.** Authorization thời gian sử dụng và độ chính xác là **hai chiều riêng**.
16. Không. Temporary full accuracy chỉ liên quan accuracy theo purpose/điều kiện, không tự nâng thời gian từ When In Use sang Always.
17. Không. Còn background execution, service restrictions, OS/target, policy, privacy disclosure và điều kiện user cấp thật.
18. `POST_NOTIFICATIONS`; **có**, Notification Channels vẫn quan trọng cho app chạy Android 8+.
19. Không. Provisional/quiet delivery khác full alert authorization, Focus/Summary còn ảnh hưởng trình bày.
20. Không. Token là định tuyến, không phải consent/được đọc; subscription và OS settings là các lớp khác nhau.
21. Kiểm tra operation ID, accountId, reportId, session generation và màn/intent đang hợp lệ ở **start và persist**; bỏ callback stale.
22. Không. Cần feature success, local persistence và server acknowledgement ở các bước riêng.
23. Không. Quyền truy cập phần cứng và retention/deletion của dữ liệu đã tạo là **hai vấn đề tách biệt**.
24. Ví dụ deny, restricted, partial photos, approximate location, one-time revoked, Settings recheck, callback late, disk full, channel disabled, picker cancel. Metric không nhạy cảm: **tỷ lệ `permission_denied` theo feature/OS major**, có aggregate/retention phù hợp.

## 30. Tài liệu chính thức và kết luận

### 30.1. Android: Runtime permissions, media và location

- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting) — Activity Result API, rationale, one-time grant, permission revoke/auto-reset và cách tiếp tục chức năng khi bị từ chối.
- [Android Developers — Permissions overview](https://developer.android.com/guide/topics/permissions/overview) — phân biệt khai báo Manifest, runtime/dangerous permissions, nguyên tắc xin tối thiểu.
- [Android Developers — Privacy best practices](https://developer.android.com/privacy-and-security/minimize-permission-requests) — giảm permission requests và tôn trọng quyết định người dùng.
- [Android Developers — CameraX overview](https://developer.android.com/media/camera/camerax) — camera capture, lifecycle và các use cases.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker) — selected media, `ActivityResultContracts.PickVisualMedia`/`PickMultipleVisualMedia`, URI access.
- [Android Developers — Granular media permissions](https://developer.android.com/about/versions/13/behavior-changes-13#granular-media-permissions) — thay đổi `READ_MEDIA_IMAGES/VIDEO/AUDIO` ở Android 13.
- [Android Developers — Grant partial access to photos and videos](https://developer.android.com/about/versions/14/changes/partial-photo-video-access) — Android 14 Selected Photos Access, `READ_MEDIA_VISUAL_USER_SELECTED`, compatibility/reselection.
- [Android Developers — Approximate location](https://developer.android.com/develop/sensors-and-location/location/permissions#approximate) — coarse/fine permission và approximate.
- [Android Developers — Background location](https://developer.android.com/develop/sensors-and-location/location/permissions/background) — nâng cấp background scope và điều kiện OS/target.
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission) — Android 13 `POST_NOTIFICATIONS`, target SDK behavior.
- [Android Developers — Create and manage notification channels](https://developer.android.com/develop/ui/views/notifications/channels) — Android 8+ notification channels.
- [Android Developers — Data safety form](https://support.google.com/googleplay/android-developer/answer/10787469) — disclosure trên Google Play; luôn đối chiếu bản chính sách hiện hành.

### 30.2. Apple: Camera, microphone và Photos

- [Apple — Requesting authorization to capture and save media](https://developer.apple.com/documentation/avfoundation/requesting-authorization-to-capture-and-save-media) — camera/microphone usage descriptions, API permission, lưu ảnh/video.
- [Apple — AVCaptureDevice](https://developer.apple.com/documentation/avfoundation/avcapturedevice) — `authorizationStatus(for:)`, `requestAccess(for:)` và camera/microphone capture.
- [Apple — AVAudioApplication.requestRecordPermission](https://developer.apple.com/documentation/avfaudio/avaudioapplication/requestrecordpermission(completionhandler:)) — microphone recording permission trên SDK tương ứng.
- [Apple — PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker) — SwiftUI selected-photo workflow.
- [Apple — PHPickerViewController](https://developer.apple.com/documentation/photosui/phpickerviewcontroller) — UIKit system photo picker.
- [Apple — PHPhotoLibrary](https://developer.apple.com/documentation/photos/phphotolibrary) — access levels, readWrite/addOnly và authorization.
- [Apple — Delivering an enhanced privacy experience in your Photos app](https://developer.apple.com/documentation/photokit/delivering-an-enhanced-privacy-experience-in-your-photos-app) — limited photo library access, usage strings và user selection.

### 30.3. Apple: Location, notifications và privacy

- [Apple — CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager) — location services, delegate, authorization và updates.
- [Apple — requestWhenInUseAuthorization](https://developer.apple.com/documentation/corelocation/cllocationmanager/requestwheninuseauthorization()) — permission foreground và `NSLocationWhenInUseUsageDescription`.
- [Apple — AccuracyAuthorization](https://developer.apple.com/documentation/corelocation/claccuracyauthorization) — full/reduced accuracy.
- [Apple — requestTemporaryFullAccuracyAuthorization](https://developer.apple.com/documentation/corelocation/cllocationmanager/requesttemporaryfullaccuracyauthorization(withpurposekey:)) — purpose key để xin full accuracy tạm theo policy.
- [Apple — UNUserNotificationCenter](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter) — thông báo local/remote, authorization và settings.
- [Apple — Asking permission to use notifications](https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications) — xin đúng ngữ cảnh.
- [Apple — App Privacy details](https://developer.apple.com/app-store/app-privacy-details/) — mô tả dữ liệu được thu thập và cách xử lý.
- [Apple — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy_manifest_files) — các yêu cầu/privacy declarations theo API/SDK khi áp dụng.

### 30.4. Giới hạn phiên bản và tính hoàn chỉnh của code

- API, tên package/module, callback style và hành vi permission có thể thay đổi theo **OS version, target SDK, build configuration và dependency versions**. Bài mô tả các cơ chế đã phổ biến trên Android 11–14+ và iOS hiện đại; trước release cần kiểm tra **tài liệu chính thức mới nhất** cho target dự án, không suy diễn rằng behavior hiện tại cố định vĩnh viễn.
- Các đoạn Kotlin/Swift là **code minh họa từng khía cạnh**, chưa phải project build hoàn chỉnh. Chúng có thể cần thêm imports, Gradle/Swift Package dependencies, Activity/scene state holders, Hilt/DI, async error handling, permission rationale, hardware availability, file storage, backend authorization, localization và tests.
- Sample giả định **U-17/U-28/REPORT-101**, Android API 34/target 34, iOS 17, thời lượng 30 giây và tối đa 3 ảnh là **dữ kiện giảng dạy**; không phải tài khoản thực, kết quả chạy thử hay yêu cầu chung của OS.
- Các phần policy, consent và background access là hướng dẫn kiến trúc/riêng tư chung, **không thay thế tư vấn pháp lý, review store hoặc security/privacy audit** phù hợp sản phẩm.
- Bài thực hiện **STEP 4 — nội dung kiến thức**; các bước kiểm tra học thuật Content QA, biên dịch code và thử trên thiết bị thật thuộc giai đoạn riêng.

### 30.5. Năm nguyên tắc quan trọng

1. **Xin ít nhất:** chỉ yêu cầu quyền khi user thực hiện một hành động cần chúng; chọn **system pickers** thay vì truy cập toàn bộ thư viện khi đủ.
2. **Tách grant khỏi kết quả:** OS permission granted, media captured, local persisted và server acknowledged là **bốn sự kiện khác nhau**.
3. **Phạm vi và phiên bản quan trọng:** ảnh có selected/limited; location có coarse/fine và When In Use/Always; notifications có app/channel hoặc provisional/alert settings.
4. **Từ chối không làm hỏng toàn bộ ứng dụng:** có fallback, retry chủ động, Settings khi phù hợp và hỗ trợ accessibility.
5. **Quyền riêng tư tiếp tục sau prompt:** owner, retention, data minimization, account switching, callback race, background restrictions và telemetry phải được quản lý đến khi dữ liệu được xóa.

**Kết luận:** quản lý quyền **camera, microphone, ảnh, vị trí và thông báo** trên Android/iOS đòi hỏi nhiều hơn một lần gọi permission API. Trước hết hãy xác định **mục đích và phạm vi dữ liệu tối thiểu**: CameraX/AVFoundation khi thật sự chụp, micro chỉ khi user ghi âm, Photo Picker/PhotosPicker cho ảnh được chọn, vị trí gần đúng khi đủ và thông báo chỉ khi user muốn nhận cập nhật. Sau đó thiết kế luồng **kiểm tra quyền → yêu cầu đúng ngữ cảnh → xử lý granted/limited/denied/restricted → thực hiện chức năng → lưu dữ liệu → xác nhận server**, luôn có fallback phù hợp. Android Manifest/Activity Result, iOS Info.plist/AVFoundation/PhotosUI/Core Location/UserNotifications là các adapter khác nhau cho cùng nguyên tắc **người dùng kiểm soát dữ liệu của họ**. Khi ứng dụng kiểm thử cả revoke, partial access, Settings, background, process recreation và đổi tài khoản, sản phẩm mới thực sự vừa hữu ích vừa đáng tin cậy trong các điều kiện sử dụng thực tế.
