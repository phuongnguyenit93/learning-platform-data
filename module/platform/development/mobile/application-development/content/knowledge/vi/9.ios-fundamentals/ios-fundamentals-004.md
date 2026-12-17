# Delegate, notification và cơ chế phối hợp đối tượng

> **Chương:** Nền tảng iOS  
> **Phạm vi:** Các đối tượng và luồng sự kiện trong ứng dụng iOS viết bằng Swift với UIKit hoặc SwiftUI; liên hệ tới camera, quyền truy cập, vòng đời ứng dụng, lưu trữ ngoại tuyến, tác vụ nền và những thành phần iOS nằm trong ứng dụng đa nền tảng.

Trong một ứng dụng iOS, nhiều đối tượng cần phối hợp mà không nên biết quá nhiều về nhau: màn hình sửa biên bản cần thông báo đã lưu; danh sách phải cập nhật khi kho dữ liệu thay đổi; một dịch vụ đồng bộ cần phản ánh kết quả lên những màn hình đang mở; còn hệ điều hành gửi các sự kiện vòng đời và thông báo tới ứng dụng. Có thể kết nối mọi thứ bằng cách truyền tham chiếu trực tiếp và gọi phương thức của nhau, nhưng cách đó sớm tạo ra sự phụ thuộc chằng chịt, vòng giữ bộ nhớ và các lỗi chỉ xuất hiện khi người dùng đổi màn hình hoặc đưa ứng dụng xuống nền.

Hai cơ chế quan trọng của hệ sinh thái Apple là **delegate** (ủy nhiệm qua giao thức) và **notification** (phát sự kiện tới các bên quan tâm). Chúng giải quyết những bài toán khác nhau: **delegate phù hợp cho cuộc trao đổi có đối tác được chỉ định**, còn **NotificationCenter thích hợp thông báo một sự kiện cho nhiều bên nghe trong cùng tiến trình**. Ngoài ra còn có closure, observable state, Combine, Swift concurrency và hệ thống thông báo tới người dùng (**UserNotifications**). Chọn sai cơ chế có thể khiến ứng dụng khó kiểm thử, UI nhận sự kiện nhầm scene, hoặc dữ liệu bị coi là đã đồng bộ khi mới chỉ phát một notification.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **protocol, delegate, data source, callback, observer, notification** và cách chúng khác với việc gọi đối tượng trực tiếp.
2. Xây dựng delegate Swift có ranh giới trách nhiệm rõ ràng, xác định chủ sở hữu và sử dụng **weak** khi phù hợp để tránh vòng tham chiếu mạnh.
3. Gửi, đăng ký, lọc và hủy quan sát thông báo bằng **NotificationCenter**; hiểu ý nghĩa của name, object và userInfo.
4. Phân biệt **NotificationCenter** với **UNUserNotificationCenter**, local/remote push, sự kiện UI và trạng thái nghiệp vụ.
5. So sánh delegate, closure, NotificationCenter, Combine, SwiftUI Observation và async/await để chọn cơ chế phối hợp thích hợp.
6. Quản lý đúng luồng thực thi, lifecycle và phạm vi scene khi xử lý callback bất đồng bộ trên iPhone/iPad.
7. Áp dụng các cơ chế trên cho ứng dụng lưu biên bản ngoại tuyến, xử lý quyền camera và đồng bộ nền mà không đánh mất tính nhất quán dữ liệu.

## 1. Vì sao các đối tượng cần cơ chế phối hợp?

Giả sử ứng dụng **FieldNotes** dùng để kiểm tra thiết bị tại hiện trường. Người dùng tạo biên bản **R-101**, chụp ảnh và chọn **Lưu trên thiết bị**. Sau khi dữ liệu được ghi cục bộ thành công, màn hình soạn thảo nên đóng; danh sách biên bản nên làm mới; nếu kết nối mạng khả dụng, thành phần đồng bộ có thể lên lịch gửi. Nếu người dùng mở hai cửa sổ trên iPad, mỗi cửa sổ cũng cần phản ánh trạng thái mới mà không vô tình điều hướng cửa sổ còn lại.

~~~mermaid
flowchart TD
    U["Người dùng nhấn Lưu"] --> E["ReportEditor"]
    E --> R["Repository: ghi dữ liệu cục bộ"]
    R --> D{"Ghi bền vững thành công?"}
    D -->|Không| X["Editor: hiện lỗi, cho phép thử lại"]
    D -->|Có| A["Delegate/closure báo kết quả cho nơi mở editor"]
    D -->|Có| N["Repository phát sự kiện thay đổi"]
    A --> L["Điều hướng/đóng màn hình editor"]
    N --> O1["Danh sách của Scene A làm mới"]
    N --> O2["Danh sách của Scene B làm mới"]
    N --> S["Bộ điều phối đồng bộ xem hàng đợi đã lưu"]
    S --> API["API máy chủ khi điều kiện cho phép"]
~~~

Sơ đồ tách **ba loại giao tiếp**:

| Loại | Câu hỏi | Cơ chế có thể phù hợp |
| --- | --- | --- |
| **Yêu cầu có chủ đích** | “Hãy lưu biên bản R-101” hoặc “Hãy mở màn hình sửa.” | Gọi phương thức qua protocol/service, hàm async hoặc closure. |
| **Phản hồi tới người khởi tạo** | “Màn hình editor đã hoàn thành lưu; hãy đóng nó.” | Delegate hoặc callback cho một đối tượng quan tâm cụ thể. |
| **Sự kiện đã xảy ra** | “Dữ liệu R-101 trong repository đã thay đổi; những ai quan tâm hãy tự làm mới.” | NotificationCenter hoặc luồng trạng thái/sự kiện được quan sát. |

**Thông báo sự kiện không thay thế bản thân dữ liệu.** Dòng chữ “Đã lưu” chỉ được hiển thị sau khi tầng lưu trữ xác nhận thành công; việc gọi hàm post notification không chứng minh giao dịch database đã commit. Cũng vậy, sự kiện “Bắt đầu gửi” khác với xác nhận “Máy chủ đã nhận”.

### 1.1. Giảm phụ thuộc nhưng vẫn giữ trách nhiệm rõ

Nếu ReportEditor gọi thẳng **ReportListViewController.shared.reloadData()**, màn hình sửa phụ thuộc vào một danh sách cụ thể, giả định app chỉ có một scene và khó tái sử dụng trong màn hình khác. Nếu editor nhận **delegate** mô tả “đã lưu thành công”, editor không cần biết ai đang mở mình. Nếu repository phát **sự kiện thay đổi dữ liệu**, nhiều nơi có thể quan sát mà repository không phải giữ tham chiếu tới từng màn hình.

Tuy nhiên, càng nhiều broadcast toàn cục càng khó lần theo luồng sự kiện. Không nên thay tất cả lời gọi phương thức bằng notification. Phải chọn cơ chế theo **số bên nhận, phạm vi sở hữu, tính đồng bộ, khả năng trả kết quả và vòng đời**.

## 2. Delegate là gì?

**Delegate pattern** là mô hình một đối tượng giao một phần quyết định hoặc phản hồi sự kiện cho đối tượng khác. Trong Swift, hợp đồng thường được biểu diễn bằng **protocol**. Đối tượng nguồn biết *delegate cần hỗ trợ những phương thức nào* nhưng không cần biết lớp cụ thể đang triển khai chúng.

Ví dụ trong UIKit:

- **UITextFieldDelegate** được hỏi trước một số thao tác nhập liệu hoặc khi người dùng hoàn tất nhập.
- **UITableViewDelegate** xử lý các hành vi tương tác với bảng; **UITableViewDataSource** cung cấp dữ liệu và cấu trúc ô cho bảng.
- **UINavigationControllerDelegate** nhận các callback liên quan thay đổi điều hướng.
- **UIApplicationDelegate** và **UISceneDelegate** tiếp nhận những sự kiện vòng đời/tích hợp do hệ thống gọi.
- **UNUserNotificationCenterDelegate** phối hợp xử lý thông báo hệ thống ở những thời điểm phù hợp.

Các delegate của framework có chữ ký và quy tắc riêng. Không nên giả định mọi thuộc tính tên **delegate** đều weak hoặc mọi callback đều chạy trên main thread; phải xem hợp đồng API cụ thể.

### 2.1. Protocol mô tả hợp đồng, không tạo đối tượng

~~~swift
protocol ReportEditorDelegate: AnyObject {
    func reportEditor(
        _ editor: ReportEditorViewController,
        didPersist reportID: String
    )
}
~~~

Đọc giao thức:

- **ReportEditorDelegate** định nghĩa thông điệp “editor đã lưu bền vững biên bản”.
- **AnyObject** giới hạn đối tượng triển khai ở **kiểu tham chiếu**, giúp thuộc tính delegate có thể được khai báo **weak**.
- **didPersist** là tên mang ý nghĩa **sự kiện đã hoàn tất**, không có nghĩa người dùng chỉ vừa nhấn nút Lưu.
- Tham số **editor** cho phép nơi nhận biết màn hình nào đã phát callback; **reportID** chỉ rõ đối tượng nghiệp vụ.

Một protocol không tự bảo đảm dữ liệu thật đã lưu. Bộ xử lý chỉ được gọi **didPersist** ở nhánh repository thực sự xác nhận thành công.

### 2.2. Ví dụ UIKit: editor gọi delegate sau khi lưu

~~~swift
import UIKit

protocol ReportEditorDelegate: AnyObject {
    func reportEditor(
        _ editor: ReportEditorViewController,
        didPersist reportID: String
    )
}

final class ReportEditorViewController: UIViewController {
    weak var delegate: ReportEditorDelegate?

    // Được gọi từ nhánh thành công của thao tác lưu cục bộ.
    // Ví dụ không triển khai database thật.
    func localSaveDidSucceed(reportID: String) {
        delegate?.reportEditor(self, didPersist: reportID)
    }
}

final class ReportListViewController:
    UIViewController, ReportEditorDelegate {

    func openNewReport() {
        let editor = ReportEditorViewController()
        editor.delegate = self
        present(editor, animated: true)
    }

    func reportEditor(
        _ editor: ReportEditorViewController,
        didPersist reportID: String
    ) {
        editor.dismiss(animated: true)
        // Đọc lại dữ liệu từ repository thay vì tin cache của UI.
        print("Biên bản đã lưu: " + reportID)
    }
}
~~~

**Luồng điều khiển:**

~~~text
ReportListViewController (delegate)
    |
    | tạo và present
    v
ReportEditorViewController
    |
    | repository xác nhận lưu cục bộ
    v
delegate?.reportEditor(editor, didPersist: "R-101")
    |
    v
ReportListViewController đóng editor / đọc lại dữ liệu
~~~

Đoạn mã chỉ minh họa cơ chế ủy nhiệm; trong app hoàn chỉnh, sự kiện lưu được tạo qua use case/repository, có xử lý lỗi và cập nhật UI theo main actor. Để nhận một callback thành công, controller mở editor phải còn sống; delegate được khai báo weak nên không giữ controller đó tồn tại chỉ vì còn tham chiếu từ editor.

### 2.3. Tại sao thường dùng weak cho delegate?

Với ARC (Automatic Reference Counting), hai đối tượng **giữ mạnh lẫn nhau** có thể không được giải phóng:

~~~mermaid
flowchart LR
    A["ListViewController"] -->|"strong: giữ/present editor"| B["Editor"]
    B -->|"strong delegate: gây vòng giữ"| A
~~~

Khai báo:

~~~swift
weak var delegate: ReportEditorDelegate?
~~~

sẽ không tăng số tham chiếu mạnh tới delegate, giúp tránh **retain cycle** trong những quan hệ chủ sở hữu phù hợp. Vì weak có thể tự trở thành nil khi đối tượng được giải phóng, thuộc tính phải là kiểu tham chiếu có thể gán nil. Nếu protocol không giới hạn **AnyObject**, không thể áp dụng weak theo cách này với mọi kiểu giá trị.

**Không có quy tắc mọi delegate trong iOS đều weak.** Tài liệu API quyết định chính sách sở hữu; khi tự thiết kế delegate hai chiều giữa đối tượng nguồn và đối tượng sở hữu, weak thường là lựa chọn hợp lý. Nếu delegate chỉ tồn tại dưới dạng biến cục bộ và không được đối tượng nào giữ mạnh, nó có thể bị giải phóng quá sớm; cần quản lý quyền sở hữu rõ ràng.

### 2.4. Delegate có thể hỏi ý kiến, không chỉ báo tin

Một delegate cũng có thể quyết định **cho phép hay từ chối** hành động. Ví dụ khái niệm:

~~~swift
protocol ReportDeletionDelegate: AnyObject {
    func canDeleteReport(id: String) -> Bool
    func didDeleteReport(id: String)
}
~~~

**canDeleteReport** là truy vấn cần kết quả ngay; **didDeleteReport** là thông báo sau hành động. Hai lời gọi có mục đích khác nhau. Không nên dùng NotificationCenter như một cách thay thế trực tiếp cho câu hỏi đồng bộ có kết quả Bool từ đúng một đối tượng được chỉ định.

Nếu việc xác định có thể xóa cần truy vấn server/database, không nên giữ một callback UI đồng bộ chờ tác vụ lâu. Hãy thiết kế API bất đồng bộ riêng, hiển thị trạng thái đang xử lý và cập nhật khi có kết quả.

### 2.5. Data source khác delegate thế nào?

Trong UIKit, data source thường trả lời **“cần hiển thị dữ liệu gì?”**; delegate thường xử lý **“người dùng tương tác ra sao?”**. Với UITableView:

| Giao thức | Trách nhiệm điển hình |
| --- | --- |
| **UITableViewDataSource** | Số section, số hàng, đối tượng UITableViewCell tương ứng. |
| **UITableViewDelegate** | Phản hồi chọn hàng, một số tùy biến hiển thị/bố cục theo API. |

Một đối tượng có thể triển khai cả hai giao thức, nhưng chúng vẫn là **hai vai trò**. Nếu dữ liệu cập nhật do đồng bộ ngoại tuyến, data source cần nhận snapshot mới từ repository; bản thân delegate không tạo ra một cơ chế đồng bộ tự động.

## 3. NotificationCenter: phát sự kiện tới các observer trong tiến trình

**NotificationCenter** triển khai mô hình đăng ký/phát thông báo. Nguồn phát không cần biết cụ thể có bao nhiêu người nhận. Một observer quan tâm tới **tên sự kiện** và có thể lọc thêm theo **object**; thông tin bổ sung có thể nằm trong **userInfo**.

Ví dụ khi repository ghi biên bản thành công, cả màn hình danh sách, badge “Chờ đồng bộ” và một thành phần điều phối khác có thể cần biết **dữ liệu đã thay đổi**.

~~~mermaid
flowchart TD
    R["ReportRepository"] -->|"post: reportDidPersist"| N["NotificationCenter.default"]
    N --> A["Observer Scene A: làm mới danh sách"]
    N --> B["Observer Scene B: làm mới badge"]
    N --> C["Observer logging: ghi sự kiện đã lọc"]
~~~

**Điều kiện quan trọng:** NotificationCenter mặc định là cơ chế **trong cùng tiến trình ứng dụng**. Nó **không phải push notification qua mạng**, không tự gửi sự kiện tới server, không tự lưu sự kiện khi app bị tắt và không đảm bảo một scene sẽ được tạo chỉ để nhận notification.

### 3.1. Name, object và userInfo

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **name** | Định danh loại sự kiện được phát. | ReportDidPersist, ReportDidSync. |
| **object** | Nguồn phát hoặc đối tượng liên quan; observer có thể lọc theo nguồn. | Một instance repository, hoặc nil khi không dùng bộ lọc nguồn. |
| **userInfo** | Dictionary chứa dữ liệu bổ sung cho người quan sát. | reportId, version, event identifier không nhạy cảm. |

Nên định nghĩa tên notification ở **một nơi thống nhất** thay vì rải các chuỗi khác nhau trong mã:

~~~swift
import Foundation

extension Notification.Name {
    static let reportDidPersist =
        Notification.Name("com.example.fieldnotes.reportDidPersist")
    static let reportDidSync =
        Notification.Name("com.example.fieldnotes.reportDidSync")
}
~~~

Các tên này chỉ là định danh nội bộ minh họa, không phải cơ chế bảo mật hay tên push service. Với ứng dụng lớn, một namespace rõ ràng giảm nguy cơ trùng tên và giúp tìm các nơi phát/nhận sự kiện.

### 3.2. Phát sự kiện sau khi thao tác hoàn thành

~~~swift
import Foundation

func publishReportPersisted(reportID: String) {
    // Chỉ gọi sau khi repository đã xác nhận commit cục bộ.
    NotificationCenter.default.post(
        name: .reportDidPersist,
        object: nil,
        userInfo: ["reportId": reportID]
    )
}
~~~

**Không phát ReportDidPersist trước khi transaction lưu trữ hoàn tất**, vì observer có thể lập tức tải lại database và không thấy bản ghi, hoặc tệ hơn, hiển thị “Đã lưu” dù transaction thất bại. Thứ tự giữa việc commit và phát notification phải được xác định trong use case/repository, không đặt theo cảm hứng của tầng UI.

Một notification biểu diễn **sự kiện** đã xảy ra; không nên nhồi toàn bộ biên bản hoặc dữ liệu nhạy cảm vào userInfo rồi coi đó là nơi lưu trữ chung. Có thể truyền **reportID** để observer đọc dữ liệu cập nhật từ nguồn sự thật.

### 3.3. Đăng ký bằng closure và giữ token để hủy

~~~swift
import Foundation

final class ReportChangeObserver {
    private var token: NSObjectProtocol?

    init() {
        token = NotificationCenter.default.addObserver(
            forName: .reportDidPersist,
            object: nil,
            queue: .main
        ) { [weak self] notification in
            guard
                let self,
                let reportID = notification.userInfo?["reportId"] as? String
            else { return }

            self.refreshIfRelevant(reportID: reportID)
        }
    }

    private func refreshIfRelevant(reportID: String) {
        print("Dữ liệu thay đổi: " + reportID)
        // Thực tế: đọc snapshot mới từ repository nếu cần.
    }

    deinit {
        if let token {
            NotificationCenter.default.removeObserver(token)
        }
    }
}
~~~

Ở đây, **token** đại diện cho lượt đăng ký bằng closure; đối tượng lưu token và gọi **removeObserver** khi không còn dùng. **[weak self]** tránh closure được trung tâm thông báo giữ lại làm đối tượng observer tồn tại vô hạn. Thuộc tính **queue: .main** được chọn vì ví dụ có thể chuyển sang cập nhật UI. Nếu observer xử lý công việc nặng, không nên chặn main thread: chuyển sang tầng xử lý phù hợp và tuân thủ yêu cầu đồng thời.

Với API observer dùng selector, cách quản lý vòng đời có những quy tắc riêng theo phiên bản hệ điều hành; không nên sao chép cơ học từ ví dụ closure sang selector. Trong thực hành, quản lý **đăng ký và hủy quan sát tường minh** thường giúp tránh lặp callback và làm rõ trách nhiệm sở hữu.

### 3.4. Thời điểm phát và thứ tự thực thi

Việc **post** một NotificationCenter notification **không phải gửi vào một hàng đợi bền vững**. Cách callback chạy phụ thuộc API đăng ký, queue được chọn và bối cảnh luồng phát. Với observer không chỉ định queue, không nên mặc định callback luôn đến main thread; khi cập nhật UIKit/SwiftUI, cần bảo đảm chuyển sang **MainActor/main thread** phù hợp.

Không dùng NotificationCenter để:

- Bảo đảm sự kiện vẫn được nhận sau khi tiến trình app bị hệ điều hành kết thúc.
- Gửi yêu cầu qua Internet hoặc tới thiết bị khác.
- Yêu cầu nhiều observer trả lời **một kết quả duy nhất có thứ tự xác định**.
- Thay thế cơ chế giao dịch database hoặc xác nhận từ máy chủ.
- Đồng bộ giữa app và app extension theo giả định rằng chúng luôn cùng tiến trình.

Nếu observer cần trạng thái hiện tại khi nó được tạo muộn, nó phải **đọc repository/observable state**. Một sự kiện đã phát trước khi đăng ký thường không được NotificationCenter tự phát lại cho observer mới.

## 4. NotificationCenter không phải UserNotifications

Trong tài liệu Apple, từ **notification** xuất hiện ở nhiều tầng. Nếu không phân biệt, nhóm có thể nhầm một thông điệp nội bộ với thông báo hiện trên màn hình khóa của người dùng.

| Cơ chế | Phạm vi | Ai nhận? | Ví dụ |
| --- | --- | --- | --- |
| **NotificationCenter** | Các observer trong cùng tiến trình ứng dụng. | Đối tượng đã đăng ký tên sự kiện, theo các bộ lọc tương ứng. | Repository phát **reportDidPersist**, UI đang mở làm mới. |
| **NSNotification/Notification.Name** | Đối tượng dữ liệu biểu diễn sự kiện trong NotificationCenter. | Được truyền qua cơ chế observer. | **UIApplication.didBecomeActiveNotification** theo các API tương ứng. |
| **UNUserNotificationCenter** | Hệ thống quản lý **user notifications** của ứng dụng. | Người dùng trên thiết bị và ứng dụng qua delegate/callback thích hợp. | Nhắc người dùng một biên bản cần kiểm tra. |
| **Local notification** | Yêu cầu thông báo được ứng dụng lập lịch trên thiết bị. | Hệ điều hành trình bày theo cấu hình, quyền và điều kiện. | Nhắc kiểm tra biên bản vào thời điểm hợp lệ. |
| **Remote notification/APNs** | Payload đi từ hệ thống gửi qua Apple Push Notification service tới thiết bị. | Hệ điều hành và app theo loại thông báo, trạng thái và quyền. | Máy chủ báo có biên bản được giao mới. |

**Không có chuyện gọi NotificationCenter.default.post là tự tạo push notification**. Local/remote user notifications cần hệ thống **UserNotifications**, cấu hình quyền, nội dung, kênh phân phối và giới hạn hoạt động phù hợp.

### 4.1. UserNotifications và quyền từ người dùng

Khi ứng dụng muốn gửi các thông báo hiển thị cảnh báo, âm thanh hoặc badge, thường cần yêu cầu **quyền thông báo** theo API phù hợp. Không nên xin quyền ngay khi ứng dụng mở chỉ vì có thể dùng một ngày nào đó; cần giải thích lợi ích và xin tại ngữ cảnh phù hợp.

Ví dụ yêu cầu quyền cho loại thông báo được sử dụng:

~~~swift
import UserNotifications

func requestVisibleNotificationPermission() async throws -> Bool {
    let options: UNAuthorizationOptions = [.alert, .sound, .badge]
    return try await UNUserNotificationCenter.current()
        .requestAuthorization(options: options)
}
~~~

Kết quả Bool phản ánh quyết định mà hệ thống trả về trong yêu cầu tương ứng; trạng thái quyền thực tế có thể thay đổi trong Settings, có các cấp quyền khác nhau tùy phiên bản và loại thông báo. Khi cần hiển thị UI, hãy đọc **notificationSettings()** và thiết kế đường xử lý khi quyền bị từ chối. Đoạn mã trên chưa lập lịch một thông báo và chưa đăng ký APNs.

Nếu tính năng chỉ cần **sự kiện nội bộ để cập nhật màn hình**, không nên yêu cầu quyền user notification. Người dùng có thể tắt mọi thông báo hiển thị mà app vẫn phải quản lý dữ liệu cục bộ và làm mới UI bình thường.

### 4.2. UNUserNotificationCenterDelegate dùng làm gì?

**UNUserNotificationCenterDelegate** là delegate do hệ thống gọi khi cần phối hợp cách trình bày hoặc xử lý hành động liên quan user notification theo API hỗ trợ.

| Callback tiêu biểu | Ý nghĩa |
| --- | --- |
| **userNotificationCenter(_:willPresent:withCompletionHandler:)** | Ứng dụng đang foreground và hệ thống cần biết cách trình bày một notification đến. |
| **userNotificationCenter(_:didReceive:withCompletionHandler:)** | Người dùng tương tác với notification hoặc thực hiện một hành động liên quan. |

Ví dụ khung xử lý:

~~~swift
import UserNotifications

final class NotificationCoordinator: NSObject, UNUserNotificationCenterDelegate {
    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification,
        withCompletionHandler completionHandler:
            @escaping (UNNotificationPresentationOptions) -> Void
    ) {
        // Minh họa lựa chọn trình bày khi ứng dụng foreground.
        completionHandler([.banner, .sound])
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler: @escaping () -> Void
    ) {
        // Phân tích action và ID nghiệp vụ; đưa tới bộ điều hướng
        // khi app/scene đã ở trạng thái sẵn sàng.
        completionHandler()
    }
}
~~~

Đoạn này chỉ phác họa hợp đồng delegate; trong dự án dùng **Swift Concurrency kiểm tra chặt**, chữ ký actor isolation và API có thể cần được điều chỉnh theo **iOS SDK/Swift toolchain** đang chọn. Không coi mã là toàn bộ quy trình APNs. Phải gọi completion handler theo đúng hợp đồng, tránh để hệ thống chờ vô hạn.

Một đối tượng điều phối delegate phải được **giữ sống** ở phạm vi phù hợp:

~~~swift
final class NotificationServices {
    private let coordinator = NotificationCoordinator()

    func configure() {
        UNUserNotificationCenter.current().delegate = coordinator
    }
}
~~~

**NotificationServices** trong ví dụ cần được một chủ sở hữu thực tế giữ mạnh trong suốt thời gian sử dụng. Không nên gán một instance mới không được giữ lại rồi hy vọng hệ thống luôn duy trì nó. Cách tích hợp có thể ở cấp AppDelegate hoặc dependency container của SwiftUI App.

### 4.3. User notification không phải cơ chế truyền dữ liệu nghiệp vụ bền vững

Một remote notification có thể đến muộn, bị gom nhóm, không được giao ngay, hoặc không kích hoạt tác vụ nền theo kỳ vọng. Với **silent/background notification**, hệ điều hành còn áp dụng các giới hạn riêng; không nên sử dụng nó như một hệ thống queue đảm bảo thực thi tức thời.

Đối với FieldNotes:

1. Máy chủ có thể gửi remote notification “Có biên bản mới” theo quy trình APNs hợp lệ.
2. Khi ứng dụng có cơ hội xử lý, nó **xác thực và gọi API** để lấy dữ liệu thật.
3. Repository cập nhật dữ liệu cục bộ và phát trạng thái/sự kiện phù hợp tới các màn hình.
4. Nếu người dùng bấm thông báo, router điều hướng tới **biên bản phù hợp trong scene phù hợp**, không dùng payload push như bằng chứng duy nhất rằng dữ liệu đã tồn tại trong database.

Push payload không nên chứa thông tin nhạy cảm không cần thiết. Quyền thông báo hiển thị, entitlement/capability, môi trường APNs, token thiết bị và phần server đều cần cấu hình riêng trước khi phát hành.

## 5. Những cơ chế phối hợp khác trong Swift và SwiftUI

Delegate và NotificationCenter không phải hai lựa chọn duy nhất. Swift cung cấp nhiều cách truyền kết quả hoặc theo dõi trạng thái với mức liên kết và yêu cầu vòng đời khác nhau.

### 5.1. Closure callback: gọn cho một kết quả cục bộ

Nếu một màn hình con chỉ cần trả về kết quả cho màn hình cha, closure có thể đơn giản hơn một protocol delegate riêng:

~~~swift
import UIKit

final class ReportEditorViewController: UIViewController {
    var onPersisted: ((String) -> Void)?

    func localSaveDidSucceed(reportID: String) {
        onPersisted?(reportID)
    }
}

final class ReportListViewController: UIViewController {
    func openEditor() {
        let editor = ReportEditorViewController()

        editor.onPersisted = { [weak self, weak editor] reportID in
            guard let self else { return }
            editor?.dismiss(animated: true)
            self.refreshListAfterPersist(reportID: reportID)
        }

        present(editor, animated: true)
    }

    private func refreshListAfterPersist(reportID: String) {
        print("Tải lại dữ liệu biên bản " + reportID)
    }
}
~~~

**Khi nào closure hợp lý?** Một callback hoặc vài callback gắn với một thao tác có phạm vi rõ, không cần định nghĩa giao thức tái sử dụng rộng. **Khi nào delegate tốt hơn?** Nhiều callback có hợp đồng rõ, nhiều kiểu có thể triển khai, hoặc API lâu dài cần ý nghĩa thống nhất.

Closure cũng có thể tạo retain cycle nếu đối tượng sở hữu closure và closure **capture mạnh** ngược lại đối tượng sở hữu (hoặc đối tượng khác giữ nó). **[weak self]** là một lựa chọn phổ biến khi callback có thể tồn tại lâu hơn màn hình. Không lạm dụng **unowned** khi chưa chắc thời gian sống của đối tượng vì truy cập tham chiếu không còn tồn tại có thể gây crash.

### 5.2. Async/await: một yêu cầu cần kết quả

Khi một hành động cần chờ lưu dữ liệu hoặc gọi API, **async/await** mô tả trình tự rõ ràng hơn việc phát notification rồi chờ một observer đoán kết quả:

~~~swift
struct Report: Sendable {
    let id: String
    let note: String
}

protocol ReportSaving {
    func saveLocally(_ report: Report) async throws
}

@MainActor
final class ReportEditorModel {
    private let saver: any ReportSaving
    private(set) var isSaving = false

    init(saver: any ReportSaving) {
        self.saver = saver
    }

    func save(_ report: Report) async throws {
        isSaving = true
        defer { isSaving = false }

        try await saver.saveLocally(report)
        // Chỉ đến đây nếu thao tác saveLocally thành công.
    }
}
~~~

Ví dụ giới hạn ở **hợp đồng và thứ tự xử lý**, không cung cấp database. View có thể gọi model, chờ kết quả và chỉ sau đó báo delegate hoặc đóng giao diện. Protocol **ReportSaving** giúp thay repository thực bằng bản giả khi unit test. Trạng thái **isSaving** được cô lập vào MainActor trong ví dụ, nhưng phải có cơ chế quan sát thích hợp như **@Observable** hoặc **@Published** nếu UI cần tự động vẽ lại.

**Async/await không tự bảo đảm persistence.** Điều đó nằm trong implementation của saver, transaction database và cách xử lý khi ứng dụng bị kết thúc. Một hàm async có thể bị hủy hoặc thất bại; bên gọi phải xử lý lỗi và chính sách retry. Các kiểu truyền qua ranh giới concurrency cần tuân thủ quy tắc **Sendable/actor isolation** phù hợp phiên bản Swift.

### 5.3. Combine: luồng sự kiện hoặc trạng thái có thể đăng ký

**Combine** là framework phản ứng của Apple, có publisher và subscriber. Nó có thể kết hợp nhiều nguồn dữ liệu, chuyển scheduler, xử lý lỗi hoặc hủy đăng ký. **NotificationCenter** có thể được kết nối với Combine publisher:

~~~swift
import Foundation
import Combine

final class ReportEvents {
    private var cancellables = Set<AnyCancellable>()

    init() {
        NotificationCenter.default.publisher(for: .reportDidPersist)
            .compactMap { $0.userInfo?["reportId"] as? String }
            .receive(on: DispatchQueue.main)
            .sink { reportID in
                print("Nhận sự kiện lưu: " + reportID)
            }
            .store(in: &cancellables)
    }
}
~~~

**AnyCancellable** đại diện cho đăng ký; giữ nó khi còn cần và hủy khi kết thúc thời gian sống phù hợp. Khi ReportEvents bị giải phóng, các cancellables cũng được giải phóng theo chính sách của Combine. Với dữ liệu UI thực tế, cần tránh những retain cycle do **sink** capture self mạnh.

Với dữ liệu thay đổi liên tục, publisher của **trạng thái hiện tại** có thể phù hợp hơn một chuỗi notification “dữ liệu đã đổi”, vì subscriber cần biết **giá trị mới nhất** khi vừa được tạo. Tuy nhiên, một publisher event đơn thuần cũng không tự phát lại quá khứ; hành vi replay phụ thuộc loại publisher và cấu trúc pipeline.

### 5.4. SwiftUI Observation: giao diện theo trạng thái, không theo lệnh reload

Trên các phiên bản hệ điều hành hỗ trợ **Observation** (ví dụ iOS 17+), SwiftUI có thể quan sát các thuộc tính của một model **@Observable**. Với các dự án hỗ trợ iOS thấp hơn, mô hình **ObservableObject/@Published** hoặc cách quản lý trạng thái phù hợp vẫn được sử dụng.

~~~swift
import Observation

@MainActor
@Observable
final class ReportListState {
    var pendingCount = 0
    var selectedReportID: String?
}
~~~

Khi thay đổi **pendingCount** thông qua model được SwiftUI quan sát, những thành phần phụ thuộc vào nó có thể được làm mới. **Không cần bắn một notification toàn cục chỉ để yêu cầu view redraw** nếu đã có mô hình trạng thái đáng tin và view được liên kết đúng.

**State observation** và **domain event** có thể cùng tồn tại: repository phát luồng snapshot mới từ database; model nhận và cập nhật pendingCount; SwiftUI hiển thị kết quả. Sự kiện “biên bản đã ghi” nên giúp điều phối quy trình, nhưng **nguồn sự thật** vẫn là repository, không phải bộ đếm cập nhật thủ công ở nhiều view.

### 5.5. AsyncSequence/AsyncStream khi xử lý chuỗi sự kiện

Swift Concurrency hỗ trợ **AsyncSequence** để tiêu thụ các giá trị theo thời gian bằng **for await**. Một dịch vụ có thể cung cấp luồng sự kiện đã được cấu trúc dữ liệu rõ ràng thay vì yêu cầu mỗi client tự đăng ký notification name và giải mã userInfo.

Giả mã định hướng:

~~~text
for await event in reportEvents {
    switch event {
        case reportPersisted(id): làm mới biên bản liên quan
        case reportSynced(id): hiển thị trạng thái mới từ repository
        case syncFailed(id, reason): ghi log / thông báo đúng scene
    }
}
~~~

Đây là **giả mã**, không phải cú pháp Swift có thể copy để biên dịch. Trong triển khai thật, cần xây **AsyncSequence hoặc AsyncStream** với chính sách hủy đăng ký, buffer, đóng stream và actor isolation. Một stream cũng không tự biến sự kiện thành dữ liệu bền vững sau khi app bị kết thúc.

## 6. Chọn cơ chế nào? Ma trận quyết định

| Nhu cầu | Ưu tiên cân nhắc | Vì sao | Cảnh báo |
| --- | --- | --- | --- |
| Một màn hình con báo đã hoàn thành cho nơi mở nó. | **Delegate** hoặc **closure**. | Người nhận cụ thể; có thể truyền kết quả rõ ràng. | Tránh retain cycle và callback sau khi màn hình đã biến mất. |
| TextField hỏi có được thay đổi ký tự không. | **UITextFieldDelegate** theo hợp đồng UIKit. | UIKit yêu cầu callback đồng bộ ở điểm ra quyết định. | Không gọi mạng trong một hàm trả kết quả tức thời. |
| Nhiều màn hình muốn biết một event đã xảy ra. | **NotificationCenter** hoặc luồng event được quản lý. | Nguồn không cần biết từng observer. | Không phải nguồn dữ liệu, không replay tự động. |
| Màn hình hiển thị số bản ghi chờ đồng bộ hiện tại. | **Observable state / repository publisher**. | Có giá trị hiện tại và cập nhật theo dữ liệu. | Tránh tự tăng/giảm counter chỉ dựa trên event rời rạc. |
| Gửi biên bản, chờ kết quả hoặc lỗi. | **async/await + repository protocol**. | Kết quả và đường lỗi rõ ràng. | Xử lý cancellation, timeouts và idempotency. |
| Luồng event phức tạp cần lọc, gộp, hủy. | **Combine hoặc AsyncSequence**. | Quản lý chuỗi dữ liệu theo thời gian. | Chú ý vòng đời subscription, scheduler và backpressure/buffer. |
| Hệ điều hành thông báo người dùng và nhận tương tác. | **UserNotifications + delegate**. | Là đường chính thức cho local/remote user notification. | Permission, signing, APNs và điều kiện giao hàng riêng. |
| Dữ liệu phải còn sau khi app bị kill. | **Database/tệp + hàng đợi bền vững**. | Có dữ liệu để khôi phục. | Không notification hoặc closure nào thay thế transaction. |

### 6.1. Ba câu hỏi trước khi chọn công cụ

1. **Ai là người nhận?** Một đối tượng cụ thể, nhiều observer trong tiến trình, hay người dùng/hệ điều hành ở ngoài tiến trình?
2. **Cần kết quả hay chỉ báo một sự kiện?** Một lệnh có thể thất bại cần return/error; một event đã hoàn thành không nên được dùng làm yêu cầu khó đoán.
3. **Sự kiện cần tồn tại bao lâu?** Chỉ trong khi màn hình mở, hay phải khôi phục sau app bị hủy? Nếu phải khôi phục, cần **persist data**, không chỉ lưu closure/token.

Mục tiêu không phải chọn một pattern cho mọi nơi, mà thiết lập các **ranh giới trách nhiệm rõ ràng** để người đọc mã có thể biết ai gửi, ai nhận và trạng thái nào là sự thật.

## 7. Vòng đời đối tượng, ARC và tránh giữ bộ nhớ ngoài ý muốn

Delegate, observer, closure và subscriber đều liên quan đến câu hỏi **ai đang giữ ai sống trong bộ nhớ?** Swift sử dụng **ARC (Automatic Reference Counting)** để quản lý nhiều đối tượng tham chiếu. ARC giải phóng một instance khi không còn tham chiếu mạnh phù hợp; một vòng giữ mạnh có thể khiến instance không bao giờ được giải phóng.

### 7.1. Mô hình sở hữu thường gặp

~~~mermaid
flowchart TD
    A["Scene/Navigation coordinator"] -->|"strong"| B["ReportListViewController"]
    B -->|"strong: trình bày"| C["ReportEditorViewController"]
    C -->|"weak delegate"| B
    D["NotificationCenter"] -->|"giữ registration/closure"| E["Observer closure"]
    E -.->|"weak capture"| B
    B -->|"strong"| F["Observer token"]
~~~

Đây là sơ đồ ý tưởng; cách UIKit giữ presented controller và cách subscriber được giữ còn phụ thuộc API. Điều cần kiểm tra là **mỗi loại tham chiếu được giữ bao lâu và ai có trách nhiệm kết thúc mối quan hệ đó**.

| Cơ chế | Tài nguyên cần quản lý | Rủi ro nếu quên |
| --- | --- | --- |
| **Delegate property** | Đối tượng nào là delegate và nó có còn sống khi callback đến? | Delegate nil quá sớm hoặc vòng giữ mạnh khi hai phía giữ nhau. |
| **Closure property** | Closure capture các đối tượng nào và được ai giữ? | Giữ view controller/service sau khi người dùng đóng màn hình. |
| **NotificationCenter block observer** | Token, đăng ký, queue và thời điểm remove. | Nhận callback nhiều lần, giữ object ngoài ý muốn, gọi vào context không còn hợp lệ. |
| **Combine subscription** | AnyCancellable, sink capture, phạm vi subscription. | Subscription không được hủy hoặc giữ một view model mãi mãi. |
| **Task/AsyncSequence** | Task handle, chính sách hủy, actor và buffer. | Công việc tiếp tục sau khi UI biến mất, ghi đè state mới hoặc xử lý event lặp. |

### 7.2. Một ví dụ retain cycle qua closure

~~~swift
final class EditorCoordinator {
    var onFinished: (() -> Void)?

    func installUnsafeCallback() {
        // Không nên: self giữ closure và closure giữ mạnh self.
        onFinished = {
            self.finishEditing()
        }
    }

    func installSafeCallback() {
        onFinished = { [weak self] in
            self?.finishEditing()
        }
    }

    private func finishEditing() {
        print("Hoàn tất")
    }
}
~~~

Hai hàm trong ví dụ trình bày **hai cách cấu hình thay thế**, không phải đề nghị gọi cả hai. Khi dùng phiên bản **installUnsafeCallback**, một vòng giữ mạnh có thể xuất hiện: **coordinator → onFinished closure → coordinator**. Phiên bản weak giảm rủi ro đó.

**Không dùng weak một cách máy móc.** Nếu callback là công việc quan trọng cần hoàn thành dù màn hình bị đóng, việc capture weak view controller rồi bỏ qua công việc khi self nil là dấu hiệu **sai tầng sở hữu**. Hãy chuyển công việc nghiệp vụ về repository/worker được quản lý phù hợp, còn callback UI chỉ đảm nhiệm hiển thị kết quả.

### 7.3. Double registration và callback sau khi view biến mất

Nếu một màn hình gọi **addObserver** mỗi lần **viewWillAppear** nhưng không hủy đăng ký khi biến mất, sau ba lần mở lại có thể tồn tại ba observer đang xử lý cùng một event. Kết quả thường là badge tăng ba lần, dialog xuất hiện nhiều lần hoặc API bị gọi lặp.

Cần đặt cặp thao tác **đăng ký/hủy** đúng scope:

- Đăng ký trong **init** và hủy trong **deinit** nếu observer thuộc cả đời đối tượng.
- Nếu chỉ quan tâm khi màn hình đang hiển thị, đăng ký khi xuất hiện và **hủy đúng token** khi rời màn hình; tránh tạo đăng ký trùng.
- Với SwiftUI, dùng modifier hoặc state observation có vòng đời gắn với view/scene thay vì tự xây một singleton giữ nhiều subscription không được hủy.
- Với Combine và Task, quản lý tài nguyên hủy ở chính đối tượng sở hữu subscription/task.

Không để NotificationCenter observer tự ghi vào UI của scene đã bị giải phóng. Khi đối tượng có thể không còn, dùng **weak capture** hoặc quản lý hủy theo lifecycle và xác nhận context còn hợp lệ trước khi cập nhật UI.

## 8. Thread, MainActor và callback bất đồng bộ

**NotificationCenter không làm mọi callback trở thành main-thread callback.** Mạng, camera, cơ sở dữ liệu và tác vụ nền có thể hoàn thành trên nhiều executor/queue. Nếu callback đọc hoặc sửa UIKit/SwiftUI state không đúng ngữ cảnh đồng thời, ứng dụng có thể crash, cập nhật UI sai hoặc có race condition.

### 8.1. Tách tác vụ nặng khỏi cập nhật giao diện

Một luồng hợp lý:

~~~mermaid
flowchart LR
    U["Nút Lưu tại Scene A"] --> M["MainActor: state đang lưu"]
    M --> R["Repository: ghi database bất đồng bộ"]
    R --> O{"Kết quả"}
    O -->|Thành công| S["MainActor: state đã lưu"]
    O -->|Thất bại| E["MainActor: state lỗi"]
    S --> D["Delegate/route UI nếu scene còn sống"]
    S --> N["Đồng bộ quan sát dữ liệu đã commit"]
~~~

Ví dụ trong Swift hiện đại, một entry point ở tầng UI được cô lập vào **MainActor**:

~~~swift
@MainActor
final class ReportEditorController {
    private let saver: any ReportSaving
    private(set) var message = ""

    init(saver: any ReportSaving) {
        self.saver = saver
    }

    func persist(_ report: Report) async {
        message = "Đang lưu..."

        do {
            try await saver.saveLocally(report)
            message = "Đã lưu trên thiết bị"
        } catch {
            message = "Không lưu được; hãy thử lại"
        }
    }
}
~~~

Đoạn mã dùng lại **Report** và **ReportSaving** đã giới thiệu ở mục 5; đây là lớp điều khiển giản lược, chưa tự phát thông báo cho SwiftUI. Điểm cần học là **trạng thái UI được thay đổi sau khi thao tác async trả kết quả**, còn tầng lưu trữ thực tế chịu trách nhiệm xác nhận commit.

**await không khóa main thread trong suốt thời gian chờ** như một thao tác đồng bộ lâu; tuy nhiên, đoạn xử lý nặng chạy trực tiếp trên MainActor vẫn có thể làm UI giật. Các thao tác truy vấn/lưu nên được triển khai theo kiến trúc repository phù hợp. Trong dự án bật **Swift 6 strict concurrency**, cần tuân thủ actor isolation và Sendable của các API đang dùng, thay vì bỏ qua cảnh báo concurrency.

### 8.2. Gọi delegate trên actor phù hợp

Một giao thức delegate chuyên cập nhật UI có thể được khai báo thuộc **MainActor**:

~~~swift
import UIKit

@MainActor
protocol ReportViewDelegate: AnyObject {
    func reportDidUpdate(id: String)
}

@MainActor
final class ReportPresenter {
    weak var delegate: (any ReportViewDelegate)?

    func deliverUpdate(id: String) {
        delegate?.reportDidUpdate(id: id)
    }
}
~~~

Nếu một callback từ luồng xử lý khác cần cập nhật UI, chuyển đến MainActor qua API Swift Concurrency thích hợp, ví dụ gọi **await MainActor.run { ... }** ở trong một ngữ cảnh async được phép. Không gán rằng “mọi notification là main thread” hoặc “mọi delegate do framework gọi luôn ở main thread” mà không đối chiếu tài liệu API.

### 8.3. Callback đến muộn, out-of-order và cancellation

Giả sử người dùng bấm lưu R-101 rồi mở biên bản R-102. Kết quả của lần lưu R-101 trả về muộn. Nếu callback chỉ thực hiện **currentEditor.showSuccess()**, nó có thể hiển thị thông báo trên màn hình R-102 hoặc đóng nhầm editor hiện tại.

Cần mang theo **reportID**, đôi khi cả **version/requestID**, và kiểm tra:

1. Kết quả thuộc yêu cầu nào?
2. Scene/màn hình khởi tạo còn đang hiển thị nội dung đó không?
3. Nên cập nhật **nguồn dữ liệu chung** trước, rồi để UI hiện tại tự làm mới hay vẫn cần một delegate trả về đúng nơi mở?
4. Nếu UI Task đã bị hủy, công việc ghi cục bộ có cần tiếp tục theo chính sách nghiệp vụ không?

**Cancellation không tương đương rollback.** Nếu request đã được gửi hoặc database đã commit, hủy Task quan sát ở UI không có nghĩa thao tác đó chưa xảy ra. Hệ thống phải xác định trạng thái thực và xử lý kết quả/retry bằng cơ chế bền vững khi cần.

### 8.4. NotificationCenter không phải hàng đợi xử lý một lần

Nếu một observer nghe **reportDidPersist** rồi tự upload ngay, trong app có nhiều observer hoặc khi screen được tạo lại có thể xảy ra **upload lặp**. Một notification có thể phát nhiều lần, được xử lý ở nhiều nơi, không có xác nhận xử lý durable và có thể mất khi app bị kết thúc.

Cách phù hợp hơn:

- Repository ghi biên bản và hàng đợi local trong transaction đúng phạm vi.
- Bộ đồng bộ duy nhất hoặc nhiều worker có **phối hợp và idempotency** đọc hàng đợi.
- UI/subscriber nghe **snapshot trạng thái** để làm mới hiển thị, không tự chịu trách nhiệm gửi dữ liệu quan trọng mỗi khi thấy event.
- Server dùng request identifier hoặc cơ chế tương đương để chống ghi trùng khi retry.

## 9. Delegate và notification trong ứng dụng nhiều scene

Trên một iPad có khả năng mở hai cửa sổ, **Scene A** và **Scene B** thường cùng tiến trình app nhưng có **màn hình và điều hướng riêng**. Các notification từ NotificationCenter.default có thể được nhận bởi các observer ở cả hai scene. Điều đó hữu ích cho việc cập nhật dữ liệu, nhưng nguy hiểm khi sự kiện có ý nghĩa **điều hướng**.

### 9.1. Dữ liệu chung, hành động UI riêng

| Sự kiện | Scene A | Scene B | Cơ chế khuyến nghị |
| --- | --- | --- | --- |
| R-101 đã lưu cục bộ. | Editor A có thể đóng qua delegate/callback từ chính nơi mở. | Badge/list trong B có thể cập nhật dữ liệu. | Delegate cho điều hướng A; repository snapshot/notification cho dữ liệu chung. |
| R-101 đã đồng bộ. | Trạng thái chi tiết R-101 đổi. | Hàng đợi hiển thị ít đi. | Nguồn sự thật chung + observer theo dữ liệu. |
| Người dùng tại A muốn xóa biên bản. | Hiện hộp thoại xác nhận tại A. | Không tự hiện hộp thoại. | Coordinator/presentation tại scene A. |
| User notification được bấm để mở R-102. | Có thể được chọn để mở tùy routing. | Không bắt buộc thay đổi. | Notification delegate → router theo scene/session. |
| Scene A vào background. | UI A có thể ngừng quan sát không cần thiết. | Scene B vẫn có thể active. | UISceneDelegate/scenePhase đúng scene, không dừng dịch vụ chung. |

Một lỗi phổ biến:

~~~text
Mọi scene đăng ký thông báo "OpenReport"
    |
    +-- Scene A nhận -> tự present màn hình R-101
    |
    +-- Scene B nhận -> cũng present màn hình R-101

Kết quả: một hành động người dùng gây hai màn hình mở cùng lúc.
~~~

Không nên broadcast **mệnh lệnh UI** như “hiện alert” đến tất cả observer. Với điều hướng, hãy đi qua đối tượng biết đúng **scene, window hoặc view controller** khởi phát hành động. Nếu app xử lý deep link hoặc push khi chưa có scene sẵn sàng, giữ một **navigation intent** rõ ràng và định tuyến khi ngữ cảnh hợp lệ; không tùy tiện lấy phần tử đầu tiên của connectedScenes.

### 9.2. Sự kiện cấp ứng dụng và cấp scene

Trong UIKit, **UIApplicationDelegate** quản lý các callback/hợp đồng cấp ứng dụng, còn **UISceneDelegate** liên quan một scene. **UIApplication.didBecomeActiveNotification** và các notification vòng đời có ý nghĩa theo tài liệu của UIApplication; chúng không thay thế callback **sceneDidBecomeActive(_:)** để xử lý đúng mỗi cửa sổ.

Với SwiftUI, **scenePhase** là cơ chế thường được dùng để quan sát trạng thái của scene theo ngữ cảnh tương ứng. **onAppear** của một View không có nghĩa tiến trình ứng dụng vừa được khởi chạy; nó có thể chạy lại vì điều hướng hoặc thay đổi cấu trúc UI.

Khi xác định **có nên làm mới dữ liệu**, mỗi scene có thể quan sát repository và cập nhật giao diện phù hợp. Khi xác định **có cần thực hiện công việc bền vững**, ưu tiên tầng dữ liệu/scheduler được quản lý theo chính sách app và hệ điều hành, không ràng buộc nghiệp vụ với một scene cụ thể.

### 9.3. App extension và widget là ranh giới tiến trình

Một widget extension có thể đọc dữ liệu chia sẻ theo cơ chế được iOS hỗ trợ, ví dụ **App Groups** với cấu hình entitlement và storage phù hợp. Nhưng **không được giả định** post NotificationCenter.default ở ứng dụng chính sẽ tới NotificationCenter.default của widget, vì chúng không phải một tiến trình duy nhất và extension có lifecycle riêng.

Nếu widget cần cập nhật số biên bản chưa đồng bộ, app có thể ghi **snapshot dữ liệu dùng chung hợp lệ** rồi dùng API làm mới widget phù hợp. NotificationCenter trong nội bộ app có thể giúp màn hình chính làm mới, nhưng **không phải kênh giao tiếp liên tiến trình bền vững**.

## 10. Kiến trúc ví dụ: lưu ngoại tuyến, đồng bộ và nhiều nguồn sự kiện

Hãy xét đầy đủ một lần người dùng hoàn thành biên bản trên iPhone:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Editor / Scene
    participant Repo as ReportRepository
    participant DB as Local Database
    participant NC as NotificationCenter
    participant Coord as SyncCoordinator
    participant API as Server API
    U->>UI: Nhấn Lưu R-101
    UI->>Repo: saveLocally(report)
    Repo->>DB: Transaction bản ghi + hàng đợi
    alt Lưu thất bại
        DB-->>Repo: Error
        Repo-->>UI: Throw error
        UI-->>U: Hiện lỗi, giữ form
    else Lưu thành công
        DB-->>Repo: Commit OK
        Repo-->>UI: Save success
        Repo->>NC: reportDidPersist(R-101)
        NC-->>UI: Observer có liên quan làm mới
        UI-->>U: Đã lưu trên thiết bị / Chờ đồng bộ
        Coord->>DB: Đọc hàng đợi đã lưu
        Coord->>API: Gửi requestId + version
        alt Máy chủ xác nhận
            API-->>Coord: Confirmed
            Coord->>DB: Commit SYNCED
            DB-->>UI: Snapshot trạng thái mới
        else Lỗi mạng hoặc tạm hoãn
            API-->>Coord: Error / timeout
            Coord->>DB: Giữ pending/retry
        end
    end
~~~

Sơ đồ dùng các tên **khái niệm**, không khẳng định thực tế NotificationCenter tự cập nhật UI từ DB. Trong triển khai, các màn hình có thể quan sát database/repository qua Combine, SwiftUI Observation hoặc công cụ dữ liệu tương ứng; NotificationCenter chỉ là lựa chọn **tín hiệu** cho những nơi cần biết event.

### 10.1. Một event được định nghĩa tốt có những gì?

Ví dụ mô hình event nội bộ, mạnh kiểu hơn so với dictionary userInfo:

~~~swift
enum ReportEvent: Sendable {
    case persisted(reportID: String, version: Int)
    case synced(reportID: String, version: Int)
    case syncFailed(reportID: String, version: Int, retryable: Bool)
}
~~~

Model event giúp người đọc mã biết:

- **persisted**: bản ghi đã được lưu cục bộ; chưa có nghĩa máy chủ đã nhận.
- **synced**: máy chủ đã xác nhận, repository đã ghi lại trạng thái thành công theo chính sách.
- **syncFailed**: yêu cầu lỗi; có thể thử lại hoặc cần người dùng xử lý tùy loại lỗi.
- **version**: giúp phân biệt bản nháp hoặc phiên bản mới với response của phiên bản cũ.

Một event type có thể được truyền qua closure, AsyncStream hoặc một event bus được kiểm soát. Không có lý do bắt buộc mọi event phải được chuyển thành NotificationCenter string. Nếu cần truyền qua NotificationCenter, hãy chuyển đổi rõ schema giữa **ReportEvent** và **name/userInfo**, kiểm tra kiểu dữ liệu nhận được và version của payload.

### 10.2. Đồng bộ dữ liệu không nên phụ thuộc vào việc observer có mặt

Giả sử không có màn hình nào đang mở khi công việc đồng bộ được hệ điều hành cho phép chạy. Việc không có observer UI **không được làm mất kết quả**. SyncCoordinator phải cập nhật **database trước**, rồi khi Scene A hoặc B xuất hiện, chúng đọc được trạng thái hiện tại. Nếu thứ tự là “post SYNCED rồi hy vọng observer ghi DB”, một lần scene không tồn tại có thể làm dữ liệu trong database mãi sai.

**Ranh giới kiểm chứng:**

| Kết luận | Bằng chứng cần có |
| --- | --- |
| “Editor đã gọi delegate.” | Unit/UI test của callback đúng một lần sau lưu thành công. |
| “NotificationCenter đã phát event.” | Observer test nhận được name/payload đúng trong tiến trình. |
| “Biên bản đã lưu ngoại tuyến.” | Giao dịch DB/tệp đã thành công; khôi phục được sau app khởi chạy lại. |
| “Máy chủ đã xác nhận.” | Response theo hợp đồng API và bản ghi trạng thái tương ứng. |
| “Thông báo đến người dùng.” | Kiểm thử UserNotifications trên cấu hình quyền/thiết bị phù hợp; không suy từ post NotificationCenter. |

### 10.3. Xử lý các trường hợp khó

**Người dùng từ chối quyền camera:** UIKit/SwiftUI hiển thị trạng thái tại scene hiện tại; tùy API, lựa chọn thay thế có thể là chọn ảnh từ trình chọn ảnh được hệ thống hỗ trợ. Không post một notification “cameraDenied” rồi coi như đã xử lý UI. Phải thực hiện đường phục hồi nghiệp vụ và tuân thủ permission thực.

**Người dùng chỉnh sửa R-101 khi phiên bản cũ đang gửi:** lưu snapshot của version được gửi, dùng **requestId/idempotency key**; khi response về, chỉ ghi đúng trạng thái phiên bản tương ứng, không ghi đè dữ liệu mới. Các notification mang reportID/version giúp UI xác định phần nào cần tải lại nhưng **không thay thế kiểm tra concurrency ở database/server**.

**Ứng dụng chuyển nền giữa lúc gửi:** tác vụ có thể bị hệ điều hành hoãn hoặc kết thúc; dữ liệu pending phải còn trong storage. **Delegate của một view controller không được dùng như nơi duy nhất để hoàn tất logic đồng bộ**. Khi app trở lại, dữ liệu được khôi phục và có thể lên lịch lại theo API được phép.

**Remote push báo có nhiệm vụ mới:** UserNotifications/UIApplication nhận sự kiện theo quy trình nền tảng, router chuẩn bị scene phù hợp, repository gọi API để lấy dữ liệu đã được xác thực. Push payload không phải bản ghi nghiệp vụ đáng tin cần lưu trực tiếp mà không kiểm tra.

### 10.4. Flutter, React Native và các giải pháp đa nền tảng

Một app đa nền tảng vẫn sử dụng **các API và lifecycle iOS gốc** cho camera, thông báo, quyền, scene và hoạt động nền:

| Nền tảng | Phối hợp ở iOS | Điều cần kiểm tra |
| --- | --- | --- |
| **Flutter** | Plugin có thể dùng UIKit delegates, NotificationCenter hoặc callback native rồi truyền trạng thái qua **platform channels/event channels**. | Plugin và phần Dart có còn sẵn sàng khi callback native đến? Hệ điều hành có cho chạy nền không? Payload đã được lưu trước khi bridge chưa sẵn sàng? |
| **React Native** | Native module iOS có thể nhận delegate callbacks hoặc notifications và phát sự kiện tới JavaScript qua giao diện framework phù hợp. | Runtime JS/bridge đã khởi tạo hay chưa, listener đã đăng ký chưa, có thể xảy ra mất sự kiện khi app khởi động lạnh không? |
| **Kotlin Multiplatform** | Swift/iOS adapter chuyển các callback iOS tới logic dùng chung, repository hoặc coroutine/flow qua cơ chế interop. | Thread/actor isolation, vòng đời subscription, cancellation và kiểu dữ liệu truyền qua biên giới ngôn ngữ. |
| **Hybrid/WebView** | Native shell tiếp nhận API hệ thống và cầu nối tới web code theo quyền cho phép. | WebView đã sẵn sàng chưa, nguồn sự kiện có đáng tin, event có đi vào đúng cửa sổ/trang và không rò rỉ dữ liệu? |

Nếu native callback xảy ra **trước khi Flutter/JavaScript/WebView đã sẵn sàng**, không được giả định event sẽ tự được phát lại. Với dữ liệu quan trọng như biên bản chưa gửi hoặc kết quả đồng bộ, **ghi bền vững ở tầng phù hợp và cho UI truy vấn trạng thái hiện tại** khi khởi tạo lại. Không dùng kênh event của bridge làm nguồn sự thật duy nhất.

Sự khác biệt này cũng cho thấy vì sao việc so sánh **native và đa nền tảng** không chỉ dựa trên lượng mã UI dùng chung: những sự kiện hệ điều hành, permission và giới hạn nền vẫn cần một thiết kế đúng trên iOS.

## 11. Kiểm thử và quan sát các cơ chế phối hợp

Kiểm thử nên tách **đúng hợp đồng callback**, **đúng quản lý vòng đời**, **đúng dữ liệu nghiệp vụ** và **đúng hành vi trên thiết bị thật**. Một test cho NotificationCenter không thể chứng minh app đã đồng bộ; một test UI không tự chứng minh observer được hủy khi view biến mất.

### 11.1. Unit test delegate

Ví dụ một spy triển khai ReportEditorDelegate:

~~~swift
import UIKit
import XCTest

final class ReportEditorDelegateSpy: ReportEditorDelegate {
    var persistedIDs: [String] = []

    func reportEditor(
        _ editor: ReportEditorViewController,
        didPersist reportID: String
    ) {
        persistedIDs.append(reportID)
    }
}

final class ReportEditorDelegateTests: XCTestCase {
    func testDelegateReceivesPersistedReportID() {
        let editor = ReportEditorViewController()
        let spy = ReportEditorDelegateSpy()
        editor.delegate = spy

        editor.localSaveDidSucceed(reportID: "R-101")

        XCTAssertEqual(spy.persistedIDs, ["R-101"])
    }
}
~~~

Test này **chỉ xác minh hợp đồng gọi delegate** của ví dụ mục 2, không tự xác minh database đã ghi. Để kiểm tra đúng điều kiện gọi, thêm unit test ở use case: repository giả lập lỗi thì **không phát didPersist**; lưu thành công thì callback đúng một lần và mang đúng reportID.

### 11.2. Unit test NotificationCenter bằng trung tâm riêng

Khi viết mã có thể tiêm một **NotificationCenter** thay vì buộc phụ thuộc NotificationCenter.default, unit test sẽ cô lập với các observer khác của ứng dụng.

~~~swift
import Foundation
import XCTest

final class ReportNotificationTests: XCTestCase {
    func testReceivesReportID() {
        let center = NotificationCenter()
        let received = expectation(description: "Nhận sự kiện lưu")

        let token = center.addObserver(
            forName: .reportDidPersist,
            object: nil,
            queue: nil
        ) { notification in
            let id = notification.userInfo?["reportId"] as? String
            if id == "R-101" {
                received.fulfill()
            }
        }

        center.post(
            name: .reportDidPersist,
            object: nil,
            userInfo: ["reportId": "R-101"]
        )

        wait(for: [received], timeout: 1)
        center.removeObserver(token)
    }
}
~~~

Đoạn này giả định extension **Notification.Name.reportDidPersist** đã được định nghĩa trong test target hoặc module được import. Với **queue: nil**, block thường được gọi đồng bộ trên ngữ cảnh đăng sự kiện; timeout chỉ giúp test phát hiện khi không có callback như mong đợi. Test còn cần mở rộng để xác nhận hủy observer, không xử lý payload sai kiểu và không gọi trùng nếu kiến trúc yêu cầu chỉ một subscription.

### 11.3. Ma trận kiểm thử theo rủi ro

| Rủi ro | Thao tác kiểm thử | Bằng chứng đạt |
| --- | --- | --- |
| **Delegate được gọi sai thời điểm** | Giả lập DB thành công/lỗi và gọi thao tác Lưu. | Chỉ nhánh commit thành công có didPersist, ID chính xác. |
| **Delegate giữ vòng tham chiếu** | Tạo và đóng editor, theo dõi deinit/Memory Graph. | View controller được giải phóng khi không còn chủ sở hữu hợp lệ. |
| **Observer đăng ký trùng** | Mở/đóng cùng màn hình nhiều lần, post một event. | Chỉ số callback khớp số subscription dự định; không tăng vô hạn. |
| **Observer nhận payload sai** | Post thiếu reportId hoặc kiểu dữ liệu khác. | Không crash; bỏ qua/ghi log có kiểm soát. |
| **Callback đến luồng khác** | Post từ tầng xử lý bất đồng bộ. | UI được cập nhật trên MainActor/scheduler phù hợp. |
| **Response cũ ghi đè bản mới** | Gửi version 1, sửa version 2, cho response version 1 đến muộn. | Repository và UI giữ đúng trạng thái version 2. |
| **Scene A điều hướng nhầm Scene B** | Mở hai cửa sổ trên iPad, lưu ở A. | A đóng editor, B chỉ cập nhật dữ liệu; B không bị hiện modal. |
| **Sự kiện xảy ra khi chưa có observer** | Lưu khi UI chưa mở, mở màn hình sau đó. | UI đọc repository và hiển thị trạng thái mới nhất. |
| **App bị kết thúc** | Lưu offline rồi kết thúc/khởi chạy lại theo kịch bản thử. | Biên bản/hàng đợi đã commit còn; không phụ thuộc event cũ. |
| **Quyền thông báo bị từ chối** | Từ chối alert, thử luồng làm mới dữ liệu trong app. | App hoạt động bình thường; không phụ thuộc quyền push để cập nhật nội bộ. |
| **Push vào lúc app chưa sẵn sàng** | Mở app từ notification với trạng thái đăng nhập/scene khác nhau. | Router giải quyết đúng yêu cầu khi context hợp lệ; không mở nhầm scene hoặc lộ dữ liệu. |
| **Bridge đa nền tảng khởi động chậm** | Tạo callback native trước khi JS/Dart sẵn sàng, rồi mở màn hình. | State quan trọng còn ở kho bền vững và được tải lại, không phụ thuộc event thất lạc. |

**Không đánh đồng một lần test chạy được với bảo đảm hoạt động trong mọi lifecycle.** Đối với hành vi background, force quit, push và quyền camera, cần chạy trên **iPhone/iPad thật** theo phiên bản iOS mục tiêu; simulator và mock chỉ cung cấp một phần bằng chứng.

### 11.4. Chẩn đoán callback không đến

Khi delegate hoặc notification không hoạt động, kiểm tra theo từng lớp:

1. **Nguồn sự kiện có thật sự xảy ra?** Đặt breakpoint tại nơi post/call delegate, xem dữ liệu đầu vào và điều kiện thành công.
2. **Đúng người nhận không?** Delegate có nil không? Observer có đăng ký đúng name và bộ lọc object không?
3. **Đúng vòng đời không?** Observer bị remove quá sớm, hay màn hình đã bị giải phóng? Ngược lại, có callback đến nhiều lần vì đăng ký trùng?
4. **Đúng luồng không?** Callback có tới background executor rồi cố cập nhật UI sai actor không?
5. **Đúng phiên bản dữ liệu không?** Event có mang reportID/version tương ứng với màn hình hiện tại không?
6. **Đúng phạm vi tiến trình không?** Đang kỳ vọng NotificationCenter phát giữa app và widget, hay nhầm local notification với app-internal event?
7. **Đúng nguồn sự thật không?** Observer được gọi nhưng database chưa commit, hoặc UI đang dùng cache cũ?

Thay vì thêm nhiều lệnh **print** không có cấu trúc, hãy ghi **event name, reportID giả/tối thiểu, requestID, thời gian, nguồn phát, sceneID khi có liên quan và trạng thái kết quả**. Tránh log access token, ảnh riêng tư, vị trí và dữ liệu khách hàng; những trường có thể xác định thiết bị/người dùng cần được lọc hoặc ẩn trước khi chia sẻ.

## 12. Những sai lầm thường gặp

| Nhận định sai hoặc cách làm dễ lỗi | Vì sao sai? | Cách cải thiện |
| --- | --- | --- |
| “Delegate và NotificationCenter đều chỉ là callback, dùng cái nào cũng được.” | Delegate có đối tác/cấu trúc hợp đồng cụ thể; notification là broadcast theo đăng ký. | Chọn theo số bên nhận và nhu cầu có kết quả hay không. |
| “Khai báo protocol thì delegate tự tồn tại.” | Protocol chỉ mô tả hợp đồng; cần gán đúng instance và quản lý lifetime. | Kiểm tra delegate nil, nơi tạo và nơi giữ mạnh. |
| “Mọi delegate đều nên strong để callback luôn tới.” | Có thể tạo retain cycle với đối tượng nguồn. | Xem ownership và dùng weak khi quan hệ cho phép. |
| “Cứ dùng weak self cho mọi Task, kể cả lưu dữ liệu quan trọng.” | Khi UI biến mất, thao tác nghiệp vụ có thể bị bỏ qua hoặc không được quản lý đúng. | Đặt persistence/retry ở service có lifecycle phù hợp. |
| “post notification nghĩa là data đã an toàn.” | NotificationCenter không thực hiện transaction. | Chỉ phát event sau khi commit; observer đọc nguồn sự thật. |
| “Observer đăng ký sau vẫn nhận event cũ.” | NotificationCenter không phải state store/replay buffer. | Đọc trạng thái mới nhất lúc bắt đầu quan sát. |
| “NotificationCenter gửi thông báo đến màn hình khóa.” | Đây là cơ chế nội bộ; user notifications dùng UserNotifications. | Dùng đúng framework, quyền và quy trình phù hợp. |
| “NotificationCenter dùng để app và widget nói chuyện trực tiếp.” | App và extension có thể chạy ở các tiến trình khác nhau. | Dùng storage/IPC được hệ thống hỗ trợ. |
| “Đã vào queue main là mọi logic async đều an toàn.” | Thread, actor, race condition và dữ liệu cũ là các vấn đề khác nhau. | Tuân thủ MainActor cho UI, transaction/version cho dữ liệu. |
| “Một notification OpenReport sẽ mở đúng một màn hình.” | Trong app đa scene, tất cả observer có thể cùng nhận. | Điều hướng theo scene/coordinator có chủ đích. |
| “APNs/silent push luôn đánh thức app đúng giờ.” | iOS điều phối hoặc giới hạn việc chuyển thông báo và chạy nền. | Thiết kế lưu bền vững, truy vấn server và retry khi có cơ hội. |
| “UI test có chữ SYNCED tức là server đã nhận.” | Text có thể bị cập nhật sai hoặc được giả lập. | Kiểm tra bằng chứng API và trạng thái DB, phân biệt mock/integration. |

## 13. Bài tập vận dụng: ứng dụng FieldNotes

Giả sử FieldNotes có hai màn hình **ReportList** và **ReportEditor**, một **ReportRepository**, cùng một **SyncCoordinator**. Người dùng tạo biên bản **R-101** có hai ảnh; khi không có mạng, app phải lưu cục bộ và hiển thị “Chờ đồng bộ”. Trên iPad có thể mở hai cửa sổ cùng app. Khi kết nối khôi phục và hệ thống cho chạy, đồng bộ được thực hiện; máy chủ có thể trả về kết quả muộn hoặc báo lỗi. Đây là **dữ liệu tình huống giả định để luyện tập**, không phải kết quả thực nghiệm hoặc hành vi đã được triển khai.

### Nhiệm vụ A — Chọn cơ chế giao tiếp

Với các tương tác sau, chọn **delegate, closure, NotificationCenter, observable state, async/await hoặc UserNotifications**. Có thể kết hợp nhiều cơ chế nhưng phải giải thích vì sao:

| Tương tác | Cơ chế bạn chọn và lý do |
| --- | --- |
| Editor báo cho nơi mở rằng **lưu cục bộ đã thành công** và có thể đóng. | ? |
| Repository cần trả về **lỗi lưu database** cho use case. | ? |
| Cả hai scene đang mở muốn biết **R-101 trong database đã đổi**. | ? |
| Màn hình hàng đợi phải hiển thị **số bản ghi pending hiện tại** ngay khi mở. | ? |
| Người dùng nhận thông báo hiển thị về **biên bản mới được giao**. | ? |
| App muốn tiếp tục gửi bản ghi sau khi cửa sổ editor đã bị đóng. | ? |

### Nhiệm vụ B — Viết delegate và observer

Viết protocol **ReportEditorDelegate** có phương thức báo **didPersist(reportID:)**, một UIViewController phát callback khi lưu thành công và một nơi nhận callback. Giải thích vì sao thuộc tính delegate có thể dùng weak và làm gì nếu delegate đã được giải phóng khi kết quả async trả về.

Viết một NotificationCenter name cho sự kiện **ReportDidSync**, payload mang **reportID** và **version**, một observer chỉ làm mới UI khi sự kiện liên quan đến biên bản đang được xem. Bảo đảm observer được hủy theo đúng lifetime và không dùng notification làm bằng chứng duy nhất của việc server đã nhận.

### Nhiệm vụ C — Chẩn đoán ba lỗi

1. Sau khi mở màn hình danh sách ba lần, nhận một event mà badge tăng ba lần. Nêu ít nhất **hai nguyên nhân kỹ thuật** có thể và cách kiểm chứng.
2. Người dùng lưu ở **Scene A**, nhưng **Scene B** cũng bật hộp thoại “Đã lưu”. Tại sao broadcast lệnh UI có thể gây lỗi này? Thiết kế lại ranh giới event.
3. Người dùng sửa R-101 thành **version 2** trong khi callback gửi **version 1** về muộn. Nêu cách tránh đánh dấu version 2 là đã đồng bộ khi chỉ version 1 được server xác nhận.

### Nhiệm vụ D — Kiểm thử trên thiết bị

Thiết kế tối thiểu **sáu ca kiểm thử** bao gồm: delegate đúng một lần, observer không lặp, không retain cycle, camera bị từ chối, lưu ngoại tuyến qua khởi chạy lại, hai scene và đồng bộ sau khi mạng phục hồi. Phải chỉ ra ca nào là **unit test**, ca nào cần **integration/UI test** và ca nào phải xác minh trên **iPhone/iPad thật**.

### Gợi ý tự đối chiếu

- Một thiết kế hợp lý dùng **async repository** để cam kết biên bản, **delegate/closure** cho điều hướng của editor và **nguồn trạng thái chung** cho số pending trên mọi scene.
- **NotificationCenter** có thể phát sự kiện ngắn “R-101 đã đổi” nhưng không được dùng như hàng đợi đảm bảo hoặc nguồn dữ liệu duy nhất.
- Lỗi badge tăng ba lần thường gợi ý **observer đăng ký trùng** hoặc một **counter được tăng theo event không được kiểm soát** thay vì đọc trạng thái thực.
- UI của Scene B không nên nhận lệnh present modal của Scene A; dữ liệu chung có thể thay đổi nhưng điều hướng phải theo scene.
- Đồng bộ cần **version/requestID** và cơ chế idempotency phù hợp. Chỉ cập nhật đúng phiên bản đã được xác nhận; không coi việc một callback đến là chứng minh đã hoàn tất một phiên bản mới hơn.
- Không cam kết tác vụ nền hoặc remote notification luôn được iOS giao đúng thời gian. Cần có dữ liệu pending bền vững để phục hồi.

## 14. Checklist áp dụng trước khi bàn giao

- [ ] Mỗi protocol delegate có hợp đồng rõ: ai gọi, khi nào gọi và có cần kết quả không.
- [ ] Đã xem ownership của delegate, closure, token, subscription và Task; không tạo vòng giữ mạnh ngoài ý muốn.
- [ ] Nơi gọi delegate chỉ phát **didPersist/didSync** sau khi tầng tương ứng xác nhận thành công.
- [ ] NotificationCenter dùng **name có namespace**, payload vừa đủ và bộ lọc khi cần.
- [ ] Observer được đăng ký/hủy đúng vòng đời; không có callback lặp ngoài ý muốn.
- [ ] UI cập nhật theo **MainActor/scheduler phù hợp**, tác vụ nặng không chặn luồng giao diện.
- [ ] Có xử lý callback đến muộn, cancellation, ID/version và thứ tự kết quả bất đồng bộ.
- [ ] Phân biệt **NotificationCenter** với **UNUserNotificationCenter, APNs và local/remote notifications**.
- [ ] Không đặt dữ liệu bí mật trong log, event payload hoặc thông báo hiển thị không cần thiết.
- [ ] Trong app đa scene, sự kiện chung chỉ cập nhật **dữ liệu**, điều hướng/alert được định tuyến đúng scene.
- [ ] Không giả định NotificationCenter giao sự kiện qua app extension hoặc giữ sự kiện sau khi tiến trình bị kết thúc.
- [ ] Dữ liệu quan trọng có **repository/database/tệp bền vững** và trạng thái có thể đọc lại khi màn hình khởi tạo muộn.
- [ ] Đồng bộ nền tuân thủ khả năng iOS, có queue/retry và chính sách chống gửi trùng.
- [ ] Đã unit test callback và notification, integration test lưu/đồng bộ, thử quyền và lifecycle trên thiết bị thật.

## 15. Tài liệu tham khảo chính thức

Các tài liệu nên đối chiếu với **phiên bản Swift, Xcode và iOS SDK** của dự án:

- [Apple – Delegation](https://developer.apple.com/library/archive/documentation/General/Conceptual/DevPedia-CocoaCore/Delegation.html) — mô hình ủy nhiệm trong Cocoa, ý nghĩa của delegate và protocol.
- [The Swift Programming Language – Protocols](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/protocols/) và [Automatic Reference Counting](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/automaticreferencecounting/) — protocol, weak/unowned và vòng tham chiếu.
- [Apple – NotificationCenter](https://developer.apple.com/documentation/foundation/notificationcenter) và [Notification](https://developer.apple.com/documentation/foundation/notification) — phát/nhận sự kiện nội bộ, observer và payload.
- [Apple – UserNotifications](https://developer.apple.com/documentation/usernotifications) và [UNUserNotificationCenterDelegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate) — thông báo tới người dùng, quyền và callback hệ thống.
- [Apple – Combine](https://developer.apple.com/documentation/combine) và [Observation](https://developer.apple.com/documentation/observation) — theo dõi luồng dữ liệu và state.
- [Apple – Swift Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/) — async/await, actor isolation và quản lý bất đồng bộ.
- [Apple – UIApplicationDelegate](https://developer.apple.com/documentation/uikit/uiapplicationdelegate), [UISceneDelegate](https://developer.apple.com/documentation/uikit/uiscenedelegate) và [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — phạm vi vòng đời và giới hạn hoạt động nền.
- [Apple – XCTest](https://developer.apple.com/documentation/xctest) — kiểm tra callback, luồng sự kiện và kết quả theo điều kiện xác định.

**Kết luận:** Delegate mô tả trách nhiệm giữa những đối tượng có quan hệ cụ thể; NotificationCenter phát sự kiện cho các observer trong tiến trình; UserNotifications là cơ chế riêng để tương tác với thông báo hệ thống; còn closure, Combine, Observation và Swift Concurrency giúp xây các luồng dữ liệu hoặc kết quả theo nhu cầu. Trong ứng dụng iOS thực tế, kết hợp các cơ chế này với **ownership đúng, ngữ cảnh scene đúng, MainActor phù hợp và dữ liệu được lưu bền vững** mới tạo ra một kiến trúc có thể kiểm thử, phục hồi và phát hành an toàn.
