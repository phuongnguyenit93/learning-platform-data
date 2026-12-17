# Di trú từng phần từ giao diện cũ mà vẫn giữ hành vi

## 1. Tại sao không nên viết lại toàn bộ giao diện trong một lần?

Một ứng dụng di động đã vận hành nhiều năm thường có những phần giao diện gắn sâu với **điều hướng, trạng thái biểu mẫu, quyền hệ thống, lưu trữ ngoại tuyến, thiết bị ngoại vi, analytics và quy trình nghiệp vụ**. Việc chuyển từ **UIKit sang SwiftUI** trên iOS hoặc từ **Android Views/XML sang Jetpack Compose** trên Android có thể giúp tăng tốc phát triển và tổ chức UI rõ ràng hơn; nhưng nếu thay toàn bộ giao diện cùng lúc, nhóm dễ làm mất những hành vi đang hoạt động mà người dùng không nhìn thấy trong bản thiết kế.

**Di trú từng phần (incremental migration)** nghĩa là thay từng màn hình, từng vùng giao diện hoặc từng thành phần, trong khi ứng dụng cũ và mới **cùng tồn tại có kiểm soát**. Mục tiêu chính không phải đổi hết công nghệ trong một sprint, mà là chuyển đổi có thể kiểm chứng, quay lui và phát hành an toàn.

Ví dụ xuyên suốt là ứng dụng giả định **FieldNotes** cho kỹ thuật viên kiểm tra thiết bị. Ứng dụng có màn hình danh sách công việc, chi tiết thiết bị, chụp ảnh hiện trường, biên bản nhập ngoại tuyến và đồng bộ nền. Bản iOS đang dùng **UINavigationController, UITableView và UIViewController**; bản Android đang dùng **Activity, Fragment, XML layout và RecyclerView**. Nhóm muốn dùng SwiftUI/Compose cho những màn hình phát triển mới, nhưng **không được mất nháp, đổi hành vi Back, gửi trùng báo cáo hoặc xin thêm quyền không cần thiết**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Lập **hợp đồng hành vi (behavior contract)** trước khi thay UI.
2. Chọn ranh giới chuyển đổi: **component, screen hoặc navigation flow**.
3. Nhúng **SwiftUI vào UIKit** bằng UIHostingController/UIHostingConfiguration và **UIKit vào SwiftUI** bằng Representable.
4. Nhúng **Compose vào Android Views** bằng ComposeView và **Views vào Compose** bằng AndroidView/AndroidViewBinding.
5. Giữ nguyên owner của navigation, state, dữ liệu, quyền và tác vụ nền trong giai đoạn chuyển tiếp.
6. Tránh các lỗi lifecycle, duplicate callback, mất focus, leak, reset identity và xử lý Back hai lần.
7. Thiết kế ma trận kiểm thử parity, quy trình rollout, feature flag và phương án rollback.

**Phạm vi:** bài tập trung vào kỹ thuật di trú giữa UIKit/SwiftUI và Android Views/Jetpack Compose. Các đoạn mã là ví dụ cần tích hợp vào dự án có SDK, dependency, class và resource tương ứng; đối chiếu tài liệu Apple/AndroidX hiện hành theo deployment target, minSdk và phiên bản toolchain.

## 2. “Giữ hành vi” cụ thể là giữ những gì?

Việc hai màn hình trông giống nhau trong ảnh chụp **không chứng minh chúng tương đương về hành vi**. Trước khi bắt đầu, xác định các cam kết quan trọng của màn hình cũ:

| Nhóm hành vi | Ví dụ ở FieldNotes | Cách kiểm chứng |
|---|---|---|
| **Điều hướng** | Danh sách → Chi tiết A → Quay lại đúng danh sách đã lọc | Back, gesture, deep link và trạng thái stack. |
| **Nhập liệu** | Gõ ghi chú, đổi trường, mở bàn phím, lưu nháp | Focus, validation, bản nháp và lỗi lưu. |
| **Dữ liệu ngoại tuyến** | Không có mạng vẫn xem nháp đã tải và lưu thông tin | Kill/relaunch, truy vấn database, UI state chính xác. |
| **Quyền** | Chụp ảnh khi được phép; khi từ chối có lối tiếp tục | Permission prompt, settings change, fallback. |
| **Tác vụ nền** | Đồng bộ khi điều kiện cho phép, không tạo báo cáo trùng | Retry, idempotency, xác nhận backend. |
| **Vòng đời** | Nhận cuộc gọi, đổi app, xoay máy, đổi scene/window | Không crash, không leak, đúng state khi quay lại. |
| **Accessibility** | VoiceOver/TalkBack đọc đúng nút và lỗi biểu mẫu | Nhãn, focus, cỡ chữ lớn, touch target. |
| **Trực quan** | Safe area, spacing, color, dark mode | So sánh màn hình trên các kích thước và chế độ. |
| **Quan sát hệ thống** | Analytics chỉ ghi một lần khi gửi thành công | Event ID, logging, số lần thực thi. |

### 2.1. Hợp đồng hành vi mẫu

**Luồng:** kỹ thuật viên mở công việc A, nhập biên bản, chọn ảnh và lưu nháp.

**Điều kiện trước:** đã đăng nhập, A còn quyền truy cập, có hoặc không có kết nối mạng.

**Hành vi phải giữ:**

1. A được mở bằng **ID ổn định**, không bằng chỉ số hàng trong danh sách.
2. Biểu mẫu hiển thị dữ liệu từ repository, kể cả nháp offline.
3. Khi người dùng nhấn **Lưu**, UI chỉ thông báo **“Đã lưu trên thiết bị”** sau khi ghi bền vững thành công.
4. Bấm Back, vuốt quay lại hoặc đóng modal không làm mất thay đổi đã cam kết lưu.
5. Quyền camera bị từ chối không làm ứng dụng crash; nếu nghiệp vụ cho phép, có đường chọn ảnh hoặc lưu thiếu ảnh.
6. **“Đã đồng bộ”** chỉ xuất hiện sau xác nhận backend.
7. Một lần nhấn **Gửi** không phát thành hai request nghiệp vụ chỉ vì cả lớp giao diện cũ và mới cùng nhận sự kiện.

Hợp đồng này nên trở thành **test case trước khi viết UI mới**. Giao diện có thể thay cách dựng View mà vẫn phải bảo toàn ý nghĩa của các nút và trạng thái.

## 3. Kiến trúc chuyển tiếp: thay renderer, không nhân đôi nghiệp vụ

Nguyên tắc cốt lõi: **UI cũ và UI mới có thể khác công nghệ, nhưng không nên tạo hai nguồn sự thật cho cùng dữ liệu nghiệp vụ**.

~~~mermaid
flowchart TD
    USER["Tương tác người dùng"] --> ROUTER["Navigation owner / route coordinator"]
    ROUTER --> LEGACY["Màn hình cũ: UIKit hoặc Android Views"]
    ROUTER --> NEWUI["Màn hình mới: SwiftUI hoặc Compose"]
    LEGACY --> VM["Presentation adapter / ViewModel dùng chung logic"]
    NEWUI --> VM
    VM --> REPO["Repository: nguồn dữ liệu nhất quán"]
    REPO --> DB["Database / file ngoại tuyến"]
    REPO --> SYNC["Sync coordinator / worker nền"]
    SYNC --> SERVER["Backend: xác nhận nghiệp vụ"]
    SERVER --> REPO
    VM --> OBS["UI state: loading, nháp, lỗi, trạng thái gửi"]
    OBS --> LEGACY
    OBS --> NEWUI
~~~

Sơ đồ minh họa **ranh giới trách nhiệm**, không bắt buộc cả hai OS dùng cùng kiểu ViewModel hoặc một module code chung. UIKit thường dùng observable model/delegate/Combine; Android Views và Compose có thể cùng dùng ViewModel và StateFlow. Trọng tâm là một hệ thống quy tắc nghiệp vụ nhất quán:

- **Repository** quyết định dữ liệu đã lưu, trạng thái đồng bộ và nguồn xác nhận.
- **ViewModel/presenter** xây dữ liệu hiển thị và lệnh người dùng.
- **Navigation owner** quản lý Back, route và modal; không để cả UI cũ và mới cùng push một đích.
- **UI adapter** nhận state và gửi các action rõ ràng; không tự tạo lệnh upload ở mỗi lần render.

### 3.1. “Một chủ sở hữu” cho từng trách nhiệm

| Trách nhiệm | Chủ sở hữu trong giai đoạn chuyển tiếp |
|---|---|
| Back stack của luồng đang dùng | UIKit UINavigationController hoặc Android NavController, **chọn một owner rõ ràng**. |
| State biểu mẫu đang nhập | Editor model / ViewModel có phạm vi được xác định. |
| Biên bản đã lưu | Repository/database, không phải View hoặc Compose state. |
| Quyền và ảnh | Permission/media workflow thống nhất theo OS. |
| Đồng bộ | Thành phần dữ liệu/worker, không phải callback lifecycle của View. |
| UI test selectors và analytics | Hợp đồng định danh, không phụ thuộc mỗi framework tự đặt ngẫu nhiên. |

Nếu cần chuyển owner giữa các giai đoạn, hãy thiết kế một **điểm cắt có thể đo lường và quay lui**, tránh tình trạng hai thư viện điều hướng cùng điều khiển một nút Back.

## 4. Chọn ranh giới di trú và thứ tự ưu tiên

Không phải lúc nào cũng nên bắt đầu bằng màn hình dễ nhìn nhất. Chọn **đơn vị thay thế nhỏ nhất có thể kiểm thử độc lập**.

| Ranh giới | Ví dụ | Lợi ích | Rủi ro |
|---|---|---|---|
| **Một thành phần** | Card trạng thái báo cáo, hàng danh sách | Chi phí tích hợp nhỏ, dễ A/B test | Quá nhiều bridge trong danh sách có thể tăng chi phí render. |
| **Một vùng màn hình** | Header hoặc form phụ nhúng trong Activity/UIViewController cũ | Giữ navigation hiện tại | Cần đồng bộ focus, insets và state giữa hai cây View. |
| **Một màn hình** | Chi tiết biên bản từ XML/UIKit sang Compose/SwiftUI | Ranh giới rõ, dễ đo hành vi | Lỗi Back và restoration nếu chuyển owner không rõ. |
| **Một luồng nhiều màn hình** | Wizard tạo báo cáo | Có thể tổ chức flow theo framework mới | Rủi ro cao về deep link, modal, quyền, hủy bỏ và lưu nháp. |
| **Toàn app** | Thay root/navigation cùng lúc | Cơ hội chuẩn hóa kiến trúc | Bề mặt hồi quy lớn nhất, rollback khó. |

**Thứ tự đề xuất:** bắt đầu từ component có trạng thái đơn giản; sau đó một màn hình ít quyền và ít nghiệp vụ; tiếp theo mới đến màn hình có biểu mẫu, ảnh, offline và điều hướng phức tạp. Nếu tính năng có SDK phần cứng hoặc camera đặc thù, nên thử sớm một **proof of integration** trước khi chốt thiết kế, không đợi gần phát hành.

### 4.1. Định nghĩa “đã di trú xong”

Một phần chỉ thực sự hoàn thành khi:

- Cùng dữ liệu đầu vào cho kết quả UX tương đương theo tiêu chí đã thống nhất.
- Back, modal, focus, trạng thái nhập và lỗi có hành vi đúng.
- Không có hai nguồn ghi trạng thái nghiệp vụ xung đột.
- Test tự động và test thiết bị thật vượt các ca bắt buộc.
- Có số liệu/nhật ký chẩn đoán đủ để theo dõi sau rollout.
- Có cách **tắt phần UI mới hoặc rollback phiên bản** nếu phát hiện lỗi nghiêm trọng.

## 5. iOS: đưa SwiftUI vào ứng dụng UIKit bằng UIHostingController

**UIHostingController** là một UIViewController dùng để chứa nội dung SwiftUI. Nó cho phép ứng dụng UIKit tiếp tục giữ UINavigationController, tab bar và routing cũ trong khi một màn hình riêng được viết lại bằng SwiftUI.

Ví dụ UIKit đang dùng UINavigationController và muốn mở màn hình tóm tắt biên bản mới:

~~~swift
import UIKit
import SwiftUI

struct ReportSummaryView: View {
    let reportID: String
    let onOpenEditor: () -> Void

    var body: some View {
        VStack(spacing: 16) {
            Text("Mã báo cáo: " + reportID)
            Button("Chỉnh sửa") {
                onOpenEditor()
            }
        }
        .navigationTitle("Tóm tắt báo cáo")
    }
}

final class LegacyReportsViewController: UIViewController {
    func openSummary(reportID: String) {
        let summary = ReportSummaryView(
            reportID: reportID,
            onOpenEditor: { [weak self] in
                self?.openLegacyEditor(reportID: reportID)
            }
        )
        let hosting = UIHostingController(rootView: summary)
        hosting.title = "Tóm tắt báo cáo"
        navigationController?.pushViewController(hosting, animated: true)
    }

    private func openLegacyEditor(reportID: String) {
        // Route tới editor cũ bằng coordinator của ứng dụng.
    }
}
~~~

**Ý nghĩa:** UIKit vẫn là **navigation owner**. SwiftUI render màn hình mới và gửi action qua closure cho coordinator/UIViewController. Không tạo thêm một NavigationStack đầy đủ trong màn hình SwiftUI chỉ để có nút Back nếu nó đã được **UINavigationController** quản lý, trừ khi có một luồng con được tách rõ.

### 5.1. Khi dùng UIHostingController làm child controller

Nếu chỉ thay một vùng UI bên trong màn hình UIKit:

~~~swift
func attachSwiftUICard(
    _ hosting: UIHostingController<ReportSummaryView>,
    to container: UIView
) {
    addChild(hosting)
    container.addSubview(hosting.view)
    hosting.view.translatesAutoresizingMaskIntoConstraints = false
    NSLayoutConstraint.activate([
        hosting.view.topAnchor.constraint(equalTo: container.topAnchor),
        hosting.view.bottomAnchor.constraint(equalTo: container.bottomAnchor),
        hosting.view.leadingAnchor.constraint(equalTo: container.leadingAnchor),
        hosting.view.trailingAnchor.constraint(equalTo: container.trailingAnchor)
    ])
    hosting.didMove(toParent: self)
}
~~~

Hàm được minh họa như **method nằm trong UIViewController cha** (vì dùng addChild và self). Khi loại child, cần thực hiện trình tự containment ngược phù hợp, gồm **willMove(toParent: nil), gỡ view và removeFromParent**. Không chỉ thêm hosting.view rồi bỏ qua UIViewController containment, đặc biệt nếu cần lifecycle/appearance đúng.

### 5.2. Cập nhật dữ liệu khi màn hình còn mở

Nếu chỉ tạo một lần **rootView** với giá trị reportID và state copy, màn hình không tự biết repository đã cập nhật. Cần cơ chế dữ liệu quan sát được (ObservableObject/Observation theo phiên bản) hoặc cập nhật **hosting.rootView** khi owner cung cấp input mới. Không tạo lại UIHostingController và push thêm một màn hình mỗi lần state phát ra.

**Điều cần thử:** Back gesture, appearance, navigation bar title, safe area, keyboard, dynamic type, VoiceOver và khôi phục khi người dùng chuyển ứng dụng.

## 6. iOS: dùng UIKit bên trong SwiftUI bằng Representable

Đôi khi một tính năng cũ chưa nên viết lại, ví dụ camera chuyên dụng, bộ quét mã, bản đồ tùy chỉnh hoặc trình biên tập dựa vào UIKit. SwiftUI hỗ trợ **UIViewRepresentable** cho UIView và **UIViewControllerRepresentable** cho UIViewController.

### 6.1. UIViewRepresentable: bọc một control cũ

Ví dụ bọc **UITextView** để minh họa giao tiếp state hai chiều:

~~~swift
import SwiftUI
import UIKit

struct LegacyNoteTextView: UIViewRepresentable {
    @Binding var text: String

    func makeUIView(context: Context) -> UITextView {
        let view = UITextView()
        view.delegate = context.coordinator
        view.font = UIFont.preferredFont(forTextStyle: .body)
        view.adjustsFontForContentSizeCategory = true
        return view
    }

    func updateUIView(_ view: UITextView, context: Context) {
        context.coordinator.parent = self
        if view.text != text {
            view.text = text
        }
    }

    func makeCoordinator() -> Coordinator {
        Coordinator(parent: self)
    }

    final class Coordinator: NSObject, UITextViewDelegate {
        var parent: LegacyNoteTextView

        init(parent: LegacyNoteTextView) {
            self.parent = parent
        }

        func textViewDidChange(_ textView: UITextView) {
            let value = textView.text ?? ""
            if parent.text != value {
                parent.text = value
            }
        }
    }
}
~~~

**Chú ý kỹ thuật:** ví dụ cập nhật **Coordinator.parent** trong updateUIView để delegate nhận Binding/configuration mới khi SwiftUI đổi input. Tránh gán text vô điều kiện trong updateUIView vì có thể làm nhảy cursor, mất vị trí chọn hoặc vòng callback. Cần thêm xử lý first responder, selection, input accessory, dynamic type và kích thước phù hợp.

### 6.2. UIViewControllerRepresentable: giữ một luồng UIKit chưa chuyển

~~~swift
import SwiftUI
import UIKit

struct LegacyScannerScreen: UIViewControllerRepresentable {
    let workOrderID: String
    let onScanned: (String) -> Void

    func makeUIViewController(context: Context)
        -> LegacyScannerViewController {
        let controller = LegacyScannerViewController()
        controller.workOrderID = workOrderID
        controller.onScanned = onScanned
        return controller
    }

    func updateUIViewController(
        _ controller: LegacyScannerViewController,
        context: Context
    ) {
        if controller.workOrderID != workOrderID {
            controller.workOrderID = workOrderID
        }
        controller.onScanned = onScanned
    }
}
~~~

**LegacyScannerViewController** là lớp UIKit của dự án giả định, phải tự được triển khai theo SDK quét thực tế. Điểm mấu chốt là **make** để tạo controller, **update** để đồng bộ input mới. Nếu controller giữ camera session, cần quản lý bắt đầu/dừng theo lifecycle, quyền camera và cleanup; không khởi động lại camera chỉ vì SwiftUI body được đánh giá lại.

### 6.3. Khi nào tiếp tục dùng UIKit?

Tiếp tục giữ thành phần cũ khi:

- Nó đã ổn định, được test kỹ và chưa mang lại lợi ích rõ nếu viết lại.
- Nó tích hợp SDK phần cứng, delegate hoặc thuật toán đặc thù.
- Nó có behavior focus/gesture/phụ trợ khó tái tạo trong thời gian hiện tại.
- Nhóm đang thử nghiệm kiến trúc, cần giảm bề mặt hồi quy.

Bridge là **chiến lược di trú**, không phải thất bại kỹ thuật. Nhưng nhiều bridge lồng nhau làm phức tạp ownership, vì vậy nên tài liệu hóa ranh giới và kế hoạch giảm nợ kỹ thuật khi có cơ sở.

## 7. iOS: SwiftUI trong cell UIKit với UIHostingConfiguration

Trên các hệ điều hành hỗ trợ, **UIHostingConfiguration** cho phép dùng SwiftUI làm nội dung của cell UIKit. Nó hữu ích để thay từng card/hàng trong **UITableView** hoặc **UICollectionView** mà chưa thay navigation và data source.

Ví dụ minh họa trong **cellForRowAt** của UITableView:

~~~swift
import SwiftUI
import UIKit

func configure(
    cell: UITableViewCell,
    report: ReportRowModel
) {
    if #available(iOS 16.0, *) {
        cell.contentConfiguration = UIHostingConfiguration {
            HStack {
                Text(report.title)
                Spacer()
                if report.pending {
                    Image(systemName: "clock")
                }
            }
            .accessibilityElement(children: .combine)
        }
    } else {
        // Dùng cấu hình cell UIKit hiện có cho deployment target cũ.
        cell.textLabel?.text = report.title
    }
}
~~~

**ReportRowModel** là model tự định nghĩa; ví dụ cũng cần được đặt trong context data source thích hợp. **UIHostingConfiguration được giới thiệu từ iOS 16** và không thể giả định có trên iOS thấp hơn. Cần có đường legacy hoặc nâng deployment target theo phân tích tập người dùng.

**Cảnh báo khi tái sử dụng cell:** một cell có thể được dùng lại để hiển thị bản ghi khác. Đừng đặt state nghiệp vụ chỉ trong một row content mà không xác định identity. Với danh sách cập nhật/reorder, dùng ID ổn định của model và để dữ liệu từ nguồn quan sát phù hợp. Tránh tự tạo UIHostingController mới cho mỗi lần cell hiển thị nếu giải pháp cấu hình hỗ trợ, chưa đo chi phí và chưa quản lý containment/lifecycle.

## 8. iOS: đưa dữ liệu và sự kiện qua ranh giới đúng cách

Ở giai đoạn di trú, một màn hình SwiftUI có thể được host trong UIKit nhưng dữ liệu và quyền vẫn do ứng dụng cũ quản lý. Giao thức rõ thường gồm:

| Hướng | Dạng trao đổi | Ví dụ |
|---|---|---|
| UIKit/Repository → SwiftUI | Input bất biến, ObservableObject, Binding hoặc adapter thích hợp | Trạng thái báo cáo, danh sách, lỗi load. |
| SwiftUI → UIKit/Coordinator | Closure/action có ngữ nghĩa nghiệp vụ | onSave, onOpenReport, onCancel. |
| UIKit lifecycle → adapter | Appearance và resource lifecycle theo containment | Camera, keyboard, observer. |
| Repository → cả hai UI | Một nguồn dữ liệu tin cậy | Biên bản đã lưu và trạng thái đồng bộ. |

### 8.1. Không để callback chạy hai lần

Nếu một button SwiftUI gửi action qua closure, **không thêm một UITapGestureRecognizer bọc lên cùng vùng** rồi cùng gọi lệnh lưu. Một lần chạm của người dùng phải được map sang **một command**. Với thao tác ghi mạng, cần có trạng thái đang xử lý và cơ chế idempotency vì vẫn có thể phát sinh retry/nhấn liên tiếp.

### 8.2. Swift Concurrency và cập nhật giao diện

Các thao tác cập nhật UIKit/SwiftUI UI phải được điều phối trên **MainActor/main thread** theo yêu cầu API. Tác vụ mạng/database chạy qua tầng thích hợp, còn kết quả được đưa trở lại UI model có kiểm soát. Khi View/UIViewController bị đóng, cần tránh callback bất đồng bộ cũ làm thay đổi màn hình mới có ID khác.

### 8.3. Cử chỉ, safe area, keyboard và theme

Đối với màn hình ghép UIKit + SwiftUI, cần kiểm tra:

- Ai sở hữu **navigation bar** và gesture Back?
- Nội dung SwiftUI có nằm dưới status bar, home indicator hoặc toolbar không?
- Keyboard có che nút Lưu, vùng text input có tự cuộn đúng không?
- Dynamic Type, dark mode, locale và RTL có được truyền nhất quán không?
- UIKit gesture recognizer và SwiftUI gesture có cạnh tranh ở cùng vùng chạm không?
- VoiceOver focus có trở về vị trí hợp lý sau khi đóng modal không?

Không sửa layout bằng cách tắt toàn bộ safe area hoặc cưỡng bức frame cố định trên mọi thiết bị; đo trên iPhone/iPad và các trạng thái bàn phím khác nhau.

## 9. Android: nhúng Compose vào màn hình Views/XML

Ứng dụng Android dùng **Activity/Fragment với XML** có thể đưa Compose vào một phần màn hình bằng **ComposeView**. Đây thường là điểm khởi đầu ít rủi ro hơn thay cả hệ thống navigation.

Ví dụ XML layout rút gọn của Fragment:

~~~xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical">

    <TextView
        android:id="@+id/legacy_title"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/reports_title" />

    <androidx.compose.ui.platform.ComposeView
        android:id="@+id/compose_report_status"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />
</LinearLayout>
~~~

Fragment gắn Composable vào ComposeView:

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.lifecycle.compose.collectAsStateWithLifecycle

class LegacyReportsFragment : Fragment(R.layout.fragment_reports) {
    private val viewModel: ReportsViewModel by viewModels()

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)

        val composeView =
            view.findViewById<ComposeView>(R.id.compose_report_status)

        composeView.setViewCompositionStrategy(
            ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
        )
        composeView.setContent {
            MaterialTheme {
                val state =
                    viewModel.uiState.collectAsStateWithLifecycle()
                StatusCard(
                    status = state.value.summary,
                    onRetry = viewModel::retryLoad
                )
            }
        }
    }
}

@Composable
fun StatusCard(
    status: String,
    onRetry: () -> Unit
) {
    Text(status)
    // Thêm hành động Retry trong UI thật nếu trạng thái yêu cầu.
}
~~~

**Điều kiện:** ví dụ giả định có Fragment XML **fragment_reports**, ID ComposeView, ReportsViewModel chứa **uiState.summary** và **retryLoad**. Phải khai báo dependency Compose, Lifecycle Compose, theme và toolchain tương thích. Đây là mẫu **lifecycle và data flow**, chưa phải class độc lập có thể build chỉ bằng copy.

### 9.1. Vì sao chọn DisposeOnViewTreeLifecycleDestroyed?

Fragment **có thể hủy View qua onDestroyView nhưng giữ lại instance Fragment** trong navigation/back stack. Composition phục vụ View không được giữ và cập nhật cây View đã bị hủy. **DisposeOnViewTreeLifecycleDestroyed** giúp gắn hủy composition với vòng đời của view tree phù hợp.

Không chọn strategy tùy tiện rồi quên kiểm tra:

- Fragment có thể tái tạo view sau điều hướng.
- ComposeView có thể được detach/attach khỏi window vì layout hoặc container.
- **ViewTreeLifecycleOwner** cần được thiết lập đúng trong hệ thống view tree.
- State cần phục hồi sau onDestroyView phải có owner hoặc saved-state strategy phù hợp.

Trong Fragment, mẫu lifecycle của ComposeView khác việc tạo ComposeView như một view độc lập được quản lý bởi adapter/cell. Mỗi bối cảnh có lifetime riêng, cần đối chiếu tài liệu AndroidX.

## 10. Android: giữ Views trong Compose bằng AndroidView

Khi chuyển phần lớn màn hình sang Compose nhưng còn control View khó thay thế, có thể dùng **AndroidView**.

~~~kotlin
import android.widget.TextView
import androidx.compose.runtime.Composable
import androidx.compose.ui.viewinterop.AndroidView

@Composable
fun LegacyStatusView(status: String) {
    AndroidView(
        factory = { context ->
            TextView(context).apply {
                textSize = 16f
            }
        },
        update = { textView ->
            if (textView.text.toString() != status) {
                textView.text = status
            }
        }
    )
}
~~~

**factory** tạo Android View trong lifetime của node tương ứng; **update** đồng bộ trạng thái mới của Compose sang View. Không tạo lại View ở mỗi recomposition. Nếu dùng EditText hoặc View có listener, phải quản lý **listener lifecycle**, ngăn vòng phản hồi và tránh gán text liên tục làm mất vị trí con trỏ/focus.

### 10.1. Dùng AndroidViewBinding cho XML phức tạp

AndroidX có **AndroidViewBinding** để tạo nội dung từ View Binding bên trong Compose. Cách này phù hợp khi đã có một layout XML với logic binding phức tạp nhưng chưa nên viết lại toàn bộ. Cần bật View Binding, thêm dependency Compose viewbinding tương ứng và quản lý Fragment được nhúng theo API được hỗ trợ.

Không dùng AndroidViewBinding như cách trì hoãn vô hạn việc phân định data ownership: XML View và Composable vẫn phải nhận **cùng nguồn state đúng**, và các callback cần được chuyển thành action thống nhất.

### 10.2. View recycling và performance

Với **LazyColumn**, những AndroidView nằm trong item có thể tạo/hủy nhiều View khi cuộn. API AndroidView có các overload hỗ trợ reuse/release View trong bối cảnh phù hợp, nhưng phải dùng đúng **onReset/onRelease** và xác minh state khi item đổi identity. Nếu một View giữ listener hoặc tham chiếu Activity sau khi rời composition, có nguy cơ leak.

**Đừng kết luận “Compose chậm” chỉ vì một màn hình chứa hàng trăm bridge AndroidView không được quản lý.** Đo chi phí tạo View, bố cục, phân bổ bộ nhớ và cuộn trên thiết bị thật; cân nhắc chuyển những cell lặp thường xuyên sang Compose thuần trước.

## 11. Android: thay từng Fragment nhưng giữ navigation cũ

Trong nhiều ứng dụng, **NavController** và graph Fragment đã hoạt động ổn định. Một lộ trình ít rủi ro là:

1. Giữ **Activity/NavHostFragment/Fragment navigation graph** làm owner của Back stack.
2. Thay UI của một Fragment từ XML sang **ComposeView** hoặc tạo một Fragment chuyên chứa Compose.
3. Tiếp tục nhận route arguments và ViewModel đúng phạm vi Fragment/destination.
4. Các Composable phát **onOpenDetail(id), onBack, onSave** cho Fragment/coordinator; không tự tạo một NavHost Compose toàn app chưa cần thiết.
5. Sau khi nhiều màn hình đã chuyển và test parity đạt, mới đánh giá có nên đổi owner sang Navigation Compose không.

### 11.1. Tránh có hai người xử lý Back

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Fragment NavController quản lý route; Composable cũng gọi BackHandler | Một Back có thể bị xử lý sai thứ tự | Xác định rõ lúc nào Composable xử lý (ví dụ đóng dialog), còn pop route do NavController. |
| Compose screen mở Dialog/BottomSheet | Back cần đóng modal trước | Ưu tiên semantics của modal; không pop cả màn hình. |
| Android system Back hoặc predictive back | Custom handler không tương thích | Kiểm thử trên các API target/OS được hỗ trợ. |
| Navigation deep link | Một route được xử lý ở Fragment và Compose cùng lúc | Có một router/coordinator chống trùng. |

**Activity Result API và quyền Android** vẫn dùng qua owner thích hợp. Nếu UI Compose được nhúng vào Fragment, không tạo hai luồng xin cùng permission từ Fragment và Composable chỉ vì muốn tái sử dụng màn hình. Chọn chủ sở hữu permission flow và test cả từ chối/quay lại Settings.

## 12. So sánh vòng đời, state và điểm đặt bridge

Hai framework UI cùng thuộc một ứng dụng không đồng nghĩa chúng có **cùng vòng đời state**. Một UIViewController còn sống không có nghĩa SwiftUI subtree nào cũng còn identity cũ; Fragment còn trong back stack không có nghĩa View của Fragment chưa bị hủy.

| Tình huống | UIKit ↔ SwiftUI | Android Views ↔ Compose |
|---|---|---|
| Tạo UI | UIViewController và UIHostingController/Representable | Fragment/Activity View tree và ComposeView/AndroidView |
| Chủ sở hữu view lifecycle | UIKit containment, scene/VC lifecycle và SwiftUI identity | Activity/Fragment **viewLifecycleOwner** và Composition |
| State tạm | SwiftUI @State, @StateObject hoặc model theo owner | remember, rememberSaveable, ViewModel |
| UI observation | ObservableObject/Observation/Binding hay adapter phù hợp | StateFlow/LiveData, collectAsStateWithLifecycle hoặc repeatOnLifecycle |
| Screen bị thay | SwiftUI view identity có thể đổi; VC bị pop/dismiss | Composition có thể dispose; Fragment view bị onDestroyView |
| Khôi phục sau process death | Dùng repository + state restoration phù hợp | Dùng repository + SavedStateHandle/saveable UI state |
| Dữ liệu bản nháp đã lưu | Không đặt cam kết ở @State hoặc VC property | Không đặt cam kết ở remember hoặc View field |

### 12.1. Hai lớp state cần sống khác nhau

**UI state nhỏ** như tab được chọn, dialog đang mở, vị trí cuộn hoặc nội dung chưa xác nhận có thể được quản lý ở view/model theo chính sách. **Dữ liệu nghiệp vụ** như biên bản đã báo lưu, ảnh đã ghi và trạng thái đồng bộ phải có nơi lưu bền vững.

Di trú giao diện là thời điểm tốt để kiểm tra sai lầm cũ: nếu form UIKit dùng một thuộc tính trong UIViewController làm “kho lưu” duy nhất, hoặc Android Fragment chỉ giữ ghi chú trong EditText, viết lại sang SwiftUI/Compose sẽ không tự giải quyết việc mất dữ liệu sau process death.

### 12.2. Identity và route arguments

Biên bản A phải có **ID nghiệp vụ ổn định**, không phụ thuộc row index, path vị trí hoặc tham chiếu đối tượng View. Khi một route mới được mở:

- Kiểm tra quyền với session hiện tại.
- Nạp model theo ID qua repository.
- Hoist state của editor nếu nó phải sống qua thay đổi cây UI.
- Nếu chuyển A → B, tránh response A đến muộn ghi vào state của B.
- Khi Back hoặc dismiss, thực hiện chính sách lưu/hủy rõ ràng.

Không dùng key ngẫu nhiên để “ép refresh” màn hình mới; nó có thể reset dữ liệu đang nhập và khởi động lại effect.

## 13. Giao thức trao đổi state và action giữa UI cũ/mới

Một hợp đồng component tốt **không mang chi tiết framework** lên tầng nghiệp vụ. Ví dụ một card hiển thị trạng thái:

~~~text
Input:
  reportID: định danh ổn định
  title: văn bản đã được bản địa hóa hoặc resource ID thích hợp
  syncStatus: SAVED_LOCAL | PENDING | SENDING | SYNCED | ERROR
  canRetry: quyền và điều kiện cho phép thử lại

Output:
  onOpen(reportID)
  onRetry(reportID)
  onShowDetails(reportID)

Không thực hiện:
  gửi request trong body/recomposition
  tự điều hướng nếu chưa có navigation owner
  tự kết luận đã đồng bộ từ một animation
~~~

### 13.1. State đơn hướng

~~~mermaid
flowchart LR
    REPO["Repository"] --> STATE["Presentation state"]
    STATE --> OLD["UIKit / Android View"]
    STATE --> NEW["SwiftUI / Compose"]
    OLD --> EVENT["User action"]
    NEW --> EVENT
    EVENT --> COMMAND["Command handler"]
    COMMAND --> REPO
~~~

Cả hai UI có thể **đọc cùng dữ liệu** khi đang thử nghiệm, nhưng **chỉ một command handler** thực hiện việc gửi/lưu. Với màn hình có cả vùng cũ và mới hiển thị, tránh cho mỗi vùng tự đăng ký network listener riêng gây fetch trùng. Nếu phải subscribe hai lần để render, nguồn chia sẻ nên có chính sách caching và lifecycle phù hợp.

### 13.2. Phân biệt one-shot event và trạng thái cần lưu

| Loại | Hướng quản lý | Cảnh báo khi bridge |
|---|---|---|
| Loading/danh sách/lỗi đọc dữ liệu | State có thể quan sát | Khi host bị tạo lại, nhận trạng thái hiện tại thay vì đợi event cũ. |
| Snackbar/toast trang trí | UI effect theo chính sách | Không nhất thiết phát lại sau khi quay màn hình. |
| Điều hướng đến B | Route command có ownership rõ | Không để SwiftUI closure và UIKit delegate cùng push B. |
| Lỗi lưu cần người dùng xử lý | State/cơ chế xác nhận bền vững | Không để event biến mất khi bridge bị dispose. |
| Kết quả đồng bộ | Nguồn dữ liệu nghiệp vụ tin cậy | Không suy ra từ việc một progress bar biến mất. |

## 14. Lifecycle, dọn dẹp tài nguyên và tránh memory leak

### 14.1. UIKit hosting và retain cycle

Một UIViewController giữ UIHostingController; SwiftUI rootView có closure giữ lại UIViewController. Nếu closure capture **self mạnh** trong vòng tham chiếu như vậy, UIViewController có thể không được giải phóng sau khi người dùng đóng màn hình.

**Mẫu thực hành:** dùng capture **[weak self]** khi closure được host giữ lại, hoặc một coordinator có ownership được kiểm soát. Khi gỡ child hosting, dùng đúng UIViewController containment. Khi sử dụng Representable, dọn observer/delegate/resource trong những callback lifetime phù hợp, không dựa vào deinit như cơ hội duy nhất.

### 14.2. Fragment View lifecycle và ComposeView

Fragment có thể tồn tại lâu hơn View của nó:

1. **onCreateView/onViewCreated:** tạo View và thiết lập ComposeView.
2. **onStart/onResume:** View có thể đang hiển thị/hoạt động.
3. **onStop/onDestroyView:** View bị ngắt khỏi cây và có thể bị hủy.
4. **Fragment vẫn còn trong back stack:** instance cũ có thể giữ ViewModel nhưng phải bỏ tham chiếu View/binding cũ.

Khi ComposeView dispose sai lifetime, collector hoặc effect có thể còn hoạt động trên màn hình không hợp lệ, hoặc state mất sớm vì detach window tạm. Dùng **ViewCompositionStrategy thích hợp cho Fragment** và thử chu kỳ vào/ra back stack, xoay màn hình, đổi tab.

### 14.3. Side effect không thuộc render

Tránh thực thi các hoạt động sau chỉ trong SwiftUI body/Compose function:

- Đăng ký callback vị trí/camera mà không có cleanup.
- Ghi biên bản xuống database mỗi lần giao diện được dựng lại.
- Gọi API upload mỗi khi Composable bắt đầu xuất hiện.
- Đẩy một route mới khi state UI có giá trị không null mà không chống xử lý trùng.

Nếu dùng **.task(id:)** của SwiftUI hoặc **LaunchedEffect(key)** của Compose, chúng có lifetime theo view/identity. Khi ID đổi, tác vụ có thể được cancel/restart. Chúng phù hợp cho việc tải dữ liệu UI có thể hủy/khởi động lại, **không phải hàng đợi nghiệp vụ bền vững**.

### 14.4. Tài nguyên có quyền riêng

Khi một UIViewController/Android View cũ quản lý camera preview, audio session hoặc sensor:

1. Chọn ai sở hữu session.
2. Chỉ bắt đầu khi quyền và vòng đời phù hợp.
3. Dừng và giải phóng khi không còn được hiển thị hoặc khi OS yêu cầu.
4. Không tạo session thứ hai chỉ vì cả UI mới và cũ cùng được giữ.
5. Thử chuyển app, cuộc gọi, khóa máy, màn hình bị thay thế và quyền bị thu hồi.

Việc mở/đóng session phải tuân theo tài liệu SDK thực tế; bridge đơn thuần không thay quản lý lifecycle của resource.

## 15. Điều hướng và Back: giữ đường đi của người dùng

### 15.1. iOS: UINavigationController vẫn quản lý Back

Khi một UIHostingController được **push** từ UINavigationController cũ:

- Người dùng cần nhận được nút/cử chỉ quay lại đúng quy ước của UIKit.
- SwiftUI view bên trong không cần một navigation stack toàn app thứ hai để xử lý Back.
- Một sheet hoặc full-screen cover do SwiftUI hiển thị có thể có hành vi dismiss riêng; không gọi pop UINavigationController cho cùng một thao tác đóng sheet.
- Nếu có thay đổi chưa lưu, bảo vệ dữ liệu trước khi pop/dismiss.
- Nếu thông báo hoặc deep link mở đúng bản ghi đã có, tránh push duplicate.

### 15.2. Android: NavController giữ route, Composable giữ phần tương tác nội bộ

Khi ComposeView nằm trong Fragment:

- Fragment/NavController vẫn quyết định route chính.
- Compose chỉ gọi callback **onOpenDetails(id)**, **onSave** hoặc **onCloseDialog**.
- Back từ Dialog/BottomSheet nên đóng modal trước; Back tiếp theo mới pop destination.
- Kiểm tra Android system Back và predictive back theo phiên bản OS/targetSdk.
- Giữ ViewModel theo đúng owner: Fragment, Activity hoặc navigation graph, không tạo ViewModel mới trong mỗi lần render.

### 15.3. Back, Close, Cancel và Save là bốn nghĩa khác nhau

| Điều khiển | Hành vi cần giữ |
|---|---|
| **Back** | Quay về cấp điều hướng trước, với ngữ cảnh hợp lệ. |
| **Close** | Đóng nội dung/modal tạm. |
| **Cancel** | Hủy tác vụ hoặc bỏ thay đổi theo chính sách và xác nhận khi cần. |
| **Save** | Thực hiện lưu, chỉ báo thành công sau khi repository ghi thành công. |

Không thay đổi nhãn **Lưu** thành **Xong** rồi đóng biểu mẫu trước khi ghi dữ liệu. Không dùng pop/dismiss như một lệnh upload hoặc ngược lại.

## 16. Giữ quyền truy cập và tích hợp API hệ thống

Di trú UI thường làm thay đổi **nơi gọi API**, nhưng không thay nghĩa quyền. Trên cả hai nền tảng, kiểm thử các trường hợp cấp quyền, từ chối và bị thu hồi khi app ở nền.

### 16.1. Android

Các nhóm tích hợp thường liên quan:

- **Activity Result API** cho xin quyền, chọn tệp/ảnh hoặc nhận kết quả từ một Activity khác.
- **CameraX** hoặc SDK camera riêng với lifecycle, permission và threading.
- **Photo Picker** khi chỉ cần chọn ảnh có sẵn, giúp giảm yêu cầu truy cập rộng không cần thiết.
- **Notification permission** ở phiên bản OS có yêu cầu, cùng quy tắc kênh thông báo.
- **Location/Bluetooth** với quyền và tính năng theo từng API level.

Nếu Fragment cũ đã sở hữu luồng xin quyền CAMERA, Composable mới không nên tự yêu cầu lần thứ hai rồi bỏ callback cũ. Thiết kế interface:

~~~text
Compose Button: "Chụp ảnh"
  → onCaptureRequested()
  → Fragment / ActivityResult owner kiểm tra và xin quyền khi cần
  → Camera workflow có lifecycle
  → Kết quả lưu vào repository
  → StateFlow cập nhật UI Compose và/hoặc View cũ
~~~

**Không mặc định mọi màn hình có ảnh đều phải xin CAMERA.** Chọn ảnh qua system picker có thể dùng cơ chế quyền khác, tùy cách tích hợp. Việc thay XML bằng Compose không tạo ngoại lệ cho chính sách Android.

### 16.2. iOS

Các ranh giới thường cần giữ:

- **Permission prompt** đúng thời điểm và giải thích phù hợp, không nhắc vô hạn khi từ chối.
- **PHPicker/PhotosPicker** hoặc cơ chế chọn ảnh hệ thống phù hợp với yêu cầu sản phẩm, thay vì mặc định xin truy cập toàn bộ thư viện.
- **AVFoundation/camera** với session, audio, quyền, foreground/background theo API thực tế.
- **UserNotifications** cho quyền và response, không nhân đôi delegate xử lý.
- **Scene lifecycle** và iPad nhiều cửa sổ: không dùng một navigation route toàn cục làm thay đổi cả hai scene không chủ đích.

Nếu màn hình SwiftUI mới gọi một UIKit scanner qua Representable, quyền vẫn cần được kiểm tra theo iOS SDK và workflow đã thống nhất. Việc bọc controller không tự cấp quyền hoặc giữ camera session khi iOS dừng app.

## 17. Ngoại tuyến và tác vụ nền không phải chức năng của UI framework

**SwiftUI, UIKit, Android Views và Compose đều chỉ là tầng trình bày**. Nếu bản nháp được lưu an toàn trong phiên bản cũ nhưng bị mất sau di trú, đó là lỗi phân chia trách nhiệm, không phải do framework mới không biết lưu database.

### 17.1. Kiến trúc lưu nháp

1. Người dùng nhập dữ liệu vào editor state.
2. Lệnh **Lưu** gọi một chức năng nghiệp vụ được quản lý đúng.
3. Repository ghi **bản ghi, ảnh/tham chiếu ảnh, revision và trạng thái sync** xuống nơi bền vững phù hợp.
4. Chỉ sau xác nhận ghi thành công, UI hiển thị **Đã lưu trên thiết bị**.
5. Bộ đồng bộ dùng hàng đợi và ID ổn định để gửi khi có điều kiện.
6. Chỉ sau xác nhận backend, state chuyển sang **Đã đồng bộ**.

### 17.2. Công việc nền theo hệ điều hành

| Android | iOS | Điều không được hứa |
|---|---|---|
| WorkManager hoặc cơ chế nền được OS hỗ trợ | BGTaskScheduler/background task hoặc cơ chế phù hợp loại công việc | Không bảo đảm mọi tác vụ chạy ngay/đúng giờ. |
| Runtime permissions và giới hạn foreground service tùy tác vụ | Background modes, quyền riêng và policy cho từng loại hoạt động | Không được “vượt qua” hạn chế OS nhờ UI framework. |
| Room/database/tệp để giữ công việc chờ | Core Data/SwiftData/tệp/database theo kiến trúc | Không lấy StateFlow/@State làm nguồn lưu duy nhất. |
| Coroutine/worker có retry và constraints | Async task/bộ điều phối có retry theo chính sách | Không coi UI active là tín hiệu backend đã nhận. |

**Tránh chạy lệnh đồng bộ trong init của SwiftUI View hoặc LaunchedEffect của Compose**. Việc identity thay đổi, màn hình quay lại hoặc lifecycle restart có thể kích hoạt nó nhiều lần. Lệnh quan trọng phải được sở hữu bởi tầng dữ liệu/worker và chống trùng theo hợp đồng với backend.

### 17.3. Offline-first phải được thử sau di trú

- Tắt mạng trước khi mở màn hình, xem dữ liệu cache/nháp có tải được không.
- Tạo/sửa nháp khi ngoại tuyến, lưu và mở lại.
- Chuyển app hoặc bị hệ điều hành kết thúc tiến trình rồi mở lại.
- Bật mạng, chờ đồng bộ theo OS policy.
- Xác nhận một biên bản không xuất hiện hai lần trên server sau retry.
- Tắt hoặc thay UI mới bằng UI cũ, kiểm tra **cùng database** và các bản nháp vẫn đọc được.

Đặc biệt, **rollback UI không phải rollback schema database tùy ý**. Nếu giao diện mới đã dùng một migration dữ liệu không tương thích với phiên bản cũ, cần kế hoạch tương thích/migration riêng trước khi cho phép chuyển lại UI cũ.

## 18. Quy tắc nhập liệu, bàn phím và focus không được mất

Các lỗi tương tác thường nằm ở vùng ghép hai framework:

| Hành vi | Điểm cần test |
|---|---|
| **Text input** | Nhập tiếng Việt có dấu/IME, con trỏ và selection không nhảy khi state đổi. |
| **Bàn phím** | Nút Lưu không bị che; có cách đóng keyboard và chuyển trường. |
| **Validation** | Lỗi gắn đúng trường; focus chuyển tới trường cần sửa và đọc được bằng công cụ hỗ trợ. |
| **Focus** | Khi đóng sheet hoặc trở lại từ view native, focus quay về phần tử hợp lý. |
| **Scroll** | Sau mở/đóng modal, vị trí cuộn không reset tùy tiện. |
| **Gesture** | Vuốt Back không tranh chấp với scroll/drag; touch target đủ rộng. |
| **Insets** | Safe area, status bar, navigation bar, keyboard insets và edge-to-edge đúng. |
| **Dynamic Type/font scale** | Nội dung không bị cắt, nút và form vẫn chạm được. |
| **Accessibility** | VoiceOver/TalkBack label, hint, focus order và thao tác tương đương. |

### 18.1. Tránh vòng cập nhật hai chiều

Với UITextView được bọc bằng UIViewRepresentable hoặc EditText trong AndroidView:

1. Parent đưa state mới xuống view.
2. View cập nhật text.
3. Delegate/TextWatcher báo text đổi.
4. State được phát lại và view tiếp tục bị cập nhật.

Nếu không so sánh giá trị và phân biệt **đổi từ người dùng** với **đổi từ model**, UI có thể bị lặp update, mất selection, keyboard focus hoặc giật màn hình. Khi binding state từ framework mới sang View cũ, kiểm tra value trước khi set, quản lý listener và cleanup; nếu cần, dùng một giao thức input/output có version.

### 18.2. Bản địa hóa

Không hardcode lại toàn bộ chuỗi chỉ vì UI được di trú. iOS nên dùng cơ chế localization/resource thích hợp của Apple; Android dùng resource/Compose stringResource theo cấu trúc dự án. Đặt test cho ngôn ngữ có chuỗi dài, định dạng ngày/giờ, số, plural, RTL và tên trạng thái ngoại tuyến.

## 19. Chi phí hiệu năng của cây UI hỗn hợp

Màn hình có nhiều bridge có thể phát sinh chi phí:

- Tạo/hủy View và controller nhiều hơn cần thiết.
- Đo layout nhiều tầng khi UIKit/SwiftUI hoặc View/Compose cùng tham gia.
- Listener/observer trùng làm tăng cập nhật state.
- Recomposition hoặc SwiftUI body update kích hoạt thao tác không cần.
- Danh sách cuộn với hàng được host riêng có chi phí bộ nhớ/CPU lớn.
- Ảnh lớn hoặc camera preview không được release khi view rời màn hình.

### 19.1. Các phép đo cần có

| Chỉ số | Đánh giá như thế nào? |
|---|---|
| **Thời gian mở màn hình** | So sánh cold/warm navigation trong cùng điều kiện máy và dữ liệu. |
| **Độ mượt cuộn** | Đo frame time/jank khi danh sách dài, thêm/xóa/reorder. |
| **Bộ nhớ** | Quan sát allocations, lifetime controller/view, leak khi vào/ra nhiều lần. |
| **CPU và pin** | Kiểm tra update/worker có còn hoạt động khi UI không hiển thị. |
| **Số lượt network** | Một màn hình cũ/mới có cùng state có tạo request trùng không? |
| **Tốc độ nhập** | Text field, IME, keyboard lag và validation. |
| **Trợ năng** | Focus/label/đường thao tác khi người dùng dùng VoiceOver/TalkBack. |

Sử dụng **Instruments** trên Xcode, công cụ profiling Android Studio/Perfetto hoặc những công cụ chính thức phù hợp với dự án. So sánh trên **cùng thiết bị, dataset và kịch bản**; không kết luận framework này “nhanh hơn” chỉ từ một ảnh hoặc một emulator.

### 19.2. Tối ưu theo số liệu

Nếu phần chậm nằm ở một danh sách 500 hàng, có thể chuyển **item renderer** sang thành phần thuần một framework thay vì thêm nhiều bridge; nếu chậm vì repository gọi mạng 3 lần, sửa **sharing/caching** trước khi tối ưu layout. Điều quan trọng là đo đúng nguyên nhân, giữ parity chức năng và không hy sinh khả năng tiếp cận chỉ để tăng điểm benchmark.

## 20. Kiểm thử hồi quy: một bộ ca dùng cho UI cũ và mới

Mỗi ca nên chạy **cả ở renderer cũ và renderer mới** với dữ liệu khởi đầu tương đương, rồi so sánh hành vi và trạng thái nghiệp vụ.

| Mã | Điều kiện và thao tác | Kết quả bắt buộc |
|---|---|---|
| **M01 — Danh sách** | Có A/B/C, mở chi tiết B rồi Back | Về đúng danh sách, filter/selection phù hợp. |
| **M02 — Nhập liệu** | Nhập ghi chú tiếng Việt dài, sửa giữa đoạn | Không mất cursor, không nhân đôi ký tự hoặc ghi nhầm bản ghi. |
| **M03 — Lưu nháp** | Offline, chỉnh A và chọn Lưu | Repository xác nhận lưu; UI ghi “Đã lưu trên thiết bị”. |
| **M04 — Process death** | Lưu A, đưa app nền, OS kết thúc tiến trình, mở lại | A còn dữ liệu đã xác nhận lưu. |
| **M05 — Hủy modal** | Nhập chưa lưu rồi đóng/hủy | Theo policy: hỏi xác nhận hoặc lưu nháp; không âm thầm làm mất. |
| **M06 — Xin quyền** | Từ chối camera, thử thêm ảnh | Có fallback; không crash, không xin quyền vô hạn. |
| **M07 — Chọn ảnh** | Chọn ảnh từ bộ chọn hệ thống | Đúng ảnh và quyền; không giữ đường dẫn tạm không hợp lệ. |
| **M08 — Sync** | Gửi A khi mạng yếu, timeout rồi retry | Không tạo bản A trùng, phản ánh trạng thái thực tế. |
| **M09 — Back** | Đóng modal, quay về chi tiết rồi về list | Một thao tác Back chỉ xử lý một cấp hợp lệ. |
| **M10 — Deep link** | App đang ở A, notification mở B | Bảo vệ A, kiểm tra quyền B, không push lặp. |
| **M11 — Tạo lại View** | Fragment onDestroyView hoặc UIKit view/controller recreate | Không cập nhật View cũ, observer được dọn. |
| **M12 — Chuyển theme** | Dark mode, font lớn, đổi ngôn ngữ | Nội dung không mất, layout và tương phản đúng. |
| **M13 — Tablet** | Xoay máy/đổi kích thước cửa sổ | Navigation và form giữ state theo policy. |
| **M14 — Accessibility** | VoiceOver/TalkBack duyệt nút, lỗi và trạng thái | Nhãn, thứ tự focus và hành động đúng. |
| **M15 — Dữ liệu động** | Chèn A mới, reorder list đang chọn B | State không bị chuyển sang item khác vì index. |
| **M16 — Callback trùng** | Nhấn Lưu một lần và quan sát event | Một command chính; không có hai analytics/upload call vô tình. |
| **M17 — Rollback** | Bật UI mới, lưu nháp, chuyển lại UI cũ | Cả hai đọc đúng schema/dữ liệu đã lưu. |
| **M18 — Hiệu năng** | Cuộn dữ liệu lớn và mở/đóng 30 lần | Không leak tích lũy; độ trễ trong ngưỡng sản phẩm chọn. |

### 20.1. Gherkin: parity theo hành vi

~~~gherkin
Feature: Di trú giao diện không thay đổi hành vi nghiệp vụ

  Scenario: Bản nháp vẫn còn khi ứng dụng bị kết thúc
    Given kỹ thuật viên đã lưu báo cáo A thành công trên thiết bị
    And màn hình chi tiết A đang sử dụng renderer mới
    When ứng dụng được đưa vào nền và tiến trình bị hệ điều hành kết thúc
    And kỹ thuật viên mở ứng dụng lại
    Then báo cáo A được đọc lại từ repository
    And nội dung đã lưu không phụ thuộc view trước đó

  Scenario: Không xử lý Back hai lần
    Given kỹ thuật viên đang ở chi tiết báo cáo A
    And giao diện mới đang được host trong navigation owner cũ
    When kỹ thuật viên thực hiện một lần Back
    Then chỉ một cấp navigation được quay lại
    And trạng thái danh sách trước đó vẫn hợp lệ

  Scenario: Di trú không tạo lệnh gửi trùng
    Given báo cáo A đang ở trạng thái chờ đồng bộ
    And cùng một action Save được hiển thị qua UI mới
    When kỹ thuật viên nhấn Save một lần
    Then ứng dụng gửi tối đa một command Save tương ứng
    And kết quả đồng bộ chỉ được xác nhận từ backend

  Scenario: Người dùng từ chối quyền camera
    Given kỹ thuật viên chưa cấp quyền camera
    When chọn thêm ảnh từ màn hình mới
    Then ứng dụng tuân thủ trạng thái quyền hệ thống
    And hiển thị cách tiếp tục hợp lệ theo yêu cầu nghiệp vụ

  Scenario: UI cũ và mới đọc được cùng dữ liệu sau rollback
    Given báo cáo A được lưu bằng renderer mới
    When nhóm bật lại renderer cũ theo cơ chế rollout
    Then renderer cũ hiển thị đúng dữ liệu A đã lưu
    And không tự tạo migration hoặc báo cáo trùng
~~~

### 20.2. Kiểm tra theo tầng

**Unit test:** route mapper, validation, state reducer, idempotency key, policy khi hủy. **Integration test:** repository/database, mapping model, lifecycle adapter, data migration. **UI test:** nhãn và navigation, focus/keyboard, permission và modal. **Thiết bị thật:** camera, đa nhiệm, notification, offline, process death, hiệu năng và accessibility. Snapshot test chỉ kiểm tra một phần hình ảnh, không thay test hành vi.

Trên Android, có thể dùng Espresso cho Views, Compose UI testing cho Compose và công cụ tích hợp trong màn hình hỗn hợp theo cấu hình dự án. Trên iOS, XCTest/XCUITest có thể thao tác qua giao diện dù bên trong dùng UIKit hay SwiftUI; accessibility identifier nhất quán giúp test không phụ thuộc cấu trúc view quá mức.

## 21. Phát hành từng phần: feature flag, đo lường và rollback

Di trú từng phần có giá trị vì nhóm có thể **bật từng màn hình mới mà không buộc người dùng chuyển toàn bộ ứng dụng**. Nhưng rollback chỉ an toàn khi cơ chế chuyển đổi và dữ liệu được thiết kế trước.

### 21.1. Các bước phát hành

1. **Chốt baseline:** ghi lại UX, test nghiệp vụ, crash/ANR, trạng thái mạng, hiệu năng, điều kiện quyền và thiết bị của màn hình cũ.

2. **Tạo adapter:** viết bridge với một source-of-truth; để UI cũ tiếp tục được phát hành.

3. **Chạy nội bộ:** bật UI mới qua cấu hình local/test build để tìm lỗi layout, lifecycle và quyền.

4. **Chạy thử giới hạn:** nếu có hạ tầng rollout/feature flag phù hợp, áp dụng cho nhóm người dùng được phép và có khả năng quan sát kết quả.

5. **Mở rộng có điều kiện:** tăng tỷ lệ khi các chỉ số rủi ro đạt mục tiêu đã định.

6. **Dọn nợ:** sau thời gian ổn định và khi không còn cần rollback, mới loại bỏ màn hình/bridge cũ có căn cứ, cập nhật tài liệu và test.

Không sử dụng số phần trăm rollout cố định như quy luật chung; lựa chọn dựa vào mức độ rủi ro, thị trường, số lượng người dùng và khả năng hỗ trợ khi có sự cố.

### 21.2. Chọn điểm kiểm soát

| Chỉ số theo dõi | Câu hỏi quyết định |
|---|---|
| **Crash/ANR** | Màn hình mới có tăng lỗi kỹ thuật trên thiết bị mục tiêu? |
| **Lưu dữ liệu thất bại** | Có bản nháp nào được báo lưu nhưng không còn trong repository? |
| **Gửi trùng** | Một lệnh lưu/gửi có tạo hai command hoặc hai bản ghi server? |
| **Tỷ lệ hoàn thành tác vụ** | Người dùng có hoàn thành nhập và gửi báo cáo như màn hình cũ? |
| **Lỗi Back/điều hướng** | Người dùng có lạc đường, bị đóng modal sai hay route trùng? |
| **Thời gian và jank** | Có hồi quy đo được khi vào màn hình hoặc cuộn? |
| **Accessibility** | Người dùng VoiceOver/TalkBack có tiếp tục hoàn thành tác vụ? |
| **Quyền và background** | Có thay đổi tần suất thất bại khi camera/ảnh, offline hoặc đổi app? |

Đặt **tiêu chí dừng rollout** trước khi phát hành, ví dụ “có bất cứ trường hợp xác nhận lưu thành công nhưng mất bản nháp được tái hiện” là lỗi nghiêm trọng cần ưu tiên. Không dùng chỉ số crash thấp để bỏ qua lỗi mất dữ liệu âm thầm.

### 21.3. Rollback không được làm mất nháp

Feature flag nên quyết định **renderer** hoặc tuyến UI, không quyết định bản ghi nằm ở cơ sở dữ liệu cũ hay mới. Nếu phải thay schema trong lúc di trú, cần quy trình migration tương thích và test cả hai đường đọc. Một cấu hình bật/tắt UI mới không được tự chuyển một tài khoản sang kho dữ liệu khác mà người dùng không biết.

Nếu rollback cần phát hành phiên bản ứng dụng cũ hơn, lưu ý **schema mới có thể không được binary cũ đọc được**. Vì vậy, lựa chọn an toàn thường là **giữ một renderer cũ có thể dùng chung tầng dữ liệu hiện hành**, thay vì hứa có thể hạ phiên bản app bất kỳ lúc nào.

## 22. Kế hoạch triển khai mẫu theo từng mốc

Một nhóm không nhất thiết phải dùng số sprint hoặc ngày tháng cố định. Có thể chia theo **điều kiện chấp nhận**:

| Mốc | Phạm vi | Cửa kiểm soát chất lượng |
|---|---|---|
| **A — Điều tra** | Kiểm kê màn hình, route, state, quyền, offline, SDK đặc thù | Behavior contract đã được đội sản phẩm và kỹ thuật đồng ý. |
| **B — Tạo ranh giới** | Tách repository, presenter/ViewModel, command handler | Unit/integration test có thể chạy không cần render UI. |
| **C — Bridge thử nghiệm** | Một SwiftUI card trong UIKit; một Compose card trong XML | Không leak, không callback trùng, parity cơ bản. |
| **D — Màn hình đơn** | Một chi tiết báo cáo mới, navigation cũ | Back, modal, focus và restoration đạt test. |
| **E — Màn hình có form** | Di trú nhập liệu/ảnh từng phần | Quyền, lưu nháp, process death, offline đạt test. |
| **F — Rollout** | Bật UI mới có theo dõi và rollback | Chỉ số rủi ro trong giới hạn sản phẩm chấp nhận. |
| **G — Tối giản** | Loại bỏ bridge/renderer cũ không cần thiết | Test hồi quy và tài liệu vẫn đầy đủ. |

### 22.1. Đừng chuyển navigation cùng lúc với form khó

Nếu form nhập báo cáo là nơi dễ mất dữ liệu, giữ navigation owner cũ trong lần di trú đầu sẽ giúp giới hạn thay đổi: chỉ phần nhập/render được thay, còn route không đổi. Khi form mới đã ổn định, nhóm mới nên xem xét chuyển navigation stack; như vậy mỗi sự cố có **bề mặt nguyên nhân nhỏ hơn**.

### 22.2. Phụ thuộc cũ không được bỏ quá sớm

Trong lúc có hai renderer, một số dependency là bắt buộc. Đừng xóa thư viện camera, module View Binding hoặc storyboard chỉ vì “đã có màn hình Compose/SwiftUI” nếu vẫn còn entrypoint chạy qua chúng. Ngược lại, mỗi dependency được giữ phải có **owner và kế hoạch loại bỏ** để tránh tích lũy công nghệ không còn dùng.

## 23. Bài thực hành: di trú màn hình FieldNotes nhưng giữ hành vi

### 23.1. Dữ kiện giả định

Ứng dụng FieldNotes đang được sử dụng bởi nhân viên hiện trường:

**iOS:** tab Công việc → UITableView danh sách → UIViewController chi tiết, bên trong có trình quét mã UIKit. Điều hướng do **UINavigationController** quản lý. Có chức năng mở chi tiết từ notification.

**Android:** Activity chứa **NavHostFragment**, các Fragment dùng XML/RecyclerView. Màn hình chi tiết lấy dữ liệu từ repository; chức năng chụp ảnh dùng một workflow xin quyền hiện có.

**Mục tiêu di trú:** triển khai một card trạng thái báo cáo bằng SwiftUI/Compose, sau đó thay một phần màn hình chi tiết. Trong giai đoạn đầu **giữ nguyên navigation owner, repository và cơ chế đồng bộ**.

**Dữ liệu thử:**

| Local ID | Trạng thái ban đầu | Thông tin liên quan |
|---|---|---|
| **draft-A** | Đã lưu trên thiết bị, chờ đồng bộ | Có ghi chú và một ảnh cục bộ. |
| **draft-B** | Đã đồng bộ | Có server ID được repository liên kết. |
| **draft-C** | Chưa lưu thay đổi mới nhất | Đang mở editor nhập ghi chú. |

Trong kịch bản, mạng bị tắt sau khi người dùng chỉnh draft-A; người dùng nhấn Lưu, chuyển app, quay lại, rồi bật mạng. Một notification về B có thể xuất hiện khi họ đang sửa C. Không được tự phát sinh hai bản A trên backend hay làm mất nội dung đã xác nhận lưu.

### 23.2. Nhiệm vụ thiết kế

1. Lập **hợp đồng hành vi** cho danh sách, chi tiết, lưu nháp, quyền ảnh, Back và mở từ notification.
2. Chỉ ra **owner** của navigation, editor state, repository, đồng bộ và permission flow trước/sau di trú.
3. Vẽ sơ đồ một màn hình hỗn hợp có **UIKit container + UIHostingController** và sơ đồ **Fragment XML + ComposeView**.
4. Viết code SwiftUI card có **onRetry** callback, đặt trong UIHostingController nhưng không push màn hình mỗi lần state đổi.
5. Viết một ComposeView trong Fragment, chọn **DisposeOnViewTreeLifecycleDestroyed**, đọc ViewModel state qua API lifecycle-aware và gửi action lên Fragment/ViewModel.
6. Bọc một thành phần cũ bằng **UIViewControllerRepresentable** hoặc **AndroidView**, giải thích chỗ tạo, cập nhật và dọn tài nguyên.
7. Mô tả xử lý **Back** khi một sheet đang mở và khi sheet đã đóng; không để hai navigation owner cùng pop.
8. Thiết kế kiểm thử khi **từ chối camera, mất mạng, process death, notification mở B và nhấn Lưu liên tiếp**.
9. Đề xuất **feature flag/rollback** không làm mất bản nháp đã tạo từ UI mới.
10. Đặt tiêu chí quan sát trong rollout: crash, mất dữ liệu, command trùng, UX, accessibility và hiệu năng.

### 23.3. Phần thực thi gợi ý

Đầu tiên triển khai card trạng thái trong màn hình cũ, chạy test. Sau đó chuyển một trường ghi chú sang UI mới; kiểm tra **IME/bàn phím và cursor** trước khi chuyển thêm ảnh, camera hoặc navigation. Khi sửa được lỗi ghép View, tiếp tục mở form mới theo route cũ. Cuối cùng thử rollback và đối chiếu dữ liệu từ database/backend.

### 23.4. Tự đối chiếu

Bài làm đạt yêu cầu khi:

- UI cũ và mới nhận **cùng nguồn dữ liệu**, không tự duy trì hai bản ghi nháp.
- Một lần nhấn Lưu sinh **một command nghiệp vụ chính**; retry có quy tắc chống trùng.
- UI chỉ nói “Đã lưu” sau ghi bền vững và chỉ nói “Đã đồng bộ” sau xác nhận backend.
- Back, Cancel, Close và Save có semantics không đổi.
- Lifecycle của UIViewController/Fragment View/ComposeView được quản lý đúng; không giữ callback sau khi view đã hết hiệu lực.
- Từ chối quyền camera vẫn có đường tiếp tục hoặc thông điệp phù hợp.
- Notification đến giữa lúc sửa C không làm mất dữ liệu C và không bỏ kiểm tra quyền B.
- Test thiết bị thật bao gồm offline, process death, focus và trợ năng.
- Renderer cũ có thể đọc bản nháp được tạo từ renderer mới theo thiết kế dữ liệu đã thống nhất.

## 24. Những sai lầm thường gặp trong di trú

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Viết lại cả UI, navigation và database cùng lúc | Khó khoanh vùng lỗi và rollback | Chia điểm cắt nhỏ, kiểm thử và rollout theo giai đoạn. |
| Dùng UI mới nhưng tự tạo repository riêng | Hai nguồn sự thật xung đột | Tách dữ liệu và command handler dùng chung. |
| UIKit và SwiftUI cùng tự push Back stack | Quay lại hai cấp, lạc ngữ cảnh | Chỉ một navigation owner cho luồng. |
| Gắn hosting.view mà bỏ qua containment | Callback appearance/lifecycle sai | addChild/didMove và cleanup đúng. |
| Representable chỉ làm make, quên update | Model đổi nhưng UIKit control vẫn hiện dữ liệu cũ | Xử lý input mới và lifecycle update. |
| UITextView/Android EditText bị set text liên tục | Nhảy cursor, mất IME/focus | So sánh giá trị và đồng bộ delegate/Binding đúng. |
| Closure hosting capture controller mạnh | UIViewController không được release | Weak capture/coordinator ownership có kiểm soát. |
| Fragment giữ ComposeView sau onDestroyView | Leak và cập nhật UI đã hủy | Dùng viewLifecycleOwner/strategy thích hợp. |
| Mỗi recomposition tạo Android View mới | Giật UI và dư listener | Factory/update/release theo contract AndroidView. |
| Hai lớp cùng xử lý permission result | Luồng xin quyền lặp hoặc mất callback | Một permission owner và action rõ. |
| Lệnh upload trong body/LaunchedEffect/task | Thực hiện lặp khi UI xuất hiện lại | Tầng nghiệp vụ/worker quản lý command và idempotency. |
| @State/remember được coi là storage | Mất bản nháp khi process death | Ghi repository/database và đối chiếu kết quả. |
| Dùng index làm ID của item khi reorder | State/focus gắn vào hàng sai | Dùng định danh bản ghi ổn định. |
| Chỉ kiểm thử screenshot | Bỏ qua Back, quyền, offline, callback trùng | Behavior contract và ma trận parity theo thao tác. |
| Bỏ qua dark mode, font lớn và TalkBack/VoiceOver | UI mới không truy cập được | Accessibility + localization trong tiêu chí nghiệm thu. |
| Có flag rollback UI nhưng schema không tương thích | Renderer cũ không đọc được dữ liệu mới | Kế hoạch version/schema và test rollback dữ liệu. |
| Đo hiệu năng giữa hai bản build khác dataset | Kết luận sai nguyên nhân | So sánh cùng thiết bị, dữ liệu và kịch bản. |

## 25. Câu hỏi tự kiểm tra

1. **Di trú từng phần khác viết lại toàn bộ ở đâu?** Chuyển từng ranh giới có thể kiểm thử/rollback, giữ phần đang ổn định.
2. **UIHostingController dùng để làm gì?** Chứa SwiftUI trong UIKit; UINavigationController cũ có thể tiếp tục quản lý route.
3. **Khi nào dùng UIViewControllerRepresentable?** Khi SwiftUI cần trình bày một UIViewController UIKit chưa được di trú.
4. **Vì sao Representable cần update, không chỉ make?** Dữ liệu đầu vào có thể đổi mà UI node/controller vẫn giữ identity.
5. **UIHostingConfiguration có giới hạn gì?** Dùng cho nội dung cell UIKit trên phiên bản OS hỗ trợ, cần fallback cho deployment target cũ.
6. **ComposeView nên dùng strategy nào trong Fragment?** Thường là DisposeOnViewTreeLifecycleDestroyed trong context Fragment View tree phù hợp.
7. **AndroidView khác ComposeView thế nào?** AndroidView dùng Views trong composition; ComposeView dùng Compose trong cây Views.
8. **Vì sao không để cả Composable và Fragment cùng xử lý Back?** Dễ pop hai cấp hoặc dismiss sai modal.
9. **Có được dùng @State/remember để lưu nháp đã cam kết không?** Không; phải có repository/bộ lưu bền vững.
10. **Rollback UI có an toàn nếu schema database đã đổi?** Chỉ khi đã thiết kế tương thích/migration và thử đường đọc của renderer cũ.
11. **Tại sao phải thử quyền trên thiết bị thật?** Tương tác SDK, permission, camera/picker và vòng đời có khác biệt môi trường.
12. **Khi nào loại bỏ bridge cũ?** Sau khi renderer mới đạt parity, ổn định trong rollout, có kế hoạch dependency và test hồi quy.

## 26. Tài liệu chính thức và kết luận

Nên đối chiếu API và phiên bản SDK hiện tại với tài liệu chính thức:

- [Apple — UIHostingController](https://developer.apple.com/documentation/swiftui/uihostingcontroller): chứa SwiftUI trong hệ UIViewController.
- [Apple — UIViewRepresentable](https://developer.apple.com/documentation/swiftui/uiviewrepresentable): bọc UIView cho SwiftUI.
- [Apple — UIViewControllerRepresentable](https://developer.apple.com/documentation/swiftui/uiviewcontrollerrepresentable): bọc UIViewController.
- [Apple — UIHostingConfiguration](https://developer.apple.com/documentation/swiftui/uihostingconfiguration): SwiftUI content trong cấu hình cell UIKit.
- [Apple — UIViewController](https://developer.apple.com/documentation/uikit/uiviewcontroller): containment, appearance và navigation controller.
- [Apple — SwiftUI State](https://developer.apple.com/documentation/swiftui/state): vòng đời state của View.
- [Android Developers — Using Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views): ComposeView và composition lifecycle.
- [Android Developers — Using Views in Compose](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose): AndroidView và AndroidViewBinding.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): state hoisting và saved state.
- [Android Developers — Navigation and Compose](https://developer.android.com/develop/ui/compose/navigation): điều hướng khi thiết kế chuyển tiếp.
- [Android Developers — Coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines): thu thập dữ liệu theo vòng đời Android.

**Kết luận:** Di trú từ UIKit sang SwiftUI hoặc Android Views sang Compose không đơn giản là thay loại View. Đó là quá trình chuyển **renderer và cơ chế cập nhật UI** mà phải bảo vệ những cam kết đã có với người dùng: điều hướng đúng, form không mất dữ liệu, permission có fallback, tài nguyên được giải phóng, accessibility hoạt động và trạng thái đồng bộ đáng tin cậy. Hãy bắt đầu bằng **hợp đồng hành vi**, giữ **một owner cho navigation và một nguồn sự thật cho dữ liệu**, dùng bridge hai chiều có lifecycle rõ, kiểm thử parity trên thiết bị thật và rollout kèm rollback khả thi. Khi các ranh giới được xác định đúng, ứng dụng có thể hiện đại hóa giao diện từng bước mà không đánh đổi sự ổn định của những nghiệp vụ đang vận hành.
