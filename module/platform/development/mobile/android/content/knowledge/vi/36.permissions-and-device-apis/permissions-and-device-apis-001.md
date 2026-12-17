# Xin quyền khi chạy đúng lúc người dùng mở tính năng cần quyền đó

**Chương:** Quyền và tích hợp thiết bị  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình bằng ViewModel và luồng dữ liệu, lưu trữ Room, đồng bộ offline bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
**Chủ đề:** Thiết kế luồng xin **runtime permission ngay trong ngữ cảnh người dùng chủ động mở tính năng**; chỉ yêu cầu quyền thực sự cần, giải thích minh bạch, xử lý từ chối/thu hồi đúng và cung cấp phương án thay thế để phần còn lại của ứng dụng vẫn dùng được.

> **Quy tắc nền tảng:** Đừng xin cả loạt quyền lúc mở ứng dụng “để dùng về sau”. Khi người dùng nhấn **Ghi âm**, hãy kiểm tra và xin `RECORD_AUDIO` nếu thật sự cần; khi họ nhấn **Đính kèm ảnh**, hãy ưu tiên **Android Photo Picker** thay vì xin đọc toàn bộ thư viện; khi họ nhấn **Gắn vị trí**, hãy xin mức vị trí tối thiểu phục vụ chức năng ấy. Xin quyền là **một phần của thao tác người dùng**, không phải một bước ép buộc phải vượt qua mới được xem ghi chú.

Bài học dùng ứng dụng giả định **“Sổ tay học Android”**. Người dùng viết và đọc ghi chú bằng Jetpack Compose, dữ liệu được lưu trong Room, chỉnh sửa offline qua ViewModel/Repository, và WorkManager đồng bộ khi mạng trở lại. Có ba chức năng tùy chọn: đính kèm ảnh, ghi âm một đoạn ngắn, gắn vị trí cho ghi chú. Người dùng vẫn phải xem/sửa/sync ghi chú bằng chữ **khi không cấp bất kỳ quyền thiết bị nào**. Tên note `N01`, tài khoản `A` và các thời điểm trong bài chỉ là dữ kiện minh họa do bài học đặt ra, không phải mã của dự án có sẵn.

`SPECIAL_NOTE` trống; không có ràng buộc học thuật bổ sung ngoài chủ đề và phạm vi Android application development.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **vì sao xin quyền đúng thời điểm** cải thiện tính minh bạch và tránh chặn một tính năng không liên quan.
2. Phân biệt **normal permission**, **dangerous/runtime permission**, **special app access**, **role/foreground-service prerequisite** và **URI grant** từ system picker.
3. Xác định quyền nào **không cần** vì đã có API thay thế có phạm vi hẹp, chẳng hạn Photo Picker và Storage Access Framework.
4. Liên kết một permission với **động tác người dùng**, dữ liệu truy cập và lợi ích cụ thể; không xin quyền vì “có trong thư viện”.
5. Thiết kế luồng **check → rationale nếu phù hợp → request → callback → access**, cùng đường Cancel/Denied.
6. Dùng `ActivityResultContracts.RequestPermission`, `RequestMultiplePermissions` và `rememberLauncherForActivityResult` trong Kotlin/Compose.
7. Tránh gọi `launch()` từ thân Composable, `LaunchedEffect(Unit)` khởi động ứng dụng hoặc mọi lần màn hình recompose.
8. Hiểu ý nghĩa và giới hạn của `shouldShowRequestPermissionRationale()`, đặc biệt **false không tự đồng nghĩa “bị từ chối vĩnh viễn”**.
9. Xử lý người dùng chọn **Deny**, từ chối lặp, dialog không còn xuất hiện, quyền bị admin chặn và user tự đổi trong Settings.
10. Kiểm tra **quyền thực tế từ hệ thống**, không coi một Boolean trong DataStore/Room là bằng chứng được cấp.
11. Giữ trạng thái permission đúng khi Activity resume, điều hướng, rotate, process recreation, auto-reset và one-time grant.
12. Dừng/sửa luồng truy cập khi quyền bị thu hồi giữa lúc sử dụng; xử lý `SecurityException` mà không làm mất bản nháp Room.
13. Dùng **Photo Picker** mà không xin `READ_MEDIA_IMAGES` cho trường hợp chỉ cần ảnh do người dùng chọn.
14. Phân biệt **vị trí gần đúng/chính xác** trên Android 12+, foreground/background location, và không xin cả hai loại cùng lúc.
15. Xin `POST_NOTIFICATIONS` đúng lúc người dùng bật thông báo trên Android 13+; biết ngoại lệ FGS và ảnh hưởng target SDK.
16. Kiểm thử bằng emulator/thiết bị cho Android 11–16: lần đầu, Deny, “Only this time”, “Don't ask again”, Settings, auto-reset, đổi account.
17. Viết checklist về dữ liệu cá nhân, permission inventory, manifest, Data safety và phát hành Google Play.
18. Thiết kế UI luôn có **phương án tiếp tục không cấp quyền** khi tính năng chỉ là tùy chọn.

**Yêu cầu trước:** Kotlin cơ bản; hiểu `@Composable`, `remember`, `StateFlow` và event `onClick`; có kiến thức sơ bộ về Activity, AndroidManifest và Activity Result API. Bài không đòi hỏi tự viết MediaRecorder/CameraX/LocationManager hoàn chỉnh.

## 2. Xin quyền đúng ngữ cảnh là gì?

### 2.1. Vấn đề của “quét quyền ngay lúc mở app”

Mẫu UX không phù hợp:

```text
Người dùng mở Sổ tay
        |
        v
App xin CAMERA, RECORD_AUDIO, ACCESS_FINE_LOCATION,
READ_MEDIA_IMAGES, POST_NOTIFICATIONS
        |
        v
Người dùng chưa biết các chức năng cần những quyền đó
        |
        +--> Từ chối nhiều quyền vì thấy không liên quan
        +--> Không đọc/sửa được ghi chú nếu app khóa màn hình
        +--> Permission prompt dễ lặp ở lần mở sau
```

Dù trong tương lai app **có thể** dùng camera, microphone hoặc location, điều đó không có nghĩa **mọi người dùng** cần cấp chúng ngay. Xin quyền sớm khiến lời giải thích thiếu ngữ cảnh và tăng nguy cơ người dùng từ chối hoặc hệ điều hành giới hạn lần xin lại.

### 2.2. Mẫu đúng: chỉ xin lúc bật tính năng có quyền

```text
Mở Sổ tay
   |
   +-- Xem/soạn note bằng chữ ----------> KHÔNG cần CAMERA/MIC/LOCATION
   |
   +-- Nhấn "Đính kèm ảnh" -----------> Android Photo Picker
   |                                    (không cần quyền đọc toàn thư viện)
   |
   +-- Nhấn "Ghi âm" ----------------> Kiểm tra RECORD_AUDIO
   |                                    |
   |                        +-- Granted --> Bắt đầu phiên ghi âm
   |                        +-- Denied  --> Rationale/permission dialog
   |                                            |
   |                                            +-- Grant -> Bắt đầu
   |                                            +-- Deny  -> Vẫn soạn chữ
   |
   +-- Nhấn "Gắn vị trí" -------------> Chỉ xin vị trí foreground phù hợp
   |
   +-- Bật "Nhắc học bằng thông báo" --> Xin POST_NOTIFICATIONS
                                        trên Android 13+ khi cần
```

**Vì sao đúng?** Người dùng vừa thể hiện ý định, nên biết chính xác **quyền phục vụ thao tác nào**. Nếu hệ thống trả Denied, app có thể đưa họ trở về màn hình ghi chú và vẫn hoạt động bình thường.

### 2.3. Khác nhau giữa permission declaration và permission request

Hai bước không thay thế nhau:

1. **Manifest:** Khai báo quyền ứng dụng có thể cần, ví dụ `<uses-permission android:name="android.permission.RECORD_AUDIO"/>`.
2. **Runtime:** Với quyền được Android phân loại dangerous trên OS/target tương ứng, **kiểm tra trạng thái rồi xin khi người dùng thực sự muốn dùng**. Sau khi cấp, chỉ truy cập tài nguyên trong phạm vi hợp lệ.

Manifest có `RECORD_AUDIO` **không** tự cấp quyền ghi âm trên Android hiện đại. Trái lại, không phải mọi quyền khai báo đều sinh runtime dialog; `INTERNET` là một ví dụ normal permission không hỏi người dùng qua `RequestPermission`.

### 2.4. Không “ép” quyền để tiếp tục một tính năng khác

Nếu người dùng từ chối ghi âm:
- vẫn đọc/sửa/xóa note bằng chữ;
- vẫn có thể đính kèm ảnh qua Photo Picker;
- vẫn lưu local trong Room và sync bằng WorkManager;
- chỉ phần **ghi âm trực tiếp bằng micro** không thể chạy.

Nếu **một tính năng cốt lõi** thực sự cần quyền, hãy mô tả rõ giới hạn và phương án thay thế phù hợp. Nhưng đừng vô cớ khóa cả ứng dụng bằng một “permission wall”.

## 3. Năm loại cơ chế truy cập thường bị nhầm

| Cơ chế | Ví dụ | Có nên gọi `RequestPermission`? | Điều cần nhớ |
| --- | --- | --- | --- |
| **Normal permission** | `INTERNET` | Không | Khai báo trong manifest; không có dialog dangerous runtime |
| **Dangerous runtime permission** | `RECORD_AUDIO`, `CAMERA`, `ACCESS_COARSE_LOCATION` | Có, khi API thật sự cần và phiên/OS hỗ trợ | Kiểm tra ngay trước dùng; có thể Denied hoặc bị thu hồi |
| **Special app access / settings flow** | `SYSTEM_ALERT_WINDOW`, `MANAGE_EXTERNAL_STORAGE` (rất hạn chế) | Không dùng contract runtime permission thông thường | Có API/settings và điều kiện riêng, hạn chế bởi policy |
| **System-mediated access** | Photo Picker, `ACTION_OPEN_DOCUMENT`, system camera app | Thường không cần quyền rộng tương ứng | Chỉ được truy cập nội dung người dùng chọn/cấp |
| **Foreground/service/device-specific prerequisite** | Foreground service type, một số Bluetooth/device APIs | Tùy OS/permission | Ngoài runtime grant còn có manifest, service type, device state và policy |

### 3.1. Ba lớp kiểm tra trước khi xin

Trước khi đưa một permission vào Manifest, xác định:

- **Có thật cần tài nguyên nhạy cảm không?** Nếu chỉ đính kèm một ảnh, dùng Photo Picker.
- **Có API ít quyền hơn không?** System camera intent thay cho camera access trực tiếp; Storage Access Framework để chọn file.
- **Đã tới đúng ngữ cảnh chưa?** Người dùng vừa nhấn vào chức năng, hay app chỉ đang mở/đồng bộ background?

**Sai về kỹ thuật:** Gọi `RequestPermission(Manifest.permission.INTERNET)` hoặc `RequestPermission(Manifest.permission.MANAGE_EXTERNAL_STORAGE)` rồi tin rằng sẽ hiện dialog runtime chuẩn. Mỗi cơ chế cấp quyền có hợp đồng riêng.

### 3.2. Permission được cấp không đồng nghĩa camera/micro sẵn sàng

Ngay cả khi `checkSelfPermission()==GRANTED`:
- thiết bị có thể không có camera/mic tương ứng;
- user có thể tắt camera/mic toàn hệ thống;
- phần cứng đang bận hoặc không thể mở;
- foreground/while-in-use condition không còn thỏa;
- backend hay app-specific policy không cho phép;
- API có thể ném exception trong race thu hồi quyền.

Vì vậy quy trình sản phẩm là **check permission + check feature availability + handle API failure**, không chỉ một `if(granted)`.

## 4. Kịch bản sổ tay Android và bảng quyết định quyền

### 4.1. Các tính năng giả định

| Tính năng | Cách triển khai giả định | Quyền cần xin? | Thời điểm |
| --- | --- | --- | --- |
| Đọc, tạo, sửa ghi chú | Compose + ViewModel + Room | Không cần camera/mic/location | Không xin |
| Đồng bộ note qua mạng | Repository + WorkManager | `INTERNET` normal (nếu app dùng network) | Không có runtime dialog |
| Đính kèm ảnh từ thư viện | Android Photo Picker | **Không cần** quyền đọc tất cả media | Khi nhấn “Chọn ảnh” mở picker |
| Đính kèm PDF từ file | Storage Access Framework `OpenDocument` | **Không cần** quyền đọc toàn bộ external storage | Khi nhấn “Chọn PDF” |
| Ghi âm voice memo bằng microphone của app | `MediaRecorder` hoặc audio API trực tiếp | `RECORD_AUDIO` dangerous | Khi nhấn “Ghi âm” |
| Chụp ảnh trong UI CameraX riêng | CameraX truy cập camera trực tiếp | `CAMERA` dangerous | Khi mở màn hình camera tùy chọn |
| Chụp ảnh bằng ứng dụng camera hệ thống | System capture intent, scoped output URI | Thường không cần `CAMERA` của app | Khi nhấn “Chụp bằng camera hệ thống” |
| Gắn địa điểm gần đúng | Location API của app | `ACCESS_COARSE_LOCATION` | Khi nhấn “Gắn vị trí” |
| Gắn tọa độ chính xác thật sự cần | Location API với độ chính xác cao | `ACCESS_COARSE_LOCATION` + `ACCESS_FINE_LOCATION` theo Android 12+ | Sau khi giải thích ích lợi của precise |
| Nhắc học bằng thông báo | Notification bình thường | `POST_NOTIFICATIONS` trên Android 13+ khi target áp dụng | Khi bật “Nhắc học” |
| Chạy WorkManager gửi outbox | JobScheduler/WorkManager | Không cần xin `RECORD_AUDIO` hoặc `CAMERA` | Quyền tính năng không liên quan sync text |
| Dùng micro khi app background lâu | FGS microphone nếu thực sự hợp lệ | Không chỉ `RECORD_AUDIO`; thêm type/permissions và while-in-use restrictions | Thiết kế riêng, không tự khởi chạy |

**Điểm nhấn:** Hệ thống quyền của Android là **theo ứng dụng/UID và API**, không theo tên nút. Tên nút giúp chọn **đúng lúc xin quyền**, còn API thực tế quyết định có cần quyền nào.

### 4.2. Phân tách “chỉ xin khi cần” với “chỉ sử dụng khi cần”

Làm đúng cả hai:
1. Không xin `RECORD_AUDIO` trước khi người dùng chọn ghi âm.
2. Sau khi được cấp, **không tự ghi âm liên tục** hoặc thu thập âm thanh ở tính năng khác; chỉ bắt đầu và dừng theo UX có chỉ báo.
3. Không cho `WorkManager` âm thầm khởi động microphone chỉ vì ở lần trước app đã được cấp quyền.
4. Không lưu audio/temp URI vào log/crash SDK tùy tiện.
5. Khi user dừng hoặc thu hồi quyền, release recorder và đưa UI về trạng thái phù hợp.

Xin quyền đúng thời điểm là **một phần của bảo vệ riêng tư**, không phải giấy phép thu thập bất cứ lúc nào.

## 5. State machine chuẩn cho một quyền nguy hiểm

### 5.1. Các trạng thái UI hữu ích

```text
                Người dùng nhấn mở tính năng
                            |
                            v
                 Check actual permission
                      /            \
             GRANTED              NOT GRANTED
               |                       |
       Kiểm tra API/feature        shouldShowRationale?
               |                     /           \
         Bắt đầu tính năng        true           false
               |                   |               |
         UI đang hoạt động     Explain UI     Initial/ambiguous
               |                   |               |
         Stop/release khi xong  Cancel/Continue    Request once
                                   |                  |
                         Continue -> request dialog  |
                                             |
                          +------------------+------------------+
                          |                                     |
                      User grants                            User denies
                          |                                     |
                    Recheck actual grant                   Keep main UI
                          |                                 usable
                   Begin if still valid                       |
                                                    Optional retry by action
                                                     or Settings guidance
```

Quan trọng: **trạng thái runtime permission thực sự là của hệ thống**. State của Compose như `showRationale`, `requesting`, `hasRequestedFromThisUi` chỉ là **trạng thái trình bày** để tránh prompt lặp và điều khiển dialog.

### 5.2. Quy trình theo Android Developers

1. Người dùng chủ động chọn tính năng.
2. Kiểm tra `ContextCompat.checkSelfPermission(...)`.
3. Nếu đã cấp, thực hiện thao tác nhưng vẫn xử lý lỗi API.
4. Nếu chưa cấp, xét `ActivityCompat.shouldShowRequestPermissionRationale(activity, permission)`.
5. Nếu rationale cần thiết, giải thích **mục đích cụ thể**, có nút **Tiếp tục** và **Để sau**.
6. Chỉ khi người dùng tiếp tục, gọi `ActivityResultLauncher.launch(permission)`.
7. Nhận kết quả bất đồng bộ từ `ActivityResultContracts.RequestPermission`.
8. Nếu được cấp, **kiểm tra lại** rồi mở chức năng; nếu không, hiển thị fallback.
9. Khi quay lại từ Settings/lifecycle resume, **kiểm tra lại từ hệ thống**, không dùng cache grant cũ.

### 5.3. “false” từ rationale có nghĩa gì?

`shouldShowRequestPermissionRationale()==false` có thể xảy ra khi:
- **lần đầu** app chưa hỏi quyền;
- quyền bị từ chối theo cơ chế mà hệ thống không còn hiển thị dialog;
- trạng thái quyền bị policy/quản trị viên hạn chế;
- các trạng thái riêng của phiên bản Android/OEM.

Vì thế **không** viết:

```kotlin
if (!ActivityCompat.shouldShowRequestPermissionRationale(
        activity, Manifest.permission.RECORD_AUDIO
    )
) {
    // SAI: chắc chắn người dùng đã chọn "Don't ask again".
    showSettingsPermanentlyDeniedMessage()
}
```

Kết hợp **kết quả lần xin trước trong luồng UI**, thao tác có chủ đích của người dùng và trạng thái grant thật để quyết định cách giải thích/Settings. Kể cả khi nghi ngờ “permanent denial”, đừng khẳng định tuyệt đối chỉ từ Boolean này.

### 5.4. Không tạo vòng lặp xin quyền

Sai:

```kotlin
// SAI: UI lại launch tự động sau mỗi lần Denied.
if (!granted) {
    launcher.launch(Manifest.permission.RECORD_AUDIO)
}
```

Cũng sai nếu đặt `launcher.launch(...)` trong `LaunchedEffect(Unit)` khi người dùng chỉ vừa mở Home của app, hoặc ngay sau callback Denied lại tự gọi launch lần nữa.

**Nguyên tắc:** Một hành động người dùng dẫn tới **tối đa một lần mở dialog hệ thống** trong chu kỳ đó, trừ khi người dùng chủ động nhấn nút retry mới. Không ép “grant trước rồi mới xem nội dung đã có”.

### 5.5. Fallback là kết quả chính thức, không phải lỗi bất thường

| Trạng thái | UI nên làm |
| --- | --- |
| Granted | Mở chức năng, chỉ truy cập dữ liệu cần thiết |
| Denied lần đầu | Giải thích ngắn và tiếp tục ghi chú bằng chữ |
| Rationale true | Nêu ích lợi + cho Cancel/Continue |
| Dialog không xuất hiện/không thể xin lại | Hướng dẫn người dùng **tự mở** App Settings nếu muốn |
| User thoát màn hình trước khi grant | Không khởi động tính năng ngoài ý định |
| Quyền bị thu hồi khi app nền | Khi resume kiểm tra lại, dừng truy cập không hợp lệ |
| API vẫn lỗi dù có quyền | Hiển thị lỗi phần cứng/trạng thái, release resource |
| Thiết bị không hỗ trợ tính năng | Disable chức năng hoặc dùng API thay thế, không lặp prompt |

## 6. Manifest: khai báo tối thiểu, không xin thừa

### 6.1. Manifest cho bản demo ghi âm và location tùy chọn

Trích đoạn trong **AndroidManifest.xml**:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <!-- Normal permission: networking cho sync nếu ứng dụng dùng internet. -->
    <uses-permission android:name="android.permission.INTERNET" />

    <!-- Dangerous permission: chỉ dùng khi user chọn ghi âm trực tiếp. -->
    <uses-permission android:name="android.permission.RECORD_AUDIO" />

    <!-- Ví dụ location tùy chọn: cần khoảng gần đúng trước. -->
    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />

    <!-- Chỉ khai báo FINE khi có use case precise thực sự. -->
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />

    <!-- Khi app thật sự có thông báo thông thường trên Android 13+. -->
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />

    <application>
        <!-- Gắn vào application có sẵn trong dự án. -->
    </application>
</manifest>
```

Đây là **ví dụ nhiều chức năng tùy chọn**, không phải danh sách mặc định phải có trong mọi ứng dụng sổ tay. Nếu bài thực hành chỉ làm voice memo, có thể chỉ cần `RECORD_AUDIO` (và `INTERNET` nếu module sync qua mạng). Nếu không cần precise location, **bỏ `ACCESS_FINE_LOCATION` khỏi manifest**.

Không thêm quyền rồi để đó “cho dễ”, vì permission inventory, Play Data safety, review và kỳ vọng riêng tư đều thay đổi khi app khai báo/truy cập dữ liệu.

### 6.2. Manifest không tự kích hoạt permission prompt

Trên Android 6.0+ khi target và loại quyền áp dụng, dangerous permission cần grant tại runtime. Code UI sẽ gọi launcher **khi người dùng tương tác**. Không dùng `onCreate` của Application/Activity để “request cho tất cả” khi chưa có ngữ cảnh.

### 6.3. Phân biệt OS version và targetSdk

- `Build.VERSION.SDK_INT` là **Android phiên bản đang chạy**.
- `targetSdkVersion` ảnh hưởng một số hành vi permission prompt, compatibility và điều kiện hệ điều hành.
- `minSdk` xác định API tối thiểu bạn muốn hỗ trợ.
- `compileSdk` quyết định API bạn có thể biên dịch, không trực tiếp quyết định dialog của một thiết bị.
- Một số quyền cũ đã bị thay hoặc hạn chế trên OS mới, ví dụ nhóm quyền media Android 13/14.
- **Không** giả định mọi thiết bị thấy dialog giống nhau; skin OEM và language có thể khác.

Khi test quyền, ghi **cả OS API và targetSdk**, không chỉ nói “chạy trên Android 14”.

## 7. Activity Result API: bản Kotlin Activity không phụ thuộc Compose

### 7.1. Dùng RequestPermission thay onRequestPermissionsResult thủ công

Ví dụ đơn giản trong `ComponentActivity`:

```kotlin
package com.example.notes.permissions

import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat

class VoiceMemoActivity : ComponentActivity() {

    private val micPermission =
        Manifest.permission.RECORD_AUDIO

    private val requestMic =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted && isMicGranted()) {
                startVoiceMemoFeature()
            } else {
                showNonBlockingExplanation()
            }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Thiết lập UI. Không gọi requestMic.launch() ở đây.
        // Nút "Ghi âm" cần gọi onRecordButtonClicked().
    }

    private fun isMicGranted(): Boolean =
        ContextCompat.checkSelfPermission(
            this, micPermission
        ) == PackageManager.PERMISSION_GRANTED

    fun onRecordButtonClicked() {
        when {
            isMicGranted() -> startVoiceMemoFeature()

            ActivityCompat.shouldShowRequestPermissionRationale(
                this, micPermission
            ) -> showMicRationaleWithCancelAndContinue()

            else -> requestMic.launch(micPermission)
        }
    }

    private fun showMicRationaleWithCancelAndContinue() {
        // Hàm minh họa: hiển thị AlertDialog có "Để sau" và
        // "Tiếp tục". CHỈ nút Tiếp tục gọi:
        // requestMic.launch(micPermission)
    }

    private fun startVoiceMemoFeature() {
        // TODO: mở màn hình recorder bằng API thật; cần xử lý
        // SecurityException/hardware availability/cleanup.
    }

    private fun showNonBlockingExplanation() {
        // TODO: Snackbar/Text trong UI:
        // "Chưa có quyền micro; bạn vẫn có thể ghi chú bằng chữ."
    }
}
```

**Tính chất mẫu:** Đây là skeleton tập trung vào event/request callback. Các hàm TODO là **điểm tích hợp UI/recorder chưa triển khai**, không phải một ứng dụng ghi âm hoàn chỉnh; bản Compose đầy đủ về flow ở mục 8.

### 7.2. Register trước, launch chỉ ở đúng event

`registerForActivityResult` dùng để đăng ký callback theo lifecycle. **Đăng ký** có thể diễn ra khi Activity được tạo, nhưng **launch** phải xảy ra sau khi lifecycle cho phép và sau **event người dùng**.

Tương tự trong Compose, `rememberLauncherForActivityResult` đăng ký launcher trong composition; đó không phải hành động mở dialog. Chính `launcher.launch(...)` mở luồng permission của hệ thống.

### 7.3. Callback cấp quyền không thay quyền sở hữu tính năng

Nếu người dùng rời khỏi chức năng trong lúc hệ thống hỏi quyền hoặc session/account thay đổi, app phải cân nhắc **có còn nên mở chức năng sau grant không**. Điều này đặc biệt quan trọng khi callback lưu reference Activity cũ, ViewModel của account A hoặc một draft đã được đóng.

Tầng thực thi nên kiểm tra:
- screen/session còn hợp lệ;
- feature intent còn được người dùng mong muốn;
- permission vẫn granted và API đang cho phép truy cập;
- dữ liệu sẽ lưu về **đúng account/note**.

Không lấy một callback `granted=true` làm “quyền vĩnh viễn” hay “được phép ghi vào bất kỳ note nào”.

## 8. Jetpack Compose: xin RECORD_AUDIO khi nhấn “Ghi âm”

### 8.1. Hành vi mong muốn

Màn hình ghi chú có nút **“Ghi âm cho ghi chú”**. Khi người dùng nhấn:

- Nếu đã có `RECORD_AUDIO`, gọi callback mở chức năng ghi âm.
- Nếu hệ thống gợi ý giải thích rationale, hiển thị dialog ngắn, **có nút “Để sau”**.
- Nếu chưa có quyền và chưa ở trạng thái không thể xin lại, gọi system dialog bằng `rememberLauncherForActivityResult`.
- Nếu từ chối, **không ghi âm**, hiển thị thông báo rõ và để người dùng tiếp tục soạn bằng chữ.
- Nếu người dùng đã thử xin nhưng dialog không còn khả dụng, cung cấp **hướng dẫn mở App Settings theo lựa chọn của họ**; không tự chuyển ngay sang Settings.
- Khi quay lại app từ Settings, kiểm tra quyền mới từ hệ thống, không dùng trạng thái cũ.
- Không tự mở permission prompt khi composable xuất hiện hoặc recomposition.

### 8.2. Dependency cần có

Trong `app/build.gradle.kts` hiện có, kiểm tra module dùng:
- `androidx.activity:activity-compose` cung cấp `rememberLauncherForActivityResult`.
- `androidx.activity:activity` cung cấp `ActivityResultContracts`.
- `androidx.core:core-ktx` cung cấp `ContextCompat` / `ActivityCompat`.
- `androidx.lifecycle:lifecycle-runtime-compose` cung cấp `LifecycleEventEffect`.
- `androidx.compose.material3:material3` cung cấp `Button`, `AlertDialog`, `TextButton` và `Text`.

Dùng phiên bản phù hợp Kotlin, Compose BOM, AGP và minSdk của dự án. Không cần thêm thư viện quản lý quyền không rõ nguồn gốc chỉ để mở một dialog runtime.

### 8.3. Composable hoàn chỉnh cho lớp xin quyền

Tạo `VoiceMemoPermissionEntry.kt`:

```kotlin
package com.example.notes.permissions

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect

@Composable
fun VoiceMemoPermissionEntry(
    activity: ComponentActivity,
    onOpenRecorder: () -> Unit
) {
    val micPermission = Manifest.permission.RECORD_AUDIO

    fun checkMicPermission(): Boolean =
        ContextCompat.checkSelfPermission(
            activity, micPermission
        ) == PackageManager.PERMISSION_GRANTED

    // Chỉ là snapshot cho UI; hệ thống luôn là nguồn sự thật.
    var hasMicPermission by remember {
        mutableStateOf(checkMicPermission())
    }

    // Biến UI không thay thế trạng thái permission ở Android.
    var hasRequestedFromThisUi by rememberSaveable {
        mutableStateOf(false)
    }
    var requestInFlight by remember {
        mutableStateOf(false)
    }
    var showRationale by rememberSaveable {
        mutableStateOf(false)
    }
    var showSettingsHelp by rememberSaveable {
        mutableStateOf(false)
    }
    var showDeniedHint by rememberSaveable {
        mutableStateOf(false)
    }

    // Callback cập nhật qua recomposition, tránh giữ lambda cũ.
    val currentOpenRecorder by rememberUpdatedState(onOpenRecorder)

    val requestMicLauncher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { reportedGranted ->
            requestInFlight = false
            hasMicPermission = checkMicPermission()

            if (reportedGranted && hasMicPermission) {
                showDeniedHint = false
                showSettingsHelp = false
                currentOpenRecorder()
            } else {
                // Không tự launch thêm lần nữa.
                showDeniedHint = true
            }
        }

    // User có thể đổi permission trong App Settings khi app nền.
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        hasMicPermission = checkMicPermission()
        if (hasMicPermission) {
            showDeniedHint = false
            showSettingsHelp = false
        }
    }

    fun requestMicNow() {
        hasRequestedFromThisUi = true
        requestInFlight = true
        requestMicLauncher.launch(micPermission)
    }

    Column {
        Button(
            enabled = !requestInFlight,
            onClick = {
                val grantedNow = checkMicPermission()
                hasMicPermission = grantedNow

                when {
                    grantedNow -> {
                        // Chỉ mở theo sự kiện người dùng.
                        currentOpenRecorder()
                    }

                    ActivityCompat
                        .shouldShowRequestPermissionRationale(
                            activity,
                            micPermission
                        ) -> {
                        showRationale = true
                    }

                    hasRequestedFromThisUi -> {
                        // Có thể hệ thống không còn hiển thị dialog.
                        // Không gọi trạng thái này chắc chắn "permanent".
                        showSettingsHelp = true
                    }

                    else -> {
                        requestMicNow()
                    }
                }
            }
        ) {
            Text("Ghi âm cho ghi chú")
        }

        if (hasMicPermission) {
            Text("Quyền micro đang được cấp.")
        } else {
            Text("Bạn vẫn có thể soạn và lưu ghi chú bằng chữ.")
        }

        if (showDeniedHint) {
            Text(
                "Chưa sử dụng được micro. " +
                "Bạn có thể thử lại khi cần hoặc tiếp tục ghi chú."
            )
        }
    }

    if (showRationale) {
        AlertDialog(
            onDismissRequest = { showRationale = false },
            title = { Text("Cho phép ghi âm?") },
            text = {
                Text(
                    "Sổ tay chỉ cần micro khi bạn chủ động " +
                    "ghi một đoạn âm thanh vào ghi chú. " +
                    "Bạn vẫn có thể ghi chú bằng chữ nếu bỏ qua."
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        showRationale = false
                        requestMicNow()
                    }
                ) {
                    Text("Tiếp tục")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = { showRationale = false }
                ) {
                    Text("Để sau")
                }
            }
        )
    }

    if (showSettingsHelp) {
        AlertDialog(
            onDismissRequest = { showSettingsHelp = false },
            title = { Text("Kiểm tra quyền micro") },
            text = {
                Text(
                    "Nếu hệ thống không còn hiển thị hộp thoại " +
                    "cấp quyền, bạn có thể tự thay đổi quyền " +
                    "trong Cài đặt ứng dụng. Việc này là tùy chọn."
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        showSettingsHelp = false
                        val uri = Uri.fromParts(
                            "package",
                            activity.packageName,
                            null
                        )
                        val intent = Intent(
                            Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                            uri
                        )
                        activity.startActivity(intent)
                    }
                ) {
                    Text("Mở Cài đặt")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = { showSettingsHelp = false }
                ) {
                    Text("Tiếp tục bằng chữ")
                }
            }
        )
    }
}
```

**Cách dùng từ một `ComponentActivity`:**

```kotlin
package com.example.notes.permissions

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent

class NotesActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            VoiceMemoPermissionEntry(
                activity = this,
                onOpenRecorder = {
                    // TODO: điều hướng đến màn hình record thực tế.
                    // Recorder phải kiểm tra lại permission/lifecycle
                    // trước khi mở microphone, và release khi dừng.
                }
            )
        }
    }
}
```

**Đây là ví dụ hoàn chỉnh cho lớp permission/UI**, còn `onOpenRecorder` là callback tích hợp **chưa tự triển khai audio recorder**. Điều đó có chủ ý: yêu cầu cấp quyền và việc điều khiển phần cứng là **hai trách nhiệm riêng**, không được giả một phần đã xong khi mới có Boolean grant.

### 8.4. Phân tích luồng mã

| Đoạn | Trách nhiệm | Nếu bỏ qua thì sao? |
| --- | --- | --- |
| `checkSelfPermission` | Đọc trạng thái thật từ Android | Có thể dùng grant đã bị thu hồi |
| `rememberLauncherForActivityResult` | Đăng ký callback kết quả theo lifecycle Compose | Dễ quản lý request code/callback sai |
| `onClick` | Bảo đảm request gắn với ý định người dùng | Prompt tự xuất hiện khi chỉ mở màn hình |
| `shouldShowRequestPermissionRationale` | Chọn khi cần UI giải thích | Người dùng không hiểu yêu cầu quyền sau khi từ chối |
| Nút `Để sau` | Cho phép bỏ qua | Biến quyền tùy chọn thành cổng ép buộc |
| `hasRequestedFromThisUi` | Trạng thái UX để tránh lặp request vô ích | Có thể spam dialog khi user đã từ chối lặp |
| `LifecycleEventEffect(ON_RESUME)` | Đồng bộ grant sau khi về từ Settings | UI hiển thị trạng thái cũ |
| `rememberUpdatedState` | Gọi callback mới nhất của composable | Callback cũ có thể trỏ tới note/account đã đổi |
| Recheck trong callback | Không tin một kết quả đã cũ | Có thể gọi API khi quyền vừa bị thu hồi |
| Fallback `Text` | UI vẫn hoạt động khi Denied | Người dùng không ghi chú được |

### 8.5. Vì sao không dùng `LaunchedEffect` để xin quyền?

`LaunchedEffect` phù hợp cho side effect gắn với một trạng thái Compose, **không phù hợp** để tự xin quyền mỗi lần màn hình được đưa vào composition khi người dùng chưa bấm tính năng.

Sai:

```kotlin
@Composable
fun WrongVoiceScreen() {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { }

    LaunchedEffect(Unit) {
        // SAI: hỏi khi người dùng chỉ mở màn hình.
        launcher.launch(Manifest.permission.RECORD_AUDIO)
    }
}
```

Đúng: `rememberLauncherForActivityResult` được khai báo trong composition **không có điều kiện**; chỉ gọi `launch()` trong callback `onClick` hoặc sau bước rationale mà người dùng **vừa chấp nhận**.

### 8.6. Các giới hạn cần nêu rõ

- `hasRequestedFromThisUi` chỉ là **cờ UX**. Nó có thể được restore sau rotation, reset sau một số đường process/lifecycle và **không phải** bảng ghi chính xác lịch sử quyền của OS.
- Nếu user/enterprise policy chặn quyền, callback có thể trả false mà không xuất hiện dialog. Hãy cung cấp lựa chọn tiếp tục/Settings, không tạo vòng lặp.
- Khi user đã cấp “Only this time”, quyền có thể tự mất sau phiên sử dụng hoặc bị thu hồi; mỗi lần mở recorder phải kiểm tra lại.
- Khi Activity đổi account/note giữa request và callback, tầng navigation/recorder phải bảo vệ tài nguyên đúng owner; có thể lưu `pendingFeatureIntent` theo session để bỏ callback stale.
- Đối với nhóm ứng dụng có phiên đăng nhập nhiều account, **permission là của app**, không phải “micro chỉ được cấp cho account A”. Phân quyền xem note vẫn do Repository/backend kiểm soát.
- Lớp UI không có quyền bỏ qua trạng thái mic privacy toggle hay hardware issue; phần recorder phải bắt `SecurityException` và release thiết bị.

## 9. Rationale: giải thích đủ, không gây áp lực

### 9.1. Rationale dùng khi nào?

`ActivityCompat.shouldShowRequestPermissionRationale` có thể trả true sau một lần người dùng từ chối mà hệ thống còn cho app xin lại. Khi đó, nên hiển thị **educational UI** ngắn:
- Gắn trực tiếp với tính năng vừa mở.
- Nêu dữ liệu gì truy cập và khi nào.
- Nêu lợi ích mà người dùng nhận được.
- Nêu rõ cách bỏ qua hoặc tính năng thay thế.
- Có nút **Để sau/Hủy**; không tự xin lại khi dialog bị dismiss.
- Nếu người dùng chọn Tiếp tục, mới gọi launcher.

### 9.2. Ví dụ lời giải thích tốt và chưa tốt

| Chưa tốt | Tốt hơn |
| --- | --- |
| “Ứng dụng cần quyền micro để hoạt động.” | “Cho phép dùng micro khi bạn nhấn Ghi âm để thêm voice memo vào ghi chú.” |
| “Bạn phải bật quyền vị trí để tiếp tục.” | “Chúng tôi có thể gắn khu vực hiện tại vào ghi chú nếu bạn chọn. Bạn cũng có thể nhập địa điểm bằng chữ.” |
| “Cho phép truy cập mọi ảnh để đính kèm một ảnh.” | “Chọn một ảnh qua Photo Picker. Không cần mở quyền toàn thư viện.” |
| “Bật notification để dùng app.” | “Bật thông báo nhắc học nếu bạn muốn nhận lời nhắc ngoài ứng dụng.” |
| “Quyền bị từ chối. Thử lại ngay!” | “Bạn có thể tiếp tục ghi chú bằng chữ. Mở Ghi âm lần nữa khi cần.” |

**Không** khuyến khích dark patterns như tạo nút Deny nhỏ/hơi mờ, không cho back/cancel, hoặc làm người dùng nghĩ quyền là bắt buộc dù không liên quan.

### 9.3. Rationale không thay dialog hệ thống

UI giải thích của app **không tự cấp quyền**. Sau khi người dùng chấp nhận rationale, cần gọi `launcher.launch(permission)`; hệ điều hành mới quyết định có hiển thị dialog hay trả kết quả dựa trên trạng thái hiện tại.

### 9.4. Không gắn lời giải thích với permission group

Hệ điều hành có thể nhóm quyền để giảm số dialog. Nhóm quyền và nội dung system dialog có thể thay đổi theo OS/target SDK. Không suy luận rằng:
- “Micro và camera cùng một dialog nên được cấp cùng lúc”.
- “Một grant vị trí luôn bao gồm cả chính xác và nền”.
- “Nếu đã cấp quyền ảnh thì chắc chắn thấy toàn bộ thư viện”.

Hãy kiểm tra **từng permission/khả năng truy cập cụ thể** mà API thực sự cần.

## 10. Denied, “Don't ask again” và dẫn sang Settings

### 10.1. Mô hình các kết quả

| Kết quả | Điều chắc chắn biết | Hành động UI |
| --- | --- | --- |
| `checkSelfPermission == GRANTED` | Hiện tại permission được cấp theo hệ thống | Có thể thử mở API, vẫn handle lỗi |
| Callback `false` | Lần request không được cấp | Không truy cập, giữ tính năng khác |
| `shouldShowRationale == true` | Hệ thống gợi ý giải thích trước lần xin tiếp | Cho rationale có Cancel |
| `shouldShowRationale == false` | Không gợi ý rationale **ở trạng thái này** | Không suy ra chắc chắn đã “permanently denied” |
| Không có dialog ở lần retry | Có thể do deny lặp/policy/OS state | Giải thích tùy chọn App Settings; không spam |
| Về từ App Settings | Không biết user đã thay đổi gì nếu chưa check | `checkSelfPermission` trong `ON_RESUME` |

### 10.2. Đừng tự mở Cài đặt ngay sau Deny

Một lần Denied có thể đơn giản là quyết định “chưa muốn dùng tính năng hôm nay”. Tốt hơn:
- Hiển thị thông báo ngắn.
- Cho tiếp tục dùng note text.
- Khi người dùng **chủ động** bấm Ghi âm sau đó, cân nhắc rationale/retry.
- Chỉ đề xuất Settings khi phù hợp và để user tự quyết định.

Không spam bằng cách liên tục gọi `startActivity(Settings.ACTION_APPLICATION_DETAILS_SETTINGS)` hoặc chặn Back để ép người dùng quay lại.

### 10.3. Intent mở trang Cài đặt ứng dụng

```kotlin
fun openThisAppsSettings(activity: android.app.Activity) {
    val uri = android.net.Uri.fromParts(
        "package",
        activity.packageName,
        null
    )
    val intent = android.content.Intent(
        android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
        uri
    )
    activity.startActivity(intent)
}
```

Khi app resume, gọi `ContextCompat.checkSelfPermission`. **Không** coi `startActivity` thành công là “người dùng đã cấp quyền”.

### 10.4. Đừng dùng cờ “denied forever” làm permission truth

Một sản phẩm có thể lưu “đã giới thiệu tính năng mic cho người dùng” để cải thiện onboarding. Nhưng không nên:
- lưu `hasMicPermission=true` vào DataStore rồi tin nó sau app restart;
- lưu `permanentlyDenied=true` như một chân lý mãi mãi;
- xóa note/draft vì không có quyền mic;
- tự cấp permission bằng cách đổi cờ trong app.

Quyền có thể đổi sau Settings, auto-reset, update OS, enterprise policy hoặc user choice.

## 11. One-time permission và quyền có thể thay đổi khi app đang chạy

### 11.1. “Only this time” là một lựa chọn thực

Từ Android 11, với location, microphone và camera, người dùng có thể thấy lựa chọn **“Only this time”**. Khi app rời phạm vi sử dụng hợp lệ, grant tạm thời có thể bị thu hồi; một số trường hợp process bị hệ điều hành chấm dứt. Không dựa vào việc lần trước callback trả true để sử dụng tài nguyên về sau.

Trong ví dụ:
1. User chọn Ghi âm và cấp “Only this time”.
2. App mở recorder và ghi đoạn âm thanh ngắn.
3. User dừng ghi và rời app.
4. Hệ thống có thể thu hồi grant.
5. Lần sau user nhấn Ghi âm, app **kiểm tra lại**; nếu Denied, xin lại theo luồng đúng.

### 11.2. Auto-reset và app hibernation

Android có cơ chế tự thu hồi các quyền runtime nhạy cảm của ứng dụng **không sử dụng trong thời gian dài** theo OS/target và policy. Vì vậy, ngay cả khi người dùng đã cấp hôm trước, sau một khoảng thời gian app vẫn có thể gặp `PERMISSION_DENIED`.

**Không** lấy “app đã từng ghi âm thành công” làm bằng chứng vĩnh viễn. Đường code chạm API cần check lại khi phù hợp.

### 11.3. Phương pháp kiểm tra sau resume

`LifecycleEventEffect(Lifecycle.Event.ON_RESUME)` trong mục 8 giúp cập nhật trạng thái ở UI sau khi app quay lại. Tuy nhiên:
- Nó không tự xin lại.
- Nó không bảo đảm ngăn một race giữa check và API.
- Nó không thay trách nhiệm **dừng recorder/camera/location updates ở lifecycle thích hợp**.

Đối với tài nguyên chỉ cần khi UI đang tương tác, có thể dùng `LifecycleResumeEffect` với cleanup `onPauseOrDispose` để dừng resource khi app pause/Composable thoát. Chỉ bắt đầu truy cập trong effect **nếu đã grant và người dùng thực sự đang ở chế độ sử dụng**, không dùng effect để tự mở permission dialog.

### 11.4. Khi API ném SecurityException

```kotlin
fun tryStartProtectedFeature(
    context: android.content.Context,
    permission: String,
    startProtectedApi: () -> Unit,
    onUnavailable: () -> Unit
) {
    val granted =
        androidx.core.content.ContextCompat.checkSelfPermission(
            context,
            permission
        ) == android.content.pm.PackageManager.PERMISSION_GRANTED

    if (!granted) {
        onUnavailable()
        return
    }

    try {
        startProtectedApi()
    } catch (denied: SecurityException) {
        // Quyền có thể đổi giữa check và lúc API truy cập.
        onUnavailable()
    }
}
```

**Giới hạn:** `SecurityException` cũng có thể bắt nguồn từ một điều kiện/permission khác của API. Không nuốt mọi exception và tiếp tục. Trong feature thực, cần phân loại lỗi, release tài nguyên đã acquire và ghi log **metadata không nhạy cảm**, không log note/audio/token.

### 11.5. Thiết bị có quyền nhưng không có phần cứng

`RECORD_AUDIO==GRANTED` không có nghĩa input microphone hiện hoạt, và `CAMERA==GRANTED` không chứng minh camera có sẵn. Kiểm tra `PackageManager.hasSystemFeature`/CameraX availability/AudioRecord state theo API tương ứng và cung cấp fallback hợp lý.

## 12. Chọn ảnh và tài liệu: tránh xin quyền rộng

### 12.1. Photo Picker thay cho quyền đọc cả thư viện

Khi user muốn **đính kèm một ảnh vào N01**, dùng `PickVisualMedia`:

```kotlin
package com.example.notes.permissions

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AttachImageButton(
    onImageChosen: (Uri) -> Unit
) {
    val chooseImage = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri != null) {
            onImageChosen(uri)
        }
    }

    Button(
        onClick = {
            chooseImage.launch(
                PickVisualMediaRequest(
                    ActivityResultContracts
                        .PickVisualMedia.ImageOnly
                )
            )
        }
    ) {
        Text("Đính kèm ảnh")
    }
}
```

Với use case này, **không cần** xin `READ_MEDIA_IMAGES` hoặc `READ_EXTERNAL_STORAGE` chỉ để cho người dùng chọn một ảnh.

`PickVisualMedia` có cơ chế fallback tới `ACTION_OPEN_DOCUMENT` khi native picker không có trên thiết bị phù hợp, theo AndroidX Activity. **Không** suy luận mọi URI từ picker đều có quyền truy cập vĩnh viễn; nếu muốn lưu attachment dài hạn, hãy **sao chép nội dung vào app-private storage** và xử lý lỗi/trạng thái URI theo contract. Đối với URI được cấp qua `ACTION_OPEN_DOCUMENT`, có thể có cơ chế `takePersistableUriPermission` khi URI grant cho phép; không gọi bừa trên mọi URI vì không phải mọi provider/picker cấp persistable permissions.

### 12.2. Chọn PDF bằng OpenDocument

```kotlin
@Composable
fun AttachPdfButton(
    onPdfChosen: (android.net.Uri) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) onPdfChosen(uri)
    }

    Button(
        onClick = {
            picker.launch(arrayOf("application/pdf"))
        }
    ) {
        Text("Chọn PDF")
    }
}
```

Đoạn này cần import `androidx.activity.compose.rememberLauncherForActivityResult`, `androidx.activity.result.contract.ActivityResultContracts`, `androidx.compose.runtime.Composable` và Material3 `Button/Text` như mục 12.1.

### 12.3. Xin quyền media khi nào mới hợp lý?

Nếu app thiết kế **thư viện ảnh nội bộ với tính năng duyệt/sắp xếp cả thư viện device** và thật sự phải dùng `MediaStore` trên nhiều file ngoài phạm vi user chọn, có thể cần quyền media theo OS:
- Android 13+: `READ_MEDIA_IMAGES` hoặc `READ_MEDIA_VIDEO` theo media cần thiết.
- Android 14+ khi target 34+ và xử lý selected photos: xét `READ_MEDIA_VISUAL_USER_SELECTED` cùng flow đầy đủ/partial và reselection.
- Android 12L và thấp hơn: quyền storage cũ tùy target và trường hợp, cân nhắc `android:maxSdkVersion`.
- Android 14+ **partial access** không có nghĩa đọc được mọi ảnh; không dùng kết quả của một key permission để suy ra toàn bộ thư viện đã được mở.

**Đối với sổ tay chỉ “đính kèm một ảnh”**, Photo Picker là cách mặc định tốt hơn: ít quyền, lựa chọn cụ thể, rủi ro riêng tư nhỏ hơn.

## 13. Xin quyền vị trí khi người dùng chọn “Gắn vị trí”

### 13.1. Trước tiên xác định có cần tọa độ chính xác không

Một ghi chú “Học Kotlin ở quán cà phê gần đây” có thể chỉ cần **khu vực gần đúng**, không nhất thiết GPS chính xác đến vài mét. Trên Android 12+, người dùng có quyền chọn **Approximate** ngay cả khi app xin quyền chính xác.

Thiết kế theo hai mức:

| Người dùng muốn | Quyền xin | Nếu được grant mức thấp hơn |
| --- | --- | --- |
| “Gắn khu vực” vào note | `ACCESS_COARSE_LOCATION` | Dùng vị trí gần đúng; không yêu cầu FINE |
| “Gắn tọa độ chính xác” vì tính năng thật sự cần | `ACCESS_COARSE_LOCATION` + `ACCESS_FINE_LOCATION` | Chấp nhận COARSE nếu nghiệp vụ có fallback; hoặc giải thích không thể cung cấp độ chính xác yêu cầu |
| “Theo dõi vị trí liên tục ở nền” | Ngoài phạm vi bài cơ bản; cần background location/FGS policy riêng | Không tự nâng quyền từ foreground |
| Nhập địa điểm bằng chữ | **Không cần location permission** | Hoạt động ngay cả khi user Denied |

**Quan trọng trên Android 12+:** Khi cần `ACCESS_FINE_LOCATION`, yêu cầu **cùng lúc với `ACCESS_COARSE_LOCATION`** trong một runtime request; chỉ xin FINE một mình có thể bị hệ thống bỏ qua ở một số bản Android 12.

### 13.2. Kiểm tra grant hiện có

```kotlin
package com.example.notes.permissions

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

enum class LocationAccess {
    NONE,
    APPROXIMATE,
    PRECISE
}

fun determineLocationAccess(
    hasFine: Boolean,
    hasCoarse: Boolean
): LocationAccess = when {
    hasFine -> LocationAccess.PRECISE
    hasCoarse -> LocationAccess.APPROXIMATE
    else -> LocationAccess.NONE
}

fun readLocationAccess(context: Context): LocationAccess {
    val fine = ContextCompat.checkSelfPermission(
        context, Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    val coarse = ContextCompat.checkSelfPermission(
        context, Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    return determineLocationAccess(
        hasFine = fine,
        hasCoarse = coarse
    )
}
```

Đoạn helper phân loại trạng thái **đang được cấp**, không trực tiếp đo độ chính xác của từng bản ghi `Location`. Ngay cả khi có FINE, GPS có thể chậm hoặc dữ liệu location hiện tại không đủ chính xác. Tầng location repository vẫn phải kiểm tra accuracy/age của kết quả theo nhu cầu nghiệp vụ.

### 13.3. RequestMultiplePermissions cho tọa độ chính xác

Đây là composable **trình diễn việc request** khi user nhấn nút. Trước khi tích hợp vào app thật, bổ sung rationale tương ứng với mục 9 nếu hệ thống yêu cầu.

```kotlin
package com.example.notes.permissions

import android.Manifest
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

@Composable
fun AttachPreciseLocationButton(
    onLocationReady: (LocationAccess) -> Unit
) {
    val context = LocalContext.current

    val requestLocation =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestMultiplePermissions()
        ) { _ ->
            // Đừng suy từ một phần tử map rằng FINE đã grant.
            // Đọc lại trạng thái thật cả COARSE và FINE.
            onLocationReady(readLocationAccess(context))
        }

    Button(
        onClick = {
            val current = readLocationAccess(context)
            if (current == LocationAccess.PRECISE) {
                onLocationReady(current)
            } else {
                // Chỉ chạy do user vừa chọn "Tọa độ chính xác".
                requestLocation.launch(
                    arrayOf(
                        Manifest.permission.ACCESS_COARSE_LOCATION,
                        Manifest.permission.ACCESS_FINE_LOCATION
                    )
                )
            }
        }
    ) {
        Text("Gắn tọa độ chính xác")
    }
}
```

**Luồng của app thực:** Nếu chỉ được `APPROXIMATE`, UI phải hỏi liệu người dùng muốn gắn khu vực thay thế hay không, không chạy một API giả định bắt buộc FINE. Nếu `NONE`, cho nhập địa điểm bằng chữ. Hàm `onLocationReady` **không phải** callback đã lấy được vị trí; nó chỉ cho biết mức quyền hiện tại để bước sau chọn Location API phù hợp.

### 13.4. Nút riêng cho gần đúng

Đối với “Gắn khu vực” mặc định, request đúng một quyền:

```kotlin
@Composable
fun AttachApproximateLocationButton(
    onApproved: () -> Unit,
    onDeclined: () -> Unit
) {
    val context = androidx.compose.ui.platform.LocalContext.current

    val launcher =
        androidx.activity.compose.rememberLauncherForActivityResult(
            androidx.activity.result.contract
                .ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (
                granted &&
                readLocationAccess(context) != LocationAccess.NONE
            ) {
                onApproved()
            } else {
                onDeclined()
            }
        }

    androidx.compose.material3.Button(
        onClick = {
            if (readLocationAccess(context) != LocationAccess.NONE) {
                onApproved()
            } else {
                launcher.launch(
                    android.Manifest.permission.ACCESS_COARSE_LOCATION
                )
            }
        }
    ) {
        androidx.compose.material3.Text("Gắn khu vực")
    }
}
```

**Giới hạn:** Mẫu tách biệt này không lặp lại toàn bộ UI rationale/Settings đã có ở mục 8–10. Trong sản phẩm thật, dùng chung policy request/deny và đảm bảo không có hai permission dialogs chạy đồng thời. Nếu người dùng đã cấp FINE thì cũng có thể dùng cho thao tác chỉ cần coarse, nhưng **đừng âm thầm chuyển việc thu thập từ vùng gần đúng sang tọa độ chính xác** khi không cần.

### 13.5. Foreground và background location là hai nhu cầu khác nhau

Trên Android 10+, `ACCESS_BACKGROUND_LOCATION` là một permission riêng cho use case thực sự cần truy cập vị trí khi app nền. Với app target Android 11+, xin foreground và background location **trong cùng một request** sẽ bị hệ thống bỏ qua/không grant theo hướng dẫn.

Luồng đúng khi có use case thực sự:
1. User mở tính năng cần vị trí foreground → xin foreground location.
2. User sử dụng/hiểu tính năng.
3. **Chỉ khi user sau đó bật một tính năng chạy nền riêng**, giải thích rõ và dẫn qua luồng background location phù hợp với OS/target.
4. Nếu user từ chối background, foreground feature vẫn hoạt động.
5. Trước khi triển khai, kiểm tra các yêu cầu Google Play liên quan background location vì đây là quyền nhạy cảm bị giới hạn mạnh.

**Trong ví dụ sổ tay, không cần background location** chỉ để gắn địa điểm khi người dùng đang soạn. Đừng đưa `ACCESS_BACKGROUND_LOCATION` vào manifest vì “WorkManager có thể chạy khi app nền”.

### 13.6. Privacy và dữ liệu location

Dù OS đã grant vị trí:
- chỉ lấy khi user bấm Gắn vị trí;
- chỉ dùng độ chính xác thực sự cần;
- nếu lưu vào Room, giải thích nơi dữ liệu được sync, ai xem được và retention;
- khi user xóa location khỏi note, đảm bảo outbox/server cùng xử lý theo contract;
- không log raw lat/long nếu không cần;
- nếu user đổi account trong khi location request đang chờ, kiểm tra lại note owner trước khi lưu.

## 14. Thông báo Android 13+: xin khi user bật nhắc học

### 14.1. POST_NOTIFICATIONS là runtime permission trên Android 13+

Từ Android 13 (API 33), `android.permission.POST_NOTIFICATIONS` áp dụng cho **non-exempt notifications**. Một app target 33+ có thể chọn thời điểm xin khi người dùng bật chức năng nhắc học; với target 32 trở xuống trên Android 13, thời điểm hệ thống hiển thị prompt có thể bị ràng buộc với việc tạo notification channel/Activity start thay vì app hoàn toàn chủ động.

Trước khi viết code:
- Manifest chỉ khai báo `POST_NOTIFICATIONS` khi app có notification cần nó.
- Thiết kế onboarding nhắc học: người dùng đọc tác dụng, chọn **Bật nhắc học**.
- Nếu user từ chối, vẫn xem/soạn/sync note trong app; tính năng notification outside app có thể không hoạt động.
- Trên Android 12 trở xuống, **không** xin `POST_NOTIFICATIONS` bằng runtime dialog vì permission này là cơ chế của Android 13+.
- Để hiển thị notification thật, vẫn phải tạo channel theo Android 8+ và tôn trọng notification settings.

### 14.2. Nút kích hoạt nhắc học trong Compose

```kotlin
package com.example.notes.permissions

import android.Manifest
import android.os.Build
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat
import androidx.core.app.NotificationManagerCompat

@Composable
fun EnableRemindersButton(
    onEnabled: () -> Unit,
    onUnavailable: () -> Unit
) {
    val context = LocalContext.current

    val requestNotificationPermission =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (
                granted &&
                NotificationManagerCompat
                    .from(context)
                    .areNotificationsEnabled()
            ) {
                onEnabled()
            } else {
                onUnavailable()
            }
        }

    Button(
        onClick = {
            val canPost = NotificationManagerCompat
                .from(context)
                .areNotificationsEnabled()

            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
                // Không có POST_NOTIFICATIONS runtime prompt.
                if (canPost) onEnabled() else onUnavailable()
            } else {
                val granted =
                    ContextCompat.checkSelfPermission(
                        context,
                        Manifest.permission.POST_NOTIFICATIONS
                    ) == PackageManager.PERMISSION_GRANTED

                if (granted && canPost) {
                    onEnabled()
                } else if (!granted) {
                    // User chủ động nhấn "Bật lời nhắc".
                    requestNotificationPermission.launch(
                        Manifest.permission.POST_NOTIFICATIONS
                    )
                } else {
                    // App/channel notifications có thể bị chặn
                    // trong settings; cần hướng dẫn riêng.
                    onUnavailable()
                }
            }
        }
    ) {
        Text("Bật nhắc học")
    }
}
```

**Giới hạn của mẫu:**
- Đây là nút yêu cầu quyền, không phải toàn bộ flow rationale/Settings. Nếu hệ thống cần rationale, hiển thị UI giải thích như mục 8 trước khi launcher.
- `NotificationManagerCompat.areNotificationsEnabled()` là kiểm tra khả năng notification app-level; channel cụ thể vẫn có thể bị tắt, nên ứng dụng phát hành phải kiểm tra và hướng dẫn trong Settings nếu tính năng phụ thuộc channel.
- Trên API 33+, nếu người dùng nhiều lần từ chối hoặc dialog không còn hiển thị, không tạo vòng lặp request; đề xuất Settings phù hợp.
- Callback `onEnabled` nên lưu **tùy chọn user bật lời nhắc** và cấu hình lịch nhắc; không nhầm “runtime grant” với “người dùng đã chọn bật mọi kiểu notification”.
- App có thể cần điều phối chính xác notification settings khi user thay đổi quyền bên ngoài app.

### 14.3. Foreground service không đồng nhất với permission thông báo

Android 13+ **không đòi app phải được grant `POST_NOTIFICATIONS` mới được start một foreground service hợp lệ**, nhưng foreground service vẫn phải cung cấp notification theo quy tắc FGS. Khi user từ chối `POST_NOTIFICATIONS`, hiển thị notification của FGS có những quy tắc riêng, ví dụ xuất hiện trong Task Manager thay vì notification drawer.

Không “giải quyết” bằng cách xin `POST_NOTIFICATIONS` ngay khi app startup vì ứng dụng có WorkManager; hãy tách tính năng nhắc học tùy chọn khỏi điều kiện foreground service hợp lệ.

## 15. Camera, microphone và quản lý tài nguyên sau grant

### 15.1. Dùng camera trực tiếp và system camera intent là hai trường hợp khác

**CameraX preview trong app:**
- Cần `CAMERA` dangerous permission khi app thực sự mở camera trực tiếp.
- Chỉ xin khi user nhấn “Mở camera”.
- Trước khi bind preview, recheck grant/feature availability.
- Release/unbind camera use cases khi màn hình bị đóng hoặc lifecycle không còn active.

**Chụp bằng ứng dụng camera hệ thống:**
- Dùng system camera intent hoặc `ActivityResultContracts.TakePicture`/`TakePicturePreview` theo UX.
- Thường **không** cần app tự xin `CAMERA` chỉ vì gọi camera app bên ngoài.
- Lưu ý Android documentation: nếu app **đã khai báo** `CAMERA` nhưng quyền chưa grant, một số lời gọi `ACTION_IMAGE_CAPTURE` có thể ném `SecurityException`. Tránh khai báo camera khi không tự truy cập camera, và kiểm thử contract/system camera intent trên các OS mục tiêu.
- Với ảnh kích thước đầy đủ, cần tạo output URI hợp lệ theo API (FileProvider/MediaStore), không dựa vào thumbnail nhỏ từ preview contract nếu cần chất lượng gốc.

### 15.2. Microphone chỉ dùng khi có phiên ghi âm thật

`RECORD_AUDIO` được grant không có nghĩa app được ghi âm bất kể lúc nào. Khi người dùng đóng màn ghi âm:
- Dừng capture.
- Release recorder/AudioRecord theo API.
- Không để Service hoặc callback tiếp tục ghi ngoài ý định.
- Cân nhắc hiển thị trạng thái rõ “Đang ghi âm”.
- Phân biệt **đoạn ghi đã hoàn tất** với file tạm bị lỗi; lưu file và liên kết Room bằng transaction/quy trình đúng.

Nếu cần ghi âm kéo dài khi app ra background, đó là **bài toán riêng về foreground service microphone, permission while-in-use và background-start restrictions**. Đừng sửa bằng cách khởi động một foreground service bất chấp khi user đã rời app.

### 15.3. Ví dụ Android lifecycle cho tài nguyên chỉ dùng khi tương tác

`LifecycleResumeEffect` có thể dùng cho **một tài nguyên đã được user kích hoạt**:

```kotlin
interface ActiveCameraPreview {
    fun startPreview()
    fun stopPreview()
}

@Composable
fun ActiveCameraSurface(
    preview: ActiveCameraPreview,
    cameraPermissionGranted: Boolean,
    userOpenedCamera: Boolean
) {
    if (cameraPermissionGranted && userOpenedCamera) {
        androidx.lifecycle.compose.LifecycleResumeEffect(preview) {
            preview.startPreview()

            onPauseOrDispose {
                preview.stopPreview()
            }
        }

        // TODO: phần AndroidView/PreviewView hoặc Compose UI
        // của camera đã được kiểm soát bởi caller.
    } else {
        androidx.compose.material3.Text(
            "Mở camera khi bạn muốn chụp ảnh."
        )
    }
}
```

**Giới hạn:** `ActiveCameraPreview` là interface minh họa cho controller CameraX, không phải implementation trực tiếp CameraX. Trong app thật, kiểm tra permission sát trước `startPreview`, xử lý `SecurityException`, tắt camera khi OS thu hồi quyền giữa phiên và quản lý actual CameraX lifecycle binding. UI chỉ render `ActiveCameraSurface` sau thao tác mở camera của user; nếu không, một lần grant cũ không tự mở preview khi vào màn ghi chú.

### 15.4. Dừng khi user/OS thu hồi quyền

Nếu đang dùng micro/camera/location mà user thu hồi quyền qua Settings/one-time grant:
- Một số đường OS có thể kill process.
- Nếu process còn sống, API có thể dừng, trả lỗi hoặc ném exception.
- App không được spin retry liên tục hay tự launch permission dialog từ Worker.
- Release resources phù hợp khi lifecycle pause/stop hoặc error.
- Giữ bản ghi text/draft trong Room an toàn; mất quyền mic không được làm mất note.

## 16. Kiến trúc Compose → ViewModel → Repository: quyền không thuộc dữ liệu note

### 16.1. Trách nhiệm các lớp

```text
User nhấn "Ghi âm"
        |
        v
Compose screen / Activity Result launcher
  - Check permission
  - Show rationale / Request dialog
  - Handle grant or denied
        |
        v (chỉ khi user còn muốn và grant hợp lệ)
ViewModel xử lý feature intent
  - Xác minh noteId/account/session còn đúng
  - Chuyển event "OpenRecorder" đến UI/navigation
        |
        v
Recorder/Device API adapter
  - Check permission + hardware availability lúc thực dùng
  - Acquire resource, handle failure/cancellation
  - Release khi stop/lifecycle end
        |
        v
Repository/Room
  - Lưu attachment/metadata dưới accountId/noteId
  - Tạo outbox khi user lưu note
        |
        v
WorkManager sync
  - Đọc outbox bền vững, không mở runtime permission dialog
  - Dùng token đúng account và network constraints
```

**Không đưa `ActivityResultLauncher` vào ViewModel hoặc Repository** chỉ để có thể “request từ mọi nơi”. Dialog runtime cần UI/Activity foreground với lifecycle hợp lệ; tầng data nên nhận **kết quả yêu cầu chức năng**, tự kiểm tra prerequisites của API thực tế và trả lỗi có thể xử lý.

### 16.2. Permission grant không phải trạng thái cần lưu lâu trong Room

Sai:

```kotlin
// SAI: từng cấp quyền một lần không đồng nghĩa hôm nay vẫn có.
dataStore.updateData {
    it.copy(microphoneGranted = true)
}
```

Có thể lưu:
- `hasShownMicEducation`: đã giải thích tính năng;
- `remindersEnabledByUser`: người dùng muốn nhận lời nhắc;
- `preferredLocationAccuracy`: lựa chọn riêng trong app nếu cần;
- `lastOpenedFeature`: metadata UX khi đã được phép lưu.

Không dùng những giá trị này thay cho `checkSelfPermission`.

### 16.3. Cách xử lý bản nháp khi permission Denied

Tình huống: User đang sửa A/N01, có draft “Ôn tập Kotlin”; nhấn Ghi âm và Denied.

Kết quả phải là:
- Draft text vẫn giữ trong editor/Room theo chính sách autosave.
- Không thêm attachment audio “giả đã ghi” vào note.
- Không tạo outbox operation dành cho audio chưa tồn tại.
- UI có thể cho người dùng đính kèm ảnh/PDF hoặc tiếp tục viết chữ.
- Khi user thử lại sau khi grant, recorder phải gắn vào **đúng note A/N01**; nếu user đổi sang B/N01, callback cũ không được ghi file của A vào note B.

### 16.4. WorkManager không phải nơi xin quyền trực tiếp

Worker có thể chạy khi UI không hiển thị. Đừng gọi từ `doWork()` một `ActivityResultLauncher.launch`, mở Activity ngầm hoặc tự start một dialog permission để thử dùng microphone/camera/location.

Nếu một tác vụ nền cần một quyền chưa có:
- không cố truy cập API;
- giữ dữ liệu cần xử lý ở trạng thái bền vững;
- ghi một trạng thái cần user action theo policy;
- khi người dùng **tự mở đúng tính năng**, giải thích và xin quyền;
- sau đó schedule lại công việc đủ điều kiện nếu phù hợp với API và OS restrictions.

**Đối với đồng bộ text notes qua WorkManager, không có lý do dùng `RECORD_AUDIO`/`CAMERA`/`ACCESS_FINE_LOCATION`.** Đừng trộn session background với quyền ngoại vi không liên quan.

## 17. Privacy và permission inventory

### 17.1. Một permission có ba khía cạnh

Khi thêm `RECORD_AUDIO`:
1. **Android permission:** App được OS cho phép hoặc từ chối.
2. **UX consent:** Người dùng hiểu app làm gì và chủ động bắt đầu ghi âm.
3. **Data governance:** Audio file được lưu ở đâu, sync lên backend nào, có được dùng cho analytics không, retention/xóa ra sao.

Grant runtime **không** thay privacy notice hoặc quyền kiểm soát dữ liệu theo yêu cầu sản phẩm/luật áp dụng. Ngược lại, một chính sách privacy tốt cũng không thay việc OS đòi grant.

### 17.2. Bảng permission inventory của sổ tay

| Quyền/cơ chế | Feature owner | Khi truy cập | Data liên quan | Fallback | Test |
| --- | --- | --- | --- | --- | --- |
| `RECORD_AUDIO` | Voice memo | User nhấn Ghi âm | Âm thanh + file attachment | Note text | Deny/one-time/Settings |
| Photo Picker URI | Attach image | User chọn ảnh | Một URI/file | Bỏ qua ảnh | Cancel/URI hết hiệu lực |
| `ACCESS_COARSE_LOCATION` | Attach area | User nhấn Gắn khu vực | Khu vực/toạ độ | Nhập chữ | Approx/Denied |
| `ACCESS_FINE_LOCATION` | Precise coordinates optional | Chỉ khi user chọn precise | Tọa độ chính xác | Coarse/manual | Approx vs precise |
| `POST_NOTIFICATIONS` | Study reminders | User bật nhắc học | Lịch nhắc/notification text | In-app reminder | API 32/33+ |
| `INTERNET` | Sync | Khi có pending operations | Note content theo API contract | Offline local | Mất mạng/retry |

Mỗi thay đổi chức năng cần cập nhật bảng: thêm scan document bằng camera trực tiếp là lý do mới cho `CAMERA`; thêm system camera intent không tự yêu cầu quyền đó.

### 17.3. Nguyên tắc tối thiểu hóa và disclosure

- Không xin tất cả quyền trong onboarding.
- Không “bật lại” tính năng đã Denied ở background.
- Không dùng notification để gây áp lực cấp quyền khác.
- Không coi grant camera đồng nghĩa phép lưu hình lên server nếu người dùng chỉ muốn scan local.
- Không thu thập vị trí chính xác cho tính năng chỉ cần tên khu vực.
- Không đưa raw audio/location/attachment vào logcat, crash reports hoặc WorkManager Data.
- Kiểm tra Data safety của Google Play theo dữ liệu **thực sự thu thập/chia sẻ** ở app và SDK, không chỉ theo permission manifest.
- Khi user dừng/xóa note, bảo đảm lifecycle storage/outbox/server theo contract.


## 18. Unit test: tách quyết định xin quyền khỏi giao diện

### 18.1. Một state machine thuần Kotlin

Để kiểm thử mà không phải điều khiển dialog hệ thống trong mọi ca, hãy tách **quyết định bước tiếp theo** thành một hàm thuần:

```kotlin
package com.example.notes.permissions

enum class PermissionNextStep {
    OPEN_FEATURE,
    SHOW_RATIONALE,
    REQUEST_SYSTEM_DIALOG,
    OFFER_SETTINGS_HELP
}

/**
 * Đây là logic UX, không phải implementation Android permission.
 * hasRequestedHere chỉ phục vụ UI trong phiên; không phải
 * bằng chứng hệ điều hành đã permanently denied.
 */
fun nextPermissionStep(
    isGranted: Boolean,
    shouldShowRationale: Boolean,
    hasRequestedHere: Boolean
): PermissionNextStep = when {
    isGranted -> PermissionNextStep.OPEN_FEATURE
    shouldShowRationale -> PermissionNextStep.SHOW_RATIONALE
    hasRequestedHere -> PermissionNextStep.OFFER_SETTINGS_HELP
    else -> PermissionNextStep.REQUEST_SYSTEM_DIALOG
}
```

Caller truyền:
- `isGranted` từ `ContextCompat.checkSelfPermission` tại thời điểm user nhấn tính năng;
- `shouldShowRationale` từ `ActivityCompat.shouldShowRequestPermissionRationale`;
- `hasRequestedHere` từ trạng thái UI, **không** từ dữ liệu hệ thống được lưu vĩnh viễn.

### 18.2. JUnit test

Tạo `src/test/java/com/example/notes/permissions/PermissionDecisionTest.kt`:

```kotlin
package com.example.notes.permissions

import org.junit.Assert.assertEquals
import org.junit.Test

class PermissionDecisionTest {

    @Test
    fun firstTimeRequestsSystemDialog() {
        assertEquals(
            PermissionNextStep.REQUEST_SYSTEM_DIALOG,
            nextPermissionStep(
                isGranted = false,
                shouldShowRationale = false,
                hasRequestedHere = false
            )
        )
    }

    @Test
    fun deniedWithRationaleExplainsBeforeRequest() {
        assertEquals(
            PermissionNextStep.SHOW_RATIONALE,
            nextPermissionStep(
                isGranted = false,
                shouldShowRationale = true,
                hasRequestedHere = true
            )
        )
    }

    @Test
    fun noDialogAfterUiAttemptOffersOptionalSettings() {
        assertEquals(
            PermissionNextStep.OFFER_SETTINGS_HELP,
            nextPermissionStep(
                isGranted = false,
                shouldShowRationale = false,
                hasRequestedHere = true
            )
        )
    }

    @Test
    fun grantedAlwaysEnablesTheFeaturePath() {
        for (rationale in listOf(false, true)) {
            for (asked in listOf(false, true)) {
                assertEquals(
                    PermissionNextStep.OPEN_FEATURE,
                    nextPermissionStep(
                        isGranted = true,
                        shouldShowRationale = rationale,
                        hasRequestedHere = asked
                    )
                )
            }
        }
    }
}
```

Đây là test logic, **không** chứng minh Android đã hiển thị system dialog. Test thật cần instrumentation và các state permission của OS.

### 18.3. Test vị trí gần đúng/chính xác

```kotlin
package com.example.notes.permissions

import org.junit.Assert.assertEquals
import org.junit.Test

class LocationAccessTest {
    @Test
    fun noGrantMeansNone() {
        assertEquals(
            LocationAccess.NONE,
            determineLocationAccess(false, false)
        )
    }

    @Test
    fun coarseOnlyIsApproximate() {
        assertEquals(
            LocationAccess.APPROXIMATE,
            determineLocationAccess(false, true)
        )
    }

    @Test
    fun fineIsPrecise() {
        assertEquals(
            LocationAccess.PRECISE,
            determineLocationAccess(true, true)
        )
    }
}
```

Tình huống đặc biệt quan trọng: Android 12+ cho phép user chọn Approximate dù app xin cả coarse và fine; **`hasCoarse=true, hasFine=false`** phải được xử lý như approximate, không như grant precise.

### 18.4. Thiết kế testable UI

Muốn test Compose mà không gọi dialog OS thật, có thể tạo một `PermissionGateway` abstraction trả state và callback fake. Sau đó assert:
1. Render màn hình, chưa có tap → số lần launch = 0.
2. Recompose do đổi state/theme → số lần launch vẫn = 0.
3. Tap Ghi âm → launch 1 lần nếu chưa có quyền.
4. Fake Denied → số lần launch không tự tăng.
5. Tap Để sau trên rationale → không gọi launcher.
6. Tap Tiếp tục do user chủ động → launcher được gọi đúng 1 lần.
7. Fake grant → chỉ mở recorder khi feature intent/screen còn hợp lệ.

**Không** dùng mutable Boolean fake trong production như một cơ chế cấp quyền. Fake chỉ là test double; implementation thật đọc permission từ OS.

## 19. Instrumentation: kiểm tra permission dialog thực tế

### 19.1. Tách UI test và Android integration test

- **Compose UI test:** Kiểm tra label, rationale, nút Hủy/Tiếp tục và fallback bằng injected fake.
- **Instrumentation/UI Automator:** Điều khiển system permission dialog, grant/deny/Settings/revoke với emulator hoặc thiết bị test.
- **Feature integration test:** Kiểm tra recorder/camera/location API chỉ chạy khi quyền hợp lệ, resource được release khi lỗi.

System permission dialog **không thuộc Compose semantics tree của ứng dụng**. Không giả rằng `composeTestRule.onNodeWithText("Allow")` sẽ tìm được mọi nút quyền ở lớp OS; dùng UI Automator hoặc công cụ phù hợp và xử lý khác biệt ngôn ngữ/OEM.

### 19.2. Ma trận hệ điều hành

| OS | Điều cần test |
| --- | --- |
| Android 6 / API 23 | Dangerous runtime permission cơ bản |
| Android 11 / API 30 | “Only this time” và auto-reset |
| Android 12 / API 31–32 | Approximate vs precise location |
| Android 13 / API 33 | `POST_NOTIFICATIONS` |
| Android 14 / API 34 | Selected Photos Access, media partial |
| Android 15 / API 35 | Runtime grant, background/while-in-use restrictions |
| Android 16 / API 36 | OS permission behavior theo target của ứng dụng |
| Thiết bị OEM khác | Dialog/Settings/lifecycle khác emulator |

Bảng mang tính định hướng: nếu app `minSdk` cao hơn, không cần chạy trên OS thấp hơn minSdk; các permission thực tế còn phụ thuộc `targetSdkVersion`.

### 19.3. Ca kiểm thử cụ thể

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| PR01 | Fresh install → vào màn note | **Không** có permission prompt |
| PR02 | User bấm Ghi âm, chưa cấp mic | Dialog `RECORD_AUDIO` xuất hiện khi hợp lệ |
| PR03 | User Deny mic | Note text/Room/WorkManager vẫn hoạt động |
| PR04 | User lại bấm Ghi âm sau Deny | Rationale nếu OS gợi ý, có nút Cancel |
| PR05 | Dialog không còn hiện do deny/policy | Không request loop; tùy chọn Settings |
| PR06 | User hủy rationale | Không gọi system dialog |
| PR07 | User grant mic | Kiểm tra lại rồi mới mở recorder |
| PR08 | User chọn “Only this time” | Dùng lại sau phiên phải recheck |
| PR09 | User thu hồi mic từ Settings | App resume nhận trạng thái Denied |
| PR10 | App bị auto-reset permission | Không crash; request lại khi cần |
| PR11 | Nhấn Đính kèm ảnh | Photo Picker, không đọc toàn library |
| PR12 | User hủy Photo Picker | Không tạo attachment rỗng |
| PR13 | URI ảnh không còn hợp lệ sau restart | Xử lý lỗi và có copy/persist policy |
| PR14 | Chỉ cấp coarse | Gắn khu vực, không giả tọa độ precise |
| PR15 | Xin coarse+fine, user chọn approximate | Không gọi API giả định FINE đã grant |
| PR16 | User cần background location | Không request foreground+background cùng lần |
| PR17 | Android 13+, mở note lần đầu | Không tự xin notification |
| PR18 | Android 13+, user bật nhắc học | `POST_NOTIFICATIONS` đúng ngữ cảnh |
| PR19 | User Deny notification | Không chặn đồng bộ text |
| PR20 | Xoay Activity trong lúc dialog hiện | Không sinh duplicate permission request |
| PR21 | Chuyển A/N01 sang B/N01 trước callback | Không gắn recording vào sai owner |
| PR22 | Mic/camera không tồn tại hoặc đang bị tắt | Fallback, không spam prompt |
| PR23 | WorkManager sync text notes | Không cần/cố xin mic/camera |
| PR24 | System camera intent không khai báo CAMERA | Hoạt động theo contract thiết bị |
| PR25 | Permission bị enterprise policy chặn | Không loop, giải thích giới hạn |

**Các test độc lập** trừ khi mô tả rõ chuỗi (PR04 sau Deny, PR09 sau grant). Không dùng trạng thái grant tồn dư của ca trước để suy ra fresh install.

### 19.4. ADB trên thiết bị/emulator thử nghiệm

Ví dụ package giả định `com.example.notes`:

```bash
# Xem permission state/flags trên thiết bị thử nghiệm:
adb shell dumpsys package com.example.notes

# Thu hồi mic nếu đã grant:
adb shell pm revoke com.example.notes android.permission.RECORD_AUDIO

# Reset các cờ user-set / user-fixed để test first request:
adb shell pm clear-permission-flags com.example.notes android.permission.RECORD_AUDIO user-set user-fixed
```

Chỉ chạy trong môi trường test có kiểm soát. Các lệnh có thể trả lỗi nếu package, permission, Android version hoặc trạng thái grant không phù hợp. Với end-to-end system dialog, đừng `pm grant` để thay thế hành vi người dùng trên UI: test chỉ xác nhận logic khi đã grant, không xác nhận request UX. Có thể dùng emulator snapshot hoặc install sạch để reset trạng thái.

### 19.5. Test luồng thu hồi quyền

```text
1. Fresh install, vào note A/N01 -> không có prompt.
2. Nhấn Ghi âm -> request mic theo ngữ cảnh.
3. Chọn "Only this time" -> callback grant.
4. Mở recorder, kiểm tra resource thực sự hoạt động.
5. Dừng recorder và rời app.
6. Thu hồi/đợi hệ thống kết thúc grant tạm theo OS.
7. Quay lại màn note -> app đọc permission mới.
8. Nhấn Ghi âm lần nữa -> nếu Denied, request hợp lệ.
9. Không crash, không mất draft, không ghi âm ngầm.
```

Nếu OS kill process khi revoke, test kiểm tra **Room state và UI khôi phục sau mở lại**, không trông chờ cùng một Activity object.

### 19.6. Accessibility và đa ngôn ngữ

- Nút ghi rõ “Ghi âm”/“Gắn vị trí”, không ghi “Cấp phép” mơ hồ.
- Rationale có nội dung ngắn, rõ, nút hủy dễ bấm bằng TalkBack.
- Font scale lớn không che nút Cancel.
- Không dùng màu sắc làm tín hiệu duy nhất của granted/denied.
- Không hardcode text nút dialog hệ thống tiếng Anh trong test chạy trên máy tiếng Việt/OEM khác.
- Test cả trường hợp user không có phần cứng hoặc settings đã tắt toàn bộ camera/mic.

## 20. Chẩn đoán lỗi phổ biến

| Dấu hiệu | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Mở app hiện nhiều dialog quyền | Xin trong onCreate/onboarding | Chỉ xin từ event mở tính năng |
| Dialog mở lại sau Deny | `launch()` từ composition/side effect | Chỉ launch từ user event, không loop |
| Hủy rationale nhưng vẫn thấy dialog OS | Dismiss tự gọi launcher | Hủy chỉ đóng rationale |
| Manifest có RECORD_AUDIO nhưng recorder báo lỗi | Chưa grant runtime, hardware/privacy toggle | Check grant và API availability |
| UI vẫn báo đã grant sau Settings revoke | Dùng boolean cached | CheckSelfPermission khi resume |
| `shouldShowRationale=false` lần đầu | Hiểu nhầm là denied vĩnh viễn | False mơ hồ; lưu UX attempt riêng |
| User đã Deny nhiều lần vẫn bị prompt | Không có Settings/fallback | Hướng dẫn tùy chọn, không ép |
| Không cho xem ghi chú khi Deny mic | Permission wall | Giữ core text features |
| Camera intent bị SecurityException | App khai báo CAMERA dù chỉ system capture | Chọn system intent đúng, bỏ quyền không cần |
| Đính kèm một ảnh mà xin toàn thư viện | Không dùng Photo Picker | `PickVisualMedia` |
| URI ảnh hỏng sau process restart | Tin URI persist mặc định | Copy file private hoặc takePersistable nếu contract hỗ trợ |
| FINE không có dialog trên Android 12 | Xin FINE một mình | Request FINE + COARSE cùng operation |
| User chọn approximate nhưng app dùng precise | Đọc sai grant map | Kiểm tra từng quyền thật |
| Foreground+background location bị Denied | Xin cùng lúc trên Android 11+ | Foreground trước, background sau |
| Android 13 notification không đến | Chưa POST_NOTIFICATIONS hoặc channel bị tắt | Xin khi user bật nhắc học, check channel |
| Worker cố xin mic khi app đang nền | Đặt UI permission flow ở lớp data | Worker chỉ xử lý việc đủ quyền, chờ user action |
| Grant callback đến khi đã đổi note | Không kiểm tra feature/session owner | So lại noteId/account/generation |
| Có grant nhưng camera/mic không mở | Phần cứng busy/disabled | Handle API errors và release |
| Bản nháp mất sau khi user Deny | Buộc editor lifecycle phụ thuộc permission | Giữ draft trong UI/Room riêng |
| Test pass khi đã pm grant | Không kiểm tra request dialog | Tách grant tests với Deny/permission UI tests |

### 20.1. Quy trình debug

1. Tính năng thật sự cần quyền gì? Có API ít quyền hơn?
2. Manifest khai báo đúng loại quyền và không dư không?
3. OS/target SDK của thiết bị test?
4. Request chạy từ user event hay lifecycle auto?
5. `checkSelfPermission` đang là gì?
6. `shouldShowRationale` có đúng lúc không, và code có diễn giải quá mức?
7. Callback có chạy/điều hướng tới note cũ không?
8. API thiết bị sau grant có ném `SecurityException` hoặc lỗi hardware?
9. Khi Denied, core note text còn dùng được không?
10. Sau Settings/one-time revoke có recheck không?
11. Dữ liệu location/audio có bị đưa vào log/WorkManager Data không?
12. Đã thử fresh install và clean state chưa?

### 20.2. Bỏ quyền khi chức năng không còn tồn tại

Nếu bản phát hành mới đã loại tính năng ghi âm:
- Bỏ `RECORD_AUDIO` khỏi manifest khi không còn đường code sử dụng.
- Gỡ code truy cập microphone và test regression.
- Cập nhật inventory, privacy notices và Data safety theo hành vi thật.
- Android 13+ hỗ trợ API thu hồi runtime permissions không còn dùng (`revokeSelfPermissionsOnKill` theo contract), nhưng nó có thể dẫn tới process kill khi OS áp dụng; đừng gọi bừa lúc user đang sửa draft chưa lưu.

**Quyền không cần thiết cũng là một chi phí kỹ thuật và quyền riêng tư.** Đừng khai báo cho tính năng mới chưa tồn tại.

## 21. Bài tập thực hành: chỉ hỏi quyền tại thời điểm người dùng cần

### 21.1. Bối cảnh và dữ kiện

Bạn phát triển **Sổ tay học Android**, dùng Kotlin + Jetpack Compose. ViewModel nhận event từ màn hình, Room lưu ghi chú và bản nháp, WorkManager đồng bộ text notes/offline operations qua mạng.

**Dữ kiện riêng cho bài thực hành này:**

| Mã | Giá trị giả định |
| --- | --- |
| Tài khoản đang đăng nhập | `A` |
| Ghi chú đang mở | `N01` |
| Nội dung đã lưu | `"Học Kotlin và Compose"` |
| Draft chưa Save | `"Học Kotlin, Compose và Room"` |
| Quyền micro lúc bắt đầu | `DENIED`, app chưa request trong phiên |
| Quyền coarse location | `DENIED` |
| Quyền fine location | `DENIED` |
| Quyền notification | `DENIED` trên Android 13+ trong ca liên quan |
| Ảnh đính kèm | Chưa có |
| Dữ liệu sync text | Room outbox `R1` đã PENDING |
| Chức năng mới | Ghi âm, đính kèm một ảnh, gắn khu vực, nhắc học |
| Device cho ca chính | Android 14 (API 34), targetSdk 34 hoặc cao hơn |
| Device ca phụ | Android 11, 12, 13, 15/16 theo tính năng |

Các trạng thái được cung cấp **cho từng ca độc lập**. Nếu ca A nói user đã grant mic, **không được tự lấy grant đó làm dữ kiện** của ca B đang kiểm tra lần cài đầu.

### 21.2. Timeline cơ bản: lần đầu mở ghi chú và xin micro

```text
T0: User login A, mở N01
    -> Không có dialog CAMERA/RECORD_AUDIO/LOCATION/NOTIFICATION

T1: User sửa draft text
    -> Không cần quyền thiết bị nào
    -> Draft "Học Kotlin, Compose và Room" vẫn giữ

T2: User nhấn "Ghi âm"
    -> App check RECORD_AUDIO: DENIED
    -> shouldShowRationale: trạng thái phù hợp lần đầu
    -> Gọi ActivityResultLauncher.launch(RECORD_AUDIO)

T3a: User chọn Allow
     -> Callback grant, app recheck
     -> Mở màn hình recorder nếu feature/session còn hợp lệ

T3b: User chọn Deny  (CA ĐỘC LẬP T3a)
     -> Không mở mic
     -> Không xóa draft
     -> User vẫn đọc/sửa note/sync text
```

**Yêu cầu cốt lõi:** Bài tập T3a và T3b là **hai nhánh độc lập**. Không kết luận một thiết bị vừa cấp vừa từ chối quyền trong cùng lần request.

### 21.3. Phần A — phân loại và thay thế quyền

1. Liệt kê quyền/cơ chế cho bốn tính năng tùy chọn.
2. Giải thích vì sao chỉ đính kèm một ảnh nên dùng `PickVisualMedia` thay vì `READ_MEDIA_IMAGES`.
3. Giải thích vì sao đồng bộ text R1 qua WorkManager không cần `RECORD_AUDIO`.
4. Với một chức năng chỉ cần tên khu vực, quyết định có thật cần `ACCESS_FINE_LOCATION` không.
5. So sánh camera trực tiếp CameraX với system camera intent.
6. Viết một bảng **feature → action trigger → permission → fallback**.

### 21.4. Phần B — xây dựng Compose permission gate

7. Tạo nút “Ghi âm cho ghi chú” và đặt `rememberLauncherForActivityResult`.
8. Bảo đảm initial composition và mọi recomposition **không** gọi launcher.
9. Khi user nhấn, kiểm tra `RECORD_AUDIO` thật.
10. Nếu granted, mở recorder, không hỏi lại vô cớ.
11. Nếu `shouldShowRationale`, hiện dialog có “Tiếp tục” và “Để sau”.
12. “Để sau” không được gọi `launch()`.
13. Callback Denied trả về ghi chú text, giữ draft.
14. Khi callback Granted, recheck rồi mới gọi `onOpenRecorder`.
15. Khi user quay từ Settings, refresh trạng thái ở `ON_RESUME`.
16. Với Denied nhiều lần, không tạo vòng lặp request/dialog.
17. Khi user chuyển sang account B trước callback, không gắn file âm thanh mới vào A/N01 hay B/N01 nếu chưa xác nhận đúng feature intent.

### 21.5. Phần C — những ca độc lập theo Android version

**Ca C1 — Android 11, one-time microphone:**
- User cấp “Only this time” cho Ghi âm.
- Recorder đóng, user rời app và một thời gian sau vào lại.
- Hãy chỉ ra vì sao cần check lại mic ở nút Ghi âm lần sau.

**Ca C2 — Android 12, location approximate:**
- User chọn “Gắn tọa độ chính xác”.
- App yêu cầu cả `ACCESS_COARSE_LOCATION` và `ACCESS_FINE_LOCATION`.
- User chọn **Approximate**.
- Hãy ghi kết quả `readLocationAccess` và cách xử lý nếu feature cần precise thật.

**Ca C3 — Android 13, notification:**
- User mở N01 nhưng **chưa** bật nhắc học.
- Sau đó user bật “Nhắc học hàng ngày”.
- Hãy chỉ ra thời điểm nên xin `POST_NOTIFICATIONS` và đường fallback nếu user Denied.

**Ca C4 — Android 14, chọn ảnh:**
- User nhấn “Đính kèm ảnh”.
- App chỉ cần chọn một ảnh và sao chép vào app-private storage.
- Hãy dùng `PickVisualMedia`, xử lý URI null và lỗi khi mở stream, không xin quyền duyệt toàn bộ thư viện.

**Ca C5 — Android 15/16, WorkManager đang chạy:**
- Worker sync R1 được hệ thống chạy lúc ứng dụng nền.
- User chưa cấp microphone.
- Hãy giải thích vì sao Worker **không mở dialog mic** và vẫn có thể gửi R1 text qua mạng.

### 21.6. Phần D — kiểm thử hệ thống và UX

18. Viết unit test cho `nextPermissionStep`: first, rationale, settings help, granted.
19. Viết unit test `determineLocationAccess(false,true)` trả APPROXIMATE.
20. Tạo UI test fake để assert không request khi chỉ render/recompose.
21. Trên emulator sạch, thực sự nhấn Deny mic và quan sát fallback.
22. Dùng Settings thu hồi mic rồi quay lại, kiểm tra trạng thái.
23. Test layout rationale với TalkBack và font scale lớn.
24. Test Photo Picker user Cancel.
25. Test Android 13 notification Denied không ảnh hưởng lưu ghi chú.
26. Ghi mỗi test **PASS / FAIL / NOT_RUN**, không ghi PASS nếu chưa chạy.

### 21.7. Bảng chứng cứ tối thiểu

| Test | Expected result | Actual status |
| --- | --- | --- |
| Mở N01 | Không có prompt | PASS/FAIL/NOT_RUN |
| Nhấn Ghi âm chưa grant | Xin đúng mic | PASS/FAIL/NOT_RUN |
| Mic Denied | Không record, draft giữ nguyên | PASS/FAIL/NOT_RUN |
| Mic Granted | Recheck rồi mở recorder | PASS/FAIL/NOT_RUN |
| Rationale Cancel | Không gọi launcher | PASS/FAIL/NOT_RUN |
| Settings → app resume | Grant status được refresh | PASS/FAIL/NOT_RUN |
| Only this time | Lần dùng tiếp theo check lại | PASS/FAIL/NOT_RUN |
| Coarse-only | LocationAccess.APPROXIMATE | PASS/FAIL/NOT_RUN |
| Photo Picker | Không xin broad media | PASS/FAIL/NOT_RUN |
| Notification Denied | Note text/Room/WorkManager bình thường | PASS/FAIL/NOT_RUN |
| Account switch | Không gắn attachment sai account | PASS/FAIL/NOT_RUN |
| Recomposition | Không tự xuất hiện dialog | PASS/FAIL/NOT_RUN |

### 21.8. Rubric tự đánh giá

| Tiêu chí | Tỷ lệ | Dấu hiệu đạt |
| --- | ---: | --- |
| Xin quyền đúng ngữ cảnh | 20% | Không hỏi khi mở app/recompose, chỉ hỏi khi mở feature |
| Loại bỏ quyền không cần | 15% | Photo Picker/SAF, coarse trước fine |
| RequestPermission/Compose | 20% | Callback, rationale, denied/settings đúng |
| Denied và accessibility | 10% | Cancel/fallback, không chặn note text |
| Thay đổi qua lifecycle | 10% | onResume recheck, one-time/auto-reset |
| Android version differences | 10% | Location/notifications/media đúng |
| Testing/evidence | 10% | Unit + device tests, không tuyên bố PASS giả |
| Privacy/account isolation | 5% | Không thu ngầm hay gắn attachment sai account |
| **Tổng** | **100%** | Có thể triển khai và kiểm chứng |

### 21.9. Tự đối chiếu đáp án của ca C

- **C1:** Grant “Only this time” là tạm thời; khi user vào lại, checkSelfPermission có thể Denied, xin lại đúng lúc. Không lưu `micGranted=true` rồi tin mãi.
- **C2:** Nếu người dùng chỉ cấp coarse, `determineLocationAccess(false,true) = APPROXIMATE`. Nếu precise là nhu cầu thật sự, giải thích hạn chế và cung cấp fallback/Settings tùy chọn; không coi coarse là fine.
- **C3:** Chỉ xin notification khi user bật nhắc học; Denied thì các tính năng ghi chú/đồng bộ text vẫn hoạt động, có thể dùng nhắc trong app.
- **C4:** `PickVisualMedia` trả URI hoặc null; null nghĩa bỏ chọn. Nếu cần attachment bền vững, copy URI nội dung vào private storage với handling phù hợp, không giả toàn quyền thư viện.
- **C5:** Worker không phải foreground UI permission requester. Worker xử lý R1 text, còn microphone chỉ được hỏi khi user chủ động mở chức năng Ghi âm từ Activity.

### 21.10. Mốc hoàn thành của bài thực hành

Sản phẩm nên có:
- Một sơ đồ flow permission từ tap đến callback.
- Một composable cho `RECORD_AUDIO` theo ngữ cảnh.
- Một nút `PickVisualMedia` không xin broad media permission.
- Một bảng quyết định cho location và notification.
- Một unit test cho permission step và location granularity.
- Một test matrix có ghi kết quả thực tế hoặc `NOT_RUN`.
- Một UX fallback cho user Denied.
- Một giải thích privacy về audio/location storage/sync.
- Một phương án bảo vệ note owner nếu callback trả về sau navigation.

**Không dùng việc “đã khai báo Manifest” thay cho bằng chứng rằng permission đã được kiểm tra và xin đúng lúc.**

## 22. Câu hỏi tự kiểm tra

**1. Vì sao không xin mọi quyền khi ứng dụng vừa mở?**  
Vì người dùng chưa chủ động dùng các tính năng tương ứng, thiếu ngữ cảnh giải thích và tạo gián đoạn không cần thiết.

**2. Với nút Ghi âm, thời điểm xin RECORD_AUDIO là khi nào?**  
Khi người dùng chọn ghi âm mà permission chưa được cấp; không phải lúc render màn note.

**3. Có RECORD_AUDIO trong Manifest là được ghi âm ngay không?**  
Không. Với dangerous permission trên Android hiện đại cần runtime grant và kiểm tra API/thiết bị.

**4. INTERNET có dialog runtime dangerous permission không?**  
Không; đây là normal permission được khai báo trong manifest.

**5. Permission nào nên tránh khi chỉ đính kèm một ảnh?**  
Không cần đọc toàn bộ thư viện bằng `READ_MEDIA_IMAGES` chỉ vì một ảnh; ưu tiên Photo Picker.

**6. `rememberLauncherForActivityResult` có tự mở dialog không?**  
Không. Nó đăng ký launcher; chỉ `launch()` mở hệ thống theo event.

**7. Vì sao không gọi launcher ngay trong thân Composable?**  
Recomposition có thể chạy nhiều lần, khiến request lặp/không đúng ngữ cảnh.

**8. `LaunchedEffect(Unit)` có nên dùng để xin mic ngay khi vào trang ghi chú không?**  
Không, nếu người dùng chưa chọn tính năng cần mic.

**9. `shouldShowRequestPermissionRationale()==true` nói gì?**  
Hệ thống gợi ý hiển thị UI giải thích trước khi request thêm.

**10. False của rationale có chắc “Don't ask again” không?**  
Không. Nó cũng có thể xảy ra lần đầu, do policy và các trạng thái OS khác.

**11. Khi user nhấn Hủy trên rationale, phải làm gì?**  
Chỉ đóng UI giải thích, không tự gọi `launch()`.

**12. Nếu user Deny mic, có phải khóa cả app không?**  
Không nếu mic chỉ là tính năng tùy chọn. Người dùng tiếp tục đọc/soạn/sync note text.

**13. Callback của RequestPermission trả kiểu dữ liệu gì?**  
`Boolean` cho kết quả permission request; nên recheck trạng thái hệ thống trước API.

**14. Vì sao nên recheck khi Activity resume?**  
User có thể đổi quyền trong Settings, one-time grant/auto-reset có thể làm trạng thái khác đi.

**15. Có nên lưu `micGranted=true` vào DataStore để dùng sau không?**  
Không làm nguồn sự thật. Permission thuộc OS và có thể bị thu hồi.

**16. Granted đồng nghĩa micro hardware chắc chắn hoạt động không?**  
Không. Hardware có thể thiếu/bận/bị tắt, và app cần handle API failure.

**17. Nếu app có quyền micro, có thể tự ghi âm trong WorkManager bất cứ lúc nào không?**  
Không. Cần user intent, while-in-use/foreground restrictions, policy và resource lifecycle đúng.

**18. One-time permission được giới thiệu cho những nhóm dữ liệu nào trên Android 11?**  
Location, microphone và camera.

**19. Android 12 cho phép người dùng chọn gì với location?**  
Approximate hoặc precise theo flow permission có liên quan.

**20. Vì sao khi cần FINE trên Android 12 phải xin cùng COARSE?**  
Để hỗ trợ approximate choice và tránh request FINE đơn lẻ bị một số bản OS bỏ qua.

**21. Với coarse=true, fine=false, mức quyền là gì?**  
`LocationAccess.APPROXIMATE`.

**22. Ghi chú chỉ cần tên khu vực có nên xin vị trí chính xác không?**  
Thường không. Chọn coarse hoặc cho người dùng nhập tên địa điểm bằng chữ.

**23. Có nên xin foreground và background location cùng một request trên Android 11+ không?**  
Không. Phải xin theo giai đoạn; hệ thống có thể bỏ qua cả request nếu gộp.

**24. Android 13 thay đổi gì về thông báo?**  
`POST_NOTIFICATIONS` trở thành runtime permission cho non-exempt notifications, tùy OS/target semantics.

**25. User Deny POST_NOTIFICATIONS có làm Room không lưu được note không?**  
Không. Lưu note/WorkManager sync text là công việc khác.

**26. Có cần POST_NOTIFICATIONS mới được start một foreground service hợp lệ trên Android 13+ không?**  
Không, nhưng FGS vẫn có notification và quy tắc OS riêng.

**27. Khi dùng Photo Picker, app nhận gì?**  
URI do người dùng chọn hoặc null khi bỏ chọn, không phải toàn quyền thư viện.

**28. URI nhận từ picker luôn tồn tại và có quyền mãi mãi không?**  
Không. Nếu cần lưu lâu, copy nội dung hoặc persist grant khi loại URI/contract cho phép.

**29. Khi nào CameraX cần quyền CAMERA?**  
Khi app truy cập camera trực tiếp để hiển thị preview/capture, không phải chỉ dùng system camera app.

**30. Vì sao mở Settings không đồng nghĩa đã cấp quyền?**  
User có thể quay lại mà không đổi gì; phải checkSelfPermission sau resume.

**31. Trong Compose, có nên giữ launcher trong ViewModel không?**  
Không. Launcher gắn với Activity Result/lifecycle UI; ViewModel quản lý feature state, không mở OS dialog trực tiếp.

**32. WorkManager có thể tự xin microphone khi app nền không?**  
Không nên và không phù hợp permission UI flow; Worker nên xử lý công việc đã đủ điều kiện, chờ user mở feature.

**33. Nếu OS thu hồi grant giữa check và API call, nên làm gì?**  
Bắt lỗi permission phù hợp, ngừng truy cập, release tài nguyên và fallback không làm mất note.

**34. Nếu callback grant đến sau khi user đổi account, có được gắn audio vào note cũ không?**  
Không được tự động làm vậy; phải kiểm tra feature intent, note owner và session hiện hành.

**35. Test nào chứng minh app không tự hỏi quyền khi recomposition?**  
UI test fake launcher đếm số lần `launch()`; assert vẫn 0 trước khi user tap và sau recomposition.

**36. Permission group có phải một hợp đồng quyền cố định không?**  
Không. Nhóm/dialog có thể thay đổi theo phiên bản Android; kiểm tra quyền từng API cần.

**37. Khi nào nên hướng dẫn người dùng mở Settings?**  
Khi request thông thường không còn hữu ích hoặc họ chủ động muốn thay đổi quyền; không tự đẩy người dùng sau mỗi Deny.

**38. Permission grant có thay thế privacy disclosure/data retention policy không?**  
Không. Việc truy cập, lưu, sync và chia sẻ audio/location cần chính sách dữ liệu phù hợp.

**39. Khi không còn chức năng ghi âm, nên làm gì với RECORD_AUDIO?**  
Bỏ permission và code không dùng, cập nhật inventory/manifest/Play disclosures nếu cần.

**40. Tiêu chuẩn thành công của bài này là gì?**  
Người dùng chỉ thấy permission prompt **khi chủ động cần tính năng**, không bị ép khi Denied; app xử lý grant/revoke đúng và dữ liệu ghi chú vẫn an toàn.

## 23. Tài liệu tham khảo chính thức

### Android Developers — quyền và trải nghiệm

- [Request runtime permissions](https://developer.android.com/training/permissions/requesting) — thời điểm xin trong ngữ cảnh, `checkSelfPermission`, rationale, Activity Result callback, Denied, one-time và auto-reset.
- [Permissions overview](https://developer.android.com/guide/topics/permissions/overview) — normal/dangerous/special và permission grouping.
- [Minimize your permission requests](https://developer.android.com/privacy-and-security/minimize-permission-requests) — các API thay thế để tránh truy cập dữ liệu nhạy cảm quá rộng.
- [App permissions best practices](https://developer.android.com/training/permissions/usage-notes) — giải thích đúng use case và giảm đòi hỏi quyền không cần.
- [Android 11 privacy changes](https://developer.android.com/about/versions/11/privacy/permissions) — one-time permissions, auto-reset.
- [RequestPermission contract](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.RequestPermission) — callback Boolean và Activity Result registry.
- [RequestMultiplePermissions contract](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.RequestMultiplePermissions) — nhiều permission trong một request.
- [rememberLauncherForActivityResult](https://developer.android.com/reference/kotlin/androidx/activity/compose/rememberLauncherForActivityResult.composable) — launcher lifecycle-aware trong Compose.
- [LifecycleEventEffect](https://developer.android.com/reference/kotlin/androidx/lifecycle/compose/LifecycleEventEffect.composable) — cập nhật state khi `ON_RESUME`.
- [Lifecycle in Jetpack Compose](https://developer.android.com/topic/libraries/architecture/lifecycle) — `LifecycleResumeEffect`, dừng resources và lifecycle-aware UI.

### Android Developers — thiết bị và trường hợp đặc biệt

- [Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker) — chọn một/nhiều ảnh qua system picker, không cần broad media permission.
- [Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files) — `ACTION_OPEN_DOCUMENT` và URI grant cho file người dùng chọn.
- [Android 14 Selected Photos Access](https://developer.android.com/about/versions/14/changes/partial-photo-video-access) — `READ_MEDIA_VISUAL_USER_SELECTED`, partial access và reselection.
- [Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions) — foreground/background, precise/approximate.
- [Request location access at runtime](https://developer.android.com/develop/sensors-and-location/location/permissions/runtime) — xin coarse/fine trên Android 12+ và yêu cầu theo ngữ cảnh.
- [Request background location](https://developer.android.com/develop/sensors-and-location/location/permissions/background) — giai đoạn request riêng và UI theo OS/target.
- [Android 13 notification permission](https://developer.android.com/develop/ui/views/notifications/notification-permission) — `POST_NOTIFICATIONS`, target SDK behavior và FGS.
- [Notification permission in Compose](https://developer.android.com/develop/ui/compose/notifications/notification-permission) — integration và khác biệt Android 13+.
- [Camera permission alternatives](https://developer.android.com/privacy-and-security/minimize-permission-requests) — system camera intent tránh khai báo `CAMERA` khi không truy cập trực tiếp.
- [Foreground service background-start restrictions](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start) — các giới hạn microphone/camera/location while-in-use.
- [WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager) — tác vụ bền vững và giới hạn công việc nền.
- [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room/outbox, local source of truth và synchronization.

### Privacy và chính sách phát hành

- [Android security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — quyền tối thiểu và kiểm soát dữ liệu nhạy cảm.
- [Google Play Data safety form](https://support.google.com/googleplay/android-developer/answer/10787469) — dữ liệu app/SDK thu thập và chia sẻ.
- [Google Play User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) — disclosure/consent/privacy policy khi áp dụng.

**Điều cần ghi nhớ:** **Quyền runtime nên xuất hiện đúng lúc người dùng mở chức năng cần quyền đó.** Trong sổ tay Android, đọc/sửa/đồng bộ note text không cần xin micro, camera hay location; nút **Ghi âm** mới kiểm tra `RECORD_AUDIO`, nút **Gắn khu vực** mới xem `ACCESS_COARSE_LOCATION`, còn **Đính kèm ảnh** nên dùng Photo Picker để tránh quyền rộng. Dùng `rememberLauncherForActivityResult` với event `onClick`, rationale có Cancel, callback xử lý Denied, hướng dẫn Settings theo lựa chọn, và kiểm tra lại grant khi Activity resume/trước khi truy cập API. **Không suy rằng Denied là lỗi, một grant tồn tại vĩnh viễn hay một lần recompose được phép bật dialog.** Khi người dùng từ chối, ứng dụng vẫn phải giữ bản nháp và các tính năng không liên quan; kiểm thử những nhánh đó quan trọng như kiểm thử đường Granted.









