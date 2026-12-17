# Làm việc với log, inspector và công cụ chẩn đoán ban đầu

Trong quá trình thiết kế, kiểm thử và phát hành ứng dụng **Android và iOS**, nhiều lỗi không xuất hiện ngay trong lúc biên dịch: nút bấm không phản hồi, giao diện hiển thị sai, quyền truy cập bị từ chối, bản nháp ngoại tuyến không được đồng bộ, ứng dụng treo khi mở camera hoặc tiến trình bị hệ điều hành kết thúc trong nền. Để xử lý những lỗi đó, lập trình viên cần biết **quan sát dữ kiện trước khi sửa mã**.

Ba nhóm công cụ cơ bản phục vụ các câu hỏi khác nhau:

- **Log (nhật ký):** đã xảy ra sự kiện gì, theo trình tự nào và với kết quả nào?
- **Inspector và debugger:** trạng thái đang chạy của giao diện, cơ sở dữ liệu, lời gọi mạng, biến và call stack ra sao?
- **Profiler/diagnostics:** tài nguyên CPU, bộ nhớ, luồng và thời gian phản hồi có bất thường không?

Bài học thuộc chương **Môi trường phát triển** của lĩnh vực phát triển ứng dụng di động, tập trung vào công cụ của Android Studio/SDK và Xcode, cách thu thập bằng chứng an toàn, cùng quy trình xử lý lỗi liên quan vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền. Đây là quy trình **chẩn đoán ban đầu**, tạo nền tảng trước khi sử dụng các hệ thống quan sát vận hành chuyên sâu.

## 1. Chẩn đoán lỗi là một quy trình kiểm chứng giả thuyết

Một báo cáo “đồng bộ không chạy” chưa phải là nguyên nhân. Nó có thể do thiết bị mất mạng, người dùng thu hồi quyền, bản nháp chưa được lưu, job chưa được xếp lịch, server đã xử lý nhưng UI không cập nhật hoặc hệ điều hành chưa cấp cơ hội chạy công việc nền.

Quy trình chuẩn:

~~~mermaid
flowchart TD
    A["Mô tả triệu chứng và kết quả mong đợi"] --> B["Tái hiện có kiểm soát"]
    B --> C["Ghi môi trường, thời điểm, bản build"]
    C --> D["Xem log và stack trace"]
    D --> E["Dùng inspector/debugger xem trạng thái"]
    E --> F["Đặt giả thuyết nguyên nhân"]
    F --> G["Đo hoặc thay đổi một yếu tố để xác minh"]
    G --> H{"Giả thuyết được hỗ trợ?"}
    H -->|"Chưa"| D
    H -->|"Có"| I["Sửa nguyên nhân và chạy test hồi quy"]
    I --> J["Lưu bằng chứng, kết quả và giới hạn"]
~~~

**Một log lỗi không tự chứng minh nguyên nhân.** Ví dụ `SocketTimeoutException` có thể là kết quả của mạng chậm, server quá tải hoặc timeout cấu hình quá thấp. Nếu UI hiển thị vòng xoay mãi trong khi repository đã ghi `UPLOADED`, log “upload thành công” cho thấy lỗi có thể nằm ở tầng cập nhật trạng thái giao diện.

### 1.1. Phiếu tái hiện tối thiểu

| Nhóm thông tin | Phải ghi gì? | Ví dụ minh họa |
| --- | --- | --- |
| Triệu chứng | Hiện tượng có thể quan sát, không gán nguyên nhân | “Sau khi có mạng trở lại, màn hình vẫn báo đang đồng bộ.” |
| Kết quả mong đợi | Một tiêu chí kiểm chứng rõ | “Sau khi job hoàn tất, trạng thái phiếu hiển thị Đã đồng bộ.” |
| Bản build | App version, build number, debug/release, commit nếu có | `1.3.0 (42)`, debug |
| Môi trường | Thiết bị/giả lập, phiên bản OS, app ID, loại mạng | Android API mục tiêu hoặc phiên bản iOS đã xác nhận |
| Điều kiện ban đầu | Trạng thái đăng nhập, quyền, dữ liệu có sẵn, kết nối | Đã đăng nhập; có bản nháp; Wi-Fi tắt |
| Bước tái hiện | Các thao tác có thể lặp lại | Mở phiếu → lưu offline → Home → bật mạng → mở lại |
| Tần suất | Số lần xuất hiện trong số lần thử | 4/5 lần, không suy diễn thành tỷ lệ người dùng |
| Bằng chứng | Log đã che dữ liệu nhạy cảm, ảnh, video, stack trace, inspector | `traceId`, bản ghi phiếu, thời điểm |
| Phạm vi | Thiết bị/OS bị và không bị | Chỉ quan sát trên nhóm thiết bị đã thử |

Không nên bắt đầu bằng cách xóa dữ liệu app, reset emulator hoặc tắt toàn bộ cache nếu hành động đó làm mất tình trạng gây lỗi. Hãy giữ bản ghi ban đầu, sau đó mới thử các phương án làm sạch trên **môi trường thử nghiệm**.

## 2. Đọc log đúng nghĩa: sự kiện, mức độ và ngữ cảnh

Log tốt là **chuỗi dấu mốc có cấu trúc**. Một dòng log hữu ích thường có: thời gian, mức độ, process/thread, module hoặc tag, tên sự kiện, mã liên kết (*correlation/trace ID*), trạng thái trước/sau và mã lỗi phù hợp.

| Trường | Tác dụng | Lưu ý |
| --- | --- | --- |
| **timestamp** | Sắp xếp các sự kiện trong một thiết bị | Đồng hồ máy có thể lệch; chú ý múi giờ và đổi giờ. |
| **severity** | Lọc lỗi nghiêm trọng, cảnh báo và thông tin | Mức log là quy ước nhóm, không thay thế đánh giá tác động. |
| **tag/category** | Xác định thành phần phát log | Dùng tên ổn định như `SyncWorker`, `DraftStore`, `Auth`. |
| **process/thread** | Tìm vấn đề main thread, job chạy song song | Process ID có thể thay đổi khi hệ điều hành tạo lại process. |
| **event** | Tên hành động nhất quán | `draft_saved`, `sync_enqueued`, `sync_retry`, `sync_succeeded`. |
| **traceId** | Ghép các sự kiện cùng một lượt thao tác | Tạo ID ngẫu nhiên không chứa dữ liệu cá nhân; job retry có thể có attempt ID riêng. |
| **result/errorCode** | Phân biệt thành công, lỗi điều kiện, lỗi bất ngờ | Ưu tiên mã lỗi đã chuẩn hóa; tránh dump response và token. |

**Mức độ thường gặp:**

- **Verbose/Debug:** chi tiết phục vụ tái hiện, thường giảm hoặc tắt ở bản phát hành tùy chính sách.
- **Info/Notice:** dấu mốc có ý nghĩa như bắt đầu đồng bộ, hoàn tất migration.
- **Warning:** tình huống dự kiến nhưng cần chú ý, ví dụ retry vì không có mạng.
- **Error:** thao tác thất bại hoặc tính đúng đắn bị ảnh hưởng.
- **Fault/Assert hoặc báo cáo crash:** sự cố nghiêm trọng; ý nghĩa và cách lưu trữ tùy nền tảng, không phải mọi dòng “error” đều làm app crash.

Ví dụ log **giả định** cho một phiếu ngoại tuyến:

~~~text
09:10:02.120 INFO  DraftStore event=draft_saved trace=tr-7b2 state=PENDING
09:10:02.148 INFO  SyncQueue  event=sync_enqueued trace=tr-7b2 network=REQUIRED
09:11:25.013 WARN  SyncWorker event=sync_retry trace=tr-7b2 reason=NO_NETWORK attempt=1
09:14:01.451 INFO  SyncWorker event=sync_succeeded trace=tr-7b2 attempt=2
09:14:01.490 INFO  DraftStore event=state_updated trace=tr-7b2 state=UPLOADED
~~~

Dòng log cần thể hiện **điều ứng dụng đã xác nhận**. Không ghi “server đã lưu” chỉ vì vừa gửi request; phải nhận phản hồi/thực hiện quy trình xác nhận theo contract API. Tương tự, việc WorkManager nhận một yêu cầu chỉ có nghĩa **đã xếp lịch thành công**, chưa phải job hoàn tất.

### 2.1. Những gì tuyệt đối không nên đưa vào log

Không ghi mật khẩu, access/refresh token, mã OTP, session cookie, private key, toàn văn hồ sơ bệnh án, vị trí chính xác hay ảnh/phiếu chứa dữ liệu cá nhân nếu chúng không thật sự cần cho mục tiêu kiểm thử và không có cơ chế bảo vệ hợp lệ. Ngay cả bản debug cũng có nguy cơ bị chia sẻ qua bug report, ảnh chụp màn hình hoặc log được đính kèm vào ticket.

Các trường tưởng như vô hại như `userId`, `draftId` hoặc URL có query string cũng có thể chứa thông tin nhận dạng. Hãy dùng **trace ID ngẫu nhiên**, mã trạng thái và số lượng bản ghi; khi buộc phải dùng ID nghiệp vụ, phải phân loại dữ liệu, hạn chế quyền truy cập, thời hạn lưu và che phần nhạy cảm.

## 3. Android Studio Logcat: đọc log của đúng ứng dụng

**Logcat** là nơi xem log của Android framework và ứng dụng trong Android Studio. Nó giúp quan sát log tự ghi bằng `Log` hoặc thư viện tương đương, lỗi runtime, stack trace và thông tin hệ thống liên quan. Tùy phiên bản Android Studio, vị trí tab và giao diện có thể thay đổi.

### 3.1. Quy trình cơ bản

1. Chạy bản build có thể debug trên emulator hoặc thiết bị thật, xác nhận chọn đúng thiết bị.
2. Mở cửa sổ **Logcat** trong Android Studio, chọn đúng app/process hoặc dùng truy vấn.
3. Xóa bộ lọc quá chặt nếu không thấy gì; xác nhận app đang ghi log và log level có cho phép hiển thị.
4. Tái hiện **một** lỗi, ghi thời điểm bắt đầu/kết thúc và trace ID.
5. Lọc từ phạm vi rộng đến hẹp, sau đó đọc ngược một ít trước dòng lỗi để tìm dấu mốc đầu tiên bất thường.
6. Lưu đoạn log cần thiết đã che thông tin nhạy cảm, kèm các bước tái hiện.

Android Studio Logcat hỗ trợ truy vấn theo các khóa như `package`, `tag`, `message`, `level` và `age`. Ví dụ:

~~~text
package:mine level:ERROR
package:com.example.fieldnotes tag:FieldSync
package:mine level:WARN age:5m
~~~

`package:mine` lọc package thuộc dự án đang mở; `level:WARN` là mức warning trở lên, còn `age:5m` là log trong khoảng năm phút theo cơ chế lọc của IDE. Các điều kiện và phiên bản Android Studio có thể ảnh hưởng kết quả truy vấn; nếu log biến mất sau khi lọc, hãy nới bộ lọc trước khi kết luận code không chạy.

**Không đồng nhất tag với class name.** Một tag như `FieldSync` là nhãn do đội phát triển chọn; package, process name, PID và thread là các trường khác.

### 3.2. Thêm log có chủ đích trong Kotlin

Đoạn sau minh họa ghi dấu mốc cho thao tác đã được gọi từ repository/use case. Nó giả định có `requestId` không chứa thông tin nhận dạng cá nhân và `syncState` là trạng thái đã chuẩn hóa:

~~~kotlin
import android.util.Log

private const val SYNC_TAG = "FieldSync"

fun logSyncStarted(requestId: String, syncState: String) {
    Log.i(
        SYNC_TAG,
        "event=sync_started trace=$requestId state=$syncState"
    )
}

fun logSyncFailed(requestId: String, errorType: String) {
    // Chỉ ghi mã lỗi đã được ánh xạ; không in token,
    // request body hoặc Throwable có thể chứa dữ liệu nhạy cảm.
    Log.w(
        SYNC_TAG,
        "event=sync_failed trace=$requestId error=$errorType"
    )
}
~~~

Trong mã thực tế nên tập trung logging qua một abstraction để có thể thay cách ghi theo build variant và áp dụng bộ lọc thông tin nhạy cảm. Với lỗi bất ngờ, stack trace có ích nhưng phải xem xét nội dung exception/URL/header trước khi xuất log ra ngoài nhóm phát triển. Tránh chèn một log ở **mỗi frame UI**, mỗi lần Compose recomposition hoặc mỗi vòng lặp: log quá nhiều có thể tự làm thay đổi hiệu năng và che mất tín hiệu.

### 3.3. ADB: chẩn đoán khi IDE không đủ tiện

Trên máy có Android SDK Platform Tools và đã bật debugging/ủy quyền thiết bị phù hợp:

~~~powershell
adb devices -l
adb shell pidof -s com.example.fieldnotes
adb logcat -v threadtime
~~~

Các lệnh dùng trong terminal được chọn đúng thiết bị; nếu nhiều thiết bị đang nối, sử dụng `adb -s <serial> ...` với serial thực tế để tránh lấy log từ thiết bị khác. `pidof` có thể không trả PID nếu process chưa chạy. Định dạng `threadtime` giúp quan sát thời điểm, process/thread, tag và message. Có thể dùng thêm bộ lọc tag/level hoặc tìm text trong terminal, nhưng cần giữ cả đoạn ngữ cảnh quanh lỗi.

Một số lệnh đọc trạng thái hệ thống trên **thiết bị thử nghiệm**:

~~~powershell
adb shell dumpsys activity activities
adb shell dumpsys package com.example.fieldnotes
adb shell dumpsys jobscheduler
~~~

Đầu ra `dumpsys` có thể dài, chứa thông tin thiết bị/ứng dụng và thay đổi theo phiên bản Android. Chỉ trích phần cần thiết, che dữ liệu trước khi chia sẻ. `adb bugreport` có thể thu thập chẩn đoán rộng và nhạy cảm hơn nhiều; không mặc định đính kèm nguyên gói vào ticket công khai.

**Lưu ý:** `adb logcat -c` sẽ xóa log buffer đang có. Chỉ dùng sau khi đã lưu bằng chứng quan trọng trên môi trường thử nghiệm; nhiều khi không cần xóa log để lọc lỗi.

### 3.4. Đọc stack trace crash và ANR

Một crash Java/Kotlin thường có tên exception, thông điệp và chuỗi frame. Quy trình:

1. Tìm nguyên nhân gốc, gồm các đoạn `Caused by` khi có.
2. Tìm frame đầu tiên thuộc mã nguồn ứng dụng có ý nghĩa, xác định file/line và trạng thái thực tế.
3. Đọc log trước crash: permission, network response, input hay thay đổi lifecycle nào đã xảy ra?
4. Kiểm tra điều kiện tái hiện, đừng chỉ bọc toàn bộ bằng `try/catch` rồi bỏ qua.

**ANR (Application Not Responding)** không đồng nghĩa crash do exception. Với ứng dụng đứng hình, xem main thread stack, lock contention, I/O/CPU trên main thread; có thể cần profiler và trace thay vì chờ log exception.

Khi nhận crash release có obfuscation, cần đúng **mapping file R8/ProGuard** của bản build để khôi phục stack trace dễ hiểu; chỉ dựa vào tên class đã rút gọn có thể chẩn đoán sai.

## 4. Android Inspector: nhìn trạng thái đang chạy

Một log nói “đã lưu bản nháp” không bảo đảm database có dòng dữ liệu mong muốn; log “request gửi thành công” cũng không đồng nghĩa UI hiển thị đúng. **Inspector** giúp đối chiếu trạng thái thực tế ở từng tầng.

| Công cụ | Quan sát | Câu hỏi điển hình |
| --- | --- | --- |
| **Layout Inspector** | View/Compose hierarchy, thuộc tính, kích thước, trạng thái hiển thị; một số phiên bản cho phép xem recomposition | “Vì sao nút nằm ngoài màn hình hoặc Compose không cập nhật?” |
| **Database Inspector** | Bảng và truy vấn SQLite/Room của app đang chạy | “Phiếu có thật trong DB? State là PENDING hay UPLOADED?” |
| **Network Inspector** | Hoạt động mạng ứng dụng ở các client/thiết bị được hỗ trợ | “Request nào xảy ra, lúc nào, status/latency ra sao?” |
| **Background Task Inspector** | Worker/Job/Alarm theo hỗ trợ của công cụ | “WorkManager job đang chờ, retry hay hoàn thành?” |
| **Debugger/Profiler** | Breakpoint, biến, thread, CPU/memory/allocations | “Điểm nào đổi state sai hoặc làm main thread bị chặn?” |

Các công cụ này chủ yếu quan sát **process đang chạy**. Không thấy dữ liệu trong Inspector có thể do chọn sai process, công cụ không hỗ trợ thư viện/OS, hoặc app đã kết thúc process. Đừng suy diễn một kết quả vắng mặt thành “không có request/không có database”.

### 4.1. Layout Inspector với View và Jetpack Compose

Khi màn hình hiển thị sai:

1. Chạy app ở màn hình có lỗi và mở **Layout Inspector** trong Android Studio.
2. Chọn node UI bị ảnh hưởng; xem view tree, kích thước, thuộc tính và lớp cha.
3. Nếu dùng Compose, kiểm tra node và dữ liệu recomposition/skipped khi công cụ và cấu hình hỗ trợ.
4. So sánh với thiết bị có kích thước nhỏ, font scale lớn, dark mode hoặc chế độ trợ năng.
5. Chốt giả thuyết: bị che bởi lớp khác, constraint sai, state không được quan sát hay logic điều kiện ẩn phần tử?

**Ví dụ:** log cho thấy `isLoading=false` nhưng spinner vẫn xuất hiện. Layout Inspector giúp xác nhận spinner node vẫn tồn tại/visible; sau đó đặt breakpoint vào code bind state để kiểm tra UI có đọc snapshot cũ hay chưa subscribe cập nhật.

Việc mở inspector có thể khiến ứng dụng khởi động lại một phần để bật thuộc tính debug theo cấu hình công cụ; hãy ghi nhận nếu trạng thái lỗi biến mất sau khi attach inspector.

### 4.2. Database Inspector với Room/SQLite

Trong Android Studio, chọn **View → Tool Windows → App Inspection → Database Inspector** hoặc vị trí tương ứng của phiên bản IDE. Công cụ được thiết kế cho SQLite hệ thống và Room dựa trên SQLite, có giới hạn hỗ trợ thiết bị/phiên bản; tài liệu chính thức nêu Android API 26+ cho Database Inspector hiện hành.

Giả sử trong database thử nghiệm có bảng:

~~~sql
CREATE TABLE drafts (
    draft_id TEXT PRIMARY KEY,
    sync_state TEXT NOT NULL,
    retry_count INTEGER NOT NULL DEFAULT 0
);
~~~

Truy vấn đọc:

~~~sql
SELECT draft_id, sync_state, retry_count
FROM drafts
WHERE draft_id = 'F-204';
~~~

Với dữ liệu giả định, kết quả:

| draft_id | sync_state | retry_count |
| --- | --- | ---: |
| F-204 | UPLOADED | 1 |

Nếu UI vẫn hiện “Đang chờ”, có bằng chứng rằng dữ liệu dưới tầng storage đã cập nhật; cần kiểm tra ViewModel/Flow/state observation và điều kiện render.

**Cẩn trọng:** Database Inspector có thể cho phép **sửa dữ liệu đang chạy**. Việc sửa trực tiếp giúp thử giả thuyết nhưng sẽ thay đổi trạng thái và có thể kích hoạt observer, khiến không còn tái hiện nguyên bản. Chỉ sửa trong dữ liệu thử nghiệm, ghi rõ thao tác, không dùng làm biện pháp sửa dữ liệu người dùng.

### 4.3. Network Inspector và giới hạn quan sát

Trong **App Inspection → Network Inspector**, chọn process và khoảng thời gian có yêu cầu. Xem timeline để đối chiếu lúc gửi, phản hồi và độ trễ. Tính năng và mức độ chi tiết phụ thuộc phiên bản Android Studio, client mạng, Android API và cách thực hiện request; một số luồng native/custom có thể không được công cụ hiển thị đầy đủ.

Để chẩn đoán, đối chiếu:

- log `sync_started` với **có/không có** hoạt động mạng quan sát được;
- HTTP status, loại lỗi và thời gian request nếu công cụ cung cấp;
- event update database sau response;
- retry có cùng idempotency key không.

**Không lấy network trace như một bằng chứng tuyệt đối về nội dung dữ liệu trên server.** Server có thể nhận request và xử lý rồi kết nối bị đứt trước khi client nhận response. Kiểm tra contract, log server được phép truy cập và idempotency khi lỗi có thể tạo trùng giao dịch.

### 4.4. Background Task Inspector và WorkManager

Khi dùng WorkManager, **Background Task Inspector** giúp xem các Worker, trạng thái, số lần thử và chuỗi công việc trong điều kiện công cụ hỗ trợ. Theo tài liệu Android, tính năng kiểm tra Worker áp dụng WorkManager 2.5.0+ và Android API 26+.

Cần phân biệt:

- **ENQUEUED:** đã được xếp lịch, chưa chứng minh đã chạy.
- **RUNNING:** một lần thực thi đang diễn ra.
- **SUCCEEDED:** Worker đã báo thành công; còn cần kiểm tra business state nếu yêu cầu.
- **FAILED/CANCELLED:** có thể là lỗi nghiệp vụ, lệnh hủy, constraint hoặc logic retry không đúng.
- **BLOCKED:** công việc đang phụ thuộc công việc khác trong chain.

Việc hệ điều hành chưa chạy ngay khi thiết bị có mạng **không tự chứng minh WorkManager hỏng**. Job bị điều phối theo pin, mạng, trạng thái ứng dụng và các giới hạn Android; phải xem constraint, retry/backoff và điều kiện hệ thống.

## 5. Android Debugger, Profiler và công cụ cảnh báo sớm

**Breakpoint** tạm dừng luồng để xem call stack, biến và biểu thức tại thời điểm cụ thể. Chọn nơi gần lúc state chuyển từ đúng sang sai, ví dụ sau khi repository trả kết quả nhưng trước khi ViewModel phát UI state. Nếu đặt breakpoint trong mã bất đồng bộ, chú ý việc dừng debugger có thể làm thay đổi timeout, lịch chạy và tương tác thread.

**CPU Profiler:** dùng khi UI chậm, app khởi động lâu hoặc một thao tác chiếm CPU bất thường. Tìm hàm tiêu tốn thời gian, main thread và luồng nền liên quan.

**Memory Profiler:** dùng khi bộ nhớ tăng sau mỗi lần mở/đóng màn hình. Xem object count, allocation và đường giữ tham chiếu; không kết luận leak chỉ vì GC chưa chạy tức thì.

**StrictMode:** có thể bật trong bản debug để phát hiện một số thao tác có khả năng gây giật như disk/network access trên main thread. Ví dụ minh họa (đặt trong nhánh debug của app, imports và dependency được cấu hình đầy đủ):

~~~kotlin
if (BuildConfig.DEBUG) {
    StrictMode.setThreadPolicy(
        StrictMode.ThreadPolicy.Builder()
            .detectAll()
            .penaltyLog()
            .build()
    )
}
~~~

Phải đọc cảnh báo trong ngữ cảnh và đo ảnh hưởng thực tế. `StrictMode` không phát hiện mọi vấn đề hiệu năng, cũng không thay thế test trên thiết bị thật.

**Android System Trace/Perfetto** hữu ích khi cần tìm vấn đề scheduler, rendering hoặc luồng phức tạp; đó là bước mở rộng sau khi log, breakpoint và profiler cơ bản chưa đủ.

## 6. iOS: Xcode debug console và unified logging

Trên iOS, **Xcode Debug console** hiển thị log khi chạy app với debugger; **Console.app** và các công cụ thuộc unified logging cho phép xem log thiết bị trong điều kiện phù hợp. Swift cung cấp `Logger` thuộc framework `OSLog` với *subsystem* và *category* để nhóm sự kiện.

### 6.1. Viết log trong Swift có phân loại

~~~swift
import Foundation
import OSLog

private let syncLogger = Logger(
    subsystem: Bundle.main.bundleIdentifier ?? "com.example.fieldnotes",
    category: "sync"
)

func reportSyncStarted(traceId: String) {
    // traceId là ID ngẫu nhiên không chứa dữ liệu cá nhân.
    syncLogger.info(
        "event=sync_started trace=\(traceId, privacy: .public)"
    )
}

func reportSyncError(errorCode: String, traceId: String) {
    syncLogger.error(
        "event=sync_failed trace=\(traceId, privacy: .public) code=\(errorCode, privacy: .public)"
    )
}
~~~

Chỉ sử dụng `privacy: .public` với giá trị đã xác nhận không nhạy cảm. Khi có dữ liệu riêng tư, tránh ghi hoặc dùng chính sách che phù hợp, ví dụ `privacy: .private`, và kiểm tra khả năng truy xuất/hiển thị log theo môi trường. Không dùng `error.localizedDescription` hay toàn bộ JSON response như một cách mặc định để debug vì có thể chứa dữ liệu người dùng.

Unified logging có các mức như debug, info, notice, error, fault; mức log ảnh hưởng việc lưu và hiển thị log. **Không thấy một dòng debug trong log lưu trữ không có nghĩa lời gọi chưa từng chạy.** Hãy xem cấu hình log và bộ lọc, kiểm tra đúng process, subsystem/category trước.

### 6.2. Theo dõi log khi chạy trên simulator hoặc thiết bị

- Trong Xcode: chạy app từ đúng scheme, mở **Debug area/Console**, lọc theo tên event hoặc subsystem/category khi giao diện cho phép.
- Trên Mac: **Console.app** có thể xem log của thiết bị kết nối nếu quyền và cấu hình phù hợp; chỉ xuất thông tin cần thiết.
- Với simulator đang boot, trong terminal macOS đã cài Xcode Command Line Tools, có thể dùng:

~~~bash
xcrun simctl list devices booted
xcrun simctl spawn booted log stream \
  --style compact \
  --level info \
  --predicate 'subsystem == "com.example.fieldnotes"'
~~~

Đây là ví dụ **chạy trên macOS**, không phải lệnh PowerShell Windows. Thay subsystem bằng giá trị thực của app và đảm bảo chỉ có simulator mục tiêu hoặc chọn đúng thiết bị. Nếu log không xuất hiện, kiểm tra log level, process và quyền truy xuất thay vì kết luận app không ghi.

### 6.3. Xcode debugger và LLDB

Khi chạy dưới debugger, đặt breakpoint tại nơi nhận kết quả API, lưu database hoặc chuyển state. Dùng cửa sổ Variables và call stack để trả lời “đến đây biến có giá trị gì?” và “code được gọi từ nhánh nào?”. Một số lệnh LLDB thường gặp tại breakpoint:

~~~text
(lldb) bt
(lldb) thread backtrace all
(lldb) frame variable
(lldb) po viewModel
~~~

`bt` xem call stack thread hiện tại; `thread backtrace all` xem tất cả thread; `frame variable` xem biến trong frame; `po` đánh giá/in mô tả đối tượng ở ngữ cảnh phù hợp. Lệnh `po viewModel` chỉ hoạt động khi biến tồn tại trong phạm vi dừng và debugger có thể đánh giá biểu thức. Không nên dựa vào kết quả `po` khi code bị tối ưu hóa hoặc biểu thức có side effect mà chưa hiểu tác động.

**Exception breakpoint** và breakpoint có điều kiện hỗ trợ thu hẹp nhánh lỗi. Khi Xcode dừng trong mã framework, hãy lần theo stack tới nơi code của ứng dụng gọi vào, thay vì sửa ngẫu nhiên cấu hình project.

## 7. Xcode inspectors và Instruments

| Công cụ | Khi sử dụng | Cách đọc kết quả |
| --- | --- | --- |
| **Debug View Hierarchy** | UI bị che, lệch khung hoặc constraint sai | Xem cây UIKit/SwiftUI view được render và các thuộc tính/frame ở trạng thái đang chạy. |
| **Debug Memory Graph** | Controller/ViewModel còn sống dù đã đóng | Tìm strong references/retain cycle và owner ngoài ý muốn. |
| **Debug Navigator gauges** | Theo dõi CPU, memory và tài nguyên ở mức cơ bản | Xem xu hướng trong phiên debug; số đo simulator không đại diện đầy đủ thiết bị thật. |
| **Instruments – Time Profiler** | Tìm CPU nóng hoặc main thread bận | Đọc call tree và đoạn thời gian trùng với thao tác chậm. |
| **Instruments – Allocations/Leaks** | Memory tăng dần, object không giải phóng | Xem allocation pattern và đường giữ object, xác nhận sau khi flow kết thúc. |
| **Instruments – Hangs/System Trace tùy cấu hình** | UI treo, chờ lock hoặc lịch chạy bất thường | Đối chiếu main thread, thread khác, timeline của sự kiện. |
| **Crash/hang reports & symbolication** | Lỗi ở TestFlight hoặc bản phát hành | Dùng đúng dSYM/bản build để đọc stack có tên hàm và dòng phù hợp. |

### 7.1. Ví dụ: ViewController không được giải phóng

Một màn hình đăng ký block callback với service sống dài. Sau khi đóng màn hình nhiều lần, số instance ViewController trong Memory Graph tăng, và đường tham chiếu:

~~~text
App service
  → callback/subscription
  → closure captures self strongly
  → OldViewController
  → view hierarchy
~~~

Nghi vấn là callback giữ mạnh ViewController. Giải pháp có thể gồm `[weak self]` và/hoặc hủy subscription theo owner; **chỉ thêm weak không tự hủy timer, sensor hoặc network operation**. Xác minh bằng cách tái hiện rồi kiểm tra số instance và memory graph, không khẳng định leak chỉ vì memory gauge tăng trong một lần chạy.

### 7.2. Ví dụ: màn hình đứng hình

Log cho thấy `view_appeared` nhưng không có `first_frame_ready` trong thời gian mong đợi. Dùng breakpoint/thời gian hoặc Instruments để kiểm tra main thread có đang giải mã ảnh lớn, làm việc với database đồng bộ hoặc bị khóa bởi một thread khác không.

Không kết luận “SwiftUI render chậm” chỉ từ cảm giác. Cần đặt mốc bắt đầu/kết thúc, xác định call stack và đo lại trên thiết bị đại diện sau khi sửa.

### 7.3. iOS tác vụ nền và giới hạn của việc quan sát

`BGTaskScheduler` và background `URLSession` chịu quyết định của hệ thống. Debugger attach, simulator, trạng thái pin/mạng và hành động force-quit có thể làm hành vi khác môi trường thực. Do đó khi chẩn đoán job nền:

1. Ghi sự kiện **đã đăng ký/đã đề nghị** job và điều kiện request.
2. Ghi khi handler **thực sự bắt đầu**, trạng thái retry, dữ liệu đã lưu và việc hoàn tất.
3. Kiểm tra điều kiện triển khai/entitlement/background modes theo loại task.
4. Tách tình huống app bị **hệ thống kết thúc** khỏi người dùng chủ động **force-quit**.
5. Không suy ra “chưa được chạy ngay” là lỗi ứng dụng nếu OS chưa cấp cơ hội.

Nếu cần hẹn giờ chính xác, không chỉ thêm một timer/closure trong app rồi xem như đảm bảo SLA khi app ở nền.

## 8. Bảng chọn công cụ theo triệu chứng

| Triệu chứng | Thu thập bằng chứng đầu tiên | Công cụ tiếp theo | Điều cần tránh |
| --- | --- | --- | --- |
| App crash ngay sau thao tác | Stack trace, build, các event trước crash | Logcat/Xcode debugger; crash report có symbolication | Che lỗi bằng catch trống mà không giải quyết nguyên nhân. |
| App đứng/không nhận chạm | Time window, trạng thái main thread | Android CPU profiler/ANR; Xcode Instruments Hangs/Time Profiler | Suy lỗi mạng khi thật ra main thread bị chặn. |
| UI sai vị trí hoặc không đổi state | Screenshot, state, bước tái hiện | Layout Inspector/Debug View Hierarchy, breakpoint ViewModel | Chỉ sửa pixel layout khi nguồn state đã sai. |
| Dữ liệu offline biến mất | Log thao tác lưu, process restart | Database Inspector hoặc kiểm tra persistence trên iOS | Coi ViewModel/singleton RAM là lưu bền vững. |
| API trả lỗi | Mốc request, response code, network conditions | Network Inspector/URLSessionTaskMetrics và log ứng dụng phù hợp | Đăng request body/token vào ticket. |
| Permission bị từ chối | Quyền hiện tại, luồng đã xin, OS version | Log permission callback, settings, breakpoint | Tưởng quyền đã cấp lần trước sẽ giữ mãi. |
| Background sync chậm | Enqueue time, constraint, attempts, state | Android Background Task Inspector/WorkManager; iOS background handler logs | Đòi chạy đúng giờ khi hệ điều hành không bảo đảm. |
| Bộ nhớ tăng sau mở/đóng màn hình | Số instance, thao tác lặp | Android Memory Profiler, Xcode Memory Graph/Instruments | Kết luận leak chỉ dựa vào heap chưa GC. |
| Lỗi chỉ ở bản release | Version/build, môi trường và crash stack | Mapping R8/dSYM, thiết bị thực, crash diagnostics | Suy lỗi từ bản debug chưa tối ưu hóa. |

Sơ đồ quyết định nhanh:

~~~mermaid
flowchart TD
    START["Có triệu chứng tái hiện"] --> CRASH{"App crash?"}
    CRASH -->|"Có"| STACK["Đọc stack trace + log trước crash"]
    CRASH -->|"Không"| UI{"UI sai/đứng?"}
    UI -->|"Có"| INS["Layout/View inspector, debugger, profiler"]
    UI -->|"Không"| DATA{"Lưu trữ hoặc API sai?"}
    DATA -->|"Có"| DN["Database / Network inspector"]
    DATA -->|"Không"| BG["Kiểm tra lifecycle, quyền, task nền, logs"]
    STACK --> TEST["Đặt giả thuyết và thử nghiệm"]
    INS --> TEST
    DN --> TEST
    BG --> TEST
~~~

## 9. Tình huống xuyên suốt: “đồng bộ thành công nhưng UI vẫn chờ”

Giả sử ứng dụng khảo sát hiện trường chạy trên Android và iOS có chức năng lưu phiếu ngoại tuyến. Một nhân viên tạo phiếu thử **F-204**, tắt mạng, lưu bản nháp và chuyển ứng dụng xuống nền. Khi có mạng trở lại, hệ thống có thể chạy tác vụ nền; sau khi mở lại app, UI vẫn hiện “Đang đồng bộ”.

**Dữ kiện sau đây là minh họa**, không phải kết quả đo một thiết bị cụ thể.

| Thời điểm | Quan sát | Dữ kiện cần thu |
| --- | --- | --- |
| T0 | Người dùng lưu F-204 khi offline | `draft_saved` và trạng thái lưu database |
| T1 | App xếp lịch đồng bộ | `sync_enqueued`; loại constraint và ID job |
| T2 | App xuống nền; process có thể tồn tại hoặc bị hủy | Thời điểm lifecycle, process ID và trạng thái lưu |
| T3 | Mạng trở lại; worker/handler có cơ hội chạy | `sync_started`, attempts, phản hồi API |
| T4 | Đồng bộ hoàn thành | `sync_succeeded`, DB chuyển `UPLOADED` |
| T5 | Mở app, UI vẫn hiển thị `PENDING` | ViewModel/state, subscription vào DB hoặc cache trong RAM |

### 9.1. Bước chẩn đoán Android

**Bước 1 — Tìm bằng chứng lưu:** kiểm tra Logcat với tag `DraftStore` và `FieldSync`. Nếu không thấy `draft_saved`, kiểm tra ngay nhánh lưu; không vội điều tra WorkManager.

**Bước 2 — Xem database:** với Database Inspector trên thiết bị thử, truy vấn:

~~~sql
SELECT draft_id, sync_state, retry_count
FROM drafts
WHERE draft_id = 'F-204';
~~~

Nếu `sync_state=UPLOADED` thì tầng lưu đã cập nhật. Nếu vẫn `PENDING`, cần xem worker và API.

**Bước 3 — Xem job:** với WorkManager/Background Task Inspector, kiểm tra job có được enqueue, constraint, số lần thử và kết quả. Đừng nhầm `ENQUEUED` với `SUCCEEDED`.

**Bước 4 — Xem UI:** dùng breakpoint/ViewModel state và Layout Inspector. Trường hợp giả định: ViewModel chỉ đọc trạng thái một lần khi màn hình được tạo và giữ biến `isPending`, thay vì quan sát dữ liệu từ repository. Vậy UI vẫn chờ dù DB đã đổi.

**Bước 5 — Xác minh sửa:** cho UI observe Flow/StateFlow từ repository hoặc cơ chế subscription tương đương, khởi tạo với owner/lifecycle đúng, sau đó lặp lại offline → online và kiểm tra UI chuyển thành công.

### 9.2. Bước chẩn đoán iOS

**Bước 1:** đọc Xcode/OSLog theo subsystem `com.example.fieldnotes`, category `sync`, cùng trace ID.

**Bước 2:** tại điểm lưu/kết quả background handler, dùng breakpoint/LLDB xác định nguồn dữ liệu persistent có đổi từ `PENDING` sang `UPLOADED` hay chưa. Nếu không có công cụ inspector database tương đương tích hợp, thêm API kiểm thử/read-only hoặc dùng công cụ SQLite phù hợp trong môi trường thử, tránh sửa trực tiếp dữ liệu production.

**Bước 3:** xác nhận scene/SwiftUI view có quan sát đúng nguồn dữ liệu và cập nhật trên actor phù hợp. Trường hợp giả định: ViewModel giữ snapshot cũ từ lúc mở màn hình mà không reload/observe sau khi job hoàn tất.

**Bước 4:** dùng Xcode debugger/View Hierarchy xác nhận state đã tới giao diện; nếu có vấn đề block UI thì đo thêm bằng Instruments. Nếu job chưa được hệ thống chạy, phân tích chính sách BackgroundTasks/background URLSession thay vì quy lỗi cho ViewModel.

### 9.3. Kết luận từ bằng chứng, không từ phỏng đoán

Nếu có chuỗi:

~~~text
DB: F-204 = UPLOADED
Background job: SUCCEEDED (Android) / completion đã được ghi nhận (iOS)
UI state đang giữ: PENDING
~~~

thì **giả thuyết ưu tiên** là luồng cung cấp state từ repository tới UI bị cũ hoặc không phát thay đổi. Đây vẫn cần kiểm chứng bằng breakpoint/observer, không phải nguyên nhân được khẳng định trước khi kiểm thử.

Nếu DB còn `PENDING` và worker retry vì mạng, tập trung vào scheduling, response và lưu dữ liệu. **Cùng một triệu chứng có thể đòi hỏi nhánh điều tra khác nhau.**

## 10. Lỗi vòng đời, quyền truy cập và offline cần quan sát thế nào?

### 10.1. Vòng đời và process death

Một màn hình được tạo lại khi xoay Android **không đồng nghĩa process đã chết**. iOS có thể suspend/terminate process tùy trạng thái. Vì vậy log nên ghi sự kiện lifecycle quan trọng cùng process ID hoặc một **process session ID** chỉ mang tính chẩn đoán.

**Không mặc định có callback trước process death** để lưu dữ liệu. Với bản nháp, ưu tiên ghi persistent sớm. Khi app mở lại, so sánh dữ liệu đã commit với màn hình mới thay vì xem việc UI trông giống cũ là bằng chứng process vẫn sống.

Khi test, phân biệt:

- **Home → quay lại:** app xuống nền, process có thể vẫn còn.
- **Xoay màn hình Android:** thường tạo lại Activity trong khi process giữ nguyên.
- **OS thu hồi process:** mọi object RAM mất, app phải tạo graph mới khi khởi động.
- **Android force-stop hoặc iOS user force-quit:** tác động đặc thù đến khả năng chạy công việc nền, không tương đương bị OS thu hồi.

### 10.2. Quyền camera, vị trí và thông báo

Với permission error, ghi **loại quyền và trạng thái theo API hệ điều hành** (đã cấp, từ chối, hạn chế, cần hỏi lại tùy OS), không ghi vị trí/toàn bộ nội dung dữ liệu.

Trình tự nên quan sát:

1. Quyền trước khi bấm “Chụp ảnh”.
2. App có thực sự gọi API xin quyền ở bước thích hợp?
3. Người dùng/OS trả quyết định nào?
4. App có xử lý từ chối và Settings return đúng không?
5. Sau khi thay đổi quyền trong Settings, app kiểm tra lại trạng thái hay vẫn dùng cờ cache cũ?

Android permission lifecycle và chính sách background permission thay đổi theo API và loại quyền. iOS cần khai báo các privacy usage description phù hợp và tuân theo scope quyền được cấp. Một exception hoặc callback “permission denied” phải được diễn giải trong ngữ cảnh quyền hiện tại, không chỉ từ một log cũ.

### 10.3. Ngoại tuyến và kết nối mạng trở lại

Một ứng dụng offline-first nên có sự kiện quan sát **quá trình lưu local** riêng với **quá trình đồng bộ server**:

~~~text
draft_save_started
draft_saved_local
sync_enqueued
sync_started
sync_failed_retryable / sync_failed_permanent
sync_succeeded
sync_state_persisted
ui_state_updated
~~~

Khi lỗi, chuỗi event cho biết bước nào thiếu. Những tên sự kiện này là quy ước minh họa; nhóm có thể chọn schema khác nhưng cần nhất quán giữa Android, iOS và backend. Không dùng duy nhất trạng thái “loading” để đại diện cả lưu cục bộ, xếp lịch và server hoàn tất.

### 10.4. Tác vụ nền và concurrency

Đừng để log của hai job chạy song song trộn lẫn rồi suy luận sai. Dùng trace ID + attempt number + job ID không nhạy cảm. Đọc thứ tự từ cả log và trạng thái persisted; timestamp từ các process/thiết bị khác nhau không đảm bảo thứ tự tuyệt đối khi đồng hồ lệch.

Job retry cần phân biệt lỗi có thể thử lại (mạng tạm mất) và lỗi không nên thử lại vô hạn (request không hợp lệ). Cả Android và iOS đều có giới hạn chạy nền và yêu cầu xử lý đúng lifecycle/expiration; log cho thấy job được đề nghị không đồng nghĩa job sẽ thực thi đúng thời điểm.

## 11. Tại sao debug trên giả lập chưa đủ?

| Môi trường | Phù hợp kiểm tra | Giới hạn |
| --- | --- | --- |
| **Android emulator** | Tái hiện luồng UI, dữ liệu mẫu, nhiều mức API, thay đổi mạng có kiểm soát | Pin, cảm biến, camera và hành vi quản lý bộ nhớ có thể khác thiết bị thật. |
| **Thiết bị Android thật** | Quyền, camera, pin, mạng di động, gián đoạn background và OEM behavior | Khó kiểm soát đồng nhất mọi điều kiện. |
| **iOS Simulator** | UI, breakpoint, state và một số permission/network flow | Không phản ánh đầy đủ memory pressure, hardware, push/background scheduling và performance thật. |
| **iPhone/iPad thật** | Camera, thermal, battery, networking, scene, hiệu năng và phân phối TestFlight | Cần signing/provisioning; debugger attach có thể ảnh hưởng timing. |
| **Bản release/TestFlight** | Crash, hiệu năng và tối ưu hóa gần thực tế hơn | Ít log chi tiết; cần symbolication, telemetry phù hợp và quy trình bảo vệ dữ liệu. |

Cùng một bug có thể biến mất khi bật breakpoint vì debugger làm chậm luồng hoặc thay đổi thời gian hết hạn. Khi nghi ngờ race condition/hang, dùng logging nhẹ và profiler phù hợp để giảm sai lệch quan sát.

## 12. Ghi lại một báo cáo lỗi có thể tái hiện

Mẫu dưới đây minh họa cách giao việc giữa người phát hiện và người sửa lỗi:

~~~markdown
### Tiêu đề
[Android/iOS] Phiếu F-204 vẫn hiển thị "Đang đồng bộ" sau khi dữ liệu đã UPLOADED

### Môi trường
- App/build/commit: ...
- Thiết bị, OS, cấu hình mạng: ...
- Account thử nghiệm: mã đã ẩn danh, không đính kèm token
- Ngày giờ và múi giờ: ...

### Các bước
1. Đăng nhập tài khoản thử và tạo phiếu.
2. Tắt mạng, lưu phiếu, xác nhận trạng thái local.
3. Đưa app xuống nền; bật lại mạng.
4. Khi job được hệ thống thực thi, mở app và quan sát.

### Mong đợi
UI hiển thị "Đã đồng bộ" sau khi trạng thái persisted là UPLOADED.

### Thực tế
UI vẫn hiển thị "Đang đồng bộ" ở ... trên ... lần thử.

### Bằng chứng
- Log tối thiểu có traceId: ...
- Database/job state (đã che dữ liệu): ...
- Screenshot hoặc video đã ẩn thông tin nhạy cảm: ...
- Stack trace nếu có: ...

### Giả thuyết và kết quả kiểm chứng
- Giả thuyết: UI không observe dữ liệu mới.
- Kiểm chứng: đặt breakpoint/quan sát state ...
- Trạng thái: đã xác nhận / chưa xác nhận / loại trừ

### Điều kiện hoàn tất
- Offline → online hiển thị đúng trên 2 OS mục tiêu.
- Không làm mất bản nháp hoặc tạo record trùng.
- Đã chạy test hồi quy tương ứng.
~~~

Không cần đưa *toàn bộ* logcat/unified logging vào ticket nếu vài chục dòng đủ chứng minh. Với sự cố khó tái hiện, lưu một đoạn log trước và sau sự kiện cùng metadata môi trường, nhờ đó người khác vẫn hiểu được trình tự.

## 13. Quy tắc an toàn và hiệu năng khi dùng công cụ

- **Nhạy cảm dữ liệu:** che token, cookie, email, số điện thoại, GPS và nội dung riêng tư trước khi lưu/chia sẻ. Một log được gửi cho nhóm hỗ trợ có thể tồn tại lâu hơn build debug.
- **Chọn đúng thiết bị/process:** cùng một thiết bị có nhiều app process hoặc extension; log của process khác có thể dẫn tới chẩn đoán sai.
- **Giới hạn mức log:** tắt/giảm debug quá chi tiết ở release theo chính sách của dự án. Log cũng tiêu thụ tài nguyên và có thể đổi timing của lỗi.
- **Giữ nguyên dữ kiện ban đầu:** dùng inspector ở chế độ đọc trước; nếu sửa DB, reset dữ liệu hoặc bật cờ debug gây restart, ghi rõ điều đó.
- **So sánh cùng điều kiện:** dùng cùng phiên bản app/SDK, network, dữ liệu và thao tác khi so trước/sau fix.
- **Phân biệt trạng thái quan sát:** “không thấy log” có thể do filter, retention, mức log, debugger, process hoặc OS; chưa chứng minh code không chạy.
- **Đánh dấu mức tự tin:** log là bằng chứng sự kiện, inspector là snapshot, profiler là phép đo theo khoảng thời gian; cần kết hợp để xác nhận nguyên nhân.
- **Lưu đúng artifact release:** Android mapping file, iOS dSYM và build metadata cần tương ứng đúng binary khi đọc crash từ production.

Khi app sử dụng Flutter, React Native hoặc Kotlin Multiplatform, các công cụ Dart/JS/Kotlin có thể giúp chẩn đoán lớp chia sẻ, nhưng **Android Logcat/Inspector và Xcode/OSLog vẫn cần thiết** để xem quyền, SDK native, process lifecycle và tác vụ nền. Không thể chỉ xem JavaScript console để kết luận nguyên nhân của một lỗi camera ở tầng iOS.

## 14. Bài tập thực hành và tự đối chiếu

### Bài A — Lọc lỗi đúng phạm vi

Trong Android Studio Logcat, màn hình báo “Không thể lưu”. Có rất nhiều log từ hệ điều hành và app khác. Hãy mô tả cách chọn đúng device/process, lọc `package:mine`, xem các event `draft_save_started` và `draft_saved_local`, rồi tìm exception liên quan nếu có. Vì sao chỉ tìm từ khóa `ERROR` có thể bỏ sót nguyên nhân?

### Bài B — Kiểm tra offline persistence

App Android lưu bản nháp bằng Room. Log ghi `draft_saved_local` nhưng sau khi app bị hệ thống kết thúc và mở lại, người dùng không thấy nội dung. Hãy thiết kế chuỗi quan sát bằng Database Inspector, log, breakpoint và kiểm tra ID bản nháp. Phân biệt khả năng “không ghi vào DB”, “đọc sai ID” và “UI không render”.

### Bài C — Swift retain cycle

Một ViewController đăng ký callback với service dài hạn. Sau năm lần vào/ra màn hình, memory gauge tăng. Nêu công cụ Xcode cần dùng, đường tham chiếu mong đợi và cách xác minh việc sửa `[weak self]`/tháo observer. Vì sao gauge tăng chưa đủ để kết luận leak?

### Bài D — Tác vụ nền không chạy ngay

Ứng dụng iOS đăng ký BGTask, Android đặt WorkManager job có constraint cần mạng; thiết bị vừa có mạng nhưng job chưa chạy trong vòng vài giây. Có thể kết luận “scheduler lỗi” không? Liệt kê bằng chứng cần tìm và giới hạn nào của OS phải xem xét.

### Bài E — Phát hiện dữ liệu nhạy cảm trong log

Một nhóm ghi nguyên JWT, địa chỉ GPS và JSON phản hồi API để dễ chẩn đoán lỗi. Hãy đề xuất schema log an toàn thay thế mà vẫn liên kết được các bước đăng nhập, lưu local và đồng bộ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Chọn đúng thiết bị, package và khoảng thời gian; xem mức INFO/WARN/ERROR và đường đi sự kiện. Không phải lỗi nào cũng in mức ERROR; có lỗi business state không tạo exception hoặc chỉ có một bước không được gọi.
- **B:** Tìm record theo draft ID bằng DB inspector; nếu vắng record, kiểm tra commit/transaction và lỗi ghi. Nếu có record nhưng UI trống, kiểm tra ID truyền từ navigation và state observation/restore. Khi app chết, ViewModel RAM không tồn tại; phải đọc lại từ DB.
- **C:** Dùng Xcode Debug Memory Graph và Instruments Allocations/Leaks khi cần. Xem strong reference path service → closure → ViewController và vòng ngược qua property/token nếu có; chạy lại sau gỡ observer/weak capture. Cache và ARC timing có thể làm memory gauge chưa giảm ngay dù không còn retain cycle.
- **D:** Chưa thể kết luận lỗi. Kiểm tra enqueue, điều kiện mạng, trạng thái/retry job, logs khi handler thực sự bắt đầu, background modes và chính sách OS; scheduler không bảo đảm thực thi tức thì.
- **E:** Loại bỏ token/GPS/payload; dùng trace ID ngẫu nhiên, category, event, code lỗi, trạng thái, duration và số lần thử; che hoặc phân loại những trường bắt buộc giữ, hạn chế quyền truy cập và thời hạn lưu.

</details>

## 15. Kết luận thực hành

Log, inspector và debugger hữu ích nhất khi được dùng theo một **chuỗi chứng cứ**: **tái hiện → xem thời gian/sự kiện → kiểm tra trạng thái → đặt giả thuyết → đo hoặc kiểm thử → sửa và xác minh**.

Trên Android, bắt đầu với Logcat và chuyển sang Layout/Database/Network/Background Task Inspector, debugger hoặc profiler tùy triệu chứng. Trên iOS, kết hợp Xcode console, `Logger`, LLDB, View Hierarchy, Memory Graph và Instruments. Trong cả hai nền tảng, hãy kiểm tra riêng **quyền truy cập, dữ liệu ngoại tuyến, vòng đời process và tác vụ nền**; chúng không tuân theo cùng một ranh giới.

Một báo cáo lỗi tốt giúp người khác **tái hiện và kiểm chứng được nguyên nhân**, đồng thời tránh lộ dữ liệu người dùng trong quá trình thu thập log và ảnh chụp màn hình.

## Tài liệu tham khảo chính thức

- Android Developers — [View logs with Logcat](https://developer.android.com/studio/debug/logcat).
- Android Developers — [Debug your layout with Layout Inspector](https://developer.android.com/studio/debug/layout-inspector).
- Android Developers — [Debug your database with the Database Inspector](https://developer.android.com/studio/inspect/database).
- Android Developers — [Inspect network traffic with the Network Inspector](https://developer.android.com/studio/debug/network-profiler).
- Android Developers — [Debug WorkManager workers with Background Task Inspector](https://developer.android.com/studio/inspect/task).
- Android Developers — [Android Studio profilers](https://developer.android.com/studio/profile).
- Android Developers — [Debug your app](https://developer.android.com/studio/debug).
- Apple Developer — [Logging](https://developer.apple.com/documentation/os/logging).
- Apple Developer — [Logger](https://developer.apple.com/documentation/os/logger).
- Apple Developer — [Diagnosing and resolving bugs in your running app](https://developer.apple.com/documentation/xcode/diagnosing-and-resolving-bugs-in-your-running-app).
- Apple Developer — [Stepping through code and inspecting variables to isolate bugs](https://developer.apple.com/documentation/xcode/stepping-through-code-and-inspecting-variables-to-isolate-bugs).
- Apple Developer — [Diagnosing issues in the appearance of a running app](https://developer.apple.com/documentation/xcode/diagnosing-issues-in-the-appearance-of-your-running-app).
- Apple Developer — [Gathering information about memory use](https://developer.apple.com/documentation/xcode/gathering-information-about-memory-use).
- Apple Developer — [Improving app responsiveness](https://developer.apple.com/documentation/xcode/improving-app-responsiveness).
- Apple Developer — [Background Tasks](https://developer.apple.com/documentation/backgroundtasks).
