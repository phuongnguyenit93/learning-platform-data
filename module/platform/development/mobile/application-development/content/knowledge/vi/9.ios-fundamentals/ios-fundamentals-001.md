# Vai trò application, scene, window và view hierarchy

> **Chương:** Nền tảng iOS  
> **Phạm vi:** Kiến trúc giao diện và vòng đời ứng dụng iOS với UIKit/SwiftUI; liên hệ đến SDK gốc, quản lý trạng thái, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và giải pháp đa nền tảng.

Một ứng dụng iOS không đơn thuần là một màn hình duy nhất. Hệ điều hành quản lý **tiến trình ứng dụng**, các **phiên giao diện (scene)**, **cửa sổ (window)** và **cây các thành phần hiển thị (view hierarchy)**. Bốn cấp này có vai trò và vòng đời khác nhau. Nếu nhầm chúng, người phát triển có thể hiển thị cảnh báo ở sai cửa sổ, làm mất bản nháp khi người dùng chuyển ứng dụng, hoặc đồng bộ dữ liệu trùng lặp khi nhiều cửa sổ cùng hoạt động.

Hãy hình dung ứng dụng giả định **FieldNotes** trên iPhone và iPad: nhân viên tạo biên bản kiểm tra thiết bị, chụp ảnh, lưu ngoại tuyến và gửi khi mạng trở lại. Trên một iPad hỗ trợ nhiều cửa sổ, người dùng có thể mở **hai cửa sổ cùng một ứng dụng**, mỗi cửa sổ đang xem một biên bản khác nhau. Dữ liệu nghiệp vụ cần nhất quán, nhưng thanh điều hướng, nội dung đang nhập và cảnh báo lại cần được quản lý theo **cửa sổ/scene đang tương tác**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả chính xác quan hệ giữa **application**, **scene**, **window**, **view controller** và **view hierarchy**.
2. Phân biệt vòng đời của tiến trình ứng dụng với vòng đời của từng scene và nêu ý nghĩa khi ứng dụng có nhiều cửa sổ.
3. Tạo và xác minh một cửa sổ UIKit qua **UIWindowScene**, **UIWindow** và **rootViewController**.
4. Giải thích cách **SwiftUI App**, **WindowGroup**, **View** và **scenePhase** ánh xạ về những khái niệm hệ thống.
5. Dự đoán cách UIKit chuyển sự kiện chạm qua **hit-testing** và **responder chain**, đồng thời phân biệt cây view với cây view controller.
6. Chọn phạm vi sở hữu trạng thái phù hợp cho màn hình, scene và dữ liệu ứng dụng cần lưu bền vững.
7. Thiết kế ca kiểm thử trên iPhone/iPad cho chuyển nền, khôi phục, đa cửa sổ, quyền camera, ngoại tuyến và tác vụ nền.

## 1. Bức tranh tổng thể

~~~mermaid
flowchart TD
    P["Tiến trình ứng dụng iOS"] --> A["Application: đối tượng ứng dụng và dịch vụ toàn cục"]
    A --> S1["Scene A: phiên giao diện biên bản R-101"]
    A --> S2["Scene B: phiên giao diện danh sách"]
    S1 --> W1["UIWindow của Scene A"]
    S2 --> W2["UIWindow của Scene B"]
    W1 --> VC1["Root view controller A"]
    W2 --> VC2["Root view controller B"]
    VC1 --> V1["Cây UIView / nội dung SwiftUI được host"]
    VC2 --> V2["Cây UIView / nội dung SwiftUI được host"]
    A --> D["Repository, cơ sở dữ liệu, dịch vụ nền"]
    S1 -.-> D
    S2 -.-> D
~~~

Sơ đồ minh họa **hai scene giao diện**, mỗi scene có một cửa sổ chính. Trong UIKit, một **UIWindowScene** có thể quản lý **nhiều UIWindow**, chẳng hạn cửa sổ hỗ trợ hoặc overlay tùy thiết kế. Không nên hiểu quan hệ là “mỗi scene luôn đúng một UIWindow”. Cũng không nên hiểu “mỗi UIWindow có một tiến trình riêng”: nhiều scene và window thường chia sẻ tiến trình ứng dụng.

| Tầng | Đối tượng/khái niệm tiêu biểu | Trách nhiệm chính | Không nên dùng để |
| --- | --- | --- | --- |
| **Application** | UIApplication, UIApplicationDelegate; SwiftUI App là điểm khai báo entry point | Khởi tạo, tích hợp dịch vụ ứng dụng, nhận sự kiện cấp ứng dụng, phối hợp tài nguyên dùng chung. | Giữ một biến trỏ đến “màn hình hiện tại duy nhất” trong app hỗ trợ nhiều scene. |
| **Scene** | UIScene, UIWindowScene, UISceneSession, UISceneDelegate; SwiftUI Scene/WindowGroup | Một phiên giao diện với vòng đời riêng, trạng thái foreground/background và ngữ cảnh mở nội dung. | Xem việc scene vào background là bằng chứng toàn bộ tiến trình app đã dừng. |
| **Window** | UIWindow | Chứa cây giao diện và tham gia trình bày/hit-testing sự kiện trên một scene. | Lưu trữ bền vững biên bản hoặc tự xử lý toàn bộ nghiệp vụ đồng bộ. |
| **View controller** | UIViewController, UINavigationController, UITabBarController, UIHostingController | Quản lý luồng màn hình, các view do controller sở hữu và điều hướng/presentation. | Giả định mỗi view đều có một controller riêng hoặc mọi controller đều cùng một cây cha-con. |
| **View hierarchy** | UIView và các subviews; nội dung SwiftUI | Bố cục, vẽ nội dung, tương tác, accessibility, phản hồi theo trạng thái. | Giữ dữ liệu quan trọng chỉ trong bộ nhớ của một view có thể bị hủy và tạo lại. |

**Ghi nhớ nhanh:** application là **phạm vi ứng dụng**; scene là **một phiên giao diện**; window là **bề mặt hiển thị**; view hierarchy là **cấu trúc các thành phần trên bề mặt đó**.

## 2. Application: điểm vào và tài nguyên cấp ứng dụng

### 2.1. UIApplication và UIApplicationDelegate trong UIKit

Trong một ứng dụng UIKit truyền thống, **UIApplication** đại diện cho đối tượng ứng dụng được hệ thống tạo và quản lý. Thông thường, mỗi tiến trình app có một UIApplication. Đối tượng này điều phối các sự kiện cấp ứng dụng và phối hợp với **UIApplicationDelegate** trong những tác vụ khởi tạo, đăng ký dịch vụ hoặc nhận callback theo API tương ứng.

**AppDelegate** là nơi hợp lý để thiết lập những thành phần cần tồn tại ở phạm vi app, chẳng hạn cấu hình dependency container, logging, đăng ký xử lý thông báo hoặc điều phối dịch vụ dùng chung. Nhưng **AppDelegate không phải lúc nào cũng là nơi tạo UIWindow**: với ứng dụng UIKit dùng scene lifecycle, việc tạo cửa sổ giao diện thường thuộc **SceneDelegate**.

Ví dụ tối thiểu cho app UIKit sử dụng scene:

~~~swift
import UIKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]?
    ) -> Bool {
        // Khởi tạo các dependency ở cấp ứng dụng nếu cần.
        // Chưa tạo UIWindow ở đây khi dự án dùng UIWindowScene.
        return true
    }
}
~~~

Đây là **một phần** của cấu hình chạy; để iOS kết nối scene với SceneDelegate cần thiết lập **scene configuration** trong cấu hình target/Info.plist (trình bày ở mục 6). Không nên ghép mẫu AppDelegate sử dụng scene này với một storyboard cấu hình mâu thuẫn hoặc cùng lúc tạo nhiều cửa sổ không có chủ đích.

### 2.2. Application không đồng nghĩa giao diện đang nhìn thấy

Một ứng dụng có thể:

- Có **một scene foreground** trên iPhone trong trường hợp sử dụng thông thường.
- Có **nhiều scene cùng tồn tại** trên thiết bị và kiểu ứng dụng hỗ trợ multi-window.
- Còn tiến trình/tác vụ được hệ thống cho phép trong một số thời điểm dù **không có scene nào đang hiển thị**.
- Bị hệ điều hành kết thúc để thu hồi tài nguyên, **không có cam kết** mọi callback kết thúc sẽ luôn được gọi.

Vì vậy, không được dùng một biến toàn cục kiểu **currentViewController** để tùy tiện trình bày thông báo ở “cửa sổ đầu tiên” mà app tìm thấy. Tác vụ xuất phát từ scene nào nên mang theo **ngữ cảnh scene hoặc view controller đó**. Dịch vụ dữ liệu dùng chung có thể tồn tại cấp ứng dụng, nhưng quyền kiểm soát UI phải nằm tại phạm vi giao diện phù hợp.

### 2.3. SwiftUI App và ứng dụng của hệ thống

Với **SwiftUI app lifecycle**, một kiểu tuân thủ **App** và được đánh dấu **@main** khai báo cấu trúc của ứng dụng. Đây là **điểm vào khai báo bằng SwiftUI**, không phải một lớp thay thế một-một cho UIApplication. UIKit và các đối tượng hệ thống như scene/window vẫn tham gia bên dưới tùy cách SwiftUI vận hành.

SwiftUI có thể tích hợp một **UIApplicationDelegate** khi thực sự cần callback cấp ứng dụng, thông qua **UIApplicationDelegateAdaptor**; không nên thêm AppDelegate chỉ vì quen mẫu UIKit. Những việc có API SwiftUI riêng thường nên sử dụng API SwiftUI phù hợp để tránh hai nguồn quản lý vòng đời mâu thuẫn.

## 3. Scene: một phiên trải nghiệm có vòng đời riêng

**UIScene** biểu diễn một phiên giao diện mà hệ thống có thể kết nối, kích hoạt, đưa vào nền, ngắt kết nối hoặc khôi phục. Với giao diện iOS thông thường, lớp con quan trọng là **UIWindowScene**, gắn với một hay nhiều UIWindow. **UISceneSession** là định danh/biểu diễn của phiên scene do hệ thống quản lý và có thể được dùng trong quy trình khôi phục hoặc định tuyến.

### 3.1. Vì sao iOS cần scene?

Trước khi có kiến trúc scene, lập trình viên thường xây ứng dụng xoay quanh một cửa sổ chính của AppDelegate. Mô hình đó không phù hợp khi một ứng dụng cần thể hiện **nhiều cửa sổ**, một màn hình ngoài hoặc một phiên riêng mà hệ thống có thể đóng/mở độc lập.

Ví dụ trên iPad:

- **Scene A** đang mở bản nháp **R-101** và có thanh tìm kiếm “Máy bơm”.
- **Scene B** đang mở danh sách tất cả biên bản với bộ lọc “Chưa đồng bộ”.
- Cả hai cùng đọc dữ liệu từ repository/database của ứng dụng.
- Đóng Scene A **không** có nghĩa Scene B phải đóng; bộ lọc của Scene B cũng không nên tự chuyển sang trạng thái của Scene A.

Khả năng nhiều cửa sổ phụ thuộc loại ứng dụng, thiết bị, phiên bản iOS/iPadOS và cấu hình hỗ trợ. Không phải mọi app luôn tạo được hai cửa sổ chỉ vì có SceneDelegate.

### 3.2. Các trạng thái và callback của scene UIKit

| Callback của UISceneDelegate | Thời điểm ý nghĩa | Việc nên cân nhắc |
| --- | --- | --- |
| **scene(_:willConnectTo:options:)** | Hệ thống kết nối một scene và cung cấp thông tin phiên/connection options. | Tạo hoặc khôi phục UI của scene, xác định nội dung ban đầu, tiếp nhận ngữ cảnh mở app phù hợp. |
| **sceneDidBecomeActive(_:)** | Scene đã vào trạng thái active, có thể nhận tương tác bình thường. | Làm mới dữ liệu giao diện cần thiết, tiếp tục hoạt động có thể tạm dừng. |
| **sceneWillResignActive(_:)** | Scene sắp rời active (ví dụ gián đoạn tạm thời). | Tạm dừng tương tác/thao tác nhạy thời gian nếu cần; không giả định app sắp bị kết thúc. |
| **sceneWillEnterForeground(_:)** | Scene chuẩn bị đi từ background lên foreground. | Kiểm tra dữ liệu có thay đổi và chuẩn bị làm mới khi phù hợp. |
| **sceneDidEnterBackground(_:)** | Scene đã vào background. | Kết thúc hoạt động UI cần dừng; đảm bảo trạng thái nghiệp vụ cần thiết đã có đường lưu bền vững. |
| **sceneDidDisconnect(_:)** | Hệ thống ngắt kết nối một scene. | Giải phóng tài nguyên liên quan scene; không dùng như callback bảo đảm khi app bị kill. |

Một chuỗi thường gặp có thể là:

~~~mermaid
stateDiagram-v2
    [*] --> Connected: willConnect
    Connected --> ForegroundInactive: willEnterForeground
    ForegroundInactive --> Active: didBecomeActive
    Active --> ForegroundInactive: willResignActive
    ForegroundInactive --> Background: didEnterBackground
    Background --> ForegroundInactive: willEnterForeground
    Connected --> Disconnected: didDisconnect
    Background --> Disconnected: didDisconnect
    Disconnected --> [*]
~~~

**Sơ đồ mang tính khái niệm**, không phải cam kết mọi scene đều đi qua từng callback theo đúng một trình tự hoàn chỉnh. Thời điểm được gọi còn phụ thuộc kiểu scene, hệ điều hành và việc ứng dụng có bị hệ thống kết thúc hay không. **Không chờ sceneDidEnterBackground hoặc sceneDidDisconnect mới lưu dữ liệu duy nhất có giá trị**: khi tiến trình bị kết thúc đột ngột, các callback đó có thể không có cơ hội chạy.

### 3.3. Vòng đời scene khác vòng đời application

| Tình huống | Scene | Application/process |
| --- | --- | --- |
| Người dùng mở một cửa sổ app trên iPad. | Một phiên UI được kết nối/hiển thị. | Tiến trình app có thể đã có sẵn hoặc mới khởi chạy. |
| Người dùng đưa Scene A về nền trong khi Scene B còn hiển thị. | Scene A không active; Scene B có thể tiếp tục active. | Không được tự kết luận toàn bộ app đang background. |
| Người dùng đóng một cửa sổ iPad. | Scene tương ứng có thể bị hủy/ngắt kết nối. | Các scene khác và repository dùng chung vẫn có thể tồn tại. |
| iOS thu hồi tiến trình vì tài nguyên. | Tất cả scene trong tiến trình đó ngừng hoạt động. | Không bảo đảm callback cuối cùng được gọi; phải khôi phục từ dữ liệu đã lưu. |

**Nguyên tắc:** dùng **scene lifecycle** cho giao diện thuộc scene đó; dùng cơ chế cấp ứng dụng và hệ điều hành phù hợp cho dữ liệu/tác vụ cần vượt qua ranh giới scene. “Scene xuống nền” không phải tín hiệu để xóa cache nghiệp vụ dùng chung khi những scene khác còn cần dữ liệu.

## 4. Window: bề mặt hiển thị và đích của sự kiện

Trong UIKit, **UIWindow** là lớp con của **UIView** đại diện cho một cửa sổ chứa cây giao diện. Với kiến trúc scene, UIWindow được tạo và gắn với một **UIWindowScene**. Một UIWindow thường có **rootViewController**, sau đó controller và các view của nó tạo nên nội dung hiển thị.

### 4.1. Root view controller và cây giao diện

~~~mermaid
flowchart TD
    S["UIWindowScene"] --> W["UIWindow"]
    W --> R["rootViewController: UINavigationController"]
    R --> C["ReportListViewController"]
    C --> V["view: UIView gốc"]
    V --> H["HeaderView"]
    V --> L["UITableView"]
    L --> Cell["Các cell hiển thị"]
    C -.-> P["Present ReportEditorViewController"]
~~~

Phần gạch đứt ở sơ đồ minh họa **quan hệ trình bày controller**, không có nghĩa presented view controller luôn là subview trực tiếp của view thuộc presenter. **View-controller hierarchy** (container child controllers, navigation stack, presentation) và **UIView hierarchy** (superview/subviews) là **hai cấu trúc có liên hệ nhưng không đồng nhất**.

### 4.2. Key window không phải biến toàn cục của mọi scene

Một scene có thể chứa nhiều UIWindow với vai trò khác nhau. **Key window** thường là cửa sổ nhận sự kiện bàn phím và các sự kiện không gắn với một view cụ thể trong ngữ cảnh tương ứng. Không nên tìm “window chính” bằng một API toàn cục rồi lấy **phần tử đầu tiên** của danh sách tất cả scene.

Ví dụ cần tìm window từ **một UIView cụ thể**:

~~~swift
func presentHelp(from viewController: UIViewController) {
    guard let windowScene = viewController.view.window?.windowScene else {
        // View có thể chưa được gắn vào window; xử lý sau khi hiển thị.
        return
    }

    // Xác định ngữ cảnh scene của màn hình hiện tại.
    // Thông thường, dùng trực tiếp viewController để present UI.
    print("Scene: \(windowScene.session.persistentIdentifier)")
}
~~~

**Không cần truy tìm cửa sổ** nếu bạn đã có đúng view controller đang hiện và chỉ muốn trình bày một màn hình phụ: thường nên gọi phương thức trình bày từ controller hoặc theo API điều hướng của SwiftUI. Quan hệ **view → window → windowScene** hữu ích khi cần biết UI này thuộc scene nào.

### 4.3. Khi nào có nhiều UIWindow trong một scene?

Trong một số kiến trúc UIKit, developer có thể tạo thêm UIWindow cho giao diện hỗ trợ, màn hình đặc biệt hoặc lớp phủ. Tuy nhiên, quản lý nhiều window làm tăng độ phức tạp về **thứ tự hiển thị**, **focus**, **vùng tương tác**, **accessibility** và thời điểm hủy. Không nên tạo UIWindow phụ chỉ để hiện một alert thông thường; **UIAlertController**, navigation/presentation hoặc SwiftUI sheet thường phù hợp hơn.

Nếu tự tạo cửa sổ phụ, cần giữ tham chiếu trong phạm vi chủ sở hữu phù hợp và giải phóng khi scene không cần nữa. Cửa sổ cũng phải thuộc đúng UIWindowScene, không tự động xuất hiện ở mọi cửa sổ của app.

## 5. View hierarchy: bố cục, hiển thị và tương tác

Trong UIKit, **UIView** là thành phần cơ bản của giao diện. View có thể chứa các **subviews**, được đặt trong **superview** và tham gia bố cục, vẽ, phản hồi chạm hoặc hiển thị nội dung trợ năng. Cây các view bắt đầu từ nội dung gắn với UIWindow và được hệ thống xử lý theo các quy tắc cụ thể.

### 5.1. Superview và subviews

~~~swift
let container = UIView()
let title = UILabel()
let action = UIButton(type: .system)

container.addSubview(title)
container.addSubview(action)

print(title.superview === container)     // true
print(container.subviews.count)          // 2
~~~

**addSubview** thêm view vào cây hiển thị; việc tạo một đối tượng UILabel trong bộ nhớ không tự làm nó xuất hiện trên màn hình. View thường cần **frame phù hợp** hoặc **Auto Layout constraints** để xác định kích thước và vị trí. Với một màn hình thực, người phát triển còn phải xét **safe area**, kích thước chữ, xoay máy, bàn phím, Dynamic Type và các trạng thái không có dữ liệu.

Ví dụ một phần cây view của màn hình biên bản:

~~~text
UIWindow
└── UIView gốc của ReportViewController
    ├── HeaderView
    │   ├── UILabel: "Biên bản R-101"
    │   └── UILabel: "Đã lưu trên thiết bị"
    ├── UIScrollView
    │   └── Nội dung biểu mẫu
    │       ├── UITextField: Mã thiết bị
    │       ├── UITextView: Mô tả
    │       └── UIButton: Thêm ảnh
    └── UIButton: Lưu biên bản
~~~

Trong ứng dụng thật, hệ thống hoặc các framework có thể thêm những view nội bộ khác. Cây trên là **mô hình logic để học và debug**, không phải cam kết mỗi UIKit control chỉ tạo đúng một lớp view khi chạy.

### 5.2. Cây view khác cây view controller

**UIViewController** quản lý một phần giao diện và vòng đời liên quan đến phần đó. Một view controller có thể sở hữu nhiều UIView, còn các **container controller** như UINavigationController, UITabBarController hoặc UISplitViewController quản lý những controller con.

| Khái niệm | Ví dụ | Không nên suy ra |
| --- | --- | --- |
| **Controller containment** | Navigation controller chứa ReportListViewController. | Mỗi child controller bắt buộc chỉ có một UIView con trong toàn bộ cây. |
| **Presentation** | ReportListViewController trình bày màn hình thêm biên bản bằng modal. | Presented controller luôn là child controller theo containment. |
| **Superview/subview** | FormView chứa TextField và nút Lưu. | Mọi subview phải có controller riêng. |
| **Window root** | UIWindow.rootViewController là navigation controller. | Root luôn là màn hình người dùng đang nhìn thấy ở đỉnh navigation stack. |

Vòng đời **viewDidLoad**, **viewWillAppear**, **viewDidAppear** hoặc **viewWillDisappear** của UIViewController nói về việc tạo/hiển thị một phần UI. Chúng **không tương đương** với ứng dụng chuyển foreground/background. Ví dụ một controller có thể biến mất vì bị push sang màn hình khác trong khi scene và application vẫn active.

### 5.3. Hit-testing: view nào nhận thao tác chạm?

Khi có sự kiện chạm, UIKit xác định **view phù hợp trong cây** bằng cơ chế **hit-testing** và quy tắc xử lý tương tác. Ở mức khái niệm, hệ thống xét cửa sổ liên quan, vị trí chạm, vùng chứa, khả năng tương tác và thứ tự các view.

~~~mermaid
flowchart LR
    E["Ngón tay chạm màn hình"] --> W["Window của scene đang tương tác"]
    W --> H["Hit-testing trong UIView hierarchy"]
    H --> T["View/Control đích"]
    T --> R["Xử lý touch/control action hoặc gesture"]
    R --> N["Phản hồi UI / gọi nghiệp vụ"]
~~~

Các thuộc tính ảnh hưởng đến hành vi gồm **isUserInteractionEnabled**, **isHidden**, **alpha**, bố cục và cách một view định nghĩa vùng trúng tương tác. Một overlay vô tình phủ lên nút có thể khiến nút không nhận chạm dù vẫn nhìn thấy. Một view nằm ngoài giới hạn của superview cũng có thể gặp tình huống hiển thị/cảm ứng không như mong đợi, tùy clipping và hit-testing của các view liên quan.

Ví dụ debug khi nút “Lưu biên bản” không phản hồi:

1. Kiểm tra nút có thực sự xuất hiện trong cây view của **window đúng scene** không.
2. Kiểm tra **frame, constraints, safe area**, nút có kích thước đủ chạm không.
3. Kiểm tra nút hoặc tổ tiên có bị **hidden**, tắt tương tác hay bị view khác che không.
4. Kiểm tra **target-action**, gesture recognizer và trạng thái enabled.
5. Dùng **View Debugger** trong Xcode để quan sát thứ tự các thành phần, constraints và vùng hiển thị.

### 5.4. Responder chain: đường chuyển tiếp xử lý sự kiện

**UIResponder** là lớp cơ sở cho các đối tượng có thể tham gia xử lý sự kiện như UIView, UIViewController và UIApplication. Nếu đối tượng nhận sự kiện không xử lý theo cơ chế được hỗ trợ, event/action có thể được chuyển tiếp trong **responder chain** tới những đối tượng thích hợp.

~~~text
Một view có thể là first responder
        |
        v
UIView (và các responder liên quan)
        |
        v
UIViewController / các container responder (tùy ngữ cảnh)
        |
        v
UIWindow
        |
        v
UIApplication / đối tượng tham gia chuỗi tương ứng
~~~

Đây là **sơ đồ khái niệm**: chuỗi thực tế được xác định bởi **nextResponder** và cấu trúc UI; không có nghĩa mọi thao tác chạm luôn đi qua mọi phần tử của sơ đồ. **Hit-testing** xác định đích ban đầu cho nhiều tương tác chạm, còn **responder chain** liên quan việc xử lý/chuyển tiếp sự kiện và hành động theo cơ chế UIKit. Hai khái niệm không đồng nghĩa.

**First responder** thường liên quan thành phần đang nhận bàn phím hoặc những loại sự kiện nhất định, ví dụ UITextField đang được nhập liệu. Một UITextField nhận focus không làm nó trở thành window mới, scene mới hay application mới.

### 5.5. Bố cục, safe area và accessibility

Cây view phải thích ứng với:

- **Safe area:** vùng nội dung phù hợp khi có tai thỏ, thanh hệ thống, home indicator hoặc các thành phần điều hướng.
- **Auto Layout và size classes:** màn hình có thể thay đổi kích thước trên iPad, khi xoay hoặc khi chạy song song nhiều window.
- **Bàn phím:** vùng nhập liệu và nút xác nhận không được che mất; dùng các cơ chế bố cục theo bàn phím mà nền tảng cung cấp.
- **Dynamic Type:** chữ phóng lớn có thể làm một số view cao lên, nút bị đẩy ra ngoài hoặc thứ tự đọc thay đổi.
- **Accessibility:** nhãn và vai trò của control, thứ tự điều hướng VoiceOver, trạng thái lỗi không chỉ biểu diễn bằng màu.

Đừng thiết kế UI bằng một tọa độ cố định giả định “mọi iPhone đều cùng kích thước”. Từ iPad đa cửa sổ đến chế độ chữ lớn, một scene có thể phải bố trí lại view hierarchy mà không tạo application mới.

## 6. Ví dụ UIKit hoàn chỉnh về việc tạo window

Đoạn mẫu sau minh họa mô hình **UIKit dùng scene lifecycle**, giả định dự án có cấu hình tối thiểu **iOS 13 trở lên** và không dùng storyboard cho màn hình chính. Có ba thành phần: **AppDelegate**, **SceneDelegate** và **ReportViewController**. Đây là mã học tập có thể được đặt vào các file Swift của một **app target UIKit được cấu hình phù hợp**, chưa chứa toàn bộ logic lưu ảnh và đồng bộ.

### 6.1. AppDelegate: khởi tạo cấp ứng dụng

~~~swift
import UIKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]?
    ) -> Bool {
        // Ví dụ: khởi tạo logging và dịch vụ dữ liệu dùng chung.
        return true
    }
}
~~~

### 6.2. SceneDelegate: tạo UIWindow thuộc đúng UIWindowScene

~~~swift
import UIKit

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        guard let windowScene = scene as? UIWindowScene else { return }

        let reportController = ReportViewController()
        let navigation = UINavigationController(
            rootViewController: reportController
        )

        let window = UIWindow(windowScene: windowScene)
        window.rootViewController = navigation
        window.makeKeyAndVisible()
        self.window = window
    }

    func sceneDidBecomeActive(_ scene: UIScene) {
        // Làm mới dữ liệu UI của scene này khi thích hợp.
    }

    func sceneDidEnterBackground(_ scene: UIScene) {
        // Không dựa vào callback này làm cơ hội lưu duy nhất.
        // Dữ liệu nghiệp vụ cần được cam kết trước đó.
    }

    func sceneDidDisconnect(_ scene: UIScene) {
        // Giải phóng tài nguyên dành riêng cho scene nếu cần.
    }
}
~~~

**Điểm quan trọng:**

- **UIWindow(windowScene:)** tạo cửa sổ trong **scene đã được hệ thống cung cấp**, không tự chọn scene đầu tiên từ danh sách toàn app.
- **rootViewController** cung cấp điểm bắt đầu của cây UIKit; ở đây là navigation controller có màn hình ReportViewController.
- **makeKeyAndVisible()** hiển thị window và đưa nó vào trạng thái key trong ngữ cảnh thích hợp.
- Thuộc tính **window** của SceneDelegate giữ tham chiếu đến cửa sổ do scene quản lý.
- Mỗi lần hệ thống kết nối một scene khác, nó có thể tạo SceneDelegate/window khác. Không lưu tất cả window vào một biến toàn cục để scene sau ghi đè scene trước.

### 6.3. ReportViewController: tạo view hierarchy

~~~swift
import UIKit

final class ReportViewController: UIViewController {
    private let statusLabel = UILabel()
    private let refreshButton = UIButton(type: .system)

    override func viewDidLoad() {
        super.viewDidLoad()

        title = "Biên bản"
        view.backgroundColor = .systemBackground

        statusLabel.text = "Có 2 biên bản chờ đồng bộ"
        statusLabel.numberOfLines = 0
        statusLabel.translatesAutoresizingMaskIntoConstraints = false

        refreshButton.setTitle("Làm mới", for: .normal)
        refreshButton.translatesAutoresizingMaskIntoConstraints = false
        refreshButton.addTarget(
            self,
            action: #selector(refreshTapped),
            for: .touchUpInside
        )

        view.addSubview(statusLabel)
        view.addSubview(refreshButton)

        let safeArea = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            statusLabel.topAnchor.constraint(
                equalTo: safeArea.topAnchor,
                constant: 24
            ),
            statusLabel.leadingAnchor.constraint(
                equalTo: safeArea.leadingAnchor,
                constant: 20
            ),
            statusLabel.trailingAnchor.constraint(
                lessThanOrEqualTo: safeArea.trailingAnchor,
                constant: -20
            ),
            refreshButton.topAnchor.constraint(
                equalTo: statusLabel.bottomAnchor,
                constant: 24
            ),
            refreshButton.leadingAnchor.constraint(
                equalTo: safeArea.leadingAnchor,
                constant: 20
            )
        ])
    }

    @objc private func refreshTapped() {
        // Minh họa UI: ứng dụng thật phải đọc dữ liệu từ repository.
        statusLabel.text = "Đã yêu cầu làm mới danh sách"
    }
}
~~~

**Luồng sở hữu:**

~~~text
AppDelegate (cấp ứng dụng)
   |
   +-- SceneDelegate cho phiên giao diện A
       |
       +-- UIWindow (gắn với UIWindowScene A)
           |
           +-- UINavigationController (rootViewController)
               |
               +-- ReportViewController
                   |
                   +-- UIView gốc
                       +-- UILabel
                       +-- UIButton
~~~

Mã trên chỉ xác minh **cây hiển thị và tương tác nút**. Chuỗi **“Có 2 biên bản chờ đồng bộ”** là dữ liệu mẫu, không chứng minh ứng dụng đã có database hoặc bộ đồng bộ thực tế.

### 6.4. Kết nối scene configuration trong Info.plist

Tùy template, Xcode có thể quản lý scene configuration qua **target Info/build settings** hoặc tệp **Info.plist**. Nếu dùng tệp plist tường minh, một cấu trúc minh họa cho ứng dụng UIKit có SceneDelegate là:

~~~xml
<key>UIApplicationSceneManifest</key>
<dict>
    <key>UIApplicationSupportsMultipleScenes</key>
    <false/>
    <key>UISceneConfigurations</key>
    <dict>
        <key>UIWindowSceneSessionRoleApplication</key>
        <array>
            <dict>
                <key>UISceneConfigurationName</key>
                <string>Default Configuration</string>
                <key>UISceneDelegateClassName</key>
                <string>$(PRODUCT_MODULE_NAME).SceneDelegate</string>
            </dict>
        </array>
    </dict>
</dict>
~~~

Đây chỉ là đoạn **bên trong phần dict của Info.plist**, không phải một XML plist hoàn chỉnh. Thiết lập **UIApplicationSupportsMultipleScenes = false** trong ví dụ chọn trải nghiệm một phiên giao diện cho bài nhập môn; khi cần đa cửa sổ, phải cấu hình hỗ trợ nhiều scene phù hợp và triển khai **khôi phục/định tuyến riêng mỗi scene**. Thay thành true **không** tự tạo UI đa cửa sổ hoàn chỉnh.

Khi khởi tạo UIWindow bằng mã, cần kiểm tra dự án **không đồng thời chỉ định Main Storyboard cho scene đó** gây xung đột với cách tạo root bằng mã. Một số template đã sinh scene configuration; không thêm bản sao cấu hình không cần thiết. Giá trị class name phải đúng module và tên lớp của dự án thực tế.

### 6.5. Kịch bản kiểm thử bản UIKit

1. Build app trên iPhone/simulator có iOS tương thích; xác minh màn hình **Biên bản** xuất hiện.
2. Mở View Debugger và xem cấu trúc **UIWindow → navigation controller → ReportViewController → UILabel/UIButton**.
3. Đặt breakpoint tại **scene(_:willConnectTo:options:)** và **refreshTapped()** để phân biệt sự kiện tạo scene với sự kiện nút.
4. Chuyển ứng dụng ra nền rồi quay lại; ghi thứ tự callback **sceneWillResignActive**, **sceneDidEnterBackground**, **sceneWillEnterForeground**, **sceneDidBecomeActive** thực sự xuất hiện trên thiết bị thử.
5. Nếu ứng dụng hỗ trợ nhiều window, mở hai cửa sổ trên iPad được hỗ trợ và ghi **session identifier** của từng scene; xác minh mỗi scene có cửa sổ riêng.

Không dùng việc một callback **không xuất hiện trong một lần thử** để suy ra lỗi của iOS. Hệ thống có thể chọn các đường vòng đời khác nhau tùy thời điểm, loại scene và điều kiện của thiết bị; cần mô tả rõ cách tái hiện.

## 7. SwiftUI: App, Scene, WindowGroup và View

SwiftUI cung cấp mô hình **khai báo**: lập trình viên mô tả giao diện ứng với trạng thái, còn framework phối hợp việc tạo, cập nhật và quản lý các thành phần hiển thị. Vì vậy, cấu trúc SwiftUI trông ngắn hơn UIKit nhưng **không làm biến mất các khái niệm application, scene và window của iOS**.

### 7.1. Mô hình SwiftUI ở cấp mã nguồn

~~~mermaid
flowchart TD
    A["@main FieldNotesApp: App"] --> S["WindowGroup: SwiftUI Scene"]
    S --> W1["Cửa sổ/phiên giao diện A"]
    S --> W2["Cửa sổ/phiên giao diện B khi hệ thống hỗ trợ"]
    W1 --> V1["ReportRootView A"]
    W2 --> V2["ReportRootView B"]
    V1 --> C1["Các SwiftUI views con và modifiers"]
    V2 --> C2["Các SwiftUI views con và modifiers"]
    A --> R["Nguồn dữ liệu nghiệp vụ dùng chung"]
    V1 -.-> R
    V2 -.-> R
~~~

Các kiểu chính:

| Khái niệm SwiftUI | Vai trò | Liên hệ UIKit/iOS |
| --- | --- | --- |
| **App** | Khai báo điểm vào và các scene của ứng dụng. | Gắn với cấu trúc vòng đời cấp ứng dụng; UIKit vẫn tồn tại ở tầng hệ thống. |
| **Scene** | Mô tả một nhóm nội dung giao diện được hệ thống quản lý. | Có quan hệ với cơ chế scene của nền tảng; không phải chính là một UIView. |
| **WindowGroup** | Khai báo nội dung có thể được hệ thống thể hiện thành một hay nhiều phiên cửa sổ khi nền tảng hỗ trợ. | Không nên coi là “chỉ một UIWindow cho toàn app”. |
| **View** | Giá trị khai báo nội dung, bố cục và trạng thái UI. | Không bảo đảm một SwiftUI View tương ứng đúng một UIView trong runtime. |
| **scenePhase** | Giá trị môi trường thể hiện trạng thái scene như active/inactive/background ở phạm vi đọc. | Có liên hệ với lifecycle của scene, nhưng không phải sự thay thế mọi callback UIApplication/UISceneDelegate. |

SwiftUI còn hỗ trợ nhiều loại scene, window và tích hợp khác tùy nền tảng/phiên bản. Bài này tập trung vào **WindowGroup cho ứng dụng di động phổ biến**, không giả định mọi API SwiftUI mới đều có mặt trên phiên bản iOS tối thiểu của một dự án bất kỳ.

### 7.2. Ví dụ SwiftUI có hai phạm vi state

Ví dụ dưới dùng **SwiftUI app lifecycle** và cú pháp theo môi trường **iOS 17 trở lên** cho overload **onChange** có hai tham số:

~~~swift
import SwiftUI

@main
struct FieldNotesApp: App {
    var body: some Scene {
        WindowGroup {
            ReportRootView()
        }
    }
}

struct ReportRootView: View {
    @Environment(\.scenePhase) private var scenePhase
    @SceneStorage("selectedFilter") private var selectedFilter = "all"

    var body: some View {
        NavigationStack {
            VStack(spacing: 16) {
                Picker("Bộ lọc", selection: $selectedFilter) {
                    Text("Tất cả").tag("all")
                    Text("Chờ đồng bộ").tag("pending")
                }
                .pickerStyle(.segmented)

                Text(
                    selectedFilter == "pending"
                        ? "Đang xem các biên bản chờ gửi"
                        : "Đang xem mọi biên bản"
                )
            }
            .padding()
            .navigationTitle("Biên bản")
        }
        .onChange(of: scenePhase) { _, newPhase in
            if newPhase == .active {
                // Kích hoạt việc làm mới dữ liệu của scene này nếu cần.
                // Không thực hiện ghi dữ liệu quan trọng chỉ tại đây.
            }
        }
    }
}
~~~

**Cách đọc ví dụ:**

- **FieldNotesApp** khai báo một **WindowGroup**. Trong một môi trường hỗ trợ đa cửa sổ, hệ thống có thể tạo nhiều phiên giao diện từ nhóm này.
- **ReportRootView** là nội dung ở đầu mỗi phiên. Biến **selectedFilter** được khai báo với **@SceneStorage**, phù hợp cho trạng thái UI đơn giản theo scene, như bộ lọc đang chọn.
- **scenePhase** cho phép màn hình nhận biết những thay đổi vòng đời phù hợp để làm mới dữ liệu đang nhìn thấy.
- Đoạn mã **chưa có database hay đồng bộ thật**; các thông báo chỉ minh họa giao diện. Nếu sản phẩm hỗ trợ iOS thấp hơn, cần chọn API và cú pháp phù hợp phiên bản tối thiểu thay vì sao chép nguyên mẫu.

**@SceneStorage** không phải kho lưu dữ liệu nghiệp vụ bền vững. Hệ thống có thể khôi phục những giá trị UI thích hợp qua vòng đời scene theo điều kiện hỗ trợ, nhưng không bảo đảm dữ liệu nhạy cảm hoặc bản nháp quan trọng luôn tồn tại sau mọi tình huống kết thúc tiến trình. Biên bản, ảnh đã chụp và hàng đợi gửi phải có tầng lưu dữ liệu riêng.

### 7.3. SwiftUI View không đồng nhất với UIView

SwiftUI **View** thường là kiểu giá trị mô tả giao diện, có thể được tính toán lại khi state thay đổi. Framework tạo và cập nhật các đối tượng hiển thị thực tế ở tầng dưới theo chiến lược riêng. Vì thế:

- Không dựa vào **định danh của một struct View** như định danh bền vững của cửa sổ hoặc dữ liệu nghiệp vụ.
- Không kết luận mỗi lần **body** được tính lại đều tạo một UIWindow hoặc một UIWindowScene mới.
- Không dùng **onAppear** của một View như callback “ứng dụng khởi chạy”, vì nó có thể được gọi khi View xuất hiện lại trong cùng scene.
- Không dùng **onDisappear** như tín hiệu chắc chắn app sẽ bị kết thúc; View có thể biến mất do điều hướng, thay đổi bố cục hoặc vòng đời UI, và callback cũng không được bảo đảm khi tiến trình bị kill đột ngột.

Nếu cần kết hợp UIKit, **UIHostingController** có thể chứa nội dung SwiftUI trong một cây controller UIKit. Ngược lại, **UIViewRepresentable** hoặc **UIViewControllerRepresentable** có thể giúp tích hợp thành phần UIKit vào SwiftUI. Không tự suy ra ngữ cảnh window từ một SwiftUI View struct nếu chưa được gắn vào scene thực tế.

### 7.4. Chọn @State, @SceneStorage và dữ liệu chung

| Loại trạng thái | Ví dụ | Nơi quản lý phù hợp |
| --- | --- | --- |
| **Tạm thời ở một view** | Một hộp thoại có đang mở, text đang nhập chưa có yêu cầu lưu. | State cục bộ của view, tùy rủi ro và vòng đời. |
| **Thuộc một phiên giao diện** | Bộ lọc danh sách, đường điều hướng hiện tại của cửa sổ A. | State theo scene, ví dụ SceneStorage khi kiểu dữ liệu và chính sách phục hồi phù hợp. |
| **Dữ liệu nghiệp vụ dùng chung** | Biên bản R-101, ảnh đã lưu, trạng thái đồng bộ. | Repository/database/tệp cục bộ làm nguồn sự thật; mỗi scene quan sát dữ liệu. |
| **Dịch vụ cấp ứng dụng** | Điều phối xác thực, kết nối tới repository hoặc theo dõi tình trạng mạng. | Dependency container hoặc service được tạo/tiêm theo phạm vi rõ ràng. |
| **Công việc cần tồn tại sau khi UI biến mất** | Gửi yêu cầu đang chờ khi có cơ hội chạy nền. | Hàng đợi bền vững và cơ chế lập lịch nền tảng phù hợp. |

Mỗi scene có thể sở hữu một **ViewModel riêng** để giữ trạng thái điều hướng nhưng dùng chung **repository**. Nếu repository phát sự kiện “R-101 đã đồng bộ”, cả Scene A và B cần phản ánh trạng thái mới mà không bắt buộc chia sẻ một navigation stack duy nhất.

## 8. Quản lý nhiều scene, điều hướng và khôi phục

### 8.1. Mỗi scene có ngữ cảnh người dùng riêng

Giả sử FieldNotes có hai cửa sổ trên iPad:

| Dữ liệu/trạng thái | Scene A | Scene B | Quy tắc chia sẻ |
| --- | --- | --- | --- |
| Màn hình đang mở | Chi tiết R-101 | Danh sách chờ gửi | **Riêng** mỗi scene. |
| Thanh tìm kiếm/bộ lọc | Lọc theo thiết bị A-17 | Lọc “Chờ đồng bộ” | **Riêng** mỗi scene. |
| Nội dung biên bản đã ghi cục bộ | R-101 từ repository | Cũng có thể truy cập R-101 | **Chung nguồn sự thật** và cập nhật nhất quán. |
| Trạng thái mạng | Có thể quan sát từ dịch vụ chung | Có thể quan sát từ dịch vụ chung | Chia sẻ **tình trạng thực**, nhưng thông điệp UI theo ngữ cảnh. |
| Hộp thoại xác nhận xóa | Thuộc màn hình A | Không tự hiện ở B | Trình bày ở **scene tạo hành động**. |
| Hàng đợi đồng bộ bền vững | Không do ViewModel A độc quyền | Không do ViewModel B độc quyền | Repository/worker quản lý, tránh hai phiên gửi trùng vô kiểm soát. |

**Cạm bẫy:** lưu một thuộc tính toàn cục **selectedReportId** rồi cập nhật nó từ mọi cửa sổ. Khi Scene B chọn một biên bản khác, Scene A cũng bị chuyển nội dung dù người dùng không yêu cầu. Cách đúng là tách **selectedReportId theo scene** và **report data theo repository**.

### 8.2. Mở app từ URL, thông báo hoặc hành động bên ngoài

Một liên kết mở biên bản có thể đến từ **universal link**, thông báo hoặc hành động bên ngoài. Khi app có nhiều scene, hệ thống có thể chuyển yêu cầu tới scene đang tồn tại hoặc một scene mới tùy ngữ cảnh, quyền và cấu hình:

1. Nhận dữ liệu khởi đầu/connection options hoặc callback tiếp nhận URL/user activity ở tầng đúng.
2. Xác định **biên bản cần mở** bằng một mã nghiệp vụ; kiểm tra quyền truy cập và trạng thái đăng nhập trước khi hiển thị.
3. Chọn hoặc yêu cầu một **scene phù hợp** theo các API được nền tảng hỗ trợ; không tự chọn tùy tiện phần tử đầu tiên của connectedScenes.
4. Đưa yêu cầu điều hướng vào **state của scene được chọn**, không làm thay đổi mọi cửa sổ cùng lúc.
5. Nếu dữ liệu chưa có sẵn hoặc đang ngoại tuyến, hiển thị trạng thái đang tải, bản lưu cục bộ hoặc lỗi phù hợp.

Không phải mọi URL đều được xử lý trong **willConnectTo**; scene đã tồn tại có các điểm tiếp nhận sự kiện khác, chẳng hạn **scene(_:openURLContexts:)** hoặc **scene(_:continue:)** khi dùng UIKit và các cách nhận URL/user activity của SwiftUI. Tránh xây hệ thống chỉ hoạt động khi khởi động lạnh.

### 8.3. Khôi phục trạng thái không phải khôi phục toàn bộ bộ nhớ

**Scene restoration** nhằm đưa người dùng trở lại một ngữ cảnh giao diện hợp lý khi hệ thống có điều kiện. Dữ liệu khôi phục nên là những thông tin gọn, an toàn và có thể xác minh lại, ví dụ:

~~~text
Scene A
  selectedReportId: R-101
  selectedTab: detail
  filter: pending

Scene B
  selectedReportId: none
  selectedTab: list
  filter: all
~~~

Khi khôi phục, mỗi scene đọc **reportId** từ trạng thái UI và truy vấn lại repository. Không nhúng bản sao toàn bộ ảnh, token đăng nhập hoặc object database đang sống trong dữ liệu phục hồi scene. Báo cáo có thể đã bị xóa, đổi quyền hoặc đồng bộ từ thiết bị khác; UI phải xử lý khi ID không còn hợp lệ.

### 8.4. Tránh dùng UIWindow toàn cục để trình bày giao diện

Một lệnh kiểu “lấy scene active đầu tiên rồi lấy rootViewController” có thể chạy trên iPhone một cửa sổ nhưng **không có ngữ nghĩa đáng tin** trong app đa cửa sổ. **UIApplication.shared.connectedScenes** là một tập hợp các scene kết nối, không phải một danh sách có thứ tự ưu tiên được bảo đảm.

Các cách an toàn hơn:

- Với **UIKit**, điều hướng hoặc trình bày từ **UIViewController đang xử lý sự kiện**, hoặc từ coordinator biết rõ scene của màn hình.
- Với **SwiftUI**, điều khiển presentation qua **state, NavigationStack, sheet, alert và environment** của đúng scene.
- Với yêu cầu gửi từ service không có ngữ cảnh UI, phát **sự kiện nghiệp vụ** để scene phù hợp quyết định có hiển thị gì không; không bắt service chọn tùy tiện một cửa sổ.

Nếu thật sự cần quản lý nhiều cửa sổ, xây **scene registry/coordinator** có chủ đích, xác định chủ sở hữu và lifecycle rõ. Không dùng các thuộc tính cửa sổ toàn cục cũ hoặc một singleton view controller như cách thay thế cho việc nhận diện scene.

## 9. Quyền truy cập, ngoại tuyến và tác vụ nền đi qua những tầng nào?

Khi thiết kế ứng dụng di động, câu hỏi không chỉ là **có quyền camera không** hoặc **có mạng không**; còn phải xác định **tầng nào được phép làm việc đó** và **kết quả cần lưu ở đâu**.

### 9.1. Ví dụ luồng thêm ảnh vào biên bản

~~~mermaid
flowchart TD
    A["Scene A: người dùng bấm Thêm ảnh"] --> B["View/Controller gửi sự kiện"]
    B --> C["Kiểm tra quyền và yêu cầu camera khi cần"]
    C --> D{"Kết quả"}
    D -->|Từ chối| E["UI ở Scene A: giải thích / phương án khác"]
    D -->|Được phép| F["Nhận ảnh tạm từ API"]
    F --> G["Lưu ảnh vào vùng dữ liệu phù hợp"]
    G --> H{"Lưu thành công?"}
    H -->|Không| I["UI ở Scene A: lỗi và thử lại"]
    H -->|Có| J["Repository lưu tham chiếu ảnh / biên bản"]
    J --> K["Dữ liệu chung thay đổi"]
    K --> L["Scene A/B quan sát snapshot mới"]
~~~

**Phân chia trách nhiệm:**

- **View/Controller của scene**: bắt đầu hành động từ đúng cửa sổ, thể hiện UI xin quyền hoặc thông báo phù hợp.
- **API camera và permission**: tuân thủ iOS, cách người dùng cấp/từ chối và cấu hình quyền trong app.
- **Repository/storage**: sao chép ảnh khỏi vùng tạm nếu cần, ghi dữ liệu bền vững, thông báo trạng thái mới cho các scene đang quan sát.
- **Window/view hierarchy**: hiển thị kết quả; không giữ ảnh duy nhất trong một biến của view sẽ mất khi UI bị hủy.

Mô hình này giúp một cửa sổ đang chụp ảnh không làm xuất hiện trình chọn ảnh ở cửa sổ khác. Tuy nhiên, sau khi ảnh đã lưu và biên bản thay đổi, cả hai cửa sổ có quyền xem R-101 đều có thể được thông báo để làm mới.

### 9.2. Ví dụ lưu ngoại tuyến và đồng bộ

~~~mermaid
flowchart LR
    UI["Scene A: Lưu biên bản"] --> UC["Use case kiểm tra dữ liệu"]
    UC --> DB["Giao dịch lưu local DB + hàng đợi"]
    DB -->|Đã commit| V["Các scene nhận trạng thái Chờ đồng bộ"]
    DB --> W["Scheduler / worker phù hợp iOS"]
    W --> API["Máy chủ, có định danh yêu cầu"]
    API -->|Xác nhận| DB2["DB: Đã đồng bộ"]
    API -->|Lỗi| R["Giữ chờ, retry có kiểm soát"]
    DB2 --> V
    R --> DB
~~~

Những trạng thái cần phân biệt:

| Trạng thái | Điều kiện để báo cho người dùng |
| --- | --- |
| **Đang lưu trên thiết bị** | Tầng dữ liệu đang ghi bản nháp/ảnh; chưa được coi là an toàn. |
| **Đã lưu trên thiết bị — Chờ đồng bộ** | Database/tệp đã cam kết dữ liệu cần phục hồi; máy chủ chưa xác nhận. |
| **Đang gửi** | Một yêu cầu đồng bộ đang được thực hiện theo cơ chế phù hợp. |
| **Đã đồng bộ** | Có bằng chứng máy chủ đã chấp nhận dữ liệu theo hợp đồng API. |
| **Gửi thất bại — Sẽ thử lại** | Dữ liệu cục bộ còn an toàn; chính sách retry và trạng thái lỗi được lưu thích hợp. |

Việc **Scene A vào nền** không nên làm xóa hàng đợi khi **Scene B còn active**. Việc **toàn app bị kết thúc** cũng không được làm mất bản ghi đã được thông báo là lưu thành công. Hàng đợi cần được lưu bền vững và hỗ trợ idempotency để tránh gửi trùng khi kết nối chập chờn.

### 9.3. Scene lifecycle không thay thế cơ chế chạy nền iOS

**sceneDidEnterBackground** hoặc **scenePhase == .background** là tín hiệu về trạng thái giao diện, **không phải bảo đảm** ứng dụng nhận thêm thời gian chạy vô hạn. Với công việc nền, cần xem:

- **BackgroundTasks** hoặc API nền tảng thích hợp với loại công việc, phiên bản iOS và điều kiện hệ thống.
- Quyền, entitlement, thông tin cấu hình hoặc các chế độ nền **thực sự cần** theo tài liệu Apple; không bật mọi background mode để “tăng cơ hội chạy”.
- Cơ chế phục hồi khi tác vụ bị hoãn, kết nối biến mất, tiến trình kết thúc hoặc request chưa được xác nhận.
- Những phiên giao diện nào cần nhận cập nhật khi người dùng mở lại ứng dụng; không ràng buộc worker vào một UIWindow hoặc UIViewController cụ thể.

Đặc biệt, **người dùng buộc đóng app (force quit)** và **hệ điều hành tự thu hồi tiến trình** có thể khiến cơ chế chạy nền hoạt động khác nhau. Không xây cam kết nghiệp vụ “đúng 02:00 luôn tự gửi dù người dùng đã đóng app” khi iOS không bảo đảm lịch thực thi đó. Hãy kiểm tra bằng ứng dụng thật và ghi rõ điều kiện thử.

### 9.4. Quyền và tài nguyên thuộc app hay scene?

Nhiều quyền truy cập như camera/vị trí được hệ điều hành quản lý ở mức **ứng dụng/khả năng**; tuy nhiên, **luồng yêu cầu, giải thích và trải nghiệm tương tác** xảy ra trong **scene hiện tại**. Một yêu cầu quyền được chấp thuận không có nghĩa mỗi window cần hiện cùng một prompt. Một scene mất hoạt động trong khi hộp thoại hệ thống hiện ra có thể đi qua **inactive/active** mà không làm ứng dụng mất dữ liệu.

Thiết kế quyền nên trả lời: yêu cầu phát sinh ở màn hình nào; khi người dùng từ chối thì trở về đâu; khi quyền bị thu hồi trong Settings và scene active lại thì UI có làm mới trạng thái hay không. Các chi tiết về API quyền phải được kiểm tra riêng trên iPhone thật.

## 10. Quan sát application, scene, window và view khi debug

Hiểu lý thuyết là bước đầu; để xác định lỗi thực tế, hãy **kiểm tra tầng đang sở hữu trạng thái hoặc sự kiện**. Xcode cho phép đặt breakpoint tại callback vòng đời, xem View Debugger, log và kiểm tra hierarchy trong lúc app chạy.

### 10.1. Phân biệt bốn loại lỗi

| Triệu chứng | Tầng nên kiểm tra trước | Dấu hiệu cần quan sát |
| --- | --- | --- |
| App không mở hoặc khởi tạo dịch vụ thất bại. | Application, AppDelegate/SwiftUI App, dependency initialization. | Launch logs, lỗi cấu hình app, crash stack và khởi tạo service. |
| Mở từ liên kết dẫn đến màn hình sai khi có hai cửa sổ. | Scene/session và routing. | Scene nhận URL/user activity, ID tài liệu, state riêng từng cửa sổ. |
| Alert xuất hiện ở cửa sổ iPad khác. | Window/UIViewController đang present, cách xác định scene. | View controller và windowScene của nguồn sự kiện. |
| Nút hiển thị nhưng không bấm được. | UIView hierarchy, hit-testing, gesture và constraints. | View Debugger, overlay, isUserInteractionEnabled, target-action. |
| SwiftUI body cập nhật nhưng bản nháp biến mất khi thoát app. | UI state và tầng lưu dữ liệu. | @State/SceneStorage so với transaction database/tệp đã commit. |
| Một scene xuống nền khiến cả hai cửa sổ ngừng làm việc. | Phạm vi lifecycle và chủ sở hữu service. | SceneDelegate/scenePhase của từng scene và code dừng service chung. |
| Không nhận kết quả đồng bộ sau khi app khởi chạy lại. | Repository, background scheduling và app restore. | Hàng đợi bền vững, trạng thái API, không phụ thuộc đối tượng view cũ. |

### 10.2. View Debugger và Accessibility Inspector

Khi chạy ứng dụng bằng Xcode, **Debug View Hierarchy** giúp quan sát cấu trúc và thuộc tính của giao diện UIKit được render. Với SwiftUI, công cụ có thể hiển thị các thành phần nền tảng khác với **cây View khai báo trong mã SwiftUI**; không suy ra ánh xạ một-một giữa hai cây.

Quy trình kiểm tra khi nút “Lưu” không nhận chạm:

1. Đặt app vào đúng màn hình và scene gặp lỗi.
2. Mở View Debugger, xác định cửa sổ và vùng chứa nút.
3. Xem view nào đang che khuất nút, constraints bị mâu thuẫn hay nội dung vượt safe area.
4. Kiểm tra khả năng tương tác và action/gesture được gắn đúng.
5. Thử lại với Dynamic Type lớn, xoay máy và cửa sổ iPad được thay đổi kích thước.
6. Dùng **Accessibility Inspector** hoặc **VoiceOver trên thiết bị** để kiểm tra nhãn, thứ tự focus, thông báo trạng thái và các vùng tương tác.

View Debugger giúp tìm lỗi bố cục, nhưng không chứng minh database hoặc tác vụ nền hoạt động đúng. Ngược lại, breakpoint ở repository giúp điều tra lưu dữ liệu nhưng không thay thế kiểm tra khả dụng và trợ năng.

### 10.3. In thông tin scene để chẩn đoán, không để chọn bừa

Trong ứng dụng UIKit, có thể liệt kê các scene đang được **kết nối** để phân biệt chúng khi debug:

~~~swift
import UIKit

@MainActor
func logConnectedWindowScenes() {
    let scenes = UIApplication.shared.connectedScenes
        .compactMap { $0 as? UIWindowScene }

    for scene in scenes {
        print(
            "Scene state: \(scene.activationState.rawValue), " +
            "window count: \(scene.windows.count)"
        )
    }
}
~~~

Đoạn trên chỉ hỗ trợ **chẩn đoán**. Nó không chọn scene để present UI, không bảo đảm thứ tự của **connectedScenes**, và không nên được dùng để lấy “scene thứ nhất” làm cảnh hiện hành. Các thao tác với UIKit cần thực hiện trong ngữ cảnh main actor/main thread phù hợp.

Nếu ứng dụng có xử lý tài liệu, có thể dùng **session.persistentIdentifier** để tương quan log theo scene trong môi trường kiểm thử, nhưng không nên coi identifier đó là khóa nghiệp vụ của biên bản và không công khai định danh không cần thiết. ID của **R-101** phải được quản lý bởi domain/repository, không phụ thuộc vào ID do hệ điều hành cấp cho scene.

### 10.4. Breakpoint theo vòng đời

Với UIKit, đặt breakpoint ở:

- **application(_:didFinishLaunchingWithOptions:)** để kiểm tra khởi tạo cấp ứng dụng.
- **scene(_:willConnectTo:options:)** để kiểm tra một phiên giao diện được tạo.
- **sceneDidBecomeActive**, **sceneWillResignActive**, **sceneDidEnterBackground** để hiểu chuyển trạng thái.
- **viewDidLoad**, **viewWillAppear**, **viewDidAppear** để thấy vòng đời một màn hình.
- Handler của **UIButton/gesture**, repository và xử lý kết quả API để theo dõi luồng thao tác.

Một màn hình có thể gọi **viewWillAppear** nhiều lần mà **application didFinishLaunching** chỉ gọi khi khởi chạy tiến trình. Ngược lại, một scene khác có thể được tạo mà application không khởi chạy lại. Đây là minh họa trực tiếp rằng các callback thuộc **những cấp vòng đời khác nhau**.

## 11. Ma trận kiểm thử trên iPhone và iPad

Không phải sản phẩm nào cũng cho phép người dùng mở nhiều cửa sổ. Khi chức năng đó không được hỗ trợ, vẫn nên thử ít nhất vòng đời một scene trên iPhone và lưu bền vững khi app bị tạm dừng/khởi chạy lại. Với ứng dụng có multi-window, cần có thiết bị và phiên bản iPadOS hỗ trợ tình huống tương ứng.

| Mã | Kịch bản | Cách thực hiện | Kết quả cần đạt |
| --- | --- | --- | --- |
| **T1 — Khởi chạy lạnh** | App chưa chạy. | Khởi chạy từ biểu tượng, ghi callback application/scene và màn hình ban đầu. | Tạo đúng scene/window, không tạo hai root UI ngoài ý muốn. |
| **T2 — Thao tác cơ bản** | Nút Lưu có thể chạm. | Bật View Debugger nếu lỗi, dùng breakpoint tại handler. | Sự kiện đến đúng view/controller, không bị overlay chặn. |
| **T3 — Chuyển nền rồi quay lại** | Một scene đang hiển thị biên bản. | Chuyển app khác, khóa màn hình, quay lại. | UI khôi phục hợp lý, không đánh mất dữ liệu đã commit. |
| **T4 — Hai cửa sổ iPad** | App được cấu hình hỗ trợ multi-window. | Mở R-101 ở A và danh sách ở B. | Điều hướng/bộ lọc riêng; cùng đọc được dữ liệu chung. |
| **T5 — Một scene vào nền** | A và B cùng tồn tại. | Ẩn/chuyển nền A trong khi B vẫn active nếu hệ thống cho phép. | Không hủy service dữ liệu dùng chung chỉ vì A không active. |
| **T6 — Đóng một cửa sổ** | Có A và B. | Đóng A theo UI hệ thống, tiếp tục dùng B. | B vẫn hoạt động; chỉ tài nguyên riêng của A được giải phóng đúng cách. |
| **T7 — Link mở biên bản** | App chưa mở hoặc đang có scene. | Mở link tới R-101 trong cả trường hợp khởi chạy lạnh và app đang chạy. | Đúng scene xử lý, không đổi nội dung các cửa sổ khác ngoài ý muốn. |
| **T8 — Quyền camera** | Tính năng chụp ảnh trong A. | Từ chối quyền, cấp quyền, thay đổi ở Settings rồi quay lại. | UI đúng scene giải thích/trình bày trạng thái; không crash, không xuất hiện prompt sai chỗ. |
| **T9 — Lưu ngoại tuyến** | R-101 có ảnh và mạng bị ngắt. | Lưu, đóng app, khởi chạy lại và tìm biên bản. | Dữ liệu đã commit vẫn tồn tại; trạng thái chờ được thể hiện đúng. |
| **T10 — Đồng bộ và phản hồi đa scene** | R-101 đang được xem tại A, B hiển thị hàng đợi. | Kết nối mạng, để hệ thống xử lý đồng bộ theo điều kiện. | Repository cập nhật đúng; các scene nhận dữ liệu mới, tránh gửi trùng. |
| **T11 — Kết thúc tiến trình** | Có bản ghi chưa đồng bộ. | Thử app bị hệ thống kết thúc khi có thể, rồi mở lại. | Không giả định callback cuối được gọi; khôi phục từ dữ liệu bền vững. |
| **T12 — Trợ năng/bố cục** | Màn hình nhỏ, chữ lớn, iPad đổi kích thước window. | Thử VoiceOver, Dynamic Type và thay đổi kích thước cửa sổ. | Không che nút, nhãn và focus có ý nghĩa, nội dung điều chỉnh phù hợp. |

**Ghi chú kiểm thử:** tắt Wi-Fi chưa chắc làm thiết bị offline nếu dữ liệu di động còn hoạt động. Force quit từ giao diện hệ thống cũng không giống hoàn toàn việc hệ điều hành thu hồi tiến trình. Cần ghi rõ **phương pháp tạo điều kiện thử**, phiên bản OS, thiết bị, build và tình trạng debugger khi báo lỗi.

### 11.1. Cần kiểm tra trên cả Simulator và thiết bị thật

Simulator hữu ích cho kiểm tra nhanh kích thước cửa sổ, điều hướng, cấu trúc scene và tự động hóa một số UI test. Tuy nhiên:

- Quyền camera, hình ảnh thật, hiệu năng, cảm biến và đặc thù phần cứng cần **iPhone/iPad thật** khi tính năng phụ thuộc chúng.
- Hành vi tác vụ nền, tài nguyên bộ nhớ, pin, mạng và chấm dứt tiến trình có thể khác môi trường phát triển; không rút kết luận chỉ từ Simulator.
- Chạy bằng **debugger attach** có thể làm thay đổi timing; nếu điều tra lỗi nền, thử cả bản phù hợp không attach debugger.
- Với app đa nền tảng, UIKit/iOS vẫn quản lý scene/window ở tầng native; kiểm thử trên thiết bị thật vẫn cần dù UI viết bằng Flutter hoặc React Native.

### 11.2. Kiểm thử tự động kiểm chứng điều gì?

**Unit test** phù hợp với logic chuyển trạng thái nghiệp vụ, ví dụ từ **SAVING** sang **QUEUED** chỉ khi transaction local đã thành công. **UI test** kiểm tra đường điều hướng, thao tác nút, trạng thái hiển thị và những tương tác có thể tự động hóa. **Integration test trên thiết bị thật** kiểm chứng quyền, ảnh, storage và đồng bộ thực tế.

Không dùng việc unit test ViewModel đều PASS để kết luận scene restoration hoặc quyền camera đã đúng. Tương tự, UI test nhìn thấy dòng chữ “Đã đồng bộ” chưa chứng minh máy chủ đã xác nhận nếu API bị mock.

## 12. Những nhầm lẫn thường gặp

| Nhận định sai | Thực tế và cách sửa |
| --- | --- |
| “Mỗi ứng dụng iOS chỉ có một cửa sổ.” | Một ứng dụng có thể có nhiều scene/window khi nền tảng và cấu hình hỗ trợ. |
| “AppDelegate luôn là nơi tạo UIWindow.” | Với UIKit scene lifecycle, SceneDelegate thường tạo UIWindow gắn với UIWindowScene. |
| “Một scene luôn bằng một UIWindow.” | UIWindowScene có thể quản lý nhiều UIWindow; một scene thường có một window chính nhưng không bắt buộc chỉ một. |
| “UIWindow chính là view controller.” | UIWindow chứa cây hiển thị; rootViewController quản lý nội dung; hai kiểu có vai trò khác nhau. |
| “View hierarchy và controller hierarchy là một.” | Quan hệ superview/subviews khác containment, navigation và modal presentation. |
| “Hit-testing là responder chain.” | Hit-testing xác định mục tiêu tương tác; responder chain liên quan việc chuyển tiếp xử lý sự kiện/action. |
| “SwiftUI View struct là UIView trong bộ nhớ.” | SwiftUI mô tả giao diện bằng kiểu View; framework quản lý cấu trúc render bên dưới, không ánh xạ một-một bắt buộc. |
| “onAppear tức là app mở; onDisappear tức app đóng.” | Hai callback liên quan đến View, có thể xảy ra do điều hướng hoặc cập nhật UI. |
| “Một scene background nghĩa là cả app background.” | Scene khác có thể vẫn active; quản lý tài nguyên theo phạm vi đúng. |
| “Lấy connectedScenes.first rồi present là đủ.” | Tập scene không bảo đảm thứ tự/scene đúng; dùng context của nguồn thao tác. |
| “SceneStorage là nơi lưu ảnh biên bản lâu dài.” | SceneStorage dành cho UI state phù hợp; dữ liệu nghiệp vụ cần lưu bền vững riêng. |
| “Có Background Mode thì worker chạy đúng giờ.” | iOS kiểm soát thời điểm chạy nền; cần API phù hợp, retry và không hứa thời gian tuyệt đối. |
| “Callback cuối luôn chạy trước khi tiến trình bị kill.” | Không có bảo đảm; phải lưu dữ liệu quan trọng trước khi báo thành công. |

## 13. Bài tập vận dụng: hai cửa sổ quản lý biên bản

Ứng dụng **FieldNotes** chạy trên iPhone và iPad, dùng SwiftUI hoặc UIKit (người học chọn một hướng để viết giải pháp). Các yêu cầu nghiệp vụ giả định:

- Biên bản **R-101** ban đầu ở trạng thái **DRAFT**, có một ảnh **a.jpg** đã lưu cục bộ.
- Trên iPad hỗ trợ nhiều cửa sổ, **Scene A** đang mở chi tiết R-101; **Scene B** đang mở danh sách với bộ lọc **Chờ đồng bộ**.
- Người dùng tại Scene A chụp thêm **b.jpg**, bấm **Lưu trên thiết bị**. Ứng dụng chỉ được báo lưu thành công khi dữ liệu và ảnh đã được lưu bền vững.
- Khi có mạng và hệ điều hành cho phép thực thi, một worker có thể gửi R-101; chỉ sau **xác nhận của máy chủ** mới được chuyển sang **SYNCED**.
- Người dùng có thể đóng Scene A trong lúc Scene B còn active. Dữ liệu biên bản và hàng đợi vẫn phải tồn tại.

### Nhiệm vụ A — Vẽ đúng cấu trúc iOS

Vẽ sơ đồ **application → hai scene → window của mỗi scene → root controller hoặc SwiftUI content → view hierarchy**. Ghi chú nơi đặt repository/database và giải thích vì sao không nên tạo hai database độc lập chỉ vì có hai window.

### Nhiệm vụ B — Xác định phạm vi của trạng thái

Phân loại những giá trị sau vào **view**, **scene**, **application service** hoặc **lưu trữ bền vững**; có thể một giá trị đi qua nhiều tầng nhưng phải chỉ ra **nguồn sự thật**:

| Giá trị | Nơi sở hữu/khôi phục do người học quyết định |
| --- | --- |
| Bộ lọc Chờ đồng bộ ở Scene B | ? |
| Biên bản hiện được chọn ở Scene A | ? |
| Ảnh a.jpg và b.jpg đã cam kết lưu | ? |
| Số biên bản chưa đồng bộ | ? |
| Hàng đợi gửi R-101 và mã requestId | ? |
| Có đang hiện sheet xin chọn ảnh ở Scene A không | ? |
| Dịch vụ mạng/repository được nhiều scene sử dụng | ? |

### Nhiệm vụ C — Phân tích ba lỗi

1. Khi Scene B đổi bộ lọc, Scene A cũng đổi màn hình. Dự đoán lỗi **phạm vi state** nào có thể gây ra hiện tượng này.
2. Khi Scene A đóng, tất cả yêu cầu đang chờ biến mất dù Scene B vẫn chạy. Điều gì đã bị sở hữu sai phạm vi và cần sửa ở đâu?
3. Khi app nhận universal link tới R-101, sheet lại xuất hiện trong một cửa sổ iPad khác. Vì sao cách chọn **connectedScenes.first** không đáng tin?

### Nhiệm vụ D — Viết một ví dụ hoặc mô tả API

**Nếu chọn UIKit:** viết khung AppDelegate, SceneDelegate và ReportViewController. Chỉ rõ nơi tạo UIWindow, đặt rootViewController, nhận callback scene active và trình bày UI từ controller hiện tại.

**Nếu chọn SwiftUI:** viết khung App chứa WindowGroup và một View sử dụng scenePhase; mô tả state nào dành riêng cho scene và cách lấy dữ liệu nghiệp vụ từ repository.

Đây là bài tập kiến trúc, không cần tạo cơ chế camera/đồng bộ hoàn chỉnh. Tuy nhiên phải chỉ ra rõ **điểm tích hợp** và những phần không thể chứng minh chỉ bằng mock UI.

### Nhiệm vụ E — Đề xuất kiểm thử

Lập ít nhất **6 kịch bản**, gồm: một cửa sổ, hai cửa sổ, đóng một scene, permission camera bị từ chối, lưu ngoại tuyến qua lần khởi động lại và đồng bộ khi mạng phục hồi. Mỗi kịch bản cần **điều kiện đầu vào, thao tác, kết quả kỳ vọng và bằng chứng** (log, database, UI, trạng thái máy chủ hoặc cấu trúc scene).

### Gợi ý tự đối chiếu

- **Đúng:** application có thể điều phối repository dùng chung; mỗi scene có navigation/filter riêng và một cửa sổ hiển thị phù hợp.
- **Đúng:** ảnh và hàng đợi được lưu tại tầng bền vững, có transaction và định danh để tránh gửi trùng; scene nhận bản chụp trạng thái mới.
- **Đúng:** sheet camera xuất hiện tại scene phát sinh sự kiện; quyền có thể được cấp/từ chối mà không tự tạo app hoặc window mới.
- **Sai:** chỉ dùng một biến toàn cục **currentReportViewController** để đại diện mọi cửa sổ; xóa pending queue khi một scene background; báo **SYNCED** ngay khi nhấn Gửi.
- **Thiếu bằng chứng:** demo SwiftUI hiển thị trạng thái thành công trên Simulator nhưng chưa có lưu trữ thực hoặc kiểm thử API camera/worker trên iPhone/iPad thật.

## 14. Checklist áp dụng trong dự án

- [ ] Phân biệt đúng **application**, **scene**, **window**, **view controller** và **view hierarchy**.
- [ ] UIKit tạo UIWindow trong ngữ cảnh UIWindowScene phù hợp; kiểm tra cấu hình SceneDelegate nếu dự án dùng lifecycle này.
- [ ] SwiftUI chọn API App/Scene/WindowGroup phù hợp phiên bản iOS tối thiểu; không suy SwiftUI View tương đương UIView một-một.
- [ ] Không chọn window để present UI bằng cách lấy phần tử đầu tiên của connectedScenes.
- [ ] Đã kiểm tra **view containment, presentation, hit-testing, responder chain, constraints và safe area** khi debug tương tác.
- [ ] Trạng thái điều hướng/bộ lọc được sở hữu theo từng scene khi ứng dụng có đa cửa sổ.
- [ ] Dữ liệu nghiệp vụ có nguồn sự thật và lưu bền vững ngoài vòng đời của UIWindow/UIViewController/View.
- [ ] Quyền camera/vị trí được yêu cầu đúng ngữ cảnh và xử lý cả khi người dùng từ chối/thu hồi.
- [ ] Trạng thái **đã lưu cục bộ** và **đã được server xác nhận** không bị đánh đồng.
- [ ] Tác vụ nền dùng cơ chế iOS phù hợp, không phụ thuộc scene đang active để bảo đảm an toàn dữ liệu.
- [ ] Có kiểm thử app khởi chạy lạnh, quay lại từ nền, scene bị đóng, nhiều cửa sổ và khởi động lại.
- [ ] Đã thử trên iPhone/iPad thật khi có camera, quyền, mạng, hiệu năng hoặc giới hạn nền.
- [ ] Các phát hiện được ghi theo thiết bị, phiên bản OS, kiểu build và bước tái hiện.

## 15. Tài liệu tham khảo chính thức

Những tài liệu nên tra cứu theo phiên bản iOS và Xcode mà dự án hỗ trợ:

- [Apple Developer – UIApplication](https://developer.apple.com/documentation/uikit/uiapplication) và [UIApplicationDelegate](https://developer.apple.com/documentation/uikit/uiapplicationdelegate): đối tượng ứng dụng và callback cấp ứng dụng của UIKit.
- [Apple Developer – UIScene](https://developer.apple.com/documentation/uikit/uiscene), [UIWindowScene](https://developer.apple.com/documentation/uikit/uiwindowscene) và [UISceneDelegate](https://developer.apple.com/documentation/uikit/uiscenedelegate): các phiên giao diện và lifecycle.
- [Apple Developer – UIWindow](https://developer.apple.com/documentation/uikit/uiwindow), [UIView](https://developer.apple.com/documentation/uikit/uiview), [UIViewController](https://developer.apple.com/documentation/uikit/uiviewcontroller) và [UIResponder](https://developer.apple.com/documentation/uikit/uiresponder): cửa sổ, cây hiển thị, controller và sự kiện.
- [Apple Developer – SwiftUI App](https://developer.apple.com/documentation/swiftui/app), [Scene](https://developer.apple.com/documentation/swiftui/scene), [WindowGroup](https://developer.apple.com/documentation/swiftui/windowgroup) và [ScenePhase](https://developer.apple.com/documentation/swiftui/scenephase): vòng đời và cấu trúc giao diện khai báo.
- [Apple Developer – SceneStorage](https://developer.apple.com/documentation/swiftui/scenestorage): state riêng của scene và khả năng khôi phục phù hợp.
- [Apple Developer – BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) và [Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/): giới hạn hoạt động nền và cách thiết kế trải nghiệm phù hợp.

**Kết luận:** Application quản lý phạm vi ứng dụng; **scene** đại diện cho từng phiên giao diện; **window** chứa bề mặt hiển thị và sự kiện; còn **view hierarchy** tổ chức các thành phần người dùng nhìn thấy và tương tác. Nắm đúng các ranh giới đó giúp phát triển app iOS chạy ổn trên một iPhone, mở nhiều cửa sổ trên iPad khi được hỗ trợ và giữ được dữ liệu quan trọng qua quá trình chuyển nền, mất mạng hoặc khôi phục ứng dụng.
