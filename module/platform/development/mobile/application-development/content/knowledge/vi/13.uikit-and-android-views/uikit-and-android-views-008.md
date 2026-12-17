# Tích hợp SwiftUI với UIKit theo ranh giới rõ ràng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của `UIHostingController`, `UIViewRepresentable` và `UIViewControllerRepresentable` khi tích hợp hai hệ giao diện iOS.
2. Chỉ ra ai **sở hữu giao diện, trạng thái, điều hướng, tác vụ, delegate và tài nguyên SDK** tại mỗi ranh giới.
3. Xây dựng ví dụ đưa màn hình SwiftUI vào ứng dụng UIKit và đưa thành phần UIKit vào màn hình SwiftUI, truyền dữ liệu hai chiều qua một hợp đồng rõ ràng.
4. Phòng tránh cập nhật vòng lặp, rò rỉ bộ nhớ, callback cũ, khởi tạo SDK nhiều lần, lỗi vòng đời khi scene chuyển nền và lỗi cấp quyền trên thiết bị thật.
5. Lựa chọn cách chuyển đổi từng phần từ UIKit sang SwiftUI, kiểm thử các ranh giới trên iPhone/iPad, bản Release và tình huống ngoại tuyến.

Trong **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng di động cần được thiết kế, kiểm thử và phát hành trên Android/iOS; thường kết nối SDK gốc, vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền. Trên iOS, một dự án UIKit nhiều năm có thể muốn bổ sung màn hình SwiftUI, trong khi một ứng dụng SwiftUI mới vẫn phải nhúng SDK camera, bản đồ, biểu mẫu hoặc bộ quét có API UIKit. Kết hợp hai hệ giao diện là lựa chọn hợp lệ, nhưng chỉ hiệu quả khi **ranh giới trách nhiệm được thiết kế có chủ đích**.

**Thông điệp chính:** đừng hỏi “UIKit hay SwiftUI sở hữu cả ứng dụng?”. Hãy xác định **phần nào được biểu diễn bằng SwiftUI, phần nào do UIKit quản lý, dữ liệu đến từ đâu, ai nhận sự kiện và ai dọn tài nguyên**. Bridge chỉ là cầu nối giao diện, không nên trở thành một tầng nghiệp vụ thứ hai.

## 1. Hai chiều tích hợp cần phân biệt

### 1.1. UIKit hiển thị nội dung SwiftUI

`UIHostingController<Content: View>` là một `UIViewController` dùng **một cây SwiftUI** làm nội dung. Nó có thể:

- Được `UINavigationController` push như một màn hình UIKit.
- Được present dưới dạng modal.
- Được thêm làm **child view controller** vào một container UIKit đã có.

Ví dụ: ứng dụng kiểm kê đang dùng `UINavigationController` và muốn tạo màn hình “Phiếu chờ đồng bộ” bằng SwiftUI. Coordinator UIKit hiện tại vẫn điều hướng; SwiftUI nhận dữ liệu/state để render và phát sự kiện “Mở phiếu”.

### 1.2. SwiftUI hiển thị thành phần UIKit

SwiftUI cung cấp hai giao thức:

| API | Kết nối với | Trường hợp dùng |
| --- | --- | --- |
| `UIViewRepresentable` | Một `UIView` | `UITextField` có delegate chuyên biệt, một native view của SDK, preview view hoặc control riêng. |
| `UIViewControllerRepresentable` | Một `UIViewController` | Bộ chọn tài liệu/ảnh dạng controller, SDK quét mã, controller trình duyệt hoặc flow UIKit cũ. |

Hai giao thức có các phương thức **tạo**, **cập nhật**, **phối hợp callback** và **tháo dỡ**. Các lệnh tạo/cập nhật không tương đương với `onAppear` của SwiftUI hay `viewDidAppear` của UIKit. Một bridge có thể được update nhiều lần mà view/controller bên trong vẫn là cùng một đối tượng.

### 1.3. Bức tranh tổng quát

```mermaid
flowchart TD
    A["UIKit app + UINavigationController"] --> B["UIHostingController"]
    B --> C["SwiftUI View"]
    D["SwiftUI App + View"] --> E{"Thành phần gốc cần dùng"}
    E --> F["UIViewRepresentable"]
    E --> G["UIViewControllerRepresentable"]
    F --> H["UIView / delegate"]
    G --> I["UIViewController / SDK"]
    C --> J["Presentation state / use case"]
    H --> J
    I --> J
    J --> K["Repository + offline storage"]
    K --> L["Networking / sync"]
```

Sơ đồ mô tả hai hướng bridge khác nhau, không có nghĩa ứng dụng phải đồng thời sử dụng cả `UIHostingController` và hai loại Representable. Chỉ xây phần bridge thật sự có nhu cầu.

## 2. Ranh giới rõ ràng là ranh giới nào?

Một phần tích hợp tốt có **hợp đồng đầu vào, sự kiện đầu ra, owner và cách dọn dẹp**. Ví dụ màn hình quét mã:

| Hợp đồng | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| **Đầu vào** | View/component cần nhận tham số gì? | Chế độ quét, mã đơn đang được xử lý, có được phép bắt đầu capture không. |
| **Đầu ra** | Kết quả hoặc lỗi được trả như thế nào? | Callback trả mã đã quét hoặc người dùng hủy. |
| **Owner của state** | Ai lưu trạng thái hiển thị và trạng thái nghiệp vụ? | SwiftUI state giữ sheet đang mở; repository giữ phiếu và tình trạng đồng bộ. |
| **Owner của navigation** | Ai push/present/dismiss? | UIKit coordinator **hoặc** SwiftUI route state, không cùng thao tác hai lần. |
| **Owner của tài nguyên** | Ai bắt đầu/dừng camera, observer và task? | UIKit scanner controller/SDK adapter, với lệnh start/stop được kiểm soát. |
| **Vòng đời** | Khi nào tạo, cập nhật, tạm dừng, hủy? | Representable tạo controller; adapter dừng capture khi view biến mất/scene inactive. |
| **Bảo mật** | Ai xin quyền và xác thực kết quả? | API hệ thống cho quyền camera; use case xác minh người dùng có quyền sửa phiếu. |

**Nguyên tắc một nguồn sự thật:** một mã phiếu có thể được truyền **qua bridge** dưới dạng ID hoặc DTO nhỏ, nhưng nội dung phiếu và hàng đợi đồng bộ nên nằm trong repository/database. Không để UIKit view giữ một bản phiếu và SwiftUI view giữ một bản khác rồi coi cả hai là dữ liệu chính thức.

### 2.1. Tách presentation khỏi platform SDK

Kiến trúc gợi ý:

```mermaid
flowchart LR
    U["SwiftUI / UIKit UI"] --> P["Presentation model"]
    P --> Q["Use case + validation"]
    Q --> R["Repository"]
    P --> S["SDK adapter interface"]
    S --> N["UIKit native SDK"]
    N -->|Kết quả hoặc lỗi| S
    S -->|Sự kiện đã chuẩn hóa| P
    R --> D["Local DB / files / outbox"]
```

Một adapter giúp các màn hình không cần biết tên mọi delegate SDK; ứng dụng có thể thay SDK thật bằng test double. Với màn hình đơn giản, có thể gộp một số lớp, nhưng vẫn phải rõ **tác động phụ nằm ở đâu**.

## 3. Khi nào nên dùng UIKit, SwiftUI hoặc kết hợp?

| Bối cảnh | Hướng cân nhắc | Lý do |
| --- | --- | --- |
| Ứng dụng UIKit ổn định, cần bổ sung một feature mới | `UIHostingController` cho feature SwiftUI | Giữ hệ navigation, signing và SDK đã chạy ổn. |
| App SwiftUI nhưng SDK chỉ cung cấp `UIView` | `UIViewRepresentable` | Không cần viết lại control native. |
| App SwiftUI nhưng SDK chỉ cung cấp `UIViewController` | `UIViewControllerRepresentable` | Duy trì lifecycle/delegate/presentation của controller. |
| Màn hình hoàn toàn SwiftUI và không có dependency UIKit riêng | Dùng SwiftUI trực tiếp | Tránh bridge vô ích. |
| Phải hỗ trợ iOS cũ hoặc dùng API UIKit có hành vi chuyên biệt | Kiểm tra deployment target, giữ UIKit ở phần cần thiết | API SwiftUI cụ thể có giới hạn phiên bản; không đánh đổi tương thích tùy tiện. |
| Dự án dùng Flutter, React Native hoặc Kotlin Multiplatform | Bridge native theo framework gốc và yêu cầu SDK | Không nhầm wrapper của framework đa nền tảng với SwiftUI Representable. |

Tích hợp **không bắt buộc** tiến tới “viết lại toàn bộ bằng SwiftUI”. Một chiến lược từng phần có thể là kiến trúc dài hạn hợp lý nếu ranh giới được kiểm thử và bảo trì tốt.

## 4. Đưa SwiftUI vào luồng UIKit bằng UIHostingController

### 4.1. Dùng như một màn hình trong UINavigationController

Giả sử dự án đã có một ứng dụng UIKit. Để tránh các phụ thuộc không cần thiết, ví dụ này truyền vào một **đối tượng hiển thị có ID**, và một closure trả sự kiện chọn phiếu.

```swift
import UIKit
import SwiftUI

struct PendingDocument: Identifiable {
    let id: Int
    let title: String
}

struct PendingDocumentsView: View {
    let documents: [PendingDocument]
    let onSelect: (Int) -> Void

    var body: some View {
        List(documents) { document in
            Button {
                onSelect(document.id)
            } label: {
                Text(document.title)
            }
        }
        .navigationTitle("Phiếu chờ đồng bộ")
    }
}

final class DocumentsCoordinator {
    weak var navigationController: UINavigationController?

    init(navigationController: UINavigationController) {
        self.navigationController = navigationController
    }

    func showPendingDocuments(_ items: [PendingDocument]) {
        let screen = PendingDocumentsView(
            documents: items,
            onSelect: { [weak self] documentId in
                self?.showDocument(id: documentId)
            }
        )
        let host = UIHostingController(rootView: screen)
        navigationController?.pushViewController(host, animated: true)
    }

    private func showDocument(id: Int) {
        // Ví dụ: tạo UIViewController chi tiết nhận ID và repository.
        // Không tìm kiếm "cửa sổ đầu tiên" để điều hướng.
    }
}
```

**Điều kiện ví dụ:** `UINavigationController` phải thật sự tồn tại, coordinator phải có owner đủ lâu (ví dụ app/scene coordinator), và dữ liệu `items` đã được lấy từ repository hoặc presentation model. Không tạo `DocumentsCoordinator` làm biến tạm rồi bỏ ngay, vì closure chỉ giữ tham chiếu `weak`; lúc đó callback chọn phiếu có thể không làm gì.

**Ranh giới đã chọn:** UIKit coordinator **sở hữu navigation stack**; SwiftUI chỉ render danh sách và phát sự kiện `onSelect(id)`. Không đặt thêm `NavigationStack` để push cùng màn hình chi tiết nếu UIKit đang chủ trì điều hướng; có thể dùng `.navigationTitle` vì hosting controller đã nằm trong navigation controller.

### 4.2. Dữ liệu thay đổi sau khi đã push thì sao?

Nếu truyền **một mảng hằng** vào SwiftUI, màn hình chỉ phản ánh snapshot ở thời điểm tạo. Đối với dữ liệu offline thay đổi trong khi màn hình đang mở, cần dùng:

- Một model quan sát được truyền vào SwiftUI (ví dụ `@ObservedObject` khi owner ở UIKit).
- Một repository phát thay đổi và được view model chuyển thành trạng thái hiển thị.
- Hoặc cập nhật `hostingController.rootView` theo hợp đồng rõ ràng nếu trường hợp đơn giản và không làm mất identity/state ngoài ý muốn.

Đừng “giải quyết” bằng cách push một `UIHostingController` mới mỗi lần DB thay đổi. Điều đó tạo nhiều màn hình giống nhau, phá back stack và thường làm sinh observer thừa.

### 4.3. Nhúng SwiftUI thành child của một UIViewController

Khi UIKit muốn giữ header/footer hoặc view bên cạnh một vùng SwiftUI, dùng **view controller containment**:

```swift
import SwiftUI
import UIKit

final class DashboardContainerViewController: UIViewController {
    private var hostingController: UIHostingController<Text>?

    override func viewDidLoad() {
        super.viewDidLoad()

        let host = UIHostingController(
            rootView: Text("Phiếu chờ đồng bộ")
        )
        addChild(host)

        let hostedView = host.view!
        hostedView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(hostedView)

        NSLayoutConstraint.activate([
            hostedView.leadingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.leadingAnchor
            ),
            hostedView.trailingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.trailingAnchor
            ),
            hostedView.topAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.topAnchor
            ),
            hostedView.bottomAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.bottomAnchor
            )
        ])

        host.didMove(toParent: self)
        hostingController = host
    }

    func removeHostedContent() {
        guard let host = hostingController else { return }
        host.willMove(toParent: nil)
        host.view.removeFromSuperview()
        host.removeFromParent()
        hostingController = nil
    }
}
```

Đây là ví dụ **containment**, không phải một màn hình đầy đủ; đoạn `Text` chỉ để minh họa. Cặp `addChild/didMove` và `willMove/removeFromParent` quan trọng cho vòng đời controller. Khi triển khai thật, tránh ép unwrap nếu cấu trúc có thể thất bại; code trên giả định hosting view được tạo thành công trong môi trường UIKit thông thường.

Không thêm `host.view` vào hierarchy rồi bỏ qua containment: UI có thể hiển thị nhưng các callback và quy tắc owner của view controller sẽ không được đảm bảo đúng.

## 5. Đưa một UIView vào SwiftUI bằng UIViewRepresentable

Khi muốn dùng một `UITextField` UIKit có delegate hoặc hành vi đầu vào đặc biệt trong màn hình SwiftUI, có thể xây wrapper nhỏ. Ví dụ dưới cho phép **SwiftUI sở hữu chuỗi văn bản**, còn UIKit xử lý việc nhập.

### 5.1. Wrapper có cập nhật hai chiều

```swift
import SwiftUI
import UIKit

struct UIKitDocumentCodeField: UIViewRepresentable {
    @Binding var code: String

    func makeCoordinator() -> Coordinator {
        Coordinator(code: $code)
    }

    func makeUIView(context: Context) -> UITextField {
        let field = UITextField(frame: .zero)
        field.borderStyle = .roundedRect
        field.placeholder = "Mã phiếu"
        field.autocorrectionType = .no
        field.autocapitalizationType = .allCharacters
        field.delegate = context.coordinator
        field.addTarget(
            context.coordinator,
            action: #selector(Coordinator.textDidChange(_:)),
            for: .editingChanged
        )
        return field
    }

    func updateUIView(_ uiView: UITextField, context: Context) {
        if uiView.text != code {
            uiView.text = code
        }
    }

    final class Coordinator: NSObject, UITextFieldDelegate {
        private var code: Binding<String>

        init(code: Binding<String>) {
            self.code = code
        }

        @objc func textDidChange(_ sender: UITextField) {
            let newCode = sender.text ?? ""
            if code.wrappedValue != newCode {
                code.wrappedValue = newCode
            }
        }
    }
}
```

Sử dụng wrapper:

```swift
import SwiftUI

struct EditDocumentCodeScreen: View {
    @State private var code = ""

    var body: some View {
        VStack(spacing: 12) {
            UIKitDocumentCodeField(code: $code)
            Text("Mã đang nhập: \(code)")
        }
        .padding()
    }
}
```

**Vì sao có kiểm tra `uiView.text != code`?** SwiftUI có thể gọi `updateUIView` nhiều lần do thay đổi state/environment. Nếu mỗi lần update đều gán chuỗi mới vô điều kiện, con trỏ nhập có thể nhảy, sự kiện bàn phím/selection bị ảnh hưởng và delegate có thể tạo vòng phản hồi với state.

Ví dụ dùng chữ placeholder cố định cho dễ hiểu; ứng dụng thật nên đưa nó vào localization resources và hỗ trợ Dynamic Type, VoiceOver/accessibility label và các trường hợp nhập Unicode. Một trường nhập có kiểm tra mã kho còn cần validation ở tầng nghiệp vụ trước khi lưu.

### 5.2. Bốn phương thức cần nhớ

| Phương thức | Trách nhiệm | Quy tắc an toàn |
| --- | --- | --- |
| `makeCoordinator()` | Tạo đối tượng phối hợp callback từ UIKit về SwiftUI. | Chỉ chứa logic adapter, không tự biến thành repository toàn cục. |
| `makeUIView(context:)` | Tạo và cấu hình lần đầu UIKit view cho identity của wrapper. | Gắn delegate/target đúng cách, tránh khởi chạy tác vụ không cần thiết. |
| `updateUIView(_:context:)` | Đồng bộ state SwiftUI mới sang UIKit. | **Idempotent**; chỉ thay giá trị thực sự đổi; không tự phát lệnh lưu/mạng. |
| `dismantleUIView(_:coordinator:)` | Cơ hội dọn view và kết nối khi bridge bị tháo. | Gỡ observer/target và hủy tài nguyên cần thiết; không coi là callback đảm bảo trước process death. |

**Không nên đặt mọi side effect vào `updateUIView`.** Sự thay đổi màu, Dynamic Type hoặc một state UI bất kỳ có thể làm phương thức này chạy lại mà không có hành động nghiệp vụ mới.

## 6. Đưa UIViewController/SDK vào SwiftUI

`UIViewControllerRepresentable` thích hợp khi thành phần native vốn là một **controller** và có vòng đời hoặc cách trình bày riêng. Việc dùng controller không bắt buộc SwiftUI phải viết lại toàn bộ luồng SDK.

### 6.1. Ví dụ đơn giản: SFSafariViewController

```swift
import SwiftUI
import SafariServices

struct InAppWebPage: UIViewControllerRepresentable {
    let url: URL

    func makeUIViewController(
        context: Context
    ) -> SFSafariViewController {
        SFSafariViewController(url: url)
    }

    func updateUIViewController(
        _ controller: SFSafariViewController,
        context: Context
    ) {
        // Không có state thay đổi cần áp dụng trong ví dụ này.
    }
}
```

Có thể present:

```swift
struct HelpScreen: View {
    @State private var showHelp = false

    var body: some View {
        Button("Mở trợ giúp") {
            showHelp = true
        }
        .sheet(isPresented: $showHelp) {
            InAppWebPage(
                url: URL(string: "https://developer.apple.com")!
            )
        }
    }
}
```

`URL(string:...)!` trong ví dụ là URL HTTPS cố định, đã biết; ứng dụng thực tế phải kiểm tra tính hợp lệ của URL nhận từ cấu hình/người dùng và không ép unwrap dữ liệu không tin cậy. `SFSafariViewController` không phải một WebView tùy ý để chèn JavaScript hay quản lý cookie theo cách của `WKWebView`. Hãy chọn API theo nhu cầu.

### 6.2. SDK có delegate: dùng Coordinator làm cầu nối

Giả sử SDK quét mã cung cấp một controller `ScannerViewController` và delegate `ScannerDelegate`. **Các tên trong ví dụ sau là giao diện giả định** để minh họa pattern; đội triển khai phải thay bằng API thật của SDK đang sử dụng.

```swift
import SwiftUI
import UIKit

// Hợp đồng giả định do ứng dụng/adapter định nghĩa.
protocol ScannerDelegate: AnyObject {
    func scannerDidRead(code: String)
}

class ScannerViewController: UIViewController {
    weak var delegate: ScannerDelegate?

    func stopCapture() {
        // Adapter thật: dừng AVCaptureSession/SDK và hủy observer.
    }
}

struct ScannerBridge: UIViewControllerRepresentable {
    @Binding var resultCode: String?

    func makeCoordinator() -> Coordinator {
        Coordinator(resultCode: $resultCode)
    }

    func makeUIViewController(context: Context)
        -> ScannerViewController {
        let scanner = ScannerViewController()
        scanner.delegate = context.coordinator
        return scanner
    }

    func updateUIViewController(
        _ controller: ScannerViewController,
        context: Context
    ) {
        // Chỉ đồng bộ những đầu vào cấu hình bị thay đổi.
        // Không startCapture() vô điều kiện mỗi lần update.
    }

    static func dismantleUIViewController(
        _ controller: ScannerViewController,
        coordinator: Coordinator
    ) {
        controller.stopCapture()
        controller.delegate = nil
    }

    final class Coordinator: NSObject, ScannerDelegate {
        let resultCode: Binding<String?>

        init(resultCode: Binding<String?>) {
            self.resultCode = resultCode
        }

        func scannerDidRead(code: String) {
            // Hợp đồng SDK phải bảo đảm callback trên main thread,
            // hoặc adapter phải chuyển sang MainActor trước khi ghi binding.
            resultCode.wrappedValue = code
        }
    }
}
```

Ví dụ **không có logic khởi chạy camera thực tế** nên chưa phải màn hình quét chạy được; mục tiêu là hợp đồng `make/update/dismantle` và delegate. Nếu SDK gọi delegate từ background queue, không cập nhật `Binding` trực tiếp ở đó: đưa sự kiện về main actor/main queue thích hợp rồi mới đổi state. Với Swift Concurrency, kiểm tra các ràng buộc actor của SDK phiên bản dùng thực tế.

### 6.3. Callback có thể đến sau khi sheet đóng

Một SDK có thể hoàn tất xử lý mã sau khi người dùng dismiss. Bridge cần quy định:

1. Khi mở sheet, ai tạo phiên quét?
2. Khi hủy, ai đánh dấu phiên đã kết thúc?
3. Một callback sau khi hủy có được chấp nhận không?
4. Nếu nhận cùng mã hai lần, nghiệp vụ có được gửi hai yêu cầu tạo phiếu không?
5. Khi scene inactive hoặc quyền camera bị thu hồi, ai dừng capture?

**Đừng coi `dismantleUIViewController` là cơ chế duy nhất bảo vệ tài nguyên**, vì tiến trình có thể bị iOS chấm dứt mà không có mọi callback dọn dẹp. Session cần có xử lý interruption/error, giới hạn lần start, và dữ liệu nghiệp vụ phải được ghi bền vững ở nơi phù hợp.

## 7. Tổ chức state giữa UIKit và SwiftUI

### 7.1. Chọn một owner, không tạo hai bản sao

Khi UIKit app giữ repository/view model, có thể **inject object đã có** vào SwiftUI:

```swift
import SwiftUI
import Combine

@MainActor
final class PendingViewModel: ObservableObject {
    @Published private(set) var pendingCount = 0
    @Published private(set) var isLoading = false

    func applyPendingCount(_ count: Int) {
        pendingCount = max(0, count)
    }
}

struct PendingHeader: View {
    @ObservedObject var model: PendingViewModel

    var body: some View {
        VStack {
            Text("Phiếu chờ đồng bộ: \(model.pendingCount)")
            if model.isLoading {
                ProgressView("Đang tải…")
            }
        }
    }
}

// Ví dụ tạo host trong một hàm @MainActor của UIKit coordinator:
// let model = PendingViewModel()
// let host = UIHostingController(rootView: PendingHeader(model: model))
```

`@ObservedObject` phù hợp vì **owner bên ngoài** giữ `PendingViewModel`. Nếu một SwiftUI screen tự tạo object và muốn giữ nó theo identity của view, `@StateObject` thường phù hợp hơn khi dùng mô hình `ObservableObject`. Với deployment target iOS 17 trở lên, ứng dụng có thể chọn cơ chế **Observation** hiện đại (`@Observable`, `@Bindable`) nhưng phải thống nhất cách tổ chức; không đổi lẫn lộn các wrapper mà chưa hiểu owner.

**Quan trọng:** ViewModel không tự động trở thành kho dữ liệu nghiệp vụ. `pendingCount` nên được tính từ repository hoặc state bền vững; nếu chỉ cập nhật biến hiển thị khi ở foreground, nó có thể sai sau khi tiến trình bị dừng hoặc scene khác thay đổi DB.

### 7.2. Đầu vào/đầu ra qua Binding, closure hoặc protocol

| Cách truyền | Hợp với | Lưu ý |
| --- | --- | --- |
| `@Binding` | Một giá trị UI nhỏ cần sửa từ SwiftUI/native control. | Tránh hai chiều tự viết lại chính nó vô hạn. |
| Closure `onSelect(id)`, `onCancel()` | Sự kiện một chiều từ view tới owner. | Dùng `[weak self]` khi closure lưu bởi owner có thể tạo vòng tham chiếu. |
| Delegate/protocol | UIKit SDK hoặc view/controller có nhiều callback. | Xác định delegate weak/strong, luồng callback và hủy đăng ký. |
| `ObservableObject`/Observation | Model có nhiều state cần cập nhật giao diện. | Đúng owner và main actor; không tạo object mới mỗi update. |
| Repository/use case | Dữ liệu nhiều màn hình, offline, mạng, giao dịch. | Không gửi cả database hoặc tệp lớn trong binding/UI state. |

### 7.3. Không ghi qua lại như “ping-pong”

Giả sử SwiftUI truyền `@Binding var text` cho UIKit `UITextField`. Nếu `updateUIView` gán `uiView.text` và gọi handler nghiệp vụ ngay, callback UIKit cập nhật binding, SwiftUI lại render, `updateUIView` lại chạy. Kết quả có thể là vòng lặp, mất vị trí con trỏ hoặc nhiều request.

Quy tắc là:

- `makeUIView`: tạo view, đăng ký callback.
- `updateUIView`: **đồng bộ đầu vào**, không tự coi đó là sự kiện người dùng.
- Coordinator callback: phát **sự kiện thật** về owner.
- Owner: validate và quyết định có cập nhật model/repository không.
- Repository: lưu khi có **hành động nghiệp vụ được xác nhận**, không phải vì UI redraw.

## 8. Navigation: chỉ có một nguồn sự thật cho mỗi luồng

Một trong những lỗi khi trộn UIKit/SwiftUI là cả `UINavigationController` và `NavigationStack` cùng muốn quản lý màn hình. Khi người dùng bấm một dòng, UIKit push controller chi tiết đồng thời SwiftUI thêm một route vào path; Back bấm một lần nhưng còn hai lớp màn hình.

### 8.1. Các phương án hợp lệ

**Phương án A – UIKit coordinator sở hữu điều hướng:** dùng khi ứng dụng là UIKit-first.

- SwiftUI nhận callback `onOpenDocument(id)`.
- Coordinator kiểm tra route/phiên rồi push/present qua UIKit.
- SwiftUI có thể quản lý những thành phần con như sheet nội bộ, nhưng phải chỉ rõ phạm vi để tránh cùng mở một flow.

**Phương án B – SwiftUI NavigationStack sở hữu điều hướng:** dùng khi ứng dụng là SwiftUI-first.

- SwiftUI state giữ path/route.
- UIKit SDK được present bằng `.sheet` hoặc `.fullScreenCover` và trả kết quả bằng binding/callback.
- SDK UIKit **không** tự push vào một `UINavigationController` tùy ý nằm ngoài bridge.

**Phương án C – Hai lớp điều hướng có phân đoạn rõ:** có thể dùng khi tích hợp một flow legacy phức tạp.

- Ví dụ SwiftUI mở **một modal flow UIKit độc lập**. Bên trong flow, UIKit coordinator riêng quản lý nhiều màn hình; khi hoàn tất, nó báo một kết quả và đóng modal.
- Không đồng thời đẩy cùng một step lên cả hai navigation stack.

### 8.2. Deep link và thông báo

Một liên kết `https://inventory.example.com/documents/42` có thể được mở khi app chưa chạy hoặc đã có nhiều scene. Router nên:

1. Kiểm tra URL, tham số và loại route.
2. Xác nhận phiên đăng nhập và **quyền xem phiếu**.
3. Xác định **scene** và owner navigation phù hợp.
4. Chuyển một sự kiện điều hướng có kiểu dữ liệu rõ ràng cho owner.
5. Tải dữ liệu theo ID từ repository và xử lý nếu phiếu bị xóa/không còn quyền.

Một `UIHostingController` hoặc `UIViewControllerRepresentable` không tự xác thực deep link. Tránh dùng `UIApplication.shared.connectedScenes.first` để chọn “cửa sổ đang dùng”, vì tập scene có thể có nhiều phần tử và không có thứ tự đảm bảo.

## 9. Vòng đời: identity SwiftUI khác thời gian sống UIKit

### 9.1. Các mốc và trách nhiệm

| Mốc | UIKit | SwiftUI/Bridge | Quy tắc |
| --- | --- | --- | --- |
| Tạo UI | `init`, `loadView`, `viewDidLoad`. | `makeUIView(Controller)`, dựng cây `View`. | Cấu hình phần tĩnh, xác định owner. |
| Cập nhật dữ liệu | Gán property, diffable data source, delegate. | Render lại `body`, gọi `updateUIView(Controller)`. | Update có thể lặp; phải idempotent. |
| Hiển thị | `viewWillAppear`/`viewDidAppear`. | `onAppear`, presentation của sheet. | Không đồng nghĩa app vừa vào foreground. |
| Scene inactive/background | `UISceneDelegate` nếu ứng dụng dùng scene. | `scenePhase` ở owner thích hợp. | Tạm dừng tài nguyên **gắn với scene**. |
| View biến mất | `viewDidDisappear`, remove child. | `onDisappear`, dismantle có điều kiện. | Hủy việc trình bày, không xóa dữ liệu đã cam kết. |
| Process death | Không có chuỗi cleanup đảm bảo. | Không đảm bảo callback sẽ chạy. | Dữ liệu phải đã được lưu bền vững. |

**SwiftUI View là giá trị**, có thể được tạo lại khi state/environment thay đổi. `UIView`/`UIViewController` bên dưới Representable là **đối tượng tham chiếu** có vòng đời riêng. Vì vậy, giá trị SwiftUI bị tạo lại **không nhất thiết** có nghĩa SDK UIKit được tạo lại; và một UIKit object vẫn tồn tại không chứng minh view của nó đang hiển thị.

### 9.2. Tránh khởi tạo tài nguyên nặng ở update

**Không nên:**

```swift
func updateUIViewController(
    _ controller: ScannerViewController,
    context: Context
) {
    // Phản mẫu:
    // controller.startNewCameraSessionEveryTime()
}
```

Mỗi lần theme đổi, binding thay đổi hoặc SwiftUI tính lại môi trường, phương thức có thể được gọi thêm. Điều đó dễ tạo nhiều `AVCaptureSession`, observer hoặc callback. Thay bằng một **state machine** ở adapter:

```text
idle → checkingPermission → ready → running
                               ↓        ↓
                             error ← interrupted
                               ↑        ↓
                             stopped ← stopRequested
```

Transition phải kiểm tra state hiện tại; nếu session đã running thì một sự kiện `resume` lặp không mở thêm camera. Nếu scene inactive hoặc quyền bị thu hồi, adapter chuyển trạng thái theo API thực tế, không cố ép session tiếp tục.

### 9.3. Retain cycle và sự kiện đến muộn

Một vòng tham chiếu thường gặp:

```text
Coordinator/Controller --strong--> Model hoặc closure
Model/closure --strong--> Coordinator/Controller
```

Các cách giảm rủi ro:

- Dùng `weak` cho delegate khi hợp đồng phù hợp; không giả định mọi SDK delegate là weak.
- Dùng `[weak self]` ở closure được giữ lâu khi có thể tạo vòng retain.
- Hủy Combine subscription, KVO, NotificationCenter observer, timer/Task và callback SDK khi owner kết thúc.
- Không đặt toàn bộ controller vào singleton chỉ để đổi theme hoặc gọi một phương thức điều hướng.
- Khi có kết quả từ SDK sau khi sheet đóng, kiểm tra **session ID** hoặc cờ trạng thái đã hủy trước khi áp dụng kết quả.

ARC không dọn resource **theo đúng thời điểm mong muốn** nếu controller vẫn bị giữ bởi một closure hoặc SDK. Đối với camera, microphone và observer, vẫn cần một luồng `stop/cancel/detach` rõ ràng.

## 10. Đồng bộ bất đồng bộ và dữ liệu ngoại tuyến qua bridge

Hãy xem tình huống: một màn hình SwiftUI trong app UIKit hiển thị phiếu offline, trong khi bộ đồng bộ hoạt động độc lập. Khi người dùng chuyển nền hoặc đóng màn hình, kết quả mạng có thể đến muộn.

### 10.1. Ba tầng trạng thái

| Loại state | Ví dụ | Owner phù hợp |
| --- | --- | --- |
| UI tạm thời | Sheet scanner đang mở, focus text field, animation, tab. | SwiftUI view hoặc UIKit controller/scene. |
| Trạng thái trình bày | Danh sách tóm tắt, đang tải, lỗi hiển thị, filter. | ViewModel/presenter gắn với feature. |
| Dữ liệu nghiệp vụ bền vững | Phiếu, tệp ảnh, bản nháp đã lưu, hàng đợi pending, xác nhận đồng bộ. | Repository/database và sync engine, không thuộc một bridge UI. |

Giao diện **chỉ** báo “Đã đồng bộ” khi repository có xác nhận phù hợp từ server. Nếu người dùng chỉ lưu trong máy, UI báo “Đã lưu trên thiết bị · Chờ đồng bộ”. Việc UIKit controller nhận callback hoặc SwiftUI `body` cập nhật **không phải bằng chứng đồng bộ thành công**.

### 10.2. Xử lý task và callback đến muộn

Giả sử yêu cầu A tải danh sách trước khi người dùng mở camera. Khi quay lại từ scanner, yêu cầu B bắt đầu và trả về dữ liệu mới trước. Nếu callback A đến muộn rồi ghi đè state, màn hình sẽ hiển thị dữ liệu cũ.

Một thiết kế tốt có:

- Request ID/generation hoặc version để chỉ chấp nhận kết quả hiện hành.
- Cancellation cho công việc chỉ phục vụ UI đã rời đi.
- Repository giải quyết dữ liệu local/remote và xung đột, không cho remote snapshot cũ xóa pending local.
- Single-flight/coalescing khi nhiều màn hình/scene cùng tải một dữ liệu.
- Hợp đồng kết quả của scanner chứa ID/dữ liệu nhỏ, không nhét ảnh lớn vào `@Binding` hoặc truyền mọi byte qua callback.

```mermaid
sequenceDiagram
    participant V as SwiftUI View
    participant B as UIKit Scanner Bridge
    participant M as Presentation Model
    participant R as Repository
    participant S as Sync Service
    V->>B: Mở scanner
    B-->>V: Mã quét hoặc Cancel
    V->>M: Xác nhận thao tác với mã
    M->>R: Lưu bản ghi cục bộ
    R-->>M: Lưu thành công, pending
    M-->>V: Hiển thị đã lưu tại thiết bị
    S->>R: Đọc outbox khi có cơ hội chạy
    S-->>R: Xác nhận server
    R-->>M: State synced
    M-->>V: Hiển thị đã đồng bộ
```

Đừng khởi chạy đồng bộ **trực tiếp từ `updateUIViewController`** hoặc phụ thuộc `dismantleUIViewController` để gửi nốt dữ liệu. iOS có giới hạn background execution; lựa chọn `BGTaskScheduler`, background `URLSession` hay cơ chế khác phải phù hợp loại công việc và vẫn có hàng đợi bền vững.

### 10.3. Lưu ID, không dùng bridge làm database

Khi người dùng chọn ảnh hoặc quét chứng từ, nên:

1. Nhận kết quả SDK được kiểm tra định dạng/loại.
2. Ghi tệp hoặc bản ghi vào kho phù hợp, có trạng thái thành công/thất bại.
3. Trả **ID hoặc URL nội bộ hợp lệ** về ViewModel.
4. Cập nhật UI từ repository và hiển thị tình trạng chờ đồng bộ.

Nếu ứng dụng bị chấm dứt khi màn hình bị đóng, dữ liệu đã ghi vẫn còn. Ngược lại, một `UIImage` lớn giữ duy nhất trong `@State` hoặc biến của controller có thể mất và gây áp lực bộ nhớ.

## 11. Quyền truy cập và SDK native

Bridge không tự cấp quyền cho camera, microphone, Photos, vị trí hoặc Bluetooth. Quyền phải được yêu cầu và kiểm tra bằng API iOS tương ứng, kèm purpose string trong `Info.plist` khi cần.

### 11.1. Ví dụ kiểm tra camera

```swift
import AVFoundation

enum CameraAccess {
    case available
    case needsRequest
    case unavailable
}

func cameraAccess() -> CameraAccess {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized:
        return .available
    case .notDetermined:
        return .needsRequest
    case .denied, .restricted:
        return .unavailable
    @unknown default:
        return .unavailable
    }
}
```

Đây chỉ là **kiểm tra trạng thái**, chưa gọi `AVCaptureDevice.requestAccess(for:completionHandler:)`. Trong app thật, hiển thị lý do dùng camera trước khi xin quyền ở thời điểm phù hợp, xử lý trường hợp từ chối và không tự yêu cầu lặp vô hạn. `NSCameraUsageDescription` phải được cấu hình với mô tả đúng chức năng. Thiếu purpose string khi truy cập API bảo vệ riêng tư có thể dẫn đến ứng dụng bị hệ điều hành chấm dứt.

### 11.2. Khi trở lại từ Settings hoặc scene inactive

Người dùng có thể:

- Tắt quyền camera trong Settings.
- Chuyển sang app khác đang dùng camera.
- Nhận cuộc gọi làm gián đoạn audio/video session.
- Đóng một cửa sổ iPad trong khi cửa sổ khác vẫn hoạt động.

Khi scene hoạt động lại, **đọc authorization mới** và hỏi adapter SDK về trạng thái session. Không suy rằng `scenePhase == .active` nghĩa camera chắc chắn chạy lại được. SwiftUI/ UIKit cần phản hồi giống nhau với trạng thái permission thật; nếu bị từ chối, cho người dùng đường xử lý phù hợp mà không mất phiếu đã lưu.

### 11.3. Native SDK và threading

Một SDK có thể gọi delegate trên background queue, nhưng cập nhật UIKit/SwiftUI state thường cần main thread/main actor. Tầng bridge nên xác định hợp đồng threading:

- Chuyển **kết quả nhẹ** về `MainActor` trước khi thay `@State`, `@Binding`, `@Published` của model giao diện.
- Thực hiện decode ảnh, xử lý mã nặng hoặc thao tác file ở tầng thích hợp, không chặn main thread.
- Không tự giả định mọi callback là main thread; đọc tài liệu SDK phiên bản đang dùng.
- Nếu callback mang dữ liệu từ app/hardware bên ngoài, xác thực định dạng/độ dài và quyền nghiệp vụ trước khi lưu.

Đừng lạm dụng việc gửi `Task { @MainActor in ... }` mà bỏ qua **callback đến muộn** và **cancellation**; phải bảo vệ state/owner còn hiệu lực.

## 12. Layout, safe area, theme và trợ năng ở điểm nối

### 12.1. Bố cục không tự thích ứng hoàn toàn

Một `UIHostingController` có thể được đặt trong UIKit container có `safeAreaLayoutGuide` và Auto Layout; SwiftUI lại sử dụng modifier layout và safe area riêng. Lỗi hay gặp là:

- Nội dung bị che bởi navigation/tab bar vì áp inset hai lần hoặc bỏ qua inset.
- Bàn phím che text field; wrapper UIKit không cập nhật scroll/focus đúng.
- Modal có chiều cao sai hoặc nội dung bị ép vào kích thước cố định.
- `UIViewRepresentable` thiếu intrinsic size/hugging/compression behavior phù hợp.
- Scroll view UIKit và SwiftUI lồng nhau gây gesture xung đột.

Kiểm thử trên iPhone nhỏ, iPad, màn hình xoay và chế độ Dynamic Type lớn. Với container tùy biến, dùng đúng **view controller containment** và layout constraints, không chỉ đặt frame thủ công rồi mong kích thước luôn tự cập nhật.

### 12.2. Dark Mode và design system

| Thành phần | Cách xử lý | Điều dễ sai |
| --- | --- | --- |
| SwiftUI screen | Dùng semantic colors, Asset Catalog và color scheme phù hợp. | Hard-code nền trắng nhưng text đổi sáng theo dark mode. |
| UIKit view | Dùng `UIColor.label`, `systemBackground` hoặc dynamic asset colors. | Cache giá trị màu cố định rồi không cập nhật theo trait. |
| Wrapper | Đọc input/theme rồi đồng bộ tới UIKit view một cách idempotent. | Cập nhật màu khiến `updateUIView` tạo lại SDK session. |
| Native SDK | Kiểm tra khả năng theme, modal/dialog và nội dung của SDK. | Tưởng SDK tự thừa hưởng mọi `MaterialTheme`/`SwiftUI ColorScheme`. |

Trong ứng dụng đa nền tảng, Android Jetpack Compose có `AndroidView` hoặc `AndroidViewBinding` để nhúng View, tương tự **về ý tưởng ranh giới**; tuy nhiên API và quy tắc lifecycle khác iOS. Không sao chép mã của SwiftUI Representable sang Android. Ở cả hai nền tảng, điều quan trọng vẫn là **state ownership, cleanup và khả năng kiểm thử**.

### 12.3. VoiceOver và Dynamic Type

Khi bridge một control native:

- UIKit control có `accessibilityLabel`/`accessibilityValue`/`accessibilityTraits` thích hợp.
- SwiftUI container không nhóm/ẩn nhầm toàn bộ nội dung native khỏi accessibility tree.
- Tránh screen reader đọc hai lần cùng một nhãn vì SwiftUI `Text` và UIKit label đều phát cùng thông tin.
- Sau khi dismiss SDK modal, focus trở về một vị trí hợp lý.
- Dùng Dynamic Type và cho layout co giãn; không ép chiều cao khiến chữ bị cắt.
- Nếu phản hồi bằng haptic hoặc animation, có nhãn tương đương và tôn trọng Reduce Motion.

Một bridge hoạt động bằng touch nhưng không dùng được với VoiceOver vẫn chưa đủ chất lượng để phát hành.

## 13. Lỗi tích hợp thường gặp và cách tìm nguyên nhân

| Triệu chứng | Nguyên nhân khả dĩ | Phương pháp xử lý |
| --- | --- | --- |
| Dismiss sheet nhưng camera vẫn dùng pin/nóng máy. | Session/observer giữ trong controller hoặc SDK; không stop đúng vòng đời. | Theo dõi start/stop và deinit, dừng rõ ở adapter, kiểm tra retain graph. |
| Đổi theme khiến camera bật/tắt liên tục. | `updateUIViewController` khởi chạy session mỗi lần state đổi. | Làm update idempotent, dùng state machine và xác định owner. |
| Chọn một phiếu nhưng có hai màn hình chi tiết. | UIKit push và SwiftUI route cùng xử lý sự kiện. | Chọn một navigation owner cho flow. |
| Nhập một ký tự khiến con trỏ nhảy về cuối. | `updateUIView` gán `UITextField.text` liên tục. | Chỉ đồng bộ khi giá trị đổi; kiểm tra selection/cursor. |
| Màn hình SwiftUI không cập nhật sau khi DB thay đổi. | Truyền snapshot cố định vào host; thiếu observable model. | Inject state owner đúng hoặc quan sát repository. |
| Mở/đóng màn hình nhiều lần làm callback nhân lên. | Gắn listener mỗi lần update/appear mà không hủy. | Xác định registration lifecycle; dùng công cụ Memory Graph/Logs. |
| Scanner đã đóng vẫn gửi mã, tự lưu phiếu. | Callback đến muộn; không có session/generation check. | Hủy/đánh dấu phiên đã đóng; bỏ kết quả cũ. |
| Chỉ Release/TestFlight lỗi camera. | Khác signing, purpose string, native SDK, tối ưu hóa hay môi trường. | Kiểm tra Info.plist thực, quyền, dSYM và cấu hình SDK của binary phân phối. |
| Mất phiếu sau process termination. | Dữ liệu nằm trong binding hoặc RAM của controller. | Ghi vào repository/database; restore bằng ID, không dựa vào cleanup callback. |
| Trên iPad cửa sổ A điều hướng vào cửa sổ B. | Tìm một `UIWindowScene` bất kỳ từ global state. | Điều hướng theo scene/coordinator của tương tác thực tế. |

### 13.1. Quy trình chẩn đoán có thứ tự

1. **Tái hiện:** thiết bị, iOS, build, số cửa sổ, trạng thái mạng/quyền và các thao tác.
2. **Tìm owner:** UIKit coordinator, SwiftUI navigation, representable, SDK adapter hay repository đang quản lý hành vi?
3. **Vẽ timeline:** make/update/appear/active/disappear/dismantle, callback và request ID.
4. **Kiểm tra state:** một nguồn sự thật hay nhiều bản sao không nhất quán?
5. **Kiểm tra resource:** SDK session/observer/closure có được dừng và giải phóng không?
6. **Kiểm tra thread:** callback có cập nhật UI đúng actor không?
7. **Kiểm tra dữ liệu:** đã lưu local, pending hay server xác nhận; request cũ có ghi đè không?
8. **Đối chiếu Release:** symbol/dSYM, quyền, signing và tối ưu hóa, không chỉ chạy trên simulator.

Không sửa bằng cách nhét thêm `refresh()` hoặc `startCapture()` vào tất cả callback. Điều đó thường che triệu chứng nhưng làm tăng số request/observer, gây khó chẩn đoán hơn.

## 14. Kiểm thử ranh giới UIKit–SwiftUI

### 14.1. Ma trận kiểm thử tối thiểu

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Push SwiftUI screen từ UIKit và bấm Back | Chỉ có một back stack, view model/observer được dọn hoặc giữ đúng owner. |
| SwiftUI sheet hiển thị native controller rồi Cancel | Sheet đóng; SDK tắt tài nguyên; không phát sự kiện lưu nhầm. |
| Native control cập nhật text trong Binding | SwiftUI hiển thị giá trị mới, không vòng lặp hoặc nhảy con trỏ. |
| Parent state đổi liên tục khi native view vẫn tồn tại | `updateUIView(Controller)` không tạo session/observer mới. |
| Mở/đóng SDK 20 lần | Không tăng không kiểm soát memory, camera sessions hoặc số callback. |
| Tắt/cấp lại camera trong Settings | UI đọc quyền hiện tại, SDK resume chỉ khi hợp lệ. |
| Scene inactive → active khi sheet đang mở | Xử lý pause/resume đúng scene và tình trạng resource; không tự gửi phiếu. |
| iPad có nhiều cửa sổ | Mỗi scene điều hướng riêng, cùng xem repository nhất quán. |
| Đổi Light/Dark và Dynamic Type lớn | UIKit lẫn SwiftUI đọc được, không cắt chữ, không tạo request dư. |
| VoiceOver và Reduce Motion | Nhãn/focus/modal hợp lý, phản hồi không chỉ bằng màu/haptic. |
| Offline, lưu phiếu rồi đóng màn hình | Dữ liệu local tồn tại, trạng thái pending đúng. |
| iOS chấm dứt tiến trình sau khi lưu | Cold launch đọc lại phiếu/ảnh từ kho bền vững. |
| Callback quét cũ đến sau khi đã mở phiên mới | Kết quả phiên cũ bị bỏ qua, không tạo giao dịch trùng. |
| Bản Release/TestFlight trên thiết bị thật | Permissions/signing/SDK hoạt động đúng; có dSYM/metadata khi crash. |

### 14.2. Các loại kiểm thử

- **Unit test:** view model, router/coordinator, mapping kết quả SDK, state machine start/stop và xử lý retry.
- **Adapter tests:** dùng SDK mock phát callbacks theo thứ tự sai, hủy muộn, trả lỗi hoặc dữ liệu rỗng.
- **UI tests (XCUITest):** navigation UIKit ↔ SwiftUI, sheet, focus, giao diện quyền, back stack và khả năng truy cập.
- **Device tests:** camera/BLE/native SDK, interruptions, permission, background/foreground và memory pressure.
- **Performance/memory:** Instruments, Memory Graph, camera usage; đo cả Debug và Release khi phù hợp.
- **Persistence tests:** dùng DB/file kiểm thử để tái hiện cảnh phiếu vẫn còn sau khi view/controller bị giải phóng.

Một screenshot đẹp của màn hình hybrid **không chứng minh** delegate được hủy hoặc dữ liệu được ghi đúng. Cần test tác động phụ và cleanup tách biệt với giao diện.

### 14.3. Theo dõi sự kiện mà không lộ dữ liệu

Ví dụ những mốc log hữu ích:

```text
scene=A feature=pendingList host.created
scene=A feature=pendingList model.subscribed
scene=A scanner.session=7 created
scene=A scanner.session=7 permission.authorized
scene=A scanner.session=7 capture.running
scene=A scanner.session=7 capture.stopped
scene=A scanner.session=7 dismantled
document=<redacted-id> local.persisted state=pending
document=<redacted-id> sync.acknowledged state=synced
```

Các dòng trên là **schema minh họa**, không phải log thật. Không ghi token, ảnh, mã phiếu nhạy cảm hoặc thông tin cá nhân. Nếu camera đã dismiss nhưng không có sự kiện stop, hãy kiểm tra adapter/owner trước khi quy lỗi cho SwiftUI.

## 15. Tình huống xuyên suốt: bổ sung bộ quét mã cho ứng dụng kiểm kê

### 15.1. Bối cảnh giả định

Doanh nghiệp có ứng dụng iOS UIKit đã hoạt động ổn định, dùng `UINavigationController` và repository lưu phiếu khi offline. Nhóm thêm màn hình “Phiếu chờ đồng bộ” bằng SwiftUI để rút ngắn thời gian phát triển. SDK quét mã từ đối tác chỉ cung cấp một `UIViewController` và callback delegate. Người dùng có thể:

- Mở danh sách phiếu từ màn hình UIKit cũ.
- Chọn phiếu để xem chi tiết.
- Chạm “Quét mã” trong phần SwiftUI mới.
- Lưu một mã quét và ảnh xác nhận khi không có mạng.
- Chuyển nền, thay đổi quyền camera trong Settings và mở lại.

Yêu cầu vận hành: **không mất phiếu local**, không tạo hai bản ghi từ cùng callback, không bật camera khi quyền bị từ chối và không xuất hiện hai navigation stack lồng nhau khó kiểm soát.

### 15.2. Sơ đồ luồng hợp đồng

```mermaid
flowchart TD
    A["UIKit Coordinator sở hữu navigation"] --> B["UIHostingController<PendingListView>"]
    B --> C["SwiftUI state sở hữu sheet"]
    C --> D["Scanner UIViewControllerRepresentable"]
    D --> E["SDK UIKit + camera session"]
    E -->|Mã quét / hủy / lỗi| D
    D --> C
    C --> F["Use case xác thực và lưu"]
    F --> G["Repository / DB local"]
    G --> H["Outbox đồng bộ"]
    G -->|State pending/synced| B
```

Ranh giới được chọn:

- **UIKit Coordinator:** push/pop màn hình ngoài và xử lý deep link thuộc luồng UIKit.
- **SwiftUI Screen:** render danh sách, mở/đóng sheet scanner và hiển thị trạng thái.
- **Representable + Coordinator:** chuyển kết quả từ delegate SDK sang sự kiện SwiftUI, bỏ callback cũ.
- **Scanner adapter:** kiểm tra permission, quản lý `AVCaptureSession`/SDK, dừng đúng mốc lifecycle.
- **Repository:** giữ phiếu, ảnh, dữ liệu pending và phiên bản nghiệp vụ.
- **Sync engine:** gửi hàng đợi theo điều kiện hệ thống, chống trùng và cập nhật sau server ack.

### 15.3. Lỗi thực tế cần phòng tránh

Trong thử nghiệm, QA mở scanner bốn lần, sau đó một lần quét tạo bốn phiếu. Có thể là:

1. SDK delegate/listener được đăng ký lại mỗi lần `updateUIViewController`, không gỡ listener cũ.
2. Một callback trả về nhiều lần trong cùng session và logic lưu thiếu idempotency.
3. SwiftUI `.onChange(resultCode)` và UIKit delegate đều gọi lưu.
4. Sau khi dismiss, callback cũ tiếp tục gửi kết quả cho owner mới.

Không thể kết luận nguyên nhân chỉ từ số bốn. Cần log session ID, số listener, request ID, số lần controller được tạo/cập nhật và tầng nào gọi use case lưu. Bản sửa phải chứng minh **một thao tác nghiệp vụ chỉ tạo một giao dịch hợp lệ** dù SDK phát callback dư.

### 15.4. Tiêu chí nghiệm thu

| ID | Tiêu chí | Phép kiểm tra |
| --- | --- | --- |
| BR-01 | Một owner điều hướng ngoài. | Đi UIKit → SwiftUI → scanner → Back, không xuất hiện màn hình trùng. |
| BR-02 | State phiếu có nguồn sự thật chung. | Sửa phiếu trong màn hình UIKit, SwiftUI cập nhật từ repository. |
| BR-03 | Scanner tuân thủ quyền camera. | Từ chối rồi cấp lại quyền, hiển thị trạng thái đúng và không tự quét trái phép. |
| BR-04 | Không leak và không observer trùng. | Mở/đóng 20 lần, đo số session/listener và bộ nhớ. |
| BR-05 | Callback muộn không gây side effect. | Dismiss rồi phát callback giả của session cũ, không thêm phiếu. |
| BR-06 | Dữ liệu offline được lưu bền vững. | Lưu khi mất mạng, đóng app rồi mở lại, dữ liệu và pending còn đúng. |
| BR-07 | Hỗ trợ trợ năng và theme. | VoiceOver, Dynamic Type, Dark Mode tại cả hai phía bridge. |
| BR-08 | Release hoạt động trên thiết bị thật. | Xác minh signing, quyền, SDK và crash symbols. |

## 16. Bài tập thực hành

**Đề bài:** nhóm của bạn đang di chuyển ứng dụng quản lý bảo trì từ UIKit sang SwiftUI theo từng feature. Màn hình danh sách và repository đã có trong UIKit, trong khi màn hình sửa biên bản mới được viết bằng SwiftUI. Bên trong màn hình này cần một SDK ký điện tử cung cấp `SignatureViewController`; SDK báo kết quả qua delegate. Ứng dụng lưu biên bản khi offline và đồng bộ sau.

Hãy hoàn thành các yêu cầu:

1. Chọn nơi sử dụng `UIHostingController` và nơi dùng `UIViewControllerRepresentable`; vẽ sơ đồ hai chiều kết nối.
2. Ghi hợp đồng bridge gồm **đầu vào, đầu ra, owner, lifecycle, permission, dữ liệu bền vững** cho `SignatureViewController`.
3. Viết skeleton `UIViewControllerRepresentable` có `makeCoordinator`, `makeUIViewController`, `updateUIViewController`, `dismantleUIViewController` và callback delegate phát kết quả về SwiftUI.
4. Đề xuất cách tránh callback đến muộn sau khi người dùng hủy hoặc ký lại; phân biệt cancellation UI với nghiệp vụ đã ghi thành công.
5. Quy định **một owner điều hướng** và giải thích vì sao không được để UIKit lẫn SwiftUI push cùng màn hình chi tiết.
6. Thiết kế nơi lưu chữ ký/biên bản offline và cách phản ánh “Đã lưu trên thiết bị” so với “Đã đồng bộ”.
7. Đưa ra ít nhất tám ca kiểm thử gồm quyền/SDK, camera hoặc chữ ký, đa cửa sổ, thay đổi theme, VoiceOver, callback trùng, process death và bản Release.

### Gợi ý tự đối chiếu

- App UIKit có thể push `UIHostingController` cho màn hình mới; UIKit coordinator tiếp tục sở hữu stack ngoài.
- SDK controller nằm trong `UIViewControllerRepresentable`, delegate chuyển qua `Coordinator`. Input cho SDK chỉ gồm những tham số cần thiết, output nên là ID/kết quả đã kiểm tra, không phải toàn bộ dữ liệu nghiệp vụ.
- `updateUIViewController` không được khởi tạo session chữ ký mới ở mọi lần render; cleanup có owner/stop/cancel rõ.
- Nếu SDK phát kết quả hai lần, use case hoặc repository phải có cơ chế **idempotency**; callback cũ bị loại bằng session ID/generation khi phù hợp.
- Trạng thái offline cần repository/database/file; SwiftUI `@State` chỉ quản lý trình bày, không bảo đảm dữ liệu sống sau process death.
- Luồng quyền và thông tin riêng tư phải tuân thủ SDK/hệ điều hành; không giả định một bridge cấp được quyền thiết bị.
- Kiểm thử cả Debug và Release trên thiết bị thật, không chỉ SwiftUI Preview.

## 17. Checklist tích hợp SwiftUI với UIKit

- [ ] Đã chọn đúng hướng bridge: UIKit → SwiftUI qua `UIHostingController`; SwiftUI → UIKit qua `UIViewRepresentable` hoặc `UIViewControllerRepresentable`.
- [ ] Đã xác định ai sở hữu navigation, scene, model, state UI và SDK session.
- [ ] Bridge có hợp đồng đầu vào/đầu ra rõ; không truyền file lớn hoặc token bí mật qua binding/callback.
- [ ] `make/update/dismantle` có vai trò riêng, `update` idempotent và không có side effect nghiệp vụ ngoài ý muốn.
- [ ] Delegate/Coordinator xử lý callback đúng main actor và không tạo retain cycle.
- [ ] Callback muộn, hủy thao tác và kết quả lặp được kiểm tra bằng session/generation/idempotency.
- [ ] `@ObservedObject`/`@StateObject`/Observation được chọn theo owner thực tế.
- [ ] Một flow có đúng một navigation owner; deep link/notification đi qua xác thực quyền.
- [ ] Tài nguyên camera/SDK được dừng khi phù hợp; không kỳ vọng `deinit` hoặc dismantle chạy trước mọi process death.
- [ ] Dữ liệu offline được lưu bền vững, pending/synced phân biệt theo xác nhận nghiệp vụ.
- [ ] UIViewController containment, safe area, keyboard, Dynamic Type, Dark Mode và VoiceOver đã được kiểm thử.
- [ ] Có test cho scene background/foreground, quyền bị từ chối, nhiều cửa sổ và request đến muộn.
- [ ] Đã đo memory/session count khi mở/đóng bridge nhiều lần; không có observer nhân lên.
- [ ] Bản Release/TestFlight được thử trên iPhone/iPad thật cùng phiên bản SDK và cấu hình ký phù hợp.
- [ ] Phương án migration từng feature có tiêu chí nghiệm thu và cách quay lại nếu bridge không đáp ứng.

**Ghi nhớ:** `UIHostingController` cho phép UIKit hiển thị SwiftUI; `UIViewRepresentable` và `UIViewControllerRepresentable` cho phép SwiftUI sử dụng thành phần UIKit. Để tích hợp đáng tin cậy, **không chỉ cần view xuất hiện đúng trên màn hình**: phải có một nguồn dữ liệu chính, một owner điều hướng cho mỗi luồng, hợp đồng delegate rõ ràng, quản lý vòng đời và tài nguyên SDK, cùng kiểm thử ngoại tuyến, quyền truy cập và bản phát hành thực tế.
