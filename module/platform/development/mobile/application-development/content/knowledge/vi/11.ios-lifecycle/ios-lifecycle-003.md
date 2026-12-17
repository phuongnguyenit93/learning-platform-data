# Lưu dữ liệu khi ứng dụng chuyển trạng thái hoặc có nguy cơ bị kết thúc

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả sự khác nhau giữa **scene lifecycle**, **application lifecycle** và **sự tồn tại của process** trên iOS/iPadOS.
- Nhận biết khi nào ứng dụng chuyển **active → inactive → background → suspended**, và vì sao **không thể trông chờ một callback trước mọi lần bị kết thúc**.
- Phân loại dữ liệu thành trạng thái UI tạm thời, trạng thái điều hướng, tùy chọn nhỏ, dữ liệu nghiệp vụ, tệp đính kèm và bí mật.
- Chọn vị trí lưu thích hợp: **SwiftUI state/SceneStorage/AppStorage**, **UserDefaults**, **Keychain**, **SwiftData/Core Data/SQLite** và thư mục tệp trong sandbox.
- Thiết kế quy trình **lưu sớm**, tự lưu theo thay đổi, lưu khi người dùng xác nhận và kiểm tra lỗi ghi; chỉ dùng tín hiệu chuyển nền để hoàn tất những việc còn kịp làm.
- Giải thích vai trò và giới hạn của **beginBackgroundTask**, **BGTaskScheduler** và **background URLSession**.
- Thực hiện kiểm thử khôi phục bản nháp, ảnh, hàng đợi đồng bộ sau thay đổi scene, gián đoạn mạng, khóa máy, đóng tiến trình và mở lại.

## 1. Đặt vấn đề: người dùng không phân biệt vì sao ứng dụng biến mất

Trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng iOS có thể cho kỹ thuật viên nhập phiếu bảo trì, chụp ảnh, làm việc ngoại tuyến và gửi dữ liệu lên máy chủ khi có cơ hội. Người dùng kỳ vọng dữ liệu đã nhập và xác nhận lưu không bị mất dù họ nhận cuộc gọi, khóa màn hình, mở ứng dụng khác hoặc iOS thu hồi tiến trình để giải phóng tài nguyên.

Nhưng đối với hệ điều hành, các tình huống này **không giống nhau**:

- Scene đang tương tác bị che bởi thông báo hoặc chuyển sang trạng thái inactive.
- Scene vào background, trong khi ứng dụng vẫn có thể còn một scene khác đang hiển thị trên iPad.
- Toàn ứng dụng ở nền, sau đó bị **suspend** và không còn thực thi mã theo cách thông thường.
- iOS kết thúc process vì cần tài nguyên, lỗi crash hoặc một nguyên nhân khác.
- Người dùng chủ động buộc thoát ứng dụng từ giao diện đa nhiệm.
- Ứng dụng được mở lại bằng scene mới, deep link hoặc một cơ chế được nền tảng cho phép.

**Không có callback “ứng dụng chắc chắn sắp bị kill, hãy ghi mọi dữ liệu ngay” đáng tin cho tất cả các trường hợp.** Vì vậy, muốn giữ dữ liệu, ứng dụng phải lưu **trước khi rủi ro xảy ra**, chứ không dựa vào một callback kết thúc.

### 1.1. Tình huống xuyên suốt

Nhóm phát triển ứng dụng **Field Inspection** với các thao tác:

1. Người dùng mở phiếu thiết bị **EQ-204**.
2. Nhập ghi chú và chụp hai ảnh minh chứng.
3. Bấm **Lưu nháp** khi chưa có mạng.
4. Chuyển sang ứng dụng khác; iOS suspend rồi có thể chấm dứt process.
5. Người dùng mở lại Field Inspection, xem phiếu và chọn **Hoàn tất**.
6. Hệ thống thử đồng bộ khi có mạng và điều kiện nền cho phép.

Điều kiện nghiệm thu: nếu ứng dụng đã báo **“Đã lưu trên thiết bị”**, mở lại phải thấy bản ghi và những tệp ảnh đã được lưu; nếu server chưa xác nhận, UI không được hiển thị **“Đã đồng bộ”**.

## 2. Phân biệt scene, app và process trên iOS

Một ứng dụng SwiftUI hiện đại thường có một hoặc nhiều **scene**. Một scene đại diện cho một phiên trình bày giao diện, có thể nằm trong một cửa sổ. Trên iPadOS, nhiều cửa sổ của cùng ứng dụng có thể có trạng thái riêng.

**Ứng dụng/process** là môi trường thực thi chứa mã và dữ liệu trong RAM. Một process có thể chứa nhiều scene và các đối tượng dịch vụ/khung xử lý. iOS có thể tạm ngừng hoặc kết thúc process theo điều kiện; scene có thể được tạo lại khi app được dùng tiếp.

| Khái niệm | Đơn vị | Ví dụ | Không nên nhầm với |
| --- | --- | --- | --- |
| **Scene** | Một phiên giao diện/cửa sổ | Cửa sổ nhập phiếu trên iPad | Toàn bộ process ứng dụng |
| **Scene phase** | Trạng thái tương tác của scene | active, inactive, background | Lệnh hủy process |
| **UIApplication / app lifecycle** | Trạng thái và các sự kiện cấp ứng dụng theo UIKit | App vào nền, trở lại foreground | Bảo đảm còn thời gian chạy mã |
| **Process** | Tiến trình thực thi | Chứa các scene, singleton, tác vụ trong RAM | Cơ sở dữ liệu hay tệp bền vững |
| **Persistence** | Dữ liệu đã ghi vào kho phù hợp | Draft trong DB, ảnh trong Application Support | Biến @State hoặc singleton |

**Hệ quả:** một scene chuyển background chưa chắc toàn bộ ứng dụng vào nền; một scene bị đóng chưa chắc process bị kết thúc. Ngược lại, khi process bị hệ thống kết thúc, mọi biến RAM của các scene và đối tượng hiện có đều không còn.

### 2.1. Trạng thái scene

SwiftUI cung cấp **scenePhase** để phản ánh các trạng thái chính:

| Phase | Ý nghĩa | Điều nên cân nhắc |
| --- | --- | --- |
| **active** | Scene đang hoạt động và có thể nhận tương tác | Hiển thị dữ liệu mới, kiểm tra dữ liệu cần làm mới |
| **inactive** | Scene đang chuyển tiếp hoặc tạm không nhận tương tác trực tiếp | Tạm hoạt động nhạy cảm, ghi nhận trạng thái cần thiết; không coi đây luôn là background |
| **background** | Scene không còn ở foreground | Hoàn tất ghi nhỏ đang chờ nếu có cơ hội; giảm tài nguyên; không khởi động upload dài không được phép |

Một thông báo hoặc giao diện hệ thống có thể khiến scene tạm **inactive** rồi trở lại **active** mà app không thực sự bị suspend. Do đó, đừng tạo bản nháp mới hoặc đăng xuất người dùng mỗi lần thấy inactive.

### 2.2. Process sống lâu hơn scene nhưng không sống mãi

Khi người dùng rời app:

~~~mermaid
flowchart TD
    A["Scene active"] --> B["Scene inactive"]
    B --> C["Scene background"]
    C --> D["App có thể bị suspend"]
    D --> E{"iOS tiếp tục giữ process?"}
    E -->|Có| F["Người dùng quay lại; có thể resume"]
    E -->|Không| G["Process bị kết thúc; RAM mất"]
    G --> H["Một process mới khi được khởi chạy lại"]
    F --> I["Khôi phục UI từ nguồn dữ liệu phù hợp"]
    H --> I
~~~

Sơ đồ chỉ minh họa một luồng thường gặp; không phải mọi lần chuyển app đều đi đủ từng bước. **Suspended** nghĩa là app thường không còn được lập lịch thực thi mã thường xuyên; nó có thể vẫn chiếm RAM trong một khoảng thời gian. iOS không cần đánh thức app chỉ để thông báo nó sắp bị hủy.

## 3. Callback UIKit và quan sát trạng thái SwiftUI

Tùy kiến trúc và phiên bản iOS, ứng dụng có thể dùng **UIApplicationDelegate**, **UISceneDelegate**, **SwiftUI App** hoặc phối hợp các cơ chế này. Điều cốt yếu không phải chọn một callback “mạnh nhất”, mà là biết **mỗi callback phản ánh điều gì và không bảo đảm điều gì**.

### 3.1. UIKit: sự kiện theo application

Các callback thường gặp:

| UIKit callback | Vai trò | Lưu ý |
| --- | --- | --- |
| **application(_:didFinishLaunchingWithOptions:)** | Khởi tạo ứng dụng khi khởi chạy | Không đồng nghĩa có scene UI active |
| **applicationDidEnterBackground(_:)** | App đã vào background trong luồng tương ứng | Chỉ có thời gian hạn chế; không chờ để bắt đầu ghi toàn bộ phiếu |
| **applicationWillEnterForeground(_:)** | App chuyển từ nền hướng tới foreground | Có thể kiểm tra trạng thái lưu và refresh phù hợp |
| **applicationWillTerminate(_:)** | Callback khi app sắp kết thúc trong **một số trường hợp** | **Không được đảm bảo** khi app đang suspended hoặc bị hệ thống kết thúc bất ngờ |
| **applicationDidReceiveMemoryWarning(_:)** | Tín hiệu áp lực bộ nhớ trong tình huống hỗ trợ | Không phải thông báo chắc chắn sắp kill |

Với ứng dụng dùng scene lifecycle, **một số callback cấp ứng dụng không được gọi như các app không dùng scene**; các sự kiện tương ứng được gửi ở cấp scene. Không triển khai đồng thời rồi giả định cả hai callback luôn chạy cho cùng sự kiện.

### 3.2. UIKit: sự kiện theo scene

Khi ứng dụng quản lý UI bằng **UISceneDelegate**, có những callback như:

- **sceneDidBecomeActive(_:)**: scene chuyển vào trạng thái active.
- **sceneWillResignActive(_:)**: scene chuẩn bị rời active.
- **sceneWillEnterForeground(_:)**: scene chuyển từ background về foreground.
- **sceneDidEnterBackground(_:)**: scene chuyển vào background.
- **sceneDidDisconnect(_:)**: scene bị ngắt kết nối; không đồng nghĩa process đã chết hoặc app bị hủy.

Trên iPad có hai cửa sổ cùng ứng dụng, một scene có thể đi background trong khi scene còn lại active. Nếu tất cả dữ liệu đang chỉnh sửa chỉ nằm trong một singleton, hai cửa sổ dễ ghi đè lẫn nhau.

### 3.3. SwiftUI: quan sát scenePhase

SwiftUI có môi trường **scenePhase**, cho phép quan sát phase của một scene. Ví dụ với dạng API onChange có hai tham số dành cho mục tiêu iOS hỗ trợ tương ứng:

~~~swift
import SwiftUI

struct InspectionEditorView: View {
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        Text("Phiếu kiểm tra")
            .onChange(of: scenePhase) { oldPhase, newPhase in
                switch newPhase {
                case .active:
                    print("Scene active")
                case .inactive:
                    print("Scene inactive")
                case .background:
                    print("Scene background")
                @unknown default:
                    break
                }
            }
    }
}
~~~

Trong ví dụ, **oldPhase** chưa được dùng vì chỉ minh họa quan sát. Dạng onChange nhận hai tham số là API có điều kiện phiên bản; nếu target triển khai các iOS cũ hơn, cần dùng overload tương thích do SDK cung cấp. Code có thể hoạt động trong Simulator để quan sát, nhưng không minh chứng app có thời gian lưu dữ liệu sau mỗi sự kiện.

**Không dùng print phase làm cơ chế lưu.** Một log background chứng minh bạn nhận được callback lần đó, không chứng minh mọi lần kill đều gửi callback và không chứng minh dữ liệu đã được ghi vào đĩa.

## 4. Rủi ro: callback chuyển nền không phải điểm lưu duy nhất

Hãy phân biệt ba mốc:

1. **Người dùng thay đổi dữ liệu:** cần cập nhật trạng thái nhập trong UI; dữ liệu có thể chưa bền vững.
2. **Ứng dụng ghi thành công vào kho bền vững:** mới được nói “Đã lưu trên thiết bị” theo hợp đồng sản phẩm.
3. **iOS gửi callback inactive/background:** là cơ hội để giảm tài nguyên hoặc hoàn tất việc nhỏ còn dang dở, **không phải thời hạn được bảo đảm để lưu toàn bộ dữ liệu chưa lưu**.

### 4.1. Các trường hợp không thể trông chờ onTerminate

- iOS kết thúc process khi app đã suspended.
- App crash hoặc bị kết thúc đột ngột trong lúc ghi dữ liệu.
- Người dùng chủ động buộc thoát ứng dụng; không nên giả định callback termination sẽ chạy đầy đủ.
- Thiết bị hết pin hoặc tắt bất ngờ.
- Bộ nhớ bị thu hồi trong tình huống framework không còn cơ hội gọi code app.

Vì vậy, callback **applicationWillTerminate** không phù hợp làm đường ghi cuối cho phiếu/ảnh quan trọng. Trước khi app chuyển nền, dữ liệu phải đã được lưu theo mốc thích hợp.

### 4.2. Không phải mọi inactive đều cần ghi đồng bộ tức thì

Tạm rời active có thể xảy ra nhiều lần trong một phiên (notification, dialog quyền, Control Center). Nếu mỗi sự kiện đều ép ghi hàng megabyte đồng bộ trên main thread, app dễ giật/đóng băng.

Thay vì thế:

- Lưu thay đổi quan trọng theo **mốc nghiệp vụ** như bấm Lưu nháp/Hoàn tất.
- Với ô nhập cần autosave, dùng **debounce hoặc batch có kiểm soát**, nhưng xác định rõ cửa sổ rủi ro cho những ký tự chưa được commit.
- Ghi từ repository qua bất đồng bộ phù hợp, tránh chặn UI.
- Khi scene vào background, yêu cầu **flush best-effort** đối với thay đổi nhỏ còn chờ; không phụ thuộc riêng vào flush đó.
- Luôn công bố trạng thái “Đang lưu”, “Đã lưu” và “Lưu thất bại” dựa trên kết quả thực.

## 5. Chọn nơi lưu theo loại dữ liệu

Các cơ chế lưu trữ không tương đương và không nên thay cho nhau tùy tiện.

| Loại dữ liệu | Ví dụ | Nơi lưu/công cụ nên cân nhắc | Lưu ý |
| --- | --- | --- | --- |
| **UI state thoáng qua** | Mở sheet, animation, con trỏ | @State, @StateObject, Observable model | Có thể mất khi scene/process bị tạo lại |
| **Trạng thái một scene nhỏ** | Tab đang mở, draft ID ở cửa sổ này | @SceneStorage theo nhu cầu | Không phải kho bền vững cho phiếu quan trọng |
| **Tùy chọn nhỏ, không nhạy cảm** | Giao diện sáng/tối, bộ lọc mặc định | @AppStorage / UserDefaults | Không dùng cho ảnh, database lớn hoặc token bảo mật |
| **Dữ liệu nghiệp vụ** | Phiếu, hàng đợi gửi, trạng thái kiểm tra | SwiftData/Core Data/SQLite hoặc kho bền vững thích hợp | Cần transaction, migration và xử lý xung đột |
| **Tệp người dùng/đính kèm** | Ảnh minh chứng, PDF, ghi âm | Documents/Application Support hoặc nơi phù hợp trong sandbox | Liên kết metadata, lưu tệp có kiểm soát, lỗi dung lượng |
| **Tệp có thể tải lại** | Thumbnail cache, nội dung đã có trên server | Caches nếu được phép tái tạo | Hệ thống có thể dọn cache |
| **Bí mật, thông tin xác thực** | Refresh token, secret nhỏ | Keychain với chính sách truy cập thích hợp | Không đưa vào UserDefaults hoặc log |
| **Nguồn dữ liệu từ backend** | Phiếu đã xác nhận, quyền người dùng | Backend + bản sao local theo hợp đồng | Phân biệt bản ghi đang chờ và đã được server chấp nhận |

### 5.1. @State, @SceneStorage, @AppStorage khác nhau

**@State** lưu trạng thái cục bộ cho một cây giao diện trong thời gian tồn tại tương ứng; không cam kết phục hồi sau process death.

**@SceneStorage** hỗ trợ giữ một số trạng thái nhỏ riêng của scene, hữu ích khi khôi phục UI trong các luồng hệ thống hỗ trợ. Không dùng nó như cơ sở dữ liệu nghiệp vụ hoặc bảo đảm khôi phục trong **mọi** trường hợp force quit/reinstall.

**@AppStorage** là một giao diện SwiftUI tới UserDefaults dành cho tùy chọn nhỏ. Cơ chế này không có các hợp đồng transaction/xung đột của một database, và không được thiết kế để bảo vệ token bí mật.

Ví dụ trạng thái giao diện:

~~~swift
import SwiftUI

struct InspectionListView: View {
    @SceneStorage("selectedDraftID") private var selectedDraftID = ""
    @AppStorage("showCompleted") private var showCompleted = false

    var body: some View {
        VStack {
            Toggle("Hiển thị phiếu đã hoàn thành", isOn: $showCompleted)
            Text("Phiếu đang chọn: \(selectedDraftID)")
        }
    }
}
~~~

**selectedDraftID** chỉ là tham chiếu để khôi phục UI. Khi scene xuất hiện trở lại, ứng dụng phải tra cứu repository để xác nhận phiếu còn tồn tại và người dùng vẫn có quyền xem.

### 5.2. Documents, Application Support, Caches và tmp

Các thư mục sandbox có ý nghĩa khác nhau:

- **Documents**: dữ liệu/tài liệu do người dùng tạo, cần quản lý theo chính sách sao lưu và khả năng truy cập phù hợp.
- **Application Support**: dữ liệu hỗ trợ nội bộ app như database, catalog đã tạo hoặc tệp nghiệp vụ không cần hiển thị như tài liệu trong Files.
- **Caches**: dữ liệu tái tạo được; iOS có thể dọn khi cần dung lượng.
- **tmp**: tệp tạm thời có vòng đời ngắn; không dùng làm nơi lưu duy nhất cho ảnh hoặc bản nháp đã xác nhận.

Chính sách backup/iCloud, phân loại tệp và bảo vệ dữ liệu có thể thay đổi theo nguồn gốc và cấu hình. Đừng đánh đồng **Documents luôn là dữ liệu tự động được sao lưu** hoặc **Application Support luôn không được sao lưu**: cần cấu hình theo chính sách sản phẩm và kiểm tra thực tế.

## 6. Chiến lược lưu dữ liệu: ghi theo nghiệp vụ trước, lifecycle sau

Thiết kế một dòng dữ liệu từ lúc người dùng nhập tới lúc hệ thống xác nhận:

~~~mermaid
flowchart TD
    INPUT["Người dùng chỉnh sửa phiếu"] --> MEMORY["UI state chưa commit"]
    MEMORY --> TRIGGER{"Đến mốc lưu?"}
    TRIGGER -->|Chưa| INPUT
    TRIGGER -->|Có| VALID["Kiểm tra dữ liệu và chuẩn hóa"]
    VALID --> STORE["Repository ghi dữ liệu + metadata"]
    STORE --> RESULT{"Commit thành công?"}
    RESULT -->|Có| SAVED["UI: Đã lưu trên thiết bị"]
    RESULT -->|Không| ERROR["UI: Chưa lưu được, giữ dữ liệu đang nhập và hướng dẫn xử lý"]
    SAVED --> OUTBOX["Nếu cần: giữ ý định đồng bộ trong outbox"]
    OUTBOX --> SYNC["Thử gửi khi đủ điều kiện"]
    SYNC --> ACK{"Backend đã xác nhận?"}
    ACK -->|Có| DONE["UI: Đã đồng bộ"]
    ACK -->|Chưa| RETRY["Giữ chờ/đối soát/thử lại"]
~~~

### 6.1. Ba thời điểm lưu cần thiết kế riêng

| Mốc | Ví dụ | Yêu cầu |
| --- | --- | --- |
| **Autosave có kiểm soát** | Người dùng dừng gõ một khoảng ngắn | Có thể debounce, nhưng cần minh bạch về dữ liệu chưa lưu |
| **Lưu nháp rõ ràng** | Người dùng nhấn Lưu | Chỉ xác nhận sau khi ghi thành công vào kho bền vững |
| **Chuyển scene vào background** | Người dùng bấm Home | Có thể flush những thay đổi nhỏ còn chờ, mang tính best-effort |

Một autosave sau mỗi lần gõ có thể gây nhiều I/O; một autosave chỉ sau vài chục giây có nguy cơ mất nhiều ký tự nếu process chết sớm. Chọn ngưỡng theo giá trị dữ liệu và hiệu năng thiết bị, sau đó đo thực tế. Nếu người dùng nhấn nút **Lưu nháp**, ứng dụng phải có **kết quả commit** thay vì chỉ lên lịch lưu rồi lập tức hiển thị thành công.

### 6.2. Tránh ghi đè do các thao tác lưu hoàn thành lệch thứ tự

Ví dụ người dùng nhập “Kiểm tra ổ trục”, rồi sửa thành “Kiểm tra ổ trục phía trái”. Nếu hai thao tác lưu chạy đồng thời mà bản cũ hoàn thành sau bản mới, dữ liệu cuối có thể bị **ghi lùi**.

Các hướng xử lý:

1. Đưa thao tác ghi qua một **actor hoặc hàng đợi tuần tự** khi trong cùng process.
2. Ghi theo **revision/version** và không chấp nhận phiên bản cũ ghi đè phiên bản mới.
3. Với database, dùng giao dịch hoặc điều kiện cập nhật theo version.
4. Khi có app extension/nhiều process, cần cơ chế phối hợp cấp storage, không chỉ actor nằm trong một process.

**Có cơ chế debouncing không đồng nghĩa tự giải quyết concurrency.** Debounce giúp giảm số lần lưu, còn ordering/transaction là trách nhiệm riêng.

## 7. Ví dụ Swift: lưu một bản nháp vào tệp JSON

Ví dụ sau minh họa một kho tệp đơn giản để làm rõ điểm commit và việc khôi phục sau khi process mới được tạo. Nó không thay thế database thực khi có nhiều phiếu hoặc ảnh lớn.

### 7.1. Model và actor lưu tệp

~~~swift
import Foundation

struct InspectionDraft: Codable, Identifiable {
    let id: UUID
    var deviceCode: String
    var notes: String
    var photoNames: [String]
    var updatedAt: Date
}

actor DraftFileStore {
    private let fileURL: URL

    init(fileURL: URL) {
        self.fileURL = fileURL
    }

    func save(_ draft: InspectionDraft) throws {
        let data = try JSONEncoder().encode(draft)
        let folder = fileURL.deletingLastPathComponent()

        try FileManager.default.createDirectory(
            at: folder,
            withIntermediateDirectories: true
        )
        try data.write(to: fileURL, options: .atomic)
    }

    func load() throws -> InspectionDraft? {
        guard FileManager.default.fileExists(atPath: fileURL.path) else {
            return nil
        }

        let data = try Data(contentsOf: fileURL)
        return try JSONDecoder().decode(InspectionDraft.self, from: data)
    }
}
~~~

Để tạo đường dẫn từ container của ứng dụng, caller có thể sử dụng **FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)** rồi thêm thư mục/tên file phù hợp. Nên xây một hàm quản lý đường dẫn, kiểm tra thất bại và không hardcode tuyệt đối đường dẫn sandbox của một thiết bị.

**Những giới hạn cần hiểu:**

- **.atomic** giúp ghi qua tệp tạm và thay thế nội dung theo cách hệ thống hỗ trợ, giảm nguy cơ thấy tệp bị ghi một phần. Nó không biến nhiều file ảnh và một database thành **một transaction toàn cục**, không phải lời bảo đảm không bao giờ mất dữ liệu nếu thiết bị đột ngột mất điện.
- **actor** giúp tuần tự hóa phương thức của store trong cùng một process, nhưng không tự xử lý hai process hoặc extension cùng truy cập file.
- Mẫu này chỉ quản lý **một file JSON**. Khi cần nhiều bản nháp, tìm kiếm, lọc, relation và giao dịch outbox, dùng **SwiftData/Core Data/SQLite** hoặc kho bền vững được thiết kế phù hợp.
- **photoNames** chỉ lưu tên/tham chiếu tệp. Ảnh thật phải được ghi bền vững riêng và kiểm tra tồn tại khi khôi phục.
- Trong ứng dụng thật, xử lý lỗi JSON không hợp lệ, schema thay đổi, lỗi quyền/tệp và lưu dữ liệu nhạy cảm.

### 7.2. UI gọi ghi và chờ kết quả

Một quy tắc UI quan trọng: lời gọi save bất đồng bộ chỉ được coi thành công **sau khi hàm save kết thúc không lỗi**.

~~~swift
func saveDraftAndReport(
    store: DraftFileStore,
    draft: InspectionDraft
) async -> String {
    do {
        try await store.save(draft)
        return "Đã lưu trên thiết bị"
    } catch {
        return "Chưa lưu được: kiểm tra dung lượng hoặc thử lại"
    }
}
~~~

Đây là ví dụ tập trung vào hợp đồng kết quả. Trong UI thực, có thể biểu diễn kết quả bằng enum/state thay vì trả chuỗi, không hiển thị nội dung lỗi nội bộ nhạy cảm, và vẫn giữ nội dung chưa lưu trong bộ nhớ giao diện để người dùng quyết định cách xử lý.

### 7.3. Khôi phục khi process được tạo lại

~~~swift
func restoreDraft(store: DraftFileStore) async -> InspectionDraft? {
    do {
        return try await store.load()
    } catch {
        // Ghi nhận lỗi bằng hệ thống log không lộ dữ liệu.
        // Hiển thị khả năng phục hồi phù hợp thay vì tạo phiếu mới im lặng.
        return nil
    }
}
~~~

Trong production, cần phân biệt **không có bản nháp** với **có bản nháp nhưng không đọc được**. Mẫu trên rút gọn nên trả nil cho cả hai; UI thật nên dùng kiểu kết quả phân biệt các trường hợp để không âm thầm xóa hoặc ghi đè file lỗi.

## 8. Quan sát background để flush: vì sao chỉ là lớp bảo vệ bổ sung?

Trong SwiftUI, có thể dùng **scenePhase** để yêu cầu ghi những thay đổi nhỏ còn chờ:

~~~swift
import SwiftUI

struct DraftEditorShell: View {
    @Environment(\.scenePhase) private var scenePhase
    let flushPendingChanges: () async -> Void

    var body: some View {
        Text("Biên tập phiếu")
            .onChange(of: scenePhase) { _, newPhase in
                if newPhase == .background {
                    Task {
                        await flushPendingChanges()
                    }
                }
            }
    }
}
~~~

Ví dụ yêu cầu biến thể **onChange** có sẵn theo deployment target đang dùng. Trong môi trường Swift concurrency có actor isolation, hàm flush và state owner cần được thiết kế để cập nhật UI trên MainActor và ghi dữ liệu ở actor/kho chuyên trách.

**Không sử dụng snippet này làm bảo đảm lưu dữ liệu duy nhất.** Task được khởi tạo khi scene chuyển background có thể **không có đủ thời gian để chạy xong**. iOS có thể suspend process trước khi I/O hoàn tất; trường hợp kill đột ngột thậm chí không có callback để tạo Task.

Trong thiết kế tốt, flush lúc background là **một nỗ lực cuối mang tính phụ trợ** cho autosave và mốc Lưu nháp đã có sẵn. Khi có lỗi flush, ứng dụng không được tạo trạng thái thành công giả.

### 8.1. Có nên flush khi inactive?

Inactive có thể chỉ kéo dài vài giây do giao diện hệ thống. Với dữ liệu cần bảo vệ cao, có thể yêu cầu ghi sớm hơn, nhưng phải cân nhắc I/O và chuyển tiếp thường xuyên. Quy tắc sản phẩm nên nêu rõ:

- Dữ liệu nào luôn được lưu khi người dùng xác nhận.
- Dữ liệu nào được autosave trong khi nhập.
- Dữ liệu nào có thể chấp nhận mất nếu chưa được lưu và UI thông báo thế nào.
- Chuyển background là tín hiệu bổ sung, không thay thế hai mốc trên.

## 9. Hoàn tất một việc ngắn khi app vào nền

UIKit cung cấp API yêu cầu **thời gian chạy nền hữu hạn** khi ứng dụng cần hoàn tất một tác vụ đang diễn ra trong điều kiện được phép, thường thông qua **beginBackgroundTask(withName:expirationHandler:)** và **endBackgroundTask(_:)**.

Ý nghĩa:

1. Ứng dụng đã bắt đầu một tác vụ hợp lệ, ví dụ hoàn tất một ghi tệp nhỏ còn dang dở.
2. Có thể yêu cầu một lượng thời gian bổ sung **có giới hạn** khi chuyển nền.
3. Hệ thống có thể gọi **expiration handler** khi khoảng thời gian sắp hết; code phải nhanh chóng giải phóng yêu cầu và dừng/điều chỉnh công việc phù hợp.
4. Ứng dụng phải gọi **endBackgroundTask** khi hoàn tất hoặc hết hạn để không bị coi lạm dụng thời gian nền.

**Đây không phải “khóa giữ app sống” và không bảo đảm thêm một số giây cố định trong mọi hoàn cảnh.** Nếu task vẫn chưa hoàn tất khi iOS suspend/kết thúc process, dữ liệu chưa commit có thể mất. Nếu công việc yêu cầu upload nhiều ảnh hoặc thực hiện lâu, cần chọn cơ chế truyền tải/nền khác phù hợp.

### 9.1. Luồng thiết kế với thời gian hữu hạn

~~~mermaid
sequenceDiagram
    participant UI as Scene / app
    participant STORE as Repository
    participant OS as iOS
    UI->>STORE: Ghi bản nháp khi người dùng bấm Lưu
    STORE-->>UI: Commit thành công hoặc lỗi
    UI->>OS: Scene/app vào background
    UI->>OS: Nếu cần, xin thời gian hữu hạn cho việc ngắn
    alt Có cơ hội hoàn tất
        UI->>STORE: Flush phần việc nhỏ còn chờ
        STORE-->>UI: Kết thúc
        UI->>OS: endBackgroundTask
    else Hết thời gian
        OS-->>UI: Expiration handler nếu được thực thi
        UI->>OS: Kết thúc yêu cầu, dừng an toàn
    end
~~~

Sơ đồ thể hiện **yêu cầu hợp tác với OS**, không cam kết rằng handler luôn được gọi hoặc việc ghi chắc chắn được hoàn tất. Repository nên chịu được lần ghi lại sau khi app khởi động mới.

## 10. Công việc dài/không gấp: BGTaskScheduler và background URLSession

Không nên cố upload cả thư viện ảnh hoặc xử lý dữ liệu lớn trong callback background. iOS có các cơ chế chuyên biệt, mỗi cơ chế có giới hạn:

| Nhu cầu | Công cụ nên đánh giá | Giới hạn |
| --- | --- | --- |
| Xử lý ngắn đang diễn ra khi rời foreground | beginBackgroundTask | Thời gian có hạn, không bảo đảm hoàn tất |
| Làm mới dữ liệu có thể hoãn | BGAppRefreshTask / BGTaskScheduler khi phù hợp | OS quyết định thời điểm; phụ thuộc điều kiện và mức sử dụng |
| Xử lý nặng hơn có thể hoãn | BGProcessingTask theo điều kiện API | Cần cấu hình đúng, có thể bị hủy, không chạy theo đồng hồ cố định |
| Upload/download được hỗ trợ theo cơ chế nền | **URLSession background configuration** | Có quy tắc truyền tải và hồi báo riêng; không thay toàn bộ logic ứng dụng |
| Công việc chỉ khi app đang active | URLSession/coroutine tương đương Swift concurrency theo scope phù hợp | Có thể bị hủy khi scene/process thay đổi |

### 10.1. BGTaskScheduler không thay thế kho dữ liệu

Để dùng BGTaskScheduler, tùy loại tác vụ và phiên bản hệ điều hành cần:

- Đăng ký task identifier và handler ở thời điểm được API yêu cầu.
- Khai báo **BGTaskSchedulerPermittedIdentifiers** trong Info.plist khi cần.
- Bật Background Modes phù hợp khi API/task type yêu cầu.
- Đặt điều kiện thực thi thích hợp, không hứa chính xác thời điểm.
- Xử lý expiration/cancellation, retry và việc kiểm tra yêu cầu còn chờ.

**iOS có thể không chạy task ngay sau khi có Internet** hoặc có thể dừng task giữa chừng. UI cần tiếp tục hiển thị “Chờ đồng bộ” nếu máy chủ chưa xác nhận. Việc scheduler đã nhận yêu cầu **không phải bằng chứng backend đã nhận dữ liệu**.

### 10.2. Background URLSession cho chuyển tệp

Với những thao tác upload/download được nền tảng hỗ trợ, **URLSessionConfiguration.background(withIdentifier:)** cho phép hệ thống xử lý việc truyền tải theo cơ chế riêng. Cần thiết kế:

1. Nhận diện session và task bằng identifier ổn định.
2. Đáp ứng yêu cầu về **nguồn tệp** khi upload trong background; không giả định một Data upload chạy giống truyền tải nền từ file.
3. Xử lý callback và kết quả khi ứng dụng được hệ thống khởi tạo lại theo điều kiện.
4. Không coi thông báo hoàn tất truyền tải là đồng nghĩa **nghiệp vụ đã commit** nếu server còn cần xác nhận/xử lý.
5. Xác định hành vi khi người dùng force quit, mạng chập chờn hoặc thiết bị bị khóa.

Background URLSession không có nghĩa app tự do chạy bất kỳ mã nào liên tục; đó là một **dịch vụ truyền tải có hợp đồng** do hệ điều hành quản lý.

### 10.3. Lưu trước, gửi sau

Với phiếu ngoại tuyến, kiến trúc cần tách:

~~~text
Giao diện người dùng
  -> Lưu phiếu và ảnh vào kho bền vững
  -> Ghi yêu cầu cần đồng bộ (outbox) với mã thao tác
  -> Xếp cơ hội chạy hoặc chuyển tệp theo API được phép
  -> Server xác nhận hoặc client đối soát kết quả
  -> Cập nhật trạng thái Synced
~~~

Nếu app bị kết thúc, tiến trình mới hoặc phiên tiếp theo đọc lại outbox và trạng thái truyền tải. Không nắm danh sách chờ chỉ trong một biến @State/@ObservableObject.

## 11. Giao dịch, ảnh đính kèm và chống gửi trùng

### 11.1. Lưu phiếu và ý định đồng bộ

Một kiến trúc **transactional outbox** lưu bản ghi nghiệp vụ và thông tin cần gửi trong cùng giao dịch database khi hai loại dữ liệu đều nằm trong database phù hợp.

Ví dụ:

~~~text
BEGIN TRANSACTION
  INSERT/UPDATE InspectionDraft(...)
  INSERT Outbox(operationID, draftID, status="PENDING", ...)
COMMIT
~~~

Nếu transaction thất bại, UI không được báo “Đã lưu”. Nếu transaction thành công, app có đủ dữ liệu để thử gửi lại ngay cả khi process bị kết thúc trước khi background task được lập lịch.

### 11.2. Ảnh không nằm cùng transaction SQL

Một file ảnh có thể được viết vào sandbox trước hoặc sau khi metadata được ghi vào DB. **Một transaction DB đơn lẻ không tự bảo đảm ảnh và bản ghi được lưu nguyên tử cùng nhau**. Vì vậy, phải quy định:

- Viết ảnh vào tệp tạm và xác minh có thể đọc; di chuyển/đặt tên ổn định khi phù hợp.
- Ghi metadata, ID và đường dẫn tham chiếu sau khi dữ liệu cần thiết đã sẵn sàng.
- Nếu tiến trình bị kết thúc giữa hai bước, lúc mở lại phát hiện tệp mồ côi hoặc metadata thiếu ảnh để dọn hoặc phục hồi.
- Tệp ảnh phải ở thư mục được giữ lại theo chính sách sản phẩm, không chỉ trong tmp/cache dễ bị hệ thống xóa.
- Khi gửi lên server, sử dụng mã thao tác ổn định và xác nhận kết quả từng tệp/phiếu theo hợp đồng.

Đừng lưu nguyên ảnh dung lượng lớn trong @SceneStorage hay UserDefaults. Phân chia **tệp ảnh bền vững + tham chiếu trong DB** sẽ dễ quản lý hơn.

### 11.3. Idempotency khi phản hồi bị mất

Kịch bản:

1. Client gửi phiếu với operation ID **OP-8901**.
2. Server tạo bản ghi và đã commit thành công.
3. Kết nối mất trước khi phản hồi đến client.
4. iOS suspend hoặc kết thúc app.
5. Client mở lại, thấy yêu cầu còn Pending trong outbox.

Nếu gửi lại với **một ID mới**, server có thể tạo hai phiếu. Nếu gửi lại cùng **OP-8901** và backend hỗ trợ idempotency, hai lần gửi có thể được nhận diện như cùng một ý định nghiệp vụ. Client cũng có thể cần API đối soát theo ID.

**Không lấy process ID, scene ID hay thời điểm khởi động làm mã yêu cầu đồng bộ.** Các giá trị này thay đổi khi app được khởi tạo lại; operation ID phải được lưu bền vững trước lần gửi đầu.

## 12. Thiết bị bị khóa: file protection và Keychain accessibility

iOS có cơ chế **Data Protection** cho tệp và chính sách khả dụng của mục trong Keychain. Khi thiết bị bị khóa, một số loại dữ liệu có thể không truy cập được theo cấp bảo vệ đã chọn.

| Loại dữ liệu | Rủi ro | Cần thiết kế |
| --- | --- | --- |
| Database hoặc tệp có mức bảo vệ chặt | Background task không đọc được khi thiết bị đang khóa | Chọn mức bảo vệ đúng yêu cầu; xử lý lỗi và trì hoãn công việc |
| Khóa/token trong Keychain | Item không truy cập được ở một trạng thái khóa cụ thể | Chọn thuộc tính accessibility theo threat model, không nới rộng vô lý |
| Ảnh riêng tư | Bị lộ qua log, chia sẻ sai container hoặc sao lưu không mong muốn | Giữ trong phạm vi phù hợp, chỉ cấp quyền chia sẻ khi cần |
| Dữ liệu trong RAM | Mất khi process death; có thể nhạy cảm khi app chuyển nền | Hạn chế cache bí mật và bảo vệ nội dung nhạy cảm khi chuyển trạng thái |

**Không tắt bảo vệ tệp trên toàn ứng dụng chỉ vì background worker cần đọc khi khóa máy.** Trước hết nên đánh giá liệu công việc có thể chờ đến khi dữ liệu khả dụng không, hoặc dùng chế độ bảo vệ cụ thể cho phạm vi dữ liệu tối thiểu được phép.

### 12.1. Keychain không thay thế database

Keychain dành cho item bí mật với chính sách truy cập; nó không phải kho lưu hàng nghìn phiếu hay ảnh. Cũng không nên đặt refresh token trong UserDefaults chỉ để đọc nhanh sau khi app khởi động.

Nếu token hết hạn, một tác vụ đồng bộ phải để phiếu ở trạng thái **NeedsAuth/PendingSync** và phản hồi cho người dùng theo quy tắc sản phẩm, không xóa bản nháp hoặc đánh dấu Synced sai.

## 13. Nhiều scene và app extension: tránh xung đột dữ liệu

Trên iPad, người dùng có thể mở hai cửa sổ cùng ứng dụng và sửa hai phiếu hoặc thậm chí cùng một phiếu. Các scene có trạng thái riêng nhưng có thể truy cập cùng database.

### 13.1. Hai scene chỉnh cùng một phiếu

Giả sử:

- Scene A tải phiên bản 3 của phiếu.
- Scene B cũng tải phiên bản 3.
- Scene A cập nhật ghi chú và commit phiên bản 4.
- Scene B giữ dữ liệu cũ, bấm Lưu và ghi đè bản mới.

**Lưu dữ liệu ở background không tự giải quyết lost update.** Cần versioning hoặc concurrency control phù hợp:

~~~text
UPDATE Inspection
SET notes = ?, version = version + 1
WHERE id = ? AND version = expectedVersion
~~~

Nếu không có bản ghi nào được cập nhật vì version đã thay đổi, UI cần báo xung đột hoặc áp dụng quy tắc merge được xác định, thay vì im lặng thay nội dung mới bằng dữ liệu cũ.

### 13.2. App Groups và extension

Nếu Share Extension cần lưu một ảnh vào vùng dữ liệu để app chính xử lý, có thể cần **App Groups capability** và shared container cho đúng các target. Tuy nhiên:

- Extension có vòng đời và giới hạn riêng, có thể bị chấm dứt sớm.
- App Groups cấp nơi lưu chung, **không tự đồng bộ ghi/đọc hoặc khóa tệp**.
- Hai process cần phối hợp bằng database/IPC/file coordination hay cơ chế phù hợp với cách lưu.
- App chính phải phục hồi được trạng thái khi extension đã ghi một phần rồi bị hủy.

Không giữ dữ liệu ảnh quan trọng chỉ trong bộ nhớ của extension rồi giả định app chính sẽ kịp được đánh thức để nhận.

## 14. Trạng thái lưu và trải nghiệm người dùng

Một UI tốt không chỉ có nút Lưu; nó cần phân biệt kết quả thực:

| Trạng thái | Ý nghĩa | Thông điệp gợi ý |
| --- | --- | --- |
| **Dirty** | Có thay đổi chưa commit | Chưa lưu thay đổi |
| **Saving** | Đang ghi vào kho bền vững | Đang lưu… |
| **LocalSaved** | Repository xác nhận đã ghi thành công | Đã lưu trên thiết bị |
| **SaveFailed** | Ghi thất bại | Chưa lưu được; vui lòng thử lại |
| **PendingSync** | Dữ liệu đã lưu, còn trong hàng đợi gửi | Chờ đồng bộ |
| **Syncing** | Đang thử gửi hoặc đối soát | Đang đồng bộ |
| **Synced** | Backend xác nhận | Đã đồng bộ |
| **NeedsAuth** | Cần xác thực để tiếp tục gửi | Cần đăng nhập lại |
| **Conflict** | Có thay đổi đồng thời không thể tự hợp nhất | Cần xem lại thay đổi |

Khi background task chưa chạy, app nên tiếp tục hiển thị **PendingSync**, không hứa “sẽ hoàn thành sau vài giây” nếu OS không bảo đảm lịch.

Khi người dùng vào lại ứng dụng, UI nên đọc **trạng thái thực từ repository** rồi mới quyết định có cần refresh từ backend. Nếu chỉ nhìn một biến @State cũ, app có thể hiển thị “Đã đồng bộ” trong khi phiên upload trước thất bại.

## 15. Những tình huống thực tế cần kiểm thử

### 15.1. Ma trận kiểm thử iOS

| ID | Thao tác | Kỳ vọng |
| --- | --- | --- |
| IOS-SAVE-01 | Nhập ghi chú, bấm Lưu nháp | Chỉ báo thành công sau khi local commit |
| IOS-SAVE-02 | Đổi app khi có thay đổi chưa autosave | Dữ liệu đã commit vẫn còn; nội dung chưa lưu được xử lý đúng hợp đồng |
| IOS-SAVE-03 | Khóa màn hình sau khi lưu ảnh | Ảnh và metadata có thể khôi phục theo phạm vi được phép |
| IOS-SAVE-04 | App bị suspend rồi hệ thống kết thúc process | Mở lại đọc dữ liệu đã lưu; không dựa vào applicationWillTerminate |
| IOS-SAVE-05 | Người dùng force quit rồi mở thủ công | Bản nháp bền vững còn; không giả định scheduler chạy lúc force quit |
| IOS-SAVE-06 | Gần hết dung lượng khi ghi JSON/ảnh | Báo lỗi lưu; không đánh dấu dữ liệu chưa ghi là thành công |
| IOS-SAVE-07 | App bị gián đoạn giữa ghi file và metadata | Phát hiện tham chiếu/tệp không nhất quán và phục hồi/dọn có kiểm soát |
| IOS-SAVE-08 | App vào nền trong lúc upload | Hàng đợi vẫn tồn tại; kết quả truyền tải/tiến trình được xử lý theo cơ chế nền phù hợp |
| IOS-SAVE-09 | Server nhận phiếu nhưng phản hồi bị mất | Retry cùng ID thao tác, không tạo bản ghi trùng |
| IOS-SAVE-10 | Khóa máy khi background task cần đọc tệp được bảo vệ | Xử lý lỗi khả dụng tệp, giữ PendingSync thay vì mất dữ liệu |
| IOS-SAVE-11 | Hai scene cùng chỉnh một phiếu | Không silently overwrite; kiểm soát phiên bản hoặc merge |
| IOS-SAVE-12 | Share Extension ghi ảnh, rồi bị kết thúc sớm | App chính không đọc nhầm tệp chưa hoàn tất |
| IOS-SAVE-13 | Người dùng đăng xuất khi còn phiếu chờ | Kho, khóa/token và chính sách xóa/chuyển tài khoản nhất quán |
| IOS-SAVE-14 | Đổi phiên bản app có migration dữ liệu | Dữ liệu cũ được nâng cấp, có xử lý lỗi nếu migration thất bại |

### 15.2. Simulator và thiết bị thật không tương đương

**iOS Simulator** hữu ích cho kiểm thử UI, state restoration và các thao tác chạy/terminate/relaunch có kiểm soát. Nhưng những giới hạn về bộ nhớ, pin, mạng radio, khóa thiết bị, file protection, BGTask scheduling và các chính sách background ngoài đời thực cần **kiểm chứng trên iPhone/iPad thật**.

Trong Simulator, lệnh minh họa:

~~~bash
# Liệt kê simulator đang có
xcrun simctl list devices available

# Bảo đảm một simulator cụ thể đang boot trước khi thao tác
# Thay com.example.fieldinspection bằng bundle identifier thật.
xcrun simctl terminate booted com.example.fieldinspection
xcrun simctl launch booted com.example.fieldinspection
~~~

**terminate** là thao tác kết thúc ứng dụng trên simulator phục vụ test, **không đồng nhất với một lần iOS thật thu hồi bộ nhớ** hay người dùng force quit từ đa nhiệm. Khi có nhiều thiết bị boot đồng thời, chọn UDID cụ thể thay vì chỉ dùng **booted**.

Không dùng việc ứng dụng khởi chạy lại sau terminate để khẳng định đã vượt qua mọi giới hạn BGTaskScheduler hoặc background URLSession trên thiết bị thật.

### 15.3. Đánh dấu điểm kiểm chứng

Mỗi test case nên thu thập:

1. Phiên bản app/build, iOS runtime, thiết bị và trạng thái mạng.
2. Mã phiếu, phiên bản bản ghi và trạng thái local DB trước khi chuyển nền.
3. Bằng chứng repository đã commit hoặc lỗi lưu.
4. Tên/ID ảnh và số tệp đã ghi, không đính kèm ảnh chứa thông tin thật trái phép.
5. Trạng thái outbox, mã thao tác và kết quả máy chủ.
6. UI sau khi mở lại, kể cả trường hợp dữ liệu bị lỗi hoặc thiếu dung lượng.
7. Bằng chứng background task thật sự chạy (nếu có) và lý do retry/expiration.

Nếu test chỉ ghi “Ứng dụng không crash” thì chưa đủ chứng minh dữ liệu đã được lưu và đồng bộ chính xác.

## 16. Các sai lầm thường gặp

**“applicationWillTerminate luôn được gọi trước khi iOS kill app.”** Sai. Nhiều trường hợp process kết thúc khi suspended hoặc bất ngờ mà không có callback đáng tin.

**“scenePhase background nghĩa là app có thời gian hoàn tất mọi công việc.”** Sai. Callback chỉ cung cấp cơ hội thực hiện xử lý giới hạn, không phải tài nguyên không giới hạn.

**“Inactive luôn nghĩa là app sắp đóng.”** Sai. Nó có thể là chuyển trạng thái ngắn do giao diện hệ thống.

**“Một scene vào background là toàn ứng dụng đã vào background.”** Không đúng với môi trường nhiều scene; scene khác có thể đang active.

**“@State hoặc @StateObject sống qua mọi process death.”** Sai. Chúng quản lý trạng thái giao diện trong bộ nhớ theo vòng đời tương ứng.

**“@SceneStorage là database nghiệp vụ.”** Sai. Chỉ phù hợp trạng thái scene nhỏ được hệ thống phục hồi theo điều kiện.

**“UserDefaults tốt để lưu hàng nghìn ảnh hoặc token.”** Sai. Dùng kho tệp/database cho dữ liệu lớn và Keychain cho bí mật.

**“Ghi trong Caches là đủ cho ảnh đã lưu chính thức.”** Sai. Cache có thể bị hệ thống dọn; cần nơi bền vững theo yêu cầu sản phẩm.

**“.atomic khiến ảnh và DB thành một transaction.”** Sai. Nó chỉ liên quan thao tác ghi một tệp theo cơ chế được hỗ trợ.

**“Actor tự khóa dữ liệu giữa app và extension.”** Sai. Actor chỉ đồng bộ trong phạm vi process/executor phù hợp; IPC cần giải pháp riêng.

**“beginBackgroundTask cho phép app chạy vô hạn.”** Sai. Có giới hạn thời gian và yêu cầu dọn đúng.

**“BGTaskScheduler chạy ngay khi có mạng.”** Sai. iOS điều phối cơ hội; không có cam kết thời điểm.

**“Background URLSession nghĩa là mọi upload và mã xử lý tùy ý vẫn chạy.”** Sai. Chỉ thao tác truyền tải phù hợp theo hợp đồng hệ thống.

**“Đã enqueue đồng bộ là đã gửi thành công.”** Sai. Trạng thái Synced chỉ sau xác nhận backend.

**“File protection chỉ liên quan bảo mật, không ảnh hưởng background.”** Sai. Lớp bảo vệ có thể quyết định tệp còn đọc được khi máy khóa hay không.

## 17. Quy trình thiết kế khả năng lưu phục hồi

Khi triển khai một form nhập phiếu ngoại tuyến, nhóm nên làm tuần tự:

1. **Xác định dữ liệu cốt lõi:** nội dung phiếu, ID, ảnh, tệp và trạng thái đồng bộ.
2. **Chọn nguồn sự thật:** database/tệp cục bộ cho phần chưa được backend xác nhận; backend cho trạng thái đã chấp nhận theo hợp đồng.
3. **Định nghĩa mốc lưu:** autosave với chính sách cụ thể, nút Lưu nháp, nút Hoàn tất và kết quả commit.
4. **Tách UI state với dữ liệu nghiệp vụ:** scene nhớ ID; repository giữ nội dung thật.
5. **Xử lý ghi đồng thời:** actor/transaction trong một process, versioning/file coordination nếu nhiều scene hoặc extension cùng sửa.
6. **Xử lý ảnh:** lưu tệp trước khi tham chiếu; có kịch bản tệp mồ côi/thiếu ảnh.
7. **Thiết kế outbox và idempotency:** yêu cầu gửi được lưu trước khi xếp tác vụ nền; backend nhận diện retry.
8. **Chọn API nền theo loại việc:** công việc ngắn, BGTaskScheduler hoặc background URLSession với giới hạn riêng.
9. **Xem xét quyền/bảo mật:** Keychain, file protection, khóa máy, quyền camera/photos và chính sách dữ liệu.
10. **Kiểm thử nhiều kiểu gián đoạn:** inactive, background, suspend, force quit, process kill, mất mạng và lỗi ghi.
11. **Quan sát lỗi:** log theo ID giả/tương quan an toàn, không ghi dữ liệu nhạy cảm; đo tỷ lệ lưu và khôi phục thất bại.

### 17.1. Tiêu chí nghiệm thu

- Không có dữ liệu nghiệp vụ quan trọng nào chỉ được lưu khi applicationWillTerminate.
- Người dùng chỉ nhận thông báo “Đã lưu” sau khi repository commit đúng.
- Mở lại từ process mới có thể khôi phục nội dung phiếu và tham chiếu ảnh đã lưu.
- Không tạo phiếu trùng do khôi phục scene hoặc do server nhận yêu cầu trước khi phản hồi mất.
- Lỗi ghi, thiếu dung lượng hoặc dữ liệu được bảo vệ khi khóa máy có nhánh xử lý rõ.
- Những work request bị trì hoãn không dẫn đến UI báo đồng bộ thành công giả.
- Hai scene/extension có chiến lược tránh xung đột dữ liệu.
- Có kiểm thử trên Simulator và thiết bị thật cho những hành vi nền/phần cứng trọng yếu.

## 18. Bài tập thực hành

### Bài tập 1 — Phân loại dữ liệu

Một app có các dữ liệu: tab đang mở, mã phiếu đang sửa, ghi chú chưa lưu, hai ảnh vừa chụp, danh sách phiếu chờ đồng bộ, token đăng nhập và bộ lọc hiển thị. Hãy phân loại dữ liệu cần nằm trong **@State/@SceneStorage**, **UserDefaults**, **database/tệp bền vững** hoặc **Keychain**. Nêu dữ liệu nào phải khôi phục được sau khi process bị kết thúc.

### Bài tập 2 — Vì sao lưu ở background không đủ?

Nhà phát triển chỉ thực hiện ghi phiếu trong callback scenePhase == .background. App hoạt động tốt trong nhiều lần bấm Home nhưng đôi khi mất ghi chú sau crash hoặc người dùng force quit. Hãy giải thích nguyên nhân và đề xuất mốc lưu có bảo đảm hơn.

### Bài tập 3 — Thiết kế một ca test process restart

Hãy đưa ra các bước kiểm thử trên Simulator: tạo phiếu, ghi thành công, đưa app vào nền, terminate có chủ đích, mở lại và đối chiếu dữ liệu. Phép thử này chứng minh gì và **không** chứng minh điều gì về hành vi low-memory kill trên iPhone thật?

### Bài tập 4 — Đặt đúng công việc nền

Phân loại ba yêu cầu: (a) hoàn tất ghi file JSON nhỏ đã bắt đầu khi app chuyển nền; (b) đồng bộ phiếu có thể hoãn khi điều kiện thích hợp; (c) upload một file lớn cần dịch vụ truyền tải nền. Hãy chọn cơ chế iOS có thể cân nhắc và nêu giới hạn cho từng loại.

### Bài tập 5 — Sự cố ảnh và database

Ứng dụng đã ghi metadata DB chứa đường dẫn ảnh, nhưng process chết trước khi ảnh được ghi xong. Khi mở lại người dùng thấy ảnh vỡ. Hãy đề xuất trình tự ghi an toàn hơn và cơ chế kiểm tra/khôi phục tệp thiếu hoặc mồ côi.

### Bài tập 6 — Xung đột hai scene

Trên iPad, scene A và scene B cùng mở phiếu phiên bản 5. A ghi phiên bản 6, B ghi một bản chỉnh sửa dựa trên phiên bản 5. Nếu hệ thống lưu B sau cùng thì mất dữ liệu nào? Hãy thiết kế version check hoặc merge conflict.

### Bài tập 7 — Background task bị hoãn

Người dùng lưu phiếu và thấy PendingSync. iOS không chạy tác vụ nền trong vài giờ; khi app được mở lại, server chưa có phiếu. UI nên báo gì và app nên dựa vào dữ liệu nào? Có nên hiển thị Synced khi scheduler đã nhận request không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** tab, ID phiếu và bộ lọc có thể là scene/UI state hoặc tùy chọn nhỏ; nội dung đã xác nhận lưu, ảnh và outbox phải có kho bền vững. Token dùng Keychain theo policy. Ghi chú chưa commit cần chính sách autosave rõ ràng, không hứa bền vững nếu chỉ nằm trong @State.

**Bài 2:** callback không được bảo đảm trước crash/kill; background task cũng có thể bị suspend. Cần lưu theo mốc nghiệp vụ, có autosave/batch và trạng thái UI chỉ báo khi ghi thành công; flush lúc background chỉ là biện pháp bổ sung.

**Bài 3:** tạo và lưu bản nháp, kiểm tra repository commit, đưa app vào nền, dùng simctl terminate với bundle ID đúng, relaunch, xác nhận mã phiếu/nội dung/ảnh và trạng thái hàng đợi. Test này hữu ích cho đường khởi động lại, nhưng không thay thế stress test về memory, file protection và lịch chạy nền trên thiết bị thật.

**Bài 4:** (a) có thể xem beginBackgroundTask với thời gian hữu hạn cho phần việc ngắn; (b) đánh giá BGTaskScheduler với outbox và cơ chế retry; (c) background URLSession với yêu cầu file/callback phù hợp. Không cơ chế nào hứa chạy mã tùy ý vô hạn hay hoàn tất đúng giờ.

**Bài 5:** ghi ảnh vào tệp tạm, hoàn tất/kiểm tra tệp, chuyển sang vị trí bền vững rồi mới commit metadata liên quan; có bước reconcile phát hiện file thiếu hoặc file không được tham chiếu và dọn/khôi phục theo chính sách.

**Bài 6:** nếu B ghi đè toàn bộ phiếu, thay đổi A có thể mất. Dùng optimistic locking: chỉ UPDATE khi version hiện tại bằng version mà scene đã đọc; nếu không khớp, báo xung đột hoặc hợp nhất có kiểm tra.

**Bài 7:** UI vẫn là PendingSync/Chờ đồng bộ; khi có cơ hội, đọc outbox và trạng thái backend, thử gửi theo cơ chế hợp lệ. Không đánh dấu Synced trước phản hồi xác nhận của server.

</details>

## Tổng kết

Trên iOS, **scene chuyển inactive/background**, **ứng dụng bị suspend** và **process bị kết thúc** là những hiện tượng liên quan nhưng không đồng nhất. Không có callback termination đáng tin cậy để lưu toàn bộ dữ liệu ở giây cuối. Ứng dụng cần thiết kế **lưu theo mốc nghiệp vụ**, autosave hợp lý, kho bền vững, lưu ảnh nhất quán và xử lý lỗi ghi; **scenePhase/UIApplicationDelegate/UISceneDelegate** chỉ giúp quan sát chuyển trạng thái và thực hiện việc bổ sung khi có cơ hội. Các công cụ **beginBackgroundTask, BGTaskScheduler và background URLSession** hỗ trợ những loại việc khác nhau trong giới hạn iOS, không thay thế outbox hay xác nhận backend. Khi tách rõ **UI state, dữ liệu local, quyền truy cập và công việc nền**, ứng dụng Android/iOS sẽ có khả năng phục hồi tốt hơn và giữ đúng lời hứa “Đã lưu” ngay cả khi người dùng rời màn hình hoặc hệ điều hành chấm dứt tiến trình.
