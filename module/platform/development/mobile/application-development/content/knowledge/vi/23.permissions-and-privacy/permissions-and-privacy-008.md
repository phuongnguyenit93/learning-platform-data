# Cấu hình mô tả mục đích sử dụng và khai báo theo yêu cầu nền tảng

Người dùng mở ứng dụng ghi chú hiện trường, bấm **Chụp ảnh** để đính kèm một lỗi thiết bị. Trên Android, ứng dụng có thể phải khai báo quyền trong **AndroidManifest.xml** rồi xin quyền camera khi thực sự cần. Trên iOS, nếu ứng dụng gọi API camera, bản phát hành phải có **mô tả mục đích sử dụng phù hợp** trong **Info.plist**. Nếu người dùng chỉ muốn **chọn một ảnh có sẵn**, picker do hệ điều hành cung cấp có thể cho phép chọn đúng ảnh mà **không cần quyền đọc cả thư viện**. Sau đó, nếu ứng dụng upload ảnh lên server hoặc SDK phân tích thu thập dữ liệu, lại phát sinh nghĩa vụ **minh bạch về dữ liệu, chính sách riêng tư và khai báo trên kho ứng dụng**.

Các bước trên có liên hệ nhưng không thể gộp thành một nút “Đã xin quyền” hay một dòng “Chúng tôi tôn trọng quyền riêng tư”:

- **Khai báo khả năng/quyền** cho hệ điều hành biết ứng dụng cần tài nguyên nào.
- **Mô tả mục đích sử dụng** giúp người dùng hiểu rõ *vì sao, khi nào, để làm gì* trước hoặc trong lúc OS hỏi.
- **Runtime authorization** là trạng thái cho phép/từ chối ở thời điểm cụ thể; có thể thay đổi sau đó.
- **Privacy manifest, biểu mẫu dữ liệu và privacy policy** mô tả dữ liệu thu thập, sử dụng, chia sẻ, theo dõi, lưu giữ và xóa, bao gồm mã SDK bên thứ ba.
- **Quyền, consent và cơ sở xử lý dữ liệu** không mặc nhiên thay thế lẫn nhau. Một quyền OS cho phép đọc ảnh không tự động cho phép dùng ảnh cho quảng cáo, huấn luyện mô hình hoặc mục đích không được thông báo.

Bài thuộc chương **Quyền và riêng tư** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK native, xử lý vòng đời, quyền truy cập, lưu trữ offline, tác vụ nền và cân nhắc giải pháp đa nền tảng. Ví dụ xuyên suốt là ứng dụng **FieldNotes** với ghi chú, ảnh chụp, chọn file, ghi âm tùy chọn, vị trí tùy chọn và đồng bộ phiếu qua tài khoản.

> **Phạm vi và tính cập nhật:** đây là bài học kỹ thuật, không thay thế tư vấn pháp lý hoặc chính sách chính thức. Yêu cầu Google Play, App Store, Android target SDK, API và SDK của Apple/Google có thể thay đổi theo bản phát hành và loại ứng dụng. Các mẫu manifest, purpose string, code và privacy declaration dưới đây là **ví dụ giả định**, phải đối chiếu tài liệu chính thức và kiểm thử **artifact cuối cùng** trước khi nộp. Không khai báo một lý do hoặc một loại dữ liệu chỉ vì nó xuất hiện trong ví dụ; chỉ khai báo những gì code/SDK phát hành thực sự làm.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **Android manifest permission**, **runtime permission**, **iOS usage-description key**, **entitlement**, **privacy manifest** và **store privacy disclosure**.
2. Chuyển một luồng tính năng thành bảng **dữ liệu → mục đích → API → quyền → khai báo → phương án khi từ chối**.
3. Viết purpose strings ngắn, cụ thể, trung thực và phù hợp ngôn ngữ giao diện, không dùng câu chung chung hoặc hứa sai.
4. Chọn cơ chế ít xâm lấn như **Android Photo Picker, Storage Access Framework, iOS PhotosPicker, document picker** trước khi xin quyền rộng.
5. Khai báo AndroidManifest đúng **uses-permission, uses-feature, target/SDK behavior** và kiểm tra **merged manifest**.
6. Chỉ xin runtime permission **đúng lúc dùng tính năng**, xử lý denied, partial/approximate access, permission revocation và thay đổi từ Settings.
7. Cấu hình **Info.plist** có khóa NS…UsageDescription phù hợp API thực, kiểm target và bản địa hóa chuỗi hiển thị.
8. Phân biệt **PrivacyInfo.xcprivacy**, required-reason APIs, App Store Connect privacy details và **Google Play Data safety/permission declarations**.
9. Audit SDK bên thứ ba, mục đích và data flow thực tế, không giả định manifest/privacy label tự phản ánh traffic.
10. Thiết kế kiểm thử negative path, release checklist và một bộ bằng chứng truy nguyên từ tính năng tới bản build.

## 2. Năm lớp trách nhiệm không được nhầm lẫn

### 2.1. Bảng tổng quan

| Lớp | Android | iOS | Câu hỏi phải trả lời |
|---|---|---|---|
| **1. Quyền/capability tại build** | AndroidManifest.xml: uses-permission, uses-feature, service/foregroundServiceType, một số đặc quyền đặc biệt | Info.plist usage keys, entitlements, capabilities, background modes theo tính năng | Bản app đã khai báo đúng tài nguyên và phạm vi chưa? |
| **2. Yêu cầu lúc chạy** | RequestPermission/RequestMultiplePermissions; Settings cho các special/background flows | AVFoundation, Core Location, Photos, UNUserNotificationCenter… authorization flow | Người dùng có quyền chọn? App có xử lý denied/restricted không? |
| **3. Lý do hiển thị** | Educational UI/rationale đúng ngữ cảnh; hệ thống hiển thị tên quyền | NS…UsageDescription xuất hiện trong system prompt của protected resources | Người dùng có hiểu lợi ích cụ thể và lúc nào dữ liệu được dùng? |
| **4. Minh bạch và khai báo dữ liệu** | Google Play Data safety, privacy policy, permission declaration khi áp dụng | App Store Connect App Privacy Details, PrivacyInfo.xcprivacy, privacy policy; ATT nếu tracking theo chính sách | Dữ liệu nào được thu thập/chia sẻ, liên kết/tăng cường theo dõi, cho mục đích nào? |
| **5. Hành vi thực tế** | API/SDK, network, cache, work/background, retention | API/SDK, persistence, upload, background execution | Code chạy thật có khớp mô tả, quyền và các cam kết không? |

**Một lớp PASS không kéo theo các lớp còn lại PASS.** Ví dụ, app có CAMERA trong manifest nhưng vẫn gọi API trước khi quyền runtime được cấp; hoặc iOS có NSCameraUsageDescription đầy đủ nhưng lại upload ảnh sang SDK phân tích mà chưa phản ánh việc thu thập đó ở khai báo privacy. Cũng có thể app không xin quyền ảnh nhưng vẫn nhận file qua picker và **tự upload nội dung ảnh** — lúc này nghĩa vụ minh bạch về dữ liệu vẫn tồn tại.

### 2.2. Permission không đồng nghĩa consent và không đồng nghĩa privacy policy

- **OS permission** kiểm việc truy cập một tài nguyên được bảo vệ trên thiết bị.
- **Consent** là sự đồng ý/cho phép cho một mục đích xử lý nhất định khi được pháp luật/chính sách áp dụng yêu cầu; tùy bối cảnh có thể cần quy trình ghi nhận, rút lại, age/region rules.
- **Privacy policy** giải thích hoạt động xử lý dữ liệu của ứng dụng, không phải một màn hình xin quyền OS.
- **Store declaration** là thông tin phải khớp code, SDK và chính sách hiện hành; không phải cách “hợp pháp hóa” mọi hoạt động thu thập.
- **Permission granted** có thể bị rút hoặc giới hạn (ảnh được chọn, vị trí gần đúng, chỉ cho phép khi dùng app); không phải quyền vĩnh viễn.

**Ví dụ:** người dùng cho phép camera để chụp ảnh cho biên bản **không tự cho phép** app phân tích khuôn mặt cho quảng cáo hoặc upload ảnh tới nhà cung cấp không được mô tả. Quyền camera chỉ là một đầu vào của thiết kế privacy.

### 2.3. Ma trận trách nhiệm trong một đợt phát hành

~~~mermaid
flowchart TD
    FEATURE["Yêu cầu tính năng"] --> INVENTORY["Data & permission inventory"]
    INVENTORY --> MIN["Thiết kế quyền tối thiểu / picker"]
    MIN --> ANDROID["Android manifest + runtime flow"]
    MIN --> IOS["iOS Info.plist + authorization"]
    ANDROID --> BUILD["Build artifact & hành vi thực"]
    IOS --> BUILD
    BUILD --> SDK["SDK, network, retention, background audit"]
    SDK --> STORE["Google Play Data safety / App Store privacy"]
    STORE --> TEST["Test denied, partial, revoke, localization"]
    TEST --> RELEASE["Review & release gate"]
~~~

Kỹ sư mobile không thể tự hoàn thành tất cả khi chưa biết backend/analytics/retention; cần phối hợp với product, privacy/legal, backend, QA và release owner. Nhưng kỹ sư **phải phát hiện sự không khớp** giữa hành vi code và bản khai báo.

## 3. Lập bảng kiểm kê dữ liệu trước khi cấu hình tệp

Trước khi thêm một uses-permission hoặc usage-description, hãy mô tả **tính năng cụ thể** thay vì bắt đầu bằng danh sách API mà SDK có thể gọi.

### 3.1. Inventory của FieldNotes (giả định)

| Tính năng | Nguồn dữ liệu | Mục đích thực | Quyền/giải pháp ít xâm lấn | Truyền ra ngoài thiết bị? |
|---|---|---|---|---|
| Gõ ghi chú | Người dùng nhập | Lưu phiếu làm việc | Không cần quyền camera/vị trí | Chỉ khi người dùng bật sync |
| Chụp ảnh minh chứng | Camera | Đính ảnh vào phiếu | Android CAMERA nếu dùng API camera trực tiếp; iOS NSCameraUsageDescription | Có thể upload khi sync, nếu thiết kế như vậy |
| Chọn ảnh đã có | Ảnh được người dùng chọn | Đính ảnh vào phiếu | Android Photo Picker, iOS PhotosPicker; thường tránh quyền thư viện rộng | Có thể upload ảnh được chọn |
| Chọn PDF | Tài liệu người dùng chọn | Thêm biên bản | Android document picker/SAF; iOS document picker | Có thể upload file được chọn |
| Ghi âm ghi chú | Microphone | Thêm chú thích âm thanh | Android RECORD_AUDIO; iOS NSMicrophoneUsageDescription nếu API cần | Tùy chính sách; phải công bố rõ |
| Đính vị trí thủ công | GPS vị trí hiện tại | Gắn tọa độ của phiếu | Android COARSE trước, FINE nếu có lý do; iOS When In Use | Chỉ khi người dùng chọn gắn/sync |
| Gửi thông báo sync | Hệ thống notifications | Báo phiếu đã đồng bộ | Android notification runtime nếu áp dụng; iOS notification authorization | Token/push metadata có thể liên quan server |
| Đồng bộ nền | Nội dung phiếu trong DB | Gửi các phiếu đã lưu | OS scheduling + auth, không tự xin background location | Có, theo tài khoản và cấu hình |

Không mặc định FieldNotes cần **đọc toàn bộ thư viện ảnh**, **theo dõi vị trí nền**, **contacts**, **microphone liên tục** hoặc **tracking quảng cáo**. Nếu không có đường tính năng thật sử dụng, loại bỏ quyền và khai báo không cần thiết.

### 3.2. Cột bổ sung cần có trong dự án thật

Với mỗi data flow, inventory cần ghi thêm:

- **Owner/feature và user action** nào kích hoạt thu thập.
- **SDK/API thực** và phiên bản OS/target SDK.
- **Dữ liệu có thể chứa gì**: ảnh, âm thanh, metadata vị trí EXIF, nội dung ghi chú, identifier.
- **Nguồn nhận**: chỉ on-device, backend của công ty, cloud hosting, third-party SDK.
- **Mục đích xử lý** và mục đích của bên thứ ba, bao gồm analytics/security.
- **Liên kết với tài khoản** và khả năng dùng cho tracking, nếu có.
- **Retention, deletion, backup, offline outbox**.
- **Biện pháp bảo vệ** trong lưu trữ và truyền tải.
- **Phương án khi denied**, khi quyền thu hẹp hoặc bị revoke.
- **Nơi khai báo**: manifest/Info.plist/privacy manifest/store console/policy.
- **Evidence**: reviewer có thể theo thao tác nào để thấy quyền được xin.

### 3.3. Nên viết data flow trước khi điền form

~~~text
User bấm "Chọn ảnh"
  -> OS Picker
  -> User chọn đúng IMG-7
  -> App nhận dữ liệu/URI cho IMG-7
  -> Local encrypted/app storage theo policy
  -> User bật sync cho phiếu
  -> HTTPS upload IMG-7 tới backend
  -> Backup/retention/deletion theo policy

Không có bước:
  Đọc toàn bộ 5.000 ảnh trên máy
  Tự lấy vị trí nền của người dùng
  Gửi ảnh cho quảng cáo/analytics
~~~

Luồng trên giúp phân biệt **không cần runtime photo-library permission** với **vẫn đang thu thập nội dung ảnh qua upload**. Nếu thực tế SDK gửi analytics events có chứa URL, ảnh hoặc định danh, inventory phải phản ánh đường đó; không được bỏ qua vì code thu thập nằm trong dependency.

## 4. Viết mô tả mục đích sử dụng: cụ thể, đúng lúc, dễ hiểu

Một purpose string tốt không phải lời trấn an dài hoặc khẩu hiệu thương hiệu. Nó trả lời bốn câu hỏi đơn giản:

1. **Dữ liệu/tài nguyên nào?** Camera, microphone, vị trí khi dùng app, ảnh được chọn?
2. **Để làm gì?** Chụp ảnh minh chứng cho phiếu, ghi âm lời chú thích, gắn vị trí vào báo cáo?
3. **Ai kích hoạt và khi nào?** Khi người dùng chạm nút “Chụp ảnh”, “Gắn vị trí”?
4. **Phạm vi thực?** Chỉ ảnh chọn, vị trí khi sử dụng, âm thanh lúc ghi; dữ liệu có upload không?

Không cần nhồi toàn bộ privacy policy vào system dialog. Nhưng mô tả không được **gây hiểu lầm bằng cách giấu** đường thu thập quan trọng. Nếu ảnh đã chụp được upload tự động, app phải giải thích trong trải nghiệm và privacy disclosure tương ứng; câu “chỉ lưu trên máy” sẽ sai.

### 4.1. So sánh thông điệp yếu và tốt

| Tài nguyên | Ví dụ thiếu thông tin | Ví dụ phù hợp với giả định FieldNotes |
|---|---|---|
| Camera | “Ứng dụng cần camera.” | “Cho phép FieldNotes dùng camera để chụp ảnh minh chứng đính vào phiếu bạn đang tạo.” |
| Microphone | “Cần microphone để hoạt động tốt hơn.” | “Cho phép ghi âm lời chú thích khi bạn chọn ‘Ghi âm’ trong phiếu.” |
| Vị trí khi dùng app | “Cho phép vị trí để tăng chất lượng.” | “Cho phép lấy vị trí hiện tại khi bạn chọn ‘Gắn vị trí’ cho phiếu kiểm tra.” |
| Thư viện ảnh | “Cần ảnh để cá nhân hóa trải nghiệm.” | “Cho phép chọn ảnh từ thư viện để đính vào phiếu của bạn.” **Chỉ dùng nếu thật sự xin quyền thư viện.** |
| Thông báo | “Cho phép mọi thông báo.” | “Bật thông báo để biết khi phiếu đã đồng bộ hoặc cần xử lý lại.” |
| Background location | “Để thuận tiện.” | Nếu không có tính năng theo dõi liên tục thật sự: **không xin quyền này**. |

Những câu trên **là bản thảo mẫu**, không phải chuỗi bắt buộc của Apple/Google. Nếu FieldNotes chỉ chụp ảnh trong khi tạo phiếu và lưu offline, không tự bổ sung “theo dõi vị trí khi app đóng”. Nếu có định vị nền thực, copy phải nêu rõ tính năng liên tục đó, thời điểm và hậu quả.

### 4.2. Một rationale UI không thay system prompt

~~~text
[Bạn đang ở màn hình phiếu N-102]

Bạn muốn chụp ảnh minh chứng?
FieldNotes sẽ dùng camera khi bạn mở giao diện chụp ảnh.
Bạn có thể bỏ qua và tiếp tục ghi chú bằng văn bản.

[Tiếp tục]   [Không phải lúc này]
~~~

Sau khi người dùng chọn Tiếp tục, app dùng API cấp quyền theo nền tảng. **Không dựng một hộp thoại giả giao diện OS**, không ép người dùng cho quyền nếu tính năng có thể hoạt động mà không cần quyền, không tự động ném sang Settings khi vừa bị từ chối mà không giải thích.

### 4.3. Vì sao “Chúng tôi không lưu gì” thường nguy hiểm?

App có thể giữ ảnh trong thư mục cache, database, backup, outbox hoặc upload backend. Nếu UI tuyên bố “không lưu dữ liệu” trong khi code vẫn cache hoặc giữ log, mô tả không chính xác. Dùng câu có điều kiện đúng với thực tế, ví dụ: “Ảnh bạn đính kèm được lưu trong phiếu và sẽ đồng bộ theo thiết lập của bạn.” Chỉ nói như vậy khi đã kiểm chứng implementation.

### 4.4. Bản địa hóa theo ngôn ngữ giao diện

- Chuỗi hệ thống hiển thị cho người dùng phải theo **locale mà app hỗ trợ**, đọc tự nhiên.
- **Purpose string của iOS** có thể bản địa hóa qua cấu hình Info.plist/InfoPlist.strings của từng target; kiểm tra bundle đã build.
- **Educational UI của Android** nên dùng string resources và localization phù hợp.
- Giữ ý nghĩa giữa các ngôn ngữ, không để bản tiếng Anh “chỉ khi dùng app” nhưng tiếng Việt lại nói “mọi lúc”.
- Dùng ngôn ngữ đơn giản cho TalkBack/VoiceOver và độ dài phù hợp system prompt.

## 5. Xin ít quyền hơn: giải pháp thiết kế trước giải pháp kỹ thuật

**Quyền tốt nhất đôi khi là quyền không cần xin.** Nếu hệ thống cho người dùng chọn đúng tài nguyên qua một picker, app không cần khả năng đọc hàng loạt dữ liệu nhạy cảm chỉ để hoàn thành một thao tác đơn lẻ.

### 5.1. Chọn ảnh thay vì đọc cả thư viện

**Android:** Photo Picker cung cấp cơ chế người dùng chọn ảnh/video cụ thể, không cần quyền đọc toàn bộ thư viện chỉ để chọn ảnh. Với AndroidX Activity Result APIs, thường dùng **PickVisualMedia/PickMultipleVisualMedia**; đường fallback có thể dựa vào ACTION_OPEN_DOCUMENT ở thiết bị phù hợp.

**iOS:** **PhotosPicker** (SwiftUI PhotosUI) hoặc PHPicker cho phép trải nghiệm chọn media qua hệ thống; không đồng nghĩa app có toàn quyền đọc Photos library. Nếu app dùng **PhotoKit/PHPhotoLibrary** để liệt kê/đọc thư viện hoặc cần add-only access theo chức năng, kiểm các NS…UsageDescription và authorization tương ứng.

**Lưu ý:** dù không cần permission đọc thư viện rộng, khi user chọn ảnh và ứng dụng nhận byte để lưu/upload, privacy inventory và dữ liệu nhạy cảm vẫn phải được quản lý. Xem thêm <https://developer.android.com/training/data-storage/shared/photo-picker> và <https://developer.apple.com/documentation/photosui/photospicker>.

### 5.2. Chọn tài liệu thay vì quét bộ nhớ

- Android **Storage Access Framework** cho phép chọn file/thư mục theo intent và URI grants, tuân thủ phạm vi user chọn.
- iOS **document picker** cho phép người dùng chọn tài liệu qua file providers, với security-scoped access khi API yêu cầu.
- Không tự xin quyền storage rộng để lấy **một file PDF**.
- Không suy một URI/file URL được chọn luôn truy cập được mãi sau restart; nếu cần sử dụng dài hạn, quản lý persisted URI permission/security-scoped bookmark hoặc copy an toàn theo nền tảng và hợp đồng API.

### 5.3. Vị trí không cần tự lấy nếu user nhập được

Nếu mục tiêu chỉ là ghi **địa chỉ công trường**, có thể cho nhập tên/địa chỉ thủ công, scan mã địa điểm, chọn điểm trên bản đồ hoặc dùng **vị trí gần đúng khi được phép**. Không xin **vị trí chính xác nền** chỉ vì form có trường “địa điểm”. Nếu cần GPS để chứng minh hiện trường, nói rõ lợi ích và đưa giải pháp khi user từ chối hoặc chỉ cấp approximate location.

### 5.4. Khi nào một quyền thực sự cần thiết?

Đặt câu hỏi: *có đường tính năng khác vẫn hoàn thành mục đích cốt lõi với ít quyền hơn không?* Nếu có, thử thiết kế đường đó trước. Quyền đặc biệt như all-files access, accessibility service, background location, SMS/call log hoặc broad media access có thể chịu yêu cầu chính sách/phê duyệt riêng; không thêm chỉ vì SDK cung cấp API.

## 6. AndroidManifest.xml: khai báo những quyền thực sự cần

Trên Android, **uses-permission** trong manifest liệt kê những quyền ứng dụng có thể cần. Với quyền runtime/dangerous, khai báo **chưa cấp quyền**: app còn phải kiểm trạng thái và yêu cầu khi cần dùng tài nguyên. Quyền normal, dangerous hoặc special có cách cấp và API khác nhau theo phiên bản OS/target SDK.

### 6.1. Mẫu manifest cho các tính năng giả định

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <!-- Đồng bộ phiếu với backend -->
    <uses-permission
        android:name="android.permission.INTERNET" />

    <!-- Chỉ nếu app trực tiếp sử dụng Camera API -->
    <uses-permission
        android:name="android.permission.CAMERA" />

    <!-- Chỉ khi có tính năng ghi âm -->
    <uses-permission
        android:name="android.permission.RECORD_AUDIO" />

    <!-- Chỉ khi tính năng gắn vị trí hiện tại tồn tại -->
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />

    <!-- Chỉ khi cần tọa độ chính xác -->
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <!-- Chỉ khi tính năng thông báo thật sự áp dụng -->
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <!-- Camera là tùy chọn, không loại tablet thiếu camera -->
    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />

    <application android:label="@string/app_name">
        <!-- Activities/services/providers được app định nghĩa -->
    </application>
</manifest>
~~~

**Đây không phải mẫu phải copy toàn bộ.** Nếu bản FieldNotes chỉ nhập ghi chú và chọn ảnh qua Photo Picker, không có chụp ảnh bằng API camera, microphone hoặc GPS, **bỏ các quyền không dùng**. Nếu chỉ dùng một intent đưa người dùng sang camera app khác, kiểm đường API cụ thể trước khi kết luận cần CAMERA.

### 6.2. uses-permission khác uses-feature

| Thành phần | Khai báo gì? | Rủi ro thường gặp |
|---|---|---|
| **uses-permission** | Quyền API mà app có thể yêu cầu | Xin quyền rộng hoặc bị SDK thêm không chủ ý |
| **uses-feature** | Khả năng phần cứng/phần mềm required hay optional | Lọc thiết bị khỏi Google Play nếu khai báo required không đúng |
| **application/service** | Thành phần, foreground service type, exported semantics… | Component/permission exposure và hạn chế OS khác nhau |
| **targetSdk/minSdk** | Behavior compatibility của app | Luồng quyền không giống nhau giữa các phiên bản |

Một số permission liên quan camera có thể kéo theo suy diễn về hardware requirement trong cơ chế lọc thiết bị; **camera chỉ là tính năng tùy chọn thì dùng required=false khi thích hợp**, và code phải kiểm phần cứng/runtime. Đừng làm một app ghi chú không dùng được trên tablet chỉ vì thiếu camera.

### 6.3. Quyền do dependency tự thêm

Khi Android Gradle build, các manifest từ AAR/dependencies có thể được merge vào manifest của app. Phải kiểm **Merged Manifest của đúng release variant/flavor** và artifact cuối:

~~~text
App manifest:
  INTERNET, CAMERA

Một SDK analytics/media trong dependency:
  thêm một permission khác

Merged release manifest:
  INTERNET, CAMERA, permission từ SDK
~~~

Quyền từ dependency có thể kích hoạt yêu cầu giải trình trong Play Console dù code của bạn không gọi API trực tiếp. Xác định SDK nào thêm, có dùng thực sự không, có thể cấu hình loại bỏ không; không xóa permission mù quáng làm vỡ tính năng hợp lệ.

### 6.4. Giới hạn theo phiên bản không được dùng tùy tiện

Một số quyền legacy có thể được giới hạn bằng **maxSdkVersion** khi app đã chuyển sang API ít quyền hơn. Ví dụ **chỉ khi thật sự duy trì đường truy cập file legacy**:

~~~xml
<uses-permission
    android:name="android.permission.READ_EXTERNAL_STORAGE"
    android:maxSdkVersion="28" />
~~~

Mẫu này **không phải công thức đúng cho mọi app**. Với Photo Picker, Storage Access Framework hoặc file của chính app, có thể không cần xin broad storage permission. Các quyền media trên Android mới và chế độ selected photos phụ thuộc OS/targetSdk; đối chiếu cách triển khai trước khi thêm tên permission.

### 6.5. Không khai báo quyền nền chỉ vì có tác vụ sync

Đồng bộ ghi chú qua WorkManager/foreground service không đồng nghĩa ứng dụng cần **ACCESS_BACKGROUND_LOCATION**. Nếu FieldNotes chỉ chụp ảnh/gắn vị trí khi người dùng mở màn hình, không có lý do xin vị trí nền. Nếu một feature thật sự theo dõi vị trí liên tục, cần phân tích foreground/background access, service type, điều kiện OS và chính sách Play riêng.

Nguồn tham khảo: <https://developer.android.com/training/permissions/declaring>.

## 7. Android: xin runtime permission đúng thời điểm

Luồng tốt là **chờ người dùng kích hoạt tính năng → kiểm quyền → giải thích khi cần → request qua OS → xử lý granted/denied → kiểm lại khi dùng lần sau**. Không xin camera, microphone, vị trí và notifications cùng lúc khi mở splash screen chỉ vì manifest có đủ các quyền này.

### 7.1. Activity Result API với quyền camera

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat

class NoteCameraActivity : ComponentActivity() {
    private val requestCamera =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted) {
                openCameraFeature()
            } else {
                showCameraDeniedState()
            }
        }

    fun onCaptureTapped() {
        when {
            ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.CAMERA
            ) == PackageManager.PERMISSION_GRANTED -> {
                openCameraFeature()
            }

            shouldShowRequestPermissionRationale(
                Manifest.permission.CAMERA
            ) -> {
                showCameraExplanation(
                    onContinue = {
                        requestCamera.launch(
                            Manifest.permission.CAMERA
                        )
                    },
                    onSkip = {
                        showNoCameraAlternative()
                    }
                )
            }

            else -> {
                requestCamera.launch(
                    Manifest.permission.CAMERA
                )
            }
        }
    }

    // Chức năng UI/camera do dự án triển khai.
    private fun openCameraFeature() { /* ... */ }
    private fun showCameraDeniedState() { /* ... */ }
    private fun showNoCameraAlternative() { /* ... */ }
    private fun showCameraExplanation(
        onContinue: () -> Unit,
        onSkip: () -> Unit,
    ) { /* ... */ }
}
~~~

Đoạn này minh họa **runtime permission**, không bao gồm implementation CameraX/camera API, FileProvider/URI, lifecycle hoặc error handling của camera. Manifest phải có quyền tương ứng khi đường API cần. Với Compose, có thể dùng **rememberLauncherForActivityResult**; nguyên tắc ownership và tránh tự request khi recomposition không đổi.

### 7.2. shouldShowRequestPermissionRationale không định danh một trạng thái duy nhất

Nếu trả **false**, có thể là chưa request lần đầu, trạng thái OS/policy hoặc tình huống không hiện rationale; không thể suy chắc người dùng đã chọn “Don't ask again” chỉ từ một Boolean. Không tự mở Settings ngay ở lượt đầu. Khi không thể request lại qua dialog, cung cấp hướng dẫn đến Settings nếu phù hợp và để người dùng **tự quyết định**.

### 7.3. Permission có thể biến mất sau khi đã granted

Quyền có thể được user rút lại từ Settings, tự reset nếu app ít dùng hoặc chỉ cấp cho một phiên, tùy phiên bản/quyền. Không giữ một biến global **cameraGranted=true** mãi mãi. Khi bắt đầu một phiên capture mới, kiểm trạng thái hiện tại; nếu quyền thay đổi, hủy capture/stream đúng cách và cập nhật UI.

### 7.4. Không có quyền vẫn có thể tiếp tục

~~~text
Chụp ảnh -> User chọn Không cho phép
  -> Không gọi Camera API
  -> Hiển thị lựa chọn:
     [Tiếp tục không có ảnh]
     [Chọn ảnh từ picker]
     [Tìm hiểu cách cấp camera] khi cần
~~~

Nếu camera là tính năng phụ, người dùng vẫn phải nhập/lưu phiếu bằng văn bản. Từ chối permission không nên dẫn tới logout, xóa ghi chú hoặc thông báo “đã lưu ảnh” giả.

### 7.5. Tách các quyền theo ngữ cảnh nghiệp vụ

Một phiên ghi âm cần microphone; một phiên chụp ảnh không nên tự xin cả contacts và location. Nếu luồng cần đồng thời camera + microphone (quay video có tiếng), giải thích rõ từng mục đích, dùng RequestMultiplePermissions khi hợp lý và xử lý kết quả từng quyền. Đừng coi kết quả cấp một quyền là đã có mọi quyền.

Nguồn tham khảo: <https://developer.android.com/training/permissions/requesting>.

## 8. Android: vị trí, media, thông báo và quyền nhạy cảm

### 8.1. Approximate, precise và background location

| Phạm vi | Tình huống FieldNotes hợp lý | Hệ quả |
|---|---|---|
| **COARSE/approximate** | User chọn gắn khu vực ước lượng của phiếu | App phải xử lý khi chỉ có vị trí gần đúng |
| **FINE/precise** | Có yêu cầu kỹ thuật thực sự về tọa độ GPS chính xác | Chỉ xin khi tính năng đòi hỏi và nêu lý do |
| **BACKGROUND_LOCATION** | Một tính năng theo dõi hiện trường liên tục, thật sự là core feature | Cần chính sách quyền nền, rationale/Settings và duyệt Play theo quy định |
| **Không dùng vị trí** | User nhập địa chỉ hoặc chọn điểm trên bản đồ | Không cần xin location permission |

Khi dùng ACCESS_FINE_LOCATION, Android hiện đại có thể cho người dùng chọn **approximate**; app không được tự coi được cấp precise chỉ vì manifest khai báo FINE. Với background location, Android 11 trở lên dùng đường cấp quyền trong **Settings**, không nên xin foreground và background đồng thời. Nếu user chỉ cấp foreground, không được bí mật thu thập trong background.

Nguồn: <https://developer.android.com/develop/sensors-and-location/location/permissions/background>.

### 8.2. Notification permission

**POST_NOTIFICATIONS** áp dụng cho runtime notification permission trên Android 13/API 33 trở lên theo quy tắc OS/targetSdk. Người dùng từ chối **thông báo** vẫn có thể lưu và đồng bộ ghi chú theo chính sách; app nên hiển thị lịch sử/nhãn trạng thái trong giao diện thay vì ép bật notification. Phân biệt quyền hiển thị notification với **server push token**, channel settings và việc app có thực sự gửi dữ liệu sang bên thứ ba hay không.

### 8.3. Ảnh/video theo phiên bản Android

Với thao tác **chọn vài ảnh**, Photo Picker thường đủ. Khi app tự xây thư viện ảnh hoặc truy cập media hàng loạt, nhóm quyền media của Android 13 trở đi và **selected-photos access** trên một số phiên bản cần được thiết kế riêng. Không tự thêm READ_MEDIA_IMAGES, READ_MEDIA_VIDEO, READ_MEDIA_VISUAL_USER_SELECTED chỉ vì có trường đính ảnh.

Quan trọng: **người dùng chọn một URI qua picker** không có nghĩa app có quyền dùng tất cả ảnh khác, và quyền URI được cấp có scope/thời gian cụ thể. Nếu cần xử lý ảnh sau restart hoặc upload background, dùng cơ chế lưu quyền URI hay copy dữ liệu an toàn theo API cho phép, tránh dựa vào một URI tạm đã hết hiệu lực.

### 8.4. Quyền đặc biệt và chính sách kho ứng dụng

All-files access, SMS/call log, background location, các loại foreground service, exact alarms và accessibility service có thể có cơ chế đặc biệt và/hoặc biểu mẫu/phê duyệt bổ sung. Một permission **không được biến thành hợp lệ chỉ vì Android cho phép khai báo**. Phải đánh giá core use case, API ít quyền hơn, user benefit và chính sách Google Play.

Trong Play Console, có các **permission declarations** cho quyền high-risk/sensitive thuộc phạm vi yêu cầu; không nhầm chúng với **Data safety form**. Xem: <https://support.google.com/googleplay/android-developer/answer/9214102>.

### 8.5. INTERNET không có prompt ≠ không có trách nhiệm privacy

INTERNET là ví dụ quyền được khai báo trong manifest nhưng không cần runtime consent kiểu camera. Nếu app gửi **body ghi chú, ảnh, ID tài khoản, token** lên backend, dữ liệu vẫn rời thiết bị và có thể thuộc phạm vi Data safety/Privacy policy. Đừng dùng “không hiện prompt hệ thống” làm bằng chứng “không thu thập dữ liệu”.

## 9. Kiểm manifest Android trong artifact phát hành

### 9.1. Kiểm theo đúng release variant

1. Chọn **release variant/flavor** và targetSdk sẽ thực sự nộp.
2. Xem **Merged Manifest** và lý do mỗi permission/service được merge.
3. Kiểm **APK/AAB artifact** cuối thay vì tin debug manifest.
4. Đối chiếu permission, uses-feature, service type, exported components với inventory.
5. Kiểm SDK thêm quyền/khả năng ngoài ý muốn.
6. Test runtime flows trên các OS và targetSdk được hỗ trợ.
7. Đối chiếu Data safety, Play permission declarations và privacy policy với bản build.
8. Lưu bằng chứng: build/version, manifest permission list, test cases và owner quyết định.

### 9.2. Bảng trace của FieldNotes

| Tính năng | Build declaration | Hành vi runtime | Điều phải nói với người dùng |
|---|---|---|---|
| Chụp qua Camera API | CAMERA, hardware optional theo yêu cầu | Xin lúc bấm chụp; từ chối có fallback | Ảnh được đính phiếu và sync ra sao |
| Chọn ảnh đã có | Photo Picker, không xin broad library nếu không cần | Chỉ item user chọn | Ảnh có upload/retention hay không |
| Gắn vị trí | COARSE/FINE đúng mức | Chỉ truy cập khi user yêu cầu, handle approximate | Vị trí gắn vào phiếu, nơi nhận và quyền xóa |
| Báo sync xong | POST_NOTIFICATIONS khi áp dụng | Request khi user bật nhắc nhở | Notification vs xử lý dữ liệu push |
| Đồng bộ phiếu | INTERNET + work declarations theo task | Có trạng thái pending/synced | Backend lưu nội dung/ảnh và policy |

**Lỗi quy trình:** dependency media vừa cập nhật thêm permission mới, nhưng team chỉ xem app/src/main/AndroidManifest.xml cũ. Play đánh giá artifact có permission mà app chưa giải trình. Cách phòng tránh: **so sánh manifest diff và SDK data flow trong mỗi release**, không chỉ lần phát hành đầu.

## 10. iOS Info.plist: purpose strings phải khớp API được sử dụng

Trên iOS, khi ứng dụng truy cập nhiều loại **protected resources**, hệ điều hành hiện hộp thoại có lời giải thích từ **Info.plist usage-description keys**. Nếu một API yêu cầu purpose string mà app không có khóa phù hợp, thao tác truy cập có thể bị hệ thống từ chối hoặc chấm dứt ứng dụng theo cơ chế OS. Vì vậy **đừng đợi runtime dialog mới phát hiện Info.plist thiếu**.

### 10.1. Các khóa phổ biến để biết, không phải để copy tất cả

| iOS key | Dùng trong tình huống nào? | Ví dụ purpose cụ thể |
|---|---|---|
| **NSCameraUsageDescription** | App trực tiếp dùng camera API | Chụp ảnh minh chứng cho phiếu đang mở |
| **NSMicrophoneUsageDescription** | App ghi âm qua microphone | Ghi chú âm thanh do user khởi động |
| **NSPhotoLibraryUsageDescription** | App yêu cầu đọc/quản lý thư viện ảnh bằng PhotoKit theo API áp dụng | Chọn và đọc các ảnh được user cấp quyền để đính phiếu |
| **NSPhotoLibraryAddUsageDescription** | App chỉ cần thêm ảnh vào Photos theo add-only access | Lưu ảnh biên bản do user chọn vào thư viện |
| **NSLocationWhenInUseUsageDescription** | App xin vị trí khi đang sử dụng | Gắn vị trí hiện tại vào phiếu |
| **NSLocationAlwaysAndWhenInUseUsageDescription** | App thực sự cần Always location theo Core Location | Theo dõi hành trình tác vụ theo thiết kế được phép |
| **NSContactsUsageDescription** | App truy cập danh bạ qua API bảo vệ | Chọn liên hệ làm người nhận phiếu, nếu thật sự có feature |
| **NSSpeechRecognitionUsageDescription** | App dùng Speech Recognition API | Chuyển ghi âm thành văn bản khi user chọn |
| **NSLocalNetworkUsageDescription** | App dùng local network access thuộc phạm vi yêu cầu | Tìm thiết bị đo trong cùng mạng nội bộ |
| **NSUserTrackingUsageDescription** | App cần App Tracking Transparency request trong trường hợp tracking | Giải thích cụ thể tracking thực tế và mục đích (nếu có) |

Tên khóa và yêu cầu thay đổi theo **API, OS, target, tài nguyên và tính năng**. Không dùng NSUserTrackingUsageDescription nếu app không tracking; **ATT là một workflow riêng**. Với notifications, thường app dùng **UNUserNotificationCenter.requestAuthorization** chứ không tự đặt một khóa NSNotificationsUsageDescription không tồn tại rồi coi là đủ.

Ví dụ chính thức: <https://developer.apple.com/documentation/bundleresources/information-property-list/nscamerausagedescription> và <https://developer.apple.com/documentation/bundleresources/information-property-list/nslocationwheninuseusagedescription>.

### 10.2. Ví dụ Info.plist của một app có camera và vị trí khi dùng

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>NSCameraUsageDescription</key>
    <string>
        Cho phép chụp ảnh minh chứng cho phiếu bạn đang tạo.
    </string>
    <key>NSLocationWhenInUseUsageDescription</key>
    <string>
        Cho phép gắn vị trí hiện tại khi bạn chọn Gắn vị trí.
    </string>
</dict>
</plist>
~~~

Mẫu này chỉ trình bày **những khóa privacy liên quan**; **không phải Info.plist hoàn chỉnh** của một target Xcode. Nếu app không dùng API camera/GPS, bỏ các key không cần thiết khỏi cấu hình mẫu. Nếu app dùng microphone/PhotoKit theo phạm vi cần bảo vệ, thêm khóa tương ứng và test.

### 10.3. Xcode có thể tạo Info.plist từ build settings

Một dự án Xcode có thể dùng **Generate Info.plist File** và khai báo privacy strings qua Target → Info hoặc build settings, thay vì có một file Info.plist thủ công trong source tree. Vì thế **kiểm target/bundle artifact cuối**, không chỉ tìm file Info.plist trong repository. Nếu app có extension/widget/Share Extension với chức năng riêng, xem yêu cầu và target tương ứng; không mặc định chuỗi ở app target luôn được bundle vào extension.

### 10.4. Bản địa hóa với InfoPlist.strings

Thông điệp trong system prompt phải phù hợp locale của app. Một cách là có resources **vi.lproj/InfoPlist.strings**, **en.lproj/InfoPlist.strings** hoặc cấu hình localization tương đương:

~~~text
/* Ví dụ nội dung InfoPlist.strings tiếng Việt */
"NSCameraUsageDescription" =
  "Cho phép FieldNotes chụp ảnh minh chứng đính vào phiếu.";
"NSLocationWhenInUseUsageDescription" =
  "Cho phép gắn vị trí hiện tại vào phiếu khi bạn yêu cầu.";
~~~

Đây là **định dạng strings resource**, không phải Info.plist XML. Khi test, phải xác nhận **OS thực sự hiển thị bản dịch** trong hộp thoại sau khi build; không chỉ xác nhận file resource có tồn tại. Đừng dịch một bản “chỉ khi người dùng chọn” thành “luôn truy cập vị trí” ở ngôn ngữ khác.

### 10.5. Thiếu purpose string có thể chỉ lộ ở nhánh ít người dùng

Ví dụ team kiểm luồng chọn ảnh qua PhotosPicker và không thấy prompt; một nút chỉnh ảnh nâng cao lại gọi **PHPhotoLibrary** trực tiếp và cần usage description. Nếu chỉ test picker happy path, có thể bỏ sót một API được gọi ở tính năng ít dùng. Audit **call sites, SDK code paths và target bundle** chứ không chỉ ảnh chụp màn hình chính.

## 11. iOS: runtime authorization và graceful degradation

**Có NSCameraUsageDescription không đồng nghĩa đã có quyền camera.** Khi code dùng API bảo vệ, iOS còn quản lý trạng thái authorization và quyết định của người dùng. Tầng UI phải phân biệt **notDetermined**, **authorized**, **denied/restricted**, và các trạng thái **limited/add-only/temporary** theo từng resource.

### 11.1. Xin quyền camera từ AVFoundation

~~~swift
import AVFoundation
import Foundation

func mayOpenCamera() async -> Bool {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized:
        return true

    case .notDetermined:
        return await AVCaptureDevice.requestAccess(for: .video)

    case .denied, .restricted:
        return false

    @unknown default:
        return false
    }
}
~~~

Đây là **hàm kiểm/xin quyền**, chưa tạo AVCaptureSession hay render preview. Nó chỉ nên được gọi khi người dùng kích hoạt **Chụp ảnh**, không tự chạy mỗi lần View xuất hiện. Ngoài permission, xử lý thiết bị không có camera hoặc camera đang bận, lỗi file/ảnh và vòng đời session.

Nếu user từ chối, ứng dụng có thể cho **chọn ảnh đã có**, tiếp tục nhập phiếu hoặc giải thích cách mở Settings khi họ chủ động muốn bật camera. Không tự gọi requestAccess liên tục khi denied.

### 11.2. iOS PhotosPicker không đồng nghĩa PhotoKit read access

~~~swift
import SwiftUI
import PhotosUI

struct NotePhotoPicker: View {
    @State private var selectedItem: PhotosPickerItem?

    var body: some View {
        PhotosPicker(
            selection: $selectedItem,
            matching: .images
        ) {
            Label("Chọn ảnh cho phiếu", systemImage: "photo")
        }
        .onChange(of: selectedItem) { _, item in
            // Tầng model/service sẽ xử lý selected item
            // và đọc dữ liệu theo API phù hợp.
        }
    }
}
~~~

API .onChange dạng hai tham số trong ví dụ cần deployment target hỗ trợ; nếu hỗ trợ iOS cũ hơn, dùng overload phù hợp. Đây là UI **chọn ảnh**, chưa lưu byte vào phiếu. Với PhotosPicker, app có thể nhận **ảnh user chọn** mà không cần xin quyền đọc toàn bộ Photos library. Nếu dùng PHPhotoLibrary trực tiếp, status có thể là **limited** thay vì full; code không được xem limited như denied hoặc full access.

### 11.3. Vị trí: When In Use và Always là hai nhu cầu khác nhau

- **NSLocationWhenInUseUsageDescription**: dùng khi app xin quyền vị trí khi đang sử dụng.
- **NSLocationAlwaysAndWhenInUseUsageDescription**: dùng khi xin Always authorization theo điều kiện Core Location; thông thường cũng cần mô tả When In Use theo hướng dẫn.
- Trạng thái độ chính xác **reduced/full** có thể khác phạm vi thời gian **When In Use/Always**; không gộp thành một Boolean locationGranted.
- Với một nút “Gắn vị trí hiện tại” trong FieldNotes, **When In Use** là hướng phù hợp hơn so với Always.
- Nếu cần truy cập ở nền, phải có nhu cầu thật, cấu hình nền tảng/phạm vi OS thích hợp và giải thích minh bạch; **purpose string không tự bật background execution**.

Nguồn: <https://developer.apple.com/documentation/corelocation/requesting-authorization-to-use-location-services>.

### 11.4. Microphone, speech và notification

Nếu ghi âm chú thích, microphone cần purpose string và permission path theo API AVFoundation. Nếu còn dùng **Speech Recognition** để chuyển tiếng nói thành chữ, xem các yêu cầu authorization/usage-description riêng cho speech. Không coi quyền microphone là quyền dùng mọi chức năng xử lý âm thanh.

Thông báo iOS có luồng **UNUserNotificationCenter.requestAuthorization** riêng; không thay nó bằng một khóa Info.plist tưởng tượng. Push notifications còn có entitlement/capability và registration/token/endpoint theo cấu hình dự án. Người dùng từ chối thông báo không được làm mất chức năng lưu và đọc phiếu; hiển thị trạng thái trong app.

### 11.5. Trạng thái restricted/denied phải dẫn tới UX khác nhau

Một thiết bị được quản lý hoặc parental control có thể **restricted**, không đồng nghĩa user chỉ cần nhấn Settings để bật. App nên:

1. Không gọi protected API khi authorization không cho phép.
2. Nêu tính năng nào không thực hiện được, lý do ở mức biết chắc.
3. Có fallback: nhập thủ công, picker, không đính media, xem cache.
4. Chỉ hướng dẫn Settings khi hành động có thể hữu ích và người dùng tự lựa chọn.
5. Kiểm lại trạng thái sau khi app quay foreground, không giữ biến granted vĩnh viễn.
6. Không tạo vòng lặp modal permission hoặc che nội dung app khi user đã từ chối.

## 12. PrivacyInfo.xcprivacy: không phải Info.plist và không phải runtime permission

Apple sử dụng **privacy manifest** có tên **PrivacyInfo.xcprivacy**, là một **property list** trong resource bundle của app hoặc SDK. Nó mô tả các thực hành privacy liên quan dữ liệu và những **required-reason APIs** được sử dụng. Đây là lớp khai báo riêng với NSCameraUsageDescription hay dialog requestAccess.

### 12.1. Các nhóm khai báo thường gặp

| Thành phần privacy manifest | Vai trò |
|---|---|
| **NSPrivacyCollectedDataTypes** | Danh sách loại dữ liệu thu thập, purpose, linked/tracking theo cấu trúc Apple định nghĩa |
| **NSPrivacyAccessedAPITypes** | Categories của required-reason APIs và danh sách lý do được Apple cho phép |
| **NSPrivacyTracking** | App/SDK có tracking theo định nghĩa liên quan hay không |
| **NSPrivacyTrackingDomains** | Các domain tracking thuộc phạm vi cần khai báo |

Bên trong từng mục có các khóa/conventions do Apple định nghĩa, ví dụ **NSPrivacyCollectedDataType**, **NSPrivacyCollectedDataTypePurposes**, **NSPrivacyAccessedAPIType**, **NSPrivacyAccessedAPITypeReasons**. Các giá trị **data categories, purpose values, API categories và approved reason codes phải lấy đúng từ tài liệu Apple theo phiên bản hiện hành**; không tự điền văn bản tùy ý vào trường yêu cầu mã hợp lệ.

### 12.2. Tại sao không nên copy một manifest rỗng?

Ví dụ một app có API cho phép chọn ảnh và upload ảnh lên backend, hoặc SDK sử dụng API thuộc required-reason list: nếu file **PrivacyInfo.xcprivacy** của app khai báo “không thu thập gì, không dùng API cần reason” một cách mù quáng, có thể gây sai lệch với hành vi. Trong trường hợp thu thập ảnh chỉ qua SDK, SDK cần manifest của mình theo trách nhiệm; app developer vẫn chịu trách nhiệm hiểu luồng dữ liệu để khai báo chính xác ở App Store Connect.

**Không tự thêm một reason code giả chỉ để làm biến mất warning**: required-reason APIs chỉ được dùng cho những **approved reasons thực sự phù hợp** với cách app/SDK sử dụng. Nếu không có lý do được phép, tìm API/giải pháp khác thay vì khai báo sai.

### 12.3. Cách tạo và kiểm tra privacy manifest

1. Trong Xcode, tạo resource loại **App Privacy File** nếu app/target cần khai báo, tên mặc định **PrivacyInfo.xcprivacy**.
2. Gắn nó vào đúng **target/bundle resources**.
3. Khai báo dữ liệu do **chính app** thu thập và required-reason APIs do code app sử dụng; SDK có manifest của SDK theo phạm vi.
4. Kiểm các **third-party SDK** đang dùng, đặc biệt SDK thuộc danh sách yêu cầu manifest/signature.
5. Khi tạo archive/distribution, tạo **privacy report** từ Xcode để xem tổng hợp app + dependency.
6. So report với **privacy inventory, network inspection và App Store Connect privacy details**.
7. Đảm bảo property-list chỉ chứa **key và value hợp lệ**; App Store Connect có thể từ chối invalid manifest.
8. Lưu bằng chứng build/version, nguồn SDK và quyết định của privacy reviewer.

Nguồn Apple:
- <https://developer.apple.com/documentation/bundleresources/privacy-manifest-files>
- <https://developer.apple.com/documentation/bundleresources/describing-data-use-in-privacy-manifests>
- <https://developer.apple.com/support/third-party-SDK-requirements/>

### 12.4. Third-party SDK privacy manifest không bảo đảm SDK vô hại

Một SDK có thể có manifest hợp lệ nhưng phiên bản tích hợp hoặc cấu hình thực tế của app lại tạo network calls ngoài dự kiến. Developer phải audit **SDK code path, configuration flags, network domains, dữ liệu, runtime behavior và privacy manifest**. Không coi báo cáo Xcode là bằng chứng duy nhất rằng tất cả hành vi đã được khai báo đúng.

### 12.5. App Tracking Transparency là trường hợp riêng

Nếu ứng dụng thực hiện **tracking theo định nghĩa Apple**, có thể phải dùng **App Tracking Transparency (ATT)** và **NSUserTrackingUsageDescription**, xử lý quyền tương ứng, bên cạnh nghĩa vụ privacy details/manifest. ATT không tự hợp thức hóa fingerprinting; required-reason APIs phải có lý do hợp lệ và dùng đúng mục đích. Nếu FieldNotes chỉ lưu ghi chú và đồng bộ nội dung phục vụ công việc, không mặc định nó là app tracking; **không thêm ATT prompt chỉ vì app dùng analytics nội bộ**, mà cần kiểm chính xác SDK có tracking xuyên app/site/third-party data theo định nghĩa chính sách hay không.

Nguồn: <https://developer.apple.com/support/user-privacy-and-data-use/>.

## 13. App Store Connect Privacy Details và Google Play Data safety

**Thông tin trên store listing không phải tập hợp quyền OS.** Nó mô tả thực hành thu thập/chia sẻ/bảo vệ dữ liệu, bao gồm mã SDK tích hợp, theo định nghĩa riêng của từng nền tảng. Một app có thể **không xin runtime permission** nhưng vẫn thu thập ID tài khoản và nội dung ghi chú qua network.

### 13.1. App Store Connect: App Privacy Details

Apple yêu cầu mô tả các loại dữ liệu app và bên thứ ba thu thập, mục đích sử dụng, dữ liệu có liên kết người dùng hay không và có dùng cho tracking theo định nghĩa Apple hay không. Không phải mọi dữ liệu đọc trên thiết bị đều được tính là “collected” theo định nghĩa store; cần áp đúng cách Apple định nghĩa, các ngoại lệ/tiêu chí và trường hợp chỉ xử lý tạm.

Ví dụ FieldNotes (chỉ khi có hành vi như giả định):

| Dữ liệu | Hành vi thực tế | Cần xem xét khi điền Privacy Details |
|---|---|---|
| Nội dung phiếu | Upload lên backend theo tài khoản | Data type phù hợp, app functionality, linked-to-user theo thực tế |
| Ảnh đính kèm | User chọn ảnh, sync lên server | User content/photos; có metadata EXIF hoặc location không? |
| Vị trí trong phiếu | User chọn gắn tọa độ rồi upload | Precise/approximate location và mục đích thực |
| Crash analytics | SDK gửi device/diagnostic metadata | Diagnostics/identifiers tùy SDK và định nghĩa |
| Tracking quảng cáo | Không có trong ví dụ | Không khai báo là đang tracking chỉ vì có Internet |

**Đừng dùng bảng này như một privacy label hoàn chỉnh**. Phải dựa trên data inventory, loại dữ liệu thực tế, SDK configuration, cách liên kết với tài khoản và các biểu mẫu trong App Store Connect. Xem <https://developer.apple.com/app-store/app-privacy-details/>.

### 13.2. Google Play Data safety

Google Play Data safety yêu cầu khai báo việc thu thập/chia sẻ các **data types** thuộc phạm vi, mục đích, security practices và những lựa chọn liên quan theo hướng dẫn Play Console. Theo hướng dẫn, **collect thường liên quan truyền dữ liệu ra khỏi thiết bị**, bao gồm hành vi SDK; **ephemeral processing, sharing và exceptions có điều kiện riêng**, không tự suy tất cả network requests có cách trả lời giống nhau.

Những câu hỏi chính:

1. **App hoặc SDK có gửi data type nào ra khỏi thiết bị?**
2. Dữ liệu được **dùng cho app functionality, analytics, security, personalization, advertising** hay mục đích nào thực?
3. **Data sharing** với bên thứ ba có thuộc định nghĩa Play không, và ngoại lệ nào áp dụng?
4. Dữ liệu được thu thập **bắt buộc hay tùy chọn** theo định nghĩa Play?
5. Có **encryption in transit**, chính sách deletion và cơ chế yêu cầu xóa không?
6. SDK nào gửi **identifiers, crash data, location, user content** hoặc các trường khác?
7. Các version/region hiện đang phân phối có hành vi khác nhau không, biểu mẫu toàn app phản ánh thế nào?
8. Nếu bản phát hành mới thêm SDK, form/policy có phải cập nhật không?

Nguồn chính thức: <https://support.google.com/googleplay/android-developer/answer/10787469>.

### 13.3. Permission Declaration Form khác Data safety

Play Console có thể yêu cầu **Permissions Declaration Form** khi artifact xin quyền high-risk/sensitive thuộc policy (ví dụ một số SMS/Call Log permissions hoặc loại khác tùy chính sách). Điều này **không thay** Data safety, privacy policy hay runtime rationale. Một app có Data safety hoàn chỉnh vẫn có thể bị chặn vì khai báo permission không phù hợp, và ngược lại.

Nguồn: <https://support.google.com/googleplay/android-developer/answer/9214102>.

### 13.4. Một bảng đối chiếu để tránh nhầm

| Hạng mục | Câu hỏi | Có thay cho mục khác không? |
|---|---|---|
| AndroidManifest | App xin/khai báo capability nào? | Không thay user consent hay Data safety |
| Android rationale/runtime | User có cho phép truy cập camera/location không? | Không thay privacy policy |
| iOS Info.plist NS…UsageDescription | Vì sao app cần protected resource ở prompt OS? | Không thay PrivacyInfo.xcprivacy |
| PrivacyInfo.xcprivacy | App/SDK có data practices/required-reason APIs nào? | Không thay App Store Connect privacy label |
| App Store Connect Privacy Details | User thấy app thu thập/link/track gì? | Không thay usage string/runtime permission |
| Google Play Data safety | User thấy dữ liệu app thu thập/chia sẻ/bảo vệ ra sao? | Không thay manifest/permission declarations |
| Privacy policy | Quyền, mục đích, lưu giữ, chia sẻ, xóa và liên hệ theo pháp lý/chính sách | Không tự cấp quyền OS |

### 13.5. Release statement phải khớp code đang phân phối

Một Play listing có thể chịu tác động của **nhiều phiên bản app** hiện còn đang phân phối; App Store Connect cũng có rule metadata khi thay đổi SDK/tính năng. Đừng chỉ kiểm một debug build và một feature flag tại môi trường staging. Nên lưu **release matrix theo vùng/quyền account/build/SDK** và cập nhật store declarations từ hoạt động **thực sự phát hành**.

## 14. Quyền, entitlement và background capability không phải cùng thứ

Trên iOS, một số tính năng cần **Signing & Capabilities/entitlements**, background modes hoặc cấu hình provisioning bên cạnh runtime authorization và Info.plist. Trên Android, foreground services/background tasks cũng có các ràng buộc về manifest, quyền và policy theo OS. Không cố dùng một purpose string để thay một entitlement hay cho phép tác vụ nền vượt giới hạn OS.

### 14.1. Ví dụ ba chức năng khác nhau

| Chức năng | Android | iOS |
|---|---|---|
| Gắn vị trí một lần | COARSE/FINE khi cần; request runtime | When In Use string + Core Location authorization |
| Gửi push thông báo | Notification channels/permissions khi áp dụng, token/service | UNUserNotificationCenter permission, push capability/entitlement và APNs integration theo config |
| Đồng bộ nội dung phiếu offline | WorkManager/OS constraints, INTERNET, bảo vệ DB | Persistent outbox, BGTaskScheduler/background URLSession theo loại công việc, entitlement/modes khi áp dụng |

**Cho phép microphone** không tự cho phép ghi âm trong mọi điều kiện background. **Được cấp location When In Use** không phải quyền Always. **Đã khai NSCameraUsageDescription** không phải là entitlement mở camera ngoài sandbox.

### 14.2. Khi app không hoạt động, phải có đường xử lý trạng thái

Nếu sync tác vụ nền chưa được OS chạy hoặc user đã từ chối notification, người dùng vẫn có thể mở app và thấy **“Đã lưu trên thiết bị — chờ đồng bộ”**. Không báo “Đã đồng bộ” chỉ vì app đã đăng ký background task hoặc permission. Platform declarations là điều kiện truy cập/hợp lệ; **business result phải dựa transaction/server ACK thực tế**.

## 15. Audit SDK bên thứ ba và đường dữ liệu không hiển thị trong UI

Tính năng được người dùng nhìn thấy chỉ là một phần của ứng dụng. Crash reporter, SDK xác thực, analytics, media picker, bản đồ, push notification, payment hoặc thư viện network có thể **gọi API, thêm permission, sinh network traffic và sử dụng dữ liệu** ngay khi khởi tạo hoặc khi một event xảy ra. Người chịu trách nhiệm bản phát hành cần hiểu các đường này.

### 15.1. Mẫu SDK inventory

| Thuộc tính | Cần kiểm cụ thể |
|---|---|
| SDK/name/version | Tên dependency, version thực phát hành, artifact/source |
| Lý do dùng | Tính năng nào sử dụng SDK; có thể bỏ/đổi không? |
| Permissions/Capabilities | Android merged manifest; iOS usage keys, entitlements hoặc required reasons |
| Data accessed | Identifiers, diagnostics, location, user content, token, metadata |
| Network destinations | Domain/endpoint, thời điểm gọi, trực tiếp hay qua SDK |
| Purpose | App functionality, analytics, crash, security, quảng cáo/tracking… |
| Third-party use | SDK có dùng data cho mục đích riêng khác của app không? |
| Data retention/region | Lưu bao lâu, ở đâu, có xóa/rút consent theo chính sách không? |
| Privacy artifacts | Privacy manifest/signature, SDK disclosures, Play SDK guidance |
| Test evidence | Release build, observed traffic, user action, denied/opt-out behavior |

### 15.2. Một SDK có thể thêm permission không được mô tả

~~~text
Tính năng FieldNotes:
  Chọn ảnh minh chứng qua Android Photo Picker.

Thư viện ảnh trước đó:
  Chỉ xử lý URI do picker cung cấp.

Phiên bản mới của SDK:
  Android manifest thêm permission media diện rộng;
  iOS code có thể gọi API thuộc privacy declaration mới.

Kết quả:
  Behavior sản phẩm có thể chưa đổi,
  nhưng artifact và nghĩa vụ khai báo đã thay đổi.
~~~

Cần xác minh SDK có thật sự sử dụng đường quyền mới không. Nếu không cần, loại bỏ/configure theo hướng dẫn chính thức; nếu cần, cập nhật UI, purpose strings, inventory và store declarations. Không “khóa” privacy form cũ qua mọi lần nâng dependency.

### 15.3. Privacy manifest của SDK và chữ ký

Apple có danh sách **third-party SDKs thuộc nhóm phải có privacy manifest và signature trong những trường hợp phân phối quy định**. Người tích hợp cần kiểm version và dạng phân phối của SDK (đặc biệt binary dependencies), chứ không tự tạo một PrivacyInfo.xcprivacy trong app để giả vờ thay mọi khai báo của SDK. Privacy report từ Xcode giúp tổng hợp thông tin nhưng vẫn phải đọc **SDK privacy documentation** và hành vi network thực.

### 15.4. Analytics event có thể chứa dữ liệu vượt mong đợi

Một lỗi thường gặp là log event:

~~~text
event = note_saved
fields = {
  title: "Máy bơm phòng kỹ thuật",
  body: "Nội dung kiểm tra...",
  attachment_url: "...",
  precise_location: "..."
}
~~~

Các trường này có thể là dữ liệu người dùng/khách hàng nhạy cảm, bị chuyển tới nhà cung cấp analytics ngoài mục đích người dùng mong đợi. Một thiết kế tốt dùng **event name, success/failure flag, dữ liệu tổng hợp hoặc ID giả danh** đã qua privacy review thay vì body ghi chú, raw ảnh, token hay vị trí chính xác. Nếu SDK thu thập thiết bị/identifier tự động, vẫn cần xem Data safety/App Privacy Details và mục đích của SDK.

### 15.5. Denied/revoked phải ảnh hưởng network behavior đúng

Nếu user **không đồng ý** một luồng thu thập tùy chọn hoặc rút lựa chọn, app phải áp policy thực tế: dừng SDK/telemetry không được phép, không chỉ ẩn nút UI. Nếu quyền camera bị rút, app dừng truy cập camera; nhưng điều đó **không tự động có nghĩa xóa mọi ảnh trước đó** hay xóa phiếu offline. Quy tắc ngừng xử lý, retention, deletion và user request cần được định nghĩa riêng theo pháp luật/chính sách và hợp đồng sản phẩm.

### 15.6. Audit nhiều flavor và nhiều tài khoản

Một flavor enterprise có thể không có analytics còn flavor consumer có. Một user đăng nhập có thể bật sync trong khi guest chỉ lưu local. Phải xác định **tất cả build/region/account states thực phân phối** và khai báo theo định nghĩa kho ứng dụng; không lấy sự vắng mặt của SDK trong debug/test để kết luận mọi bản phát hành đều không thu thập.

## 16. Vòng đời dữ liệu: quyền bị rút không làm dữ liệu đã thu thập tự biến mất

Cấp quyền, truy cập tài nguyên, lưu cục bộ, gửi server, duy trì backup và xóa là **các giai đoạn khác nhau**. Việc người dùng tắt camera/vị trí trong Settings thường chặn các lần truy cập tương lai, **không tự xóa dữ liệu đã được lưu/upload**. Nếu sản phẩm có nút “Xóa vị trí khỏi phiếu”, phải thực sự cập nhật bản ghi, outbox, server và backup/retention theo chính sách.

### 16.1. Chu trình có thể kiểm tra

~~~mermaid
flowchart TD
    ASK["User chọn tính năng"] --> AUTH{"Quyền/đường picker hợp lệ?"}
    AUTH -- "Không" --> FALLBACK["Giải thích, fallback, không đọc tài nguyên"]
    AUTH -- "Có" --> READ["Truy cập tối thiểu"]
    READ --> LOCAL["Lưu cục bộ theo chính sách"]
    LOCAL --> SYNC{"User bật sync?"}
    SYNC -- "Không" --> KEEP["On-device retention / deletion"]
    SYNC -- "Có" --> UP["Upload backend được mô tả"]
    UP --> SERVER["Retention, access, deletion trên server"]
    SERVER --> REMOVE["Xóa/rút consent theo policy khi áp dụng"]
~~~

Một permission OS cho phép một lần READ không phải **ủy quyền vô hạn cho mọi giai đoạn** sau đó. Privacy policy phải giải thích phù hợp với các giai đoạn app thật sự triển khai.

### 16.2. Offline outbox ảnh hưởng quyền riêng tư ra sao?

Ví dụ user đã chọn IMG-7 và tạo phiếu offline. **Outbox** đang chờ upload ảnh. Khi user tắt đồng bộ trước khi worker gửi, sản phẩm cần chính sách rõ: có hủy pending upload hay không, dữ liệu vẫn giữ trên máy không, xóa phiếu có xóa ảnh staging không. Việc người dùng **thu hồi quyền đọc Photos** không đương nhiên thu hồi byte ảnh **đã copy vào sandbox**. Vì thế privacy controls phải tác động vào **repository và worker**, không chỉ callback permission.

### 16.3. Metadata/EXIF có thể vượt phần người dùng thấy

Một ảnh có thể chứa metadata về thiết bị hoặc vị trí trong EXIF. Nếu upload full file, dữ liệu được gửi **có thể rộng hơn ảnh thuần pixel** mà user nghĩ họ đã chia sẻ. Cân nhắc loại bỏ metadata không cần thiết, hiển thị rõ loại dữ liệu chia sẻ, và cập nhật inventory/labels khi có thông tin vị trí. Không tự suy mọi ảnh đều có GPS, nhưng phải kiểm pipeline bảo toàn hay loại bỏ metadata thật.

### 16.4. Bảo vệ khi thay đổi tài khoản

Khi người dùng đăng xuất tài khoản A rồi vào B:

- Không giữ vị trí/ảnh/ghi chú của A trong UI của B.
- Không để worker pending của A upload bằng token B.
- Không dùng chung local media cache hoặc URI grants ngoài scope được thiết kế.
- Không dùng permission granted làm bằng chứng người dùng mới có quyền xem **dữ liệu tài khoản cũ**.
- Nếu có account-specific data deletion, phục hồi/backup phải theo retention và quyền phù hợp.

Permission thiết bị và **authorization nghiệp vụ/server** là hai tầng khác nhau; một app có CAMERA granted vẫn cần kiểm người dùng được phép thêm ảnh vào dự án nào.

## 17. Kiểm thử quyền, purpose strings và khai báo kho ứng dụng

Một test chỉ xác minh **có popup permission** chưa chứng minh app đúng. Cần kiểm **đúng thời điểm, đúng nội dung, đúng target/locale, hành vi khi từ chối, network/data use thực và khai báo store**.

### 17.1. Những tầng kiểm thử

| Tầng | Cách xác minh | Không tự chứng minh |
|---|---|---|
| Unit/domain | Fake permission manager và feature flags | OS dialog thực |
| Android instrumentation | Runtime grant/deny/revoke, rationale, hardware states | Manifest trên tất cả release flavors |
| iOS simulator/device | Info.plist target, permission states, PhotosPicker, Core Location, camera | Dữ liệu mọi SDK ngoài những đường đã kích hoạt |
| Artifact inspection | APK/AAB merged manifest, IPA Info.plist/resources/privacy report | Chất lượng UX và network thật |
| Network/data flow | Traffic inspection trong môi trường test, SDK configuration | Tất cả hành vi theo vùng/tuổi/feature flag nếu không test |
| Store submission review | Play Console/App Store Connect form và policy checklist | Permission runtime đúng khi user thay quyền |
| Accessibility/localization | TalkBack/VoiceOver, nhiều locale, Dynamic Type | Policy declarations chính xác |

### 17.2. Ma trận Android

| ID | Ca kiểm thử | Expected |
|---|---|---|
| **A01** | First launch chưa dùng camera | Không tự xin CAMERA ở splash |
| **A02** | Bấm Chụp ảnh khi chưa granted | Rationale/prompt đúng theo trạng thái |
| **A03** | Granted camera | Chỉ chụp ảnh trong feature hợp lệ |
| **A04** | Denied camera | Không gọi API; cho ghi chú hoặc picker |
| **A05** | Rút camera từ Settings | Kiểm lại khi dùng; không crash |
| **A06** | Camera hardware không có | Nhánh fallback; app vẫn dùng được |
| **A07** | Photo Picker chọn một ảnh | Không yêu cầu broad media permission |
| **A08** | Cancel picker | Không tạo attachment giả |
| **A09** | URI access hết hạn khi background upload | Có policy copy/persist phù hợp, không giả vờ đã upload |
| **A10** | COARSE được cấp, FINE không có | Feature xử lý approximate |
| **A11** | Foreground location denied | Có nhập vị trí thủ công |
| **A12** | Background location không cần | Không có permission/flow xin nền |
| **A13** | Notification denied | Save/sync vẫn hoạt động; không spam prompt |
| **A14** | Permission bị auto-reset | App kiểm lại lúc thao tác |
| **A15** | Merged manifest dependency thêm permission | Audit/giải quyết quyền thừa |
| **A16** | uses-feature camera required ngoài ý muốn | Detect device filtering, chỉnh optional nếu phù hợp |
| **A17** | Build debug khác release | Kiểm release artifact thật |
| **A18** | API/targetSdk media permission đổi | Tính năng/UX đúng trên OS matrix |
| **A19** | Lỗi privileged API sau revoke | App có error path, không báo thành công |
| **A20** | App đổi tài khoản khi quyền đã granted | Không đọc dữ liệu phiếu của account cũ |

### 17.3. Ma trận iOS

| ID | Ca kiểm thử | Expected |
|---|---|---|
| **I01** | Chụp ảnh với Info.plist key hợp lệ | Prompt hiển thị lý do đúng |
| **I02** | Bản build thử thiếu NSCameraUsageDescription | Pre-release inspection/test phát hiện, không phát hành |
| **I03** | Bản dịch vi/en purpose strings | OS hiện đúng bản địa hóa |
| **I04** | Camera denied | App không gọi API bảo vệ; có fallback |
| **I05** | Camera restricted | Không hướng dẫn Settings sai nguyên nhân |
| **I06** | User chọn ảnh qua PhotosPicker | Chỉ item được chọn, không đọc toàn bộ thư viện |
| **I07** | PHPhotoLibrary limited access | App xử lý ảnh được cấp, không giả full |
| **I08** | Photo add-only | Dùng key/access đúng chức năng |
| **I09** | Gắn vị trí When In Use | Không tự xin Always |
| **I10** | Vị trí reduced accuracy | App có nhánh phù hợp |
| **I11** | Location unavailable/revoked | Không ghi tọa độ giả |
| **I12** | Microphone denied khi ghi âm | Không tạo file ghi âm “thành công” |
| **I13** | Notification denied | Trạng thái sync vẫn thấy trong app |
| **I14** | App extension/target riêng | Purpose strings/resources được audit đúng bundle |
| **I15** | PrivacyInfo.xcprivacy không hợp lệ | Build/review kiểm key/value trước nộp |
| **I16** | Required-reason API của SDK | Có manifest/reason hợp lệ theo policy |
| **I17** | SDK thuộc danh sách manifest/signature | Kiểm binary, SDK version và signature |
| **I18** | ATT applicable/denied | App xử lý tracking theo policy, không thu thập trái phép |
| **I19** | Scene background và permission thay đổi | Re-check khi cần, không dùng status RAM cũ |
| **I20** | Session/account đổi | Không hiện ảnh/ghi chú/vị trí tài khoản A cho B |

### 17.4. Ma trận khai báo dữ liệu và phát hành

| ID | Ca kiểm thử | Expected |
|---|---|---|
| **D01** | App upload note body | App/Play disclosure phản ánh data type đúng theo định nghĩa |
| **D02** | App upload ảnh có EXIF | Inventory/handling phù hợp metadata thực |
| **D03** | SDK tự gửi diagnostics/ID | Privacy forms không bỏ sót SDK |
| **D04** | Feature flag tắt analytics ở một flavor | Review theo toàn bộ bản phân phối và store rule |
| **D05** | App chỉ chọn ảnh qua picker | Không ghi sai là có broad library access |
| **D06** | App chỉ lưu offline | Không bịa dữ liệu upload nếu không có, nhưng phải audit SDK |
| **D07** | Privacy policy nói không chia sẻ nhưng SDK gửi bên thứ ba | Block release cho tới khi sửa hành vi/khai báo |
| **D08** | User rút consent optional | SDK/outbox ngừng thao tác thuộc phạm vi cần dừng |
| **D09** | Xóa một phiếu đã sync | Deletion/retention flow đúng cam kết |
| **D10** | Thêm SDK mới | Tái kiểm required reason, labels và Data safety |
| **D11** | Play permission declaration cần bổ sung | Biểu mẫu được kiểm trước nộp |
| **D12** | iOS privacy report khác data inventory | Có review và giải quyết sai khác |
| **D13** | Privacy strings không khớp tính năng | Không để câu hứa sai trong prompt |
| **D14** | Tài khoản khác restore cache | Không lộ dữ liệu ngoài quyền |
| **D15** | Release khác môi trường test | Bằng chứng gắn chính xác build/variant |

**Tổng cộng:** 55 tình huống mẫu (20 Android + 20 iOS + 15 data/store). Đây là **test plan**, không phải những ca đã chạy hoặc được đánh dấu PASS. Một tổ chức có thể cần thêm thử nghiệm theo khu vực, trẻ em, loại tài khoản, hệ thống MDM, ứng dụng doanh nghiệp hoặc chính sách đặc thù.

### 17.5. Hồ sơ bằng chứng mẫu

~~~text
Test ID         : PRIV-I03
Build           : [phiên bản IPA thực]
Target          : FieldNotes iOS app
OS/device       : [điền]
Locale          : vi-VN
Feature         : Chụp ảnh minh chứng
Expected key    : NSCameraUsageDescription
Expected string : "Cho phép ... chụp ảnh đính vào phiếu"
Action          : Cài mới -> mở phiếu -> nhấn Chụp ảnh
Observed        : [chỉ ghi sau khi chạy]
Permission      : notDetermined -> grant/deny theo kịch bản
Network         : không upload khi chưa tạo/đồng bộ phiếu
Evidence        : screenshot đã che nội dung riêng tư,
                  bundle inspection, permission-state log
Status          : NOT_RUN
~~~

Ghi rõ **build, target, OS, locale, feature, trạng thái ban đầu và Expected/Observed**; nếu thiếu target, một test Info.plist PASS ở app chính có thể không đại diện cho extension/widget. Với mục tiêu privacy, bằng chứng không nên chứa **ảnh thực của khách hàng, raw GPS, token hoặc nội dung ghi chú**.

### 17.6. Kiểm thử UX accessibility

Permission rationale không được che mất đường “Không phải lúc này”, nút phải có accessible labels, vùng chạm phù hợp và trình tự focus hợp lý với TalkBack/VoiceOver. Nếu cỡ chữ lớn làm text tràn dialog, người dùng phải vẫn đọc được **mục đích**. Không dùng màu đơn thuần để phân biệt “Được cấp/Từ chối”, và khi user thay quyền từ Settings rồi quay lại, screen reader cần nhận được trạng thái mới.

## 18. Bài tập thực hành: phát hành FieldNotes với khai báo quyền và privacy

### 18.1. Bối cảnh giả định

FieldNotes là ứng dụng ghi chú hiện trường dùng trên Android và iOS. Dữ liệu ban đầu của tình huống là **dữ liệu giả**, không lấy từ người dùng thật. Team chuẩn bị build release **R-08**, có các tính năng:

| Mã | Tính năng | Hành vi được yêu cầu |
|---|---|---|
| **F1** | Ghi chú văn bản N-102 | Lưu offline trong database; chỉ sync lên backend khi user đăng nhập và bật đồng bộ |
| **F2** | Đính ảnh IMG-7 từ thư viện | Android dùng Photo Picker; iOS dùng PhotosPicker; chỉ nhận ảnh user chọn |
| **F3** | Chụp ảnh mới | Android dùng Camera API trực tiếp; iOS dùng AVFoundation; chỉ chụp khi user nhấn nút |
| **F4** | Gắn vị trí | User chọn Gắn vị trí; app có thể dùng approximate location; không có tính năng tracking nền |
| **F5** | Thông báo khi sync xong | Tùy chọn; không phải điều kiện để lưu phiếu |
| **F6** | Crash diagnostics | SDK **DiagSample** (tên giả) gửi crash diagnostics và một identifier giả danh tới máy chủ nhà cung cấp theo cấu hình SDK |
| **F7** | Đồng bộ nền | Lấy nội dung/outbox từ DB, không đọc GPS nền, không tự mở camera |

Các thiết kế privacy đã được sản phẩm chốt trong bài tập:

- Không đọc hàng loạt toàn bộ ảnh và không gửi danh bạ.
- Không ghi âm; không có feature microphone ở R-08.
- Không làm cross-app advertising tracking trong phiên bản giả định.
- Chỉ gửi **note body, ảnh được chọn/chụp và vị trí nếu người dùng đã gắn** lên backend khi sync bật; dữ liệu được liên kết với tài khoản đăng nhập.
- SDK DiagSample gửi **diagnostics và một identifier** theo cấu hình thực của R-08; nhóm phải kiểm đúng data type/purpose và phân loại sharing theo các định nghĩa của từng store.
- Khi user từ chối camera/location/notifications, việc nhập và lưu ghi chú văn bản vẫn hoạt động.
- Chính sách retention/deletion cần được nhóm privacy/backend xác minh; bài tập **không cho phép tự suy ra thời hạn lưu giữ hoặc quyền xóa đã được triển khai**.

### 18.2. Ba lỗi độc lập cần xử lý

**Ca A — Android manifest merge:**

App manifest của R-08 có INTERNET, CAMERA, COARSE và POST_NOTIFICATIONS. Một thư viện bản đồ tùy chọn mới thêm **ACCESS_FINE_LOCATION** vào manifest merge, dù thiết kế F4 chỉ cần approximate location và không có feature cần vị trí chính xác. Merged release manifest chứa FINE; team chưa nhận ra và Play Console có thể thấy permission này.

**Ca B — iOS purpose strings:**

R-08 iOS dùng AVFoundation để chụp ảnh F3, nhưng **Info.plist trong IPA release không có NSCameraUsageDescription**. Source project có một InfoPlist.strings tiếng Anh với câu “We need your camera for better services”, còn bản tiếng Việt không có chuỗi camera. Khi QA chỉ dùng PhotosPicker F2, họ chưa thấy prompt camera.

**Ca C — Data disclosure:**

Store privacy disclosure hiện ghi **“không thu thập dữ liệu”**, dựa trên quan sát khi app chỉ lưu phiếu offline. Tuy nhiên khi sync bật, app gửi note body, ảnh và tùy chọn vị trí đến backend. SDK DiagSample cũng gửi diagnostics/identifier ra ngoài thiết bị. Team chưa kiểm phiên bản DiagSample trong archive/merged manifests và chưa có đối chiếu privacy manifest/SDK documentation.

**Ba ca A/B/C là những ca độc lập trong bài tập.** Khi giải từng ca, không suy rằng người dùng cùng lúc gặp tất cả lỗi hay tự bổ sung tính năng không có trong dữ kiện.

### 18.3. Yêu cầu người học

1. Viết một **inventory** cho F1–F7: source, purpose, target, quyền, xử lý khi bị từ chối, data transfer.
2. Cho F2, giải thích vì sao photo picker có thể tránh xin quyền đọc toàn thư viện nhưng **vẫn có nghĩa vụ disclosure khi upload ảnh**.
3. Cho F3, viết purpose string tiếng Việt cho camera, chỉ ra Android/iOS cần khai báo/request khác nhau thế nào.
4. Cho F4, đề xuất cách chỉ xin approximate/When In Use và hướng dẫn nhập vị trí thủ công.
5. Cho F5, xác định vì sao notification denied **không được ngăn lưu ghi chú**.
6. Với ca A, nêu nguồn permission thừa, cách xác minh trên build và các phương án sửa đúng.
7. Với ca A, giải thích vì sao xóa FINE khỏi app manifest không đủ nếu dependency merge vẫn thêm, và vì sao phải kiểm artifact.
8. Với ca B, nêu hai sai lệch: **thiếu usage key trong bundle** và **copy không cụ thể/bản địa hóa thiếu**.
9. Với ca B, viết Info.plist/InfoPlist.strings tối thiểu đáp ứng đúng camera + location when in use của R-08.
10. Với ca B, nêu cách kiểm luồng **PhotosPicker** và **AVFoundation** riêng, không nhầm hai đường API.
11. Với ca C, liệt kê tối thiểu ba nhóm data collection cần đánh giá, dựa trên hành vi thực tế.
12. Với ca C, nêu sự khác nhau giữa **PrivacyInfo.xcprivacy**, App Store Connect Privacy Details và Google Play Data safety.
13. Xác định loại thông tin nào cần hỏi SDK DiagSample (identifiers, purposes, network, privacy manifest, tracking, retention).
14. Tạo tối thiểu **10 test cases**, gồm denied, revoke, localization, merged manifest và store data disclosure.
15. Đề xuất **release gates** và người chịu trách nhiệm khi khai báo còn mâu thuẫn với code.
16. Nêu các hành vi cần **không thực hiện** khi user tắt sync hoặc rút một lựa chọn privacy.
17. Giải thích tại sao không được tự điền “approved reason code” cho PrivacyInfo.xcprivacy để né cảnh báo.
18. Viết mô tả ngắn cho người dùng: ảnh/vị trí nào được đưa vào phiếu và có thể sync theo thiết lập ra sao.

### 18.4. Đáp án tự đối chiếu: quyền và purpose

Một thiết kế nhất quán:

~~~text
F1 - Text note:
  Không cần CAMERA/GPS.
  Local DB lưu nội dung; backend nhận khi sync bật.

F2 - Pick existing photo:
  Android Photo Picker; iOS PhotosPicker.
  Không xin broad photo library permission nếu không cần.
  Dữ liệu ảnh user chọn vẫn có thể được upload.

F3 - New photo:
  Android CAMERA (nếu dùng Camera API trực tiếp)
  và runtime request đúng lúc.
  iOS NSCameraUsageDescription trước khi gọi AVFoundation
  và request authorization theo API.

F4 - Location:
  Android COARSE/approximate đủ cho yêu cầu đã nêu.
  iOS When In Use description và Core Location permission.
  Không có background location/tracking.

F5 - Notification:
  OS-specific request nếu feature bật.
  Denied vẫn xem sync state trong app.

F6 - Diagnostics:
  Không giả định không thu thập chỉ vì user không nhấn nút.
  Audit SDK network, identifier, purposes, manifests và labels.

F7 - Background sync:
  Outbox + OS work scheduler.
  Không cần quyền GPS nền chỉ để upload dữ liệu đã lưu.
~~~

Purpose string tiếng Việt cho F3:

> “Cho phép FieldNotes dùng camera để chụp ảnh minh chứng khi bạn chọn ‘Chụp ảnh’ trong phiếu.”

Cho F4:

> “Cho phép FieldNotes lấy vị trí hiện tại khi bạn chọn ‘Gắn vị trí’ cho phiếu.”

Hai câu là **copy đề xuất cho tình huống đã chốt**, không phải câu bắt buộc của nền tảng. Nếu R-08 thay đổi sang auto-upload hoặc tracking liên tục, phần UX/khai báo phải thay theo.

### 18.5. Đáp án ca A: manifest do SDK thêm

1. Kiểm merged manifest **release R-08**, xác định permission ACCESS_FINE_LOCATION đến từ SDK bản đồ.
2. Kiểm SDK có dùng FINE thật không; nếu không, cấu hình loại bỏ/disable dependency hoặc manifest merge theo hướng dẫn Android phù hợp.
3. Nếu F4 chỉ cần approximate, app không nên xin FINE chỉ để “có sẵn”; kiểm thiết bị chỉ cấp COARSE vẫn làm việc.
4. So lại manifest trong APK/AAB sau khi sửa.
5. Cập nhật inventory/Play declaration nếu có thay đổi thực tế; không giữ FINE trong release vô lý.
6. Không tuyên bố sửa xong chỉ vì app module không có uses-permission FINE: **artifact mới là điều được phân phối**.

### 18.6. Đáp án ca B: purpose string và bundle

- R-08 dùng AVFoundation nên app cần **NSCameraUsageDescription** trước khi truy cập camera API.
- Câu “for better services” không nói ảnh dùng để làm gì, cần đổi thành thông điệp cụ thể.
- Cần cấu hình chuỗi ở đúng **iOS app target/bundle**, kiểm bản dịch tiếng Việt và tiếng Anh qua InfoPlist.strings hoặc target settings phù hợp.
- **NSLocationWhenInUseUsageDescription** phù hợp F4; không thêm Always location khi không có tính năng nền.
- Kiểm **IPA release** thay vì chỉ source file; cài build sạch, mở F3, xem OS prompt đúng ngữ cảnh và locale.
- Test F2 dùng PhotosPicker riêng: thành công khi user chọn ảnh không chứng minh F3 Camera API đã được cấu hình đúng.

### 18.7. Đáp án ca C: khai báo dữ liệu

Dựa trên dữ kiện, có ít nhất ba đường phải đánh giá:

1. **Note body** gửi backend và gắn với account khi sync bật.
2. **Ảnh đính kèm** gửi backend; có thể có metadata cần review.
3. **Vị trí** nếu user gắn vào phiếu và được sync.
4. **Crash diagnostics và identifier** do DiagSample gửi tới nhà cung cấp.

Không thể hợp lý khi form ghi “không thu thập dữ liệu” trong mọi hoàn cảnh nếu các đường trên thực sự truyền dữ liệu ra khỏi thiết bị theo định nghĩa các store. Nhưng **không tự điền data categories/checkboxes cụ thể** khi chưa kiểm định nghĩa hiện hành, SDK behavior, purpose/linkage và sharing exceptions. Cần:

- **Google Play Data safety:** phân loại collect/share/purpose/security theo biểu mẫu Play và SDK.
- **App Store Connect Privacy Details:** các data types, purposes, linked to user/tracking theo định nghĩa Apple.
- **PrivacyInfo.xcprivacy:** phần manifest về dữ liệu/required-reason APIs của app và SDK theo phạm vi tương ứng, kiểm hợp lệ.
- **Privacy policy:** mô tả đúng retention, deletion, bên nhận, quyền và hoạt động thực tế.
- **Runtime permission:** tiếp tục cần cho API camera/location, nhưng không thay các mục kể trên.

### 18.8. Bài toán mở rộng: user tắt đồng bộ sau khi chụp ảnh

Giả sử IMG-7 đã nằm trong cache/offline outbox nhưng chưa upload. User tắt sync trước khi worker gửi. App phải có một **policy rõ ràng** về việc dừng pending upload khi tắt sync, giữ dữ liệu trên thiết bị, cho xóa phiếu/ảnh và xử lý yêu cầu xóa đã upload. Không tự kết luận OS camera permission bị rút là toàn bộ byte ảnh đã lưu trong app tự xóa. Nếu user đã bật sync, thông tin trên UI phải cho thấy ảnh có thể được gửi khi mạng sẵn, không hứa “luôn chỉ ở thiết bị”.

## 19. Các anti-pattern thường gặp

1. **Xin camera ngay splash** dù người dùng chưa vào tính năng chụp.
2. **Đặt mục đích “để cải thiện dịch vụ”** không nói cụ thể tài nguyên dùng vào đâu.
3. **Thêm mọi permission thường gặp vào manifest** để tránh lỗi build.
4. **Coi khai báo manifest là đã được runtime granted.**
5. **Coi shouldShowRequestPermissionRationale=false là vĩnh viễn denied trong mọi trường hợp.**
6. **Không cho lưu phiếu văn bản khi denied camera**, dù camera chỉ là tính năng phụ.
7. **Dùng FINE/background location** chỉ để điền trường địa điểm một lần.
8. **Coi denied notifications là không thể sync** và chặn nghiệp vụ.
9. **Xin broad photo-library permission** chỉ để user chọn một ảnh.
10. **Không xử lý limited Photos access hoặc approximate location.**
11. **Coi Photo Picker không cần permission là không có dữ liệu được upload.**
12. **Đặt NSCameraUsageDescription trong một target khác rồi nghĩ app chính đã có.**
13. **Chỉ kiểm Info.plist source, không kiểm bundle thực trong IPA.**
14. **Bỏ bản địa hóa**, khiến người dùng thấy prompt khác ngôn ngữ hoặc gây hiểu nhầm.
15. **Tự đặt tên NSNotificationsUsageDescription tưởng tượng** thay vì dùng UNUserNotificationCenter authorization.
16. **Đánh đồng iOS PrivacyInfo.xcprivacy với Info.plist.**
17. **Điền required-reason API mã tùy ý** mà không có approved reason tương ứng.
18. **Xem Apple privacy manifest hợp lệ là đủ**, không kiểm App Store Connect privacy details.
19. **Chỉ khai Data safety cho code tự viết**, quên SDK/crash analytics.
20. **Bỏ qua quyền do dependency merge vào Android release artifact.**
21. **Coi INTERNET không hiện prompt là không thu thập dữ liệu.**
22. **Không cập nhật store declarations sau khi thêm SDK hoặc feature flag.**
23. **Nói “không lưu gì” khi app vẫn cache ảnh/note/outbox và upload.**
24. **Gửi raw note body, ảnh/GPS vào analytics** mà không có mục đích hợp lệ.
25. **Đồng nhất permission granted với quyền nghiệp vụ** xem dữ liệu tài khoản khác.
26. **Không xử lý quyền bị revoke giữa session** và vẫn gọi API bị chặn.
27. **Tự mở Settings liên tục** sau khi user đã từ chối quyền.
28. **Dùng screen permission như consent pháp lý cho mọi mục đích khác.**
29. **Chỉ test trên một emulator với locale mặc định**, bỏ mất một target/OS/region.
30. **Đánh dấu Privacy Review PASS trước khi kiểm network và bản phát hành thực.**

## 20. Checklist phát hành Android/iOS

### 20.1. Thiết kế tính năng và quyền tối thiểu

- [ ] Mỗi feature có **data inventory**, user action và mục đích rõ.
- [ ] Có phương án picker, document picker, nhập thủ công khi không cần quyền rộng.
- [ ] Không khai báo camera/mic/location nếu phiên bản phát hành không dùng.
- [ ] Purpose string nói đúng lợi ích và thời điểm dùng, không nói chung chung.
- [ ] Mọi mô tả nêu đúng cách xử lý dữ liệu, không hứa sai retention/sync.
- [ ] Nếu quyền bị denied/revoked, app có fallback và không crash.
- [ ] Có kiểm approximate/limited, thay đổi quyền từ Settings và account switching.
- [ ] Quyền nền/nhạy cảm cao có business case và policy review riêng.

### 20.2. Android declaration và runtime

- [ ] AndroidManifest uses-permission đúng tính năng/OS.
- [ ] uses-feature required/optional phù hợp, không loại thiết bị ngoài ý muốn.
- [ ] Merged manifest và APK/AAB **release** được kiểm.
- [ ] Quyền do SDK thêm có owner/giải trình rõ.
- [ ] Runtime request chỉ đúng lúc user cần, có rationale/fallback.
- [ ] POST_NOTIFICATIONS, location/background và media handled theo OS/target.
- [ ] Không request một special permission bằng đường API sai.
- [ ] Không dùng permission trên cache cũ làm căn cứ cho server authorization.
- [ ] Google Play permission declarations được xử lý khi áp dụng.

### 20.3. iOS purpose strings và privacy manifest

- [ ] Info.plist của đúng target/bundle có NS…UsageDescription khi API yêu cầu.
- [ ] Chuỗi được bản địa hóa và kiểm trong OS system prompt.
- [ ] Camera, microphone, Photos, location, notification và ATT phân biệt đúng API.
- [ ] Photo picker không bị nhầm với quyền thư viện toàn phần.
- [ ] Entitlements/Signing & Capabilities/background modes chỉ bật khi cần.
- [ ] PrivacyInfo.xcprivacy có key/value hợp lệ và đúng thực tế.
- [ ] Required-reason APIs có approved reasons chính xác theo Apple policy.
- [ ] Các SDK thuộc nhóm manifest/signature được kiểm theo version/binary.
- [ ] Privacy report của archive đã được review với data inventory.
- [ ] Không có tracking không được khai báo/cho phép theo ATT/policy.

### 20.4. Store disclosures, SDK và bảo mật

- [ ] App Store Connect Privacy Details phản ánh app và SDK theo định nghĩa Apple.
- [ ] Play Data safety phản ánh collect/share/purpose/security theo định nghĩa Play.
- [ ] Privacy policy có nội dung nhất quán với hai store và hành vi code.
- [ ] Các SDK mới có data flow và privacy documentation được đánh giá.
- [ ] Network tests kiểm những data fields thực đi tới backend/bên thứ ba.
- [ ] Dữ liệu/ảnh/EXIF/vị trí chỉ dùng theo mục đích và phạm vi được thông báo.
- [ ] Offline outbox, backup, deletion và retention có policy rõ.
- [ ] Log/telemetry không chứa secret, ảnh, raw GPS hoặc nội dung phiếu nhạy cảm.
- [ ] Account switch không làm lộ cache hoặc upload bằng token của người khác.
- [ ] Các biến thể build/vùng/feature flag được đưa vào release review.

### 20.5. Release gates và bằng chứng

- [ ] Test report gắn **build, target, OS, locale, permissions state, Expected/Observed**.
- [ ] Có test denial, partial grant, revoke, fresh install và Settings return.
- [ ] Có kiểm screenshot purpose text trong system dialog theo ngôn ngữ app.
- [ ] Có kiểm Android merged manifest và iOS release bundle/privacy report.
- [ ] Có review người chịu trách nhiệm SDK, privacy policy và store statements.
- [ ] Không ghi **PASS** khi chỉ mới lập danh sách test mà chưa thực thi.
- [ ] **Chặn release** nếu API protected resource được dùng nhưng thiếu key/permission required.
- [ ] **Chặn release** nếu system prompt mô tả sai purpose hoặc không khớp bản địa hóa.
- [ ] **Chặn release** nếu app/SDK thu thập data không được khai báo đúng ở store.
- [ ] **Chặn release** nếu permission bị từ chối khiến dữ liệu người dùng bị mất hoặc app crash.
- [ ] **Chặn release** nếu thay tài khoản còn làm lộ dữ liệu thuộc người khác.
- [ ] **Chặn release** nếu manifest/SDK permissions nhạy cảm không có cơ sở sử dụng phù hợp.

## 21. Nguồn chính thức để kiểm theo phiên bản khi phát hành

Các liên kết này giúp nhóm rà lại quy định và API thay đổi. Đây là **nguồn tham chiếu**, không phải bằng chứng app đã tuân thủ; bằng chứng vẫn phải đến từ **source, artifact, runtime test và store submissions** của dự án.

**Android và Google Play**

- [Declare app permissions — Android Developers](https://developer.android.com/training/permissions/declaring)
- [Request runtime permissions — Android Developers](https://developer.android.com/training/permissions/requesting)
- [Minimize your permission requests — Android Developers](https://developer.android.com/privacy-and-security/minimize-permission-requests)
- [Photo Picker — Android Developers](https://developer.android.com/training/data-storage/shared/photo-picker)
- [Request background location — Android Developers](https://developer.android.com/develop/sensors-and-location/location/permissions/background)
- [Google Play Data safety form](https://support.google.com/googleplay/android-developer/answer/10787469)
- [Google Play permissions declaration](https://support.google.com/googleplay/android-developer/answer/9214102)
- [Prepare your app for review — Play Console](https://support.google.com/googleplay/android-developer/answer/9859455)

**Apple**

- [Protected resources / usage-description keys — Apple Developer](https://developer.apple.com/documentation/bundleresources/protected-resources)
- [NSCameraUsageDescription](https://developer.apple.com/documentation/bundleresources/information-property-list/nscamerausagedescription)
- [NSPhotoLibraryUsageDescription](https://developer.apple.com/documentation/bundleresources/information-property-list/nsphotolibraryusagedescription)
- [Requesting authorization to use location services](https://developer.apple.com/documentation/corelocation/requesting-authorization-to-use-location-services)
- [PhotosPicker — Apple Developer](https://developer.apple.com/documentation/photosui/photospicker)
- [Privacy manifest files — Apple Developer](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files)
- [Describing data use in privacy manifests](https://developer.apple.com/documentation/bundleresources/describing-data-use-in-privacy-manifests)
- [Required-reason APIs — Apple Developer](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api)
- [Third-party SDK requirements — Apple Developer](https://developer.apple.com/support/third-party-SDK-requirements/)
- [App Privacy Details — Apple Developer](https://developer.apple.com/app-store/app-privacy-details/)
- [User Privacy and Data Use — Apple Developer](https://developer.apple.com/support/user-privacy-and-data-use/)

**Kết luận:** **Mô tả mục đích sử dụng và khai báo theo yêu cầu nền tảng** là một chuỗi cam kết có thể kiểm chứng: **tính năng thật → quyền tối thiểu → prompt rõ ràng → runtime handling đúng → privacy manifest/SDK hợp lệ → store declarations chính xác → hành vi dữ liệu nhất quán**. Trên Android, manifest và runtime request là hai bước khác nhau; trên iOS, Info.plist usage-description, entitlements và PrivacyInfo.xcprivacy có những trách nhiệm không thay thế nhau. Trong cả hai hệ sinh thái, quyền OS **không thay cho sự minh bạch về thu thập/chia sẻ dữ liệu**, và việc hoàn thành form không thay cho kiểm thử code phát hành thật. Đội phát triển chỉ nên đánh dấu sẵn sàng phát hành khi có bằng chứng rằng **người dùng được giải thích đúng, có thể từ chối an toàn và dữ liệu chỉ được dùng theo mục đích đã khai báo**.
