# Giải thích mục đích và xin quyền tại thời điểm có ngữ cảnh

> **Chương:** Quyền và riêng tư  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đánh giá lựa chọn đa nền tảng khi phù hợp.

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Giải thích **runtime permission**, **quyền truy cập đối tượng do người dùng chọn**, **quyền truy cập trong ứng dụng**, **consent riêng tư** và **quyền do backend cấp** là những cơ chế khác nhau.
2. Thiết kế một luồng yêu cầu quyền **đúng lúc người dùng bắt đầu tác vụ**, với lời giải thích mục đích, phạm vi, lợi ích và đường từ chối rõ ràng.
3. Chọn cơ chế **ít đặc quyền nhất**: Android Photo Picker, Storage Access Framework, iOS PhotosPicker hoặc file/document picker khi không cần quyền đọc cả thư viện.
4. Sử dụng Android Activity Result APIs, kiểm tra trạng thái trước mỗi thao tác và xử lý kết quả yêu cầu quyền an toàn qua thay đổi lifecycle.
5. Sử dụng iOS AVFoundation/Core Location/PhotosUI/UserNotifications với usage description đúng và chỉ yêu cầu khi có ngữ cảnh.
6. Phân biệt denied, restricted, one-time, approximate, selected/limited và quyền bị thu hồi trong Settings.
7. Thiết kế UI không ép buộc, không lặp prompt, không đưa người dùng vào ngõ cụt khi từ chối một tính năng tùy chọn.
8. Tách cấp quyền của hệ điều hành khỏi **chính sách thu thập, truyền, lưu giữ và chia sẻ dữ liệu** của sản phẩm.
9. Kiểm thử nhiều OS/API level, thiết bị, tài khoản, trạng thái mạng và kích thước chữ, bao gồm case permission callback về sau khi người dùng đổi màn hình.
10. Hoàn thành bài thực hành nhiều bước, xác định chính xác khi nào nên xin quyền, không xin quyền hoặc điều hướng Settings.

## 1. Tình huống mở đầu: phiếu bảo trì cần ảnh, vị trí và ghi chú

Một nhân viên tạo phiếu kiểm tra thiết bị tại hiện trường. Màn hình có bốn lựa chọn:

- **Chọn ảnh có sẵn** để đính kèm.
- **Chụp ảnh mới** bằng camera.
- **Gắn vị trí hiện tại** nếu nhân viên muốn.
- **Ghi âm ghi chú** thay cho nhập văn bản.

Ứng dụng cũng có tùy chọn **nhắc lịch bảo trì** bằng thông báo.

Một thiết kế kém yêu cầu **camera + microphone + precise location + đọc toàn bộ thư viện ảnh + thông báo** ngay lần mở app đầu tiên. Người dùng chưa thấy tác dụng của các quyền, có thể từ chối tất cả. Luồng tạo phiếu bị chặn dù họ chỉ muốn nhập ghi chú.

Thiết kế tốt hơn:

~~~text
Mở ứng dụng → xem danh sách, đăng nhập theo nghiệp vụ
    ↓
Bắt đầu tạo phiếu → nhập ghi chú văn bản bình thường
    ↓
Chọn “Đính kèm ảnh” → mở picker hệ thống
    ↓
Chọn “Chụp ảnh” → giải thích dùng camera → xin quyền nếu app dùng camera trực tiếp
    ↓
Chọn “Dùng vị trí hiện tại” → giải thích mức độ chính xác → xin mức tối thiểu
    ↓
Chọn “Ghi âm” → giải thích microphone → xin quyền khi bắt đầu ghi
    ↓
Chọn “Nhắc lịch” → giải thích tần suất/lợi ích → xin quyền thông báo khi cần
~~~

**Nguyên tắc trung tâm:** xin đúng quyền cho **hành động người dùng vừa chọn**, không dùng quyền rộng làm điều kiện mở toàn bộ ứng dụng nếu tính năng không thực sự cần.

## 2. Năm lớp quyền không được trộn lẫn

| Cơ chế | Trả lời câu hỏi nào? | Ví dụ | Không bảo đảm |
|---|---|---|---|
| **OS runtime permission** | App có được truy cập API/loại dữ liệu do OS bảo vệ không? | Camera, microphone, location | Nhân viên có quyền sửa phiếu trên server |
| **Picker/document grant** | Người dùng đã chọn một số tệp/ảnh để app truy cập không? | Android Photo Picker, iOS PhotosPicker | App được đọc toàn bộ thư viện |
| **In-app authorization** | Tài khoản hiện tại có quyền sử dụng chức năng/tài nguyên không? | Quyền sửa phiếu #42 | OS camera permission tự được cấp |
| **Privacy notice/consent** | Người dùng đã được cung cấp thông tin và có lựa chọn phù hợp về xử lý dữ liệu chưa? | Chính sách lưu GPS/đính kèm | Hệ điều hành đã cho truy cập camera |
| **Device/data state** | Có phần cứng/dữ liệu và điều kiện dùng nó không? | Máy không có camera, GPS tắt | Quyền OS bị từ chối |

Ví dụ: Android trả **PERMISSION_GRANTED** cho camera, nhưng tài khoản đã bị server thu hồi quyền đính kèm ảnh thì app vẫn **không** được upload ảnh vào phiếu đó.

Ngược lại, tài khoản có quyền sửa phiếu nhưng OS không cấp microphone thì app có thể cho **gõ ghi chú**; không nên báo “Bạn không có quyền sửa phiếu”.

## 3. Nguyên tắc xin quyền có ngữ cảnh

Một lời mời xin quyền phù hợp có các đặc điểm:

1. **Đúng thời điểm:** xuất hiện sau hành động liên quan, không tự bật khi app launch.
2. **Đúng mục đích:** nói dữ liệu sẽ giúp hoàn thành việc gì, không dùng từ chung chung “để nâng cao trải nghiệm”.
3. **Đúng phạm vi:** xin loại và mức quyền tối thiểu; không xin background nếu chỉ cần foreground.
4. **Có lựa chọn:** người dùng có thể “Để sau”, “Không dùng vị trí”, “Nhập thủ công”.
5. **Không ép buộc:** không liên tục hiện prompt cho tới khi được cấp; không dùng nút/nhãn gây hiểu nhầm.
6. **Trung thực về dữ liệu:** nói rõ nếu ảnh/GPS/âm thanh sẽ được upload, chia sẻ hoặc lưu sau khi hoàn thành tác vụ.
7. **Kiểm tra trạng thái hiện tại:** quyền có thể bị thu hồi sau lần sử dụng trước.
8. **Có đường phục hồi:** nếu hệ điều hành không hiện prompt nữa, hướng dẫn Settings khi user chủ động cần tính năng.
9. **Dùng picker khi có thể:** một lựa chọn ảnh cụ thể thường không cần quyền cả thư viện.
10. **Kiểm thử:** cùng tính năng có thể có dialog/choice khác nhau theo OS, target SDK và chính sách thiết bị.

### Xin quyền không có nghĩa phải luôn có một màn hình giải thích riêng

Nếu tác dụng đã rõ ngay từ nút **“Chụp ảnh bằng camera”**, một lời giải thích ngắn bên cạnh nút hoặc đúng trong luồng có thể đủ. Màn hình education dài xuất hiện trước mọi request sẽ gây phiền. Chỉ thêm rationale riêng khi người dùng cần hiểu rõ hậu quả/phạm vi hoặc khi vừa từ chối.

## 4. Thiết kế theo hành động thay vì xin mọi quyền cùng lúc

| Người dùng định làm gì? | Cơ chế ưu tiên | Quyền rộng có bắt buộc không? | Fallback khi không đồng ý |
|---|---|---|---|
| Chọn 1 ảnh hiện có | Android Photo Picker / iOS PhotosPicker | Thường không | Nhập ghi chú, chọn lại |
| Chọn 1 tài liệu PDF | Android SAF / iOS document picker | Thường không cần đọc toàn bộ storage | Nhập dữ liệu khác |
| Chụp bằng camera tích hợp app | CameraX/Camera2 hoặc AVFoundation | Thường cần camera runtime/usage permission | Chọn ảnh có sẵn |
| Ghi âm ghi chú | Android RECORD_AUDIO / iOS microphone usage | Cần quyền khi app trực tiếp ghi | Nhập văn bản |
| Gắn tọa độ khi người dùng bấm nút | Foreground location, độ chính xác phù hợp | Chỉ mức cần thiết | Nhập địa chỉ |
| Hiện bản đồ địa điểm nhập thủ công | Map/view không nhất thiết cần GPS | Không mặc định | Cho chọn địa điểm trên bản đồ |
| Nhắc bảo trì bằng push/local notifications | Android 13+ POST_NOTIFICATIONS, iOS UNUserNotificationCenter theo trường hợp | Xin khi người dùng kích hoạt nhắc | Nhắc trong ứng dụng/lịch hiển thị |
| Theo dõi vị trí khi app không được sử dụng | Background/Always location với điều kiện nghiêm ngặt | Cần chính sách, quyền và justification riêng | Chỉ cập nhật khi mở ứng dụng |
| Quét thiết bị Bluetooth gần đó | Quyền nearby devices tùy Android/iOS và loại thao tác | Theo SDK/version | Nhập mã thiết bị thủ công |

**Không đồng nhất “dùng tính năng bản đồ” với “phải có precise GPS”**. Chỉ tâm bản đồ trên một tọa độ được nhập hoặc chọn thủ công thường không cần truy cập vị trí hiện tại.

## 5. Thiết kế lời giải thích theo công thức ngắn

Một thông điệp contextual tốt trả lời:

**Hành động người dùng → dữ liệu muốn truy cập → tác dụng cụ thể → lựa chọn nếu không cấp.**

Ví dụ:

> **Chụp ảnh hiện trạng thiết bị**  
> Ứng dụng cần dùng camera để chụp ảnh đính kèm vào phiếu đang tạo. Bạn cũng có thể chọn ảnh đã lưu thay vì dùng camera.

Ví dụ vị trí:

> **Gắn vị trí kiểm tra**  
> Nếu đồng ý, ứng dụng sẽ dùng vị trí trong lúc bạn gắn tọa độ cho phiếu. Bạn có thể nhập địa chỉ thủ công.

Ví dụ microphone:

> **Ghi âm ghi chú**  
> Ứng dụng cần microphone để ghi lời mô tả phiếu. Nếu không muốn cho phép, bạn vẫn có thể nhập ghi chú bằng bàn phím.

### Các cách nói nên tránh

- “Bắt buộc cho phép tất cả quyền mới có thể dùng app”, khi phần lớn tính năng không cần.
- “Chúng tôi cần quyền để cung cấp dịch vụ tốt nhất”, không chỉ rõ mục đích.
- “Chỉ thu thập vị trí khi dùng tính năng”, nhưng SDK thực tế gửi background location.
- “Không cấp quyền sẽ mất dữ liệu”, nếu user vẫn có thể lưu nội dung văn bản.
- “Nếu yêu ứng dụng, hãy cho phép truy cập”, tạo áp lực không liên quan chức năng.
- Đặt nút **“Tiếp tục”** nhưng thực tế nó cấp quyền mà không nói rõ.

Cách giải thích phải khớp **hành vi kỹ thuật thực** và nội dung hiển thị trong dialog hệ điều hành, Info.plist và thông tin quyền riêng tư gửi cho cửa hàng ứng dụng.

## 6. Khi nào xin, khi nào không xin?

~~~mermaid
flowchart TD
    A["Người dùng bắt đầu hành động cụ thể"] --> B{"Có API được OS bảo vệ?"}
    B -->|"Không"| C["Thực hiện chức năng bình thường"]
    B -->|"Có"| D{"Có picker/giải pháp ít quyền hơn?"}
    D -->|"Có"| E["Dùng picker/grant hẹp"]
    D -->|"Không"| F{"Quyền đang có và phù hợp phạm vi?"}
    F -->|"Có"| G["Kiểm tra account, thiết bị, dữ liệu rồi dùng"]
    F -->|"Không"| H["Giải thích đúng mục đích + phương án từ chối"]
    H --> I{"Có thể hiển thị system prompt?"}
    I -->|"Có"| J["Yêu cầu quyền khi user chọn tiếp tục"]
    I -->|"Không"| K["Giải thích Settings/fallback nếu cần"]
    J --> L{"Kết quả?"}
    L -->|"Cấp"| G
    L -->|"Từ chối/giới hạn"| M["Dùng mức được cấp hoặc fallback"]
~~~

### Các tình huống không xin runtime permission

- Tệp do người dùng chọn bằng picker có grant hẹp phù hợp.
- Hành động không thật sự cần dữ liệu nhạy cảm.
- Hệ điều hành đã cấp quyền cần thiết, chỉ cần xác minh nó còn hiệu lực.
- Đã bị từ chối và hệ điều hành không thể hiện system prompt nữa, trong khi user chưa yêu cầu cấu hình lại.
- Tính năng không khả dụng vì thiếu phần cứng; xin quyền không thể tạo ra camera/GPS.
- Backend từ chối thao tác vì tài khoản thiếu quyền; runtime permission không giải quyết được.

## 7. Máy trạng thái cho quyền và ý định sử dụng

Không thu gọn mọi thứ thành một Boolean **permissionGranted**. Một model UI có thể cần:

~~~text
IDLE
→ USER_REQUESTED_FEATURE
→ EXPLAINING_PURPOSE
→ REQUESTING_OS_PERMISSION
→ GRANTED / LIMITED / DENIED / RESTRICTED
→ USING_FEATURE / FALLBACK / SETTINGS_GUIDANCE
→ RECHECK_ON_RESUME
~~~

Trạng thái này là **thiết kế ứng dụng**, không phải tập enum chuẩn duy nhất của Android/iOS.

### Hai nhóm state khác nhau

**OS permission snapshot:**

- Chưa yêu cầu/chưa xác định trên nền tảng hỗ trợ.
- Granted.
- Denied.
- Restricted/managed by policy (ví dụ iOS restricted).
- Limited/partial/approximate/one-time theo loại quyền và OS.
- Quyền bị thu hồi khi app đang chạy hoặc sau khi mở Settings.

**Feature intent:**

- Người dùng vừa bấm “Ghi âm” hay không.
- Màn hình/phiếu còn hiện hành hay không.
- User đã chuyển tài khoản không.
- Có còn file/tọa độ cần xử lý không.
- Dữ liệu có được phép upload theo policy backend không.

**Permission granted không đồng nghĩa phải tự chạy tác vụ cũ.** Nếu người dùng đã rời màn hình trong khi dialog đang hiển thị, callback trả granted thì app phải kiểm tra lại intent/owner trước khi mở camera hoặc ghi âm.

## 8. Không dùng “đã từ chối” làm điều kiện ép người dùng vào Settings

Một số nền tảng ghi nhớ phản hồi và không hiển thị prompt lặp. Android có các trường hợp system dialog không xuất hiện sau nhiều lần từ chối; iOS thường chỉ hỏi một lần cho loại quyền tương ứng và trạng thái denied cần thay trong Settings.

**Hành vi đúng:**

1. Nêu rõ **tính năng nào chưa hoạt động**, không quy chụp người dùng.
2. Giữ các chức năng không phụ thuộc quyền hoạt động bình thường.
3. Chỉ đưa lựa chọn **Mở Cài đặt** khi người dùng thật sự muốn dùng tính năng nhưng không thể yêu cầu lại trong app.
4. Không tự mở Settings khi app launch hoặc khi user bấm “Để sau”.
5. Khi quay lại, **kiểm tra quyền lại**; không tự giả định họ đã thay đổi.
6. Nếu thiết bị bị hạn chế bởi phụ huynh/MDM, mở Settings có thể không thay đổi được, cần giải thích giới hạn.

### Android: shouldShowRequestPermissionRationale không đủ để suy “permanently denied”

Trên Android, `ActivityCompat.shouldShowRequestPermissionRationale(...)` có thể trả **false** cả khi lần đầu chưa xin và khi một số trạng thái từ chối không cho prompt lại. Vì vậy **false không phải bằng chứng duy nhất của “Don't ask again”**. Hãy kết hợp trạng thái hiện tại, lịch sử yêu cầu do app biết và quy tắc phiên bản, nhưng không tự tạo vô hạn lần xin quyền.

### iOS: denied khác restricted

- **denied:** người dùng không cấp hoặc đã tắt quyền.
- **restricted:** có thể bị hạn chế bởi Screen Time/thiết lập quản lý thiết bị, không thể xử lý chỉ bằng prompt thông thường.
- **notDetermined:** chưa có quyết định cho quyền tương ứng, app có thể chọn thời điểm yêu cầu.
- **authorized/limited:** cần xét từng API, không suy limited có quyền đọc mọi tài nguyên.

## 9. Không biến từ chối thành lỗi toàn ứng dụng

Một màn hình tạo phiếu có thể dùng hai chế độ:

~~~text
MICROPHONE GRANTED:
  Ghi âm → phát lại → lưu file audio vào nháp → upload theo policy

MICROPHONE DENIED:
  Nhập ghi chú bằng text → lưu nháp bình thường
  Nút Ghi âm có lời giải thích nếu user muốn thử lại
~~~

Tương tự:

- Location denied → nhập địa chỉ/chọn vị trí trên bản đồ.
- Camera denied → chọn ảnh bằng picker.
- Notifications denied → xem lịch kiểm tra trực tiếp trong ứng dụng.
- Photo access limited → chỉ hiển thị những ảnh mà người dùng đã chọn, hoặc dùng picker chọn thêm.

**Từ chối quyền tùy chọn không được làm mất bản nháp đang nhập.** Khi callback đến muộn hoặc app quay lại từ Settings, giữ local UI state/repository đúng vòng đời và tránh phát tác vụ trùng.
## 10. Android: ba nhóm quyền cần phân biệt

Trong Android, không phải thứ gì app truy cập cũng cần runtime dialog.

| Nhóm | Cách quản lý | Ví dụ | Cách thiết kế |
|---|---|---|---|
| **Normal permission** | Khai báo trong Manifest, OS cấp theo cơ chế tương ứng | INTERNET | Không tạo dialog “Xin quyền Internet” giả |
| **Runtime/dangerous permission** | Khai báo Manifest và yêu cầu lúc cần trên OS/API phù hợp | RECORD_AUDIO, CAMERA, location | Dùng Activity Result API, kiểm tra trước mỗi hành động |
| **Quyền truy cập do người dùng chọn** | OS trao quyền trên một URI/item qua picker | Photo Picker, SAF | Không xin quyền đọc toàn bộ kho dữ liệu |
| **Special app access** | Cơ chế Settings/API riêng, không phải dialog runtime chuẩn | Một số dạng truy cập đặc biệt | Chỉ dùng khi chức năng cốt lõi đòi hỏi và policy cho phép |

**Đừng đưa mọi loại API vào `RequestPermission()`**. Quyền yêu cầu phải đúng với cơ chế OS, Android API level và target SDK.

### Runtime permission có thể thay đổi sau khi cấp

Android hỗ trợ các trạng thái/quy tắc theo phiên bản như one-time permission, approximate location, auto-reset và lựa chọn ảnh được giới hạn. Vì vậy:

- Kiểm tra lại **ngay trước khi sử dụng** API bảo vệ.
- Dừng tính năng an toàn nếu quyền bị thu hồi.
- Sau khi app foreground từ Settings, cập nhật màn hình theo kết quả mới.
- Không cache một Boolean `hasPermission=true` trong database rồi tin rằng nó tồn tại mãi.
- Khi nhận `SecurityException`, xử lý fallback và không cố gọi API liên tục.

## 11. AndroidManifest: chỉ khai báo đúng thứ thực sự sử dụng

Ví dụ ứng dụng dùng microphone để ghi âm, camera tích hợp và vị trí foreground:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission
        android:name="android.permission.RECORD_AUDIO" />

    <uses-permission
        android:name="android.permission.CAMERA" />

    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />

    <!-- Chỉ thêm nếu tính năng thật sự cần precise location. -->
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <application>
        <!-- Khai báo activity/application thực của dự án. -->
    </application>
</manifest>
~~~

**Đây là manifest minh họa**, không phải khuyến nghị mọi app đều thêm cả bốn quyền. Nếu ứng dụng chỉ dùng picker hoặc nhập địa chỉ, có thể loại những quyền không cần.

### Vì sao khai báo chưa đủ?

Trên những Android API level có runtime permissions, `uses-permission` **không tự cấp quyền dangerous**. App phải check và yêu cầu trong luồng phù hợp trước khi dùng API. Ngoài ra:

- Android có thể giới hạn một số quyền theo phiên bản/target SDK.
- Một quyền được cấp không chứng minh phần cứng đang bật hoặc available.
- Một số tác vụ background cần chính sách khác foreground.
- Bản khai báo Manifest còn phải phù hợp Google Play và mục đích thực tế.

### Permission tối thiểu cho location

Nếu chỉ cần gắn vùng gần đúng cho phiếu, ưu tiên **ACCESS_COARSE_LOCATION**. Nếu tác vụ thật sự cần tọa độ chính xác và được chấp thuận theo policy, mới cân nhắc **ACCESS_FINE_LOCATION**; trên Android 12+ người dùng có thể chọn vị trí **ước lượng** ngay cả khi app yêu cầu vị trí chính xác.

## 12. Android Activity Result API thay cho callback request code tự quản

AndroidX Activity Result APIs cung cấp contracts như:

- `ActivityResultContracts.RequestPermission` cho một runtime permission.
- `ActivityResultContracts.RequestMultiplePermissions` khi thực sự cần nhiều quyền liên quan.
- `ActivityResultContracts.PickVisualMedia` để chọn media theo UI của hệ thống.
- `ActivityResultContracts.OpenDocument` cho tài liệu người dùng chọn.
- `ActivityResultContracts.TakePicture` để đưa luồng chụp qua camera activity/URI thích hợp.

**Không gộp mọi quyền vào một màn hình xin quyền lúc onboarding** chỉ vì một API hỗ trợ RequestMultiplePermissions.

### Khi nào đăng ký launcher?

Ở Activity/Fragment, đăng ký ActivityResultLauncher theo lifecycle đúng, không tạo lại mỗi lần bấm. Trong Compose, `rememberLauncherForActivityResult` duy trì launcher theo composition/lifecycle; **launch** phải xuất phát từ hành động người dùng hoặc một state-machine đã xác nhận, không gọi trực tiếp trong thân Composable khiến request lặp mỗi recomposition.

### Kết quả granted không có nghĩa “đã làm xong tính năng”

Callback granted chỉ nói OS hiện cho truy cập quyền được hỏi. App vẫn phải:

- Xác định người dùng còn ở màn hình/phiếu ban đầu.
- Kiểm tra account đã đổi chưa.
- Đảm bảo thiết bị có microphone/camera và API sử dụng còn khả dụng.
- Chặn việc lưu/upload nếu server không cho quyền nghiệp vụ.
- Ghi dữ liệu và UI state theo owner/lifecycle thích hợp.

## 13. Compose: giải thích và xin quyền microphone đúng hành động

Ví dụ màn hình có hai nút **Ghi âm** và **Nhập ghi chú**. Mẫu này **chỉ xin quyền khi người dùng bấm Ghi âm**, và callback không tự bật microphone nếu người dùng đã rời màn hình.

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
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
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun VoiceNotePermissionPanel(
    onStartRecording: () -> Unit,
    onUseTextNote: () -> Unit
) {
    val context = LocalContext.current
    var showExplanation by rememberSaveable {
        mutableStateOf(false)
    }
    var message by rememberSaveable {
        mutableStateOf("")
    }

    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        message = if (granted) {
            "Đã cấp quyền. Chọn Ghi âm để bắt đầu."
        } else {
            "Chưa có quyền microphone; vẫn có thể nhập ghi chú."
        }
    }

    fun hasMicrophoneAccess(): Boolean =
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.RECORD_AUDIO
        ) == PackageManager.PERMISSION_GRANTED

    Column {
        Text(
            "Bạn có thể ghi âm mô tả thiết bị hoặc " +
                "nhập nội dung bằng bàn phím."
        )

        Button(onClick = {
            if (hasMicrophoneAccess()) {
                onStartRecording()
            } else {
                showExplanation = true
            }
        }) {
            Text("Ghi âm")
        }

        TextButton(onClick = onUseTextNote) {
            Text("Nhập ghi chú")
        }

        if (message.isNotBlank()) Text(message)
    }

    if (showExplanation) {
        AlertDialog(
            onDismissRequest = { showExplanation = false },
            title = { Text("Dùng microphone để ghi âm") },
            text = {
                Text(
                    "Ứng dụng sẽ ghi lời mô tả cho phiếu " +
                        "đang tạo. Bạn có thể nhập văn bản thay thế."
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    showExplanation = false
                    launcher.launch(
                        Manifest.permission.RECORD_AUDIO
                    )
                }) {
                    Text("Tiếp tục")
                }
            },
            dismissButton = {
                TextButton(onClick = {
                    showExplanation = false
                    onUseTextNote()
                }) {
                    Text("Không dùng microphone")
                }
            }
        )
    }
}
~~~

### Điều code đã thể hiện

1. Không hỏi microphone khi Composable xuất hiện.
2. Chỉ mở rationale khi user chọn Ghi âm nhưng quyền chưa có.
3. Có nút từ chối để tiếp tục nhập ghi chú.
4. Callback chỉ cập nhật thông báo, **không tự khởi chạy recorder** vì context màn hình có thể đã thay đổi.
5. Lượt user bấm Ghi âm tiếp theo kiểm tra quyền lại, không tin trạng thái cũ.

### Điều code chưa thực hiện

- Chưa tạo MediaRecorder/AudioRecord, chưa xử lý lifecycle microphone và audio file.
- Chưa phân biệt lần từ chối đầu tiên với trạng thái mà hệ điều hành không hiển thị prompt nữa; sản phẩm phải bổ sung UX **Settings** có điều kiện theo hành động của user.
- Chưa có chính sách thông báo âm thanh sẽ được lưu ở đâu, bao lâu và upload cho ai.
- Chưa test trường hợp một app khác chiếm microphone, audio focus hoặc phần cứng không có.
- Chưa quản lý session/account generation khi callback về trễ.

**Điều kiện chạy:** project có Jetpack Compose Material 3, AndroidX Activity Compose, Core/Kotlin dependencies thích hợp và Manifest khai báo RECORD_AUDIO. Nếu một component dùng thực sự phải chạy microphone sau callback, cần kiểm tra lại permission và intent ngay thời điểm bắt đầu recorder.

## 14. Android: rationale và permission bị từ chối nhiều lần

Một flow an toàn:

~~~text
User bấm Chụp ảnh
  → quyền đã có? mở camera theo intent hiện hành
  → quyền chưa có? giải thích tác dụng và fallback
     → user chọn Để sau? không request
     → user chọn Tiếp tục? xin quyền hệ thống nếu phù hợp
        → Granted: cho tiếp tục nếu màn hình/owner vẫn đúng
        → Denied: giữ nhập ghi chú/chọn ảnh, không loop
~~~

Android `ActivityCompat.shouldShowRequestPermissionRationale(activity, permission)` hỗ trợ đánh giá khi nào nên giải thích rõ vì sao cần quyền. Nhưng:

- **false không đủ chứng minh** đây là lần đầu hay “từ chối vĩnh viễn”.
- Không dựa vào kết quả này để ép request liên tục.
- Nếu app đã từng xin và người dùng không thể cấp qua prompt nữa, nên có lựa chọn mở phần cài đặt của app khi họ **chủ động** cần tính năng.
- Người dùng có thể thay quyền trong Settings; luôn check lại khi họ quay về.

### Mở App Settings theo hành động người dùng

~~~kotlin
import android.content.Intent
import android.net.Uri
import android.provider.Settings

fun openThisAppsSettings(context: Context) {
    val intent = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
        Uri.parse("package:" + context.packageName)
    )
    context.startActivity(intent)
}
~~~

**Đây là lối điều hướng, không phải API cấp quyền.** Cần import android.content.Context, kiểm tra khả năng xử lý Intent tùy môi trường, có nút user bấm rõ ràng và recheck quyền khi app resume. Không khẳng định mở Settings đồng nghĩa người dùng đã đồng ý.

## 15. Android Photo Picker: chọn ảnh mà không xin cả thư viện

Một ứng dụng chỉ cần người dùng chọn **một ảnh hiện trường** thường không cần READ_MEDIA_IMAGES/READ_EXTERNAL_STORAGE rộng nếu dùng **system photo picker**.

~~~kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text

@Composable
fun AttachPhotoButton(
    onSelected: (Uri) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) onSelected(uri)
    }

    Button(onClick = {
        picker.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }) {
        Text("Chọn ảnh hiện trường")
    }
}
~~~

**Ý nghĩa:** người dùng chủ động chọn một item. App được truy cập item qua URI grant do hệ thống cấp, không phải toàn bộ ảnh trên thiết bị.

### Xử lý URI sau khi chọn

- URI có thể là `content://`, không phải file path mà app tự đọc trực tiếp.
- Dùng ContentResolver/stream theo grant để đọc, không giả định có một đường dẫn filesystem ổn định.
- Nếu cần đính kèm offline lâu dài, sao chép/nén vào kho riêng được bảo vệ theo business policy hoặc quản lý persistent URI permissions khi contract cho phép.
- Không tin permission URI còn vĩnh viễn sau process death/thiết bị khởi động lại.
- Không upload ảnh ngay khi picker trả URI nếu user chưa xác nhận lưu/gửi và chính sách riêng tư yêu cầu bước khác.
- Dọn các file đã copy khi user hủy phiếu theo retention policy.
- Nếu người dùng không chọn ảnh, giữ form bình thường.

### Android 14+: Selected Photos Access

Nếu sản phẩm **tự triển khai gallery picker** và cần quyền đọc media rộng, Android 14 (API 34) đưa ra **Selected Photos Access**, gồm permission `READ_MEDIA_VISUAL_USER_SELECTED` trong những cấu hình liên quan. Cần xử lý trạng thái chỉ được xem một tập media, cho phép chọn lại và tránh suy được toàn thư viện khi người dùng chỉ chọn vài ảnh.

- Android 13+ có `READ_MEDIA_IMAGES`/`READ_MEDIA_VIDEO` cho các use case đọc media rộng theo API.
- Android 14+ có Selected Photos Access và compatibility behavior theo target SDK.
- Một số grant có thể thay đổi khi app background; phải kiểm tra lại trước đọc.
- **Ưu tiên Photo Picker** nếu use case chỉ cần người dùng chọn item, nhằm tránh phần lớn độ phức tạp của permission media.

Chi tiết API/Manifest cần đối chiếu target SDK và Android Developer docs ở phần tham khảo, không sao chép một manifest cho mọi API level.

## 16. Android: Storage Access Framework cho tệp PDF

Khi người dùng bấm “Đính kèm báo cáo PDF”, có thể dùng `ActivityResultContracts.OpenDocument` hoặc ACTION_OPEN_DOCUMENT:

~~~kotlin
val openPdf = rememberLauncherForActivityResult(
    contract = ActivityResultContracts.OpenDocument()
) { uri: Uri? ->
    if (uri != null) {
        // Đọc qua ContentResolver theo URI grant.
        // Copy vào app-private storage nếu cần lâu dài
        // và policy của ứng dụng cho phép.
    }
}

Button(onClick = {
    openPdf.launch(arrayOf("application/pdf"))
}) {
    Text("Đính kèm PDF")
}
~~~

**Đoạn code đặt trong một Composable** có imports Compose/ActivityResult/Uri phù hợp.

Với URI từ ACTION_OPEN_DOCUMENT, app có thể cần/được phép gọi `takePersistableUriPermission` theo grant flags và provider contract nếu cần lưu quyền lâu dài; không suy mọi picker hoặc URI đều hỗ trợ persisting. Nếu provider xóa tệp hoặc quyền bị thu hồi, app phải xử lý lỗi.

**Không xin quyền đọc toàn bộ external storage chỉ để người dùng đính kèm một tệp PDF.**

## 17. Android location: coarse, fine và one-time

Với nút **“Gắn vị trí hiện tại”**:

1. Xác định mục tiêu cần **vùng gần đúng** hay **tọa độ chi tiết**.
2. Chỉ xin foreground location phù hợp khi user bấm nút.
3. Trên Android 12+, người dùng có thể chọn **approximate** dù app mong precise.
4. Kiểm tra `ACCESS_COARSE_LOCATION` và `ACCESS_FINE_LOCATION` riêng theo khả năng.
5. Nếu chỉ có approximate, tiếp tục với vị trí ước lượng khi nghiệp vụ chấp nhận; nếu yêu cầu chính xác là bắt buộc thì giải thích vì sao, không tự ép.
6. Có lựa chọn nhập địa chỉ/ghim trên bản đồ.
7. Nếu location services tắt, yêu cầu OS permission không tự bật GPS.
8. Dừng tracking khi thao tác kết thúc; không biến một lần gắn vị trí thành thu thập liên tục.

### Snippet đánh giá mức quyền

~~~kotlin
val hasFine = ContextCompat.checkSelfPermission(
    context,
    Manifest.permission.ACCESS_FINE_LOCATION
) == PackageManager.PERMISSION_GRANTED

val hasCoarse = ContextCompat.checkSelfPermission(
    context,
    Manifest.permission.ACCESS_COARSE_LOCATION
) == PackageManager.PERMISSION_GRANTED

val mode = when {
    hasFine -> "Có thể yêu cầu vị trí chính xác"
    hasCoarse -> "Chỉ có vị trí gần đúng"
    else -> "Chưa có quyền vị trí"
}
~~~

**Chưa đồng nghĩa có tọa độ:** OS vẫn có thể không cung cấp location vì thiết bị, dịch vụ, signal, deadline hoặc chính sách khác. Trong trường hợp app xin fine trên Android 12+, cần thực hiện luồng permission đúng theo API/platform (thường yêu cầu coarse và fine cùng nhau) và phải xử lý trường hợp user chỉ cấp coarse.

### One-time và auto-reset

Trên Android có cơ chế cấp một lần cho một số quyền nhạy cảm và tự thu hồi khi không dùng trong thời gian phù hợp. **Không giữ biến granted trong local DB như quyền bất biến**. Mỗi lần app mở tính năng phải kiểm tra lại và dừng truy cập đúng thời điểm.

## 18. Android background location là một yêu cầu cao hơn

Quyền **foreground location** không tự cấp quyền theo dõi khi app không được sử dụng. Với Android 10+ background location có permission riêng và Android 11+ có quy tắc luồng xin theo từng bước; không được thiết kế request cả foreground và background trong một dialog rồi coi đã cấp tất cả.

Một quy trình sản phẩm khi thực sự cần background:

1. Giải thích trong UX **tính năng cốt lõi** nào cần cập nhật khi app không dùng.
2. Trước tiên chứng minh tính năng foreground hoạt động và được user chọn.
3. Chỉ xin background khi user bật chế độ tương ứng; tuân Android version-specific flow và có thể phải đưa người dùng đến Settings.
4. Nêu tần suất và cách tắt tracking.
5. Xác minh chính sách Google Play/OS, foreground service type và giới hạn năng lượng theo use case.
6. Có lựa chọn chỉ cập nhật khi app mở nếu phù hợp.
7. Khi quyền bị đổi/revoked, ngừng tác vụ và bảo vệ dữ liệu đã thu.

**Không dùng quyền Always/background chỉ để điền một tọa độ lên phiếu một lần.** Đây là yêu cầu vượt phạm vi và ảnh hưởng lớn tới sự tin cậy.

## 19. Android notification permission đúng lúc

Từ Android 13 (API 33), `POST_NOTIFICATIONS` là runtime permission đối với nhiều thông báo không được miễn trừ. Với app nhắc lịch, thời điểm phù hợp thường là **khi người dùng bật “Nhắc tôi về phiếu này”** và đã biết lợi ích.

### Thiết kế tính năng

- Trước khi bật nhắc: cho người dùng xem loại nhắc, tần suất và cách tắt.
- Nếu OS cần runtime permission: hỏi khi user xác nhận bật.
- Nếu từ chối: vẫn hiển thị lịch trong app và giải thích rằng thông báo ngoài app có thể không xuất hiện.
- Không tự hiện lại permission prompt khi người dùng chỉ mở màn hình lịch.
- Tách **khả năng gửi/hiện OS notification** với **trạng thái đăng ký token push** và **cấu hình notification channel**; chúng không phải một Boolean.
- Target SDK/OS có thể ảnh hưởng ai quyết định lúc dialog xuất hiện, nhất là app cũ target API 32 hoặc thấp hơn.

### Snippet theo API level

~~~kotlin
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
    val granted = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.POST_NOTIFICATIONS
    ) == PackageManager.PERMISSION_GRANTED

    if (!granted) {
        // Sau hành động bật nhắc và giải thích rõ:
        permissionLauncher.launch(
            Manifest.permission.POST_NOTIFICATIONS
        )
    }
}
~~~

**Điều kiện:** Manifest khai báo POST_NOTIFICATIONS, permissionLauncher đã đăng ký với RequestPermission, target SDK được kiểm tra và code nằm trong event handler hợp lệ, không ở recomposition. Trên OS cũ hơn, không gửi request runtime cho một permission không thuộc luồng tương ứng; vẫn phải xét notification settings/channels.

### Tác vụ nền và foreground service

`POST_NOTIFICATIONS` và quyền chạy foreground service không phải một thứ. Một số quy tắc về FGS/hiển thị notification có ngoại lệ và giới hạn phiên bản. Không dùng “cho phép thông báo” làm điều kiện tự động theo dõi GPS/microphone trong nền.
## 20. iOS: usage description là phần của trải nghiệm người dùng

Trên iOS, những API truy cập dữ liệu/thiết bị nhạy cảm yêu cầu usage-description keys trong **Info.plist**. Hệ điều hành có thể dùng chuỗi này trong permission alert; một số API sẽ không hoạt động hoặc khiến app bị chấm dứt khi thiếu key bắt buộc.

| Tác vụ | Key liên quan | Lời giải thích phù hợp |
|---|---|---|
| Chụp ảnh bằng camera trong app | NSCameraUsageDescription | Chụp ảnh hiện trạng để đính kèm phiếu |
| Ghi âm qua microphone | NSMicrophoneUsageDescription | Ghi lời mô tả thay cho nhập văn bản |
| Vị trí khi app được sử dụng | NSLocationWhenInUseUsageDescription | Điền tọa độ khi nhân viên yêu cầu |
| Location Always nếu thực sự cần | NSLocationAlwaysAndWhenInUseUsageDescription cùng các key áp dụng | Nêu chức năng nền, lý do và cách tắt |
| PhotoKit đọc/thao tác thư viện theo API | NSPhotoLibraryUsageDescription | Nêu phạm vi truy cập ảnh và mục đích |
| Chỉ thêm media vào thư viện theo API cho phép | NSPhotoLibraryAddUsageDescription | Nêu lý do lưu ảnh vào thư viện |
| Temporary full accuracy location | NSLocationTemporaryUsageDescriptionDictionary | Mô tả purpose key tương ứng |

**Không phải cứ dùng PhotosPicker là phải yêu cầu quyền đọc thư viện.** Với picker hệ thống, người dùng trao quyền cho chính item họ chọn; cần phân biệt điều này với việc dùng PhotoKit để duyệt toàn bộ library.

### Ví dụ Info.plist cho tính năng camera và microphone

~~~xml
<key>NSCameraUsageDescription</key>
<string>Chụp ảnh hiện trạng để đính kèm phiếu bảo trì.</string>
<key>NSMicrophoneUsageDescription</key>
<string>Ghi âm lời mô tả thiết bị khi bạn chọn Ghi âm.</string>
<key>NSLocationWhenInUseUsageDescription</key>
<string>Điền vị trí hiện tại vào phiếu khi bạn chọn Gắn vị trí.</string>
~~~

**Ví dụ chỉ khai báo những chức năng có trong sản phẩm.** Đường dẫn Info.plist và cách cấu hình usage descriptions có thể hiển thị qua Xcode Target Settings; cần kiểm tra localized strings nếu hỗ trợ nhiều ngôn ngữ. Một chuỗi đúng kỹ thuật nhưng khác hành vi thực (ví dụ nói chỉ dùng foreground nhưng SDK lại theo dõi nền) vẫn là lỗi về riêng tư.

### Permission description không thay privacy notice

Info.plist cho biết **tại sao xin API của OS**. Sản phẩm vẫn cần giải thích về server upload, thời gian lưu giữ, ai có thể xem ảnh và cách xóa theo chính sách nếu những xử lý đó xảy ra.

## 21. SwiftUI: chọn ảnh với PhotosPicker mà không xin toàn bộ thư viện

Khi người dùng bấm “Chọn ảnh hiện trạng”, dùng SwiftUI **PhotosPicker** nếu deployment target hỗ trợ.

~~~swift
import PhotosUI
import SwiftUI

struct AttachExistingPhotoView: View {
    @State private var selectedItem: PhotosPickerItem?

    var body: some View {
        PhotosPicker(
            selection: $selectedItem,
            matching: .images
        ) {
            Label(
                "Chọn ảnh hiện trường",
                systemImage: "photo"
            )
        }
    }
}
~~~

`PhotosPicker` hiển thị picker hệ thống; người dùng cấp quyền đối với những item họ chọn, **không cần PhotoKit authorization để lựa chọn này hoạt động**.

### Khi đã chọn ảnh, cần làm gì?

- Nhận `PhotosPickerItem` và tải dữ liệu được chọn bằng `loadTransferable(...)` theo kiểu phù hợp.
- Thực hiện decode/resize ảnh lớn ngoài các thao tác gây khóa UI; không giữ nhiều ảnh gốc trong RAM nếu không cần.
- Lưu vào kho ứng dụng nếu nháp offline cần giữ ảnh lâu, theo quyền/retention policy.
- Không tự upload ngay khi selection thay đổi nếu người dùng còn cần xác nhận phiếu.
- Khi item không còn truy cập được, thông báo chọn lại; không tự xin cả thư viện để che lỗi.
- Nếu người dùng bấm Cancel, giữ bản nháp và các tệp đã lưu hợp lệ khác.

**Điều kiện:** cần SwiftUI/PhotosUI và deployment target hỗ trợ PhotosPicker. Đoạn code minh họa lựa chọn, chưa có xử lý dữ liệu ảnh, quota, upload hay lifecycle file.

### Phân biệt với PhotoKit authorization

Nếu app là trình quản lý thư viện ảnh và thật sự cần liệt kê các assets qua PhotoKit, iOS hỗ trợ quyền đọc/ghi với trạng thái **limited** trong các phiên bản phù hợp. Limited nghĩa là app chỉ xem được một tập assets, không phải toàn bộ thư viện. Người dùng có thể đổi tập ảnh đã chọn; UI phải phản ánh phạm vi thực tế.

**Không tự suy limited = denied** và cũng không suy limited = authorized toàn bộ. Với tính năng chỉ chọn ảnh đính kèm, picker thường là giải pháp đơn giản hơn.

## 22. iOS AVFoundation: xin quyền camera sau hành động Chụp ảnh

Một màn hình chụp ảnh bằng **camera trực tiếp trong ứng dụng** có thể kiểm tra `AVCaptureDevice.authorizationStatus(for: .video)` rồi xin quyền nếu `.notDetermined`.

~~~swift
import AVFoundation
import SwiftUI

struct CameraPermissionView: View {
    let onOpenCamera: () -> Void
    let onSelectExistingPhoto: () -> Void

    @State private var message = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(
                "Chụp ảnh thiết bị cho phiếu đang tạo. " +
                "Bạn cũng có thể chọn ảnh đã lưu."
            )

            Button("Chụp ảnh mới") {
                requestCameraForCurrentAction()
            }

            Button("Chọn ảnh đã lưu") {
                onSelectExistingPhoto()
            }

            if !message.isEmpty {
                Text(message)
            }
        }
    }

    @MainActor
    private func requestCameraForCurrentAction() {
        switch AVCaptureDevice.authorizationStatus(
            for: .video
        ) {
        case .authorized:
            onOpenCamera()

        case .notDetermined:
            Task {
                let granted =
                    await AVCaptureDevice.requestAccess(
                        for: .video
                    )
                message = granted
                    ? "Đã cấp quyền. Chọn Chụp ảnh mới để tiếp tục."
                    : "Chưa có quyền camera; có thể chọn ảnh cũ."
            }

        case .denied:
            message = (
                "Camera đang bị từ chối. Có thể chọn " +
                "ảnh đã lưu hoặc thay quyền trong Cài đặt."
            )

        case .restricted:
            message = (
                "Camera bị giới hạn bởi thiết bị hoặc " +
                "chính sách quản lý. Hãy chọn ảnh có sẵn."
            )

        @unknown default:
            message = "Không xác định được quyền camera."
        }
    }
}
~~~

### Vì sao không tự chụp ảnh trong callback?

Callback trả granted **không chứng minh ý định hiện tại vẫn còn**. Nếu người dùng đã rời màn hình, đổi phiếu hay logout trong lúc OS alert hiển thị, app không nên tự mở camera/upload. Ví dụ trên đặt thông báo và yêu cầu user chủ động chọn Chụp ảnh lần nữa; một app cần auto-continue phải dùng request identity/screen lifecycle guard phù hợp.

### Chú ý khi tích hợp

- Cần `NSCameraUsageDescription` đúng mục đích.
- `AVCaptureDevice.requestAccess(for: .video)` bất đồng bộ; không gọi liên tục ở thân `body`.
- Quyền granted không đảm bảo camera available hoặc capture session không lỗi.
- Khi `.denied`/`.restricted`, không giả định gọi requestAccess nhiều lần sẽ hiện system prompt.
- Mở Settings nếu user chủ động muốn thay quyền; giữ lựa chọn PhotosPicker.
- Nếu cần microphone khi quay video có tiếng, cần xem cả **quyền microphone** và usage description liên quan.
- Khi app bị background/revocation, dừng session/preview theo lifecycle và quy định nền tảng.

Đây là ví dụ UI quyền, **chưa tạo `AVCaptureSession`** hoặc lưu ảnh.

## 23. iOS microphone: cho phép ghi âm khác quyền phát lại

Với ghi chú bằng giọng nói, iOS cần mô tả microphone nếu app trực tiếp thu âm. API khác nhau theo phiên bản SDK, ví dụ:

- `AVAudioApplication.requestRecordPermission()` ở những SDK/iOS hỗ trợ.
- `AVAudioSession.sharedInstance().requestRecordPermission(...)` trong các dự án/phiên bản cũ phù hợp, với lưu ý API hiện đại và deprecation.

### Flow nên xây

~~~text
User bấm Ghi âm
  → Giải thích thu âm cho phiếu đang tạo
  → Đọc quyền thu âm hiện tại
     → Đã cho phép: kiểm tra account/screen/recorder availability
     → Chưa xác định: xin quyền microphone qua API phù hợp
     → Từ chối: cho gõ ghi chú, tùy chọn Settings
  → Khi được cấp và user vẫn muốn ghi:
       cấu hình audio session
       bắt đầu ghi
       hiển thị đang thu âm và nút Dừng
  → Dừng ghi khi kết thúc, rời màn hình hoặc OS chặn
~~~

**Không yêu cầu microphone chỉ để phát lại một file âm thanh**. Các API playback và capture có yêu cầu khác nhau; không dùng một permission chung cho mọi chức năng audio.

### Bảo vệ nội dung âm thanh

- Chỉ giữ file trong phạm vi storage/quyền được phép.
- Người dùng biết lúc nào đang ghi; có nút dừng/xóa.
- Không âm thầm tiếp tục ghi khi app background nếu tính năng không được thiết kế/cho phép.
- Chỉ upload khi user xác nhận và account có quyền.
- Dọn file nháp/hủy theo retention policy; không đưa âm thanh vào analytics hoặc HTTP logs.

## 24. iOS Core Location: xin When In Use sau nút Gắn vị trí

Dùng **`CLLocationManager.requestWhenInUseAuthorization()`** khi người dùng thật sự muốn lấy vị trí hiện tại, không tự xin khi mở bản đồ hay khi app launch.

### Chuỗi xử lý

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as SwiftUI View
    participant LM as CLLocationManager
    participant OS as iOS
    U->>UI: Bấm "Gắn vị trí hiện tại"
    UI->>LM: Kiểm tra authorizationStatus
    alt Chưa quyết định
        UI->>LM: requestWhenInUseAuthorization
        LM->>OS: Hiện prompt có usage description
        OS-->>LM: Quyết định
        LM-->>UI: didChangeAuthorization
    else Đã cấp
        LM-->>UI: Có thể yêu cầu vị trí khi điều kiện đúng
    else Từ chối/giới hạn
        LM-->>UI: Fallback nhập địa chỉ
    end
~~~

### Đoạn coordinator minh họa

~~~swift
import CoreLocation
import Foundation

final class LocationPermissionOwner:
    NSObject, CLLocationManagerDelegate {

    private let manager = CLLocationManager()

    override init() {
        super.init()
        manager.delegate = self
    }

    func userTappedUseCurrentLocation() {
        switch manager.authorizationStatus {
        case .notDetermined:
            manager.requestWhenInUseAuthorization()

        case .authorizedWhenInUse, .authorizedAlways:
            // Khi user intent còn hợp lệ, requestLocation()
            // và xử lý delegate trả về tọa độ / lỗi.
            break

        case .denied:
            // Đưa lựa chọn nhập địa chỉ hoặc Cài đặt.
            break

        case .restricted:
            // Không giả định người dùng có thể tự đổi quyền.
            break

        @unknown default:
            break
        }
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        // Cập nhật view state theo status mới.
        // Không tự gắn vị trí nếu màn hình đã thay đổi.
    }
}
~~~

**Điều kiện:** đối với các phiên bản Core Location phù hợp (delegate API hiện đại), chạy coordinator/manager trên executor/luồng thích hợp và xử lý `didUpdateLocations`/`didFailWithError` khi thật sự gọi `requestLocation`. Đây chưa phải implementation lấy tọa độ hoàn chỉnh.

### Độ chính xác và quyền một lần

- iOS hỗ trợ **reduced accuracy** trong các phiên bản phù hợp. Kiểm tra `accuracyAuthorization` và dùng dữ liệu gần đúng nếu bài toán cho phép.
- Nếu người dùng chọn cấp **Allow Once**, quyền có thể hết hiệu lực sau phiên sử dụng; không lưu một Boolean “đã cho phép mãi mãi”.
- Nếu cần vị trí độ chính xác cao chỉ tạm thời, iOS có luồng temporary full accuracy theo purpose key đã khai báo; không sử dụng để gây áp lực hoặc xin chính xác khi không cần.
- Dịch vụ định vị có thể bị tắt ở mức thiết bị; OS permission granted không chứng minh sẽ nhận được vị trí.
- Nếu người dùng từ chối, địa chỉ thủ công vẫn có thể là dữ liệu hợp lệ cho phiếu.

### Background/Always không phải When In Use

`requestAlwaysAuthorization` và quyền Always có thêm yêu cầu Info.plist, hành vi prompt nhiều giai đoạn và quy tắc background/capability. **Chỉ xin mức này khi tính năng thực sự đòi truy cập vị trí khi người dùng không sử dụng app**, có giải thích trung thực và cách tắt. Không yêu cầu Always chỉ để gắn vị trí một lần.

## 25. iOS notification: xin khi người dùng bật nhắc lịch

Thông báo nhắc lịch có thể không phải chức năng thiết yếu khi user mới cài app. Một luồng phù hợp:

1. Nhân viên đặt lịch kiểm tra phiếu cụ thể.
2. UI hỏi có muốn nhận nhắc trước giờ hẹn không, nêu cách tắt.
3. Khi user chọn **Bật nhắc**, đọc notification settings.
4. Nếu chưa xác định, gọi `UNUserNotificationCenter.requestAuthorization`.
5. Nếu đã denied, không lặp dialog, cung cấp tùy chọn Settings khi user muốn.
6. Nếu đã authorized/provisional theo options phù hợp, thực hiện lên lịch theo policy.
7. Nếu từ chối, vẫn hiển thị lịch trong app.

### Ví dụ Swift Concurrency

~~~swift
import UserNotifications

func requestReminderPermissionForUserAction() async
    -> Bool {

    let center = UNUserNotificationCenter.current()
    let settings = await center.notificationSettings()

    switch settings.authorizationStatus {
    case .authorized:
        return true

    case .notDetermined:
        do {
            return try await center.requestAuthorization(
                options: [.alert, .sound, .badge]
            )
        } catch {
            return false
        }

    case .provisional:
        // Có quyền thông báo tạm/ít gây chú ý
        // theo khả năng OS và options.
        return true

    case .denied:
        return false

    case .ephemeral:
        // Trạng thái đặc biệt theo môi trường hỗ trợ.
        return true

    @unknown default:
        return false
    }
}
~~~

**Điều kiện:** gọi hàm sau hành động user **Bật nhắc**, không tự gọi từ app initialization. `Bool` trên chỉ minh họa có thể tiếp tục tính năng theo chính sách thông báo; với sản phẩm thật cần model chi tiết loại notification, settings, thời gian đăng ký remote push và hành vi khi OS thay đổi.

### Notification không giống quyền tạo lịch hay gửi push

- Notification authorization điều khiển tương tác như alert/sound/badge.
- Đăng ký remote push, device token, backend subscription và notification content là các bước khác.
- Người dùng có thể cho phép loại thông báo này nhưng tắt một số options.
- Provisional/ephemeral có semantics riêng theo khả năng hệ thống, không giả định mọi thông báo đều hiện popup.
- App phải có kênh xem lịch/tác vụ quan trọng **trong ứng dụng** nếu người dùng không cho notifications.

## 26. iOS Settings: hướng dẫn đúng lúc, không ép mở

Với `.denied`, người dùng có thể tự đổi quyền trong Settings. Một button do họ chủ động nhấn:

~~~swift
import SwiftUI
import UIKit

struct PermissionSettingsButton: View {
    @Environment(\.openURL) private var openURL

    var body: some View {
        Button("Mở Cài đặt ứng dụng") {
            guard let url = URL(
                string: UIApplication.openSettingsURLString
            ) else {
                return
            }
            openURL(url)
        }
    }
}
~~~

Khi quay lại app, **đọc lại trạng thái thực tế** thay vì giả sử user đã cấp. Với `.restricted`, Settings có thể không thay đổi được do chính sách thiết bị; cung cấp fallback hoặc đường liên hệ quản trị viên nếu liên quan.

**Không tự bật Settings khi user bấm “Để sau”**. Người dùng đang từ chối một quyền tùy chọn, không phải đồng ý thay đổi cấu hình hệ thống.

## 27. iOS Photos limited, location reduced và thiết bị quản lý

Các trạng thái “không toàn quyền” không phải lúc nào cũng có nghĩa “không dùng được tính năng”.

| Trạng thái | Tình huống | Thiết kế |
|---|---|---|
| Photos **limited** (PhotoKit) | Người dùng chỉ cho truy cập một phần ảnh | Hiển thị ảnh đã được cho phép; chọn thêm khi user yêu cầu |
| Photo picker item selection | Người dùng chọn ảnh cụ thể | Chỉ dùng item được chọn, không suy toàn thư viện |
| Location **reduced accuracy** | OS cho vị trí gần đúng | Dùng mức gần đúng hoặc nhập tay nếu cần chính xác |
| Location **Allow Once** | Cho truy cập một lần | Kiểm tra lại vào lần cần tiếp theo |
| `.restricted` | Thiết bị/quản trị hạn chế | Không tạo vòng lặp request, nêu fallback |
| Notification **provisional** | Thông báo có thể được phân phối ít gây chú ý | Không khẳng định đã có alert popup đầy đủ |
| Camera/mic denied | App không được capture trực tiếp | Picker/nhập text, Settings khi user muốn |

Một enterprise/managed device có thể được quản trị viên áp dụng cấu hình hạn chế camera, location hoặc network. **Thấy `.restricted` không được hiểu là người dùng đã bấm Từ chối**; thông báo phải phù hợp.

## 28. “Cấp quyền” và “đang sử dụng cảm biến” là hai thời điểm khác nhau

Ngay cả sau khi người dùng cấp camera/microphone/location:

1. App chỉ bật sensor khi tác vụ cụ thể đang diễn ra và cần thiết.
2. Có UI thể hiện rõ đang ghi/đang định vị.
3. Dừng khi user kết thúc, rời màn hình hoặc điều kiện không còn hợp lệ.
4. Không dùng camera/microphone ở background ngoài use case thật sự hỗ trợ và đã được phép.
5. Không lưu dữ liệu vượt phạm vi mà người dùng dự kiến.
6. Không upload ngay dữ liệu nhạy cảm chỉ vì OS trả granted; xét privacy notice và account authorization.
7. Nếu permission bị revoke giữa chừng, dừng an toàn, xử lý lỗi và báo người dùng.

**Quyền OS là điều kiện cần, không phải một giấy phép vĩnh viễn cho mọi cách thu thập dữ liệu.**

## 29. Những điều SDK bên thứ ba có thể làm sai ngữ cảnh

Một map SDK, scan SDK, analytics SDK hoặc media library có thể:

- Tự yêu cầu quyền khi khởi tạo.
- Khai báo thêm permission qua manifest merge.
- Tự bắt đầu vị trí/camera khi mở một màn hình dù người dùng chưa chọn.
- Gửi dữ liệu sang hệ thống bên thứ ba.
- Lưu cache/thumbnail vượt thời hạn dự kiến.
- Thay cách xin quyền theo phiên bản thư viện.

Vì vậy cần:

1. Kiểm tra merged AndroidManifest hoặc iOS capabilities/Info.plist/Privacy Manifest theo yêu cầu hiện hành.
2. Kiểm soát lifecycle khởi tạo SDK, không để SDK tự prompt khi chưa có ngữ cảnh.
3. Đọc dữ liệu SDK thu thập, gửi, chia sẻ và giữ lại.
4. Đối chiếu khai báo quyền riêng tư của Google Play/App Store với hành vi thực.
5. Test cold start, first-use và denied/restricted với SDK đã tích hợp.
6. Kiểm tra lại sau khi cập nhật SDK/target SDK, không dựa duy nhất vào một lần QA cũ.

**Không thể sửa UX prompt kém chỉ bằng việc thay nút “Allow” thành ngôn ngữ dễ chịu hơn** nếu bản thân SDK vẫn truy cập quá nhiều dữ liệu.
## 30. Permission callback đến muộn: kiểm tra intent và lifecycle

Một tình huống rất thực tế:

~~~text
T0  Nhân viên A mở phiếu #42 và bấm Ghi âm.
T1  App hiển thị Android/iOS permission alert.
T2  Người dùng chuyển sang màn hình khác hoặc app bị background.
T3  Người dùng cấp quyền microphone.
T4  Callback trả granted nhưng phiếu #42 không còn đang mở.
~~~

**Sai:** callback trực tiếp mở recorder và gắn file mới vào phiếu #42 mà không biết người dùng đã rời màn hình.

**Đúng:** kết quả granted cập nhật capability state; thao tác cụ thể chỉ tiếp tục nếu **user intent, screen identity, account và vòng đời** vẫn hợp lệ.

### Intent token/operation identity

Một request user chọn tính năng có thể có:

~~~text
PermissionIntent:
  requestId = req-mic-42-01
  accountId = worker-A
  ticketId = 42
  feature = RECORD_VOICE_NOTE
  screenGeneration = 7
  createdAt = ...
~~~

Đây là model ứng dụng giả định, **không phải API của Android/iOS**.

Khi callback đến:

1. Kiểm tra OS permission hiện tại.
2. So sánh accountId/session generation hiện hành.
3. Kiểm tra phiếu còn mở, chưa bị xóa, user vẫn có quyền ghi nháp.
4. Kiểm tra requestId chưa bị hủy hoặc thay bởi intent mới.
5. Nếu mọi điều kiện phù hợp mới tiếp tục phần việc đã hứa.
6. Nếu không, chỉ cập nhật thông tin quyền; không tạo file/ghi network ngoài ý định.

### Hủy Task/coroutine chưa đủ

Hủy coroutine hoặc Swift Task giúp dừng một số hoạt động, nhưng callback của SDK có thể đã được xếp hàng hoặc request đã hoàn tất. **Guard trên identity trước side effect** là biện pháp bổ sung, không chỉ dựa vào cancellation.

## 31. Quyền thay đổi khi app đang foreground hoặc khi quay lại

Không giả định quyền do app biết tại T0 vẫn còn ở T1.

### Android

- User cấp quyền một lần cho camera/microphone/location trên những phiên bản hỗ trợ.
- User vào Settings và thu hồi quyền.
- OS tự thu hồi một số quyền theo cơ chế không sử dụng.
- User chuyển precise sang approximate location.
- Android selected media access thay đổi, URI cũ không còn dùng được.
- App bị chấm dứt/tạo lại trong lúc một tác vụ đang chờ.

### iOS

- User đổi camera/microphone/location từ Settings.
- Location Allow Once hết hiệu lực theo vòng đời.
- PhotoKit limited selection thay đổi.
- Thiết bị áp quản lý hạn chế.
- App từ background về foreground, View/scene và Task thay đổi.

### Trình tự kiểm tra lại

~~~mermaid
flowchart TD
    A["App foreground hoặc user bấm tính năng"] --> B["Đọc quyền OS hiện tại"]
    B --> C{"Đủ phạm vi dùng API?"}
    C -->|"Có"| D["Kiểm tra intent/phiếu/account"]
    D --> E{"Đúng owner và màn hình?"}
    E -->|"Có"| F["Tiếp tục dùng API, xử lý lỗi runtime"]
    E -->|"Không"| G["Không tạo side effect; cập nhật UI"]
    C -->|"Không"| H["Giải thích/fallback/Settings đúng ngữ cảnh"]
~~~

**Không nên tự bật lại microphone khi app resume** chỉ vì quyền đã có. Có quyền và có ý định ghi âm là hai điều kiện độc lập.

## 32. Offline-first và quyền: dữ liệu local vẫn phải được bảo vệ

Trong một app làm việc ngoại tuyến, người dùng có thể lưu bản nháp trước khi được server xác nhận đồng bộ. Khi xin camera/location/microphone, cần phân biệt:

- **OS permission:** thiết bị cho app truy cập cảm biến.
- **Local data policy:** app có được lưu ảnh/GPS/âm thanh vào bản nháp không.
- **Offline capability:** tài khoản/thiết bị có được tiếp tục thao tác khi không có mạng không.
- **Server authorization:** backend có cho phép upload/đính kèm vào phiếu không.
- **Privacy policy:** dữ liệu sẽ được lưu bao lâu, chia sẻ cho ai và xóa thế nào.

### Ví dụ

~~~text
08:00 User A được server cho phép sửa phiếu #42.
08:10 A mất mạng.
08:15 A cấp microphone để ghi ghi chú cho phiếu.
08:16 App lưu file ghi âm local (theo offline policy).
09:00 Quyền sửa #42 của A bị thu hồi trên server.
09:30 A reconnect.
~~~

App không thể biết việc thu hồi lúc 09:00 khi đang offline. Việc OS đã cấp microphone **không** cho phép bỏ qua server revalidation lúc 09:30. App có thể giữ bản nháp theo retention policy nhưng không được tự upload trái quyền mới.

### Không lưu bí mật quyền sai vị trí

Không ghi token/refresh token vào metadata EXIF, file audio, logs hoặc analytics. Dữ liệu nhạy cảm cần protection/retention theo account. Người dùng B đăng nhập sau A không được xem file GPS/audio/ảnh của A chỉ vì OS permission vẫn granted cho ứng dụng ở cấp device.

## 33. Data minimization sau khi đã có quyền

Một quyền rộng do người dùng cấp **không tạo lý do tự động thu thêm dữ liệu**. Thiết kế nên giới hạn cả trước và sau system prompt.

| Dữ liệu | Thu đúng phạm vi | Sai lầm cần tránh |
|---|---|---|
| Ảnh chụp | Ảnh do user chọn/chụp cho một phiếu | Quét cả thư viện “để tiện đính kèm” |
| GPS | Một lần khi user chọn Gắn vị trí | Track liên tục sau khi đóng phiếu |
| Microphone | Audio trong phiên ghi có điều khiển | Thu âm trong background khi user không biết |
| Notification | Loại/tần suất nhắc user bật | Gửi thông báo quảng cáo ngoài kỳ vọng |
| PDF | Tệp user chọn và xác nhận | Đọc các thư mục không liên quan |
| Device identity | Giá trị thật sự cần vận hành | Thu mã định danh không cần thiết chỉ vì SDK có |

### Quy trình một ảnh hiện trường

1. User chọn tệp/ảnh.
2. App có quyền truy cập đúng selected item.
3. Nếu cần offline, sao chép vào app-private storage có chủ sở hữu và metadata tối thiểu.
4. Bỏ metadata nhạy cảm không cần thiết (ví dụ vị trí EXIF) **nếu** policy sản phẩm cho phép và cần bảo vệ riêng tư.
5. Khi user xác nhận Lưu, tạo local draft/queue phù hợp.
6. Chỉ upload khi account/quyền server hợp lệ và user đã biết hành vi gửi.
7. Dọn file nháp khi hủy hoặc hết retention theo policy.

**Không tự xóa mọi EXIF** nếu nghiệp vụ audit yêu cầu một số metadata và người dùng đã được thông báo; cách tối thiểu hóa phụ thuộc mục đích thực tế.

## 34. Cơ chế từ chối không nên làm mất tiến trình

Một trải nghiệm tốt phải giữ được tác vụ chính nếu một quyền tùy chọn bị từ chối.

### Mô hình giữ bản nháp

~~~text
Phiếu #42:
  noteText = "Cần kiểm tra bộ lọc"
  attachedPhotos = [đã được user chọn]
  requestedGps = false
  voiceNote = none
  draftRevision = 4
  savedRevision = 3
~~~

Khi user bấm Ghi âm rồi từ chối:

- `noteText` không bị xóa.
- `attachedPhotos` không mất.
- UI không chuyển toàn bộ form về trạng thái ban đầu.
- User có thể bấm Nhập ghi chú và tiếp tục.
- Việc xin quyền thất bại **không** được gán thành local save thất bại nếu hai việc độc lập.
- Nếu app đã mở task/stream trước khi nhận permission, phải dừng và cleanup.
- Khi user lưu form, repository vẫn validate và commit đúng revision.

### Không lẫn quyền với trạng thái đăng nhập

Câu “Bạn không có quyền truy cập” là quá mơ hồ. Cần nói:

- “Ứng dụng chưa được phép dùng microphone” khi OS permission denied.
- “Tài khoản hiện tại không được chỉnh phiếu này” khi server authorization denied.
- “Thiết bị chưa có dữ liệu bản nháp” khi offline local cache miss.
- “Không mở được camera” khi hardware/service failure.

Thông báo đúng nguyên nhân giúp user biết phải làm gì, tránh dẫn họ tới Settings khi vấn đề nằm ở tài khoản.

## 35. Accessibility, thiết kế màn hình và thông điệp không ép buộc

Permission prompts là một phần của trải nghiệm thiết kế, đặc biệt đối với người dùng sử dụng TalkBack, VoiceOver, phóng to chữ hoặc thiết bị có màn hình nhỏ.

### Những gì cần làm

- Nội dung giải thích ngắn, chia thành tiêu đề, mục đích và lựa chọn.
- Nút **“Tiếp tục xin quyền”**, **“Để sau”** hoặc một hành động đủ rõ; không dùng hai nút chỉ khác màu.
- Label của icon camera/GPS/microphone phải có accessible text.
- Focus order hợp lý sau khi system permission dialog đóng.
- Dữ liệu đang nhập không mất khi giao diện thay đổi.
- Nếu user từ chối, nhãn trạng thái cập nhật có thể được trình đọc màn hình thông báo mà không spam.
- Nút Settings/fallback vẫn dùng được với Dynamic Type/font scale lớn.
- Dialog không che hoặc khóa vĩnh viễn một tính năng không liên quan.
- Nếu lựa chọn “Để sau” là khả thi, hiển thị nó một cách rõ ràng và không làm user xấu hổ.
- Hỗ trợ RTL/localization nếu sản phẩm cần; không nhét permission explanation vào hình ảnh không có alt text.

### Bảng microcopy theo tình huống

| Trạng thái | Thông điệp ngắn | Hành động |
|---|---|---|
| Chưa dùng camera | Chụp ảnh hiện trạng khi bạn cần. | Chụp / Chọn ảnh cũ |
| Camera denied | Chưa thể dùng camera trong ứng dụng. | Chọn ảnh cũ / Cài đặt |
| Microphone denied | Chưa có quyền ghi âm; bạn vẫn có thể nhập ghi chú. | Nhập văn bản |
| Location approximate | Vị trí gần đúng đã sẵn sàng. | Sử dụng / Nhập địa chỉ |
| Location denied | Không thể tự lấy tọa độ hiện tại. | Nhập địa chỉ |
| Photos limited | Chỉ những ảnh được chọn mới khả dụng. | Chọn thêm ảnh |
| Notifications denied | Sẽ không có thông báo nhắc ngoài ứng dụng theo thiết lập hiện tại. | Xem lịch trong app / Cài đặt |
| Restricted by device | Tính năng bị giới hạn bởi cấu hình thiết bị. | Dùng phương án thay thế |

**Không cố chỉnh sửa nội dung dialog chuẩn do hệ điều hành hiển thị.** App kiểm soát phần giải thích của mình, usage strings/các thông số hệ thống cho phép và cách xử lý kết quả — không kiểm soát toàn bộ màn hình OS.

## 36. Observability không được trở thành thu thập dữ liệu nhạy cảm

Để biết luồng quyền có gây cản trở, đội ngũ có thể đo những sự kiện tổng quát:

~~~text
feature_intent_opened: CAMERA_ATTACHMENT
context_explanation_shown
user_chose_fallback: PICK_EXISTING_PHOTO
os_permission_result: DENIED
feature_completed_via_fallback
~~~

**Đây là taxonomy sự kiện minh họa.** Không nên tự động ghi ID phiếu, địa chỉ GPS, tên ảnh, giọng nói, token, device identifier không cần thiết hoặc thông tin cá nhân vào analytics chỉ để đo permission funnel.

### Những phép đo có ích

- Tỷ lệ chọn các tính năng cần quyền.
- Số lần user chọn fallback mà vẫn hoàn tất phiếu.
- Tần suất request trùng hoặc prompt quá sớm.
- Tỷ lệ OS-denied so với lỗi phần cứng và lỗi backend.
- Số lần callback đến sau khi screen/account generation thay đổi.
- Tỷ lệ phiếu lưu thành công sau khi người dùng từ chối quyền tùy chọn.
- Lỗi khi quyền bị thu hồi giữa một tác vụ.
- Tác động tới accessibility và độ ổn định.

**Không tối ưu chỉ để tăng tỷ lệ Allow.** Mục tiêu đúng là người dùng hiểu lựa chọn, hoàn thành tác vụ cần thiết và dữ liệu được bảo vệ. Một tỷ lệ từ chối cao có thể phản ánh việc sản phẩm đang yêu cầu vượt quá nhu cầu.
## 37. Ma trận kiểm thử quyền theo ngữ cảnh

Các ca dưới đây là **kế hoạch kiểm thử**, không phải kết quả đã chạy. Các giá trị API/version cần đối chiếu build, minSdk/targetSdk, deployment target và thiết bị đang kiểm tra.

| ID | Điều kiện hoặc hành động | Kết quả mong đợi |
|---|---|---|
| PR-01 | Mở app lần đầu không chọn tính năng nhạy cảm | Không hiện hàng loạt permission prompts |
| PR-02 | User chỉ gõ ghi chú văn bản | Không xin camera/mic/location |
| PR-03 | Bấm Chọn ảnh trên Android | Dùng Photo Picker khi phù hợp, không xin broad media |
| PR-04 | Android Photo Picker cancel | Giữ form, không thêm ảnh |
| PR-05 | Android chọn một ảnh | Chỉ dùng URI/item được cấp |
| PR-06 | URI selected item không còn đọc được | Báo chọn lại, không tự xin cả thư viện |
| PR-07 | Android OpenDocument chọn PDF | Đọc bằng ContentResolver theo URI grant |
| PR-08 | Cần URI qua process restart | Persistence/copy phù hợp contract; xử lý khi grant không còn |
| PR-09 | Android custom gallery trên API 34+ | Xử lý Selected Photos Access/permission reselect |
| PR-10 | Android partial media access rồi app background | Không suy grant full tồn tại mãi |
| PR-11 | iOS PhotosPicker chọn một ảnh | Không đòi PhotoKit full library authorization |
| PR-12 | iOS PhotosPicker cancel | Giữ draft, không phát upload |
| PR-13 | iOS PhotoKit status limited | Chỉ hiển thị asset được phép, không coi như full |
| PR-14 | User bấm Chụp ảnh, camera chưa cấp | Giải thích ngắn rồi mới system prompt |
| PR-15 | Camera đã được cấp | Kiểm tra intent/owner/hardware trước khi mở |
| PR-16 | Camera denied | Chọn ảnh có sẵn vẫn hoạt động |
| PR-17 | Camera restricted/MDM | Không vòng lặp xin, fallback phù hợp |
| PR-18 | Android CAMERA chưa khai báo nhưng app dùng camera trực tiếp | Test manifest/config phát hiện thiếu |
| PR-19 | iOS thiếu NSCameraUsageDescription | Build/QA phát hiện trước release |
| PR-20 | iOS usage string nói sai mục đích | Phát hiện copy/microcopy không nhất quán |
| PR-21 | User bấm Ghi âm, mic chưa cấp | Lời giải thích + lời mời OS đúng thời điểm |
| PR-22 | User từ chối microphone | Vẫn nhập text được và không mất draft |
| PR-23 | Mic granted rồi user rời màn hình trước callback | Không tự bật recorder/ghi file |
| PR-24 | Mic revoked giữa một phiên ghi | Dừng/cleanup an toàn, không crash |
| PR-25 | App cố gọi media API khi OS permission vừa bị thu hồi | Xử lý lỗi/SecurityException, không loop |
| PR-26 | Android nên hiển thị rationale | Có lời giải thích/fallback, không ép |
| PR-27 | Android rationale API trả false trước lần đầu | Không kết luận “bị từ chối vĩnh viễn” |
| PR-28 | Android từ chối lặp, dialog không hiện | Không spam, Settings khi user chủ động |
| PR-29 | iOS denied sau lần request | Không gọi request liên tục như thể dialog sẽ hiện lại |
| PR-30 | iOS restricted | Phân biệt denied, không hứa Settings chắc khắc phục |
| PR-31 | Android foreground location chỉ cần coarse | Không tự xin fine không cần thiết |
| PR-32 | Android user chỉ cấp approximate | Hoàn thành bằng gần đúng hoặc nhập địa chỉ |
| PR-33 | Android fine không có nhưng coarse có | Không truy cập API như thể đã có precise |
| PR-34 | Location services tắt ở thiết bị | Không gán là permission denied, có fallback |
| PR-35 | iOS location Allow Once | Kiểm tra lại vào lượt dùng sau |
| PR-36 | iOS reduced location accuracy | Có UX phù hợp, không tự xin full accuracy |
| PR-37 | User chỉ mở bản đồ bằng địa chỉ nhập | Không tự xin vị trí hiện tại |
| PR-38 | User cần vị trí foreground một lần | Không yêu cầu background/Always |
| PR-39 | Android request background location API 30+ | Tách luồng foreground/background theo OS |
| PR-40 | iOS request Always | Có usage strings đúng, purpose thật và user choice |
| PR-41 | Android API 33+ bật nhắc lần đầu | Request POST_NOTIFICATIONS ở ngữ cảnh phù hợp |
| PR-42 | Android target SDK cũ | Test thời điểm OS quyết định prompt theo target |
| PR-43 | iOS notification notDetermined | Prompt khi user bật nhắc, không lúc app launch |
| PR-44 | Notifications denied | Lịch và task vẫn xem được trong app |
| PR-45 | Notifications provisional | Không tự hứa alert/sound như full authorization |
| PR-46 | User không cho notification nhưng server vẫn gửi push | UX/backend subscription xử lý theo policy |
| PR-47 | User bấm Để sau trên rationale | Không gọi OS request và không chặn form |
| PR-48 | User bấm mở Settings rồi không đổi quyền | Recheck, giữ fallback |
| PR-49 | User đổi quyền trong Settings | App resume đọc trạng thái mới |
| PR-50 | OS permission granted nhưng camera không có | Báo lỗi phần cứng riêng |
| PR-51 | OS camera granted nhưng backend cấm upload | Chặn upload theo server authorization |
| PR-52 | User A logout khi permission callback chờ | Không gắn dữ liệu A vào account B |
| PR-53 | User B login trên cùng device | DB/file/queue của A không bị lộ qua B |
| PR-54 | Offline và OS cho microphone | Lưu draft cục bộ nếu policy cho phép, không báo synced |
| PR-55 | Offline rồi backend revoke quyền của A | Revalidate khi online, không tự gửi upload trái quyền |
| PR-56 | Thiết bị quay ngang/multiwindow lúc dialog | Không mất form/intent state, không prompt trùng |
| PR-57 | Process death khi đang mở picker | Khôi phục theo contract; không tự chèn file giả |
| PR-58 | VoiceOver/TalkBack đọc rationale | Đọc đủ mục đích và lựa chọn từ chối |
| PR-59 | Dynamic Type/font scale lớn | Không cắt nội dung và nút fallback |
| PR-60 | SDK bên thứ ba khởi tạo màn hình đầu | Không tự prompt quyền nhạy cảm trái ngữ cảnh |
| PR-61 | Merged manifest phát sinh permission không dùng | Phát hiện/loại bỏ hoặc giải trình theo chức năng |
| PR-62 | Analytics của permission flow | Không log GPS/token/ảnh/audio/phiếu thật |
| PR-63 | User hủy một phiếu có ảnh local | Xử lý retention/cleanup tệp theo policy |
| PR-64 | OS denied và user nhập manual thành công | Tác vụ hoàn tất không phụ thuộc quyền tùy chọn |

### Cách ghi kết quả

Mỗi lần chạy nên ghi **PASS / FAIL / BLOCKED / NOT RUN**, cùng:

- OS version, thiết bị, app version, target SDK/deployment target.
- Tình trạng quyền trước test, kết quả prompt, đã từng từ chối hay chưa.
- Người dùng đã chọn hành động gì, phiếu/account nào trong fixture an toàn.
- Có mạng hay không, có background/resume/process death hay không.
- Kết quả UI, local storage, request server và logs đã được ẩn dữ liệu nhạy cảm.
- Bằng chứng screenshot/recording được kiểm soát để không lộ thông tin cá nhân.

**Không đánh dấu PASS cho ca chỉ được mô tả trong tài liệu.**

## 38. Bài thực hành: chọn ảnh, xin quyền và xử lý từ chối trên hai thiết bị

**Bài giả định:** một nhân viên **worker-A** dùng ứng dụng tạo phiếu bảo trì #42 trên điện thoại Android **API 34 (Android 14)** và iPhone chạy **iOS 17**. Cả hai đã đăng nhập online trước đó, server đang giữ phiếu #42 **revision 5**. Các quyền nhạy cảm chưa được cấp ở trạng thái ban đầu, trừ những grant do người dùng chọn tại các mốc.

### 38.1. Quy tắc của bài

1. Người dùng có thể nhập ghi chú văn bản mà không cần camera/mic/location.
2. Chọn ảnh qua Android Photo Picker hoặc iOS PhotosPicker chỉ cấp quyền đối với item đã chọn.
3. App không tự tải ảnh lên khi picker trả item; chỉ lưu vào bản nháp theo xác nhận người dùng.
4. App chỉ dùng microphone/camera trực tiếp nếu OS cho phép, và không tự bắt đầu tác vụ sau một permission callback đến muộn.
5. Location **approximate** được phép dùng làm vị trí gần đúng; nếu không muốn, người dùng nhập địa chỉ.
6. Mỗi thiết bị giữ **bản nháp local riêng** cho đến khi backend chấp nhận; không tự cộng nội dung hai thiết bị vào cùng một bản.
7. Backend có thể từ chối upload vì **quyền nghiệp vụ** dù OS đã cấp quyền truy cập tệp.
8. Android và iPhone không chia sẻ permission decision; OS cấp quyền theo từng ứng dụng trên từng thiết bị.
9. User B không được xem dữ liệu nháp/ảnh/queue của user A sau khi đổi tài khoản.
10. Dữ liệu ảnh, audio, GPS và các mốc dưới đây là fixture dạy học, không phải thông tin thiết bị ngoài thực tế.

### 38.2. Timeline duy nhất

Tất cả thời điểm thuộc **ngày 15/12/2026, múi giờ Việt Nam UTC+7**.

| Mốc | Giờ | Sự kiện |
|---|---|---|
| T0 | 08:00 | worker-A mở phiếu #42 (server rev5) trên hai máy; không prompt quyền khi mở màn hình |
| T1 | 08:05 | Android A bấm **Chọn ảnh có sẵn**, dùng Photo Picker lấy item **IMG-A1**, copy có kiểm soát vào nháp local |
| T2 | 08:08 | iPhone A bấm **Chọn ảnh**, dùng PhotosPicker lấy **IMG-I1** cho nháp iOS |
| T3 | 08:10 | Android A bấm **Gắn vị trí hiện tại**; OS chỉ cấp **approximate/coarse**, nhân viên chấp nhận vị trí gần đúng |
| T4 | 08:12 | iPhone A bấm **Chụp ảnh mới**, OS **denied camera**; nhân viên chọn phương án PhotosPicker lấy thêm **IMG-I2** |
| T5 | 08:15 | Android A mất mạng, bấm **Ghi âm**; OS **denied microphone**. A nhập text “Lọc gió cần thay”, bấm Lưu; local commit thành công với operation **op-42-a1**. Chưa có audio |
| T6 | 08:20 | iPhone A chọn **Bật nhắc lịch**; iOS notification prompt trả **denied**, lịch vẫn xem được trong app |
| T7 | 08:30 | Android A chủ động vào Settings, **cấp microphone**, quay lại app; user chưa bấm Ghi âm lần nữa |
| T8 | 08:32 | Android A bấm **Ghi âm** lần nữa; recorder bắt đầu khi quyền còn hợp lệ. Sau đó user vào Settings và **thu hồi microphone**; app dừng/cleanup việc thu âm, không đính kèm file chưa được xác nhận |
| T9 | 09:00 | Android có mạng trở lại; worker-A logout và worker-B đăng nhập. Outbox/ảnh nháp A phải tách khỏi session B theo policy |
| T10 | 09:10 | iPhone A mất mạng và lưu bản nháp local chứa ảnh IMG-I1, IMG-I2 và text “Đã chụp ảnh bộ lọc” bằng operation **op-42-i1** |
| T11 | 09:30 | iPhone A reconnect; backend trả **403** khi thử gửi attachment của phiếu #42, nên không có server acknowledgment cho op-42-i1 |
| T12 | 09:40 | iPhone A chủ động vào Settings và bật notification, quay lại ứng dụng; user chưa yêu cầu tạo lịch nhắc mới |

**Các giả định bổ sung:** hai image items trên iPhone không trùng nhau; Android chỉ có IMG-A1; không có thao tác upload nào khác được backend xác nhận trong timeline. 403 ở T11 là phản hồi authorization đúng của backend; không phải lỗi kết nối. Audio T8 không được lưu như tệp nháp hợp lệ sau khi quyền bị thu hồi. Bản nháp A vẫn được bảo vệ theo retention policy, không được tự dùng lại dưới account B.

### 38.3. Câu hỏi

1. Ở T0, cần hiện bao nhiêu runtime permission prompt? Vì sao?
2. T1, Android phải xin READ_MEDIA_IMAGES/READ_MEDIA_VISUAL_USER_SELECTED để chọn đúng IMG-A1 bằng Photo Picker không?
3. T2, iPhone có cần `PHPhotoLibrary.requestAuthorization(.readWrite)` chỉ để chọn IMG-I1 bằng PhotosPicker không?
4. T3, nếu app muốn precise location nhưng user chỉ cấp approximate, nó có được dùng fine location như đã được cấp không?
5. T4, iOS camera denied nên hệ thống có hiện prompt mới vô hạn nếu app gọi requestAccess liên tục không? Fallback nào hợp lý?
6. T5, micro denied có làm mất text note/ảnh đã chọn không? Ứng dụng được báo “Đã đồng bộ” chưa?
7. T6, iOS notification denied có bắt buộc xóa lịch kiểm tra trong app không?
8. T7, sau khi user cấp microphone trong Settings, app có được tự khởi động recorder lúc trở lại không?
9. T8, sau khi quyền bị thu hồi giữa lúc đang ghi, app nên dừng và xử lý tệp thế nào?
10. T9, permission microphone trên thiết bị là trạng thái OS; vì sao điều này không cho phép worker-B xem hoặc upload file của worker-A?
11. T10, iPhone có bao nhiêu ảnh trong nháp local đã lưu? Trạng thái operation op-42-i1 là gì?
12. T11, 403 chứng minh điều gì và không chứng minh điều gì? Có nên retry như lỗi mạng không?
13. T12, iPhone có được giả định một lời nhắc mới đã được tạo chỉ vì user bật permission trong Settings không?
14. Tại cuối timeline, server rev5 có thay đổi do một trong hai nháp local không?
15. Vẽ một flowchart ngắn cho nút **“Gắn vị trí hiện tại”** với lựa chọn approximate/manual fallback.
16. Thiết kế ít nhất **10 ca kiểm thử** từ ma trận PR, trong đó có delayed callback, denied, limited/approximate, account switch, 403, process death và accessibility.

### 38.4. Yêu cầu nộp

Người học trình bày một bảng:

- Hành động user ở từng mốc.
- OS permission hoặc URI grant thực tế.
- Có cần system prompt không và vì sao.
- Fallback khi từ chối.
- Số ảnh local trên từng thiết bị.
- Trạng thái local save vs server sync.
- Những dữ liệu không được lộ khi worker-B đăng nhập.
- Các test được thiết kế nhưng chưa chạy phải ghi **NOT RUN**.

**Không cộng dồn nháp Android và iOS thành một bản server** khi chưa có sự kiện sync thành công; không tự suy quyền camera/microphone giữa hai thiết bị được chia sẻ.
## 39. Tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án tham khảo sau khi đã tự làm bảng trạng thái</summary>

**1. T0:** Không cần runtime permission prompt nào chỉ vì user mở phiếu. Chưa có hành động đòi camera/microphone/location/notification. Nếu đã đăng nhập, đây là trạng thái phiên nghiệp vụ khác với quyền OS.

**2. T1:** Không. Android Photo Picker được dùng để chọn chính IMG-A1 và cho ứng dụng truy cập selected item theo URI grant. Không cần xin quyền đọc toàn bộ media chỉ để thực hiện thao tác đã cho trong fixture. Nếu app định giữ ảnh lâu, phải copy/giữ quyền phù hợp với contract và policy storage.

**3. T2:** Không. iOS PhotosPicker cho phép chọn IMG-I1 mà không cần app được PhotoKit read/write authorization toàn thư viện. `PhotosPickerItem` chỉ đại diện nội dung user đã chọn.

**4. T3:** Không. Android chỉ cấp approximate/coarse. App được dùng mức gần đúng nếu nghiệp vụ cho phép — dữ kiện bài nói worker-A chấp nhận. Không gắn nhãn “tọa độ chính xác” hoặc tự sử dụng fine API như thể đã được cấp.

**5. T4:** iOS ghi nhận denied, không hứa system camera prompt sẽ xuất hiện lại khi gọi `requestAccess` liên tục. Fallback đúng là PhotosPicker; user đã chọn IMG-I2. Ở thời điểm này iPhone có **2** ảnh local được chọn trong nháp (IMG-I1 và IMG-I2).

**6. T5:** Microphone bị từ chối không làm mất IMG-A1 hoặc text. Android local save commit thành công với operation **op-42-a1** nên có thể nói **“Đã lưu trên thiết bị — chờ đồng bộ”**. Máy Android đang offline, không có server ack, không được nói **Đã đồng bộ**. Chưa có file audio hợp lệ.

**7. T6:** Không. Lịch kiểm tra vẫn có thể xem và chỉnh trong app; việc từ chối notification chỉ ảnh hưởng cách hệ điều hành hiển thị các thông báo tương ứng theo setting.

**8. T7:** Không. Quyền đã đổi trong Settings nhưng user chưa ra một ý định Ghi âm mới. App kiểm tra lại quyền khi quay về và cập nhật UI; không tự bật microphone/recorder.

**9. T8:** Khi quyền bị thu hồi, app dừng thao tác và cleanup an toàn. Fixture nêu rõ chưa có file audio được xác nhận, nên **không có audio được đính kèm** vào nháp. Text note/ảnh trước đó được giữ theo policy, không gửi tệp dở dang.

**10. T9:** Microphone permission thuộc hệ điều hành và ứng dụng trên thiết bị, **không phải authorization của tài khoản**. Dù có quyền OS, B không được truy cập local files/outbox của A; repository, file/DB storage và worker phải phân tách theo account. Nháp Android A vẫn chưa có backend ack theo fixture, không được upload bằng credentials B.

**11. T10:** iPhone nháp local có **2 ảnh: IMG-I1 và IMG-I2**, cùng text “Đã chụp ảnh bộ lọc”. Operation **op-42-i1** đã được commit local, chờ sync; chưa được server xác nhận.

**12. T11:** HTTP 403 là **server authorization rejection đối với thao tác theo contract bài**. Nó không chứng minh camera/photos permission bị từ chối, cũng không chứng minh mạng mất. Không retry liên tục như một lỗi mạng; chuyển operation sang trạng thái bị từ chối hoặc chờ hành động xác minh quyền theo chính sách, giữ nháp local có kiểm soát.

**13. T12:** Không. User bật notification permission trong Settings, app cần recheck và có thể cho user xác nhận lên lịch nhắc; không suy một notification đã được tạo chỉ vì OS settings đổi.

**14. Kết quả server:** Server vẫn có phiếu #42 **revision 5**, vì fixture xác nhận không có thao tác upload nào được backend chấp nhận. Các file/notes trên Android và iPhone chỉ tồn tại trong nháp local theo policy, không tự hợp nhất.

**15. Flow location mẫu:**

~~~mermaid
flowchart TD
    A["User bấm Gắn vị trí"] --> B{"Có location access phù hợp?"}
    B -->|"Có"| C{"Fine hay approximate?"}
    C -->|"Fine"| D["Lấy vị trí và kiểm tra freshness/accuracy"]
    C -->|"Approximate"| E["Cho dùng gần đúng hoặc chọn nhập địa chỉ"]
    B -->|"Chưa có"| F["Giải thích và hỏi quyền foreground cần thiết"]
    F --> G{"User cho phép?"}
    G -->|"Có"| C
    G -->|"Không"| H["Nhập địa chỉ thủ công"]
    D --> I["User xác nhận tọa độ cho phiếu"]
    E --> I
    H --> I
~~~

Không tự bắt đầu background location trong bất kỳ nhánh nào của tình huống một lần này.

**16. Test:** Có thể chọn PR-01, PR-03, PR-11, PR-16, PR-22, PR-23, PR-32, PR-49, PR-52, PR-56, PR-58 và PR-63. Kết quả phải để **NOT RUN** nếu chỉ mới thiết kế, chưa thực thi.

### Bảng trạng thái quan trọng

| Mốc | Android A | iPhone A | Backend #42 |
|---|---|---|---|
| T0 | Phiếu rev5, chưa có nháp mới | Phiếu rev5, chưa có nháp mới | rev5 |
| T1 | IMG-A1 local; không xin broad gallery | Chưa chọn ảnh | rev5 |
| T2 | IMG-A1 | IMG-I1 | rev5 |
| T3 | IMG-A1 + vị trí approximate | IMG-I1 | rev5 |
| T4 | Không đổi | IMG-I1 + IMG-I2; camera denied | rev5 |
| T5 | Text + IMG-A1 + approximate; op-42-a1 local, không audio | Chưa save theo timeline | rev5 |
| T6 | Không đổi | Notifications denied; lịch vẫn trong app | rev5 |
| T7 | Mic được cấp qua Settings, chưa tự ghi | Không đổi | rev5 |
| T8 | Mic bị thu hồi; không thêm audio chưa xác nhận | Không đổi | rev5 |
| T9 | A logout, B login; nháp/queue A cô lập | A vẫn đăng nhập | rev5 |
| T10 | Nháp A không lộ dưới B | 2 ảnh + text, op-42-i1 local | rev5 |
| T11 | Không đổi | 403, operation không được ack | rev5 |
| T12 | Không đổi | Notification setting thay đổi; chưa tự tạo reminder | rev5 |

Các mốc trên thuộc **một timeline**. Không cộng gộp IMG-A1 từ Android vào nháp iPhone, không coi server rev5 đã chứa bất kỳ ảnh mới nào.

</details>

## 40. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| Xin camera/mic/location ngay splash screen | User chưa hiểu tác dụng | Chờ hành động tương ứng |
| Xin tất cả quyền để phòng sau này cần | Vượt nguyên tắc tối thiểu | Chỉ quyền mà feature thật dùng |
| Đọc một ảnh bằng quyền cả thư viện | Mở rộng bề mặt dữ liệu | Photo Picker/PhotosPicker |
| Dùng camera trực tiếp mà quên usage description iOS | Runtime failure/prompt không hợp lệ | Khai báo NSCameraUsageDescription đúng |
| Dùng microphone mà không có mục đích rõ | User không biết mình bị thu âm khi nào | Rationale contextual và indicator |
| Coi `shouldShowRationale=false` là permanently denied | False cũng có thể khi chưa hỏi | Xét lịch sử + trạng thái, không spam |
| Gọi permission launcher trong Compose body | Có thể request lặp khi recomposition | Chỉ launch từ event hoặc flow được kiểm soát |
| Callback granted tự mở recorder sau khi user logout | Sai owner/intent | Screen/account generation guard |
| Gắn role backend vào OS permission Boolean | OS không xác thực quyền server | Revalidate account/authorization riêng |
| Denied thì khóa toàn bộ app | Tính năng tùy chọn bị biến thành bắt buộc | Cho fallback nhập text/picker |
| Bật Settings khi user bấm Không | Không tôn trọng lựa chọn | Mở khi user chủ động yêu cầu |
| Recheck permission chỉ lúc cài app | Quyền có thể bị thu hồi | Check ngay trước use và on resume |
| Coi granted nghĩa hardware sẵn sàng | Máy có thể không có camera/GPS | Kiểm tra hardware/service và xử lý lỗi |
| Coi approximate như precise | Sai chất lượng dữ liệu | Hiển thị accuracy và fallback |
| Xin Always/background cho một lần gắn tọa độ | Vượt phạm vi sử dụng | Foreground location tối thiểu |
| Không xử lý Android 14 selected photos | Truy cập media một phần bị hiểu sai | Photo Picker hoặc reselect flow đúng |
| Coi iOS PhotosPicker là PhotoKit full access | Vượt quyền item được chọn | Chỉ dùng item đã chọn |
| Coi iOS limited là denied | Tính năng bị chặn không cần thiết | Dùng phần đã cho và hướng chọn thêm |
| Đòi thông báo khi app mới cài | User chưa có lịch cần nhắc | Xin khi user bật nhắc lịch |
| Notifications denied làm mất lịch trong app | Trộn OS alert với dữ liệu lịch | Giữ lịch và fallback trong app |
| Ghi GPS/ảnh/âm thanh vào analytics | Tăng nguy cơ rò rỉ dữ liệu | Tối thiểu hóa telemetry |
| Upload ngay khi người dùng chọn ảnh | User chưa xác nhận mục đích gửi | Tách lựa chọn, local save và upload |
| Lưu grant state trong DB như vĩnh viễn | OS/Settings có thể đổi | Recheck runtime permission |
| Lưu URI picker như đường dẫn file cố định | URI/provider/grant có lifecycle riêng | ContentResolver, copy/retain khi phù hợp |
| Xóa cached draft khi system prompt denied | Từ chối một quyền không xóa việc đã nhập | Giữ dữ liệu và state đúng owner |
| Dùng permission granted để gửi nháp A dưới B | Cross-account leak | Tách account, queue, file |
| Nói “đã đồng bộ” sau local save | Chưa có backend ack | Báo chờ đồng bộ |
| Tự mở camera khi app foreground sau Settings | Quyền đổi không phải ý định mới | Chờ user chọn lại |
| Không kiểm thử thiết bị managed/restricted | Không thể yêu cầu lại như denied thường | Restricted fallback và hướng dẫn |
| Merged manifest thêm permission từ SDK mà không rà soát | App xin quyền ngoài nhu cầu | Audit dependencies/Manifest/Info.plist |
| Chỉ tối ưu tỷ lệ chấp nhận quyền | Bỏ qua chất lượng lựa chọn | Đo task completion & privacy outcomes |

## 41. Checklist triển khai trước phát hành

### Thiết kế tính năng và copy

- [ ] Mọi permission đều có use case cụ thể, có owner kỹ thuật và sản phẩm.
- [ ] Không yêu cầu quyền nhạy cảm ở splash/first launch nếu chưa có tác vụ liên quan.
- [ ] Trước mỗi request, đã đánh giá picker hoặc giải pháp ít quyền hơn.
- [ ] Nội dung giải thích nêu tác dụng, dữ liệu dùng và fallback.
- [ ] Có lựa chọn Để sau/Không dùng đối với quyền tùy chọn.
- [ ] Không dùng dark patterns, repeated prompts hoặc false urgency.
- [ ] Lời giải thích trong app, Manifest/Info.plist và khai báo privacy khớp hành vi thực.
- [ ] Có microcopy cho granted, denied, restricted, limited, approximate và revoked.
- [ ] Khi user từ chối, những phần không cần quyền vẫn hoạt động.

### Android

- [ ] Manifest khai báo đúng và tối thiểu.
- [ ] Dùng ActivityResult RequestPermission/RequestMultiplePermissions đúng lifecycle.
- [ ] Không launch permission request trong Compose recomposition.
- [ ] Hiểu shouldShowRequestPermissionRationale false không đủ để kết luận permanently denied.
- [ ] Android Photo Picker/SAF được ưu tiên khi user chỉ chọn ảnh/tệp.
- [ ] Nếu có custom gallery, test Selected Photos Access theo API/target SDK.
- [ ] Camera/microphone/location truy cập chỉ khi permission hiện hành phù hợp.
- [ ] Android approximate/coarse có UX riêng; không coi thành precise.
- [ ] Background location theo flow/policy phù hợp, không xin cho tác vụ foreground.
- [ ] Android 13+ notifications và target SDK được kiểm chứng.
- [ ] Có xử lý one-time permission, auto-reset, Settings và recheck khi resume.
- [ ] Không gọi blocking/IO nặng trên main thread khi xử lý ảnh/audio.

### iOS

- [ ] NSCameraUsageDescription/NSMicrophoneUsageDescription khi app dùng capture tương ứng.
- [ ] Location usage keys tương ứng When In Use/Always nếu tính năng dùng.
- [ ] PhotosPicker được dùng khi chỉ chọn ảnh, không xin PhotoKit full permission vô cớ.
- [ ] Với PhotoKit, limited/authorized/denied/restricted được xử lý rõ.
- [ ] Với camera, dùng AVFoundation authorizationStatus/requestAccess đúng ngữ cảnh.
- [ ] Microphone permission và audio session lifecycle phù hợp deployment target.
- [ ] Core Location reduced/temporary/Allow Once được xử lý theo nhu cầu.
- [ ] Notifications requestAuthorization chỉ khi người dùng có lý do bật nhắc.
- [ ] Settings được mở do user chủ động, và trạng thái được đọc lại khi quay về.
- [ ] Đã kiểm thử iOS version/deployment target và các thiết bị hạn chế.

### Bảo mật, dữ liệu và đồng bộ

- [ ] Permission OS không bị dùng làm bằng chứng account/tenant được server cho quyền.
- [ ] Khi user logout, request callback cũ không gây side effect tài khoản mới.
- [ ] Ảnh/GPS/audio chỉ thu và lưu trong phạm vi người dùng dự kiến.
- [ ] Dữ liệu đã chọn qua picker có lifecycle và file-cleanup/retention policy rõ.
- [ ] Nháp offline, local save, pending sync và server ack có state khác nhau.
- [ ] Không upload khi server 403 hoặc auth không hợp lệ chỉ vì OS permission granted.
- [ ] Third-party SDK được rà soát về permissions/data flows và quảng cáo/tracking.
- [ ] Analytics/logs không chứa token, tọa độ thật, ảnh/audio hoặc ghi chú nhạy cảm ngoài policy.
- [ ] Có cơ chế xóa/cô lập file theo account và hủy phiếu.

### QA và trải nghiệm

- [ ] Test fresh install chưa xin quyền, user first intent và repeated denial.
- [ ] Test selected photos/limited/reduced/one-time nếu nền tảng hỗ trợ.
- [ ] Test app foreground/background, Settings return, process death và callback đến muộn.
- [ ] Test hai tài khoản trên cùng thiết bị, race screen/account generation.
- [ ] Test thiết bị không có hardware và OS services bị tắt.
- [ ] Test offline và server authorization denied là hai lỗi khác nhau.
- [ ] Test TalkBack, VoiceOver, font scale/Dynamic Type và layout màn hình nhỏ.
- [ ] Các ca chưa chạy được ghi NOT RUN, không tự đánh dấu PASS.

## 42. Tài liệu chính thức để tra cứu

**Lưu ý:** runtime permissions, trạng thái partial access và hành vi hệ điều hành/target SDK thay đổi theo phiên bản. Đối chiếu tài liệu SDK tương ứng với app trước khi triển khai hoặc phát hành. Ví dụ trong bài là mẫu hướng dẫn, **chưa chạy build hoặc permission test trên thiết bị thật**.

### Android

- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting): kiểm tra quyền, rationale, cách xử lý denial và fallback.
- [Android Developers — App permissions best practices](https://developer.android.com/training/permissions/usage-notes): nguyên tắc quyền tối thiểu và lý do xin.
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result): lifecycle và contracts.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh/video theo item.
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider): đọc tệp được chọn qua URI.
- [Android Developers — Selected Photos Access (Android 14)](https://developer.android.com/about/versions/14/changes/partial-photo-video-access): lựa chọn ảnh một phần, reselect và compatibility behavior.
- [Android Developers — Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions): foreground/coarse/fine/background location theo phiên bản.
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission): POST_NOTIFICATIONS, Android 13 và target SDK.
- [Android Developers — Android Manifest.permission](https://developer.android.com/reference/android/Manifest.permission): constants và API levels.
- [Android Developers — Privacy best practices](https://developer.android.com/privacy-and-security/about): các yêu cầu bảo vệ dữ liệu và quyền theo nền tảng.

### iOS

- [Apple Developer — Requesting authorization to capture and save media](https://developer.apple.com/documentation/avfoundation/requesting-authorization-to-capture-and-save-media): camera/microphone usage strings và API permission.
- [Apple Developer — AVCaptureDevice.requestAccess](https://developer.apple.com/documentation/avfoundation/avcapturedevice/requestaccess%28for%3Acompletionhandler%3A%29): xin camera/microphone access.
- [Apple Developer — PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker): chọn asset có sự tham gia trực tiếp của người dùng.
- [Apple Developer — PhotosPicker selection](https://developer.apple.com/documentation/swiftui/view/photospicker%28ispresented%3Aselection%3Amatching%3Apreferreditemencoding%3Aphotolibrary%3A%29): picker không yêu cầu cấp quyền truy cập thư viện đầy đủ.
- [Apple Developer — Core Location authorization](https://developer.apple.com/documentation/corelocation/requesting-authorization-to-use-location-services): When In Use, Always và usage descriptions.
- [Apple Developer — CLLocationManager.requestWhenInUseAuthorization](https://developer.apple.com/documentation/corelocation/cllocationmanager/requestwheninuseauthorization%28%29): quyền vị trí foreground.
- [Apple Developer — UserNotifications requestAuthorization](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter/requestauthorization%28options%3Acompletionhandler%3A%29): xin quyền alert, sound, badge.
- [Apple Developer — Asking permission to use notifications](https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications): thời điểm có ngữ cảnh.
- [Apple Developer — Privacy](https://developer.apple.com/app-store/user-privacy-and-data-use/): kỳ vọng bảo vệ dữ liệu và khai báo riêng tư.

### Đọc thêm về bảo mật mobile

- [OWASP MASVS](https://mas.owasp.org/MASVS/): các yêu cầu bảo mật lưu trữ, quyền truy cập và riêng tư.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): hướng kiểm thử ứng dụng Android/iOS và cơ chế bảo vệ dữ liệu.

## 43. Kết luận

**Một lời xin quyền tốt phải xuất hiện khi người dùng hiểu vì sao mình cần quyết định, chứ không phải khi ứng dụng vừa mở.** Xin đúng thời điểm và đúng phạm vi giúp giảm rủi ro thu thập quá mức, giảm cảm giác bị ép buộc và giữ luồng làm việc thông suốt.

Những nguyên tắc cần nhớ:

1. **Bắt đầu từ ý định người dùng:** chỉ xin quyền khi họ bấm Chụp ảnh, Ghi âm, Gắn vị trí hoặc Bật nhắc và quyền đó thật sự cần.
2. **Ưu tiên ít đặc quyền:** một ảnh được chọn qua Android Photo Picker hoặc iOS PhotosPicker không đòi truy cập cả thư viện.
3. **Giải thích trung thực:** nói rõ mục đích, dữ liệu dùng, khả năng chia sẻ/lưu giữ nếu liên quan và phương án từ chối.
4. **Tôn trọng trạng thái OS:** granted, denied, restricted, limited, approximate và one-time có nghĩa khác nhau, cần đọc lại khi sử dụng.
5. **Bảo vệ lifecycle và account:** callback về muộn hoặc quyền đổi trong Settings không được tự bật cảm biến, mất bản nháp hoặc lộ dữ liệu giữa tài khoản.
6. **Phân quyền không kết thúc ở OS:** backend vẫn quyết định quyền upload/chỉnh sửa; một local save không đồng nghĩa đã đồng bộ.
7. **Kiểm thử cả trải nghiệm lẫn dữ liệu:** nhiều OS/target SDK, network, thiết bị thiếu phần cứng, accessibility, background và permission revocation.

Trên Android, **Activity Result APIs, Compose và các picker hệ thống** cho phép xin quyền theo sự kiện người dùng thay vì dựa vào vòng đời Activity. Trên iOS, **AVFoundation, PhotosPicker, Core Location và UserNotifications** cung cấp các luồng tương ứng với usage descriptions và authorization states riêng. Mục tiêu không phải khiến mọi người luôn bấm Cho phép, mà là để họ **hiểu lựa chọn, hoàn thành công việc trong phạm vi tự nguyện cho phép và kiểm soát được dữ liệu của mình**.
