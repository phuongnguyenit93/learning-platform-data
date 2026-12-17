# Đọc stack trace và xác định đường dẫn gây lỗi

## 1. Bắt đầu từ câu hỏi đúng: lỗi phát sinh ở đâu và vì sao?

Một ứng dụng di động có thể văng khi mở ảnh, treo lúc đăng nhập, đóng đột ngột trong nền hoặc hiển thị sai dữ liệu dù không có crash. **Stack trace** (dấu vết ngăn xếp lời gọi) cho biết một chuỗi hàm đang hoạt động tại thời điểm lỗi, nhưng **không tự động là lời giải thích nguyên nhân gốc**. Khả năng gỡ lỗi đến từ việc đọc đúng thứ tự frame, nhận diện exception/termination, đối chiếu phiên bản build và phục dựng **đường đi dữ liệu + sự kiện + luồng thực thi** dẫn đến lỗi.

Bài **“Đọc stack trace và xác định đường dẫn gây lỗi”** thuộc chương **“Gỡ lỗi và chẩn đoán”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module là phát triển, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; khi cần cũng đánh giá giải pháp đa nền tảng. Bài tập trung vào những dấu vết có thể gặp khi vận hành trên **Android (Kotlin/Java/NDK)** và **iOS/iPadOS (Swift/Objective-C/native)**, kể cả release build đã obfuscate hoặc chưa symbolicate.

### 1.1. Bối cảnh xuyên suốt — ứng dụng Delivery

Ứng dụng giả định Delivery có hai tài khoản dùng chung thiết bị:

- Nhân viên **A**, tenant `org-1`, được xử lý đơn **73**, lưu chứng từ `proof-73` kích thước **18 MiB = 18.874.368 byte** khi offline và chờ upload với operation `op-73`.
- Nhân viên **B**, tenant `org-2`, chỉ có quyền đơn **91**. Sau khi A đăng xuất, B không được thấy cache, ảnh, deep link hoặc upload callback của A.
- Backend có quy tắc **một receipt `BB-73`** cho cùng operation idempotency key `op-73`, kể cả khi ACK bị mất và client retry.
- Ứng dụng truy cập Camera/Photo Picker, local DB/outbox, HTTP API, WorkManager trên Android và background URLSession khi phù hợp trên iOS.

Tất cả tên lớp, file/line, mã crash, dữ liệu và giờ ghi trong bài là **ví dụ tự tạo**, không phải trace đã thu từ người dùng hoặc thiết bị thật. Từng ca thực hành độc lập trừ khi có timeline được nêu rõ.

### 1.2. Kết quả học tập

Hoàn thành bài, người học có thể:

1. Đọc được header, exception type, message, stack frames, `Caused by`, `Suppressed` và các đường gọi của Kotlin/Java.
2. Xác định **throw site**, **call site**, **lỗi gốc**, **đường đi từ tương tác người dùng tới dữ liệu sai**, thay vì chỉ lấy dòng đầu có tên app.
3. Phân biệt crash với Android **ANR**, iOS **watchdog termination/jetsam**, error có thể xử lý và sự cố logic **không gây crash**.
4. Xác định thread/queue liên quan, phân biệt main thread với worker, coroutine suspend/continuation và Swift async/actor.
5. Đọc crash report `.ips`, `Exception Type`, `Termination Reason`, `Triggered by Thread`/`Crashed Thread`, các frame app và system framework.
6. Chọn đúng `mapping.txt` để **R8 retrace** Android, đúng archive/`dSYM` **UUID** để symbolicate iOS.
7. Thu thập evidence an toàn: app/test build ID, OS/OEM, thread, log context, session epoch, request ID, device state, không lưu PII/token.
8. Viết giả thuyết có thể bác bỏ, xác định bước tái hiện và kiểm bằng unit/integration/device tests.
9. Phân biệt crash trùng signature nhưng khác nguyên nhân, cùng nguyên nhân xuất hiện với nhiều signature.
10. Xây runbook triage, ma trận tình huống và báo cáo sửa lỗi có căn cứ.

## 2. Stack trace thể hiện những gì và những gì nó không thể chứng minh?

Một **frame** thường thể hiện module/lớp/hàm, tên file và số dòng hoặc địa chỉ máy. Nhiều frame hợp thành **call stack** tại thời điểm lỗi. Với ngôn ngữ/runtime khác nhau, cách sắp xếp frame và phần metadata có thể khác; luôn đọc **header của định dạng trace** thay vì đoán.

| Khái niệm | Diễn giải | Lỗi diễn giải thường gặp |
| --- | --- | --- |
| **Exception / signal / termination** | Loại sự cố: `NullPointerException`, `EXC_BAD_ACCESS`, `SIGABRT`, watchdog... | Xem tất cả là NPE |
| **Message/reason** | Mô tả điều kiện vi phạm | Coi message là nguyên nhân gốc đã được chứng minh |
| **Top frame** | Điểm gần sự cố nhất trong chuỗi đang được in | Luôn sửa chính dòng 0 dù lỗi đến từ input sai |
| **First app-owned frame** | Frame thuộc mã ứng dụng được phát triển | Coi framework frame là bug SDK dù app gọi API sai |
| **Caller chain** | Đường đi từ hàm cao hơn đến callee | Đọc ngược và xác định nhầm ai gọi ai |
| **Nested cause** | `Caused by` hoặc exception chain | Chỉ đọc wrapper, bỏ qua nguyên nhân bên trong |
| **Async boundary** | Coroutine/callback/actor và continuation | Tưởng trace thể hiện toàn bộ lịch sử async |
| **Thread/queue** | Thread đang thực thi hoặc bị kẹt | Lỗi trên background thread nghĩa là main thread an toàn |
| **Build symbols** | Thông tin tên hàm và dòng source | Dùng mapping/dSYM của build khác |
| **Breadcrumbs/timeline** | Sự kiện trước lỗi: login, chọn ảnh, logout, retry | Chỉ dùng stack tại thời điểm crash để khẳng định session sai |

**Stack trace không phải bản ghi lịch sử mọi sự kiện.** Nó có thể thiếu caller trước `await`/`suspend`, các thao tác đã kết thúc, network response, state DB, stack của thread khác hoặc memory pressure. Muốn tìm **đường dẫn gây lỗi**, phải ghép nó với **event timeline, dữ liệu đầu vào, request correlation, source revision** và kiểm chứng bằng tái hiện.

## 3. Phân biệt “triệu chứng”, “điểm nổ” và “nguyên nhân”

Ví dụ Delivery mở chứng từ đã chọn từ system Photo Picker. OS báo `FileNotFoundException` vì URI grant không còn hợp lệ sau vòng đời dài; repository bọc lỗi thành `IllegalStateException("Cannot load proof")`, UI bắt wrapper và hiển thị lỗi.

- **Triệu chứng:** người dùng nhấn “Xem chứng từ” rồi ứng dụng crash.
- **Throw site:** `ProofFileSource.open(uri)` khi gọi `ContentResolver.openInputStream`.
- **Wrapping site:** `ProofRepository.loadProof` ném `IllegalStateException` với `cause`.
- **Entry/call path:** `ProofScreen` → `ProofViewModel.openProof` → repository → file source → OS provider.
- **Điều kiện kích hoạt:** app lưu một URI grant tạm mà không lưu **bản sao do app sở hữu** hoặc không còn quyền truy cập URI sau process death.
- **Root cause hypothesis:** thiết kế persistence/lifetime của quyền truy cập sai, cần xác thực từ OS grant/logs và thí nghiệm revoke/process death.
- **Fix:** import/copy vào internal app storage với giới hạn MIME/size, transaction metadata/file staging và chủ sở hữu rõ; không “nuốt exception” rồi trả ảnh trắng.
- **Regression:** test URI bị revoke, restart, account A→B, offline và cleanup; đảm bảo app fallback không crash.

**Điểm văng không nhất thiết là dòng cần sửa duy nhất.** Một `ImageDecoder.decodeBitmap` ném do ảnh hỏng có thể là nguyên nhân dữ liệu; thêm `try/catch` ở button click chỉ che symptom. Ngược lại, OS provider trả FileNotFound là tình huống hệ thống có thể xảy ra; app phải xử lý đúng UX/durable import nếu workflow yêu cầu.

## 4. Quy trình đọc dấu vết theo thứ tự ưu tiên

~~~mermaid
flowchart TD
    A["Nhận crash/ANR/report và build identity"]
    B{"Loại sự cố?"}
    C["Java/Kotlin exception stack"]
    D["iOS .ips: exception/termination/thread"]
    E["ANR/jetsam/native: traces/metrics"]
    F["Dùng đúng R8 mapping/dSYM nếu cần"]
    G["Đọc throw/crashed frame và caller chain"]
    H["Tìm cause chain/threads và app-owned frames"]
    I["Dựng timeline: user event -> state -> API -> failure"]
    J{"Bằng chứng đủ loại trừ giả thuyết khác?"}
    K["Tái hiện/fault injection với đúng build/profile"]
    L["Sửa nguyên nhân + kiểm regression"]
    M["Chưa đủ: thêm logs/symbols/telemetry có kiểm soát"]
    A --> B
    B -->|Android JVM| C --> F
    B -->|iOS| D --> F
    B -->|Native, ANR, OOM| E --> F
    F --> G --> H --> I --> J
    J -->|Đủ| K --> L
    J -->|Chưa| M --> I
~~~

**Bước thực hành ngắn**:
1. Xác nhận `appVersion`, build SHA/versionCode/build number, môi trường release/debug, OS/device và thời điểm.
2. Xác định **crash hay không phản hồi/termination/không crash**.
3. Đọc **exception type hoặc termination reason**, **thread quan trọng** và chain gây lỗi.
4. Nếu stack là `a.b.c`/`0x000...`, **deobfuscate/symbolicate** với artifact khớp chính build.
5. Khoanh **frame của ứng dụng**, xem source và giá trị dữ liệu tại thời điểm lỗi; tránh lấy framework frame làm kết luận.
6. Đi từ entry point tới điểm lỗi bằng **call path + state transitions** và đối chiếu logs/request IDs.
7. Viết **giả thuyết có thể kiểm**, chủ động gây lại một trường hợp tương ứng.
8. Sửa đúng nguồn, tạo test fail-before/pass-after, xác thực signed release/OS khi cần.
9. Lưu evidence đã ẩn danh, người phụ trách, scope ảnh hưởng và hạn chế suy diễn.

## 5. Cách đọc một stack trace Kotlin/Java: từ trên xuống, rồi truy xuống `Caused by`

Stack trace giả định dưới đây minh họa exception được bọc (file/line đều là **fixture**):

~~~text
2026-12-15 10:04:12.431  6312-6312
E AndroidRuntime: FATAL EXCEPTION: main
E AndroidRuntime: Process: example.delivery, PID: 6312
E AndroidRuntime: java.lang.IllegalStateException:
    Cannot load offline proof for order 73
E AndroidRuntime:     at
    example.delivery.data.ProofRepository.loadProof(ProofRepository.kt:92)
E AndroidRuntime:     at
    example.delivery.ui.ProofViewModel.openProof(ProofViewModel.kt:57)
E AndroidRuntime:     at
    example.delivery.ui.ProofScreenKt$ProofScreen$1.invoke(ProofScreen.kt:118)
E AndroidRuntime:     at
    androidx.compose.foundation.ClickableNode.onClick(Clickable.kt:440)
E AndroidRuntime: Caused by: java.io.FileNotFoundException:
    No access to content://provider.example/item/73
E AndroidRuntime:     at
    example.delivery.files.ProofFileSource.open(ProofFileSource.kt:41)
E AndroidRuntime:     at
    example.delivery.data.ProofRepository.loadProof(ProofRepository.kt:87)
E AndroidRuntime:     ... 3 more
~~~

Cách suy luận **không bỏ bước**:

1. `FATAL EXCEPTION: main`: đây là uncaught exception làm **process** bị kết thúc, và exception được báo từ main thread. Không suy “UI luôn lỗi” từ mọi stack ở main.
2. `IllegalStateException` là **wrapper đang nổi lên**, message bổ sung bối cảnh nghiệp vụ “không đọc được proof”.
3. **Top wrapper frame** `ProofRepository.kt:92` là điểm `throw IllegalStateException(..., cause)` theo giả định.
4. Caller `ProofViewModel.kt:57` gọi repository; caller cao hơn `ProofScreen.kt:118` do user tap; framework `ClickableNode` chỉ dispatch event.
5. `Caused by: FileNotFoundException` chỉ tới `ProofFileSource.kt:41` — phải kiểm lý do mở URI không được, không tự kết luận “file chắc chắn bị xóa” vì FileNotFound có thể do provider/access.
6. `... 3 more` trong stack Java là **rút gọn các suffix frames trùng với enclosing trace**, không phải ba frames bí mật đã bị mất; cần hiểu cấu trúc cause chain.
7. **Mức tin cậy ban đầu:** call path từ click tới open là rõ; nguyên nhân grant hết hạn là **giả thuyết**, chưa được stack một mình chứng minh.

### 5.1. Bản đồ đường gọi

~~~text
User taps "Xem chứng từ"
  -> Compose onClick
     -> ProofViewModel.openProof(orderId = 73)
        -> ProofRepository.loadProof(orderId = 73)
           -> ProofFileSource.open(contentUri)
              -> ContentResolver / OS provider
              <- FileNotFoundException
           <- wraps as IllegalStateException with cause
        <- uncaught exception crosses UI coroutine scope
  -> AndroidRuntime FATAL EXCEPTION: main
~~~

**Hướng sửa hệ thống:** phân biệt loại URI/grant, thu thập log content URI **đã redact**, kiểm quyết định lưu dài hạn URI so với copy vào sandbox. Hạn chế catch `Exception` rộng tại UI vì có thể nuốt `CancellationException` hoặc che lỗi lập trình khác.

### 5.2. Một frame có những trường gì?

Với Java/Kotlin: `at fully.qualified.Class.method(SourceFile.kt:123)`. Frame có thể chỉ ghi `Unknown Source`, `Native Method` hoặc `SourceFile:7` nếu đã obfuscate. Với lambdas Kotlin sẽ thấy `invoke`/`invokeSuspend` hoặc các class synthesize; tên frame không chắc phản ánh một method source riêng. Kotlin inline functions/suspend state machines có thể thay đổi hình dạng trace. Luôn đối chiếu **source đúng commit và symbols đúng build**.

## 6. `Caused by`, `Suppressed` và wrapper exceptions

Trong Java/Kotlin, một exception có thể bọc exception khác qua tham số `cause`. Nhiều resource-close failures có thể đi vào `Suppressed`. Ví dụ:

~~~text
java.lang.IllegalStateException: Import proof failed
    at example.delivery.ImportUseCase.execute(ImportUseCase.kt:65)
Suppressed: java.io.IOException: Failed to close stream
    at example.delivery.files.ProofStream.close(ProofStream.kt:90)
Caused by: java.io.IOException: No space left on device
    at example.delivery.files.ProofStream.write(ProofStream.kt:55)
    at example.delivery.ImportUseCase.execute(ImportUseCase.kt:60)
~~~

**Đường gây lỗi chính** trong fixture là `IOException: No space left on device` ở `write`, không phải lỗi `close` bị suppressed. Nếu chỉ sửa `close` mà bỏ qua việc thiếu bộ nhớ hoặc không đảm bảo staging rollback, app vẫn có thể lưu file 0B/metadata sai. Nhưng cũng không có quy tắc tuyệt đối “cause sâu nhất luôn là root product bug”: lỗi thấp có thể là **expected condition** mà app phải xử lý, và một wrapper bị tạo sai cách có thể khiến causality bị méo.

### 6.1. Khi nào phải đọc từ `Caused by` sâu nhất?

- Wrapper là `RuntimeException("Repository failed")`, cause là `SQLiteConstraintException`: kiểm transaction/unique index.
- Wrapper là `CompletionException`/`ExecutionException`, cause là `HTTP 403`: xử lý phân quyền, không tự retry mãi.
- Wrapper là `IllegalStateException`, cause là `SecurityException` permission revoked: kiểm lifecycle và user fallback.
- Nhiều wrapper lặp do coroutine/third-party SDK: tìm exception gốc cùng stack ownership, sau đó xác định **điều kiện app đã gây ra**.

**Không đưa token, raw HTTP headers, địa chỉ khách hoặc content URI đầy đủ lên crash reporter.** Nếu URI chứa ID nhạy cảm, log URI scheme/provider category và một correlation key đã hash/ẩn danh theo chính sách.

## 7. Frame của framework, thư viện, ứng dụng và ranh giới API

Một stack Android có thể gồm:

| Frame ví dụ | Sở hữu | Điều cần hỏi |
| --- | --- | --- |
| `android.app.ActivityThread.main` | Android runtime | Có phải entry/disptach chung? |
| `androidx.compose...ClickableNode.onClick` | AndroidX | Ai đã đăng ký callback và với dữ liệu gì? |
| `kotlin.coroutines.jvm.internal.BaseContinuationImpl.resumeWith` | Kotlin runtime | Coroutine nào được resume/cancel? |
| `okhttp3.RealCall...` | HTTP library | Callback/status/request context? |
| `android.database.sqlite.SQLiteConnection...` | SQLite layer | SQL/constraint gốc là gì? |
| `example.delivery.data.ProofRepository.loadProof` | App | App đã truyền gì, có xử lý error contract không? |
| `example.delivery.session.SessionGate.accept` | App | Owner/session epoch có đúng không? |
| `libc.so!abort` | Native/system | Vì sao runtime chủ động abort trước đó? |

**Quy tắc hữu ích:** khoanh **frame app đầu tiên gần throw** rồi đọc cả caller và callee. Đừng mắc lỗi “thấy OkHttp ⇒ bug của OkHttp”: `HTTP 401` có thể do client gửi token của A sau B login; `SQLiteConstraintException` có thể do app chèn trùng key. Ngược lại, một lỗi nội bộ library có thể thật sự thuộc SDK; khi đó cần reproducible minimal sample và kiểm version/release notes.

### 7.1. Nhiều thread không phải một call chain duy nhất

Nếu crash xảy ra trên worker thread, một UI action trước đó có thể **đã rời khỏi stack**. Stack hiện tại chỉ thấy `CoroutineWorker.doWork` hoặc `URLSession delegate`, không còn frame từ `onClick`. Phải có **trace/correlation ID** từ lúc tạo operation đến callback: `operationId, accountEpoch, requestId`, không suy caller chỉ từ thời điểm log gần đó.

## 8. Nhìn stack không được nhầm exception được bắt với crash thật

Logcat có thể in `W`/`E` kèm stack của một exception được **catch rồi recover**, nhưng process vẫn sống. Một HTTP client thường log một `SocketTimeoutException` đã được WorkManager xử lý bằng retry; đó không phải `FATAL EXCEPTION` chỉ vì log có `at ...`.

| Bản ghi | Khả năng | Kiểm chứng |
| --- | --- | --- |
| `FATAL EXCEPTION: main` và process chết | Uncaught Android JVM exception | Activity/process lifecycle, crash report |
| `Throwable().printStackTrace()` nhưng app tiếp tục | Diagnostic stack, không nhất thiết crash | Exit/process/UX state |
| `E Network: SocketTimeoutException` rồi retry | Recoverable transport fault có thể dự kiến | Outbox/receipt và retry behavior |
| `StrictMode policy violation` | Performance/correctness warning theo policy | StrictMode policy, main thread IO |
| `ANR in example.delivery` | App không phản hồi trong thời hạn OS | Main thread traces, reason/CPU/locks |
| `Fatal signal 11 (SIGSEGV)` | Native memory access crash | tombstone/backtrace, native symbols |
| `Process was killed by system` | Có thể do memory/OS policy, không phải JVM exception | Android process/low-memory metrics |

Không sửa một warning bằng cách tắt logging, và không gắn mọi error log vào thống kê crash. Hãy phân loại **crash, handled error, ANR, OOM, OS termination, business correctness** thành các outcome khác nhau.

## 9. Android Logcat: lấy đúng tiến trình, thread và khoảng thời gian

Android Studio Logcat hiển thị timestamp, **process/thread IDs**, tag, priority, message và stack trace với liên kết tới source khi có symbols. Khi người dùng báo lỗi ở 10:04, lọc đúng package/version/process; nếu app có service chạy process riêng, ghi rõ PID để tránh trộn log từ process cũ.

Ví dụ định hướng — lệnh có thể chạy trên máy phát triển **đã kết nối thiết bị và có quyền debug**, không phải thao tác đã thực thi trong bài:

~~~bash
# Xem log của thiết bị; chỉ chạy trong môi trường dev được phép.
adb devices
adb logcat -v threadtime

# Lọc theo PID nếu đã xác minh PID của process mong muốn
# (thay 6312 bằng PID thực).
adb logcat --pid=6312 -v threadtime
~~~

Định dạng/cờ `adb logcat` có thể khác theo platform-tools/device; xem `adb logcat --help` khi sử dụng. Không giả log của PID cũ là từ process vừa restart; PID có thể đổi. Trên thiết bị production, khả năng thu log của app khác bị hạn chế; dùng crash reporter, Android Vitals/Play Console và logging app được phép thay vì cố đọc dữ liệu không được cấp quyền.

### 9.1. Một mẫu log cùng timestamp nhưng không cùng cause

~~~text
10:04:11.900 I Session: user=B epoch=8
10:04:12.010 I Proof: open order=73 owner=A
10:04:12.431 E AndroidRuntime: FATAL EXCEPTION: main
10:04:12.432 E AndroidRuntime: Caused by FileNotFoundException
~~~

Log này gợi ý **quyền sở hữu dữ liệu có thể sai trước khi crash**, nhưng chưa đủ để kết luận **B thực sự nhìn thấy chứng từ A**. Cần kiểm:
- Log `Proof.open` có request đi qua authorization gate hay chỉ là stale callback bị từ chối?
- UI đã render ảnh/PII hay exception xảy ra trước khi render?
- Backend có trả 403 cho B truy cập đơn 73 không?
- Account epoch của callback có bị kiểm và discard không?
- Crash FileNotFound là chuyện URI bị thu hồi, **độc lập** hay liên quan bug isolation?

Không gom hai giả thuyết privacy và file grant thành một root cause nếu thiếu bằng chứng. Ngược lại, nếu B thực sự thấy ảnh A, đó là incident privacy nghiêm trọng dù fix crash làm app không còn văng.

## 10. Android release: vì sao stack chỉ còn `a.a.a(SourceFile:12)`?

Khi bật **R8** cho release, lớp/phương thức có thể bị đổi tên, inlining/optimization làm đường gọi và line mapping thay đổi. Stack như sau không đủ để chọn đúng dòng Kotlin:

~~~text
FATAL EXCEPTION: main
java.lang.IllegalStateException: Cannot load proof
    at a.b.c.a(SourceFile:12)
    at d.e.f.b(SourceFile:3)
    at android.app.ActivityThread.main(ActivityThread.java:8933)
Caused by: java.io.FileNotFoundException: no access
    at a.b.g.c(SourceFile:7)
~~~

**Điều bắt buộc:** lấy **`mapping.txt` của đúng application build/variant** gây lỗi rồi chạy **R8 Retrace**, hoặc dùng hệ thống tự deobfuscate đã cấu hình đúng. Android Studio/AGP phiên bản mới có khả năng tự retrace Logcat, **không mặc định tính năng có mặt trong mọi phiên bản IDE**. Áp mapping sai có thể cho **tên lớp/dòng sai nhưng nhìn vẫn “hợp lý”**, nguy hiểm hơn giữ stack chưa giải mã.

### 10.1. Cách quản lý mapping cho từng release

- Mỗi signed release candidate/final APK/AAB có **versionCode/build SHA/variant** và đúng `mapping.txt` được archive **bất biến**.
- Lưu mapping ở kho nội bộ an toàn, gắn build ID; đừng chép mapping của build mới đè release cũ.
- Nếu dùng Google Play/Crashlytics, cấu hình upload/association mapping theo chính phiên bản phát hành để backend crash analysis có stack deobfuscated.
- Tại local dev, AGP thường tạo `<module>/build/outputs/mapping/<variant>/mapping.txt`. File này **có thể bị ghi đè khi build lại**, phải lưu cùng artifact phát hành.
- Nếu release chứa native `.so` từ NDK, R8 mapping **không** khôi phục C++ symbols; cần symbols của native binary riêng.
- Nếu app đa nền tảng có Dart/JavaScript code, mỗi toolchain có **symbol/source map** riêng; không dùng R8 mapping cho Dart/JS.

### 10.2. Ví dụ Retrace (định hướng, không thực thi)

~~~bash
# Trong môi trường developer có Android SDK cmdline tools và mapping:
# Các đường dẫn/variant đều là ví dụ.
retrace app/build/outputs/mapping/release/mapping.txt trace.txt

# Một số SDK chứa retrace tại:
# $ANDROID_HOME/cmdline-tools/latest/bin/retrace ...
~~~

**Kết quả dự kiến theo fixture:** frame `a.b.c.a(SourceFile:12)` có thể được khôi phục thành `ProofRepository.loadProof(ProofRepository.kt:92)` khi mapping khớp. Nhưng optimization/inlining có thể làm frame gốc **không tương ứng một-một** với stack JVM source; chọn dòng để đặt breakpoint bằng **symbolized trace + source đúng commit** và thử tái hiện, không mặc định mapping trả lời luôn nguyên nhân.

### 10.3. Khi missing mapping

Ghi rõ `SYMBOLS_MISSING` hoặc `DEOBFUSCATION_PENDING`, **không đoán** `a.b.c` là lớp nào. Vẫn có thể phân loại sơ bộ theo exception type, crash signature, API/thread/OS, nhưng không nhận task “đã xác định dòng lỗi chính xác” nếu còn thiếu symbol. Ưu tiên truy xuất archive/mapping theo versionCode và kiểm source revision, không dùng mapping “gần nhất”.

## 11. Android crash, ANR và thread dump là ba loại bằng chứng khác nhau

**Crash** là process bị kết thúc bởi uncaught exception hoặc tín hiệu native. **ANR (Application Not Responding)** là tình trạng hệ thống kết luận ứng dụng không đáp ứng trong một loại tương tác/time window theo OS. Với ANR, nguồn thông tin chủ yếu là **thread traces, main thread state, binder/lock/I/O và system timing**, không nhất thiết có `FATAL EXCEPTION`.

### 11.1. Một mẫu ANR thread trace rút gọn

~~~text
ANR in example.delivery
Reason: Input dispatching timed out
main (tid=1) Blocked
    at java.lang.Object.wait(Native Method)
    at example.delivery.sync.SyncGate.await(SyncGate.kt:70)
    at example.delivery.ui.OrderActivity.onCreate(OrderActivity.kt:83)
    at android.app.Activity.performCreate(Activity.java:...)
worker-3 (tid=27) Waiting
    at example.delivery.data.ReceiptDatabase.write(ReceiptDatabase.kt:150)
~~~

**Đây là mẫu giả**. Dòng `main Blocked` nói main đang chờ, nhưng chưa giải thích worker có giữ lock hay đang đợi network/SQLite. Muốn kết luận deadlock, cần phân tích:
- main đang giữ lock nào và chờ lock nào, các thread liên quan có đợi vòng hay không;
- thread worker có đang làm disk I/O hoặc block trên HTTP không;
- app có gọi `runBlocking`, `Future.get` hoặc `CountDownLatch.await` trên UI không;
- sự kiện input nào không được xử lý, có CPU contention hay long GC không;
- trace chụp được ở thời điểm nào, có phải main thread của process đúng không.

**Không sửa ANR bằng cách tăng timeout tuỳ tiện**. Nếu đang chạy Room query/network trên main thread, đưa vào dispatcher/async boundary phù hợp và test busy/fallback UI, nhưng phải giữ tính nguyên tử của dữ liệu thay vì tách transaction thiếu kiểm soát.

### 11.2. Phân biệt `WAITING`, `BLOCKED`, `RUNNABLE`

| Thread state | Ý nghĩa gần đúng | Cần kiểm |
| --- | --- | --- |
| `BLOCKED` | Đang chờ monitor lock | Lock owner, vòng lock, lạm dụng synchronized |
| `WAITING/TIMED_WAITING` | Chờ một tín hiệu hoặc thời hạn | Chờ I/O/event đúng contract hay vô hạn? |
| `RUNNABLE` | Đang có thể chạy/đang làm | CPU, I/O syscalls, busy loop, stack sample |
| Native binder read | Có thể đang chờ IPC service | Binder/system contention, app main blocking call |
| Coroutine suspended | Kotlin task chưa runnable, không đồng nghĩa thread blocked | Dispatcher/scheduler/cancellation ownership |

**Thread state ở một ảnh chụp không đủ để khẳng định nguyên nhân**. Có thể lấy nhiều trace samples/profiler và request timeline. Nếu ANR chỉ trên OEM/OS version cụ thể, kiểm actual support profile thay vì gọi toàn bộ là “OS bug”.

### 11.3. Thu thập Android ANR evidence

- Android Vitals/Play Console có ANR/crash grouping theo bản phát hành và thiết bị khi tích hợp/được phép.
- Dùng Android Studio Profiler/System Trace để quan sát main thread, frame time, locks và I/O trên thiết bị debug.
- `adb bugreport` trên thiết bị test có thể cho thông tin hệ thống; việc truy cập `/data/anr` trực tiếp bị giới hạn trên nhiều thiết bị production và có thể yêu cầu root/debug.
- Logcat có thể chỉ ghi “ANR in package”, **không có đầy đủ stack**; phải thu trace đúng thời điểm.
- Khi nhận stack “main waiting at database”, tìm thread/owner đang giữ lock, query plan và transaction duration.

Không tải bugreport chứa thông tin cá nhân, package của app khác hoặc device identifiers lên kho công khai. Phân quyền và redaction trước khi chia sẻ với QA/backend.

## 12. Android native crash, tombstone và giới hạn của Java stack

Ứng dụng dùng camera codec, image processing, NDK, JNI hoặc thư viện native có thể crash với `SIGSEGV`, `SIGABRT`, `SIGBUS` hay lỗi tương tự. Khi đó một Java stack với `at ...` có thể **không tồn tại** hoặc không chỉ điểm lỗi thật. Android tạo **tombstone/debuggerd backtrace** (tùy OS và quyền truy cập) có registers, signal, thread, memory map và native frames.

~~~text
Fatal signal 11 (SIGSEGV), code 1 (SEGV_MAPERR),
fault addr 0x0000000000000000 in tid 18293 (CameraWorker)

backtrace:
    #00 pc 0000000000014f20  libdeliveryimage.so (decode_frame+36)
    #01 pc 000000000000a120  libdeliveryimage.so (process_camera_buffer+88)
    #02 pc 00000000000bc100  libart.so (...)
~~~

Ví dụ là **synthetic trace**. `#00` là frame gần fault nhất theo native backtrace; nó không tự chứng minh một pointer null từ Java hay data-race. Cần:
- symbol file/`.so` **cùng Build ID** với bản trên thiết bị, **unstripped debug symbols** có thể resolve function/line;
- xem signal, fault address, registers, thread và JNI boundary;
- kiểm ownership/lifetime của buffer, concurrent access, native memory/ABI/architecture;
- thử lại với Android HW/ASan/MemorySanitizer nếu toolchain và thiết bị hỗ trợ; không chạy memory sanitizer trong release production tuỳ tiện;
- kiểm input ảnh synthetic, kích thước, MIME và lỗi codec/driver trên model cụ thể.

### 12.1. Khi Java/Kotlin và native stack có hai câu chuyện

Nếu Java gọi `CameraX` → thư viện C++ → crash native, caller Java phía trên có thể hiện trong auxiliary traces nhưng **fault nằm trong memory lifetime native**. Ngược lại, app truyền một buffer đã giải phóng xuống JNI là **bug app ownership**, dù PC cuối ở `libc.so` hoặc SDK codec. Từ stack native phải đi thêm một bước: **ai tạo và ai giải phóng buffer, có callback sau logout/Activity stop không?**

## 13. Coroutines: stack bị cắt qua `suspend`, không thấy đầy đủ người gọi

Kotlin suspend function được biên dịch thành state machine/continuation; exception sau `delay`, `withContext` hoặc callback có thể có stack khác sync call chain. Ví dụ:

~~~text
FATAL EXCEPTION: DefaultDispatcher-worker-2
kotlin.KotlinNullPointerException
    at example.delivery.sync.OutboxWorker.upload(OutboxWorker.kt:133)
    at example.delivery.sync.OutboxWorker$upload$1.invokeSuspend(...)
    at kotlin.coroutines.jvm.internal.BaseContinuationImpl.resumeWith(...)
    at kotlinx.coroutines.DispatchedTask.run(...)
    at kotlinx.coroutines.scheduling.CoroutineScheduler$Worker.run(...)
~~~

Đừng nói “lỗi chắc chắn do `CoroutineScheduler`” chỉ vì frame nằm ở cuối. Cần tìm:
- coroutine thuộc account/session/`operationId` nào;
- structured scope cha là ViewModel, WorkManager hay app service;
- cancellation sau logout A có được tôn trọng, hay callback cũ cập nhật UI B;
- biến nullable tại `OutboxWorker.kt:133` tới từ DB/file/network và có thể bị thay sau `suspend` không;
- dispatcher chuyển ở `withContext(Dispatchers.IO)`, state được đọc **trước và sau await** có nhất quán?
- exception có bị `CoroutineExceptionHandler` log nhưng không làm process crash, hay đã thoát main/worker?

### 13.1. Correlation tối thiểu cho async trace

~~~text
t=00:00.000 account=A epoch=7 start op=op-73
t=00:00.130 stage proof=proof-73 bytes=18874368
t=00:01.020 UI logout A; epoch becomes 8
t=00:01.100 account=B epoch=8 login successful
t=00:01.250 upload callback op=op-73 owner=A epoch=7
t=00:01.251 callback rejected for current UI epoch=8
~~~

Tất cả giá trị **đều là fixture**. Timeline này minh họa **đường đi đúng** vì callback stale bị loại. Nếu dòng cuối thay bằng “render proof-73 in B”, đó là **privacy bug**, kể cả không có exception stack. Cần giữ test riêng để bảo vệ contract A/B; crash stack không thay thế UI/server authorization evidence.

## 14. iOS `.ips` crash report: đọc header trước khi chọn frame

Crash report iOS/iPadOS thường có metadata application/process, exception/termination, thread danh sách, **thread bị crash** và binary images. Apple hướng dẫn phân tích **crash report đã symbolicate**, vì chỉ có hex addresses thì rất khó liên kết về Swift/Objective-C source. Report lấy từ device, TestFlight/App Store (nếu người dùng cho phép chia sẻ) hoặc Xcode Organizer.

Ví dụ rút gọn **synthetic**:

~~~text
Incident Identifier: fixture-incident-0001
Process: Delivery [802]
Path: /private/var/containers/Bundle/Application/.../Delivery.app/Delivery
Identifier: example.delivery.ios
Version: 2.4.0 (420)
Code Type: ARM-64 (Native)
OS Version: iPhone OS 26.x (fixture)
Exception Type: EXC_BREAKPOINT (SIGTRAP)
Termination Reason: SIGNAL 5 Trace/BPT trap
Triggered by Thread: 0

Thread 0 Crashed:
0   Delivery  ProofPreviewView.renderSelectedPhoto() + 144
1   Delivery  ProofScreenController.showProof(_:) + 92
2   Delivery  closure #1 in ProofScreenController.didTapOpen() + 52
3   UIKitCore -[UIApplication sendAction:to:from:forEvent:] + 110
4   UIKitCore ...

Thread 1:
0   libsystem_kernel.dylib ...
...
Binary Images:
0x104200000 - 0x1049fffff Delivery arm64 <UUID_FOR_BUILD> ...
~~~

**Lưu ý:** chi tiết header và `Termination Reason` biến động theo iOS version/định dạng `.ips`; `SIGTRAP` không độc quyền cho force unwrap. Crash có thể từ `fatalError`, assert, trap của compiler hoặc điều kiện khác. **Cần symbolicate và xem source**, message, crash type, crashed thread và surrounding logs để phân biệt.

### 14.1. Đọc ba phần chính

| Phần | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Exception Type** | Kiểu sự cố/CPU exception | Phân loại `EXC_BAD_ACCESS`, `EXC_BREAKPOINT`, `EXC_CRASH`... |
| **Termination Reason** | Cơ chế process bị kết thúc | Phân biệt signal, watchdog, code signing... |
| **Triggered/Crashed Thread** | Thread liên quan nhất được report chỉ định | Đọc các frame của thread đó, rồi các thread khác |
| **Last Exception Backtrace** | Có thể xuất hiện với uncaught Objective-C exception | Đọc để tìm throw path nếu có |
| **Binary Images** | Địa chỉ loaded binary/UUID | Khớp `dSYM`/archive chính xác |
| **Application Specific Information** | Context do OS/runtime ghi nếu có | Không suy mọi report đều có Swift error message |
| **All thread backtraces** | Trạng thái các thread khác | Tìm deadlock, locks, concurrent access |

**Một frame ở UIKitCore/libdispatch không tự chứng minh lỗi Apple.** Xem app-owned frames gần crash và state user event; khi app dùng SDK ảnh khác, có thể crash do ABI/lifetime/invalid data trong third-party binary.

## 15. Các loại lỗi iOS thường gặp và cách giả thuyết

| Dạng report/triệu chứng | Cần kiểm | Cách tránh suy diễn |
| --- | --- | --- |
| `EXC_BAD_ACCESS (SIGSEGV)` | Dangling pointer, memory lifetime, unmanaged/JNI-like C bridging, Objective-C/Swift unsafe | Không kết luận 100% “null pointer” |
| `EXC_BREAKPOINT (SIGTRAP)` | Swift `fatalError`/precondition/force unwrap, compiler trap | Tra source và symbols, không đoán từ signal |
| `EXC_CRASH (SIGABRT)` | Uncaught Obj-C exception, `abort`, runtime assertion | Xem `Last Exception Backtrace`/reason nếu có |
| `SIGILL` | Illegal instruction, wrong binary/architecture, rare faults | Kiểm build/CPU ABI và source |
| **Watchdog termination** | App bị OS kết thúc vì không đáp ứng/launch/background deadlines | Đọc termination reason và main thread, không chỉ signal |
| **Jetsam/OOM** | Memory pressure, OS kết thúc app | Jetsam report/memory graph, có thể **không có crash backtrace** |
| **Code signature/entitlement** | Release install/run/signing mismatch | Kiểm signed build, provisioning, device reports |
| **Background URLSession cancel/error** | Chuyển trạng thái nền/user force-quit/network policy | Không mặc định là app crash |
| **Data correctness bug không crash** | Session A→B, cache, deferred callbacks | Cần logs/state/backend authorization tests |

Apple phân biệt **crash report, jetsam event và console logs**. Jetsam ghi bối cảnh memory của hệ thống khi OS kill app, **không nhất thiết có stack trace của thread đang chạy**, nên không được bịa “frame gây OOM” nếu chỉ có jetsam report.

## 16. iOS symbolication: `dSYM` phải đúng UUID, không chỉ đúng tên file

Nếu report có các frame dạng `Delivery 0x00000001042abfc0 + 185920`, bước tiếp theo là **symbolication**: chuyển address thành tên hàm và có thể file/line bằng debug symbols. Apple dùng **`dSYM` bundle** khớp binary theo **build UUID**, thường đi kèm Xcode archive.

### 16.1. Quy trình an toàn

1. Lấy crash report `.ips`/`.crash`, xác định `Version`/`Build`, arch, UUID trong `Binary Images`.
2. Tìm **Xcode archive của đúng bản phân phối** và `dSYM` tương ứng; không tự lấy dSYM của `rc3` để symbolicate `rc2`.
3. Kiểm UUID bằng `dwarfdump --uuid` hoặc công cụ Xcode tương đương cho binary và dSYM; UUID phải trùng.
4. Mở report trong Xcode/Device Hub/Crashes organizer để Xcode symbolicate khi đầy đủ symbols; nếu vẫn thiếu, kiểm đúng Xcode/OS/device symbols và binary của SDK bên thứ ba.
5. Đọc **crashed thread + exception/termination** đã symbolicate, xác định frame app-owned và source đúng revision.
6. Nếu còn raw hex addresses hoặc partial symbols, ghi rõ **symbolication incomplete**; không đoán line source.
7. Lưu archive/dSYM cùng artifact phát hành, có access control và versioned retention.

Ví dụ kiểm UUID trong terminal **khi có binary/dSYM thực**, không phải lệnh đã chạy trong bài:

~~~bash
dwarfdump --uuid Delivery.app/Delivery
dwarfdump --uuid Delivery.app.dSYM

# Cần khớp UUID/architecture với Binary Images của crash report.
# Không tự thay file từ build khác chỉ vì cùng tên Delivery.
~~~

Không tự ép một địa chỉ HEX từ báo cáo vào source Swift bằng phép trừ tùy ý: **ASLR, slide/load address, code optimization, inlining và UUID** ảnh hưởng cách map frame. Xcode/`atos` khi có binary/slide đúng mới đáng tin.

### 16.2. Crashlytics và symbol files khác nhau theo platform

- Android JVM R8: mapping `mapping.txt`.
- Android NDK: native debug symbols tương ứng `.so`/Build ID.
- iOS Swift/Obj-C: binary archive và `.dSYM` UUID.
- Flutter iOS/Android: tùy chế độ build có Flutter/Dart symbols thêm bên cạnh native symbols.
- React Native: JavaScript source maps tương ứng JS bundle và native symbols khi crash native.

Một SDK quản lý crash có thể tự upload symbols; **phải xác minh cấu hình thực**. Nếu crash grouping hiển thị `a.a.a` hoặc raw addresses, đừng kết luận đã được symbolicate chỉ vì dashboard có tên issue.

## 17. Swift Concurrency: async stack không phải toàn bộ timeline

Swift `async/await`, actors, `Task`, continuation và callbacks của `URLSession` có thể khiến call path trong report không chứa thao tác UI ban đầu. Ví dụ callback chạy trong background actor sau khi user logout:

~~~text
Thread 8 Crashed:
0 Delivery  ReceiptStore.apply(_:) + 152
1 Delivery  UploadCoordinator.handleCompletion(_:) + 84
2 Delivery  partial apply for closure #1 in UploadCoordinator.start() + 48
3 libswift_Concurrency ...

Breadcrumbs:
10:00:00.000 account=A epoch=7 start op=op-73
10:00:01.000 logout A; account=B epoch=8
10:00:02.000 completion owner=A epoch=7 status=200
10:00:02.001 ReceiptStore.apply(...) fails
~~~

Frame gần crash là `ReceiptStore.apply`, nhưng **đường đi sự kiện** quan trọng là từ user A tạo upload → logout A → B login → response A quay lại. Nếu `ReceiptStore.apply` cố gắng cập nhật singleton “current account B”, có thể là **data isolation bug**. Nếu code chỉ dùng owner A và ghi vào outbox A mà không đụng UI B, crash có thể do schema/constraint khác. Chỉ kết luận khi đã thấy source, owner/epoch và DB state.

### 17.1. Những câu hỏi cần trả lời khi trace qua `await`

- Task cha thuộc view/scene/session nào? Có giữ owner/epoch immutable không?
- Khi A logout, task nên cancel hay hoàn tất theo policy A mà không hiển thị cho B?
- Actor nào sở hữu state? `@MainActor` có bảo vệ UI mutation nhưng không tự kiểm owner?
- Response được route về account-specific repository hay global singleton?
- Task đã kết thúc trước khi iOS terminate process? Background URLSession có file-based task/session delegate restoration không?
- Nếu force-quit do người dùng, OS background relaunch có thể bị hạn chế; không hứa callback nhất định đến.
- Crash nằm trong Swift task hay trên Objective-C delegate/background queue? Có nhiều threads cần đọc không?

## 18. Kết hợp stack Android/iOS với source code đúng phiên bản

Một lỗi được nhận diện đúng khi có đủ:
1. **Crash signature:** exception/termination/thread/frames đã deobfuscate hoặc symbolicate.
2. **Build identity:** Android versionCode/variant/mapping; iOS build/architecture/UUID/dSYM; source commit và feature flags.
3. **Entry path:** user action, deep link, notification, WorkManager/BGTask, app launch hay background callback.
4. **State/data:** order/account owner, session epoch, local file grant, DB version, response code, operation ID, offline state.
5. **Call path:** app method → adapter/library → OS/service boundary → failure + caller chain.
6. **Causality test:** thay một yếu tố, tái hiện fail-before, sửa đúng nguyên nhân rồi có pass-after/regression, không chỉ thêm catch.
7. **External context:** network/permission/device/thermal/OS scheduling; quan sát sai vẫn có thể là app defect.
8. **Release evidence:** test trên build được phân phối nếu lỗi chỉ xuất hiện với R8/signing/entitlement.

### 18.1. Đường dẫn lỗi không phải một chuỗi file names

~~~text
Tác nhân                  Trạng thái và thao tác
----------------------------------------------------------------
User A             pick photo -> URI from system picker
App A              store temporary URI string in local DB
Android OS         temporary grant no longer valid after lifecycle
User B             login -> open previous-proof deep link
App session        fails owner check? (separate privacy hypothesis)
Proof Repository   reads persisted URI without validating grant
OS Provider        FileNotFound/SecurityException
ViewModel          exception escapes UI coroutine
Android Runtime    FATAL EXCEPTION

CẦN KIỂM RIÊNG:
 - Crash file grant/lifecycle?
 - B có thực sự được thấy proof A không?
 - Backend có chặn order73 của B không?
 - File bản sao nội bộ có được tạo trước khi grant mất hiệu lực?
~~~

Chỉ có exception ở ProofFileSource thì **chưa thể xác nhận** server auth sai. Chỉ có log “B mở deep link 73” cũng **chưa thể xác nhận** đã rò file. Gỡ lỗi tốt phải giữ **nhiều giả thuyết cạnh tranh**, mỗi giả thuyết có phép thử bác bỏ rõ ràng.

## 19. Chuyển từ trace sang giả thuyết có thể kiểm chứng

Một báo cáo tốt không kết thúc ở “Crash in `ProofRepository.kt:92`”. Cần mô tả **bằng chứng ủng hộ**, **điều còn chưa biết**, **thí nghiệm phân biệt** và **quyết định sửa**.

| Giả thuyết | Bằng chứng hiện có | Phép thử phân biệt |
| --- | --- | --- |
| **H1:** URI grant hết hạn | `FileNotFoundException` từ ContentResolver sau app restart | Import file bằng picker, kill/restart process, reopen; kiểm grant và copy |
| **H2:** B mở proof A không có quyền | B active khi event open order73, account epoch mới | Backend auth 403 + kiểm local repository filter và screenshot trước crash |
| **H3:** File thật đã bị xóa | Không mở được URI, provider trả not found | Kiểm provider/owned copy/path metadata, thử file khác và disk cleanup |
| **H4:** Crash do file ảnh hỏng | Decoder fault sau open stream | Feed corrupt bytes bằng fake content source; tách lỗi mở stream với decode |
| **H5:** Exception được catch nhưng logger gắn nhầm FATAL | Chỉ thấy logger message, thiếu process exit evidence | Verify process PID/lifecycle, crashed thread + crash reporter |
| **H6:** Release-only R8 optimization | Chỉ `rc2` minified crash, debug pass | Dùng mapping đúng `rc2`, kiểm reflection/keep rules, test signed release |
| **H7:** Callback trước logout vẫn cập nhật state | Breadcrumb owner=A epoch7 và B epoch8 | Fake scheduler deliver A callback sau B login, assert session fence |

Mỗi phép thử nên **thay một yếu tố quan trọng** khi có thể, dùng dữ liệu synthetic, ghi app/test build SHA, OS, runtime state. Nếu H1 và H2 cùng đúng thì phải **mở hai lỗi độc lập hoặc theo dõi hai invariant riêng**, không đóng privacy incident chỉ vì crash URI đã sửa.

### 19.1. Mức độ chắc chắn của kết luận

- **Observed:** có exception/log hoặc state từ thiết bị đã thu, chưa có kết luận causality.
- **Suspected:** giải thích phù hợp trace nhưng chưa có thử nghiệm phản chứng.
- **Reproduced:** chạy lại đúng điều kiện và thấy cùng behavior có bằng chứng.
- **Root-cause confirmed:** source/data flow giải thích lỗi, thay đổi nguyên nhân làm kết quả khác như dự đoán, có tests.
- **Fixed and verified:** patch được review; bài test **fail-before/pass-after** và regression đúng OS/release path, không còn P0 evidence lỗi ở build mới trong cửa sổ kiểm.

**Không đưa “confirmed” chỉ vì hai team có cùng trực giác**. Nếu không đủ mapping/dSYM, ghi rõ confidence thấp và blocker.

## 20. Kotlin: thiết kế xử lý lỗi file thành kết quả có kiểu thay vì crash

Với system picker, app có thể bị mất quyền đối với URI theo chính sách grant/provider. Một **Repository adapter** nên phân biệt:
- `FileNotFoundException`: file/grant/resource không còn, cho người dùng chọn lại hoặc xử lý đã import.
- `SecurityException`: permission/grant không còn hiệu lực, không thử đọc lại vô hạn.
- `IOException`: lỗi đọc I/O/thiếu bộ nhớ, cần phục hồi hoặc lưu nháp mà không làm mất dữ liệu.
- `CancellationException`: hủy theo scope/logout, **phải tiếp tục lan truyền** thay vì quy thành lỗi người dùng.
- Lỗi lập trình không dự kiến: để crash reporting/triage hoặc xử lý ở boundary policy có chủ đích, không bắt `Throwable` tùy tiện.

### 20.1. Port nguồn file cho unit test (không phụ thuộc Android Context)

~~~kotlin
import java.io.FileNotFoundException
import java.io.IOException
import kotlinx.coroutines.CancellationException

interface ProofBytesSource {
    @Throws(IOException::class, SecurityException::class)
    suspend fun read(proofId: String): ByteArray
}

sealed interface ProofReadResult {
    data class Loaded(val bytes: ByteArray) : ProofReadResult
    data object Missing : ProofReadResult
    data object AccessRevoked : ProofReadResult
    data object IOFailed : ProofReadResult
}

class ProofReadRepository(
    private val source: ProofBytesSource
) {
    suspend fun load(proofId: String): ProofReadResult {
        require(proofId.isNotBlank())
        return try {
            ProofReadResult.Loaded(source.read(proofId))
        } catch (error: CancellationException) {
            throw error
        } catch (error: SecurityException) {
            ProofReadResult.AccessRevoked
        } catch (error: FileNotFoundException) {
            ProofReadResult.Missing
        } catch (error: IOException) {
            ProofReadResult.IOFailed
        }
    }
}
~~~

Mã dùng `data object` (Kotlin version hỗ trợ) và là **ví dụ domain/service port**, không tự tương tác ContentResolver hay đảm bảo file đủ bền. Cần thêm size limit/streaming/owned internal copy/transaction để xử lý ảnh 18 MiB, không nhất thiết đọc toàn bộ vào RAM bằng `ByteArray` trong production. **Đừng** dùng việc bắt FileNotFound để lén trả nội dung A cho B: authorization/account scope phải kiểm ở tầng repository/backend **trước khi mở file**.

### 20.2. JUnit: tái hiện FileNotFound rồi kiểm error mapping

~~~kotlin
import java.io.FileNotFoundException
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ProofReadRepositoryTest {

    @Test fun revokedUriBecomesRecoverableMissingState() = runTest {
        val source = object : ProofBytesSource {
            override suspend fun read(proofId: String): ByteArray {
                throw FileNotFoundException("Fixture URI expired")
            }
        }

        val actual = ProofReadRepository(source).load("proof-73")
        assertEquals(ProofReadResult.Missing, actual)
    }

    @Test fun successReturnsExpectedBytes() = runTest {
        val content = byteArrayOf(0x01, 0x02, 0x03)
        val source = object : ProofBytesSource {
            override suspend fun read(proofId: String): ByteArray {
                return content
            }
        }

        val actual = ProofReadRepository(source).load("proof-73")
        assertTrue(actual is ProofReadResult.Loaded)
        val loaded = actual as ProofReadResult.Loaded
        assertTrue(content.contentEquals(loaded.bytes))
    }
}
~~~

**Kiểm thử có ý nghĩa:** fake throw tại đúng boundary giúp xác nhận repository không làm crash UI vì expected error; **không có nghĩa đã kiểm Android Photo Picker grant thật**. Phải có instrumentation/device tests về URI grant/revoke/import staging và process death. Khi test quyền riêng tư, cần repository owner check/DB query bằng A/B fixtures, không chỉ FileNotFound.

## 21. Swift: từ trap/force unwrap sang error handling rõ điều kiện

Trên iOS, một `fatalError`, `preconditionFailure` hay force unwrap của optional nil có thể gây trap/crash thay vì trả một `Error` bình thường. Ví dụ **anti-pattern**:

~~~swift
import Foundation

struct ProofMetadata {
    let id: String
    let localFileURL: URL?
}

func loadProofUnsafely(_ item: ProofMetadata) -> Data {
    // Không nên: nếu fileURL nil, app sẽ trap.
    return try! Data(contentsOf: item.localFileURL!)
}
~~~

Một `Thread 0 Crashed: ProofPreviewView.renderSelectedPhoto` có thể trỏ tới đoạn như vậy, nhưng **source phải đối chiếu đúng dSYM/commit**. Không thay toàn bộ `try!` bằng `try?` rồi trả empty Data khiến UI báo “upload đã thành công”; đó cũng là lỗi nghiệp vụ.

### 21.1. Tạo kiểu lỗi và tách quyền sở hữu

~~~swift
import Foundation

struct AccountProof {
    let ownerAccount: String
    let id: String
    let localURL: URL?
}

enum ProofLoadError: Error, Equatable {
    case unauthorized
    case missingLocalCopy
    case unreadable
}

protocol ProofFileReading {
    func read(from url: URL) throws -> Data
}

struct LocalProofLoader {
    let files: any ProofFileReading

    func load(
        _ proof: AccountProof,
        for account: String
    ) throws -> Data {
        guard proof.ownerAccount == account else {
            throw ProofLoadError.unauthorized
        }
        guard let url = proof.localURL else {
            throw ProofLoadError.missingLocalCopy
        }
        do {
            return try files.read(from: url)
        } catch {
            throw ProofLoadError.unreadable
        }
    }
}
~~~

Trong production, **kiểm chủ sở hữu ở backend vẫn bắt buộc**; một client kiểm `ownerAccount` chỉ phòng local/UI leak, không đảm bảo attacker không gọi API cho đơn khác. Error mapping trong ví dụ bỏ chi tiết error OS để public UX không lộ path; trong diagnostic nội bộ có thể giữ cause bằng `NSError`/error chaining/log đã ẩn danh tùy thiết kế, **không log raw file path/ảnh thật**.

### 21.2. XCTest: force nil trở thành trạng thái phục hồi

~~~swift
import Foundation
import XCTest

struct FakeFiles: ProofFileReading {
    let contents: Data

    func read(from url: URL) throws -> Data {
        contents
    }
}

final class LocalProofLoaderTests: XCTestCase {
    func testMissingURLDoesNotTrap() {
        let loader = LocalProofLoader(
            files: FakeFiles(contents: Data([1, 2]))
        )
        let proof = AccountProof(
            ownerAccount: "A",
            id: "proof-73",
            localURL: nil
        )

        XCTAssertThrowsError(
            try loader.load(proof, for: "A")
        ) { error in
            XCTAssertEqual(
                error as? ProofLoadError,
                .missingLocalCopy
            )
        }
    }

    func testAccountBIsNotAllowedToReadAProof() {
        let loader = LocalProofLoader(
            files: FakeFiles(contents: Data([1, 2]))
        )
        let proof = AccountProof(
            ownerAccount: "A",
            id: "proof-73",
            localURL: URL(fileURLWithPath: "/test/proof")
        )

        XCTAssertThrowsError(
            try loader.load(proof, for: "B")
        ) { error in
            XCTAssertEqual(
                error as? ProofLoadError,
                .unauthorized
            )
        }
    }
}
~~~

Đây là **unit test chính sách**, chưa chạy thật trên iPhone/Xcode và không kiểm `URLSession`, Keychain, Data Protection, Photo Picker hoặc backend 403. Nhưng nó bảo vệ hai bất biến **không crash khi thiếu local URL** và **B không được đọc proof A** — cần kết hợp iOS physical/background tests và authorization integration.

## 22. Nguyên nhân không nằm trong frame cuối: concurrency, dữ liệu và lifecycle

### 22.1. Trường hợp 1: crash ở list index nhưng lỗi nằm tại thay đổi dữ liệu

~~~text
IndexOutOfBoundsException: Index 5 out of bounds for length 3
    at example.delivery.ui.OrderAdapter.bind(OrderAdapter.kt:74)
    at androidx.recyclerview.widget.RecyclerView...
~~~

**Throw site** là index 5, list hiện có 3 phần tử. Root cause có thể là:
- adapter dùng position cũ từ callback sau khi list mới được submit;
- mutation không cùng main thread/dispatcher;
- stable ID/diff/selection stale;
- test fixture gửi record count khác;
- upstream query/permission làm danh sách rút ngắn.

**Sửa đúng** phải xác định tại sao position không hợp lệ, không chỉ `if(index < list.size)` rồi lặng lẽ bỏ row. Một guard có thể cần để không crash, nhưng regression test vẫn phải kiểm selection đúng sau list update.

### 22.2. Trường hợp 2: crash SQLite ở transaction nhưng lỗi nằm ở retry

~~~text
SQLiteConstraintException: UNIQUE constraint failed: receipts.operation_id
    at example.delivery.db.ReceiptDao.insert(ReceiptDao.kt:61)
    at example.delivery.sync.ReceiptReconciler.apply(ReceiptReconciler.kt:97)
~~~

Giả thuyết:
- client insert cùng receipt khi ACK mất và WorkManager retry;
- backend trả duplicate events thật;
- idempotency key sai/đổi mỗi lần retry;
- test setup dùng chung DB giữa attempts.

Nếu nghiệp vụ cho phép **same event được replay**, nên dùng idempotent insert/upsert/CAS đúng database contract; **không drop mọi UNIQUE exception** mà không kiểm payload/account consistency. Backend cũng cần enforce receipt uniqueness/authorization. Test đồng thời 3 retries với cùng `op-73`, assert **một receipt BB-73**, không phải ba.

### 22.3. Trường hợp 3: app kết thúc sau khi OS thu hồi process

Android background process có thể bị OS kill mà **không có FATAL EXCEPTION**; iOS Jetsam tương tự có thể không có crashed thread stack. Nếu user mở lại app và chứng từ biến mất, cần kiểm staged file/DB/outbox transaction, không chờ “crash stack” không tồn tại. Một bug **mất dữ liệu** có thể nghiêm trọng hơn crash nhưng không có exception report.

### 22.4. Trường hợp 4: lộ dữ liệu A/B nhưng không crash

Nếu A logout, B login và ảnh chứng từ A còn trên màn B, đó là **privacy incident**, dù mọi stack đều bình thường. Cần:
- account/tenant-scoped cache query và file storage;
- session epoch fencing cho callbacks và navigation;
- server-side auth/403 cho order 73 dưới token B;
- breadcrumbs/redacted state transition logs;
- screen/device tests kiểm UI thực và cleanup.

**Đừng xem crash-free rate 99,99% là bằng chứng quyền riêng tư đúng.**

## 23. Từ stack trace tới regression test: định nghĩa oracle trước khi sửa

Từng giả thuyết cần một test **được kỳ vọng FAIL trước fix** và **PASS sau fix** trong cùng điều kiện hợp lệ, cùng với test bảo vệ những tình huống không liên quan:

| Trace/triệu chứng | Oracle regression | Tầng test |
| --- | --- | --- |
| `FileNotFound` sau picker URI revoked | UI hiện “Chọn lại ảnh”/owned-copy safe, không crash | Kotlin fake + Android device |
| Swift optional nil trap | Throw typed missing state, no force unwrap | Swift XCTest + iOS UI |
| R8 reflection crash release-only | Signed minified RC chạy path đó, mapping retained | Android release instrumentation |
| iOS dSYM missing | Symbolication pipeline trả đúng tên hàm/build UUID | Release engineering pipeline |
| SQLite duplicate operation | Một receipt, không đổi owner/token khi retry | DB/backend integration |
| ANR main thread blocking | Main thread không chờ network/DB sync, UI responsive | Android instrumentation/profile |
| Native camera SIGSEGV | Real camera input/codec và memory lifetime safe | Physical/NDK instrumentation |
| A callback sau B login | UI B không hiển thị proof/đơn A | Unit state machine + Android/iOS physical |
| iOS jetsam/OS process death | Reopen vẫn còn durable staged proof/outbox | iOS physical/lifecycle |
| 403 unauthorized deep link | UI không mở cached screen trước auth | Navigation/backend E2E |
| Swift task error sau logout | Error owner A không mutate state B | Swift async unit + multi-scene integration |
| Background URLSession callback duplication | Idempotent reconciliation, owned file intact | iOS integration/backend |

**Không bắt đầu bằng “tăng timeout” nếu trace/ANR chứng minh app đang deadlock**. Và không chỉ thay test để khỏi throw mà bỏ qua dữ liệu bị hỏng. Một sửa chữa đúng phải bảo vệ **invariant nghiệp vụ**, chứ không chỉ làm crash reporter giảm đếm.

### 23.1. Bảng điều tra issue mẫu

~~~yaml
# Fixture issue record, không phải tệp đã được tạo.
issueId: "DBG-001"
appBuild: "delivery-2.4.0-rc2"
platform: "Android"
os: "Android 16 API 36"
device: "A-36P physical (fixture)"
trigger: "Open offline proof after process restart"
symptom: "FATAL EXCEPTION main"
exception: "IllegalStateException"
nestedCause: "FileNotFoundException"
suspectedRoot: "temporary URI grant no longer valid"
confidence: "suspected"
sourceCandidate: "ProofFileSource.kt:41"
entryPath: "ProofScreen -> ViewModel -> Repository -> ContentResolver"
owner: "mobile-platform"
nextExperiment: "revoke picker URI permission and reopen after restart"
privacyHypothesisSeparate: "B may navigate to A order 73"
evidence: "artifact://fixture/redacted-trace"
status: "INVESTIGATING"
~~~

Không dùng `confidence: confirmed` nếu chưa chạy thử revoke/grant. Không công bố raw URI hoặc ảnh A trong incident ticket. Một source line candidate vẫn phải gắn **versioned code** và **correct retrace artifact**.

## 24. Quy trình triage đa nhóm, mức độ nghiêm trọng và thông tin riêng tư

### 24.1. Phân nhóm severity không dựa chỉ vào số crash

| Loại | Tác động | Ưu tiên giả định |
| --- | --- | --- |
| B xem proof A/đơn 73 khi không có quyền | Rò thông tin nhạy cảm | **P0** |
| Mất file staged sau OS terminate, không thể khôi phục | Mất dữ liệu nghiệp vụ | **P0** |
| Server tạo hai receipt cho cùng operation | Duplicate side effect | **P0** |
| App crash khi user chọn ảnh đã revoke, có fallback nhưng fail | Tính năng chính hỏng | P1, có thể P0 theo sản phẩm |
| ANR trên màn nộp chứng từ với nguy cơ người dùng gửi lại | Hỏng luồng cốt lõi | P1/P0 theo tác động |
| Optional UI animation crash trên một build/test fixture | Chức năng phụ | P2 hoặc cao hơn theo ảnh hưởng |
| Thiếu mapping/dSYM dù app có crash | Không chẩn đoán được chính xác | Release/ops issue |
| Cloud device crash trước app start | Infra inconclusive | Owner lab, không tự APP_DEFECT |

**P0/P1/P2 là ví dụ chính sách Delivery**, không phải thang chuẩn do Android/Apple ban hành. Release gate có thể đặt thêm severity của lĩnh vực tài chính/sức khỏe/pháp lý. Một **privacy bug không crash** không được hạ thành P2 chỉ vì không có exception stack.

### 24.2. Bằng chứng tối thiểu để giao đúng chủ sở hữu

- **Android engineer:** logcat exception/cause, ANR/native tombstone nếu có, device/API, app variant, mapping, source line.
- **iOS engineer:** `.ips`, exception/termination, crashed thread, UUID/dSYM, iOS/SoC, Xcode archive.
- **Backend engineer:** HTTP status, request ID, auth tenant/owner, idempotency key, receipt count, DB constraint traces.
- **QA:** reproducible Given/When/Then, account A/B fixtures, OS/permission/network lifecycle, failed vs passed builds.
- **Security/privacy:** xác nhận có dữ liệu hiển thị/truy cập sai thật, containment, customer exposure theo chính sách và không lan truyền PII qua logs.
- **Release owner:** signed build identity, blocker/waiver policy, rollback/monitoring.

### 24.3. Quy tắc redaction

1. Không log bearer/refresh tokens, cookies, passwords, payment tokens hoặc APNs/FCM credentials.
2. Không log raw path đến ảnh chứa dữ liệu khách, raw `content://...` nếu chứa stable identifiers.
3. Dùng `operationId` synthetic hoặc opaque correlation ID, không dùng tên/số điện thoại/địa chỉ thật.
4. Thu stack/tombstone có thể chứa địa chỉ bộ nhớ, bundle identifiers, file paths: lưu access-controlled, retention rõ và review trước khi chia sẻ.
5. Crash/ANR reports từ thiết bị có thể gồm thông tin app khác/system; không đẩy nguyên bugreport lên issue public.
6. Phân biệt server error telemetry có thể chứa request parameters; dùng mã trạng thái/hash đã được phép, hạn chế data collection.
7. Cảnh báo nếu SDK crash reporting tự đính kèm screenshots/breadcrumbs chứa nội dung người dùng.
8. Mỗi link evidence có owner, build, ngày và chính sách xóa; không lưu vô hạn chỉ để debug.

## 25. Gom nhóm crash, so sánh hai build và kiểm lại đường dẫn gây lỗi

Công cụ crash reporting thường gom nhiều events thành **issue/crash group** theo exception class, stack top hoặc signature đã xử lý. Điều này giúp theo dõi hồi quy, nhưng group **không đồng nghĩa mọi sự cố cùng nguyên nhân**, và hai groups khác nhau có thể có cùng bug.

### 25.1. Một signature có thể che nhiều điều kiện

~~~text
Group: java.lang.IllegalStateException @ ProofRepository.loadProof
event 1: FileNotFoundException -> URI permission revoked
event 2: IOException -> disk full while staging
event 3: SecurityException -> user removed photo access
~~~

Nếu dashboard chỉ group theo `IllegalStateException @ loadProof`, cả ba có vẻ giống nhau, nhưng **cách sửa/UX khác**:
- file không có/URI mất quyền: cho chọn lại, import owned copy và xử lý grant lifetime;
- storage full: rollback staging, bảo toàn ảnh gốc, hiển thị dung lượng;
- permission revoked: kiểm quyền hiện tại, không tự đọc trái phép.

Ngược lại một bug `SessionStore.currentAccount` sai có thể crash tại `ProofRepository` trên Android, tại `ProofPreviewView` trên iOS hoặc **không crash mà leak**. Muốn kết luận cùng root cause, phải so **owner/epoch/request timeline** và tái hiện.

### 25.2. So sánh trước/sau patch không được dựa mỗi số crash

- **Khối lượng sử dụng** thay đổi: crash count giảm nhưng số sessions giảm 90% thì chưa chắc tốt hơn.
- **Build/OS mix** khác nhau: một crash chỉ xuất hiện trên Android API36 target36 hoặc iPad multi-scene.
- **Symbols** khác mapping/dSYM: nếu mapping sai, group có thể đổi dù bug không đổi.
- **Telemetry sampling/cửa sổ** khác: crash-free users/sessions cần cùng mẫu số và định nghĩa.
- **Signed release vs debug** có R8, entitlement, background policy và optimizer khác.
- **Feature flags/rollout** thay đổi đường đi; phải so cohort có cùng feature state.
- **Quyền riêng tư** không thể đánh giá chỉ từ crash count.

**Dữ liệu thiếu:** báo `unknown/inconclusive`, không tự gắn “FIXED”. Khi có bug bảo mật/mất dữ liệu P0, cần test chức năng với log đã ẩn danh và backend assertions trước khi release gate mở.

## 26. Ma trận 48 tình huống đọc stack trace và chẩn đoán đường gây lỗi

Các test cases sau là **bài tập/tiêu chí cần kiểm**, **không phải kết quả thực thi**. Dữ liệu Delivery cố định khi liên quan: A/`org-1` được quyền đơn73 và proof `proof-73` dung lượng 18 MiB; B/`org-2` chỉ đơn91, A epoch7 → B epoch8; `op-73` nhận tối đa một receipt `BB-73`. Trong từng case, học viên cần xác định: **loại evidence**, **throw/crashed frame**, **đường gọi/điều kiện**, **giả thuyết và cách xác nhận**. Trường hợp không đủ bằng chứng phải được ghi `UNKNOWN` chứ không bịa root cause.

| ID | Dữ kiện trace/tình huống | Phân loại và hướng điều tra |
| --- | --- | --- |
| **ST-01** | `FATAL EXCEPTION: main` + `NullPointerException` app frame | JVM crash, đọc frame app, null source và caller |
| **ST-02** | `IllegalStateException` wrap `FileNotFoundException` | Theo `Caused by` tới nguồn URI/file, kiểm grant/lifetime |
| **ST-03** | `Suppressed IOException` ở `close`, cause ENOSPC khi `write` | Phân biệt lỗi cleanup với lỗi write chính, rollback |
| **ST-04** | Stack Java có `... 3 more` | Các suffix common frames đã rút gọn, không bịa thiếu |
| **ST-05** | `at AndroidX ClickableNode` rồi `ProofScreen` | Call path bắt đầu từ UI callback, không mặc định lỗi Compose |
| **ST-06** | `at okhttp3.RealCall` và server 403 | Kiểm owner/authorization, không mặc định lỗi OkHttp |
| **ST-07** | `CompletionException` bọc HTTP timeout | Truy cause và retry policy theo contract |
| **ST-08** | Kotlin `invokeSuspend`/`BaseContinuationImpl.resumeWith` | Async boundary, cần operation/request breadcrumbs |
| **ST-09** | Background worker crash sau logout A→B | Kiểm session epoch/owner/cancellation, không chỉ thread |
| **ST-10** | Log `E Network` có stack nhưng process còn sống | Handled error, không mặc định crash |
| **ST-11** | `FATAL EXCEPTION` PID 6312, log tiếp PID 7110 | Phân biệt process cũ và process restart |
| **ST-12** | Android stack `a.b.c.a(SourceFile:12)` | Cần mapping release đúng build và retrace |
| **ST-13** | Mapping lấy từ `rc3` cho crash `rc2` | INVALID symbols; truy đúng `rc2` archive |
| **ST-14** | Frame R8 retraced nhưng inlining làm nhiều source frames | Đối chiếu optimization/source, không chọn dòng tùy ý |
| **ST-15** | App debug pass, signed release R8 crash | Test signed/minified variant và keep rules/reflection |
| **ST-16** | ANR `Input dispatching timed out` | Thread dump/profiler, không đi tìm NPE |
| **ST-17** | ANR main `BLOCKED` tại monitor | Tìm lock owner/wait graph thay vì chỉ sửa top frame |
| **ST-18** | ANR main `RUNNABLE` và DB/network sync | Kiểm blocking work/CPU/StrictMode |
| **ST-19** | `Fatal signal 11 SIGSEGV` và `libcamera.so` | Native tombstone/symbols/ABI/ownership |
| **ST-20** | `SIGABRT` tại `libc.so!abort` | Tìm assert/abort message và native caller trước đó |
| **ST-21** | Tombstone không có Java frames | Dùng NDK/native symbols, không ép JVM stack |
| **ST-22** | Native `.so` symbols từ build khác | INVALID symbolication, cần matching Build ID |
| **ST-23** | Android OS kill background app không `FATAL` | Xem process/lifecycle/memory, không bịa crash stack |
| **ST-24** | Callback A epoch7 tới B epoch8, UI chưa crash | Privacy defect nếu B thấy A, cần UI/backend evidence |
| **ST-25** | iOS `.ips` `EXC_BREAKPOINT (SIGTRAP)` | Đọc crashed thread/source, kiểm force unwrap/fatalError |
| **ST-26** | iOS `EXC_BAD_ACCESS` ở unsafe buffer | Memory lifetime/bridging, không mặc định nil optional |
| **ST-27** | iOS `SIGABRT` có `Last Exception Backtrace` | Đọc Obj-C exception throw path nếu có |
| **ST-28** | iOS crash report có `Triggered by Thread: 8` | Đọc thread8 trước, sau đó các threads khác |
| **ST-29** | Binary Images UUID khác dSYM UUID | Không nhận file/line, tìm đúng archive |
| **ST-30** | iOS chỉ có raw hexadecimal addresses | Symbolication incomplete, chưa gán source line |
| **ST-31** | TestFlight `.ips` đã fully symbolicated | Đọc exception + app frames + state, không chỉ dòng 0 |
| **ST-32** | iOS watchdog termination khi launch | Kiểm termination reason/main thread, launch budget |
| **ST-33** | iOS Jetsam event, không có crash backtrace | Memory pressure report, file state, profile |
| **ST-34** | Swift `Task` callback sau logout | Actor/session owner/epoch qua async timeline |
| **ST-35** | UIKit `sendAction` dưới app `showProof` frame | UIKit dispatch không tự là bug UIKit |
| **ST-36** | Swift force unwrap `localURL!` nil | Sửa typed error/fallback, XCTest no-trap |
| **ST-37** | Swift `try! Data(contentsOf:)` với missing file | Không chỉ thay bằng `try?` và báo success |
| **ST-38** | iOS `URLSession` error khi app background | Phân biệt handled transfer error/OS force-quit/crash |
| **ST-39** | Flutter/Dart AOT frame + Android JNI crash | Cần symbols Dart và native tương ứng, tách layer |
| **ST-40** | React Native JS redbox + native EXC_BAD_ACCESS | JS source map không thay dSYM/native symbols |
| **ST-41** | RecyclerView `IndexOutOfBoundsException` | Kiểm stale adapter position, diff/list mutation |
| **ST-42** | Room `SQLiteConstraintException` receipt key | Kiểm duplicate replay/idempotent upsert và backend |
| **ST-43** | FileNotFound sau photo picker URI revoke | Reproduce OS grant/restart, copy owned file khi phù hợp |
| **ST-44** | Ảnh A hiện ở UI B, không crash | P0 privacy, authorization và screenshot/state evidence |
| **ST-45** | Two crash events same top wrapper, causes khác | Split triage: URI missing vs disk full |
| **ST-46** | Device lab boot fail trước app launch | Infra inconclusive, không biến thành app crash |
| **ST-47** | Crashlytics group biến mất sau update mapping | Kiểm grouping/build/telemetry; không tuyên bố fixed |
| **ST-48** | Fix trên rc3, test old rc2 vẫn fail | Build-bound evidence; regression trên rc3 và signed release |

### 26.1. Những ca phải phân biệt root cause và điểm văng

ST-02/ST-03/ST-06/ST-08/ST-09/ST-16–20/ST-32–34/ST-41–45 đặc biệt cần **đường đi sự kiện**, không chỉ chọn frame thứ nhất. Một `FileNotFoundException` có thể do file không tồn tại, provider không còn grant hoặc app cố dùng URI sau restart; exception type chỉ thu hẹp giả thuyết. Tương tự `EXC_BAD_ACCESS` có thể đến từ memory ownership, unsafe pointer hoặc third-party library; không kết luận “Swift optional nil” nếu chưa có bằng chứng.

### 26.2. Những ca thiếu symbols không phải FAIL của app?

ST-12/13/22/29/30 nhấn mạnh **khả năng chẩn đoán**; thiếu mapping/dSYM là issue release engineering/observability và khiến phân tích source line **chưa đủ**. Điều đó **không tự chứng minh app có bug hay không có bug**. Giữ crash event và yêu cầu đúng artifact, không lấy mapping/dSYM khác build để “đủ báo cáo”.

### 26.3. Các ca cần chạy trên thiết bị thật

- Native camera/codec/OS permissions (ST-19/21/43) có thể cần physical devices/camera thật.
- ANR/watchdog/jetsam (ST-16–18/ST-32–33) cần profiler/OS/device reports phù hợp; unit test không tạo jetsam evidence.
- A/B privacy (ST-24/44) cần unit state test **và** Android/iOS integration/backend authorization.
- Kotlin/Swift typed error adapters (ST-02/36/37) có thể kiểm bằng JVM/XCTest, nhưng không thay OS URI grant/iOS container tests.
- Signed release R8/dSYM (ST-12–15/ST-29–31/ST-48) bắt buộc gắn đúng distributed artifact.
- Infra failure (ST-46) ghi `BLOCKED/INCONCLUSIVE`; không tô PASS hay FAIL app khi test chưa bắt đầu.

## 27. Thực hành: đọc sáu bộ dấu vết giả định của Delivery

Mỗi bộ dấu vết **độc lập**, dùng cùng quy ước dữ liệu nếu không được thay. App Android fixture `minSdk=26`, `targetSdk=36`, thiết bị `A-36P` là Android 16/API36 physical; iOS fixture deployment từ iOS17, thiết bị `I-26` là iPhone physical chạy iOS26. Đây là **mô hình để đọc log**, không tuyên bố đã chạy trên kho thiết bị nào.

### 27.1. Hồ sơ A — Android exception bọc lỗi file

~~~text
FATAL EXCEPTION: main
Process: example.delivery, PID: 6312
java.lang.IllegalStateException: Cannot load proof order=73
    at example.delivery.data.ProofRepository.load(ProofRepository.kt:92)
    at example.delivery.ui.ProofViewModel.open(ProofViewModel.kt:57)
    at example.delivery.ui.ProofScreenKt$ProofScreen$1.invoke(ProofScreen.kt:118)
Caused by: java.io.FileNotFoundException: content unavailable
    at example.delivery.files.ProofFileSource.open(ProofFileSource.kt:41)
    at example.delivery.data.ProofRepository.load(ProofRepository.kt:87)
    ... 2 more
~~~

**Biết thêm:** user đã chọn file qua Android Photo Picker; app chỉ lưu URI string, chưa có owned copy. Sau restart, user mở chứng từ. **Chưa biết** URI grant còn không, provider có xóa file không, user có đổi account không.

### 27.2. Hồ sơ B — Android ANR khi mở màn chính

~~~text
ANR in example.delivery
Reason: Input dispatching timed out
main Blocked:
    at java.lang.Object.wait(Native Method)
    at example.delivery.init.DatabaseReady.await(DatabaseReady.kt:52)
    at example.delivery.ui.MainActivity.onCreate(MainActivity.kt:77)
Worker-2 Waiting:
    at example.delivery.db.DbMigrator.perform(DbMigrator.kt:131)
~~~

**Biết thêm:** ANR chỉ thấy trên thiết bị RAM thấp có DB lớn; không có `FATAL EXCEPTION`. Chưa có lock owner graph/CPU trace để khẳng định deadlock.

### 27.3. Hồ sơ C — Android release obfuscated

~~~text
FATAL EXCEPTION: main
java.lang.ClassNotFoundException: a.b.c
    at d.e.f.a(SourceFile:12)
    at g.h.i.b(SourceFile:7)
    at android.app.ActivityThread.main(...)
Build versionCode: 420, variant: release
Available mapping: versionCode 421, variant: release
~~~

**Biết thêm:** debug RC cùng feature chạy, release versionCode420 crash. Mapping có sẵn **không cùng build**. Chưa có đúng `mapping.txt` hoặc test signed420 có source revision gắn kèm.

### 27.4. Hồ sơ D — iOS Swift trap

~~~text
Process: Delivery [802]
Version: 2.4.0 (420)
Exception Type: EXC_BREAKPOINT (SIGTRAP)
Triggered by Thread: 0

Thread 0 Crashed:
0   Delivery   ProofPreviewView.renderSelectedPhoto() + 144
1   Delivery   ProofScreenController.showProof(_:) + 92
2   Delivery   closure #1 in didTapOpen() + 52
3   UIKitCore  -[UIApplication sendAction:to:from:forEvent:] + 110

Binary Images:
Delivery arm64 UUID=ABCD-EXAMPLE-420
Available dSYM UUID=ABCD-EXAMPLE-421
~~~

**Biết thêm:** source của build420 có `item.localURL!` trong `renderSelectedPhoto`. dSYM hiện có chỉ là build421 (khác UUID), nên symbolicated frames ở ví dụ **chưa được xác nhận bằng artifact thực**.

### 27.5. Hồ sơ E — iOS memory termination không stack

~~~text
Diagnostic Type: Jetsam Event
Process: Delivery
Platform: iOS 26.x physical device
Memory pressure: high
No crashed thread backtrace in provided report
Last app breadcrumb: staging proof-73 (18874368 bytes)
~~~

**Biết thêm:** sau mở lại, file staging không có trong local DB; chưa xác minh app đã commit file/metadata trước khi OS kill hay chỉ mới bắt đầu viết.

### 27.6. Hồ sơ F — lỗi dữ liệu không crash

~~~text
10:00:00.000 account=A epoch=7 upload op-73 order=73
10:00:00.700 A logs out, session invalidated
10:00:00.900 account=B epoch=8 login
10:00:01.200 callback op-73 owner=A epoch=7 status=200
10:00:01.205 UI B renders cached proof-73
Backend probe B->GET /orders/73: HTTP 403
Crash count for this scenario: 0
~~~

**Biết thêm:** B không có quyền order73; UI vẫn render proof A từ cache dù backend đã từ chối. Đây là lỗi nghiệp vụ/quyền riêng tư dù không có crash trace.

## 28. Bài tập phân tích đường gây lỗi, đáp án và rubric

### 28.1. Dữ liệu dùng cho bài

Sáu hồ sơ A–F ở mục 27 **là sáu nhánh độc lập**; không suy rằng A, B, C, D, E, F xảy ra liên tiếp trên cùng thiết bị hoặc cùng phiên app. Thông tin chung khi cần:
- A/`org-1` được quyền đơn **73**, B/`org-2` chỉ quyền đơn **91**; session A epoch7, B epoch8.
- `proof-73` có kích thước **18 MiB = 18.874.368 byte**; `op-73` là một operation cần có **tối đa một** `BB-73`.
- Android crash release **versionCode 420**, mapping có sẵn chỉ dành cho **421**; iOS build **420**, dSYM có sẵn là build **421** và UUID khác.
- Mọi stack và log trong bài là fixture. Chưa có quyền hoặc bằng chứng đọc thiết bị/production thật; **không báo test PASS nếu chưa chạy**.

### 28.2. Hai mươi nhánh câu hỏi độc lập

| Nhánh | Đầu vào | Yêu cầu người học |
| --- | --- | --- |
| **P01 — Hồ sơ A** | `IllegalStateException` bao `FileNotFoundException` | Chọn throwable bọc, cause và frame gần nguyên nhân |
| **P02 — Hồ sơ A** | UI Compose → ViewModel → Repository → ContentResolver | Vẽ đường caller/throw theo thứ tự |
| **P03 — Hồ sơ A** | URI chỉ lưu string sau Photo Picker và restart | Nêu hai giả thuyết có thể gây FileNotFound |
| **P04 — Hồ sơ A** | Một log trước crash thấy B active | Có đủ kết luận lộ dữ liệu A/B không? Cần thêm gì? |
| **P05 — Hồ sơ B** | `ANR Input dispatching timed out` | Có phải `NullPointerException` hay `FATAL` không? |
| **P06 — Hồ sơ B** | Main đang chờ `DatabaseReady.await` | Cần evidence nào để phân biệt deadlock với I/O chậm? |
| **P07 — Hồ sơ C** | Stack `d.e.f.a(SourceFile:12)` và mapping build421 | Có được retrace build420 bằng mapping421 không? |
| **P08 — Hồ sơ C** | Debug pass, minified release fail | Nêu phép thử và artifact cần giữ |
| **P09 — Hồ sơ D** | `EXC_BREAKPOINT (SIGTRAP)`, Swift `localURL!` | Đây chắc chắn là nil trap không? |
| **P10 — Hồ sơ D** | dSYM UUID của build421 ≠ UUID report420 | Có được khẳng định chính xác line Swift không? |
| **P11 — Hồ sơ E** | iOS jetsam, không crashed thread backtrace | Có thể suy “dòng source gây OOM” không? |
| **P12 — Hồ sơ E** | proof 18 MiB, DB staging sau restart không có | Phép thử durability nào cần chạy? |
| **P13 — Hồ sơ F** | B thấy proof A nhưng crash count=0 | Phân loại hậu quả/severity và nguyên nhân cần điều tra |
| **P14 — Hồ sơ F** | Backend trả 403 B→order73 nhưng UI vẫn render | Backend 403 có chứng minh mobile đúng quyền chưa? |
| **P15 — Trace native** | `SIGSEGV` PC ở `libdeliveryimage.so` | Cần symbols kiểu gì, vì sao mapping R8 không đủ? |
| **P16 — Thread khác** | Kotlin `invokeSuspend` rồi worker callback | Vì sao không thấy `ProofScreen.onClick` trong stack? |
| **P17 — Cause chain** | `Suppressed close IOException`, `Caused by ENOSPC write` | Sửa/kiểm invariant nào trước? |
| **P18 — Grouping** | Hai events cùng `IllegalStateException`, causes khác | Có thể gộp và dùng một fix không? |
| **P19 — Regressions** | Fix file grant trên rc3 nhưng crash trace rc2 còn trên dashboard | Có thể dùng count cuối ngày để khẳng định fix chưa hiệu quả? |
| **P20 — Báo cáo release** | Six dossiers chưa chạy lại trên build patched | Những trạng thái và evidence nào được phép ghi? |

### 28.3. Nhiệm vụ triển khai tối thiểu

1. Phân tích cả sáu hồ sơ A–F thành **triệu chứng**, **evidence đã có**, **frame/hệ thống liên quan**, **hai giả thuyết** nếu còn chưa chắc và **bước tái hiện**.
2. Với A, tô màu riêng **wrapper line**, **cause line**, **caller path**, rồi viết unit test FakeProofSource ném `FileNotFoundException`.
3. Với B, đề xuất cách thu thread dump/CPU profiler và main-thread responsiveness test mà không giả định ANR luôn là deadlock.
4. Với C, thiết kế pipeline lưu mapping theo versionCode/variant/source SHA; mô tả kết quả nếu file mapping thiếu.
5. Với D, thiết kế pipeline lưu dSYM/UUID và dùng Xcode để symbolicate report; mô tả nếu UUID mismatch.
6. Với E, mô tả memory/DB/file staging evidence cần thu và test process death/low storage trên iOS thật.
7. Với F, tạo Android/iOS test A logout → B login → callback A tới và backend auth test B→73 trả 403; đừng chỉ assert không crash.
8. Với native sample, xác định symbol bundle và Build ID, chỉ ra cách phân biệt JNI ownership với codec bug.
9. Viết hai bảng issue riêng nếu vừa có **URI grant crash** vừa có **A/B privacy leak**, không dùng một fix để đóng cả hai.
10. Tạo báo cáo `GO/NO_GO` gắn build/OS/device và **NOT_RUN** cho những test chưa thực thi; viết tiêu chí chặn release khi P0.

### 28.4. Đáp án tự đối chiếu cho từng nhánh

| Nhánh | Hướng kết luận và bằng chứng cần bổ sung |
| --- | --- |
| **P01** | `IllegalStateException` là wrapper tại `ProofRepository.kt:92`; nested `FileNotFoundException` gần `ProofFileSource.kt:41` |
| **P02** | Tap UI → `ProofScreen` → `ProofViewModel` → `ProofRepository` → `ProofFileSource` → provider → exception wrap → uncaught main |
| **P03** | URI grant bị thu hồi/hết hiệu lực; hoặc file/provider không còn resource. Thử revoke/restart/owned copy |
| **P04** | **Chưa đủ**. Cần evidence B thực sự đọc/render A, backend auth, owner/epoch, screenshot/log đã redact |
| **P05** | **Không**. Đây là ANR, cần thread traces/Reason; không gán NPE nếu không có throwable |
| **P06** | Thread/lock owner graph, DB migration duration, disk I/O/CPU/profiler, multiple trace samples |
| **P07** | **Không**. Mapping421 có thể giải sai tên/dòng build420; truy mapping420 |
| **P08** | Chạy **signed minified release420**, capture mapping420, build SHA/variant và crash, thử fix+RC mới |
| **P09** | Chỉ là **giả thuyết phù hợp**, cần source/symbol đã khớp và reproduction nil/exception |
| **P10** | **Không**. UUID mismatch, cần đúng dSYM/archive420 rồi mới xác nhận file/line |
| **P11** | **Không**. Jetsam thường không có crashed thread backtrace; phân tích memory report và app state |
| **P12** | Stage file/metadata transaction, checksum **18.874.368 byte**, OS termination trước/sau commit, restart restore |
| **P13** | **P0 privacy** nếu B thực thấy proof A; tìm cache/scene/session fence, server authorization và local state |
| **P14** | **Không**. Backend đúng 403 nhưng mobile có thể render cache A trái phép; phải fix client privacy |
| **P15** | Native `.so` unstripped symbols/Build ID đúng build; R8 mapping chỉ áp cho JVM/bytecode obfuscation |
| **P16** | Async boundary làm mất sync caller trên stack; dùng request/operation/account breadcrumbs và coroutine scope |
| **P17** | Chính là `write ENOSPC`; bảo vệ bản gốc, rollback staging/DB, UX thiếu dung lượng; close error cũng điều tra |
| **P18** | Chưa thể dùng một fix; phân loại causes và thử riêng URI grant/disk full, tránh false grouping |
| **P19** | Không. rc2 crash vẫn được gửi/lưu; so cohort/build IDs, điều kiện tái hiện và regression trên rc3 |
| **P20** | `NOT_RUN/UNKNOWN/PENDING_SYMBOLS` cho evidence thiếu; chỉ PASS/FAIL có execution thật; P0 unresolved → **NO_GO** |

**Tiêu chí đạt:** phải phân biệt **throw site**, **framework frame** và **root-cause hypothesis**; không giải mã trace bằng mapping/dSYM khác build; không coi ANR/jetsam là NPE; không quên bug privacy A/B không crash; mỗi kết luận có cách phản chứng, trace/log an toàn và test hồi quy đúng tầng.

## 29. Lỗi thường gặp và checklist gỡ lỗi theo build thực

### 29.1. Những sai lầm làm phân tích lệch hướng

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đọc frame đầu tiên là “root cause” | Sửa symptom, bỏ input lỗi | Xem caller/cause chain và state |
| Bỏ `Caused by` sâu nhất | Không thấy I/O/permission/DB source | Đọc toàn bộ nested causes |
| Coi `Suppressed` là lỗi chính | Sửa `close` thay vì `write` | Phân biệt primary/copy errors |
| `... 3 more` là ba frames mất hoàn toàn | Hiểu sai Java trace | Nhận diện suffix compression |
| Thấy AndroidX/OkHttp trên stack ⇒ bug thư viện | Đổ lỗi sai chủ sở hữu | Khoanh app-owned frame và contract |
| Dùng mapping của build gần nhất | Line/class giả | Match versionCode/variant/mapping |
| Dùng dSYM cùng tên nhưng UUID khác | False symbolication | Match UUID/arch/archive |
| Không giữ R8 mapping per release | Không thể retrace crash cũ | Archive build-specific symbols |
| Crash trên release được test bằng debug rồi đóng | Bỏ qua R8/signing/optimizer | Signed RC regression |
| Stack Kotlin `resumeWith` bị coi là nơi gốc | Bỏ event trước suspend | Correlated async logs |
| Swift `EXC_BREAKPOINT` ⇒ chắc force unwrap nil | Suy diễn trap cause | Symbolicate+reproduce+source |
| iOS Jetsam không có stack ⇒ app không có lỗi | Bỏ mất dữ liệu/OOM | Memory+staging evidence |
| ANR ⇒ tăng timeout là xong | Che blocking main/thread | Thread/CPU/lock analysis |
| Native SIGSEGV ⇒ bug libc | Quên ownership/unsafe pointer | Native symbols và input lifetime |
| Log một `IOException` đã catch ⇒ app crash | Sai crash metrics | Verify process exit/uncaught |
| Dùng `Thread.sleep` để tái hiện race | Flaky và không test đúng ordering | Fake scheduler/barriers |
| Không lưu request/account epoch | Không nối callback với user action | Opaque correlation IDs |
| App process restart, gộp PID cũ/mới | Sai timeline | Gắn process launch ID |
| Dùng source HEAD để đọc crash release cũ | Sai line number | Checkout exact source revision |
| Chỉ lưu screenshot mà không log exception | Không đủ cause chain | Redacted full trace + build |
| Chỉ lưu trace mà không có repro steps | Không xác định điều kiện | Given/When/Then + device |
| Log raw `content://` chứa stable ID | Rò dữ liệu riêng tư | Redact URI/path |
| Tải bugreport device công khai | Lộ identifiers/app data | Secure evidence vault |
| Chỉ đếm crash, bỏ privacy leak không crash | Bỏ incident P0 | Business invariants + UI/backend |
| Thấy HTTP 403 rồi báo network bug | Sai auth analysis | Kiểm token/account ownership |
| Nuốt mọi exception ở UI | Che data corruption/cancellation | Typed recovery + domain tests |
| `try?` Swift trả empty data nhưng UI báo success | False success | Explicit error state |
| Mapping symbolized một frame ⇒ mọi frame chính xác | Partial symbolication | Verify entire report confidence |
| Hai crash cùng top stack ⇒ chung cause | False grouping | Check nested cause/state/conditions |
| Rerun xanh ⇒ lỗi đã sửa | Che intermittent race | First failure preserved + regression |

### 29.2. Checklist trước khi gắn “root cause confirmed”

- [ ] Bản báo cáo ghi rõ Android/iOS version, OS build/patch, OEM/model, device physical/simulator.
- [ ] Có app versionCode/build number, variant, signed release/debug và source revision.
- [ ] Phân biệt crash JVM, native, ANR, iOS watchdog, Jetsam và handled error.
- [ ] Android đã đọc exception header, type/message, frame, `Caused by`, `Suppressed` và PID/TID.
- [ ] iOS đã đọc `Exception Type`, `Termination Reason`, crashed thread, other threads và Binary Images.
- [ ] Crash release obfuscated đã retrace bằng **mapping đúng build** hoặc đánh dấu pending.
- [ ] iOS frames đã symbolicate bằng **dSYM UUID đúng binary** hoặc đánh dấu pending.
- [ ] Native .so được giải bằng native symbols/Build ID đúng, không dùng R8 mapping thay.
- [ ] Đã khoanh frame app-owned và **call path entry→throw** hoặc async timeline.
- [ ] Không xem framework frame/last line là root cause khi thiếu data flow.
- [ ] Nếu có async/coroutine/actor, đã dùng operation/request/session correlation.
- [ ] Đã kiểm state DB/file/cache, owner/tenant, session epoch, permission/grant và network.
- [ ] Có ít nhất một thí nghiệm phân biệt nguyên nhân cạnh tranh.
- [ ] Lỗi đã reproduced trên cấu hình hợp lệ, hoặc báo rõ chưa reproduced và confidence.
- [ ] Có test fail-before/pass-after hoặc phát hiện đúng invariant, không chỉ “không crash”.
- [ ] Có test backend authorization/idempotency khi liên quan account hoặc duplicate receipt.
- [ ] Có physical device/OS tests khi camera/permission/ANR/OS termination là yếu tố.
- [ ] Khi app không crash nhưng mất dữ liệu/leak, đã tạo incident và severity riêng.
- [ ] Logs, stack, breadcrumbs và screenshots không chứa token/PII/raw ảnh thực.
- [ ] Mọi attempts/gaps/infra blockers đã ghi trung thực, không chỉnh last verdict thành PASS.
- [ ] Regression gắn đúng signed patched build và mapping/dSYM artifact.
- [ ] Quy trình phát hành có owner/go-no-go, telemetry rollout/rollback plan.
- [ ] Bài biên soạn **chưa chạy STEP6 QA/refactor học thuật**; không đánh dấu nội dung là “đã test trên thiết bị” nếu chưa thực thi.

### 29.3. Mẫu issue chuẩn để người tiếp nhận có thể hành động

~~~text
ISSUE: DBG-001 (fixture)
TITLE: Offline proof crashes after app restart on Android
OBSERVED: AndroidRuntime FATAL EXCEPTION main
BUILD: delivery-2.4.0-rc2; exact source SHA/mapping: TO_VERIFY
PLATFORM: Android API36 physical A-36P (fixture)
EXCEPTION CHAIN:
  IllegalStateException @ ProofRepository.kt:92
  Caused by FileNotFoundException @ ProofFileSource.kt:41
ENTRY PATH:
  Tap proof -> ViewModel -> Repository -> ContentResolver
STATE:
  owner A / order73 / proof-73
  URI type: temporary picker grant (hypothesis)
  account B involvement: NOT_CONFIRMED
HYPOTHESIS:
  URI grant invalid after restart
COUNTER-HYPOTHESIS:
  provider resource deleted / wrong URI metadata
NEXT ACTION:
  reproduce with revoked grant & owned local-copy comparison
P0 PRIVACY CHECK:
  backend B->73 HTTP403; verify UI B never renders A
EVIDENCE:
  redacted full stack, process ID, source build, device metadata
REGRESSION:
  JVM typed result + Android real URI/OS restart + A/B isolation
VERDICT:
  INVESTIGATING; NOT_YET_FIXED; NO_FAKE_PASS
~~~

Mẫu không tự kết luận B có quyền sai khi chỉ biết FileNotFound. Nếu investigation phát hiện hai vấn đề, lập hai records và link correlation, không dùng một fix để đóng cả hai.

## 30. Tài liệu chính thức, câu hỏi ôn tập và kết luận

### 30.1. Android: Logcat, crash, ANR, R8 và native

- Android — [View logs with Logcat](https://developer.android.com/studio/debug/logcat): cấu trúc log, priority, PID/TID và stack trace.
- Android — [Fix app optimization problems (R8 Retrace)](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization): obfuscated frames, mapping file và retrace theo build.
- Android — [Enable app optimization with R8](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization): variants, debug symbols, optimization implications.
- Android — [Analyze your build with APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer): R8 mapping, APK/dex/resources analysis.
- Android — [Diagnose and fix ANRs](https://developer.android.com/topic/performance/vitals/anr): ANR reasons, CPU/thread traces, UX, app responsiveness.
- Android — [Android bug reports](https://developer.android.com/studio/debug/bug-report): thu thập hệ thống/logcat trên test device.
- Android — [Diagnose native crashes](https://source.android.com/docs/core/tests/debug): tombstones/debuggerd và symbolization theo platform/toolchain.
- Android — [Android permissions](https://developer.android.com/training/permissions/requesting): runtime permission/revoke và app fallback.
- Android — [Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): quyền truy cập ảnh ở phạm vi người dùng chọn.
- Android — [WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl): background/retry tests với OS constraints.
- Android — [App architecture/lifecycle state](https://developer.android.com/topic/libraries/architecture/saving-states): process/activity recreation và restore.

### 30.2. Apple: crash reports, symbols và memory termination

- Apple — [Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): crash reports, Jetsam events, console logs.
- Apple — [Analyzing a crash report](https://developer.apple.com/documentation/xcode/analyzing-a-crash-report): crashed thread, exception, reasoning from report sections.
- Apple — [Examining the fields in a crash report](https://developer.apple.com/documentation/xcode/examining-the-fields-in-a-crash-report): exception/termination/threads/binary images.
- Apple — [Adding identifiable symbol names to a crash report](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report): Xcode symbolication.
- Apple — [Locating a missing debug symbol file](https://developer.apple.com/documentation/xcode/locating-a-missing-debug-symbol-file): `dSYM` and UUID matching.
- Apple — [Identifying the cause of common crashes](https://developer.apple.com/documentation/xcode/identifying-the-cause-of-common-crashes): SIGABRT/EXC_BAD_ACCESS/termination categories.
- Apple — [Identifying high-memory use with jetsam event reports](https://developer.apple.com/documentation/xcode/identifying-high-memory-use-with-jetsam-event-reports): memory pressure/termination diagnostic.
- Apple — [Debugging Swift code](https://developer.apple.com/documentation/xcode/debugging-swift-code): source/debugger and concurrency.
- Apple — [URLSession background transfers](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29): app background transfer policy.
- Apple — [Testing a release build](https://developer.apple.com/documentation/xcode/testing-a-release-build): release/debug differences and physical-device verification.
- Apple — [XCTest](https://developer.apple.com/documentation/xctest): regression test framework.

**Lưu ý cập nhật:** tài liệu chính thức, IDE/SDK và các giao diện debug có thể thay đổi theo phiên bản năm phát hành. Các đường dẫn biểu thị chủ đề để kiểm lại trong toolchain dự án; không dùng một ví dụ source line/mapping/dSYM trong bài làm bằng chứng thật. Với Android/iOS 2026, cần kiểm đúng **API level, build/patch, app version, variant và symbol artifacts** khi chẩn đoán.

### 30.3. Câu hỏi tự đánh giá

1. Vì sao **frame đầu tiên** của trace không nhất thiết là root product bug?
2. `Caused by` và `Suppressed` khác nhau thế nào?
3. `... 3 more` trong Java stack là gì?
4. Nếu trace có `androidx.compose.ClickableNode`, app có chắc lỗi Compose không?
5. Cách phân biệt một logged exception được catch với crash làm process kết thúc?
6. Vì sao PID quan trọng khi đọc Logcat quanh một lần restart?
7. Khi R8 đổi tên class thành `a.b.c`, cần artifact gì để đọc lại?
8. Vì sao mapping `rc3` không được dùng cho crash `rc2`?
9. ANR có nhất thiết có `FATAL EXCEPTION` không?
10. Với main thread đang `BLOCKED`, bằng chứng nào giúp xác định lock owner?
11. Với `SIGSEGV` trong `.so`, symbols nào cần dùng?
12. Khi coroutines resume, tại sao stack có thể thiếu click handler từ trước `suspend`?
13. Trong `.ips`, nên tìm trường nào trước khi đọc frame?
14. Vì sao iOS `EXC_BREAKPOINT` không tự chứng minh nil optional?
15. `dSYM` khớp với crash report theo thuộc tính nào?
16. Jetsam có luôn chứa backtrace của thread gây memory pressure không?
17. Vì sao callback owner A về sau B login cần thêm correlation ID và epoch?
18. Một crash-free dashboard có thể bỏ sót privacy leak nào?
19. Khi `FileNotFoundException` xảy ra với Photo Picker URI, ít nhất hai giả thuyết nào?
20. Khi nào một issue được gọi **root-cause confirmed** thay vì suspected?

**Hướng trả lời:** (1) may be wrapper/framework; (2) cause chain vs secondary cleanup exception; (3) common suffix frames omitted; (4) không; (5) process exit/uncaught evidence; (6) process identity; (7) mapping đúng build; (8) optimizer mapping khác; (9) không; (10) thread/lock graph và profiler; (11) matching native debug symbols/Build ID; (12) async boundary; (13) exception/termination/crashed thread; (14) trap có nhiều nguồn; (15) UUID/architecture/build archive; (16) không; (17) user event đã rời stack; (18) B thấy ảnh A; (19) grant revoked/file missing; (20) reproduction, causality/patch and tests.

**Kết luận:** đọc stack trace hiệu quả không phải “chọn dòng đỏ rồi thêm `try/catch`”. Hãy bắt đầu từ **loại sự cố**, chọn đúng trace/report, **khớp symbol với build**, đi qua **throw/crashed frame → caller chain → nested cause → async timeline → state/data boundary**, sau đó xây và kiểm một giả thuyết nguyên nhân cụ thể. Trên Android, phân biệt JVM stack, ANR thread traces, native tombstones và R8 mapping; trên iOS, đọc `.ips`, crashed thread, termination reason, đúng UUID/`dSYM` và memory/Jetsam reports. Quan trọng hơn: những lỗi nguy hiểm nhất của Delivery — mất chứng từ offline, lặp biên nhận, rò dữ liệu A sang B — **có thể xuất hiện mà không hề crash**. Vì thế chẩn đoán phải kết hợp stack trace với test **bất biến nghiệp vụ, quyền truy cập và vòng đời**, không dựa duy nhất vào crash-free rate.

