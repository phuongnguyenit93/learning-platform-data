# Quản lý delegate, callback và vòng tham chiếu trong giao diện

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **delegate**, **callback bằng closure/lambda**, **listener**, **observer**, **subscription** và **task bất đồng bộ** khi kết nối các đối tượng giao diện.
2. Vẽ đồ thị **ownership** để xác định ai giữ mạnh/yếu ai, phân biệt **retain cycle của Swift ARC** với **memory leak do tham chiếu còn sống của Android/Kotlin**.
3. Viết delegate UIKit theo protocol, dùng **weak** khi thích hợp, giải thích trường hợp dùng **unowned** và chọn thời điểm giải phóng đối tượng.
4. Quản lý closure, NotificationCenter observer, Combine subscription và Swift concurrency Task mà không giữ màn hình đã đóng hoặc cập nhật sai UI.
5. Dọn dẹp Android View listeners, callbacks của SDK, Handler/Runnable, Fragment ViewBinding và Flow collector theo đúng **vòng đời view/Activity/Fragment**.
6. Tránh lỗi callback sau navigation, kết quả đến muộn, stale account, duplicate event và cập nhật state sau khi view không còn tồn tại.
7. Viết kiểm thử và sử dụng **Memory Graph, Instruments, Android Memory Profiler** để xác nhận object được giải phóng, listener đã hủy và nghiệp vụ không bị xử lý trùng.

**Bối cảnh:** Trong module phát triển ứng dụng di động, một màn hình nhập biên bản cần báo cho màn hình danh sách khi người dùng bấm Lưu, nghe thay đổi phiên đăng nhập, lấy ảnh từ SDK, quan sát dữ liệu ngoại tuyến và cập nhật thanh trạng thái đồng bộ. Những callback này có thể tiếp tục tồn tại sau khi người dùng chuyển màn hình hoặc ứng dụng vào nền. Vấn đề không chỉ là tốn bộ nhớ; một màn hình cũ còn nhận sự kiện có thể gửi báo cáo bằng tài khoản sai, phát hai lần thông báo hoặc ghi trạng thái “Đã lưu” không đúng.

## 1. Bắt đầu từ quan hệ giữa các đối tượng

Giả sử một ứng dụng **FieldReports** có:

- **ReportListViewController** trên iOS hoặc **ReportListFragment** trên Android: hiển thị danh sách biên bản.
- **ReportEditor**: nhập nội dung, chụp ảnh và phát sự kiện người dùng muốn lưu/hủy.
- **ReportViewModel**: giữ state màn hình, gọi use case.
- **ReportRepository**: lưu cục bộ và điều phối đồng bộ.
- **SessionStore**: cung cấp tài khoản đang dùng.
- **Camera/picker SDK**: trả kết quả bất đồng bộ.
- **SyncCoordinator**: chạy công việc có thể tồn tại lâu hơn một màn hình.

Những liên kết nên có hợp đồng khác nhau.

| Nhu cầu | Cơ chế thích hợp | Ai sở hữu dữ liệu thật? |
| --- | --- | --- |
| Editor báo người dùng bấm Lưu | Delegate hoặc closure/lambda | Use case/repository xác nhận lưu |
| Nút được nhấn | UIKit target-action, Android OnClickListener | Màn hình phát ý định hành động |
| Picker trả URI/ảnh | Completion callback, delegate hoặc Activity Result API | Component/adapter kiểm tra và lưu kết quả |
| Session thay đổi, nhiều màn hình quan tâm | Observable session state; notification/event nếu có lý do | SessionStore |
| Danh sách dữ liệu thay đổi | Publisher/Flow/observable model | Repository hoặc một nguồn state đáng tin |
| Work nền hoàn tất | Repository phát state đã lưu/đồng bộ | Local store và kết quả máy chủ |
| Tải dữ liệu xong khi màn hình đã đóng | Cần scope, cancellation và chính sách xử lý kết quả | Scope nghiệp vụ hoặc màn hình tùy loại công việc |

**Quy tắc:** Delegate và callback **vận chuyển sự kiện**, không chứng minh dữ liệu đã bền vững. Một callback `didTapSave` không tương đương `saveSucceeded`.

### 1.1. Bản đồ ownership

```mermaid
flowchart TD
    P["Màn hình cha / Coordinator"] -->|"strong khi đang trình bày"| E["Editor"]
    E -->|"weak delegate (UIKit)"| P
    E -->|"callback tới owner"| VM["ViewModel / Use case"]
    VM -->|"dependency"| R["Repository"]
    R -->|"ghi/đọc"| DB["Local DB + Outbox"]
    R -->|"network theo scope phù hợp"| API["Backend"]
    S["SessionStore sống lâu"] -. "event/stream" .-> O["Subscription của màn hình"]
    O -. "hủy đúng lúc" .-> P
```

Mũi tên trong sơ đồ mô tả một thiết kế, không phải mọi ViewController đều bắt buộc có thuộc tính strong tới editor. Hệ thống presentation/navigation của UIKit cũng có cơ chế giữ view controller. Quan trọng là **đối tượng sống lâu không vô tình giữ lại màn hình đã kết thúc trách nhiệm**.

## 2. Delegate, closure và listener không phải cùng một khái niệm

### 2.1. Delegate là một hợp đồng phối hợp

**Delegation** thường dùng protocol/interface để một đối tượng ủy quyền xử lý sự kiện hoặc quyết định cho một đối tượng khác.

Ví dụ iOS:

- `UITableViewDelegate` nhận sự kiện tương tác của bảng.
- `UITextFieldDelegate` điều chỉnh hành vi trường nhập.
- `UNUserNotificationCenterDelegate` xử lý notification hệ thống.
- Protocol tự định nghĩa `ReportEditorDelegate` nhận hành động Lưu/Hủy.

Một delegate thường phù hợp khi có **một bên nhận đã biết**, nhiều phương thức liên quan hoặc cần phản hồi quyết định theo hợp đồng.

### 2.2. Closure/callback là một giá trị hàm

Một closure Swift hay lambda Kotlin có thể được giữ trong thuộc tính, truyền vào hàm hoặc dùng làm completion handler. Nó tiện cho một hành động đơn giản:

```text
ReportEditor.onSaveRequested = callback(reportDraft)
```

Điểm cần quản lý là **closure còn sống bao lâu** và **nó capture đối tượng nào**. Một closure được lưu trong object sống lâu có thể giữ lại UI owner dù callback không còn được gọi.

### 2.3. Listener/observer/subscription

**Listener** thường là đối tượng hoặc hàm đăng ký để nhận event từ View/SDK. **Observer** nhận thông báo/event theo API. **Subscription** là handle đại diện cho một luồng quan sát và thường có thao tác **cancel/remove/dispose**.

Các cơ chế này không tự giống nhau về ownership:

| Cơ chế | Ví dụ | Điều phải đọc từ tài liệu |
| --- | --- | --- |
| Protocol delegate | UIKit delegate, SDK delegate | Delegate được giữ **weak hay strong**, cần gán khi nào |
| Closure property | `onSaveRequested` | Chủ sở hữu closure, capture list, thời điểm xóa |
| Completion handler | Gọi mạng, animation, picker | Có gọi một lần không, thread/actor nào, có thể hủy không |
| NotificationCenter observer | `addObserver` | Observer token, block capture, queue và cleanup |
| Combine publisher | `.sink`, `AnyCancellable` | Cancellable do ai giữ, sink closure giữ ai |
| Swift concurrency Task | `Task { ... }` | Task handle, actor isolation, cancellation, lifetime qua `await` |
| Android listener | `setOnClickListener`, `addTextChangedListener` | Listener bị View/SDK giữ trong bao lâu, remove thế nào |
| Flow/LiveData | `collect`, `observe` | LifecycleOwner/scope và điểm hủy observer |

**Đừng suy từ tên “delegate” rằng chắc chắn weak.** Với mỗi SDK phải xem khai báo/thỏa thuận cụ thể.

## 3. Sự khác biệt quan trọng: ARC trên iOS và GC trên Android

### 3.1. Swift ARC và retain cycle

Swift sử dụng **Automatic Reference Counting (ARC)** cho các instance tham chiếu. ARC tăng/giảm số tham chiếu mạnh tới object; khi không còn strong reference và các điều kiện quản lý bộ nhớ phù hợp, object được giải phóng.

Vòng tham chiếu mạnh điển hình:

```text
Parent ── strong ──> Child
   ▲                   │
   └──── strong ───────┘
```

Nếu cả hai object chỉ còn giữ nhau, ARC **không tự phá vòng tham chiếu mạnh**. Hệ quả có thể gồm:

- `deinit` không được gọi;
- View controller, ảnh lớn và subscription bị giữ trong bộ nhớ;
- Callback tiếp tục chạy sau khi người dùng rời màn hình;
- Thông tin phiên cũ còn bị tham chiếu.

**weak** hoặc **unowned** phá vòng tham chiếu theo các hợp đồng khác nhau.

### 3.2. Android/Kotlin và garbage collector

Trên Android, Java/Kotlin managed objects được thu gom rác dựa trên **tính còn được tham chiếu từ những gốc còn sống (GC roots)**, không đơn thuần dựa vào đếm strong reference như ARC.

```text
Activity A ──> View B ──> Listener C ──> Activity A
```

Chu trình này **có thể được GC thu hồi nếu toàn bộ nhóm không còn đường tham chiếu từ GC roots**. Vì vậy không đúng khi nói “Kotlin cứ có vòng tham chiếu là rò rỉ”.

Rò rỉ thường xuất hiện khi có đường giữ từ object sống lâu:

```text
Application singleton / SDK manager / static collection
    └── strong listener
            └── strong Activity hoặc Fragment View
```

Nếu listener không được hủy, singleton có thể khiến UI owner không được GC. Android còn có rủi ro khi `Handler`, `Runnable`, callback native hoặc tác vụ bất đồng bộ vẫn đang được giữ bởi queue/service sống lâu.

### 3.3. Bảng đối chiếu

| Vấn đề | Swift/UIKit | Kotlin/Android Views |
| --- | --- | --- |
| Cơ chế bộ nhớ managed | ARC | Garbage collector |
| Chu trình mạnh đơn độc | Có thể tạo **retain cycle** | Có thể được GC nếu không còn reachable |
| Mấu chốt cần kiểm tra | Strong/weak/unowned, closure capture, subscription/task | GC roots, singleton, thread, queue, SDK listener và vòng đời View |
| Cleanup | Delegate weak, nil closure, cancel Task/AnyCancellable, remove observer | remove listener, cancel Job, clear ViewBinding, dùng LifecycleOwner |
| Triệu chứng | `deinit` không chạy, object graph còn cycle | Activity/Fragment cũ còn trong heap khi đã rời màn hình |
| Cách đo | Xcode Memory Graph, Instruments Allocations/Leaks | Android Studio Memory Profiler/heap dump, LeakCanary nếu được dùng |

**Không áp dụng máy móc quy tắc Swift `[weak self]` sang Kotlin.** Android cần ưu tiên **ownership rõ và unsubscribe đúng lifecycle**, không làm mọi callback thành WeakReference khiến chức năng mất sự kiện.

## 4. UIKit: viết một delegate có ownership rõ

### 4.1. Protocol và thuộc tính weak

Ví dụ màn hình nhập biên bản gửi **yêu cầu Lưu** cho màn hình điều phối:

```swift
import UIKit

struct ReportDraft {
    let title: String
    let notes: String
}

@MainActor
protocol ReportEditorDelegate: AnyObject {
    func reportEditor(
        _ editor: ReportEditorViewController,
        didRequestSave draft: ReportDraft
    )

    func reportEditorDidCancel(
        _ editor: ReportEditorViewController
    )
}

@MainActor
final class ReportEditorViewController: UIViewController {
    weak var delegate: (any ReportEditorDelegate)?

    private let titleField = UITextField()
    private let notesView = UITextView()

    func saveTapped() {
        let title = (titleField.text ?? "")
            .trimmingCharacters(in: .whitespacesAndNewlines)

        guard !title.isEmpty else {
            // Hiển thị validation error trên giao diện.
            return
        }

        let draft = ReportDraft(
            title: title,
            notes: notesView.text
        )
        delegate?.reportEditor(self, didRequestSave: draft)
    }

    func cancelTapped() {
        delegate?.reportEditorDidCancel(self)
    }
}
```

**Các quyết định có chủ đích:**

- `AnyObject` ràng buộc protocol vào **class**, để thuộc tính dùng `weak`.
- `weak var delegate` không giữ mạnh bên nhận.
- Delegate là **optional** vì bên nhận có thể chưa được gán hoặc đã giải phóng.
- `@MainActor` xác định callbacks thao tác UI chạy dưới sự cô lập của actor giao diện.
- `didRequestSave` mô tả ý định bấm Lưu, **không khẳng định dữ liệu đã commit**.

Đây là ví dụ về hợp đồng delegate; ứng dụng thật còn cần code tạo layout, nối Button với action, truy cập repository và biểu diễn các trạng thái loading/error.

### 4.2. Bên nhận delegate

```swift
import UIKit

@MainActor
final class ReportListViewController:
    UIViewController, ReportEditorDelegate {

    func openEditor() {
        let editor = ReportEditorViewController()
        editor.delegate = self
        present(editor, animated: true)
    }

    func reportEditor(
        _ editor: ReportEditorViewController,
        didRequestSave draft: ReportDraft
    ) {
        // Gửi draft vào use case có trách nhiệm lưu.
        // Không đóng form hoặc báo SavedLocally trước commit.
        print("Đã nhận yêu cầu lưu, độ dài: \(draft.title.count)")
    }

    func reportEditorDidCancel(
        _ editor: ReportEditorViewController
    ) {
        editor.dismiss(animated: true)
    }
}
```

Trong ví dụ chỉ in độ dài, không ghi nội dung biên bản. **Trong production tránh log dữ liệu cá nhân, token hoặc payload nội bộ.**

### 4.3. Đồ thị strong/weak

Một trường hợp có thể thấy:

```text
Navigation/presentation owner ──strong──> Editor
Editor ──weak delegate──> ReportListViewController
```

Nếu Editor giữ delegate mạnh và bên nhận cũng giữ Editor mạnh, ARC có thể hình thành cycle.

**Không phải tất cả UIKit delegate properties đều weak.** Kiểm tra documentation/khai báo API bạn đang sử dụng; khi tự thiết kế delegate giữa component UI và coordinator, weak thường đúng nếu bên nhận có thể được giải phóng độc lập.

## 5. weak và unowned trong Swift: lựa chọn theo vòng đời

### 5.1. weak

- Không tăng strong reference count.
- Thường phải là **optional**, vì object được tham chiếu có thể biến mất.
- Phù hợp khi **owner có thể được giải phóng trước thời điểm callback xảy ra**.
- Dùng nhiều cho UI delegate và callback async gắn vòng đời màn hình.

Ví dụ:

```swift
editor.onClose = { [weak self] in
    self?.dismiss(animated: true)
}
```

Đoạn này giả định `editor` có thuộc tính closure `onClose`, được gán từ một phương thức của `UIViewController`. Closure **không giữ mạnh self**.

### 5.2. unowned

- Không tăng strong reference count.
- Thường dùng khi **quan hệ vòng đời bảo đảm** đối tượng được tham chiếu còn sống lúc callback truy cập.
- Nếu dùng `unowned` thông thường để truy cập object đã giải phóng, app có thể **crash**.

```swift
// Chỉ an toàn nếu có bảo đảm owner sống lâu hơn callback.
someOwner.onEvent = { [unowned self] in
    handleEvent()
}
```

Với callback từ SDK, upload, timer hoặc network có thể đến sau khi màn hình đóng, **không mặc định dùng unowned**. Nếu không chứng minh được quan hệ vòng đời, weak kèm xử lý trường hợp nil thường phù hợp hơn.

### 5.3. weak không phải phép chữa mọi lỗi

Nếu delegate bị giải phóng quá sớm, callback sẽ không còn nơi nhận. Ví dụ một adapter tạo delegate chỉ trong biến cục bộ rồi gán vào thuộc tính weak của SDK có thể mất delegate ngay sau khi hàm kết thúc.

**Thiết kế đúng cần hai phía:**

- Đối tượng nguồn phát chỉ **giữ weak** nếu hợp đồng phù hợp;
- Một **owner dài hạn phù hợp** (màn hình/coordinator/service) phải giữ strong delegate cho đến khi trách nhiệm kết thúc.

Không nên làm delegate “sống mãi” trong singleton chỉ để tránh việc thiếu owner.

## 6. Closure Swift: vòng tham chiếu qua capture

### 6.1. Vòng giữ mạnh dễ gặp

Một màn hình cha giữ một editor, editor giữ closure, closure capture mạnh màn hình cha:

```swift
@MainActor
final class ReportCoordinator {
    private var editor: ReportEditorViewController?

    func showEditor() {
        let newEditor = ReportEditorViewController()

        // Giả định editor có một property closure tương ứng.
        // Nếu callback capture self mạnh và coordinator giữ editor,
        // có thể hình thành retain cycle.
        // newEditor.onSaveRequested = { draft in
        //     self.save(draft)
        // }

        editor = newEditor
    }
}
```

Mã giả được comment để làm rõ tình huống; class `ReportEditorViewController` ở phần trước dùng delegate, chưa định nghĩa `onSaveRequested`. Nếu ứng dụng thay bằng closure, phải khai báo closure property và xác định nó được giữ trong bao lâu.

### 6.2. Phiên bản closure tự chứa

```swift
import Foundation

@MainActor
final class DraftDialog {
    var onConfirm: ((String) -> Void)?

    func submit(_ value: String) {
        onConfirm?(value)
    }
}

@MainActor
final class DraftCoordinator {
    private var dialog: DraftDialog?

    func showDialog() {
        let next = DraftDialog()

        next.onConfirm = { [weak self] text in
            self?.handleRequestedSave(text)
        }

        dialog = next
    }

    func closeDialog() {
        dialog?.onConfirm = nil
        dialog = nil
    }

    private func handleRequestedSave(_ text: String) {
        // Chuyển yêu cầu tới use case.
        // Chưa được báo "Đã lưu" chỉ từ callback này.
    }
}
```

Giả sử `DraftCoordinator` giữ `dialog` mạnh, `dialog` giữ closure mạnh. Nhờ `[weak self]`, closure không giữ `DraftCoordinator` mạnh, phá chu trình.

**Điều cần kiểm tra:** Nếu owner đã biến mất, `self` là nil và callback không thực hiện công việc. Điều này đúng cho một tương tác UI không còn hợp lệ; nếu thao tác đã được người dùng xác nhận và bắt buộc hoàn tất, **đưa công việc sang repository/scope nghiệp vụ**, không dựa vào màn hình còn sống.

### 6.3. Capture list chỉ giải quyết đối tượng được capture

```text
ViewController → strong → Subscription
Subscription → strong → Closure
Closure → weak → ViewController
```

Sơ đồ này tránh vòng trực tiếp qua `self`. Tuy nhiên, closure có thể **capture mạnh một đối tượng khác** cũng giữ ViewController, ví dụ `router`, `viewModel` hoặc `service`. Phải xem **toàn đồ thị sở hữu**, không chỉ tìm chuỗi `[weak self]` rồi kết luận hết rò.

### 6.4. Khi không cần weak

Không cần dùng weak một cách máy móc cho closure **không được lưu lâu**, không capture owner hoặc có lifetime ngắn và hợp đồng rõ.

Ví dụ:

```swift
let titles = ["A", "B", "C"]
let uppercased = titles.map { $0.uppercased() }
```

Closure map không capture một màn hình, và không tạo retention problem. Dùng weak tùy tiện có thể khiến code khó đọc và tạo ra mất sự kiện không cần thiết.

## 7. Delegate, callback và trạng thái lưu dữ liệu

Một lỗi logic quan trọng xảy ra khi app định nghĩa callback mơ hồ:

```text
User tap Save → callback didSave → UI đóng form
                       ↓
                Repository mới bắt đầu ghi
```

Nếu local database báo lỗi sau khi form đã đóng, người dùng đã nhận **xác nhận sai**.

Cần tách sự kiện:

| Tên/hợp đồng | Ý nghĩa thực |
| --- | --- |
| **didTapSave / didRequestSave** | Ý định người dùng, chưa có I/O thành công |
| **saveStarted** | Tác vụ lưu được bắt đầu |
| **savedLocally(reportId)** | Repository đã hoàn tất local commit theo hợp đồng |
| **pendingSync(reportId)** | Chưa có xác nhận từ backend |
| **syncSucceeded(reportId, revision)** | Backend xác nhận và client ghi nhận trạng thái |
| **saveFailed(reason)** | Không hoàn tất thao tác lưu theo yêu cầu |
| **cancelled** | Người dùng hủy, không nhất thiết lỗi |

### 7.1. Luồng sự kiện đúng

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant E as Editor
    participant D as Delegate/Coordinator
    participant VM as ViewModel
    participant R as Repository
    participant DB as Local DB + Outbox

    U->>E: Bấm Lưu
    E->>D: didRequestSave(draft)
    D->>VM: save(draft)
    VM->>R: validate và commit
    R->>DB: Transaction
    alt Commit thành công
        DB-->>R: OK
        R-->>VM: SavedLocally(reportId)
        VM-->>D: UI state SavedLocally
        D-->>E: Hiển thị đã lưu local
    else Commit thất bại
        DB-->>R: Error
        R-->>VM: StorageFailure
        VM-->>D: UI state Failed
        D-->>E: Giữ nội dung, cho thử lại
    end
```

**Điểm bảo mật:** Nếu user A đăng xuất trong lúc callback đang xử lý, use case cần kiểm tra session và quyền theo nghiệp vụ. Việc cập nhật UI không được dùng kết quả của request thuộc A để hiển thị cho màn hình tài khoản B.

## 8. NotificationCenter observer trên iOS

**Foundation NotificationCenter** phát sự kiện trong phạm vi notification center, không đồng nghĩa với **UNUserNotificationCenter** (thông báo banner/màn hình khóa/APNs).

Các observer được đăng ký bằng selector hoặc block theo những API khác nhau. Với **block observer**, NotificationCenter giữ block và trả về một **observer token**. Cần quản lý token đúng vòng đời.

### 8.1. Ví dụ quản lý token

```swift
import Foundation

extension Notification.Name {
    static let reportRepositoryDidChange =
        Notification.Name("org.example.fieldreports.repositoryDidChange")
}

final class ReportChangeListener {
    private let center: NotificationCenter
    private var token: NSObjectProtocol?
    private var changeCount = 0

    init(center: NotificationCenter = .default) {
        self.center = center

        token = center.addObserver(
            forName: .reportRepositoryDidChange,
            object: nil,
            queue: .main
        ) { [weak self] _ in
            self?.changeCount += 1
        }
    }

    func stop() {
        if let token {
            center.removeObserver(token)
            self.token = nil
        }
    }

    deinit {
        stop()
    }
}
```

**Giải thích:**

- Listener giữ token để biết mình đã đăng ký.
- Block capture `[weak self]` tránh vòng giữ qua listener.
- `removeObserver(token)` dừng đăng ký khi không cần.
- `stop()` có thể gọi chủ động khi owner rời màn hình; `deinit` là biện pháp dọn dẹp bổ sung.
- Observer được đăng ký muộn **không nhận lại event cũ**; dữ liệu thật phải đọc từ repository.

Trong code UI có `@MainActor`, không nên chỉ dựa vào `queue: .main` để cho rằng compiler đã chứng minh được **actor isolation**. Khi dùng Swift Concurrency nghiêm ngặt, thiết kế chuyển actor rõ hoặc dùng API notification typed messages phù hợp với toolchain.

### 8.2. Vấn đề không chỉ là memory leak

Nếu mở một màn hình 5 lần và mỗi lần đăng ký listener mới mà không remove, một notification có thể chạy 5 callback. Hậu quả:

- UI refresh nhiều lần;
- Cùng một cảnh báo được hiển thị lặp;
- Callback cũ truy cập state của phiên trước;
- Màn hình cũ được giữ sống qua closure.

**Không dùng NotificationCenter làm nơi lưu trạng thái** và không gửi access token hoặc nội dung biên bản riêng tư trong `userInfo`. Nên phát sự kiện tối thiểu rồi đọc nguồn state.

### 8.3. Selector observer và block observer khác nhau

Ở một số phiên bản iOS hiện đại, **selector-based observers** của NotificationCenter có cơ chế tự dọn dẹp khi observer bị hủy theo tài liệu. Nhưng đó **không** thay thế nhu cầu kiểm soát thời gian quan sát hoặc cơ chế cleanup của **block observer**, và không phải quy tắc chung cho SDK bên thứ ba.

Khi đọc tài liệu, kiểm tra rõ **overload addObserver nào được dùng** thay vì áp dụng một nhận định “NotificationCenter tự hủy observer” cho mọi trường hợp.

## 9. Combine: AnyCancellable và vòng giữ qua sink

Trong codebase iOS sử dụng Combine:

```swift
import Combine
import Foundation

final class RepositoryChangeTracker {
    private var cancellables = Set<AnyCancellable>()
    private(set) var updates = 0

    init(center: NotificationCenter = .default) {
        center.publisher(for: .reportRepositoryDidChange)
            .receive(on: DispatchQueue.main)
            .sink { [weak self] _ in
                self?.updates += 1
            }
            .store(in: &cancellables)
    }

    func stop() {
        cancellables.removeAll()
    }
}
```

Quan hệ nguy hiểm nếu quên weak:

```text
Owner ──strong──> Set<AnyCancellable>
       ──strong──> Subscription / sink closure
       ──strong──> Owner
```

**AnyCancellable** thường hủy subscription khi được giải phóng/cancel, nhưng nếu cycle khiến owner không giải phóng thì không được trông chờ `deinit` của owner tự chạy để tháo gỡ vòng này.

Với màn hình có vòng đời rõ, nên chủ động cancel khi không còn cần quan sát. Đừng hủy subscription của **nguồn dữ liệu ứng dụng cần tồn tại lâu** chỉ vì một view controller đóng: di chuyển ownership tới tầng đúng trách nhiệm.

### 9.1. receive(on:) và actor isolation

`.receive(on: DispatchQueue.main)` điều phối callback về main scheduler theo Combine, nhưng **không tự mang mọi bằng chứng static actor isolation** trong Swift Concurrency. Nếu subscriber thay đổi state `@MainActor`, phải sử dụng cách gọi phù hợp với strict concurrency mode của dự án, không chỉ “thêm receive(on:) cho hết crash” mà bỏ qua compiler warnings.

## 10. Swift concurrency Task: hủy và capture

### 10.1. Task có thể sống lâu hơn màn hình

Một `Task` đang `await` callback network có thể còn tồn tại sau khi người dùng đóng editor. Nếu capture mạnh `self`, ViewController có thể được giữ cho đến khi task kết thúc; nếu task không có điểm kết thúc hoặc subscription dài hạn, thời gian giữ có thể rất dài.

**Task không tự động bị hủy chỉ vì một UIViewController được pop/dismiss.** Phải xác định owner của Task và điểm cancel thích hợp.

### 10.2. Ví dụ task gắn vòng đời màn hình

```swift
import UIKit

protocol ReportCountService: Sendable {
    func loadCount() async throws -> Int
}

@MainActor
final class ReportCountViewController: UIViewController {
    private let service: any ReportCountService
    private var loadTask: Task<Void, Never>?

    init(service: any ReportCountService) {
        self.service = service
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) {
        return nil
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)

        loadTask?.cancel()
        let service = self.service

        loadTask = Task { [weak self] in
            let count = try? await service.loadCount()
            guard !Task.isCancelled else { return }
            if let count {
                self?.render(count: count)
            }
        }
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        loadTask?.cancel()
        loadTask = nil
    }

    private func render(count: Int) {
        // Cập nhật UI trên MainActor.
    }
}
```

**Đây là ví dụ cho request chỉ có ích khi màn hình đang hiển thị.** Nếu việc lưu biên bản sau khi người dùng nhấn Lưu phải hoàn tất ngay cả khi editor đóng, tác vụ nên được điều phối ở tầng nghiệp vụ với cơ chế persistence thích hợp, không bị hủy chỉ vì `viewDidDisappear`.

### 10.3. Một hiểu nhầm về weak trong Task

```swift
Task { [weak self] in
    guard let self else { return }
    await self.longOperation()
}
```

Sau `guard let self`, task đã giữ một **strong reference** tới `self` cho phạm vi tiếp theo, có thể kéo dài qua `await`. Việc có `[weak self]` trên dòng đầu **không bảo đảm màn hình sẽ được giải phóng ngay sau dismiss**.

Các chiến lược:

- Chỉ giữ `self` tại điểm cập nhật UI sau await nếu có thể;
- Capture riêng `service` cần thực thi thay vì giữ cả view controller;
- Hủy Task theo vòng đời khi công việc không còn hữu ích;
- Đưa công việc phải hoàn tất vào repository/scope có chủ sở hữu độc lập;
- Kiểm tra `Task.isCancelled` hoặc xử lý `CancellationError` theo hợp đồng.

### 10.4. Cancellation không phải là rollback nghiệp vụ

Hủy một UI Task không mặc nhiên hủy request đã được server xử lý. Nếu đang ghi dữ liệu:

- Dùng request ID ổn định và idempotency với backend;
- Phân biệt `saveRequested`, `savedLocally` và `synced`;
- Chỉ hiển thị trạng thái đã có bằng chứng;
- Giữ local outbox nếu công việc cần tiếp tục sau màn hình đóng.

## 11. UIKit target-action và callback từ các SDK

### 11.1. Target-action

Một UIButton có thể gửi action tới target:

```swift
import UIKit

@MainActor
final class ActionsViewController: UIViewController {
    private let saveButton = UIButton(type: .system)

    override func viewDidLoad() {
        super.viewDidLoad()

        saveButton.addTarget(
            self,
            action: #selector(saveTapped),
            for: .touchUpInside
        )
    }

    @objc private func saveTapped() {
        // Chỉ phát ý định lưu; use case chịu trách nhiệm commit.
    }
}
```

Đọc hợp đồng **ownership của API target-action** cụ thể, không suy luận target được giữ mạnh chỉ vì button có một target.

### 11.2. SDK delegate, completion và vòng đời đối tượng

Một SDK có thể:

- Giữ delegate weak;
- Giữ completion closure cho đến khi hoàn thành;
- Trả token đăng ký callback và yêu cầu remove;
- Duy trì một stream lâu dài;
- Gọi callback ở main queue hoặc background thread;
- Gửi nhiều update, hoặc gọi một lần rồi kết thúc.

Trước khi tích hợp một SDK ảnh, bản đồ, Bluetooth hay push:

1. Xác định ai **giữ SDK manager**.
2. Kiểm tra SDK giữ delegate/closure **strong hay weak**.
3. Lưu handle hủy/remove nếu API cung cấp.
4. Phân loại callback là **kết quả một lần**, **event nhiều lần** hay **stream dài hạn**.
5. Xác định actor/queue nơi callback được gọi.
6. Kiểm tra SDK còn gửi callback sau màn hình bị đóng không.
7. Có cần tiếp tục tác vụ trong một service khi UI bị giải phóng không.

**Không dùng `unowned self` trong callback có thể đến sau khi view controller đã đóng** trừ khi vòng đời được chứng minh an toàn.

## 12. Android Views: listener và tham chiếu trong bộ nhớ

### 12.1. Listener cơ bản

```kotlin
import android.os.Bundle
import android.widget.Button
import androidx.appcompat.app.AppCompatActivity

class ReportEditorActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_report_editor)

        findViewById<Button>(R.id.saveButton)
            .setOnClickListener {
                // Phát sự kiện tới ViewModel/use case.
                // Không ghi DB/network blocking trên main thread.
            }
    }
}
```

Listener này được giữ bởi Button/View. Khi Activity và toàn bộ cây View không còn được tham chiếu từ nơi nào sống lâu, chu trình tham chiếu chỉ nội bộ thường **có thể được GC**. Vì vậy không cần đặt WeakReference quanh mọi OnClickListener mặc định.

**Nhưng** nếu một singleton hoặc SDK manager giữ một View/listener bên ngoài lifecycle, Activity vẫn có thể bị giữ lại.

### 12.2. Ví dụ leak từ singleton giữ lambda

Ví dụ dưới đây **cố tình sai** để nhận diện GC root:

```kotlin
object GlobalReportEvents {
    val listeners = mutableListOf<() -> Unit>()
}

// Trong một Activity:
GlobalReportEvents.listeners += {
    // Lambda có thể capture Activity qua một phương thức/field.
    refreshScreen()
}
```

Quan hệ:

```text
GC root / Singleton GlobalReportEvents
   → mutableList
   → lambda
   → Activity
   → View tree / Context / resources
```

Khi Activity bị hủy do xoay màn hình hoặc navigation, singleton vẫn giữ lambda cũ; Activity cũ vẫn **reachable** và không được GC.

### 12.3. Sửa bằng subscription có hủy

Một event hub đơn giản (mã minh họa, chỉ dùng khi truy cập được điều phối trên cùng luồng):

```kotlin
object ReportEvents {
    private val listeners = mutableSetOf<() -> Unit>()

    fun add(listener: () -> Unit) {
        listeners.add(listener)
    }

    fun remove(listener: () -> Unit) {
        listeners.remove(listener)
    }

    fun publish() {
        listeners.toList().forEach { it() }
    }
}
```

Trong Activity:

```kotlin
private val reportListener: () -> Unit = {
    refreshScreen()
}

override fun onStart() {
    super.onStart()
    ReportEvents.add(reportListener)
}

override fun onStop() {
    ReportEvents.remove(reportListener)
    super.onStop()
}
```

**Đây là các đoạn trích đặt trong cùng Activity**, với `refreshScreen()` do ứng dụng định nghĩa. Khi Activity không visible, listener được gỡ.

**Giới hạn quan trọng:**

- Mã hub trên **không thread-safe**; nếu producer có nhiều luồng, cần thiết kế đồng bộ hoặc dispatcher rõ.
- Không dùng singleton event hub làm nguồn chân lý của biên bản hoặc session.
- Khi subscriber đăng ký muộn, nó **bỏ lỡ event cũ**. State hiện tại nên đọc từ repository.
- Trong ứng dụng thật có Flow/LiveData/LifecycleOwner, thường không cần tự viết hub toàn cục.

### 12.4. Vì sao WeakReference không thay thế unsubscribe?

Có thể giữ callback bằng WeakReference, nhưng:

- Listener có thể bị GC quá sớm nếu không ai giữ mạnh;
- Hub vẫn giữ wrapper/metadata cần cleanup;
- Semantics nhận event không rõ ràng;
- Không giải quyết luồng hay xử lý trùng;
- Có thể che lỗi ownership thay vì sửa ranh giới lifecycle.

Ưu tiên **add/remove theo scope** hoặc một subscription handle được đóng đúng thời điểm.

## 13. Fragment ViewBinding: lỗi rò rỉ rất phổ biến

Một Fragment có thể còn sống trong khi **View của Fragment đã bị hủy**, ví dụ khi navigation giữ Fragment trên back stack. Fragment lifecycle và **Fragment view lifecycle** không hoàn toàn giống nhau.

Nếu property binding giữ root View sau `onDestroyView`, Fragment có thể vô tình giữ toàn bộ cây View cũ, bao gồm context, listener và ảnh.

### 13.1. Mẫu ViewBinding hợp lý

```kotlin
import android.os.Bundle
import android.view.View
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch
import com.example.fieldreports.databinding.FragmentReportEditorBinding

class ReportEditorFragment : Fragment(R.layout.fragment_report_editor) {
    private var _binding: FragmentReportEditorBinding? = null
    private val viewModel: ReportEditorViewModel by viewModels()

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        val binding = FragmentReportEditorBinding.bind(view)
        _binding = binding

        binding.saveButton.setOnClickListener {
            viewModel.requestSave(
                binding.titleInput.text.toString()
            )
        }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(
                Lifecycle.State.STARTED
            ) {
                viewModel.uiState.collect { state ->
                    _binding?.saveStateText?.text = state.label
                }
            }
        }
    }

    override fun onDestroyView() {
        _binding?.saveButton?.setOnClickListener(null)
        _binding = null
        super.onDestroyView()
    }
}
```

**Đây là khung minh họa**, giả định đã có ViewBinding, Fragment dependency, ViewModel và layout với những ID phù hợp. `ReportEditorViewModel`, `uiState`, `requestSave` và `state.label` thuộc ứng dụng, không được định nghĩa đầy đủ trong snippet.

Điểm cốt lõi:

- `_binding` chỉ hợp lệ từ khi view được tạo đến **onDestroyView**.
- View collector dùng **viewLifecycleOwner**, không dùng Fragment như LifecycleOwner mặc định cho một subscription cần View.
- `repeatOnLifecycle(STARTED)` chạy collection khi view visible theo state và hủy/restart theo lifecycle.
- Khi view bị hủy, dọn binding và listener gắn với cây View cũ.
- Nếu `EditText` được giữ bởi một callback của SDK sống lâu, còn phải unsubscribe ở đúng SDK, không chỉ `_binding = null`.

### 13.2. Một vòng đời sai điển hình

```text
Fragment được giữ trên back stack
    └── _binding mạnh
          └── root View cũ
               └── listeners, image views, Context
```

Nếu không đặt `_binding = null` ở onDestroyView, View cũ vẫn bị giữ bởi Fragment còn sống. Đây là **memory retention vượt quá view lifecycle** ngay cả khi không có một singleton nào.

### 13.3. Không capture binding dài hạn

Đoạn này có thể gây vấn đề:

```kotlin
repository.registerListener {
    binding.saveStateText.text = "Đã đổi"
}
```

Nếu repository sống lâu, callback capture `binding` và giữ View cũ. Cần subscription gắn viewLifecycleOwner, hủy khi onDestroyView hoặc chuyển dữ liệu sang Flow/observable state để View mới tự render khi được tạo lại.

## 14. Flow, LiveData và callback trên Android

### 14.1. Flow collection có vòng đời

Dùng `repeatOnLifecycle` khi muốn xử lý stream UI chỉ trong lúc màn hình ở trạng thái thích hợp.

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.reportState.collect { state ->
            renderReportState(state)
        }
    }
}
```

Đây là đoạn đặt trong Fragment, có ViewModel và `renderReportState` do app định nghĩa. Khi view lifecycle bị hủy, coroutine thuộc scope của view được cancel. Khi người dùng rời rồi quay lại, collector có thể được tạo lại.

**Không đặt side effect tạo báo cáo mới bên trong collector** chỉ vì nó được restart khi STARTED trở lại. Collector chủ yếu quan sát **state**, còn việc ghi phải xuất phát từ một event có kiểm soát.

### 14.2. LiveData và observe(viewLifecycleOwner)

Nếu dự án dùng LiveData:

```kotlin
viewModel.reportState.observe(viewLifecycleOwner) { state ->
    renderReportState(state)
}
```

`viewLifecycleOwner` giúp gắn observer với **vòng đời View của Fragment**. Tránh dùng một owner sống dài hơn View khi callback trực tiếp thao tác binding.

### 14.3. Callback-based APIs với Flow

Khi chuyển một API listener thành Flow, cần đảm bảo **đăng ký và gỡ listener** đúng lúc, thường bằng `callbackFlow` và `awaitClose` theo tài liệu Kotlin.

Giả mã:

```kotlin
fun events(): Flow<Event> = callbackFlow {
    val listener = SdkListener { event ->
        trySend(event)
    }
    sdk.addListener(listener)
    awaitClose {
        sdk.removeListener(listener)
    }
}
```

Đây là đoạn **minh họa cấu trúc**; `SdkListener`, `sdk` và `Event` tùy SDK thật. `awaitClose` rất quan trọng để không để listener tiếp tục tồn tại sau khi collector bị cancel. Cần xử lý thread-safety, lỗi phát event và buffering theo contract của SDK.

### 14.4. Đừng dùng GlobalScope cho cập nhật màn hình

`GlobalScope.launch { ... }` không gắn với vòng đời Activity/Fragment. Nếu task tiếp tục và capture view, dễ có callback cập nhật màn hình cũ. Dùng lifecycleScope/viewModelScope hoặc service/repository scope theo **độ bền của công việc**.

**viewModelScope** không tự động sống qua process death. Với thao tác bắt buộc tồn tại sau khi process kết thúc, lưu dữ liệu local và dùng API công việc bền vững của Android thay vì kéo dài coroutine trong RAM.

## 15. Handler, Runnable, animation và callbacks đến muộn

### 15.1. Handler giữ Runnable trong hàng đợi

Một sai lầm Android:

```kotlin
private val handler = Handler(Looper.getMainLooper())

fun scheduleRefresh() {
    handler.postDelayed({
        renderStatus()
    }, 60_000L)
}
```

Đoạn này giả định nằm trong Activity và `renderStatus` là phương thức cập nhật UI. Runnable/lambda có thể capture Activity; nếu còn nằm trong message queue sau khi màn hình bị đóng, nó có thể **giữ Activity tới khi chạy hoặc bị gỡ**.

Một cách khắc phục:

```kotlin
private val handler = Handler(Looper.getMainLooper())
private val refreshRunnable = Runnable {
    renderStatus()
}

fun scheduleRefresh() {
    handler.postDelayed(refreshRunnable, 60_000L)
}

override fun onDestroy() {
    handler.removeCallbacks(refreshRunnable)
    super.onDestroy()
}
```

Các đoạn trên là mã đặt trong **cùng một Activity** và cần import Handler/Looper phù hợp. Khi cùng Handler có nhiều callback khác nhau, không xóa bừa toàn bộ công việc do thành phần khác sở hữu.

**Lựa chọn tốt hơn cho nhiều trường hợp:** Dùng `lifecycleScope.launch { delay(...); ... }` nếu tác vụ chỉ liên quan UI, vì scope tự cancel theo lifecycle owner. Nếu công việc phải tồn tại sau app đóng, dùng WorkManager/loại API phù hợp, không giữ Activity qua một Runnable.

### 15.2. Animation và listener không biến mất theo ý định người dùng

Animation, transition, image loader hoặc player SDK có thể giữ listener. Khi view bị detach/destroy:

- Cancel animation hoặc giải phóng player theo hợp đồng API;
- Gỡ listener, unregister callback;
- Không cập nhật View cũ từ callback hoàn tất;
- Nếu kết quả vẫn cần cho nghiệp vụ, lưu vào repository rồi để màn hình mới quan sát.

### 15.3. Một kết quả đến muộn có thể đúng nhưng không còn hợp lệ

Ví dụ:

1. Màn hình A bắt đầu tải reportId=7.
2. Người dùng chuyển sang reportId=8.
3. Response cho 7 trở về muộn.
4. Callback viết trực tiếp lên View đang hiển thị 8.

Đây là **stale callback**, không nhất thiết memory leak. Cần dùng request ID/report ID, cancel những request không còn ích và **kiểm tra identity/state trước khi render**. Weak reference đơn thuần không phát hiện reportId đã đổi.

## 16. RecyclerView: listener và item recycling

RecyclerView tái sử dụng ViewHolder. Vì vậy callback item phải được gắn với **item hiện hành**, không phụ thuộc position cũ.

### 16.1. Lỗi capture position

```kotlin
// Ví dụ sai nếu adapter thay đổi dữ liệu sau bind:
holder.itemView.setOnClickListener {
    onReportClicked(items[position].id)
}
```

`position` khi bind có thể đã lỗi thời sau diff, insert hoặc remove. Nếu danh sách thay đổi, callback có thể mở sai item hoặc lỗi chỉ số.

### 16.2. Đọc vị trí mới khi click

Trong adapter phù hợp với RecyclerView:

```kotlin
override fun onBindViewHolder(
    holder: ReportViewHolder,
    position: Int
) {
    val report = getItem(position)
    holder.title.text = report.title

    holder.itemView.setOnClickListener {
        val currentPosition = holder.bindingAdapterPosition
        if (currentPosition != RecyclerView.NO_POSITION) {
            onReportClicked(getItem(currentPosition).id)
        }
    }
}

override fun onViewRecycled(holder: ReportViewHolder) {
    holder.itemView.setOnClickListener(null)
    super.onViewRecycled(holder)
}
```

Đây là đoạn trong một **ListAdapter** có `ReportViewHolder`, `onReportClicked` và model do ứng dụng định nghĩa. Với adapter tổng hợp/nested adapters, cần hiểu vị trí **bindingAdapterPosition** và item identity phù hợp.

### 16.3. Không giữ ViewHolder trong singleton

Nếu một image loader, event bus hoặc service giữ ViewHolder sau khi bị recycle/detach, nó có thể giữ item View và context của Activity. Nên:

- Hủy request tải ảnh của item khi recycle nếu SDK yêu cầu;
- Reset các trường hiển thị để không lộ dữ liệu item trước;
- Không cache ViewHolder hoặc View trong repository;
- Chỉ giữ **ID và dữ liệu**, để adapter dựng View khi cần.

**Recycling bug** không luôn là memory leak. Nó có thể là lỗi **state binding**: checkbox cũ vẫn bật hoặc ảnh cũ hiển thị cho item mới. Test cả hai loại.

## 17. Bất đồng bộ, main thread và dữ liệu tài khoản

### 17.1. Callback UI phải về đúng execution context

- **UIKit:** cập nhật giao diện dưới **MainActor/main thread** theo hợp đồng API.
- **Android Views:** thao tác View thường phải thực hiện trên **main/UI thread**; dùng lifecycle-aware scopes/dispatchers phù hợp.
- Callback SDK có thể về background thread; không tự giả định vì API tên “didFinish” nên đang ở main.
- Dùng actor/dispatcher không thay thế xác thực dữ liệu hoặc ownership.

### 17.2. Session đổi trong lúc callback đang chờ

Ví dụ người dùng A bấm upload ảnh rồi đăng xuất và B đăng nhập. Callback upload của A về sau và cố cập nhật View hiện tại của B.

Một luồng an toàn:

```text
Khi bắt đầu: requestId + accountId + reportId
    ↓
Tác vụ mạng hoặc local
    ↓
Kết quả đến
    ↓
Đối chiếu accountId và reportId còn phù hợp
    ↓
Repository cập nhật dữ liệu đúng tài khoản
    ↓
UI hiện hành quan sát state được cấp quyền
```

**Đừng chỉ kiểm tra self còn sống.** Một Activity/ViewController có thể vẫn sống nhưng đang hiển thị **tài khoản hoặc biên bản khác**. Phải so kết quả với trạng thái nghiệp vụ hiện hành.

### 17.3. Callback thất bại hoặc bị hủy

Không coi mọi callback có `nil`, `CancellationError` hoặc coroutine `CancellationException` là lỗi hệ thống:

- Người dùng hủy picker là một kết quả bình thường.
- Màn hình đóng khiến request UI bị cancel có thể là hành vi chủ đích.
- Save commit thất bại là lỗi nghiệp vụ cần giữ dữ liệu nhập.
- Timeout sau server commit là trạng thái **không rõ kết quả**, phải retry theo hợp đồng idempotency.
- Worker bị OS trì hoãn không có nghĩa thất bại cuối cùng.

## 18. Chọn cơ chế giao tiếp theo phạm vi sở hữu

| Tình huống | Gợi ý chính | Điều tránh |
| --- | --- | --- |
| Editor thông báo Lưu/Hủy cho coordinator iOS | Delegate weak hoặc closure `[weak self]` khi phù hợp | Giữ vòng strong giữa editor và parent |
| UIKit control có nhiều callback liên quan | Protocol delegate | Thêm một singleton event bus cho từng nút |
| Android Button click | OnClickListener tại View owner | Global static list giữ Activity |
| SDK callback dài hạn | Subscription/token có remove/cancel | Đăng ký mới mỗi lần mở màn hình nhưng không gỡ |
| Fragment hiển thị Flow | `viewLifecycleOwner` + `repeatOnLifecycle` | Collect bằng lifecycle của Fragment khi callback sửa View đã bị destroy |
| Danh sách RecyclerView | Item identity hiện hành + binding đầy đủ | Capture position cũ, giữ ViewHolder ngoài adapter |
| Nhiều màn hình cần session hiện tại | Observable session store | Dựa hoàn toàn vào notification event đã phát trước |
| UI cần tải dữ liệu một lần | Task/Job gắn scope màn hình | GlobalScope hoặc Task dài hạn giữ màn hình |
| Đồng bộ ngoại tuyến cần qua process death | Repository + outbox + background scheduler | Giữ ViewController/Activity sống chỉ để chờ |
| Mở notification/deep link | Router kiểm tra account/permission/ID | Tin dữ liệu callback đủ để cấp quyền |

**Không có mục tiêu “không bao giờ dùng callback”**. Mục tiêu là mỗi callback có **owner, lifetime, đường hủy, execution context và ý nghĩa nghiệp vụ** rõ.

## 19. Quy trình điều tra memory leak và callback trùng

### 19.1. Đặt giả thuyết và tạo một ca lặp lại

Ví dụ báo lỗi: “Mỗi lần mở rồi đóng editor, lần sau trạng thái đồng bộ hiện hai lần. RAM cũng tăng”.

Các bước:

1. Chọn một thiết bị/OS/build để tái hiện.
2. Mở editor, đăng ký listener, thực hiện một thao tác, đóng editor.
3. Lặp 10–20 lần để quan sát xu hướng (con số chỉ là ví dụ kiểm thử, không phải ngưỡng chắc chắn).
4. Phát một event dữ liệu và đếm callback.
5. Xác nhận màn hình cũ thực sự rời **vòng đời dự kiến**, không còn là một phần hợp lệ của navigation stack.
6. Chụp memory graph/heap snapshot và tìm đường tham chiếu giữ đối tượng.
7. Sửa ownership hoặc cleanup.
8. Chạy lại ca và kiểm tra object được thu hồi, callback không trùng, dữ liệu vẫn chính xác.

### 19.2. iOS: Xcode Memory Graph và Instruments

**Memory Graph Debugger** giúp xem các instance và quan hệ tham chiếu. **Instruments Allocations/Leaks** hỗ trợ phân tích bộ nhớ/chu kỳ sống, nhưng việc app tăng RAM không tự chứng minh leak; cache, autorelease pool và bộ nhớ hệ thống cũng ảnh hưởng.

Dấu hiệu cần điều tra:

- Editor đã dismiss/pop nhưng vẫn còn strong path từ coordinator, closure hoặc subscription;
- `deinit` kỳ vọng không xuất hiện;
- Mỗi lần mở tăng thêm số instance editor không giảm sau khi đã cho hệ thống cơ hội giải phóng;
- SDK giữ delegate/observer cũ.

**Không cố làm mọi view controller deinit ngay khi mất focus.** Navigation stack có thể giữ một màn hình một cách hợp lệ. Tiêu chí phải gắn với thời điểm owner thực sự kết thúc trách nhiệm.

### 19.3. Android: Memory Profiler và heap dump

Android Studio Memory Profiler có thể hỗ trợ tìm:

- Activity/Fragment cũ vẫn reachable qua singleton;
- `Fragment` giữ `_binding`, root View hoặc adapter sau onDestroyView;
- Handler message queue giữ Runnable;
- SDK manager giữ listener/lambda;
- Image loader giữ request hoặc View ngoài lifecycle.

**GC có thể thu hồi chậm**, nên một snapshot ngay sau `finish()` chưa đủ để kết luận leak. Cần có vòng lặp, heap/path analysis và xác minh không còn root giữ. Nếu tổ chức cho phép, thư viện như LeakCanary hỗ trợ phát hiện object được kỳ vọng giải phóng; nhưng nó là công cụ bổ trợ, không thay thế hiểu vòng đời.

### 19.4. Callback trùng có thể xảy ra mà không leak

Một Activity có thể vô tình đăng ký listener **hai lần trên cùng một instance** hoặc subscriber có thể được tạo lại bởi `repeatOnLifecycle` trong khi một producer không tôn trọng unsubscribe. Khi đó vẫn có event trùng dù đối tượng không bị giữ lâu sau khi đóng.

Cần kiểm tra:

- Số lần **register** và **unregister**;
- Có đăng ký trong `onResume` nhưng chỉ hủy ở `onDestroy` không;
- SDK có giao callback nhiều lần theo contract không;
- Có replay event hoặc duplicate network response không;
- Dữ liệu có idempotency/revision để tránh xử lý trùng không.

## 20. Kiểm thử ownership, cleanup và ngữ nghĩa

### 20.1. Ma trận kiểm thử

| Mã | Điều kiện | Hành động | Kết quả mong đợi |
| --- | --- | --- | --- |
| **IOS01** | UIKit editor và delegate | Bấm Lưu/Hủy | Đúng callback, đúng tham số, không tự báo đã commit |
| **IOS02** | Parent giải phóng | Callback đến sau | Không truy cập object đã giải phóng, không crash |
| **IOS03** | Parent giữ editor và editor có closure | Đóng editor/parent | Không còn retain cycle ngoài ownership hợp lệ |
| **IOS04** | NotificationCenter block observer | Đăng ký, hủy, post | Không nhận event sau cleanup |
| **IOS05** | Combine subscription | Cancel hoặc owner rời | Subscriber không tiếp tục nhận ngoài scope |
| **IOS06** | Swift Task đang await | Dismiss màn hình | Task UI cancel; không cập nhật View cũ |
| **IOS07** | callback từ background | Cập nhật UI | Đúng MainActor/thread và Sendable boundary |
| **AND01** | Android Activity đổi cấu hình | Xoay nhiều lần | Không có Activity cũ retained bởi singleton |
| **AND02** | Fragment View hủy | Điều hướng khỏi màn hình | `_binding == null`, listener/collector view không tồn tại |
| **AND03** | View event hub | Mở/đóng lặp | Đăng ký/hủy cân bằng; không callback trùng |
| **AND04** | Handler delayed post | Đóng Activity trước thời điểm | Runnable UI được remove/cancel |
| **AND05** | Flow collector | Stop → Start liên tục | Quan sát state đúng, không tạo giao dịch mới |
| **AND06** | RecyclerView diff | Chèn/xóa item rồi bấm hàng | Mở đúng ID, không dùng position cũ |
| **AND07** | RecyclerView recycle | Cuộn nhanh nhiều item | Không hiện ảnh/checkbox trạng thái item trước |
| **BIZ01** | Local DB lưu lỗi | Bấm Lưu | Không báo SavedLocally, nội dung còn để sửa |
| **BIZ02** | Đổi tài khoản A → B | Callback A về muộn | Không hiển thị/gửi dữ liệu A dưới B |
| **BIZ03** | Server ghi thành công, response timeout | Retry | Không tạo bản ghi trùng theo requestId |
| **BIZ04** | App chuyển nền/process death | Mở lại | Dữ liệu đã commit còn; không dựa vào callback UI cũ |

### 20.2. Unit test delegate iOS bằng spy

```swift
import UIKit

@MainActor
final class EditorDelegateSpy: ReportEditorDelegate {
    private(set) var saveRequests: [ReportDraft] = []
    private(set) var cancelCount = 0

    func reportEditor(
        _ editor: ReportEditorViewController,
        didRequestSave draft: ReportDraft
    ) {
        saveRequests.append(draft)
    }

    func reportEditorDidCancel(
        _ editor: ReportEditorViewController
    ) {
        cancelCount += 1
    }
}
```

Trong XCTest/Swift Testing, giữ spy bằng **strong reference của test** khi editor có delegate weak. Nếu spy chỉ được tạo tạm rồi gán, nó có thể bị giải phóng trước khi callback được gửi.

Test bộ nhớ chỉ nên xác nhận weak reference trở thành nil sau khi **mọi owner hợp lệ đã thả**; việc gọi `dismiss()` không đủ nếu coordinator hoặc navigation vẫn đang giữ màn hình theo thiết kế.

### 20.3. Test Android listener cleanup

Với một event hub hoặc SDK có API thêm/xóa listener, dùng **fake SDK** ghi nhận số lượt add/remove:

```text
Given Fragment view đã tạo và quan sát event
When onDestroyView xảy ra
Then removeListener được gọi đúng, callback không truy cập View cũ

Given Fragment được tạo view trở lại
When event được phát một lần
Then chỉ một collector của view hiện hành xử lý
```

Không nhất thiết cần kiểm tra tất cả bằng UI test chậm; phần đăng ký/hủy có thể được test unit/integration với dependency injection.

### 20.4. Quan sát memory là một phép đo, không phải suy đoán

“RAM tăng 5 MB” chưa xác nhận leak. Một kết luận có cơ sở cần ít nhất:

- Object cụ thể được kỳ vọng giải phóng;
- Owner hợp lệ đã kết thúc;
- Có đường tham chiếu còn giữ object;
- Sau sửa đường giữ và thử lại, retention/callback bất thường biến mất.

## 21. Bài tập thực hành

### 21.1. Đề bài

Nhóm phát triển ứng dụng **FieldReports** có hai client:

**iOS UIKit:**

- `ReportListViewController` mở `ReportEditorViewController`.
- Editor dùng closure `onSave = { self.save(...) }`.
- Mỗi lần mở editor, màn hình đăng ký `NotificationCenter.addObserver(... using:)` nhưng không lưu token.
- Một network `Task` giữ `self` và cập nhật UI sau khi user dismiss editor.
- Khi lưu, editor lập tức gọi `didSave` trước khi repository trả kết quả.

**Android Views:**

- `ReportEditorFragment` dùng ViewBinding, nhưng `_binding` không được đặt về null ở `onDestroyView`.
- Fragment thêm một lambda capture `binding` vào `object GlobalReportEvents.listeners`.
- Activity tạo Handler.postDelayed cập nhật status sau một phút.
- RecyclerView item click capture `position` tại thời điểm bind.
- Một coroutine trong `GlobalScope` gửi update vào TextView dù Fragment đã mất View.

**Nghiệp vụ:** Người dùng A nhập báo cáo khi offline, nhấn Lưu, chuyển tài khoản sang B. Kết quả đồng bộ của A đến muộn. Cần không mất dữ liệu A và không hiển thị dữ liệu của A cho B.

### 21.2. Nhiệm vụ

1. Vẽ **đồ thị ownership** cho iOS, chỉ ra ít nhất **hai retain cycle** hoặc đường giữ dài hạn.
2. Chỉ rõ chỗ dùng **weak**, chỗ cần **cancel/remove**, và chỗ **không nên dùng unowned**.
3. Giải thích vì sao một vòng `Activity → View → Listener → Activity` không tự động là memory leak trên Android.
4. Chỉ ra **GC root/path** làm Fragment hoặc Activity Android bị giữ sau lifecycle.
5. Viết bản sửa cho Android Fragment: ViewBinding và Flow collector có vòng đời theo view, hủy subscription khi onDestroyView.
6. Đề xuất cách sửa RecyclerView item click khi danh sách có DiffUtil cập nhật.
7. Phân loại `didRequestSave`, `savedLocally`, `pendingSync` và `synced`: callback nào được phát ở mỗi mốc?
8. Giải thích vì sao `[weak self]` không thay thế cancel Task, và vì sao `Task { [weak self] in guard let self ... }` có thể giữ self qua await.
9. Thiết kế ít nhất **tám ca test** về deinit, memory heap, cleanup, callback trùng, Fragment recreation, RecyclerView, account switching, local commit.
10. Viết checklist khi tích hợp một SDK camera có delegate giữ weak nhưng callback ảnh bất đồng bộ có thể đến sau khi người dùng đóng màn hình.

### 21.3. Gợi ý tự đối chiếu

<details>
<summary>Mở gợi ý sau khi hoàn thành</summary>

**UIKit:**

- Nếu parent/coordinator giữ editor và closure trong editor giữ parent mạnh, có thể có vòng giữ `parent → editor → closure → parent`. Dùng delegate weak hoặc closure `[weak self]` tùy hợp đồng.
- NotificationCenter block observer cần giữ token và remove; closure capture `self` có thể giữ object lâu.
- Task UI có owner và điểm cancel; weak capture giúp giảm retention nhưng không tự dừng công việc, và strong reference sau guard có thể kéo dài qua await.
- `didRequestSave` chưa phải local commit; UI chỉ báo savedLocally sau khi repository trả xác nhận.

**Android:**

- GC có thể thu vòng tham chiếu nội bộ nếu không còn root; singleton event hub giữ lambda/binding là một đường root làm memory leak.
- Dùng viewLifecycleOwner và null binding ở onDestroyView; unsubscribe listener SDK và cancel Job khi scope kết thúc.
- Handler cần removeCallbacks hoặc task có lifecycleScope; RecyclerView dùng item identity/vị trí hiện hành.
- Tránh GlobalScope cho UI.
- Khi callback A đến mà user đang là B, kiểm tra accountId/reportId và cập nhật source of truth đúng phạm vi; UI của B không được hiển thị A.

**Kiểm thử:** Deinit/Memory Graph iOS, heap dump Android, số lần callback sau mở/đóng lặp, add/remove listener cân bằng, process recreation, RecyclerView diff, I/O thất bại, callback sau logout, retry trùng và kiểm tra bản nháp local vẫn tồn tại.

</details>

## 22. Checklist triển khai trong dự án

- [ ] Đã xác định **nguồn phát, người nhận và owner** của mỗi delegate, closure, listener, observer và Task.
- [ ] Với UIKit, biết quan hệ strong/weak/unowned và không tự dùng unowned cho callback có thể đến muộn.
- [ ] Delegate tự định nghĩa class-bound và **weak** khi hợp đồng/lifetime phù hợp.
- [ ] Closure escaping được review capture list và toàn bộ đồ thị tham chiếu, không chỉ `[weak self]`.
- [ ] NotificationCenter block observer có token và cơ chế remove.
- [ ] Combine AnyCancellable được hủy ở scope hợp lý; không dựa vào deinit khi đã có cycle.
- [ ] Swift Task UI có handle cancellation; xử lý result đến muộn và actor isolation.
- [ ] Không nhầm main queue scheduler với chứng minh toàn bộ Swift actor isolation.
- [ ] Android listener được đăng ký/hủy đúng vòng đời; không để singleton giữ Activity/Fragment View cũ.
- [ ] Phân biệt **GC có thể thu cycle cô lập** với **leak do GC root còn giữ object**.
- [ ] Fragment ViewBinding được đặt null trong onDestroyView và collector gắn với **viewLifecycleOwner**.
- [ ] Flow/LiveData không khởi động lại lệnh ghi khi màn hình trở lại STARTED.
- [ ] Handler/Runnable, animation, player và SDK callbacks có điểm remove/cancel rõ.
- [ ] RecyclerView click không dựa vào position cũ; ViewHolder được bind lại đầy đủ.
- [ ] Callback không cập nhật UI của tài khoản/report đã đổi.
- [ ] Trạng thái SavedLocally chỉ xuất hiện sau local commit, Synced chỉ sau xác nhận hợp lệ của backend.
- [ ] Công việc cần qua process death có storage/outbox bền vững, không phụ thuộc View/Task UI.
- [ ] Có unit test listener/observer cleanup và integration test nghiệp vụ.
- [ ] Có memory profiling khi mở/đóng màn hình nhiều lần, không kết luận leak chỉ từ RAM tăng tức thời.
- [ ] Không phát token, payload nhạy cảm hoặc dữ liệu cá nhân trong callback logging/analytics.

## Tài liệu tham khảo chính thức

Các trang có thể thay đổi theo bản iOS, Android và framework; kiểm tra API với toolchain của dự án.

1. [Swift Programming Language — Automatic Reference Counting](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/automaticreferencecounting/).
2. [Swift Programming Language — Closures](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/closures/).
3. [Apple Developer — UITableViewDelegate](https://developer.apple.com/documentation/uikit/uitableviewdelegate).
4. [Apple Developer — UITextFieldDelegate](https://developer.apple.com/documentation/uikit/uitextfielddelegate).
5. [Apple Developer — NotificationCenter](https://developer.apple.com/documentation/foundation/notificationcenter).
6. [Apple Developer — addObserver(forName:object:queue:using:)](https://developer.apple.com/documentation/foundation/notificationcenter/addobserver(forname:object:queue:using:)).
7. [Apple Developer — removeObserver(_:)](https://developer.apple.com/documentation/foundation/notificationcenter/removeobserver(_:)).
8. [Apple Developer — Combine AnyCancellable](https://developer.apple.com/documentation/combine/anycancellable).
9. [Apple Developer — MainActor](https://developer.apple.com/documentation/swift/mainactor).
10. [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/diagnosing-memory-thread-and-crash-issues-early).
11. [Android Developers — Handle UI events](https://developer.android.com/develop/ui/views/components/button).
12. [Android Developers — Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle).
13. [Android Developers — View Binding](https://developer.android.com/topic/libraries/view-binding).
14. [Android Developers — Lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/lifecycle).
15. [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow).
16. [Android Developers — Kotlin coroutines](https://developer.android.com/kotlin/coroutines).
17. [Android Developers — RecyclerView](https://developer.android.com/develop/ui/views/layout/recyclerview).
18. [Android Developers — Android Studio Memory Profiler](https://developer.android.com/studio/profile/memory-profiler).
19. [Android Developers — Memory management](https://developer.android.com/topic/performance/memory).
20. [Android Developers — Get a result from an activity](https://developer.android.com/training/basics/intents/result).

**Ghi nhớ:** Quản lý delegate và callback đúng không có nghĩa **thêm weak ở khắp nơi**. Cần xác định **ai sở hữu đối tượng, ai giữ callback, khi nào trách nhiệm kết thúc và dữ liệu nào là nguồn chân lý**. Với Swift/UIKit, tránh retain cycle trong ARC; với Android Views, tránh những đường tham chiếu còn sống từ singleton/SDK/queue và dọn listener theo lifecycle. Cả hai nền tảng phải ngăn callback cũ sửa sai giao diện hoặc báo sai trạng thái dữ liệu.
