# Kiểm thử từng trạng thái quyền trên thiết bị thật

> **Chương:** Quyền và riêng tư  
> **Phạm vi:** Xây dựng chiến lược kiểm thử quyền truy cập và quyền riêng tư trên thiết bị Android/iOS thật; hiểu các trạng thái do hệ điều hành quyết định, hành vi ứng dụng sau khi người dùng thay đổi quyền, điều kiện khác nhau theo phiên bản OS và cách thu thập bằng chứng. Liên hệ camera, microphone, vị trí, ảnh, thông báo, tệp, dữ liệu ngoại tuyến, tác vụ nền và quy trình phát hành ứng dụng di động.

Một ứng dụng yêu cầu quyền camera và được người dùng nhấn **Cho phép** chưa hẳn đã vượt qua bài kiểm thử quyền. Cùng chức năng còn phải hoạt động khi người dùng **từ chối**, chỉ cấp quyền **một lần**, chuyển sang **ảnh được chọn**, cho vị trí **gần đúng**, tắt quyền từ **Cài đặt**, khóa thiết bị, đổi tài khoản hoặc quay lại ứng dụng sau khi hệ điều hành kết thúc tiến trình. Trên một số thiết bị, chính sách doanh nghiệp, quyền riêng tư ở cấp hệ thống hoặc phần cứng còn khiến API không thể dùng được dù giao diện permission có vẻ hợp lệ.

Lỗi thường không xuất hiện ở lần bấm cấp quyền đầu tiên. Nó xuất hiện khi **quyền thay đổi ngoài tầm kiểm soát của Activity hoặc ViewController**, trong khi ứng dụng vẫn giữ state cũ. Ví dụ màn hình FieldNotes đang mở camera, kỹ thuật viên tắt quyền camera trong Settings rồi trở lại; ứng dụng tiếp tục khởi tạo session như thể quyền vẫn được cấp, hoặc báo đã đính kèm ảnh dù thao tác chụp thất bại.

Đây là một bài về **phương pháp kiểm thử theo trạng thái quyền thực tế**, không phải hướng dẫn xin càng nhiều quyền càng tốt. Tư tưởng xuyên suốt là **xin quyền tối thiểu tại thời điểm cần, có đường thay thế khi không được cấp, recheck khi điều kiện thay đổi, và kiểm chứng trên thiết bị/OS đích**.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt quyền ở lớp **OS**, quyền truy cập nội dung được chọn, khả năng sẵn có của thiết bị, đồng ý sử dụng dữ liệu và quyền nghiệp vụ của backend.
- Xây ma trận **chưa hỏi, đang hỏi, được cấp, bị từ chối, bị hạn chế bởi chính sách, chỉ cấp giới hạn, bị thu hồi và cần kiểm tra lại** mà không suy diễn mọi quyền đều có cùng API/trạng thái.
- Hiểu ảnh hưởng của **Android runtime permissions**, quyền camera/microphone/location, approximate/precise, one-time access, selected photos, notifications, auto-reset và foreground/background.
- Hiểu **iOS TCC/privacy APIs**, Camera, Microphone, Photos limited access, Core Location accuracy/authorization, Notifications, Tracking và các quyền có biến thể theo framework.
- Thiết kế luồng **rationale, request, fallback và mở Settings** để người dùng vẫn làm việc được khi từ chối.
- Kiểm thử thay đổi quyền **ngoài ứng dụng, trong nền, sau process death, khi thiết bị bị khóa và giữa các phiên tài khoản**.
- Phân biệt **UI test với fake permission gateway** và **system permission test trên thiết bị thật**; tạo evidence đủ để không báo PASS quá phạm vi đã thử.
- Hoàn thành ma trận thử nghiệm FieldNotes, có log được làm sạch, các test cases độc lập, kết quả PASS/FAIL/NOT RUN và rủi ro còn mở.

## 1. Hiểu đúng: quyền, khả năng và sự đồng ý là các lớp khác nhau

### 1.1. Một thao tác có thể phụ thuộc nhiều điều kiện

Để FieldNotes chụp ảnh biên bản và đính kèm lên server, ứng dụng có thể cần:

1. **Ứng dụng có API/hardware camera** hoạt động.
2. **Quyền hệ điều hành**, nếu dùng đường camera cần runtime authorization.
3. **Lựa chọn người dùng** về chụp ảnh cụ thể hoặc chọn ảnh có sẵn.
4. **Lưu file cục bộ hợp lệ** và đủ dung lượng, có thể bảo vệ dữ liệu.
5. **Session backend** của đúng tài khoản/đơn vị làm việc.
6. **Quyền tạo/sửa biên bản** trên server.
7. **Mạng**, nếu tác vụ cần upload ngay; nếu offline thì một outbox có trạng thái rõ.

OS trả về “camera authorized” chỉ chứng minh **một điều kiện**, không chứng minh các điều kiện còn lại. Ngược lại, khi người dùng từ chối camera, ứng dụng có thể cho họ **chọn một ảnh có sẵn bằng system picker**, nếu nghiệp vụ cho phép và đường picker không yêu cầu quyền thư viện rộng.

### 1.2. Phân biệt năm lớp bảo vệ

| Lớp | Ví dụ | Cần kiểm thử riêng |
| --- | --- | --- |
| **OS authorization** | Camera, microphone, location, notification permission. | Chưa yêu cầu/cấp/từ chối/giới hạn/revoke/đổi Settings. |
| **Device capability & policy** | Không có camera, camera bị quản trị thiết bị chặn, toàn hệ thống tắt cảm biến. | Có quyền nhưng API không hoạt động; xử lý lỗi thiết bị/policy. |
| **User-selected content grant** | Photo Picker, document picker, URI/file scope. | Chỉ được dùng ảnh/tệp người dùng chọn, không đọc toàn thư viện. |
| **Product/backend authorization** | Account A có thể sửa báo cáo R-101, account B không có quyền. | API kiểm tra object-level permission, không tin OS camera grant. |
| **Consent, purpose & retention** | Đồng ý gửi vị trí kèm báo cáo, lưu ảnh bao lâu, chia sẻ với ai. | Minh bạch về mục đích, data minimization, xóa và revocation policy. |

**Không dùng OS permission như bằng chứng đồng ý cho mọi mục đích xử lý dữ liệu.** Chẳng hạn cấp vị trí để gắn địa điểm cho báo cáo không tự cho phép theo dõi liên tục trong nền. Những mục đích mới có thể cần thông báo, lựa chọn riêng và rà soát chính sách pháp lý/cửa hàng ứng dụng.

### 1.3. Permission có trạng thái không đồng nhất giữa Android và iOS

Một mô hình UI đơn giản có thể gồm:

~~~text
NOT_REQUESTED
REQUESTING
AVAILABLE
LIMITED
DENIED
RESTRICTED_BY_POLICY
TEMPORARILY_UNAVAILABLE
RECHECK_REQUIRED
~~~

Đây là **mô hình sản phẩm**, không phải một enum OS chung. Android có những permission được trả về chủ yếu dạng **GRANTED/DENIED**, còn các sắc thái như approximate, one-time, selected photos hoặc background phải được suy từ **tổ hợp quyền và điều kiện**. iOS có những API trả về **limited, restricted, provisional, reduced accuracy** theo từng framework, không phải permission nào cũng có tất cả trạng thái.

### 1.4. Không suy ra “đã từ chối vĩnh viễn” từ một boolean

Nếu Android trả **DENIED**, lý do có thể là chưa yêu cầu, người dùng vừa từ chối, hệ thống chặn prompt tiếp theo, quyền bị auto-reset hoặc policy đang hạn chế. **shouldShowRequestPermissionRationale() không phải API xác định trạng thái “permanently denied” tuyệt đối**: nó còn phụ thuộc lịch sử prompt và chính sách OS. Trên iOS, một quyền đã bị từ chối thường cần người dùng thay đổi trong Settings, nhưng phải xét **framework và loại quyền**; không tùy tiện tự gọi request nhiều lần để “bật lại” dialog.

### 1.5. Bất biến xuyên nền tảng

1. **P1 — Không truy cập trước khi đủ điều kiện:** khi quyền không đủ, không gọi API tài nguyên đòi quyền như thể nó đã được cấp.
2. **P2 — Không bẫy người dùng:** từ chối không dẫn tới prompt loop, màn hình trắng hoặc việc người dùng không thể rời màn hình.
3. **P3 — Kiểm tra lại khi có thể thay đổi:** sau Settings, resume, process restart và trước thao tác nhạy cảm.
4. **P4 — Quyền giới hạn được tôn trọng:** selected photos không trở thành all photos; approximate không giả thành precise.
5. **P5 — Quyền được cấp không đồng nghĩa có dữ liệu:** API có thể không trả kết quả vì hardware, policy, thời tiết, tín hiệu, storage hoặc mạng.
6. **P6 — Phân vùng dữ liệu theo người dùng:** camera grant vẫn còn sau khi A logout không cho phép B xem ảnh riêng của A.
7. **P7 — Không tự động xóa/giữ dữ liệu trái hợp đồng:** OS revoke không mặc định xóa dữ liệu đã upload hay những tệp được tạo trước đó.
8. **P8 — Test chứng minh đúng tầng:** một fake permission manager PASS không thay thế thử dialog và hành vi OS trên thiết bị thật.

## 2. Thiết kế ma trận trạng thái thay vì chỉ kiểm tra nút Cho phép

### 2.1. Các trục cần kết hợp

Một test case permission tốt nêu:

| Trục | Ví dụ |
| --- | --- |
| **Platform/OS** | Android 12/13/14/15+ hoặc iOS/iPadOS phiên bản sản phẩm hỗ trợ. |
| **Thiết bị** | Điện thoại/iPad thật, camera/sensor thực, thiết bị doanh nghiệp khi cần. |
| **Permission/API** | Camera trực tiếp, audio recording, Photos, approximate location, notification. |
| **Lịch sử cấp quyền** | Fresh install, chưa hỏi, vừa từ chối, từ chối lặp, đã cho rồi revoke. |
| **Phạm vi** | Selected photos/all, approximate/precise, while using/always, notification provisional. |
| **App lifecycle** | Foreground, background, resume, process death, launch từ link/notification. |
| **Mạng/dữ liệu** | Online/offline; local draft, ảnh chưa sync, session còn/đã revoke. |
| **Tài khoản** | A có quyền R-101, B không có quyền; app đã đổi account hay chưa. |
| **Kênh cấp/đổi** | System dialog, in-app Settings link, OS Settings, policy MDM, privacy controls. |
| **Kỳ vọng** | Prompt, UI state, API calls, dữ liệu local/server, fallback và log an toàn. |

Không cần chạy mọi tổ hợp Cartesian nếu số trường hợp quá lớn; dùng **risk-based coverage** để ưu tiên đường có khả năng gây lộ dữ liệu, crash, mất công việc hoặc bị từ chối phát hành. Nhưng **đừng bỏ trạng thái Denied/Revoked/Limited chỉ vì happy path đã chạy**.

### 2.2. Bảng trạng thái chức năng chụp ảnh

| Trạng thái khi người dùng nhấn Chụp ảnh | UX mong đợi | Điều kiểm tra |
| --- | --- | --- |
| **Chưa từng yêu cầu** | Giải thích mục đích, request ở thời điểm cần. | Prompt xuất hiện theo điều kiện OS và chỉ một lần cho hành động. |
| **Đã cho phép** | Mở camera hoặc tiếp tục chụp. | Không yêu cầu lại vô lý; xử lý camera unavailable. |
| **Từ chối lần đầu** | Thông báo ngắn, cho thử lại khi hợp lý hoặc chọn ảnh có sẵn. | Không request loop, không tạo file ảnh rỗng. |
| **Prompt không còn hiện** | Hướng dẫn Settings nếu quyền thực sự thiếu. | Không giả rằng có thể ép hệ thống hiện lại dialog. |
| **Đã cho phép rồi tắt trong Settings** | Recheck khi trở lại, khóa camera và chỉ dẫn. | Không dùng cached boolean granted trước khi resume. |
| **Hệ thống/policy chặn camera** | Hiện lỗi phù hợp và fallback. | Phân biệt permission với hardware/policy unavailable. |
| **Camera bị ứng dụng khác chiếm** | Thông báo tạm thời, retry sau. | Không phân loại là permission denied nếu quyền vẫn có. |
| **App bị kill khi đang xử lý** | Khôi phục form/nháp đã commit, cho chụp lại. | Không hiện preview hoặc gắn ảnh chưa tồn tại. |

### 2.3. Nhãn kết quả kiểm thử

- **PASS:** hành vi thực tế khớp kỳ vọng trên thiết bị/OS/build được ghi, có evidence phù hợp.
- **FAIL:** có sai lệch, ghi hiện tượng và reproduction steps.
- **NOT RUN:** chưa thử hoặc môi trường không hỗ trợ; không giả kết quả.
- **BLOCKED:** nếu đội dùng nhãn phụ, ghi rõ thiết bị/permission/policy nào ngăn chạy; chưa được tính PASS.

Ví dụ một unit test xác nhận state machine không gọi camera khi DENIED chỉ nên được báo **unit PASS**. Nó **chưa chứng minh** luồng permission system dialog đúng trên Android/iPhone thật.

## 3. Android: permission declarations, runtime và biến thể theo OS

### 3.1. Khai báo trong Manifest chưa đủ

Android có các permission được cấp ở cài đặt và các **dangerous permissions** có thể yêu cầu user runtime authorization. Cùng một use case cần xét **minSdk, targetSdk, OS version, API thực sự được gọi và hành vi thay thế bằng system picker**.

Manifest ví dụ cho một ứng dụng có camera và microphone trực tiếp:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.CAMERA" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />

    <application>
        <!-- Activity, providers... -->
    </application>
</manifest>
~~~

Đây là **ví dụ cấu hình**, không khuyến khích xin microphone nếu chỉ dùng ảnh. Chỉ khai báo quyền mà tính năng thực tế cần. Một app chỉ khởi động **system camera intent** hoặc **Android Photo Picker** có thể không cần quyền CAMERA/đọc toàn thư viện ở đường đi đó; cần xác định API và trách nhiệm tạo/lưu kết quả cụ thể.

**Manifest permission không đảm bảo runtime grant.** Đồng thời, runtime grant không đảm bảo camera có mặt/không bị privacy toggle tắt hoặc đang được ứng dụng khác dùng.

### 3.2. Các cột kiểm thử Android quan trọng

| Nhóm | Biến thể cần thử trên OS hỗ trợ | Lưu ý |
| --- | --- | --- |
| **Camera** | Chưa hỏi, granted, denied, Settings revoke, privacy toggle, hardware in use. | CAMERA grant và camera availability là hai điều kiện khác nhau. |
| **Microphone** | Granted/denied/revoked; hệ thống tắt microphone; thay đổi khi recording. | Không ghi âm sau revoke, dừng/giải phóng session đúng. |
| **Location** | While using, one-time (OS hỗ trợ), precise/approximate, background riêng khi nghiệp vụ thật cần. | Approximate không đủ cho use case đòi độ chính xác cao; cần đường thay thế. |
| **Photos/media** | Android Photo Picker, quyền đọc media theo OS, selected photos access trên phiên bản hỗ trợ. | Không đồng nhất quyền toàn thư viện với quyền những ảnh được chọn. |
| **Notifications** | Android 13+ runtime notification permission và các trường hợp ngoại lệ theo loại thông báo. | Channel settings, DND và chính sách thiết bị là tầng khác. |
| **Bluetooth/nearby devices** | Runtime permissions theo API/OS hỗ trợ, discovery/connection. | Không xin location nếu API/phần cứng đã có cách tối thiểu hợp lệ. |
| **Background location** | Luồng xin quyền riêng và kiểm tra chính sách hệ thống/cửa hàng. | Không tự coi while-in-use là luôn được chạy vị trí trong background. |
| **Foreground service** | Permission/type, thời điểm khởi chạy và hạn chế background theo OS. | Có runtime grant không tự cho phép start service ở mọi trạng thái. |
| **Device-managed restrictions** | Work profile, policy chặn camera hoặc data sharing. | Có thể không giải quyết bằng request permission thông thường. |

Danh sách không phải tập permission bắt buộc cho mọi app. **Chỉ kiểm tra các quyền đã có feature và mục đích hợp lệ**; không thêm permission vào Manifest chỉ để đủ dòng trong ma trận.

### 3.3. Android 6+ runtime permissions

Các dangerous permissions trong mô hình runtime được kiểm tra và yêu cầu khi cần (phù hợp minSdk/target). App phải:

1. **Kiểm tra quyền hiện hành trước thao tác** thay vì dựa cờ lưu từ lần trước.
2. Nếu chưa có, giải thích ngắn tại thời điểm cần rồi mở **OS prompt** qua API hỗ trợ.
3. Nhận result bất đồng bộ, cập nhật state, **kiểm tra lại điều kiện** khi dùng API.
4. Nếu denied, có đường thoát và tính năng thay thế phù hợp.
5. Recheck khi user quay lại từ Settings hoặc khi OS có thể đổi trạng thái.

Tránh **permission prompt tại splash screen cho toàn bộ quyền** không gắn hành động. Cách đó làm người dùng khó hiểu lý do, tăng số lần từ chối và dễ vi phạm nguyên tắc data minimization.

### 3.4. One-time permission không phải “được cấp vĩnh viễn”

Trên các bản Android hỗ trợ **Only this time**, một số quyền nhạy cảm như camera, microphone, location có thể chỉ có hiệu lực theo phiên sử dụng/điều kiện OS. Test cần xác định:

- User chọn **Only this time**; tính năng hoạt động trong phạm vi được cấp.
- User rời app, app vào nền và quay lại sau thời gian/điều kiện phù hợp.
- Hệ thống có thể thu hồi grant và/hoặc kết thúc tiến trình theo hành vi phiên bản Android.
- Sau khi mở lại, app **không dựa vào state granted lưu từ trước**.
- Tác vụ background không tiếp tục thu thập dữ liệu khi quyền không còn hiệu lực.

**Không cố định “sau đúng 30 giây”** vì lifetime của one-time permission phụ thuộc OS và tình huống. Bằng chứng nên ghi **thứ tự sự kiện, trạng thái process và quyền thực quan sát được**, không chỉ sleep một khoảng cố định.

### 3.5. Precise và approximate location

Trên Android 12+ các chế độ độ chính xác có thể khác. Thiết kế yêu cầu location phải định nghĩa **cần tọa độ chính xác hay chỉ vị trí gần đúng**.

Ví dụ kiểm thử FieldNotes:

~~~text
Use case: tùy chọn thêm địa điểm của biên bản.
User grants location approximate only.
Expected:
  ứng dụng có thể đề xuất khu vực tương đối nếu nghiệp vụ cho phép;
  không gắn nhãn "GPS chính xác" hoặc giả tạo độ chính xác mét;
  người dùng có thể nhập vị trí thủ công;
  không tự ép xin precise chỉ vì approximate được cấp.
~~~

Nếu thật sự cần precise cho một thao tác (ví dụ căn vị trí biên bản có yêu cầu pháp lý), giải thích mục đích và dùng luồng OS phù hợp; **phải có xử lý khi user vẫn chọn approximate hoặc từ chối**. Android coarse/fine permission và loại grant cần được kiểm tra theo API/OS, không chỉ nhìn một boolean LocationEnabled.

### 3.6. Foreground, background và quyền không thay thế nhau

**ACCESS_FINE_LOCATION/ACCESS_COARSE_LOCATION** không đồng nghĩa **ACCESS_BACKGROUND_LOCATION**. Các bản Android gần đây đặt yêu cầu riêng khi xin background location, cách chuyển qua Settings và hạn chế khi app không foreground. **Foreground service** cũng có các quy định về type, permission và thời điểm được khởi chạy tùy OS/target.

Không bật background location chỉ vì muốn upload nháp khi có mạng. **Đồng bộ ảnh/biên bản đã lưu** và **theo dõi vị trí mới trong background** là hai nghiệp vụ khác nhau. WorkManager có thể xử lý dữ liệu đã được thu thập hợp lệ mà không cần quyền location nền liên tục.

### 3.7. Photo Picker và selected photos

Từ góc độ quyền riêng tư, khác biệt giữa:

- **Người dùng tự chọn một vài ảnh qua Android Photo Picker** — app được cấp quyền tới những mục được chọn theo cơ chế picker.
- **Ứng dụng yêu cầu đọc toàn/thư viện ảnh** — có thể cần các runtime media permissions phù hợp phiên bản Android và scoped storage.
- **Chỉ truy cập những ảnh đã được chọn** theo khả năng selected photos access trên OS mới hơn — một trạng thái có phạm vi giới hạn, không phải full library grant.

Android 13+ sử dụng nhóm quyền media chi tiết hơn thay vì mặc định dùng kiểu READ_EXTERNAL_STORAGE cũ; Android 14+ đưa ra các biến thể **selected photos access** và giao diện hệ thống tương ứng. Hành vi phụ thuộc **target SDK và cách app sử dụng Photo Picker/permission APIs**. Không tạo một hard-coded bảng “Android 14 = full photos granted” khi người dùng chỉ chọn hai ảnh.

### 3.8. POST_NOTIFICATIONS và thông báo hệ thống

Android 13+ giới thiệu runtime permission **POST_NOTIFICATIONS** cho nhiều loại thông báo không thuộc ngoại lệ. Dù permission được cấp:

- Notification channel có thể bị tắt hoặc giảm độ ưu tiên.
- DND/thiết lập hệ thống có thể ảnh hưởng việc hiển thị.
- Loại notification, foreground service và exemption có quy tắc riêng.
- Người dùng có thể thay đổi quyền/channel từ Settings sau khi app đã mở.

Nếu user từ chối thông báo nhắc đồng bộ, app vẫn có thể **đồng bộ hợp lệ khi điều kiện cho phép**, nhưng không được hứa sẽ đẩy notification thông thường thành công. Dùng một **màn hình trạng thái sync trong app** để người dùng kiểm tra thay vì làm chức năng chính hoàn toàn phụ thuộc notification grant.

### 3.9. Auto-reset, hibernation và thay đổi từ Settings

Trên các phiên bản Android hỗ trợ, hệ thống có thể **tự đặt lại quyền của ứng dụng không được sử dụng** theo chính sách. User cũng có thể thay đổi quyền trong Settings hoặc thiết bị được quản trị viên giới hạn. Vì vậy:

- Không cache granted mãi trong DataStore/Room.
- Khi app resume/khởi động lại, kiểm tra quyền trước khi mở tính năng cần nó.
- Nếu đang có session camera/microphone/location, xử lý khi permission bị thu hồi hoặc thiết bị trở nên unavailable.
- Test bằng đường OS thật, không chỉ gọi hàm setter trên fake permission repository.

Không khuyên vô hiệu hóa permission auto-reset chỉ để test chạy dễ hơn. Nếu sản phẩm có use case đặc biệt và API chính thức cho phép xem/điều chỉnh chế độ này, cần lý do và phê duyệt chính sách.

## 4. Android: xây permission gateway và kiểm thử hành vi thực

### 4.1. Tách bước kiểm tra khỏi bước yêu cầu

Mẫu tương tác an toàn:

~~~mermaid
flowchart TD
    ACTION["User nhấn Chụp ảnh"] --> NEED{"Có cần CAMERA permission với API đang dùng?"}
    NEED -->|Không, system picker/intents hợp lệ| PICKER["Dùng luồng có phạm vi tối thiểu"]
    NEED -->|Có| CHECK{"Check quyền hiện hành"}
    CHECK -->|Granted| CAP{"Camera còn khả dụng?"}
    CHECK -->|Denied| RATIONALE["Giải thích ngắn và xin quyền khi phù hợp"]
    RATIONALE --> REQUEST["System permission request"]
    REQUEST -->|Granted| CAP
    REQUEST -->|Denied| FALLBACK["Thông báo, chọn ảnh hoặc nhập ghi chú"]
    CAP -->|Có| CAMERA["Mở camera, chụp và lưu nháp"]
    CAP -->|Không| UNAVAILABLE["Camera unavailable, thử lại hoặc fallback"]
~~~

Nhận **GRANTED** từ request là một tín hiệu mới; trước khi thao tác dài hoặc sau lifecycle change nên kiểm tra **trạng thái hiện tại và availability**. Nếu camera đã mở, phải quản lý **close/unbind/release** đúng lifecycle, không chỉ thay icon trên UI.

### 4.2. Kotlin Activity Result API cho CAMERA

~~~kotlin
class CaptureActivity : ComponentActivity() {
    private val requestCamera = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            startCameraWhenReady()
        } else {
            showCameraDeniedChoices()
        }
    }

    private fun onUserClickedCapture() {
        val state = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.CAMERA
        )
        if (state == PackageManager.PERMISSION_GRANTED) {
            startCameraWhenReady()
            return
        }

        if (shouldShowRequestPermissionRationale(
                Manifest.permission.CAMERA
            )
        ) {
            showInAppRationale(
                onContinue = { requestCamera.launch(
                    Manifest.permission.CAMERA
                ) },
                onCancel = { showCameraDeniedChoices() }
            )
        } else {
            requestCamera.launch(Manifest.permission.CAMERA)
        }
    }

    private fun startCameraWhenReady() {
        // Kiểm tra trạng thái Activity, thiết bị và mở CameraX/session.
    }

    private fun showCameraDeniedChoices() {
        // Cho chọn ảnh với picker hoặc tiếp tục ghi chú không có ảnh.
    }
}
~~~

**Đoạn code là cấu trúc minh họa**, chưa đủ imports, layout/callback và implementation các hàm UI. Khi dùng Compose, đặt launcher và state ở lifecycle-aware composable/Activity thích hợp; không gọi **launcher.launch() mỗi lần recomposition**. Nếu permission result trả lúc Activity đã bị recreate, chỉ xử lý trong owner hiện tại, tránh gọi callback của View đã bị hủy.

**Rationale không phải công cụ phân biệt chắc chắn “first request” với “permanently denied”**. Khi hệ thống không còn hiện prompt, cung cấp chỉ dẫn mở Settings dựa trên hành vi thực đã quan sát và trạng thái hiện tại, không lặp request vô hạn.

### 4.3. Nút mở App Settings phải có đường trở lại

Khi quyền bị chặn ở đường request thông thường, app có thể cung cấp nút đưa người dùng tới trang thông tin ứng dụng trong Settings bằng Intent thích hợp. Đây là **điều hướng do người dùng chọn**, không phải quyền của app để tự sửa grant.

~~~kotlin
fun openAppSettings(activity: Activity) {
    val intent = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS
    ).apply {
        data = Uri.parse("package:" + activity.packageName)
    }
    activity.startActivity(intent)
}
~~~

Khi user quay lại:

~~~text
App onResume
 -> checkSelfPermission(CAMERA)
 -> refresh UI permission state
 -> nếu granted: cho phép người dùng tiếp tục/chọn mở camera
 -> nếu denied: vẫn hiển thị fallback, không request loop
~~~

**Không tự động mở camera hoặc ghi âm khi quay lại Settings** nếu user chưa xác nhận tiếp tục tác vụ nhạy cảm. Đặc biệt trên thiết bị dùng chung, việc cấp quyền từ Settings không đồng nghĩa đồng ý ghi hình ngay khi app resume.

### 4.4. StateFlow cho màn hình

~~~kotlin
sealed interface CameraAccessUi {
    data object Unknown : CameraAccessUi
    data object Available : CameraAccessUi
    data object NeedsPermission : CameraAccessUi
    data object TemporarilyUnavailable : CameraAccessUi
    data object PolicyRestricted : CameraAccessUi
}

data class NoteEditorUiState(
    val cameraAccess: CameraAccessUi,
    val localDraftSaved: Boolean,
    val attachedPhotoCount: Int
)
~~~

**cameraAccess** trong UI không nên được lưu bền để thay OS check; nó là ảnh chụp trạng thái dựa vào gateway và device capability. **localDraftSaved** và **attachedPhotoCount** thuộc repository và cần cập nhật theo transaction/file result thực, không theo permission request result.

### 4.5. Kiểm thử camera khi bị thu hồi giữa chừng

Tình huống:

~~~text
t0: camera đã được cấp quyền và preview hoạt động.
t1: app vào nền; user đổi camera permission trong Settings.
t2: app được mở lại.
t3: user nhấn Chụp ảnh.
Expected:
  permission được kiểm tra lại,
  không sử dụng CameraX session cũ như thể quyền vẫn còn,
  không tạo attachment thành công giả,
  màn hình còn draft text và có fallback.
~~~

Không ép hành vi “camera session nhất định callback X” cho mọi OEM. Kiểm thử cần đánh giá **kết quả cuối có thể quan sát**: session được giải phóng an toàn, không leak resource, không ghi file sai và UI giải thích được lỗi.

### 4.6. Không dùng trạng thái Settings giả như kiểm thử toàn hệ thống

Một fake gateway:

~~~kotlin
interface CameraPermissionGateway {
    fun currentGrant(): Boolean
    suspend fun requestGrant(): Boolean
}

class FakeCameraPermissionGateway(
    var granted: Boolean
) : CameraPermissionGateway {
    override fun currentGrant() = granted
    override suspend fun requestGrant() = granted
}
~~~

Fake thích hợp để thử **UI reducer hoặc fallback**, nhưng chưa kiểm tra **permission dialog, one-time grant, appops/privacy toggle, Settings và lifecycle do hệ điều hành điều phối**. Phải có các bài test device riêng.

## 5. Android: cách dựng lại trạng thái và những điểm dễ bỏ sót

### 5.1. Một ca “từ chối” không thay thế mọi ca từ chối

Khi thử camera, người kiểm thử nên có những fixture độc lập:

| Fixture | Thiết lập | Điều mong đợi |
| --- | --- | --- |
| **A0 — Fresh** | App mới/permission state chưa được cấp theo cách OS hỗ trợ. | Prompt khi bấm chức năng; không request lúc app mở không liên quan. |
| **A1 — Granted** | User đã cho phép. | Mở camera; không prompt lại vô lý. |
| **A2 — Denied** | User chọn từ chối. | Giải thích/fallback, không crash. |
| **A3 — Repeated denial** | Từ chối nhiều lần trong điều kiện OS tương ứng. | Không ép prompt vô hạn; đường Settings khi cần. |
| **A4 — Revoked in Settings** | Cấp rồi chuyển Settings tắt. | Recheck/resume và bảo vệ tài nguyên. |
| **A5 — One-time** | Chọn Only this time ở OS hỗ trợ. | Không coi grant còn mãi sau lifecycle. |
| **A6 — Device unavailable** | Camera bị chiếm/policy/toggle hệ thống. | Không báo thành công giả dù permission granted. |
| **A7 — Process recreation** | Hệ điều hành kết thúc process khi app nền. | Khôi phục draft/route; kiểm tra lại quyền. |

**Không nhất thiết phải uninstall lại cho mọi ca**, nhưng phải có cách reset chính xác và ghi nhận lịch sử permission. Trạng thái **fresh** có thể chịu ảnh hưởng bởi backup/restore, prior-install history, OS policy hoặc permission upgrades; người kiểm thử cần xác minh thực tế thay vì tự đặt nhãn.

### 5.2. Selected photos access

Một ảnh được người dùng chọn không chứng minh ứng dụng có quyền duyệt tất cả ảnh khác. Thử ít nhất:

1. Thư viện test có **P-01, P-02, P-03**, dùng dữ liệu giả.
2. User chọn **P-01 và P-02** qua cơ chế giới hạn phù hợp.
3. App đọc/đính kèm P-01 và P-02.
4. App **không truy cập được P-03** chỉ nhờ grant giới hạn.
5. User thay đổi tập ảnh được chọn hoặc revoke quyền.
6. App recheck danh sách quyền/URI và xử lý ảnh mất quyền với UX đúng.

Nếu dùng **Android Photo Picker**, app được truy cập nội dung người dùng chọn theo URI/grant của picker; đây không phải bài test runtime permission READ_MEDIA_IMAGES theo nghĩa cùng một dialog. **Tách hai nhóm** nếu sản phẩm hỗ trợ cả picker và truy cập thư viện rộng.

### 5.3. Kiểm thử approximate và precise location

| Ca | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| **L-A** | Precise granted, GPS có fix đủ tốt. | Có thể dùng tọa độ kèm accuracy, không gắn nhãn chính xác tuyệt đối. |
| **L-B** | Approximate only. | UI nói vị trí gần đúng; không dùng cho nghiệp vụ yêu cầu precise. |
| **L-C** | Location denied. | Cho nhập địa chỉ/khu vực thủ công hoặc bỏ vị trí nếu không bắt buộc. |
| **L-D** | Location services của thiết bị tắt. | Không báo permission denied nếu permission vẫn còn. |
| **L-E** | App vào nền, không có background permission. | Không tiếp tục theo dõi vị trí nền trái policy. |
| **L-F** | User thay precise→approximate từ Settings. | Recheck accuracy mode và cập nhật dữ liệu/UI tương ứng. |

Không test độ chính xác bằng cách khẳng định “GPS phải sai dưới 3 mét trong mọi hoàn cảnh”. Tín hiệu, công trình, thời tiết, vị trí ngoài trời/trong nhà và thiết bị ảnh hưởng; tiêu chí test nên nêu **các điều kiện kiểm soát và accuracy metadata**.

### 5.4. Microphone và privacy indicator

Trên Android được hỗ trợ, hệ thống có thể hiển thị **privacy indicators** hoặc các control camera/microphone. Với audio note:

- Chỉ start recording sau user action và điều kiện quyền hợp lệ.
- Khi permission bị revoke/toggle microphone off, xử lý recording failure, không báo “đã ghi âm xong” nếu file không có.
- Dừng thu âm khi user bấm Dừng hoặc app vào trạng thái không được phép tiếp tục.
- Xác minh UI/indicator/notification nếu tương ứng OS, không giấu ghi âm nền.
- Không gửi sample microphone vào log/crash analytics.

**Grant không thay thế audio focus/recording APIs/capability**. Nếu user muốn tạo note văn bản khi microphone denied, ứng dụng vẫn phải có đường viết tay/nhập chữ nếu nghiệp vụ cho phép.

### 5.5. Notifications và user settings

Test **permission + channel + app notification settings** là các trục khác nhau. Một trường hợp:

~~~text
POST_NOTIFICATIONS = granted
Channel "Đồng bộ" = blocked
Backend đã ACK ảnh P-01
Expected:
  UI trong app vẫn thể hiện đã đồng bộ;
  hệ thống có thể không hiện notification channel bị chặn;
  app không coi thiếu notification là sync failure.
~~~

Ngược lại, nếu permission denied, app không cố sử dụng một UI tự chế hoặc service không đúng policy để vượt lựa chọn của người dùng.

## 6. iOS/iPadOS: TCC, privacy APIs và các dạng quyền

### 6.1. Quyền iOS không nằm trong một API duy nhất

Trên iOS/iPadOS, nhiều loại dữ liệu nhạy cảm được quản lý theo cơ chế quyền riêng tư của hệ thống (thường gọi **Transparency, Consent and Control – TCC**), nhưng từng framework có **trạng thái, request API, metadata và cách hiển thị khác nhau**. Không thể thay mọi quyền bằng một hàm getPermissionStatus(type) trả GRANTED/DENIED mà không mất thông tin quan trọng.

| Nhóm | Framework/API thường dùng | Những sắc thái cần thử |
| --- | --- | --- |
| **Camera** | AVFoundation / AVCaptureDevice.authorizationStatus(for: .video) | notDetermined, authorized, denied, restricted; availability và camera session. |
| **Microphone** | AVAudioApplication/AVAudioSession tùy SDK, AVFoundation | Prompt, authorized/denied, audio session/route và lỗi khi ghi âm. |
| **Photos** | Photos / PHPhotoLibrary authorizationStatus(for:) | notDetermined, denied, restricted, authorized, **limited** theo access level. |
| **Location** | Core Location / CLLocationManager | notDetermined, authorizedWhenInUse, authorizedAlways, denied, restricted; reduced/full accuracy. |
| **Notifications** | UserNotifications / UNUserNotificationCenter.getNotificationSettings | notDetermined, denied, authorized, provisional, ephemeral và per-setting behavior theo OS. |
| **Tracking** | AppTrackingTransparency / ATTrackingManager | notDetermined, restricted, denied, authorized; chỉ khi use case thuộc phạm vi ATT. |
| **Contacts** | Contacts / CNContactStore | Trạng thái và selected/limited contact access trên phiên bản hỗ trợ; đừng coi full library là mặc định. |
| **Calendar** | EventKit / EKEventStore | Các mức quyền như write-only/full access trên OS hỗ trợ, khác quyền cũ. |
| **Bluetooth** | CoreBluetooth | Authorization và device availability, radio state, background behavior. |
| **Local network** | Network framework/Bonjour và privacy controls | Prompt/quy tắc local-network privacy theo API và trường hợp sử dụng. |
| **Health data** | HealthKit | Quyền read/write theo từng data type và privacy semantics riêng. |

**Không xin permission chỉ để làm đủ bảng.** App Sổ Tay không cần HealthKit nếu không có chức năng sức khỏe; FieldNotes không nhất thiết phải xin tracking để ghi báo cáo. Ngay trong một framework, các quyền có thể khác theo **OS version, entitlement, Info.plist purpose strings và đường API**.

### 6.2. Info.plist usage descriptions là một phần contract

Ví dụ nếu dùng camera/microphone/location:

~~~xml
<key>NSCameraUsageDescription</key>
<string>Dùng camera để chụp ảnh minh chứng cho biên bản khi bạn yêu cầu.</string>
<key>NSMicrophoneUsageDescription</key>
<string>Dùng microphone để ghi âm chú thích khi bạn chọn ghi âm.</string>
<key>NSLocationWhenInUseUsageDescription</key>
<string>Dùng vị trí khi bạn chọn gắn vị trí cho biên bản.</string>
~~~

Đây là **các mô tả ví dụ**, phải khớp chính xác mục đích sản phẩm và các khóa theo SDK thực. Nếu app gọi privacy-protected API mà thiếu purpose string bắt buộc, iOS có thể từ chối/kết thúc app thay vì hiện prompt mong muốn. **Không viết một câu chung “Cần quyền để ứng dụng hoạt động”** cho mọi permission.

Khi App Review đánh giá, lời giải thích trong prompt, privacy nutrition labels, các biểu mẫu dữ liệu và hành vi thực của app cần nhất quán. **Info.plist có key không đồng nghĩa user đã cấp quyền**, và cũng không cho phép thu thập dữ liệu ngoài mục đích.

### 6.3. .notDetermined, .denied và .restricted

Với AVFoundation:

- **notDetermined:** app chưa nhận quyết định theo trạng thái OS hiện tại; có thể request khi user bắt đầu tính năng.
- **authorized:** đã cấp quyền camera theo framework; vẫn cần xử lý hardware/session unavailable.
- **denied:** user từ chối hoặc state không cho truy cập; thường cần Settings nếu muốn đổi.
- **restricted:** hệ thống/chính sách không cho phép, ví dụ một số hạn chế của thiết bị/parental/managed policy. Yêu cầu lại thường không giải quyết được.

Không hiển thị nút **“Mở Settings để bật quyền”** như một lời hứa chắc chắn giải quyết được trạng thái restricted, vì thiết bị quản lý có thể không cho phép user thay đổi.

### 6.4. iOS Photos limited access

Trong các phiên bản iOS hỗ trợ, ứng dụng truy cập Photos có thể nhận:

~~~text
notDetermined
restricted
denied
authorized
limited
~~~

**limited** nghĩa là app được truy cập **một tập ảnh được người dùng cho phép** theo mô hình Photos framework, không phải toàn bộ library. Test:

1. Chỉ cấp P-01 và P-02 trong tập ảnh giả.
2. App xem/chọn được hai ảnh đó theo API đang dùng.
3. P-03 không được coi như có quyền nếu user chưa cấp.
4. User cập nhật selection qua giao diện phù hợp.
5. App cập nhật kết quả và không tiếp tục trưng thumbnail/asset đã mất quyền ngoài policy.

**PhotosPicker/PHPicker** là một đường người dùng chọn nội dung, thường không đòi quyền đọc rộng toàn thư viện. Đừng lẫn test về **PHPhotoLibrary limited authorization** với test **PhotosPicker**: picker trao selected items theo cơ chế riêng. Nếu nghiệp vụ chỉ cần user tự chọn vài ảnh, ưu tiên cách ít quyền hơn khi có thể.

### 6.5. Core Location: loại quyền và độ chính xác là hai chiều

Core Location có hai quyết định không hoàn toàn đồng nhất:

1. **Khi nào app được dùng vị trí?** Not determined, When In Use, Always, denied/restricted theo API/OS.
2. **Độ chính xác được phép?** Full accuracy hoặc reduced accuracy theo framework và tùy chọn user trên OS hỗ trợ.

Một user có **authorizedWhenInUse + reducedAccuracy** không phải tương đương “không có location”. Ứng dụng có thể nhận vị trí gần đúng và vẫn phải tôn trọng mục đích. Nếu thật sự cần độ chính xác cao trong một thao tác, phải giải thích trước khi dùng yêu cầu temporary full accuracy theo API/chính sách hỗ trợ, đồng thời có UX khi user từ chối.

**Always** không tự cho phép background task chạy vô hạn. Còn các giới hạn về lifecycle, location services, background mode/entitlement, mục đích và device policy. Không xin Always để “phòng trường hợp sau này cần”.

### 6.6. Notifications: authorized chưa chắc đã hiển thị

UNNotificationSettings có những trạng thái/thiết lập tinh tế như:

- **notDetermined / denied / authorized**.
- **provisional** trong các phiên bản và luồng hỗ trợ.
- **ephemeral** trong những tình huống hỗ trợ tương ứng.
- Các thiết lập **alert, sound, badge, lock-screen, notification center, critical alert/time-sensitive** tùy quyền, entitlement, OS và Focus.

User cho phép notification không đồng nghĩa mọi thông báo hiện dưới dạng banner có âm thanh. **Focus, notification summary, per-app settings và loại notification** ảnh hưởng trình bày. Nếu user chỉ cấp provisional, ứng dụng không được ghi trong test report là “full alert authorized” khi API trả provisional.

### 6.7. ATT là một loại quyền riêng, không đại diện cho mọi privacy consent

AppTrackingTransparency (ATT) có trạng thái riêng và chính sách về hoạt động tracking theo phạm vi Apple quy định. Không xin ATT chỉ để:

- Ghi một báo cáo ngoại tuyến.
- Chụp ảnh bằng camera.
- Gắn tọa độ cho ghi chú.
- Gửi notification hệ thống.

Ngược lại, nếu ứng dụng thật sự có tracking thuộc phạm vi chính sách, cần test ATT **notDetermined/authorized/denied/restricted**, không giả định có thể hỏi lại liên tục hoặc suy rằng từ chối ATT làm các chức năng không liên quan phải bị khóa.

### 6.8. iOS quyền mới và lựa chọn hạn chế

Các quyền Photos, Contacts, Calendar và một số loại dữ liệu khác đã có thêm **mức truy cập giới hạn hoặc tách read/write** trong những phiên bản iOS. Test plan phải dựa trên **SDK/OS và framework permission thực tế của feature**, không áp dụng máy móc một trạng thái limited cho mọi quyền. Với tính năng Contacts, chỉ chọn vài người liên hệ có thể đủ cho nghiệp vụ; với Calendar, khả năng **tạo sự kiện mà không đọc toàn bộ lịch** có thể đáp ứng mục đích tốt hơn.

Nếu sản phẩm được chạy trên nhiều phiên bản iOS, lập bảng API/availability riêng. Không ép code gọi case enum/API mới trên deployment target không hỗ trợ mà không có availability check.

## 7. iOS: xây permission flow, lifecycle và xử lý denied

### 7.1. Ví dụ AVFoundation camera status

~~~swift
import AVFoundation

enum CameraPermissionState {
    case notDetermined
    case authorized
    case denied
    case restricted
}

func currentCameraPermission() -> CameraPermissionState {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .notDetermined:
        return .notDetermined
    case .authorized:
        return .authorized
    case .denied:
        return .denied
    case .restricted:
        return .restricted
    @unknown default:
        return .restricted
    }
}
~~~

**Đoạn code minh họa** cách chuyển một API của iOS thành trạng thái miền riêng. Nhánh **@unknown default** cần được báo để đội phát triển cập nhật khi framework thêm trạng thái, không dùng như cách chứng minh OS luôn restricted. Với Camera, **authorizationStatus != hardware availability**. Ngay cả khi authorized, camera có thể bận hoặc không có thiết bị phù hợp.

### 7.2. Yêu cầu camera khi user hành động

~~~swift
import AVFoundation

func requestCameraIfNeeded(
    completion: @escaping (Bool) -> Void
) {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized:
        completion(true)
    case .notDetermined:
        AVCaptureDevice.requestAccess(for: .video) { granted in
            DispatchQueue.main.async {
                completion(granted)
            }
        }
    case .denied, .restricted:
        completion(false)
    @unknown default:
        completion(false)
    }
}
~~~

Đây là **một adapter đơn giản**, chưa quản lý việc user đã rời màn hình hay chưa. Production nên đặt callback trong **@MainActor presentation coordinator**, kiểm tra view/scene còn sống, tránh start camera tự động sau khi user đã cancel/chuyển account trong lúc system prompt đang mở. Nếu app sử dụng Swift concurrency mới hơn, có thể bao bọc thành async API với xử lý cancellation phù hợp, nhưng **cancel Task không huỷ một quyết định quyền do OS đã cấp**.

### 7.3. SwiftUI scenePhase và recheck

~~~swift
import SwiftUI

struct CaptureEntryView: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var access: CameraPermissionState = .notDetermined

    var body: some View {
        CameraEntryContent(
            access: access,
            onOpen: { /* request/camera flow */ }
        )
        .onAppear {
            access = currentCameraPermission()
        }
        .onChange(of: scenePhase) { _, newPhase in
            if newPhase == .active {
                access = currentCameraPermission()
            }
        }
    }
}
~~~

**CameraEntryContent là view giả định** và ví dụ dùng cú pháp onChange mới trong một số bản SwiftUI; với deployment target cũ cần overload tương ứng. Việc **scene active** là nơi hữu ích để recheck sau Settings, nhưng kiểm tra **ngay trước API operation** vẫn quan trọng. Trong app nhiều scene, mỗi scene có presentation riêng; permission OS có thể dùng chung nhưng không được tự mở camera ở mọi scene chỉ vì trạng thái thay đổi.

### 7.4. iOS Photos limited access

~~~swift
import Photos

func currentPhotoAccess() -> PHAuthorizationStatus {
    PHPhotoLibrary.authorizationStatus(for: .readWrite)
}

func requestPhotoAccess(
    completion: @escaping (PHAuthorizationStatus) -> Void
) {
    PHPhotoLibrary.requestAuthorization(for: .readWrite) { status in
        DispatchQueue.main.async {
            completion(status)
        }
    }
}
~~~

Nếu user chọn **limited**, application flow phải xử lý chính xác tập ảnh được cấp. Trước khi gọi requestAuthorization, xác định **feature thực sự cần PHPhotoLibrary** hay chỉ cần **PhotosPicker**. App không nên xin quyền rộng để lấy một attachment khi picker đủ đáp ứng.

### 7.5. Khi quyền bị đổi trong Settings

Trên iPhone:

~~~text
t0: User cho phép Camera; preview đang hiển thị.
t1: User chuyển sang Settings và đổi Camera thành không cho phép.
t2: App được đưa trở lại foreground.
t3: Scene active, state được đọc lại từ AVFoundation.
t4: Preview/capture được đóng hoặc hiển thị lỗi có kiểm soát.
t5: Draft text, ảnh đã commit trước đó và session vẫn đúng policy.
~~~

**Không dùng state @State authorized đã giữ từ t0** như nguồn sự thật khi quay lại. Nếu camera session đã bị invalidated, phải thiết lập mới hợp lệ; không nhầm “không có frame” với “không có permission” mà bỏ qua lỗi khác.

### 7.6. Mở Settings là tùy chọn, không phải bẫy

Ứng dụng có thể hiển thị nút **Mở Cài đặt ứng dụng**:

~~~swift
import UIKit

func openAppSettings() {
    guard let url = URL(
        string: UIApplication.openSettingsURLString
    ) else { return }

    UIApplication.shared.open(url)
}
~~~

Thực tế cần kiểm tra main thread/scene lifecycle và policy phù hợp, không gọi từ extension không có quyền sử dụng UIApplication. Sau khi user quay lại, **recheck**. Nếu trạng thái **restricted** do chính sách, Settings có thể không cho đổi; UI phải nói rõ có thể cần quản trị viên hoặc tính năng không khả dụng.

### 7.7. Core Location cần theo dõi trạng thái và accuracy

Khi dùng CLLocationManager, trạng thái quyền có thể được thông báo qua delegate và API status. Một test cần xác nhận:

- **locationManagerDidChangeAuthorization** dẫn tới cập nhật UI phù hợp.
- Kiểm tra **authorizationStatus** và **accuracyAuthorization** theo phiên bản hỗ trợ.
- Không truy cập liên tục khi chỉ cần one-shot location.
- Khi location services bị tắt, báo **services unavailable** thay vì nhầm user đã denied.
- Khi app background, tôn trọng quyền When In Use/Always và background modes phù hợp.

**Không giữ CLLocationManager trong một SwiftUI View tạm thời rồi để deallocate giữa prompt** nếu flow cần delegate nhận kết quả. Dùng owner có lifecycle rõ; và không ghi raw coordinates/route của người thử vào telemetry.

### 7.8. Notification permission phải thử cùng kênh hiển thị

Với UserNotifications, requestAuthorization có thể trả kết quả một lần, còn **getNotificationSettings** mới cho thấy các thiết lập hiện hành và dạng grant. Sau Settings/Focus thay đổi, app nên đọc lại settings khi cần trình bày UX, không dựa vào bool từ request cũ. Một thông báo không xuất hiện có thể do **lịch gửi, network/push delivery, APNs token, Focus hoặc presentation**, không chỉ vì permission denied.

## 8. Ưu tiên đường ít quyền: picker, document provider và thao tác chủ động

### 8.1. Tại sao cách lấy dữ liệu quan trọng hơn tên permission?

Có hai cách người dùng thêm ảnh vào báo cáo:

**Luồng A — App duyệt thư viện ảnh:** ứng dụng muốn liệt kê nhiều ảnh và chọn từ danh sách riêng, có thể cần API Photos/MediaStore permissions rộng hoặc selected photos scope phù hợp.

**Luồng B — User chọn ảnh bằng system picker:** người dùng mở giao diện chọn ảnh do hệ điều hành cung cấp, ứng dụng chỉ nhận những item được chọn. Đây thường là cách giảm phạm vi quyền cần thiết.

**Không chọn Luồng A chỉ vì dễ tái sử dụng UI thư viện ảnh của app.** Đối với chức năng “Đính kèm một ảnh”, Luồng B có thể ít quyền hơn, dễ giải thích hơn và có hành vi riêng tư tốt hơn.

### 8.2. Bảng các phương án

| Nhu cầu | Android | iOS | Điều phải kiểm thử |
| --- | --- | --- | --- |
| **Chọn ảnh có sẵn** | Android Photo Picker / API tương thích. | PhotosPicker / PHPicker. | Chỉ truy cập được mục được user chọn; xử lý cancel/URI mất quyền. |
| **Chọn PDF/tài liệu** | Storage Access Framework ACTION_OPEN_DOCUMENT hoặc API thích hợp. | UIDocumentPicker / fileImporter / Files provider. | Quyền URI/security-scoped resource, file provider offline và stale bookmark. |
| **Chụp ảnh mới** | CameraX/Camera2 hoặc system camera intent tùy use case. | AVFoundation hoặc trình chụp ảnh theo API hỗ trợ. | Camera permission của đường API, resource availability, kết quả file. |
| **Ghi âm mới** | MediaRecorder/AudioRecord hoặc API cần RECORD_AUDIO. | AVFoundation audio với microphone permission. | Dừng khi denied/revoked, audio session và file integrity. |
| **Đặt vị trí cho biên bản** | Location APIs nếu cần; cho nhập thủ công. | Core Location nếu cần; cho chọn khu vực/địa chỉ. | Khi denied/reduced/approximate không tạo vị trí chính xác giả. |

Một hệ thống picker vẫn có thể cần **quyền đọc nội dung được chọn hoặc giải quyết URI security scope** theo hợp đồng; “không xin quyền toàn thư viện” không có nghĩa được đọc bất kỳ file nào trên máy.

### 8.3. Tệp do người dùng chọn không phải quyền vĩnh viễn

Sau khi nhận ảnh/document URI:

- Nội dung có thể bị xóa/di chuyển bởi người dùng hoặc nhà cung cấp.
- URI grant/bookmark có thể thay đổi sau restart/restore/switch account.
- Một cloud file provider có thể cần mạng để cung cấp nội dung.
- App có thể cần **sao chép file vào app-private storage** nếu phải xử lý lâu dài, nhưng phải có chính sách data minimization, bảo vệ và xóa rõ.
- Nếu một ảnh thuộc report A, không chuyển file đó thành attachment của B chỉ vì B đang đăng nhập khi callback picker về.

**Test cancel**: khi user nhấn Cancel, ứng dụng không được tạo attachment giả hoặc để loading mãi. **Test chọn tệp lỗi**: ứng dụng phải báo không đọc được, giữ nguyên draft trước đó, không đánh dấu upload thành công.

### 8.4. Khi nào quyền rộng thực sự cần thiết?

Một ứng dụng quản lý thư viện ảnh chuyên nghiệp có thể cần xem nhiều ảnh, phân loại/kiểm tra metadata hàng loạt. Nhưng cần:

1. Mô tả rõ mục đích vượt khả năng picker.
2. Kiểm tra policy App Store/Play Store và API của OS hiện tại.
3. Chỉ yêu cầu đúng media type/data scope cần thiết.
4. Có UI cho selected/limited access khi OS hỗ trợ.
5. Không chặn chức năng không liên quan nếu user từ chối quyền rộng.

**Không dùng đường quyền rộng làm cách “né” việc xử lý permission riêng của system picker.**

## 9. State machine khi quyền đổi trong vòng đời ứng dụng

### 9.1. Ba trạng thái không nên trộn

Một chức năng có thể có:

~~~text
OS permission:
  CAMERA = AUTHORIZED

Device capability:
  CAMERA = TEMPORARILY_BUSY

Business operation:
  CAPTURE = NOT_STARTED
~~~

Hoặc:

~~~text
OS permission:
  LOCATION = APPROXIMATE_WHILE_IN_USE

Business policy:
  LOCATION_PRECISION = REQUIRE_MANUAL_REVIEW

Report:
  R-101.LOCATION = USER_ENTERED
~~~

Nếu gộp thành một bool **canUseCamera** hoặc **locationEnabled**, app khó giải thích vì sao nút bị khóa: permission denied, hardware unavailable hay phiên không được cấp quyền cho report?

### 9.2. Một state machine cấp tính năng

~~~mermaid
stateDiagram-v2
    [*] --> Checking
    Checking --> Ready: OS grant + hardware + policy hợp lệ
    Checking --> NeedsPermission: Chưa có quyền
    Checking --> Restricted: Device/MDM policy
    Checking --> Unavailable: Hardware/resource không sẵn sàng
    NeedsPermission --> Requesting: User chọn tiếp tục
    Requesting --> Ready: OS grant
    Requesting --> Denied: User từ chối
    Denied --> Checking: User trở lại Settings/Retry
    Ready --> InUse: User bắt đầu thao tác
    InUse --> Suspended: App background/scene inactive
    InUse --> Checking: Quyền hoặc device state thay đổi
    Suspended --> Checking: Foreground/resume
    Ready --> Checking: App trở lại/permission có thể đổi
    Unavailable --> Checking: Retry/recheck
    Restricted --> Checking: Policy thay đổi
~~~

Sơ đồ mang tính khái niệm. **OS permission có thể bị thu hồi trong lúc InUse**, nhưng không phải mọi permission đều phát callback giống nhau. Repository/camera/audio/location session cần xử lý exception, resource shutdown, lifecycle, không chỉ dựa vào UI event.

### 9.3. Không phát request tự động sau mọi resume

Khi user quay lại từ Settings:

1. App đọc OS permission hiện tại.
2. UI cập nhật nút và hướng dẫn.
3. Chỉ tự tiếp tục thao tác nếu **người dùng đã yêu cầu một hành động còn hiệu lực** và continuation được thiết kế an toàn, không trái policy.
4. Với camera/microphone hoặc location nhạy cảm, ưu tiên yêu cầu user nhấn tiếp tục khi bối cảnh đã thay đổi.
5. Không lặp prompt nếu trạng thái vẫn denied.

Tránh hiện **OS permission dialog ngay khi mở app từ notification** chỉ vì Activity resume. Phải biết người dùng đang thực hiện tính năng nào.

### 9.4. Process death và khả năng phục hồi

Nếu OS kết thúc tiến trình giữa permission dialog hoặc khi app đang lưu ảnh:

- **Pending request state trong memory có thể mất**.
- Draft đã commit trong Room/SwiftData/Core Data phải có thể khôi phục theo business policy.
- Tệp ảnh đang ghi dở có thể là **temporary/orphan**; app kiểm tra integrity và dọn có điều kiện.
- Sau cold start, quyền phải được **đọc từ OS** theo API hiện hành.
- Không tự khởi động ghi âm/camera ngay sau restore nếu không có hành động user hợp lệ.
- UI không được hiển thị “Đã đính kèm ảnh” trước khi có tệp hợp lệ đã commit.

**Process death khác rotation, Activity recreation, force stop, uninstall hoặc iOS scene background.** Test cần ghi trạng thái thực đã xảy ra, không đặt nhãn process death cho một màn hình bị recreate nhưng process vẫn sống.

### 9.5. Quyền thay đổi trong lúc tác vụ nền đang chạy

Một upload worker có thể chỉ dùng ảnh **đã chụp/lưu hợp lệ trước đó**, không cần truy cập camera mới. Ngược lại, một tác vụ nền muốn thu âm/vị trí mới sẽ chịu quy định permission/background execution khác.

~~~text
T0: User chụp P-01 hợp lệ và lưu app-private.
T1: User thu hồi quyền Camera.
T2: Worker cần upload P-01 đã lưu, không cần gọi camera API.
T3: Server kiểm tra account/session và nhận hoặc từ chối upload.
~~~

**Thu hồi camera thường không tự động xóa P-01 đã tồn tại**. Quyền truy cập dữ liệu đã thu thập phụ thuộc vị trí lưu trữ, chính sách riêng tư và hành động xóa dữ liệu riêng. Test phải phân biệt “không thể chụp ảnh mới” với “không thể sử dụng ảnh đã lưu”.

### 9.6. Điều gì xảy ra nếu app nhận callback muộn?

Ví dụ:

~~~text
T0: Account A đang tạo report R-101; mở system picker.
T1: User đổi sang account B trong app (nếu kiến trúc cho phép).
T2: Picker trả về URI ảnh P-01 đã chọn dưới ngữ cảnh A.
T3: App phải kiểm tra scope/generation trước khi attach.
~~~

Không gắn ảnh A vào report B chỉ vì state UI đã đổi. Áp dụng **operation owner + session generation + active report ID** tại điểm repository commit, tương tự xử lý HTTP callback muộn. Với iOS scene khác hoặc Android Activity được tái tạo, còn cần kiểm tra owner của UI event.

### 9.7. Trạng thái quyền và quyền backend không thay thế nhau

Một người dùng có thể có CAMERA authorized nhưng đã mất quyền EDIT_REPORT trên server:

~~~text
OS camera permission = authorized
Backend EDIT R-101 = revoked
Expected:
  app không được coi quyền camera là quyền sửa report;
  có thể cho xem/giữ local draft theo policy;
  server phải từ chối upload/sửa nếu account không còn quyền.
~~~

**Không dùng việc user từ chối Location làm lý do tự kết luận họ mất quyền đăng nhập**, trừ khi nghiệp vụ có một điều kiện bắt buộc được giải thích rõ và có phương án hỗ trợ.

## 10. Lập phòng thử nghiệm thiết bị thật

### 10.1. Vì sao phải có thiết bị thật?

Simulator/emulator giúp phát triển nhanh, đặt fake location, kiểm thử UI và nhiều nhánh logic. Nhưng một số hành vi phụ thuộc **sensor thực, màn hình khóa, privacy toggles, one-time permission lifetime, thiết bị quản lý, Notification/Focus, background lifecycle, camera/microphone hardware, OEM hoặc App Store/Play target behavior**. Vì vậy test “permission từng trạng thái” cần ít nhất một phần đánh giá **trên thiết bị đúng hệ điều hành được hỗ trợ**.

Không cần mọi kịch bản chạy trên mọi thiết bị trên thị trường; chọn ma trận thiết bị **có cơ sở rủi ro** và ghi rõ phạm vi đã thử.

### 10.2. Tập thiết bị tối thiểu có thể điều chỉnh

| Loại | Ví dụ chọn thiết bị | Mục tiêu |
| --- | --- | --- |
| **Android hiện đại** | Một máy với phiên bản Android hỗ trợ precise/approximate, one-time, Photo Picker và notification runtime. | Luồng quyền mới, Settings/revoke và lifecycle. |
| **Android phân phối rộng** | Một OS/target version thấp hơn vẫn còn trong phạm vi sản phẩm. | Compatibility và grant semantics khác. |
| **Android OEM khác** | Khi sản phẩm có người dùng thực trên nhiều OEM. | Background restrictions và camera/settings behavior khác. |
| **iPhone hiện đại** | iOS hỗ trợ Photos limited, location accuracy, notification settings hiện hành. | TCC/privacy flow, camera/microphone/Photos. |
| **iPhone phiên bản thấp hơn** | Một deployment target/OS cũ còn được hỗ trợ. | Availability và Info.plist/API compatibility. |
| **iPad** | Nếu hỗ trợ multi-window/camera/picker, quản lý nhiều scene. | Scene lifecycle, cửa sổ, presentation policy. |
| **Thiết bị quản lý (MDM/work profile)** | Chỉ khi sản phẩm có khách hàng doanh nghiệp. | Restricted state và chính sách admin. |

Không tự tuyên bố **Android 12, 13, 14, 15, iOS 17, 18… đều đã thử** nếu chưa có test evidence thực. Tài liệu test cần ghi **version chính xác của OS lúc chạy** và **target SDK/app build**.

### 10.3. Thiết lập fixture bảo vệ riêng tư

Tạo một bộ dữ liệu **hoàn toàn giả**:

~~~text
App: FieldNotes Test
Account A: technician-A
Account B: technician-B
Tenant: T1 / T2
Report: R-101 (có quyền A/T1, B không có quyền)
Photo set: P-01, P-02, P-03 (ảnh thử không chứa người thật)
Microphone phrase: "Ghi âm kiểm thử giả lập"
Location: điểm test công khai hoặc khu vực mô phỏng được phép
Notification channel/category: SyncStatus
Draft: local-R101, trạng thái SAVED_LOCAL
Server: test backend với quyền có thể reset
~~~

Không ghi vị trí nhà riêng của người kiểm thử, ảnh khuôn mặt thật, cuộc hội thoại cá nhân, danh bạ thật hay access token vào evidence. Nếu phải thử camera/microphone, dùng vật/âm thanh test và tài khoản sandbox, đảm bảo người xung quanh biết hoạt động ghi hình/ghi âm phù hợp quy định.

### 10.4. Reset trạng thái trước mỗi test

Mỗi ca cần một **precondition thật**. Phương pháp có thể gồm:

- Trong OS Settings, chỉnh lại quyền về trạng thái mong muốn.
- Xóa dữ liệu/cài lại app test trong điều kiện kiểm soát khi cần.
- Với emulator/simulator, dùng automation supported để reset privacy permission phục vụ unit/integration.
- Reset backend fixture, local drafts và tài khoản test nếu ca yêu cầu.
- Kiểm tra **trạng thái đã đạt** trước khi ghi “fresh/denied/limited”.

Đừng mặc định **uninstall luôn xóa mọi lịch sử permission, backup, Keychain hoặc user choices theo cùng cách trên tất cả OS**. Trên iOS, nhiều thứ lưu ngoài app container; trên Android, backup/restore/permission flags có thể làm trạng thái khác kỳ vọng. **Quan sát state qua API và UI trước khi chạy**.

### 10.5. Mẫu metadata test

~~~text
Test ID: Pxx
Platform: Android/iOS/iPadOS
OS version + build:
Device model + managed/non-managed:
App build / targetSdk or deployment target:
Permission/API/feature:
Precondition (OS permission + app state):
Network/account/tenant:
Action sequence:
Expected UI + API + local data behavior:
Actual observation:
Evidence (redacted screenshots, logs, recording):
Status: PASS / FAIL / NOT RUN:
Known limitation / follow-up:
~~~

Một screenshot dialog không đủ chứng minh API đã ngừng thu thập dữ liệu sau khi user nhấn Deny. Cần kết hợp **OS permission state, resource operations, UI và dữ liệu đã ghi/gửi**, tùy rủi ro tính năng.

## 11. Quy trình test thủ công trên thiết bị Android

### 11.1. Xác minh build và trạng thái ban đầu

Trước test, người kiểm thử cần ghi lại:

1. Model/Android version/target SDK và build variant.
2. Manifest thực của build, các permission mà app yêu cầu.
3. Account test A/T1, dữ liệu R-101 và trạng thái quyền backend.
4. Trạng thái **Camera/Microphone/Location/Photos/Notifications** đang được cấp hay không.
5. App có đang chạy, bị dừng, nền hoặc cần cold start không.
6. Thiết bị có bật **system privacy controls**, location services và các hạn chế quản trị không.

Không giả định clean install nếu app được restore dữ liệu từ backup hoặc có permission policy trước đó. Trên thiết bị riêng của người kiểm thử, chỉ sửa quyền **của app test** và không can thiệp vào quyền các app khác.

### 11.2. Test lần đầu xin camera

**Precondition:** camera permission chưa được cấp, trạng thái lịch sử prompt đã được xác minh, app ở foreground và hardware hoạt động.

~~~text
1. Launch FieldNotes -> vào R-101 -> Chụp ảnh.
2. Quan sát in-app rationale (nếu sản phẩm có thiết kế).
3. System dialog xuất hiện khi API/OS cần quyền.
4. Nhấn "Cho phép" theo tùy chọn OS hỗ trợ.
5. Camera preview hoạt động và người dùng chụp ảnh thử P-01.
6. Chờ file được commit, kiểm tra attachment thuộc R-101.
7. Đóng/mở lại editor, P-01 vẫn hiển thị đúng.
8. Kiểm tra log không có ảnh gốc/token/đường dẫn nhạy cảm.
~~~

Expected không chỉ là dialog biến mất: camera session phải hoạt động đúng, file có nội dung, repository lưu owner A/T1 và UI không báo đã đồng bộ server nếu chỉ lưu local.

### 11.3. Test Deny và repeated denial

Thiết lập fixture độc lập, chọn **Từ chối** tại system prompt:

~~~text
1. User nhấn Chụp ảnh.
2. System permission prompt -> chọn Deny.
3. Camera không được mở theo đường yêu cầu quyền.
4. UI hiển thị lý do ngắn và lựa chọn "Chọn ảnh có sẵn"
   hoặc "Tiếp tục không có ảnh" theo business policy.
5. Bấm thử lại trong phạm vi hợp lý.
6. Nếu OS không còn hiển thị prompt, không loop vô hạn;
   hiển thị đường Settings hoặc fallback phù hợp.
7. Quay lại editor, nội dung nháp cũ vẫn được giữ.
~~~

Không ghi số lần từ chối “chính xác 2 lần thì vĩnh viễn” như một quy tắc phổ quát. Kiểm tra hành vi thực của OS/target và lưu bằng chứng. Test thêm **từ chối nhưng vẫn đăng nhập/sửa nội dung văn bản được**, nếu việc chụp ảnh không phải điều kiện bắt buộc.

### 11.4. Test thay đổi permission trong Settings

~~~text
1. Cấp Camera permission rồi mở R-101.
2. Đưa app vào background.
3. Mở OS Settings -> Apps -> FieldNotes -> Permissions -> Camera.
4. Chọn tùy chọn từ chối phù hợp phiên bản OS.
5. Quay lại app bằng app switcher/launcher.
6. Quan sát UI recheck và thử Chụp ảnh mới.
7. Quay lại Settings, cấp lại quyền; vào app và thử lại.
~~~

**Tên menu Settings có thể thay đổi theo Android/OEM.** Không hardcode hướng dẫn click bằng vị trí pixel cho mọi thiết bị. Expected: ứng dụng không dùng state granted stale, không crash, có đường phục hồi sau khi user cấp lại và không chụp lén khi quay về.

### 11.5. Test one-time permission

Trên Android hỗ trợ:

1. Reset fixture và mở chức năng yêu cầu camera/microphone/location tương ứng.
2. Chọn **Only this time** khi OS hiển thị.
3. Dùng tính năng trong điều kiện được cấp, ghi permission state.
4. Đưa app vào nền, thực hiện các điều kiện vòng đời theo OS/test plan.
5. Đợi/quan sát OS có thu hồi permission theo cơ chế của phiên bản (không cố định thời gian giả).
6. Mở lại app hoặc sau khi process bị kết thúc, thử tác vụ một lần nữa.
7. Xác nhận app đọc trạng thái hiện hành và yêu cầu lại nếu cần, không giả vờ đã có quyền vĩnh viễn.

**Không trộn kết quả A5 one-time với A1 granted lâu dài**. Nếu trên OS/device không có lựa chọn Only this time cho quyền đang thử, đánh dấu NOT APPLICABLE hoặc NOT RUN theo hệ thống báo cáo, không bịa rằng user đã chọn.

### 11.6. Test vị trí: cho gần đúng, từ chối precise

~~~text
1. Mở R-101 -> Gắn vị trí.
2. Cấp approximate/coarse nhưng không cấp precise nếu OS hỗ trợ.
3. Kiểm tra app hiển thị "Vị trí gần đúng".
4. Không dùng tọa độ đó làm "chứng cứ GPS chính xác" của báo cáo.
5. Người dùng có thể sửa địa điểm thủ công nếu nghiệp vụ cho phép.
6. Chuyển precise/approximate trong Settings.
7. App recheck và cập nhật dạng accuracy, không giữ label cũ.
~~~

Kiểm tra API trả location kèm metadata accuracy và permission mode phù hợp. Nếu tín hiệu không có, phân loại **temporarily unavailable** thay vì tự đổi thành denied.

### 11.7. Test selected photos

Trên OS/target dùng selected photos permissions hoặc Photo Picker:

1. Chuẩn bị P-01, P-02, P-03 giả trong media library.
2. Cho user chọn P-01/P-02, để P-03 ngoài tập được chọn.
3. Đính kèm P-01/P-02 và xác minh chỉ dữ liệu được chọn được xử lý.
4. Thử đổi selection hoặc revoke (theo đường OS tương ứng).
5. Kiểm tra URI/attachment sau khi selection đổi hoặc app relaunch.
6. Chỉ lưu bản sao vào app-private storage nếu nghiệp vụ và privacy policy yêu cầu.

**Tách Android Photo Picker khỏi runtime selected media permission** trong test report. Dùng Photo Picker không chứng minh user đã cấp READ_MEDIA_IMAGES full/partial; hai API có mô hình quyền khác.

### 11.8. Test notification runtime và channel

Trên Android hỗ trợ runtime POST_NOTIFICATIONS:

~~~text
Scenario A: user denies notification.
  -> app vẫn lưu/đồng bộ R-101 theo quyền nghiệp vụ;
  -> thông báo in-app về tiến trình hoạt động;
  -> không hứa status notification sẽ hiện trên hệ thống.

Scenario B: notification permission granted, channel disabled.
  -> worker/network state vẫn đúng;
  -> UI không coi notification không hiện là upload fail.

Scenario C: permission changed from Settings.
  -> app cập nhật UX, không request loop.
~~~

Nếu notification thuộc loại có ngoại lệ theo OS, kiểm tra **đúng loại** đang sử dụng và không suy từ một exemption sang quyền gửi mọi thông báo.

### 11.9. Test camera/microphone privacy toggles

Trên thiết bị hỗ trợ camera/microphone privacy controls:

- Cấp OS permission cho app.
- Tắt microphone/camera qua quyền riêng tư cấp thiết bị.
- Mở tính năng ghi âm/chụp ảnh; app xử lý resource unavailable/disabled mà không tuyên bố permission user mới bị denied.
- Bật lại privacy control, thử tiếp tục theo hành động user.
- Kiểm tra không còn camera/microphone session hoặc recording background ngoài ý muốn.

**Một permission grant là điều kiện cần, không phải đảm bảo resource luôn sẵn**.

## 12. Quy trình test thủ công trên iPhone/iPad thật

### 12.1. Chuẩn bị trạng thái privacy thực

Ghi:

~~~text
Device: iPhone/iPad model
iOS/iPadOS version:
App version/build + bundle ID:
Info.plist usage descriptions:
Keychain/session state:
Photos library test items:
Location services and Precise Location setting:
Notification settings/Focus:
MDM/restrictions:
~~~

Đối với một **permission chưa từng được hỏi**, cần có cách thiết lập kiểm chứng trên môi trường thử. **Delete App/reinstall không chắc là cùng khái niệm với Reset Location & Privacy hoặc một quyền đã bị giới hạn bởi MDM**; vì vậy quan sát trạng thái qua framework và Settings trước khi khẳng định fresh.

### 12.2. Camera chưa hỏi và Denied

~~~text
1. Mở FieldNotes, chọn report R-101, nhấn Chụp ảnh.
2. Quan sát purpose string từ Info.plist khi OS hỏi.
3. Chọn Don't Allow.
4. Kiểm tra không tạo AVCaptureSession/ảnh hợp lệ ngoài quyền.
5. UI giải thích và cung cấp lựa chọn dùng PhotosPicker/viết ghi chú.
6. Thử lại, xác nhận không ép iOS hiện prompt như lần đầu.
7. Mở app Settings để thay đổi Camera, quay lại app.
8. Kiểm tra recheck khi scene active và thao tác camera mới chỉ bắt đầu khi user yêu cầu.
~~~

Nếu thiết bị restricted bởi Screen Time/MDM, đừng bảo người dùng bấm lại để tự vượt restriction. Có thể cần quản trị viên/parental control hoặc đường không dùng camera.

### 12.3. Photos: Limited, Full và picker

Chuẩn bị P-01/P-02/P-03 giả, chạy **ba fixture khác nhau**:

| Fixture | Quyền/cách chọn | Expected |
| --- | --- | --- |
| **I-Photo-Limited** | PHPhotoLibrary chỉ được xem selected items. | App chỉ liệt kê/xử lý allowed assets, cập nhật khi user đổi selection. |
| **I-Photo-Full** | Quyền full Photos theo framework và purpose. | App chỉ dùng dữ liệu cần thiết, không upload toàn library tự động. |
| **I-Photo-Picker** | PhotosPicker/PHPicker do user chủ động chọn. | App nhận item được chọn mà không yêu cầu broad library authorization không cần thiết. |

Thử **user rút bớt selected photos**, mở app lại và kiểm tra thumbnail/URI/asset references. Đừng mặc định ảnh P-01 đã copy hợp lệ vào app-private storage tự biến mất sau khi rút quyền Photos: **bản sao local và dữ liệu nguồn có vòng đời riêng**, phải theo chính sách retention và consent.

### 12.4. Location Reduced Accuracy/When In Use/Always

~~~text
1. User chọn thêm vị trí.
2. Cấp When In Use nhưng tắt Precise Location khi OS cho phép.
3. Kiểm tra Core Location trả mode reducedAccuracy.
4. UI không tự hiện tọa độ như bản đo chính xác.
5. Chuyển Precise Location trong Settings, trở lại app.
6. Kiểm tra delegate/scene recheck và metadata cập nhật.
7. Thử Denied và Location Services Off như hai fixture riêng.
8. Nếu app thực sự dùng Always/background, thử riêng
   cả entitlement, authorization và lifecycle theo OS.
~~~

Không xin Always khi use case chỉ cần một tọa độ lúc user nhấn nút. Nếu user từ chối, ứng dụng có thể cho chọn địa điểm thủ công tùy nghiệp vụ.

### 12.5. Notifications: provisional và Focus

Một plan:

~~~text
NOT_DETERMINED:
  request khi tính năng cần giải thích -> quan sát phản hồi.

DENIED:
  app hiển thị in-app sync status, không loop request.

AUTHORIZED:
  send local test notification, quan sát settings thực.

PROVISIONAL (nếu OS/flow hỗ trợ):
  không suy là full visible alert permission.

FOCUS / user presentation settings:
  phân biệt notification không hiện vì presentation
  với permission denied hoặc gửi thất bại.
~~~

Với push notification, còn phải kiểm tra APNs registration, delivery, network và backend; một permission state authorized không tự chứng minh push đã được gửi/nhận.

### 12.6. App background, locked device và scene restoration

Thử:

1. Đang mở màn hình ảnh/âm thanh, app chuyển nền.
2. Khóa iPhone, chờ OS thực hiện quy tắc lifecycle.
3. Mở lại app hoặc cold start sau termination.
4. Xác nhận permission và resource được kiểm tra lại.
5. Màn hình không tự bật microphone/camera nếu không còn user action thích hợp.
6. Draft đã lưu bền và các ảnh đã commit không mất vì permission prompt bị gián đoạn.
7. Khi iPad có nhiều scene, không cho scene khác tự phát động thao tác nhạy cảm chỉ do state chung đổi.

**Thời điểm OS dừng/suspend process không cố định**; đừng đặt một timer để giả rằng app luôn bị kill sau đúng N giây.

### 12.7. Purpose description và quyền thực của thiết bị

Ngoài ảnh chụp màn hình hệ thống, kiểm tra:

- App không gọi API protected trước khi có purpose string cần thiết.
- Dòng mô tả nói đúng mục đích sử dụng và màn hình chức năng.
- Nếu feature bị loại khỏi release, permission/usage descriptions dư được xem xét lại.
- Denied/Restricted có thông điệp phù hợp, không nói user có thể tự thay đổi MDM policy nếu không đúng.
- Các yêu cầu ATT, Contacts, Calendar, HealthKit hoặc Bluetooth (nếu có) có test chuyên biệt, không gom vào “camera test pass”.

## 13. Tự động hóa kiểm thử: giả lập state và kiểm tra OS thực

### 13.1. Ba cấp độ automation cần tách

| Cấp độ | Công cụ ví dụ | Có thể chứng minh | Chưa chứng minh |
| --- | --- | --- | --- |
| **Unit test domain** | Kotlin JUnit/coroutines test, Swift XCTest. | UI state chuyển đúng với Granted/Denied/Limited/Revoked giả. | Permission dialog và OS behavior thật. |
| **Integration/UI test** | Android instrumentation, Espresso/Compose UI Test, XCTest/XCUITest. | UI fallback, request callback, navigation, draft không mất trên OS/test harness. | Mọi đời thiết bị/OEM, mọi policy MDM và lifetime của one-time grant. |
| **Device-system test** | Chạy trên điện thoại thật, thao tác Settings, camera, location, notifications, privacy toggles. | Hành vi trong môi trường thiết bị/OS/build được ghi. | Các nền tảng/OS khác chưa thử, đặc biệt policy doanh nghiệp. |

Không nên biến **permission-state fake** thành source of truth của những integration tests cần đo OS behavior. Có thể chạy cả hai loại: fake để test nhanh nhiều nhánh, thiết bị thật để xác minh điểm giao giữa app và hệ điều hành.

### 13.2. Android fake permission state có chuyển tiếp

~~~kotlin
sealed interface PermissionDecision {
    data object NotRequested : PermissionDecision
    data object Granted : PermissionDecision
    data object Denied : PermissionDecision
    data object Restricted : PermissionDecision
}

class PermissionPresenter {
    fun chooseAction(state: PermissionDecision): String =
        when (state) {
            PermissionDecision.NotRequested -> "REQUEST"
            PermissionDecision.Granted -> "OPEN_CAMERA"
            PermissionDecision.Denied -> "SHOW_FALLBACK"
            PermissionDecision.Restricted -> "EXPLAIN_POLICY"
        }
}

class PermissionPresenterTest {
    @Test
    fun deniedDoesNotOpenCamera() {
        val presenter = PermissionPresenter()
        assertEquals(
            "SHOW_FALLBACK",
            presenter.chooseAction(PermissionDecision.Denied)
        )
    }
}
~~~

**Đây là test logic minh họa**, cần imports JUnit và cấu trúc project thực. Nó chưa thử Activity Result API hoặc hardware. Kết quả test phù hợp là **UNIT_PASS_DENIED_BRANCH**, không được ghi **DEVICE_CAMERA_DENIED_PASS** nếu chưa thao tác với OS.

### 13.3. Android Compose UI Test

Giả định màn hình có semantic test tags:

~~~kotlin
@Composable
fun CapturePermissionPanel(
    cameraAvailable: Boolean,
    onCapture: () -> Unit,
    onChoosePhoto: () -> Unit
) {
    Column {
        if (cameraAvailable) {
            Button(
                onClick = onCapture,
                modifier = Modifier.testTag("capture_photo")
            ) {
                Text("Chụp ảnh")
            }
        } else {
            Text(
                "Bạn có thể chọn ảnh hoặc tiếp tục không có ảnh",
                modifier = Modifier.testTag("camera_fallback")
            )
            Button(
                onClick = onChoosePhoto,
                modifier = Modifier.testTag("choose_photo")
            ) {
                Text("Chọn ảnh")
            }
        }
    }
}
~~~

Một UI test có thể assert:

~~~kotlin
@Test
fun deniedCameraStillOffersPhotoPicker() {
    composeTestRule.setContent {
        CapturePermissionPanel(
            cameraAvailable = false,
            onCapture = {},
            onChoosePhoto = {}
        )
    }

    composeTestRule
        .onNodeWithTag("camera_fallback")
        .assertExists()
    composeTestRule
        .onNodeWithTag("choose_photo")
        .assertIsDisplayed()
}
~~~

**Các imports, composeTestRule và runner là giả định của dự án.** Test này chứng minh UI có fallback khi **được truyền cameraAvailable=false**, chưa chứng minh Android đã từ chối permission hoặc Photo Picker thật hoạt động. Để kiểm tra OS prompt cần **instrumentation/device flow** và precondition runtime grant đúng.

### 13.4. Dùng ADB với giới hạn rõ ràng

Trong môi trường QA Android của tổ chức, các lệnh ADB hỗ trợ trên thiết bị thử có thể giúp quan sát/thiết lập runtime permissions. Ví dụ minh họa:

~~~sh
adb shell pm list permissions -d -g
adb shell pm grant com.example.fieldnotes android.permission.CAMERA
adb shell pm revoke com.example.fieldnotes android.permission.CAMERA
~~~

**Đây không phải các lệnh đã được chạy**. Tên package giả; chỉ dùng trên **thiết bị test và app được cho phép**, không điều chỉnh quyền của người khác. Kết quả của pm grant/revoke phụ thuộc declared permissions, OS, user/profile, policy, target SDK và loại permission. **ADB thay đổi permission không đồng nghĩa đã tái hiện lịch sử system dialog/one-time hoặc trạng thái user chọn**, nên cần test manual cho các ca đó.

Không cố sửa **permission flags hoặc app ops** bằng lệnh không được hỗ trợ/không rõ hậu quả trên máy người dùng thật để “ép PASS”. Nếu sử dụng automation chuyên biệt, ghi lại những thay đổi đã thực hiện, khôi phục môi trường test và kiểm tra trạng thái sau lệnh.

### 13.5. iOS XCTest test logic vs XCUITest system alert

Trong XCTest, fake provider có thể phát trạng thái:

~~~swift
import XCTest

enum CameraGateDecision {
    case ready
    case askPermission
    case fallback
}

struct CameraGate {
    func evaluate(_ status: CameraPermissionState)
        -> CameraGateDecision {
        switch status {
        case .authorized:
            return .ready
        case .notDetermined:
            return .askPermission
        case .denied, .restricted:
            return .fallback
        }
    }
}

final class CameraGateTests: XCTestCase {
    func testDeniedSelectsFallback() {
        let result = CameraGate().evaluate(.denied)
        XCTAssertTrue(result == .fallback)
    }
}
~~~

**CameraPermissionState** là enum được định nghĩa ở mục 7; test sử dụng equality của enum không associated values. Với UI automation, XCUITest có cơ chế thao tác **Springboard alerts** trong tình huống phù hợp và test target được cấu hình, nhưng việc reset TCC/test privacy phải được thiết kế theo simulator/device capabilities. **Không dùng UI automation để cố vượt qua quyết định của người dùng trên thiết bị không thuộc QA**.

### 13.6. Kiểm thử thay đổi permission từ bên ngoài app

Đây là điểm unit test thường bỏ qua. Một test device:

~~~text
Precondition: CAMERA = granted, FieldNotes đang có draft R-101.
Action:
  - App vào nền.
  - Tester mở Settings và revoke Camera.
  - Tester quay lại FieldNotes.
Expected:
  - app đọc permission mới;
  - camera không hoạt động với state cũ;
  - dữ liệu R-101 trước đó vẫn đúng;
  - không có crash/recording ngoài ý muốn.
Evidence:
  - OS Settings state + app UI + sanitized application log.
~~~

Nếu muốn tự động hóa Settings navigation bằng UI automation, cần cấu hình riêng cho OS/device và có thể kém ổn định do giao diện Settings thay đổi; không thay thế bằng việc gọi fake callback rồi tuyên bố đã thử quyền bị user revoke từ Settings.

### 13.7. Khi nào cần chạy test manual bắt buộc?

Các kịch bản nên có kiểm thử device thực hoặc thủ công có kiểm soát:

- Android **Only this time**, auto-reset và thay đổi ngoài app.
- Android selected photos behavior trên target/OS được hỗ trợ.
- Privacy toggle camera/microphone và resource contention.
- iOS **Photos limited selection** và thay đổi selection.
- iOS **Reduced Accuracy/When In Use** với trạng thái location services.
- iOS notifications presentation (provisional, Focus), khi nghiệp vụ phụ thuộc.
- Device lock, multi-window/multi-scene hoặc MDM-restricted.
- Kiểm thử camera/microphone sensor thật, file được lưu đúng.

Khi thiếu môi trường, ghi **NOT RUN/known risk**. Một bài test chạy trên simulator có giá trị nhưng phải được mô tả là **SIMULATOR**, không gắn nhãn **DEVICE_REAL**.

## 14. Permission và vòng đời: những race cần ép để thấy lỗi

### 14.1. Quyền bị thu hồi trước khi async callback trở về

~~~mermaid
sequenceDiagram
    actor U as Tester
    participant APP as FieldNotes
    participant OS as Android/iOS
    participant REPO as Repository
    U->>APP: Nhấn Chụp ảnh
    APP->>OS: Request permission
    OS-->>APP: Grant
    APP->>OS: Bắt đầu camera session
    U->>OS: Thay permission/privacy setting
    OS-->>APP: Session unavailable/revoked theo OS
    APP->>REPO: Chỉ commit ảnh nếu file hợp lệ và đúng owner
    REPO-->>APP: Success hoặc controlled failure
    APP-->>U: Cập nhật UI phù hợp, không báo thành công giả
~~~

Không giả định OS luôn gọi một **callback revoke duy nhất và đúng thời điểm** cho mọi permission. Test cần quan sát **kết quả cuối**, lỗi camera/audio/location và cách app recheck/release resource.

### 14.2. Quyền được cấp nhưng user đã rời màn hình

~~~text
t0: User bấm Chụp ảnh, OS dialog xuất hiện.
t1: App/navigation thay đổi vì event khác.
t2: User cấp quyền.
t3: Callback permission trả về khi editor không còn active.
Expected:
  không tự start camera ở route mới;
  không gắn ảnh vào report không còn được chọn;
  có thể cập nhật permission state cho lần dùng sau.
~~~

Việc OS đã cấp quyền **không tạo một lệnh UI mới** để truy cập cảm biến nếu người dùng không còn đang thực hiện thao tác gốc. Dùng **requestId/operation owner/scene identity** cho continuation.

### 14.3. Quyền còn nhưng account đổi

~~~text
T0: A/T1 đang ở R-101, Camera = authorized.
T1: User logout A, login B/T2.
T2: Một callback ảnh của camera A hoàn tất.
T3: Repository không được đính ảnh vào report của B.
~~~

OS permission thường theo app/thiết bị chứ **không phải theo tài khoản backend A/B**. B có thể vẫn được dùng camera để tạo ảnh mới cho report B nếu feature hợp lệ, nhưng **dữ liệu được thu thập trước đó dưới A** phải có scope/owner đúng. Test quyền OS và cross-account privacy là hai trục riêng.

### 14.4. Permission dialog và rotation/process death

Android Activity có thể recreate khi configuration change, iOS scene có thể thay đổi trạng thái trong lúc system prompt đang mở. Test:

1. Trigger permission prompt khi có form dirty.
2. Thay đổi orientation hoặc đưa app nền theo phạm vi OS cho phép.
3. Quan sát callback được gửi về **owner hiện hành** hoặc app xử lý missing result an toàn.
4. Đảm bảo không hiện hai prompt/lưu đúp file/điều hướng tới màn hình đã hủy.
5. Nếu process death xảy ra, app đọc lại quyền và trạng thái local thay vì dựa boolean memory cũ.

Không suy rằng rotation và process death giống nhau. Với Android, Activity Result API hỗ trợ lifecycle-aware đăng ký; **vị trí và thứ tự đăng ký launcher** cũng phải được thiết kế ổn định khi Activity recreate.

### 14.5. Background location và foreground service

Nếu sản phẩm **không có yêu cầu background location**, test khẳng định ứng dụng không xin quyền và không thu thập vị trí nền. Nếu có, test riêng:

- Lý do nghiệp vụ thực sự cần background.
- Grant while-in-use so với background/Always.
- Điều kiện app foreground/background và device locked.
- Foreground service type/notification hoặc background mode đúng OS.
- Revoke permission khi tác vụ đang chạy.
- Pin/network/OS scheduling không tạo lời hứa chạy liên tục vô điều kiện.
- Dữ liệu location được gắn account/session, retention và audit theo policy.

**Có quyền nhưng OS không cho khởi chạy tác vụ nền** là trường hợp riêng, không được báo chung “permission denied”.

### 14.6. Không xóa dữ liệu cũ chỉ vì quyền mới bị từ chối

Khi user thu hồi microphone, ứng dụng không còn được **thu âm mới** theo quyền đó. Nhưng một bản ghi âm trước đã được lưu trong sandbox có thể vẫn tồn tại, và bản đã upload lên server có retention riêng. Test cần:

1. Dừng và giải phóng **thu thập mới**.
2. Tuân thủ UX/quy định về **xóa dữ liệu đã thu thập** nếu người dùng yêu cầu.
3. Không xóa vô điều kiện local draft quý giá chỉ vì permission bị denied.
4. Không tiếp tục upload dưới account khác khi callback đến muộn.
5. Phân biệt **revocation OS permission** với **withdrawal of consent/data deletion**.

Không tuyên bố “tắt quyền Camera sẽ xóa toàn bộ ảnh đã gửi” nếu sản phẩm không thực hiện rõ thao tác đó qua backend và các bản sao.

## 15. Quyền riêng tư sau khi hệ điều hành đã cho phép

### 15.1. Permission được cấp không tự cho phép thu thập vô hạn

Ứng dụng nên thiết kế một **privacy data flow** cho từng feature:

~~~mermaid
flowchart LR
    REQUEST["User chủ động yêu cầu tính năng"] --> OS["OS permission / Picker grant"]
    OS --> COLLECT["Thu thập tối thiểu"]
    COLLECT --> LOCAL["Lưu local đúng owner và bảo vệ"]
    LOCAL --> CHOICE["User xác nhận gửi/chia sẻ"]
    CHOICE --> SERVER["Backend với authorization"]
    SERVER --> RETAIN["Retention, access, deletion policy"]
~~~

Ví dụ user cho phép Location để gắn **một tọa độ vào biên bản** không có nghĩa app được tự ghi lại đường đi liên tục; user chọn hai ảnh qua picker không có nghĩa app có thể scan toàn bộ thư viện. **Data minimization** nên được kiểm chứng bằng cả API calls và dữ liệu thực được lưu/đưa lên mạng.

### 15.2. Tránh thu thập “phòng khi cần”

Những hành vi nên bị coi là lỗi hoặc cần xem xét lại:

- Yêu cầu CAMERA, MICROPHONE, LOCATION, CONTACTS ngay khi mở app dù người dùng chỉ đọc một ghi chú.
- Thu thập EXIF/GPS từ ảnh mà không có mục đích rõ, rồi upload không thông báo.
- Bật precise location mặc định trong nghiệp vụ chỉ cần tên khu vực.
- Ghi âm khi user đang ở màn hình khác hoặc app background ngoài chính sách.
- Đồng bộ toàn bộ ảnh đã chọn trước đây sau khi user đổi ý, không dựa trạng thái tác vụ/hợp đồng.
- Dùng quyền notification để quảng bá một mục đích khác với nhu cầu user vừa chấp nhận.

**Test yêu cầu tối thiểu**: khi user chỉ mở R-101 để đọc text, không nên thấy camera/microphone/location request nếu không có chức năng tương ứng đang được dùng.

### 15.3. Quyền OS và lựa chọn gửi dữ liệu

FieldNotes có thể cho phép:

~~~text
User grants Camera -> chụp P-01 -> lưu cục bộ.
User chưa bấm Gửi báo cáo -> P-01 vẫn là local draft.
User bấm Gửi -> backend kiểm tra quyền EDIT R-101.
User tắt Camera sau đó -> không chụp mới.
User yêu cầu xóa P-01 -> xử lý xóa local/server theo policy.
~~~

Test cần phân biệt:

- **OS permission**: app có thể gọi camera.
- **User intent**: chụp ảnh này.
- **Business action**: gắn ảnh vào report.
- **Sync decision**: gửi lên server hay lưu nháp chờ điều kiện.
- **Data deletion**: xóa ảnh đã lưu ở những kho phù hợp.

Không gộp tất cả vào một biến **consent=true**.

### 15.4. Trạng thái “đã cấp” có thể vẫn cần một thông báo quyền riêng tư

Ví dụ người dùng đã cấp Location trong một chức năng trước đó, nhưng nay app bổ sung tính năng **chia sẻ vị trí báo cáo cho quản lý**. Trước khi thay đổi cách sử dụng hoặc người nhận dữ liệu, cần thiết kế disclosure/consent theo chính sách sản phẩm, nền tảng và pháp luật áp dụng. **Không chỉ dựa vào OS location grant cũ** để hợp pháp hóa mục đích mới.

Tương tự, người dùng cấp Photos limited access không có nghĩa có thể upload những ảnh được chọn mà không cần confirmation về báo cáo/đối tượng nhận nếu nghiệp vụ yêu cầu.

### 15.5. Sensitive telemetry và test artifacts

Các bằng chứng test thường bị chia sẻ vào ticket, CI artifacts, chat nội bộ hoặc hệ thống báo lỗi. Chúng có thể chứa:

- Nội dung ảnh, video hoặc audio thực.
- Tọa độ chính xác, tên Wi-Fi, địa chỉ/số điện thoại.
- Email/tên account và định danh tenant.
- Access/refresh token, signed upload URL, API headers.
- Screenshots của màn hình khóa với thông báo riêng tư.

Chỉ dùng **test data giả và trace IDs không nhạy cảm**, crop/blur thông tin dư, giới hạn quyền truy cập/retention. Không cần upload một bản ghi âm thật để chứng minh user đã nhấn Deny: dùng **expected state, API log đã làm sạch và file absence/presence assertions**.

### 15.6. Privacy indicator và data collection audit

Trên OS hỗ trợ, camera/microphone privacy indicators và lịch sử truy cập quyền có thể giúp phát hiện việc sử dụng cảm biến ngoài ý muốn. Nhưng chúng chỉ là **một nguồn evidence**:

1. Quan sát indicator khi camera/microphone đang hoạt động theo thao tác user.
2. Dừng/đóng màn hình, xác minh tài nguyên được giải phóng.
3. Kiểm tra indicator không còn cho thấy app thu thập trong điều kiện không được phép.
4. Đối chiếu số file được tạo và request network tới backend.
5. Xem telemetry có vô tình ghi nội dung hay không.

Không suy **không thấy indicator = chắc chắn không thu thập** trên mọi phiên bản/thiết bị. Trạng thái sensor, OS audit và code path cần được xem cùng nhau.

### 15.7. Data deletion, account switch và permission revoked

Nếu A chuyển sang B sau khi chụp P-01:

- OS CAMERA permission có thể vẫn granted cho cả app.
- Nhưng P-01 thuộc **report A/T1**; B không tự được quyền xem.
- Tác vụ upload của A phải giữ owner A và session phù hợp; không tự lấy credential B.
- Các thumbnail trong image cache phải được phân vùng/ẩn theo active account.
- User có thể cần lựa chọn giữ/xóa draft A theo policy.

**Đổi account là thay ranh giới dữ liệu, không phải reset permission của OS.** Mỗi lần thay quyền tài khoản hay backend, test cả quyền hệ điều hành và nội dung đang được hiển thị.

### 15.8. Chính sách phát hành và pháp lý

Các store/platform có yêu cầu về **mô tả quyền, purpose, tracking, background location, collection/retention, privacy labels và manifest declarations** có thể thay đổi. Đội dự án cần xem xét tài liệu hiện hành của Android/Apple, tổ chức và khu vực pháp lý liên quan trước release. Không đưa một tuyên bố “luôn hợp pháp” vào bài học chỉ dựa trên việc API hiển thị dialog chuẩn.

## 16. Chẩn đoán nhanh: từ triệu chứng tới lớp có lỗi

### 16.1. Bảng triage theo triệu chứng

| Triệu chứng | Giả thuyết hợp lý | Cách kiểm tra |
| --- | --- | --- |
| **Prompt không xuất hiện lần đầu** | Quyền đã được cấp/từ chối trước đó; không khai báo permission/Info.plist; API không cần quyền đó; OS policy. | Kiểm tra API state, manifest/purpose, fixture và hệ điều hành thật. |
| **Android request trả denied ngay** | Lịch sử từ chối, policy, feature không hợp lệ hoặc target/OS condition. | Đọc checkSelfPermission, rationale và system permission settings. |
| **iOS request không hiển thị dialog lần hai** | Quyền đã có quyết định denied/authorized/restricted. | AV/Photos/Location framework status; hướng Settings đúng. |
| **OS báo Granted nhưng camera đen** | Camera busy/privacy toggle/hardware/session lifecycle. | Test app khác/hardware, release camera session và OS indicator. |
| **Ảnh được chọn nhưng app không đọc được** | URI/file provider đã mất grant, cloud file không tải, copy thất bại. | Kiểm tra picker result, URI grant và file integrity. |
| **Android vị trí quá thô** | User chỉ cấp approximate hoặc GPS signal kém. | Coarse/fine grant, accuracy metadata, device location services. |
| **iOS location mode là reduced** | User tắt Precise Location, loại permission khác với accuracy. | CLLocationManager accuracyAuthorization. |
| **Không có notification** | Runtime grant, channel, Focus/DND, scheduling, push delivery. | Tách permission state, channel, delivery logs và OS presentation. |
| **Không thu âm được dù microphone granted** | Mic privacy toggle, audio session, hardware contention, lifecycle. | Device controls, audio session errors, file output. |
| **Đổi Settings rồi app vẫn hiện Available** | UI cache bool, không recheck onResume/scene active. | Trace lifecycle và OS status đọc lại. |
| **App crash sau revoke khi camera đang mở** | Camera session không xử lý resource invalidation. | OS diagnostics, session lifecycle, controlled failure test. |
| **B thấy ảnh A sau khi đổi account** | Cache/repository không partition, callback picker muộn. | Account scope, session generation, image cache key, DB owner. |
| **Từ chối một quyền làm app không dùng được** | Chặn toàn app thay vì degrade feature, không có fallback. | UX path denied/restricted và business requirements. |
| **Popup quyền xuất hiện liên tục** | Request gọi từ UI recomposition/onAppear hoặc retry loop. | Count request calls và reproduction steps. |
| **Mất draft khi hủy system permission prompt** | State chỉ lưu trong View/Activity memory. | Local transaction, lifecycle restore và error handling. |
| **Android emulator PASS, máy OEM FAIL** | Device policy, OS build, privacy control, camera impl khác. | Test device matrix, error categories và OEM traces. |
| **Xcode simulator PASS, iPhone FAIL** | Sensor thực, TCC state, background lifecycle, code signing khác. | Device logs, Info.plist và framework state thật. |

### 16.2. Cây quyết định

~~~mermaid
flowchart TD
    FEATURE["Tính năng cần dữ liệu nhạy cảm"] --> NEED{"Thật sự cần runtime permission?"}
    NEED -->|Không| PICKER["System picker/đường ít quyền"]
    NEED -->|Có| STATUS{"OS state hiện tại"}
    STATUS -->|Not requested| PROMPT["User action -> rationale -> request"]
    STATUS -->|Denied| FALLBACK["Fallback / Settings nếu phù hợp"]
    STATUS -->|Restricted| POLICY["Giải thích giới hạn chính sách"]
    STATUS -->|Granted hoặc Limited| CAP{"Capability và scope có đủ?"}
    PROMPT --> CAP
    CAP -->|Không| DEGRADED["Đổi UI, chọn đường thay thế"]
    CAP -->|Có| ACTION["Thực hiện hành động được user yêu cầu"]
    ACTION --> VALID{"Resource result và owner hợp lệ?"}
    VALID -->|Có| COMMIT["Commit local đúng account; sync có quyền riêng"]
    VALID -->|Không| ERROR["Controlled error; không báo success giả"]
~~~

Đây là **cây xử lý nghiệp vụ**, không là flow chính xác của mọi permission API. Quan trọng là test ghi được **nguyên nhân ở lớp OS, capability, account/authorization hay storage**, không gộp mọi lỗi thành “người dùng chưa cho quyền”.

### 16.3. Những workaround không nên dùng

| Cách sửa tạm | Vì sao sai |
| --- | --- |
| Request mọi permission ngay tại onboarding. | Không phù hợp thời điểm/mục đích, dễ từ chối và UX tệ. |
| Request liên tục tới khi user Allow. | Không tôn trọng lựa chọn user, có thể thành prompt loop. |
| Đọc camera status một lần lúc app launch. | Permission có thể đổi từ Settings/auto-reset/one-time. |
| Sử dụng quyền Photos toàn thư viện để chọn một ảnh. | Tăng phạm vi thu thập không cần thiết; picker có thể đủ. |
| Tắt system permission status check để tránh crash. | API vẫn bị OS chặn; ứng dụng báo thành công giả. |
| Khi Location denied thì gắn tọa độ mặc định. | Tạo dữ liệu sai, có thể gây lỗi nghiệp vụ nghiêm trọng. |
| Khi Camera denied thì xóa nháp R-101. | Mất dữ liệu không liên quan tới khả năng chụp ảnh mới. |
| Dùng token của account B gửi ảnh A sau callback muộn. | Rò dữ liệu chéo account và sai quyền backend. |
| Thấy dialog Allow là ghi PASS tất cả permission states. | Bỏ denied/limited/revoked/background; không có bằng chứng đầy đủ. |
| Tạo bản ghi âm/ảnh trong crash report để debug. | Tạo thêm một nơi chứa dữ liệu nhạy cảm. |

### 16.4. Mẫu log có phạm vi

~~~text
event=permission.check
platform=android
feature=camera_capture
result=DENIED
route=report_edit

event=permission.recheck
platform=ios
feature=photos
scope=LIMITED
source=scene_active

event=operation.blocked
feature=attach_photo
reason=ACCOUNT_SCOPE_CHANGED
~~~

**Không log raw coordinates, camera frames, microphone samples, selected photo paths, email hoặc token.** Một event đủ để phân loại behavior không cần chứa nội dung người dùng.

## 17. Ma trận 48 tình huống kiểm thử quyền trên thiết bị thật

Ma trận dưới đây là **đề xuất test cases**, **không phải kết quả thực thi**. Mỗi case phải xác định OS/target SDK/framework, loại quyền, trạng thái ban đầu, hành động, kết quả UI/API/storage và evidence. Các trạng thái **Only this time, selected photos, provisional, restricted** chỉ áp dụng khi OS/feature thực tế hỗ trợ; nếu không áp dụng thì ghi rõ thay vì giả lập một dialog không tồn tại.

### 17.1. Android camera, microphone và permission lifecycle

| Mã | Tiền điều kiện và hành động | Kỳ vọng chính |
| --- | --- | --- |
| **P01** | Android fresh permission; user nhấn Chụp ảnh. | Request đúng lúc, purpose rõ, không xin tại splash vô cớ. |
| **P02** | User chọn Allow camera; bắt đầu chụp P-01. | Camera session và file thực hợp lệ, note gắn đúng owner. |
| **P03** | User từ chối camera trong system prompt. | Không mở camera trái quyền; UI có đường thay thế, draft còn. |
| **P04** | User từ chối nhiều lần, OS không còn prompt thông thường. | Không loop request; Settings/fallback phù hợp. |
| **P05** | Camera đã cấp rồi user revoke từ Settings khi app nền. | App recheck khi resume, không dùng bool granted cũ. |
| **P06** | Camera permission vẫn Granted nhưng device privacy control chặn. | Nhận diện resource unavailable, không báo ảnh được chụp thành công. |
| **P07** | Camera đang bị app khác dùng. | Controlled error và retry/giải phóng resource; không nhầm với Denied. |
| **P08** | Android hỗ trợ Only this time, user chọn cho camera/mic. | Grant chỉ dùng trong phạm vi OS cho phép; state sau lifecycle được đọc lại. |
| **P09** | User deny RECORD_AUDIO rồi thử ghi chú âm thanh. | Không ghi âm; editor text và đường không microphone còn sử dụng được. |
| **P10** | Đang ghi âm rồi permission/device microphone bị chặn. | Thu âm dừng/đi vào controlled failure; không tạo file hoàn tất giả. |
| **P11** | Permission auto-reset sau thời gian không dùng, trên OS/test setup hỗ trợ. | App khởi động lại không giả quyền còn, hướng dẫn regrant đúng. |
| **P12** | Activity recreate/process death giữa permission flow. | Không mở camera hai lần, không mất draft đã commit, recheck sau cold start. |

### 17.2. Android location, Photos, Notifications và nền

| Mã | Tiền điều kiện và hành động | Kỳ vọng chính |
| --- | --- | --- |
| **P13** | Android hỗ trợ approximate; user chỉ cấp vị trí gần đúng. | UI/metadata phản ánh approximate, không giả tọa độ precise. |
| **P14** | User cho precise rồi đổi sang approximate trong Settings. | Recheck và cập nhật capability, không giữ mode cũ. |
| **P15** | User từ chối location hoặc tắt system location services. | Phân biệt denied vs services unavailable; có nhập tay nếu nghiệp vụ cho. |
| **P16** | App chỉ có while-in-use, chuyển nền. | Không thu thập location nền trái policy. |
| **P17** | App thật sự cần background location; thay đổi background grant khi tác vụ đang chạy. | Tôn trọng restriction/foreground service rules; xử lý thất bại an toàn. |
| **P18** | Android Photo Picker: user chọn P-01, bỏ P-02. | App chỉ nhận ảnh được chọn; không xin broad library permission không cần. |
| **P19** | Selected photos access trên OS/target hỗ trợ; chỉ cho P-01/P-02. | Không đọc P-03 chưa được chọn; xử lý user đổi selection. |
| **P20** | Permission media/URI bị revoke hoặc document provider không còn file. | Không crash, hiển thị relink/reselect, không mất draft text. |
| **P21** | Android 13+ POST_NOTIFICATIONS bị denied. | Core feature vẫn dùng được; không hứa status notification hiển thị. |
| **P22** | Notification permission granted nhưng channel blocked. | Phân biệt channel setting với sync/backend failure. |
| **P23** | Background worker upload ảnh đã lưu, user revoke Camera. | Upload dùng dữ liệu đã có theo policy; không mở camera mới. |
| **P24** | Work profile/MDM chặn camera/location nếu môi trường áp dụng. | UI nói giới hạn chính sách, không request vô hạn. |

### 17.3. iOS/iPadOS camera, microphone, Photos và location

| Mã | Tiền điều kiện và hành động | Kỳ vọng chính |
| --- | --- | --- |
| **P25** | Camera notDetermined; user nhấn chụp. | Purpose string đúng, request khi cần; state sau prompt được xử lý. |
| **P26** | Camera denied, user bấm chụp lại. | Không lặp system prompt giả; có Settings/fallback và draft không mất. |
| **P27** | Camera restricted do device/Screen Time/MDM theo fixture. | Không hứa user tự giải quyết qua Settings; có xử lý feature unavailable. |
| **P28** | Camera authorized, user revoke trong Settings. | Scene active recheck, session an toàn, không ảnh success giả. |
| **P29** | Microphone denied rồi user thử ghi âm. | Không mở recording trái quyền, text note vẫn hoạt động. |
| **P30** | Microphone authorized nhưng audio session/device không khả dụng. | Không quy chụp thành denied, file/recording state đúng. |
| **P31** | PHPhotoLibrary limited: chọn P-01/P-02 không chọn P-03. | Chỉ liệt kê/đọc tập được cấp, xử lý thay đổi selection. |
| **P32** | PhotosPicker chọn một ảnh, không cấp full Photos. | App dùng được ảnh được user chọn theo API; không tự xin broad access. |
| **P33** | Photos authorization denied/restricted khi user muốn đính kèm. | Có picker hoặc lựa chọn khác nếu khả thi; không crash. |
| **P34** | Core Location When In Use + reduced accuracy. | Dữ liệu/UX nêu độ chính xác hạn chế; không giả full accuracy. |
| **P35** | User đổi Precise Location trong Settings khi app nền. | Delegate/scene recheck phản ánh accuracy mới. |
| **P36** | Location denied, services off hoặc luôn hoạt động nền không được cấp. | Phân biệt các nguyên nhân và không thu thập ngoài quyền. |

### 17.4. iOS notifications, account/privacy và hồi quy xuyên nền tảng

| Mã | Tiền điều kiện và hành động | Kỳ vọng chính |
| --- | --- | --- |
| **P37** | iOS notification notDetermined, request theo feature. | OS status và in-app UX được phản ánh đúng, không request vô cớ. |
| **P38** | Notifications denied hoặc provisional (khi hỗ trợ). | Không đồng nhất provisional với full alert; in-app sync state còn. |
| **P39** | Authorized notifications nhưng Focus/notification settings hạn chế. | Không coi banner không xuất hiện là backend sync thất bại. |
| **P40** | User iOS đổi quyền Camera/Photos khi app background. | Recheck khi scene active; không dùng cached boolean. |
| **P41** | iPhone lock/app terminate giữa request hoặc capture. | Khôi phục form/permission đúng, không tự ghi âm/chụp lại. |
| **P42** | iPad có hai scenes, quyền chung đổi khi một scene dùng camera. | Các scene phản ánh hạn chế, không tự thao tác cảm biến cùng lúc. |
| **P43** | A đang dùng picker/camera, user đổi sang B trước callback. | Dữ liệu A không được gắn vào report B; scope/generation chặn. |
| **P44** | OS permission granted nhưng backend revoke EDIT R-101. | API không cho sửa, OS camera grant không vượt backend ACL. |
| **P45** | App cold start từ notification/deep link trong khi permission denied. | Điều hướng đúng report, không prompt unrelated hoặc mất destination. |
| **P46** | Chỉ đọc R-101, user chưa dùng camera/location/microphone. | Không có request/thu thập cảm biến không liên quan. |
| **P47** | User revoke permission sau khi P-01 đã lưu/upload. | Không thu thập mới; dữ liệu cũ theo retention/deletion policy, không xóa mù. |
| **P48** | Synthetic test PII/token trong media metadata hoặc logs. | Log/analytics/test artifacts không lưu raw secret, tọa độ/ảnh nhạy cảm ngoài policy. |

### 17.5. Nhóm test theo tầng chứng minh

| Nhóm | Ưu tiên môi trường | Kiểm tra tối thiểu |
| --- | --- | --- |
| P01–P12 | Android device + instrumentation; fake unit cho state. | System dialog, denied/one-time/revoke, resource session và form data. |
| P13–P24 | Android device đúng OS/target, media fixture, MDM khi dùng. | Accuracy, selected photos, POST_NOTIFICATIONS, background. |
| P25–P36 | iPhone/iPad thật, XCTest cho flow, fake API khi cần. | TCC, Photos limited, Core Location, camera/mic. |
| P37–P42 | iOS device có Notifications/Focus, iPad nếu hỗ trợ. | Presentation và scene/lifecycle thực. |
| P43–P48 | Android+iOS UI/repository + backend test + security review. | Account scoping, ACL, data minimization và telemetry. |

Một ca P44 không thể chứng minh chỉ bằng việc disable nút Edit trong UI; **backend phải từ chối PATCH trực tiếp khi user không có quyền**. Một ca P48 không thể chứng minh bằng việc không thấy PII trong một dòng log; cần kiểm tra các sink liên quan (crash, analytics, support bundle, server test traces) theo test scope.

### 17.6. Mẫu evidence khi quyền bị thu hồi

~~~text
Test ID: P05
OS: Android version and OEM (ghi giá trị thật khi chạy)
App build: FieldNotes test build, target SDK
Permission: CAMERA
Precondition:
  initial permission GRANTED
  R-101 local draft SAVED_LOCAL
Steps:
  1. Put app in background
  2. Revoke Camera in OS Settings
  3. Resume app
  4. Tap capture
Expected:
  current permission DENIED
  no camera session created under stale grant
  fallback displayed; draft R-101 unchanged
Actual: ...
Evidence:
  Settings screenshot with synthetic account,
  app UI screenshot and sanitized logs,
  local draft assertion
Status: PASS / FAIL / NOT RUN
~~~

Test report phải ghi **Actual** sau khi chạy. Với test chưa thực hiện, giữ **NOT RUN**, không sao chép nguyên “Expected” vào “Actual”. Hình ảnh chụp từ Settings hoặc thiết bị thật không được lộ nội dung ảnh cá nhân/địa chỉ của người kiểm thử.

### 17.7. Chọn tập regression theo mức rủi ro

Để release nhanh nhưng không bỏ điểm nguy hiểm, ưu tiên:

1. Camera denied và Settings revoke, local draft vẫn giữ.
2. Selected/Limited photos không vượt tập được chọn.
3. Location approximate/reduced accuracy không bị giả thành precise.
4. Microphone không tiếp tục ghi khi revoked/unavailable.
5. OS permission vs backend ACL tách biệt.
6. Cross-account A→B callback muộn không lộ ảnh.
7. One-time permission và process restart ở OS hỗ trợ.
8. Notifications denied không phá sync.
9. Không prompt quyền chưa liên quan trên màn hình chỉ đọc.
10. Test trên cả Android và iOS device thật cho các tính năng được ship.

Đây là **tập ưu tiên**, không thay thế toàn bộ 48 ca khi sản phẩm có rủi ro/chính sách đòi hỏi rộng hơn. Nếu feature chỉ hỗ trợ iOS mà không có Android, không tự chạy hoặc ghi PASS các ca Android không liên quan.

## 18. Bài thực hành FieldNotes: thử quyền bằng thiết bị thật

### 18.1. Bối cảnh nghiệp vụ

**FieldNotes** là app giả định cho kỹ thuật viên ghi biên bản kiểm tra thiết bị. App có hai bản native:

- **Android:** Kotlin/Jetpack Compose, CameraX, Android Photo Picker, Room/WorkManager nếu cần đồng bộ ngoại tuyến.
- **iOS:** Swift/SwiftUI hoặc UIKit, AVFoundation, PhotosPicker/Photos, Core Location, local persistence và URLSession.
- **Backend:** xác thực account, quyền đọc/sửa biên bản, upload ảnh khi có mạng; **permission hệ điều hành không được coi là quyền backend**.

Quy trình người dùng:

1. Mở biên bản R-101.
2. Viết mô tả bằng bàn phím.
3. Có thể chụp ảnh P-01 hoặc chọn ảnh có sẵn.
4. Có thể ghi một voice note hoặc thêm vị trí gần đúng.
5. Lưu bản nháp khi offline và đồng bộ sau khi có mạng.
6. Nhận thông báo trạng thái khi OS/user cho phép, đồng thời có trạng thái trong app.

**Không có Practice Context riêng do Prime gửi**; toàn bộ số liệu dưới đây là fixture minh họa tự chứa, không được coi là thông tin thực của tổ chức.

### 18.2. Fixture chung và quy tắc dữ liệu

| Thành phần | Giá trị thử | Vai trò |
| --- | --- | --- |
| **Account A** | technician-A | Có quyền sửa R-101 thuộc tenant T1. |
| **Account B** | technician-B | Thuộc T2, không được quyền sửa/xem R-101 của A. |
| **Biên bản** | R-101 | Có mô tả text đã lưu local, chưa đồng bộ. |
| **Ảnh** | P-01, P-02, P-03 | Ba ảnh giả dùng kiểm thử limited/selected access. |
| **Ghi âm** | AUDIO-01 | File âm thanh thử không chứa người thật. |
| **Vị trí** | Khu vực thử công khai được cho phép | Không dùng nhà riêng hoặc tọa độ nhạy cảm. |
| **Outbox** | E-101 | Sự kiện upload thuộc A/T1; chưa ACK. |
| **Mạng** | Online/offline theo từng test case | Không trộn mất mạng với permission denied. |
| **Device Android** | DA | Ghi model/OS/target/build thực khi chạy. |
| **Device iOS** | DI | Ghi model/OS/deployment/build thực khi chạy. |

**Đặt lại fixture trước mỗi kịch bản độc lập.** Không kết luận một permission vẫn Granted từ kịch bản trước nếu bài tiếp theo yêu cầu NotRequested. Không gộp ảnh A, draft B và backend state từ các test khác nhau thành một lịch sử chưa được thiết kế.

### 18.3. Nhiệm vụ A — Inventory permission và chọn API ít quyền

Lập một bảng cho từng tính năng:

| Feature | Nhu cầu thật | API tối thiểu cần đánh giá | Fallback khi từ chối |
| --- | --- | --- | --- |
| Chụp ảnh | User chủ động chụp minh chứng. | Camera API hoặc system camera flow phù hợp trên mỗi OS. | Chọn ảnh bằng system picker hoặc tiếp tục ghi văn bản. |
| Chọn ảnh | User chọn 1–3 ảnh. | Android Photo Picker / iOS PhotosPicker. | Không có ảnh, hoặc chọn lại sau nếu nghiệp vụ cho. |
| Voice note | User chủ động ghi âm. | Android RECORD_AUDIO / iOS microphone APIs. | Nhập mô tả bằng chữ. |
| Gắn vị trí | Ghi khu vực khi user chọn. | Android location / iOS Core Location nếu cần. | Nhập địa điểm thủ công, không giả tọa độ. |
| Status notification | Người dùng biết khi sync xong. | OS notification framework theo điều kiện. | In-app sync state. |

**Nhiệm vụ:** xác định permission nào **thực sự phải khai báo/request**, permission nào có thể tránh bằng picker, những usage descriptions iOS nào cần, và tại màn hình nào xin quyền. Không xin location/microphone nếu feature bị tắt trong release.

### 18.4. Nhiệm vụ B — Thiết kế permission state machine

Người học có thể mô tả một feature state:

~~~text
FeaturePermission:
  NOT_REQUESTED
  REQUESTING
  AVAILABLE
  LIMITED
  DENIED
  RESTRICTED
  UNAVAILABLE

FeatureOperation:
  IDLE
  IN_PROGRESS
  SAVED_LOCAL
  FAILED_RECOVERABLE

BusinessAuthorization:
  AUTHENTICATED_A_T1
  ACCESS_REVOKED
  SIGNED_OUT
~~~

Yêu cầu giải thích:

- Vì sao Android CAMERA grant không có enum LIMITED như iOS Photos?
- Vì sao approximate location là **khả năng sử dụng giới hạn** chứ không đơn giản là Denied?
- Vì sao Notification provisional/Focus không nên gộp thành camera-like authorized?
- Vì sao một file ảnh đã SAVED_LOCAL không tự bị xóa khi Camera bị revoke?
- Vì sao token/backend permission không thể lấy từ trạng thái OS camera?

### 18.5. Nhiệm vụ C — Test Android camera Deny và Settings revoke

**Ca C1 – từ chối lần đầu**

~~~text
Precondition: DA có camera, app A/T1, Camera not granted.
t0: Mở R-101, nhập mô tả và lưu local.
t1: User nhấn Chụp ảnh, OS hiển thị prompt theo điều kiện.
t2: User chọn Deny.
Expected:
  không có P-01 mới được commit;
  mô tả R-101 còn nguyên;
  có lựa chọn picker hoặc không ảnh;
  không yêu cầu quyền lặp vô hạn.
~~~

**Ca C2 – thu hồi từ Settings** (reset fixture độc lập)

~~~text
Precondition: Camera Granted, user có draft R-101.
t0: App vào nền.
t1: User mở OS Settings và revoke Camera.
t2: User quay lại FieldNotes.
t3: User bấm Chụp ảnh.
Expected:
  recheck quyền, không dùng granted cached;
  không crash, không gắn ảnh chưa tạo;
  có fallback/regrant guidance phù hợp.
~~~

Tài liệu bài làm phải ghi rõ **tên thiết bị, OS, đường Settings thực tế và evidence**. Không suy rằng một lần Deny trong C1 tương đương C2.

### 18.6. Nhiệm vụ D — Android approximate và one-time

**D1 – vị trí gần đúng**

~~~text
User A chọn Gắn vị trí.
OS cho Approximate, không cho Precise theo đường được hỗ trợ.
Expected: mô tả đúng độ chính xác, có phương án địa điểm nhập tay,
không lưu nhãn "GPS chính xác" trên R-101.
~~~

**D2 – quyền một lần** (fixture riêng)

~~~text
User cấp Only this time cho một quyền được OS hỗ trợ.
User dùng tính năng trong foreground.
App vào background, OS xử lý lifetime grant.
App trở lại và đọc trạng thái hiện hành.
Expected: không giả quyền vẫn tồn tại vĩnh viễn,
không tự tiếp tục thu thập khi không còn được phép.
~~~

Nếu thiết bị Android thử không có lựa chọn tương ứng, ghi NOT RUN/NOT APPLICABLE và lý do. Không dùng một thời gian sleep cố định làm bằng chứng quyền một lần luôn bị revoke.

### 18.7. Nhiệm vụ E — iOS Photos limited và camera denied

**E1 – Photos limited**

~~~text
DI có P-01/P-02/P-03 là ảnh giả.
User cấp quyền PHPhotoLibrary limited chỉ với P-01/P-02.
Expected:
  không đọc P-03 như thể full library authorized;
  cho quản lý tập ảnh được cấp theo API/policy;
  report R-101 đính ảnh đúng owner;
  khi selected set đổi, UI xử lý asset không còn quyền.
~~~

**E2 – Camera denied** (fixture độc lập)

~~~text
User nhấn Chụp ảnh -> system prompt -> Don't Allow.
App hiển thị fallback PhotosPicker hoặc nhập văn bản.
User quay lại Settings cấp quyền rồi trở lại.
App recheck nhưng không tự chụp ngay.
Expected: không crash, không bị prompt loop và không mất draft.
~~~

Nêu vì sao **PhotosPicker không cần đồng nhất với PHPhotoLibrary full authorization**. Nếu bài dùng camera theo API khác, mô tả điều kiện authorization thực để tránh kiểm thử sai API.

### 18.8. Nhiệm vụ F — iOS reduced accuracy và notification

**F1 – Reduced Accuracy**

~~~text
User cho When In Use, tắt Precise Location.
Expected:
  app tôn trọng reduced accuracy;
  chỉ cung cấp khu vực hoặc yêu cầu user nhập tay khi cần;
  không gửi tọa độ với claim chính xác cao.
~~~

**F2 – Notification denied/provisional**

~~~text
User từ chối notification hoặc cấp provisional khi flow/OS hỗ trợ.
Backend vẫn ACK E-101 nếu user có quyền và mạng hoạt động.
Expected:
  in-app status phản ánh server ACK;
  notification hiển thị theo settings thực;
  không coi thiếu banner là lỗi đồng bộ.
~~~

Nếu app không hỗ trợ provisional notification, test ghi rõ không áp dụng thay vì giả lập bằng cách tắt một switch không tương ứng.

### 18.9. Nhiệm vụ G — Cross-account callback và revocation

Hai phép thử độc lập:

**G1 – Callback cũ về muộn**

~~~text
t0: Account A/T1 mở R-101 và chọn P-01 bằng picker.
t1: Cho picker/URI processing trả kết quả chậm.
t2: User chuyển account B/T2, session generation tăng.
t3: Kết quả P-01 của A về.
Expected:
  không attach P-01 vào báo cáo của B;
  không render thumbnail A trên màn hình B;
  lưu/cách ly/hủy operation của A theo policy.
~~~

**G2 – OS camera granted nhưng backend quyền sửa bị thu hồi**

~~~text
t0: A có Camera OS permission = Granted.
t1: Admin thu hồi EDIT_REPORT R-101 trên backend.
t2: A thử upload attachment hoặc PATCH report.
Expected:
  API từ chối theo contract sau mốc hiệu lực;
  client không báo SYNCED, không retry 403 vô hạn;
  local draft được xử lý theo data retention policy.
~~~

G1 dùng barrier/fake permission/callback để ép thứ tự; G2 cần **backend authorization test**. Không coi UI ẩn nút Sửa là bằng chứng backend đã chặn trực tiếp API.

### 18.10. Nhiệm vụ H — Quy trình nộp bài

Chọn **ít nhất 12 test cases** từ P01–P48, bao phủ cả hai OS nếu sản phẩm thực sự hỗ trợ cả hai, bắt buộc gồm:

1. Chưa hỏi quyền khi vào feature.
2. Granted và thao tác camera thực.
3. Denied và fallback.
4. Thay đổi permission từ Settings.
5. One-time hoặc case tương ứng trên OS hỗ trợ.
6. Approximate/Reduced Accuracy.
7. Photo Picker hoặc Photos limited.
8. Notifications denied/provisional theo feature.
9. Camera/microphone resource unavailable.
10. Process death/scene restore hoặc background lifecycle.
11. Account switch làm callback cũ bị vô hiệu.
12. OS permission grant không vượt backend ACL.

Nộp một bảng:

| Trường | Giá trị cần ghi |
| --- | --- |
| **Test ID** | Pxx, liên hệ bất biến P1–P8. |
| **Build** | Platform/OS/model/app build/target. |
| **Precondition** | OS permission hiện hành + backend account/report state. |
| **Action** | Thao tác user, Settings, app background và mốc thời gian. |
| **Expected** | Dialog/UI, resource API, local file, backend request, fallback. |
| **Actual** | Đã quan sát thật; không chép từ Expected. |
| **Evidence** | Screenshot/log đã làm sạch, file state, test backend trace. |
| **Status** | PASS/FAIL/NOT RUN; lý do nếu chưa thực hiện. |
| **Remaining risk** | OS/device/path chưa có bằng chứng. |

### 18.11. Tự kiểm tra kết quả

Một bài làm **đạt về thiết kế** phải nêu được:

- Permission được kiểm tra **đúng loại, đúng API và đúng thời điểm**.
- **Denied không làm mất nghiệp vụ không liên quan**.
- **Limited/approximate/provisional** không bị gộp thành full access.
- App **không tin granted cached** sau Settings, one-time expiry hay process restore.
- Permission request không tự start camera/microphone khi người dùng đã rời thao tác.
- Ảnh/ghi âm được commit chỉ khi có tệp hợp lệ và đúng owner.
- Callback cũ không chuyển dữ liệu A sang B.
- Backend authorization và consent/data retention độc lập với permission OS.
- Test report phân biệt unit fake, UI test và **thiết bị thật**; chưa chạy thì NOT RUN.

Một bài làm chưa đạt là nhấn Cho phép ở một điện thoại Android rồi đánh dấu toàn bộ 48 ca, trong khi không thử iOS Photos limited, Settings revoke, process death, tài khoản B hoặc dữ liệu đã upload. **Việc không gặp lỗi ở happy path không chứng minh những trạng thái còn lại an toàn.**

## 19. Checklist phát hành và nghiệm thu permission/privacy

### 19.1. Kiến trúc và mục đích sử dụng

- [ ] Mỗi permission có **feature owner, mục đích, OS API cần dùng, fallback và thời điểm request**.
- [ ] Các quyền không cần thiết cho bản phát hành đã được loại khỏi Manifest/Info.plist/cấu hình SDK nếu phù hợp.
- [ ] **Permission OS, resource availability, user intent, backend authorization và consent** được xử lý thành các điều kiện riêng.
- [ ] Camera/microphone không tự start chỉ vì app resume hoặc user vừa cấp quyền trong Settings.
- [ ] Có thiết kế khi **user denied, bị restricted, chỉ cấp limited hoặc thiết bị unavailable**.
- [ ] User chỉ đọc text/nội dung không bị xin camera, microphone, location không liên quan.
- [ ] Chỉ dùng **permission rộng** khi không có phương án ít quyền đáp ứng nghiệp vụ; ưu tiên system picker cho ảnh/tài liệu khi phù hợp.
- [ ] Purpose strings và in-app rationale **nêu đúng mục đích thật**, dễ hiểu, không gây áp lực hoặc hứa sai.

### 19.2. Android permission states

- [ ] Runtime grant được đọc qua API đúng, không dùng boolean persist làm nguồn sự thật.
- [ ] Request qua Activity Result API hoặc cơ chế lifecycle-aware phù hợp, không phát lặp khi Compose recomposition.
- [ ] Trường hợp **first request, Granted, Denied, repeated denial, Settings revoke** có test riêng.
- [ ] **Only this time** được thử trên OS hỗ trợ và không coi là grant vĩnh viễn.
- [ ] **Precise/approximate** được phân biệt trong UI và business requirements.
- [ ] **Photo Picker và selected photos access** được thử đúng loại API, không coi là full media permission.
- [ ] **POST_NOTIFICATIONS** và channel/device presentation settings được tách.
- [ ] **Auto-reset, privacy toggles và resource contention** có đường xử lý, không báo success giả.
- [ ] Background location/foreground service permission/type/OS restrictions được xem xét **chỉ khi feature cần**.
- [ ] Android Activity recreation, process death và account switch không khiến camera/file operations lặp hoặc sai owner.
- [ ] Permission bị thiết bị quản lý hạn chế được hiển thị như policy restriction, không request vô hạn.

### 19.3. iOS permission states

- [ ] **NSCameraUsageDescription, NSMicrophoneUsageDescription, NSLocationWhenInUseUsageDescription** và các purpose keys khác chỉ được khai báo khi feature cần.
- [ ] AVFoundation camera **notDetermined/authorized/denied/restricted** được xử lý đúng.
- [ ] Microphone audio session và device unavailable được phân biệt với permission denied.
- [ ] Photos **limited/full/denied/restricted** được thử nếu app dùng PHPhotoLibrary; PhotosPicker được test theo cơ chế picker riêng.
- [ ] Core Location **When In Use/Always** và **Reduced/Full Accuracy** là những chiều state khác nhau.
- [ ] Notifications **notDetermined/authorized/denied/provisional/ephemeral** chỉ đánh giá theo API/OS thực tế; Focus/presentation settings được xét.
- [ ] ATT, Contacts, Calendar, Bluetooth, HealthKit hoặc Local Network có test chuyên biệt **nếu sản phẩm sử dụng**, không lấy camera test thay thế.
- [ ] Scene active/background/locked-device thay đổi quyền được recheck theo nhu cầu.
- [ ] Không lưu raw token/nội dung sensitive trong SwiftUI state để duy trì permission flow.
- [ ] iPad multi-scene và iOS app relaunch không tự mở cảm biến hoặc xử lý callback vào scene đã mất.
- [ ] MDM/Screen Time restricted được xử lý như giới hạn chính sách, không hứa Settings luôn sửa được.

### 19.4. Dữ liệu, ngoại tuyến và phân quyền

- [ ] Tệp ảnh/ghi âm chỉ được đánh dấu thành công khi **đã được tạo/đọc/commit hợp lệ**.
- [ ] Khi denied, local draft/nhập text không bị xóa trái chính sách.
- [ ] OS permission revoke không bị đánh đồng với xóa dữ liệu đã upload hoặc xóa account.
- [ ] User-selected document/URI được kiểm tra lại khi mất quyền, bị xóa hoặc chuyển provider.
- [ ] Offline outbox thuộc account/tenant ban đầu, không gửi dưới token của account khác.
- [ ] Callback permission/picker/camera/HTTP đến muộn được gắn **request owner + session generation**.
- [ ] Backend kiểm tra **resource-level authorization**, kể cả khi OS Camera/Location đã Granted.
- [ ] Privacy purpose, data minimization, retention, backup/export và quyền xóa được mô tả rõ.
- [ ] Một ảnh chụp P-01 không tự được upload chỉ vì user cấp quyền camera nếu workflow cần user xác nhận.
- [ ] Khi user B đăng nhập, cache/thumbnail/local files của A không hiển thị hoặc bị xử lý trái quyền.

### 19.5. Ma trận test và bằng chứng

- [ ] Có test thật trên thiết bị Android và iOS cho **những permission quan trọng thực sự có trong sản phẩm**.
- [ ] Mỗi case có precondition OS grant đã xác minh trước khi thao tác.
- [ ] Test **Settings revoke** được chạy thực, không chỉ đổi fake enum.
- [ ] Có test **permission/capability granted nhưng sensor không hoạt động**.
- [ ] Test background/one-time, reduced accuracy, limited photos và notification presentation theo OS áp dụng.
- [ ] Android device/OEM/targetSdk và iOS device/deployment version được ghi trong report.
- [ ] Chỉ dùng ảnh, audio, account, vị trí **giả/công khai được phép**, không có PII.
- [ ] Logs/analytics/crash/report artifacts đã được kiểm tra để tránh raw token, ảnh, tọa độ và voice data.
- [ ] UI unit PASS không được mô tả là OS device PASS, test denied không thay thế test revoke.
- [ ] Những test **chưa chạy hoặc không áp dụng** được nêu rõ, không đánh dấu PASS.
- [ ] Có regression test cho lỗi đã gặp khi permission đổi từ Settings, process death hoặc callback cũ.
- [ ] Tính năng vẫn dùng được trong phạm vi quyền đã cấp; Denied không thành vòng lặp bắt user chấp nhận.

### 19.6. Câu hỏi nghiệm thu trước release

Một đội phát hành cần trả lời được:

1. Khi user **không cấp camera**, họ vẫn có thể hoàn tất phần nào của báo cáo?
2. Khi user **chỉ chọn hai ảnh** hoặc **chỉ cấp vị trí gần đúng**, app có truy cập/thể hiện dữ liệu vượt phạm vi đó không?
3. Khi user **revoke quyền trong Settings** rồi quay lại, app có dừng thao tác nhạy cảm và giữ nháp đúng không?
4. Khi **one-time grant hết hiệu lực**, app có kiểm tra lại và không sử dụng quyền cũ không?
5. Khi micro/camera hardware unavailable trong khi grant vẫn còn, app giải thích thế nào?
6. Khi iOS Notifications là **provisional** hoặc Android channel tắt, trạng thái sync thực có bị đánh đồng với thông báo hệ thống không?
7. Khi **account A chuyển sang B**, dữ liệu mà picker/camera đã nhận dưới A có bị gắn sang B không?
8. Khi backend thu hồi quyền sửa R-101, liệu **camera granted** có vô tình vượt API ACL không?
9. Khi device bị MDM hạn chế, app có vòng request vô tận hoặc đổ lỗi cho user không?
10. Mỗi kết luận **PASS** có thiết bị/OS/build/precondition/Actual/evidence tương ứng chưa?

Nếu chưa thể trả lời câu hỏi về quyền dữ liệu hoặc rò rỉ cross-account, không nên giải quyết bằng việc **ẩn nút UI** rồi tuyên bố tính năng đã an toàn. Cần kiểm tra cả OS, repository và server theo đúng ranh giới.

## 20. Tài liệu tham khảo, nguyên tắc cuối và kết luận

Quyền hệ điều hành là lĩnh vực thường thay đổi theo **OS version, target SDK, API availability, loại thiết bị và chính sách cửa hàng**. Các đường dẫn dưới đây là **điểm bắt đầu đọc tài liệu nhà cung cấp/chuẩn bảo mật**, không phải bằng chứng bài học đã chạy test hoặc đã kiểm chứng từng URL trên thiết bị. Khi triển khai, đối chiếu với Android/iOS SDK thực và thử chính xác những phiên bản sản phẩm đang hỗ trợ.

### 20.1. Tài liệu Android

- [Android Developers – Request runtime permissions](https://developer.android.com/training/permissions/requesting) — quy trình request, rationale, permission result và nguyên tắc giảm phiền hà.
- [Android Developers – Declare permissions](https://developer.android.com/training/permissions/declaring) — khai báo Manifest và permission groups/levels.
- [Android Developers – One-time permissions](https://developer.android.com/training/permissions/one-time) — quyền một lần và hậu quả vòng đời.
- [Android Developers – Location permissions](https://developer.android.com/training/location/permissions) — coarse/fine, foreground và background location.
- [Android Developers – Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker) — chọn ảnh/video do user chủ động, giảm nhu cầu đọc toàn thư viện.
- [Android 14 – Selected Photos Access](https://developer.android.com/about/versions/14/changes/partial-photo-video-access) — các trường hợp giới hạn tập media theo OS/target.
- [Android 13 – Notification permission](https://developer.android.com/develop/ui/views/notifications/notification-permission) — POST_NOTIFICATIONS, yêu cầu và ngoại lệ.
- [Android Developers – Permissions best practices](https://developer.android.com/training/permissions/usage-notes) — chọn API và cách xin quyền phù hợp.
- [Android Developers – Privacy best practices](https://developer.android.com/privacy-and-security/about) — lựa chọn phạm vi thu thập và xử lý dữ liệu nhạy cảm.
- [Android Developers – Activity Result APIs](https://developer.android.com/training/basics/intents/result) — nhận kết quả bất đồng bộ từ request và lifecycle-aware callbacks.
- [Android Developers – WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — tác vụ nền có constraints, không tự cấp quyền location/camera.
- [Android Developers – Test apps on Android](https://developer.android.com/training/testing) — unit, instrumentation và hệ thống kiểm thử.

### 20.2. Tài liệu Apple

- [Apple Developer – Requesting authorization to capture and save media](https://developer.apple.com/documentation/avfoundation/capture_setup/requesting_authorization_to_capture_and_save_media) — camera/microphone capture authorization.
- [Apple Developer – AVCaptureDevice authorizationStatus](https://developer.apple.com/documentation/avfoundation/avcapturedevice/authorizationstatus(for:)) — trạng thái quyền camera/media theo API.
- [Apple Developer – PHPhotoLibrary](https://developer.apple.com/documentation/photos/phphotolibrary) — quyền Photo Library và truy cập limited.
- [Apple Developer – PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker) — chọn nội dung người dùng cấp qua picker.
- [Apple Developer – CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager) — quản lý vị trí, authorization và delegate.
- [Apple Developer – CLAccuracyAuthorization](https://developer.apple.com/documentation/corelocation/claccuracyauthorization) — reduced/full location accuracy.
- [Apple Developer – UNUserNotificationCenter](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter) — authorization/settings và tác vụ thông báo.
- [Apple Developer – AppTrackingTransparency](https://developer.apple.com/documentation/apptrackingtransparency) — quyền tracking theo phạm vi chính sách.
- [Apple Developer – Privacy and protected resources](https://developer.apple.com/documentation/bundleresources/information_property_list/protected_resources) — các purpose usage descriptions liên quan.
- [Apple Developer – SwiftUI Scene](https://developer.apple.com/documentation/swiftui/scene) — scene lifecycle và state restoration.
- [Apple Developer – XCUITest](https://developer.apple.com/documentation/xctest) — UI automation và test infrastructure.
- [Apple Developer – App privacy details](https://developer.apple.com/app-store/app-privacy-details/) — khai báo dữ liệu trên App Store.
- [Apple Developer – Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy_manifest_files) — khai báo một số quyền riêng tư và API theo quy định hiện hành.

### 20.3. Bảo mật ứng dụng di động và quyền dữ liệu

- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/) — xác thực, quyền truy cập, privacy/storage và yêu cầu bảo mật mobile.
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/) — kỹ thuật test trên Android/iOS và phân biệt test environment.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm tra quyền ở backend, độc lập OS permission.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — giới hạn dữ liệu nhạy cảm trong log/audit.
- [OWASP Privacy by Design](https://owasp.org/www-project-top-10-privacy-risks/) — tham khảo về các rủi ro riêng tư cần giảm thiểu.

### 20.4. Mười câu hỏi kiểm tra kiến thức

1. **Tại sao Denied không đồng nghĩa “đã từ chối vĩnh viễn” trên mọi Android?**  
   Vì permission state và lịch sử request khác nhau; một boolean hoặc rationale không mô tả đầy đủ OS policy.

2. **Nếu camera Granted nhưng phần cứng bận, bài kiểm thử nào thất bại?**  
   Tác vụ capture có thể thất bại dù permission test GRANTED; cần xử lý capability/resource session riêng.

3. **Android Photo Picker có phải cùng quyền READ_MEDIA_IMAGES full access không?**  
   Không; picker trao quyền tới nội dung được user chọn theo cơ chế riêng.

4. **iOS Photos limited có được xử lý như authorized full không?**  
   Không; chỉ xử lý tập ảnh đã được cấp và thay đổi của tập đó.

5. **Reduced Accuracy có nghĩa iOS location permission bị Denied không?**  
   Không; authorization và độ chính xác là các chiều khác nhau.

6. **Sau khi user tắt Camera trong Settings, vì sao app cần recheck?**  
   Vì state cũ trong ViewModel/State/Cache có thể đã stale và camera session không còn sử dụng hợp lệ.

7. **Nếu notification không xuất hiện, có phải user Denied không?**  
   Chưa chắc; có thể do channel, Focus, scheduling, push delivery hoặc presentation settings.

8. **User B có được xem ảnh A vừa chọn vì camera permission vẫn Granted không?**  
   Không; OS grant không thay account/tenant/data ownership.

9. **OS permission được cấp có đồng nghĩa backend cho sửa R-101 không?**  
   Không; server phải kiểm tra đúng resource permission trên request.

10. **Có thể ghi PASS toàn bộ sau một test grant trên simulator không?**  
    Không; mỗi trạng thái/thiết bị/OS và hành vi thực đều cần bằng chứng theo phạm vi đã thử.

### 20.5. Kết luận

**Kiểm thử quyền không kết thúc khi hệ điều hành hiện nút Cho phép.** Trên Android và iOS, trạng thái permission có thể thay đổi vì lựa chọn của người dùng, phiên bản OS, quyền được cấp giới hạn, Settings, chính sách quản trị, vòng đời ứng dụng hoặc tình trạng tài nguyên phần cứng. Một app tốt không cố ép người dùng chấp nhận quyền: nó **chỉ xin quyền cần thiết vào đúng thời điểm**, cung cấp fallback hợp lý, kiểm tra lại sau thay đổi và bảo đảm không thu thập dữ liệu ngoài phạm vi đã được cấp.

Trong ứng dụng FieldNotes, điều đó còn có nghĩa **không mất bản nháp nếu camera bị từ chối, không gắn ảnh A vào báo cáo B khi callback đến muộn, không hiển thị tọa độ gần đúng như bằng chứng GPS chính xác, không đồng nhất notification với sync ACK và không dùng quyền OS để vượt authorization backend**. Ma trận 48 ca kiểm thử giúp thiết kế coverage; chỉ những ca đã thực thi trên đúng môi trường với Actual/evidence hợp lệ mới được ghi PASS. Tách **unit fake, UI test, device-system test và backend security test** là nền tảng để phát hành một ứng dụng native Android/iOS có hành vi quyền riêng tư đáng tin cậy.
