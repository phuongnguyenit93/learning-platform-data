# Kiểm thử gián đoạn, chuyển ứng dụng và khởi chạy từ thông báo

## 1. Mục tiêu bài học và tình huống thực tế

Người dùng iPhone có thể đang nhập biểu mẫu thì nhận cuộc gọi, mở Control Center, chuyển sang bản đồ, khóa màn hình hoặc nhấn một thông báo dẫn đến nội dung khác trong ứng dụng. Có trường hợp ứng dụng vẫn ở bộ nhớ, có trường hợp chỉ còn một scene ở nền và cũng có trường hợp iOS đã kết thúc tiến trình. Nếu thiết kế chỉ kiểm thử luồng “mở ứng dụng → thao tác → đóng ứng dụng”, nhiều lỗi quan trọng sẽ không được phát hiện.

Bài học thuộc chương **Vòng đời iOS** trong chương trình phát triển ứng dụng di động Android và iOS. Mục tiêu trực tiếp là **kiểm thử gián đoạn, chuyển ứng dụng và khởi chạy từ thông báo**, qua đó đánh giá hành vi SDK gốc SwiftUI/UIKit, lưu trữ ngoại tuyến, quyền truy cập, tác vụ nền và tính tương thích của giải pháp đa nền tảng.

**Tình huống xuyên suốt:** ứng dụng giả định **FieldNotes** cho kỹ thuật viên bảo trì. Người dùng mở công việc A, nhập ghi chú, đính kèm ảnh, lưu bản nháp ngoại tuyến và dự kiến đồng bộ sau. Khi đang sửa A, điện thoại nhận cuộc gọi hoặc một thông báo cho biết công việc B được giao. Ứng dụng phải bảo vệ dữ liệu A, chỉ mở B nếu còn quyền truy cập, không tạo bản ghi trùng và thể hiện đúng tình trạng đồng bộ.

Sau bài học, người học có thể:

1. Phân biệt trạng thái **active, inactive, background**, tiến trình bị đình chỉ và bị kết thúc.
2. Hiểu ranh giới giữa **application lifecycle**, **UIScene/SwiftUI scene** và trạng thái view.
3. Thiết kế chính sách lưu bản nháp an toàn khi có cuộc gọi, chuyển ứng dụng và process termination.
4. Xử lý thông báo trong **foreground**, **background/warm launch** và **cold launch**.
5. Dùng UNUserNotificationCenterDelegate để tiếp nhận phản hồi và chuyển đến đúng nội dung sau xác thực.
6. Kiểm thử sự khác nhau giữa **local notification**, **APNs remote push** và **silent/background notification**.
7. Lập ma trận kiểm thử iPhone/iPad, nhiều scene, offline, quyền bị từ chối, hiệu năng và khả năng tiếp cận.

**Giới hạn phiên bản:** API, giao diện Xcode và chính sách hệ thống có thể đổi theo phiên bản iOS/iPadOS. Mã minh họa dùng những mẫu SwiftUI/UIKit phổ biến và ghi rõ phạm vi; khi triển khai thật, phải kiểm tra tài liệu Apple, deployment target, cấu hình entitlement và khả năng trên thiết bị mục tiêu.

## 2. Phân biệt vòng đời ứng dụng, scene và view

Trong các ứng dụng iOS hiện đại, một tiến trình có thể chứa nhiều **scene**. Mỗi scene đại diện cho một phiên giao diện, có thể tương ứng một cửa sổ của iPadOS. SwiftUI cung cấp **ScenePhase**; UIKit có các callback **UISceneDelegate** khi ứng dụng cấu hình sử dụng scenes.

| Cấp độ | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| **Process** | Tiến trình FieldNotes còn chạy, bị suspended hoặc bị iOS kết thúc | Dữ liệu nào phải tồn tại sau khi process biến mất? |
| **Application** | UIApplication/AppDelegate, đăng ký dịch vụ và delegate thông báo | Sự kiện cấp ứng dụng được chuyển tới thành phần nào? |
| **Scene / window** | Một cửa sổ báo cáo A, một cửa sổ công việc B trên iPad | Scene nào đang active? Đường điều hướng của từng scene là gì? |
| **View / screen** | Form chỉnh sửa, danh sách, sheet chọn ảnh | State của màn hình có được lưu khi view bị tạo lại? |
| **Domain / repository** | Bản nháp, ảnh, hàng đợi đồng bộ, quyền truy cập | Nguồn dữ liệu bền vững và trạng thái xác nhận là gì? |

**Một ứng dụng đang chạy không đồng nghĩa màn hình đang active.** Một scene ở nền không đồng nghĩa mọi scene của cùng app cũng ở nền. View có thể bị dựng lại khi dữ liệu hoặc điều hướng đổi mà tiến trình vẫn còn.

### 2.1. Ba giá trị SwiftUI ScenePhase

| ScenePhase | Diễn giải thực hành | Hành vi nên cân nhắc |
|---|---|---|
| **active** | Scene đang hoạt động và có thể tương tác | Làm mới quyền/dữ liệu nếu cần, tiếp tục hiệu ứng UI thích hợp. |
| **inactive** | Scene tạm không tương tác dù có thể vẫn hiển thị | Dừng tương tác nhạy cảm, không tự kết luận scene đã vào nền. |
| **background** | Scene đã chuyển vào nền | Giảm công việc UI, ghi nhận trạng thái; không giả định được chạy lâu. |

**Inactive không phải background.** Một lời nhắc quyền hoặc gián đoạn ngắn có thể khiến scene inactive rồi active lại. Không nên gọi API gửi dữ liệu hay xóa dữ liệu mỗi khi active/inactive chuyển qua lại.

### 2.2. Suspended và terminated

Khi ở nền, iOS có thể **suspend** tiến trình: mã ứng dụng không được tiếp tục thực thi thông thường cho đến khi hệ thống cho phép. Sau đó hệ thống có thể **terminate** tiến trình để thu hồi tài nguyên. Ứng dụng cũng có thể bị người dùng đóng cưỡng bức; trường hợp này có ảnh hưởng riêng tới công việc nền và việc đánh thức bởi hệ thống.

Không có một callback “sắp bị kết thúc” được bảo đảm cho mọi tình huống. **Không thiết kế việc lưu nháp chỉ trong sự kiện vào background hoặc applicationWillTerminate.** Một lần ghi quan trọng phải được thực hiện trong quy trình nhập/lưu bình thường, và có đường khôi phục sau khi ứng dụng được khởi động mới.

## 3. Phân loại tình huống gián đoạn

Một bài kiểm thử có ý nghĩa phải xác định **sự kiện, trạng thái trước/sau, thao tác đang làm và kết quả được cam kết**.

| Gián đoạn | Có thể xảy ra điều gì? | Nguy cơ thường gặp |
|---|---|---|
| Cuộc gọi đến | Scene có thể inactive, hiển thị cuộc gọi hoặc ứng dụng chuyển nền tùy hành vi OS | Form mất focus; lệnh đang chạy bị hủy hoặc bị thực hiện lại. |
| Thông báo xuất hiện khi app foreground | Hệ thống gọi delegate trình bày khi thích hợp | Hiện banner không đúng ngữ cảnh, lặp thông báo trong UI. |
| Nhấn thông báo | Có thể mở app đang chạy hoặc khởi chạy tiến trình mới | Deep link bị mất lúc root UI chưa sẵn sàng; mở sai báo cáo. |
| Chuyển sang app khác | Scene thường rời active rồi background | UI tiếp tục dùng camera/GPS không cần thiết; mất bản nháp chưa lưu. |
| Khóa màn hình | Scene thay đổi trạng thái; tiến trình có thể bị suspend | Ghi dữ liệu dang dở, thông tin riêng tư còn hiển thị trong snapshot. |
| Mở Control Center, Siri, permission prompt | Có thể chỉ inactive trong thời gian ngắn | Trigger lưu/gửi hai lần do hiểu nhầm lifecycle. |
| Thu hồi quyền trong Settings | Trạng thái quyền đổi khi app ở nền | UI tin vào quyền cũ, thao tác camera/ảnh thất bại. |
| iOS giải phóng tiến trình | Không bảo đảm callback cleanup trước khi tiến trình mất | Mất ghi chú đang nằm trong RAM, route không khôi phục. |
| iPad đa cửa sổ | Một scene active khi scene khác inactive/background | Route của cửa sổ A làm thay đổi giao diện cửa sổ B. |
| Kết nối thay đổi | Request có thể timeout hoặc phản hồi đến muộn | Gửi trùng, trạng thái “Đã đồng bộ” sai. |

**Không suy đoán sự kiện lifecycle chỉ từ hành động người dùng.** Dùng log của scene/app và kiểm thử trên thiết bị để quan sát trạng thái thật; một hành vi có thể khác giữa phiên bản iOS, loại màn hình và cấu hình đa nhiệm.

## 4. Xác định những cam kết của sản phẩm trước khi test

Trước khi viết test case, nhóm phải định nghĩa kết quả người dùng có quyền kỳ vọng.

| Trạng thái hiển thị | Điều kiện hợp lệ | Không được đánh đồng với |
|---|---|---|
| **Đang chỉnh sửa** | Nội dung vẫn ở UI và chưa được xác nhận lưu | Đã lưu bền vững. |
| **Đã lưu trên thiết bị** | Repository xác nhận ghi dữ liệu vào nguồn bền vững phù hợp | Đã gửi thành công lên server. |
| **Chờ đồng bộ** | Có bản ghi/hàng đợi cần gửi và chưa có xác nhận server | Đã đồng bộ. |
| **Đang gửi / đang xác minh** | Có công việc đang xử lý hoặc kết quả còn chưa rõ | Yêu cầu chắc chắn thất bại. |
| **Đã đồng bộ** | Backend xác nhận bản ghi theo giao thức nghiệp vụ | Chỉ phát được request hay notification. |
| **Cần xử lý** | Lỗi lưu/gửi hoặc xung đột cần người dùng quyết định | Chỉ hiện snackbar thoáng qua rồi quên. |

Ví dụ, nếu mạng ngắt ngay sau khi server đã nhận báo cáo A nhưng trước khi trả response, client **chưa thể kết luận request thất bại hoàn toàn**. Cần cơ chế idempotency/đối soát theo mã bản ghi để tránh tạo A lần thứ hai khi người dùng quay lại sau cuộc gọi.

## 5. Kiến trúc kiểm thử được: tách UI, dữ liệu và điều phối thông báo

~~~mermaid
flowchart TD
    UI["SwiftUI / UIKit Scene"] --> EDIT["Editor ViewModel"]
    EDIT --> DB["DraftRepository: lưu cục bộ bền vững"]
    DB --> SYNC["Sync coordinator / cơ chế nền thích hợp"]
    SYNC --> API["Backend xác nhận"]
    API --> DB
    DB --> UI
    PUSH["APNs hoặc local notification"] --> NDC["UNUserNotificationCenterDelegate"]
    NDC --> INBOX["Pending route inbox"]
    INBOX --> AUTH{"Đăng nhập / quyền / dữ liệu sẵn sàng?"}
    AUTH -- "Có" --> ROUTE["Scene router: mở đúng báo cáo"]
    AUTH -- "Không" --> FALLBACK["Đăng nhập / thông báo không khả dụng"]
    ROUTE --> UI
    FALLBACK --> UI
~~~

Ba đường độc lập cần được kiểm chứng:

1. **Luồng ghi dữ liệu** không phụ thuộc sự tồn tại của sheet hay cửa sổ cụ thể.
2. **Luồng đồng bộ** tuân thủ giới hạn iOS và ghi kết quả vào nguồn dữ liệu tin cậy.
3. **Luồng từ thông báo đến điều hướng** cần chờ giao diện và xác thực sẵn sàng; payload chỉ là gợi ý đích, không phải quyền truy cập.

Một thông báo xuất hiện thành công **không chứng minh** việc upload hoàn tất hoặc người dùng đã nhìn thấy nó. Ngược lại, không nhận được thông báo không chứng minh server chưa lưu báo cáo.

## 6. SwiftUI: quan sát scenePhase đúng vai trò

Một view của SwiftUI có thể dùng **@Environment(\.scenePhase)** để phản ứng với trạng thái scene. Ví dụ:

~~~swift
import SwiftUI

struct ReportsRootView: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var needsRefresh = false

    var body: some View {
        NavigationStack {
            Text("Danh sách báo cáo")
                .navigationTitle("Báo cáo")
        }
        .onChange(of: scenePhase) { newPhase in
            switch newPhase {
            case .active:
                // Kiểm tra nguồn dữ liệu mới/phiên truy cập nếu cần.
                needsRefresh = true
            case .inactive:
                // Tạm dừng tương tác UI nhạy cảm nếu phù hợp.
                break
            case .background:
                // Không bắt đầu một tác vụ dài rồi kỳ vọng luôn hoàn tất.
                break
            @unknown default:
                break
            }
        }
        .task(id: needsRefresh) {
            guard needsRefresh else { return }
            // Gọi refreshIfNeeded qua ViewModel/repository thực tế.
            needsRefresh = false
        }
    }
}
~~~

**Đọc mã đúng phạm vi:** ví dụ quan sát scene và đưa ra tín hiệu refresh; nó không lưu bản nháp, không có network client và không phải bộ đồng bộ hoàn chỉnh. Cú pháp **onChange(of:perform:)** một tham số phù hợp với một số deployment target cũ, có thể được Xcode mới gợi ý chuyển sang overload mới khi phù hợp. **NavigationStack** yêu cầu iOS 16 trở lên.

Không đặt một request gửi biên bản trực tiếp trong nhánh **case .active**. Người dùng có thể active lại nhiều lần sau các gián đoạn rất ngắn, vì vậy refresh cần **idempotent**, có cache và tránh nhiều request đồng thời. Trong code sản xuất, bộ điều phối refresh và trạng thái nên đặt trong ViewModel hoặc service với vòng đời rõ ràng, không dùng boolean đơn giản như ví dụ để điều phối mạng.

### 6.1. Hành vi mong muốn theo phase

| Thay đổi phase | Có thể làm | Không được mặc định |
|---|---|---|
| inactive → active | Kiểm tra phiên đăng nhập, quyền đã đổi, làm mới trạng thái có điều kiện | Gửi lại tất cả bản nháp ngay mà không chống trùng. |
| active → inactive | Ngừng input/hiệu ứng nhạy cảm, tạm lưu ý ngữ cảnh | Toàn bộ dữ liệu đã biến mất hoặc tiến trình sắp bị kill. |
| inactive → background | Kết thúc công việc UI không cần thiết; sử dụng chính sách lưu đã thiết kế từ trước | Có đủ thời gian để chạy một tác vụ dài. |
| background → active | Nạp trạng thái đã lưu, khôi phục route hợp lệ | Cứ quay về màn hình đầu và bỏ nháp. |

## 7. UIKit: UISceneDelegate và AppDelegate khác nhau

Với dự án UIKit áp dụng scene lifecycle, **UISceneDelegate** xử lý các thời điểm scene kết nối, active/inactive, background/foreground hoặc ngắt kết nối. **UIApplicationDelegate** vẫn xử lý các trách nhiệm cấp ứng dụng phù hợp, chẳng hạn đăng ký dịch vụ hoặc cấu hình notification delegate.

Ví dụ callback UIKit:

~~~swift
import UIKit

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func sceneDidBecomeActive(_ scene: UIScene) {
        // Refresh có kiểm soát khi scene sẵn sàng tương tác.
    }

    func sceneWillResignActive(_ scene: UIScene) {
        // Có thể tạm dừng các hiệu ứng UI nhạy cảm.
    }

    func sceneDidEnterBackground(_ scene: UIScene) {
        // Không dựa vào callback này như cơ hội lưu cuối.
    }

    func sceneWillEnterForeground(_ scene: UIScene) {
        // Chuẩn bị kiểm tra trạng thái và quyền hiện hành.
    }
}
~~~

Đoạn mã phải đi cùng **scene configuration** đúng với project. Với ứng dụng SwiftUI thuần sử dụng **WindowGroup**, không cần tạo SceneDelegate chỉ để nghe trạng thái; dùng scenePhase theo ngữ cảnh thường đơn giản hơn.

### 7.1. Một ứng dụng có nhiều scene

Trên iPadOS, có thể có nhiều cửa sổ của cùng ứng dụng:

- Cửa sổ 1 đang sửa báo cáo A.
- Cửa sổ 2 đang xem công việc B.
- Một cửa sổ có thể background trong khi cửa sổ khác active.

Không dùng **một biến đường dẫn điều hướng toàn cục** để buộc cả hai cửa sổ nhảy đến báo cáo từ cùng một notification. Tầng **route inbox** có thể tiếp nhận đích chung, nhưng phải có **chính sách chọn scene đích** hoặc cho người dùng mở cửa sổ phù hợp. Dữ liệu nghiệp vụ có thể dùng chung repository, còn trạng thái selection/navigation thường cần theo scene.

## 8. Lưu biểu mẫu khi gián đoạn: thiết kế trước khi nghe lifecycle

**Quy tắc cốt lõi:** điều kiện “đã lưu” được xác nhận tại thời điểm hoàn thành phép ghi bền vững, không đợi đến khi iOS báo app vào background.

Các chiến lược thực tế:

| Chiến lược | Ưu điểm | Giới hạn và kiểm thử |
|---|---|---|
| **Lưu khi người dùng bấm Lưu** | Cam kết rõ ràng, dễ thông báo thành công/thất bại | Nếu người dùng chưa bấm Lưu rồi bị kill thì nội dung chưa cam kết có thể mất; UX cần nói rõ. |
| **Autosave theo thay đổi có debounce** | Giảm rủi ro mất nội dung nhập gần đây | Cần giải quyết thay đổi đến nhanh, thứ tự ghi, lỗi I/O và thời điểm flush. |
| **Lưu theo bước nghiệp vụ** | Lưu khi hoàn thành một trường/mục kiểm tra | Có thể bỏ lỡ các ký tự cuối nếu người dùng bị ngắt giữa bước. |
| **Bổ sung ghi khi scene background** | Có thể hoàn tất một số công việc ngắn nếu điều kiện cho phép | Không bảo đảm callback hoặc thời gian thực thi; **không phải cơ chế bảo toàn duy nhất**. |

### 8.1. Những dữ liệu cần ghi bền vững

- **Định danh bản nháp ổn định** để mở lại đúng hồ sơ.
- Nội dung văn bản đã cam kết lưu và metadata quan trọng.
- Tham chiếu ảnh đến **vị trí lưu do ứng dụng quản lý**; không chỉ giữ URL tạm hoặc ảnh trong bộ nhớ.
- Hàng đợi gửi, idempotency key, trạng thái retry và xác nhận server.
- Các thay đổi bắt buộc khôi phục khi có gián đoạn.

Đối với dữ liệu nhạy cảm, chọn cơ chế lưu, mã hóa và **file protection** phù hợp; kiểm thử cả lúc thiết bị đang khóa. Không biến việc “ghi được khi foreground” thành giả định tệp luôn có thể được đọc/ghi trong mọi trạng thái khóa máy.

### 8.2. Chống ghi nháp sai thứ tự

Giả sử người dùng sửa nhanh các phiên bản V1, V2, V3. Nếu autosave tạo ba tác vụ bất đồng bộ chạy đồng thời, một lần ghi V1 kết thúc muộn có thể ghi đè V3. Cách xử lý có thể gồm:

1. Có một bộ điều phối ghi tuần tự theo định danh bản nháp.
2. Có version/revision để chỉ chấp nhận cập nhật mới hơn.
3. Dùng transaction phù hợp khi ghi nhiều trường cùng một bản nháp.
4. Định nghĩa rõ khi nào UI hiển thị **đã lưu** và khi nào **đang lưu**.
5. Khi rời màn hình, không hủy một phép ghi đã được ứng dụng cam kết mà chưa có chính sách thay thế.

Lưu tự động không chỉ là gọi phương thức database trong callback onChange. Đó là một **giao thức lưu dữ liệu**, có điều kiện thành công, lỗi, thứ tự và khả năng khôi phục.

## 9. Không dùng background callback làm hàng rào an toàn cuối cùng

iOS kiểm soát thời gian thực thi khi app chuyển nền. Có những API cho phép yêu cầu thêm một khoảng thời gian hữu hạn để **hoàn tất công việc đang diễn ra**, và có **BGTaskScheduler** cho một số loại công việc được lập lịch theo chính sách hệ thống. Tuy vậy:

- **beginBackgroundTask** không cấp quyền chạy vô hạn; cần gọi **endBackgroundTask** đúng cách và xử lý expiration.
- **BGAppRefreshTask** và **BGProcessingTask** có điều kiện sử dụng, cấu hình và quyền riêng; **không đảm bảo thời điểm chính xác**.
- Silent/background push không phải đồng hồ chạy nền đáng tin cậy; delivery tùy quyền, chính sách pin, trạng thái app và hệ thống.
- Khi người dùng force-quit, các cơ chế nền có thể chịu hạn chế nghiêm ngặt; không thiết kế dựa vào giả định app luôn được đánh thức.
- Những thao tác liên quan camera, location hoặc âm thanh có cơ chế và quyền riêng; không suy luận chỉ từ scenePhase.

**Bài học thiết kế:** lưu bản nháp trước khi cần nền, ghi nhận hàng đợi bền vững và cho phép đồng bộ khi hệ thống cho phép. UI khi mở lại phải đọc đúng trạng thái thực tế; không nói “Đã đồng bộ” chỉ vì tác vụ nền đã được đăng ký.

## 10. Ba đường xử lý thông báo phải được kiểm thử riêng

### 10.1. Thông báo khi ứng dụng đang foreground

Khi app foreground, hệ thống có thể gửi một thông báo đến **UNUserNotificationCenterDelegate** để ứng dụng quyết định cách trình bày. Nếu đang xem chính báo cáo A, app có thể không cần thêm banner “Báo cáo A đã cập nhật”; hiển thị cập nhật trong ngữ cảnh có thể dễ hiểu hơn.

**willPresent** xử lý **quyết định trình bày lúc đang foreground**, không đồng nghĩa người dùng đã nhấn thông báo hoặc đã mở màn hình đích.

### 10.2. Người dùng nhấn thông báo khi app còn trong bộ nhớ

App có thể đang background/suspended, rồi được đưa về foreground khi người dùng nhấn notification. Delegate **didReceive response** xử lý hành động nhấn. UI hiện tại có thể đang sửa bản nháp khác, vì vậy routing phải bảo vệ tiến độ trước khi chuyển.

### 10.3. Người dùng nhấn thông báo để cold launch

Khi tiến trình không còn chạy, người dùng nhấn notification có thể khiến iOS khởi chạy ứng dụng. **Thông tin đích có thể đến trước khi root view, session hoặc repository sẵn sàng**. Không nên gọi trực tiếp thao tác push/navigation vào một navigation controller chưa được tạo. Hãy:

1. Tiếp nhận và kiểm tra sơ bộ thông tin từ notification response.
2. Lưu một **pending route** ngắn hạn trong bộ điều phối.
3. Khởi tạo app, session và kho dữ liệu.
4. Đánh giá quyền truy cập và sự tồn tại của nội dung đích.
5. Điều hướng một lần đến đúng scene/route khi UI sẵn sàng, hoặc hiển thị trạng thái không khả dụng.

### 10.4. Một thông báo không có nghĩa sẽ được nhìn thấy hoặc nhấn

| Sự kiện | Có thể suy ra | Không thể suy ra |
|---|---|---|
| Backend gửi yêu cầu tới APNs | Đã gửi yêu cầu phân phối | Thiết bị đã nhận hoặc đã hiển thị. |
| APNs chấp nhận thông báo | Hệ thống push chấp nhận xử lý theo cơ chế APNs | Người dùng đã xem hay app được khởi chạy. |
| Notification được hiển thị | Hệ thống đã trình bày theo điều kiện | Người dùng đã nhấn hoặc xử lý nghiệp vụ thành công. |
| didReceive response | Có hành động của người dùng trên notification theo callback phù hợp | Quyền nội dung còn hợp lệ hoặc bản nháp đã đồng bộ. |
| Silent push / background update | Hệ thống có thể cho app cơ hội xử lý theo chính sách | App được đánh thức mọi lần hoặc chạy ngay. |

## 11. Local, remote và background notification

| Loại | Nguồn phát | Dùng cho | Rủi ro khi kiểm thử |
|---|---|---|---|
| **Local notification** | Ứng dụng đặt lịch bằng UserNotifications | Nhắc việc cục bộ, lịch trình đơn giản | Thời điểm hiển thị phụ thuộc quyền và hệ thống; không thay thử APNs. |
| **Remote push (alert)** | Server gửi qua **APNs** | Báo công việc mới, cập nhật từ backend | Cần APNs, token, cấu hình app; delivery không chắc chắn tuyệt đối. |
| **Background/silent push** | Server gửi payload cho cập nhật nền theo điều kiện | Gợi ý ứng dụng làm mới dữ liệu khi OS cho phép | Không bảo đảm đánh thức app; không dùng cho deadline hoặc transaction bắt buộc. |

Đối với remote push, cần đánh giá **Push Notifications capability, môi trường phát triển/phát hành, entitlement, đăng ký token, xác thực APNs và payload**. Với cảnh báo hiển thị, ứng dụng phải quản lý quyền người dùng cho thông báo; các trường hợp đặc biệt có quy định riêng tùy loại notification.

**Không xin quyền thông báo chỉ để thử một luồng camera hay lưu nháp.** Xin quyền khi chức năng thực sự cần, có giải thích phù hợp và đường tiếp tục khi người dùng từ chối. Nếu không có quyền hiển thị notification, dữ liệu trên màn hình vẫn phải phản ánh trạng thái đúng.

## 12. Cấu hình UNUserNotificationCenterDelegate

Trong ứng dụng SwiftUI, có thể dùng **@UIApplicationDelegateAdaptor** để cài một app delegate phục vụ UserNotifications, hoặc triển khai cơ chế tương ứng theo kiến trúc dự án. Đặt delegate từ sớm trong quá trình khởi tạo ứng dụng để tránh bỏ qua callback quan trọng.

Ví dụ tối giản về **nhận thông báo và chuyển dữ liệu đích cho bộ điều phối**:

~~~swift
import UIKit
import UserNotifications

final class NotificationsAppDelegate: NSObject,
    UIApplicationDelegate, UNUserNotificationCenterDelegate {

    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        UNUserNotificationCenter.current().delegate = self
        return true
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification,
        withCompletionHandler completionHandler:
            @escaping (UNNotificationPresentationOptions) -> Void
    ) {
        // Chính sách ví dụ: app đang foreground thì tự quyết định
        // có hiển thị banner hay chỉ cập nhật nội dung tại chỗ.
        completionHandler([.banner, .list])
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler: @escaping () -> Void
    ) {
        let info = response.notification.request.content.userInfo
        if let id = info["report_id"] as? String, !id.isEmpty {
            Task { @MainActor in
                PendingReportRoute.shared.accept(id: id)
            }
        }
        completionHandler()
    }
}
~~~

**PendingReportRoute** là thành phần do dự án tự thiết kế ở phần tiếp theo; ví dụ không cố tự push màn hình trong callback. Trong production, callback phải nhanh, luôn gọi **completionHandler** đúng yêu cầu API và xử lý cả action identifier nếu có các nút hành động. Dữ liệu từ **userInfo là đầu vào chưa được tin cậy**; chỉ nhận dạng một ID không có nghĩa được phép đọc nội dung.

### 12.1. Store đích tạm và giao diện khởi tạo

Ví dụ một kho đích ngắn hạn trong tiến trình:

~~~swift
import Combine
import Foundation

@MainActor
final class PendingReportRoute: ObservableObject {
    static let shared = PendingReportRoute()

    @Published private(set) var reportID: String?

    private init() {}

    func accept(id: String) {
        reportID = id
    }

    func consume(id: String) {
        if reportID == id {
            reportID = nil
        }
    }
}
~~~

Trên SwiftUI App:

~~~swift
import SwiftUI

@main
struct FieldNotesApp: App {
    @UIApplicationDelegateAdaptor(NotificationsAppDelegate.self)
    private var appDelegate

    var body: some Scene {
        WindowGroup {
            FieldNotesRoot()
        }
    }
}
~~~

Trong **FieldNotesRoot**, ViewModel/router quan sát **PendingReportRoute**, kiểm tra phiên đăng nhập và quyền rồi mới cập nhật NavigationStack. Việc xử lý phải áp dụng cả **giá trị pending đã có khi view khởi tạo** và **giá trị đến sau này**. Nếu chỉ đăng ký một callback nghe những thay đổi trong tương lai, cold launch có thể làm mất route đến trước khi root đăng ký.

**Giới hạn mô hình shared singleton:** nó đơn giản cho một app demo, nhưng không phải bộ điều phối hoàn chỉnh cho **nhiều scene**, nhiều notification liên tiếp hoặc trạng thái tiến trình bị kill. Hệ thống thật nên có inbox/queue hoặc state machine thích hợp, cơ chế chọn scene, chống điều hướng lặp và vòng đời sở hữu rõ. Không lưu dữ liệu nhạy cảm nguyên văn từ payload vào store tạm.

## 13. Điều hướng từ notification phải bảo vệ công việc hiện tại

Giả sử kỹ thuật viên đang nhập biên bản A; notification mới trỏ đến B. Quy trình quyết định:

~~~mermaid
flowchart TD
    N["Nhấn thông báo về công việc B"] --> ID{"Có report_id hợp lệ về cú pháp?"}
    ID -- "Không" --> HOME["Hiển thị danh sách hoặc thông điệp an toàn"]
    ID -- "Có" --> READY{"App / scene / session đã sẵn sàng?"}
    READY -- "Chưa" --> QUEUE["Giữ pending route, tránh xử lý trùng"]
    QUEUE --> READY
    READY -- "Có" --> DRAFT{"Có bản nháp A chưa lưu?"}
    DRAFT -- "Có" --> SAFE["Lưu bền vững hoặc hỏi lựa chọn an toàn"]
    DRAFT -- "Không" --> AUTH["Xác minh quyền truy cập B và dữ liệu"]
    SAFE --> AUTH
    AUTH --> ALLOWED{"Được phép xem B?"}
    ALLOWED -- "Không" --> FALLBACK["Đăng nhập lại / không có quyền / B đã xóa"]
    ALLOWED -- "Có" --> ROUTE["Chọn scene và chuyển đúng route tới B"]
    ROUTE --> DEDUP["Đánh dấu đích đã xử lý; không push lặp"]
~~~

Một **notification ID hoặc deep link** chỉ là chỉ dẫn vị trí muốn mở. Bất cứ kiểm tra quyền truy cập nào cũng phải dùng session hiện tại và quy tắc backend; không hiển thị nội dung nhạy cảm từ payload trước khi xác thực. Nếu B bị xóa, đã hết hạn hoặc không thuộc người dùng, app cần một fallback hiểu được và đường về danh sách.

### 13.1. Cold launch và warm launch

| Khía cạnh | Warm launch / app còn sống | Cold launch / process mới |
|---|---|---|
| Dữ liệu editor | Có thể còn trong RAM, nhưng không nên tin là đã lưu | Phải phục hồi từ lưu trữ bền vững. |
| Router | Có thể đã có NavigationStack/UIViewController | Root UI và session có thể chưa tạo. |
| Notification response | Có thể đến khi UI đang hoạt động lại | Có thể đến sớm; cần giữ pending destination. |
| Xác thực | Có thể còn token, nhưng quyền vẫn có thể đổi | Có thể cần nạp session hoặc đăng nhập lại. |
| Điều hướng | Cần bảo vệ bản nháp đang sửa | Chờ phục hồi dữ liệu và chọn route hợp lệ. |
| Test bắt buộc | Từ màn hình A chuyển sang B | Từ trạng thái app không chạy tới B, kể cả offline và hết phiên. |

### 13.2. Chống sự kiện lặp và cạnh tranh

- Một notification có thể được nhận trong nhiều đường đi tùy kiến trúc; **không tạo hai lệnh điều hướng từ cùng một hành động**.
- Nếu đã ở báo cáo B, xử lý nhấn thông báo trỏ đến B theo chính sách làm mới, không tự push thêm nhiều bản B.
- Nếu hai thông báo A/B được nhấn gần nhau, xác định quy tắc **đích mới nhất hoặc hàng đợi**, tránh route cạnh tranh.
- Tránh phát nhiều request fetch B chỉ vì UI được tạo lại hoặc scenePhase active liên tiếp.
- Nếu route cần đợi đăng nhập, giữ request có giới hạn và kiểm tra lại quyền sau xác thực.

## 14. Quyền thông báo và trải nghiệm khi bị từ chối

Với UserNotifications, ứng dụng có thể xin quyền thông báo bằng API thích hợp:

~~~swift
import UserNotifications

func askForNotificationPermission() async throws -> Bool {
    let center = UNUserNotificationCenter.current()
    return try await center.requestAuthorization(
        options: [.alert, .badge, .sound]
    )
}
~~~

Đây là **lời gọi xin quyền**, không nên chạy vô điều kiện trong mọi lần mở ứng dụng. Quy trình sản phẩm cần giải thích giá trị của thông báo, kiểm tra trạng thái hiện hành và phản hồi nếu người dùng từ chối. Quyền trình bày **alert/sound/badge** và quyền nhận cập nhật nội bộ không đồng nhất với xác thực backend.

Các trạng thái thông báo có thể thay đổi qua Settings và tùy chính sách iOS, bao gồm quyền tạm thời hoặc cấu hình đặc biệt. Khi ứng dụng trở lại foreground, kiểm tra **notification settings** khi chức năng cần, không sử dụng kết quả xin quyền cũ như một sự thật vĩnh viễn.

**Không được ép người dùng cho phép thông báo mới được xem báo cáo**, nếu thông báo không phải điều kiện nghiệp vụ thiết yếu. Mọi trạng thái quan trọng phải có đường truy cập trong ứng dụng.

## 15. Kiểm thử local notification: kiểm soát đầu vào trước

Local notification cho phép tạo tình huống **nhấn thông báo và mở route** mà không phải cấu hình đầy đủ server/APNs. Ví dụ đặt lịch một thông báo thử nghiệm sau khoảng ngắn:

~~~swift
import UserNotifications

func scheduleExampleNotification() async throws {
    let content = UNMutableNotificationContent()
    content.title = "Công việc mới"
    content.body = "Nhấn để xem công việc B"
    content.sound = .default
    content.userInfo = ["report_id": "WO-B"]

    let trigger = UNTimeIntervalNotificationTrigger(
        timeInterval: 8,
        repeats: false
    )
    let request = UNNotificationRequest(
        identifier: "test-work-order-B",
        content: content,
        trigger: trigger
    )

    try await UNUserNotificationCenter.current().add(request)
}
~~~

**Điều kiện chạy:** app cần đã thực hiện quy trình xin quyền thích hợp cho nội dung hiển thị, delegate đã được thiết lập và thiết bị/Simulator cho phép trình bày thông báo trong tình huống thử. Đây chỉ là local notification; nó **không kiểm chứng token APNs, cấu hình máy chủ, delivery push qua mạng hay entitlement remote notification**.

### 15.1. Thử nhiều trạng thái với cùng một thông báo

1. **Foreground:** đang nhìn báo cáo A, local notification xuất hiện; kiểm tra cách trình bày và không tự chuyển sang B khi chưa nhấn.
2. **Background:** đưa app vào nền, chờ notification rồi nhấn; kiểm tra route B và dữ liệu A.
3. **Cold launch:** đảm bảo process không còn chạy, dùng một notification được hệ thống trình bày để mở app; kiểm tra pending route không mất.
4. **Permission denied:** từ chối quyền, kiểm tra màn hình vẫn thấy dữ liệu cần thiết; đừng suy đoán có banner.
5. **Offline:** ngắt mạng rồi nhấn notification; kiểm tra đường fallback hoặc hiển thị dữ liệu cache đúng mức.

Không coi một lần nhấn local notification hoạt động là bằng chứng remote push sẽ được phân phối trong mọi trạng thái.

## 16. Kiểm thử remote push và APNs

Đối với một bản build hỗ trợ push thực tế, kiểm tra:

- **Bundle identifier, entitlement và Push Notifications capability** đúng với build.
- Môi trường **APNs sandbox/production** tương ứng với cấu hình và cách phân phối.
- Việc đăng ký thiết bị, lấy token và chuyển token an toàn cho backend có cập nhật/thu hồi thích hợp.
- Server gửi payload đúng định dạng và có logic định danh công việc.
- Người dùng đã cho phép các hình thức trình bày cần thiết.
- Màn hình thực tế xử lý **foreground, background, cold launch và permission denied**.

**Payload ví dụ minh họa** cho tình huống người dùng nhấn thông báo đi tới công việc B:

~~~json
{
  "aps": {
    "alert": {
      "title": "Công việc mới",
      "body": "Nhấn để xem chi tiết"
    },
    "sound": "default"
  },
  "report_id": "WO-B"
}
~~~

Payload không chứa mô tả chi tiết nhạy cảm của báo cáo, token, địa chỉ khách hàng hoặc dữ liệu mà người chưa mở khóa điện thoại không nên nhìn thấy. **report_id** chỉ là gợi ý đích, không thay kiểm tra quyền.

Trong một số phiên bản Xcode và Simulator hỗ trợ, có thể dùng lệnh thử push trên Simulator:

~~~bash
xcrun simctl list devices available
xcrun simctl push booted com.example.FieldNotes notification.apns
~~~

Ở ví dụ, **notification.apns** phải chứa JSON hợp lệ như payload minh họa và **com.example.FieldNotes** phải được thay bằng Bundle Identifier của app đang cài trên Simulator. Trước khi thực hiện, kiểm tra tính năng và cú pháp của Xcode/Simulator đang dùng. **simctl push mô phỏng việc nhận notification**, không xác thực toàn bộ hành trình phân phối APNs server-to-device.

Muốn kiểm thử **APNs thực tế**, dùng thiết bị và cấu hình phát triển/phát hành phù hợp; kết quả trên Simulator không thay thế kiểm tra quyền, token, delivery và hành vi ngoài thực địa.

### 16.1. Silent push không phải bản sao của notification có banner

Một payload cập nhật nền có cách cấu hình và điều kiện khác notification hiển thị, chẳng hạn thông tin gợi ý **content-available** theo quy định APNs. Nó có thể được hệ thống trì hoãn, gom hoặc không cho chạy dựa trên trạng thái thiết bị/app; **không đặt yêu cầu “phải đồng bộ trong N giây”** chỉ dựa vào silent push.

Đặc biệt khi app bị người dùng force-quit hoặc thiết bị tiết kiệm pin, không được hứa rằng handler nền luôn chạy. Hệ thống đồng bộ phải **khôi phục được từ database/hàng đợi** khi ứng dụng có cơ hội thực thi trở lại.

## 17. Ma trận kiểm thử gián đoạn và notification

| Mã | Điều kiện trước | Hành động | Kết quả mong đợi |
|---|---|---|---|
| **L01** | Form A có ghi chú chưa cam kết lưu | Cuộc gọi đến rồi từ chối | Trở về A, không xóa ghi chú; trạng thái lưu chính xác. |
| **L02** | A đã xác nhận “Đã lưu trên thiết bị” | Chuyển sang app khác và quay lại | A tồn tại, không gửi trùng, hiển thị trạng thái mới nếu có. |
| **L03** | A đang chỉnh sửa | Mở Control Center rồi đóng | Không tự tạo bản A khác hoặc trigger lệnh lưu hai lần. |
| **L04** | A đang lưu theo cơ chế autosave | Khóa máy rồi mở khóa | Kiểm tra kết quả ghi thật; không giả định lần ghi cuối đã thành công. |
| **L05** | A đã lưu bền vững, app ở nền | iOS kết thúc tiến trình, mở app lại | Đọc A từ storage; không phụ thuộc @State của tiến trình cũ. |
| **L06** | App foreground, đang xem A | Có notification B | Quyết định banner theo policy, không tự chuyển khi chưa nhấn. |
| **L07** | App background, còn process | Nhấn notification B | Đúng route B sau khi bảo vệ tiến độ A. |
| **L08** | App chưa chạy | Nhấn notification B đã nhận | Cold launch mở B sau chuẩn bị session/UI; không mất pending route. |
| **L09** | App đang sửa A | Nhấn notification B hai lần hoặc nhiều callback | Không push B lặp; không tạo duplicate. |
| **L10** | Đăng nhập đã hết hạn | Nhấn notification B | Yêu cầu xác thực, kiểm tra quyền trước khi mở B. |
| **L11** | B đã bị xóa hoặc bị thu hồi quyền | Nhấn notification B | Không lộ dữ liệu, có thông điệp và đường về hợp lý. |
| **L12** | Không có mạng | Nhấn notification B | Dùng cache hợp lệ hoặc thông báo offline, không crash. |
| **L13** | Người dùng từ chối quyền thông báo | App đang hoạt động | Vẫn truy cập và xem trạng thái qua UI; không ép cấp quyền. |
| **L14** | App có hai cửa sổ trên iPad | Nhấn notification B | Đúng scene được chọn theo policy; không ghi đè route của cửa sổ còn lại. |
| **L15** | App vào nền, có đồng bộ chờ | Mạng đến rồi mất, app mở lại | Retry idempotent, không báo server thành công khi chưa xác nhận. |
| **L16** | Quyền ảnh/camera đã cấp | Vào Settings thu hồi rồi quay lại | Kiểm tra lại quyền và có fallback, không lặp prompt. |
| **L17** | VoiceOver đang bật | Nhấn notification dẫn đến B | Focus và nhãn giao diện hợp lý; có lối Back dễ hiểu. |
| **L18** | iPhone chữ lớn, bản dịch dài | Quay lại từ gián đoạn | Không mất nút Lưu/Đóng; nội dung không bị cắt. |

**Mỗi test case phải ghi rõ** phiên bản iOS/iPadOS, thiết bị, build, trạng thái app trước thử (foreground/background/terminated), loại notification, mạng, quyền và bằng chứng kết quả. Test định kỳ trên nhiều phiên bản/thiết bị giúp phát hiện lỗi thay đổi hành vi giữa các bản OS.

## 18. Kiểm thử tự động: tầng nào xác minh được điều gì?

| Tầng kiểm thử | Ví dụ | Không chứng minh được |
|---|---|---|
| **Unit test** | Route parser nhận/loại payload; autosave/version; chống trùng | APNs thực sự phát và iOS khởi chạy từ notification. |
| **Integration test** | Repository lưu nháp; migration; retry/idempotency giả lập backend | Hành vi gọi điện thật hoặc snapshot hệ thống. |
| **UI test (XCTest)** | Điều hướng sau khi root nhận pending route; mở modal; khôi phục màn hình | Mọi trạng thái OS bị đình chỉ hoặc push delivery thực. |
| **Simulator manual** | Scene phase, local notification, simctl push khi hỗ trợ | Toàn bộ hành vi thiết bị thật, APNs đường mạng, pin. |
| **Thiết bị thật** | Cuộc gọi, khóa máy, push thật, quyền, đổi app, mạng yếu | Tất cả phiên bản iOS hoặc loại máy chỉ từ một thiết bị. |
| **Backend/observability** | Xác nhận ID báo cáo và kết quả đồng bộ | Người dùng đã đọc banner/thông báo. |

### 18.1. Unit test cho pending route

Tách parser dữ liệu đầu vào thành hàm thuần, ví dụ:

~~~swift
struct ReportDestination: Equatable {
    let id: String
}

func parseReportDestination(
    from userInfo: [AnyHashable: Any]
) -> ReportDestination? {
    guard let id = userInfo["report_id"] as? String,
          !id.isEmpty,
          id.count <= 128 else {
        return nil
    }
    return ReportDestination(id: id)
}
~~~

Test parser với các trường hợp **thiếu khóa, sai kiểu, chuỗi rỗng, chuỗi quá dài, ID hợp lệ**. Ràng buộc độ dài là ví dụ kiểm tra cú pháp, **không thay thế xác thực quyền**. Có thể thêm bộ lọc ký tự và định dạng ID thực tế nếu sản phẩm có quy ước.

### 18.2. Test phục hồi nháp

Một kiểm thử tích hợp nên:

1. Tạo A với ID cố định.
2. Ghi nội dung A thông qua repository, nhận xác nhận thành công.
3. Giải phóng ViewModel hoặc khởi tạo repository mới, tùy tầng test.
4. Đọc lại A và đối chiếu nội dung, revision, ảnh tham chiếu.
5. Kiểm tra một thao tác lưu thất bại không được báo thành công.

Chỉ thử ViewModel trong cùng tiến trình **không đủ để chứng minh process death**. Cần kịch bản thiết bị/ứng dụng tái khởi chạy và xác nhận dữ liệu trên nguồn lưu thực tế.

## 19. Thu thập bằng chứng với Xcode và thiết bị

Khi debug các lỗi khó tái hiện:

- Ghi lại **scene ID**, tên màn hình, route và những chuyển trạng thái quan trọng, nhưng **không log nội dung báo cáo nhạy cảm**.
- Phân biệt thông điệp **notification received**, **notification presented**, **notification tapped**, **route queued**, **route consumed**, **route authorized**.
- Ghi thời điểm **save requested**, **save confirmed**, **sync queued**, **server acknowledged** theo ID không nhạy cảm hoặc mã chẩn đoán.
- Sử dụng breakpoint trong **scenePhase**, UISceneDelegate và UNUserNotificationCenterDelegate.
- Quan sát request mạng bằng công cụ phù hợp; dùng thiết bị thật để đánh giá phản ứng khi khóa máy/đổi app.
- Dùng các bài test có điều kiện xác định, thay vì đoán theo vài giây chờ không kiểm soát.

**Lưu ý:** debugger có thể ảnh hưởng lịch thực thi hoặc giữ một số trạng thái khác với vận hành bình thường. Nếu chỉ tái hiện khi không gắn debugger, kiểm tra build thử nghiệm và log an toàn trên thiết bị.

## 20. Gherkin: tiêu chí nghiệm thu cho các gián đoạn quan trọng

~~~gherkin
Feature: Bảo vệ bản nháp và điều hướng từ thông báo trên iOS

  Scenario: Cuộc gọi làm gián đoạn form nhập
    Given kỹ thuật viên đang nhập ghi chú cho báo cáo A
    When cuộc gọi đến làm scene tạm mất trạng thái active
    And người dùng quay về FieldNotes
    Then nội dung đã cam kết lưu của A vẫn được giữ
    And trạng thái bản nháp không bị hiển thị sai là đã đồng bộ

  Scenario: Nhấn thông báo khi ứng dụng đang ở nền
    Given báo cáo A có thay đổi chưa được xử lý
    And ứng dụng đang ở nền
    When người dùng nhấn thông báo về công việc B
    Then ứng dụng bảo vệ tiến độ A theo chính sách lưu
    And kiểm tra đăng nhập và quyền truy cập B
    And chỉ điều hướng tới B nếu hợp lệ

  Scenario: Khởi chạy lạnh từ thông báo
    Given tiến trình FieldNotes chưa chạy
    And thiết bị đã nhận một notification hợp lệ về B
    When người dùng nhấn notification
    Then hệ thống có thể khởi chạy FieldNotes
    And ứng dụng giữ route chờ cho đến khi session và UI sẵn sàng
    And không điều hướng hai lần tới B

  Scenario: Không có mạng khi nhấn thông báo
    Given người dùng đang ngoại tuyến
    When nhấn thông báo trỏ tới B
    Then ứng dụng không suy diễn dữ liệu server hiện tại từ payload
    And hiển thị dữ liệu cache được phép xem hoặc hướng xử lý offline phù hợp
    And không tạo yêu cầu đồng bộ trùng

  Scenario: Khôi phục sau khi iOS kết thúc tiến trình
    Given bản nháp A đã được xác nhận lưu bền vững
    When iOS kết thúc tiến trình khi app đang ở nền
    And kỹ thuật viên mở ứng dụng trở lại
    Then A được nạp lại từ repository
    And việc khôi phục không phụ thuộc callback kết thúc đã chạy
~~~

## 21. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| “Ứng dụng sẽ luôn có onBackground trước khi bị kill” | Mất ký tự vừa nhập hoặc ảnh chưa ghi | Lưu theo giao thức nghiệp vụ, không lệ thuộc callback cuối. |
| “inactive nghĩa là app đã chuyển nền” | Dừng quá mức hoặc gửi lặp sau permission prompt | Phân biệt active/inactive/background. |
| “Push đến tức người dùng đã xem” | Trạng thái UX và analytics sai | Tách accepted/delivered/presented/tapped/handled. |
| “Nhấn notification là có quyền xem dữ liệu” | Lộ thông tin công việc khác | Xác thực session, phân quyền và nội dung trước khi mở. |
| “Cold launch có root view sẵn để push” | Mất route hoặc crash | Pending route và handshake UI/session readiness. |
| “Silent push bảo đảm cập nhật đúng giờ” | Đồng bộ không chạy ở một số trạng thái | Lưu hàng đợi, retry và cơ chế nền phù hợp. |
| “Force-quit giống system termination” | Dự đoán sai tác vụ nền và callback | Kiểm thử hai trường hợp và ghi rõ điều kiện. |
| “Nhiều scene dùng chung một navigation path” | Thông báo chuyển nhầm cửa sổ iPad | Quản lý route/selection theo scene. |
| “Chỉ cần gọi save trong scenePhase.background” | Một số dữ liệu không kịp ghi | Autosave/explicit save với xác nhận bền vững. |
| “Chỉ có một request nên không thể trùng” | Timeout gây retry tạo bản ghi trùng | ID ổn định, idempotency, đối soát backend. |
| “Test notification bằng Simulator đủ cho release” | Bỏ qua APNs thực, quyền và khác biệt thiết bị | Test remote push trên thiết bị thật. |
| “Thông báo từ chối quyền thì app vô dụng” | Chặn nghiệp vụ không cần thiết | Có trạng thái trong app, không ép cấp quyền. |
| “Chỉ kiểm thử UI khi online” | App crash hoặc mở nội dung rỗng khi mất mạng | Test cache/offline, fallback và quyền. |
| “Thay tab khi mở thông báo không ảnh hưởng editor” | Mất bản nháp chưa lưu hoặc lạc ngữ cảnh | Bảo vệ nháp, xác định route và lối quay lại. |

## 22. Bài thực hành: thiết kế và kiểm thử FieldNotes

### 22.1. Đề bài

Một nhóm phát triển ứng dụng FieldNotes dùng SwiftUI. Người dùng có ba tab: **Công việc**, **Báo cáo**, **Cài đặt**. Từ tab Công việc, họ mở A và tạo biên bản có ghi chú, ảnh và trạng thái đồng bộ. Hệ thống có thể gửi notification “Công việc B được giao”. Ứng dụng hỗ trợ lưu nháp offline; yêu cầu quan trọng là **không mất dữ liệu đã xác nhận lưu**, không hiển thị sai trạng thái server và không mở dữ liệu khi người dùng hết quyền.

Mục tiêu kiểm thử bao gồm: **cuộc gọi, chuyển ứng dụng, khóa màn hình, cold launch/warm launch từ notification, quyền thông báo bị từ chối, iPad đa scene và process death**. Đây là tình huống giả định để học tập; không có số liệu hoặc cam kết kỹ thuật bên ngoài đề bài.

### 22.2. Nhiệm vụ

1. Vẽ sơ đồ ba lớp: **scene UI → repository bản nháp → bộ đồng bộ** và một tuyến riêng **notification response → pending route → authorization → scene router**.
2. Lập bảng **state lifecycle** gồm active/inactive/background/suspended/terminated và nêu ở đâu không có callback đáng tin cậy.
3. Chọn chính sách lưu ghi chú: explicit save hoặc autosave có debounce. Mô tả điều kiện xác nhận, ghi lỗi và tránh ghi ngược revision.
4. Viết ví dụ SwiftUI **onChange(scenePhase)** chỉ kích hoạt refresh có kiểm soát, không tự gửi báo cáo.
5. Viết pseudo-code cho delegate nhận **willPresent** và **didReceive response**; cho biết tại sao chúng là hai hành vi khác nhau.
6. Thiết kế **pending notification route** để xử lý cold launch, và policy khi cùng lúc có hai notification khác nhau.
7. Viết tối thiểu **tám test case**, trong đó bắt buộc có nhấn thông báo foreground, warm launch, cold launch, offline, hết phiên, process death, quyền bị từ chối và iPad có hai scene.
8. Kiểm thử **local notification** và **remote push** riêng biệt; nêu giới hạn của simctl push.
9. Ghi lại bằng chứng cần thu: scene ID, trạng thái lưu, notification action, route được xử lý, xác nhận backend.
10. Phân tích nếu chuyển sang Flutter hoặc React Native, phần nào chia sẻ được và phần nào vẫn cần kiểm chứng bằng native iOS.

### 22.3. Gợi ý tự đối chiếu

- Không dựa vào callback background/termination như lời hứa lưu cuối cùng.
- Bản nháp có **ID và nơi lưu bền vững**, trạng thái sync tách xác nhận server.
- Thông báo không mang quyền truy cập; luôn xác thực và phân quyền trước route.
- Cold launch không làm mất pending destination; xử lý xong không push hai lần.
- Có đường an toàn khi offline, hết phiên hoặc công việc không còn tồn tại.
- iPad đa cửa sổ không tự dùng chung một navigation path toàn ứng dụng.
- Silent push và BGTaskScheduler không bị xem là cơ chế bảo đảm chạy đúng giờ.
- Local notification, push mô phỏng và APNs thực tế được đánh giá như ba lớp kiểm thử khác nhau.
- Có bài thử trên **thiết bị thật**, bao gồm gián đoạn và khôi phục dữ liệu sau tiến trình mới.

## 23. Tài liệu chính thức nên tham khảo

- [Apple — Managing your app's life cycle](https://developer.apple.com/documentation/uikit/managing-your-app-s-life-cycle): vòng đời ứng dụng và scene.
- [Apple — ScenePhase](https://developer.apple.com/documentation/swiftui/scenephase): giá trị môi trường SwiftUI cho vòng đời scene.
- [Apple — UserNotifications](https://developer.apple.com/documentation/usernotifications): cấu hình, lập lịch và xử lý thông báo.
- [Apple — UNUserNotificationCenterDelegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate): trình bày khi foreground và nhận phản hồi.
- [Apple — Registering your app with APNs](https://developer.apple.com/documentation/usernotifications/registering-your-app-with-apns): cấu hình remote push.
- [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): lập lịch tác vụ nền trong phạm vi hỗ trợ.
- [Apple — Preserving your app's UI across launches](https://developer.apple.com/documentation/uikit/preserving-your-app-s-ui-across-launches): phục hồi UI theo cơ chế phù hợp.

Tài liệu có thể đổi đường dẫn hoặc chi tiết theo các phiên bản iOS/Xcode. Khi triển khai, kiểm tra **availability**, quyền, entitlement và hành vi thật trên OS mà sản phẩm hỗ trợ.

## 24. Kết luận

**Kiểm thử vòng đời iOS phải đánh giá được cả ba trục: trạng thái scene/tiến trình, tính bền vững của dữ liệu và đường mở nội dung từ thông báo.** Cuộc gọi hoặc Control Center có thể khiến scene inactive; chuyển ứng dụng đưa scene vào nền; hệ điều hành có thể suspend hoặc kết thúc tiến trình mà không gọi một callback cuối đáng tin cậy. Vì thế, bản nháp phải được lưu đúng thời điểm nghiệp vụ, công việc đồng bộ cần cơ chế retry/idempotency phù hợp và UI chỉ phản ánh những trạng thái đã được xác nhận. Khi nhấn thông báo, đặc biệt trong cold launch, ứng dụng phải giữ đích chờ, phục hồi session, kiểm tra quyền, chọn đúng scene và tránh route trùng. Kiểm thử trên Simulator hữu ích để tái hiện một phần hành vi, nhưng các tình huống push APNs, cuộc gọi, khóa máy, pin và giới hạn nền vẫn cần được xác minh trên thiết bị iOS thật.
