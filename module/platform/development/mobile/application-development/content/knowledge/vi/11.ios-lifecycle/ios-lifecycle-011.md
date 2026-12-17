# Chẩn đoán lỗi trạng thái khi ứng dụng quay về foreground

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả điều gì xảy ra khi một **scene iOS** chuyển từ background/inactive sang foreground/active và phân biệt chuyển trạng thái scene với việc khởi chạy lại tiến trình.
2. Xác định nguyên nhân khiến UI hiển thị dữ liệu cũ, loading vô hạn, quyền truy cập sai, điều hướng bất thường hoặc thao tác đồng bộ bị gửi trùng khi ứng dụng quay lại.
3. Xây dựng trình tự kiểm tra **scene lifecycle → trạng thái phiên/quyền → repository → tác vụ bất đồng bộ → UI render** thay vì sửa lỗi theo cảm tính.
4. Vận dụng `UISceneDelegate`, `scenePhase`, Swift Concurrency, huỷ tác vụ và phiên bản hóa yêu cầu để tránh phản hồi cũ ghi đè kết quả mới.
5. Thiết kế ma trận kiểm thử có thể tái hiện lỗi trên iPhone/iPad, nhiều scene, offline, thay đổi quyền trong Settings, process termination và bản Release.

Trong **MOBILE_APPLICATION_DEVELOPMENT**, việc xây dựng và phát hành ứng dụng iOS đòi hỏi làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền. Một trong những lỗi khó tìm nhất là: **màn hình trông vẫn bình thường khi đang dùng, nhưng sai ngay sau khi người dùng rời ứng dụng rồi quay lại**. Ví dụ, phiếu đã đồng bộ vẫn mang nhãn “Chờ gửi”, camera hiển thị màu đen sau khi cấp lại quyền, hoặc danh sách nhảy về dữ liệu trước đó vì một network request cũ trả về muộn.

**Nguyên tắc chẩn đoán:** *trở về foreground chỉ là một sự kiện cần đối chiếu lại các giả định về trạng thái*, không phải tín hiệu chắc chắn rằng mọi dữ liệu phải tải lại, mọi tài nguyên phải tái tạo, hoặc ứng dụng có thời gian thực thi vô hạn.

## 1. “Quay về foreground” thực sự có nghĩa gì?

Một chuỗi tương tác thường thấy:

```text
Người dùng đang thao tác
  → scene mất active (inactive)
  → scene chuyển background
  → iOS có thể đình chỉ tiến trình
  → người dùng quay lại
  → scene foreground nhưng có thể còn inactive
  → scene active và có thể nhận tương tác
```

Đây là **kịch bản điển hình**, không phải chuỗi callback được bảo đảm cho mọi tình huống. Người dùng kéo Control Center rồi đóng lại có thể khiến scene trở thành inactive rồi active mà **không hề vào background**. Khi hệ điều hành chấm dứt tiến trình, lần mở tiếp theo là một **cold launch**, không phải “tiếp tục đối tượng đang sống trong RAM”.

### 1.1. Các mức vòng đời không được đánh đồng

| Mức | Đối tượng/sự kiện tiêu biểu | Lỗi thường xảy ra khi hiểu sai |
| --- | --- | --- |
| **Tiến trình/application** | `UIApplicationDelegate`, khởi chạy tiến trình, đăng ký dịch vụ chung. | Đặt logic giao diện của tất cả cửa sổ vào một `window` duy nhất; mất dữ liệu khi process death. |
| **Scene/window** | `UISceneDelegate`, `UIWindowScene`, SwiftUI `scenePhase`. | Xem một cửa sổ inactive là cả ứng dụng đã ngừng; refresh tất cả màn hình vì một scene active. |
| **View/controller** | `viewWillAppear`, `viewDidAppear`, SwiftUI `onAppear`, `.task`. | Chạy request nhiều lần khi view xuất hiện, dù scene không thay đổi. |
| **Phiên nghiệp vụ** | Đăng nhập, token, phiên kết nối, quyền truy cập. | Tin token/quyền trước lúc background vẫn còn hợp lệ. |
| **Dữ liệu bền vững** | Database, file, outbox offline, metadata đồng bộ. | Dùng `@State` hoặc biến của controller như nguồn dữ liệu duy nhất. |

Trong ứng dụng nhiều cửa sổ trên iPad, **scene A** có thể active trong khi **scene B** đang inactive/background. Một callback của B không có nghĩa toàn bộ tiến trình phải đăng xuất hoặc đóng repository dùng chung.

### 1.2. Foreground không tự bảo đảm điều gì?

- Không bảo đảm mạng đang có kết nối hoặc server sẵn sàng.
- Không bảo đảm quyền camera/vị trí/Photos/notifications còn như trước.
- Không bảo đảm token đăng nhập chưa hết hạn, tài khoản chưa đổi hoặc dữ liệu server không đổi.
- Không bảo đảm Task đã chạy trước lúc vào nền còn hoạt động.
- Không bảo đảm một background task đã thực sự được hệ thống thực thi.
- Không bảo đảm view/controller trước đó vẫn tồn tại sau process termination.
- Không bảo đảm mọi SDK camera, BLE hoặc stream tự khởi động lại khi scene active.

Vì vậy, thay vì gọi `reloadEverything()` một cách vô điều kiện, hãy xác định **trạng thái nào có thể đã thay đổi khi ứng dụng vắng mặt**, ai sở hữu trạng thái đó và cần xác minh bằng nguồn nào.

## 2. Bản đồ nguyên nhân: từ triệu chứng đến lớp bị lỗi

| Triệu chứng khi trở lại foreground | Giả thuyết đầu tiên | Bằng chứng cần tìm |
| --- | --- | --- |
| Danh sách cũ hoặc số phiếu pending không cập nhật. | UI không nhận thông báo từ repository; cache chưa được invalidated; refresh chưa chạy. | Thời điểm DB thay đổi, subscription và snapshot được render. |
| Spinner chạy mãi, nút bị vô hiệu. | Task bị hủy/treo nhưng trạng thái `isLoading` không được reset; một đường lỗi thiếu xử lý. | Log begin/end/cancel của request và các nhánh `defer`. |
| Dữ liệu mới hiện một lúc rồi quay về dữ liệu cũ. | Hai request trả về sai thứ tự; kết quả cũ ghi đè state mới. | Request ID/generation, thời điểm bắt đầu và hoàn tất. |
| Camera đen hoặc preview dừng. | Session đã ngắt khi inactive nhưng không resume đúng; quyền thay đổi; session bị interruption. | Trạng thái authorization và `AVCaptureSession` tại thời điểm active. |
| Bấm Lưu tạo hai phiếu. | Event active/onAppear đăng ký nhiều observer hoặc retry không idempotent. | Số subscription, request ID nghiệp vụ, log tạo bản ghi. |
| Quay lại từ Settings nhưng UI vẫn báo có quyền. | Chỉ dùng biến `hasPermission` lưu trong RAM, không truy vấn lại API quyền. | So sánh quyền thực tế với state đang hiển thị. |
| Tự bật màn hình đăng nhập dù phiên còn hợp lệ. | Lỗi refresh token/race giữa kiểm tra phiên và lời gọi API. | Auth state trước/sau resume, response code, thứ tự refresh token. |
| Điều hướng nhảy về màn hình gốc. | Scene hoặc view được khởi tạo lại; route chỉ lưu tạm; identity SwiftUI thay đổi. | Cold/warm launch, scene session, route được restore. |
| Một cửa sổ cập nhật, cửa sổ khác không. | State bị sở hữu trong view thay vì repository chia sẻ; observer gắn sai scene. | Các instance model, nguồn dữ liệu, số scene. |
| Foreground giật hoặc hao pin. | Nhiều task refresh, decode ảnh hoặc rebuild UI đồng thời. | Instruments CPU/allocations, số request, khung hình. |

**Cẩn thận với kết luận vội:** nhìn thấy dữ liệu cũ không đủ chứng minh lỗi mạng; thấy spinner không tắt không đủ chứng minh iOS đã “đóng task”. Luôn truy vết **thời điểm, owner, nguồn sự thật, response và state đang render**.

## 3. Lập timeline trước khi sửa mã

Một lỗi chỉ xuất hiện khi người dùng quay lại thường có nhiều sự kiện bất đồng bộ. Hãy ghi lại timeline tối thiểu:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Scene/UI
    participant M as ViewModel
    participant R as Repository/DB
    participant API as Server
    U->>S: Mở phiếu đang chờ đồng bộ
    S->>M: Bắt đầu tải A
    M->>API: Request A
    U->>S: Chuyển ứng dụng về nền
    Note over S,M: Scene background; Task có thể bị hủy/đình chỉ
    R-->>M: Local DB có dữ liệu mới
    U->>S: Quay về foreground
    S->>M: Kiểm tra và tải B
    M->>API: Request B
    API-->>M: Response B (mới)
    M-->>S: Render B
    API-->>M: Response A (cũ, đến muộn)
    Note over M,S: Nếu không chặn kết quả cũ, UI bị ghi đè
```

Đây là một kịch bản giả định phục vụ chẩn đoán: trong thực tế, request có thể bị hủy, timeout, khởi chạy lại hoặc server thay đổi dữ liệu. Điều cần ghi là **quan hệ nhân quả**.

### 3.1. Các dấu mốc quan trọng

| Mốc | Thông tin nên ghi |
| --- | --- |
| Trước khi rời app | Scene ID, màn hình, ID dữ liệu đang xem (ẩn danh hóa), trạng thái mạng/phiên, các Task đang chạy. |
| Scene inactive/background | Callback nào chạy; task nào bị cancel; camera/observer nào dừng. |
| Lúc người dùng vắng mặt | Có thay đổi mạng, quyền trong Settings, server state hoặc quá trình đồng bộ không? |
| Scene foreground/active | Callback nào chạy; có khởi tạo scene/view mới; repository và quyền được đọc lại không? |
| Mọi request | Request ID, generation, nguồn local/remote, start/end/cancel, lỗi hoặc kết quả được nhận. |
| Kết quả render | State nào được chấp nhận, request nào bị bỏ qua do quá cũ, còn loading hay không. |

**Không ghi token, nội dung phiếu, email, số điện thoại hoặc dữ liệu định danh nhạy cảm** vào log. Dùng ID kiểm thử/ẩn danh, category log rõ ràng và cài đặt privacy thích hợp. Trong bản Release, nên giữ telemetry tối thiểu để chẩn đoán mà không làm rò rỉ thông tin.

### 3.2. Tách “không có event” với “event xử lý sai”

Nếu callback không xuất hiện, cần xác minh:

1. Người dùng **thực sự chuyển scene sang background** hay chỉ sang inactive?
2. Ứng dụng dùng **UIKit scene lifecycle** hay SwiftUI `App`? Callback có được đặt đúng owner?
3. Scene có tồn tại lại hay tiến trình vừa cold launch?
4. Có nhiều scene khiến log chỉ ghi sự kiện của cửa sổ khác không?
5. Có phải callback thuộc **view** nhưng view hiện tại đã bị thay/không còn trong cây?

Nếu callback xuất hiện nhưng UI sai, điều tra tiếp **task, state và nguồn dữ liệu**. Không giải quyết bằng cách chép cùng một lời gọi refresh vào `viewDidAppear`, `sceneDidBecomeActive` và `applicationDidBecomeActive` mà không có cơ chế hợp nhất.

## 4. UIKit: nghe đúng callback của scene

Trong ứng dụng UIKit sử dụng scene, những điểm thường liên quan:

| Callback | Ý nghĩa | Điều nên làm khi liên quan |
| --- | --- | --- |
| `sceneWillEnterForeground(_:)` | Scene chuẩn bị vào foreground từ background. | Chuẩn bị hiển thị, có thể đánh dấu dữ liệu cần đối chiếu. |
| `sceneDidBecomeActive(_:)` | Scene có thể nhận tương tác. | Kiểm tra quyền, trạng thái session, resume tài nguyên chỉ phục vụ scene và làm mới có kiểm soát. |
| `sceneWillResignActive(_:)` | Scene sắp mất active, có thể chỉ là gián đoạn ngắn. | Tạm dừng hành động/camera nhạy thời điểm khi cần. |
| `sceneDidEnterBackground(_:)` | Scene vào nền. | Dọn preview, lưu state UI nhẹ; **không đợi đến đây mới lưu dữ liệu nghiệp vụ**. |
| `scene(_:willConnectTo:options:)` | Scene kết nối hoặc được tái tạo. | Dựng UI, nhận deep link/restore route, đọc lại dữ liệu. |

Trên ứng dụng **không dùng scene lifecycle**, callback cấp `UIApplicationDelegate` có thể đảm nhiệm việc theo dõi trạng thái ứng dụng. Không được coi `applicationDidBecomeActive(_:)` và `sceneDidBecomeActive(_:)` là cùng một sự kiện bắt buộc chạy cùng lúc cho mọi cấu hình. Trong app có nhiều scene, logic điều hướng và refresh giao diện nên gắn với **scene đang dùng**.

### 4.1. Mẫu SceneDelegate định tuyến sự kiện

```swift
import UIKit

@MainActor
protocol ScenePresentationLifecycle: AnyObject {
    func resumeVisibleContent()
    func pauseVisibleContent()
}

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    weak var presentationOwner: (any ScenePresentationLifecycle)?

    func sceneDidBecomeActive(_ scene: UIScene) {
        presentationOwner?.resumeVisibleContent()
    }

    func sceneWillResignActive(_ scene: UIScene) {
        presentationOwner?.pauseVisibleContent()
    }

    func sceneDidEnterBackground(_ scene: UIScene) {
        // Lưu trạng thái điều hướng nhỏ của scene nếu cần.
        // Không chỉ đến đây mới ghi phiếu vào database.
    }
}
```

Ví dụ tập trung vào **chuyển sự kiện**; `presentationOwner` phải được gán cho đúng coordinator/controller khi tạo scene, còn window/root UI được tạo theo cấu hình dự án. Việc dùng tham chiếu `weak` giúp tránh SceneDelegate tự giữ controller lâu ngoài ý muốn nhưng **không** thay việc quản lý đăng ký/tài nguyên.

**Không đặt `UIApplication.shared.connectedScenes.first` làm “scene hiện tại”**: thứ tự tập scene không xác định ý định người dùng. Hãy lấy scene từ cửa sổ, controller hoặc ngữ cảnh sự kiện thực tế.

### 4.2. ViewDidAppear có thay cho sceneDidBecomeActive không?

Không. Một màn hình UIKit có thể gọi `viewDidAppear` khi push/present hoặc chuyển tab **trong lúc scene vẫn active**. Ngược lại, scene active lại không bảo đảm mọi controller trong navigation stack đều xuất hiện lại. Nếu cần làm mới dữ liệu khi user **quay về ứng dụng**, nên có cơ chế:

- Cấp scene gửi tín hiệu “có thể cần refresh”.
- Presentation owner của **màn hình đang hiển thị** quyết định có reload hay không.
- Repository đảm bảo không phát nhiều request trùng vô ích khi nhiều observer cùng yêu cầu.

Đừng tạo một observer mới trong mỗi lần `viewDidAppear` mà không hủy; sau nhiều lần vào/ra foreground, callback có thể được gọi nhiều lần cho một sự kiện.

## 5. SwiftUI: scenePhase không phải onAppear

Trong SwiftUI, `@Environment(\.scenePhase)` giúp quan sát trạng thái scene ở ngữ cảnh phù hợp, với các giá trị `.active`, `.inactive`, `.background`.

```swift
import SwiftUI

struct PendingOrdersScreen: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var lastTransition = "Chưa xác định"

    var body: some View {
        Text(lastTransition)
            .onChange(of: scenePhase) { phase in
                switch phase {
                case .active:
                    lastTransition = "Scene hoạt động"
                    // Gửi yêu cầu đối chiếu state qua model/repository.
                case .inactive:
                    lastTransition = "Scene tạm không active"
                case .background:
                    lastTransition = "Scene ở nền"
                    // Dừng tương tác UI nếu cần.
                @unknown default:
                    lastTransition = "Trạng thái khác"
                }
            }
    }
}
```

Ví dụ dùng overload `onChange(of:perform:)` phù hợp với nhiều dự án hỗ trợ iOS 16; các phiên bản SDK mới còn có overload khác. Không sao chép một mẫu `onChange` mà không kiểm tra deployment target và Swift toolchain của dự án.

### 5.1. Sự khác nhau giữa các hook SwiftUI

| Hook | Khi nào nên dùng | Điều không được giả định |
| --- | --- | --- |
| `.onAppear` | View xuất hiện trong cây, bắt đầu công việc gắn với view. | Không đồng nghĩa app vừa foreground; có thể gọi nhiều lần do điều hướng. |
| `.onDisappear` | Dừng animation hoặc công việc trình bày khi view rời cây. | Không được bảo đảm trước process termination. |
| `.task` | Tác vụ bất đồng bộ gắn với vòng đời view. | Không tự chạy bền vững qua lúc app bị chấm dứt. |
| `.task(id:)` | Chạy lại theo identity/giá trị điều khiển. | Không tự chống duplicate requests nếu id thay đổi liên tục. |
| `.onChange(of: scenePhase)` | Phản hồi việc scene đổi trạng thái. | Không phải phương án lưu dữ liệu quan trọng duy nhất. |
| `@SceneStorage` | Khôi phục giá trị UI nhỏ theo scene khi hệ thống hỗ trợ. | Không thay cơ sở dữ liệu, outbox offline hoặc ghi giao dịch. |

Với iPad đa cửa sổ, hãy hiểu **phạm vi của môi trường scenePhase tại vị trí quan sát**. Quan sát trong một cây view thuộc scene thường phù hợp để quản lý UI của scene đó; state ở cấp ứng dụng có thể có ngữ nghĩa tổng hợp khác. Không dùng một cờ global `isForeground` để chỉ huy camera của mọi cửa sổ.

## 6. Một chiến lược làm mới an toàn khi active

### 6.1. Phân loại dữ liệu trước khi refresh

| Loại | Nguồn sự thật | Hành vi khi scene active |
| --- | --- | --- |
| **UI state nhỏ**: filter, tab, focus, route | State thuộc scene và cơ chế restore thích hợp. | Khôi phục khi hợp lệ; không reset vô điều kiện. |
| **Phiếu đã lưu trên thiết bị** | Repository/database cục bộ. | Đọc/quan sát snapshot mới nhất; tránh lấy API response cũ đè dữ liệu local chưa gửi. |
| **Trạng thái đồng bộ** | Outbox + trạng thái server xác nhận. | Hiện pending cho tới khi server xác nhận; lên lịch thử lại theo điều kiện. |
| **Quyền camera/vị trí/Photos** | API authorization của hệ điều hành. | Truy vấn trạng thái hiện tại khi chuẩn bị dùng; xử lý bị từ chối/thu hồi. |
| **Trạng thái đăng nhập** | Auth service và credential store theo chính sách. | Kiểm tra hạn phiên khi có nhu cầu; refresh token có phối hợp. |
| **Ảnh/camera session** | Adapter SDK và quyền/owner màn hình. | Resume/reconfigure nếu cần, quan sát interruption, tránh tạo nhiều session. |
| **Dữ liệu server/cache** | Repository với metadata freshness. | Làm mới khi quá hạn/được invalidated, hoặc do người dùng chủ động kéo tải lại. |

Khi application trở lại, có thể **hiển thị dữ liệu local ngay** để màn hình không trắng, đồng thời kiểm tra server nếu cần. Trạng thái “Đã lưu trên thiết bị” không tự biến thành “Đã đồng bộ” chỉ vì có mạng: cần **xác nhận của server** và cập nhật repository.

### 6.2. Chống tải trùng và phản hồi về sai thứ tự

Với một màn hình thường xuyên refresh, cần xử lý ít nhất ba vấn đề:

1. **Duplicate:** `.task`, `.onChange(scenePhase)` và thao tác “Thử lại” cùng gọi refresh.
2. **Cancellation:** người dùng rời màn hình khi request đang chạy; API có thể hủy hoặc vẫn trả kết quả.
3. **Stale response:** request A khởi chạy trước B nhưng hoàn tất sau B; kết quả A không được ghi đè trạng thái mới.

Các cách giải quyết gồm:

- **Single-flight/coalescing** ở repository cho nhiều scene cùng yêu cầu một nguồn dữ liệu.
- **Generation/request ID** ở tầng trình bày để chấp nhận chỉ kết quả còn hợp lệ.
- **Task cancellation** khi công việc chỉ phục vụ view đã rời đi.
- **Last-updated/version/ETag** hoặc cơ chế kiểm soát xung đột ở data layer.
- **Tách local state khỏi remote snapshot:** không cho một response remote cũ xoá phiếu pending chưa được server ghi nhận.

Không coi cancellation là đủ: một SDK callback cũ hoặc network layer không kiểm tra cancellation vẫn có thể trả kết quả; lúc đó generation check ngăn ghi đè.

### 6.3. Ví dụ Swift: chỉ nhận kết quả refresh mới nhất

```swift
import Foundation
import SwiftUI

struct PendingSummary: Sendable {
    let pendingCount: Int
}

protocol PendingStore: Sendable {
    func loadLocalSummary() async throws -> PendingSummary
}

@MainActor
final class PendingSummaryModel: ObservableObject {
    @Published private(set) var pendingCount = 0
    @Published private(set) var isRefreshing = false
    @Published private(set) var errorMessage: String?

    private let store: any PendingStore
    private var refreshTask: Task<Void, Never>?
    private var generation = 0

    init(store: any PendingStore) {
        self.store = store
    }

    func refreshForVisibleScene() {
        generation += 1
        let expected = generation
        refreshTask?.cancel()
        isRefreshing = true

        refreshTask = Task { [weak self] in
            guard let self else { return }
            defer {
                if self.generation == expected {
                    self.isRefreshing = false
                    self.refreshTask = nil
                }
            }

            do {
                let summary = try await self.store.loadLocalSummary()
                guard !Task.isCancelled,
                      self.generation == expected else {
                    return
                }
                self.pendingCount = summary.pendingCount
                self.errorMessage = nil
            } catch is CancellationError {
                // Không báo lỗi cho một lần hủy có chủ đích.
            } catch {
                guard !Task.isCancelled,
                      self.generation == expected else {
                    return
                }
                self.errorMessage =
                    "Không đọc được số phiếu chờ. Hãy thử lại."
            }
        }
    }

    func pausePresentationWork() {
        generation += 1
        refreshTask?.cancel()
        refreshTask = nil
        isRefreshing = false
    }
}
```

Mẫu trên:

- Dùng `@MainActor` để điều phối state xuất hiện trên UI.
- Hủy lần tải trước khi tải mới; `generation` giúp loại kết quả đến muộn.
- Tắt loading trong `defer` **chỉ nếu task còn là lần mới nhất**.
- Bỏ qua `CancellationError` khi hủy có chủ đích, không báo “Mất mạng” sai.
- Chỉ tải **summary từ kho cục bộ**; tác vụ mạng đồng bộ nghiệp vụ phải có owner riêng.

**Phạm vi ví dụ:** `PendingStore` cần implementation thật, ví dụ actor đọc database; UI không được trực tiếp thay thế dịch vụ nền bằng `refreshTask`. `Task { [weak self] ... }` có thể vẫn giữ `self` mạnh sau khi `guard let self` trong thời gian `await`; cancellation và quyền sở hữu vẫn cần kiểm soát. Đối với thao tác refresh cùng một dữ liệu từ nhiều scene, nên hợp nhất ở repository nếu chi phí cao, không tạo nhiều request trùng.

Sử dụng model trong SwiftUI:

```swift
import SwiftUI

struct PendingSummaryScreen: View {
    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var model: PendingSummaryModel

    init(store: any PendingStore) {
        _model = StateObject(
            wrappedValue: PendingSummaryModel(store: store)
        )
    }

    var body: some View {
        VStack(spacing: 12) {
            Text("Phiếu chờ đồng bộ: \(model.pendingCount)")

            if model.isRefreshing {
                ProgressView("Đang kiểm tra dữ liệu…")
            }
            if let message = model.errorMessage {
                Text(message)
                    .foregroundStyle(.secondary)
            }
            Button("Kiểm tra lại") {
                model.refreshForVisibleScene()
            }
        }
        .padding()
        .task {
            // Lần hiển thị đầu tiên.
            model.refreshForVisibleScene()
        }
        .onChange(of: scenePhase) { phase in
            switch phase {
            case .active:
                // Có thể trùng với .task; model loại kết quả cũ.
                model.refreshForVisibleScene()
            case .background:
                // Chỉ hủy công việc trình bày của scene.
                model.pausePresentationWork()
            case .inactive:
                break
            @unknown default:
                break
            }
        }
    }
}
```

Với production, có thể tránh tải trùng hoàn toàn bằng chính sách freshness hoặc một hàm `refreshIfNeeded` ở model/repository, thay vì luôn restart task như ví dụ. Không hủy **một giao dịch đã cam kết lưu** hoặc hàng đợi đồng bộ chỉ vì màn hình không còn hiển thị.

## 7. Nhận diện và xử lý các lỗi bất đồng bộ phổ biến

### 7.1. Lỗi A: loading không bao giờ tắt

Ví dụ phản mẫu:

```swift
isLoading = true
do {
    items = try await repository.load()
    isLoading = false
} catch {
    errorText = "Không tải được"
    // Quên isLoading = false ở nhánh lỗi.
}
```

Khi người dùng vào nền hoặc request timeout, UI hiển thị spinner vô hạn. Với logic phù hợp, dùng `defer` để cập nhật loading và phân biệt `CancellationError` khỏi lỗi thật; nếu có nhiều request song song, chỉ task sở hữu state hiện tại mới được kết thúc loading.

### 7.2. Lỗi B: cập nhật UI từ callback không đúng actor

SDK camera, networking hoặc callback delegate có thể gọi từ luồng không phải main thread. Cập nhật trực tiếp UIKit/SwiftUI observable state từ luồng đó có thể gây cảnh báo, lỗi hiển thị hoặc race.

```swift
// Trong callback của SDK, ngoài main actor:
Task { @MainActor in
    // Kiểm tra view/model còn là owner hợp lệ,
    // rồi cập nhật trạng thái trình bày.
    presentationModel.applyAuthorizationStatus()
}
```

Đoạn ví dụ dùng `presentationModel` như một phụ thuộc được inject; phương thức phải tự kiểm tra state/permission cần thiết. Không giữ toàn bộ ảnh/video trên MainActor để xử lý nặng — chỉ chuyển **kết quả nhỏ dùng để render**.

### 7.3. Lỗi C: cài nhiều observer khi quay về

Phản mẫu: cứ `sceneDidBecomeActive` là gọi `NotificationCenter.default.addObserver(...)` nhưng không giữ token/hủy đăng ký. Sau năm lần foreground, một sự kiện có thể kích hoạt năm callback, dẫn đến nhiều request và màn hình nhấp nháy.

Hướng xử lý:

- Đăng ký một lần tại owner phù hợp rồi hủy khi owner kết thúc.
- Nếu subscribe theo `viewWillAppear` thì unsubscribe theo mốc kết thúc tương ứng; **không giữ controller qua closure mạnh**.
- Với Combine/AsyncSequence, quản lý subscription/task theo lifecycle và tránh tạo listener ngoài ý muốn.
- Dùng Instruments/Memory Graph khi màn hình cũ không được giải phóng hoặc số callback tăng theo số lần nền/foreground.

### 7.4. Lỗi D: cảnh báo “đã đồng bộ” quá sớm

Một Task gọi `enqueueSync()` thành công có thể chỉ có nghĩa **đã xếp hàng**, không phải server đã xác nhận dữ liệu. Sau khi app trở lại:

- `pending` vẫn là pending nếu chưa có xác nhận backend.
- `syncing` chỉ áp dụng khi đang có thao tác gửi thực tế và có thể thay đổi sau process death.
- `synced` phải dựa trên điều kiện xác nhận từ repository/server.
- Retry nên có **idempotency key**, version hoặc quy tắc chống tạo bản ghi trùng.

Trạng thái UI tốt tách rõ **đã ghi trên thiết bị** và **đã gửi thành công**.

## 8. Quyền truy cập và SDK gốc sau khi từ Settings quay lại

Người dùng có thể chuyển sang ứng dụng Settings để bật/tắt Camera, Photos, Location, Bluetooth hoặc Notifications rồi quay lại ứng dụng. Mọi biến `isCameraAllowed` lưu từ trước có thể đã lỗi thời.

### 8.1. Camera: kiểm tra authorization và trạng thái session

```swift
import AVFoundation

func currentCameraState() -> AVAuthorizationStatus {
    AVCaptureDevice.authorizationStatus(for: .video)
}

func canStartCameraNow() -> Bool {
    currentCameraState() == .authorized
}
```

Nếu permission bị từ chối hoặc restricted, hiển thị giải thích và đường thao tác phù hợp; **không mở camera** cho đến khi điều kiện API thỏa mãn. Nếu đã được cấp quyền mà preview vẫn đen, tiếp tục kiểm tra:

1. `AVCaptureSession` có tồn tại và được cấu hình hợp lệ không?
2. Có nhận thông báo interruption hay runtime error của capture session không?
3. Có sự cạnh tranh với một scene khác hoặc ứng dụng khác đang sử dụng camera không?
4. `startRunning()`/`stopRunning()` được gọi trên hàng đợi điều phối camera phù hợp, không chặn main thread không?
5. Có tạo lại nhiều phiên camera khi `.active` được gọi liên tiếp không?

**Cấp lại quyền không phải bằng chứng phiên capture cũ tự resume**. Trạng thái quyền và trạng thái phần cứng/SDK là hai lớp khác nhau. Các callback của camera nên được chuyển về actor phù hợp khi cập nhật UI.

### 8.2. Photos, location, notifications và Bluetooth

| Tài nguyên | Trạng thái nên đối chiếu | Điểm UX cần chú ý |
| --- | --- | --- |
| Photos | Phạm vi quyền hiện tại, chọn ảnh theo picker hay API đọc thư viện trực tiếp. | Quyền limited không đồng nghĩa thấy mọi ảnh. |
| Location | `CLAuthorizationStatus` và độ chính xác được phép theo trường hợp dùng. | When In Use/Always là khác nhau; không tự động bật tracking nền. |
| Notifications | Authorization qua `UNUserNotificationCenter` và cài đặt hiển thị. | Có APNs token không chắc có banner; Settings có thể tắt alert. |
| Bluetooth | Trạng thái Core Bluetooth manager và quyền theo API/OS. | Bluetooth được bật lại không đồng nghĩa thiết bị đã reconnect. |
| Camera/microphone | Authorization và session/thiết bị thực tế. | Tránh UI báo đang quét khi session đã ngắt. |

Các API có phiên bản và quy tắc riêng; trước khi dùng, kiểm tra deployment target và hợp đồng SDK thực tế. Không thêm mọi capability/permission chỉ vì muốn “thử lại khi foreground”.

### 8.3. Session đăng nhập và credential

Nếu người dùng trở lại sau một thời gian, access token có thể hết hạn, nhưng không phải lúc nào cũng phải điều hướng ngay đến Login:

- Đọc trạng thái phiên từ **auth service** và kho credential phù hợp.
- Nếu API cần token mới, phối hợp **một** luồng refresh để tránh nhiều màn hình cùng refresh/revoke.
- Chỉ điều hướng sang login khi đã xác định phiên không thể tiếp tục theo chính sách.
- Không lưu access token trong `@SceneStorage` hoặc in token vào log.
- Khi account thay đổi, invalidate cache và cập nhật mọi scene theo nguồn trạng thái session chung.

Một race điển hình: scene A quyết định “hết phiên” từ response 401 cũ, trong khi scene B vừa refresh token thành công. Quy tắc nhất quán ở auth service giúp tránh bị đá về login sai.

## 9. Offline, đồng bộ và hành vi background không thể bảo đảm

iOS có thể đình chỉ hoặc chấm dứt tiến trình khi app ở nền. `BGTaskScheduler`, background `URLSession` và những background modes hợp lệ là **cơ chế theo điều kiện hệ thống**, không phải bảo đảm công việc sẽ chạy ngay khi mạng trở lại.

### 9.1. Đường đi trạng thái nên có

```mermaid
stateDiagram-v2
    [*] --> LocalPending: Lưu phiếu vào database
    LocalPending --> Sending: Bộ đồng bộ có cơ hội chạy
    Sending --> Synced: Server xác nhận
    Sending --> LocalPending: Mất mạng / timeout / bị hủy
    LocalPending --> LocalPending: Process death / mở app lại
    Synced --> [*]
```

Một phiếu ở `LocalPending` có thể tồn tại nhiều lần foreground/background; UI nên phản ánh điều đó và không nói “Đã đồng bộ” nếu chưa có ack.

### 9.2. Khi foreground trở lại, nên làm gì?

1. Đọc snapshot cục bộ để hiển thị ngay.
2. Xác minh phiên người dùng và quyền cần thiết khi có thao tác liên quan.
3. Kiểm tra xem repository có thay đổi trong lúc scene không active không (do scene khác, notification, tác vụ nền hoặc đồng bộ trước đó).
4. Quyết định refresh remote dựa trên freshness, connectivity và chính sách sản phẩm; tránh gửi hàng loạt request từ nhiều scene.
5. Nếu có hàng đợi, thử/sắp lịch lại theo cách **idempotent** và API nền phù hợp; không khẳng định iOS sẽ thực thi tức thì.
6. Cập nhật UI theo **trạng thái nguồn sự thật**; xử lý lỗi và stale response.

**Không làm:** khi `sceneDidBecomeActive` nhận sự kiện, tạo ngay một bản ghi mới hoặc lặp gửi tất cả phiếu mà không có cơ chế chống trùng. Việc mở UI nhiều lần không phải tín hiệu nghiệp vụ “tạo giao dịch mới”.

### 9.3. Process death là bài kiểm tra bắt buộc

Giả sử trước khi background, form đang sửa một phiếu nhưng chưa lưu:

- Nếu chỉ giữ trong `@State`, dữ liệu có thể mất khi tiến trình bị chấm dứt.
- `@SceneStorage` chỉ hỗ trợ một số state UI nhỏ, không phải cơ chế lưu phiếu quan trọng.
- Nếu yêu cầu không mất bản nháp, cần **autosave/explicit save** xuống kho bền vững với trạng thái rõ ràng.
- Khi cold launch, app phải khôi phục từ DB và xác minh route; đừng kỳ vọng callback “trở lại active” của instance cũ.

Vì vậy **phục hồi dữ liệu** và **resume scene** cần được kiểm thử thành hai khả năng riêng.

## 10. Foreground với nhiều cửa sổ trên iPad

Một ứng dụng có thể có hai window scene:

```text
Application / Process
  Repository + Session + Sync service (dùng chung)
  Scene A: danh sách phiếu, filter = "pending"
  Scene B: màn hình chi tiết phiếu #42, camera preview
```

Người dùng đang thao tác tại scene A, scene B mất active. Nếu mọi scene dùng một singleton `isActive`, scene A có thể vô tình dừng camera của B không đúng thời điểm, hoặc một scene vừa active khiến cả hai danh sách reload. Hướng đúng:

- **Scene-specific presenter:** điều hướng, filter, focus, camera preview của chính scene đó.
- **Repository dùng chung:** dữ liệu phiếu và trạng thái đồng bộ có một nguồn sự thật nhất quán.
- **Auth/permission service:** biểu diễn quyền thực tế và phiên toàn ứng dụng, có sự kiện cập nhật cho scene quan tâm.
- **Sync engine:** hoạt động độc lập với controller đang hiển thị, có hàng đợi bền vững.
- **Event deduplication:** một bản ghi đổi trạng thái chỉ cần xử lý theo ID/version dù nhiều scene cùng quan sát.

### 10.1. Ví dụ xung đột hai cửa sổ

Scene A chỉnh số lượng sản phẩm từ 5 thành 6, scene B vẫn đang hiện 5 vì cache riêng. B quay về foreground và lưu lại 5. Nếu repository không có version check, dữ liệu mới ở A bị ghi đè.

Giải pháp có thể là:

1. Repository công bố thay đổi để mọi scene render state mới.
2. Khi người dùng sửa, lưu kèm version/updatedAt phù hợp và kiểm tra xung đột.
3. Nếu bản B đã lỗi thời, thông báo để người dùng tải/giải quyết thay vì âm thầm ghi đè.
4. Chỉ thực hiện ghi khi người dùng chủ động xác nhận hoặc theo autosave có điều kiện, không dùng sự kiện active làm lệnh lưu.

**Foreground refresh không phải cơ chế giải quyết xung đột dữ liệu**; nó chỉ tạo cơ hội phát hiện dữ liệu mới, còn chính sách ghi phải nằm trong domain/repository.

## 11. Công cụ và log để chẩn đoán

### 11.1. Dùng os.Logger

```swift
import os

private let lifecycleLog = Logger(
    subsystem: "com.example.inventory",
    category: "foreground-state"
)

// Gọi trong callback đã xác định đúng owner:
lifecycleLog.debug("Scene became active")
lifecycleLog.debug("Starting visible-state refresh")
lifecycleLog.debug("Local summary loaded")
```

Tên subsystem chỉ minh họa; đoạn dưới là các câu lệnh đặt **trong ngữ cảnh thực thi** của app. Khi production hóa, có thể ghi event ID và mốc thời gian đủ dùng nhưng không ghi token/PII. Với lỗi bất đồng bộ, cần phân biệt:

- `sceneActive`, `sceneInactive`, `sceneBackground`.
- `refreshStarted(generation)`, `refreshFinished(generation)`, `refreshCancelled(generation)`.
- `authStatusChanged`, `permissionRechecked`.
- `localSnapshotChanged`, `serverAckReceived`.
- `renderedVersion`: phiên bản state thực tế được trình bày.

Một hệ thống log tốt giúp trả lời: **có nhận sự kiện active không, ai bắt đầu refresh, kết quả nào được chấp nhận, UI lấy dữ liệu từ đâu?**

### 11.2. Công cụ thực tế

| Công cụ | Dùng để xem | Điều cần cảnh giác |
| --- | --- | --- |
| **Xcode Console / debugger** | Callback, log, breakpoint của scene/view, thứ tự cập nhật state. | Gắn debugger có thể thay đổi timing so với Release. |
| **Instruments – Time Profiler** | CPU và đoạn việc nặng khi trở lại foreground. | CPU cao có thể do decode/refresh không cần thiết, không chỉ GC/ARC. |
| **Instruments – Allocations/Leaks** | Bộ nhớ, instance bị giữ, xu hướng tăng sau nhiều chu kỳ. | Không có leak được công cụ phát hiện không chứng minh không có retain cycle. |
| **Xcode Memory Graph** | Closure/delegate/task giữ controller hoặc scene cũ. | Cần xác định owner hợp lệ trước khi gọi là leak. |
| **Network logging/proxy trong môi trường test** | Request trùng, response sai thứ tự, 401, retry, timeout. | Không log credentials/dữ liệu nhạy cảm; tuân thủ cấu hình ATS. |
| **XCTest/XCUITest** | Unit test state machine, UI navigation, lỗi do lifecycle khi có thể tự động hóa. | Một số tình huống OS/background cần thêm thử thủ công trên máy thật. |
| **Crash report + dSYM** | Lỗi chỉ xuất hiện ở bản phân phối. | Phải lưu symbol đúng build; không dùng dSYM của bản khác. |

### 11.3. Mẫu biên bản lỗi có thể tái hiện

```text
Thiết bị / OS: iPhone hoặc iPad; phiên bản iOS thực tế
Build: Debug / Release / TestFlight; commit và build number
Số scene: 1 hay nhiều cửa sổ
Điểm xuất phát: màn hình, dữ liệu cục bộ và trạng thái đăng nhập
Tác động: vào Settings / Control Center / Home / app khác
Thời gian ở nền và thay đổi: mạng, quyền, dữ liệu server
Timeline: inactive/background/foreground/active, request IDs
Kết quả thực tế: màn hình hoặc hành vi sai, stack trace nếu có
Kết quả mong đợi: trạng thái từ nguồn dữ liệu chính xác
Mức tái hiện: số lần lỗi / số lần thử trên cùng điều kiện
```

Thông tin phải đủ để người khác tái hiện mà **không chứa dữ liệu người dùng thật**. Đối chiếu trên cùng thiết bị/OS/build trước và sau sửa để tránh nhầm sự thay đổi điều kiện thử với hiệu quả của bản vá.

## 12. Ma trận kiểm thử foreground/background

| Kịch bản | Điều phải xác minh |
| --- | --- |
| 1. Mở Control Center rồi đóng ngay | Inactive → active có thể xảy ra mà không background; không tạo request/observer trùng. |
| 2. Nhấn Home, chờ rồi quay lại | Scene phản hồi chính xác; không mất phiếu đã lưu; không loading vô hạn. |
| 3. Chuyển sang Settings và **từ chối** camera | App đọc quyền hiện tại; không khởi chạy capture; có phản hồi rõ ràng. |
| 4. Chuyển sang Settings và **cấp lại** camera | Nếu quyền cho phép, cấu hình/resume session đúng; không tạo hai capture session. |
| 5. Chuyển giữa Wi‑Fi, mạng di động và offline | Snapshot local vẫn khả dụng; lỗi mạng được báo phù hợp; không đồng bộ giả. |
| 6. Một request chậm, vào nền rồi quay lại và gửi request mới | Response cũ không ghi đè kết quả mới; loading được tắt đúng generation. |
| 7. Đăng xuất/đổi tài khoản khi có nhiều scene | Mọi scene thay đổi trạng thái phiên nhất quán, không lộ cache tài khoản cũ. |
| 8. Có hai cửa sổ iPad, một scene vào nền | Chỉ UI scene đó tạm dừng; scene còn lại hoạt động đúng. |
| 9. Đóng/mở màn hình nhiều lần, chuyển nền 20 lần | Số observer/task/camera session không tăng không kiểm soát. |
| 10. Hệ điều hành chấm dứt tiến trình khi đang ở nền | Cold launch khôi phục data từ DB, không dựa callback hoặc in-memory Task. |
| 11. Phiếu đang pending sync, app bị dừng rồi mở lại | Trạng thái pending còn đúng; retry an toàn, không nhân đôi bản ghi. |
| 12. Quay lại từ notification/deep link | Điều hướng đến đúng scene/route, kiểm tra đăng nhập và quyền thực thể. |
| 13. Bản Release trên iPhone thật | Không phụ thuộc debugger, signing/quyền/SDK native hoạt động đúng. |

**Lưu ý phép thử:** người dùng **force-quit** app trong app switcher và hệ thống tự đình chỉ/thu hồi tiến trình là các điều kiện khác nhau, có thể ảnh hưởng đến background execution. Không dùng một cách “vuốt tắt app” để suy ra toàn bộ chính sách nền.

### 12.1. Unit test cho trình tự phản hồi cũ/mới

Một phép thử có ích cho ViewModel:

1. Tạo repository giả với hai lần tải: A và B.
2. Gọi `refreshForVisibleScene()` để bắt đầu A.
3. Giả lập background/active, bắt đầu B.
4. Trả kết quả B = 12 phiếu pending trước.
5. Trả A = 9 phiếu pending sau, dù A đã bị cancel.
6. Xác nhận UI giữ **12**, không quay về 9; loading kết thúc đúng và không có lỗi giả.

Phép thử phải kiểm soát trình tự completion, không phụ thuộc `sleep` không xác định. Có thể dùng repository test double với continuations/cơ chế điều khiển kết quả phù hợp Swift Concurrency, đồng thời xác nhận cancel/generation ở tầng model.

## 13. Tình huống thực tế: app giao hàng quay lại với ba thay đổi

**Giả định:** ứng dụng giao hàng trên iPhone cho phép nhân viên chụp ảnh, lưu phiếu offline và đồng bộ khi có mạng. Người dùng:

1. Mở đơn #42, chụp ảnh và lưu phiếu cục bộ; UI báo “Chờ đồng bộ”.
2. Rời ứng dụng vào Settings, tắt quyền Camera; trong lúc đó mạng Wi‑Fi bị ngắt.
3. Quay về app, camera preview vẫn hiển thị khung đen; nút Lưu quay liên tục.
4. Một request cũ trả về trạng thái “Đã đồng bộ” cho bản trước của đơn #42, trong khi ảnh mới vẫn đang pending local.

### 13.1. Phân tích theo từng lớp

| Lớp | Dấu hiệu | Cách kiểm tra |
| --- | --- | --- |
| Scene lifecycle | Người dùng vừa về từ Settings. | Có `.active`/`sceneDidBecomeActive`? Có cold launch không? |
| Authorization | Camera bị tắt trong Settings. | Đọc `AVCaptureDevice.authorizationStatus(for: .video)`, không dùng cờ cache. |
| Camera session | Preview đen. | Kiểm tra session interruption/error và điều kiện resume sau authorization. |
| Async task | Spinner chạy vô hạn. | Có cancellation/timeout? Mọi nhánh có reset `isSaving` không? |
| Repository/offline | Ảnh mới đã lưu local. | Phiếu pending, attachment tồn tại trên đĩa, có outbox entry không? |
| Server response | Response cũ nói “đã đồng bộ”. | Response ứng với version/operation nào? Có quyền ghi đè pending local không? |
| UI render | Nhãn trạng thái sai. | View quan sát nguồn nào, có generation/version check không? |

### 13.2. Hướng khắc phục

- Khi scene active, **kiểm tra lại authorization** và hiển thị trạng thái camera đúng; chỉ resume session nếu được phép.
- Đừng để thao tác lưu local phụ thuộc vào việc camera có thể restart nếu ảnh đã được ghi; nếu chưa ghi, báo rõ thao tác chưa hoàn tất.
- Với request tải phục vụ màn hình, hủy khi không còn cần và kiểm tra generation trước khi render.
- Repository giữ **thứ tự phiên bản và trạng thái pending**; response của bản cũ không được xác nhận ảnh mới đã sync.
- Spinner có đường thành công/lỗi/hủy rõ ràng; người dùng có thể thử lại an toàn.
- Chạy kiểm thử Debug và Release trên thiết bị thật, bao gồm từ chối/cấp lại permission và thay đổi mạng.

Đây không phải một lỗi đơn lẻ: **lỗi permission**, **lỗi trạng thái Task** và **lỗi đồng bộ phiên bản** có thể cùng xuất hiện sau một sự kiện foreground. Tách chúng giúp bản sửa có phạm vi rõ và kiểm thử được.

## 14. Bài tập thực hành

### Đề bài

Một nhóm phát triển ứng dụng kiểm kê iOS bằng SwiftUI, hỗ trợ iOS 16 trở lên. Ứng dụng có:

- Màn hình danh sách phiếu với bộ lọc “Chờ đồng bộ”.
- Màn hình quét mã dùng `AVCaptureSession`.
- Database cục bộ và bộ đồng bộ được quản lý độc lập với UI.
- Một phiên đăng nhập chung; iPad có thể mở hai cửa sổ.

Khi quay lại từ Settings, QA ghi nhận:

1. Đã bật lại quyền Camera nhưng preview vẫn đen.
2. Số phiếu pending chuyển từ 8 → 5 → 8 dù DB thực tế đang có 5.
3. Một cửa sổ đang xem chi tiết phiếu lại bị đưa về Login khi cửa sổ còn lại đang refresh token.
4. Sau năm lần nền/foreground, một thao tác gửi đi tạo năm lời gọi API.

### 14.1. Nhiệm vụ

1. Chỉ ra **lớp chịu trách nhiệm** cho từng triệu chứng: scene/view lifecycle, permission, SDK camera, auth service, repository, task/callback hoặc observer.
2. Lập timeline với `.inactive`, `.background`, `.active`, các request ID và thời điểm cập nhật DB/UI.
3. Viết pseudocode sử dụng **generation ID và cancellation** để kết quả remote cũ không ghi đè dữ liệu mới.
4. Mô tả nơi đăng ký và hủy observer để số callback không tăng theo số lần foreground.
5. Thiết kế chính sách **single-flight refresh token** cho hai scene, đồng thời bảo đảm một scene không tự điều hướng Login dựa trên response lỗi thời.
6. Đưa ra ít nhất tám ca kiểm thử để chứng minh bản sửa, gồm process death, Wi‑Fi offline, camera permission, iPad đa cửa sổ, Request A/B sai thứ tự và Release build.

### 14.2. Gợi ý tự đối chiếu

- **Camera đen:** kiểm tra quyền thực tế, session interruption và thao tác resume theo hợp đồng SDK. Foreground callback không tự mở quyền camera.
- **8 → 5 → 8:** hai request hoặc hai nguồn state đang ghi đè sai thứ tự; repository là nguồn sự thật, generation/version check bảo vệ UI.
- **Login sai:** nhiều scene cùng refresh token; một auth service điều phối luồng refresh và cập nhật phiên nhất quán, thay vì mỗi scene sở hữu trạng thái đăng nhập độc lập.
- **Năm lời gọi API:** có thể do observer được đăng ký lặp, nhiều scene cùng refresh hoặc retry thiếu deduplication; cần tìm bằng log trước khi chọn cách sửa.
- **Offline:** outbox và phiếu phải nằm trong kho bền vững; lỗi background không được làm mất dữ liệu, và không kết luận “đã đồng bộ” trước khi server xác nhận.
- **Kiểm thử:** dùng dữ liệu giả và request điều khiển được, theo dõi cả số callback, trạng thái màn hình và bản ghi server; phân biệt warm resume với cold launch.

## 15. Checklist chẩn đoán foreground trước khi phát hành

- [ ] Đã xác định đúng **scene**, **view** hoặc **application** phát sự kiện; không nhầm `onAppear` với foreground.
- [ ] Có timeline trước/sau background với request ID, nguồn dữ liệu và state render.
- [ ] Không dựa vào callback background hoặc `applicationWillTerminate` để lưu dữ liệu nghiệp vụ.
- [ ] Repository/database là nguồn sự thật cho phiếu offline và trạng thái đồng bộ.
- [ ] Có quy tắc freshness, deduplication, cancellation và chặn stale response.
- [ ] Loading/error/cancel có các đường kết thúc rõ ràng, không spinner vĩnh viễn.
- [ ] Quyền camera/location/Photos/notifications được kiểm tra lại khi có nhu cầu sử dụng.
- [ ] Native SDK được resume/dừng theo session thực tế và quyền của người dùng.
- [ ] Auth service xử lý việc refresh token dùng chung, không để các scene tự đá nhau về Login.
- [ ] Observer/Task/delegate được quản lý đúng vòng đời, không nhân lên sau nhiều lần foreground.
- [ ] Scene A và B giữ UI state riêng nhưng cùng quan sát repository nhất quán.
- [ ] Deep link và notification kiểm tra quyền truy cập trước khi điều hướng.
- [ ] Đã thử inactive không vào background, warm resume, cold launch, process termination và thay đổi mạng.
- [ ] Có kiểm thử trên iPhone/iPad thật, OS tối thiểu hỗ trợ và bản Release.
- [ ] Báo cáo lỗi ghi điều kiện tái hiện, bằng chứng, thay đổi đã sửa và kết quả đo lại.

**Ghi nhớ:** khi iOS đưa scene về foreground, **sự kiện lifecycle chỉ báo rằng ngữ cảnh tương tác có thể đã thay đổi**. Để chẩn đoán đúng, hãy lần theo **scene và view đang sống → quyền/phiên hiện tại → dữ liệu bền vững → các tác vụ bất đồng bộ → state thực sự render**. Thiết kế có nguồn sự thật rõ ràng, giới hạn thời gian sống của task và kiểm chứng phản hồi cũ/mới sẽ giúp ứng dụng phục hồi ổn định khi người dùng chuyển ứng dụng, thay đổi quyền, mất mạng hoặc bị hệ điều hành chấm dứt tiến trình.
