# Xử lý trạng thái active, inactive, background và suspended

> **Chương:** Vòng đời iOS  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên dùng giải pháp đa nền tảng.

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt chính xác **active**, **inactive**, **background**, **suspended** và **not running** trong vòng đời ứng dụng iOS.
2. Giải thích quan hệ giữa **application process**, **scene/window**, **view** và trạng thái vòng đời; nhận biết điểm khác biệt khi iPad hỗ trợ nhiều cửa sổ.
3. Dùng **SwiftUI scenePhase** hoặc **UIKit UISceneDelegate** để phản ứng hợp lý khi app được mở, tạm mất tương tác, vào nền và quay lại foreground.
4. Hiểu tại sao **không có callback đáng tin cậy để thực hiện “công việc cuối cùng” ngay trước khi suspended hoặc process bị giết**.
5. Chọn đúng cách lưu dữ liệu: UI state ngắn hạn, bản nháp bền vững, dữ liệu cần đồng bộ và credential nhạy cảm.
6. Phân biệt **thời gian chạy nền ngắn**, **BGTaskScheduler**, **background URLSession** và các background mode đặc thù; không hứa một tác vụ sẽ chạy đúng giờ.
7. Lập test case trên iOS Simulator và iPhone thật, ghi nhận log, trạng thái lưu dữ liệu và các giới hạn của môi trường thử nghiệm.

## 1. Tình huống thực tế: nhân viên đang sửa phiếu thì có cuộc gọi

Một ứng dụng iPhone dùng để ghi phiếu bảo trì có luồng:

**Danh sách phiếu → Sửa phiếu → Lưu trên thiết bị → Chờ đồng bộ.**

Nhân viên đang nhập ghi chú thì xuất hiện cuộc gọi, khóa màn hình hoặc chuyển sang ứng dụng khác. Sau một khoảng thời gian, iOS có thể đưa ứng dụng vào nền, ngừng cho chạy và thậm chí kết thúc process để thu hồi tài nguyên.

Ứng dụng cần đáp ứng các yêu cầu độc lập:

- **Giao diện:** không tiếp tục hoạt ảnh hoặc xử lý tương tác không cần thiết khi app không active.
- **Dữ liệu:** không mất phiếu đã được xác nhận lưu cục bộ.
- **Đồng bộ:** không báo “Đã gửi máy chủ” khi thực tế chỉ có bản lưu local.
- **Tài nguyên:** không giữ camera, audio, GPS hoặc kết nối theo cách không cần thiết.
- **Quyền riêng tư:** cân nhắc che nội dung nhạy cảm trong ảnh chụp chuyển đổi ứng dụng nếu mô hình rủi ro yêu cầu.
- **Quay lại:** hiển thị trạng thái phù hợp khi app active trở lại, kể cả sau khi process cũ đã không còn.

**Nguyên tắc xuyên suốt:** vòng đời iOS là tín hiệu để **điều phối** giao diện và tài nguyên. Nó không thay thế repository, lưu trữ bền vững, quản lý phiên đăng nhập hoặc cơ chế tác vụ nền của hệ điều hành.

## 2. Mô hình năm trạng thái ở cấp ứng dụng

Trong mô hình giải thích truyền thống, vòng đời ứng dụng iOS có năm trạng thái chính:

| Trạng thái | Ý nghĩa | Có giao diện? | Có được thực thi CPU bình thường? |
|---|---|---|---|
| **Not running** | App chưa khởi chạy hoặc process đã kết thúc | Không có scene app đang chạy | Không |
| **Inactive** | App/scene ở foreground nhưng tạm thời không nhận hoặc chưa sẵn sàng nhận sự kiện tương tác theo cách bình thường | Thường có hoặc đang chuyển trạng thái | Có thể chạy, nhưng nên xử lý gọn |
| **Active** | App/scene đang foreground và có thể nhận tương tác | Có | Có, theo lịch hệ điều hành |
| **Background** | App không còn ở foreground; process có thể đang thực thi phần công việc nền được cho phép | Thường không hiện foreground | **Có thể** chạy trong giới hạn, không mặc định vô hạn |
| **Suspended** | Process đang ở nền và bị hệ điều hành tạm ngừng thực thi | Không tương tác | Không chạy code ứng dụng cho đến khi được tiếp tục hoặc kết thúc |

**Suspended không phải là một giá trị của SwiftUI ScenePhase.** ScenePhase chỉ biểu đạt **active**, **inactive** và **background** cho scene/ngữ cảnh phù hợp. Suspended là trạng thái do hệ điều hành quản lý ở cấp thực thi process; không có **onSuspended()** chuẩn để ứng dụng tranh thủ ghi dữ liệu.

### 2.1. Đường chuyển đổi thường gặp

~~~mermaid
flowchart TD
    N["Not running"] -->|"Người dùng mở app"| I["Inactive / khởi tạo foreground"]
    I -->|"Sẵn sàng tương tác"| A["Active"]
    A -->|"Gián đoạn tạm thời"| I
    I -->|"Gián đoạn kết thúc"| A
    I -->|"Rời foreground"| B["Background"]
    B -->|"iOS tạm dừng thực thi"| S["Suspended"]
    S -->|"Được mở lại, process còn sống"| B
    B -->|"Quay lại foreground"| I
    S -. "Hệ thống thu hồi process" .-> N
    B -. "Hệ thống thu hồi process" .-> N
~~~

Đây là **sơ đồ khái niệm**, không phải lời hứa rằng mọi chuyển tiếp đều xuất hiện trong log hay đều diễn ra qua đúng chuỗi này. Một ứng dụng được hệ thống đánh thức để xử lý tác vụ nền có thể khởi chạy mà **không tạo scene giao diện active**. Một ứng dụng đang inactive cũng có thể quay lại active mà chưa từng background.

### 2.2. Những điều không nên suy diễn

- **Inactive ≠ đã vào background.** Một lời nhắc hệ thống có thể làm app tạm inactive rồi active lại.
- **Background ≠ suspended.** Khi mới vào nền, ứng dụng có thể còn một khoảng thời gian hoạt động hoặc được hệ thống đánh thức cho công việc hợp lệ.
- **Suspended ≠ terminated.** Process có thể được giữ trong bộ nhớ nhưng không được cấp CPU; hệ thống có thể tiếp tục hoặc chấm dứt nó.
- **Not running ≠ người dùng đã đăng xuất.** Đăng xuất là trạng thái nghiệp vụ, không phải vòng đời process.
- **Đã mở lại app ≠ đã khôi phục tất cả biến trong RAM.** Process có thể đã bị tái tạo và cần nạp lại dữ liệu.

## 3. Active: có tương tác nhưng không nên làm mọi thứ ở đây

**Active** là thời điểm scene ở foreground và đủ điều kiện xử lý tương tác bình thường. Khi nhận thấy scene chuyển thành active, một ứng dụng có thể:

- Tiếp tục hoạt ảnh hoặc cập nhật giao diện cần khi người dùng nhìn thấy.
- Kiểm tra lại một quyền có thể đã bị đổi trong Settings, **nếu** tính năng đang cần quyền đó.
- Đọc trạng thái mới từ nguồn dữ liệu local; chỉ gọi server khi chính sách refresh thực sự cần.
- Khởi động lại quan sát dữ liệu/đồng hồ UI đã tạm dừng.
- Đối chiếu trạng thái đăng nhập và cảnh báo nếu phiên đã hết hạn.
- Hiển thị kết quả của công việc nền đã hoàn thành qua repository.

Tuy nhiên, một ứng dụng có thể **active nhiều lần** trong một phiên sử dụng: người dùng kéo Control Center, xem lời nhắc quyền hoặc chuyển sang app khác rồi quay lại. Vì vậy **không** mặc định tải lại toàn bộ dữ liệu, tạo database mới hoặc yêu cầu quyền mỗi lần active.

### 3.1. Dữ liệu chỉ cần tươi theo một chính sách

Ví dụ màn hình danh sách phiếu dùng một repository local:

- Khi scene active, UI đọc **State/Flow hoặc quan sát database local**.
- Nếu dữ liệu đã cũ theo chính sách, ứng dụng có thể yêu cầu refresh bất đồng bộ.
- Nếu offline, vẫn hiển thị bản local và trạng thái “Chưa kết nối”, không coi đó là lỗi khởi tạo scene.
- Nếu một thao tác đồng bộ đang chạy, tránh gửi thêm yêu cầu trùng lặp.

**Vòng đời không phải chiến lược cache.** “Mỗi lần active gọi API một lần” chỉ hợp lý khi đó là yêu cầu đã cân nhắc về tải mạng, quyền riêng tư và trải nghiệm.

## 4. Inactive: gián đoạn tạm thời trong foreground

**Inactive** biểu đạt một khoảng chuyển tiếp hoặc tình huống scene ở foreground nhưng không nhận tương tác bình thường. Các trường hợp điển hình có thể gồm:

- Cuộc gọi hoặc giao diện hệ thống làm gián đoạn.
- Người dùng bắt đầu tương tác với giao diện chuyển ứng dụng hoặc khu vực hệ thống.
- Thay đổi trạng thái focus/scene trong bối cảnh đa cửa sổ.
- Quá trình chuyển từ launch sang active hoặc từ foreground sang background.

Các ví dụ phụ thuộc phiên bản iOS, loại thiết bị và cách UI hệ thống được trình bày; đừng dùng một cử chỉ cụ thể như quy tắc cứng cho mọi iPhone.

### 4.1. Nên làm gì khi inactive?

- Tạm dừng hiệu ứng hình ảnh, gameplay hoặc một số hoạt động nhận tương tác nếu phù hợp.
- Đánh dấu UI không còn ở trạng thái sẵn sàng nhận hành động cần focus.
- Duy trì **state đang nhập** mà không xóa dữ liệu hoặc tự pop màn hình.
- Tránh bắt đầu một giao dịch dài chỉ vì nhận callback.
- Nếu có UI rất nhạy cảm, cân nhắc áp dụng lớp bảo vệ phù hợp theo chiến lược bảo mật; không biến inactive thành logout tự động nếu không có yêu cầu.

### 4.2. Không đồng nhất inactive với “người dùng bỏ ứng dụng”

Ví dụ người dùng mở một thông báo hoặc hệ thống hiện một cảnh báo, scene có thể chuyển **active → inactive → active** rất nhanh.

Nếu code ở inactive xóa form hoặc hủy toàn bộ workflow, người dùng có thể mất dữ liệu chỉ vì một gián đoạn thoáng qua. Do đó nên thiết kế các thao tác **idempotent**, không ảnh hưởng dữ liệu bền vững và dễ tiếp tục.

## 5. Background: app không còn là giao diện đang dùng

**Background** có nghĩa scene không còn ở foreground. iOS thường cho một khoảng thời gian hữu hạn để ứng dụng hoàn tất một số công việc cần thiết khi rời foreground; tuy nhiên **không bảo đảm** app được chạy đủ lâu để upload toàn bộ file, gửi mọi phiếu hoặc xử lý mọi transaction.

Công việc phù hợp khi chuyển vào background:

1. Đưa UI vào trạng thái yên tĩnh, dừng animation/camera không còn cần.
2. Xác nhận những thay đổi đã được lưu đúng chiến lược **trước đó**.
3. Hủy các tác vụ UI không còn cần thiết.
4. Lưu các trạng thái nhỏ bổ trợ nếu vẫn có thời gian và cơ chế phù hợp.
5. Lập lịch công việc nền **qua API chính thức** nếu nhiệm vụ đáp ứng điều kiện.
6. Tránh tiếp tục tự khởi chạy vòng lặp mạng khi không có quyền/chế độ hoạt động nền.

### 5.1. Background khác background execution

Một scene có phase **background** không có nghĩa ứng dụng đang được phép **chạy code tùy ý** trong thời gian dài. Khả năng thực thi phụ thuộc chính sách iOS, nguồn khởi chạy, loại nhiệm vụ, quyền/capability và quyết định lập lịch của hệ thống.

Có thể một app ở nền nhưng đang:

- Chạy nốt một ít mã trước khi bị suspended.
- Được cung cấp một khoảng execution window cho một background task hợp lệ.
- Thực hiện truyền tải nền do URLSession và hệ thống hỗ trợ.
- Được hệ điều hành đánh thức trong một sự kiện hợp lệ.
- Hoàn toàn **không** được thực thi thêm trong khoảng thời gian đang xét.

Do đó **không** dùng một timer chạy liên tục trong View hoặc một vòng lặp vô hạn để làm cơ chế đồng bộ nền.

## 6. Suspended: không có callback “trước khi ngủ”

Khi app đã ở nền và không còn được thực thi, iOS có thể **suspend** process. Bộ nhớ của process có thể còn được giữ, nhưng code ứng dụng **không chạy**. Khi người dùng quay lại, hệ thống có thể cho process tiếp tục nếu còn phù hợp; cũng có thể process đã bị chấm dứt vì thiếu RAM hoặc các nguyên nhân khác.

### 6.1. Lỗi tư duy phổ biến

**Sai:** “Đợi tới onSuspend rồi lưu phiếu.”

**Đúng:** iOS **không cung cấp callback onSuspend đáng tin cậy**. Hãy lưu phiếu khi người dùng bấm Lưu, khi mô hình autosave xác định cần commit hoặc tại một điểm phù hợp **trong lúc app đang được chạy**. Khi background, chỉ làm phần công việc bổ trợ có thời gian ngắn nếu điều kiện cho phép.

### 6.2. Suspended khác process termination

| Điều kiện | Điều gì xảy ra với RAM? | Khi quay lại cần làm gì? |
|---|---|---|
| App background nhưng đang chạy | Đối tượng có thể còn trong RAM | Tiếp tục/giảm công việc theo chính sách |
| App bị suspended, chưa bị kết thúc | Process có thể được giữ nhưng không chạy | Kiểm tra trạng thái thật khi active trở lại |
| Process bị hệ điều hành kết thúc | Biến trong RAM mất | Khởi tạo lại app/scene, nạp state và dữ liệu từ storage phù hợp |
| Người dùng force quit qua App Switcher | Process bị kết thúc theo hành động người dùng | Không giả định hệ thống tiếp tục đánh thức background work như bình thường |
| Gỡ ứng dụng | Data container thông thường có thể bị xóa | Cần chiến lược khôi phục qua server/backup nếu sản phẩm hỗ trợ |

Không thể suy từ trạng thái trong UI rằng process trước đó đã suspended hay terminated nếu không có bằng chứng. Kết quả thực tế phụ thuộc iOS và thời điểm hệ thống thu hồi tài nguyên.

### 6.3. Không dựa vào applicationWillTerminate

UIKit có callback **applicationWillTerminate(_:)** trong một số tình huống, nhưng **không được bảo đảm khi app ở nền bị hệ điều hành chấm dứt**. Tương tự, callback kết thúc scene không phải “cơ hội cuối cùng” để lưu bản ghi nghiệp vụ.

Một dữ liệu được coi là đã lưu phải có cam kết từ tầng lưu trữ trước khi UI báo thành công.

## 7. App lifecycle, scene lifecycle và view lifecycle là ba phạm vi khác nhau

Từ khi iOS hỗ trợ cơ chế scene, lập trình viên cần phân biệt ít nhất ba tầng:

| Tầng | Đối tượng/khái niệm | Trách nhiệm |
|---|---|---|
| **Process/application** | UIApplication, application delegate, app-level services | Điểm khởi chạy, đăng ký dịch vụ, xử lý một số sự kiện toàn app |
| **Scene/window** | UIScene/UISceneSession, UIWindowScene, SwiftUI Scene/WindowGroup | Trạng thái foreground/background của một giao diện/cửa sổ |
| **View/view controller** | UIViewController, SwiftUI View và state/effect tương ứng | Nội dung và tương tác từng màn hình, vòng đời hiển thị cụ thể |

### 7.1. Vì sao cần scene?

Trên iPad, một ứng dụng có thể hỗ trợ **nhiều cửa sổ** cùng lúc. Một cửa sổ đang active trong khi cửa sổ khác inactive/background; ứng dụng không thể chỉ dùng một Boolean toàn cục **isForeground** để quản lý mọi màn hình đúng.

Trong SwiftUI, giá trị **scenePhase** lấy tại phạm vi app hoặc view/scene có thể có ý nghĩa khác nhau: app-level phản ánh trạng thái tổng hợp phù hợp với các scene, còn ở UI của từng scene dùng environment để theo dõi ngữ cảnh của scene đó. Khi hỗ trợ nhiều cửa sổ, cần đặt observer ở **scope đúng**.

### 7.2. Scene disconnected không đồng nghĩa app chết

Trong UIKit có **sceneDidDisconnect(_:)** khi một scene mất kết nối với session/giao diện của nó. Nó **không** có nghĩa toàn bộ application process đã kết thúc. Ứng dụng có thể có scene khác hoặc hệ thống vẫn giữ đối tượng ở process.

Không đặt lệnh “xóa session của cả tài khoản” chỉ trong **sceneDidDisconnect**. Đăng xuất là một thao tác bảo mật/nghiệp vụ riêng.

### 7.3. View rời màn hình trong khi scene vẫn active

Ví dụ người dùng chuyển từ danh sách sang chi tiết trong một **NavigationStack** SwiftUI:

- Một view có thể được tạo/loại hoặc thay đổi sự xuất hiện.
- Scene vẫn active vì ứng dụng vẫn hiển thị.
- **onAppear/onDisappear** của SwiftUI không thay thế **scenePhase** và không cam kết mỗi lần view biến mất là scene đã background.

Dùng vòng đời view cho những tài nguyên **chỉ có ý nghĩa với màn hình đó**, và scenePhase cho thay đổi **khả năng tương tác/hiển thị ở cấp scene**.

## 8. SwiftUI: quan sát scenePhase

SwiftUI cung cấp **Environment scenePhase** với ba giá trị:

- **.active**
- **.inactive**
- **.background**

Trong ví dụ dưới đây, observer nằm ở **ContentView** của từng window, phù hợp khi cần biết trạng thái liên quan giao diện đang hiển thị. Ví dụ dùng cú pháp **onChange** hai tham số dành cho deployment target **iOS 17+**.

### 8.1. Mẫu SwiftUI có thể quan sát trạng thái

~~~swift
import SwiftUI
import OSLog

@main
struct LifecycleLabApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
    }
}

struct ContentView: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var tapCount = 0

    private let logger = Logger(
        subsystem: "com.example.lifecyclelab",
        category: "Scene"
    )

    private var phaseDescription: String {
        switch scenePhase {
        case .active:
            return "Active"
        case .inactive:
            return "Inactive"
        case .background:
            return "Background"
        @unknown default:
            return "Trạng thái chưa xác định"
        }
    }

    var body: some View {
        VStack(spacing: 20) {
            Text("Vòng đời iOS")
                .font(.title2)

            Text("Scene hiện tại: \(phaseDescription)")

            Text("Số lần nhấn: \(tapCount)")

            Button("Nhấn thử") {
                tapCount += 1
            }
        }
        .padding()
        .onChange(of: scenePhase) { oldPhase, newPhase in
            logger.debug(
                "scenePhase: \(String(describing: oldPhase)) -> \(String(describing: newPhase))"
            )
        }
    }
}
~~~

**Cách sử dụng:**

1. Tạo project iOS App dùng SwiftUI/Swift với Xcode và deployment target phù hợp.
2. Dùng đoạn code làm ví dụ app entry và view, **không giữ thêm một @main App khác** do template tạo để tránh trùng entry point.
3. Chạy trên iOS Simulator hoặc iPhone.
4. Mở Xcode debug console, lọc log có subsystem/category phù hợp hoặc theo process.
5. Chuyển app ra nền, quay lại, kéo giao diện hệ thống hoặc thay đổi focus để quan sát phase.

**Chú ý:** khi scene đã background rồi process bị suspended, callback không có cơ hội chạy liên tục. UI hiển thị dòng **Scene hiện tại** chủ yếu có ý nghĩa khi màn hình đang foreground; đừng suy “không nhìn thấy chữ Background” nghĩa là app chưa từng background.

### 8.2. Hỗ trợ phiên bản iOS thấp hơn

Cú pháp **onChange(of:) { oldValue, newValue in ... }** ở ví dụ thuộc API mới hơn. Với deployment target hỗ trợ **onChange** kiểu closure một tham số (iOS 14+), có thể dùng cách minh họa:

~~~swift
.onChange(of: scenePhase) { newPhase in
    // Phản ứng theo phase mới; cú pháp cũ có thể bị cảnh báo
    // deprecated khi build bằng SDK mới hơn.
    print("scenePhase = \(newPhase)")
}
~~~

Với ứng dụng mới, ưu tiên chữ ký API phù hợp **deployment target** và **Xcode SDK** thực tế; đừng copy đồng thời cả hai modifier cho cùng một observer. **print** phù hợp lab đơn giản, còn mã sản phẩm nên dùng logging được kiểm soát quyền riêng tư.

### 8.3. Không gọi API hoặc lưu file trực tiếp trong thân View

SwiftUI có thể đánh giá **body** nhiều lần khi state thay đổi. Nếu gửi request mạng hoặc ghi file trực tiếp trong **body** mà không có cấu trúc side effect, thao tác có thể chạy lặp bất ngờ.

Dùng:

- **.task** hoặc **.task(id:)** cho những tác vụ gắn với vòng đời view và có khả năng hủy.
- **.onChange** để phản ứng với thay đổi xác định.
- Model/repository cho logic và dữ liệu.
- API background chính thức cho công việc được phép tiếp tục sau khi UI rời foreground.

Quan sát scenePhase **không** khiến một Task bất kỳ được quyền chạy mãi ở background.

## 9. UIKit: UISceneDelegate và UIApplicationDelegate

Một ứng dụng UIKit cấu hình scene lifecycle thường có **UISceneDelegate**, thường là **UIWindowSceneDelegate**, để xử lý trạng thái của từng scene.

### 9.1. Ví dụ SceneDelegate

~~~swift
import UIKit
import OSLog

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    private let logger = Logger(
        subsystem: "com.example.lifecyclelab",
        category: "UIKitScene"
    )

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        logger.debug("scene willConnect")
        // Cấu hình root window/UI theo kiến trúc project.
    }

    func sceneDidBecomeActive(_ scene: UIScene) {
        logger.debug("sceneDidBecomeActive")
    }

    func sceneWillResignActive(_ scene: UIScene) {
        logger.debug("sceneWillResignActive")
    }

    func sceneWillEnterForeground(_ scene: UIScene) {
        logger.debug("sceneWillEnterForeground")
    }

    func sceneDidEnterBackground(_ scene: UIScene) {
        logger.debug("sceneDidEnterBackground")
    }

    func sceneDidDisconnect(_ scene: UIScene) {
        logger.debug("sceneDidDisconnect")
    }
}
~~~

**Điều kiện:** project phải được cấu hình dùng **scene-based UIKit lifecycle** và delegate này phải được hệ thống kết nối qua cấu hình scene tương ứng. Đoạn code tập trung vào logging, **không tự tạo giao diện root** nếu app chưa có storyboard hoặc scene setup khác.

### 9.2. Ý nghĩa các phương thức

| UIKit scene callback | Ngữ cảnh | Gợi ý sử dụng |
|---|---|---|
| **scene(_:willConnectTo:options:)** | Scene sắp kết nối với session | Khởi tạo UI của scene, nhận thông tin deep link nếu cần |
| **sceneDidBecomeActive** | Scene active | Tiếp tục phần cần tương tác |
| **sceneWillResignActive** | Scene chuẩn bị mất active | Tạm dừng hoạt động theo tương tác |
| **sceneWillEnterForeground** | Scene chuẩn bị trở lại foreground | Xác minh điều kiện trước khi hiển thị |
| **sceneDidEnterBackground** | Scene đã vào nền | Ngừng tài nguyên hiển thị; làm việc rất ngắn nếu cần |
| **sceneDidDisconnect** | Scene rời kết nối với process | Dọn tài nguyên riêng của scene, không suy process kết thúc |

### 9.3. UIApplicationDelegate còn cần không?

**Có**, nhưng không nên nhầm app delegate với scene delegate. Trong ứng dụng có scene, các callback ở cấp app và scene có thể được phân chia trách nhiệm khác với những ứng dụng UIKit rất cũ chưa dùng scene. **application(_:didFinishLaunchingWithOptions:)** vẫn có vai trò khởi tạo app-level trong cấu hình phù hợp; còn foreground/background UI thường nên được xử lý qua **scene lifecycle** khi app dùng scene.

Không xây một bộ xử lý trùng lặp trong **applicationDidBecomeActive** và **sceneDidBecomeActive** rồi chạy cùng một công việc hai lần. Hãy xác định tài nguyên thuộc **application** hay **scene** và đặt logic đúng owner.

## 10. Đọc UIApplicationState: phù hợp để kiểm tra, không thay scenePhase

UIKit có **UIApplication.shared.applicationState** với các trạng thái **active**, **inactive**, **background** ở cấp ứng dụng:

~~~swift
import UIKit

func describeApplicationState() -> String {
    switch UIApplication.shared.applicationState {
    case .active:
        return "Ứng dụng active"
    case .inactive:
        return "Ứng dụng inactive"
    case .background:
        return "Ứng dụng background"
    @unknown default:
        return "Trạng thái ứng dụng khác"
    }
}
~~~

Khác với **scenePhase** của từng window, thuộc tính applicationState biểu đạt thông tin app-level. Trong môi trường đa scene, không dùng nó để xác định chắc chắn scene cụ thể nào đang active hoặc được người dùng nhìn thấy.

**applicationState cũng không có giá trị suspended.** Nếu code hiện đang chạy để đọc property, nó không thể đồng thời là code đang thực thi trong một process bị suspended.

## 11. Quay lại foreground: phân biệt refresh UI, reconnect và khôi phục dữ liệu

Khi scene trở lại foreground và active, có ba lớp cần giải quyết:

### 11.1. UI state

Các nội dung như ô tìm kiếm, tab đang chọn, vị trí cuộn hoặc màn hình người dùng đang xem có thể được giữ trong state của view, scene hoặc lưu trữ state nhỏ theo cơ chế hỗ trợ. Không nhất thiết phải reset chúng về mặc định khi scene active.

### 11.2. Dữ liệu app thực sự cần

Ví dụ app có một bản nháp lưu local:

- Khi quay lại, repository đọc phiên bản gần nhất từ storage bền vững.
- Nếu một đồng bộ đã được xác nhận, UI phản ánh kết quả hiện tại.
- Nếu đang offline, app không xóa dữ liệu hoặc ép logout chỉ vì kết nối chưa khôi phục.
- Nếu tài liệu vừa được sửa bởi một extension khác trong App Group, cần đồng bộ quan sát dữ liệu phù hợp.

### 11.3. Các quyền/tài nguyên bên ngoài có thể đã đổi

Người dùng có thể đổi quyền camera/vị trí/notification trong Settings. Nếu giao diện phụ thuộc một quyền cụ thể, kiểm tra lại trạng thái bằng API thích hợp khi cần, không cache một Boolean cho toàn bộ vòng đời process.

Tương tự, một kết nối WebSocket hoặc subscription realtime có thể bị ngắt khi app background/suspended. Khi trở lại, dùng cơ chế **reconnect có kiểm soát**, tránh tạo nhiều listener hoặc phát lại thao tác chưa xác nhận theo cách gây gửi trùng.

## 12. Lưu state giao diện: @State, @SceneStorage, @AppStorage và model

Không có một loại state phù hợp cho mọi dữ liệu.

| Cơ chế | Ví dụ | Phù hợp cho | Giới hạn |
|---|---|---|---|
| **@State** | Biến đếm, trạng thái mở panel | State thuộc view | Không phải lưu dữ liệu bền vững |
| **@StateObject / ObservableObject** | View model quản lý logic màn hình | State và logic của view theo scope | Không tự sống qua process termination |
| **@SceneStorage** | ID đang mở, tab/selection của scene | State nhỏ cần hỗ trợ restoration theo scene | Không bảo đảm tồn tại qua mọi kiểu kết thúc hoặc gỡ app |
| **@AppStorage / UserDefaults** | Tùy chọn chỉ đồng bộ bằng Wi-Fi | Preferences nhỏ của app | Không phải nơi chứa phiếu lớn hoặc token bí mật |
| **File Application Support / database** | Bản nháp, queue đồng bộ, metadata ảnh | Dữ liệu nghiệp vụ cần tồn tại qua phiên | Cần xử lý lỗi ghi/đọc, migration, bảo vệ dữ liệu |
| **Keychain** | Credential hoặc token phù hợp | Dữ liệu bí mật cần chính sách bảo vệ | Có vòng đời/entitlement riêng, không thay backend authorization |
| **Backend/server** | Phiếu đã được máy chủ xác nhận | Dữ liệu được đồng bộ giữa thiết bị theo hợp đồng nghiệp vụ | Có thể không truy cập được khi offline |

### 12.1. Ví dụ @SceneStorage

~~~swift
import SwiftUI

struct TicketListView: View {
    @SceneStorage("selectedTab") private var selectedTab = 0

    var body: some View {
        Picker("Bộ lọc", selection: $selectedTab) {
            Text("Tất cả").tag(0)
            Text("Chờ đồng bộ").tag(1)
        }
        .pickerStyle(.segmented)
    }
}
~~~

**@SceneStorage** hỗ trợ state restoration theo scene khi hệ thống có điều kiện lưu/khôi phục phù hợp. Không dùng nó như database, và không mặc định việc force quit/reinstall sẽ giữ mọi giá trị.

### 12.2. Ví dụ @AppStorage

~~~swift
import SwiftUI

struct SyncPreferenceView: View {
    @AppStorage("wifiOnlySync") private var wifiOnly = true

    var body: some View {
        Toggle("Chỉ đồng bộ qua Wi-Fi", isOn: $wifiOnly)
    }
}
~~~

Đây là **sở thích** của ứng dụng. Nó không phải bằng chứng ứng dụng đang online, và không có nghĩa hệ thống sẽ chạy worker đúng lúc Wi-Fi trở lại.

### 12.3. Lưu vào database là một quyết định nghiệp vụ

Bản nháp chưa đồng bộ cần:

- Có ID ổn định để cập nhật và retry.
- Trạng thái lưu local/đồng bộ tách biệt.
- Thời điểm chỉnh sửa hoặc version để kiểm soát xung đột.
- Quy tắc không làm mất dữ liệu khi nhiều thao tác ghi gần nhau.
- Cơ chế bảo vệ dữ liệu cá nhân và migration khi nâng cấp app.

Không dùng dữ liệu trong **@State** hay **@SceneStorage** làm nguồn chân lý duy nhất cho bản ghi đã được người dùng xác nhận lưu.

## 13. Ví dụ Swift: lưu bản nháp trước khi ứng dụng rời foreground

Ví dụ nhỏ dưới đây dùng một file JSON trong **Library/Application Support** để minh họa cơ chế **lưu tại hành động nghiệp vụ**, không đợi tới callback background/suspend. Khi phát triển app nhiều phiếu, có hàng đợi đồng bộ và thao tác ghi đồng thời, nên cân nhắc database như SwiftData/Core Data/SQLite cùng kiến trúc phù hợp.

### 13.1. Model và local store

~~~swift
import Foundation

enum SyncStatus: String, Codable {
    case pending
    case synced
}

struct MaintenanceDraft: Codable {
    var id: UUID
    var deviceCode: String
    var note: String
    var updatedAt: Date
    var syncStatus: SyncStatus
}

struct LocalDraftStore {
    private let fileManager = FileManager.default

    private func draftURL() throws -> URL {
        let support = try fileManager.url(
            for: .applicationSupportDirectory,
            in: .userDomainMask,
            appropriateFor: nil,
            create: true
        )

        let directory = support.appendingPathComponent(
            "OfflineDraft",
            isDirectory: true
        )
        try fileManager.createDirectory(
            at: directory,
            withIntermediateDirectories: true
        )

        return directory.appendingPathComponent(
            "current.json",
            isDirectory: false
        )
    }

    func save(_ draft: MaintenanceDraft) throws {
        let data = try JSONEncoder().encode(draft)
        let url = try draftURL()
        try data.write(to: url, options: .atomic)
    }

    func load() throws -> MaintenanceDraft? {
        let url = try draftURL()
        guard fileManager.fileExists(atPath: url.path) else {
            return nil
        }

        let data = try Data(contentsOf: url)
        return try JSONDecoder().decode(
            MaintenanceDraft.self,
            from: data
        )
    }
}
~~~

**Điểm cần hiểu:**

- **Application Support** là vùng dữ liệu bền vững của ứng dụng, không phải thư mục cache mà hệ thống có thể xóa tùy ý.
- File JSON chỉ là một bản nháp trong lab; khi dữ liệu lớn hoặc concurrent writes, cần thiết kế transaction/database.
- **.atomic** hỗ trợ ghi thay thế nguyên tử đối với tệp nhỏ, không bảo đảm toàn bộ quy trình nhiều file và mọi sự cố thiết bị.
- **load()** phân biệt chưa có file với lỗi đọc/giải mã, tránh tự động ghi đè file hỏng mà không có chính sách.
- **SyncStatus.pending** vẫn là pending cho đến khi backend xác nhận; việc ghi local không được tự chuyển thành synced.

### 13.2. Giao diện SwiftUI thực hiện lưu chủ động

~~~swift
import SwiftUI

struct DraftEditorView: View {
    @Environment(\.scenePhase) private var scenePhase

    @State private var deviceCode = ""
    @State private var note = ""
    @State private var message = "Chưa lưu"
    @State private var draftID = UUID()

    private let store = LocalDraftStore()

    var body: some View {
        Form {
            Section("Phiếu bảo trì") {
                TextField("Mã thiết bị", text: $deviceCode)
                TextField("Ghi chú", text: $note)
            }

            Section("Bản nháp") {
                Button("Lưu trên thiết bị") {
                    saveDraft()
                }

                Button("Đọc bản đã lưu") {
                    loadDraft()
                }

                Text(message)
            }
        }
        .onChange(of: scenePhase) { _, newPhase in
            if newPhase == .background {
                // Chỉ ghi log/điều phối phụ trợ.
                // Không dựa vào callback này làm lần lưu duy nhất.
                print("Scene vào background")
            }
        }
    }

    private func saveDraft() {
        let code = deviceCode.trimmingCharacters(
            in: .whitespacesAndNewlines
        )

        guard !code.isEmpty else {
            message = "Chưa có mã thiết bị"
            return
        }

        let draft = MaintenanceDraft(
            id: draftID,
            deviceCode: code,
            note: note,
            updatedAt: Date(),
            syncStatus: .pending
        )

        do {
            try store.save(draft)
            message = "Đã lưu trên thiết bị, đang chờ đồng bộ"
        } catch {
            message = "Không thể lưu trên thiết bị"
        }
    }

    private func loadDraft() {
        do {
            guard let draft = try store.load() else {
                message = "Chưa có bản nháp"
                return
            }

            draftID = draft.id
            deviceCode = draft.deviceCode
            note = draft.note
            message = "Đã đọc bản nháp trên thiết bị"
        } catch {
            message = "Không đọc được bản nháp"
        }
    }
}
~~~

**Giả định:** project đã có **LocalDraftStore** và **MaintenanceDraft** cùng module, dùng SwiftUI với deployment target **iOS 17+** cho chữ ký onChange hai tham số. Đây là demo **lưu một tệp nhỏ** bằng I/O đồng bộ cho mục đích học; mã sản phẩm cần tách repository khỏi View, sử dụng concurrency phù hợp, xử lý ghi đồng thời và tránh I/O nặng trên main thread.

**Tình huống kiểm thử:**

1. Nhập mã **EQ-042**, ghi chú **Cần thay bộ lọc**.
2. Bấm **Lưu trên thiết bị**; thấy trạng thái lưu local thành công.
3. Bấm Home hoặc khóa màn hình.
4. Mở lại app, bấm **Đọc bản đã lưu**.
5. Kiểm tra dữ liệu được lấy từ file, không chỉ từ biến @State còn trong RAM.
6. Ghi rõ **chưa đồng bộ** vì ví dụ chưa có API backend.

**Giới hạn quan trọng:** nếu người dùng thay ghi chú mà **không bấm Lưu** rồi app bị kết thúc, phiên bản file cũ vẫn là phiên bản đã cam kết. Nếu sản phẩm yêu cầu không mất thao tác đang gõ, cần triển khai **autosave có debounce và giao dịch phù hợp**, không đợi scenePhase.background mới ghi.

## 14. Khi nào nên tự lưu và khi nào dùng background window?

Có ba nhóm công việc khác nhau:

| Công việc | Khi nào phát sinh | Cách thiết kế phù hợp |
|---|---|---|
| Người dùng bấm **Lưu nháp** | Khi app đang active | Commit qua repository, hiển thị kết quả thành công/thất bại |
| Ghi vài trạng thái nhỏ lúc app vào nền | Khi có thông báo scene background | Chỉ làm việc nhanh, không là cơ chế lưu duy nhất |
| Công việc cần chạy sau khi UI không còn foreground | Có operation queue hoặc yêu cầu nền hợp lệ | BGTaskScheduler, background URLSession, background mode chuyên biệt tùy nhiệm vụ |

### 14.1. Bảo vệ dữ liệu khi app inactive

Không nên lưu một tệp lớn mỗi lần inactive; trạng thái này có thể đến rất thường xuyên. Thay vào đó:

- Lưu theo **sự kiện nghiệp vụ rõ ràng**.
- Có autosave hợp lý nếu yêu cầu không mất nội dung chưa bấm Lưu.
- Dùng trạng thái **saving/saved/failed** để UI trung thực.
- Đảm bảo người dùng có đường thử lại khi lỗi dung lượng hoặc filesystem.

### 14.2. Khi vào background

Có thể làm một số thao tác phụ trợ như dừng camera, làm sạch listener UI hoặc ghi state nhỏ **nếu** callback có cơ hội chạy. Nhưng không thể hứa app sẽ hoàn tất mọi thao tác khi đã background; iOS có thể sớm đình chỉ thực thi.

## 15. Thời gian thực thi ngắn khi chuyển sang background

UIKit cung cấp **UIApplication.beginBackgroundTask(withName:expirationHandler:)** để yêu cầu thêm thời gian hữu hạn giúp **kết thúc một công việc ngắn đã khởi đầu** khi app chuyển vào nền.

### 15.1. Nó làm được gì?

- Xin hệ thống cho một khoảng execution window có giới hạn.
- Thông báo **expirationHandler** khi thời gian cấp sắp hết theo cơ chế nền tảng.
- Yêu cầu ứng dụng gọi **endBackgroundTask** khi công việc kết thúc hoặc hết hạn.
- Thời lượng cụ thể là quyết định của hệ thống; không cố định đáng tin cậy.

### 15.2. Nó không làm được gì?

- Không giữ ứng dụng chạy suốt nhiều giờ.
- Không biến mọi timer hoặc coroutine thành tác vụ được chạy nền vĩnh viễn.
- Không bảo đảm upload lớn hoàn thành.
- Không thay **BGTaskScheduler** hay **background URLSession** cho công việc dài và có thể hoãn.
- Không bảo đảm callback expiration luôn đủ thời gian thực hiện một giao dịch lớn.

Ví dụ luồng xử lý (pseudocode):

~~~text
Người dùng khởi đầu thao tác ngắn
    -> Kiểm tra có cần yêu cầu thêm thời gian nền không
    -> beginBackgroundTask(...)
    -> Thực hiện công việc có thời hạn/hủy an toàn
    -> Nếu sắp hết thời gian: lưu checkpoint, hủy an toàn
    -> endBackgroundTask(...) đúng một lần cho task identifier hợp lệ
    -> Không báo thành công nếu giao dịch chưa được xác nhận
~~~

**Không dùng beginBackgroundTask như “công tắc chạy mãi”.** Với công việc quan trọng, phải có khả năng resume/retry từ dữ liệu bền vững.

## 16. BGTaskScheduler: lập lịch chứ không hẹn giờ chính xác

**BGTaskScheduler** cho phép iOS xét chạy những loại công việc nền phù hợp. Tùy tác vụ và phiên bản hệ điều hành, có những lớp nhiệm vụ như:

- **BGAppRefreshTask:** làm mới thông tin theo cơ hội hệ thống cung cấp, thường thích hợp cho công việc nhẹ.
- **BGProcessingTask:** xử lý nền có thể cần nhiều thời gian hơn trong điều kiện hệ thống cho phép, chẳng hạn xử lý dữ liệu có thể hoãn; có chính sách về điện, mạng và cấu hình capability.

Các yêu cầu phải tuân thủ **Info.plist, identifier đăng ký, background modes và API** tương ứng. Không giả định mọi app có thể chạy background processing chỉ vì đã tạo request.

### 16.1. Luồng hoạt động

~~~mermaid
flowchart TD
    A["Người dùng lưu bản nháp local"] --> B["Database ghi phiếu + trạng thái pending"]
    B --> C["Ứng dụng yêu cầu lịch nền phù hợp"]
    C --> D["iOS quyết định có/bao giờ chạy"]
    D -->|"Đủ điều kiện, được chạy"| E["Handler đọc operation queue"]
    D -->|"Chưa đủ điều kiện"| F["Chờ hoặc không chạy trong khoảng quan sát"]
    E --> G{"Server xác nhận?"}
    G -->|"Có"| H["Ghi trạng thái synced trong database"]
    G -->|"Không"| I["Giữ pending, kiểm soát retry"]
    F --> J["App vẫn đọc được phiếu local khi mở"]
    I --> J
    H --> J
~~~

### 16.2. Ví dụ gửi request BGAppRefreshTask

~~~swift
import BackgroundTasks
import Foundation

func requestNextRefresh() throws {
    let request = BGAppRefreshTaskRequest(
        identifier: "com.example.maintenance.refresh"
    )

    // Đây là thời điểm sớm nhất *yêu cầu*, không phải lịch hẹn.
    request.earliestBeginDate = Date(
        timeIntervalSinceNow: 15 * 60
    )

    try BGTaskScheduler.shared.submit(request)
}
~~~

**Điều kiện để đoạn này có ý nghĩa:**

1. Identifier phải được cấu hình phù hợp trong **BGTaskSchedulerPermittedIdentifiers** của target khi API yêu cầu.
2. Tác vụ cần được **đăng ký handler đúng lúc** theo hướng dẫn BGTaskScheduler, trước thời điểm mà hệ thống có thể gửi tác vụ.
3. Cấu hình **Background Modes** phù hợp với loại tác vụ và cách dùng thực tế.
4. Handler cần đánh dấu **setTaskCompleted(success:)**, hỗ trợ expiration/cancellation và không để resource treo.
5. Lịch chạy do **iOS quyết định** theo pin, điều kiện thiết bị, hành vi sử dụng, chính sách background refresh và các yếu tố khác.

**earliestBeginDate = 15 phút từ hiện tại không có nghĩa sẽ chạy sau 15 phút.** Có thể muộn hơn nhiều hoặc không chạy trong khoảng quan sát của bài test.

### 16.3. Tính đúng đắn quan trọng hơn chạy đúng phút

Khi backend nhận thao tác từ mobile, cần nghĩ tới:

- **Idempotency key** hoặc cách chống ghi trùng khi retry.
- Phân biệt yêu cầu đã gửi nhưng chưa nhận phản hồi và yêu cầu thất bại chắc chắn.
- Lưu state operation queue vào database.
- Xử lý xung đột phiên bản nếu người dùng chỉnh sửa cùng bản ghi trên nhiều thiết bị.
- Đảm bảo ứng dụng có nút **Thử đồng bộ** khi foreground cho tình huống cần phản hồi tức thì.

Không dùng việc app chuyển sang active để “bù” bằng cách upload cùng một phiếu từ nhiều handler mà không có kiểm soát concurrency.

## 17. Background URLSession: truyền tải ngoài vòng đời UI

Nếu ứng dụng cần tải xuống hoặc tải lên tệp lớn theo cơ chế phù hợp, **URLSession background configuration** có thể để hệ thống quản lý một số phiên truyền tải ngay cả khi app không còn chạy foreground.

Ví dụ tạo configuration:

~~~swift
import Foundation

let configuration = URLSessionConfiguration.background(
    withIdentifier: "com.example.maintenance.transfer"
)
let session = URLSession(
    configuration: configuration,
    delegate: transferDelegate,
    delegateQueue: nil
)
~~~

Trong đó **transferDelegate** là đối tượng phù hợp **URLSessionDelegate** và các giao thức delegate cần thiết; đoạn trên **không phải chương trình hoàn chỉnh**. Khi dùng background session:

- Cần triển khai delegate, xử lý hoàn thành và lỗi.
- Tác vụ upload nền thường phải được tạo từ **file** theo API được hỗ trợ; không mặc định mọi kiểu Data/stream upload đều có hành vi giống foreground.
- Nếu iOS đánh thức ứng dụng để xử lý các sự kiện URLSession nền, phải kết nối lại session với identifier tương ứng và hoàn thành callback theo hợp đồng hệ thống.
- Việc người dùng **force quit** app có thể hạn chế hoặc hủy background transfers/khả năng relaunch; không hứa task chắc chắn tiếp tục sau mọi dạng kết thúc.
- Hệ thống có thể quyết định chính sách mạng, thời điểm thực thi và điều kiện khác.

**URLSession background không thay database.** Nếu người dùng tạo phiếu và ảnh khi offline, app vẫn cần lưu trạng thái local, đường dẫn file cần upload và khả năng retry/đối soát.

## 18. Background modes đặc thù không phải quyền chạy mọi tác vụ

iOS có các background modes dành cho những mục đích thật sự được nền tảng cho phép, chẳng hạn audio, vị trí, giao tiếp với một số thiết bị hoặc tình huống khác theo từng framework.

| Mục đích | Cách nhìn đúng | Không nên suy diễn |
|---|---|---|
| Phát audio hợp lệ | Sử dụng API và background mode âm thanh khi đáp ứng yêu cầu | Bật audio mode để chạy timer đồng bộ liên tục |
| Vị trí cần thiết khi app không ở foreground | Tuân thủ quyền vị trí, mô hình sử dụng và background location rules | Xin quyền background location cho app chỉ đọc tọa độ khi người dùng bấm nút |
| Bluetooth/thiết bị ngoại vi | Tuân thủ API và chế độ được hỗ trợ | Dùng Bluetooth mode làm “giấy phép” chạy tác vụ bất kỳ |
| Push notifications / silent push | Có thể được hệ thống xử lý trong tình huống hợp lệ | Silent push luôn đánh thức app ngay, kể cả force quit |
| Background processing | Dùng BGTaskScheduler và điều kiện thích hợp | Thực thi được như một daemon máy chủ 24/7 |

**Lựa chọn chế độ nền phải xuất phát từ chức năng thật của ứng dụng**, đáp ứng chính sách App Store, mô hình quyền riêng tư và giới hạn nền tảng. Không nên thêm mọi background mode vào capability chỉ để “phòng khi cần”.

## 19. Cảm biến, camera, bảo mật và quyền khi chuyển trạng thái

Một app di động có thể dùng camera, microphone, vị trí, định vị theo chuyển động hoặc thông báo. Việc giữ quyền và tài nguyên không tự được bảo đảm bởi scenePhase.

### 19.1. Camera và micro

Khi scene rời active hoặc màn hình camera không còn được sử dụng:

- Cân nhắc dừng phiên capture theo thiết kế phù hợp.
- Giải phóng tài nguyên khi UI không còn cần.
- Nếu người dùng chỉ mới chọn ảnh nhưng chưa lưu, cần biết ảnh tạm ở đâu và có cần giữ qua gián đoạn không.
- Xem log lỗi camera vì phần cứng có thể được ứng dụng khác hoặc hệ thống sử dụng.
- Không tự yêu cầu lại quyền camera mỗi lần active; chỉ thực hiện khi có ngữ cảnh cần thiết và kiểm tra quyền theo API.

### 19.2. Quyền vị trí

Quyền vị trí có nhiều cấp và điều kiện phụ thuộc phiên bản iOS. Người dùng có thể điều chỉnh trong Settings. Khi quay lại active, app kiểm tra quyền lúc thực sự cần vị trí, hiển thị lựa chọn phù hợp nếu chưa được cấp.

Không coi scene background là tín hiệu tự động “được phép tiếp tục lấy vị trí”. Nếu sản phẩm cần truy cập vị trí trong nền, đó là bài toán **permission + background mode + UX + App Store policy** riêng.

### 19.3. Che dữ liệu trong App Switcher snapshot

Hệ thống có thể chụp giao diện để hiển thị trong giao diện chuyển ứng dụng. Nếu màn hình chứa dữ liệu nhạy cảm, có thể cân nhắc lớp UI che hoặc làm mờ theo chính sách sản phẩm khi scene không active.

Tuy nhiên:

- Snapshot có thời điểm và hành vi phụ thuộc nền tảng; phải kiểm thử trên thiết bị thực.
- Không chỉ dựa vào lớp che UI để thay mã hóa, xác thực hoặc kiểm soát dữ liệu.
- Không xóa toàn bộ form khi inactive chỉ vì muốn tránh snapshot.
- Nếu ứng dụng cần đa scene, áp dụng che ở **đúng scene/window**, không che nhầm cửa sổ khác.

## 20. Nhiều cửa sổ iPad: scene nào đang active?

Giả sử người dùng mở hai cửa sổ của cùng app bảo trì trên iPad:

- **Cửa sổ A:** xem Danh sách phiếu.
- **Cửa sổ B:** sửa phiếu #42.

Khi người dùng chuyển focus sang A, B có thể nhận trạng thái khác, nhưng **application process** vẫn đang chạy. Nếu code trong scene B cứ thấy inactive là đóng database hoặc xóa session toàn app, cửa sổ A có thể gặp lỗi dù đang hoạt động.

### 20.1. Quy tắc phân quyền sở hữu tài nguyên

- **UI state như tab, selection, vị trí cuộn:** thuộc từng scene nếu cần độc lập.
- **Camera preview:** thuộc màn hình/scene cần capture, không phải global không kiểm soát.
- **Repository/database:** thường thuộc tầng dịch vụ dùng chung được thiết kế hỗ trợ nhiều consumer.
- **Phiên đăng nhập:** thuộc app/account scope; không xóa vì một scene inactive.
- **Đồng bộ nền:** điều phối một hàng đợi chung, tránh mỗi scene tự upload trùng bản ghi.
- **App Group / extension:** có ranh giới process và quyền chia sẻ riêng, không suy “cùng app” là cùng RAM.

### 20.2. Ví dụ quan sát scene theo từng cửa sổ

Nếu **@Environment(\.scenePhase)** được đọc trong ContentView của mỗi WindowGroup instance, code đó có thể phản ánh trạng thái của scene chứa view. Nếu đặt observer ở cấp App, hãy tìm hiểu semantics trạng thái tổng hợp trong kiến trúc và phiên bản SwiftUI đang dùng.

Đừng dùng một singleton **globalIsActive** để quyết định liệu mọi tài nguyên UI phải mở/đóng trong ứng dụng đa cửa sổ.

## 21. Kiểm thử vòng đời trên Simulator và iPhone thật

### 21.1. Ma trận test

| ID | Điều kiện và thao tác | Kỳ vọng |
|---|---|---|
| IOS-LC-01 | App chưa chạy, chạm biểu tượng | Khởi tạo scene/UI và có thể chuyển đến active |
| IOS-LC-02 | App active, chuyển sang app khác | Có chuyển tiếp foreground → background theo tình huống; không mất dữ liệu đã lưu |
| IOS-LC-03 | App vừa background, quay lại ngay | UI tiếp tục đúng; không tải mạng trùng vô cớ |
| IOS-LC-04 | Có gián đoạn tạm thời, rồi kết thúc | Có thể inactive → active mà chưa vào background |
| IOS-LC-05 | Khóa màn hình rồi mở khóa | Dừng tài nguyên theo chính sách, hồi phục phù hợp |
| IOS-LC-06 | UI đang sửa ghi chú chưa bấm Lưu | Gián đoạn/kết thúc process theo kịch bản | Không tuyên bố đã lưu nếu chưa commit; theo chính sách autosave đã thiết kế |
| IOS-LC-07 | Đã bấm Lưu local thành công | Chuyển nền, mở lại hoặc khởi chạy mới | Phiếu còn đọc được từ storage bền vững |
| IOS-LC-08 | App ở background lâu | Quan sát không thấy CPU callback | Không suy suspended có onSuspend; UI phục hồi từ nguồn dữ liệu |
| IOS-LC-09 | Cần BGAppRefreshTask | Quan sát trong điều kiện nền hợp lệ | Kết quả được cập nhật khi task thực sự được hệ thống chạy; không đặt thời điểm chạy bắt buộc |
| IOS-LC-10 | Upload file qua background URLSession | Chuyển nền và quan sát kết quả | Theo hợp đồng URLSession, không phụ thuộc view |
| IOS-LC-11 | User force quit qua App Switcher | Mở lại bằng tay | Không yêu cầu hệ thống tự khởi chạy mọi background job trong lúc force quit |
| IOS-LC-12 | User đổi quyền camera trong Settings | Quay lại scene active rồi mở camera | Kiểm tra quyền mới và xử lý phù hợp |
| IOS-LC-13 | App đang xử lý dữ liệu nhạy cảm | Mở App Switcher | Snapshot/che nội dung theo thiết kế bảo mật |
| IOS-LC-14 | iPad có hai cửa sổ | Chuyển focus giữa A và B | State tài liệu độc lập; repository không bị đóng chỉ vì một scene inactive |
| IOS-LC-15 | App offline lưu phiếu, sau đó online | Mở lại và cho đồng bộ | Chỉ chuyển trạng thái synced sau xác nhận server |
| IOS-LC-16 | iPhone hết dung lượng | Thử lưu local | Hiển thị lỗi đúng; không thông báo đã lưu |
| IOS-LC-17 | Thiết bị bật Low Power Mode/hạn chế background | Đánh giá BGTaskScheduler | Công việc không được hứa chạy đúng giờ; dữ liệu pending vẫn còn |
| IOS-LC-18 | App nâng cấp phiên bản | Mở dữ liệu local cũ | Migration/đọc dữ liệu phù hợp, không tự xóa phiếu |

**Kết quả phải ghi theo thực tế**, không đánh dấu PASS bằng cách đọc code. Nếu không có iPhone thật, ghi **NOT RUN** cho các ca cần kiểm tra phần cứng hoặc chính sách background của máy thật.

### 21.2. Simulator và iPhone khác nhau thế nào?

| Nội dung | iOS Simulator | iPhone thật |
|---|---|---|
| Quan sát chuyển active/inactive/background | Hữu ích để xem logic và UI | Cần xác nhận thêm trải nghiệm thực |
| Suspend/termination do áp lực bộ nhớ | Có thể mô phỏng một số tình huống | Tương quan hơn với thực tế hệ điều hành, RAM, pin |
| BGTaskScheduler | Có công cụ debug và cơ chế mô phỏng của Xcode tùy phiên bản | Lịch hệ thống thực, có thể rất khó dự đoán |
| Quyền và tài nguyên phần cứng | Một số khả năng được mô phỏng | Camera, vị trí, sensor, trạng thái khóa thực |
| Network chuyển Wi-Fi/cellular | Có thể mô phỏng điều kiện mạng ở mức nhất định | Môi trường mạng thực tế |
| Background URLSession | Dùng để kiểm thử logic và delegate | Cần kiểm tra chính sách thực thi nền trong điều kiện thiết bị |

**Không dùng** một kết quả mô phỏng thành bằng chứng rằng hệ thống sẽ đánh thức iPhone đúng giờ trong mọi điều kiện. Tương tự, thời gian ứng dụng còn chạy sau khi background trong một lần thử không tạo thành SLA của iOS.

### 21.3. Mẫu ghi nhận

~~~text
Test ID: IOS-LC-07
Thiết bị: [iPhone model / Simulator]
iOS version: [phiên bản]
App build: [commit + version + debug/release]
Scene/window: [cửa sổ hoặc luồng đang test]
Trạng thái ban đầu: [active, form đang mở, dữ liệu đã lưu/chưa lưu]
Hành động: [Home, chuyển app, khóa máy, ...]
Callback/scenePhase quan sát: [log và thời điểm]
Kết quả dữ liệu local: [đọc được/không đọc được]
Kết quả server: [pending/synced/error hoặc không áp dụng]
Trạng thái: PASS / FAIL / BLOCKED / NOT RUN
Bằng chứng: [log, screenshot/video đã ẩn dữ liệu nhạy cảm]
~~~

### 21.4. Không nhầm “terminate” với “suspend”

Trong môi trường Simulator, công cụ command line có thể khởi chạy hoặc kết thúc một app để kiểm thử, ví dụ:

~~~bash
xcrun simctl list devices booted

# Thay Bundle ID của app mẫu:
xcrun simctl launch booted com.example.lifecyclelab

# Kết thúc app trong Simulator:
xcrun simctl terminate booted com.example.lifecyclelab
~~~

**simctl terminate** kết thúc process ứng dụng trong simulator; nó **không tương đương** iOS tự suspended process khi ở nền. Các lệnh trên là tài liệu tham khảo cho việc test trực tiếp trên Mac đã có Xcode, không phải thao tác cần chạy trong bước viết bài.

## 22. Chẩn đoán lỗi theo tầng

| Triệu chứng | Nguyên nhân có thể | Điều cần kiểm tra |
|---|---|---|
| Không thấy log inactive | Kịch bản không đi qua phase này theo cách quan sát; observer sai scope | Phiên bản iOS, scene đang theo dõi, vị trí gắn onChange |
| App liên tục gọi mạng khi quay lại | Tác vụ refresh gắn vào mỗi active không có dedupe | Repository/cache policy và concurrency |
| Mất ghi chú khi chuyển app | Chưa commit, chỉ giữ @State | Autosave theo nghiệp vụ hoặc lưu chủ động |
| App báo đã đồng bộ nhưng mạng mất | UI gắn trạng thái sai với background callback | Trạng thái queue và server acknowledgment |
| App không tiếp tục đồng bộ sau khi nền | Tác vụ foreground không đủ điều kiện chạy nền | BGTaskScheduler/background URLSession và cấu hình |
| BGTask không chạy đúng giờ | Hệ thống không cam kết thời điểm, chưa đủ điều kiện | Identifier, registration, entitlements, constraints, chính sách hệ thống |
| Không đọc được file khi iPhone bị khóa | Data Protection class và điều kiện truy cập | Chính sách file protection, thời điểm tác vụ nền |
| Camera vẫn chiếm tài nguyên khi UI không dùng | Không tách lifecycle màn hình và scene | Cleanup/session lifecycle và ownership |
| Hai cửa sổ iPad cập nhật đè nhau | State toàn cục hoặc file/database concurrency sai | Phân tách scene state, repository transaction |
| Sau force quit không được đánh thức | Hành động người dùng làm thay đổi quyền background relaunch | Không hứa background job tiếp tục; test mở lại thủ công |
| Không thấy applicationWillTerminate | Callback không được bảo đảm khi process nền bị kill | Lưu dữ liệu từ trước, không dựa callback cuối |
| App bật lại nhưng về màn hình mặc định | Chưa thiết kế state restoration | Scene state nhỏ và storage dữ liệu nghiệp vụ |
| iOS Simulator chạy nhưng iPhone khác | Hardware/permission/power/background policies | Log và bằng chứng từ thiết bị thật |

### Công cụ gợi ý

- **Xcode debug console** và **OSLog/Logger** để theo dõi callback.
- **Instruments** (ví dụ các công cụ liên quan hiệu năng/năng lượng) khi cần kiểm tra CPU, RAM, pin và hoạt động nền.
- **Xcode Devices and Simulators** để kiểm tra thiết bị và chẩn đoán app.
- **BGTaskScheduler debugging support** theo tài liệu Xcode/Apple của phiên bản đang dùng.
- **Network Link Conditioner** hoặc công cụ mô phỏng mạng phù hợp môi trường kiểm thử khi cần đánh giá điều kiện mạng.

Không in token, ghi chú phiếu thật hoặc định danh nhạy cảm vào log chỉ để đối chiếu lifecycle.

## 23. Các lỗi thiết kế cần tránh

| Sai lầm | Vì sao nguy hiểm | Hướng thay thế |
|---|---|---|
| Coi background là trạng thái chạy vô hạn | iOS có thể đình chỉ process sớm | Thiết kế queue, hệ thống background APIs |
| Giả định có onSuspend để lưu dữ liệu | Không có callback đáng tin cậy như vậy | Lưu trước khi cần, theo hành động/autosave |
| Chờ applicationWillTerminate mới commit | Không bảo đảm được gọi khi OS kill app | Commit ở repository trước khi báo thành công |
| Mỗi khi inactive đều xóa form | Gián đoạn tạm có thể kéo dài rất ngắn | Giữ state, bảo vệ dữ liệu theo UI policy |
| Mỗi active tải lại toàn bộ dữ liệu | Tăng pin/mạng và rủi ro ghi đè | Refresh policy, local-first repository |
| Đặt mọi state vào @State | Mất sau process death | Chọn SceneStorage/AppStorage/DB theo vai trò |
| Dùng SceneStorage chứa bản nháp quan trọng | Không bảo đảm lưu qua mọi kiểu kết thúc | Kho dữ liệu bền vững |
| Dùng UserDefaults để giữ refresh token | Không phải cơ chế bảo mật thích hợp | Keychain |
| Tưởng BGAppRefreshTask chạy đúng sau 15 phút | earliestBeginDate không là lịch hẹn | Chấp nhận system scheduling, hỗ trợ foreground sync |
| Dùng background mode sai mục đích | Không đáp ứng chính sách và tiêu tốn tài nguyên | Chỉ bật mode cần cho tính năng hợp lệ |
| Không gọi endBackgroundTask | Hệ thống có thể coi app dùng quá thời gian | End đúng thời điểm và hỗ trợ expiration |
| Upload ảnh lớn bằng một Task gắn View | Tác vụ có thể bị hủy/đình chỉ | Background URLSession + queue bền vững |
| Tạo nhiều worker vì có nhiều scene | Gửi trùng dữ liệu | Điều phối queue chung và idempotency |
| Đóng database toàn app khi một scene inactive | Phá hoạt động cửa sổ khác | Quản lý tài nguyên theo ownership |
| Force quit rồi xem như test suspension | Hai cơ chế khác nhau | Phân biệt background, suspended, force quit |
| Chỉ test trên Simulator | Thiếu hành vi phần cứng/power thật | Test bổ sung trên iPhone thật |
| Dùng event background để “đánh dấu synced” | Chưa có phản hồi server | Chỉ set synced sau xác nhận backend |
| Ghi file quá nặng khi vào background | Không đủ thời gian và có thể nghẽn UI | Lưu dần/transaction nhỏ từ trước |
| Kỳ vọng sceneDidDisconnect nghĩa là logout | Scene và phiên người dùng khác tầng | Quản lý authentication độc lập |

## 24. Bài tập thực hành: bảo trì ngoại tuyến trên iPhone và iPad

**Tình huống giả định:** Công ty xây ứng dụng quản lý phiếu bảo trì bằng SwiftUI, hỗ trợ iPhone và iPad. Nhân viên có thể nhập mã thiết bị, ghi chú và đính kèm ảnh. Phiếu phải được lưu local, sau đó đồng bộ về backend khi mạng cho phép. Trên iPad, ứng dụng có thể mở hai cửa sổ. Backend chỉ đánh dấu phiếu hoàn thành sau khi nhận thành công và trả phản hồi xác nhận.

Các dữ kiện:

- Nhân viên nhập phiếu **EQ-042** trên iPhone khi không có mạng.
- Sau khi bấm **Lưu trên thiết bị**, ứng dụng hiển thị **Chờ đồng bộ**.
- Người dùng khóa máy, chuyển app và một lúc sau mở lại.
- Một ảnh dung lượng lớn được đính kèm và cần upload khi phù hợp.
- Một nhân viên khác mở cùng app trên iPad với hai cửa sổ **Danh sách** và **Chi tiết**.
- Không có yêu cầu upload hoàn tất theo một thời điểm cố định khi iOS đã đưa app vào background.

### Yêu cầu

1. Vẽ sơ đồ trạng thái điển hình từ mở ứng dụng → active → inactive → background → suspended và giải thích **chuyển tiếp nào không có callback bảo đảm**.
2. So sánh hành vi **active → inactive → active** với **active → inactive → background**. Tại sao không nên xóa form trong inactive?
3. Lập bảng lựa chọn lưu state cho: ô tìm kiếm, tab đang chọn của từng cửa sổ, cấu hình chỉ dùng Wi-Fi, phiếu EQ-042 chưa đồng bộ, ảnh gốc và refresh token.
4. Viết pseudocode SwiftUI dùng **scenePhase** để dừng một animation khi inactive và kích hoạt kiểm tra trạng thái dữ liệu khi active. Tránh làm I/O nặng trong body.
5. Mô tả điểm commit bản nháp. Khi nào UI được phép báo **Đã lưu trên thiết bị** và **Đã đồng bộ**?
6. Với ảnh lớn, giải thích vì sao một async Task trong View không đủ đảm bảo upload khi app suspended. Đề xuất kiến trúc có file local, hàng đợi và background URLSession khi phù hợp.
7. Nếu nhóm gửi **BGAppRefreshTaskRequest** với **earliestBeginDate** sau 15 phút, được phép hứa với khách hàng điều gì về thời điểm xử lý?
8. Trên iPad có hai cửa sổ, tại sao không thể dùng một Boolean **appIsActive** để quyết định hủy mọi observer UI?
9. Thiết kế ít nhất sáu ca test, gồm gián đoạn tạm thời, chuyển app, lock/unlock, force quit, background task và khôi phục dữ liệu.
10. Giả sử iPhone còn trong App Switcher nhưng mở lại thì ứng dụng khởi tạo từ đầu. Hãy giải thích một khả năng và cách khôi phục đúng.

### Gợi ý tự đối chiếu

<details>
<summary>Xem hướng dẫn sau khi hoàn thành bài tập</summary>

**1.** Chuỗi điển hình có thể là **not running → inactive → active → inactive → background → suspended**. Không có callback **onSuspend**. iOS có thể kill process khi nền mà không chạy code cuối cùng.

**2.** Inactive có thể chỉ là một gián đoạn trong foreground, sau đó quay lại active. Xóa form hoặc xóa session ở inactive gây mất dữ liệu và trải nghiệm kém.

**3.** Ô tìm kiếm dùng state UI/SceneStorage phù hợp; tab từng cửa sổ dùng SceneStorage; tùy chọn Wi-Fi dùng AppStorage/UserDefaults; bản nháp và ảnh gốc dùng kho local bền vững; refresh token dùng Keychain theo chính sách.

**4.** Quan sát scenePhase qua Environment và dùng **onChange** theo đúng deployment target; tạm dừng animation ở inactive, đọc/trình bày state từ repository khi active. Không gửi network trực tiếp trong body và không tạo nhiều request không kiểm soát.

**5.** Khi thao tác ghi transaction local thực sự thành công mới báo **Đã lưu trên thiết bị — chờ đồng bộ**. Chỉ sau phản hồi server xác nhận và cập nhật database local mới báo **Đã đồng bộ**.

**6.** View có thể rời composition, process có thể suspended/killed; dùng file local, operation queue, idempotency key và background URLSession phù hợp. Không hứa transfer hoàn thành trong mọi điều kiện force quit.

**7.** Chỉ có thể nói hệ thống **không xét chạy trước thời điểm được yêu cầu** theo cơ chế của request và các điều kiện nền tảng; không hứa chạy chính xác ở phút 15 hoặc trong một khoảng trễ tối đa.

**8.** Một scene có thể inactive trong khi scene khác active. Cần quản lý state riêng từng window, còn repository chung phải hỗ trợ đồng thời và không nhân bản upload.

**9.** Ví dụ các ca IOS-LC-04, 02, 05, 07, 09/10, 11. Đo trên simulator và thiết bị thật, ghi thông tin OS, build, callback và dữ liệu sau test.

**10.** Process có thể đã bị iOS kết thúc để thu hồi tài nguyên. Việc một app còn xuất hiện trong App Switcher không bảo đảm RAM còn. Cần khôi phục state UI từ cơ chế restoration phù hợp và dữ liệu quan trọng từ storage bền vững.

</details>

## 25. Checklist triển khai

- [ ] Phân biệt được active, inactive, background, suspended và not running.
- [ ] Biết suspended **không** là một giá trị của scenePhase và không có callback cuối đáng tin cậy.
- [ ] Đã xác định phần logic nào thuộc application, scene/window và view.
- [ ] SwiftUI dùng scenePhase và onChange với cú pháp phù hợp phiên bản iOS.
- [ ] UIKit dùng UISceneDelegate cho xử lý vòng đời scene khi project đã cấu hình scene.
- [ ] Không khởi chạy công việc nặng hoặc network loop trong body của SwiftUI View.
- [ ] Không tự động xóa form/session khi inactive hoặc background.
- [ ] Bản nháp được lưu ở repository/database bền vững khi có yêu cầu; lỗi ghi được báo rõ.
- [ ] UI phân biệt đã lưu local, chờ đồng bộ, lỗi và đã được server xác nhận.
- [ ] Không phụ thuộc applicationWillTerminate để lưu dữ liệu.
- [ ] UI state nhỏ dùng State/SceneStorage; preference dùng UserDefaults; bí mật dùng Keychain.
- [ ] Tài nguyên camera/vị trí/animation được quản lý theo vòng đời và quyền thật.
- [ ] BGTaskScheduler được cấu hình handler/identifier/capability phù hợp, không đặt SLA chạy chính xác.
- [ ] Truyền tải nền lớn dùng cơ chế URLSession thích hợp, có queue và xử lý lỗi.
- [ ] Nếu dùng beginBackgroundTask, có cơ chế hết hạn và endBackgroundTask chính xác.
- [ ] Đã xét iPad multi-window và không đóng tài nguyên global vì một scene inactive.
- [ ] Đã kiểm thử trên Simulator lẫn iPhone, kèm các điều kiện nền, khóa màn hình và force quit.
- [ ] Báo cáo test chứa callback quan sát, trạng thái storage/server và kết quả PASS/FAIL/BLOCKED/NOT RUN.
- [ ] Log và tài liệu test không làm lộ token, thông tin khách hàng hoặc file nhạy cảm.

## 26. Tài liệu tham khảo để đối chiếu khi triển khai

Khi áp dụng vào sản phẩm, cần kiểm tra tài liệu chính thức tương ứng **deployment target**, **phiên bản Xcode**, loại capability và background mode:

- [Apple Developer — Managing your app's life cycle](https://developer.apple.com/documentation/uikit/managing-your-app-s-life-cycle): mô hình trạng thái và sự kiện vòng đời ứng dụng.
- [Apple Developer — ScenePhase](https://developer.apple.com/documentation/swiftui/scenephase): active, inactive và background trong SwiftUI.
- [Apple Developer — UISceneDelegate](https://developer.apple.com/documentation/uikit/uiscenedelegate): callback lifecycle theo scene trong UIKit.
- [Apple Developer — Extending your app's background execution time](https://developer.apple.com/documentation/uikit/extending-your-app-s-background-execution-time): yêu cầu execution time ngắn trong background.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): lập lịch background refresh/processing theo điều kiện iOS.
- [Apple Developer — URLSessionConfiguration.background](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)): background network transfers.
- [Apple Developer — Preserving your app's UI across launches](https://developer.apple.com/documentation/uikit/preserving-your-app-s-ui-across-launches): hướng dẫn state restoration cho UIKit.

**Kết luận:** **Active** là lúc app/scene sẵn sàng tương tác; **inactive** là trạng thái gián đoạn hoặc chuyển tiếp trong foreground; **background** có thể cho phép một ít công việc theo chính sách; **suspended** nghĩa là process không được thực thi và **không có callback bảo đảm để “lưu lần cuối”**. Thiết kế ứng dụng iOS đúng không đặt sự an toàn của dữ liệu vào thời điểm scene chuyển nền: dữ liệu quan trọng phải được lưu chủ động, công việc dài dùng API nền phù hợp và kết quả đồng bộ chỉ được công nhận sau xác nhận thực tế từ hệ thống đích. Những trách nhiệm này vẫn tồn tại khi ứng dụng được xây native SwiftUI/UIKit hoặc chia sẻ logic với Android qua framework đa nền tảng.
