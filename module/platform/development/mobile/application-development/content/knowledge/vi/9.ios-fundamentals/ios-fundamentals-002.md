# UIKit, SwiftUI và lựa chọn tổ chức giao diện

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt cách xây dựng giao diện bằng **UIKit** và **SwiftUI** trên iOS, hiểu ưu điểm, giới hạn và phạm vi tương thích của từng cách.
2. Chọn mô hình tổ chức màn hình, điều hướng và trạng thái phù hợp với ứng dụng, đội phát triển, SDK gốc và phiên bản iOS cần hỗ trợ.
3. Giải thích vòng đời `UIViewController`, các giá trị `View` trong SwiftUI và cách quản lý trạng thái qua `@State`, `@Binding`, `@StateObject`, `@ObservedObject` hoặc cơ chế Observation phù hợp.
4. Tích hợp thành phần UIKit vào SwiftUI và ngược lại mà không làm rối quyền sở hữu, delegate, callback hoặc dữ liệu.
5. Thiết kế giao diện có khả năng phục hồi khi ứng dụng chuyển nền, mất mạng, bị chấm dứt tiến trình; kiểm thử quyền truy cập, trợ năng và hiệu năng trên thiết bị thật.

Trong **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng iOS không chỉ cần một giao diện đẹp: nó còn sử dụng SDK hệ điều hành, camera, quyền truy cập, lưu trữ offline và tác vụ nền. **UIKit** và **SwiftUI** đều có thể tạo ứng dụng iOS gốc. Khác biệt lớn nhất nằm ở cách mô tả UI, luồng cập nhật trạng thái, tích hợp với thành phần sẵn có và chi phí bảo trì khi dự án phát triển.

**Nguyên tắc:** chọn UIKit hay SwiftUI theo yêu cầu sản phẩm và đặc điểm dự án, không mặc định framework mới hơn sẽ luôn tốt hơn. Một ứng dụng có thể sử dụng **cả hai** trong cùng mã nguồn.

## 1. UIKit và SwiftUI là gì?

**UIKit** là bộ framework giao diện lâu đời của Apple cho iOS, chủ yếu dựa trên các lớp như `UIView`, `UIViewController`, `UIButton`, `UITableView` và `UICollectionView`. Lập trình viên tạo đối tượng UI, thêm vào cấu trúc view, thiết lập ràng buộc Auto Layout, phản hồi sự kiện và cập nhật các thuộc tính để màn hình phản ánh trạng thái.

**SwiftUI** là framework giao diện **khai báo** (*declarative UI*) của Apple, được giới thiệu từ iOS 13 và được mở rộng qua các bản hệ điều hành sau đó. Lập trình viên mô tả UI như một hàm của trạng thái, ví dụ “khi đang tải thì hiển thị `ProgressView`; khi có dữ liệu thì hiển thị `List`”. Hệ thống phối hợp cập nhật giao diện khi dữ liệu thay đổi.

| Góc nhìn | UIKit | SwiftUI |
| --- | --- | --- |
| Phong cách chủ đạo | **Imperative:** tạo view, đặt thuộc tính, xử lý sự kiện, cập nhật thủ công. | **Declarative:** khai báo giao diện dựa trên trạng thái; framework điều phối việc cập nhật. |
| Đơn vị chính | `UIView`, `UIViewController`, delegate, data source. | `View` (thường là `struct`), state/binding, view modifiers. |
| Xây bố cục | Auto Layout constraints, stack views, layout APIs, Storyboard/XIB hoặc code. | `VStack`, `HStack`, `ZStack`, `Grid`, modifiers và layout protocols. |
| Danh sách | `UITableView`/`UICollectionView`, data source; có diffable data source. | `List`, `ForEach`, giao diện phản ánh collection và identity. |
| Điều hướng | `UINavigationController`, presentation, coordinators. | `NavigationStack`, `navigationDestination`, sheets và trạng thái điều hướng. |
| Vòng đời giao diện | Các callback như `viewDidLoad`, `viewWillAppear`, `viewDidDisappear`. | View value có thể được tạo lại; dùng state, `onAppear`, `onDisappear`, `task` và trạng thái scene. |
| Tích hợp SDK cũ | Tự nhiên với SDK cung cấp `UIViewController`, `UIView`, delegate. | Có thể bọc UIKit qua representable hoặc hiển thị SwiftUI trong hosting controller. |
| Phiên bản iOS | Phù hợp với cả nhiều dự án hỗ trợ iOS cũ. | Tính năng SwiftUI cụ thể có yêu cầu iOS riêng; không suy từ “SwiftUI hỗ trợ iOS 13” rằng mọi API mới đều chạy được trên iOS 13. |
| Kiểm thử | XCTest/XCUITest, kiểm thử controller/view model, snapshot khi thích hợp. | XCTest/XCUITest, kiểm thử state/model, snapshot khi thích hợp; cần chú ý cập nhật bất đồng bộ. |

SwiftUI **không tự động loại bỏ UIKit**: hệ thống vẫn có nhiều API và SDK được cung cấp qua UIKit, và nhiều ứng dụng sản xuất dùng kiến trúc kết hợp. Ngược lại, UIKit **không bắt buộc** phải dùng Storyboard hay viết hết UI trong một controller; có thể tạo view hoàn toàn bằng code và tổ chức state một cách tách biệt.

### 1.1. Hai cách biểu đạt cùng một nhu cầu

Giả sử cần hiển thị trạng thái lưu phiếu kiểm kê:

- Với **UIKit**, controller nhận state mới và thực hiện `statusLabel.text = ...`, `spinner.startAnimating()` hoặc cập nhật danh sách.
- Với **SwiftUI**, view mô tả `Text(model.statusText)` và điều kiện `if model.isSaving { ProgressView() }`; khi state được công bố thay đổi, UI phản ánh kết quả.

Hai cách đều có thể đáp ứng yêu cầu. Khác biệt có tác động lớn hơn khi UI có nhiều trạng thái, nhiều màn hình, cập nhật từ mạng và các SDK native.

## 2. Nhìn qua kiến trúc thay vì chỉ nhìn cú pháp UI

Một kiến trúc màn hình di động hữu ích tách:

1. **Presentation/UI:** render, nhận chạm, hiển thị trạng thái và trợ năng.
2. **State/Presentation logic:** xử lý các sự kiện giao diện, chuyển trạng thái tải/lỗi/offline và chuẩn bị dữ liệu hiển thị.
3. **Domain/Use case:** quy tắc nghiệp vụ như xác nhận phiếu hợp lệ trước khi lưu.
4. **Data/Repository:** đọc/ghi dữ liệu cục bộ, gọi API, đồng bộ dữ liệu, cache và xử lý xung đột.
5. **Platform services:** quyền camera, Photos, vị trí, thông báo, background tasks, Keychain và các SDK gốc khác.

```mermaid
flowchart TD
    A["UIKit UIViewController hoặc SwiftUI View"] -->|Sự kiện từ người dùng| B["Presentation State / ViewModel"]
    B -->|Yêu cầu nghiệp vụ| C["Use case / Domain"]
    C --> D["Repository"]
    D --> E["Local database và file"]
    D --> F["HTTP API / Sync engine"]
    B --> G["Adapter dịch vụ iOS: camera, quyền, thông báo"]
    D -->|Dữ liệu hoặc lỗi| B
    B -->|State rõ ràng| A
```

Sơ đồ là **đề xuất phân tách trách nhiệm**, không phải một framework bắt buộc. Với màn hình rất nhỏ, một số lớp có thể được gộp hợp lý. Với ứng dụng lớn, chia tách giúp kiểm thử logic nghiệp vụ mà không cần khởi tạo UI.

### 2.1. MVVM có phải lựa chọn duy nhất?

**MVVM (Model–View–ViewModel)** phù hợp khi cần tách trạng thái và hành vi ra khỏi view. Tuy nhiên UIKit có thể sử dụng MVC, MVP, coordinator hoặc thiết kế theo feature; SwiftUI có thể dùng view + model với Observation, reducer/state machine hoặc kiến trúc khác. Không cần tạo ViewModel riêng cho mọi label.

Mục tiêu thực tế là trả lời:

- **Ai sở hữu dữ liệu và trạng thái?** Màn hình, model ở cấp màn hình hay repository dài hạn?
- **Ai thực hiện side effects?** Gửi mạng, ghi cơ sở dữ liệu, yêu cầu quyền, mở camera.
- **Ai quyết định điều hướng?** View/controller, router hay coordinator?
- **Ai xử lý lỗi và tác vụ bị hủy?** UI có thể biến mất trước khi callback trở về.
- **Có thể kiểm thử quy tắc nghiệp vụ mà không mở simulator không?**

Tổ chức đúng thường quan trọng hơn tên gọi kiến trúc.

## 3. UIKit: View, ViewController, Auto Layout và sự kiện

UIKit sử dụng cây `UIView` để hiển thị và `UIViewController` để quản lý màn hình, nhận sự kiện vòng đời, trình bày giao diện và tương tác với luồng điều hướng. UI có thể được tạo bằng:

- **Storyboard/XIB:** khai báo một phần cây view, constraint và kết nối trong công cụ trực quan.
- **Code:** tạo view và constraint trực tiếp, thuận tiện cho review thay đổi và tái sử dụng bằng mã.
- **Kết hợp:** sử dụng XIB/Storyboard cho màn hình sẵn có và code cho thành phần mới.

### 3.1. Ví dụ UIKit: một trạng thái lưu có thể truy cập

```swift
import UIKit

final class SaveStatusViewController: UIViewController {
    private let statusLabel = UILabel()
    private let saveButton = UIButton(type: .system)

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        title = "Phiếu kiểm kê"

        statusLabel.text = "Chưa lưu"
        statusLabel.numberOfLines = 0
        statusLabel.adjustsFontForContentSizeCategory = true
        statusLabel.font = .preferredFont(forTextStyle: .body)

        saveButton.setTitle("Lưu phiếu", for: .normal)
        saveButton.addTarget(
            self, action: #selector(didTapSave), for: .touchUpInside
        )

        let stack = UIStackView(arrangedSubviews: [
            statusLabel, saveButton
        ])
        stack.axis = .vertical
        stack.spacing = 16
        stack.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(stack)

        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(
                equalTo: view.layoutMarginsGuide.leadingAnchor
            ),
            stack.trailingAnchor.constraint(
                equalTo: view.layoutMarginsGuide.trailingAnchor
            ),
            stack.centerYAnchor.constraint(equalTo: view.centerYAnchor)
        ])
    }

    @objc private func didTapSave() {
        // Minh họa cập nhật UI, KHÔNG phải thao tác ghi dữ liệu thật.
        statusLabel.text = "Đang lưu trên thiết bị…"
        saveButton.isEnabled = false
        // Lớp nghiệp vụ cần ghi dữ liệu rồi phát trạng thái kết quả.
    }
}
```

Ví dụ cho thấy lập trình viên **tự thay đổi thuộc tính UI**. Khi tích hợp thật, tránh gọi API ghi file/mạng nặng trên main thread; dùng một service/repository phù hợp và quay lại main actor/main thread để cập nhật UI. Nút phải được bật lại khi có kết quả hoặc lỗi, không để trạng thái “Đang lưu” treo vô hạn.

### 3.2. UITableView, UICollectionView và data source

UIKit cung cấp các thành phần danh sách trưởng thành, phù hợp cho bảng dữ liệu lớn, layout tùy biến và xử lý gesture phức tạp.

- `UITableView` hiển thị nội dung dạng hàng theo danh sách.
- `UICollectionView` hỗ trợ các bố cục đa dạng, cell tái sử dụng và compositional layouts.
- **Diffable Data Source** giúp cập nhật danh sách thông qua snapshot, giảm các lỗi cập nhật index thủ công trong nhiều tình huống.

Với dữ liệu thay đổi liên tục do đồng bộ offline, cần định danh item ổn định để không nhầm trạng thái giữa các cell được tái sử dụng. Trong data source, đừng dùng index của hàng làm ID nghiệp vụ. Việc scroll nhanh, nạp ảnh bất đồng bộ và tái sử dụng cell cần xử lý cancellation hoặc xác nhận item vẫn khớp trước khi gán nội dung mới.

### 3.3. Trách nhiệm của UIViewController

Một controller **có thể** trực tiếp thực hiện nhiều việc, nhưng nếu nó đồng thời viết SQL, gửi mạng, quản lý quyền camera, điều hướng và render mọi trạng thái, sẽ khó kiểm thử và dễ xuất hiện “Massive View Controller”. Để giảm phụ thuộc:

- Controller chủ yếu tạo view, bắt sự kiện và render state.
- Logic nghiệp vụ chuyển sang service/use case hoặc model dễ kiểm thử.
- Repository phụ trách dữ liệu đã lưu và nguồn từ server.
- Coordinator/router có thể quản lý điều hướng nếu luồng phức tạp.
- Trạng thái cho cả màn hình được mô tả bằng một model thay vì nhiều biến Bool mâu thuẫn.

UIKit không ngăn các mô hình tổ chức này; tính imperative chỉ làm việc **đồng bộ state → UI** trở thành trách nhiệm cần kiểm soát rõ.

## 4. SwiftUI: View khai báo và nguồn sự thật của trạng thái

Trong SwiftUI, một `View` thường là một giá trị `struct` có thuộc tính `body` mô tả nội dung. SwiftUI có thể đánh giá lại `body` khi trạng thái liên quan thay đổi. Vì vậy:

**Không đặt side effect nghiệp vụ vào `body`.** Nó có thể được đánh giá nhiều lần, và khởi chạy ghi dữ liệu hoặc gọi API trực tiếp trong đó gây thực thi lặp ngoài ý muốn.

### 4.1. Ví dụ SwiftUI: cùng màn hình trạng thái lưu

```swift
import SwiftUI

struct SaveStatusView: View {
    @State private var statusText = "Chưa lưu"
    @State private var isSaving = false

    var body: some View {
        VStack(spacing: 16) {
            Text(statusText)
                .font(.body)
                .accessibilityAddTraits(.updatesFrequently)

            if isSaving {
                ProgressView("Đang lưu…")
            }

            Button("Lưu phiếu") {
                // Minh họa: thay đổi state, chưa thực sự lưu dữ liệu.
                statusText = "Đang lưu trên thiết bị…"
                isSaving = true
            }
            .disabled(isSaving)
        }
        .padding()
        .navigationTitle("Phiếu kiểm kê")
    }
}
```

Ở ví dụ này, UI thay đổi khi các giá trị `@State` thay đổi. Cũng giống ví dụ UIKit, thao tác lưu thật phải dùng repository, có trạng thái thành công/thất bại, xử lý lỗi và cho phép người dùng tiếp tục. `@State` thích hợp cho **trạng thái UI cục bộ ngắn hạn**, không phải cơ sở dữ liệu bền vững.

### 4.2. Các công cụ quản lý state trong SwiftUI

| Công cụ | Ý nghĩa thực tế | Dùng khi |
| --- | --- | --- |
| `@State` | SwiftUI quản lý trạng thái cục bộ của view, sống theo identity của view trong cây giao diện. | Toggle, tab đang chọn, trạng thái sheet hoặc dữ liệu nhỏ có chủ sở hữu ở view. |
| `@Binding` | View con nhận quyền đọc/ghi đối với state do nơi khác sở hữu. | Form field hoặc thành phần con cần thay đổi cùng giá trị với view cha. |
| `@StateObject` | Trong mô hình `ObservableObject` truyền thống, view **sở hữu và duy trì** instance quan sát theo identity. | View tạo view model, cần giữ model qua các lần tạo lại giá trị `View`. |
| `@ObservedObject` | Theo dõi một `ObservableObject` được sở hữu ở nơi khác. | Parent hoặc coordinator tạo model rồi truyền xuống. |
| `@EnvironmentObject` | Đọc một `ObservableObject` được inject qua environment. | Trạng thái chia sẻ ở một cây màn hình; phải bảo đảm đã inject. |
| `@Observable`, `@Bindable`, Observation | Mô hình quan sát hiện đại của Swift cho những hệ điều hành hỗ trợ tương ứng (đặc biệt từ iOS 17). | Dự án đặt deployment target phù hợp và chủ động chọn hệ Observation. |
| `@Environment` | Truy cập giá trị môi trường như `scenePhase`, locale hoặc dependency do ứng dụng inject. | Hành vi phụ thuộc ngữ cảnh view và scene. |

Đừng chọn property wrapper chỉ vì tên gần giống nhau. Hãy xác định **ai khởi tạo, ai sở hữu, ai sửa và ai chỉ quan sát** trạng thái.

### 4.3. @State và @Binding: truyền thay đổi xuống thành phần con

```swift
import SwiftUI

struct FilterPanel: View {
    @State private var showPendingOnly = false

    var body: some View {
        VStack {
            PendingFilterToggle(isOn: $showPendingOnly)
            Text(showPendingOnly ? "Chỉ phiếu chưa đồng bộ" : "Tất cả phiếu")
        }
    }
}

struct PendingFilterToggle: View {
    @Binding var isOn: Bool

    var body: some View {
        Toggle("Chỉ hiện phiếu chờ đồng bộ", isOn: $isOn)
    }
}
```

`FilterPanel` sở hữu giá trị; `PendingFilterToggle` chỉ nhận binding. Nếu view con tự tạo thêm `@State private var isOn` thay vì nhận binding, hai bản sao có thể lệch nhau.

### 4.4. Mô hình màn hình nhận dữ liệu bất đồng bộ

Ứng dụng thực tế có dữ liệu từ repository, API hoặc database, nên cần một nguồn sự thật rõ ràng. Ví dụ sau dùng `ObservableObject` vì phù hợp cho nhiều dự án cần hỗ trợ iOS 16; nếu dự án chọn Observation từ iOS 17 thì API quản lý state sẽ thay đổi.

```swift
import Foundation
import SwiftUI

struct StockItem: Identifiable {
    let id: UUID
    let name: String
}

protocol StockRepository {
    func loadItems() async throws -> [StockItem]
}

@MainActor
final class StockListModel: ObservableObject {
    @Published private(set) var items: [StockItem] = []
    @Published private(set) var isLoading = false
    @Published private(set) var errorMessage: String?

    private let repository: any StockRepository

    init(repository: any StockRepository) {
        self.repository = repository
    }

    func reload() async {
        guard !isLoading else { return }
        isLoading = true
        defer { isLoading = false }

        do {
            items = try await repository.loadItems()
            errorMessage = nil
        } catch is CancellationError {
            // Giữ trạng thái trước đó khi tác vụ bị hủy hợp lệ.
        } catch {
            errorMessage = "Không tải được danh sách. Hãy thử lại."
        }
    }
}
```

View sử dụng model:

```swift
import SwiftUI

struct StockListScreen: View {
    @StateObject private var model: StockListModel

    init(repository: any StockRepository) {
        _model = StateObject(
            wrappedValue: StockListModel(repository: repository)
        )
    }

    var body: some View {
        NavigationStack {
            List(model.items) { item in
                Text(item.name)
            }
            .overlay {
                if model.isLoading {
                    ProgressView("Đang tải phiếu…")
                } else if let message = model.errorMessage {
                    VStack {
                        Text(message)
                        Button("Thử lại") {
                            Task { await model.reload() }
                        }
                    }
                    .padding()
                }
            }
            .navigationTitle("Kiểm kê")
            .toolbar {
                Button("Tải lại") {
                    Task { await model.reload() }
                }
                .disabled(model.isLoading)
            }
            .task {
                await model.reload()
            }
        }
    }
}
```

**Điều kiện của ví dụ:** cần một implementation `StockRepository` được inject từ nơi tạo màn hình; ứng dụng thật phải quyết định khi nào tải từ local database, khi nào cập nhật từ mạng, xử lý tài liệu rỗng và trạng thái offline. `NavigationStack` yêu cầu iOS 16 trở lên, và mã sử dụng Swift Concurrency nên deployment target/toolchain phải đáp ứng điều kiện tương ứng. Ví dụ tập trung vào luồng state, chưa phải một màn hình hoàn chỉnh có persistence hay đồng bộ.

### 4.5. Điều gì xảy ra khi View được tạo lại?

Trong SwiftUI, **giá trị struct View được tạo lại không nhất thiết có nghĩa màn hình bị phá hủy**. State được gắn với **identity và vị trí của view trong cây giao diện**, thay vì một biến cục bộ của một lần gọi `body`. Lỗi thường gặp:

- Khởi tạo một `ObservableObject` mới ở nơi không giữ quyền sở hữu ổn định khiến dữ liệu hoặc task bị reset.
- Dùng `@ObservedObject` cho model do chính view tạo và mong nó sống bền như `@StateObject`.
- Đặt side effect trong `init` của view hoặc `body` rồi ngạc nhiên khi nó chạy nhiều lần.
- Dùng `id(UUID())` tạo identity ngẫu nhiên mỗi lần render khiến state con bị mất.
- Coi `@State` là kho lưu trữ offline, trong khi state UI sẽ mất nếu tiến trình bị chấm dứt.

Mục tiêu là **state có chủ sở hữu hợp lý**, có identity ổn định và tách dữ liệu nghiệp vụ bền vững khỏi các giá trị UI tạm thời.

## 5. Vòng đời trong UIKit và SwiftUI

### 5.1. Vòng đời UIViewController

Một số callback UIKit phổ biến:

| Callback | Khi nào hữu ích | Lưu ý |
| --- | --- | --- |
| `viewDidLoad()` | Sau khi view đã được tải, tạo/bind UI một lần cho vòng đời view hiện tại. | Không suy rằng chỉ chạy một lần cho toàn bộ thời gian tồn tại của ứng dụng. |
| `viewWillAppear(_:)` | Chuẩn bị cập nhật dữ liệu hoặc thay đổi khi màn hình chuẩn bị xuất hiện. | Có thể gọi nhiều lần; tránh đăng ký listener lặp nếu không hủy đúng. |
| `viewDidAppear(_:)` | UI đã xuất hiện, phù hợp cho thao tác chỉ bắt đầu khi nhìn thấy. | Đừng mặc định dùng để làm mọi lời gọi mạng. |
| `viewWillDisappear(_:)` | Tạm ngừng hành vi chỉ cần khi giao diện đang hiển thị. | Không đồng nghĩa dữ liệu nghiệp vụ nên bị hủy bỏ. |
| `viewDidDisappear(_:)` | Dọn dẹp tương tác UI không còn hiển thị nếu phù hợp. | Một màn hình rời tầm nhìn có thể vẫn nằm trong navigation stack. |
| `deinit` | Quan sát object được giải phóng và hỗ trợ xử lý tài nguyên. | Không nên là nơi duy nhất bảo đảm lưu dữ liệu hay dừng tác vụ thiết yếu. |

Đừng nhầm **vòng đời view controller** với **vòng đời ứng dụng/scene** hoặc **vòng đời dữ liệu offline**. Một controller có thể còn trong navigation stack dù không hiển thị; một tiến trình có thể bị hệ thống chấm dứt khi chạy nền mà không gọi các callback UI theo cách ứng dụng mong đợi.

### 5.2. SwiftUI onAppear, onDisappear và task

- `onAppear` phù hợp để phản hồi khi một view xuất hiện trong cây hiển thị, nhưng có thể gọi nhiều lần theo điều hướng và cấu trúc view.
- `onDisappear` có thể dùng dừng hiệu ứng hoặc subscription gắn với UI, nhưng **không bảo đảm** sẽ được gọi trước khi app bị chấm dứt tiến trình.
- `.task` quản lý một tác vụ bất đồng bộ gắn với vòng đời view và có thể bị hủy khi view biến mất. Code bất đồng bộ phải hỗ trợ cancellation thích hợp.
- `.task(id:)` có thể chạy lại khi giá trị id thay đổi; cần tránh tạo vòng cập nhật liên tục khi id lại bị thay đổi bởi tác vụ.
- `scenePhase` giúp quan sát scene ở các trạng thái như active/inactive/background; không nên dùng một mình để lập lịch công việc nền kéo dài.

Ví dụ quan sát scene trong SwiftUI:

```swift
import SwiftUI

struct SceneAwareScreen: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var lastState = "Chưa xác định"

    var body: some View {
        Text(lastState)
            .onChange(of: scenePhase) { newPhase in
                switch newPhase {
                case .active:
                    lastState = "Ứng dụng đang hoạt động"
                case .inactive:
                    lastState = "Ứng dụng tạm không hoạt động"
                case .background:
                    lastState = "Ứng dụng ở nền"
                @unknown default:
                    lastState = "Trạng thái khác"
                }
            }
    }
}
```

Ví dụ dùng biến thể `onChange(of:perform:)` để minh họa trên các hệ điều hành tương thích, chẳng hạn khi xây ứng dụng hỗ trợ iOS 16. Các overload mới có thể khác theo deployment target. Việc quan sát phase giúp lưu **trạng thái UI cần thiết**, nhưng dữ liệu nghiệp vụ quan trọng nên được ghi bền vững **khi giao dịch xảy ra**, không chờ đến sự kiện background.

### 5.3. Vòng đời scene và entry point

UIKit có thể dùng `UIApplicationDelegate`, `UISceneDelegate` và các entry point theo cấu hình dự án. SwiftUI có thể sử dụng `@main` với `App` và khai báo các `Scene` như `WindowGroup`. Hai cách không loại trừ nhau; khi tích hợp SDK yêu cầu callback từ app delegate, có cơ chế kết nối phù hợp từ ứng dụng SwiftUI.

Tuy nhiên, **không sao chép callback lifecycle giữa hai framework như thể tương đương hoàn toàn**: một app có thể có nhiều scene/window, nhiều view xuất hiện đồng thời và những thay đổi scene khác với thay đổi tiến trình toàn cục. Nơi giữ trạng thái phiên đăng nhập, hàng đợi offline hoặc bộ đồng bộ cần có quyền sở hữu tách khỏi view đang hiển thị.

## 6. Điều hướng và tổ chức nhiều màn hình

### 6.1. UIKit: UINavigationController và coordinator

UIKit thường điều hướng theo stack:

```swift
// Trong UIViewController hiện tại:
let detail = DetailViewController(documentId: selectedId)
navigationController?.pushViewController(detail, animated: true)
```

`DetailViewController(documentId:)` là lớp giả định của dự án. Cần triển khai initializer nhận ID, xác thực dữ liệu và tải phiếu từ repository. Khi luồng điều hướng lớn (đăng nhập, onboarding, quản lý quyền, phiếu chưa đồng bộ), có thể dùng **Coordinator** để chuyển quyết định dựng màn hình khỏi controller. Điều này giúp tránh để từng controller biết quá nhiều màn hình khác.

### 6.2. SwiftUI: NavigationStack và dữ liệu định danh

Với iOS 16 trở lên, `NavigationStack` hỗ trợ điều hướng theo giá trị dữ liệu:

```swift
import SwiftUI

struct DocumentItem: Identifiable {
    let id: Int
    let title: String
}

struct DocumentListScreen: View {
    let documents: [DocumentItem]

    var body: some View {
        NavigationStack {
            List(documents) { document in
                NavigationLink(value: document.id) {
                    Text(document.title)
                }
            }
            .navigationDestination(for: Int.self) { id in
                DocumentDetailScreen(documentId: id)
            }
        }
    }
}

struct DocumentDetailScreen: View {
    let documentId: Int

    var body: some View {
        Text("Phiếu #" + String(documentId))
    }
}
```

Trong ứng dụng thực tế, nên phân biệt rõ **kiểu định danh đường dẫn**, nhất là khi có nhiều loại màn hình để tránh nhầm một `Int` là mã sản phẩm, mã phiếu hay mã tài khoản. Có thể dùng một `enum Route: Hashable` và quản lý `NavigationPath` hoặc mảng route tại nơi sở hữu điều hướng phù hợp.

Deep link từ URL hoặc thông báo phải đi qua kiểm tra dữ liệu và quyền truy cập rồi mới thêm route vào stack. Không coi một route nhận từ bên ngoài là bằng chứng người dùng có quyền xem tài nguyên đó.

### 6.3. Các tiêu chí chọn cách điều hướng

| Yêu cầu | UIKit | SwiftUI |
| --- | --- | --- |
| Dự án lớn đã có coordinator, nhiều controller dùng chung | Có thể duy trì controller/coordinator hiện tại và thêm thành phần mới từng phần. | Có thể tích hợp qua hosting controller, nhưng tránh hai nguồn sự thật về stack điều hướng. |
| Ứng dụng mới hỗ trợ iOS 16+ và chủ yếu dùng luồng tiêu chuẩn | Hoàn toàn khả thi, cần tự tổ chức navigation. | `NavigationStack` thường giúp khai báo các route dễ đọc. |
| Mở màn hình từ deep link, thông báo và trạng thái đăng nhập | Dựng stack bằng router/coordinator với state trung tâm. | Đặt state điều hướng ở điểm sở hữu thích hợp rồi cập nhật path có kiểm soát. |
| SDK trả về một `UIViewController` phải present | Tích hợp trực tiếp qua UIKit. | Bọc `UIViewControllerRepresentable` hoặc present thông qua lớp bridge thích hợp. |

Điều quan trọng là có **một nơi quyết định điều hướng**, tránh vừa cập nhật route SwiftUI vừa push thêm UIKit controller cho cùng một sự kiện gây hiển thị trùng màn hình.

## 7. Kết hợp UIKit và SwiftUI trong cùng ứng dụng

Nhiều dự án có lý do thực tế để sử dụng cả hai:

- Dự án UIKit lâu năm muốn viết một màn hình mới bằng SwiftUI.
- Ứng dụng SwiftUI cần SDK chỉ cung cấp một `UIViewController` hoặc `UIView`.
- Một màn hình cần component UIKit chuyên sâu cho camera, bản đồ, trình chỉnh sửa hoặc hành vi điều khiển tùy biến.
- Đội muốn chuyển đổi dần để giảm rủi ro thay vì viết lại toàn bộ app.

### 7.1. Dùng UIHostingController để hiển thị SwiftUI từ UIKit

```swift
import UIKit
import SwiftUI

final class HostViewController: UIViewController {
    func showSwiftUIScreen() {
        let screen = Text("Phiếu kiểm kê")
            .font(.title)
            .padding()

        let host = UIHostingController(rootView: screen)
        navigationController?.pushViewController(host, animated: true)
    }
}
```

Đoạn code dùng `Text` để thể hiện cú pháp. Với màn hình thực, truyền model/dependency theo cơ chế injection và xác định rõ ai sở hữu dữ liệu. `UIHostingController` nhận nội dung SwiftUI nhưng không làm UIKit navigation tự động trở thành `NavigationStack`.

### 7.2. Dùng UIViewRepresentable để đưa UIKit view vào SwiftUI

Một `UIViewRepresentable` thực hiện việc tạo và cập nhật view UIKit. Ví dụ bọc một nhãn có khả năng cấu hình:

```swift
import SwiftUI
import UIKit

struct NativeStatusLabel: UIViewRepresentable {
    let text: String

    func makeUIView(context: Context) -> UILabel {
        let label = UILabel()
        label.numberOfLines = 0
        label.font = .preferredFont(forTextStyle: .body)
        label.adjustsFontForContentSizeCategory = true
        return label
    }

    func updateUIView(_ label: UILabel, context: Context) {
        label.text = text
    }
}
```

Sử dụng trong một SwiftUI View:

```swift
struct StatusRow: View {
    var body: some View {
        NativeStatusLabel(text: "Đã lưu trên thiết bị")
    }
}
```

- `makeUIView` tạo đối tượng UIKit tương ứng.
- `updateUIView` đồng bộ trạng thái SwiftUI sang UIKit; có thể được gọi nhiều lần, nên **idempotent** và không thực hiện side effect nặng ngoài ý muốn.
- Nếu view UIKit có delegate hoặc callback cần phát dữ liệu trở lại SwiftUI, sử dụng `Coordinator` hoặc binding phù hợp và bảo đảm hủy subscription đúng vòng đời.

Với một SDK cung cấp **UIViewController** thay vì UIView, dùng `UIViewControllerRepresentable` và các phương thức `makeUIViewController`/`updateUIViewController`. Việc bọc view không tự động xin quyền camera, dừng phiên AVFoundation hoặc xử lý lifecycle SDK — những trách nhiệm đó vẫn phải được thực hiện.

### 7.3. Các vấn đề cần kiểm tra khi lai ghép

| Vấn đề | Triệu chứng | Giải pháp thiết kế |
| --- | --- | --- |
| Hai nguồn state | UIKit cập nhật một giá trị, SwiftUI hiển thị giá trị khác. | Đặt state tại model/repository được chia sẻ; quy định hướng cập nhật. |
| Callback bị giữ lâu | Dismiss màn hình nhưng SDK còn giữ delegate/closure. | Quyền sở hữu rõ; dùng weak khi cần và dừng session/hủy đăng ký tường minh. |
| Update lặp | `updateUIView` bị gọi nhiều lần và mỗi lần tạo một network request. | Không thực hiện side effect ở hàm cập nhật; dùng state machine/task owner thích hợp. |
| Điều hướng trùng | Đã present UIKit controller lại đồng thời push SwiftUI route. | Một coordinator/router chủ trì hành động điều hướng. |
| Kích thước và safe area | View bị tràn, modal không đúng chiều cao, nội dung che bởi thanh điều hướng. | Kiểm thử layout, constraints, sizing, environment và safe area ở cả hai lớp. |
| Trợ năng mất liên tục | VoiceOver đọc lặp hoặc focus nhảy sau khi chuyển UIKit/SwiftUI. | Gán accessibility semantics phù hợp, quản lý focus và thử trên thiết bị thật. |

Không nên tạo một lớp bridge chỉ để bọc lại mọi control đã có tương đương trong SwiftUI. Chỉ bọc khi có **giá trị kỹ thuật hoặc nhu cầu tái sử dụng rõ ràng**.

## 8. Lựa chọn tổ chức giao diện theo bối cảnh dự án

### 8.1. Khung câu hỏi trước khi chọn

Trước khi quyết định phần UI mới dùng UIKit, SwiftUI hay kết hợp, cần làm rõ:

1. **Deployment target:** phiên bản iOS thấp nhất và những API thực sự cần; cần fallback nào?
2. **Mã nguồn hiện có:** nhiều màn hình UIKit/Storyboard, coordinator và native SDK phải giữ hay ứng dụng hoàn toàn mới?
3. **Thành phần chuyên biệt:** camera, video, bản đồ, PDF, biểu đồ, BLE, gesture hay thư viện chỉ có UIKit?
4. **Độ phức tạp tương tác:** danh sách nhiều kiểu cell, kéo thả, điều hướng sâu, animation và accessibility.
5. **Trạng thái nghiệp vụ:** có dữ liệu offline, pending sync, lỗi có thể thử lại hoặc trạng thái nhiều màn hình không?
6. **Năng lực đội:** kinh nghiệm UIKit/SwiftUI, kiểm thử, công cụ debug, mức độ tự động hóa CI.
7. **Chi phí bảo trì:** phạm vi refactor, rủi ro regression, khối lượng wrapper, yêu cầu tích hợp SDK mới.

### 8.2. So sánh thực dụng

| Bối cảnh | Hướng cân nhắc | Lý do |
| --- | --- | --- |
| Ứng dụng mới, giao diện thông thường, hỗ trợ iOS tương đối mới | **SwiftUI-first** | Có thể rút gọn mã bố cục và thể hiện state bằng cách khai báo. |
| Sản phẩm UIKit lớn đang vận hành, nhiều luồng được kiểm thử ổn định | **UIKit-first + thêm SwiftUI theo feature** | Giảm chi phí viết lại, giữ luồng điều hướng và SDK hiện hữu. |
| Cần thành phần UIKit/native SDK chưa có API SwiftUI đủ đáp ứng | **Kết hợp** | Bọc thành phần chuyên biệt, dùng SwiftUI cho phần còn lại nếu hợp lý. |
| Màn hình có layout tùy biến mạnh, gesture và hành vi hiệu năng đặc thù | **PoC cả hai** | Khả năng triển khai và hiệu năng thực tế quan trọng hơn tuyên bố chung. |
| Phải hỗ trợ iOS cũ và API SwiftUI mới không khả dụng | **UIKit hoặc fallback tương thích** | Deployment target quyết định khả năng dùng API, không chỉ thói quen đội. |
| Dự án Flutter, React Native hoặc Kotlin Multiplatform | **Phụ thuộc kiến trúc được chọn** | UI có thể do framework chung quản lý; UIKit/SwiftUI vẫn có thể dùng cho native screens/bridges. |

Một ứng dụng không cần nhất quán tuyệt đối về **framework** ở mọi màn hình, nhưng nên nhất quán về **navigation, state ownership, design system, accessibility và hợp đồng dữ liệu**.

### 8.3. Một ma trận quyết định minh họa

Giả sử nhóm đang xây ứng dụng kiểm kê, đã có 40 màn hình UIKit ổn định, cần thêm màn hình tổng hợp phiếu và màn hình chụp ảnh có SDK cung cấp `UIViewController`. Đội có thể đánh giá:

| Tiêu chí | UIKit tiếp tục | SwiftUI viết lại toàn bộ | UIKit + SwiftUI theo feature |
| --- | --- | --- | --- |
| Tái sử dụng mã đang hoạt động | Cao | Thấp | Cao |
| Rủi ro regression ngắn hạn | Thường thấp hơn | Cao do phạm vi viết lại | Trung bình nếu bridge được kiểm soát |
| Tạo UI đơn giản mới | Có thể nhiều mã hơn | Thuận tiện | Thuận tiện ở feature mới |
| Tích hợp SDK camera cung cấp controller | Trực tiếp | Cần bridge | Trực tiếp hoặc bridge chọn lọc |
| Chi phí onboarding đội | Dựa vào kỹ năng UIKit hiện tại | Cần chuyển đổi diện rộng | Cần chuẩn chung cho hai mô hình |
| Lộ trình dài hạn | Tiếp tục UIKit ổn định | Rủi ro lớn để thay toàn bộ | Cho phép di chuyển có kiểm chứng |

Đây là **đánh giá định tính theo tình huống**, không phải bảng chấm điểm đúng cho mọi sản phẩm. Với dự án khởi đầu hoàn toàn mới, team thành thạo SwiftUI và ít SDK legacy, kết luận có thể đảo ngược.

### 8.4. Proof of Concept (PoC) trước quyết định lớn

Thay vì tranh luận theo sở thích, hãy thử một feature nhỏ có:

- Danh sách nhiều mục, tìm kiếm/lọc và trạng thái tải/rỗng/lỗi.
- Màn hình chi tiết, điều hướng ngược và deep link.
- Lưu cục bộ, đồng bộ khi có mạng và báo trạng thái chờ.
- Một native SDK quan trọng, ví dụ camera hoặc trình quét mã.
- Dynamic Type, VoiceOver và Reduce Motion.
- Kiểm thử trên phiên bản iOS thấp nhất, thiết bị tầm trung và bản Release.

Ghi rõ **thời gian triển khai, số vấn đề tương thích, hiệu năng, khó khăn debug, chất lượng test và độ phức tạp bảo trì**. Một PoC giúp quyết định kỹ thuật, không thay thế kiểm thử toàn bộ ứng dụng.

## 9. SDK gốc, quyền truy cập và tác vụ nền trong kiến trúc UI

### 9.1. Camera, Photos và các SDK iOS

Với ứng dụng cần chụp ảnh:

- **Camera trực tiếp:** có thể dùng AVFoundation, quyền camera, mô tả mục đích sử dụng trong `Info.plist` và điều khiển session camera theo vòng đời.
- **Chọn ảnh từ thư viện:** có thể sử dụng Photos picker phù hợp như `PhotosPicker` trong SwiftUI hoặc `PHPickerViewController` từ PhotosUI khi thích hợp. Chọn ảnh qua picker hệ thống có cơ chế riêng và không đồng nghĩa luôn cần xin quyền truy cập **toàn bộ** thư viện ảnh.
- **SDK chỉ hỗ trợ UIKit:** bọc controller/view native khi dùng SwiftUI; hủy session, delegate và callback theo hợp đồng SDK.
- **Tác vụ xử lý ảnh:** giải mã/thu nhỏ ở nơi thích hợp, không giữ hàng chục ảnh độ phân giải đầy đủ trong state của mỗi view.

Ví dụ về tên khóa quyền trong `Info.plist`: `NSCameraUsageDescription` cho ứng dụng truy cập camera; các quyền Photos/vị trí/microphone khác có khóa và phạm vi riêng theo API thực sự sử dụng. **Khai báo chuỗi mô tả không tự cấp quyền**: ứng dụng vẫn cần kiểm tra trạng thái và xin quyền bằng API đúng thời điểm.

### 9.2. Offline-first: UI không sở hữu hàng đợi dữ liệu

Với phiếu kiểm kê tạo ở vùng mất mạng:

1. Người dùng chọn **Lưu**; view/controller gửi yêu cầu đến use case.
2. Repository xác thực và ghi phiếu xuống cơ sở dữ liệu cục bộ.
3. UI nhận state **“Đã lưu trên thiết bị · Chờ đồng bộ”** nếu ghi cục bộ thành công.
4. Bộ đồng bộ được điều phối độc lập với màn hình, dùng ID và dữ liệu bền vững.
5. Sau khi máy chủ xác nhận, repository cập nhật trạng thái **“Đã đồng bộ”**; UI đang quan sát thể hiện state mới.

```mermaid
flowchart TD
    A["UIKit/SwiftUI: người dùng bấm Lưu"] --> B["Use case kiểm tra dữ liệu"]
    B --> C{"Ghi local thành công?"}
    C -->|Không| D["UI: Chưa lưu được · Thử lại"]
    C -->|Có| E["Repository: phiếu chờ đồng bộ"]
    E --> F["UI: Đã lưu trên thiết bị"]
    E --> G["Bộ đồng bộ theo điều kiện hệ thống"]
    G -->|Server xác nhận| H["Repository: đã đồng bộ"]
    H --> I["UI đang mở tự cập nhật trạng thái"]
    G -->|Lỗi| J["Giữ dữ liệu local · chờ thử lại"]
```

Framework UI không làm công việc nền trở nên **luôn chạy**. Trên iOS, hệ điều hành kiểm soát việc trì hoãn/đình chỉ/chấm dứt tiến trình; `BGTaskScheduler`, background `URLSession` hoặc các background mode hợp lệ có điều kiện áp dụng riêng. Không dùng `onDisappear`, `viewWillDisappear` hoặc một `Task` trong view làm cơ chế duy nhất để đảm bảo đồng bộ lâu dài.

### 9.3. Thao tác bất đồng bộ và MainActor

UIKit UI và cập nhật trạng thái giao diện SwiftUI cần được điều phối đúng luồng/actor. Với Swift Concurrency, model điều khiển state UI có thể khai báo `@MainActor` như ví dụ ở phần 4, trong khi repository thực hiện I/O bất đồng bộ. Không chặn main actor bằng việc xử lý ảnh lớn, đọc file lớn hoặc vòng lặp tính toán nặng.

Khi người dùng đóng màn hình giữa lúc tải dữ liệu:

- Tác vụ gắn riêng với UI có thể bị hủy và không nên còn cập nhật một view đã rời đi.
- Tác vụ ghi cục bộ quan trọng có thể cần được bảo đảm hoàn tất theo cơ chế bền vững trước khi UI báo thành công.
- Đồng bộ dài hạn phải được quản lý ở lớp thích hợp, có khả năng phục hồi khi tiến trình bị chấm dứt.

**Không nhầm** cancellation của một task UI với rollback một giao dịch dữ liệu đã ghi; phải xác định rõ khả năng hủy và điều kiện thành công ở tầng nghiệp vụ.

## 10. Trợ năng và thiết kế đáp ứng

UIKit và SwiftUI đều có công cụ hỗ trợ trải nghiệm cho người dùng có nhu cầu khác nhau. Một màn hình phù hợp trên iPhone kích thước lớn chưa chắc đọc được khi bật Dynamic Type lớn, VoiceOver hoặc giao diện chạy trên iPad.

### 10.1. Trường hợp cần thử

| Yêu cầu | UIKit | SwiftUI |
| --- | --- | --- |
| **Dynamic Type** | Dùng preferred text styles, thiết lập hỗ trợ tự điều chỉnh font, tránh constraint cố định gây cắt chữ. | Dùng các text styles, layout thích ứng, hạn chế khóa kích thước chữ cứng. |
| **VoiceOver** | Cấu hình accessibility label/value/hint/traits và thứ tự focus hợp lý. | Dùng accessibility modifiers, nhóm/tách thành phần đúng ý nghĩa, xem xét focus. |
| **Reduce Motion** | Giảm/loại animation không thiết yếu theo thiết lập trợ năng khi thích hợp. | Tôn trọng thiết lập môi trường, có phương án thay thế chuyển động. |
| **Dark Mode** | Sử dụng màu semantic/dynamic colors, ảnh phù hợp và kiểm tra tương phản. | Dùng semantic styles/colors và environment; tránh chỉ báo trạng thái chỉ bằng màu. |
| **Thiết bị lớn / xoay màn hình** | Auto Layout, size classes, safe area, adaptive presentation. | Stack/layout linh hoạt, adaptive containers, safe area và size classes. |
| **Chạm và phản hồi** | Kiểm tra touch targets, trạng thái nhấn, tránh nút quá nhỏ. | Kiểm tra hit area, button style, trạng thái disabled và phản hồi trực quan. |

Không dùng **chỉ màu xanh** để biểu thị “đã đồng bộ” hoặc **chỉ haptic** để xác nhận lưu. Trạng thái có ý nghĩa phải có nhãn hoặc cách tiếp cận tương đương khi người dùng không nhìn rõ, không cảm nhận rung hoặc sử dụng trình đọc màn hình.

### 10.2. SwiftUI tự thích ứng không đồng nghĩa tự đạt trợ năng

SwiftUI có nhiều semantics mặc định hữu ích nhưng một custom control vẫn có thể gây lỗi:

- Text bị cắt khi cỡ chữ lớn.
- Nhiều biểu tượng nằm sát nhau tạo vùng chạm quá nhỏ.
- VoiceOver đọc “Button” nhưng không mô tả hành động.
- Dùng `onTapGesture` trên một hình trang trí thay cho `Button` có ý nghĩa.
- Animation tự động làm thay đổi vị trí focus hoặc khiến người dùng mất định hướng.

UIKit cũng có rủi ro tương tự khi tự xây custom view. Vì vậy phải kiểm thử trên **VoiceOver, Dynamic Type, Reduce Motion**, màn hình nhỏ và thiết bị thật cho những luồng nghiệp vụ chính.

## 11. Kiểm thử, hiệu năng và công cụ quan sát

### 11.1. Kiểm thử theo tầng

| Tầng | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit test cho model/use case | Kiểm tra chuyển trạng thái và quy tắc nghiệp vụ. | Lưu cục bộ thành công → chờ đồng bộ; lỗi lưu → giữ dữ liệu và cho thử lại. |
| Test repository | Kiểm tra lưu/đọc, migration và gửi lại. | Nâng cấp ứng dụng khi có phiếu chưa gửi, không nhân bản phiếu. |
| Kiểm thử UI | Điều hướng, tương tác, nhãn lỗi, loading, quyền và trợ năng. | Từ danh sách mở chi tiết, bấm Lưu, xác nhận trạng thái offline. |
| Kiểm thử SDK trên thiết bị | Camera, BLE, Photos, permissions và callback lifecycle. | Từ chối quyền camera, chuyển nền khi đang quét rồi quay lại. |
| Kiểm thử phát hành | Hiệu năng, signing, entitlements, tối ưu hóa và lỗi chỉ xuất hiện ở Release. | Build ứng viên phát hành và chạy trên các iPhone/iPad mục tiêu. |

Framework UI không thay đổi yêu cầu **test end-to-end**. SwiftUI view gọn hơn nhưng dữ liệu offline có thể vẫn lỗi; UIKit controller được test đầy đủ nhưng một native SDK có thể hoạt động khác ở bản Release.

### 11.2. Công cụ thực tế

- **Xcode Previews** hữu ích để kiểm tra nhiều trạng thái SwiftUI (và một số tình huống UIKit được bọc), nhưng không thay thế việc chạy app đầy đủ.
- **XCTest / XCUITest** kiểm tra unit/UI theo khả năng cấu hình dự án.
- **Instruments** hỗ trợ quan sát thời gian CPU, allocation, memory và các vấn đề liên quan.
- **Xcode View Debugger** và các công cụ debug giúp xem cấu trúc view, bố cục và constraint của giao diện.
- **Accessibility Inspector** và VoiceOver thật hỗ trợ xem vấn đề nhãn, thứ tự đọc và focus.
- **Crash logs/dSYM** cần được lưu đúng bản build để symbolicate lỗi phát sinh sau phát hành.

Khi kiểm thử hiệu năng, phải ghi thiết bị, iOS, dữ liệu, cấu hình build, phiên bản SDK và kết quả. Không so sánh “SwiftUI nhanh hơn UIKit” từ một animation trên simulator rồi khái quát cho toàn bộ ứng dụng.

### 11.3. Những tín hiệu cần đo

- Thời gian mở màn hình danh sách và thời gian phản hồi thao tác.
- Độ ổn định khung hình khi cuộn danh sách nhiều item hoặc mở camera.
- Mức đỉnh bộ nhớ khi hiển thị ảnh lớn, đóng/mở màn hình liên tục.
- Số request bị lặp do view lifecycle/state thay đổi.
- Tỷ lệ lỗi khi lưu offline, hủy tác vụ giữa chừng hoặc gửi lại.
- Số lỗi trợ năng ảnh hưởng việc tìm, chọn và xác nhận hành động.

Nếu có hiện tượng bộ nhớ tăng khi mở/đóng màn hình, cần kiểm tra listener, delegate, closure capture, task và các vòng strong reference, không kết luận rằng một trong hai framework tự động tạo memory leak.

## 12. Những lỗi tổ chức giao diện thường gặp

| Sai lầm | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Chuyển toàn bộ UIKit sang SwiftUI chỉ vì muốn dùng cú pháp mới. | Chi phí viết lại lớn, rủi ro regression và đứt luồng SDK cũ. | Lập tiêu chí sản phẩm, thử feature nhỏ và chuyển đổi theo lộ trình có kiểm thử. |
| View SwiftUI gọi API trong `body` hoặc khởi tạo model không ổn định. | Request lặp, state bị reset, khó dự đoán kết quả. | Đưa side effect ra task/use case và đặt state ở nơi sở hữu phù hợp. |
| UIKit controller giữ cả network/database/navigation/permission. | Khó unit test, controller lớn và rò rỉ lifecycle. | Tách presentation state, repository/service và điều hướng. |
| Dùng `@State` để giữ phiếu nghiệp vụ offline. | Mất dữ liệu khi tiến trình kết thúc hoặc view đổi identity. | Ghi vào cơ sở dữ liệu/file bền vững; UI chỉ phản ánh trạng thái. |
| Bọc UIKit view nhưng làm công việc nặng mỗi lần `updateUIView`. | Hành vi lặp, lag, lỗi callback. | Update idempotent; service/Task riêng điều phối side effect. |
| Dùng `onDisappear` làm cơ chế duy nhất để lưu hoặc đồng bộ. | Mất dữ liệu khi iOS chấm dứt app mà không gọi callback mong đợi. | Ghi bền vững theo giao dịch và thiết kế background work theo hệ điều hành. |
| Cố định kích thước text và chỉ dùng màu/haptic để báo lỗi. | Trợ năng kém, người dùng có thể không hiểu kết quả. | Dynamic Type, nhãn rõ, VoiceOver và phương án giảm chuyển động. |
| Kết hợp NavigationStack và UINavigationController không có chủ sở hữu. | Stack trùng, Back không nhất quán, deep link mở sai màn hình. | Chọn một nguồn state điều hướng và lớp bridge rõ ràng. |

## 13. Tình huống quyết định: ứng dụng kiểm kê trên iPhone

**Giả định học tập:** một doanh nghiệp đã có ứng dụng iOS UIKit dùng `UINavigationController` với 30 màn hình, tích hợp máy quét mã qua SDK cung cấp `UIViewController`. Nhóm cần thêm màn hình “Phiếu chờ đồng bộ” hiển thị danh sách có tìm kiếm, trạng thái offline và chức năng chia sẻ báo cáo. Yêu cầu hỗ trợ iOS 16 trở lên và không được làm gián đoạn luồng quét mã đang hoạt động.

### 13.1. Phân tích

- **Yêu cầu tương thích:** iOS 16 trở lên cho phép dùng `NavigationStack` ở các màn hình SwiftUI nếu phù hợp.
- **Tài sản hiện có:** 30 màn hình UIKit, coordinator và SDK scanner đã hoạt động; viết lại toàn bộ không mang lại giá trị tương xứng ngay.
- **Giao diện mới:** danh sách trạng thái và bộ lọc tương đối phù hợp với SwiftUI.
- **SDK máy quét:** vẫn có thể dùng controller UIKit hiện tại qua coordinator hoặc representable khi cần.
- **Dữ liệu offline:** repository hiện hữu phải tiếp tục là nguồn sự thật; UI không được quản lý trực tiếp hàng đợi đồng bộ.
- **Rủi ro kiểm thử:** kết hợp hai hệ UI có thể phát sinh vấn đề focus, navigation, vòng đời SDK và task; cần test chéo.

### 13.2. Phương án hợp lý

Một hướng là **giữ UIKit cho luồng hiện hữu**, xây feature “Phiếu chờ đồng bộ” bằng SwiftUI, đưa vào navigation hiện tại bằng `UIHostingController`, inject repository/use case qua model rõ quyền sở hữu. Màn hình mới hiển thị state từ repository; coordinator UIKit xử lý điều hướng đến scanner khi người dùng chọn chức năng đã có.

Đây là lựa chọn **minh họa theo bối cảnh**, không phải kết luận rằng SwiftUI luôn tốt hơn cho danh sách. Nếu PoC cho thấy chi phí bridge cao hơn lợi ích, nhóm có thể tiếp tục dùng UIKit cho feature đó.

### 13.3. Điều kiện nghiệm thu

| ID | Điều kiện | Phép thử |
| --- | --- | --- |
| UX-01 | Danh sách phiếu phân biệt “Đã đồng bộ”, “Đã lưu trên thiết bị” và “Lỗi đồng bộ”. | Tắt mạng, tạo phiếu, mở lại màn hình và kiểm tra trạng thái. |
| UX-02 | Không mất phiếu khi iOS chấm dứt app. | Lưu local, kết thúc tiến trình trong điều kiện thử, khởi động lại và đọc từ DB. |
| UX-03 | Quét mã tiếp tục dùng được sau khi đóng/mở SwiftUI feature. | Mở scanner, cấp/từ chối quyền, rời/đến màn hình nhiều lần. |
| UX-04 | Không có hai stack điều hướng mâu thuẫn. | Đi từ màn hình chính đến danh sách, chi tiết, scanner và quay về. |
| UX-05 | VoiceOver và Dynamic Type hỗ trợ các hành động chính. | Thử text lớn, thứ tự focus, nhãn nút và trạng thái. |
| UX-06 | Release không phát sinh hồi quy rõ ràng. | Test trên iPhone thật, phiên bản iOS thấp nhất, bản build Release. |

## 14. Bài tập thực hành

Một nhóm bắt đầu ứng dụng giao hàng trên iOS với các chức năng: danh sách đơn, màn hình chi tiết, chụp ảnh xác nhận giao, lưu offline, đồng bộ khi có mạng và hiển thị trạng thái cho nhân viên. Nhóm có kỹ năng SwiftUI tốt nhưng SDK chữ ký điện tử của đối tác chỉ cung cấp `UIViewController`. Sản phẩm phải hỗ trợ iOS 16 trở lên, VoiceOver và khả năng khôi phục dữ liệu khi bị dừng tiến trình.

Hãy:

1. Đề xuất **UIKit-first, SwiftUI-first hay hybrid** cho giao diện và giải thích theo yêu cầu sản phẩm, deployment target và native SDK.
2. Vẽ sơ đồ phân quyền sở hữu **View/Controller → State/ViewModel → Use case → Repository → Local DB / Sync engine**.
3. Chọn nơi giữ **bộ lọc danh sách**, **đơn giao hàng chưa đồng bộ**, **trạng thái camera** và **tác vụ gửi nền**; giải thích vì sao bốn loại state không nên có cùng vòng đời.
4. Viết pseudocode hoặc Swift cho một màn hình thể hiện trạng thái “Đang lưu”, “Đã lưu trên thiết bị · Chờ đồng bộ”, “Đã đồng bộ” và “Lưu thất bại”.
5. Mô tả cách tích hợp SDK chữ ký điện tử dạng UIViewController khi giao diện chính dùng SwiftUI; phải đề cập callback, cancellation và quản lý quyền.
6. Đề xuất ít nhất sáu trường hợp kiểm thử, gồm offline, thoát/khởi động lại app, quyền camera bị từ chối, VoiceOver, Dynamic Type và bản Release.

### Gợi ý tự đối chiếu

- **SwiftUI-first + bridge UIKit** là phương án đáng thử với đội mới và iOS 16+, nhưng cần PoC SDK chữ ký; nếu bridge quá phức tạp, có thể giữ một luồng UIKit chuyên biệt.
- Bộ lọc hiển thị thuộc **UI state**; đơn hàng cần tồn tại sau khi app đóng thuộc **repository/database**; phiên camera thuộc **session/adapter native có lifecycle riêng**; đồng bộ thuộc **service và cơ chế nền phù hợp iOS**.
- Trạng thái “Đã đồng bộ” chỉ xuất hiện khi có xác nhận theo hợp đồng nghiệp vụ; ghi local thành công không đủ để khẳng định đã gửi lên máy chủ.
- Một màn hình SwiftUI có thể chứa `UIViewControllerRepresentable` cho SDK, nhưng phải thiết kế nơi tạo/hủy controller, delegate, callback và cách trả kết quả.
- Kiểm thử cần bao gồm OS thấp nhất được hỗ trợ và iPhone thật; simulator không thay thế mọi hành vi quyền/phần cứng/nền.

## 15. Checklist lựa chọn và tổ chức giao diện iOS

- [ ] Đã phân biệt UIKit imperative và SwiftUI declarative, hiểu cả hai đều là UI gốc.
- [ ] Deployment target và các API SwiftUI/UIKit dự định dùng đã được kiểm tra tính khả dụng.
- [ ] Đã xem xét mã UIKit hiện hữu, SDK native, kỹ năng đội và yêu cầu hiệu năng/trợ năng.
- [ ] Có một nguồn sự thật cho dữ liệu nghiệp vụ và một chủ sở hữu rõ ràng cho state UI.
- [ ] SwiftUI không thực hiện side effect quan trọng trong `body`; các model/task có lifecycle hợp lý.
- [ ] UIViewController không ôm cả nghiệp vụ, mạng, cơ sở dữ liệu và điều hướng không kiểm soát.
- [ ] Nếu dùng hybrid, bridge UIKit/SwiftUI rõ trách nhiệm, cập nhật idempotent và không điều hướng hai lần.
- [ ] Callback/delegate/Task của SDK được hủy khi phù hợp, không làm mất giao dịch cần bền vững.
- [ ] Dữ liệu offline được ghi ở repository/database; UI chỉ phản ánh kết quả và trạng thái đồng bộ.
- [ ] Quyền camera/Photos và các capability được xin theo API, thử cả trường hợp bị từ chối.
- [ ] Dynamic Type, VoiceOver, Reduce Motion, layout iPhone/iPad và quyền riêng tư được kiểm thử.
- [ ] Đã thử bản Release trên thiết bị thật, ghi nhận hiệu năng, memory và crash với symbol phù hợp.
- [ ] Quyết định framework có bằng chứng từ yêu cầu, PoC và kế hoạch bảo trì, không chỉ từ sở thích cá nhân.

**Ghi nhớ:** UIKit cung cấp khả năng kiểm soát giao diện theo các đối tượng và callback đã trưởng thành; SwiftUI giúp biểu đạt UI như kết quả của trạng thái. Trong ứng dụng iOS thực tế, lựa chọn tốt là lựa chọn **giữ dữ liệu đúng vòng đời, tích hợp SDK gốc an toàn, đáp ứng trải nghiệm người dùng và có thể bảo trì, kiểm thử, phát hành ổn định**.
