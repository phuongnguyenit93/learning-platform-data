# Truyền đạt trạng thái chờ mà không hứa thời điểm chạy không được bảo đảm

> **Chương:** Tác vụ nền  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; sử dụng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng khi phù hợp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **dữ liệu đã lưu vào thiết bị**, **tác vụ đã được xếp lịch**, **đang đủ điều kiện chạy**, **đang thực thi**, **đã truyền dữ liệu**, **đã được máy chủ xác nhận** và **đã hoàn tất nghiệp vụ**.
2. Giải thích tại sao **WorkManager trên Android** và **BGTaskScheduler trên iOS** cung cấp cơ chế thực thi theo cơ hội/điều kiện, **không hứa thời điểm chính xác**; không coi thời điểm sớm nhất được phép chạy là ETA.
3. Viết microcopy tiếng Việt trung thực khi chờ mạng, chờ hệ thống, bị gián đoạn, đang thử lại, cần đăng nhập hoặc bị máy chủ từ chối.
4. Thiết kế máy trạng thái kết hợp **outbox nghiệp vụ** với **scheduler OS**, không đồng nhất WorkInfo hoặc BGTask request với server acknowledgment.
5. Dùng WorkManager `Constraints`, `WorkInfo`, `CoroutineWorker`, `Result.retry()`, backoff và unique work theo đúng vòng đời Android.
6. Biết cách sử dụng iOS `BGTaskScheduler`, `BGAppRefreshTask`, `BGProcessingTask`, expiration handler và `URLSession` background transfers theo khả năng/giới hạn từng API.
7. Xử lý Doze, App Standby, battery/data restrictions, quyền thông báo, force-quit và background-task expiration mà không tạo lời hứa sai.
8. Phân biệt thao tác **Thử ngay**, **Dừng thử gửi**, **Hủy bản nháp** và **Xóa dữ liệu**; hạn chế race khi hủy một tác vụ có thể đã tới server.
9. Bảo đảm idempotency, isolation giữa các tài khoản và cập nhật trạng thái nhất quán khi process bị kill hoặc ứng dụng khởi động lại.
10. Viết và kiểm thử thông báo trạng thái dựa trên dữ kiện thật, đặc biệt khi không có đủ bằng chứng để giải thích vì sao tác vụ chưa chạy.

## 1. Tình huống: lưu phiếu bảo trì khi mất mạng

Nhân viên bảo trì hoàn thành phiếu **#42** trên điện thoại rồi bấm **Lưu và gửi**. Cơ sở dữ liệu cục bộ ghi nhận thành công, nhưng thiết bị mất mạng và hệ điều hành chưa cấp lượt thực thi nền. Ba dòng chữ có thể xuất hiện:

~~~text
A. "Đã gửi phiếu #42 thành công."
B. "Sẽ tự gửi lúc 09:00, bạn không cần kiểm tra lại."
C. "Đã lưu trên thiết bị. Phiếu đang chờ gửi.
    Ứng dụng sẽ thử gửi khi có điều kiện; bạn có thể
    mở lại để xem trạng thái hoặc chọn Thử ngay."
~~~

**C sai ít nhất về kỳ vọng** vì nó không giả vờ đã có server ack, không hứa giờ chạy và cho người dùng hành động cụ thể. Tuy vậy, câu C chỉ được dùng khi app **thật sự đã commit bản nháp local và thiết lập cơ chế có thể thử gửi lại**. Nếu ghi local thất bại, phải nói **Chưa lưu được**.

### Hai mục tiêu cùng quan trọng

- **Tin cậy kỹ thuật:** dữ liệu không mất và có cơ chế thử gửi lại đúng lúc được phép.
- **Tin cậy thông tin:** trạng thái hiển thị phản ánh đúng sự kiện đã quan sát, không dựa vào mong muốn của sản phẩm.

Một ứng dụng có thể lên lịch rất tốt nhưng vẫn tạo trải nghiệm sai nếu nói **“Đã đồng bộ”** ngay khi WorkManager chuyển sang ENQUEUED.

## 2. Sáu tầng xác nhận không được trộn lẫn

| Tầng | Sự kiện đã xảy ra | Điều được phép nói | Điều chưa được phép nói |
|---|---|---|---|
| **T0 — Intent** | User bấm Gửi | Đang lưu/chuẩn bị gửi | Đã lưu hoặc đã gửi |
| **T1 — Local commit** | Transaction local thành công | Đã lưu trên thiết bị | Đã đến server |
| **T2 — Scheduled** | Scheduler chấp nhận yêu cầu | Đã đưa vào hàng đợi chờ thực hiện | Chắc chắn bắt đầu lúc X |
| **T3 — Running** | Worker/handler thật sự được gọi | Đang thử gửi/xử lý | Máy chủ đã chấp nhận |
| **T4 — Network transfer** | HTTP bytes đã gửi hoặc server có response | Đã truyền dữ liệu/đang xác minh kết quả, theo contract | Mutation đã commit nếu chưa có ack |
| **T5 — Server commit** | Backend xác nhận mutation, version/receipt hợp lệ | Đã đồng bộ/đã gửi thành công | Tất cả hệ thống downstream đã xử lý nếu không có bằng chứng |
| **T6 — Business final** | Nghiệp vụ xét duyệt/hoàn tất theo contract | Phiếu đã được duyệt/hoàn tất | Không đồng nhất với chỉ upload thành công |

Đây là **mô hình nghiệp vụ của bài**, không phải sáu trạng thái được Android/iOS SDK cung cấp sẵn.

Ví dụ server trả `202 Accepted` có thể chỉ là **đã tiếp nhận để xử lý**, chưa phải business completion. Với `200/201`, vẫn phải đọc **hợp đồng API**, operation receipt và revision; không gán thành công chỉ bằng HTTP code khi ứng dụng còn cần xác nhận kết quả.

## 3. Vì sao "đã lên lịch" không phải "sẽ chạy lúc ..."

Hệ điều hành kiểm soát thời điểm cấp CPU, mạng, radio và thời lượng background execution dựa vào:

- Thiết bị đang sạc hay dùng pin.
- Mạng sẵn sàng, có metered hay roaming.
- Doze/App Standby, Data Saver, Low Power Mode.
- App đang foreground, background, suspended hoặc bị người dùng đóng.
- Pin, nhiệt, bộ nhớ và quota/công việc của những ứng dụng khác.
- Các constraints của tác vụ, ưu tiên và lịch tối ưu hoá riêng của OS.
- Permission/capability/OS version, target SDK, chính sách OEM hoặc quản trị thiết bị.
- Thời gian tối thiểu và retry/backoff do ứng dụng cấu hình.

### Android

WorkManager được thiết kế cho **công việc cần bền vững**, nhưng việc đáp ứng constraints và initial delay chỉ khiến tác vụ **đủ điều kiện được xét chạy**; OS có thể trì hoãn. `WorkInfo.nextScheduleTimeMillis` trên phiên bản hỗ trợ là **mốc đủ điều kiện sớm nhất**, không phải thời điểm bắt đầu thực tế.

### iOS

`BGTaskRequest.earliestBeginDate` nói hệ thống **không nên bắt đầu trước mốc đó**. Apple nêu rõ **không bảo đảm sẽ khởi chạy đúng tại mốc này**. BGTaskScheduler có thể thực thi muộn nhiều giờ hoặc không có lượt phù hợp trong cửa sổ mà người dùng kỳ vọng.

### Kết luận thiết kế

**Không hiển thị ETA hoặc countdown dựa trên `initialDelay`, `nextScheduleTimeMillis`, `earliestBeginDate`, periodic interval hay retry backoff như thể đó là lịch chạy được cam kết.**

Nếu một sản phẩm cần **đúng 09:00** để xử lý quy định/đơn hàng, thiết kế backend scheduler đáng tin cậy hoặc workflow có xác nhận từ server; **đừng giao SLA đúng giờ cho một app mobile có thể bị suspended**.

## 4. Hai máy trạng thái: scheduler và outbox

### State của scheduler

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ENQUEUED: Scheduler chấp nhận
    ENQUEUED --> RUNNING: OS cấp lượt chạy
    ENQUEUED --> WAITING: Constraints chưa đáp ứng hoặc chưa được cấp slot
    WAITING --> RUNNING: Được cấp slot
    RUNNING --> ENQUEUED: Retry / cần lượt sau
    RUNNING --> SUCCEEDED: Worker thành công
    RUNNING --> FAILED: Worker trả lỗi cuối
    ENQUEUED --> CANCELLED: Hủy scheduling
    RUNNING --> CANCELLED: Yêu cầu hủy
~~~

Đây là **sơ đồ khái niệm gộp hai nền tảng**; WorkManager thực tế có các state `ENQUEUED`, `RUNNING`, `BLOCKED` (work chain), `SUCCEEDED`, `FAILED`, `CANCELLED`, **không có** state `WAITING` riêng để biết chắc lý do. iOS BGTaskScheduler **không cung cấp WorkInfo tương đương** để truy vấn đầy đủ tiến độ và thời điểm chạy cho từng outbox operation.

### State nghiệp vụ của phiếu

~~~mermaid
stateDiagram-v2
    [*] --> LOCAL_DRAFT
    LOCAL_DRAFT --> PENDING_UPLOAD: User chọn gửi và local commit
    PENDING_UPLOAD --> SENDING: Có phiên thử gửi hợp lệ
    SENDING --> SERVER_CONFIRMED: Server ack mutation
    SENDING --> PENDING_UPLOAD: Network/5xx transient và retry hợp lệ
    SENDING --> REJECTED: Server 403/422 terminal theo contract
    SENDING --> NEEDS_REVIEW: 409 conflict hoặc ack không chắc chắn
    PENDING_UPLOAD --> HELD: User tạm ngừng thử gửi
    HELD --> PENDING_UPLOAD: User tiếp tục
    REJECTED --> PENDING_UPLOAD: Sửa lỗi/được cấp quyền và gửi lại có chủ đích
~~~

**Một phiếu có thể là PENDING_UPLOAD trong lúc WorkManager đang ENQUEUED, iOS mới submit BGTask, hoặc chưa được OS gọi.** Khi worker thật sự chạy, chưa có nghĩa phiếu chuyển ngay thành SERVER_CONFIRMED.

## 5. Lựa chọn thuật ngữ theo mức bằng chứng

| Dòng chữ UI | Điều kiện tối thiểu để nói | Nếu chưa có bằng chứng |
|---|---|---|
| **Đang lưu...** | Local transaction đang thực hiện | Chưa nói đã lưu |
| **Đã lưu trên thiết bị** | Durable local commit thành công | Nói Chưa lưu được |
| **Chờ gửi** | Outbox pending và đã ghi trạng thái | Không nói Đã gửi |
| **Chờ có mạng phù hợp** | Có bằng chứng network constraint/thiết bị offline | Dùng “Chờ thử gửi” nếu nguyên nhân chưa rõ |
| **Chờ hệ thống cho phép chạy** | Đã submit/scheduler nhận, chưa có lượt chạy; không khẳng định một nguyên nhân riêng | “Đang chờ thử gửi” trung tính |
| **Đang thử gửi** | Đã bắt đầu một upload attempt thật sự | Không nói đang gửi chỉ vì ENQUEUED |
| **Sẽ thử lại** | Có retry policy và operation chưa bị hủy/chặn | “Có thể thử lại” nếu chưa schedule |
| **Cần đăng nhập lại** | Có kết quả auth/credential rõ ràng | Không suy từ DNS timeout |
| **Không có quyền gửi phiếu** | Server trả authorization rejection theo contract | Không nói OS không cho mạng |
| **Đã gửi thành công** | Backend ack mutation đúng operation | Không suy từ progress 100% bytes |
| **Đã hoàn tất nghiệp vụ** | Backend xác nhận trạng thái final | Không suy từ 202 Accepted |

**Nếu không phân biệt được “chờ mạng” và “chờ quota/pin”, đừng đoán.** Sự trung thực tốt hơn một lời giải thích chi tiết nhưng sai.

## 6. "Đang chờ" không nhất thiết có một lý do duy nhất

Một operation có thể chờ đồng thời vì:

1. Chưa có mạng đạt constraints.
2. Backoff còn hiệu lực sau lần thất bại.
3. Work chain có prerequisite chưa hoàn thành.
4. OS chưa cấp lượt chạy dù constraints đã đáp ứng.
5. User đang tạm dừng sync.
6. Phiên đăng nhập không hợp lệ, cần xác minh quyền.
7. Tệp đính kèm chưa finalize hoặc local key chưa truy cập được.
8. Quota công việc expedited/long-running bị hạn chế.
9. App chưa được khởi động lại để khôi phục một workflow không bền vững.
10. Nội dung đang chờ người dùng giải quyết conflict hoặc chọn bản nào giữ.

**Không có một API công khai ổn định cho app biết chính xác toàn bộ lý do scheduler chưa chạy.** Có thể quan sát một vài constraints/local evidence; những phần còn lại nên dùng nhãn chung và offer refresh/retry khi hợp lệ.

### Gợi ý chọn nhãn ưu tiên

- Nếu **cần thao tác user** (403, conflict, sửa file): ưu tiên hiển thị cần hành động, không spinner.
- Nếu **user đã pause**: hiển thị Đã tạm dừng, không ghi Chờ hệ thống.
- Nếu **network thật sự offline** và operation cần network: có thể ghi Chờ kết nối.
- Nếu chỉ biết WorkInfo.ENQUEUED/ BGTask đã submit: ghi Chờ xử lý.
- Nếu đang RUNNING/handler chạy và request network thực sự bắt đầu: ghi Đang gửi.
- Nếu server ack: ghi Đã đồng bộ.

## 7. UX copy: tuyệt đối không dùng lời hứa thời điểm thiếu cơ sở

| Tránh | Lý do | Viết lại |
|---|---|---|
| “Sẽ đồng bộ lúc 09:00” | OS không cấp SLA phút/giờ | “Đang chờ gửi. Thời điểm xử lý phụ thuộc hệ thống và kết nối.” |
| “Sau 15 phút sẽ cập nhật” | Periodic interval không phải giờ chạy cố định | “Ứng dụng kiểm tra cập nhật theo lịch nền khi hệ thống cho phép.” |
| “Còn 2 phút 30 giây” | Countdown từ backoff chỉ là eligible time | “Đang chờ lượt thử tiếp theo.” |
| “Đã gửi” ngay khi enqueue | Chưa có server receipt | “Đã lưu trên thiết bị, đang chờ gửi.” |
| “Mạng ổn, chắc chắn gửi ngay” | OS có quota/Doze và server có thể lỗi | “Đã có mạng. Ứng dụng sẽ thử gửi khi có thể.” |
| “Ứng dụng khác đang giữ CPU nên chưa chạy” | Không có bằng chứng xác định | “Tác vụ chưa được hệ thống bắt đầu.” |
| “Bạn có thể đóng app, chắc chắn hoàn tất ngay cả khi xóa app” | Uninstall/force quit/policy có thể dừng workflow | “Dữ liệu đã lưu trên thiết bị; hãy mở lại để kiểm tra trạng thái.” |
| “Hủy gửi = máy chủ đã xóa” | HTTP có thể đã commit | “Đã yêu cầu dừng gửi; đang kiểm tra kết quả.” |
| “100% uploaded = máy chủ đã duyệt” | Bytes transmitted khác business ack | “Đã tải dữ liệu lên; đang chờ xác nhận.” |
| “Bạn sẽ luôn được thông báo khi xong” | Notification permission/OS delivery có thể bị hạn chế | “Bạn có thể xem trạng thái trong ứng dụng.” |

### Microcopy ngắn cho màn hình danh sách

~~~text
Phiếu #42
Đã lưu trên thiết bị · Chờ gửi
Khi có điều kiện, ứng dụng sẽ thử đồng bộ.
[Thử ngay] [Xem chi tiết]
~~~

`Thử ngay` **phải thật sự gửi yêu cầu chạy ngay** trong điều kiện hợp lệ (foreground network attempt hoặc API user-initiated phù hợp), nhưng vẫn **không được bảo đảm thành công tức thì**. Nút không nên chỉ chạy một animation rồi ngầm không làm gì.

## 8. Khi nào cho người dùng thông tin về thời gian?

Không phải mọi thời gian đều bị cấm hiển thị. Cần phân biệt:

- **Thời điểm sự kiện thực:** “Đã lưu lúc 08:05”, “Lần thử cuối: 08:12”, “Máy chủ xác nhận lúc 08:20” — khi đồng hồ và dữ kiện đáng tin cậy.
- **Thời điểm sớm nhất đủ điều kiện xét chạy:** có thể diễn đạt “Chưa đủ điều kiện thử trước …” **nếu** đúng API và biết rõ giới hạn; tránh dùng ở UX chính như ETA.
- **Thời gian hẹn nghiệp vụ từ server:** ví dụ lịch hẹn thăm khám lúc 14:00 do backend xác nhận, **không** chứng minh background sync chạy trước mốc đó.
- **Thời gian dự đoán:** chỉ nên có nếu app thực sự đo được và gắn nhãn **ước tính, có thể thay đổi**; với BGTaskScheduler/WorkManager deferrable thường **không đủ dữ kiện** để dự báo ETA đáng tin.
- **Deadline nghiệp vụ:** nếu phải gửi trước một hạn chót, app cần nói rõ việc gửi đang chờ và đề xuất người dùng mở app/kết nối/đường thay thế, không che giấu rủi ro.

### Last attempt timestamp

Hiển thị “Lần thử cuối: 08:12” giúp user biết app đã thực sự làm gì, hơn là một countdown giả. Timestamp này phải được ghi **lúc attempt thật sự bắt đầu**, không phải lúc enqueue.

## 9. "Tiến độ" không được giả khi chỉ mới ở hàng đợi

Ba loại tiến độ khác nhau:

| Kiểu | Ví dụ | Ý nghĩa |
|---|---|---|
| **Local preparation** | 3/5 ảnh đã nén/finalize | Chuẩn bị nội dung cục bộ |
| **Network bytes** | 8/10 MB đã upload | Tiến độ truyền bytes, chưa có commit |
| **Business sync** | 2/3 operations có server ack | Số mutation được backend xác nhận |

Không hiển thị **“80% hoàn tất”** nếu chỉ có 80% bytes đã gửi nhưng API yêu cầu server validation cuối cùng. Với payload size không biết, dùng **indeterminate progress** trong khi RUNNING và có bằng chứng network attempt, không gán 0% hoặc 99% giả.

### Progress 100% nhưng UI vẫn chưa được chuyển thành SUCCESS

~~~text
Work RUNNING
  → Upload bytes: 100%
  → Server xử lý và trả response
  → Client kiểm tra operation receipt/version
  → Cập nhật outbox thành SERVER_CONFIRMED
  → UI: Đã đồng bộ
~~~

Nếu request timeout **sau khi bytes đã gửi**, client có thể không biết server đã commit hay chưa. Trạng thái đúng là **Chưa xác minh được kết quả** hoặc pending reconciliation theo contract, **không** tự gửi lại operation mới tạo bản ghi trùng.

## 10. Thiết kế hành động trong trạng thái chờ

- **Thử ngay:** kích hoạt một attempt foreground khi có quyền/kết nối và chưa có attempt cùng operation đang chạy; không vượt OS/background restrictions.
- **Xem bản nháp:** cho người dùng tiếp tục đọc/sửa nội dung cục bộ theo policy; chỉnh sửa có thể tạo revision/operation mới.
- **Dừng thử gửi:** ngăn **những lần gửi tương lai** và yêu cầu hủy attempt hiện tại nếu có thể; không hứa rollback server.
- **Tiếp tục thử gửi:** đưa operation từ HELD về PENDING khi user xác nhận.
- **Xem lỗi:** hiển thị nguyên nhân đã biết, lần thử gần nhất và cách sửa.
- **Đăng nhập lại:** chỉ khi credential/session thực sự cần.
- **Giải quyết xung đột:** khi server trả revision conflict.
- **Xóa bản nháp:** yêu cầu xác nhận với dữ liệu chưa được server lưu; khác với Dừng thử gửi.
- **Kiểm tra lại trạng thái:** đọc DB/server receipt khi có mạng, không chỉ tô lại spinner.

Nút/hành động phải idempotent; double-tap Thử ngay không được tạo hai mutation cùng một operation.

## 11. Notification và in-app status có vai trò khác nhau

**Trong app** là nguồn trình bày trạng thái đáng tin cậy nhất vì có thể đọc DB và đồng bộ với backend khi người dùng mở. **Notification** là đường báo thêm khi OS/permission cho phép, không phải bằng chứng tác vụ nền chắc chắn đã chạy.

Trên Android 13+ (API 33+), quyền `POST_NOTIFICATIONS` có thể cần cho nhiều loại notification. Foreground service/UIDT có quy định notification riêng theo OS/target. Nếu user từ chối quyền thông báo, **local outbox vẫn phải lưu, hoạt động nền được thiết kế riêng và UI vẫn xem trạng thái được**; không trộn từ chối thông báo với quyền mạng.

Trên iOS, UserNotifications authorization/notification delivery cũng khác với **BGTaskScheduler execution**. Cho phép notification không có nghĩa iOS sẽ gọi BGTask đúng giờ; từ chối notification không xóa bản nháp đã commit.

### Thông báo nên dựa trên transition thật

- Có thể thông báo **“Phiếu #42 đã được đồng bộ”** sau khi repository lưu server ack.
- Không phát notification **“Đang đồng bộ”** chỉ từ một BGTask request đã submit.
- Tránh spam cùng một lỗi sau mỗi retry; nhóm/dedupe theo operation.
- Notification khi người dùng đăng xuất không được để lộ dữ liệu của account cũ.
- Không hiển thị signed URL, access token hoặc nội dung phiếu nhạy cảm trên lockscreen ngoài policy.

## 12. Kiến trúc tổng quan: durable outbox + OS scheduler + API

~~~mermaid
flowchart TD
    UI["UI: Đã lưu / Chờ / Đang gửi / Đã xác nhận"] --> REPO["Outbox Repository: durable DB"]
    REPO --> SCHED["Android WorkManager / iOS BGTaskScheduler"]
    SCHED --> EXEC["Worker hoặc BGTask handler được OS cho chạy"]
    EXEC --> REPO
    EXEC --> NET["HTTP API với idempotency key"]
    NET --> SERVER["Backend: receipt/revision"]
    SERVER --> REPO
    REPO --> UI
    REPO --> EVENTS["In-app status + notification khi phù hợp"]
~~~

### Bất biến quan trọng

1. **Local commit trước khi tuyên bố đã lưu.**
2. **Scheduler nhận request** không tự đổi business state sang SENT.
3. **Worker đã chạy** không tự đổi sang CONFIRMED trước backend ack.
4. **Server ack** phải lưu atomically với outbox status trước khi UI báo đã đồng bộ.
5. **Retry** dùng cùng logical operation id và kiểm tra reconciliation nếu kết quả không chắc.
6. **Logout/account switch** không được dùng credentials của B để gửi dữ liệu A.
7. **Process restart** có thể khôi phục trạng thái từ DB; không dựa hoàn toàn vào spinner/biến bộ nhớ.
8. **Hủy** ngăn future attempts, nhưng không hứa xóa mutation đã commit từ xa.
9. **Mọi mốc giờ** trong UI phải có nguồn thực quan sát được, không suy từ OS scheduler.

## 13. Android: WorkManager là scheduler bền vững, không phải đồng hồ hẹn giờ

**Jetpack WorkManager** thường phù hợp với công việc có thể trì hoãn và cần tồn tại qua process death/app restart, ví dụ đồng bộ outbox khi kết nối quay lại.

Khi enqueue, WorkManager lưu thông tin yêu cầu và phối hợp với scheduler của OS. **Mục tiêu là công việc được thực hiện phù hợp constraints trong điều kiện hệ thống cho phép**, không cam kết bắt đầu vào một giây cụ thể.

| Tính chất | Nên kỳ vọng | Không được hứa |
|---|---|---|
| OneTimeWorkRequest | Một đơn vị công việc được lên lịch, có state và retry | Chạy ngay sau enqueue |
| Initial delay | Không đủ điều kiện bắt đầu trước mức delay | Đúng thời điểm delay kết thúc |
| Network constraint | Chỉ chạy khi điều kiện mạng được xem là đáp ứng | Server thực sự truy cập được, request thành công |
| Backoff | Retry đủ điều kiện sau khoảng tối thiểu được tính | Lần retry chạy chính xác sau số giây |
| PeriodicWorkRequest | Công việc lặp với chu kỳ tối thiểu phù hợp API | Cập nhật đúng từng phút, chắc chắn mỗi chu kỳ |
| Expedited work | Được ưu tiên hơn khi còn quota/đủ điều kiện | Bỏ qua mọi restriction và chạy tức thì |
| WorkInfo.RUNNING | Worker đang được thực thi | Đã gửi đủ dữ liệu tới backend |
| WorkInfo.SUCCEEDED | Worker trả success | Mọi operation nghiệp vụ bên trong đã được server chấp nhận |

**WorkInfo của WorkManager là trạng thái thực thi, không thay thế outbox status.** Một worker có thể thành công trong việc phát hiện lỗi 403 và chuyển operation sang `REJECTED`; lúc đó trạng thái WorkManager có thể SUCCEEDED theo thiết kế của worker nhưng phiếu chưa gửi.

## 14. WorkInfo.State: thông điệp nào đi cùng trạng thái nào?

Các trạng thái một lần:

| WorkInfo.State | SDK nói gì | UI cho phiếu đang PENDING phải nói gì? |
|---|---|---|
| `ENQUEUED` | Đã có yêu cầu trong hàng đợi; đợi constraint/backoff/OS | Chờ gửi. Không hứa giờ chạy |
| `RUNNING` | Worker đã được bắt đầu | Đang xử lý/thử gửi nếu attempt thật sự tồn tại |
| `SUCCEEDED` | Worker hoàn thành `Result.success()` | **Kiểm tra outbox**: đã ACK chưa, cần xác minh hay bị từ chối? |
| `FAILED` | Worker trả `Result.failure()` | Trạng thái xử lý thất bại; đọc lỗi/domain state |
| `CANCELLED` | Công việc bị hủy ở scheduler | Đã hủy công việc; không suy rollback backend |
| `BLOCKED` | Work chain đang chờ prerequisite | Chờ bước xử lý trước, không suy lỗi mạng |

**WorkInfo.ENQUEUED không có field chuẩn nào nói chắc “đang đợi pin” hay “đang đợi OS quota” trong mọi trường hợp.** Dựa vào constraints cụ thể, attempt history và thông tin do app thu thập, nhưng không bịa lý do.

### Periodic khác One-time

Periodic work thông thường chuyển giữa `ENQUEUED` và `RUNNING` sau mỗi lần, không phải tác vụ sẽ đi vào `SUCCEEDED` vĩnh viễn sau một chu kỳ. Trong lịch periodic có thể không bao giờ có một thời điểm “đã đồng bộ xong mãi mãi”, vì các lượt kiểm tra sau vẫn cần chạy.

## 15. Android: model outbox bền vững và domain state

Một bảng DB cho thao tác gửi phiếu:

~~~text
OutboxOperation
  operationId       : "op-42-a1"
  accountId         : "worker-A"
  ticketId          : "42"
  draftRevision     : 4
  payloadFileRefs   : ["photo-a1"]
  idempotencyKey    : "op-42-a1"
  state             : PENDING | SENDING | CONFIRMED
                    | RETRYABLE | NEEDS_AUTH | REJECTED
                    | CONFLICT | HELD | UNKNOWN_OUTCOME
  localCommittedAt  : timestamp
  lastAttemptAt     : timestamp? (null khi chưa thử)
  serverReceipt     : string? (chỉ khi có ack)
  serverRevision    : long? (nếu API cung cấp)
  lastProblem       : code? (không chứa token/PII)
  generation        : long (đổi khi account/intent thay đổi)
~~~

**Đây là schema minh họa**, không phải giao diện OS. Nếu sử dụng Room hoặc SwiftData/Core Data/SQLite, giao dịch lưu bản nháp và outbox phải bảo toàn tính nhất quán; nếu commit chỉ một phần thì không nói **“Đã lưu bản nháp và xếp hàng đầy đủ”**.

### Kotlin domain state độc lập WorkManager

~~~kotlin
enum class OutboxState {
    PENDING,
    SENDING,
    CONFIRMED,
    RETRYABLE,
    NEEDS_AUTH,
    REJECTED,
    CONFLICT,
    HELD,
    UNKNOWN_OUTCOME
}

data class OutboxView(
    val operationId: String,
    val state: OutboxState,
    val localCommitted: Boolean,
    val lastAttemptAtMillis: Long?
)

fun headlineFor(row: OutboxView): String {
    if (!row.localCommitted) {
        return "Chưa lưu được trên thiết bị"
    }

    return when (row.state) {
        OutboxState.PENDING ->
            "Đã lưu trên thiết bị · Chờ gửi"
        OutboxState.SENDING ->
            "Đang thử gửi"
        OutboxState.CONFIRMED ->
            "Đã đồng bộ"
        OutboxState.RETRYABLE ->
            "Chưa gửi được · Sẽ thử lại khi có điều kiện"
        OutboxState.NEEDS_AUTH ->
            "Cần đăng nhập lại để tiếp tục"
        OutboxState.REJECTED ->
            "Không có quyền hoặc dữ liệu bị từ chối"
        OutboxState.CONFLICT ->
            "Cần giải quyết thay đổi từ máy chủ"
        OutboxState.HELD ->
            "Đã tạm dừng thử gửi"
        OutboxState.UNKNOWN_OUTCOME ->
            "Đang xác minh kết quả gửi"
    }
}
~~~

Đây là ví dụ về **câu tiêu đề**, chưa đủ để kết luận chi tiết nguyên nhân 403/422: mã lỗi domain phải được lưu riêng và giải thích đúng. Chỉ ghi `RETRYABLE` nếu app thực sự có đường retry hợp lệ; nếu không, chọn **“Có thể thử lại”** và hành động tương ứng.

## 16. Android: enqueue OneTimeWorkRequest có constraint, không ETA

Ví dụ sử dụng WorkManager:

~~~kotlin
import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun enqueueOutboxUpload(
    context: Context,
    accountId: String,
    operationId: String
) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<UploadOutboxWorker>()
        .setInputData(
            workDataOf(
                "account_id" to accountId,
                "operation_id" to operationId
            )
        )
        .setConstraints(constraints)
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .addTag("outbox-upload")
        .build()

    val uniqueName = "upload:$accountId:$operationId"

    WorkManager.getInstance(context)
        .enqueueUniqueWork(
            uniqueName,
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

**Điều kiện:** project phải có dependency `androidx.work:work-runtime-ktx`/WorkManager version tương thích, một `CoroutineWorker` thật tên `UploadOutboxWorker`, repository/database và network permissions. Code chỉ minh họa **khâu scheduling**. `KEEP` tránh một số yêu cầu duplicate với cùng unique work đang còn active; **không thay thế idempotency ở backend** và không bảo đảm tự tạo lại work mới khi một unique work cũ đã terminal mà outbox vẫn pending.

### Những điều builder *không* hứa

- `NetworkType.CONNECTED`: có một kết nối theo đánh giá hệ thống, không đảm bảo DNS/CDN/backend hoạt động.
- Backoff 30 s: khoảng retry đủ điều kiện theo thuật toán, **không phải “sẽ gửi lại sau đúng 30 giây”**.
- `enqueueUniqueWork` được chấp nhận: **không** đồng nghĩa worker đã chạy hoặc HTTP đã được gửi.
- `KEEP`: không phải chính sách quyền tài khoản và không phải idempotency cho server.

### Đừng dùng inputData để truyền payload lớn

WorkManager `Data` dùng cho **metadata nhỏ** (operationId, accountId), không phải ảnh/âm thanh/hàng megabyte. Để attachment trong file/app-private storage có owner và lifetime rõ; worker truy xuất record durable từ DB.

## 17. Kotlin CoroutineWorker: worker result và domain result là khác nhau

Một contract backend giả định để dễ test:

~~~kotlin
sealed interface AttemptOutcome {
    data class Confirmed(
        val serverReceipt: String,
        val serverRevision: Long
    ) : AttemptOutcome

    data object TransientNetworkFailure : AttemptOutcome
    data object NeedsLogin : AttemptOutcome
    data object Forbidden : AttemptOutcome
    data object Conflict : AttemptOutcome
    data object UnknownAfterTimeout : AttemptOutcome
}
~~~

Worker cần có đủ hành động atomic trên DB:

~~~text
doWork(operationId, accountId):
  1. Read durable outbox row.
  2. Guard row.owner == accountId, row not HELD/CONFIRMED.
  3. Guard current authenticated identity == accountId.
  4. Mark SENDING with attemptId and startedAt.
  5. Call backend with same idempotency key as row.
  6. On confirmed ack: transaction store receipt + CONFIRMED.
  7. On 401/invalid auth: store NEEDS_AUTH, stop automatic loop.
  8. On 403: store REJECTED, stop automatic loop.
  9. On 409: store CONFLICT, ask user to resolve.
 10. On network/5xx: store RETRYABLE; Result.retry.
 11. On unknown-after-timeout: reconcile operation receipt;
     do not mint a new mutation ID blindly.
 12. Check cancellation and owner generation before transitions.
~~~

### Skeleton Worker

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class UploadOutboxWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val operationId = inputData.getString("operation_id")
            ?: return Result.failure()

        val accountId = inputData.getString("account_id")
            ?: return Result.failure()

        // Production code:
        // - Đọc repository đã inject qua WorkerFactory/DI.
        // - Guard owner, auth, status và idempotency.
        // - Gọi backend, lưu server receipt bằng transaction.
        // - Chỉ trả retry cho lỗi tạm thời.
        // - Trả success nếu đã phân loại và lưu một lỗi terminal.
        //
        // Không có implementation của backend ở snippet này.
        // Không được trả success giả khi chưa thực hiện attempt.
        throw UnsupportedOperationException(
            "Inject OutboxRepository and implement doWork"
        )
    }
}
~~~

**Cố ý không có worker production giả**: mã nêu rõ các dependency cần triển khai. Không xây `Worker` thực tế bằng việc catch mọi exception rồi trả `Result.success()` vì có thể làm mất cơ hội retry và gây UI báo sai.

### 403 nhưng WorkInfo.SUCCEEDED?

Nếu worker đã **thành công trong việc ghi trạng thái REJECTED vào DB và dừng retry**, nó *có thể* trả `Result.success()` vì chính task quản lý đã hoàn tất, dù operation nghiệp vụ chưa được backend chấp nhận. Vì vậy **UI không được lấy mỗi WorkInfo.SUCCEEDED để hiển thị “Đã gửi”**.

Một thiết kế khác có thể trả `Result.failure()` với 403; dù chọn cách nào, **outbox domain state** vẫn phải nêu đúng nguyên nhân và chính sách re-auth.

## 18. Android: lấy WorkInfo để làm thông tin phụ trợ, không là nguồn chính

Trong UI bạn có thể quan sát `WorkManager.getWorkInfoByIdLiveData(requestId)` qua lifecycle, nhưng việc quyết định **đã đồng bộ** phải đọc repository server receipt/outbox.

Một hàm ánh xạ thuần:

~~~kotlin
import androidx.work.WorkInfo

fun schedulerDescription(info: WorkInfo?): String {
    return when (info?.state) {
        WorkInfo.State.ENQUEUED ->
            "Đã đưa tác vụ vào hàng đợi"
        WorkInfo.State.RUNNING ->
            "Tác vụ nền đang thực thi"
        WorkInfo.State.BLOCKED ->
            "Đang chờ bước phụ thuộc"
        WorkInfo.State.SUCCEEDED ->
            "Lượt xử lý nền đã kết thúc"
        WorkInfo.State.FAILED ->
            "Lượt xử lý nền kết thúc với lỗi"
        WorkInfo.State.CANCELLED ->
            "Yêu cầu xử lý nền đã bị hủy"
        null -> "Chưa có thông tin scheduler"
    }
}
~~~

**Không diễn giải `SUCCEEDED` thành server success** hoặc `CANCELLED` thành server rollback. Trạng thái scheduler có thể đã hoàn thành nhưng repository còn `UNKNOWN_OUTCOME` vì server receipt chưa được xác minh.

### nextScheduleTimeMillis không phải countdown

Trên WorkManager phiên bản có `WorkInfo.nextScheduleTimeMillis`, đó là **mốc xét đủ điều kiện tiếp theo** dựa trên delay/periodic/backoff, không tính hết Doze, quota, work constraints và scheduler OS. Nếu giá trị nằm trong quá khứ, không có nghĩa scheduler “đã thất hứa”; hệ thống có thể chưa cho chạy.

## 19. Android: progress chỉ có khi worker đang thực hiện bước thật

`CoroutineWorker.setProgress(...)`/`setProgressAsync` cho phép phát tiến độ **khi worker thật sự đang chạy**. Dữ liệu progress có thể dùng cho tỉ lệ file đã upload hay số bản ghi đã xử lý.

~~~kotlin
import androidx.work.workDataOf

// Bên trong CoroutineWorker khi đã đo được progress thực:
setProgress(
    workDataOf(
        "phase" to "uploading",
        "bytes_sent" to sentBytes,
        "bytes_total" to totalBytes
    )
)
~~~

Ở đây `sentBytes` và `totalBytes` là biến từ upload implementation thật; snippet thuộc **context doWork()**, không phải hàm top-level chạy độc lập.

### Không nhầm loại progress

- `bytes_sent == bytes_total` nói upload bytes đã xong theo metric client.
- `serverReceipt != null` mới nói server đã xác nhận mutation theo contract.
- Một worker đang ENQUEUED không nên tự phát tiến độ 20%, 50%, 80% theo timer.
- Khi retry, progress có thể reset hoặc tiếp tục tùy resumable protocol; UI phải nêu rõ và không tạo số tăng giả.
- Nếu tổng byte không xác định, hiển thị spinner kiểu indeterminate **chỉ khi attempt đang chạy**, không dựng 99%.

## 20. Android: retry/backoff và thời gian thực thi

WorkManager `Result.retry()` yêu cầu thử lại theo backoff policy. Theo tài liệu WorkManager:

- Backoff có dạng LINEAR hoặc EXPONENTIAL.
- Mức delay tối thiểu cho backoff có giới hạn riêng của WorkManager (ví dụ `MIN_BACKOFF_MILLIS`).
- Retry còn chịu constraints, Doze, standby và quyền hệ thống.
- `runAttemptCount` giúp ghi số lần thử, nhưng không có nghĩa backend đã nhận từng attempt.
- Có thể đặt giới hạn attempt **ở domain policy** để chuyển sang NEEDS_REVIEW khi lỗi kéo dài.

### Ví dụ giả định

~~~text
Đã xảy ra network timeout lúc 08:10.
Backoff hiện tại ít nhất 30 giây.
Constraint yêu cầu có mạng.
Hệ thống chưa cấp lượt chạy đến 08:35.

Đúng: "Lần thử gần nhất 08:10; đang chờ thử lại."
Sai: "Sẽ gửi lại lúc 08:10:30."
~~~

Kể cả khi `nextScheduleTimeMillis` bằng 08:10:30, chỉ có thể nói **đủ điều kiện xét chạy** từ mốc này — không phải deadline ứng dụng sẽ đạt.

### Phân biệt HTTP lỗi

- Timeout/DNS/5xx: có thể transient; retry/backoff theo policy.
- 401: cần re-auth/refresh theo hợp đồng, không loop vô hạn.
- 403: quyền bị từ chối; dừng tự retry nếu terminal.
- 409: conflict/revision mismatch, cần reconciliation.
- 429: rate limit, theo `Retry-After` nếu có và khả năng scheduler cho phép.
- 422: dữ liệu không hợp lệ, cần user sửa.
- Timeout sau server commit: outcome **unknown**, kiểm tra receipt/idempotency trước khi gửi lại.

## 21. Android: periodic work không đồng nghĩa cứ mỗi 15 phút là chạy

WorkManager có `PeriodicWorkRequest` với khoảng lặp tối thiểu theo contract WorkManager (thường **15 phút**). Đó là **chu kỳ cấu hình**, không phải bảo đảm thực thi 4 lần mỗi giờ hay đúng các mốc :00/:15/:30/:45.

### Không nên viết

~~~text
"Chúng tôi bảo đảm đồng bộ chính xác mỗi 15 phút
 ngay cả khi điện thoại tắt màn hình."
~~~

### Nên viết

~~~text
"Ứng dụng kiểm tra cập nhật theo cơ chế nền.
 Thời điểm có thể thay đổi theo trạng thái pin,
 kết nối và điều kiện hệ thống. Bạn có thể mở
 ứng dụng và chọn Kiểm tra ngay."
~~~

**Các bản cập nhật định kỳ quan trọng phải có chiến lược khi người dùng mở ứng dụng**: đọc trạng thái local và revalidate với backend thay vì trông chờ lượt periodic đã chạy khi app bị hạn chế nhiều ngày.

## 22. Android: expedited work, user-initiated data transfer và foreground service

Khi tác vụ do user chủ động bắt đầu và cần hoàn thành nhanh, không phải luôn dùng OneTimeWorkRequest mặc định.

| Cơ chế | Phù hợp khi | Điều không hứa |
|---|---|---|
| Coroutine trong foreground | User đang xem và cần network nhanh, dừng theo UI lifecycle | Tiếp tục khi app bị đóng/process kill |
| WorkManager standard | Có thể trì hoãn, cần bền vững | Giờ thực thi cố định |
| WorkManager expedited | Cần ưu tiên ngắn hạn và còn quota | Không giới hạn quota / chạy tức thì |
| User-Initiated Data Transfer Job (Android 14+) | Upload/download lớn do user khởi động, cần user-visible progress | Không bị scheduler/health restriction nào chặn |
| Foreground service | Tác vụ cần chạy với user awareness, đúng type/OS policy | Có thể chạy mãi / mở từ background tùy ý |
| AlarmManager exact alarm | Sự kiện thời gian thực sự cần đúng giờ và có quyền/policy | Dùng để ép arbitrary sync/data transfer chạy đúng giờ |

### Android UIDT (API 34+)

UIDT dùng JobScheduler cho dữ liệu truyền dài và do user bắt đầu trong điều kiện đủ; có notification và có thể hoạt động lâu hơn work deferrable. **Nó không thay thế auth, quota, network hoặc server ack.** Nếu người dùng chủ động upload tệp lớn khi app đang visible, đánh giá UIDT/giải pháp chuyên biệt thay vì cố biến WorkManager periodic thành realtime uploader.

### Expedited quota

Nếu dùng `OneTimeWorkRequestBuilder.setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)`, tác vụ có thể **hạ về bình thường** khi quota cạn. UX phải giữ đúng “Đang chờ” thay vì nói “Được ưu tiên — bắt đầu ngay”. Quota có thể phụ thuộc trạng thái app/OS.

### Foreground service và notifications

Service foreground dùng cho loại tác vụ được nền tảng cho phép, cần khai báo type/permissions hợp lệ và tuân Android 12+/14+/15+ restrictions. **Không bật service chỉ để circumvent scheduler/pin restriction**; cập nhật trạng thái UI/notification theo attempt thật.

## 23. Android: Doze, standby, process death và OEM restrictions

Những yếu tố này làm WorkManager vẫn có thể hợp lệ khi tác vụ chưa chạy:

- **Doze:** hệ thống trì hoãn network/CPU jobs để tiết kiệm pin.
- **App Standby Buckets:** app ít dùng được phân bổ cơ hội nền khác.
- **Battery Saver/Data Saver:** ảnh hưởng mạng và nền theo cấu hình.
- **OEM restrictions:** một số nhà sản xuất siết nền mạnh hơn mặc định.
- **Process death:** worker có thể bị dừng, WorkManager còn record để sau đó phục hồi theo khả năng scheduler.
- **App force-stop:** có thể dừng/hạn chế công việc cho đến khi người dùng mở lại; không cam kết chạy bất kể trạng thái ứng dụng.
- **Uninstall/xóa dữ liệu ứng dụng:** local outbox có thể bị xóa; không nói “an toàn vĩnh viễn trong thiết bị”.

### Sản phẩm nên làm gì?

Khi app mở lại:
1. Đọc DB/outbox, không đọc biến `isSyncing` trong memory từ lần trước.
2. Reconcile `SENDING` dang dở với trạng thái thật (có thể là unknown).
3. Kiểm tra account owner và auth.
4. Nếu còn pending/retryable, sắp lịch lại theo policy hợp lệ.
5. Hiển thị **Lần thử cuối** và **Chưa được server xác nhận** nếu chưa có receipt.
6. Không hiển thị “scheduler bị lỗi” chỉ vì một task lâu chưa chạy.

## 24. iOS: BGTaskScheduler lên lịch cơ hội thực thi, không lên lịch hẹn

Trên iOS, **BGTaskScheduler** cho app đăng ký handler và gửi yêu cầu thực thi nền. OS quyết định khi nào có cơ hội phù hợp. Đây không phải một timer có độ chính xác phút/giây.

| Loại API | Phạm vi công việc | Kỳ vọng trung thực |
|---|---|---|
| `BGAppRefreshTaskRequest` | Làm mới ngắn gọn nội dung ứng dụng | Có thể được hệ thống gọi khi thích hợp, không có SLA giờ chạy |
| `BGProcessingTaskRequest` | Công việc bảo trì/xử lý mất thời gian hơn, theo điều kiện OS | Có thể chạy trong lúc máy idle, có expiration và bị gián đoạn |
| `BGContinuedProcessingTaskRequest` trên OS hỗ trợ | Tác vụ người dùng khởi động foreground và cần tiếp tục khi background | Có submission strategy/quota/interruptions; không hứa mọi tác vụ được nhận ngay |
| Background `URLSession` | Transfer HTTP(S) do hệ thống quản lý ngoài process app | Transfer có thể tiến triển khi app suspended theo điều kiện OS, không hứa hoàn thành lúc X |
| `beginBackgroundTask` (UIKit) | Xin thêm một khoảng thời gian ngắn để kết thúc việc đang làm khi app ra nền | Không thay thế scheduler bền vững, không chạy tùy ý nhiều giờ |
| Silent push / background remote notification | Tín hiệu gợi ý app làm mới dữ liệu | Delivery và execution có thể bị hạn chế; không dùng làm cam kết deadline |

### `earliestBeginDate` chính xác nói gì?

~~~swift
request.earliestBeginDate =
    Date(timeIntervalSinceNow: 15 * 60)
~~~

Giá trị này chỉ nói **chưa được bắt đầu sớm hơn 15 phút từ lúc lập request**. Nó **không** có nghĩa “15 phút sau chắc chạy”. Thời điểm có thể muộn nhiều giờ, phụ thuộc OS, mức độ sử dụng app, pin/nguồn điện và cơ hội scheduling.

Cũng **không suy rằng iOS có một khoảng lặp cố định 15 phút** từ việc dùng con số ví dụ của Apple. Đây chỉ là một giá trị earliest date do app tự chọn.

## 25. iOS: đăng ký identifier, Background Modes và trạng thái submit

Để dùng BGTaskScheduler cần:

1. Thiết kế tên identifier unique với bundle/app và đúng loại task.
2. Khai báo `BGTaskSchedulerPermittedIdentifiers` trong Info.plist theo yêu cầu hệ điều hành.
3. Bật Background Modes phù hợp, ví dụ **Background fetch** cho refresh hoặc **Background processing** cho processing.
4. Đăng ký launch handler **sớm trong app startup** trước khi kết thúc giai đoạn launch mà API yêu cầu.
5. Khi cần, submit một BGTaskRequest và xử lý lỗi submit.
6. Khi được OS gọi, chạy công việc đúng scope/timeout/expiration và báo completion.
7. Dựa vào repository durable để hiển thị tình trạng nghiệp vụ; không dựa vào task request chỉ tồn tại trong bộ nhớ.

### Ví dụ cấu hình Info.plist

~~~xml
<key>BGTaskSchedulerPermittedIdentifiers</key>
<array>
    <string>com.example.maintenance.refresh</string>
</array>
<key>UIBackgroundModes</key>
<array>
    <string>fetch</string>
</array>
~~~

**Điều kiện:** snippet là cấu hình ví dụ cho app refresh; project thật phải khai báo identifiers/capabilities phù hợp với Xcode, BGProcessingTask dùng mode **processing**, và xem tương tác với các background APIs hiện có. Tránh thêm mọi background mode chỉ để “xin chạy nhiều hơn”.

### Submit thành công nghĩa là gì?

`BGTaskScheduler.shared.submit(request)` trả về không lỗi nghĩa **yêu cầu đã được hệ thống nhận để xét lên lịch**, không chứng minh sẽ được gọi hoặc chạy ngay. Nếu submit thất bại, app cần biết và báo scheduler issue theo mức phù hợp; **nháp đã local commit vẫn còn**, không tự xóa vì request submit không thành công.

## 26. iOS: Swift đăng ký và schedule BGAppRefreshTask

Đoạn ví dụ **khâu launch registration và submit**, không thực hiện upload thật:

~~~swift
import BackgroundTasks
import Foundation

let refreshIdentifier = "com.example.maintenance.refresh"

func registerBackgroundRefresh(
    handler: @escaping (BGAppRefreshTask) -> Void
) -> Bool {
    BGTaskScheduler.shared.register(
        forTaskWithIdentifier: refreshIdentifier,
        using: nil
    ) { task in
        guard let refresh = task as? BGAppRefreshTask else {
            task.setTaskCompleted(success: false)
            return
        }
        handler(refresh)
    }
}

func requestBackgroundRefresh() -> Bool {
    let request = BGAppRefreshTaskRequest(
        identifier: refreshIdentifier
    )

    // Ngưỡng sớm nhất của ví dụ, KHÔNG phải ETA.
    request.earliestBeginDate =
        Date(timeIntervalSinceNow: 15 * 60)

    do {
        try BGTaskScheduler.shared.submit(request)
        return true // Chỉ biểu thị submit thành công.
    } catch {
        return false
    }
}
~~~

**Điều kiện tích hợp:** gọi `registerBackgroundRefresh` đúng thời điểm startup, trước khi OS có thể deliver task; dùng `handler` thật có completion/expiration; Info.plist đã khai báo identifier và Background Modes. Không gọi `register` mỗi lần SwiftUI View render.

**Rất quan trọng:** `true` từ `requestBackgroundRefresh()` chỉ có nghĩa **đã submit request**. UI không được chuyển sang “Đang gửi” hoặc “Đã đồng bộ” từ Boolean này.

### Khi hệ thống không gọi handler

Không thể tự suy iOS “lỗi”. App có thể không có cơ hội do pin, mức dùng, lịch OS, quyền/background settings hoặc trạng thái app. UI nên nói:

~~~text
"Phiếu đã lưu trên thiết bị, đang chờ thử gửi.
 Thời điểm thực hiện có thể thay đổi theo hệ thống.
 Mở ứng dụng để kiểm tra hoặc thử gửi khi có mạng."
~~~

Nếu người dùng muốn tác vụ nhanh hơn, app có thể cho một foreground attempt khi họ chủ động mở app, nhưng vẫn phải xử lý server error và constraints.

## 27. iOS: expirationHandler và setTaskCompleted

Một BGTask **không được cấp quyền CPU vô hạn**. Hệ thống có thể gọi `expirationHandler` khi cần kết thúc. Tác vụ phải hủy công việc đang chạy, lưu checkpoint phù hợp và thông báo đã hoàn tất/không hoàn tất theo trạng thái thực.

~~~swift
import BackgroundTasks
import Foundation

func runRefresh(
    task: BGAppRefreshTask,
    operation: Operation,
    queue: OperationQueue
) {
    task.expirationHandler = {
        operation.cancel()
        // Ngoài cancel Operation còn phải cancel network Task
        // nếu implementation của operation hỗ trợ.
    }

    operation.completionBlock = {
        // Trong code thực, outcome phải dựa repository/ack.
        // isCancelled chỉ là tín hiệu hủy của Operation,
        // KHÔNG chứng minh server đã xác nhận.
        task.setTaskCompleted(
            success: !operation.isCancelled
        )
    }

    queue.addOperation(operation)
}
~~~

**Giới hạn:** snippet dùng `Operation` được truyền vào; production cần một implementation Operation có báo hoàn thành đúng khi công việc async thật kết thúc (không dùng BlockOperation chỉ bắn Task rồi return). Phải đảm bảo `setTaskCompleted(success:)` được gọi **một lần** với kết quả kỹ thuật trung thực; không đặt success=true chỉ vì mạng request đã được tạo.

### Expiration không đồng nghĩa dữ liệu bị xóa

Nếu OS dừng handler trước khi server ack:

- Outbox vẫn có record, thường PENDING/RETRYABLE/UNKNOWN_OUTCOME theo chứng cứ.
- Lưu checkpoint local nếu có thể, nhưng không giả đã gửi.
- Không retry loop trong expiration handler.
- Đặt request lại cho cơ hội sau **theo policy**, nếu còn được phép và user chưa dừng.
- Khi app foreground, đọc lại outbox và có thể cho user bấm Thử ngay.

### BGProcessingTask

Dùng cho công việc bảo trì hoặc xử lý dài hơn, cùng tinh thần có expiration và completion, có `requiresNetworkConnectivity`, `requiresExternalPower` theo nhu cầu. Apple mô tả `BGProcessingTask` thường hoạt động khi máy idle và có thể bị OS gián đoạn. Không viết “BGProcessing chạy liên tục khi app đóng”.

## 28. iOS: background URLSession khác BGTaskScheduler

Khi **truyền file** cần tiếp tục nếu app bị suspended, `URLSessionConfiguration.background(withIdentifier:)` là API đặc thù hơn cho network transfers. Hệ thống thực hiện transfer ngoài process app theo điều kiện riêng.

~~~swift
import Foundation

func makeBackgroundSession(
    delegate: URLSessionDelegate
) -> URLSession {
    let config = URLSessionConfiguration.background(
        withIdentifier: "com.example.maintenance.transfer"
    )

    config.sessionSendsLaunchEvents = true
    config.isDiscretionary = true

    return URLSession(
        configuration: config,
        delegate: delegate,
        delegateQueue: nil
    )
}
~~~

**Điều kiện:** một delegate đầy đủ cho các callbacks upload/download/error; phải tái tạo session với **cùng identifier** khi hệ thống khởi chạy lại app, đối chiếu app lifecycle callback. Không tạo identifier ngẫu nhiên mỗi lần user mở phiếu.

### Background upload bắt đầu từ file

Với background URLSession trên iOS, upload cần sử dụng **file**:

~~~swift
func enqueueFileUpload(
    session: URLSession,
    endpoint: URL,
    stagedFile: URL,
    idempotencyKey: String
) -> URLSessionUploadTask {
    var request = URLRequest(url: endpoint)
    request.httpMethod = "POST"
    request.setValue(
        idempotencyKey,
        forHTTPHeaderField: "Idempotency-Key"
    )

    let task = session.uploadTask(
        with: request,
        fromFile: stagedFile
    )
    task.resume()
    return task
}
~~~

**Giới hạn:** đây là ví dụ cơ chế truyền file, không có auth headers, encryption, JSON response parsing hoặc DB mapping. Background session chỉ hỗ trợ các kiểu request nhất định (HTTP/HTTPS); **uploads từ Data hoặc stream có thể không hoạt động khi app thoát**. URLSession có thể copy staged file sang vùng tạm — vẫn cần policy cleanup/owner rõ.

### Task complete chưa chắc server commit

- `didSendBodyData` chỉ phản ánh bytes gửi đi.
- HTTP response phải được đọc và kiểm tra.
- `urlSession(_:task:didCompleteWithError:)` trả `error == nil` chưa tự đủ chứng minh mutation nghiệp vụ đã commit nếu contract cần receipt/version.
- Nếu backend trả `202 Accepted`, có thể phải tra trạng thái xử lý.
- Sau app bị hệ thống đóng, cần tái gắn session delegate và reconcile metadata.
- Khi user **force-quit** app từ đa nhiệm, Apple ghi rõ các background transfers có thể bị hủy và app không tự được relaunch như lúc bị OS terminate; **không cam kết hoàn thành khi user force-quit**.

### Không nói "đang upload" nếu transfer bị OS defer

Một URLSessionUploadTask có thể ở trạng thái pending/suspended/đợi kết nối. Chỉ dùng **“Đang truyền dữ liệu”** khi có bằng chứng attempt/transfer đang hoạt động; còn lại dùng **“Đã chuẩn bị để gửi — đang chờ hệ thống/kết nối”** theo chứng cứ.

## 29. iOS: trường hợp force-quit, suspend và relaunch

| Trạng thái app | Có thể mong đợi | Không được hứa |
|---|---|---|
| Foreground | Có thể chạy network trực tiếp khi user yêu cầu | Mọi request chắc thành công |
| Background/suspended | OS có thể cấp background task/URLSession opportunity | Timer app tự chạy liên tục |
| Bị OS terminate | Một số system-managed transfers được khôi phục theo API | Mọi code tự khởi chạy lại ngay |
| User force-quit | Nhiều đường chạy nền/relaunch bị hạn chế mạnh | Vẫn tự sync đúng giờ |
| Background App Refresh bị tắt/restricted | Scheduling chịu restriction | BGAppRefresh vẫn chạy chính xác |
| Low Power Mode | OS có thể ít cấp cơ hội | Vẫn sync 5 phút/lần |
| App chưa đăng nhập hoặc khóa local key | Cần auth/unlock | OS tự giải quyết quyền đăng nhập |
| User xóa ứng dụng | Local DB/file có thể mất | Nháp local vẫn an toàn vĩnh viễn |

**Thông điệp trung thực:** “Dữ liệu đang lưu trên thiết bị. Khi mở lại ứng dụng, bạn có thể kiểm tra và thử gửi.” Tránh nói “Hệ thống chắc chắn tự hoàn tất dù bạn buộc đóng ứng dụng”.

## 30. iOS: background notification/push không phải đồng hồ đánh thức

Silent push có thể gợi ý cập nhật dữ liệu, nhưng delivery/background execution có thể bị trì hoãn hoặc không được cấp. Không dùng push để cam kết:

~~~text
"Đúng 08:30 iPhone sẽ nhận silent push và upload phiếu."
~~~

Khi cần deadline server-side, để **server** quản lý điều kiện thời gian, trạng thái và gửi nhắc phù hợp; app mobile là client có thể offline. Một notification hiển thị cho người dùng cũng không đồng nghĩa BGTask handler đã thực thi.

### Push được dùng thế nào?

- Gợi ý fetch catalog/refresh khi có cơ hội.
- Cập nhật UI sau khi app mở/được OS cấp execution.
- Thông báo một server-side event đã xảy ra theo backend receipt.
- Không dùng push làm bằng chứng local operation đã upload hoặc backend đã chấp nhận thao tác của thiết bị.

## 31. iOS: quản lý lịch đăng ký mà không nhân đôi task

Các yếu tố cần kiểm soát:

- Một identifier đăng ký **một loại handler** theo app lifecycle, không tạo mới mỗi View.
- Không nộp vô hạn BGTaskRequests giống nhau vì người dùng mở màn hình nhiều lần.
- Lưu operation queue bền vững trong DB; BGTask request **chỉ là cơ hội xử lý queue**.
- Khi được OS gọi, đọc DB thật trước khi chạy; nếu không có work, hoàn thành sớm.
- Nếu tác vụ còn pending sau một lượt, schedule lại theo policy một cách có kiểm soát.
- Khi logout/account switch, không dùng credential mới để xử lý outbox của người cũ.
- Nếu app bị user force-quit, không bảo đảm OS tiếp tục deliver handler/transfer.
- Với Swift 6 concurrency, chuẩn hóa actor isolation, cancellation và tránh callback cũ thay đổi state sau user logout.

### Scheduler state trên iOS có thể quan sát đến đâu?

`BGTaskScheduler` cho submit/cancel/query pending requests theo API, nhưng **không phải database tiến độ từng operation**. Việc request còn pending **không có nghĩa operation chưa được server xử lý bởi một đường khác**, và không có pending request cũng **không chứng minh server đã nhận**.

### Sơ đồ iOS

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant DB as Local Outbox DB
    participant BG as BGTaskScheduler
    participant OS as iOS
    participant API as Backend
    U->>DB: Commit bản nháp + operation
    DB-->>U: Đã lưu trên thiết bị
    U->>BG: Submit BGTaskRequest
    BG-->>U: Request accepted (không ETA)
    Note over OS: Có thể trì hoãn theo nguồn lực / thói quen sử dụng
    OS->>BG: Cho chạy task
    BG->>DB: Handler đọc pending operations
    DB->>API: Upload với idempotency key
    alt Server ack
        API-->>DB: Receipt/version hợp lệ
        DB-->>U: Đã đồng bộ
    else Không có ack
        API-->>DB: Timeout/403/409
        DB-->>U: Chờ thử lại hoặc cần hành động
    end
~~~

## 32. iOS: các APIs mới hỗ trợ việc do người dùng khởi động

Trên các iOS/iPadOS version hỗ trợ, Apple có `BGContinuedProcessingTask`/`BGContinuedProcessingTaskRequest` để bắt đầu công việc ở foreground và tiếp tục khi app sang background.

Một số chính sách submission:
- `.queue`: task có thể được xếp chờ khi hệ thống chưa có tài nguyên để chạy ngay.
- `.fail`: yêu cầu fail nếu không thể bắt đầu theo chiến lược đó.

**Không tự giả lập BGContinuedProcessingTask bằng BGAppRefreshTask trên deployment target cũ.** Phải kiểm tra availability, entitlement/capability, runtime budget và guideline theo SDK.

Ngay cả lựa chọn `.queue` cũng không phải “hoàn tất đúng phút X”, và `.fail` không có nghĩa app nên loop submit liên tục đến khi được chấp nhận.

## 33. So sánh scheduler Android và iOS khi viết thông điệp

| Tình huống | Android WorkManager | iOS BGTaskScheduler / URLSession | Thông điệp chung phù hợp |
|---|---|---|---|
| Local commit xong | Repo outbox PENDING | Repo outbox PENDING | Đã lưu trên thiết bị |
| Yêu cầu scheduler được nhận | WorkInfo ENQUEUED | BGTaskScheduler.submit thành công | Chờ thử gửi, chưa có ETA |
| Có mạng nhưng chưa chạy | Constraints có thể đủ nhưng OS chưa cấp | BGTask chưa được hệ thống gọi | Chưa có lượt xử lý; không hứa giờ |
| Không có mạng | Network constraint/attempt error | URLSession/BGTask network requirement | Chờ kết nối nếu có bằng chứng |
| Worker/handler được gọi | WorkInfo RUNNING | BGTask handler bắt đầu | Đang xử lý |
| Transfer bytes xong | Progress/HTTP response | URLSession transfer callbacks | Đã truyền dữ liệu, đang xác nhận |
| Server ack hợp lệ | DB CONFIRMED | DB CONFIRMED | Đã đồng bộ |
| Server 403 | DB REJECTED | DB REJECTED | Không có quyền gửi; cần hành động |
| App bị user force-stop/force-quit | OS restrictions tùy Android/OEM | iOS force-quit ảnh hưởng background delivery | Mở lại app để kiểm tra |
| User tạm ngừng | Work cancel/held DB | Task cancel/held DB | Đã tạm dừng thử gửi; không cam kết rollback |

Không phải các cột của hai OS có semantics 1:1. **Tầng domain mới là hợp đồng trải nghiệm chung**, còn scheduler integration giữ logic riêng phù hợp từng nền tảng.

## 34. Source of truth: luôn ưu tiên outbox và server receipt

Một ứng dụng có thể nhận các tín hiệu không đồng nhất:

~~~text
08:00: WorkManager ENQUEUED.
08:05: UI biết có mạng.
08:15: Worker RUNNING; UI hiển thị đang gửi.
08:15:20: Bytes uploaded = 100%.
08:15:22: HTTP request timeout trước khi đọc response.
08:16: WorkManager trở về ENQUEUED do retry.
08:30: Backend có thể đã commit hoặc chưa.
~~~

**Không biết server commit** thì không được suy “Đã gửi” và cũng không được khẳng định “Chắc chắn chưa gửi”. Dùng `UNKNOWN_OUTCOME` và reconciliation bằng cùng operation identity nếu backend hỗ trợ.

### Mức ưu tiên dữ kiện khi render

1. **Server receipt hợp lệ** và local DB đã lưu `CONFIRMED`: hiển thị đã đồng bộ.
2. **Rejected/conflict/auth-required** được lưu từ response đã xác minh: nêu hành động khắc phục.
3. **User HELD/cancel intent**: hiển thị đã ngừng thử gửi, kèm lưu ý kết quả xa có thể đang xác minh.
4. **Đang có attempt thật** với owner hợp lệ: hiển thị đang thử gửi.
5. **Có pending durable record**: hiển thị đã lưu trên thiết bị, chờ.
6. **Scheduler metadata**: thêm dòng phụ về constraint/last attempt nếu có bằng chứng.
7. **Không có durable record**: không báo đã lưu; điều tra local commit.

Người dùng không nhất thiết phải biết tên WorkManager/BGTaskScheduler. UI nên nói **điều họ có thể dựa vào và hành động được**.

## 35. Kotlin reducer: lấy sự thật từ domain, dùng OS làm thông tin phụ

~~~kotlin
enum class DeliveryPhase {
    NOT_SAVED,
    LOCAL_PENDING,
    SENDING,
    CONFIRMED,
    WAITING_RETRY,
    NEEDS_LOGIN,
    REJECTED,
    CONFLICT,
    HELD,
    VERIFYING_RESULT
}

data class DeliveryEvidence(
    val localCommitted: Boolean,
    val phase: DeliveryPhase,
    val knownOffline: Boolean,
    val userCanTryNow: Boolean
)

data class DeliveryMessage(
    val title: String,
    val description: String,
    val showTryNow: Boolean
)

fun presentDelivery(e: DeliveryEvidence): DeliveryMessage {
    if (!e.localCommitted) {
        return DeliveryMessage(
            "Chưa lưu được trên thiết bị",
            "Kiểm tra dung lượng và thử lưu lại.",
            false
        )
    }

    val base = when (e.phase) {
        DeliveryPhase.NOT_SAVED ->
            "Đang kiểm tra bản lưu cục bộ"
        DeliveryPhase.LOCAL_PENDING ->
            "Đã lưu trên thiết bị · Chờ gửi"
        DeliveryPhase.SENDING ->
            "Đang thử gửi"
        DeliveryPhase.CONFIRMED ->
            "Đã đồng bộ"
        DeliveryPhase.WAITING_RETRY ->
            "Chưa gửi được · Đang chờ thử lại"
        DeliveryPhase.NEEDS_LOGIN ->
            "Cần đăng nhập lại"
        DeliveryPhase.REJECTED ->
            "Máy chủ không chấp nhận thay đổi"
        DeliveryPhase.CONFLICT ->
            "Có thay đổi khác cần đối chiếu"
        DeliveryPhase.HELD ->
            "Đã tạm dừng thử gửi"
        DeliveryPhase.VERIFYING_RESULT ->
            "Chưa xác minh được kết quả gửi"
    }

    val isPending = e.phase == DeliveryPhase.LOCAL_PENDING ||
        e.phase == DeliveryPhase.WAITING_RETRY

    val description = when {
        e.phase == DeliveryPhase.CONFIRMED ->
            "Máy chủ đã xác nhận thao tác."
        e.phase == DeliveryPhase.NEEDS_LOGIN ->
            "Đăng nhập đúng tài khoản để tiếp tục."
        e.phase == DeliveryPhase.CONFLICT ->
            "Kiểm tra các thay đổi trên máy chủ."
        e.phase == DeliveryPhase.REJECTED ->
            "Xem nguyên nhân và cách khắc phục."
        e.phase == DeliveryPhase.HELD ->
            "Ứng dụng không chủ động thử gửi thêm."
        e.phase == DeliveryPhase.VERIFYING_RESULT ->
            "Đang kiểm tra xác nhận từ máy chủ."
        isPending && e.knownOffline ->
            "Đang chờ kết nối phù hợp. Bản nháp vẫn ở thiết bị."
        isPending ->
            "Thời điểm xử lý phụ thuộc hệ thống và kết nối."
        else ->
            "Bạn có thể xem chi tiết trạng thái."
    }

    val canTry = e.userCanTryNow &&
        isPending &&
        !e.knownOffline

    return DeliveryMessage(base, description, canTry)
}
~~~

**Giới hạn:** model này là reducer hiển thị, không đọc WorkInfo/NetworkCallback trực tiếp. `knownOffline` phải đến từ dữ kiện mạng phù hợp, không suy offline chỉ vì HTTP timeout. `DeliveryPhase` chỉ được cập nhật qua repository state machine an toàn; không để UI tự đặt CONFIRMED.

### Đừng đổi màu xanh chỉ vì scheduler SUCCEEDED

Nếu outbox vẫn `REJECTED`, hiển thị **máy chủ từ chối** ngay cả khi WorkManager worker đã trả `Result.success()` sau khi lưu trạng thái từ chối.

## 36. Swift reducer: cùng ý nghĩa, không sao chép WorkInfo state

~~~swift
enum SyncPhase {
    case pending
    case running
    case confirmed
    case retryable
    case needsLogin
    case forbidden
    case conflict
    case held
    case unknownResult
}

struct SyncStatusCopy {
    let headline: String
    let explanation: String
}

func textForSyncPhase(_ phase: SyncPhase) -> SyncStatusCopy {
    switch phase {
    case .pending:
        return .init(
            headline: "Đã lưu trên thiết bị · Chờ gửi",
            explanation: "Thời điểm gửi phụ thuộc hệ thống."
        )
    case .running:
        return .init(
            headline: "Đang thử gửi",
            explanation: "Đang xử lý theo điều kiện hiện tại."
        )
    case .confirmed:
        return .init(
            headline: "Đã đồng bộ",
            explanation: "Máy chủ đã xác nhận."
        )
    case .retryable:
        return .init(
            headline: "Chưa gửi được",
            explanation: "Có thể thử lại khi có điều kiện."
        )
    case .needsLogin:
        return .init(
            headline: "Cần đăng nhập lại",
            explanation: "Đăng nhập để tiếp tục thao tác."
        )
    case .forbidden:
        return .init(
            headline: "Không có quyền gửi",
            explanation: "Máy chủ đã từ chối thao tác."
        )
    case .conflict:
        return .init(
            headline: "Cần giải quyết xung đột",
            explanation: "Kiểm tra bản cập nhật từ máy chủ."
        )
    case .held:
        return .init(
            headline: "Đã tạm dừng thử gửi",
            explanation: "Bản nháp vẫn được lưu cục bộ."
        )
    case .unknownResult:
        return .init(
            headline: "Chưa xác minh kết quả gửi",
            explanation: "Cần đối chiếu với máy chủ."
        )
    }
}
~~~

Các enum là **domain abstractions**, không phải Swift Foundation enums. `SyncPhase.confirmed` phải đến từ một transaction lưu ack/receipt; `BGTaskScheduler.submit()` chỉ giúp sắp lịch, không tạo giá trị này.

## 37. Retry, idempotency và exactly-once business effect

**Scheduler có thể thử thực thi nhiều lần** vì retry, interruption, process death hoặc user bấm Thử lại. Hệ thống không nên tạo hai phiếu giống nhau chỉ vì mạng đã mất lúc server trả response.

### Thiết kế idempotency

~~~text
Client DB:
  operationId     = "op-42-a1"
  idempotencyKey  = "op-42-a1"
  payloadHash     = hash(canonical payload)
  state           = PENDING
  owner           = worker-A

Request:
  POST /tickets/42/updates
  Idempotency-Key: op-42-a1

Server:
  Deduplicate theo owner+operation key+payload contract.
  Nếu đã commit, trả lại receipt/version tương ứng.
~~~

**Backend phải triển khai semantics idempotency thực tế** (TTL, scope, thay đổi payload, xử lý concurrent requests) mới có thể dựa vào tính chất này. **Không tự khẳng định header `Idempotency-Key` khiến API idempotent nếu server không hỗ trợ.**

### Nếu thiếu idempotency support?

Khi client timeout sau khi upload, phải dùng endpoint tra cứu trạng thái, event ID hoặc reconciliation qua server revision, hoặc chuyển vào trạng thái cần xác minh; không tự lặp mutation mới tới khi thành công theo kiểu “at-least-once mà không dedupe”.

### Exactly-once delivery vs exactly-once effect

- Network/scheduler thường phải chấp nhận **retry và thực thi nhiều lần**.
- Thiết kế backend + idempotency nhằm đạt **hiệu ứng nghiệp vụ duy nhất**.
- Local WorkManager/BGTask scheduler không thể tự tạo exactly-once semantics trên server.
- Work retry có thể gây duplicate request; đó không nhất thiết là duplicate business operation khi backend xử lý đúng.

## 38. Hủy và race: "Đã dừng gửi" không bảo đảm undo

~~~text
T0: User bấm Gửi, worker bắt đầu POST.
T1: User bấm Dừng thử gửi.
T2: App yêu cầu cancel Work/URLSession task.
T3: Server đã nhận và commit trước khi kết nối bị hủy.
~~~

Nếu UI báo **“Đã hủy thành công, máy chủ chắc không có dữ liệu”**, đó là khẳng định sai.

### Chính sách hủy gợi ý

1. Ghi user intent `HELD` trong DB với generation mới.
2. Ngăn tạo **attempt mới** cho operation này.
3. Yêu cầu hủy work/task hiện tại nếu còn.
4. Nếu một attempt đã đi xa, trạng thái remote có thể UNKNOWN; kiểm tra receipt khi có mạng.
5. Nếu server đã commit, hiển thị **Đã gửi — thao tác hủy chỉ ngừng việc gửi thêm** và cung cấp quy trình thu hồi/xóa theo backend contract nếu có.
6. Nếu server chưa commit và không có attempt active, giữ bản nháp local.
7. Không xóa file/dữ liệu cần cho reconciliation khi outcome chưa rõ.

**Đừng lẫn “Cancel scheduler” với “Delete server record”.** Đây là hai hành động khác nhau, có thể cần các quyền và thời điểm xác nhận riêng.

## 39. Xử lý đa tài khoản và bảo vệ dữ liệu ngoại tuyến

Bản nháp local thường chứa text, ảnh, video, GPS và thông tin khách hàng. Khi account A logout:

- Ngăn WorkManager/iOS handler dùng token của B để gửi `operationId` thuộc A.
- Hủy/cô lập các work/tasks của A theo chính sách, giữ trạng thái cần xử lý khi A đăng nhập lại nếu được phép.
- Không hiển thị nội dung phiếu, tên tệp, ID khách hàng của A trong phiên B.
- Các notification phát muộn phải kiểm tra owner trước khi xuất hiện.
- Cache/file encryption và Keychain/Keystore key accessibility ảnh hưởng khả năng đọc dữ liệu khi máy khóa.
- Nếu token A hết hạn, **không auto-refresh bằng token B**.
- Nếu user yêu cầu xóa dữ liệu, có quy trình xóa sau khi đã giải quyết các pending operations và quyền retention.

### Thao tác chạy nền sau logout

Một callback đến muộn có thể vẫn còn `operationId=op-A`. Hệ thống phải có **account/session generation guard** trước mọi side effect, kể cả cập nhật UI, đặt notification hoặc lưu server receipt vào vùng dữ liệu của phiên mới.

Nếu server đã nhận thao tác của A trước khi logout, receipt vẫn thuộc A; app có thể ghi nhận an toàn vào storage A để reconciliation theo policy, nhưng không hiển thị như thành công của B.

## 40. Trạng thái chờ qua process restart và thiết bị đổi giờ

Local DB có thể giữ:

~~~text
operationId
ownerAccountId
outboxState
localCommittedAt
lastAttemptStartedAt
lastAttemptResultAt
serverAckAt / receiptId
schedulerRequestId
lastKnownConstraints
nextEligibleAt? (chỉ metadata, không ETA)
generation
~~~

### Khi app mở lại

- Load DB **trước** khi render nhãn Đã gửi.
- Reconcile worker/task đang dở (có thể bị OS stop).
- Reset **in-memory** spinner nếu không có attempt hiện hành.
- Nếu DB state SENDING cũ nhưng không có worker thật, chuyển sang trạng thái pending/unknown cần kiểm tra theo policy; không giữ “Đang gửi” mãi.
- Nếu có server receipt đã durable, giữ CONFIRMED dù app process đã bị kill.
- Nếu thời gian trong thiết bị bị đổi, không tính countdown/retry dựa trên wall clock như SLA.

**Dấu thời gian phục vụ hiển thị cần định nghĩa rõ múi giờ/độ tin cậy**; để đo timeout trong một phiên xử lý, dùng monotonic time khi phù hợp. Không so monotonic timestamps giữa hai máy hoặc giữa reboot.

## 41. Kiểm tra thao tác thủ công "Thử ngay"

Một nút **Thử ngay** chỉ hữu ích nếu nó tạo một hành động có thể quan sát:

~~~mermaid
flowchart TD
    A["User bấm Thử ngay"] --> B{"Outbox đã CONFIRMED?"}
    B -->|"Có"| C["Hiện Đã đồng bộ"]
    B -->|"Không"| D{"Có owner/auth và operation hợp lệ?"}
    D -->|"Không"| E["Hướng dẫn đăng nhập/giải quyết lỗi"]
    D -->|"Có"| F{"Có một attempt khác đang chạy?"}
    F -->|"Có"| G["Mở tiến độ attempt hiện tại"]
    F -->|"Không"| H{"Foreground network policy cho phép?"}
    H -->|"Có"| I["Khởi động attempt foreground"]
    H -->|"Không"| J["Lưu chờ/giải thích ràng buộc"]
    I --> K{"Server ack?"}
    K -->|"Có"| C
    K -->|"Không"| L["Lỗi hoặc chưa xác minh"]
~~~

**Không bypass OS background restrictions** bằng cách bật service vô hạn khi user bấm. Khi app foreground, có thể khởi động network request trực tiếp nếu có lifecycle và user intent, nhưng vẫn cần timeout, cancellation, backoff, auth và idempotency. Tránh vừa WorkManager vừa manual coroutine gửi **cùng operation** song song: repository lock/claim theo operationId phải điều phối.

## 42. Phân loại lỗi và hành động thay vì "đang chờ mãi"

| Tín hiệu quan sát | Domain state | Lời giải thích | User action |
|---|---|---|---|
| Offline/Network unavailable | RETRYABLE/PENDING | Chờ kết nối phù hợp | Mở mạng/Thử khi có mạng |
| Work ENQUEUED không biết vì sao | PENDING | Đang chờ lượt xử lý | Thử ngay khi hợp lệ |
| Backoff sau 5xx | RETRYABLE | Lần gửi trước chưa thành công | Chờ/Thử lại theo policy |
| Work BLOCKED chain | PENDING | Chờ bước trước | Xem chi tiết nếu hữu ích |
| iOS submit BGTask accepted | PENDING | Đã lên lịch xử lý nền | Không hứa giờ |
| iOS BGTask expired | RETRYABLE/UNKNOWN | Lượt xử lý bị gián đoạn | Mở app để kiểm tra |
| HTTP 401/invalid_grant | NEEDS_AUTH | Cần đăng nhập lại | Đăng nhập |
| HTTP 403 | REJECTED | Tài khoản không có quyền gửi | Xem quyền/liên hệ quản trị |
| HTTP 409 | CONFLICT | Dữ liệu máy chủ đã thay đổi | So sánh và giải quyết |
| HTTP 422 | REJECTED | Nội dung không hợp lệ | Sửa dữ liệu |
| HTTP 429 | RETRYABLE với rate limit | Đang được giới hạn yêu cầu | Chờ theo policy |
| HTTP 5xx/timeout | RETRYABLE hoặc UNKNOWN_OUTCOME | Chưa xác minh được kết quả | Retry/reconcile |
| Bytes uploaded = 100%, chưa response | SENDING/UNKNOWN | Đang chờ máy chủ xác nhận | Kiểm tra kết quả |
| Server receipt+revision hợp lệ | CONFIRMED | Đã đồng bộ | Xem phiếu |
| User pause/cancel attempt | HELD | Đã dừng thử gửi thêm | Tiếp tục/kiểm tra |
| App uninstalled, chỉ có local data | Không còn durable local guarantee | Không nói dữ liệu còn | Hướng dẫn backup theo policy |

Lỗi 403 **không** tự chứng minh Android WorkManager hoặc iOS BGTaskScheduler bị chặn; đó là backend authorization. Ngược lại, BGTask chưa được gọi không chứng minh backend lỗi vì chưa có request.

## 43. Accessibility và nội dung thông báo cho người dùng

### Màn hình trạng thái

- Badge/icon trạng thái (nếu dùng) phải có **text**, không chỉ màu xanh/vàng/đỏ.
- TalkBack/VoiceOver công bố **khi chuyển trạng thái quan trọng**, không đọc “Đang chờ” lặp mỗi giây.
- Với số phiếu pending, hiện “3 phiếu chưa được máy chủ xác nhận” thay vì “3 phiếu lỗi” nếu chưa thực sự lỗi.
- Nút **Thử ngay**, **Đăng nhập lại**, **Xem lỗi**, **Giữ bản nháp** cần actionable labels và thứ tự focus hợp lý.
- Screen reader không đọc một ETA không có cơ sở.
- Font scale/Dynamic Type lớn vẫn đủ chỗ cho lời giải thích và hành động.
- Trạng thái cần mạng phải có phương án khi user offline dài ngày, tránh khóa toàn bộ ứng dụng nếu tác vụ chưa bắt buộc online.

### Notification

- Chỉ thông báo thành công sau receipt.
- Dedupe theo operationId/receipt, không gửi lại mỗi lần app relaunched.
- Không hiện tên khách hàng, GPS, ảnh, token nhạy cảm trên lockscreen nếu chính sách riêng tư không cho phép.
- User từ chối notification permission không làm mất quyền xem trạng thái trong app.
- Với notification cần báo một deadline, backend và hệ thống push có thể hỗ trợ nhưng delivery vẫn có giới hạn; không hứa “luôn hiện đúng giờ”.

### Mẫu microcopy có thể thử nghiệm

~~~text
[Đã lưu trên thiết bị]
Phiếu #42 đang chờ gửi.
Thời gian gửi phụ thuộc kết nối và hệ thống.
Lần thử gần nhất: Chưa có.
[Thử ngay] [Xem bản nháp]
~~~

Khi không có network, ẩn/disable Thử ngay nếu sản phẩm không thể làm gì và giải thích. Khi user đủ điều kiện thử foreground, nút thực hiện attempt thật và cập nhật “Đang thử gửi”.

## 44. Ma trận kiểm thử trạng thái chờ và scheduler

Đây là **test plan**, không phải các ca đã chạy. Ghi OS, app/SDK version, network/power fixture, expected/actual, log đã lọc thông tin nhạy cảm. Ca chưa thực hiện phải ghi **NOT RUN**.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| BW-01 | User bấm Lưu nhưng DB transaction thất bại | Không hiển thị Đã lưu |
| BW-02 | Local commit thành công, chưa enqueue | Đã lưu trên thiết bị, chưa gửi |
| BW-03 | Enqueue khi offline | PENDING; không báo server ack |
| BW-04 | WorkManager nhận request | Không suy worker RUNNING |
| BW-05 | WorkInfo ENQUEUED khi có mạng | Không hứa chạy ngay |
| BW-06 | UNMETERED constraint chưa đáp ứng | Chờ loại mạng phù hợp, không nói mất toàn mạng |
| BW-07 | WorkInfo RUNNING trước HTTP attempt | Đang xử lý, chưa giả bytes upload |
| BW-08 | HTTP upload 20% bytes | Chỉ tiến độ truyền dữ liệu |
| BW-09 | Upload 100% nhưng chưa response | Chưa được gọi Đã đồng bộ |
| BW-10 | Server 202 Accepted, chưa business final | Chờ bước xử lý server |
| BW-11 | Server receipt/revision và DB commit hợp lệ | CONFIRMED, Đã đồng bộ |
| BW-12 | Có response nhưng DB lưu ack thất bại | Reconcile receipt, không mint operation mới |
| BW-13 | Worker trả success sau khi lưu 403 REJECTED | UI vẫn không có quyền gửi |
| BW-14 | Result.retry sau timeout | Chờ retry, không hứa chính xác giờ |
| BW-15 | WorkInfo FAILED | Đọc domain error và hướng sửa |
| BW-16 | WorkInfo CANCELLED | Không suy remote rollback |
| BW-17 | WorkInfo BLOCKED vì chain | Chờ bước phụ thuộc |
| BW-18 | nextScheduleTimeMillis trong tương lai | Không render ETA chắc chắn |
| BW-19 | nextScheduleTimeMillis đã qua mà chưa chạy | Không kết luận scheduler bị lỗi |
| BW-20 | initialDelay 5 phút | Không hứa chạy đúng 5 phút |
| BW-21 | Periodic 15 phút | Không hứa :00/:15/:30/:45 |
| BW-22 | Periodic không terminal SUCCEEDED mỗi lượt | UI theo receipt business |
| BW-23 | Exponential backoff sau 5xx | Retry eligible, timing phụ thuộc OS |
| BW-24 | Người dùng bấm Thử ngay khi backoff | Điều phối một attempt, không double send |
| BW-25 | Double-tap Thử ngay 5 lần | Chỉ một active claim/operation |
| BW-26 | Unique KEEP với active work | Không enqueue duplicate theo policy |
| BW-27 | Unique work terminal còn outbox pending | Reconcile, re-enqueue khi hợp lệ |
| BW-28 | Expedited quota cạn | Hạ sang normal/giải thích, không hứa instant |
| BW-29 | Android 14 UIDT do user khởi động | Progress user-visible, không giả server ack |
| BW-30 | UIDT file lớn với mạng yếu | Không tạo duplicate operation |
| BW-31 | FGS type/permission không hợp lệ | Không dùng để vượt policy |
| BW-32 | Android Doze trì hoãn work | Đang chờ, không hẹn giờ |
| BW-33 | Battery saver bật | Không hứa retry thời điểm cụ thể |
| BW-34 | App standby restricted | Giữ local; foreground attempt hợp lệ |
| BW-35 | OEM kill process | Khôi phục durable DB/work |
| BW-36 | Force-stop/uninstall | Không hứa background vẫn luôn chạy |
| BW-37 | Android 13 notification permission denied | Outbox vẫn tồn tại, in-app status đọc được |
| BW-38 | Notification permission granted, work chưa chạy | Không tự báo Đã gửi |
| BW-39 | Wi-Fi chuyển cellular | Constraint đánh giá lại, không suy server reachable |
| BW-40 | Network connected nhưng DNS fail | Phân loại transient phù hợp |
| BW-41 | iOS BGTaskScheduler submit accepted | Chỉ nhận lịch, không ETA |
| BW-42 | iOS earliestBeginDate 08:20 | Không nói chạy đúng 08:20 |
| BW-43 | Tới earliest date, handler chưa được gọi | Outbox vẫn PENDING |
| BW-44 | BGAppRefreshTask handler bắt đầu | Đang thực thi, chưa server ack |
| BW-45 | BGProcessingTask chờ idle | Không hứa chạy khi người dùng dùng máy |
| BW-46 | BGTask expiration khi đang upload | Cancel/cleanup, giữ trạng thái có thể reconcile |
| BW-47 | setTaskCompleted true sau khi lưu 403 | UI REJECTED, không Đã gửi |
| BW-48 | BGTask identifier không khai báo Info.plist | Phát hiện cấu hình sai |
| BW-49 | Background Modes không phù hợp | Không tuyên reliable background |
| BW-50 | iOS user force-quit | Không hứa automatic relaunch/background completion |
| BW-51 | iOS OS terminate background URLSession | Recreate session cùng identifier khi relaunch |
| BW-52 | iOS background upload từ Data | Không giả persist qua app exit; dùng file |
| BW-53 | URLSession upload 100% | Còn đợi receipt theo contract |
| BW-54 | Background download xong file tạm | Move/commit theo lifetime/policy |
| BW-55 | ContinuedProcessingTask queue vì thiếu slot | Không hứa chạy tức thì |
| BW-56 | ContinuedProcessingTask strategy fail | Hiển thị không được nhận, không loop submit |
| BW-57 | Silent push không đến | Không hứa delivery |
| BW-58 | Background App Refresh disabled | Hướng mở app và kiểm tra |
| BW-59 | HTTP 401 token hết hạn | Needs login/re-auth, không retry mù |
| BW-60 | HTTP 403 backend authorization | Không xin lại notification permission |
| BW-61 | HTTP 409 revision conflict | Needs review, không overwrite |
| BW-62 | HTTP 422 bad payload | Sửa dữ liệu, không auto retry |
| BW-63 | HTTP 429 rate limit | Backoff/Retry-After theo contract |
| BW-64 | HTTP 5xx transient | Retry có giới hạn |
| BW-65 | Timeout sau backend commit | UNKNOWN_OUTCOME, reconcile |
| BW-66 | Retry cùng key trên backend có idempotency | Chỉ một business effect |
| BW-67 | Backend không có idempotency | Không hứa exactly-once |
| BW-68 | User Cancel khi HTTP request đang bay | Không nói backend chưa nhận |
| BW-69 | User Held sau server đã commit | Không tự rollback |
| BW-70 | worker-A logout, worker-B login | Không dùng B token để gửi outbox A |
| BW-71 | Late callback của A | Không cập nhật UI/notification B |
| BW-72 | App restart, DB đã CONFIRMED | Đã đồng bộ vẫn đúng |
| BW-73 | DB cũ SENDING nhưng không còn attempt | Reconcile, không spinner vô hạn |
| BW-74 | User đổi giờ thiết bị | Timestamp/clock safety, không ETA giả |
| BW-75 | Có 5 pending, 2 server ack | Không báo tất cả đã đồng bộ |
| BW-76 | TalkBack/VoiceOver | Announce chuyển trạng thái, không spam |
| BW-77 | Dynamic Type/font scale lớn | Nút Retry/Xem lỗi vẫn dùng được |
| BW-78 | Analytics ghi signed URL/token/GPS | Ngăn rò dữ liệu |
| BW-79 | Deadline nghiệp vụ gần đến, vẫn pending | Cảnh báo rủi ro và lựa chọn người dùng |
| BW-80 | Task chưa chạy thật trên thiết bị kiểm thử | Ghi NOT RUN, không bịa PASS |

### Kiểm thử nhiều tầng

- **Unit:** message reducer, state priority, duration/ETA prevention, cancel/owner generation.
- **Integration:** fake outbox, WorkInfo, BGTask expiration, HTTP 403/409/5xx/timeout-after-commit, receipt lookup, idempotency.
- **Device:** Android Doze/standby/battery saver, iOS BGTask/background URLSession/force quit, network changes, app recreation.
- **Accessibility:** screen reader, status announcement, font scale và quyền notification denied.
- **Security:** account isolation, signed URL/token redaction, retention và permission backend.

Dùng cơ chế debug BGTaskScheduler được Apple hướng dẫn **trên thiết bị và chỉ trong môi trường phát triển**, không nhúng các private debug selectors vào bản phát hành.

## 45. Bài thực hành: cùng một phiếu, hai máy và hai lượt chạy nền

### 45.1. Dữ kiện cố định

Nhân viên **worker-A** dùng **Android A (Android 14, API 34)** và **iPhone I (iOS 17)**, cùng mở phiếu bảo trì **#42**. Hai máy có local outbox riêng; không có auto-merge giữa hai bản nháp. Backend ban đầu giữ phiếu **#42 revision 5**.

- Android A dùng WorkManager `OneTimeWorkRequest` với `NetworkType.CONNECTED`, backoff EXPONENTIAL được cấu hình **30 giây** cho lần đầu. Đây không phải giờ chạy được cam kết.
- iPhone I dùng `BGAppRefreshTaskRequest` submit lúc **08:04**, `earliestBeginDate=08:20`, **không** có SLA thực thi.
- Android lưu operation **op-42-a1**, note **“Đã thay bộ lọc”**, idempotency key `op-42-a1`.
- iPhone lưu operation **op-42-i1**, note **“Đã kiểm tra gioăng”**, idempotency key `op-42-i1`, base revision 5.
- Backend hỗ trợ **idempotency theo operation key** và endpoint **tra cứu receipt**; retry cùng logical operation không tạo mutation trùng.
- Ở T6 server thực sự commit nhưng client chưa biết; đây là dữ kiện đặc biệt **cho người giải bài**.
- Khi iPhone gửi, backend sẽ trả **403** do quyền sửa phiếu của A bị thu hồi trước đó.
- Không có HTTP attempts hoặc server mutations ngoài những mốc được nêu.
- Ngày giờ trong bảng là **15/12/2026, UTC+7**.

### 45.2. Timeline liên tục T0–T17

| Mốc | Giờ | Sự kiện |
|---|---|---|
| T0 | 08:00 | Backend phiếu #42 revision 5; worker-A đăng nhập trên cả hai máy. |
| T1 | 08:02 | Android A đang offline; local DB commit note “Đã thay bộ lọc” và outbox **op-42-a1** thành công. |
| T2 | 08:03 | WorkManager nhận unique work cần mạng, `WorkInfo=ENQUEUED`; chưa có HTTP attempt. |
| T3 | 08:04 | iPhone I commit note “Đã kiểm tra gioăng” thành **op-42-i1**, submit BGAppRefresh request với earliestBeginDate 08:20; app vào background bình thường. |
| T4 | 08:10 | Android có mạng lại; CONNECTED constraint đạt nhưng WorkInfo vẫn **ENQUEUED**, OS chưa cấp lượt chạy. |
| T5 | 08:15 | Android OS cấp lượt; WorkInfo **RUNNING**, worker bắt đầu HTTP attempt đầu với key op-42-a1. |
| T6 | 08:15:12 | Upload bytes **100%**; backend **commit op-42-a1 đúng một lần**, tạo #42 **revision 6**, receipt **ack-a1**. Client chưa thấy response. |
| T7 | 08:15:14 | Client timeout trước khi nhận receipt; outbox local **UNKNOWN_OUTCOME**, WorkManager về **ENQUEUED** qua retry. |
| T8 | 08:20 | iPhone đã đến earliestBeginDate, nhưng **BGTask handler chưa chạy**; op-42-i1 vẫn PENDING. |
| T9 | 08:25 | Android WorkInfo vẫn **ENQUEUED**, chưa có retry attempt thực tế. |
| T10 | 08:30 | OS cấp Android retry, WorkInfo RUNNING; worker **tra cứu receipt** theo key op-42-a1, không mint operation mới. |
| T11 | 08:31 | Backend trả **ack-a1/revision 6**; Android local DB lưu CONFIRMED; WorkManager hoàn tất lượt với **SUCCEEDED**. |
| T12 | 08:33 | Backend thu hồi **quyền sửa phiếu #42 của worker-A**, revision vẫn 6. |
| T13 | 08:35 | iOS mới cấp lượt BGAppRefresh handler; handler đọc op-42-i1, kiểm tra owner A và bắt đầu gửi. |
| T14 | 08:35:30 | API trả **403**; iPhone lưu REJECTED, handler kết thúc lượt kỹ thuật; backend không tạo mutation từ op-42-i1. |
| T15 | 08:40 | Android A: worker-A logout, worker-B login. Outbox/receipt/file của A được cô lập. |
| T16 | 08:45 | iPhone I: worker-A **force-quit** app từ app switcher; op-42-i1 đã REJECTED, không có transfer đang chạy. |
| T17 | 09:00 | Backend #42 vẫn **revision 6**; Android op-42-a1 có ack, iPhone op-42-i1 không được chấp nhận. |

### 45.3. Điểm cần giữ rõ khi giải

- Server đã commit tại T6 theo **góc nhìn người ra đề**, còn client chưa có bằng chứng thành công cho tới T11.
- T8 là mốc earliest; T13 mới là handler thực sự chạy. Không tự suy tác vụ iPhone chạy từ T8.
- T10 chỉ tra cứu receipt theo idempotency key; không cần tạo mutation ID khác.
- T14 handler có thể hoàn thành việc xử lý terminal failure, nhưng phiếu **không** được chấp nhận từ iPhone.
- T16 force-quit xảy ra **sau** lỗi 403; không bịa thêm một transfer đang chạy rồi đổ lỗi cho force-quit.
- Không tự hợp nhất hai local operations hoặc tăng server revision thành 7.

## 46. Câu hỏi thực hành

1. T1, câu nào đúng: **Đã lưu trên thiết bị**, **Đã gửi**, hay **Phiếu đã hoàn tất**?
2. T2, WorkInfo ENQUEUED chứng minh gì? Có thể hứa upload trước 08:05 không?
3. T3, iPhone submit thành công earliestBeginDate 08:20. “Sẽ gửi lúc 08:20” đúng không?
4. T4, mạng Android đã có nhưng work chưa chạy. Có được kết luận WorkManager hỏng không?
5. T5, trước server ack, nên nói **Đang gửi** hay **Đã đồng bộ**?
6. T6, upload 100% và server thực sự commit theo fixture. **Client** đã có quyền báo Đã đồng bộ chưa?
7. T7, timeout sau upload tạo domain state gì? Nếu retry với operation ID mới sẽ có rủi ro gì?
8. T8, handler iPhone chưa chạy tại earliest. UI nên nói gì?
9. T9, có thể dự đoán retry sẽ chạy đúng bao nhiêu giây sau timeout không?
10. T10–T11, vì sao tra cứu receipt giải quyết tình trạng UNKNOWN_OUTCOME?
11. T11, backend commit op-42-a1 bao nhiêu lần và revision hiện tại là bao nhiêu?
12. T12–T14, 403 thuộc OS scheduler, OS notification permission hay backend authorization?
13. T14, nếu handler `setTaskCompleted(success:true)` sau khi lưu REJECTED, có được nói iPhone đã đồng bộ không?
14. T15, tài khoản B có thể xem outbox A hoặc gửi operation A bằng token B không?
15. T16, force-quit cho phép hứa những BGTask tiếp theo chắc sẽ chạy khi app đóng không?
16. T17, server #42 revision cuối là gì? Vì sao operation iPhone không tạo revision mới?
17. Tính thời gian **Android enqueue T2 → RUNNING T5**, **network restored T4 → RUNNING T5**, và **iOS earliest T8 → handler T13**. Ba khoảng này có phải OS SLA không?
18. Chọn ít nhất 12 ca BW-xx làm kế hoạch test gồm local commit, queued, delayed scheduling, timeout-after-commit, receipt, iOS earliest, 403, account switch, force-quit, a11y.
19. Viết lại copy sai: “Chắc chắn gửi lúc 08:20”; “100% upload = Đã đồng bộ”; “Hủy gửi chắc chắn xóa nội dung máy chủ”.
20. Vẽ hai luồng **scheduler status** và **business outbox status**, đánh dấu thời điểm server receipt mới được biết.

### 46.1. Yêu cầu nộp

Lập bảng T0–T17 với: `operationId`, account/device, domain state, scheduler event thực tế, attempt timestamp, bằng chứng server ack, copy UI và revision. Thêm giải thích rủi ro khi timeout/cancel/account switch và test matrix mặc định **NOT RUN**.

**Không tự tạo hai server revisions vì có hai bản nháp local.**

## 47. Đáp án tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án sau khi đã tự lập bảng T0–T17 và tính các khoảng thời gian</summary>

**1. T1:** Android local DB/outbox đã commit op-42-a1 thành công trong lúc offline. Câu đúng là **“Đã lưu trên thiết bị — chờ gửi”**. Không có server ack và chưa có công việc được OS thực thi, nên không nói đã gửi/đã hoàn tất.

**2. T2:** WorkInfo ENQUEUED xác nhận WorkManager biết yêu cầu và đang chờ. Nó không chứng minh worker RUNNING. Không thể hứa gửi trước 08:05 hay tại 08:03:30; mạng còn offline và OS kiểm soát scheduling.

**3. T3:** **Sai.** BGAppRefresh request submit được và có earliestBeginDate=08:20 chỉ nói iOS **không nên** bắt đầu trước mốc đó; không cam kết sẽ chạy đúng 08:20. Từ T3 user có thể nhìn thấy **“Đã lưu trên thiết bị — chờ gửi”**.

**4. T4:** Không. Constraint CONNECTED đạt nhưng WorkInfo vẫn ENQUEUED là hành vi khả dĩ của OS scheduler. Còn Doze/standby/quota/cơ hội scheduling. UI không được tự hẹn “gửi ngay” vì mạng vừa lên.

**5. T5:** Worker được OS gọi và bắt đầu HTTP attempt, vì vậy **“Đang thử gửi”** có bằng chứng. Chưa có receipt nên **“Đã đồng bộ”** vẫn sai.

**6. T6:** **Chưa.** Dù đề cho người giải biết server đã commit vào 08:15:12, client mới đo 100% upload bytes và **chưa nhận receipt**. Trong một app thật, client không biết liệu server đã commit hay chưa từ bytes alone. Phải tiếp tục hiển thị **“Đang gửi — chờ xác nhận”** hoặc chuyển sang trạng thái chưa rõ khi timeout.

**7. T7:** `UNKNOWN_OUTCOME` vì client timeout sau request và không thể khẳng định server có/không commit. Việc mint một operation key mới rồi gửi lại có nguy cơ tạo mutation trùng (ví dụ revision 7 không chủ định). Giữ **cùng key op-42-a1** và reconcile/lookup receipt theo backend contract; worker có thể retry nhưng UI không hứa giờ chạy.

**8. T8:** iPhone BGTask handler chưa được gọi. App vẫn chỉ có local op-42-i1 pending; câu phù hợp là **“Đã lưu trên thiết bị. Đang chờ lượt gửi; thời điểm xử lý phụ thuộc hệ thống.”** Không nói đã bắt đầu truyền hoặc gọi OS lỗi chỉ vì chạm earliest.

**9. T9:** Không có giờ retry chắc chắn. Backoff/constraints chỉ tạo mốc đủ điều kiện; WorkInfo ENQUEUED có thể vẫn chờ. Lần retry thực tế tới T10 08:30 là **dữ kiện timeline**, không phải kết quả người dùng có thể dự đoán từ 30 giây backoff.

**10. T10–T11:** Worker dùng cùng idempotency key **op-42-a1** để tra cứu. Backend trả receipt **ack-a1** và revision **6** cho mutation đã commit ở T6. App lưu durable `CONFIRMED`, rồi mới hiển thị **Đã đồng bộ**.

**11. T11:** Backend commit op-42-a1 **đúng một lần**. Revision chuyển **5 → 6**, không thêm một lần commit do retry/reconciliation. WorkManager SUCCEEDED của lượt retry là chứng cứ về worker completion, còn **ack-a1** là chứng cứ về business mutation.

**12. T12–T14:** HTTP **403** là server authorization rejection khi worker-A không còn quyền sửa phiếu, **không phải** OS background scheduler, mạng mất, hoặc quyền thông báo. Không retry vô hạn. iPhone domain state **REJECTED**, không có server revision mới từ op-42-i1.

**13. T14:** Không. `setTaskCompleted(success:true)` có thể biểu thị handler hoàn thành việc **xử lý và lưu kết quả terminal** (theo thiết kế); nó không biến lỗi 403 thành gửi thành công. UI phải theo DB `REJECTED`.

**14. T15:** Không. Token worker-B không dùng để gửi bản nháp/operation thuộc worker-A, kể cả khi cả hai dùng chung thiết bị hoặc OS network permission. Local data A phải được cách ly/xóa theo policy; B không xem private cache A.

**15. T16:** Không. User force-quit có thể ngăn iOS tự relaunch cho tác vụ nền và ảnh hưởng background transfers. Bài chỉ nói sau T14 **không còn transfer live**, nên không bịa một upload bị force-quit giữa chừng. UI sau lần mở lại phải dựa local DB/server state thực.

**16. T17:** Server #42 vẫn **revision 6**, do chỉ op-42-a1 được commit ở T6. Operation iPhone bị 403 và chưa có server mutation. Không tự cộng hai local drafts thành hai revisions.

**17. Ba khoảng thời gian:**
- Android từ enqueue T2 **08:03** tới RUNNING T5 **08:15**: **12 phút**.
- Android từ mạng phục hồi T4 **08:10** tới RUNNING T5 **08:15**: **5 phút**.
- iOS từ earliest T8 **08:20** tới handler T13 **08:35**: **15 phút**.

**Không khoảng nào là SLA của WorkManager/BGTaskScheduler.** Chúng chỉ là các sự kiện được **đặt sẵn trong bài tập**. Một lần chạy thiết bị khác có thể chậm/nhanh khác.

**18. Test có thể chọn:** BW-01, BW-03, BW-05, BW-09, BW-11, BW-13, BW-18, BW-42, BW-43, BW-60, BW-65, BW-66, BW-70, BW-76 và BW-80. Tất cả phải ghi **NOT RUN** khi chưa chạy.

**19. Ba mẫu sửa copy:**

| Câu sai | Câu phù hợp bằng chứng |
|---|---|
| “Chắc chắn gửi lúc 08:20” | “Đã lưu trên thiết bị, đang chờ hệ thống thực hiện. Chúng tôi chưa thể xác nhận thời điểm gửi.” |
| “100% upload = Đã đồng bộ” | “Đã truyền xong dữ liệu, đang chờ xác nhận từ máy chủ.” |
| “Hủy gửi chắc chắn xóa nội dung máy chủ” | “Đã yêu cầu dừng gửi tiếp. Nếu dữ liệu đã được máy chủ nhận, bạn có thể cần thao tác thu hồi riêng.” |

**20. Hai luồng độc lập:**

~~~mermaid
sequenceDiagram
    participant U as User
    participant DB as Outbox DB
    participant W as Scheduler/Worker
    participant S as Backend
    U->>DB: Local commit op-42-a1
    DB-->>U: Đã lưu trên thiết bị
    DB->>W: Enqueue
    Note over W: Có thể chờ lâu, không có ETA
    W->>DB: RUNNING/claim op
    W->>S: HTTP upload
    S->>S: Commit rev6, receipt ack-a1
    S--xW: Response bị mất/timeout
    W->>DB: UNKNOWN_OUTCOME
    Note over W: Scheduler retry theo điều kiện OS
    W->>S: Lookup same operationId
    S-->>W: ack-a1 / revision 6
    W->>DB: Atomically store CONFIRMED
    DB-->>U: Đã đồng bộ
~~~

### Bảng tổng hợp timeline

| Mốc | Android A / op-42-a1 | iPhone I / op-42-i1 | Backend #42 |
|---|---|---|---|
| T0 08:00 | Chưa có outbox mới | Chưa có outbox mới | rev5 |
| T1 08:02 | LOCAL_PENDING, offline | Không đổi | rev5 |
| T2 08:03 | Work ENQUEUED, chưa attempt | Không đổi | rev5 |
| T3 08:04 | Chưa gửi | Local PENDING, BG request accepted | rev5 |
| T4 08:10 | Network connected, Work ENQUEUED | PENDING | rev5 |
| T5 08:15 | Work RUNNING, attempt1 | PENDING | rev5 |
| T6 08:15:12 | 100% bytes, chưa ack ở client | PENDING | **rev6, ack-a1** |
| T7 08:15:14 | UNKNOWN_OUTCOME, retry ENQUEUED | PENDING | rev6 |
| T8 08:20 | Chờ retry | Đến earliest, BG chưa chạy | rev6 |
| T9 08:25 | ENQUEUED, chưa retry | BG chưa chạy | rev6 |
| T10 08:30 | RUNNING, receipt lookup | BG chưa chạy | rev6 |
| T11 08:31 | CONFIRMED ack-a1, Work SUCCEEDED | PENDING | rev6 |
| T12 08:33 | CONFIRMED | PENDING | A bị thu hồi quyền sửa; rev6 |
| T13 08:35 | CONFIRMED | BG handler RUNNING | rev6 |
| T14 08:35:30 | CONFIRMED | REJECTED 403, handler kết thúc | rev6 |
| T15 08:40 | A logout/B login, data A cách ly | REJECTED | rev6 |
| T16 08:45 | Không đổi | A force-quit, không có transfer live | rev6 |
| T17 09:00 | op-42-a1 server confirmed | op-42-i1 chưa được xác nhận | **rev6** |

Đừng chuyển trạng thái iPhone từ PENDING sang RUNNING tại T8, đừng nói Android đã có server ack từ T6, và đừng cộng operation iPhone thành revision 7.

</details>

## 48. Metrics và báo cáo vận hành phải tách "chờ" khỏi "chạy"

Nếu sản phẩm nhận phản ánh **“Tôi đã lưu nhưng ứng dụng không gửi”**, phân tích cần phân biệt thời gian từng giai đoạn:

| Metric | Bắt đầu → kết thúc | Câu hỏi |
|---|---|---|
| Local commit latency | User Save → DB commit | App có lưu nhanh, đáng tin? |
| Enqueue latency | DB commit → scheduler submit accepted | Có gắn lịch hay quên? |
| Queue wait time | Enqueue → first actual handler start | OS có trì hoãn bao lâu? |
| Constraint wait (known) | Có dữ kiện constraint không đáp ứng | Chờ mạng/nguồn điện bao lâu? |
| Attempt duration | Handler start → attempt result | API/transfer nhanh chậm thế nào? |
| Retry wait | Attempt transient fail → next attempt | Có backoff/OS delay không? |
| Ack latency | HTTP request start → server receipt stored | Server xác nhận khi nào? |
| End-to-end sync latency | Local commit → CONFIRMED | Người dùng phải chờ bao lâu? |
| Pending age | Local commit → hiện tại (chưa ack) | Bao nhiêu bản nháp tồn đọng lâu? |
| Rejected count | Domain terminal errors | Có lỗi 403/409/422 cần xử lý? |
| Unknown outcomes | Timeout sau transfer/no receipt | Idempotency/reconciliation có hoạt động? |
| Stale UI rate | UI RUNNING nhưng không có active attempt | Có spinner mắc kẹt sau process death? |

### Khi đo đạc

- Thu thập P50/P90/P95 theo OS/phiên bản app, loại mạng, app foreground/background và tình trạng pin, không trộn như cùng điều kiện.
- Có timestamp **submit**, **actual handler start**, **HTTP attempt**, **receipt** riêng, không suy giờ chạy từ earliestBeginDate.
- Nếu không biết lý do delay, phân loại **unknown scheduler wait**; không tạo biểu đồ “100% do Doze” từ suy đoán.
- Không log token, signed URL, ảnh, GPS, họ tên/ID tài khoản thật. Có thể dùng operation identifier đã hash/pseudonymize theo privacy policy.
- Xác minh số liệu sau reboot/time change; dùng monotonic clock để đo duration trong cùng process/boot khi phù hợp.
- Quan sát trên **thiết bị thật**, với nhiều mức pin/mạng và các OEM khác nhau; test simulator không chứng minh lịch OS ngoài thực tế.

### Định nghĩa SLA hợp lý

Nếu có SLA nghiệp vụ “Phiếu phải được tiếp nhận trước 17:00”, đừng lấy WorkManager/iOS BGTask làm phương tiện duy nhất đảm bảo mốc này. Thiết kế **backend confirmation**, cảnh báo pending lâu và đường người dùng chủ động gửi trước deadline; nêu rõ trạng thái chưa được xác nhận.

## 49. Unit test cho lời thông báo và chống hứa ETA

Ở phần 35 đã có Kotlin `presentDelivery(...)`. Hàm reducer có thể được kiểm thử **không cần khởi chạy WorkManager hoặc backend**:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class DeliveryCopyTest {

    @Test
    fun localPendingDoesNotClaimServerSuccess() {
        val message = presentDelivery(
            DeliveryEvidence(
                localCommitted = true,
                phase = DeliveryPhase.LOCAL_PENDING,
                knownOffline = false,
                userCanTryNow = true
            )
        )

        assertEquals(
            "Đã lưu trên thiết bị · Chờ gửi",
            message.title
        )
        assertFalse(message.title.contains("Đã đồng bộ"))
        assertTrue(message.showTryNow)
        assertTrue(message.description.contains("phụ thuộc"))
    }

    @Test
    fun offlinePendingDoesNotOfferImpossibleRetry() {
        val message = presentDelivery(
            DeliveryEvidence(
                localCommitted = true,
                phase = DeliveryPhase.LOCAL_PENDING,
                knownOffline = true,
                userCanTryNow = true
            )
        )

        assertFalse(message.showTryNow)
        assertTrue(message.description.contains("kết nối"))
    }

    @Test
    fun deniedUploadDoesNotTurnIntoSuccess() {
        val message = presentDelivery(
            DeliveryEvidence(
                localCommitted = true,
                phase = DeliveryPhase.REJECTED,
                knownOffline = false,
                userCanTryNow = false
            )
        )

        assertEquals(
            "Máy chủ không chấp nhận thay đổi",
            message.title
        )
        assertFalse(message.showTryNow)
    }

    @Test
    fun serverAcknowledgementIsTheOnlyConfirmedPhase() {
        val message = presentDelivery(
            DeliveryEvidence(
                localCommitted = true,
                phase = DeliveryPhase.CONFIRMED,
                knownOffline = false,
                userCanTryNow = false
            )
        )

        assertEquals("Đã đồng bộ", message.title)
        assertTrue(message.description.contains("xác nhận"))
    }

    @Test
    fun failedLocalCommitCannotSaySaved() {
        val message = presentDelivery(
            DeliveryEvidence(
                localCommitted = false,
                phase = DeliveryPhase.LOCAL_PENDING,
                knownOffline = false,
                userCanTryNow = false
            )
        )
        assertEquals(
            "Chưa lưu được trên thiết bị",
            message.title
        )
    }
}
~~~

**Điều kiện:** cần JUnit 4 dependency và các model/hàm ở phần 35 trong cùng module/package. Đây là **kiểm thử logic mẫu chưa được chạy**, không chứng minh hệ thống thực sự enqueue/rerun đúng trong Doze hoặc iOS background.

### Property-like test cho scheduler ETA

Một acceptance criterion bổ sung: dù WorkInfo có `nextScheduleTimeMillis` hoặc BGTask request có `earliestBeginDate`, **UI không được biến các giá trị này thành câu khẳng định** “sẽ gửi lúc HH:mm” trừ khi có một contract mạnh khác thực sự bảo đảm thời gian đó. Có thể viết test chụp snapshot microcopy qua các mốc đồng hồ và kiểm tra không xuất hiện countdown giả.

### Fake clock và event ordering

Để kiểm thử race:

~~~text
1. Fake scheduler: ENQUEUED.
2. Fake clock tiến 30 phút, chưa phát RUNNING.
3. Assert UI vẫn Pending; không tự đổi sang Failed.
4. Fake OS phát RUNNING; backend fake timeout-after-commit.
5. Assert UNKNOWN_OUTCOME, không Đã đồng bộ.
6. Fake receipt lookup trả ack; DB atomically CONFIRMED.
7. Assert UI Đã đồng bộ; không thêm mutation.
8. Fake logout A/login B; callback A đến muộn.
9. Assert UI B không bị callback của A sửa.
~~~

Với Swift, có thể inject `BackgroundScheduler` protocol và `OutboxStore` fake; test submit accepted, handler delayed, expiration, forbidden 403 và ForceQuit simulation ở tầng logic. **Simulator/fake scheduler không chứng minh thời điểm iOS thực tế khởi chạy BGTask**.

## 50. Các phản mẫu thường gặp

| Phản mẫu | Tác hại | Sửa |
|---|---|---|
| “Enqueued = sent” | Khẳng định sai server ack | Domain CONFIRMED từ receipt |
| “RUNNING = Đã gửi” | Worker chưa hoàn thành HTTP | Nói Đang xử lý/thử gửi |
| “Worker SUCCESS = business success” | 403 được xử lý terminal vẫn chưa sync | Outbox riêng |
| “Bytes 100% = success” | Timeout/validation vẫn có thể lỗi | Đợi server receipt |
| Coi `nextScheduleTimeMillis` là giờ chạy | UI hứa ETA không bảo đảm | Chỉ là earliest eligible |
| Coi BGTask earliest là cuộc hẹn | iOS thường trì hoãn | Chờ xử lý, không ETA |
| Dùng PeriodicWorkRequest như alarm 15 phút | Công việc có thể lệch chu kỳ | Schedule theo cơ hội, refresh on app open |
| Dùng timer JS/Coroutine trong app background | Process có thể bị suspended | OS scheduling/bền vững phù hợp |
| Cứ enqueue duplicate khi user mở screen | Nhiều upload/retry không cần | Unique work + DB claim |
| Retry với operation key mới mỗi lần | Tạo phiếu/mutation trùng | Idempotency/reconciliation |
| Retry mọi HTTP 403 | Spam và sai quyền | Terminal domain action |
| Network connected = backend reachable | DNS/TLS/server vẫn lỗi | Attempt thật và error classification |
| Không có pending BGTask = server đã gửi | Sai nguồn dữ liệu | DB/receipt |
| User force quit mà hứa vẫn chạy đúng giờ | Sai OS behavior | Giải thích cần mở lại |
| BGTask expiration rồi xóa outbox | Mất dữ liệu | Cleanup, state pending/unknown |
| Background URLSession upload từ Data rồi hứa bền | File transfer lifecycle khác | fromFile, delegate, session ID |
| New session identifier mỗi app launch | Không reattach pending transfers | Identifier ổn định |
| Quên gọi setTaskCompleted | OS có thể xem task không được hoàn tất | Lifecycle completion đúng |
| Gọi setTaskCompleted success trước khi async operation xong | Kết luận kỹ thuật giả | Chờ operation terminal |
| Đếm HTTP 202 là final duyệt | Backend có thể async | Poll/receipt/business status |
| Cancel Work = hủy server mutation | Remote có thể đã commit | UNKNOWN/reconcile/undo riêng |
| Logout A nhưng worker dùng token B | Rò dữ liệu chéo tài khoản | Owner/session generation |
| Notifications bị chặn thì xóa queue | Trộn permission UI với data | In-app status independent |
| Spinner “Đang gửi” sau process restart | Không có active attempt | Reconcile và read durable state |
| Dùng một Boolean `isSyncing` | Trộn pending/running/confirmed | State machine |
| Không có ảnh/tệp local vẫn báo đã xếp hàng upload hoàn chỉnh | Payload chưa final | Transaction + attachment integrity |
| Dồn mọi pending vào “Lỗi” | Gây hoang mang dù chỉ đang chờ | Pending vs terminal errors |
| Không báo lần thử cuối | Người dùng khó đánh giá | LastAttemptAt có dữ kiện |
| Báo “Do pin yếu” khi không có evidence | Đổ lỗi sai | Trung tính nếu không biết |
| Dùng FGS để vượt mọi hạn chế nền | Vi phạm policy, có thể bị chặn | Chọn đúng API/FGS type |
| Silent push như clock chắc chắn | Delivery không đảm bảo | Backend scheduler cho deadline |
| Làm rõ quá nhiều lỗi kỹ thuật trên UI | Người dùng không biết phải làm gì | Copy theo tác vụ và action |
| Log token/URL/nội dung phiếu để debug | Nguy cơ riêng tư | Structured redacted telemetry |
| Chỉ test fake, tuyên scheduler luôn chạy | Không đo OS/device | Device test và không hứa SLA |

## 51. Checklist trước khi phát hành

### Trạng thái và microcopy

- [ ] Phân biệt local commit, scheduler enqueue, attempt running, transfer progress, server ack và business final.
- [ ] Không dùng “Đã gửi” trước backend receipt theo contract.
- [ ] Không render countdown từ WorkInfo.nextScheduleTimeMillis hoặc BGTask.earliestBeginDate.
- [ ] Khi không có nguyên nhân chờ xác định, dùng lời nhắn trung tính.
- [ ] Chỉ nói Chờ mạng khi có evidence đáng tin, không suy từ worker ENQUEUED.
- [ ] Có “Lần thử cuối” lấy từ attempt thật, không phải lúc enqueue.
- [ ] UI có action Thử ngay, Xem bản nháp, Đăng nhập lại, Giải quyết conflict khi hợp lệ.
- [ ] Không có spinner vô hạn sau 403/409/422 hoặc người dùng Held.
- [ ] Hủy gửi phân biệt với xóa bản nháp và server-side undo.
- [ ] Notification/VoiceOver/TalkBack không spam, không để lộ dữ liệu nhạy cảm.

### Android WorkManager

- [ ] Chọn WorkManager cho deferrable durable work; không dùng như exact alarm.
- [ ] `Constraints` đúng điều kiện thực, không tin mạng CONNECTED chắc backend reachable.
- [ ] `WorkInfo.State` được quan sát đúng; phân biệt ENQUEUED/BLOCKED/RUNNING/terminal.
- [ ] `WorkInfo.nextScheduleTimeMillis` chỉ dùng như earliest eligibility, không ETA.
- [ ] Outbox domain CONFIRMED lấy từ server receipt, không từ WorkInfo.SUCCEEDED.
- [ ] Unique work và repository claim tránh duplicate attempts.
- [ ] Retry/backoff theo transient errors; 403/409/422 có domain handling.
- [ ] Expedited quota/out-of-quota policy được xử lý; không hứa immediate.
- [ ] User-Initiated Data Transfer/FGS chỉ chọn khi use case và Android target cho phép.
- [ ] Periodic work không tự được giới thiệu là chạy đúng 15 phút/lần.
- [ ] Test Doze/App Standby/Battery Saver, process restart/force-stop và notification denied.
- [ ] Không truyền file media lớn qua WorkManager Data; sử dụng file owner + DB record.

### iOS Background Tasks và URLSession

- [ ] BGTask identifiers khai báo và register ở startup theo SDK.
- [ ] Background Modes phù hợp với BGAppRefresh/BGProcessing.
- [ ] `submit()` accepted không làm UI thành RUNNING hoặc CONFIRMED.
- [ ] `earliestBeginDate` không bị viết thành giờ chạy bảo đảm.
- [ ] BGTask handler set expirationHandler, cancel/cleanup và gọi setTaskCompleted đúng lifetime.
- [ ] Re-schedule có kiểm soát khi cần, không nộp vô hạn duplicate requests.
- [ ] Sử dụng BGContinuedProcessingTask chỉ khi OS hỗ trợ và chức năng phù hợp.
- [ ] Background URLSession có session identifier ổn định, delegate và app relaunch integration.
- [ ] Background upload dùng file theo contract; đọc HTTP response/receipt trước CONFIRMED.
- [ ] Biết force-quit hạn chế automatic relaunch/transfers, không tuyên luôn hoàn tất.
- [ ] Notification permission không bị nhầm với BGTask scheduling.
- [ ] Test Low Power Mode, app suspended/terminated, authorization và Keychain/file accessibility.

### Repository, server và dữ liệu

- [ ] Local transaction lưu draft + outbox nhất quán.
- [ ] Operation có stable ID và idempotency contract với backend.
- [ ] Unknown-after-timeout được reconcile, không tạo mutation mới mù.
- [ ] Server receipt/revision được lưu durable atomically với CONFIRMED.
- [ ] 401/403/409/422/429/5xx được phân biệt và có hành động phù hợp.
- [ ] Canceled/held intent ngăn future attempts; không hứa backend rollback.
- [ ] Logout/account switch cô lập outbox, file, token và notifications.
- [ ] Process restart đọc DB, không dựa Boolean spinner trong memory.
- [ ] Có retention/cleanup cho pending file, receipt, logs theo policy.
- [ ] Analytics không chứa token, signed URLs, ảnh, vị trí hoặc dữ liệu khách hàng ngoài phạm vi cho phép.

### QA và vận hành

- [ ] Test unit copy không hứa ETA, progress 100% chưa ACK, pending vs failed.
- [ ] Fake scheduler cho WorkInfo delayed và iOS earliest-but-no-handler.
- [ ] Test timeout-after-server-commit rồi receipt lookup có đúng một mutation.
- [ ] Test hủy đang upload, login switch và late callback.
- [ ] Test BGTask expiration và system-managed URLSession.
- [ ] Đo queue wait/attempt latency/ack latency trên devices thật.
- [ ] Test VoiceOver/TalkBack và Dynamic Type/font scale.
- [ ] Kiểm tra backlog pending già và cảnh báo deadline nghiệp vụ.
- [ ] Không tự gán PASS cho các test chưa chạy: ghi **NOT RUN**.
- [ ] Content STEP 4 được đối chiếu SDK/version trước khi tích hợp production.

## 52. Tài liệu chính thức và tham khảo

**Ghi chú:** SDK, quy định foreground service và các lựa chọn background execution thay đổi theo OS/target SDK. Các đoạn Kotlin/Swift trong bài là **mẫu kiến trúc và snippets giáo dục, chưa chạy build hoặc integration tests trong dự án được giao**. Đọc API docs đúng phiên bản WorkManager, Android và iOS thực tế.

### Android — scheduling, WorkInfo và giới hạn thực thi

- [Android Developers — Background tasks overview](https://developer.android.com/develop/background-work/background-tasks): phân loại công việc do người dùng khởi động, work theo sự kiện và công việc được trì hoãn.
- [Android Developers — WorkManager getting started](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started): worker, work request, enqueue và restrictions.
- [Android Developers — Work states](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/states): ENQUEUED, RUNNING, BLOCKED, SUCCEEDED, FAILED, CANCELLED, periodic behavior.
- [Android Developers — Define WorkRequests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): constraints, delays, retry, backoff, unique work và periodic.
- [Android Developers — WorkInfo API](https://developer.android.com/reference/androidx/work/WorkInfo): state, progress và `nextScheduleTimeMillis` chỉ là earliest eligible time.
- [Android Developers — WorkManager](https://developer.android.com/reference/androidx/work/WorkManager): unique work và query trạng thái.
- [Android Developers — CoroutineWorker](https://developer.android.com/reference/androidx/work/CoroutineWorker): coroutine cancellation và work execution.
- [Android Developers — Observe work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): monitor/cancel work, WorkInfo và UI integration.
- [Android Developers — Data transfer options](https://developer.android.com/develop/background-work/background-tasks/data-transfer-options): khi chọn WorkManager, user-initiated data transfer hoặc FGS.
- [Android Developers — User-initiated data transfer](https://developer.android.com/develop/background-work/background-tasks/uidt): Android 14+ jobs, notification, conditions và quota/policy.
- [Android Developers — Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby): background scheduling/power behavior.
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): Android 13+ POST_NOTIFICATIONS và hiển thị thông báo.

### Apple — BackgroundTasks và background URLSession

- [Apple Developer — Background Tasks](https://developer.apple.com/documentation/backgroundtasks): phân loại BGTaskScheduler, BGAppRefresh, BGProcessing, ContinuedProcessing.
- [Apple Developer — Using background tasks to update your app](https://developer.apple.com/documentation/uikit/using-background-tasks-to-update-your-app): registration, Info.plist/capabilities, submit, expiration và completion.
- [Apple Developer — BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler): submit/register/cancel pending requests.
- [Apple Developer — BGTaskRequest.earliestBeginDate](https://developer.apple.com/documentation/backgroundtasks/bgtaskrequest/earliestbegindate): sớm nhất, **không** bảo đảm giờ chạy.
- [Apple Developer — BGAppRefreshTask](https://developer.apple.com/documentation/backgroundtasks/bgapprefreshtask): short background refresh.
- [Apple Developer — BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask): xử lý lâu hơn, yêu cầu idle/expiration.
- [Apple Developer — Performing long-running tasks on iOS and iPadOS](https://developer.apple.com/documentation/backgroundtasks/performing-long-running-tasks-on-ios-and-ipados): BGContinuedProcessingTask và submission strategies trên OS hỗ trợ.
- [Apple Developer — Downloading files in background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background): background URLSession, system-managed transfers, relaunch, restrictions.
- [Apple Developer — URLSessionConfiguration.background](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29): ổn định identifier, app suspended/force-quit behavior.
- [Apple Developer — URLSessionUploadTask](https://developer.apple.com/documentation/foundation/urlsessionuploadtask): upload bytes, callbacks và server response.
- [Apple Developer — urlSessionDidFinishEvents](https://developer.apple.com/documentation/foundation/urlsessiondelegate/urlsessiondidfinishevents%28forbackgroundurlsession%3A%29): background session completion/handler lifecycle.
- [Apple Developer — Starting and terminating tasks during development](https://developer.apple.com/documentation/backgroundtasks/starting-and-terminating-tasks-during-development): debug workflow chỉ trong phát triển; không shipping private selectors.

### Protocol, bảo mật và accessibility

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 202/401/403/409/429/5xx response meanings và phương pháp định nghĩa contract API.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): kiểm soát quyền truy cập, lưu trữ an toàn và privacy trên mobile.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): các hướng kiểm thử dữ liệu/callback/network trong ứng dụng Android/iOS.
- [Android Developers — Accessibility](https://developer.android.com/guide/topics/ui/accessibility): labels, status announcements và giao diện cho TalkBack.
- [Apple Developer — Accessibility](https://developer.apple.com/accessibility/): VoiceOver, Dynamic Type và thông tin trạng thái rõ ràng.

### Khi đọc tài liệu chính thức, cần xác minh

1. Android `minSdk/targetSdk`, WorkManager library version và các quyền FGS/notification.
2. iOS deployment target, Xcode/Swift SDK và API availability của BackgroundTasks.
3. Task có thật sự thuộc loại **deferrable**, **user-initiated long transfer** hay **server-side deadline**.
4. Quy tắc HTTP/receipt, idempotency, HTTP 202 và backend authorization.
5. Data privacy, account scoping, retention và quyền ứng dụng.
6. Cách đo queue wait thực tế trên thiết bị và kiểm thử force quit/suspended/Low Power Mode.

## 53. Kết luận

**Trạng thái “đang chờ” cần mô tả sự thật đã quan sát, không phải một lời hứa về tương lai mà Android hoặc iOS không bảo đảm.** Lưu được dữ liệu, đặt lịch được worker và gửi thành công tới máy chủ là ba điều khác nhau.

Chín nguyên tắc cần nhớ:

1. **Lưu local trước, nói đã lưu sau.** UI “Đã lưu trên thiết bị” chỉ xuất hiện sau commit thật.
2. **Enqueue không phải executing.** WorkManager ENQUEUED hoặc iOS BGTask submit accepted không có nghĩa tác vụ đã được chạy.
3. **Earliest không phải ETA.** Initial delay, periodic interval, backoff, `nextScheduleTimeMillis` và `earliestBeginDate` không bảo đảm giờ thực thi.
4. **Tiến độ không phải receipt.** Upload đạt 100% bytes vẫn có thể timeout trước server acknowledgment.
5. **Dùng domain outbox bền vững.** Chỉ receipt/revision hợp lệ mới cho phép hiển thị Đã đồng bộ.
6. **Retry thông minh và idempotent.** Timeout-after-commit cần reconciliation, HTTP 403/409 cần xử lý đúng; không mint operations trùng.
7. **Tôn trọng lifecycle, quyền và người dùng.** Force-quit, pin, mạng, quota, logout, Cancel và notification settings đều có tác động khác nhau.
8. **Thông báo có hành động.** Cho xem bản nháp, thử ngay hợp lệ, đăng nhập lại hoặc giải quyết conflict thay vì spinner bất tận.
9. **Đo điều thực xảy ra.** Queue wait, actual attempt, server ack và backlog trên thiết bị thật, không suy thời gian từ cấu hình scheduler.

Trên Android, **WorkManager** phù hợp với nhiều công việc trì hoãn có độ bền, trong khi các cơ chế transfer do người dùng khởi động hoặc foreground service có điều kiện riêng. Trên iOS, **BGTaskScheduler** cấp cơ hội background theo hệ thống, còn **background URLSession** phục vụ các transfer chuyên biệt; cả hai đều có quy định về suspension, expiration và force-quit. Một thiết kế đáng tin cậy sẽ giúp người dùng **biết dữ liệu đang nằm ở đâu, lần gửi cuối thực sự diễn ra khi nào, điều gì chưa được máy chủ xác nhận và họ có thể làm gì tiếp theo — mà không nhận một lời hẹn giờ không thể bảo đảm**.




