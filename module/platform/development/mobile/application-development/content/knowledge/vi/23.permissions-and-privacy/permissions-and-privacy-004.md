# Xử lý từ chối, thu hồi, cấp giới hạn và thay đổi trong Settings

## Bối cảnh và mục tiêu học tập

Ứng dụng **Kiểm Kê Nhanh** dành cho nhân viên kho trên Android và iOS có những tính năng: quét mã bằng camera, đính kèm ảnh từ thư viện, ghi nhận vị trí khi lập biên bản giao nhận và gửi thông báo khi một phiếu được đồng bộ. Một nhân viên từ chối quyền camera lúc đầu, một người khác chỉ cho phép truy cập **một số ảnh**, người thứ ba cấp **vị trí gần đúng**, và một người thứ tư mở **Settings** để thu hồi quyền khi ứng dụng còn đang hoạt động.

Một ứng dụng tốt không được mặc định **“đã được cấp quyền khi cài đặt thì sẽ luôn có quyền”**. Quyền truy cập do hệ điều hành/người dùng quản lý có thể thay đổi theo thời gian, cấp độ chính xác, phạm vi dữ liệu, loại thao tác, phiên bản hệ điều hành và chính sách của thiết bị. Ứng dụng phải vừa **tôn trọng lựa chọn riêng tư**, vừa giải thích cách tiếp tục công việc bằng một lối đi phù hợp.

Bài nằm trong chương **Quyền và riêng tư**, thuộc module **MOBILE_APPLICATION_DEVELOPMENT** (thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng). Trọng tâm là **xử lý từ chối, thu hồi, cấp giới hạn và thay đổi trong Settings**; ví dụ về camera, vị trí, ảnh và thông báo chỉ phục vụ việc làm rõ các tình huống này.

Sau bài học, bạn có thể:

1. Phân biệt **quyền hệ điều hành**, **khả năng thực thi hiện tại**, **phạm vi được cấp**, **sự đồng ý xử lý dữ liệu** và **phân quyền tài khoản ở backend**.
2. Thiết kế UX xin quyền đúng thời điểm, giải thích giá trị, tôn trọng từ chối và cung cấp lối thay thế khi có thể.
3. Nhận diện trạng thái `notDetermined`, `denied`, `restricted`, `granted`, `limited`, `one-time`, `approximate/reduced accuracy` theo từng nền tảng/API; không gộp thành một boolean.
4. Xử lý an toàn khi quyền bị thu hồi trong Settings hoặc Android tự reset quyền không dùng đến; kiểm tra lại khi app foreground, trước và sau tác vụ nhạy cảm.
5. Dùng **Android Activity Result API**, `ContextCompat` và API trạng thái hệ thống; dùng **Core Location**, **Photos/PhotosPicker**, **AVFoundation** và vòng đời SwiftUI/iOS phù hợp.
6. Phân biệt **permission denied** với tắt dịch vụ vị trí, hardware không có, browser/document picker trả kết quả rỗng, session hết hạn và lỗi mạng.
7. Thiết kế fallback cho quét mã, đính ảnh, chọn vị trí và thông báo mà **không ép người dùng cấp quyền quá mức**.
8. Viết kiểm thử Android/iOS bao phủ cấp, từ chối, cấp giới hạn, thu hồi, thay Settings, process recreation, truy cập nền, accessibility và quyền riêng tư.

## 1. Quyền truy cập là một **trạng thái có thể thay đổi**, không phải bước onboarding dùng một lần

**Sai lầm thường gặp:** Khi người dùng bấm “Cho phép” ở lần đầu, app ghi `hasPermission = true` vào preferences rồi tin giá trị này mãi.

**Thiết kế đúng:** Coi **OS permission state** là nguồn thông tin có thẩm quyền về quyền hệ thống. Ứng dụng có thể lưu **đã giải thích quyền chưa** để tối ưu UX, nhưng phải kiểm tra trạng thái OS trước hành động được bảo vệ và khi quay lại foreground từ Settings.

### 1.1. Năm câu hỏi độc lập

| Câu hỏi | Ví dụ | Nguồn xác minh |
|---|---|---|
| **OS có cấp quyền không?** | App được dùng camera? | Permission APIs của Android/iOS |
| **Phạm vi được cấp là gì?** | Vị trí gần đúng hay chính xác? Chỉ vài ảnh? | API scope/accuracy của quyền cụ thể |
| **Thiết bị có khả dụng không?** | Location Services đang bật? Camera có sẵn? | Service/hardware state APIs |
| **Người dùng có đồng ý với mục đích xử lý dữ liệu không?** | Có đồng ý gắn vị trí vào phiếu này? | Sự lựa chọn trong sản phẩm, privacy policy và quy định áp dụng |
| **Tài khoản có quyền thực hiện nghiệp vụ không?** | Nhân viên có được tạo biên bản giao nhận? | Backend authentication/authorization |

Một quyền camera được OS cấp **không** đồng nghĩa nhân viên có quyền đọc mọi phiếu công ty. Tương tự, có access token hợp lệ không tự cấp quyền camera. **Permission**, **consent**, **feature availability** và **server authorization** là bốn trách nhiệm khác nhau.

### 1.2. Ba lớp điều kiện trước một hành động

```text
Người dùng bấm "Chụp ảnh bằng chứng"
    |
    +-- OS permission cho camera hợp lệ?
    |        |
    |        +-- Không: giải thích / xin quyền / fallback
    |
    +-- Camera hardware còn khả dụng?
    |        |
    |        +-- Không: báo lỗi thiết bị, không xin quyền vô hạn
    |
    +-- App có quyền đính ảnh vào phiếu hiện tại?
             |
             +-- Không: auth gate / 403 / business validation
             |
             +-- Có: bắt đầu capture với lifecycle owner
```

Nếu người dùng chọn **ảnh sẵn có** qua system Photo Picker, app có thể hoàn thành mục tiêu mà **không cần xin quyền đọc toàn bộ thư viện**. Đây là ví dụ của nguyên tắc **xin quyền tối thiểu theo khả năng cần dùng**.

### 1.3. Nguồn chân lý không phải biến cờ trong UI

```text
Không đủ:
    preferences["camera_granted"] = true
    uiState.cameraEnabled = true

Đúng về nguyên tắc:
    permissionRepository.refreshFromOS()
    -> snapshot(cameraPermission, featureCapability)
    -> UI hiển thị hành động được phép
    -> tại điểm dùng, kiểm tra và xử lý OS failure
```

Một `PermissionRepository` chỉ là abstraction do ứng dụng tạo; Android/iOS không cung cấp một API chung trả mọi quyền dưới dạng một enum giống nhau. Mapper phải **giữ được các trạng thái đặc thù từng API** thay vì giả định enum tổng quát luôn đủ.

## 2. Sơ đồ vòng đời quyền: chưa hỏi → cấp/từ chối → thay đổi

```mermaid
stateDiagram-v2
    [*] --> Unknown: Mở tính năng lần đầu
    Unknown --> NotDetermined: Đọc trạng thái OS
    Unknown --> Granted: Quyền đã có từ trước
    Unknown --> Denied: Quyền bị từ chối từ trước
    NotDetermined --> Requesting: User chọn dùng tính năng
    Requesting --> Granted: Allow
    Requesting --> Limited: Chỉ một phạm vi
    Requesting --> Denied: Don't allow
    Denied --> ExplainingFallback: Không làm phiền
    ExplainingFallback --> Settings: User tự chọn mở Settings
    Settings --> Granted: User cấp lại quyền
    Settings --> Limited: User cấp phạm vi giới hạn
    Settings --> Denied: Vẫn từ chối
    Granted --> Revoked: User/OS thay đổi trạng thái
    Limited --> Revoked: Thu hồi toàn bộ
    Revoked --> ExplainingFallback: App kiểm tra lại
```

Sơ đồ mô tả **những chuyển trạng thái điển hình**, không phải máy trạng thái chính thức của mọi Android/iOS API. Ví dụ: iOS có `restricted` do chính sách thiết bị; Android có quyền one-time, permission auto-reset; Photos và Location có phạm vi cấp riêng. Các nhánh đó sẽ được diễn giải cụ thể.

### 2.1. Đừng hỏi lại vô hạn

Nếu người dùng vừa chọn **Không cho phép**, một app tôn trọng quyền riêng tư nên:

1. Đóng hệ thống request UI nếu OS đã trả kết quả.
2. Giải thích **tính năng nào không khả dụng** thay vì khóa toàn app.
3. Cung cấp **lối thay thế** như nhập mã bằng tay hoặc chọn file bằng system picker khi được phép.
4. Chỉ cung cấp hành động **Mở cài đặt** khi thực sự cần, dùng API công khai.
5. Không chủ động mở lại dialog xin quyền ở mỗi `onResume`, `onAppear`, recompose hay màn hình xuất hiện.

Nếu user cố dùng lại tính năng sau đó, ứng dụng có thể giải thích lựa chọn hiện tại và quy trình khôi phục phù hợp. **Không mặc định** mọi quyền đều có thể được xin lại qua runtime dialog; hành vi phụ thuộc OS, trạng thái và loại quyền.

### 2.2. Không nhầm “đã từng xin” với “hiện đang bị từ chối”

Ứng dụng có thể lưu `hasExplainedCameraPermission` hoặc thống kê lần user tự bấm tính năng để tránh hiển thị rationale lặp lại. Nhưng cờ đó **không có giá trị xác nhận OS đã cấp quyền** và có thể không theo máy khi backup/restore. Đồng thời, một lần từ chối không chứng minh người dùng **không bao giờ** muốn dùng tính năng trong tương lai.

## 3. Từ chối quyền: trạng thái bình thường cần UX có chủ đích

**Denial** là lựa chọn hợp lệ. Ứng dụng cần xử lý từ chối như một nhánh sản phẩm đã được thiết kế, không như exception hiếm.

### 3.1. Mẫu UX hai giai đoạn

```text
1. User tự nhấn "Quét mã bằng camera"

2. App giải thích ngắn:
   "Quét mã bằng camera giúp nhập mã nhanh hơn.
    Nếu không cấp quyền, bạn vẫn có thể nhập mã."

3. User chọn "Tiếp tục" -> OS permission dialog

4. Nếu từ chối:
   "Chưa thể dùng camera. Bạn có thể nhập mã hàng bằng tay."
   [Nhập mã bằng tay] [Tìm hiểu quyền]
```

Đừng tạo màn giả OS dialog với nút “Đồng ý” đánh lừa người dùng. Nội dung giải thích (rationale) phải nói **tác dụng ngay lúc đó** và loại dữ liệu sẽ được truy cập, không dùng lời đe dọa “Ứng dụng sẽ không hoạt động nếu không cấp tất cả quyền” khi vẫn còn các tính năng không cần chúng.

### 3.2. Thời điểm xin quyền quan trọng hơn thời điểm cài app

| Cách xin | Vấn đề | Thay thế |
|---|---|---|
| Bắt cấp camera ngay onboarding dù user chỉ xem phiếu | Không có ngữ cảnh, giảm niềm tin | Xin khi user bấm quét/chụp |
| Xin location Always trước khi giải thích dùng gì | Vượt nhu cầu và dễ bị từ chối | Bắt đầu When In Use nếu đáp ứng, giải thích nền riêng khi thực sự cần |
| Xin toàn bộ Photo Library khi user chỉ chọn một ảnh | Dữ liệu thu thập quá mức | Photo Picker / PhotosPicker |
| Xin thông báo trước khi user bật tính năng nhắc việc | Khó thấy giá trị | Xin khi user chủ động muốn nhận nhắc |
| Xin lại mỗi lần mở màn | Gây quấy rầy | Quan sát trạng thái và cho fallback |

### 3.3. Rationale không phải cơ chế vượt quyền

Android có `shouldShowRequestPermissionRationale()` để gợi ý khi nào nên giải thích thêm trước một request. Giá trị **false không đủ** để khẳng định user đã chọn “Don't ask again” hay bị cấm vĩnh viễn: nó cũng có thể là trạng thái **chưa từng xin**, hoặc các điều kiện khác theo OS. Đừng suy kết quả pháp lý/UX từ một boolean này.

Trên iOS, sau khi quyền đã bị từ chối, app thường **không thể tự hiển thị lại cùng permission prompt lần đầu cho quyền đó**; hướng xử lý là giải thích fallback và cung cấp đường mở **Settings** khi phù hợp.

### 3.4. Từ chối một quyền không đồng nghĩa từ chối mọi tính năng

Ví dụ nhân viên kho:

| Quyền bị từ chối | Tính năng hạn chế | Lối thay thế có thể có |
|---|---|---|
| Camera | Quét mã/chụp trực tiếp | Nhập mã thủ công; chọn ảnh có sẵn bằng picker |
| Vị trí | Gắn GPS tự động | Chọn địa điểm từ danh sách/nhập địa chỉ có xác minh |
| Thông báo | Alert/push ngoài app | Inbox trong app; trạng thái cập nhật khi mở màn |
| Đọc toàn bộ thư viện | Duyệt toàn thư viện qua API trực tiếp | System Photo Picker chọn nội dung cụ thể |
| Bluetooth/Nearby | Kết nối thiết bị quét ngoại vi | Quét camera hoặc nhập tay nếu workflow cho phép |

Không tạo fallback “nhập vị trí tùy ý” nếu nghiệp vụ đòi **bằng chứng geofence được xác minh**. Khi yêu cầu bắt buộc và không có thay thế hợp lệ, UI phải **giải thích rõ ràng thao tác không thể hoàn thành** thay vì bịa dữ liệu.

## 4. Cấp giới hạn không phải cấp đầy đủ

**Limited grant** nghĩa OS cho phép dùng **một phần phạm vi**, không nhất thiết là quyền từ chối. Tùy quyền và OS, đây có thể là **một số ảnh** hoặc **vị trí gần đúng**, hay chỉ được truy cập **khi app đang sử dụng**.

### 4.1. Bảng các tình huống “không phải yes/no”

| Tình huống | Android | iOS | Cách ứng dụng phản ứng |
|---|---|---|---|
| Vị trí gần đúng | Approximate/coarse, đặc biệt trên phiên bản Android hỗ trợ lựa chọn accuracy | `reducedAccuracy` của Core Location | Dùng cho nghiệp vụ không cần tọa độ chính xác; hỏi nâng mức nếu hợp lệ |
| Vị trí chính xác | Fine/precise khi user cho phép | `fullAccuracy` | Chỉ dùng khi có mục đích rõ |
| Vị trí chỉ khi dùng app | Foreground location permissions, tùy phiên bản | `authorizedWhenInUse` | Không tự coi có quyền đọc nền |
| Vị trí mọi lúc | Background permission/OS policy riêng | `authorizedAlways` | Không xin nếu sản phẩm không thực sự cần |
| Quyền chỉ một lần/phiên | One-time permission trên các phiên bản hỗ trợ | Một số luồng quyền có thể có thời hạn/khả năng khác nhau | Kiểm tra lại khi cần, không lưu `granted=true` vĩnh viễn |
| Ảnh được chọn | Android Photo Picker/selected photos access theo API | `limited` Photo Library hoặc PhotosPicker | Chỉ truy cập asset user chọn; không dựa vào toàn thư viện |
| Thông báo hạn chế | OS/channel-level user settings và quyền runtime tùy OS | `provisional`/các authorization status của notifications | Kiểm tra mức phân phối thực thay vì gắn `authorized=true` |

Không dùng cùng một tên `Limited` cho tất cả mà không giữ **domain**: “chọn 3 ảnh” không tương đương “vị trí bán kính vài km”. Mô hình app phải thể hiện ít nhất **loại quyền + phạm vi**.

### 4.2. Android: vị trí gần đúng và chính xác

Trên các phiên bản Android hỗ trợ lựa chọn **Approximate** thay cho **Precise**, user có thể cấp chỉ `ACCESS_COARSE_LOCATION` dù app mong `ACCESS_FINE_LOCATION`. Nếu tính năng chỉ cần một vùng địa lý để gợi ý kho gần nhất, coarse có thể đủ. Nếu cần kiểm tra điểm giao hàng trong bán kính nhỏ, cần giải thích vì sao độ chính xác cao cần thiết, và **chỉ xin khi đúng ngữ cảnh**.

Yêu cầu precise không tự bảo đảm đọc được tọa độ chính xác tuyệt đối: GPS/indoor/location provider vẫn có sai số, mock settings hoặc tình trạng tín hiệu. Bài toán cần kiểm tra **accuracy metadata** của kết quả vị trí, không chỉ trạng thái permission.

### 4.3. iOS: When In Use, Always và Reduced Accuracy

Với **Core Location**:

- `CLAuthorizationStatus.notDetermined`: người dùng chưa quyết định cho loại yêu cầu liên quan.
- `.denied`: quyền bị từ chối.
- `.restricted`: không thể cấp vì chính sách/giới hạn của thiết bị.
- `.authorizedWhenInUse`: truy cập khi app đang được phép sử dụng theo OS semantics.
- `.authorizedAlways`: quyền cấp cho các trường hợp location phù hợp cả nền theo chính sách.
- `accuracyAuthorization = .reducedAccuracy` hoặc `.fullAccuracy`: **trục độ chính xác**, tách khỏi authorization status.

Đừng suy “Always” cho phép chạy GPS vô hạn ở background. Background modes, hoạt động của location services, chính sách OS, pin và quyền riêng tư vẫn giới hạn hành vi thật. Nếu chỉ cần xác định kho gần người dùng lúc họ bấm nút, **When In Use + reduced accuracy** có thể đáp ứng tốt hơn một yêu cầu Always.

### 4.4. iOS: Photos Limited và Add Only

Photos có trạng thái quyền đọc/ghi như `limited` khi người dùng chỉ cho phép một tập asset. Với nhu cầu **chọn một hoặc vài ảnh**, `PhotosPicker`/system picker thường tránh phải xin quyền đọc toàn thư viện. Nếu app cần đọc trực tiếp `PHPhotoLibrary` vì chức năng đặc thù:

1. Gọi API authorization phù hợp với `.readWrite` hoặc `.addOnly` theo mục đích.
2. Xử lý `.limited` như một nhánh được cấp **có giới hạn**, không như `.denied`.
3. Khi user thay tập ảnh được chọn, kiểm tra lại asset hiện còn truy cập được; không cache toàn bộ asset identifiers như bằng chứng quyền không bao giờ đổi.
4. Nếu cần thêm ảnh, cung cấp đường để **user tự chọn thêm** bằng API được OS hỗ trợ, không bật màn yêu cầu truy cập tất cả ảnh liên tục.

**Add Only** phục vụ việc thêm nội dung vào Photos, không đồng nghĩa app có quyền liệt kê hoặc đọc toàn bộ thư viện. Ngược lại, system picker thường chỉ trao quyền đọc cho các nội dung người dùng chọn.

### 4.5. Thông báo là một nhóm quyền/thiết lập riêng

Trên iOS, `UNAuthorizationStatus` có các trạng thái khác nhau (như `notDetermined`, `denied`, `authorized`, `provisional`, và có thể `ephemeral` theo môi trường). Trên Android hiện đại, thông báo còn phụ thuộc **runtime permission (ở các phiên bản có yêu cầu), channel và cài đặt của người dùng**. Đừng cho rằng app được cấp quyền push là **mọi thông báo sẽ hiện thành banner và phát âm thanh**; cấu hình Focus/Do Not Disturb, channel, notification settings và chính sách hệ điều hành có thể thay đổi kết quả.

Ứng dụng nên có **in-app inbox** hoặc trạng thái thực từ database cho các thông tin quan trọng, thay vì coi push notification là nguồn chân lý đã đồng bộ.

## 5. Thu hồi quyền và thay đổi trong Settings: không có một callback toàn năng

Người dùng có thể rời ứng dụng, mở trang Settings, thay quyền camera/location/photos hoặc tắt hẳn dịch vụ Location Services rồi quay lại. Android cũng có các cơ chế tự thu hồi/reset quyền ít dùng tùy phiên bản/thiết lập. App còn có thể bị kill trong lúc Settings đang mở.

### 5.1. Những thời điểm cần kiểm tra lại

| Sự kiện | Cần làm |
|---|---|
| Người dùng chạm nút dùng camera/vị trí | Kiểm tra quyền/scope hiện tại trước thao tác |
| OS permission callback trả kết quả | Đọc lại và cập nhật state; bắt lỗi khởi động tài nguyên |
| App quay lại foreground từ Settings | Refresh **OS permission snapshot**, không tự kết luận quyền đã đổi |
| Android Activity được tạo lại | Khôi phục UI intent tối thiểu, **không** tin cờ cấp quyền trong SavedState |
| iOS scene trở thành active | Refresh camera/location/photos state phù hợp |
| App khởi động lại sau process death | Xây lại trạng thái từ OS và persistent app state |
| API đọc ảnh/location trả lỗi truy cập | Dừng/điều chỉnh thao tác, xác minh lại quyền và scope |
| Người dùng chọn lại tài khoản | Kiểm tra cả OS permission **và** quyền backend/account scope |

**Không tự bật màn xin quyền trong `onResume`, `onStart` hay `scenePhase == .active`**. Lúc đó chỉ nên **kiểm tra và cập nhật UI**. Chỉ yêu cầu quyền sau hành động có ngữ cảnh của người dùng và khi OS cho phép.

### 5.2. Sơ đồ chuyển Settings → quay lại app

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as Ứng dụng
    participant OS as Android/iOS Settings
    participant STATE as Permission state
    U->>APP: Bấm chức năng cần quyền
    APP->>STATE: Đọc trạng thái OS
    STATE-->>APP: Denied / insufficient scope
    APP-->>U: Giải thích + fallback + Mở cài đặt
    U->>APP: Chọn Mở cài đặt
    APP->>OS: Mở app settings bằng public API
    U->>OS: Cấp/thu hồi/giới hạn quyền
    OS-->>APP: App foreground trở lại (nếu còn chạy)
    APP->>STATE: Re-query quyền và khả năng
    STATE-->>APP: Trạng thái thực tại thời điểm này
    APP-->>U: Cập nhật màn / không tự xin quyền
```

Quay lại từ Settings **không đồng nghĩa** user đã cấp quyền. Họ có thể chỉ xem, không thay đổi, tắt dịch vụ, thu hồi quyền hoặc app được tạo lại từ đầu.

### 5.3. Khi đang dùng camera mà quyền thay đổi

Đừng giữ resource session mở vô hạn với giả định permission không đổi. Khi app bị đưa về background, screen/scene biến mất hoặc quyền trở nên không hợp lệ:

- Tạm dừng/đóng camera session theo lifecycle và API tương ứng.
- Hủy hoặc bỏ kết quả capture thuộc request/session không còn hợp lệ.
- Dọn các listeners/streams/timers để tránh leak.
- Nếu ảnh đã được **người dùng chọn lưu** và commit vào file bền vững, việc quyền camera bị thu hồi **không có nghĩa phải xóa ảnh đó**; xử lý dữ liệu đã thu thập theo privacy/retention policy.
- Khi quay lại, đọc quyền mới rồi **khởi tạo tài nguyên lại từ đầu** nếu người dùng tiếp tục chức năng.

Một callback OS thay đổi quyền cũng không bảo đảm mọi camera pipeline ngừng đồng bộ ngay; phải **bắt các lỗi runtime của API capture** và cung cấp UI phục hồi.

### 5.4. Quyền bị auto-reset trên Android

Android có các cơ chế reset quyền nhạy cảm cho ứng dụng không dùng đến, trong những điều kiện/phiên bản nhất định. Ứng dụng không được tin một cờ `hasAskedBefore` từ lần cài đặt ban đầu sẽ nói đúng trạng thái hiện tại. Khi user mở lại sau thời gian dài:

```text
Open feature
    -> query ContextCompat.checkSelfPermission()
    -> if granted: use capability with error handling
    -> if not granted: show fresh contextual UX/fallback
```

**Không tự suy chính xác vì sao quyền bị thu hồi** khi OS chỉ cho biết trạng thái hiện tại. Trình bày trung lập: “Hiện ứng dụng chưa có quyền camera” thay vì đổ lỗi “Bạn đã tắt quyền”.

### 5.5. Tắt dịch vụ hệ thống khác thu hồi app permission

Trên Android và iOS, location permission có thể vẫn được cấp, nhưng người dùng tắt **Location Services** trên toàn thiết bị. Khi đó:

- `permission = granted` vẫn có thể đúng.
- `location capability = unavailable` vì dịch vụ đang tắt, tín hiệu quá kém hoặc provider lỗi.
- UI cần hướng dẫn bật dịch vụ khi hợp lý, hoặc cho nhập địa điểm theo chính sách.
- Không xin lại app permission liên tục để “sửa” trạng thái dịch vụ.

Tương tự, camera không khả dụng vì phần cứng đang bận hoặc bị policy thiết bị hạn chế không phải lúc nào cũng được giải quyết bằng một permission dialog mới.

## 6. Android: xin quyền đúng ngữ cảnh với Activity Result API

Android phân biệt **khai báo quyền trong manifest** và **xin quyền runtime** cho những quyền cần user approval trên API level tương ứng. Không phải mọi quyền đều cần runtime prompt; một số đặc quyền/special app access dùng quy trình cài đặt riêng.

### 6.1. Đọc trạng thái hệ thống mỗi khi cần

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

fun isCameraPermissionGranted(context: Context): Boolean =
    ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED
```

Phần này chỉ xác minh **runtime camera permission**. Nó không bảo đảm camera hardware có mặt, không có app khác giữ camera và người dùng có quyền nghiệp vụ chụp ảnh đính vào phiếu. Những điều kiện còn lại được kiểm tra riêng.

### 6.2. Activity Result Contracts.RequestPermission

Một `ComponentActivity` có thể đăng ký request launcher **trước khi Activity ở trạng thái STARTED**, nhận kết quả và xuất trạng thái cho UI. Đoạn mã dưới đây chỉ là **gate quản lý quyền**: khi có quyền, UI tiếp tục qua camera feature owner.

```kotlin
import android.Manifest
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

class ScanPermissionActivity : ComponentActivity() {
    private val mutableCameraGranted = MutableStateFlow(false)
    val cameraGranted: StateFlow<Boolean> = mutableCameraGranted

    private val requestCamera = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { _ ->
        // Không lưu mãi kết quả callback: re-query OS.
        updatePermissionSnapshot()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        updatePermissionSnapshot()
        // Ứng dụng kết nối StateFlow vào Compose/Views tại đây.
        // Không tự launch permission prompt trong onCreate.
    }

    override fun onResume() {
        super.onResume()
        updatePermissionSnapshot()
        // Không tự gọi requestCamera.launch() ở onResume.
    }

    fun onUserChoseCameraAfterExplanation() {
        if (isCameraPermissionGranted(this)) {
            updatePermissionSnapshot()
            // UI có thể bắt đầu scanner sau capability check.
        } else {
            requestCamera.launch(Manifest.permission.CAMERA)
        }
    }

    private fun updatePermissionSnapshot() {
        mutableCameraGranted.value =
            isCameraPermissionGranted(this)
    }
}
```

**Điểm thiết kế:** callback của launcher hoặc `onResume` có thể đến khi user đã chuyển sang màn khác. Chỉ phát hành **permission snapshot**; **không tự mở scanner chỉ vì `granted=true`** nếu user không còn muốn quét. Nếu cần tự chuyển sau khi user vừa đồng ý, hãy quản lý một `pendingFeatureIntent` có owner/lifetime rõ, xác minh màn/account hiện tại trước điều hướng và hủy khi user rời luồng.

Đoạn code không quyết định nên hiển thị rationale hay Settings: đây là logic UX của người dùng chủ động bấm nút; nó chỉ minh họa API permission và refresh. **Request launcher nên được đăng ký ổn định** để nhận kết quả đúng qua Activity recreation; với Compose cũng có thể dùng `rememberLauncherForActivityResult` theo lifecycle, không khởi động launcher từ mỗi recomposition.

### 6.3. Khi nào hiển thị rationale?

```kotlin
import android.Manifest
import androidx.activity.ComponentActivity
import androidx.core.app.ActivityCompat

fun shouldExplainCamera(activity: ComponentActivity): Boolean =
    ActivityCompat.shouldShowRequestPermissionRationale(
        activity,
        Manifest.permission.CAMERA
    )
```

Nếu trả `true`, UI có thể hiển thị nội dung như:

> Camera giúp quét mã hàng. Nếu không cho phép, bạn vẫn có thể nhập mã thủ công.

Nếu `false`, **không kết luận chắc chắn** người dùng đã chọn “Don't ask again”. App có thể chưa xin bao giờ hoặc đang ở trạng thái khác. Logic cần kết hợp với trạng thái OS, hành động người dùng và kết quả request; **không có một boolean OS được dùng làm “permanent denial detector” tuyệt đối**.

### 6.4. Phân biệt nhiều quyền ở cùng một tính năng

Một tính năng “Ghi vị trí giao hàng” không chỉ có `ACCESS_FINE_LOCATION`. Cần xem:

- App có `ACCESS_COARSE_LOCATION` hay `ACCESS_FINE_LOCATION`?
- User cấp approximate hay precise trên OS hỗ trợ?
- Location service có bật không?
- User đang foreground hay muốn sử dụng background?
- Vị trí thực tế có đạt yêu cầu `accuracy` nghiệp vụ?
- Dữ liệu vị trí sẽ được lưu/gửi theo chính sách nào?

Nếu yêu cầu fine trên các Android phiên bản cho phép user chọn approximate, có thể cần request **fine và coarse** theo cơ chế API/manifest phù hợp. Khi chỉ coarse được cấp, phải **giảm độ chính xác yêu cầu hoặc cung cấp hành động xin nâng mức có ngữ cảnh**; không lặp request fine trên mỗi lần đọc.

### 6.5. Kiểm tra phạm vi location trên Android

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

enum class AndroidLocationScope {
    NONE, APPROXIMATE, PRECISE
}

fun locationScope(context: Context): AndroidLocationScope {
    val fine = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED
    val coarse = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    return when {
        fine -> AndroidLocationScope.PRECISE
        coarse -> AndroidLocationScope.APPROXIMATE
        else -> AndroidLocationScope.NONE
    }
}
```

**Tên `PRECISE` trong model chỉ nghĩa app có quyền fine theo OS**, không hứa tọa độ có sai số 1 m. `NONE` cũng không chứng minh hardware không có; kiểm tra services/hardware khác. Nếu đã được cấp precise, user vẫn có thể tắt chính xác sau đó theo UI settings trên phiên bản OS hỗ trợ; snapshot phải được refresh.

### 6.6. One-time permission và quyền tự reset

Android hỗ trợ tùy chọn **“Only this time”** cho một số nhóm quyền nhạy cảm trên các phiên bản phù hợp. User có thể dùng feature trong phiên mà không cấp quyền vĩnh viễn. Khi app rời trạng thái phù hợp hoặc OS thu hồi, request lần sau có thể cần cấp lại. Ứng dụng:

- Không ghi `permissionGrantedForever=true`.
- Không coi `onPause` đơn lẻ luôn tương đương quyền hết hạn; hỏi OS khi cần.
- Không giữ kết quả vị trí/camera stream như thể quyền không thể thay đổi.
- Cung cấp fallback và xử lý permission denied/exception từ API thực.

Một worker chạy nền không thể giả định quyền **one-time** còn hiệu lực cho tác vụ nền, và không được tự bật màn xin quyền ngoài ngữ cảnh tương tác.

## 7. Android: chuyển tới Settings và đọc lại sau khi quay về

Khi user đã từ chối hoặc cần điều chỉnh quyền, app có thể **mở trang thông tin ứng dụng** qua public intent. Đừng tự động chuyển người dùng sang Settings ngay sau khi họ nhấn “Không cho phép”.

### 7.1. Mở App Info Settings theo hành động của người dùng

```kotlin
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.provider.Settings

fun openThisAppSettings(activity: Activity): Boolean {
    val intent = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
        Uri.fromParts("package", activity.packageName, null)
    )
    return try {
        activity.startActivity(intent)
        true
    } catch (error: ActivityNotFoundException) {
        false
    } catch (error: SecurityException) {
        false
    }
}
```

Hành vi thật tùy thiết bị/OEM và OS. Hàm trả `true` chỉ xác nhận **đã phát được intent**, không có nghĩa user đã thay quyền. Sau khi Activity foreground trở lại, gọi `checkSelfPermission()` và capability checks, cập nhật UI; không tự đưa user trở về camera nếu họ không còn ở luồng quét.

**Không dùng hidden intents, deep link tới trang quyền nội bộ không được công bố, hoặc Accessibility Services để tự bấm cài đặt thay người dùng.**

### 7.2. Runtime permission khác special app access

Một số khả năng như exact alarm, quản lý tất cả file hoặc overlay có **quy trình và chính sách riêng** trên những phiên bản Android nhất định. Đừng xử lý chúng như `RequestPermission(CAMERA)`. Chỉ dùng khi thực sự cần, đối chiếu SDK/Play policies và OS settings API cho capability đó; app thường có thể thiết kế giải pháp ít quyền hơn.

### 7.3. Android Photo Picker giảm nhu cầu xin quyền ảnh

Khi chỉ cần user chọn một ảnh đính kèm, dùng **system Photo Picker** nếu khả dụng thay vì xin quyền đọc tất cả ảnh.

```kotlin
import android.net.Uri
import androidx.activity.ComponentActivity
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

class AttachmentPickerActivity : ComponentActivity() {
    private val pickImage = registerForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri == null) {
            // User hủy chọn; đây không phải PermissionDenied.
        } else {
            // Đọc bằng ContentResolver và giới hạn size/type.
            // Nếu cần giữ lâu, nhập/copy vào app storage bền vững.
        }
    }

    fun onUserTapSelectImage() {
        pickImage.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }
}
```

Hành vi và fallback phụ thuộc phiên bản Android, Activity library và thiết bị; picker có thể trả URI qua provider thay vì file path. **Không chuyển `content://` thành path tự dựng**, không đọc toàn thư viện vì user chọn một ảnh. Nếu cần truy cập URI sau một thời gian dài, phải hiểu **grant lifetime/persistability theo contract** hoặc copy bytes sang storage app phù hợp; không phải mọi URI đều hỗ trợ persistable grant. Khi user hủy picker (URI null), giữ màn hiện tại mà không báo “bạn đã từ chối quyền thư viện”.

## 8. Android: ảnh được chọn, thông báo và quyền thiết bị gần

### 8.1. Photo Picker và quyền đọc trực tiếp thư viện là hai mô hình khác nhau

Nếu sản phẩm chỉ cần **“Đính 3 ảnh do người dùng chọn”**, Android Photo Picker thường là lựa chọn tốt hơn yêu cầu quyền đọc toàn bộ media. Tuy nhiên, một ứng dụng gallery/editor cần **duyệt trực tiếp thư viện** có thể cần những quyền media tương ứng và phải xử lý tình huống user chỉ cho phép **một tập ảnh/video** trên những Android phiên bản hỗ trợ.

Với mô hình đọc trực tiếp media ở Android hiện đại, kiểm tra các permissions và kết quả grant **theo Android API level/target SDK thực của dự án**; trong những cấu hình Android 14+ có liên quan đến quyền truy cập một phần, `READ_MEDIA_VISUAL_USER_SELECTED` là một thành phần cần xem xét cùng các quyền ảnh/video tương ứng. **Không đơn giản coi `READ_MEDIA_IMAGES` bị từ chối là toàn bộ chức năng chọn ảnh không thể hoạt động**, vì người dùng vẫn có thể chọn qua picker hoặc OS hỗ trợ selected access.

### 8.2. Bảng quyết định ảnh Android

| Nhu cầu | Hướng tiếp cận | Khi phạm vi hạn chế |
|---|---|---|
| Chọn một ảnh/avatar | System Photo Picker | User chọn đúng asset; không cần duyệt toàn thư viện |
| Đính vài ảnh bằng chứng | Photo Picker nhiều lựa chọn khi hỗ trợ | Số ảnh chọn theo UX và policy |
| Duyệt thư viện trực tiếp như một gallery | Media permissions theo API level | Hỗ trợ tập media được chọn, reselect và scope changes |
| Chụp ảnh trực tiếp trong app | Camera capability + runtime permission khi cần | Fallback chọn ảnh/nhập dữ liệu |
| Lưu tệp ảnh tự tạo vào nơi do user quản lý | MediaStore hoặc document workflow phù hợp | Theo scoped storage và OS APIs, không phải permission đọc toàn thư viện |

Đừng xây thuật toán **“cố ép Full Access trước khi cho chọn ảnh”** nếu một picker đủ đáp ứng. Nếu user đã chọn một tập ảnh mà sau đó thu hồi một ảnh, thao tác đọc có thể thất bại; hãy **xử lý lỗi nguồn** và cho chọn lại, không cố truy cập qua cached URI trái policy.

### 8.3. Permission của notifications trên Android 13+

Với app và nền tảng tương ứng, Android 13 (API 33) đưa `POST_NOTIFICATIONS` vào runtime permission cho notifications không được miễn theo quy định nền tảng. Cần đồng thời xem app notification settings và notification channels; **permission được cấp không bảo đảm banner/sound luôn xuất hiện**.

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

fun canPostOrdinaryNotifications(context: Context): Boolean {
    val runtimeAllowed =
        Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED

    return runtimeAllowed &&
        NotificationManagerCompat.from(context).areNotificationsEnabled()
}
```

Đây là **tín hiệu ở cấp app** cho hành vi thông báo thông thường. Kênh cụ thể có thể bị tắt, mức độ quan trọng thay đổi, Focus/Do Not Disturb và các trường hợp OS được miễn có semantics riêng. Nếu sản phẩm cần kiểm tra một channel, phải kiểm tra **channel state** phù hợp (khi OS hỗ trợ); không dùng hàm này như lời hứa “mọi notification sẽ được hiển thị”.

Khi user từ chối notifications, ứng dụng kiểm kê vẫn có thể hiển thị kết quả đồng bộ trong **in-app inbox, danh sách phiếu và trạng thái outbox**. Một push bị chặn **không làm server ACK biến mất**, cũng không phải lý do xóa dữ liệu local.

### 8.4. Bluetooth, thiết bị gần và các quyền liên quan

Với thiết bị quét mã vạch Bluetooth, Android có những quyền/cơ chế truy cập **Nearby devices/Bluetooth** thay đổi theo API level/target SDK, ví dụ `BLUETOOTH_SCAN` và `BLUETOOTH_CONNECT` trên các phiên bản mới. Không mang yêu cầu truy cập location cũ áp dụng máy móc cho mọi tính năng Bluetooth mới; cần đối chiếu phiên bản API, manifest flags và policy của thiết bị.

Nếu người dùng không cho phép kết nối thiết bị:

- Cho quét bằng camera hoặc nhập tay nếu nghiệp vụ cho phép.
- Không báo “Bluetooth đang tắt” chỉ vì app thiếu permission.
- Nếu được cấp permission nhưng adapter bị tắt, giải thích **dịch vụ thiết bị** riêng.
- Khi quyền bị thu hồi, ngừng scan/connection theo lifecycle và xử lý callback lỗi.

### 8.5. Không coi permission group là một quyền tổng

Android permissions có thể được nhóm để hiển thị trong hệ thống, nhưng **app phải kiểm tra từng quyền cần dùng**. Không suy `ACCESS_FINE_LOCATION` từ “đã cấp nhóm Location” theo một cờ nội bộ. Với `RequestMultiplePermissions`, xử lý map kết quả từng permission, không chỉ nhìn một boolean “anyGranted”.

## 9. iOS: đọc trạng thái Core Location và cấp độ chính xác

iOS cung cấp **Core Location** với trạng thái cấp quyền và **accuracy authorization** là hai chiều khác nhau. Ứng dụng kiểm kê có thể dùng vị trí gần đúng để đề xuất kho, nhưng cần chính xác hơn nếu nghiệp vụ xác minh giao nhận theo policy.

### 9.1. Khai báo mục đích rõ ràng

Nếu app xin location, cấu hình **Info.plist usage description** phù hợp với API, ví dụ `NSLocationWhenInUseUsageDescription`. Nội dung nên giải thích **tính năng cụ thể**, không viết “Cần quyền cho ứng dụng hoạt động”. Các loại background/Always/temporary precise requests có requirements và purpose keys riêng.

**Thiếu usage description cần thiết có thể khiến request fail hoặc app bị hệ thống kết thúc** tùy API. Không coi thêm chuỗi plist là đủ để có quyền: user vẫn quyết định trong dialog/Settings.

### 9.2. Swift: mô hình authorization và accuracy

Ví dụ dành cho deployment target **iOS 14+**, dựa trên `CLLocationManager.authorizationStatus` và `accuracyAuthorization`. Đoạn code chỉ quản lý **trạng thái quyền**, không tự yêu cầu đọc tọa độ:

```swift
import Foundation
import Combine
import CoreLocation

enum LocationAccessState: Equatable {
    case notDetermined
    case denied
    case restricted
    case approximate
    case precise
    case unknown
}

@MainActor
final class LocationPermissionModel: NSObject, ObservableObject {
    @Published private(set) var access: LocationAccessState =
        .notDetermined

    private let manager = CLLocationManager()

    override init() {
        super.init()
        manager.delegate = self
        refresh()
    }

    func refresh() {
        switch manager.authorizationStatus {
        case .notDetermined:
            access = .notDetermined
        case .denied:
            access = .denied
        case .restricted:
            access = .restricted
        case .authorizedAlways, .authorizedWhenInUse:
            access = manager.accuracyAuthorization == .fullAccuracy
                ? .precise
                : .approximate
        @unknown default:
            access = .unknown
        }
    }

    func userChoseToRequestWhenInUse() {
        guard manager.authorizationStatus == .notDetermined else {
            return
        }
        manager.requestWhenInUseAuthorization()
    }
}

extension LocationPermissionModel: CLLocationManagerDelegate {
    nonisolated func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        Task { @MainActor [weak self] in
            self?.refresh()
        }
    }
}
```

**Giới hạn và lưu ý:**

1. `LocationAccessState` cố ý biểu diễn **permission + accuracy**, nhưng **không nói dịch vụ location có bật**; đó là trục capability riêng.
2. `CLLocationManager` được model giữ sống trong vòng đời cần thiết để nhận delegate callbacks; tránh tạo manager tạm rồi giải phóng ngay sau request.
3. Với Swift concurrency strict isolation, đoạn delegate `nonisolated` chuyển về `@MainActor` trước khi thay `@Published` state. Cần đối chiếu compiler/Xcode/iOS target và cấu hình concurrency của dự án.
4. Không chuyển sang `.precise` chỉ vì đã gọi `requestWhenInUseAuthorization()`; phải chờ OS trả kết quả rồi re-query.
5. Nếu user đổi Settings trong khi app background, gọi `refresh()` khi scene trở thành active và trước thao tác cần location.
6. Khi location service tắt, state `.precise` ở mức authorization **không bảo đảm có tọa độ**; location result vẫn có thể fail vì provider/hardware.

### 9.3. Yêu cầu độ chính xác tạm thời khi thực sự cần

Trên iOS hỗ trợ **temporary full accuracy authorization**, một app đã được cấp When In Use nhưng ở reduced accuracy có thể yêu cầu nâng độ chính xác **theo mục đích cụ thể**, khi API và policy cho phép. Cần:

- Giải thích chính xác vì sao cần precise ở bước đó.
- Khai báo purpose key hợp lệ trong `NSLocationTemporaryUsageDescriptionDictionary` khi API yêu cầu.
- Gọi API Core Location phù hợp và xử lý cả kết quả **vẫn reduced**, denied hoặc error.
- Không gọi lại liên tục để vượt ý định người dùng.
- Không tự yêu cầu Always để giải quyết nhu cầu precise ngắn hạn; **phạm vi thời gian** và **độ chính xác** là hai chiều khác nhau.

Nếu người dùng từ chối nâng cấp, có thể cho chọn kho/thông tin vị trí theo thao tác thủ công nếu chính sách nghiệp vụ chấp nhận.

### 9.4. Restricted không phải Denied

`.restricted` có thể do quản trị thiết bị, giới hạn nội dung hoặc chính sách khác. Trong nhiều trường hợp user **không thể cấp quyền chỉ bằng nút Settings của app**. UI nên giải thích hạn chế và cung cấp lối thay thế hoặc liên hệ người quản trị; không đặt nút **“Xin lại”** tạo vòng lặp.

Đừng tự hiển thị “Phụ huynh đã chặn” nếu OS không cung cấp nguyên nhân cụ thể; thông điệp trung lập hơn là **“Quyền truy cập bị giới hạn bởi cài đặt hoặc chính sách thiết bị.”**

## 10. iOS: Photos Limited, PhotosPicker và camera

### 10.1. PhotosPicker: chọn đúng ảnh, không cần cấp toàn thư viện

Với app chỉ cần chọn một ảnh đính vào phiếu, có thể dùng **SwiftUI PhotosPicker** trên deployment target hỗ trợ (iOS 16+) và nhận dữ liệu được user chọn theo hệ thống:

```swift
import SwiftUI
import PhotosUI

struct SelectAttachmentView: View {
    @State private var selectedItem: PhotosPickerItem?
    @State private var statusText = "Chưa chọn ảnh"

    var body: some View {
        VStack {
            PhotosPicker(
                "Chọn ảnh bằng chứng",
                selection: $selectedItem,
                matching: .images
            )
            Text(statusText)
        }
        .onChange(of: selectedItem) { _, newItem in
            guard let item = newItem else { return }
            Task {
                do {
                    guard let data = try await item.loadTransferable(
                        type: Data.self
                    ) else {
                        statusText = "Chưa đọc được ảnh đã chọn."
                        return
                    }
                    guard data.count <= 10 * 1024 * 1024 else {
                        statusText = "Ảnh lớn hơn giới hạn 10 MiB."
                        return
                    }
                    // Với dữ liệu cần lưu ngoại tuyến: truyền data
                    // tới repository ghi file bền vững + DB metadata.
                    statusText = "Đã chọn ảnh; cần xác nhận lưu."
                } catch {
                    statusText = "Chưa đọc được ảnh đã chọn."
                }
            }
        }
    }
}
```

Mã dùng overload `.onChange(of:initial:_:)` tương thích **iOS 17+**; nếu hỗ trợ iOS 16, dùng overload `onChange` cũ hoặc cách quản lý task tương thích. `PhotosPicker` không tự bảo đảm ảnh đã được **lưu bền vững vào ứng dụng**. Ví dụ giữ bytes trong memory để minh họa quy trình; implementation thật cần streaming/file import, giới hạn bộ nhớ, xác thực nội dung và transaction metadata khi người dùng xác nhận. User hủy hoặc không chọn asset **không phải** `PermissionDenied`.

### 10.2. Khi cần quyền PHPhotoLibrary trực tiếp

```swift
import Photos

enum PhotoLibraryScope {
    case notDetermined
    case denied
    case restricted
    case selectedOnly
    case full
    case unknown
}

func readWritePhotoScope() -> PhotoLibraryScope {
    switch PHPhotoLibrary.authorizationStatus(for: .readWrite) {
    case .notDetermined: return .notDetermined
    case .denied: return .denied
    case .restricted: return .restricted
    case .limited: return .selectedOnly
    case .authorized: return .full
    @unknown default: return .unknown
    }
}
```

`selectedOnly` ở đây nghĩa API trả `.limited`; app được truy cập **phạm vi người dùng đã chọn**, không phải tất cả assets. Khi user thay tập ảnh cho phép trong Settings hoặc dùng limited-library picker, asset cũ có thể không còn truy cập. UI phải cập nhật danh sách và xử lý ảnh thiếu quyền thay vì xem đó là file “bị hỏng”.

**Đừng yêu cầu `.readWrite` chỉ để cho user chọn một ảnh** khi `PhotosPicker` đã đáp ứng. Nếu chỉ cần thêm ảnh vào Photos, xem xét mô hình `.addOnly` và usage description phù hợp thay vì tự đòi quyền liệt kê cả thư viện.

### 10.3. Cho người dùng mở rộng tập ảnh được phép

Khi app thực sự dùng `PHPhotoLibrary` trực tiếp và đang ở `.limited`, sản phẩm có thể:

- Hiển thị **“Chỉ một số ảnh đã được cấp”**.
- Cho user chọn lại hoặc mở rộng tập asset bằng **limited-library picker** do hệ thống cung cấp nếu có API phù hợp.
- Không tự hiện modal nài nỉ “Cho phép toàn bộ ảnh” khi chức năng đã đáp ứng với selected assets.
- Quan sát lại status và xử lý asset bị gỡ khỏi tập cho phép.

Trong iOS, cơ chế limited-library picker có phiên bản API và yêu cầu UI context nhất định; khi xây UIKit, chọn một `UIViewController` hợp lệ của scene hiện tại. Không giữ giả định “limited được đổi thành authorized” chỉ vì người dùng đã mở picker: họ có thể bổ sung một vài ảnh nhưng vẫn limited.

### 10.4. Camera iOS: trạng thái AVFoundation

```swift
import AVFoundation

enum CameraAccess {
    case notDetermined
    case denied
    case restricted
    case granted
    case unknown
}

func cameraAccess() -> CameraAccess {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .notDetermined: return .notDetermined
    case .denied: return .denied
    case .restricted: return .restricted
    case .authorized: return .granted
    @unknown default: return .unknown
    }
}
```

Nếu `.notDetermined`, app có thể gọi `AVCaptureDevice.requestAccess(for: .video)` từ bước user chủ động xin tính năng; kết quả bất đồng bộ phải được đưa về UI thread/actor phù hợp. Nếu `.denied` hoặc `.restricted`, không gọi request lại trong vòng lặp; hiện fallback/chỉ dẫn Settings theo trạng thái. Cần `NSCameraUsageDescription` với mô tả thực tế trong Info.plist.

**Quyền `.authorized` không có nghĩa session camera mở được chắc chắn**: camera có thể không tồn tại, bị hệ thống/thiết bị khác giữ hoặc interruption khi app đổi scene/background. Capture session phải do một lifecycle owner quản lý, giải phóng đúng và xử lý `AVCaptureSession` interruptions/errors.

## 11. iOS: mở Settings và re-check khi scene active

iOS cho ứng dụng một URL công khai để mở **trang Settings của chính ứng dụng**. Không có cam kết rằng app có thể mở tới mọi trang phụ của từng quyền bằng URL riêng, và **không có callback chung báo người dùng đã chọn gì trong Settings**.

### 11.1. Mở trang Settings hợp lệ

```swift
import UIKit

@MainActor
func openApplicationSettings() {
    guard let url = URL(
        string: UIApplication.openSettingsURLString
    ) else {
        return
    }
    UIApplication.shared.open(url)
}
```

Gọi hàm **sau khi người dùng nhấn “Mở Cài đặt”**, không tự mở khi họ vừa từ chối. `UIApplication.shared.open` chỉ thực hiện **yêu cầu mở URL**; không xác nhận quyền đã được bật.

### 11.2. SwiftUI scenePhase: refresh, không request lại

Một màn hình dùng model location ở mục 9:

```swift
import SwiftUI

struct LocationAccessView: View {
    @StateObject private var permissions =
        LocationPermissionModel()
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        VStack(spacing: 12) {
            switch permissions.access {
            case .notDetermined:
                Text("Bạn có thể gắn vị trí vào biên bản.")
                Button("Cho phép khi dùng ứng dụng") {
                    permissions.userChoseToRequestWhenInUse()
                }
            case .denied:
                Text("Ứng dụng chưa có quyền truy cập vị trí.")
                Button("Mở Cài đặt") {
                    openApplicationSettings()
                }
            case .restricted:
                Text("Quyền vị trí bị giới hạn bởi thiết bị.")
            case .approximate:
                Text("Đang được cấp vị trí gần đúng.")
            case .precise:
                Text("Đang được cấp quyền vị trí chính xác.")
            case .unknown:
                Text("Chưa xác định được trạng thái quyền.")
            }
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active {
                permissions.refresh()
            }
        }
    }
}
```

Ví dụ sử dụng overload `.onChange(of:initial:_:)` tương thích **iOS 17+**. Với target thấp hơn, dùng overload tương ứng và kiểm thử callback. **Không gọi `requestWhenInUseAuthorization()` trong `.onChange`**: chỉ đọc trạng thái mới. Nút `Cho phép khi dùng ứng dụng` chỉ hiện ở `.notDetermined` trong ví dụ; với quyền đã denied, OS có thể yêu cầu người dùng sửa trong Settings.

Màn hình này cố ý **không yêu cầu đọc GPS ngay sau khi nhận quyền**: một luồng lấy vị trí thực cần checks riêng về location service, desired accuracy, timeout, privacy, trạng thái scene và nghiệp vụ giao nhận. Câu “Đang được cấp quyền vị trí chính xác” ở đây chỉ nói **permission scope**, không đảm bảo accuracy của điểm GPS nhận được.

### 11.3. Multi-scene iPad và lifecycle

Trên iPad, ứng dụng có thể có hai scenes; mở Settings ở một scene hoặc quay lại một scene không bảo đảm những scene còn lại đã reload UI. Cần:

- Nơi tập trung đọc permission/capability ở app/service layer phù hợp.
- Mỗi scene refresh snapshot khi active và trước thao tác nhạy cảm.
- Không dùng một `@State var authorized = true` cố định từ lúc view được tạo.
- Không giữ microphone/camera/location session mở nếu scene đã mất quyền sử dụng resource.
- Xử lý kết quả request mà **scene owner đã biến mất**, không điều hướng sang cửa sổ khác vì callback đến muộn.

Nếu app có extension, App Group hoặc nhiều processes, đặc quyền của từng extension/capability còn có các giới hạn riêng; không mặc định quyền app chính tự trao cho mọi extension.

## 12. Thiết kế giao diện cho từ chối, giới hạn và thu hồi

Khi từ chối quyền, người dùng cần biết **tính năng nào bị ảnh hưởng**, **dữ liệu nào sẽ được xử lý nếu cấp**, và **có thể tiếp tục ra sao**. Không áp đặt một câu “Hãy vào Settings bật mọi quyền” cho tất cả tình huống.

### 12.1. Bốn cấp phản hồi UI

| Cấp | Khi dùng | Ví dụ |
|---|---|---|
| **Trong tính năng** | Một chức năng tùy chọn không có quyền | Nút “Nhập mã thủ công” ngay cạnh quét camera |
| **Giải thích trước OS prompt** | User bấm dùng tính năng có ích rõ | “Cho phép camera để quét mã; bạn vẫn có thể nhập tay.” |
| **Thông điệp khi bị giới hạn** | Scope chỉ approximate/selected | “Đang dùng vị trí gần đúng. Không thể xác minh bán kính 100 m.” |
| **Màn phục hồi/Settings** | Permission denied/restricted không thể xin lại như ban đầu | “Mở Cài đặt” hoặc “Liên hệ quản trị thiết bị” |

### 12.2. Bảng message khuyến nghị

| Tình huống | Nhãn ngắn | Giải thích | Hành động |
|---|---|---|---|
| Camera not determined | Quét mã bằng camera | Camera chỉ được dùng khi bạn chọn quét | Cho phép / Nhập tay |
| Camera denied | Chưa có quyền camera | Có thể nhập mã hàng mà không bật camera | Nhập tay / Mở Cài đặt |
| Camera restricted | Camera bị giới hạn | Thiết bị hoặc chính sách không cho phép | Nhập tay / Trợ giúp |
| Camera grant rồi bị thu hồi | Quyền camera đã thay đổi | Không thể tiếp tục quét lúc này | Đóng quét / Xem lựa chọn |
| Location coarse | Vị trí gần đúng | Không đủ để xác minh giao nhận trong bán kính nhỏ | Chọn vị trí khác / Giải thích precise |
| Location service off | Dịch vụ vị trí đang tắt | App có thể có quyền nhưng thiết bị chưa cung cấp vị trí | Kiểm tra cài đặt vị trí / Nhập tay nếu hợp lệ |
| iOS Photos limited | Chỉ một số ảnh được phép | Bạn có thể chọn thêm ảnh hoặc dùng ảnh đã chọn | Chọn thêm |
| User hủy Photo Picker | Chưa chọn ảnh | Không có dữ liệu mới được đính kèm | Chọn ảnh / Bỏ qua |
| Notification denied | Đã tắt thông báo | Vẫn xem được trạng thái phiếu trong ứng dụng | Mở hộp thư / Cài đặt |
| App account 403 | Không có quyền nghiệp vụ | Tài khoản không được thao tác trên phiếu này | Quay lại / Liên hệ quản trị |

Đừng viết “Quyền đã bị thu hồi bởi bạn” nếu OS không công bố nguyên nhân. Câu trung lập **“Hiện ứng dụng không có quyền camera”** có thể chính xác hơn.

### 12.3. Phương án thiết kế nút và màn

```text
┌──────────────────────────────────────────────┐
│ Quét mã hàng                                 │
│                                              │
│ Camera chưa được cho phép.                   │
│ Bạn vẫn có thể nhập mã bằng tay.             │
│                                              │
│ [Nhập mã thủ công]    [Mở Cài đặt]           │
│                                              │
│ Khi bật quyền, camera chỉ dùng để quét mã.   │
└──────────────────────────────────────────────┘
```

Khi vị trí được cấp gần đúng:

```text
┌──────────────────────────────────────────────┐
│ Xác minh địa điểm giao nhận                  │
│                                              │
│ Hiện chỉ có vị trí gần đúng.                 │
│ Yêu cầu nghiệp vụ: vị trí đủ chính xác để    │
│ kiểm tra vùng giao nhận 100 m.               │
│                                              │
│ [Thử cấp chính xác]  [Nhập địa điểm để duyệt] │
│                                              │
│ Chỉ gửi vị trí nếu người dùng xác nhận.      │
└──────────────────────────────────────────────┘
```

**Bán kính 100 m là giả định của tình huống học tập**, không có nghĩa cứ bật `fine/fullAccuracy` là GPS thực đáp ứng ngưỡng này. Ứng dụng phải kiểm tra độ chính xác của location result và chính sách quy trình; nếu không đạt, thông báo cần xác minh thủ công, không tự đóng dấu “đã có mặt tại địa điểm”.

### 12.4. Accessibility và bản địa hóa

Trạng thái quyền phải đọc được bằng **TalkBack, VoiceOver**, font lớn và khi người dùng không phân biệt màu:

- Dùng **nhãn bằng chữ**, không chỉ biểu tượng camera gạch đỏ.
- Nút Mở Cài đặt phải có ngữ cảnh “Mở cài đặt quyền camera” trong semantics/label khi thích hợp.
- Không ép người dùng phải đọc một dialog toàn màn dài mỗi lần mở tính năng.
- Nếu có lỗi mới sau quyền bị thu hồi, đưa focus tới thông báo có ý nghĩa, không làm người dùng mắc kẹt trong màn scanner trống.
- Text/buttons cần hỗ trợ Dynamic Type/font scaling và màn nhỏ, không để hai nút bên cạnh nhau bị cắt.
- Không spam live region mỗi lần app foreground hoặc permission check trả về cùng trạng thái.
- Bản dịch phải phân biệt **“Vị trí gần đúng”** với **“Vị trí không khả dụng”** và **“Ảnh được chọn”** với **“Ảnh bị từ chối”**.

### 12.5. Không xin quyền bằng dark pattern

Các cách làm nên tránh:

- Nút **“Tiếp tục”** thực chất mở OS permission prompt mà không giải thích.
- Cố tình làm nút Từ chối mờ hoặc khó bấm trong pre-permission dialog.
- Hiện lời đe dọa “Không cấp quyền sẽ mất tất cả dữ liệu”.
- Tự lặp prompt sau mỗi lần user chọn không cho phép.
- Bắt cấp Always khi tính năng chỉ cần When In Use.
- Bắt truy cập mọi ảnh khi system picker cho phép chọn từng ảnh.
- Tự động mở Settings khi user vừa từ chối.

Quyền truy cập hợp pháp cần gắn với **lợi ích chức năng có thật** và mức dữ liệu tối thiểu để đạt lợi ích đó.

## 13. Race condition và TOCTOU: quyền có thể thay đổi giữa hai lệnh

**TOCTOU (time of check to time of use):** app kiểm tra quyền lúc `T0`, nhưng khi gọi camera/location ở `T1`, permission/capability đã khác. Vì vậy:

1. Kiểm tra quyền trước hành động được bảo vệ.
2. Khởi chạy API trong đúng lifecycle owner.
3. **Bắt lỗi runtime** như SecurityException, interruption hoặc API-specific authorization error.
4. Khi lỗi xảy ra, re-query trạng thái, cập nhật UI và giải phóng tài nguyên.
5. Chỉ retry sau điều kiện thật sự thay đổi hoặc user chủ động thử lại; không vòng lặp vô hạn.

### 13.1. Một ví dụ race camera

```text
T0: App query cameraGranted = true
T1: User chuyển sang Settings / OS thay khả năng
T2: App camera session start hoặc capture fail
T3: UI đọc lại permission/capability
T4: UI hiển thị fallback nếu không thể tiếp tục
```

Không nên biến mọi lỗi camera thành `PermissionDenied`; có thể là camera đang bận, không có thiết bị hoặc session interrupted. Nếu authorization vẫn granted, hiện lỗi thiết bị/giải pháp phù hợp, không yêu cầu quyền lại.

### 13.2. Kết quả permission request đến muộn

Một user có thể bấm quét, đi sang màn khác trước khi callback trả:

```text
Screen A requests CAMERA
User navigates to Screen B
OS callback says Granted
```

Ứng dụng **được cập nhật permission snapshot** nhưng **không được tự điều hướng B trở về A**. Để xử lý:

- Giữ một `featureRequestID`/screen owner/session generation nếu cần.
- Khi callback đến, kiểm tra request vẫn đang được người dùng mong đợi hay không.
- Nếu không, chỉ cập nhật permission repository và không tạo side effect.
- Nếu người dùng mở lại tính năng, kiểm tra OS và khởi chạy từ action hiện tại.

### 13.3. Đọc ảnh sau khi người dùng thu hồi scope

Nếu app đang hiển thị 3 ảnh từ Photo Library và user thu hồi quyền truy cập một asset, lần đọc sau có thể fail. Không:

- Tự coi ảnh **chưa từng tồn tại** trong phiếu nghiệp vụ.
- Dùng cached resource identifier để vượt permission.
- Xóa file ảnh gốc app đã tạo do một cache miss, trừ khi retention policy yêu cầu.

Thay vào đó, tách **reference tới nguồn ngoài** và **bản import hợp lệ đã được lưu trong app**. Nếu người dùng đã chọn **đính ảnh vào phiếu**, app có thể cần copy vào storage bền vững theo minh bạch/retention policy; quyền Photos bị thu hồi sau đó không tự nói lên việc người dùng yêu cầu xóa mọi bản sao đã đính. Nếu có yêu cầu xóa dữ liệu, phải thực hiện đầy đủ theo chính sách riêng, không dùng permission state làm thay thế consent/deletion.

### 13.4. Quyền background và process death

App có thể mở camera/định vị trong foreground nhưng không có quyền tương đương ở background. Không giữ `Task.detached`, coroutine hoặc worker để tiếp tục **thu thập vị trí** bất chấp user chỉ cho phép When In Use. Android/iOS có các background permissions/modes/policies riêng, và OS có thể đình chỉ công việc. Với hoạt động bình thường như upload phiếu đã commit, app có thể dùng các API background tương thích **không cần tự yêu cầu background location** chỉ để gửi dữ liệu.

Nếu nghiệp vụ thật sự cần định vị nền:

- Chứng minh nhu cầu và minh bạch mục đích/retention.
- Dùng quyền và background APIs phù hợp từng OS/version.
- Cung cấp khả năng user tắt/thu hồi.
- Xử lý stop/revoke/OS restrictions như trạng thái dự kiến.
- Kiểm tra chính sách cửa hàng ứng dụng và pháp luật hiện hành trước phát hành.

## 14. Quyền riêng tư: tối thiểu hóa dữ liệu và kiểm soát sau khi cấp quyền

OS permission là một **cửa kiểm soát kỹ thuật**, không phải giấy phép để thu thập, lưu hoặc gửi toàn bộ dữ liệu có thể đọc được. Quyền camera không có nghĩa app được tự động quay video liên tục; quyền vị trí không có nghĩa gửi lịch sử vị trí lên server khi người dùng không dùng tính năng liên quan.

### 14.1. Các câu hỏi trước khi thu thập dữ liệu

Với mỗi khả năng nhạy cảm, hãy ghi một **data inventory**:

```text
Feature:
    Gắn vị trí giao nhận vào phiếu

Purpose:
    Xác định đúng kho/điểm giao nhận

Minimum data:
    Tọa độ hoặc mã vị trí chỉ khi người dùng xác nhận

Precision:
    Near-by warehouse -> approximate có thể đủ
    Restricted-radius check -> cần accuracy theo nghiệp vụ

Retention:
    Chỉ lưu trường cần thiết, trong thời hạn được công bố

Audience:
    Nhân viên có quyền xem phiếu, backend resource authorization

Offline:
    Nếu lưu local thì account-scope và bảo vệ dữ liệu

Revocation/deletion:
    Dừng thu thập mới; xử lý dữ liệu đã có theo policy yêu cầu
```

**Permission granted ≠ consent cho mọi mục đích xử lý.** Nếu sản phẩm hoặc luật áp dụng yêu cầu một lựa chọn đồng ý riêng, cần thiết kế rõ nó thay vì suy từ một nút OS “Allow”. Không dùng sự đồng ý cho chức năng A để bật tracking cho marketing B.

### 14.2. Thu thập ít nhất có thể

| Nhu cầu | Cách giảm dữ liệu thu thập |
|---|---|
| Quét mã hàng | Chỉ đọc frame đủ để nhận mã; không tự lưu toàn bộ video |
| Chụp ảnh bằng chứng | Chỉ giữ ảnh user xác nhận; xem metadata EXIF/location nếu cần loại bỏ |
| Chọn ảnh từ thư viện | Dùng picker chọn đúng ảnh, không quét mọi albums |
| Tìm kho gần nhất | Dùng approximate location nếu đủ chính xác |
| Xác minh tại cổng kho | Chỉ đo khi user bắt đầu, giới hạn thời gian và số lần lấy mẫu |
| Nhắc đồng bộ thành công | In-app indicator; notification chỉ khi user muốn nhận |
| Kiểm tra thiết bị quét | Chỉ xin Bluetooth/nearby scopes thực sự cần, không tự thu vị trí ngoài mục đích |

Một ảnh JPEG có thể chứa **EXIF GPS/location metadata** ngay cả khi app không tự lấy vị trí. Nếu server chỉ cần hình dạng kiện hàng, cân nhắc loại metadata không cần thiết trước upload theo chính sách. Nhưng đừng vô tình làm hỏng orientation/khả năng hiển thị ảnh: cần pipeline xử lý có kiểm thử.

### 14.3. Thu hồi quyền không tự xóa dữ liệu đã thu thập

Người dùng có thể tắt quyền vị trí hôm nay nhưng app đã lưu tọa độ vào biên bản hôm qua. Hai câu hỏi khác nhau:

1. **Quyền truy cập OS hiện tại:** có được lấy dữ liệu vị trí **mới** không?
2. **Retention/consent/deletion:** có được tiếp tục giữ và dùng bản vị trí **đã thu thập** không?

Không tự kết luận mọi dữ liệu phải xóa ngay chỉ vì app permission bị thu hồi; cũng không dùng câu đó làm lý do giữ mọi thứ mãi. Phải dựa vào **mục đích ban đầu, điều khoản, quy định pháp luật và yêu cầu xóa dữ liệu có thể áp dụng**. Một chức năng “Xóa dữ liệu vị trí đã lưu” cần xử lý DB, attachments, cache, outbox, server và backups theo phạm vi thực, không chỉ đổi biến `locationGranted=false`.

### 14.4. Dữ liệu local và account scope

Nếu nhân viên A đã gắn ảnh vị trí vào phiếu nhưng đăng xuất:

- Không hiển thị dữ liệu protected của A cho tài khoản B.
- Không dùng cache thumbnail A chỉ vì cùng tên file.
- Không đồng bộ outbox A bằng token B.
- Không gửi dữ liệu nhạy cảm trong notification trên màn khóa nếu policy không cho phép.
- Nếu cần giữ offline form khi A đăng nhập lại, dùng persistence/secure storage và retention strategy phù hợp, **không gắn bí mật trong permission metadata**.

OS permission được cấp cho **ứng dụng/process theo mô hình OS**, thường không tự tách cho từng tài khoản backend. App phải tự thực thi **tách danh tính nghiệp vụ**.

### 14.5. Quyền và chính sách công bố

Trước phát hành:

- Kiểm tra **Info.plist usage descriptions**, Android manifest, runtime behavior và privacy disclosures có khớp tính năng thật.
- Kiểm tra các biểu mẫu công bố quyền riêng tư, dữ liệu được thu thập và chính sách của cửa hàng ứng dụng trên **phiên bản quy định hiện hành**.
- Xác minh SDK bên thứ ba không thu thêm dữ liệu trái với giải thích của ứng dụng.
- Với vị trí nền, ảnh, camera, Bluetooth hoặc tài nguyên nhạy cảm, đối chiếu yêu cầu xét duyệt, giới hạn nền tảng và chính sách tổ chức.
- Không khai báo “ứng dụng không thu thập vị trí” nếu một SDK khác đang truyền tọa độ hoặc metadata vị trí.

Những yêu cầu về biểu mẫu, version SDK và cửa hàng ứng dụng có thể thay đổi; **không suy rằng một ví dụ code dùng được tức là bản phát hành sẽ được phê duyệt**.

## 15. Thiết kế Permission/Capability state model có thể kiểm thử

Một kiến trúc hiệu quả đặt **OS state adapters** ở data/platform layer, còn ViewModel/Presenter quyết định thông điệp và hành động UI từ **snapshot hiện tại**. Thao tác xin quyền vẫn cần Activity/scene owner phù hợp.

### 15.1. Không làm mất chiều thông tin

```text
PermissionState (OS):
    NotDetermined / Denied / Restricted / Granted

Scope (per API):
    None / Approximate / Precise
    hoặc SelectedAssets / FullLibrary
    hoặc WhenInUse / Always

Capability:
    ServiceOn / ServiceOff
    HardwareAvailable / HardwareUnavailable
    APIResult: Success / TemporarilyUnavailable / Error

BusinessPermission:
    Authorized(account, resource) / Forbidden / NeedsLogin

UserIntent:
    NotRequestedFeature / WantsToScan / WantsToAttach / WantsLocation
```

Tầng UI hiển thị **hành động có thể thực hiện** khi kết hợp các chiều, nhưng không cần phơi bày mọi enum kỹ thuật cho người dùng. Tránh dùng `if (permissionGranted) startEverything()`: cần scope/capability/intent/biz auth.

### 15.2. Kotlin: hàm thuần quyết định khả năng gắn vị trí

Ví dụ này chỉ phân loại **permission location + service status**; trạng thái `PRECISE_PERMISSION_GRANTED` không có nghĩa GPS đo được tọa độ đủ chính xác cho một bán kính.

```kotlin
enum class LocationFeatureState {
    NEEDS_PERMISSION,
    SERVICE_DISABLED,
    APPROXIMATE_AVAILABLE,
    FINE_PERMISSION_GRANTED
}

fun locationFeatureState(
    scope: AndroidLocationScope,
    serviceEnabled: Boolean
): LocationFeatureState = when {
    scope == AndroidLocationScope.NONE ->
        LocationFeatureState.NEEDS_PERMISSION
    !serviceEnabled ->
        LocationFeatureState.SERVICE_DISABLED
    scope == AndroidLocationScope.APPROXIMATE ->
        LocationFeatureState.APPROXIMATE_AVAILABLE
    else ->
        LocationFeatureState.FINE_PERMISSION_GRANTED
}
```

Ví dụ không có nhánh `restricted` của iOS, không có authorizedAlways, không có `Location.isMock`/độ chính xác của lần đo và không biết yêu cầu nghiệp vụ. Đó là **lý do chọn platform adapter riêng** thay vì cố dùng cùng một enum giản lược cho mọi quyền ở mọi OS.

### 15.3. Unit tests cho điều kiện khả dụng

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class LocationFeatureStateTests {
    @Test
    fun approximateIsNotTreatedAsDenied() {
        assertEquals(
            LocationFeatureState.APPROXIMATE_AVAILABLE,
            locationFeatureState(
                scope = AndroidLocationScope.APPROXIMATE,
                serviceEnabled = true
            )
        )
    }

    @Test
    fun serviceOffDoesNotBecomePermissionDenied() {
        assertEquals(
            LocationFeatureState.SERVICE_DISABLED,
            locationFeatureState(
                scope = AndroidLocationScope.PRECISE,
                serviceEnabled = false
            )
        )
    }

    @Test
    fun noPermissionRequiresPermissionAction() {
        assertEquals(
            LocationFeatureState.NEEDS_PERMISSION,
            locationFeatureState(
                scope = AndroidLocationScope.NONE,
                serviceEnabled = true
            )
        )
    }
}
```

Các test không chứng minh **request location** thực sẽ thành công hoặc user có quyền nghiệp vụ. Integration/device tests phải kiểm tra sensor/provider, app foreground, OS dialog và Settings thật.

### 15.4. State reducer xử lý callback và foreground

```text
UI intent:
    UserTapScan
    UserTapChooseImage
    UserTapAttachLocation
    UserTapOpenSettings

Platform events:
    PermissionSnapshotChanged(snapshot)
    SceneBecameActive
    ActivityResumed
    CapabilityError(reason)

Reducer:
    (currentScreenState, event, OS snapshot)
    -> newScreenState + allowed next action
```

Một số quy tắc nên giữ:

- **Foreground event** chỉ trigger `refresh permission snapshot`, không trigger `request permission`.
- **OS grant callback** chỉ cập nhật state; camera chỉ chạy nếu **user intent và screen owner vẫn hợp lệ**.
- **User chose fallback** không được khởi động lại permission prompt.
- **Restricted/denied** không bị biến thành `Granted` bởi một cờ preference cũ.
- **Scope changes** phải invalidate dữ liệu đang phụ thuộc quyền đọc trực tiếp nguồn OS, nhưng không tự xóa các bản import bền vững trái retention policy.
- **Capability failure** có thể xuất hiện dù OS grant đúng; UI phải có error branch khác.

### 15.5. Bảo đảm nguồn dữ liệu giữa Settings và UI

```mermaid
flowchart TD
    USER["Người dùng bấm tính năng"] --> INTENT["Feature intent"]
    INTENT --> QUERY["Platform permission adapter"]
    RESUME["App/scene trở lại active"] --> QUERY
    QUERY --> SNAP["Permission + scope snapshot"]
    SNAP --> CAP["Kiểm tra service/hardware availability"]
    CAP --> BIZ["Backend/account authorization gate"]
    BIZ --> CHOICE{"Có thể thực hiện?"}
    CHOICE -->|"Có"| USE["Gọi camera/location/photos API"]
    CHOICE -->|"Cấp giới hạn"| LIMITED["Phương án reduced/scope-limited"]
    CHOICE -->|"Không"| FALLBACK["Giải thích + fallback"]
    FALLBACK --> SETTINGS["User-initiated Settings"]
    USE --> ERROR{"Runtime capability failure?"}
    ERROR -->|"Có"| QUERY
    ERROR -->|"Không"| RESULT["Chỉ lưu dữ liệu người dùng xác nhận"]
```

Sơ đồ là **tư duy kiến trúc**: không phải tác vụ nào cũng cần backend authorization trước khi dùng camera, nhưng khi thao tác đưa dữ liệu vào tài nguyên nghiệp vụ, cổng quyền tài khoản phải được thực hiện ở điểm cần thiết. Không tự gọi backend mỗi lần người dùng mở camera nếu workflow không yêu cầu; bảo đảm **không thu thập/gửi dữ liệu trái mục đích**.

## 16. Các tình huống cần phân biệt khi phân tích lỗi

| Tín hiệu | Diễn giải có thể đúng | Điều không nên làm |
|---|---|---|
| Android `PERMISSION_DENIED` | App chưa có quyền cụ thể ở thời điểm check | Kết luận user bấm “Never ask” |
| Android `shouldShowRequestPermissionRationale=false` | Không đủ ngữ cảnh để suy lý do | Gắn `permanentlyDenied=true` tuyệt đối |
| iOS `.restricted` | Thiết bị/policy chặn | Cố request lại 10 lần |
| iOS `.limited` Photos | Chỉ đọc tập asset được chọn | Coi là không có quyền hoặc được toàn quyền |
| Android coarse/ iOS reduced | Được cấp vị trí ít chính xác | Gọi GPS kết quả “đã xác minh 100 m” |
| Camera permission granted nhưng capture fail | Camera bận, hardware/OS interruption, hoặc lỗi khác | Bắt user xin lại camera vô hạn |
| Location granted nhưng services off | Hệ thống đang tắt khả năng location | Xin lại permission như giải pháp duy nhất |
| Photo Picker trả null | User hủy chọn hoặc không chọn | Gắn nhãn PermissionDenied |
| OS trả settings intent/open success | Chỉ mở được trang cài đặt | Đánh dấu permission granted ngay |
| App quay lại foreground | Có cơ hội re-query permission | Mở OS prompt tự động |
| Backend trả `401` | Cần xử lý session/credential | Yêu cầu quyền camera |
| Backend trả `403` | Thiếu quyền nghiệp vụ | Hướng dẫn user bật location để vượt |
| SDK đọc image URI thất bại | File/provider/permission có thể thay đổi | Xóa cả phiếu đã lưu |
| Notifications không xuất hiện | Permission/channel/OS Focus/network/push delivery | Tin đã gửi thông báo nên sync hoàn tất |

Trình tự chẩn đoán gợi ý:

```text
1. User intent có còn không?
2. Permission trạng thái hiện tại?
3. Scope/accuracy có đủ cho chức năng không?
4. Service/hardware có sẵn không?
5. API thực tế trả lỗi gì?
6. Account/backend có quyền tài nguyên không?
7. Dữ liệu đã commit cục bộ chưa?
8. Có phương án fallback và retry an toàn không?
```

Một exception kỹ thuật chỉ nên được map thành **thông điệp đúng ngữ cảnh** và một hành động hợp lệ; không đưa raw stack trace, file path cá nhân, vị trí chính xác hoặc token vào UI/log analytics.

## 17. Ma trận kiểm thử: denied, revoked, limited và Settings

Một permission flow chạy đúng với một lần bấm **Cho phép** chưa chứng minh khả năng phục hồi. Cần kiểm tra **ít nhất bốn loại sự kiện**: user từ chối, OS trả quyền giới hạn, user thu hồi trong Settings và capability fail dù vẫn có permission. Unit tests kiểm tra state mapping; integration/device tests kiểm tra dialog, lifecycle và UI thực.

### 17.1. Nhóm xin quyền và từ chối

| Mã | Tình huống | Hậu điều kiện cần chứng minh |
|---|---|---|
| PERM-01 | Lần đầu user mở màn danh sách | Không xin camera/location trước khi user chọn tính năng |
| PERM-02 | User nhấn Quét mã, chưa có camera permission | Hiện giải thích và OS dialog theo hành động hợp lệ |
| PERM-03 | User bấm Deny camera | Camera không tự mở, có nút nhập mã thủ công |
| PERM-04 | User từ chối rồi mở lại màn | Không tự hiện permission prompt mỗi lần vào |
| PERM-05 | Android rationale trả `true` | App giải thích tác dụng thực trước request lại |
| PERM-06 | Android rationale trả `false` lần đầu | Không tự dán nhãn permanently denied |
| PERM-07 | Android runtime request callback bị hủy/denied | UI đọc lại OS, không giữ `granted=true` cũ |
| PERM-08 | iOS camera `.notDetermined` | Xin sau user action, có usage description đúng |
| PERM-09 | iOS camera `.denied` | Fallback + Settings, không giả prompt sẽ lại xuất hiện |
| PERM-10 | iOS camera `.restricted` | Hiện thông điệp bị giới hạn, không spam request |
| PERM-11 | Camera granted nhưng user bấm Nhập tay | Không bắt buộc quét, không tự bật camera |
| PERM-12 | User từ chối notifications | In-app inbox/trạng thái phiếu vẫn hoạt động |

### 17.2. Nhóm Settings, thu hồi và vòng đời

| Mã | Tình huống | Hậu điều kiện cần chứng minh |
|---|---|---|
| PERM-13 | User bấm Mở Cài đặt trên Android | Mở app detail settings qua public intent, không sửa permission hộ user |
| PERM-14 | Android trả lại từ Settings không thay đổi | UI vẫn denied, không tự coi granted |
| PERM-15 | Android user cấp camera trong Settings | OnResume re-query, UI phản ánh permission mới |
| PERM-16 | Android user thu hồi camera trong Settings | Scan session ngừng theo lifecycle/error, không dùng cờ cũ |
| PERM-17 | Android Activity recreation sau dialog | Không mất request result hoặc gây request lặp |
| PERM-18 | Android permission auto-reset sau ít dùng | Mở lại feature phát hiện thiếu permission |
| PERM-19 | Android one-time permission hết hiệu lực | Không tin granted forever, re-check trước dùng |
| PERM-20 | iOS mở app Settings, user không đổi quyền | Quay lại scene active vẫn denied |
| PERM-21 | iOS user đổi Camera denied → allowed | Scene active re-query, không auto-capture |
| PERM-22 | iOS user đổi allowed → denied | Camera UI chuyển fallback khi cần, không crash |
| PERM-23 | App bị kill trong khi Settings mở | Cold start dựng lại OS state đúng |
| PERM-24 | iPad hai scenes cùng dùng location screen | Không dùng snapshot stale, không điều hướng nhầm scene |

### 17.3. Nhóm quyền giới hạn và khả năng hệ thống

| Mã | Tình huống | Hậu điều kiện cần chứng minh |
|---|---|---|
| PERM-25 | Android chỉ cấp coarse location | UI hiển thị vị trí gần đúng, không coi denied |
| PERM-26 | Android user cấp fine location | UI biết scope fine nhưng vẫn kiểm tra accuracy thực |
| PERM-27 | Android cấp precise sau đó đổi approximate | App đọc lại scope, cập nhật tính năng phù hợp |
| PERM-28 | Android location permission granted, service off | Hiện dịch vụ tắt, không request permission lặp |
| PERM-29 | Android location coarse nhưng nghiệp vụ cần ngưỡng nhỏ | Không xác nhận geofence giả, có lựa chọn tiếp theo |
| PERM-30 | iOS When In Use + reduced accuracy | Tách authorization và accuracy, hiện nhãn gần đúng |
| PERM-31 | iOS When In Use + full accuracy | Cho thử location acquisition, không hứa GPS chính xác tuyệt đối |
| PERM-32 | iOS temporary precise request không được cấp | Chức năng dùng fallback, không tự xin lại liên tục |
| PERM-33 | iOS `.authorizedAlways` nhưng background OS chặn | Không hứa location stream vô hạn |
| PERM-34 | iOS `.restricted` do policy thiết bị | Không bảo user đơn giản bật permission được trong Settings |
| PERM-35 | Android Photo Picker user chọn một ảnh | Truy cập đúng URI được cấp, không xin toàn thư viện |
| PERM-36 | Android Photo Picker user hủy | Không báo permission denied hoặc xóa form |
| PERM-37 | Android selected photos permission chỉ một phần | App không liệt kê asset ngoài tập được phép |
| PERM-38 | Android user bỏ một ảnh khỏi tập được cấp | Đọc lại bị chặn hợp lý, cho user chọn lại |
| PERM-39 | iOS PHPhotoLibrary `.limited` | Hiện selected-only, không gộp với denied |
| PERM-40 | iOS user mở rộng tập ảnh Limited | Quyền vẫn limited nếu OS trả limited; chỉ asset mới được truy cập |

### 17.4. Nhóm SDK, permission errors và dữ liệu

| Mã | Tình huống | Hậu điều kiện cần chứng minh |
|---|---|---|
| PERM-41 | iOS PhotosPicker user không chọn ảnh | Không coi là lỗi permission; màn form vẫn bình thường |
| PERM-42 | iOS PhotosPicker trả item rồi load lỗi | Bắt lỗi nguồn/file, không hứa ảnh đã lưu |
| PERM-43 | iOS Photo Library add-only | Không tự coi app có quyền đọc toàn thư viện |
| PERM-44 | Android App có POST_NOTIFICATIONS granted nhưng channel off | Không hứa banner/sound hoặc sync hoàn tất |
| PERM-45 | iOS notifications `.provisional` | UI không gộp với hoàn toàn authorized theo UX policy |
| PERM-46 | Camera permission granted nhưng camera busy | Hiện lỗi resource, không tự xin lại quyền |
| PERM-47 | Camera hardware không có trên thiết bị | Fallback nhập tay, không hiển thị loop dialog |
| PERM-48 | Location permission granted nhưng provider timeout | Phân biệt capability error với permission denial |
| PERM-49 | Camera bị thu hồi giữa session | Ngừng/giải phóng camera, xử lý lỗi an toàn |
| PERM-50 | App không có microphone permission | Không tự thu âm, video flow có quy tắc riêng |
| PERM-51 | App khi background dùng location While In Use | Không tự thu vị trí nền trái scope |
| PERM-52 | Worker đồng bộ phiếu local không cần vị trí | Không đòi background location vô lý |

### 17.5. Nhóm UX, bảo mật và phân quyền tài khoản

| Mã | Tình huống | Hậu điều kiện cần chứng minh |
|---|---|---|
| PERM-53 | User từ chối camera, chọn nhập tay | Lưu phiếu bình thường theo quyền nghiệp vụ |
| PERM-54 | Account B không có quyền tạo phiếu dù OS cấp camera | Backend 403 được xử lý độc lập |
| PERM-55 | User đổi account A → B sau request location | Result A không được đính vào phiếu B |
| PERM-56 | Permission result đến sau user chuyển screen | Chỉ cập nhật snapshot, không ép navigation cũ |
| PERM-57 | User tăng font lên rất lớn | Nút lựa chọn/fallback/Settings không bị mất |
| PERM-58 | TalkBack/VoiceOver đọc trạng thái hạn chế | Đầy đủ chữ/role/hướng dẫn, không chỉ màu/icon |
| PERM-59 | Log lỗi camera/location | Không chứa tọa độ, ảnh, raw token hoặc PII không cần thiết |
| PERM-60 | User thu hồi quyền vị trí | Dừng thu thập mới; retention của vị trí cũ theo policy |
| PERM-61 | App request ảnh nhưng server đòi permission khác | Không tự xin quyền mới chỉ vì server error không liên quan |
| PERM-62 | User xóa dữ liệu vị trí theo yêu cầu | Xử lý bản local, cache, outbox và server theo phạm vi |
| PERM-63 | Offline chưa có mạng nhưng permission được cấp | Không hiểu là API nghiệp vụ đã authorized |
| PERM-64 | App Release và SDK bên thứ ba | Manifest/usage description/privacy disclosures khớp hành vi thật |

### 17.6. Kiểm thử thực tế: đừng chỉ mock granted=true

Unit tests có thể chứng minh `locationFeatureState(APPROXIMATE,true)` trả trạng thái đúng, nhưng không chứng minh user thật thấy system permission dialog. Trong **instrumentation/UI tests** cần:

- Khởi động trên **app fresh install** và một bản đã deny quyền.
- Dùng cấp phát/revoke quyền qua cơ chế test framework hoặc thao tác Settings của thiết bị; không phụ thuộc việc framework có thể tự click một permission dialog trên mọi OS.
- Trên Android kiểm tra **API level/target SDK** và behavior one-time/approximate/selected photos.
- Trên iOS kiểm tra `Info.plist` usage descriptions, `.limited` Photo Library, `.restricted` khi môi trường test có thể mô phỏng, scene lifecycle.
- Kiểm thử với **thiết bị thật** cho camera/location accuracy, vì simulator có thể dùng vị trí giả và không đại diện mọi phần cứng.
- Kiểm thử giao diện với font lớn, VoiceOver/TalkBack và màn hình nhiều cửa sổ.
- Với tests thay quyền, xác nhận **request side effects không tự chạy lại** khi Activity/scene foreground.

### 17.7. Integration test luồng trả về từ Settings

```text
Arrange:
    camera permission = DENIED
    màn Scan hiển thị fallback

Act:
    user bấm Mở Cài đặt
    ứng dụng background
    test setup/user bật CAMERA trong OS Settings
    ứng dụng foreground

Assert:
    permissionRepository đọc lại GRANTED từ OS
    UI cập nhật trạng thái
    không gọi camera.start() tự động nếu user không bấm quét
    khi user bấm Quét lại:
        capability/hardware được kiểm tra
        camera owner bắt đầu session nếu hợp lệ
```

Chạy thêm nhánh **user vào Settings nhưng không đổi**, nhánh **thu hồi quyền từ GRANTED** và nhánh **process bị kill trong lúc Settings mở**. Một test chỉ xác minh `startActivity(settingsIntent)` không thể chứng minh quyền đã được cấp.

### 17.8. Kiểm thử race một cách quyết định

Để test callback đến muộn, dùng một fake permission adapter có completion điều khiển được:

```text
T0: Screen A request permission; giữ result chưa trả
T1: navigate Screen B
T2: fake adapter trả Granted cho request A

Assert:
    permission snapshot cập nhật nếu còn hợp lệ
    Screen B không bị điều hướng ngược về A
    camera không tự mở
```

Không dựa vào `sleep(0.3)` và may mắn OS trả callback chậm. Với race đổi tài khoản, thay session generation/account scope trước khi thả callback; assert không có dữ liệu nhạy cảm của A được đính vào phiếu B.

### 17.9. Kiểm thử offline và dữ liệu đã có

Nếu user đã chụp ảnh và commit vào form local trước khi thu hồi quyền camera, việc thu hồi quyền **không tự rollback transaction đã commit**. Test:

```text
Given:
    Form A đã lưu ảnh gốc vào app-private persistent storage
    Outbox operation chưa gửi do offline

When:
    User tắt camera permission trong Settings

Then:
    App không capture ảnh mới bằng camera
    Không xóa ảnh gốc/outbox chỉ vì permission thay đổi
    Vẫn hiển thị form theo access/retention policy
    Sync operation không tự yêu cầu camera permission
```

**Dữ liệu đã thu thập có thể chịu các nghĩa vụ xóa/hạn chế khác** theo chính sách riêng. Test này chỉ chứng minh không **mất dữ liệu nghiệp vụ vô ý** vì một toggle permission.

## 18. Bài thực hành: quyền truy cập trong ứng dụng Kiểm Kê Nhanh

### 18.1. Bối cảnh và các giả định cố định

Nhóm đang xây app **Kiểm Kê Nhanh** cho Android và iOS. Có bốn tính năng:

1. **Quét mã hàng** bằng camera; nếu không có camera, cho **nhập mã thủ công**.
2. **Đính 1–3 ảnh bằng chứng**; ưu tiên **system Photo Picker/PhotosPicker** để người dùng chọn ảnh, không cần duyệt toàn thư viện.
3. **Xác minh vị trí** cho một số giao nhận. Quy trình đặc thù yêu cầu điểm đo có độ chính xác phù hợp để đối chiếu vùng bán kính **100 m**; nếu chưa đủ, chuyển sang **xác minh thủ công có người duyệt**, không tự cho qua.
4. **Thông báo kết quả đồng bộ**; nếu user từ chối notifications, trạng thái vẫn xem được trong danh sách/in-app inbox.

Phiếu đã lưu được ghi vào **database + outbox trong cùng transaction**, ảnh bằng chứng được import vào file bền vững theo chính sách và có metadata trong DB. Quyền backend quyết định tài khoản được xem/sửa phiếu; OS permissions chỉ kiểm soát camera/photos/location/notifications. Ứng dụng không được gửi vị trí hoặc ảnh khi không có mục đích đã được giải thích/đồng ý phù hợp.

Với các tình huống dưới đây, **mỗi nhánh là một ca độc lập** xuất phát từ dữ kiện cần thiết của nhánh đó. Không cộng dồn trạng thái grant/revoke, thay account hoặc kết quả của nhánh này sang nhánh khác.

### 18.2. Nhánh A — Người dùng từ chối camera rồi mở Settings

```text
09:00: User mở app lần đầu, chưa có camera permission.
09:01: User bấm "Quét mã".
09:01: App giải thích lý do; OS prompt mở theo API.
09:02: User chọn "Không cho phép".
09:03: User chọn "Nhập mã bằng tay", nhập SP-001.
09:04: User bấm Lưu; local DB + outbox commit thành công.
09:10: User bấm "Mở Cài đặt", mở App Settings.
09:11: User cấp camera permission.
09:12: User quay về app, chưa bấm lại "Quét mã".
```

Câu hỏi:

1. Ở 09:02, UI cần hiển thị gì và nên tránh hành động nào?
2. Phiếu đã commit lúc 09:04 có bị ảnh hưởng bởi camera denial không?
3. Sau Settings lúc 09:12, app phải thực hiện bước nào trước tiên?
4. Có được **tự mở camera** ngay khi `onResume`/`scenePhase.active` không?
5. Nếu user quay về mà **không cấp quyền**, UX thay đổi thế nào?
6. Nếu OS cấp quyền nhưng phần cứng camera đang bị app khác giữ, đây là lỗi gì?

### 18.3. Nhánh B — Vị trí gần đúng chưa đủ xác minh

Nhân viên đang giao kiện hàng tại cổng kho. App cần xác minh **bán kính 100 m** theo quy tắc nghiệp vụ; OS chỉ cấp **Android Approximate/Coarse** hoặc **iOS Reduced Accuracy**.

```text
Permission:
    location authorized in foreground
    scope = approximate / reduced
Device:
    location services = enabled
Business:
    verification radius = 100 m
Result:
    không được bảo đảm đủ độ chính xác
```

Câu hỏi:

1. Có coi là `Denied` không? Vì sao?
2. Có được hiển thị “Đã xác minh đúng cổng kho” ngay không?
3. Trên Android, cần phân biệt `coarse` và `fine` thế nào?
4. Trên iOS, `authorizationStatus` và `accuracyAuthorization` khác nhau ra sao?
5. Nếu user không muốn cấp precise, phương án hợp lệ nào còn lại?
6. Nếu sau khi user cấp precise mà GPS trả `horizontalAccuracy` quá kém, có được xác nhận không?

### 18.4. Nhánh C — Ảnh được chọn và sau đó bị giảm phạm vi truy cập

Nhân viên chọn **2 trong 5 ảnh** để đính vào phiếu. App cần xem lại ảnh sau khi offline. Trong biến thể dùng Photo Picker, user chọn hai URI/items. Trong biến thể dùng Photo Library trực tiếp, OS cấp quyền **selected/limited** cho hai ảnh; không cấp toàn thư viện. Sau đó user vào Settings và gỡ một ảnh khỏi tập được phép.

Câu hỏi:

1. Có cần xin quyền xem **toàn bộ 5 ảnh** nếu chỉ đính 2 ảnh không?
2. `Limited` có phải `Denied` không? App được phép đọc ảnh thứ ba không?
3. User hủy Photo Picker thì trạng thái nào đúng?
4. Nếu ảnh bên ngoài đã bị gỡ quyền, app nên làm gì khi cố đọc lại nguồn?
5. Để ảnh được xem offline sau khi đã đính, khi nào cần copy/import vào app storage bền vững?
6. Khi user yêu cầu **xóa ảnh đã đính**, chỉ thu hồi Photos permission có đủ không?

### 18.5. Nhánh D — Quyền bị thu hồi trong lúc app rời foreground

Giả định camera đã được cấp, user đang quét trên màn A. User chuyển sang Settings, **thu hồi quyền camera**, rồi quay lại. Trong một lần khác của **cùng kiểu kiểm thử độc lập**, user giữ quyền location nhưng **tắt dịch vụ vị trí toàn hệ thống**.

Câu hỏi:

1. Màn A phải làm gì với camera session khi background/foreground?
2. App có nên tin `cameraGranted=true` lưu trong ViewModel từ trước?
3. Nếu OS API vẫn trả camera error sau permission re-check, cần phân loại nguyên nhân thế nào?
4. Khi location permission vẫn granted nhưng services disabled, có nên xin lại permission không?
5. Nếu camera callback cũ đến khi user đã mở màn B, có được điều hướng B về A?
6. Nếu app bị kill ở Settings, cold start xác định quyền từ đâu?

### 18.6. Nhánh E — Thông báo, tài khoản và riêng tư

Nhân viên A từ chối notifications, sau đó lưu phiếu offline thành công. User B đăng nhập cùng thiết bị; OS camera permission vẫn granted cho ứng dụng, nhưng **B không có quyền backend đối với phiếu A**.

Câu hỏi:

1. App có được báo không thể lưu phiếu chỉ vì notifications bị deny không?
2. Trạng thái pending/synced sẽ hiển thị ở đâu nếu không có push?
3. OS camera grant cho ứng dụng có tự trao quyền đọc phiếu A cho B không?
4. Cache ảnh và outbox của A phải được xử lý thế nào khi sang B?
5. Một callback lấy vị trí do A yêu cầu đến sau khi B login có được đính vào phiếu B không?

### 18.7. Yêu cầu thực hiện

1. Lập bảng **permission/capability/business authorization** cho bốn tính năng.
2. Vẽ state machine có **NotDetermined, Denied, Restricted, Granted, Limited, Revoked, Settings** và phân biệt OS-specific scopes.
3. Thiết kế thông điệp UX cho **camera denied** có fallback nhập mã.
4. Viết pseudocode Android `onResume` chỉ re-query permission, **không tự mở OS dialog**.
5. Viết SwiftUI `scenePhase` kiểm tra lại Core Location và camera sau khi user quay từ Settings.
6. Giải thích vì sao approximate/reduced permission không chứng minh độ chính xác kết quả GPS.
7. Chọn Android Photo Picker/iOS PhotosPicker hoặc direct library access cho từng biến thể, giải thích quyền tối thiểu.
8. Định nghĩa đường lưu ảnh **đã được người dùng xác nhận**, khác với quyền truy cập nguồn ảnh tạm.
9. Thiết kế callback đến muộn dùng request owner/generation để tránh điều hướng hoặc rò dữ liệu A/B.
10. Phân biệt `PermissionDenied`, `ServiceDisabled`, `Restricted`, `NoHardware`, `SourceUnavailable`, `BackendForbidden`.
11. Thiết kế nút Mở Cài đặt từ **hành động người dùng**, và trường hợp user quay lại không thay đổi gì.
12. Đề xuất **3 unit tests, 3 integration tests và 6 device/UI tests** bao phủ denial, Settings grant/revoke, selected photos, precise/approximate, process death, accessibility và account switch.

### 18.8. Gợi ý tự đối chiếu — Nhánh A

- **09:02:** trạng thái denied; hiển thị “Camera chưa được cấp”, nút **Nhập mã bằng tay**, có thể giải thích đường Settings. Không mở permission dialog liên tục.
- **09:04:** local DB + outbox đã commit thành công ⇒ **Đã lưu trên thiết bị — Chờ đồng bộ**; camera denial **không** xóa operation.
- **09:12:** khi quay lại, đọc permission qua OS API; nếu mới granted, UI cập nhật, **không tự mở scanner** vì user chưa bấm lại.
- Nếu không đổi quyền, tiếp tục hiển thị fallback. Nếu camera granted nhưng busy, báo **resource unavailable/interruption**, không gọi là user denied.

### 18.9. Gợi ý tự đối chiếu — Nhánh B

- Android coarse hoặc iOS reduced là **quyền được cấp có phạm vi giới hạn**, không phải không có quyền.
- **Không** tự đóng dấu “trong bán kính 100 m” chỉ từ permission status.
- Nếu nghiệp vụ cần precise, giải thích mục đích và yêu cầu nâng accuracy **đúng API/ngữ cảnh**, không liên tục.
- Nếu user từ chối, chuyển sang xác minh thủ công có người duyệt khi policy cho phép.
- Kể cả khi được cấp fine/full, phải xem **độ chính xác thực của lần đo** và dữ liệu/giới hạn thiết bị; quyền không bằng số liệu đo.

### 18.10. Gợi ý tự đối chiếu — Nhánh C

- Nếu chỉ chọn 2 ảnh, dùng Photo Picker/PhotosPicker thường **không cần quyền toàn thư viện**.
- `Limited` cho phép đúng tập được chọn, không cho liệt kê/truy cập những ảnh khác.
- User hủy picker: `NoSelection`, không phải `PermissionDenied`.
- Nếu nguồn ảnh bị thu hồi, xử lý **SourceUnavailable/PermissionChanged**; mời user chọn lại hoặc dùng bản đã import hợp lệ.
- Với ảnh bằng chứng cần xem offline, sau user xác nhận có thể **copy/import** vào app file bền vững + DB metadata theo retention/privacy policy. Điều này khác việc giữ URI hệ thống mãi mãi.
- Thu hồi Photos permission không tự xóa bản copy đã đính; nếu user yêu cầu xóa dữ liệu, thực hiện deletion workflow theo chính sách.

### 18.11. Gợi ý tự đối chiếu — Nhánh D và E

**Nhánh D:** khi chuyển background, dừng/pause camera theo lifecycle. Khi trở lại, re-query OS permission và khả năng hardware; lỗi camera khác permission denied. Nếu location service off nhưng app permission còn granted, hướng dẫn dịch vụ vị trí, không xin permission lặp. Callback cũ phải tôn trọng screen owner và session generation; cold start không tin cờ RAM.

**Nhánh E:** từ chối notifications không ảnh hưởng local DB commit; dùng **in-app inbox/list state**. Quyền OS thuộc app không thay thế server authorization; tài khoản B không được xem/gửi dữ liệu A. Callback location A đến muộn không được gắn vào phiếu B. Cache, outbox và dữ liệu protected có scope/retention policy riêng.

### 18.12. Các phép thử đề xuất

**Unit tests:**

1. `APPROXIMATE` + service enabled → `APPROXIMATE_AVAILABLE`, không phải Denied.
2. `PRECISE` + service disabled → `SERVICE_DISABLED`, không phải PermissionDenied.
3. Fake permission callback Granted đến sau screen/account switch → **không kích hoạt camera** hoặc đính kết quả cho account mới.

**Integration tests:**

1. Android Activity Result permission denial → ViewModel hiển thị fallback; không gọi camera API.
2. iOS Photos Limited → chọn lại/tập asset bị thay đổi; UI xử lý source unavailable và không đọc asset ngoài scope.
3. DB/outbox phiếu đã commit không bị xóa khi OS camera permission bị thu hồi hoặc notification bị deny.

**Device/UI tests:**

1. Android fresh install: denied → nhập tay; không prompt lặp khi mở màn.
2. Android Settings: denied → granted → quay lại; app chỉ re-query, không auto-start camera.
3. Android Approximate location: tính năng cần chính xác phải báo giới hạn.
4. iOS When In Use + Reduced Accuracy: UX và temporary precise flow theo policy.
5. iOS PhotosPicker cancel/Photos Limited: nhãn đúng và không đòi full library.
6. Android/iOS process death, đổi account và VoiceOver/TalkBack: không phục hồi grant giả, không lộ dữ liệu, nút fallback/Settings vẫn tiếp cận được.

**Lưu ý kiểm thử:** các OS permission dialogs và trạng thái restricted/partial không luôn dễ tự động hóa trên mọi simulator/API. Ghi rõ test nào dùng fake để kiểm tra mapper, test nào bắt buộc chạy thiết bị thực và test nào cần một cấu hình MDM/OS policy phù hợp. Không coi mock unit test là bằng chứng đã kiểm thử trải nghiệm Settings thực.

## 19. Checklist phát hành: từ quyền hệ thống đến UX và dữ liệu

Trước khi phát hành một ứng dụng di động có camera, ảnh, location, notifications hoặc kết nối thiết bị, dùng checklist sau để đối chiếu **hành vi hiện tại**, thay vì chỉ nhìn manifest/Info.plist.

1. **Mục đích rõ:** mỗi quyền được yêu cầu để làm chức năng cụ thể nào? Có cần trong mọi phiên không?
2. **Quyền tối thiểu:** có thể dùng Photo Picker, nhập mã thủ công hoặc chọn kho mà không xin quyền rộng không?
3. **Đúng thời điểm:** chỉ request khi user chủ động dùng tính năng, không ép ở splash/onboarding vô cớ.
4. **Có giải thích trung thực:** pre-permission rationale mô tả dữ liệu và giá trị, không giả giao diện OS.
5. **Từ chối là nhánh hợp lệ:** camera denied không khóa mọi màn; có fallback nếu nghiệp vụ cho phép.
6. **Không spam dialog:** không gọi request trong `onResume`, `scenePhase.active` hay mỗi lần Compose recompose.
7. **Android rationale đúng:** không dùng `shouldShowRequestPermissionRationale=false` làm bằng chứng tuyệt đối của permanent denial.
8. **iOS denied/restricted đúng:** dùng Settings/fallback; restricted không mặc định giải quyết được bằng cách bấm lại.
9. **Limited/scope riêng:** iOS Photos `.limited`, Android selected photos, approximate location không bị gộp với denied.
10. **Time scope riêng:** When In Use, one-time và Always/background không bị gộp với accuracy.
11. **Camera không phải location:** loại permission phải khớp capability; không xin location để chụp ảnh thông thường nếu không có yêu cầu thật.
12. **OS service khác permission:** location service tắt được xử lý khác location permission bị từ chối.
13. **Hardware/capability errors:** granted camera vẫn có thể busy/absent/interrupted; có đường lỗi riêng.
14. **Settings mở theo user action:** dùng public Android intent/`UIApplication.openSettingsURLString`, không dùng hidden deep links.
15. **Quay lại Settings phải re-query:** không suy đã được cấp chỉ từ kết quả `startActivity`/`open`.
16. **Android auto-reset/one-time:** không giữ `grantedForever` trong preferences; kiểm tra lại khi cần.
17. **iOS scene/Android Activity lifecycle:** foreground re-query; không tự thực hiện sensitive action cũ.
18. **Callback đến muộn:** account/session/screen generation ngăn điều hướng hoặc gắn dữ liệu sai người dùng.
19. **Privacy state tách biệt:** OS permission không thay thế consent, retention, quyền backend và quyền xóa dữ liệu.
20. **Không “mượn” quyền:** quyền app được cấp không cho phép tài khoản B đọc dữ liệu A.
21. **Ảnh chọn lọc:** khi asset bị gỡ khỏi tập được phép, đọc lại có thể fail; không vượt scope.
22. **Photo Picker cancel:** không hiển thị “Bạn từ chối toàn bộ thư viện” khi chỉ hủy chọn ảnh.
23. **Offline import rõ ràng:** ảnh đã được user đính phải persist theo contract, không chỉ giữ URI hoặc cache tạm.
24. **Không xóa dữ liệu ngoài ý muốn:** thu hồi camera không xóa phiếu/outbox đã commit; yêu cầu xóa dữ liệu cần workflow riêng.
25. **Độ chính xác thực:** precise/fine permission không chứng minh điểm GPS đạt chuẩn nghiệm thu.
26. **Quyền nền có cơ sở:** không xin Always/background nếu chỉ cần foreground; có retention và policy rõ.
27. **Notifications không là source of truth:** quyền thông báo bị tắt không được làm mất trạng thái đồng bộ trong app.
28. **Manifest và plist đúng:** permissions, usage descriptions, background modes và SDK target phù hợp với chức năng thật.
29. **SDK bên thứ ba được kiểm tra:** không phát sinh tracking hay dùng quyền ngoài mục đích công bố.
30. **Bảo mật log:** không ghi token, tọa độ chính xác, ảnh, signed URI hoặc thông tin nhạy cảm trong lỗi.
31. **UI tiếp cận được:** nhãn bằng chữ, font lớn, TalkBack/VoiceOver, focus và các nút fallback/Settings hoạt động.
32. **Test từ chối/thu hồi/giới hạn:** không chỉ test happy path Granted mà phải chạy các ca Settings/one-time/limited.
33. **Kiểm thử device thật:** camera interruptions, location service/accuracy, các trang Settings và selected media.
34. **API policy hiện hành:** kiểm tra tài liệu Android/iOS theo min/target SDK và quy định store mới nhất trước release.

### 19.1. Tài liệu nền tảng nên đối chiếu khi triển khai

Để cập nhật các khác biệt theo phiên bản OS, hãy ưu tiên **tài liệu chính thức** và thử trên deployment target thật:

| Chủ đề | Tài liệu/API chính thức cần tra |
|---|---|
| Android runtime permissions | Android Developers — *Request app permissions*; `ContextCompat.checkSelfPermission` |
| Android permission UX và rationale | Android Developers — *Permissions best practices*; `shouldShowRequestPermissionRationale` |
| Android selected photos / Photo Picker | Android Developers — *Photo Picker*, *Grant partial access to photos and videos* |
| Android location accuracy/background | Android Developers — *Location permissions*, *Approximate location*, *Background location* |
| Android notification permission | Android Developers — *Notification runtime permission* |
| iOS location and accuracy | Apple Developer Documentation — *Core Location*, `CLLocationManager`, `CLAccuracyAuthorization` |
| iOS Photo Library / Limited | Apple Developer Documentation — `PHPhotoLibrary`, `PHAuthorizationStatus`, `PhotosPicker` |
| iOS camera permission | Apple Developer Documentation — `AVCaptureDevice.authorizationStatus(for:)`, `requestAccess(for:)` |
| iOS foreground/settings | Apple Developer Documentation — `scenePhase`, `UIApplication.openSettingsURLString` |
| App review/privacy | Android Google Play policies; Apple App Review Guidelines và privacy disclosures |

Danh sách này là **định hướng tra cứu theo tên công nghệ**, không tuyên bố mọi phiên bản SDK hỗ trợ cùng một API. Các yêu cầu của platform/store có thể đổi; kiểm chứng minSdk, targetSdk, deployment target, thiết bị và chính sách trước khi phát hành.

## 20. Tổng kết

Xử lý quyền truy cập trên mobile không kết thúc khi user nhấn **Allow** hoặc **Deny**. App phải nhận diện được **không được cấp, bị hạn chế bởi thiết bị, được cấp một phần, được cấp tạm thời, bị thu hồi hoặc quyền vẫn được cấp nhưng dịch vụ/phần cứng không khả dụng**. Trên Android, dùng runtime permission APIs và Activity Result, quan sát lại trạng thái khi foreground; trên iOS, dùng Core Location, Photos/PhotosPicker, AVFoundation và scene lifecycle, mở Settings bằng public API khi người dùng chủ động chọn.

**Nguyên tắc cần nhớ:** **Xin ít quyền nhất, đúng lúc cần; tôn trọng từ chối; dùng được quyền có phạm vi giới hạn khi đáp ứng nghiệp vụ; đọc lại sau Settings; bắt lỗi khi quyền/capability thay đổi; và luôn tách permission hệ thống khỏi consent, dữ liệu đã lưu và quyền tài khoản.** Một ứng dụng đáng tin phải tiếp tục được công việc khi có fallback hợp lệ, đồng thời không lách lựa chọn riêng tư hay báo thành công cho thao tác mà dữ liệu/quyền thực tế chưa cho phép.







