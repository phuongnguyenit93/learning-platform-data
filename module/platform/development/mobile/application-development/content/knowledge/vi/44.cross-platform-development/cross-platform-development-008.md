# Thiết kế trải nghiệm khác biệt khi Android và iOS có quy ước khác nhau

> **Chương:** Giải pháp đa nền tảng  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK native, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền.  
> **Mục tiêu:** Thiết kế một sản phẩm có hành vi nghiệp vụ nhất quán nhưng tôn trọng cách người dùng điều hướng, nhập liệu, cấp quyền và tương tác trên từng hệ điều hành; xác định phần dùng chung và phần cần thích ứng; xây dựng tiêu chí kiểm thử cho Android/iOS.

**Tình huống mở đầu.** FieldNotes là ứng dụng giúp nhân viên hiện trường tạo báo cáo, đính ảnh, lưu nháp ngoại tuyến và chia sẻ kết quả. Nhóm muốn dùng một codebase và một bộ thiết kế. Bản đầu tiên dùng cùng một thanh tiêu đề, cùng nút quay lại, cùng hộp thoại xác nhận, cùng gesture và cùng cách xin quyền trên Android lẫn iOS. Kết quả: người dùng Android bối rối khi nút Back không quay về màn trước như kỳ vọng; người dùng iPhone không nhận ra thao tác đóng sheet; một hộp thoại tùy chỉnh che system navigation; màn nhập liệu bị bàn phím che; và luồng xin quyền ảnh yêu cầu toàn bộ thư viện dù người dùng chỉ muốn đính một tấm.

Đây là vấn đề thiết kế trải nghiệm, không chỉ là vấn đề vẽ UI. Android và iOS có **quy ước, cơ chế hệ thống và kỳ vọng tương tác** riêng. Một ứng dụng đa nền tảng tốt giữ thống nhất mục tiêu nghiệp vụ, dữ liệu, trạng thái và ngôn ngữ thương hiệu; đồng thời để từng nền tảng sử dụng đúng affordance mà người dùng đã quen. Thành công không đo bằng hai screenshot giống pixel, mà bằng việc người dùng hoàn thành cùng nhiệm vụ tự nhiên, dễ tiếp cận và an toàn trên cả hai thiết bị.

## 1. Nhất quán sản phẩm và tôn trọng quy ước nền tảng

### 1.1. “Cùng sản phẩm” không có nghĩa “cùng từng pixel”

Người dùng kỳ vọng cùng một tài khoản, dữ liệu, quyền nghiệp vụ, quy tắc lưu nháp và kết quả tìm kiếm. Nhưng họ không nhất thiết kỳ vọng nút, menu, animation và vị trí điều khiển giống hệt nhau. Trên iOS, navigation bar, swipe-back và sheet có cách vận hành quen thuộc; trên Android, system Back, app bar/Up, predictive Back và Material components tạo một mô hình khác.

Hãy định nghĩa **invariant của sản phẩm** trước:

- Hành động nào được phép và hậu quả nghiệp vụ là gì?
- Trạng thái dữ liệu nào phải được bảo toàn khi rời màn hình?
- Khi nào thao tác là commit, cancel, dismiss hay destructive?
- Quyền nào thực sự cần và dùng trong thời gian bao lâu?
- Người dùng cần biết điều gì trước khi xác nhận?

Sau đó chọn cách thể hiện phù hợp từng OS. Cùng một hành động “đóng màn chỉnh sửa” có thể dùng nút Close trong iOS navigation bar, nút Back trong Android app bar hoặc system Back; nhưng cả hai phải xử lý draft theo cùng invariant.

### 1.2. Ba lớp cần phân biệt

| Lớp | Nên dùng chung | Có thể khác theo platform |
| --- | --- | --- |
| **Nghiệp vụ** | Quy tắc, validation, permissions ở backend, data model, save/submit semantics | Không được khác chỉ vì UI |
| **Mô hình tương tác** | Mục tiêu tác vụ, trạng thái, nội dung, khả năng phục hồi | Back/Up, modal, gesture, menu, keyboard behavior |
| **Trình bày** | Brand, semantic color roles, content hierarchy, icon meaning | Component, typography metrics, spacing, motion, system bars |

Nếu chia sẻ UI mà ép mọi nền tảng vào cùng một interaction model, nhóm có thể tiết kiệm code ban đầu nhưng tăng lỗi sử dụng và chi phí hỗ trợ. Nếu mỗi nền tảng tự xây lại cả nghiệp vụ, nhóm lại tạo drift và duplicate logic. Ranh giới tốt là **shared domain/state + platform-aware presentation/adapters**.

### 1.3. Thiết kế theo nhiệm vụ, không theo ảnh chụp màn hình

Viết journey theo hành động: mở báo cáo, chỉnh sửa, lưu nháp, quay lại, chia sẻ, xóa. Với mỗi bước ghi trạng thái ban đầu, thao tác hệ thống có thể dùng, ý nghĩa Back/Close/Cancel, trạng thái lưu dữ liệu, hành vi khi app background/kill và accessibility action tương đương. Sau đó thiết kế Android và iOS flows riêng để đáp ứng cùng journey.

### 1.4. Dùng native convention như một affordance

Native controls mang theo hành vi focus, keyboard, accessibility, gesture, animation, haptic và system integration. Một native share sheet cho phép chọn đích chia sẻ mà app không cần mô phỏng danh sách ứng dụng; system photo picker cho người dùng chọn ảnh mà app không phải xin toàn bộ thư viện. Khi một thành phần tùy chỉnh thay native control, nhóm phải tự chịu trách nhiệm cho toàn bộ behavior và test matrix.

### 1.5. Tránh “platform stereotyping”

Không phải mọi người Android đều muốn giao diện dày đặc, và không phải mọi người iOS đều muốn minimal UI. Material Design và Apple Human Interface Guidelines là hệ quy chiếu, không phải bộ luật cấm tùy chỉnh. Một app có thể dùng visual language riêng trên cả hai nền tảng, miễn là không phá navigation, accessibility, permission, system gesture và interaction expectations.

### 1.6. Xác định mức độ khác biệt có chủ đích

| Mức | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| Same behavior, same visual | Component đơn giản, không xung đột OS | Brand illustration, status chip |
| Same behavior, native visual | Hành động phổ biến của hệ điều hành | Buttons, tab/navigation bars |
| Platform-adapted flow | Hệ thống có quy ước khác đáng kể | Back navigation, modal, permission |
| Platform-only capability | API/phần cứng không đồng đều | Một số background services, widgets |

Ghi quyết định ở design spec để QA biết khác biệt nào là expected và khác biệt nào là regression. Pixel parity có thể làm giảm chất lượng vì font metrics, safe areas, status bars, navigation gestures, Dynamic Type, display cutouts và keyboard insets khác nhau. Dùng semantic tokens, constraints và adaptive layout; đo trải nghiệm theo nhiệm vụ và accessibility.

### 1.7. Quyết định khác biệt phải có lý do

Với mỗi platform-specific behavior, ghi convention/API được dùng, lợi ích cho người dùng, invariant nghiệp vụ được giữ, fallback và test. Nếu không có lý do hoặc evidence, ưu tiên pattern đơn giản nhất phù hợp cả hai.

## 2. Navigation: Back, Up, swipe-back và modal dismissal

### 2.1. Android có system Back và app-level Up

Android có thao tác Back của hệ thống (gesture/nút tùy thiết bị) để rời trạng thái hiện tại; app bar Up thường điều hướng trong cấu trúc của ứng dụng. Chúng thường dẫn tới cùng màn hình nhưng **không đồng nghĩa trong mọi flow**. Từ notification/deep link vào màn báo cáo, Up có thể đưa người dùng về điểm đến hợp lý trong app, còn Back có thể trở về ứng dụng trước hoặc nơi họ vừa đến theo task/back stack.

Phân biệt Back (quay lại theo history/task), Up (đi lên trong cấu trúc app), Close (kết thúc modal/editor flow) và Cancel (hủy thao tác hiện tại). Đừng gắn mọi nút mũi tên trái vào callback “navigate home”.

### 2.2. Predictive Back cần transition có thể dự đoán

Android hỗ trợ predictive Back để người dùng thấy trước destination khi thực hiện gesture. App cần tích hợp navigation/Back handling tương thích phiên bản Android và AndroidX đang dùng; không chặn mọi Back event bằng custom handler rồi chỉ quyết định sau khi gesture kết thúc. Kiểm animation, callback, nested navigation và modal state trên OS hỗ trợ.

### 2.3. iOS navigation stack và interactive pop

Trong UINavigationController, navigation bar thường có nút Back và hỗ trợ interactive edge-swipe pop. SwiftUI NavigationStack có navigation path/destination state; behavior swipe-back phụ thuộc navigation container và cấu trúc view. Một custom full-screen gesture có thể xung đột với edge swipe hệ thống. Không tắt interactive pop chỉ vì một carousel hoặc drawer tự vẽ cần swipe từ cạnh.

### 2.4. Back trong editor phải xử lý draft theo invariant

Khi người dùng rời editor có thay đổi chưa lưu, app cần quyết định: autosave đã commit bền vững chưa; có thay đổi chỉ nằm trong UI state không; đang upload/submit có thể tiếp tục nền không; đang conflict với server thì giữ bản nháp thế nào. Android system Back, app bar Up, iOS swipe-back và Close button phải gọi cùng một **navigation guard/domain policy**, không copy logic xác nhận ở từng nút.

### 2.5. Mô hình navigation state

~~~text
ReportList
  -> ReportDetail(reportId)
       -> EditReport(reportId, draftId)
            -> AttachmentPicker

Back from AttachmentPicker -> EditReport
Back from EditReport:
  clean/autosaved -> ReportDetail
  dirty/uncommitted -> Save / Discard / Continue editing
Up from deep link ReportDetail -> app-defined parent/list
~~~

Đây là ví dụ; Back/Up destination thực tế phụ thuộc entry point và navigation graph. Cần test cả mở từ app, notification, universal/app link và restored state.

### 2.6. Compose: tích hợp Back với navigation state

~~~kotlin
@Composable
fun ReportEditorRoute(
    state: EditorState,
    onBackRequested: () -> Unit,
    content: @Composable () -> Unit
) {
    BackHandler(enabled = state.hasUncommittedChanges) {
        onBackRequested()
    }
    content()
}
~~~

Đây là pseudocode minh họa. Callback phải mở guard/confirmation phù hợp; không tự pop khi draft chưa được xử lý. Dùng navigation library/AndroidX APIs và predictive Back integration theo phiên bản dự án. Không lạm dụng BackHandler cho mọi màn hình vì có thể phá system behavior.

### 2.7. SwiftUI: navigation path và dismiss semantics

~~~swift
struct ReportEditorView: View {
    @Environment(\.dismiss) private var dismiss
    @State private var hasUncommittedChanges = false
    @State private var showLeaveConfirmation = false

    var body: some View {
        Form {
            // Editor fields
        }
        .toolbar {
            ToolbarItem(placement: .topBarLeading) {
                Button("Đóng") {
                    if hasUncommittedChanges {
                        showLeaveConfirmation = true
                    } else {
                        dismiss()
                    }
                }
            }
        }
        .confirmationDialog(
            "Rời phần chỉnh sửa?",
            isPresented: $showLeaveConfirmation
        ) {
            Button("Tiếp tục chỉnh sửa", role: .cancel) {}
            Button("Bỏ thay đổi", role: .destructive) {
                dismiss()
            }
        }
    }
}
~~~

Đây là minh họa, chưa xử lý autosave/domain repository. Interactive swipe-back cũng phải đi qua cùng policy; chỉ xử lý nút Đóng là chưa đủ. Trong ứng dụng thực, cân nhắc lưu nháp tự động để giảm confirmation và bảo toàn nội dung.

### 2.8. Tab switching và state preservation

Khi chuyển tab, user thường mong giữ vị trí scroll, filter và state của tab trước. Android Navigation component và iOS tab containers có cơ chế state riêng; custom shared router phải đảm bảo không reset vô cớ. Nếu có deep link vào một tab, cần cập nhật selected tab và nested destination đúng.

### 2.9. Modal dismissal là một hành động có semantics

Tap outside, swipe down, Escape/hardware Back, Close button và system Back có thể dismiss modal. Nếu có unsaved data, tất cả đường đóng phải đi qua guard. Nếu sheet chỉ là filter tạm, dismiss có thể bỏ thay đổi; nếu sheet là editor, có thể cần save/discard. Không chỉ gắn guard cho nút X.

### 2.10. Split view, deep links và restoration

iPad có thể hiển thị sidebar/detail đồng thời; Android tablets/foldables có thể dùng list-detail/adaptive panes. Back trong detail pane không nhất thiết đóng toàn bộ app. Deep links/notifications có thể mở màn hình sâu mà không có history; định nghĩa Back/Up cho cold-start, warm-start và session hết hạn. Sau process death, restore route/data theo account hiện tại, không restore editor của A sau khi user đăng nhập B.

## 3. App bar, navigation bar, tab và system bars

### 3.1. App bar và navigation bar không chỉ khác tên

Android top app bar thường thể hiện destination, navigation affordance và actions; Material 3 có các kiểu top app bar phù hợp scroll/collapse. iOS navigation bar gắn với navigation stack, title, back affordance và toolbar items. Cùng một màn hình có thể dùng title ở vị trí khác, nhưng cần giữ hierarchy và action discoverability.

Không đặt 5 action icons ngang nhau ở cả hai platform chỉ vì cùng một layout grid. Chọn primary action, overflow/menu cho secondary actions, và dùng label/tooltip/accessibility name rõ ràng. Các action destructive không nên chỉ được phân biệt bằng màu.

### 3.2. Bottom navigation và tab bar

Android NavigationBar thường dùng cho destination cấp cao; iOS TabView/tab bar cũng dùng cho các khu vực chính. Số lượng destination, icon+label, selected state và badge cần tuân theo guidance/API hiện hành. Tránh dùng tab bar để điều hướng theo thứ bậc sâu hoặc thay cho Back stack. Tab switching nên preserve state khi phù hợp.

### 3.3. Toolbar actions theo ngữ cảnh

Một màn editor có thể đặt Save/Done ở trailing position trên iOS; Android có thể dùng app bar action hoặc floating action button nếu đó là primary task. Không cần ép cùng vị trí; cần thống nhất semantics, availability, disabled state, loading state và accessibility label.

### 3.4. System bars và edge-to-edge

Status bar, navigation bar, gesture area, display cutout và home indicator thuộc hệ thống. Edge-to-edge layout có thể cho content vẽ phía sau system bars, nhưng app phải xử lý insets/padding, contrast, icon appearance và touch targets. Không đặt nút quan trọng dưới gesture region hoặc che status indicators.

### 3.5. Insets thay đổi theo thiết bị và trạng thái

Keyboard xuất hiện, status bar đổi, display cutout, split screen, rotation, immersive mode và edge-to-edge có thể thay available area. Dùng window insets/safe area APIs thay vì hardcode top=24dp hoặc bottom=34pt. Khi IME xuất hiện, scroll/focus đến field đang nhập; không che nút submit.

### 3.6. Compose: đọc insets theo hệ thống

~~~kotlin
@Composable
fun ReportScreen() {
    Scaffold(
        contentWindowInsets = WindowInsets.safeDrawing
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        ) {
            // Screen content
        }
    }
}
~~~

Ví dụ minh họa. Cách cấu hình edge-to-edge và insets phụ thuộc target SDK, Activity setup và Material3 version. Không cộng safe drawing padding hai lần nếu Scaffold/container đã consume insets.

### 3.7. SwiftUI: safe area và keyboard

~~~swift
struct ReportScreen: View {
    var body: some View {
        VStack {
            Text("Báo cáo")
            Spacer()
            Button("Lưu nháp") {
                // Save action
            }
        }
        .padding()
        // Keep system safe-area and keyboard behavior intentional.
    }
}
~~~

SwiftUI tự xử lý nhiều safe-area/keyboard cases theo container, nhưng ignoresSafeArea() có thể khiến content đi dưới system UI. Chỉ dùng khi layout thực sự cần background extend; kiểm safe area và keyboard avoidance trên thiết bị.

### 3.8. Orientation và responsive layout

Không giả mọi điện thoại portrait. Android foldables/tablets, iPad multitasking, landscape media/camera và external keyboard thay đổi kích thước. Thiết kế theo window size class/available width, không chỉ device model; giữ task state khi configuration/window size thay đổi.

### 3.9. Density và typography metrics

Android dp/sp và iOS points/Dynamic Type không quy đổi một-một thành pixel. Font rendering, line height, baseline và weight khác nhau. Dùng semantic typography styles và test text wrapping; tránh set height cố định cho card có text dịch dài. Không scale font chỉ theo screen density.

### 3.10. Status bar style và contrast

Status bar icon/text appearance phải tương phản với background trong light/dark mode, scroll-underlay và modal presentation. Không dựa screenshot ở một wallpaper/brightness. Test system appearance change, high contrast settings và edge-to-edge.

## 4. Dialog, alert, action sheet và bottom sheet

### 4.1. Dùng dialog cho quyết định ngắn, quan trọng

Dialog/alert phù hợp khi cần tập trung vào một câu hỏi hoặc xác nhận hành động. Không dùng dialog cho mọi thông báo, form dài hoặc navigation chính. Nếu thao tác có thể undo, có thể dùng snackbar/banner với Undo thay confirmation lặp lại.

### 4.2. iOS alert và confirmation dialog

UIAlertController/SwiftUI alert thường có title, message và các actions; action sheet/confirmation dialog phù hợp lựa chọn theo ngữ cảnh. Chọn role cho cancel/destructive, thứ tự và wording rõ. Tránh tạo custom alert hoàn toàn khác system nếu không có lý do.

### 4.3. Android AlertDialog và modal bottom sheet

Material AlertDialog thường dùng cho confirm/choice ngắn; modal bottom sheet phù hợp nội dung/actions cần thêm không gian hoặc context. System Back/tap outside/dismiss semantics cần rõ. Không dùng bottom sheet như drawer navigation nếu user không thể hiểu nó là modal hay destination.

### 4.4. Action order không nên copy cứng

Platform có convention về placement/order của cancel, confirm và destructive actions. Dù khác vị trí, label phải nói rõ hậu quả. Tránh hai nút “OK” và “Cancel” không mô tả tác vụ; dùng “Xóa báo cáo” / “Giữ báo cáo”. QA kiểm cả keyboard focus và screen reader order.

### 4.5. Destructive actions phải xác nhận đúng đối tượng

Nếu xóa một báo cáo, dialog nên nêu tên/định danh đủ để user biết đang xóa gì, nhưng không lộ nội dung nhạy cảm ở lock screen hoặc shared device. Backend vẫn phải kiểm authorization. Với thao tác reversible, ưu tiên undo hoặc soft-delete theo policy.

### 4.6. Sheet có thể có nhiều dismissal paths

Swipe down, tap outside, system Back, Escape, close button và interactive dismissal có thể xảy ra. Nếu sheet đang nhập dữ liệu, phải giữ/commit/discard theo policy. Đừng khóa swipe-to-dismiss mà không cung cấp cách đóng thay thế và lý do dễ hiểu.

### 4.7. Dynamic height và keyboard

Sheet chứa form cần adapt khi keyboard mở, Dynamic Type tăng, landscape hoặc iPad. Không đặt fixed height khiến action bị khuất. Cho content scroll, giữ focused field visible, tránh nested scrolling gây gesture conflict.

### 4.8. Không lồng modal không cần thiết

Alert mở trên sheet mở trên full-screen editor làm context khó hiểu và Back behavior phức tạp. Giảm tầng modal; nếu cần flow nhiều bước, dùng navigation destination hoặc dedicated screen.

### 4.9. Accessibility trong modal

Khi modal mở, focus/screen-reader context phải chuyển tới nội dung modal và trở lại nơi hợp lý khi đóng. Label, hint, role, focus order và Escape/Back semantics cần test. Không chỉ dim background rồi để screen reader vẫn đọc điều khiển phía sau ngoài ý muốn.

### 4.10. Chọn component theo mức độ quyết định

| Nhu cầu | Android pattern có thể dùng | iOS pattern có thể dùng |
| --- | --- | --- |
| Cảnh báo ngắn | Snackbar/banner | Banner/in-app message |
| Xác nhận destructive | AlertDialog | Alert/confirmationDialog |
| Chọn một trong nhiều hành động | Dialog/menu | Action sheet/menu |
| Nội dung phụ có thể kéo | Modal bottom sheet | Sheet |
| Form dài/nhiều bước | Destination/screen | Destination/screen |

Đây là mapping gợi ý, không phải luật cứng; chọn theo context, OS version, accessibility và task.

## 5. Touch target, gesture và phản hồi tương tác

### 5.1. Touch target là vùng tương tác, không chỉ icon

Icon nhìn nhỏ vẫn có thể có hit area đủ lớn. Android guidance thường khuyến nghị touch target tối thiểu khoảng 48dp; Apple guidance thường dùng khoảng 44pt cho controls. Đây là mốc thiết kế phổ biến, không phải lý do bỏ qua layout thực tế, mật độ, khoảng cách và accessibility. Đảm bảo các target gần nhau không gây tap nhầm.

### 5.2. Gesture hệ thống có ưu tiên riêng

Android edge Back gesture và iOS interactive edge swipe có thể xung đột với drawer, carousel, canvas hoặc slider. Không đặt gesture app từ mép màn hình mà không kiểm vùng hệ thống. Nếu tác vụ cần drag từ edge, cung cấp handle/alternate control và test trên thiết bị điều hướng gesture.

### 5.3. Không dùng swipe làm hành động duy nhất

Swipe-to-delete, drag-to-reorder hoặc pull-to-refresh phải có affordance thay thế phù hợp: menu, button, context action, keyboard action hoặc accessibility custom action. Người dùng screen reader, switch control hay motor accessibility có thể không thực hiện gesture phức tạp.

### 5.4. Long press và context menu

Android contextual action mode/menus và iOS context menus có timing/preview/selection conventions khác. Dùng menu cho hành động phụ liên quan item; hiển thị hint hoặc visible affordance nếu chức năng không discoverable. Không đặt destructive action ở vị trí dễ kích hoạt khi scroll.

### 5.5. Haptic feedback phải có ý nghĩa

Haptic có thể báo selection, success, warning hoặc impact. Android haptic APIs và iOS Core Haptics/UIKit feedback generators khác nhau về loại/khả năng. Không phát haptic liên tục mỗi frame; tôn trọng system settings, accessibility và reduced haptics/feedback preferences khi có.

### 5.6. Motion và animation

Transition nên giúp hiểu hierarchy và state change. Android predictive Back và iOS interactive pop có motion liên kết với gesture; custom animation cần không cản system gesture. Tôn trọng reduced motion, tránh parallax/flashing và animation quá dài làm chậm tác vụ.

### 5.7. Pressed, focused, disabled và loading states

Trạng thái điều khiển phải rõ cả touch, mouse/trackpad, keyboard và accessibility. Nút đang gửi báo cáo cần loading/disabled hợp lý để tránh duplicate submit; server idempotency vẫn phải có. Không chỉ đổi màu để thể hiện disabled, vì người dùng có thể không nhận ra.

### 5.8. Drag-and-drop trên tablet

Android large screens và iPad hỗ trợ các mô hình drag/drop khác nhau; external keyboard/mouse có thể dùng. Thiết kế drag handle, hover/focus, cancel target và drop preview. Có phương án menu Move/Copy cho người không dùng drag. Kiểm process interruption và quyền của file nguồn/đích.

### 5.9. Pull-to-refresh và scroll behavior

Pull-to-refresh cần có loading/error feedback, không nên trigger khi người dùng đang kéo nội dung khác hoặc nested scroll. Nếu server request thất bại, giữ dữ liệu hiện có và cung cấp retry. Refresh không được xóa offline draft hoặc thay state local chưa sync.

### 5.10. Test gesture trên nhiều navigation modes

Kiểm Android 3-button navigation và gesture navigation; iPhone có/không home indicator theo model, iPad split view và external pointer. Gesture region, screen edges và safe areas có thể khác. Emulator/simulator là cần nhưng không thay thiết bị thật cho edge gestures.

## 6. Permissions và system pickers

### 6.1. Xin quyền đúng lúc cần dùng

Không xin camera, photos, location, microphone hoặc notifications ngay lần mở app nếu chưa có tác vụ cụ thể. Giải thích ngắn vì sao cần quyền ngay trước hành động; nếu user từ chối, cung cấp đường đi tiếp theo phù hợp thay vì khóa toàn bộ ứng dụng.

### 6.2. Android runtime permission behavior

Android có runtime permissions, one-time permissions, approximate/precise location, permission auto-reset/revocation và behavior thay đổi theo API level. Notification permission cũng phụ thuộc Android version/target SDK. Không giả mọi thiết bị hiển thị cùng prompt hoặc quyền luôn giữ mãi. Xử lý granted, denied, rationale, permanently denied/Settings return và revoked trong background.

### 6.3. iOS authorization states

iOS có trạng thái not determined, denied/restricted và authorized với scope khác nhau tùy capability; Photos có limited library access, location có when-in-use/always và accuracy settings, notifications có authorization options. UI phải hiểu state thật và không coi “đã hỏi một lần” tương đương “được quyền”.

### 6.4. System photo picker giảm nhu cầu xin quyền rộng

Nếu người dùng chỉ chọn một ảnh để đính kèm, dùng system picker/Photo Picker phù hợp platform thay xin quyền đọc toàn bộ thư viện nếu use case không cần. Android Photo Picker và iOS PHPicker/PhotosPicker có API/behavior khác nhau, nhưng invariant là app chỉ nhận quyền truy cập nội dung được chọn theo grant semantics.

### 6.5. Camera permission và capture flow

Camera cần quyền khi app mở camera; nếu dùng system document/photo capture flow khác, xác minh permission requirement theo API. Khi denied, giải thích có thể chọn file/ảnh có sẵn nếu nghiệp vụ cho phép. Không yêu cầu microphone nếu không ghi video/audio.

### 6.6. Location: approximate, precise và background

Không yêu cầu precise/background location nếu tác vụ chỉ cần vùng gần đúng hoặc chỉ dùng khi app foreground. Trên Android/iOS, scope và flow xin quyền khác nhau; người dùng có thể giảm accuracy/revoke sau đó. UI cần phản ánh accuracy thật, không hiển thị pin chính xác giả khi chỉ có approximate.

### 6.7. Notification permission không đồng nghĩa notification channel

Android notification channels cho phép user điều chỉnh loại thông báo; iOS authorization/categories có cấu trúc khác. Tách user preference trong app khỏi system authorization. Nếu user tắt channel/category, không lặp prompt gây phiền; vẫn hiển thị trạng thái công việc trong app.

### 6.8. Permission denial không phải lỗi bất thường

Denial là một nhánh bình thường của UX. Không crash, không loop prompt, không disable các tính năng không liên quan. Có thể cho manual entry, file picker, in-app status hoặc hướng dẫn Settings với nút mở Settings rõ ràng; không giả định app có thể tự bật quyền.

### 6.9. Settings round trip

Người dùng có thể rời app để thay permission rồi quay lại. Khi app foreground/resume, refresh authorization state và cập nhật UI; đừng dùng cached boolean từ lần launch. Test app bị kill hoặc scene thay đổi khi đang ở Settings.

### 6.10. Permission request copy và localization

System usage descriptions trên iOS và rationale UI Android cần giải thích mục đích cụ thể, không chung chung. Ví dụ “Chọn ảnh để đính kèm vào báo cáo” rõ hơn “Cần truy cập ảnh”. Nội dung phải khớp hành vi thực tế, privacy disclosures và app store declarations.

### 6.11. Backend authorization vẫn có thẩm quyền

System permission chỉ cho app truy cập tài nguyên trên thiết bị; nó không cấp quyền nghiệp vụ để xem/sửa report của workspace. Backend vẫn kiểm user, tenant, role và resource ACL. Không dùng việc user chọn một file hoặc có notification deep link làm bằng chứng họ được phép xem report.

### 6.12. Permission matrix phải theo OS version

Tạo matrix theo capability, OS/API, authorization state và fallback. Không hardcode một flow permission cho tất cả Android/iOS versions; đọc API documentation đúng deployment target và kiểm behavior sau OS upgrade.

## 7. Forms, keyboard và nhập liệu

### 7.1. Keyboard type phải theo loại dữ liệu

Email, URL, number, phone, search và free text có keyboard affordances khác nhau. Android `inputType`/IME options và iOS `keyboardType`/textContentType không hoàn toàn tương đương; map theo intent, không chỉ map tên enum. Numeric keyboard có thể không có nút Done trên một số cấu hình; app cần cách dismiss rõ.

### 7.2. Focus order và Next/Done

Form nhiều field nên có focus order tự nhiên, Next chuyển tới field kế tiếp và Done/Submit khi phù hợp. Trên iOS, toolbar accessory có thể bổ sung nút cho numeric keyboard; Android có IME action labels. Không đặt Next nếu field kế tiếp bị ẩn hoặc validation chưa thể giải thích.

### 7.3. Keyboard avoidance

Khi keyboard mở, focused field và action liên quan phải còn nhìn thấy. Android adjust resize/pan/insets và Compose scroll behavior cần cấu hình theo window; iOS safe area/keyboard avoidance và scroll view cần test. Không tự đẩy toàn bộ màn hình lên bằng offset cố định.

### 7.4. Autofill và password managers

Dùng semantic hints/content types cho email, username, password, one-time code và address. Android Autofill Framework và iOS AutoFill/password managers có tích hợp hệ thống khác nhau. Không tự tắt paste hoặc chặn password manager chỉ để “bắt user gõ”; điều đó làm giảm accessibility và bảo mật.

### 7.5. Validation timing

Validation inline có thể chạy sau commit/blur/submit tùy field; tránh báo lỗi đỏ khi user chưa hoàn thành nhập. Giữ text và focus khi server trả validation error; không xóa form. Lỗi server cần gắn field/operation phù hợp, không giả là lỗi bàn phím.

### 7.6. Number, date và decimal input

Locale có decimal separator khác nhau; bàn phím số có thể cung cấp dấu phẩy hoặc dấu chấm. Parse theo locale/structured input và lưu giá trị chuẩn (ví dụ decimal type), render theo locale. Không parse chuỗi hiển thị như `1.234,50` bằng parser invariant rồi lưu sai số.

### 7.7. Paste, selection và text editing

Context menu paste/select-all, selection handles, dictation và hardware keyboard behavior có thể khác. Không override copy/paste toàn cục nếu không có yêu cầu privacy/security cụ thể; nếu nội dung nhạy cảm, giải thích và theo platform APIs. Test multiline text, emoji và combining marks.

### 7.8. Form state khi background

Nếu người dùng chuyển app trong lúc nhập, giữ draft theo lifecycle; không giả Activity/View luôn sống. Android process death và iOS app suspension/termination có thể xảy ra. Autosave bền theo domain state; khi quay lại, restore đúng account, tránh duplicate submission nếu request đã commit.

### 7.9. Submit và idempotency

Disable submit khi request đang pending có ích cho UX nhưng không thay backend idempotency. Nếu app bị kill sau server commit trước khi nhận response, lần mở lại phải reconcile bằng stable operation ID/receipt; không tạo duplicate report chỉ vì UI không thấy success.

### 7.10. Keyboard dismissal không nên là điều kiện để lưu

Người dùng có thể nhấn Save khi keyboard còn mở hoặc system Back để dismiss keyboard trước khi rời màn hình. Phân biệt Back đầu tiên đóng IME với Back tiếp theo rời editor theo system behavior; không pop route khi IME đang được hệ thống xử lý nếu đó không phải expected.

### 7.11. SwiftUI và Compose state ownership

Giữ input state trong state holder có lifecycle phù hợp; tránh biến text field thành controlled component bị parent reset mỗi keystroke. Với Compose, state hoisting có chủ đích; với SwiftUI, binding phải không ghi đè text đang composing. Test rapid typing, paste, selection, rotation/resize và process restoration.

### 7.12. Error copy và focus accessibility

Khi validation fail, thông báo cần gắn với field, screen reader có thể đọc và focus không bị mất. Không chỉ dùng màu đỏ hoặc toast biến mất nhanh. Với lỗi toàn form/server, đưa focus tới summary hoặc thông báo rõ, giữ nội dung đã nhập.

## 8. Typography, localization và content layout

### 8.1. Dynamic Type và font scaling

iOS Dynamic Type cho phép người dùng tăng cỡ chữ; Android font scale/accessibility settings cũng làm text lớn hơn. Layout phải reflow, scroll và cho phép controls mở rộng. Không đặt height cố định cho button/card chứa text; test mức font lớn nhất sản phẩm hỗ trợ.

### 8.2. Typography token không phải một font size pixel chung

Dùng semantic roles như display/title/body/caption/button và map sang platform typography. Android sp và iOS text styles/points có metrics khác; line height, weight, kerning và font fallback cần tuning. Cùng token semantics không có nghĩa cùng numeric value.

### 8.3. Nội dung dịch dài hơn

Tiếng Đức, Pháp hoặc một số ngôn ngữ khác có thể dài hơn tiếng Anh; tiếng Việt có dấu và line wrapping khác. Không đặt width cứng hoặc truncate label quan trọng. Dùng localization-ready layout, allow multiline và kiểm text expansion.

### 8.4. RTL và mixed-direction content

Arabic/Hebrew có layout direction RTL; icon điều hướng có thể cần mirror, nhưng logo/media/physical direction không phải lúc nào cũng mirror. Sử dụng semantic leading/trailing thay left/right, kiểm bidi text và mixed numbers/Latin. Không chỉ dịch string rồi giữ layout LTR.

### 8.5. Font fallback và glyph coverage

Thiết bị có thể dùng fallback fonts cho CJK, emoji hoặc scripts hiếm; line height và baseline thay đổi. Test font coverage, fallback và missing glyphs trên OS/device. Không đóng gói font tùy chỉnh nếu không có license/coverage/performance review.

### 8.6. Truncate và ellipsis

Tên báo cáo dài có thể ellipsis trong list nhưng full text phải truy cập được trong detail/accessibility. Không cắt code/ID hoặc nội dung quan trọng chỉ vì visual. Với multiline, kiểm maximum lines và expansion affordance.

### 8.7. Date, number và unit formatting

Dùng locale-aware formatters cho date/time, decimal, currency và units. Dữ liệu domain nên lưu giá trị chuẩn (UTC instant/decimal/unit) và format ở UI; không lưu chuỗi localized rồi parse lại như source. Calendar, first day of week, 12/24-hour preference cũng khác theo locale/platform settings.

### 8.8. Icon và symbol semantics

Một glyph có thể có ý nghĩa khác theo platform hoặc locale; icon trái/phải, share, edit, overflow, close và back cần accessible label. Dùng system symbol sets khi phù hợp nhưng không để glyph thay cho text ở hành động quan trọng. Không đảo icon chỉ vì RTL nếu biểu tượng mô tả vật thể không định hướng.

### 8.9. Dark mode và contrast

Semantic color roles nên map theo light/dark/high contrast, không chỉ đảo màu nền. Kiểm disabled, destructive, selected, focus và status text trong cả theme. Tránh dùng màu duy nhất để biểu đạt trạng thái; kết hợp label/icon/shape.

### 8.10. Haptics, motion và reduced settings

Tôn trọng system preferences về reduced motion, text size, contrast và haptics. Không tự chạy animation/auto-play khiến người dùng mất kiểm soát. Một thiết kế đa nền tảng nên dùng shared semantic motion intent nhưng triển khai theo platform capabilities.

## 9. Accessibility: cùng mức tiếp cận, pattern có thể khác

### 9.1. Semantics trước visual

Mỗi control cần role, label, value, hint và state phù hợp. Android contentDescription/semantics và iOS accessibilityLabel/Traits có mapping khác nhau. Một icon button không có label vẫn có thể nhìn rõ với người dùng bình thường nhưng screen reader không hiểu.

### 9.2. Focus order

Focus order phải theo thứ tự đọc và task. Android TalkBack và iOS VoiceOver có gesture/navigation model khác; grouping controls có thể hợp lý trên một nền tảng nhưng làm mất chi tiết trên nền tảng khác. Test bằng screen reader thật, không chỉ inspect accessibility tree.

### 9.3. Touch target và motor accessibility

Giữ target đủ lớn, khoảng cách hợp lý và không đòi gesture phức tạp làm đường duy nhất. Hỗ trợ switch access, voice control, keyboard navigation và alternative actions. Tránh time limits ngắn cho form/confirmation trừ khi có lý do an toàn.

### 9.4. Dynamic text không phá layout

Test font scale lớn, bold text, increased contrast, display zoom và orientation changes. Label có thể wrap; button cần grow hoặc chuyển layout. Không giảm font tự động xuống mức không đọc được để giữ một hàng.

### 9.5. Screen reader announcements

Loading, upload complete, permission denied, validation error và background sync state cần announcement phù hợp, không spam mỗi progress tick. Android live region/announcements và iOS accessibility notifications khác nhau. Announce nội dung cần thiết và giữ focus ổn định.

### 9.6. Color, contrast và non-color cues

Status pending/success/error không nên chỉ dùng màu xanh/vàng/đỏ. Dùng text/icon/shape và contrast đủ. Kiểm theme, color blindness simulations và system high-contrast preferences.

### 9.7. Reduced motion và animation

Animation không phải điều kiện để hiểu trạng thái. Cung cấp transition nhẹ/instant khi reduced motion; tránh flashing và zoom gây khó chịu. Kiểm platform settings được OS expose và API phù hợp.

### 9.8. Accessibility của modal và navigation

Modal phải đưa focus vào, giữ focus trong phạm vi cần thiết và trả focus khi đóng. Back/Close/escape phải có semantics; không làm screen reader focus biến mất vào view đã bị remove. Kiểm navigation stack restoration.

### 9.9. Caption, transcript và media

Video/audio cần captions/transcripts hoặc controls tương đương. Media picker/share sheet cần label rõ; thumbnail không thay description khi nội dung quan trọng. Không giả icon-only controls là accessible vì platform có tooltip.

### 9.10. Accessibility regression là regression sản phẩm

Khi đổi native component thành custom cross-platform widget, test lại semantics, focus, dynamic text, keyboard navigation, switch control và announcements. Không xem accessibility là phần QA cuối cùng hoặc chỉ test trên một OS.

## 10. Notifications, share sheet và system integrations

### 10.1. Notification là điểm vào ứng dụng, không chỉ banner

Push/local notification có thể mở deep link tới report, attachment hoặc task. Khi user tap, app phải xác minh session, account, tenant và permission hiện tại; notification payload không phải access token hoặc bằng chứng authorization. Nếu report đã bị xóa/thu hồi, hiển thị trạng thái phù hợp thay crash.

### 10.2. Android notification channels

Android channels cho phép người dùng cấu hình importance, sound, vibration và visibility theo nhóm thông báo. Channel behavior và creation policy cần tính từ đầu; tên/description phải dễ hiểu. Không tạo channel mới mỗi lần release để né user đã tắt channel cũ.

### 10.3. iOS authorization và notification categories

iOS yêu cầu authorization phù hợp trước khi gửi notifications; categories/actions cho phép người dùng phản hồi nhanh. Hỏi quyền sau khi giải thích giá trị, và xử lý provisional/denied/authorized states theo use case/API. Không coi badge count hay delivery là guaranteed.

### 10.4. Action buttons phải an toàn khi app không mở

Action “Đánh dấu hoàn tất”, “Lưu”, “Trả lời” có thể được xử lý từ notification extension/system action. Backend cần xác minh identity, ACL, idempotency và trạng thái hiện tại; nếu action cần dữ liệu mới hoặc session hết hạn, yêu cầu mở app/reauth. Không dựa vào cached client permission.

### 10.5. Notification grouping và badges

Android grouping và iOS thread identifiers/badges có semantics khác; số badge có thể stale hoặc được hệ thống/user điều chỉnh. App nên tính unread state từ nguồn dữ liệu đáng tin, cập nhật khi mở app và không coi badge là counter authoritative.

### 10.6. Share sheet nên dùng system integration

Android Sharesheet/Intent chooser và iOS UIActivityViewController/shareLink cho phép chọn app/đích chia sẻ theo hệ thống. Cung cấp content type, preview/title và file URI/temporary item đúng cách. Không tự liệt kê installed apps hoặc truy cập package inventory nếu không cần và không được phép.

### 10.7. Share có thể là data exfiltration path

Trước khi chia sẻ report, xác định người dùng có quyền export, loại dữ liệu được chia sẻ, redaction và file lifetime. Temporary files phải có URI permissions/sandbox scope phù hợp; không ghi nội dung nhạy cảm vào public cache. Backend ACL vẫn kiểm trước khi tải file.

### 10.8. Clipboard và copy/paste

Clipboard behavior/preview và privacy indicators khác nhau theo OS. Chỉ copy khi user chủ động; không đọc clipboard nền để “gợi ý” nếu không có lý do/consent. Với secret/OTP, tránh lưu lâu hoặc cung cấp clear behavior theo platform API. Paste phải chấp nhận Unicode và giữ selection đúng.

### 10.9. File picker và document provider

Android Storage Access Framework và iOS document picker/security-scoped URLs có grant/lifecycle khác nhau. App cần copy/import hoặc giữ bookmark/access scope theo API, không assume file URL tồn tại mãi. Test provider cloud, offline, file lớn, permission revoked và process death.

### 10.10. Biometric authentication

Android BiometricPrompt và iOS LocalAuthentication có policy, fallback và enrollment states khác nhau. Dùng biometric để mở khóa key/reauth theo thiết kế; không tự coi biometric success là backend authorization. Xử lý cancel, lockout, enrollment change, device credential fallback và app background.

### 10.11. Haptic, share và permission prompts cần tôn trọng privacy

Không đặt nội dung nhạy cảm vào notification preview trên lock screen mặc định nếu user/org policy không cho phép. Share preview cần redaction; permission prompt phải nói đúng dữ liệu dùng. Haptic chỉ là phản hồi phụ, không thay thông báo trạng thái accessible.

### 10.12. Test integration từ mọi app state

Tap notification khi app terminated/background/foreground, từ account khác, session hết hạn, report đã xóa, quyền bị thu hồi. Mở share sheet khi file chưa tải offline, đóng share flow giữa chừng, mở file provider sau reboot. Các flow này cần cùng business invariants trên Android và iOS.

## 11. Lifecycle, background work và state restoration

### 11.1. Lifecycle không giống nhau giữa hai hệ điều hành

Android Activity/Process lifecycle và iOS app/scene lifecycle có callbacks và scheduling semantics khác. App có thể bị pause, background, suspended, killed hoặc recreated. Không giả một màn hình, singleton hoặc timer sẽ luôn sống trong RAM.

### 11.2. UI state và durable domain state

UI state như expanded panel, selected tab hoặc cursor có thể được khôi phục tùy UX; draft/report content và pending business operations cần lưu bền. Tách ViewModel/SwiftUI state khỏi repository/database/outbox. Nếu app bị process death, data quan trọng vẫn tồn tại và có thể reconcile.

### 11.3. Android background execution

WorkManager phù hợp persistent deferrable work; foreground services chỉ dùng cho tác vụ cần user-visible ongoing work và theo restrictions; exact alarms có policy riêng. Không hứa worker chạy ngay đúng thời điểm. Chọn mechanism theo urgency, user visibility, constraints, OS version và battery.

### 11.4. iOS background execution

iOS có background tasks, background URLSession và một số modes có điều kiện. Hệ thống quyết định thời điểm/độ dài thực thi; app không được giả luôn có callback khi chuyển background. Durable outbox và server idempotency cần bảo vệ task nếu bị dừng.

### 11.5. Một abstraction không được che giấu semantics khác

Shared interface có thể là `scheduleUpload(operationId)`, nhưng Android adapter dùng WorkManager còn iOS adapter dùng background URLSession/BGTask phù hợp. API chung nên trả trạng thái queued/started/completed/deferred/failed, không hứa cùng timing hoặc exactly-once execution.

### 11.6. Autosave và pending state

Nếu user rời editor, autosave bền trước khi UI dismiss khi có thể. Một request timeout có thể đã được server commit; giữ stable operation ID và reconcile receipt khi app trở lại. Không xóa outbox chỉ vì OS dừng worker hoặc user đóng sheet.

### 11.7. Process death và restoration

Test app bị kill khi đang nhập, đang upload, đang mở picker, trong modal, ở notification route và khi account switch. Restore state theo user/session hiện tại; nếu data cũ không còn hợp lệ, giải thích và giữ bản nháp. Không restore transient permission grant đã hết hạn như thể còn quyền.

### 11.8. Scene/window lifecycle trên iPad

Một app có nhiều scenes có thể cùng tồn tại. State global chứa current report/account có thể khiến scene này hiển thị dữ liệu scene khác. Scope navigation, selection và editor state theo scene/account; repository/cache phải có ownership rõ.

### 11.9. App foreground return

Khi resume, refresh permission states, session validity, remote config và pending operations theo policy; tránh refetch mọi thứ làm giật UI. Nếu account đã đổi trong Settings/browser, revalidate before showing private content.

### 11.10. Network availability không phải một boolean đơn giản

Network reachable không đảm bảo backend/auth usable; captive portal, VPN, DNS, TLS, proxy và rate limit có thể fail. Hiển thị offline/pending theo kết quả request/receipt, không chỉ network monitor. Retry có backoff/jitter và idempotency; không retry vô hạn.

### 11.11. App update và migration

App có thể update khi local outbox/DB cũ còn tồn tại. Migration phải hỗ trợ schema cũ, interrupted transaction và background tasks đang pending. Không giả cài mới là đại diện user upgrade. Cross-platform releases có thể lệch version; backend phải hỗ trợ compatibility window.

### 11.12. User-visible status nhất quán

Android notification/progress và iOS Live Activities/notifications (nếu có và đủ điều kiện) là presentation options khác nhau. Nguồn trạng thái phải là business operation/receipt; không hiển thị “Hoàn tất” chỉ vì background task đã bắt đầu.

## 12. Kiến trúc đa nền tảng: chia sẻ domain, thích ứng presentation

### 12.1. Chia sẻ theo mức ổn định

Những phần thường phù hợp để dùng chung: domain entities, business rules, validation, API contracts, serialization, repository, sync/outbox, offline conflict rules, analytics schema và semantic design tokens. Những phần cần cân nhắc platform adapter: navigation/back dispatch, modal presentation, system bars, permissions, pickers, share sheets, keyboard/IME, haptics, notifications, background scheduling và accessibility semantics.

Đây là heuristic; có thể chia sẻ nhiều UI nếu framework hỗ trợ native semantics tốt, nhưng không ép những behavior có khác biệt hệ thống vào một abstraction quá mỏng.

### 12.2. Kiến trúc ports/adapters

~~~mermaid
flowchart TB
    UIA["Android UI / Compose"] --> A["Platform interaction adapters"]
    UII["iOS UI / SwiftUI / UIKit"] --> I["Platform interaction adapters"]
    A --> D["Shared domain + state"]
    I --> D
    D --> R["Repositories / offline outbox"]
    R --> API["Backend API + receipts"]
    A --> SYS_A["Android system APIs"]
    I --> SYS_I["Apple system APIs"]
~~~

Domain không cần biết sheet đang là Android modal bottom sheet hay iOS sheet; nó cần biết user đã xác nhận/cancel và dữ liệu đang ở trạng thái nào. Platform adapter chịu trách nhiệm trình bày, input, system callback và chuyển action về domain.

### 12.3. Shared UI không phải mục tiêu tự thân

Một framework có thể render cùng component trên hai OS, nhưng nếu custom navigation không tích hợp system Back, VoiceOver/TalkBack hoặc Dynamic Type, nhóm phải bổ sung nhiều code native. Đo **tổng chi phí**: implementation, testing, accessibility, release compatibility, debugging và support — không chỉ số dòng code dùng chung.

### 12.4. Flutter

Flutter cung cấp widget system riêng và platform adaptation options; Material/Cupertino widgets có thể tạo cảm giác phù hợp từng OS. Tuy nhiên widget Cupertino không tự bảo đảm mọi hành vi native như system navigation, permission flow, picker, keyboard, text input, accessibility hoặc background execution. Plugin/native platform channels vẫn cần test trên Android/iOS thật.

### 12.5. React Native

React Native dùng native views/components và JS/React state, nhưng behavior phụ thuộc component/library, navigation/runtime version và native modules. Navigation library có thể mô phỏng stack nhưng cần tích hợp Back gesture/predictive Back/interactive pop. Keyboard, modal, permissions và accessibility phải kiểm trên đúng versions.

### 12.6. Kotlin Multiplatform

Kotlin Multiplatform có thể chia sẻ domain/data/network logic trong khi UI native Compose/SwiftUI hoặc lựa chọn khác. Đây là cách giữ platform-native interaction mà chia sẻ business logic; đổi lại cần boundary rõ, serialization/coroutines interop và test behavior ở cả hai client.

### 12.7. Native đôi khi là lựa chọn tiết kiệm

Nếu sản phẩm phụ thuộc sâu vào camera, media editing, accessibility, complex navigation, background processing hoặc OS-specific workflows, hai UI native với domain shared có thể giảm workaround và regression. Không chọn framework theo xu hướng; chọn theo product risk, team skills, platform capabilities và maintenance horizon.

### 12.8. Đừng đặt OS checks rải rác trong domain

Không để business rule kiểu “nếu iOS thì cho submit, Android thì không”. Platform condition nên ở presentation/adapter khi semantics thật sự khác; business invariant giữ chung. Nếu một API không khả dụng trên OS version, adapter trả capability/status rõ để domain/UI chọn fallback.

### 12.9. Capability interface

~~~kotlin
interface AttachmentPicker {
    suspend fun pickImages(maxCount: Int): PickerResult
}

sealed interface PickerResult {
    data class Selected(val attachments: List<LocalAttachment>) : PickerResult
    data object Cancelled : PickerResult
    data object PermissionUnavailable : PickerResult
    data class Failed(val reason: PickerFailure) : PickerResult
}
~~~

Ví dụ Kotlin contract minh họa. Android adapter có thể dùng Photo Picker; iOS adapter dùng PhotosPicker/PHPicker; cả hai trả selected items/cancel/failure theo domain model. Không expose platform URI/URL tạm như thể chúng là permanent storage IDs; repository cần copy/persist với quyền/lifecycle đúng.

### 12.10. Platform capability matrix

~~~text
Capability                 Android adapter             iOS adapter
Back navigation            System Back + Up             Navigation stack + dismiss
Photo selection            Android Photo Picker         PhotosPicker / PHPicker
Share                      Sharesheet / Intent          UIActivityViewController
Background upload          WorkManager / URL APIs       background URLSession/tasks
Biometric                  BiometricPrompt               LocalAuthentication
Notifications              Channels + permission         Authorization + categories
Text input                  InputConnection / IME        UITextInput / marked text
Accessibility               TalkBack semantics           VoiceOver semantics
~~~

Đây là mapping khái quát, API và availability phụ thuộc OS version/target SDK. Adapter cần báo capability/status, không giả mọi platform có behavior đồng nhất.

### 12.11. Fallback phải là một phần thiết kế

Nếu iOS background scheduling không đảm bảo thời điểm hoặc Android user tắt notifications, app vẫn cần trạng thái pending trong UI. Nếu photo picker không hỗ trợ format/file, có thể fallback document picker hoặc thông báo lỗi có cách khắc phục. Fallback không được lặng lẽ giảm security hoặc mất dữ liệu.

### 12.12. Version compatibility

Mobile clients có thể ở nhiều versions cùng lúc. Backend API phải duy trì compatibility window; remote flags và feature negotiation cần default an toàn. Không giả Android/iOS release cùng ngày hoặc mọi user update ngay. API contract nên hỗ trợ client capability/version rõ.

## 13. Design system đa nền tảng và component adaptation

### 13.1. Semantic tokens thay pixel tokens

Định nghĩa color roles (surface, onSurface, primary, destructive, success), spacing scale, typography roles, radius/elevation và motion intent. Map token sang Material/Compose và iOS SwiftUI/UIKit styles. Không buộc tất cả platform dùng cùng shadow blur, radius hoặc line height nếu native rendering khác.

### 13.2. Brand consistency nằm ở hierarchy và meaning

Logo, brand color, tone of voice, illustration, content hierarchy và data visualization có thể dùng chung. Button shape, app bar, system sheet và native picker có thể khác. Đảm bảo semantic color contrast và state consistency.

### 13.3. Component spec phải ghi behavior

Một component spec không chỉ có default/pressed screenshot. Ghi role, focus, keyboard action, disabled/loading/error state, Back/dismiss, accessibility label/hint, dynamic type, RTL, reduced motion và responsive behavior. Nêu platform-specific variant được phép.

### 13.4. Button roles và destructive semantics

Primary, secondary, tertiary, text, destructive và cancel roles nên rõ. Platform có placement/style conventions khác; mapping token không đồng nghĩa vị trí cố định. Không dùng màu đỏ làm cue duy nhất; destructive action cần label cụ thể và confirmation phù hợp impact.

### 13.5. Form controls

Checkbox, switch, radio, segmented control, picker và date/time input có native affordances khác. Dùng control phù hợp semantics, không đổi switch thành checkbox chỉ để giống mockup. Label/hit area/focus/accessibility phải rõ; test keyboard and screen reader.

### 13.6. Lists, cards và selection

Android list row, iOS list/form row và custom card có spacing/divider/selection conventions khác. Giữ content density hợp lý, touch target và swipe actions thay thế. Không đặt nested buttons trong row mà cả row và button cùng xử lý tap không rõ.

### 13.7. Empty, loading, error và offline states

Shared state machine có thể chung: loading, content, empty, error, offline/stale, pending sync. Presentation khác theo platform nhưng action semantics giống: retry, edit offline, resolve conflict, refresh. Không chỉ hiển thị spinner vô hạn; cho biết trạng thái và dữ liệu có an toàn không.

### 13.8. Responsive/adaptive components

Trên compact width dùng bottom navigation/stack; trên expanded width có thể sidebar/list-detail. Không chỉ scale component; thay bố cục theo available space và preserve state. Test rotation, fold/unfold, resize, split-screen, iPad Stage Manager và external display nếu sản phẩm hỗ trợ.

### 13.9. Design tokens cần versioning

Khi token semantic đổi, component snapshots/visual tests có thể cần update; tránh đổi một token làm hỏng contrast hoặc hierarchy trên platform khác. Ghi token version/theme and platform overrides. Không dùng platform override để che bug layout chung.

### 13.10. Component ownership

Xác định ai duy trì shared component và ai chịu trách nhiệm adapter native. Nếu UI framework không hỗ trợ permission/keyboard behavior đủ tốt, dùng native bridge có contract. Tránh hai implementation khác nhau không có parity tests hoặc một shared component quá phức tạp với nhiều if/else theo OS.

### 13.11. Visual regression và functional regression

Screenshot tests phát hiện layout/color/spacing; interaction tests phát hiện Back, keyboard, focus, permission, sheet dismissal và lifecycle. Cần cả hai. Snapshot pass không chứng minh gesture hoặc accessibility đúng; functional pass không chứng minh text clipping/contrast tốt.

### 13.12. Decision record

~~~text
Feature/component:
Shared invariant/domain behavior:
Android convention/API and fallback:
iOS convention/API and fallback:
Cross-platform abstraction boundary:
Accessibility and lifecycle expectations:
Known OS/version limitations:
QA cases and release owner:
~~~

Mỗi khác biệt chủ ý nên được ghi trong decision record, để code review và QA không “sửa cho giống nhau” rồi vô tình phá platform convention.

## 14. Chiến lược kiểm thử trải nghiệm Android/iOS

### 14.1. Kiểm thử theo journey và invariant

Mỗi journey cần có expected business state và expected platform behavior. Ví dụ rời editor: Android system Back, app bar Up, iOS swipe-back và Close đều phải bảo toàn draft hoặc hỏi đúng lúc. Đừng chỉ test một nút bấm trong screenshot.

### 14.2. Unit tests cho domain behavior

Test save/discard, permission state mapping, pending/synced transitions, idempotency, account ownership, conflict resolution và navigation guard logic ở shared domain. Unit test không chứng minh native Back gesture, keyboard, system picker hoặc screen reader behavior.

### 14.3. Adapter tests

Kiểm từng adapter: Android Back dispatcher, permission request/result, Photo Picker URI grant, WorkManager scheduling result; iOS dismiss/interactive pop, authorization states, PhotosPicker selection, background URLSession/task callback. Mock hệ thống có ích nhưng vẫn cần device integration.

### 14.4. UI automation trên cả hai platform

Chạy task thực: tạo report, mở picker, chọn ảnh, nhập form, đóng keyboard, Back/Up/Swipe, xác nhận, share và quay lại. Kiểm state restoration, focus, keyboard avoidance và system bar insets. Test trên simulator/emulator lẫn physical devices theo risk.

### 14.5. Golden journey parity

Một bộ journey dùng chung có thể mô tả mục tiêu và invariant; platform-specific steps được tách. Ví dụ:

~~~text
Journey: Create and submit a report.
Shared invariant:
  - Draft is durable before leaving editor.
  - One business operation creates at most one report.
  - Permission denial never deletes draft.
Android:
  - System Back / app bar Up / Android Photo Picker.
iOS:
  - Interactive pop / Close / PhotosPicker.
Both:
  - Server receipt required before showing Synced.
~~~

### 14.6. Test device matrix

Chọn thiết bị theo supported OS, màn hình compact/expanded, RAM, notch/cutout, gesture/3-button navigation, font scale, keyboard, camera/photo formats và hardware capabilities. Không cần test mọi model; chọn risk-based representative devices và bổ sung theo telemetry/support.

### 14.7. OS version và API behavior

Android target SDK/device API và iOS deployment target/OS version có thể làm permission, system bars, background scheduling hoặc native components đổi. Matrix phải ghi app build, target SDK, OS build và device; test migration/permission behavior khi nâng target hoặc bỏ OS support.

### 14.8. Accessibility testing

Chạy TalkBack/VoiceOver, large text, high contrast, reduced motion, switch/voice control và keyboard navigation. Kiểm semantics, focus order, announcements, modal focus return và alternative gestures. Accessibility regression phải được xử lý như functional regression.

### 14.9. Visual tests và snapshot

Chụp state chính ở light/dark, compact/expanded, Dynamic Type/font scale, RTL và localized text expansion. Snapshot cần baseline theo platform/OS/font; không bắt pixel identical giữa Android và iOS. So semantic layout, clipping, contrast và hierarchy.

### 14.10. Network/lifecycle tests

Thử offline, slow network, timeout after server commit, app background, process death, permission revoked, account switch và server conflict. Kiểm outbox/draft/receipt; không chỉ kiểm spinner biến mất. Android/iOS có background scheduling khác nên expected timing không nhất thiết giống nhau.

### 14.11. Release candidate parity

Test bản release-like với signing/entitlements/config/feature flags đúng; debug build không đại diện cho minified release hoặc Store entitlement. Kiểm deep links, notifications, share/pickers và backend auth theo đúng package/bundle identity.

### 14.12. Test result phải ghi Actual

~~~text
Case ID / run ID:
Platform, app version/build, OS/device:
Entry point and navigation state:
Permission/IME/accessibility configuration:
Action and expected behavior:
Actual result and evidence:
Draft/operation/receipt state:
PASS / FAIL / NOT RUN / BLOCKED:
Owner, defect and retest:
~~~

Nếu chưa chạy trên thiết bị/OS thật, ghi NOT RUN hoặc BLOCKED. Không đánh PASS chỉ vì design spec mô tả đúng.

### 14.13. Cross-platform bug triage

Nếu chỉ một OS gặp lỗi, phân biệt shared domain defect với platform adapter defect. So cùng operation ID/backend response, account/permissions, app lifecycle, OS/API và user actions. Không vội thêm `if (iOS)` vào shared code trước khi xác định nguyên nhân.

### 14.14. Regression sau framework/plugin upgrade

Nâng Flutter/React Native/Kotlin Multiplatform/plugin/navigation/permission libraries có thể đổi native behavior. Chạy lại Back gestures, modal dismissal, keyboard, system picker, notification, accessibility, background work và process restoration; đọc breaking changes của đúng version.

## 15. Ma trận 80 ca kiểm thử platform experience X01–X80

**X01–X80 là kế hoạch kiểm thử độc lập, chưa được chạy.** Mỗi mã dùng fixture được reset, không cộng số liệu giữa các ca. Khi chạy thật, ghi app build, OS/device, entry point, permission/IME/accessibility state, expected, actual, evidence và status. `PASS` chỉ khi có actual; chưa chạy là `NOT RUN`; `N/A` cần lý do rõ.

### 15.1. X01–X10 — Navigation và Back behavior

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **X01** | Android system Back từ ReportDetail mở trong app stack. | Trở về đúng màn trước, giữ list state. |
| **X02** | Android Up từ deep link vào ReportDetail. | Đi tới parent destination đã định nghĩa. |
| **X03** | Android predictive Back khi rời nested route. | Preview/transition và final destination nhất quán. |
| **X04** | iOS interactive swipe-back từ detail. | Pop đúng destination, không xung đột gesture app. |
| **X05** | iOS Close trên modal editor có draft sạch. | Đóng modal theo policy. |
| **X06** | iOS swipe dismiss modal editor có thay đổi chưa lưu. | Guard/save/discard đúng như Close. |
| **X07** | Android Back khi IME đang mở. | Xử lý keyboard theo system behavior trước khi rời route nếu phù hợp. |
| **X08** | Deep link cold-start không có history. | Back/Up fallback đúng, không đưa user về màn không liên quan. |
| **X09** | Tab switch giữa List và Settings. | Preserve state theo UX, selected tab đúng. |
| **X10** | iPad split view Back từ detail pane. | Không đóng toàn app hoặc mất selection ngoài ý muốn. |

### 15.2. X11–X20 — App bars, system bars và responsive layout

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **X11** | Android edge-to-edge trên thiết bị có cutout. | Content/insets không che action. |
| **X12** | iOS safe area trên thiết bị có home indicator. | Controls không nằm dưới system gesture area. |
| **X13** | Android keyboard mở trong form cuối màn hình. | Focused field và submit action truy cập được. |
| **X14** | iOS keyboard mở trên form dài. | Scroll/keyboard avoidance giữ field hiện tại. |
| **X15** | Light/dark mode đổi khi app đang mở. | System bar icons/contrast còn đọc được. |
| **X16** | Android font scale tăng lớn. | Text wrap, controls grow, không clip. |
| **X17** | iOS Dynamic Type accessibility size. | Layout reflow và thao tác chính còn truy cập được. |
| **X18** | Android foldable chuyển compact→expanded. | State được giữ, layout chuyển phù hợp. |
| **X19** | iPad resize/split view. | Sidebar/detail reflow, draft không mất. |
| **X20** | RTL locale trên màn list/detail. | Leading/trailing và icon direction đúng ngữ nghĩa. |

### 15.3. X21–X30 — Dialog, sheet và destructive actions

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **X21** | Android AlertDialog xác nhận xóa report. | Đúng target, label rõ, cancel không xóa. |
| **X22** | iOS confirmationDialog destructive. | Role/destructive wording và cancel semantics rõ. |
| **X23** | Android modal bottom sheet đóng bằng system Back. | Dismiss/guard theo state. |
| **X24** | iOS sheet swipe down khi form dirty. | Không mất draft; guard hoặc autosave đúng. |
| **X25** | Tap outside sheet chứa filter tạm. | Commit/discard theo policy đã định nghĩa. |
| **X26** | Alert hiển thị khi Dynamic Type lớn. | Actions không bị khuất hoặc chồng. |
| **X27** | Modal mở khi screen reader bật. | Focus vào modal, background không gây đọc sai. |
| **X28** | Đóng modal bằng Escape/hardware keyboard. | Semantics tương đương close path. |
| **X29** | Hai modal lồng nhau trong editor. | Flow không tạo stack khó hiểu; có thể thay bằng destination. |
| **X30** | Snackbar Undo vs confirmation dialog cho reversible action. | Chọn pattern phù hợp, undo thực sự khôi phục. |

### 15.4. X31–X40 — Gestures, touch và feedback

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **X31** | Android edge Back cạnh carousel. | System gesture không bị app chiếm trái phép. |
| **X32** | iOS edge swipe cạnh custom drawer. | Interactive pop hoạt động khi navigation yêu cầu. |
| **X33** | Swipe-to-delete với TalkBack/VoiceOver. | Có alternative accessible action. |
| **X34** | Touch targets gần nhau trên màn nhỏ. | Không tap nhầm action cạnh nhau. |
| **X35** | Haptic khi selection. | Phản hồi hợp lý, tôn trọng system settings. |
| **X36** | Reduced Motion bật. | Transition giảm/tắt phù hợp, không mất thông tin. |
| **X37** | Drag-and-drop trên iPad/Android tablet. | Có preview/cancel và menu alternative. |
| **X38** | Pull-to-refresh trong nested scroll. | Chỉ refresh đúng vùng, không phá scroll gesture. |
| **X39** | Keyboard/mouse navigation focus. | Focus ring/order và activation đúng. |
| **X40** | Loading/disabled button khi submit. | Trạng thái rõ, không duplicate business effect. |

### 15.5. X41–X50 — Permissions và system pickers

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **X41** | Android user từ chối camera lần đầu. | Không crash; fallback hoặc giải thích rõ. |
| **X42** | Android one-time permission hết hiệu lực. | Recheck authorization trước lần dùng tiếp. |
| **X43** | Android approximate location được cấp. | UI không hiển thị độ chính xác giả. |
| **X44** | iOS Photos limited access. | Chỉ dùng items được phép, có flow chọn thêm. |
| **X45** | iOS location accuracy giảm. | App phản ánh scope/accuracy hiện tại. |
| **X46** | Android Photo Picker chọn một ảnh. | Không xin quyền thư viện rộng nếu không cần. |
| **X47** | iOS PhotosPicker chọn một ảnh. | File/asset access được xử lý theo grant lifecycle. |
| **X48** | User từ Settings revoke permission rồi quay lại app. | UI refresh state, không dùng cached granted. |
| **X49** | Notifications denied trên iOS/Android. | In-app status vẫn hoạt động, không loop prompt. |
| **X50** | Permission granted nhưng backend ACL từ chối report. | App hiển thị access denied; không nhầm system permission. |

### 15.6. X51–X60 — Forms, keyboard và accessibility

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **X51** | Email field dùng keyboard/autofill phù hợp. | Input hints đúng, password manager hoạt động. |
| **X52** | Numeric keyboard không có Done key. | Có cách dismiss/submit rõ ràng. |
| **X53** | Validation fail từ backend. | Nội dung giữ nguyên, focus/error announcement đúng. |
| **X54** | Dictation/paste nhập text nhiều dòng. | Không phụ thuộc physical key events. |
| **X55** | TalkBack điều hướng icon-only action. | Accessible label/role/state có đủ. |
| **X56** | VoiceOver đóng modal. | Focus trở lại vị trí hợp lý. |
| **X57** | Switch Control thực hiện swipe-only action. | Có alternative action. |
| **X58** | Bold Text/high contrast settings. | Text/state còn rõ, không chỉ dựa màu. |
| **X59** | RTL + mixed Latin/numbers trong field. | Cursor, alignment và display order đúng. |
| **X60** | Form app background/process death. | Draft restore đúng account và không duplicate submit. |

### 15.7. X61–X70 — Notifications, sharing và lifecycle

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **X61** | Android channel bị user tắt. | App không tạo channel mới để bypass preference. |
| **X62** | iOS notification permission denied. | In-app task status vẫn truy cập được. |
| **X63** | Tap notification từ terminated app. | Deep link, auth và Back destination đúng. |
| **X64** | Tap notification của report đã revoke quyền. | Backend recheck; không lộ nội dung. |
| **X65** | Share sheet export report. | Chỉ export nếu ACL cho phép, file grant đúng scope. |
| **X66** | Document provider file offline/temporary. | App xử lý access scope/copy/persist an toàn. |
| **X67** | App background khi upload. | Pending state durable, receipt reconcile. |
| **X68** | Android WorkManager bị defer. | UI báo pending, không hứa thời gian cố định. |
| **X69** | iOS background task không được schedule ngay. | Durable outbox và user retry/fallback. |
| **X70** | iPad hai scenes với hai reports khác nhau. | State không rò giữa scenes/accounts. |

### 15.8. X71–X80 — Cross-platform architecture và release parity

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **X71** | Shared domain xử lý Save/Discard trên cả hai OS. | Business invariant giống nhau. |
| **X72** | Android adapter dùng Photo Picker, iOS dùng PhotosPicker. | Cùng result contract, lifecycle-safe attachments. |
| **X73** | Framework navigation library upgrade. | Back/predictive Back/swipe-back regression suite pass. |
| **X74** | Native permission plugin đổi version. | Granted/denied/revoked flows vẫn đúng. |
| **X75** | Server commit nhưng mobile response timeout. | Stable operation ID, one business effect. |
| **X76** | Android/iOS client versions lệch nhau. | API compatibility và feature fallback đúng. |
| **X77** | Shared component thay native button. | Accessibility/focus/keyboard parity được kiểm. |
| **X78** | Release build với signing/entitlement thật. | Deep links, share, permissions đúng identity. |
| **X79** | App update khi local draft/outbox còn tồn tại. | Migration giữ draft/operation state. |
| **X80** | Test plan có expected nhưng chưa có device Actual. | Status NOT RUN, không báo PASS. |

### 15.9. Mẫu Actual record cho X06

~~~text
Case: X06
Platform/build/OS/device:
Entry point: editor opened from ReportDetail
Precondition: unsaved change exists
Action: swipe down to dismiss the iOS sheet
Expected: same guard/autosave policy as Close button
Actual: [fill after device run]
Draft persisted?:
Status: PASS / FAIL / NOT RUN
Evidence and defect owner:
~~~

### 15.10. Phân loại expected differences

Một test có thể xác nhận Android và iOS có UI khác nhau nhưng cùng semantics. Ví dụ Android AlertDialog và iOS confirmationDialog khác style/placement nhưng cùng xác nhận đúng report ID và cùng giữ draft khi Cancel. Đánh giá parity theo **user outcome, state transition và accessibility**, không so từng pixel.

## 16. Bài thực hành FieldNotes A–M

### 16.1. Fixture chung

FieldNotes có hai app clients Android và iOS, cùng backend report service. Người dùng có thể tạo report, lưu nháp, đính ảnh, submit, chia sẻ và nhận notifications. Các dữ liệu dưới đây là **giả lập**; mỗi phần A–M là một bài toán độc lập, reset state theo phần, không cộng dồn counts hoặc operation IDs. Mục tiêu là đề xuất UX/platform behavior và invariants, không cần truy cập tài khoản/thiết bị thật.

### 16.2. Phần A — Back và Up từ deep link

Người dùng tap notification mở `R-101` khi app đang terminated. Android tạo task mới, iOS mở navigation destination. Người dùng muốn quay về danh sách báo cáo. Hãy xác định Back/Up behavior trên Android và Back/Close behavior trên iOS; trường hợp app được mở từ một app khác cần được xét ra sao? Viết invariant để không đưa user tới một màn hình giả định chưa tồn tại trong history.

### 16.3. Phần B — Editor có thay đổi chưa lưu

Một report có 3 field; người dùng sửa 2 field và đính ảnh nhưng chưa submit. Trên Android họ bấm system Back; trên iOS họ swipe-back. Thiết kế guard/autosave policy để cả hai flow không mất dữ liệu. Nêu trường hợp Cancel, Discard và Save; vì sao chỉ chặn nút Close là chưa đủ?

### 16.4. Phần C — Chọn ảnh và quyền truy cập

User chỉ muốn đính một ảnh từ thư viện. Android/iOS có photo picker system. Một thiết kế yêu cầu quyền đọc toàn bộ thư viện ngay khi mở app. Hãy đề xuất flow thích hợp, xử lý Cancel/permission denied/limited access và đảm bảo attachment vẫn có thể upload sau khi app restart.

### 16.5. Phần D — Xác nhận xóa report

Android dùng AlertDialog, iOS dùng confirmationDialog/action sheet. Một report có tên `Báo cáo hiện trường 08`; user có thể nhầm với report khác. Đề xuất title/message/action labels, destructive role, Cancel behavior và backend authorization. Không cần làm hai dialog giống pixel.

### 16.6. Phần E — Form và bàn phím

Form có email, số lượng và ghi chú dài. Trên Android numeric keyboard không có Done; trên iOS keyboard che nút Submit; user nhập bằng dictation/paste. Hãy thiết kế focus order, Next/Done, keyboard avoidance, validation timing và error focus.

### 16.7. Phần F — Notification và quyền

Một task upload có thể mất vài phút. Android user tắt notification channel; iOS user từ chối notifications. Hãy thiết kế cách hiển thị tiến độ/pending state trong app, notification behavior khi được phép và cách tránh coi notification delivery là nguồn trạng thái authoritative.

### 16.8. Phần G — Share sheet và privacy

User muốn chia sẻ report cho đồng nghiệp. Android dùng Sharesheet, iOS dùng share sheet. Report có trường nội bộ không được export cho role hiện tại. Đề xuất permission check, redaction, temporary file scope và behavior khi user cancel share.

### 16.9. Phần H — Tablet và split view

Trên iPad, user mở list/detail song song; Android tablet/foldable chuyển từ compact sang expanded. Khi resize, editor đang có draft. Thiết kế layout/state restoration, Back behavior và scope của selected report để không hiển thị chéo giữa hai scenes/accounts.

### 16.10. Phần I — Accessibility

Một row có icon-only Edit, swipe-to-delete và status màu xanh/đỏ. Người dùng bật VoiceOver/TalkBack, tăng text size và dùng Switch Control. Hãy bổ sung semantics, alternative actions, non-color status và focus order; nêu phần nào phải test riêng từng OS.

### 16.11. Phần J — Background sync

User submit report rồi chuyển app background. Android WorkManager có thể defer; iOS background task không chạy ngay. Server có thể đã commit nhưng response mất. Thiết kế shared state model, platform adapters, stable operation ID và UI status để không báo sai hoặc tạo duplicate report.

### 16.12. Phần K — Permission bị thu hồi

User cấp camera/photo permission, sau đó vào Settings thu hồi. App trở lại foreground đang ở màn đính ảnh. Hãy xác định state refresh, fallback, message và cách tiếp tục chỉnh sửa report mà không crash hoặc xóa attachment đã được lưu.

### 16.13. Phần L — Framework đa nền tảng

Nhóm dùng Flutter hoặc React Native để chia sẻ UI. Một navigation library xử lý Back trên Android nhưng iOS edge-swipe không hoạt động; một permission plugin chỉ test trên simulator. Hãy xác định ranh giới shared/native, test cần thêm và tiêu chí quyết định giữ plugin, viết adapter native hay thay component.

### 16.14. Phần M — Quyết định thiết kế cuối

Một design review có yêu cầu “hai app phải giống nhau hoàn toàn”. Nêu 5 phần nên giữ invariant/chia sẻ và 5 phần có thể khác theo platform. Viết decision record ngắn cho một component (ví dụ report editor hoặc photo picker) gồm behavior Android, behavior iOS, fallback, accessibility và QA cases.

## 17. Đáp án tự đối chiếu A–M

### 17.1. Đáp án A — Back destination theo entry point

Android system Back tuân theo task/back stack; Up là điều hướng tới parent do app định nghĩa. Khi notification mở task mới, app có thể xây back stack hợp lý hoặc đưa về list parent theo navigation design; không giả định một màn trước đó đã tồn tại. iOS navigation stack/Close nên đưa user về list hoặc dismiss flow đúng entry point. Nếu app được mở từ app khác, cần xác định universal/app link return semantics và không hijack hệ thống. Invariant: **Back/Up luôn đưa tới một destination hợp lệ; không làm mất draft hoặc bypass authorization**.

### 17.2. Đáp án B — Guard phải áp dụng cho mọi đường rời

Tốt nhất autosave durable từng thay đổi hoặc theo checkpoint; khi user rời, nếu có dữ liệu chưa commit, hiển thị lựa chọn rõ: Tiếp tục chỉnh sửa, Lưu nháp, Bỏ thay đổi. Cancel giữ nguyên editor; Discard chỉ xóa thay đổi chưa lưu theo đúng policy; Save commit draft trước khi pop. Android system Back, Up, iOS interactive swipe, Close, modal swipe-down và keyboard Back đều phải gọi cùng guard. Chỉ chặn Close bỏ sót gesture/system paths.

### 17.3. Đáp án C — Picker theo nguyên tắc least privilege

Mở system photo picker khi user bấm Đính ảnh; không xin quyền thư viện toàn phần ngay launch nếu chỉ cần chọn một file. Cancel không đổi report; denied/limited cần message và fallback phù hợp. Sau khi chọn, app phải copy/persist file hoặc giữ access grant/bookmark theo API để upload sau restart; không lưu một temporary URI/URL rồi giả tồn tại mãi. Backend vẫn kiểm quyền submit report.

### 17.4. Đáp án D — Dialog khác hình nhưng cùng semantics

Title: “Xóa Báo cáo hiện trường 08?”; message nêu hậu quả (ví dụ không thể khôi phục nếu hard-delete). Action destructive “Xóa báo cáo”, action safe “Giữ báo cáo”/Cancel. Android AlertDialog và iOS confirmationDialog/action sheet có placement/style khác; role destructive cần được gán đúng. Cancel không gọi API. Khi user chọn xóa, backend kiểm owner/role và report ID; UI confirmation không phải authorization.

### 17.5. Đáp án E — Keyboard và focus

Đặt email keyboard/content type phù hợp, number input cho số lượng, multiline cho ghi chú. Android numeric keyboard cần explicit Done/Next action hoặc nút submit visible; iOS scroll/keyboard avoidance phải đưa Submit vào vùng thấy được. Next đi tới field tiếp; validation sau commit/blur/submit theo rule, không báo lỗi khi user đang gõ. Dictation/paste phải được xử lý như input đầy đủ; server error gắn field, giữ text và focus/announcement.

### 17.6. Đáp án F — Notification là phụ trợ

In-app task status lấy từ local operation state và verified server receipt; user tắt notification thì app vẫn hiển thị pending/completed khi mở. Android channel/user preference được tôn trọng; iOS denied authorization không loop prompt. Khi permission được cấp, notification có thể báo tiến độ/kết quả nhưng payload không chứa dữ liệu nhạy cảm; delivery/badge không phải source of truth.

### 17.7. Đáp án G — Share cần authorization và scope

Kiểm role/export permission ở backend trước khi tạo export; chỉ đưa fields được phép, redaction theo policy. Tạo temporary file với URI grant/temporary item access đúng platform; không public cache hoặc file path đoán được. User Cancel không đổi report hoặc đánh dấu shared; sau share callback cần phân biệt completed/cancelled/unknown. Backend audit/export record theo nghiệp vụ nếu cần.

### 17.8. Đáp án H — Layout adaptive, state theo scene

Khi compact, list/detail dùng stack; khi expanded, sidebar/list-detail có thể hiển thị đồng thời. Giữ selected report, draft và scroll state qua resize; scope theo scene/account. Android fold/unfold và iPad split/Stage Manager cần test. Back từ detail chỉ đổi pane/selection theo navigation model; không đóng toàn app hoặc dùng singleton global làm rò report giữa scenes.

### 17.9. Đáp án I — Accessibility là một phần flow

Gán label/role/value/state cho Edit; cung cấp menu/action thay swipe-to-delete; status dùng text/icon ngoài màu. Dynamic text cho phép row grow/wrap, không clip. TalkBack và VoiceOver cần test focus order/announcement riêng; Switch Control cần actions truy cập được không phụ thuộc gesture. Không assume semantics mapping tự động giống nhau giữa Android và iOS.

### 17.10. Đáp án J — Shared operation, platform scheduler

Domain lưu durable pending operation với stable ID. Android adapter có thể enqueue WorkManager; iOS adapter dùng background URLSession/task phù hợp. Không hứa thời điểm worker chạy giống nhau. Nếu server commit nhưng response mất, client reconcile cùng operation ID/receipt; UI ở unknown/pending cho tới verified receipt. Server idempotency bảo đảm một logical report effect dù có retry.

### 17.11. Đáp án K — Recheck và giữ dữ liệu

Khi foreground, refresh permission status từ OS; nếu revoked, disable capture action và đưa fallback picker/manual attach. Không xóa attachment đã copy/persist và không xóa report draft. Message nêu quyền nào thiếu và tại sao; nếu cần Settings, cho link/hướng dẫn, không tự giả đã được bật. Khi user cấp lại, refresh state và tiếp tục flow.

### 17.12. Đáp án L — Plugin cần đánh giá theo behavior

Shared UI/domain có thể giữ; navigation adapter và permission/picker bridge cần platform-specific implementation nếu plugin không tích hợp system gestures/permission states. Thêm device tests cho Android predictive Back và iOS interactive pop; permission denied/revoked, Settings return, accessibility và release builds. Giữ plugin nếu có API/maintainer/version support và tests pass; viết native adapter khi chỉ thiếu một capability có boundary rõ; thay component/library khi kiến trúc liên tục phá platform convention hoặc maintenance cost quá cao.

### 17.13. Đáp án M — Invariant và khác biệt có chủ đích

**Nên giữ chung:** domain data/report IDs; validation/business rules; save/submit/receipt semantics; auth/ACL; offline outbox/idempotency; localization content semantics. **Có thể thích ứng:** Back/Up/navigation stack; app bars/tab/sheets/dialogs; permission prompts/system pickers; keyboard/IME/haptics; notification/background scheduling; typography/insets/accessibility adapters.

Ví dụ decision record:

~~~text
Component: Report attachment picker
Shared invariant: only selected, authorized files attach to report;
                  attachment remains available after app restart.
Android: launch Android Photo Picker; persist/copy selected content.
iOS: launch PhotosPicker/PHPicker; persist/copy selected content.
Fallback: document picker/manual file selection where supported.
Accessibility: descriptive button label, focus return, screen reader status.
QA: X46, X47, X66, X72; denied/cancel/process-death cases.
~~~

### 17.14. Rubric tự chấm

| Tiêu chí | Đạt khi |
| --- | --- |
| Product invariant | Nêu rõ dữ liệu/authorization/save semantics dùng chung |
| Platform convention | Back/Up, modal, permission và system UI đúng OS |
| Lifecycle | Draft/outbox/restoration không mất dữ liệu |
| Accessibility | Screen reader, keyboard, target size và alternatives |
| Architecture | Shared domain, adapter boundary và fallback rõ |
| QA | Journey tests, device/OS matrix và actual evidence |

Không đạt nếu giải pháp chỉ là “dùng một UI cho cả hai” hoặc “làm native hoàn toàn” mà không giải thích invariants, boundary, test và maintenance cost.

## 18. Runbooks xử lý khác biệt trải nghiệm theo nền tảng

### 18.1. Runbook A — Android Back hoạt động khác thiết kế

~~~text
1. Record exact Android version, target SDK, navigation mode and entry point.
2. Identify whether event is system Back, app bar Up, IME dismissal or modal dismissal.
3. Inspect task/back stack and nested navigation state.
4. Check predictive Back integration and custom Back handlers.
5. Verify draft/operation guard before leaving editor.
6. Reproduce from app launch, notification and deep link.
7. Add regression cases for gesture and 3-button navigation.
~~~

Không gắn tất cả Back events vào một callback “go home”; phân biệt Up và Back theo entry point.

### 18.2. Runbook B — iOS swipe-back không hoạt động

Kiểm NavigationStack/UINavigationController, modal vs push presentation, custom edge gestures, gesture recognizers và interactive pop configuration. Reproduce trên thiết bị thật với nested scroll/carousel. Đảm bảo không chặn edge swipe nếu không có lý do; thêm nút Close/Back thay thế có semantics và giữ draft.

### 18.3. Runbook C — Modal đóng làm mất dữ liệu

Liệt kê tất cả dismissal paths: close button, swipe down, tap outside, Back, Escape, app background và process death. Xác định autosave/durable state; đưa tất cả về cùng domain guard. Test dirty/clean, offline, server conflict và repeated dismiss; không chỉ sửa callback của nút X.

### 18.4. Runbook D — Keyboard che form hoặc nút submit

Capture OS/device/window size, keyboard type, focus/selection và insets. Android kiểm adjust resize/insets/Compose scroll; iOS kiểm safe area/keyboard avoidance/scroll. Thử Dynamic Type/font scale, landscape, external keyboard và numeric keyboard thiếu Done. Tránh fixed offset; đảm bảo field/action visible và draft còn nguyên.

### 18.5. Runbook E — Permission flow khác nhau hoặc user bị block

Kiểm OS/API/target SDK, current authorization state, one-time/limited/approximate scope và Settings return. Đảm bảo prompt chỉ xuất hiện lúc cần, rationale khớp purpose, denied có fallback, revoked được refresh. Dùng system picker nếu chỉ cần user-selected asset; backend ACL vẫn kiểm độc lập.

### 18.6. Runbook F — System bar/insets hoặc layout bị che

Kiểm edge-to-edge, status/navigation bar, cutout, home indicator, gesture area, keyboard và nested insets consumption. Dùng API safe drawing/window insets; tránh hardcoded offsets hoặc double padding. Test light/dark, rotation, split screen, fold/unfold và system bar contrast.

### 18.7. Runbook G — Sheet/dialog behavior không giống nhau

Đầu tiên ghi mục tiêu và dismissal/commit semantics, không so screenshot. Kiểm action roles/order, outside tap, swipe dismiss, system Back, focus trapping/return, Dynamic Type và accessibility. Chọn native pattern phù hợp từng OS; giữ cùng outcome, data safety và wording.

### 18.8. Runbook H — Accessibility regression sau khi dùng shared widget

So native control với shared/custom component trên TalkBack/VoiceOver, switch control, keyboard navigation, large text, high contrast và reduced motion. Kiểm role/label/value/state, focus order, announcements, target size và alternative gesture. Nếu framework không expose semantics đủ, dùng platform adapter/native component.

### 18.9. Runbook I — Share/export sai quyền

Xác minh report ID, actor/tenant, export entitlement và backend ACL trước khi tạo file. Kiểm redaction, temp file lifetime, URI/security-scoped access và share callback. Nếu user cancel, không ghi shared state. Nếu data đã lộ, xử lý theo security incident policy, không chỉ sửa preview.

### 18.10. Runbook J — Notification mở sai màn hoặc sai account

Kiểm payload schema, deep link parser, selected account/session, current ACL và route restoration. Không tin report ID trong payload như authorization. Test cold/warm/foreground, expired session, account switch, deleted report và permission revoke. Notification channel/category preferences phải được tôn trọng.

### 18.11. Runbook K — Background task không chạy đúng lúc

Phân biệt scheduler defer với data loss. Android WorkManager constraints/Doze và iOS background budget/URLSession có behavior khác. Kiểm durable outbox, last attempt, stable operation ID, receipt và retry policy; UI báo pending. Không yêu cầu chạy đúng giây hoặc retry vô hạn.

### 18.12. Runbook L — State bị reset khi resize/rotate/scene switch

Kiểm state ownership: local view, navigation, ViewModel/ObservableObject, repository và scene/account scope. Test compact↔expanded, rotation, iPad multi-window, process death và session change. Lưu durable draft, restore route theo current account; tránh singleton global làm chéo data.

### 18.13. Runbook M — Cross-platform plugin không tuân convention

Ghi plugin/framework version, platform API, known limitations và repro. Kiểm native bridge events, system gesture, permissions, keyboard, accessibility và release build. Nếu defect nằm ở adapter, viết native adapter có contract; nếu plugin có fix version được duy trì, upgrade có regression tests; nếu custom abstraction phá platform ở nhiều điểm, cân nhắc thay component.

### 18.14. Runbook N — Android/iOS có kết quả nghiệp vụ khác nhau

So cùng user/tenant, API request/response, operation ID, backend receipt, permissions và feature flags. Xác định lỗi ở domain/shared logic hay platform adapter. Không giải quyết bằng if/else UI trước khi tìm nguồn khác biệt. Test cùng fixture và ensure backend authorization/invariants thống nhất.

### 18.15. Runbook O — Release candidate chỉ lỗi một OS

Ghi exact build/signing/entitlements/target SDK/OS; kiểm plugin versions, manifest/Info.plist, capability declarations, system APIs và min OS fallback. Test release-like artifact và device thật. Debug/simulator pass không chứng minh store build đúng.

### 18.16. Runbook P — Đóng issue và cập nhật design system

~~~text
Issue and affected platform/build/OS:
User journey and expected shared invariant:
Observed platform-specific behavior:
Root cause: domain / adapter / OS / backend / configuration:
Fix and fallback on each platform:
Accessibility and lifecycle regression evidence:
Cases added to X01-X80 or new case IDs:
Design decision/token/component update:
Owner, release version and remaining limitations:
~~~

Một issue chỉ đóng khi hành vi mong muốn được xác minh trên từng platform, dữ liệu/permission an toàn, accessibility không regression và khác biệt có chủ đích được ghi lại.

## 19. Checklist nghiệm thu trải nghiệm đa nền tảng

### 19.1. Product invariants

- [ ] Domain model, account/tenant ownership và authorization giống nhau.
- [ ] Save, submit, discard, cancel và delete semantics được định nghĩa.
- [ ] Offline draft/outbox/receipt không phụ thuộc UI framework.
- [ ] Retry/idempotency không tạo duplicate business effects.
- [ ] Feature flags và API compatibility có default an toàn.
- [ ] Các platform-specific differences có lý do và owner.

### 19.2. Navigation và system UI

- [ ] Android system Back và app bar Up được phân biệt.
- [ ] Predictive Back và navigation library integration được kiểm.
- [ ] iOS interactive pop, Close và modal dismiss được kiểm.
- [ ] Deep links/notifications có Back destination hợp lệ.
- [ ] Tabs preserve state theo UX.
- [ ] Edge-to-edge, safe area, cutout và system bars không che content.
- [ ] Keyboard/insets được xử lý theo API, không hardcode offsets.
- [ ] Tablet/foldable/split view/resize giữ state.

### 19.3. Controls, gestures và dialogs

- [ ] Alert/dialog/sheet phù hợp mức độ quyết định.
- [ ] Destructive action có label rõ, đúng đối tượng và backend authorization.
- [ ] Mọi dismissal paths đều xử lý dirty draft.
- [ ] System edge gestures không bị app custom gesture chiếm.
- [ ] Swipe/drag có alternative accessible actions.
- [ ] Touch targets đủ lớn và không chồng lấn.
- [ ] Haptic/motion tôn trọng system preferences.
- [ ] Focus/selection/loading/disabled states rõ ràng.

### 19.4. Permissions và integrations

- [ ] Permission chỉ được xin lúc cần và đúng scope.
- [ ] Denied/limited/revoked/Settings return có fallback.
- [ ] Android Photo Picker/iOS PhotosPicker được dùng khi phù hợp.
- [ ] Notification permission/channel/category được tôn trọng.
- [ ] Share sheet/export kiểm ACL, redaction và file lifetime.
- [ ] Document provider URI/bookmark/security scope được giữ đúng.
- [ ] Biometric không thay backend authorization.
- [ ] System picker/notification/deep link không bypass account scope.

### 19.5. Forms, typography và accessibility

- [ ] Keyboard type/content hints phù hợp field.
- [ ] Next/Done/Submit/focus order hoạt động.
- [ ] Validation không phá IME/paste/dictation.
- [ ] Dynamic Type/font scale và text expansion không clip.
- [ ] RTL, mixed-direction, date/number formatting được kiểm.
- [ ] TalkBack/VoiceOver labels, roles, focus và announcements đúng.
- [ ] Switch/voice/keyboard controls có alternative actions.
- [ ] Reduced motion/high contrast/large text được test.

### 19.6. Lifecycle/background

- [ ] UI state tách khỏi durable domain state.
- [ ] Android WorkManager/foreground service dùng đúng mục đích.
- [ ] iOS background tasks/URLSession có fallback.
- [ ] App process death/restoration giữ draft và operation state.
- [ ] Account/scene changes không hiển thị chéo dữ liệu.
- [ ] Network timeout sau server commit được reconcile.
- [ ] App update/migration giữ local data và pending work.
- [ ] UI status dựa receipt, không chỉ scheduler callback.

### 19.7. Architecture và design system

- [ ] Shared domain/business logic không phụ thuộc OS UI.
- [ ] Native adapters có interface/result contract rõ.
- [ ] Flutter/React Native/KMP plugin versions và limitations được ghi.
- [ ] Design tokens semantic, không ép pixel parity.
- [ ] Component specs có behavior/accessibility/lifecycle states.
- [ ] Platform variants có decision record.
- [ ] Fallback không làm giảm security hoặc mất dữ liệu.
- [ ] Shared components có ownership và regression tests.

### 19.8. QA và release

- [ ] X01–X80 có expected riêng; chưa chạy đánh NOT RUN.
- [ ] Android/iOS device/OS/API matrix theo supported range.
- [ ] Physical device tests cho gestures, picker, IME và accessibility.
- [ ] Release-like builds có signing/entitlements/config đúng.
- [ ] Visual snapshots và functional interaction tests đều có.
- [ ] Backend API compatibility và cross-platform receipts được kiểm.
- [ ] Plugin/framework upgrade có regression suite.
- [ ] Actual evidence, owner, defect và retest được lưu.

### 19.9. Mẫu design decision record

~~~text
Feature:
User goal and shared business invariant:
Android interaction/API:
iOS interaction/API:
Shared code and platform adapter boundary:
Permission/privacy/accessibility:
Lifecycle/offline/failure behavior:
Fallback and supported OS range:
QA cases and evidence:
Decision owner/review date:
~~~

### 19.10. Mười câu hỏi trước khi phát hành

1. Người dùng có hoàn thành cùng nhiệm vụ mà không cần học lại OS convention không?
2. Back/Up/swipe/Close có đưa tới đúng destination và giữ draft không?
3. Permission denial/revocation có đường đi tiếp an toàn không?
4. Keyboard, IME, Dynamic Type và accessibility có hoạt động trên thiết bị thật không?
5. Sheet/dialog có dismissal semantics rõ trên cả hai platform không?
6. Notifications/share/deep links có kiểm authorization không?
7. Background work và process death có bảo toàn pending operations không?
8. Shared UI có thực sự giảm tổng chi phí hay chỉ chuyển trách nhiệm sang native adapters?
9. Release builds/plugins có được test đúng OS/device versions không?
10. Khác biệt chủ ý có được ghi rõ để QA và support không coi là defect không?

## 20. Tài liệu tham khảo, decision tree và kết luận

### 20.1. Android design và system behavior

- [Material Design 3](https://m3.material.io/): foundations, components, navigation, dialogs, sheets, typography và adaptive design.
- [Android Developers — Predictive Back](https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture): system Back gesture và integration.
- [Android Developers — Window insets](https://developer.android.com/develop/ui/views/layout/edge-to-edge): edge-to-edge, system bars và insets.
- [Android Developers — Runtime permissions](https://developer.android.com/training/permissions/requesting): permission request/rationale và handling.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh/video theo system picker.
- [Android Developers — Notifications](https://developer.android.com/develop/ui/views/notifications): channels, permission và notification UX.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent deferrable background work.
- [Android Developers — Accessibility](https://developer.android.com/guide/topics/ui/accessibility): semantics, labels và assistive technologies.

### 20.2. Apple Human Interface Guidelines và APIs

- [Apple Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/): navigation, presentation, controls, accessibility, layout và platform conventions.
- [Apple Developer — NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack): SwiftUI navigation state/path.
- [Apple Developer — UINavigationController](https://developer.apple.com/documentation/uikit/uinavigationcontroller): navigation stack và interactive transitions.
- [Apple Developer — Sheets](https://developer.apple.com/design/human-interface-guidelines/sheets): sheet presentation and dismissal.
- [Apple Developer — PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker): user-selected photo/video access.
- [Apple Developer — UserNotifications](https://developer.apple.com/documentation/usernotifications): notification authorization, content và actions.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): background task scheduling/constraints.
- [Apple Developer — Accessibility](https://developer.apple.com/accessibility/): VoiceOver, Dynamic Type và accessibility APIs.

### 20.3. Framework đa nền tảng

- [Flutter — Adaptive and responsive design](https://docs.flutter.dev/ui/adaptive-responsive): thiết kế theo kích thước và platform.
- [Flutter — Cupertino widgets](https://docs.flutter.dev/ui/widgets/cupertino): Cupertino widget family.
- [Flutter — Platform channels](https://docs.flutter.dev/platform-integration/platform-channels): tích hợp native APIs.
- [React Native — Platform-specific code](https://reactnative.dev/docs/platform-specific-code): tách implementation Android/iOS.
- [React Native — Accessibility](https://reactnative.dev/docs/accessibility): semantics và assistive technology support.
- [Kotlin Multiplatform](https://kotlinlang.org/docs/multiplatform.html): chia sẻ logic và tích hợp platform.

Các tài liệu này là điểm bắt đầu; API availability, behavior và guidelines có thể thay đổi theo OS/framework version. Khi triển khai, kiểm đúng deployment target, library version và official release notes; không coi một ví dụ code trong bài là code đã chạy.

### 20.4. Decision tree chọn shared hay platform-specific

~~~mermaid
flowchart TD
    A["Thiết kế một tính năng mobile"] --> B{"Nghiệp vụ có giống nhau?"}
    B -->|No| C["Làm rõ product rule trước"]
    B -->|Yes| D{"Tính năng có phụ thuộc OS/system UX?"}
    C --> D
    D -->|No| E["Shared domain/state/component"]
    D -->|Yes| F{"Native APIs có khác đáng kể?"}
    F -->|No| G["Shared component + platform semantics"]
    F -->|Yes| H["Platform adapters/native presentation"]
    E --> I["Test shared invariants"]
    G --> I
    H --> J["Test platform conventions + fallbacks"]
    I --> K["Journey, accessibility, lifecycle QA"]
    J --> K
    K --> L["Release with documented differences"]
~~~

Nếu khác biệt chỉ là màu/spacing, semantic tokens có thể giải quyết. Nếu khác biệt liên quan Back gesture, permission, system picker, keyboard, accessibility hoặc background scheduling, cần platform adapter/implementation có chủ đích. Dù chọn hướng nào, business invariants phải giữ.

### 20.5. Những ngộ nhận thường gặp

~~~text
"One codebase means one identical UI on every OS."       -> FALSE
"Android Back and app bar Up always mean the same thing." -> FALSE
"A custom sheet can dismiss only through its close button."-> FALSE
"A permission prompt should appear at first launch."      -> FALSE
"System photo selection always needs full library access."-> FALSE
"A notification means the server operation completed."   -> FALSE
"A background worker runs at an exact requested time."   -> FALSE
"A shared component is automatically accessible."       -> FALSE
"A screenshot proves navigation and keyboard behavior." -> FALSE
"Halt rollout removes the faulty app from installed devices."-> FALSE
~~~

Các nhận định sai này thường dẫn tới mất draft, gesture conflict, quyền quá rộng, trạng thái sync sai, lỗi accessibility và chi phí support cao. Hãy xác định user outcome, OS behavior và failure fallback trước khi chọn component.

### 20.6. Lộ trình triển khai

1. Xác định product invariants và các journey quan trọng.
2. Liệt kê Android/iOS conventions, system APIs và supported OS versions.
3. Chọn phần domain/state dùng chung và boundary cho native adapters.
4. Viết component behavior specs, semantic tokens và decision records.
5. Xây platform flows cho navigation, permission, keyboard, modal và accessibility.
6. Kiểm lifecycle, offline state, share/notification và backend authorization.
7. Chạy golden journeys, visual tests, accessibility tests và device matrix.
8. Release theo platform channels, monitor lỗi và duy trì compatibility cho installed base.

### 20.7. Giới hạn của bài học

- Các ví dụ Kotlin/Swift/Compose/SwiftUI là minh họa, **chưa được compile hoặc chạy** trên project thật.
- Các tình huống FieldNotes và ma trận **X01–X80** là fixtures/kế hoạch kiểm thử, không phải kết quả thực thi.
- Mốc touch target 48dp/44pt là guidance phổ biến; cần đối chiếu guideline/OS version và layout cụ thể.
- Material/Apple HIG là hệ quy chiếu, không thay product research hoặc usability testing.
- STEP 4 hoàn tất khi Markdown được ghi/readback và YAML status cập nhật; STEP 6 academic/content QA là bước độc lập chưa thực hiện.

### 20.8. Kết luận

**Thiết kế trải nghiệm khác biệt khi Android và iOS có quy ước khác nhau** bắt đầu từ việc xác định điều gì phải nhất quán và điều gì nên thích ứng. Người dùng cần cùng dữ liệu, quyền nghiệp vụ, kết quả và độ tin cậy trên cả hai nền tảng; họ cũng cần Back, modal, permission, keyboard, notification và accessibility hoạt động theo cách hệ điều hành hỗ trợ. Một nút Back, một sheet hay một picker không chỉ là hình ảnh: chúng là hành vi có liên hệ với task stack, lifecycle, system permissions và assistive technologies.

Kiến trúc bền vững thường chia sẻ **domain rules, data, API, offline outbox và state semantics**, đồng thời dùng platform adapters cho navigation, system pickers, permissions, keyboard, notifications, background work và accessibility khi cần. Design tokens giữ brand/hierarchy; component specs ghi behavior; QA kiểm journey/invariants trên thiết bị và OS thật. Shared UI chỉ có giá trị khi nó giảm tổng chi phí mà vẫn giữ native affordances và chất lượng tiếp cận.

Ma trận **X01–X80**, bài thực hành **FieldNotes A–M**, runbooks và checklist giúp biến những khác biệt dễ bị xem là “chi tiết giao diện” thành quyết định thiết kế có thể giải thích và kiểm chứng. Mục tiêu cuối cùng không phải làm hai hệ điều hành trông giống nhau, mà là giúp người dùng hoàn thành cùng công việc một cách tự nhiên, an toàn, dễ tiếp cận và đáng tin cậy trên cả Android lẫn iOS.
