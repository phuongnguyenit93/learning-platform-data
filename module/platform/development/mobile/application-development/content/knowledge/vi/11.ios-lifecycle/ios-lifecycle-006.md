# Xử lý nhiều scene hoặc nhiều cửa sổ khi ứng dụng hỗ trợ

## 1. Tình huống và mục tiêu kiến trúc

Một ứng dụng iOS/iPadOS có thể chứa nhiều **scene** hoặc nhiều **cửa sổ (window)** nếu nền tảng, loại thiết bị và cấu hình ứng dụng hỗ trợ. Trên iPad, người dùng có thể mở hai không gian làm việc của cùng một ứng dụng, kéo thay đổi kích thước từng cửa sổ hoặc làm việc trên màn hình ngoài khi thiết bị hỗ trợ. Với SwiftUI, giao diện có thể được khai báo bằng `WindowGroup`; với UIKit, hệ thống quản lý các phiên giao diện qua `UISceneSession`, `UIWindowScene` và các thành phần liên quan.

Hãy xét ứng dụng **Sổ tay dự án ngoại tuyến**:

- Cửa sổ A đang xem ghi chú `N-101`; cửa sổ B đang lọc danh sách và xem `N-202`.
- Người dùng chỉnh sửa cùng một ghi chú trong hai cửa sổ.
- Một cửa sổ bị đóng hoặc chuyển sang background, trong khi cửa sổ kia vẫn hoạt động.
- Tiến trình bị hệ điều hành kết thúc; khi người dùng trở lại, ứng dụng cần khôi phục **đúng tài liệu và trạng thái phù hợp** mà không làm mất dữ liệu đã lưu.
- Công việc đồng bộ cần được ghi nhận bền vững và chạy theo cơ chế nền được OS hỗ trợ, không chỉ vì một cửa sổ còn hiện diện.

Nếu dùng một singleton `selectedNoteID`, thao tác ở cửa sổ A sẽ đổi lựa chọn trong B. Nếu mỗi cửa sổ có bản sao dữ liệu riêng mà không điều phối cập nhật, việc ghi đè và xung đột xuất hiện. Nếu đặt mọi cleanup ở `applicationDidEnterBackground`, ứng dụng có thể hủy dịch vụ trong khi scene khác vẫn active.

**Mục tiêu bài học:** coi scene là một **đơn vị vòng đời và trạng thái UI**, đồng thời đặt dữ liệu, nghiệp vụ và công việc nền ở phạm vi phù hợp. Đây là phần chuyên sâu của chương **Vòng đời iOS**, không phải hướng dẫn đơn thuần cách vẽ giao diện iPad lớn.

Sau khi học, người học có thể:

1. Phân biệt app process, scene, window, scene session và view/view controller.
2. Thiết lập và mở nhiều cửa sổ bằng SwiftUI hoặc UIKit khi tính năng được hỗ trợ.
3. Tách state **per-scene** với state **shared**; không tạo global UI state ngoài ý muốn.
4. Xử lý activation, deactivation, disconnection, phục hồi session và deep link có chủ đích.
5. Phòng mất dữ liệu/xung đột khi nhiều scene chỉnh sửa cùng nguồn dữ liệu.
6. Kiểm thử đa cửa sổ, vòng đời, tác vụ nền, quyền truy cập và dữ liệu ngoại tuyến.

## 2. Từ tiến trình đến scene: năm cấp cần phân biệt

| Khái niệm | Ý nghĩa | Trạng thái thuộc về nó | Hiểu nhầm nguy hiểm |
|---|---|---|---|
| **Application/process** | Tiến trình chạy mã ứng dụng và các dịch vụ dùng chung trong phiên thực thi. | Dependency graph toàn app, repository/service client có quản trị đồng thời. | Một scene inactive có nghĩa toàn bộ app đã đóng. |
| **`UISceneSession`** | Phiên scene hệ thống dùng để quản lý và có thể yêu cầu khôi phục một giao diện. | Định danh phiên, role, thông tin phục hồi theo API. | Mỗi session luôn tương ứng một cửa sổ đang nhìn thấy hoặc mã ID của tài liệu. |
| **`UIScene` / `UIWindowScene`** | Thực thể UI theo vòng đời, kết nối với hệ thống hiển thị; window scene quản lý cửa sổ. | Trạng thái active/inactive/background, scene connection, kích thước/traits. | Mọi UI của một ứng dụng đều thuộc cùng một scene. |
| **`UIWindow`** | Cửa sổ UIKit chứa cây view controller/view, gắn với một window scene. | Root view controller, view hierarchy, focus trong phạm vi cửa sổ. | Cứ lấy `UIApplication.shared.windows.first` là đúng cửa sổ cần thao tác. |
| **View / ViewController / SwiftUI view** | Thành phần hiển thị và tương tác trong scene. | Form, focus, sheet, selection, navigation state. | Một ViewModel hoặc view phải tồn tại mãi khi scene ngừng hoạt động. |

Không phải mọi `UIScene` đều là `UIWindowScene`. Một số vai trò hiển thị đặc biệt hoặc API theo nền tảng có scene configuration riêng. Với ứng dụng iPhone/iPad thông thường, xử lý cửa sổ qua `UIWindowScene` là trường hợp hay gặp, nhưng vẫn cần kiểm tra loại scene khi nhận callback UIKit.

### 2.1. Một tiến trình có thể có nhiều scene

~~~mermaid
flowchart TB
    Process[Application process] --> Repo[Shared repository / database]
    Process --> Auth[Auth/session service]
    Process --> SA[UISceneSession A]
    Process --> SB[UISceneSession B]
    SA --> WA[WindowScene A + Window A]
    SB --> WB[WindowScene B + Window B]
    WA --> UA[UI A: chọn N-101]
    WB --> UB[UI B: chọn N-202]
    UA --> Repo
    UB --> Repo
~~~

Trong mô hình này, **repository dùng chung** không đồng nghĩa hai cửa sổ phải cùng chọn một ghi chú. Ngược lại, mỗi cửa sổ có trạng thái navigation riêng nhưng đọc/ghi cùng nguồn dữ liệu có thẩm quyền.

### 2.2. Scene lifecycle khác app lifecycle

Ở UIKit theo scene lifecycle, một `UIWindowScene` có thể trải qua kết nối, trở nên foreground, active, inactive, background và bị ngắt kết nối. Nếu scene A bị đóng, scene B có thể vẫn hiển thị. Nếu tất cả scene không còn foreground, tiến trình có thể bị đình chỉ hoặc bị kết thúc theo quyết định hệ điều hành.

Ở SwiftUI, `scenePhase` là tín hiệu thuận tiện để điều chỉnh hoạt động gắn với giao diện. Nó **không phải phép đo đầy đủ** mọi trạng thái process và không bảo đảm app còn thời gian để thực hiện lưu dữ liệu lâu dài sau khi nhận thay đổi.

## 3. Điều kiện tiên quyết cho tính năng nhiều cửa sổ

**Hỗ trợ scene lifecycle** và **cho phép nhiều cửa sổ đồng thời** là hai quyết định liên quan nhưng không đồng nhất. Một ứng dụng có thể dùng scene lifecycle mà chỉ cung cấp một cửa sổ theo sản phẩm. Ngược lại, khi muốn nhiều cửa sổ, cấu hình scene và capability phải được xem xét rõ.

### 3.1. Checklist trước khi bật

1. Xác định thiết bị, hệ điều hành và chế độ cửa sổ mục tiêu; khả năng nhiều cửa sổ phụ thuộc platform/OS và cấu hình ứng dụng. Không dựa riêng vào chuỗi `userInterfaceIdiom == .pad`.
2. Xác định người dùng cần **nhiều workspace** hay **nhiều document**. Mở hai bản sao của cùng màn hình khác với mở một cửa sổ dành riêng cho mỗi document.
3. Xác định các trạng thái per-scene: chọn tài liệu, bộ lọc, đường điều hướng, sheet, vị trí cuộn, bản nháp.
4. Xác định các dịch vụ shared: đăng nhập, database, hàng đợi đồng bộ, cache có concurrency control.
5. Quy định việc mở thêm cửa sổ, deep link đến tài liệu và xử lý khi tính năng không khả dụng.
6. Thiết kế xung đột dữ liệu và khôi phục state **trước khi** dùng nhiều cửa sổ rộng rãi.
7. Xây ma trận kiểm thử theo iPadOS và chế độ cửa sổ mà dự án thực sự hỗ trợ, bao gồm cửa sổ hẹp và thay đổi kích thước khi đang nhập liệu.

### 3.2. Cấu hình UIKit scene manifest

Khi dùng UIKit scene lifecycle, cấu hình scene thường liên quan khóa `UIApplicationSceneManifest` trong Info.plist với `UISceneConfigurations`. Để thể hiện ứng dụng hỗ trợ nhiều scene thuộc vai trò window phù hợp, dùng khóa `UIApplicationSupportsMultipleScenes` với giá trị `true` khi sản phẩm và nền tảng cho phép.

~~~xml
<key>UIApplicationSceneManifest</key>
<dict>
    <key>UIApplicationSupportsMultipleScenes</key>
    <true/>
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

Ví dụ mô tả cấu hình **UIKit với SceneDelegate**. Dự án SwiftUI App lifecycle có thể để Xcode quản lý phần manifest tương ứng và dùng cấu hình theo mục tiêu; không chép nguyên mọi khai báo UIKit vào project SwiftUI mà không kiểm tra. Mỗi loại scene/window và phiên bản SDK có yêu cầu riêng: luôn xem kết quả Info.plist của **bản build thực tế**.

**Không suy ra từ một cờ Info.plist rằng nút “Mở cửa sổ mới” chắc chắn hoạt động trên mọi iPhone/iPad.** Tại runtime cần kiểm tra khả năng được nền tảng hỗ trợ.

## 4. SwiftUI: khai báo WindowGroup và state theo cửa sổ

Trong SwiftUI, một `App` khai báo các scene; `WindowGroup` là cách phổ biến để mô tả một nhóm cửa sổ có thể tạo nhiều instance trên những platform hỗ trợ. Mỗi cửa sổ tạo một cây view riêng. Đây là vị trí tốt để tạo **state holder thuộc cửa sổ**, trong khi repository hoặc service toàn app được cấp bằng một cơ chế phù hợp với kiến trúc.

### 4.1. Ví dụ mở cửa sổ workspace

~~~swift
import SwiftUI

@main
struct FieldNotesApp: App {
    var body: some Scene {
        WindowGroup(id: "workspace") {
            WorkspaceView()
        }
    }
}

struct WorkspaceView: View {
    @Environment(\.supportsMultipleWindows)
    private var supportsMultipleWindows

    @Environment(\.openWindow)
    private var openWindow

    @SceneStorage("selectedNoteID")
    private var selectedNoteID: String = ""

    var body: some View {
        VStack(spacing: 16) {
            Text(selectedNoteID.isEmpty
                 ? "Chưa chọn ghi chú"
                 : "Đang xem ghi chú: \(selectedNoteID)")

            Button("Chọn N-101") {
                selectedNoteID = "N-101"
            }

            Button("Mở cửa sổ làm việc mới") {
                openWindow(id: "workspace")
            }
            .disabled(!supportsMultipleWindows)
        }
        .padding()
    }
}
~~~

Trong ví dụ, `@SceneStorage` ghi trạng thái nhỏ **theo scene** khi nền tảng hỗ trợ khôi phục; mỗi cửa sổ không tự động chia sẻ `selectedNoteID`. `openWindow(id:)` yêu cầu hệ thống mở cửa sổ thuộc nhóm đã khai báo khi điều kiện cho phép. Việc bật multiple windows ở project và hành vi mở instance mới phụ thuộc platform/OS; `supportsMultipleWindows` giúp UI không mời người dùng thực hiện thao tác không khả dụng.

**Giới hạn:** code chỉ minh họa việc mở cửa sổ, không có model dữ liệu, đăng nhập, persistence hay cơ chế mở một cửa sổ *duy nhất* cho từng note ID. `@SceneStorage` không thay thế database, không phải nơi lưu credential và không hứa khôi phục mọi trạng thái sau mọi cách app kết thúc.

### 4.2. Trạng thái của WindowGroup khác state dùng chung

| Kiểu state | Đặt ở đâu? | Kịch bản |
|---|---|---|
| `@State` trong view của một WindowGroup | Cây view riêng mỗi cửa sổ. | Popover đang mở, tab đang xem, vị trí con trỏ tạm. |
| `@SceneStorage` | Lưu nhỏ theo scene, theo khả năng khôi phục của hệ thống. | ID ghi chú đang chọn, bộ lọc đơn giản. |
| `@StateObject`/state holder tạo trong root của từng cửa sổ | Theo root view/scene nếu được tạo đúng phạm vi. | Editor state hoặc điều phối UI riêng cửa sổ. |
| Shared repository/service được khởi tạo một lần và inject | Toàn app hoặc theo người dùng/session rõ ràng. | Danh sách ghi chú, transaction, trạng thái đồng bộ. |
| Cơ sở dữ liệu/file | Lưu trữ bền vững. | Nội dung ghi chú đã xác nhận, bản nháp quan trọng, pending operations. |

Nếu tạo một `@StateObject` ở cấp `App` rồi truyền **cùng một đối tượng** vào mọi cửa sổ, mọi trạng thái của đối tượng đó sẽ được chia sẻ. Điều này hợp lý với một repository hoặc store nghiệp vụ được thiết kế cho chia sẻ, **không hợp lý** nếu đối tượng đang giữ `selectedNoteID` hoặc một đường điều hướng duy nhất.

### 4.3. Mở một document cụ thể thay vì cửa sổ chung

Với UX kiểu tài liệu, ứng dụng cần xác định **document identity** rõ ràng. Có thể sử dụng scene dạng document hoặc `WindowGroup` với một giá trị định danh và API mở cửa sổ theo giá trị khi phiên bản hỗ trợ. Thiết kế phải giải quyết:

- Nếu tài liệu `N-101` đã có cửa sổ, muốn **kích hoạt cửa sổ đó** hay tạo thêm một editor độc lập?
- Nếu hai editor cùng mở, cập nhật nào được nhìn thấy và xử lý conflict thế nào?
- Nếu deep link chỉ định một tài liệu đã bị xóa hoặc người dùng không còn quyền, hiển thị trạng thái gì?
- Khi một document được đổi ID do sync, cách ánh xạ cửa sổ hiện tại sang ID ổn định là gì?

Không dùng `UIWindowScene.session.persistentIdentifier` hoặc một khóa ngẫu nhiên của scene thay cho **ID nghiệp vụ của tài liệu**. Session là thông tin hệ thống về phiên giao diện; document ID là định danh thuộc domain.

## 5. UIKit: UISceneDelegate và UIWindowScene

Với ứng dụng UIKit, hệ thống có thể tạo nhiều `UISceneSession`; `SceneDelegate` quản lý vòng đời giao diện của từng session. Mỗi instance `SceneDelegate` cần một `UIWindow` được gắn với `UIWindowScene` tương ứng.

### 5.1. Tạo root view controller cho đúng window scene

~~~swift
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
        let notes = NotesListViewController()
        window.rootViewController = UINavigationController(
            rootViewController: notes
        )
        self.window = window
        window.makeKeyAndVisible()
    }

    func sceneDidDisconnect(_ scene: UIScene) {
        // Giải phóng tài nguyên chỉ thuộc scene đã ngắt kết nối.
        window = nil
    }
}
~~~

`NotesListViewController` là class do ứng dụng định nghĩa; đoạn trên là **ví dụ về ownership cửa sổ**, chưa gồm DI, restoration và xử lý kết quả connect. Nếu repository cần dùng chung, nó phải được inject từ composition root/service đã được thiết kế cho nhiều scene, thay vì được tạo thành một database độc lập, xung đột cấu hình ở mỗi `NotesListViewController`.

Không dùng phương pháp kiểu “lấy cửa sổ đầu tiên trong app rồi present alert” để xử lý kết quả. Khi có nhiều window scene, alert và thao tác điều hướng phải được đưa về **đúng presenter/controller của scene phát sinh hành động**.

### 5.2. Vòng đời của SceneDelegate

Các callback thường gặp trong UIKit:

| Callback | Ý nghĩa thường gặp | Trách nhiệm thích hợp |
|---|---|---|
| `scene(_:willConnectTo:options:)` | Scene kết nối, nhận context và connection options. | Tạo/cấu hình window, root UI; xử lý đầu vào scene/deep link phù hợp. |
| `sceneDidBecomeActive(_:)` | Scene bắt đầu có thể tương tác. | Tiếp tục tài nguyên UI cần active, cập nhật giao diện nếu cần. |
| `sceneWillResignActive(_:)` | Scene sắp không active. | Tạm dừng tác vụ tương tác/preview nhạy cảm, không hủy bừa tài nguyên dùng chung. |
| `sceneWillEnterForeground(_:)` | Scene đang trở lại foreground. | Làm mới dữ liệu hiển thị với chính sách cache phù hợp. |
| `sceneDidEnterBackground(_:)` | Scene chuyển background. | Ghi trạng thái scene cần thiết, hoàn tất cleanup nhanh, không giả định còn thời gian vô hạn. |
| `sceneDidDisconnect(_:)` | Scene ngắt kết nối khỏi app. | Dọn window/view/resource riêng; không mặc định session bị xóa hay app kết thúc. |

**Quan trọng:** `sceneDidDisconnect` không có nghĩa user đã cố ý “đóng document” theo logic sản phẩm, và cũng không nhất thiết đồng nghĩa `UISceneSession` bị hủy vĩnh viễn. Hệ điều hành có thể disconnect scene để quản lý tài nguyên; session có thể được kết nối lại. Cần phân biệt sự kiện **disconnect** và **discard session** khi thiết kế dọn state.

### 5.3. Khi nào AppDelegate còn liên quan?

`AppDelegate` vẫn có trách nhiệm cấp application, ví dụ một số sự kiện process-level hoặc tích hợp SDK theo quy định. Nhưng giao diện của từng scene không nên phụ thuộc một biến `window` toàn cục trong AppDelegate.

Với UIKit scene lifecycle, `application(_:configurationForConnecting:options:)` có thể tham gia chọn `UISceneConfiguration` khi scene mới được tạo, và `application(_:didDiscardSceneSessions:)` cho biết hệ thống loại bỏ những session phù hợp. Không đặt mọi quyết định UI của tất cả cửa sổ vào một callback AppDelegate, vì từng scene có ngữ cảnh, cửa sổ và thời điểm hoạt động khác nhau.

## 6. Theo dõi active, inactive, background và disconnected

### 6.1. SwiftUI scenePhase cần được đọc ở phạm vi phù hợp

~~~swift
import SwiftUI

struct WorkspaceLifecycleView: View {
    @Environment(\.scenePhase)
    private var scenePhase

    var body: some View {
        Text("Không gian làm việc")
            .onChange(of: scenePhase) { _, phase in
                switch phase {
                case .active:
                    // Tiếp tục animation/preview thuộc cửa sổ này.
                    break
                case .inactive:
                    // Tạm dừng tương tác chỉ cần khi active.
                    break
                case .background:
                    // Dọn tài nguyên UI, không chạy đồng bộ vô hạn.
                    break
                @unknown default:
                    break
                }
            }
    }
}
~~~

Ví dụ dùng cú pháp `onChange(of:)` với tham số giá trị cũ/mới phù hợp các phiên bản SwiftUI hỗ trợ; khi target OS thấp hơn, chọn overload có availability tương thích. Trong ứng dụng thực tế, thay `break` bằng lệnh gọi qua **state holder/resource manager** thích hợp. Không làm I/O dài hạn đồng bộ trên main thread trong handler này.

Ở mức **View bên trong scene**, `scenePhase` giúp phản ứng với trạng thái scene đó. Khi quan sát ở mức `App`, trạng thái có thể biểu diễn một bức tranh **tổng hợp** của nhiều scene. Không dùng một giá trị toàn cục để suy ra rằng mọi cửa sổ đã inactive; đối với tài nguyên riêng như camera preview hoặc thao tác chọn ảnh, cần quan sát ở đúng scene sở hữu tài nguyên.

### 6.2. Mỗi scene có thể hoạt động độc lập

| Cửa sổ A | Cửa sổ B | Điều cần làm |
|---|---|---|
| Active | Active/foreground theo khả năng hệ thống | Mỗi scene cập nhật UI của mình; nguồn dữ liệu dùng chung quản lý concurrency. |
| Background | Active | A dừng animation/tài nguyên riêng; **không** xóa auth token hoặc hủy DB đang được B sử dụng. |
| Disconnect | Active | Giải phóng root UI và callback của A; B tiếp tục dùng repository. |
| Background | Background | Lưu trạng thái cần thiết từ trước, cho OS điều phối công việc nền phù hợp; không dựa vào vòng lặp UI. |
| Scene đang kết nối lại | Một scene khác vẫn mở | Khôi phục theo định danh phiên/tài liệu, đọc lại dữ liệu hiện hành thay vì gắn view cũ. |

Không có nghĩa app chắc chắn nhận mọi callback theo một chuỗi hoàn hảo trước khi process bị kết thúc đột ngột. **Lưu dữ liệu nghiệp vụ sớm** (theo giao dịch người dùng, autosave có giới hạn hoặc write-behind đáng tin) và coi lifecycle callback là tín hiệu điều chỉnh tài nguyên, không phải cơ chế lưu duy nhất.

### 6.3. Các loại tài nguyên cần ownership cụ thể

- **Camera/microphone/preview:** tài nguyên gắn một giao diện, có permission và chính sách hệ điều hành. Khi scene không còn phù hợp, dừng phiên truy cập; nếu scene khác cần camera, có cơ chế điều phối thay vì hai scene tranh cùng resource.
- **Animation, display link, timer UI:** chỉ phục vụ cửa sổ hiện hành; tạm dừng khi không còn visible/active.
- **Network request tải dữ liệu UI:** có thể hủy hoặc kết hợp cache khi người dùng rời cửa sổ; kết quả nghiệp vụ quan trọng được ghi vào repository, không gửi trực tiếp đến một view đã disconnect.
- **Database, auth và sync queue:** thường được quản trị ở cấp app/session; không bị hủy tùy tiện theo một cảnh UI.
- **Tệp đính kèm và quyền file:** thuộc dữ liệu/tài liệu theo hợp đồng truy cập, không được phụ thuộc sự tồn tại của một ImageView/SwiftUI view.

## 7. Mở, kích hoạt và đóng cửa sổ có chủ đích

### 7.1. Phân biệt yêu cầu mở và quyền tạo cửa sổ

Mở cửa sổ là **yêu cầu tới hệ thống**, không phải quyền tự tạo bao nhiêu cửa sổ tùy ý. Trên các phiên bản iOS/iPadOS hỗ trợ, SwiftUI có các environment action như `openWindow` và `dismissWindow`; UIKit có cơ chế quản lý scene session qua `UIApplication`.

Khi không hỗ trợ nhiều cửa sổ, UI nên:

1. Vô hiệu hóa hoặc ẩn action “Mở cửa sổ mới”.
2. Mở tài liệu trong cửa sổ hiện tại hoặc dùng navigation bình thường.
3. Giữ nguyên **dữ liệu nghiệp vụ** bất kể cách hiển thị nào được chọn.

Không viết một nhánh riêng biến iPhone thành ứng dụng khác chỉ vì nó không có cùng kiểu windowing với iPad; chỉ khác cách điều hướng và bố cục khi cần.

### 7.2. UIKit yêu cầu một scene session

Một cách tiếp cận truyền thống là xây `NSUserActivity` có thông tin tài liệu rồi yêu cầu hệ thống kích hoạt scene:

~~~swift
import UIKit

func requestNoteWindow(noteID: String) {
    let activity = NSUserActivity(activityType: "com.example.notes.open")
    activity.userInfo = ["noteID": noteID]
    activity.title = "Mở ghi chú"

    UIApplication.shared.requestSceneSessionActivation(
        nil,
        userActivity: activity,
        options: nil,
        errorHandler: { error in
            // Gửi lỗi sang coordinator có thể hiện UI đúng scene.
            // Không hiện alert bằng cách lấy window đầu tiên toàn app.
            print("Không thể yêu cầu scene: \(error.localizedDescription)")
        }
    )
}
~~~

**Cần phân biệt API lịch sử với nền tảng hiện tại:** đây là ví dụ mô tả cơ chế scene-session UIKit đã được công bố; lựa chọn API và availability khi triển khai cần đối chiếu SDK đang dùng. `nil` ở tham số session biểu thị yêu cầu hệ thống chọn/tạo scene theo cấu hình và khả năng; không hứa luôn tạo **một cửa sổ mới**. Để kích hoạt một scene session đã có, cần xác định session đúng thay vì luôn truyền nil.

`NSUserActivity` **không phải nơi cất access token, mật khẩu hoặc bản nháp chưa được bảo vệ**. Nó có thể đi qua cơ chế hệ thống để tiếp tục/khôi phục hoạt động; chỉ đưa vào định danh và metadata tối thiểu, không đưa credential.

### 7.3. Đóng và loại bỏ phiên giao diện

Người dùng đóng cửa sổ A không nhất thiết có ý định xóa ghi chú đang mở hoặc đăng xuất khỏi app. Cần chia ba thao tác:

- **Đóng UI window:** giải phóng view/controller và tài nguyên chỉ thuộc scene.
- **Kết thúc/loại bỏ scene session:** có thể ảnh hưởng khả năng hệ thống phục hồi phiên; cần xử lý theo API và hành vi OS.
- **Xóa tài liệu/dữ liệu nghiệp vụ:** chỉ thực hiện khi người dùng đưa ra hành động xóa rõ và quy tắc sản phẩm cho phép.

Không liên kết `sceneDidDisconnect` với `repository.delete(noteID)`. Nếu người dùng có draft chưa lưu khi đóng cửa sổ, cần chính sách cảnh báo, autosave hoặc lưu nháp trước đó; không tin mọi thao tác đóng đều cho phép chạy completion handler dài hạn.

## 8. Khôi phục trạng thái scene sau khi app bị tái tạo

### 8.1. Loại trạng thái nào thực sự cần khôi phục?

| Dữ liệu | Phạm vi | Cơ chế tham khảo | Khi không khôi phục được |
|---|---|---|---|
| Tài liệu đang chọn | Scene cụ thể | `@SceneStorage`, state restoration hoặc `NSUserActivity` chứa ID. | Mở danh sách/không gian mặc định. |
| Bộ lọc, tab, vị trí cuộn nhỏ | Scene cụ thể | Scene state nhỏ hoặc state holder tương ứng. | Chọn trạng thái mặc định hợp lý. |
| Văn bản nháp quan trọng | Theo tài liệu và phiên chỉnh sửa | Autosave vào repository/file với draft ID riêng. | Hiển thị bản đã lưu gần nhất và giải thích nếu chưa lưu. |
| Ghi chú đã xác nhận lưu | Nghiệp vụ bền vững | Core Data, SwiftData, SQLite hoặc file store phù hợp. | Báo lỗi truy cập/tài liệu đã xóa, không suy đoán dữ liệu cũ. |
| Trạng thái hàng đợi đồng bộ | Nghiệp vụ bền vững | Database/queue, revision và retry state. | Khởi tạo lại từ nguồn bền vững, kiểm tra request lặp. |
| Access/refresh token của người dùng | Theo phiên và chính sách bảo mật | Keychain hoặc cơ chế an toàn phù hợp. | Yêu cầu xác thực lại; không sao chép token vào scene state. |
| Sheet đang hiển thị | UI tạm thời | Có thể không cần khôi phục trọn vẹn. | Đóng sheet, trở lại nội dung đã lưu. |

Khôi phục “đúng cửa sổ” không có nghĩa giữ sống object `UIWindow` hay `UIViewController` từ lần chạy trước. Khi tiến trình bị kết thúc, object cũ không còn; ứng dụng cần **tạo hierarchy mới từ định danh và dữ liệu đã lưu**.

### 8.2. Khôi phục scene UIKit bằng NSUserActivity

Một luồng khôi phục có thể gồm:

1. Khi người dùng chọn tài liệu, scene có thể cập nhật activity mô tả ID đang mở và metadata không nhạy cảm.
2. UIKit có thể yêu cầu một scene cung cấp activity phù hợp để state restoration qua `stateRestorationActivity(for:)` trong trường hợp được hỗ trợ.
3. Lần kết nối sau, đọc activity từ `UIScene.ConnectionOptions.userActivities`, chọn tài liệu tương ứng qua router/coordinator.
4. Kiểm tra account và quyền hiện hành, rồi **tải lại nội dung từ repository**.
5. Nếu tài liệu đã bị xóa hoặc ID không hợp lệ, hiển thị thông báo và một destination an toàn.

Ví dụ minh họa API:

~~~swift
final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private var activeNoteID: String?

    func stateRestorationActivity(for scene: UIScene) -> NSUserActivity? {
        guard let noteID = activeNoteID else { return nil }
        let activity = NSUserActivity(
            activityType: "com.example.notes.open"
        )
        activity.userInfo = ["noteID": noteID]
        return activity
    }

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        guard let windowScene = scene as? UIWindowScene else { return }
        let newWindow = UIWindow(windowScene: windowScene)
        newWindow.rootViewController = UIViewController()
        window = newWindow
        newWindow.makeKeyAndVisible()

        let activity = connectionOptions.userActivities.first
        activeNoteID = activity?.userInfo?["noteID"] as? String
        // Router được inject sẽ kiểm tra quyền, đọc DB và mở editor.
    }
}
~~~

**Đây là một mẫu thay thế minh họa**, không nối tiếp trực tiếp class `SceneDelegate` ở phần 5: khi áp dụng thực, kết hợp trách nhiệm vào một class duy nhất, không khai báo hai class cùng tên. Tệp sản phẩm cần xử lý các nguồn mở URL, shortcut, activity, configuration và restoration theo thứ tự ưu tiên đã thống nhất; không mặc định activity luôn có trong connection options khi phiên được khôi phục.

**Không bảo đảm hệ thống sẽ phục hồi toàn bộ phiên/cửa sổ trong mọi tình huống**. Khả năng restoration phụ thuộc phiên bản OS, hành động người dùng và điều kiện tài nguyên. App phải hoạt động đúng cả khi hệ thống khởi tạo bằng một scene mới không có activity.

### 8.3. SceneStorage và SavedState không phải database

SwiftUI `@SceneStorage` thích hợp cho ID, filter và tùy chọn giao diện nhỏ theo scene. Nó không cung cấp transaction hoặc conflict detection cho nội dung ghi chú. Nếu UI hiển thị “Đã lưu” sau khi chỉ cập nhật `@SceneStorage`, đó là **một cam kết sai** về dữ liệu nghiệp vụ.

Với nhiều scene, có thể cần key khác nhau giữa các loại thông tin (selected note, filter, tab) nhưng không nhất thiết tự gắn ID scene vào mọi key `SceneStorage`: chính hệ thống đã cung cấp phạm vi per-scene. Tạo key với logic ghép chuỗi tùy tiện dễ dẫn đến collision hoặc state không được khôi phục.

## 9. Deep link, handoff và chuyển đúng cửa sổ

Ứng dụng có thể được mở qua universal link, URL scheme, shortcut, thông báo hoặc `NSUserActivity`. Trong nhiều scene, câu hỏi không chỉ là “link dẫn đến ghi chú nào?” mà còn “**mở trong cửa sổ hiện tại hay kích hoạt/tạo cửa sổ khác?**”

### 9.1. Quy trình router

~~~mermaid
flowchart TD
    Link[Deep link / activity / notification] --> Parse[Parse + validate input]
    Parse --> Auth{Có tài khoản và quyền?}
    Auth -->|Không| SignIn[Đi đến xác thực / thông báo]
    Auth -->|Có| Scene{Scene phù hợp có sẵn?}
    Scene -->|Có| Reuse[Đưa yêu cầu đến scene đó]
    Scene -->|Không, và có hỗ trợ| Create[Yêu cầu mở scene]
    Scene -->|Không hỗ trợ| Current[Điều hướng ở scene hiện tại]
    Reuse --> Load[Đọc tài liệu từ repository]
    Create --> Load
    Current --> Load
    Load --> Result[Hiển thị hoặc báo đã xóa / không có quyền]
~~~

**Luôn validate đường dẫn và quyền sau khi đã parse input**. Một URL chứa `noteId=N-101` không chứng minh người gọi có quyền đọc ghi chú đó. Nếu người dùng đang ở tài khoản khác, deep link phải đi qua luồng xác thực phù hợp, không sử dụng token hoặc user ID từ URL như bằng chứng ủy quyền.

### 9.2. Tránh xử lý link hai lần

Một link có thể được cung cấp ở **connection options** khi tạo scene hoặc thông qua callback khi scene đã tồn tại, tùy cơ chế vào app và vòng đời. Thiết kế router nên có một **lối xử lý thống nhất** để tránh tạo hai editor hay chạy một hành động hai lần. Với hành động có side effect như “chấp nhận lời mời” hoặc “đồng bộ bản ghi”, áp dụng idempotency phù hợp ở tầng nghiệp vụ/backend.

SwiftUI có thể dùng `onOpenURL` tại vị trí phù hợp, còn UIKit có các callback nhận URL/user activity theo scene. Đối với app hỗ trợ scene lifecycle, không chỉ kiểm tra callback AppDelegate cũ rồi coi là đã xử lý mọi đường mở link.

### 9.3. Thử trường hợp cạnh biên

- Link đến ghi chú đang mở trong cửa sổ B.
- Link đến ghi chú chưa được cache offline.
- Ghi chú đã xóa hoặc user mất quyền truy cập.
- Scene hiện tại đang hiển thị editor có thay đổi chưa lưu.
- Hệ thống không hỗ trợ tạo cửa sổ mới.
- Hai link đến cùng ID xuất hiện gần như đồng thời.

**Document identity phải ổn định và thuộc domain**; nếu một scene id ngẫu nhiên là định danh duy nhất của dữ liệu, việc phục hồi/mở link sẽ trở nên mong manh.

## 10. Dữ liệu dùng chung phải có chính sách đồng thời

### 10.1. Không nhân bản repository thành các silo riêng

Nhiều cửa sổ cùng đọc/sửa cùng một tài liệu thường phải dùng nguồn dữ liệu có thẩm quyền: database/file, hoặc server khi thiết kế đồng bộ cho nhiều thiết bị. Nếu mỗi cửa sổ giữ một `[Note]` độc lập và không lắng nghe cập nhật, chúng dễ hiển thị dữ liệu cũ hoặc ghi đè nhau.

Nhưng “chung repository” **không có nghĩa** được quyền dùng chung một mutable array không bảo vệ giữa nhiều task. Với Swift concurrency, cần xét isolation, actor, `MainActor` cho UI, các kiểu `Sendable` khi truyền giữa concurrency domains, hoặc transaction mà database cung cấp. UIKit/SwiftUI view update nên xảy ra trên main actor theo quy tắc framework.

~~~mermaid
sequenceDiagram
    participant A as Window A
    participant R as Shared repository
    participant B as Window B
    A->>R: read note N-101, revision 4
    B->>R: read note N-101, revision 4
    B->>R: save(textB, expectedRevision=4)
    R-->>B: saved revision 5
    A->>R: save(textA, expectedRevision=4)
    R-->>A: conflict (revision now 5)
    A-->>A: Preserve draft and offer resolution
~~~

Nếu repository dùng chiến lược “ghi cuối thắng” vô điều kiện, text A có thể xóa mất phần người dùng vừa lưu ở B. Dự án cần **quy tắc cạnh tranh ghi** (optimistic concurrency, merge theo trường, khóa khi chỉnh sửa, hoặc chính sách khác có chủ đích), không nên giao trách nhiệm này cho SwiftUI `@State`.

### 10.2. Mẫu actor kiểm tra revision — phục vụ unit test

~~~swift
import Foundation

struct NoteRecord: Sendable, Equatable {
    let id: String
    var text: String
    var revision: Int
}

enum SaveResult: Sendable {
    case saved(newRevision: Int)
    case conflict(latest: NoteRecord)
    case missing
}

actor InMemoryNoteStore {
    private var records: [String: NoteRecord] = [:]

    func seed(_ note: NoteRecord) {
        records[note.id] = note
    }

    func fetch(_ id: String) -> NoteRecord? {
        records[id]
    }

    func save(
        id: String,
        text: String,
        expectedRevision: Int
    ) -> SaveResult {
        guard var current = records[id] else {
            return .missing
        }
        guard current.revision == expectedRevision else {
            return .conflict(latest: current)
        }
        current.text = text
        current.revision += 1
        records[id] = current
        return .saved(newRevision: current.revision)
    }
}
~~~

Đoạn code **không có `await` bên trong hàm `save`**, nên actor cô lập việc đọc/so sánh/ghi bản ghi trong một lần thực thi actor và minh họa cập nhật có kiểm tra revision. Nếu tách kiểm tra và ghi thành hai lời gọi có `await` ở giữa, dữ liệu có thể thay đổi trong thời gian đó; không còn tính nguyên tử. Cần giữ toàn bộ thao tác compare-and-save ở một transaction của nguồn dữ liệu bền vững khi chuyển sang SQLite/Core Data/SwiftData.

**Giới hạn:** actor trên chỉ bảo vệ dictionary **trong tiến trình**, không lưu qua process death và không giải quyết xung đột giữa các thiết bị/server. Nó cũng không xác thực tài khoản hoặc xử lý mã hóa. Mẫu này giúp unit test một quy tắc, không phải implementation production.

### 10.3. Core Data, SwiftData và nhiều context

Với Core Data, có thể dùng persistent container dùng chung và các managed object context được sở hữu rõ; các context có queue confinement và cơ chế merge/save cần cấu hình đúng. **Không tự ý chuyển `NSManagedObject` qua nhiều queue/actor** mà không theo quy tắc thread confinement. Có thể truyền `NSManagedObjectID` hoặc domain ID theo hợp đồng để fetch ở context phù hợp.

Với SwiftData, cần xác định `ModelContainer` và `ModelContext` dùng ở phạm vi nào, tuân thủ isolation của context/model khi làm việc với Swift concurrency. Khi hai scene chỉnh sửa cùng thực thể, cần kiểm tra cơ chế save, refresh và conflict, không mặc định framework tự gộp nội dung văn bản đúng ý người dùng.

Ở tầng domain, một API có dạng `save(note:expectedRevision:) -> SaveResult` giúp kiểm thử quy tắc xung đột độc lập implementation database. Các scene quan sát snapshot/update và có thể giữ draft chưa lưu riêng.

### 10.4. Đồng bộ ngoại tuyến còn một lớp cạnh tranh khác

Nếu ứng dụng đồng bộ với server, revision trên thiết bị và revision server có thể khác nhau. Hai cửa sổ trên cùng iPad chỉ là một nguồn cạnh tranh; thiết bị iPhone khác của người dùng có thể sửa cùng ghi chú lúc offline.

Hãy phân biệt:

- **Local draft:** người dùng đang nhập nhưng chưa lưu.
- **Local committed revision:** đã ghi vào database trên iPad.
- **Pending sync:** đã lưu cục bộ nhưng server chưa xác nhận.
- **Server version/ETag:** phiên bản server chấp nhận.
- **Conflict:** nội dung đã thay đổi ở nguồn khác, cần policy merge.

Retry phải an toàn khi cùng một request được gửi lại. Chỉ đánh dấu bản ghi `SYNCED` nếu phiên bản đã được server chấp nhận **vẫn khớp** với revision đang chờ; callback cũ không được xóa cờ pending của bản mới.

## 11. Tác vụ bất đồng bộ và chạy nền: phạm vi nào là đúng?

**Nhiều scene có thể hiển thị đồng thời** không đồng nghĩa app được cấp quyền chạy mã trong background vô hạn. iOS/iPadOS quản lý tiến trình, thời điểm chạy task, pin và tài nguyên theo chính sách hệ điều hành. Một cửa sổ chuyển sang background không nhất thiết toàn app dừng; nhưng khi không còn scene active và app bị đình chỉ, các tác vụ thông thường có thể không tiếp tục như dự đoán.

### 11.1. Phân loại công việc trước khi chọn task

| Loại công việc | Chủ sở hữu phù hợp | Khi scene A đóng nhưng B vẫn active | Khi app bị đình chỉ |
|---|---|---|---|
| Animation, camera preview hoặc timer vẽ UI của A. | Scene A / UI resource coordinator. | Dừng/dọn A; không ảnh hưởng B. | Không trông chờ tiếp tục. |
| Tìm kiếm dữ liệu chỉ phục vụ A. | Task gắn với state holder của A. | Hủy hoặc để cache theo chính sách. | Không bảo đảm tiếp tục. |
| Tải dữ liệu được cả A và B sử dụng. | Repository/service shared, có kiểm soát subscription và cache. | Không tự hủy request nếu B còn cần. | Phụ thuộc API nền và thiết kế cache; không tự có quyền chạy lâu. |
| Lưu ghi chú đã xác nhận. | Repository/database transaction. | Không được mất dữ liệu đã cam kết. | Phải ghi bền vững trước khi coi là hoàn thành. |
| Upload tệp có nhu cầu tiếp tục ở nền. | Thành phần dữ liệu dùng `URLSession` background khi phù hợp. | Có thể tiếp tục theo OS/URLSession, không thuộc một cửa sổ. | Hệ thống điều phối theo API và điều kiện hỗ trợ. |
| Làm mới/đồng bộ định kỳ có thể trì hoãn. | BackgroundTasks adapter + pending queue. | Không phụ thuộc một scene. | Theo lịch do hệ thống quyết định; không hứa đúng giờ. |
| Gửi analytics “cửa sổ vừa đóng”. | Telemetry service, có hàng đợi và chính sách privacy. | Không giữ view A; không gửi duplicate theo mỗi callback. | Không phải cơ sở để kéo dài hoạt động app bất chấp OS. |

### 11.2. Swift concurrency và cancellation

Trong SwiftUI, `.task` gắn vòng đời công việc với view và có thể bị hủy khi view biến mất. Điều này phù hợp tải dữ liệu **chỉ phục vụ giao diện**, nhưng không phù hợp để bảo đảm một request upload nghiệp vụ vẫn tiếp tục khi người dùng đóng cửa sổ.

~~~swift
struct NoteSummaryView: View {
    let noteID: String
    @State private var summary = "Đang tải..."

    var body: some View {
        Text(summary)
            .task(id: noteID) {
                do {
                    let result = try await loadSummary(noteID: noteID)
                    try Task.checkCancellation()
                    summary = result
                } catch is CancellationError {
                    // View không còn cần kết quả hiện tại.
                } catch {
                    summary = "Không thể tải tóm tắt"
                }
            }
    }

    private func loadSummary(noteID: String) async throws -> String {
        // Hàm minh họa; thực tế gọi use case được inject.
        return "Tóm tắt: \(noteID)"
    }
}
~~~

Ví dụ minh họa vòng đời task gắn với UI, chưa có thao tác mạng thật. `Task.checkCancellation()` giúp phát hiện hủy tại điểm thích hợp nhưng không tự buộc mọi thư viện callback hủy I/O; adapter phải tuân theo cơ chế cancellation của SDK cụ thể.

**Đừng tạo mọi `Task { ... }` trong một singleton rồi cho rằng task tự bị hủy đúng khi scene đóng.** Unstructured task có lifetime riêng; khi cần ràng buộc ownership, giữ handle, hủy có chủ đích hoặc dùng structured concurrency phù hợp.

### 11.3. BackgroundTasks và URLSession

Một chiến lược đồng bộ ngoại tuyến thường là:

1. Lưu ghi chú và mục cần đồng bộ vào database **trước khi thông báo thành công cục bộ**.
2. Khi app đang active và mạng cho phép, xử lý queue qua sync service.
3. Với công việc có thể trì hoãn, đăng ký/sắp lịch **BGAppRefreshTask** hoặc **BGProcessingTask** theo mục đích và chính sách OS.
4. Với tác vụ truyền tải tệp phù hợp, xem xét **background URLSession** và mô hình callback/transfer của hệ thống.
5. Khi công việc chạy, đọc queue bền vững, kiểm tra auth, retry/idempotency và ghi lại trạng thái.
6. Khi background task hết thời gian hoặc bị hủy, giữ lại những mục chưa hoàn thành để xử lý sau.

**Không giả định BGTaskScheduler là cron chạy chính xác lúc 02:00.** Khi một scene chuyển `.background`, điều này không tạo một khoảng thời gian chạy không giới hạn cho những vòng `while true` hoặc mọi task tự tạo. Background modes phải dùng đúng mục đích được hệ điều hành và chính sách phân phối cho phép.

### 11.4. Không gọi stop toàn bộ service khi một scene đóng

Ví dụ lỗi: trong `sceneDidEnterBackground` của A, lập trình viên gọi `syncService.cancelAll()`. Nếu B còn đang gửi ghi chú, B bị hủy không mong muốn.

**Cách tốt hơn:** tách `uiPreview.stop(for: sceneA)` (tài nguyên riêng) khỏi `syncService.schedulePending()` (dịch vụ toàn app), đồng thời xác định **khi nào một request shared không còn consumer** trước khi hủy. Nếu service cần có ref-count hoặc ownership token, thiết kế nó rõ ràng và có test với hai scene hoạt động đồng thời.

## 12. Permission, SDK gốc và nhiều cửa sổ

Một cửa sổ có thể cần mở Photos picker, camera, microphone, vị trí hoặc Bluetooth. Các API permission và hệ thống chọn nội dung thuộc platform, nhưng **trải nghiệm xin quyền/present UI phải gắn với scene phát sinh hành động**, tránh present lên cửa sổ khác.

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Cửa sổ A xin quyền camera rồi bị thu nhỏ/đóng. | Callback giữ presenter hoặc view của A không còn hợp lệ. | Tách kết quả vào state holder, hủy tài nguyên theo lifecycle và kiểm tra scene còn khả dụng. |
| Cửa sổ B mở một Photos picker khi A cũng đang chỉnh ảnh. | Ghi nhầm URI/attachment vào ghi chú của A. | Mỗi request có document ID/scene context rõ; kiểm tra kết quả trước khi ghi. |
| Hai cửa sổ cùng muốn camera hoặc microphone. | Hai phiên tranh phần cứng và gây lỗi tài nguyên. | Một resource coordinator có chính sách chiếm/nhường và thông báo cho người dùng. |
| Kết quả chọn file được lưu tạm trong UI state. | Mất quyền/đường dẫn sau khi view đóng hoặc app kết thúc. | Sao chép vào lưu trữ phù hợp hoặc quản lý security-scoped access theo API/contract. |
| Tính năng chạy trên iPad có màn hình ngoài. | Presentation xuất hiện ở sai scene/màn hình. | Dùng scene/window/presenter của hành động, không lấy “first window” toàn app. |

Không suy ra một iPad luôn có Apple Pencil, một model luôn hỗ trợ camera feature cụ thể hoặc mọi phiên bản iPadOS đều mở được số lượng cửa sổ như nhau. **Kiểm tra khả năng theo API và hệ điều hành thực**; giao diện cần có fallback và xử lý quyền bị từ chối.

### 12.1. Scene sở hữu picker, repository sở hữu dữ liệu

Trong ứng dụng Sổ tay, hành động “Chọn ảnh” phát sinh từ cửa sổ B đang sửa `N-202`. Picker được trình bày trong scene B; sau khi người dùng chọn, một use case có thể lưu ảnh/metadata vào repository với **document ID N-202**, không ghi theo singleton `currentlySelectedNote`. Nếu B đóng khi xử lý, use case phải có hợp đồng về việc tiếp tục/hủy và tránh cập nhật một UI không tồn tại.

Đối với tài liệu do ứng dụng khác cung cấp, có thể cần điều phối file coordinator, quyền truy cập tệp hoặc security-scoped URL theo từng loại picker/API. Không mặc định một URL chọn được hôm nay sẽ luôn đọc được sau khi app bị kết thúc hoặc thiết bị reboot.

## 13. Kiến trúc end-to-end cho ứng dụng có nhiều cửa sổ

### 13.1. Phạm vi sở hữu của các thành phần

| Thành phần | Vòng đời/scope | Hợp đồng chính |
|---|---|---|
| `WindowGroup`/`UIWindowScene` | Mỗi cửa sổ/scene. | Tạo UI, xử lý route, đóng UI và giải phóng resource riêng. |
| `WorkspaceState` | Mỗi scene. | Selected note ID, filter, tab, sheet, focus, draft đang hiển thị. |
| `NotesRepository` | Shared theo account/app; lifecycle do composition root kiểm soát. | Query, save, observe, compare-and-save, tình trạng pending. |
| `PersistenceAdapter` | Bền vững theo tài khoản/database. | Transaction, migration, tệp ảnh, thay đổi có phiên bản. |
| `AuthSession` | Shared theo account, có chính sách đồng thời. | Credential runtime và logout/refresh; không chứa route của cửa sổ. |
| `SyncService` | Shared, có công việc bền vững độc lập scene. | Pending queue, auth, retry, idempotency, xử lý xung đột. |
| `SceneRouter` | Theo scene hoặc coordinator app có lựa chọn scene có chủ đích. | Điều hướng deep link đến scene đúng; không chọn window đầu tiên tùy tiện. |
| `Camera/PickerAdapter` | Theo task/scene khi UI trình bày, shared coordinator nếu resource độc quyền. | Permission, kết quả nhập dữ liệu, cancellation/cleanup. |

~~~mermaid
flowchart TB
    App[App composition root] --> Repo[Shared NotesRepository]
    App --> Auth[AuthSession]
    App --> Sync[SyncService]
    App --> A[Scene A - WorkspaceState A]
    App --> B[Scene B - WorkspaceState B]
    A -->|noteID N-101| Repo
    B -->|noteID N-202| Repo
    Repo --> DB[Database + revision + pending queue]
    Sync --> DB
    Sync --> API[Backend authenticated API]
    Auth --> Sync
    API -->|Kết quả / conflict| Sync
    DB -->|Observer| A
    DB -->|Observer| B
~~~

Các mũi tên mô tả quan hệ trách nhiệm và luồng dữ liệu tiêu biểu; một dự án thực tế có thể dùng SwiftData, Core Data hoặc SQLite, URLSession, async sequence/Combine, và framework DI khác nhau. **Điều không thay đổi** là UI state được sở hữu theo scene, còn nghiệp vụ quan trọng được lưu ở nguồn bền vững có chính sách cạnh tranh ghi.

### 13.2. Đi qua một chuỗi hành động

**Tình huống:** hai cửa sổ trên iPad mở cùng ghi chú khi offline.

1. Cửa sổ A được tạo với `selectedNoteID=N-101`, cửa sổ B được tạo với bộ lọc khác. Hai root view có state riêng.
2. B chọn `N-101` và chỉnh sửa bản ghi revision `12`; A cũng đang mở revision `12`.
3. B lưu trước: repository thực hiện compare-and-save và tăng local revision thành `13`, đánh dấu pending sync.
4. A lưu sau với expectedRevision `12`: repository trả conflict. A **giữ nội dung nháp**, cho người dùng lựa chọn gộp/lưu bản khác/tải lại.
5. B đóng cửa sổ: tài nguyên UI của B được dọn; ghi chú revision `13` và pending queue vẫn tồn tại trong database.
6. Khi app có điều kiện, sync service gửi revision hiện hành lên backend. Nếu server nhận request trùng, cơ chế idempotency tránh tạo bản ghi lặp.
7. A chuyển background; app có thể được OS cho phép xử lý nền hoặc bị đình chỉ. Không có bảo đảm thời điểm cụ thể.
8. Sau khi app được mở lại, scene có thể được khôi phục; UI mới đọc trạng thái đã lưu của `N-101` và policy hiển thị conflict/draft còn tồn tại.

### 13.3. Các phép thử chấp nhận quan trọng

- Mở A và B với hai `selectedNoteID` khác nhau: chọn trong A **không** làm B thay đổi.
- Đóng B: A còn hoạt động; repository và auth session không bị hủy vì callback của B.
- Cả hai chỉnh cùng ID: một ghi thành công, request dùng revision cũ nhận conflict; không mất bản nháp.
- Deep link đến tài liệu đang mở: app kích hoạt/tái sử dụng scene hoặc mở theo quy tắc đã định, không tạo duplicate không kiểm soát.
- Hệ thống ngắt kết nối scene: UI được tạo lại an toàn từ ID, không giữ `UIWindow` hoặc `UIViewController` cũ.
- Mất mạng rồi app bị kết thúc: bản ghi đã lưu cục bộ và pending sync vẫn tồn tại.
- Credential hết hạn: không retry vô hạn, không để token trong scene storage hoặc log.

## 14. Kiểm thử nhiều scene và vòng đời trên iOS/iPadOS

### 14.1. Ma trận tình huống

| Trường hợp | Cách kiểm tra | Dấu hiệu lỗi |
|---|---|---|
| Mở một cửa sổ trên iPhone / thiết bị không hỗ trợ multiwindow. | Nút mở thêm được ẩn/vô hiệu hoặc fallback điều hướng trong cửa sổ hiện tại. | Crash hoặc action không phản hồi. |
| Tạo hai cửa sổ cùng ứng dụng trên iPad hỗ trợ. | Selection/filter độc lập, dữ liệu dùng chung cập nhật. | Singleton route khiến hai cửa sổ đổi theo nhau. |
| A foreground, B background; sau đó đổi ngược. | Tài nguyên UI được pause/resume theo scene; repository vẫn hoạt động. | A đóng khiến B mất dữ liệu hoặc sync bị cancel. |
| Scene disconnect rồi hệ thống connect lại. | Root view được tạo mới; state nhỏ được khôi phục khi có, fallback hợp lý. | App cố present trên window cũ hoặc crash vì reference hết hạn. |
| Hai cửa sổ sửa cùng ghi chú. | Transaction xử lý expected revision; giữ draft xung đột. | Last-write-wins âm thầm làm mất dữ liệu. |
| Gửi hai deep link liên tiếp đến cùng ID. | Router/idempotency hạn chế trình chỉnh sửa trùng khi không mong muốn. | Duplicate editor và thao tác lặp. |
| Cửa sổ thay đổi kích thước khi nhập liệu. | UI theo container/size class; form vẫn hoạt động và không mất draft. | Điều khiển bị che, layout giả định full-screen. |
| Scene đóng trong khi picker/camera đang mở. | Callback không truy cập presenter cũ, resource được dọn. | Leak, lỗi permission, dữ liệu ảnh vào nhầm ghi chú. |
| Mất mạng, token hết hạn, app bị suspend. | Pending queue bền vững; auth/retry có kiểm soát. | Mất bản ghi hoặc vòng retry vô hạn. |
| Khôi phục app từ trạng thái đã bị hệ thống kết thúc. | Đọc dữ liệu disk, định danh document, không phụ thuộc object trong RAM. | Cửa sổ trắng/mất dữ liệu đã lưu. |
| Có màn hình ngoài/Stage Manager nếu hỗ trợ. | Cửa sổ hoạt động khi chuyển màn hình và co/giãn. | Hiện alert sai màn hình, lấy kích thước `UIScreen.main` cho mọi window. |

### 14.2. Phân tầng kiểm thử

- **Unit test:** actor/repository compare-and-save, state holder từng scene, router quyết định mở/tái sử dụng, validate deep link và chính sách auth.
- **Integration test:** database transaction/migration, cập nhật từ hai context, pending queue, retry với server giả và xử lý tệp.
- **SwiftUI/UIKit UI test:** mở workspace, thay chọn ghi chú, tương tác màn hình, bảo toàn editor state, back/close và một số đường scene theo API test hỗ trợ.
- **Thử trên iPad thực:** chế độ cửa sổ tương thích với phiên bản iPadOS, chuyển app, kết nối/ngắt màn hình, bàn phím, pointer, picker/camera và điều kiện OS thật.
- **Release validation:** cấu hình scene manifest, deployment target, availability, entitlement, Info.plist, dữ liệu riêng tư và hành vi khi nâng cấp.

Không phải mọi thao tác quản lý cửa sổ của hệ điều hành đều dễ tái tạo bằng UI test tự động. Với những tương tác không có API automation ổn định, **quy trình thử thủ công có checklist và ghi bằng chứng** là bổ sung hợp lý, không nên tuyên bố “đã được tự động kiểm thử” khi thực tế chưa làm được.

### 14.3. Ví dụ unit test actor xử lý xung đột

~~~swift
import XCTest

final class MultiWindowWriteTests: XCTestCase {
    func testSecondSaveWithStaleRevisionConflicts() async {
        let store = InMemoryNoteStore()
        await store.seed(
            NoteRecord(id: "N-101", text: "Bản đầu", revision: 4)
        )

        let first = await store.save(
            id: "N-101",
            text: "Cửa sổ B",
            expectedRevision: 4
        )
        let second = await store.save(
            id: "N-101",
            text: "Cửa sổ A",
            expectedRevision: 4
        )

        if case .saved(let revision) = first {
            XCTAssertEqual(revision, 5)
        } else {
            XCTFail("Lần lưu đầu phải thành công")
        }

        if case .conflict(let latest) = second {
            XCTAssertEqual(latest.text, "Cửa sổ B")
        } else {
            XCTFail("Lần lưu dựa trên revision cũ phải xung đột")
        }
    }
}
~~~

Test này giả lập **thứ tự lưu** theo một repository in-memory. Nó không thay thế integration test Core Data/SwiftData hoặc kiểm thử việc hai scene nhận thay đổi từ database thật. Với chính sách merge phức tạp, bổ sung test hai task gửi yêu cầu gần đồng thời, thử process recreation và mô phỏng server trả conflict.

## 15. Những lỗi thường gặp khi thêm multiwindow

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Đặt `selectedNoteID`, filter và navigation path trong singleton. | Cửa sổ A thay selection của B. | Tạo state holder **mỗi scene**. |
| Mỗi cửa sổ tạo database riêng không nhất quán. | Các bản sao dữ liệu không nhận thay đổi hoặc cạnh tranh ghi. | Nguồn persistence có thẩm quyền, context/isolation và merge policy rõ. |
| Dùng session identifier làm document ID. | Không khôi phục đúng tài liệu và deep link không ổn định. | ID nghiệp vụ độc lập với UI session. |
| Dùng `UIApplication.shared.windows.first` để present UI. | Hiển thị alert/picker sai cửa sổ. | Sử dụng presenter/controller thuộc scene phát sinh action. |
| Coi `sceneDidDisconnect` là người dùng đã xóa tài liệu. | Dữ liệu bị xóa không chủ đích. | Cleanup UI khác với delete nghiệp vụ và discard session. |
| Hủy shared service khi một scene background. | Scene khác mất sync/request đang hoạt động. | Phân chia owner scene và owner app; chỉ hủy khi đúng phạm vi. |
| Tin `@SceneStorage` thay thế database. | Mất nội dung quan trọng sau crash/restore. | Autosave và lưu bền vững với transaction. |
| Giữ `UIWindow` hoặc `UIViewController` trong actor/service shared. | Leak, gọi UI đã disconnect, actor isolation sai. | Chỉ giữ ID/domain state ở shared layer; UI lifecycle riêng. |
| Đọc/ghi cùng record không có kiểm tra revision. | Last-write-wins làm mất dữ liệu. | Compare-and-save nguyên tử và xử lý conflict. |
| Đưa token phiên vào `NSUserActivity`/SceneStorage/URL. | Rò bí mật hoặc nhầm tài khoản. | Keychain và auth service; deep link chỉ dùng ID đã validate. |
| Dùng `BGTaskScheduler` như cron đúng thời điểm. | Tác vụ không chạy theo cam kết. | Pending queue, trigger phù hợp, retry và khả năng chạy nền được OS hỗ trợ. |
| Giả định iPad có cửa sổ luôn rộng/full-screen. | Tràn UI khi resize, Stage Manager hoặc màn hình ngoài. | Bố cục theo container, kiểm thử cửa sổ hẹp và accessibility. |
| Không kiểm tra `supportsMultipleWindows`/OS availability. | Button không hoạt động hoặc lỗi trên thiết bị không hỗ trợ. | Feature detection và fallback điều hướng thường. |
| Chỉ thử một cửa sổ trong simulator. | Không tìm thấy xung đột ghi, lỗi ownership và state restoration. | Test hai scene, hai editor, close/reconnect, thiết bị thực. |

## 16. Checklist triển khai nhiều scene có kiểm soát

Trước khi gửi Pull Request hoặc phát hành, nhóm cần xác nhận:

- [ ] Tính năng nhiều cửa sổ có yêu cầu sản phẩm rõ: nhiều workspace, document riêng hay chỉ cần giao diện iPad thích ứng.
- [ ] Đã xác định thiết bị, phiên bản iOS/iPadOS, availability và cấu hình multiple scenes cần hỗ trợ.
- [ ] `WindowGroup`/`UISceneConfiguration` được khai báo đúng; không mặc định project SwiftUI và UIKit có cấu hình giống nhau.
- [ ] Nút mở thêm cửa sổ kiểm tra `supportsMultipleWindows` hoặc khả năng tương đương; có fallback khi không hỗ trợ.
- [ ] Mỗi scene có selection, filter, sheet, navigation path và state editor riêng.
- [ ] Dữ liệu nghiệp vụ dùng chung có nguồn có thẩm quyền; không lưu trong biến global UI state.
- [ ] Scene session ID và document ID được phân biệt; deep link dùng ID nghiệp vụ được validate.
- [ ] Router xác định mở/tái sử dụng cửa sổ theo chính sách rõ, không chọn đại window đầu tiên.
- [ ] Từng scene chỉ giải phóng UI resource do nó sở hữu; không dừng shared repository/auth khi một scene ngắt kết nối.
- [ ] Có cơ chế autosave/draft bền vững cho nội dung quan trọng; không trông chờ duy nhất vào callback background/disconnect.
- [ ] Việc khôi phục scene dùng trạng thái nhỏ khi thích hợp, và luôn đọc lại nội dung từ repository.
- [ ] Có quy tắc ghi đồng thời, compare-and-save hoặc merge phù hợp; transaction thực sự nguyên tử.
- [ ] Swift concurrency, MainActor, Sendable và Core Data/SwiftData context isolation được xử lý đúng.
- [ ] Background work tuân thủ API của OS, có pending queue/retry/idempotency và xử lý token hết hạn.
- [ ] Picker/camera/permission được thực thi theo đúng presenter của scene; callback không giữ view đã đóng.
- [ ] UI hỗ trợ thu hẹp cửa sổ, Dynamic Type, VoiceOver và bàn phím/con trỏ theo phạm vi sản phẩm.
- [ ] Đã thử hai scene mở cùng note, thay phiên foreground, đóng một scene, connect lại và process recreation.
- [ ] Đã kiểm tra bản release, migration, Info.plist, signing, entitlement, privacy và OS deployment target.

## 17. Bài tập vận dụng

**Bối cảnh:** đội mobile viết ứng dụng **Nhật ký kiểm tra hiện trường** bằng SwiftUI, lưu dữ liệu offline và đồng bộ khi mạng trở lại. Trên iPad, người dùng muốn mở hai cửa sổ song song: một cửa sổ xem danh sách phiếu, một cửa sổ sửa chi tiết. Đội hiện có một `@StateObject AppStore` tạo ở cấp `App`, chứa `selectedReportID` và một mảng `reports` mutable. Mọi cửa sổ được truyền cùng AppStore.

**Nhiệm vụ:** phác thảo phương án thay đổi để có nhiều cửa sổ an toàn, không cần viết trọn ứng dụng.

1. Chỉ ra hai rủi ro của việc giữ `selectedReportID` và `reports` trong cùng AppStore cho mọi cửa sổ.
2. Xác định phần nào thuộc `WorkspaceState` per scene và phần nào thuộc shared repository.
3. Chọn cơ chế hỗ trợ mở cửa sổ khi được nền tảng cho phép, và cơ chế fallback trên thiết bị không hỗ trợ.
4. Thiết kế kết quả lưu khi hai cửa sổ cùng sửa phiếu dựa trên cùng revision.
5. Nêu dữ liệu nào cần ghi xuống disk trước khi UI báo “Đã lưu”.
6. Đề xuất ít nhất sáu test cases bao gồm resize, active/background, close, deep link, race và network loss.

### Một phương án để tự đối chiếu

App composition root có thể sở hữu `ReportsRepository`, `AuthService` và `SyncService`. Mỗi `WindowGroup` tạo một `WorkspaceState` riêng với selected ID, filter và draft đang hiển thị. Repository đọc/ghi từ database bền vững, có transaction compare-and-save và phát snapshot cập nhật cho các scene. UI mở cửa sổ bằng API phù hợp khi available, nếu không điều hướng trong cùng scene. Khi hai cửa sổ gửi expected revision giống nhau, một bản ghi được chấp nhận còn request dùng revision cũ nhận conflict; nội dung đang nhập của bên thất bại **không bị bỏ**.

Trước khi báo đã lưu, repository phải hoàn tất việc ghi bản ghi/draft theo quy tắc sản phẩm, bao gồm trạng thái `pendingSync`. Việc upload lên server có thể diễn ra sau; trạng thái “Lưu trên thiết bị” khác “Đã đồng bộ”. Các bài test cần thử tạo hai scene, chọn hai phiếu khác nhau, cùng sửa một phiếu, đóng một scene khi scene kia còn active, khôi phục sau process death, liên kết mở phiếu không tồn tại và mạng mất trong lúc upload.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Phân biệt `UISceneSession`, `UIWindowScene` và `UIWindow`. Vì sao không nên dùng `session.persistentIdentifier` làm ID tài liệu?

**Câu 2.** Một ứng dụng đã dùng SwiftUI `WindowGroup`. Có thể kết luận mọi iPhone và iPad đều mở được hai cửa sổ cùng lúc không? Cần kiểm tra gì?

**Câu 3.** Cửa sổ A chuyển sang background nhưng B vẫn active. Tại sao `sharedSyncService.cancelAll()` trong callback của A có thể sai?

**Câu 4.** Một đội giữ `selectedNoteID` trong shared `@StateObject` ở cấp `App`, rồi inject vào mọi WindowGroup. Điều gì xảy ra khi người dùng chọn note khác trong B?

**Câu 5.** Khi `sceneDidDisconnect` được gọi, có thể xem đó là yêu cầu xóa ghi chú hoặc kết thúc vĩnh viễn mọi thông tin về scene không?

**Câu 6.** Hai scene cùng sửa `N-101` từ revision `4`. B lưu trước thành `5`, A lưu sau với expected revision `4`. Kết quả cần có là gì và vì sao actor in-memory chỉ giải quyết một phần vấn đề?

**Câu 7.** Có nên lưu toàn bộ bản nháp lớn, access token và hàng đợi sync trong `@SceneStorage` hoặc `NSUserActivity` để hỗ trợ restoration không?

**Câu 8.** Một universal link dẫn tới ghi chú chỉ có trong tài khoản của người dùng khác. Router nên xử lý bước nào trước khi tạo editor?

**Câu 9.** Trong SwiftUI, tại sao `.task { await uploadAllPending() }` trong view không phải cách bảo đảm upload tiếp tục sau khi người dùng đóng cửa sổ?

**Câu 10.** Một nhóm chỉ test multiwindow khi hai cửa sổ luôn full-screen và không bao giờ đóng/reconnect. Những lỗi nghiêm trọng nào có thể bị bỏ sót?

### Gợi ý tự đối chiếu

1. Session là phiên scene do hệ thống quản lý; `UIWindowScene` là scene giao diện kết nối với hệ thống; `UIWindow` là cửa sổ chứa view hierarchy. Document ID phải thuộc domain để dùng qua nhiều phiên và deep link.
2. Không. Khả năng phụ thuộc platform/OS và cấu hình multiple scenes. Cần kiểm tra availability, `supportsMultipleWindows`, manifest và thiết bị mục tiêu; có fallback.
3. Vì A chỉ sở hữu UI resource của A; sync service có thể phục vụ B hoặc nghiệp vụ chung. Dọn theo owner, không hủy tất cả.
4. Hai cửa sổ cùng đọc/ghi một selected ID nên B có thể làm A đổi điều hướng ngoài ý muốn. Cần state per-scene và repository shared.
5. Không. Disconnect có thể do hệ điều hành quản lý tài nguyên; việc loại bỏ session và xóa dữ liệu nghiệp vụ là các thao tác khác nhau.
6. B thành công, A nhận conflict và giữ draft. Actor in-memory kiểm soát đồng thời trong tiến trình, chưa có persistence/transaction database, server sync và phục hồi sau process death.
7. Không. SceneStorage/activity chỉ nên giữ trạng thái nhỏ không nhạy cảm; dữ liệu nghiệp vụ ở database, credential runtime ở Keychain theo thiết kế bảo mật.
8. Parse/validate định danh, kiểm tra tài khoản và quyền truy cập; chỉ điều hướng và tải dữ liệu sau khi xác thực/ủy quyền. Không xem ID trong URL là quyền.
9. `.task` gắn với vòng đời view; khi view mất, task có thể bị hủy. Cần pending queue bền vững và background transfer/task API phù hợp.
10. Có thể bỏ sót state chia sẻ sai, lost update, callback tới view đã đóng, lỗi deep link, khôi phục scene thất bại, lỗi resize, memory leak và tác vụ nền hủy nhầm.

## 19. Tài liệu kỹ thuật tham khảo

- [Apple Developer — Scenes (SwiftUI)](https://developer.apple.com/documentation/swiftui/scene)
- [Apple Developer — WindowGroup](https://developer.apple.com/documentation/swiftui/windowgroup)
- [Apple Developer — ScenePhase](https://developer.apple.com/documentation/swiftui/scenephase)
- [Apple Developer — SceneStorage](https://developer.apple.com/documentation/swiftui/scenestorage)
- [Apple Developer — supportsMultipleWindows](https://developer.apple.com/documentation/swiftui/environmentvalues/supportsmultiplewindows)
- [Apple Developer — openWindow](https://developer.apple.com/documentation/swiftui/environmentvalues/openwindow)
- [Apple Developer — UIScene](https://developer.apple.com/documentation/uikit/uiscene)
- [Apple Developer — UIWindowScene](https://developer.apple.com/documentation/uikit/uiwindowscene)
- [Apple Developer — UISceneSession](https://developer.apple.com/documentation/uikit/uiscenesession)
- [Apple Developer — Supporting multiple windows on iPad](https://developer.apple.com/documentation/uikit/supporting-multiple-windows-on-ipad)
- [Apple Developer — State restoration](https://developer.apple.com/documentation/uikit/restoring-your-app-s-state)
- [Apple Developer — Background Tasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession)
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata)
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata)
- [Apple Developer — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency)
- [Apple Developer — Xcode testing](https://developer.apple.com/documentation/xcode/testing-your-apps-in-xcode)

**Lưu ý áp dụng:** các API mở cửa sổ, scene restoration, SwiftUI lifecycle và background processing có điều kiện availability khác nhau giữa phiên bản iOS/iPadOS và công cụ Xcode. Các đoạn code là **mẫu giảng dạy** và có thể lược bỏ import, manifest, dependency injection, error handling hoặc các thủ tục bảo mật cần thiết. Trước khi áp dụng vào bản phát hành, kiểm tra documentation tương ứng phiên bản SDK/OS, kiểm thử trên iPhone/iPad mục tiêu, và xem xét sự thay đổi của hệ thống windowing theo phiên bản iPadOS.

**Kết luận:** xử lý nhiều scene không chỉ là bật một cờ và gọi lệnh “mở cửa sổ”. Kiến trúc cần tách **state giao diện theo từng scene** khỏi **nguồn dữ liệu và dịch vụ dùng chung**, phân biệt disconnect với xóa dữ liệu, khôi phục bằng document ID thay vì giữ object UI cũ, và giải quyết ghi đồng thời bằng transaction/quy tắc xung đột rõ ràng. Công việc nền không phụ thuộc sự tồn tại của cửa sổ; nó tuân theo API và giới hạn iOS/iPadOS. Khi các ranh giới được kiểm thử với hai cửa sổ, deep link, process recreation và dữ liệu offline, ứng dụng có thể mở rộng trải nghiệm đa nhiệm mà vẫn bảo vệ dữ liệu người dùng.
