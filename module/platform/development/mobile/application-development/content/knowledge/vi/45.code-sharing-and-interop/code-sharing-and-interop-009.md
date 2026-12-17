# Đánh giá chi phí debug qua nhiều lớp công nghệ

> **Chương:** Chia sẻ mã và tích hợp  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; làm việc với SDK native, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng.  
> **Mục tiêu:** Nhận diện vì sao một lỗi mobile có thể đi qua nhiều runtime và boundary; ước lượng chi phí phát hiện, tái hiện, cô lập, sửa, xác minh và phát hành; thiết kế telemetry, error contract và quy trình triage để rút ngắn thời gian tìm nguyên nhân.  
> **Phạm vi:** Ứng dụng native và đa nền tảng (Flutter, React Native, Kotlin Multiplatform), native plugins/modules, network/backend, database, OS services và CI/release. Ví dụ code chỉ minh họa, chưa được biên dịch hoặc chạy trên một project cụ thể.

**Tình huống mở đầu.** FieldNotes là ứng dụng tạo báo cáo hiện trường, lưu nháp offline, chụp ảnh, đồng bộ lên server và hiển thị trạng thái. Một số người dùng báo nút “Gửi báo cáo” quay mãi rồi báo thất bại; một số khác thấy báo cáo đã xuất hiện trên web dù app báo lỗi. Lỗi chỉ xảy ra trên một nhóm Android và một phiên bản iOS. Nhóm có Dart/TypeScript/Kotlin/Swift code, native plugins, background scheduler, HTTP API, database và dashboard. Mỗi nhóm nhìn thấy một phần log, nhưng không có operation ID xuyên suốt.

Nếu chỉ sửa nút hoặc tăng timeout, nhóm có thể che triệu chứng mà vẫn tạo duplicate report. Nếu chỉ giao lỗi cho “framework”, nhóm có thể bỏ sót server đã commit. Chi phí debug tăng mạnh khi không biết **request nào, operation nào, account nào, build nào và boundary nào** tạo ra trạng thái đang quan sát. Vì vậy, cần quản lý debug như một năng lực kiến trúc: làm cho mỗi boundary có contract, telemetry, owner và cách tái hiện.

## 1. Vì sao debug đa lớp tốn kém

### 1.1. Một thao tác người dùng đi qua nhiều runtime

Một lần bấm Submit có thể đi qua widget/UI framework, state manager, shared domain, platform channel/native module, OS permission/file API, local database/outbox, network client, gateway, backend service, database transaction và push/response callback. Mỗi lớp có lifecycle, threading, error model và log riêng.

Một triệu chứng duy nhất có thể do nhiều nguyên nhân: UI không nhận callback; bridge serialize sai; native plugin trả URI hết hạn; scheduler bị defer; request timeout sau server commit; database conflict; response parser không hiểu field mới; hoặc state cũ ghi đè kết quả mới. Không có correlation, mỗi đội phải tìm kiếm độc lập trong log của mình.

### 1.2. Chi phí gồm nhiều giai đoạn

Đánh giá chi phí debug bằng tổng công sức từ khi lỗi xảy ra tới khi xác minh và phát hành bản sửa:

\[
C_{\text{debug}} =
C_{\text{detect}} + C_{\text{triage}} + C_{\text{reproduce}} +
C_{\text{isolate}} + C_{\text{fix}} + C_{\text{verify}} +
C_{\text{release}} + C_{\text{follow-up}}
\]

Các hạng mục có thể chồng lấn theo thời gian nhưng vẫn cần phân biệt effort. Một lỗi khó tái hiện có thể tốn nhiều ngày cô lập dù code sửa chỉ một dòng. Một lỗi crash có symbolication đầy đủ có thể sửa nhanh nhưng cần phát hành hotfix qua store review.

### 1.3. Số lớp không phải yếu tố duy nhất

Hai ứng dụng có cùng số lớp nhưng chi phí khác nhau. Những yếu tố làm chi phí tăng gồm:

- **Boundary mờ:** không rõ lỗi thuộc shared code, adapter, OS hay backend.
- **Contract không rõ:** nullability, units, timeout, cancellation và ownership không được định nghĩa.
- **Telemetry thiếu:** không có operation ID, build fingerprint hoặc trace context.
- **Runtime khác nhau:** Dart/JS/Kotlin/Swift stack trace và crash symbols cần công cụ riêng.
- **Version skew:** plugin, native SDK, OS và backend thay đổi độc lập.
- **Khó tái hiện:** phụ thuộc network, lifecycle, permission, timing, device hoặc tài khoản.
- **Release friction:** lỗi chỉ xảy ra ở signed/minified build và cần symbol/mapping đúng.

### 1.4. Shared code giảm duplicate fixes nhưng tăng phạm vi ảnh hưởng

Một bug trong shared domain có thể ảnh hưởng Android và iOS cùng lúc. Điều này giúp sửa một nơi nhưng đòi hỏi test nhiều platform, runtime và version. Ngược lại, platform adapter riêng có thể giới hạn blast radius nhưng tạo hai implementation cần parity checks. Chi phí thực tế phụ thuộc độ rõ của interface và khả năng kiểm chứng behavior ở cả hai bên.

### 1.5. Debugging cost khác implementation cost

Một plugin giúp tích hợp camera nhanh nhưng nếu log native thiếu, release crash không symbolicate và maintainer ngừng hỗ trợ, tổng ownership cost có thể lớn hơn native implementation. Khi chọn framework/plugin, tính cả thời gian học toolchain, source maps, symbols, native build, CI, upgrade và on-call.

### 1.6. Phân biệt defect, configuration và expected platform behavior

Không phải mọi khác biệt giữa Android/iOS là defect. OS có thể defer background work, thay permission prompt hoặc thay collation/animation. Triage cần xác định expected behavior theo OS/API version, app target, framework/plugin version và design contract trước khi gọi là regression.

### 1.7. Đơn vị đo nên gắn với kết quả

Đo mean time to detect (MTTD), mean time to acknowledge/triage, mean time to isolate (MTTI), mean time to recover/resolve (MTTR), số lần handoff, số lần không tái hiện được, tỷ lệ crash-free sessions, số lỗi duplicate/lost operation và số release cần để đóng defect. Không dùng số lượng log hoặc số dòng code như proxy cho khả năng debug.

### 1.8. Ví dụ định lượng đơn giản

Một lỗi submit giả định cần: 1 giờ phát hiện/triage, 4 giờ tái hiện, 5 giờ cô lập, 2 giờ sửa, 3 giờ xác minh và 2 giờ release/monitor. Tổng là 17 giờ công. Nếu correlation ID và server receipt giúp giảm reproduce/isolate từ 9 giờ xuống 3 giờ, tổng còn 11 giờ; tiết kiệm 6 giờ dù code fix không đổi. Đây là phép tính minh họa, không phải benchmark.

## 2. Vẽ bản đồ các lớp và boundary

### 2.1. Mô hình lớp tham chiếu

~~~mermaid
flowchart TB
    U["User action / OS event"] --> UI["UI framework and state"]
    UI --> D["Shared domain / use case"]
    D --> A["Platform adapter / plugin"]
    A --> OS["Android / iOS system API"]
    D --> L["Local DB / cache / outbox"]
    D --> N["Network client / serialization"]
    N --> G["Gateway / auth / API"]
    G --> S["Backend service / transaction"]
    S --> DB["Server database / queue"]
    DB --> R["Receipt / event / push"]
    R --> N
    R --> D
    D --> UI
~~~

Không phải request nào cũng đi qua OS adapter hoặc local DB; sơ đồ là map để đặt câu hỏi. Một flow có thể đi theo nhánh khác, ví dụ Android WorkManager hoặc iOS background URLSession gọi network mà UI không còn sống.

### 2.2. Định nghĩa boundary

Boundary là nơi dữ liệu, control flow hoặc ownership chuyển giữa hai thành phần. Mỗi boundary cần mô tả:

- Input/output schema, types, nullability và version.
- Thread/queue/execution context và callback/coroutine semantics.
- Cancellation, timeout, retry và idempotency.
- Error categories và mapping.
- Data ownership, lifecycle và resource release.
- Logging/trace context và privacy classification.
- Owner, dependency versions và contract tests.

Nếu một interface chỉ khai báo `fun upload(file: Uri)` mà không nói URI sống bao lâu, ai giữ permission, ai mở stream và cancellation có nghĩa gì, boundary chưa đủ rõ.

### 2.3. Lập bản đồ theo feature

Không cần vẽ toàn bộ app thành một sơ đồ khổng lồ. Với mỗi feature có risk cao, vẽ đường đi cụ thể và liệt kê owner:

| Feature | Boundary quan trọng | Dữ liệu cần trace |
| --- | --- | --- |
| Camera/attachment | UI → picker/camera → file storage → upload | attachment ID, MIME, byte size, grant/lifecycle |
| Submit report | UI → domain → outbox → API → transaction | operation ID, report ID, receipt |
| Login | UI → SDK/auth broker → secure storage → API | auth attempt ID, provider, result category |
| Push/deep link | OS → app entry → router → authorization | notification ID, route ID, account scope |
| Background sync | scheduler → worker → network → database | work ID, operation ID, attempt, receipt |

Không ghi raw access token, password, report body hoặc ảnh vào telemetry.

### 2.4. Xác định source of truth

Với mỗi trạng thái, xác định hệ thống nào có thẩm quyền. Server receipt quyết định report đã commit; local outbox quyết định operation còn pending; OS permission API quyết định quyền hiện tại; file provider quyết định grant/access; UI state chỉ phản ánh snapshot. Nếu hai lớp cùng được coi là source of truth, race conditions sẽ tạo trạng thái mâu thuẫn.

### 2.5. Xác định ownership của resource

File handle, stream, temporary URI, security-scoped URL, database transaction, subscription và coroutine/task cần owner rõ. Ghi ai tạo, ai release, lifetime và điều gì xảy ra khi app background/process death. Resource leak hoặc quyền hết hạn thường biểu hiện ở lớp khác với nơi tạo resource.

### 2.6. Threading và scheduling boundary

UI thread/main actor, JS thread, Dart isolate, native worker queue, coroutine dispatcher và backend worker không phải một execution context chung. Ghi thread/queue khi callback được gọi, thread-safety của object và nơi được phép cập nhật UI. Một lỗi “thỉnh thoảng” có thể là race hoặc callback tới sau khi view đã dispose.

### 2.7. Boundary inventory có owner

| Boundary | Producer | Consumer | Contract test | Owner |
| --- | --- | --- | --- | --- |
| Dart ↔ native channel | Shared Flutter layer | Android/iOS plugin | Schema, error, cancellation | Mobile platform |
| JS ↔ native module | React Native runtime | Kotlin/Swift module | Promise/event semantics | Mobile platform |
| Kotlin ↔ Swift | KMP shared framework | Swift/Objective-C caller | Nullability, suspend/error | Shared platform |
| Client ↔ API | Mobile repository | Backend | Schema/auth/idempotency | API + mobile |
| App ↔ local DB | Repository | SQLite/Core Data/etc. | Migration/transaction | Data |

Một boundary không có owner thường trở thành nơi nhiều nhóm giả định nhóm khác đang điều tra.

### 2.8. Dependency graph và blast radius

Ghi framework/runtime, native plugin, SDK, OS API, API service và database dependencies theo feature. Khi dependency upgrade gây lỗi, graph giúp tìm các feature chịu ảnh hưởng. Pin versions có chủ đích, lưu lockfiles và ghi release notes; không để plugin update ngầm trong CI.

## 3. Phân loại lỗi trước khi điều tra

### 3.1. Lỗi presentation và state

Triệu chứng: spinner không tắt, nút disabled sai, màn hình hiển thị data cũ, double tap tạo hai request. Kiểm event dispatch, state reducer, lifecycle cancellation, stale response và UI subscription. Xác định server operation đã xảy ra hay chưa trước khi retry.

### 3.2. Lỗi shared domain

Triệu chứng: Android và iOS có cùng sai business result với cùng input. Kiểm rule/validation, serialization, timezone/locale, numeric precision, null/default mapping và versioned business contract. Reproduce bằng unit test độc lập khỏi UI/OS.

### 3.3. Lỗi bridge/plugin/native module

Triệu chứng: chỉ một platform lỗi, chỉ khi gọi native capability, hoặc lỗi quanh callback/serialization. Kiểm method/channel name, argument types, nullability, callback threading, permission/URI lifetime, plugin version và native stack trace. Xác định bridge có trả result đúng schema hay chưa.

### 3.4. Lỗi OS/lifecycle

Triệu chứng: xảy ra khi app background/resume, permission revoke, rotate/resize, process death, OS upgrade hoặc battery saver. Kiểm lifecycle callbacks, task scheduler, permission state thật, process restoration, foreground/background constraints và OS version. Không coi scheduling delay là crash hoặc server failure.

### 3.5. Lỗi network/API

Triệu chứng: timeout, 401/403, 429, 5xx, parse failure hoặc response đến sai thứ tự. Kiểm request/response IDs, DNS/TLS/connect/read timing, auth refresh, retry policy, idempotency, API schema version và server receipt. Timeout không chứng minh server chưa commit.

### 3.6. Lỗi persistence và migration

Triệu chứng: dữ liệu mất sau update, offline item không sync, crash khi mở database cũ. Kiểm schema version, transaction boundaries, migration path từ mọi version còn hỗ trợ, WAL/locking, file protection, encryption và process death. Reproduce bằng database fixture đã snapshot.

### 3.7. Lỗi concurrency và ordering

Triệu chứng: response cũ ghi đè response mới, duplicate event, cancellation không dừng task, deadlock hoặc race. Ghi generation/operation IDs, timestamps/monotonic durations, state transitions và ownership. Test deterministic scheduler/fake clock khi có thể.

### 3.8. Lỗi build/release/configuration

Triệu chứng: chỉ release build, chỉ một flavor/bundle ID, sau R8/minification, signing, entitlement hoặc feature flag. Kiểm exact artifact, mapping/symbol files, manifest/Info.plist, compile/target SDK, env/config, ABI/architecture và plugin binary. Không kết luận debug build pass nghĩa release pass.

### 3.9. Lỗi performance/resource

Triệu chứng: ANR, jank, memory pressure, battery drain, slow startup hoặc app bị kill. Phân biệt CPU, memory, I/O, network, lock contention và frame rendering. Profile trên build/device đại diện; log quá nhiều có thể tự gây overhead.

### 3.10. Lỗi security/privacy

Triệu chứng: log lộ token, permission bypass, cross-account cache, insecure file sharing hoặc deep link mở data sai tenant. Triage theo incident policy; bảo toàn evidence có kiểm soát và hạn chế quyền truy cập. Không yêu cầu user gửi log chứa secret.

### 3.11. Lỗi do dependency/version skew

Triệu chứng: chỉ xảy ra khi plugin A kết hợp runtime B/OS C, hoặc backend release mới. Ghi exact dependency graph, lockfile, runtime/engine, OS/API, app build và server deployment. Reproduce trên version matrix; không cập nhật mọi dependency cùng lúc trong lúc điều tra.

### 3.12. Triage không được nhảy từ triệu chứng tới giả thuyết

Ghi bốn trạng thái: **Observed** (đã quan sát), **Hypothesized** (giả thuyết), **Verified** (được chứng minh bằng evidence), **Ruled out** (đã loại trừ). Một crash stack trace chỉ chứng minh vị trí crash, không nhất thiết là root cause. Một request timeout chỉ chứng minh client không nhận response trong deadline, không chứng minh server rollback.

## 4. Observability xuyên suốt ứng dụng

### 4.1. Ba tín hiệu bổ sung cho nhau

- **Logs:** sự kiện cụ thể, context và kết quả tại một thời điểm.
- **Metrics:** số lượng/tỷ lệ/phân bố theo thời gian; dùng phát hiện xu hướng và alert.
- **Traces:** một operation/request đi qua các service/span nào, mất bao lâu và lỗi ở đâu.

Crash reports, ANR/hang reports, profiling và user feedback bổ sung bằng chứng. Không tín hiệu đơn lẻ nào đủ cho mọi lỗi: trace không cho biết frame drop; metric không giải thích từng user action; log không luôn thể hiện causal path.

### 4.2. Structured logs thay câu text khó tìm

Một event log nên là record có schema:

~~~json
{
  "timestamp": "2026-12-15T08:20:31.245Z",
  "level": "error",
  "event": "report.submit.response_timeout",
  "app_build": "240",
  "platform": "android",
  "os_version": "15",
  "operation_id": "op-7f31",
  "request_id": "req-a921",
  "attempt": 2,
  "duration_ms": 15000,
  "error_code": "CLIENT_READ_TIMEOUT"
}
~~~

Ví dụ schema minh họa. Timestamp là UTC, duration dùng monotonic clock trong process để đo elapsed time; ID là synthetic. Không đưa report content, email, phone, access token, file path riêng tư hoặc device identifier không cần thiết vào log.

### 4.3. Correlation ID và operation ID khác nhau

- **Operation ID:** định danh một hành động nghiệp vụ dài hơi, ví dụ submit một report, xuyên retry và app restart.
- **Request ID:** định danh một lần HTTP/RPC attempt.
- **Trace ID:** định danh distributed trace theo tracing standard.
- **Span ID:** định danh một đoạn xử lý trong trace.
- **Session ID:** định danh phiên app/session đã pseudonymize theo privacy policy.

Một operation có thể có nhiều request attempts và nhiều traces. Đừng dùng request ID làm operation ID; retry sẽ tạo request mới nhưng vẫn là cùng business operation.

### 4.4. Truyền trace context qua boundary

Khi dùng distributed tracing, propagate W3C Trace Context (`traceparent`, và `tracestate` nếu cần) qua HTTP services; giữ operation ID riêng cho business idempotency. Với native bridge/background worker, ghi trace/operation context vào job payload nếu an toàn, rồi tạo span tiếp nối hoặc liên kết theo tracing design. Không tự chế format thay cho chuẩn đã dùng trong hệ thống.

### 4.5. Không tạo ID mới làm đứt chuỗi

UI tạo operation ID một lần khi bắt đầu logical action; repository giữ ID trong outbox; mỗi HTTP attempt có request ID riêng; backend ghi operation ID vào transaction/receipt. Nếu worker restart, nó đọc lại operation ID từ durable storage. Tạo ID mới mỗi retry khiến nhóm không thể phát hiện duplicate logical action.

### 4.6. Metrics phải có cardinality kiểm soát

Metrics hữu ích: submit success/failure rate, retry count, request latency histogram, queue age, sync backlog, crash-free sessions, ANR rate và startup time. Label nên là platform, app version channel, operation type, API route template, error category. Không gắn user ID, report ID, request ID hoặc raw URL vào metric labels; cardinality sẽ bùng nổ và có thể lộ dữ liệu.

### 4.7. Trace spans phải biểu diễn causal steps

Ví dụ submit report có spans: UI action → local transaction/outbox write → scheduler enqueue → HTTP attempt → gateway/auth → backend transaction → receipt persistence → UI state update. Một span có start/end/status/attributes phù hợp. Đừng tạo span cho mọi function call; chỉ đo boundaries và operations có ý nghĩa để trace đọc được.

### 4.8. Logs không thay thế metrics/traces

Ghi một log mỗi lần frame render sẽ tạo noise/overhead. Dùng metrics cho tần suất/latency, trace cho causal flow, logs cho chi tiết cần điều tra. Correlate qua IDs và timestamp; đồng bộ clock không hoàn hảo nên không suy quan hệ nhân quả chỉ từ thứ tự timestamp.

### 4.9. Crash và hang diagnostics

Crash report cần exception/signal, stack trace, thread, app version, OS/device class và symbolication. ANR/hang cần thread stacks, main-thread state, CPU/memory và operation context. Crash-free rate là metric theo phiên/người dùng có định nghĩa rõ; không che crash bằng catch-all handler rồi tiếp tục trạng thái hỏng.

### 4.10. Breadcrumbs cho hành động trước lỗi

Breadcrumbs có thể ghi “opened editor”, “selected attachment”, “queued upload”, “entered background”, “received response category”. Chúng giúp hiểu chuỗi hành động trước crash. Chỉ ghi metadata cần thiết, không ghi raw form contents, screenshot, location hoặc attachment names nếu chưa có consent/retention policy.

### 4.11. Privacy-by-design trong telemetry

Phân loại field: public, operational metadata, pseudonymous identifier, personal data, secret. Redact ở SDK/logger boundary; giới hạn retention, access và export; tắt hoặc giảm collection ở debug/test khi không cần. User support nên nhận diagnostic bundle đã scrub và có consent, không gửi database/log archive đầy đủ mặc định.

### 4.12. Sampling và lỗi hiếm

Sampling traces giúp giảm chi phí nhưng có thể bỏ mất lỗi hiếm. Dùng head/tail sampling policy phù hợp: giữ trace error/slow/high-risk khi backend hỗ trợ; client mobile có thể queue limited diagnostics và upload sau consent/network. Không giả mọi request đều có trace nếu sampling đã loại.

### 4.13. Offline telemetry

Khi offline, log/metric event có thể được buffer; cần giới hạn size, TTL, ordering và backpressure. Không để telemetry chiếm hết storage hoặc làm chậm business outbox. Khi upload, gắn app/build/OS context lúc event xảy ra và thời điểm gửi riêng; không nhầm timestamp ingest với event time.

### 4.14. Dashboard phải giúp quyết định

Dashboard tốt trả lời: lỗi bắt đầu từ version nào, platform/device class nào bị ảnh hưởng, feature nào, severity/impact ra sao, có regression sau rollout không và rollback/mitigation có hiệu quả không. Một dashboard chỉ có hàng nghìn log mà không filter được operation/build/error category không rút ngắn debug.

## 5. Correlation, error contract và data lineage

### 5.1. Định nghĩa error taxonomy

Không trả mọi lỗi thành string `"Something went wrong"`. Tách categories như validation, unauthenticated, forbidden, not found, conflict, rate limited, offline, timeout, cancelled, permission unavailable, unsupported capability, serialization, storage, plugin/native failure và unexpected internal error. UI message có thể thân thiện nhưng diagnostics giữ machine-readable category.

### 5.2. Error contract giữa shared và native code

Một native adapter nên trả result có outcome rõ: success, cancelled by user, permission denied, unsupported, transient failure hoặc permanent failure. Cancel không phải error cần retry. Permission denied không phải network error. Không encode lỗi bằng null hoặc empty list vì consumer không biết user cancel hay không có dữ liệu.

### 5.3. Error contract giữa client và server

API response nên có stable error code, HTTP status, request/correlation ID, retryability hint nếu phù hợp và field validation details. Không expose stack trace/database message nội bộ cho client. Client map code sang UX/localization; backend giữ root cause trong protected logs.

### 5.4. Giữ error cause khi wrap

Khi chuyển native exception thành shared error, giữ cause/type/code ở diagnostics layer. Đừng chỉ convert thành string rồi mất stack trace. User-facing message không nên chứa raw native exception. Tách technical cause khỏi safe display message.

### 5.5. Timeout, cancellation và retry là ba khái niệm

- **Timeout:** deadline đã hết; kết quả remote có thể chưa biết.
- **Cancellation:** caller không còn quan tâm hoặc chủ động hủy; remote operation có thể vẫn chạy.
- **Retry:** một attempt mới; cần policy/backoff và idempotency.

Nếu timeout xảy ra sau commit, retry không có idempotency có thể tạo duplicate. Nếu user cancel picker, không retry. Nếu app background, scheduler defer có thể không phải failure.

### 5.6. Idempotency key theo logical operation

Tạo stable idempotency key cho business operation và gửi qua mỗi retry. Backend lưu key + result/receipt theo scope/retention policy; cùng key và payload semantics trả cùng logical result. Không tái sử dụng key cho hai submit độc lập; không dùng request ID làm idempotency key nếu mỗi attempt có ID khác.

### 5.7. Operation state machine

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Queued: persist operation
    Queued --> Sending: worker starts
    Sending --> Retryable: timeout / transient error
    Retryable --> Queued: backoff / retry
    Sending --> Confirmed: server receipt
    Sending --> Rejected: permanent business error
    Queued --> Cancelled: user cancels before commit
    Confirmed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
~~~

Đây là state machine đơn giản; cần thêm trạng thái Unknown/Reconcile khi client không biết server đã commit chưa. Không cho UI tự suy Confirmed chỉ vì scheduler hoàn thành.

### 5.8. Data lineage cho một operation

Ghi nguồn tạo data, transform, persistence, upload, server processing và result. Ví dụ attachment: picker item → local copied file → metadata row → multipart request → server object ID → report relation. Nếu thiếu một bước, có thể thấy “file selected” nhưng không biết bytes đã tồn tại bền hay chỉ còn URI tạm.

### 5.9. Version mọi contract có thể thay đổi

Ghi API version/schema, plugin protocol, serialization schema, local DB version, feature flag set và operation payload version. Khi app cũ chạy với backend mới, version skew có thể gây parse error hoặc behavior khác. Có compatibility tests và migration plan.

### 5.10. Boundary logs cần ghi cả input/output metadata

Không ghi payload nhạy cảm, nhưng ghi schema version, payload byte size, field presence, content type, result category, elapsed time và IDs. Điều này giúp phân biệt “native module không callback” với “callback success nhưng parser reject field”.

### 5.11. Causal ordering và stale response

Gắn generation/version cho query hoặc state transition; khi response đến, chỉ apply nếu còn đúng generation hoặc business operation state. Dùng monotonic timestamps/sequence numbers phù hợp, không chỉ wall clock. Một response cũ có thể hợp lệ nhưng không còn được phép cập nhật UI mới.

### 5.12. Error budget và severity

Phân loại severity theo impact và scope: một user mất draft, nhiều user không submit được, data corruption/security exposure, hoặc degraded background sync. Ưu tiên data loss/authorization/privacy hơn visual defect. Error budget có thể đặt theo service SLO; không áp một ngưỡng chung cho mọi feature.

## 6. Quy trình debug từ symptom tới root cause

### 6.1. Bước 1 — Viết symptom có thể kiểm chứng

Ghi hành động, expected, actual, tần suất, first/last seen, impacted build/platform/OS, entry point, network/permission state và business impact. Tránh mô tả “app không ổn” hoặc “chỉ Android”. Không thu thập PII không cần thiết.

### 6.2. Bước 2 — Bảo toàn evidence và scope

Lưu crash ID, request/operation ID, sanitized logs, exact build, server receipt/transaction evidence và reproduction steps. Không reset app/database hoặc clear cache trước khi xác định evidence cần giữ. Nếu security/privacy incident, theo incident process.

### 6.3. Bước 3 — Chọn một operation mẫu

Theo một operation ID qua UI, local storage, scheduler, request attempts và backend. Nếu thiếu ID, tạo reproduction mới có correlation từ đầu; không cố ghép log chỉ bằng gần timestamp nếu clock skew có thể xảy ra.

### 6.4. Bước 4 — Xác định boundary cuối cùng đã PASS

Đánh dấu boundary nào có evidence success và boundary kế tiếp chưa có. Ví dụ: local outbox row persisted; worker started; request sent; gateway authenticated; transaction committed; response parsed; UI state updated. Root cause thường nằm giữa “last confirmed” và “first failed/unknown”, nhưng vẫn kiểm side effects sau đó.

### 6.5. Bước 5 — Phân biệt failure với unknown outcome

Timeout/disconnect sau khi request gửi đi tạo trạng thái unknown. Tra cứu operation/receipt phía server bằng idempotency key trước khi retry. Không đánh dấu failed hoặc tạo operation mới khi chưa biết transaction outcome.

### 6.6. Bước 6 — Thu hẹp theo chiều có giá trị nhất

So sánh một trục mỗi lần: platform, OS, app build, plugin version, network, permission, account role, locale, device class hoặc server deployment. Giữ các yếu tố khác cố định. Nếu thay cùng lúc OS, plugin và backend, không biết yếu tố nào làm symptom biến mất.

### 6.7. Bước 7 — Reproduce tối thiểu

Tạo fixture nhỏ: một report, một attachment, một operation ID, một account test và một môi trường có version xác định. Tắt các biến không liên quan; dùng fake clock/network/scheduler khi có thể. Sau khi reproduce tối thiểu, tăng dần complexity tới flow production.

### 6.8. Bước 8 — Thử giả thuyết có thể bác bỏ

Mỗi giả thuyết cần dự đoán evidence cụ thể. Ví dụ: “plugin không callback” dự đoán không có native completion event; “server đã commit” dự đoán có receipt/record theo operation ID; “stale response” dự đoán generation hiện tại khác generation của response. Nếu evidence không xuất hiện, loại trừ hoặc sửa giả thuyết.

### 6.9. Bước 9 — Sửa ở boundary sở hữu lỗi

Sửa contract, lifecycle, adapter, retry, schema hoặc UI state ở nơi chịu trách nhiệm. Không thêm catch-all, tăng timeout, swallow error hoặc duplicate retry để che triệu chứng. Nếu cần workaround tạm thời, ghi expiration/owner và metric để biết đã bỏ được chưa.

### 6.10. Bước 10 — Regression ở hai phía boundary

Test producer và consumer: serialization contract, nullability, cancellation, error mapping, threading và version compatibility. Một fix native plugin cần test shared caller; một fix API parser cần test Android/iOS clients còn hỗ trợ.

### 6.11. Bước 11 — Xác minh release artifact

Test đúng release-like build, minification, signing, entitlements, symbols/mappings, feature flags và API endpoint. Ghi build ID/commit/runtime/plugin versions. Không coi hot reload/debug simulator là validation cuối.

### 6.12. Bước 12 — Monitor và đóng incident

Rollout có kiểm soát, theo dõi error/latency/crash metrics theo platform/build và so với baseline. Kiểm rollback/kill switch có hoạt động. Đóng issue khi có root cause evidence, regression test, release version và known limitations; ghi phần chưa xác minh là unknown.

## 7. Stack traces, symbols và release diagnostics

### 7.1. Stack trace phải được symbolicate

Release builds có thể strip symbols, obfuscate hoặc minify. Một stack trace chỉ có memory address/minified frames không đủ để tìm source. Giữ symbol artifacts tương ứng **đúng binary/build UUID/version** và quy trình upload/retention được kiểm soát.

### 7.2. Android R8/ProGuard mapping

Khi R8 minify/obfuscate, giữ file mapping cho từng release variant. Dùng mapping đúng version để deobfuscate stack trace; mapping của build khác có thể tạo source lines sai. Không commit hoặc upload mapping tùy tiện vào public artifacts; giới hạn quyền truy cập và gắn build ID.

### 7.3. Native Android symbols

NDK/native crashes cần debug symbols tương ứng ABI và exact native library build. Giữ unstripped libraries/symbols cho từng ABI; kiểm tombstone, signal, thread và native stack. Một Java/Kotlin stack trace có thể chỉ là wrapper quanh native crash.

### 7.4. iOS dSYM và UUID

Giữ dSYM cho mỗi archive/build và kiểm UUID của dSYM khớp binary/framework bị crash. Nếu app/framework được strip mà dSYM thiếu hoặc sai UUID, crash report sẽ có địa chỉ thay vì function names/source. Third-party SDK có thể cần symbol files riêng.

### 7.5. Flutter obfuscation và debug symbols

Nếu release Dart code dùng obfuscation, lưu symbol output tương ứng đúng build để symbolicate stack traces. Native Android/iOS crash vẫn cần mapping/dSYM/NDK symbols tương ứng. Một Flutter app có thể có Dart error và native engine/plugin crash; một bộ symbols không giải quyết cả hai.

### 7.6. React Native source maps

Production JS bundle thường được minify và có thể dùng Hermes bytecode. Source maps phải được tạo và upload cho đúng bundle/build/runtime version theo quy trình của framework/monitoring provider. Hermes stack trace cần symbolication/source-map support tương thích; không assume source map từ debug bundle map đúng production artifact.

### 7.7. KMP framework symbols và Swift interop

Kotlin/Native framework stack có thể xuất hiện trong crash report iOS; giữ framework dSYM/symbols đúng binary và compiler version. Nullability/exception bridging có thể làm stack đi qua Swift/Objective-C/Kotlin. Ghi module/framework version và native stack đầy đủ.

### 7.8. Build fingerprint là bắt buộc

Một diagnostic event cần app version, build number, git commit/build ID, flavor/channel, OS version, architecture/ABI, runtime/framework/plugin versions và API environment. Tránh chỉ ghi “version 2.4” nếu có nhiều CI builds cùng version name.

### 7.9. Không trộn debug và release behavior

Debug build có assertions, dev menu, different network config, no obfuscation, logging nhiều và timing khác. Release có optimization, minification, signing, entitlements, ATS/network security và store distribution. Reproduce bằng release-like artifact; không dùng debug success để bác bỏ release-only bug.

### 7.10. Symbols là production artifact

Symbol files, source maps và mapping files cần lưu cùng build metadata, có retention/ACL và backup. Khi release bị rollback hoặc user dùng app cũ nhiều tháng, nhóm vẫn cần symbol của build cũ. Không xóa symbols ngay sau khi upload thành công nếu policy cần giữ.

### 7.11. Crash grouping cần kiểm tra

Crash SDK có thể group theo top frame hoặc fingerprint. Một root cause có thể thành nhiều groups do framework frames; nhiều root causes có thể bị gom một group. Triage bằng stack, device/build context và reproduction; không coi group count là root cause.

### 7.12. Native exception qua bridge

Khi native module ném exception qua bridge, ghi error code/type và original native cause; map thành typed shared error. Không expose stack nội bộ cho user. Nếu bridge swallow exception, bổ sung boundary logging và contract test để không biến failure thành empty success.

## 8. Debug Flutter qua Dart, engine và native plugin

### 8.1. Phân biệt framework, engine và embedder

Flutter app có Dart framework/widget layer, Dart runtime/isolate, Flutter engine, platform embedder và native plugins. Lỗi có thể ở widget/state, Dart async, engine/rendering, platform channel hoặc Kotlin/Swift plugin. Xác định layer trước khi đổi widget hay plugin.

### 8.2. Flutter DevTools

DevTools hỗ trợ Flutter/Dart debugging, inspector, timeline/performance, memory, CPU profiler và network view tùy tool/version. Dùng widget inspector cho layout/state; timeline cho jank/frame work; memory profiler cho allocations/leaks; debugger cho async stack. DevTools trong debug/profile có thể khác production; profile trên thiết bị/build đại diện.

### 8.3. Widget rebuild không đồng nghĩa lỗi

Rebuild có thể là expected; tìm excessive rebuild, expensive build/layout/paint, unstable keys hoặc state ownership. Dùng performance overlay/timeline và widget inspector; không tối ưu chỉ vì thấy build method được gọi nhiều lần. Đo frame budget và user-visible jank.

### 8.4. Dart async errors và zones

Phân biệt synchronous exception, Future error, Stream error và uncaught isolate error. Error handler ở một layer không tự bắt mọi lỗi ở isolate khác hoặc native plugin. Gắn context/operation ID ở async boundary; preserve stack trace khi rethrow/wrap.

### 8.5. Platform channels là boundary có schema

StandardMethodChannel/EventChannel truyền message giữa Dart và native. Kiểm channel name, method/event name, argument type, nullability, codec support, thread/queue và callback lifecycle. Không gửi object tùy ý hoặc dựa vào implicit cast không được contract định nghĩa.

### 8.6. MethodChannel error mapping

~~~dart
const channel = MethodChannel('com.example.fieldnotes/attachments');

Future<String?> exportAttachment(String attachmentId) async {
  try {
    return await channel.invokeMethod<String>(
      'exportAttachment',
      {'attachmentId': attachmentId},
    );
  } on PlatformException catch (error, stackTrace) {
    // Preserve a safe code and diagnostic context.
    reportBoundaryFailure(
      code: error.code,
      stackTrace: stackTrace,
    );
    rethrow;
  } on MissingPluginException {
    throw const AttachmentCapabilityUnavailable();
  }
}
~~~

Ví dụ minh họa: `reportBoundaryFailure` và domain error là pseudocode. Không log `error.message` nếu có thể chứa path/PII. `MissingPluginException` có thể là registration/build integration issue hoặc capability không có; không map thành user cancellation.

### 8.7. Native plugin lifecycle

Plugin có thể giữ Activity/ViewController, event listener, observer, file handle hoặc callback. Kiểm register/unregister, detach/reattach, scene changes, permission result và engine restart. Không giữ Activity cũ sau configuration change; iOS plugin cũng cần quản lý view controller/presenter lifecycle.

### 8.8. Flutter frame timing và platform views

Platform views/hybrid composition có rendering, gesture và accessibility tradeoffs theo platform/version. Nếu chỉ một màn hình jank, đo timeline, raster/UI thread, texture/platform view và native view hierarchy. Không mặc định mọi frame drop do Dart code.

### 8.9. Isolates và message passing

Dart isolate có memory riêng; dữ liệu đi qua message/sendable semantics. Kiểm serialization/copy cost, cancellation và lifecycle của isolate. Một isolate crash hoặc task không gửi kết quả có thể trông như UI spinner; trace start/complete/error và timeout rõ.

### 8.10. Flutter integration tests và native tests

Flutter widget tests kiểm UI logic; integration tests kiểm app flow; native plugin cần Android instrumentation/iOS XCTest khi behavior phụ thuộc OS API. Mock channel không kiểm permission dialog thật, URI grants, native threading hoặc lifecycle.

### 8.11. Flutter release artifacts

Ghi Flutter/Dart SDK version, engine revision, plugin versions, build mode, obfuscation/symbol output, Android mapping/NDK symbols và iOS dSYM. Test signed release artifact trên physical device. Khi crash chỉ xuất hiện ở release, kiểm obfuscation, tree shaking, plugin registration và ABI.

### 8.12. Khi nào chuyển xuống native debugger

Nếu Dart logs dừng ở platform call, native completion không xuất hiện, hoặc crash stack có Kotlin/Swift/engine frames, mở Android Studio/Xcode native debugger và xem plugin source. Ghi operation ID ở cả hai phía bridge để xác nhận request/result. Không tiếp tục sửa Dart UI khi evidence nằm ở native layer.

## 9. Debug React Native qua JavaScript, JSI và native modules

### 9.1. Vẽ runtime path đang dùng

React Native behavior phụ thuộc phiên bản RN, Hermes/JSC, old/new architecture, Fabric, TurboModules và libraries. Trước khi debug, ghi exact RN version, engine, architecture flags, native module versions và build config. Không giả mọi app RN còn dùng cùng một legacy bridge path.

### 9.2. JavaScript thread và UI/native threads

Một UI lag có thể do JS thread bận, main/UI thread bận, layout/commit work hoặc native rendering. Dùng profiler/performance tooling phù hợp version, React DevTools/Flipper nếu dự án tích hợp và native profiler. Đo frame drops và interaction latency; không kết luận “JS chậm” chỉ từ spinner.

### 9.3. Metro và production bundle

Metro dev server, Fast Refresh và development bundle không đại diện production bundle. Release bundle có minification/optimization, Hermes bytecode/source map và native build khác. Tái hiện bằng release-like artifact; giữ source maps đúng bundle ID.

### 9.4. Hermes stack traces và source maps

Nếu production dùng Hermes, dùng symbolication/source-map flow tương thích với đúng RN/Hermes version. Giữ source map, bundle hash, build ID và engine version. Source map của JS bundle khác hoặc build debug không giải mã chính xác production frames.

### 9.5. Promise và event emitter contract

Native module có thể trả Promise hoặc phát event. Kiểm settle đúng một lần, event subscription/unsubscription, thread và module lifecycle. Promise không resolve/reject khiến UI chờ mãi; event listener không remove có thể tạo duplicate callbacks hoặc leak.

### 9.6. Native module boundary

~~~typescript
type AttachmentResult =
  | {status: 'selected'; attachmentId: string}
  | {status: 'cancelled'}
  | {status: 'unavailable'; reason: string};

interface NativeAttachmentModule {
  pickAttachment(): Promise<AttachmentResult>;
}
~~~

Đây là TypeScript contract minh họa. Native implementation Kotlin/Swift phải trả đúng schema, map cancel riêng với denied/failure và không expose temporary path như permanent ID. Kiểm nullability/enum serialization trên cả hai platform.

### 9.7. JSI/TurboModules và threading

JSI/TurboModules có thể thay đổi cách gọi và execution semantics so với bridge cũ. Kiểm method sync/async, thread affinity, object lifetime và data ownership theo codegen/spec của phiên bản. Không giả một native method sync là miễn phí; nó có thể block JS/runtime hoặc truy cập sai queue.

### 9.8. Fabric và native UI components

Fabric renderer/Native components có lifecycle/layout/measurement interactions. Nếu component crash hoặc measure sai, inspect native view tree, props/state diff và renderer version. Snapshot UI không phát hiện mọi threading/lifecycle issues; test scroll, mount/unmount, navigation và background transitions.

### 9.9. Navigation libraries và gestures

Navigation stack, native-stack, modal, edge swipe và Android Back handling phụ thuộc library/OS. Ghi version và configuration; test interactive pop, predictive Back, nested navigators, app links và state restoration. Một library có native implementation có thể behavior khác custom JS navigator.

### 9.10. React hooks và stale closures

Một event callback giữ state cũ có thể khiến native event handler dùng stale closure. Kiểm dependency arrays, refs, subscription cleanup và effect lifecycle. Không fix bằng cách thêm mọi state vào dependency nếu điều đó tạo register/unregister liên tục; xác định lifecycle mong muốn.

### 9.11. Native crash không xuất hiện trong JS catch

Segfault, abort, watchdog termination hoặc native module crash có thể kết thúc process trước khi JS error handler chạy. Dùng Android logcat/tombstone và iOS crash report/dSYM; correlate thời điểm với JS breadcrumbs và native module logs.

### 9.12. React Native release diagnostics

Lưu JS bundle/source maps, Hermes artifacts, Android R8 mapping/NDK symbols, iOS dSYM, exact lockfile và native dependency graph. Kiểm debug/release architecture settings, codegen output và plugin registration. Một build chỉ lỗi khi minify cần so artifact/stack map chính xác.

## 10. Debug Kotlin Multiplatform và Swift interoperability

### 10.1. Phân biệt shared Kotlin và platform source sets

KMP thường có commonMain và source sets theo platform. Nếu Android/iOS cùng sai với input giống nhau, xem shared code; nếu chỉ iOS sai, kiểm iosMain/Native interop/Swift caller; nếu chỉ Android sai, kiểm androidMain/Android SDK. Không giả commonMain là toàn bộ implementation.

### 10.2. expect/actual contract

~~~kotlin
// commonMain
expect class PlatformClock {
    fun nowEpochMillis(): Long
}

// androidMain / iosMain each provide an actual implementation.
~~~

Ví dụ minh họa. Kiểm units, timezone/monotonic vs wall clock semantics, thread safety và API availability của actual implementations. Hai actual cùng compile nhưng có thể trả semantics khác nhau.

### 10.3. Kotlin exceptions qua Swift

Swift caller có thể thấy Kotlin exceptions theo export/interop rules của Kotlin/Native. Kiểm declared `@Throws`, NSError/error bridging và call sites; không giả mọi exception tự động thành Swift Error theo cách mong muốn. Preserve error code/cause và test API contract từ Swift.

### 10.4. Nullability và collection mapping

Kotlin nullable/non-null, generics, collection mutability và Objective-C/Swift importer có thể map khác nhau. Kiểm API header/framework export và Swift types thực tế; tránh force unwrap vì giả định compiler contract. Test null/empty/malformed values qua boundary.

### 10.5. Coroutines và cancellation interop

Shared suspend functions có thể được expose qua generated interop patterns/wrappers tùy Kotlin version. Kiểm cancellation propagation, scope ownership, main dispatcher availability, task cancellation khi view disappear và error mapping. Không để coroutine không còn consumer tiếp tục giữ resource hoặc mutate state cũ.

### 10.6. Memory ownership và Objective-C/Swift ARC

Kotlin/Native memory management và Swift ARC có interop/lifetime considerations. Kiểm retain cycles qua callbacks/delegates, captured closures, long-lived listeners và object ownership. Dùng Instruments/Leaks/Allocations cùng Kotlin/Native diagnostics phù hợp; không suy memory leak chỉ từ heap snapshot đơn lẻ.

### 10.7. Date/time và numeric semantics

Common code có thể dùng Instant/LocalDate/TimeZone types nhưng actual conversion/UI formatter trên platform khác nhau. Kiểm timezone, locale, daylight saving, precision, decimal/rounding và calendar. Không lưu localized display string làm source of truth.

### 10.8. Shared networking và native networking

Nếu Ktor/OkHttp/Darwin engine khác nhau, ghi engine, TLS/proxy/cookie/cache config và platform network stack. Một API issue chỉ iOS có thể nằm ở Darwin engine/ATS/URLSession; Android có thể nằm OkHttp/network security config. Dùng cùng contract tests nhưng giữ diagnostics theo engine.

### 10.9. Xcode/Gradle build integration

KMP framework link, CocoaPods/Swift Package integration, Gradle plugin, Xcode build phases và architecture slices có thể gây lỗi chỉ trên CI/archive. Ghi Gradle/Kotlin/Xcode versions, framework linkage mode, target architectures và exact build logs. Test archive/release configuration, không chỉ simulator debug.

### 10.10. KMP UI lựa chọn độc lập

Shared Kotlin domain không buộc dùng shared UI. Compose Multiplatform, SwiftUI hoặc UIKit có thể được chọn theo product constraints. Nếu native UI gọi shared use case, debug flow qua Swift/Kotlin boundary; nếu shared UI, thêm test accessibility/navigation/system integrations trên cả hai.

### 10.11. KMP test strategy

Common tests kiểm business logic/serialization; Android tests kiểm Android actual; iOS tests kiểm Native actual/Swift interop; integration tests kiểm framework consumers. Không coi common test pass là evidence iOS compile/runtime pass.

### 10.12. Release diagnostics cho KMP

Lưu Kotlin compiler/plugin version, framework binary, dSYM, Gradle/Xcode build IDs, target architectures và generated API headers. Khi crash có Kotlin frame, symbolicate đúng framework binary; không dùng symbols của archive khác.

## 11. Native Android và iOS toolchains

### 11.1. Android Studio debugger và Logcat

Dùng breakpoints, variable/watch, coroutine debugging nếu tooling hỗ trợ, Logcat filters và exact process/package. Logcat là stream nhiều process/tag; filter theo PID/tag/request ID. Với crash native, kiểm tombstone/NDK symbols; với ANR, lấy traces/thread stacks và xác định main thread đang chờ gì.

### 11.2. Android Profiler

CPU profiler tìm hot paths; memory profiler tìm allocation/retention; network inspector hỗ trợ request timing; energy/background diagnostics giúp hiểu wakeups. Profile trên build/device gần production và workload đại diện. Debugger/heap capture có overhead, ghi rõ điều kiện đo.

### 11.3. StrictMode và lifecycle diagnostics

StrictMode có thể phát hiện disk/network work trên main thread và một số resource misuse trong development. Dùng để tìm vi phạm, không tắt cảnh báo chỉ để log sạch. Lifecycle logs cần ghi Activity/process transitions, task/work IDs và state restoration, không ghi toàn bộ view state nhạy cảm.

### 11.4. Xcode debugger và device console

Dùng breakpoints, LLDB, view hierarchy debugger, device console và crash reports. Kiểm thread, main actor, queue, exception, signal và exact app build. Nếu crash trong framework/SDK bên thứ ba, cần symbol/source version của dependency tương ứng.

### 11.5. Instruments

Time Profiler, Allocations, Leaks, Network, Energy Log, Core Animation và các Instruments khác giúp tách CPU, memory, network, energy và rendering. Chọn instrument theo hypothesis; capture ngắn có marker/operation ID và workload rõ. Không chạy mọi instrument cùng lúc nếu overhead làm thay đổi symptom.

### 11.6. os_log và signposts

Structured logging và signposts giúp đo intervals/events trên Apple platforms. Dùng privacy annotations/redaction; signpost operation spans như image decode/upload. Correlate với shared operation ID. Không dùng os_log để ghi raw user content.

### 11.7. Main thread và MainActor

UIKit/SwiftUI UI updates cần đúng main actor/thread semantics. Một callback từ background URLSession/plugin có thể tới queue khác; dispatch về đúng context trước khi cập nhật UI. Tránh dispatch sync gây deadlock hoặc giữ main thread chờ network/file I/O.

### 11.8. Memory pressure và termination

iOS có thể terminate app vì memory pressure; Android có thể kill process/LMK. Không phải lúc nào cũng có crash stack. Kiểm memory footprint, image decode/cache, retained closures, large lists, background task và lifecycle restoration. Metric process exit/termination có thể không đủ để chỉ root cause.

### 11.9. Network diagnostics theo platform

Android network security config, certificate pinning, proxy/VPN và OkHttp interceptors khác iOS ATS/URLSession/trust evaluation. Ghi DNS/connect/TLS/TTFB/read phases nếu tool cho phép; không log request bodies/tokens. Test captive portal, certificate expiry, proxy và IPv4/IPv6 paths.

### 11.10. Device vs simulator/emulator

Simulator/emulator không mô phỏng hoàn toàn camera, biometric, radio, background scheduling, battery, memory pressure, vendor firmware và input methods. Dùng chúng cho automation/coverage nhanh; physical devices cho các lỗi phụ thuộc hardware, OS services, gestures và timing.

### 11.11. Native dependency inventory

Ghi Gradle dependency tree, CocoaPods/Swift Package resolved versions, ABI slices, minimum OS, target SDK và transitive dependencies. Khi lỗi xuất hiện sau update, diff lockfiles/build artifacts. Không cập nhật toàn bộ dependencies trong một patch điều tra nếu chưa có baseline.

### 11.12. Debug bundle an toàn

Một support bundle hữu ích có app/build fingerprint, OS/device class, operation/request IDs, error categories, sanitized breadcrumbs, timestamps/durations và relevant symbolication IDs. Không mặc định đính database, screenshots, tokens, attachments hoặc raw logs. Có consent, redaction, expiry và secure transfer.

## 12. Debug network, API và backend như một distributed system

### 12.1. Tách các giai đoạn của request

Đo DNS lookup, socket connect, TLS handshake, request write, server queue/processing, response first byte và response body read nếu client stack hỗ trợ. Một “request took 20 seconds” không chỉ ra chậm ở client, network, gateway hay database. Ghi phase durations và server spans.

### 12.2. Phân biệt connect timeout và read timeout

Connect timeout xảy ra trước khi kết nối được thiết lập; read/response timeout xảy ra khi client chờ dữ liệu. Request có thể đã được server nhận/commit trước khi client timeout. Mapping lỗi phải giữ phase và retryability; không map tất cả thành “network unavailable”.

### 12.3. HTTP status không phải toàn bộ error semantics

401 có thể là token hết hạn; 403 là không đủ quyền; 404 có thể che giấu resource không tồn tại/không được phép; 409 conflict; 422 validation; 429 rate limit; 5xx server failure. Contract phải định nghĩa code ổn định và không suy retry chỉ từ status. Một số API dùng status khác theo design, nên client theo contract cụ thể.

### 12.4. Token refresh và request replay

Nếu token refresh xảy ra đồng thời nhiều request, kiểm single-flight refresh, cancellation và replay policy. Không retry mutation mù sau 401/timeout nếu chưa bảo đảm idempotency. Token refresh failure phải chuyển session state đúng và tránh loop vô hạn.

### 12.5. Gateway và service mesh

Một request có thể đi qua API gateway, auth service, rate limiter, queue và downstream services. Distributed trace giúp tìm span chậm/lỗi; request ID giúp tìm log; operation ID giúp tìm business transaction. Nếu trace sampling bỏ request, dùng server audit/receipt có retention phù hợp.

### 12.6. Database transaction và receipt

Backend nên có transaction/operation record để biết commit outcome. Nếu response mất sau commit, client có thể query status theo operation/idempotency key. Đừng trả success trước khi dữ liệu bền theo guarantee của hệ thống; đừng báo failure chỉ vì client socket đóng sau commit.

### 12.7. API schema evolution

Field mới, enum mới, nullability, numeric format và timestamp precision có thể làm client cũ parse fail. Dùng tolerant reader có chủ đích cho unknown fields/enums, nhưng không default unknown authorization/business states thành success. Contract tests chạy với client versions còn hỗ trợ.

### 12.8. Retry và backoff

Retry transient errors với exponential backoff + jitter, cap attempts/age và respect Retry-After nếu contract quy định. Không retry permanent validation/forbidden/cancelled errors. Background scheduler có thể tự retry; tránh app layer và HTTP client cùng retry khiến attempt count nhân lên.

### 12.9. Offline-first diagnostics

Ghi local outbox state, created time, attempt count, last error category, next eligible time và server receipt. Tách “đã lưu trên thiết bị”, “đã xếp hàng”, “đã gửi”, “server đã xác nhận”. UX không dùng một trạng thái “Saved” mơ hồ cho cả local và remote.

### 12.10. Network replay có privacy controls

HAR/proxy captures có thể chứa auth headers, cookies, query params và personal data. Dùng test account/synthetic data, scrub trước khi chia sẻ và secure store. Không yêu cầu người dùng bật TLS interception hoặc gửi production traffic raw nếu không có consent/security review.

### 12.11. Clock skew và timestamp

Thiết bị có thể sai clock/timezone; dùng monotonic clock cho durations, server timestamps/sequence cho ordering có thẩm quyền. Ghi UTC event time và ingestion time riêng. Không so timestamp local để quyết định hai operations có causal relation.

### 12.12. Backend deploy correlation

Ghi server release/build/config/region và feature flag state. Khi mobile bug bắt đầu sau deploy, so deploy window với affected operation IDs. Một API version có thể route tới nhiều service versions trong rollout; trace cần ghi deployment identity.

## 13. Debug concurrency, lifecycle và local persistence

### 13.1. State machine giúp phát hiện illegal transitions

Định nghĩa trạng thái hợp lệ cho upload/editor/auth/session; log transition từ/to với operation ID và cause. Ví dụ không cho chuyển Confirmed → Sending chỉ vì retry callback đến muộn. State reducer có thể reject transition cũ và ghi diagnostic.

### 13.2. Race giữa response và navigation

User rời màn, mở report khác, rồi response report cũ tới. Nếu callback update state toàn cục, UI mới có thể bị ghi đè. Scope state theo entity/operation, cancel work không cần thiết và kiểm generation/identity trước khi apply. Cancellation không đồng nghĩa server operation đã bị hủy.

### 13.3. Main thread/UI thread violations

Android disk/network trên main thread có thể gây jank/ANR; iOS main actor blocking gây hang. Profile call stacks và I/O. Không chỉ thêm dispatcher/task mới mà bỏ qua shared mutable state hoặc lifecycle; xác định ownership/thread-safety.

### 13.4. Deadlock và lock contention

Deadlock có thể xuất hiện khi synchronous bridge call chờ main thread trong khi main thread chờ callback/lock. Ghi thread stacks, lock owners và wait graph. Tránh blocking waits trên UI/JS/Dart main execution context; dùng async APIs và explicit queue contracts.

### 13.5. Cancellation propagation

Khi user đóng screen, coroutine/task/Future/Promise có thể cancel, nhưng native request hoặc server job vẫn chạy. Xác định cancellation boundary: UI observation, local work, network transport hay business operation. Nếu server mutation đã commit, cần reconcile thay vì giả cancel rollback.

### 13.6. Listener/subscription leaks

EventChannel, JS event emitter, NotificationCenter, Flow/Stream và delegate có thể giữ object sau screen dispose. Đảm bảo subscribe/unsubscribe cặp đôi, tránh closure retain cycle và test repeated navigation/mount/unmount. Memory leak thường tích lũy chậm, cần heap snapshots/allocations.

### 13.7. Background/resume races

App có thể resume trong khi worker cũ vẫn chạy hoặc callback đến sau logout. Gắn account/session generation vào job; kiểm lại authorization trước khi commit local UI state. Không để worker account A ghi cache namespace của account B.

### 13.8. Database locking và migration

SQLite/Core Data/Room/SwiftData có concurrency/transaction rules khác. Log transaction duration, busy/locked error, schema version và migration step. Không mở cùng DB connection không thread-safe qua nhiều workers. Migration phải atomic/resumable; test process death ở giữa.

### 13.9. File/resource lifecycle

Temporary picker URLs, file descriptors, streams, camera sessions và native handles có lifetime. Copy file vào app-managed storage nếu cần dùng lâu dài, kiểm dung lượng/quota và encryption/protection. Release resources khi không còn owner; test permission revoke và app restart.

### 13.10. Memory pressure và image pipelines

Ảnh lớn có thể decode thành bitmap gấp nhiều lần file size; cache nhiều kích cỡ hoặc giữ reference trong closures làm OOM. Log dimensions/byte counts (không image content), profile allocations, downsample và bound cache. Không tăng heap limit như giải pháp duy nhất.

### 13.11. Timeouts trong nested layers

UI deadline, repository timeout, HTTP timeout, scheduler runtime và server deadline cần có hierarchy. Nếu UI timeout 5s nhưng HTTP 30s, user có thể retry trong khi request cũ vẫn chạy. Chọn deadline propagation và operation state; log timeout layer cụ thể.

### 13.12. Deterministic concurrency tests

Dùng fake clock, controlled dispatcher/scheduler, fake network và latches/test channels để tạo ordering: response out of order, cancel before/after send, process restart, duplicate worker. Tránh test dựa `sleep(1000)` vì timing flakiness; kiểm state/event contract.

## 14. Test kỹ thuật và môi trường tái hiện

### 14.1. Tạo reproduction bundle tối thiểu

Một bundle có synthetic account/fixture, exact app build, OS/device, feature flags, API environment, plugin lockfile, steps, operation IDs và expected/actual. Loại bỏ PII/secrets. Reproduction cần đủ thông tin để một kỹ sư khác chạy lại mà không phải hỏi lại môi trường.

### 14.2. Giữ biến số cố định

Khi so Android/iOS, dùng cùng backend dataset, account role, operation payload, feature flags và network conditions nếu có thể. Chỉ đổi một trục mỗi lần. Nếu cần đổi nhiều yếu tố, ghi ma trận factorial hoặc thứ tự thử để biết effect.

### 14.3. Fake clock và deterministic scheduler

Test token expiry, retry backoff, notification scheduling và date boundaries bằng fake clock thay chờ thời gian thật. Với background OS scheduler, unit test deterministic không thay device tests; ghi rõ phần nào mocked và phần nào được xác minh integration.

### 14.4. Network fault injection

Thử DNS fail, TLS failure, connect timeout, response timeout, partial body, connection drop after server commit, 401 refresh, 403, 409, 429, 5xx và offline. Dùng synthetic endpoints/test proxy an toàn; không inject faults vào production user traffic.

### 14.5. Permission/lifecycle matrix

Test granted, denied, limited, one-time, revoked, Settings round trip, background, process death, app update và account switch. Permission states thay đổi theo OS; dùng physical devices cho prompt/Settings behavior thật.

### 14.6. Contract tests ở mỗi boundary

Test schema serialization, null/unknown fields, enum evolution, cancellation, timeout, error mapping, idempotency, thread/callback semantics và resource lifetime. Consumer-driven contracts có ích khi mobile/backend release độc lập.

### 14.7. Golden logs và trace assertions

Trong test environment, assert operation ID được propagate qua UI/repository/network/server receipt; assert log fields không chứa secrets. Không assert timestamp tuyệt đối hoặc internal span order không ổn định; assert causal links và state transitions.

### 14.8. Fuzz và property-based testing

Fuzz JSON/API payload, file metadata, URI/path, locale/date, malformed response và event sequences. Giới hạn size/CPU; lưu seed để reproduce. Không dùng fuzz payload có PII hoặc ghi raw malicious content vào public logs.

### 14.9. Test build variants

Debug, profile/release, minified, signed, staging/production-like config và ABI/architecture cần test theo risk. Giữ mapping/symbols cho từng build. Không assume compile pass là runtime integration pass.

### 14.10. Test plugin/framework upgrade

Nâng một dependency một lần, đọc changelog/breaking changes, chạy focused regression suite và compare crash/performance metrics. Lockfile và build cache phải reproducible; không để CI resolve dependency version trôi nổi.

### 14.11. Observability test là một test

Kiểm error event có code, operation/request IDs, build fingerprint, platform, duration và trace context; đảm bảo redact. Nếu lỗi xảy ra nhưng dashboard không correlate được, đó là observability defect cần ticket riêng.

### 14.12. Không để instrumentation thay đổi behavior

Logging synchronous, expensive serialization hoặc debug overlay có thể làm timing khác và che race. Dùng bounded asynchronous logging, sampling và profile overhead. Reproduce cả với telemetry configuration production-like.

## 15. Ước lượng và giảm chi phí debug

### 15.1. Ước lượng theo risk, không theo số lớp đơn thuần

Chấm từng feature theo: số boundaries, số runtimes, native capability usage, lifecycle/background involvement, offline persistence, security impact, OS/version matrix, observability maturity và release complexity. Feature có camera + file provider + background upload + server transaction thường có debug risk cao hơn một static content screen dù số module ít.

### 15.2. Cost score minh họa

Có thể dùng thang 1–5 theo hướng **điểm càng cao thì debug risk/cost càng cao**:

| Chiều | 1 — rủi ro thấp | 5 — rủi ro cao |
| --- | --- | --- |
| Boundary count | 1–2 boundary | Nhiều bridge/service/storage hops |
| Runtime diversity | Một runtime | JS/Dart/Kotlin/Swift/native/backend |
| Lifecycle | Foreground only | Process death/background/multi-scene |
| Reproducibility | Deterministic | Phụ thuộc device/network/timing |
| Observability gap | Correlated logs/traces, symbols đầy đủ | Logs rời rạc, thiếu IDs/symbols |
| Release | Một build path | Nhiều flavors/ABI/entitlements |

Impact (cosmetic đến data loss/security/duplicate operations) là **mức độ nghiêm trọng riêng**, dùng để ưu tiên và đặt weight; không cộng vào average của 6 chiều trừ khi scorecard của nhóm định nghĩa rõ một chiều impact thứ bảy. Điểm là công cụ ưu tiên đầu tư, không phải xác suất defect hoặc dự báo giờ chính xác. Có thể dùng tổng có trọng số; ghi trọng số theo product risk.

### 15.3. Tính chi phí expected

\[
E(C) = P(\text{incident}) \times
E(\text{engineering hours} + \text{support} + \text{release impact})
\]

Observability/contract tests làm giảm chi phí điều tra khi incident xảy ra; test/architecture có thể giảm xác suất incident. Không gộp cost của data loss/privacy impact vào engineering hours nếu business cần đánh giá riêng.

### 15.4. Đầu tư observability theo điểm mù

Ưu tiên boundary có high impact và low visibility: mutation API, auth, native file/permission, background scheduler, local DB migration và cross-account cache. Không instrument mọi function; instrument nơi ownership/control/data đổi và nơi lỗi khó tái hiện.

### 15.5. Contract-first integration

Trước khi hai nhóm implement song song, định nghĩa schema, error categories, timeout/cancellation, thread, resource lifetime và version compatibility. Tạo contract tests/mock fixtures. Điều này giảm thời gian chờ nhau và tránh debug integration khi assumptions khác nhau.

### 15.6. Golden journeys và failure scenarios

Mỗi critical feature có golden journey success, cancel, permission denied, offline, timeout-after-commit, process death, account switch và upgrade. Dùng cùng business fixtures trên Android/iOS, platform steps riêng. Failure scenarios thường phát hiện integration defects tốt hơn happy path đơn lẻ.

### 15.7. Giảm handoffs

Một issue cần một incident/feature owner điều phối; các layer owners cung cấp evidence ở boundary của họ. Không ping từng team tuần tự mà không có operation ID, repro và last-known-good boundary. Triage shared call ngắn khi cần, với evidence được chuẩn bị trước.

### 15.8. Runbook trước khi incident xảy ra

Runbook cần query/dashboard, cách lấy symbols, build metadata, test account, safe repro, rollback/kill switch và escalation owner. Nếu chỉ viết sau incident, nhóm đã trả học phí bằng thời gian outage.

### 15.9. Theo dõi debug friction

Ghi số incident không tái hiện được, số handoff, thời gian chờ symbolication, thiếu source map, thiếu build ID, không có device phù hợp và lỗi do version skew. Những con số này chỉ ra đầu tư tiếp theo: instrumentation, CI artifact retention, device lab hoặc contract tests.

### 15.10. Không instrument quá mức

Telemetry có cost CPU, battery, network, storage, privacy review và dashboard maintenance. Chọn event có diagnostic value, sample success flows, preserve errors/slow traces theo policy, bound buffers và retention. Instrumentation phải có owner và kiểm overhead.

### 15.11. Debuggability là tiêu chí chọn framework

Đánh giá trước khi chọn: có debugger/profiler ổn định không; production crash symbolication có dễ không; source maps/symbols được lưu thế nào; native plugins có owner không; CI build reproducible không; OS upgrade có cadence hỗ trợ; team có kỹ năng debug mọi runtime không. Một demo chạy được chưa chứng minh stack có thể vận hành.

### 15.12. Kế hoạch cải thiện theo mức trưởng thành

| Mức | Năng lực | Ưu tiên tiếp theo |
| --- | --- | --- |
| 1 — Reactive | User reports, raw logs | Build fingerprint, error taxonomy |
| 2 — Correlated | Operation/request IDs | Structured logs, symbols/source maps |
| 3 — Observable | Metrics, traces, crash dashboards | Boundary contract tests |
| 4 — Reproducible | Golden journeys, device/version matrix | Fault injection, deterministic tests |
| 5 — Preventive | SLO/error budgets, release gates | Continuous cost review and dependency ownership |

Không cần triển khai tất cả một lần. Chọn feature có impact cao, thiết lập baseline, cải thiện một điểm mù và đo lại thời gian triage.

## 16. Ma trận 80 ca kiểm thử debug xuyên lớp D01–D80

**D01–D80 là kế hoạch kiểm thử độc lập, chưa được chạy.** Mỗi ca reset fixture và operation state; không cộng dồn counts hoặc giả định ca trước đã chạy. Khi thực thi, ghi run ID, app/build/runtime/OS, plugin/API versions, operation/request IDs, expected, actual, evidence và status. Chỉ đánh **PASS** khi có actual evidence; chưa chạy là **NOT RUN**; không áp dụng là **N/A** kèm lý do.

### 16.1. D01–D10 — Boundary và correlation

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **D01** | Submit tạo operation ID, đi qua repository và API. | Cùng operation ID tới server/receipt. |
| **D02** | Một operation retry hai lần. | Request IDs khác, operation/idempotency key giữ nguyên. |
| **D03** | Background worker restart sau process death. | Đọc lại operation ID từ durable outbox. |
| **D04** | Native plugin nhận request từ shared layer. | Boundary log có method, build, operation ID. |
| **D05** | Backend trả request/correlation ID. | Client lưu và hiển thị trong diagnostics an toàn. |
| **D06** | Một log event có token giả lập trong payload. | Redaction loại secret trước khi export. |
| **D07** | Trace context đi qua gateway/service. | Trace/span links đúng chuẩn và không tự tạo trace mới tùy tiện. |
| **D08** | Metrics theo route và platform. | Không có user/report/request ID làm metric labels. |
| **D09** | App offline buffer telemetry. | Buffer bounded; business outbox không bị chiếm chỗ. |
| **D10** | Hai account dùng cùng thiết bị. | Diagnostics không làm lộ chéo session/private context. |

### 16.2. D11–D20 — Error contract và request outcomes

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **D11** | Native picker user cancel. | Result Cancelled, không retry như failure. |
| **D12** | Native capability không được cài/register. | Typed Unavailable, không trả empty success. |
| **D13** | Permission denied. | Permission category riêng và fallback. |
| **D14** | API trả validation error. | Field/code map đúng, giữ input. |
| **D15** | API trả 401 và refresh token thành công. | Refresh single-flight/replay theo policy. |
| **D16** | API trả 403. | Không retry vô hạn; ACL failure rõ. |
| **D17** | API trả 429 với Retry-After. | Backoff tôn trọng contract/Retry-After. |
| **D18** | Request timeout trước khi gửi. | Không suy server đã nhận; phase rõ. |
| **D19** | Response timeout sau server commit. | Outcome Unknown/Reconcile, không duplicate. |
| **D20** | User cancel sau khi request đã gửi. | UI cancellation không giả rollback server; reconcile. |

### 16.3. D21–D30 — Flutter

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **D21** | Dart Future ném exception trong submit. | Error category/stack giữ context. |
| **D22** | Stream subscription bị dispose khi rời screen. | Listener không tiếp tục mutate UI/leak. |
| **D23** | MethodChannel argument có type sai. | Contract failure rõ ở boundary. |
| **D24** | Native plugin không gọi completion callback. | Timeout/watchdog diagnostics nhận ra missing callback. |
| **D25** | Native plugin trả PlatformException. | Safe code/cause được map, không log PII. |
| **D26** | Flutter release có obfuscation. | Stack symbolicate bằng symbols đúng build. |
| **D27** | Flutter frame jank trên platform view. | Timeline phân biệt Dart/raster/native work. |
| **D28** | Isolate xử lý file lớn. | Progress/error/cancel có correlation. |
| **D29** | Plugin Activity detach/reattach. | Không giữ Activity cũ hoặc mất callback. |
| **D30** | Debug pass nhưng release plugin registration lỗi. | Release-like test phát hiện và ghi build fingerprint. |

### 16.4. D31–D40 — React Native

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **D31** | JS promise native module không settle. | Timeout/boundary monitor báo pending. |
| **D32** | Native event listener đăng ký qua nhiều lần mount. | Cleanup đúng, không duplicate event. |
| **D33** | Hermes production crash. | Source map/bundle ID đúng để symbolicate. |
| **D34** | JS thread bận trong interaction. | Profiler chỉ ra JS bottleneck. |
| **D35** | UI/main thread bận trong native module. | Native profiler xác định main-thread work. |
| **D36** | TurboModule sync method xử lý chậm. | Thread blocking được đo và sửa contract. |
| **D37** | React effect dùng stale closure. | Regression test xác nhận current state/generation. |
| **D38** | Native module trả null/enum mới. | Schema evolution không crash hoặc default sai. |
| **D39** | New architecture flag khác giữa CI và local. | Build fingerprint/config phát hiện mismatch. |
| **D40** | RN library upgrade đổi navigation gesture. | Platform regression suite bắt thay đổi. |

### 16.5. D41–D50 — Kotlin Multiplatform và native interop

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **D41** | Common domain trả cùng input trên Android/iOS. | Business result giống nhau. |
| **D42** | expect/actual clock dùng wall vs monotonic. | Contract/test phát hiện semantics sai. |
| **D43** | Kotlin exception đi qua Swift. | Error mapping/declared throws rõ. |
| **D44** | Nullable Kotlin value được Swift caller unwrap. | Nullability contract không crash. |
| **D45** | Suspend function bị Swift task cancel. | Cancellation propagation theo contract. |
| **D46** | Callback retain cycle trong Native framework. | Instruments/Kotlin diagnostics tìm được ownership leak. |
| **D47** | Darwin network engine lỗi TLS. | Platform-specific engine diagnostics rõ. |
| **D48** | Framework dSYM không khớp archive. | UUID check ngăn symbolication sai. |
| **D49** | Xcode/Gradle CI framework linkage fail. | Exact toolchain/target architecture ghi lại. |
| **D50** | Common tests pass nhưng iOS actual sai. | iOS platform test bắt lỗi; không coi common pass đủ. |

### 16.6. D51–D60 — Native Android/iOS, symbols và profiling

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **D51** | Android R8 release crash. | Mapping đúng build deobfuscate stack. |
| **D52** | Android NDK native crash. | Tombstone/ABI symbols xác định frame. |
| **D53** | Android ANR main thread chờ lock. | ANR traces chỉ ra wait/owner. |
| **D54** | iOS crash report thiếu dSYM. | UUID/artifact check báo thiếu symbol. |
| **D55** | iOS hang do main actor blocking. | Instruments/stack samples xác định call. |
| **D56** | Memory leak sau 100 lần mở/đóng editor. | Allocation/Leaks evidence xác định retain path. |
| **D57** | Image pipeline OOM. | Dimensions/allocations và bounded cache được đo. |
| **D58** | Debug build không lỗi, signed release lỗi. | Reproduction dùng exact release artifact/config. |
| **D59** | Device thật lỗi camera, simulator pass. | Hardware/device matrix xác định capability. |
| **D60** | Support bundle có token giả lập. | Redaction/access/retention test pass. |

### 16.7. D61–D70 — Backend, network, persistence và lifecycle

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **D61** | DNS/TLS connect fail. | Error phase không bị map thành server commit. |
| **D62** | Partial response body. | Parser/transport error phân biệt timeout. |
| **D63** | Server commit, response bị drop. | Receipt lookup/idempotency trả cùng operation. |
| **D64** | API thêm enum/field mới. | Old client không crash/default authorization sai. |
| **D65** | SQLite migration bị process kill giữa chừng. | Transaction/resume/rollback an toàn. |
| **D66** | Two workers update cùng row. | Conflict/locking được xử lý deterministic. |
| **D67** | Account A logout khi worker đang chạy. | Worker không ghi data vào namespace B. |
| **D68** | App resume sau permission revoke. | OS state được refresh, stale cache không dùng. |
| **D69** | Old response đến sau query mới. | Generation guard bỏ stale update. |
| **D70** | Scheduler defer trên iOS/Android. | Pending state durable, không báo failure giả. |

### 16.8. D71–D80 — QA process và cost reduction

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **D71** | Repro bundle thiếu app build ID. | Triage đánh dấu thiếu evidence, không đoán version. |
| **D72** | Plugin upgrade cùng lúc nhiều dependencies. | Review yêu cầu tách thay đổi để isolate regression. |
| **D73** | Fault injection timeout-after-commit. | Test chứng minh idempotency/reconcile. |
| **D74** | Fake clock điều khiển retry backoff. | Test deterministic, không dùng sleep dài. |
| **D75** | Contract test native/shared nullability. | Consumer/producer mismatch bị phát hiện. |
| **D76** | Trace sampling bỏ success traces. | Error/slow sampling policy vẫn giữ evidence cần thiết. |
| **D77** | Metrics gắn raw user ID. | Cardinality/privacy lint phát hiện. |
| **D78** | Crash group gộp hai root causes. | Triage đọc stack/build/device, không tin group đơn thuần. |
| **D79** | Rollout canary có regression. | Alert/rollback threshold và owner rõ. |
| **D80** | Test plan có expected nhưng chưa có actual. | Status NOT RUN, không báo PASS. |

### 16.9. Mẫu evidence cho D19

~~~text
Case: D19
Operation ID:
Request attempt IDs:
App/build/runtime/OS:
Client timeout phase and elapsed duration:
Backend receipt/transaction lookup:
Expected: one logical operation, no duplicate
Actual:
Status: PASS / FAIL / NOT RUN
Evidence source and sanitized trace link:
~~~

### 16.10. Điều kiện kết luận test

Với D01–D20 cần correlation/error evidence; D21–D50 cần runtime/native boundary symbols; D51–D60 cần exact release symbols/profiles; D61–D70 cần backend receipt/database/lifecycle evidence; D71–D80 cần test process/artifact. Screenshot hoặc một log text không thay thế tất cả những bằng chứng này.

## 17. Bài thực hành FieldNotes A–M

### 17.1. Fixture chung và nguyên tắc độc lập

FieldNotes có Android app (Kotlin/Compose), iOS app (SwiftUI), shared domain, một native attachment adapter, local database/outbox và backend report API. Mỗi phần A–M là bài toán độc lập; reset IDs, build, trace và state theo phần. Dữ liệu giả lập, không dùng tài khoản hay production logs. Người học cần ghi Observed/Hypothesized/Verified/Ruled out và evidence cần thu.

### 17.2. Phần A — Ước lượng chi phí debug

Một lỗi submit có các effort giả định: detect/triage 1.5 giờ, reproduce 4 giờ, isolate 5 giờ, fix 2 giờ, verify 3 giờ, release/monitor 1.5 giờ. Hãy tính tổng. Sau khi thêm operation ID, receipt lookup và release symbols, reproduce giảm còn 2 giờ, isolate còn 2.5 giờ, các bước khác không đổi. Tính chi phí mới và phần tiết kiệm. Nêu vì sao không thể kết luận mọi lỗi sau này sẽ tiết kiệm đúng số giờ này.

### 17.3. Phần B — Timeout sau commit

Một operation `op-101` có request attempts `req-a` và `req-b`. Attempt A timeout sau 15 giây; dashboard backend cho thấy report `R-501` đã commit với idempotency key `op-101`. Client retry B và server trả receipt `R-501`. Hãy phân biệt operation ID/request IDs, xác định state cuối và cách xử lý nếu server không hỗ trợ idempotency/receipt.

### 17.4. Phần C — Flutter MethodChannel không trả kết quả

Dart gọi method `pickAttachment`; UI spinner chạy mãi. Dart log ghi “method invoked”; Android native log không có entry; iOS log có entry và trả cancel. Hãy viết ba giả thuyết riêng cho Android và một giả thuyết cho iOS, liệt kê boundary evidence và cách tránh map cancel thành failure.

### 17.5. Phần D — React Native chỉ lỗi release

Một crash chỉ xuất hiện trong RN release build dùng Hermes; development build không lỗi. Crash report có minified JS frames, native module version thay đổi cùng release. Hãy liệt kê artifacts cần giữ, cách symbolicate, trục cần isolate và test xác nhận. Không nâng cấp đồng thời mọi plugin.

### 17.6. Phần E — KMP nullability

Common Kotlin API trả `String?`; Swift caller force unwrap. Android test pass; iOS crash khi server field null. Xác định source of truth, boundary contract, cách test null/empty/missing và nơi sửa. Nêu vì sao common unit tests chưa đủ.

### 17.7. Phần F — ANR và UI spinner

Android user bấm upload ảnh 20 MB; app spinner, ANR sau một khoảng thời gian. Dart/JS layer không có exception. Hãy xác định cách phân biệt main-thread file I/O, native image decode, lock contention và network wait; nêu tool/evidence cần lấy và một biện pháp phòng ngừa.

### 17.8. Phần G — Thiếu dSYM

iOS production crash chỉ có addresses; app archive có dSYM nhưng UUID khác crash binary. Hãy giải thích vì sao không thể dùng dSYM đó, artifacts nào phải giữ và cách ngăn tình trạng này ở CI.

### 17.9. Phần H — Correlation bị đứt qua background

App tạo operation ID khi submit, nhưng background worker tạo ID mới. Backend logs không thể ghép với UI event. Đề xuất data model/outbox fields và quy tắc request ID/trace ID cho mỗi attempt; nêu privacy controls.

### 17.10. Phần I — Offline database migration

App version cũ có outbox 8 records. Upgrade schema, process bị kill sau khi migration đã tạo bảng mới nhưng trước khi update version marker. Sau launch lại, app crash khi đọc outbox. Hãy mô tả evidence cần thu, migration invariants và cách test crash injection. Không xóa database để “sửa nhanh”.

### 17.11. Phần J — Bug chỉ xảy ra khi account switch

Account A bắt đầu upload; user logout, login account B; worker cũ hoàn tất và ghi receipt/cache vào current account namespace. Nêu root cause class, data ownership rule, instrumentation và regression test.

### 17.12. Phần K — Cost score

Một feature có 4 boundaries, 3 runtimes, lifecycle score 4/5, reproducibility 5/5, observability gap risk 1/5 (logs/traces được correlate tốt, symbols đầy đủ), release complexity 3/5 và impact 5/5. Dùng thang 1–5 và trọng số bằng nhau cho 6 chiều: boundary count, runtime diversity, lifecycle, reproducibility, observability gap, release. Tính tổng và average; impact 5/5 dùng làm severity modifier riêng, không cộng vào 6 chiều. Nêu giới hạn của score và hai khoản đầu tư đầu tiên nên làm.

### 17.13. Phần L — Source map sai build

Hai release builds cùng versionName nhưng bundle hash khác. Team upload source map của build A cho crash build B. Stack trace được giải mã thành file/line không tồn tại. Hãy giải thích nguyên nhân, artifacts cần gắn build ID/hash và cách triage khi symbolication đáng ngờ.

### 17.14. Phần M — Viết incident report

Một defect xảy ra trên Android API 34 và iOS hiện hành: user thấy “Gửi thất bại” nhưng report có trên web. Không có operation ID; chỉ có timestamp gần đúng và user support đã gửi một log đã scrub. Viết incident summary, impact, Observed facts, hypotheses, evidence còn thiếu, safe mitigation và action items để lần sau trace được end-to-end.

## 18. Đáp án tự đối chiếu FieldNotes A–M

### 18.1. Đáp án A — Tính effort

Chi phí ban đầu: \(1.5 + 4 + 5 + 2 + 3 + 1.5 = 17\) giờ công. Sau instrumentation: \(1.5 + 2 + 2.5 + 2 + 3 + 1.5 = 12.5\) giờ công. Tiết kiệm \(17 - 12.5 = 4.5\) giờ, khoảng 26.5% trong ví dụ này. Đây là estimate theo một incident giả định; loại lỗi, mức độ evidence, team familiarity, release gate và impact khác nhau nên không thể ngoại suy thành cam kết cho mọi bug.

### 18.2. Đáp án B — Một operation, hai request attempts

`op-101` là logical operation và idempotency key; `req-a` và `req-b` là hai attempts. Server đã commit `R-501` và attempt B trả cùng receipt; trạng thái cuối là Confirmed, chỉ có một logical report. Nếu backend không có idempotency/receipt, không retry mutation một cách mù quáng: giữ Unknown, tra cứu bằng business key/operation status nếu có; nếu không có cách xác định, cần manual reconciliation và bổ sung server contract trước khi tuyên bố an toàn.

### 18.3. Đáp án C — Flutter channel

Android hypotheses: plugin chưa register trong engine/variant; channel name/method mismatch; native handler không attach hoặc method call không tới đúng engine/activity. Evidence: Dart channel/method/build ID, plugin registration logs, native handler entry, engine/activity lifecycle và exact release manifest/dependency graph. iOS log trả cancel là user outcome riêng, không phải failure; UI nên dừng spinner và giữ form state. Không coi việc thiếu Android log là đã chứng minh native method không tồn tại; cần xác nhận instrumentation/filters.

### 18.4. Đáp án D — RN release symbolication

Giữ exact JS bundle, bundle hash, source map/Hermes artifacts, RN/Hermes version, lockfile, native module binary, Android mapping/NDK symbols và iOS dSYM. Symbolicate theo exact build. Isolate bằng cách build release với plugin version cũ/mới riêng biệt, cùng architecture/engine/config; không đổi tất cả dependencies cùng lúc. Test physical device, signed release, minification, native module registration và reproduction flow. Dev bundle pass không loại trừ release-only behavior.

### 18.5. Đáp án E — KMP nullability

Server field nullable là source value; shared API phải biểu diễn nullable/missing semantics đúng. Swift caller không force unwrap untrusted server data; guard nil hoặc map thành typed validation/domain error. Test null, empty string, missing field, unknown enum và serialization qua iOS framework consumer; Android common test pass chỉ chứng minh common logic, không chứng minh Swift importer/interop hoặc iOS actual.

### 18.6. Đáp án F — ANR

Lấy ANR traces/main thread stack, CPU/memory timeline, native plugin logs và network spans. Main-thread file I/O có stack ở file open/read/write; image decode có CPU/allocations; lock contention có thread waiting/owner; network wait thường có blocking call/stack và request phase. Dùng Android Studio Profiler, Logcat/ANR traces, Flutter/RN profiler và native stack tương ứng. Phòng ngừa: stream/copy/decode ở background worker, downsample ảnh, bounded memory và cancellation; không block UI/JS/Dart execution context.

### 18.7. Đáp án G — dSYM UUID

dSYM phải khớp UUID binary/framework đã crash. UUID khác nghĩa là symbols thuộc build khác; source addresses không map đúng, nên không thể dùng để giải mã đáng tin. CI cần archive dSYM cùng app artifact, kiểm UUID trước upload, lưu build ID/commit/UUID, retain theo release và kiểm third-party dSYMs. Nếu thiếu, lấy exact archive/rebuild reproducibly nếu source/toolchain còn, nhưng không tuyên bố symbolication chính xác từ file không khớp.

### 18.8. Đáp án H — Correlation qua background

Outbox row nên lưu operation ID, idempotency key, payload version, account/tenant scope, created time, state, attempt count, last error, next attempt và server receipt. Worker giữ operation ID; mỗi request attempt tạo request ID riêng; trace context được propagate/linked theo tracing standard. Không lưu raw access token hoặc PII vào job metadata; namespace theo account, xóa/revoke theo logout policy và retention.

### 18.9. Đáp án I — Migration interrupted

Thu exact app/schema versions, migration logs/step marker, transaction boundaries, DB integrity/locking error và backup fixture; không xóa DB. Invariants: migration atomic hoặc resumable/idempotent; old outbox records không mất; schema marker chỉ update sau commit; app có recovery/rollback path. Crash injection tại từng bước migration, chạy lại nhiều lần, xác nhận record count/content và uniqueness. Test old supported schema versions, không chỉ upgrade từ một version.

### 18.10. Đáp án J — Account switch

Root cause là ownership/lifecycle isolation defect: worker A giữ reference tới current-account cache thay vì account namespace của operation. Gắn account/tenant ID bất biến vào outbox/job; worker chỉ ghi namespace tương ứng và revalidate session/authorization trước network side effects. Log operation ID + pseudonymous account scope. Test logout/login khi worker queued/running/completing, đảm bảo B không thấy data/receipt của A.

### 18.11. Đáp án K — Cost score

Theo 6 chiều đã nêu, observability gap risk 1/5 nghĩa là telemetry tốt: \(4 + 3 + 4 + 5 + 1 + 3 = 20\); average \(20/6 \approx 3.33\). Impact 5/5 là severity modifier riêng, không cộng vào 6 chiều này; nó nâng mức ưu tiên xử lý dù average không cao nhất. Nếu nhóm dùng thang observability maturity (5 = tốt), cần đảo maturity thành gap risk trước khi tính. Luôn định nghĩa hướng thang đo trước khi so team/features. Ưu tiên giảm khó tái hiện và bổ sung telemetry ở boundaries có impact cao; sau đó giảm số runtime handoffs hoặc tạo contract tests.

### 18.12. Đáp án L — Source map sai build

Version name không unique cho artifact; bundle hash/build ID phải liên kết với source map. Map A không khớp B nên decoded frames vô nghĩa. Giữ bundle, source map, Hermes/compiler version, commit/build ID và mapping/symbol files cùng artifact. Khi path/line không tồn tại hoặc stack không phù hợp runtime, đánh dấu symbolication suspect, xác minh hash/UUID và giải mã lại đúng artifact trước khi kết luận root cause.

### 18.13. Đáp án M — Incident report

**Observed:** Android API 34 và iOS hiện hành có symptom “Gửi thất bại”; report xuất hiện trên web; không có operation ID; log đã scrub và timestamp chỉ gần đúng. **Impact:** có nguy cơ user retry tạo duplicate, trạng thái app/backend không nhất quán; cần xác định số user/operation bị ảnh hưởng trước khi định lượng. **Hypotheses:** server commit nhưng response timeout/lost; client parse response lỗi sau commit; UI stale state/error mapping sai; retry tạo operation thứ hai. **Evidence thiếu:** exact app/build/OS, API route/version, request/server logs, transaction/receipt, idempotency behavior, feature flags và attempt count. **Mitigation:** hướng dẫn không retry liên tục; kiểm tra server report theo account/time/reference qua quy trình support an toàn; không xóa local outbox. **Actions:** thêm operation/idempotency ID, receipt lookup, structured boundary logs, alert timeout-after-commit, regression D19/D63 và release monitoring. Không ghi root cause Verified cho tới khi có transaction/request evidence.

### 18.14. Rubric tự chấm

| Tiêu chí | Đạt khi |
| --- | --- |
| Cost model | Tách detect/reproduce/isolate/fix/verify/release |
| Correlation | Phân biệt operation/request/trace IDs |
| Runtime tools | Chọn đúng Dart/JS/Kotlin/Swift/native diagnostics |
| Distributed outcome | Biết timeout không chứng minh rollback |
| Release artifacts | Symbols/source maps/mappings khớp build |
| Ownership | Data/resource/thread/lifecycle có owner |
| Evidence | Phân biệt Observed/Hypothesized/Verified/Ruled out |
| QA | Có reproduction, boundary tests và Actual status |

Không đạt nếu chỉ tăng timeout, thêm catch-all, xóa database hoặc retry mutation mà không kiểm receipt/idempotency.

## 19. Runbooks debug theo tình huống

### 19.1. Runbook A — “Spinner quay mãi”

~~~text
1. Record operation ID, screen/build/OS and start time.
2. Inspect UI state transition and active request/work IDs.
3. Check last confirmed boundary: local write, scheduler, bridge, network or server.
4. Determine whether callback is missing, delayed, cancelled or failed.
5. Check timeout layer and cancellation propagation.
6. Inspect server receipt before any mutation retry.
7. Reproduce with a bounded fixture and add a regression case.
~~~

Không chỉ thêm timeout để spinner tự tắt; cần hiển thị state pending/unknown/error đúng semantics.

### 19.2. Runbook B — “App báo lỗi nhưng server có dữ liệu”

Kiểm operation/idempotency key, request attempts, transaction commit/receipt, response phase, parser và UI reducer. Xác định commit trước timeout hay client parse lỗi sau response. Reconcile existing operation; không tạo submit mới. Thêm test timeout-after-commit và status lookup.

### 19.3. Runbook C — Flutter channel không callback

Kiểm Dart method/channel, plugin registration, engine attach, Activity/ViewController lifecycle, native handler entry, thread và result/error completion. Đảm bảo mỗi invocation settle đúng một lần hoặc timeout có category; user cancel trả Cancelled. Reproduce debug/release trên Android/iOS riêng.

### 19.4. Runbook D — React Native release-only crash

Ghi RN/Hermes/architecture/plugin versions, exact bundle hash, source map, Android mapping/NDK symbols, iOS dSYM và build ID. Symbolicate trước khi suy root cause; so release config/minification/codegen. Isolate từng dependency; test signed physical artifact.

### 19.5. Runbook E — KMP/Swift crash

Kiểm nullable/throws mapping, framework version, generated header/API, suspend cancellation, Swift caller unwrap và dSYM UUID. Reproduce bằng Swift integration test với null/missing/error fixture; common tests không thay iOS framework tests.

### 19.6. Runbook F — Android ANR hoặc iOS hang

Thu thread stacks/ANR report, main-thread samples, CPU/memory/I/O profile và operation breadcrumbs. Phân biệt lock wait, disk/network blocking, expensive decode và deadlock. Không thêm asynchronous dispatch mù mà không kiểm thread safety/resource lifetime.

### 19.7. Runbook G — Crash report không symbolicate

So app build ID, binary UUID, dSYM UUID, R8 mapping, NDK symbols, Flutter symbols hoặc RN source map. Nếu không khớp, đánh symbolication untrusted; lấy exact artifact từ CI retention. Bổ sung gate kiểm artifact pairing trước upload.

### 19.8. Runbook H — Không tái hiện được lỗi

Ghi user action, build/OS/device, network, permissions, account role, locale, app state, frequency và last-known-good. Chọn một operation có evidence; tạo synthetic fixture; kiểm feature flags và server deployment. Thay một trục mỗi lần; không yêu cầu user gửi secret/raw database.

### 19.9. Runbook I — Backend/network timeout

Phân biệt DNS/connect/TLS/write/server queue/transaction/response read. Tìm trace/request ID và operation receipt. Kiểm token refresh, rate limit, retry/backoff, idempotency và deploy version. Nếu commit outcome unknown, reconcile trước retry.

### 19.10. Runbook J — Offline queue không sync

Kiểm outbox state/age, worker ID, constraints, last attempt/error, account scope, network reachability và scheduler state. Phân biệt scheduler defer với worker crash. Giữ record durable, dùng backoff và receipt; không clear app data/cache làm workaround.

### 19.11. Runbook K — Data sai sau account switch

Kiểm job payload/account namespace, repository cache key, current session generation và receipt ownership. Đảm bảo worker A không ghi namespace B; revalidate ACL trước private data access. Nếu đã cross-account expose, xử lý theo security incident process.

### 19.12. Runbook L — Database crash sau update

Lấy exact old/new schema version, migration step, transaction/locking logs và DB fixture. Reproduce kill tại từng migration boundary. Kiểm atomicity/idempotency/resume, record counts và outbox preservation. Không xóa DB hoặc reset schema của user.

### 19.13. Runbook M — Performance regression sau plugin upgrade

So lockfiles, runtime/plugin/native SDK versions, frame/CPU/memory/network baselines. Reproduce release-like workload; isolate dependency one at a time. Nếu regression nằm native, profile Android Studio/Xcode; nếu shared, profile Dart/JS/Kotlin layer. Rollback hoặc pin version có owner/expiry.

### 19.14. Runbook N — Telemetry thiếu hoặc lộ dữ liệu

Nếu thiếu correlation, bổ sung event/IDs ở boundary và test propagation. Nếu lộ PII/secret, hạn chế access, ngừng export/collection liên quan, xác định retention/deletion và theo privacy/security incident process. Không chỉ sửa dashboard; sửa logger/redaction source.

### 19.15. Runbook O — Rollout phát hiện regression

So crash/ANR/error/latency metrics theo platform, build, region và feature flag. Dừng rollout hoặc rollback/kill switch theo policy; kiểm migration/API backward compatibility và pending operations. Theo dõi cohort đã cài version cũ, không giả rollback server sẽ hạ app trên thiết bị.

### 19.16. Runbook P — Đóng incident

~~~text
Incident/defect ID and owner:
Impact and affected cohort:
Observed facts:
Verified root cause and evidence:
Hypotheses ruled out:
Exact app/build/runtime/OS/dependency versions:
Operation/request/trace IDs:
Fix, mitigation and rollback status:
Regression cases and actual results:
Symbols/source maps/artifacts retained:
Monitoring window and follow-up actions:
~~~

Chỉ ghi root cause Verified khi evidence chứng minh causal path; phần còn thiếu giữ trạng thái Unknown. Incident đóng khi fix được release/mitigation xác nhận, metrics hồi phục và follow-up có owner.

## 20. Checklist tăng khả năng debug

### 20.1. Architecture và boundary

- [ ] Có sơ đồ flow cho critical features.
- [ ] Mỗi boundary có owner và contract/schema version.
- [ ] Nullability, units, timeout, cancellation và threading được định nghĩa.
- [ ] Resource ownership/lifetime được ghi rõ.
- [ ] Shared domain và platform adapters có trách nhiệm tách bạch.
- [ ] Source of truth cho draft, permission, receipt và session được xác định.
- [ ] Dependencies/versions/lockfiles có thể tái tạo.

### 20.2. Observability và privacy

- [ ] Operation ID ổn định xuyên retry/background.
- [ ] Request ID riêng cho mỗi attempt.
- [ ] Trace context được propagate/link theo chuẩn.
- [ ] Logs có schema, error code, build/platform và duration.
- [ ] Metrics cardinality thấp, không chứa user/resource IDs.
- [ ] Crash/ANR/hang reports có symbolication.
- [ ] Breadcrumbs đủ để hiểu action sequence.
- [ ] PII/secrets được redact; retention/access có policy.
- [ ] Offline telemetry bounded và không chiếm business storage.

### 20.3. Runtime/tooling

- [ ] Flutter/Dart DevTools hoặc RN/Hermes profiler sẵn sàng.
- [ ] KMP common và platform-specific tests tách rõ.
- [ ] Android Logcat/ANR/NDK symbols có quy trình lấy.
- [ ] iOS crash reports/dSYM/Instruments có quy trình lấy.
- [ ] Native plugin/module có logs ở cả producer và consumer.
- [ ] Source maps/mappings/symbols khớp exact build ID/hash/UUID.
- [ ] Release-like artifact được test trên device đại diện.

### 20.4. Network/backend/data

- [ ] Request phases/timeout category được đo.
- [ ] API errors có stable machine-readable codes.
- [ ] Mutation dùng idempotency/receipt khi cần.
- [ ] Timeout-after-commit có reconcile flow.
- [ ] Outbox lưu operation/account/version/state.
- [ ] Database migrations atomic/resumable và test process death.
- [ ] Retry/backoff không nhân đôi ở nhiều layers.
- [ ] Backend trace/deploy version có thể correlate.

### 20.5. QA/reproduction

- [ ] Có synthetic test account/fixture.
- [ ] Repro bundle ghi app/build/OS/runtime/plugin/config.
- [ ] Failure scenarios gồm offline, timeout, cancel, process death và permission revoke.
- [ ] Fake clock/scheduler dùng cho deterministic timing.
- [ ] Contract tests chạy ở mọi boundary.
- [ ] Plugin/framework upgrades có focused regression.
- [ ] D01–D80 có expected và actual status rõ.
- [ ] NOT RUN không bị đánh PASS.

### 20.6. Incident/release operations

- [ ] Severity/impact và owner được xác định.
- [ ] Dashboard có cohort/build/platform filters.
- [ ] Rollout/rollback/kill switch có runbook.
- [ ] Symbols/source maps retained theo release.
- [ ] Support bundle đã scrub và có consent.
- [ ] Root cause được phân biệt với symptom/hypothesis.
- [ ] Follow-up actions giảm recurrence và debug friction.

### 20.7. Mẫu diagnostic record

~~~text
Feature / operation:
Observed symptom and expected behavior:
App version/build/commit/flavor:
Platform / OS / device class:
Framework/runtime/plugin/native SDK versions:
API environment / backend deployment:
Operation ID / request IDs / trace ID:
Permission / network / lifecycle state:
Last confirmed successful boundary:
First failed or unknown boundary:
Error category / duration / server receipt:
Evidence links (sanitized):
Observed / Hypothesized / Verified / Ruled out:
Regression case / owner / next action:
~~~

### 20.8. Mẫu ước lượng cost theo feature

| Hạng mục | Estimate (giờ) | Evidence/assumption |
| --- | ---: | --- |
| Detect/triage |  |  |
| Reproduce |  |  |
| Isolate |  |  |
| Fix |  |  |
| Verify |  |  |
| Release/monitor |  |  |
| Follow-up |  |  |
| **Total** |  |  |

Ghi range (best/likely/worst) nếu uncertainty cao; nêu confidence và dependency chờ đợi. Estimate là effort, không phải thời gian calendar nếu nhiều người làm song song.

### 20.9. Câu hỏi review trước khi thêm một layer/plugin

1. Boundary mới có contract và owner không?
2. Khi lỗi, có thể biết request đã qua boundary chưa?
3. Có debugger/profiler và production symbolication không?
4. Plugin có maintainer, release cadence và supported OS range không?
5. Có thể test offline, permission, cancellation và process death không?
6. CI có tái tạo exact artifact và giữ symbols không?
7. Team có kỹ năng debug mọi runtime được thêm vào không?
8. Lợi ích chia sẻ code có lớn hơn integration/release/debug cost không?

## 21. Tài liệu tham khảo, decision tree và kết luận

### 21.1. Observability và distributed tracing

- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): logs, metrics, traces, instrumentation và context propagation.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): chuẩn `traceparent`/`tracestate` cho distributed tracing.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): conventions cho attributes/events trên các hệ thống.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): logging security, sensitive data và event handling.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security verification, storage, authentication và privacy.

Các chuẩn observability không tự định nghĩa business operation ID hoặc idempotency key cho sản phẩm; ứng dụng cần contract riêng và propagate chúng một cách nhất quán.

### 21.2. Flutter/Dart

- [Flutter DevTools](https://docs.flutter.dev/tools/devtools): debugger, inspector, performance, memory và network tooling.
- [Flutter debugging](https://docs.flutter.dev/testing/code-debugging): debug Dart/Flutter application.
- [Flutter platform channels](https://docs.flutter.dev/platform-integration/platform-channels): giao tiếp Dart với Kotlin/Swift.
- [Flutter obfuscating Dart code](https://docs.flutter.dev/deployment/obfuscate): obfuscation và symbol output.
- [Dart error handling](https://dart.dev/language/error-handling): exceptions, Future và async error handling.

### 21.3. React Native

- [React Native DevTools](https://reactnative.dev/docs/react-native-devtools): JavaScript debugging/profiling theo phiên bản hỗ trợ.
- [React Native debugging](https://reactnative.dev/docs/debugging): debug runtime và native integration.
- [React Native native modules](https://reactnative.dev/docs/turbo-native-modules-introduction): native module contracts/architecture.
- [React Native release debugging](https://reactnative.dev/docs/debugging#debugging-release-builds): release debugging context; source-map/symbolication flow còn phụ thuộc engine/build tooling.
- [Hermes](https://reactnative.dev/docs/hermes): JavaScript engine và integration.

### 21.4. Kotlin Multiplatform và Kotlin/Native

- [Kotlin Multiplatform](https://kotlinlang.org/docs/multiplatform.html): source sets, shared code và platform integration.
- [Kotlin/Native interoperability](https://kotlinlang.org/docs/native-objc-interop.html): Objective-C/Swift interop.
- [Kotlin/Native debugging](https://kotlinlang.org/docs/native-debugging.html): native debugging/toolchain.
- [Kotlin coroutines on Apple platforms](https://kotlinlang.org/docs/native-coroutines-integration.html): coroutine integration/interop.

Kiểm tài liệu theo đúng Kotlin/KMP version; generated framework API và exception/cancellation interop có thể thay đổi.

### 21.5. Android native diagnostics

- [Android Studio Profiler](https://developer.android.com/studio/profile): CPU, memory, network và energy profiling.
- [Logcat](https://developer.android.com/studio/debug/logcat): app/system logs và crash output.
- [Android ANR diagnostics](https://developer.android.com/topic/performance/vitals/anr): ANR causes và investigation.
- [R8 retrace](https://developer.android.com/tools/retrace): deobfuscate stack traces với mapping file.
- [NDK debugging](https://developer.android.com/ndk/guides/debug): native symbols/crash debugging.
- [WorkManager debugging](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/debug): background work diagnostics.

### 21.6. Apple platform diagnostics

- [Xcode Organizer](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): crash reports và device diagnostics.
- [Apple Instruments](https://developer.apple.com/tutorials/instruments): profiling performance/resources.
- [Apple OSLog](https://developer.apple.com/documentation/os/logging): structured logging và privacy.
- [Apple signposts](https://developer.apple.com/documentation/os/ossignposter): intervals/events cho performance analysis.
- [Apple background tasks](https://developer.apple.com/documentation/backgroundtasks): background scheduling behavior.

### 21.7. Decision tree khi bắt đầu debug

~~~mermaid
flowchart TD
    A["User-visible symptom"] --> B["Record build, OS, operation and impact"]
    B --> C{"Is there a durable operation ID?"}
    C -->|No| D["Reproduce with correlation and add instrumentation"]
    C -->|Yes| E["Trace operation through boundaries"]
    D --> E
    E --> F["Find last confirmed successful boundary"]
    F --> G{"Remote mutation outcome known?"}
    G -->|No| H["Reconcile receipt/idempotency before retry"]
    G -->|Yes| I["Inspect first failed/unknown boundary"]
    H --> I
    I --> J{"Which runtime owns the evidence?"}
    J -->|Dart/Flutter| K["DevTools and plugin boundary"]
    J -->|JS/React Native| L["RN DevTools, Hermes and native module"]
    J -->|Kotlin/Swift/native| M["Android Studio / Xcode / symbols"]
    J -->|Network/backend| N["Trace, gateway and transaction"]
    K --> O["Verify fix at both sides of boundary"]
    L --> O
    M --> O
    N --> O
    O --> P["Release-like regression and monitor"]
~~~

### 21.8. Những ngộ nhận về debug đa lớp

~~~text
"A timeout means the server did not commit."           -> FALSE
"One request ID identifies the whole business action."-> FALSE
"A caught JS/Dart exception covers native crashes."   -> FALSE
"Debug build success proves release build correctness."-> FALSE
"Any dSYM or source map can symbolicate the crash."   -> FALSE
"Common KMP tests prove Swift interop works."         -> FALSE
"A native plugin returning null means user cancelled."-> FALSE
"A background scheduler callback proves server sync."-> FALSE
"More logs always make debugging easier."             -> FALSE
"A crash group is the same thing as a root cause."    -> FALSE
~~~

Những ngộ nhận này gây duplicate mutation, mất evidence, symbolication sai, leak dữ liệu và kéo dài incident. Luôn xác định operation, boundary, runtime, build artifact và source of truth trước khi sửa.

### 21.9. Lộ trình triển khai năng lực debug

1. Chọn 2–3 critical journeys có risk cao (submit, auth, attachment/background sync).
2. Vẽ boundary map, ghi owner và contract cho từng boundary.
3. Tạo operation ID ổn định, request IDs riêng và trace context propagation.
4. Chuẩn hóa error taxonomy, structured logs, metrics và privacy redaction.
5. Lưu symbols/source maps/mappings theo exact build fingerprint.
6. Viết contract tests, golden journeys và failure injection cho timeout/cancel/process death.
7. Thiết lập runbooks, dashboard, release monitoring và rollback owners.
8. Đo MTTD/MTTI/MTTR, handoffs và unreproducible rate; cải thiện điểm mù lớn nhất.

Không cần instrument toàn bộ ứng dụng trong một đợt. Bắt đầu ở mutation, auth, native bridge, persistence và background work vì những boundary này thường có hậu quả nghiệp vụ lớn khi debug sai.

### 21.10. Giới hạn của bài học

- Code Dart/Kotlin/Swift/TypeScript và sơ đồ là ví dụ hướng dẫn; **chưa được compile/test** trên project, framework, plugin hay SDK cụ thể.
- Ma trận **D01–D80** và FieldNotes **A–M** là kế hoạch/fixture học tập, không phải kết quả thực thi.
- Flutter, React Native, Kotlin Multiplatform, Android và iOS thay đổi toolchain theo version; luôn kiểm API/version thực tế.
- Correlation ID, operation ID, trace ID và idempotency key có thể được tổ chức khác nhau theo hệ thống; cần contract được backend/mobile owners duyệt.
- STEP 4 hoàn tất khi Markdown được ghi/readback và YAML status cập nhật; STEP 6 academic/content QA là bước độc lập chưa thực hiện.

### 21.11. Kết luận

**Đánh giá chi phí debug qua nhiều lớp công nghệ** là đánh giá khả năng tìm và chứng minh nguyên nhân xuyên qua UI, shared domain, bridge/native plugin, OS, local persistence, network, backend và release pipeline. Chi phí không chỉ nằm ở dòng code cần sửa; phần tốn thời gian thường là tái hiện, cô lập boundary, xác minh transaction outcome, tìm đúng symbols/source maps và phát hành bản sửa an toàn. Càng nhiều runtime và lifecycle paths, càng cần contract rõ, owner cụ thể và evidence có thể correlate.

Một nền tảng dễ debug có operation ID bền xuyên retry/background, request ID riêng từng attempt, trace context đúng chuẩn, structured logs/metrics có privacy controls, error taxonomy rõ và symbols khớp exact build. Timeout không đồng nghĩa rollback; cancellation không luôn hủy server work; background scheduler hoàn tất không chứng minh business operation đã commit. Shared code cần contract tests; native adapters cần device tests; backend mutations cần idempotency/receipt.

Ma trận **D01–D80**, FieldNotes **A–M**, runbooks và checklist giúp biến “lỗi chỉ xảy ra trên một máy” thành quy trình điều tra có thể lặp lại. Mục tiêu không phải thu thập nhiều log nhất, mà là giảm số lần handoff, giảm thời gian từ symptom tới verified root cause, bảo vệ dữ liệu người dùng và phát hành fix có thể kiểm chứng trên đúng platform/build.
