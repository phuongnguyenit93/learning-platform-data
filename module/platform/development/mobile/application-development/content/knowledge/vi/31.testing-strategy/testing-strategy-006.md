# Kiểm thử vòng đời, process death và gián đoạn tác vụ

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **tạo lại Activity/Scene**, **đưa ứng dụng về nền**, **suspend**, **hệ điều hành kết thúc process**, **người dùng force-stop/force-quit**, **crash** và **khởi động mới**.
2. Thiết kế ma trận kiểm thử vòng đời phù hợp Android và iOS, không giả một thao tác giả lập có thể chứng minh tất cả kiểu process death.
3. Phân loại trạng thái nào chỉ cần ViewModel/rememberSaveable/SavedStateHandle hoặc @SceneStorage, và trạng thái nào **bắt buộc phải ghi bền** vào database/file.
4. Xác định **điểm tuyến tính hóa/commit** của thao tác lưu nháp và đồng bộ; không nhầm callback, job scheduled hoặc HTTP request đã gửi với server ACK.
5. Kiểm thử Android Activity recreate, back stack/task, process recreation, WorkManager stop/retry, network timeout, permission revoke và file URI lifetime.
6. Kiểm thử iOS scenePhase, UIKit scene sessions, background/suspension, BGTaskScheduler expiration, background URLSession và hành vi khác nhau giữa system termination và user force quit.
7. Viết các test unit/integration với đồng hồ giả, fake repository, network fault injector, Task/Worker lifecycle và operation IDs cố định.
8. Kiểm tra **idempotency**, cancellation, resource cleanup và race condition khi tác vụ bị khởi động lại, webhook đến muộn hoặc response thất lạc.
9. Bảo vệ dữ liệu theo account/tenant khi An logout, Bình login và callback cũ vẫn tồn tại.
10. Định nghĩa test oracle quan sát được qua durable local state, backend canonical state, UI và telemetry thay vì dựa vào log onDestroy/deinit.
11. Tổ chức test trên emulator/simulator, thiết bị thật và CI với điều kiện rõ, giảm flaky test do lịch OS không xác định.
12. Áp dụng tình huống FieldReports, thực hành từng bước, ma trận ca kiểm thử, checklist phát hành và tài liệu tham khảo.

**Ngữ cảnh mô-đun:** Bài thuộc **Chiến lược kiểm thử** của **MOBILE_APPLICATION_DEVELOPMENT**. Mục tiêu chung là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, hiểu vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền, cũng như phân tích lựa chọn đa nền tảng. SPECIAL_NOTE rỗng, không có yêu cầu học thuật bổ sung.

**Tình huống xuyên suốt — FieldReports:** An đăng nhập tài khoản **A**, tenant **X**, đang soạn báo cáo hiện trường **R-104** có mô tả, tọa độ và ba ảnh. Khi mạng yếu, An bấm **Lưu bản nháp** rồi **Đồng bộ**. Một file ảnh đang được nén, một yêu cầu upload có thể đang gửi; người dùng chuyển app, khóa màn hình, đổi hướng thiết bị hoặc hệ điều hành giải phóng process. Sau đó Bình đăng nhập **B/Y** cùng thiết bị. Backend dùng operation ID **P-104** khi đồng bộ. Những mã và dữ liệu là giả định minh họa, không phải dữ liệu sản xuất.

**Thông điệp chính:** Kiểm thử vòng đời không chỉ là kiểm tra giao diện vẫn đẹp sau xoay màn hình. Nó phải chứng minh **không mất nội dung đã cam kết, không nhân đôi hiệu ứng nghiệp vụ, không ghi nhầm chủ sở hữu và không báo thành công khi chưa có bằng chứng**.

## 1. Tách bảy loại gián đoạn trước khi thiết kế test

| Tình huống | Android | iOS | Không nên đồng nhất với |
| --- | --- | --- | --- |
| Recreate UI | Activity bị recreate do cấu hình; Compose subtree dựng lại | SwiftUI View được dựng lại; Scene có thể thay đổi | Process death |
| Rời foreground | Activity stopped, app background | scenePhase inactive/background, app có thể suspend | Force-stop |
| UI bị đóng có chủ đích | Back, finish(), task navigation | Đóng màn hình/scene | System reclaim |
| OS kill/reclaim | Process bị LMK/cơ chế hệ thống kết thúc khi được phép | App suspended bị hệ thống kết thúc | Crash do code |
| User force-stop/force-quit | Force-stop trong Settings/ADB theo hành vi package stopped | Vuốt đóng app từ app switcher | OS termination bình thường |
| Crash | Uncaught exception/native crash | Fatal error/uncaught exception/crash | Thiếu quyền background |
| Job bị gián đoạn | WorkManager Worker stopped, constraints thay đổi | BGTask expiration, URLSession transfer interruption | Business transaction thất bại chắc chắn |

**Quan trọng:** Các hành vi khởi chạy lại, scheduling, callbacks và saved state khác nhau theo phiên bản hệ điều hành, target API, thiết bị và cách user đóng ứng dụng. Một ca test phải nêu rõ **cơ chế kích hoạt thực sự**, không chỉ ghi “kill app”.

### 1.1. Android: process death không phát onDestroy đáng tin cậy

Khi Android thu hồi process lúc app không foreground, bạn **không được dựa vào Activity.onDestroy()** để save dữ liệu quan trọng. Một process có thể bị kết thúc mà không có callback dọn dẹp chạy được. Activity lifecycle callbacks hữu ích cho resource management, không thay database transaction.

### 1.2. iOS: background không đồng nghĩa có thời gian tùy ý

Khi app vào background, iOS có thể suspend rồi chấm dứt mà không gọi deinit hoặc một callback “sắp chết”. scenePhase.background là cơ hội xử lý nhẹ/cleanup, **không phải lời hứa đủ thời gian upload hàng GB**.

### 1.3. Người dùng đóng chủ động và hệ điều hành kết thúc có chính sách khác

Trên iOS, Apple mô tả background URLSession có thể tiếp tục qua system termination và re-associate khi app được mở lại; **user force quit** có thể hủy background transfers và không tự relaunch app. Android force-stop cũng không là bản sao chính xác của LMK; cần test riêng từng loại.

## 2. Phân tầng trạng thái: UI tạm, tiến trình và dữ liệu bền vững

| Dữ liệu | Ví dụ FieldReports | Nơi giữ chính | Cần tồn tại sau process death? |
| --- | --- | --- | --- |
| UI ephemeral | Animation progress, focus hiện tại | View/ViewModel/State | Không bắt buộc |
| Nhỏ và có thể khôi phục | Tab đang chọn, route ID, vị trí cuộn | Android SavedStateHandle/rememberSaveable, iOS SceneStorage tùy trường hợp | Có thể, theo hợp đồng system state restoration |
| Business draft | Nội dung R-104 sau khi user sửa/lưu | SQLite/Room/Core Data/SwiftData/file có transaction | Có |
| Attachment | Ảnh gốc/private staged file | App-private durable file + DB reference | Có |
| Operation intent | Upload P-104, owner A/X, retry count | Durable outbox | Có |
| Server state | Đã nhận báo cáo, idempotency key, version | Backend canonical store | Có |
| Access/session | Token, account, tenant, generation | Keystore/Keychain + protected session store | Theo chính sách, không lộ |
| Cached preview | Thumbnail, network response cache | Cache riêng có thể tái tạo | Có thể bị xóa |
| Background registration | WorkManager enqueue/BGTask request | OS scheduler + app durable operation | OS có thể trì hoãn; không coi scheduled là committed |

**Ranh giới:** SavedInstanceState, SavedStateHandle và SceneStorage dùng cho **khôi phục trải nghiệm**, không cho phép đảm bảo an toàn giao dịch nghiệp vụ hay lưu file nhiều MB. Những thành phần này có giới hạn về kích thước, thời điểm snapshot và điều kiện phục hồi; không thay thế durable repository.

### 2.1. Ba câu hỏi để xác định nơi lưu

1. Nếu ứng dụng tắt ngay bây giờ, **người dùng có cho rằng dữ liệu đã được lưu chưa?**
2. Nếu hệ điều hành hủy process sau khi app vào nền, dữ liệu có thể tái tạo chỉ bằng API và source URI còn quyền không?
3. Nếu một worker chạy lại hai lần, kết quả cuối có đúng một bản ghi/hiệu ứng không?

Nếu câu (1) là có, trạng thái phải nằm trong bền vững local/server trước khi UI hiển thị thành công. Nếu (2) không chắc, phải copy dữ liệu có quyền vào private storage. Nếu (3) chưa chắc, phải bổ sung identity/transaction/idempotency.

## 3. Kiến trúc dùng làm đối tượng kiểm thử

~~~mermaid
flowchart TD
    USER["User edits R-104"] --> VIEW["Android/iOS screen state"]
    VIEW --> CMD["SaveDraft command, owner A/X"]
    CMD --> DB["Durable local DB transaction"]
    CMD --> FILE["Private staged attachments"]
    FILE --> DB
    DB --> OUT["Durable outbox P-104"]
    OUT --> SCHED["WorkManager / BGTask or URLSession / foreground sync"]
    SCHED --> API["Backend API with idempotency key"]
    API --> SERVER["Canonical server state"]
    SERVER --> ACK["Ack or reconciliation query"]
    ACK --> DB
    DB --> VIEW
    AUTH["Authenticated session + generation"] --> CMD
    AUTH --> SCHED
    AUTH --> API
~~~

**Oracle kiểm thử** nên xem cả bốn tầng:

- **Local DB:** Draft R-104 tồn tại, owner A/X, version đúng, outbox P-104 không biến mất.
- **Local files:** Ba ảnh có nội dung hợp lệ, reference và checksum/byte count đúng.
- **Backend:** Tối đa một hiệu ứng nghiệp vụ cho operation P-104, đúng account/report, response/reconciliation có thể truy hồi.
- **UI:** Hiển thị Đã lưu trên thiết bị, Chờ đồng bộ, Đã đồng bộ hoặc Cần đăng nhập đúng bằng chứng, không giả thành công.

## 4. Định nghĩa trạng thái thao tác và điểm commit

Đặt state machine cho P-104:

~~~mermaid
stateDiagram-v2
    [*] --> EDITING
    EDITING --> LOCAL_COMMITTING: User taps Save
    LOCAL_COMMITTING --> LOCAL_SAVED: DB + staged files recorded
    LOCAL_COMMITTING --> LOCAL_ERROR: Disk/DB failure
    LOCAL_SAVED --> QUEUED: User requests sync
    QUEUED --> RUNNING: Worker or foreground coordinator
    RUNNING --> SERVER_CONFIRMED: Canonical acknowledgement
    RUNNING --> REMOTE_UNKNOWN: Timeout after possible commit
    RUNNING --> RETRYABLE: Offline/5xx/temporary failure
    RUNNING --> WAITING_AUTH: Session expired
    RUNNING --> REJECTED: Definite business rejection
    REMOTE_UNKNOWN --> SERVER_CONFIRMED: Reconciled
    REMOTE_UNKNOWN --> RETRYABLE: Confirmed no commit, safe retry
    RETRYABLE --> RUNNING: Eligible retry
    WAITING_AUTH --> RUNNING: Same owner reauthenticated
    SERVER_CONFIRMED --> [*]
~~~

**Điểm commit địa phương:** Local DB transaction xác nhận draft và outbox kèm references đến staged files bền vững. Nếu ghi file rồi DB thất bại, có orphan cleanup/recovery. Nếu DB ghi reference trước khi file hoàn tất, có thể tạo broken attachment. Dùng temp file + validate + rename/manifest + DB commit và cơ chế tự phục hồi.

**Điểm commit server:** Backend báo canonical ACK hoặc query trả trạng thái giao dịch đã commit. HTTP request gửi xong, bytes đã đi hết, socket close hay background job báo finished **không đủ** để tự đánh dấu SERVER_CONFIRMED.

### 4.1. Quy tắc trạng thái không được vi phạm

- LOCAL_SAVED phải truy xuất lại được sau restart theo phạm vi đã hứa.
- Không xóa attachment đang cần để retry chỉ vì preview đã được tạo.
- SERVER_CONFIRMED chỉ khi backend có trạng thái canonical của P-104.
- RETRYABLE/REMOTE_UNKNOWN không được tạo operation ID khác rồi nhân đôi business effect.
- REJECTED phải giữ thông tin để user sửa/khôi phục, không bị tự lặp vô hạn.
- WAITING_AUTH không được dùng token account B để gửi dữ liệu A.
- Sau user cancel, callback trễ phải bị guard trước DB commit hoặc có chính sách rõ cho operation đã commit.

## 5. Lập ma trận test theo trục, không kiểm thử một happy path

Một ma trận hữu ích bao gồm:

| Trục | Giá trị thử |
| --- | --- |
| Platform | Android API theo nhóm OS mục tiêu; iOS các phiên bản triển khai |
| Lifecycle | foreground, inactive/paused, background, stopped/suspended, killed, resumed/relaunched |
| Trigger | rotation, multiwindow, Home, notification, link, process kill, crash, user force stop |
| Work phase | trước local commit, đang copy file, sau commit trước enqueue, đang upload, sau server commit trước response |
| Network | online, offline, timeout, DNS fail, connection reset, response lost, 429/5xx, definitive 4xx |
| Storage | đủ dung lượng, disk full, protected data locked, corrupted file, stale URI |
| Identity | A/X active, A logout, B/Y login, A token expired, A reauth |
| OS scheduler | permitted, delayed, constrained, stopped, expired, not submitted |
| User action | cancel, retry, double tap, back navigation, reselect, reopen |
| Evidence | local row count, file digest, API operation count, UI status, no cross-owner access |

**Không bắt buộc tạo tổ hợp Cartesian của toàn bộ các trục.** Dùng risk-based pairwise và các ca nguy hiểm có chọn lọc: process death sau local commit, HTTP outcome unknown, đổi account trước callback, và force quit khi có background transfer.

### 5.1. Phân biệt unit, integration và device test

- **Unit:** State reducer, idempotency key, owner fence, cancellation policy, timeouts với fake clock.
- **Repository integration:** SQLite/Room/Core Data/SwiftData transaction, filesystem temp/rename, recovery.
- **Platform integration:** Activity recreation, SavedStateHandle, WorkManager, scenePhase, background URLSession delegate.
- **End-to-end:** Thiết bị thật, app relaunch, giả lập mạng, backend test account và xác minh canonical state.
- **Chaos:** Kill process tại các điểm tiêm lỗi được cấu hình, worker bị stop/relaunch, server commit rồi drop response.

## 6. Khái niệm test oracle: thế nào là PASS?

Một test chỉ ghi “màn hình không crash” là chưa đủ. Xây oracle độc lập:

~~~text
Given:
  account = A
  tenant = X
  reportId = R-104
  operationId = P-104
  draftRevision = 7
  attachments = [img-1, img-2, img-3]

When:
  local save committed
  system kills app while upload is in flight
  user returns and retries

Then:
  local report revision == 7
  exactly three valid durable file references
  no duplicate outbox logical P-104
  backend has zero or one canonical effect for P-104
  after reconciliation: status == SERVER_CONFIRMED or actionable failure
  no report A visible or writable under B/Y
~~~

**Phân biệt:** Backend có thể có 2 HTTP requests vì retry, nhưng chỉ **1 hiệu ứng nghiệp vụ**. Đừng viết assertion requestCount == 1 cho một hệ thống at-least-once khi mục tiêu đúng là effectCount == 1.

### 6.1. Kiểm thử bằng log có cấu trúc, không bằng số lần callback

Một process mới sẽ tạo logger/session ID mới. Ghi event telemetry có operationId opaque, reportId masked, account scope hashed, state revision, lifecycle phase và reason code. Tránh log access token, raw image, GPS chính xác, thông tin khách hàng.

## 7. Android: vòng đời Activity và những hiểu lầm quan trọng

Một Activity thường đi qua onCreate → onStart → onResume, rồi onPause → onStop khi rời màn hình; onDestroy có thể xuất hiện khi finish/recreate nhưng **không phải callback được bảo đảm khi process bị hệ thống giết**.

| Thao tác | Tín hiệu mong đợi | Test quan trọng |
| --- | --- | --- |
| Xoay màn hình khi hệ thống recreate Activity | onDestroy/onCreate của Activity cũ/mới trong điều kiện phù hợp | UI state không mất, không thêm operation |
| Bấm Home | onPause/onStop theo lifecycle | Draft được commit theo hợp đồng, không tiếp tục camera vô hạn |
| Mở app khác qua Intent | Activity bị pause/stop tùy đa cửa sổ | Return with proper route/URI grant |
| Quay lại từ recent apps | Activity cũ hoặc process/activity mới | Repository reload, state không stale |
| Android low-memory kill khi background | Process có thể biến mất không onDestroy | Durable state + process-new restore |
| Back/finish Activity | Intentional destruction | Không tự khôi phục màn hình đã đóng như OS restore |
| “Don't keep activities” | Activity bị destroy sau khi user rời | **Không chứng minh process death** |
| Developer options Background process limit | Giới hạn runtime/background | Không thay hoàn toàn LMK test |
| Force-stop | Stopped package/scheduled behavior khác | Test riêng, không khẳng định job tự chạy ngay |
| App crash | Process error/possible relaunch | Crash recovery và tránh loop |

### 7.1. Vì sao ViewModel không đủ?

ViewModel có thể sống qua Activity recreation do configuration change, nhưng **không sống qua process death**. Một MutableStateFlow/LiveData trong ViewModel không tự ghi bền; khi process bị giết, mọi singleton/coroutine/in-memory queue đều mất.

### 7.2. Compose rememberSaveable không phải database

rememberSaveable dùng saved instance state cho dữ liệu UI nhỏ, có thể phục hồi trong các điều kiện system-managed. Tránh lưu danh sách ảnh binary/large JSON/bearer token trong Bundle. Với các dữ liệu nghiệp vụ, lưu report ID và draft revision, nạp draft từ repository.

## 8. Kotlin: SavedStateHandle giữ khóa UI, repository giữ dữ liệu

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch

data class ReportUiState(
    val reportId: String? = null,
    val selectedTab: String = "details",
    val savedRevision: Long? = null,
    val isLoading: Boolean = false
)

interface ReportDraftRepository {
    suspend fun loadReport(
        reportId: String,
        expectedOwner: String
    ): StoredDraft?
}

data class StoredDraft(
    val reportId: String,
    val ownerAccountId: String,
    val revision: Long,
    val body: String
)

class ReportViewModel(
    private val savedStateHandle: SavedStateHandle,
    private val repository: ReportDraftRepository,
    private val ownerProvider: () -> String?
) : ViewModel() {

    private val _ui = MutableStateFlow(ReportUiState())
    val ui: StateFlow<ReportUiState> = _ui

    fun openReport(id: String) {
        savedStateHandle["activeReportId"] = id
        viewModelScope.launch {
            val owner = ownerProvider() ?: return@launch
            val stored = repository.loadReport(
                reportId = id,
                expectedOwner = owner
            )
            // Guard out-of-order responses in real implementation.
            if (stored?.ownerAccountId != owner) return@launch
            _ui.value = ReportUiState(
                reportId = id,
                savedRevision = stored.revision
            )
        }
    }

    fun restoreAfterCreation() {
        val id = savedStateHandle
            .get<String>("activeReportId") ?: return
        openReport(id)
    }
}
~~~

**Đây là mẫu kiểm thử hợp đồng**, không phải ViewModel sản xuất hoàn chỉnh. openReport chưa có request generation/cancellation guard đầy đủ, không nên dùng nguyên văn cho multi-account. Trong production: saved state được khởi tạo qua ViewModelProvider/SavedStateRegistry đúng cách; không tạo SavedStateHandle rời bằng constructor trong app. UI tải lại từ repository và backend authorization.

### 8.1. Test cần so hai loại phục hồi

- Với ActivityScenario.recreate: ViewModel và trạng thái hoạt động có thể được giữ theo behavior, UI tab/report ID đúng.
- Với **process death thực**: tạo process mới, ViewModel instance mới, SavedStateHandle có thể giúp phục hồi ID nếu saved state được lưu; report body phải đến từ DB.
- Với Back/finish do user: không mong OS phục hồi màn hình đã đóng.
- Với đổi account A → B: không được dùng activeReportId còn sót để đọc nội dung A khi B là current owner.

## 9. Android: kịch bản process death cần được định nghĩa chính xác

Một số cách thử có độ trung thực khác nhau:

| Phương pháp | Nó thực sự kiểm tra | Không chứng minh |
| --- | --- | --- |
| ActivityScenario.recreate() | Recreate Activity/configuration-like flow | Process mới |
| Developer option “Don't keep activities” | Activity destruction khi rời app | OS memory reclaim process |
| Chuyển Home và dùng adb shell am kill với package | Có thể yêu cầu kill process nền; cần xác nhận PID đã đổi | User force-stop; tái hiện đúng mọi LMK timing |
| adb shell am force-stop package | Hành vi force-stop/stopped state | System kill thông thường |
| Android Studio terminate/crash | Dừng/debug process/cố tình crash | Saved state behavior chính xác của LMK |
| Áp lực bộ nhớ thiết bị/emulator | Đường gần tình huống reclaim | Tính quyết định của kill timing |
| System-triggered app process recreation instrumentation | Khôi phục và restart trong môi trường test | Mọi OEM policies |

### 9.1. Quy trình kiểm thử adb có kiểm chứng

Ví dụ **lệnh tham khảo do người kiểm thử chạy trên môi trường đã chuẩn bị**, không được thực thi trong bước viết tài liệu:

~~~text
# Thiết bị/emulator debug, package minh họa
adb shell pidof com.example.fieldreports
# Đưa ứng dụng về nền bằng UI/Home trên thiết bị.
adb shell am kill com.example.fieldreports
adb shell pidof com.example.fieldreports
# Mở app lại qua launcher hoặc deep link và so dữ liệu.
~~~

Nếu PID không đổi, **test chưa chứng minh process death**. Một số lệnh/điều kiện OS không bảo đảm kill process ngay khi app còn foreground/được service giữ. Ghi lại original PID, restarted PID và test conditions. **Không thay am kill bằng am force-stop rồi kết luận hành vi giống nhau**; force-stop có tác động khác lên lịch/tin nhắn của ứng dụng.

### 9.2. Mục tiêu khi launch lại

- R-104 đang lưu dở có trạng thái đúng: nếu chưa commit thì không báo đã lưu; nếu đã commit thì không mất.
- Các ảnh staged files không mất hoặc được phát hiện cần nhập lại.
- Outbox P-104 sống qua restart.
- UI nạp từ DB, không phục dựng từ singleton.
- Không mở hai upload song song vì cả onCreate và onResume gọi sync.
- Nếu người dùng đã logout, app không sử dụng credential cũ.

## 10. Android: lưu trạng thái đúng thời điểm, không chờ onStop/onDestroy

**Sai:**

~~~kotlin
override fun onDestroy() {
    super.onDestroy()
    saveCurrentReportToDatabase()
}
~~~

Trong system process death callback có thể không xảy ra; dữ liệu trên UI có thể bị mất.

**Tốt hơn:** Lưu thay đổi theo user action/autosave có debounce và transaction, đặc biệt ở nút **Lưu**. Có thể dùng onStop/onPause để flush nhẹ nhưng **không làm điểm cam kết duy nhất**. Hãy xác định UX cho dữ liệu chưa commit: “Đang lưu” và chỉ hiển thị “Đã lưu” sau DB đã xác nhận.

### 10.1. Thí nghiệm kiểm tra autosave

T1 user sửa mô tả, T2 debounce chưa chạy, T3 process chết. Nếu sản phẩm hứa autosave từng ký tự, test này FAIL trừ khi có chiến lược ghi phù hợp. Nếu UX nói “Chưa lưu”, mất chữ chưa commit có thể nằm ngoài cam kết; phải nói rõ yêu cầu thay vì tự đặt kỳ vọng.

## 11. Android: WorkManager giúp lưu lịch nhưng không làm business exactly-once

WorkManager lưu work request bền vững theo contract và phối hợp JobScheduler/OS. Running Worker có thể bị stop vì constraints, timeout, quota hoặc process termination; request có thể được thử lại khi OS cho phép. **Không xem doWork là exactly-once**.

### 11.1. Kotlin: worker đọc operation bền vững

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.ListenableWorker.Result

interface UploadRepository {
    suspend fun reconcileOrUpload(
        operationId: String,
        expectedAccountId: String
    ): UploadOutcome
}

sealed interface UploadOutcome {
    data object Confirmed : UploadOutcome
    data object Retryable : UploadOutcome
    data object WaitingForAuth : UploadOutcome
    data object Rejected : UploadOutcome
}

class ReportUploadWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {

    // Application WorkerFactory/DI supplies repository in production.
    private val repository: UploadRepository
        get() = error("Provide repository via WorkerFactory")

    override suspend fun doWork(): Result {
        val op = inputData.getString("operationId")
            ?: return Result.failure()
        val owner = inputData.getString("accountId")
            ?: return Result.failure()

        return when (
            repository.reconcileOrUpload(
                operationId = op,
                expectedAccountId = owner
            )
        ) {
            UploadOutcome.Confirmed -> Result.success()
            UploadOutcome.Retryable -> Result.retry()
            UploadOutcome.WaitingForAuth -> Result.failure()
            UploadOutcome.Rejected -> Result.failure()
        }
    }
}
~~~

**Lưu ý:** Skeleton chủ ý không chạy nếu chưa có DI và repository thật. Kết quả failure đối với WaitingForAuth chỉ phù hợp khi repository đã lưu trạng thái WAITING_AUTH và có **cơ chế enqueue lại sau khi user A đăng nhập**; không được xóa outbox nghiệp vụ chỉ vì worker dừng. Worker input chỉ mang operation ID và captured owner, **không mang access token**. Repository lấy credential hợp lệ theo owner vào thời điểm thực thi và kiểm tra quyền server.

### 11.2. UniqueWork và business idempotency

~~~kotlin
import android.content.Context
import androidx.work.Data
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun enqueueReportSync(
    context: Context,
    operationId: String,
    ownerAccountId: String
) {
    val request = OneTimeWorkRequestBuilder<ReportUploadWorker>()
        .setInputData(
            Data.Builder()
                .putString("operationId", operationId)
                .putString("accountId", ownerAccountId)
                .build()
        )
        .build()

    WorkManager.getInstance(context)
        .enqueueUniqueWork(
            "sync-$ownerAccountId-$operationId",
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

UniqueWork có thể ngăn enqueue trùng tại thời điểm một work còn được WorkManager quản lý, **không thay** idempotency key của backend khi có process restart, người dùng tự retry hoặc một operation khác được tạo. Nếu Work đã terminal, app cần state machine có chủ đích để quyết định enqueue mới; không xóa operation ID rồi tạo effect mới.

## 12. Android: các điểm lỗi của Worker cần kiểm thử

| Điểm lỗi | Test injected | Kỳ vọng |
| --- | --- | --- |
| Trước doWork | OS trì hoãn vì constraints | Outbox còn, UI PENDING |
| Sau query DB | Network bị ngắt | RETRYABLE, không bỏ draft |
| Khi nén ảnh | Process chết / coroutine cancel | Partial cleanup hoặc recovery, file gốc còn |
| Đang upload | HTTP timeout | REMOTE_UNKNOWN, reconcile |
| Server đã commit, response mất | Mock drop response | Retry cùng P-104, 1 server effect |
| Token A hết hạn | Server 401 | Refresh đúng A hoặc WAITING_AUTH |
| Server 403 do mất quyền | Definitive rejection | Không retry vô hạn, không dùng token B |
| User A logout, B login | Worker được scheduling lại | Owner guard ngăn cross-account |
| DB unavailable | SQLite exception | Retry policy phù hợp, không fake success |
| Worker stopped bởi OS | isStopped/cancellation | Đóng resources, giữ durable work |
| WorkManager returns success | Repository chưa có canonical ACK | Test FAIL, không đánh dấu SYNCED |

### 12.1. Cancellation không phải rollback server

Khi user bấm Hủy upload, request có thể đã tới backend và được commit. Hủy coroutine/URLSession/HTTP call chỉ thay điều app còn kiểm soát. Repository phải dùng trạng thái REMOTE_UNKNOWN và query/reconcile trước khi đảm bảo “đã hủy hoàn toàn”.

## 13. WorkManager test: fake scheduler/clock và test driver

WorkManager Testing Library hỗ trợ cấu hình test, TestWorkerBuilder/TestListenableWorkerBuilder, WorkManagerTestInitHelper hoặc cơ chế phù hợp phiên bản. Với constrained work có thể dùng TestDriver để mô phỏng constraints/delay; cần đối chiếu version đang triển khai vì testing APIs thay đổi.

Đừng phụ thuộc vào ngủ Thread.sleep(30_000) rồi hy vọng một Worker được OS chạy; test đó vừa chậm vừa flaky. Tách:

1. Unit test domain UploadRepository với fake HTTP/clock.
2. Integration test Worker dùng fake repository/worker factory và verify Result.
3. WorkManager test enqueue, unique naming, constraints/retry qua test scheduler.
4. Device test process death/relaunch với WorkManager database thật và PID đã xác minh.

### 13.1. Test case: Worker được chạy lại hai lần

~~~text
Given:
  outbox P-104, account A
  server mock will commit operation P-104 once

When:
  first run uploads, server commits, response is dropped
  Worker returns retry; process may die
  second run submits same idempotency key
Then:
  server committed effects for P-104 == 1
  local state eventually SERVER_CONFIRMED
  attachment not uploaded as a second logical report
~~~

Nếu server chưa hỗ trợ idempotency, app không thể tự đảm bảo exactly-once với mạng bất định. Phải thiết kế backend API/lookup trước khi tuyên bố đạt.

## 14. Android: vòng đời quyền/URI và callback Activity Result

Một Photo Picker/SAF URI có thể được cấp quyền tạm. Nếu user chọn ảnh rồi app bị chết trước khi copy, source URI có thể không còn hợp lệ. Do đó:

- Dùng Activity Result API đăng ký launcher đúng lifecycle.
- Không giữ Uri.toString rồi giả đó là local path.
- Trong lúc quyền còn hiệu lực, stream-copy bounded bytes vào private staging nếu cần offline/background.
- Với ACTION_OPEN_DOCUMENT, chỉ persist URI grant khi được OS cấp phù hợp; quản lý thu hồi/cleanup.
- Nếu provider lỗi hoặc grant mất, hiển thị NEEDS_USER_RESELECT; không ghi attachment “đã nhập”.
- Mỗi callback giữ operationId và accountId đã chọn, không gắn vào user đang login về sau.
- Không đọc stream trên main thread; xử lý cancel, timeouts và disk quota.
- Khi Activity recreate, callback được giao lại trong một context mới theo contract; coordinator phải idempotent.

### 14.1. Test Android khi OS thay permission trong Settings

Nếu An ra Settings thu hồi camera/location quyền trước khi app quay lại, Activity phải đọc lại state, tránh gọi camera bằng permission cache. Nếu một Worker đang dùng location/URI, xử lý SecurityException/resource interruption và giữ draft; không dùng permission khác để lách.

## 15. Back stack, deep link và đa điểm vào sau process death

Người dùng mở FieldReports từ thông báo, link R-104, recent task hoặc widget. Process có thể đã bị kill trước đó. Cần kiểm thử:

- Cold start từ deep link, không phụ thuộc singleton navigation graph.
- Restore back stack hợp lý, không tạo hai màn hình R-104.
- onNewIntent/onCreate cùng mang payload → dedupe theo navigation/intent ID.
- User B login trong khi deep link thuộc A → không mở dữ liệu tenant X trong session B.
- Report đã bị xóa/thu hồi quyền → hiển thị unavailable; không dùng stale local data để vượt AuthZ.
- Bấm Back không tự khởi tạo upload mới.
- Lifecycle callback lặp không tạo nhiều WorkRequests.

**Kiểm chứng:** Sau restart, server AuthZ và account guards vẫn được gọi trên resource, UI không chỉ dựng lại màn hình “có vẻ đúng”.

## 16. iOS: scenePhase và vòng đời không trùng Android Activity

SwiftUI dùng Scene/scenePhase để biểu diễn active, inactive, background; UIKit có UIApplicationDelegate/UISceneDelegate và lifecycle theo cấu hình ứng dụng. Một app đa cửa sổ có thể có nhiều scenes. **Không coi một SwiftUI View.onDisappear là event “app đã chết”**.

| Tình huống | Tín hiệu iOS có thể quan sát | Test |
| --- | --- | --- |
| App foreground interactive | scenePhase.active | UI nạp fresh server/local state đúng owner |
| Control Center/cuộc gọi/chuyển trạng thái | scenePhase.inactive | Tạm dừng UI-sensitive tasks khi cần |
| App chuyển nền | scenePhase.background | Flushing dữ liệu nhẹ và dọn resource; không hứa upload xong |
| Scene/window bị đóng | Scene removed/deallocated | Không mất draft, không giữ state sai cửa sổ |
| App suspended | Không có callback tiến trình chạy liên tục | OS có thể tạm dừng CPU |
| Hệ thống kết thúc app ở nền | Có thể không có final callback | Durable local state và BG/session contracts |
| User force quit | OS có hành vi khác background/system kill | Không mong tự relaunch như bình thường |
| Memory/resource pressure | OS giảm tài nguyên hoặc termination | Cache có thể tái tạo, content bền vững |

### 16.1. Một scene không đại diện cho mọi cửa sổ

Ở iPadOS có thể có hai cửa sổ FieldReports. Một scene ở background trong khi scene khác active; việc app-level aggregate scenePhase khác scene-specific. Không dùng biến singleton “currentReportId” cập nhật từ cửa sổ gần nhất cho toàn bộ import/export. Test hai scenes cùng mở R-104, sửa các revision khác nhau và đóng một cửa sổ.

### 16.2. onDisappear không là nơi lưu cuối cùng

SwiftUI View có thể biến mất vì navigation, container re-render hoặc scene change; cũng có thể không được gọi ở process termination. Dùng repository commit khi user edit/save theo policy, không dựa vào onDisappear để gửi ảnh hoặc xác nhận backend.

## 17. SwiftUI: SceneStorage cho điều hướng nhỏ, database cho báo cáo

~~~swift
import SwiftUI
import Foundation

struct ReportEntryScreen: View {
    @SceneStorage("reportEntry.activeReportId")
    private var activeReportId: String = ""

    @Environment(\.scenePhase)
    private var scenePhase

    @State private var lastObservation = "ready"

    var body: some View {
        VStack(alignment: .leading) {
            Text("Báo cáo: \(activeReportId)")
            Text(lastObservation)
            Button("Mở R-104") {
                activeReportId = "R-104"
                // Load report from durable, account-scoped repository.
            }
        }
        .onChange(of: scenePhase) { old, new in
            switch new {
            case .active:
                lastObservation = "active"
                // Refresh session, permission and local outbox.
            case .inactive:
                lastObservation = "inactive"
            case .background:
                lastObservation = "background"
                // Lightweight cleanup only.
            @unknown default:
                lastObservation = "unknown"
            }
        }
    }
}
~~~

**Yêu cầu version:** Cú pháp onChange(of:old:new:) dạng hai giá trị áp dụng cho SDK/iOS hỗ trợ, ví dụ iOS 17+. Với deployment thấp hơn, dùng overload được hỗ trợ. Code chưa tải body report, chỉ minh họa scene-local key. **@SceneStorage không cam kết lưu transaction nghiệp vụ hoặc luôn khôi phục sau mọi kiểu force quit/scene dismissal**. Trường report ID còn lại không được dùng để bỏ qua backend authorization.

### 17.1. Trạng thái phải được gắn owner

Khi Bình B/Y login, @SceneStorage reportId="R-104" từ An không được đưa dữ liệu A lên màn hình. Key scene chỉ là gợi ý đường dẫn; repository phải tra theo authenticated owner và reset/gate navigation khi đổi account. Nếu report không còn quyền, hiện trạng thái cần đăng nhập phù hợp.

## 18. UIKit và state restoration: test lựa chọn rõ ràng

Ứng dụng dùng UIKit có thể triển khai restoration cho scene/navigation với APIs phù hợp. Test cần phân biệt:

- Restore UI từ system-preserved state: route, selection, scroll position.
- Restore business draft từ database: nội dung/ảnh và dirty/saved revision.
- Cold launch không có saved UI state: vẫn cho user mở draft đã lưu từ danh sách.
- Force quit/reboot/uninstall: không dựa vào system state restoration như durable storage.
- Universal Link: route phải được validate sau khi scene/application được tạo lại.

Đừng giả một session đã được hệ thống khôi phục thì backend session cũng còn hợp lệ; Keychain/refresh token và authorization có policy riêng.

### 18.1. UI restoration không được tự kích hoạt giao dịch trả phí

Nếu màn hình Payment/Upload được system restore, init/View body không được gọi purchase/upload lại. Chỉ repository điều phối operation đã có identity ổn định; UI observe state, không bắt đầu side effect mỗi lần được dựng.

## 19. iOS BGTaskScheduler: nhận lịch không đồng nghĩa sẽ chạy

BGTaskScheduler hỗ trợ các loại tác vụ nền theo capability/entitlement/Info.plist và chính sách OS. BGAppRefreshTask, BGProcessingTask và những APIs mới có hợp đồng khác nhau; không cố ép mọi công việc thành một scheduled task “chạy sau 15 phút”.

Các trường hợp cần test:

1. App không đăng ký identifier/handler đúng lifecycle.
2. Thiếu Info.plist BGTaskSchedulerPermittedIdentifiers hoặc background mode cần thiết.
3. Submit trả lỗi unavailable/notPermitted/tooManyPendingTaskRequests theo API.
4. Submit success nhưng OS trì hoãn nhiều giờ.
5. Task được giao nhưng user/OS conditions thay đổi.
6. Task chạy rồi expirationHandler được gọi.
7. Process kết thúc trước khi gọi setTaskCompleted(success:).
8. Job được lập lại nhưng outbox P-104 đã completed.
9. App được foreground trong lúc BGTask xử lý cùng operation.
10. User force quit không được coi như system continuation bảo đảm.

**Oracle:** Scheduled request không phải server ACK. Local outbox giữ operation và cho foreground recovery.

## 20. Swift: BGTask expiration phải cancel an toàn

Một ví dụ tập trung vào lifecycle của task, cần thay bằng adapter/repository thực tế:

~~~swift
import BackgroundTasks
import Foundation

protocol PendingSyncService: Sendable {
    func reconcilePendingOperations() async throws
}

final class BackgroundSyncHandler {
    private let service: PendingSyncService

    init(service: PendingSyncService) {
        self.service = service
    }

    func handle(_ task: BGProcessingTask) {
        // Main task must be retained while OS owns BGTask.
        let work = Task {
            do {
                try await service.reconcilePendingOperations()
                task.setTaskCompleted(success: true)
            } catch {
                task.setTaskCompleted(success: false)
            }
        }

        task.expirationHandler = {
            // Signals cancellation; not a server rollback.
            work.cancel()
        }
    }
}
~~~

**Skeleton, không phải production hoàn chỉnh:** Có race giữa expirationHandler và completion và không phải mọi async call phản ứng với cancel ngay. Trong thực tế phải dùng một **completion gate** bảo đảm setTaskCompleted đúng một lần, handle cancellation/error rõ, không chờ vô hạn và persist operation state trước khi task hết thời gian. Task completion success chỉ nên phản ánh công việc theo scope đã định; **không** tự đánh dấu P-104 SYNCED nếu repository chưa nhận canonical ACK. Handler phải được register lúc launch; BGProcessingTask cần entitlement/config/conditions thích hợp, và request scheduling là bước riêng.

### 20.1. Bài test expiration

~~~text
Given:
  P-104 in durable outbox
  fake sync blocks on network gate
When:
  BGProcessingTask begins
  test triggers expirationHandler before HTTP response
Then:
  cancellation signal is issued
  repository closes temporary resources
  P-104 stays RETRYABLE or REMOTE_UNKNOWN
  task completion is reported exactly once
  next launch can reconcile P-104
~~~

Không thể gọi trực tiếp BGTask fake từ SDK dễ dàng trên mọi version. Tách handler logic qua abstraction cho phép fake expiration và fake completion sink, còn test OS actual task dispatch bằng công cụ Apple/simulator khi hỗ trợ và thiết bị thật.

## 21. Background URLSession: điều gì tồn tại khi process mất?

Apple cho biết background URLSession thực hiện transfers qua một process hệ thống riêng; khi app bị suspend hoặc **system terminated**, transfer có thể tiếp tục và app có thể được relaunch để nhận events. Tuy nhiên:

- Cấu hình phải là background URLSessionConfiguration với identifier ổn định.
- Cần delegate cho event delivery, không giả completion handler của một View còn sống.
- Background upload tồn tại sau app exit sử dụng **upload từ file**; upload từ Data/stream không phù hợp cho trường hợp đó.
- File phải tồn tại và được staging bền vững theo contract trước khi tạo task.
- Chỉ hỗ trợ HTTP/HTTPS, có hạn chế redirects và scheduling.
- User force quit từ app switcher khác system termination: Apple nêu background transfers có thể bị hủy và app không tự relaunch.
- System may throttle background re-launches; test không được đặt SLA thời gian tùy tiện.
- HTTPS response có thể thất lạc theo đường app; backend phải có idempotency/reconciliation.

### 21.1. Swift: tạo background URLSession đúng hướng

~~~swift
import Foundation

final class ReportTransferDelegate: NSObject,
    URLSessionTaskDelegate,
    URLSessionDataDelegate {

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didCompleteWithError error: Error?
    ) {
        // Read durable operation mapping, server response,
        // and account scope; reconcile before marking SYNCED.
    }
}

func makeBackgroundReportSession(
    delegate: ReportTransferDelegate
) -> URLSession {
    let config = URLSessionConfiguration.background(
        withIdentifier: "com.example.fieldreports.uploads"
    )
    config.sessionSendsLaunchEvents = true

    return URLSession(
        configuration: config,
        delegate: delegate,
        delegateQueue: nil
    )
}
~~~

**Tiền đề:** Identifier riêng phù hợp app; App Delegate/Scene lifecycle phải re-create session với cùng identifier khi OS báo handleEventsForBackgroundURLSession, giữ completion handler và gọi sau khi delegate nhận đủ events theo contract. Code chỉ dựng session; phần file-backed upload, taskDescription → operationId, AuthN/AuthZ, response classification và durable ledger phải triển khai riêng.

### 21.2. Không dùng Task hay @State làm identity của upload

URLSessionTask.taskIdentifier có thể hữu ích trong phiên background session nhưng không thay business operationId P-104 đã lưu. Khi app relaunch, khôi phục mapping từ durable store/taskDescription được quản lý an toàn, không dùng UUID mới cho cùng logical transaction.

## 22. Kiểm thử iOS: system termination khác user force quit

| Thao tác | Có thể kiểm tra | Không được kết luận |
| --- | --- | --- |
| Đưa app sang background bằng Home | Scene phase, suspend-sensitive work | App đã bị kill |
| Xcode Stop debugging | Debugger/app execution bị dừng | Tương đương mọi OS termination |
| Simulator terminate command | App process termination trong simulator | Giống user force quit trên thiết bị thật |
| User vuốt đóng app từ app switcher | User force quit | System will automatically relaunch for background URLSession |
| OS thu hồi suspended app | System termination | onDisappear/deinit đã chạy |
| Background URLSession test với device thật | System transfer/reassociation trong conditions đo được | Mọi transfer chắc thành công |
| BGTaskScheduler simulation/debug | Handler/expiration logic khi tools hỗ trợ | OS production schedule timing |

### 22.1. Checklist cho một ca process death có bằng chứng

- Ghi device OS build, app build, simulator/device.
- Ghi state trước: report revision, attachment checksum, outbox P-104.
- Chụp process identity và thời điểm đưa background.
- Dùng injection/tool có chủ đích để kết thúc process, ghi chính xác cách làm.
- Xác nhận process mới sau mở lại; nếu không, test không chứng minh process death.
- Kiểm tra DB, files, backend canonical state và UI.
- Ghi rõ đây là system-like termination hay force quit/crash.
- Không dùng thời gian chờ cứng để định nghĩa PASS cho scheduling của iOS.

## 23. Swift concurrency: Task cancel và actor state

Swift structured concurrency hủy tác vụ theo quan hệ cha-con khi được yêu cầu và theo API contract, nhưng cancel **không rollback side effects** đã xảy ra trên server. Đặc biệt:

- Một Task gắn SwiftUI View có thể cancel khi View biến mất; điều đó không xóa DB row đã commit.
- Một async call có thể trả về sau scene/account thay đổi; phải check operation generation.
- Task.detached có lifecycle tách biệt, không nên dùng thay durable background scheduler.
- Actor bảo đảm isolation của các truy cập actor, nhưng **không** làm transaction giữa DB/files/backend.
- AsyncSequence có thể emit events sau khi navigation thay đổi; cần unsubscribe/cancel và guard owner.
- Cancellation handler dùng để yêu cầu dọn dẹp; không mặc nhiên đảm bảo cleanup hoàn tất nếu process bị kill.

### 23.1. Swift: owner fence trước khi cập nhật UI

~~~swift
import Foundation

struct OperationOwner: Equatable, Sendable {
    let accountId: String
    let tenantId: String
    let generation: Int
}

actor ReportScreenCoordinator {
    private var activeOwner: OperationOwner?

    func setOwner(_ owner: OperationOwner?) {
        activeOwner = owner
    }

    func acceptLoadedDraft(
        _ draft: StoredReport,
        expectedOwner: OperationOwner
    ) -> Bool {
        guard activeOwner == expectedOwner else {
            return false
        }
        return draft.accountId == expectedOwner.accountId
            && draft.tenantId == expectedOwner.tenantId
    }
}

struct StoredReport: Sendable {
    let reportId: String
    let accountId: String
    let tenantId: String
    let revision: Int
}
~~~

Ví dụ actor kiểm tra UI eligibility; **backend/DB vẫn phải tự kiểm tra owner** ở commit. Một screen callback không thể thay thế account-scoped storage; generation phải tăng đúng lúc login/logout/switch, và không được reset bừa làm reuse fence value.

## 24. XCTest: giả lập callback tới muộn và owner switch

Thiết kế test ở tầng domain, không phụ thuộc vào việc phải kill iOS process để tạo race.

~~~swift
import XCTest
import Foundation

final class OwnerFenceTests: XCTestCase {
    func testOldAccountResultIsRejected()
        async throws {

        let coordinator = ReportScreenCoordinator()
        let ownerA = OperationOwner(
            accountId: "A", tenantId: "X",
            generation: 42
        )
        let ownerB = OperationOwner(
            accountId: "B", tenantId: "Y",
            generation: 43
        )
        let oldReport = StoredReport(
            reportId: "R-104",
            accountId: "A",
            tenantId: "X",
            revision: 7
        )

        await coordinator.setOwner(ownerA)
        await coordinator.setOwner(ownerB)

        let accepted = await coordinator.acceptLoadedDraft(
            oldReport,
            expectedOwner: ownerA
        )

        XCTAssertFalse(accepted)
    }
}
~~~

Test này chứng minh callback A không được chấp nhận sau switch B **ở tầng coordinator**. Vẫn cần integration test để đảm bảo repository/DB không thực thi một write trước khi UI guard chạy, và test backend reject 403 khi user B cố đọc R-104.

## 25. Crash trong file pipeline: phải kiểm tra partial và orphan

Một báo cáo có ba ảnh. Bước nhập ảnh:

~~~text
Source URI / NSItemProvider
    -> stream copy to private .partial
    -> size/hash/magic validation
    -> atomic rename or durable manifest
    -> DB attachment record transaction
    -> report draft revision commit
    -> cleanup orphan files safely
~~~

Test injection tại từng điểm:

| Điểm crash | Quan sát sau restart |
| --- | --- |
| Chưa tạo partial | Không attachment giả |
| Đã tạo partial rỗng | Cleanup/mark incomplete, giữ source policy |
| Partial ghi một nửa | Không coi file hợp lệ; cleanup/retry |
| File hoàn tất, chưa rename | Recovery có state hợp lệ hoặc cleanup |
| Rename xong, DB chưa commit | Orphan file được xử lý đúng, không hiển thị false attachment |
| DB đã commit nhưng UI chưa đổi | UI reload từ DB, thấy đúng 3 ảnh |
| DB reference có nhưng file mất | Corruption detector báo NEEDS_RECOVERY, không crash silent |
| Cache thumbnail có, source file thiếu | Không coi thumbnail là evidence gốc |
| User logout giữa import | B không được nhận file của A |
| Storage full giữa write | Trạng thái LOCAL_ERROR, không báo “Đã lưu” |

**Không có rename + DB transaction atomic tuyệt đối giữa hai hệ thống khác nhau.** Thiết kế journal/manifest và recovery có invariant rõ ràng. Tránh xóa orphan ngay lập tức khi một upload vẫn có thể sử dụng file theo ref count/lease.

## 26. Network fault injection: kiểm tra outcome unknown

Giả một backend có idempotency key P-104:

~~~mermaid
sequenceDiagram
    actor An
    participant APP as App P-104
    participant API as Backend
    participant DB as Server DB
    An->>APP: Sync R-104
    APP->>API: POST R-104 with key P-104
    API->>DB: Commit report and key
    DB-->>API: Success
    Note over API,APP: Network response is dropped
    APP-->>An: Chưa xác nhận, đang đối soát
    APP->>API: GET operation P-104 or retry same key
    API->>DB: Lookup canonical effect
    DB-->>API: Already committed
    API-->>APP: Confirmed canonical result
    APP-->>An: Đã đồng bộ
~~~

### 26.1. Các lỗi mạng cần tách riêng

- Không có mạng trước khi gửi: thường safe retry, nếu contract xác định request chưa đi.
- DNS/TLS lỗi: không thể kết luận business commit nếu không biết request có đi không, classification theo transport.
- Timeout khi đang gửi body: remote outcome có thể unknown.
- Timeout sau server commit: chắc chắn phải reconcile hoặc retry same idempotency key.
- HTTP 429/503: backoff theo Retry-After khi có; không xoá durable work.
- HTTP 401: refresh/re-auth đúng account, không dùng B.
- HTTP 403: definitive authorization refusal; không retry vô hạn hoặc đánh dấu SYNCED.
- HTTP 409/412: conflict/version policy, user merge/review hoặc retry conditional theo contract.
- HTTP 422: validation rejection, giữ draft và hành động sửa lỗi.

### 26.2. Assert đúng thứ người dùng cần

Test phải xác minh **server effect count == 1**, local revision giữ nguyên, UI eventually SERVER_CONFIRMED hoặc actionable REJECTED. Không chấp nhận “không crash” nếu có hai báo cáo trùng sau retries.

## 27. Cancellation và timeout: tài nguyên phải đóng, dữ liệu phải giữ

| Tác vụ | Tài nguyên | Khi bị cancel/OS stop |
| --- | --- | --- |
| Camera capture | Camera session, mic nếu có, output buffer | Release session; chỉ persist file hợp lệ |
| Location request | CLLocationManager/FusedLocation callbacks | Stop updates, lưu source/accuracy nếu có |
| Content URI stream | InputStream/FileDescriptor | Close, dọn partial/giữ durable copy |
| Image compression | Decoder, bitmap/buffers, temp file | Hủy an toàn, giữ original source |
| HTTP upload | Request handle, response, file | Cancel local work, không suy remote rollback |
| WorkManager | Worker coroutine/resources | Handle stop/cancellation, retry/reconcile |
| BGTask | BGTask expiration, Task handles | Mark completion once, cancel, persist pending |
| Background URLSession | Session delegate, file path, task mapping | Respect OS lifecycle; reconnect/reconcile |
| Account logout | Credential, pending operation context | Fence callbacks, không chuyển owner |
| SQLite transaction | DB connection/transaction | Rollback khi chưa commit, recovery journal |

**Không đặt catch(Exception) rồi return success.** Phân biệt cancellation, transient failure và definitive rejection. Với Kotlin coroutine, không nuốt CancellationException như một lỗi mạng retry được nếu chưa có logic bảo vệ cancellation.

## 28. Kịch bản logout và đổi account khi tác vụ đang chạy

An A/X khởi tạo upload P-104. Ngay sau đó An logout và Bình B/Y login. Một worker Android hoặc URLSession delegate iOS vẫn có thể nhận response cho operation A.

~~~text
Operation:
  operationId = P-104
  accountId = A
  tenantId = X
  reportId = R-104
  sessionGeneration = 42

Current UI session:
  accountId = B
  tenantId = Y
  sessionGeneration = 43

Rule:
  never replace owner using currentUser
  never refresh A operation using B credentials
  never render A content in B UI
  process/reconcile A result only within A-scoped storage
  require A reauthentication if needed for server call
~~~

### 28.1. Test đồng thời nhiều callback

1. Tạo upload operation A.
2. Giữ fake network response tại barrier.
3. Logout A/login B và đảm bảo local view đổi owner.
4. Release response A.
5. Assert backend effect thuộc A, nếu đã commit hợp lệ.
6. Assert B UI không hiển thị R-104, không tạo B attachment, không dùng token B.
7. Mở lại A và reconcile P-104 đúng trạng thái.
8. Đảm bảo event không được ghi vào telemetry với PII/raw token.

**Không hủy operation A rồi xóa file đã server commit một cách vô căn cứ.** Nếu sản phẩm giữ draft theo account, lưu an toàn và phục hồi khi A đăng nhập lại; nếu policy xóa dữ liệu A khi logout, phải phân biệt pending server outcome và thu hồi quyền truy cập từ UI B ngay lập tức.

## 29. Fault injection có thể lặp lại: chặn tại điểm đã chọn

Cách kiểm thử mạnh hơn “thao tác thật nhanh rồi tắt app” là thêm **test-only fault hooks** ở những điểm có ý nghĩa, chỉ bật trong debug/test environment:

~~~text
FaultPoint:
    BEFORE_LOCAL_DB_COMMIT
    AFTER_STAGING_FILE_BEFORE_DB
    AFTER_LOCAL_COMMIT_BEFORE_WORK_ENQUEUE
    BEFORE_NETWORK_SEND
    AFTER_REQUEST_BYTES_SENT
    AFTER_SERVER_COMMIT_BEFORE_RESPONSE
    BEFORE_MARKING_SERVER_CONFIRMED
    AFTER_USER_LOGOUT_BEFORE_OLD_CALLBACK
    AFTER_BG_TASK_EXPIRATION_SIGNAL
    AFTER_BACKGROUND_TRANSFER_BEFORE_RECONCILE
~~~

Khi test runner ra lệnh **PAUSE(point)**, app có thể dừng logic ở barrier; test gây mất mạng, kill process, đổi account, rồi release barrier hoặc launch lại. Với process thật đã bị kill, barrier trong memory không còn; repository phải phục hồi từ durable state.

### 29.1. Không để injection hooks lọt vào production như lỗ hổng

- Compile chỉ trong test build hoặc bảo vệ bằng cấu hình không phát hành.
- Không tạo debug HTTP endpoint công khai cho người lạ kill process, xóa DB hoặc thay token.
- Event được ghi bằng opaque ID và phase code, không log ảnh/token/PDF.
- Server test backend có idempotency ledger kiểm soát được, không đụng dữ liệu production.
- Reset fixtures theo test ID/account, không dọn toàn bộ các account khác.
- Dùng seed/fake clock có thể tái hiện để chẩn đoán flaky test.

### 29.2. Clock giả cho retry/backoff

~~~text
FakeClock(initial = T0)
RetryPolicy(baseDelay = 10s, maxDelay = 10min)

Given network timeout at T0:
    P-104 becomes REMOTE_UNKNOWN
When fake clock = T0 + 5s:
    worker not yet eligible
When fake clock = T0 + 10s:
    reconcile attempt becomes eligible
Then:
    same operationId P-104 is used
    server committed effects count <= 1
~~~

**Không áp đặt thời gian chạy OS scheduler bằng fake clock.** Fake clock kiểm tra **domain eligibility**, còn WorkManager/BGTask dispatch vẫn do OS quyết định. SLO không được dựa trên một fake scheduler trả callback tức thì.

## 30. Test doubles phải giả lỗi một cách trung thực

| Test double | Khả năng tiêm lỗi | Điều nó không thay thế |
| --- | --- | --- |
| FakeClock | Tăng thời gian, expiry, retry/backoff | Thời gian hệ thống phân phối BGTask |
| FakeReportRepository | Lỗi DB, optimistic conflict, stale owner | SQLite WAL/filesystem thật |
| FakeFileProvider | Chậm, thiếu quyền, trả stream nửa chừng | ContentResolver/NSItemProvider thực tế |
| FakeNetwork | Timeout trước/sau server commit, 429/503/401/403 | Mạng di động thực, TLS pinning |
| FakeUploadServer | Idempotency effect, drop ACK | Backend production hay database contention thật |
| FakeWorkScheduler | enqueue/retry/stop ở thời điểm tùy ý | WorkManager/JobScheduler constraints thật |
| FakeBGTask | Trigger expiration và completion | Hạn thời gian BGTaskScheduler thật |
| FakeSessionStore | Login A → logout → login B | Keychain/Keystore, biometric unlock |
| FakeNavigationRouter | Giao link/notification hai lần | Android task/scene UIKit behavior |
| FakeStateRestorer | Snapshot UI state và restore | System restoration với task stack real |

### 30.1. Vì sao unit test không đủ chứng minh crash safety?

Một mock DB có thể ghi operation + attachment như một bước nguyên tử, nhưng filesystem thật ghi file và database là hai resources khác nhau. Test integration cần crash sau rename và trước DB commit, sau đó mở app/DB thật để kiểm tra journal/orphan recovery.

### 30.2. Vì sao emulator/simulator không đủ?

Emulator/simulator hỗ trợ phần lớn test lifecycle và state machine, nhưng giới hạn liên quan OEM memory policies, battery saver, thermal pressure, camera provider, low-power network và background delivery. Chạy smoke test trên thiết bị thật cho những rủi ro được sản phẩm sử dụng, không coi simulator báo PASS là bảo đảm toàn bộ.

## 31. Ma trận 88 ca kiểm thử vòng đời, process death và tác vụ gián đoạn

Mỗi ca có mã **LIFxx** để báo cáo. Ghi device OS/build, phương pháp gây gián đoạn, trạng thái local trước/sau, process ID (nếu có thể), effect backend, account/tenant và trạng thái UI. **Các ca có thể cần áp dụng trên cả Android và iOS**, nhưng đường gây gián đoạn luôn tùy nền tảng.

### 31.1. Android UI, Activity và process

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **LIF01** | Android xoay màn hình ở R-104 | UI selection/route giữ đúng, không thêm upload |
| **LIF02** | ActivityScenario.recreate khi edit chưa lưu | State theo UX autosave/unsaved policy, không giả DB commit |
| **LIF03** | ViewModel bị recreate sau process death | Draft body tải từ repository, không singleton |
| **LIF04** | rememberSaveable có tab nhỏ | Tab phục hồi trong điều kiện saved-state hợp lệ |
| **LIF05** | SavedStateHandle giữ report ID | ID phục hồi nếu task saved state có sẵn |
| **LIF06** | Back/finish màn hình theo user action | Không tự restore màn hình như OS reclaim |
| **LIF07** | User bấm Home rồi quay lại, process còn | Activity lifecycle và UI chính xác |
| **LIF08** | Home rồi adb am kill khi background, PID đổi | Load durable DB/outbox sau process mới |
| **LIF09** | adb am kill nhưng PID không đổi | Không đánh dấu đã kiểm chứng process death |
| **LIF10** | Android force-stop package | Ghi riêng force-stop case, không suy WorkManager tự chạy ngay |
| **LIF11** | Android “Don't keep activities” | Test Activity recreate, không tuyên bố OS kill |
| **LIF12** | OS low-memory reclaim trong điều kiện đo được | Không phụ thuộc onDestroy để lưu |
| **LIF13** | App crash cố ý giữa upload | Restart giữ P-104 và state phục hồi |
| **LIF14** | UI onCreate và onResume đều gọi reconcile | Không enqueue hai logical operations |
| **LIF15** | Deep link R-104 cold start | Điều hướng một lần, backend AuthZ đúng |
| **LIF16** | Notification tap sau process restart | Không mất navigation intent hoặc duplicate |
| **LIF17** | Multi-window Activity paused nhưng visible | Không coi pause luôn là app bị kill |
| **LIF18** | Rotation khi picker trả URI | Callback được xử lý idempotent |
| **LIF19** | URI grant hết hạn sau process death | NEEDS_RESELECT hoặc durable copy, không File(uri.path) |
| **LIF20** | Quyền camera/location đổi trong Settings | Recheck khi resume, không dùng cache permission cũ |
| **LIF21** | Large bitmap ghi vào saved instance state | Test phát hiện quá kích thước/trì hoãn; chuyển DB/file |
| **LIF22** | Process mới, local draft đã commit | Không mất nội dung/ảnh đã hứa lưu |
| **LIF23** | Process chết ngay trước local DB commit | Không nói đã lưu; recovery hợp lệ |
| **LIF24** | Android task bị remove khỏi recents | Đánh giá task-stack/saved-state theo policy, DB còn |
| **LIF25** | Android app update/migration khi có outbox | DB migration giữ report và operation IDs |
| **LIF26** | Android không có camera/phần cứng | Không crash; báo fallback nếu nghiệp vụ cho phép |

### 31.2. Android WorkManager, network và storage

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **LIF27** | WorkManager enqueue thành công nhưng chưa được OS chạy | UI vẫn PENDING_SYNC, không SYNCED |
| **LIF28** | WorkManager network constraint unmet | Outbox còn, không busy loop |
| **LIF29** | Worker stopped giữa nén ảnh | File gốc còn, partial dọn hoặc recover |
| **LIF30** | Worker retry cùng P-104 | Server effect count không tăng quá một |
| **LIF31** | EnqueueUniqueWork KEEP nhiều lần | Không tạo work song song khi existing hợp lệ |
| **LIF32** | Work đã terminal, người dùng retry | Domain quyết định enqueue lại same logical op |
| **LIF33** | Worker input thiếu operationId | Worker failure rõ, dữ liệu khác không bị ảnh hưởng |
| **LIF34** | Worker nhận operation của owner A khi B login | Không dùng token B hoặc sửa record B |
| **LIF35** | WorkManager test fake clock/backoff | Không dùng Thread.sleep để xác nhận policy |
| **LIF36** | ContentResolver stream mất quyền giữa copy | Partial dọn, draft giữ, user reselect |
| **LIF37** | Content provider cloud offline | Retry/UX, không ghi file 0 byte là success |
| **LIF38** | Disk full giữa ghi ảnh | Không LOCAL_SAVED nếu commit thất bại |
| **LIF39** | File rename thành công nhưng DB insert fail | Orphan recovery |
| **LIF40** | DB có reference nhưng file bị xóa | Detect corruption, không crash/impossible preview |
| **LIF41** | HTTP timeout trước khi biết server outcome | REMOTE_UNKNOWN nếu có thể đã gửi |
| **LIF42** | Server commit P-104, response bị drop | Reconcile same key, đúng một server effect |
| **LIF43** | Backend 401 cho account A | Refresh/re-auth A hoặc WAITING_AUTH |
| **LIF44** | Backend 403 do quyền report bị thu hồi | Definitive error, không retry vô hạn |
| **LIF45** | Backend 409/412 về revision | Version conflict resolution; không overwrite bừa |
| **LIF46** | Server 429/503 | Backoff bounded, giữ local outbox |
| **LIF47** | Network chuyển Wi-Fi/cellular giữa upload | Không mất logical operation |
| **LIF48** | User cancel upload sau khi server đã commit | Không giả remote rollback; reconcile |

### 31.3. iOS Scene, BGTask, URLSession và process

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **LIF49** | iOS scenePhase active → inactive → background → active | UI/cleanup theo phase, không false process death |
| **LIF50** | SwiftUI View bị rebuild nhiều lần | Không duplicate upload/purchase/network command |
| **LIF51** | @SceneStorage giữ route ID | Khôi phục khi system hỗ trợ, business data đến từ DB |
| **LIF52** | iPad hai scenes cùng mở R-104 | State window riêng, repository giải quyết concurrent revision |
| **LIF53** | View.onDisappear không được gọi khi terminate | Draft đã commit vẫn bền vững |
| **LIF54** | App suspended, CPU task tạm dừng | Không hứa arbitrary async Task hoàn thành |
| **LIF55** | System terminates suspended app | Relaunch nạp DB, không chờ deinit |
| **LIF56** | User force quits từ app switcher | Test riêng, không hứa system relaunch |
| **LIF57** | Simulator terminate process | Ghi đúng limitation, không đánh đồng production force quit |
| **LIF58** | BGTaskScheduler submit fails | Outbox còn và foreground reconciliation |
| **LIF59** | BGTask request accepted nhưng delayed | Không SYNCED trước backend ACK |
| **LIF60** | BGTask expiration handler chạy | Task cancel, completion gate đúng một lần |
| **LIF61** | BGTask task cancel không dừng network ngay | REMOTE_UNKNOWN/reconcile, không xóa operation |
| **LIF62** | BGTask handler thiếu registration/config | Test cấu hình fail, không tự bỏ pending data |
| **LIF63** | Background URLSession upload from file | File tồn tại, session delegate được dùng |
| **LIF64** | Background URLSession upload from Data sau exit | Test phát hiện contract sai, chuyển file-backed |
| **LIF65** | iOS system termination khi background transfer chạy | Re-associate session, event xử lý đúng |
| **LIF66** | User force quit khi background transfer chạy | Không kỳ vọng tự relaunch/transfer giữ như system kill |
| **LIF67** | URLSession delegate callback giao khi app relaunch | Mapping task → operationId bền vững |
| **LIF68** | Background completion handler bị gọi nhiều lần | Test completion gate và proper event drain |
| **LIF69** | Redirect/timeout trong background transfer | Backend/AuthZ/retry policy, không giả commit |
| **LIF70** | Thiết bị khóa, Keychain/file protected data inaccessible | WAITING_FOR_UNLOCK, không plaintext fallback |
| **LIF71** | iOS iCloud file URL hết security scope | Reselect hoặc staged copy, không stale URL |
| **LIF72** | Swift Task cancel do view biến mất | Không mất durable operation, không rollback server giả |
| **LIF73** | UIKit scene restoration khi app launch | Route được validate, account/report AuthZ check |
| **LIF74** | User mở link R-104 sau logout A | Không render A content khi B login |

### 31.4. Cross-platform business, privacy và recovery

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **LIF75** | An A/X logout, Bình B/Y login giữa upload | Không gán operation/file A sang B |
| **LIF76** | Callback upload A về sau khi B mở app | B không thấy UI data A; ledger A được update an toàn |
| **LIF77** | An đăng nhập lại A sau khi B logout | P-104 reconcile theo A, không duplicate |
| **LIF78** | User double taps Save/Sync | Một logical operation theo key đã chọn |
| **LIF79** | Two workers và foreground sync chạy đồng thời | Lock/claim và server idempotency bảo đảm effect 1 |
| **LIF80** | App khởi động sau crash có orphan partial | Recovery/cleanup theo journal, không false attachment |
| **LIF81** | Local cache chứa R-104 nhưng server đã revoke access | Bị gate theo policy online; không leak qua deep link |
| **LIF82** | Report description thay đổi trong lúc upload v7 đang chạy | Snapshot/revision isolation, không overwrite v8 |
| **LIF83** | OS không giao background work trong thời gian dài | Pending age metrics/foreground reconcile, không fake SLA |
| **LIF84** | App đang offline, saved UI nói SYNCED cũ | Hiển thị revision/sync freshness chính xác |
| **LIF85** | Token A hết hạn khi app background | WAITING_AUTH cho A, không retry bằng B |
| **LIF86** | Chạy test process kill liên tiếp 20 lần | Không tích tụ duplicate effects/orphan data theo budget |
| **LIF87** | TalkBack/VoiceOver khi restored error screen | Thông báo đúng, Retry/Cancel accessible |
| **LIF88** | Analytics ghi crash lifecycle logs | Không có raw token, file payload hoặc tọa độ nhạy cảm |

### 31.5. Test coverage theo rủi ro

Ưu tiên **LIF08, LIF23, LIF29, LIF39, LIF42, LIF55, LIF60, LIF65, LIF66, LIF75, LIF79, LIF82** cho release gate vì chúng đánh vào durability, side effects và account isolation. Nhưng test không được qua chỉ bằng việc thấy UI báo thành công; mỗi ca cần kiểm tra trạng thái backend và local theo hợp đồng.

## 32. Đánh giá bằng chứng: log lifecycle không chứng minh dữ liệu an toàn

Một báo cáo test nên có:

~~~text
Case ID: LIFxx
App build / OS build / targetSdk / device:
Test mechanism: rotate | Home | am kill | force-stop |
                system termination | user force quit |
                BGTask expire | network fault | ...
Account / tenant: opaque A/X (test fixtures)
Report / operation: R-104 / P-104
Initial local revision / file hashes:
Process identity before/after (when measurable):
Fault injection point and clock:
Expected local DB/outbox state:
Expected server canonical effect count:
Observed UI state:
Actual logs (redacted):
Verdict: PASS | FAIL | INCONCLUSIVE
~~~

**INCONCLUSIVE cần được sử dụng** khi không chứng minh process mới, task không được OS giao, hoặc simulator không thể tạo điều kiện đó. Không đánh PASS vì “không thấy crash” nếu chưa kích hoạt đúng failure mode.

### 32.1. Không dùng timestamp làm key duy nhất

Hai requests có thể xảy ra cùng millisecond, hoặc clock bị user/NTP thay đổi. OperationId/UUID do domain quản lý và unique constraints đáng tin cậy hơn timestamp cho dedupe.

### 32.2. Định nghĩa định lượng

- **Durable save rate:** số lần UI báo Local Saved mà đọc lại được đúng revision/files sau restart.
- **Duplicate business effect:** số operation có server effect > 1 (mục tiêu 0).
- **Cross-account contamination:** số import/upload/result của A bị ghi vào B (mục tiêu 0).
- **False synced:** số UI báo synced nhưng backend không có canonical state (mục tiêu 0).
- **Orphan recovery:** tỉ lệ/temp bytes được quét và dọn theo retention, không ảnh hưởng files đang dùng.
- **Pending age:** tuổi PENDING/REMOTE_UNKNOWN/WAITING_AUTH, phân nhóm nguyên nhân, không suy SLA OS.
- **Crash loop rate:** tỉ lệ cold restart liên tiếp ở cùng operation corrupted.
- **UI restore correctness:** route/selection hợp lệ và quyền truy cập được kiểm tra lại.

## 33. Giới hạn tính quyết định và xử lý flaky tests

**Flaky test** hay đến từ một giả định sai rằng hệ điều hành là đồng hồ chính xác. Các biểu hiện:

- Chạy adb am kill khi Activity vẫn foreground rồi test báo PASS dù PID không đổi.
- Đợi 2 giây rồi assert WorkManager đã chạy.
- Dùng sleep trong XCTest rồi hy vọng BGTask được giao.
- Test nền trên simulator nhưng lấy kết quả làm bảo đảm iOS force quit.
- Đặt network delay ngẫu nhiên không có seed/barrier, không biết request đã tới server chưa.
- Test đăng nhập A/B dùng dữ liệu và token được chia sẻ giữa các ca khiến thứ tự chạy ảnh hưởng kết quả.

### 33.1. Chiến lược ổn định

1. Fake clock kiểm tra retry policy, không fake OS scheduling SLA.
2. Dùng deterministic barriers trước/sau DB commit và HTTP response.
3. Tách test environment, server account fixtures và operation IDs.
4. Quan sát PID/process identity nếu mục tiêu là process death.
5. Poll đến một **điều kiện có thể quan sát** với timeout hợp lý, không sleep cố định.
6. Có trạng thái INCONCLUSIVE nếu kích hoạt điều kiện thất bại.
7. Chỉ retry test harness failures có tiêu chí, không rerun để che product bug.
8. Gắn screenshot/logs redacted và transaction state tại lúc FAIL.
9. Chạy stress/repetition có giới hạn cho race conditions.
10. Không làm flake disappear bằng cách tăng timeout vô hạn.

### 33.2. Test timeout và “eventually”

Nếu test cần eventual reconciliation, đặt deadline **do môi trường test kiểm soát**, ví dụ fake scheduler và fake backend trả response khi barrier được release. Trong device OS test, đo thời gian thực tế nhưng không đặt một lịch chính xác cho BGTask/JobScheduler khi tài liệu không cam kết.

## 34. Thiết kế tầng automation/CI

| Tầng | Mục tiêu | Phương pháp |
| --- | --- | --- |
| PR unit nhanh | State transitions, owner, retries, dedupe | Kotlin/JVM tests, XCTest với mocks |
| PR integration | DB/file transaction, worker logic | Room/SQLite tests, local Core Data/SwiftData fixtures |
| Nightly Android emulator | Activity recreation, URI, WorkManager test | AndroidX Test, emulator, adb với xác nhận PID |
| Nightly iOS simulator | SwiftUI state, URLSession handler, restoration | XCTest/XCUITest + simulator tools theo điều kiện |
| Thiết bị thật | OS scheduling, iOS background transfer, battery policies | Android/iPhone/iPad test farm nội bộ |
| Pre-release chaos | Process death after commit, network drop, account switch | Test hooks + staging backend |
| Production observability | Stuck work, false success signals, data leaks | Redacted telemetry + alerts |

### 34.1. Mỗi tầng có giới hạn xác nhận

Unit test với fake WorkManager không chứng minh work survives Android reboot. Simulator process terminate không chứng minh user force quit behavior trên iPhone. E2E với một mạng Wi-Fi không chứng minh mobile network resume. Release report phải ghi **phạm vi đã kiểm tra**, không dùng chữ “toàn bộ tình huống” nếu chưa đủ.

### 34.2. Chạy tests an toàn

- Test fixtures chỉ nằm ở staging/local backend; không dùng report thật của khách hàng.
- Lệnh kill process dùng với **package test build** đã xác định, không làm việc trên app sản xuất.
- Có reset fixture đúng account/test ID trước mỗi case.
- Không dùng tool dọn file recursively vượt thư mục test.
- Tách các ca đòi force quit/OS delay khỏi suite thời gian thực trên PR.
- Đừng gửi root/ADB commands làm yêu cầu vô điều kiện cho người dùng cuối.

## 35. FieldReports: ba test journey mẫu có kết luận rõ ràng

### 35.1. Journey A — xoay màn hình, process death và giữ bản nháp

~~~text
Initial:
  A/X, report R-104 revision 7, three attachments staged
  outbox P-104 state LOCAL_SAVED

Steps:
  1. Open R-104, select tab "Ảnh".
  2. Rotate device; assert tab and report load correctly.
  3. Tap Save, await DB commit and readback success.
  4. Move app to background.
  5. Terminate process with verified mechanism, record PID.
  6. Relaunch from launcher.
  7. Open R-104, inspect DB revision/files and UI.

PASS:
  durable revision 7, 3 valid attachments
  no additional logical operation
  correct account A/X, no stale permission bypass
  UI says LOCAL_SAVED or up-to-date server state
~~~

### 35.2. Journey B — server commit rồi app chết trước response

~~~text
Initial:
  P-104 QUEUED, idempotency key P-104

Steps:
  1. Start upload with network test proxy.
  2. Backend commits P-104.
  3. Proxy drops the HTTP response.
  4. Kill app process while UI shows pending.
  5. Relaunch, allow foreground reconciliation.
  6. Query server ledger and local operation state.

PASS:
  backend effect for P-104 exactly 1
  same operation ID on retry
  report not duplicated
  local state becomes SERVER_CONFIRMED after verified lookup
~~~

### 35.3. Journey C — An logout, Bình login, callback tới muộn

~~~text
Initial:
  owner A/X, R-104, operation P-104
  network completion intentionally paused

Steps:
  1. A starts upload and saves locally.
  2. A logs out, B/Y logs in.
  3. Release A's network completion callback.
  4. Inspect B UI and local DB.
  5. Query server report authorization for B.
  6. Reauthenticate A, reconcile P-104.

PASS:
  B cannot read or modify R-104
  no A file is bound to B
  A operation is preserved/reconciled under A
  no extra server effect or false SYNCED
~~~

**Không dùng một journey để chứng minh tất cả.** Journey A chủ yếu kiểm tra UI+local durability; Journey B kiểm tra distributed consistency; Journey C kiểm tra identity isolation. Mỗi journey có oracle và điểm injection riêng.

## 36. Bài tập thực hành: R-104 không bị mất và không tạo giao dịch trùng

### 36.1. Đề bài

Bạn là kỹ sư mobile phụ trách **Chiến lược kiểm thử** của FieldReports. An dùng **A/X** để soạn báo cáo **R-104** gồm một mô tả dài và ba ảnh, đồng thời tạo operation upload **P-104**. Ứng dụng chạy Android và iOS, hỗ trợ draft offline, đồng bộ qua backend có idempotency key và hoạt động nền khi hệ điều hành cho phép. Sau khi An lưu, user có thể xoay màn hình, đưa app về nền, hệ điều hành kết thúc process, khóa máy hoặc đổi sang tài khoản **Bình B/Y**.

Lỗi thiết kế cũ:

~~~text
onViewCreated:
    report = InMemorySingleton.currentDraft
    if report.hasPendingUpload:
        createNewUploadId()
        startUpload()

onDestroy_or_onDisappear:
    database.save(report)

onBackgroundJobScheduled:
    report.syncStatus = "SYNCED"

onHttpTimeout:
    retryWithNewRequestId()

onUploadCallback:
    currentUser.reports.add(serverResult)

onAppRestart:
    cachedPremiumAndPermissionsAreStillValid = true
    if savedInstanceState is null:
        discardLocalDraft()

onUserCancel:
    cancelHttp()
    show("Server definitely did not receive data")
~~~

### 36.2. Nhiệm vụ dành cho người học

1. Liệt kê ít nhất **18 lỗi** trong thiết kế cũ, phân nhóm lifecycle, persistence, background scheduling, idempotency, authorization và UX.
2. Xác định sự khác nhau giữa Activity recreation, process death, force-stop, crash, iOS scene background, system termination và force quit.
3. Xây bảng phân loại **ephemeral UI**, **restorable navigation**, **durable draft**, **durable outbox** và **canonical server state**.
4. Mô tả điểm local commit cho R-104 và điểm server commit/ACK cho P-104.
5. Vẽ state machine gồm LOCAL_SAVED, QUEUED, RUNNING, REMOTE_UNKNOWN, RETRYABLE, WAITING_AUTH, REJECTED và SERVER_CONFIRMED.
6. Viết Android ViewModel/SavedStateHandle chỉ lưu activeReportId, đọc body report từ repository.
7. Thiết kế một test ActivityScenario.recreate và giải thích vì sao đó chưa phải process death.
8. Viết runbook Android Home → am kill → PID check → relaunch; so sánh với force-stop và “Don't keep activities”.
9. Viết Android WorkManager unique work theo operationId, accountId và retry policy; giải thích vì sao backend vẫn cần idempotency.
10. Tạo fake Worker test khi bị stop/cancel trong lúc nén ảnh hoặc chờ HTTP response.
11. Viết SwiftUI scenePhase observation và SceneStorage dùng cho navigation, không dùng để giữ bytes ảnh.
12. Phác thảo BGTask expirationHandler test với cancellation/completion gate và outbox bền vững.
13. Phác thảo background URLSession file-backed upload, session identifier và cách nối lại delegate khi app relaunch.
14. Lập bảng hành vi iOS system termination khác user force quit, tránh hứa tự chạy lại mọi transfer.
15. Thiết kế fault injection “server commit rồi drop response”, đòi hỏi backend effect count == 1.
16. Thiết kế file staging test khi crash sau rename nhưng trước DB commit và sau DB commit trước UI update.
17. Thiết kế owner fence khi An logout/Bình login trước callback; kiểm tra server AuthZ.
18. Thử nghiệm stale URI/file protection/permission revocation và network 401/403/429/503.
19. Chọn **ít nhất 35 ca LIF01–LIF88**, gồm Android recreate/process death, iOS BGTask/URLSession, storage, network và account switch.
20. Thiết kế logging/metrics không lộ access token, ảnh khách hàng hoặc tọa độ chính xác.
21. Phân biệt ca PASS/FAIL/INCONCLUSIVE khi kill process không thành công hoặc OS không giao background work.
22. Đề xuất bộ release gates cho durability, account isolation, no duplicate server effects, honest UI và accessibility.

### 36.3. Mẫu bài nộp

~~~text
A. Feature contract
    what user expects after Save
    what survives process death
    acceptable background delay / force quit limitations

B. State model
    UI state, durable DB + files, outbox P-104,
    backend effect, owner A/X

C. Platform adapters
    Android ViewModel/SavedStateHandle, WorkManager, ActivityResult
    iOS SceneStorage/scenePhase, BGTask, background URLSession

D. Fault injection
    exact pause/crash/timeout point
    device/OS/process identity
    fake clock and network server controls

E. Test matrix and oracle
    LIFxx, step, expected local/server/UI states
    PASS, FAIL or INCONCLUSIVE

F. Release decision
    no data loss after acknowledged local commit
    no duplicate business effect
    no cross-tenant leak
    no false server ACK
~~~

### 36.4. Gợi ý tự đối chiếu

<details>
<summary>Chỉ mở sau khi đã tự giải và thử bài tập</summary>

**Android:** Activity recreation không phải process death. ViewModel chỉ sống trong memory qua configuration changes; SavedStateHandle/rememberSaveable dành cho nhỏ UI state trong điều kiện system-managed, còn report body/attachments phải được ghi local. WorkManager hỗ trợ scheduling bền nhưng Worker có thể chạy lại và bị stop; domain operationId P-104 + backend idempotency bảo đảm đúng hiệu ứng.

**iOS:** scenePhase theo scene, onDisappear/deinit không được bảo đảm lúc OS terminate. BGTaskScheduler submit không có SLA; expiration cần hủy/cleanup nhanh và completion gate. Background URLSession file-backed transfers có thể sống qua system termination nhưng force quit khác; delegate/session identifier và mapping operation phải được phục hồi.

**Data correctness:** Local Saved chỉ sau DB/file commit có recovery, Synced chỉ sau canonical server acknowledgement. HTTP timeout sau server commit phải đi vào REMOTE_UNKNOWN/reconcile, dùng lại P-104.

**Account isolation:** Callback của A sau khi B login không được gán file/report A cho B, không dùng credential B. Backend resource authorization và local owner guard đều cần có.

**Nghiệm thu:** Test với PID đã đổi cho process death, kiểm tra DB/files/backend; không đánh PASS nếu process không thực sự chết hoặc scheduler chưa chạy.

</details>

## 37. Checklist trước khi phát hành

### 37.1. Chọn đúng mục tiêu kiểm thử

- [ ] Phân biệt configuration change, Activity/Scene recreation và process death.
- [ ] Phân biệt background/suspend, system kill, user force-stop/force quit, app crash.
- [ ] Không lấy onDestroy/deinit/onDisappear làm hook lưu duy nhất.
- [ ] Không dùng ActivityScenario.recreate làm toàn bộ bằng chứng process death.
- [ ] Khi yêu cầu kill process, test phải xác minh process identity thay đổi.
- [ ] Android force-stop và iOS force quit có ca riêng, không đồng nhất system termination.
- [ ] Mỗi ca có before-state, injected fault, after-state và observable oracle.
- [ ] Có verdict INCONCLUSIVE khi test harness không tạo được sự kiện.
- [ ] Test tool/dev options được dùng theo phiên bản OS/SDK cụ thể.
- [ ] Backend staging/test accounts độc lập production.

### 37.2. Android lifecycle và saved state

- [ ] SavedStateHandle được tạo bởi lifecycle-aware factory/registry đúng cách.
- [ ] rememberSaveable chỉ chứa UI state nhỏ và hợp lý.
- [ ] Report text/attachments/outbox lưu bền trong repository.
- [ ] Không đặt bytes ảnh lớn trong Bundle/SavedInstanceState.
- [ ] ViewModel không được coi là sống sau process death.
- [ ] onStart/onResume không tự khởi tạo upload trùng.
- [ ] Activity navigation từ deep link/notification xử lý callback trùng.
- [ ] Android multiwindow/rotation được test khi app hỗ trợ.
- [ ] Picker URI được stage trước khi grant hết nếu cần offline.
- [ ] Process kill trong background được test với điều kiện/PID xác minh.
- [ ] Back/finish của user không bị nhầm với OS restore.
- [ ] Android app update và DB migration không làm mất draft/outbox.

### 37.3. Android background work và network

- [ ] Worker đọc operationId và owner từ durable repository.
- [ ] WorkManager unique work có naming chính xác theo account/operation.
- [ ] Worker stopped/cancel không đánh dấu success hoặc xóa file sai.
- [ ] Constraints not met chỉ trì hoãn, không xóa pending work.
- [ ] Retry/backoff có bounded policy.
- [ ] Worker success không đồng nghĩa server ACK nếu chưa có xác minh.
- [ ] Có test backend commit rồi drop response và same-key retry.
- [ ] HTTP 401/403/409/429/503 có handling khác nhau.
- [ ] Không dùng credential account B để retry A.
- [ ] Không double submit do foreground coordinator và worker cùng chạy.
- [ ] Network fault injection phân biệt response lost và definitive reject.
- [ ] Không đặt SLA chính xác khi WorkManager chịu scheduling OS.

### 37.4. iOS lifecycle và background execution

- [ ] SwiftUI scenePhase được đọc đúng scene/app scope.
- [ ] SceneStorage chỉ dùng cho navigation/UI lightweight state.
- [ ] Dữ liệu nghiệp vụ vẫn đọc lại từ database khi app relaunch.
- [ ] onDisappear không làm commit business dữ liệu duy nhất.
- [ ] UIKit scene restoration có fallback cold launch khi OS không restore.
- [ ] iPad đa cửa sổ không dùng singleton reportId làm owner.
- [ ] BGTask identifier và registration/Info.plist đúng theo version.
- [ ] BGTask submission success không đánh dấu sync success.
- [ ] BGTask expiration handler cancel/cleanup nhanh, có completion gate.
- [ ] Không kỳ vọng BGTask chạy đúng một timestamp bất kỳ.
- [ ] Background URLSession có identifier ổn định và delegate.
- [ ] Transfer cần sống qua app exit dùng file-backed upload.
- [ ] Transfer delegate khôi phục task → operation mapping sau system termination.
- [ ] handleEventsForBackgroundURLSession completion gọi theo lifecycle contract.
- [ ] User force quit được test riêng, không hứa automatic relaunch.
- [ ] Protected data inaccessible lúc khóa máy không gây plaintext fallback.
- [ ] Swift Task cancellation không được xem là server rollback.

### 37.5. Filesystem, backend và account

- [ ] File staging có temp/rename/validation, size quota và cleanup/recovery.
- [ ] Local draft commit và file reference không có broken state không phát hiện.
- [ ] Đã báo Local Saved thì restart phải đọc lại nội dung và ảnh hợp lệ.
- [ ] DB migration giữ operation IDs, owner and sync state.
- [ ] Backend idempotency key không thay khi retry cùng logical operation.
- [ ] Remote timeout sau server commit có reconciliation.
- [ ] HTTP success phải phản ánh canonical business result, không chỉ socket close.
- [ ] Không xóa staged file cần thiết khi outbox chưa terminal.
- [ ] Account/tenant/session generation được capture trước async work.
- [ ] Logout/switch không cho callback cũ ghi vào account mới.
- [ ] Server kiểm tra AuthN/AuthZ trên mọi request/read.
- [ ] Cache R-104 từ A không hiện trên màn B.
- [ ] Khi A login lại, pending work được reconcile an toàn.
- [ ] Không báo Synced khi worker mới được enqueue.
- [ ] Mọi trạng thái unknown/retry/auth-required có UX rõ.

### 37.6. Automation và quan trắc

- [ ] Unit tests dùng fake clocks/barriers, không sleep cố định cho logic.
- [ ] Integration tests dùng DB và filesystem thực theo phạm vi test.
- [ ] Device tests đo được PID/process hoặc mô tả rõ giới hạn.
- [ ] Có ít nhất một test force quit iOS với background URLSession nếu app dùng nó.
- [ ] Có ít nhất một test BGTask expiration và completion gate.
- [ ] Có test cross-account callbacks và backend effect count.
- [ ] Có stress tests cho concurrent foreground+background work.
- [ ] Có test low disk, network drop, stale URI và locked protected data.
- [ ] Test reports ghi PASS/FAIL/INCONCLUSIVE có lý do.
- [ ] Logs/metrics có opaque operation ID và reason code, không PII/secrets.
- [ ] Không gắn coverage label “process death verified” nếu chỉ Activity recreated.
- [ ] Accessibility tests không bỏ qua Retry/Cancel/Chưa đồng bộ labels.
- [ ] Release gate chặn cross-tenant leakage, false SYNCED, duplicate effect và mất draft đã cam kết.

## 38. Lỗi thường gặp khi thử nghiệm và cách sửa

### 38.1. “Đã bật Don't keep activities, vậy tôi đã kiểm thử process death”

**Sai:** Dev option này thiên về Activity destruction. Hãy đưa app về nền, yêu cầu kill background process bằng cơ chế kiểm soát, xác minh PID đổi; test memory pressure riêng khi cần. Trong cả hai, report được kiểm tra từ durable storage.

### 38.2. “Worker execute hai lần nên WorkManager có lỗi”

WorkManager có mô hình retry/re-enqueue trong điều kiện được hỗ trợ. Nếu server bị cộng hai lượt credit hoặc tạo hai báo cáo, **business effect không idempotent**. Sửa backend operation identity và local claim/lease thay vì cố buộc doWork chỉ một lần.

### 38.3. “onDestroy đã log thành công trên emulator nên lưu ở đó an toàn”

Không có cam kết onDestroy trước OS process kill. Ghi local draft trước khi báo đã lưu, kiểm thử kill mà không dựa final callback.

### 38.4. “HTTP upload báo timeout tức server chưa nhận”

Timeout sau khi gửi có thể xảy ra sau server commit. Chuyển REMOTE_UNKNOWN, retry same idempotency key hoặc hỏi backend status, không tạo request identity mới.

### 38.5. “BGTask đã submit nên có thể hiển thị Đã đồng bộ”

BGTaskScheduler accepted chỉ nghĩa request được xếp lịch. OS quyết định thời điểm; app cần durable outbox và foreground reconciliation. Chỉ canonical server ACK mới cho Synced.

### 38.6. “Force quit iOS vẫn phải tiếp tục file upload như system termination”

Apple mô tả user force quit ảnh hưởng khác system termination đến background URLSession/relaunch. Tách test cases, không hứa tự hoàn tất sau user force quit.

### 38.7. “@SceneStorage có reportId nên có cả báo cáo”

SceneStorage chỉ giữ UI state nhỏ, có điều kiện. Báo cáo phải nằm trong durable repository. ID được restore cũng phải kiểm tra account/tenant permission trước khi load.

### 38.8. “Mất URI sau process death là lỗi file system của Android/iOS”

URI/NSItemProvider có thể có quyền và lifetime hữu hạn. Nếu app cần upload offline, copy vào private durable file trong grant còn hiệu lực; khi mất grant cho user chọn lại.

### 38.9. “Bình đang login thì callback nào cũng thuộc Bình”

Callback có thể khởi phát ở session A. Dùng immutable operation owner/generation; không tự thay bằng currentUser trong callback. Backend kiểm tra authorization.

### 38.10. “Bản nháp có thumbnail rồi, có thể xóa ảnh gốc”

Thumbnail là cache, không thay original attachment cho sync/export. Test crash/cleanup phải xác minh file gốc còn và digest đúng.

### 38.11. “Test đỏ do OS chạy quá chậm, cứ tăng sleep”

Nếu scheduler không cam kết timing, tăng sleep chỉ che flaky test. Unit kiểm tra policy bằng fake clock; device test ghi độ trễ thực, có INCONCLUSIVE khi không tạo được điều kiện.

### 38.12. “Chỉ cần kiểm tra cuối cùng UI xanh”

UI có thể xanh vì cache cũ, local flag sai hoặc error bị nuốt. Oracle phải đọc DB/files, backend canonical effect và quyền owner. UI là một lớp quan sát, không phải source of truth duy nhất.

## 39. Tài liệu tham khảo

Các API và chính sách lifecycle/background có thể thay đổi theo Android API level, targetSdk, Jetpack/AndroidX, iOS SDK, Xcode và loại thiết bị. Khi triển khai, đối chiếu SDK hiện dùng và test điều kiện thực tế. Các lệnh và packages trong bài là **ví dụ cho môi trường test**, không phải yêu cầu chạy trên app sản xuất.

### 39.1. Android lifecycle và state

1. [Android Developers — The activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
2. [Android Developers — Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle).
3. [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
4. [Android Developers — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate).
5. [Android API — SavedStateHandle](https://developer.android.com/reference/androidx/lifecycle/SavedStateHandle).
6. [Android Developers — Handle configuration changes](https://developer.android.com/guide/topics/resources/runtime-changes).
7. [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel).
8. [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state).
9. [Android Developers — Navigation and state](https://developer.android.com/guide/navigation).
10. [Android Developers — Test navigation](https://developer.android.com/guide/navigation/testing).
11. [Android Developers — App startup](https://developer.android.com/topic/libraries/app-startup).
12. [Android Developers — ActivityScenario](https://developer.android.com/reference/androidx/test/core/app/ActivityScenario).
13. [Android Developers — Test your app](https://developer.android.com/training/testing).

### 39.2. Android background, file và network

14. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
15. [Android Developers — Persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
16. [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent).
17. [Android API — CoroutineWorker](https://developer.android.com/reference/androidx/work/CoroutineWorker).
18. [Android API — WorkManager](https://developer.android.com/reference/androidx/work/WorkManager).
19. [Android API — WorkManagerTestInitHelper](https://developer.android.com/reference/androidx/work/testing/WorkManagerTestInitHelper).
20. [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
21. [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider).
22. [Android API — ContentResolver](https://developer.android.com/reference/android/content/ContentResolver).
23. [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result).
24. [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific).
25. [Android Developers — Permissions best practices](https://developer.android.com/training/permissions/usage-notes).
26. [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html).
27. [Kotlin — Coroutine context and dispatchers](https://kotlinlang.org/docs/coroutine-context-and-dispatchers.html).

### 39.3. Apple lifecycle, restoration, background

28. [Apple — ScenePhase](https://developer.apple.com/documentation/swiftui/scenephase).
29. [Apple — SceneStorage](https://developer.apple.com/documentation/swiftui/scenestorage).
30. [Apple — Managing your app's life cycle](https://developer.apple.com/documentation/uikit/managing-your-app-s-life-cycle).
31. [Apple — UIScene](https://developer.apple.com/documentation/uikit/uiscene).
32. [Apple — UISceneDelegate](https://developer.apple.com/documentation/uikit/uiscenedelegate).
33. [Apple — Preserving your app's UI across launches](https://developer.apple.com/documentation/uikit/preserving-your-app-s-ui-across-launches).
34. [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
35. [Apple — BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler).
36. [Apple — BGTask expirationHandler](https://developer.apple.com/documentation/backgroundtasks/bgtask/expirationhandler).
37. [Apple — BGTask.setTaskCompleted](https://developer.apple.com/documentation/backgroundtasks/bgtask/settaskcompleted(success:)).
38. [Apple — Choosing background strategies](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app).
39. [Apple — URLSessionConfiguration.background(withIdentifier:)](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)).
40. [Apple — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
41. [Apple — URLSessionDelegate](https://developer.apple.com/documentation/foundation/urlsessiondelegate).
42. [Apple — URLSessionTaskDelegate](https://developer.apple.com/documentation/foundation/urlsessiontaskdelegate).
43. [Apple — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency).
44. [Apple — XCTest](https://developer.apple.com/documentation/xctest).
45. [Apple — XCUITest](https://developer.apple.com/documentation/xctest/user-interface-tests).
46. [Apple — SwiftData](https://developer.apple.com/documentation/swiftdata).
47. [Apple — Protecting files using Data Protection](https://developer.apple.com/documentation/security/protecting-files-using-data-protection).

### 39.4. Distributed consistency, bảo mật và chất lượng

48. [IETF — HTTP Semantics RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
49. [IETF — HTTP Conditional Requests RFC 9110](https://www.rfc-editor.org/rfc/rfc9110#name-conditional-requests).
50. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
51. [OWASP MASVS — Network](https://mas.owasp.org/MASVS/05-MASVS-NETWORK/).
52. [OWASP MASVS — Authentication](https://mas.owasp.org/MASVS/04-MASVS-AUTH/).
53. [OWASP MASVS — Platform](https://mas.owasp.org/MASVS/07-MASVS-PLATFORM/).
54. [OWASP MASTG — Mobile security testing](https://mas.owasp.org/MASTG/).
55. [Google — Android testing best practices](https://developer.android.com/training/testing/fundamentals).
56. [Apple — Accessibility](https://developer.apple.com/accessibility/).

## 40. Mười hai bất biến và kết luận

**I01 — Correct classification:** Activity recreate, system process death, crash, Android force-stop và iOS user force quit là những tình huống khác nhau.

**I02 — No final-callback dependence:** onDestroy, deinit và onDisappear không được dùng làm điều kiện duy nhất để bảo toàn dữ liệu đã cam kết.

**I03 — Persistent business state:** Report body, attachments và outbox tồn tại trong durable storage, không ở singleton/SceneStorage/SavedStateHandle.

**I04 — Recoverable files:** Temp/rename/DB commit có journal/recovery để không báo attachment đã lưu khi file thiếu.

**I05 — Stable identity:** R-104 revision và P-104 operation ID không tự thay qua process restart/retry.

**I06 — Idempotent server effect:** Một logical operation tạo tối đa một kết quả nghiệp vụ dù HTTP request có thể được gửi nhiều lần.

**I07 — Honest completion:** WorkManager/BGTask accepted, bytes sent và HTTP request finished không phải canonical server ACK.

**I08 — Safe cancellation:** Cancel/timeout không được suy là backend rollback; có trạng thái REMOTE_UNKNOWN và reconciliation.

**I09 — Account fencing:** Callback A/X không chuyển thành dữ liệu hoặc quyền của B/Y sau logout/login.

**I10 — Platform-aware background:** WorkManager và BGTaskScheduler có quyền trì hoãn; background URLSession có contract riêng cho system termination và force quit.

**I11 — Verifiable test mechanics:** Nếu test không xác minh được process kill hoặc không tạo được condition, verdict là INCONCLUSIVE chứ không PASS.

**I12 — Privacy in diagnostics:** Logs/metrics đo trạng thái, operation, revision và nguyên nhân — không tiết lộ ảnh, tài liệu, vị trí, token hay nội dung khách hàng.

**Tổng kết:** Một bài kiểm thử vòng đời tốt bắt đầu bằng **bằng chứng cần bảo toàn**, sau đó mới chọn cách phá gián đoạn. Trên Android, thử cả Activity recreate, process mới và Worker stop/retry; trên iOS, thử scene transitions, BGTask expiration, background URLSession và force quit riêng. Trên cả hai nền tảng, kiểm chứng durable local store, canonical server state, idempotency và owner authorization. Nếu FieldReports hiển thị đúng bản nháp sau restart, không nhân đôi báo cáo khi response thất lạc, không lộ dữ liệu A cho B và không báo “Đã đồng bộ” trước ACK, lúc đó mới có cơ sở kết luận chiến lược kiểm thử đáp ứng mục tiêu sản phẩm.
