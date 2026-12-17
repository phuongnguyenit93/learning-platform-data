# Phân tích đặc điểm iPhone, iPad và chế độ đa nhiệm

## 1. Mục tiêu và bối cảnh

iPhone và iPad cùng sử dụng những công nghệ phát triển ứng dụng của Apple như **Swift, SwiftUI, UIKit, Foundation, URLSession, Core Data/SwiftData** và nhiều API SDK gốc. Tuy vậy, thiết kế ứng dụng di động không chỉ là phóng to màn hình iPhone để chạy trên iPad: cách sử dụng thiết bị, kích thước không gian hiển thị, phụ kiện nhập liệu, quản lý cửa sổ và hành vi vòng đời có thể khác nhau đáng kể.

Trên iPhone, người dùng thường thao tác một tay và làm việc với một luồng nội dung chính trên màn hình nhỏ. Trên iPad, người dùng có thể dùng bàn phím, con trỏ, Apple Pencil, nhiều cửa sổ cạnh nhau, nhiều cửa sổ **cùng một ứng dụng**, thậm chí màn hình ngoài trên thiết bị/hệ điều hành được hỗ trợ. Ngược lại, **đa nhiệm giao diện không có nghĩa ứng dụng được chạy tùy ý trong nền**: iOS/iPadOS vẫn áp dụng các giới hạn về thời gian chạy, pin và tài nguyên.

Ví dụ xuyên suốt là ứng dụng **Sổ tay công việc ngoại tuyến**, hỗ trợ tạo/sửa ghi chú, chọn ảnh, lưu cục bộ và đồng bộ với máy chủ. Người dùng có thể mở một ghi chú trên iPhone, rồi mở danh sách và hai ghi chú trong hai cửa sổ trên iPad. Kiến trúc phải bảo vệ dữ liệu khi cửa sổ thay đổi kích thước, scene chuyển trạng thái và công việc đồng bộ bị trì hoãn.

### Sau khi học, bạn có thể

- So sánh iPhone và iPad theo **không gian hiển thị, cách nhập liệu, khả năng nhiều cửa sổ và ngữ cảnh sử dụng**, thay vì chỉ dùng kích thước màn hình vật lý.
- Phân biệt **responsive/adaptive layout**, **multitasking nhiều cửa sổ** và **background execution**.
- Hiểu vai trò của `Scene`, `WindowGroup`, `UIWindowScene`, vòng đời scene và trạng thái UI theo từng cửa sổ.
- Tổ chức nguồn dữ liệu chung để nhiều cửa sổ không ghi đè nhau, đồng thời xử lý khôi phục trạng thái và dữ liệu ngoại tuyến.
- Xác định chiến lược kiểm thử iPhone/iPad, chế độ cửa sổ, bàn phím/con trỏ, quyền, app bị đình chỉ và phiên bản hệ điều hành mục tiêu.

## 2. Khác biệt sản phẩm giữa iPhone và iPad

| Khía cạnh | iPhone thường gặp | iPad thường gặp | Hệ quả thiết kế |
|---|---|---|---|
| **Không gian hiển thị** | Màn hình hẹp, ưu tiên một tác vụ tại một thời điểm. | Màn hình lớn hơn nhưng **cửa sổ có thể bị thu nhỏ**. | Thiết kế theo không gian *cửa sổ hiện tại*, không mặc định iPad luôn rộng. |
| **Điều hướng** | Stack hoặc tab, danh sách → chi tiết tuần tự. | Sidebar, nhiều cột hoặc danh sách + chi tiết khi đủ chỗ. | Có khả năng co về giao diện một cột khi cửa sổ hẹp. |
| **Nhập liệu** | Chạm, bàn phím ảo, cử chỉ. | Chạm, Apple Pencil trên mẫu tương thích, bàn phím ngoài, trackpad/chuột. | Có focus, keyboard shortcut, hover/pointer khi phù hợp, mục tiêu chạm đủ lớn. |
| **Đa nhiệm giao diện** | Chủ yếu tương tác với một cửa sổ ứng dụng trên màn hình thiết bị; một số API hiển thị đặc biệt có ngoại lệ. | Nhiều app/cửa sổ cùng hiện diện theo chế độ iPadOS và model. | Mỗi cửa sổ cần giữ selection, điều hướng và bản nháp riêng. |
| **Màn hình ngoài** | Khả năng hiển thị bổ sung tùy thiết bị/API. | Một số iPad hỗ trợ cửa sổ tương tác trên màn hình mở rộng. | Kiểm tra scene, kích thước, mật độ và màn hình thực tế; không giả định mọi iPad có chế độ này. |
| **Khả năng phần cứng** | Camera, cảm biến và các tính năng tùy dòng máy. | Tùy model có camera, Pencil, bàn phím, cổng kết nối và các khả năng khác nhau. | Kiểm tra **capability/availability**, không suy ra từ `userInterfaceIdiom`. |
| **Hiệu năng và năng lượng** | Dải cấu hình và tuổi đời thiết bị rộng. | Cũng có nhiều thế hệ RAM/CPU, không phải thiết bị nào cũng mạnh hơn iPhone mới. | Đo startup, RAM, pin và CPU theo nhóm thiết bị mục tiêu. |
| **Hệ điều hành** | iOS. | iPadOS, với các khả năng windowing theo phiên bản. | Cấu hình deployment target và thử các phiên bản thực tế đang hỗ trợ. |

**Tư duy quan trọng:** `UIDevice.current.userInterfaceIdiom == .pad` có thể hữu ích khi một tính năng thật sự khác theo loại thiết bị, nhưng **không phải phép đo chiều rộng còn trống**. Một cửa sổ iPad hẹp có thể cần layout giống iPhone; iPhone ở orientation khác hoặc khi nội dung Dynamic Type rất lớn cũng cần bố trí phù hợp.

## 3. Adaptive layout: thiết kế theo cửa sổ, không theo tên thiết bị

### 3.1. Dùng available size và size class đúng vai trò

SwiftUI cung cấp `horizontalSizeClass` và `verticalSizeClass` để mô tả đặc điểm không gian giao diện. Giá trị có thể thay đổi khi orientation hoặc bố cục nhiều cửa sổ thay đổi. UIKit có `UITraitCollection` và Auto Layout để phản ứng với trait cùng kích thước container.

| Tín hiệu | Trả lời câu hỏi nào? | Không nên suy ra |
|---|---|---|
| **`horizontalSizeClass`** | Chiều ngang có tính chất compact hay regular đối với view hiện tại? | Không cho biết chính xác số pixel/point còn trống hoặc model iPad. |
| **`GeometryReader` / kích thước container** | View có bao nhiêu không gian được đề xuất trong bố cục hiện tại? | Không phải cơ chế chọn tỷ lệ cố định theo thiết bị; tránh dùng quá mức gây layout phức tạp. |
| **Auto Layout / safe area** | Các view nên co giãn, né vùng hệ thống ra sao? | Không đảm bảo không bị che khi bàn phím xuất hiện nếu không kiểm tra. |
| **`UIDevice.userInterfaceIdiom`** | Thiết bị thuộc nhóm phone, pad... nào? | Không thể khẳng định cửa sổ luôn toàn màn hình. |
| **Dynamic Type / accessibility** | Văn bản và điều khiển có cần mở rộng để hỗ trợ người dùng? | Không thể chỉ dựa vào một breakpoint layout. |

Ví dụ SwiftUI điều chỉnh layout cho cùng bộ lọc:

~~~swift
import SwiftUI

struct SearchAndFilterView: View {
    @Environment(\.horizontalSizeClass) private var horizontalSizeClass
    @State private var query = ""
    @State private var onlyPending = false

    var body: some View {
        Group {
            if horizontalSizeClass == .compact {
                VStack(alignment: .leading, spacing: 12) {
                    searchField
                    pendingToggle
                }
            } else {
                HStack(spacing: 16) {
                    searchField
                    pendingToggle
                }
            }
        }
        .padding()
    }

    private var searchField: some View {
        TextField("Tìm ghi chú", text: $query)
            .textFieldStyle(.roundedBorder)
    }

    private var pendingToggle: some View {
        Toggle("Chờ đồng bộ", isOn: $onlyPending)
    }
}
~~~

Ví dụ có thể dùng để thảo luận về responsive UI, nhưng **size class không phải thước đo độ rộng tuyệt đối**. Ở bố cục phức tạp, sử dụng `ViewThatFits`, bố cục thích ứng hoặc đo kích thước container khi thật sự cần. Hãy thử khi cửa sổ được kéo nhỏ, không chỉ thử portrait/landscape.

### 3.2. Điều hướng một cột và nhiều cột

Trên iPhone, điều hướng danh sách → chi tiết thường dễ hiểu dưới dạng một luồng. Trên iPad có đủ diện tích, **`NavigationSplitView`** trong SwiftUI hoặc **`UISplitViewController`** trong UIKit có thể hiển thị sidebar/danh sách và chi tiết đồng thời, đồng thời thích ứng khi diện tích thay đổi.

~~~mermaid
flowchart LR
    Data[Kho ghi chú dùng chung] --> Phone[Không gian hẹp: Danh sách → Chi tiết]
    Data --> Tablet[Không gian rộng: Sidebar + Chi tiết]
    Tablet --> Narrow[Cửa sổ iPad hẹp: Co về một cột]
~~~

Đừng nhân đôi trạng thái nghiệp vụ thành một bản cho “iPhone mode” và một bản cho “iPad mode”. Cùng repository/model có thể cấp dữ liệu, còn **presentation** quyết định hiển thị một hay nhiều cột tùy diện tích.

### 3.3. Các điểm cần thử khi thay đổi kích thước

- Nội dung chính có còn xem và thao tác được khi cửa sổ từ rộng thành hẹp không?
- Danh sách đang chọn và nội dung soạn thảo có được giữ khi layout co/mở lại không?
- Nút lưu, lỗi validation, menu và sheet có nằm trong vùng hiển thị, không bị che bởi safe area hoặc bàn phím không?
- Text ở cỡ Dynamic Type lớn, ngôn ngữ dài, RTL và VoiceOver có vẫn sử dụng được không?
- Cửa sổ có thay đổi được trong khi đang upload ảnh/đồng bộ hay không, và các callback có cần dựng lại view?

## 4. Đa nhiệm trên iPad: điều gì thay đổi khi app được dùng trong cửa sổ?

### 4.1. Phân biệt các hình thức đa nhiệm

**Đa nhiệm giao diện** là khả năng để người dùng hiển thị và tương tác với nhiều app hoặc cửa sổ, chia sẻ không gian màn hình. Các cách tổ chức thay đổi theo phiên bản iPadOS và hỗ trợ của thiết bị:

- **Full-screen:** một cửa sổ ứng dụng dùng diện tích hiển thị chính.
- **Side-by-side / Split View trong các phiên bản hỗ trợ:** các ứng dụng/cửa sổ dùng không gian cạnh nhau.
- **Slide Over:** cửa sổ nổi theo cơ chế được phiên bản iPadOS hỗ trợ; **iPadOS 26.2 trở lên** có cách đặt một cửa sổ vào chế độ này theo tài liệu Apple.
- **Stage Manager:** nhóm và sắp xếp cửa sổ trên các iPad/phiên bản tương thích.
- **Windowed Apps từ iPadOS 26:** cách quản lý cửa sổ cho phép di chuyển, thay đổi kích thước và sắp xếp, không chỉ chia màn hình theo tỷ lệ định sẵn.
- **Màn hình ngoài:** trên một số iPad tương thích, người dùng có thể mở các cửa sổ tương tác trên màn hình mở rộng, với bố cục và kích thước độc lập.
- **Picture in Picture:** dùng cho nội dung phù hợp như video; đây không phải cơ chế thay thế một cửa sổ chỉnh sửa ghi chú đa năng.

**Lưu ý phiên bản:** iPadOS 26 giới thiệu hệ thống windowing mới, thay đổi đáng kể cách người dùng di chuyển và thay đổi kích thước cửa sổ. Hướng dẫn Apple cho iPadOS 26.2 có Slide Over theo cơ chế mới; các bản iPadOS mới hơn tiếp tục cập nhật giao diện và yêu cầu tương thích. Vì thế, **không hard-code giả định “iPad luôn là full-screen hoặc đúng tỷ lệ Split View cũ”**. Kiểm thử trên những phiên bản thực sự nằm trong deployment/support matrix của sản phẩm.

### 4.2. Cửa sổ có thể đổi kích thước ngay khi đang chạy

Giả sử người dùng viết ghi chú ở cửa sổ rộng, rồi thu cửa sổ lại để xem ứng dụng lịch. Nếu ứng dụng đặt chiều rộng của editor bằng chiều rộng màn hình vật lý, bàn phím, thanh công cụ và nút “Lưu” dễ bị che. Nếu ứng dụng dựa trên kích thước của **container/scene** và bố cục thích ứng, cửa sổ thay đổi mà không phá nội dung đang nhập.

**Không lưu “độ rộng cột cố định theo model iPad” như một quy tắc cứng.** Có thể cho người dùng điều chỉnh vùng hiển thị, nhưng cần có cận hợp lý, xử lý cỡ chữ lớn và hỗ trợ chuyển lại bố cục mặc định.

### 4.3. Nhiều cửa sổ của cùng một ứng dụng

Một người dùng iPad có thể mở hai cửa sổ Sổ tay công việc: cửa sổ A xem ghi chú dự án, cửa sổ B xem ghi chú cá nhân. Đây là tình huống **hai giao diện với trạng thái điều hướng khác nhau nhưng cùng nguồn dữ liệu**.

| Trạng thái | Nên thuộc về ai? | Ví dụ |
|---|---|---|
| **Toàn ứng dụng / dữ liệu bền vững** | Repository/database, dịch vụ đồng bộ dùng chung. | Danh sách ghi chú, phiên bản nội dung đã lưu, cờ pendingSync. |
| **Từng cửa sổ (scene-local)** | Scene/View hierarchy/state holder riêng. | ID ghi chú đang chọn, bộ lọc, tab, vị trí cuộn, màn hình điều hướng. |
| **Từng thao tác đang nhập** | Editor state của cửa sổ hoặc draft bền vững có định danh rõ. | Văn bản chưa lưu, vị trí con trỏ, tiến trình chỉnh sửa. |
| **Tài khoản/phiên** | Lớp quản lý phiên dùng chung, bảo vệ phù hợp. | Người dùng hiện tại, quyền truy cập, thông tin đăng nhập. |
| **Tác vụ nền** | Job/scheduler hoặc repository có lưu trạng thái. | Hàng đợi sync, retry, kết quả từ server. |

Một biến singleton `currentNoteId` dùng chung cho mọi cửa sổ là dấu hiệu thiết kế sai: chọn ghi chú trong cửa sổ A có thể bất ngờ chuyển cửa sổ B sang cùng ghi chú. **Dữ liệu nghiệp vụ có thể được chia sẻ, nhưng selection/navigation thường không được chia sẻ một cách ngầm định.**

## 5. Scene-based lifecycle: nền tảng của ứng dụng nhiều cửa sổ

### 5.1. App, scene và window không phải một thứ

- **App/process:** tiến trình ứng dụng có thể chứa các dịch vụ dùng chung. Hệ điều hành có thể đình chỉ/kết thúc tiến trình khi cần.
- **Scene:** một phiên giao diện có vòng đời và ngữ cảnh riêng, gắn với việc hiển thị nội dung cho người dùng.
- **Window:** bề mặt chứa UI do scene quản lý; trên iPad có thể có nhiều window scene của cùng app.
- **View/ViewController:** các thành phần nằm trong một cửa sổ; việc một view bị tạo lại không có nghĩa dữ liệu nghiệp vụ phải bị xóa.

Trong SwiftUI, `App` khai báo một hoặc nhiều `Scene`, thường bằng `WindowGroup`. Với UIKit, `UIWindowScene`, cấu hình scene trong Info.plist và (khi áp dụng) `SceneDelegate` giúp quản lý các phiên UI.

~~~mermaid
flowchart TD
    Process[Tiến trình Sổ tay] --> Repo[Shared repository / dữ liệu]
    Process --> A[Scene A - Window A]
    Process --> B[Scene B - Window B]
    A --> AState[Selection A / Editor A]
    B --> BState[Selection B / Editor B]
    AState --> Repo
    BState --> Repo
~~~

**Hỗ trợ scene lifecycle** và **cho phép mở nhiều cửa sổ** là hai quyết định khác nhau. Hướng dẫn chuyển đổi UIKit của Apple nêu yêu cầu dùng scene lifecycle cho các bản OS mới; app có thể dùng scene lifecycle mà không nhất thiết cho phép tạo nhiều cửa sổ. Khi sản phẩm hỗ trợ multiwindow trên iPadOS, cần cấu hình và kiểm thử riêng.

### 5.2. SwiftUI WindowGroup với state riêng từng cửa sổ

Ví dụ tự chứa mô tả **bản trình diễn UI**, chưa kết nối repository thật:

~~~swift
import SwiftUI

struct NotePreview: Identifiable, Hashable {
    let id: UUID
    let title: String
}

struct NotesWorkspace: View {
    @State private var selectedID: UUID?

    private let notes = [
        NotePreview(id: UUID(uuidString: "00000000-0000-0000-0000-000000000001")!,
                    title: "Công việc"),
        NotePreview(id: UUID(uuidString: "00000000-0000-0000-0000-000000000002")!,
                    title: "Cá nhân")
    ]

    var body: some View {
        NavigationSplitView {
            List(notes, selection: $selectedID) { note in
                Text(note.title)
                    .tag(note.id)
            }
            .navigationTitle("Ghi chú")
        } detail: {
            if let item = notes.first(where: { $0.id == selectedID }) {
                Text("Đang xem: \(item.title)")
            } else {
                Text("Chọn một ghi chú")
            }
        }
    }
}

@main
struct OfflineNotesApp: App {
    var body: some Scene {
        WindowGroup(id: "notes") {
            NotesWorkspace()
        }
    }
}
~~~

**Giải thích:** mỗi cửa sổ có một cây view và state `selectedID` riêng nếu state được tạo trong hierarchy của scene. Các giá trị UUID trong ví dụ chỉ để demo; ở ứng dụng thật, danh sách ghi chú phải được lấy từ repository/database, không tạo mới ngẫu nhiên khi view render. `NavigationSplitView` thích ứng khi không gian hẹp, nhưng người dùng và nội dung có thể cần bố cục khác tùy UX.

Để **cho phép nhiều cửa sổ đồng thời trên iPadOS**, cần kiểm tra cấu hình Info.plist chứa khóa `UIApplicationSceneManifest` với `UIApplicationSupportsMultipleScenes = true` và khả năng/phiên bản hệ điều hành. `WindowGroup` đơn lẻ **không đủ để suy ra** mọi iPhone/iPad đều cho mở một cửa sổ thứ hai. Trong ứng dụng có yêu cầu mở cửa sổ chủ động, dùng API `openWindow` theo cấu hình scene, chỉ khi nền tảng báo hỗ trợ.

### 5.3. Chỉ cho mở thêm cửa sổ khi thực sự được hỗ trợ

Ví dụ trong SwiftUI:

~~~swift
struct OpenNotesWindowButton: View {
    @Environment(\.supportsMultipleWindows) private var supportsMultipleWindows
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Button("Mở cửa sổ ghi chú mới") {
            openWindow(id: "notes")
        }
        .disabled(!supportsMultipleWindows)
    }
}
~~~

Giá trị `supportsMultipleWindows` phụ thuộc platform **và cấu hình ứng dụng**. Trong app SwiftUI trên iPadOS, cần bật hỗ trợ multiple scenes như đã nêu. Nếu giá trị là false, nút bị vô hiệu hóa; không cố gọi API để “bắt buộc” mở cửa sổ. Khi muốn **mỗi document mở đúng một cửa sổ theo ID**, cần thiết kế scene identity/khóa document phù hợp, không chỉ mở hai cửa sổ rồi dùng biến singleton chọn nội dung.

### 5.4. UIKit và việc chuyển đổi ứng dụng cũ

Ứng dụng UIKit kế thừa có thể từng đặt toàn bộ UI setup và xử lý background/foreground trong `AppDelegate`. Khi dùng scene lifecycle, các sự kiện liên quan đến từng UI window cần được quản lý theo scene, ví dụ `scene(_:willConnectTo:options:)` và các callback scene phù hợp. Không tự giả định “chỉ một connected scene” hoặc chọn đại scene đầu tiên để hiện alert.

Theo hướng dẫn Apple cho các bản OS mới sau iOS/iPadOS 26, việc hỗ trợ scene lifecycle trở nên quan trọng đối với khả năng chạy app; **bắt buộc dùng scene lifecycle không đồng nghĩa bắt buộc bật nhiều cửa sổ**. Với dự án UIKit cũ, cần đọc tài liệu chuyển đổi và thử trên iPhone/iPad theo deployment target thực tế trước khi phát hành.

## 6. Scene phase, vòng đời tiến trình và công việc chạy nền

### 6.1. Các trạng thái scene

Trong SwiftUI, `@Environment(\.scenePhase)` cung cấp trạng thái hoạt động của scene. Các trạng thái phổ biến:

| Trạng thái | Ý nghĩa | Hành động ứng dụng nên cân nhắc |
|---|---|---|
| **`.active`** | Scene đang ở foreground và có thể tương tác. | Tiếp tục UI task cần thiết, làm mới dữ liệu nếu phù hợp. |
| **`.inactive`** | Scene ở foreground nhưng tạm thời không nhận tương tác như bình thường. | Tạm dừng thao tác UI tốn tài nguyên, timer/preview không cần thiết. |
| **`.background`** | Scene không còn hiển thị/hoạt động ở foreground. | Lưu trạng thái cần thiết, đóng tài nguyên không dùng, không trông chờ có thời gian chạy vô hạn. |

Đọc `scenePhase` trong một **View** cho biết scene chứa view đó; đọc tại mức **App** có thể phản ánh trạng thái tổng hợp của nhiều scene. Với ứng dụng nhiều cửa sổ, một scene có thể inactive/background trong khi scene khác vẫn hoạt động. Vì vậy một cửa sổ ngừng hoạt động **không đồng nghĩa toàn bộ process đã kết thúc hoặc mọi luồng trong app cần bị tắt**.

~~~swift
import SwiftUI

struct SceneAwareView: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var isPreviewRunning = false

    var body: some View {
        Text(isPreviewRunning ? "Đang xem trước" : "Tạm dừng xem trước")
            .onChange(of: scenePhase) { _, newPhase in
                isPreviewRunning = (newPhase == .active)
            }
    }
}
~~~

Đây chỉ là ví dụ điều khiển **trạng thái preview thuộc UI**; nếu ứng dụng thật mở camera, microphone hoặc tài nguyên khác, phải chủ động dừng/hủy API tương ứng và xin permission phù hợp. Cú pháp `onChange` có hai tham số minh họa API SwiftUI trên các bản OS hỗ trợ; với deployment target cũ cần chọn overload tương thích.

### 6.2. Không đồng nhất multiwindow với chạy nền liên tục

Một app có hai cửa sổ cạnh nhau có thể đang hiển thị nhiều UI; đây là **đa nhiệm giao diện**. Khi app rời foreground hoặc bị hệ điều hành đình chỉ, việc tiếp tục mạng/tính toán dài hạn lại là **background execution** với điều kiện riêng. Một scene active không cấp “quyền chạy vô hạn” cho toàn app; một scene background cũng không bảo đảm sẽ có callback cuối để lưu toàn bộ dữ liệu.

Nguyên tắc thực hành:

- **Lưu sớm** nội dung quan trọng theo chiến lược có kiểm soát (autosave/debounce/transaction) thay vì đợi sự kiện background duy nhất.
- Ghi trạng thái đồng bộ và dữ liệu cần thực hiện xuống **lưu trữ bền vững**; không chỉ giữ trong `@State`, một view model hoặc singleton.
- Hủy/pause tác vụ gắn với scene đã hết phạm vi, nhưng không hủy tùy tiện một nghiệp vụ toàn ứng dụng mà scene khác đang dùng.
- Tác vụ nền dài hạn cần chọn đúng API theo loại công việc và giới hạn OS, không tạo vòng lặp vô hạn sau khi view đóng.

### 6.3. Các lựa chọn background processing

| Nhu cầu | Cơ chế cân nhắc | Giới hạn quan trọng |
|---|---|---|
| Lưu nhỏ trước khi app rời foreground. | Autosave liên tục, lưu vào database, thời gian nền hữu hạn nếu phù hợp. | Có thể không nhận cơ hội cleanup khi hệ thống kết thúc đột ngột. |
| Làm mới nội dung theo cơ hội hệ thống. | `BGAppRefreshTask` / background refresh phù hợp. | Hệ điều hành quyết định lúc chạy; không định kỳ chính xác. |
| Bảo trì/xử lý có thể trì hoãn, có điều kiện tài nguyên. | `BGProcessingTask` và cấu hình được hỗ trợ. | Thời điểm thực thi phụ thuộc hệ thống; có expiration/cancellation. |
| Tải/upload tệp có thể tiếp tục theo cơ chế OS. | `URLSession` với cấu hình background thích hợp. | Không tương đương request network thường và không tự xử lý nghiệp vụ retry/xung đột. |
| Hoạt động nền thuộc nhóm đặc biệt (audio, vị trí...). | Background mode và API đúng mục đích được OS cho phép. | Phải đáp ứng điều kiện/capability và chính sách Apple; không dùng để chạy tùy ý. |
| Công việc mới hơn được OS hỗ trợ trên phiên bản mục tiêu. | API BackgroundTasks phù hợp theo availability. | Không giả định mọi phiên bản iOS/iPadOS đều hỗ trợ giống nhau. |

**Không cam kết “đồng bộ đúng 02:00 mỗi ngày” bằng `BGTaskScheduler`**. iOS/iPadOS tối ưu pin và tài nguyên, nên lịch chạy có thể muộn hoặc không diễn ra trong một khoảng người viết code dự đoán. Muốn dữ liệu người dùng có trải nghiệm tốt, hãy kết hợp lưu offline, trigger khi app mở, retry/idempotency và backend phù hợp.

## 7. Hai cửa sổ cùng chỉnh sửa một ghi chú: bài toán đồng thời

### 7.1. Tình huống xảy ra như thế nào?

Một người dùng iPad mở cùng ghi chú `N-42` ở hai cửa sổ:

1. Cửa sổ A tải nội dung revision `7` và bắt đầu sửa.
2. Cửa sổ B cũng tải revision `7`, sửa và lưu thành revision `8`.
3. Cửa sổ A bấm Lưu sau đó, vẫn dựa trên revision `7`.

Nếu repository dùng chiến lược **ghi đè không kiểm tra phiên bản**, nội dung vừa lưu ở B có thể biến mất. Kể cả dùng SwiftUI và SwiftData/Core Data đúng API, ứng dụng vẫn cần **quy tắc xử lý chỉnh sửa đồng thời phù hợp nghiệp vụ**; công cụ lưu trữ không tự quyết định người dùng muốn gộp hai đoạn văn bản thế nào.

~~~mermaid
sequenceDiagram
    participant A as Cửa sổ A
    participant R as Repository / DB
    participant B as Cửa sổ B
    A->>R: Đọc N-42, revision 7
    B->>R: Đọc N-42, revision 7
    B->>R: Lưu với expectedRevision = 7
    R-->>B: Thành công, revision 8
    A->>R: Lưu với expectedRevision = 7
    R-->>A: Conflict: hiện tại revision 8
    A-->>A: Giữ bản nháp, yêu cầu gộp/tải lại
~~~

**Optimistic concurrency control** là một lựa chọn hữu ích: chỉ ghi khi revision hiện hành bằng revision mà cửa sổ đã đọc. Nếu khác, trả kết quả conflict thay vì âm thầm ghi đè. Phép so sánh và ghi phiên bản phải nằm **trong một transaction hoặc thao tác nguyên tử tương ứng**, không phải “đọc revision, chờ một lúc rồi ghi” ở hai bước độc lập.

### 7.2. Minh họa kiểu dữ liệu và kết quả lưu

~~~swift
import Foundation

struct NoteRecord: Identifiable, Sendable {
    let id: UUID
    var text: String
    var revision: Int
}

struct NoteDraft: Sendable {
    let id: UUID
    let expectedRevision: Int
    let proposedText: String
}

enum SaveOutcome: Sendable {
    case saved(newRevision: Int)
    case conflict(current: NoteRecord)
    case notFound
}

actor InMemoryNotesStore {
    private var notes: [UUID: NoteRecord] = [:]

    func seed(_ note: NoteRecord) {
        notes[note.id] = note
    }

    func save(_ draft: NoteDraft) -> SaveOutcome {
        guard var current = notes[draft.id] else {
            return .notFound
        }
        guard current.revision == draft.expectedRevision else {
            return .conflict(current: current)
        }
        current.text = draft.proposedText
        current.revision += 1
        notes[draft.id] = current
        return .saved(newRevision: current.revision)
    }
}
~~~

Đây là **mô phỏng lưu trữ trong bộ nhớ** nhằm giải thích revision. `actor` giúp cô lập dictionary khỏi các truy cập đồng thời thông qua actor trong tiến trình này; **không tạo persistence qua app bị kết thúc, không thay thế transaction ở database và không giải quyết xung đột với máy chủ/thiết bị khác**. Ứng dụng thật nên triển khai repository với SwiftData, Core Data, SQLite hoặc cơ chế lưu trữ phù hợp, cùng thao tác compare-and-save nguyên tử theo khả năng công nghệ.

### 7.3. Xử lý xung đột theo nghiệp vụ

Khi phát hiện conflict, có một số lựa chọn tùy sản phẩm:

- **Hiển thị hai phiên bản để người dùng chọn hoặc gộp** khi nội dung là văn bản quan trọng.
- **Gộp tự động các trường độc lập** nếu quy tắc nghiệp vụ chứng minh an toàn.
- **Chấp nhận last-write-wins có thông báo** chỉ khi mất nội dung không gây hậu quả và chính sách sản phẩm đã xác định rõ.
- **Lưu bản nháp xung đột riêng** để không làm mất phần nhập của cửa sổ A trong lúc người dùng quyết định.

Khi sync lên server, revision cục bộ chưa đủ: cần phân biệt **phiên bản server**, **phiên bản bản ghi trên thiết bị** và **trạng thái đang chờ đồng bộ**. Cơ chế idempotency/retry và chính sách merge giữa thiết bị phải được thiết kế riêng.

## 8. Lưu và khôi phục state theo phạm vi hợp lý

### 8.1. Chọn nơi lưu theo thời gian sống của dữ liệu

| Loại dữ liệu | Ví dụ | Nơi phù hợp | Không phù hợp |
|---|---|---|---|
| **Trạng thái UI tạm thời** | Mở popover, đang hiển thị sidebar hay không. | `@State` hoặc state của view/scene liên quan. | Ghi vào database nghiệp vụ cho mọi lần thay đổi. |
| **Trạng thái điều hướng theo cửa sổ** | Ghi chú đang chọn, filter hiện tại. | State holder per scene; `@SceneStorage` cho các giá trị nhỏ khi phù hợp. | Một singleton `selectedNoteId` dùng chung cho mọi window. |
| **Draft chưa lưu quan trọng** | Văn bản đang nhập trong editor. | Cơ chế autosave/draft bền vững và định danh rõ; scene giữ trạng thái hiển thị. | Chỉ giữ trong `@State` rồi tin callback background sẽ luôn chạy. |
| **Dữ liệu nghiệp vụ đã lưu** | Danh sách ghi chú, ảnh, trạng thái sync. | Repository + database/file storage phù hợp. | Scene storage hoặc Info.plist. |
| **Tùy chọn chung** | Chủ đề sáng/tối, chế độ sắp xếp. | UserDefaults/`@AppStorage` khi dữ liệu phù hợp. | Lẫn với bản nháp đang sửa của từng cửa sổ. |
| **Token đăng nhập** | Refresh token người dùng. | Keychain và chính sách phiên phù hợp. | Route argument, log, `@SceneStorage` hoặc mã nguồn. |

`@SceneStorage` giúp lưu một số trạng thái nhỏ gắn với scene nhưng **không phải database** và không bảo đảm khôi phục mọi nội dung trong mọi tình huống hệ điều hành kết thúc. `@AppStorage` phản ánh cấu hình chung ở mức app, **không phải nơi giữ bí mật**, cũng không phù hợp cho bản nháp dung lượng lớn.

### 8.2. Mỗi cửa sổ có thể đóng độc lập

Khi một scene bị đóng:

- Giải phóng resource/callback thuộc scene đó.
- Hủy những tác vụ chỉ phục vụ việc hiển thị scene đó.
- Giữ công việc nghiệp vụ đã được ghi nhận bền vững theo chính sách.
- Không tự động xóa dữ liệu chung hoặc đăng xuất tài khoản nếu vẫn còn scene khác.
- Lưu state cần khôi phục theo cơ chế thích hợp trước khi có nguy cơ bị đóng, không chỉ khi nhận một callback cuối.

Đối với UIKit, cần quan tâm tới vòng đời `UIWindowScene` và `SceneDelegate`; đối với SwiftUI, dùng `ScenePhase` và state của view/scene phù hợp. Sự khác biệt không nằm ở việc SwiftUI “không có lifecycle”, mà ở API mà framework cung cấp để quan sát vòng đời.

## 9. Nhập liệu và khả năng tiếp cận trên iPad

### 9.1. Touch, pointer, keyboard và Apple Pencil

iPhone và iPad đều hỗ trợ touch, nhưng trên iPad người dùng có thể:

- Sử dụng **bàn phím ngoài** với các phím tắt như tạo ghi chú, lưu, tìm kiếm, chuyển cửa sổ khi hệ thống hỗ trợ.
- Di chuyển bằng **trackpad/chuột**, cần có trạng thái focus, hover/pointer phù hợp và menu chuột phải ở những tương tác hợp lý.
- Viết/vẽ bằng **Apple Pencil** trên mẫu máy tương thích; không nên coi Pencil luôn có sẵn.
- **Kéo-thả** nội dung giữa các view/cửa sổ hoặc ứng dụng khi API và loại dữ liệu hỗ trợ.
- Chạy app ở cửa sổ hẹp, nên không thể giả định bàn phím ngoài đồng nghĩa có một giao diện rộng.

Đối với Sổ tay công việc, một lệnh “Lưu” có thể có nút chạm, bàn phím tắt và menu; chúng nên **gửi cùng một action nghiệp vụ**, không tạo ba implementation lưu trữ khác nhau.

### 9.2. Không áp đặt các tương tác chỉ hoạt động bằng con trỏ

- Mọi thao tác quan trọng vẫn phải có con đường **touch** tiếp cận được.
- Hover có thể bổ sung ngữ cảnh nhưng không thể là phương tiện duy nhất để nhìn thấy nút quan trọng.
- Nút bấm cần kích thước, khoảng cách và mô tả accessibility phù hợp; tránh các mục tiêu chạm quá nhỏ vì muốn nhét nhiều cột.
- Keyboard focus phải theo thứ tự dễ hiểu, đặc biệt khi sidebar ẩn/hiện và sheet mở.
- Với Drag and Drop, cung cấp đường thay thế như nút Đính kèm hoặc menu hành động cho người dùng không kéo-thả được.

### 9.3. Dynamic Type, VoiceOver, Reduce Motion

Trên cả iPhone và iPad, cần hỗ trợ cỡ chữ lớn, VoiceOver, thay đổi độ tương phản, bố cục RTL và Reduce Motion khi thiết kế chuyển động. Một giao diện ba cột có thể phải co về một cột khi Dynamic Type lớn, ngay cả khi cửa sổ vẫn thuộc nhóm regular.

**Đừng chỉ thiết kế cho ảnh chụp iPad nằm ngang đẹp mắt.** Việc có nhiều cửa sổ làm cho trạng thái chật trở thành tình huống sử dụng thông thường.

## 10. Ảnh, quyền truy cập và khả năng thiết bị

### 10.1. Chọn ảnh không đồng nghĩa phải xin toàn bộ thư viện

Với chức năng chọn một ảnh đính kèm, ưu tiên xem xét **Photos picker / `PhotosPicker`** hoặc API chọn nội dung phù hợp thay vì xin quyền đọc cả thư viện ảnh không cần thiết. Nếu sản phẩm cần chụp ảnh, camera và permission là một đường tích hợp riêng.

Trên iPad, quyền truy cập, URI/file URL, ảnh dung lượng lớn và hành vi người dùng đổi cửa sổ trong lúc xử lý tệp vẫn cần kiểm thử. Các trình chọn ảnh của hệ thống có thể đưa app sang trạng thái inactive; sau khi trở lại, state của editor phải còn đúng.

### 10.2. Không đoán capability chỉ từ loại thiết bị

Tính năng như Apple Pencil, camera depth, multiwindow hay màn hình ngoài phụ thuộc vào **model, phiên bản OS, entitlement và cấu hình app**. Kiểm tra API khả dụng/feature support thay vì mặc định:

- “Mọi iPad đều dùng được Apple Pencil”.
- “Mọi iPad đều mở cửa sổ trên màn hình ngoài”.
- “Mọi iPhone không có bất kỳ nhiều-window API nào”.
- “Có camera thì mọi tính năng camera đều giống nhau”.

Đối với SDK native như Bluetooth, NFC hoặc phụ kiện chuyên dụng, nên có lớp adapter có khả năng báo **supported / unavailable / permission denied**, để UI hiển thị trạng thái hợp lý và unit test được mà không cần thiết bị phần cứng trong mọi bài test.

### 10.3. Quyền cần gắn với hành động người dùng

Chỉ hỏi quyền vào thời điểm phù hợp và cung cấp lý do dễ hiểu. Từ chối quyền phải có luồng tiếp tục dùng app khi có thể, chứ không khóa toàn bộ sản phẩm. Quyền, entitlement và các khai báo riêng trong Info.plist phải khớp với SDK và chức năng thực tế, tránh thêm quyền chỉ vì thư viện được cài đặt.

## 11. Màn hình ngoài và tính năng đa hiển thị

Một số iPad cho phép làm việc với màn hình ngoài theo cơ chế hệ điều hành hỗ trợ, gồm hiển thị phản chiếu hoặc cửa sổ tương tác trên màn hình mở rộng. Ứng dụng có thể có nhiều scene với kích thước, trạng thái và mật độ hiển thị khác nhau.

Các điểm thiết kế:

1. Không dùng kích thước của **UIScreen chính** làm kích thước cố định cho mọi cửa sổ.
2. Để layout dựa trên **container/scene** hiện tại, Auto Layout hoặc SwiftUI layout thích ứng.
3. Nếu hiển thị nội dung khác trên màn hình ngoài, phân biệt **interactive window scene** và scene nội dung hiển thị bổ sung theo API/phiên bản áp dụng.
4. Khi rút cáp hoặc thay đổi chế độ màn hình ngoài, không làm mất bản nháp và không giữ tham chiếu đến màn hình/scene đã biến mất.
5. Kiểm tra keyboard focus, con trỏ, drag-and-drop và di chuyển cửa sổ giữa các màn hình.

**Hành vi của external display có thay đổi theo phiên bản iOS/iPadOS.** Khi dự án cần tùy biến nội dung màn hình ngoài, phải đối chiếu tài liệu `UIWindowScene` và vai trò scene đang áp dụng, thay vì giả định cơ chế của iPadOS cũ sẽ giữ nguyên.

## 12. Kiến trúc tình huống: Sổ tay công việc ngoại tuyến

### 12.1. Phân chia trách nhiệm

| Thành phần | Trách nhiệm | Phạm vi vòng đời |
|---|---|---|
| **Window/Scene UI** | Danh sách, editor, chọn ghi chú, focus, bố cục một/nhiều cột. | Mỗi scene/window. |
| **View model/state holder** | Kết hợp dữ liệu repository thành UI state; nhận event, giữ draft hiển thị. | Theo scene/editor; tránh giữ view controller lâu hơn cần. |
| **Use case** | Validate ghi chú, lưu draft, xử lý revision và yêu cầu đồng bộ. | Không phụ thuộc trực tiếp vào window hay UI toolkit. |
| **Repository** | Nguồn dữ liệu có thẩm quyền; transaction, query, phiên bản, pending sync. | Dùng chung ở tầng dữ liệu, với concurrency rõ. |
| **Local database/file** | Lưu ghi chú, attachment, hàng đợi, trạng thái sync. | Bền vững qua scene và tiến trình theo chính sách ứng dụng. |
| **Sync engine** | Gửi dữ liệu, retry, idempotency và xử lý auth/xung đột. | Không gắn với một scene, có thể dùng công việc nền phù hợp. |
| **OS adapters** | Photos picker, quyền, Keychain, background task, external display khi cần. | Theo API và vòng đời mà OS quy định. |

~~~mermaid
flowchart TB
    A[Window A: ghi chú dự án] --> U[Use cases / contract]
    B[Window B: ghi chú cá nhân] --> U
    U --> R[Repository dùng chung]
    R --> DB[DB + file + revision]
    R --> Q[Hàng đợi pending sync]
    BG[Background task adapter] --> S[Sync use case]
    S --> Q
    S --> API[Backend xác thực]
    API --> S
    S --> DB
    DB -->|Observe cập nhật| A
    DB -->|Observe cập nhật| B
~~~

Sơ đồ cho thấy **hai cửa sổ dùng chung dữ liệu nhưng không dùng chung selection**. Khi cửa sổ A chọn ghi chú khác, cửa sổ B không bị chuyển theo. Khi cùng một ghi chú được lưu, cả hai có thể nhận thông báo dữ liệu mới từ repository; nếu B đang có draft chưa lưu, cần chính sách conflict thay vì cập nhật đè văn bản của B.

### 12.2. Kịch bản chi tiết

**Bước 1 — Trên iPhone:** người dùng nhập ghi chú `N-42`, app ghi nội dung cục bộ và trạng thái `PENDING_SYNC`. Màn hình có bố cục một cột và trạng thái “Đã lưu trên thiết bị”.

**Bước 2 — Trên iPad:** người dùng đăng nhập cùng tài khoản, đồng bộ ghi chú từ server khi mạng cho phép. Người dùng mở hai cửa sổ. Window A lọc theo dự án; Window B xem ghi chú `N-42`.

**Bước 3 — Đổi kích thước:** Window B được thu hẹp khi người dùng mở lịch. Navigation có thể co lại, nhưng ID được chọn và draft đang nhập không được mất.

**Bước 4 — Hai cửa sổ sửa cùng ghi chú:** nếu revision của server/local đã khác, repository trả conflict, giữ bản nháp và hiển thị cách xử lý; không last-write-wins ngầm.

**Bước 5 — App chuyển nền:** state UI thuộc scene có thể thay đổi; dữ liệu quan trọng đã được ghi bền vững. Background sync chỉ diễn ra nếu OS cung cấp cơ hội, phù hợp API và quyền hiện có.

**Bước 6 — Mở lại app:** từng cửa sổ khôi phục selection nếu cơ chế cho phép, đọc lại dữ liệu từ repository; những trạng thái không được khôi phục tự động phải có fallback hợp lý.

### 12.3. Yêu cầu chấp nhận cần kiểm chứng

- Không mất ghi chú khi xoay máy, co cửa sổ, chuyển app, đóng một cửa sổ hoặc app bị hệ điều hành kết thúc sau khi dữ liệu đã được xác nhận lưu.
- Hai cửa sổ không tự thay đổi selection của nhau.
- Xung đột khi sửa cùng bản ghi được phát hiện theo policy; không mất draft quan trọng.
- “Đã lưu cục bộ” và “Đã đồng bộ server” là hai trạng thái tách biệt.
- Tác vụ nền có thể bị trì hoãn, retry có kiểm soát, server xử lý request trùng.
- Quyền ảnh hoặc khả năng phần cứng không khả dụng được phản ánh trong UI thay vì crash.

## 13. Ma trận kiểm thử iPhone/iPad và đa nhiệm

**Không cần thử mọi kết hợp theo tích Descartes**, nhưng phải chọn các ca đại diện theo yêu cầu đã cam kết và rủi ro của sản phẩm.

| Nhóm thử nghiệm | Ca tối thiểu đề xuất | Lỗi cần phát hiện |
|---|---|---|
| **iPhone layout** | Thiết bị màn hình nhỏ/lớn; portrait/landscape khi app hỗ trợ; bàn phím ảo. | Nút bị che, danh sách không cuộn, nhập liệu bị mất. |
| **iPad layout** | Full screen, cửa sổ rộng/hẹp, đổi kích thước liên tục, portrait/landscape. | Hard-code chiều rộng, mất selection, sheet vượt cửa sổ. |
| **iPad multitasking** | Windowed Apps/Stage Manager/side-by-side hoặc Slide Over theo OS/thiết bị hỗ trợ. | Tương tác cửa sổ đè nhau, trạng thái layout sai, focus nhầm. |
| **Multiwindow cùng app** | Mở hai cửa sổ, chọn ghi chú khác nhau, đóng một cửa sổ. | Singleton UI state, đăng xuất/xóa cache khi đóng một scene. |
| **Chỉnh sửa đồng thời** | Hai cửa sổ sửa cùng ID; lưu theo thứ tự đảo ngược. | Ghi đè bản nháp, transaction/revision sai. |
| **Lifecycle** | Active → inactive/background → active; hệ thống kết thúc tiến trình; mở lại. | Mất nội dung đã lưu, callback tới scene đã hủy, task rò rỉ. |
| **Offline/sync** | Mất mạng, mạng trở lại, token hết hạn, retry và server phản hồi chậm. | Nhân đôi dữ liệu, báo đồng bộ sai, vòng retry vô hạn. |
| **Input** | Touch, bàn phím ngoài, pointer, Pencil nếu hỗ trợ, VoiceOver. | Không focus được, hành động chỉ có hover, shortcut sai. |
| **Accessibility** | Dynamic Type lớn, VoiceOver, giảm chuyển động, RTL khi ứng dụng có hỗ trợ. | Text tràn, nút khó chạm, thứ tự điều hướng không hợp lý. |
| **External display** | Kết nối/ngắt màn hình, di chuyển window nếu thiết bị hỗ trợ. | Tính nhầm kích thước, mất scene, pointer focus sai. |
| **Quyền/SDK** | Chọn ảnh, từ chối, hủy, quay lại; kiểm tra capability thực. | Rò quyền, mất URI/attachment, crash trên model thiếu chức năng. |
| **OS & deployment** | Bản OS thấp nhất cam kết, các phiên bản iPadOS có windowing khác nhau, bản OS đang phát hành. | API không available, layout hoặc scene lifecycle thay đổi. |

### 13.1. Tự động hóa phần nào?

- **Unit test:** use case, kiểm tra revision, merge chính sách, trạng thái pending, xử lý lỗi mạng/token và state holder của từng scene.
- **Integration test:** database transaction/migration, đồng bộ, mapping file/attachment, repo cung cấp thay đổi cho nhiều observer.
- **UI test XCTest/XCUITest:** mở màn hình, thay cỡ cửa sổ khi công cụ hỗ trợ, điều hướng, bàn phím, quyền, nhập liệu và một số thao tác đa nhiệm.
- **Thử thủ công trên thiết bị:** Stage Manager, màn hình ngoài, camera/Pencil, hành vi hệ thống thật khi rời app, pin và chính sách nền.
- **Bản phát hành:** kiểm tra deployment target, availability guard, Info.plist scene support, quyền, entitlement, privacy và ký ứng dụng.

Không kết luận “đã hỗ trợ iPad” chỉ vì giao diện iPhone phóng to chạy được trên simulator. Và không kết luận “đa nhiệm ổn định” chỉ vì app vẫn mở được hai cửa sổ trong một lần thử.

## 14. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Dựa vào `.pad` để luôn hiển thị ba cột cố định. | Cửa sổ iPad hẹp bị tràn. | Dùng available size, size class và bố cục co giãn. |
| Dùng kích thước màn hình vật lý thay kích thước scene. | Lỗi trên cửa sổ nổi/màn hình ngoài. | Đo container và xử lý thay đổi kích thước runtime. |
| Coi đa nhiệm là tính năng dành riêng cho background execution. | Tác vụ mạng bị dừng hoặc UI giữ dữ liệu sai. | Tách scene lifecycle với BackgroundTasks và persistence. |
| Một singleton lưu `selectedNoteId` cho mọi cửa sổ. | Chọn ở A làm B nhảy sang cùng ghi chú. | Đặt selection ở state per scene. |
| Chỉ lưu draft ở `@State` rồi đợi background callback. | Mất dữ liệu khi app bị kết thúc đột ngột. | Autosave/draft bền vững theo nhu cầu; khôi phục từ repository. |
| Cho hai editor ghi đè nhau không kiểm tra revision. | Mất cập nhật và khó tái hiện lỗi. | Transaction/optimistic concurrency và xử lý conflict. |
| Dùng `@SceneStorage` như cơ sở dữ liệu. | Khôi phục thiếu, không có migration/transaction nghiệp vụ. | Database/file storage cho dữ liệu cần lưu lâu dài. |
| Dùng `BGTaskScheduler` như cron chính xác. | Không đáp ứng yêu cầu thời gian, lặp lỗi nền. | Chọn background strategy được OS hỗ trợ, có retry/fallback. |
| Coi mỗi iPad đều có Stage Manager/Pencil/màn hình ngoài. | Crash, UI bị khóa tính năng hoặc trải nghiệm kém. | Kiểm tra device capability và OS availability. |
| Giả định scene lifecycle = tự động bật multiwindow. | Nút mở cửa sổ không hoạt động. | Cấu hình multiple scenes, kiểm tra `supportsMultipleWindows`. |
| Coi iPadOS 26+ vẫn có cấu trúc đa nhiệm y hệt các bản cũ. | Bỏ sót hệ thống windowing thay đổi và yêu cầu resize. | Thử trên các phiên bản hỗ trợ, đọc hướng dẫn Apple hiện hành. |
| Không thử bàn phím, VoiceOver và cỡ chữ lớn. | Giao diện ba cột đẹp nhưng khó sử dụng. | Thiết kế với Dynamic Type, focus và đường thao tác thay thế. |

## 15. Checklist thiết kế trước khi phát hành

- [ ] UI hoạt động ở không gian **cửa sổ thực** trên iPhone/iPad, không cố định theo model.
- [ ] Khi thu hẹp iPad window, điều hướng và nội dung co lại mà không mất selection/draft.
- [ ] Safe area, bàn phím, Dynamic Type, accessibility và RTL đã được thử theo phạm vi hỗ trợ.
- [ ] Có chiến lược rõ ràng cho **scene-based lifecycle**, không phụ thuộc một AppDelegate toàn cục để quản lý mọi cửa sổ.
- [ ] Nếu sản phẩm cần multiwindow, đã bật cấu hình multiple scenes và kiểm tra capability khi mở cửa sổ.
- [ ] Mỗi scene giữ state điều hướng và editor cục bộ; dữ liệu nghiệp vụ có source of truth rõ.
- [ ] Có quy tắc xử lý hai cửa sổ cùng sửa một ghi chú; phép cập nhật revision là nguyên tử.
- [ ] Dữ liệu đã lưu và hàng đợi sync tồn tại qua việc app bị kết thúc theo chính sách.
- [ ] Lưu cục bộ và đồng bộ máy chủ được biểu diễn tách biệt trong UI.
- [ ] Các tác vụ nền tuân theo API, điều kiện, timeout/expiration, retry và giới hạn OS.
- [ ] Không đưa token đặc quyền vào app; token người dùng có vòng đời và nơi lưu thích hợp.
- [ ] Quyền ảnh/camera, capability Pencil/keyboard/màn hình ngoài được kiểm tra theo model/OS.
- [ ] Không giữ tham chiếu tới window/view controller đã đóng hoặc chạy công việc UI của scene đã hủy.
- [ ] Có kiểm thử trên cả iPhone, iPad, phiên bản OS thấp nhất hỗ trợ và iPadOS windowing tương ứng.
- [ ] Xcode project, Info.plist, entitlement, privacy và kiểm tra bản release đã được rà soát.

## 16. Câu hỏi vận dụng

**Câu 1.** Một ứng dụng nhận diện `UIDevice.current.userInterfaceIdiom == .pad` và cố định sidebar rộng 420 point. Người dùng mở cửa sổ iPad hẹp. Vấn đề gì xảy ra? Nên dựa vào tín hiệu nào thay thế?

**Câu 2.** Hai cửa sổ cùng mở ghi chú `N-42`, cửa sổ B đã lưu revision `8` nhưng A vẫn gửi dữ liệu dựa trên revision `7`. Cách xử lý an toàn hơn ghi đè trực tiếp là gì?

**Câu 3.** Vì sao `WindowGroup` và `@State` không tự đảm bảo mọi iPad đều có thể mở nhiều cửa sổ, cũng không bảo đảm dữ liệu ghi chú tồn tại khi process bị kết thúc?

**Câu 4.** Một scene trên iPad chuyển sang `.inactive` trong khi scene khác của cùng app còn `.active`. Có nên hiểu toàn bộ ứng dụng đã ngừng hoạt động? Cần phân biệt vòng đời nào?

**Câu 5.** Ứng dụng chỉ lưu ghi chú lúc nhận `scenePhase == .background`. Người dùng mất bản nháp sau khi hệ thống kết thúc tiến trình. Vì sao chiến lược này yếu?

**Câu 6.** Nhóm hứa background sync trên iPhone và iPad sẽ chạy chính xác lúc 02:00 mỗi ngày. Điểm sai về giới hạn OS và hướng thiết kế phù hợp hơn là gì?

**Câu 7.** Một app iPad cần chọn ảnh có sẵn và hỗ trợ bút vẽ khi có Pencil. Có thể mặc định xin toàn bộ quyền ảnh và mở giao diện Pencil trên mọi iPad không?

**Câu 8.** Ứng dụng chạy tốt trên iPad full-screen, nhưng khi dùng Windowed Apps hoặc Stage Manager, sheet bị che và nút Lưu biến mất. Bạn sẽ bổ sung những phép thử nào?

### Gợi ý tự đối chiếu

1. Cửa sổ có thể nhỏ hơn layout cố định nên UI tràn; dùng **available width/height, size class, Auto Layout/SwiftUI adaptive layout**, đồng thời test thay đổi runtime.
2. Dùng **expected revision + compare-and-save nguyên tử**; nếu mismatch, giữ draft, trả conflict và áp dụng chính sách merge/giải quyết xung đột.
3. Multiwindow phụ thuộc nền tảng và cấu hình `UIApplicationSupportsMultipleScenes`; `@State` là state giao diện chứ không phải lưu trữ bền vững. Dùng repository/database cho dữ liệu đã lưu.
4. Không. Cần phân biệt **scene riêng lẻ** với trạng thái tổng hợp của app/process; không hủy dịch vụ chung chỉ vì một scene inactive.
5. Không phải lúc nào cũng nhận callback đủ sớm hoặc có thời gian lưu. Cần autosave/transaction và draft bền vững theo chính sách.
6. BGTaskScheduler chịu quyết định thời điểm của hệ điều hành. Thiết kế với tác vụ có thể trì hoãn, lưu pending, retry/idempotency và cơ chế fallback lúc app được mở.
7. Không. Cân nhắc Photos picker để chọn ảnh theo phạm vi người dùng chọn; Pencil phụ thuộc model/capability. Có UI thay thế và permission phù hợp.
8. Thử full-screen → cửa sổ hẹp, đổi kích thước khi đang nhập, safe area/bàn phím, Dynamic Type, cảnh nhiều cửa sổ và các chế độ iPadOS theo OS mục tiêu.

## 17. Nguồn tham khảo kỹ thuật

- [Apple Developer — Interface fundamentals](https://developer.apple.com/documentation/technologyoverviews/interface-fundamentals)
- [Apple Developer — SwiftUI Scenes](https://developer.apple.com/documentation/swiftui/scene)
- [Apple Developer — SwiftUI WindowGroup](https://developer.apple.com/documentation/swiftui/windowgroup)
- [Apple Developer — supportsMultipleWindows](https://developer.apple.com/documentation/swiftui/environmentvalues/supportsmultiplewindows)
- [Apple Developer — SwiftUI ScenePhase](https://developer.apple.com/documentation/swiftui/scenephase)
- [Apple Developer — horizontalSizeClass](https://developer.apple.com/documentation/swiftui/environmentvalues/horizontalsizeclass)
- [Apple Developer — Supporting multiple windows on iPad](https://developer.apple.com/documentation/uikit/supporting-multiple-windows-on-ipad)
- [Apple Developer — Transitioning to the UIKit scene-based life cycle](https://developer.apple.com/documentation/uikit/transitioning-to-the-uikit-scene-based-life-cycle)
- [Apple Developer — Presenting content on a connected display](https://developer.apple.com/documentation/uikit/presenting-content-on-a-connected-display)
- [Apple Developer — Background Tasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — Choosing background strategies for your app](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app)
- [Apple Developer — Elevate the design of your iPad app (WWDC25)](https://developer.apple.com/videos/play/wwdc2025/208/)
- [Apple Support — Multitask on iPad with iPadOS 26](https://support.apple.com/en-us/125309)
- [Apple Support — Work with multiple windows at the same time on iPad](https://support.apple.com/guide/ipad/work-with-multiple-windows-at-the-same-time-ipad08c9970c/ipados)

**Ghi chú về phiên bản:** chế độ cửa sổ và giao diện đa nhiệm của iPadOS thay đổi theo các bản phát hành, đặc biệt từ iPadOS 26; các API SwiftUI/UIKit cũng có mức availability khác nhau. Khi đưa nội dung thành mã sản phẩm, phải kiểm tra deployment target, tài liệu Apple cho phiên bản đang hỗ trợ và thử thực tế trên thiết bị. Các đoạn Swift trong bài minh họa trách nhiệm kiến trúc; ví dụ chưa chứa toàn bộ dependency, migration, UI test hoặc các chính sách bảo mật cần thiết cho ứng dụng production.

**Kết luận:** khác biệt đáng kể giữa iPhone và iPad nằm ở **không gian hiển thị đang có, cách nhập liệu và quản lý nhiều cửa sổ**, không chỉ đường chéo màn hình. Ứng dụng phải thích ứng theo scene/container, giữ state UI riêng cho từng cửa sổ và dùng nguồn dữ liệu bền vững chung cho nghiệp vụ. **Đa nhiệm cửa sổ không phải quyền chạy nền không giới hạn**: đồng bộ và xử lý lâu dài cần tuân theo cơ chế hệ điều hành. Kiến trúc với ranh giới rõ, xử lý xung đột, khôi phục dữ liệu và kiểm thử đủ chế độ iPhone/iPad sẽ giúp ứng dụng ổn định khi người dùng thay đổi cách làm việc.
