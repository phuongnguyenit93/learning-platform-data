# Foreground service và yêu cầu hiển thị khi công việc phù hợp loại này

## 1. Bài toán: tác vụ cần tiếp tục khi rời màn hình nhưng người dùng phải biết điều gì đang chạy?

Trong ứng dụng di động, có những công việc kết thúc rất nhanh khi màn hình còn mở, có công việc phải đợi mạng và được hệ điều hành tự sắp lịch, và có công việc **người dùng chủ động bắt đầu, có thể kéo dài, cần được nhìn thấy và điều khiển dù rời ứng dụng**. Đó là những trường hợp phải cân nhắc cơ chế foreground/background thích hợp theo từng hệ điều hành.

Ví dụ giả định: ứng dụng giao nhận **Delivery** cho phép nhân viên **A** thuộc `org-1` tải chứng từ ảnh của đơn **73** lên server. File đã được stage vào vùng lưu trữ riêng của app. User A bấm **“Gửi ngay chứng từ”** và muốn biết quá trình gửi có còn chạy khi chuyển sang ứng dụng khác; có thể bấm **“Dừng gửi”** nếu đổi ý. Nhân viên **B** chỉ được phép xử lý đơn **91**. Một worker đồng bộ tự động ban đêm cũng tồn tại, nhưng **không phải** vì app có worker mà mọi job đều đủ điều kiện để mở Android foreground service.

Câu hỏi đúng không phải “Làm thế nào để chạy mã vô thời hạn trong nền?” mà là:

- Công việc có **đang được người dùng nhận biết** và **thực sự cần ưu tiên thực hiện ngay** không?
- Có **loại foreground service được Android công nhận**, thời hạn và permission phù hợp không?
- Việc thông báo tiến độ và nút Cancel có phản ánh **trạng thái có thật** hay chỉ làm giao diện trông bận?
- Nếu OS không cho khởi chạy foreground service, hết quota, thiết bị tắt hoặc user dừng tác vụ, **DB/outbox có phục hồi được không**?
- Trên iOS, cơ chế tương đương về **mục tiêu nghiệp vụ** là gì, thay vì cố tìm class “ForegroundService” không tồn tại trên nền tảng đó?

Bài học **“Foreground service và yêu cầu hiển thị khi công việc phù hợp loại này”**, thuộc chương **“Tác vụ nền”** và module **MOBILE_APPLICATION_DEVELOPMENT**, hướng tới thiết kế, kiểm thử, phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến và xử lý tác vụ nền. Không triển khai một service luôn chạy để “giữ app sống” bằng mọi giá; trọng tâm là **đúng loại công việc, đúng phạm vi OS, đúng hiển thị và đúng khôi phục**.

Dữ kiện A/B, đơn 73/91, `op-73`, `BB-73` và các kích thước/thời điểm trong bài đều là **fixture giảng dạy**, không phải endpoint, tài khoản hoặc SLA có thật.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt Android **Foreground Service (FGS)** với Activity foreground, WorkManager, JobScheduler, user-initiated data transfer (UIDT), notification thường và iOS background execution.
2. Quyết định khi nào FGS là **phù hợp và được phép**, khi nào phải dùng API khác, đặc biệt với upload chứng từ, media playback, location, camera/microphone và đồng bộ định kỳ.
3. Khai báo FGS **type + permissions** đúng target/OS Android, start từ trạng thái hợp lệ và promote nhanh bằng `startForeground()`.
4. Thiết kế notification có tiêu đề/tình trạng/tiến độ/Nút Cancel, hiểu hệ quả Android 13+ `POST_NOTIFICATIONS` bị từ chối.
5. Xử lý Android 12+ **background-start restrictions**, Android 14+ type rules, Android 15+ timeout và Android 16 quota liên quan WorkManager.
6. Bảo toàn file/outbox/idempotency qua user stop, network error, process death và account switch.
7. Giải thích iOS không có FGS Android, nhưng có **background URLSession, BGTaskScheduler và BGContinuedProcessingTask** theo availability và mục tiêu riêng.
8. Viết kiểm thử unit/integration/device cho điều kiện chọn API, hiển thị tiến độ, timeout, Cancel, ownership A/B và backend ACK.

## 2. Foreground service là loại công việc nào trên Android?

**Foreground service** là thành phần `Service` thực hiện tác vụ mà **người dùng nhận biết được** và cần được ưu tiên dù họ không tương tác trực tiếp với UI hiện tại. Hệ điều hành yêu cầu service gắn **notification** để minh bạch việc tài nguyên đang được sử dụng. Đây là một **ngữ nghĩa thực thi có điều kiện**, không phải một quyền bất tử hoặc cách qua mặt Doze, battery saver, background restriction.

| Thuật ngữ | Ý nghĩa | Không có nghĩa |
| --- | --- | --- |
| Activity foreground | Màn hình app đang ở trước user | Service được tiếp tục mãi khi Activity đóng |
| Android Foreground Service | Service chạy foreground type hợp lệ và có notification | Tác vụ luôn được OS giữ sống, vô hạn/quota-free |
| Notification | Kênh giao tiếp OS cho user biết trạng thái | Notification được hiện nghĩa là service đã xử lý xong |
| WorkManager | Lập lịch công việc **bền vững/deferrable** có điều kiện, retry | Luôn thực thi ngay lập tức hoặc cứ foreground mãi |
| Long-running Worker | Worker yêu cầu foreground execution, WorkManager có thể dùng FGS phía dưới | Miễn mọi quota và FGS restrictions |
| UIDT Job | Job chuyển dữ liệu lớn **do user khởi xướng** theo API Android hỗ trợ | Bất cứ upload âm thầm nào đều là UIDT |
| Background URLSession | iOS giao chuyển file HTTP(S) cho OS | App Swift có thread nền chạy liên tục |
| BGTaskScheduler | iOS đề xuất/đăng ký công việc hệ thống chạy theo điều kiện | App tự quyết đúng giờ/phút |
| Live Activity/foreground progress iOS | UI trình bày một hoạt động đang diễn ra | Tự tạo execution privilege |

### 2.1. Hai điều kiện cần đồng thời

Một Android FGS thường cần:

1. **Tính chính đáng của công việc:** user nhận thấy tác vụ, không thể trì hoãn theo trải nghiệm đã cam kết, phù hợp một FGS type được OS cho phép.
2. **Tính hợp lệ theo OS:** app/target SDK, trạng thái foreground/background, quyền dùng thiết bị, FGS type, notification, timeout/quota và đường start đáp ứng quy định.

**Không có ngoại lệ “vì ứng dụng giao nhận cần sync”** để tự do chạy FGS bất kỳ lúc nào. Một upload tự động khi có Wi-Fi từ outbox thường hợp lý hơn với WorkManager/JobScheduler; user chủ động gửi một file lớn muốn theo dõi tiến độ có thể cân nhắc UIDT hoặc FGS `dataSync` nếu đủ điều kiện.

## 3. Ma trận quyết định: chọn API trước khi viết Service

| Tác vụ | Người dùng có nhận biết/đòi hoàn thành ngay? | API ưu tiên cân nhắc | FGS có phù hợp? |
| --- | --- | --- | --- |
| Ghi một bản nháp vào Room | Không cần trạng thái dài | Coroutine/DB transaction trong foreground | **Không** |
| Sync outbox tự động khi mạng quay lại | Có thể chờ | WorkManager với `NetworkType.CONNECTED` và retry | Thường **không cần FGS** |
| User bấm tải file lớn cần thấy progress | Có, user khởi xướng | Android 14+ UIDT Job; hoặc FGS `dataSync` nếu đúng yêu cầu | Có thể, nhưng kiểm tra lựa chọn tốt hơn |
| Một import/export vài giây trong màn | UI còn hiển thị | Coroutine có lifecycle, lưu trạng thái | Thường **không** |
| Playback nhạc khi app ở nền | Liên tục, có điều khiển phát | MediaSession + media playback service/API | FGS type `mediaPlayback` khi phù hợp |
| Fitness run user đang theo dõi | Liên tục, minh bạch, có quyền sensor/location | APIs activity/location và FGS type phù hợp | Có thể, phụ thuộc permission |
| Ghi âm micro khi màn rời | User thấy và đồng ý, yêu cầu hợp lệ | API recording + permission và type `microphone` | Chỉ trong điều kiện OS hợp lệ |
| Chụp ảnh bằng CameraX khi màn đang mở | Foreground UI | CameraX gắn lifecycle | Thường **không thêm FGS** |
| Tính toán nhỏ 200 ms mỗi lần mở app | Không | In-process coroutine | **Không** |
| Cứ 15 phút ping server để giữ socket | Không phải nhu cầu user có thể chứng minh | Push messaging/system alternatives, WorkManager nếu thích hợp | **Không dùng FGS để giữ app sống** |
| Xuất video lớn do user bấm, có progress | Có | FGS `mediaProcessing` theo API, hoặc cơ chế xử lý chuyên dụng | Có thể, chịu timeouts |
| Gửi vị trí liên tục cho một phiên dẫn đường user bật | User đang theo dõi hành trình | Navigation/location API + FGS `location` nếu hợp lệ | Có thể, không tự xin Always |

**Quyết định không dựa riêng vào dung lượng file.** Tải 100 MB ban đêm theo chính sách sync có thể chạy trì hoãn; tải 20 MB do user nhấn “Gửi ngay” cần UX/ưu tiên khác. Loại network, điều kiện OS, mức quan trọng và khả năng retry ảnh hưởng phương án chọn.

### 3.1. Decision tree

~~~mermaid
flowchart TD
    A["Có tác vụ sau khi rời UI?"] --> B{"Cần thật hay chỉ tiện?"}
    B -->|Không| N["Không dùng background execution"]
    B -->|Có| C{"User khởi xướng chuyển dữ liệu lớn?"}
    C -->|Có| U["Android UIDT Job khi đủ điều kiện"]
    C -->|Không| D{"Có thể trì hoãn / retry?"}
    D -->|Có| W["WorkManager / JobScheduler"]
    D -->|Không| E{"Người dùng nhận thấy + FGS type hợp lệ?"}
    E -->|Có| F["Android FGS + notification + guards"]
    E -->|Không| R["Thiết kế lại / OS specialized API"]
    U --> P["Persist trạng thái, progress và Cancel"]
    W --> P
    F --> P
    P --> X["Server ACK + cleanup theo policy"]
~~~

**Nhánh UIDT/FGS vẫn cần persistence**: process, network, OS quota và user Stop có thể cắt công việc. Diagram chỉ thể hiện lựa chọn phổ biến; với Bluetooth, health, call, projection hay media, hãy kiểm tra **specialized APIs** và loại service tương ứng thay vì áp dụng `dataSync` cho mọi trường hợp.

## 4. Foreground service không phải một tiến trình bất tử

Một Android `Service` không có UI riêng theo mặc định. `startForeground()` cải thiện mức ưu tiên và công khai một hoạt động có nhận biết, nhưng:

- OS/user vẫn có thể dừng service hoặc app.
- Type `dataSync`/`mediaProcessing` có time quota theo target/OS.
- `shortService` có thời hạn rất ngắn và giới hạn chuyển type.
- Foreground-start từ background bị giới hạn.
- Permission “while in use” có thể làm các service loại camera/location/microphone không được tạo khi app background.
- Thiết bị có thể hết pin, tắt nguồn, mất mạng; service không có quyền tự bật lại bất chấp luật OS.
- Bộ nhớ RAM và coroutine đang chạy có thể mất; chỉ DB/file đã commit đúng mới bền vững.

**Vì vậy phải tách “dịch vụ đang chạy” và “nghiệp vụ chưa hoàn thành”**. Một outbox row `Pending`/`Uploading`/`Confirmed` lưu cục bộ có thể phục hồi sau khi service chết; một Boolean `isRunning` trong Activity không thể.

### 4.1. Ownership rõ: ai sở hữu tiến độ?

- OS foreground service **hiển thị và vận hành** phần công việc lúc đang được phép.
- Repository/outbox **sở hữu trạng thái nghiệp vụ** và file bền vững.
- Backend **sở hữu quyết định chấp nhận và receipt**.
- Notification **phản chiếu** trạng thái repository theo tần suất hợp lý.
- UI **quan sát** DB/worker state, không cần giữ Activity sống.
- User có quyền **dừng thử gửi ngay**, nhưng hủy một HTTP request không thể tự hoàn tác server đã commit.

## 5. Điều kiện hiển thị: notification là yêu cầu của Android FGS

Foreground service phải cung cấp notification khi promote. Notification **không được chứa thông tin nhạy cảm không cần thiết**, và nên thể hiện:

1. **Tên hoạt động:** “Đang gửi chứng từ” thay vì “Service is running”.
2. **Tình trạng thật:** đang chuẩn bị, gửi, đang đợi, retry, dừng hoặc lỗi.
3. **Tiến độ có ý nghĩa:** `7/20 MiB` hoặc 35% khi tổng byte xác định; indeterminate khi chưa biết.
4. **Khả năng điều khiển:** “Dừng gửi” hoặc “Mở tiến độ” theo use case, tương ứng hành động thật.
5. **Trạng thái sau cùng:** cập nhật/kết thúc đúng lúc; không để notification “đang gửi” sau khi job đã xong.
6. **Riêng tư:** tên khách, địa chỉ, token, full file path và email không nên xuất hiện trên lock screen/log.

### 5.1. Android 13+ POST_NOTIFICATIONS: một phân biệt quan trọng

Trên Android 13 (API 33)+, `POST_NOTIFICATIONS` là runtime permission cho notification không được miễn. **Ứng dụng không cần được cấp `POST_NOTIFICATIONS` để khởi chạy FGS**, nhưng **vẫn bắt buộc tạo notification cho FGS**. Nếu user từ chối quyền notification, thông tin FGS có thể không xuất hiện trong **ngăn thông báo thông thường**, nhưng vẫn được hệ thống thể hiện ở giao diện quản lý tác vụ foreground theo quy tắc OS.

Do đó:

- **Sai:** `if (!hasPostNotifications) return // không thể chạy FGS`.
- **Sai:** `if (notificationPermissionDenied) start service không có notification`.
- **Đúng:** chỉ tạo FGS khi **loại việc và điều kiện start** hợp lệ, cung cấp notification; yêu cầu `POST_NOTIFICATIONS` theo UX nếu cần khả năng thấy/điều khiển trong drawer; vẫn có **màn tiến độ trong app**.
- Không hứa notification sẽ luôn hiện nổi bật trên lock screen hoặc người dùng không thể dismiss; kênh, OS và thiết lập user ảnh hưởng cách hiển thị.

### 5.2. Notification channel và mức quan trọng

Android 8.0+ yêu cầu **notification channel**. Với công việc tiến độ thường chọn channel importance **LOW** hoặc phù hợp để không phát âm thanh liên tục, nhưng notification của FGS phải đáp ứng mức ưu tiên tối thiểu theo các phiên bản Android liên quan. Hãy **cập nhật** notification cùng ID và `setOnlyAlertOnce(true)`, tránh tạo một notification mới trên từng 64 KiB được upload.

**Đừng dùng FGS chỉ để hiển thị một notification đẹp**; notification có thể có mà không cần FGS, và một WorkManager job cũng có thể báo tiến độ khi phù hợp.

## 6. Android 14+: khai báo FGS type và permission là bắt buộc theo target SDK

Android 14 (API 34)+ yêu cầu các app target API 34+ khai báo **FGS type** phù hợp trong manifest và permission tương ứng, bên cạnh `FOREGROUND_SERVICE`. Type bạn truyền khi `startForeground()` phải được khai báo. Nếu không khai báo type phù hợp hoặc thiếu permission/prerequisite, OS có thể ném `MissingForegroundServiceTypeException`, `IllegalArgumentException` hoặc `SecurityException` tùy lỗi.

Một số type thường gặp:

| Type trong manifest | Permission type-specific | Ý nghĩa/điều kiện |
| --- | --- | --- |
| `dataSync` | `FOREGROUND_SERVICE_DATA_SYNC` | Upload/download/backup/import/file processing đủ điều kiện |
| `mediaPlayback` | `FOREGROUND_SERVICE_MEDIA_PLAYBACK` | Phát media theo user intent |
| `mediaProcessing` | `FOREGROUND_SERVICE_MEDIA_PROCESSING` | Xử lý media theo type hỗ trợ (Android 15+) |
| `location` | `FOREGROUND_SERVICE_LOCATION` | Tác vụ vị trí liên tục hợp lệ + location runtime permission |
| `camera` | `FOREGROUND_SERVICE_CAMERA` | Camera đang được phép sử dụng theo while-in-use rules |
| `microphone` | `FOREGROUND_SERVICE_MICROPHONE` | Ghi âm hợp lệ + audio permission; background-start restrictions |
| `connectedDevice` | `FOREGROUND_SERVICE_CONNECTED_DEVICE` | Tương tác thiết bị ngoại vi đúng prerequisite |
| `shortService` | Không có permission riêng ngoài `FOREGROUND_SERVICE` | Tác vụ thực sự ngắn, khoảng 3 phút, quy tắc riêng |
| `specialUse` | `FOREGROUND_SERVICE_SPECIAL_USE` + subtype policy | Trường hợp đặc biệt phải giải thích/đánh giá phù hợp |
| `systemExempted` | Permission type và điều kiện hệ thống đặc biệt | **Không dành để né hạn chế cho app thường** |

**Đây không phải danh sách type đầy đủ** (ví dụ phoneCall, health, remoteMessaging, mediaProjection); đối chiếu tài liệu FGS types theo API/targetSdk thực. Không dùng `specialUse`/`systemExempted` để gắn nhãn một tác vụ sync thông thường. Với type camera/location/microphone/health, OS còn kiểm tra **runtime prerequisites** và while-in-use permissions.

### 6.1. Gắn type theo công việc thực, không theo tên app

Một ứng dụng giao hàng có quyền LOCATION để hiện “vị trí tôi” không có nghĩa mọi job upload phải chạy FGS type `location`. Với upload chứng từ thuần mạng, type có thể là `dataSync` khi thật sự đủ điều kiện. Nếu job đồng thời dùng camera ở background, không thể “thêm type camera” để vượt while-in-use restrictions.

**Không chọn type chỉ vì nó có timeout dài hơn.** OS và chính sách phát hành có thể kiểm tra sự phù hợp giữa công việc thật và type đã khai báo.

## 7. Android 12+: hạn chế khởi chạy FGS từ background

Với app target Android 12 (API 31)+, **không được tùy tiện start FGS khi app đã nằm ở background**. Ngoại lệ có phạm vi cụ thể; nếu vi phạm, `startForegroundService()` có thể ném `ForegroundServiceStartNotAllowedException`.

Các ví dụ cần phân biệt:

| Tình huống start | Kết quả thiết kế |
| --- | --- |
| User bấm “Gửi ngay” khi Activity foreground | Có thể đáp ứng điều kiện xuất phát; kiểm tra type/quota/permission tiếp |
| WorkManager job được OS gọi lúc 02:00 | **Không** tự gọi startForegroundService mặc định |
| `BOOT_COMPLETED` sau reboot | Không được coi là vé thông hành; Android 15+ hạn chế thêm nhiều type |
| App nhận push/notification action | Chỉ một số trường hợp là ngoại lệ; cần kiểm tra official rules |
| App foreground chuyển nền **sau khi FGS đã start hợp lệ** | Service có thể tiếp tục trong giới hạn OS/quota |
| User nhấn action trong notification được OS giao | Có thể có ngoại lệ theo trường hợp; không chung cho mọi loại FGS |
| App chạy background với location/camera/mic while-in-use | Có thêm giới hạn **permission đang có hiệu lực**, dù có ngoại lệ start |
| User force-stop app | Không tự hồi sinh FGS bằng alarm/boot workaround |

### 7.1. Hai lớp điều kiện có thể cùng gây thất bại

1. **FGS background-start eligibility:** app đang ở trạng thái có thể bắt đầu FGS không?
2. **FGS type/runtime eligibility:** type yêu cầu location/camera/microphone permission còn hợp lệ ở trạng thái **while in use** không?

Một app có quyền camera nhưng đã vào background không thể suy rằng quyền vẫn dùng được cho việc **tạo camera FGS mới**. Ngay cả khi thuộc một ngoại lệ start, while-in-use restriction có thể chặn service; OS sẽ ném lỗi theo API. Vì vậy kiểm tra permission và launch khi Activity đang foreground trong use case hợp lệ, hoặc chọn API nền được OS hỗ trợ.

### 7.2. Ngoại lệ không phải lối thiết kế chính

Nếu toàn bộ tính năng phụ thuộc vào việc tìm một exemption để FGS chạy đêm, nhiều khả năng job đó thực chất là **deferrable** và nên giao WorkManager/JobScheduler. Đừng sử dụng high-priority push hoặc full-screen intent giả để né giới hạn foreground service.

## 8. Hai bước khởi chạy FGS: start service rồi promote ngay

Android FGS có hai bước logic:

1. **Từ user action hợp lệ**: `ContextCompat.startForegroundService(context, intent)` (hoặc API tương ứng) yêu cầu hệ thống tạo Service.
2. Trong Service, nhanh chóng gọi `ServiceCompat.startForeground(service, notificationId, notification, fgsType)` để promote.

Một Service được gọi bằng `startForegroundService()` phải promote **trong cửa sổ ngắn do OS quy định (thường được mô tả ~5 giây)**. Không khởi động upload HTTP/giải mã ảnh/đọc Room dài trước khi tạo notification; có thể dẫn tới lỗi service không start foreground kịp.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Activity
    participant OS as Android OS
    participant S as Foreground Service
    participant DB as Local DB/Outbox
    participant API as Backend

    U->>A: Bấm Gửi ngay đơn 73
    A->>DB: Persist operation op-73, owner A
    A->>OS: startForegroundService(intent)
    OS->>S: onCreate / onStartCommand
    S->>OS: startForeground(notification + dataSync)
    Note over S,OS: Promote nhanh, trước network/file work dài
    S->>DB: Load op-73 + credential owner A
    S->>API: Upload bytes từ staged file
    S->>OS: Update notification progress throttled
    API-->>S: Receipt BB-73
    S->>DB: Commit Confirmed(BB-73)
    S->>OS: stopForeground & stopSelf
    OS-->>U: Notification kết thúc / UI theo DB
~~~

### 8.1. “start thành công” chưa là “service đã chạy”

- `startForegroundService()` được gọi không chứng minh `startForeground()` thành công.
- `startForeground()` thành công không chứng minh network request/authorization thành công.
- Gửi hết byte không chứng minh server đã commit/ACK.
- Nếu OS chặn start, outbox cần giữ `Pending` và xử lý qua phương án phù hợp, **không xóa ảnh đã stage**.
- Nếu user bấm Cancel trong lúc đang kết nối, dừng network task chưa chắc server chưa xử lý; luôn dùng idempotency/reconciliation.

## 9. Manifest Android: ví dụ foreground dataSync cho một upload hợp lệ

Ví dụ dưới đây mô tả **trường hợp được đánh giá là cần FGS** để người dùng thấy và dừng một lần upload file có thời lượng đáng kể; không mặc định mọi chứng từ đều phải chạy theo cách này.

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />

    <!-- Nếu app muốn xin hiển thị notification thông thường
         trên Android 13+; không là prerequisite để start FGS. -->
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <application>
        <service
            android:name=".ProofUploadForegroundService"
            android:exported="false"
            android:foregroundServiceType="dataSync" />
    </application>
</manifest>
~~~

**Quan trọng:** `FOREGROUND_SERVICE_DATA_SYNC` là type-specific permission dành cho hành vi tương ứng theo target Android 14+; phải khai báo khi type được sử dụng. `POST_NOTIFICATIONS` có thể yêu cầu runtime permission khi muốn hiện notification như app notification thông thường, nhưng từ chối nó **không miễn yêu cầu** cung cấp notification FGS.

Khi app dùng WorkManager long-running worker, cần cấu hình/merge `SystemForegroundService` và type đúng theo tài liệu WorkManager, **không** copy một manifest service riêng rồi coi WorkManager tự dùng nó. Khi dùng FGS type khác (location/mediaPlayback/microphone), cần permission và prerequisites riêng.

## 10. Kotlin: khởi chạy từ hành động user khi app đang hiển thị

Ví dụ UI đã có `operationId = "op-73"` và file staging/DB outbox thuộc account A được commit trước đó. Code start chỉ truyền **ID của công việc**; không đưa bytes ảnh/token/địa chỉ khách vào Intent.

~~~kotlin
import android.app.ForegroundServiceStartNotAllowedException
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.core.content.ContextCompat

fun startVisibleProofUpload(
    context: Context,
    operationId: String,
    onNotStarted: (String) -> Unit
) {
    val intent = Intent(
        context, ProofUploadForegroundService::class.java
    ).apply {
        action = ProofUploadForegroundService.ACTION_START
        putExtra(
            ProofUploadForegroundService.EXTRA_OPERATION_ID,
            operationId
        )
    }

    try {
        // Chỉ gọi trong use case user-initiated khi app ở trạng
        // thái được phép start FGS và đã stage/persist công việc.
        ContextCompat.startForegroundService(context, intent)
    } catch (error: RuntimeException) {
        // Production phân loại ForegroundServiceStartNotAllowed-
        // Exception, SecurityException, thiếu service/type...
        // Không spin retry startForegroundService() từ background.
        onNotStarted("Không thể bắt đầu gửi ngay; đã lưu chờ gửi")
    }
}
~~~

**Ghi chú:** `ForegroundServiceStartNotAllowedException` được đưa vào import để nhận diện trên Android 12+, nhưng đoạn minh họa bắt `RuntimeException` rộng cho thông báo UX. Với production cần **bắt/log phân loại lỗi hẹp**, không nuốt exception lập trình và không tuyên bố đã enqueue lại nếu DB/outbox chưa tồn tại. `ContextCompat` có đường tương thích API, nhưng điều kiện pháp lý của FGS vẫn theo OS/target và trạng thái app.

### 10.1. Không start service từ một callback cũ

Giả sử A bấm “Gửi ngay”, sau đó B active và một callback network của A mới trả về. Callback cũ **không được** tự gọi startForegroundService với `currentAccount=B`. Cần một immutable `operationId` đã gắn owner A và kiểm tra epoch/session ở tầng hành động trước khi start.

## 11. Kotlin: tạo notification channel và thông báo tiến độ

~~~kotlin
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build
import androidx.core.app.NotificationCompat

private const val PROOF_CHANNEL = "proof_transfer"
private const val PROOF_NOTIFICATION_ID = 7301

fun ensureProofChannel(context: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val manager = context.getSystemService(
            NotificationManager::class.java
        )
        manager.createNotificationChannel(
            NotificationChannel(
                PROOF_CHANNEL,
                "Truyền chứng từ",
                NotificationManager.IMPORTANCE_LOW
            )
        )
    }
}

fun buildProofNotification(
    context: Context,
    sentBytes: Long,
    totalBytes: Long?
): Notification {
    val boundedPercent = if (totalBytes != null &&
        totalBytes > 0L
    ) {
        ((sentBytes.coerceIn(0L, totalBytes) * 100.0) /
            totalBytes).toInt().coerceIn(0, 100)
    } else {
        0
    }

    return NotificationCompat.Builder(
        context, PROOF_CHANNEL
    )
        // Ứng dụng phải cung cấp icon đơn sắc hợp lệ:
        .setSmallIcon(R.drawable.ic_stat_upload)
        .setContentTitle("Đang gửi chứng từ")
        .setContentText(
            if (totalBytes == null)
                "Đang chuẩn bị truyền dữ liệu"
            else "$boundedPercent% đã truyền"
        )
        .setOnlyAlertOnce(true)
        .setOngoing(true)
        .setProgress(
            100,
            boundedPercent,
            totalBytes == null || totalBytes <= 0L
        )
        .build()
}
~~~

**Lưu ý về code:** `R.drawable.ic_stat_upload` là tài nguyên **ứng dụng phải tự chuẩn bị**; đoạn minh họa không tự tạo drawable. `NotificationManager.IMPORTANCE_LOW` phù hợp channel không gây âm thanh mỗi lần update, nhưng vẫn phải đáp ứng tiêu chí notification foreground theo OS; hãy test presentation trên API/thiết bị thật.

### 11.1. Progress 100% không là backend ACK

Nếu `sentBytes == totalBytes`, chỉ nghĩa **client cho rằng đã gửi hết payload**. Kết quả phải chờ backend trả receipt; UI nên chuyển từ **“Đang truyền 100%”** sang **“Đang xác nhận”**, sau đó chỉ **“Đã gửi”** khi `BB-73` đã được commit vào DB. Không chuyển service sang Confirmed từ event network bytesWritten.

### 11.2. Không cập nhật notification trên mọi buffer

Một stream 20 MiB đọc mỗi lần 64 KiB sẽ có \(20\times1\,048\,576/65\,536=320\) chunk. Phát 320 lần cập nhật notification chỉ vì mỗi chunk hoàn tất làm tốn IPC/UI, có thể gây notification spam. Throttle ví dụ theo **bước 1% hoặc mỗi 500–1000 ms**, vẫn cập nhật ngay khi job lỗi, dừng hoặc kết thúc.

## 12. Kotlin: khung Service promote trước, làm I/O sau, có đường dừng

Mã dưới đây cố ý thể hiện **phần vòng đời FGS**; `uploadOutboxOperation` là **hook chưa có backend triển khai**. Worker phải nối hook này với repository/outbox theo owner, retry và idempotency riêng; **không nên copy nguyên đoạn rồi coi là ứng dụng upload hoàn chỉnh**.

~~~kotlin
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.util.Log
import androidx.core.app.NotificationManagerCompat
import androidx.core.app.ServiceCompat
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch

class ProofUploadForegroundService : Service() {
    companion object {
        const val ACTION_START = "delivery.START_PROOF_UPLOAD"
        const val ACTION_CANCEL = "delivery.CANCEL_PROOF_UPLOAD"
        const val EXTRA_OPERATION_ID = "operationId"
    }

    private val scope = CoroutineScope(
        SupervisorJob() + Dispatchers.IO
    )
    private var activeJob: Job? = null

    override fun onCreate() {
        super.onCreate()
        ensureProofChannel(this)
    }

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {
        if (intent?.action == ACTION_CANCEL) {
            activeJob?.cancel()
            stopSelf()
            return START_NOT_STICKY
        }

        if (intent?.action != ACTION_START) {
            stopSelfResult(startId)
            return START_NOT_STICKY
        }

        val operationId = intent.getStringExtra(EXTRA_OPERATION_ID)
        if (operationId.isNullOrBlank()) {
            stopSelfResult(startId)
            return START_NOT_STICKY
        }

        if (activeJob?.isActive == true) {
            // Demo chỉ cho một transfer tại một thời điểm.
            // Production cần queue/intent idempotency rõ ràng.
            return START_NOT_STICKY
        }

        val type = if (
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q
        ) {
            ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
        } else {
            0
        }

        try {
            ServiceCompat.startForeground(
                this,
                PROOF_NOTIFICATION_ID,
                buildProofNotification(this, 0L, null),
                type
            )
        } catch (e: RuntimeException) {
            // Missing type, SecurityException, start not allowed...
            // Phải phân loại lỗi; outbox đã có và còn Pending.
            Log.w("ProofTransfer", "FGS promotion failed", e)
            stopSelfResult(startId)
            return START_NOT_STICKY
        }

        activeJob = scope.launch {
            try {
                uploadOutboxOperation(operationId)
                // Cập nhật DB receipt trước khi báo thành công.
            } catch (e: CancellationException) {
                // Persist PausedByUser/Retryable nếu operation còn.
                throw e
            } catch (e: Exception) {
                // Persist FailedRetryable/NeedsAuth đúng loại lỗi.
                Log.w("ProofTransfer", "Upload failed", e)
            } finally {
                ServiceCompat.stopForeground(
                    this@ProofUploadForegroundService,
                    ServiceCompat.STOP_FOREGROUND_REMOVE
                )
                stopSelfResult(startId)
            }
        }
        return START_NOT_STICKY
    }

    // Hợp đồng còn phải được app cài đặt qua repo/DI.
    private suspend fun uploadOutboxOperation(operationId: String) {
        // Ví dụ: repo.loadByIdAndOwner, kiểm tra account,
        // stream upload op-73, progress DB/notification,
        // server ACK, commit receipt BB-73.
        // Không có HTTP ở snippet này.
    }

    override fun onTimeout(startId: Int, fgsType: Int) {
        // Callback trên Android 15+ cho các type có timeout.
        // Quota hết: giữ outbox, dừng service thật nhanh.
        activeJob?.cancel()
        stopSelf()
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
~~~

### 12.1. Những giới hạn quan trọng của skeleton

- Chưa implement HTTP, retry, notification progress update, credential provider, DB transaction, Cancel action PendingIntent, timeout recovery hoặc concurrency service start; **không thể dùng production như hiện tại**.
- `onTimeout(startId, fgsType)` là callback áp dụng trên Android 15+ (compileSdk hiện đại); code phải được kiểm tra với compileSdk/AndroidX của dự án. Các type và OS version có callback/timeout khác nhau; không giả callback luôn đến trên Android cũ.
- `stopForeground` và `stopSelfResult` cần phối hợp start IDs nếu app có nhiều `onStartCommand`; sample giới hạn **một operation đang active**.
- `Log.w` chỉ log category lỗi; **không log token, ảnh, địa chỉ, email hoặc location**. Với một số throwable, message có thể chứa URL/PII: production cần sanitizer.
- Trong `finally` phải đảm bảo DB đã ghi trạng thái terminal/paused trước khi notification biến mất; không giả network cancel đồng nghĩa server cancel.
- Không tạo foreground service trong manifest rồi “start on boot” theo thói quen: Android 15+ còn hạn chế `BOOT_COMPLETED` theo type.

## 13. Cancel thực sự: notification action cần trỏ tới hành động được kiểm soát

Nút **“Dừng gửi”** phải có semantics rõ. Có ít nhất ba trạng thái:

| Khi user bấm Dừng | Có thể làm gì? | Điều không thể cam kết |
| --- | --- | --- |
| Chưa mở kết nối | Không gửi request; đánh dấu PausedByUser | Không có task/callback cũ đang đến sau |
| Đang stream byte | Cancel HTTP + coroutine; giữ staging và outbox | Server chưa nhận toàn bộ |
| Đã gửi hết byte, chờ ACK | Có thể ngưng UI retry, sau đó reconcile | Backend chưa commit |
| Server đã commit `BB-73` | Lưu receipt, không gửi lại | Không thể “undo server” chỉ bằng cancel socket |
| User dừng app từ OS Task Manager | Process/FGS có thể bị dừng ngoài callback của app | `onDestroy`/`finally` luôn được chạy |

### 13.1. Android notification action có thể dùng PendingIntent

~~~kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat

fun cancelUploadPendingIntent(
    context: Context
): PendingIntent {
    val stopIntent = Intent(
        context, ProofUploadForegroundService::class.java
    ).apply {
        action = ProofUploadForegroundService.ACTION_CANCEL
    }

    return PendingIntent.getService(
        context,
        7301,
        stopIntent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}

// Khi build notification, nối thêm:
// .addAction(
//     R.drawable.ic_stat_cancel,
//     "Dừng gửi",
//     cancelUploadPendingIntent(context)
// )
~~~

**Mã là một phần của ví dụ**, `ic_stat_cancel` cũng do app cung cấp. Nếu hỗ trợ **nhiều operation song song**, mỗi action phải gắn operation ID/owner opaque và PendingIntent identity riêng; nếu không, user bấm Cancel của A có thể dừng nhầm job của B. Khi app stop bởi Android Task Manager, service không nhất thiết nhận action này; quá trình khôi phục phải dựa **DB state** chứ không đợi một callback Cancel.

### 13.2. Cancel không được xóa dữ liệu chưa gửi

Một file chứng từ chưa có server receipt thường cần giữ ở trạng thái `PausedByUser` hoặc `NeedsReview` theo policy. Tùy UX, “Dừng gửi” khác “Xóa chứng từ khỏi máy” và “Thu hồi dữ liệu đã gửi lên server”. Không gộp ba hành động thành một nút hoặc mặc định xóa file ngay vì coroutine bị hủy.

## 14. Long-running WorkManager: “worker có notification” vẫn cần hiểu FGS

WorkManager hỗ trợ long-running `CoroutineWorker` qua `setForeground(ForegroundInfo)`. WorkManager có thể quản lý foreground service phía dưới, theo dõi tiến độ và cancel worker. Đây là lựa chọn phù hợp khi cần **persistence/retry/dependency** và công việc vẫn nằm trong các điều kiện OS.

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ForegroundInfo
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import kotlinx.coroutines.CancellationException

class ProofUploadWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val operationId = inputData.getString("operationId")
            ?: return Result.failure()

        // Với long-running worker, cần ForegroundInfo và
        // notification/type phù hợp trước phần xử lý dài.
        val foregroundInfo = ForegroundInfo(
            PROOF_NOTIFICATION_ID,
            buildProofNotification(
                applicationContext, 0L, null
            ),
            android.content.pm.ServiceInfo
                .FOREGROUND_SERVICE_TYPE_DATA_SYNC
        )
        setForeground(foregroundInfo)

        return try {
            // Demo: repo xử lý op-73, update progress bằng
            // setProgress; dùng retry/idempotency thực tế.
            setProgress(workDataOf("phase" to "started"))
            Result.success()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            Result.retry()
        }
    }
}
~~~

**Cảnh báo rất quan trọng:** sample WorkManager giả lập phần repo, nên `Result.success()` **chưa có nghĩa server ACK** khi copy nguyên đoạn. Phải thay bằng thực hiện upload bền vững và xác minh receipt trước khi success. Cần thiết lập **notification channel, manifest merge `SystemForegroundService` + foreground type**, WorkManager version hỗ trợ, Constraints và unique work/policy theo account+operation ID.

### 14.1. Không xem WorkManager+FGS là miễn quota trên Android 16

WorkManager dựa vào `JobScheduler`. **Từ Android 16, các job được tạo từ FGS và long-running WorkManager workers vẫn có thể tiêu hao job runtime quotas**, kể cả WorkManager dùng FGS phía dưới. Nếu ứng dụng có chuyển dữ liệu lớn do user chủ động bắt đầu, Android hướng dẫn xem xét **UIDT Job**. Nếu ứng dụng thật cần FGS độc lập, vẫn phải thỏa tiêu chí FGS; không chuyển sang `startForegroundService` chỉ vì một worker thiếu quota.

### 14.2. WorkManager không hứa chạy ngay theo đúng giây

`Constraints` như `NetworkType.CONNECTED`, backoff và OS scheduling quyết định lúc worker được chạy. Với `Result.retry()`, thời gian sau đó thay đổi theo policy/quota; không nói UI “Gửi trong 5 giây” nếu app không có khả năng đảm bảo. WorkManager có `WorkInfo`/progress để UI quan sát, nhưng phase/bytes phải phản ánh dữ liệu thật.

## 15. Android 14+: User-initiated Data Transfer (UIDT) Job

Từ Android 14 (API 34), `JobScheduler` có **user-initiated data transfer jobs** cho một số công việc **chuyển dữ liệu dài do người dùng khởi xướng**. Chúng có notification, hiển thị tiến độ và được OS thực thi theo quy tắc riêng. Đây là phương án thường nên đánh giá trước khi tự triển khai FGS `dataSync` cho upload/download lớn.

| Tiêu chí | UIDT job | FGS dataSync | WorkManager |
| --- | --- | --- | --- |
| User chủ động bắt đầu | Là yêu cầu cốt lõi | Thường phải có user-noticeable use case | Có thể user hoặc hệ thống |
| Chuyển dữ liệu dài | Mục tiêu chính | Có thể nếu type phù hợp | Có thể, phụ thuộc quota & scheduling |
| Notification | Bắt buộc theo cơ chế UIDT | Bắt buộc cho FGS | Có thể, với long-running worker |
| Ngữ nghĩa chạy | OS JobScheduler + conditions | App Service quản lý lifecycle/type | Scheduler + DB work graph |
| Có thể bị OS dừng/hạn chế | **Có** | **Có** | **Có** |
| Cần persistent file/outbox | **Có** | **Có** | **Có** |
| Android availability | API 34+ | Nhiều phiên bản, rules đổi theo target/OS | Theo thư viện/OS |
| Phù hợp periodic silent sync | **Không** | Thường **không** | Thường **có** |

UIDT không phải “exemption để app tự chạy nền tùy ý”. Job phải được schedule khi ứng dụng **đang visible hoặc có điều kiện khởi tạo được phép**, người dùng đã khởi xướng rõ, có thông báo và điều kiện/quyền tương ứng. OS vẫn có thể trì hoãn hoặc dừng theo tình trạng hệ thống. Cần xem `JobInfo.Builder.setUserInitiated(true)`, network constraints và notification APIs của bản Android tương ứng.

**Android 16:** UIDT jobs được tài liệu Android nêu là **không tính vào job quota thông thường** như long-running WorkManager FGS; nhưng không được đồng nhất với không giới hạn tài nguyên hoặc không thể bị stop. Khi không đủ điều kiện UIDT, có fallback sang WorkManager/FGS đúng mục tiêu, không cố gắn nhãn user-initiated cho sync định kỳ.

## 16. Android 15+: dataSync/mediaProcessing có thời hạn khi app ở nền

Với ứng dụng target **Android 15 (API 35)+**, Android giới hạn tổng thời gian một số loại FGS được chạy khi app ở background:

- `dataSync`: **tổng khoảng 6 giờ trong khoảng 24 giờ** theo cơ chế platform.
- `mediaProcessing`: **ngân sách 6 giờ riêng** theo loại tương ứng; type này được bổ sung ở Android 15.
- Ngân sách **tính theo ứng dụng và type**, chia sẻ giữa các instance service cùng type; không có 6 giờ riêng cho mỗi ảnh/upload.
- Khi quota hết, OS gọi `Service.onTimeout(int startId, int fgsType)` (trên API hỗ trợ) và service phải **stop rất nhanh**, nếu không có thể dẫn tới exception/crash do timeout.
- Việc app được user đưa lại foreground có ảnh hưởng tới cách reset ngân sách theo quy định platform; **không dùng thao tác làm Activity hiện giả** để né giới hạn.
- Khi ngân sách đã cạn, attempt mở thêm `dataSync` FGS trong nền có thể bị từ chối với `ForegroundServiceStartNotAllowedException`.
- `shortService` có timeout riêng ngắn hơn nhiều; không tính “3 phút” vào “6 giờ” theo cách tự giả định.

**Không diễn giải 6 giờ là một SLA bảo đảm service được chạy liên tục 6 giờ.** OS vẫn có thể dừng sớm do tài nguyên, quyền, user stop hoặc quy tắc khác. Thời gian quota cũng không phải thời gian truyền data đã xác nhận bởi server.

### 16.1. Ví dụ bài toán ngân sách

Giả sử cùng một app và loại `dataSync` có các phiên chạy thuộc cửa sổ mà platform theo dõi, **chỉ xét phép cộng minh họa**:

| Phiên | Thời gian FGS background | Tổng được tính |
| --- | ---: | ---: |
| S1: gửi batch ảnh | 1 giờ 20 phút | 1 giờ 20 phút |
| S2: tải file lớn | 2 giờ 10 phút | 3 giờ 30 phút |
| S3: import media | 1 giờ 40 phút | 5 giờ 10 phút |
| Dự toán cho S4 trước mức 6 giờ | **50 phút** | 6 giờ |

Nếu S4 cần thêm 90 phút, không được tin rằng FGS sẽ chạy hết chỉ vì user bấm “Gửi”. Có thể chia nhỏ/resumable, dùng UIDT nếu đủ điều kiện, hoặc WorkManager với lịch do OS quyết định. Hãy nêu rõ khi nào file chỉ **SavedOffline**, khi nào server thực sự **Confirmed**.

### 16.2. Timeout phải dẫn tới state bền vững

~~~text
OS: onTimeout(startId, fgsType)
  -> Ngừng nhận batch/job mới
  -> Cancel/close network task theo policy
  -> Giữ file app-private + outbox operationId
  -> Ghi RetryEligible / PausedByOS / NeedsReview
  -> stopSelf() nhanh trước thời hạn hệ thống
  -> Từ UI: "Đã tạm dừng, sẽ tiếp tục khi được phép"

KHÔNG:
  onTimeout -> startForegroundService() lặp lại
  onTimeout -> xóa chứng từ chưa ACK
  onTimeout -> báo đã gửi vì bytesWritten==total
~~~

**Điểm khó:** timeout callback yêu cầu stop nhanh; không nên chạy một DB transaction/network cleanup rất lâu **trong callback** rồi mới stop. Thiết kế durable checkpoints **trước đó**, để nếu onTimeout chỉ có vài giây thì file/outbox vẫn đủ thông tin phục hồi. Khi job cần reauth/user retry, không tự động khởi động FGS từ background vi phạm quy định.

### 16.3. Android 15 BOOT_COMPLETED

Từ Android 15 với target API tương ứng, `BOOT_COMPLETED` **không còn được phép khởi chạy một số loại FGS**, trong đó các loại transfer như `dataSync` có hạn chế cụ thể. Không thiết kế “mỗi lần reboot thì broadcast receiver gọi FGS và gửi mọi outbox” làm đường khôi phục duy nhất. Sau reboot, repository có thể phục hồi pending operations; chọn JobScheduler/WorkManager/UIDT từ **sự kiện khởi xướng hợp lệ** và các điều kiện do OS cho phép.

## 17. Android shortService: không là mẹo có ba phút cho mọi job

`shortService` dành cho công việc ngắn, rất cần hoàn tất, với timeout khoảng **3 phút** theo quy tắc Android. Điểm quan trọng:

- Có thể bị timeout/ANR nếu không dừng nhanh.
- Không thể tự xâu chuỗi vô hạn các shortService để duy trì process.
- Khi chuyển type, OS kiểm tra điều kiện để bắt đầu loại FGS mới.
- Không cho `shortService` khởi chạy các FGS khác để kéo dài đời.
- Một tác vụ upload có thể biến thành 20 phút vì mạng chậm; **không chọn shortService** chỉ vì kỳ vọng bình thường nó chạy 90 giây.
- Khi service cần truy cập camera/location/microphone đang cấp while-in-use, type shortService không biến những permission đó thành background permission.

**Ví dụ phân biệt:** cập nhật trạng thái thiết bị trong 20 giây có thể xem xét shortService theo quy định nếu có lý do thật; đồng bộ hàng trăm ảnh mất hàng giờ không được ép type shortService. Tùy use case, WorkManager/UIDT hoặc một FGS type khác có thể đúng hơn.

### 17.1. Không đánh đổi tuân thủ để cải thiện tỷ lệ sống

Các cách “giữ sống” như startForegroundService loop sau Stop, khai báo specialUse vô cớ, luôn duy trì một notification ưu tiên thấp chỉ để giữ CPU, hoặc dùng boot receiver để khởi động lại service bị OS cấm là **thiết kế sai**. Hệ điều hành giới hạn FGS chính để bảo vệ pin, quyền riêng tư và khả năng kiểm soát của người dùng.

## 18. Android 16: job quota và Worker foreground không còn là lối thoát

Android 16 (API 36) áp dụng runtime quotas cho các background jobs được khởi tạo từ FGS, bao gồm công việc đi qua `JobScheduler`, WorkManager và một số scheduler khác. Vì vậy:

- `WorkManager.setForeground()` có thể làm worker được chạy bằng foreground service, **nhưng job scheduler quota vẫn có thể hết**.
- Một FGS đang chạy không “bảo kê” cho mọi JobScheduler jobs mà nó schedule.
- Nếu cần chuyển file lớn do **người dùng trực tiếp khởi xướng**, UIDT là phương án được Android đề xuất và có mô hình quota riêng.
- Nếu dùng FGS trực tiếp như phương án thay thế, **vẫn phải có user-noticeable use case + type/permission hợp lệ + background start eligibility**.
- Test trên **Android 16 thật** với hạn chế/quota, không chỉ chạy emulator Android 12 và kết luận WorkManager luôn hoạt động.

### 18.1. Bảo đảm thực tế nằm ở dữ liệu, không ở scheduler

Một job không được chạy ngay không nên làm mất:
- File `proof-73` đã stage.
- `op-73` gắn immutable owner A/`org-1`.
- Số byte/part đã gửi **được backend xác nhận**.
- Mã receipt `BB-73` nếu server đã commit.
- Quyền Cancel/Retry của user sau khi quay lại app.

**“Eventually retry” không phải lời hứa luôn chạy trước một thời hạn cụ thể**. Kết quả nghiệp vụ phụ thuộc kết nối, quyền tài khoản, khả năng OS, backend và tác động của người dùng.

## 19. Notification visibility và cách người dùng thực sự kiểm soát công việc

Một notification foreground có thể nằm ở status bar, notification drawer hoặc được hệ thống trình bày theo cách khác, tùy API/version/permission/channel và thiết lập người dùng. **Yêu cầu có notification không đồng nghĩa UI luôn hiển thị cùng một chỗ**.

### 19.1. Ba mức minh bạch

| Mức | Nội dung | Cần làm gì |
| --- | --- | --- |
| **In-app progress** | `Pending / Uploading / WaitingAck / Confirmed` và action | Luôn sẵn khi user vào màn phù hợp |
| **OS notification** | Tình trạng có thể hiểu, progress khi thực, action dừng/mở | FGS bắt buộc khai báo; permission/channel theo OS |
| **History/result** | Bản ghi thời điểm server ACK, lỗi và cách xử lý | Bền vững trong DB, tách progress khỏi receipt |

Nếu user từ chối `POST_NOTIFICATIONS`, **không được hiển thị một notification giả trong app rồi bỏ foreground notification**. Ngược lại, nếu OS quản lý notification ở một khu vực khác thông thường, app vẫn phải hỗ trợ user theo dõi/cancel khi họ mở lại ứng dụng.

### 19.2. Khả năng tiếp cận và nội dung notification

- Tiêu đề thông báo có **động từ + đối tượng**: “Đang gửi chứng từ”.
- Không đưa tên khách hàng/địa chỉ/đơn hàng nhạy lên màn hình khóa nếu không cần.
- Với progress không có tổng byte, dùng spinner/indeterminate thay vì hiển thị 0% giả.
- Không phát âm thanh/rung khi mỗi buffer được ghi; `setOnlyAlertOnce` và cập nhật có throttle.
- Action Cancel phải có nhãn và xử lý thật; TalkBack/VoiceOver nhận được tên rõ.
- Khi công việc dừng theo user, thông báo chuyển sang Paused hoặc biến mất theo UX; DB vẫn giữ trạng thái.
- Không dùng notification để thúc ép user cấp quyền rộng không liên quan.
- Tôn trọng ngôn ngữ, kích thước chữ, Reduce Motion, do-not-disturb và thông báo tổng hợp.

## 20. Kiến trúc state machine: service chỉ là executor tạm thời

### 20.1. Trạng thái nên có

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Ready: File staged + DB commit
    Ready --> Running: User starts / OS dispatch
    Ready --> WaitingForNetwork: Constraint unmet
    Running --> WaitingAck: Payload uploaded
    Running --> PausedByUser: Cancel
    Running --> PausedByOS: Timeout / OS stop
    Running --> RetryEligible: Network error
    WaitingAck --> Confirmed: Server receipt + DB commit
    WaitingAck --> RetryEligible: ACK lost / unknown
    RetryEligible --> Running: Authorized retry
    PausedByOS --> RetryEligible: Conditions restored
    PausedByUser --> Running: Explicit resume
    WaitingForNetwork --> Running: Eligible schedule
    Running --> NeedsAuth: Token revoked / user logout
    NeedsAuth --> Running: Owner reauthorized
    Confirmed --> [*]: Retention cleanup
~~~

**Những cái tên thuộc domain app**, không phải state enum mặc định của Android `Service`/WorkManager. Quan trọng hơn tên là **bất biến**:

1. Chỉ tạo `Ready` sau file staging và local DB transaction đã thành công.
2. `Running` không làm mất `Ready`/outbox nếu process bị kill.
3. `WaitingAck` không tự thành `Confirmed` khi upload percent=100.
4. `Confirmed` cần receipt từ backend đã được authorize/commit.
5. Cancel không giả định backend rollback.
6. Retry dùng **cùng `operationId`, account/tenant và payload revision** khi idempotency contract yêu cầu.
7. Khi account A không còn hợp lệ, không tự dùng token B.
8. Không gửi ảnh/temp file/credential vào Intent extras hoặc notification content.

### 20.2. Outbox/receipt và idempotency

~~~text
proof_media:
  ownerAccount = A
  tenant = org-1
  order = 73
  proofId = proof-73
  fileId = file-73
  sha256 = <hash>
  fileSize = 20 MiB
  state = Ready

outbox:
  ownerAccount = A
  operationId = op-73
  proofId = proof-73
  state = Ready | Running | WaitingAck | Confirmed | ...
  retryCount = ...
  serverReceipt = null | BB-73

HTTP request:
  Idempotency-Key: op-73
  credential = token for owner A, never current global token
~~~

**Không có transaction nguyên tử giữa Android filesystem, HTTP và SQLite**. Client cần tự phục hồi khi file copy xong nhưng DB chưa commit, hoặc khi server đã commit mà response ACK mất. Server phải thực thi idempotency theo principal/payload contract thật; chỉ gửi cùng header không bảo đảm API đã được thiết kế idempotent.

### 20.3. Ranh giới FGS với một DB worker thông thường

Một foreground service không nên **sở hữu** bản ghi dữ liệu nghiệp vụ chỉ nằm trong RAM của service. Người quản lý trạng thái là repository. Khi service bị dừng, UI và scheduler có thể đọc DB và quyết định retry/reauth/cleanup. Đây là lý do một bài về FGS phải có phần **dữ liệu bền vững**, nhưng không có nghĩa cứ có outbox thì nhất thiết cần FGS.

## 21. iOS không có Android Foreground Service: chọn cơ chế theo công việc

Trên iOS/iPadOS không có một API chung tương đương `startForegroundService() + ongoing Android notification`. Có các cơ chế **OS phân quyền theo loại tác vụ**:

| Use case iOS | API/cơ chế | Khả năng và giới hạn |
| --- | --- | --- |
| File HTTP(S) upload/download đã stage | `URLSessionConfiguration.background(withIdentifier:)` | OS quản lý transfer riêng, có thể tiếp tục khi app suspended/terminated bởi OS |
| Làm mới dữ liệu định kỳ/không khẩn | `BGAppRefreshTask`/`BGProcessingTask` | Hệ thống chọn thời điểm; expiration handler/cancel |
| User bấm làm xử lý nặng, rời app giữa chừng | `BGContinuedProcessingTask` nếu SDK/OS hỗ trợ | Bắt đầu từ foreground user action, progress hiển thị và có thể hủy, OS vẫn được terminate |
| Hoàn tất nhanh khi app vừa background | `UIApplication.beginBackgroundTask` | Chỉ thời gian hữu hạn do OS cấp, **không** là scheduler |
| Phát âm thanh | Audio session/background mode hợp lệ | Phải đang thực sự phát/thu theo policy |
| Navigation/location | Core Location + background mode/authorization khi đủ điều kiện | Không dùng chỉ để giữ process |
| Push thay đổi dữ liệu | APNs background push theo điều kiện | Không bảo đảm luôn phát đúng lúc |
| Hiển thị tiến độ đơn hàng | UI + UserNotifications/Live Activities phù hợp | Hiển thị **không tự cấp** runtime execution |

**Cần tránh câu nói cũ “iOS chỉ có BGAppRefresh và BGProcessing, không thể xử lý job kéo dài khi user rời app”.** Apple bổ sung **Continuous Background Tasks (BGContinuedProcessingTask)** từ hệ API giới thiệu năm 2025: nhiệm vụ user khởi xướng có thể tiếp tục khi chuyển nền trên các phiên bản iOS/iPadOS hỗ trợ. Song **không đồng nghĩa Android FGS**: cơ chế scheduling, Live Activity progress, resource constraints, sự kiện Cancel/termination và availability khác nhau. Phải kiểm tra phiên bản deployment/SDK và điều kiện thật.

### 21.1. iOS user force-quit khác OS termination

Apple mô tả rằng background URLSession thường tiếp tục khi app bị OS suspend/terminate theo điều kiện, nhưng nếu **user chủ động force-quit** từ app switcher, các background transfers chịu quy tắc nghiêm khác: session transfers có thể bị hủy, app không tự relaunch như khi OS kết thúc tiến trình. Không hứa “background URLSession luôn chạy dù user force quit”.

### 21.2. Quyền được bắt đầu không phải quyền chạy vô hạn

- `BGTaskScheduler.submit` thành công không nghĩa hệ thống **đã bắt đầu** chạy task.
- `BGContinuedProcessingTask` có thể bị hủy/terminate do tài nguyên hoặc user; phải báo progress thật và có expiration/recovery.
- `beginBackgroundTask` hết thời gian phải end đúng lúc; không tự xin hàng trăm task để giữ sống.
- Live Activity là **giao diện**: tự hiển thị Live Activity không giúp mọi coroutine chạy khi app bị suspend.
- iOS Background Modes/capabilities phải **phù hợp chức năng**, không bật tùy tiện chỉ để tránh bị OS dừng.

## 22. Swift: background URLSession cho upload tệp đã lưu bền vững

Một file chứng từ từ camera/PhotosPicker được app stage dưới `Application Support` có thể upload qua `URLSession` cấu hình background. **Đối với background upload, dùng `uploadTask(with:fromFile:)`** thay vì giữ toàn bộ ảnh dưới `Data` và kỳ vọng process vẫn chạy.

~~~swift
import Foundation

final class ProofTransferDelegate: NSObject,
    URLSessionTaskDelegate,
    URLSessionDataDelegate {

    private lazy var session: URLSession = {
        let config = URLSessionConfiguration.background(
            withIdentifier: "com.example.delivery.proof-transfer"
        )
        config.sessionSendsLaunchEvents = true
        config.isDiscretionary = false // User-started, policy ví dụ.
        return URLSession(
            configuration: config,
            delegate: self,
            delegateQueue: nil
        )
    }()

    // Caller phải có DB/Keychain/repository quản lý account A.
    func enqueueAlreadyStagedFile(
        fileURL: URL,
        destination: URL,
        operationId: String
    ) {
        var request = URLRequest(url: destination)
        request.httpMethod = "PUT"
        request.setValue(
            operationId,
            forHTTPHeaderField: "Idempotency-Key"
        )

        // Production: token cho đúng owner, DB mapping task
        // và authorization phải persist trước khi resume().
        let task = session.uploadTask(
            with: request,
            fromFile: fileURL
        )
        task.taskDescription = operationId
        // repo.persistMapping(taskId, operationId, owner A)
        task.resume()
    }

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didSendBodyData bytesSent: Int64,
        totalBytesSent: Int64,
        totalBytesExpectedToSend: Int64
    ) {
        // Progress gửi bytes, không phải server ACK.
        // Throttle UI/Live Activity khi phù hợp.
    }

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didCompleteWithError error: Error?
    ) {
        // Nếu error != nil, phân loại Retryable/NeedsAuth.
        // Nếu error == nil, STILL kiểm tra response HTTP,
        // body receipt + DB commit trước khi Confirmed.
    }

    func urlSessionDidFinishEvents(
        forBackgroundURLSession session: URLSession
    ) {
        // Tích hợp AppDelegate completionHandler của background
        // session và gọi sau khi xử lý xong tất cả callbacks.
    }
}
~~~

### 22.1. Những giới hạn cố ý còn thiếu

- Snippet chưa có URL endpoint thật, token/auth signing, response body parsing, backend 403/409, DB mapping/cancel/cleanup, file protection hoặc AppDelegate handler; **không phải uploader production**.
- `taskDescription` không thay một **mapping bền vững** giữa taskIdentifier, account, operationId và file. Nếu process bị OS terminate, delegate/session phải được **recreate với cùng identifier** để nhận event.
- Background session HTTP(S) có những giới hạn API (ví dụ redirect/protocol khác default session). Upload trong nền phải dùng **file URL**; `Data`/stream upload không có semantics bền vững tương đương sau app exit.
- Request HTTP phải gắn **credential owner A** theo lifecycle phù hợp, handle token expiration/reauth; không đọc “token của account hiện tại” lúc callback.
- `error == nil` không nghĩa server trả 2xx/receipt. HTTP 403/500 có thể là response hợp lệ ở tầng transport nhưng thất bại ở tầng nghiệp vụ.
- Background transfer có thể được OS trì hoãn vì tài nguyên, network/discretionary conditions hoặc user force-quit; không đưa SLA “luôn dưới 10 giây”.

### 22.2. Khôi phục event khi OS relaunch

Khi iOS gọi `application(_:handleEventsForBackgroundURLSession:completionHandler:)`, ứng dụng cần tạo lại session có identifier tương ứng, gắn delegate, xử lý mọi event rồi gọi completion handler đúng thời điểm. Điều này **khác** mô hình Android Service restart. State nghiệp vụ vẫn phải trong DB để đối chiếu đã gửi/ACK-mất giữa các process.

## 23. iOS BGTaskScheduler và BGContinuedProcessingTask: hiển thị mà không giả foreground service

### 23.1. BGAppRefresh và BGProcessing

- `BGAppRefreshTaskRequest` cho refresh ngắn theo lịch do OS tự chọn; không thích hợp ép upload ảnh khổng lồ ngay khi user bấm.
- `BGProcessingTaskRequest` cho việc xử lý cần nhiều tài nguyên/điều kiện (network, external power tùy request), OS chọn lúc chạy; không hứa callback vào đúng giờ.
- Register identifiers, `BGTaskSchedulerPermittedIdentifiers`/capabilities và expiration handlers theo tài liệu và bản SDK; khi hết thời gian phải lưu checkpoints, cancel hợp lệ và set task completed với kết quả thật.
- Có thể dùng background URLSession cho transfer file; **không** tự dùng `BGProcessingTask` như một vòng while để bắt buộc giữ network sống.

### 23.2. BGContinuedProcessingTask: cơ chế mới cần hiểu đúng

Apple giới thiệu **`BGContinuedProcessingTaskRequest` / `BGContinuedProcessingTask`** trong bộ BackgroundTasks cập nhật năm 2025. Mục đích: công việc **user chủ động bắt đầu khi app foreground**, có thể mất nhiều phút hoặc lâu hơn như encode/export video, xử lý ảnh, chạy Core ML và tiếp tục khi user đưa app xuống background nếu nền tảng hỗ trợ.

- Request bắt đầu từ **user action** và app foreground, không phải cron chạy 02:00.
- Hệ thống có thể **queue** nếu thiếu tài nguyên hoặc fail nếu app dùng submission strategy `.fail`.
- Có **tiến độ được hệ thống trình bày bằng Live Activity**; người dùng có thể hủy.
- App phải cập nhật progress thực, xử lý cancellation/expiration và lưu checkpoints.
- OS vẫn có thể terminate task nếu cần tài nguyên; không cam kết chạy vô hạn.
- Chỉ triển khai khi **iOS/iPadOS và SDK hỗ trợ**; ở OS cũ dùng URLSession background, BGProcessingTask hoặc luồng phù hợp khác.
- Không cần mô phỏng notification Android FGS bằng cách duy trì local notification giả.

### 23.3. Swift: mô hình lên lịch dạng pseudocode có kiểm tra availability

~~~swift
import BackgroundTasks
import Foundation

// Pseudocode minh họa ý định, không phải một app
// BGTaskScheduler hoàn chỉnh. Cần đăng ký handler trong
// App lifecycle, cấu hình identifiers và availability.
func requestUserStartedProcessing() throws {
    // Với SDK/OS hỗ trợ BGContinuedProcessingTaskRequest:
    // let request = BGContinuedProcessingTaskRequest(
    //     identifier: "<bundle-id>.proof-export",
    //     title: "Đang xử lý chứng từ",
    //     subtitle: "Bạn có thể hủy từ tiến độ hệ thống"
    // )
    // request.strategy = .queue
    // try BGTaskScheduler.shared.submit(request)
    //
    // Handler: khôi phục operationId từ DB; update task.progress;
    // cancel khi hết hạn/user hủy; commit/checkpoint;
    // task.setTaskCompleted(success: ...)
}
~~~

Đoạn trên **cố ý là pseudocode**, vì exact availability, App lifecycle handler/entitlement, progress/concurrency semantics phụ thuộc bộ SDK đang tích hợp. Không được copy rồi đánh dấu “đã có một iOS foreground service”. Với upload file, **background URLSession** thường phù hợp hơn việc giữ Swift code chạy liên tục chỉ để truyền byte; `BGContinuedProcessingTask` phù hợp khi công việc phải **xử lý CPU/ML/media** trước hoặc trong quá trình user rời màn.

## 24. Riêng tư và account isolation: notification không được tiết lộ công việc của A cho B

Android FGS chạy trong cùng UID ứng dụng; notification ID/kênh cũng do app quản lý, **không tự phân vùng theo tài khoản đăng nhập nội bộ**. Nếu user A đang gửi chứng từ đơn 73 rồi B vào cùng thiết bị, cần ngăn:

- Notification của A hiển thị **tên khách/địa chỉ** mà B không được xem.
- Nút Cancel của B dừng nhầm operation của A (nếu policy không cho).
- Worker/retry của A dùng `currentAccessToken` của B.
- Service load file theo tên chung `proof.jpg` rồi gửi bản file B khác.
- Màn B đọc progress của A vì query thiếu `accountKey`.
- Activity mở từ notification của A điều hướng thẳng vào đơn 73 khi B active mà không reauth/switch account.
- Process death recovery đặt operation A dưới owner B.

### 24.1. Chỉ lưu ID bất biến vào Intent/PendingIntent

~~~text
Operation:
  id = op-73
  ownerAccount = A
  tenant = org-1
  order = 73
  fileId = file-73
  state = Uploading
  serverReceipt = null | BB-73

Intent:
  explicit component
  ACTION_START or ACTION_CANCEL
  operationId = op-73

Không cho vào Intent:
  refresh/access token, ảnh bytes, filename public,
  địa chỉ khách, JSON đơn hàng hoàn chỉnh.
~~~

Đến lúc xử lý, service tra **operationId → immutable owner** trong DB, verify session/authorization, nạp đúng file từ scoped storage. Nếu A đã logout, chuyển `NeedsAuth` hoặc cleanup theo retention; không tự dùng credential B. Nếu cần notification chung trên lock screen, chỉ hiển thị “Đang đồng bộ chứng từ” và progress không tiết lộ thông tin nhận dạng.

### 24.2. Notification action và deep link

- Nút “Mở tiến độ” dùng explicit/immutable PendingIntent phù hợp.
- UI khi mở phải xác định **current user**; nếu khác owner, yêu cầu đổi tài khoản/đăng nhập thay vì hiển thị dữ liệu A.
- Nút “Dừng gửi” gắn đúng operationId và bảo vệ idempotency; không nhận extras giả từ intent không tin cậy.
- Không để service `android:exported="true"` chỉ để một notification action nội bộ có thể gọi vào.
- Với iOS Live Activity/notification, áp dụng cùng nguyên tắc nội dung không nhạy và account-scoped navigation.

## 25. Quan sát và xử lý lỗi: progress phải trung thực qua process death

### 25.1. Ba nguồn trạng thái độc lập

| Nguồn | Chứng minh điều gì | Không chứng minh |
| --- | --- | --- |
| Android FGS/WorkManager status | OS đang/chưa chạy một executor | Server đã ghi đơn hàng |
| Network progress | Client đã viết bao nhiêu byte vào kết nối/tầng transfer | Server đã commit toàn bộ payload |
| DB/Backend receipt | API đã trả ACK được verify, trạng thái business đã commit | Tất cả network công việc khác hoàn tất |

**Progress percent = 100% và receipt = null** phải hiển thị `WaitingAck` hoặc `Reconciling`, không phải `Confirmed`.

### 25.2. Error classification

| Lỗi | Trạng thái nghiệp vụ | Xử lý |
| --- | --- | --- |
| Không có mạng | `WaitingForNetwork` | WorkManager/network constraint hoặc user retry sau |
| OS không cho start FGS | `Ready/Pending` | Không loop start; chọn scheduler đúng |
| Foreground promotion SecurityException | `BlockedByPermissionOrType` | Sửa manifest/type hoặc yêu cầu quyền thích hợp |
| HTTP 401 | `NeedsAuth` | Reauth token đúng owner |
| HTTP 403 | `Forbidden` | Không retry bằng token B hoặc xin thêm notification |
| HTTP 409 với receipt/idempotency contract | `Reconcile` | Đọc/đối chiếu outcome server |
| HTTP 500/timeout | `RetryEligible` | Backoff, giữ operationId/payload |
| User Cancel | `PausedByUser` | Hủy network; reconcile nếu ACK không rõ |
| OS Task Manager stop | Trạng thái có thể dở | Cold-start reconcile DB/server |
| FGS `onTimeout` | `PausedByOS` | Save checkpoint, dừng nhanh |
| File staged bị mất | `NeedsFile` | User chọn/chụp lại, không upload file rỗng |
| App logout A | `NeedsAuth/Paused` | Không sử dụng credential B |

### 25.3. Test không cần thu toàn bộ dữ liệu nhạy

Metrics hữu ích: phase duration (khởi động→promote, promote→network, upload→ACK), retry count, bytes acknowledged by backend, worker scheduling latency, OS API level, FGS type, quota events và trạng thái notification permission. Không log access token, raw chứng từ, tọa độ người nhận, full URL có query token, hay exception message chứa PII.

## 26. Kotlin: kiểm thử quyết định FGS bằng hàm thuần

Đừng unit test bằng cách gọi `startForegroundService()` trong JVM khi mục tiêu chỉ là chọn **đúng API**. Tách decision policy khỏi OS adapter. Hàm dưới giả định đã phân loại tác vụ:

~~~kotlin
enum class MobileWorkKind {
    SMALL_IN_APP,
    DEFERRED_SYNC,
    USER_LONG_TRANSFER,
    USER_MEDIA_PLAYBACK,
    SHORT_URGENT
}

enum class WorkPath {
    IN_PROCESS,
    WORK_MANAGER,
    USER_INITIATED_TRANSFER_JOB,
    FOREGROUND_SERVICE,
    BLOCKED_NEEDS_USER_ACTION
}

data class WorkEnvironment(
    val androidApi: Int,
    val appVisible: Boolean,
    val userInitiated: Boolean,
    val fgServiceTypeEligible: Boolean
)

fun chooseWorkPath(
    kind: MobileWorkKind,
    env: WorkEnvironment
): WorkPath {
    return when (kind) {
        MobileWorkKind.SMALL_IN_APP ->
            WorkPath.IN_PROCESS

        MobileWorkKind.DEFERRED_SYNC ->
            WorkPath.WORK_MANAGER

        MobileWorkKind.USER_LONG_TRANSFER -> when {
            !env.userInitiated ->
                WorkPath.WORK_MANAGER
            env.androidApi >= 34 && env.appVisible ->
                WorkPath.USER_INITIATED_TRANSFER_JOB
            env.appVisible && env.fgServiceTypeEligible ->
                WorkPath.FOREGROUND_SERVICE
            else ->
                WorkPath.BLOCKED_NEEDS_USER_ACTION
        }

        MobileWorkKind.USER_MEDIA_PLAYBACK ->
            if (env.fgServiceTypeEligible &&
                env.userInitiated && env.appVisible
            ) WorkPath.FOREGROUND_SERVICE
            else WorkPath.BLOCKED_NEEDS_USER_ACTION

        MobileWorkKind.SHORT_URGENT ->
            if (env.userInitiated &&
                env.appVisible &&
                env.fgServiceTypeEligible
            ) WorkPath.FOREGROUND_SERVICE
            else WorkPath.BLOCKED_NEEDS_USER_ACTION
    }
}
~~~

**Giới hạn chính sách:** `fgServiceTypeEligible` chỉ là giả lập quyết định đã kiểm tra manifest/type/permission, không tự xác minh runtime OS; một số trường hợp background có exemption hợp lệ mà hàm này **cố ý không mô hình hóa** để tránh biến exemption thành đường mặc định. `USER_LONG_TRANSFER` với UIDT còn cần điều kiện cụ thể khác; hàm ưu tiên UIDT khi API 34+ và user action visible, nhưng **không hứa job luôn accepted**. Đây là hàm test logic routing, không phải implementation scheduler.

### 26.1. JUnit: các trường hợp tối thiểu

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class WorkSelectionPolicyTest {
    @Test
    fun deferredSyncUsesWorkManager() {
        val env = WorkEnvironment(
            androidApi = 36,
            appVisible = false,
            userInitiated = false,
            fgServiceTypeEligible = true
        )
        assertEquals(
            WorkPath.WORK_MANAGER,
            chooseWorkPath(MobileWorkKind.DEFERRED_SYNC, env)
        )
    }

    @Test
    fun visibleUserTransferPrefersUidtFromAndroid14() {
        val env = WorkEnvironment(
            androidApi = 34,
            appVisible = true,
            userInitiated = true,
            fgServiceTypeEligible = true
        )
        assertEquals(
            WorkPath.USER_INITIATED_TRANSFER_JOB,
            chooseWorkPath(
                MobileWorkKind.USER_LONG_TRANSFER, env
            )
        )
    }

    @Test
    fun userTransferOnOldOsCanUseEligibleFgs() {
        val env = WorkEnvironment(
            androidApi = 31,
            appVisible = true,
            userInitiated = true,
            fgServiceTypeEligible = true
        )
        assertEquals(
            WorkPath.FOREGROUND_SERVICE,
            chooseWorkPath(
                MobileWorkKind.USER_LONG_TRANSFER, env
            )
        )
    }

    @Test
    fun arbitraryBackgroundLaunchIsNotDefault() {
        val env = WorkEnvironment(
            androidApi = 35,
            appVisible = false,
            userInitiated = true,
            fgServiceTypeEligible = true
        )
        assertEquals(
            WorkPath.BLOCKED_NEEDS_USER_ACTION,
            chooseWorkPath(
                MobileWorkKind.USER_LONG_TRANSFER, env
            )
        )
    }

    @Test
    fun smallForegroundWorkNeedsNoService() {
        val env = WorkEnvironment(
            androidApi = 36,
            appVisible = true,
            userInitiated = true,
            fgServiceTypeEligible = false
        )
        assertEquals(
            WorkPath.IN_PROCESS,
            chooseWorkPath(
                MobileWorkKind.SMALL_IN_APP, env
            )
        )
    }
}
~~~

Đây là **unit test kiến trúc**, không chứng minh khả năng start FGS thực. Để biết manifest permission/type đúng, OS cho notification hiển thị và timeout diễn ra, phải chạy Android instrumentation/device tests theo API/target SDK.

## 27. iOS: XCTest cho state/receipt, không hứa scheduler đúng giờ

Tầng domain trên iOS có thể dùng chung ý nghĩa của status `SavedOffline`, `Uploading`, `WaitingAck`, `Confirmed`, `PausedByUser`, `NeedsAuth`. Hãy test rằng chỉ backend ACK hợp lệ cho **đúng operationId và account** mới đưa trạng thái sang Confirmed.

~~~swift
import Foundation

enum TransferState: Equatable {
    case savedOffline
    case uploading(bytesSent: Int64)
    case waitingAck
    case confirmed(receipt: String)
    case pausedByUser
    case needsAuth
}

struct TransferJob: Equatable {
    let ownerAccount: String
    let operationId: String
    var state: TransferState

    mutating func bytesFinished() {
        if case .uploading = state {
            state = .waitingAck
        }
    }

    mutating func serverAck(
        receipt: String,
        forOperation: String,
        forAccount: String
    ) {
        guard forOperation == operationId,
              forAccount == ownerAccount,
              !receipt.isEmpty else { return }
        state = .confirmed(receipt: receipt)
    }
}
~~~

~~~swift
import XCTest

final class TransferStateTests: XCTestCase {
    func testSendingAllBytesIsNotServerConfirmation() {
        var job = TransferJob(
            ownerAccount: "A",
            operationId: "op-73",
            state: .uploading(bytesSent: 20 * 1_048_576)
        )
        job.bytesFinished()
        XCTAssertEqual(job.state, .waitingAck)
    }

    func testWrongAccountAckCannotConfirm() {
        var job = TransferJob(
            ownerAccount: "A",
            operationId: "op-73",
            state: .waitingAck
        )
        job.serverAck(
            receipt: "BB-73",
            forOperation: "op-73",
            forAccount: "B"
        )
        XCTAssertEqual(job.state, .waitingAck)
    }

    func testRightAccountAndOperationCanConfirm() {
        var job = TransferJob(
            ownerAccount: "A",
            operationId: "op-73",
            state: .waitingAck
        )
        job.serverAck(
            receipt: "BB-73",
            forOperation: "op-73",
            forAccount: "A"
        )
        XCTAssertEqual(
            job.state,
            .confirmed(receipt: "BB-73")
        )
    }

    func testWrongOperationCannotConfirm() {
        var job = TransferJob(
            ownerAccount: "A",
            operationId: "op-73",
            state: .waitingAck
        )
        job.serverAck(
            receipt: "BB-73",
            forOperation: "op-91",
            forAccount: "A"
        )
        XCTAssertEqual(job.state, .waitingAck)
    }
}
~~~

**Giới hạn:** hàm `serverAck` mẫu chỉ kiểm tra ID/owner trong memory, **chưa xác thực chữ ký/nội dung receipt hoặc server response**; integration thật cần HTTP auth, status, receipt schema và DB transaction. Test trên không chứng minh `URLSession` background survives OS termination, `BGTaskScheduler` chạy đúng lúc hoặc Live Activity progress hiển thị. Những điều đó cần device tests có đủ availability/OS conditions.

## 28. Ma trận 40 ca kiểm thử Foreground Service, visibility và recovery

Các ca là **độc lập** trừ khi có ghi rõ timeline. Fixture Delivery: A thuộc `org-1` được phép gửi chứng từ **20 MiB** cho đơn **73**, operation `op-73`, receipt `BB-73`; B chỉ được phép đơn **91**. Notification `progress=100%` **chưa** là ACK. OS/version/target SDK cần được ghi riêng trong report.

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| BW-01 | Ghi draft Room 100 ms trong Activity | Không mở FGS |
| BW-02 | Outbox sync khi mạng quay lại lúc đêm | WorkManager/JobScheduler, không start FGS bừa |
| BW-03 | User bấm gửi file 20 MiB khi app visible | Đánh giá UIDT (API 34+) hoặc FGS eligible |
| BW-04 | App target API 34+ thiếu FGS type trong manifest | Promotion bị chặn; không tự “thử lại mãi” |
| BW-05 | Type `dataSync` nhưng thiếu `FOREGROUND_SERVICE_DATA_SYNC` | SecurityException/blocked, outbox giữ nguyên |
| BW-06 | Service start nhưng network chạy trước promote quá lâu | Test phát hiện promote trễ/time-limit error |
| BW-07 | Service promote notification hợp lệ | Có thông báo theo OS, job được phân loại Running |
| BW-08 | Android 13+ user từ chối `POST_NOTIFICATIONS` | FGS không bị cấm chỉ vì vậy; OS/task manager UI khác |
| BW-09 | Notification không có small icon/channel hợp lệ | Test phát hiện cấu hình/hiển thị lỗi |
| BW-10 | Cập nhật progress sau mỗi 64 KiB trong 20 MiB | Throttle, không spam 320 lần |
| BW-11 | Progress từ 19/20 MiB tới 20/20 MiB | WaitingAck, chưa Confirmed |
| BW-12 | Backend trả `BB-73` cho A/`op-73` | DB Confirmed, notification dừng/cập nhật |
| BW-13 | App target API 31+ tự start FGS từ background không exemption | Bị chặn, không loop restart |
| BW-14 | Camera/mic/location FGS start từ background dù có while-in-use grant | Hạn chế runtime permission vẫn có hiệu lực |
| BW-15 | Android 15 dataSync đã dùng 5h10 trong cửa sổ quota | Ngân sách minh họa còn 50 phút |
| BW-16 | Android 15 FGS dataSync đạt time limit | onTimeout dừng nhanh, outbox không mất |
| BW-17 | `shortService` kéo dài quá thời gian cho phép | Timeout/ANR risk, không dùng để upload dài |
| BW-18 | Android 15 BOOT_COMPLETED cố start dataSync FGS | Bị hạn chế, dùng recovery scheduler đúng |
| BW-19 | Android 16 WorkManager long-running worker hết job quota | Thông báo/đổi đường hợp lệ, không coi FGS miễn quota |
| BW-20 | Android 14+ UIDT user-started file transfer | Notification và eligibility theo UIDT, không cron giả |
| BW-21 | Service receives two START intents for same op | Idempotent/serialize, không upload hai bản đồng thời |
| BW-22 | Notification Cancel khi chưa có network request | PausedByUser, không xóa file |
| BW-23 | Cancel khi gửi nửa chừng | Stop attempt, giữ outbox, reconcile server nếu cần |
| BW-24 | User dừng app từ Task Manager | Không dựa vào onDestroy luôn được gọi; recovery DB |
| BW-25 | Network mất khi gửi 12/20 MiB | Retry/backoff/checkpoint, không báo server ACK |
| BW-26 | Server đã commit nhưng response ACK mất | Reconcile cùng op-73, không tạo duplicate proof |
| BW-27 | Backend trả 401 cho operation A | NeedsAuth, không dùng credential B |
| BW-28 | Backend trả 403 cho B khi gửi đơn 73 | Forbidden, không xin POST_NOTIFICATIONS để sửa |
| BW-29 | A switch B khi callback A đến muộn | UI/notification/deep link không lộ file A cho B |
| BW-30 | PendingIntent Cancel của A trong lúc B active | Guard operationId/owner, không dừng nhầm B |
| BW-31 | File staging bị xóa trước retry | NeedsFile, không upload 0 byte và không FGS loop |
| BW-32 | Android force-stop/reboot, vẫn còn outbox DB | Reconcile khi app/OS cho phép, không tự hứa auto-start |
| BW-33 | iOS URLSession file upload background, OS terminate app | Recreate session với identifier để xử lý events |
| BW-34 | iOS user force-quit app | Không hứa transfer/relaunch như OS termination |
| BW-35 | iOS background upload được tạo từ `Data` không phải file | Không kỳ vọng bền sau app exit; dùng staged file |
| BW-36 | iOS BGProcessingTask chưa được OS dispatch | UI nói Pending, không nói Running |
| BW-37 | iOS BGContinuedProcessingTask user-started trên OS hỗ trợ | Progress/Cancel/expiration theo system, vẫn có checkpoint |
| BW-38 | iOS Background Task bị tài nguyên hệ thống terminate | Không mất operationId/owner và file staged |
| BW-39 | TalkBack/VoiceOver, privacy lockscreen, notification denied | Tiêu đề/action/trạng thái rõ, không lộ PII |
| BW-40 | Android FGS và iOS background transfer hoàn tất khi user quay lại | UI đọc DB/receipt, không tin callback cũ hoặc bytesWritten |

### 28.1. Bằng chứng và phân loại test

| Test tier | Ví dụ | Bằng chứng |
| --- | --- | --- |
| Pure unit | Routing WorkPath, state/receipt idempotency | Kotlin JUnit, Swift XCTest PASS |
| Android instrumented | Manifest FGS type/permission, channel, notification UI | API/target SDK, logcat và kiểm tra notification thực |
| OS restrictions | Background start, boot/timeouts/quota | Device/API level và kết quả policy |
| WorkManager/UIDT | Enqueue, constraints, cancellation, quota | WorkInfo/JobScheduler tracing và DB state |
| Backend integration | 401/403/500, ACK lost/idempotency | Server receipt + matching account/operation |
| Privacy | Account A/B, notification lock screen/deep link | UI/repo tests, sanitized screenshots |
| iOS device | URLSession background, force quit vs OS termination, BGTask expiration | Device/OS/capability và session callbacks |
| Accessibility | Notification action, progress, alternative UI | TalkBack/VoiceOver/manual review |

**Không dùng một emulator Android 12 làm bằng chứng FGS type Android 14+, timeout Android 15 hoặc quota Android 16.** Chạy trên API phù hợp và target SDK tương ứng. Với iOS `BGContinuedProcessingTask`, phải có thiết bị/OS/SDK hỗ trợ thay vì đánh dấu NOT_APPLICABLE là PASS.

## 29. Bài thực hành: từ nút “Gửi ngay” đến notification trung thực

### 29.1. Dữ kiện chung (fixture giả định)

Ứng dụng Delivery có file chứng từ **20 MiB = 20.971.520 byte** đã stage trong app-private storage cho account **A**, tenant `org-1`, đơn **73**; file ID `file-73`. Outbox đã có operation `op-73`, backend hỗ trợ idempotency theo operation này và khi commit trả receipt `BB-73`. Account **B** chỉ có quyền đơn **91**. Các thao tác có thể xảy ra trên cùng thiết bị, nhưng **không trộn dữ liệu A/B**.

Nhu cầu:

- Nhân viên bấm **“Gửi ngay”** khi app foreground, muốn thấy progress và có Cancel. Đây là use case **cân nhắc** UIDT (Android 14+) hoặc FGS `dataSync` khi hợp lệ, không phải mặc định FGS cho mọi upload.
- Đồng bộ outbox tự động lúc mạng quay lại không do user bấm → dùng WorkManager/JobScheduler hoặc API tương đương theo OS, không tự tạo FGS nền.
- Android app target SDK **34 hoặc cao hơn**, test thêm đặc tính Android 12–16 theo support matrix.
- Android 15 target API 35+ có `dataSync` budget timeouts được nêu trong bài; job có thể bị OS/user dừng sớm.
- iOS dùng `URLSessionConfiguration.background` cho file upload; nếu có tác vụ xử lý file nặng do user bấm, cân nhắc `BGContinuedProcessingTask` trên OS hỗ trợ.
- **Tổng byte truyền 100% không có nghĩa backend ACK.** UI “Đã gửi” chỉ sau receipt `BB-73` được lưu bền vững.
- Progress notification cần hiển thị đúng trạng thái, không chứa token/địa chỉ khách; Cancel giữ file và outbox để resume/reconcile.
- Khi A switch sang B, mọi callback của A có thể hoàn tất vào DB A nếu policy cho phép nhưng không hiển thị dữ liệu của A trên UI B.

### 29.2. Các nhánh độc lập

- **P1 — User foreground:** A bấm “Gửi ngay” trên Android 14; UIDT có thể phù hợp, FGS `dataSync` nếu đủ điều kiện. So sánh hai hướng.
- **P2 — Sync nền tự động:** Không có user action đang visible; WorkManager job được OS gọi. Không dùng FGS start tùy tiện từ background.
- **P3 — FGS type thiếu:** App target Android 14, Service thiếu permission/type; OS chặn promotion.
- **P4 — Notification denied:** Android 13+ user từ chối `POST_NOTIFICATIONS`; FGS vẫn phải có notification nhưng hiển thị theo quy tắc OS.
- **P5 — Progress:** Upload báo 8 MiB/20 MiB, sau đó 20/20 MiB nhưng chưa có receipt.
- **P6 — ACK lost:** Backend đã tạo receipt `BB-73`, response về client mất; retry phải dùng cùng `op-73`.
- **P7 — User Cancel:** Khi đang gửi 12 MiB/20 MiB, user nhấn “Dừng gửi”; client giữ file và xác định outcome server.
- **P8 — Time quota:** Android 15 target API35+ đã chạy dataSync 5 giờ 10 phút trong budget; thêm job dự tính 90 phút.
- **P9 — Force stop/OS stop:** User dừng app từ Task Manager khi service đang Running; app restart đọc DB và reconcile.
- **P10 — Switch A/B:** Callback transfer A đến sau khi B active; không leak PII, không dùng token B.
- **P11 — iOS:** Background file upload đang chạy rồi app bị OS terminate; delegate/session ID phải được khôi phục.
- **P12 — iOS force-quit:** User tự force quit; không hứa URLSession transfer tự resume/relaunch theo quy tắc OS termination.
- **P13 — Processing:** User bắt đầu encode video dài rồi chuyển nền trên iOS hỗ trợ BGContinued; cần progress/cancel/checkpoint.
- **P14 — WorkManager quota Android 16:** Long-running Worker FGS vẫn tiêu hao job quota; cần đánh giá UIDT/job policy.
- **P15 — Backend 403:** B cố gửi chứng từ cho đơn 73, server từ chối; không liên quan notification permission.

**Các nhánh độc lập**, không được tự cộng 8 MiB + 12 MiB như hai phần đã gửi của cùng một transfer nếu đề không xác nhận. Các mốc 20 MiB, 5h10, 90 phút và receipt là dữ liệu minh họa.

### 29.3. Nhiệm vụ người học

1. Viết bảng lựa chọn API cho: ghi draft, sync nền tự động, upload user-started, media playback, export video, quay camera và iOS file upload.
2. Vẽ flow `Ready → Running → WaitingAck → Confirmed`, thêm PausedByUser/PausedByOS/NeedsAuth.
3. Khai báo Android manifest `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_DATA_SYNC` và `android:foregroundServiceType="dataSync"`; giải thích `POST_NOTIFICATIONS`.
4. Triển khai launch FGS từ user action đủ điều kiện; **promote** bằng ServiceCompat trước khi làm I/O dài.
5. Thiết kế notification channel/progress, throttling và action Cancel gắn đúng operationId.
6. Giải thích khi nào FGS bị chặn bởi background start, type permission và while-in-use permissions.
7. Tính phần trăm upload của P5: **8/20 MiB** và mô tả state khi 20/20 MiB nhưng chưa có ACK.
8. Tính số cập nhật nếu đẩy notification sau mỗi **64 KiB** cho 20 MiB; đề xuất cách throttle.
9. Giải thích budget Android 15 của P8: còn bao lâu trước mức 6 giờ? Job 90 phút có chắc hoàn thành không?
10. So sánh WorkManager long-running worker với UIDT trên Android 14/16 và FGS trực tiếp.
11. Thiết kế nghiệp vụ Cancel ở P7: lúc nào là PausedByUser, lúc nào cần reconcile server?
12. Viết test giả HTTP ack-lost cho cùng `op-73` để không tạo duplicate.
13. Với P10, mô tả immutable owner guard, DB scope và điều hướng notification an toàn.
14. Viết Swift background URLSession file-based transfer, nêu session identifier, delegate, task mapping và AppDelegate relaunch.
15. Phân biệt iOS `BGAppRefreshTask`, `BGProcessingTask`, `BGContinuedProcessingTask` và `URLSession`.
16. Viết Kotlin JUnit `WorkSelectionPolicyTest` và Swift XCTest `TransferStateTests` với ít nhất một nhánh lỗi.
17. Chọn **ít nhất 20 ca BW-01…BW-40** để lập test plan, ghi OS/target SDK, expected, evidence, PASS/FAIL/BLOCKED rõ.
18. Đề xuất checklist privacy/accessibility cho notification khi B active.

### 29.4. Hướng tự đối chiếu

| Tình huống | Kết quả đúng |
| --- | --- |
| P1 | Cân nhắc UIDT Android 14+ cho user-started transfer; FGS `dataSync` khi đủ điều kiện |
| P2 | WorkManager/JobScheduler, không start FGS tùy tiện lúc nền |
| P3 | Promotion bị OS chặn nếu type/permission thiếu, outbox không mất |
| P4 | Denied `POST_NOTIFICATIONS` không tự cấm start FGS; vẫn phải có foreground notification |
| P5 | 8/20 = **40%**; 20/20 = **100% bytes nhưng WaitingAck**, không Confirmed |
| 20 MiB/64 KiB | `20×1.048.576/65.536 = 320` chunk; không cập nhật notification 320 lần |
| P6 | Reconcile cùng `op-73`, chỉ receipt hợp lệ `BB-73` mới Confirmed |
| P7 | Cancel I/O/record PausedByUser; server có thể đã commit → reconcile |
| P8 | Budget minh họa còn **50 phút**, không bảo đảm job 90 phút chạy hết |
| P9 | OS/user stop có thể không gọi cleanup; phục hồi bằng DB/outbox |
| P10 | B không nhìn thấy ảnh/progress nhạy của A, không dùng token B |
| P11 | iOS background URLSession recreate đúng identifier, process events |
| P12 | Force-quit khác OS termination; không hứa auto relaunch |
| P13 | BGContinuedProcessingTask trên OS hỗ trợ, Live Activity progress + cancel, OS vẫn có thể stop |
| P14 | Android 16 long-running Worker có thể hết quota; UIDT đáng xem xét |
| P15 | Backend 403 là lỗi authorization, không phải notification permission |

**Tiêu chí đạt:** người học không dùng foreground service để né các hạn chế nền, hiểu yêu cầu notification/type/permission và chọn đúng API theo user intent; tiến độ được trình bày trung thực, dữ liệu được giữ bền vững qua stop/timeout và account A/B không bị trộn.

## 30. Sai lầm, checklist và nguồn tham khảo chính thức

### 30.1. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Cứ là background thì dùng FGS” | Quyền rộng, hao pin, bị OS/policy chặn | Quyết định theo user-noticeable work |
| FGS để ping server mỗi 15 phút | Background-start restrictions, sai mục đích | WorkManager/push/scheduler thích hợp |
| Gọi `startForegroundService` từ WorkManager vào ban đêm | Có thể bị chặn Android 12+ | Dùng API scheduler có điều kiện |
| Làm HTTP trước `startForeground` | Promotion trễ, lỗi service | Tạo notification/promote sớm |
| Quên notification channel Android 8+ | Thông báo không đúng/sai API | Tạo channel trước promotion |
| Thiếu type/permission target Android 14+ | SecurityException/type exception | Manifest + prerequisites đúng type |
| Dùng `specialUse` để tránh quota | Sai chính sách FGS | Type thật hoặc API khác |
| Xin POST_NOTIFICATIONS mới cho chạy FGS | Hiểu sai Android 13 | FGS không phụ thuộc grant đó |
| Denied POST_NOTIFICATIONS thì bỏ notification FGS | Vi phạm requirement | Vẫn tạo notification; UX trong app |
| Quên while-in-use restriction camera/mic/location | SecurityException/background failure | Kiểm tra launch state/permission |
| Coi 6 giờ Android 15 là SLA | Có thể bị stop sớm | Durable outbox + timeout handler |
| Bỏ qua `onTimeout`/không stop nhanh | Crash/ANR/remote exception | Stop nhanh/checkpoint trước |
| Dùng `shortService` cho upload 20 phút | Timeout 3 phút/ANR risk | UIDT/WorkManager/FGS thích hợp |
| Android 16 WorkManager foreground miễn quota | Job quota exhaustion | Đọc JobScheduler/UIDT changes |
| On boot luôn start dataSync FGS | Android 15+ hạn chế | Recovery scheduling đúng OS |
| Spam notification theo từng 64 KiB | Hao pin và UX kém | Throttle progress |
| 100% upload nghĩa server Confirmed | Báo “Đã gửi” giả | WaitingAck + backend receipt |
| Cancel request nghĩa server đã hủy | Duplicate/logic sai khi ACK mất | Reconcile với operationId |
| Xóa file khi FGS bị user Stop | Mất chứng từ chưa ACK | Keep file/outbox theo retention |
| Service lưu token/file chỉ trong RAM | Process death mất dữ liệu | DB+Keychain/Keystore/file staging |
| Worker A đọc token của B | Lộ dữ liệu/sai quyền | Immutable owner + credential binding |
| Notification A có PII trên lock screen | Leak khi đổi account | Nội dung tối thiểu + guarded navigation |
| Chỉ test một Android 12 emulator | Không thấy type/timeout/quota mới | Android 14/15/16 device matrix |
| Gọi iOS Live Activity là background executor | Có progress UI nhưng không đủ quyền chạy | URLSession/BGTask/capability đúng |
| Coi iOS không có Continuous Background Task | Bỏ qua API mới trên OS hỗ trợ | Đánh giá `BGContinuedProcessingTask` |
| Dùng `URLSession.uploadTask(from: Data)` cho upload nền bền vững | Không có file source để OS tiếp tục sau exit | File-based background upload |
| User force-quit iOS giống OS kill | Hứa sai về auto resume | Test và mô tả riêng |
| `BGTaskScheduler.submit` là đã chạy xong | Không có proof | State pending/running/receipt khác |
| Lặp start service khi OS từ chối | Hao pin/vi phạm restrictions | Lưu Pending, chọn scheduler hợp lệ |

### 30.2. Checklist release

- [ ] Có tài liệu xác định **tại sao công việc cần người dùng nhận biết và ưu tiên ngay**.
- [ ] Đã so sánh in-process, WorkManager, UIDT, FGS và API specialized; không mặc định FGS.
- [ ] Manifest khai `FOREGROUND_SERVICE`, type-specific permission và `foregroundServiceType` đúng target API.
- [ ] Đã kiểm tra runtime prerequisites và while-in-use permissions với camera/microphone/location khi có.
- [ ] Từ Android 12+ xử lý background start restrictions, không giả exemption luôn đúng.
- [ ] Service promote nhanh bằng notification hợp lệ trước việc I/O dài.
- [ ] Channel Android 8+ và notification priority/icon/progress/actions được kiểm tra.
- [ ] Android 13+ `POST_NOTIFICATIONS` denied không bị hiểu sai là FGS forbidden hoặc notification optional.
- [ ] Android 15+ `dataSync`/`mediaProcessing` time limit và `onTimeout` có recovery.
- [ ] Không sử dụng `shortService` để kéo dài mọi tác vụ nền.
- [ ] Android 15+ `BOOT_COMPLETED` type restrictions được xét khi thiết kế recovery.
- [ ] Android 16 JobScheduler quota được xét với long-running WorkManager foreground workers.
- [ ] UIDT Android 14+ được đánh giá cho dữ liệu dài user-started, có UI/notification phù hợp.
- [ ] Notification progress từ bytes và phase thật, không nhầm với server ACK.
- [ ] Có Cancel/Retry với semantics rõ, không xóa dữ liệu chưa ACK khi user Stop.
- [ ] OperationId/file/owner được lưu DB trước khi executor bắt đầu; retries idempotent.
- [ ] Account A/B có namespace và credential đúng owner; deeplink notification reauth khi cần.
- [ ] Không đưa token, PII, địa chỉ/ảnh vào notification, logs, WorkManager input hoặc Intent.
- [ ] Có phân loại lỗi 401/403/5xx/offline/timeout/quota/cancel khác nhau.
- [ ] iOS dùng background URLSession cho file upload, không cố mô phỏng Android FGS.
- [ ] iOS BGTaskScheduler/BGContinuedProcessingTask availability, user intent, progress, expiry được test.
- [ ] iOS force-quit và OS termination được thử riêng.
- [ ] Có fake/real-device tests Android 12–16 và iOS thiết bị hỗ trợ, không chỉ emulator.
- [ ] TalkBack/VoiceOver, privacy trên lock screen, Reduce Motion và các nút fallback được kiểm tra.
- [ ] Không tuyên bố hoàn thành nghiệp vụ nếu chưa có server receipt lưu bền vững.

### 30.3. Nguồn chính thức cần đối chiếu theo SDK

- Android — [Foreground services overview](https://developer.android.com/develop/background-work/services/fgs): định nghĩa công việc user-noticeable và yêu cầu notification.
- Android — [Launch foreground services](https://developer.android.com/develop/background-work/services/fgs/launch): hai bước start/promote và điều kiện Android 12+/14+.
- Android — [FGS service types](https://developer.android.com/develop/background-work/services/fgs/service-types): type, manifest, type-specific permissions và prerequisites.
- Android — [Restrictions on background starts](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start): `ForegroundServiceStartNotAllowedException` và while-in-use conditions.
- Android — [FGS timeouts](https://developer.android.com/develop/background-work/services/fgs/timeout): `dataSync`/`mediaProcessing` 6 giờ, `onTimeout`, testing.
- Android — [Android 14 FGS types required](https://developer.android.com/about/versions/14/changes/fgs-types-required): khai báo type/permission từ target 34.
- Android — [Changes to foreground services](https://developer.android.com/develop/background-work/services/fgs/changes): thay đổi Android 15/16 và trường hợp hạn chế.
- Android — [Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission): `POST_NOTIFICATIONS` và FGS visibility.
- Android — [WorkManager long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running): `setForeground`, notification, Android 16 job quotas.
- Android — [User-initiated data transfer](https://developer.android.com/develop/background-work/background-tasks/uidt): UIDT JobScheduler Android 14+, requirements/notification.
- Android — [ForegroundServiceStartNotAllowedException](https://developer.android.com/reference/android/app/ForegroundServiceStartNotAllowedException): lỗi không được start FGS.
- Android — [ServiceCompat](https://developer.android.com/reference/androidx/core/app/ServiceCompat): type-aware foreground promotion và stop.
- Apple — [Background Tasks](https://developer.apple.com/documentation/backgroundtasks): BGTaskScheduler, BGAppRefresh, BGProcessing và BGContinuedProcessing.
- Apple — [BGContinuedProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgcontinuedprocessingtask): user-visible progress/Live Activity, cancellation và OS termination.
- Apple — [Performing long-running tasks on iOS and iPadOS](https://developer.apple.com/documentation/backgroundtasks/performing-long-running-tasks-on-ios-and-ipados): API mới cho công việc user-started có thể tiếp tục khi xuống nền.
- Apple — [BackgroundTasks updates](https://developer.apple.com/documentation/updates/backgroundtasks): mốc Continuous Background Tasks được giới thiệu tháng 6/2025.
- Apple — [Background URLSession configuration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29): HTTP(S) transfer do hệ thống quản lý.
- Apple — [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background): delegate, file uploads, session ID và giới hạn khi process bị kết thúc/force-quit.
- Apple — [BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler): scheduling/handlers và quản lý task.
- Apple — [beginBackgroundTask](https://developer.apple.com/documentation/uikit/uiapplication/beginbackgroundtask%28expirationhandler%3A%29): thời gian nền hữu hạn cho việc vừa chuyển background.

**Kết luận:** Foreground service **không phải tên gọi chung của mọi tác vụ nền**. Trên Android, chỉ dùng FGS khi công việc đúng loại, có giá trị người dùng nhận biết, đủ điều kiện khởi chạy, có notification và đáp ứng type/permission/timeouts/quota theo API/target SDK; những công việc có thể trì hoãn nên dùng scheduler, còn chuyển file dài do user khởi xướng có thể phù hợp UIDT. Trên iOS, chọn background URLSession, BGTaskScheduler hoặc Continuous Background Tasks theo chức năng/availability, **không sao chép mô hình Android**. Trong mọi trường hợp, khả năng nhìn thấy tiến độ không thay thế **DB/outbox bền vững, account isolation, Cancel đúng nghĩa và receipt server**.

