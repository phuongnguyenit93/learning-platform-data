# Mô phỏng mạng chậm, quyền bị từ chối và dữ liệu rỗng

Một màn hình ghi chú có thể hoạt động rất tốt khi kết nối Wi-Fi nhanh, đã được cấp quyền đầy đủ và tài khoản có sẵn 50 bản ghi. Nhưng người dùng thật mở ứng dụng lúc tàu điện đi qua vùng mất sóng; từ chối quyền camera vì không muốn chụp ảnh; hoặc đăng nhập lần đầu khi chưa có bản ghi nào. Nếu UI test chỉ kiểm đường đi “API trả 200 sau 100 ms, có dữ liệu, mọi quyền đều granted”, các màn hình quan trọng nhất khi xảy ra gián đoạn sẽ chưa được kiểm.

Bài **Mô phỏng mạng chậm, quyền bị từ chối và dữ liệu rỗng** thuộc chương **Kiểm thử giao diện** của dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS bằng SDK gốc, có lưu trữ ngoại tuyến, quyền truy cập, vòng đời và tác vụ nền. Mục tiêu không phải tạo một thiết bị lúc nào cũng chậm hay khóa quyền bằng mẹo hệ thống, mà là **tạo trạng thái có thể tái lập, kiểm cả hành vi và trải nghiệm, rồi đối chiếu với OS/hardware thật**. Không có yêu cầu bổ sung trong `SPECIAL_NOTE`.

Tình huống xuyên suốt **FieldNotes** là ứng dụng giả định cho người khảo sát: tạo ghi chú, chụp/đính ảnh, lấy vị trí theo lựa chọn và đồng bộ khi có mạng. Fixture dùng `account=test-A`, sổ `F-204`, note `NOTE-204`, thao tác `OP-204`. Các con số/thời điểm trong bài là dữ liệu học tập tự đặt, không phải SLA của Android/Apple hoặc dữ liệu người dùng thật.

> **Nguyên tắc:** UI phải cho biết **đang chờ gì, vì sao chưa thể tiếp tục, người dùng còn làm được gì và khi nào có thể thử lại**. Bằng chứng tốt là kiểm được **đúng trạng thái trung gian**, xử lý khi điều kiện thay đổi, không làm mất dữ liệu và không xin hoặc sử dụng quyền trái ý người dùng — chứ không chỉ chờ cuối cùng có một nút hiện ra.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt mạng **chậm**, **mất kết nối**, **timeout**, **máy chủ lỗi**, **mất ACK**, **băng thông thấp**, **dao động độ trễ** và các phản hồi HTTP bình thường nhưng không có dữ liệu.
2. Phân biệt các trạng thái UI `Idle`, `Loading`, `Content`, `Empty`, `Error`, `OfflineCached`, `Unauthorized` và `PermissionDenied` thay vì dồn vào một Boolean `loading`.
3. Nêu đúng semantics của **empty first load**, **empty filtered/search result**, **empty page trong pagination**, **không có cache** và **dữ liệu bị ẩn do thiếu quyền**.
4. Thiết kế test dữ liệu giả và fake repository có thể giữ request pending, trả đúng kết quả hoặc lỗi theo lệnh test.
5. Chọn host unit, Compose UI test/Espresso/UI Automator, XCTest/XCUITest và emulator/simulator/physical device theo mục tiêu chứng minh.
6. Viết Kotlin state model và UI test Compose cho loading/empty/error/content/permission denied.
7. Viết SwiftUI state model và XCTest/XCUITest cho cùng các tình huống, dùng accessibility identifiers ổn định.
8. Mô phỏng slow response và timeout trên OkHttp MockWebServer hoặc URLSession bằng stub/test transport, biết giới hạn mỗi kỹ thuật.
9. Kiểm quyền runtime với Android permission APIs, iOS Photos/Core Location/AVFoundation và phân biệt denied/restricted/limited/granted.
10. Không dựa vào một hộp thoại quyền hiện ra y hệt trên mọi phiên bản OS, hoặc vào màn hình Settings như bước cố định của mọi UI test.
11. Kiểm UI loading/progress/Retry/Cancel, trạng thái lúc người dùng rời màn hình và tính ổn định của request khi quay lại.
12. Kiểm offline-first: **lưu cục bộ** khác **đã đồng bộ lên server**, không xóa draft khi mạng yếu hoặc danh sách rỗng.
13. Kiểm a11y thông báo thay đổi trạng thái, Dynamic Type/font scale, TalkBack/VoiceOver và khả năng nhấn nút Retry không cần thị giác.
14. Xác định test oracle, fixture, đồng hồ kiểm thử và điều kiện chờ để tránh flaky tests.
15. Đưa ra ma trận hồi quy, release gates và phương án báo cáo PASS/FAIL/INCONCLUSIVE có giới hạn bằng chứng rõ.
16. Giải bài tập giả định FieldNotes, lập bảng expected state/permission/network và tự đối chiếu.

## 2. Ba tình huống nhìn giống nhau nhưng không giống nhau

| Tình huống | Hệ thống đang xảy ra điều gì? | UI đúng | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Mạng chậm** | Request còn pending, có thể trả kết quả sau | Loading/progress có ngữ nghĩa, có Cancel/Retry theo policy | Spinner vô hạn, nhấn nút nhiều lần tạo duplicate |
| **Quyền bị từ chối** | OS hoặc người dùng không cho truy cập feature nhạy cảm | Lời giải thích ngắn, fallback, mở Settings khi cần/chấp nhận | Vòng lặp yêu cầu quyền, giả granted, chặn cả app |
| **Dữ liệu rỗng hợp lệ** | Request thành công; collection thực sự không có item theo phạm vi truy vấn | Empty illustration/text và CTA có ý nghĩa | Hiển thị lỗi hoặc spinner mãi, tự xóa local cache |

Một response HTTP `200 {"items":[]}` có thể là **empty success**, còn HTTP `401` không phải empty; một callback quyền `denied` không phải network failure. UI không nên dùng một error banner chung cho ba tình huống vì hành động khắc phục khác nhau.

### 2.1. Mạng chậm không đồng nghĩa server lỗi

Độ trễ **latency** là khoảng thời gian phản hồi. Băng thông **throughput** quyết định truyền 10 MB mất bao lâu; **jitter** là sự dao động độ trễ. Một server có thể trả HTTP 200 sau 8 giây và đúng dữ liệu — test cần kiểm UI trong 8 giây đó **và** sau khi thành công. Một server trả `503` sau 80 ms lại là fast failure, không phải slow network.

### 2.2. Bị từ chối quyền không làm mất quyền lưu ghi chú

FieldNotes hỗ trợ nhập text mà không cần camera/GPS. Nếu user từ chối camera, UI vẫn phải lưu note bằng bàn phím và hiển thị tùy chọn “Đính ảnh từ bộ chọn” nếu thiết kế dùng photo picker không cần quyền thư viện rộng. Không tự gọi camera/geolocation API khi chưa có quyền phù hợp.

### 2.3. Empty không phải “không thể đọc”

- `Success(items=[])`: server đã xác nhận không có ghi chú trong phạm vi truy vấn.
- `Loading(previousData=[])`: chưa có kết quả; không được giả thành Success empty.
- `Offline(noCache)`: không đủ dữ liệu để khẳng định server rỗng.
- `Error(previousData=[])`: request thất bại; hiển thị lỗi/Retry.
- `Search(query="camera", matches=[])`: dữ liệu gốc có thể có nhưng bộ lọc không khớp.
- `PermissionDenied(location)`: một trường vị trí có thể vắng, nhưng ghi chú text vẫn có.
- `Unauthorized`: không được hé lộ tài khoản A là “không có notes” cho account B.

## 3. Tầng kiểm thử và bằng chứng của từng tầng

| Tầng | Môi trường | Kiểm được | Chưa chứng minh |
| --- | --- | --- | --- |
| **L0 — Reducer/ViewModel unit** | Kotlin/JVM, Swift XCTest | State transitions với fake responses/clock, no duplicate retry | UI thực sự đọc được/nhấn được |
| **L1 — Component UI** | Compose Test, SwiftUI/XCTest harness | Loading/empty/error/permission fallback hiển thị đúng, semantic IDs | OS permission dialog/APNs/radio |
| **L2 — OS integration** | Android Emulator, iOS Simulator | Runtime permissions, network adapter, Activity/Scene lifecycle | OEM/network carrier/hardware thật |
| **L3 — Physical E2E** | Android phone, iPhone/iPad | Real Settings/revocation, handover, latency, hardware, screen reader | Mọi thiết bị/mọi hoàn cảnh |

Một case điển hình cần **L0 + L1 + một số L2/L3**, không nhất thiết sao chép toàn bộ 100 test sang thiết bị thật. Fake repository giữ request pending là cách đúng cho snapshot/UI state; để chứng minh client socket chịu latency thực, thêm HTTP stub/server; để chứng minh đổi Wi-Fi sang 4G, cần thử thiết bị vật lý.

### 3.1. Chọn đúng công cụ cho từng câu hỏi

| Câu hỏi | Ưu tiên |
| --- | --- |
| “Khi request chưa xong, nút Save có disabled?” | Component UI + injected `Loading` |
| “Client xử lý response sau 5s đúng?” | Fake clock/repository + UI, HTTP adapter stub |
| “Request có timeout nhưng note local vẫn còn?” | ViewModel/repository + instrumented DB test |
| “Máy Android xin Camera permission, user deny?” | Android permission integration + UI Automator khi cần OS dialog |
| “iOS Photos restricted vs denied khác UI?” | Pure state tests + XCTest, physical/config nếu cần |
| “VoiceOver có đọc ‘Không có ghi chú’ và nút tạo?” | SwiftUI accessibility IDs + physical VoiceOver QA |
| “Mạng di động yếu gây reconnect?” | Device network lab/field testing |
| “App process bị kill khi user revoke one-time permission?” | Targeted Android integration/physical |

## 4. State machine UI: mô hình hóa để test được

Đề xuất màn hình danh sách ghi chú có kiểu trạng thái mô tả nội dung và hoạt động riêng:

~~~mermaid
flowchart TD
    Start["Open notes"] --> L["Loading(initial)"]
    L -->|"200 non-empty"| C["Content"]
    L -->|"200 items=[]"| E["Empty"]
    L -->|"Timeout / 500 / no network"| F["Error or OfflineCached"]
    L -->|"401 / auth revoked"| U["Unauthorized"]
    F -->|"Retry"| L
    E -->|"Create local note"| C
    C -->|"Refresh"| R["Refreshing(previous content shown)"]
    R -->|"New content"| C
    R -->|"200 empty authoritative scope"| E
    R -->|"Network error"| C
    C -->|"Camera feature tapped"| P{"Permission status"}
    P -->|"Granted"| Cam["Capture UI"]
    P -->|"Denied / restricted"| D["Camera fallback"]
~~~

### 4.1. Không dùng một enum thay toàn bộ chiều trạng thái

Màn hình có thể **vừa có dữ liệu cũ vừa đang refresh**. Một enum cứng `Loading | Content | Error` khiến mất content ngay khi pull-to-refresh, làm UI nháy trắng. Có thể thiết kế:

- `visibleNotes` — snapshot local đã được validate, account-scoped.
- `refreshStatus` — idle/inFlight/succeeded/failed.
- `isOffline` — trạng thái connectivity **quan sát**, không phải bảo đảm reachability.
- `permissionUi` — theo feature (camera/location) tách khỏi list state.
- `lastSuccessfulSyncAt` — thời điểm server ACK hoặc data verified, không dựa vào spinner kết thúc.

Tùy app có thể dùng sealed hierarchy hoặc composite state. **Chọn model khiến “mất mạng nhưng còn cache” khác “đã xác minh server không có item”**.

### 4.2. Invariants cần kiểm

1. Loading state có thông tin và không bị treo vĩnh viễn mà không có hủy/timeout/recovery policy.
2. 200 empty mới được hiển thị empty success trong đúng request scope.
3. Network error **không được xóa** local notes/draft đã lưu.
4. Retry khi request chưa xong có guard chống duplicate nếu action không idempotent.
5. Permission denied không tự chuyển thành granted bởi một network response.
6. Login account A→B: response A đến trễ không ghi vào cache UI B.
7. Khi user rời màn hình, những việc không cần nữa bị cancel; việc phải tiếp tục (outbox upload) có owner và durable state.
8. Mỗi button/empty/denied/error có accessibility label hoặc semantics đúng.
9. Khi test không có item, phải biết do fixture thật sự rỗng chứ không phải mock chưa thiết lập.
10. Không hiển thị “Đã đồng bộ” chỉ vì đã lưu note vào local DB.

## 5. Ba trục lỗi nên mô phỏng riêng

| Trục | Biến thể | Điều quan sát |
| --- | --- | --- |
| **Thời gian/mạng** | delay trước byte đầu, slow stream, timeout, disconnect, lost ACK | Loading, responsiveness, cancellation, retry |
| **Quyền truy cập** | not asked, denied, blocked/restricted, partial grant, revoked while running | Permission rationale, fallback, privacy |
| **Dữ liệu** | empty first page, empty filtered list, no cache, empty search, empty next page, stale cache | Empty copy/CTA, no destructive mutations |

Tích Descartes ba trục có thể tạo rất nhiều tổ hợp; dùng **risk-based combinations** thay vì 10×10×10 test trên mọi device. Tuy vậy các tình huống critical như **slow request + logout + response arrives**, **denied camera + save text**, **offline/no cache + empty UI copy**, và **stale cache + server returns empty** cần viết rõ, không chỉ rely pairwise.

## 6. Case fixture FieldNotes có thể tự giải

Dữ liệu baseline giả định:

~~~yaml
account: test-A
notebook_id: F-204
note_id: NOTE-204
operation_id: OP-204
local_draft:
  body: "Kiểm tra khu vực A"
  persisted: true
server_baseline:
  items:
    - id: NOTE-204
      body: "Kiểm tra khu vực A"
      revision: 17
network_scenarios:
  slow_success:
    response_delay_ms: 8000
    http_status: 200
    items: [NOTE-204]
  empty_success:
    response_delay_ms: 20
    http_status: 200
    items: []
  fast_error:
    response_delay_ms: 50
    http_status: 503
permissions:
  camera: denied
  location: notDetermined
  photos: limited_or_unsupported_per_platform
~~~

Các nhánh `slow_success`, `empty_success`, `fast_error` là **ba test cases độc lập bắt đầu từ một fixture sạch**; không lấy “8 giây rồi 20 ms rồi 50 ms” làm lịch sử nối tiếp. `camera:denied` là trạng thái fake UI ở unit/component tests; kiểm OS thực cần setup permission state trong AVD/Simulator/device và xác định API/OS target.

### 6.1. Điều không được phép suy từ fixture

- `response_delay_ms: 8000` là delay **do test điều khiển**, không phải mức p95 người dùng.
- `items: []` từ server là empty hợp lệ **chỉ khi account/notebook/query scope khớp** và parse thành công.
- `camera: denied` không có nghĩa app được phép mở OS Settings tự động hoặc tự chụp ảnh thay user.
- `photos: limited` thuộc mô hình Photos của iOS và quyền truy cập từng phần; Android có những lựa chọn quyền/picker khác, không áp một enum chung một cách mù quáng.
- `local_draft.persisted=true` không có nghĩa backend đã nhận operation.

## 7. Mạng chậm: sáu dạng giả lập và cách chọn

| Dạng | Cách tạo | Kiểm được |
| --- | --- | --- |
| **Giữ response pending** | Fake repository với gate `CompletableDeferred`/continuation | Loading UI, Cancel, Retry buttons |
| **Delay header/first byte** | Stub HTTP server đặt body/header delay | HTTP timeout, spinner, state recovery |
| **Throttle body** | HTTP stub giới hạn bytes/giây | Progress indicator, streaming decode, large download |
| **Jitter/loss** | Proxy/network conditioner có cấu hình | Retry/backoff và timeouts trong môi trường socket |
| **Mất mạng** | Adapter fake network state/AVD network toggle | Offline UX, queued writes, reconnect |
| **Handover thực** | Device thật đổi Wi-Fi/cellular | OS scheduling, sockets, carrier behavior |

### 7.1. Vì sao không dùng `Thread.sleep(8000)` trong mọi UI test?

- Chậm bộ CI dù chỉ muốn assert spinner.
- Không đáng tin trên máy CI quá tải.
- Không phân biệt timeouts, network loss, server error.
- Khi test cần **đúng lúc Loading** sẽ dễ race: backend giả có thể trả trước khi assertion.
- Có thể block test thread/main thread tùy triển khai; một UI bị freeze là bug nhưng `sleep` trong test che mất nguyên nhân.

Tốt hơn: **state injection** để test UI trình bày; **controllable gate** để test chuyển trạng thái; **network stub** cho HTTP behavior; **device lab/field** cho thực tế.

### 7.2. Mô phỏng mạng chậm không được làm UI block

Request/parse/DB I/O không chạy trên Android main thread hoặc iOS MainActor để chờ 8 giây. Kiểm touch targets còn responsive, back/cancel hoạt động, typing không bị treo và loading indicator có ngữ nghĩa cho người dùng. Test chậm thực tế phải đo responsiveness chứ không chỉ cuối cùng có data.

## 8. Quyền bị từ chối là tập trạng thái, không phải một Boolean

| Mô hình | Trạng thái cần phân biệt | Chú ý |
| --- | --- | --- |
| Android runtime permission | Not requested, granted, denied, denied with rationale, repeated denial, one-time grant, auto-reset | Kiểm `checkSelfPermission` mỗi lần cần truy cập |
| Android media/photo | Photo Picker, Selected Photos Access khi áp dụng, broad media permission | Nếu picker đáp ứng được, tránh xin quyền rộng |
| Android location | Precise vs approximate, foreground vs background, disabled provider | Denied permission và location disabled không cùng việc |
| iOS Photos | `notDetermined`, `denied`, `restricted`, `authorized`, `limited` | Limited không đồng nghĩa denied |
| iOS Core Location | `notDetermined`, `denied`, `restricted`, `authorizedWhenInUse`, `authorizedAlways` | Có reduced accuracy / Location Services global |
| iOS camera/mic | `AVAuthorizationStatus` như notDetermined/denied/restricted/authorized | Tách camera vs microphone |
| System picker | User canceled/no selection | Không nhất thiết là OS permission denied |

### 8.1. Chọn permission theo thao tác người dùng

- User muốn viết ghi chú: **không** yêu cầu camera/location ngay khi mở app.
- User nhấn “Chụp ảnh”: kiểm camera permission, giải thích ngắn, request khi cần.
- User chọn ảnh qua system photo picker: theo API hiện hành có thể không cần broad photo-library permission; không hiện màn hình “Cấp quyền thư viện” vô cớ.
- User chọn “Gắn vị trí”: kiểm location level phù hợp, cho phép không gắn hoặc nhập thủ công khi sản phẩm chấp nhận.
- User từ chối: tôn trọng, không block thao tác text.

### 8.2. Đừng ép quyền bằng cách giả “Granted” trong production

Fake permissions chỉ xuất hiện trong dependency injection/test harness của test build. Runtime phải dựa permission API của OS trước khi truy cập sensor/file protected. UI test ép fake “authorized” không chứng minh Android `CameraManager` hoặc iOS `AVCaptureDevice` được quyền; cần một số integration tests với trạng thái OS thật.

Nguồn: [Android — Request app permissions](https://developer.android.com/training/permissions/requesting), [Apple — PHAuthorizationStatus](https://developer.apple.com/documentation/photos/phauthorizationstatus), [Apple — CLAuthorizationStatus](https://developer.apple.com/documentation/corelocation/clauthorizationstatus).

## 9. Tiêu chí chấp nhận UI: nhìn thấy, hiểu được, hành động được

Trước khi viết test, định nghĩa một **acceptance contract** cho từng trạng thái.

| Trạng thái | Nội dung phải thấy | Hành động hợp lệ | Bằng chứng phụ |
| --- | --- | --- | --- |
| Loading initial | Tiêu đề và “Đang tải ghi chú” | Back/cancel nếu thiết kế hỗ trợ | Không hiển thị empty giả |
| Loading slow ≥ ngưỡng UX | Loading liên tục hoặc skeleton/progress | Hủy/tiếp tục; không gửi request kép | UI vẫn responsive |
| Success có notes | Danh sách note đúng account | Mở, sửa, refresh | Không duplicate items |
| Success empty first load | “Chưa có ghi chú” + “Tạo ghi chú” | Tạo local note | Không có error banner |
| Empty search | “Không có kết quả cho ...” + clear search | Xóa từ khóa | Không xóa toàn bộ cache |
| Offline có cache | Notes cũ và “Chưa cập nhật” | Duyệt offline, thử lại | Không báo “đã đồng bộ” |
| Offline không cache | “Không thể tải khi ngoại tuyến” | Retry khi có mạng | Không giả là server empty |
| Error 503/timeout | Thông báo lỗi ngắn + Retry | Retry/back | Không để spinner mãi |
| Unauthorized | Reauth có scope | Đăng nhập lại | Không tự chuyển account |
| Camera denied | “Chưa thể chụp ảnh” + fallback | Gõ note, dùng picker/Settings theo policy | Không gọi camera API |
| Location denied | “Không gắn vị trí” + tiếp tục | Nhập vị trí thủ công nếu có | Không gắn tọa độ giả |
| Photo limited iOS | “Chỉ một số ảnh được chia sẻ” khi relevant | Chọn ảnh khác | Không dán nhãn denied |
| Permission restricted | Lý do hệ thống hạn chế và fallback | Không spam system prompt | Không hứa người dùng tự grant ngay |

### 9.1. Bốn lớp assertion

- **State:** `Loading`/`Empty`/`Error` xuất hiện theo kết quả dữ liệu thật; không phải widget có thể hiện ngẫu nhiên.
- **Action:** Retry, Cancel, Create, Settings fallback thực sự gọi đúng callback, không phải button decoration.
- **Privacy/integrity:** Không chụp ảnh khi denied, không xóa bản nháp khi timeout hoặc empty search.
- **Accessibility:** Có label, role, focus order, trạng thái được thông báo hợp lý, thao tác chính vẫn dùng được với TalkBack/VoiceOver.

### 9.2. Text thông báo phải trung thực

“Không có ghi chú” chỉ hợp lý khi app có bằng chứng dữ liệu rỗng ở query scope. “Chưa thể cập nhật” hợp lý với cache cũ/timeout. “Không có Internet” không hợp lý nếu máy có mạng nhưng server trả 503; khi cần, hiển thị “Không thể kết nối dịch vụ” thay vì suy đoán radio.

## 10. Kotlin: mô hình ViewModel/presenter có thể bị điều khiển

Ví dụ Android sau dùng `StateFlow` và `CoroutineScope` được inject để **không phụ thuộc Activity trong unit test**. Có thể đặt trong một file Kotlin với thư viện kotlinx-coroutines; `fun interface` hỗ trợ method `suspend` với version Kotlin tương thích.

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlin.coroutines.coroutineContext

data class NotePreview(
    val id: String,
    val title: String
)

enum class LoadProblem {
    OFFLINE,
    TIMEOUT,
    SERVER,
    UNAUTHORIZED
}

sealed interface FetchNotes {
    data class Ok(val notes: List<NotePreview>) : FetchNotes
    data class Failed(val reason: LoadProblem) : FetchNotes
}

fun interface NotesRepository {
    suspend fun fetch(): FetchNotes
}

sealed interface NotesScreenState {
    data object Loading : NotesScreenState
    data object Empty : NotesScreenState
    data class Content(
        val notes: List<NotePreview>,
        val refreshing: Boolean = false,
        val warning: LoadProblem? = null
    ) : NotesScreenState

    data class Failure(val reason: LoadProblem) :
        NotesScreenState
}

class NotesPresenter(
    private val scope: CoroutineScope,
    private val repository: NotesRepository
) {
    private val mutableState =
        MutableStateFlow<NotesScreenState>(
            NotesScreenState.Loading
        )

    val state: StateFlow<NotesScreenState> =
        mutableState

    private var currentJob: Job? = null
    private var generation: Long = 0

    fun refresh() {
        val ticket = ++generation
        currentJob?.cancel()

        // Old local/validated data stays on screen
        // while network refresh is pending.
        val prior = (mutableState.value
            as? NotesScreenState.Content)?.notes
            .orEmpty()

        mutableState.value = if (prior.isEmpty()) {
            NotesScreenState.Loading
        } else {
            NotesScreenState.Content(
                notes = prior,
                refreshing = true
            )
        }

        currentJob = scope.launch {
            try {
                val outcome = repository.fetch()
                coroutineContext.ensureActive()

                // A canceled/stale request must not
                // overwrite a newer screen generation.
                if (ticket != generation) return@launch

                mutableState.value = when (outcome) {
                    is FetchNotes.Ok ->
                        if (outcome.notes.isEmpty()) {
                            NotesScreenState.Empty
                        } else {
                            NotesScreenState.Content(
                                notes = outcome.notes
                            )
                        }

                    is FetchNotes.Failed ->
                        if (prior.isNotEmpty()) {
                            NotesScreenState.Content(
                                notes = prior,
                                warning = outcome.reason
                            )
                        } else {
                            NotesScreenState.Failure(
                                outcome.reason
                            )
                        }
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (other: Exception) {
                if (ticket != generation) return@launch
                mutableState.value =
                    if (prior.isNotEmpty()) {
                        NotesScreenState.Content(
                            notes = prior,
                            warning = LoadProblem.SERVER
                        )
                    } else {
                        NotesScreenState.Failure(
                            LoadProblem.SERVER
                        )
                    }
            }
        }
    }

    fun stop() {
        generation++
        currentJob?.cancel()
    }
}
~~~

### 10.1. Giới hạn của presenter minh họa

Đoạn mã chỉ xử lý **một danh sách và cache trong RAM của presenter**; production repository phải lấy cache từ DB đã persist và gắn theo account scope. `stop()` hủy request UI không đồng nghĩa hủy durable outbox upload. `refresh()` đang chuyển sang `Empty` khi server trả empty; trong một ứng dụng offline-first cần biết đó là **danh sách đầy đủ có thẩm quyền** hay chỉ là empty page/filtered query trước khi quyết định local deletion. Bài dùng repository return đã được kiểm schema và scope theo giả định.

Nếu user đổi account khi request đang chạy, ngoài ticket còn cần `accountId/sessionGeneration` guard ở repository **trước khi commit DB**. UI generation guard chỉ tránh hiện sai trong screen này, không thay backend authorization.

### 10.2. Error không phải cùng một category

`OFFLINE`/`TIMEOUT`/`SERVER`/`UNAUTHORIZED` cho UI copy và action khác nhau. Trong production nên map 401/403/409/429 với policy riêng; ví dụ tập trung vào slow/error/empty. Đừng catch mọi Exception thành “Không có mạng”; một JSON contract violation và TLS error phải có telemetry/triage khác.

## 11. Kotlin unit tests: giữ request pending bằng một cổng điều khiển

L0 test dùng `kotlinx-coroutines-test`, `CompletableDeferred`. Test không cần chờ **8 giây thật** để chứng minh một spinner đang hiển thị.

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NotesPresenterTest {

    @Test
    fun requestStaysLoadingUntilFakeIsReleased() =
        runTest {
            val gate = CompletableDeferred<FetchNotes>()
            val repo = NotesRepository {
                gate.await()
            }
            val presenter = NotesPresenter(this, repo)

            presenter.refresh()
            runCurrent()
            assertEquals(
                NotesScreenState.Loading,
                presenter.state.value
            )

            gate.complete(
                FetchNotes.Ok(
                    listOf(
                        NotePreview(
                            "NOTE-204",
                            "Kiểm tra khu vực A"
                        )
                    )
                )
            )
            runCurrent()

            assertTrue(
                presenter.state.value
                    is NotesScreenState.Content
            )
            assertEquals(
                1,
                (presenter.state.value
                    as NotesScreenState.Content)
                    .notes.size
            )
        }

    @Test
    fun successfulEmptyIsNotError() = runTest {
        val presenter = NotesPresenter(
            this,
            NotesRepository {
                FetchNotes.Ok(emptyList())
            }
        )
        presenter.refresh()
        runCurrent()
        assertEquals(
            NotesScreenState.Empty,
            presenter.state.value
        )
    }

    @Test
    fun failedRequestWithNoCacheIsError() =
        runTest {
            val presenter = NotesPresenter(
                this,
                NotesRepository {
                    FetchNotes.Failed(
                        LoadProblem.TIMEOUT
                    )
                }
            )
            presenter.refresh()
            runCurrent()
            assertEquals(
                NotesScreenState.Failure(
                    LoadProblem.TIMEOUT
                ),
                presenter.state.value
            )
        }

    @Test
    fun refreshFailureDoesNotEraseOldNotes() =
        runTest {
            var calls = 0
            val repo = NotesRepository {
                if (++calls == 1) {
                    FetchNotes.Ok(
                        listOf(
                            NotePreview(
                                "NOTE-204",
                                "Đã lưu"
                            )
                        )
                    )
                } else {
                    FetchNotes.Failed(
                        LoadProblem.OFFLINE
                    )
                }
            }
            val presenter = NotesPresenter(this, repo)

            presenter.refresh()
            runCurrent()
            presenter.refresh()
            runCurrent()

            val state = presenter.state.value
                as NotesScreenState.Content
            assertEquals("NOTE-204", state.notes[0].id)
            assertEquals(
                LoadProblem.OFFLINE,
                state.warning
            )
        }
}
~~~

Đây là **test domain/presenter**, không chứng minh Text/Buttons đã được Compose render hoặc server/client HTTP thật có delay. Thêm UI tests và HTTP adapter tests ở các mục tiếp theo.

### 11.1. Khi fake là `CompletableDeferred`, nhớ hoàn thành hoặc hủy

Nếu fake gate không bao giờ được release, một scope còn job pending có thể làm `runTest` chờ tới timeout test. Đặt `gate.complete(...)` đúng nhánh, hoặc hủy `presenter.stop()`/test scope trong cleanup. Với kịch bản “pending mãi”, dùng backgroundScope/test harness thích hợp thay vì để test treo vô hạn.

## 12. Compose UI component: Loading, Empty, Failure và Content

Đây là một UI tối giản với các vùng testable. Dùng `testTag` như **định danh test ổn định**, đồng thời có Text/role/semantics để người dùng và công cụ accessibility hiểu.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun NotesScreen(
    state: NotesScreenState,
    onRetry: () -> Unit,
    onCreate: () -> Unit
) {
    Column {
        Text("FieldNotes")
        Spacer(Modifier.height(12.dp))

        when (state) {
            NotesScreenState.Loading -> {
                CircularProgressIndicator(
                    modifier = Modifier.testTag(
                        "notes_loading"
                    )
                )
                Text(
                    "Đang tải ghi chú",
                    modifier = Modifier.semantics {
                        liveRegion = LiveRegionMode.Polite
                    }
                )
            }

            NotesScreenState.Empty -> {
                Text(
                    "Chưa có ghi chú",
                    modifier = Modifier.testTag(
                        "notes_empty"
                    )
                )
                Button(
                    onClick = onCreate,
                    modifier = Modifier.testTag(
                        "create_note"
                    )
                ) {
                    Text("Tạo ghi chú")
                }
            }

            is NotesScreenState.Failure -> {
                Text(
                    when (state.reason) {
                        LoadProblem.OFFLINE ->
                            "Không thể tải khi ngoại tuyến"
                        LoadProblem.TIMEOUT ->
                            "Kết nối quá lâu, hãy thử lại"
                        LoadProblem.SERVER ->
                            "Dịch vụ tạm thời không sẵn sàng"
                        LoadProblem.UNAUTHORIZED ->
                            "Cần đăng nhập lại"
                    },
                    modifier = Modifier.testTag(
                        "notes_error"
                    )
                )
                Button(
                    onClick = onRetry,
                    modifier = Modifier.testTag(
                        "retry_notes"
                    )
                ) {
                    Text("Thử lại")
                }
            }

            is NotesScreenState.Content -> {
                if (state.refreshing) {
                    Text(
                        "Đang cập nhật",
                        modifier = Modifier.testTag(
                            "notes_refreshing"
                        )
                    )
                }
                if (state.warning != null) {
                    Text(
                        "Chưa thể cập nhật, đang hiển thị bản lưu",
                        modifier = Modifier.testTag(
                            "cache_warning"
                        )
                    )
                }
                state.notes.forEach { note ->
                    Text(
                        note.title,
                        modifier = Modifier.testTag(
                            "note_" + note.id
                        )
                    )
                }
            }
        }
    }
}
~~~

**Sườn UI học tập:** chưa có navigation, long-list virtualization, theming, clickable note item, layout adaptive hay auth CTA riêng. Đừng coi TestTag thay cho accessibility label; text của app cần localization. Với content dài nhiều notes dùng `LazyColumn`; UI rỗng cần CTA và feedback theo product.

### 12.1. Trạng thái Empty phải có hành động

Nút `Tạo ghi chú` cần callback thật và có thể hoạt động offline nếu sản phẩm cho phép. Nếu chỉ render empty illustration mà không có đường tạo/import/clear-filter, UI có thể “pass snapshot” nhưng không hoàn thành tác vụ của người dùng.

### 12.2. Cảnh báo cache phải khác spinner

Khi có note đã lưu và đang refresh, giữ note hiện tại, đặt progress nhỏ; nếu refresh fail, hiện “Chưa thể cập nhật” và cho retry. Không xóa content rồi nháy empty giữa mỗi request.

## 13. Compose UI tests với trạng thái được inject

Tài liệu Compose hiện có **testing environment APIs v2**; import ví dụ dưới đây dùng namespace `androidx.compose.ui.test.junit4.v2` cho dependency phù hợp. Dự án còn dùng v1 phải kiểm migration guide, không trộn coroutine scheduler giữa `runTest` và Compose rule mà không đồng bộ.

~~~kotlin
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NotesScreenComposeTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun loadingThenEmptyShowsCreateCTA() {
        val state = mutableStateOf<NotesScreenState>(
            NotesScreenState.Loading
        )
        var created = 0

        rule.setContent {
            NotesScreen(
                state = state.value,
                onRetry = {},
                onCreate = { created++ }
            )
        }

        rule.onNodeWithTag("notes_loading")
            .assertIsDisplayed()
        rule.onNodeWithTag("notes_empty")
            .assertDoesNotExist()

        rule.runOnIdle {
            state.value = NotesScreenState.Empty
        }
        rule.onNodeWithTag("notes_empty")
            .assertIsDisplayed()
        rule.onNodeWithTag("create_note")
            .performClick()
        rule.runOnIdle {
            assertEquals(1, created)
        }
    }

    @Test
    fun timeoutShowsRetryNotEmpty() {
        val state =
            NotesScreenState.Failure(
                LoadProblem.TIMEOUT
            )
        var retries = 0
        rule.setContent {
            NotesScreen(
                state = state,
                onRetry = { retries++ },
                onCreate = {}
            )
        }
        rule.onNodeWithTag("notes_error")
            .assertIsDisplayed()
        rule.onNodeWithTag("notes_empty")
            .assertDoesNotExist()
        rule.onNodeWithTag("retry_notes")
            .performClick()
        rule.runOnIdle {
            assertEquals(1, retries)
        }
    }

    @Test
    fun cachedContentVisibleAfterOfflineError() {
        rule.setContent {
            NotesScreen(
                state = NotesScreenState.Content(
                    notes = listOf(
                        NotePreview(
                            "NOTE-204", "Đã lưu"
                        )
                    ),
                    warning = LoadProblem.OFFLINE
                ),
                onRetry = {},
                onCreate = {}
            )
        }
        rule.onNodeWithTag("note_NOTE-204")
            .assertIsDisplayed()
        rule.onNodeWithTag("cache_warning")
            .assertIsDisplayed()
    }
}
~~~

**Đây là component tests trên Compose test environment**, không nhất thiết mở Activity thật hoặc chờ mạng 8 giây. Tác dụng: xác minh UI mapping và callbacks. Cần bổ sung test của presenter/repository và vài full-screen/instrumented tests để chứng minh dây nối.

Nguồn: [Compose testing v2 migration](https://developer.android.com/develop/ui/compose/testing/migrate-v2), [Compose synchronization](https://developer.android.com/develop/ui/compose/testing/synchronization).

## 14. Đồng hồ Compose và công việc mạng không dùng cùng nguồn thời gian

Compose test rule có thể advance **virtual frame clock** để chạy recomposition/animation nhanh, nhưng một socket đang đợi server hoặc một coroutine nằm trên dispatcher khác không tự hoàn tất vì `mainClock.advanceTimeBy`.

- Dùng `runComposeUiTest`/rules theo version đã pin để đồng bộ composition và test coroutine scheduler.
- Dùng `waitForIdle()` khi UI có thể đạt idle; không đặt idling resource “busy suốt khi loading” rồi mong assert loading chạy được.
- Với công việc bên ngoài Compose (network/db), dùng `waitUntil(timeoutMs)` theo điều kiện observable hoặc fake repository/test dispatcher.
- Với animation/skeleton, có thể tắt `mainClock.autoAdvance` và đi từng frame; tránh đụng vào semantics query giữa các bước không rõ idle.
- Đừng thêm `Thread.sleep` để che lỗi đồng bộ; nó làm CI chậm và vẫn flaky.

### 14.1. Đặc biệt: đừng để test Loading bị chờ tới completion

Nếu test harness register một `IdlingResource` đánh “busy” chừng nào request còn pending, lệnh `onNodeWithTag("notes_loading")` có thể chờ idle đến timeout thay vì nhìn thấy trạng thái trung gian. Với component test cần quan sát Loading, inject state trực tiếp như mục 13; với transition test, kiểm soát gate/scheduler và chỉ release sau assertion, tránh cấu hình test tự khóa.

### 14.2. Test màn hình không chỉ test đồng hồ

Loading có thể chỉ tồn tại 1 frame khi cache nóng; không phải lúc nào cũng cần spinner nếu phản hồi đủ nhanh. Nếu UX dùng ngưỡng trì hoãn spinner 200 ms để tránh nháy, inject fake clock và kiểm trước/sau ngưỡng; **200 ms là chính sách UI nội bộ** do team định nghĩa, không phải yêu cầu Android.

## 15. Android HTTP integration: MockWebServer tạo slow network có kiểm soát

Ở tầng adapter, dùng OkHttp `MockWebServer`, ví dụ **API style OkHttp 4.x**. OkHttp 5.x có package/module `mockwebserver3` và signatures khác; phải pin dependency khi dùng, không trộn imports.

~~~kotlin
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Test
import java.util.concurrent.TimeUnit

class SlowHttpTest {
    @Test
    fun delayedHeadersStillReturnValidData() {
        MockWebServer().use { server ->
            server.start()
            server.enqueue(
                MockResponse()
                    .setResponseCode(200)
                    .setHeader(
                        "Content-Type", "application/json"
                    )
                    .setHeadersDelay(
                        1200, TimeUnit.MILLISECONDS
                    )
                    .setBody(
                        """{"items":[{"id":"NOTE-204"}]}"""
                    )
            )

            val client = OkHttpClient.Builder()
                .callTimeout(5, TimeUnit.SECONDS)
                .build()
            val req = Request.Builder()
                .url(server.url("/v1/notes"))
                .get()
                .build()

            client.newCall(req).execute().use { response ->
                assertEquals(200, response.code)
                val body = response.body?.string()
                require(body?.contains("NOTE-204") == true)
            }
        }
    }
}
~~~

**Đây là một network adapter test**: có socket localhost và delay header 1.200 ms thật; nó không kiểm Compose spinner hoặc mạng di động thật, và làm CI chậm hơn component tests. Dùng vài ca integration cần thiết, để phần lớn các ca UI chạy bằng fake gate.

### 15.1. Throttle payload và mất kết nối

Với style OkHttp 4.x, `MockResponse.throttleBody(bytesPerPeriod, period, unit)` giúp mô phỏng dữ liệu đến chậm; `SocketPolicy` có các chế độ disconnect/failure. Test điều gì xảy ra khi header đến rồi mà body chưa đủ JSON, khi timeout giữa file upload hoặc khi server đã commit nhưng ACK mất. **Không dùng một fixed delay để giả cả latency, throughput, jitter và packet loss.**

### 15.2. Cancellation và retry

Khi user rời screen, app phải quyết định request fetch nào hủy được; một upload outbox có thể tiếp tục riêng. Test late response sau cancel không overwrite màn hình mới, Retry không gọi hai mutation nếu request trước có thể đã commit. Với `POST/PATCH` dùng idempotency key nếu backend hỗ trợ; không tạo operation ID mới mỗi lần user nhấn Retry.

## 16. Android quyền bị từ chối: state API và OS dialog

Phân hai lớp:

1. **Component UI test** inject `Denied`/`NeedsRationale` và assert fallback.
2. **Instrumented/system UI test** thao tác permission thực theo API level và thiết bị, assert callback/status thực rồi UI phản ứng.

Trên Android có thể dùng `ContextCompat.checkSelfPermission`, `ActivityResultContracts.RequestPermission` và `ActivityCompat.shouldShowRequestPermissionRationale`. Giá trị `shouldShowRequestPermissionRationale=false` **không đủ** để kết luận “deny permanently”: nó cũng có thể xuất hiện khi chưa từng hỏi, khi policy/OS thay đổi hoặc các tình huống khác. Cần theo dõi attempt/history bằng state thật và vẫn check quyền ở thời điểm sử dụng.

### 16.1. Adapter quyền mẫu

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

fun hasCameraPermission(context: Context): Boolean =
    ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED
~~~

Ví dụ này chỉ đọc permission; để xin quyền dùng Activity Result API từ Activity/Fragment/Compose integration và test callback. **Không request khi app startup nếu user chưa chọn tính năng**, và đừng gọi camera API khi kết quả `false`.

### 16.2. Màn hình fallback khi bị từ chối

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.foundation.layout.Column
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun CameraDenied(
    onPickExistingImage: () -> Unit,
    onOpenSettings: () -> Unit
) {
    Column {
        Text(
            "Chưa có quyền dùng camera. Bạn vẫn có thể viết ghi chú.",
            modifier = Modifier.testTag(
                "camera_denied_message"
            )
        )
        Button(
            onClick = onPickExistingImage,
            modifier = Modifier.testTag(
                "pick_image"
            )
        ) {
            Text("Chọn ảnh có sẵn")
        }
        Button(
            onClick = onOpenSettings,
            modifier = Modifier.testTag(
                "camera_settings"
            )
        ) {
            Text("Mở cài đặt quyền")
        }
    }
}
~~~

**Lưu ý về photo picker:** nút chọn ảnh nên mở system picker phù hợp (Android Photo Picker khi có), không đòi broad storage/media permission không cần thiết. Nút Settings chỉ xuất hiện theo UX policy khi người dùng thực sự cần thay đổi quyền; callback mở Settings phải xử lý Activity/lifecycle và kiểm lại permission ở `onResume`.

### 16.3. Những ca Android cần kiểm thật

- Deny lần đầu, UI vẫn dùng được cho text.
- Deny lặp lại, system có thể không hiện dialog nữa; app hiển thị rationale/Settings một cách có ý nghĩa.
- One-time grant Camera/Location/Microphone trên Android version hỗ trợ; revoke khi app ở background có thể gây process termination — state/local draft phải phục hồi.
- Approximate location được cấp thay precise; app không hứa độ chính xác không được phép.
- Permission auto-reset cho app không dùng lâu; lần mở lại kiểm permission hiện tại.
- User đổi quyền trong Settings giữa lúc app background; foreground phải đọc lại.
- Photo Picker cancel không phải `CAMERA_DENIED`.
- Nếu chỉ cần chụp ảnh qua camera Intent/system surface, permission requirements có thể khác với app tự truy cập CameraX/Camera2; chọn test đúng API đã dùng.

Nguồn: [Android request runtime permissions](https://developer.android.com/training/permissions/requesting), [Android Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker), [Compose permission best practices](https://developer.android.com/training/permissions/usage-notes).

## 17. Android OS permission tests: setup trạng thái và quan sát thật

Dùng một test case độc lập cho từng trạng thái quyền thay vì trông đợi các test chạy theo thứ tự “first denied → second denied → settings”. Hộp thoại hệ thống có thể không xuất hiện nếu trước đó đã chọn deny/one-time hoặc OS/MDM/target SDK thay đổi.

### 17.1. Hai cơ chế setup khác nhau

- **State-driven component test:** inject `CameraPermission.Denied` để test UI copy/CTA. Không chạm hệ thống quyền thật.
- **OS permission integration:** bắt đầu bằng clean install/test profile hoặc reset quyền của package, đi qua `ActivityResultContracts.RequestPermission`, quan sát `PackageManager` và state từ callback.

Một lệnh ADB minh họa để thay đổi runtime permission đã khai báo trong manifest, **không thực thi trong bài**:

~~~bash
# Example only. Use a dedicated emulator/test app.
adb shell pm revoke com.example.fieldnotes android.permission.CAMERA

# Check using the app's ContextCompat.checkSelfPermission
# and an instrumented assertion after state change.
~~~

`pm revoke` không bảo đảm “first prompt” giống fresh install vì OS lưu flags/lịch sử denial, policy và package state. Trường hợp cần kiểm dialog lần đầu phải dùng test setup chuyên biệt, clean app data/package permission state và kiểm API level. Đừng chạy ADB reset trên thiết bị chứa dữ liệu người dùng thật.

### 17.2. Khi cần thao tác UI hệ thống

Compose testing APIs/ Espresso giỏi UI **nằm trong app**; permission dialog và Settings thuộc UI của hệ thống nên khi cần automation cross-app dùng **UI Automator**. Các text như “Allow”, “Only this time”, “Don't allow”, “While using the app” thay đổi theo OS/locale/OEM. Ưu tiên selector dựa resource IDs hoặc framework có hỗ trợ, có fallback theo platform version và tách test platform-specific. Không để 50 business UI tests đều phụ thuộc nhấn “Allow” trong dialog OS.

### 17.3. Android 12+ approximate location

Nếu user chỉ cấp approximate, app phải hoạt động với độ chính xác hạn chế và không tuyên bố có GPS chính xác. Test fake `coarse location` ở domain, instrumented test có actual grant state phù hợp, physical device cho mức accuracy thật. UI có thể ghi “Vị trí gần đúng” và cho chỉnh lại thủ công.

### 17.4. One-time access và process termination

Theo Android permission docs, khi user revoke one-time permission trong một số trường hợp, OS có thể **terminate app process**. Test camera/location task cần persist draft trước khi mở sensor, xử lý callback thất bại và phục hồi sau relaunch; đừng chỉ assert một toast trong process cũ. Nếu app không cần camera nữa, ngừng truy cập và không tiếp tục background acquisition.

## 18. iOS: ViewModel state machine với fake request có thể giải phóng

SwiftUI tương đương cần state **ObservableObject/@Published** hoặc Observation theo phiên bản iOS được hỗ trợ; ví dụ dùng `ObservableObject`, có actor confinement `@MainActor` và `Task` hủy request cũ.

~~~swift
import Foundation
import SwiftUI

struct NoteRow: Identifiable, Equatable, Sendable {
    let id: String
    let title: String
}

enum ListIssue: Equatable, Sendable {
    case offline, timeout, server, unauthorized
}

enum NotesPhase: Equatable {
    case loading
    case empty
    case content(
        [NoteRow],
        refreshing: Bool,
        warning: ListIssue?
    )
    case failed(ListIssue)
}

@MainActor
final class NotesViewModel: ObservableObject {
    @Published private(set) var phase: NotesPhase =
        .loading

    private let fetch:
        () async throws -> [NoteRow]
    private var task: Task<Void, Never>?
    private var generation = 0

    init(
        fetch: @escaping () async throws -> [NoteRow]
    ) {
        self.fetch = fetch
    }

    @discardableResult
    func reload() -> Task<Void, Never> {
        generation += 1
        let ticket = generation
        task?.cancel()

        let previous: [NoteRow]
        if case let .content(rows, _, _) = phase {
            previous = rows
        } else {
            previous = []
        }

        phase = previous.isEmpty
            ? .loading
            : .content(
                previous,
                refreshing: true,
                warning: nil
            )

        let newTask = Task {
            do {
                let rows = try await fetch()
                guard !Task.isCancelled,
                      ticket == generation
                else {
                    return
                }
                phase = rows.isEmpty
                    ? .empty
                    : .content(
                        rows,
                        refreshing: false,
                        warning: nil
                    )
            } catch is CancellationError {
                return
            } catch {
                guard !Task.isCancelled,
                      ticket == generation
                else {
                    return
                }
                let error: ListIssue =
                    (error as? URLError)?.code ==
                        .timedOut
                    ? .timeout
                    : .server

                phase = previous.isEmpty
                    ? .failed(error)
                    : .content(
                        previous,
                        refreshing: false,
                        warning: error
                    )
            }
        }

        task = newTask
        return newTask
    }

    func stop() {
        generation += 1
        task?.cancel()
    }
}
~~~

**Giới hạn:** lớp học thuật chưa phân biệt mọi `URLError` (offline, DNS, TLS), 401/403, DB transactions, account generation hoặc request size. Nó giữ previous data trong RAM; một app offline-first phải có local repository đã persist, cache scope và refresh policy. Swift concurrency strict `Sendable` có thể cần khai báo protocol/closure actor isolation theo compiler/target thực; pin Xcode/Swift version khi build.

### 18.1. Không thao tác actor UI từ network callback không đồng bộ

`@MainActor` bảo vệ cập nhật `phase`; nếu callback từ `URLSession`/delegate chạy ở luồng khác, chuyển về MainActor một cách explicit. Đừng gọi blocking `Data(contentsOf:)` cho URL mạng trong `body` SwiftUI hoặc MainActor để giả request chậm.

## 19. iOS XCTest: actor gate thay cho sleep

Một actor test nhỏ giữ fetch pending đến khi test gọi release:

~~~swift
import XCTest
import Foundation

actor NotesGate {
    private var waiter:
        CheckedContinuation<[NoteRow], Never>?
    private var ready: [NoteRow]?

    func fetch() async -> [NoteRow] {
        if let ready {
            self.ready = nil
            return ready
        }
        return await withCheckedContinuation {
            continuation in
            waiter = continuation
        }
    }

    func release(_ rows: [NoteRow]) {
        if let waiter {
            self.waiter = nil
            waiter.resume(returning: rows)
        } else {
            ready = rows
        }
    }
}

final class NotesViewModelTests: XCTestCase {
    @MainActor
    func testLoadingThenSuccess() async {
        let gate = NotesGate()
        let viewModel = NotesViewModel {
            await gate.fetch()
        }

        let operation = viewModel.reload()
        XCTAssertEqual(viewModel.phase, .loading)

        await gate.release([
            NoteRow(
                id: "NOTE-204",
                title: "Kiểm tra khu vực A"
            )
        ])
        await operation.value

        XCTAssertEqual(
            viewModel.phase,
            .content(
                [
                    NoteRow(
                        id: "NOTE-204",
                        title: "Kiểm tra khu vực A"
                    )
                ],
                refreshing: false,
                warning: nil
            )
        )
    }

    @MainActor
    func testSuccessfulEmpty() async {
        let model = NotesViewModel { [] }
        let operation = model.reload()
        await operation.value
        XCTAssertEqual(model.phase, .empty)
    }

    @MainActor
    func testTimeoutIsNotEmpty() async {
        let model = NotesViewModel {
            throw URLError(.timedOut)
        }
        let operation = model.reload()
        await operation.value
        XCTAssertEqual(
            model.phase,
            .failed(.timeout)
        )
    }
}
~~~

`NotesGate` là công cụ học tập chỉ có **một request pending**; nếu hai fetch cùng chờ, biến `waiter` sẽ bị ghi đè. Test này chỉ dùng một gate mỗi ca và release đúng một lần. Trong test harness production cần registry per-request, support cancellation và teardown, tránh continuation bị giữ mãi. Ưu điểm: kiểm được loading **ngay trước khi release** và success **sau operation.value**, không đợi wall-clock 8 giây.

### 19.1. Cancellation test

Một kịch bản cần bổ sung: request A pending, user đổi account hoặc rời screen; gọi `stop()`/tạo request B; sau đó release A. Kỳ vọng A **không overwrite** UI của B. Tuy nhiên bảo vệ dữ liệu nhiều tài khoản còn cần guard ở persistence layer, vì view model chỉ là presentation.

## 20. SwiftUI: render Empty, Failure, Cached Content và Retry

~~~swift
import SwiftUI

struct NotesListView: View {
    @ObservedObject var model: NotesViewModel
    let onCreate: () -> Void

    var body: some View {
        VStack(spacing: 16) {
            Text("FieldNotes")
                .font(.headline)

            switch model.phase {
            case .loading:
                ProgressView("Đang tải ghi chú")
                    .accessibilityIdentifier(
                        "notes.loading"
                    )

            case .empty:
                Text("Chưa có ghi chú")
                    .accessibilityIdentifier(
                        "notes.empty"
                    )
                Button("Tạo ghi chú") {
                    onCreate()
                }
                .accessibilityIdentifier(
                    "notes.create"
                )

            case .failed(let issue):
                Text(message(for: issue))
                    .accessibilityIdentifier(
                        "notes.error"
                    )
                Button("Thử lại") {
                    model.reload()
                }
                .accessibilityIdentifier(
                    "notes.retry"
                )

            case .content(
                let notes,
                let refreshing,
                let warning
            ):
                if refreshing {
                    ProgressView("Đang cập nhật")
                        .accessibilityIdentifier(
                            "notes.refreshing"
                        )
                }
                if warning != nil {
                    Text(
                        "Chưa thể cập nhật, đang hiển thị bản lưu"
                    )
                    .accessibilityIdentifier(
                        "notes.cacheWarning"
                    )
                }
                List(notes) { note in
                    Text(note.title)
                        .accessibilityIdentifier(
                            "notes.row." + note.id
                        )
                }
            }
        }
        .padding()
    }

    private func message(
        for issue: ListIssue
    ) -> String {
        switch issue {
        case .offline:
            "Không thể tải khi ngoại tuyến"
        case .timeout:
            "Kết nối quá lâu, hãy thử lại"
        case .server:
            "Dịch vụ tạm thời không sẵn sàng"
        case .unauthorized:
            "Cần đăng nhập lại"
        }
    }
}
~~~

**Sườn minh họa:** chưa có navigation sau nút Create, localization, dynamic list optimizations, refresh control hoặc account reauth logic. Kiểm thêm Dynamic Type/VoiceOver trên device; đừng coi việc gắn accessibilityIdentifier là tự động đạt accessibility. Màn hình có thể có empty copy khác cho search/filtered data, không dùng một string “Chưa có ghi chú” cho mọi collection trống.

### 20.1. Accessibility identifiers khác labels

`accessibilityIdentifier("notes.retry")` là khóa cho XCTest; label nhìn thấy/được đọc của Button là “Thử lại”. Tests nên assert identifier và action, còn a11y QA cần kiểm label thực, traits, focus order và status announcements. Khi UI đang loading lâu, tránh gửi VoiceOver announcements lặp mỗi frame.

## 21. iOS XCUITest dùng launch fixture để chọn nhánh

Không bắt XCUITest kết nối Internet rồi may rủi “hôm nay server chậm”. App test build có thể đọc launch environment **chỉ trong cấu hình UI testing** và inject fake source/permission adapter để dựng các trạng thái.

Test target:

~~~swift
import XCTest

final class FieldNotesStatesUITests: XCTestCase {
    func testEmptyStateHasCreateButton() {
        let app = XCUIApplication()
        app.launchEnvironment[
            "FIELDNOTES_UI_TEST_MODE"
        ] = "1"
        app.launchEnvironment[
            "FIELDNOTES_FIXTURE"
        ] = "empty_success"
        app.launch()

        XCTAssertTrue(
            app.staticTexts["notes.empty"]
                .waitForExistence(timeout: 5)
        )
        XCTAssertTrue(
            app.buttons["notes.create"].exists
        )
    }

    func testTimeoutShowsRetryNotEmpty() {
        let app = XCUIApplication()
        app.launchEnvironment[
            "FIELDNOTES_UI_TEST_MODE"
        ] = "1"
        app.launchEnvironment[
            "FIELDNOTES_FIXTURE"
        ] = "timeout"
        app.launch()

        XCTAssertTrue(
            app.staticTexts["notes.error"]
                .waitForExistence(timeout: 5)
        )
        XCTAssertFalse(
            app.staticTexts["notes.empty"].exists
        )
        XCTAssertTrue(
            app.buttons["notes.retry"].exists
        )
    }
}
~~~

**Ràng buộc quan trọng:** `FIELDNOTES_UI_TEST_MODE`/`FIELDNOTES_FIXTURE` là **contract test-only do FieldNotes tự triển khai**, không phải biến môi trường Xcode tự hiểu. App chỉ được phép chọn fake network/permissions khi build cấu hình test, tránh một user production truyền launch flag để vô hiệu hóa authorization. Seed/cleanup dữ liệu phải độc lập; không để hai UI tests dùng chung singleton và rò trạng thái.

### 21.1. Kiểm nút thật thay vì kiểm .exists

Ví dụ trên là smoke; thêm test `app.buttons["notes.retry"].tap()` và fixture script cho Retry→Success, kiểm note row xuất hiện. Nếu fixture chỉ luôn trả timeout, tap Retry có thể đúng callback nhưng không có bằng chứng đường khôi phục, nên cần controlled sequence hoặc backend stub có script states.

### 21.2. Permission OS dialogs với XCUITest

`addUIInterruptionMonitor(withDescription:handler:)` giúp xử lý một số OS alerts khi **chúng chặn tương tác đang được test**. Apple nêu rõ monitor **không tự chạy chỉ vì alert xuất hiện**; test phải thực hiện một interaction bị block để monitor được áp dụng. Hộp thoại/label thay đổi theo locale, OS và ngữ cảnh, nên dùng test plans/destination có control, không phụ thuộc text tiếng Anh mọi phiên bản. Test component denial UI vẫn nên chạy độc lập với monitor.

Nguồn: [Apple — Handling UI Interruptions](https://developer.apple.com/documentation/xctest/handling-ui-interruptions), [XCUIApplication launchEnvironment](https://developer.apple.com/documentation/xcuiautomation/xcuiapplication/launchenvironment).

## 22. iOS quyền: Photos, Camera, Location có APIs khác nhau

| Tính năng | Nguồn trạng thái thật | Quy tắc fallback |
| --- | --- | --- |
| Camera | `AVCaptureDevice.authorizationStatus(for: .video)` | Không tạo capture session nếu denied/restricted |
| Microphone | Quyền record qua AVFoundation API tương ứng version | Không ghi âm khi denied |
| Photos Library | `PHPhotoLibrary.authorizationStatus(for: .readWrite)` | `limited` không bị coi denied |
| Photo Picker | `PhotosPicker/PHPickerViewController` | Cancel/no selection khác không có quyền |
| Location | `CLLocationManager.authorizationStatus` | Denied/restricted, global services và accuracy cần phân biệt |
| Reduced accuracy | `CLLocationManager.accuracyAuthorization` khi applicable | Không hứa vị trí chính xác |
| Restricted | `PHAuthorizationStatus.restricted`/location restricted | Không hướng dẫn “ấn Allow lần nữa” khi OS/MDM hạn chế |

### 22.1. Swift permission adapter cho Camera

~~~swift
import AVFoundation

enum CameraAccess: Equatable {
    case notDetermined
    case granted
    case denied
    case restricted
}

func readCameraAccess() -> CameraAccess {
    switch AVCaptureDevice.authorizationStatus(
        for: .video
    ) {
    case .notDetermined:
        .notDetermined
    case .authorized:
        .granted
    case .denied:
        .denied
    case .restricted:
        .restricted
    @unknown default:
        .restricted
    }
}
~~~

**Chỉ là read-only adapter**; logic request authorization, threading, Info.plist usage description và camera session lifecycle cần được triển khai trong app. Khi người dùng từ chối, không bypass và không tự gọi requestAccess liên tục. Với Swift 6 strict concurrency, đáp ứng actor/sendability theo toolchain của dự án.

### 22.2. SwiftUI UI denial không cần đụng TCC

~~~swift
import SwiftUI

struct CameraFallbackView: View {
    let access: CameraAccess
    let onPickImage: () -> Void
    let onOpenSettings: () -> Void

    var body: some View {
        VStack(spacing: 12) {
            if access == .denied ||
                access == .restricted {
                Text(
                    "Không thể chụp ảnh lúc này. " +
                    "Bạn vẫn có thể lưu ghi chú."
                )
                .accessibilityIdentifier(
                    "camera.denied"
                )
                Button("Chọn ảnh có sẵn") {
                    onPickImage()
                }
                .accessibilityIdentifier(
                    "camera.pick"
                )

                if access == .denied {
                    Button("Xem cài đặt quyền") {
                        onOpenSettings()
                    }
                    .accessibilityIdentifier(
                        "camera.settings"
                    )
                }
            }
        }
    }
}
~~~

Đây là **component UI**; state được inject, không mô phỏng entitlement thật. Trên iOS restricted vì parental/MDM, nút Settings có thể không khắc phục được; ví dụ chỉ cho settings CTA với denied, còn restricted cung cấp thông tin/fallback. Trước khi mở Settings thực, user phải chủ động tap CTA và app xử lý URL/scene lifecycle an toàn.

### 22.3. iOS Photos limited khác denial

`PHAuthorizationStatus.limited` cho biết user chỉ chia sẻ một tập ảnh; đó không phải “không có ảnh” và không phải denied. Nếu app đọc thư viện có kiểm soát, UI phải giải thích số ảnh được chọn, cho thay đổi selection bằng các API hệ thống phù hợp. Nếu dùng `PhotosPicker`, có thể tránh yêu cầu broad library access; test cancellation và limited selection theo API thực chứ không thiết kế một màn hình xin quyền giả.

Nguồn: [PHAuthorizationStatus](https://developer.apple.com/documentation/photos/phauthorizationstatus), [AVCaptureDevice authorizationStatus](https://developer.apple.com/documentation/avfoundation/avcapturedevice/authorizationstatus(for:)), [Core Location authorization](https://developer.apple.com/documentation/corelocation/clauthorizationstatus).

## 23. iOS URLSession: fake transport hay URLProtocol?

- **Fake async repository/transport:** tốt cho UI snapshots, state machine, giữ request pending và lỗi deterministic.
- **Custom URLProtocol trong foreground/ephemeral URLSession:** kiểm request pipeline của URLSession, callback/timeout/response parsing trong phạm vi protocol được hỗ trợ.
- **Stub HTTP server/network conditioner:** kiểm socket, header delay, bandwidth, jitter, disconnect thật hơn.
- **Thiết bị thật:** kiểm carrier handover, background scheduling, socket persistence, device restrictions.

Apple xác nhận **custom URLProtocol subclasses không dùng với background URLSession sessions**. Nếu FieldNotes tải ảnh nền, mock URLProtocol chỉ là unit/integration cho foreground network; dùng background URLSession staging endpoint/file transfer/device tests riêng.

Nguồn: [URLSessionConfiguration.protocolClasses](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/protocolclasses), [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).

### 23.1. Một stub không nên chặn MainActor

Dùng async fake gate hoặc protocol adapter có callback/continuation không block thread; nếu trong `URLProtocol.startLoading` gọi `Thread.sleep(8000)` trên thread cần xử lý cancel, test có thể không mô phỏng đúng cancellation. Một stub delay bằng scheduled work phải dọn/hủy khi `stopLoading` và tránh callback sau canceled task.

### 23.2. Retry UX là quyết định sản phẩm

Không phải lỗi timeout nào cũng nên tự Retry ngay. Một request GET có thể thử lại với backoff, trong khi POST tạo note cần durable idempotency, local outbox và trạng thái “Đang chờ đồng bộ”. UI nên nói rõ dữ liệu **đã lưu trên máy** hay **đã nhận trên server**; không tự đưa mọi pending thành Done.

## 24. Kiểm thử quyền thật trên iOS: cấu hình nguồn trạng thái

Khi test hộp thoại lần đầu, một app installation đã từng grant/deny có thể không còn hiển thị prompt nữa. Tạo test setup biệt lập (fresh app/device profile, reset authorization state bằng công cụ phù hợp với Simulator/runtime), pin iOS runtime và locale, xác nhận actual `authorizationStatus` trước khi tap.

- **notDetermined:** OS có thể hiện prompt khi app request đúng API.
- **denied:** thường cần đưa người dùng vào Settings nếu họ muốn cấp lại, không spam request trong app.
- **restricted:** người dùng không thể tự grant trong app trong nhiều trường hợp, cần fallback/instruction thích hợp.
- **limited:** Photos cho phạm vi tài nguyên giới hạn, phải kiểm selected items.
- **authorizedWhenInUse vs authorizedAlways:** scope location khác, không dùng một Boolean “hasLocation”.
- **reduced accuracy:** app không tự nâng lên full precision hay gửi tọa độ giả.

### 24.1. Test bằng fake trước, sau đó test OS

Một ca `CameraFallbackView(access:.denied)` luôn deterministic, tốt cho UI copy/CTA. Một ca integration với `AVCaptureDevice.authorizationStatus(for:.video)==.denied` xác minh **dây nối đến OS**. Một ca physical camera test kiểm **không bật sensor và không crash** khi user đổi quyền giữa lúc app background.

### 24.2. Tại sao không kiểm permission bằng sửa Settings thủ công cho mọi CI test?

Thiết lập quyền qua UI Settings chậm, phụ thuộc locale, có thể bị MDM/automation policy, và test suite rò state giữa các ca. Phần lớn logic denial phải test bằng injected states; một tập nhỏ OS permission smoke tests làm nhiệm vụ kiểm callback/actual permissions. Nếu test permission prompt thật cần thực thi, reset state có kiểm soát và cô lập test account/device.

## 25. Dữ liệu rỗng: năm màn hình không thể dùng chung một thông báo

Một empty state hữu ích cho người dùng phải dựa vào *lý do* tập dữ liệu trống. Nếu chỉ dùng `if (list.isEmpty()) Text("Không có ghi chú")` ở mọi màn hình, app sẽ trả lời sai khi API đang tải hoặc không có cache.

| Bối cảnh | Có thể hiển thị | Nút/hành động | Đừng làm |
| --- | --- | --- | --- |
| Lần đầu mở, server xác nhận zero notes | “Bạn chưa có ghi chú” | Tạo ghi chú mới | Error banner |
| Search “camera” không khớp | “Không tìm thấy ghi chú phù hợp” | Xóa từ khóa / sửa filter | Xóa DB local |
| Bộ lọc “Chưa đồng bộ” rỗng | “Không có ghi chú đang chờ đồng bộ” | Bỏ lọc | Hiển thị “tài khoản trống” |
| Danh sách ở trang cuối, `nextCursor=null` | Ẩn Load more | Scroll / refresh | CTA “Tạo ghi chú” không liên quan |
| Cache rỗng nhưng offline | “Chưa thể tải ghi chú khi ngoại tuyến” | Retry / tạo offline nếu được | “Máy chủ không có ghi chú” |
| Response chưa về | Loading/skeleton | Cancel/Back | Empty success |
| Parse error từ JSON | Error state | Retry/Support | Empty success |
| 403 không được quyền xem | Permission/access error | Sign in đúng account | Tiết lộ note names qua UI |
| 304 Not Modified + cache có data | Cached data | Refresh khi cần | Parse body trống thành [] |

### 25.1. Empty state có nguồn gốc và thời điểm

Đặt metadata cho UI state:

~~~yaml
# Semantic fixture - not a framework config.
screen: notebook_notes
account_id: test-A
notebook_id: F-204
query: ""
filter: all
request_id: GET-204
source: verified_server_200
items: []
is_complete_result: true
last_successful_sync: "2026-12-15T09:30:00Z"
expected_ui:
  state: empty_first_load
  title: "Chưa có ghi chú"
  action: create_note
~~~

**Nếu source đổi thành** `offline_no_cache` hoặc `parse_error` mà `items` vẫn là `[]`, UI không được dùng cùng kết luận về dữ liệu server. Tách `items` (nội dung) khỏi `loadStatus` (mức chứng cứ) và `filterScope` (phạm vi).

### 25.2. Empty có tính riêng tư

Với app nhiều tài khoản, không để một request pending từ account A trả `[]` rồi ghi đè cache của B. Mọi empty success phải gắn request's `accountId`, resource và query scope. Một empty page từ notebook khác cũng không được đánh dấu “toàn bộ sổ F-204 đã xóa”.

## 26. Test Empty cho search, filter và pagination

### 26.1. Search rỗng khác kho dữ liệu rỗng

Ví dụ có hai notes tổng:

~~~json
{
  "all_notes": [
    {"id": "NOTE-204", "title": "Kiểm tra khu vực A"},
    {"id": "NOTE-205", "title": "Gửi báo cáo"}
  ],
  "search_query": "camera",
  "matching_notes": []
}
~~~

Expected: hiển thị “Không tìm thấy kết quả cho camera”, nút “Xóa tìm kiếm”; khi user xóa query, hai notes cũ phải xuất hiện lại **không cần re-download**, nếu dữ liệu đã có local cache. Không hiển thị “Tạo ghi chú đầu tiên” vì kho dữ liệu không rỗng.

### 26.2. Kotlin pure filter test trước Compose

~~~kotlin
data class SearchResult(
    val all: List<NotePreview>,
    val query: String,
    val matches: List<NotePreview>
)

fun filterNotes(
    notes: List<NotePreview>,
    query: String
): SearchResult {
    val filtered = if (query.isBlank()) {
        notes
    } else {
        notes.filter {
            it.title.contains(
                query,
                ignoreCase = true
            )
        }
    }
    return SearchResult(
        all = notes,
        query = query,
        matches = filtered
    )
}
~~~

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SearchEmptyTest {
    @Test
    fun zeroMatchesDoesNotEraseSource() {
        val all = listOf(
            NotePreview(
                "NOTE-204", "Kiểm tra khu vực A"
            ),
            NotePreview(
                "NOTE-205", "Gửi báo cáo"
            )
        )
        val searched = filterNotes(
            all,
            query = "camera"
        )

        assertEquals(0, searched.matches.size)
        assertEquals(2, searched.all.size)

        val cleared = filterNotes(
            searched.all, query = ""
        )
        assertEquals(2, cleared.matches.size)
    }
}
~~~

Test này chỉ kiểm domain filter, không chứng minh text CTA/clear search button; làm thêm UI test với state `FilteredEmpty(query)`/callback theo thiết kế. Không ép `NotesScreenState.Empty` của ví dụ tối giản thành search empty; đó là một loại state **bổ sung**.

### 26.3. Pagination page trống không đồng nghĩa list trống

Ví dụ page 1 có 20 records, page 2 trả `items=[]` và `next_cursor=null`. UI phải giữ 20 records trước đó, kết thúc load-more, không thay list thành empty. Cần test duplicate IDs giữa pages, repeated cursor, 304 với cache, incremental load failure và user pull-to-refresh đồng thời.

## 27. Accessibility trong ba trạng thái khó

Mạng chậm và quyền bị từ chối đặc biệt ảnh hưởng người dùng dùng TalkBack, VoiceOver, phóng to chữ hoặc thao tác bằng bàn phím.

### 27.1. Loading

- Có mô tả dễ hiểu “Đang tải ghi chú”, không chỉ một vòng tròn mờ.
- Nếu request kéo dài, UI vẫn có đường về/trợ giúp/nhấn lại phù hợp.
- Thông báo trạng thái không được đọc liên tục mỗi frame cho screen reader.
- Nếu progress xác định được (ví dụ upload 3/10 MB), có progress semantics; nếu không biết thời gian thì dùng indeterminate và không bịa phần trăm.
- Không để loading overlay che focus của nút Hủy/Back hoặc khóa toàn bộ app khi vẫn có local draft edit.

### 27.2. Denied

- Không dùng màu đỏ/icon khóa làm tín hiệu duy nhất; có text.
- Nút Settings, Chọn ảnh, Bỏ qua/tiếp tục có role và label đúng.
- Không di chuyển focus đột ngột tới Settings khi user từ chối; cho phép tiếp tục text.
- Với `restricted`, dùng copy trung thực, không hứa người dùng tự cấp được bằng một lần tap.
- Permission rationale chỉ xin quyền cần thiết lúc user chọn tính năng.

### 27.3. Empty

- Có heading/mô tả lý do rỗng, tránh hình minh họa decorative chiếm focus.
- Có CTA đúng ngữ cảnh: Tạo mới, Xóa tìm kiếm hoặc Bỏ bộ lọc.
- Không hiển thị raw ID/tenant info trong message.
- Font scaling/RTL/landscape không khiến CTA biến mất dưới màn hình.
- Screen reader phải đọc “Không có kết quả” sau search, nhưng không bị spam announcement mỗi ký tự.

### 27.4. Bằng chứng cần có

Component test có thể assert text/semantics identifiers; XCUITest/Compose tests có thể kiểm một số accessibility tree conditions. **Physical VoiceOver/TalkBack QA** mới kiểm được gesture, focus order và live announcements trong sử dụng thực. Một screenshot hoặc `accessibilityIdentifier` tồn tại không tương đương pass WCAG/MASVS và UX.

Nguồn: [Android Accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing), [Apple UI accessibility testing](https://developer.apple.com/documentation/accessibility).

## 28. Race conditions: chậm, hủy, Retry và đổi tài khoản

Một response đến muộn có thể gây hại lớn hơn một spinner không đẹp.

### 28.1. Retry request chồng lên nhau

~~~text
t0 User opens notebook F-204.
t1 Request R1 begins; UI shows Loading.
t2 R1 is slow. User taps Retry; R2 starts.
t3 R2 finishes 200 empty.
t4 R1 finishes 200 with outdated note list.
Wrong: R1 overwrites R2 because it arrived last.
Correct: request generation/ticket or explicit merge policy.
~~~

Trong Android `NotesPresenter` và iOS `NotesViewModel` minh họa, `generation` chặn response cũ **ở UI**. Repo offline-first vẫn cần revision/version guards và account scope; cancellation không đảm bảo server đã hủy request.

### 28.2. Người dùng rời màn hình

- List GET request có thể cancel; quay lại load từ cache rồi refresh.
- Upload đã ghi durable outbox có thể tiếp tục trong background theo chính sách.
- Không tự xóa draft local vì user nhấn Back.
- Response/exception từ màn hình cũ không được hiện một dialog trên màn hình mới.
- UI test phải assert không còn loading overlay trên screen mới, không có crash do state holder đã dispose.

### 28.3. Account A→B giữa request

~~~text
10:00 test-A requests NOTE-204.
10:01 user logs out; test-B logs in.
10:02 A response arrives with 200, correct JSON.
Expected:
  do NOT put NOTE-204 into B's notes list.
  do NOT write A's note to B's local DB partition.
  cancel or discard stale response scoped to A.
~~~

Đây là test **privacy/data isolation**, không chỉ UI copy; cần integration test repository/DB, auth session generation và backend security. Mock response 200 đúng JSON không có nghĩa response thuộc current account.

### 28.4. Mất ACK và Save button

Nếu user nhấn Save một lần, server commit rồi response mất, UI có thể cho “Thử đồng bộ lại”. Không tạo operationId mới mỗi lần nếu backend dùng idempotency; phải giữ trạng thái `Saved locally, Sync pending` trước khi nhận verified ACK. Test với fake server commit/drop ACK + restart/Retry và assert một logical server operation.

## 29. Offline-first kết hợp mạng chậm và empty

Bài này không hướng dẫn đầy đủ đồng bộ offline, nhưng UI testing phải bảo vệ các bất biến:

| Khi server trả / network gặp | Local cache trước đó | UI đúng |
| --- | --- | --- |
| 200 with non-empty | Có/có thể không | Cập nhật theo merge policy |
| 200 authoritative empty list | Có notes | Không xóa vội nếu chỉ là page/filter hoặc pending drafts |
| GET timeout | Có notes | Hiển thị cached notes + warning |
| GET timeout | Không có notes | Error/OfflineNoCache + Retry |
| HTTP 304 | Có cache scoped/ETag | Hiển thị cache |
| HTTP 304 | Không có cache hợp lệ | Fetch unconditional/safe error |
| JSON malformed | Có local notes | Giữ data, báo không thể cập nhật |
| Upload pending | Có draft | “Đã lưu trên máy” khác “Đã đồng bộ” |
| Account changed | Cache A tồn tại | Scope UI/data B, không leak A |
| OS process terminated | DB/local file đã commit | Relaunch phục hồi state |

### 29.1. Trạng thái rỗng không nên tự gây xóa dữ liệu

UI test thấy message “Chưa có ghi chú” không chứng minh repository giữ DB đúng. Cần integration test với Room/SQLite và SwiftData/Core Data phù hợp, khởi tạo NOTE-204 local, phát response empty/timeout/malformed rồi query DB để xác nhận **không xóa ngoài chính sách**. Empty snapshot authoritative có thể đánh dấu một số server notes đã deleted nhưng local unsynced drafts phải được giữ, yêu cầu versioned tombstones/merge policy.

### 29.2. Ghi chú người dùng quan trọng hơn spinner

Nếu màn hình gián đoạn lâu, người dùng vẫn phải có cách biết nội dung đã được lưu local và có thể quay lại. Đừng buộc giữ màn hình mở cho đến server sync; mobile OS có thể kill app. Tách “Persist local” (DB transaction complete) và “Remote ACK” (server verified) thành các trạng thái UI có tên rõ.

## 30. Ma trận tổ hợp có mục tiêu

Một test matrix thiết kế không phải nhân bừa ba chiều. Ví dụ dưới đây chọn các **critical combinations**:

| ID | Network | Permission | Data | Assertion |
| --- | --- | --- | --- | --- |
| C01 | Fast 200 | Camera granted | Has notes | Content và capture enabled |
| C02 | Slow 8s | Camera granted | Has notes | Loading/progress rồi content |
| C03 | Slow 8s | Camera denied | Has notes | Camera fallback trong khi list có thể load |
| C04 | Fast 200 | Camera denied | Empty success | Empty CTA và camera fallback độc lập |
| C05 | Offline | Camera denied | No cache | Offline error, vẫn tạo text |
| C06 | Timeout | Camera granted | Cached note | Cache + warning, không xoá |
| C07 | Fast 200 | Location denied | Note without location | Ghi note không gắn tọa độ giả |
| C08 | Slow request | Any | Account switch A→B | Discard stale A response |
| C09 | 503 | Photos limited | Cached notes | HTTP error không đổi Photos grant |
| C10 | 200 empty filtered | Camera denied | Source notes non-empty | Clear filter giữ source |
| C11 | Delay then 401 | Camera granted | Cached private note | Reauth scoped, không leak |
| C12 | 200 empty last page | Location denied | Page1 has 20 notes | Keep 20 notes, end pagination |
| C13 | Long upload | Permission revoked | Local draft | No unauthorized sensor, recover |
| C14 | Slow response canceled | Any | New screen | No stale dialog/overwrite |
| C15 | Lost ACK | Camera denied | Pending text save | One logical operation, local persisted |
| C16 | Success 200 | iOS Photos restricted | Has notes | No false “Choose all photos”, fallback |

### 30.1. Mỗi ô là một bài toán kiểm chứng

Trong C03, test có thể inject camera denied và controlled network gate rồi assert hai UI surfaces cùng tồn tại. **Không cần** bật off Wi-Fi thực 8 giây trong 16 case. Nhưng C13 liên quan **OS revoke/kill** và phải có physical/instrumented smoke để chứng minh lifecycle; component injection không đủ.

### 30.2. Không gom mọi permission thành “denied”

Camera denied, location denied, Photos restricted và selected photos limited có hành vi khác nhau. Một app tích hợp nhiều tính năng phải thiết kế permission feature-specific UI, không dùng cùng một “Cấp quyền” modal che toàn màn hình.

## 31. CI: chạy nhanh mà vẫn bắt các lỗi khó

| Cổng | Test ưu tiên | Môi trường | Mục tiêu |
| --- | --- | --- | --- |
| PR fast | Presenter/ViewModel state, empty/search reducers, permission fallback UI | JVM/XCTest + Compose/SwiftUI test | Deterministic, feedback nhanh |
| PR integration | HTTP status/delay/timeout, local DB and query scope | MockWebServer, URLProtocol/transport, emulator/simulator | Android/iOS wiring |
| Nightly | OS permissions, multiple API/iOS versions, locale/font size | AVD + iOS Simulator | Permission/visual regression |
| Release candidate | Real permission/settings/biometric, weak network, VoiceOver/TalkBack | Representative physical devices | Hardware/OS fidelity |
| Rollout | Error rates, pending age, user-visible state/permission flow telemetry | Actual user devices (privacy safe) | Catch drift chưa mô phỏng |

### 31.1. Fixture naming để tránh test khó hiểu

~~~text
ui/notes/initial_loading
ui/notes/slow_success_8s
ui/notes/empty_first_load
ui/notes/empty_search_camera
ui/notes/empty_filtered_pending
ui/notes/timeout_without_cache
ui/notes/offline_with_cache
ui/notes/offline_without_cache
ui/permissions/camera_denied
ui/permissions/camera_restricted
ui/permissions/photos_limited
ui/retry/stale_response_after_relogin
ui/sync/lost_ack_local_saved
~~~

Đây là **đề xuất tên fixture**, không yêu cầu tạo file nào ngoài Markdown đã giao. Cần có reset account, DB, permission state và network conditions trước từng test, không để test C05 dùng cached notes từ C06.

### 31.2. Test UI copy theo localization

Đừng hardcode một text tiếng Việt trong test nếu sẽ chạy locale `en_US` hoặc `ar_SA` mà không set locale test. Dùng stable test tags/accessibility identifiers để tìm control, và tách assertion bản dịch vào localization tests. Với critical permission copy, vẫn kiểm thực sự người dùng hiểu fallback trong từng locale được hỗ trợ.

### 31.3. Không chạy toàn bộ slow 8s tests mỗi commit

8 giây delay thật × 100 tests là 800 giây chờ chưa tính boot; đa số có thể test bằng fake gate/virtual clock. Giữ một số HTTP real-time delay/throughput smoke ở nightly, phần còn lại state-based PR. Không nén test bằng timeouts quá ngắn khiến CI false red trên máy tải cao.

## 32. Flaky testing: quan sát trạng thái thay vì chờ thời gian

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Spinner xuất hiện rồi biến mất trước assert | Mock trả quá nhanh | Giữ fake gate pending, assert trước release |
| `onNode...` chờ mãi dù spinner nhìn thấy | Idling resource đánh busy suốt loading | State injection cho component test |
| iOS XCUITest không thấy permission alert | OS đã grant/deny, monitor chưa trigger | Reset test OS state; tách OS smoke |
| Android dialog text khác | OEM/API/locale | Platform-aware selectors, test state adapter |
| Retry tap 2 lần tạo 2 requests | Button không guard pending | Single-flight/cancel/coalesce |
| Empty test fail khi chạy sau auth test | Shared cache/test account | Fresh fixtures/DB cleanup |
| Mạng “chậm” khác nhau theo CI VM | Dùng live staging/carrier | Fake scheduler/network stub |
| Cancel test vẫn đổi UI | Response cũ chưa guard | Generation/actor/cancellation |
| A account note hiện ở B | Async session race | Account-scope validation ở repo |
| AVD thử Airplane Mode làm mất network riêng | Emulator tools/host config | Pin image/record toggle, use fake |
| iPhone photo restricted không thể chọn | OS profile/MDM policy | Mark scenario unsupported, test fallback |
| Screenshot empty khác do font | System font/locale theme | Pin/test separately, a11y fallback |
| Server 503 bị hiển thị “Offline” | Gộp error classes | HTTP taxonomy and UI mapping |
| Loading 30s rồi test timeout | Spinner indefinite/product bug | Bounded waits/UX timeout policy |

### 32.1. Một lỗi retry-pass không đồng nghĩa đã sửa

Nếu một test fail 1/20 lần, việc để CI tự retry 5 lần thường che race. Lưu seed/build/OS/fixture/generation timestamps, test video/logs đã redact. Tái hiện với controlled gate, sửa synchronization/ownership/teardown, và chỉ dùng retry có giới hạn để phân loại infrastructure flake. Data-loss/privacy tests không được “quarantine để deploy” khi chưa chứng minh an toàn.

### 32.2. Phân loại kết quả chạy

- **PASS:** trạng thái và hành động expected đạt trong môi trường đã kiểm.
- **FAIL_APP:** logic/UI/repo sai trong setup hợp lệ.
- **FAIL_INFRA:** emulator, simulator, cloud lab hoặc test stub không tạo được điều kiện yêu cầu.
- **SKIP_UNSUPPORTED:** OS/device thiếu capability thực; ghi rõ.
- **INCONCLUSIVE:** không đủ bằng chứng, ví dụ background task không được OS cấp thời điểm chạy.
- **NOT_RUN:** chưa chạy; tuyệt đối không báo pass.

Một báo cáo “100% PASS” cần cho biết bao nhiêu test bị skip/not run, đặc biệt ca permission physical và network handover.

## 33. Case study FieldNotes: các nhánh độc lập về loading, permission và empty

### 33.1. Quy tắc fixture

Mỗi nhánh bắt đầu từ **setup được ghi rõ**. Không lấy một ghi chú của test-A sang test-new, không cộng thời gian `8.000 ms` của một nhánh với `20 ms` nhánh khác, không coi permission denied của một nhánh đã tự tồn tại trong nhánh còn lại.

| Nhánh | Account/cache trước | Network | Permission | Expected |
| --- | --- | --- | --- | --- |
| **A** | test-A, server có NOTE-204, UI list chưa render | 200 sau 8.000 ms | Camera denied | Loading → Content; camera fallback độc lập |
| **B** | test-new, local/server cùng không có notes | 200 sau 20 ms, items=[] | Camera not requested | Empty first load + Create |
| **C** | test-A, NOTE-204 có trong local cache | 503 sau 50 ms | Camera granted | Cached note + error/warning, không xóa |
| **D** | test-A, local draft NOTE-204 | Offline, không có response | Camera denied | Lưu text local, không chụp camera |
| **E** | test-A, hai local notes | Local filter query “camera” | Photos limited iOS | Empty search; clear hiển thị lại hai notes |
| **F** | test-A request pending rồi user thành test-B | 200 của A tới sau 8.000 ms | B tự quyết quyền riêng | Không hiển thị/ghi A note vào B |

Các số thời gian chỉ dùng để **lý giải điều kiện test**, không phải cam kết ứng dụng hay OS phải phản hồi sau đúng số giây đó.

### 33.2. Nhánh A — Slow success và Camera denied xảy ra đồng thời

~~~text
t=0 ms:
  GET notebook F-204 started.
  UI notes = Loading.
  Camera permission adapter = Denied.
  "Chọn ảnh có sẵn" and text editing remain allowed.

t=2500 ms:
  HTTP response still pending.
  UI notes still Loading.
  Camera UI still Denied fallback.
  User can navigate/cancel, main thread not frozen.

t=8000 ms:
  HTTP 200 with one NOTE-204 arrives.
  UI notes = Content([NOTE-204]).
  Camera status remains Denied.

Wrong:
  Treat CAMERA_DENIED as network error.
  Unblock camera automatically after HTTP success.
  Show Empty while GET is pending.
~~~

**Test ở các tầng:**

- L0: `CompletableDeferred`/`NotesGate` giữ request pending, assert state rồi release.
- L1: Compose/SwiftUI render Loading và Camera fallback, callbacks đúng.
- L2: một HTTP delay test với MockWebServer/URLSession stub chứng minh network adapter.
- L3: một thiết bị thật kiểm app vẫn responsive với chậm thực tế và permission OS denied.

### 33.3. Nhánh B — First load empty thật

User `test-new` mới đăng nhập, **không có cache, không có draft**, backend xác nhận `200 {"items":[]}`. Sau 20 ms:

- Không còn loading.
- Hiển thị “Chưa có ghi chú” và nút “Tạo ghi chú”.
- Nhấn Create mở editor; khi lưu offline thành công thì màn hình sau đó có draft local.
- Không hiển thị lỗi “Không có kết nối” hoặc popup cấp quyền camera.
- Không gọi Camera/Location permission lúc user chỉ xem empty list.

Lưu ý đây **không phải** nhánh test-A có NOTE-204 local. Nếu lấy cache của test-A làm setup cho nhánh B, expected Empty là sai về nghĩa/riêng tư.

### 33.4. Nhánh C — Fast error nhưng vẫn có cache

User test-A có NOTE-204 đã lưu local. GET trả 503 sau 50 ms:

~~~text
Initial: local cache contains NOTE-204.
On refresh: show NOTE-204 + small "Đang cập nhật".
After 503: show NOTE-204 + "Chưa thể cập nhật".
Retry button can attempt later.
No delete/migration/empty authoritative mutation.
~~~

Đây là lỗi server, **không được gọi** “offline” chỉ vì HTTP thất bại. Không reset account/permission state khi retry. Backend có thể đang outage; user vẫn đọc/sửa local theo quyền và chính sách offline của product.

### 33.5. Nhánh D — Offline và camera denied, vẫn lưu text

User đã từ chối camera, tắt mạng, nhập body “Kiểm tra khu vực A”:

1. UI không gọi sensor khi denied.
2. User vẫn có thể gõ và Save note text.
3. Repository commit local note và durable outbox op `OP-204`.
4. UI hiện “Đã lưu trên máy; đang chờ đồng bộ”.
5. Khi có mạng trở lại, outbox sync theo idempotency.
6. Nếu server ACK bị mất, retry dùng cùng operation ID (khi backend hỗ trợ), không tạo hai notes.

**Ca này quan trọng hơn screenshot**: cần kiểm local DB sau process recreate, không chỉ thấy toast “Đã lưu”.

### 33.6. Nhánh E — Search rỗng không xóa dữ liệu gốc

Setup test-A có `NOTE-204`, `NOTE-205`. Query `camera` không khớp:

- Render “Không tìm thấy kết quả” + “Xóa tìm kiếm”.
- Không hiển thị “Bạn chưa tạo ghi chú nào”.
- Không xóa hai rows local.
- Clear query → cả hai notes xuất hiện lại.
- iOS Photos limited trong nhánh này độc lập với search, không được đổi thành denied hoặc yêu cầu quyền rộng chỉ vì user tìm kiếm.

### 33.7. Nhánh F — Response chậm của A về sau khi B đăng nhập

~~~text
10:00:00 account=test-A; GET F-204 starts.
10:00:02 user logs out.
10:00:03 account=test-B; B's note list starts.
10:00:08 response for A arrives with NOTE-204.
Expected:
  No NOTE-204 shown under B.
  No A data committed to B DB namespace.
  No stale loading/error dialog on B screen.
  Logs exclude raw note body and auth token.
~~~

Component UI test có thể chứng minh không hiển thị A, nhưng phải thêm **repository integration test** kiểm không có DB contamination. Nếu HTTP client đã commit A response vào shared DB trước generation guard ở view model, UI test pass vẫn không đủ.

### 33.8. Acceptance của case study

- **A:** Loading ở t=0/t=2500, Content ở t=8000, denied fallback còn, UI không freeze.
- **B:** Success empty có CTA, không xin quyền camera tự phát.
- **C:** 503 giữ cache, warning đúng loại, không xóa data.
- **D:** Không truy cập camera, local saved ≠ remote synced, operation ID bền.
- **E:** Filter empty không xóa source notes; clear filter restore.
- **F:** A response không vào B UI/DB, test privacy là release gate.

## 34. Ma trận hồi quy 60 tình huống

Quy ước: **U** = unit/state test, **UI** = Compose/XCTest component, **OS** = emulator/simulator/instrumented, **P** = physical/device; có thể dùng nhiều tầng để tạo bằng chứng bổ sung.

| ID | Điều kiện/trigger | Tầng | Expected |
| --- | --- | --- | --- |
| TC01 | GET pending chưa nhận byte | U+UI | Loading, không Empty |
| TC02 | GET 200 sau 8s | U+UI+OS | Loading → Content |
| TC03 | Headers trễ, body nhanh | OS | Timeout/header handling |
| TC04 | Header nhanh, body rất chậm | OS | Progress/cancel/timeout đúng |
| TC05 | Throttle body ảnh 10MB | OS+P | Không freeze, progress hợp lý |
| TC06 | Packet jitter, retry | U+OS | Bounded recovery |
| TC07 | HTTP socket disconnect | U+OS | Error/Retry, giữ draft |
| TC08 | HTTP timeout không cache | U+UI | Failure, không Empty |
| TC09 | HTTP timeout có cached notes | U+UI | Content + warning |
| TC10 | HTTP 503 sau 50ms | U+UI | Server error, không giả offline |
| TC11 | HTTP 401 sau delay | U+OS | Reauth scoped, no notes leak |
| TC12 | HTTP 429 + Retry-After | U+OS | Backoff/Retry policy |
| TC13 | GET 200 [] first load | U+UI | Empty + Create CTA |
| TC14 | Empty search nhưng source 2 notes | U+UI | Search-specific copy/clear |
| TC15 | Empty filtered pending | U+UI | Filter-specific copy |
| TC16 | Empty pagination last page | U+OS | Giữ previous pages |
| TC17 | 304 + scoped cached notes | U+OS | Hiển thị đúng cache |
| TC18 | 304 + no usable cache | U+OS | Refetch/safe error |
| TC19 | Malformed JSON | U+OS | Error, không Empty |
| TC20 | 200 body thiếu items | U+OS | Contract error |
| TC21 | Cursor cycle | U+OS | Stop pagination |
| TC22 | Duplicate note IDs | U+OS | No duplicate UI rows |
| TC23 | Retry khi request pending | U+UI | Coalesce/cancel, no double mutation |
| TC24 | Request R1 về sau R2 | U+OS | Stale response không overwrite |
| TC25 | Tap Back khi request pending | UI+OS | No stale dialog/crash |
| TC26 | A logout/B login giữa GET | U+OS | Không hiển thị/ghi note A cho B |
| TC27 | Offline no cache | U+UI | Offline error/Retry |
| TC28 | Offline cached notes | U+UI | Cached content + banner |
| TC29 | Local save while offline | U+OS | Durable draft và pending status |
| TC30 | Lost POST ACK | U+OS | Stable operationId, one logical update |
| TC31 | Camera permission not requested | U+OS | Không prompt khi mở list |
| TC32 | Android Camera deny lần đầu | UI+OS | Fallback, no sensor call |
| TC33 | Android Camera deny lặp | UI+OS | No infinite prompt loop |
| TC34 | Android one-time camera revoke | OS+P | Safe recovery after process termination |
| TC35 | Android approximate location | UI+OS+P | No precise claim |
| TC36 | Android permission auto-reset | OS+P | Re-check on feature access |
| TC37 | Android Settings grant then resume | OS | UI refreshes permission state |
| TC38 | Android Photo Picker cancel | UI+OS | No false permission error |
| TC39 | iOS Camera denied | UI+OS | Fallback, no capture |
| TC40 | iOS Camera restricted | UI+OS | No useless reprompt |
| TC41 | iOS Photos limited | UI+OS | Limited accepted, right selection UX |
| TC42 | iOS Photos restricted | UI+OS | Correct restricted messaging |
| TC43 | iOS Location denied | UI+OS | No fake location |
| TC44 | iOS reduced accuracy | UI+OS+P | No full accuracy claim |
| TC45 | iOS OS alert UI monitor | OS | Correct interruption handling |
| TC46 | Permission dialog text changed locale | OS | Robust selector/test setup |
| TC47 | Screen reader Loading announcement | UI+P | No repeated spam |
| TC48 | Screen reader Empty CTA | UI+P | Readable/actionable |
| TC49 | Screen reader permission fallback | UI+P | Accessible choices |
| TC50 | Font max/dark/RTL | UI+OS+P | No clipped Retry/CTA |
| TC51 | Android process death after local save | OS+P | Draft restored |
| TC52 | iOS background scene after fetch | OS+P | No stale overlay |
| TC53 | OS permission revoke while task active | OS+P | Sensor stops, state recovers |
| TC54 | Full HTTP delay vs component gate | U+OS | Boundaries documented |
| TC55 | URLProtocol with background session | OS+P | Do not claim stub covers background |
| TC56 | AVD/system permission state leakage | OS | Per-test reset |
| TC57 | iOS permission first prompt state leakage | OS | Clean TCC/test setup |
| TC58 | Network UI test under overloaded CI | U+OS | State-bound wait, no flaky sleep |
| TC59 | User double-taps Create in Empty | UI+OS | One intended navigation/action |
| TC60 | Denied camera + offline + unsynced draft | U+UI+OS+P | No sensor, no data loss, honest status |

### 34.1. Không đánh đổi privacy/data loss lấy tỉ lệ pass cao

**TC26, TC29, TC30, TC34, TC53 và TC60** có thể là release blockers: rò ghi chú account A, mất draft, duplicate mutation, hoặc truy cập sensor sau khi user thu hồi quyền. Nếu 59/60 test pass mà TC26 fail thì không được kết luận “98% là đủ phát hành”.

### 34.2. Cần kiểm các mặt khác nhau của một kịch bản

Ví dụ TC60:

- U: permission/connection state reducer.
- UI: thông báo và fallback/CTA.
- OS: denied callback và local persistence.
- P: real permission revoke and recovery/hardware/OS.
- Backend integration: idempotent sync/account binding nếu có upload.

Không gọi một screenshot hiển thị "Quyền bị từ chối" là tất cả TC60 đã pass.

## 35. Anti-patterns và cách sửa

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Chỉ kiểm happy path có 20 notes | Loading/error/empty chưa có bằng chứng | Lập các state fixtures riêng |
| Mặc định danh sách rỗng lúc request bắt đầu | “Chưa có dữ liệu” hiện sai | Loading khác Success empty |
| API timeout thì return `emptyList()` | Xóa/ẩn cache local | Typed error và giữ cache |
| Gọi mọi HTTP error là “Mất Internet” | Lời nhắc sai với 401/503/429 | Phân loại server/auth/network |
| Chỉ test response sau 8s, bỏ qua 8s loading | Không phát hiện spinner/blocking | Assert pending intermediate state |
| Dùng `Thread.sleep(8000)` cho mọi component test | CI chậm/flaky | Fake gate/test clock |
| Idling resource giữ busy trong toàn Loading | Test không quan sát được Loading | Component state injection |
| Advance Compose clock rồi nghĩ socket đã xong | Hai scheduler khác nhau | Test dispatcher/gate/network stub |
| Swift unit test dùng sleep thay continuation | Timing race | Actor gate/await operation completion |
| Ấn Retry chỉ assert Button tồn tại | Callback có thể không chạy | Tap và assert retry path |
| Nút Cancel làm spinner biến mất nhưng request vẫn commit sai | Side effect hoặc stale result | Generation guard và policy DB |
| Retry tạo operation ID mới cho mỗi POST | Duplicate notes/uploads | Durable idempotency key |
| Nhận response A sau login B thì hiện note A | Rò dữ liệu | Account-scope guard ở repo/DB |
| Pull-to-refresh xóa list để quay về Loading | UI nháy trắng, mất offline info | Giữ content + refreshing flag |
| HTTP 200 với empty page 2 xóa list page 1 | Mất dữ liệu hiển thị | Append/finish pagination |
| Search 0 matches dùng onboarding “Tạo note đầu tiên” | Không đúng ngữ cảnh | Empty search + clear query |
| Cache chưa có vì offline nhưng nói “server trống” | Kết luận không có bằng chứng | OfflineNoCache + Retry |
| 304 parse thành JSON empty | Dùng cache sai/hiện empty | Conditional cache contract |
| Photo Picker Cancel map thành permission denied | Cản trở UX | Distinct cancel/denied |
| Android deny rồi tự xin lại vô hạn | Vi phạm lựa chọn người dùng | Rationale/fallback/Settings CTA |
| `shouldShowRequestPermissionRationale=false` = permanent deny luôn | Nhầm notAsked/OS policy | Kết hợp check permission, request history, OS |
| Tự bật camera sau fake UI “Granted” | Không có quyền OS | Permission adapter runtime thật |
| Android approximate location coi precise | Lấy thông tin sai mức cho phép | Accuracy-aware UI |
| iOS Photos limited coi denied | Cấm lựa chọn ảnh hợp lệ | Partial library access UX |
| iOS restricted chỉ nói “Ấn Allow” | User không thể grant vì policy | Fallback và copy trung thực |
| Camera denied làm cả app không thể tạo text note | Yêu cầu quyền không cần thiết | Feature-scoped permission |
| Test một OS dialog với English text mọi thiết bị | Flaky theo locale/OEM | Platform-aware setup/selectors |
| Rely permission state của test chạy trước | Tính phụ thuộc thứ tự | Reset/test profile per case |
| Dùng Photo Picker test để kết luận Camera permission | Hai APIs và use cases khác | Test đúng hardware/API |
| Fake deny pass coi đã kiểm revoked process death | Chưa đi qua OS lifecycle | Targeted instrumented/physical |
| Dùng URLProtocol với background URLSession | Không áp dụng | Background session/device test riêng |
| UI render empty nhưng không có CTA | Người dùng bị mắc kẹt | Create/Clear/Retry theo context |
| Mọi error UI luôn enable Retry vô hạn | Request storm | Backoff, disable/coalesce khi pending |
| Không test Dynamic Type/VoiceOver cho empty screen | CTA bị che/không đọc được | A11y UI/device QA |
| LiveRegion announce Loading mỗi frame | Screen reader spam | Thông báo khi state chuyển |
| Test trên một emulator rồi hứa mọi mạng thật ổn | Thiếu carrier/thermal/OEM evidence | Physical handover subset |
| Test màn hình bằng raw production account | PII/token leak vào CI artifacts | Synthetic test accounts |
| Test 60 cases nhưng không test local DB | Bỏ sót data loss | Repository integration gates |
| Chỉ báo 59/60 pass, bỏ test privacy fail | Rò account data khi phát hành | Severity-based release blockers |
| Bỏ qua SKIP/INCONCLUSIVE và gọi 100% PASS | Report sai mức tin cậy | Separate result categories |
| Thay lỗi flaky bằng timeout 5 phút | Che deadlock/race | Condition waits/triage |
| Đổi locale test nhưng assert text cố định | False failures | Stable identifiers + localization assertions |
| UI test hardcodes package Settings deep link mọi OS | Có thể không tồn tại | Platform adapter/fallback |
| Tự tạo quyền/response fake trong release build | Mở đường bypass | Test-only DI guard/build flavor |

### 35.1. Một câu hỏi để tìm anti-pattern

“Test này thất bại nếu server trả 503 nhưng UI hiện `Chưa có ghi chú` không?” Nếu không, test có thể đang kiểm **có text nào đó** chứ không kiểm **trạng thái đúng**. Tương tự: “Test này thất bại nếu camera bị denied nhưng app vẫn gọi sensor API?” Nếu không, UI screenshot chưa kiểm privacy.

### 35.2. Thay ảnh chụp đẹp bằng test oracle đầy đủ

Một golden screenshot Loading rất hữu ích để bắt visual regression, nhưng không chứng minh request có thể bị hủy, timer đang chạy, Retry không duplicate hay dữ liệu local còn. Combine screenshot/semantic tree, action assertions, repository state và selected OS/device integration tests.

## 36. Bài tập thực hành A–Z

**Quy ước:** Mỗi bài bắt đầu từ fixture được mô tả trong chính bài hoặc baseline FieldNotes mục 6. **Các nhánh độc lập**, không cộng dồn timestamps, notes/permissions từ bài trước. Nêu môi trường kiểm thử, trạng thái UI mong đợi và một bất biến quan trọng.

### Bài A — Loading chưa xong

Backend giả giữ GET pending 8 giây, không có cache. Ở t=2.500 ms, màn hình nên hiện gì? Có được hiển thị “Chưa có ghi chú” không? Vì sao?

### Bài B — Thành công sau mạng chậm

Trong nhánh A của case study, ở t=8.000 ms backend trả HTTP 200 có NOTE-204. UI chuyển trạng thái nào? Camera permission denied có tự thay đổi không?

### Bài C — HTTP 503 nhanh

User có local NOTE-204, server trả 503 sau 50 ms. Có đúng là “Không có Internet” hoặc “Tài khoản trống” không? Đề xuất UI.

### Bài D — Empty first load

Account test-new có local cache rỗng, backend trả 200 `items=[]`. Chọn Empty/Error/Loading. CTA nào phù hợp?

### Bài E — Empty search

Account test-A có hai notes nhưng tìm “camera” được zero matches. Vì sao không hiển thị onboarding của empty first load? Nhấn clear phải làm gì?

### Bài F — Empty page pagination

Page 1 đã có 20 notes; page 2 trả `items=[]` và `next_cursor=null`. UI giữ bao nhiêu notes? Có hiển thị Empty first load không?

### Bài G — Mất mạng không có cache

App offline lần đầu, không có local notes. Có thể biết server thực sự rỗng không? UI copy/Retry thế nào?

### Bài H — Mất mạng nhưng có cache

App có NOTE-204 local, GET timeout. Test phải assert note và message nào? Có được đánh đồng `local saved` với `synced` không?

### Bài I — Slow response vs low throughput

So sánh stub delay headers 1.200 ms và stub truyền 1.024 B/s. Hai test đo cùng thứ không? Màn hình có thể phản ứng khác thế nào?

### Bài J — Compose test clock

Một Compose UI test advance `mainClock` 5.000 ms, nhưng socket vẫn đợi response. Có phải bug Compose không? Đề xuất cơ chế chờ đúng.

### Bài K — Fake gate

Bạn cần assert spinner vẫn hiển thị trong khi request chưa xong, nhưng test luôn nhận data quá nhanh. Dùng `CompletableDeferred`/`NotesGate` theo trình tự nào?

### Bài L — Retry chồng request

R1 slow, user Retry tạo R2; R2 trả Empty, R1 sau đó trả Content cũ. Trạng thái cuối nên dựa vào request nào? Vì sao response đến sau không mặc định thắng?

### Bài M — Logout/Login race

A gửi GET, rồi B đăng nhập trước khi A response tới. Nêu hai assertions cần có ở UI và local DB.

### Bài N — Android camera deny

User nhấn “Chụp ảnh”, từ chối quyền. App vẫn cho nhập text không? Những callback/API nào tuyệt đối không được chạy?

### Bài O — Android rationale=false

`checkSelfPermission=DENIED` và `shouldShowRequestPermissionRationale=false`. Có thể khẳng định “permanently denied” không? Cần ngữ cảnh nào?

### Bài P — Android one-time permission

User grant camera “Only this time”, sau đó OS revoke. Điều gì có thể xảy ra với process, và test recovery phải kiểm gì?

### Bài Q — Android Photo Picker cancel

User chọn “Chọn ảnh có sẵn” rồi Cancel trong system picker. Có được chuyển `CameraDenied` hay `FailedInternet` không? UI nên làm gì?

### Bài R — iOS Photos limited

`PHAuthorizationStatus.limited` nghĩa gì? Có được coi là denied hoặc buộc user cấp toàn thư viện không?

### Bài S — iOS Photos restricted

Một thiết bị do tổ chức quản lý báo `restricted`. “Mở Settings và ấn Allow” có bảo đảm khắc phục không? UI cần có lựa chọn nào?

### Bài T — iOS Core Location reduced accuracy

App chỉ có quyền vị trí gần đúng. Có được báo “Tọa độ chính xác từng mét” không? Test nên xác minh gì?

### Bài U — iOS XCUITest permission alert

XCTest `addUIInterruptionMonitor` đã đăng ký nhưng alert xuất hiện mà monitor không chạy. Theo Apple docs, monitor được gọi khi nào? Test setup cần gì?

### Bài V — URLProtocol background

Một test stub `URLProtocol` trả timeout và UI hiện Retry. Có đủ bằng chứng `background URLSession` trên iPhone được xử lý đúng không? Vì sao?

### Bài W — Accessibility Loading/Empty

UI có spinner không label và nút Create bị che khi Dynamic Type tăng. Test cần bổ sung những bằng chứng gì?

### Bài X — Tính tỉ lệ pass

Trong ma trận 60 ca, 59 pass và TC26 fail (response A bị ghi sang cache B). Tỉ lệ pass bao nhiêu phần trăm? Có được phát hành không?

### Bài Y — Phân bổ CI

Đội có 100 test Loading delay 8 giây bằng sleep thật. Chỉ tính thời gian chờ, tổng là bao nhiêu giây/phút nếu chạy tuần tự? Chọn cách giảm chi phí mà vẫn giữ một số network smoke.

### Bài Z — Thiết kế test tối thiểu

Bạn cần kiểm ba yêu cầu: (1) loading 8 giây rồi success, (2) Camera denied nhưng vẫn lưu note text offline, (3) empty search không xóa hai notes local. Thiết kế **ít nhất sáu assertions** qua L0/L1/L2/L3, nêu test nào cần thiết bị thật.

## 37. Đáp án gợi ý tự đối chiếu

<details>
<summary>Mở đáp án A–Z</summary>

- **A:** Ở t=2.500 ms request còn pending → `Loading`, có text/skeleton và UI vẫn responsive. Không hiển thị Empty vì chưa có kết quả thành công.
- **B:** Sau response 200 + NOTE-204 → `Content([NOTE-204])`. Camera permission vẫn `Denied`; HTTP success không thay OS permission.
- **C:** 503 là lỗi server, không phải bằng chứng offline hoặc empty. Giữ local NOTE-204, hiện “Chưa thể cập nhật” + Retry theo policy.
- **D:** `Empty` hợp lệ cho account test-new, CTA “Tạo ghi chú”. Không xin Camera permission khi user chỉ đang xem danh sách.
- **E:** Đây là **filtered/search empty** chứ không phải kho ghi chú trống. Clear query phục hồi hai notes từ data source/cache, không xóa records.
- **F:** Giữ **20 notes**, kết thúc pagination vì `next_cursor=null`. Không hiển thị Empty first load.
- **G:** Không biết server rỗng vì chưa nhận response có thẩm quyền. Hiện OfflineNoCache/Retry hoặc “Tạo ghi chú offline” nếu product hỗ trợ.
- **H:** Giữ NOTE-204, thông báo chưa cập nhật/timeout; `Saved locally` khác `Synced`, chỉ có verified server ACK mới xác nhận đồng bộ.
- **I:** Header delay là latency/trễ đến phản hồi; 1.024 B/s là throughput/payload speed. Loading/timeout và progress UI có thể khác; test độc lập từng cơ chế.
- **J:** Không hẳn là bug Compose: clock cho frame/composition không tự giải phóng socket hay scheduler ngoài Compose. Dùng fake gate/dispatcher, `waitUntil` theo condition hoặc HTTP stub có control.
- **K:** Tạo gate pending, gọi load, cho test scheduler chạy tới state Loading, assert spinner, sau đó release gate, chờ completion, assert Content/Empty. Cleanup gate để tránh test treo.
- **L:** R2 là request mới nhất theo screen generation; R1 stale không được overwrite. Ở repository còn cần revision/ownership guards, không chỉ cancel task.
- **M:** UI B không hiển thị NOTE-204; local DB/cache của B không chứa NOTE-204 sau A response. Guard account scope/session generation trước commit.
- **N:** User vẫn nhập text và lưu local. Không chạy capture session/`CameraX`/`AVCaptureDevice` tương ứng khi chưa được grant, không gọi OS sensor bất chấp denied.
- **O:** Không. `rationale=false` có thể xảy ra khi chưa hỏi quyền và các tình huống khác. Phải xét `checkSelfPermission`, request history và OS behavior; không đoán permanent chỉ từ boolean.
- **P:** Android có thể terminate process khi revoke one-time permission; test persist draft/outbox, ngừng sensor, relaunch an toàn, không dùng data chỉ có trong RAM.
- **Q:** Picker cancellation là user chọn không đính ảnh; giữ editor và note text, không đổi thành CameraDenied hay NetworkError.
- **R:** Limited là user cho ứng dụng đọc **một số ảnh đã chọn** trong Photos scope; không được coi denied hoặc ép cấp full library. Dùng picker/selection UX theo API.
- **S:** Không đảm bảo. Restricted có thể do parental/MDM/policy; UI giải thích ngắn, fallback và tiếp tục phần app không cần photo library.
- **T:** Không. Reduced accuracy không bảo đảm độ chính xác tới mét; kiểm UI copy/feature degradation và tính toán dùng uncertainty phù hợp.
- **U:** Apple UI interruption monitors được gọi khi alert **chặn interaction cần thực hiện**; chúng không tự chạy khi alert hiện. Cần setup chưa được quyết định quyền, thực hiện interaction bị chặn và pin locale/OS.
- **V:** Không. Apple không hỗ trợ custom URLProtocol trong background sessions; cần background URLSession staging/physical integration riêng.
- **W:** Loading phải có accessible name/state và không spam announcements; Empty CTA phải focus/click được ở Dynamic Type lớn. Kết hợp component semantics tests và physical VoiceOver/TalkBack QA.
- **X:** `59/60×100 = 98,33%` (làm tròn hai chữ số). **Không được phát hành** nếu TC26 vi phạm privacy/account isolation; pass percentage không thay release blockers.
- **Y:** `100×8 = 800 giây = 13 phút 20 giây` chỉ riêng chờ tuần tự. Chuyển ~95 tests thành fake gate/virtual clock/state-injection, giữ vài HTTP delay smoke cho network adapter ở nightly; không hứa con số 95 là chuẩn bắt buộc.
- **Z:** Ví dụ 8 assertions: (1) Loading khi pending (L0/L1), (2) Content sau release 200 (L0/L1), (3) spinner không block UI (L1/L3), (4) camera denied fallback text (L1), (5) camera sensor không được gọi khi denied (L0/L2), (6) local draft persisted offline qua relaunch (L2/L3), (7) search zero matches với hai source notes (L0/L1), (8) Clear query hiển thị lại hai notes và DB còn (L1/L2). Real permission revoke/network handover/physical sensor cần L3 theo rủi ro; basic UI copy không cần physical mỗi PR.

</details>

### 37.1. Rubric chấm

Một câu trả lời đạt cần: **(i)** chỉ rõ state người dùng thấy, **(ii)** loại bằng chứng nguồn (server đã trả hay chưa), **(iii)** một hành động người dùng còn làm được, **(iv)** bất biến dữ liệu/quyền, **(v)** tầng test thích hợp và **(vi)** giới hạn cần kiểm bổ sung trên OS/thiết bị thật.

Trả lời “timeout thì hiển thị Empty”, “permission denied thì cứ request lại tới khi được” hoặc “UI test đã vẽ spinner nên mạng/DB đã an toàn” là chưa đạt mục tiêu bài.

## 38. Checklist xây dựng và phát hành UI test suite

**Thiết kế state/UX**

- [ ] Phân biệt Loading, Content, Empty, Error, OfflineNoCache và CachedContent với warning.
- [ ] Có state riêng cho unauthorized, filtered empty và pagination empty nếu feature yêu cầu.
- [ ] GET pending không hiển thị success empty.
- [ ] 200 empty chỉ kết luận trong đúng account/notebook/query scope.
- [ ] Error parsing/HTTP 5xx không bị map thành `items=[]`.
- [ ] Cached notes vẫn hiện khi refresh fail, kèm message chính xác.
- [ ] Local saved khác remote synced; không báo hoàn thành sớm.
- [ ] Mỗi màn hình Empty có CTA đúng: Create/Clear Filter/Retry.
- [ ] Loading không block main thread; Back/Cancel có policy.
- [ ] Retry/Cancel callbacks được test bằng tương tác, không chỉ presence.
- [ ] Spinner/progress không spam live announcements và không che accessibility focus.
- [ ] UI có version localization và Dynamic Type/font-scale coverage.

**Mô phỏng mạng**

- [ ] Có fake repository gate/controlled continuation cho Loading trung gian.
- [ ] Có state tests chuyển Loading→Success/Empty/Error.
- [ ] Có negative cases timeout, 503, 401, 429, malformed JSON.
- [ ] Có HTTP adapter smoke test header delay/body throttle/connection failure.
- [ ] Không dùng 8 giây sleep thật trong mọi component UI test.
- [ ] Compose clock/test dispatcher và network scheduler được phân biệt.
- [ ] Swift MainActor và async continuations được quản lý teardown/cancellation.
- [ ] Có test response cũ R1 không overwrite request R2.
- [ ] Có test retry double tap/coalesce và idempotency cho mutations.
- [ ] Có test socket/HTTP timeout, cancel và background work theo đúng tầng.
- [ ] Network/error messages không nói sai “Offline” khi server trả 503.
- [ ] Slow network smoke trên thiết bị thật nếu app dùng streaming/upload đáng kể.

**Android permission**

- [ ] Không request camera/location khi mở danh sách nếu feature chưa cần.
- [ ] Permission adapter đọc `ContextCompat.checkSelfPermission` ở thời điểm sử dụng.
- [ ] `shouldShowRequestPermissionRationale=false` không được suy permanent denial một cách mù quáng.
- [ ] Denied/denied-again/notAsked/granted có state/UX tests.
- [ ] Camera denied không cấm ghi/lưu note text.
- [ ] Android Photo Picker cancellation khác permission denied.
- [ ] Coarse/approximate vs precise location có policy/UX phù hợp.
- [ ] One-time permission revoke và process recovery được kiểm trên OS phù hợp.
- [ ] UI Automator chỉ dùng cho cross-app/system permission tests cần thiết.
- [ ] Có clean/reset test profile và pin API/locale/OEM khi cần test OS prompt.
- [ ] Runtime permission thay đổi trong Settings được re-check khi resumed.
- [ ] Không giả granted ở production build, không lách quyền sensor.

**iOS permission và XCTest**

- [ ] Có fake `CameraAccess`/Photos/Location state cho component tests.
- [ ] `AVCaptureDevice.authorizationStatus` được nối đúng tới camera UI/usage descriptions.
- [ ] Photos `limited` được xử lý như quyền có giới hạn, không phải denied.
- [ ] Photos/CoreLocation `restricted` có fallback, không hứa prompt có thể cấp được.
- [ ] Reduced location accuracy không bị hiển thị thành precise.
- [ ] `PhotosPicker` cancel không bị gán permission error.
- [ ] UI test launchEnvironment chỉ kích hoạt fake trong test-only build.
- [ ] Accessibility IDs và app model/fixtures thống nhất.
- [ ] XCUITest sử dụng bounded wait/expectations, không sleep mù.
- [ ] UI interruption monitor test hiểu chỉ chạy khi alert chặn interaction.
- [ ] Camera/location/Photos OS state được reset hoặc cô lập khi thử prompt thật.
- [ ] URLProtocol không được dùng để tuyên bố background URLSession pass.
- [ ] iOS physical permission/hardware QA cho các nhánh critical.

**Data integrity, privacy và lifecycle**

- [ ] Empty search/filtered view không xóa source records.
- [ ] Empty last pagination page không xóa pages đã tải.
- [ ] Timeout/503/invalid response không xóa local DB đã verify.
- [ ] Có test local draft persisted qua process death/restart.
- [ ] Có test old response A sau login B không vào B UI và B DB.
- [ ] Upload pending giữ operation ID qua Retry/lost ACK nếu backend hỗ trợ.
- [ ] Permission revoke không khiến app tiếp tục truy cập camera/location.
- [ ] Các test không dùng tài khoản/ảnh/geo người dùng thật.
- [ ] Logs/test artifacts không chứa note body, token, camera roll hoặc tọa độ nhạy cảm.
- [ ] Crash/telemetry chỉ ghi error category, build, device và trace đã ẩn danh.
- [ ] Screen reader focus và button labels được QA trên thiết bị thật theo rủi ro.

**CI, coverage và chất lượng report**

- [ ] Test suite có L0/L1/L2/L3 rõ, không báo component fake như OS verified.
- [ ] Có 60 regression cases hoặc subset ưu tiên có rationale từ ma trận bài.
- [ ] Các critical combos slow+logout, offline+denied, empty+cache có tests riêng.
- [ ] Fixtures độc lập; trước mỗi test reset account, DB, network/permission state.
- [ ] Không để static singleton fake/broker handlers bleed giữa tests.
- [ ] Có timeouts hữu hạn, test scheduler/controlled gate và teardown.
- [ ] Flaky tests có owner/repro/triage, không retry vô hạn.
- [ ] PR tests deterministic; nightly/RC có OS/system permission và physical checks.
- [ ] Báo cáo phân biệt PASS/FAIL_APP/FAIL_INFRA/SKIP/INCONCLUSIVE/NOT_RUN.
- [ ] Privacy/data-loss failures là blockers dù tổng pass percentage cao.
- [ ] Đã ghi runtime/API/OS/model/build/locale/network setup cho physical evidence.
- [ ] Known limitations được đưa vào release decision thay vì tuyên bố “mọi thiết bị pass”.
- [ ] User-facing UI strings và settings flows được review ở locales chính.

## 39. Tổng kết

- **Mạng chậm, quyền bị từ chối và dữ liệu rỗng là ba trục khác nhau.** Chúng có thể xuất hiện đồng thời nhưng không được map chung vào Error/Empty.
- **State machine có nghĩa rõ ràng** giúp tránh spinner vô tận, Empty giả khi chưa nhận response, và mất cache trong lúc refresh.
- **Giữ request pending bằng fake gate** để kiểm Loading deterministic; dùng MockWebServer/URLProtocol/HTTP stub cho network adapter và thiết bị thật cho carrier/OS behavior.
- **Compose test clock không phải đồng hồ socket**, và XCTest UI không nên ngủ chờ 8 giây khi có fixture/continuation điều khiển được.
- **Kotlin Presenter/StateFlow + Compose tests** và **Swift @MainActor ViewModel + SwiftUI/XCTest/XCUITest** có thể kiểm cùng một acceptance contract mà không ép mã hai nền tảng giống hệt.
- **OS permission có nhiều mức:** Android notAsked/denied/one-time/approximate; iOS denied/restricted/limited/authorized và location accuracy. Fake UI tests chỉ chứng minh fallback, cần OS/device tests cho dây nối thật.
- **Camera/GPS phải là tùy chọn theo hành động người dùng.** Denied không đồng nghĩa app phải khóa phần ghi chú text, và Photo Picker cancel không phải camera permission failure.
- **Empty first load khác empty search, empty pagination, offline without cache và unauthorized.** UI copy/CTA phải phù hợp với nguồn bằng chứng thực tế.
- **Offline data integrity không được hy sinh cho UI:** timeout/503/malformed response không tự xóa notes, local saved khác remote ACK, retry mutation phải an toàn.
- **Request đến sau không tự thắng.** Guard generation, account/session scope và repository revision bảo vệ dữ liệu khi người dùng Retry, chuyển màn hình hoặc đổi account.
- **Accessibility là một phần oracle:** loading có tên, denied có fallback, empty có CTA, focus/announcements không gây cản trở.
- **CI cần nhanh mà trung thực:** unit/component tests deterministic, một số network/OS smoke, physical testing cho quyền thực/ảnh/mạng; báo cáo giới hạn bằng chứng.
- **Một privacy/data-loss test fail có thể chặn release dù 59/60 test pass.** Chất lượng được quyết định bởi rủi ro có được kiểm đúng hay không, không chỉ số lượng test xanh.

Với FieldNotes, thành công là người dùng có thể **lưu ghi chú khi offline, hiểu vì sao đang chờ, tiếp tục công việc khi từ chối camera, nhìn thấy empty state đúng ngữ cảnh và không mất hoặc lộ dữ liệu do một response đến muộn**. Đó mới là ý nghĩa của UI testing trong ứng dụng di động chịu gián đoạn.

## Tài liệu tham khảo chính thức

- Android Developers — [Fundamentals of testing Android apps](https://developer.android.com/training/testing/fundamentals).
- Android Developers — [Test in Android Studio](https://developer.android.com/studio/test/test-in-android-studio).
- Android Developers — [Build local unit tests](https://developer.android.com/training/testing/local-tests).
- Android Developers — [Build instrumented tests](https://developer.android.com/training/testing/instrumented-tests).
- Android Developers — [Jetpack Compose testing](https://developer.android.com/develop/ui/compose/testing).
- Android Developers — [Compose testing common patterns](https://developer.android.com/develop/ui/compose/testing/common-patterns).
- Android Developers — [Compose synchronization](https://developer.android.com/develop/ui/compose/testing/synchronization).
- Android Developers — [Compose testing v2 APIs migration](https://developer.android.com/develop/ui/compose/testing/migrate-v2).
- Android Developers — [Compose semantics](https://developer.android.com/develop/ui/compose/accessibility/semantics).
- Android Developers — [UI Automator](https://developer.android.com/training/testing/other-components/ui-automator).
- Android Developers — [Espresso](https://developer.android.com/training/testing/espresso).
- Android Developers — [Request runtime permissions](https://developer.android.com/training/permissions/requesting).
- Android Developers — [App permissions best practices](https://developer.android.com/training/permissions/usage-notes).
- Android Developers — [Android Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker).
- Android Developers — [Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions).
- Android Developers — [Android one-time permissions](https://developer.android.com/training/permissions/requesting#one-time).
- Android Developers — [WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing).
- Android Developers — [Android lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [Accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing).
- Android Developers — [Adaptive UI testing](https://developer.android.com/develop/ui/compose/layouts/adaptive/testing).
- Kotlin — [Coroutines testing](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/).
- Kotlin — [StateFlow and SharedFlow](https://kotlinlang.org/docs/flow.html#stateflow-and-sharedflow).
- OkHttp — [OkHttp MockWebServer](https://github.com/square/okhttp/tree/master/mockwebserver).
- OkHttp — [OkHttp](https://square.github.io/okhttp/).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [Testing your apps in Xcode](https://developer.apple.com/documentation/xcode/testing-your-apps-in-xcode).
- Apple Developer — [XCUIApplication](https://developer.apple.com/documentation/xctest/xcuiapplication).
- Apple Developer — [XCUIApplication launchEnvironment](https://developer.apple.com/documentation/xcuiautomation/xcuiapplication/launchenvironment).
- Apple Developer — [Handling UI Interruptions](https://developer.apple.com/documentation/xctest/handling-ui-interruptions).
- Apple Developer — [SwiftUI accessibility](https://developer.apple.com/documentation/swiftui/accessibility).
- Apple Developer — [PHAuthorizationStatus](https://developer.apple.com/documentation/photos/phauthorizationstatus).
- Apple Developer — [PHPhotoLibrary](https://developer.apple.com/documentation/photos/phphotolibrary).
- Apple Developer — [PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker).
- Apple Developer — [AVCaptureDevice authorizationStatus](https://developer.apple.com/documentation/avfoundation/avcapturedevice/authorizationstatus(for:)).
- Apple Developer — [CLAuthorizationStatus](https://developer.apple.com/documentation/corelocation/clauthorizationstatus).
- Apple Developer — [CLAccuracyAuthorization](https://developer.apple.com/documentation/corelocation/claccuracyauthorization).
- Apple Developer — [URLSession](https://developer.apple.com/documentation/foundation/urlsession).
- Apple Developer — [URLProtocol](https://developer.apple.com/documentation/foundation/urlprotocol).
- Apple Developer — [URLSessionConfiguration.protocolClasses](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/protocolclasses).
- Apple Developer — [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
- Apple Developer — [Swift structured concurrency](https://developer.apple.com/documentation/swift/concurrency).
- Apple Developer — [Accessibility](https://developer.apple.com/documentation/accessibility).
- IETF RFC Editor — [RFC 9110 HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
- IETF RFC Editor — [RFC 9457 Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
