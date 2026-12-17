# Kiểm thử layout, điều hướng và trạng thái trong ứng dụng hỗn hợp

## 1. Vì sao ứng dụng dùng nhiều hệ UI khó kiểm thử hơn?

Trong quá trình phát triển sản phẩm di động, hiếm khi một nhóm có thể viết lại toàn bộ giao diện cùng lúc. Một ứng dụng iOS có thể vẫn dùng **UIKit** cho form nhập liệu, bảng danh sách và `UINavigationController`, nhưng đã chuyển một số màn hình mới sang **SwiftUI**. Trên Android, ứng dụng có thể còn **XML layouts, Activity, Fragment, RecyclerView**, đồng thời sử dụng **Jetpack Compose** cho badge, màn hình chi tiết hoặc một luồng mới.

Đây là **ứng dụng hỗn hợp về công nghệ giao diện** (*mixed UI* hoặc UI interoperability). Bài học tập trung vào hai kiểu kết hợp:

- **iOS:** đặt SwiftUI bên trong UIKit bằng `UIHostingController`; đặt UIKit bên trong SwiftUI bằng `UIViewRepresentable` hoặc `UIViewControllerRepresentable`.
- **Android:** đặt Compose bên trong View/Fragment bằng `ComposeView`; đặt Android View bên trong Compose bằng `AndroidView`, hoặc `AndroidViewBinding` trong trường hợp phù hợp.

Nếu sản phẩm còn có WebView hoặc một thành phần đa nền tảng, nó tạo thêm ranh giới vòng đời, quyền, điều hướng và kiểm thử; không được đánh đồng WebView với Compose/SwiftUI.

**Vấn đề chính không phải chỉ là view có hiện lên hay không.** Hai hệ UI có thể khác nhau về đo kích thước, safe area/window insets, bàn phím, focus, quản lý state, tạo-hủy view và navigation. Màn hình trông đúng ở lần mở đầu vẫn có thể sai khi xoay thiết bị, tăng cỡ chữ, quay Back, đổi tài khoản hoặc quay lại sau khi hệ điều hành kết thúc process.

Bài **“Kiểm thử layout, điều hướng và trạng thái trong ứng dụng hỗn hợp”** thuộc chương **UIKit và Android Views**, module **MOBILE_APPLICATION_DEVELOPMENT**. Bài liên kết việc thiết kế và kiểm thử ứng dụng Android/iOS với SDK gốc, vòng đời, quyền thiết bị, lưu trữ offline, tác vụ nền và đánh giá giải pháp đa nền tảng.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Nhận diện **ranh giới host–embedded UI**, nơi state và navigation phải có chủ sở hữu.
2. Kiểm tra layout giữa Auto Layout/SwiftUI và View measurement/Compose, kể cả safe area, keyboard, RTL, Dynamic Type, font scaling.
3. Kiểm thử Back/Up, navigation stack, deep link, modal và thao tác khi chuyển giữa hệ UI.
4. Phân biệt **view state, screen state, domain state và one-shot effect**, bảo đảm khôi phục dữ liệu sau lifecycle.
5. Kết hợp **XCTest/XCUITest** trên iOS và **Espresso/Compose UI Test** trên Android, với fake repository và kiểm thử thiết bị.
6. Xây ma trận test cho giao diện hỗn hợp có mạng, quyền truy cập, background và khả năng tiếp cận.

## 2. Phân loại các ranh giới trong một màn hình hỗn hợp

Ví dụ app **Delivery**: phần form nhập ghi chú vẫn là UIKit/Android Views; thẻ trạng thái “Chờ đồng bộ” được viết mới bằng SwiftUI/Compose. Khi người dùng bấm “Gửi”, toàn bộ màn hình phải hiển thị cùng **một trạng thái nghiệp vụ**, không để hai hệ UI tự suy đoán kết quả riêng.

~~~mermaid
flowchart TD
    E["Event: nhấn Gửi / Retry / mở chi tiết"] --> VM["Screen ViewModel / State owner"]
    VM --> US["Screen UI state"]
    US --> LEGACY["Legacy UI: UIKit / Android Views"]
    US --> MODERN["Modern UI: SwiftUI / Jetpack Compose"]
    VM --> REPO["Repository: local DB + file + outbox"]
    REPO --> VM
    REPO --> WORK["Background sync"]
    WORK --> API["Backend"]
    API --> REPO
    LEGACY --> NAV["Navigation owner của luồng"]
    MODERN --> NAV
~~~

| Ranh giới | Câu hỏi kiểm thử | Lỗi thường gặp |
| --- | --- | --- |
| **Host ↔ embedded view** | Ai tạo, cập nhật và hủy view nhúng? | View bị giữ lại sau khi Fragment/ViewController mất |
| **Layout ↔ layout engine** | Ai quyết định kích thước, inset, intrinsic size? | ComposeView cao bằng 0; SwiftUI bị cắt cạnh |
| **Legacy ↔ modern state** | Có cùng một nguồn sự thật không? | UIKit hiện Pending, SwiftUI hiện Confirmed |
| **Gesture ↔ navigation** | Back/swipe/Up thuộc stack nào? | Pop hai lần hoặc không thể thoát |
| **UI ↔ repository** | Lúc màn hình dựng lại có đọc trạng thái thật không? | Gửi trùng, mất bản nháp, sai tài khoản |
| **Test ↔ runtime** | Tool test có nhìn thấy cả hai hệ UI? | Chỉ assert XML button, bỏ sót Compose badge |
| **Permission ↔ user action** | Ai yêu cầu camera/ảnh và xử lý thu hồi quyền? | Prompt lặp hoặc callback vào view đã bị hủy |

**Quy tắc xuyên suốt:** chia sẻ **hợp đồng state, event, ID và authorization**, không chia sẻ tùy tiện đối tượng view hoặc callback có vòng đời ngắn.

## 3. Chiến lược kiểm thử theo tầng

Không nên bắt đầu bằng một bài UI end-to-end dài chứa mọi kịch bản. Test hỗn hợp nên có những tầng với nhiệm vụ rõ:

| Tầng | Mục tiêu | Ví dụ công cụ |
| --- | --- | --- |
| **Logic thuần** | State reducer, validation, điều kiện điều hướng, xử lý kết quả đến muộn | XCTest, JUnit |
| **View/component** | Kích thước, trạng thái, semantics, event của view nhúng | Compose UI Test; XCTest unit/snapshot phù hợp |
| **Interop integration** | UIKit ↔ SwiftUI, View ↔ Compose, lifecycle và bridge state | Android instrumentation, iOS host/integration |
| **Navigation integration** | Route, argument, back stack, modal, deep link | Navigation test, Android UI test, XCUITest |
| **End-to-end trên thiết bị** | Quyền, keyboard, accessibility, orientation, process restart, mạng | Espresso/UIAutomator, XCUITest, thiết bị thật |
| **Hiệu năng/độ ổn định** | Frame, memory, tái sử dụng view, crash/leak | Android Profiler/Macrobenchmark, Instruments |

Một unit test cho `ProofState.PendingSync` chứng minh logic hiển thị nhãn; nó **không** chứng minh nhãn đó được hiển thị đúng vị trí bên cạnh form UIKit/Android Views. Ngược lại, ảnh chụp màn hình đẹp chưa chứng minh dữ liệu đã được lưu khi process bị kết thúc.

### 3.1. Hợp đồng nghiệm thu chung

Với mỗi kịch bản, phải biết:

- **Nguồn sự thật:** repository, trạng thái UI hay chỉ animation tạm.
- **User action:** ai phát event và có thể phát nhiều lần không.
- **Màn hình đích:** ID đối tượng và quyền truy cập.
- **Trạng thái hiển thị:** label, accessibility, enabled/disabled, loading/error.
- **Điểm cắt vòng đời:** rotate, pop, background, process death hoặc scene restore.
- **Tiêu chí đạt:** assert state cuối, navigation và dữ liệu, không chỉ assert callback đã gọi.

## 4. Kiểm thử layout ở ranh giới hai layout engine

### 4.1. iOS: Auto Layout và SwiftUI layout

UIKit dùng **Auto Layout constraints**, frame/intrinsic content size và safe area. SwiftUI chủ yếu dựa trên đề xuất kích thước của parent và phép đo layout theo view hierarchy. Khi nhúng:

- `UIHostingController.view` cần được gắn vào hierarchy và có **constraints phù hợp** hoặc nằm trong container quản lý kích thước đúng.
- View SwiftUI có nội dung biến thiên như text nhiều dòng, Dynamic Type hoặc banner lỗi. Host phải cho phép chiều cao thay đổi khi content đổi.
- Safe area có thể được xử lý ở **host** và/hoặc view SwiftUI; áp dụng inset hai lần dễ tạo khoảng trống lớn, bỏ qua cả hai có thể che bởi status bar/home indicator.
- Keyboard làm thay đổi vùng hiển thị và focus. Cần thử text field trong UIKit, button/label SwiftUI, scroll và thao tác Done/Back.
- Ở iPad/multitasking, chiều rộng có thể thay đổi mà không quay thiết bị; layout cần chịu được kích thước compact và regular trong cùng một app.

### 4.2. Android: XML measure/layout và Compose constraints

View truyền `MeasureSpec` từ parent xuống child; Compose làm việc với constraints từ host qua `ComposeView`. Những lỗi hay gặp:

- `ComposeView` nằm trong `ConstraintLayout` nhưng không có đủ constraint để xác định kích thước.
- Nhúng một danh sách Compose cuộn dọc bên trong `ScrollView` cũ làm phát sinh scroll lồng nhau, chiều cao khó đo hoặc gesture bị giành.
- Dùng `match_parent` cho ComposeView trong một vùng đáng ra chỉ `wrap_content`, che nút của XML.
- App edge-to-edge xử lý `WindowInsets` ở cả Activity và Compose tạo padding kép, hoặc không xử lý nên nội dung nằm dưới navigation bar.
- Bàn phím IME che button khi host và embedded view xử lý insets không thống nhất.

**Đừng chọn chiều cao cố định để che lỗi đo layout.** Khi bản địa hóa, tăng cỡ chữ hoặc bật display scaling, một height vừa khít trên máy phát triển có thể cắt nội dung.

### 4.3. Ma trận layout tối thiểu

| Biến cần thử | Android | iOS | Điều cần assert |
| --- | --- | --- | --- |
| Chiều rộng hẹp | Máy nhỏ, split screen | iPhone nhỏ, iPad Split View | Không cắt CTA, không chồng trường |
| Chiều cao thấp / bàn phím | IME, gesture navigation | Software keyboard, safe area | Form cuộn được và nút chính còn dùng được |
| Font lớn | Font scale, display size | Dynamic Type, Bold Text | Text wrap và chiều cao thay đổi đúng |
| RTL | Locale RTL, `layoutDirection` | Right-to-left locale | Thứ tự/định hướng phù hợp; không mirror ảnh sai |
| Dark mode | Night mode/dynamic colors | Dark appearance | Tương phản, stroke, placeholder |
| Accessibility | TalkBack, Switch Access | VoiceOver, Switch Control | Focus có thứ tự, label và hint có nghĩa |
| Device rotation | Activity recreate/window changes | Size class/rotation | State không mất, view không nhân đôi |
| Trạng thái dài | Error message nhiều dòng | Localization dài | Không chèn ra ngoài màn hình |

Kiểm thử bằng **dữ liệu thật về độ dài và ngôn ngữ**, không chỉ bằng “OK” hoặc “Done”.

## 5. UIKit host một màn hình SwiftUI

### 5.1. UIHostingController và vòng đời ViewController

Ví dụ dưới là một UIKit ViewController đặt thẻ trạng thái SwiftUI vào vùng riêng. SwiftUI nhận model quan sát được, không tự khởi tạo một repository thứ hai.

~~~swift
import UIKit
import SwiftUI

@MainActor
final class ProofScreenModel: ObservableObject {
    @Published private(set) var statusText = "Chờ đồng bộ"

    func showConfirmed() {
        statusText = "Đã gửi"
    }
}

struct ProofStatusView: View {
    @ObservedObject var model: ProofScreenModel

    var body: some View {
        Text(model.statusText)
            .accessibilityIdentifier("proof.sync.status")
            .padding(12)
    }
}

@MainActor
final class ProofHostController: UIViewController {
    private let model: ProofScreenModel
    private var hosting: UIHostingController<ProofStatusView>?

    init(model: ProofScreenModel) {
        self.model = model
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) {
        fatalError("Khởi tạo bằng init(model:) trong ví dụ")
    }

    override func viewDidLoad() {
        super.viewDidLoad()

        let child = UIHostingController(
            rootView: ProofStatusView(model: model)
        )
        addChild(child)
        view.addSubview(child.view)
        child.view.translatesAutoresizingMaskIntoConstraints = false

        NSLayoutConstraint.activate([
            child.view.leadingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.leadingAnchor
            ),
            child.view.trailingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.trailingAnchor
            ),
            child.view.topAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.topAnchor
            ),
            child.view.bottomAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.bottomAnchor
            )
        ])

        child.didMove(toParent: self)
        hosting = child
    }
}
~~~

**Giới hạn ví dụ:** đoạn code cố ý gắn SwiftUI vào **toàn bộ safe area** để constraints đủ bốn cạnh, phù hợp cho một màn host SwiftUI đơn giản. Khi trộn form UIKit và một badge SwiftUI **trong cùng màn hình**, phải đặt badge vào vùng chứa riêng (ví dụ một container/stack có constraints hoặc intrinsic sizing được cấu hình đúng), thay vì phủ một hosting view toàn màn hình lên form. Với nội dung nhiều dòng, kích thước vùng chứa phải thay đổi được; trong `UIStackView`, sizing và cập nhật chiều cao cần được kiểm thử riêng. Ứng dụng cần truyền một `ProofScreenModel` thuộc scope màn hình, không tạo model mới mỗi khi badge render.

**Vòng đời đúng:** khi tự remove child, gọi chuỗi quản lý containment theo UIKit (ví dụ `willMove(toParent: nil)`, remove view, `removeFromParent()`). Không chỉ xóa view mà giữ reference tới controller/model/callback mãi trong một coordinator toàn cục.

### 5.2. Trường hợp nên kiểm thử

- View hiển thị sau `viewDidLoad` và thay label khi `statusText` đổi.
- Label nhiều dòng do bản địa hóa không bị cắt hoặc đè lên nút UIKit.
- Push/pop controller nhiều lần không tạo duplicate observer hoặc giữ view cũ.
- VoiceOver đọc được nội dung SwiftUI theo thứ tự hợp lý trong cây UIKit.
- iPad thay đổi kích thước cửa sổ làm child relayout đúng.
- Một kết quả upload đến sau khi controller đã pop không tự thực hiện navigation trên controller đã bị hủy.

**Không dùng `showConfirmed()` như bằng chứng server đã ACK chỉ vì animation chạy xong.** Ví dụ minh họa cơ chế state; ứng dụng thật phải gọi cập nhật từ repository/ACK.

## 6. Nhúng UIKit vào SwiftUI bằng UIViewRepresentable

Trong quá trình chuyển dần UI, một form cũ có thể chứa `UITextField` dùng formatter hoặc input behavior đặc thù. Thay vì viết lại ngay, có thể bọc UIKit view thành SwiftUI `UIViewRepresentable`.

~~~swift
import SwiftUI
import UIKit

struct LegacyNoteField: UIViewRepresentable {
    @Binding var text: String

    func makeUIView(context: Context) -> UITextField {
        let field = UITextField(frame: .zero)
        field.borderStyle = .roundedRect
        field.placeholder = "Ghi chú giao hàng"
        field.accessibilityIdentifier = "proof.note"
        field.delegate = context.coordinator
        return field
    }

    func updateUIView(_ uiView: UITextField, context: Context) {
        // Tránh ghi đè văn bản IME đang được người dùng ghép ký tự.
        if uiView.markedTextRange == nil && uiView.text != text {
            uiView.text = text
        }
    }

    func makeCoordinator() -> Coordinator {
        Coordinator(text: $text)
    }

    final class Coordinator: NSObject, UITextFieldDelegate {
        @Binding var text: String

        init(text: Binding<String>) {
            _text = text
        }

        func textFieldDidChangeSelection(_ textField: UITextField) {
            if let value = textField.text, value != text {
                text = value
            }
        }
    }
}
~~~

**Ranh giới quan trọng:**

- `makeUIView` tạo view theo vòng đời SwiftUI wrapper; `updateUIView` **có thể được gọi nhiều lần** để đồng bộ state, không phải nơi gửi network request.
- `Coordinator` nối event delegate tới `@Binding`. Đừng tạo hai nguồn sửa dữ liệu độc lập giữa UIKit delegate và SwiftUI state.
- Cần kiểm tra gõ tiếng Việt với **marked text**, bàn phím phần mềm, paste, cắt/dán, accessibility focus và form validation.
- Ví dụ giữ nguyên nội dung của `text` khi ghép ký tự; sản phẩm phải bổ sung xử lý sự kiện theo yêu cầu nhập liệu và đảm bảo giá trị đã commit được lưu đúng.
- Nếu wrapper chứa `UIViewController`, dùng `UIViewControllerRepresentable` và quản lý delegate/teardown tương ứng.

Một lỗi tinh vi: `updateUIView` mỗi lần render lại set `uiView.text`, làm con trỏ nhảy về cuối hoặc phá quá trình nhập tiếng Việt. **Kiểm thử nhập liệu thực, không chỉ set giá trị bằng test code.**

## 7. Android: đặt Jetpack Compose vào Fragment/XML bằng ComposeView

### 7.1. Bố cục XML làm host

Đây là bố cục minh họa có nút legacy và một vùng Compose. Trong dự án thật, nội dung/ID cần khớp Activity hoặc Fragment tương ứng.

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical">

    <Button
        android:id="@+id/legacy_save"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Lưu biên bản" />

    <androidx.compose.ui.platform.ComposeView
        android:id="@+id/compose_status"
        android:layout_width="match_parent"
        android:layout_height="wrap_content" />
</LinearLayout>
~~~

Khi dùng ConstraintLayout hoặc một layout phức tạp, không thể copy nguyên cách sizing này mà không thiết kế constraints. `ComposeView` có **ID riêng** giúp state restoration và thao tác test, đặc biệt nếu có nhiều ComposeView trong hierarchy.

### 7.2. Thiết lập composition theo vòng đời View của Fragment

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.compose.runtime.getValue
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.compose.collectAsStateWithLifecycle

class ProofFragment : Fragment(R.layout.fragment_proof) {
    private val model: ProofViewModel by viewModels()

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        val compose = view.findViewById<ComposeView>(
            R.id.compose_status
        )
        compose.setViewCompositionStrategy(
            ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
        )

        compose.setContent {
            val screen by model.uiState.collectAsStateWithLifecycle()
            ProofStatus(
                status = screen.status,
                onRetry = model::retrySync
            )
        }
    }
}
~~~

`ProofViewModel`, `ProofStatus` và `R.layout.fragment_proof` là các thành phần dự án cần tự định nghĩa. Ví dụ giả định Fragment được thêm vào hierarchy có các ViewTree lifecycle owners phù hợp, và dự án có thư viện Lifecycle Compose để dùng `collectAsStateWithLifecycle`.

**Vì sao `DisposeOnViewTreeLifecycleDestroyed` quan trọng?** Fragment có thể giữ instance Fragment nhưng **hủy rồi tạo lại View**. Composition gắn với View cũ phải được dispose khi view tree lifecycle kết thúc; không giữ observer/coroutine của màn hình cũ lâu hơn mức cần thiết.

Cần test: push Fragment, pop, quay lại, rotate, tắt/mở app và xem có nhiều composition/collector hoạt động đồng thời hay không. Không khởi tạo repository mới trong `setContent` để chạy mỗi lần recomposition.

### 7.3. Truyền event từ Compose về ViewModel

`ProofStatus` nên nhận một `status` bất biến và callback `onRetry` thay vì tự tìm Activity rồi gọi API upload. Nút legacy XML cũng nên gọi **cùng** ViewModel/use case. Như vậy hai UI không tự quyết định kết quả độc lập.

Trạng thái một chiều:

~~~mermaid
flowchart LR
    VIEW["Button XML"] --> EVENT["ProofViewModel"]
    COMPOSE["Compose Retry"] --> EVENT
    EVENT --> REPO["Repository / outbox"]
    REPO --> STATE["StateFlow ProofUiState"]
    STATE --> VIEW
    STATE --> COMPOSE
~~~

Nếu XML button và Compose button cùng phát `Submit` thật nhanh, **disable UI không đủ** ngăn race. Dùng state machine/operation ID/transaction guard ở use case hoặc repository.

## 8. AndroidView: đặt View truyền thống bên trong Compose

Đôi khi một SDK chỉ cung cấp `View`, ví dụ màn hình mã vạch, biểu đồ cũ hoặc một widget kế thừa. Compose có `AndroidView` cho phép dùng view đó.

~~~kotlin
import android.widget.TextView
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView

@Composable
fun LegacyStatusLabel(text: String) {
    AndroidView(
        modifier = Modifier.fillMaxWidth(),
        factory = { context ->
            TextView(context)
        },
        update = { legacy ->
            if (legacy.text.toString() != text) {
                legacy.text = text
            }
            legacy.contentDescription = "Trạng thái đồng bộ: " + text
        }
    )
}
~~~

**Vai trò:**

- `factory` tạo Android View; không giả định được gọi đúng một lần trong vòng đời toàn ứng dụng.
- `update` đồng bộ thuộc tính theo state Compose và có thể được gọi lại nhiều lần; không ghi DB trong `update`.
- Nếu View đăng ký listener, camera session hoặc callback SDK, cần thiết kế **cleanup** theo lifecycle của view/composition; API callback tái sử dụng/`onRelease` nếu thư viện Compose hỗ trợ có thể cần được dùng và kiểm chứng theo phiên bản.
- Với View chứa state nội bộ, quyết định state nào do SDK sở hữu và state nào phải được đưa ra ngoài để khôi phục; tránh vòng phản hồi `View change → Compose state → update → View change` gây loop.
- Nếu component cần giao tiếp với Fragment/Activity lifecycle, quản lý chủ sở hữu rõ; đừng truyền một Activity context vào singleton dài hạn.

**Không nhúng cả RecyclerView trong LazyColumn một cách tùy tiện.** Có thể gây scroll lồng nhau, state restoration và chi phí đo layout phức tạp. Đặt ranh giới một cách có chủ ý và kiểm thử gesture + hiệu năng trên thiết bị thật.

## 9. Thiết kế một nguồn sự thật cho hai hệ UI

### 9.1. Screen state và domain state

Một mẫu về trạng thái biên bản:

| State | Dữ liệu / ý nghĩa | UI phải thể hiện |
| --- | --- | --- |
| `Draft` | Người dùng đang chỉnh sửa | Có thể lưu, thông báo thay đổi chưa lưu |
| `SavingLocal` | Đang ghi file/DB | Đang lưu trên thiết bị |
| `PendingSync` | Đã commit local/outbox, chưa có server ACK | Đã lưu, chờ đồng bộ |
| `Syncing` | Worker thực sự đang gửi | Đang gửi, có thể kết thúc không chắc chắn |
| `Confirmed(receiptId)` | Server đã ACK và repository lưu được | Đã gửi, mã biên nhận |
| `LocalError` | Lưu local thất bại | Chưa lưu, hướng thử lại |
| `SyncError` | Dữ liệu local còn nhưng đồng bộ lỗi | Chưa gửi được, không đánh đồng mất dữ liệu |

UI state có thể bổ sung `isNoteFocused`, `isLoading` hoặc `isDialogVisible`; animation state có alpha/offset. **Không dùng alpha của badge, spinner kết thúc hoặc controller/view lifecycle làm nguồn sự thật của `Confirmed`.**

### 9.2. Event chung, state chung

Khi UIKit form bấm Save và SwiftUI badge bấm Retry, cả hai gọi các sự kiện có nghĩa như:

~~~text
UserSave(note, attachments)
UserRetry(operationId)
UserOpenOrder(orderId)
UserDismissError
ServerAck(operationId, receiptId)
PermissionChanged(permission, state)
~~~

UI gửi ý định; ViewModel/use case kiểm tra điều kiện; repository commit; state được phát lại cho cả hai hệ. Đây là cách quan trọng để tránh **hai nút trông khác nhau nhưng thực hiện hai đường ghi dữ liệu khác nhau**.

Một số thông báo là **one-shot effect**, chẳng hạn mở camera, điều hướng hoặc hiển thị snackbar. Chúng cần cơ chế dispatch/consumption phù hợp lifecycle, không phải một Boolean `showSnackbar = true` được cả UIKit và SwiftUI cùng nghe và cùng phát hai lần.

### 9.3. Dữ liệu thuộc tài khoản và quyền truy cập

Nếu nhân viên A đăng xuất và nhân viên B đăng nhập trên cùng thiết bị, một fragment hoặc hosting controller còn sống không được giữ cache của A rồi hiện cho B. Repository/query phải gắn với identity hợp lệ, có quy tắc xóa/đổi scope, và hai UI phải cùng biết khi session đổi. **Sandbox của OS không tự phân biệt hai account bên trong cùng một app.**

## 10. Điều hướng: chỉ một chủ sở hữu stack trong mỗi luồng

### 10.1. iOS: UINavigationController và NavigationStack

Trong ứng dụng UIKit dùng `UINavigationController`, một màn SwiftUI được nhúng trong `UIHostingController` có thể là **một destination** do UIKit push/pop. Không cần tạo thêm một `NavigationStack` bên trong chỉ để push tiếp một screen UIKit vốn đã được UINavigationController quản lý.

Nếu một vùng SwiftUI thật sự cần stack con, cần thiết kế rõ ràng: **ai sở hữu đường trở về**, khi nào stack con pop và khi nào host UIKit pop; test nút Back của UINavigationController và cử chỉ vuốt cạnh. Không để cả hai layer cùng xử lý một sự kiện Back dẫn đến **pop hai lần**.

Với `UIViewControllerRepresentable` bên trong SwiftUI NavigationStack, view controller nhúng không nên tự push lên một navigation controller không thuộc quyền sở hữu của nó. Chuyển ý định điều hướng qua coordinator hoặc callback tới navigation owner.

### 10.2. Android: Fragment/NavController và Navigation Compose

Nếu app dùng Fragment Navigation và từng Fragment chứa ComposeView, **Fragment NavController** thường có thể tiếp tục là navigation owner. Compose component phát `onOpenOrder(id)`, Fragment/ViewModel chuyển event cho NavController theo policy. Tránh mỗi ComposeView tự tạo một NavHost toàn ứng dụng.

Nếu một màn Compose là host chính còn bên trong nhúng một Android View, Compose NavHost có thể tiếp tục là chủ sở hữu route; Android View nhúng không nên tự gọi `activity.onBackPressed()` hoặc tự thay Fragment stack.

| Tình huống | Lỗi | Hợp đồng phù hợp |
| --- | --- | --- |
| Deep link mở chi tiết | Host và embedded UI cùng navigate | Một router parse và một navigation owner |
| Back từ screen hỗn hợp | Cả host lẫn child pop | Child tiêu thụ khi có trạng thái nội bộ cần xử lý; còn lại host |
| Dùng toolbar Up | Up và Back bị đồng nhất thiếu kiểm chứng | Up theo cây màn hình, Back theo history/system |
| Form chưa lưu | Gesture rời screen không lưu/cảnh báo | Quy tắc lưu nháp/hỏi xác nhận ở cấp screen |
| Modal bên trong embedded UI | Back đóng cả Activity thay vì dialog | Layer trên cùng nhận Back trước theo policy |
| Không có quyền với ID từ link | Vẫn hiện cache legacy từ user cũ | Authorization trước render, clear stale state |

**Deep link chỉ là dữ liệu đầu vào**: URL/Intent không trao quyền xem đơn hàng. Sau chuyển route, repo/backend phải xác thực session và quyền, nhất là khi hai UI đang cache khác nhau.

## 11. Vòng đời, state restoration và background

### 11.1. Lifecycle ở Android

- Activity/Fragment có thể bị tạo lại do rotate, theme/locale, thay đổi cấu hình; `Fragment.onDestroyView` không đồng nghĩa Fragment đã bị hủy hoàn toàn.
- ViewModel thường giúp giữ state qua configuration change theo scope đúng nhưng **không sống qua process death**.
- Compose có `remember`, `rememberSaveable` và state holder; cần hiểu scope và state restoration, đặc biệt khi ComposeView nằm trong nhiều Fragment/view hierarchy.
- Android View cũ có cơ chế save hierarchy state tùy ID và `saveEnabled`; điều đó không đồng nghĩa đã lưu một biên bản offline vào database.
- Room/SQLite và file app-private chứa dữ liệu cần tồn tại qua app restart; `SavedStateHandle` phù hợp cho ID/UI state nhỏ.

### 11.2. Lifecycle ở iOS

- UIKit ViewController có `viewDidLoad`, `viewWillAppear`, `viewDidDisappear` và containment callbacks; SwiftUI có lifecycle view/scene khác.
- `onAppear` của SwiftUI có thể được gọi nhiều lần khi view thay đổi hierarchy; không dùng nó vô điều kiện để **tạo biên bản/gửi thanh toán**.
- `@State` tồn tại trong scope identity của SwiftUI view; khi hosting controller bị tạo lại, không được giả định dữ liệu quan trọng còn đó.
- Dữ liệu offline phải nằm trong storage/repository phù hợp như Application Support, database và file riêng; trạng thái điều hướng có thể được lưu/khôi phục theo thiết kế scene/app.
- Khi app vào nền hoặc thiết bị khóa, iOS có thể giới hạn công việc và quyền đọc file theo File Protection. **Đừng ràng buộc tính bền vững của tác vụ vào thời gian sống UIHostingController.**

### 11.3. Khôi phục trạng thái không phải khôi phục frame animation

Sau khi view được dựng lại, UI đọc repository và state đích, rồi hiện “PendingSync” nếu chưa có ACK. Không cố phục hồi frame animation 40%, một callback đang chờ hoặc con trỏ ViewModel cũ. Nếu local commit chưa xong trước khi app bị kết thúc, phải có cách kiểm tra/xử lý bản ghi dở dang, không tự gắn mác thành công.

## 12. Offline và tác vụ nền: UI hỗn hợp vẫn cần một nguồn sự thật

Giả sử nhân viên gửi biên bản `proof-73` bằng operation ID `op-73`. Backend trả biên nhận `RC-73` khi đã xử lý thành công. Dữ liệu này là **giả định dùng riêng cho bài thực hành**, không phải dữ liệu thật của hệ thống.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> SavingLocal: UserSave
    SavingLocal --> PendingSync: LocalCommitOK
    SavingLocal --> LocalError: LocalCommitFailed
    LocalError --> SavingLocal: RetrySave
    PendingSync --> Syncing: WorkerStarted
    Syncing --> PendingSync: OfflineOrTimeout
    Syncing --> Confirmed: ServerACK
    PendingSync --> SyncError: PermanentFailure
    SyncError --> PendingSync: RetryAllowed
    Confirmed --> [*]
~~~

Trên Android, WorkManager phù hợp với nhiều công việc có thể hoãn; trên iOS, BGTaskScheduler hoặc background URLSession phù hợp với những trường hợp được OS hỗ trợ. **Không bên nào bảo đảm chạy đúng thời điểm đã yêu cầu.** Spinner trong Compose hoặc SwiftUI có thể dừng khi màn hình biến mất; outbox vẫn phải tồn tại.

Quy trình đáng tin:

1. Khi user bấm lưu, tạo operation ID ổn định `op-73` và kiểm tra trạng thái để chặn lặp.
2. Ghi nội dung biên bản + outbox vào database bằng transaction thích hợp; nếu có ảnh/file, dùng staged write và cleanup vì filesystem + database không tự tạo transaction chung.
3. Sau local commit mới hiện **“Đã lưu trên thiết bị, chờ đồng bộ”** trong *cả* legacy UI và modern UI.
4. Worker đọc outbox, gửi với idempotency key và ghi kết quả.
5. Nếu server có thể đã nhận nhưng client timeout, retry/đối chiếu bằng **cùng `op-73`**; không sinh operation ID mới do ViewController/Fragment được tạo lại.
6. Khi server ACK `RC-73`, repository chuyển sang Confirmed. Cả badge SwiftUI/Compose và form UIKit/Android View cùng cập nhật.

**Nếu bên UIKit gọi network A còn badge SwiftUI chạy timer B để báo success, ứng dụng đang có hai nguồn trạng thái mâu thuẫn.** Test phải phát hiện mâu thuẫn này trước khi phát hành.

## 13. Kiểm thử Android: Espresso và Compose UI Test trong cùng màn hình

### 13.1. Quan sát cả hai hierarchy

Espresso là công cụ kiểm thử Android View truyền thống; Compose UI Test làm việc với **semantics tree của Compose**. Trong ứng dụng hỗn hợp cần biết selector nào tương ứng với host View và selector nào tìm được composable.

| Phần tử | Cách đánh dấu | Loại assertion |
| --- | --- | --- |
| Nút XML legacy | `android:id="@+id/legacy_save"` | Espresso `withId` và `onView` |
| Compose badge | `Modifier.testTag("proof.sync.status")` | Compose `onNodeWithTag` và semantics |
| Fragment root | View ID | Activity/Fragment lifecycle test |
| Navigation destination | Route/host UI xác nhận được | Espresso/Compose test + NavController |
| Backend state | Fake repository/DB test | Assert operation ID/ACK, không chỉ text |

Ví dụ Composable cho test:

~~~kotlin
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun ProofStatus(status: String, onRetry: () -> Unit) {
    // onRetry là event handler mà app thật có thể gắn với nút Retry.
    Text(
        text = status,
        modifier = Modifier
            .testTag("proof.sync.status")
            .padding(12.dp)
    )
}
~~~

Mã cố tình chưa dựng nút Retry, vì mục tiêu minh họa **semantics tag**. Test cần kiểm tra cả status và hành vi retry với một nút thực được gắn event. Không dùng text hiển thị là selector duy nhất nếu bản địa hóa thay đổi; dùng ID/test tag có ý nghĩa và assert thêm text theo ngôn ngữ đang thử.

### 13.2. Kiểm thử host có Espresso và Compose assertion

~~~kotlin
// Mã phác thảo Android instrumentation:
// App cần Activity host XML + Compose và fixture offline.
@get:Rule
val composeRule = createAndroidComposeRule<ProofActivity>()

@Test
fun legacySaveUpdatesComposeBadge() {
    onView(withId(R.id.legacy_save)).perform(click())

    composeRule.onNodeWithTag("proof.sync.status")
        .assertTextContains("Chờ đồng bộ")
}
~~~

Để chạy cần import `JUnit Rule/Test`, Espresso, Compose UI Test và các ID/class của dự án. Quan trọng hơn, ứng dụng phải được **tiêm fake repository** để event Save thật sự chuyển sang PendingSync trong môi trường kiểm thử. Nếu click là bất đồng bộ, test phải chờ đúng **idling/state condition**, không dùng `Thread.sleep` cố định. Compose test rule và Espresso có cơ chế đồng bộ của riêng chúng; các công việc ngoài main thread/SDK ngoài có thể cần thêm idling resource hoặc fake dispatcher.

### 13.3. Test vòng đời của ComposeView

Tối thiểu thử:

- Fragment tạo View lần đầu → Compose tree xuất hiện.
- Navigate sang màn hình khác, quay lại → không duplicate collector, callback hoặc nút.
- Rotate → view được tạo lại, UI state phù hợp; ghi chú quan trọng vẫn trong repository.
- Process death → dựng lại từ DB/outbox, không nhầm saved UI state với dữ liệu bền vững.
- XML button và Compose Retry được bấm liên tiếp → không tạo hai operation ID.
- Khi Fragment bị pop, composition/observer của View cũ được giải phóng.

`FragmentScenario.recreate()` hay `ActivityScenario.recreate()` hữu ích cho recreation, **không** chứng minh low-memory process death. Dùng kiểm thử restart/process với công cụ thích hợp và xác nhận process thật sự đã bị kết thúc.

## 14. Kiểm thử iOS: XCTest và XCUITest qua UIKit/SwiftUI

### 14.1. Accessibility identifiers xuyên hai hệ UI

Trên UIKit, đặt `accessibilityIdentifier` cho `UITextField`, `UIButton` và các component cần test. Trên SwiftUI, dùng `.accessibilityIdentifier("...")`. Cùng một screen nên có quy ước tên ID ổn định theo vai trò, ví dụ:

| Component | Identifier minh họa |
| --- | --- |
| UIKit ghi chú | `proof.note` |
| UIKit Save | `proof.save` |
| SwiftUI status | `proof.sync.status` |
| SwiftUI Retry | `proof.sync.retry` |
| Error banner | `proof.error` |

Không dùng một ID giống nhau cho nhiều control đồng thời đang hiển thị. Identifier giúp UI test ổn định hơn so với tìm bằng text đã dịch, nhưng vẫn phải test **label và hint accessibility** cho người dùng thật.

### 14.2. Phác thảo XCUITest

~~~swift
import XCTest

final class MixedProofUITests: XCTestCase {
    func testSaveShowsPendingState() {
        let app = XCUIApplication()
        // App phải được lập trình để nhận launch arguments test
        // và tiêm repository fixture offline tương ứng.
        app.launchArguments += ["-ui-test", "-offline-fixture"]
        app.launch()

        let note = app.textFields["proof.note"]
        XCTAssertTrue(note.waitForExistence(timeout: 5))
        note.tap()
        note.typeText("Giao thành công")

        app.buttons["proof.save"].tap()

        let status = app.staticTexts["proof.sync.status"]
        XCTAssertTrue(status.waitForExistence(timeout: 5))
        XCTAssertTrue(status.label.contains("Chờ đồng bộ"))
    }
}
~~~

Đây là **test minh họa**, chưa chạy được nếu ứng dụng chưa khai báo những accessibility ID và cách nạp fixture offline nói trên. Tránh một test phụ thuộc vào API production đang hoạt động, email thật hoặc thời gian tùy ý. Dùng launch arguments/environment hoặc dependency injection được **chính ứng dụng hỗ trợ**; đừng giả định XCUITest tự chuyển backend thật thành fake.

### 14.3. Host/child cleanup trên iOS

Ngoài UI test, có thể unit/integration test rằng:

- `UIHostingController` được thêm đúng vào UIKit parent với `addChild` và `didMove`.
- Khi remove, containment được kết thúc và không còn reference cycle qua delegate/closure.
- `UIViewRepresentable.updateUIView` phản ánh state nhưng không reset text/selection khi không cần.
- Đẩy/đóng màn hình nhiều lần không để model hoặc `UIViewController` cũ bị giữ trong memory.
- Form UIKit và SwiftUI status quan sát **cùng model theo scope màn hình**; sau đổi tài khoản cả hai cùng bị reset/ẩn dữ liệu không còn hợp lệ.

Memory leak không thể kết luận chỉ từ UI screenshot; cần profiler/Instruments và kiểm thử vòng đời.

## 15. Accessibility, keyboard và gesture xuyên ranh giới

### 15.1. Focus không dừng ở biên giới framework

Khi user nhấn Next trên bàn phím từ `UITextField`/`EditText`, focus có thể cần chuyển sang control trong SwiftUI/Compose hoặc ngược lại. Framework không tự biết thứ tự **nghiệp vụ** mà nhóm muốn. Test bao gồm:

- Tab/Next/Done chuyển focus đúng thứ tự.
- Một error ở embedded UI được thông báo đúng mà không bắt buộc người dùng scroll tìm.
- Khi dialog xuất hiện, focus vào dialog; khi đóng trả focus hợp lý.
- Khi status badge update, screen reader không đọc liên tục theo từng frame animation.
- Khi input bị ẩn do navigation, keyboard không giữ màn hình ở trạng thái che CTA.

### 15.2. Quyền truy cập và picker

Khi màn hình hỗn hợp cần camera, ảnh hoặc tệp, **host hoặc use case phải là điểm điều phối rõ**. Một SwiftUI view nhúng không được tự xin quyền mỗi lần `onAppear`; một Compose composable không được gọi permission launcher trong thân render chỉ vì state == NotGranted.

Ma trận quyền gồm **chưa hỏi / cho phép / từ chối / thu hồi / thiết bị không hỗ trợ**. Nếu người dùng từ chối, UI hiển thị giải thích và phương án chọn tệp khác thích hợp. Việc mở permission dialog, chọn ảnh và quay lại app có thể tạo lifecycle events; test phải chứng minh form vẫn còn dữ liệu và chỉ có **một** callback được xử lý.

### 15.3. Layout RTL, font lớn và gesture hệ thống

Một màn hình có 2 framework dễ tạo hai cách định hướng RTL khác nhau, ví dụ UIKit leading/trailing chính xác nhưng icon legacy Android dùng hard-coded left/right. Dùng các thuộc tính/ngữ nghĩa relative phù hợp nền tảng. Kiểm thử font lớn, high contrast, touch target và chiều cao error message.

Trên Android, Back gesture và hệ thống window insets cần được kiểm tra khi một ComposeView nằm trong Fragment; trên iOS, swipe-back của UINavigationController cần được kiểm tra khi SwiftUI view chứa gesture ngang. Tránh để gesture custom nuốt gesture hệ thống không chủ đích.

## 16. Hiệu năng và độ ổn định của UI kết hợp

Các nguy cơ không chỉ nằm ở số frame mỗi giây:

- **Tạo lại UIHostingController/ComposeView quá thường xuyên** làm mất state tạm, tốn bộ nhớ và có thể kích hoạt nhiều observer.
- **Một list chứa hàng trăm embedded views** có thể tốn tài nguyên hơn một UI thuần được tối ưu; cần dùng cơ chế reuse/lazy thích hợp.
- **Đồng bộ state hai chiều không có guard** có thể tạo vòng lặp render → delegate → state → render.
- **Đăng ký callback nhưng không gỡ** sau Fragment `onDestroyView` hay controller bị pop có thể gây memory leak hoặc cập nhật UI cũ.
- **Xử lý ảnh, JSON hay database trên UI thread** làm cả legacy UI và modern UI cùng giật.
- **Nested scrolling và gesture competing** khiến screen không vuốt được hoặc vuốt sai đối tượng.
- **Animation không điều kiện** trong View được host có thể kéo dài sau khi screen không còn hiện.

### 16.1. Thử nghiệm có thể đo

| Chỉ số | Điều kiện thử | Công cụ gợi ý |
| --- | --- | --- |
| Frame/jank | Scroll danh sách nhiều item cùng badge nhúng | Android Profiler/JankStats/Macrobenchmark, Instruments |
| Memory | Push/pop màn hình 50 lần, thay orientation | Leak detection/profiler, Instruments Allocations |
| Callback | Bấm Save/Retry 2 lần nhanh | Fake repository đếm operation ID |
| Layout relayout | Tăng font, keyboard mở/đóng, RTL | Snapshot/UI tests và thiết bị |
| Vòng đời | Background/foreground, pop/recreate | Lifecycle instrumentation |
| Navigation latency | Mở link từ browser/notification | UI test có mốc quan sát rõ |
| Mức tương tác | App offline hoặc ảnh rất lớn | Đo phản hồi UI, không block main thread |

Số lần `onCreate`, `makeUIView`, `setContent` hoặc `body` được gọi **không phải** tiêu chí sai tự thân; điều phải kiểm tra là có tạo side effect trùng, view cũ bị giữ, jank lớn hay state hiển thị sai không.

## 17. Ma trận kiểm thử xuyên UIKit, SwiftUI, Views và Compose

Các test sau giả định ứng dụng có màn hình biên bản với form legacy, status mới, dữ liệu offline và màn hình chi tiết đơn. Tên case chỉ để phục vụ bài tập.

| ID | Điều kiện/tác động | Kỳ vọng |
| --- | --- | --- |
| MX-01 | Mở màn hình lần đầu | Host và embedded UI đều xuất hiện, không view cao bằng 0 |
| MX-02 | Font scale lớn / Dynamic Type | Ghi chú, status, Retry không bị cắt; có thể cuộn |
| MX-03 | RTL và bản dịch dài | Leading/trailing đúng, không đảo icon sai |
| MX-04 | Dark mode/high contrast | Nhãn, placeholder và trạng thái lỗi đọc được |
| MX-05 | Keyboard mở rồi thu | Input giữ focus/selection; CTA không bị che |
| MX-06 | Nhập tiếng Việt qua bộ gõ | Không mất ký tự khi `updateUIView` / Compose cập nhật |
| MX-07 | Save từ legacy form | Modern badge chuyển PendingSync sau local commit |
| MX-08 | Retry từ modern view | Legacy form cùng thấy state mới, một command duy nhất |
| MX-09 | Nhấn Save và Retry rất nhanh | Không tạo hai operation ID, guard nghiệp vụ đạt |
| MX-10 | Server ACK `op-73` | Cả hai UI cùng hiện Confirmed với `RC-73` |
| MX-11 | Server timeout sau khi nhận | Retry cùng ID, không tạo giao dịch trùng |
| MX-12 | Local commit lỗi do đầy bộ nhớ | Không hiện “Đã lưu”, có hướng thử lại |
| MX-13 | Offline có cache thuộc tài khoản hiện tại | Dữ liệu cũ được gắn nhãn, không báo Empty giả |
| MX-14 | Chuyển từ đơn A sang B, kết quả A trả muộn | Không ghi đè dữ liệu của B |
| MX-15 | Back khi dialog/bản nháp chưa lưu | Xử lý dialog hoặc cảnh báo; không pop hai lần |
| MX-16 | Deep link mở chi tiết từ bên ngoài | Một navigation owner điều hướng, có kiểm tra quyền |
| MX-17 | Rotate / thay kích thước iPad | Layout hợp lý, không duplicate collector |
| MX-18 | Fragment view bị hủy rồi tạo lại | Composition cũ dispose, state quan trọng giữ trong repo |
| MX-19 | iOS push/pop UIHostingController nhiều lần | Không giữ controller/observer cũ ngoài dự kiến |
| MX-20 | Process death sau local commit | UI dựng lại PendingSync từ DB/outbox |
| MX-21 | Đổi tài khoản khi cache cũ còn | Không lộ dữ liệu account cũ trên bất kỳ UI nào |
| MX-22 | Camera/Photo Picker bị hủy hoặc từ chối | Không mất ghi chú, không prompt liên tục |
| MX-23 | VoiceOver/TalkBack và bàn phím ngoài | Focus, label và thao tác quan trọng đúng thứ tự |
| MX-24 | Thiết bị chậm, nhiều item nhúng | Không jank nghiêm trọng, không callback trùng |

**Ghi lại các điều kiện:** phiên bản iOS/Android, target/deployment version, build variant, thiết bị, font/locale, trạng thái quyền, nguồn navigation, mạng và dữ liệu fixture. Một test chỉ pass ở simulator không chứng minh keyboard, accessibility hoặc performance trên mọi thiết bị thật.

## 18. Bài thực hành: màn hình biên bản giao hàng hỗn hợp

### 18.1. Dữ kiện giả định

Nhóm phát triển **Delivery** có hai bản Android và iOS.

**Android:** Activity chứa Fragment với form XML cũ và ComposeView hiển thị trạng thái đồng bộ. **iOS:** UIViewController chứa form UIKit và một UIHostingController hiển thị badge SwiftUI; một trường ghi chú legacy được dùng trong một màn SwiftUI khác qua UIViewRepresentable.

Nghiệp vụ chung:

- Nhân viên mở đơn `73`, nhập ghi chú, chọn một ảnh bằng chứng và bấm **Lưu biên bản**.
- Nếu offline, app ghi biên bản `proof-73` vào kho riêng và outbox với operation ID `op-73`.
- Máy chủ hỗ trợ idempotency, trả biên nhận `RC-73` cho operation ID đó.
- Chỉ khi server ACK được lưu, cả hai UI mới hiện “Đã gửi”. Trước đó phải hiện “Đã lưu, chờ đồng bộ” nếu local commit đã thành công.
- Người dùng có thể bấm liên tiếp, rời màn hình, mở deep link đơn 73, đổi tài khoản, thu hồi quyền ảnh hoặc bị OS kết thúc process.
- Những dữ kiện này là **một tình huống giả định thống nhất**. Không cộng dồn với các case khác hoặc suy ra đây là dữ liệu production.

### 18.2. Yêu cầu người học

1. Vẽ sơ đồ host/embedded UI của cả Android và iOS, chỉ ra **một state owner** và **một navigation owner** trong mỗi luồng.
2. Vẽ state machine Draft → SavingLocal → PendingSync → Syncing → Confirmed/Failure và xác định event nào có thể làm chuyển trạng thái.
3. Viết mã Android kết hợp XML Button và ComposeView: dùng lifecycle strategy, StateFlow và callback để cả hai UI cùng quan sát một ViewModel.
4. Viết UIKit host SwiftUI: tạo child UIHostingController đúng containment và constraint; mô tả cleanup khi pop.
5. Viết wrapper UIViewRepresentable cho trường ghi chú; đảm bảo nhập tiếng Việt/IME, text selection, paste và cập nhật Binding không tạo loop.
6. Quy định điều hướng: từ danh sách mở chi tiết, từ deep link mở chi tiết, Back/Up, modal, nháp chưa lưu; không để host và child cùng pop.
7. Thiết kế outbox `op-73` và ACK `RC-73`; xử lý timeout và process death mà không phát sinh operation mới.
8. Lập ít nhất **12 test** từ ma trận MX-01…MX-24, bao gồm layout, RTL/font, keyboard, state bridge, navigation, lifecycle, quyền, offline và accessibility.
9. Chỉ rõ test nào dùng unit fake, test nào cần Espresso+Compose, test nào dùng XCUITest, test nào cần thiết bị thật/profile.
10. Đề xuất một kế hoạch chuyển dần từ Views/UIKit sang Compose/SwiftUI mà không viết lại đồng thời mọi màn hình.

### 18.3. Gợi ý tự đối chiếu

| Chủ đề | Một hướng giải đúng |
| --- | --- |
| State owner | Repository/ViewModel giữ domain/screen state; view chỉ render và phát event |
| Android host | Fragment sở hữu ComposeView; composition dispose theo view tree lifecycle |
| iOS host | UIKit tạo UIHostingController child, dùng containment và constraints |
| Input legacy | UIViewRepresentable/Coordinator đồng bộ Binding có guard, giữ IME/selection |
| Navigation | Chỉ một stack owner cho cùng sự kiện; child báo ý định thay vì tự pop tùy tiện |
| Offline | DB/outbox và ảnh lưu riêng, không phụ thuộc thời gian sống View/Fragment |
| Retry | Cùng `op-73`; không sinh ID mới do rotate/push/pop |
| ACK | Chỉ sau `RC-73` mới hiển thị Confirmed trong cả hai hệ UI |
| Test | Unit logic + interop integration + UI device + performance/accessibility |

Đây là **gợi ý kiểm tra** chứ không phải bộ code hoàn chỉnh đã được build. Người học phải bổ sung dependency, app resources, permission flow và hạ tầng fixture, sau đó biên dịch/chạy trên dự án mục tiêu.

## 19. Các lỗi thường gặp và cách sửa

| Ngộ nhận/lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “Thêm ComposeView/UIHostingController là xong.” | Layout/teardown sai ở state khác | Kiểm tra constraints, lifecycle, keyboard, focus |
| Host và child có database/model riêng | Một bên Pending, bên kia Confirmed | Single source of truth, event/state contract |
| Gọi network trong `makeUIView`/`updateUIView` hoặc `setContent` | Side effect lặp khi render | Đưa command vào ViewModel/use case |
| `onAppear` hoặc `onResume` tự submit | Tạo giao dịch trùng | User event + operation ID/idempotency |
| Fragment bị hủy view vẫn giữ composition | Leak, callback vào màn hình cũ | Dispose theo view lifecycle |
| Dùng constraint chiều cao cứng | Cắt chữ khi Dynamic Type/RTL | Constraint linh hoạt, test kích thước |
| Hai Navigation stack cùng xử lý Back | Pop hai lần hoặc kẹt | Một navigation owner; policy nested stack |
| Test chỉ bằng Espresso cho toàn màn hình | Không assert semantics Compose | Kết hợp Compose UI Test |
| Test chỉ bằng snapshot Xcode | Không phát hiện state/permission/lifecycle sai | XCTest/XCUITest và fake repository |
| Hard-code `Thread.sleep` | Flaky khi máy CI chậm | Idling/waitForExistence/test clock/fake |
| Disable nút là chống submit trùng duy nhất | Race khi hai event gần nhau | Guard trong use case/database |
| Coi màn hình biến mất là công việc nền hủy | Mất hoặc báo sai dữ liệu offline | Repository/outbox bền vững, ACK server |
| Tin sandbox tự tách dữ liệu các tài khoản | Lộ dữ liệu cached khi đổi account | Scope theo account và authorization |
| Chỉ thử máy flagship, một locale | Jank, lỗi font, IME và RTL | Ma trận thiết bị/OS và accessibility |

## 20. Checklist phát hành và câu hỏi tự kiểm tra

### Checklist nghiệm thu

- [ ] Ranh giới host và embedded UI được vẽ rõ, không tạo một state owner thứ hai.
- [ ] Host UIKit/SwiftUI hoặc Views/Compose có constraints và sizing đúng với text dài, keyboard và insets.
- [ ] `UIHostingController` có containment, cleanup và không giữ reference cycle ngoài dự kiến.
- [ ] `ComposeView` được tạo/dispose theo view lifecycle phù hợp; state quan trọng ở ViewModel/repository.
- [ ] `UIViewRepresentable` / `AndroidView` không tạo side effect nghiệp vụ trong update/render.
- [ ] Form legacy và badge mới quan sát cùng domain state/operation ID; retry không tạo trùng.
- [ ] Deep link, Back, Up, dialog và nested navigation có **một chủ sở hữu** và test rõ.
- [ ] UI state nhỏ có đường khôi phục, dữ liệu offline/outbox sống qua restart/process death.
- [ ] Camera/Photo Picker/SAF hoặc API iOS tương ứng chỉ cấp quyền cần thiết; hủy/thu hồi quyền có fallback.
- [ ] RTL, dark mode, Dynamic Type/font scaling, keyboard, VoiceOver/TalkBack và focus được kiểm tra.
- [ ] Test có unit, interop integration, UI instrumentation/XCUITest, restart và thiết bị thật.
- [ ] Các lệnh async dùng fake/idling/expectation phù hợp, không dựa vào chờ thời gian tùy tiện.
- [ ] Đã đo memory, jank và số lần callback khi mở/đóng màn hình nhiều lần.
- [ ] Chỉ báo “Đã gửi” khi có ACK được lưu; navigation/recomposition không phát lại Submit.
- [ ] Nếu chọn framework đa nền tảng, vẫn có adapter native cho permission, navigation, lifecycle và accessibility.

### Câu hỏi tự kiểm tra

1. Vì sao badge SwiftUI trong UIViewController cần `UIHostingController` và containment đúng?
2. Trong Fragment, vì sao ComposeView cần composition strategy phù hợp vòng đời **View**, không chỉ Fragment instance?
3. Điểm khác giữa `UIViewRepresentable.makeUIView` và `updateUIView` ảnh hưởng đến việc nhập tiếng Việt như thế nào?
4. Tại sao Espresso có thể chưa đủ để assert nội dung chi tiết của một composable?
5. Khi mở chi tiết từ deep link, ai nên quyết định navigation và quyền xem đơn?
6. Vì sao Back và Up có thể khác, nhất là khi vào từ ứng dụng khác?
7. `@State`, `rememberSaveable` và ViewModel có bảo đảm biên bản đã lưu sau process death không?
8. Nếu hai UI cùng nhận một event Save, vì sao disable button chưa đủ ngăn gửi trùng?
9. Nếu backend đã nhận `op-73` nhưng client timeout, retry nên dùng mã nào?
10. Một màn hình được chụp snapshot đẹp có chứng minh không bị memory leak hay callback trùng không?

**Đáp án định hướng:** (1) vì SwiftUI phải nằm trong một UIKit child controller có vòng đời/layout đúng; (2) Fragment view có thể bị hủy riêng và composition cũ cần được dispose; (3) update được gọi nhiều lần, không được ghi đè marked text/selection vô cớ; (4) Compose có semantics tree và test APIs riêng; (5) router/navigation owner cùng repository/backend kiểm tra quyền; (6) Back theo lịch sử, Up theo phân cấp; (7) không, nghiệp vụ cần persist trong DB/file; (8) race trước render, cần guard/idempotency; (9) cùng operation ID `op-73`; (10) không, cần test lifecycle/profiler và xác minh dữ liệu.

**Kết luận:** kiểm thử ứng dụng hỗn hợp không chỉ là kiểm tra hai loại view cùng xuất hiện. Cần kiểm chứng **layout qua hai layout engine, navigation không có hai chủ sở hữu, một nguồn sự thật về trạng thái, khôi phục đúng vòng đời và thao tác nghiệp vụ không bị lặp**. UIKit/SwiftUI và Android Views/Compose có thể cùng tồn tại lâu dài nếu ranh giới host–embedded UI được thiết kế rõ, công cụ kiểm thử được phối hợp đúng và kết quả offline/background luôn dựa trên dữ liệu được lưu và ACK thực.

