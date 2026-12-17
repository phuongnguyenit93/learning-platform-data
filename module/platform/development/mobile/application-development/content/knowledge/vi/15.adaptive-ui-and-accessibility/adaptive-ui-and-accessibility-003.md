# Xử lý safe area, system bar, bàn phím và vùng hiển thị bị che

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **safe area** và **window insets**, phân biệt vùng vẽ nội dung với vùng cần giữ an toàn cho nút bấm, chữ và thao tác.
2. Xử lý **status bar, navigation bar/home indicator, display cutout, thanh công cụ, bàn phím ảo (IME), sheet và overlay** trên Android và iOS mà không chồng padding hoặc che mất thành phần quan trọng.
3. Xây dựng màn hình nhập liệu có nút Lưu, trường dữ liệu và thông báo lỗi vẫn có thể được nhìn thấy và sử dụng khi bàn phím mở, font tăng kích thước, thiết bị xoay hoặc cửa sổ bị thu nhỏ.
4. Vận dụng **Jetpack Compose/Android Views** và **SwiftUI/UIKit** để nhận diện vùng an toàn, cuộn đến trường đang focus, quản lý thay đổi kích thước và sử dụng tài nguyên SDK native.
5. Kiểm thử hành vi giao diện với TalkBack/VoiceOver, bàn phím phần cứng, màn hình có tai thỏ, edge-to-edge, iPad đa nhiệm và những luồng lưu dữ liệu ngoại tuyến.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng phải được thiết kế, kiểm thử và phát hành trên Android/iOS, đồng thời làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ offline và tác vụ nền. Một màn hình có thể hiển thị đẹp trong preview nhưng thất bại ở thao tác quan trọng nhất: nút **“Lưu phiếu”** nằm sau thanh điều hướng hoặc bàn phím, snackbar báo lỗi xuất hiện dưới home indicator, ô nhập cuối biểu mẫu không thể cuộn tới, hoặc nút camera rơi vào vùng cutout ở màn hình ngang.

**Nguyên tắc:** *vẽ nội dung tới mép màn hình không có nghĩa đặt mọi thành phần có thể thao tác sát mép vật lý*. Hình nền, ảnh và preview camera thường được phép phủ toàn màn hình; nút, nhãn, trường nhập, biểu tượng đóng và thông báo cần vị trí tương thích với vùng an toàn và phương thức nhập hiện tại.

## 1. Mô hình tư duy: vùng nhìn thấy và vùng có thể tương tác

Một cửa sổ ứng dụng có nhiều lớp:

- **Vùng cửa sổ** (*window bounds*): kích thước và hệ tọa độ của cửa sổ hiện tại, không nhất thiết bằng toàn bộ kích thước màn hình vật lý.
- **System UI:** status bar, thanh điều hướng Android, home indicator trên thiết bị iOS, camera cutout hoặc vùng hiển thị đặc biệt.
- **Bàn phím:** IME/soft keyboard hoặc bàn phím nổi có thể che một phần nội dung; bàn phím phần cứng lại có hành vi khác.
- **UI của chính ứng dụng:** app bar, tab bar, bottom navigation, toolbar, floating action button, sheet, banner, dialog.
- **Accessibility và input:** cỡ chữ lớn, VoiceOver/TalkBack, switch control, thao tác cử chỉ và focus ảnh hưởng vùng tương tác hiệu quả.

```mermaid
flowchart TB
    W["Window bounds / vùng cửa sổ"] --> B["Nền/ảnh có thể vẽ edge-to-edge"]
    W --> S["Vùng system bars / cutout"]
    W --> K["Vùng bàn phím và phần che động"]
    W --> O["App bar / bottom bar / sheet / overlay"]
    S --> I["Tính vùng an toàn cho nội dung tương tác"]
    K --> I
    O --> I
    I --> C["Text, TextField, nút Lưu, focus"]
```

Sơ đồ thể hiện các nguồn che khuất cần xem xét, **không** có nghĩa chỉ cần cộng tổng chiều cao của mọi lớp. Nhiều inset đã được framework hoặc container xử lý; cộng lại lần nữa sẽ tạo khoảng trống bất thường.

### 1.1. Safe area không phải một con số cố định

Trên iOS, `safeAreaInsets` được tính dựa vào view/window/scene và điều kiện thực tế. Trên Android, hệ thống cung cấp nhiều loại `WindowInsets` theo nguồn che khuất. Các giá trị có thể thay đổi vì:

- Thiết bị có/không có camera cutout, home indicator, thanh điều hướng cử chỉ hoặc ba nút.
- Chế độ dọc/ngang, cửa sổ nổi, chia màn hình hoặc iPad Stage Manager.
- Bàn phím mở, đóng, đổi kích thước hoặc bàn phím phần cứng được kết nối.
- Thanh hệ thống tạm ẩn/hiện, bàn phím gõ giọng nói hoặc overlay của hệ thống.
- App bar/tab bar/sheet riêng do ứng dụng hoặc framework điều phối.

Không lưu một giá trị `bottomInset = 34` hay `statusBarHeight = 24dp` dùng chung mọi thiết bị. Kích thước phải lấy từ **context cửa sổ và API hiện hành**.

### 1.2. Phân biệt ba kiểu hành vi

| Hành vi | Ví dụ | Cách thiết kế |
| --- | --- | --- |
| **Vẽ được phía dưới** vùng hệ thống | Ảnh camera, ảnh nền, bản đồ, màu nền toàn màn hình. | Có thể cho phép edge-to-edge; đặt control lên vùng an toàn riêng. |
| **Nên tránh chồng lấp** | Chữ biểu mẫu, nút thao tác, thanh tiến trình quan trọng. | Áp safe-area/insets đúng tầng và cuộn nếu thiếu không gian. |
| **Có thể bị che động** | TextField khi bàn phím bật, snackbar khi sheet xuất hiện. | Điều chỉnh bố cục theo IME/keyboard, thay vị trí, scroll/focus hoặc cách present. |

Không đồng nhất **không bị che** với **có thể tương tác**. Một nút có thể nhìn thấy nhưng nằm trong vùng cử chỉ hệ thống, quá nhỏ cho thao tác chạm hoặc bị VoiceOver bỏ qua.

## 2. Các vùng che khuất thường gặp

| Nguồn | Android | iOS | Lưu ý |
| --- | --- | --- | --- |
| Status bar | Thời gian, pin, notification icons; liên quan `statusBars` insets. | Trạng thái hệ thống trong vùng trên; liên quan safe area/trait. | Không để chữ/tap target nằm ngay dưới icon. |
| Navigation bar/home indicator | Thanh điều hướng cử chỉ hoặc ba nút; `navigationBars`. | Home indicator và vùng đáy tương ứng safe area. | Cần kiểm thử gesture navigation và bàn phím. |
| Camera cutout/vùng cong | `displayCutout`, safe drawing; thiết bị cụ thể. | Safe area xử lý nhiều vùng không an toàn. | Đặc biệt ở landscape hoặc video toàn màn hình. |
| IME/soft keyboard | `WindowInsets.ime`, `imePadding`, window resizing. | UIKit keyboard layout guide; SwiftUI keyboard avoidance/safe area. | Không phải lúc nào IME chiếm toàn chiều ngang hoặc có chiều cao cố định. |
| App bar/tab bar | Scaffold/top/bottom bars do app đặt. | NavigationStack toolbar, TabView, custom bars. | Container có thể đã xử lý một phần inset. |
| Bottom sheet/dialog | Material sheet/dialog có hành vi window/insets riêng. | SwiftUI sheet, presentation detents hoặc UIKit modal. | Không áp padding cửa sổ gốc vào mọi sheet một cách máy móc. |
| Floating keyboard | Một số Android/iPad input modes. | iPad keyboard nổi/tách đôi, external keyboard. | Không giả định một hình chữ nhật luôn phủ trọn đáy. |

### 2.1. “Safe” phụ thuộc hành động

Một hình minh họa có thể kéo dài tới cạnh, trong khi nút “Đóng” cần khoảng cách khỏi cutout và vùng cử chỉ. Một vùng an toàn cho **đọc chữ** có thể khác vùng an toàn cho **cử chỉ kéo từ cạnh màn hình**. Android còn cung cấp nhóm insets về system gestures và tappable elements; sử dụng khi tương tác thực sự đụng vùng cử chỉ hệ thống, không thay thế bừa cho safe drawing.

### 2.2. Tránh tự tính theo kích thước màn hình vật lý

Đừng dùng “chiều cao màn hình - 24 - 48 - 300” để bố trí form. Trong split-screen, hệ điều hành có thể cung cấp **cửa sổ nhỏ hơn màn hình**. Cấu trúc bố cục nên đọc constraints/insets của cửa sổ hiện tại và cho phép cuộn hoặc đổi layout khi không đủ chỗ.

## 3. Android edge-to-edge: vẽ toàn màn hình nhưng xử lý insets

**Edge-to-edge** cho phép nội dung ứng dụng vẽ xuống phía sau các thanh hệ thống. Trên các phiên bản Android và target SDK hiện đại, hành vi này ngày càng được hệ thống áp dụng chặt chẽ; cần kiểm tra chính sách thực tế theo Android SDK/target đang phát hành. Dù hệ thống bật edge-to-edge, **nội dung tương tác vẫn phải tự xử lý insets**.

### 3.1. Khởi tạo edge-to-edge

Với dự án Android hiện đại dùng thư viện AndroidX Activity hỗ trợ API tương ứng:

```kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.enableEdgeToEdge
import androidx.activity.compose.setContent

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        setContent {
            InventoryApp()
        }
    }
}
```

`InventoryApp()` là composable giả định của dự án. Đoạn mã yêu cầu dependency AndroidX Activity/Compose phù hợp và cấu hình theme, manifest, target SDK thích hợp. `enableEdgeToEdge()` giúp cấu hình vẽ dưới system bars theo cách hiện đại, **không tự đẩy nút Lưu ra khỏi thanh điều hướng**.

Không trộn nhiều cơ chế điều khiển decor fitting/system bar của các thời kỳ khác nhau khi chưa hiểu tương tác. Nếu dự án dùng `WindowCompat.setDecorFitsSystemWindows(window, false)` hoặc API window khác, cần xem lại trách nhiệm áp insets và sự tương thích của thư viện/Android target.

### 3.2. Những WindowInsets thường dùng trong Compose

| Insets | Ý nghĩa thường gặp | Áp dụng |
| --- | --- | --- |
| `WindowInsets.statusBars` | Vùng status bar. | Nội dung cần tránh icon hệ thống trên cùng. |
| `WindowInsets.navigationBars` | Vùng navigation bar. | CTA và nội dung cuối trang không bị che. |
| `WindowInsets.systemBars` | Tổng hợp system bars. | Layout không có container điều phối riêng. |
| `WindowInsets.displayCutout` | Camera cutout/vùng không an toàn. | Overlay camera và layout ngang. |
| `WindowInsets.safeDrawing` | Vùng được coi là an toàn để vẽ nội dung quan trọng theo hệ thống. | Một lựa chọn nền tảng cho vùng tương tác, cần xem container. |
| `WindowInsets.ime` | Vùng bị bàn phím nhập liệu che. | Form/CTA khi keyboard mở. |
| `WindowInsets.safeGestures` | Vùng an toàn hơn cho thao tác cử chỉ tương tác. | Drag/swipe gần mép cửa sổ. |

**Không mặc định** `safeDrawing` đã bao gồm IME, hoặc `ime` đã thay tất cả system bars. Nguồn và cách tiêu thụ inset khác nhau; Compose có các modifier như `safeDrawingPadding()`, `windowInsetsPadding(...)`, `imePadding()` và cơ chế **consume insets** để tránh cộng lặp.

### 3.3. Hai lỗi thường gặp khi đo insets

**Sai 1 – không áp insets:** nội dung có thể nằm dưới status bar hoặc home gesture bar. **Sai 2 – cộng hai lần:** `Scaffold` đã cung cấp `innerPadding` nhưng màn hình lại thêm `systemBarsPadding()` không xét phần đã dùng, tạo khoảng trống lớn.

Quan sát chiều cao/màu vùng trống trên thiết bị có gesture navigation và chế độ ba nút. Khi lồng `Scaffold`, `ModalBottomSheet`, `NavigationBar`, cần xác định **ai chịu trách nhiệm xử lý mỗi loại inset**, không chỉ thêm modifier cho đến khi hết lỗi trên một máy.

## 4. Android Compose: bố cục form tránh system bar và IME

### 4.1. Ví dụ màn hình sửa phiếu có nút Lưu

Ví dụ dùng `Scaffold` như một container chính, cho nội dung cuộn và vùng action dưới màn hình thích ứng với bàn phím:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun EditStockScreen(onSave: (String) -> Unit) {
    var quantity by rememberSaveable { mutableStateOf("") }

    Scaffold { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding)
                .imePadding()
                .padding(horizontal = 16.dp, vertical = 8.dp)
        ) {
            Column(
                modifier = Modifier
                    .weight(1f)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text("Điều chỉnh số lượng")
                OutlinedTextField(
                    value = quantity,
                    onValueChange = { quantity = it },
                    label = { Text("Số lượng") },
                    modifier = Modifier.fillMaxWidth()
                )
                Text("Có thể lưu khi không có mạng.")
            }

            Spacer(Modifier.height(8.dp))
            Button(
                onClick = { onSave(quantity) },
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Lưu trên thiết bị")
            }
        }
    }
}
```

Ví dụ **minh họa bố cục**, không phải logic lưu hoàn chỉnh. `onSave` phải gọi use case kiểm tra dữ liệu, ghi database/outbox và phát trạng thái lỗi/thành công; không xem thay đổi `rememberSaveable` là đã lưu. Ứng dụng thật cần import/dependency tương ứng, thêm hỗ trợ bàn phím số, localization, quyền focus và kiểm tra với IME cụ thể.

**Cách các phần phối hợp:**

1. `Scaffold` tạo layout container và cung cấp `innerPadding` để nội dung tránh phần inset/bar mà Scaffold chịu trách nhiệm.
2. `padding(innerPadding)` đặt nội dung trong vùng của container.
3. `consumeWindowInsets(innerPadding)` thông báo phần padding đã áp, để descendants không vô tình tính lại cùng inset.
4. `imePadding()` thêm phần tránh IME cho vùng nội dung khi keyboard xuất hiện.
5. Vùng form `verticalScroll` chiếm không gian còn lại; nút Lưu đặt ở đáy **phần có thể sử dụng** của Column.

**Cảnh báo kỹ thuật:** với một số cấu trúc có `bottomBar`, `NavigationBar` hoặc container lồng nhau, `Scaffold` xử lý padding khác với ví dụ không có bars. Phải kiểm tra phần đã tiêu thụ và vị trí thật của CTA; không gắn `imePadding()` cả lên parent lẫn child để nhân đôi khoảng trống. Hành vi window resize/IME còn tùy Android version và window configuration.

### 4.2. Khi ô nhập cuối vẫn bị che

`imePadding()` giúp vùng layout tránh bàn phím, nhưng không phải lúc nào một TextField ở cuối danh sách dài cũng tự cuộn đến vị trí mong muốn. Với form phức tạp:

- Dùng layout **có thể scroll** thay cho fixed-height Column.
- Cân nhắc `BringIntoViewRequester` hoặc cơ chế focus/scroll phù hợp khi người dùng chọn một field.
- Kiểm tra thứ tự focus và nút IME Next/Done; không ép bàn phím luôn đóng khi bấm một field.
- Với LazyColumn, theo dõi item đang focus và vị trí khi thay đổi kích thước; không cuộn về đầu do recomposition.
- Kiểm thử bàn phím có hàng gợi ý, bàn phím ngôn ngữ khác và tính năng accessibility khiến IME cao hơn dự kiến.

### 4.3. Không đo bàn phím bằng height hard-code

Ví dụ **phản mẫu**:

```kotlin
// Sai: bàn phím không phải lúc nào cũng cao 300.dp.
// Modifier.padding(bottom = 300.dp)
```

Android IME có thể thay đổi chiều cao theo layout, ngôn ngữ, gợi ý, keyboard type, floating mode và kích thước cửa sổ. Hãy dựa trên `WindowInsets.ime` hoặc API View tương ứng, không cố ước lượng chiều cao từ số pixel cố định.

### 4.4. Nội dung cuộn và bottom action

Một CTA dính đáy cần quyết định theo UX:

- **Luôn nổi trên keyboard:** nút ở đáy vùng có thể nhìn thấy và có khoảng cách hợp lý.
- **Nằm trong nội dung cuộn:** phù hợp form dài, không chiếm phần lớn không gian khi keyboard mở.
- **Tạm ẩn khi nhập:** đôi khi hợp lý trên màn hình nhỏ, nhưng phải có cách khôi phục và xác nhận thao tác; không làm mất nút duy nhất mà người dùng cần.

Không có một modifier đúng cho mọi loại màn hình. Hãy chọn theo tần suất thao tác, chiều cao cửa sổ và nhu cầu trợ năng; kiểm thử cả lúc keyboard ẩn và hiện.

## 5. Android Views: WindowInsetsCompat và layout an toàn

Không phải mọi dự án Android đều dùng Compose. Với `View`/XML, AndroidX Core cung cấp `ViewCompat.setOnApplyWindowInsetsListener` và `WindowInsetsCompat`.

### 5.1. Ví dụ áp inset cho container

```kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.enableEdgeToEdge
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.updatePadding
import kotlin.math.max

class LegacyFormActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContentView(R.layout.activity_legacy_form)

        val content = findViewById<android.view.View>(R.id.formContainer)
        val initialLeft = content.paddingLeft
        val initialTop = content.paddingTop
        val initialRight = content.paddingRight
        val initialBottom = content.paddingBottom

        ViewCompat.setOnApplyWindowInsetsListener(content) { view, insets ->
            val system = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or
                    WindowInsetsCompat.Type.displayCutout()
            )
            val ime = insets.getInsets(WindowInsetsCompat.Type.ime())

            view.updatePadding(
                left = initialLeft + system.left,
                top = initialTop + system.top,
                right = initialRight + system.right,
                bottom = initialBottom + max(system.bottom, ime.bottom)
            )
            insets
        }
        ViewCompat.requestApplyInsets(content)
    }
}
```

Đây là **một lựa chọn** cho container dùng chung. Dự án cần layout XML có ID `formContainer` và thiết lập window/IME phù hợp. Nếu một AppBar hoặc parent khác đã xử lý system bars, không thêm system top inset ở container này lần nữa. `max(system.bottom, ime.bottom)` dùng khi hai vùng được đo trong cùng tọa độ **cùng che phần dưới**; đừng máy móc cộng chúng khi không có quy tắc bố cục.

**Vì sao lưu initial padding?** Insets listener có thể được gọi nhiều lần khi xoay, mở/đóng bàn phím hoặc đổi system bars. Nếu mỗi lần lại lấy `view.paddingBottom + ime.bottom`, padding sẽ **tăng cộng dồn** và giao diện bị đẩy lên vô hạn. Dùng padding gốc và giá trị insets **hiện tại** giúp cập nhật idempotent.

### 5.2. Khi dùng XML và Compose cùng nhau

Với màn hình lai `ComposeView` trong View hierarchy:

- Xác định **parent View** đã áp phần nào trong số status/nav/IME insets.
- Không để `ComposeView` áp `systemBarsPadding` trên vùng đã được parent dịch vào safe area.
- Nếu màn hình Compose nằm trong container đã có AppBar/BottomNavigationView, truyền diện tích còn lại và inset đã consume rõ ràng.
- Kiểm tra tác động của `fitsSystemWindows`, thư viện design system cũ và window fitting; những thuộc tính legacy có thể xử lý inset khác layout Compose mới.

Một màn hình mix Views/Compose thường cần **chọn một nơi “sở hữu” mỗi inset**, thay vì vừa sửa `windowSoftInputMode` vừa thêm padding cố định và lồng nhiều listener.

## 6. Android system bars: biểu tượng, độ tương phản và vùng cử chỉ

### 6.1. Nền bar và màu biểu tượng là hai vấn đề

Một app edge-to-edge có thể vẽ nền sáng phía sau status bar. Nếu icon status bar cũng sáng, người dùng không đọc được thời gian/pin. Cần xem:

- Bar trong suốt hay có nền/scrim.
- Trạng thái **icon sáng/tối** phù hợp bề mặt bên dưới.
- Chế độ điều hướng bằng cử chỉ và ba nút; vùng navigation bar có yêu cầu tương phản riêng.
- Cách Android phiên bản hiện hành áp edge-to-edge đối với target SDK của app.
- Dark Mode và tính năng tăng tương phản.

Khi cần thay đổi kiểu icon bằng API AndroidX:

```kotlin
import androidx.core.view.WindowCompat

// Trong Activity, chỉ áp dụng nếu app chủ động quản lý bar appearance.
val controller = WindowCompat.getInsetsController(window, window.decorView)
controller.isAppearanceLightStatusBars = true
// true: yêu cầu icon status bar tối phù hợp với nền sáng.
```

Đoạn mã là ví dụ đặt trong phạm vi Activity. Không đặt `true` cố định nếu màn hình đổi từ nền sáng sang ảnh camera tối; phải cập nhật theo bề mặt thực dưới bar và kiểm thử theme. Với navigation bar, có thuộc tính/giới hạn tương ứng; tránh tắt cơ chế bảo vệ tương phản chỉ để làm giống ảnh thiết kế nếu chưa đo khả năng đọc.

### 6.2. System gestures và edge-to-edge touch targets

Một nút nổi cách cạnh 2dp có thể bị hệ thống ưu tiên thao tác Back/side swipe; một thanh kéo sát home gesture area có thể khó sử dụng. Áp insets an toàn cho control và kiểm tra cử chỉ thực:

- Nút Back của hệ điều hành vẫn hoạt động đúng.
- Thanh trượt ngang/drag không bị nhầm với system gestures.
- Touch target đủ lớn và không chỉ nhìn thấy trên hình.
- Không lạm dụng `setSystemGestureExclusionRects` để chiếm toàn cạnh; chỉ áp dụng khi thiết kế thực sự cần và theo giới hạn hệ thống.

## 7. iOS SwiftUI: safe area và cách trình bày edge-to-edge

SwiftUI có cơ chế layout tôn trọng **safe area** theo mặc định ở nhiều container. Các API quan trọng:

| API | Tác dụng | Cẩn trọng |
| --- | --- | --- |
| `.ignoresSafeArea()` | Cho một view vẽ ra ngoài safe area. | Dùng có chọn lọc cho nền/ảnh; dễ để nút chui dưới home indicator. |
| `.safeAreaInset(edge:...)` | Đưa thành phần vào cạnh safe area và điều chỉnh vùng được dùng bởi content. | Phù hợp bottom CTA/bar có ảnh hưởng vùng cuộn. |
| `.safeAreaPadding(...)` | Bổ sung khoảng đệm gắn với safe area trên các phiên bản iOS hỗ trợ. | Kiểm tra availability và tránh chồng với parent đã xử lý. |
| `@Environment(\.safeAreaInsets)` | **Không phải** API SwiftUI phổ quát có sẵn như một environment key mặc định. | Không tự bịa environment value; sử dụng layout API hoặc bridge đúng cách khi cần. |
| `@Environment(\.colorScheme)` | Quan sát chế độ sáng/tối, **không** đại diện kích thước safe area. | Chỉ phục vụ màu/chế độ trình bày. |

### 7.1. Nền có thể phủ màn hình; nội dung không cần phủ

```swift
import SwiftUI

struct StockOverview: View {
    var body: some View {
        ZStack {
            Color("SurfaceCanvas")
                .ignoresSafeArea()

            VStack(spacing: 16) {
                Text("Kiểm kê")
                    .font(.title)

                Text("Phiếu chờ đồng bộ")
                    .font(.body)

                Button("Mở danh sách") {
                    // Chuyển route qua navigation owner.
                }
            }
            .padding()
        }
    }
}
```

Color Set `SurfaceCanvas` là asset giả định đã có biến thể light/dark. Chỉ **background** được phép vẽ ra mép; `VStack` vẫn nằm trong vùng mà container phân bổ. Không áp `.ignoresSafeArea()` lên toàn bộ cấu trúc form chỉ vì muốn nền phủ kín.

### 7.2. CTA bên dưới nội dung cuộn với safeAreaInset

```swift
import SwiftUI

struct EditReceiptScreen: View {
    @State private var note = ""
    @FocusState private var noteFocused: Bool

    let onSave: (String) -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Chỉnh sửa biên nhận")
                    .font(.title2)

                TextField("Ghi chú giao hàng", text: $note, axis: .vertical)
                    .textFieldStyle(.roundedBorder)
                    .focused($noteFocused)

                Text("Dữ liệu sẽ được lưu trên thiết bị khi ngoại tuyến.")
            }
            .padding(16)
        }
        .scrollDismissesKeyboard(.interactively)
        .safeAreaInset(edge: .bottom, spacing: 0) {
            Button("Lưu biên nhận") {
                noteFocused = false
                onSave(note)
            }
            .buttonStyle(.borderedProminent)
            .frame(maxWidth: .infinity)
            .padding(.horizontal, 16)
            .padding(.vertical, 12)
            .background(.regularMaterial)
        }
    }
}
```

`ScrollView` có thể cuộn khi không gian giảm, và `safeAreaInset(edge: .bottom)` cho phép vùng content tính đến bottom action. SwiftUI thường điều chỉnh safe area để tránh keyboard trong những layout phù hợp. API `.scrollDismissesKeyboard(.interactively)` và `TextField(axis:)` yêu cầu kiểm tra deployment target (các API này phù hợp với iOS 16+); nếu hỗ trợ bản iOS cũ hơn, dùng giải pháp tương ứng.

**Không bảo đảm mọi trường hợp:** keyboard iPad dạng floating, Stage Manager, custom container hay bridge UIKit có thể có hành vi khác. Kiểm thử focus trường cuối, bàn phím phần cứng, Dynamic Type, voice dictation và cả khi nút hành động không đủ chỗ. `onSave` ở ví dụ chỉ là callback: cần validation, repository và thông báo lỗi/thành công từ thao tác lưu thật.

### 7.3. Tránh lạm dụng ignoresSafeArea(.keyboard)

```swift
// Cần cân nhắc rất kỹ trước khi áp lên form:
// .ignoresSafeArea(.keyboard)
```

Modifier này có thể làm layout **không tránh keyboard theo mặc định**, khiến CTA hoặc TextField bị che. Nó có ích trong một số layout/overlay được thiết kế riêng, nhưng không phải “mẹo chữa” chung khi màn hình bật bàn phím bị nhảy.

Muốn nền full bleed, ưu tiên cho **nền** bỏ qua safe area còn nội dung/CTA vẫn tôn trọng vùng tương tác.

## 8. iOS UIKit: safeAreaLayoutGuide và UIKeyboardLayoutGuide

UIKit cung cấp `view.safeAreaLayoutGuide` để đặt nội dung tránh vùng không an toàn, và `view.keyboardLayoutGuide` (từ iOS 15) giúp constraint phản ứng theo bàn phím.

### 8.1. Ví dụ nút thao tác theo keyboardLayoutGuide

```swift
import UIKit

final class ReceiptFormViewController: UIViewController {
    private let scrollView = UIScrollView()
    private let saveButton = UIButton(type: .system)

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground

        scrollView.translatesAutoresizingMaskIntoConstraints = false
        saveButton.translatesAutoresizingMaskIntoConstraints = false
        saveButton.setTitle("Lưu biên nhận", for: .normal)

        view.addSubview(scrollView)
        view.addSubview(saveButton)

        NSLayoutConstraint.activate([
            scrollView.topAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.topAnchor
            ),
            scrollView.leadingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.leadingAnchor
            ),
            scrollView.trailingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.trailingAnchor
            ),
            scrollView.bottomAnchor.constraint(
                equalTo: saveButton.topAnchor, constant: -12
            ),
            saveButton.leadingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.leadingAnchor,
                constant: 16
            ),
            saveButton.trailingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.trailingAnchor,
                constant: -16
            ),
            saveButton.bottomAnchor.constraint(
                equalTo: view.keyboardLayoutGuide.topAnchor,
                constant: -12
            )
        ])
    }
}
```

**Điều kiện ví dụ:** nội dung thật của `scrollView`, constraint cho `contentLayoutGuide`/`frameLayoutGuide` và callback Lưu **chưa được triển khai**; đây chỉ là khung ràng buộc vùng hiển thị. Khi keyboard xuất hiện, keyboard layout guide giúp nút thay đổi vị trí tương ứng. Bố cục production cần xử lý Dynamic Type và trường hợp chiều cao quá nhỏ để thỏa mọi constraint mà không xảy ra xung đột.

### 8.2. Safe area và keyboard là hai lớp khác nhau

`safeAreaLayoutGuide` hướng dẫn nội dung tránh những vùng hệ thống/container theo UIKit; `keyboardLayoutGuide` phản ánh vị trí keyboard. **Đừng cộng một số bottom safe inset cố định vào constraint keyboard nếu guide đã định vị vùng action đúng**.

Với keyboard ẩn, guide cần được quan sát hành vi trên thiết bị mục tiêu; với bàn phím nổi trên iPad, có API và cấu hình để theo dõi keyboard không dock khi cần. Không mặc định mọi bàn phím là một dải ngang cố định dưới màn hình.

### 8.3. Khi bắt buộc xử lý keyboard notification thủ công

Với cấu trúc UIKit phức tạp hoặc deployment target cũ, có thể theo dõi:

- `UIResponder.keyboardWillChangeFrameNotification`
- `UIResponder.keyboardWillHideNotification`
- `UIResponder.keyboardFrameEndUserInfoKey`
- Thông tin duration/curve animation khi cần đồng bộ chuyển cảnh.

Nhưng cần:

1. **Chuyển tọa độ** khung keyboard từ hệ tọa độ được notification cung cấp sang hệ tọa độ của window/view hiện tại.
2. Tính **phần giao thực** với nội dung/cửa sổ, không giả định chiều cao keyboard luôn bằng vùng che của view.
3. Không cộng safe area bottom **lặp lại** sau khi đã dùng guide hoặc inset.
4. Nhớ đăng ký/hủy observer theo owner; tránh giữ view controller trong closure lâu.
5. Xử lý keyboard hardware, floating/split trên iPad, interactive dismissal và animation thay đổi kích thước.

Nếu dùng `UIKeyboardLayoutGuide` đáp ứng được yêu cầu, ưu tiên nó vì tự quản lý nhiều biến thể của keyboard thay vì tính chiều cao thủ công.

## 9. Focus, cuộn và bàn phím: người dùng phải đến được trường đang nhập

Một form có thể không bị system bar che nhưng vẫn **không dùng được**: trường cuối nằm dưới keyboard, thanh action cố định chiếm nửa màn hình, hoặc focus chuyển đến ô ngoài viewport mà không cuộn theo.

### 9.1. Thiết kế theo luồng focus

Với biểu mẫu:

1. Xác định thứ tự các trường và nút.
2. Khi keyboard mở, đảm bảo trường đang focus có thể **scroll vào vùng nhìn thấy**.
3. Cho phép người dùng đóng keyboard, chuyển sang trường kế hoặc hoàn tất thao tác.
4. Không tự ẩn nút Lưu duy nhất mà không cung cấp đường thao tác khác.
5. Khi hiện lỗi, đưa focus/scroll đến lỗi hoặc trường liên quan một cách có thể dự đoán.
6. Khi bàn phím đóng, vị trí scroll nên ổn định nếu có thể, tránh nhảy về đầu.

### 9.2. Android: BringIntoViewRequester và IME actions

Khi scroll form dài, `imePadding` giúp resize nhưng một field ở vị trí sâu vẫn có thể cần được đưa vào vùng quan sát. Compose có `BringIntoViewRequester` và các cơ chế focus:

```kotlin
// Pseudocode, không phải thành phần hoàn chỉnh:
//
// val requester = remember { BringIntoViewRequester() }
// val scope = rememberCoroutineScope()
// TextField(
//   modifier = Modifier.bringIntoViewRequester(requester),
//   ...
// )
// Trong sự kiện focus thích hợp:
// scope.launch { requester.bringIntoView() }
```

Với dự án thực, phối hợp `onFocusChanged`, modifier, state hợp lý và các API focus/IME action. Không khởi chạy cuộn liên tục mỗi lần recomposition; kiểm tra cả khi IME vẫn đang animate.

### 9.3. iOS: @FocusState và ScrollViewReader

SwiftUI có `@FocusState` để mô tả trường đang focus. Nếu form dài và cần cuộn theo trường được chọn, có thể kết hợp `ScrollViewReader` hoặc cấu trúc `Form` phù hợp, nhưng cần chọn thời điểm cuộn khi layout đã cập nhật.

```swift
import SwiftUI

struct FocusedForm: View {
    enum Field: Hashable {
        case code, note
    }

    @FocusState private var focusedField: Field?
    @State private var code = ""
    @State private var note = ""

    var body: some View {
        ScrollViewReader { proxy in
            ScrollView {
                VStack(spacing: 20) {
                    TextField("Mã phiếu", text: $code)
                        .focused($focusedField, equals: .code)
                        .id(Field.code)

                    TextField("Ghi chú", text: $note)
                        .focused($focusedField, equals: .note)
                        .id(Field.note)
                }
                .padding()
            }
            .onChange(of: focusedField) { newField in
                if let newField {
                    withAnimation {
                        proxy.scrollTo(newField, anchor: .center)
                    }
                }
            }
        }
    }
}
```

Đoạn mã thể hiện **cơ chế focus và scroll**, không bảo đảm tối ưu cho mọi trạng thái keyboard animation; trong sản phẩm thật phải kiểm tra thời điểm layout, VoiceOver, Reduce Motion và khi field được chọn từ bàn phím phần cứng. Khi Reduce Motion bật, nên giảm animation không cần thiết.

### 9.4. Một lỗi UX thường bị bỏ qua

Khi người dùng nhập bằng tiếng Việt có bộ gõ, việc tự động validate/format sau từng ký tự có thể làm **nhảy con trỏ hoặc can thiệp vào đoạn đang composition**. Nếu thêm xử lý keyboard/insets, đừng đồng thời ép sửa text mỗi lần render. Validation nên có quy tắc thân thiện với bộ gõ và chỉ chuyển focus khi có lý do rõ.

## 10. Nhiều cửa sổ, xoay màn hình và thiết bị thích ứng

**Adaptive UI** không chỉ là “responsive theo chiều ngang của một chiếc điện thoại”. Ứng dụng có thể chạy trên:

- Android tablet, foldable, split-screen, multi-window.
- iPhone màn hình nhỏ, iPad chia cửa sổ, Stage Manager và các cấu hình keyboard.
- Thiết bị ngang để quét mã/camera.
- Cửa sổ có tỷ lệ không giống kích thước màn hình vật lý.

### 10.1. Thiết kế dựa trên cửa sổ đang dùng

| Tình huống | Cách ứng xử nên có |
| --- | --- |
| Cửa sổ hẹp | Ưu tiên một cột, nội dung cuộn và nút trong vùng an toàn. |
| Cửa sổ rộng | Có thể tách danh sách/chi tiết, nhưng không đặt nút dưới cutout bên cạnh. |
| Thiết bị ngang | Kiểm tra left/right insets, keyboard và thanh cử chỉ cạnh. |
| Foldable | Tôn trọng vùng bản lề/folding feature theo API window layout, tránh đặt control đi xuyên hinge. |
| iPad Stage Manager | Layout thay đổi theo **kích thước window**, không giả định “iPad luôn rộng”. |
| Dynamic Type/font scale rất lớn | Cho nội dung và action chuyển sang cuộn hoặc xếp dọc, tránh ép fixed height. |

Trên Android, xem xét window size classes/WindowManager theo yêu cầu và thư viện dùng thực tế; trên iOS, SwiftUI adaptive layouts, size classes hoặc UIKit trait/layout guides. Size classes giúp phân nhóm nhưng **không thay thế constraints/insets thực của window**.

### 10.2. iOS nhiều scene và keyboard

Một iPad có thể có hai cửa sổ của cùng ứng dụng. Khi cần đo keyboard hoặc safe area:

- Sử dụng **scene/window** gắn với view/controller đang nhận nhập liệu.
- Không lấy một `UIApplication.shared.connectedScenes.first` bất kỳ rồi áp số đo lên tất cả cửa sổ.
- Tránh lưu `keyboardHeight` vào global singleton, vì các scene có thể có vùng nhìn thấy và trạng thái focus khác nhau.
- Đặt camera/session/keyboard-related UI theo **owner của màn hình đang dùng**, không chỉ theo application lifecycle.

### 10.3. Android multi-window và configuration changes

Khi cửa sổ thay đổi kích thước, Compose có thể recomposition và Activity có thể nhận configuration changes tùy cấu hình; View hierarchy cũng có thể relayout. **Đừng để việc resize tạo giao dịch nghiệp vụ mới**. Các field đang nhập cần state holder/restore thích hợp, còn phiếu đã lưu phải nằm trong repository.

## 11. Sheet, dialog, snackbar, toast và overlay

### 11.1. Vì sao overlay cũng bị che?

Overlay có thể được gắn vào root view trong khi một sheet/dialog có **window và insets riêng**. Nếu app tự vẽ snackbar ở bottom = 0, nó có thể nằm dưới home indicator, bàn phím hoặc bottom bar. Nếu tự thêm padding keyboard cho một sheet vốn đã được framework xử lý, snackbar lại nổi quá cao.

| Thành phần | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Snackbar xác nhận “Đã lưu” | Nằm dưới navigation bar/IME; che nút quan trọng. | Dùng host/container hỗ trợ insets; kiểm tra thời điểm keyboard mở. |
| Dialog lỗi | Nút “Thử lại” bị keyboard che khi văn bản dài. | Nội dung cuộn, size thích ứng, focus/traversal hợp lý. |
| Bottom sheet | Bị hệ thống che đáy hoặc phủ field cuối. | Dùng sheet API native và cấu hình inset/IME của sheet, không tự cộng từ root. |
| Floating Action Button | Nằm trong vùng cử chỉ hoặc đè trường đang nhập. | Anchor theo vùng an toàn và điều chỉnh khi keyboard xuất hiện. |
| Camera overlay | Icon đóng nằm dưới cutout; nút chụp đè home indicator. | Preview full bleed, controls in safe area; thử landscape. |
| Banner lỗi offline | Che status bar hoặc cạnh top bar. | Đặt ở container có inset top hoặc dùng API banner phù hợp. |

### 11.2. Sheet của hệ thống vs custom overlay

Nhiều API sheet/dialog của Compose Material hoặc SwiftUI đã phối hợp window, gestures và safe area ở mức nhất định. **Ưu tiên dùng component chuẩn** trừ khi có yêu cầu sản phẩm cụ thể. Khi cần overlay tùy chỉnh, phải tự chịu trách nhiệm accessibility, focus, keyboard, cử chỉ Back/Close và insets.

### 11.3. Trạng thái thông báo không chỉ là màu

Thông báo quan trọng như “Không lưu được phiếu” cần có **text rõ ràng**, icon/semantic status và hành động khắc phục. Một snackbar bị keyboard che không chỉ là lỗi thẩm mỹ: người dùng có thể tưởng dữ liệu đã lưu. Luồng nghiệp vụ phải báo trạng thái thật từ repository, không đồng nhất việc snackbar được phát với giao dịch đã thành công.

## 12. Màn hình camera, quét mã và SDK native

Camera preview là ví dụ điển hình cần **hai lớp bố cục**:

1. **Lớp hình ảnh:** có thể phủ full bleed cho cảm giác quét trực quan.
2. **Lớp điều khiển:** nút đóng, bật flash, chỉ dẫn quét và nút chụp phải nằm trong safe area và vùng thao tác hợp lý.

```mermaid
flowchart TB
    A["Cửa sổ edge-to-edge"] --> B["Camera Preview phủ toàn cửa sổ"]
    A --> C["Overlay controls"]
    C --> D["Top: Đóng / Flash tránh cutout"]
    C --> E["Center: hướng dẫn và vùng ngắm"]
    C --> F["Bottom: Chụp / Quét tránh home indicator"]
    B --> G["SDK camera / quyền truy cập / session lifecycle"]
```

### 12.1. Android Compose: tách preview và controls

Ví dụ minh họa cấu trúc, không bao gồm SDK camera thật:

```kotlin
@Composable
fun ScannerLayout(
    preview: @Composable () -> Unit,
    onClose: () -> Unit,
    onCapture: () -> Unit
) {
    Box(Modifier.fillMaxSize()) {
        preview()  // Có thể vẽ edge-to-edge.

        Column(
            modifier = Modifier
                .fillMaxSize()
                .windowInsetsPadding(WindowInsets.safeDrawing)
                .padding(16.dp)
        ) {
            Button(onClick = onClose) { Text("Đóng") }
            Spacer(Modifier.weight(1f))
            Button(onClick = onCapture) { Text("Chụp ảnh") }
        }
    }
}
```

Đoạn mã cần các import Compose foundation/layout/material3 phù hợp. Nếu parent đã áp safe drawing insets cho toàn bộ `ScannerLayout`, phải điều chỉnh để **preview full bleed** nhưng controls không nhận padding lặp. Trên một số thiết bị có camera cutout, landscape và system gestures, cần test nhãn/nút thực tế.

### 12.2. iOS SwiftUI: preview có thể phủ, controls vẫn an toàn

```swift
import SwiftUI

struct ScannerLayout: View {
    let preview: AnyView
    let onClose: () -> Void
    let onCapture: () -> Void

    var body: some View {
        ZStack {
            preview
                .ignoresSafeArea()

            VStack {
                HStack {
                    Button("Đóng", action: onClose)
                    Spacer()
                }
                Spacer()
                Button("Chụp ảnh", action: onCapture)
                    .buttonStyle(.borderedProminent)
            }
            .padding(16)
        }
    }
}
```

`AnyView` ở đây chỉ là cách đơn giản hóa đầu vào cho ví dụ; trong app thật có thể dùng generic `View` hoặc adapter riêng của `AVCaptureVideoPreviewLayer`. Lớp `VStack` phải nằm trong vùng safe area do container phân bổ; không đặt `.ignoresSafeArea()` lên toàn bộ `ZStack` rồi mong control tránh home indicator. Kiểm tra behavior thực tế của hierarchy vì safe area có thể bị ảnh hưởng bởi parent/navigation container.

### 12.3. Quyền và vòng đời camera không phải là insets

Bố cục đúng không đủ để camera chạy. Ứng dụng cần:

- Permission/purpose string camera đúng API và thời điểm; xử lý từ chối/thu hồi.
- Session camera có owner, start/stop theo view/scene lifecycle và SDK contract.
- Không tạo session mới mỗi lần Compose recomposition hoặc SwiftUI update.
- Không giữ ảnh lớn duy nhất trong UI state; lưu file/metadata ở repository khi người dùng xác nhận.
- Khi người dùng chuyển app sang nền, không dựa vào callback cleanup như bằng chứng dữ liệu đã được ghi.

## 13. Accessibility: vùng an toàn phải còn dùng được với mọi cách nhập

### 13.1. Các nguyên tắc bắt buộc

- **Dynamic Type/font scale:** layout phải chịu được text dài và cỡ chữ lớn; không khóa chiều cao field/nút chỉ vừa chữ nhỏ.
- **Screen reader:** TalkBack/VoiceOver phải đọc đúng nhãn, trạng thái lỗi, nút Lưu và thứ tự các phần; không để focus nhảy vào phần bị sheet che.
- **Touch target:** vùng chạm đủ lớn, không bị vùng cử chỉ hệ thống lấn, nhất là nút đóng ở góc và CTA đáy.
- **Keyboard navigation:** có thể di chuyển focus bằng phím Tab/Next, hỗ trợ bàn phím phần cứng và bàn phím ảo.
- **Reduced Motion:** không phụ thuộc animation/keyboard transition để truyền nghĩa; tránh cuộn giật bất ngờ.
- **Contrast:** bar icons, nội dung, viền trường và text lỗi đủ đọc trên nền thật, cả light/dark.
- **Voice input/dictation:** keyboard và lớp nhập có thể đổi chiều cao/hành vi; đừng giả định IME cố định.

### 13.2. Kiểm thử ở cỡ chữ lớn thay đổi bố cục

Giả sử một form có màn hình cao 600 điểm với tiêu đề 80, nội dung 300, CTA 60, và keyboard chiếm phần lớn phía dưới. Khi bật chữ lớn:

1. Tiêu đề và nhãn có thể chiếm nhiều dòng hơn.
2. Nội dung phải **cuộn** thay vì bị cắt.
3. CTA có thể cần chuyển thành action trong vùng cuộn hoặc có kích thước linh hoạt.
4. Lỗi được hiển thị đầy đủ hoặc có đường xem/đọc.
5. Screen reader có thể focus một phần tử đang ngoài viewport: app phải giúp người dùng tiếp tục hành động.

Không cố giữ pixel-perfect bằng cách giảm font mặc định một cách tùy tiện. Ưu tiên **khả năng đọc và hoàn thành nhiệm vụ**.

### 13.3. Trường hợp riêng: keyboard bật khi VoiceOver/TalkBack dùng

Hệ thống và các công nghệ hỗ trợ có thể thay đổi diện tích viewport hoặc cách cuộn. Hãy xác minh không chỉ **field đang focus thấy được**, mà cả thông báo validation, đường đóng keyboard và nút lưu khi cần. Một nút chỉ xuất hiện sau thao tác vuốt chính xác khó khám phá có thể khiến luồng không thể sử dụng bằng screen reader.

## 14. Vòng đời, offline và trạng thái không được mất khi layout đổi

Việc keyboard mở, hệ thống đổi dark mode, xoay màn hình hoặc một cửa sổ thay đổi kích thước có thể khiến Compose recomposition hoặc SwiftUI `body` được đánh giá lại. Chúng là **sự kiện trình bày**, không phải sự kiện tạo giao dịch.

### 14.1. Tách ba loại state

| Loại | Ví dụ | Owner phù hợp |
| --- | --- | --- |
| UI tạm | Keyboard đang hiện, field focus, sheet đang mở, vị trí scroll. | View/composable, scope màn hình hoặc scene. |
| Presentation state | Đang lưu, lỗi validation, route ID, dữ liệu hiển thị. | ViewModel/screen state holder. |
| Dữ liệu bền vững | Phiếu đã ghi, ảnh, outbox, trạng thái pending/synced. | Repository/database/file; xác nhận server. |

**Lưu ý:** keyboard visibility là trạng thái do hệ thống quyết định theo ngữ cảnh; không nên lưu một cờ `keyboardHeight` cố định vào database hoặc giữ cho mọi scene. Khi app bị chấm dứt, state UI có thể mất; dữ liệu đã commit phải được đọc lại từ repository.

### 14.2. Luồng “Lưu offline” an toàn

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as UI + Insets/Keyboard
    participant VM as Presentation Model
    participant DB as Local Repository
    participant S as Sync Service
    U->>UI: Nhập thông tin, keyboard che một phần
    UI->>UI: Cuộn field, giữ CTA trong safe area
    U->>UI: Chọn Lưu
    UI->>VM: SaveClicked
    VM->>DB: Transaction: ghi phiếu + outbox
    DB-->>VM: Local commit thành công
    VM-->>UI: Đã lưu trên thiết bị · Chờ đồng bộ
    S->>DB: Đọc outbox theo điều kiện hệ thống
    S-->>DB: Đánh dấu Synced sau server ack
    DB-->>UI: State đã đồng bộ
```

Không được báo “Đã lưu” chỉ vì keyboard đóng hoặc người dùng rời màn hình; phải dựa vào kết quả ghi cục bộ. Không được báo “Đã đồng bộ” chỉ vì network có trở lại; cần xác nhận của backend theo hợp đồng nghiệp vụ.

### 14.3. Hai lỗi có thể xuất hiện cùng lúc

**Lỗi bố cục:** người dùng tưởng đã nhấn Lưu nhưng CTA bị keyboard che nên thực ra chưa có event. **Lỗi dữ liệu:** app phát thông báo “Đã lưu” ngay khi sửa state form nhưng transaction DB thất bại. Khi điều tra, phải kiểm tra **vùng chạm, event được nhận, tác vụ bắt đầu, kết quả DB và state render** theo timeline.

Vì vậy tính tiếp cận của CTA là một phần **độ tin cậy nghiệp vụ**, không chỉ chất lượng giao diện.

## 15. Chẩn đoán lỗi safe area, keyboard và system bars

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Nội dung nằm dưới status bar | Edge-to-edge nhưng không áp inset top; container sai. | Kiểm tra hierarchy và insets của cửa sổ/Scaffold. |
| Khoảng trắng lớn trên đầu/đáy | System inset bị áp nhiều lần (parent + child). | Tìm `systemBarsPadding`, `padding(innerPadding)`, `fitsSystemWindows`. |
| CTA bị keyboard che | IME insets không được áp cho action; layout fixed-height. | Kiểm tra resize/IME, vị trí CTA, form scroll. |
| CTA nhảy quá cao khi keyboard mở | Cộng `navigationBars`, `ime` và padding do container đã áp. | Xác định owner của từng vùng che. |
| TextField cuối không vào viewport | Form không cuộn hoặc focus không yêu cầu đưa field vào vùng nhìn thấy. | Kiểm tra scroll range, focus, IME animation. |
| Nút đóng camera nằm dưới cutout | Chỉ preview được tính edge-to-edge nhưng controls không safe. | Thử landscape và notch/cutout. |
| Icon status bar khó thấy | Màu biểu tượng không hợp nền thực dưới bar. | Kiểm tra light/dark, wallpaper/ảnh nền và system contrast. |
| Dialog/snackbar nằm dưới keyboard | Overlay ở root không xử lý insets hoặc sheet có window khác. | Soi hierarchy của container đang hiển thị. |
| iPad floating keyboard che một field | Giả định keyboard luôn dock ở đáy hoặc chỉ theo một height. | Kiểm tra keyboard frame/layout guide và cách cuộn. |
| Chỉ một cửa sổ iPad hiển thị sai | Dùng global inset/keyboard state thay vì scene riêng. | Log scene ID, window bounds và focus. |
| Sau xoay màn hình mất nội dung form | State tạm không được restore hoặc ViewModel/scene owner sai. | Kiểm tra state hoisting, rememberSaveable, @State/restore. |
| Chữ lớn làm nút biến mất | Fixed height, không scroll, layout không adaptive. | Thử font scale/Dynamic Type cao và screen reader. |

### 15.1. Quy trình chẩn đoán theo thứ tự

1. **Tái hiện chính xác:** thiết bị, OS, window size, chế độ dọc/ngang, keyboard type, system bars, font scale và theme.
2. **Xem bố cục thực:** xác định cửa sổ, safe area và insets hiện tại, phần nào được hệ thống/container xử lý.
3. **Tìm owner:** Activity/Window/Compose Scaffold, SwiftUI container hay UIKit controller?
4. **Đối chiếu padding:** đã áp ở parent, child hay cả hai? Có cộng dồn qua nhiều callbacks?
5. **Kiểm tra keyboard:** hidden/visible/floating/hardware, focus và scroll đến đúng field.
6. **Kiểm tra thao tác:** tap target có nằm trong vùng tương tác, TalkBack/VoiceOver đến được không?
7. **Kiểm tra event nghiệp vụ:** có thật sự gọi Save/Retry? DB/outbox đã ghi hay chỉ UI đổi?
8. **So sánh Debug và Release:** edge-to-edge, SDK native và hệ điều hành có khác nhau không?

Không “sửa” bằng cách cộng thêm `bottomPadding = 40` cho mọi thiết bị. Hãy sửa **mối quan hệ layout** và nguồn inset, sau đó kiểm thử lại các cấu hình khác nhau.

### 15.2. Công cụ quan sát

- **Android Studio Layout Inspector:** kiểm tra view/composable hierarchy, constraints, padding và vùng chạm.
- **Android window/insets logging:** ghi loại inset và trạng thái IME theo thời điểm, không dựa vào chiều cao hard-code.
- **Xcode View Debugger:** kiểm tra UIKit views, Auto Layout constraints và containment.
- **SwiftUI Previews:** thử nhiều device/color scheme/type size, nhưng không thay thế kiểm thử keyboard thực.
- **Accessibility Inspector, VoiceOver và TalkBack:** kiểm tra thứ tự focus, nhãn, vùng thao tác.
- **Profiler/Instruments:** điều tra jank hoặc memory leak khi relayout/camera/keyboard thay đổi.

Log không được chứa nội dung phiếu, ảnh riêng tư, credential hoặc văn bản người dùng nhập. Chỉ ghi thông tin layout, scene/window, trạng thái keyboard, request ID và phiên bản ứng dụng đủ phục vụ chẩn đoán.

## 16. Ma trận kiểm thử thích ứng trên Android và iOS

| Kịch bản | Android | iOS | Tiêu chí đạt |
| --- | --- | --- | --- |
| Màn hình có cutout/home indicator | Edge-to-edge, gesture navigation. | Notch/home indicator. | Nội dung chính và CTA không bị che, nền có thể full bleed. |
| Thanh điều hướng 3 nút vs cử chỉ | Thử cả hai. | Không có cơ chế ba nút tương tự. | Không đặt action trong vùng cử chỉ/nav. |
| Bàn phím ảo mở/đóng | IME insets, adjust/resize theo project. | Safe area/keyboardLayoutGuide. | Field focus thấy được, CTA có đường dùng. |
| Bàn phím có hàng gợi ý / nhập tiếng Việt | IME thay đổi chiều cao. | Keyboard/layout thay đổi. | Không che trường cuối, không làm nhảy con trỏ. |
| Bàn phím phần cứng | IME có thể không hiện. | iPad/hardware keyboard. | Không để khoảng trống giả do “keyboard height” cố định. |
| Floating/split keyboard | Tùy thiết bị/IME. | iPad floating/split keyboard. | Không áp phép tính chiều cao full-width sai. |
| Landscape/camera | Cutout/insets bên trái, phải. | Notch/safe areas khác theo hướng. | Preview full bleed, controls tránh cạnh không an toàn. |
| Split-screen/Stage Manager | Multi-window, foldable/tablet. | iPad resizable window. | Dùng window bounds, không màn hình vật lý. |
| Chữ hệ thống rất lớn | Font scale, TalkBack. | Dynamic Type, VoiceOver. | Có thể cuộn, đọc và nhấn hành động quan trọng. |
| Snackbar sau khi lưu offline | Host/insets phù hợp. | Overlay/safeAreaInset/modal phù hợp. | Thông điệp không bị keyboard che và đúng kết quả DB. |
| Dark Mode/system bar icons | Kiểm tra icon contrast. | Semantic text/bar appearance. | Biểu tượng và chữ luôn dễ nhìn. |
| Chuyển app nền → foreground | Recheck keyboard/focus/window. | Recheck scene/permission/window. | Không double padding, không mất dữ liệu lưu. |
| Process bị chấm dứt sau khi lưu | Khôi phục DB/outbox. | Khôi phục DB/outbox. | Phiếu đã lưu vẫn còn; route restore có kiểm tra. |
| Bản Release trên máy thật | SDK target và edge-to-edge. | Signing, camera và safe area. | Không lỗi chỉ có trên thiết bị hoặc bản phân phối. |

### 16.1. Không dùng screenshot làm kiểm thử duy nhất

Screenshot có thể cho thấy CTA không bị che trong một trạng thái, nhưng không xác nhận:

- Field cuối có thể nhận focus bằng keyboard/TalkBack/VoiceOver hay không.
- Keyboard animation có làm nhảy layout hoặc sai touch target không.
- CTA có thể nhấn được khi nhập liệu bằng bàn phím phần cứng không.
- Inset có bị cộng dồn sau 20 lần mở/đóng IME không.
- Sau khi bấm Lưu, repository có thực sự ghi transaction hay không.

Kết hợp **layout/screenshot test**, UI automation, kiểm thử accessibility và chạy thủ công trên phần cứng thực với keyboard/SDK native.

## 17. Tình huống xuyên suốt: biên nhận giao hàng có camera và form

### 17.1. Bối cảnh

Một đội xây ứng dụng biên nhận giao hàng trên Android (Compose) và iOS (SwiftUI, có màn hình quét mã UIKit). Màn hình có:

- Ảnh camera/ảnh chứng từ phủ mép khi xem trước.
- Ô nhập số lượng và ghi chú tiếng Việt dài.
- Nút **“Lưu biên nhận”** ở vùng dưới.
- Thông báo **“Đã lưu trên thiết bị · Chờ đồng bộ”** khi không có mạng.
- Hỗ trợ iPhone có notch, Android gesture/3-button navigation, iPad Stage Manager và keyboard ngoài.

QA phát hiện năm vấn đề:

1. Trên Android gesture navigation, nút Lưu nằm sát mép dưới, khó bấm vì vùng cử chỉ.
2. Trên iPhone khi keyboard mở, ô ghi chú cuối bị che; người dùng không thể thấy lỗi validation.
3. Camera preview đẹp toàn màn hình nhưng nút Đóng bị cutout che khi xoay ngang.
4. Sau khi mở/đóng keyboard nhiều lần trên màn hình Android Views cũ, nội dung bị đẩy lên ngày càng cao.
5. Khi keyboard che CTA, nhân viên tưởng đã lưu và đóng app; phiếu chưa có trong DB dù UI có một thông báo sai lệch.

### 17.2. Phân tích theo tầng

| Vấn đề | Nguồn lỗi chính | Hướng xử lý |
| --- | --- | --- |
| 1 | Bottom inset/system gesture chưa xử lý. | Áp navigation/safe gestures insets vào vùng action đúng nơi; thử hai kiểu navigation. |
| 2 | Form không cuộn theo keyboard/focus. | ScrollView và safeAreaInset/keyboard avoidance; test validation/focus. |
| 3 | Controls bị đặt edge-to-edge cùng preview. | Chỉ preview full bleed, control tôn trọng cutout/safe area. |
| 4 | Listener lấy padding đã cộng từ lần trước. | Lưu initial padding và tính lại từ insets mới; kiểm tra consumption. |
| 5 | Event/transaction không được xác nhận nhưng UI báo thành công. | Phân tách input/CTA với use case; chỉ báo lưu khi DB/outbox commit. |

### 17.3. Sơ đồ phân tầng giao diện và dữ liệu

```mermaid
flowchart TB
    A["Window + safe area / system bars / keyboard"] --> B["Layout có scroll và CTA tương tác được"]
    B --> C["Người dùng nhập và chọn Lưu"]
    C --> D["Presentation Model kiểm tra dữ liệu"]
    D --> E["Repository ghi phiếu + outbox"]
    E -->|Local commit thành công| F["UI báo Chờ đồng bộ"]
    E -->|Thất bại| G["UI báo lỗi, cho Thử lại"]
    E --> H["Sync Engine"]
    H -->|Server ack| I["UI báo Đã đồng bộ"]
```

Điều quan trọng là **bố cục và nghiệp vụ có hợp đồng riêng**. Safe area giúp người dùng có thể nhấn nút; repository bảo đảm dữ liệu đã lưu; sync engine xác định đồng bộ theo xác nhận. Không tầng nào thay thế được tầng còn lại.

### 17.4. Tiêu chí nghiệm thu

| Mã | Tiêu chí | Phép thử |
| --- | --- | --- |
| AD-01 | CTA không bị system gestures/bars che. | Android 3-button/gesture và iPhone home indicator. |
| AD-02 | Field cuối thấy được khi keyboard mở. | Android IME khác nhau, iOS soft/hardware/floating keyboard. |
| AD-03 | Camera controls tránh cutout. | Xoay landscape trên thiết bị có notch/cutout. |
| AD-04 | Không double padding. | 20 chu kỳ keyboard open/close và đổi theme/orientation. |
| AD-05 | Trợ năng đầy đủ. | TalkBack/VoiceOver, chữ lớn, thứ tự focus và nút Lưu. |
| AD-06 | Lưu offline chính xác. | Tắt mạng, lưu rồi chấm dứt tiến trình; phiếu vẫn còn trong DB. |
| AD-07 | Không báo đồng bộ giả. | Kiểm tra trạng thái pending chỉ đổi khi có server ack. |
| AD-08 | Release hoạt động thật. | Thử trên iPhone/iPad/Android mục tiêu với SDK camera. |

## 18. Bài tập thực hành

**Đề bài:** xây dựng một màn hình “Tạo phiếu kiểm kê” trên Android và iOS. Giao diện gồm tiêu đề, ô chọn sản phẩm, ô số lượng, ghi chú nhiều dòng, nút chụp ảnh, CTA **“Lưu phiếu”** và thông báo kết quả. Sản phẩm phải hoạt động offline, hỗ trợ dark mode, bàn phím tiếng Việt, font lớn và thiết bị có cutout/home indicator.

Giả định kiểm thử:

- Android chạy Compose cho màn hình mới nhưng vẫn có một màn hình XML/Views cũ.
- iOS dùng SwiftUI, màn hình camera được nhúng từ UIKit.
- Người dùng có thể nhập trên iPad với keyboard nổi và chạy cửa sổ ở Stage Manager.
- Sau khi nhấn Lưu offline, phiếu phải tồn tại qua process termination, còn trạng thái **Synced** chỉ khi server xác nhận.

Hãy:

1. Vẽ bố cục phân biệt **background full bleed** với **các control cần safe area**, liệt kê các insets/guide cần xem ở từng nền tảng.
2. Tạo skeleton Compose sử dụng `Scaffold`, `innerPadding`, `consumeWindowInsets`, `imePadding` và vùng content có thể cuộn.
3. Tạo skeleton SwiftUI với `ScrollView`, `.safeAreaInset(edge: .bottom)`, `@FocusState` và một nút Lưu.
4. Mô tả cách màn hình Android Views cũ xử lý `WindowInsetsCompat` mà **không cộng dồn padding**; nếu parent đã xử lý, child nên làm gì?
5. Viết kế hoạch xử lý keyboard khi mở/đóng, thay đổi chiều cao, dùng keyboard phần cứng, xoay landscape và phóng to chữ.
6. Tách luồng sự kiện **SaveClicked** khỏi thay đổi layout và mô tả transaction DB/outbox, lỗi lưu và server acknowledgement.
7. Đề xuất ít nhất mười ca kiểm thử gồm safe area, dark mode, camera cutout, VoiceOver/TalkBack, keyboard nổi, release và process death.

### Gợi ý tự đối chiếu

- Đừng hard-code 24dp/34pt/300dp thành các khoảng cách cố định cho system bars hoặc keyboard.
- Vùng chụp ảnh/preview có thể phủ toàn màn hình; **nút Đóng/Chụp/Lưu** phải nằm trong vùng tương tác an toàn.
- Trên Compose, cần tránh áp `innerPadding` rồi cộng thêm system bars cho cùng vùng che; `imePadding` xử lý IME theo ngữ cảnh.
- Trên SwiftUI, `.ignoresSafeArea()` phù hợp cho background nhưng không nên áp cho toàn bộ form; `safeAreaInset` giúp bottom CTA và content phối hợp.
- Với UIKit, `safeAreaLayoutGuide` và `keyboardLayoutGuide` là cách bố trí tự thích ứng, tốt hơn tự đo chiều cao keyboard nếu nhu cầu cho phép.
- Khi font lớn và keyboard mở, content phải **scroll**, không thể ép mọi thứ vào chiều cao ban đầu.
- Chỉ hiển thị “Đã lưu trên thiết bị” sau local commit, và chỉ hiển thị “Đã đồng bộ” sau server ack.

## 19. Checklist trước khi phát hành

- [ ] Layout phân biệt rõ phần được phép edge-to-edge và nội dung phải tránh vùng hệ thống.
- [ ] Không hard-code chiều cao status bar, home indicator hoặc bàn phím.
- [ ] Android Compose có một chiến lược rõ cho Scaffold/window insets/IME, không chồng padding.
- [ ] Android Views dùng WindowInsetsCompat hoặc cơ chế tương thích, lưu padding gốc và xử lý callback idempotent.
- [ ] Đã kiểm tra gesture navigation, ba nút, status bar icons, cutout và chế độ landscape.
- [ ] SwiftUI dùng safe area/safeAreaInset/keyboard avoidance phù hợp, không lạm dụng ignoresSafeArea cho form.
- [ ] UIKit đặt nội dung theo safeAreaLayoutGuide và keyboardLayoutGuide hoặc cơ chế tương thích.
- [ ] Có vùng scroll và cơ chế focus cho field cuối khi IME hiện, kể cả chữ lớn.
- [ ] Keyboard phần cứng, floating keyboard, dictation và các thay đổi chiều cao đã được thử.
- [ ] Bottom sheet, snackbar, dialog, CTA và camera controls không bị system bars/keyboard che.
- [ ] Mọi nút hành động quan trọng có nhãn và vùng chạm đủ, có thể truy cập bằng VoiceOver/TalkBack.
- [ ] Đã thử nhiều cửa sổ, iPad Stage Manager, Android multi-window/foldable khi phù hợp.
- [ ] Đổi theme/orientation/IME không làm phát sinh giao dịch nghiệp vụ hoặc reset phiếu.
- [ ] Dữ liệu offline chỉ được báo đã lưu sau transaction bền vững; trạng thái sync có xác nhận backend.
- [ ] Có kịch bản chẩn đoán double padding và kiểm thử nhiều lần mở/đóng keyboard.
- [ ] Đã thử các biến thể trên thiết bị Android/iOS thật và bản Release.

**Ghi nhớ:** **safe area** và **window insets** là hợp đồng giữa nội dung ứng dụng với hình dạng cửa sổ, system UI và phương thức nhập. Edge-to-edge giúp tận dụng màn hình, nhưng control quan trọng vẫn phải tránh vùng bị che hoặc bị chiếm bởi cử chỉ hệ thống. Khi Android Compose/Views và iOS SwiftUI/UIKit đều xử lý insets ở đúng tầng, có vùng cuộn khi keyboard xuất hiện và giữ việc lưu dữ liệu trong repository độc lập với bố cục, ứng dụng sẽ dễ thao tác hơn, tiếp cận tốt hơn và an toàn hơn cho các giao dịch ngoại tuyến.
