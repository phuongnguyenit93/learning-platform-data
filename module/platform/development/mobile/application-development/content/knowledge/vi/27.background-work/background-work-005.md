# Lựa chọn BackgroundTasks và cơ chế nền phù hợp trên iOS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích đúng các trạng thái foreground, inactive, background, suspended và terminated của ứng dụng iOS.
2. Phân biệt **cần tiếp tục vài giây để kết thúc việc đang làm**, **cần hệ thống đánh thức về sau**, **cần upload/download dài**, **cần nhận sự kiện chuyên biệt** và **tác vụ dài do người dùng chủ động khởi tạo**.
3. Chọn đúng giữa BGAppRefreshTask, BGProcessingTask, BGContinuedProcessingTask khi phiên bản hỗ trợ, UIKit beginBackgroundTask, background URLSession, background remote notification và background modes theo capability.
4. Cấu hình BGTaskSchedulerPermittedIdentifiers, UIBackgroundModes, registration và submission theo tài liệu Apple.
5. Thiết kế tác vụ **giới hạn**, có expiration/cancellation, completion, retry, checkpoint và idempotency; không giả định chạy chính xác giờ.
6. Viết ví dụ Swift cho đăng ký và submit app refresh/processing, tách tác vụ nền khỏi SwiftUI View.
7. Phân biệt iOS BGTaskScheduler với Android WorkManager/foreground service mà không áp một mô hình trực tiếp lên cả hai nền tảng.
8. Bảo đảm dữ liệu nền của FieldReports không bị mất, gửi trùng hoặc gửi bằng phiên tài khoản khác sau logout.
9. Xử lý force quit, Low Power Mode, Background App Refresh bị hạn chế, mất mạng, thiết bị khóa và file/credential unavailable.
10. Xây dựng test plan, fault injection, quan trắc và tiêu chí nghiệm thu cho cơ chế nền trên thiết bị thật.

**Phạm vi học tập:** Chương **Tác vụ nền**, mô-đun **MOBILE_APPLICATION_DEVELOPMENT** về thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Không có SPECIAL_NOTE bổ sung. Nội dung tập trung vào **iOS/iPadOS**, Android được nhắc đến chỉ để so sánh kiến trúc.

**Tình huống xuyên suốt — FieldReports:** Nhân viên An tạo biên bản R-104 cho tài khoản A, tenant X. Ảnh hiện trường và thay đổi biểu mẫu được lưu offline; ứng dụng muốn gửi chúng khi có mạng, tải danh mục dự án cập nhật, tạo thumbnail lớn và đôi khi kết xuất video người dùng chủ động yêu cầu. Người dùng có thể rời app, khóa máy, force quit hoặc đổi tài khoản. Mọi lịch chạy, lượng dữ liệu và mã ID trong ví dụ là giả định, không phải cam kết của iOS.

**Nguyên tắc trung tâm:** **Tác vụ được đăng ký và submit thành công không đồng nghĩa sẽ được chạy ngay hoặc chắc chắn được chạy.** Tính đúng đắn phải dựa vào local durable state, checkpoint, API contract và khả năng khôi phục khi user mở ứng dụng trở lại.

## 1. Vì sao không thể đặt một Timer chạy mãi khi app vào nền?

Giả sử nhân viên An vừa nhập xong 10 ảnh, bấm Home và khóa iPhone. Lập trình viên tạo một Swift Task với vòng lặp:

~~~swift
while true {
    await uploadAllPendingReports()
    try? await Task.sleep(for: .seconds(30))
}
~~~

Vòng lặp này **không phải một background execution mechanism của iOS**. Khi app rời foreground, hệ thống có thể suspend process; các Swift Tasks và Timer không tiếp tục chạy một cách bảo đảm. Nếu app bị kill, đối tượng Task trong RAM biến mất.

Những hậu quả thường gặp:

- Upload dừng giữa chừng; UI từng báo đã gửi nhưng server chưa nhận.
- Lịch kiểm tra cứ 30 giây không thực hiện khi app bị suspend.
- Sản phẩm tiêu hao pin vì cố giữ app chạy thay vì dùng cơ chế hệ thống.
- App xin background mode không liên quan chỉ để né suspension.
- User tắt quyền hoặc force quit nhưng app vẫn hiển thị lịch hẹn “chắc chắn 09:00”.

**Kết luận:** Chọn cơ chế nền dựa trên **đặc tính công việc và điều kiện OS cho phép**, không dựa trên thời điểm Timer được tạo.

## 2. Hiểu vòng đời iOS trước khi chọn API

| Trạng thái/biến cố | Ý nghĩa đối với công việc |
| --- | --- |
| Foreground active | UI đang hoạt động; có thể chủ động chạy logic trong giới hạn tài nguyên |
| Inactive | Chuyển trạng thái/tạm gián đoạn; không giả định còn tương tác |
| Background running | App có thể còn một khoảng thời gian chạy ngắn hoặc nhận execution mode đặc thù |
| Suspended | Process giữ trong bộ nhớ nhưng **không được cấp CPU thực thi app code** |
| System terminated | Process không còn; một số cơ chế hệ thống có thể giữ tác vụ và khởi chạy lại theo điều kiện |
| User force quit | Thường ngăn tự khởi chạy lại nền theo nhiều cơ chế; phải kiểm tra ngoại lệ platform, không hứa tự phục hồi |
| Device reboot | Process và state RAM mất; chỉ dữ liệu đã persist còn |
| Protected data unavailable | Khi khóa máy, file/Keychain items có thể chưa truy cập được tùy protection class |

**Phân biệt:** Scene lifecycle của SwiftUI hoặc UIScene không phải toàn bộ application lifecycle. Một app nhiều cửa sổ có thể có scene inactive nhưng app còn chạy vì scene khác. Background coordinator phải có owner cấp ứng dụng, không bị hủy cùng một View.

### 2.1. Background execution không là quyền thường trực

Apple cấp cho app các **cửa sổ chạy hoặc cơ chế hệ thống** theo use case. Hệ thống quyết định thời điểm và thời lượng dựa vào điều kiện thiết bị, hành vi người dùng, năng lượng, network, policy và loại công việc.

### 2.2. “Không chạy khi app đóng” cần phân loại

“Đóng app” có thể nghĩa là:

1. Người dùng rời màn hình nhưng process vẫn foreground ở scene khác;
2. App bị suspend;
3. OS kill process để lấy RAM;
4. User vuốt app khỏi app switcher (force quit);
5. Thiết bị khởi động lại.

Các trường hợp này **không có cùng contract** về background relaunch và URLSession continuation.

## 3. Phân loại công việc trước khi chọn API

Hãy đi từ câu hỏi **người dùng đang cần kết quả gì**:

| Công việc | Yêu cầu thời gian | Cơ chế nên cân nhắc |
| --- | --- | --- |
| Lưu bản nháp đang viết khi user vừa chuyển app | Nhanh, cần hoàn tất phần nhỏ đã bắt đầu | Local transaction + UIKit beginBackgroundTask nếu thật sự cần chút thời gian |
| Làm mới danh mục dự án | Có thể trì hoãn, ngắn | BGAppRefreshTask |
| Dọn/stage nhiều ảnh, indexing, maintenance | Có thể trì hoãn, dài hơn | BGProcessingTask |
| Upload video/file lớn từ file bền vững | Network transfer có thể kéo dài | Background URLSession uploadTask(fromFile:) |
| Tải gói dữ liệu lớn | Có thể kéo dài khi app suspend | Background URLSession download task |
| Chạy export do user bấm nút rồi rời app | Bắt đầu ở foreground, còn phải xử lý | BGContinuedProcessingTask (OS hỗ trợ, điều kiện phù hợp) |
| Backend báo dữ liệu đã thay đổi | Không định kỳ, chỉ là tín hiệu | Background remote notification (không bảo đảm) + fetch/reconciliation |
| Phát podcast/nhạc thực sự | Audio playback hợp lệ | Audio background mode với AVAudioSession theo use case |
| Dẫn đường/tracking vị trí có mục đích | Location events hợp lệ | Core Location + background location policy/authorization |
| Thiết bị BLE đo liên tục có nhu cầu rõ | Bluetooth events | CoreBluetooth bluetooth-central mode/restoration khi phù hợp |
| VoIP call thật | Call-oriented framework/push đúng quyền | CallKit/PushKit theo yêu cầu và chính sách hiện hành |
| Cần cron chạy chính xác mỗi phút | Hard real-time | **Không có API iOS phổ thông bảo đảm**, chuyển yêu cầu sang server hoặc UX khác |

**Không dùng một cơ chế cho mọi việc.** BackgroundTasks không làm thay nhiệm vụ của transfer daemon; URLSession không chạy mô hình Core ML trên GPU; silent push không là cron đáng tin cậy.

## 4. Cây quyết định chọn cơ chế nền

~~~mermaid
flowchart TD
    Q["Công việc nào cần làm khi app không foreground?"] --> LIVE{"Đang làm, chỉ cần thêm ít thời gian để hoàn tất?"}
    LIVE -- "Có" --> SHORT["beginBackgroundTask với expiration + end"]
    LIVE -- "Không" --> TRANSFER{"HTTP(S) file upload/download lâu?"}
    TRANSFER -- "Có" --> SESSION["Background URLSession"]
    TRANSFER -- "Không" --> LONG{"User vừa bấm chạy job dài trong foreground?"}
    LONG -- "Có và OS hỗ trợ" --> CONT["BGContinuedProcessingTask, progress + cancel"]
    LONG -- "Không" --> SPECIAL{"Audio, location, BLE hoặc special event thật?"}
    SPECIAL -- "Có" --> MODE["Framework-specific background mode"]
    SPECIAL -- "Không" --> PUSH{"Server có sự kiện để báo?"}
    PUSH -- "Có" --> SILENT["Background notification, không bảo đảm"]
    PUSH -- "Không" --> DEFER{"Công việc có thể hoãn?"}
    DEFER -- "Ngắn" --> REF["BGAppRefreshTask"]
    DEFER -- "Dài / maintenance" --> PROC["BGProcessingTask"]
    DEFER -- "Không" --> REDESIGN["Thiết kế lại contract hoặc đưa server xử lý"]
~~~

**Lưu ý:** Đây là cây quyết định giáo dục; một tính năng có thể **kết hợp** nhiều cơ chế, ví dụ BGProcessingTask chuẩn bị file nhỏ cho upload, sau đó background URLSession phụ trách network transfer. Không cần chạy song song hai cơ chế cho cùng một tác vụ chỉ để tăng xác suất được CPU.

## 5. BGTaskScheduler là bộ lập lịch được OS điều phối

Framework **BackgroundTasks** cung cấp BGTaskScheduler để đăng ký handlers và gửi task requests. Hệ thống chọn thời điểm thực thi dựa trên điều kiện thiết bị, budget và ưu tiên nội bộ.

**Ba thao tác tách biệt:**

1. **Register** một launch handler cho task identifier, thực hiện từ giai đoạn khởi tạo app theo yêu cầu của framework.
2. **Submit** một task request khi có nhu cầu làm việc trong tương lai.
3. **Handle** khi OS thực sự giao task, thiết lập expiration handler và báo completion.

~~~mermaid
sequenceDiagram
    participant APP as App launch
    participant SCH as BGTaskScheduler
    participant OS as iOS scheduler
    participant DB as Durable job store
    APP->>SCH: register(identifier, handler)
    APP->>DB: Persist desired work
    APP->>SCH: submit(task request)
    SCH-->>APP: Submission accepted or error
    Note over OS: Có thể trì hoãn hoặc không giao ngay
    OS->>APP: Launch handler(BGTask)
    APP->>DB: Claim bounded batch
    DB-->>APP: Work items + owner/versions
    APP->>DB: Process + checkpoint
    APP->>SCH: setTaskCompleted(success:)
    Note over APP: Khi còn pending, schedule lại
~~~

**Submit accepted** chỉ có nghĩa request hợp lệ và được hệ thống nhận để xem xét. Không phải promise “chạy đúng 08:00”.

## 6. BGAppRefreshTask: làm mới ngắn, có thể trì hoãn

**BGAppRefreshTaskRequest** dành cho các đợt refresh nhỏ, ví dụ:

- Tải danh mục dự án thay đổi từ server.
- Kiểm tra xem có cấu hình mới không.
- Làm mới ít dữ liệu cache cần cho màn hình chính.
- Tiến hành một batch nhỏ của outbox nếu không phải transfer dài và điều kiện phù hợp.
- Chuẩn bị một chút nội dung để app mở lên nhanh hơn.

**Không phù hợp cho:**

- Upload video nhiều GB với yêu cầu chạy cho đến xong;
- Decode/transcode toàn bộ thư viện ảnh;
- Chạy polling liên tục mỗi 30 giây;
- Định kỳ chính xác theo phút;
- Thay background location/audio/BLE frameworks.

### 6.1. earliestBeginDate không phải lịch hẹn

Khi đặt earliestBeginDate, bạn chỉ yêu cầu task **không bắt đầu trước** mốc đó. OS có thể chọn thời điểm muộn hơn rất nhiều hoặc không giao task trong hoàn cảnh thử nghiệm. Đây là contract quan trọng nhất của BGTaskScheduler.

### 6.2. Cách đánh giá “refresh thành công”

Không nên tính thành công bằng số lần handler được gọi. Hãy tính:

- Cache metadata đã cập nhật;
- ETag/version mới đã persist;
- Tất cả dữ liệu parse hợp lệ;
- Quyền server được kiểm tra;
- Đã checkpoint tại local store;
- Tác vụ hoàn tất trong budget hệ thống.

Một refresh không có dữ liệu thay đổi vẫn có thể **hoàn tất thành công** nếu đó là kết quả đúng.

## 7. BGProcessingTask: xử lý lâu hơn, được trì hoãn

**BGProcessingTaskRequest** dành cho tác vụ có thể chạy trong khoảng dài hơn các refresh ngắn, ví dụ:

- Tạo lại index tìm kiếm offline.
- Dọn thumbnails orphan theo journal.
- Chuẩn bị/compress batch attachments vừa phải.
- Phân tích ảnh đã lưu để tạo derived metadata theo quyền đã cấp.
- Migrate một phần dữ liệu local theo checkpoint.
- Xử lý công việc không yêu cầu người dùng chờ trực tiếp.

Tùy trường hợp có thể đặt:

- **requiresNetworkConnectivity:** yêu cầu network;
- **requiresExternalPower:** yêu cầu thiết bị đang kết nối nguồn điện;
- **earliestBeginDate:** thời điểm sớm nhất được phép giao.

Những yêu cầu này giúp **giới hạn điều kiện giao task**, không bảo đảm app sẽ được chạy ngay khi điện thoại vào Wi-Fi/sạc.

### 7.1. Processing không là dịch vụ sống mãi

BGProcessingTask có execution budget và expiration. Nếu xử lý 1.000 attachments, hãy chia thành batches, lưu checkpoint, và tiếp tục ở lần chạy khác. Không đặt một vòng vô hạn chỉ vì tên API là “Processing”.

### 7.2. Có nên requiresExternalPower = true?

Chọn khi workload nặng/không khẩn cấp và sản phẩm chấp nhận chờ sạc, ví dụ re-index toàn bộ album. Không bật một cách mù cho sync báo cáo nhỏ nếu điều đó khiến user hiểu nhầm dữ liệu sẽ cập nhật sớm.

## 8. BGContinuedProcessingTask: job dài do người dùng chủ động bắt đầu

Theo tài liệu Apple hiện hành cho iOS/iPadOS mới, **BGContinuedProcessingTask** được thiết kế cho công việc **bắt đầu khi app foreground do tương tác người dùng**, sau đó có thể tiếp tục khi người dùng rời app.

Ví dụ:

- Người dùng bấm “Xuất video minh chứng”, cần xử lý vài phút.
- Người dùng chủ động khởi chạy quy trình ảnh/văn bản nặng.
- Một job Core ML/ảnh có tiến độ rõ ràng, có thể hủy.

**Không dùng** như cách lên lịch cron âm thầm khi app vốn không ở foreground, hoặc để mở một background server vĩnh viễn.

### 8.1. Khả năng và giới hạn

- Có **title/subtitle/progress** được hệ thống hiển thị qua Live Activity cho người dùng.
- Người dùng có thể hủy từ UI tiến độ.
- OS có thể **queue** request nếu chưa có khả năng chạy ngay hoặc từ chối nếu đặt strategy tương ứng.
- System có thể kết thúc task do resource pressure; phải lưu checkpoint và hỗ trợ resume.
- Với công việc dùng GPU nền, cần kiểm tra supportedResources, entitlement/capability **Background GPU Access** khi API yêu cầu và chỉ sử dụng trên thiết bị hỗ trợ.
- Mỗi task request có quy tắc identifier/progress; không coi task hiện diện là đã bắt đầu hoặc hoàn tất.
- **Chỉ dùng sau khi kiểm tra availability của iOS SDK/deployment target**. Với thiết bị cũ, có đường fallback: foreground export với checkpoint, BGProcessing khi phù hợp, hoặc background URLSession nếu bản chất là transfer.

### 8.2. Khi nào không dùng cho upload video?

Nếu chỉ cần chuyển **file video đã tạo xong** lên server, background URLSession thường thích hợp hơn vì transfer do process hệ thống quản lý. BGContinuedProcessingTask phù hợp hơn cho **bước render/encode** đang thực sự cần CPU/GPU trước khi file được tạo.

## 9. UIKit beginBackgroundTask: hoàn tất phần việc sắp xong

**UIApplication.beginBackgroundTask(withName:expirationHandler:)** cho phép app xin thêm một khoảng thời gian **hữu hạn** để hoàn tất việc quan trọng đã bắt đầu khi app rời foreground.

Dùng khi:

- Local file write/transaction đang ở bước cần đảm bảo nhất quán;
- Một tác vụ nhỏ đang sắp hoàn tất;
- App cần flush một phần state trong thời gian còn khả dụng.

**Không dùng** để chạy timer mọi phút, giữ socket mãi, duy trì audio giả hoặc thay BGProcessingTask.

### 9.1. Contract quan trọng

- Gọi sớm khi task bắt đầu, không đợi gần lúc app bị suspend mới xin.
- Giữ token UIBackgroundTaskIdentifier.
- **Mỗi lần begin phải có endBackgroundTask tương ứng**.
- Expiration handler phải cancel/cleanup công việc và kết thúc background assertion.
- Cần xử lý identifier invalid khi OS không thể cấp quyền.
- Thời gian còn lại hữu hạn và có thể bị cắt sớm; không hardcode “chắc chắn 3 phút”.

Nếu quên endBackgroundTask, OS có thể kill app vì giữ background assertion quá thời gian. Dùng một owner cấp ứng dụng quản lý token và trạng thái hoàn tất đúng một lần.

## 10. Background URLSession: upload/download khi app suspend

Với file video hoặc ảnh lớn, **URLSessionConfiguration.background(withIdentifier:)** tạo session mà hệ thống có thể thực hiện HTTP(S) transfer ở một process riêng.

**Đúng use case:** FieldReports có file 200 MB đã lưu bền vững; ứng dụng muốn upload và nhận callback completion ngay cả khi app bị suspend. Background URLSession phù hợp hơn một vòng upload thông thường đặt trong Swift Task của View.

### 10.1. Những điều phải nhớ

- Identifier của background session **ổn định và duy nhất trong phạm vi app**, tái sử dụng khi process relaunched.
- Background transfers cần delegate để nhận events theo contract.
- **Background upload nên dùng uploadTask(with:fromFile:)**; upload từ Data hoặc InputStream có thể không tiếp tục sau khi app rời process.
- HTTP(S) transfer được OS quản lý; custom URLProtocol không được bảo đảm như session thường.
- File nguồn phải còn đến khi hệ thống nhận/copy dữ liệu theo hợp đồng; không xóa ngay sau khi enqueue.
- OS quyết định network scheduling; isDiscretionary và network/power conditions ảnh hưởng.
- Khi app bị OS terminate rồi relaunch, tái tạo session **cùng identifier** để nhận tiếp events.
- Nếu **người dùng force quit**, Apple nêu background transfers bị hủy và app không được tự relaunch như trường hợp OS terminate thông thường.
- Upload bytes xong **không** đồng nghĩa backend đã finalize record hay đã kiểm tra quyền.

### 10.2. Không nhầm URLSession.shared với background session

Một URLSession thông thường dùng async/await không tự biến thành hệ thống chuyển file lâu dài khi app bị suspend. Sử dụng background configuration khi chức năng thật sự cần transfer tiếp tục ngoài vòng đời process.

## 11. Background remote notification: tín hiệu, không phải lịch chắc chắn

Khi backend có cập nhật mới, có thể gửi **background notification/silent push** với cấu hình APNs phù hợp, ví dụ payload aps chỉ chứa content-available.

~~~json
{
  "aps": {
    "content-available": 1
  },
  "reason": "report-index-changed"
}
~~~

Thông điệp này không chứa ảnh/tokens/report secrets. Theo tài liệu Apple, background notifications bị coi là **low priority**; delivery có thể bị hoãn, gộp hoặc throttle và **không được bảo đảm**.

Phải cấu hình remote-notification background mode khi thực sự dùng và APNs headers đúng loại push (ví dụ apns-push-type: background và apns-priority: 5 theo contract). Khi được hệ thống gọi, thực hiện **bounded refresh**, báo completion handler theo yêu cầu và không giả định có thể chạy tiếp vô hạn.

### 11.1. Không dùng silent push làm queue chắc chắn một-một

Nếu server gửi 20 pushes, app có thể chỉ nhận một số. Chỉ dùng push để báo **“có thay đổi”**, sau đó query backend với cursor/version để lấy trạng thái đầy đủ. Một push không tương đương một transaction nghiệp vụ.

## 12. Background modes dành cho capability chuyên biệt

Ngoài BackgroundTasks, iOS cho một số framework có chế độ chạy nền theo mục đích được chấp nhận:

| Capability/mode | Use case đúng | Không nên |
| --- | --- | --- |
| Audio | Phát media/âm thanh mà user thực sự yêu cầu | Phát audio im lặng chỉ để giữ app chạy |
| Location | Dẫn đường/ghi vị trí với authorization và privacy disclosure | Theo dõi vị trí không cần thiết để chạy sync |
| Bluetooth central/peripheral | Phụ kiện BLE có công việc hợp lệ và state restoration phù hợp | Dùng BLE giả để giữ CPU |
| Remote notification | Phản ứng với event từ backend có thể bị gộp | Silent push mỗi 10 giây làm cron |
| External accessory | Giao tiếp với accessory/giao thức được hỗ trợ | Kích hoạt chỉ để mở nền |
| Picture in Picture | Media playback hợp lệ | Dùng video giả để chạy background |
| Background URLSession | HTTP(S) file transfer | Giữ socket bất kỳ chạy mãi |

**Khai báo Background Modes phải phản ánh chức năng thật**, được kiểm thử và đáp ứng chính sách nền tảng. Xin capability “cho chắc” có thể tăng độ phức tạp và rủi ro review mà không giúp scheduler chạy đúng giờ.

## 13. BGTaskScheduler, URLSession và Swift concurrency là ba lớp khác nhau

Đừng trộn lẫn:

- **BGTaskScheduler**: cho OS biết *khi nào* có thể giao một cửa sổ để app thực thi.
- **Swift Task/async-await**: mô hình viết code bất đồng bộ *trong khi process được cấp CPU*.
- **Background URLSession**: cơ chế transfer được quản lý ngoài process của app.
- **UIKit background assertion**: cơ chế xin thêm thời gian hữu hạn để hoàn tất một tác vụ đang chạy.
- **Framework-specific mode**: được OS cho phép chạy/nhận event thuộc domain cụ thể.

Một Swift Task không “đăng ký” gì với BGTaskScheduler, và Task.sleep không hứa được đánh thức khi app suspended.

### 13.1. BGProcessing có thể phối hợp URLSession không?

Có. Ví dụ BGProcessing tạo derivative thumbnail/file trước khi upload; sau đó enqueue background URLSession tasks. Tuy nhiên, đừng giữ BGProcessing task open chỉ để chờ hàng giờ network transfer nếu URLSession đã nhận công việc. Checkpoint, completion và tách trách nhiệm.

## 14. Cấu hình project trước khi chạy Swift code

Mã identifier ví dụ:

- com.example.fieldreports.refresh
- com.example.fieldreports.process

Ứng dụng thực dùng bundle namespace của mình; các ID phải trùng tuyệt đối giữa Info.plist, registration và submit.

~~~xml
<key>BGTaskSchedulerPermittedIdentifiers</key>
<array>
    <string>com.example.fieldreports.refresh</string>
    <string>com.example.fieldreports.process</string>
</array>

<key>UIBackgroundModes</key>
<array>
    <string>fetch</string>
    <string>processing</string>
</array>
~~~

Đây chỉ là snippet Info.plist cho **hai task types đang dùng**. Không tự thêm bluetooth-central, audio, location, remote-notification hoặc GPU capability nếu không có yêu cầu tương ứng.

### 14.1. Registration và submit phải cùng ID

Ba nơi bắt buộc khớp:

1. BGTaskSchedulerPermittedIdentifiers trong built Info.plist;
2. BGTaskScheduler.register(forTaskWithIdentifier:...);
3. BGAppRefreshTaskRequest/BGProcessingTaskRequest(identifier:...).

Sai một ký tự có thể làm registration thất bại hoặc submit lỗi; kiểm tra **merged/built app configuration**, không chỉ XML trong source editor.

### 14.2. Đừng ghi đè permission/config của plugin khác

Trong app nhiều SDK, mỗi task identifier nên có **đúng một nơi register**. Registration trùng cùng identifier có thể khiến app bị hệ thống terminate theo tài liệu Apple; hãy dùng một registry/coordinator cấp ứng dụng.

## 15. Vòng đời khởi tạo SwiftUI và UIKit

**UIKit lifecycle:** register handlers sớm trong application startup, trước khi launch hoàn tất.

**SwiftUI lifecycle:** dùng UIApplicationDelegateAdaptor hoặc một bootstrapper cấp ứng dụng để register khi khởi chạy; đừng đặt register trong body của SwiftUI View vì body có thể tính lại nhiều lần.

Một cấu trúc kiến trúc:

~~~mermaid
flowchart LR
    APP["UIApplicationDelegate / App bootstrap"] --> REG["BGTaskScheduler.register once"]
    UI["SwiftUI / UIKit views"] --> USE["Domain intents"]
    USE --> DB["Durable outbox + job policy"]
    DB --> SCH["Submit task requests"]
    REG --> HANDLER["Background task handlers"]
    HANDLER --> COORD["Bounded work coordinator"]
    COORD --> DB
    COORD --> NETWORK["URLSession / backend"]
    NETWORK --> DB
~~~

**Quy tắc:** ViewModel có thể yêu cầu “đã lưu bản nháp, cần sync”, nhưng không nên giữ một closure capture UI View làm launch handler của BGTaskScheduler. Nếu process được relaunch nền, UI không tồn tại nhưng công việc vẫn cần truy cập repository và account-scoped state.

## 16. Swift: đăng ký BGAppRefreshTask và BGProcessingTask khi khởi tạo

Ví dụ dưới đây dùng UIKit AppDelegate làm owner của việc đăng ký. Với ứng dụng SwiftUI, gắn AppDelegate thông qua UIApplicationDelegateAdaptor thay vì đăng ký trong phần body của View.

~~~swift
import UIKit
import BackgroundTasks

enum FieldBackgroundIDs {
    static let refresh =
        "com.example.fieldreports.refresh"
    static let processing =
        "com.example.fieldreports.process"
}

final class FieldReportsAppDelegate:
    UIResponder, UIApplicationDelegate {

    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions options:
            [UIApplication.LaunchOptionsKey: Any]?
    ) -> Bool {
        let refreshOK = BGTaskScheduler.shared.register(
            forTaskWithIdentifier: FieldBackgroundIDs.refresh,
            using: nil
        ) { task in
            guard let refresh = task as? BGAppRefreshTask
            else {
                task.setTaskCompleted(success: false)
                return
            }
            BackgroundHandlers.handleRefresh(refresh)
        }

        let processingOK = BGTaskScheduler.shared.register(
            forTaskWithIdentifier: FieldBackgroundIDs.processing,
            using: nil
        ) { task in
            guard let processing = task as? BGProcessingTask
            else {
                task.setTaskCompleted(success: false)
                return
            }
            BackgroundHandlers.handleProcessing(processing)
        }

        if !refreshOK || !processingOK {
            // Báo lỗi cấu hình qua telemetry an toàn;
            // không ghi secret hay crash log chứa dữ liệu.
        }
        return true
    }
}
~~~

**Chú thích:**

- BackgroundHandlers là lớp/coordinator của app, được minh họa ở phần sau.
- Đây là skeleton AppDelegate, không phải toàn bộ Xcode project.
- Mỗi identifier phải xuất hiện trong BGTaskSchedulerPermittedIdentifiers đã build.
- Register đúng **một lần** cho mỗi ID khi khởi động; không lặp lại ở onAppear của một màn hình.
- Apple yêu cầu hoàn tất registration của launch handlers trước khi ứng dụng kết thúc giai đoạn launch.
- Không ghép handler với ViewModel có lifecycle ngắn.
- Không thêm task type vào plist mà không có handler và code sử dụng thật.

### 16.1. Với SwiftUI App lifecycle

~~~swift
import SwiftUI

@main
struct FieldReportsApp: App {
    @UIApplicationDelegateAdaptor(
        FieldReportsAppDelegate.self
    ) private var appDelegate

    var body: some Scene {
        WindowGroup {
            ReportHomeView()
        }
    }
}
~~~

**Mẫu này chỉ minh họa integration point.** ReportHomeView và các repositories là mã dự án. Nếu app đã có một UIApplicationDelegate, tích hợp registry vào delegate đó, không tạo một AppDelegate thứ hai hoặc gọi register ở nhiều nơi.

## 17. Swift: submit refresh đúng ngữ nghĩa earliestBeginDate

~~~swift
import BackgroundTasks
import Foundation

enum FieldBackgroundScheduling {
    static func requestRefresh() throws {
        let request = BGAppRefreshTaskRequest(
            identifier: FieldBackgroundIDs.refresh
        )

        // Mốc sớm nhất, KHÔNG phải giờ chạy chắc chắn.
        request.earliestBeginDate =
            Date().addingTimeInterval(30 * 60)

        try BGTaskScheduler.shared.submit(request)
    }

    static func requestProcessing() throws {
        let request = BGProcessingTaskRequest(
            identifier: FieldBackgroundIDs.processing
        )
        request.requiresNetworkConnectivity = false
        request.requiresExternalPower = false
        request.earliestBeginDate =
            Date().addingTimeInterval(60 * 60)

        try BGTaskScheduler.shared.submit(request)
    }
}
~~~

**Mốc 30 phút và 60 phút chỉ là ví dụ**, không được coi như chu kỳ iOS. Không liên tục submit cùng một identifier mỗi khi View hiện; quản lý pending requests, coalesce nội dung trong DB, xử lý lỗi submit và chỉ reschedule khi còn công việc hợp lệ.

### 17.1. Submit fail không được làm mất ý định công việc

Một task request có thể bị từ chối do identifier/config sai, giới hạn pending requests, không đủ điều kiện hoặc các lỗi scheduler khác. Dù submit thất bại:

- Draft R-104 vẫn phải nằm trong local DB.
- Outbox operation vẫn ở trạng thái chờ.
- Khi user mở app, chạy reconciliation trong foreground.
- Có thể submit lại trong một thời điểm hợp lý sau khi khắc phục nguyên nhân.
- Không dùng sleep/poll vô hạn để “cố” submit.

### 17.2. Không cần một task request cho từng ảnh

Một BGProcessingTask nên đánh thức **bounded worker** để xử lý nhiều items từ durable queue. Nếu report có 200 ảnh, không tạo 200 BGTaskScheduler requests; task request không phải record giao dịch.

## 18. Khi handler chạy: expiration, cancellation và completion

Mỗi BGTask instance có **expirationHandler** và **setTaskCompleted(success:)**. Tác vụ phải quản lý đường thành công, lỗi, timeout và bị OS thu hồi thời gian.

Sai:

~~~swift
func handle(_ task: BGProcessingTask) {
    Task {
        await doEverythingForHours()
    }
    task.setTaskCompleted(success: true)
}
~~~

Handler trả complete **trước khi việc thật sự kết thúc**, không có expiration, không lưu checkpoint.

Đúng hơn về mặt thiết kế:

~~~text
OS delivers BGTask
→ create cancellation/expiration token
→ choose bounded work batch from DB
→ start async operation
→ check cancellation between units
→ checkpoint each completed unit
→ if expiration: cancel promptly, checkpoint, finish(false)
→ if completed: finish(success)
→ if items still pending: submit next request appropriately
→ do not call setTaskCompleted twice
~~~

### 18.1. Swift: one-shot completion gate

~~~swift
import BackgroundTasks
import Foundation

final class TaskCompletionGate: @unchecked Sendable {
    private let lock = NSLock()
    private var hasFinished = false

    func finishOnce(
        _ task: BGTask,
        success: Bool
    ) {
        lock.lock()
        let shouldFinish = !hasFinished
        if shouldFinish {
            hasFinished = true
        }
        lock.unlock()

        if shouldFinish {
            task.setTaskCompleted(success: success)
        }
    }
}
~~~

**Vì sao cần guard?** Expiration callback và asynchronous work callback có thể cùng chạy gần như đồng thời. Nếu cả hai gọi completion sẽ vi phạm contract; nếu không có callback nào, hệ thống có thể xem task chưa hoàn tất.

**Đây là kỹ thuật minh họa.** @unchecked Sendable yêu cầu chính bạn bảo đảm toàn bộ mutable state được đồng bộ; khi áp dụng Swift 6 strict concurrency, thiết kế rõ actor isolation/Sendable và SDK annotations. Không coi annotation này là phép bỏ kiểm tra thread safety.

## 19. Swift: handler chạy một batch và kết thúc đúng một lần

Ví dụ tập trung vào lifecycle, không triển khai chi tiết network/storage:

~~~swift
import BackgroundTasks
import Foundation

enum BackgroundHandlers {
    static func handleRefresh(
        _ bgTask: BGAppRefreshTask
    ) {
        let completion = TaskCompletionGate()

        let work = Task {
            let succeeded = await BackgroundWork
                .refreshSmallBatch()
            completion.finishOnce(
                bgTask,
                success: succeeded && !Task.isCancelled
            )
        }

        bgTask.expirationHandler = {
            work.cancel()
            completion.finishOnce(
                bgTask,
                success: false
            )
        }
    }

    static func handleProcessing(
        _ bgTask: BGProcessingTask
    ) {
        let completion = TaskCompletionGate()

        let work = Task {
            let succeeded = await BackgroundWork
                .processBoundedBatch()
            completion.finishOnce(
                bgTask,
                success: succeeded && !Task.isCancelled
            )
        }

        bgTask.expirationHandler = {
            work.cancel()
            completion.finishOnce(
                bgTask,
                success: false
            )
        }
    }
}
~~~

**Giới hạn của skeleton:**

- BackgroundWork là service giả định, phải triển khai kiểm tra cancellation và lưu checkpoint sau từng item.
- Work thực tế có thể trả outcome phân biệt no-data, completed, partial và failed.
- Nếu operation không phối hợp cancellation, Task.cancel không tự ngắt side effect đã gửi.
- Expiration handler phải càng nhẹ càng tốt; việc cleanup/checkpoint quan trọng nên được thiết kế ngay trong worker.
- Khi task bị cancel, gate có thể báo failure trước khi worker đã dừng hoàn toàn; **worker phải tôn trọng token cancellation và không commit sau khi phiên không còn hợp lệ**.
- SDK/Swift strict concurrency có thể yêu cầu actor/queue adaptation cho BGTask và closure captures. Chỉ dùng sau khi compile/test với deployment target thật.
- Việc schedule lại nên dựa vào pending DB items và policy, không phụ thuộc vào Swift Task còn trong RAM.
- Một số workload cần work coalescing/serialization để tránh refresh và processing cùng sửa một record.

### 19.1. Completion success nghĩa là gì?

Trong thiết kế học tập, “success” nghĩa **đã thực hiện đúng batch có giới hạn và lưu checkpoint thành công**, không đồng nghĩa toàn bộ 500 attachment đã sync. Khi còn items, worker đánh dấu pending và lên kế hoạch một dịp khác.

Nếu batch không cần làm gì vì không có thay đổi, đó vẫn có thể là một lần xử lý thành công. Nếu network trả 403, không được đánh dấu sync thành công chỉ vì handler không crash.

## 20. Bounded batch, checkpoint và tránh task vượt deadline

Một BGProcessingTask không nên mở một transaction kéo dài qua 1.000 items. Hãy chia:

~~~text
WorkBatch:
    maxItems = 12
    maxProcessingBudget = local policy
    checkpointEvery = 1 committed item
    progress = processed / eligible
    deadline = system expiration OR local conservative bound
~~~

Các số là ví dụ để học, không phải thời hạn Apple bảo đảm.

**Invariant quan trọng:** Bất cứ lúc nào process bị kill, dữ liệu đã commit vẫn đúng, còn item chưa hoàn tất vẫn có thể được xử lý lại.

### 20.1. State machine của một job bền vững

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CLAIMED: Lease + generation
    CLAIMED --> RUNNING: Handler accepted
    RUNNING --> CHECKPOINTED: Unit complete
    CHECKPOINTED --> RUNNING: More units
    CHECKPOINTED --> COMPLETED: All units committed
    RUNNING --> RETRYABLE: Transient error / expiration
    RUNNING --> UNKNOWN: Remote side effect outcome unclear
    RETRYABLE --> PENDING: Retry policy
    UNKNOWN --> RECONCILING: Query canonical result
    RECONCILING --> COMPLETED: Server confirms
    RECONCILING --> PENDING: Safe retry same identity
    RUNNING --> FAILED_PERMANENT: Validation/AuthZ failure
~~~

**Không dùng “RUNNING” lưu trong UserDefaults rồi không có lease timeout**. Sau process death, job có thể mắc kẹt “đang chạy” mãi mãi. Dùng durable operation ID, lease expiry hoặc hợp đồng resume phù hợp.

## 21. UIKit beginBackgroundTask cho local critical section

Trường hợp An đang lưu một ảnh từ camera thành file và vừa bấm Home: cần kết thúc một phần file write ngắn để bảo đảm không để attachment record trỏ vào file dở.

Một cách tổ chức theo **MainActor**:

~~~swift
import UIKit
import Foundation

@MainActor
final class ShortSaveAssertion {
    private var token: UIBackgroundTaskIdentifier =
        .invalid

    func begin() {
        guard token == .invalid else { return }

        token = UIApplication.shared.beginBackgroundTask(
            withName: "Finish local draft save"
        ) { [weak self] in
            // Expiration handler phải cực nhanh.
            self?.cancelAndEnd()
        }
    }

    func finish() {
        guard token != .invalid else { return }
        let id = token
        token = .invalid
        UIApplication.shared.endBackgroundTask(id)
    }

    private func cancelAndEnd() {
        // Báo worker ngừng trước hạn và checkpoint.
        finish()
    }
}
~~~

**Cần bổ sung thực tế:**

- Kết nối token với task/transaction cụ thể và cancellation signal.
- Xử lý việc assertion không được cấp, tránh giả định luôn có thêm thời gian.
- Mọi begin phải khớp end, kể cả error và expiration.
- Không dùng assertion để giữ cả upload video hàng giờ.
- Local DB/file recovery vẫn cần vì app có thể bị kill trước khi nhận expiration.
- Phân biệt API UIKit này với **BGTaskScheduler**: tên đều có “background task” nhưng contract khác nhau.

## 22. iOS 26+: request tác vụ dài người dùng chủ động bắt đầu

BGContinuedProcessingTaskRequest được Apple giới thiệu cho **user-initiated foreground workloads** có thể tiếp tục khi người dùng rời app. Ví dụ người dùng bấm **“Kết xuất video minh chứng”**; ứng dụng báo tiến độ và cho hủy qua Live Activity.

Một đoạn Swift chỉ minh họa bước **khởi tạo request**, không phải toàn bộ handler:

~~~swift
import BackgroundTasks
import Foundation

@available(iOS 26.0, *)
func makeExportRequest(
    exportID: String
) -> BGContinuedProcessingTaskRequest {
    let identifier =
        "com.example.fieldreports.export." + exportID

    let request = BGContinuedProcessingTaskRequest(
        identifier: identifier,
        title: "Đang xuất video minh chứng",
        subtitle: "Đang chuẩn bị tệp"
    )

    request.strategy = .queue
    return request
}
~~~

**Quan trọng về identifiers:**

- Apple hỗ trợ **wildcard prefix** cho một số continuous processing identifiers. Với các job dynamic ID như trên, cấu hình permitted identifier dạng **com.example.fieldreports.export.*** theo contract hiện hành.
- Identifier thực khi register/submit phải khớp quy tắc wildcard và chứa app bundle prefix.
- Đăng ký launch handler đúng lifecycle và task ID trước khi submit.
- Nên ghi operation identity trong DB trước khi submit, để callback biết job/owner nào.
- Khi job bắt đầu, báo progress theo protocol của BGContinuedProcessingTask, cập nhật title/subtitle theo nhu cầu.
- Nếu công việc cần GPU nền, kiểm tra supportedResources và entitlement Background GPU Access trước khi yêu cầu.
- OS có thể queue, từ chối hoặc terminate do resource constraints; luôn có checkpoint/fallback.
- Với iOS cũ, fallback phù hợp; không gọi class iOS 26 mà không kiểm tra availability.

### 22.1. .queue và .fail khác nhau

Nếu job vẫn hữu ích khi hệ thống chưa có tài nguyên, dùng policy queue. Nếu job chỉ có ý nghĩa khi bắt đầu ngay, có thể chọn fail; khi bị từ chối, hiển thị UI rõ và giữ ý định xử lý nếu cần. Không dùng submit fail làm lý do xóa dữ liệu đầu vào.

### 22.2. Progress thực, không chỉ một spinner

Progress nên dựa vào số frames, batches, bytes hoặc giai đoạn đã hoàn tất; không cập nhật giá trị giả chỉ để job được sống lâu. Một continuous task có thể bị user hủy từ hệ thống, nên logic phải dừng, checkpoint và phản ánh trạng thái đúng.

## 23. Background URLSession: chuẩn bị transfer owner

Một background upload nên có:

- **Stable session identifier** cho toàn app;
- URLSession configuration background;
- Delegate bền vững trong process;
- File-backed uploadTask;
- Local task mapping **URLSessionTask.taskIdentifier → upload operation**;
- Server-side idempotency/status reconciliation;
- AppDelegate callback khi URLSession events đánh thức app;
- Cơ chế phục hồi khi app relaunch.

~~~mermaid
sequenceDiagram
    actor U as User
    participant DB as Local Outbox
    participant APP as Background Transfer Owner
    participant SYS as URLSession Daemon
    participant API as Backend
    U->>DB: Lưu file R-104 + operation ID
    APP->>SYS: uploadTask(fromFile:) + resume()
    Note over APP: App có thể suspend
    SYS->>API: Transfer HTTP(S)
    API-->>SYS: Response
    SYS-->>APP: Completion events khi app được đánh thức
    APP->>DB: Resolve task ID → operation owner
    DB->>API: Reconcile nếu outcome ambiguous
    APP->>DB: Confirm / pending / reject
~~~

### 23.1. Swift: cấu hình session

~~~swift
import Foundation

final class FileTransferOwner:
    NSObject, URLSessionTaskDelegate, URLSessionDelegate {

    static let shared = FileTransferOwner()

    private var backgroundSession: URLSession!

    private override init() {
        super.init()

        let configuration =
            URLSessionConfiguration.background(
                withIdentifier:
                    "com.example.fieldreports.transfer.v1"
            )
        configuration.sessionSendsLaunchEvents = true
        configuration.isDiscretionary = false

        backgroundSession = URLSession(
            configuration: configuration,
            delegate: self,
            delegateQueue: nil
        )
    }

    func prepareUpload(
        fileURL: URL,
        endpoint: URL,
        operationID: String
    ) -> URLSessionTask {
        var request = URLRequest(url: endpoint)
        request.httpMethod = "PUT"
        request.setValue(
            operationID,
            forHTTPHeaderField: "Idempotency-Key"
        )

        let transfer = backgroundSession.uploadTask(
            with: request,
            fromFile: fileURL
        )

        // BẮT BUỘC: persist mapping taskIdentifier,
        // local file, account/tenant và operationID
        // vào DB trước khi gọi resume().
        return transfer
    }

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didCompleteWithError error: Error?
    ) {
        // Từ taskIdentifier, lấy operation owner trong DB.
        // error != nil → classify retry/unknown.
        // error == nil → kiểm tra HTTP status, response
        // và canonical backend ACK trước khi SYNCED.
        // Không dùng currentAccount toàn cục.
    }
}
~~~

**Đây là skeleton delegate**, không là uploader hoàn chỉnh. Nó chưa persist mapping, chưa resume(), chưa xử lý data response/redirect/auth challenge, download tasks hoặc tất cả callback. Những thiếu sót được ghi rõ để tránh coi code minh họa là implementation production.

### 23.2. Bảo vệ file trước khi upload

- Copy/import file vào private durable staging.
- Xác minh bytes/format/quota trước khi enqueue.
- Gắn operation ID ổn định; không tạo ID mới mỗi retry của cùng logical upload.
- Không xóa file nguồn hoặc credentials trước khi hệ thống hoàn thành/cancel theo contract.
- Khi file protection/Keychain khóa, hoãn công việc hoặc thiết kế accessibility phù hợp threat model.
- Tách token của A và B; một task A không được đổi sang token B chỉ vì user đã login B.

## 24. Nhận lại events sau khi OS relaunch app

Khi hệ thống đưa background URLSession events về, AppDelegate có thể nhận:

~~~swift
import UIKit
import Foundation

extension FieldReportsAppDelegate {
    func application(
        _ application: UIApplication,
        handleEventsForBackgroundURLSession identifier:
            String,
        completionHandler: @escaping () -> Void
    ) {
        // Recreate/reassociate URLSession với ĐÚNG
        // stable identifier và delegate.
        // Lưu completionHandler theo identifier.
        // Chỉ gọi sau urlSessionDidFinishEvents.
        FileTransferEventRegistry.shared.accept(
            identifier: identifier,
            completionHandler: completionHandler
        )
    }
}
~~~

FileTransferEventRegistry là component của app cần triển khai. Để hoạt động, registry phải:

1. Tái tạo background session theo **cùng identifier** nếu chưa được khởi tạo sau relaunch.
2. Gắn delegate, tra operation mapping từ persistent DB.
3. Xử lý task callbacks, HTTP responses, file errors và state updates.
4. Khi URLSession gọi urlSessionDidFinishEvents(forBackgroundURLSession:), gọi completion handler của AppDelegate ở thời điểm đúng.
5. Không gọi completion quá sớm hoặc giữ nó mãi.
6. Nếu user force quit, **không giả định OS sẽ relaunch và tiếp tục transfer** như system termination.

### 24.1. Phân biệt URLSession task completion và business completion

Một response HTTP 200/201 có thể chưa đủ nếu contract dùng asynchronous server processing. Nếu server nhận bytes rồi trả 202, cần operation status query/worker phía server và xác nhận hoàn tất khi canonical state được tạo. Mất response sau server commit cần replay/reconcile cùng idempotency key, không tạo attachment trùng.

## 25. Background notification: chỉ kích hoạt kiểm tra trạng thái

Một background remote notification có thể thông báo backend vừa thay đổi report list. App không nên áp thẳng “mỗi push = một bản ghi cần xử lý” vì delivery có thể bị gộp, hoãn hoặc bỏ.

Sơ đồ:

~~~text
Backend state version = V23
    → gửi silent push "new-version-maybe"
    → iOS có thể chuyển hoặc không
    → khi được gọi: fetch delta từ cursor V20
    → validate + local commit version V23
    → khi foreground: reconcile bất kể push trước có đến không
~~~

Khi triển khai application(_:didReceiveRemoteNotification:fetchCompletionHandler:), phải gọi completion handler **đúng một lần** với kết quả phù hợp (.newData, .noData hoặc .failed). Không tạo detached Swift Task có thể tiếp tục vô hạn sau khi completion đã trả.

### 25.1. Kết quả thử nghiệm push

Nếu một silent push được chuyển ngay trong debug, đó không phải bằng chứng push sẽ luôn đến khi app force quit, Low Power Mode, nhiều giờ không dùng app hoặc network chập chờn. Có backend cursor và foreground reconciliation làm đường đảm bảo dữ liệu.

## 26. Foreground và background phải chia sẻ một durable work queue

Một lỗi kiến trúc phổ biến: foreground UI tự gửi attachment theo cách A, BGProcessing theo cách B, background URLSession theo cách C, mỗi đường tạo operation ID riêng. Sau offline/retry, ba đường có thể gửi cùng một ảnh ba lần.

**Giải pháp:** một repository/outbox làm source of truth, mọi execution mechanism chỉ là **driver** đọc công việc đủ điều kiện.

~~~mermaid
flowchart TD
    USER["User bấm Lưu"] --> DB["Private file + DB outbox"]
    DB --> FORE["Foreground worker"]
    DB --> BG["BGAppRefresh / BGProcessing handler"]
    DB --> URL["Background URLSession"]
    FORE --> CLAIM["Lease/claim operation"]
    BG --> CLAIM
    URL --> CLAIM
    CLAIM --> SERVER["Server with idempotency/AuthZ"]
    SERVER --> DB
~~~

**Chú ý sơ đồ:** URLSession transfer có thể đã được enqueue và đang chạy ngoài process; DB phải biết operation đang thuộc transfer nào. Không để foreground worker claim operation đó rồi tạo upload cạnh tranh.

## 27. Outbox state machine cho upload báo cáo

~~~text
PENDING_LOCAL
  → STAGED
  → QUEUED_FOR_TRANSFER
  → TRANSFERRING
  → REMOTE_UNKNOWN
  → SERVER_CONFIRMED

Failure:
  → RETRYABLE (network/temporary)
  → REJECTED_PERMANENT (validation/AuthZ)
  → CANCEL_REQUESTED (user action)
~~~

Dữ liệu tối thiểu:

| Trường | Vai trò |
| --- | --- |
| operationID | Stable id cho logical upload |
| localAttachmentID | Khóa file/document liên quan |
| ownerAccountID / tenantID | Quyền xử lý, không phụ thuộc current user |
| reportID | Đích nghiệp vụ |
| stagedFileRef | Nguồn bytes bền vững |
| contentHash/version | Đối chiếu payload/derivative |
| transferTaskID/sessionID | Khôi phục background URLSession callbacks |
| leaseOwner/leaseDeadline | Ngăn hai workers claim song song |
| retryAttempt/nextEligibleAt | Backoff có giới hạn |
| serverAttachmentID | Chỉ có sau canonical ACK |
| status | State hiện hành |

Nếu local file đã sync được đánh dấu CONFIRMED, background thumbnail maintenance không được thay đổi content bytes dưới cùng operation identity mà không tạo revision phù hợp.

## 28. Account isolation, logout và thiết bị khóa

Giả sử URLSession đã enqueue upload ảnh A/X/R-104; An logout và Bình login B/Y. Những invariant:

1. Transfer A không được dùng access token B.
2. Background callback A không được hiển thị ảnh/thông báo riêng tư trong UI B.
3. Nếu sản phẩm cho phép transfer tiếp sau logout, phải có authorization/account policy rõ, không tự tiếp tục với credentials hết hạn.
4. Nếu bắt buộc dừng khi logout, cancel transfer theo contract và reconcile khả năng server đã nhận.
5. Cần tránh lưu long-lived tokens trong plaintext UserDefaults/log.
6. Protected files có thể không truy cập được khi thiết bị khóa; Keychain accessibility class ảnh hưởng khả năng đọc credential.
7. Không hạ cấp Data Protection chỉ để worker có thể chạy mọi lúc.
8. Worker foreground và background cùng kiểm tra account/tenant ownership trước commit/upload.
9. Backend kiểm tra AuthZ độc lập với việc task được iOS cho chạy.

### 28.1. Hạn chế phát sinh từ background URLSession authentication

Một số authentication challenges có thể đòi UI hoặc credential mà app không thể cung cấp khi chạy nền. Cần thiết kế token refresh có bảo mật và khả năng từ chối/hoãn. Không giả định user login của B cấp quyền cho operation A.

### 28.2. Files và UserDefaults khác nhau

UserDefaults có thể lưu preferences như “user muốn đồng bộ khi có mạng”, nhưng không nên là transaction log duy nhất cho attachment workflow. SQLite/Core Data/SwiftData hoặc durable store được thiết kế cho operation state, kèm file system recovery, phù hợp hơn.

## 29. Low Power Mode, Background App Refresh và tài nguyên hệ thống

Hệ thống điều phối background work dựa trên:

- Mức pin, Low Power Mode và trạng thái sạc;
- Network availability và cost/policy;
- Lịch sử sử dụng app;
- Background App Refresh preference/restrictions;
- Device temperature/resource pressure;
- Thời điểm user vừa tương tác;
- Task types và background modes đã khai báo;
- Thời gian còn lại của execution window;
- Protected data availability.

**Không hứa:** cứ mỗi 15 phút, luôn chạy khi Wi-Fi bật, hay tự sống dậy sau force quit. Các điều kiện này cần được kiểm thử như **khả năng xảy ra**, không phải SLA thực thi.

### 29.1. UI phải nói gì?

Tốt: “Dữ liệu đã lưu trên điện thoại; sẽ thử đồng bộ khi hệ thống và kết nối cho phép. Bạn cũng có thể mở ứng dụng để đồng bộ ngay.”

Không tốt: “Ứng dụng chắc chắn sẽ tự đồng bộ chính xác sau 15 phút” hoặc “Đã gửi thành công” chỉ vì BGTaskScheduler.submit không ném lỗi.

### 29.2. Khi user tắt Background App Refresh

Tùy task type/OS policy, nhiều hoạt động nền sẽ bị giới hạn. Dữ liệu vẫn được giữ trong local outbox và foreground reconciliation phải hoạt động. Có thể đọc status được OS cung cấp để thông báo tính năng có thể bị trì hoãn; không tạo vòng yêu cầu Settings lặp vô tận.

## 30. Các cơ chế bị nhầm với background execution

Có những API hiển thị dữ liệu hoặc nhận sự kiện nhưng **không cho app chạy arbitrary code bất kỳ lúc nào**.

| Cơ chế | Thực tế được làm | Không được suy |
| --- | --- | --- |
| Local notification | Đặt thông báo cho người dùng theo hệ thống | App được chạy nền đúng giờ để thực hiện mọi việc |
| Remote alert push | Hiển thị thông báo, có thể tương tác | Worker được chạy dài không giới hạn |
| Silent push | Có thể đánh thức app trong điều kiện cho phép | Push nào cũng được giao, không throttle |
| Live Activity | Hiển thị trạng thái/tiến độ | Tự nó giữ app chạy liên tục |
| Widget timeline | Hệ thống cập nhật widget theo chính sách | Widget làm cron engine cho app |
| Background fetch cũ | Cơ chế legacy theo OS | Được gọi theo chu kỳ chính xác |
| Swift Task | Concurrency API trong process | Process luôn được cấp CPU khi suspended |
| BGTaskScheduler | Đăng ký và request công việc | Task request được thực thi ngay |
| Background URLSession | Transfer được daemon quản lý | App được giữ CPU toàn thời gian transfer |
| Background mode | Khả năng chuyên biệt theo mục đích | Quyền chạy vô hạn cho mọi logic |

### 30.1. Local notification có thể là phương án đúng cho deadline

Nếu yêu cầu là **nhắc người dùng vào 09:00** chứ không phải chạy job 09:00, hãy cân nhắc user notification scheduling và bảo đảm permission/UX phù hợp. Nếu yêu cầu phải thay đổi dữ liệu backend đúng 09:00, thực hiện ở **server scheduler**, cho client refresh trạng thái khi mở app hoặc có event.

### 30.2. Live Activity không bảo đảm công việc đang chạy

Một Live Activity có thể tiếp tục hiển thị trạng thái trong khi app không có CPU. Khi dùng BGContinuedProcessingTask, Live Activity là giao diện tiến độ/cancel của task, không phải lý do để tạo một vòng lặp nền.

## 31. Tác vụ cần deadline cứng: thay đổi kiến trúc

Giả sử hợp đồng yêu cầu: “Báo cáo R-104 phải được xử lý tại server trước 18:00 dù điện thoại tắt mạng từ 17:00”. Không API background iOS nào có thể hứa điều đó khi bytes chưa rời thiết bị.

Phải làm rõ:

1. Deadline này là **tạo report tại client** hay **server đã tiếp nhận**?
2. Có thể lưu dữ liệu ở server sớm hơn không?
3. Nếu offline, ai chịu trách nhiệm retry và thông báo?
4. Có thể yêu cầu người dùng giữ app foreground đến khi server ACK không?
5. Có thể dùng local notification trước deadline để user mở app?
6. Khi iOS không cho chạy nền, sản phẩm sẽ hiển thị trạng thái gì?

**Đề xuất mô hình:** server là nguồn sự thật cho deadline server-side; client lưu offline draft và hiển thị rõ “Chưa được server xác nhận”. Không gọi task scheduling để ngụy trang một bảo đảm không thể cung cấp.

## 32. Thiết kế tính đúng đắn khi tác vụ được chạy không đều

Hãy giả định lịch thực tế có thể là:

~~~text
T0: User lưu báo cáo, enqueue pending operation
T1: App submit BGAppRefreshTask
T2: Không được giao task vì OS không ưu tiên
T3: User rời app nhiều giờ
T4: Một silent push bị bỏ qua
T5: User mở app ngày hôm sau
T6: Foreground reconciliation xử lý outbox
T7: Server đã nhận một operation nhưng response cũ bị mất
T8: Client query/retry cùng operation ID
T9: Canonical server ACK → CONFIRMED
~~~

**Điều không được xảy ra:**

- Tác vụ pending bị xóa chỉ vì đã submit request.
- BGTaskScheduler submission được coi như server ACK.
- Backend record bị tạo hai lần khi retry.
- Job stuck RUNNING sau process death.
- User B dùng token hiện hành gửi dữ liệu của A.
- UI nói “đã đồng bộ đúng 18:00” khi app chưa hề nhận server confirmation.

### 32.1. Idempotency và xử lý kết quả chưa biết

Một HTTP upload timeout có thể xảy ra **sau khi server đã commit**. Phải dùng stable operation ID, fingerprint/payload matching, query canonical status hoặc replay semantics theo API contract. Không tạo ID mới chỉ vì callback network báo lỗi.

**BGTask completion và business completion khác nhau:**

- BGTaskScheduler: đã hoàn thành work batch do OS giao.
- URLSession: transfer có thể đã chuyển bytes hoặc nhận HTTP response.
- Backend: đã tạo/ghép bản ghi business đúng account và report.
- UI: chỉ báo CONFIRMED khi điều kiện nghiệp vụ được chứng minh.

## 33. Debug và kiểm thử BGTaskScheduler

Một lỗi phổ biến: developer chạy simulator, submit BGAppRefreshTask, chờ 30 giây rồi kết luận “API bị lỗi” vì handler chưa được gọi. Đây không phải phép thử hợp lệ cho scheduler thời gian thực.

**Chiến lược:**

1. Dùng Xcode/LLDB development utilities của Apple để **simulate BGTask launch/expiration** ở chế độ debug.
2. Test riêng handler với fake repository, fake clock và cancellable operations.
3. Trên thiết bị thật, quan sát scheduler behavior **trong điều kiện OS thực**, không quy đổi debug simulation thành SLA.
4. Kiểm tra entitlement/Info.plist trong build thật.
5. Bật Background App Refresh theo môi trường thử và ghi rõ trạng thái thiết bị.
6. Test khi Low Power Mode, offline, thiết bị khóa, màn hình tắt, app bị hệ thống kill và user force quit.
7. Test cold launch do URLSession events và mapping operation sau process death.
8. Test account switching, permission revoke, protected files unavailable và token expiry.
9. Ghi thời gian submit, actual delivery time, duration và outcome bằng log riêng tư.
10. Chấp nhận **không có callback** như một kết quả thử nghiệm hợp lệ của scheduler; tính năng vẫn phải recover khi user trở lại.

### 33.1. Không đưa private debugger simulation API vào build production

Một số ví dụ debug của Apple sử dụng lệnh LLDB đặc thù để giả lập launch/expiration. Chúng chỉ dành cho development; không gọi các phương thức simulation không công khai từ app production hoặc coi chúng là API ổn định.

### 33.2. Background URLSession cần test khác

- Upload file thật, lock màn hình rồi chuyển nền.
- Cho OS suspend app, quan sát network/transfer events.
- Thử system process termination khác user force quit.
- Thử network chuyển Wi-Fi/cellular, đứt mạng, server 500/403, timeout sau server commit.
- Khi relaunch, recreate URLSession cùng identifier và kiểm tra didComplete/didFinishEvents.
- Đảm bảo mapping taskIdentifier → operation không mất và completion handler được gọi đúng thời điểm.

## 34. Monitoring: đo kết quả nghiệp vụ thay vì số lần được đánh thức

| Metric | Ý nghĩa |
| --- | --- |
| bgRequestSubmitted | Số lần submit request hợp lệ |
| bgRequestSubmitRejected | Lỗi cấu hình/budget/giới hạn |
| bgTaskLaunched | Số lần OS giao task thực tế |
| bgTaskDurationMs | Thời gian xử lý batch |
| bgTaskExpired | Task bị thu hồi thời gian |
| pendingOutboxCount | Số operation còn chờ |
| oldestPendingAge | Thời gian chờ của item lâu nhất |
| successfulLocalCheckpoints | Các bước đã persist |
| urlSessionTransfersCompleted | Transfer hoàn tất theo URLSession |
| remoteOutcomeUnknown | Transfer chưa biết kết quả business |
| serverConfirmed | Server canonical ACK |
| retryAttempts | Số lần retry cùng operation |
| cancelledByUser | Người dùng chủ động hủy |
| backgroundRestrictionState | Khả năng nền theo OS khi có thể đọc |
| energy/thermal | Chi phí tài nguyên |
| crossTenantGuardRejections | Callback/operation sai owner bị chặn |

**Không log:** access token, raw attachment bytes, GPS/EXIF, nội dung report, email, thông tin khách hàng hoặc APNs payload chứa dữ liệu nhạy cảm.

### 34.1. Định nghĩa SLO hợp lý

Không đặt SLO “BGAppRefreshTask chạy mỗi 15 phút”. Có thể đặt:

- 100% bản nháp được tuyên bố LOCAL_SAVED tồn tại sau app restart trong các điều kiện hỗ trợ;
- 0 false CONFIRMED trước backend ACK;
- 0 operation cross-account/cross-tenant;
- Không có outbox entry kẹt RUNNING vô hạn;
- Người dùng nhìn thấy pending/unknown và có thể retry/reconcile khi foreground;
- Trên các điều kiện network/OS được kiểm soát, tỷ lệ upload hoàn tất được đo qua nhiều thiết bị.

## 35. Tình huống FieldReports: cần bốn cơ chế, không một vòng lặp

### 35.1. Dữ kiện

- An dùng account A, tenant X, tạo R-104.
- An chụp 10 ảnh, một video 120 MB và ghi chú hiện trường khi offline.
- Ảnh/file nằm trong app-private storage, report metadata/outbox được commit vào DB.
- Backend có thể cập nhật danh mục dự án không thường xuyên.
- Người dùng bấm **“Kết xuất video”** dài vài phút rồi khóa điện thoại.
- An có thể logout, Bình login trên cùng máy.
- iOS có thể không giao BGTask vì điều kiện năng lượng; user có thể force quit.
- File Protection/Keychain accessibility có thể chặn đọc nội dung khi khóa máy.

### 35.2. Quyết định cơ chế theo từng công việc

| Công việc | Cơ chế chính | Fallback/tính đúng đắn |
| --- | --- | --- |
| Ghi bản nháp đang dang dở | Local atomic save; beginBackgroundTask nếu cần chút thời gian | File/DB recovery sau kill |
| Refresh danh mục dự án | BGAppRefreshTask | Khi foreground query delta |
| Dọn/chuẩn bị thumbnails | BGProcessingTask | Chia batch, checkpoint; chạy foreground khi cần |
| Upload video 120 MB | Background URLSession fromFile | Status reconciliation, giữ file/outbox |
| Kết xuất video do An bấm | BGContinuedProcessing trên iOS hỗ trợ | Foreground export + checkpoint/fallback |
| Server báo danh mục thay đổi | Silent push có điều kiện | Foreground version cursor refresh |
| Hiện tiến độ export | Progress/Live Activity nếu dùng continued task | Không coi UI hiển thị là CPU đang chạy |

**Không dùng BGAppRefreshTask cho video 120 MB** chỉ vì nó có tên “refresh”. Không dùng BGContinuedProcessingTask để chạy maintenance âm thầm không do người dùng khởi tạo.

### 35.3. Sơ đồ tương tác

~~~mermaid
sequenceDiagram
    actor A as An
    participant UI as FieldReports UI
    participant DB as Local DB + private file
    participant BGS as BGTaskScheduler
    participant TRANS as Background URLSession
    participant API as Backend
    A->>UI: Chụp ảnh, lưu R-104
    UI->>DB: Commit local attachments/outbox A/X
    DB-->>UI: LOCAL_SAVED
    UI->>BGS: Submit refresh/process requests
    UI->>TRANS: Enqueue file-backed upload with operation ID
    A->>UI: Khóa máy/rời app
    Note over UI,BGS: iOS có thể suspend, scheduling không cố định
    TRANS->>API: HTTP(S) transfer khi hệ thống cho phép
    API-->>TRANS: Response / timeout
    TRANS-->>DB: Restore mapping, reconcile remote outcome
    DB-->>UI: CONFIRMED chỉ sau canonical ACK
    Note over UI: Khi user mở app, đọc DB và reconcile
~~~

### 35.4. Hai luồng lỗi đối nghịch

**Lỗi 1 — upload đã đến server, response bị mất:**

1. Background URLSession báo error hoặc app bị relaunch trước khi callback xử lý xong.
2. DB giữ operation P-17 ở REMOTE_UNKNOWN.
3. Worker query trạng thái P-17 hoặc replay cùng key theo API contract.
4. Khi server xác nhận record canonical, chuyển CONFIRMED.
5. Không tạo P-18 chỉ để “thử cho chắc”.

**Lỗi 2 — user force quit trước khi OS giao refresh:**

1. Tác vụ refresh có thể không được giao nữa trong điều kiện này.
2. App không báo danh mục đã mới nhất nếu chưa fetch.
3. Khi người dùng chủ động mở app, foreground reconciliation kiểm tra version và pending outbox.
4. Không mất offline draft nhờ persistent storage.

### 35.5. Đổi tài khoản khi transfer còn pending

1. An logout; UI của A bị đóng và image cache A không được hiển thị trong B.
2. Transfer A được cancel/tiếp tục theo business security policy đã định nghĩa.
3. Nếu tiếp tục, credential phải thuộc đúng A và còn được phép theo policy; không dùng token B.
4. Nếu unknown, lưu outcome cần reconciliation, không xóa file A ngay.
5. Bình login B/Y, chỉ thấy jobs/samples thuộc B/Y.
6. Backend kiểm tra quyền report bất kể URLSession task có được hệ thống cho chạy hay không.

## 36. Ma trận 60 ca kiểm thử

| Mã | Ca kiểm thử | Kết quả kỳ vọng |
| --- | --- | --- |
| **BG01** | App vào background khi Timer còn chạy | Không coi Timer là cơ chế đánh thức tin cậy |
| **BG02** | Scene inactive nhưng app còn scene active | Không nhầm scene với toàn process |
| **BG03** | BGTaskScheduler ID không có trong plist | Registration/submit lỗi được phát hiện |
| **BG04** | Đăng ký cùng identifier hai lần | Thiết kế loại bỏ duplicate registration |
| **BG05** | Register trong SwiftUI body | Test architecture phát hiện antipattern |
| **BG06** | Register sau app launch thay vì bootstrap | Đưa về đúng lifecycle registration |
| **BG07** | Submit BGAppRefreshTask thành công | Không hiển thị đã chạy hoặc đã sync |
| **BG08** | earliestBeginDate = 09:00 | Không hứa handler chạy lúc 09:00 |
| **BG09** | Refresh không có data mới | Hoàn thành batch đúng, có thể no-data |
| **BG10** | Refresh bị giao sau nhiều giờ | Vẫn dùng đúng cursor và không mất dữ liệu |
| **BG11** | BGProcessing cần network | Chọn requiresNetworkConnectivity đúng |
| **BG12** | BGProcessing cần sạc | requiresExternalPower được chọn có chủ đích |
| **BG13** | BGProcessing không được giao | Local queue vẫn tồn tại |
| **BG14** | Processing batch còn dở khi expiration | Checkpoint và retry theo policy |
| **BG15** | Handler quên setTaskCompleted | Test phát hiện completion thiếu |
| **BG16** | Expiration và success callback đồng thời | setTaskCompleted đúng một lần |
| **BG17** | Task.cancel nhưng I/O vẫn ghi vào DB | Guard generation/owner và cooperative cancellation |
| **BG18** | Job quá lớn, không chia batch | Checkpoint từng đơn vị |
| **BG19** | Job RUNNING khi process bị kill | Lease recovery, không kẹt mãi |
| **BG20** | beginBackgroundTask không end | Test phát hiện assertion leak |
| **BG21** | beginBackgroundTask trả invalid | Có fallback/recovery |
| **BG22** | UIKit expiration trước khi local save xong | Save partial an toàn, checkpoint |
| **BG23** | Dùng beginBackgroundTask để poll liên tục | Thiết kế bị từ chối |
| **BG24** | iOS 26+ user bấm export | ContinuedProcessingTask phù hợp nếu đủ điều kiện |
| **BG25** | iOS cũ không hỗ trợ continued processing | Fallback kiểm tra availability |
| **BG26** | Continued task không có progress | Bổ sung progress/user cancel |
| **BG27** | Continued task dùng GPU nền | Kiểm tra supportedResources/entitlement |
| **BG28** | Continued task queue/fail khi resource thiếu | Xử lý accepted/queued/rejected rõ |
| **BG29** | Continued request không do user khởi tạo | Không lạm dụng cơ chế |
| **BG30** | Background URLSession dùng Data body lớn | Chuyển sang file-backed upload |
| **BG31** | Background session identifier thay sau relaunch | Dùng stable ID để reconnect |
| **BG32** | App OS-terminated khi transfer đang chạy | Recreate session và nhận events theo contract |
| **BG33** | User force quit khi background transfer | Không hứa auto relaunch/tiếp tục |
| **BG34** | Mapping taskIdentifier không persist | Test fail, không gán đúng operation |
| **BG35** | Gọi resume trước khi mapping DB commit | Tránh race mất mapping |
| **BG36** | URLSession transfer hoàn thành bytes | Chưa nói business CONFIRMED |
| **BG37** | Server trả HTTP 202 | Chờ canonical finalization |
| **BG38** | Server đã commit nhưng callback timeout | Reconcile cùng stable operation ID |
| **BG39** | URLSession background event handler gọi quá sớm | Chờ didFinishEvents đúng thời điểm |
| **BG40** | Nhiều upload transfers độc lập | Không tạo vô số background sessions |
| **BG41** | Silent push đến và chỉ có version hint | Fetch delta theo cursor |
| **BG42** | 20 silent pushes nhưng chỉ nhận một | Vẫn có reconciliation đúng |
| **BG43** | APNs background header/payload sai | Test cấu hình thất bại rõ |
| **BG44** | Background notification bị throttle | Không mất business state |
| **BG45** | User tắt Background App Refresh | UI nêu pending, foreground sync hoạt động |
| **BG46** | Low Power Mode/thermal pressure | Không kỳ vọng chạy đúng giờ |
| **BG47** | Device khóa, file protection không đọc được | Hoãn an toàn, không hạ cấp bảo mật |
| **BG48** | Keychain token inaccessible | Dừng/hoãn, không dùng token khác |
| **BG49** | Account A logout/B login, job A còn chờ | Không dùng token B cho A |
| **BG50** | UI B nhận callback background A | Không lộ báo cáo/ảnh A |
| **BG51** | Backend 403 dù network transfer tốt | Không đánh dấu synced |
| **BG52** | App kill sau file rename trước DB commit | Recover orphan journal đúng |
| **BG53** | Outbox có duplicate claim bởi foreground/BG | Lease/single-flight/idempotency |
| **BG54** | Pending job user chủ động cancel | Phân biệt cancel từ task status |
| **BG55** | Cancel BGTask request chưa chạy | Không suy rằng operation DB cũng bị xóa |
| **BG56** | Notification scheduled đúng 09:00 | Không nhầm notification với CPU job |
| **BG57** | Widget timeline refresh | Không dùng widget làm cron |
| **BG58** | Background audio giả để chạy upload | Vi phạm kiến trúc/policy |
| **BG59** | Xcode simulate task launch thành công | Không tuyên bố lịch thực tế được bảo đảm |
| **BG60** | Trên máy thật không bao giờ nhận callback thử nghiệm | App vẫn hoạt động khi foreground và giữ pending |

### 36.1. Bộ thử và phương pháp

**Unit tests:** scheduler decision tree, pending operation reducer, lease expiry, idempotency key, completion gate, account isolation.

**Integration:** BGTask handler với fake repository và injected cancellation, URLSession mapping, file staging + DB, server 202/403/unknown outcome.

**Device testing:** các thế hệ iPhone/iPad hỗ trợ, iOS phiên bản cũ và mới, sạc/không sạc, Low Power Mode, network gián đoạn, khóa máy, background refresh bị hạn chế.

**Fault injection:** handler expiration, process death, server response lost, protected file unavailable, token expiry, user force quit, callback đến sau logout.

**Privacy/accessibility:** Không log credentials, có thông điệp “chưa đồng bộ” được VoiceOver đọc, không thông báo tiến độ vô hạn khi OS không chạy.

## 37. Bài tập thực hành

### 37.1. Đề bài

Bạn đang triển khai FieldReports trên iOS. Nhân viên An có báo cáo R-104 thuộc A/X, bao gồm 10 ảnh, video 120 MB và 20 metadata changes; tất cả được local-saved khi offline. Backend cập nhật danh mục dự án thỉnh thoảng, và An có thể bấm “Kết xuất video” rồi khóa máy. App có thể bị system-terminated hoặc user force quit. Một ngày sau Bình dùng B/Y trên cùng thiết bị.

Thiết kế lỗi hiện có:

~~~text
onAppEnterBackground:
    Timer.every(30 seconds) { uploadAll() }
    beginBackgroundTask() // never end

onSubmitReport:
    BGAppRefreshTaskRequest(earliestBeginDate: now + 1 min)
    ui.markSynced()

onUpload:
    data = readEntireVideoToData()
    URLSession.shared.upload(data, token: currentUser.token)

onPush:
    assumeEverySilentPushDelivered()
    incrementReportVersionByOne()

onLogout:
    keepAllCallbacks()
    currentToken = tokenOfNextUser
~~~

### 37.2. Yêu cầu

1. Liệt kê ít nhất **15 lỗi** của thiết kế cũ.
2. Lập bảng chọn mechanism cho local save, catalog refresh, image maintenance, video upload và user-initiated export.
3. Giải thích earliestBeginDate, scheduling không bảo đảm và force quit.
4. Viết snippet Info.plist và registration cho BGAppRefreshTask/BGProcessingTask.
5. Viết submit requests với điều kiện phù hợp và không phát sinh duplicate tasks.
6. Viết BGTask lifecycle với expirationHandler, checkpoint và one-shot completion.
7. Trình bày beginBackgroundTask với begin/end tương ứng.
8. Thiết kế background URLSession fromFile, session identifier và delegate mapping.
9. Phân biệt system termination với user force quit đối với relaunch/transfer.
10. Nêu khi nào dùng BGContinuedProcessingTask iOS 26+ và fallback khi không hỗ trợ.
11. Mô tả silent push như version hint thay vì guaranteed queue item.
12. Vẽ state machine cho outbox với REMOTE_UNKNOWN.
13. Thiết kế lease để foreground và background worker không claim trùng.
14. Kiểm soát token/account trong tình huống An logout/Bình login.
15. Xử lý protected data unavailable khi thiết bị khóa.
16. Tạo test plan tối thiểu **25 ca** từ BG01–BG60, có expiration, offline, force quit, 202/403 và process death.
17. Đề xuất telemetry không ghi secrets và release gates có thể đo.
18. Giải thích vì sao không thể hứa server nhận video trước một deadline khi phone offline.

### 37.3. Mẫu nộp

~~~text
A. Mechanism selection
   workflow, urgency, system API, prerequisites,
   fallback, OS/version requirements

B. Persistent state design
   operationID, owner, source file, state,
   retry, lease, taskIdentifier, canonical ACK

C. Execution traces
   register → submit → actual OS launch
   expiration → checkpoint → completion
   URLSession relaunch → reconcile

D. Test report
   BGxx, setup, injected event,
   expected outcome, observed outcome, verdict

E. Release decision
   permissions/capabilities, correctness under no-launch,
   cancellation, account isolation, data protection
~~~

### 37.4. Tự đối chiếu

<details>
<summary>Mở sau khi làm bài</summary>

**Bộ chọn:** Refresh nhỏ → BGAppRefreshTask. Maintenance có thể trì hoãn → BGProcessingTask. Upload file dài → background URLSession. Local save ngắn đang dang dở → beginBackgroundTask với end. Export dài do người dùng bấm → BGContinuedProcessingTask trên phiên bản hỗ trợ.

**Scheduler:** earliestBeginDate chỉ là ngày sớm nhất. Không cron và không chắc được đánh thức. Register một lần từ app startup, submit có xử lý lỗi.

**Work correctness:** Persistent outbox + operation ID ổn định, expiration handler, checkpoint, completion một lần. URLSession delegate mapping và re-association sau OS termination. User force quit không giống system termination.

**Security:** Account A/X không tự đổi thành B/Y; token/file protection có thể khiến worker phải hoãn. Backend AuthZ và canonical ACK là điều kiện SYNCED.

**Tests:** Kiểm tra kịch bản không bao giờ được scheduler giao task; foreground reconciliation phải làm cho report vẫn khôi phục được.

</details>

## 38. Checklist trước khi phát hành

- [ ] Mỗi tác vụ có urgency, expected duration và fallback rõ ràng.
- [ ] Không dùng Timer/Swift Task.sleep làm giải pháp đánh thức nền.
- [ ] Không hứa BGTaskScheduler chạy đúng thời điểm.
- [ ] BGAppRefreshTask dành cho refresh ngắn thực sự.
- [ ] BGProcessingTask có bounded work và checkpoint.
- [ ] BGContinuedProcessingTask chỉ cho user-initiated foreground job phù hợp/OS hỗ trợ.
- [ ] Có availability fallback khi iOS phiên bản cũ.
- [ ] Continuous progress trung thực và hỗ trợ user cancel.
- [ ] Background GPU resources được kiểm tra cùng entitlement khi cần.
- [ ] Info.plist permitted identifiers chính xác với register/submit.
- [ ] UIBackgroundModes chỉ khai báo khi có use case thật.
- [ ] Register launch handler một lần trong app bootstrap.
- [ ] Không register BGTask trong SwiftUI View/body.
- [ ] Submit errors được phân loại và không làm mất durable intent.
- [ ] earliestBeginDate không được coi là SLA.
- [ ] Pending task requests được coalesce khi phù hợp.
- [ ] Handler có expiration, cooperative cancellation và checkpoint.
- [ ] setTaskCompleted chỉ được gọi một lần cho mỗi BGTask.
- [ ] Không có infinite loops/unbounded background jobs.
- [ ] UIKit beginBackgroundTask luôn có end và expiration cleanup.
- [ ] Không dùng beginBackgroundTask thay transfer dài.
- [ ] Background URLSession dùng stable session identifier.
- [ ] File upload dùng fromFile, không Data in-memory dài.
- [ ] Persist URLSession taskIdentifier → operation mapping trước resume.
- [ ] URLSession delegate được khôi phục đúng khi OS relaunch.
- [ ] Background URLSession completion handler được gọi đúng thời điểm.
- [ ] Không hứa auto relaunch/transfer khi user force quit.
- [ ] Background remote notification không được coi là guaranteed delivery.
- [ ] Silent push chỉ là hint; có cursor/version fetch.
- [ ] Không lạm dụng audio/location/Bluetooth background modes để giữ app chạy.
- [ ] Widget/Live Activity/local notification không bị nhầm với CPU scheduling.
- [ ] Local outbox là source of truth của công việc chưa hoàn tất.
- [ ] Foreground và background workers dùng chung operation state.
- [ ] Có lease/single-flight để tránh hai worker gửi trùng.
- [ ] HTTP retry dùng stable idempotency identity theo contract.
- [ ] Remote unknown outcome được reconcile, không tạo record trùng.
- [ ] Server AuthN/AuthZ được thực thi khi upload.
- [ ] UI chỉ báo SYNCED/CONFIRMED sau canonical server ACK.
- [ ] Account/tenant/report owner bất biến qua callback.
- [ ] Logout A/login B không dùng token B gửi attachment A.
- [ ] Protected files/Keychain unavailable được hoãn an toàn.
- [ ] Không tự giảm bảo vệ dữ liệu để “tăng tỉ lệ sync”.
- [ ] BGTask debug simulation không được coi là schedule guarantee.
- [ ] Có test iOS trên thiết bị thật và nhiều điều kiện nguồn/mạng.
- [ ] Có test system termination khác force quit.
- [ ] Có test không được giao BGTask trong thời gian dài.
- [ ] Có test expiration ở từng điểm transaction.
- [ ] Có test response lost sau server commit và HTTP 202/403.
- [ ] Có test app relaunch/URLSession delegate re-association.
- [ ] Có test account switch và data leakage.
- [ ] Có telemetry duration/outcome/pending age không chứa PII.
- [ ] Có user-facing trạng thái pending/offline/unknown dễ hiểu.
- [ ] Release gate chặn false ACK, lost local draft, double send và cross-tenant leak.

## 39. Tài liệu tham khảo

Những liên kết dưới đây thuộc tài liệu Apple chính thức và các nguồn tham khảo liên quan. API/availability/capability có thể thay đổi theo Xcode và iOS SDK; kiểm tra deployment target và build configuration trước khi dùng mã trong sản phẩm.

1. [Apple — Background Tasks framework](https://developer.apple.com/documentation/backgroundtasks).
2. [Apple — Choosing background strategies for your app](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app).
3. [Apple — BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler).
4. [Apple — BGTaskScheduler register](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler/register(fortaskwithidentifier:using:launchhandler:)).
5. [Apple — BGTaskScheduler submit](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler/submit(_:)).
6. [Apple — BGTaskRequest earliestBeginDate](https://developer.apple.com/documentation/backgroundtasks/bgtaskrequest/earliestbegindate).
7. [Apple — BGAppRefreshTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgapprefreshtaskrequest).
8. [Apple — BGAppRefreshTask](https://developer.apple.com/documentation/backgroundtasks/bgapprefreshtask).
9. [Apple — BGProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtaskrequest).
10. [Apple — BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask).
11. [Apple — BGTask expirationHandler](https://developer.apple.com/documentation/backgroundtasks/bgtask/expirationhandler).
12. [Apple — BGTask setTaskCompleted](https://developer.apple.com/documentation/backgroundtasks/bgtask/settaskcompleted(success:)).
13. [Apple — Starting and terminating tasks during development](https://developer.apple.com/documentation/backgroundtasks/starting-and-terminating-tasks-during-development).
14. [Apple — BGContinuedProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgcontinuedprocessingtask).
15. [Apple — BGContinuedProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgcontinuedprocessingtaskrequest).
16. [Apple — Performing long-running tasks on iOS and iPadOS](https://developer.apple.com/documentation/backgroundtasks/performing-long-running-tasks-on-ios-and-ipados).
17. [Apple — BGTaskScheduler supportedResources](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler/supportedresources).
18. [Apple — WWDC25 Finish tasks in the background](https://developer.apple.com/videos/play/wwdc2025/227/).
19. [Apple — Extending your app's background execution time](https://developer.apple.com/documentation/uikit/extending-your-app-s-background-execution-time).
20. [Apple — UIApplication beginBackgroundTask](https://developer.apple.com/documentation/uikit/uiapplication/beginbackgroundtask(expirationhandler:)).
21. [Apple — UIApplication backgroundTimeRemaining](https://developer.apple.com/documentation/uikit/uiapplication/backgroundtimeremaining).
22. [Apple — URLSessionConfiguration background](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)).
23. [Apple — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
24. [Apple — URLSession delegates](https://developer.apple.com/documentation/foundation/urlsessiondelegate).
25. [Apple — URLSessionTaskDelegate](https://developer.apple.com/documentation/foundation/urlsessiontaskdelegate).
26. [Apple — URLSession didFinishEvents](https://developer.apple.com/documentation/foundation/urlsessiondelegate/urlsessiondidfinishevents(forbackgroundurlsession:)).
27. [Apple — UIApplicationDelegate background URLSession events](https://developer.apple.com/documentation/uikit/uiapplicationdelegate/application(_:handleeventsforbackgroundurlsession:completionhandler:)).
28. [Apple — Pushing background updates to your app](https://developer.apple.com/documentation/usernotifications/pushing-background-updates-to-your-app).
29. [Apple — Registering for remote notifications](https://developer.apple.com/documentation/usernotifications/registering-your-app-with-apns).
30. [Apple — Configuring background execution modes](https://developer.apple.com/documentation/xcode/configuring-background-execution-modes).
31. [Apple — Handling location updates in the background](https://developer.apple.com/documentation/corelocation/handling-location-updates-in-the-background).
32. [Apple — Core Bluetooth background processing](https://developer.apple.com/library/archive/documentation/NetworkingInternetWeb/Conceptual/CoreBluetooth_concepts/CoreBluetoothBackgroundProcessing/CoreBluetoothBackgroundProcessing.html).
33. [Apple — Background URLSession sessionSendsLaunchEvents](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/sessionsendslaunchevents).
34. [Apple — Background URLSession isDiscretionary](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/isdiscretionary).
35. [Apple — Data Protection](https://developer.apple.com/documentation/security/protecting-files-using-data-protection).
36. [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain-services).
37. [Apple — URLSession uploadTask(fromFile:)](https://developer.apple.com/documentation/foundation/urlsession/uploadtask(with:fromfile:)).
38. [Apple — Monitoring network conditions](https://developer.apple.com/documentation/network/nwpathmonitor).
39. [Apple — Instruments](https://developer.apple.com/tutorials/instruments).
40. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
41. [OWASP MASVS — Platform Interaction](https://mas.owasp.org/MASVS/07-MASVS-PLATFORM/).

## 40. Tổng kết: chọn cơ chế theo kết quả, không theo tên API

**BGAppRefreshTask** là cơ chế cho refresh nhỏ, được OS điều phối. **BGProcessingTask** dùng cho xử lý dài hơn có thể hoãn. **BGContinuedProcessingTask** trên phiên bản iOS hỗ trợ dành cho tác vụ dài **do người dùng khởi tạo trong foreground**, có progress/cancel và vẫn chịu resource constraints. **beginBackgroundTask** chỉ xin thêm một khoảng thời gian hữu hạn để kết thúc công việc đang làm. **Background URLSession** là lựa chọn đúng cho HTTP(S) file transfers lâu khi app suspend. **Silent push** và domain-specific background modes phục vụ những sự kiện/use cases riêng, không biến iOS thành hệ thống cron tự do.

Điểm chung của mọi cơ chế là **không thay thế local durable state và business correctness**. Một ứng dụng đáng tin phải biết công việc nào thuộc account nào, file nào đã lưu, network outcome nào còn chưa rõ và server đã xác nhận gì. Khi iOS không chạy background task, FieldReports vẫn phải giữ bản nháp và tiếp tục an toàn khi người dùng mở app trở lại.
