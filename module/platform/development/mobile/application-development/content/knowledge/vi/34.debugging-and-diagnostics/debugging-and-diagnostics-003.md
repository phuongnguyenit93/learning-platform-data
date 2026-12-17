# Đọc Logcat, console và log có cấu trúc

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **Android Logcat**, **Xcode debug console**, **Apple Unified Logging** và log ứng dụng có cấu trúc trong quá trình gỡ lỗi ứng dụng di động.
2. Đọc một bản ghi theo **thời điểm, mức độ, tiến trình/PID, luồng/TID, tag hoặc subsystem/category, sự kiện và các trường dữ liệu**; không nhầm thứ tự in ra với thứ tự nghiệp vụ.
3. Sử dụng bộ lọc Logcat trong Android Studio và lệnh `adb logcat` để khoanh vùng package/process, tag, priority và khoảng thời gian.
4. Phân biệt dữ liệu in ra Xcode console bởi `print`, breakpoint/LLDB và `Logger` của Apple; hiểu giới hạn lưu giữ, thu thập và quyền riêng tư của từng nguồn.
5. Thiết kế **event names**, log levels, JSON/key–value fields và error codes nhất quán cho UI, network, local DB, outbox, tác vụ nền và lifecycle.
6. Dùng **correlation ID, operation ID, request ID, session-generation và context account không nhạy cảm** để nối nhiều dòng log thành một câu chuyện nhân quả.
7. Ghi log Kotlin với `android.util.Log`/wrapper có định dạng nhất quán; ghi log Swift bằng `os.Logger` và các privacy annotations thích hợp.
8. Phân biệt **log, metric, distributed trace, OS crash report, ANR/hang report và profiler** để không đòi log giải thích mọi triệu chứng.
9. Theo dõi các tình huống **offline-first**: stage thao tác, persist outbox, schedule worker, retry sau timeout, backend ACK và xung đột revision.
10. Nhận biết **concurrency, callback đến muộn, cancellation, foreground/background transition, process restart và log bị mất** khi diễn giải chuỗi thời gian.
11. Chẩn đoán **HTTP 401/403/409/429/503, lỗi JSON/serialization, lỗi quyền, thiếu storage và tác vụ nền bị hoãn** bằng các tín hiệu an toàn.
12. Thiết lập **quy tắc bảo mật log**: không ghi token, mật khẩu, dữ liệu định vị/PII, ảnh, nội dung biên bản hoặc secrets vào Logcat/console/analytics.
13. Thiết kế **sampling, retention, redaction, log volume budgets và chính sách release build** để log hữu ích mà không tăng rủi ro quyền riêng tư và hiệu năng.
14. Viết kịch bản tái hiện lỗi có **dữ liệu synthetic, điều kiện máy/mạng rõ**, xác định expected-vs-observed và chuyển kết quả thành bug report có thể hành động.
15. Xây ma trận kiểm thử cho **log contract**, ca thử Android/iOS, tác vụ nền và race condition; biết cách kiểm log mà không làm test phụ thuộc vào text tự do.
16. Thực hành tình huống đồng bộ ngoại tuyến và tự xây **runbook chẩn đoán** phân biệt lỗi UI, local transaction, network, backend và OS scheduling.

Đây là một bài thuộc chương **Gỡ lỗi và chẩn đoán** trong module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module bao gồm thiết kế, kiểm thử và phát hành Android/iOS bằng SDK gốc, hiểu vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền, và đánh giá giải pháp đa nền tảng. Bài tập trung vào **cách thu thập và đọc bằng chứng thực thi**, không chỉ “thêm nhiều câu lệnh print”. Ví dụ mã là minh họa học tập; khi triển khai cần kiểm tài liệu theo SDK, phiên bản Android/Xcode và chính sách log của sản phẩm.

**Nguyên tắc:** *Một dòng log trả lời “điều gì được ghi nhận ở điểm đo này”, chưa chứng minh tất cả những gì đã diễn ra bên ngoài điểm đo.* Không thấy một log không tự động đồng nghĩa thao tác không chạy: bộ lọc, sampling, quyền truy cập, buffer bị xoay, process bị kết thúc và thời điểm attach debugger đều có thể làm thiếu dữ liệu.

## 1. Tình huống xuyên suốt: “đã gửi” trên UI nhưng server chưa nhận

Giả sử ứng dụng **FieldInspection Mobile** dùng Kotlin/Room/WorkManager trên Android và SwiftUI/Core Data hoặc SwiftData cùng URLSession/background mechanisms trên iOS. Nhân viên đang xem một biên bản khi mất mạng, bấm **Gửi**, thấy nhãn **Đang chờ đồng bộ**, sau đó mạng trở lại. Có lần UI hiện **Đã gửi**, nhưng bộ phận backend báo chưa thấy thao tác tương ứng.

Ta cần trả lời: đó là **hiển thị sai**, **outbox không bền**, **worker chưa chạy**, **request không ra mạng**, **server từ chối**, **response chưa tới client**, hay **log không đủ bằng chứng**?

### 1.1. Bộ dữ liệu synthetic xuyên suốt

| Thuộc tính | Giá trị minh họa | Điều cần theo dõi |
| --- | --- | --- |
| Test run | `run-diag-042` | Phân biệt lần thử với log cũ. |
| Tài khoản giả | `INSPECTOR-A`, tenant `TENANT-NORTH` | Không ghi tên/PII thật, kiểm account scope. |
| Biên bản | `INSP-204`, `DRAFT`, revision **7** | ID synthetic; revision trước thao tác. |
| Operation ID | `OP-SUBMIT-204-1` | Giữ nguyên qua retry; dùng đối soát. |
| Correlation ID | `corr-diag-042-204` | Nối UI → outbox → worker → network → server. |
| Thời gian quy chiếu | `2026-12-10T09:00:00Z` | Timestamp UTC để so sánh đa máy. |
| Network bước 1 | `OFFLINE` | Không gọi server; chỉ stage local. |
| Network bước 2 | `ONLINE` | Worker được đề nghị chạy, chưa bảo đảm chạy ngay. |
| Backend test | Chấp nhận `SUBMITTED`, revision **8** | Chỉ sau canonical ACK hoặc xác minh trạng thái. |
| Case lỗi riêng | Backend COMMIT nhưng HTTP response mất | Client phải giữ operation và retry **cùng ID**. |

ID ở đây là **dữ liệu tổng hợp của bài**, không lấy từ khách hàng. Với test backend chia sẻ, fixture seeder phải tạo namespace theo run/worker/case và trả về ID thật; không dùng `INSP-204` cố định để xóa hoặc sửa dữ liệu của đội khác.

### 1.2. Năm câu hỏi điều tra

1. **Ý định:** user đã bấm gì, trên biên bản/tài khoản nào, khi nào? UI có ghi event tương ứng?
2. **Tính bền:** có transaction ghi local state và outbox thành công, với operation ID nào?
3. **Cơ hội thực thi:** hệ thống đã lên lịch sync? Worker/task được OS khởi chạy, defer, cancel hay retry?
4. **Trao đổi:** request được tạo và gửi? Có HTTP response, timeout, TLS/DNS error hay cancellation?
5. **Kết quả canonical:** backend đã ghi nhận operation ID chưa? Server trạng thái revision nào? Client đã ACK/remove local outbox dựa trên bằng chứng gì?

Nếu chỉ nhìn một dòng `"Submit success"` trên UI thì không phân biệt được các trường hợp trên.

### 1.3. Timeline “đúng” của kịch bản

~~~mermaid
sequenceDiagram
    participant UI as UI
    participant DB as Local DB
    participant W as Sync Worker
    participant NET as Network Adapter
    participant S as Test Backend
    UI->>DB: Stage operation OP-SUBMIT-204-1 atomically
    DB-->>UI: PENDING_SYNC
    Note over UI,S: Offline - no server call
    UI->>W: Request sync (scheduler controls execution)
    W->>DB: Read pending operation
    W->>NET: Send op with same ID when online
    NET->>S: Submit expected revision 7
    S->>S: Commit revision 8 once
    S-->>NET: ACK or response lost
    NET-->>W: Accepted / timeout
    alt Accepted
        W->>DB: ACK operation and apply canonical state
    else Timeout after unknown server outcome
        W->>DB: Leave operation pending
        W->>NET: Retry same operation ID later
    end
    DB-->>UI: SUBMITTED only after canonical ACK
~~~

**Diễn giải:** một event “request sent” chưa chứng minh server COMMIT; một event “server committed” chưa chứng minh client nhận ACK. Log phải nêu rõ **ranh giới** và **kết quả đã quan sát**, không gọi mọi bước là “success”.

## 2. Log, trace, metric, crash report và breakpoint khác nhau

### 2.1. Năm nguồn tín hiệu

| Công cụ/tín hiệu | Trả lời tốt | Không tự trả lời |
| --- | --- | --- |
| **Log event** | Bước nào chạy, context nào, outcome/error code gì | Toàn bộ nhân quả nếu correlation thiếu |
| **Metric** | Tần suất 503, latency p95, tỷ lệ sync fail | Chi tiết của một operation cụ thể |
| **Distributed trace/span** | Các bước liên hệ qua app/network/backend | Dữ liệu business đúng nếu instrumentation sai |
| **Crash/ANR/hang report** | Stack, exception, main-thread block và tình trạng tiến trình | Mọi thao tác trước đó nếu không có context |
| **Debugger/breakpoint/profiler** | Biến và call stack tại thời điểm khảo sát | Bản tái hiện faithful về timing nếu debugger làm thay đổi lịch chạy |

Các tín hiệu bổ trợ nhau. Một lỗi hiếm do race có thể biến mất khi đặt breakpoint vì debugger dừng thread và thay đổi thứ tự. Một log dày có thể làm lỗi timing thay đổi; không đồng nghĩa lỗi đã được sửa.

### 2.2. Event log phải nêu điểm đo cụ thể

Thay vì:

~~~text
Sync succeeded!
~~~

nên có các sự kiện:

~~~text
inspection.submit.requested
outbox.operation.persisted
sync.work.enqueued
sync.work.started
sync.http.request_dispatched
sync.http.response_received
sync.outbox.ack_persisted
inspection.ui.state_rendered
~~~

Không cần ghi mọi phép gán biến. Ghi ở **ranh giới nghiệp vụ, I/O và trạng thái quan sát được**, với fields đủ phân biệt outcome. `sync.http.request_dispatched` không phải `sync.server.applied`.

### 2.3. Không lấy volume làm chất lượng

10.000 dòng `onResume`, `recompose` hoặc `retrying...` có thể che 5 dòng quan trọng. Log đúng cần:

- Tên event ổn định và owner.
- Log level theo ảnh hưởng.
- Context/correlation đã giảm dữ liệu nhạy cảm.
- Hạn chế sampling/retention.
- Kết quả trạng thái **trước/sau** tại bước quan trọng.
- Actionable error code và failure phase.

Đừng log toàn bộ HTTP body, object model hoặc local database row để “tiện debug”; sẽ làm lộ dữ liệu và tăng lượng log.

## 3. Cấu trúc một bản ghi: biết mình đang đọc cột nào

### 3.1. Các trường căn bản

~~~text
timestamp_utc=2026-12-10T09:00:10.000Z
level=INFO
platform=android
process=fieldinspection
pid=1842
thread=DefaultDispatcher-worker-1
component=SyncRepository
event=outbox.operation.persisted
correlation_id=corr-diag-042-204
operation_id=OP-SUBMIT-204-1
state_before=DRAFT
state_after=PENDING_SYNC
outcome=success
~~~

Trường **PID/TID/thread** thường do công cụ OS log cung cấp; khi hệ thống lưu log structured ở server, cần tránh giả các trường này luôn có. Correlation ID và operation ID do ứng dụng quản lý, có thể vắng ở startup logs. Các ví dụ ghi synthetic values chỉ minh họa một sự kiện, không phải mẫu log của SDK cố định.

### 3.2. Ý nghĩa từng trường

| Trường | Cách dùng | Cạm bẫy |
| --- | --- | --- |
| Timestamp | Xếp thứ tự gần đúng theo thời điểm phát/ghi | Clock lệch, buffering, async delivery |
| Level | Chọn mức độ quan tâm | ERROR không tự có nghĩa “app crash” |
| PID/process | Phân biệt app, worker/process khác, lần khởi động | PID có thể đổi và được tái sử dụng |
| Thread/TID | Phân tích main-thread, worker/race | Coroutine có thể chuyển thread; thread name không là operation ID |
| Tag/subsystem/category | Lọc theo component | Dùng quá nhiều tag động làm mất khả năng tìm |
| Event name | Chỉ hành vi có ý nghĩa | Text tự do thay đổi khó query |
| Operation/correlation ID | Theo dõi một luồng end-to-end | ID mới ở mỗi retry làm đứt chuỗi |
| State/outcome | Biết bước nào đạt đến đâu | Ghi “success” trước COMMIT/ACK là sai |
| Error code | Phân loại nguyên nhân/cách xử lý | Chỉ exception message thường không ổn định |
| Duration/attempt | Đọc retry và hiệu năng | Sai đơn vị ms/s, đo wall-clock qua clock jump |

### 3.3. Đọc timestamp trên nhiều nguồn

Đặt **mốc quy chiếu UTC** cho logs của app/server khi có thể. Khi đọc Android Studio Logcat, Xcode console hay macOS Console, định dạng hiển thị có thể dùng timezone máy; kiểm công cụ đang hiển thị **local time hay UTC** trước khi so sánh.

Không giả một dòng ghi ở 09:00:11.050 từ thiết bị xảy ra sau 09:00:11.000 từ backend khi đồng hồ hai máy lệch 300 ms. Dùng **causal IDs và sequencing**, server receive timestamps, duration từ monotonic clock và thứ tự transaction nơi có thể.

### 3.4. Sự khác nhau giữa “phát sinh event” và “event được in”

Logger có thể buffer, batch, sampling hoặc drop event. Trên mobile, process có thể chết trước flush. Một số thư viện logging trên iOS thu thập theo logging policy; Xcode console chỉ hiển thị nguồn và phạm vi cấu hình. Vì vậy:

- Dòng cuối cùng nhìn thấy **không chắc là lệnh cuối cùng thực thi**.
- Dòng không thấy có thể do **filter**, **level disabled**, **buffer rotated**, **app chưa attach**, hoặc process không chạy.
- In logs khi debugger attach khác điều kiện production.
- Không dùng logger làm hàng đợi bền/nguồn dữ liệu nghiệp vụ.

## 4. Android Studio Logcat: bắt đầu từ package, process và mức độ

### 4.1. Kiểm đúng thiết bị, bản build và tiến trình

Trước khi lọc:

1. Chọn đúng thiết bị/emulator trong Android Studio.
2. Chọn đúng package/application ID và variant (debug/release-like nếu được phép).
3. Xác minh versionCode/build SHA của app đang chạy.
4. Chú ý app có thể có **nhiều process** (dịch vụ riêng) và **PID đổi sau process death**.
5. Đảm bảo thời gian test/thiết bị phù hợp trước khi dựng timeline.

Nếu đang xem Logcat từ emulator A nhưng tái hiện lỗi trên device B, mọi kết luận sẽ sai dù truy vấn tag rất đúng.

### 4.2. Những bộ lọc thường cần

Logcat của Android Studio có cú pháp truy vấn được hỗ trợ tùy phiên bản IDE. Các tiêu chí quan trọng:

- **Package/process:** chỉ xem log của app mục tiêu khi cần; mở rộng OS/system khi tìm lifecycle/permission/ANR.
- **Tag:** `SyncFlow`, `LocalStore`, `AuthSession` do nhóm đặt nhất quán.
- **Priority:** VERBOSE/DEBUG/INFO/WARN/ERROR/ASSERT (tùy nguồn).
- **Text search:** dùng event name như `outbox.operation.persisted` hoặc correlation ID.
- **Time window:** quanh lần tái hiện cụ thể.

Đừng vội chỉ xem ERROR: lỗi có thể là một `INFO` cho trạng thái **retry scheduled**, hoặc một `WARN` báo work không được chạy do constraints. Ngược lại mở mọi system log sẽ khiến tín hiệu bị ngập.

### 4.3. Đọc phần đầu dòng trước message

Ví dụ format tham khảo:

~~~text
12-10 09:00:10.084  1842  1975 I SyncFlow:
    event=outbox.operation.persisted op=OP-SUBMIT-204-1
12-10 09:00:11.102  1842  2012 W SyncFlow:
    event=sync.work.deferred reason=NETWORK_UNAVAILABLE
12-10 09:01:05.031  1966  2071 I SyncFlow:
    event=sync.work.started op=OP-SUBMIT-204-1
~~~

Các số là synthetic. Một cách hiểu thông dụng của `threadtime` là **date, time, PID, TID, priority, tag, message**. Dòng thứ ba PID khác có thể là process restart, log từ process khác hoặc dữ liệu ghép nhiều nguồn; **không suy đoán chỉ từ PID**. Dùng lifecycle/process start events và app identity để đối chiếu.

### 4.4. Đặt tag ổn định

~~~text
Good tags:
  SyncFlow
  LocalStore
  Navigation
  AuthSession

Poor tags:
  SyncFlow-OP-SUBMIT-204-1
  SyncFlow-20261210-090010
  Everything
~~~

Tag động theo operation khiến filter theo component khó dùng và làm tăng số nhóm log. Hãy giữ `tag` là **component**, để `operation_id` ở structured fields. Cần cân nhắc giới hạn tag ở các Android API cũ và chọn tag ngắn, dễ đọc.

## 5. Dùng adb logcat để tái hiện và lọc có kiểm soát

### 5.1. Trình tự thao tác tối thiểu

Với Android SDK Platform Tools đã cài, nối đúng thiết bị và bật USB debugging theo chính sách tổ chức. Các ví dụ dưới đây là **lệnh để người học tham khảo**, không được thực thi trong bài viết và không thay đổi thiết bị thực tế nào.

~~~bash
# 1. Liệt kê thiết bị; tránh thu log nhầm emulator.
adb devices

# 2. Xem danh sách logs hiện có, với format PID/TID rõ.
adb logcat -d -v threadtime

# 3. Theo dõi trực tiếp tag SyncFlow từ thời điểm này.
adb logcat -v threadtime -s 'SyncFlow:D' '*:S'

# 4. Xem cả component LocalStore và SyncFlow.
adb logcat -v threadtime -s 'SyncFlow:D' 'LocalStore:D' '*:S'
~~~

`-d` đọc nội dung buffer hiện có rồi thoát; bỏ `-d` để stream. `-v threadtime` cung cấp định dạng giờ/PID/TID/priority/tag. `-s` đặt filter-spec cho tags: `SyncFlow:D` cho phép DEBUG trở lên, `*:S` im lặng các tag khác. Dấu nháy quanh `*:S` tránh shell diễn giải wildcard; cách quote có thể khác khi chạy trong PowerShell/cmd.

**Bài học quan trọng:** nếu filter chỉ hiển thị tag SyncFlow thì log từ Room/WorkManager/OS có thể biến mất. Khi không tìm ra nguyên nhân, mở rộng filter có chủ đích thay vì cho rằng các thành phần kia không chạy.

### 5.2. Khoanh PID và buffer

~~~bash
# PID của app nếu process đang sống; app có thể có nhiều PID.
adb shell pidof com.example.fieldinspection

# Thí dụ theo PID đã quan sát được ở thời điểm chạy.
adb logcat --pid=1842 -v threadtime

# Lấy các bản ghi gần đây (tùy logcat version hỗ trợ).
adb logcat -d -T 300 -v threadtime

# Xem crash buffer nếu thiết bị/OS cho phép truy cập.
adb logcat -b crash -d -v threadtime
~~~

`com.example.fieldinspection` và PID 1842 là **ví dụ**, không phải package thực của người học. Sau process restart, lọc PID cũ sẽ bỏ lỡ PID mới; đặc biệt cẩn thận khi chẩn đoán **crash loop/WorkManager chạy ở process khác**. Lựa chọn `-b`, `-T`, `--pid` và phạm vi đọc tùy phiên bản Platform Tools/OS/quyền, nên kiểm `adb logcat --help` trên môi trường hiện có.

### 5.3. Không xóa buffer trước khi lưu bằng chứng

Lệnh `adb logcat -c` xóa các buffers mà thiết bị cho phép; đây không phải bước mặc định cho một bug report vì có thể xóa **chứng cứ vừa tái hiện** hoặc làm ảnh hưởng nhóm khác đang điều tra cùng thiết bị. Quy trình tốt:

1. Ghi device/model, OS build, app build và mốc UTC của lần thử.
2. Đọc/dump log liên quan trước, tránh lưu dữ liệu nhạy cảm.
3. Nếu cần một lần thử “sạch”, cân nhắc quy trình riêng trên thiết bị test được sở hữu độc quyền.
4. Không xóa log thiết bị được chia sẻ khi chưa rõ ảnh hưởng.

Với app phát hành thật, quyền đọc log các ứng dụng khác bị hệ điều hành hạn chế; không giả ứng dụng production có thể đọc toàn bộ Logcat trên thiết bị người dùng.

### 5.4. Tìm theo correlation ID

Khi các sự kiện dùng cùng `correlation_id=corr-diag-042-204`, có thể lọc text sau khi đã thu tập dữ liệu **synthetic**:

~~~text
09:00:10   UI            inspection.submit.requested
09:00:10   LocalStore    outbox.operation.persisted
09:00:10   Scheduler     sync.work.enqueued
09:00:11   Worker        sync.work.deferred
09:01:05   Worker        sync.work.started
09:01:06   HttpAdapter   sync.http.request_dispatched
09:01:07   HttpAdapter   sync.http.response_received
09:01:07   LocalStore    sync.outbox.ack_persisted
09:01:07   UI            inspection.ui.state_rendered
~~~

Lợi thế của correlation ID là **đi xuyên nhiều tag**. Nhưng nếu một event thiếu ID do code chưa propagate context, không tự giả nó không cùng luồng; đánh dấu **gap cần bổ sung instrumentation**, đối soát với time window, operation ID và backend request ID.

### 5.5. Priority vs severity của hệ thống ứng dụng

Android có các priority Logcat phổ biến: `VERBOSE`, `DEBUG`, `INFO`, `WARN`, `ERROR`, `ASSERT`. Log level của framework nội bộ có thể có cách ánh xạ riêng. Khi thiết kế quy định:

- DEBUG/VERBOSE: chi tiết kỹ thuật phục vụ development, thường tắt hoặc hạn chế ở release.
- INFO: mốc vòng đời/operation quan trọng đã được giảm dữ liệu nhạy cảm.
- WARN: tình huống chưa hỏng hẳn nhưng cần theo dõi như retry/degraded mode.
- ERROR: một hành động hoặc invariant không hoàn tất, cần phân loại và hành động.

**Không** gọi một timeout có retry hợp lệ là ERROR mỗi giây rồi làm ngập báo cáo production. Mặt khác, lỗi mất operation không nên chỉ là DEBUG bị tắt ở release.

### 5.6. Quy tắc lưu evidence

Một “full Logcat dump” có thể chứa messages từ nhiều ứng dụng và hệ thống, kể cả nội dung riêng tư. Khi gửi issue:

1. Giữ **đoạn có liên quan** đến app/test-run/correlation và khung thời gian.
2. Redact credentials, email, số điện thoại, vị trí, URL query chứa secret.
3. Kiểm lại nội dung stack traces, exception messages và các payload tự động in.
4. Gắn bản build/OS và steps tái hiện, không chỉ tệp log.
5. Áp dụng quyền truy cập và retention phù hợp cho artifacts debug.

## 6. Kotlin: tạo log sự kiện an toàn hơn các chuỗi tự do

### 6.1. Phản mẫu: in toàn bộ object

~~~kotlin
// PHẢN MẪU: model.toString() có thể chứa note, token,
// email, GPS hoặc attachment metadata.
Log.d("SyncFlow", "Submitting: $inspection")

// PHẢN MẪU: request/response body có thể chứa secrets.
Log.e("SyncFlow", "Authorization failed: $rawHttpBody")
~~~

`data class.toString()` không tự redact. Ngay cả trong debug build, thiết bị có thể chứa tài khoản/thông tin thật; quy tắc **không log secrets/PII** vẫn áp dụng.

### 6.2. Thiết kế kiểu log event cho domain

Thay vì nhận một map tự do từ mọi nơi, tạo các trường đã chọn:

~~~kotlin
enum class SyncEvent(val wireName: String) {
    SUBMIT_REQUESTED("inspection.submit.requested"),
    OPERATION_PERSISTED("outbox.operation.persisted"),
    WORK_ENQUEUED("sync.work.enqueued"),
    WORK_STARTED("sync.work.started"),
    HTTP_DISPATCHED("sync.http.request_dispatched"),
    HTTP_RESULT("sync.http.response_received"),
    ACK_PERSISTED("sync.outbox.ack_persisted"),
    WORK_FINISHED("sync.work.finished")
}

enum class SafeOutcome {
    STARTED, SUCCESS, RETRYABLE_FAILURE,
    TERMINAL_FAILURE, SKIPPED
}

data class SyncLogRecord(
    val event: SyncEvent,
    val correlationId: String,
    val attempt: Int,
    val outcome: SafeOutcome,
    val errorCode: String? = null,
    val durationMs: Long? = null
) {
    init {
        require(attempt >= 0)
        require(durationMs == null || durationMs >= 0)
        require(correlationId.matches(
            Regex("[A-Za-z0-9_-]{1,96}")
        ))
    }
}
~~~

**Lưu ý:** Regex chỉ bảo đảm định dạng cơ bản, **không đảm bảo correlation ID không chứa PII**. ID cần được generator/harness cấp như opaque random/UUID hoặc test-safe identifier. Không cho người dùng nhập text tự do thành `correlationId`. Một `errorCode` cũng cần whitelist/enum từ app contract, không nhận exception.message nguyên văn.

### 6.3. Android log sink với whitelist fields

~~~kotlin
import android.util.Log
import org.json.JSONObject

interface DiagnosticSink {
    fun write(record: SyncLogRecord)
}

class AndroidDiagnosticSink : DiagnosticSink {
    private val tag = "SyncFlow"

    override fun write(record: SyncLogRecord) {
        // Only known, non-sensitive fields are serialized.
        val json = JSONObject()
            .put("schema", 1)
            .put("event", record.event.wireName)
            .put("correlation_id", record.correlationId)
            .put("attempt", record.attempt)
            .put("outcome", record.outcome.name)
        record.errorCode?.let {
            json.put("error_code", it)
        }
        record.durationMs?.let {
            json.put("duration_ms", it)
        }

        val priority = when (record.outcome) {
            SafeOutcome.TERMINAL_FAILURE -> Log.ERROR
            SafeOutcome.RETRYABLE_FAILURE -> Log.WARN
            SafeOutcome.STARTED,
            SafeOutcome.SUCCESS,
            SafeOutcome.SKIPPED -> Log.INFO
        }
        Log.println(priority, tag, json.toString())
    }
}
~~~

Ví dụ output:

~~~json
{"schema":1,"event":"outbox.operation.persisted","correlation_id":"corr-diag-042-204","attempt":0,"outcome":"SUCCESS"}
~~~

Ví dụ này dùng Android SDK `Log` và `org.json.JSONObject` (thích hợp trong Android runtime; nếu unit JVM thuần cần phụ thuộc JSON phù hợp). Cú pháp JSON giúp máy lọc theo field, nhưng bản thân Android Logcat vẫn lưu nó là **message text**; `Log.println` **không tạo tracing backend** hoặc bảo đảm retention. Tránh log mỗi lần recomposition/scroll.

### 6.4. Chọn thời điểm ghi log đúng

~~~kotlin
suspend fun persistOperation(
    op: SubmitOperation,
    store: LocalStore,
    diagnostics: DiagnosticSink,
    correlationId: String
) {
    // Example interfaces/classes are supplied by the app.
    // The actual store method must use a durable DB transaction.
    store.insertAtomically(op)

    // Emitted after the transaction completed successfully.
    diagnostics.write(
        SyncLogRecord(
            event = SyncEvent.OPERATION_PERSISTED,
            correlationId = correlationId,
            attempt = 0,
            outcome = SafeOutcome.SUCCESS
        )
    )
}
~~~

`SubmitOperation`/`LocalStore` là domain types minh họa, **không phải classes có sẵn trong Android SDK**. Không emit `outbox.operation.persisted SUCCESS` **trước** khi local transaction commit. Và ngay cả log ghi sau call thành công cũng chỉ chứng minh **API local trả thành công theo hợp đồng**; tính bền thực qua crash cần DB/process-death integration test.

### 6.5. Đo duration bằng monotonic clock

~~~kotlin
import android.os.SystemClock

suspend fun measureSyncAttempt(
    block: suspend () -> Unit
): Long {
    val startMs = SystemClock.elapsedRealtime()
    block()
    return SystemClock.elapsedRealtime() - startMs
}
~~~

`SystemClock.elapsedRealtime()` dùng một nguồn thời gian monotonic phù hợp đo khoảng thời gian trên Android (có tính thời gian sleep). Nếu muốn dùng duration cho event thất bại, đo trong `finally` hoặc wrapper biết outcome. Không dùng `System.currentTimeMillis()` để đo latency vì user/NTP có thể điều chỉnh wall-clock.

### 6.6. Đừng đưa raw exception vào log release theo mặc định

~~~kotlin
try {
    sync()
} catch (cancelled: kotlinx.coroutines.CancellationException) {
    // Cancellation is a lifecycle/control-flow signal.
    throw cancelled
} catch (io: java.io.IOException) {
    diagnostics.write(
        SyncLogRecord(
            event = SyncEvent.WORK_FINISHED,
            correlationId = "corr-diag-042-204",
            attempt = 1,
            outcome = SafeOutcome.RETRYABLE_FAILURE,
            errorCode = "NETWORK_IO"
        )
    )
}
~~~

Đây là ví dụ ứng xử cho một loại lỗi; một adapter thực còn phải phân biệt HTTP 401/403/409, timeout không rõ commit, response malformed và lỗi local DB. Exception message hoặc stacktrace đôi khi chứa URL/query/tên file/giá trị người dùng: chính sách release nên log **mã phân loại an toàn**, còn stacktrace chỉ gửi theo crash-reporting policy có lọc phù hợp.

## 7. Xcode debug console và Apple Unified Logging

### 7.1. Các nguồn khác nhau trên iOS

| Nguồn | Dùng khi | Cần nhớ |
| --- | --- | --- |
| Xcode debug console | Debug phiên chạy gắn Xcode, xem output, LLDB | Không phải kho lưu trữ vĩnh viễn của mọi event |
| `print`/`debugPrint` | Thử nhanh khi phát triển | Chuỗi tự do, dễ lộ dữ liệu/ồn, khó lọc |
| `os.Logger` (Unified Logging) | Ghi có subsystem/category và privacy | Mức độ được lưu/hiển thị do OS/cấu hình kiểm soát |
| macOS Console app (thiết bị/simulator hỗ trợ) | Xem log thống nhất, lọc process/subsystem/category | Khả năng truy cập, retained entries và privacy tùy thiết bị/OS |
| LLDB/breakpoint | Kiểm call stack và biến trong phiên debug | Có thể thay đổi timing/race |
| Crash/termination diagnostics | Điều tra crash/hang/memory pressure | Cần OS crash/hang report và symbols thích hợp |

`print("Sync!")` hiển thị trên debug console không chứng minh Unified Logging của bản phát hành sẽ lưu dòng đó. `Logger` được thiết kế cho logging có quản lý trên Apple platforms; đây là lựa chọn mặc định phù hợp hơn cho structured diagnostic events, miễn có quy tắc privacy/volume.

### 7.2. Gắn subsystem và category rõ ràng

~~~swift
import Foundation
import os

enum AppDiagnostics {
    static let subsystem = "com.example.fieldinspection"

    static let sync = Logger(
        subsystem: subsystem,
        category: "SyncFlow"
    )

    static let storage = Logger(
        subsystem: subsystem,
        category: "LocalStore"
    )

    static let session = Logger(
        subsystem: subsystem,
        category: "AuthSession"
    )
}
~~~

`com.example.fieldinspection` chỉ là một bundle identifier giả. Production có thể dùng bundle identifier thật hoặc một subsystem nhất quán theo sản phẩm; tránh đưa email/ID người dùng làm subsystem hay category. Một category nên đại diện **component/nhóm event**, không sinh category mới cho mỗi operation.

### 7.3. Đọc logs trong Xcode

Một quy trình:

1. Chọn đúng scheme/configuration và simulator/thiết bị.
2. Run/attach ứng dụng, mở **debug area/console**.
3. Xác minh process đang được theo dõi; nếu app đã bị kết thúc trước attach, không mong console có toàn bộ lịch sử.
4. Lọc theo `SyncFlow`, `LocalStore` hoặc correlation ID có cấu trúc khi công cụ hỗ trợ.
5. Khi cần logs ngoài phiên chạy hiện tại, kiểm **macOS Console app, log archives/OS diagnostic reports** theo quyền và công cụ phù hợp.

Không giả mọi log `.debug` đều được persisted hay đọc lại trong mọi release build. Apple Unified Logging có policy cho severity, persistence, redaction và storage; kiểm sự khác biệt của simulator, thiết bị thật và OS target.

### 7.4. Log levels trong Swift

`Logger` cung cấp các mức như `debug`, `info`, `notice`, `warning`, `error`, `fault` (tùy OS/API version). Đừng mapping máy móc mọi warning thành crash:

- `debug`: chi tiết development, không mặc định giữ lâu trên máy người dùng.
- `info`: tín hiệu quy trình thông thường, có thể không retained như dự đoán.
- `notice`: event quan trọng hơn cho chẩn đoán.
- `warning/error`: degraded/failure có tác động.
- `fault`: tình trạng nghiêm trọng, dùng tiết chế; không dùng cho một 503 có thể retry bình thường.

Việc OS xử lý mỗi level còn tùy configuration; **không thiết kế business correctness phụ thuộc vào “dòng level X chắc chắn được lưu”**.

### 7.5. Privacy interpolation trên Apple platforms

~~~swift
import os

func reportUploadAttempt(
    correlationId: String,
    attempt: Int,
    resultCode: String
) {
    let logger = AppDiagnostics.sync
    logger.notice(
        "event=sync.http.response_received attempt=\(attempt, privacy: .public) outcome=\(resultCode, privacy: .public) correlation=\(correlationId, privacy: .private)"
    )
}
~~~

Trong Swift source, đoạn `\(attempt, privacy: .public)` là **OSLog message interpolation**. Một message truyền cho `Logger.notice` nên là **string literal hỗ trợ OSLog interpolation**, không nối các `String` runtime rồi mong giữ privacy metadata. Chọn `.public` **chỉ** cho fields chắc chắn không nhạy cảm, chẳng hạn mã outcome từ enum allowlist và số attempt. `.private` giúp OS che giá trị khi cần nhưng **không phải giấy phép log password, access token hay raw PII**. Dữ liệu quá nhạy cảm thì **không log**; masking không thay nguyên tắc tối thiểu hóa.

### 7.6. Format “console thấy gì” có thể khác raw event

Unified Logging có thể hiển thị giá trị private là `<private>` hoặc dạng khác theo tool/entitlements/configuration. Đừng viết test yêu cầu string literal chính xác của hệ thống masking trên mọi OS version. Thay vào đó test **policy của wrapper** và kiểm không có raw secrets trong log artifacts được phép thu.

### 7.7. Khi nào xem Console thay vì Xcode?

Nếu lỗi chỉ xảy ra khi app rời foreground hoặc không attach debugger, Xcode console có thể thiếu giai đoạn quan trọng. Khi phù hợp và có quyền, dùng Console hoặc công cụ chẩn đoán chính thức để xem **logs của ứng dụng trong điều kiện gần thực hơn**. Tuy nhiên việc attach debugging/thu diagnostics cũng có thể thay đổi hành vi, và logs có thể bị redacted/không retained; đối soát với server event ledger, DB state và hệ thống crash reporting.

## 8. Swift: wrapper log có cấu trúc và giới hạn của os.Logger

### 8.1. Dùng enum event và outcome để tránh chuỗi tự do

~~~swift
import Foundation
import os

enum SyncEventName: String, Sendable {
    case operationPersisted = "outbox.operation.persisted"
    case workStarted = "sync.work.started"
    case httpDispatched = "sync.http.request_dispatched"
    case httpResult = "sync.http.response_received"
    case ackPersisted = "sync.outbox.ack_persisted"
}

enum DiagnosticOutcome: String, Sendable {
    case started = "STARTED"
    case success = "SUCCESS"
    case retryableFailure = "RETRYABLE_FAILURE"
    case terminalFailure = "TERMINAL_FAILURE"
}

struct SyncDiagnosticEvent: Sendable {
    let name: SyncEventName
    let correlationId: String
    let attempt: Int
    let outcome: DiagnosticOutcome
}

struct AppleDiagnosticSink: Sendable {
    private let logger = Logger(
        subsystem: "com.example.fieldinspection",
        category: "SyncFlow"
    )

    func write(_ event: SyncDiagnosticEvent) {
        let eventName = event.name.rawValue
        let status = event.outcome.rawValue
        logger.notice(
            "event=\(eventName, privacy: .public) attempt=\(event.attempt, privacy: .public) outcome=\(status, privacy: .public) corr=\(event.correlationId, privacy: .private)"
        )
    }
}
~~~

**Phạm vi:** đây là một wrapper gọn cho sự kiện; `eventName` và `status` chỉ an toàn để public vì chúng đến từ enums do app kiểm soát. `correlationId` cần được cấp bởi hệ thống, không nhận raw account name. Ứng dụng production có thể thêm `schema_version`, failure phase, duration và sampling trong một pipeline chuẩn, nhưng không cần xuất raw HTTP body.

### 8.2. Log ở boundary sau khi thao tác thật đã hoàn tất

~~~swift
func persistAndReport(
    operation: PendingOperation,
    store: LocalOutboxStore,
    correlationId: String,
    diagnostics: AppleDiagnosticSink
) async throws {
    // Application-defined protocols.
    try await store.stageAtomically(operation)

    diagnostics.write(
        SyncDiagnosticEvent(
            name: .operationPersisted,
            correlationId: correlationId,
            attempt: 0,
            outcome: .success
        )
    )
}
~~~

`PendingOperation` và `LocalOutboxStore` là kiểu của **ứng dụng giả định**, không có sẵn trong Swift standard library. Adapter Core Data/SwiftData phải đảm bảo transaction/save semantics phù hợp và có integration test. Một log sau `try await` hoàn thành không thay kiểm reopen persistent store sau app crash.

### 8.3. Không xây JSON bằng cách nối text từ người dùng

Phản mẫu:

~~~swift
// PHẢN MẪU: raw user text and unsafe escaping.
let message = "{\"event\":\"submit\",\"note\":\"\(rawNote)\"}"
print(message)
~~~

Ngay cả nếu JSON hợp lệ, raw note có thể chứa PII. Dùng typed fields và standard serializer cho hệ thống structured logging **được phép**, với schema/allowlist và privacy review. `os.Logger` là một hệ thống log có metadata (subsystem/category/level/privacy), không tự cung cấp cùng JSON schema như backend; nếu cần nối event đa nền tảng, thống nhất **event names/field definitions** thay vì yêu cầu mọi OS log phải có raw JSON y hệt.

### 8.4. Swift concurrency và Task cancellation

Khi một `Task` bị hủy do scene rời foreground/logout, nên phân biệt:

~~~swift
do {
    try Task.checkCancellation()
    try await sendPendingOperation()
} catch is CancellationError {
    // Controlled cancellation, not a server rejection.
    // Log safe lifecycle event if diagnostically necessary.
    throw CancellationError()
} catch {
    // Map known transport errors to safe diagnostic codes.
    // Do not print raw Error.localizedDescription indiscriminately.
    throw error
}
~~~

Ví dụ là fragment dùng trong một async throwing function có `sendPendingOperation()` do app định nghĩa. Cần giữ cancellation semantics, không ghi `SUBMITTED` khi Task chỉ vừa bị cancel. Một operation bền trong outbox có thể được xử lý lại sau đó theo policy.

### 8.5. os.Logger không thay crash/hang diagnostics

Lỗi EXC_BAD_ACCESS, termination do memory pressure, watchdog/hang hoặc crash trong background có thể khiến app **không kịp in dòng cuối**. Cần crash report có symbolication, Instruments, hang diagnostics, memory profiler và reproduction steps thích hợp. Không suy nguyên nhân chỉ từ “log cuối cùng ghi trước crash”.

## 9. Thiết kế schema log có cấu trúc dùng chung

### 9.1. Một schema có tên và phiên bản

Ứng dụng Android/iOS có thể dùng định dạng hiển thị khác nhau nhưng nên nhất quán về **ý nghĩa**:

~~~json
{
  "schema_version": 1,
  "event": "sync.http.response_received",
  "timestamp_utc": "2026-12-10T09:01:07.200Z",
  "severity": "WARN",
  "component": "SyncFlow",
  "correlation_id": "corr-diag-042-204",
  "operation_id": "OP-SUBMIT-204-1",
  "attempt": 2,
  "outcome": "RETRYABLE_FAILURE",
  "error_code": "HTTP_503",
  "duration_ms": 824,
  "app_build": "synthetic-debug-1842",
  "platform": "android"
}
~~~

Đây là **schema minh họa** cho một pipeline do dự án tự xây dựng, không phải định dạng bắt buộc của Logcat hay Apple Unified Logging. Nếu JSON chứa `operation_id`, hãy dùng ID synthetic/opaque được phép; trong môi trường có dữ liệu người dùng thật, nhiều trường định danh cần giữ private, hash có khóa/scope thích hợp hoặc không đưa ra logs theo policy.

### 9.2. Đặt tên event theo hành vi, không theo câu mô tả

| Event ổn định | Khi phát | Outcome/field có ích |
| --- | --- | --- |
| `inspection.submit.requested` | UI/use case nhận ý định | record type, allowed/blocked reason |
| `outbox.operation.persisted` | Local transaction đã hoàn tất | operation type, success |
| `sync.work.enqueued` | Scheduler nhận yêu cầu enqueue | work category, constraints |
| `sync.work.started` | Code worker/task bắt đầu chạy | attempt, process/session generation |
| `sync.http.request_dispatched` | HTTP client đã gửi/đưa request vào transport theo contract | method family, route template |
| `sync.http.response_received` | Nhận response hoặc mapped transport error | status/error code, duration |
| `sync.operation.conflict` | Có revision mismatch | expected revision, canonical revision (không PII) |
| `sync.outbox.ack_persisted` | ACK state được ghi durable | canonical revision |
| `inspection.ui.state_rendered` | UI hiển thị state cụ thể | PENDING_SYNC/SUBMITTED/ERROR |
| `sync.work.finished` | Worker code kết thúc attempt | success/retry/failure/cancelled |

Phân biệt **“enqueue request accepted”** với **“work actually started”**, **“HTTP response received”** với **“server operation committed”**, và **“UI rendered”** với **“persistent storage updated”**.

### 9.3. Một định nghĩa trường tránh bất đồng Android/iOS

~~~text
event:           lowercase dot-separated stable string
schema_version:  positive integer
timestamp_utc:   RFC 3339 / ISO 8601 instant where available
duration_ms:     non-negative integer from monotonic timing
attempt:         integer 0 for stage, >=1 for transport tries
outcome:         controlled enum, not arbitrary exception text
error_code:      controlled enum/code without raw message
correlation_id:  generated opaque ID across related workflow
operation_id:    stable domain idempotency key when safe to log
route_template:  /v1/inspections/{id}/actions, NOT raw URL
~~~

Tránh `latency=5` không có đơn vị, hoặc sử dụng `attempt=0` theo một nghĩa ở iOS nhưng `attempt=1` ở Android cho cùng giai đoạn. Nếu thay schema phá tương thích, tăng `schema_version` và cập nhật dashboards/tests.

### 9.4. Error codes ổn định, không lấy từ localized message

~~~text
NETWORK_OFFLINE
NETWORK_TIMEOUT
TLS_HANDSHAKE_FAILED
HTTP_401_AUTH_REQUIRED
HTTP_403_FORBIDDEN
HTTP_409_REVISION_CONFLICT
HTTP_429_RATE_LIMITED
HTTP_503_UNAVAILABLE
JSON_DECODING_INVALID
LOCAL_DB_CONSTRAINT
LOCAL_DB_WRITE_FAILED
WORK_CANCELLED
~~~

Mã lỗi dùng cho **phân loại**. Nếu một lỗi HTTP 409 có nhiều nghiệp vụ, phải thêm subcode/phase theo API contract thay vì xem mọi 409 như revision conflict. Đừng dùng raw `localizedDescription` để làm metric label: nó thay theo locale/SDK, có thể chứa URL/dữ liệu nhạy cảm và sinh quá nhiều nhãn khác nhau.

### 9.5. Phân biệt event cardinality

Các trường có cardinality cao như `operation_id`, random request ID hay user ID phù hợp để **tra cứu event cụ thể** khi được phép, nhưng không nên mặc định làm **nhãn metrics**. Nếu mỗi metric series có một label user/operation duy nhất, hệ thống monitoring sẽ tốn tài nguyên và khó tổng hợp. Metric labels nên dùng số ít giá trị được kiểm soát như event type, platform, environment và error class.

### 9.6. Versioning và backward compatibility

Một ứng dụng phát hành có thể chạy đồng thời nhiều build cũ/mới. Nếu build v1 ghi `sync_upload_complete` còn v2 ghi `sync.http.response_received`, dashboards có thể nhầm tỷ lệ thành công. Cần:

1. Danh mục event/field có version.
2. Mapping migration hoặc khoảng hỗ trợ event cũ khi hợp lý.
3. Tests kiểm event name và enum, không phụ thuộc câu tiếng Việt đã dịch.
4. Không đổi `success` từ “local staged” sang “server acknowledged” mà không đổi tên/ký hiệu.
5. Xóa trường đã deprecated theo lịch khi không còn consumers.

## 10. Correlation ID, operation ID, session và điều kiện nối log đa nền tảng

### 10.1. Phân biệt ba loại ID

| ID | Vòng đời | Giúp trả lời |
| --- | --- | --- |
| **Correlation ID** | Một luồng nghiệp vụ có thể gồm nhiều attempts/processes | Những events nào thuộc một hành trình? |
| **Operation ID/idempotency key** | Một thao tác bền trong outbox; giữ nguyên qua retry | Backend có áp dụng action trùng không? |
| **Request/attempt ID** | Mỗi lần HTTP thử gửi có thể khác nhau | Request nào timeout, request nào nhận ACK? |

Ví dụ:

~~~text
correlationId = corr-diag-042-204
operationId   = OP-SUBMIT-204-1

attempt 1:
  requestId = req-042-001
  outcome   = TIMEOUT_UNKNOWN_COMMIT

attempt 2:
  requestId = req-042-002
  outcome   = ALREADY_APPLIED_REV8
~~~

Đây là **một operation với hai requests**, không phải hai lần gửi biên bản. Nếu tạo operation ID mới ở attempt 2, backend có thể ghi nhận action thứ hai; khi đó bug là idempotency, không chỉ logging.

### 10.2. Nối correlation qua các lớp

~~~mermaid
flowchart LR
    UI["UI event corr-X"] --> DB["Local transaction corr-X"]
    DB --> OUT["Outbox row corr-X + op-Y"]
    OUT --> W1["Worker attempt 1 req-A"]
    OUT --> W2["Worker attempt 2 req-B"]
    W1 --> API["Backend op-Y ledger"]
    W2 --> API
    API --> ACK["Canonical revision"]
    ACK --> DB
~~~

Nếu correlation ID chỉ được giữ trong memory của ViewModel, process death làm đứt chuỗi. Khi quy trình cần quan sát qua restart, phải **persist correlation context tối thiểu với outbox operation**, rồi worker đọc lại. Không cần persist toàn bộ stacktrace hoặc raw UI payload.

### 10.3. Propagate thông tin nào qua HTTP?

Có thể dùng header request ID/correlation theo contract do backend đồng ý. Ví dụ:

~~~http
POST /v1/inspections/INSP-204/actions HTTP/1.1
X-Correlation-ID: corr-diag-042-204
Idempotency-Key: OP-SUBMIT-204-1
Content-Type: application/json

{"action":"SUBMIT","expectedRevision":7}
~~~

Đây là **API mẫu**, không phải tiêu chuẩn header bắt buộc của mọi server. Không gửi tenant ID hoặc claim phân quyền chỉ để backend tin vào header; server phải xác định authorization từ session/token đã được xác minh. Trong production, request/correlation IDs phải đáp ứng validation và không mang PII. Log chỉ route template và status, không in raw Authorization header.

### 10.4. Kotlin coroutines và context

Kotlin coroutine có thể chuyển từ main thread sang `Dispatchers.IO` rồi về main. Nếu logging gắn correlation ID chỉ bằng `ThreadLocal` truyền thống mà không có coroutine-aware propagation, ID có thể mất hoặc rò giữa tasks khi thread được tái sử dụng.

Chiến lược dễ hiểu:

~~~kotlin
data class DiagnosticContext(
    val correlationId: String,
    val operationId: String?,
    val sessionGeneration: Long
)

suspend fun syncOne(
    context: DiagnosticContext,
    operation: SubmitOperation,
    gateway: SubmissionGateway
) {
    // Context passed explicitly through suspend boundaries.
    // Domain/gateway are application-defined interfaces.
    gateway.submit(operation, context)
}
~~~

Đây là pseudocode sử dụng các interface của app, không phải hàm SDK có sẵn. Khi dùng MDC/ThreadLocal, nên dùng giải pháp coroutine-aware (`asContextElement` hoặc context propagation mà logging library hỗ trợ) và **test cancellation/concurrency**, không giả thread name tự động định danh một operation.

### 10.5. Swift structured concurrency

Swift có thể truyền context tường minh qua các hàm async, hoặc dùng **Task-local values** khi phạm vi phù hợp:

~~~swift
enum DiagnosticTaskContext {
    @TaskLocal static var correlationID: String?
}

func performSync(correlationID: String) async throws {
    try await DiagnosticTaskContext.$correlationID.withValue(
        correlationID
    ) {
        try await syncPendingOperation()
    }
}
~~~

`syncPendingOperation()` là hàm giả định; `@TaskLocal` yêu cầu Swift concurrency phù hợp. Task-local context áp dụng theo **structured task inheritance**; detached tasks, SDK callbacks hoặc các boundaries không liên kết không nhất thiết giữ context như kỳ vọng. Quan trọng hơn, context của một operation cần được **persist riêng** nếu work phải sống qua process termination.

### 10.6. Session-generation ngăn log lẫn tài khoản

Giả sử:

~~~text
09:00:00 account A generation=21 sends operation Y
09:00:01 user logs out A
09:00:02 account B generation=22 becomes active
09:00:03 response for Y arrives late
~~~

Log nên đủ phân biệt:

- Request tạo dưới session-generation 21.
- Current UI session-generation 22.
- Callback được **ignored/isolated** hoặc xử lý trong A-owned storage theo policy.
- Không chuyển status/data của A sang màn hình B.

**Không log raw session token** để phân biệt tài khoản. Opaque session generation + test-safe account scope đủ cho phần lớn chẩn đoán client; backend còn phải tự kiểm authorization và tenant.

### 10.7. Correlation không thay thứ tự nhân quả

Cùng correlation ID nhưng log từ UI, worker và server có thể đến **không theo thứ tự timestamp**. Đọc **event type + operation ledger + local transaction boundaries** để dựng quan hệ nhân quả. Đặc biệt, một server trace có event COMMITTED không bảo đảm UI đã render kết quả, còn event UI SUCCESS không bảo đảm server thực sự COMMITTED nếu app có bug.

## 11. Android lifecycle, WorkManager và log khi process thay đổi

### 11.1. Lifecycle và worker không phải một thứ

| Hiện tượng | Event/điểm đo nên có | Không được suy diễn |
| --- | --- | --- |
| Activity `onPause/onStop` | UI đang rời tương tác/visible state tương ứng | App process chắc chắn chết |
| Application/process start | Build/process identity, startup source | Mọi cache dữ liệu đều mới |
| WorkManager enqueue | Work request/id, constraints | Worker chắc chắn được chạy ngay |
| Worker doWork start | Attempt, operation count, start timestamp | Network chắc chắn sẵn sàng |
| Worker returns retry | Reason, next policy (nếu biết) | OS sẽ retry đúng một thời điểm tuyệt đối |
| App force-stop/OS kill | Diagnostics nếu có; DB/outbox state khi mở lại | `finally` luôn chạy |
| Work constraints thay đổi | Network/battery/idle constraints tương ứng | App tự điều khiển toàn bộ OS scheduler |

Android system có thể trì hoãn work bởi constraints, quota hoặc policy. Không biến một log `sync.work.enqueued SUCCESS` thành “biên bản đã được đồng bộ”.

### 11.2. Ghi điểm bắt đầu/kết thúc Worker

~~~kotlin
class SyncWorker(
    appContext: android.content.Context,
    params: androidx.work.WorkerParameters,
    private val diagnostics: DiagnosticSink,
    private val coordinator: SyncCoordinator
) : androidx.work.CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val correlationId = coordinator.safeCorrelationId()
        diagnostics.write(
            SyncLogRecord(
                event = SyncEvent.WORK_STARTED,
                correlationId = correlationId,
                attempt = runAttemptCount + 1,
                outcome = SafeOutcome.STARTED
            )
        )

        return try {
            when (coordinator.runOneBatch()) {
                BatchResult.COMPLETED -> Result.success()
                BatchResult.TEMPORARY_FAILURE -> Result.retry()
                BatchResult.PERMANENT_FAILURE -> Result.failure()
            }
        } catch (cancelled: kotlinx.coroutines.CancellationException) {
            throw cancelled
        }
    }
}
~~~

**Mã là skeleton:** `SyncCoordinator`/`BatchResult` là kiểu tự định nghĩa; WorkerFactory/DI phải inject đúng, không giả WorkManager trực tiếp khởi tạo constructor có dependency thứ tư. `runAttemptCount` do WorkManager cung cấp, nhưng cách đánh số hiển thị ở ví dụ dùng **attempt = runAttemptCount + 1** theo contract nhóm. Một worker có thể bị ngắt khi chưa ghi kết thúc; muốn biết trạng thái thực của WorkManager cần truy vấn/test work info, không chỉ trông chờ event FINISHED.

### 11.3. Điểm logging đặt ngoài và trong transaction

Đối với Room:

~~~text
UI onClick:
  inspection.submit.requested

Room transaction:
  update local inspection
  insert outbox row (same transaction)

AFTER transaction successful:
  outbox.operation.persisted

WorkManager enqueue success:
  sync.work.enqueued

Worker running:
  sync.work.started
~~~

Không viết log `outbox.operation.persisted` ngay sau khi gọi DAO đầu tiên nếu transaction có thể rollback khi insert outbox lỗi. Có thể log `outbox.stage.attempted` ở trước khi bắt đầu, nhưng outcome phải chính xác.

### 11.4. ANR và lỗi main thread

Nếu app đơ khi người dùng nhấn Gửi:

- Xác nhận UI thread/main thread có bị chặn bởi SQL, JSON parse lớn, I/O đồng bộ hoặc deadlock không.
- Xem ANR/trace và thread dump nếu OS/thiết bị cung cấp.
- Sử dụng Android Studio profiler, System Trace, StrictMode trong debug/test theo nhu cầu.
- Gắn log phase trước/sau các boundary lớn để khoanh vùng, nhưng không spam log trong mỗi frame.

Một log `"onClick started"` mà không có `"onClick finished"` **chưa đủ kết luận** thread chết tại hàm đó: log end có thể bị filter/drop hoặc process terminate. Stack/thread diagnostics mới là bằng chứng mạnh hơn.

### 11.5. Crash loop và PID reuse

Trong crash loop, các PID xuất hiện khác nhau; một instance có thể bị kill rồi launch lại trước khi developer xem logs. Khi đọc:

1. Nhóm events theo **process start ID** (opaque run/session process ID) nếu có.
2. So khớp PID với mốc process start, không coi PID duy nhất trong mọi thời gian.
3. Đọc crash buffer/OS reports để hiểu điều gì làm process kết thúc.
4. Kiểm local outbox khi khởi động lại: operation đã persist chưa?
5. Không dùng log còn lại làm cơ sở duy nhất để tuyên bố data loss.

### 11.6. Log khác với WorkManager state machine

WorkManager có trạng thái request như `ENQUEUED/RUNNING/SUCCEEDED/FAILED/BLOCKED/CANCELLED` tùy công việc và version. Một log app `sync.work.finished outcome=success` có thể khác với state WorkManager nếu process bị chết ngay sau; cần đối soát **WorkInfo, local DB, backend ledger** theo trường hợp. Đặc biệt chained work và unique work policies có thể khiến một job bị thay hoặc cancel.

## 12. iOS application/scene lifecycle, background tasks và console gaps

### 12.1. Không nhầm scene phase với server sync

SwiftUI có thể quan sát `scenePhase`; UIKit có scene/application callbacks. Một scene chuyển background không có nghĩa URLSession request đã kết thúc, và một application trở về active không chứng minh background task đã chạy.

Các sự kiện có ích:

~~~text
ios.scene.phase_changed -> BACKGROUND
sync.operation.pending_count_observed -> 1
sync.background.request_submitted -> SUCCESS
ios.process.started -> new generation
sync.pending.recovered -> 1
sync.http.request_dispatched -> attempt 2
~~~

**Tên event minh họa**: khi định nghĩa state, dùng known enums thay vì chuỗi tự do. Tránh log thay đổi scenePhase mỗi lần UI re-render; chỉ ghi transition thực và phù hợp volume policy.

### 12.2. BGTaskScheduler là cơ hội được OS cấp

Khi ứng dụng gọi API schedule BGTask, log chỉ nên ghi **request scheduling accepted/rejected**, không ghi `"sync executed"`. iOS có thể trì hoãn, hủy hoặc không cấp thời gian chạy theo conditions. Với background URLSession, hệ điều hành có cơ chế riêng cho transfer, cần kiểm **task completion/delegate callback và state được lưu bền**.

Một app force-quit có thể ảnh hưởng background execution khác với OS termination thông thường; đừng gộp mọi hành động “đóng app” thành một case. Khi tái hiện, ghi rõ cách làm app mất foreground/được kết thúc.

### 12.3. Lifecycle log cần biết process generation

~~~swift
struct ProcessDiagnosticContext {
    let processGeneration: String // random opaque ID per launch
    let launchReasonCode: String?  // app-classified, not guessed
}

func recordSceneChange(
    phaseCode: String,
    logger: Logger
) {
    // Only pass controlled enum strings as public values.
    logger.info(
        "event=ios.scene.phase_changed phase=\(phaseCode, privacy: .public)"
    )
}
~~~

Ví dụ `Logger` yêu cầu `import os`, được giả định từ mục trước. Không log user identity, notes hoặc full navigation stack. Nếu không biết launch reason, ghi **unknown** thay vì suy đoán “restored from background” khi thực chất user vừa cold-launch.

### 12.4. Console gap không đồng nghĩa event không xảy ra

Khi iOS suspend app, code không tiếp tục chạy tùy ý; lúc app trở lại, logs trước/sau có thể thiếu do app bị terminate hoặc OS log policy. Nếu user nói “không thấy sync”, cần kiểm:

- Outbox có tồn tại sau restart không?
- Có request scheduling được accepted?
- App/extension/background URLSession delegate nào nhận callback?
- Server có operation ledger không?
- App có nhận/ghi canonical ACK không?
- Có iOS crash/termination/hang diagnostics không?

Không dùng `print` trên Xcode console để chứng minh một tác vụ nền đã chạy trên thiết bị thực tế sau khi tách debugger.

### 12.5. Time budget và cleanup

Một BGTask phải thực hiện công việc bounded, có expiration handling theo API và khả năng lưu trạng thái để retry. Nếu log chỉ thấy `sync.work.started` rồi im lặng, có thể bị expiration, OS termination hoặc logging drop. Instrument **điểm chuẩn bị kết thúc/expiration** khi callback được giao, nhưng không phụ thuộc callback đó luôn chạy trước kill. Dữ liệu bền và backend reconciliation vẫn là nguồn kiểm quyết định.

### 12.6. Chẩn đoán permission và notification

Khi notification không xuất hiện, cần phân biệt:

- App đã request scheduling/delivery ở boundary chưa?
- Người dùng có cấp notification authorization?
- App đang foreground/background và quy tắc hiển thị nào áp dụng?
- Thiết bị có Focus/Do Not Disturb hoặc notification summary policies?
- Payload/API bên server đúng?
- Callback/capability được hệ điều hành thực hiện?

Log `notification.requested SUCCESS` chỉ chứng minh **adapter nhận request theo contract**, không chứng minh thông báo đã được hiển thị tới người dùng.

## 13. Đọc log mạng: HTTP status, retry và lỗi không rõ server đã commit hay chưa

### 13.1. Sáu lớp lỗi cần phân biệt

| Loại lỗi | Triệu chứng | Log tối thiểu có ích | Không nên làm |
| --- | --- | --- | --- |
| Offline/no route | Request chưa kết nối | `NETWORK_OFFLINE`, retry policy | Gọi lỗi “server 503” khi không có response |
| DNS/TLS | Không thiết lập transport | `DNS_LOOKUP_FAILED/TLS_HANDSHAKE_FAILED` | Tắt TLS validation cho dễ chạy |
| Timeout | Không có ACK trong giới hạn | `NETWORK_TIMEOUT`, attempt, duration | Kết luận server chắc chắn không xử lý |
| HTTP 4xx | Server đã phản hồi, cần phân loại | status, safe API error code | Retry 401/403 liên tục như 503 |
| HTTP 5xx | Backend/gateway lỗi | status, request correlation, retry budget | Log raw response body |
| Decoding/protocol | Payload không đúng schema | `JSON_DECODING_INVALID`, schema version | Trả default success hoặc nuốt exception |

Với network instrumentation, nên ghi **mã kết quả/phase** chứ không phải toàn bộ URL/headers/body. `Authorization`, cookies, query secrets và request body chứa notes có thể bị lộ trong log nếu bật HTTP logging interceptor ở mức BODY.

### 13.2. Các trạng thái 401/403/409/429/503

~~~text
401 AUTH_REQUIRED:
  token/session invalid; pause sync and refresh/re-auth per policy.

403 FORBIDDEN:
  authenticated, but not authorized for this operation.
  stop blind retries; surface safe error.

409 CONFLICT:
  expected revision differs from canonical server state.
  reconcile; do not overwrite blindly.

429 RATE_LIMITED:
  honor documented backoff/Retry-After as applicable.

503 TEMPORARY_UNAVAILABLE:
  bounded retry with stable operation ID.
~~~

Đây là cách diễn giải **điển hình**; mỗi API có contract riêng. HTTP 409 có thể mô tả conflict khác revision, và một ứng dụng có thể chọn mapping cụ thể. Một log chuẩn nên giữ `http_status` và `api_error_code` tách nhau khi được phép.

### 13.3. Kotlin: OkHttp event logging theo whitelist

Nếu app dùng OkHttp/Retrofit, có thể đặt interceptor instrumentation:

~~~kotlin
import okhttp3.Interceptor
import okhttp3.Response

class SafeHttpDiagnosticInterceptor(
    private val sink: HttpDiagnosticSink,
    private val time: () -> Long
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val start = time()

        return try {
            val response = chain.proceed(request)
            sink.record(
                HttpDiagnostic(
                    routeCode = "INSPECTION_SUBMIT",
                    method = request.method,
                    status = response.code,
                    durationMs = (time() - start).coerceAtLeast(0)
                )
            )
            response
        } catch (io: java.io.IOException) {
            sink.record(
                HttpDiagnostic(
                    routeCode = "INSPECTION_SUBMIT",
                    method = request.method,
                    status = null,
                    durationMs = (time() - start).coerceAtLeast(0),
                    errorCode = "NETWORK_IO"
                )
            )
            throw io
        }
    }
}
~~~

`HttpDiagnosticSink/HttpDiagnostic` là kiểu **ứng dụng tự định nghĩa**, `time` phải dùng monotonic source (ví dụ `SystemClock.elapsedRealtime()`). Snippet minh họa khái niệm: nếu interceptor dùng chung cho tất cả endpoints, **không** hardcode route `INSPECTION_SUBMIT`; hãy gắn route code qua cấu hình/typed request tag đã whitelist và không suy bằng raw URL có PII. Interceptor cũng có thể ghi nhiều events do retry/redirect tùy vị trí application/network interceptors trong OkHttp; cần chọn rõ tầng quan sát. Không gọi `response.body.string()` chỉ để log vì có thể consume body và phá decoder.

### 13.4. API log và client log phải nói cùng một ngôn ngữ

Ví dụ server có operation ledger:

~~~json
{
  "event": "submission.operation.applied",
  "operation_id": "OP-SUBMIT-204-1",
  "request_id": "req-042-001",
  "outcome": "APPLIED",
  "canonical_revision": 8
}
~~~

Client có thể ghi:

~~~json
{
  "event": "sync.http.response_received",
  "operation_id": "OP-SUBMIT-204-1",
  "request_id": "req-042-001",
  "outcome": "NETWORK_TIMEOUT"
}
~~~

Hai event **không mâu thuẫn**: backend đã commit, nhưng response không tới client. Đừng biến timeout thành một operation ID mới. Retry với **cùng operation ID** có thể trả `ALREADY_APPLIED`; log client sau đó mới chứng minh app biết canonical state.

### 13.5. Swift URLSession: đo response mà không đọc raw body

~~~swift
import Foundation

func sendWithDiagnostics(
    request: URLRequest,
    session: URLSession,
    diagnostics: SafeHTTPDiagnostics,
    correlationID: String
) async throws -> (Data, URLResponse) {
    let start = ProcessInfo.processInfo.systemUptime
    do {
        let result = try await session.data(for: request)
        let ms = Int(
            max(
                0,
                (ProcessInfo.processInfo.systemUptime - start) * 1000
            )
        )
        let status = (result.1 as? HTTPURLResponse)?.statusCode
        diagnostics.record(
            route: .inspectionSubmit,
            status: status,
            durationMs: ms,
            correlationID: correlationID
        )
        return result
    } catch {
        diagnostics.record(
            route: .inspectionSubmit,
            status: nil,
            durationMs: Int(
                max(
                    0,
                    (ProcessInfo.processInfo.systemUptime - start) * 1000
                )
            ),
            correlationID: correlationID
        )
        throw error
    }
}
~~~

`SafeHTTPDiagnostics` và `.inspectionSubmit` là types do app định nghĩa; code là adapter skeleton. `systemUptime` dùng cho duration, không thay UTC timestamp. URLSession metrics (ví dụ `URLSessionTaskMetrics`) có thể bổ sung DNS/connect/TLS/transfer timings qua delegate API phù hợp. Đừng tự in raw `URLRequest`: có thể chứa Authorization headers và URL query secrets. Lỗi cancellation cần được phân loại khác lỗi DNS/TLS/timeout ở adapter hoàn chỉnh.

### 13.6. Lưu ý HTTP logging middleware

Các thư viện logging có chế độ **BODY/HEADERS** có thể ghi secrets ngay cả khi application logger đã an toàn. Trước khi bật:

1. Giới hạn môi trường debug/test được kiểm soát.
2. Tắt hoặc redact Authorization/cookies/tokens và các sensitive fields.
3. Không ghi URL query params có secret hoặc request body chứa PII.
4. Giới hạn payload size, sampling và retention.
5. Đảm bảo release build không vô tình bật verbose interception.

**Không** dựa hoàn toàn vào redaction bằng regex sau khi log đã được phát; tốt nhất **không đưa dữ liệu nhạy cảm vào bản ghi từ đầu**.

## 14. Đọc lỗi local DB, cache, outbox và thứ tự bất đồng bộ

### 14.1. Tìm “mốc commit” thay vì log mỗi query

Giả sử flow:

~~~text
09:00:10.000 inspection.submit.requested
09:00:10.003 outbox.stage.started
09:00:10.019 outbox.operation.persisted
09:00:10.025 sync.work.enqueued
~~~

Mốc `outbox.operation.persisted` phải được đặt **sau giao dịch** đã hoàn tất theo API local adapter. Nó không thay thế test transaction; nhưng nếu hai test runs đều không có mốc này dù có stage.started, có thể khoanh vùng DAO/transaction errors.

### 14.2. Phân biệt các lỗi local

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng bổ sung |
| --- | --- | --- |
| Outbox 0 ngay sau tap | Validation không qua, DAO chưa gọi, transaction rollback | Test store/reducer, DAO integration |
| Outbox 1 nhưng UI báo SUBMITTED | UI reducer gộp pending với server ACK | UI state unit/component test |
| Outbox 2 cùng operation ID | Thiếu unique constraint hoặc double staging | DB query/constraint & idempotency test |
| Outbox vẫn 1 sau server ACK | ACK transaction fail, process kill trước local commit | DB/WorkerInfo/recovery test |
| Revision local giảm từ 8 về 7 | Late response/stale cache overwrote new state | Version guard, concurrency tests |
| Logout A rồi B thấy dữ liệu A | Session/account partition lỗi | Auth scope/DB partition tests |

Một log kiểu `db.insert success` không đủ chỉ ra **transaction có gồm cả update inspection + insert outbox hay không**. Cần kiểm atomicity bằng test gây lỗi giữa hai thao tác.

### 14.3. Ghi account scope an toàn

Để debug “B nhìn thấy dữ liệu của A”, cần đủ context:

~~~text
event=inspection.cache.read
account_scope=TEST_TENANT_NORTH
session_generation=21
record_kind=INSPECTION
outcome=SKIPPED_ACCOUNT_CHANGED
~~~

Production logs có thể chỉ lưu **opaque scoped identifier** hoặc flag `account_changed=true` thay vì tenant names nếu tenant name là dữ liệu nhạy cảm. Quan trọng nhất là **không log raw access tokens và không dùng token làm correlation key**.

### 14.4. Kotlin coroutine: thread không phải operation

~~~text
09:00:10.019 TID=44 op=Y local transaction committed
09:01:05.010 TID=62 op=Y worker started
09:01:05.122 TID=65 op=Y HTTP response received
09:01:05.125 TID=44 op=Y ACK written
~~~

Cùng operation chạy trên nhiều TIDs là bình thường nếu coroutine chuyển dispatcher. Ngược lại cùng TID có thể xử lý nhiều operations lần lượt. **Đừng nhóm log chỉ theo thread**; dùng correlation/operation IDs.

### 14.5. Swift actor hops và reentrancy

Một Swift `actor` giúp cô lập state, nhưng method async có thể **suspend** tại `await`; trong thời gian đó một task khác có thể tác động state theo actor semantics. Log nên nêu revision/session generation trước/sau nếu luồng có race; **không chỉ dựa vào việc hai dòng của cùng actor xuất hiện gần nhau** để suy không có interleaving.

### 14.6. Cancellation khác failure

Trong Android WorkManager, Swift Task hoặc URLSession:

- `CANCELLED`: có thể là kết quả chuyển account, navigation hoặc OS policy.
- `RETRYABLE_FAILURE`: network temporarily unavailable, timeout hoặc 503 theo policy.
- `TERMINAL_FAILURE`: violation/invariant/authorization không tự retry.
- `SUCCESS`: hoàn thành điều kiện cụ thể của step.

Đừng gom cancellation vào `NETWORK_ERROR` vì dashboards sẽ báo sự cố mạng giả. Cũng đừng dùng mọi cancellation như success nếu outbox operation chưa được lưu bền.

### 14.7. Trạng thái bất đồng bộ cần biết “ai viết cuối”

Một UI bug:

~~~text
T1: refresh GET sends, expects revision 7
T2: submit ACK arrives, saves revision 8
T3: older GET revision 7 arrives and overwrites local/UI
~~~

Log ở **boundary apply canonical update** nên có:

~~~text
event=inspection.state.apply
incoming_revision=7
current_revision=8
outcome=SKIPPED_STALE
~~~

Nếu log có `outcome=APPLIED` với incoming revision nhỏ hơn, có thể chỉ ra bug. Không chỉ log `GET completed`; sự kiện quan trọng là **ứng dụng quyết định áp dụng hay bỏ qua** response.

## 15. Đánh giá độ tin cậy của logs: filter, mất dữ liệu và thứ tự

### 15.1. Bộ lọc và chính sách level có thể che event

Khi không thấy `sync.work.started`:

1. Bạn có đang lọc nhầm process/tag/category không?
2. Log level của event có bị tắt/sampled không?
3. Process có restart trước/giữa lần thu không?
4. Có đang xem buffer/time window sai hoặc dữ liệu bị overwrite không?
5. Worker có bị OS hoãn, cancel hoặc không được enqueue không?
6. Có ghi event nhưng logger bị lỗi hoặc chưa flush không?

Chỉ sau khi loại trừ tín hiệu bị thiếu mới dùng **trạng thái WorkManager/BGTask, DB và OS diagnostics** để suy hoạt động.

### 15.2. Vì sao timestamp không thể thay correlation

Ví dụ thiết bị lệch đồng hồ 1 giây:

~~~text
Device 09:01:07.200 sync.http.response_received
Server 09:01:06.800 submission.operation.applied
~~~

Không kết luận server commit “trước khi request được gửi” nếu chỉ nhìn đồng hồ hai máy. Dùng request/operation IDs, server receive time và causal order. Một action có thể được ghi nhận sớm hơn do clock skew.

### 15.3. Duration cần đo bằng monotonic

- Android: `SystemClock.elapsedRealtime()` hoặc nguồn monotonic thích hợp.
- iOS: `ProcessInfo.processInfo.systemUptime` / ContinuousClock hoặc metric facility thích hợp.
- Server: monotonic timing cho duration và wall-clock cho timestamp.

So sánh logs cần biết **duration_ms**, không suy duration bằng trừ timestamp local/server khác clock.

### 15.4. Buffer size, retention, sampling

Logcat lưu trong buffers hữu hạn và có thể quay vòng; Unified Logging có chính sách lưu/hiển thị riêng, debug logs có thể không tồn tại lâu. Với hệ thống thu logs lên backend, cần:

- Event sampling theo loại/level, không chọn random vô điều kiện làm mất mọi failure.
- Storage quota và rate limiting.
- TTL/retention theo mục đích.
- Privacy/access controls.
- Cơ chế drop counters nếu log pipeline bị quá tải.

**Không** đưa một queue business vào logger rồi coi log retention là cam kết bền. Outbox, ledger và audit nghiệp vụ phải là hệ thống dữ liệu riêng.

### 15.5. A/B testing và flags có thể khiến traces khác

Hai thiết bị cùng build nhưng có feature flags khác có thể đi qua luồng khác. Có thể ghi **feature-flag version/variant code** theo allowlist khi không làm lộ thông tin nhạy cảm. Đừng log toàn bộ remote config nếu chứa secrets hoặc user targeting. Khi đối chiếu bugs, cố định cấu hình test để so sánh cùng điều kiện.

### 15.6. Logs của SDK bên thứ ba cần được xem là dữ liệu không kiểm soát

HTTP libraries, analytics SDKs, crash SDKs và platform frameworks có thể ghi các messages riêng. Không suy mọi dòng tag giống tên app được phát bởi wrapper an toàn của mình. Cần audit log level/sensitive fields của dependencies và cấu hình release; không có bộ lọc Regex toàn cục nào bảo đảm che mọi secret trong logs bên thứ ba.

### 15.7. Debugger làm thay đổi hệ thống quan sát

Breakpoint dừng luồng, khiến timeout, retries, lifecycle và race đổi timing. Khi lỗi chỉ xuất hiện không attach debugger:

1. Tái hiện trong debug/test build **không đặt breakpoint**.
2. Thu event IDs/metrics minimal theo privacy policy.
3. Giữ fake network/clock nếu có thể làm lỗi tái hiện deterministic.
4. Thử device/simulator khác theo ma trận.
5. Đối chiếu backend ledger và local DB state sau khi lỗi.

Không “sửa lỗi” bằng thêm log/sleep nếu chưa hiểu vì sao logging làm triệu chứng biến mất.

## 16. Quyền riêng tư, an toàn thông tin và quản trị log

### 16.1. Dữ liệu nào không được ghi?

| Dữ liệu | Vì sao rủi ro | Gợi ý thay thế |
| --- | --- | --- |
| Password, OTP, refresh/access token | Có thể chiếm tài khoản | Log `AUTH_REQUIRED`, không log giá trị |
| Authorization/Cookie headers | Chứa secrets/session | Log có header hay không (boolean), không log content |
| PII: email, phone, địa chỉ | Lộ thông tin cá nhân | Opaque correlation ID hoặc test-safe labels |
| GPS chính xác, lịch sử vị trí | Nhạy cảm, dễ tái định danh | Log capability/error category, không raw coordinates |
| Ảnh/biên bản/notes | Có thể chứa dữ liệu khách | File type/size band, checksum theo policy nếu cần |
| Payment tokens, purchase receipts | Chứa thông tin thanh toán/entitlement | Status/category, transaction reference có policy |
| JWT/JWS, signed URL, device IDs | Có thể cấp quyền/truy vết cá nhân | Mã lỗi/trạng thái đã giảm dữ liệu |
| Full network request/response | Có thể chứa tất cả mục trên | Route template, status, duration, safe error code |

Đừng cho rằng “nó chỉ là log debug” thì an toàn: debug logs có thể được lưu vào CI artifacts, screenshot, issue tracker, crash report hoặc thiết bị dùng chung. Apple `.private` và Android log-level filtering **không thay yêu cầu minimization**.

### 16.2. Redaction trước khi ghi, không sau khi đã gửi

~~~text
UNSAFE:
  log.info("POST /inspection?token=abc123 ... note=...")
  -> then a later collector tries to regex-hide token

SAFER:
  log.info(
    event="sync.http.response_received",
    route="INSPECTION_SUBMIT",
    status=503,
    duration_ms=824
  )
~~~

Trong sản phẩm có logging library hỗ trợ structured fields, cần **allowlist** keys và value types ngay ở wrapper. Chỉ dựa vào regex/suffix field names có thể bỏ lọt thông tin trong exception message, path, JSON nested data hoặc user-input strings.

### 16.3. Privacy annotations của Apple không được hiểu sai

`.public` chỉ dùng cho dữ liệu **được phê duyệt công khai trong log**; `.private` yêu cầu OS che theo điều kiện nhưng có thể có môi trường/công cụ debug cho thấy giá trị. Vì vậy:

- Mã status/attempt từ enum cố định: có thể public theo policy.
- Opaque correlation ID: cân nhắc private/hash hoặc không log.
- Email, token, note, GPS: **không log**.
- Tên file/path có thể chứa username/địa chỉ: không log trực tiếp.

Không ghi token rồi tin giá trị `<private>` luôn bảo vệ trong mọi đường thu thập.

### 16.4. Log level và build variants

| Môi trường | Chiến lược minh họa |
| --- | --- |
| Unit/UI tests synthetic | Có thể bật DEBUG để chẩn đoán, không có PII |
| Debug build trên thiết bị developer | INFO/DEBUG có giới hạn, bảo vệ dữ liệu thật nếu account thật |
| Staging/internal | Event schema chuẩn, metrics/correlation, retention ngắn phù hợp |
| Release/production | Tránh verbose/noisy logging, chỉ fields/levels đã được privacy/security duyệt |
| Incident diagnostics có đồng ý của người dùng | Thu đúng phạm vi, TTL, quyền truy cập, không bật vĩnh viễn |

Không mặc định user đã đồng ý thu mọi logs chỉ vì đã cài ứng dụng. Tùy sản phẩm/địa bàn, cần tuân thủ chính sách quyền riêng tư, thông báo và cơ chế đồng ý/opt-out áp dụng.

### 16.5. Sampling và giữ failure có nghĩa

Ví dụ:

~~~text
event=ui.recomposition_debug       sample heavily / disabled
event=sync.work.started            limited / aggregated
event=sync.http.response_received  log safe status, metrics
event=sync.outbox.ack_persisted    keep minimal auditable outcome
event=SECURITY_SCOPE_VIOLATION     high priority, restricted access
~~~

Quy tắc sampling phải có **tỷ lệ, retention và hạn mức rõ**, không để một retry 503 mỗi giây tạo hàng triệu bản ghi. Tuy nhiên không thu đủ dữ liệu để tái dựng một lỗi nghiêm trọng cũng là vấn đề. Chọn mức đo theo rủi ro, test với traffic synthetic và đánh giá chi phí.

### 16.6. Access control và vòng đời của artifacts

Một bug report có thể đính kèm Logcat dump, Xcode console, crash trace hoặc screenshot. Cần:

1. Thu **tối thiểu cần thiết**, đúng khoảng thời gian/test fixture.
2. Redact và kiểm thủ công những chỗ có nguy cơ trước chia sẻ.
3. Đặt nơi lưu có phân quyền, không publish công khai.
4. Áp retention/deletion policy; tránh “giữ forever để tiện debug”.
5. Ghi ai được quyền xem và mục đích sử dụng.
6. Tránh lưu cả bộ production DB/ảnh khách chỉ để tái hiện một bug.

### 16.7. Tác động hiệu năng và năng lượng

Verbose logging trên main thread, serialize JSON lớn, gọi stacktrace liên tục hoặc ghi file sync có thể gây **jank, tiêu hao pin, tăng I/O và kích thước app data**. Logging cần:

- Có level gate trước các phép format đắt đỏ.
- Không serialize cả model lớn nếu event disabled.
- Rate limit các event trong vòng lặp/hot UI.
- Tránh file logging tự ý kéo dài background runtime.
- Theo dõi telemetry overhead, test trên thiết bị cấu hình thấp.

**Chẩn đoán phải có chi phí nhỏ hơn vấn đề đang điều tra**, không biến một lỗi hiếm thành lỗi hiệu năng phổ biến.

## 17. Runbook: từ báo lỗi của người dùng đến nguyên nhân có thể kiểm chứng

### 17.1. Bước 0 — xác nhận phạm vi và mức độ ảnh hưởng

Khi nhận ticket “bấm Gửi không thấy biên bản trên server”:

- Xác định platform/OS/build, app version, thời gian xảy ra và tính lặp lại.
- Hỏi điều kiện online/offline, app foreground/background, user có chuyển account không.
- Ghi expected user-facing state và observed state.
- Xác định ảnh hưởng: chỉ UI sai hay có nguy cơ **mất/ghi trùng dữ liệu**.
- Không yêu cầu người dùng gửi password, access token, raw full logs hoặc ảnh chứa PII qua kênh không an toàn.

Nếu là sự cố data integrity hoặc security/tenant isolation, ưu tiên bảo toàn bằng chứng và phối hợp incident protocol, không chỉ bảo user xóa app/data ngay.

### 17.2. Bước 1 — xây một reproduction recipe có kiểm soát

~~~text
Environment:
  app_build = synthetic-debug-1842
  platform = Android 15 emulator / iOS test simulator
  locale = vi_VN
  account = INSPECTOR-A synthetic
  record = INSP-204 DRAFT rev7
  local_outbox = empty
  network = OFFLINE
  fake_clock = 2026-12-10T09:00:00Z
  correlation_id = corr-diag-042-204

Steps:
  1. Open INSP-204.
  2. Enter synthetic note.
  3. Tap Submit while offline.
  4. Verify pending UI and one outbox operation.
  5. Switch online.
  6. Wait for worker/network response under a controlled script.
  7. Compare client and backend canonical state.
~~~

Đây là **một kịch bản test**, không phải lời hướng dẫn xóa dữ liệu production. Nếu lỗi chỉ xuất hiện trên thiết bị thật, đừng giả emulator đã đại diện mọi network/OS policies; ghi rõ khác biệt.

### 17.3. Bước 2 — thu logs trước khi chúng bị xoay

- Android: xem đúng thiết bị/package, `adb logcat -v threadtime` hoặc Android Studio Logcat; giữ time window, tag/correlation có ích.
- iOS: Xcode debug console/Apple Unified Logging hoặc công cụ diagnostics có quyền; chú ý khả năng log không retained.
- Backend: tra request/operation ID ledger với quyền phù hợp.
- DB test/local state: xác minh outbox row, revision, ACK, không dựa chỉ log.
- Crash/hang: lấy OS reports/profiler khi triệu chứng là crash/ANR, không chỉ console.

Không cần thu cả ngày logs nếu một khoảng 2 phút synthetic tái hiện đủ.

### 17.4. Bước 3 — dựng bảng chứng cứ

| Giả thuyết | Bằng chứng hỗ trợ | Bằng chứng bác bỏ |
| --- | --- | --- |
| UI không tạo operation | Không có local outbox sau tap; validation blocked | Outbox row đã commit, ID đúng |
| Local transaction rollback | Có stage attempted, DB constraint error, outbox 0 | Transaction commit/DB query cho thấy outbox 1 |
| Work không được chạy | WorkInfo enqueued/deferred; chưa có started | Worker started với đúng op ID |
| Network request không gửi | Offline/transport failure trước dispatch | Client request + server receive IDs khớp |
| Backend từ chối | HTTP 401/403/409, server ledger denied | Operation ledger APPLIED |
| Response mất sau commit | Server APPLIED, client TIMEOUT same request | Server chưa ghi nhận request |
| ACK local không lưu | Server APPLIED, outbox còn pending | Outbox ACK persisted và reopen state đúng |
| UI render stale | Local rev8 nhưng UI hiển thị rev7 | UI theo local rev8 sau refresh |
| Account scope sai | A callback applied under B generation | Callback ignored/scope guard logged + UI B clean |

Mỗi giả thuyết cần **cách kiểm phủ định**. Nếu chỉ săn những dòng xác nhận ý nghĩ ban đầu, ta dễ rơi vào confirmation bias.

### 17.5. Bước 4 — tìm “lỗ hổng quan sát”

Nếu có `outbox.operation.persisted` và `sync.work.enqueued` nhưng không có `sync.work.started`:

1. Kiểm filter, process ID và log policy.
2. Kiểm WorkInfo/constraints và process lifecycle.
3. Kiểm scheduler/enqueue contract qua unit/integration.
4. Trên iOS, kiểm BGTask request, OS lifecycle/termination và alternative transfer path.
5. Nếu bằng chứng vẫn thiếu, đặt instrumentation ở **boundary worker start** với safe event, tái hiện.

**Không** suy từ một log gap ra ngay “Android/iOS làm mất job”.

### 17.6. Bước 5 — tái hiện với fault injection

Thay vì đợi mạng thực chập chờn, dùng fake/test server có script:

~~~text
Case A: OFFLINE -> ONLINE -> HTTP 200 rev8
Case B: HTTP 503 -> bounded retry -> HTTP 200 rev8
Case C: backend COMMIT rev8 -> drop HTTP ACK
        -> retry same operationId -> ALREADY_APPLIED rev8
Case D: backend canonical rev8, client expected rev7 -> 409
Case E: account A logout, B login -> late A response
~~~

Ở mỗi case, xác minh **log event sequence hợp đồng** và **DB/backend/UI state**. Nếu case C log “request failed” nhưng server đã APPLIED, hành vi đúng là giữ operation pending và retry cùng ID; log cần nói “timeout/unknown result”, không nói “server did not apply”.

### 17.7. Bước 6 — xử lý lỗi và viết regression test

Một fix hoàn chỉnh có:

- Root-cause statement chỉ ra **điểm sai** (ví dụ ACK local bị xóa trước khi ghi DB).
- Minimal reproducible test và dữ liệu synthetic.
- Unit test state machine hoặc DAO/HTTP/worker integration phù hợp.
- Event schema/log level điều chỉnh nếu thiếu tín hiệu.
- Acceptance rằng logging không lộ secrets và không tạo timing regression.
- Bằng chứng rerun trên Android/iOS và lifecycle condition liên quan.

Đừng chỉ thêm log rồi đóng ticket nếu data integrity bug chưa có test ngăn tái phát.

### 17.8. Mẫu bug report

~~~text
Title: Offline submit shows SUBMITTED before server ACK
Severity: data-integrity risk
Build: Android debug-1842, API 35 emulator (synthetic)
Fixture: INSP-204 DRAFT rev7 / op OP-SUBMIT-204-1
Correlation: corr-diag-042-204
Steps: offline submit -> reconnect -> simulate HTTP timeout
Expected: PENDING_SYNC until canonical ACK; preserve outbox
Observed: UI SUBMITTED while outbox pending; no local ACK event
Evidence:
  09:00:10 outbox.operation.persisted
  09:01:06 sync.http.response_received NETWORK_TIMEOUT
  09:01:06 inspection.ui.state_rendered SUBMITTED
Backend ledger: no ACK returned to client
Hypothesis: reducer maps any completed network attempt to success
Next tests: reducer unit test + UI pending state + API lost-ACK scenario
Cleanup: synthetic test records removed
~~~

Không tự khẳng định hypothesis là root cause khi chưa test. Bản report này chứa giả thuyết kiểm được, không có token/PII thật.

## 18. Phản mẫu khi đọc và tạo log

### 18.1. “Dòng cuối cùng là nguyên nhân crash”

Phản mẫu: log cuối là `onResume`, kết luận `onResume` gây crash. Khả năng khác: log buffer bị drop, crash ở thread khác, OS kill, app chưa flush. **Sửa:** kiểm crash stack/thread dump, process identity và tái hiện có instrumentation.

### 18.2. Tìm mỗi ERROR

Phản mẫu: không thấy ERROR nên app đúng. Nhưng retry có thể báo WARN, operation stale bị skip ở INFO, worker bị constraints ở system state. **Sửa:** lọc theo **workflow/correlation/phase** và đối soát state, không theo severity đơn độc.

### 18.3. Gọi mọi success như nhau

~~~text
Submitted success
~~~

Thiếu biết “UI accepted tap”, “local outbox staged”, “HTTP 200 arrived” hay “server committed”. **Sửa:** event names chỉ rõ boundary và outcome.

### 18.4. In đối tượng toàn phần

~~~kotlin
Log.d("Sync", "User=$user Session=$session Response=$response")
~~~

**Lỗi:** data classes có thể in email/token/notes/PII. **Sửa:** allowlisted event schema, không đưa raw payload ra log.

### 18.5. Log request/response BODY trong release

**Lỗi:** dễ lộ Authorization headers, session cookies, signed URLs, dữ liệu riêng tư và gây overhead. **Sửa:** route template + status + duration + safe error code; audit cấu hình của third-party interceptors.

### 18.6. Dùng wall-clock để đo latency

~~~text
duration = Date.now() - startDate
~~~

**Lỗi:** clock jump do NTP/user làm duration sai. **Sửa:** monotonic clock; dùng UTC wall time cho timestamp và monotonic source cho elapsed duration.

### 18.7. Dùng thread ID thay correlation ID

**Lỗi:** coroutine/Swift tasks có thể chuyển thread hoặc cùng thread chạy nhiều operations. **Sửa:** propagate correlation/op IDs qua boundaries, log thread chỉ để điều tra scheduling.

### 18.8. Tạo operation ID mới sau timeout

**Lỗi:** log không nối retries, backend có thể tạo duplicate side effect. **Sửa:** persist operation ID bền trong outbox và dùng lại cho request retry; request ID có thể mới cho mỗi attempt.

### 18.9. Bật log quá dày để bắt lỗi race

**Lỗi:** logging thay timing khiến bug biến mất hoặc tạo jank. **Sửa:** event tại boundary + sampling, deterministic fault injection, thread/trace profiling khi cần.

### 18.10. Xóa Logcat buffer trước khi báo lỗi

**Lỗi:** mất bằng chứng của lần chạy trước và ảnh hưởng thiết bị dùng chung. **Sửa:** thu/redact logs có liên quan trước; chỉ clear theo quy trình device test được sở hữu.

### 18.11. Quên time zone và lệch đồng hồ

**Lỗi:** server log trông sớm hơn client. **Sửa:** UTC/timestamp source được ghi rõ, correlation IDs, monotonic duration và causal ordering.

### 18.12. Suy không có log = không chạy

**Lỗi:** event có thể bị filter, sampled, buffer xoay, process kill hoặc OS không retained. **Sửa:** kiểm nguồn/log policy, DB state, scheduler/OS reports và server ledger.

### 18.13. Ghi event success trước transaction commit

**Lỗi:** event “persisted” xuất hiện dù insert outbox rollback. **Sửa:** chỉ ghi success sau commit, event attempted trước commit nếu thật sự hữu ích.

### 18.14. Lấy message exception làm error code

**Lỗi:** message localized/thay theo phiên bản, có thể chứa URL hoặc PII. **Sửa:** safe typed `NETWORK_TIMEOUT/HTTP_409_REVISION_CONFLICT`; dùng stacktrace đã lọc theo quy trình diagnostics được cấp phép.

### 18.15. Dùng raw account/token làm correlation

**Lỗi:** tiết lộ secrets và mất isolation. **Sửa:** opaque ID do hệ thống cấp, session generation và account-scope code không nhạy cảm, logging policy riêng.

### 18.16. Coi log queue là lưu trữ nghiệp vụ

**Lỗi:** logs có thể bị mất trước flush, rotate hoặc sampling. **Sửa:** outbox và backend idempotency ledger là storage có transaction/retention riêng, log chỉ là chẩn đoán.

### 18.17. Mọi retry đều là ERROR

**Lỗi:** đẩy tỉ lệ lỗi sản phẩm giả và làm đầy storage. **Sửa:** phân loại retryable vs terminal, giữ attempt/budget và metrics; chỉ nâng mức khi thực sự vượt policy hoặc có mất dữ liệu.

### 18.18. Tin màn hình “success” hơn server ledger

**Lỗi:** UI reducer có thể chuyển state trước canonical ACK. **Sửa:** điều tra client outbox, response và server operation ledger; viết integration test cho ACK contract.

### 18.19. Không có process/session generation

**Lỗi:** khó phân biệt hai app lifetimes hoặc callback đến sau logout. **Sửa:** ghi opaque process start/session-generation identifiers tối thiểu khi cần, không ghi auth token.

### 18.20. Chỉ sửa log wording, không sửa hành vi

**Lỗi:** thay `"Sync success"` thành `"Sync pending"` có thể khiến dashboard đúng hơn nhưng bug vẫn làm mất outbox. **Sửa:** dùng logs phát hiện root cause, fix logic/transaction, thêm regression tests và chỉ khi đó cập nhật log contract.

## 19. Ma trận 64 ca kiểm thử log và chẩn đoán

### 19.1. Phạm vi ma trận

Mỗi case cần có **input synthetic, điểm đo kỳ vọng và bằng chứng độc lập**. Không test hành vi sản phẩm chỉ bằng cách assert một dòng log xuất hiện; kết hợp state/API/DB/OS khi cần. Tên `LOG-01` đến `LOG-64` là định danh bài kiểm thử để QA/CI truy vết, không phải các event names production.

| ID | Tình huống | Kết quả/log contract cần kiểm | Tầng |
| --- | --- | --- | --- |
| LOG-01 | App mở trong debug build. | Có app build/process identity khi logging được bật. | Android/iOS |
| LOG-02 | Bản ghi có timestamp. | Format/nguồn thời gian được hiểu rõ, UTC khi export. | Schema |
| LOG-03 | Event lưu operation stage. | `outbox.operation.persisted` chỉ sau local commit. | Domain/DB |
| LOG-04 | DAO insert fail, transaction rollback. | Không có `persisted SUCCESS`; có safe error code. | DB integration |
| LOG-05 | Log level DEBUG tắt ở release. | Không leak event debug ngoài policy. | Release |
| LOG-06 | WARN cho retry hợp lệ. | Retryable failure không tự bị coi như terminal crash. | Logging |
| LOG-07 | Error code từ enum whitelist. | Không dùng localized exception message/raw payload. | Schema |
| LOG-08 | Thêm field mới. | `schema_version` và parser/dashboard tương thích. | Contract |
| LOG-09 | App ghi một JSON event. | Parse hợp lệ, field names/types đúng. | Android |
| LOG-10 | Android Logcat lọc SyncFlow tag. | Hiện đúng events thuộc tag và level được chọn. | Android |
| LOG-11 | Logcat lọc PID cũ sau restart. | Test nhận biết PID đổi, không kết luận worker không chạy. | Android |
| LOG-12 | Logcat `*:S` đang chặn system tags. | Khi mở rộng filter, có thể thấy OS messages liên quan. | Android |
| LOG-13 | Thu buffer sau lỗi. | Dữ liệu hiện có được giữ trước khi clear, có redaction. | Operations |
| LOG-14 | Đọc `threadtime`. | Nhận đúng timestamp/PID/TID/priority/tag/message. | Android |
| LOG-15 | Worker enqueue nhưng chưa chạy. | Có `work.enqueued`, không có claim `work.started`. | Android WorkManager |
| LOG-16 | Worker start khi network available. | Attempt và operation scope đúng. | Android WorkManager |
| LOG-17 | WorkManager trả RETRY. | Safe reason và retry policy; không báo server applied. | Android WorkManager |
| LOG-18 | WorkManager bị cancel. | Cancellation không được ghi thành HTTP 503. | Android |
| LOG-19 | Force-stop khác process death. | Reproduction steps phân biệt OS behavior; không giả finally chạy. | Android lifecycle |
| LOG-20 | Main thread block. | ANR/thread trace/profile được dùng, không chỉ nhìn last log. | Android diagnostics |
| LOG-21 | Room transaction rollback. | Event attempted vs persisted thể hiện đúng trạng thái. | Android DB |
| LOG-22 | Outbox còn sau app restart. | Có recovery observation; không log nhầm operation mới. | Android persistence |
| LOG-23 | Android HTTP interceptor trả 200. | Log route template, status, duration, không body. | Android network |
| LOG-24 | HTTP interceptor nhận IOException. | Status null, safe error code; rethrow lỗi. | Android network |
| LOG-25 | Interceptor enabled trên release. | Không ghi Authorization/cookie/query secret. | Security |
| LOG-26 | Xcode console có debug print. | Biết khác Logger/Unified Logging persistence. | iOS |
| LOG-27 | os.Logger category SyncFlow. | Subsystem/category ổn định, không theo operation ID. | iOS |
| LOG-28 | Swift Logger public interpolation. | Chỉ enum/numeric approved fields là public. | iOS/privacy |
| LOG-29 | Swift private interpolation. | Không phụ thuộc raw private value trong logs/tests. | iOS/privacy |
| LOG-30 | Swift scene chuyển background. | Ghi phase transition, không claim BGTask executed. | iOS lifecycle |
| LOG-31 | BGTask request được accept. | Event request accepted, không “sync completed”. | iOS background |
| LOG-32 | BGTask expiration/termination. | Khi thiếu final event, dùng OS/persistence diagnostics. | iOS background |
| LOG-33 | Background URLSession transfer. | Phân biệt delegate completion, app UI ACK và server outcome. | iOS network |
| LOG-34 | Swift Task bị cancel. | Không ghi terminal/network success; cancellation phân loại đúng. | iOS concurrency |
| LOG-35 | iOS process bị kill không kịp flush. | Không suy missing log = no operation; kiểm outbox. | iOS lifecycle |
| LOG-36 | LLDB breakpoint làm race biến mất. | Có no-debug reproduction/trace, không coi là fixed. | Diagnostics |
| LOG-37 | Correlation ID qua UI → DB → worker. | Một correlation xuyên các boundaries. | Cross-layer |
| LOG-38 | HTTP retry lần 2. | Operation ID giữ nguyên, request ID có thể khác. | Offline/idempotency |
| LOG-39 | Log mất correlation khi restart. | Outbox persist context, worker khôi phục ID. | Offline |
| LOG-40 | Callback đến sau logout A/login B. | Generation/ownership log cho thấy ignore/isolate A response. | Security/concurrency |
| LOG-41 | Hai coroutines chung thread. | Không nhóm sai events chỉ theo TID. | Android concurrency |
| LOG-42 | Swift actor có interleaving giữa awaits. | State/version guard events giúp nhận race. | iOS concurrency |
| LOG-43 | GET rev7 tới sau ACK rev8. | Có `SKIPPED_STALE`, local revision không giảm. | Data consistency |
| LOG-44 | Network đang OFFLINE. | Event `NETWORK_OFFLINE`, không giả server 503. | Network |
| LOG-45 | DNS/TLS failure. | Lỗi transport đúng category, không tắt TLS verify. | Network/security |
| LOG-46 | HTTP 401. | AUTH_REQUIRED khác retry 503, không log token. | API/auth |
| LOG-47 | HTTP 403. | FORBIDDEN/tenant boundary, không coi là timeout. | API/security |
| LOG-48 | HTTP 409. | Conflict với expected/canonical revision theo API contract. | API/data |
| LOG-49 | HTTP 429. | Bounded retry/backoff, safe rate-limit category. | API |
| LOG-50 | HTTP 503. | Retryable error với attempt và duration, không spam vô hạn. | API |
| LOG-51 | JSON response malformed. | `JSON_DECODING_INVALID`, không default success. | API |
| LOG-52 | Request timeout **sau server COMMIT**. | Client unknown result, backend ledger APPLIED cùng op ID. | End-to-end |
| LOG-53 | Retry cùng op ID sau timeout. | Backend ALREADY_APPLIED, không duplicate revision/event. | End-to-end |
| LOG-54 | Server ACK rồi local ACK write fail. | Server rev8, outbox còn pending; reconciliation rõ. | DB/API |
| LOG-55 | UI hiển thị success trước ACK. | Event order chẩn đoán state reducer bug. | UI |
| LOG-56 | Timezone máy khác server. | Correlation/causal ID chính xác, không trừ timestamps sai. | Diagnostics |
| LOG-57 | Monotonic duration vs wall-clock jump. | durationMs không âm/không lệ thuộc chỉnh giờ. | Timing |
| LOG-58 | Event hot loop/recomposition. | Rate limit/sampling tránh log flood. | Performance |
| LOG-59 | Metric gắn operation ID làm label. | Review từ chối cardinality cao. | Telemetry |
| LOG-60 | Log raw token/PII/URL query secret. | Privacy gate/test phát hiện, không xuất artifact. | Security |
| LOG-61 | Crash trước dòng “finished”. | OS crash/hang report được dùng, không kết luận từ last log. | Crash diagnostics |
| LOG-62 | CI test chạy song song hai accounts/runs. | Correlation namespace riêng; không trộn logs/fixtures. | CI |
| LOG-63 | Artifact screenshot/console lưu dài hạn. | Redaction, access control và retention được kiểm. | Privacy |
| LOG-64 | Build Android/iOS release-like. | Hợp đồng log hữu ích, không leak, không quá nhiều overhead. | Release |

### 19.2. Ma trận đủ tin cậy cần loại bằng chứng nào?

| Assertion | Log có đủ không? | Bằng chứng khác |
| --- | --- | --- |
| “Button đã nhận tap” | Có thể dùng event tại UI boundary. | UI component/automation test |
| “Outbox insert được commit atomically” | **Không đủ** chỉ event success. | DAO transaction/DB state test |
| “Server đã áp dụng operation một lần” | Client log không đủ. | Backend ledger/idempotency contract |
| “WorkManager chắc chắn sẽ chạy” | Không. | WorkInfo/OS testing và constraints |
| “iOS BGTask chạy trước một giờ tuyệt đối” | Không; OS quyết định. | Device behavior/OS scheduling observations |
| “Không lộ token” | Review log wrapper chưa đủ nếu SDK log khác. | Privacy instrumentation/CI artifact scan |
| “App crash ở onStop” | Không đủ vì log cuối có thể thiếu. | OS crash/ANR/hang diagnostics |
| “Không có race” | Log gần đúng có thể hỗ trợ. | Deterministic concurrency test và version invariants |

### 19.3. Kiểm event contract mà không hardcode free text

Thay vì:

~~~text
assert(logLine == "Woohoo, sync succeeded :)")
~~~

kiểm:

~~~text
assert event == "sync.outbox.ack_persisted"
assert schema_version == 1
assert outcome == SUCCESS
assert correlation_id matches known test fixture
assert operation_id == same persistent operation ID
assert NO raw Authorization/note/PII fields
~~~

Trong unit tests, inject `DiagnosticSink` fake/spy và kiểm typed `SyncLogRecord`; không cần đọc Logcat thật cho mọi test. Có một vài integration/smoke tests kiểm platform sinks map fields/levels đúng và privacy policy; OS log buffer có thể không retained hoàn toàn, nên không ép mọi test phụ thuộc timestamp/format cụ thể của Logcat/Console.

### 19.4. Chạy đảo thứ tự và fault injection

Để tìm phụ thuộc ngầm:

1. Chạy một case đơn lẻ hai lần với synthetic IDs/clock nhất quán trong mỗi fixture.
2. Đảo thứ tự tests: local failure trước network success, và ngược lại.
3. Chạy song song hai workers, mỗi worker có namespace/operation IDs riêng.
4. Kill process/runner sau local commit; kiểm outbox recovery và log gaps.
5. Cố ý làm mất HTTP ACK sau backend COMMIT; đối soát client/backend events.
6. Tắt DEBUG logging để xác minh sản phẩm vẫn đúng (log không phải dependency của correctness).

Nếu khi tắt logging thì state machine sai, code có thể đang phụ thuộc thời gian/side effect của logger và cần sửa.

## 20. Tình huống nghiệm thu: backend đã COMMIT nhưng UI vẫn pending

### 20.1. Yêu cầu chẩn đoán

Quay lại **FieldInspection Mobile**. Test có account synthetic `INSPECTOR-A` và một operation duy nhất `OP-SUBMIT-204-1`; user tap Submit khi offline, rồi mạng trở lại. Backend áp dụng operation một lần, nhưng **HTTP response đầu mất**. UI vẫn pending; retry lần hai phải dùng **chính operation ID đó**, nhận AlreadyApplied(revision 8), ghi ACK local và chuyển UI sang SUBMITTED.

Yêu cầu bài: dùng logs để giải thích vì sao **“request đầu bị timeout” và “server đã COMMIT” không mâu thuẫn**, đồng thời xác định những bằng chứng không thể có chỉ từ console.

### 20.2. Dữ liệu và giả định cố định

| Trường | Giá trị case study | Ghi chú |
| --- | --- | --- |
| Run/correlation | `run-diag-042`, `corr-diag-042-204` | Synthetic, một scenario |
| User/tenant | `INSPECTOR-A`/`TENANT-NORTH` | Không dùng account thật |
| Biên bản | `INSP-204`, DRAFT rev7 | Canonical trước thao tác |
| Operation | `OP-SUBMIT-204-1` | Bền qua retries |
| Request 1 | `req-042-001` | Server COMMIT rev8 rồi ACK bị mất |
| Request 2 | `req-042-002` | Server trả ALREADY_APPLIED rev8 |
| Clock | `2026-12-10T09:00:00Z` | Fake/test UTC time |
| Trạng thái UI đầu | DRAFT | Chưa bấm Submit |
| Trạng thái sau local stage | PENDING_SYNC | Chưa có server ACK |
| Trạng thái sau retry ACK | SUBMITTED rev8 | Có canonical result |

Đây là **dữ liệu test được xây cho một nhánh**, không gộp với một kịch bản độc lập có server conflict từ đầu. Với backend chia sẻ, các server-side IDs phải theo namespace và được trả về từ fixture API.

### 20.3. Log đã thu (đã làm sạch, tất cả synthetic)

~~~text
2026-12-10T09:00:10.000Z INFO UI
 event=inspection.submit.requested corr=corr-diag-042-204
 account_scope=TEST_NORTH state=DRAFT revision=7

2026-12-10T09:00:10.016Z INFO LocalStore
 event=outbox.operation.persisted corr=corr-diag-042-204
 op=OP-SUBMIT-204-1 outcome=SUCCESS state=PENDING_SYNC

2026-12-10T09:00:10.023Z INFO Scheduler
 event=sync.work.enqueued corr=corr-diag-042-204
 op=OP-SUBMIT-204-1 constraints=NETWORK_REQUIRED

2026-12-10T09:00:10.030Z WARN SyncFlow
 event=sync.work.deferred corr=corr-diag-042-204
 reason=NETWORK_OFFLINE

2026-12-10T09:01:05.000Z INFO SyncFlow
 event=sync.work.started corr=corr-diag-042-204
 op=OP-SUBMIT-204-1 attempt=1

2026-12-10T09:01:05.120Z INFO HttpAdapter
 event=sync.http.request_dispatched corr=corr-diag-042-204
 op=OP-SUBMIT-204-1 req=req-042-001

2026-12-10T09:01:05.800Z INFO TestBackend
 event=submission.operation.applied corr=corr-diag-042-204
 op=OP-SUBMIT-204-1 req=req-042-001 revision=8

2026-12-10T09:01:07.120Z WARN HttpAdapter
 event=sync.http.response_received corr=corr-diag-042-204
 op=OP-SUBMIT-204-1 req=req-042-001
 error=NETWORK_TIMEOUT outcome=UNKNOWN_REMOTE_RESULT

2026-12-10T09:01:07.135Z WARN SyncFlow
 event=sync.work.finished corr=corr-diag-042-204
 op=OP-SUBMIT-204-1 outcome=RETRYABLE_FAILURE

2026-12-10T09:01:40.000Z INFO SyncFlow
 event=sync.work.started corr=corr-diag-042-204
 op=OP-SUBMIT-204-1 attempt=2

2026-12-10T09:01:40.050Z INFO HttpAdapter
 event=sync.http.request_dispatched corr=corr-diag-042-204
 op=OP-SUBMIT-204-1 req=req-042-002

2026-12-10T09:01:40.280Z INFO TestBackend
 event=submission.operation.duplicate_recognized
 op=OP-SUBMIT-204-1 req=req-042-002 revision=8

2026-12-10T09:01:40.400Z INFO HttpAdapter
 event=sync.http.response_received corr=corr-diag-042-204
 req=req-042-002 outcome=ALREADY_APPLIED revision=8

2026-12-10T09:01:40.420Z INFO LocalStore
 event=sync.outbox.ack_persisted corr=corr-diag-042-204
 op=OP-SUBMIT-204-1 revision=8 outcome=SUCCESS

2026-12-10T09:01:40.450Z INFO UI
 event=inspection.ui.state_rendered corr=corr-diag-042-204
 state=SUBMITTED revision=8
~~~

**Lưu ý:** Timestamps là dữ liệu kịch bản đã quy UTC, không phải bằng chứng tự động về đồng bộ đồng hồ thật; log backend/client được sắp xếp minh họa theo sự kiện. Trong hệ thống thực, cần xác nhận mốc thời gian và causal ID trước khi dựng chính xác một timeline.

### 20.4. Điều rút ra từ chuỗi log

1. Local stage có log **sau transaction** và có thể kiểm outbox row bằng DAO test; status PENDING_SYNC là hợp lý khi offline.
2. `sync.work.enqueued` không cho biết Worker đã chạy; `sync.work.started` lúc 09:01:05 mới là mốc code worker thực sự bắt đầu.
3. Request đầu `req-042-001` **đã đến backend và được áp dụng** theo server event ledger.
4. Client nhận **timeout/unknown result** vì response không tới, không được coi server thất bại hay đổi operation ID.
5. Attempt thứ hai dùng **cùng** `OP-SUBMIT-204-1` nhưng request ID mới; backend nhận ra duplicate và không tăng revision lên 9.
6. Chỉ sau `sync.outbox.ack_persisted` mới có mốc UI `SUBMITTED`; đó là thứ tự đúng theo contract.

Nếu đang điều tra production bug, một dòng backend `submission.operation.applied` còn phải được kiểm bằng **durable ledger/database state**; cũng có thể backend ghi log trước commit rồi rollback nếu instrumentation đặt sai. Log hữu ích nhưng **không thay assertion DB/transaction**.

### 20.5. Sequence với hai request IDs

~~~mermaid
sequenceDiagram
    participant APP as Mobile App
    participant DB as Local Outbox
    participant HTTP as Transport
    participant S as Test Backend
    APP->>DB: Persist op=Y and corr=X
    DB-->>APP: PENDING_SYNC
    APP->>HTTP: Request A, op Y
    HTTP->>S: Request A, op Y
    S->>S: Commit rev8 for Y
    S--xHTTP: Lost ACK
    HTTP-->>APP: Timeout; remote outcome unknown
    APP->>DB: Keep Y pending
    APP->>HTTP: Request B, SAME op Y
    HTTP->>S: Request B, op Y
    S-->>HTTP: AlreadyApplied rev8
    HTTP-->>APP: Canonical ACK rev8
    APP->>DB: Persist ACK and remove pending Y
    APP->>APP: UI SUBMITTED rev8
~~~

### 20.6. Biến thể lỗi để người học chẩn đoán

| Biến thể | Log quan sát | Giả thuyết ưu tiên và test cần có |
| --- | --- | --- |
| **A** | Có submit.requested, không có outbox.persisted | Local validation/transaction fail; kiểm DB state, không vội đổ network |
| **B** | Có outbox.persisted/enqueued, không có work.started | Kiểm filter/process/WorkInfo/OS scheduling, không mặc định worker đã mất |
| **C** | HTTP 403, client vẫn retry mỗi giây | Auth/forbidden handling sai; cần dừng blind retry |
| **D** | Backend APPLIED, client không có ACK local, operation còn pending | Timeout/lost ACK hoặc local ACK write failure; giữ ID để reconcile |
| **E** | UI SUBMITTED ngay khi request dispatched | State reducer optimistic success sai contract; cần UI/domain regression |
| **F** | Attempt 2 dùng operation ID mới | Idempotency/client outbox bug; có thể tạo side effect trùng |
| **G** | Account B sau logout thấy kết quả A | Session/tenant generation race và data leak, điều tra ngay |
| **H** | App crash trước worker.finished | Thu crash report/DB/work state; không kết luận dựa vào last log |

### 20.7. Mười sáu tiêu chí nghiệm thu

| ID | Tiêu chí | Bằng chứng PASS |
| --- | --- | --- |
| DIA-01 | Dùng dữ liệu synthetic và run/correlation rõ. | Test fixture không chứa PII/secret. |
| DIA-02 | UI action có event chính xác. | `inspection.submit.requested` gắn corr X. |
| DIA-03 | Local persist event chỉ sau commit. | Outbox 1, event `persisted SUCCESS`. |
| DIA-04 | Offline không bị log thành HTTP 503. | `NETWORK_OFFLINE`/deferred hợp đồng. |
| DIA-05 | Enqueue và worker start phân biệt. | Có hai event/timestamps/phase riêng. |
| DIA-06 | Worker attempt count rõ. | Attempt 1 và 2 đúng theo scheduler policy. |
| DIA-07 | Request IDs theo từng attempt. | req-A khác req-B; operation ID không đổi. |
| DIA-08 | Client timeout không kết luận server rollback. | `UNKNOWN_REMOTE_RESULT` được phân loại. |
| DIA-09 | Backend ledger có APPLIED rev8. | Durable state/operation ledger xác minh. |
| DIA-10 | Retry same operation ID. | Request 2 dùng Y, backend nhận ALREADY_APPLIED. |
| DIA-11 | Backend không tạo side effect thứ hai. | Revision vẫn 8, operation ledger một lần APPLIED. |
| DIA-12 | Local ACK commit sau canonical result. | Outbox 0, local revision8. |
| DIA-13 | UI render thành công đúng thời điểm. | Event SUBMITTED sau local ACK, không trước. |
| DIA-14 | Log fields có schema/error codes chuẩn. | Parse được, level/duration hợp policy. |
| DIA-15 | Thu và chia sẻ logs an toàn. | Không có tokens/notes/PII, retention/phân quyền rõ. |
| DIA-16 | Test tái hiện và cleanup độc lập. | CI rerun/parallel không va fixtures; no leaked work. |

### 20.8. “Nếu thiếu một dòng” thì làm gì?

Giả sử log `sync.work.started` biến mất nhưng backend vẫn APPLIED. **Không** tự động tuyên bố Worker không chạy; có thể event bị sampling/filter/process restart hoặc network request phát từ một đường khác (foreground sync). Hãy:

1. Kiểm đúng process/tag và log level.
2. Kiểm WorkInfo/trigger path.
3. Đối chiếu HTTP request ID/operation ID với backend.
4. Kiểm code paths có thể gửi request không qua WorkManager.
5. Thêm instrumentation ở boundary thực sự khi đã xác nhận lỗ hổng quan sát.

Nếu lỗi thực là **có hai code paths cùng gửi một operation**, hãy sửa serialization/idempotency, không chỉ thêm một log vào đường được mong đợi.

### 20.9. Mẫu kết luận kỹ thuật được chấp nhận

> Với operation synthetic OP-SUBMIT-204-1, local outbox đã stage thành công khi offline. Backend ghi nhận và COMMIT operation tại request đầu, nhưng client bị timeout nên không nhận ACK. Client giữ operation ID ổn định, retry và nhận AlreadyApplied revision 8, sau đó ACK local rồi render SUBMITTED. Không phát hiện side effect trùng trong backend ledger của test. Để xác nhận điều này trên bản production, cần kiểm durable ledger, app/OS diagnostics và thu logs đã giảm dữ liệu theo đúng quyền.

Đây là một **kết luận có phạm vi**, chỉ nói điều được bằng chứng của case hỗ trợ. Không suy rộng rằng mọi backend/network lỗi đều được xử lý đúng khi chỉ thử một kịch bản.

## 21. Bài tập thực hành độc lập: phiếu kiểm kê chờ đồng bộ

### 21.1. Đề bài

Thiết kế runbook và log contract để chẩn đoán lỗi trong ứng dụng **StockCount Mobile** (Android/iOS). Một nhân viên kiểm kê nhấn **Xác nhận phiếu** khi offline, thấy “Đang chờ đồng bộ”. Khi trở lại online, màn hình vẫn pending quá lâu; các nguồn log của app và backend dường như không khớp.

Đây là **bài tập độc lập** với FieldInspection ở mục 20. Không dùng chung account, IDs, revision hoặc các request IDs của case study.

### 21.2. Dữ kiện của bài tập

| Thành phần | Giá trị | Lưu ý |
| --- | --- | --- |
| Run ID | `run-stock-905` | Synthetic. |
| Correlation ID | `corr-stock-905-330` | Một workflow. |
| Account | `COUNTER-C`, tenant `DEPOT-EAST` | Có quyền với phiếu mục tiêu. |
| Account khác | `COUNTER-D`, tenant `DEPOT-WEST` | Không được thấy dữ liệu C. |
| Phiếu | `CNT-330`, `OPEN`, revision **4** | Canonical ban đầu. |
| Phiếu khóa | `CNT-331`, `LOCKED`, revision **2** | Không được xác nhận. |
| Operation ID | `OP-CONFIRM-330-1` | Stable qua retry. |
| Request 1 | `req-stock-001` | Timeout **sau khi server COMMIT**. |
| Request 2 | `req-stock-002` | ALREADY_APPLIED rev5. |
| Fake UTC clock | `2026-12-12T14:00:00Z` | Dùng cho unit/test replay. |
| Network ban đầu | OFFLINE | Local outbox stage trước. |
| Kết quả canonical | `CONFIRMED`, revision **5** | Server áp dụng một lần. |
| CI | Android worker 1 và iOS worker 2 | Namespaces/fixtures riêng. |

Một biến thể **riêng** của bài tập: sau khi user C logout, user D login, một callback HTTP của C đến muộn. Phải bảo đảm UI/storage của D không nhận kết quả C. Không gộp biến thể này với happy path rồi ngầm thay đổi kết quả server.

### 21.3. Log có chỗ thiếu cần phân tích

~~~text
14:00:10.000Z INFO UI
 event=stock.confirm.requested corr=corr-stock-905-330
 record=CNT-330 state=OPEN revision=4

14:00:10.015Z INFO LocalStore
 event=outbox.operation.persisted op=OP-CONFIRM-330-1
 corr=corr-stock-905-330 outcome=SUCCESS

14:00:10.025Z INFO Scheduler
 event=sync.work.enqueued op=OP-CONFIRM-330-1
 corr=corr-stock-905-330

14:01:05.120Z INFO HttpAdapter
 event=sync.http.request_dispatched req=req-stock-001
 op=OP-CONFIRM-330-1

14:01:05.800Z INFO Backend
 event=stock.operation.applied req=req-stock-001
 op=OP-CONFIRM-330-1 canonical_revision=5

14:01:07.120Z WARN HttpAdapter
 event=sync.http.response_received req=req-stock-001
 error=NETWORK_TIMEOUT

14:01:40.050Z INFO HttpAdapter
 event=sync.http.request_dispatched req=req-stock-002
 op=OP-CONFIRM-330-1

14:01:40.280Z INFO Backend
 event=stock.operation.duplicate_recognized req=req-stock-002
 op=OP-CONFIRM-330-1 canonical_revision=5

14:01:40.400Z INFO HttpAdapter
 event=sync.http.response_received req=req-stock-002
 outcome=ALREADY_APPLIED revision=5

14:01:40.450Z WARN UI
 event=stock.ui.state_rendered state=PENDING_SYNC revision=4
~~~

**Chỗ thiếu:** không có event `sync.outbox.ack_persisted`; cũng không thấy `sync.work.started`. Nhiệm vụ của người học là phân biệt **thiếu instrumentation** với **không thực thi** và tìm bằng chứng để xác định vì sao UI vẫn pending.

### 21.4. Yêu cầu thực hành

1. Ghi **expected vs observed** tại ba mốc: offline stage, backend COMMIT rev5 và UI vẫn pending.
2. Đánh dấu trên timeline **những bước đã được chứng minh** bởi logs và những bước chỉ là giả thuyết.
3. Nêu ít nhất ba giải thích khác nhau cho việc **không thấy `sync.work.started`**.
4. Thiết kế cách đối soát **WorkInfo/BGTask/URLSession**, local outbox row và backend ledger để giảm mơ hồ.
5. Chỉ ra vì sao `req-stock-001` timeout không chứng minh backend rollback.
6. Giải thích vì sao request 2 phải có **operation ID giống request 1**.
7. Đặt giả thuyết về **ACK persistence lỗi**, UI reducer stale và log bị filter/drop; nêu cách kiểm từng giả thuyết.
8. Viết schema structured log ít nhất gồm event, version, platform, timestamp, correlation, operation, request/attempt, outcome và safe error code.
9. Quy định độ nhạy cảm của từng trường; không log account token, số điện thoại, địa chỉ kho, raw notes hoặc receipt.
10. Viết Kotlin `DiagnosticSink` giả (in-memory recorder) để test sự kiện stage success chỉ sau transaction.
11. Viết Swift `Logger` category `SyncFlow` với interpolation `.public/.private` phù hợp.
12. Tạo một lệnh Logcat minh họa lọc tag `SyncFlow` với `threadtime`; giải thích vì sao filter quá hẹp có thể giấu OS logs.
13. Mô tả cách tìm logs trên iOS khi Xcode console không có sự kiện trước lúc attach.
14. Thiết kế HTTP adapter instrumentation chỉ log route template/status/duration, không log URL raw/body.
15. Dùng monotonic clock cho duration và UTC timestamp cho timeline; giải thích clock skew.
16. Thiết kế test account switch: callback của C sau login D phải được ignore/isolate, không làm UI D thấy CNT-330.
17. Viết fault-injection test cho local ACK transaction fail sau server success.
18. Xây tối thiểu **20 test cases** bao gồm log level policy, correlation qua process restart, 401/403/409/503, lost ACK, async cancellation, redaction, sampling và cleanup.
19. Tạo mẫu bug report có **hypothesis, falsification test, evidence, build/OS, fixture và cleanup status**.
20. Soạn một ADR ngắn: vì sao business correctness phải dựa trên **DB/operation ledger** thay vì dựa vào console log; khi nào nên thêm distributed trace và metrics.
21. Viết checklist release cho Android Logcat/WorkManager và iOS Logger/BGTaskScheduler, kiểm build variants.
22. Chạy thử kịch bản log bị sampling/filter mất một event; nêu điều **không được kết luận** từ sự vắng mặt đó.

### 21.5. Gợi ý tự đối chiếu

**Tại 14:00:10:** local outbox đã được log là persisted, nhưng muốn chứng minh durable state cần query DB/test process restart. **Tại 14:01:05:** backend event APPLIED cho thấy server đã xử lý operation (vẫn cần ledger commit verification trong integration). **Tại 14:01:07:** client timeout nên chưa có canonical ACK; chưa được tự xóa outbox.

**Tại 14:01:40:** request thứ hai dùng cùng operation ID, server nhận duplicate hợp lệ và trả revision 5. Nhưng UI vẫn pending revision 4: kiểm **adapter mapping, callback delivery, local ACK transaction và UI state reducer**, không kết luận chỉ vì thiếu event ACK. Đối soát local DB: nếu outbox còn pending → có thể ACK persist fail/callback chưa chạy; nếu outbox đã cleared và local rev5 nhưng UI rev4 → khả năng lỗi UI cache/state subscription.

**Không thấy `sync.work.started`:** có thể logger bị filter/sampling, request phát qua foreground sync khác hoặc Worker start event thiếu; WorkInfo, call paths và OS logs có thể giúp. Không được kết luận chắc chắn Worker không chạy khi đã có request từ app.

**Account switch:** event response của C không được ghi vào B-owned storage/UI; session generation và tenant scope giúp phát hiện. **Privacy:** chỉ dùng synthetic IDs và safe fields, không log raw tokens hay account details. **Kết quả cuối:** sau một ACK hợp lệ, local rev5/outbox0 và UI CONFIRMED mới là success theo contract.

### 21.6. Câu hỏi tự kiểm tra

1. Logcat và Xcode debug console khác Apple Unified Logging ở điểm nào?
2. Vì sao một dòng log không đủ chứng minh backend COMMIT?
3. Vì sao không có dòng log không đồng nghĩa code không chạy?
4. PID/TID và correlation ID khác nhau như thế nào?
5. Coroutine có thể chuyển thread mà operation ID không đổi không?
6. Khi Android Worker enqueued, có chắc nó sẽ chạy ngay không?
7. Khi iOS BGTask request accepted, có chắc task thực thi vào một giờ cụ thể không?
8. `print` có nên là chiến lược log chính của một app production không?
9. `Logger` có subsystem và category để làm gì?
10. `.private` có cho phép log password/token không?
11. Tại sao route template an toàn hơn raw URL khi log HTTP?
12. HTTP timeout có đủ kết luận server không nhận request không?
13. Vì sao retry cần dùng same operation ID nhưng có thể dùng request ID mới?
14. Vì sao HTTP 401/403 không nên retry giống 503?
15. Cần trường nào để phân biệt revision conflict với network error?
16. Khi local DB ACK fail, logs và DB state có thể khác nhau thế nào?
17. Tại sao không dùng wall-clock để đo duration?
18. Correlation ID có giúp sửa clock skew giữa app/server không?
19. Một crash có thể làm mất event FINISHED trước khi flush không?
20. Khi nào cần OS crash/ANR/hang reports thay vì log?
21. Vì sao full `data class.toString()` có thể lộ PII?
22. Tại sao log level/sampling nên khác giữa debug và release?
23. Những trường nào không nên dùng làm metrics labels?
24. Quy trình thế nào để bug report tái hiện được mà không lộ dữ liệu?

## 22. Checklist áp dụng và tài liệu tra cứu

### 22.1. Trước khi đọc log

- [ ] Đã xác định platform, OS/API level, app build, device/simulator và đúng phiên chạy.
- [ ] Dữ liệu tái hiện được tạo từ fixture synthetic, không dùng account/PII production.
- [ ] Có mốc thời gian và biết công cụ hiển thị **UTC hay local timezone**.
- [ ] Có symptom rõ: expected vs observed, mức độ ảnh hưởng và reproduction steps.
- [ ] Đã biết chọn nguồn nào: Logcat, Xcode console, Unified Logging, server ledger, local DB, crash/ANR/hang report.
- [ ] Không xóa log buffer trước khi lưu bằng chứng cần thiết.
- [ ] Hiểu rằng thiếu log có thể do filter/level/sampling/buffer/process life cycle.

### 22.2. Android Studio và adb Logcat

- [ ] Android Studio đang xem **đúng thiết bị, package và process**.
- [ ] Khi cần format phân tích, dùng `adb logcat -v threadtime` hoặc lựa chọn tương đương được hỗ trợ.
- [ ] Biết đọc timestamp/PID/TID/priority/tag/message.
- [ ] Logcat filter tag/priority có phạm vi đúng; mở rộng system tags nếu tìm OS/WorkManager issue.
- [ ] Không dùng PID cũ sau process restart hoặc giả worker bắt buộc cùng process.
- [ ] Có log điểm **outbox persisted**, **work enqueued**, **worker started**, **HTTP result**, **ACK persisted** khi app thực sự đi qua chúng.
- [ ] Sự kiện DB “persisted success” chỉ được emit sau transaction commit.
- [ ] Chẩn đoán ANR/crash bằng OS traces/reports, không chỉ đọc log cuối.
- [ ] Không bật BODY HTTP logging cho data thật hoặc release.
- [ ] Kiểm Release/Debug khác nhau về level và quyền thu thập.

### 22.3. Kotlin log wrapper

- [ ] Có schema version và enum event name ổn định, không hardcode text tự do ở nhiều tầng.
- [ ] Event fields là **allowlist**; không serialize raw object/JSON body.
- [ ] Correlation/operation IDs được cấp từ context đúng, không chứa PII.
- [ ] Phân biệt request ID và operation ID; retry không đổi operation ID.
- [ ] Mã lỗi phân loại 401/403/409/429/503/timeout/cancellation.
- [ ] Coroutine context không bị mất khi đổi dispatcher; concurrency test bao phủ.
- [ ] Duration đo bằng `SystemClock.elapsedRealtime()` hoặc monotonic source tương đương.
- [ ] Không ghi ERROR cho mỗi retry hợp lệ; có bounded rate limits.
- [ ] Có fake/spy `DiagnosticSink` để unit test typed events, không bắt mọi test đọc Logcat thật.
- [ ] Không có test behavior phụ thuộc log event đã được in/flush.

### 22.4. Xcode console và Unified Logging trên iOS

- [ ] Xcode scheme/device/process đúng, debug console được hiểu là **một cửa sổ quan sát**, không phải full history.
- [ ] `os.Logger` có subsystem/category ổn định và mức độ phù hợp.
- [ ] Log interpolation `.public` chỉ cho các field an toàn (controlled enums/numeric values).
- [ ] `.private` không bị hiểu sai thành “được phép ghi mọi secret”.
- [ ] Khi cần events ngoài phiên attach, dùng công cụ diagnostics/Console được hỗ trợ và có quyền.
- [ ] Scene/background request events **không** bị gắn nhãn “đã sync xong” khi OS mới nhận scheduling request.
- [ ] Swift Task cancellation, actor hops và callback đến muộn có cách phân loại rõ.
- [ ] Duration dùng monotonic source, UTC dùng cho exported timestamp.
- [ ] SwiftData/Core Data persistence được kiểm bằng store state khi debug data loss, không dựa console.
- [ ] Với crash/hang/termination, thu OS diagnostics/symbolication phù hợp.

### 22.5. Network, offline-first và nhiều tài khoản

- [ ] UI tap → local transaction → outbox → scheduler → HTTP → backend → local ACK → UI render có **boundary events rõ**.
- [ ] Enqueued và started là hai trạng thái khác nhau.
- [ ] HTTP dispatched/response received không được coi đồng nghĩa server COMMIT.
- [ ] Timeout sau server COMMIT được xử lý với outcome **unknown**, operation ID bền để retry.
- [ ] Backend ledger/server state xác minh idempotency, không dựa chỉ client logs.
- [ ] Local ACK commit phải thành công trước khi UI hiện canonical success theo contract.
- [ ] Revision từ response cũ không được overwrite state mới; log SKIPPED_STALE khi phù hợp.
- [ ] Logout A/login B có session generation; late A callback không ghi sang scope B.
- [ ] 401/403 dừng blind retry, 409 xử lý conflict, 429/503 backoff theo contract.
- [ ] Khi không có log `work.started`, đối soát WorkInfo/BGTask/process/filter/alternative execution path.

### 22.6. Privacy, hiệu năng và CI

- [ ] Không log credentials, OTP, tokens, JWT/JWS, cookies, raw URL query, PII, GPS hay file/notes.
- [ ] Không dùng `toString()` của domain model nhạy cảm trong logs.
- [ ] Debug logs chứa synthetic fixtures; mọi CI log/screenshot cần redaction review.
- [ ] Third-party HTTP/crash/analytics SDK logging configuration đã audit.
- [ ] Log records có sampling/retention/rate limits; không tạo quá nhiều disk/battery overhead.
- [ ] Metrics labels tránh user/operation IDs cardinality cao.
- [ ] Access control cho debug artifacts phù hợp; không upload full Logcat/system dumps công khai.
- [ ] Test chạy đảo thứ tự và song song với namespace khác nhau, không trộn event contexts.
- [ ] Một test bị fail hoặc process kill vẫn có cleanup server/local fixture khi có thể, có janitor/TTL nếu cần.
- [ ] Release build không chứa test-only credentials hoặc diagnostic endpoints nhạy cảm.
- [ ] Bug report có **hypothesis và falsification test**, không chỉ ảnh chụp console.

### 22.7. Điều kiện “đủ bằng chứng” theo loại sự cố

| Mục tiêu | Nguồn bằng chứng chủ đạo |
| --- | --- |
| UI chuyển trạng thái đúng | UI state tests + render/semantic events |
| Local outbox bền qua crash | Persistent DB snapshot/reopen/process-death test |
| Android Worker được OS chạy | WorkInfo/worker instrumentation/OS device observations |
| iOS background task thực hiện | OS-compatible task/URLSession callbacks + durable state |
| HTTP client gửi request đúng | MockWebServer/URLProtocol/HTTP adapter contract |
| Backend không ghi trùng | Server ledger/transaction/idempotency tests |
| Không rò dữ liệu account A→B | Session/tenant isolation tests, authenticated API contract |
| Không lộ secrets trong logs | Typed wrapper tests + CI artifacts/privacy audit |
| Nguyên nhân crash/ANR | Crash report/thread dump/ANR trace/profile + timeline |
| Hiệu năng regression | Metrics/Profiler/Instruments với build/device setup so sánh được |

Một bản log có cấu trúc là **lớp bằng chứng hỗ trợ**, không được dùng thay cho mọi kiểm thử state, persistence, server authorization hoặc native OS behavior.

### 22.8. Với Flutter/React Native/Kotlin Multiplatform

Dù app không dùng hoàn toàn native UI, ranh giới log vẫn tương tự:

- **Flutter:** Dart logging có thể phát events domain; native plugin Android/iOS dùng Logcat/Unified Logging theo policy và cần correlation qua bridge.
- **React Native:** JS logs/Metro console không phải toàn bộ native Android/iOS logs; bridge/TurboModules và background services cần instrumentation ở native boundary.
- **Kotlin Multiplatform:** shared use cases có thể phát typed diagnostic events qua expect/actual hoặc injected sink, nhưng Android/iOS retention/privacy/lifecycle của logger vẫn khác nhau.
- **Backend dùng chung:** event names, operation ID và API error codes cần hợp đồng thống nhất; không buộc mọi platform dùng cùng định dạng console thô.

Đánh giá lựa chọn đa nền tảng nên xét **khả năng quan sát xuyên các tầng** và kiểm được native adapter, không chỉ SDK có phương thức `print` hay không.

### 22.9. Tài liệu chính thức để tra cứu theo phiên bản

Hành vi Logcat filters, AndroidX WorkManager, Apple Unified Logging, Xcode Console và Swift concurrency thay đổi theo toolchain/OS. Khi dùng thực tế, kiểm **phiên bản SDK và cấu hình dự án**:

- [Android Developers — View logs with Logcat](https://developer.android.com/studio/debug/logcat)
- [Android Developers — Logcat command-line tool](https://developer.android.com/tools/logcat)
- [Android Developers — android.util.Log](https://developer.android.com/reference/android/util/Log)
- [Android Developers — Debug your app](https://developer.android.com/studio/debug)
- [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started)
- [Android Developers — Test your WorkManager implementation](https://developer.android.com/develop/background-work/background-tasks/testing)
- [Android Developers — Diagnose ANRs](https://developer.android.com/topic/performance/vitals/anr)
- [Apple Developer — Logger](https://developer.apple.com/documentation/os/logger)
- [Apple Developer — Logging](https://developer.apple.com/documentation/os/logging)
- [Apple Developer — Debugging](https://developer.apple.com/documentation/xcode/debugging)
- [Apple Developer — Background Tasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — URLSessionTaskMetrics](https://developer.apple.com/documentation/foundation/urlsessiontaskmetrics)
- [Apple Developer — Diagnosing crashes](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs)
- [Apple Developer — Instruments](https://developer.apple.com/tutorials/instruments)

### 22.10. Tóm tắt học tập

**Ghi nhớ:** Khi đọc Android Logcat, Xcode console hoặc Apple Unified Logging, hãy xác định **đúng build/process/time window**, rồi đọc log theo **event names, correlation/operation IDs, outcome và điểm commit**. `Enqueued` chưa phải `Started`; `HTTP request sent` chưa phải `server applied`; `server applied` chưa phải `client ACK persisted`; và **không thấy log** chưa đủ kết luận code không chạy. Ghi log có cấu trúc để tái hiện **nhân quả qua UI → local outbox → background work → HTTP → backend → UI**, không để log thay database ledger, crash reports hay integration tests. Chỉ thu dữ liệu **an toàn, tối thiểu, có retention và scope**, nhất là khi app xử lý quyền, tài khoản, ảnh, vị trí hoặc thanh toán. Một lần chẩn đoán thành công là lần có **giả thuyết có thể bác bỏ, bằng chứng đã đối soát, test hồi quy và môi trường sạch** — không phải lần in ra nhiều dòng nhất.
