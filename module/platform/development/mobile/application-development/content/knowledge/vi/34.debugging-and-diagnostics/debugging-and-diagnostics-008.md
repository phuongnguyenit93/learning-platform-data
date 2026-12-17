# Chẩn đoán lỗi chỉ xuất hiện khi process bị kết thúc

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **Android Activity/Fragment recreation**, background/suspension, system process death, low-memory termination, crash, ANR, force-stop và user swipe app khỏi Recents; phân biệt những sự kiện tương ứng nhưng **không đồng nhất** trên iOS.
2. Hiểu tại sao lỗi chỉ xuất hiện **sau khi toàn bộ process biến mất**, dù thao tác Back, rotation, `ActivityScenario.recreate()` hoặc hot reload không tái hiện.
3. Tái hiện có kiểm soát và **chứng minh process đã đổi** bằng PID/launch generation, thời điểm termination, trạng thái tác vụ và dữ liệu bền vững.
4. Thu thập bằng chứng Android `ApplicationExitInfo`, Logcat, process/lifecycle logs, memory metrics và dữ liệu crash/ANR để phân biệt nguyên nhân; hiểu hạn chế API và độ tin cậy của exit reasons.
5. Đọc báo cáo iOS **crash**, **jetsam**, device logs và các chỉ số termination từ MetricKit tương ứng phiên bản SDK.
6. Phân loại nguyên nhân mất dữ liệu: in-memory singleton/ViewModel, saved UI state, database/file staging, pending intents, quyền URI, protected storage, authentication/session, offline outbox, callbacks đến muộn.
7. Tách **UI restoration** khỏi **durable business data**, **OS rescheduling** và **server reconciliation**; không dùng một cơ chế thay thế tất cả.
8. Thiết kế log trước/sau process death bằng event ID, owner, revision, operation ID và trạng thái commit, nhưng không lộ PII, token hoặc ảnh.
9. Chẩn đoán retry trùng/“đồng bộ thành công giả” khi server đã commit nhưng ACK bị mất do process bị kết thúc.
10. Viết một kịch bản tái hiện Android bằng ADB trên **thiết bị thử nghiệm có kiểm soát** và các test tự động tương ứng.
11. Thiết kế bài test iOS bằng XCTest/XCUITest, crash/jetsam evidence và background `URLSession` có file backing; không giả force quit có cùng semantics với system termination.
12. Đánh giá ảnh hưởng của app version, OS/OEM, low RAM, battery restrictions, account switch, key availability, network timing và upgrade.
13. Lập ma trận test, bài tập có đáp án tự đối chiếu, quy trình incident triage, release gates và checklist phục hồi trạng thái chính xác.

**Ngữ cảnh mô-đun:** Bài nằm trong chương **Gỡ lỗi và chẩn đoán** của **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, dùng SDK gốc, hiểu vòng đời, quyền truy cập, lưu trữ offline và tác vụ nền, cân nhắc giải pháp đa nền tảng khi phù hợp. Không có SPECIAL_NOTE bổ sung. Bài tập dùng các giá trị **giả định cho mục đích học tập**, không phải dữ liệu thực của một hệ thống đang vận hành.

**Tình huống xuyên suốt — FieldReports:** An đăng nhập tài khoản **A**, tenant **X**, chỉnh báo cáo **R-104**, chọn ba ảnh và bấm **Lưu nháp**. App lưu nháp trên thiết bị rồi tạo logical upload operation **P-104**. Trong lúc upload, app chuyển nền và process bị hệ thống kết thúc. Khi mở lại, lỗi chỉ tái hiện trong một số lần: giao diện trở về form trống, ảnh biến mất, trạng thái báo **Đã đồng bộ** dù chưa có xác nhận, hoặc callback cũ của A xuất hiện sau khi Bình đăng nhập tài khoản **B**, tenant **Y**. Bài học tập trung tìm **bằng chứng cụ thể của đường đi từ trước termination đến sau relaunch**.

**Bất biến:** R-104 đã được lưu bền không được mất sau process death; P-104 phải giữ logical identity qua retry; trạng thái SYNCED chỉ khi backend có bằng chứng xác nhận; dữ liệu A/X không được xuất hiện trong phiên B/Y. Không thể kết luận đạt chỉ vì app mở lại mà không crash.

## 1. Tại sao lớp lỗi này khó phát hiện?

Trong một phiên debug thông thường, người phát triển thường:

1. Mở app, đăng nhập, điền form.
2. Chuyển qua Settings rồi quay lại.
3. Thấy ViewModel và singleton vẫn chứa dữ liệu.
4. Nhấn Lưu/Đồng bộ, UI nhìn đúng.
5. Kết luận luồng khôi phục đã hoạt động.

Nhưng thiết bị thực có thể giữ Activity/scene trong một process đang sống khi app ở nền, hoặc **loại bỏ process để thu hồi tài nguyên**. Sau đó app phải khởi chạy một process mới. Trong lần khởi chạy này:

- Mọi `object` singleton, caches, in-memory tokens và coroutine scopes thuộc process cũ biến mất.
- ViewModel và lifecycle scopes được tạo lại; callbacks đã mất không chạy đoạn `finally` trong process chết.
- Saved UI state có thể được OS restore tùy cách kết thúc và host lifecycle, nhưng **không phải database commit**.
- Background scheduler có trạng thái riêng; việc một job còn được đăng ký không chứng minh remote operation đã hoàn tất.
- Với file ảnh, một URI có thể mất quyền truy cập hoặc dữ liệu staging bị xoá nếu app chỉ giữ ở bộ nhớ/cache tạm.
- Backend có thể đã nhận request trước khi process chết; lần thử lại có thể tạo giao dịch trùng nếu operation ID bị sinh lại.

Điều tra đúng cần xác định **thứ gì sống sót qua ranh giới process**, thứ gì không, và hệ thống nào đang giữ nguồn sự thật sau khởi chạy mới.

### 1.1. Ba câu hỏi phải trả lời trước khi sửa

- **Điều gì đã xảy ra?** Process có thật sự chết không? Android low-memory/force-stop/crash hay iOS jetsam/crash/force quit?
- **Điều gì đáng lẽ phải sống?** UI route, text chưa lưu, draft đã commit, file đính kèm, session, outbox hay server effect?
- **Chứng cứ nào bị mất?** Dấu mốc local commit, ID của P-104, server revision, file URI grant, account ownership hay event resume?

Không sửa bằng “thêm save trong onDestroy” trước khi trả lời ba câu hỏi này.

## 2. Sơ đồ sự kiện: process, Activity, scene và business state

~~~mermaid
flowchart TD
    A["App foreground: process #1"] --> B["User edits R-104"]
    B --> C["Durable local commit / outbox P-104"]
    C --> D["App goes to background"]
    D --> E{"What happened?"}
    E --> F["Process stays alive / suspended"]
    E --> G["System terminates process"]
    E --> H["Crash / ANR / other exit"]
    E --> I["Explicit force-stop / force-quit"]
    F --> J["Resume same process"]
    G --> K["Cold process #2"]
    H --> K
    I --> L["Different user/OS restart semantics"]
    K --> M["Recreate app dependencies and owner"]
    M --> N["Load durable draft and outbox"]
    N --> O["Reconcile remote P-104 by stable identity"]
    O --> P["Render truth: LocalSaved / Pending / Synced"]
    J --> P
~~~

**Không phải mũi tên nào cũng xảy ra ở mọi lần thử.** Một số kết thúc khiến OS không giữ task/scene stack để restore; một số luồng return từ deep link hay notification mở màn hình khác. Vì vậy test phải ghi **entry point** khi user quay lại: launcher icon, Recents, notification, deep link hay system relaunch callback.

### 2.1. Bốn loại state không được gộp

| Loại state | Ví dụ FieldReports | Nguồn phục hồi hợp lý |
| --- | --- | --- |
| **Ephemeral UI** | Scroll position, tab đang chọn, focus | `SavedStateHandle`, `rememberSaveable`, `@SceneStorage` hoặc cơ chế restoration tương ứng khi hợp lệ |
| **Business draft** | Mô tả, ảnh staging đã nhận, revision | Room/SQLite, Core Data/SwiftData/file bền với giao dịch có kiểm soát |
| **Operation/outbox** | P-104, status, retry deadline, owner | Durable outbox + scheduler registration |
| **Remote truth** | Server đã commit P-104 chưa, canonical revision | Backend query/idempotency key; không suy từ ACK đang mất |
| **Session/security** | Account A/X, token, tenant, generation | Auth subsystem + secure storage/revalidation |
| **System-held** | Android job/notification, iOS background session | OS API; cần reconnect/reconcile khi app sống lại |

Đừng lưu ảnh hoặc nháp đã được người dùng xác nhận bền vững chỉ trong `SavedStateHandle`/`SceneStorage`. Những cơ chế này phục vụ **UI continuity** với giới hạn kích thước/vòng đời riêng, không thay transaction journal.

## 3. Phân biệt nguyên nhân Android — cùng tên “app chết” nhưng khác semantics

| Cơ chế | Điều kiện/tác nhân | Có phải process death? | Khả năng khôi phục/điểm cần chẩn đoán |
| --- | --- | --- | --- |
| `ActivityScenario.recreate()` | Test điều kiện recreate Activity | **Không yêu cầu process chết** | ViewModel có thể sống; không chứng minh cold launch |
| Rotation/configuration change | Activity hoặc layout được dựng lại | Thường **không** | Saved state/ViewModel behavior |
| App vào nền | Home/Recents, app khác foreground | Chưa chắc | Process có thể tiếp tục cached |
| System reclaim/LMK | Memory pressure, process ưu tiên thấp | Có nếu bị chọn để kill | App restart, mất memory; `onDestroy` không được bảo đảm |
| Android force-stop | User Settings hoặc lệnh có hiệu lực tương đương | Có; package vào stopped state | Khác system reclaim, có ảnh hưởng scheduler/broadcast |
| User swipe khỏi Recents | Task bị gỡ; hành vi tùy OS/OEM, service/process | **Không đồng nghĩa** LMK/force-stop trên mọi device | Ghi exit info và package/task state |
| Java/Kotlin uncaught exception | Crash | Có | Crash stack trace, reason CRASH |
| Native signal fault | NDK/JNI crash | Có | Tombstone/backtrace, reason CRASH_NATIVE |
| ANR/watchdog | Thread xử lý không đáp ứng | Có thể bị chấm dứt | ANR trace/exit reason khi có |
| App update/permission change | System package/permission event | Có thể | Reason riêng; dữ liệu app vẫn có thể tồn tại |
| Reboot | Device restart | Tất cả process kết thúc | Pending jobs/alarms/boot policies và protected storage |

Theo Android Developers, process có thể bị kill khi app ở trạng thái cached/background mà **không gọi `Activity.onDestroy()`**. Android 13+ cũng có hạn chế execution time đối với cached process. Vì vậy một callback lifecycle “đã gọi onStop” không chứng minh sau đó code còn thời gian ghi hết state.

### 3.1. `onDestroy`/`finally` không phải transaction log

Nếu process bị OS giết, chương trình không được bảo đảm thực thi thêm Kotlin code để “lưu các trường cuối cùng”. `try/finally`, coroutine cancellation handlers, destructor, `Activity.onDestroy` có ích cho trường hợp lifecycle bình thường, nhưng không là cam kết ở system kill hoặc crash. Muốn dữ liệu không mất, phải **ghi bền sớm hơn** và chỉ báo đã lưu khi commit hoàn tất.

## 4. iOS: suspended, jetsam, crash, watchdog và force quit

iOS khác Android về cách điều phối background và khôi phục app.

| Sự kiện iOS | Điều có thể xảy ra | Cần bằng chứng |
| --- | --- | --- |
| Scene vào background | App có thể có một khoảng execution và sau đó suspend | scenePhase, timestamps, background task policy |
| Suspended | Process còn memory nhưng không thực thi thông thường | Same launch/process identity khi resume |
| System jetsam | OS thu hồi memory bằng cách terminate app | Jetsam report, launch mới, memory conditions |
| Crash | Exception/signal/invalid access | Crash report đã symbolicate, exception/thread |
| Watchdog termination | App không đáp ứng hoặc vượt giới hạn OS | Termination reason/OS diagnostic |
| User swipe-force-quit | Người dùng chủ động kết thúc app | Không giả auto background relaunch như system termination |
| BG task expiration | Một background execution window kết thúc/cancel | BGTaskScheduler callbacks/expiration history |
| Background URLSession | Transfer được hệ thống quản lý với session identifier | File-backed task status, session recreation, delegate callbacks |
| Device reboot | Process mất; protected data có thể chưa mở | First-unlock/keychain/file protection conditions |

Apple mô tả **jetsam reports** ghi điều kiện memory khi hệ thống terminate app và **không có thread stack trace** giống crash report. Không phải mọi termination đều có crash report trong Crashes Organizer. Các report jetsam có thể cần lấy trực tiếp từ device. <i>Không có crash report</i> không chứng minh app chưa từng bị kill.

### 4.1. Khác biệt quan trọng của background URLSession

Theo tài liệu Apple, background `URLSessionConfiguration.background(withIdentifier:)` có thể tiếp tục transfers khi app suspended hoặc bị **hệ thống** terminate; nếu hệ thống khởi chạy lại app, code có thể dựng lại session **cùng identifier** để phục hồi quản lý. Ngược lại, khi **người dùng force quit từ app switcher**, hệ thống huỷ background transfers và không tự động relaunch app để tiếp tục. Đây là hai test cases khác nhau, không được tự động hợp nhất.

### 4.2. Restore giao diện không tự restore business data

UIKit state restoration và SwiftUI state restoration giúp quay về vị trí/điều hướng trước đó khi OS có thể phục hồi. Apple cũng nhấn mạnh **state restoration không thay việc lưu dữ liệu bền trên đĩa**; lưu identifier để load lại business object thay vì nhúng toàn bộ bảng dữ liệu vào UI restoration archive.

## 5. Bằng chứng tối thiểu để khẳng định process thực sự đã chết

Một test case được coi là **đã kích hoạt điều kiện** khi có:

1. **Identity process/launch cũ:** Android PID cộng app package/processName hoặc iOS launch session ID được tạo khi khởi chạy.
2. **Sự kiện rời foreground:** thời điểm Activity stopped/scene background; biết test thao tác gì.
3. **Bằng chứng termination:** exit reason/log/OS report nếu có; hoặc process cũ biến mất và lần launch mới tạo identity mới.
4. **Identity process/launch mới:** Android PID mới (khi quan sát được), một process-scoped launch token mới; iOS launch marker mới và OS report nếu có.
5. **Entry point:** launcher/Recents/notification/deep link/OS background relaunch.
6. **Dữ liệu trước/sau:** owner, report revision, local commit marker, outbox phase, file attachment state và server confirmation status.
7. **Không có false positives:** Phải kiểm tra không vô tình clear app data/uninstall, force-stop, đổi account hoặc restart server fixture theo cách làm mất dữ liệu cần thử.

**Không chỉ so PID:** PID có thể tái sử dụng trong hệ điều hành sau thời gian; dùng PID **và** launch session ID/timestamp/build/process name. Khi test không thể quan sát OS reason nhưng thấy process identity đổi, có thể kết luận “new process” chứ chưa kết luận “low-memory kill”.

### 5.1. Một log tốt kể được câu chuyện

~~~text
t0  app.launch             launch=L100 pid=3102 actor=A/X
t1  report.edit            report=R-104 revision=7
t2  report.local.commit    report=R-104 revision=8 op=P-104
t3  upload.started         op=P-104 generation=42
t4  app.background         launch=L100
t5  [OS termination; no app-level callback expected]
t6  app.launch             launch=L101 pid=4805
t7  report.loaded          report=R-104 revision=8 actor=A/X
t8  outbox.reconciled      op=P-104 state=REMOTE_UNKNOWN
t9  server.status.checked  op=P-104 canonical=CONFIRMED revision=9
t10 ui.status             report=R-104 SERVER_CONFIRMED
~~~

Tất cả ID/giá trị là **ví dụ giả**. Event log không được chứa mô tả/ảnh/token của người dùng; phải redact và khóa truy cập. Không tự ghi “OS termination” từ app code nếu process đã chết; event t5 là ghi chú điều tra từ OS/test harness.

## 6. Thiết kế bảng điều tra trước khi chạy lại

Đừng bắt đầu bằng “đổi chỗ `rememberSaveable`” hoặc “tăng WorkManager retry”. Tạo một bảng chứng cứ:

| Điều tra | Trước khi process chết | Sau lần launch mới | Cách xác nhận |
| --- | --- | --- | --- |
| App build | Version/commit/variant | Cùng binary không? | Build hash |
| OS/device | Model, OEM, API/iOS build, memory | Cùng device? | Device metadata |
| Account | A/X, session generation 42 | A/X hay B/Y? | Auth subsystem |
| Report | R-104 revision 8 | Có nạp được? | DB/file readback |
| Attachments | 3 files, durable URIs | 3 files vẫn đọc được? | Storage/file checksums |
| Outbox | P-104 QUEUED/RUNNING | P-104 hay ID mới? | Repository outbox |
| Server | Request đã được gửi? | Server đã commit chưa? | Canonical idempotency lookup |
| UI | “Đã lưu trên thiết bị” | Text/state gì? | Espresso/Compose/XCUITest |
| Background task | Work ID/session identifier | Có reconnected? | Scheduler/task history |
| Logs | Launch L100, PID/process | Launch L101 | OS + app structured events |
| Protected storage | Device unlocked | Có bị khóa? | File protection/key availability |

Nếu không thể thu các trường tối thiểu, phân loại chưa đủ bằng chứng thay vì suy đoán bug “do OS”.

## 7. Thiết kế test reproducibility và mức độ xâm nhập

Một test thực nghiệm nên bắt đầu nhẹ và tăng độ gần với điều kiện thật:

1. **Local unit/reducer:** Inject sự kiện `ProcessRestarted`, `TimeoutUnknown`, `AccountChanged` vào domain logic; nhanh và xác định.
2. **App component tests:** Dựng ViewModel mới từ repository fake, không dùng singleton cũ.
3. **Android Activity recreation:** Kiểm saved UI state, nhưng **không** đánh dấu process death.
4. **Android background termination controlled:** Rời app, chủ đích kill process khi cached, xác minh PID đổi, không clear data.
5. **Android low-memory/real OEM:** Reproduce trên low RAM; đối chiếu `ApplicationExitInfo` và memory logs.
6. **iOS app terminate/relaunch tests:** XCUITest để kiểm cold launch và persistent state, không giả đây là jetsam.
7. **iOS jetsam/real device:** Cần jetsam report hoặc OS evidence; điều kiện memory pressure phải được kiểm soát an toàn trên test device.
8. **Force-stop/user force quit:** Các test khác có semantics OS/restart riêng.
9. **Network/server ambiguity:** Drop ACK sau remote commit, restart, reconcile same P-104.
10. **Production telemetry:** Xác nhận trend trên các OS/devices có hỗ trợ, chỉ dùng logs ẩn danh và đã được phép.

**Không cố “reproduce LMK” bằng việc làm cạn kiệt toàn bộ RAM của thiết bị cá nhân hoặc farm shared device.** Dùng thiết bị kiểm thử riêng, OS mechanisms và test harness an toàn. Tránh lệnh shell xóa dữ liệu hoặc phá hệ thống.

## 8. Quy trình phân tích bằng giả thuyết và phép đo

Giả thuyết **H1**: R-104 chỉ được giữ trong ViewModel, chưa có DB commit khi UI báo “Đã lưu”.

- Dự đoán: Sau process mới, DB không có R-104 revision 8; UI cũ chỉ hiển thị success nhờ state in-memory.
- Phép thử: Assert `save()` trả sau transaction commit; đọc lại Room DB từ process mới.
- Phản chứng: Có revision 8 trong DB trước kill và sau kill, nhưng màn hình vẫn trống → điều tra restore/owner/navigation.

Giả thuyết **H2**: P-104 chỉ tồn tại trong coroutine/WorkRequest input chưa được ghi bền.

- Dự đoán: Sau kill không còn outbox record P-104 hoặc mỗi retry sinh P-105.
- Phép thử: Kiểm durable operation record trước kill; sau restart đọc same operationId, không tạo ID mới.
- Phản chứng: Record tồn tại nhưng job không enqueue → điều tra scheduler/recovery/constraints.

Giả thuyết **H3**: Backend đã commit upload nhưng ACK mất.

- Dự đoán: Server có P-104 canonical committed; local phase REMOTE_UNKNOWN; retry phải dùng lại P-104.
- Phép thử: Fake backend drop ACK, kill app, cold relaunch, reconcile theo P-104; server effect count 1.
- Phản chứng: Backend chưa nhận P-104 → cần retry đúng cùng ID, không báo đã sync.

Giả thuyết **H4**: Callback A về muộn trong phiên B.

- Dự đoán: Khi B/Y login, một response của A/X có thể cập nhật shared UI state nếu thiếu owner generation guard.
- Phép thử: Giữ callback của A ở barrier; logout/login; giải phóng callback; kiểm UI/DB/authorization.
- Phản chứng: Owner fencing ở mọi điểm commit đúng → tìm cache/route khác rò dữ liệu.

## 9. Android: chu trình tạo lại app sau system process death

Khi hệ thống thu hồi process, Android có thể tạo process mới khi app được khởi chạy từ task/launcher/deep link. Một số Activity UI state nhỏ được khôi phục từ saved instance state theo điều kiện lifecycle, nhưng:

- **Không có ViewModel cũ**: ViewModel được tạo lại theo host; mutable `Flow`/cache trước đó mất.
- **Không có custom singleton cũ**: `object` Kotlin được khởi tạo lại, có thể gặp initial state khác.
- **Không phải toàn bộ data tồn tại**: `SavedStateHandle` chỉ hỗ trợ phần nhỏ được save; DB/file mới là nguồn durable business data.
- **Không có guarantee `onDestroy()`**: Không đặt commit duy nhất ở đó.
- **Không có guarantee `onResume` cũ chạy lại**: Là một process mới, app phải xây lại dependencies và rehydrate.
- **Không có guarantee pending coroutine chạy tiếp**: Cancellation/finally không được gọi khi process đã biến mất.
- **Không có guarantee background work đã hoàn tất**: Scheduler có thể giữ work request phù hợp nhưng cần kiểm tra trạng thái thực; force-stop khác LMK.

### 9.1. Những bug Android thường chỉ lộ sau process death

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm chứng |
| --- | --- | --- |
| Form trống | Mô tả chỉ có trong ViewModel/Compose `remember` | Check DB revision/rememberSaveable contract |
| Form đúng text, mất ảnh | Chỉ lưu transient `content://` URI hoặc cache file | Check import-copy bytes, grants, private file path |
| Report ID null khi mở từ notification | Route/Intent extras dựa singleton trước | Cold-start deep link/notification test |
| “Đã đồng bộ” giả | Mapping `WorkInfo.SUCCEEDED` hoặc UI callback sang server ACK | Query backend operation ID |
| Upload trùng | UUID sinh mỗi lần Worker khởi tạo | Compare stable outbox operation ID |
| Login B thấy báo cáo A | Cached singleton repository không phân vùng owner | Test account switch + old callback |
| Lỗi IllegalStateException | Khởi tạo dependency dựa Activity hiện có trong Application | Cold launch stack/log |
| Job không tiếp tục | WorkManager constraints/unique work/force-stop rules | WorkInfo + scheduler state, not only UI |
| Key unavailable | Encrypted storage đọc trước unlock | File protection/KeyStore readiness |
| Crash khi restore Parcelable | Saved state schema/version/classloader không tương thích | Stack trace/upgrade test |

## 10. iOS: khởi chạy mới sau app bị OS terminate

Một iOS app/scene có thể:

- Resume từ trạng thái **suspended**, vẫn có state process cũ.
- **Cold launch** sau bị jetsam/OS termination, tạo app/scene objects mới.
- Cold launch sau user force quit, nhưng **không cùng background relaunch semantics**.
- Được gọi lại bởi background transfer/session hoặc OS activity theo các điều kiện cụ thể; không bảo đảm theo giờ tùy ý.
- Có dữ liệu trong protected storage chưa thể đọc trước first unlock hoặc khi máy đang locked, tùy protection class.
- Phải dựng lại scene/navigation state; UIKit restoration, SwiftUI `@SceneStorage` không thay file/DB store.

### 10.1. Các bug iOS đặc trưng

| Triệu chứng | Gợi ý | Bằng chứng |
| --- | --- | --- |
| Mở lại form trống | Chỉ giữ draft trong `@State`/singleton | File/DB readback và restoration path |
| Ảnh mất, file URL không tồn tại | Temp file bị xóa hoặc security-scoped URL hết quyền | File existence + authorization + import journal |
| Upload bắt đầu lại tạo operation ID mới | Không persist P-104 | Outbox identity logs |
| Background upload không có callback | App chưa recreate session cùng identifier, user force quit, OS chưa dispatch | Session ID, URLSession callbacks, OS logs |
| Lỗi sau máy khóa | `NSFileProtectionComplete`/Keychain accessibility | Protection class, device lock state |
| Crash lúc launch restoration | Stale serialized state, schema migration | Symbolicated crash report |
| Jetsam theo ảnh lớn | Decode nhiều ảnh full-res, cache không giới hạn | Jetsam report/memory profiling |
| Nhầm account khi restore | UI route restored nhưng actor đã đổi | Owner checks before rendering |
| Lỗi chỉ ở iPad/multiple scenes | Process-level singleton chọn sai scene/current route | Scene session ID/activation tracing |

### 10.2. Đừng giải pháp hóa bằng “lưu mọi thứ vào UserDefaults”

`UserDefaults` và `@AppStorage` không được thiết kế như transaction store của báo cáo + ảnh + outbox; việc một key tồn tại không đồng nghĩa toàn bộ tập file/DB đã commit atomically. Dùng persistent store phù hợp, có version và recovery algorithm.

## 11. Android ADB: tái hiện một lần kill process có kiểm soát

**Chỉ thực hiện trên emulator hoặc thiết bị thử nghiệm được phép sử dụng.** Không chạy lệnh sửa trạng thái trên thiết bị người dùng; không xoá app data hoặc account state trừ khi case yêu cầu. Package và Activity bên dưới là **placeholder**.

### 11.1. Các bước cho system-like background process removal

~~~sh
# 0. Cài app/test build; launch UI và tạo fixture R-104/P-104.
# 1. Kiểm tra process trước khi rời app:
adb shell pidof com.example.fieldreports

# 2. Đưa app về background:
adb shell input keyevent KEYCODE_HOME

# 3. Yêu cầu hệ thống dừng cached/background process nếu eligible:
adb shell am kill com.example.fieldreports

# 4. Kiểm tra process cũ đã mất hay chưa:
adb shell pidof com.example.fieldreports

# 5. Mở lại app từ launcher hoặc deep link test fixture.
# 6. Sau khi mở lại, ghi PID và launch session mới:
adb shell pidof com.example.fieldreports
~~~

**Caveat quan trọng:** `am kill PACKAGE` chỉ yêu cầu system kill processes thuộc package **nếu hiện được coi là safe-to-kill**; kết quả không luôn là một process chết. Device có foreground service, bound service hoặc cơ chế OEM có thể giữ process. Không diễn giải việc lệnh trả exit code 0 là “process death đã được chứng minh”. Kiểm tra PID/process identity, app logs và exit information.

### 11.2. Lệnh force-stop là một bài test khác

~~~sh
# Chỉ dùng trong một test riêng về user force-stop semantics:
adb shell am force-stop com.example.fieldreports
~~~

`am force-stop` giết process và đặt package vào trạng thái stopped có chính sách riêng cho broadcasts/jobs/restart. Không dùng lệnh này để thay thế LMK rồi suy rằng WorkManager sau system kill nhất định sẽ được OS giao ngay. Các OS/OEM có thể khác nhau về stop/background behavior.

### 11.3. Không tự động dùng `pm clear`

~~~text
adb shell pm clear <PACKAGE>
~~~

Lệnh này xoá **app data**, nên nó phá luôn chính state cần đo sau process death. Trong bài test recovery, tuyệt đối không chạy lệnh đó giữa “commit draft” và “relaunch”. Chỉ dùng clean-install/reset fixture trong **một test được thiết kế riêng**, có quyền và phạm vi dữ liệu rõ.

### 11.4. Một test được coi là có bằng chứng khi nào?

| Quan sát | Kết luận được phép |
| --- | --- |
| `pidof` trước/sau giống nhau | Chưa chứng minh có process mới |
| PID khác, launch session khác | Process mới đã được khởi chạy |
| ExitInfo có REASON_LOW_MEMORY | OS đã báo reason LMK (nếu API hỗ trợ/record đúng) |
| ExitInfo REASON_SIGNALED / SIGKILL | Process chết bởi signal; **chưa mặc định LMK** |
| Một force-stop test, app không auto-restart | Hợp với force-stop semantics, không kết luận OS reclaim |
| `onDestroy()` không in log | Không đủ để phân biệt crash/LMK nếu thiếu evidence khác |

### 11.5. Có thể không giết được cached process

Nếu `am kill` không tạo process mới, ghi `PRECONDITION_NOT_MET` hoặc `INCONCLUSIVE`, kiểm app còn foreground service/service bound không, thử một **device thử nghiệm RAM thấp** hoặc fault-injection harness được OS cho phép. Không cố tạo memory pressure vô hạn để lừa test thành công.

## 12. Android: đọc lịch sử process exit bằng ApplicationExitInfo

Từ **Android 11 / API 30**, `ActivityManager.getHistoricalProcessExitReasons(...)` trả các bản ghi lịch sử app process exits do hệ thống lưu trong **ring buffer**. Đây là một nguồn bằng chứng mạnh, nhưng không đầy đủ và không nên coi như một audit log vĩnh viễn.

~~~kotlin
import android.app.ActivityManager
import android.app.ApplicationExitInfo
import android.content.Context
import android.os.Build

data class ExitSnapshot(
    val pid: Int,
    val processName: String,
    val timestampMillis: Long,
    val reason: Int,
    val status: Int,
    val description: String?,
    val pssKb: Long
)

fun recentProcessExits(
    context: Context,
    maxEntries: Int = 10
): List<ExitSnapshot> {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
        return emptyList()
    }

    val manager = context.getSystemService(
        ActivityManager::class.java
    )
    return manager.getHistoricalProcessExitReasons(
        context.packageName,
        0, // any PID for this package
        maxEntries
    ).map { info ->
        ExitSnapshot(
            pid = info.pid,
            processName = info.processName,
            timestampMillis = info.timestamp,
            reason = info.reason,
            status = info.status,
            description = info.description,
            pssKb = info.pss
        )
    }
}
~~~

**Điểm cần hiểu về API:**

- Bản ghi là **lịch sử**, có thể có hơn một process (main process, `:remote`) và hơn một app session; lọc theo timestamp/PID để gắn với case.
- Ring buffer có kích thước hữu hạn; **vắng record không chứng minh không có kill**.
- `getPss()` là memory sample trước đó, có thể bằng 0, **không phải** peak hoặc memory chính xác tại nano giây termination.
- `getReason()` có thể trả `REASON_LOW_MEMORY`, `REASON_CRASH`, `REASON_CRASH_NATIVE`, `REASON_ANR`, `REASON_USER_REQUESTED`, `REASON_SIGNALED`, `REASON_OTHER`, ...; không ép mọi code lạ vào một nhóm.
- API mới có thể thêm reason constants; bảo toàn numeric/raw reason trong telemetry để cập nhật mapping mà không mất dữ liệu.
- Quyền đọc exit information của package/UID khác có hạn chế; ví dụ này chỉ đọc ứng dụng của mình, không yêu cầu đặc quyền đọc apps của người khác.
- `getDescription()` là chuỗi do OS cung cấp, không nên parse thành contract nghiệp vụ cố định; tránh ghi thêm text nhạy cảm.

### 12.1. LOW_MEMORY không được báo nhất quán trên mọi device

Theo Android API docs, một số thiết bị **không hỗ trợ báo `REASON_LOW_MEMORY`**; trong trường hợp đó hệ thống có thể đưa reason `REASON_SIGNALED` và status `SIGKILL`. Kiểm tra `ActivityManager.isLowMemoryKillReportSupported()` khi API có và **không** tự coi mọi SIGKILL là LMK, vì còn những nguyên nhân signal/kill khác.

### 12.2. Bảng đọc reason

| Reason | Cách hiểu đúng | Bước điều tra |
| --- | --- | --- |
| LOW_MEMORY | OS gán nguyên nhân memory pressure | Memory profiler, jetsam tương đương iOS, app PSS/heap |
| CRASH | Crash trong Java/Kotlin | Exception stack, startup/restore path |
| CRASH_NATIVE | Native crash | Tombstone, symbols ABI, NDK |
| ANR | App không đáp ứng, có thể bị terminate | Main thread/blocking I/O, ANR traces |
| USER_REQUESTED | User action gây termination; OS/version details khác | Force-stop vs Recents event, app task state |
| SIGNALED | Kết thúc bởi signal | Status/signal number + OS context |
| PERMISSION_CHANGE | Runtime permission change liên quan exit | Re-check permissions on relaunch |
| PACKAGE_UPDATED | App update | Migration/version/schema |
| OTHER/UNKNOWN | Không đủ/khác loại | Không suy đoán, thu log/device repro |

Nếu reason là CRASH nhưng UI lỗi “chỉ sau process death”, có thể **crash xảy ra trong lần launch mới** do stale restoration data; đọc **thời điểm event** trước khi kết luận crash cũ gây ra state loss.

## 13. Đặt launch marker và structured diagnostic events trên Android

Trong `Application.onCreate()`, một instance của process mới có thể tạo launch identifier cho **chính process đó**. Không dùng static boolean “đã chạy trước” vì nó biến mất cùng process.

~~~kotlin
import android.app.Application
import android.os.Process
import java.util.UUID

class FieldReportsApp : Application() {
    override fun onCreate() {
        super.onCreate()

        val launchId = UUID.randomUUID().toString()
        val pid = Process.myPid()

        // Illustrative only: pass into a structured logger
        // that removes personal data and persists securely.
        DiagnosticSession.start(
            launchId = launchId,
            pid = pid,
            appVersion = BuildConfig.VERSION_NAME
        )
    }
}
~~~

**Đây là code minh họa, không chạy độc lập:** `DiagnosticSession` là một interface ứng dụng phải tự thiết kế; không có trong Android SDK. Ở production nên dùng opaque ID, bounded logger, backpressure và retention rõ. Không ghi ID token/auth secret, mô tả báo cáo/ảnh thật vào log.

### 13.1. Phải ghi event trước khi process chết, không chờ event cuối

Nếu muốn biết R-104 đã commit hay chưa:

~~~text
log before transaction:
  report.save.requested revision=8 ownerHash=...
commit DB transaction
log after durable commit:
  report.save.committed revision=8 op=P-104
~~~

Khối event sau commit có thể bị process kill trước khi flush telemetry/log, nên **DB revision** vẫn là nguồn sự thật cho durability; telemetry là hỗ trợ. Để chẩn đoán trạng thái then chốt, dùng outbox/journal bền làm nguồn kiểm tra thay vì trông chờ một analytics SDK upload logs kịp thời.

### 13.2. Correlation ID qua process boundary

- `launchId`: thay mỗi lần tạo process.
- `reportId`: R-104 được khóa theo owner và tenant; không phải event stream ID.
- `operationId`: P-104 **bền qua retry và process death**.
- `attemptId`: có thể mới cho mỗi network attempt; không thay operationId.
- `accountScopeHash`: hash hoặc opaque marker không lộ PII.
- `sessionGeneration`: tăng khi logout/login hoặc invalidate token; callback cũ phải bị từ chối.
- `serverRevision`: chỉ có sau server canonical response; không tự bịa.
- `traceId`: có thể tương quan frontend/backend trong phạm vi test; không log access token.

## 14. Android Logcat, crashes và memory evidence

Logcat hỗ trợ lọc theo package/tag/PID, nhưng **Logcat không phải kho sự kiện bền vĩnh viễn**. Buffer có giới hạn, thiết bị/OS có thể xoá các log cũ, dữ liệu release có thể thiếu vì logging policy.

Ví dụ thu Logcat **trên test device**:

~~~sh
adb logcat -d -v threadtime
adb logcat -b crash -d
adb shell dumpsys meminfo com.example.fieldreports
~~~

**Giới hạn:** `dumpsys meminfo` đo **tại thời điểm gọi**; không phản ánh chính xác memory đã dùng ngay trước kill nếu app đã chết. Có thể lấy nhiều snapshots có dấu thời gian trong reproduction, hoặc dùng Android Studio Memory Profiler/heap dump phù hợp cho test device. Không tạo heap dump từ dữ liệu production chứa PII rồi upload công khai.

### 14.1. Những dấu hiệu thường gặp trong crash/log

- `FATAL EXCEPTION` hoặc native signal + tombstone: lỗi process crash.
- `OutOfMemoryError`: ứng dụng bị lỗi cấp phát managed heap, **khác** OS LMK giết cached process không có Java exception.
- `ANR in ...`: UI thread/receiver/service bị treo; cần trace và thời gian.
- `lmkd`/memory pressure từ OS logs khi truy cập được: hỗ trợ giả thuyết low-memory kill.
- “ApplicationExitInfo: reason=...”: bằng chứng sau cold launch, không phải sự kiện được log lúc đang chết.
- Không có `onDestroy`: **không phải** chỉ báo đủ.
- Hai lần `Application.onCreate()` có launch IDs khác: có process mới, nhưng cần loại trừ app multi-process và test harness tự restart.

### 14.2. Debugger làm sai điều kiện timing

Debugger/breakpoint có thể thay process priority, scheduling và network timeout. Một lỗi race/LMK có thể biến mất khi attach. Khi điều tra:

1. Ghi hiện tượng trên release-like/debuggable build không attach debugger.
2. Thu structured logs và timestamps trước.
3. Chỉ attach khi đã biết code path; so sánh behavior trước/sau.
4. Không giả người dùng thực chạy với Android Studio profiler attached.
5. Dùng low-overhead metrics/ring buffers cho production nếu policy cho phép.

## 15. Android lifecycle restoration: ViewModel, saved state và Room có vai trò khác

~~~text
User leaves app
  |
  +-- process still alive -> ViewModel memory remains
  |
  +-- OS kills process -> ViewModel memory gone
                            |
                            v
                    new Activity/ViewModel
                            |
                  +---------+-----------+
                  |                     |
          saved UI route           durable Room data
          if eligible              R-104 + P-104
                  |                     |
                  +----------+----------+
                             |
                        render UI
~~~

### 15.1. `SavedStateHandle` dùng cho ID/route nhỏ

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel

class ReportViewModel(
    private val state: SavedStateHandle,
    private val repository: ReportRepository
) : ViewModel() {

    val reportId: String?
        get() = state.get<String>("reportId")

    suspend fun loadDraft(): ReportDraft? {
        val id = reportId ?: return null
        return repository.loadDraft(id)
    }
}
~~~

**Khái niệm:** `ReportRepository` và `ReportDraft` là interfaces/domain types giả định. Lưu route ID nhỏ giúp tìm đúng durable object sau restart. Nếu saved-state không có (cold start từ launcher/task bị loại bỏ), navigation phải có fallback an toàn (report list/last active account), không tự mở report của tài khoản trước.

### 15.2. Compose `remember` và `rememberSaveable`

- `remember`: giữ dữ liệu qua recompositions khi composition tồn tại, **không** phải cold-process persistence.
- `rememberSaveable`: phục hồi phần UI state hỗ trợ qua cơ chế saved state trong các điều kiện được OS/host giữ; kích thước/serialization giới hạn.
- `ViewModel`: vượt configuration change thông thường, nhưng **không** sống sau system process death.
- `SavedStateHandle`: state nhỏ được cung cấp khi host đã save; không bảo đảm sau mọi form of termination.
- `Room`/files: nguồn durable business data, có version/migration và ownership.

Không lưu ảnh binary lớn, token, toàn bộ list báo cáo hoặc durable outbox trong saved-state Bundle. Saved state có thể bị giới hạn bộ nhớ Binder/serialization, và hệ thống có quyền không giữ nếu task bị dismiss hoặc flow không đủ điều kiện.

## 16. Android: chẩn đoán offline outbox/WorkManager sau restart

Một outbox record mẫu:

~~~text
operation_id: P-104
report_id: R-104
account_id: A
tenant_id: X
phase: REMOTE_UNKNOWN
payload_revision: 8
attempt_count: 1
last_error: RESPONSE_LOST
next_retry_at: deterministic policy
server_revision: null
~~~

**WorkManager không phải database nghiệp vụ**. Một WorkRequest có thể được persist/schedule lại theo chính sách OS và unique work, nhưng app vẫn cần domain outbox đủ để biết **operation đang ở phase nào** và có bị server commit chưa.

### 16.1. Kết hợp unique work với stable operation ID

~~~kotlin
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun scheduleSync(
    workManager: WorkManager,
    operationId: String
) {
    val request = OneTimeWorkRequestBuilder<SyncWorker>()
        // Worker input can carry an opaque operation ID;
        // worker loads owner/payload from durable store.
        .build()

    workManager.enqueueUniqueWork(
        "sync-operation-" + operationId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

**Code cần hoàn thiện trong dự án thực:** `SyncWorker` phải là một Worker đã khai báo, outbox persistence/worker input association phải được thiết kế; ví dụ trên chưa truyền `operationId` cho Worker, nên Worker không thể tự biết cần đọc operation nào trừ khi có một repository scan/claim theo tên work. **Không chép rồi kỳ vọng worker đồng bộ đúng P-104**; xem phiên bản truyền input đầy đủ ở mục tiếp theo.

### 16.2. Khi nào “scheduling succeeded” vẫn chưa phải success?

- `enqueueUniqueWork` thành công: chỉ là **yêu cầu scheduling**.
- Worker chạy xong `Result.success()`: có thể chỉ có nghĩa đã lưu một bước cục bộ, tuỳ contract của Worker.
- Domain outbox `SYNCED`: phải có server canonical ACK hoặc reconciliation record được kiểm chứng.
- Timeout/lost ACK: outbox REMOTE_UNKNOWN, không false SYNCED.
- OS force-stop: có semantics đặc biệt đối với scheduling và stopped package, khác cached-process kill.

### 16.3. Phiên bản Worker input rõ ràng

~~~kotlin
import androidx.work.Data
import androidx.work.workDataOf

fun syncRequestForOperation(
    operationId: String
) = OneTimeWorkRequestBuilder<SyncWorker>()
    .setInputData(
        workDataOf("operationId" to operationId)
    )
    .build()
~~~

Khi đọc input, Worker phải validate `operationId`, nạp owner/tenant từ DB bền, kiểm token thuộc đúng account và claim operation bằng transaction/idempotency guard. **Không** lấy current logged-in B làm token để upload record A.

### 16.4. Một failure hay gặp: dual scheduling khi cold launch

App có thể enqueue P-104 khi user nhấn Sync, rồi enqueue lại mỗi lần `Application.onCreate()`. Nếu mỗi lần tạo UUID mới, backend nhận logical operations khác nhau và tạo report trùng. Nếu dùng unique WorkManager ID nhưng domain operationID mỗi lần cũng mới, vấn đề vẫn tồn tại. Cần một **stable key từ outbox** qua mọi process.

## 17. File và database: hai hệ thống không có transaction chung

FieldReports có draft record R-104, ba ảnh và outbox P-104. Nếu code làm:

~~~text
1. Copy image1 to app files
2. Insert report and image1 path in DB
3. Copy image2 to app files
4. App process dies
5. Copy image3 and mark completed not reached
~~~

Có thể có:

- File orphan tồn tại nhưng DB không tham chiếu;
- DB record tham chiếu file chưa copy đủ;
- Attachment import state bị đánh dấu COMPLETE quá sớm;
- Camera/SAF URI grant hết hiệu lực;
- Outbox payload tham chiếu một file không còn;
- User thấy “đã lưu 3 ảnh” nhưng chỉ còn 1.

**Không thể atomic transaction trực tiếp bao trùm một filesystem rename và SQLite commit** chỉ bằng Room transaction thông thường. Cần một **state machine nhập tệp** và recovery cleanup.

### 17.1. Recovery-oriented staging

~~~mermaid
flowchart TD
    PICK["User selects images"] --> STAGE["Copy to app-private staging"]
    STAGE --> VERIFY["Hash, size, MIME, owner and file existence"]
    VERIFY --> TX["DB transaction: Report + Attachment metadata + Outbox"]
    TX --> COMMIT["Mark draft locally durable"]
    COMMIT --> UPLOAD["Upload P-104 from durable files"]
    TX --> FAIL["If failure, preserve error state"]
    FAIL --> RECOVER["Reconcile staging vs DB"]
    RECOVER --> VERIFY
~~~

**Đây là mô hình logic**, chi tiết crash consistency còn tùy file system, fsync/rename/transaction và API của từng nền tảng. Recovery phải có test tại các điểm ngắt. Không xóa một staging file chỉ vì operation status `REMOTE_UNKNOWN`; server có thể cần retry cùng payload.

### 17.2. Snapshot metadata và file checksum

Trước/ sau kill, lưu trong **test environment**: attachment ID, file size, content digest của synthetic ảnh, owner và report revision. Không lưu ảnh thật vào logger. Nếu file tồn tại nhưng checksum đổi, điều tra partial write/corruption; nếu file missing, điều tra temp/cache lifetime và importer.

## 18. Authentication và storage khóa: lỗi chỉ xuất hiện ở cold launch

Một process sống có thể giữ decrypted in-memory key/session; sau kill, app phải re-read KeyStore/Keychain và có thể gặp:

- Android KeyStore key bị invalidated hoặc user authentication required;
- Device chưa được mở khóa sau reboot, credential-encrypted storage chưa sẵn;
- iOS file được gắn protection class không đọc được khi máy locked;
- iOS Keychain item với accessibility class chỉ available khi unlocked;
- Authentication token refresh cần network nhưng user đang offline;
- App khôi phục route R-104 trước khi kiểm current account, làm lộ cached data A/X sang B/Y;
- Session generation reset về default và callback cũ không còn được fencing đúng.

### 18.1. Thứ tự khởi tạo an toàn

~~~text
App process starts
    ↓
Load minimal non-sensitive app configuration
    ↓
Check protected storage/key availability
    ↓
Restore authenticated principal and tenant scope
    ↓
Validate session generation / token refresh policy
    ↓
Load only owner-scoped report IDs and outbox
    ↓
Render allowed UI; otherwise login/locked/loading
    ↓
Reconcile remote operations under correct principal
~~~

Nếu key chưa available, UI nên hiển thị “Cần mở khóa/đăng nhập lại” theo policy, **không fallback ghi plaintext**. Nếu session không thể xác nhận vì offline, không cho truy cập dữ liệu nhạy cảm trái chính sách; cached read-only mode cần được thiết kế và kiểm tra riêng.

## 19. iOS: lấy crash report, jetsam và device logs

Apple phân biệt:

- **Crash report:** Exception type, thread backtraces, termination reason; phải **symbolicate** với đúng dSYM/build UUID để đọc function names.
- **Jetsam event report:** Memory pressure và các process/system conditions khiến OS thu hồi memory, **thường không có thread backtrace** như crash report.
- **Device console logs:** Các sự kiện OS/app và signposts khi còn trong logging buffer.
- **App Store/TestFlight diagnostics:** Có thể lấy nhiều crash reports từ Xcode Organizer, nhưng **không giả Organizer chứa jetsam/watchdog/thermal events**; các logs đó có thể phải lấy từ device.
- **MetricKit:** Hỗ trợ đo metrics/diagnostics aggregate trong điều kiện sản phẩm và phiên bản OS phù hợp; không cung cấp “callback đúng vào mili giây app chết”.

### 19.1. Quy trình đọc crash/jetsam có thứ tự

1. Ghi model, iOS build, app version/build UUID và thời gian tái hiện.
2. Mở Xcode Device Hub/Reports hoặc công cụ lấy diagnostic logs được Apple hỗ trợ.
3. Tìm đúng report và **đúng app process/extension**, không nhầm background extension với main app.
4. Với crash, symbolicate bằng archive/dSYM khớp binary UUID.
5. Với jetsam, xem memory pressure, app priority và các process cạnh tranh; không tìm stack trace của app ở một report vốn không chứa.
6. Đối chiếu last known durable state R-104/P-104 và new launch logs.
7. Tái hiện trên thiết bị cùng RAM/OS class nếu có thể.
8. Sửa root cause và có regression test; không kết luận “iOS tự kill là bug OS”.

### 19.2. Metrics API mới và API cũ

Tài liệu Apple hiện có các kiểu `ForegroundTerminationMetric`, `BackgroundTerminationMetric` trong MetricKit với những bộ đếm termination theo nguyên nhân. API cũ `MXAppExitMetric` đã được đánh dấu **deprecated** trong tài liệu hiện tại; cần đọc `MetricResult.foregroundTermination(_:)` / `.backgroundTermination(_:)` và kiểm version availability trước khi port code. **Không** khẳng định một version cũ tự có API mới, hoặc dựa vào counters như per-user forensic proof cho một event cụ thể.

## 20. Structured logging trên iOS không lộ dữ liệu

`Logger` trong framework OSLog cho phép phân nhóm và privacy annotations. Ví dụ:

~~~swift
import Foundation
import OSLog

struct DiagnosticContext {
    let launchId: String
    let operationId: String
    let accountScopeHash: String
}

final class Diagnostics {
    private let logger = Logger(
        subsystem: "com.example.fieldreports",
        category: "process-recovery"
    )

    func started(_ context: DiagnosticContext) {
        logger.info(
            "New process launch: \(context.launchId, privacy: .public)"
        )
        logger.debug(
            "Operation: \(context.operationId, privacy: .private)"
        )
        logger.debug(
            "Owner scope: \(context.accountScopeHash, privacy: .private)"
        )
    }

    func restoredDraft(revision: Int) {
        logger.info("Restored local revision \(revision)")
    }
}
~~~

**Ví dụ không phải thư viện logging hoàn chỉnh:** Dùng `.private` cho identifiers có thể tương quan người dùng; còn `.public` chỉ cho marker ngẫu nhiên không nhạy cảm. Không log raw photo URLs, authorization headers, access tokens, report description hoặc keychain material. Log privacy/redaction cần xem trên build Release/OS config, không giả log debug lúc nào cũng tồn tại.

### 20.1. Launch session và scene session khác nhau

iPad có thể có nhiều scenes của **một process**; mỗi scene có `UISceneSession` và lifecycle riêng. Nếu một scene bị đóng, không có nghĩa app process đã chết. Đừng tăng `launchId` mỗi lần `scenePhase` thay đổi hoặc SwiftUI view reappears; launch ID cần đại diện **process instance**.

### 20.2. Không chờ process “tạm biệt” mới ghi log

Giống Android, iOS không bảo đảm sẽ chạy cleanup callback khi jetsam/system termination. Diagnostics phải được ghi trong các mốc đã biết trước: local commit, outbox enqueue, attachment import, background entry, request start, server reply, session owner switch. Cần dùng một durable ledger riêng nếu dữ liệu đó quan trọng hơn telemetry.

## 21. Chẩn đoán upload khi process bị kết thúc giữa request

Một request HTTP không phải transaction hai chiều với client. Giả định timeline:

~~~text
Client A/X (R-104, P-104)                 Backend
        |                                   |
        |---- POST /reports P-104 -------->|
        |                                   | validate owner & payload
        |                                   | commit report revision 9
        |                                   | save idempotency result P-104
        X process terminated                |
        |                                   |--- 200 ACK (not delivered)
        |
      New process
        |
        |-- local sees REMOTE_UNKNOWN ----->| GET status by P-104
        |<----------- CONFIRMED rev 9 ------|
        |
      UI = SERVER_CONFIRMED
~~~

Ba điều kiện khác nhau:

- **Không gửi được request**: backend chưa biết P-104; retry có thể thực hiện sau auth/constraints.
- **Request đến, backend từ chối trước commit**: có definitive failure nếu response/bằng chứng xác thực tồn tại.
- **Request có thể đã commit, ACK mất**: **REMOTE_UNKNOWN**, phải query/retry **cùng P-104** theo idempotency contract.

Không dùng `Result.failure()` của Worker hay Kotlin `CancellationException` để suy “server rollback”. Server có thể đã commit trước khi client process bị kill.

### 21.1. Tách operation identity, attempt identity và server revision

| Trường | Ví dụ | Có đổi qua retry? | Vai trò |
| --- | --- | --- | --- |
| `reportId` | R-104 | Không khi sửa cùng report | Identity đối tượng |
| `operationId` | P-104 | **Không** | Idempotency key logical command |
| `attemptId` | a1, a2 | Có | Phân biệt HTTP attempts |
| `accountId`/`tenantId` | A/X | Không cho cùng operation | Ràng buộc owner |
| `payloadRevision` | 8 | Không trong P-104 | Snapshot lệnh; report edit mới là operation mới nếu policy yêu cầu |
| `serverRevision` | 9 | Do backend xác nhận | Remote truth |
| `requestStatus` | QUEUED/REMOTE_UNKNOWN | Có | Phản ánh trình tự mạng |
| `UIStatus` | Chờ đồng bộ/Đang đối soát | Có | Trình bày nguồn sự thật tương ứng |

### 21.2. Lỗi dùng timestamp làm idempotency key

Nếu code tạo `operationId = UUID.randomUUID()` ngay trước mỗi network attempt, sau relaunch sẽ tạo ID mới dù user không ra lệnh mới. Backend idempotency không thể dedupe hai lệnh với keys khác nhau. Tạo operation ID **khi người dùng ra logical command**, lưu bền cùng report/outbox, và đọc lại khi retry.

## 22. State machine phục hồi và bộ bất biến

~~~mermaid
stateDiagram-v2
    [*] --> LOCAL_SAVED
    LOCAL_SAVED --> QUEUED: User requested sync
    QUEUED --> RUNNING: Claimed by worker
    RUNNING --> REMOTE_UNKNOWN: Timeout / process interrupted
    RUNNING --> RETRYABLE: Known transient failure
    RUNNING --> WAITING_AUTH: Session unavailable
    RUNNING --> REJECTED: Definitive server rejection
    RUNNING --> SYNCED: Verified server ACK
    REMOTE_UNKNOWN --> SYNCED: Reconcile confirmed
    REMOTE_UNKNOWN --> QUEUED: Reconcile not found / safe retry
    RETRYABLE --> QUEUED: Retry after backoff
    WAITING_AUTH --> QUEUED: Same owner re-authenticated
    SYNCED --> SYNCED: Same confirmation replay (idempotent)
~~~

**Không phải chuẩn chung:** Transition table là chính sách giả định của FieldReports, cần thích nghi với backend contract. Backend “not found” có thể không đủ chứng minh không commit nếu database replication chưa nhất quán; lúc đó cần authoritative idempotency query/canonical consistency rule, không retry theo dữ liệu eventual-consistency một cách mù quáng.

**Bất biến:**

1. UI không được hiện SYNCED nếu chỉ biết local commit/work enqueue.
2. `REMOTE_UNKNOWN` không bị tự suy thành “server không nhận”.
3. Operation P-104 được ghi trước khi gửi lần đầu; identity không đổi qua kill.
4. State `SYNCED` phải có canonical server operation proof/revision.
5. `owner(A/X)` không đổi trong operation đã tạo, bất kể current session.
6. Worker không sử dụng token của B để upload operation của A.
7. Retry có giới hạn/backoff, không busy loop làm mất pin.
8. Duplicate callback/reconciliation không tạo double business effect.
9. Nếu app gặp kill trước khi atomic local commit, UI không được khẳng định đã lưu bền.
10. Record chưa đồng bộ không bị xóa chỉ vì Worker báo `Result.success()` theo một bước nội bộ.

### 22.1. Một reducer thuần phục vụ chẩn đoán

~~~kotlin
enum class SyncPhase {
    LOCAL_SAVED, QUEUED, RUNNING,
    REMOTE_UNKNOWN, RETRYABLE,
    WAITING_AUTH, REJECTED, SYNCED
}

data class SyncState(
    val operationId: String,
    val accountId: String,
    val tenantId: String,
    val phase: SyncPhase,
    val serverRevision: Long? = null
)

sealed interface SyncSignal {
    data object Start : SyncSignal
    data object LostAck : SyncSignal
    data class ServerConfirmed(
        val operationId: String,
        val accountId: String,
        val tenantId: String,
        val revision: Long
    ) : SyncSignal
}

sealed interface Decision {
    data class Accept(val state: SyncState) : Decision
    data object Invalid : Decision
    data object OwnerMismatch : Decision
}

fun reduceSync(
    old: SyncState,
    event: SyncSignal
): Decision = when (event) {
    SyncSignal.Start ->
        if (old.phase == SyncPhase.QUEUED)
            Decision.Accept(old.copy(phase = SyncPhase.RUNNING))
        else Decision.Invalid

    SyncSignal.LostAck ->
        if (old.phase == SyncPhase.RUNNING)
            Decision.Accept(old.copy(phase = SyncPhase.REMOTE_UNKNOWN))
        else Decision.Invalid

    is SyncSignal.ServerConfirmed -> {
        if (old.operationId != event.operationId ||
            old.accountId != event.accountId ||
            old.tenantId != event.tenantId) {
            Decision.OwnerMismatch
        } else if (old.phase == SyncPhase.SYNCED &&
            old.serverRevision == event.revision) {
            Decision.Accept(old)
        } else if (old.phase in setOf(
                SyncPhase.RUNNING,
                SyncPhase.REMOTE_UNKNOWN
            )) {
            Decision.Accept(
                old.copy(
                    phase = SyncPhase.SYNCED,
                    serverRevision = event.revision
                )
            )
        } else Decision.Invalid
    }
}
~~~

**Yêu cầu build:** `data object` cần Kotlin 1.9 trở lên; dự án Kotlin cũ có thể dùng `object` và điều chỉnh equality. Đây là domain reducer rút gọn, chưa có retry/auth events hoặc repository transaction. Phải kiểm server response signature/ownership ở network/backend boundary; so ID string trong reducer không tự là AuthZ.

## 23. Sửa Android Worker: tái đọc operation bền và guard owner

Không dùng một Worker giữ nguyên `ReportDraft` in-memory từ Activity cũ. Một Worker nên đọc **ID** rồi nạp bản ghi durable với owner.

~~~text
Worker starts (maybe in new process)
    |
    +-- input operationId = P-104
    |
    +-- load outbox op P-104 by transaction
    |
    +-- if missing: record reason, do not manufacture P-104
    |
    +-- validate current authenticated owner A/X
    |      |
    |      +-- session B/Y or unavailable:
    |              mark WAITING_AUTH / defer securely;
    |              do not use B token
    |
    +-- acquire claim/version guard
    |
    +-- load staged files, verify all attachments available
    |
    +-- send with same idempotency key P-104
    |
    +-- verify server canonical result
    |
    +-- DB commit SYNCED only on proof,
           otherwise REMOTE_UNKNOWN/RETRYABLE
~~~

### 23.1. Code phác thảo có lỗi cần unit-test

~~~kotlin
// WRONG: app restarts, constructs a new operation ID.
suspend fun retryBad(report: ReportDraft) {
    gateway.upload(
        report = report,
        idempotencyKey = java.util.UUID.randomUUID().toString()
    )
}
~~~

Bản an toàn về mặt identity:

~~~kotlin
// Outline: repository retrieves the durable P-104.
suspend fun retryOperation(
    operationId: String,
    repo: OutboxRepository,
    gateway: UploadGateway
) {
    val operation = repo.readOperation(operationId) ?: return

    // validate owner/session and claim state transactionally
    // before sending. These are not shown here.
    val response = gateway.upload(
        operation,
        idempotencyKey = operation.operationId
    )
    repo.applyVerifiedOutcome(operation, response)
}
~~~

**Code chỉ là skeleton, không dùng như implementation hoàn chỉnh:** `OutboxRepository`/`UploadGateway` là interfaces giả định; chưa xử lý token refresh, transaction, request signature, status mapping hoặc cancellation. Điều cốt yếu là **không tạo ID mới và không apply response chưa xác minh**.

### 23.2. Sự cố `Result.success()` bị hiểu sai

Nếu Worker gặp expired token và trả `Result.success()` sau khi ghi `WAITING_AUTH`, WorkManager job finished nhưng **operation chưa SYNCED**. UI phải đọc domain state `WAITING_AUTH` chứ không tự map `WorkInfo.State.SUCCEEDED` thành server success. Đây là lỗi phổ biến khi chẩn đoán false SYNCED sau process death.

## 24. Android: notification, PendingIntent và multiple entry points

Sau process death, app có thể được mở từ:

- Launcher icon;
- Recent task (nếu task còn);
- Notification tap;
- Deep link/app link;
- Share sheet/other app Intent;
- PendingIntent do app/system giữ;
- WorkManager/receiver/service callback theo điều kiện OS.

Từng đường vào có thể bỏ qua các màn hình login/navigator đã khởi tạo khi người dùng mở app từ launcher. **Không phụ thuộc static singleton** để lấy `reportId`, tenant hoặc token khi xử lý notification/deep link.

### 24.1. R-104 từ notification lúc process mới

~~~text
Notification contains:
  routeType = REPORT_DETAIL
  reportId = R-104 (opaque ID)

On click after cold process start:
  validate Intent and auth principal
  check owner/tenant on repository + backend
  load R-104 if authorized
  otherwise route to login/unauthorized
~~~

**Không đưa access token, dữ liệu báo cáo, GPS hoặc ảnh khách hàng trực tiếp vào notification extras.** Intent extras có thể bị quan sát trong một số bối cảnh/hành vi platform; dùng ID tối thiểu, immutable/mutable PendingIntent flags phù hợp requirement/targetSdk và validate ở điểm nhận.

### 24.2. Test case route restore

1. A đang xem R-104, app background.
2. Process cũ bị kill có bằng chứng.
3. Notification của R-104 được tap → process mới.
4. App chỉ hiển thị R-104 sau auth+owner check.
5. B/Y login, tap cùng notification → access denied, không leak.
6. Nếu user nhấn Back, navigation không mở “activity ma” từ process cũ.
7. Repeated PendingIntent không tạo duplicate upload P-104.

### 24.3. Multi-process Android

App có thể cấu hình `android:process=":remote"` cho service/provider. `Application.onCreate()` và PID có thể chạy **nhiều lần trong các process khác nhau**. Ghi `processName` trong logs, không lấy một PID global để kết luận toàn app đã restart. Một crash ở remote process không đồng nghĩa main Activity process chết; `ApplicationExitInfo` cần match chính process.

## 25. iOS background URLSession: file-backed upload và re-association

Ví dụ khái niệm:

~~~swift
import Foundation

final class BackgroundUploadCoordinator: NSObject,
    URLSessionTaskDelegate {

    private let identifier =
        "com.example.fieldreports.background-upload"

    private lazy var session: URLSession = {
        let config = URLSessionConfiguration.background(
            withIdentifier: identifier
        )
        // Configure discretionary/connectivity policy as required.
        return URLSession(
            configuration: config,
            delegate: self,
            delegateQueue: nil
        )
    }()

    func start(
        request: URLRequest,
        stagedFileURL: URL,
        operationId: String
    ) {
        // Durable repository must already own operationId
        // and staged file before task starts.
        let task = session.uploadTask(
            with: request,
            fromFile: stagedFileURL
        )
        task.taskDescription = operationId
        task.resume()
    }
}
~~~

**Mã minh họa không hoàn chỉnh:** Chưa có URLSession delegate completion, error handling, response validation, token injection, file protection, outbox transaction hoặc session handler. `taskDescription` có thể hữu ích cho correlation nhưng **không thay durable outbox**; sau relaunch cần `getAllTasks` và map về operation records theo policy. Nếu dùng URLSession background, phải dùng **file-backed upload** theo contract cần tiếp tục khi process vắng mặt; không lưu payload lớn chỉ trong RAM.

### 25.1. Khi OS relaunche app vì background session events

Mô hình điều phối cần:

1. App delegate nhận `application(_:handleEventsForBackgroundURLSession:completionHandler:)` khi iOS giao events tương ứng.
2. Lưu completion handler theo session identifier một cách an toàn.
3. Tạo lại `URLSessionConfiguration.background(withIdentifier:)` với **đúng identifier** và delegate.
4. Xử lý task completion/reponse/error; kiểm operation P-104 trong durable repository.
5. Chỉ khi toàn bộ background session events đã giao, gọi saved completion handler theo contract, từ callback delegate thích hợp.
6. Khi relaunch khác (launcher), cũng rehydrate/reconcile pending operations.
7. Nếu user force quit, **không giả** OS sẽ tự relaunche app và tiếp tục background transfers.

**Cảnh báo:** Đừng gọi background completion handler ngay khi vừa nhận method, trước khi URLSession delegate hoàn thành delivery; OS có thể xem app đã xử lý xong, dẫn tới mất cơ hội thu evidence. Ngược lại, không giữ completion handler mãi sau khi events đã xử lý.

### 25.2. Hành vi khác nhau giữa system termination và force quit

Apple ghi rõ background sessions có thể tiếp tục khi OS terminate app vì lý do thông thường, nhưng khi user force quit qua multitasking, hệ thống **hủy background transfers** và **không tự động relaunche app** để tiếp tục; cần user launch lại. Vì vậy một bài test gọi `app.terminate()` trong XCUITest **không chứng minh** cùng semantics với jetsam hoặc user swipe-force-quit trên physical iPhone.

## 26. iOS protected files và Keychain: kiểm thử trạng thái trước/sau khóa

Sau cold launch, một file tồn tại nhưng đọc thất bại có thể bị hiểu nhầm là “data bị mất”. Kiểm:

- File URL/path có còn trong app container không?
- File protection class là gì và current device unlock state?
- Device vừa reboot chưa qua first unlock?
- Keychain item cần user presence/biometric không?
- App có bị foreground/background khác lúc read?
- Session A đã logout, key bị xóa có chủ đích không?
- Thao tác dùng file-backed upload có được OS cho phép đọc file trong background khi khóa không?
- Có silent `catch { return emptyData }` khiến UI hiển thị “không có báo cáo” thay vì “temporarily locked”?

Ví dụ phân loại lỗi:

~~~text
readDraft(R-104):
    SUCCESS -> decode and validate owner
    PROTECTED_DATA_UNAVAILABLE -> show locked/retry state
    FILE_NOT_FOUND -> run recovery scan, report missing asset
    CORRUPTED -> surface integrity error / preserve evidence
    OWNER_MISMATCH -> deny access, never render payload
~~~

**Không “sửa” bằng cách chuyển mọi file sang protection `.none`** mà không đánh giá dữ liệu và rủi ro. Một background transfer cần cấu hình file protection hợp lệ, bảo vệ key và quyền truy cập theo security policy.

### 26.1. iOS scene restoration phải auth-check lại

SwiftUI `@SceneStorage("lastReportId") var lastReportId` (ví dụ) có thể nhớ route ID khi OS hỗ trợ restoration. Nhưng khi B/Y login, **không tự mở lastReportId của A/X**. Cần owner gate từ durable repo/backend trước khi render nội dung, và reset scene route khi account changed nếu policy yêu cầu.

## 27. Concurrency: callback từ process/session cũ không được ghi sai

Sau process death, callback trong process cũ không thể tiếp tục chạy trong process đã bị kill. Tuy nhiên **các callback muộn từ một request/worker/session khác sau một lần app khởi động mới** và từ **cùng process khi user đổi account** vẫn có thể phát sinh. Phân biệt:

1. **Old process callback:** Không còn chạy sau process bị OS kill.
2. **OS-owned response/background URLSession:** OS có thể giao lại event cho process mới, đó là **một callback mới có nguồn từ tác vụ cũ**.
3. **Same-process late callback:** A logout, B login khi process vẫn sống, response A về muộn.
4. **Backend webhook/push:** Remote event của A có thể được delivery vào B session.
5. **WorkManager job retry:** Worker mới đọc P-104 của A nhưng `currentUser` đang B.

### 27.1. Owner fencing ở điểm commit

Một domain gate thuần:

~~~kotlin
data class OwnerStamp(
    val accountId: String,
    val tenantId: String,
    val sessionGeneration: String
)

fun canApplyResult(
    initiatedBy: OwnerStamp,
    current: OwnerStamp
): Boolean = initiatedBy == current
~~~

**Không dùng một in-memory `generation=0` reset mỗi process** như bằng chứng đủ mạnh: sau restart các generation có thể va nhau. Sử dụng opaque session generation gắn với xác thực, bền/được cấp lại có chủ đích và kiểm owner tại durable write transaction. Backend vẫn phải bảo vệ bằng token principal, AuthZ và idempotency.

### 27.2. Side effect cần guard ở cả ba ranh giới

- **UI:** Khi callback owner A không khớp B, không render.
- **Storage:** Transaction write phải kiểm `WHERE account_id=A AND tenant_id=X AND version=...`; không tự đưa dữ liệu A vào partition B.
- **Backend:** API không được tin accountId mà mobile gửi; kiểm authenticated principal và resource ownership.

Test UI “không thấy report A” chưa chứng minh không có write sai vào DB; cần integration/security tests.

## 28. Kill injection theo điểm ngắt: tạo test có thể lặp lại

Một lỗi chỉ xuất hiện 1/100 lần thường là race giữa **commit** và **kill**. Không dùng `sleep(200)` để hy vọng kill đúng chỗ. Tạo **test-only barriers** tại các boundary:

| Injection point | Trạng thái trước kill | Kết quả kỳ vọng sau restart |
| --- | --- | --- |
| K0 | User đang nhập, chưa bấm Save | UI restore theo UX policy; không claim saved |
| K1 | Save requested, chưa DB commit | Không báo LOCAL_SAVED; giữ draft nếu policy autosave đã bền |
| K2 | DB report commit, file import chưa hoàn tất | Recovery phát hiện partial staging |
| K3 | Attachment staged đủ nhưng outbox chưa commit | Không tạo missing refs; cleanup hoặc resume |
| K4 | Outbox P-104 durable, chưa gửi HTTP | Recovery enqueue/retry same P-104 |
| K5 | HTTP sent, backend chưa commit | Reconcile unknown/retry same key |
| K6 | Backend commit, ACK chưa tới app | REMOTE_UNKNOWN rồi canonical confirmed, one effect |
| K7 | ACK nhận nhưng DB chưa mark SYNCED | Reconcile confirmed, không duplicate |
| K8 | DB marked SYNCED, UI chưa render | UI load server-backed state khi mới mở |
| K9 | Logout A bắt đầu, một callback vẫn pending | Owner fencing, không ghi vào B |
| K10 | App background và device vừa khóa | Protected storage state không bị coi data loss |

### 28.1. Test-only barrier không nên trở thành backdoor production

Có thể inject `FaultController` chỉ trong test build:

~~~text
faultController.pauseAt("after-outbox-commit")
testHarness.waitUntilPaused()
testHarness.terminateAppProcess()
testHarness.launchNewProcess()
assert recovery state
~~~

**Không** để production nhận deep link `killSelf`/`deleteDB` không xác thực. Test hook phải build-time gated, không vô tình đóng gói vào bản phát hành. Trong UI/device test, một kill có thể chấm dứt chính instrumentation process; nên dùng **external controller** hoặc tách orchestration qua CI/ADB, không chạy kill trong process chứa test assertion cuối cùng.

### 28.2. Bài test dùng crash injection và bài test dùng LMK khác nhau

Crash injection chỉ giúp chứng minh code phục hồi khi process bất ngờ biến mất. Nó **không chứng minh** OS kill do low memory. Phần phục hồi dữ liệu có thể test bằng forced crash có kiểm soát, còn nguyên nhân LMK cần memory/OS evidence riêng.

## 29. XCTest/XCUITest: kiểm tra cold launch, không giả jetsam

XCUITest chạy ngoài app target và có thể:

1. Thiết lập synthetic fixture và launch arguments trong test build;
2. Launch app, điền form, bấm Save và kiểm UI LOCAL_SAVED;
3. Gọi `XCUIApplication.terminate()` để kết thúc app target theo test API;
4. Gọi `launch()` lại và kiểm R-104 được đọc từ persistent store;
5. Kiểm UI không báo Synced khi backend chưa confirm;
6. Đọc kết quả XCTest và app/network logs.

Ví dụ rút gọn:

~~~swift
import XCTest

final class ReportRelaunchUITests: XCTestCase {

    func testCommittedDraftSurvivesColdLaunch() {
        let app = XCUIApplication()
        app.launchArguments = [
            "-uiTesting",
            "-fixture",
            "R-104"
        ]

        app.launch()
        let save = app.buttons["save_draft_button"]
        XCTAssertTrue(save.waitForExistence(timeout: 10))
        save.tap()

        let saved = app.staticTexts["local_saved_status"]
        XCTAssertTrue(saved.waitForExistence(timeout: 10))

        app.terminate()
        app.launch()

        XCTAssertTrue(
            app.staticTexts["R-104"].waitForExistence(timeout: 10)
        )
        XCTAssertTrue(
            app.staticTexts["local_saved_status"]
                .waitForExistence(timeout: 10)
        )
    }
}
~~~

**Điều kiện:** Test build FieldReports phải khai báo accessibility identifiers/fixture handling tương ứng; ví dụ không thể chạy nguyên văn nếu app chưa có các identifiers. `XCUIApplication.terminate()` kiểm **terminate/relaunch**, **không tự mô phỏng jetsam** hoặc user force quit đặc thù. Nếu app chỉ báo local-saved do fixture ngay khi launch mà không có DB commit, cần integration test/assert durable fixture để tránh pass giả.

### 29.1. Cách tăng độ trung thực của iOS test

- Dùng iPhone thật với OS/build có thể tái hiện issue.
- Ghi app launch ID và scene ID.
- Thu crash/jetsam report tương ứng từ device nếu có.
- Kiểm background session/file protection khi locked.
- Tách system kill và user force quit.
- Không cho XCUITest helper được quyền vượt authorization của production path.
- So sánh app binary/signing/entitlements với release-like build.

## 30. Chẩn đoán bằng decision tree thay vì sửa mò

~~~mermaid
flowchart TD
    START["Bug occurs after app returns"] --> NEW{"Was a new process proved?"}
    NEW -- "No" --> SAME["Check activity/scene recreation, app memory and navigation"]
    NEW -- "Yes" --> REASON{"OS exit evidence available?"}
    REASON -- "Crash/ANR" --> CRASH["Read stack/tombstone/watchdog, symbolicate"]
    REASON -- "LMK/jetsam" --> MEM["Read memory pressure, app heap/assets"]
    REASON -- "Force-stop/quit" --> FORCE["Apply explicit restart/scheduler policy"]
    REASON -- "Unknown" --> UNK["Record INCONCLUSIVE reason, collect more evidence"]
    CRASH --> STATE["Inspect durable report/outbox before and after"]
    MEM --> STATE
    FORCE --> STATE
    UNK --> STATE
    STATE --> DB{"R-104 persisted?"}
    DB -- "No" --> COMMIT["Find missing commit/import boundary"]
    DB -- "Yes" --> AUTH{"Owner/file keys accessible?"}
    AUTH -- "No" --> SECURITY["Check account scope, KeyStore/Keychain, URI grants"]
    AUTH -- "Yes" --> SYNC{"Backend P-104 confirmed?"}
    SYNC -- "Yes" --> UI["Restore verified SYNCED once"]
    SYNC -- "No or unknown" --> QUEUE["Keep pending/reconcile with same P-104"]
    COMMIT --> TEST["Create kill-injection regression"]
    SECURITY --> TEST
    UI --> TEST
    QUEUE --> TEST
~~~

### 30.1. Một triage không nên kéo dài vô hạn

Mỗi nhánh cần tạo **evidence hoặc action**: collect symbolicated crash, inspect DB revision, trigger controlled kill, verify endpoint or owner. Nếu không thu được OS cause, ghi rõ `CAUSE_UNKNOWN` và tập trung vào invariant phục hồi: dữ liệu đã commit vẫn phải tồn tại dù nguyên nhân process death chưa xác định.

### 30.2. Sửa lỗi tận gốc, không chỉ biến test thành xanh

- Nếu save chưa commit: sửa contract success/transaction.
- Nếu mất ảnh: sửa file staging/import/recovery/URI permission.
- Nếu sinh ID mới: sửa outbox/idempotency.
- Nếu dùng session B: thêm owner fencing ở UI, local DB, backend.
- Nếu cold launch crash: sửa dependency initialization/migration/restoration.
- Nếu jetsam do ảnh: giảm peak memory, streaming/downsampling, release caches.
- Nếu OS không giao background task đúng giờ: sửa UX PENDING/recovery, không giả SLA.
- Nếu test nhầm Activity recreation với process death: sửa **test precondition**, không sửa production code không liên quan.

## 31. Incident timeline: nối các nguồn bằng chứng thành một câu chuyện

Một incident có thể chứa nhiều logs nhưng vẫn chưa có **chuỗi nhân quả**. Cần lập timeline theo mốc thời gian và phân loại nguồn bằng chứng.

Ví dụ (số liệu giả):

| Giờ tương đối | Nguồn | Quan sát | Mức tin cậy |
| --- | --- | --- | --- |
| T+0 ms | UI instrumentation | A/X mở R-104, ba ảnh | Cao với thao tác đã kiểm |
| T+120 ms | DB transaction | R-104 revision 8, P-104 committed | Cao nếu đọc durable DB |
| T+240 ms | HTTP/network | P-104 request bắt đầu | Cao cho client send start, không chứng minh backend nhận |
| T+360 ms | Backend transaction | P-104 committed, serverRevision 9 | Cao nếu canonical backend log/DB |
| T+400 ms | Android OS log | Cached process bị kill | Cần OS reason/PID tương quan |
| T+430 ms | Client analytics | Không có ACK | Thiếu event không chứng minh response không tới |
| T+2 phút | App launch | New launch L101, PID mới | Cao cho process mới |
| T+2 phút + 1s | Repository | P-104 REMOTE_UNKNOWN | Cao cho local state |
| T+2 phút + 2s | Backend status | P-104 đã CONFIRMED revision 9 | Cao cho remote truth |
| T+2 phút + 3s | UI | Chuyển từ pending sang SYNCED | Cao nếu UI assertion có oracle |

**Quan trọng:** Thời gian client và server có thể lệch clock. Dùng monotonic clock cho khoảng thời gian trong **một process**, UTC timestamps/log correlation IDs cho nhiều hệ thống, và biết mức sai lệch NTP/device user clock. Không dùng timestamp ordering tuyệt đối để kết luận response đã gửi **trước** kill nếu thiết bị lệch vài phút.

### 31.1. Phân loại ba loại claim

- **Observed:** “PID L100 biến mất, L101 xuất hiện”; “DB revision 8 còn tồn tại”.
- **Inferred:** “OS có thể đã giết cached process do memory pressure” khi chỉ có SIGKILL mà thiếu LMK evidence.
- **Unknown:** “Response có được socket đẩy tới client trước kill hay không”.

Báo cáo tốt nêu rõ loại claim; không tô “nguyên nhân OS” bằng suy đoán khi lỗi thực là `onDestroy`-only persistence.

### 31.2. Evidence precedence

Trong một tranh luận “đã sync hay chưa”:

1. Backend authoritative idempotency/revision records;
2. Durable local outbox/DB records cùng owner;
3. OS process-exit/diagnostic evidence;
4. Structured app logs và test harness reports;
5. Screenshot/UI text;
6. Người dùng kể lại hoặc một timeline không có IDs.

**Không có một thứ tự tuyệt đối cho mọi câu hỏi**; ví dụ đối với accessibility bug, screenshot/semantics là evidence chính. Nhưng đối với server commit, UI banner không mạnh hơn backend ledger.

## 32. Chẩn đoán memory pressure: khác OutOfMemoryError và jetsam

Hai nhóm lỗi dễ bị nhầm:

**Managed heap allocation failure:** Ứng dụng vẫn đang xử lý và một allocation thất bại, có thể tạo `OutOfMemoryError` (Android) hoặc crash/memory exception khác. Có stack traces theo cơ chế của crash.

**OS memory pressure termination:** Hệ điều hành thu hồi process, có thể không tạo exception/callback trong app. Android LMK/`lmkd` và iOS jetsam là hai hệ thống với cách ghi bằng chứng khác.

### 32.1. Triệu chứng và hướng điều tra

| Triệu chứng | Khả năng | Công cụ/bằng chứng |
| --- | --- | --- |
| Android FATAL EXCEPTION OutOfMemoryError | Allocation trong process thất bại | Logcat stack, heap profiler, retained objects |
| Android cached process chết im lặng | LMK/freezer/other OS kill | ExitInfo reason, system memory logs, PID |
| Android UI đứng, sau đó process biến mất | ANR/watchdog | ANR traces, reason, main thread |
| iOS crash EXC_BAD_ACCESS | Memory access / native crash | Symbolicated crash report |
| iOS app nền biến mất lúc mở nhiều app | Jetsam | Jetsam report, memory pressure |
| iOS app chết do vượt background time | BG task expiration/watchdog | System diagnostics, MetricKit categories khi hỗ trợ |
| Crash ngay sau launch restore ảnh | Decoder/corrupt file/architecture | Exception stack + attachment fixture |
| App sống nhưng report rỗng | Data/state bug, không nhất thiết memory | DB revision + owner/route |

### 32.2. Image pipeline có thể làm tăng peak memory

Một ảnh nén JPEG 8 MiB không có nghĩa decode chỉ dùng 8 MiB. Ví dụ ảnh **4.000 × 3.000 px** có 12.000.000 pixels; buffer RGBA 4 bytes/pixel đã xấp xỉ **48.000.000 bytes (~45,8 MiB)** trước khi thêm copy, transform, preview hoặc image cache. Năm ảnh decode đồng thời có thể chiếm hàng trăm MiB.

**Các con số là phép tính minh họa**, không là memory budget thiết bị. Thực tế còn row stride, bitmap format, decoder buffers và GPU textures. Test memory pressure khi xử lý ảnh phải ghi **peak allocations/retained bitmaps**, không chỉ kích thước file trên đĩa.

### 32.3. Hành động sửa đúng nguyên nhân

- Decode/downsample theo kích thước UI cần dùng;
- Streaming import và upload từ file, không giữ toàn bộ ảnh trong RAM;
- Cache có giới hạn, giải phóng references theo lifecycle;
- Không bitmap-copy hai hoặc ba lần không cần thiết;
- Với Android CameraX/ImageAnalysis, đóng `ImageProxy` đúng contract;
- Với iOS AVFoundation/Photos, giải phóng buffers và tránh giữ `UIImage` full-resolution lâu;
- Tránh giữ Activity/UIViewController trong static singleton/listener;
- Tách kiểm thử memory leaks khỏi kiểm thử process-recovery correctness.

Giảm memory giúp **giảm tần suất process bị kill**, nhưng không là giải pháp thay persistence: một ứng dụng tốt vẫn phải phục hồi đúng khi OS hợp pháp kết thúc process.

### 32.4. Test memory leak không tạo false claim

Một heap dump có thể cho thấy leak nhưng không tự chứng minh leak đó gây LMK cụ thể. Ngược lại, LMK trên low-RAM device có thể xảy ra ngay cả khi app không leak. Cần correlate app size, OS pressure, peak images, process importance và process exit reason.

## 33. Diagnostic metrics cho release: nhìn cả nguyên nhân lẫn hậu quả

Một bảng metrics không nên chỉ đếm crashes. Một số lỗi process death **không có crash** nhưng làm mất nháp/đồng bộ trùng.

| Metric | Định nghĩa gợi ý | Rủi ro diễn giải |
| --- | --- | --- |
| `cold_launch_count` | Khởi chạy process mới, phân theo app version/OS | Không đồng nghĩa process death bất thường |
| `exit_reason_distribution` | Android ExitInfo hoặc iOS termination categories | Reason missing, API coverage khác |
| `draft_recovery_fail_rate` | Draft đã local-commit nhưng không đọc lại được | Cần biết mẫu số draft commits |
| `attachment_missing_after_restart` | Attachment ID trong DB nhưng file không tồn tại | Có thể do quota/cleanup/URI grant |
| `operation_identity_churn` | Một user command bị cấp ID mới khi retry | Có thể tạo duplicates |
| `remote_unknown_duration` | Thời gian P-104 ở REMOTE_UNKNOWN | OS/network delays có thể bình thường |
| `duplicate_business_effect_count` | Backend phát hiện lặp hiệu ứng cùng logical operation | Không thể suy từ HTTP attempts |
| `wrong_owner_event_rejected` | Response/worker bị owner fence chặn | Không log account PII |
| `false_synced_ui_count` | UI reported SYNCED without backend proof | Lỗi nghiêm trọng cần gate |
| `startup_crash_rate` | Crash khi cold launch/restore | Dùng crash logs có symbolication |
| `background_exit_rate` | iOS/Android termination events theo class | Không so 1:1 giữa OS |
| `recovery_p50/p95` | Thời gian từ relaunch đến UI consistent state | Tách protected-data unavailable |

### 33.1. Tính tỷ lệ với mẫu số đúng

Giả định 1.000 draft commits synthetic trong test:

- 970 phục hồi đầy đủ;
- 20 thiếu ảnh đính kèm;
- 10 không tìm thấy record.

Tỷ lệ khôi phục đầy đủ = **970/1.000 = 97%**. Nhưng đây **không** là “crash-free session rate” và không được dùng để tuyên bố tốt cho production; số liệu chỉ là bài tập. Mọi trường hợp mất draft đã được người dùng tin là lưu bền cần review nghiêm trọng, ngay cả khi tỷ lệ 97% trông cao.

### 33.2. Exits không phải tất cả bugs

Android `ApplicationExitInfo` có thể ghi user-requested hoặc package-update exits không phải bug app. iOS `BackgroundTerminationMetric` có categories normal/system-pressure/memory-limit; không gộp mọi lần thoát thành “crash” khi tính crash-free users. Cần phân loại reason, OS availability và severity.

### 33.3. Mô hình dữ liệu điều tra gọn và an toàn

~~~json
{
  "diagnosticVersion": 1,
  "launchId": "L101",
  "platform": "ANDROID",
  "osBuild": "recorded-by-test-harness",
  "appBuild": "release-candidate-hash",
  "previousLaunchId": "L100",
  "exitCauseClass": "UNKNOWN",
  "ownerScopeHash": "opaque-test-scope",
  "reportIdHash": "opaque-report",
  "operationId": "P-104",
  "localRevision": 8,
  "outboxPhase": "REMOTE_UNKNOWN",
  "remoteRevision": null,
  "recoveryResult": "PENDING_RECONCILIATION"
}
~~~

Trong sản phẩm thật, `operationId` cũng có thể là identifier nhạy cảm cần hash/tokenize hoặc hạn chế truy cập. Đừng làm một file JSON như vậy trong thư mục repository ngoài mục đích được giao; ở đây chỉ là **ví dụ payload telemetry an toàn**.

## 34. Kế hoạch tự động hóa: unit, integration, device và OS evidence

Một suite đầy đủ có nhiều tầng:

| Tầng | Cơ chế | Điều được chứng minh | Không được chứng minh |
| --- | --- | --- | --- |
| Unit reducer | Kotlin/JUnit, Swift/XCTest + fake events | REMOTE_UNKNOWN không thành SYNCED, owner fence | OS kill thật |
| Repository integration | Room/SQLite/SwiftData/file staging trên test env | Durable transaction, rename/recovery | Backend atomic commit |
| Network contract | Fake server drop ACK và idempotency | Cùng P-104 được reconcile | Live network radio trên mọi thiết bị |
| Android ActivityScenario | Recreate Activity | UI saved state | System process death |
| Android external ADB harness | Background kill + PID/ExitInfo | New process và cold recovery | LMK reason nếu OS không xác nhận |
| Android low-RAM/OEM device | Memory pressure + real OS | App behavior trên device/OS class | Mọi OEM users |
| XCUITest terminate/relaunch | `XCUIApplication.terminate()` | Cold-launch data restoration | Jetsam/force-quit semantics |
| iOS physical diagnostics | Jetsam/crash reports, app state | OS memory/termination evidence | Background scheduling SLA |
| Release smoke | UI reopen/login/upload | End-to-end user-visible flow | Every race |
| Security/backend | AuthZ, idempotency, dedup transactions | No cross-account/duplicate effect | Camera/visual UI layout |

### 34.1. Thiết kế CI job có precondition

~~~text
Build app/test binaries, collect SHA
     |
Choose device/API/iOS/OS and fixture namespace
     |
Prepare R-104 local-commit, P-104 in outbox
     |
Record old launch ID / PID if Android
     |
Induce targeted stop/termination
     |
Verify condition actually happened
     |
Relaunch from specified entry point
     |
Record new launch / OS exit report
     |
Assert DB, files, owner, operation ID, backend state
     |
Collect sanitized logs/video/case evidence
     |
Classify PASS / PRODUCT_FAIL / TEST_FAIL /
         INFRA_FAIL / INCONCLUSIVE
~~~

**Nếu process không chết**, đừng đánh “PASS do app không crash”. Test cần precondition để phân biệt UI normal resume với cold recovery. Nếu OS không cho phép jetsam injection trên iOS, giữ unit/integration cold-restart coverage và ghi phần jetsam physical-device validation là missing/inconclusive.

### 34.2. Android API/OEM matrix

Chạy các cases chính trên:

- Android minimum-supported OS;
- Android current-supported OS;
- Một low-RAM device;
- Một OEM có customized battery/background policies;
- Android large screen nếu app support;
- Device có camera/hardware cần thiết.

Không đếm số device làm thước đo chất lượng nếu toàn bộ đều cùng flagship và ROM.

### 34.3. iOS matrix

- iPhone trên oldest-supported iOS;
- iPhone trên current-supported iOS;
- iPad/multiple scenes nếu sản phẩm hỗ trợ;
- Một physical device có memory/resource profile phù hợp;
- Locked/unlocked protected storage cases;
- Simulator cho smoke nhanh, physical cho jetsam/biometric/camera/background fidelity.

Không giả `XCUITest.terminate` và jetsam của real device là cùng một operation.

## 35. Postmortem mẫu: vì sao R-104 “mất” sau khi app bị kill?

### 35.1. Triệu chứng giả định

Một tester báo:

> “Sau khi An bấm Lưu, tôi chuyển Home, vài phút sau vào lại app thì danh sách trống. Đôi khi R-104 xuất hiện nhưng thiếu ảnh. Khi retry, backend có hai bản sao.”

Nhóm đưa ra ba giả thuyết H1: dữ liệu chỉ ở RAM, H2: file staging chưa commit, H3: upload operation ID bị sinh lại.

### 35.2. Bằng chứng thu được

| Evidence | Giá trị giả định | Diễn giải |
| --- | --- | --- |
| Android old launch | L100, PID 3102 | Có process cũ |
| Android new launch | L101, PID 4805 | Có process mới |
| Exit reason | REASON_LOW_MEMORY trên device có hỗ trợ | Có OS LMK evidence |
| UI trước kill | “Đã lưu trên thiết bị” | User được báo save success |
| DB trước kill | R-104 revision 8 đã commit | Draft durable đúng |
| DB sau kill | R-104 revision 8 vẫn có | Không phải mất bản ghi |
| Attachments | 2/3 files còn; một ảnh chỉ có temp URI | Lỗi staging/file retention |
| Outbox trước | P-104 RUNNING | Operation identity cũ |
| Outbox sau | P-104 còn nhưng retry tạo P-105 | Lỗi mapping retry logic |
| Backend | P-104 và P-105 đều committed | Trùng logical report do new key |
| UI sau kill | “Không có báo cáo” với actor B/Y đang login | Có thể là owner filter đúng, không phải mất record |

### 35.3. Kết luận nguyên nhân nhiều lớp

- **Không mất DB record**: R-104 đã commit và vẫn còn trong owner partition A/X.
- **Màn hình trống khi B/Y login có thể đúng về bảo mật**; user expectation cần giải thích account context.
- **Ảnh thứ ba mất**: importer lưu transient URI thay vì copy vào app-private durable staging và verify file trước local success.
- **Trùng backend report**: retry sinh P-105 thay vì dùng P-104.
- **Root cause không phải LMK**: LMK là sự kiện làm lộ những lỗi durability/idempotency đã tồn tại.
- **UI lẽ ra không báo đủ ba ảnh đã lưu** khi importer chưa durable commit.

### 35.4. Kế hoạch sửa

1. Tách UI saved-status khỏi in-memory callback; yêu cầu DB/attachment import commit.
2. Copy content URI vào private staging, hash/size verify và journal theo attachment ID.
3. Có recovery pass cho missing/orphan files và migration.
4. Persist P-104 một lần trong outbox transaction; retry same ID.
5. Backend dùng idempotency key + owner/tenant/command scope đúng.
6. Khi app cold launch, load auth principal rồi load R-104 theo owner; không tự hiển thị A data trong B.
7. Thêm kill-injection tests tại các ranh giới K0–K10, nhất là K2/K6/K9.
8. Thêm crash/exit telemetry có redaction và backend reconciliation metrics.

### 35.5. Bài học về suy luận

“Bug chỉ xuất hiện sau process death” **không nhất thiết** “process death bị lỗi”. Process có quyền bị OS kết thúc. Điều cần sửa là **thiết kế state, persistence và recovery** không đáp ứng ranh giới process; đồng thời giảm memory usage nếu OS termination xảy ra bất thường với mật độ cao.

## 36. Ma trận 100 ca chẩn đoán process death — PDC001–PDC100

Danh sách **PDC001–PDC100** là **ca kiểm thử đề xuất**, không phải bằng chứng đã chạy. Mỗi ca phải có: platform/device/OS, app build hash, fixture, precondition, cơ chế termination, cách chứng minh quá trình mới, expected local/remote/UI results và artifacts. Có những ca có thể chạy ở tầng unit/integration trước khi nâng lên device test.

### 36.1. Nhận diện quá trình và exit reasons — PDC001–PDC020

| Mã | Tình huống | Expected evidence/outcome |
| --- | --- | --- |
| **PDC001** | Android rotation/config change | Activity recreate; không giả process death |
| **PDC002** | `ActivityScenario.recreate()` | ViewModel/saved-state test, không đánh dấu cold process |
| **PDC003** | Android Home rồi Back trong cùng PID | Resume same process |
| **PDC004** | Android `am kill` cached process thành công | PID/launch ID khác, data còn |
| **PDC005** | `am kill` không giết được process vì foreground component | PRECONDITION_NOT_MET, không PASS giả |
| **PDC006** | Android `am force-stop` | Ghi force-stop riêng, không kết luận LMK |
| **PDC007** | Android swipe khỏi Recents | Không tự gộp với force-stop trên mọi OEM |
| **PDC008** | Android native crash | Exit reason CRASH_NATIVE + tombstone nếu có |
| **PDC009** | Android Kotlin uncaught exception | Crash trace + process ID |
| **PDC010** | Android ANR/timeout | ANR evidence, không coi như clean LMK |
| **PDC011** | Android 11+ ApplicationExitInfo LOW_MEMORY | Ghi reason và timestamp/UID/PID khớp |
| **PDC012** | Android reason SIGNALED/SIGKILL | Không tự kết luận LMK |
| **PDC013** | Android không báo low-memory reason | isLowMemoryKillReportSupported caveat |
| **PDC014** | Android exit history ring buffer rỗng | INCONCLUSIVE, không phủ nhận kill |
| **PDC015** | Android app có multi-process | Match đúng processName, không nhầm remote với main |
| **PDC016** | iOS suspend/resume cùng launch | Không gọi là jetsam |
| **PDC017** | iOS jetsam low-memory report | Báo pressure, không bịa thread stack |
| **PDC018** | iOS symbolicated crash report | Đúng dSYM/UUID, exception, thread |
| **PDC019** | iOS user force quit | Kỳ vọng khác system termination |
| **PDC020** | iOS XCUITest `terminate()` rồi launch | Chỉ claim cold relaunch, không claim jetsam |

### 36.2. Android UI, saved state và background work — PDC021–PDC040

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **PDC021** | Text trong ViewModel chưa commit, process chết | Không báo LOCAL_SAVED |
| **PDC022** | Room draft R-104 đã commit trước kill | Đọc lại đúng revision sau restart |
| **PDC023** | SavedStateHandle chứa reportId nhỏ | Route được khôi phục khi host state có |
| **PDC024** | SavedStateHandle vắng khi task dismissed | Fallback an toàn, không mở nhầm account |
| **PDC025** | Compose remember-only description | Test chứng minh không durable |
| **PDC026** | Compose rememberSaveable phù hợp | UI small state restoration khi eligible |
| **PDC027** | Large binary saved-state attempt | Tránh/kiểm serialization và size limits |
| **PDC028** | Deep link R-104 khi new process | Login/owner check trước render |
| **PDC029** | Notification PendingIntent từ process cũ | Route lấy stable ID, không dùng singleton |
| **PDC030** | Multiple back stack entry points | Không mở phantom Activity/sai report |
| **PDC031** | WorkRequest đã enqueue, app bị reclaim | Domain outbox vẫn đủ thông tin |
| **PDC032** | Worker `Result.success()` nhưng backend chưa ACK | UI không hiện SYNCED |
| **PDC033** | Worker retry sau restart | OperationId vẫn P-104 |
| **PDC034** | Hai workers tranh claim P-104 | Atomic claim/integration chỉ một owner |
| **PDC035** | Force-stop và background work | Test theo stopped-package policy riêng |
| **PDC036** | Android app update khi P-104 đang QUEUED | Migration/WorkInfo/owner policy nhất quán |
| **PDC037** | Android permission revoked trước relaunch | Recheck, không giả quyền vẫn có |
| **PDC038** | Android device reboot chưa unlock | Credential-encrypted data chưa sẵn được xử lý |
| **PDC039** | Lỗi cold dependency init sau restart | Crash trace, không bắt đầu UI giả |
| **PDC040** | Android memory sample PSS trước kill | Không coi PSS là chính xác tại kill moment |

### 36.3. iOS scenes, background transfers và protected storage — PDC041–PDC060

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **PDC041** | SwiftUI `@State` chứa unsaved text | Không khẳng định durable sau termination |
| **PDC042** | SwiftUI SceneStorage route khi eligible | Route ID được restore, owner validated |
| **PDC043** | UIKit restoration archive có stale report ID | Fallback/error, không crash hoặc data leak |
| **PDC044** | iPad hai scenes cùng process | Không nhầm scene close với process termination |
| **PDC045** | AppStore/TestFlight crash report đã symbolicate | Phân loại đúng crash |
| **PDC046** | Jetsam event sau memory pressure | Có memory evidence trên physical device |
| **PDC047** | MetricKit termination count available | Dùng API version phù hợp, không suy 1:1 event |
| **PDC048** | URLSession background file-backed P-104 | Session identifier tái dùng sau OS relaunch |
| **PDC049** | AppDelegate background session completion | Gọi handler khi events đã hoàn tất |
| **PDC050** | App bị user force quit giữa upload | Không giả OS tự relaunch/transfer tiếp |
| **PDC051** | File protection `complete` khi locked | Báo unavailable, không mất data/ghi plaintext |
| **PDC052** | Keychain item unavailable before unlock | Re-auth/locked state theo policy |
| **PDC053** | iOS app fresh launch từ universal link | Owner/AuthZ trước open R-104 |
| **PDC054** | Background upload task event replay | Một canonical result cho P-104 |
| **PDC055** | App process mới gặp token expired | WAITING_AUTH, không dùng token B |
| **PDC056** | iCloud backed file chưa download | Importer xử lý unavailable/latency |
| **PDC057** | iOS temp file bị xoá sau termination | Recoverable error, không giả attachment |
| **PDC058** | Multiple scenes update chung outbox | Storage transaction/owner guards |
| **PDC059** | iOS memory rise do full-res images | Downsample/stream test có metric |
| **PDC060** | BGTask scheduler không dispatch trong test time | PENDING/INCONCLUSIVE, không false PASS |

### 36.4. Dữ liệu, account, file, mạng và retry — PDC061–PDC080

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **PDC061** | R-104 commit transaction trước kill | Durable revision vẫn có |
| **PDC062** | Kill trước DB commit | UI không báo đã lưu |
| **PDC063** | Kill sau copy ảnh thứ nhất | Recovery xử lý partial import |
| **PDC064** | Kill sau staging đủ, DB chưa commit | Cleanup/reconcile orphan files |
| **PDC065** | DB tham chiếu attachment nhưng file missing | Integrity error, không render ảnh giả |
| **PDC066** | File hash sau restart khác trước | Detect corruption, preserve diagnostic |
| **PDC067** | Picker URI transient không được persist/import | Graceful failure/require re-selection |
| **PDC068** | Local outbox P-104 durable trước upload | Same ID sau restart |
| **PDC069** | HTTP chưa gửi, process chết | Có thể retry same key |
| **PDC070** | Backend đã nhận nhưng chưa commit | Safe reconcile/retry theo contract |
| **PDC071** | Backend committed rồi ACK mất | REMOTE_UNKNOWN → confirmed, one effect |
| **PDC072** | Process chết sau nhận ACK, trước local SYNCED | Reconcile canonical server state |
| **PDC073** | Duplicate confirmed event sau relaunch | Idempotent, không cộng effect |
| **PDC074** | Backend 401/403 sau restart | Đúng auth/authz classification, không silent success |
| **PDC075** | Worker của A chạy khi B login | Không dùng B token cho A operation |
| **PDC076** | A logout → B login → A callback mới được delivery | Không render A report trong B session |
| **PDC077** | UI restore route của A khi B đang login | Guard owner trước render |
| **PDC078** | Network offline khi relaunch | Pending được hiển thị, draft còn |
| **PDC079** | Server query P-104 “not found” trên replica stale | Không suy rollback khi consistency chưa chắc |
| **PDC080** | Purchase/report side effect phát lại | Backend idempotency/unique effect guard |

### 36.5. Test harness, telemetry và release evidence — PDC081–PDC100

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **PDC081** | Đo launchId trước/sau Activity recreate | Không bịa process mới |
| **PDC082** | PID thay đổi nhưng OS reason unavailable | Claim process mới, cause unknown |
| **PDC083** | PID bị tái sử dụng | Dùng launchId/timestamp để phân biệt |
| **PDC084** | `onDestroy` không chạy khi kill | Recovery không phụ thuộc callback |
| **PDC085** | App logger chưa flush event cuối | DB/journal vẫn là evidence chính |
| **PDC086** | Trace IDs/operation IDs qua restart | Correlation đúng và không lộ secret |
| **PDC087** | Local/server clocks lệch vài phút | Không suy ordering sai theo timestamp |
| **PDC088** | Crash report dSYM không khớp | Không kết luận stack chưa symbolicate |
| **PDC089** | Test process kill nhưng condition không đạt | INCONCLUSIVE, không PASS |
| **PDC090** | Test code tự bị kill cùng app process | Dùng external orchestration/controller |
| **PDC091** | Test UI trên một emulator duy nhất | Không tuyên bố mọi OEM/low-RAM covered |
| **PDC092** | Memory pressure test chạy không an toàn trên shared farm | Không gây stress phá môi trường |
| **PDC093** | Debugger attach làm race biến mất | So sánh release-like logs không attach |
| **PDC094** | Crash report chỉ có nội dung người dùng thật | Redact/least privilege trước chia sẻ |
| **PDC095** | Android ApplicationExitInfo history rỗng | Not evidence of no process death |
| **PDC096** | Production exit metrics tăng nhưng app crash rate không tăng | Điều tra data recovery/jetsam không chỉ crashes |
| **PDC097** | Một lần retry test fail rồi pass | FLAKY, không xóa failure history |
| **PDC098** | Một case cross-account leak xuất hiện | RELEASE BLOCK |
| **PDC099** | Process death xảy ra nhưng R-104 báo Synced giả | RELEASE BLOCK |
| **PDC100** | Tất cả critical invariants có evidence trên required devices | PASS theo release policy |

### 36.6. Báo cáo một ca thử

~~~text
Case ID: PDCxxx
Requirement:
Platform/OS/device/OEM/ABI:
App build hash, test runner and fixture:
Start entry point:
Initial process identity (PID/launchId):
Injected stop or observed OS termination:
Exit reason/report evidence:
New process/launch identity:
Report R-104 revision and attachments before/after:
Outbox operation P-104 state before/after:
Account/tenant and session generation:
Backend canonical status and effect count:
Actual UI:
Expected UI:
Artifacts: safe log / screenshot / crash / jetsam:
Result: PASS / PRODUCT_FAILURE / TEST_FAILURE /
        ENVIRONMENT_FAILURE / INFRA_FAILURE /
        INCONCLUSIVE / FLAKY
Severity, owner, next action:
~~~

**Không ép mọi ca thành PASS/FAIL đơn giản**: khi thiếu process-death precondition, thiếu iOS jetsam report hoặc system chưa giao background task, phải nói rõ phần nào chưa được chứng minh.

## 37. Bài tập thực hành: điều tra FieldReports chỉ lỗi sau process death

### 37.1. Đề bài

FieldReports trên Android/iOS có báo cáo R-104 và 3 ảnh, thuộc An **A/X**. Khi An bấm **Lưu nháp**, UI hiển thị **Đã lưu trên thiết bị**. Một operation **P-104** được tạo để upload. Sau khi app chuyển nền và process bị kết thúc, người dùng mở lại thì đôi khi:

- Không thấy R-104 dù đã bấm Lưu;
- Có R-104 nhưng thiếu ảnh;
- Ứng dụng hiển thị **Đã đồng bộ** dù chưa có backend ACK;
- Backend ghi trùng R-104;
- Bình đăng nhập **B/Y** và nhìn thấy title/thumbnail của An;
- iPhone đang khóa đôi khi đọc file thất bại.

**Giả định bài tập:** R-104 là ID của một report test, P-104 là logical operation ID đã phải được giữ bền. R-104 chỉ được đọc/sửa bởi A/X theo policy minh họa; B/Y không có quyền. Không có server/vendor account hoặc đường dẫn file nào cần truy cập ngoài dữ liệu bài tập.

Một đoạn code sai:

~~~text
onSaveButton:
    inMemoryDraft = currentForm
    show("Đã lưu trên thiết bị")
    enqueueWork(randomUUID())

onStop:
    database.save(inMemoryDraft)

onWorkerStart:
    currentUser = globalSession.user
    upload(currentUser.token, report, randomUUID())
    show("Đã đồng bộ") on any worker success

onPickerResult(uri):
    attachments.append(uri.toString())

onNewLaunch:
    if lastOpenedReportId != null:
        showReport(lastOpenedReportId) without authorization check
~~~

**Yêu cầu:** Chẩn đoán dựa trên bằng chứng, không chỉ sửa code theo cảm giác.

### 37.2. Nhiệm vụ

1. Liệt kê ít nhất **15 lỗi/rủi ro** của code giả, phân nhóm UI, persistence, background work, security và external URI.
2. Vẽ state diagram gồm LOCAL_SAVED, QUEUED, RUNNING, REMOTE_UNKNOWN, WAITING_AUTH, REJECTED, SYNCED.
3. Giải thích vì sao save trong `onStop` hoặc `onDestroy` không đủ để cam kết durability.
4. Đề xuất schema durable cho report, attachments, outbox và account owner.
5. Thiết kế cách copy ảnh từ `content://`/security-scoped source sang private file kèm size/checksum.
6. Vẽ các điểm kill K0–K10 và expected outcome cho từng điểm.
7. Viết quy trình ADB `pidof`/Home/`am kill`/relaunch; giải thích điều kiện INCONCLUSIVE nếu PID không đổi.
8. Phân biệt `am force-stop` với OS low-memory kill; không dùng lẫn trong test report.
9. Viết hàm Kotlin đọc `ApplicationExitInfo` và phân loại reason an toàn.
10. Nêu ba nguyên nhân khiến ExitInfo có thể không đủ chứng minh LMK.
11. Tạo launchId/PID logging có redaction, ghi trước/sau commit.
12. Thiết kế test Android `SavedStateHandle` chỉ giữ report ID, load report từ DB khi process mới.
13. Thiết kế test Compose `remember` vs `rememberSaveable` và đâu là durable data.
14. Thiết kế Worker nhận P-104 đã lưu, không sinh UUID mới sau retry.
15. Tạo fake backend commit rồi drop ACK; kiểm remote reconciliation một effect.
16. Kiểm file staging bị kill giữa copy 3 ảnh, recovery không mất file hợp lệ.
17. Thiết kế iOS XCTest cold relaunch test; nêu tại sao không tương đương jetsam.
18. Lấy crash/jetsam reports iOS đúng loại; phân biệt symbolication crash với jetsam memory condition.
19. Vẽ background URLSession re-association, file-backed upload, completion handler và force-quit exception.
20. Thiết kế test protected storage không có key khi device khóa.
21. Thiết kế test owner fencing khi A logout/B login và response A được giao lại.
22. Xác định điều kiện UI được phép hiển thị SERVER_CONFIRMED.
23. Chọn ít nhất **45 ca PDC001–PDC100**, gồm cả Android/iOS/backend/security.
24. Lập bảng evidence: observed/inferred/unknown cho timeline giả định mục 31.
25. Thiết kế release gates cho false-Synced, data loss, cross-account leak và missing process evidence.
26. Nêu root cause từ các dữ kiện postmortem ở mục 35, tránh đổ lỗi OS vô căn cứ.

### 37.3. Mẫu bài nộp

~~~text
A. Problem definition
   expected and actual behavior
   stop/termination cause and confidence level

B. Process evidence
   Android old/new PID and launch ID
   Android ExitInfo or iOS crash/jetsam
   device/OS/build/entry point

C. State/data evidence
   R-104 local revision and 3 synthetic attachments
   P-104 durable outbox before/after
   server canonical commit and idempotency lookup
   owner A/X versus B/Y

D. Root-cause hypotheses
   H1 memory-only state
   H2 file staging partial or lost URI
   H3 new operation ID on retry
   H4 callback/session owner mismatch

E. Fix and tests
   durable transactions and recovery
   owner fencing
   unit/integration/device tests PDCxxx

F. Release decision
   PASS / BLOCK / INSUFFICIENT_EVIDENCE
   privacy-safe artifacts and reviewer
~~~

### 37.4. Tự đối chiếu sau khi làm

<details>
<summary>Gợi ý đánh giá — chỉ xem sau khi tự hoàn thành</summary>

**Process proof:** Android ActivityScenario.recreate không là process death. `am kill` chỉ có giá trị khi process thật sự biến mất; ghi PID và launch ID cũ/mới. `am force-stop` là case riêng; Android ExitInfo LOW_MEMORY đáng tin khi OS báo như vậy, SIGKILL không tự đồng nghĩa LMK.

**Android state:** ViewModel/remember chỉ là in-memory; SavedStateHandle/rememberSaveable là UI state trong điều kiện phù hợp, không thay Room/SQLite/file. Không đặt commit cuối cùng vào onDestroy. WorkManager job status không tự chứng minh server ACK.

**iOS:** XCUITest terminate/relaunch kiểm cold process mà không mô phỏng jetsam. Jetsam report có memory pressure, crash report có backtrace và phải symbolicate; force quit có ảnh hưởng khác đến background URLSession.

**Data và server:** Copy/verify attachments vào private staging. Lưu bền P-104 trước request, dùng stable key khi retry. Timeout sau backend commit → REMOTE_UNKNOWN rồi reconciliation; server effect count 1. UI SYNCED chỉ sau proof.

**Security:** Old A callback được giao sau account switch vẫn phải bị guard bởi owner/generation ở UI, storage, backend. B/Y không bao giờ được render R-104 nếu không có authorization.

**Kết luận:** Process death là phép thử phơi lộ lỗ hổng durability, không phải lý do hợp lệ để mất một draft đã xác nhận lưu.

</details>

## 38. Checklist chẩn đoán trước khi đóng bug và phát hành

### 38.1. Xác nhận có process death thật

- [ ] Ghi rõ trigger: system reclaim, LMK, crash, ANR, user force-stop, iOS jetsam/force quit, reboot hay unknown.
- [ ] Android có PID/processName/launch ID trước và sau, khi có điều kiện quan sát.
- [ ] Đã phân biệt Activity recreate/rotation và full process new.
- [ ] Đã phân biệt Android force-stop với cached system kill.
- [ ] Đã phân biệt iOS suspend, system termination và user force quit.
- [ ] Có Android API/OS reason hoặc iOS crash/jetsam report khi thu được.
- [ ] Không coi thiếu `onDestroy` là nguyên nhân hoặc bằng chứng đầy đủ.
- [ ] Không coi thiếu crash report là không từng có process death.
- [ ] ExitInfo/OS logs được correlate bằng timestamp và process identity.
- [ ] Không gán mọi SIGKILL thành LMK.
- [ ] Không dùng Debugger-attached behavior làm chuẩn duy nhất cho production.
- [ ] Không dùng lệnh xoá app data trong phép thử durability trừ khi test clean reset riêng.
- [ ] Nếu process không thật sự chết, test được đánh INCONCLUSIVE.
- [ ] Đã ghi entry point khi user quay lại: launcher/Recents/notification/deep link/background relaunch.

### 38.2. UI và dữ liệu bền

- [ ] UI “Đã lưu trên thiết bị” chỉ sau durable commit.
- [ ] ViewModel/remember không là nguồn sự thật bền.
- [ ] SavedStateHandle/rememberSaveable chỉ giữ UI data nhỏ theo contract.
- [ ] UIKit/SwiftUI restoration không chứa toàn bộ business DB.
- [ ] Nếu task/scene state không có, fallback không lộ dữ liệu sai owner.
- [ ] Room/SQLite/SwiftData/files có migration/version policy rõ.
- [ ] R-104 revision trước/sau restart được đọc lại.
- [ ] Attachment count, size/checksum và owner phù hợp trước/sau kill.
- [ ] Temp URI không được coi là durable file path.
- [ ] File orphan/partial writes được recovery hoặc cleanup an toàn.
- [ ] Không xoá staging assets khi outbox REMOTE_UNKNOWN cần retry.
- [ ] Protected storage unavailable không bị map thành “record không tồn tại”.
- [ ] KeyStore/Keychain không fallback sang lưu plaintext.
- [ ] Scene ID và process launch ID được tách trên iPad/multi-scene.
- [ ] Notification/deep link có auth/owner gate trước mở dữ liệu.

### 38.3. Tác vụ nền và backend

- [ ] P-104 được lưu bền trước khi gửi request.
- [ ] Retry không tạo operationId mới.
- [ ] AttemptId khác logical operationId.
- [ ] WorkManager enqueue/Result.success không mặc nhiên là server CONFIRMED.
- [ ] Background URLSession dùng file-backed upload và stable identifier khi cần.
- [ ] iOS re-association/completion handler theo OS contract.
- [ ] User force quit có test khác system termination.
- [ ] BGTaskScheduler/WorkManager không bị đặt kỳ hạn phi thực tế.
- [ ] Timeout/lost ACK dẫn đến REMOTE_UNKNOWN và reconciliation.
- [ ] Backend có idempotency/unique business effect scope phù hợp.
- [ ] Backend AuthZ kiểm principal và tenant thay vì tin body.accountId.
- [ ] 401/403 được phân loại đúng, không dùng token B cho operation A.
- [ ] Callback/response sai owner không ghi DB hoặc render UI.
- [ ] Không có duplicate side effect sau crash hoặc process reclaim.
- [ ] Retry policy có backoff/quota/battery constraints hợp lý.

### 38.4. Diagnostics, privacy và test evidence

- [ ] Structured logs có launchId, operationId, revision, owner scope hash.
- [ ] Không log token, raw ảnh, mô tả báo cáo hoặc GPS thật.
- [ ] Dùng correlation ID/UTC và biết độ lệch clock server/device.
- [ ] Có crash symbols/dSYM/NDK mapping đúng build/ABI.
- [ ] JetSam/LMK evidence được ghi theo đúng loại, không suy stack không tồn tại.
- [ ] Có Android ApplicationExitInfo API availability.
- [ ] MetricKit legacy/new API version được đối chiếu khi dùng.
- [ ] Có logs trước/ sau process mới nhưng không phụ thuộc last-gasp flush.
- [ ] Test harness có kill barrier/precondition và process identity proof.
- [ ] UI/error/accessibility assertions phù hợp Android/iOS.
- [ ] Synthetic fixtures dùng thay PII/ảnh khách hàng thật.
- [ ] Crash/heap dumps chỉ chia sẻ qua quyền hạn và retention phù hợp.
- [ ] Test case IDs PDCxxx có expected/actual và evidence.
- [ ] Flaky failure không bị che bằng rerun vô hạn.
- [ ] INCONCLUSIVE hoặc unsupported conditions không được tính PASS.
- [ ] Có low-RAM/OEM và iPhone/iPad physical coverage cho rủi ro chính.

### 38.5. Release gate

- [ ] Mất R-104 đã xác nhận local commit → **BLOCK**.
- [ ] Rò thông tin A/X trong phiên B/Y → **BLOCK**.
- [ ] P-104 tạo duplicate backend effect → **BLOCK**.
- [ ] UI báo SERVER_CONFIRMED không có canonical ACK → **BLOCK**.
- [ ] Crash cold launch trên OS/device vẫn được hỗ trợ → **BLOCK** theo severity.
- [ ] Thiếu process-death condition/device bắt buộc → **INSUFFICIENT_EVIDENCE**.
- [ ] Flaky critical test → investigate và gate theo risk; không auto PASS.
- [ ] Minor visual discrepancy → review với owner/timebox.
- [ ] Root cause ghi observed/inferred/unknown, không đổ lỗi OS không có proof.
- [ ] Regression tests được thêm ở tầng thấp nhất bắt được lỗi và targeted device layer.
- [ ] Reproduction/report không lộ dữ liệu nhạy cảm.
- [ ] Không coi **đã viết bài Markdown** là đã chạy tests hoặc QA học thuật STEP 6.

## 39. Tài liệu tham khảo chính thức

Ưu tiên tài liệu Android và Apple, cùng các chuẩn nền tảng. API, SDK versions và tình trạng deprecated có thể thay đổi; luôn đối chiếu tài liệu theo OS/SDK của dự án trước khi sử dụng trong code. Các đoạn code trong bài **chưa được biên dịch/chạy trong bước viết tài liệu**.

### 39.1. Android process, lifecycle và exit diagnostics

1. [Android — Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle).
2. [Android — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
3. [Android — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
4. [Android — ApplicationExitInfo](https://developer.android.com/reference/android/app/ApplicationExitInfo).
5. [Android — ActivityManager](https://developer.android.com/reference/android/app/ActivityManager).
6. [Android — Low-memory process kills and Java memory](https://developer.android.com/topic/performance/memory/guide/java-memory).
7. [Android — Memory usage overview](https://developer.android.com/topic/performance/memory-overview).
8. [Android — Manage memory](https://developer.android.com/topic/performance/memory).
9. [Android — Debug memory usage](https://developer.android.com/studio/profile/memory-profiler).
10. [Android — Android Debug Bridge](https://developer.android.com/tools/adb).
11. [Android — Logcat command-line tool](https://developer.android.com/tools/logcat).
12. [Android — View logs with Logcat](https://developer.android.com/studio/debug/logcat).
13. [Android — ANRs](https://developer.android.com/topic/performance/vitals/anr).
14. [Android — Native crashes](https://source.android.com/docs/core/tests/debug/native-crash).
15. [Android — StrictMode](https://developer.android.com/reference/android/os/StrictMode).
16. [Android — SavedStateHandle](https://developer.android.com/reference/androidx/lifecycle/SavedStateHandle).
17. [Android — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel).
18. [Android — Compose save UI state](https://developer.android.com/develop/ui/compose/state-saving).
19. [Android — Room persistent data](https://developer.android.com/training/data-storage/room).
20. [Android — Data and file storage](https://developer.android.com/training/data-storage).

### 39.2. Android background, permission, networking và testing

21. [Android — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
22. [Android — WorkManager persistent task testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent).
23. [Android — Unique work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
24. [Android — Background work overview](https://developer.android.com/develop/background-work/background-tasks).
25. [Android — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent).
26. [Android — Activity Result APIs](https://developer.android.com/training/basics/intents/result).
27. [Android — Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker).
28. [Android — Request runtime permissions](https://developer.android.com/training/permissions/requesting).
29. [Android — Device protected storage](https://developer.android.com/training/articles/direct-boot).
30. [Android — Testing overview](https://developer.android.com/training/testing).
31. [Android — ActivityScenario](https://developer.android.com/reference/androidx/test/core/app/ActivityScenario).
32. [Android — UI Automator](https://developer.android.com/training/testing/other-components/ui-automator).
33. [Android — Espresso](https://developer.android.com/training/testing/espresso).
34. [Android — Compose testing](https://developer.android.com/develop/ui/compose/testing).
35. [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html).
36. [Kotlin — Coroutine contexts](https://kotlinlang.org/docs/coroutine-context-and-dispatchers.html).

### 39.3. iOS termination, background uploads và restoration

37. [Apple — Diagnosing issues with crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs).
38. [Apple — Analyzing a crash report](https://developer.apple.com/documentation/xcode/analyzing-a-crash-report).
39. [Apple — Identifying high-memory use with jetsam event reports](https://developer.apple.com/documentation/xcode/identifying-high-memory-use-with-jetsam-event-reports).
40. [Apple — Acquiring crash reports and diagnostic logs](https://developer.apple.com/documentation/xcode/acquiring-crash-reports-and-diagnostic-logs).
41. [Apple — MetricKit](https://developer.apple.com/documentation/metrickit).
42. [Apple — BackgroundTerminationMetric](https://developer.apple.com/documentation/metrickit/backgroundterminationmetric).
43. [Apple — ForegroundTerminationMetric](https://developer.apple.com/documentation/metrickit/foregroundterminationmetric).
44. [Apple — MXAppExitMetric (deprecated)](https://developer.apple.com/documentation/metrickit/mxappexitmetric).
45. [Apple — Preserving your app's UI across launches](https://developer.apple.com/documentation/uikit/preserving-your-app-s-ui-across-launches).
46. [Apple — Restoring your app's state with SwiftUI](https://developer.apple.com/documentation/swiftui/restoring-your-app-s-state-with-swiftui).
47. [Apple — SceneStorage](https://developer.apple.com/documentation/swiftui/scenestorage).
48. [Apple — URLSessionConfiguration.background(withIdentifier:)](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)).
49. [Apple — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
50. [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
51. [Apple — File protection](https://developer.apple.com/documentation/foundation/fileprotectiontype).
52. [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain_services).
53. [Apple — Logging](https://developer.apple.com/documentation/os/logging).
54. [Apple — XCTest](https://developer.apple.com/documentation/xctest).
55. [Apple — XCUIApplication](https://developer.apple.com/documentation/xcuittest/xcuiapplication).
56. [Apple — Device Hub](https://developer.apple.com/documentation/xcode/managing-your-simulated-and-physical-devices-in-device-hub).

### 39.4. Bảo mật, mạng và độ tin cậy dữ liệu

57. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
58. [OWASP MASVS — Authentication](https://mas.owasp.org/MASVS/04-MASVS-AUTH/).
59. [OWASP MASVS — Network](https://mas.owasp.org/MASVS/05-MASVS-NETWORK/).
60. [OWASP MASTG — Mobile Security Testing Guide](https://mas.owasp.org/MASTG/).
61. [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
62. [SQLite — Atomic commit and database integrity](https://www.sqlite.org/atomiccommit.html).
63. [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html).
64. [JUnit 4](https://junit.org/junit4/).

## 40. Mười hai bất biến cần ghi nhớ

**I01 — Classify correctly.** Activity recreation, suspended app, system process reclaim, crash, ANR, Android force-stop và iOS user force quit có cơ chế khác nhau; không dùng một nhãn “app chết” cho tất cả.

**I02 — Prove process new.** Chỉ tuyên bố đã thử process death khi có PID/launch identity và bằng chứng tương ứng; thiếu điều kiện thì test không PASS.

**I03 — Never rely on last callback.** `onDestroy`, `finally`, `deinit`, `scenePhase` không có guarantee sẽ chạy trước kill bất ngờ; phải có durable commit từ trước.

**I04 — UI state is not business data.** `SavedStateHandle`, `rememberSaveable`, `@SceneStorage` hỗ trợ UI continuity trong điều kiện phù hợp; dữ liệu người dùng cần Room/SQLite/files/secure repository.

**I05 — Durable means verifiable.** R-104 “đã lưu” phải có transaction/file commit và có thể đọc lại sau process mới; files và DB không có atomic transaction tự nhiên qua hai hệ thống.

**I06 — Stable operation across retries.** P-104 không đổi qua timeout/relaunch; attempt ID có thể đổi nhưng logical command không.

**I07 — Remote unknown is not rollback.** Backend có thể đã commit khi ACK bị mất; phải reconcile canonical result trước khi báo SYNCED.

**I08 — Account isolation.** Dữ liệu A/X không được render/ghi vào B/Y, kể cả callback từ tác vụ OS hoặc request trước được giao lại sau relaunch.

**I09 — System evidence has limits.** ApplicationExitInfo ring buffer, Android SIGKILL, iOS jetsam và MetricKit đều có độ bao phủ/availability khác nhau; không suy đoán quá bằng chứng.

**I10 — Protected data is not missing data.** Không đọc được key/file khi thiết bị khóa khác với bản ghi đã bị xóa; không bypass bảo mật bằng plaintext fallback.

**I11 — Test by fault boundaries.** Inject lỗi tại trước/sau commit, trước/sau HTTP send/ACK, trước/sau account switch; test app-new-process và backend outcomes có thể tái hiện.

**I12 — A reliable fix has layered proof.** Unit tests, storage/network integration, OS/device diagnostics và security/release gates đều cần; một lần UI mở lại mà không crash không bảo đảm hồi phục đúng.

**Kết luận:** Lỗi chỉ xuất hiện sau khi process bị kết thúc thường là dấu hiệu một **giả định sai về vòng đời**: app tưởng bộ nhớ vẫn còn, tưởng `onDestroy` sẽ ghi dữ liệu, tưởng URI tạm là file bền, hoặc tưởng server chưa commit vì client không nhận ACK. Cách chẩn đoán đúng bắt đầu bằng việc **chứng minh process đã đổi**, thu thập exit/crash/jetsam evidence và đối chiếu **trạng thái bền trước–sau** trên app, storage, scheduler và backend.

Với FieldReports, báo cáo R-104 đã lưu bền phải còn sau cold launch; ba ảnh phải được import an toàn; operation P-104 phải được retry/reconcile bằng cùng logical ID; UI chỉ hiển thị “Đã đồng bộ” khi có proof; và Bình B/Y không được xem dữ liệu An A/X. Khi từng mệnh đề có ca kiểm thử và bằng chứng tương ứng, process death trở thành một tình huống được thiết kế xử lý — không còn là lỗi bí ẩn chỉ thấy trên thiết bị người dùng.
