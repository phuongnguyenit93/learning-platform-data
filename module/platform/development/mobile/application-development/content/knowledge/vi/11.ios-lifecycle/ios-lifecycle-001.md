# Phân biệt vòng đời application và vòng đời scene

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **vòng đời application/process** và **vòng đời scene** trên iOS, giải thích vì sao chúng không phải hai tên gọi cho cùng một chuỗi sự kiện.
2. Nhận diện trách nhiệm của `UIApplicationDelegate`, `UISceneDelegate`, `UIWindowScene` và `scenePhase` khi xây dựng giao diện UIKit hoặc SwiftUI.
3. Chọn nơi lưu **trạng thái giao diện từng cửa sổ**, **trạng thái phiên dùng chung** và **dữ liệu nghiệp vụ cần tồn tại sau khi tiến trình bị chấm dứt**.
4. Xử lý chuyển foreground/background, tác vụ bất đồng bộ, quyền truy cập, deep link, thông báo và đồng bộ offline mà không dựa vào callback vòng đời như một bảo đảm tuyệt đối.
5. Thiết kế kịch bản kiểm thử trên iPhone/iPad, bao gồm nhiều cửa sổ, chuyển nền, chấm dứt tiến trình và phục hồi dữ liệu.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng cần hoạt động ổn định trên Android và iOS, sử dụng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền. Trên iOS, nhầm lẫn giữa **ứng dụng đang chạy** với **một giao diện đang hiển thị** dễ dẫn đến lỗi: camera tiếp tục mở khi màn hình đã rời đi, callback cập nhật cửa sổ không còn tồn tại, hoặc phiếu chưa đồng bộ bị mất khi hệ điều hành thu hồi tiến trình.

**Nguyên tắc cốt lõi:** *application* biểu diễn phạm vi hoạt động và tài nguyên ở cấp ứng dụng/tiến trình; *scene* biểu diễn một phiên giao diện cụ thể. Một ứng dụng có thể có **nhiều scene**, và vòng đời scene không tương đương với việc tiến trình ứng dụng được tạo hay bị kết thúc.

## 1. Hai trục vòng đời trên iOS

### 1.1. Application/process lifecycle

Ở cấp application, iOS quản lý việc khởi chạy ứng dụng, chuyển trạng thái hoạt động của tiến trình, giới hạn sử dụng tài nguyên và khả năng đình chỉ hoặc chấm dứt tiến trình. Các trách nhiệm ở phạm vi này thường gồm:

- Thiết lập dịch vụ dùng chung, dependency injection, cấu hình logging không chứa dữ liệu nhạy cảm.
- Tổ chức luồng đăng ký remote notifications, nhận sự kiện từ hệ thống hoặc tích hợp SDK cần điểm vào ứng dụng.
- Khởi tạo repository, quản lý session và kết nối đến cơ chế thực thi nền thích hợp.
- Bảo đảm dữ liệu nghiệp vụ quan trọng được ghi xuống lưu trữ bền vững thay vì chỉ nằm trong RAM.

`UIApplicationDelegate` vẫn có vai trò trong ứng dụng UIKit sử dụng scene, nhưng **không nên xem mọi callback cũ của AppDelegate là callback của từng cửa sổ**. Kể từ mô hình scene của iOS 13, nhiều thay đổi foreground/background của UI được xử lý tại `UISceneDelegate`; các callback application lifecycle kiểu cũ có thể không được gọi theo cách ứng dụng không dùng scene từng mong đợi.

### 1.2. Scene lifecycle

Một **scene** đại diện cho một phiên giao diện được hệ thống quản lý. Với ứng dụng UIKit có cửa sổ, loại thường gặp là `UIWindowScene`; một ứng dụng có thể có nhiều cửa sổ/scene, đặc biệt trên iPad khi hỗ trợ đa cửa sổ.

Trách nhiệm ở cấp scene thường gồm:

- Tạo và kết nối cây giao diện của cửa sổ, gắn `UIWindow` với `UIWindowScene`.
- Quản lý điều hướng, mục đang mở, bộ lọc đang chọn và thành phần UI riêng cho từng cửa sổ.
- Tạm dừng hoạt động **phục vụ việc hiển thị** khi scene không còn active; khôi phục khi scene hoạt động lại.
- Tiếp nhận hoạt động điều hướng hoặc liên kết chuyển đến scene tương ứng.
- Giải phóng tài nguyên giao diện khi scene bị ngắt kết nối, theo đúng hợp đồng của API.

Không phải mọi `UIScene` đều là cửa sổ thông thường. Các loại scene/role khác có thể tồn tại tùy tính năng và nền tảng. Bài này tập trung vào **window scene của ứng dụng iOS/iPadOS**.

### 1.3. So sánh nhanh

| Câu hỏi | Application/process | Scene/cửa sổ |
| --- | --- | --- |
| Phạm vi | Ứng dụng, tiến trình và dịch vụ dùng chung. | Một phiên giao diện cụ thể. |
| Số lượng | Một tiến trình ứng dụng có thể chứa nhiều scene. | Có thể có nhiều scene trong một app khi nền tảng/cấu hình cho phép. |
| Điểm vào UIKit | `UIApplicationDelegate` và những API ứng dụng liên quan. | `UISceneDelegate`, `UIWindowScene`, `UIWindow`. |
| Điểm quan sát SwiftUI | `App`, dịch vụ dùng chung, các API delegate bridge khi cần. | `Scene`/`WindowGroup`, môi trường `scenePhase` và state của từng view/scene. |
| Dữ liệu phù hợp | Repository, cấu hình phiên, hàng đợi nghiệp vụ bền vững và service. | Tab được chọn, tuyến điều hướng, focus, bộ lọc hiển thị của cửa sổ. |
| Khi không còn active | Tiến trình có thể vẫn tồn tại, bị hạn chế chạy hoặc đình chỉ. | UI của scene đó không nhận tương tác dù scene khác có thể vẫn active. |
| Khi bị hủy/đứt kết nối | Tiến trình có thể chấm dứt bất ngờ, không có callback dọn dẹp chắc chắn. | Scene có thể disconnect nhưng session vẫn được giữ để kết nối/phục hồi về sau. |

**Ví dụ:** trên iPad, một cửa sổ hiển thị danh sách phiếu, cửa sổ thứ hai mở chi tiết phiếu. Khi cửa sổ chi tiết chuyển trạng thái inactive, **không nên đăng xuất toàn bộ ứng dụng**, đóng repository dùng chung hoặc ngừng công việc nghiệp vụ chỉ vì scene đó thay đổi trạng thái.

## 2. Các trạng thái: những gì người học dễ nhầm nhất

### 2.1. Trạng thái ứng dụng và tiến trình

Một cách mô tả khái niệm phổ biến:

| Trạng thái | Ý nghĩa | Hệ quả thiết kế |
| --- | --- | --- |
| **Not running** | Tiến trình ứng dụng chưa chạy hoặc đã bị kết thúc. | UI không còn trong RAM; lần mở sau cần khởi tạo lại từ trạng thái bền vững. |
| **Foreground active** | Ứng dụng có phần giao diện đang nhận tương tác phù hợp. | Có thể xử lý thao tác chủ động, cập nhật UI. |
| **Foreground inactive** | Ứng dụng ở foreground nhưng tạm thời không nhận sự kiện theo cách bình thường, ví dụ do chuyển tiếp hoặc gián đoạn. | Dừng hiệu ứng/nhập liệu nhạy thời điểm khi cần; không tự kết luận người dùng đã rời app. |
| **Background** | Ứng dụng không còn ở foreground; thời gian thực thi có thể bị giới hạn. | Ghi dữ liệu quan trọng từ trước, thực hiện phần việc nền theo API được phép. |
| **Suspended** | Hệ thống giữ tiến trình trong bộ nhớ nhưng không cho nó chạy mã thông thường. | Không dựa vào timer, vòng lặp hoặc coroutine/Task đang chạy để tiếp tục làm việc. |
| **Terminated** | Tiến trình bị kết thúc do người dùng, hệ thống, lỗi hoặc các nguyên nhân khác. | Không có bảo đảm sẽ nhận callback trước khi bị dừng; cần phục hồi từ dữ liệu trên đĩa. |

Đây là **mô hình để tư duy**, không phải tất cả đều là giá trị của một enum SwiftUI. Ví dụ `scenePhase` chỉ biểu diễn các trường hợp `.active`, `.inactive`, `.background`; không có `.suspended` hoặc `.terminated`. Application state ở UIKit cũng không cung cấp một callback đáng tin cậy cho mọi cách tiến trình kết thúc.

### 2.2. Trạng thái scene

Với một scene giao diện, các chuyển tiếp thường gặp là:

```mermaid
stateDiagram-v2
    [*] --> Connected: Kết nối phiên giao diện
    Connected --> Inactive: Sẵn sàng / tạm không active
    Inactive --> Active: Bắt đầu nhận tương tác
    Active --> Inactive: Gián đoạn / chuyển trạng thái
    Inactive --> Background: Rời foreground
    Background --> Inactive: Quay lại foreground
    Background --> Disconnected: Hệ thống ngắt kết nối
    Inactive --> Disconnected: Scene bị gỡ / ngắt
    Disconnected --> [*]
```

Sơ đồ là **cách khái quát**, không phải bảo đảm thứ tự và số lần callback. Trình tự thực tế có thể thay đổi tùy thiết bị, loại scene, cách mở/đóng, hệ điều hành và tác động bên ngoài. Không thiết kế giao dịch dữ liệu quan trọng theo giả định “chắc chắn sẽ gọi lần lượt tất cả callback”.

### 2.3. Ví dụ hai cửa sổ cùng tiến trình

```mermaid
flowchart TB
    P["Application / Process dùng chung"]
    P --> R["Repository + dữ liệu offline + session"]
    P --> S1["UIWindowScene A: danh sách phiếu"]
    P --> S2["UIWindowScene B: chi tiết phiếu"]
    S1 --> V1["Điều hướng, bộ lọc, focus riêng"]
    S2 --> V2["Phiếu đang mở, sheet, focus riêng"]
    S1 -->|Đọc/ghi qua API| R
    S2 -->|Đọc/ghi qua API| R
```

Nếu scene B đóng, scene A vẫn có thể hoạt động. Nếu **tiến trình** bị iOS chấm dứt, cả hai cây UI trong RAM đều biến mất; repository phải có dữ liệu bền vững để khôi phục về sau. Do đó, **state riêng theo scene** và **dữ liệu nghiệp vụ dùng chung** cần có quyền sở hữu khác nhau.

## 3. UIKit: AppDelegate xử lý việc gì?

Trong ứng dụng UIKit, `UIApplicationDelegate` thường là nơi tiếp nhận những sự kiện ở cấp ứng dụng hoặc cần phối hợp với hệ thống. Điểm vào điển hình:

```swift
import UIKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]?
    ) -> Bool {
        // Thiết lập dependency, logging, cấu hình chung.
        // Không tạo mọi UIWindow tại đây nếu app dùng scene lifecycle.
        return true
    }

    func application(
        _ application: UIApplication,
        configurationForConnecting connectingSceneSession: UISceneSession,
        options: UIScene.ConnectionOptions
    ) -> UISceneConfiguration {
        // Tên cấu hình phải tương ứng cấu hình scene của dự án.
        UISceneConfiguration(
            name: "Default Configuration",
            sessionRole: connectingSceneSession.role
        )
    }
}
```

**Điều kiện ví dụ:** project đã khai báo scene configuration phù hợp (ví dụ thông qua Application Scene Manifest trong cấu hình Xcode) và liên kết đúng `SceneDelegate`. Tên `"Default Configuration"` chỉ là ví dụ minh họa; nếu project dùng cấu hình hoặc scene role khác, cần ánh xạ đúng.

### 3.1. Những trách nhiệm cấp ứng dụng phù hợp

- Thiết lập dependency container, repository hoặc dịch vụ chia sẻ.
- Tiếp nhận các callback ứng dụng do SDK/hệ thống yêu cầu, ví dụ đăng ký nhận device token APNs qua API tương ứng.
- Phối hợp đăng ký tác vụ nền tại thời điểm phù hợp với hợp đồng `BGTaskScheduler`.
- Xử lý sự kiện liên quan scene session ở mức application khi được thông báo, chẳng hạn session bị loại khỏi hệ thống.

Trong dự án **đã dùng UIScene**, không đặt toàn bộ logic hiển thị/điều hướng ở AppDelegate rồi luôn truy cập một `window` duy nhất. Đó là giả định dễ hỏng khi ứng dụng hỗ trợ nhiều scene.

### 3.2. Cảnh báo về applicationWillTerminate

Callback `applicationWillTerminate(_:)` **không được bảo đảm gọi** trong mọi trường hợp, đặc biệt khi ứng dụng đã bị đình chỉ hoặc bị hệ điều hành chấm dứt để thu hồi tài nguyên. Không dùng callback đó làm **nơi duy nhất ghi nháp, lưu đơn hàng hoặc hoàn tất đồng bộ**.

Đúng hơn, khi người dùng nhấn **Lưu**, ứng dụng nên ghi dữ liệu vào cơ sở dữ liệu/file một cách bền vững và xác nhận kết quả ngay sau khi ghi thành công. Các callback nền chỉ là cơ hội bổ sung để dọn tài nguyên, lưu UI state hoặc lập lịch phù hợp, không phải thay thế giao dịch.

## 4. UIKit: SceneDelegate và vòng đời giao diện

`UISceneDelegate` cung cấp callback theo **từng scene**, còn `UIWindowSceneDelegate` phù hợp với cửa sổ giao diện. Với ứng dụng sử dụng scene, một lớp có thể viết:

```swift
import UIKit

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        guard let windowScene = scene as? UIWindowScene else {
            return
        }

        let window = UIWindow(windowScene: windowScene)
        let root = UIViewController()
        root.view.backgroundColor = .systemBackground
        root.title = "Kiểm kê"
        window.rootViewController = UINavigationController(
            rootViewController: root
        )
        self.window = window
        window.makeKeyAndVisible()

        // Khôi phục điều hướng hoặc xử lý URL/user activity nếu phù hợp.
    }

    func sceneDidBecomeActive(_ scene: UIScene) {
        // Tiếp tục hoạt động UI của scene này nếu thích hợp.
    }

    func sceneWillResignActive(_ scene: UIScene) {
        // Tạm dừng hiệu ứng, phiên nhập liệu nhạy thời điểm của scene.
    }

    func sceneWillEnterForeground(_ scene: UIScene) {
        // Kiểm tra state mới và chuẩn bị hiển thị.
    }

    func sceneDidEnterBackground(_ scene: UIScene) {
        // Lưu state nhỏ của cửa sổ nếu cần; không khởi chạy tác vụ dài tùy ý.
    }

    func sceneDidDisconnect(_ scene: UIScene) {
        // Nhả tài nguyên UI gắn với scene này khi không còn kết nối.
    }
}
```

Đoạn mã **minh họa các callback**; `UIViewController` trống không phải UI nghiệp vụ hoàn chỉnh. Với dự án thật, tạo root controller từ coordinator/dependency container và kiểm tra đường đi URL hoặc state restoration ngay khi scene kết nối.

### 4.1. Ý nghĩa từng callback

| Callback | Ý nghĩa khái quát | Hành động phù hợp | Không nên làm |
| --- | --- | --- | --- |
| `scene(_:willConnectTo:options:)` | Scene được kết nối để tạo/khôi phục UI. | Tạo window, gắn root, tiếp nhận trạng thái khởi tạo và URL. | Reset repository hoặc xóa dữ liệu toàn app vì một cửa sổ vừa mở. |
| `sceneDidBecomeActive(_:)` | Scene có thể nhận tương tác bình thường. | Tiếp tục camera preview/animation cần cho UI; làm mới hiển thị nếu có dữ liệu mới. | Khởi tạo lại mọi service hoặc tạo nhiều subscription trùng lặp. |
| `sceneWillResignActive(_:)` | Scene sắp ngừng active, có thể chỉ là gián đoạn ngắn. | Tạm dừng tương tác/camera nếu phù hợp, che nội dung nhạy cảm khi cần. | Đăng xuất hoặc kết luận người dùng đóng toàn bộ app. |
| `sceneWillEnterForeground(_:)` | Scene sắp quay về foreground. | Chuẩn bị UI và đối chiếu dữ liệu hiện tại. | Tin RAM luôn chứa dữ liệu mới nhất từ server/scene khác. |
| `sceneDidEnterBackground(_:)` | Scene chuyển sang background. | Ghi state UI nhỏ, nhả tài nguyên chỉ phục vụ hiển thị. | Giả định có thể chạy mạng không giới hạn; chờ đến đây mới lưu nghiệp vụ. |
| `sceneDidDisconnect(_:)` | Scene không còn kết nối với app hiện tại. | Bỏ tham chiếu đến UI/session resource không cần thiết. | Coi đây chắc chắn là scene đã bị người dùng xóa vĩnh viễn hoặc tiến trình đã kết thúc. |

**Điểm dễ nhầm:** `sceneDidDisconnect` không đồng nghĩa `applicationWillTerminate`. Hệ thống có thể giữ `UISceneSession` để kết nối lại về sau. Một scene disconnect cũng không mặc định làm repository toàn ứng dụng ngừng hoạt động.

### 4.2. Scene session và việc loại bỏ session

`UISceneSession` là thông tin đại diện cho một phiên scene do hệ thống quản lý. Một scene có thể disconnect nhưng session vẫn tồn tại. Khi hệ thống loại bỏ scene session, ứng dụng có thể nhận `application(_:didDiscardSceneSessions:)` ở cấp application, theo điều kiện hệ thống.

Điều này có ý nghĩa khi ứng dụng muốn dọn **state điều hướng được lưu riêng cho một session**. Tuy nhiên không được phụ thuộc hoàn toàn vào callback loại bỏ session để xóa dữ liệu nhạy cảm hoặc hoàn tất giao dịch, vì sự kiện có thể được báo ở thời điểm khác hoặc không theo kỳ vọng của luồng hiện tại.

## 5. SwiftUI: App, Scene, WindowGroup và scenePhase

Ứng dụng SwiftUI thường khai báo điểm vào bằng giao thức `App`, ví dụ:

```swift
import SwiftUI

@main
struct InventoryApp: App {
    var body: some Scene {
        WindowGroup {
            InventoryRootView()
        }
    }
}

struct InventoryRootView: View {
    @Environment(\.scenePhase) private var scenePhase
    @SceneStorage("selectedDocumentId") private var selectedDocumentId = 0

    var body: some View {
        VStack {
            Text("Phiếu đang xem: \(selectedDocumentId)")
            Button("Xem phiếu 42") {
                selectedDocumentId = 42
            }
        }
        .onChange(of: scenePhase) { newPhase in
            switch newPhase {
            case .active:
                // Đối chiếu trạng thái UI khi scene có thể tương tác.
                break
            case .inactive:
                // Tạm dừng thao tác UI nhạy thời điểm nếu cần.
                break
            case .background:
                // Dọn việc hiển thị; không chờ lúc này mới lưu phiếu.
                break
            @unknown default:
                break
            }
        }
    }
}
```

Ví dụ dùng `onChange(of:perform:)` tương thích với những deployment target phù hợp (chẳng hạn iOS 16); trên OS mới hơn có overload khác. `WindowGroup` biểu diễn một nhóm cửa sổ/scene và có thể tạo nhiều phiên giao diện khi nền tảng và cấu hình cho phép.

### 5.1. scenePhase phụ thuộc phạm vi quan sát

SwiftUI cho phép đọc `@Environment(\.scenePhase)` ở ngữ cảnh `App`, `Scene` hoặc trong cây `View` phù hợp. Phạm vi của giá trị được quan sát và cách nó tổng hợp các scene có thể khác nhau tùy vị trí quan sát và phiên bản hệ thống.

**Quy tắc:** nếu logic cần phản ứng cho **một cửa sổ cụ thể**, hãy đặt việc quan sát ở view/scene sở hữu cửa sổ đó thay vì suy rằng một giá trị ở cấp app luôn đại diện riêng cho cửa sổ mình quan tâm. Nếu logic cần dịch vụ chung, đặt nó ở owner dùng chung và phân biệt sự kiện từng scene với sự kiện ứng dụng.

### 5.2. @SceneStorage, @State và dữ liệu bền vững

| Công cụ / nơi lưu | Dùng cho | Không nên dùng cho |
| --- | --- | --- |
| `@State` | Trạng thái UI cục bộ, ví dụ tab đang chọn hoặc sheet đang mở. | Bản ghi nghiệp vụ cần phục hồi sau crash/process termination. |
| `@SceneStorage` | Giá trị nhỏ gắn với phiên scene để hỗ trợ khôi phục UI khi phù hợp. | Database, tập ảnh, dữ liệu nhạy cảm hoặc dữ liệu phải được cam kết lưu. |
| `@AppStorage` | Thiết lập đơn giản ở phạm vi app dựa trên UserDefaults. | Mật khẩu, token bí mật, dữ liệu giao dịch quan trọng hoặc hàng đợi đồng bộ. |
| Model/observable state | Trạng thái hiển thị được tính từ repository, dễ phản hồi thay đổi. | Là bản sao duy nhất của dữ liệu chưa được lưu. |
| Database/file/Keychain theo nhu cầu | Dữ liệu nghiệp vụ bền vững, tệp lớn, credential phù hợp. | Điều khiển focus hoặc trạng thái animation tức thời của một view. |

`@SceneStorage` hỗ trợ khôi phục một số state của scene nhưng **không bảo đảm giao dịch** như database. Đừng hiểu “có thể restore scene” thành “dữ liệu chưa bấm Lưu chắc chắn không mất”. Đối với biểu mẫu quan trọng, lưu bản nháp có chủ đích theo chiến lược sản phẩm.

### 5.3. Còn dùng AppDelegate trong SwiftUI được không?

Có. Khi SDK cần callback từ `UIApplicationDelegate`, SwiftUI có thể kết nối delegate phù hợp bằng `@UIApplicationDelegateAdaptor`:

```swift
import SwiftUI
import UIKit

final class NotificationAppDelegate: NSObject, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]?
    ) -> Bool {
        // Khởi tạo dịch vụ cần chạy ở cấp application.
        return true
    }

    func application(
        _ application: UIApplication,
        didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data
    ) {
        // Chuyển token cho dịch vụ đăng ký APNs của app.
    }
}

@main
struct NotificationsApp: App {
    @UIApplicationDelegateAdaptor(NotificationAppDelegate.self)
    private var appDelegate

    var body: some Scene {
        WindowGroup {
            Text("Ứng dụng nhận thông báo")
        }
    }
}
```

Hai mẫu `@main` ở bài là **hai phương án ứng dụng độc lập** để minh họa; không sao chép cả hai `@main` vào cùng một target. Callback APNs cũng chỉ hoạt động đúng khi signing, capability, đăng ký remote notification và backend được cấu hình phù hợp; delegate bridge không tự cấp quyền nhận push.

## 6. Vòng đời một màn hình không phải vòng đời một scene

Trong UIKit, các callback `viewDidLoad`, `viewWillAppear`, `viewDidDisappear` thuộc **UIViewController**, không phải `UISceneDelegate`. Một màn hình chi tiết có thể biến mất vì người dùng quay về danh sách trong khi cửa sổ và application vẫn active.

Trong SwiftUI, `onAppear`, `onDisappear` và `.task` phụ thuộc **vòng đời view và identity**, không đồng nghĩa scene được tạo hay app chuyển nền. Một `View` có thể được dựng lại, một danh sách có thể tái sử dụng phần tử, hoặc một màn hình có thể tạm không hiển thị trong cùng scene.

| Sự kiện | Vòng đời thường liên quan | Ví dụ phản ứng đúng |
| --- | --- | --- |
| Người dùng bấm Back khỏi trang chi tiết | View/UIViewController | Hủy request chỉ phục vụ UI trang đó; không đóng DB chung. |
| Chuyển tab trong cùng cửa sổ | View và điều hướng | Giữ hoặc hủy observer theo nhu cầu UI; scene vẫn active. |
| Nhận cuộc gọi hoặc Control Center tạm che giao diện | Scene foreground/inactive | Tạm dừng camera/animation nhạy thời điểm; không xóa draft. |
| Chuyển app sang nền | Scene và chính sách ứng dụng | Dừng preview, giữ dữ liệu bền vững, tuân thủ giới hạn background. |
| Mở cửa sổ thứ hai trên iPad | Một scene mới | Tạo state điều hướng riêng, dùng repository chung được điều phối. |
| iOS thu hồi tiến trình | Process | Không trông chờ callback; dữ liệu phải đã được ghi. |

**Quyền sở hữu phải khớp thời gian sống:** camera preview có thể thuộc màn hình quét; một bộ đồng bộ offline không nên thuộc đối tượng view vừa bị đóng. Application/scene lifecycle giúp xác định mốc dọn dẹp, nhưng không thay thế thiết kế sở hữu resource.

## 7. Quản lý trạng thái khi có nhiều scene

### 7.1. Chia state thành ba mức

**(1) UI state của từng scene:** tuyến điều hướng, bộ lọc, vị trí cuộn, dialog và phiếu đang xem. Hai cửa sổ có thể mở hai phiếu khác nhau.

**(2) State dùng chung khi tiến trình đang chạy:** session người dùng, repository, cache có giới hạn, service truy cập API. Các scene sử dụng chung nhưng phải phối hợp update.

**(3) Dữ liệu bền vững:** phiếu, bản nháp, hàng đợi gửi lại, tệp ảnh, đánh dấu đã đồng bộ, thay đổi có thể khôi phục. Dữ liệu này tồn tại độc lập với việc có scene hay không.

```text
App/process
  SharedRepository
    LocalDatabase / Files
    SyncService
  Scene A
    Navigation: List -> Document 12
    Filter: pendingOnly
    UI observers
  Scene B
    Navigation: List -> Document 38
    Filter: all
    UI observers
```

Scene A cập nhật phiếu 12 không nên tự ý reset điều hướng của scene B. Nếu hai scene cùng chỉnh sửa một phiếu, repository phải định nghĩa chiến lược nhất quán: khóa thao tác, phát hiện thay đổi, versioning hoặc giải quyết xung đột theo yêu cầu sản phẩm.

### 7.2. Đừng lấy scene đầu tiên trong connectedScenes làm nguồn sự thật

Một phản mẫu thường thấy là:

```swift
// Không nên dùng để suy ra "cửa sổ hiện tại" trong app đa scene:
let anyScene = UIApplication.shared.connectedScenes.first
```

Tập `connectedScenes` có thể chứa **nhiều scene**, trạng thái khác nhau và không có thứ tự phục vụ điều hướng của màn hình hiện tại. Khi cần present UI, dùng `UIWindowScene` gắn với view/controller của tương tác đang diễn ra, hoặc chuyển trách nhiệm cho coordinator thuộc scene đó.

Nếu một dịch vụ dùng chung cần gửi tín hiệu cho UI, nên công bố dữ liệu hoặc sự kiện có ý nghĩa rồi để **scene đang quan sát** quyết định cách trình bày, tránh service đi tìm “một root controller bất kỳ”.

### 7.3. Khôi phục scene không đồng nghĩa tiếp tục cùng một đối tượng

Hệ thống có thể tái kết nối một session, tạo lại controller/view và cho app cơ hội khôi phục điều hướng. Cơ chế như `NSUserActivity`, state restoration API của UIKit hoặc `@SceneStorage` trong SwiftUI giúp tái tạo một số ngữ cảnh, nhưng không bảo đảm toàn bộ instance cũ còn trong RAM.

Thiết kế tốt lưu **định danh phiếu và route nhỏ**, sau đó khi scene hoạt động lại:

1. Xác định tài khoản/phiên hiện tại.
2. Kiểm tra route và ID còn hợp lệ.
3. Tải dữ liệu từ repository.
4. Hiển thị loading/lỗi/phiếu không còn tồn tại khi thích hợp.
5. Khôi phục focus/vị trí UI trong phạm vi khả dụng, không tự giả định mọi thao tác dở dang được hoàn tất.

## 8. Ứng dụng chuyển nền: lưu đúng lúc và dừng đúng việc

### 8.1. Sai lầm: “Đợi sceneDidEnterBackground rồi lưu tất cả”

Giả sử người dùng ghi biên bản và nhấn **Lưu**, nhưng app chỉ giữ dữ liệu trong `@State`. Nhóm dự định đợi `sceneDidEnterBackground` mới ghi vào DB.

Thiết kế này có rủi ro:

- Ứng dụng có thể crash trước khi chuyển nền.
- Hệ điều hành có thể chấm dứt tiến trình mà không cấp thời gian dọn dẹp như mong muốn.
- Người dùng có thể đóng **một cửa sổ** trong khi app còn scene khác đang hoạt động.
- Một sự kiện background không đồng nghĩa giao dịch đã ghi đủ các phần dữ liệu/tệp đính kèm.

**Thiết kế tốt hơn:** khi người dùng bấm Lưu hoặc khi autosave có chủ đích kích hoạt, use case ghi xuống kho bền vững và chỉ hiện **“Đã lưu trên thiết bị”** sau khi được xác nhận. Việc scene chuyển nền có thể tạo cơ hội lưu thêm **trạng thái UI nhẹ**, không phải nơi duy nhất hoàn tất lưu phiếu.

### 8.2. Background execution có giới hạn

iOS thường chỉ cho ứng dụng thời gian hạn chế khi rời foreground, và có những API đặc thù cho tác vụ nền phù hợp:

| Nhu cầu | Hướng xử lý | Giới hạn phải biết |
| --- | --- | --- |
| Hoàn tất phần ghi ngắn khi app vừa chuyển nền | Có thể cân nhắc `beginBackgroundTask(withName:expirationHandler:)` khi phù hợp. | Chỉ xin **thời gian hữu hạn**, phải kết thúc task và xử lý expiration; không bảo đảm được chạy lâu. |
| Đồng bộ định kỳ khi hệ thống cho phép | `BGTaskScheduler` với loại task đúng nhu cầu và cấu hình hợp lệ. | Thời điểm chạy không chính xác theo đồng hồ do app quyết định; hệ thống có thể trì hoãn. |
| Tải file khi app ở nền | Background `URLSession` khi đáp ứng loại công việc. | Cần thiết kế delegate/session và khả năng kết nối lại khi app được khởi chạy. |
| Push dạng background | Remote notifications và background mode hợp lệ khi cần. | Không bảo đảm mọi push được giao hoặc app thức dậy mỗi lần. |
| Camera preview của một scene | Dừng/tạm dừng session khi scene/màn hình không còn tương tác theo nhu cầu. | Không xin background mode chỉ để giữ camera chạy vô hạn. |

Với `beginBackgroundTask`, phải gọi `endBackgroundTask` khi kết thúc và quản lý trường hợp hết thời gian. Không sử dụng nó như một vòng lặp giữ app tồn tại. Đối với `BGTaskScheduler`, identifier và handler phải được đăng ký/cấu hình đúng theo API; lịch chạy phụ thuộc hệ thống, cài đặt và hành vi người dùng.

### 8.3. Nguyên tắc hủy tác vụ UI

Một thao tác **chỉ để hiển thị** (ví dụ tải ảnh xem trước) thường nên hủy khi view biến mất hoặc scene không còn dùng. Một thao tác **nghiệp vụ đã cam kết** (ví dụ ghi phiếu vào DB) cần có quy tắc hoàn thành/rollback rõ ràng. Một tác vụ **đồng bộ kéo dài** cần owner và state riêng, không buộc lifetime vào một `UIViewController` hoặc `SwiftUI View`.

Trong SwiftUI, `.task` tạo tác vụ gắn với lifecycle của view; khi view biến mất, framework có thể hủy tác vụ. Code cần hỗ trợ cancellation, nhưng không thể suy rằng hủy task sẽ tự đảo ngược mọi side effect đã thực hiện.

## 9. Ví dụ xuyên suốt: đồng bộ phiếu khi có hai cửa sổ iPad

### 9.1. Bài toán

Nhân viên mở ứng dụng kiểm kê trên iPad:

- **Scene A:** danh sách 200 phiếu, có bộ lọc “Chưa đồng bộ”.
- **Scene B:** chi tiết phiếu #42, đang thêm ảnh và sửa số lượng.
- Thiết bị mất mạng; phiếu cần lưu vào DB cục bộ và gửi lại khi có kết nối.
- Scene B chuyển inactive khi người dùng mở Control Center; sau đó nhân viên đóng cửa sổ B.
- Scene A vẫn hoạt động và tiếp tục hiển thị phiếu.

### 9.2. Phân quyền sở hữu

| Thành phần | Owner nên có | Lý do |
| --- | --- | --- |
| Bộ lọc danh sách | Scene A | Không ảnh hưởng bộ lọc của scene khác. |
| Phiếu #42 đang xem, focus trường nhập | Scene B | Thuộc ngữ cảnh UI riêng của cửa sổ. |
| Bản ghi phiếu, tệp ảnh đã lưu | Repository/storage | Phải tồn tại sau khi scene B bị đóng hoặc tiến trình bị hủy. |
| Trạng thái “pending/synced” của phiếu | Repository/DB | Mọi scene hiển thị nhất quán từ cùng nguồn dữ liệu. |
| Camera preview đang dùng trong B | Màn hình camera/scene B và adapter SDK | Phải tạm dừng/giải phóng khi UI không còn sử dụng. |
| Hàng đợi đồng bộ và chiến lược thử lại | Service nghiệp vụ + lưu trữ bền vững | Không phụ thuộc vào scene nào đang active. |
| Token đăng nhập | Thành phần phiên và kho credential phù hợp | Không sao chép bí mật vào `@SceneStorage` hoặc route. |

### 9.3. Luồng dữ liệu khuyến nghị

```mermaid
sequenceDiagram
    participant B as Scene B: chi tiết
    participant Repo as Repository/DB
    participant A as Scene A: danh sách
    participant Sync as Sync Service
    participant OS as iOS
    B->>Repo: Lưu phiếu #42 tại thiết bị
    Repo-->>B: Ghi thành công, trạng thái pending
    Repo-->>A: Dữ liệu phiếu #42 thay đổi
    B->>OS: Scene B inactive / bị đóng
    Note over A,Repo: Scene A tiếp tục hiển thị từ DB
    Sync->>Repo: Đọc hàng đợi khi có cơ hội chạy
    Sync->>Repo: Cập nhật synced khi server xác nhận
    Repo-->>A: Trạng thái đồng bộ mới
```

Giao diện không được báo **“Đã đồng bộ”** chỉ vì scene B đóng hoặc scene A cập nhật; điều kiện là **máy chủ đã xác nhận** theo hợp đồng nghiệp vụ. Nếu iOS chấm dứt tiến trình, khi app khởi chạy lại, repository đọc trạng thái `pending` từ DB và gửi lại an toàn, không dựa vào callback còn treo của scene B.

### 9.4. Những điều không nên làm trong tình huống này

- Scene B gọi `logout()` khi `sceneDidDisconnect` vì tưởng cả ứng dụng bị đóng.
- Cả hai scene cùng giữ danh sách phiếu độc lập trong RAM mà không lắng nghe repository.
- Scene B bắt đầu đồng bộ toàn bộ hệ thống từ `sceneDidBecomeActive` mỗi lần được focus, sinh nhiều lần gửi trùng.
- Ghi dữ liệu vào DB **chỉ** trong `sceneDidEnterBackground`.
- Cho phép scene B chia sẻ một instance camera với scene A mà không có chính sách điều phối phiên.
- Xem một callback lifecycle là bằng chứng quyền truy cập camera vẫn còn hợp lệ; người dùng có thể thu hồi quyền trong Settings.

## 10. Quyền truy cập, deep link và thông báo gắn với scene nào?

### 10.1. Quyền camera, vị trí và SDK gốc

Việc xin quyền và trạng thái cấp quyền là quyết định **hệ thống/người dùng**, không chỉ dựa trên việc một scene đang active. Trong ứng dụng có nhiều scene, một cửa sổ có thể đang mở màn hình camera còn cửa sổ khác xem báo cáo.

Đội nên:

1. Chọn owner của phiên camera/sensor; không khởi tạo nhiều session không được thiết bị hỗ trợ.
2. Khi scene chứa camera rời active, đánh giá việc tạm dừng capture, giải phóng resource hoặc bảo vệ thông tin hiển thị.
3. Khi quay lại, kiểm tra **permission hiện tại** thay vì tin vào Bool lưu trong UI state.
4. Hủy delegate/observer và tác vụ liên quan khi owner kết thúc, tránh retain cycle.
5. Không cấp/ghi đè quyền người dùng bằng cách đổi một cờ scene; prompt quyền vẫn do API hệ thống quyết định.

### 10.2. Deep link có thể nhắm vào scene đang có hoặc scene được tạo

Một liên kết vào phiếu hoặc một hoạt động từ hệ thống có thể được tiếp nhận:

- Khi scene kết nối lần đầu qua `scene(_:willConnectTo:options:)`.
- Qua `scene(_:openURLContexts:)` hoặc `scene(_:continue:)` theo loại liên kết/user activity.
- Qua `onOpenURL` hoặc cơ chế routing thích hợp trong SwiftUI.

Không viết logic **chỉ** trong một callback rồi bỏ quên đường mở ứng dụng từ trạng thái cold start, hoặc khi scene đã tồn tại. Điều hướng cần có bước **parse → validate → xác thực/ủy quyền → chọn scene/route → hiển thị**.

Khi mở `https://inventory.example.com/documents/42`, phải kiểm tra người dùng có quyền xem phiếu 42. Việc iOS đã chọn đúng ứng dụng để mở Universal Link **không xác thực quyền nghiệp vụ**.

### 10.3. Push notification là sự kiện ứng dụng, còn UI thuộc scene

Ứng dụng có thể nhận sự kiện APNs/notification thông qua các API delegate và UserNotifications phù hợp. Không nên giả định:

- Có push tức app chắc chắn chạy nền và mọi scene đều active.
- Có notification tức phải mở một controller trong “cửa sổ đầu tiên”.
- Nhận một thông báo đồng nghĩa dữ liệu trong DB đã được cập nhật.

Thay vào đó, xử lý payload/tài khoản đúng nơi, cập nhật repository theo API được phép; khi người dùng chạm thông báo, router chọn scene/ngữ cảnh điều hướng phù hợp. Các scene đang hoạt động tự phản ánh state mới từ repository.

## 11. Một checklist quyết định sự kiện thuộc cấp nào

| Sự kiện hoặc trách nhiệm | App/service | Scene | View/Controller | Persistence |
| --- | --- | --- | --- | --- |
| Khởi tạo dependency container | **Chính** | Không | Không | Có thể nạp dữ liệu cần thiết |
| Mở cửa sổ thứ hai | Phối hợp nếu cần | **Chính** | Root UI được tạo | Không cần reset DB |
| Chuyển tab hoặc mở sheet | Không | Có thể chứa state | **Chính** | Lưu tùy yêu cầu phục hồi |
| Một scene chuyển inactive | Không nên dừng mọi dịch vụ | **Chính** | Tạm dừng UI cần thiết | Không phụ thuộc để lưu phiếu |
| Camera của màn hình quét | Cấp adapter/chính sách tài nguyên | Quan sát visibility | **Owner theo màn hình** | Chỉ lưu ảnh khi có sự kiện nghiệp vụ |
| Lưu phiếu offline | Gọi use case | Hiển thị trạng thái | Phát yêu cầu | **Chính: DB/file** |
| Đồng bộ chờ mạng | **Service và cơ chế nền** | Chỉ phản ánh trạng thái | Không sở hữu lâu dài | **Hàng đợi bền vững** |
| Khôi phục phiếu sau process death | Khởi tạo repository | Khôi phục route khi có thể | Tạo lại UI | **Nguồn sự thật** |
| Đăng xuất tất cả cửa sổ | **Quản lý phiên** | Cập nhật/đóng route phù hợp | Thông báo | Xóa/thu hồi dữ liệu theo chính sách |

Một kiến trúc có thể gộp lớp khi ứng dụng nhỏ, nhưng vẫn phải **đặt quyền sở hữu đúng mức thời gian sống**. Tách AppDelegate và SceneDelegate trên giấy mà mọi callback đều gọi một singleton chứa `UIViewController` vẫn có nguy cơ rò rỉ và phụ thuộc scene.

## 12. Kiểm thử vòng đời application và scene

### 12.1. Các kịch bản bắt buộc

| Kịch bản | Cần xác minh |
| --- | --- |
| Mở ứng dụng lần đầu (**cold launch**) | Dependency và giao diện khởi tạo chính xác; dữ liệu cũ trong DB được đọc khi có. |
| Ứng dụng đang active bị gián đoạn ngắn | Scene đi inactive/active, không mất draft hoặc tự đăng xuất. |
| Bấm Home/chuyển ứng dụng rồi quay lại | Tạm dừng UI đúng mức, đối chiếu dữ liệu/permission khi trở lại. |
| iOS chấm dứt tiến trình trong nền | Không cần callback vẫn có thể khôi phục dữ liệu đã lưu. |
| Mở hai cửa sổ trên iPad khi được hỗ trợ | Mỗi cửa sổ có route/filter riêng, repository dùng chung nhất quán. |
| Đóng một cửa sổ trong khi cửa sổ khác còn hoạt động | Không ngừng toàn bộ session, dịch vụ hoặc xóa dữ liệu chung. |
| Mở liên kết từ email khi app chưa chạy | Router xử lý đường cold start và kiểm tra quyền. |
| Mở liên kết khi một hoặc nhiều scene đang có | Không mở nhầm scene, không push cùng route hai lần. |
| Camera đang hoạt động rồi scene inactive | Camera được xử lý theo vòng đời; không phát tín hiệu thành công sai. |
| Mất mạng trong lúc lưu, sau đó app bị chấm dứt | Phiếu vẫn ở DB, trạng thái pending đúng, thử lại không nhân đôi. |
| Quyền camera/vị trí bị thu hồi trong Settings | Khi quay lại, app nhận biết trạng thái mới và có phản hồi an toàn. |
| Bản Release/TestFlight trên thiết bị thật | Không phụ thuộc debugger; signing, background policy và các SDK chạy đúng. |

**Lưu ý:** dùng cách “vuốt tắt ứng dụng” trong app switcher **không tương đương mọi tình huống hệ thống tự đình chỉ/thu hồi tiến trình**. Hành vi thực thi nền có thể khác khi người dùng chủ động force-quit; cần kiểm thử nhiều trường hợp thay vì lấy một thao tác đóng app làm mô hình duy nhất.

### 12.2. Ghi log an toàn để tìm lỗi

Khi chẩn đoán, có thể ghi tên callback, scene identifier ở mức cần thiết và mốc thời gian vào log **không chứa dữ liệu cá nhân**. Ví dụ trong `SceneDelegate`:

```swift
import UIKit
import os

private let lifecycleLog = Logger(
    subsystem: "com.example.inventory",
    category: "scene-lifecycle"
)

func sceneDidBecomeActive(_ scene: UIScene) {
    lifecycleLog.debug("Scene became active")
}

func sceneDidEnterBackground(_ scene: UIScene) {
    lifecycleLog.debug("Scene entered background")
}
```

Hai phương thức trên là **đoạn trích đặt bên trong lớp SceneDelegate**; không copy độc lập vào ngoài phạm vi class. Khi điều tra bug, kết hợp log với state thực tế trong repository và số scene đang hoạt động. Không dựa vào log riêng của debugger để kết luận một callback sẽ luôn xuất hiện ở bản Release.

### 12.3. Dùng công cụ nào?

- **Xcode Debugger và Console:** xem callback và thời điểm sự kiện khi có debugger.
- **Instruments:** quan sát thời gian CPU, cấp phát, bộ nhớ, năng lượng hoặc vấn đề thích hợp.
- **XCTest/XCUITest:** kiểm thử logic restore/offline và tương tác UI có thể tự động hóa.
- **Simulator:** kiểm tra nhiều kích thước, scene/điều hướng và nhiều trạng thái thuận tiện.
- **Thiết bị iPhone/iPad thật:** kiểm chứng camera, quyền, memory pressure, hành vi background, ngoại vi và nhiều cửa sổ nếu phần cứng/OS hỗ trợ.
- **Crash reports và dSYM:** phân tích lỗi sau phát hành bằng dữ liệu gắn đúng binary.

Để so sánh chính xác, ghi lại **thiết bị, bản iOS, kiểu build, phiên bản ứng dụng, cách chuyển nền/chấm dứt, trạng thái mạng, số scene, điều kiện đăng nhập và dữ liệu test**.

## 13. Những ngộ nhận cần loại bỏ

**“Một application luôn có đúng một UIWindow.”** Không đúng với mô hình đa scene. Một app có thể có nhiều phiên giao diện, mỗi phiên có window/điều hướng riêng.

**“sceneDidEnterBackground là nơi chắc chắn lưu được mọi dữ liệu.”** Sai. Giao dịch quan trọng phải được lưu khi phát sinh; tiến trình có thể dừng không theo callback kỳ vọng.

**“sceneDidDisconnect nghĩa là người dùng đã thoát ứng dụng.”** Sai. Chỉ scene đó mất kết nối, session có thể được giữ và các scene khác có thể tiếp tục.

**“@SceneStorage giống database offline.”** Sai. Nó giúp lưu state UI nhỏ theo scene, không bảo đảm lưu bền vững các giao dịch nghiệp vụ.

**“onDisappear là tín hiệu scene chuyển nền.”** Sai. Một view có thể biến mất do điều hướng ngay trong scene đang active.

**“AppDelegate cũ phải nhận mọi sự kiện nền kể cả khi dùng SceneDelegate.”** Không nên giả định vậy. Với scene lifecycle, quản lý foreground/background của từng UI scene nằm ở các callback scene thích hợp.

**“Có BGTaskScheduler thì sẽ chạy đúng 10 phút một lần.”** Sai. iOS điều phối tùy điều kiện hệ thống; chỉ yêu cầu và thiết kế phục hồi, không hứa thời điểm chính xác.

**“Cửa sổ A đang active thì cửa sổ B cũng active.”** Sai. Các scene có thể có trạng thái khác nhau; xử lý hoạt động UI theo scene thực tế.

**“Quay về từ nền nghĩa camera/location permission vẫn giữ nguyên.”** Sai. Người dùng có thể đổi quyền ở Settings; app phải kiểm tra lại khi dùng tài nguyên.

## 14. Bài tập thực hành

### Đề bài

Một nhóm làm ứng dụng quản lý đơn hàng trên iPad bằng SwiftUI, có một màn hình quét mã dùng SDK UIKit. Người dùng có thể mở nhiều cửa sổ. Cửa sổ A hiển thị danh sách đơn và bộ lọc, cửa sổ B đang chỉnh sửa đơn #42. Đơn được ghi offline; khi có mạng, hệ thống thử đồng bộ trong điều kiện iOS cho phép. Người dùng chuyển cửa sổ B sang inactive, đóng B, sau đó iOS có thể chấm dứt tiến trình khi app ở nền.

Hãy:

1. Vẽ hai trục vòng đời **application/process** và **scene**, gắn sự kiện mở/đóng B vào trục phù hợp.
2. Phân loại các giá trị **bộ lọc A**, **ID đơn đang mở ở B**, **phiếu #42 đã sửa**, **phiên camera**, **hàng đợi đồng bộ** vào owner phù hợp.
3. Viết pseudocode cho luồng lưu đơn: UI nhấn Lưu → ghi local thành công/thất bại → hiển thị trạng thái → chờ xác nhận máy chủ.
4. Nêu những việc được làm tại `sceneWillResignActive`, `sceneDidEnterBackground` và `sceneDidDisconnect`; chỉ rõ việc **không được dựa vào** những callback này.
5. Chọn cơ chế quan sát trong SwiftUI và điểm nhận sự kiện ở UIKit để xử lý một scene chuyển active/inactive.
6. Thiết kế ít nhất tám ca kiểm thử, gồm hai cửa sổ, mất mạng, camera, quyền bị thu hồi, cold launch, process termination, deep link và build Release.

### Gợi ý tự đối chiếu

- **Bộ lọc A/ID đang xem B** là state UI riêng của từng scene; có thể lưu ID nhỏ phục vụ restore khi thích hợp. **Dữ liệu đơn** cần nằm trong repository/database dùng chung.
- **Camera** được sở hữu bởi màn hình quét/adapter SDK và dừng theo điều kiện giao diện. **Bộ đồng bộ** là service với hàng đợi bền vững, không thuộc cửa sổ B.
- Khi nhấn Lưu, phải ghi local và chỉ báo **“Đã lưu trên thiết bị · Chờ đồng bộ”** sau khi được xác nhận. Chỉ báo **“Đã đồng bộ”** khi máy chủ xác nhận; thất bại thì giữ dữ liệu và cho thử lại an toàn.
- `sceneWillResignActive` phù hợp tạm dừng tương tác UI; `sceneDidEnterBackground` phù hợp dọn phần UI/snapshot state; `sceneDidDisconnect` phù hợp nhả tài nguyên scene. Không callback nào đảm bảo dữ liệu nghiệp vụ được lưu khi process death.
- UIKit quan sát bằng `UISceneDelegate`; SwiftUI quan sát `scenePhase` trong phạm vi scene/view thích hợp. Application-level tasks có owner riêng, không phát lệnh điều hướng vào một scene tùy ý.

## 15. Checklist triển khai vòng đời iOS

- [ ] Đã tách khái niệm **application/process**, **scene** và **view/controller**.
- [ ] UIKit app dùng AppDelegate và SceneDelegate đúng phạm vi; SwiftUI app hiểu `WindowGroup`/`scenePhase`.
- [ ] Không giả định một ứng dụng chỉ có một window, một scene hoặc một navigation stack.
- [ ] Mỗi scene có state UI và tài nguyên hiển thị thuộc phạm vi riêng; repository dùng chung có quy tắc đồng bộ.
- [ ] Dữ liệu nghiệp vụ quan trọng được lưu bền vững ngay khi giao dịch yêu cầu, không chờ callback background.
- [ ] `sceneDidDisconnect` không bị hiểu thành application termination; session có thể còn được phục hồi.
- [ ] Không dựa vào `applicationWillTerminate` để hoàn thành lưu dữ liệu hoặc đóng giao dịch.
- [ ] Tác vụ UI có cancellation phù hợp; tác vụ nghiệp vụ/nền có owner và trạng thái riêng.
- [ ] Camera/sensor/observer/closure được dừng hoặc nhả đúng vòng đời, tránh giữ scene đã biến mất.
- [ ] Deep link, notification và URL được xác minh quyền trước khi chọn scene/route.
- [ ] Trạng thái offline/pending và retry tồn tại qua process death; không nhân bản giao dịch khi gửi lại.
- [ ] Đã thử iPhone, iPad đa cửa sổ khi phù hợp, quyền bị từ chối, chuyển nền và build Release.
- [ ] Log, profiler và báo cáo kiểm thử mô tả rõ scene, thiết bị, phiên bản iOS, tác vụ và trạng thái mạng.

**Ghi nhớ:** **Application lifecycle** diễn đạt tiến trình và những trách nhiệm ở cấp ứng dụng; **scene lifecycle** diễn đạt một phiên giao diện có thể được tạo, trở nên active, vào nền và bị disconnect độc lập với các cửa sổ khác. Dữ liệu offline và công việc nền phải được sở hữu bởi các thành phần bền vững, còn giao diện và SDK hiển thị cần tuân theo vòng đời của scene/view tương ứng. Hiểu đúng hai trục này giúp ứng dụng iOS phục hồi đáng tin cậy khi người dùng đa nhiệm và khi hệ điều hành quản lý tài nguyên.
