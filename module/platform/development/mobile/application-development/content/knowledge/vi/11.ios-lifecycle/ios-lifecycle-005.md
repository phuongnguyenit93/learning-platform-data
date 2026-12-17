# Quản lý tài nguyên theo vòng đời view và scene

## Mục tiêu và bối cảnh

Một màn hình iOS có thể mở camera, phát âm thanh, đăng ký nhận thông báo, tải dữ liệu mạng, theo dõi vị trí hoặc giữ kết nối tới một thiết bị Bluetooth. Khi người dùng chuyển tab, mở một sheet, đưa ứng dụng xuống nền hoặc mở cùng ứng dụng trong nhiều cửa sổ trên iPad, **tài nguyên có thể không còn cần thiết tại nơi đã khởi tạo**. Nếu mã vẫn giữ session, timer, observer và callback cũ, ứng dụng dễ hao pin, rò rỉ bộ nhớ, sử dụng camera sai thời điểm, cập nhật UI đã đóng hoặc làm mất dữ liệu chưa được lưu.

Bài thuộc chương **Vòng đời iOS** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào chọn giải pháp đa nền tảng. Trọng tâm là **xác định chủ sở hữu, thời gian sử dụng, cách tạm dừng và khôi phục tài nguyên theo view và scene trên iOS**. Ví dụ tập trung SwiftUI và UIKit; cần đối chiếu API cụ thể với phiên bản iOS/Xcode mà dự án hỗ trợ.

Sau khi học, bạn có thể:

- Phân biệt **vòng đời SwiftUI view**, **UIKit view controller**, **scene** và **tiến trình ứng dụng**.
- Chọn scope cho camera, vị trí, Bluetooth, timer, observer, callback, network task và dữ liệu lưu trữ.
- Sử dụng `onAppear`, `onDisappear`, `.task(id:)`, `scenePhase` và callback `UISceneDelegate` đúng ý nghĩa, không suy diễn chúng là cơ chế chạy nền bảo đảm.
- Hủy công việc bất đồng bộ và giải phóng tài nguyên theo đúng chủ sở hữu, tránh giữ mạnh view/controller qua delegate và closure.
- Tách UI và scene khỏi các thao tác cần sống qua việc đóng màn hình, chẳng hạn lưu phiếu offline và hàng đợi đồng bộ.
- Thiết kế tình huống đa cửa sổ, quyền truy cập thay đổi, scene inactive/background, interruption và khôi phục sau khi tiến trình bị dừng.
- Viết ma trận unit, integration và thiết bị thật để phát hiện rò rỉ, công việc lặp và dữ liệu thất lạc.

## 1. Bốn phạm vi vòng đời không nên trộn lẫn

Trên iOS, câu hỏi quan trọng không phải chỉ là “app đang chạy hay không?” mà là **tài nguyên thuộc thành phần nào, được dùng trong tình huống nào và phải tồn tại bao lâu**.

| Phạm vi | Đơn vị sở hữu | Sự kiện điển hình | Tài nguyên phù hợp |
|---|---|---|---|
| **View / màn hình** | SwiftUI view identity hoặc `UIViewController` | Hiện, ẩn, đổi tab, dismiss sheet, rời navigation entry | Preview camera, animation, listener chỉ phục vụ màn hình, request dữ liệu có thể hủy |
| **Scene / cửa sổ** | `UIScene` / `UIWindowScene`, scene trong SwiftUI | Active, inactive, background, disconnected, mở cửa sổ thứ hai | Điều hướng và trạng thái từng cửa sổ, điều phối hoạt động UI khi scene active |
| **Tiến trình ứng dụng** | App container, dependency container, các service chung | Tiến trình còn hoạt động, chuyển nền, được tạo lại | Database singleton, cấu hình đã tải, dịch vụ dùng chung có kiểm soát |
| **Dữ liệu bền vững / hoạt động có thể tiếp tục** | Database, tệp, Keychain, scheduler/tác vụ hệ thống phù hợp | View/scene bị hủy hoặc tiến trình được tạo lại | Phiếu đã lưu, nháp quan trọng, outbox đồng bộ, thông tin xác thực được bảo vệ |

Phạm vi ở hàng cuối **không phải một object sống mãi trong RAM**: đó là dữ liệu đã được commit và công việc có thể khôi phục theo hợp đồng. Một instance `UIApplication` hay singleton không thể giữ dữ liệu an toàn khi hệ thống kết thúc tiến trình.

### 1.1. Ba câu hỏi trước khi khởi tạo tài nguyên

1. **Ai là owner?** View cụ thể, scene, dịch vụ trong app hay repository dữ liệu?
2. **Khi nào cần tài nguyên?** Chỉ khi nhìn thấy view, khi scene active, khi app foreground hay theo một công việc nền được OS cho phép?
3. **Điều gì phải xảy ra khi owner không còn?** Hủy request, tạm dừng, dừng hoàn toàn, giải phóng, hay lưu tiến độ và tiếp tục bằng cơ chế khác?

Không thể trả lời tất cả bằng `deinit` hoặc `onDisappear`. Các callback vòng đời hỗ trợ quản lý tài nguyên **khi có cơ hội thực thi**, nhưng không phải hợp đồng lưu dữ liệu bắt buộc trước mọi kiểu thoát ứng dụng.

### 1.2. Bản đồ tương tác

```mermaid
flowchart TB
    APP["App / tiến trình"] --> S1["Scene A: cửa sổ kiểm kê"]
    APP --> S2["Scene B: cửa sổ báo cáo"]
    APP --> GLOBAL["Dịch vụ chung có kiểm soát"]
    S1 --> V1["View quét mã"]
    S1 --> V2["View nhập phiếu"]
    S2 --> V3["View báo cáo"]
    V1 --> CAM["Phiên camera gắn với view đang hoạt động"]
    V2 --> DRAFT["Trạng thái nhập trong scene A"]
    V3 --> FETCH["Tải dữ liệu báo cáo có thể hủy"]
    GLOBAL --> DB["Database / outbox bền vững"]
    GLOBAL --> SYNC["Bộ điều phối đồng bộ"]
    DB --> STORED["Phiếu và thao tác chờ còn sau process death"]
```

Trong ứng dụng hỗ trợ nhiều cửa sổ, scene A có thể đang active trong khi scene B không active. **Không đóng mọi tài nguyên toàn ứng dụng chỉ vì một view hoặc một scene đi vào background**. Ngược lại, cũng không để tài nguyên UI của scene A hoạt động vô hạn vì scene B vẫn đang active.

## 2. SwiftUI view lifecycle: identity, render và xuất hiện

### 2.1. View struct không đồng nghĩa với tài nguyên lâu dài

SwiftUI view thường được khai báo bằng `struct`. SwiftUI có thể tạo nhiều giá trị view trong quá trình cập nhật giao diện; thời gian sống của **giá trị struct** không giống thời gian sống của **identity** mà framework dùng cho state và render.

`body` có thể được đánh giá nhiều lần. Vì vậy:

- Không mở camera, đăng ký observer hay ghi database **trực tiếp trong `body`**.
- Không giả định một lần view được khởi tạo sẽ tương ứng với đúng một lần `onAppear`.
- Không lưu tài nguyên dài hạn vào biến cục bộ được tạo lại khi body được tính.
- Không coi một view biến mất khỏi cây giao diện là bằng chứng tài nguyên đã được hệ thống hủy giúp.

`@State` dùng cho trạng thái cục bộ mà SwiftUI quản lý theo identity của view. `@StateObject` thường được dùng để SwiftUI sở hữu một reference model kiểu `ObservableObject` trong vòng đời identity tương ứng; `@ObservedObject` thích hợp khi owner nằm ở ngoài và view chỉ quan sát. Với Observation mới hơn, mô hình `@Observable` và cách sử dụng `@State` có thể thay một phần lựa chọn trên; cần phù hợp deployment target/toolchain của dự án.

### 2.2. `onAppear` và `onDisappear`

Hai modifier này cung cấp **tín hiệu về việc view xuất hiện hoặc biến mất trong ngữ cảnh SwiftUI**, phù hợp với thao tác nhẹ như bắt đầu quan sát, yêu cầu refresh hay tạm dừng preview. Tuy nhiên:

- `onAppear` có thể được gọi nhiều lần khi điều hướng hoặc cập nhật cấu trúc UI. `start()` phải **idempotent** hoặc kiểm soát số phiên hoạt động.
- `onDisappear` có thể xảy ra khi đổi tab, dismiss sheet hoặc chuyển navigation, nhưng không phải cơ chế chạy chắc chắn trước **process termination**.
- View có thể vẫn ở trong hierarchy khi **scene chuyển inactive/background**; chỉ dựa vào `onDisappear` có thể khiến camera/timer tiếp tục chạy không mong muốn.
- View biến mất không đồng nghĩa tất cả dữ liệu người dùng đã được lưu. Dữ liệu cần bảo toàn phải commit theo quy tắc riêng.
- Một sheet/modal, transition hoặc cấu trúc navigation có thể làm thay đổi callback theo cách không nên dùng làm hợp đồng nghiệp vụ.

Ví dụ một bộ điều khiển video chỉ phát khi view còn được hiển thị:

```swift
import SwiftUI

struct TutorialVideoView: View {
    let playback: TutorialPlaybackControlling

    var body: some View {
        Text("Hướng dẫn sử dụng")
            .onAppear {
                playback.resumeIfAppropriate()
            }
            .onDisappear {
                playback.pause()
            }
    }
}

// Protocol minh họa; implementation phải quản lý player thực.
protocol TutorialPlaybackControlling {
    func resumeIfAppropriate()
    func pause()
}
```

Mẫu trên phù hợp với player đơn giản chỉ phụ thuộc view, nhưng **chưa xử lý scene background**. Nếu chính sách sản phẩm cho phép âm thanh tiếp tục trong nền, owner và các điều kiện cấp quyền/background mode cũng sẽ khác; không tự áp dụng `pause()` cho mọi trình phát.

### 2.3. `.task` và `.task(id:)`: công việc bất đồng bộ gắn với view

`.task { ... }` được SwiftUI quản lý theo vòng đời của view. `.task(id: value)` có thể **hủy tác vụ trước và bắt đầu tác vụ mới khi ID đổi**. Điều này phù hợp việc tải dữ liệu chi tiết theo ID, tìm kiếm, hoặc đọc dữ liệu chỉ cần khi màn hình đang hiện.

```swift
import SwiftUI

struct TaskDetailScreen: View {
    let taskID: String
    @ObservedObject var model: TaskDetailViewModel

    var body: some View {
        VStack {
            Text(model.title)
            if model.isLoading {
                ProgressView()
            }
        }
        .task(id: taskID) {
            await model.load(taskID: taskID)
        }
    }
}
```

Trong ví dụ, `TaskDetailViewModel` là model được **owner bên ngoài tạo và quản lý**, còn view chỉ quan sát qua `@ObservedObject`. Cơ chế khởi tạo, DI và định nghĩa `load` được minh họa ở dưới. Không tự tạo model dài hạn bằng một biến thường trong `body` vì có thể khiến nó bị tạo lại nhiều lần.

### 2.4. Hủy là hợp tác, không phải buộc dừng mọi API

Trong Swift concurrency, `Task.cancel()` đặt trạng thái hủy và một số API bất đồng bộ có thể ném `CancellationError`. Mã đang chạy phải hợp tác với việc hủy: kiểm tra `Task.isCancelled`, dùng `Task.checkCancellation()`, hoặc kết thúc tại những điểm phù hợp.

Một ViewModel minh họa:

```swift
import Foundation
import Combine

struct TaskDetail: Sendable {
    let title: String
}

protocol TaskReading: Sendable {
    func load(id: String) async throws -> TaskDetail
}

@MainActor
final class TaskDetailViewModel: ObservableObject {
    @Published private(set) var title = "Chưa tải"
    @Published private(set) var isLoading = false

    private let repository: any TaskReading
    private var currentRequestID = UUID()

    init(repository: any TaskReading) {
        self.repository = repository
    }

    func load(taskID: String) async {
        let requestID = UUID()
        currentRequestID = requestID
        isLoading = true
        defer {
            if currentRequestID == requestID {
                isLoading = false
            }
        }

        do {
            let detail = try await repository.load(id: taskID)
            try Task.checkCancellation()
            guard currentRequestID == requestID else { return }
            title = detail.title
        } catch is CancellationError {
            // View biến mất hoặc ID đổi: không hiện cảnh báo lỗi.
        } catch {
            guard !Task.isCancelled,
                  currentRequestID == requestID else { return }
            title = "Chưa tải được nội dung"
        }
    }
}
```

Code dùng `TaskDetail` và `TaskReading` như hợp đồng có thể thay bằng repository thật, không gọi HTTP trực tiếp trong view. `Task.checkCancellation()` sau `await` giúp tránh kết quả tới muộn của yêu cầu cũ ghi đè màn hình ID mới. `currentRequestID` còn bảo vệ cả trạng thái `isLoading` khi một yêu cầu cũ kết thúc sau yêu cầu mới. Với model được chia sẻ bởi nhiều view, vẫn phải xác định chính sách tải chồng nhau hoặc tách model theo destination; cancellation đơn lẻ không phải hàng rào đồng bộ vạn năng.

**Lưu ý:** `Task { ... }` tự tạo trong một callback là **unstructured task**; nó không tự nhận toàn bộ cơ chế vòng đời của `.task` chỉ vì được tạo từ một view. Nếu cần tạo Task thủ công, lưu handle, xác định owner và gọi `cancel()` khi không còn cần; tránh giữ mạnh ViewModel/controller vô hạn trong closure.

## 3. Scene lifecycle: active, inactive và background

Từ iOS hỗ trợ scene, một ứng dụng có thể có một hoặc nhiều **scene session/cửa sổ**. Một scene diễn tả một phiên giao diện độc lập, không đơn giản là toàn bộ tiến trình. Với SwiftUI, `WindowGroup` có thể tạo nhiều cửa sổ tùy nền tảng và khả năng hệ thống.

### 3.1. Các trạng thái `scenePhase` trong SwiftUI

| Phase | Ý nghĩa sử dụng thường gặp | Quyết định tài nguyên |
|---|---|---|
| **`.active`** | Scene có thể nhận tương tác và đang hoạt động | Có thể bật lại tài nguyên UI nếu view đang hiện và quyền cho phép |
| **`.inactive`** | Scene tạm không active, ví dụ chuyển tiếp, một số overlay hay interruption | Thường tạm dừng tác vụ nhạy với tương tác; không hiểu là app đã kết thúc |
| **`.background`** | Scene đã vào nền | Dừng hoạt động UI foreground-only, lưu tiến độ cần thiết, không tự lập timer chạy nền |

Khi dùng `@Environment(\.scenePhase)`, hãy đọc phase ở nơi có **đúng owner của UI cần điều phối**. Trong ứng dụng nhiều scene, không coi phase của một cửa sổ là phép đo duy nhất cho mọi cửa sổ.

```swift
import SwiftUI

@MainActor
struct ScannerScreen: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var isVisible = false

    let scanner: any ScannerControlling

    var body: some View {
        Text("Hướng camera vào mã hàng")
            .onAppear {
                isVisible = true
                updateScanner()
            }
            .onDisappear {
                isVisible = false
                scanner.pause()
            }
            .onChange(of: scenePhase) { _, _ in
                updateScanner()
            }
    }

    private func updateScanner() {
        if isVisible && scenePhase == .active {
            scanner.resumeIfAuthorized()
        } else {
            scanner.pause()
        }
    }
}

// Interface minh họa, adapter thực thi phải chạy trên actor/queue phù hợp.
@MainActor
protocol ScannerControlling: AnyObject {
    func resumeIfAuthorized()
    func pause()
}
```

Ví dụ dùng dạng `onChange(of:) { oldValue, newValue in ... }` được giới thiệu từ iOS 17; nếu ứng dụng hỗ trợ iOS cũ hơn, dùng overload tương thích với deployment target và kiểm thử lại hành vi. Hãy bảo đảm owner tạo/giữ `scanner` ổn định, không tạo một session mới trong mỗi lần SwiftUI render.

**Điều kiện kép** trong ví dụ có ý nghĩa: scene active nhưng view quét không hiện → không bật camera; view vẫn hiện nhưng scene inactive/background → cũng không bật camera. `resumeIfAuthorized()` phải tự kiểm tra trạng thái quyền và hỗ trợ gọi lặp an toàn. Phần code là **mẫu điều phối**, không phải implementation `AVCaptureSession` hoàn chỉnh.

### 3.2. Inactive không luôn là background

Một scene có thể `inactive` trong thời gian ngắn khi có cuộc gọi, chuyển task hoặc UI hệ thống xuất hiện. Không nên mỗi lần inactive đều xóa phiên đăng nhập, hủy nháp hoặc tải lại toàn bộ database. Có tài nguyên phải **pause ngay** như preview camera/animation nhạy cảm, còn tác vụ lưu dữ liệu đã commit vẫn phải giữ trạng thái nhất quán.

Khi quay lại `.active`, kiểm tra lại những **điều kiện có thể thay đổi bên ngoài**:

- Quyền camera, ảnh, vị trí hoặc notification đã bị thu hồi trong Settings chưa?
- Audio session có bị interruption hoặc route thay đổi không?
- Camera/Bluetooth có còn thiết bị hay session hợp lệ?
- Phiếu địa phương có thay đổi do một scene khác không?
- Token hoặc quyền tài khoản còn hợp lệ cho thao tác kế tiếp không?

Không cache mãi một boolean `cameraGranted` trong scene state rồi tin nó sau khi người dùng trở lại từ Settings.

### 3.3. UIKit: `UISceneDelegate` và `UIWindowScene`

Trong ứng dụng UIKit có scene delegate, hệ thống có các callback như:

| Callback | Ý nghĩa chính | Việc có thể thực hiện |
|---|---|---|
| `scene(_:willConnectTo:options:)` | Scene được kết nối và chuẩn bị UI | Tạo/cấu hình window và scene-scoped dependencies |
| `sceneDidBecomeActive(_:)` | Scene chuyển sang active | Đánh giá có nên resume hoạt động UI của scene |
| `sceneWillResignActive(_:)` | Scene sắp rời active | Tạm dừng hoạt động nhạy với tương tác |
| `sceneWillEnterForeground(_:)` | Scene chuẩn bị vào foreground | Refresh điều kiện, đọc dữ liệu mới khi phù hợp |
| `sceneDidEnterBackground(_:)` | Scene chuyển background | Lưu tiến độ, giải phóng tài nguyên UI không cần chạy nền |
| `sceneDidDisconnect(_:)` | Scene không còn kết nối với app process | Giải phóng đối tượng thuộc scene mà app đang sở hữu |

`sceneDidDisconnect` **không đồng nghĩa** người dùng yêu cầu xóa dữ liệu hoặc scene session chắc chắn sẽ không được kết nối lại. Và các callback delegate **không được bảo đảm chạy khi tiến trình bị giết đột ngột**.

Ví dụ phân công trong UIKit:

```swift
import UIKit

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    var sceneResources: SceneResourceCoordinator?

    func sceneDidBecomeActive(_ scene: UIScene) {
        sceneResources?.resumeVisibleUIIfNeeded()
    }

    func sceneWillResignActive(_ scene: UIScene) {
        sceneResources?.pauseForegroundOnlyResources()
    }

    func sceneDidEnterBackground(_ scene: UIScene) {
        sceneResources?.flushNoncriticalStateIfAppropriate()
        sceneResources?.pauseForegroundOnlyResources()
    }

    func sceneDidDisconnect(_ scene: UIScene) {
        sceneResources?.tearDown()
        sceneResources = nil
    }
}
```

`SceneResourceCoordinator` là **kiểu ứng dụng tự định nghĩa**, được tạo khi scene kết nối và không nên chứa dữ liệu nghiệp vụ chưa lưu. `flushNoncriticalStateIfAppropriate()` chỉ nên xử lý trạng thái có thể cứu vãn trong thời gian cho phép; **không** là nơi duy nhất commit phiếu kiểm kê. Với dự án SwiftUI thuần, có thể quản lý scene qua `scenePhase` mà không cần tạo SceneDelegate chỉ để đọc phase.

## 4. UIKit view controller lifecycle và trách nhiệm của từng callback

Một `UIViewController` có lifecycle liên quan đến việc load view, sắp hiện, đang hiện, sắp ẩn và đã ẩn; các callback thường gặp gồm `viewDidLoad`, `viewWillAppear`, `viewDidAppear`, `viewWillDisappear`, `viewDidDisappear` và `deinit`.

| Callback / giai đoạn | Công việc hợp lý | Không nên giả định |
|---|---|---|
| `viewDidLoad` | Thiết lập view, binding và dependency chỉ cần làm một lần cho một controller | View đã nằm trong window active hoặc camera đã sẵn sàng |
| `viewWillAppear` | Chuẩn bị nội dung, điều phối một số tài nguyên sắp cần | Mọi callback chạy xong trước khi màn hình biến mất |
| `viewDidAppear` | Tác vụ cần view/window đã hiện; một số thao tác UI | Controller luôn ở foreground tới lần `viewDidDisappear` |
| `viewWillDisappear` | Bắt đầu pause tác vụ gắn với màn hình khi phù hợp | Đây là lúc chắc chắn đã lưu xong dữ liệu quan trọng |
| `viewDidDisappear` | Dừng session/observer chỉ thuộc màn hình, giải phóng tài nguyên có thể dùng lại | Callback này luôn được gọi trước process death |
| `deinit` | Dấu hiệu object được giải phóng và chốt cleanup trong phạm vi bộ nhớ | Hệ điều hành luôn gọi `deinit` trước khi chấm dứt tiến trình |

Không nhất thiết mỗi `viewWillDisappear` có nghĩa màn hình bị xóa khỏi navigation stack: có thể một màn khác được đẩy lên, mở modal hoặc có transition. Cần quyết định chính sách **pause** hay **release** dựa trên feature, không chỉ theo callback.

### 4.1. Controller camera chỉ sở hữu phiên tương tác ngắn

Ví dụ khung:

```swift
import UIKit

final class LegacyScannerViewController: UIViewController {
    private let scanner: ScannerLifecycleControlling

    init(scanner: ScannerLifecycleControlling) {
        self.scanner = scanner
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) {
        fatalError("Dùng init(scanner:) để truyền dependency")
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        if view.window?.windowScene?.activationState == .foregroundActive {
            scanner.resumeIfAuthorized()
        }
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        scanner.pause()
    }

    deinit {
        // Không dựa vào deinit làm cơ chế duy nhất để dừng camera.
    }
}

protocol ScannerLifecycleControlling: AnyObject {
    func resumeIfAuthorized()
    func pause()
}
```

Mẫu này chỉ giải quyết **viewDidAppear/viewDidDisappear** và kiểm tra scene ở thời điểm bắt đầu. Để dừng camera khi scene inactive **mà controller vẫn hiện**, cần nối thêm scene notification/delegate hoặc một coordinator theo dõi scene phù hợp. Nếu scanner cần một queue riêng cho `AVCaptureSession.startRunning()`/`stopRunning()`, adapter phải tự tổ chức queue để không chặn main thread; không thực hiện trực tiếp mọi công việc camera nặng trong callback UIKit.

### 4.2. View đã biến mất, controller có thể vẫn sống

Một navigation controller có thể giữ controller trên back stack dù view không đang hiện. Nó có thể còn giữ model, ảnh, observer hoặc timer. Nếu controller giữ một closure mà SDK cũng giữ lại, có thể tạo **retain cycle**, làm controller không được giải phóng khi bị pop.

Nên xem **visibility** và **object lifetime** là hai điều kiện riêng:

- Khi không còn hiển thị: pause/dừng tài nguyên chỉ phục vụ người dùng đang tương tác.
- Khi owner thực sự kết thúc: detach observer, delegate, closure, hủy Task và giải phóng tài nguyên theo hợp đồng.
- Nếu cần cache để trở lại nhanh: giữ có chủ đích, giới hạn bộ nhớ, cho phép hệ thống thu hồi theo thiết kế.

## 5. Bảng chọn tài nguyên theo owner và trạng thái

| Tài nguyên | Owner đề xuất | Bắt đầu khi nào? | Pause/stop/release khi nào? |
|---|---|---|---|
| Animation/preview chỉ phục vụ một view | View hoặc controller | View hiện và scene active | View ẩn, scene inactive/background |
| Camera session quét mã | Scanner adapter gắn với phiên UI | Quyền hợp lệ, view hiện, scene active | View ẩn, scene inactive, interruption, hết phiên |
| Player video hướng dẫn | Player controller thuộc màn hình | View hiện hoặc theo lựa chọn người dùng | Pause khi ẩn theo chính sách; nếu phát nền phải có điều kiện hợp lệ |
| Theo dõi vị trí khi mở bản đồ | Location coordinator gắn màn hình | Người dùng mở tính năng, quyền phù hợp | Dừng cập nhật khi rời tính năng |
| Theo dõi vị trí nền thực sự cần thiết | Service theo nghiệp vụ, entitlement/permission tương ứng | Chỉ khi use case và quyền cho phép | Dừng theo chính sách vị trí và giới hạn iOS |
| BLE scan cho màn hình ghép thiết bị | Adapter BLE thuộc phiên khám phá | Người dùng mở màn tìm thiết bị | Stop scan khi rời màn, scene inactive nếu không còn lý do |
| `Timer` cập nhật đồng hồ trên màn hình | View/controller | Khi hiển thị | Invalidate khi không dùng; tránh vòng giữ mạnh |
| NotificationCenter observer chỉ cho màn hình | Owner đăng ký | Khi màn hình bắt đầu quan sát | Gỡ đăng ký khi màn hình hết quan sát |
| `URLSession` request chi tiết | Task do view/ViewModel quản lý | View xuất hiện hoặc ID đổi | Cancel nếu kết quả không còn cần, kiểm tra kết quả tới muộn |
| Tải tệp cần sống qua app suspension | Thành phần dữ liệu/session nền được thiết kế riêng | Khi người dùng tạo tác vụ tải và có quyền | Theo lifecycle của cơ chế tải nền, không theo view |
| Cơ sở dữ liệu và outbox | Repository/data container | Khi ứng dụng cần dữ liệu | Đóng theo lifecycle của container; không phụ thuộc view |
| Đồng bộ pending | Sync coordinator/scheduler thích hợp | Khi có bản ghi pending và điều kiện chạy hợp lệ | Hoãn/retry theo OS, không giữ một view để bảo đảm lịch chạy |

**Không có quy tắc “đưa mọi thứ lên singleton để tránh khởi tạo lại”.** Một singleton giữ tài nguyên phần cứng hoặc giữ view/controller dài hạn có thể làm hại pin, privacy và bộ nhớ, đặc biệt với nhiều scene.

## 6. Camera: ví dụ điển hình về quyền, phiên và interruption

Ứng dụng kiểm kê dùng camera để quét mã và hỗ trợ nhập mã thủ công. `AVFoundation` cung cấp API để kiểm tra quyền và quản lý capture session; bản thân framework **không** tự biết một màn hình còn cần camera hay không.

### 6.1. Điều kiện để camera được chạy

Để bắt đầu phiên quét hợp lệ, cần xét đồng thời:

1. Người dùng thực sự mở màn hình quét và chưa hủy phiên.
2. Scene chứa màn hình đang ở trạng thái cho phép tương tác.
3. Ứng dụng đã khai báo lý do camera phù hợp trong Info.plist, ví dụ `NSCameraUsageDescription`.
4. Quyền camera hiện tại đã được cấp; người dùng có thể từ chối hoặc thu hồi qua Settings.
5. Phần cứng/session có thể sử dụng; camera có thể bị gián đoạn hoặc không tồn tại trên môi trường thử nghiệm.
6. Adapter đã cấu hình input/output, delegate và queue đúng; chưa có phiên quét trùng không được phép.

Nếu quyền bị từ chối, giao diện nên có đường **Nhập mã thủ công**. Không gọi lặp `requestAccess` để ép người dùng, không xem một boolean quyền cũ là trạng thái OS hiện tại.

### 6.2. Máy trạng thái đơn giản của phiên quét

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> CheckingPermission: Mở view quét khi scene active
    CheckingPermission --> Running: Đã cấp quyền và session sẵn sàng
    CheckingPermission --> Blocked: Từ chối/hạn chế/không khả dụng
    Running --> Paused: View ẩn hoặc scene inactive/background
    Running --> Interrupted: Camera bị gián đoạn
    Interrupted --> Paused: Chưa đủ điều kiện trở lại
    Interrupted --> Running: Đã khôi phục và còn cần quét
    Paused --> Running: View hiện, scene active, quyền hợp lệ
    Paused --> Idle: Kết thúc phiên
    Running --> Idle: Quét xong và kết thúc
    Blocked --> Idle: Nhập thủ công / đóng
```

Các trạng thái `Paused` và `Interrupted` khác nhau: paused do sản phẩm chủ động dừng, interrupted do camera/OS không còn cho phép hoạt động liên tục. Khi session gặp interruption, adapter nên quan sát các sự kiện phù hợp của AVFoundation và chỉ resume khi điều kiện thực sự đủ. Không đơn giản gọi `startRunning()` vô hạn trên mọi lỗi.

### 6.3. Công việc camera không nên chặn main thread

Một `AVCaptureSession` cần cấu hình và chuyển trạng thái chạy trên luồng/queue phù hợp với hướng dẫn API và chính sách concurrency của dự án. `startRunning()` là thao tác đồng bộ có thể tốn thời gian; không gọi tùy tiện ngay trong render của SwiftUI hay callback UI nếu gây đứng giao diện.

Adapter có thể có một **serial session queue** để tuần tự hóa cấu hình, start và stop. Những callback nhận mã cần trả dữ liệu về UI trên main actor khi cập nhật state; không cập nhật state SwiftUI trực tiếp từ background queue. Với Swift strict concurrency mới, cần kiểm tra ranh giới actor và khả năng Sendable của các đối tượng AVFoundation, không bỏ qua cảnh báo concurrency bằng cast thiếu kiểm soát.

Khung trách nhiệm của adapter:

```text
ScannerAdapter:
    startIfEligible():
        if session is running: return
        if view not visible or scene not active: return
        if permission not granted: report permission state; return
        sessionQueue: configure if needed; start if still eligible

    pause():
        mark session not eligible
        sessionQueue: stop if running

    onInterruption():
        mark interrupted
        report state to UI

    finish():
        stop session
        remove observers/delegate
        release per-session resources
```

Đây là **giả mã**, không phải lệnh AVFoundation chạy nguyên xi. Cần đồng bộ hóa thay đổi `eligible`, vì người dùng có thể đóng view giữa lúc yêu cầu permission hoặc cấu hình camera đang chờ. Luôn kiểm tra lại điều kiện trước khi start và tránh gửi callback cập nhật một màn hình đã kết thúc.

## 7. Location, Bluetooth, audio và các tài nguyên phụ thuộc quyền

### 7.1. CoreLocation: yêu cầu dữ liệu khác nhau dẫn tới owner khác nhau

Một bản đồ chỉ cần định vị khi đang mở có thể dùng `CLLocationManager` gắn với feature. Khi view ẩn, dừng cập nhật liên tục để giảm pin. Nhưng một ứng dụng theo dõi hành trình **thật sự cần vị trí nền** sẽ có kiến trúc khác, quyền và background mode tương ứng, và phải tuân thủ các hạn chế của iOS.

Không biến mọi `CLLocationManager` thành singleton luôn cập nhật chỉ để “không mất vị trí”. Những câu hỏi bắt buộc:

- Người dùng có chấp thuận phạm vi quyền vị trí cần thiết không?
- Tính năng yêu cầu định vị một lần, theo dõi liên tục hay significant-change updates?
- Hành vi khi scene inactive và khi app background có được phép/được yêu cầu không?
- Khi quyền bị từ chối hoặc độ chính xác bị giảm, app có fallback hợp lệ không?
- Những dữ liệu vị trí nào thực sự cần lưu, bảo vệ và xóa?

### 7.2. CoreBluetooth: kết nối và quét không cùng vòng đời

Quét BLE liên tục để tìm thiết bị là công việc tiêu thụ tài nguyên và thường chỉ cần khi người dùng ở màn hình ghép thiết bị. Một kết nối BLE phục vụ một tác vụ quan trọng có thể cần owner rộng hơn view. Đừng để một `onDisappear` của màn hình cài đặt phá bỏ kết nối đang phục vụ chức năng khác; ngược lại đừng tiếp tục scan vô hạn khi màn hình đã biến mất.

Với BLE background, iOS có quy tắc background execution và state restoration riêng; việc dùng `CoreBluetooth` **không đồng nghĩa được chạy mọi thao tác Bluetooth liên tục trong nền**. Phải kiểm tra loại thiết bị, quyền, capability và điều kiện thực tế.

### 7.3. AVAudioSession và interruption

Âm thanh có thể bị ngắt bởi cuộc gọi, Siri, thay đổi route hoặc yêu cầu của ứng dụng khác. Một trình phát có chủ đích phát nền cần quản lý `AVAudioSession`/background mode và chính sách user experience. Phát âm thanh hướng dẫn chỉ dùng trong view có thể dừng khi view ẩn. Một recorder ghi âm đang hoạt động cần phương án hoàn tất file, lưu thông tin phiên, xử lý gián đoạn và quyền microphone.

Không dựa vào `onDisappear` để bảo đảm file ghi âm đã được lưu an toàn khi iOS kết thúc tiến trình; cần hoàn tất các đoạn ghi hoặc checkpoint theo hợp đồng của API và nghiệp vụ.

## 8. Timer, notification observer, delegate và closure

### 8.1. Ai đăng ký thì phải có chính sách hủy

`NotificationCenter`, timer, KVO, Combine subscriptions và các callback SDK có thể khiến code tiếp tục nhận sự kiện sau khi màn hình đã rời đi. Nên xác định **owner đăng ký, điều kiện hoạt động và điểm hủy** ngay lúc viết code.

| Cơ chế | Thường giữ gì? | Cách quản lý |
|---|---|---|
| `Timer.scheduledTimer` | Timer và closure/target liên quan | Invalidate khi không còn cần; tránh closure giữ mạnh owner |
| NotificationCenter block observer | Token và closure | Giữ token, `removeObserver(token)` khi kết thúc scope |
| Combine `AnyCancellable` | Subscription và closure `sink` | Owner giữ token, `cancel()` hoặc giải phóng theo scope |
| KVO `NSKeyValueObservation` | Quan sát trạng thái đối tượng | Giữ token và `invalidate()` khi không cần |
| Delegate SDK | SDK có thể giữ delegate mạnh hoặc yếu theo API | Xem hợp đồng, tách delegate và dừng session |
| Async Task thủ công | Task handle và closure có thể giữ model/controller | Cancel theo owner, kiểm tra hủy tại điểm await |
| Callback location/BLE/camera | Session/manager giữ đường callback | Stop/remove callback trước khi bỏ UI owner |

### 8.2. Ví dụ NotificationCenter có token

```swift
import Foundation
import UIKit

final class SceneNotificationObserver {
    private var token: NSObjectProtocol?

    func startObserving(scene: UIScene) {
        stopObserving()
        token = NotificationCenter.default.addObserver(
            forName: UIScene.didActivateNotification,
            object: scene,
            queue: .main
        ) { [weak self] _ in
            self?.refreshIfNeeded()
        }
    }

    func stopObserving() {
        if let token {
            NotificationCenter.default.removeObserver(token)
            self.token = nil
        }
    }

    private func refreshIfNeeded() {
        // Cập nhật yêu cầu của scene này, không thao tác scene khác.
    }

    deinit {
        stopObserving()
    }
}
```

Ví dụ chọn `object: scene` để **chỉ nghe sự kiện của scene đã giao**, tránh một scene background/active tác động nhầm cửa sổ khác. `[weak self]` hạn chế closure giữ mạnh observer, nhưng **không thay thế việc gỡ token**. Đây là mẫu thông thường về lifetime; với strict concurrency, các callback có thể cần cô lập main actor thích hợp theo kiểu và phiên bản API. Quan trọng hơn, app phải gọi `stopObserving()` khi scene/owner chấm dứt, không chỉ trông đợi `deinit`.

### 8.3. Timer nên gắn với nhu cầu hiển thị

Giả sử màn hình có đồng hồ đếm từ khi bắt đầu quét. Thay vì giữ timer chạy suốt khi app ở nền, lưu **thời điểm bắt đầu** và tính lại thời lượng khi scene active:

```text
Lúc bắt đầu:
    startedAt = currentTime
Lúc view đang hiển thị:
    elapsed = currentTime - startedAt
    cập nhật label theo nhịp phù hợp
Lúc view ẩn / scene background:
    dừng timer UI
Khi quay lại:
    đọc startedAt và tính elapsed từ đồng hồ
```

Nếu chỉ lưu một bộ đếm tăng mỗi giây trong RAM, app bị suspend hoặc timer bị trì hoãn có thể làm thời lượng sai. Với dữ liệu đo thời gian có ảnh hưởng nghiệp vụ, lưu mốc thời gian và xem xét sai số đồng hồ thiết bị, clock monotonic và yêu cầu đồng bộ thời gian.

### 8.4. Cẩn trọng với closure và retain cycle

```swift
import UIKit

final class LegacyFeatureController: UIViewController {
    private var timer: Timer?

    func beginUpdates() {
        timer?.invalidate()
        timer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) {
            [weak self] _ in
            self?.updateVisibleCounter()
        }
    }

    func stopUpdates() {
        timer?.invalidate()
        timer = nil
    }

    private func updateVisibleCounter() {
        // Chỉ cập nhật view khi lifecycle và UI state phù hợp.
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        stopUpdates()
    }
}
```

Ví dụ này cho thấy **chặn tạo timer trùng** và hủy timer khi view ẩn. Không nên nghĩ `[weak self]` là đủ: timer vẫn có thể tiếp tục chạy để gọi closure rỗng, tốn tài nguyên. Cần `invalidate()`. Mỗi SDK cũng có thể giữ mạnh closure riêng, do đó phải xem retain graph thực tế bằng công cụ đo bộ nhớ.

## 9. Swift concurrency: hủy đúng và không cập nhật view đã biến mất

### 9.1. Structured task và unstructured task

Trong SwiftUI, `.task` có hành vi quản lý vòng đời view thích hợp. Nhưng:

```swift
// Ví dụ minh họa trong một ViewModel/controller.
private var loadTask: Task<Void, Never>?

func startLoading() {
    loadTask?.cancel()
    loadTask = Task { [weak self] in
        await self?.loadDataIfNeeded()
    }
}

func stopLoading() {
    loadTask?.cancel()
    loadTask = nil
}
```

Đây là **mảnh mã trong một kiểu** đã có `loadDataIfNeeded()` và không phải tệp Swift độc lập. Khi tạo `Task` thủ công, owner phải hủy ở thời điểm thích hợp. Cẩn trọng: `[weak self]` chỉ yếu tại thời điểm capture; khi phương thức bất đồng bộ của `self` đang chạy, task vẫn có thể giữ đối tượng sống cho đến khi hoàn thành. Cần thiết kế cancellation và giới hạn thời gian thay vì chỉ thêm `weak`.

### 9.2. Không nuốt nhầm cancellation thành lỗi mạng

Một request bị hủy do người dùng rời màn hình **không mặc nhiên là lỗi cần hiện banner**. Một số API ném `CancellationError` hoặc NSError/URLError có mã tương đương tùy framework. Adapter phải phân biệt hủy với timeout, mất mạng, server trả 401/403/409/5xx.

Ví dụ:

```swift
func fetchForVisibleScreen(
    reader: any TaskReading,
    id: String
) async throws -> TaskDetail {
    let result = try await reader.load(id: id)
    try Task.checkCancellation()
    return result
}
```

Nếu user rời màn hình sau `await`, `checkCancellation` sẽ ngăn nhận kết quả cũ như một thành công bình thường. Với nguồn callback kiểu delegate không tự hỗ trợ cancellation, adapter cần bảo đảm callback tới muộn không áp dụng lên UI và không gọi completion nhiều lần.

### 9.3. Main actor, background queue và chi phí tài nguyên

Sửa state SwiftUI hoặc UIKit phải được điều phối trên **main actor/main thread** theo yêu cầu API. Tuy nhiên, xử lý ảnh, DB nặng hay chuyển trạng thái camera đồng bộ không nên làm đứng main thread. Cần phân ranh:

- Presentation/ViewModel quản lý trạng thái UI ở main actor khi phù hợp.
- Adapter camera/audio/BLE tuân thủ yêu cầu threading và isolation riêng của framework.
- Repository thực hiện I/O và transaction qua executor phù hợp, không chặn UI.
- Dữ liệu chuyển qua ranh giới concurrency phải phù hợp Sendable/actor isolation.

Không giải quyết cảnh báo concurrency bằng việc gắn `@MainActor` vào mọi thao tác rồi chạy công việc nặng trên main, hoặc bỏ qua compiler warnings tùy tiện. Đặc biệt với SDK Objective-C/legacy, phải kiểm tra queue callback và lifecycle của delegate.

## 10. Nhiều cửa sổ: một scene không đại diện toàn ứng dụng

iPadOS và các nền tảng hỗ trợ scene có thể tạo nhiều cửa sổ của cùng ứng dụng. Một nhân viên có thể mở **cửa sổ A** nhập phiếu và **cửa sổ B** xem báo cáo. Nếu code dùng một biến toàn cục `currentVisibleScreen` hoặc `currentSceneIsActive`, việc chuyển focus có thể làm ngắt nhầm scanner của cửa sổ khác.

### 10.1. Điều gì thuộc scene, điều gì được chia sẻ?

| Dữ liệu/tài nguyên | Theo scene hay toàn app? | Lý do |
|---|---|---|
| Navigation path, tab, lựa chọn hiện tại | Thường **theo scene** | Hai cửa sổ có thể ở hai vị trí khác nhau |
| Kích thước/cấu hình view, scroll position | Theo view/scene | Phục vụ trải nghiệm của cửa sổ đó |
| Form draft đang sửa ở mỗi cửa sổ | Theo scene/phiếu ID; lưu bền vững nếu quan trọng | Tránh hai cửa sổ sửa cùng object mà không kiểm soát |
| Session camera | Có owner UI/scene cụ thể, điều phối truy cập phần cứng | Không cho hai owner vô tình mở trùng session |
| Database và bản ghi phiếu | Dùng chung qua repository an toàn | Một nguồn dữ liệu nghiệp vụ cho mọi scene |
| Outbox và đồng bộ | Dịch vụ chung/bền vững, loại trừ chạy trùng | Không gửi cùng thao tác hai lần do hai scene cùng mở |
| Quyền người dùng/tài khoản | Theo app/tài khoản và OS | Nhưng mỗi scene phải cập nhật phản ánh trạng thái mới |

### 10.2. `@SceneStorage` và `@AppStorage`

SwiftUI có các công cụ lưu state với scope khác nhau:

```swift
import SwiftUI

struct InventoryHomeView: View {
    @SceneStorage("selectedTab") private var selectedTab = "forms"
    @AppStorage("prefersCompactCards") private var compactCards = false

    var body: some View {
        VStack {
            Text("Tab: " + selectedTab)
            Toggle("Hiển thị gọn", isOn: $compactCards)
            Button("Xem báo cáo") {
                selectedTab = "reports"
            }
        }
    }
}
```

`@SceneStorage` dành cho trạng thái UI nhỏ của **scene** có thể được SwiftUI lưu/khôi phục khi điều kiện hệ thống phù hợp; nó không bảo đảm giữ một nháp nghiệp vụ lớn qua mọi lần kết thúc. `@AppStorage` gắn với lưu trữ preferences qua UserDefaults (scope thích hợp), nên giá trị có thể được **các scene dùng chung**; không dành cho token nhạy cảm hoặc dữ liệu quan hệ phức tạp.

Nếu hai scene cùng sửa một phiếu, cần thiết kế versioning, merge hoặc khóa chỉnh sửa theo nghiệp vụ; việc mỗi scene có `@SceneStorage` riêng **không tự giải quyết xung đột dữ liệu**.

### 10.3. Tài nguyên phần cứng có thể cần một arbiter

Với phần cứng dùng chung như camera hoặc một kết nối thiết bị đặc thù, có thể cần một dịch vụ điều phối **quyền sở hữu phiên**:

```text
Scene A yêu cầu camera:
    if không có owner -> cấp phiên cho A
    if A đã sở hữu -> trả phiên hiện có
    if Scene B đang sở hữu -> báo bận / đề nghị chuyển phiên theo UX

Scene A rời quét hoặc inactive:
    tạm dừng và nhả quyền sở hữu khi phù hợp

Scene B yêu cầu lại:
    kiểm tra quyền hệ điều hành và điều kiện phần cứng trước khi chạy
```

Đây là quy tắc **ứng dụng**, không phải chính sách phần cứng được iOS đảm bảo cho mọi thiết bị. Mục tiêu là tránh hai adapter riêng mở tài nguyên không tương thích hoặc đua nhau bật/tắt session.

## 11. Background, suspension và kết thúc tiến trình

### 11.1. Scene background không có nghĩa app tiếp tục chạy tùy ý

iOS có thể chuyển scene xuống background, **suspend tiến trình** hoặc kết thúc tiến trình sau đó tùy điều kiện. Một callback scene là cơ hội để giảm hoạt động UI và lưu tiến độ nhẹ, không phải “cửa sổ chắc chắn còn 30 giây” để hoàn tất mọi network request.

Những điều không được hứa:

- `onDisappear` chắc chắn chạy trước khi người dùng buộc dừng app.
- `sceneDidEnterBackground` luôn đủ thời gian để upload một file lớn.
- Một `Timer` tiếp tục phát đều khi app bị suspend.
- Task tạo trong ViewModel sẽ tiếp tục sau khi tiến trình bị kill.
- `BGTaskScheduler` sẽ chạy vào một mốc giờ chính xác chỉ vì đặt `earliestBeginDate`.
- Lệnh `Task.cancel()` tự động rollback mọi giao dịch hoặc dừng ngay một SDK không hợp tác.

### 11.2. Dữ liệu ngoại tuyến phải được commit trước khi báo thành công

Ứng dụng kiểm kê cho phép lưu phiếu khi không có mạng. Luồng đúng:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Scanner / Form View
    participant VM as ViewModel
    participant DB as Repository + DB
    participant Q as Outbox
    participant SYNC as Sync Service
    participant API as Backend
    U->>UI: Quét hoặc nhập mã, bấm Lưu
    UI->>VM: SavePressed
    VM->>DB: saveLocally
    DB->>Q: Trong cùng transaction, ghi thao tác pending
    DB-->>VM: Commit thành công
    VM-->>UI: Đã lưu trên thiết bị, chờ đồng bộ
    Note over UI,Q: View/scene có thể biến mất hoặc process bị thu hồi
    SYNC->>Q: Đọc thao tác bền vững khi có điều kiện
    SYNC->>API: Gửi operationId ổn định
    API-->>SYNC: Xác nhận hoặc lỗi
    SYNC->>DB: Đánh dấu synced hoặc giữ pending
```

`DB` và `Outbox` trong sơ đồ đại diện cho **cùng một giao dịch bền vững**; không thực hiện hai thao tác độc lập rồi cho rằng tự động atomic. Server cần hỗ trợ idempotency theo mã thao tác, vì phản hồi có thể bị mất sau khi server đã xử lý thành công.

### 11.3. Sử dụng API nền đúng loại

Với việc làm mới dữ liệu hoặc xử lý có thể trì hoãn, cân nhắc `BGTaskScheduler` theo loại task và điều kiện hiện hành. Với tải lên/tải xuống có đặc điểm phù hợp, cân nhắc **background URLSession** theo hợp đồng của API đó. Với phát âm thanh/vị trí/BLE, mỗi loại có quyền và quy tắc nền riêng; không được bật background mode không liên quan chỉ để cố giữ ứng dụng chạy.

Những yêu cầu nền thường gồm:

1. Đăng ký identifier và handler đúng thời điểm, cấu hình `Info.plist`/capability khi API yêu cầu.
2. Ghi thông tin công việc chưa hoàn tất vào lưu trữ bền vững, không chỉ vào scene coordinator.
3. Khi hệ thống cho chạy, đọc lại trạng thái và kiểm tra quyền/tài khoản/điều kiện mạng.
4. Xử lý expiration/cancellation và cập nhật trạng thái thành công/thất bại theo API.
5. Không tạo vòng lặp retry vô hạn hoặc đánh thức hệ thống quá mức.
6. Trên UI, hiển thị **Chờ đồng bộ** khi chưa có xác nhận, kể cả nếu app chưa được OS cho chạy nền.

Người dùng chủ động force-quit app có những tác động riêng lên việc hệ thống khởi chạy lại hoặc tác vụ nền; không đánh đồng với tiến trình bị hệ thống thu hồi khi ở background. Các khả năng phục hồi cụ thể phụ thuộc loại API nền và chính sách iOS tại thời điểm triển khai.

### 11.4. Hủy network request không đồng nghĩa dữ liệu chưa gửi

Nếu `URLSession` request bị hủy khi view biến mất, request **có thể đã tới server** trước khi client nhận lỗi/hủy. Đừng tạo operation ID mới khi gửi lại và đừng hiện “Chưa lưu” nếu dữ liệu đã commit cục bộ. Các trạng thái cần phân biệt:

| Kết quả đã được xác minh | Trạng thái UI phù hợp |
|---|---|
| Ghi database cục bộ thất bại | **Chưa lưu trên thiết bị**; giữ nội dung nhập, cho thử lại |
| Ghi cục bộ thành công, chưa gửi/nhận ACK | **Đã lưu trên thiết bị — Chờ đồng bộ** |
| Backend xác nhận thao tác | **Đã đồng bộ** |
| Backend từ chối do hết phiên | **Cần đăng nhập lại để đồng bộ**; giữ dữ liệu đúng tài khoản |
| Backend phát hiện xung đột | **Cần giải quyết xung đột**; không ghi đè mù |

Tính đúng đắn của dữ liệu phải dựa trên **commit và phản hồi nghiệp vụ**, không dựa trên việc view còn hiện hay scene đang active.

## 12. Khôi phục state UI và tài nguyên sau khi quay lại

### 12.1. Khôi phục trải nghiệm khác với khôi phục dữ liệu

Một scene có thể cần khôi phục tab đang chọn, bộ lọc, vị trí navigation và ID phiếu đang xem. Những dữ liệu **nhỏ, có thể dựng lại** có thể thuộc scene/view state. Nhưng danh sách phiếu, dữ liệu nháp dài và outbox cần nguồn dữ liệu bền vững.

| Trạng thái | Nơi nên lưu | Khi khôi phục |
|---|---|---|
| Tab đang chọn | `@SceneStorage` hoặc state scene thích hợp | Có thể khôi phục từng cửa sổ |
| Animation đang chạy | State UI tạm; thường không cần lưu | Tạo lại theo trạng thái mới |
| Phiếu ID đang xem | Scene/navigation state | Truy vấn lại repository theo ID |
| Phiếu đã lưu | Core Data/SwiftData/SQLite hay storage khác | Đọc từ database, không phụ thuộc scene |
| Nháp nghiệp vụ dài cần bảo toàn | Bản ghi draft bền vững theo tài khoản | Tải lại khi người dùng mở màn hình nhập |
| Quyền camera | **Trạng thái do iOS cung cấp** | Kiểm tra lại khi chuẩn bị sử dụng |
| Trạng thái đồng bộ | Database/outbox | Quan sát từ repository sau khi app khôi phục |
| Token đăng nhập | Cơ chế bảo vệ phù hợp như Keychain | Dùng theo chính sách xác thực, không đưa token vào SceneStorage |

Không nên lưu raw `AVCaptureSession`, `UIViewController`, kết nối socket hay `Task` handle vào scene state để “khôi phục”. Những object này phải được **tạo lại theo điều kiện mới**, còn trạng thái nghiệp vụ có thể lưu dưới dạng dữ liệu.

### 12.2. `deinit` không phải cơ chế ghi dữ liệu cuối cùng

Trong ARC, `deinit` có thể được gọi khi một object được giải phóng. Nhưng:

- Nếu object bị giữ bởi retain cycle, `deinit` có thể không xảy ra khi dự kiến.
- Khi process bị kill, không có cam kết mọi object đều được `deinit` theo thứ tự để ghi dữ liệu.
- Trong `deinit` không nên khởi chạy công việc network hay database quan trọng rồi trông đợi hoàn tất.

Hãy commit phiếu đúng thời điểm người dùng bấm Lưu hoặc lưu nháp theo chính sách autosave; cleanup trong `deinit` là **lớp bảo vệ bổ sung**, không thay cho lifecycle owner explicit và persistence.

## 13. Lỗi thường gặp và cách chẩn đoán

| Lỗi thiết kế | Biểu hiện | Cách sửa |
|---|---|---|
| Mở camera trong `body` SwiftUI | Nhiều session, crash hoặc giật UI khi render lại | Khởi tạo adapter ổn định, start theo visibility + scene phase |
| Chỉ dừng camera trong `onDisappear` | App background nhưng màn hình vẫn còn và camera không được pause theo chính sách | Theo dõi `scenePhase` hoặc scene lifecycle bổ sung |
| Mỗi `onAppear` tạo observer/timer mới | Callback nhân nhiều lần khi đổi tab | Start idempotent, giữ token, unregister/invalidate đúng owner |
| Tin rằng `deinit` luôn chạy trước kill | Mất nháp, file chưa hoàn tất | Lưu bền vững theo nghiệp vụ, không theo destructor |
| `Task { }` thủ công không giữ handle | Request tiếp tục sau khi view ẩn và ghi state cũ | Owner giữ Task, cancel và checkCancellation |
| Callback SDK giữ mạnh controller | Controller cũ không deallocate, RAM tăng | Weak capture, detach delegate, stop session, kiểm tra retain graph |
| Coi `.inactive` như người dùng thoát app | Hủy phiên hoặc xóa dữ liệu khi có cuộc gọi/overlay | Pause tài nguyên UI, giữ trạng thái nghiệp vụ |
| Một scene background thì ngắt mọi scene | Cửa sổ đang active cũng bị dừng | Điều phối theo từng scene; global resource có owner rõ |
| Scene A và B cùng truy cập camera không điều phối | Session đua nhau, UI không ổn định | Arbiter/lock theo phiên và UX báo bận |
| Dùng scene state cho phiếu đã lưu | Dữ liệu biến mất khi scene không được khôi phục | DB/transaction làm nguồn chân lý |
| Worker nền cố cập nhật một view đã đóng | Crash/race/không hiện gì | Persist trạng thái, UI đọc lại khi mở |
| Xin quyền camera dựa trên flag đã lưu | Người dùng thu hồi quyền, app vẫn cố dùng | Kiểm tra authorization status hiện tại |
| Retry mạng bằng operation ID mới | Tạo bản ghi trùng khi ACK bị mất | Outbox + idempotency server |
| Dùng timer foreground để hứa sync nền | Sync không chạy khi app suspend | Scheduler nền hợp lệ, chính sách pending/retry |
| Bọc mã nền tảng trong domain | Khó unit test, đổi SDK ảnh hưởng nhiều màn hình | Protocol/adapter ở biên nền tảng |

### 13.1. Dùng Instruments và dữ liệu chẩn đoán đúng cách

Khi nghi ngờ rò rỉ hoặc tiêu thụ tài nguyên bất thường:

1. Mở/đóng màn hình quét 20 lần, chuyển tab và active/background nhiều chu kỳ.
2. Quan sát số instance `UIViewController`, adapter, player/session còn sống bằng **Instruments Allocations/Leaks**, Xcode Memory Graph hoặc công cụ phù hợp.
3. Kiểm tra retaining path: owner → closure → controller, observer token → closure, timer → owner, SDK → delegate.
4. Dùng Time Profiler/Energy Log khi có khả năng đo để quan sát CPU, pin và camera hoạt động khi không cần.
5. Kiểm tra log sự kiện start/pause/stop/interruption nhưng **không ghi video, vị trí chính xác, mã hàng nhạy cảm hoặc token** vào telemetry tùy tiện.
6. Sửa đường sở hữu rồi đo lại, đừng chỉ kiểm tra “không còn crash”.

Một instance controller vẫn còn ngay sau khi dismiss chưa đủ kết luận leak; cần phân biệt **retention tạm do transition/task đang chạy** với leak giữ lâu ngoài ý muốn.

## 14. Ma trận kiểm thử vòng đời view và scene

### 14.1. Kiểm thử theo cấp

| Cấp | Phạm vi | Điều cần chứng minh |
|---|---|---|
| Unit – resource coordinator | Giả lập view visible/hidden và phase active/inactive/background | Start/pause đúng, gọi lặp idempotent |
| Unit – cancellation | Fake repository trả chậm, đổi ID rồi hủy | Không cập nhật dữ liệu cũ, không hiện lỗi hủy |
| Unit – permission mapper | Authorized/denied/restricted/notDetermined | UI nhận đúng kết quả, có fallback |
| Integration – AVFoundation adapter | Session thật/fake delegate và queue | Không start trùng, interruption được quản lý |
| Integration – repository | Transaction lưu phiếu + outbox, DB khôi phục | Không báo lưu khi chưa commit; dữ liệu còn sau mở lại |
| Integration – sync API | Server ghi xong rồi mất ACK, trả 401/409/503 | Không trùng phiếu; phân loại lỗi và retry đúng |
| UI – SwiftUI/UIKit | Mở sheet, đổi tab, pop navigation, đóng view | Resource owner được pause/cleanup đúng |
| Multiwindow – iPad | Hai scene cùng mở, đổi focus | State theo scene, tài nguyên chung được điều phối |
| Device – background | Scene inactive/background rồi foreground | Dừng/resume tài nguyên theo quyền và nhu cầu hiện tại |
| Device – process death | Hệ thống thu hồi tiến trình khi background | Dữ liệu commit tồn tại; scene state chỉ khôi phục khi OS hỗ trợ |
| Device – permission | Thu hồi camera/location trong Settings | Ứng dụng không dùng trạng thái quyền cũ |
| Release – performance | Bản Release trên iPhone/iPad mục tiêu | Không giữ tài nguyên bất thường; background behavior hợp lệ |

### 14.2. Các ca kiểm thử có mã

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| IOS-LC-01 | Mở scanner rồi đóng sheet 10 lần | Mỗi phiên chỉ có một session hữu hiệu; sau đóng không còn scan |
| IOS-LC-02 | View scanner vẫn hiện nhưng scene chuyển inactive | Scanner pause; không giữ camera active trái chính sách |
| IOS-LC-03 | Scene active trở lại sau mở Settings và quyền camera bị thu hồi | Không start session; UI có cách nhập mã thủ công |
| IOS-LC-04 | Thay đổi ID trong `.task(id:)` khi request cũ chưa hoàn tất | Kết quả cũ không ghi đè dữ liệu mới |
| IOS-LC-05 | Task được tạo thủ công, view biến mất | Owner hủy task hoặc chuyển trách nhiệm có chủ đích; không update UI đã hủy |
| IOS-LC-06 | Nhận interruption của camera khi đang quét | UI có trạng thái tạm dừng/lỗi phù hợp, không vòng start vô hạn |
| IOS-LC-07 | Dùng timer ở màn hình thời lượng rồi background | Timer UI tạm dừng; thời lượng tính lại từ timestamp khi trở lại |
| IOS-LC-08 | iPad mở 2 cửa sổ: A quét, B xem báo cáo | B thay phase không phá tài nguyên không thuộc B; dữ liệu chung vẫn nhất quán |
| IOS-LC-09 | Scene A và B cùng xin tài nguyên camera độc quyền | Coordinator từ chối hoặc chuyển quyền có kiểm soát, không đua session |
| IOS-LC-10 | Lưu phiếu offline, đóng màn hình, kill process, mở lại | Phiếu và outbox còn; UI báo chờ đồng bộ |
| IOS-LC-11 | Server đã ghi nhưng phản hồi mất, client retry | Cùng operation ID; server không tạo phiếu trùng |
| IOS-LC-12 | Hủy app bằng force-quit rồi chờ task nền | Không coi việc OS không chạy nền là lỗi logic; vẫn còn outbox |
| IOS-LC-13 | Quan sát Notifications/timer rồi pop navigation | Không có event nhân đôi; controller/closure không bị giữ dài |
| IOS-LC-14 | Tắt Bluetooth/vị trí khi màn dùng tính năng | Permission/hardware state được kiểm tra lại, fallback rõ ràng |
| IOS-LC-15 | SDK scanner callback từ background thread sau dismiss | Không chạm UI sai actor/không điều hướng màn đã đóng |
| IOS-LC-16 | Cài bản nâng cấp ứng dụng với nhiều phiếu pending | Migration và lịch đồng bộ không làm mất hoặc nhân bản dữ liệu |

### 14.3. Phân biệt các cách thử tiến trình

**Đổi tab**, **dismiss sheet**, **scene background**, **đóng một cửa sổ**, **hệ thống thu hồi tiến trình** và **người dùng force-quit** là những đường vòng đời khác nhau. Không coi một thao tác trên simulator là đại diện hoàn toàn cho thiết bị thật.

Để kiểm thử khôi phục:

1. Dùng build thử với dữ liệu không nhạy cảm; lưu một phiếu offline và xác nhận transaction đã commit.
2. Đưa app xuống nền; sau đó mô phỏng **hệ thống kết thúc tiến trình** bằng phương pháp thử có kiểm soát.
3. Mở app theo đường có thể cho phép scene restoration; đọc database và xem state được khôi phục đúng.
4. Lặp lại phép thử riêng với người dùng force-quit và với đóng cửa sổ trên iPad, không ghép kết quả của chúng.
5. Kiểm tra tài nguyên camera/BLE/observer được tạo lại theo điều kiện mới; không khôi phục session object từ snapshot cũ.

Nếu một bài test không tái tạo đúng trạng thái saved scene của OS, kết luận chỉ nên giới hạn ở **dữ liệu bền vững và tính đúng đắn của adapter**, không tuyên bố scene state luôn/không bao giờ được hệ thống phục hồi.

## 15. Bài tập tình huống: sửa ứng dụng kiểm kê tiêu thụ tài nguyên sai

### Đề bài

Ứng dụng **Kiểm Kê Nhanh** dùng SwiftUI trên iPhone và iPad, có màn hình quét barcode qua AVFoundation, xem báo cáo, lưu phiếu khi offline và đồng bộ khi hệ thống cho phép. Nhóm triển khai:

```swift
import SwiftUI
import AVFoundation

struct ScanScreen: View {
    @State private var session = AVCaptureSession()

    var body: some View {
        Button("Quét mã") {
            session.startRunning()
        }
        .onAppear {
            Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in
                print("scan timer")
            }
        }
    }
}
```

Ở chỗ khác, callback nhận mã ghi vào `@State` của màn hình rồi gọi HTTP API ngay. Không có database và không tách outbox. Trên iPad, hai cửa sổ có thể cùng mở quét; khi đưa app xuống nền, đôi khi preview bị treo. Khi đổi tab nhiều lần, số lần `print("scan timer")` tăng; khi app bị kết thúc, một số phiếu biến mất.

Yêu cầu:

1. Chỉ ra **ít nhất tám vấn đề** về vòng đời view/scene, timer, camera, quyền, threading, ownership, lưu dữ liệu và đa cửa sổ.
2. Đề xuất các trạng thái `Idle`, `CheckingPermission`, `Running`, `Paused`, `Interrupted`, `PermissionDenied` cho scanner; xác định ai giữ chúng.
3. Vẽ đường đi SwiftUI → scanner adapter → use case → repository → database/outbox → sync service.
4. Trình bày quy tắc start/pause/stop cho scanner theo **view visibility và scene phase**, kể cả khi callback quyền đến chậm.
5. Giải thích vì sao `Timer.scheduledTimer` chưa giữ token hoặc invalidate sẽ tạo sự kiện nhân đôi, và vì sao `[weak self]` không thay cho hủy timer.
6. Mô tả chính sách nếu scene A đang quét mà scene B cũng yêu cầu camera.
7. Tách kết quả `SavedLocally`, `PendingSync`, `Synced`, `Conflict`; quy định khi nào người dùng được xem là đã lưu.
8. Thiết kế **hai unit test, hai integration test, bốn device/multiwindow tests**.
9. Nêu ba loại telemetry cần thu để chẩn đoán nhưng không để lộ dữ liệu kiểm kê hay hình ảnh camera.

### Gợi ý tự đối chiếu

**Những lỗi nổi bật:**

- `AVCaptureSession` được gắn trực tiếp với view mà không có adapter quản lý session queue và lifecycle.
- `startRunning()` là thao tác đồng bộ, có thể chặn UI nếu gọi trên luồng chính.
- Không kiểm tra quyền camera, `NSCameraUsageDescription` và trạng thái phần cứng.
- Không kết hợp view visible với `scenePhase`, nên có thể để camera hoạt động khi scene inactive/background.
- Timer được tạo sau mỗi lần onAppear, không giữ handle để invalidate.
- `@State` của view không bảo đảm phiếu tồn tại sau khi đóng scene/process death.
- Không có outbox/transaction, việc gọi HTTP trực tiếp gắn với screen lifecycle.
- Không có idempotency nếu server xử lý thành công nhưng client mất ACK.
- Hai cửa sổ có thể tranh cùng tài nguyên camera và điều phối state sai.
- Không giới hạn callback đến muộn/khác actor, dễ cập nhật màn đã đóng.

**Hướng giải:**

```text
SwiftUI ScanScreen:
    trạng thái hiển thị, sheet, permission explanation
    phối hợp visible và scenePhase

ScannerCoordinator / AVFoundation adapter:
    state machine của phiên quét
    serial queue/actor thích hợp
    startIfEligible, pause, stop, interruption, teardown
    giới hạn callback và sở hữu phiên theo scene

InventoryUseCase:
    kiểm tra mã/số lượng, trả kết quả nghiệp vụ

Repository:
    transaction { save form; enqueue outbox(operationId) }
    dữ liệu được khôi phục từ database

SyncService:
    đọc thao tác pending, gửi với operationId ổn định
    chạy theo điều kiện OS, retry/idempotency, không giữ view
```

**Kiểm thử:** Unit test điều kiện `visible && active && authorized`; unit test cancellation/late callback. Integration test scanner start/pause nhiều chu kỳ và transaction/outbox; thiết bị thử tắt quyền rồi trở lại, interruption khi đang quét, hai cửa sổ iPad đổi focus, và offline/process death rồi đồng bộ. Telemetry có thể ghi số lần start/stop/interruption, thời lượng session và mã lỗi đã chuẩn hóa; tránh log ảnh camera, barcode mang dữ liệu cá nhân hoặc token.

## 16. Checklist và kết luận

Trước khi tích hợp một tài nguyên iOS, hãy kiểm tra:

1. **Owner rõ ràng:** resource thuộc view, scene, process-level service hay dữ liệu bền vững?
2. **Điều kiện chạy rõ ràng:** view có còn hiện, scene có active, permission và hardware còn hợp lệ?
3. **Start idempotent:** nhiều `onAppear` hoặc callback cùng đến không tạo session/timer trùng?
4. **Có pause và release:** scene inactive/background hay view biến mất thì tài nguyên foreground-only được dừng đúng?
5. **Không dựa vào callback khi kill:** dữ liệu quan trọng đã commit trước khi báo thành công, không chờ `deinit`?
6. **Cancellation đúng:** `.task` và Task thủ công được hủy phù hợp; kết quả cũ không cập nhật view mới?
7. **Không leak:** observer token, Timer, Combine subscription, delegate và closure có đường cleanup rõ?
8. **Hỗ trợ nhiều scene:** một cửa sổ thay phase không phá phiên của cửa sổ khác; hardware chung có coordinator?
9. **Tách background/data:** outbox bền vững và API nền hợp lệ; không hứa lịch chạy chính xác?
10. **Quyền và riêng tư:** camera/vị trí/BLE/audio được xin và kiểm tra đúng lúc, không log dữ liệu nhạy cảm?
11. **Đã test thực tế:** chuyển tab, dismiss, inactive/background, interruption, multiwindow, process death và force-quit riêng biệt?

**Điểm cần nhớ:** **View lifecycle** quyết định tài nguyên phục vụ một màn hình có còn cần hoạt động; **scene lifecycle** quyết định hoàn cảnh tương tác của từng cửa sổ; **tiến trình ứng dụng** là phạm vi RAM có thể bị hệ thống thu hồi; còn **dữ liệu bền vững** phải tồn tại độc lập với cả ba. Khi lựa chọn đúng owner, điều kiện start/pause/stop, cơ chế hủy và đường lưu dữ liệu, ứng dụng iOS sẽ ít rò rỉ, sử dụng phần cứng có trách nhiệm và phục hồi công việc của người dùng đáng tin cậy hơn.
