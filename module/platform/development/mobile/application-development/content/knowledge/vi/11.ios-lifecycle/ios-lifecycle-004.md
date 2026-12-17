# Khôi phục phiên sử dụng mà không giả định tiến trình luôn tồn tại

Một người dùng đang nhập biên bản trên iPhone, chuyển sang ứng dụng bản đồ để xác định vị trí rồi quay lại. Trong tình huống thuận lợi, màn hình biên bản vẫn còn như cũ. Nhưng nếu thiết bị thiếu bộ nhớ, hệ điều hành iOS có thể kết thúc tiến trình ứng dụng trong lúc nó ở nền. Khi người dùng trở lại, một tiến trình mới phải dựng lại giao diện và dữ liệu. Nếu chương trình chỉ giữ biểu mẫu, điều hướng và hàng đợi đồng bộ trong các đối tượng Swift đang ở RAM, thông tin đó có thể biến mất mà **không hề có callback “sắp bị kết thúc” đáng tin cậy**.

Đây là bài toán **khôi phục phiên sử dụng (session restoration)**: lưu đúng phần trạng thái cần lưu, tại đúng thời điểm và đúng tầng kiến trúc, sau đó xây lại trải nghiệm khi ứng dụng hoặc scene được kích hoạt. Một phiên sử dụng tốt không nhất thiết phải khôi phục từng pixel hoặc từng animation; nó cần giúp người dùng tiếp tục công việc một cách chính xác, an toàn và có thể giải thích.

Bài thuộc chương **Vòng đời iOS** trong module **MOBILE_APPLICATION_DEVELOPMENT**. Nội dung gắn với phát triển ứng dụng di động Android/iOS bằng SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời chỉ rõ những ý tưởng có thể áp dụng khi chọn Flutter/React Native nhưng vẫn phải tuân theo vòng đời riêng của iOS. Các ví dụ Swift minh họa nguyên tắc; mã tích hợp thực tế phụ thuộc deployment target, kiến trúc lưu trữ và phiên bản Xcode/SDK được dự án sử dụng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **app process**, **scene/window**, trạng thái active, inactive, background, suspended và terminated của iOS.
2. Giải thích vì sao không thể lưu dữ liệu quan trọng chỉ trong callback đi nền hoặc lúc tiến trình kết thúc.
3. Phân loại **UI state**, **ý định điều hướng**, **nháp đang chỉnh sửa**, **dữ liệu nghiệp vụ đã lưu** và **công việc đồng bộ chờ xử lý**.
4. Sử dụng **@State**, **@StateObject**, **@SceneStorage**, **@AppStorage**, kho bền vững và **NSUserActivity** đúng phạm vi.
5. Thiết kế **scene restoration** trong SwiftUI và UIKit, ưu tiên khôi phục màn hình từ ID thay vì chụp nguyên trạng bộ nhớ.
6. Xây dựng luồng **autosave, khôi phục nháp, outbox và retry idempotent** mà không phụ thuộc vào app luôn hoạt động.
7. Phân biệt thời gian chạy ngắn khi vào nền với **BGTaskScheduler** và **background URLSession**.
8. Tạo ma trận kiểm thử cho process termination, nhiều cửa sổ, thay đổi tài khoản, thiếu mạng, thiết bị khóa và nâng phiên bản dữ liệu.

## 2. Nền tảng tư duy: scene không phải process

Một ứng dụng iOS có thể có một hoặc nhiều **scene** — các phiên giao diện do hệ thống quản lý. Trên iPadOS hoặc môi trường hỗ trợ nhiều cửa sổ, cùng một ứng dụng có thể có nhiều scene cùng tồn tại, mỗi scene đang chỉnh một tài liệu khác nhau. Ngược lại, ứng dụng có thể không có cửa sổ đang hiển thị nhưng tiến trình vẫn còn chạy trong một khoảng thời gian.

| Khái niệm | Ý nghĩa | Không được giả định |
|---|---|---|
| **App process** | Tiến trình chứa mã và đối tượng đang chạy | Luôn sống khi người dùng trở lại |
| **Scene** | Một phiên giao diện/lifecycle của cửa sổ hoặc bối cảnh UI | Mọi scene dùng chung màn hình hoặc cùng một tài liệu |
| **Foreground active** | Scene đang tương tác với người dùng | Chắc chắn có mạng hoặc quyền truy cập dữ liệu |
| **Foreground inactive** | Scene hiển thị/đang chuyển trạng thái nhưng không nhận tương tác theo cách active | Là lúc thuận tiện cho tác vụ lưu dài |
| **Background** | Scene/app đã rời giao diện tiền cảnh | Được chạy vô hạn để lưu/đồng bộ |
| **Suspended** | Tiến trình có thể còn trong bộ nhớ nhưng không thực thi mã bình thường | Có callback mỗi khi bị hệ thống thu hồi |
| **Terminated** | Tiến trình không còn tồn tại | Các đối tượng @State, ViewModel hay singleton còn nguyên trong RAM |

**Scene lifecycle** và **process lifecycle** có quan hệ nhưng không phải một chuỗi sự kiện đơn nhất. Ở ứng dụng hỗ trợ nhiều cửa sổ, một scene có thể đi nền trong khi scene khác còn foreground. Nếu app định nghĩa “phiếu đang mở” bằng một biến toàn cục duy nhất, việc khôi phục nhiều scene sẽ dễ đưa người dùng về sai phiếu.

### 2.1. Dòng thời gian thường gặp

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Scene
    participant P as App process
    participant DB as Kho bền vững
    U->>S: Mở biên bản A
    S->>P: Nạp UI và dữ liệu theo draftID
    P->>DB: Đọc bản nháp đã lưu
    DB-->>P: Bản nháp A
    U->>S: Nhập nội dung mới
    S->>P: Cập nhật state và yêu cầu autosave
    P->>DB: Ghi checkpoint hợp lệ
    U->>S: Chuyển sang app khác
    S->>P: Scene chuyển background
    Note over P: iOS có thể suspend hoặc kết thúc process
    U->>S: Quay lại app
    Note over P: Có thể là process mới
    S->>P: Phục hồi route/ID A
    P->>DB: Nạp A từ kho bền vững
    DB-->>P: Nội dung đã checkpoint
    P-->>S: Dựng lại UI
~~~

Điểm quan trọng trong sơ đồ không phải thời gian chính xác của từng callback, mà là **nội dung cần bảo toàn đã được ghi trước khi app mất khả năng thực thi**. Khi app quay lại, việc tạo lại màn hình phải dùng nguồn dữ liệu đáng tin cậy, không phụ thuộc một object Swift cũ.

### 2.2. Không có callback kết thúc tiến trình đáng tin cậy

Các callback như **sceneDidEnterBackground**, **applicationDidEnterBackground** hoặc thay đổi **scenePhase** có thể giúp app thực hiện checkpoint ngắn trong những chuyển trạng thái phù hợp. Tuy nhiên:

- iOS có thể kết thúc tiến trình trong khi đang suspended mà không gọi lại mã ứng dụng.
- Ứng dụng có thể bị crash, thiết bị tắt nguồn hoặc hết pin.
- Người dùng chủ động đóng ứng dụng và hệ thống thu hồi process do bộ nhớ là các tình huống khác nhau.
- **applicationWillTerminate** không phải cơ chế bảo đảm cứu dữ liệu cho ứng dụng iOS hiện đại.
- Việc được gọi callback đi nền cũng không bảo đảm một tác vụ bất đồng bộ dài sẽ hoàn tất trước khi hệ điều hành dừng thực thi.

Do đó, **không đặt thao tác save duy nhất trong applicationWillTerminate hoặc sceneDidEnterBackground**. Hãy lưu có chủ đích ngay sau hành động quan trọng, và autosave theo yêu cầu trải nghiệm khi người dùng còn ở foreground.

## 3. Phân loại trạng thái trước khi chọn API khôi phục

Không phải mọi dữ liệu xuất hiện trên màn hình đều có cùng giá trị, kích thước hoặc yêu cầu tồn tại.

| Loại trạng thái | Ví dụ | Cơ chế phù hợp thường gặp | Cam kết mong muốn |
|---|---|---|---|
| **Tạm thời của view** | Mở menu, hiệu ứng animation, điểm focus không quan trọng | @State, state của UIKit View | Có thể khởi tạo lại |
| **Của một scene** | Tab đang chọn, draftID, route đang mở, vị trí cuộn nhỏ | @SceneStorage, NSUserActivity hoặc cơ chế scene restoration | Best-effort khôi phục trải nghiệm của cửa sổ |
| **Tùy chọn toàn app** | Ngôn ngữ người dùng chọn, chế độ hiển thị, một cài đặt nhỏ | @AppStorage/UserDefaults khi thích hợp | Tồn tại qua khởi động lại theo vòng đời dữ liệu |
| **Nháp chưa cam kết** | Tiêu đề và ghi chú đang nhập | State + autosave/checkpoint vào persistent store nếu cần khôi phục chắc | Phụ thuộc mức cam kết sản phẩm |
| **Dữ liệu nghiệp vụ đã lưu** | Biên bản, ảnh gốc, phiếu đã báo “Lưu thành công” | Database/file trong Application Support/Documents theo nhu cầu | Phải sống qua process termination và mở lại |
| **Outbox đồng bộ** | Bản ghi cần gửi khi có mạng, idempotency key, retry state | Database có transaction, background transfer metadata | Không mất công việc chờ gửi |
| **Credential/bí mật** | Access/refresh token, khóa mã hóa | Keychain với access policy phù hợp | Bảo mật, có thể bị giới hạn khi thiết bị khóa |
| **Dữ liệu mạng tạm** | Danh sách fetch có thể tải lại | Cache/URLCache/repository có thời hạn | Có thể tái tạo từ nguồn dữ liệu |

**Quy tắc chọn nơi lưu:** nếu người dùng đã nhận thông báo “Đã lưu trên thiết bị”, nội dung đó phải nằm trong một kho bền vững, với thao tác ghi đã thành công. Không được dùng việc một biến @State vẫn còn trong RAM để đưa ra lời hứa như vậy.

### 3.1. Lưu định danh để tái dựng thay vì lưu nguyên màn hình

Một trạng thái khôi phục gọn có thể chỉ là:

~~~text
schemaVersion   = 2
sceneIdentifier = "scene-A"
route           = "draftEditor"
draftID         = "E71D-..."
selectedTab     = "photos"
scrollAnchorID  = "photo-7"
~~~

Còn dữ liệu thật:

~~~text
draftID        -> Biên bản đã lưu trong database
ảnh và tệp     -> URL/định danh tệp được quản lý bền vững
syncStatus     -> Trạng thái outbox/đồng bộ trong database
credential     -> Keychain
~~~

Khi quay lại, app đọc **route + ID** rồi kiểm tra người dùng còn quyền và dữ liệu còn tồn tại hay không. Nếu không, nó đưa về một màn hình an toàn như danh sách phiếu, thay vì crash vì liên kết cũ.

## 4. SwiftUI scenePhase: nhận biết thay đổi, không bảo đảm thời gian chạy

SwiftUI cung cấp **@Environment(\.scenePhase)** với các trạng thái thường gặp:

- **.active:** giao diện đang hoạt động và có thể nhận tương tác.
- **.inactive:** giao diện tạm không hoạt động, chẳng hạn trong chuyển đổi trạng thái hay gián đoạn hệ thống.
- **.background:** scene không còn ở tiền cảnh; thời gian thực thi có thể bị giới hạn và hệ thống có thể suspend tiến trình.

Ví dụ cho iOS sử dụng cú pháp **onChange** có hai tham số (iOS 17+):

~~~swift
import SwiftUI

struct FieldNotesRootView: View {
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        NavigationStack {
            Text("Danh sách biên bản")
        }
        .onChange(of: scenePhase) { oldPhase, newPhase in
            if newPhase == .background {
                // Ghi nhận nhu cầu checkpoint nhỏ nếu cần.
                // Dữ liệu quan trọng phải được lưu từ trước.
            }

            if oldPhase == .background && newPhase == .active {
                // Đọc lại dữ liệu đã thay đổi, quyền và tình trạng mạng.
            }
        }
    }
}
~~~

Nếu deployment target thấp hơn, cần chọn cú pháp **onChange** tương thích phiên bản SwiftUI của dự án. Code trên chỉ minh họa nơi quan sát thay đổi, không thực hiện lưu dữ liệu trong comment.

### 4.1. Những gì nên làm khi active trở lại

Việc scene trở lại active là dịp phù hợp để:

1. Đọc lại trạng thái quyền có thể đã đổi trong Settings.
2. Xác định người dùng còn phiên xác thực hợp lệ không.
3. Refresh những dữ liệu có thể đã thay đổi từ nguồn khác, với chính sách cache phù hợp.
4. Hiển thị lại dữ liệu bền vững của phiếu đang mở.
5. Xem outbox có công việc chờ đồng bộ, đề nghị hệ thống xử lý theo cơ chế đúng.
6. Xử lý deep link hoặc route mới được gửi tới scene.

**Không nên gọi API tạo mới phiếu hoặc upload lại vô điều kiện chỉ vì .active được phát lại.** Cần tách hành vi “đọc lại state” với “thực hiện lệnh có side effect”.

### 4.2. Những gì không nên chờ đến background

Không đợi .background để:

- Ghi toàn bộ ảnh có dung lượng lớn vào file lần đầu.
- Thực hiện transaction nghiệp vụ đầu tiên cho một phiếu đã báo lưu.
- Gửi một yêu cầu mạng bắt buộc hoàn tất trước khi được xem là thành công.
- Hoàn thành các bước không có cơ chế khôi phục khi bị gián đoạn.

Sự kiện background có thể được dùng như một **lượt checkpoint bổ sung**, nhưng không phải nền tảng duy nhất để bảo toàn công việc.

## 5. SwiftUI: @State, @StateObject, @SceneStorage và @AppStorage

Các property wrapper khác nhau về người sở hữu dữ liệu và phạm vi phục hồi.

### 5.1. Phân biệt phạm vi sống

| Công cụ | Vai trò | Khi view/scene bị dựng lại | Khi tiến trình chết |
|---|---|---|---|
| **@State** | Giá trị cục bộ của View trong composition/lifecycle hiện tại | Có thể mất khi view identity thay đổi | Không giữ được |
| **@StateObject** | Sở hữu ObservableObject theo vòng đời view SwiftUI phù hợp | Có thể được SwiftUI giữ qua một số lần vẽ lại view | Không giữ object RAM |
| **@ObservedObject** | Quan sát object do bên khác sở hữu | Phụ thuộc object owner | Không tự bền vững |
| **@SceneStorage** | State nhỏ gắn với scene, được hệ thống hỗ trợ lưu/khôi phục | Có cơ chế phục hồi theo scene trong những điều kiện phù hợp | **Best-effort**, không phải database |
| **@AppStorage** | Giá trị nhỏ lưu bằng UserDefaults, dùng chung trong phạm vi tương ứng | Tồn tại độc lập với View | Có thể đọc lại từ persistent preferences |
| **File/DB** | Dữ liệu nghiệp vụ cần bền vững | Tồn tại theo transaction/storage | Đọc lại sau khi app restart |
| **Keychain** | Bí mật hoặc credential | Không phụ thuộc View | Chịu điều kiện Keychain và trạng thái thiết bị |

Cách diễn giải sai là “@SceneStorage thay thế mọi persistence của màn hình”. Thực tế, nó phù hợp với **giá trị nhỏ đủ để dựng lại trạng thái giao diện**, không phải ảnh, database hay dữ liệu nhạy cảm.

### 5.2. Ví dụ lưu route của riêng một scene

~~~swift
import SwiftUI

struct DraftRouteView: View {
    @SceneStorage("fieldnotes.draftID")
    private var draftIDString: String?

    @SceneStorage("fieldnotes.selectedTab")
    private var selectedTab = "details"

    var body: some View {
        VStack(spacing: 12) {
            if let draftID = draftIDString {
                Text("Đang mở phiếu có ID: \(draftID)")
            } else {
                Text("Chưa mở phiếu")
            }

            Button("Chọn phiếu mẫu") {
                draftIDString = "DRAFT-42"
                selectedTab = "details"
            }

            Button("Xem ảnh") {
                selectedTab = "photos"
            }

            Text("Tab: \(selectedTab)")
        }
    }
}
~~~

Ví dụ dùng string ID giả định và **if let** để xử lý trường hợp route chưa tồn tại mà không force unwrap. Trong sản phẩm thực, nên hiển thị tên phiếu dễ hiểu thay vì mã kỹ thuật và kiểm tra quyền trước khi tải dữ liệu theo ID.

Khi scene được phục hồi theo điều kiện hệ thống, ứng dụng có thể lấy **draftIDString** để truy vấn dữ liệu thật từ repository. Nếu trạng thái scene không được phục hồi, app phải có màn hình mặc định hợp lý. **SceneStorage không thay thế việc bảo tồn nội dung phiếu.**

### 5.3. AppStorage phù hợp cài đặt nhỏ

~~~swift
import SwiftUI

struct PreferencesView: View {
    @AppStorage("fieldnotes.showCompleted")
    private var showCompleted = false

    var body: some View {
        Toggle("Hiện phiếu đã hoàn tất", isOn: $showCompleted)
    }
}
~~~

Giá trị này là tùy chọn giao diện, có thể dùng UserDefaults. Không dùng @AppStorage để cất mật khẩu, refresh token, nội dung y tế hoặc toàn bộ biên bản nhạy cảm. UserDefaults cũng không có transaction đa key để bảo đảm hai giá trị được thay đổi đồng thời.

### 5.4. @SceneStorage và nhiều cửa sổ

Nếu ứng dụng có hai cửa sổ trên iPad:

- Scene A đang chỉnh phiếu **A**.
- Scene B đang xem phiếu **B**.

Nếu dùng một biến global currentDraftID trong singleton chung toàn process, thao tác ở B có thể ghi đè A. Mỗi scene nên có **route identity** riêng, ví dụ thông qua SceneStorage, scene coordinator hoặc kiến trúc window routing tương ứng; repository có thể chia sẻ dữ liệu nhưng phải quản lý conflict giữa hai bản chỉnh sửa.

## 6. UIKit: UISceneDelegate và NSUserActivity để khôi phục

Trong ứng dụng UIKit sử dụng scene lifecycle, **UISceneDelegate** có thể tham gia khôi phục trạng thái phiên giao diện. **NSUserActivity** giúp mô tả một hoạt động người dùng, thường bằng loại activity và dữ liệu nhỏ đủ để điều hướng lại.

### 6.1. Ý tưởng restoration activity

Ví dụ một scene đang chỉnh sửa phiếu có ID DRAFT-42. Thay vì lưu cả đối tượng phiếu vào trạng thái phục hồi:

~~~text
activityType = "com.example.fieldnotes.editDraft"
userInfo     = { "draftID": "DRAFT-42" }
~~~

Khi scene được kết nối lại, chương trình xem activity/connection options theo hợp đồng UIKit rồi mở editor bằng ID, đọc dữ liệu từ repository.

### 6.2. Ví dụ SceneDelegate

~~~swift
import UIKit

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    var currentDraftID: String?

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        guard scene is UIWindowScene else { return }

        let activity = connectionOptions.userActivities.first
            ?? session.stateRestorationActivity

        if activity?.activityType == "com.example.fieldnotes.editDraft" {
            currentDraftID = activity?.userInfo?["draftID"] as? String
        }

        // Tạo window/root coordinator theo cấu hình dự án.
        // Chỉ mở draft sau khi xác thực ID và quyền truy cập.
    }

    func stateRestorationActivity(
        for scene: UIScene
    ) -> NSUserActivity? {
        guard let currentDraftID else { return nil }

        let activity = NSUserActivity(
            activityType: "com.example.fieldnotes.editDraft"
        )
        activity.title = "Đang chỉnh sửa phiếu"
        activity.addUserInfoEntries(
            from: ["draftID": currentDraftID]
        )
        return activity
    }
}
~~~

Ví dụ trên là **khung minh họa callback**, chưa tạo toàn bộ UIWindow hay view controller. Ở ứng dụng thật, hoạt động kết nối scene cần thiết lập giao diện và xử lý các nguồn điều hướng khác như URL contexts hoặc notification. Nếu scene đã kết nối sẵn, các lời gọi tiếp nhận user activity có thể đi qua callback khác; đừng chỉ đọc ở willConnectTo rồi bỏ qua những lần đến sau.

**session.stateRestorationActivity** và userActivities đại diện trạng thái/hành động khôi phục theo cơ chế UIKit, nhưng chúng **không phải lời hứa tiến trình sẽ luôn khôi phục đúng một hoạt động**. Phải có đường mặc định cho trường hợp activity không tồn tại, cũ, sai ID hoặc người dùng đã đăng xuất.

### 6.3. Ràng buộc với NSUserActivity

- Activity type nên có tên ổn định, có định nghĩa nội bộ và được cấu hình phù hợp khi API/yêu cầu hệ thống cần.
- Chỉ lưu **ID/route nhỏ và không nhạy cảm**, không đưa token hoặc nội dung biên bản vào userInfo.
- Chống việc gửi deep link/activity chứa ID của tài khoản khác.
- Khi schema hoặc route thay đổi, phải hỗ trợ các version cũ hoặc fallback có lý do.
- Nếu thiết kế có nhiều scene, không để scene A khôi phục route của scene B.
- Một số luồng **Handoff**, **Spotlight** hoặc hoạt động hệ thống cũng dùng NSUserActivity; đừng coi mọi incoming activity đều là khôi phục phiên nội bộ. Cần kiểm tra type và nguồn/ngữ cảnh.

### 6.4. SwiftUI thuần và UIKit không hoàn toàn giống nhau

Ứng dụng xây bằng SwiftUI App lifecycle có thể ưu tiên **@SceneStorage**, navigation state và scenePhase. Ứng dụng UIKit có thể dùng UISceneDelegate/stateRestorationActivity, hoặc phối hợp hai công nghệ. Không nên copy cấu hình SceneDelegate vào dự án SwiftUI mà không hiểu cách scene được tạo, vì project template và deployment target quyết định đường lifecycle thực tế.

## 7. Khôi phục điều hướng và màn hình đúng nghiệp vụ

Một trạng thái phục hồi không chỉ có “đang ở tab thứ mấy”. Nó phải chỉ ra **màn hình nào**, **đối tượng nào** và **điều kiện nào** cần được kiểm tra khi mở.

### 7.1. Thiết kế route bằng ID

Một hợp đồng gợi ý:

~~~text
RestorableRoute {
    version: 1
    destination: "draftEditor"
    draftID: "DRAFT-42"
    selectedSection: "photos"
}
~~~

Quy trình:

1. Giải mã route và kiểm tra schema.
2. Kiểm tra người dùng hiện tại đã đăng nhập/chưa và quyền truy cập draft.
3. Tra cứu **draftID** trong database cục bộ.
4. Nếu tồn tại, hiển thị editor và chọn section còn hợp lệ.
5. Nếu không tồn tại, đã bị xóa, thuộc tài khoản khác hoặc không đủ quyền, hiển thị danh sách hoặc thông báo có hành động rõ.
6. Nếu thiếu route, hiển thị màn hình mặc định thay vì cố dereference giá trị nil.

### 7.2. Tránh khôi phục một màn hình nguy hiểm

Không nên tự động khôi phục các bước có side effect như:

- Xác nhận thanh toán hoặc gửi đơn hàng lần nữa.
- Nhấn “Gửi biên bản lên server” mà không có yêu cầu mới.
- Mở camera hoặc xin quyền hệ điều hành vô điều kiện.
- Tải ảnh lên lần nữa chỉ vì editor được dựng lại.
- Hủy bản ghi sau khi app khởi động lại.

Cần khôi phục **trạng thái có thể quan sát**, rồi người dùng hoặc outbox worker thực hiện hành động theo hợp đồng. Một route “resultScreen” có thể dựng lại từ kết quả đã lưu; nó không được tự tạo lại giao dịch để sinh kết quả.

### 7.3. Deep link là yêu cầu điều hướng mới, không hẳn restoration

Một URL tới phiếu B có thể đến khi scene A đang có route phiếu A trong state cũ. Thiết kế cần quy tắc ưu tiên:

- **Incoming URL được người dùng mở lúc này** có thể là ý định mới cần xử lý.
- Restoration route là gợi ý để tiếp tục trạng thái trước đó.
- Nếu người dùng đang có thay đổi chưa lưu ở phiếu A, cần chính sách lưu tạm hoặc cảnh báo trước khi rời.
- Với nhiều scene, quyết định mở route trong scene hiện có hay tạo scene khác theo khả năng nền tảng và nhu cầu sản phẩm.

Không nên tự động ưu tiên route cũ tới mức bỏ qua deep link mới, hoặc tự động ghi đè nháp khi chuyển hướng.

## 8. Dữ liệu bền vững: nguồn sự thật khi process đã biến mất

**Application Support**, **Documents**, **database Core Data/SwiftData/SQLite**, tệp hoặc kho dữ liệu phù hợp là các thành phần để lưu công việc có thể tồn tại sau khi tiến trình bị thu hồi. **Caches** hoặc thư mục tạm không nên được dùng làm nguồn duy nhất cho dữ liệu người dùng không được phép mất vì hệ thống có thể dọn nội dung cache.

### 8.1. Cơ chế lưu phù hợp theo loại dữ liệu

| Dữ liệu | Nơi lưu gợi ý | Điều cần thiết kế |
|---|---|---|
| Phiếu, trường text, trạng thái nghiệp vụ | SwiftData/Core Data/SQLite hoặc mô hình persistence phù hợp | Transaction, migration, ID, quyền truy cập, xung đột |
| Ảnh và tệp đính kèm | File bền vững, metadata trong DB | Copy/move, rollback, dọn file mồ côi, dung lượng |
| ID của route đang mở | Scene state / restoration activity | Fallback nếu ID cũ/không còn quyền |
| Outbox chờ đồng bộ | DB có trạng thái giao dịch | Retry, idempotency, conflict, quan sát kết quả |
| Credential | Keychain | Accessibility class, đăng xuất, thiết bị khóa |
| Preferences nhỏ | UserDefaults | Không lưu bí mật, không giả định transaction đa key |
| Response có thể tải lại | Cache có thời hạn | Có đường re-fetch, trạng thái offline |

Tùy nhu cầu bảo mật, cần xác định **File Protection** và loại dữ liệu được phép truy cập khi thiết bị đang khóa. Nếu background worker cần truy cập tệp khi khóa màn hình, không nên đơn giản tắt bảo vệ; phải thiết kế mô hình truy cập theo quyền và tài liệu bảo mật hiện hành.

### 8.2. Ví dụ kiểu dữ liệu có định danh ổn định

~~~swift
import Foundation

enum SyncStatus: String, Codable {
    case pending
    case uploading
    case synced
    case needsAttention
}

struct InspectionDraft: Codable, Identifiable {
    let id: UUID
    var title: String
    var notes: String
    var modifiedAt: Date
    var syncStatus: SyncStatus
}
~~~

**id** là định danh ổn định cho bản nháp. UI có thể giữ ID trong scene state; repository dùng ID để tìm lại nội dung. Không gắn identity nghiệp vụ vào chỉ số dòng đang hiển thị, vì danh sách có thể sắp xếp lại sau khi đồng bộ hoặc thay bộ lọc.

### 8.3. Tệp JSON minh họa ghi/đọc bền vững

Ví dụ dùng actor tuần tự hóa thao tác trong một tiến trình đối với **một tệp**:

~~~swift
import Foundation

actor DraftFileStore {
    private let fileURL: URL

    init(fileURL: URL) {
        self.fileURL = fileURL
    }

    func load() throws -> InspectionDraft? {
        guard FileManager.default.fileExists(atPath: fileURL.path)
        else { return nil }

        let data = try Data(contentsOf: fileURL)
        return try JSONDecoder().decode(InspectionDraft.self, from: data)
    }

    func save(_ draft: InspectionDraft) throws {
        let data = try JSONEncoder().encode(draft)
        try data.write(to: fileURL, options: .atomic)
    }
}
~~~

Đây là ví dụ học tập, không phải repository đầy đủ. Cần chọn fileURL trong nơi lưu trữ hợp lệ đã tạo thư mục, xử lý thất bại I/O, file protection, phiên bản schema, hạn mức dung lượng và trường hợp nhiều phiếu. Actor bảo vệ lời gọi **trong phạm vi actor/tiến trình**, không phải khóa liên tiến trình với extension khác. Atomic write của một file không biến nhiều file và database thành một transaction.

Với sản phẩm có nhiều phiếu, ảnh, tìm kiếm và outbox, cơ sở dữ liệu có transaction thường phù hợp hơn một tệp JSON duy nhất.

## 9. Thiết kế autosave để không phụ thuộc sự kiện app đi nền

Có hai phương pháp phổ biến, thường được kết hợp:

**Explicit save:** người dùng nhấn Lưu, ứng dụng kiểm tra dữ liệu, ghi bền vững và chỉ báo thành công sau commit.

**Autosave/checkpoint:** trong lúc nhập, hệ thống lưu các thay đổi có ý nghĩa ở nhịp phù hợp để người dùng có thể tiếp tục sau gián đoạn, kể cả chưa nhấn Lưu.

### 9.1. Một luồng autosave thực tế

~~~mermaid
flowchart TD
    A["Người dùng sửa trường trong biểu mẫu"] --> B["Cập nhật UI state ngay"]
    B --> C["Đánh dấu dirty và lập checkpoint"]
    C --> D{"Có thay đổi mới trước khi ghi?"}
    D -- "Có" --> E["Gộp cập nhật / debounce có kiểm soát"]
    E --> C
    D -- "Không" --> F["Ghi bền vững cùng revision"]
    F --> G{"Commit thành công?"}
    G -- "Có" --> H["Cập nhật savedRevision"]
    G -- "Không" --> I["Giữ dirty state, hiển thị lỗi và cho retry"]
~~~

**Debounce** giúp giảm I/O khi người dùng gõ, nhưng đồng nghĩa một khoảng dữ liệu mới có thể chưa được ghi khi process bị kill. Nếu sản phẩm hứa “không mất một ký tự nào”, thiết kế phải thay đổi tần suất/phương pháp và thừa nhận giới hạn hệ thống. Nếu cam kết là “lưu nháp sau khi người dùng dừng nhập trong một khoảng ngắn”, phải ghi rõ và kiểm thử ngưỡng này.

### 9.2. Tránh race giữa các lượt lưu

Giả sử người dùng gõ lần lượt:

~~~text
Revision 10: "Kiểm tra"
Revision 11: "Kiểm tra đường ống"
~~~

Nếu lượt ghi revision 10 chạy chậm và kết thúc sau revision 11, một repository ngây thơ có thể ghi đè nội dung mới bằng nội dung cũ. Các biện pháp:

- Ghi tuần tự trong một actor hoặc hàng đợi single-writer phù hợp.
- Đính kèm **revision/version** và từ chối ghi bản cũ hơn.
- Với database, sử dụng transaction và kiểm tra optimistic concurrency khi nhiều writer.
- Khi đổi phiếu, bảo đảm callback của phiếu cũ không ghi đè phiếu mới.
- Chỉ đánh dấu “Đã lưu” nếu revision mới nhất cần cam kết thực sự đã được lưu.

### 9.3. Khi cần checkpoint ngay lập tức

Ngoài autosave theo nhịp, nên checkpoint đúng khi:

- Người dùng nhấn Lưu.
- Người dùng rời biểu mẫu theo thao tác rõ ràng.
- Ứng dụng chuẩn bị mở camera, trình chọn tài liệu hoặc chức năng có thể làm mất foreground, nếu dữ liệu hiện tại cần bảo toàn.
- Có chuyển đổi quan trọng như đổi tài khoản hoặc điều hướng sang tác vụ khác.
- Hệ thống báo scene chuyển background và còn thời gian ngắn để hoàn tất dữ liệu đã chuẩn bị.

Không coi callback background là nơi duy nhất bắt đầu ghi. Nếu nó không đến hoặc hết thời gian, dữ liệu vẫn phải khôi phục theo mức cam kết đã nêu.

## 10. Hoàn tất một đoạn công việc khi chuyển nền: thời gian giới hạn

Ứng dụng iOS có thể yêu cầu thêm **một khoảng thời gian hữu hạn** để hoàn tất công việc đang diễn ra bằng cơ chế background task ngắn của UIApplication, khi phù hợp.

Ví dụ mục tiêu đúng: hoàn tất việc ghi checkpoint đã bắt đầu, dọn một tệp tạm nhỏ hoặc kết thúc transaction có thể dừng an toàn.

Không dùng cơ chế này để:

- Duy trì một vòng lặp polling mãi khi app ở nền.
- Bảo đảm upload nhiều gigabyte hoàn tất trong mọi điều kiện.
- Thực hiện đồng bộ định kỳ vào giờ cố định.
- Giả định tiến trình không thể bị kết thúc nếu đã gọi API.

Trình tự khái niệm dùng UIApplication, ở dạng **giả mã** để không che giấu các vấn đề concurrency:

~~~text
Khi app chuẩn bị rời foreground và có checkpoint ngắn đang làm:
  gọi UIApplication.beginBackgroundTask(withName:expirationHandler:)
  lưu identifier trong một đối tượng điều phối có đồng bộ rõ ràng
  tiếp tục công việc đang diễn ra, với cơ chế hủy/timeout

Khi công việc hoàn tất hoặc thất bại:
  kết thúc background task đúng một lần bằng endBackgroundTask
  cập nhật trạng thái checkpoint đã commit hay còn pending

Nếu iOS gọi expirationHandler:
  yêu cầu hủy công việc nếu còn chạy
  rollback hoặc để lại trạng thái có thể retry
  endBackgroundTask đúng một lần trong thời hạn phù hợp
~~~

Trong mã production cần bảo vệ identifier và trạng thái hoàn tất trên cùng một vùng đồng bộ/actor phù hợp để tránh race hoặc gọi endBackgroundTask hai lần. Cần có cơ chế cancellation/timeout thật và không suy diễn rằng thời gian bổ sung luôn đủ để ghi xong. API này cũng có giới hạn về ngữ cảnh sử dụng; kiểm tra theo phiên bản iOS và loại app.

Điểm cốt lõi: **beginBackgroundTask xin thêm thời gian để kết thúc công việc ngắn; không lập lịch một tác vụ mới chạy trong tương lai**.

## 11. BGTaskScheduler: lập lịch công việc có thể bị trì hoãn

Khi cần refresh hoặc xử lý hậu kỳ mà không buộc người dùng giữ app mở, iOS hỗ trợ **BGTaskScheduler** cho một số loại công việc.

| Cơ chế | Dùng khi | Không hứa |
|---|---|---|
| **BGAppRefreshTask** | Refresh thông tin ngắn có thể trì hoãn, theo chính sách OS | Được gọi mỗi N phút một cách chính xác |
| **BGProcessingTask** | Xử lý có thể dài hơn khi điều kiện hệ thống phù hợp | Sẽ chạy ngay khi submit hoặc khi app force-quit |
| **beginBackgroundTask** | Kéo dài hữu hạn một việc đang thực hiện lúc rời foreground | Lập lịch công việc tương lai |
| **Background URLSession** | Upload/download có cơ chế truyền nền phù hợp | Mọi loại request đều sống qua mọi kiểu dừng app |

### 11.1. Quy trình nền đúng

~~~text
Khi dữ liệu mới đã được ghi:
  cập nhật outbox vào database (pending)
  đề nghị BGTaskScheduler hoặc cơ chế truyền phù hợp
  người dùng có thể rời ứng dụng

Khi iOS cho phép chạy task:
  đọc outbox từ database
  kiểm tra auth, mạng và điều kiện hiện tại
  thực hiện công việc có thể retry
  ghi kết quả đã xác nhận vào database
  hoàn tất task đúng API

Nếu iOS không chạy task ngay:
  outbox vẫn ở pending
  app có thể tiếp tục khi active/lần chạy phù hợp tiếp theo
~~~

### 11.2. Yêu cầu khi cấu hình

Đối với BGTaskScheduler, dự án thường phải:

1. Chọn identifier ổn định và khai báo vào cấu hình permitted identifiers phù hợp.
2. Bật background modes/capabilities cần thiết theo loại task.
3. Đăng ký handler theo hợp đồng hệ thống ở thời điểm ứng dụng khởi động phù hợp.
4. Lập lịch request và xử lý lỗi submit.
5. Thiết lập expiration handler, cancellation và báo hoàn tất bằng API tương ứng.
6. Lập lịch lại khi cần theo chính sách phù hợp; không spin liên tục.

Ví dụ submit một yêu cầu refresh **chỉ khi project đã đăng ký và cấu hình đầy đủ**:

~~~swift
import BackgroundTasks
import Foundation

func requestRefresh() {
    let request = BGAppRefreshTaskRequest(
        identifier: "com.example.fieldnotes.refresh"
    )
    request.earliestBeginDate = Date(
        timeIntervalSinceNow: 30 * 60
    )

    do {
        try BGTaskScheduler.shared.submit(request)
    } catch {
        // Ghi nhận lỗi cấu hình/lập lịch, không xóa outbox.
    }
}
~~~

**earliestBeginDate** là thời điểm sớm nhất đề nghị, không phải lịch đảm bảo. Hệ điều hành cân nhắc pin, thói quen sử dụng, mạng và các hạn chế khác. Một số chế độ người dùng hoặc hành vi force-quit có thể ngăn/hoãn công việc; hệ thống có quyền không chạy theo thời gian mong muốn.

Không thiết kế logic khôi phục phiên dựa vào giả định rằng BGTaskScheduler nhất định chạy trước khi người dùng mở app trở lại.

## 12. Background URLSession cho truyền tệp, không phải lưu state UI

Nếu ứng dụng cần tải/upload ảnh biên bản lớn, **URLSessionConfiguration.background** là cơ chế truyền tệp nền dành cho những tác vụ được hỗ trợ. iOS có thể quản lý truyền dữ liệu ngoài vòng đời thông thường của tiến trình ứng dụng theo chính sách hệ thống.

### 12.1. Hợp đồng truyền nền

~~~text
1. Ảnh và metadata đã được lưu vào kho bền vững.
2. Outbox có ID phiên upload, URL tệp và idempotency key.
3. Ứng dụng tạo URLSession background với identifier ổn định.
4. Upload task được tạo từ file ở đường dẫn hợp lệ.
5. Tiến trình có thể bị suspend/terminated bởi hệ thống.
6. Hệ thống có thể tiếp tục quản lý transfer theo điều kiện cho phép.
7. Khi nhận callback/khi app được relaunch, đối chiếu task với outbox.
8. Chỉ ghi trạng thái synced khi có bằng chứng server xác nhận.
~~~

Ví dụ cấu hình nền:

~~~swift
import Foundation

func makeBackgroundSession(
    delegate: URLSessionDelegate
) -> URLSession {
    let configuration = URLSessionConfiguration.background(
        withIdentifier: "com.example.fieldnotes.uploads"
    )

    return URLSession(
        configuration: configuration,
        delegate: delegate,
        delegateQueue: nil
    )
}
~~~

Để upload từ file:

~~~swift
// session đã được tạo theo cấu hình thích hợp.
// request là URLRequest đã xác thực và có metadata cần thiết.
// payloadFileURL là file bền vững còn tồn tại trong lúc transfer.
let task = session.uploadTask(
    with: request,
    fromFile: payloadFileURL
)
task.resume()
~~~

Hai đoạn là phần **minh họa**, không phải tính năng upload hoàn chỉnh: phải có delegate nhận kết quả, chính sách auth, xử lý chuyển trạng thái, URL hợp lệ, quyền truy cập file, retry và cleanup. Với background URLSession, cần xây dựng đường xử lý sự kiện khi hệ thống đánh thức/relaunch app, bao gồm callback phù hợp của UIApplicationDelegate khi có sự kiện background session. Không thể coi task.resume() là bằng chứng server đã nhận ảnh.

### 12.2. Khi người dùng chủ động kết thúc ứng dụng

Cần phân biệt **hệ thống thu hồi tiến trình** với **người dùng force-quit** và các trạng thái khác; các trường hợp này có chính sách khác nhau với background transfers/relaunch. Không cam kết rằng mọi transfer luôn tiếp tục sau mọi kiểu kết thúc. Outbox bền vững và khả năng đối chiếu trạng thái server khi app chạy lại vẫn là cơ chế phục hồi cần có.

**Background transfer là cơ chế xử lý truyền dữ liệu; không phải nơi lưu nội dung nháp, điều hướng hay khóa quyền.**

## 13. Khôi phục phiên ngoại tuyến và đồng bộ chống trùng

Giả sử kỹ thuật viên nhập phiếu khi không có mạng, chụp hai ảnh rồi nhấn “Lưu trên thiết bị”. Trước khi dữ liệu kịp đồng bộ, iOS thu hồi tiến trình. Khi người dùng mở lại, các yêu cầu cần thỏa:

1. Phiếu đã được báo lưu phải còn trong database.
2. Ảnh đã được lưu phải có URI/đường dẫn hợp lệ và metadata liên kết.
3. Outbox vẫn biểu thị trạng thái chờ gửi.
4. UI không tự nói “Đã đồng bộ” khi chưa có xác nhận server.
5. Không tạo thêm phiếu chỉ vì scene được dựng lại.
6. Nếu upload trước đó có thể đã đến server nhưng phản hồi bị mất, hệ thống không tạo bản ghi trùng khi retry.

### 13.1. Trạng thái nghiệp vụ tách với trạng thái scene

~~~text
Scene state:
  route = draftEditor
  draftID = 24B2...
  tab = images

Persistent draft:
  draftID = 24B2...
  title = "Kiểm tra đồng hồ điện"
  attachments = [photo-1, photo-2]
  localSaveState = committed

Persistent outbox:
  operationID = E50D...
  draftID = 24B2...
  status = pending
  retryAfter = ...
  idempotencyKey = E50D...
~~~

Khôi phục scene chỉ cho biết **mở đúng draftID**, còn repository cho biết **nội dung và trạng thái thực**. Khi server xác nhận, kho dữ liệu được cập nhật và giao diện quan sát lại.

### 13.2. Ghi phiếu và outbox nhất quán

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as SwiftUI / UIKit
    participant R as Repository
    participant DB as DB + outbox
    participant BG as Hệ thống nền
    participant S as Máy chủ
    U->>UI: Nhấn "Lưu trên thiết bị"
    UI->>R: saveDraft(draft)
    R->>DB: Transaction ghi draft + operationID
    DB-->>R: Commit thành công
    R-->>UI: SavedLocally
    UI-->>U: "Đã lưu trên thiết bị"
    Note over UI: Process có thể bị kết thúc
    BG->>DB: Đọc công việc pending khi có cơ hội
    BG->>S: Gửi với idempotency key
    S-->>BG: Xác nhận hoặc lỗi/timeout
    BG->>DB: Cập nhật trạng thái đã xác nhận
    U->>UI: Mở app lần sau
    UI->>DB: Khôi phục draftID + trạng thái
    DB-->>UI: Draft và trạng thái cập nhật
~~~

Đây là sơ đồ nghiệp vụ: trong triển khai thật, cách giao transaction phụ thuộc database và có thể phải chia ghi file ảnh thành bước chuẩn bị/commit phù hợp. Nếu lưu file ảnh thành công nhưng ghi DB thất bại, cần cleanup hoặc cơ chế khôi phục file mồ côi; không nói “đã lưu hoàn tất” trong tình trạng không nhất quán.

### 13.3. Retry và idempotency

Mạng có thể đứt sau khi server xử lý nhưng trước khi app nhận response. Khi đó:

- **Không tạo operationID mới** cho cùng một thao tác nghiệp vụ chỉ vì process vừa được khởi động lại.
- Dùng idempotency key ổn định để server có thể nhận biết request lặp lại, nếu API hỗ trợ.
- Lưu trạng thái request/response và thực hiện reconciliation khi kết quả không rõ.
- Retry với giới hạn/backoff phù hợp; tránh vòng lặp tiêu hao pin.
- Với conflict khi cùng một phiếu được sửa ở hai thiết bị, cần chính sách version/merge hoặc giải quyết xung đột, không ghi đè dữ liệu âm thầm.

**Exactly-once** qua mạng không tự có chỉ vì sử dụng background session hoặc BGTaskScheduler. Mô hình phổ biến là **at-least-once attempt + xử lý idempotent**.

## 14. Nhiều scene, phiên đăng nhập và thay đổi tài khoản

iPadOS có thể mở hai cửa sổ của cùng ứng dụng. Giả sử:

- **Scene A:** đang chỉnh phiếu kiểm kê của khách hàng X.
- **Scene B:** đang xem báo cáo tổng hợp.
- Người dùng đăng xuất khỏi tài khoản hiện tại ở scene B.

Khi scene A được kích hoạt lại, không được khôi phục nội dung X rồi hiển thị dù phiên đăng nhập hiện tại đã hết quyền. Việc có **draftID hợp lệ về cú pháp** không đồng nghĩa người dùng đang được phép đọc phiếu ấy.

### 14.1. Thiết kế hai tầng identity

**Scene identity:** ID cửa sổ và route cần mở. SceneStorage hoặc restoration activity có thể giữ dữ liệu nhỏ của scene.

**Account/data identity:** tài khoản/tenant đang được xác thực và ID nghiệp vụ có quyền truy cập. Repository và lớp authorization quyết định nội dung được phép tải.

Một luồng khôi phục an toàn:

~~~text
Lấy route cũ từ scene:
    draftID = 24B2...

Xác nhận tài khoản đang hoạt động:
    nếu chưa đăng nhập:
        hiển thị đăng nhập, không tải nội dung nhạy cảm
    nếu khác tài khoản của draft:
        không tự mở draft cũ
    nếu còn quyền:
        tải dữ liệu và mở editor
    nếu draft bị xóa / archive:
        hiển thị thông báo và điều hướng an toàn
~~~

Đừng đưa token hay nội dung nhạy cảm vào NSUserActivity hoặc đường dẫn URL chỉ để dễ khôi phục. Credential thuộc Keychain; route chỉ mang identity tối thiểu và luôn phải được kiểm tra quyền khi dùng.

### 14.2. Cạnh tranh giữa hai cửa sổ

Nếu scene A và B cùng sửa một draft:

- Không thể dựa vào một @StateObject toàn cục để giải quyết xung đột.
- Repository nên có revision/version hoặc quy tắc single-writer phù hợp.
- Nếu phiên A có nội dung chưa lưu còn phiên B đã sửa dữ liệu, cần phát hiện conflict và giải thích cho người dùng.
- Autosave cần biết bản sửa thuộc account/draft nào, không lưu nhầm sang route vừa được đổi.
- Khi app đi nền/active lại, dữ liệu có thể đã thay đổi ở scene khác; nên refresh theo nguồn sự thật.

Các nguyên tắc này vẫn quan trọng với ứng dụng một cửa sổ nếu người dùng đồng bộ nhiều thiết bị qua server.

## 15. Quyền riêng tư, Keychain và file protection trong restoration

**Khôi phục nhanh** không được ưu tiên hơn **bảo vệ dữ liệu**.

### 15.1. Không hiển thị ngay nội dung nhạy cảm từ route cũ

Khi app mới được khởi động và scene được restore:

1. Xác nhận phiên đăng nhập có quyền tương ứng.
2. Kiểm tra trạng thái khóa thiết bị và khả năng đọc protected data khi liên quan.
3. Chỉ khi được phép, nạp nội dung chi tiết và ảnh từ kho.
4. Trước đó, có thể hiển thị skeleton, màn hình khóa trong app hoặc thông tin không nhạy cảm.
5. Không chuyển dữ liệu riêng tư sang widget/notification chỉ vì nó xuất hiện trong scene state.

### 15.2. Chọn kho phù hợp cho từng dữ liệu

- **Keychain:** credential, token và secret có yêu cầu bảo mật, với accessibility class phù hợp.
- **Database/file:** dữ liệu nghiệp vụ, có chính sách file protection, backup và retention.
- **NSUserActivity/SceneStorage:** route/ID và state UI nhỏ; không xem như kho bí mật.
- **UserDefaults/AppStorage:** cài đặt nhỏ không nhạy cảm; không dùng làm nơi giữ refresh token.
- **Log/crash report:** chỉ ghi metadata cần thiết, tránh URL có token, ảnh, địa chỉ riêng hoặc nội dung biên bản.

Nếu app cần xử lý dữ liệu trong background khi máy khóa, cần cân nhắc key availability và file protection ngay từ thiết kế. Không nên tắt bảo vệ toàn bộ dữ liệu chỉ vì một background task không đọc được tệp.

### 15.3. Đăng xuất và xoá dữ liệu

Khi người dùng logout, phải xác định:

- Dữ liệu offline sẽ bị xóa, ẩn, giữ có mã hóa hay chuyển vào trạng thái chờ xác thực lại?
- Route restore cũ có bị vô hiệu hóa không?
- Outbox của tài khoản trước có bị gửi bởi tài khoản mới không?
- Credential đã xóa/đổi có ảnh hưởng đến các background task đang được lên lịch không?
- Nếu app dùng Shared App Group với extension/widget, snapshot có cần bị dọn/ẩn không?

Không có một lựa chọn đúng cho mọi sản phẩm; nó phụ thuộc yêu cầu bảo mật và cam kết ngoại tuyến. Tuy nhiên, **không bao giờ để ID khôi phục của tài khoản A vô tình mở nội dung riêng trong phiên tài khoản B**.

## 16. Schema, migration và dữ liệu khôi phục cũ

Một màn hình đang mở ở bản app 1.0 có thể được phục hồi sau khi người dùng cập nhật lên 2.0. Nếu bản mới đã đổi tên route, cấu trúc draft hoặc nơi lưu ảnh, dữ liệu cũ cần được xử lý có chủ đích.

### 16.1. Phiên bản của ba hợp đồng khác nhau

| Hợp đồng | Ví dụ thay đổi | Cách ứng xử |
|---|---|---|
| **Route restoration** | editorScreen → draftEditor; trường selectedTab mới | Map phiên bản cũ hoặc fallback an toàn |
| **Persistent draft schema** | Thêm phần chữ ký/định dạng trạng thái ảnh | Migration bảo toàn dữ liệu; test với bản cũ |
| **Server/outbox protocol** | API đổi trạng thái và idempotency key | Chuyển đổi/bảo vệ pending requests cũ, không gửi payload sai |

Không nên dùng một biến schemaVersion duy nhất để ngầm bao quát tất cả nếu các thành phần được phát triển và di chuyển dữ liệu theo nhịp khác nhau.

### 16.2. Quy trình khôi phục có migration

~~~text
Khởi động:
  mở kho dữ liệu
  kiểm tra schema DB và thực hiện migration an toàn
  xác thực tình trạng tài khoản
  lấy route restoration (nếu có)
  decode route theo version
  nếu route hợp lệ và có quyền:
      mở màn hình từ ID
  nếu route không hợp lệ:
      trở về danh sách / thông báo phù hợp
  quét outbox và resume workflow theo điều kiện OS
~~~

Nếu migration DB thất bại, không nên xóa toàn bộ dữ liệu rồi “khôi phục giao diện thành công” mà không thông báo. Với dữ liệu quan trọng, cần chiến lược backup/rollback/khắc phục cụ thể. Một route không còn dùng được có thể bỏ để về trang chủ, nhưng **dữ liệu nghiệp vụ không được xóa chỉ vì route cũ**.

## 17. Kiểm thử phục hồi phiên: cần tái hiện đúng kiểu gián đoạn

Từng cách gián đoạn khác nhau kiểm tra một khía cạnh khác nhau của hệ thống.

| Tình huống | Thiết lập | Kỳ vọng |
|---|---|---|
| **Tạm chuyển sang app khác** | Đang nhập → mở Maps → quay lại | Tiếp tục đúng phiếu, không mất thay đổi đã checkpoint |
| **Hệ thống thu hồi process ở nền** | Đưa app vào nền, mô phỏng OS termination theo harness phù hợp | Mở lại dựng UI từ route/DB, không phụ thuộc object RAM |
| **Người dùng force-quit** | Chủ động tắt app rồi mở lại | Dữ liệu đã lưu còn; không giả định hệ thống khôi phục UI/back task giống OS termination |
| **Thiết bị khởi động lại** | Lưu phiếu, reboot thiết bị | Dữ liệu bền vững còn và có thể truy cập sau unlock/đăng nhập |
| **Crash khi autosave** | Tạo lỗi có kiểm soát khi checkpoint | Không hỏng cả database, có đường retry/migrate |
| **Crash sau commit, trước khi hiển thị thông báo** | Ngắt process ở ranh giới | Khi mở lại đọc được phiếu đã commit; không tạo bản sao |
| **Mất mạng khi upload** | Server có thể đã xử lý nhưng response timeout | Outbox retry an toàn; không có bản ghi trùng |
| **Đổi account** | Logout A → login B → mở route cũ | Không hiển thị dữ liệu A trong B |
| **Hai cửa sổ** | Scene A mở draft A, scene B mở draft B | Mỗi scene khôi phục đúng route, repository xử lý concurrent edits |
| **Thiết bị khóa** | Background job cần file được bảo vệ | Xử lý không đọc được và retry đúng chính sách; không lộ dữ liệu |
| **Nâng phiên bản app** | Tạo dữ liệu bằng bản cũ rồi cài bản mới | Migration và route fallback không làm mất phiếu |
| **Thông báo/deep link mới** | Route cũ A, notification mở B | Tôn trọng ý định mới, không kích hoạt side effect ngoài ý muốn |
| **Không có saved scene state** | Mở app theo cold launch bình thường | Hiển thị trang mặc định và truy cập được dữ liệu đã lưu |
| **BGTaskScheduler chưa chạy** | Pending outbox sau nhiều giờ | UI vẫn đúng trạng thái pending, không tuyên bố synced giả |

### 17.1. Đừng đồng nhất simulator kill, Xcode Stop và OS termination

Nhấn Stop trong Xcode, force-quit từ app switcher và hệ thống tự thu hồi process **không có cùng hợp đồng khôi phục**. Một số cách có thể xóa/không khôi phục task/UI state hoặc thay đổi khả năng chạy nền. Không thể kết luận “iOS restoration hỏng” chỉ từ một phép thử không tương đương với trường hợp sản phẩm cần bảo đảm.

Cách kiểm thử đúng nên:

1. Ghi rõ **kiểu gián đoạn** và cách tái hiện.
2. Tách hai kỳ vọng: **dữ liệu bền vững còn** và **UI có khôi phục đúng route hay không**.
3. Không yêu cầu @SceneStorage phải khôi phục vô điều kiện trong mọi kiểu đóng.
4. Đối chiếu database/file thực, không chỉ xem text field còn hiển thị.
5. Ghi phiên bản iOS, loại thiết bị, bản build, account và trạng thái mạng.
6. Thử ít nhất một số tình huống trên thiết bị thật vì nền/background/Keychain có thể khác simulator.

### 17.2. Kiểm thử ngữ nghĩa của checkpoint

Một test có thể mô phỏng:

~~~text
Given:
  Draft DRAFT-42 đã lưu revision 10 vào database
  UI đang chỉnh revision 11
When:
  ứng dụng bị kết thúc trước lượt autosave revision 11
Then:
  dữ liệu sau khởi động phải khớp revision đã commit gần nhất
  UI không được báo revision 11 đã được lưu nếu chưa commit
  người dùng được thông báo phù hợp nếu sản phẩm có cam kết autosave
~~~

Một test khác:

~~~text
Given:
  operationID OP-7 đã ghi outbox với trạng thái pending
  server nhận request OP-7 nhưng phản hồi bị mất
When:
  app process bị kết thúc và ứng dụng mở lại
  đồng bộ thử lại bằng cùng idempotency key
Then:
  không tạo thêm phiếu trên server
  trạng thái chỉ chuyển synced sau khi có xác nhận đáng tin cậy
~~~

Các test cần giả lập/đối chiếu backend hỗ trợ idempotency, thay vì chỉ đếm số lần hàm upload được gọi trong một tiến trình.

## 18. Các anti-pattern thường gặp

**1. Chỉ lưu trong applicationWillTerminate.** Callback không được bảo đảm khi iOS thu hồi tiến trình hoặc app crash. Hãy commit theo hành động người dùng và autosave trong foreground.

**2. Coi @StateObject là database.** Object tồn tại qua một số cập nhật View, không vượt qua process termination.

**3. Dùng @SceneStorage cho toàn bộ bản nháp và ảnh.** SceneStorage dành cho state nhỏ, best-effort; dữ liệu nghiệp vụ phải ở kho bền vững.

**4. Luôn mở màn hình cuối mà không kiểm tra account/permission.** Route còn tồn tại không có nghĩa người dùng còn quyền.

**5. Đưa token hoặc nội dung phiếu nhạy cảm vào NSUserActivity/deep link.** Chỉ lưu identity/route tối thiểu và xác thực lại khi sử dụng.

**6. Lưu mọi thứ khi .background vừa được phát.** Thời gian chạy bị giới hạn và callback không cứu được mọi trường hợp. Checkpoint sớm, đặc biệt với dữ liệu đã báo lưu.

**7. Dùng BGTaskScheduler như timer chính xác.** earliestBeginDate không phải thời điểm bảo đảm. Outbox phải sống lâu hơn scheduler.

**8. Dùng background URLSession như hàng đợi nghiệp vụ.** Hệ thống truyền tệp không tự quản schema, trạng thái server xác nhận hay xung đột.

**9. Tự gửi lại thao tác tạo mới khi app active.** Có nguy cơ tạo bản ghi trùng. Dùng operationID/idempotency và trạng thái được lưu.

**10. Dùng singleton currentDraft cho toàn bộ app.** Sai khi có nhiều scene và có thể mất hoàn toàn sau process termination.

**11. Đưa file gốc cần giữ vào Caches/tmp rồi chỉ lưu đường dẫn.** Nội dung cache/tạm có thể không còn ở lần mở sau. Dùng kho dữ liệu phù hợp và quản lý vòng đời file.

**12. Cho rằng atomic file write giải quyết mọi race.** Nó không thay transaction đa đối tượng, không phối hợp tiến trình và không thay kiểm tra revision.

**13. Lưu nháp bằng debounce nhưng nói “không bao giờ mất chữ”.** Phải định nghĩa mức cam kết thực tế và test ranh giới khi tiến trình bị kết thúc.

**14. Gọi màn hình restore là “đã khôi phục phiên” dù dữ liệu bị mất.** Trải nghiệm tiếp tục phải dựa trên dữ liệu và thao tác có thể tái dựng, không phải chỉ một ảnh chụp màn hình giống trước.

## 19. Bài tập thực hành: phục hồi biên bản hiện trường trên iOS

### 19.1. Dữ kiện tình huống

Ứng dụng **FieldNotes** được xây bằng SwiftUI cho iPhone và iPad. Kỹ thuật viên có thể:

- Tạo phiếu kiểm tra, nhập **tiêu đề**, **mô tả**, chụp ảnh.
- Nhấn **Lưu trên thiết bị** khi chưa có mạng.
- Đồng bộ khi có kết nối theo điều kiện iOS.
- Mở nhiều cửa sổ trên thiết bị hỗ trợ.
- Nhận deep link mở một phiếu cụ thể.

**Quy tắc nghiệp vụ bắt buộc:**

1. Mọi phiếu đã được ứng dụng báo **Đã lưu trên thiết bị** phải còn sau khi process bị thu hồi hoặc app mở lại.
2. Trạng thái **Đã đồng bộ** chỉ xuất hiện khi server đã xác nhận.
3. Không tạo phiếu trùng do retry/restore.
4. Người dùng tài khoản B không được xem dữ liệu riêng của tài khoản A khi app khôi phục route cũ.
5. Ảnh không được chứa trong SceneStorage/NSUserActivity.
6. Chấp nhận rằng scene route chỉ được restore **best-effort**, nhưng dữ liệu đã lưu vẫn phải truy cập lại từ danh sách.

Một ca kiểm thử giả định:

~~~text
Thiết bị: iPhone đang chạy iOS hỗ trợ bởi dự án
Tài khoản: kỹ thuật viên A
draftID: DRAFT-42
operationID: OP-7
revision đã commit: 10
revision đang chỉnh: 11 (chưa commit)
Kết nối: offline
Route scene: editor(DRAFT-42), tab=photos
Gián đoạn: iOS thu hồi process trong nền
~~~

Các ID/revision trong tình huống là dữ liệu minh họa, không phải kết quả một lượt kiểm thử thực.

### 19.2. Yêu cầu người học

1. Phân loại các giá trị **draftID**, tab photos, tiêu đề revision 11 chưa commit, dữ liệu revision 10 đã lưu, file ảnh và operationID vào các lớp state/storage.
2. Vẽ luồng khôi phục từ scene route → kiểm tra đăng nhập/quyền → repository → dựng editor. Chỉ rõ fallback nếu route không còn.
3. Viết một Composable SwiftUI dùng @SceneStorage để nhớ **draftID** và tab, **không** đưa nội dung phiếu vào đó.
4. Nêu khi nào cần autosave và khi nào cần commit đồng bộ với nút Lưu; giải thích rủi ro khi debounce.
5. Thiết kế outbox sao cho retry OP-7 sau timeout không tạo phiếu trùng.
6. Chọn cơ chế **BGTaskScheduler** hay **background URLSession** cho (a) refresh dữ liệu nhẹ và (b) upload ảnh từ file; giải thích vì sao không được hứa chạy đúng giờ.
7. Lập **tám test cases** bao phủ process termination, force-quit, offline, commit/crash, đa cửa sổ, đổi tài khoản, deep link và migration schema.
8. Viết tiêu chí chấp nhận rõ cho nhãn “Đã lưu trên thiết bị” và “Đã đồng bộ”.

### 19.3. Gợi ý tự đối chiếu

**Phân loại dữ liệu:**

| Giá trị | Nơi lưu hợp lý | Nguyên nhân |
|---|---|---|
| draftID | @SceneStorage hoặc restoration route | Nhỏ, dùng để tải lại từ kho |
| Tab photos | @SceneStorage | State UI theo scene |
| Revision 11 chưa commit | UI state + autosave nếu sản phẩm yêu cầu | Có thể mất nếu chưa được checkpoint; cần nói rõ |
| Revision 10 đã commit | DB/file bền vững | Phải tồn tại sau process death |
| Ảnh | File bền vững + metadata trong DB | Không đưa binary vào saved UI state |
| operationID OP-7 | Outbox bền vững + idempotency key | Dùng lại sau timeout/restart |

**Đoạn SwiftUI minh họa:**

~~~swift
import SwiftUI

struct RestorableEditorRoute: View {
    @SceneStorage("fieldnotes.route.draftID")
    private var draftID: String?

    @SceneStorage("fieldnotes.route.tab")
    private var tab = "details"

    var body: some View {
        VStack {
            if let draftID {
                Text("Phiếu: \(draftID)")
            } else {
                Text("Chọn phiếu để tiếp tục")
            }

            Button("Mở phiếu DRAFT-42") {
                draftID = "DRAFT-42"
            }

            Button("Xem ảnh") {
                tab = "photos"
            }
        }
    }
}
~~~

Trong ứng dụng thật, editor cần **validate ID/account** và đọc nội dung từ repository. Nếu SceneStorage không còn giá trị, màn hình chọn phiếu giúp người dùng mở lại dữ liệu đã lưu. Đoạn code chưa triển khai database, ảnh, auth hoặc navigation đầy đủ.

**Bất biến quan trọng:**

~~~text
UI hiển thị "Đã lưu trên thiết bị"
    => repository đã commit phiếu và metadata liên quan.

UI hiển thị "Đã đồng bộ"
    => đã nhận/đối chiếu xác nhận đáng tin cậy từ server.

Process đã bị kết thúc
    => dữ liệu nghiệp vụ và outbox phải đọc lại từ persistent store.

Hai lần gửi cùng OP-7
    => server xử lý idempotent hoặc có cơ chế reconciliation
       để không tạo phiếu trùng.
~~~

Trong ca revision 10/11, sau termination ứng dụng **chỉ được bảo đảm** đọc lại revision đã commit mới nhất; nếu 11 chưa commit thì không thể nói nó đã lưu. Một UX tốt có thể chọn autosave thường xuyên và hiển thị trạng thái “Đang lưu...” / “Chưa lưu được” khi cần.

**Kế hoạch test:** ít nhất phải có một test process bị OS thu hồi, một test force-quit phân biệt hành vi, một test commit trước crash, một test offline+retry, một test hai scene độc lập, một test đổi tài khoản, một test deep link xung đột route và một test dữ liệu schema cũ. Cần đối chiếu DB/server thực hoặc mock có kiểm soát, không chỉ nhìn text xuất hiện trên View.

## 20. Checklist trước khi phát hành

### 20.1. Kiến trúc khôi phục

- [ ] Đã phân biệt scene/window, app process, background và terminated.
- [ ] Không có đường lưu dữ liệu duy nhất nằm trong applicationWillTerminate hoặc callback đi nền.
- [ ] Mọi màn hình nghiệp vụ có thể được dựng lại từ route/ID và nguồn dữ liệu phù hợp.
- [ ] Có fallback nếu route/NSUserActivity/SceneStorage không được khôi phục.
- [ ] Nhiều scene không cùng ghi đè một biến route toàn cục sai phạm vi.
- [ ] Deep link mới được xử lý có chủ đích, không làm mất nháp chưa lưu.

### 20.2. Dữ liệu và bảo mật

- [ ] Dữ liệu đã báo lưu được commit bền vững trước khi hiển thị thành công.
- [ ] Ảnh, file và bản nháp không được lưu duy nhất trong tmp/cache nếu cần giữ lâu.
- [ ] Outbox có ID/operationID ổn định, trạng thái và phương án retry/idempotency.
- [ ] Autosave có chính sách nhịp, revision và xử lý lỗi ghi.
- [ ] Route cũ phải qua xác thực/quyền khi khôi phục; tài khoản A không lộ dữ liệu cho B.
- [ ] Keychain, file protection và tình trạng thiết bị khóa đã được xét.
- [ ] Schema migration/compatibility không làm mất dữ liệu người dùng ngoài ý muốn.

### 20.3. Background và kiểm thử

- [ ] Không kỳ vọng iOS chạy BGTaskScheduler đúng phút hoặc background task vô hạn.
- [ ] Background URLSession chỉ được dùng cho những transfer được hỗ trợ và có đường khôi phục kết quả.
- [ ] Tác vụ nền bị bỏ lỡ không khiến UI báo trạng thái server sai.
- [ ] Có test riêng system process death, force-quit và cold launch.
- [ ] Có test đa cửa sổ, deep link, offline, crash giữa commit và callback.
- [ ] Có kiểm thử tài khoản, quyền và trạng thái dữ liệu được bảo vệ.
- [ ] Bằng chứng test ghi rõ build, iOS, thiết bị, cách gián đoạn và dữ liệu đối chiếu.
- [ ] Test trên thiết bị thật cho các hành vi nền và bảo mật quan trọng.

**Kết luận:** một phiên iOS có thể biến mất khỏi RAM bất cứ khi nào hệ điều hành không còn duy trì tiến trình. Vì vậy, **khôi phục phiên** không phải “giữ cho View còn sống”, mà là **lưu đúng dữ liệu trước khi mất cơ hội thực thi, giữ định danh nhỏ để dựng lại ngữ cảnh, xác thực quyền, nạp lại nguồn sự thật và tiếp tục công việc theo cơ chế nền có giới hạn của iOS**. Thiết kế theo hướng đó giúp người dùng tin được lời hứa “đã lưu”, ngay cả khi ứng dụng đã bị kết thúc hoàn toàn giữa các lần sử dụng.
