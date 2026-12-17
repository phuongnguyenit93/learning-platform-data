# Giữ ứng dụng hữu ích khi người dùng không cấp quyền tùy chọn

Một ứng dụng di động có thể cần camera để chụp ảnh hiện trường, vị trí để điền địa điểm, thư viện ảnh để đính kèm và thông báo để nhắc lịch. Nhưng người dùng **không cấp một quyền tùy chọn** không có nghĩa họ đồng ý từ bỏ chức năng cốt lõi. Nếu màn hình sổ tay chỉ hiển thị nút “Cho phép tất cả quyền để tiếp tục”, ứng dụng vừa giảm khả năng sử dụng, vừa khiến người dùng khó hiểu vì sao phải chia sẻ dữ liệu không cần thiết.

Bài thuộc chương **Quyền và riêng tư** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng native Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào lựa chọn giải pháp đa nền tảng. Trọng tâm không phải học thuộc mọi permission string, mà là **thiết kế để ứng dụng vẫn hoàn thành mục đích chính khi quyền không được cấp, bị giới hạn, bị thu hồi hoặc dịch vụ hệ thống không sẵn sàng**.

**Nguyên tắc:** quyền hệ điều hành là **điều kiện truy cập một tài nguyên cụ thể**, không phải “vé vào cửa” cho toàn bộ ứng dụng. Với một tính năng tùy chọn, trước tiên phải trả lời: *người dùng còn có thể hoàn thành mục tiêu bằng cách nào nếu không cho phép?*

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân loại **chức năng cốt lõi** và các phần tăng cường cần quyền; thiết kế fallback không ép người dùng cấp quyền để thực hiện việc không liên quan.
2. Phân biệt **permission hệ điều hành**, **giải thích theo ngữ cảnh**, **lựa chọn/đồng ý xử lý dữ liệu của app** và **cấu hình hệ thống**; không xem một lần nhấn Allow là chấp thuận mọi mục đích sử dụng dữ liệu.
3. Tạo mô hình trạng thái bao gồm **chưa yêu cầu, được cấp, từ chối, giới hạn, bị policy hạn chế, bị thu hồi** và **tài nguyên/service không khả dụng**, không gộp tất cả vào một Boolean.
4. Sử dụng Android Activity Result API, Photo Picker/Storage Access Framework, quyền thông báo và kiểm tra vị trí theo ngữ cảnh; không coi `shouldShowRequestPermissionRationale=false` là bằng chứng chắc chắn “Never ask again”.
5. Sử dụng iOS PhotosPicker, AVFoundation, CoreLocation, UserNotifications theo nhu cầu; xử lý Photos limited, location reduced accuracy và các trạng thái denied/restricted.
6. Xây UI **giải thích ngắn gọn, có thể bỏ qua, có nhãn truy cập được**, lưu tiến độ form và đề xuất nhập tay/đính kèm thay thế thay vì chặn toàn màn hình.
7. Đảm bảo tính năng ngoại tuyến, bảo mật dữ liệu và quyền riêng tư không bị suy giảm khi người dùng chọn “Không cho phép”.
8. Kiểm thử từ chối lần đầu, từ chối nhiều lần, đổi quyền trong Settings, thu hồi khi app ở nền, OS upgrade và permission race trên thiết bị thực.

## 2. Tình huống xuyên suốt: Nhật ký công việc không bắt buộc camera hay GPS

Ứng dụng **Nhật ký hiện trường** cho kỹ thuật viên ghi lại công việc trong ngày. Mục tiêu **cốt lõi**: tạo ghi chú bằng chữ, đặt tiêu đề, chọn trạng thái công việc, lưu trên thiết bị khi offline và đồng bộ khi có mạng. Những khả năng tăng cường:

| Tính năng | Nhu cầu thêm | Quyền/API liên quan | Đường hoàn thành mục tiêu khi không cho phép |
|---|---|---|---|
| Tạo và sửa nhật ký | Tiêu đề, mô tả, checklist | Không cần quyền camera/vị trí/thông báo | **Vẫn tạo, sửa, lưu offline bình thường** |
| Chụp ảnh công trình | Camera | Android `CAMERA` khi app tự truy cập camera; iOS camera authorization | Nhập mô tả ảnh bằng chữ hoặc đính kèm qua picker nếu được phép |
| Đính kèm ảnh có sẵn | Chọn 1–vài ảnh | Android Photo Picker, iOS PhotosPicker | Cho người dùng chọn ảnh theo yêu cầu mà không đòi quyền đọc toàn thư viện rộng |
| Tự điền địa điểm | Vị trí hiện tại | Android fine/coarse location hoặc iOS When In Use | Gõ địa chỉ, chọn điểm từ danh sách/map hoặc để trống |
| Nhắc công việc bằng thông báo | Local notification | Android `POST_NOTIFICATIONS` trên phiên bản áp dụng, iOS UserNotifications authorization | Hiển thị lịch/nhắc trong ứng dụng; không mất công việc đã lưu |
| Đọc mã trên thiết bị | Quét bằng camera | Camera/capture SDK | Nhập mã thủ công hoặc dán mã từ nguồn hợp lệ |
| Ghi âm ghi chú | Microphone (nếu có tính năng) | Android `RECORD_AUDIO`; iOS microphone authorization | Gõ văn bản; không khởi động ghi âm khi chưa được phép |

**Phạm vi bài:** ứng dụng giả định các tính năng chụp ảnh, GPS, thông báo, quét và ghi âm đều là **tùy chọn**; các thao tác ghi văn bản và lưu offline không phụ thuộc những quyền này. Với một sản phẩm chuyên chụp ảnh mà camera là giá trị cốt lõi duy nhất, cần định nghĩa lại mục tiêu và đường thay thế trung thực, **không giả vờ** tính năng camera có thể hoạt động khi OS không cho phép.

### 2.1. Ca dùng giả định

Người dùng A mở bản nháp `CV-042` với tiêu đề “Kiểm tra bộ điều khiển”, nhập mô tả, chọn “Chưa xử lý”. Thiết bị **không có mạng** và A từ chối camera, vị trí và notifications.

**Kết quả mong đợi:**

- Nhấn **Lưu trên thiết bị** vẫn thành công nếu local database hoạt động; bản nháp có trạng thái `PENDING_SYNC`.
- Nút **Chụp ảnh** được gắn với hành động có quyền; khi bị từ chối, A có thể **bỏ qua** và tiếp tục, hoặc chọn **Thêm ảnh có sẵn** bằng picker nếu phù hợp.
- Trường vị trí có **Nhập địa điểm thủ công**; không tự lấy location, không tự chạy SDK định vị nền.
- Màn hình nhắc việc vẫn xem được; nếu thông báo bị từ chối, hiển thị nhắc việc **trong app** thay vì khẳng định sẽ có push/local notification.
- Không gửi vị trí, camera frames hoặc mã nhận dạng thiết bị “thay thế” để lách từ chối của người dùng.
- Sau khi A bật quyền trong Settings, chức năng tăng cường có thể hoạt động lại **khi có hành động hợp lệ**, không tự động chụp ảnh hoặc bật micro.

**Không đồng nhất “Lưu trên thiết bị” với “Đã đồng bộ lên server”.** Việc có hay không có quyền camera/notifications không làm thay đổi hợp đồng ACK của outbox.

## 3. Ba ranh giới phải thiết kế riêng

### 3.1. Quyền hệ điều hành

Android/iOS quản lý quyền truy cập API/tài nguyên. App phải kiểm tra đúng quyền và xử lý kết quả mỗi khi cần dùng tài nguyên; không được tự kết luận trạng thái mãi mãi từ một biến lưu trước đó. OS có thể cấp quyền một phần, thu hồi, hạn chế bởi quản trị thiết bị hoặc không có phần cứng.

### 3.2. Lựa chọn của người dùng trong sản phẩm

Người dùng có thể **cho phép ứng dụng truy cập vị trí khi dùng app** nhưng vẫn chọn **không tự gắn vị trí vào nhật ký**. Một permission của OS không thay cho quyết định đưa dữ liệu vào báo cáo, phân tích hoặc gửi lên backend. UI cần nêu rõ “Dùng vị trí hiện tại để điền địa điểm ghi chú này?” và có khả năng thay đổi.

### 3.3. Mục đích xử lý dữ liệu và chính sách

Thu thập để **điền một địa điểm** khác với **theo dõi lộ trình**, **gửi dữ liệu cho bên thứ ba** hoặc **phân tích hành vi**. Cần giới hạn thu thập, retention, chia sẻ và giải thích phù hợp với mục đích. Chính sách của Google Play/App Store hoặc yêu cầu pháp lý có thể thay đổi theo thời gian, loại dữ liệu và khu vực; khi phát hành thật cần rà soát tài liệu chính thức và pháp chế liên quan, **không coi việc OS hiển thị “Allow” là bằng chứng mọi cách sử dụng dữ liệu đều hợp lệ**.

| Câu hỏi | Chủ thể quyết định | Ví dụ |
|---|---|---|
| App có thể mở camera không? | OS permission + phần cứng | Android/iOS camera authorization |
| App có nên chụp bức ảnh này không? | Hành động hiện tại của người dùng | Bấm **Chụp ảnh** |
| App có đưa GPS vào báo cáo này không? | Lựa chọn UI và nghiệp vụ | Bấm **Dùng vị trí hiện tại** |
| App được giữ và chia sẻ dữ liệu trong bao lâu? | Hợp đồng sản phẩm, chính sách và quy định phù hợp | Local retention, upload, xóa dữ liệu |

**Tối thiểu hóa quyền:** nếu picker hệ thống có thể thực hiện thao tác chọn một ảnh, thường không cần thiết kế một màn hình yêu cầu quyền đọc toàn bộ thư viện chỉ vì muốn đính kèm một ảnh.

## 4. Phân loại quyền tùy chọn theo giá trị người dùng

### 4.1. Phương pháp “tính năng trước, quyền sau”

Đối với mỗi feature, mô tả:

1. **Job-to-be-done:** người dùng muốn hoàn thành việc gì?
2. **Điều kiện không cần quyền:** họ có thể thao tác gì ngay lúc này?
3. **Nút yêu cầu tài nguyên:** hành động cụ thể nào thật sự cần gọi OS API?
4. **Lời giải thích ngắn:** dữ liệu gì và dùng cho mục đích nào?
5. **Fallback:** nhập tay, chọn tài liệu qua picker, bỏ qua, mở lịch trong app...
6. **Giới hạn sau từ chối:** chỉ một chức năng nhỏ unavailable, không khóa điều hướng hay bản nháp.
7. **Phục hồi:** khi người dùng muốn thử lại hoặc tự bật quyền trong Settings thì UI cập nhật ra sao?
8. **Kiểm thử:** có test khi denied/restricted/limited/revoked/service-off không?

### 4.2. Ba kiểu fallback

| Kiểu | Ví dụ | Cảnh báo |
|---|---|---|
| **Thay phương thức nhập** | Không GPS → nhập địa chỉ; không camera → gõ mã | Phải cho user sửa/copy, không tự ghi dữ liệu giả |
| **Thay nguồn dữ liệu ít quyền** | Không đọc toàn thư viện → Photo Picker/Files picker chọn từng mục | Chỉ đọc item đã chọn, quản lý quyền URL/URI và bản sao cục bộ |
| **Giảm tiện ích nhưng không mất nhiệm vụ** | Không notifications → lịch việc trong app | Không hứa nhắc ngoài app khi quyền bị chặn |

Một fallback **không được âm thầm sử dụng dữ liệu khác còn nhạy cảm hơn**. Ví dụ khi người dùng từ chối GPS, app không được suy vị trí chính xác bằng Wi‑Fi/IP/ảnh EXIF rồi gửi như vị trí đã được họ cung cấp, nếu điều đó trái lựa chọn và mô tả sản phẩm.

### 4.3. Tiêu chí “ứng dụng còn hữu ích”

Định nghĩa acceptance criteria cho tình huống A:

- A tạo và lưu được `CV-042` với 2 trường bắt buộc không liên quan quyền.
- A không gặp dialog quyền nào khi **chỉ** nhập và lưu văn bản.
- Nếu bấm Chụp ảnh nhưng camera bị denied, A quay lại form **không mất chữ**.
- Nếu chọn nhập địa điểm thủ công, app không tự phát sinh request vị trí.
- Nếu không cho notifications, A vẫn thấy danh sách và ngày đến hạn trong app.
- App có trạng thái rõ “Không có ảnh/địa điểm” thay vì điền dữ liệu giả.
- Sau app restart, nội dung đã lưu và lựa chọn không gắn địa điểm vẫn giữ theo chính sách.

## 5. Permission state không phải Boolean

Một hệ thống tốt tách **permission state**, **capability availability** và **feature state**.

| Nhóm | Trạng thái ví dụ | Ý nghĩa cho UI |
|---|---|---|
| Chưa hỏi | `NotRequested` | Cho dùng tính năng cốt lõi; hỏi khi user chọn action cần quyền |
| Được cấp | `Granted` | Có thể kiểm tra tài nguyên và thực hiện **action đang được yêu cầu** |
| Chỉ được cấp một phần | `Limited/Approximate` | Tính năng có thể hoạt động với dữ liệu ít hơn hoặc UI cần giải thích |
| Bị từ chối | `Denied` | Không gọi API có quyền; trình bày fallback và đường đổi quyết định |
| Hạn chế bởi chính sách/thiết bị | `Restricted/Unavailable` | Không hứa Settings sẽ giải quyết; giải thích và dùng fallback |
| Bị thu hồi sau khi từng granted | `Revoked` | Dừng dùng resource; tránh crash, giữ local draft |
| Hệ thống/service tắt | `ServiceDisabled` | Có permission vẫn chưa chắc lấy dữ liệu; có đường nhập tay |
| Lỗi runtime | `Failed/Timeout` | Không kết luận đã bị denied; hiển thị retry/fallback phù hợp |

**Android không cung cấp một API duy nhất trả nguyên bảng trạng thái trên** cho tất cả quyền. Một số trạng thái là **mô hình UI/app tự xây từ kết quả OS**, một số chỉ có ở iOS hoặc API cụ thể. Tránh lưu `hasCameraPermission=true` vô thời hạn trong DataStore/UserDefaults rồi tin nó sau khi người dùng thay Settings.

### 5.1. Mô hình khả năng phục vụ một yêu cầu

```mermaid
flowchart TD
    GOAL["User muốn hoàn thành việc"] --> CORE{"Cần quyền tùy chọn cho bước này?"}
    CORE -->|Không| DOCORE["Thực hiện core action"]
    CORE -->|Có| ALTERNATE["Hiển thị lựa chọn: chức năng tăng cường hoặc fallback"]
    ALTERNATE --> ACTION{"User chọn tính năng cần quyền?"}
    ACTION -->|Không| DOCORE
    ACTION -->|Có| CHECK["Kiểm tra permission + service + hardware"]
    CHECK -->|Đã đủ| USE["Thực hiện action đã yêu cầu"]
    CHECK -->|Chưa hỏi/có thể request| EXPLAIN["Giải thích ngắn theo ngữ cảnh, OS request"]
    EXPLAIN --> RESULT{"Kết quả và phạm vi quyền"}
    RESULT -->|Đủ cho action| USE
    RESULT -->|Từ chối/giới hạn| FALLBACK["Giữ form, fallback, không lặp prompt"]
    CHECK -->|Denied/Restricted/Unavailable| FALLBACK
    USE --> SAVE["Lưu dữ liệu hợp lệ theo lựa chọn user"]
    DOCORE --> SAVE
    FALLBACK --> SAVE
```

Flow minh họa **quyết định nghiệp vụ**, không có nghĩa mọi nút fallback đều ghi báo cáo ngay. User có thể chọn tiếp tục chỉnh sửa; “Lưu” vẫn là một action riêng.

### 5.2. Không phân biệt “bị từ chối” với “không có dữ liệu”

- Người dùng không thêm ảnh có thể vì **không cần ảnh**, không nhất thiết họ đã từ chối camera.
- GPS timeout có thể do môi trường tín hiệu kém dù permission đã granted.
- iOS `restricted` không đồng nghĩa user có thể tự đổi permission ngay trong Settings.
- Android `shouldShowRequestPermissionRationale=false` có thể là **chưa từng hỏi** hoặc **không thể hiển thị lại prompt** tùy trạng thái và phiên bản; không dùng một giá trị này để tự suy chính xác “Never ask again”.
- iOS Photos limited là một phạm vi truy cập được user cấp, **không nên gọi nó là lỗi hay từ chối toàn bộ**.

## 6. Thời điểm xin quyền: đúng hành động, đúng phạm vi

**Không xin tất cả quyền ở màn hình khởi động** nếu user chưa biết vì sao app cần chúng. Một lộ trình hợp lý:

1. Vào màn hình Nhật ký: không hỏi camera/GPS/notification.
2. Nhấn “Chụp ảnh”: kiểm tra camera, trình bày lời giải thích ngắn nếu cần, request OS khi hợp lệ.
3. Nhấn “Dùng vị trí hiện tại”: check location permission/service, yêu cầu **when-in-use** phù hợp, cho phép nhập tay bất cứ lúc nào.
4. Bật tính năng nhắc việc: giải thích ích lợi và khi user chủ động bật, xin quyền thông báo ở phiên bản OS cần; lịch trong app vẫn hoạt động nếu denied.
5. Chọn “Đính kèm ảnh đã có”: ưu tiên system picker để tránh quyền thư viện rộng không cần thiết.

### 6.1. Ví dụ microcopy

| Nút/tình huống | Giải thích phù hợp | Tránh |
|---|---|---|
| Nhấn Chụp ảnh | “Cho phép dùng camera để chụp ảnh cho ghi chú này. Bạn vẫn có thể lưu ghi chú không có ảnh.” | “Bắt buộc cho phép camera để dùng ứng dụng.” |
| Nhấn Dùng vị trí | “Dùng vị trí hiện tại để điền địa điểm. Bạn có thể nhập tay.” | “Cần biết bạn ở đâu mọi lúc.” |
| Bật thông báo | “Thông báo giúp nhắc công việc đúng hạn. Bạn vẫn xem được lịch trong app nếu không bật.” | “Tắt thông báo có thể làm mất dữ liệu.” |
| Từ chối camera | “Không thể chụp trong ứng dụng lúc này. Tiếp tục nhập nội dung hoặc chọn ảnh có sẵn.” | “Đã xảy ra lỗi nghiêm trọng.” |
| Vị trí chỉ gần đúng | “Vị trí ước lượng; kiểm tra hoặc nhập lại địa chỉ nếu cần chính xác.” | Tự tạo tọa độ chính xác giả |

**Không dùng dark pattern:** không làm nút “Không cho phép” mờ/khó bấm, không lặp dialog liên tục, không đánh lừa bằng wording cho rằng quyền đã được cấp, không yêu cầu chính xác cao hơn nhu cầu.

## 7. Android: chọn API ít quyền nhất có thể

Android có cơ chế **runtime permissions** cho nhiều quyền nhạy cảm, nhưng không phải mọi thao tác liên quan dữ liệu đều cần quyền rộng. Thiết kế đúng thường bắt đầu bằng chọn API:

| Mục đích | Cách tiếp cận Android | Khi nào thực sự cần runtime permission? |
|---|---|---|
| Lưu nhật ký và file riêng của app | Room, `filesDir`, DataStore, app-private cache | Không cần quyền đọc toàn bộ bộ nhớ người dùng |
| Chọn ảnh mà user chỉ định | Android Photo Picker qua Activity Result | Thông thường **không cần** quyền đọc toàn bộ thư viện ảnh |
| Chọn một file PDF | Storage Access Framework như `ACTION_OPEN_DOCUMENT` | Thường nhận quyền URI của file được chọn, không phải quyền storage rộng |
| Camera preview trong chính app | CameraX/Camera2 | Cần `CAMERA` |
| Chụp bằng ứng dụng camera khác | Intent/camera contract phù hợp | Có thể không cần khai báo `CAMERA` của chính app nếu chỉ giao cho ứng dụng camera; phải quản lý output URI/handler |
| Lấy vị trí gần đúng để điền trường | Location API | Cần `ACCESS_COARSE_LOCATION` khi dùng API vị trí |
| Lấy vị trí chính xác | Location API | Android có phân biệt precise/approximate; chỉ xin fine khi thực sự cần |
| Hiển thị notification bình thường | NotificationManager | Android 13/API 33+ áp dụng `POST_NOTIFICATIONS` cho đa số thông báo không được miễn |
| Hiển thị lịch/danh sách việc trong app | Local DB/Compose | Không cần `POST_NOTIFICATIONS` |
| Quét barcode từ camera | CameraX + scanner phù hợp | Camera nếu dùng camera in-app; nhập mã tay không cần |

**Kiểm tra theo Android version và target SDK của dự án thật.** Một số permission/API thay đổi hành vi theo OS/target và loại thông báo; ví dụ không phải mọi category notification đều chịu cùng một ngoại lệ. Không đề nghị `MANAGE_EXTERNAL_STORAGE` chỉ để chọn ảnh; không yêu cầu location background cho nút “Điền vị trí hiện tại” dùng trong foreground.

### 7.1. Manifest tối thiểu theo feature đang bật

Ví dụ dự án dùng camera **trong chính app**, chức năng điền vị trí gần đúng và nhắc việc tùy chọn:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <!-- Chỉ có khi app thực sự trực tiếp dùng camera -->
    <uses-permission android:name="android.permission.CAMERA" />
    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />

    <!-- Lấy vị trí gần đúng khi user chọn tính năng điền địa điểm -->
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />

    <!-- Notification permission áp dụng theo OS/target -->
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <application>
        <!-- Các activity/service thuộc dự án -->
    </application>
</manifest>
```

Fragment trên là **minh họa cách khai báo quyền**, không phải manifest hoàn chỉnh của một ứng dụng chạy được: còn `application` attributes và activity theo dự án. `android:required="false"` giúp thiết bị không có camera không bị coi là không tương thích chỉ do feature này; **chưa đủ** để app hoạt động trên thiết bị không camera nếu code vẫn khởi động camera mà không kiểm tra.

Nếu app chỉ chọn ảnh qua Photo Picker và **không dùng CameraX**, không tự thêm permission `READ_MEDIA_IMAGES` hay `CAMERA` vì nghĩ “ứng dụng cần ảnh”. Nếu dùng SDK khác, kiểm tra **manifest merge** để biết thư viện có thêm permission ngoài dự kiến hay không; permission không dùng nên được loại bỏ theo quy trình build phù hợp.

### 7.2. Activity Result API thay cho request không có ngữ cảnh

Dùng `ActivityResultContracts.RequestPermission` để nhận kết quả theo vòng đời thay vì tự xử lý callback qua nhiều màn hình. Ví dụ Compose:

```kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun OptionalCameraAction(
    onOpenCamera: () -> Unit,
    onContinueWithoutPhoto: () -> Unit
) {
    val context = LocalContext.current
    var permissionDenied by rememberSaveable { mutableStateOf(false) }

    val cameraRequest = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted ->
        permissionDenied = !granted
        if (granted) onOpenCamera()
    }

    Column {
        Text("Ảnh hiện trường là tùy chọn. Ghi chú vẫn lưu được.")
        Button(onClick = {
            val granted = ContextCompat.checkSelfPermission(
                context, Manifest.permission.CAMERA
            ) == PackageManager.PERMISSION_GRANTED

            if (granted) {
                onOpenCamera()
            } else {
                cameraRequest.launch(Manifest.permission.CAMERA)
            }
        }) {
            Text("Chụp ảnh")
        }

        if (permissionDenied) {
            Text("Chưa được cấp camera. Có thể tiếp tục mà không có ảnh.")
        }
        TextButton(onClick = onContinueWithoutPhoto) {
            Text("Tiếp tục không có ảnh")
        }
    }
}
```

**Ý nghĩa của ví dụ:** nút tiếp tục không có ảnh luôn sẵn sàng; chỉ nhấn “Chụp ảnh” mới có thể mở OS permission prompt. Callback chỉ mở camera nếu được cấp. Đoạn code **chưa phải CameraX implementation**: `onOpenCamera` phải kiểm tra lại trạng thái/lifecycle, phần cứng và xử lý `SecurityException`/camera-in-use trước khi thật sự mở camera.

**Giới hạn:** ví dụ chưa tự động tách tình huống đã yêu cầu nhiều lần và OS không còn hiển thị prompt; trong sản phẩm thật, sau khi user từ chối cần ưu tiên fallback và một đường **Mở Cài đặt** do user chủ động chọn. Không tự gọi request ngay mỗi lần UI recomposition, không gọi request trong `LaunchedEffect(Unit)` trên màn hình khởi động và không lưu `permissionDenied` như nguồn chân lý quyền OS.

### 7.3. Mở Settings khi người dùng chủ động yêu cầu

```kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings

fun openAppPermissionSettings(context: Context) {
    val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS).apply {
        data = Uri.parse("package:" + context.packageName)
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }
    context.startActivity(intent)
}
```

Hàm chỉ **mở trang thông tin ứng dụng**, không bật quyền thay user và không đảm bảo vị trí UI luôn giống nhau trên mọi OEM. Sau khi người dùng quay về app, kiểm tra lại permission bằng API hiện hành, **không mặc định đã thay đổi**. Nếu bị quản trị thiết bị hạn chế, Settings có thể không cho phép sửa.

### 7.4. Không suy ra “Never ask again” từ một Boolean

`ActivityCompat.shouldShowRequestPermissionRationale(activity, permission)` có thể giúp quyết định lúc nào nên giải thích trước request, nhưng giá trị `false` không chỉ có một nguyên nhân. Nó cũng có thể xuất hiện **trước lần xin quyền đầu** và ở các trạng thái mà OS không hiển thị rationale. Muốn điều khiển UI:

- Lưu một tín hiệu **app đã từng chủ động request tính năng** phục vụ UX; không coi đó là trạng thái permission.
- **Luôn** check `checkSelfPermission` khi cần thao tác.
- Sau kết quả denied, đề nghị fallback; chỉ hiển thị link Settings nếu có ích và user tự chọn.
- Không vòng lặp `requestPermission()` chỉ vì callback trả false.
- Không giả lập “đã cấp” bằng cách gán Boolean trong app khi OS vẫn từ chối.

## 8. Android: Photo Picker thay vì xin đọc toàn thư viện

Nếu người dùng muốn **chọn một ảnh có sẵn**, Android Photo Picker cho phép họ chọn item cụ thể mà không cần quyền đọc rộng toàn thư viện trong luồng tương thích.

### 8.1. Chọn ảnh bằng Activity Result

```kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ChooseOnePhoto(
    onSelected: (Uri) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) onSelected(uri)
        // null = user hủy chọn; không coi đó là lỗi quyền.
    }

    Button(onClick = {
        picker.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }) {
        Text("Chọn ảnh có sẵn")
    }
}
```

Photo Picker có cơ chế khả dụng/fallback theo phiên bản Android, module hệ thống và phiên bản AndroidX. Dự án cần chọn dependency tương thích và **kiểm thử trên các OS mục tiêu**. Picker cung cấp quyền truy cập **các item user đã chọn** theo contract, **không đồng nghĩa** app có quyền đọc mọi ảnh về sau. Nếu cần ảnh còn trong nhật ký khi offline lâu, app nên **sao chép có kiểm soát** nguồn được chọn sang app-private persistent storage trong khi còn quyền.

### 8.2. Đọc content URI đúng cách

```kotlin
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException

suspend fun readChosenPhotoSmall(
    context: Context,
    selected: Uri,
    maxBytes: Long = 8L * 1024 * 1024
): ByteArray = withContext(Dispatchers.IO) {
    val stream = context.contentResolver.openInputStream(selected)
        ?: throw IOException("Không đọc được ảnh đã chọn")

    stream.use { source ->
        val output = java.io.ByteArrayOutputStream()
        val buffer = ByteArray(32 * 1024)
        var total = 0L
        var emptyReads = 0
        while (true) {
            val count = source.read(buffer)
            if (count < 0) break
            if (count == 0) {
                emptyReads++
                if (emptyReads >= 8) {
                    throw IOException("Nguồn ảnh không trả dữ liệu")
                }
                continue
            }
            emptyReads = 0
            total += count
            if (total > maxBytes) {
                throw IOException("Ảnh vượt giới hạn cho ví dụ")
            }
            output.write(buffer, 0, count)
        }
        output.toByteArray()
    }
}
```

Đây là **minh họa đọc file nhỏ để kiểm tra I/O**, không khuyến nghị tải toàn bộ ảnh sản xuất vào RAM. Với ảnh lớn, **stream trực tiếp sang staging file**, kiểm tra kích thước/định dạng an toàn rồi chuyển sang file app-private bền vững; xử lý cancellation, storage full, path ownership và file chưa copy xong. **Không** dùng `File(uri.path!!)`; URI có thể được một content provider/cloud backend phục vụ. `DISPLAY_NAME` và MIME do provider trả không phải bằng chứng bảo mật.

### 8.3. Khi người dùng hủy picker

- Trả về màn hình nhật ký đang soạn, không xóa draft.
- Không tự xin `READ_MEDIA_IMAGES` sau khi người dùng hủy Photo Picker.
- Không ghi “Người dùng từ chối quyền thư viện” nếu thật ra họ chỉ đóng giao diện chọn ảnh.
- Nếu file được chọn rồi quyền không còn hoặc provider bị xóa, hiển thị “Không thể đọc ảnh này, vui lòng chọn lại” và giữ văn bản.

## 9. Android: vị trí tùy chọn, gần đúng và dịch vụ tắt

Chỉ điền địa điểm khi A chủ động bấm **“Dùng vị trí hiện tại”**. Với ví dụ chỉ cần tên khu vực/địa chỉ gần đúng, có thể thiết kế dựa trên `ACCESS_COARSE_LOCATION` và một location provider phù hợp.

### 9.1. Yêu cầu coarse khi đủ cho nghiệp vụ

```kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun OptionalLocationAction(
    onLocate: () -> Unit,
    onManualEntry: () -> Unit
) {
    val context = LocalContext.current
    val requestCoarse = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) onLocate()
    }

    Column {
        Button(onClick = {
            val granted = ContextCompat.checkSelfPermission(
                context, Manifest.permission.ACCESS_COARSE_LOCATION
            ) == PackageManager.PERMISSION_GRANTED
            if (granted) {
                onLocate()
            } else {
                requestCoarse.launch(
                    Manifest.permission.ACCESS_COARSE_LOCATION
                )
            }
        }) {
            Text("Dùng vị trí gần đúng")
        }
        TextButton(onClick = onManualEntry) {
            Text("Nhập địa điểm thủ công")
        }
    }
}
```

`onLocate` **chưa có implementation thực**: cần kiểm tra location services khả dụng, giới hạn thời gian chờ, phản hồi vị trí không có/sai số lớn và phép suy địa chỉ nếu có, **không giữ form bị khóa** trong lúc đợi. Nếu user từ chối, callback không gọi `onLocate`; nút nhập tay vẫn mở được. Nếu app thật cần vị trí chính xác, trên các Android version hỗ trợ approximate/precise cần thiết kế yêu cầu coarse/fine và UI chịu được người dùng chỉ cấp approximate; không **tự động** buộc precise.

### 9.2. Tại sao không xin background location?

Người dùng đang mở form và muốn điền địa điểm **một lần** là nhu cầu **foreground**. `ACCESS_BACKGROUND_LOCATION` hoặc vị trí “Always” có phạm vi mạnh hơn và quy trình riêng theo OS/policy; không xin chỉ vì đội phát triển thấy tiện để tự động gắn vị trí sau này. Nếu sản phẩm có nhiệm vụ định vị chạy nền thật, đó là một **feature khác** cần mục đích, thời điểm, UX, disclosure, bảo mật và kiểm thử riêng.

### 9.3. “Được quyền” nhưng không có kết quả

Location permission được cấp vẫn có thể không lấy được vị trí vì:

- Dịch vụ vị trí toàn thiết bị đang tắt.
- Tín hiệu yếu hoặc chưa có fix phù hợp.
- Dữ liệu last known location quá cũ/không phù hợp.
- Timeout, battery policy hoặc không có provider.
- Người dùng chỉ cho approximate, nhưng UI cần một địa chỉ/điểm chính xác.

**Không tự tạo vĩ độ/kinh độ (0,0)** như giá trị mặc định rồi gửi lên backend. Dùng kiểu `NoLocation` hoặc `LocationUnavailable`; người dùng có thể nhập địa chỉ hoặc để trống khi nghiệp vụ cho phép.

## 10. Android: thông báo là tính năng bổ sung

Một ứng dụng quản lý công việc có thể hoạt động mà không đẩy thông báo ra ngoài app. Trên Android 13 (API 33) trở lên, phần lớn notifications thông thường cần runtime `POST_NOTIFICATIONS` theo các điều kiện OS/target; phiên bản cũ và một số loại notification có quy tắc khác. Cần phân biệt:

- **Notification permission:** có cho phép app hiển thị notification theo OS hay không?
- **Kênh thông báo (channel):** user có thể tắt riêng một category dù app permission tổng vẫn có.
- **Thiết lập sản phẩm:** user có bật nhắc việc cho một task hay không?
- **Lịch thực thi:** Android/Doze/WorkManager/alarm constraints có thể ảnh hưởng thời điểm.

### 10.1. Chỉ hỏi khi bật nhắc việc

```kotlin
import android.Manifest
import android.os.Build
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun ReminderPermissionAction(
    onCanShowNotification: () -> Unit,
    onUseInAppReminders: () -> Unit
) {
    val context = LocalContext.current
    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) onCanShowNotification()
        else onUseInAppReminders()
    }

    Column {
        Button(onClick = {
            if (Build.VERSION.SDK_INT < 33) {
                // Kiểm tra thêm channel/app notification settings trong thực tế.
                onCanShowNotification()
            } else {
                val granted = ContextCompat.checkSelfPermission(
                    context, Manifest.permission.POST_NOTIFICATIONS
                ) == PackageManager.PERMISSION_GRANTED
                if (granted) onCanShowNotification()
                else permissionLauncher.launch(
                    Manifest.permission.POST_NOTIFICATIONS
                )
            }
        }) {
            Text("Bật thông báo nhắc việc")
        }
        TextButton(onClick = onUseInAppReminders) {
            Text("Chỉ xem nhắc việc trong ứng dụng")
        }
    }
}
```

**Chú ý:** callback `onCanShowNotification` mới nói runtime permission **không chặn** ở nhánh minh họa, **không đảm bảo** notification thật sự được OS hiển thị hay đúng giờ. Production kiểm tra `NotificationManagerCompat.areNotificationsEnabled()`, channel importance, policy, scheduling và exception. Nếu user denied, app không tự gửi notification rồi chỉ hy vọng OS nhận, và không mất dữ liệu reminder đã lưu trong database.

### 10.2. Trải nghiệm khi quyền thông báo bị từ chối

Nên có một màn **Lịch việc/Nhắc việc** trong app: các mục có ngày đến hạn, trạng thái quá hạn và nút xử lý. Có thể hiển thị một thông điệp không ép buộc: “Bạn có thể bật thông báo bất cứ lúc nào trong Cài đặt.” Không làm phiên đăng nhập, lưu ghi chú hay đồng bộ ngoại tuyến phụ thuộc một permission thông báo.

## 11. iOS: chọn API thay cho xin quyền rộng

Trên iOS, hai cách “có ảnh từ thư viện” có thể có mô hình cấp quyền rất khác:

- **PhotosPicker** cho người dùng chọn các item cụ thể trong giao diện hệ thống, thường không cần app xin quyền truy cập toàn thư viện bằng `PHPhotoLibrary.requestAuthorization` cho thao tác chọn.
- **PhotoKit** dùng khi app thật sự cần đọc/quản lý tài sản ảnh trong thư viện qua `PHPhotoLibrary/PHAsset` và cần xét authorization phù hợp, bao gồm `limited`.

Tương tự, chọn tài liệu qua Files/document picker khác với quét toàn bộ filesystem; một ứng dụng không nên xin quyền/mức truy cập rộng khi chỉ cần người dùng chọn một file.

| Mục đích iOS | API thích hợp | Fallback khi không thể dùng |
|---|---|---|
| Lưu ghi chú văn bản | App-private local store | Không cần quyền Photos/camera/GPS |
| Chọn ảnh có sẵn | SwiftUI `PhotosPicker` | Bỏ qua ảnh, thêm mô tả văn bản hoặc dùng Files picker theo thiết kế |
| Đọc thư viện ảnh toàn diện | PhotoKit khi có use case thật | Chọn item qua picker; tôn trọng limited access |
| Camera tự hiển thị preview | AVFoundation/camera capture | Gõ mô tả hoặc chọn ảnh từ picker |
| Điền vị trí khi dùng app | CoreLocation When In Use | Nhập địa điểm thủ công |
| Push/local notification | UserNotifications | Nhắc lịch trong app |
| Ghi âm giọng nói | AVAudioSession/AVFoundation mic authorization | Gõ nội dung |
| Chọn PDF từ Files | Document picker/security-scoped URL | Nhập nội dung bằng chữ nếu file không cần thiết |

**Không coi “không có dữ liệu từ API” là OS đã từ chối quyền**. Người dùng có thể không chọn ảnh, camera không tồn tại, hoặc ảnh còn nằm trên iCloud chưa tải được.

### 11.1. Usage-description keys và mô tả rõ ràng

Với các tài nguyên cần usage description, iOS yêu cầu ứng dụng khai báo purpose string tương ứng trong `Info.plist` trước khi truy cập. Ví dụ:

```xml
<key>NSCameraUsageDescription</key>
<string>Cho phép chụp ảnh để đính kèm vào nhật ký bạn đang tạo.</string>
<key>NSLocationWhenInUseUsageDescription</key>
<string>Chỉ dùng vị trí khi bạn chọn tự điền địa điểm ghi chú.</string>
<key>NSMicrophoneUsageDescription</key>
<string>Chỉ dùng micro khi bạn chọn ghi âm một ghi chú.</string>
```

**Không sao chép cả ba key nếu app không có tính năng tương ứng.** Đối với PhotoKit truy cập thư viện trực tiếp, key như `NSPhotoLibraryUsageDescription` có thể được yêu cầu theo API; với thao tác thêm vào thư viện, có key purpose riêng như `NSPhotoLibraryAddUsageDescription`. **PhotosPicker chọn item riêng không đồng nghĩa app phải yêu cầu quyền đọc toàn thư viện**. Khi build/phát hành, kiểm tra usage descriptions, privacy manifests và các yêu cầu liên quan theo SDK/OS và chính sách phát hành hiện hành.

Purpose string phải mô tả **mục đích thật**, không phải “Ứng dụng cần quyền để hoạt động tốt hơn” một cách chung chung. Không nêu “chỉ dùng trong ghi chú” nếu SDK thực tế gửi dữ liệu cho analytics/bên thứ ba.

## 12. iOS: chọn ảnh qua PhotosPicker khi không có toàn quyền thư viện

### 12.1. SwiftUI PhotosPicker là lựa chọn tốt cho thao tác đơn lẻ

```swift
import SwiftUI
import PhotosUI

struct OptionalPhotoField: View {
    @State private var selection: PhotosPickerItem?
    @State private var selectedImageData: Data?
    @State private var feedback: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            PhotosPicker(
                selection: $selection,
                matching: .images
            ) {
                Label("Chọn ảnh cho ghi chú", systemImage: "photo")
            }

            if let selectedImageData {
                Text("Đã chọn ảnh (" + String(selectedImageData.count)
                    + " byte); hãy lưu vào kho app trước khi đồng bộ.")
            }

            if let feedback {
                Text(feedback)
                    .accessibilityAddTraits(.updatesFrequently)
            }

            Text("Không có ảnh vẫn lưu được ghi chú.")
        }
        .task(id: selection) {
            guard let selection else { return }
            do {
                guard let data = try await selection
                    .loadTransferable(type: Data.self)
                else {
                    feedback = "Không đọc được ảnh đã chọn."
                    return
                }
                guard !Task.isCancelled else { return }
                selectedImageData = data
                feedback = nil
            } catch {
                if !Task.isCancelled {
                    feedback = "Không thể tải ảnh. Bạn có thể thử lại."
                }
            }
        }
    }
}
```

**Giới hạn quan trọng:** ví dụ cố tình đơn giản cho một ảnh nhỏ. `loadTransferable(type: Data.self)` có thể đưa toàn bộ dữ liệu vào RAM **trước khi** app có thể kiểm tra kích thước, không thích hợp mặc định cho ảnh/video rất lớn. Trong production, nên chọn transferable/file representation và stream/copy sang vùng staging, kiểm tra giới hạn và chuyển thành file bền vững đúng chính sách; đồng thời xử lý Swift concurrency, cancellation và việc user chọn ảnh mới khi ảnh cũ đang tải.

**PhotosPicker hủy:** nếu người dùng thoát mà không chọn ảnh mới, không gọi đây là “từ chối quyền Photos” hoặc mở một OS permission prompt khác ngay lập tức. Không cần ép user cấp quyền đọc toàn bộ thư viện để một ảnh vừa được chọn qua picker có thể được dùng.

### 12.2. PhotoKit limited access không phải lỗi

Nếu use case thực sự dùng `PHPhotoLibrary` trực tiếp, trạng thái authorization có thể gồm `authorized`, `limited`, `denied`, `restricted` và `notDetermined` (theo `PHAccessLevel`/OS áp dụng). Với `limited`, user đã cho phép app đọc **một tập ảnh được chọn**; ứng dụng phải:

- Hiển thị nội dung đã được cấp quyền, không yêu cầu chọn “Allow Full Access” như điều kiện dùng app.
- Cho user mở UI quản lý những ảnh đã chọn nếu cần và API cho phép.
- Không giả định fetch `PHAsset` trả tất cả tài sản trong thư viện.
- Xử lý ảnh đã bị user loại khỏi tập được cấp quyền sau khi vào Settings.
- Nếu muốn lưu ảnh vào báo cáo offline, sao chép asset được phép vào app-private store theo quyền hiện tại, trước khi hứa dữ liệu đã được lưu.

```swift
import Photos

enum LibraryScope {
    case notAsked
    case full
    case selectedOnly
    case deniedOrRestricted
    case unknown
}

func currentPhotoLibraryScope() -> LibraryScope {
    switch PHPhotoLibrary.authorizationStatus(for: .readWrite) {
    case .notDetermined:
        return .notAsked
    case .authorized:
        return .full
    case .limited:
        return .selectedOnly
    case .denied, .restricted:
        return .deniedOrRestricted
    @unknown default:
        return .unknown
    }
}
```

Hàm trên **chỉ để minh họa PhotoKit authorization**, **không cần gọi trước PhotosPicker**. Nếu app chỉ dùng PhotosPicker để nhận asset người dùng chủ động chọn, không đặt luồng chọn ảnh sau điều kiện `currentPhotoLibraryScope() == .full`. Không tự động gọi `requestAuthorization` chỉ vì trạng thái limited.

## 13. iOS: Camera optional, AVFoundation và quyền bị từ chối

Một ứng dụng dùng camera preview in-app nên hỏi camera khi user bấm hành động chụp, không khi mở trang nhật ký. `AVCaptureDevice.authorizationStatus(for: .video)` cho các trạng thái:

| Trạng thái | Hành vi |
|---|---|
| `.notDetermined` | Có thể request khi user chủ động bấm chụp |
| `.authorized` | Thử mở camera theo lifecycle, kiểm tra hardware và camera-in-use |
| `.denied` | Không gọi camera; cho fallback và đường mở Settings nếu user muốn |
| `.restricted` | Không khẳng định user tự đổi được; dùng fallback |
| Giá trị tương lai | Fail safely và báo không khả dụng, không default là granted |

### 13.1. Mã mẫu kiểm tra và yêu cầu camera

```swift
import Foundation
import AVFoundation

enum CameraActionResult {
    case ready
    case denied
    case restricted
    case noHardware
}

@MainActor
func requestCameraForCurrentAction() async -> CameraActionResult {
    guard AVCaptureDevice.default(for: .video) != nil else {
        return .noHardware
    }

    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized:
        return .ready
    case .notDetermined:
        let granted = await AVCaptureDevice.requestAccess(for: .video)
        return granted ? .ready : .denied
    case .denied:
        return .denied
    case .restricted:
        return .restricted
    @unknown default:
        return .restricted
    }
}
```

Hàm này **không tự mở camera**. View gọi khi user bấm Chụp ảnh, nhận `.ready` rồi mới khởi tạo capture session theo lifecycle và kiểm tra quyền một lần nữa tại điểm dùng. Nếu người dùng đã rời màn hình trong lúc OS dialog mở, **không được tự chụp/khởi động preview ở màn hình khác** chỉ vì callback trả granted. Dùng intent token/active screen check nếu luồng có điều hướng bất đồng bộ.

### 13.2. Mở trang Settings nếu user chọn

```swift
import UIKit

func openOwnAppSettings() {
    guard let url = URL(
        string: UIApplication.openSettingsURLString
    ) else { return }
    UIApplication.shared.open(url)
}
```

API mở Settings **không đảm bảo** có một nút cho từng quyền hoặc user sẽ thay đổi trạng thái. Sau khi app quay lại foreground, query authorization status hiện hành; đừng tự chuyển UI sang “đã cấp” chỉ vì app đã mở Settings.

### 13.3. Camera permission không phải điều kiện để đọc văn bản

- Không request `NSCameraUsageDescription`/camera authorization chỉ vì form Nhật ký có trường ảnh tùy chọn.
- Khi denied, nút **Tiếp tục không có ảnh** giữ nháp và điều hướng.
- Nếu người dùng muốn thêm ảnh, có thể dùng PhotosPicker (không cần mở camera), hoặc nhập mô tả thủ công.
- Nếu `AVCaptureDevice.default(for: .video)` trả nil (máy không có camera phù hợp), nên báo “Thiết bị không có camera khả dụng” thay vì “Bạn đã từ chối quyền”.
- Nếu camera đang bị ứng dụng khác chiếm hoặc capture session fail, xử lý lỗi thiết bị; không nhắc quyền lặp vô hạn.

## 14. iOS: CoreLocation When In Use và Reduced Accuracy

Với việc điền địa điểm **theo yêu cầu ngay trong màn hình**, cần mục đích foreground rõ và `NSLocationWhenInUseUsageDescription`. `CLLocationManager` còn có trạng thái dịch vụ vị trí toàn máy và mức độ chính xác.

### 14.1. Trạng thái authorization

| CoreLocation status | UX |
|---|---|
| `.notDetermined` | Khi user chọn “Dùng vị trí”, request When In Use |
| `.authorizedWhenInUse` | Dùng vị trí khi app trong ngữ cảnh cho phép, không tự theo dõi background |
| `.authorizedAlways` | Không đồng nghĩa app nên luôn thu thập; feature này vẫn chỉ dùng khi user chọn |
| `.denied` | Nhập tay; có thể dẫn Settings khi user yêu cầu |
| `.restricted` | Nhập tay; giải thích không khả dụng theo policy |
| Location Services OFF | Dùng fallback, không coi permission denied |

Với iOS hỗ trợ mức chính xác, `CLLocationManager.accuracyAuthorization` có thể cho biết **full** hoặc **reduced accuracy**. Nếu chỉ cần một khu vực gần đúng, reduced accuracy có thể đáp ứng; nếu cần địa điểm chính xác cho an toàn công việc, hỏi xác nhận, cho user chọn/nhập vị trí và chỉ cân nhắc temporary full accuracy khi thực sự cần cùng usage description/purpose key phù hợp. **Không tự tạo tọa độ chính xác từ reduced result.**

### 14.2. Ví dụ điều phối, không tự chạy khi mở màn hình

```swift
import Foundation
import CoreLocation
import Combine

@MainActor
final class OptionalLocationCoordinator:
    NSObject, ObservableObject, CLLocationManagerDelegate {

    @Published var message = "Bạn có thể nhập địa điểm thủ công."
    @Published var suggestedCoordinate: CLLocationCoordinate2D?

    private let manager = CLLocationManager()
    private var pendingUserRequest = false

    override init() {
        super.init()
        manager.delegate = self
    }

    func userTappedUseCurrentLocation() {
        pendingUserRequest = true
        guard CLLocationManager.locationServicesEnabled() else {
            pendingUserRequest = false
            message = "Dịch vụ vị trí đang tắt. Hãy nhập địa điểm."
            return
        }

        switch manager.authorizationStatus {
        case .notDetermined:
            manager.requestWhenInUseAuthorization()
        case .authorizedWhenInUse, .authorizedAlways:
            manager.requestLocation()
        case .denied, .restricted:
            pendingUserRequest = false
            message = "Không thể dùng GPS. Hãy nhập địa điểm thủ công."
        @unknown default:
            pendingUserRequest = false
            message = "Không xác định quyền vị trí. Có thể nhập tay."
        }
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        guard pendingUserRequest else { return }
        switch manager.authorizationStatus {
        case .authorizedWhenInUse, .authorizedAlways:
            manager.requestLocation()
        case .denied, .restricted:
            pendingUserRequest = false
            message = "Bạn có thể nhập địa điểm thủ công."
        default:
            break
        }
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        pendingUserRequest = false
        guard let candidate = locations.last else {
            message = "Chưa có vị trí. Hãy nhập địa điểm."
            return
        }
        // Chỉ là suggestion; user quyết định có lưu vào ghi chú.
        suggestedCoordinate = candidate.coordinate
        message = manager.accuracyAuthorization == .reducedAccuracy
            ? "Vị trí gần đúng. Bạn có thể chỉnh lại."
            : "Đã gợi ý vị trí. Hãy xác nhận trước khi lưu."
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        pendingUserRequest = false
        message = "Chưa lấy được vị trí. Bạn có thể nhập tay."
    }
}
```

Đây là **mã minh họa**: UI cần cung cấp trường nhập tay và cách bỏ qua, có thể kiểm tra `horizontalAccuracy`/tuổi kết quả, kiểm soát timeout, hủy yêu cầu khi người dùng rời màn hình và xử lý authorization callback sau Settings. Mã không tự biến suggestion thành field đã được user xác nhận; **không thu thập location trong initializer**. Trong dự án có concurrency strict checking, cần điều chỉnh delegate isolation phù hợp phiên bản Swift/iOS deployment và giao thức CoreLocation đang dùng.

### 14.3. Giới hạn truy cập vị trí: lúc nào nên dừng

- Khi người dùng không chọn nút định vị.
- Khi người dùng từ chối hoặc chọn nhập tay.
- Khi đã lấy được một gợi ý đủ cho mục đích, không tiếp tục tracking.
- Khi form bị hủy hoặc chuyển sang tài khoản khác.
- Khi permission bị thu hồi hoặc location service bị tắt.

Tránh viết một singleton tự khởi động `startUpdatingLocation` ở app launch cho feature chỉ cần định vị một lần. Nếu có quyền Always từ một tính năng khác, **không lấy đó làm lý do** gửi vị trí định kỳ cho nhật ký.

## 15. iOS: nhắc việc mà không bắt buộc thông báo

Trên iOS, UserNotifications quản lý authorization, và một số trạng thái như `provisional`/`ephemeral` (khi áp dụng) khác với full authorization. Ngay cả khi authorized, Focus/notification settings/scheduling vẫn có thể ảnh hưởng hiển thị.

### 15.1. Chỉ request khi user bật thông báo

```swift
import Foundation
import UserNotifications

enum ReminderPermissionOutcome {
    case allowed
    case notAllowed
    case error
}

func requestOptionalReminderNotifications(
    completion: @escaping (ReminderPermissionOutcome) -> Void
) {
    let center = UNUserNotificationCenter.current()
    center.requestAuthorization(
        options: [.alert, .sound, .badge]
    ) { granted, error in
        DispatchQueue.main.async {
            if error != nil {
                completion(.error)
            } else {
                completion(granted ? .allowed : .notAllowed)
            }
        }
    }
}
```

Hàm minh họa chỉ được gọi **sau khi user chọn bật reminder**, không ở init của app. Production nên đọc `getNotificationSettings` trước và xử lý `notDetermined`, `denied`, `authorized`, `provisional`, `ephemeral` theo SDK/OS phù hợp. Trả `allowed` trong callback không đảm bảo một notification cụ thể sẽ xuất hiện đúng giờ hoặc vượt Focus.

**Trạng thái bị từ chối:** reminder vẫn nằm trong local database, app có màn **Hôm nay / Sắp tới / Quá hạn**. Nếu user chọn “Chỉ xem nhắc việc trong app”, ứng dụng không bật notification âm thầm. Nếu notification đã được lên lịch trước lúc user tắt quyền, UI không tự đánh dấu nhắc việc nghiệp vụ là “đã hoàn tất”.

## 16. Ghi âm tùy chọn: microphone và đường nhập văn bản

Với một nhật ký có hỗ trợ ghi âm giọng nói, **microphone là một feature tăng cường**:

- Android: chỉ yêu cầu `RECORD_AUDIO` khi bắt đầu ghi; dừng recorder khi user hủy, app mất quyền hoặc lifecycle không còn phù hợp.
- iOS: khai báo `NSMicrophoneUsageDescription` và dùng API authorization audio theo SDK/OS phù hợp; không bật recording khi mở màn hình.
- Khi denied/restricted: người dùng vẫn có thể gõ ghi chú, dán văn bản hoặc đính kèm tài liệu đã được chọn.
- Không tự động chuyển sang thu âm một nguồn khác, không dùng speech recognition thay thế nếu cơ chế này cũng đòi quyền/chấp thuận khác.
- Âm thanh đã ghi là dữ liệu nhạy cảm: phân vùng theo account, hạn chế file tạm/retention, không log/chia sẻ/đồng bộ khi user chưa hoàn thành hành động lưu.

Nếu ứng dụng hoàn toàn không có tính năng ghi âm, **không thêm permission microphone** “để dự phòng cho tương lai”. Cấu hình manifest/plist cần phản ánh tính năng thật trong bản phát hành hiện tại.

## 17. Quyền có thể thay đổi trong lúc ứng dụng đang chạy

Một lỗi phổ biến là app kiểm tra permission ở `onCreate`/app launch rồi giữ kết quả mãi. Người dùng có thể:

- Tắt quyền trong Settings khi app ở nền, rồi quay lại.
- Chọn cấp quyền **một lần** ở các phiên bản/hệ điều hành có hỗ trợ.
- Để hệ điều hành tự đặt lại quyền của ứng dụng ít dùng (trên những Android version/điều kiện tương ứng).
- Chuyển từ precise sang approximate hoặc full sang limited.
- Tắt location services toàn thiết bị, dù permission của app vẫn được cấp.
- Tắt riêng kênh thông báo, bật Focus hoặc tắt notification settings.
- Chuyển tài khoản, đổi thiết bị hoặc cài đặt lại app.

**Quy tắc:** trước mỗi thao tác cần quyền, kiểm tra lại khả năng hiện hành; khi callback quay lại, kiểm tra **screen intent/session lease và vòng đời** trước khi ghi dữ liệu.

### 17.1. Mô hình tình huống race

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Màn hình nhật ký
    participant OS as Hệ điều hành
    participant API as Camera/Location API
    U->>UI: Nhấn Chụp ảnh
    UI->>OS: Kiểm tra/xin camera permission
    OS-->>UI: Đã cấp
    U->>OS: Tắt quyền trong Settings/chuyển màn hình
    UI->>API: Thử mở camera theo action cũ
    API-->>UI: SecurityException/denied/unavailable
    UI->>UI: Đóng resource, bỏ action cũ
    UI-->>U: Giữ bản nháp; cung cấp fallback
```

OS không nhất thiết luôn đưa ra đúng callback/exception trong mọi tình huống; sơ đồ diễn tả **điểm cần phòng vệ**. Khi gặp exception do quyền bị thu hồi, không được catch rồi tiếp tục sử dụng tài nguyên không còn quyền. Với Android, vòng đời Activity/Fragment và Compose state có thể thay; trên iOS, Swift Task hoàn tất khi View đã biến mất cũng có thể tạo hành động không mong muốn.

### 17.2. Hai lần kiểm tra phù hợp

1. **Trước request:** để biết có cần request OS hay không và không gọi API chắc chắn bị từ chối.
2. **Tại nơi thực sự dùng resource / khi callback về:** xác minh vẫn đúng tính năng, tài khoản và permission/capability hiện hành; xử lý ngoại lệ nếu OS thay đổi giữa kiểm tra và sử dụng.

Đây vẫn có thể là race kiểu TOCTOU (*time-of-check to time-of-use*): permission có thể thay đổi ngay sau check. Vì vậy code mở tài nguyên phải có error path, đóng stream/camera session/recorder và đưa người dùng trở lại fallback.

### 17.3. Nhận kết quả OS dialog sau khi user đã rời màn hình

Giả sử A bấm Chụp ảnh ở `CV-042`, nhưng trong lúc OS prompt mở, user đổi tab, chuyển tài khoản hoặc đóng form. Sau đó OS trả “Granted”.

App **không được**:

- Tự chụp ảnh ngay trong màn hình không còn liên quan.
- Gắn ảnh vào bản nháp của tài khoản B vì “current task” đã đổi.
- Khởi động recorder hay location tracking vì callback muộn.
- Ghi vào một file ID đã được cleanup sau logout.

Giữ một **action request ID** và owner (noteId, accountScope, sessionGeneration) cho feature; chỉ tiếp tục khi request vẫn còn hiệu lực. Nếu không, hủy ý định và giữ UI an toàn. Một permission granted không có nghĩa **lệnh chụp/ghi dữ liệu của mọi phiên trước** vẫn hợp lệ.

## 18. Kiến trúc capability: quyền là adapter, không phải điều kiện save

Một cách tổ chức rõ ràng:

```text
Presentation (Compose / SwiftUI)
  ├── NoteEditor: title, body, checklist, save draft
  ├── OptionalPhotoAction: camera OR photo picker OR skip
  ├── OptionalLocationAction: current location OR manual location OR none
  └── OptionalReminderAction: OS notifications OR in-app schedule

Application / Use cases
  ├── SaveNoteUseCase           <-- KHÔNG phụ thuộc permission camera/GPS
  ├── AttachChosenPhotoUseCase  <-- nhận URI/URL được phép, import safely
  ├── SuggestLocationUseCase    <-- chạy nếu user vừa chọn
  └── ScheduleReminderUseCase   <-- lưu task dù OS notify bị từ chối

Infrastructure / SDK adapters
  ├── Android ActivityResult, Photo Picker, CameraX, Location API
  ├── iOS PhotosPicker, AVFoundation, CoreLocation, UserNotifications
  ├── Local DB and app-private file store
  └── Networking/outbox/backend
```

**Điều kiện kiến trúc:** `SaveNoteUseCase` phụ thuộc validation nghiệp vụ (ví dụ title có chữ), repository bền vững và account session hợp lệ, **không cần gọi permission adapter**. Chỉ các use case tăng cường mới cần capability. Phương án đa nền tảng có thể chia sẻ loại kết quả/tiêu chí fallback, nhưng API quyền cụ thể phải được thực thi/kiểm thử trên từng nền tảng.

### 18.1. Domain model “không có ảnh” phải hợp lệ

Ví dụ JSON/persistence:

```json
{
  "noteId": "CV-042",
  "title": "Kiểm tra bộ điều khiển",
  "body": "Chưa thể tiếp cận tủ điện; cần kiểm tra tiếp",
  "status": "pending",
  "attachmentIds": [],
  "location": null,
  "reminder": {
    "dueAt": "2027-01-12T09:00:00Z",
    "inAppOnly": true
  },
  "syncState": "PENDING_SYNC"
}
```

Không nên tạo `attachmentIds=[""]`, `latitude=0` hoặc địa chỉ “Unknown” rồi gửi làm dữ liệu thật. Dữ liệu **không có** khác với dữ liệu **đo được bằng 0** và khác với người dùng **đã từ chối**; backend cần hiểu optional fields/null theo contract. Ngày trong JSON chỉ là dữ liệu giả của bài, không phải lịch thực tế.

### 18.2. Save core là thao tác riêng

```kotlin
import kotlinx.coroutines.CancellationException

data class NoteDraftInput(
    val noteId: String,
    val title: String,
    val body: String,
    val attachmentIds: List<String>,
    val manualLocationText: String?
)

sealed interface SaveResult {
    data class SavedLocally(val noteId: String) : SaveResult
    data class Invalid(val reason: String) : SaveResult
    data class Failed(val reason: String) : SaveResult
}

interface LocalNoteRepository {
    suspend fun saveDraftAndPendingOperation(input: NoteDraftInput)
}

class SaveNoteUseCase(
    private val repository: LocalNoteRepository
) {
    suspend fun save(input: NoteDraftInput): SaveResult {
        if (input.title.isBlank()) {
            return SaveResult.Invalid("Cần nhập tiêu đề")
        }
        return try {
            repository.saveDraftAndPendingOperation(input)
            SaveResult.SavedLocally(input.noteId)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            SaveResult.Failed("Không lưu được trên thiết bị")
        }
    }
}
```

**Ý tưởng chính:** hàm save chỉ biết dữ liệu đã được user chọn/gõ và repository; **không có Manifest.permission.CAMERA hoặc CLLocationManager trong use case**. Mã minh họa chuyển tiếp `CancellationException` để không biến hủy coroutine thành một lỗi lưu giả; production vẫn cần xử lý DB constraint/duplicate operation, đảm bảo note + outbox được commit atomically và phân loại lỗi storage thật. Nếu thành công, kết quả là **SavedLocally**, không phải server-synced.

### 18.3. Lược đồ capability thuộc UI, không phải nguồn sự thật OS

```kotlin
enum class CapabilityState {
    AVAILABLE,
    CAN_REQUEST,
    DENIED,
    LIMITED,
    RESTRICTED,
    HARDWARE_MISSING,
    SERVICE_DISABLED
}

enum class PhotoActionRoute {
    OPEN_IN_APP_CAMERA,
    REQUEST_CAMERA_FOR_ACTION,
    SHOW_CAMERA_FALLBACK
}

fun decideCameraRoute(
    capability: CapabilityState
): PhotoActionRoute = when (capability) {
    CapabilityState.AVAILABLE ->
        PhotoActionRoute.OPEN_IN_APP_CAMERA
    CapabilityState.CAN_REQUEST ->
        PhotoActionRoute.REQUEST_CAMERA_FOR_ACTION
    CapabilityState.DENIED,
    CapabilityState.LIMITED,
    CapabilityState.RESTRICTED,
    CapabilityState.HARDWARE_MISSING,
    CapabilityState.SERVICE_DISABLED ->
        PhotoActionRoute.SHOW_CAMERA_FALLBACK
}
```

**Quan trọng:** `CapabilityState` là model **đã được adapter chuyển đổi có ngữ cảnh**, không phải một enum mà Android/iOS trả trực tiếp. Camera không có “limited” như PhotoKit; nếu mapper nhận trạng thái không thích hợp thì fail closed/fallback thay vì coi là granted. `CAN_REQUEST` không được suy ra chỉ từ `shouldShowRequestPermissionRationale`; OS prompt có thể không xuất hiện trong một số trường hợp.

### 18.4. Test thuần logic cho core và fallback

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class OptionalPermissionPolicyTest {
    @Test
    fun deniedCameraShowsFallbackInsteadOfOpening() {
        assertEquals(
            PhotoActionRoute.SHOW_CAMERA_FALLBACK,
            decideCameraRoute(CapabilityState.DENIED)
        )
    }

    @Test
    fun hardwareMissingStillShowsFallback() {
        assertEquals(
            PhotoActionRoute.SHOW_CAMERA_FALLBACK,
            decideCameraRoute(CapabilityState.HARDWARE_MISSING)
        )
    }

    @Test
    fun firstTimeCameraRequestOnlyAfterAction() {
        assertEquals(
            PhotoActionRoute.REQUEST_CAMERA_FOR_ACTION,
            decideCameraRoute(CapabilityState.CAN_REQUEST)
        )
    }

    @Test
    fun coreDraftIsValidWithoutAttachmentAndLocation() {
        val draft = NoteDraftInput(
            noteId = "CV-042",
            title = "Kiểm tra bộ điều khiển",
            body = "Ghi chú bằng chữ",
            attachmentIds = emptyList(),
            manualLocationText = null
        )
        assertTrue(draft.title.isNotBlank())
        assertTrue(draft.attachmentIds.isEmpty())
    }
}
```

Đây là unit test cho **logic thuần**, **chưa chạy trong tài liệu**. Nó không chứng minh OS permission dialog, API camera hay Room đã lưu thành công; cần integration/device testing. Test cuối chỉ xác nhận shape dữ liệu phù hợp, muốn chứng minh SaveNoteUseCase phải dùng fake repository và gọi use case thực.

### 18.5. Swift: policy giống nhau, hệ điều hành khác nhau

```swift
import Foundation

enum OptionalCapability {
    case available
    case canRequest
    case denied
    case limited
    case restricted
    case unavailable
}

enum CameraRoute: Equatable {
    case openCamera
    case requestCamera
    case keepEditingWithFallback
}

func cameraRoute(for capability: OptionalCapability) -> CameraRoute {
    switch capability {
    case .available:
        return .openCamera
    case .canRequest:
        return .requestCamera
    case .denied, .limited, .restricted, .unavailable:
        return .keepEditingWithFallback
    }
}

struct LocalNoteDraft {
    let noteId: String
    let title: String
    let body: String
    let attachmentIds: [String]
    let locationLabel: String?
}

func coreDraftCanSave(_ draft: LocalNoteDraft) -> Bool {
    !draft.title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
}
```

```swift
import XCTest

final class OptionalCapabilityTests: XCTestCase {
    func testDeniedCameraKeepsEditorUsable() {
        XCTAssertEqual(
            cameraRoute(for: .denied),
            .keepEditingWithFallback
        )
    }

    func testManualOnlyNoteIsValid() {
        let draft = LocalNoteDraft(
            noteId: "CV-042",
            title: "Kiểm tra bộ điều khiển",
            body: "Ghi chú bằng chữ",
            attachmentIds: [],
            locationLabel: nil
        )
        XCTAssertTrue(coreDraftCanSave(draft))
    }
}
```

SwiftUI View không nên gọi `requestAccess` trong `body`; chỉ gọi khi có tương tác. Kiến trúc có thể chia sẻ **ma trận test và ý nghĩa capability** giữa Kotlin/Swift, nhưng không nên copy nguyên permission API hay giả định callback/lifecycle giống nhau.

## 19. Offline-first: từ chối quyền không được tạo lỗi đồng bộ giả

Người dùng tạo `CV-042` ngoại tuyến khi từ chối camera, location, notifications. Một cách triển khai sai là:

```text
SaveNote ->
  require(cameraGranted AND locationGranted AND notificationsGranted)
  else return "Cannot sync"
```

Thiết kế đúng:

```text
SaveNote:
  validate title/body and required business fields
  validate optional attachments only if user added them
  local transaction:
    save note (location=null, attachmentIds=[])
    add pending sync operation
  show "Đã lưu trên thiết bị"

Optional photo:
  if user taps -> picker/camera flow
  if denied -> keep note, no fake attachment

Optional location:
  if user taps -> one-shot location suggestion
  if denied/unavailable -> manual or null

Optional notification:
  reminder schedule stored in DB
  OS notification if allowed and configured
  otherwise show in-app schedule

Background sync:
  driven by outbox/network/session
  NOT driven by permission camera/location/notification
```

### 19.1. Những sự kiện không đồng nghĩa

| Sự kiện | Có nghĩa | Không có nghĩa |
|---|---|---|
| User từ chối camera | App không được dùng camera theo quyền hiện tại | Ghi chú không thể lưu/đồng bộ |
| User không chọn ảnh | Ghi chú không có attachment | User đã từ chối Photos |
| GPS không xác định vị trí | Không có gợi ý địa điểm hợp lệ | Người dùng chắc chắn bị denied |
| Notifications denied | Không thể hứa nhắc ngoài app như dự kiến | Reminder nghiệp vụ đã mất |
| Local DB commit thành công | Ghi chú đã lưu trên thiết bị theo contract | Server đã ACK |
| Worker kết thúc lượt | Lượt công việc đã kết thúc theo scheduler | Mọi ghi chú đã sync |
| Server ACK operation | Một ý định ghi đã được server xác nhận | Permission trạng thái cũ vẫn còn được cấp |

### 19.2. Dữ liệu đã thu thập trước khi user rút quyền

Nếu A đã từng cho camera/GPS và sau đó thu hồi:

- App **phải ngừng truy cập mới** khi không còn quyền.
- Việc có được **giữ bản ảnh/vị trí đã lưu trước đó** phụ thuộc lựa chọn user, mục đích ban đầu và chính sách retention/xóa. Không tự coi việc OS revoke là lệnh xóa toàn bộ mọi file đã lưu, nhưng cũng không dùng nó để biện minh cho việc tiếp tục thu thập.
- Nếu mục đích đã hết, cần dọn file tạm/cache, tránh tiếp tục hiển thị dữ liệu ở tài khoản khác.
- Nếu user yêu cầu xóa một ảnh/location entry, thực hiện theo quyền sở hữu/phạm vi và backend deletion workflow, không chỉ xóa UI thumbnail.
- Nếu một pending operation cũ vẫn mang location đã gắn trước khi revoke, cần chính sách rõ về việc **có được gửi tiếp hay không** theo mục đích/đồng ý của sản phẩm, không tự suy từ permission hiện tại.

### 19.3. Cách ly tài khoản

Một permission camera được cấp cho **ứng dụng trên thiết bị**, không phải cấp quyền truy cập dữ liệu của tài khoản A cho tài khoản B. Sau account switch:

- Ảnh/metadata và các action callback phải gắn owner/account/session generation.
- Giao diện B không hiện draft/ảnh/location của A qua cache key dùng chung.
- Background worker của A không tự lấy token B để gửi nháp A.
- App có thể vẫn có OS camera permission, nhưng không tự mở camera hoặc gắn tài nguyên vào B khi không có intent mới của B.

## 20. Accessibility và UX không cưỡng ép

### 20.1. Thiết kế form duy trì tiến độ

Khi OS dialog bị từ chối, giao diện cần:

1. Giữ tiêu đề, body, checklist, con trỏ focus, trạng thái cuộn và dữ liệu form đã lưu thích hợp.
2. Quay lại nơi user vừa bấm action, không reset màn hình sang onboarding.
3. Có nút **Tiếp tục không có ảnh / Nhập địa điểm thủ công / Chỉ nhắc trong app**.
4. Có giải thích không phán xét, không hù dọa, không che nút Lưu.
5. Không hiển thị một modal mới ngay sau khi user đã từ chối.
6. Cho user thay đổi quyết định sau này, nhưng **không liên tục yêu cầu lại** khi mở app.

### 20.2. Phương án điều khiển khi thiếu quyền

| Trạng thái | Nút chính | Nút phụ | Focus/Thông báo |
|---|---|---|---|
| Camera chưa hỏi | “Chụp ảnh” (có thể request) | “Tiếp tục không có ảnh” | Nêu mục đích ở gần nút |
| Camera denied | “Tiếp tục ghi chú” | “Chọn ảnh có sẵn”, “Cài đặt” nếu user muốn | Screen reader đọc lỗi và fallback |
| GPS denied | “Nhập địa điểm” | “Thử lại vị trí” khi user chọn | Không làm mất ký tự đang nhập |
| GPS gần đúng | “Xác nhận khu vực” | “Sửa địa điểm” | Đọc rõ “vị trí gần đúng” |
| Notifications denied | “Xem lịch trong app” | “Cài đặt thông báo” | Không đánh dấu reminder đã gửi |
| Không có camera hardware | “Nhập mô tả” | “Chọn ảnh có sẵn” | Không đổ lỗi cho user từ chối |
| OS service unavailable | “Tiếp tục không có dữ liệu này” | “Thử lại” theo ngữ cảnh | Báo lỗi thực, không nói thiếu quyền sai |

### 20.3. Accessibility thực dụng

- **TalkBack/VoiceOver:** nút “Bỏ qua ảnh” phải có label, không chỉ biểu tượng mũi tên hoặc màu xám. Nếu hiện lỗi sau permission prompt, thông báo cần được đọc một cách hợp lý.
- **Phông lớn/Dynamic Type:** phần giải thích và hai lựa chọn phải nhìn thấy hoặc cuộn được; không che nút Lưu ở landscape.
- **Điều khiển một tay:** nút Lưu và phương án nhập tay có vùng chạm phù hợp, không đặt fallback ở góc khó chạm hơn để ép Allow.
- **Keyboard/switch access:** focus quay lại trường form, có thể dùng bàn phím để hoàn thành luồng không quyền.
- **Không phụ thuộc màu:** dùng chữ như “Đã lưu trên thiết bị”, “Chưa có vị trí”, “Chờ đồng bộ”, không chỉ icon đỏ/xanh.
- **Ngôn ngữ nhất quán:** không dùng “Từ chối camera” khi lý do thật là **không có camera** hoặc **camera bị bận**.

## 21. Bảo mật và tối thiểu hóa dữ liệu khi không cấp quyền

### 21.1. Chỉ thu thập đúng dữ liệu cần cho tính năng user chọn

| Dữ liệu | Khi nào thu thập | Không được làm mặc định |
|---|---|---|
| Ảnh camera | User chủ động chụp/đồng ý lưu một ảnh | Bật preview/capture khi vào màn hình |
| Ảnh thư viện | User chọn item qua Photo Picker/Files picker | Duyệt toàn bộ thư viện khi chỉ cần một ảnh |
| Tọa độ | User chọn lấy vị trí và xác nhận gắn vào báo cáo | Poll location liên tục, gửi tọa độ tự động |
| Nội dung microphone | User bắt đầu ghi âm một memo | Ghi âm nền không có hành động rõ |
| Notification metadata | User bật reminder theo policy | Đưa nội dung ghi chú nhạy cảm lên lock screen mặc định |
| Contact/device IDs | Chỉ khi một chức năng được đặc tả yêu cầu và có quyền/phạm vi hợp lệ | Lấy để “bù” việc user từ chối vị trí |

### 21.2. Quyền được cấp không có nghĩa phải sử dụng

Ví dụ camera permission vẫn granted sau lần người dùng chụp ảnh hôm trước. Khi A mở một ghi chú mới và chỉ nhập text, app **không cần mở camera**. Tương tự, quyền vị trí “Always” có thể tồn tại vì một tính năng khác của ứng dụng; không nên tự dùng cho mọi note.

**Thiết kế privacy-by-default:** không khởi tạo camera session/location tracking/recorder nếu feature đang không hoạt động; không tải ảnh từ picker vào app nếu user đã hủy; không tự gắn GPS vào metadata ảnh/báo cáo nếu user không chọn mục đích đó.

### 21.3. EXIF và metadata là dữ liệu cá nhân tiềm ẩn

Ảnh có thể chứa EXIF GPS, thời điểm, model thiết bị hoặc nội dung hình ảnh nhạy cảm. Nếu người dùng **từ chối tính năng định vị**, nhưng chọn ảnh có EXIF location, đừng âm thầm đọc EXIF và tự gắn tọa độ vào báo cáo như một cách vòng qua lựa chọn. Cần xác định policy:

- Có giữ nguyên file/metadata để bảo toàn bản gốc do user chọn không?
- Có cần loại metadata trước khi upload/share không?
- Nếu thay đổi metadata, có làm ảnh mất giá trị chứng cứ/nghiệp vụ không?
- User có được biết ảnh có thể chứa thông tin vị trí hoặc metadata không?

Không có một câu trả lời áp dụng cho mọi ứng dụng. Nhưng **không được biến từ chối GPS thành thu vị trí qua đường khác không được mô tả**. Nếu ảnh được dùng làm chứng cứ hiện trường, cần chính sách bảo toàn chứng cứ và disclosure riêng.

### 21.4. Lưu trữ file sau khi dùng picker

System picker cung cấp quyền với item người dùng chọn; nó không cam kết mãi mãi là bản sao bền vững của app. Khi user nhấn **Lưu ghi chú có ảnh**:

1. Kiểm tra URI/URL có thể đọc được theo contract.
2. Stream hoặc import vào **app-private staging**, giới hạn size, validate định dạng và lỗi.
3. Chuyển sang persistent file store nếu app đã cam kết giữ ảnh offline; ghi attachment manifest + local outbox.
4. Không coi path từ provider là trusted local path, không giữ raw tên file làm ID.
5. Nếu import thất bại, **vẫn cho lưu ghi chú văn bản** khi dữ liệu cốt lõi hợp lệ; UI nêu rõ ảnh chưa được đính kèm.
6. Khi account logout/xóa dữ liệu, dọn đúng file có owner; không xóa file nguồn của user ngoài sandbox.

Quyền Photos/camera và quyền đọc file đã sao chép **khác nhau**. Thu hồi quyền Photos không tự bảo đảm OS xóa bản sao trong app-private storage; nếu người dùng muốn xóa dữ liệu đã lưu, app cần hành động xóa theo retention/account policy.

### 21.5. Crash reports, log và analytics

Không log:

- URL ảnh có chữ ký, raw content URI mang thông tin nhạy cảm.
- Kinh độ/vĩ độ chính xác, địa chỉ nhà hoặc ảnh nhận dạng.
- Kết quả microphone/nhật ký văn bản riêng tư.
- Access token, refresh token, cookie.
- Screenshot màn hình xin quyền chứa nội dung người dùng.

Có thể đo số liệu **tổng hợp an toàn**, ví dụ tỷ lệ hành động camera thất bại do denied so với hardware missing nếu đã xem xét privacy/analytics consent, nhưng không lưu danh tính cá nhân hoặc suy ra vị trí từ các bản ghi nhạy cảm.

### 21.6. Chính sách phát hành và SDK của bên thứ ba

Một SDK quảng cáo, phân tích hay nhận dạng ảnh có thể sử dụng các API nhạy cảm **khác với dự định của team**. Khi phát hành:

- Rà quyền thực tế ở **manifest merge** trên Android và khai báo entitlement/Info.plist trên iOS.
- Kiểm tra quyền do thư viện bên thứ ba yêu cầu và loại những quyền không cần.
- So mô tả dữ liệu với chính sách công khai và thông tin khai báo cửa hàng ứng dụng theo yêu cầu hiện hành.
- Kiểm tra nền tảng/targetSdk/deployment target và các quy tắc quyền có thể thay đổi; không dựa vào một bài mẫu cố định làm danh mục pháp lý.
- Với mỗi quyền, có owner kỹ thuật và một test **denied path** trước release.

## 22. Quyền tùy chọn và permission-dependent workflows

### 22.1. Đừng khóa toàn bộ form bằng một `permissionGranted`

Sơ đồ sai:

```text
if (!camera || !location || !notifications) {
    showBlockingDialog("Cho phép để tiếp tục")
    return
}
renderNoteEditor()
```

Sơ đồ đúng:

```text
renderNoteEditor()  // title, body, save ALWAYS available
renderOptionalCameraAction(permissionAware = true)
renderOptionalLocationAction(permissionAware = true)
renderOptionalReminderAction(permissionAware = true)

onSave:
    if (coreFieldsValid) saveLocal()

onCapture:
    permissionGate + camera availability + fallback

onUseGPS:
    permissionGate + location service + manual entry fallback
```

Trong sản phẩm thật, vẫn có các điều kiện khác ảnh hưởng khả năng lưu như **đã đăng nhập/đúng account, hết dung lượng, DB lỗi, dữ liệu bắt buộc không hợp lệ**. Đừng đổ những lỗi đó cho việc user không cấp camera.

### 22.2. Camera denied nhưng user vẫn cần ảnh bắt buộc theo một workflow

Nếu một nghiệp vụ cụ thể **bắt buộc có bằng chứng ảnh** trước khi hoàn tất (ví dụ bước “Gửi hồ sơ nghiệm thu”), cần **phân tách**:

- **Lưu bản nháp:** vẫn cho người dùng lưu nội dung và chờ bổ sung ảnh.
- **Hoàn tất/Submit:** nếu yêu cầu nghiệp vụ cần ảnh, app báo rõ “Cần đính kèm ảnh để gửi”, cung cấp Photo Picker hoặc cách bổ sung được phép.
- **Camera permission:** không nhất thiết bắt buộc nếu ảnh có thể chọn qua picker; nếu workflow bắt buộc chụp thời gian thực, giải thích giới hạn thật và không hứa hoàn tất khi không có camera.

Đó không phải “ép permission tùy chọn”: đó là kiểm tra **dữ liệu nghiệp vụ cần có** ở một hành động cụ thể. Tuy nhiên điều kiện phải minh bạch và có đường tiếp tục hợp lý (lưu nháp, liên hệ hỗ trợ, thao tác khi có thiết bị phù hợp).

### 22.3. Một workflow có thể thoái hóa từng phần

| Workflow | Có full permission | Denied/limited | Điều không đổi |
|---|---|---|---|
| Ghi nhật ký | Ghi + ảnh + GPS nếu user chọn | Ghi text; thêm ảnh qua picker; nhập địa chỉ | Local save và sync contract |
| Quét mã | Quét camera | Nhập mã/scan file được chọn nếu được hỗ trợ | Validate mã nghiệp vụ |
| Nhắc việc | Notification OS | Danh sách in-app | Due date lưu bền vững |
| Ghi âm | Ghi âm theo consent | Gõ note | Văn bản vẫn lưu |
| Thêm ảnh | Tùy chọn camera & Photos | User chọn item riêng/skip | Không có file giả, không mất text |

## 23. Hướng xử lý lỗi: đừng gọi mọi thứ là “permission denied”

| Triệu chứng | Chẩn đoán nên làm | UX/khắc phục |
|---|---|---|
| Camera không mở | Kiểm tra authorization, hardware, camera-in-use, lifecycle | Fallback gõ/chọn ảnh, báo lỗi thật |
| Android `SecurityException` | Permission bị thu hồi, URI grant sai hoặc API đòi quyền khác | Không retry lặp; recheck và đường thay thế |
| Không đọc được `content://` | Provider/cloud mất quyền, bị move, I/O fail | Cho chọn lại; giữ draft |
| User đóng Photo Picker | Hủy thao tác chọn | Quay lại form, **không** coi là denied |
| Photos limited chỉ có vài ảnh | App dùng PhotoKit thay vì system picker, scope bị giới hạn | Tôn trọng selected assets, cho user quản lý scope |
| GPS null | Services OFF, timeout, accuracy, permission? | Nhập tay; không điền (0,0) |
| iOS Location restricted | MDM/OS policy | Không hứa Settings sẽ sửa được, dùng manual |
| Android approximate | Chỉ có coarse/approximate | Hiển thị “gần đúng”, cho user sửa |
| Notification không xuất hiện | Permission, channel, Focus, OS scheduling, app state | In-app reminder và trạng thái trung thực |
| User quay lại từ Settings | Permission có thể đã thay hoặc giữ nguyên | Query lại; không tự khởi động capture |
| Permission bị reset khi app lâu không dùng | App lưu Boolean granted cũ | Recheck trước use, fallback |
| Bật quyền khi đã logout | Callback gắn note/account cũ | Drop stale intent, không gắn vào tài khoản mới |
| Ghi chú không sync | Network/outbox/auth/backend? | Điều tra sync state, **không** đổ tại camera denied |
| Upload ảnh thất bại | File storage, URI grant, network, server validation | Giữ note văn bản/pending file, không đánh dấu ảnh đã upload |
| Form mất chữ sau OS dialog | State chỉ nằm trong composable/View controller tạm | Saveable/persistent draft, ViewModel/store rõ owner |
| App hiện permission dialog mỗi lần mở | Request ở app launch/recomposition | Di chuyển request vào action click |
| Quyền đã granted nhưng user không muốn gắn GPS | App tự gắn vị trí vì có quyền | Tách OS permission khỏi product choice |
| VoiceOver không đọc nút bỏ qua | Fallback chỉ có icon/màu | Label, focus, dynamic type và voice feedback |
| App không có camera | Hardware capability unavailable | Không đổ lỗi user; dùng text/picker |

### 23.1. Quy trình debug

1. Ghi lại **OS, API level/targetSdk hoặc iOS/deployment target**, model, build, đường thao tác và trạng thái từ Settings.
2. Xác nhận user bấm **feature action nào**, không chỉ “mở app”.
3. Kiểm tra permission **hiện tại** và availability của service/hardware, đừng tin cached Boolean.
4. Xem callback có đến sau đổi màn hình, xoay máy, app background hay account switch không.
5. Đối chiếu permission adapter với repository SaveNote; chứng minh core save không phụ thuộc feature optional.
6. Quan sát lỗi thật: `SecurityException`, `URLError`, CoreLocation error, file I/O, storage full, channel disabled.
7. Kiểm tra fallback được nhìn thấy/đọc bằng screen reader và không làm mất draft.
8. Chuyển lỗi thành test lặp được, có expected/actual, không log token/PII.

### 23.2. Review quyền khi nâng phiên bản SDK/OS

Khi target SDK hoặc iOS version thay đổi, permission behavior có thể thay cả khi code UI giữ nguyên. Trước phát hành nên thử lại: lần cài mới, user từng denied, nâng cấp app giữ dữ liệu, permission auto-reset/limited/one-time khi áp dụng, tắt service toàn máy, app bị background/khởi động lại, đường manual fallback và không có hardware. Chỉ đánh dấu PASS với những môi trường thật sự đã chạy.

## 24. Chiến lược kiểm thử: cả đường được cấp và bị từ chối

Không thể kiểm chứng một feature “tùy chọn” chỉ bằng happy path khi tester luôn bấm Allow. Mỗi quyền cần ít nhất:

- **Chưa yêu cầu:** màn hình cốt lõi không tự bật OS dialog.
- **Granted:** tính năng thực hiện đúng hành động user vừa chọn và dừng khi hoàn tất.
- **Denied:** ứng dụng hoạt động tiếp, fallback hiển thị và dữ liệu form còn nguyên.
- **Denied rồi thử lại:** không tạo vòng lặp prompt hoặc màn hình bị kẹt.
- **Changed in Settings/revoked:** app recheck trạng thái khi quay lại và xử lý khi API không còn quyền.
- **Service/hardware unavailable:** thông báo đúng lý do, không đổ lỗi cho user.
- **Process death/background:** pending draft/file và intent được lưu ở phạm vi thích hợp; không tự chụp/định vị sau callback muộn.

### 24.1. Tầng unit, integration, device

| Tầng | Chứng minh được | Không thể suy ra |
|---|---|---|
| Unit | Capability state mapper, fallback router, validation SaveNote độc lập | OS dialog có hiện hay không |
| Repository integration | Local note + pending outbox commit khi không có ảnh/vị trí | Camera/Photo Picker hoạt động trên thiết bị thật |
| Android UI/instrumentation | Runtime permission result, hướng dẫn fallback, navigation, Settings return ở môi trường test | Mọi OEM/OS/one-time behavior |
| iOS UI/device | PhotosPicker, AVFoundation, CoreLocation, notification behavior trên simulator/thiết bị | Background và device policy đều giống simulator |
| Security/privacy review | Không thu thập khi không được phép, không log dữ liệu nhạy cảm | Mọi bản sao ở hệ thống ngoài app đã được xóa |
| Backend/API | Optional fields/null được xử lý, ghi chú vẫn sync khi thiếu ảnh/GPS | Thiết bị có permission thật |

### 24.2. Quản lý trạng thái trước mỗi test

Một test case **“chưa từng yêu cầu”** khác với **“đã từ chối một lần”**. Kết quả sẽ không lặp được nếu người kiểm thử không reset/grant/revoke đúng điều kiện hoặc không ghi trạng thái Settings. Công cụ simulator/emulator có thể reset permission trong môi trường thử, nhưng phải ghi rõ thao tác reset đó có thể xóa app data; **không reset dữ liệu thật của người dùng** để test quyền.

Nếu trình giả lập không tái hiện được Photos limited, restricted do MDM, một-time grant, Focus hoặc behavior camera hardware, đánh dấu ca là `BLOCKED`/chưa đủ evidence thay vì giả định PASS.

## 25. Ma trận kiểm thử quyền tùy chọn và trải nghiệm fallback

Đây là **danh sách kịch bản đề xuất, chưa được thực thi**. Quy ước `PASS` nếu đã chạy và có bằng chứng, `FAIL` nếu kết quả thực sai, `BLOCKED` nếu thiếu thiết bị/điều kiện, `N/A` nếu feature không thuộc build và lý do được ghi rõ.

| Mã | Điều kiện / thao tác | Kết quả mong đợi | Loại kiểm chứng |
|---|---|---|---|
| **PPR-01** | Cài mới, mở form Nhật ký, chưa bấm tính năng phụ | Không bật prompt camera/location/notifications | Android/iOS UI |
| **PPR-02** | Nhập title/body rồi lưu khi tất cả quyền optional denied | Local save thành công, trạng thái pending sync | Repo/E2E |
| **PPR-03** | Không có ảnh, địa điểm và nhắc việc | Local record dùng empty/null hợp lệ, không ghi dữ liệu giả | DB/API |
| **PPR-04** | Android bấm Chụp ảnh khi camera chưa được hỏi | Giải thích đúng action và OS request khi hợp lệ | Android UI |
| **PPR-05** | Android cấp CAMERA và vẫn ở màn hình đúng | Có thể mở camera có kiểm tra hardware/lifecycle | Android device |
| **PPR-06** | Android từ chối CAMERA một lần | Ghi chú vẫn chỉnh sửa; fallback rõ và không mất text | Android UI |
| **PPR-07** | Android từ chối CAMERA nhiều lần | Không lặp dialog vô hạn/khóa form | Android UI |
| **PPR-08** | `shouldShowRequestPermissionRationale=false` ở lần đầu | App không khẳng định user đã chọn “Never ask again” | Android unit/device |
| **PPR-09** | Android permission không còn request được qua OS prompt | UI cung cấp fallback/Settings tự nguyện | Android device |
| **PPR-10** | Android có quyền nhưng camera đang bận | Báo lỗi camera hardware/runtime, không coi là denied | Android device |
| **PPR-11** | Thiết bị không có camera | Form và chức năng không camera vẫn hoạt động | Device capability |
| **PPR-12** | Android Photo Picker chọn một ảnh | Có thể import item user chọn mà không xin đọc toàn thư viện | Android picker |
| **PPR-13** | Android đóng Photo Picker không chọn ảnh | Không đổi draft, không tự xin quyền ảnh rộng | Android picker |
| **PPR-14** | Android `content://` bị thu hồi trước import | Xử lý I/O/permission lỗi; giữ text, cho chọn lại | Android storage |
| **PPR-15** | Photo Picker trả provider URI không có path local | Dùng ContentResolver stream, không `File(uri.path!!)` | Android storage |
| **PPR-16** | Ảnh chọn vượt limit sản phẩm | Thông báo ảnh không hợp lệ, vẫn cho lưu text | File integration |
| **PPR-17** | Android có quyền coarse, không fine | Điền gợi ý gần đúng nếu phù hợp, cho sửa tay | Android location |
| **PPR-18** | Android từ chối ACCESS_COARSE_LOCATION | Nhập địa điểm bằng tay, không khóa Save | Android UI |
| **PPR-19** | Android location services toàn máy OFF | Không báo sai “Bạn đã từ chối”; nhập tay | Android device |
| **PPR-20** | Location granted nhưng không có fix/timeout | Không tự điền (0,0); hiển thị fallback | Location integration |
| **PPR-21** | App chỉ điền vị trí foreground một lần | Không request background location hoặc theo dõi liên tục | Manifest/behavior |
| **PPR-22** | Android API 33+ user từ chối POST_NOTIFICATIONS | Lịch nhắc trong app vẫn xem, task không mất | Android device |
| **PPR-23** | Android trước API 33 theo version hỗ trợ | Không request runtime POST_NOTIFICATIONS sai phiên bản | Android compatibility |
| **PPR-24** | Android notification permission granted nhưng channel tắt | UI không hứa notification chắc chắn hiển thị | Android channel |
| **PPR-25** | Android app permissions thay trong Settings | App recheck khi quay lại, không tin state cached | Android lifecycle |
| **PPR-26** | Android permission được cấp “một lần” khi OS hỗ trợ, sau đó hết hiệu lực | Không crash; fallback ở lượt dùng tiếp | Android device |
| **PPR-27** | Android permission bị auto-reset theo OS policy | App check lại và xử lý denied | Android device |
| **PPR-28** | Camera callback đến sau user rời form/đổi account | Không tự mở camera hoặc gắn ảnh vào owner khác | Race/UI |
| **PPR-29** | iOS mở form lần đầu | Không gọi camera/location/notification prompts ngay | iOS UI |
| **PPR-30** | iOS PhotosPicker chọn ảnh | Chỉ truy cập item đã chọn, không ép full library | iOS picker |
| **PPR-31** | iOS user hủy PhotosPicker | Ghi chú vẫn nguyên; không coi là denied | iOS picker |
| **PPR-32** | iOS PhotoKit có `.limited` | Hiển thị asset được cấp; không khóa app hoặc đòi full | iPhone Photos |
| **PPR-33** | iOS user giảm tập Photos được cấp sau Settings | Recheck/đọc lỗi; không crash/mượn quyền | iPhone Photos |
| **PPR-34** | iOS từ chối camera | Gõ text/chọn ảnh còn dùng được | iOS device |
| **PPR-35** | iOS camera ở trạng thái `.restricted` | Fallback, không hứa Settings sửa được | iOS device/MDM |
| **PPR-36** | iOS không có camera/camera không khả dụng | Báo đúng lỗi, không gọi đó là denied | iOS hardware |
| **PPR-37** | iOS từ chối When In Use location | Manual location và save hoạt động | CoreLocation |
| **PPR-38** | iOS location reduced accuracy | UI nêu gần đúng, cho xác nhận/chỉnh sửa | CoreLocation |
| **PPR-39** | iOS location services toàn thiết bị tắt | Không tự tạo tọa độ, manual fallback | iPhone device |
| **PPR-40** | iOS location bị restricted | Không lặp request; form vẫn hoạt động | iOS policy |
| **PPR-41** | iOS location callback đến muộn sau rời màn hình | Không tự chèn GPS vào ghi chú không còn active | Race/UI |
| **PPR-42** | iOS user từ chối notifications | In-app reminders còn, không báo “đã gửi notification” | UserNotifications |
| **PPR-43** | iOS notifications provisional/Focus theo OS | Không đồng nhất “authorized” với hiển thị đúng giờ | iPhone device |
| **PPR-44** | User không dùng tính năng ghi âm | Không request mic; core form vẫn hoạt động | Android/iOS |
| **PPR-45** | User từ chối mic khi chọn ghi âm | Gõ văn bản được, recorder không chạy | Android/iOS |
| **PPR-46** | User đổi từ camera capture sang Photo Picker | Không xin quyền camera lần nữa, không mất draft | UI |
| **PPR-47** | User đổi từ GPS sang nhập tay | Không gửi tọa độ chưa xác nhận, lưu text location đúng | Privacy/UI |
| **PPR-48** | User từ chối mọi quyền nhưng có mạng | Note text vẫn lên backend theo auth/outbox | E2E networking |
| **PPR-49** | User từ chối mọi quyền và offline | Note lưu local, đồng bộ khi mạng trở lại | Offline E2E |
| **PPR-50** | OS dialog gián đoạn form, app process chết sau khi local draft lưu | Draft/owner còn khi mở lại, không tự xin quyền | Recovery |
| **PPR-51** | Người dùng bật camera qua Settings rồi quay lại | Kiểm tra permission hiện hành; chỉ chụp sau intent hợp lệ | Lifecycle |
| **PPR-52** | Một tài khoản khác login khi callback cũ đang chờ | Không gắn file/GPS của A vào B | Security/race |
| **PPR-53** | Ảnh có EXIF GPS, user từ chối tự gắn vị trí | Không tự lách lựa chọn qua EXIF để điền GPS | Privacy |
| **PPR-54** | Manifest/Info.plist/SDK có quyền không dùng | Phát hiện và loại quyền vượt nhu cầu theo release review | Security config |
| **PPR-55** | Dữ liệu ghi chú hiển thị ở font lớn/VoiceOver/TalkBack | Nút fallback có label, focus, không bị ẩn | Accessibility |
| **PPR-56** | Notification user tắt nhưng task đến hạn | In-app list vẫn hiện đúng hạn/quá hạn | Domain/UI |
| **PPR-57** | Xóa attachment tùy chọn do user chọn | Chỉ dọn file thuộc app đúng owner/retention | Storage/privacy |
| **PPR-58** | Logout A có pending note không ảnh/GPS | Dọn theo account policy, không ảnh hưởng B | Session isolation |
| **PPR-59** | API trả lỗi auth/DB khi Save, camera permission denied | Thông báo nguyên nhân đúng; không trộn auth/DB với permission | Error handling |
| **PPR-60** | Báo cáo kiểm thử chứa log nhạy cảm | Không có token, raw GPS, tên khách hàng hay ảnh riêng tư | Privacy audit |

### 25.1. Những ca nên chạy trước

Cho mục tiêu “không cấp quyền vẫn dùng được”, ưu tiên `PPR-01/02/03`, `PPR-06/07`, `PPR-12/13`, `PPR-18/19`, `PPR-22`, `PPR-29/30/31/32`, `PPR-34/37/38/42`, `PPR-48/49`, `PPR-51/52` và `PPR-55/59`. Chúng kiểm tra trực tiếp **khả năng lưu core**, không ép quyền, giữ dữ liệu và privacy.

Các ca restricted/MDM, one-time permission, auto-reset, Focus hoặc không có camera có thể cần máy thật/cấu hình lab. Nếu không có điều kiện, ghi `BLOCKED` thay vì tuyên bố đã kiểm chứng trên hệ điều hành thực.

### 25.2. Mẫu biên bản kiểm thử

```text
Case: PPR-02
App/build/variant: [giá trị thực]
Nền tảng: Android API [...] / iOS [...]
Thiết bị: [model/simulator]
Tài khoản test: opaque-A
Ghi chú fixture: CV-042
Permissions:
  CAMERA = denied
  LOCATION = denied
  NOTIFICATIONS = denied
  PHOTOS = không yêu cầu full access
Network: OFFLINE

Steps:
  1. Mở màn hình Nhật ký; không bấm camera/GPS/notification.
  2. Nhập title và body của fixture.
  3. Nhấn "Lưu trên thiết bị".
  4. Đóng/mở lại app (nếu được phép trong test).
  5. Đọc trạng thái local note và pending operation.
Expected:
  - Không có OS permission prompt khi mở form.
  - Local note tồn tại, không có GPS/ảnh giả.
  - Local save thành công, pending sync (chưa server ACK).
  - Form có nút camera/location tùy chọn và fallback.
Actual: [điền kết quả quan sát]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [sanitized UI screenshot, DB state, device permission state]
```

### 25.3. Test không được nhầm “fallback đã render” với “fallback thực sự dùng được”

Một ảnh chụp màn hình có nút “Nhập tay” **chưa đủ**: test phải **bấm nút**, nhập địa điểm, lưu ghi chú, đọc lại dữ liệu và xác minh server chấp nhận nullable/photo-less fields theo contract. Tương tự, “Chỉ xem nhắc việc trong app” phải dẫn đến màn hình lịch có task đúng, chứ không chỉ đóng dialog.

## 26. Bài thực hành: hoàn thành Nhật ký khi không cấp quyền

### 26.1. Đề bài

Nhóm phát triển hai ứng dụng native Android/iOS nhận yêu cầu: một nhân viên không muốn cấp quyền camera, vị trí và thông báo **vẫn phải lưu được ghi chú công việc bằng chữ khi offline**.

**Dữ liệu giả cho một ca duy nhất:**

- Tài khoản đăng nhập hợp lệ có `accountScope="test-A"`.
- Ghi chú `noteId="CV-042"`, title **“Kiểm tra bộ điều khiển”**.
- Nội dung: **“Đã kiểm tra kết nối nguồn, còn cần thử thêm cảm biến.”**
- Trạng thái công việc: `pending`.
- App vừa cài mới, chưa cần camera, GPS hay notifications để mở form.
- Khi người dùng chọn hành động, OS có thể trả **denied** cho camera, location và notifications.
- Người dùng nhập địa điểm thủ công **“Khu A, nhà xưởng số 2”**, không tự động lấy tọa độ.
- Một reminder nội bộ có ngày giả định **2027-01-12 09:00 UTC**; nếu OS notification bị từ chối, mục này chỉ nằm trong lịch app.
- Mạng ban đầu **offline**; local store còn hoạt động, server chỉ được coi đã nhận sau ACK hợp lệ.
- Ảnh là **tùy chọn**: danh sách `attachmentIds=[]` là hợp lệ. Không dùng ảnh thật của khách hàng trong test.

### 26.2. Nhiệm vụ

1. Lập bảng **cốt lõi** và **tăng cường** cho form: tiêu đề, body, Save, camera, Photo Picker, GPS, notifications, microphone (nếu build có).
2. Trên Android, cấu hình manifest **chỉ** các permission phù hợp với feature. Dùng `ActivityResultContracts.RequestPermission` cho camera khi bấm Chụp; dùng Photo Picker để chọn ảnh có sẵn.
3. Trên iOS, khai báo purpose string đúng các API thực sự dùng; dùng PhotosPicker cho chọn ảnh, AVFoundation cho camera, CoreLocation When In Use cho vị trí.
4. Tạo màn hình form có **Tiếp tục không có ảnh**, **Nhập địa điểm thủ công** và **Xem nhắc việc trong ứng dụng**. Không được khóa nút Save khi thiếu quyền optional.
5. Tạo `SaveNoteUseCase` hoặc tương đương chỉ validate các trường cốt lõi; commit local note + pending sync operation trong transaction.
6. Dùng trạng thái OS thật để quyết định feature availability tại điểm sử dụng; không dựa vào một Boolean cached trong UI.
7. Khi người dùng chọn “Chụp ảnh” và OS denied, giữ nguyên form, thông báo ngắn và cho user chọn Photo Picker hoặc tiếp tục không ảnh.
8. Khi người dùng chọn “Dùng vị trí” và OS denied, cho nhập **“Khu A, nhà xưởng số 2”**, không tạo tọa độ giả, không đọc EXIF để điền GPS ngầm.
9. Khi notifications denied, lưu reminder và cho thấy nó trên màn **Sắp tới**; không nói đã gửi thông báo hệ thống.
10. Đóng và mở lại app khi vẫn offline; chứng minh title/body/manual location và reminder còn theo local store, không có camera/GPS permission request bất ngờ.
11. Bật mạng và đồng bộ ghi chú **không ảnh, không GPS** lên backend test; ghi lại ACK và operation ID để chứng minh quyền optional không phải điều kiện đồng bộ.
12. Mở Settings và thử bật camera permission, quay lại app; quyền mới chỉ cho phép chụp **khi user chủ động chọn lại**, không tự chụp ngay lúc resume.
13. Mô phỏng callback OS đến sau account switch; kiểm tra không có file/địa điểm thuộc A bị gắn vào tài khoản B.
14. Chạy trên Android/iOS phù hợp và ghi actual/expected cho ít nhất `PPR-01, PPR-02, PPR-06, PPR-12, PPR-13, PPR-18, PPR-22, PPR-29, PPR-30, PPR-31, PPR-34, PPR-37, PPR-42, PPR-48, PPR-49, PPR-51, PPR-52, PPR-55`.
15. Kiểm tra privacy: không lưu token, ảnh, tọa độ/địa chỉ thật hoặc dữ liệu riêng tư trong log; bài dùng fixture tổng hợp.

### 26.3. Kết quả mong đợi

| Thời điểm | Quyền optional | UI/DB đúng |
|---|---|---|
| Vừa mở form | Chưa hỏi | Không có OS prompt; title/body nhập được |
| Bấm Chụp, bị từ chối | CAMERA denied | Form giữ nguyên; fallback dùng được |
| Thử thêm ảnh qua picker rồi bấm hủy | Không cần quyền thư viện toàn diện | Không có attachment, không gọi đó là denied |
| Bấm GPS, bị từ chối | Location denied | Trường manual location dùng được |
| Bật notifications, bị từ chối | Notifications denied | Reminder còn trong lịch app |
| Nhấn Save offline | Cả ba denied | Local record còn, trạng thái pending sync |
| Khởi động lại | Permission không cần thay | Ghi chú và reminder vẫn còn theo store |
| Online lại và được ACK | Permission vẫn denied | Ghi chú text được server ghi nhận đúng |
| Từ Settings cấp camera lại | CAMERA granted | Chỉ mở camera khi có intent mới hợp lệ |

### 26.4. Bản ghi hợp lệ khi không có ảnh/GPS

```json
{
  "accountScope": "test-A",
  "noteId": "CV-042",
  "title": "Kiểm tra bộ điều khiển",
  "body": "Đã kiểm tra kết nối nguồn, còn cần thử thêm cảm biến.",
  "status": "pending",
  "attachmentIds": [],
  "manualLocationText": "Khu A, nhà xưởng số 2",
  "latitude": null,
  "longitude": null,
  "reminder": {
    "dueAt": "2027-01-12T09:00:00Z",
    "inAppOnly": true
  },
  "syncState": "PENDING_SYNC"
}
```

Đây là **dữ liệu minh họa ở thời điểm trước backend ACK**. Sau khi server xác nhận đúng operation, trạng thái local có thể chuyển sang `SYNCED`. Nếu người dùng chọn không lưu manual location, trường này có thể là null theo hợp đồng. Không đồng nhất `latitude=null` với user denied: có thể do họ **không cần** vị trí.

### 26.5. Tự đối chiếu quyết định thiết kế

| Câu hỏi | Đáp án đúng trong bối cảnh bài |
|---|---|
| Có phải cấp camera để lưu title/body? | **Không** |
| Có bắt buộc đọc toàn bộ Photos để chọn một ảnh? | **Không**; ưu tiên picker khi đáp ứng mục đích |
| Có cần GPS để nhập tên địa điểm thủ công? | **Không** |
| Không có notifications thì reminder có mất? | **Không**; có lịch trong app |
| Có được tự gắn (0,0) khi GPS denied? | **Không**; phải dùng null/manual value |
| Camera granted ở Settings có tự tạo quyền chụp ngay? | **Không**; user action hiện tại mới khởi tạo feature |
| Local Save thành công có nghĩa server synced? | **Không** |
| Permission denied có đồng nghĩa user không thể xem dữ liệu đã lưu? | **Không**, trừ tài nguyên cụ thể có restriction hợp lệ |
| Permission granted có nghĩa được thu thập vị trí cho mọi mục đích? | **Không** |
| Camera/Photos callback đến sau logout có được gắn dữ liệu vào B? | **Không** |

## 27. Quy trình triển khai và review trước phát hành

**Bước 1 — Định nghĩa nhiệm vụ cốt lõi.** Liệt kê các thao tác app phải làm được khi không có permission optional. Với Nhật ký: nhập chữ, checklist, lưu local, xem và đồng bộ theo quyền account/network.

**Bước 2 — Lập permission inventory.** Với mỗi quyền, ghi API thực sự cần, mục đích, feature owner, thời điểm request, phạm vi dữ liệu, đường fallback, phần cứng/services phụ thuộc và policy lưu trữ.

**Bước 3 — Chọn API ít quyền hơn.** Photo Picker/Files picker thay broad storage access khi có thể; coarse location thay fine nếu đủ; when-in-use thay background khi chỉ điền trường một lần.

**Bước 4 — Thiết kế luồng denied trước khi code granted.** Wireframe các nút nhập tay, bỏ qua và giữ bản nháp; kiểm tra accessibility.

**Bước 5 — Viết adapter theo OS.** Android Activity Result/AndroidX/ContextCompat; iOS PhotosPicker/AVFoundation/CoreLocation/UserNotifications. Capability mapping phải xử lý denied/restricted/limited/unavailable.

**Bước 6 — Tách domain save.** Validate dữ liệu cốt lõi độc lập với feature optional, local note + outbox commit trong transaction.

**Bước 7 — Kiểm soát lifecycle và session.** Recheck khi sử dụng, không tự bắt đầu capture sau Settings, hủy stale intent, không ghi sang owner khác.

**Bước 8 — Tối thiểu hóa thu thập.** Chỉ lưu ảnh/địa điểm/ghi âm khi user đã chọn và purpose cho phép; quản lý EXIF, temp files, metadata, analytics và retention.

**Bước 9 — Test cả hai hướng.** Granted path, denied path, limited/restricted, no hardware, service off, Settings return, process death, multi-account, offline/sync.

**Bước 10 — Kiểm tra release.** Manifest merge, Info.plist, entitlement, usage descriptions, SDK third-party, chính sách bảo mật/app-store declarations và regression tests theo OS mục tiêu.

### 27.1. Review checklist theo chủ sở hữu

| Vùng | Owner đề xuất | Điều kiện đạt |
|---|---|---|
| Core note editor | Mobile feature team | Không phụ thuộc camera/GPS/notification |
| Android permissions | Android SDK owner | API đúng, request theo action, denied fallback |
| iOS permissions | iOS SDK owner | Purpose strings, limited/restricted, no prompt at launch |
| Ảnh/file | Storage owner | Picker item import an toàn, file lifecycle theo account |
| GPS | Location owner | One-shot when-in-use, manual location, timeout |
| Reminder | Notifications owner | In-app fallback, không hứa OS delivery |
| Data privacy | Security/privacy owner | Consent/purpose/retention/external SDK được review |
| Offline sync | Repository/backend | Optional permission không chặn outbox/ACK |
| UX/accessibility | Design/QA | Skip/manual path rõ, TalkBack/VoiceOver/font scale |
| Test/release | QA/release owner | Evidence thật, manifest/plist/version phù hợp |

## 28. Câu hỏi tự kiểm tra

1. Vì sao ứng dụng Nhật ký không nên xin camera/GPS/notifications ngay màn hình khởi động?
2. Khác biệt giữa permission OS, lựa chọn dùng vị trí trong một ghi chú và mục đích xử lý dữ liệu của sản phẩm là gì?
3. Những tính năng nào trong ví dụ phải chạy được khi cả ba permission optional bị denied?
4. Vì sao Android Photo Picker thường tốt hơn quyền đọc toàn thư viện khi chỉ đính kèm một ảnh?
5. Nếu người dùng đóng Photo Picker không chọn ảnh, có được ghi nhận là từ chối permission không?
6. Vì sao `content://` không thể tự dùng như filesystem path?
7. `shouldShowRequestPermissionRationale=false` có chứng minh người dùng đã chọn “Never ask again” không?
8. Vì sao camera đã granted trước đó vẫn cần xử lý lỗi khi khởi tạo CameraX/AVFoundation?
9. Android cấp vị trí approximate nhưng app cần gợi ý địa điểm: nên xử lý thế nào?
10. Vì sao không dùng giá trị tọa độ (0,0) để thay cho vị trí không xác định?
11. iOS PhotoKit limited access khác PhotosPicker chọn một ảnh như thế nào?
12. Khi iOS camera ở trạng thái `restricted`, vì sao UI không nên hứa user chỉ cần mở Settings là đủ?
13. Quyền vị trí When In Use khác quyền theo dõi background trong tình huống điền địa chỉ một lần ra sao?
14. Notifications bị denied có làm mất due date và lịch nhắc trong local DB không?
15. Vì sao người dùng cấp permission camera không đồng nghĩa họ cho phép app chụp ngay sau mỗi lần resume?
16. Nếu callback OS đến sau khi A logout và B login, app cần kiểm tra điều gì trước khi gắn ảnh?
17. Khi user từ chối GPS nhưng ảnh có EXIF GPS, app có nên âm thầm tự điền địa điểm từ EXIF không?
18. Vì sao local note `PENDING_SYNC` vẫn đúng ngay cả khi không có ảnh/GPS?
19. Cần bổ sung thông tin gì để khẳng định một note đã được backend ACK?
20. Với voice/audio feature tùy chọn, khi mic bị denied, đường nhập thay thế nào phù hợp?
21. Quyền camera có thể thay đổi giữa lúc kiểm tra và sử dụng không? Error path cần làm gì?
22. Một nút “Nhập tay” được vẽ ra nhưng không hoạt động có đạt graceful degradation không?
23. Để chứng minh accessibility của fallback, nên kiểm thử những yếu tố nào?
24. Khi nâng target SDK, vì sao cần chạy lại permission tests dù code form không đổi?
25. Nếu một SDK third-party tự thêm quyền không liên quan, bước review nào phải phát hiện?
26. Có thể gọi “đã xóa mọi dữ liệu vị trí” chỉ vì user thu hồi location permission không? Vì sao?

## 29. Checklist bàn giao

- [ ] Tính năng **cốt lõi** có đường hoàn thành rõ khi camera, vị trí và thông báo đều denied.
- [ ] Không xin quyền optional khi mở app hoặc khi chỉ nhập và lưu text.
- [ ] Mọi request quyền gắn với **hành động user vừa chọn**, không tự phát sinh từ recomposition/callback cũ.
- [ ] Có fallback thực sự dùng được: text, nhập địa chỉ, picker, nhắc trong app.
- [ ] Chọn API ít quyền hơn khi có thể: Photo Picker/Files picker, coarse/When In Use.
- [ ] Phân biệt denied, restricted, limited, approximate, service-off, hardware-missing và lỗi I/O.
- [ ] Không suy “Never ask again” chỉ từ `shouldShowRequestPermissionRationale=false`.
- [ ] Khi quay lại Settings, kiểm tra trạng thái hiện tại; không tự chụp/định vị.
- [ ] Camera/location/mic hoạt động theo lifecycle và đóng tài nguyên khi không còn dùng.
- [ ] Không làm mất nội dung form khi OS prompt xuất hiện/hủy.
- [ ] Local Save/Room/SwiftData/outbox và server ACK không phụ thuộc optional permissions.
- [ ] Không ghi dữ liệu giả thay missing values; tôn trọng null, manual input và decision của user.
- [ ] Không lách từ chối GPS qua EXIF, IP hoặc dữ liệu ngầm.
- [ ] Ảnh/âm thanh/file được lưu theo owner, retention và quyền truy cập đúng.
- [ ] Đã kiểm tra manifest, Info.plist, third-party SDK và yêu cầu phát hành tương ứng.
- [ ] UI hỗ trợ TalkBack/VoiceOver, font lớn, bàn phím và nút Bỏ qua rõ.
- [ ] Có ít nhất một test **denied path** cho mỗi permission optional.
- [ ] Có test Settings return, process death, permission revoke, account switch và offline.
- [ ] PASS/FAIL/BLOCKED/N/A dựa trên evidence; báo cáo không chứa token/PII.

**Kết luận:** thiết kế quyền tốt không cố thuyết phục người dùng cấp càng nhiều quyền càng tốt. Nó tạo ra **một sản phẩm vẫn hoàn thành nhiệm vụ chính khi người dùng chọn không chia sẻ camera, ảnh, vị trí, microphone hoặc thông báo**, đồng thời cho phép tăng tiện ích một cách minh bạch khi họ chủ động yêu cầu. Trên Android và iOS, hãy chọn API ít quyền, xử lý denied/limited/restricted như trạng thái bình thường, duy trì form và lưu offline, kiểm tra lại quyền tại điểm sử dụng, bảo vệ callback theo account/session và kiểm thử đường fallback trên thiết bị thật. Thành công không phải là tỷ lệ Allow cao, mà là **người dùng giữ quyền kiểm soát dữ liệu của mình mà vẫn làm được công việc cần làm**.






