# Theme, dark mode và tài nguyên dùng chung

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **theme**, **design token**, **tài nguyên dùng chung** và giá trị định dạng đặt trực tiếp trong một màn hình.
2. Tạo hệ màu sáng/tối có vai trò ngữ nghĩa, cùng kiểu chữ, kích thước, hình dạng và trạng thái tương tác nhất quán cho Android Jetpack Compose và iOS SwiftUI.
3. Tổ chức màu, chuỗi bản địa hóa, icon, ảnh và các biến thể tài nguyên theo dự án để tránh lặp và giảm chi phí bảo trì.
4. Hỗ trợ chế độ **theo hệ thống / sáng / tối**, thay đổi khi ứng dụng đang chạy, đồng thời phân biệt lựa chọn UI với dữ liệu cần lưu ngoại tuyến.
5. Kiểm thử tương phản, Dynamic Type, font scale, VoiceOver/TalkBack, hình ảnh, trạng thái lỗi và các tình huống chuyển nền, đa cửa sổ, phiên bản hệ điều hành khác nhau.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, giao diện là nơi người dùng thao tác với SDK gốc, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền trên Android/iOS. Một theme tốt không chỉ đổi màu nền thành đen khi trời tối: nó phải làm rõ **dữ liệu đã được lưu trên thiết bị hay đã đồng bộ với máy chủ**, giữ được khả năng đọc ở nhiều mức chữ, thích ứng hệ điều hành và đảm bảo hình ảnh/biểu tượng không mất ý nghĩa.

**Ý chính:** thiết kế theme theo **vai trò sử dụng** thay vì tô màu riêng từng màn hình. Sau đó ánh xạ các vai trò đó vào cơ chế tài nguyên của từng nền tảng và kiểm thử cả ánh xạ lẫn nội dung nghiệp vụ.

## 1. Theme và tài nguyên dùng chung là gì?

**Theme** là tập quyết định về cách ứng dụng thể hiện giao diện: màu, typography, shape, mức độ đậm nhạt, kích thước và đôi khi các quy tắc phản hồi/chuyển động. Trong ứng dụng khai báo, cây UI đọc theme và xây trạng thái hiển thị từ dữ liệu.

**Design token** là tên có ý nghĩa cho giá trị thiết kế. Thay vì khắp ứng dụng cùng ghi mã màu, đội thống nhất vai trò:

- **Primitive/foundation tokens:** màu gốc, thang khoảng cách, cỡ chữ, bo góc, độ cao, bán kính.
- **Semantic tokens:** `background`, `onBackground`, `surface`, `primary`, `onPrimary`, `error`, `onError`, trạng thái pending/success theo nghiệp vụ.
- **Component tokens:** chiều cao nút, padding thẻ phiếu, màu viền input, khoảng cách icon–nhãn; có thể phụ thuộc semantic tokens.

```mermaid
flowchart LR
    A["Giá trị gốc: palette, spacing scale"] --> B["Semantic tokens: surface, onSurface, error"]
    B --> C["Component tokens: Button, Card, StatusChip"]
    C --> D["Màn hình: Danh sách, Chi tiết, Quét mã"]
    E["Light / Dark / hệ thống"] --> B
    F["Trợ năng / kích thước chữ"] --> C
```

**Tài nguyên dùng chung** gồm nhiều loại hơn màu: chuỗi hiển thị được bản địa hóa, icon/vector, ảnh, font, âm thanh/haptic assets nếu cần, hình minh họa và định dạng trạng thái. Chúng được tổ chức trong Android `res/` hoặc iOS Asset Catalog/String Catalog và các lớp design system tương ứng.

### 1.1. Phân biệt giá trị nguyên thủy và vai trò ngữ nghĩa

| Cấp | Ví dụ | Nên dùng ở đâu? |
| --- | --- | --- |
| Primitive | `teal600 = #147A6A`, `space16 = 16dp`. | Bên trong hệ thống token, không hard-code khắp các screen. |
| Semantic | `actionPrimary`, `textPrimary`, `statusPending`. | Định nghĩa ý nghĩa nhất quán cho từng theme. |
| Component | `PrimaryButton.background`, `StatusBadge.border`. | Thành phần UI tái sử dụng. |
| Feature | “Đã lưu trên thiết bị”, “Chờ đồng bộ”, “Đã đồng bộ”. | Logic nghiệp vụ quyết định trạng thái; UI chọn token/label phù hợp. |

**Phản mẫu:** mọi chỗ có chữ “thành công” đều đặt thẳng `Color.Green`. Một sắc xanh hợp ở nền trắng có thể thiếu tương phản trên nền đen; ý nghĩa trạng thái cũng bị ràng buộc vào màu và khó hỗ trợ người dùng không phân biệt màu.

**Thiết kế tốt:** một trạng thái `Synced` được thể hiện bằng nhãn “Đã đồng bộ”, biểu tượng đúng ngữ nghĩa và màu semantic đã kiểm tra trên cả light/dark. Màu chỉ là **một trong nhiều kênh**.

## 2. Xây bảng màu sáng/tối có cấu trúc

### 2.1. Không chỉ đảo trắng thành đen

Dark mode không phải phép toán đảo màu từng pixel. Khi thay nền, cần xem lại:

- Tỷ lệ tương phản giữa chữ/icon và bề mặt phía sau.
- Độ nổi của các lớp bề mặt, card, dialog, input và thanh điều hướng.
- Màu của trạng thái warning/error/success/pending để giữ ý nghĩa.
- Ảnh, logo, biểu đồ, bản đồ hoặc ảnh PNG có nền cố định.
- Bóng đổ, đường viền, trạng thái disabled, focus và pressed.
- Màu của system status bar/navigation bar và các thành phần hệ thống nếu ứng dụng tự điều chỉnh.

| Vai trò | Theme sáng – ý định | Theme tối – ý định |
| --- | --- | --- |
| `background` | Nền sáng, độ chói vừa phải. | Nền tối đủ sâu, không mặc định phải là đen tuyệt đối. |
| `onBackground` | Chữ chính dễ đọc trên nền sáng. | Chữ sáng đủ tương phản trên nền tối. |
| `surface` | Lớp chứa thẻ, hộp thoại, vùng nhập. | Bề mặt phân tầng rõ với nền chung. |
| `onSurfaceVariant` | Chữ phụ/nhãn thứ cấp. | Chữ phụ vẫn đủ tương phản và không biến mất. |
| `primary`/`onPrimary` | Hành động chính và chữ/icon trên nút. | Có thể dùng sắc độ khác để nút không quá chói. |
| `error`/`onError` | Cảnh báo sai sót dễ nhận thấy. | Sắc độ lỗi thích hợp trên nền tối, không chỉ dựa vào màu. |
| `outline` | Ranh giới và trạng thái focus. | Viền đủ hiện trên bề mặt tối. |

Đặt tên `onPrimary` không có nghĩa đây là màu “chính thứ hai”; đó là màu **nội dung nằm trên nền primary**. Nếu thay `primary` mà không xem lại `onPrimary`, chữ trên button có thể mất tương phản.

### 2.2. Ví dụ ma trận trạng thái nghiệp vụ

Giả sử ứng dụng kiểm kê có bốn trạng thái:

| State nghiệp vụ | Nhãn bắt buộc | Icon gợi ý | Vai trò màu |
| --- | --- | --- | --- |
| `LocalPending` | “Đã lưu trên thiết bị · Chờ đồng bộ” | Đồng hồ/mũi tên chờ | `statusPending` |
| `Syncing` | “Đang đồng bộ” | Progress indicator | `statusInProgress` |
| `Synced` | “Đã đồng bộ” | Dấu kiểm | `statusSuccess` |
| `SyncFailed` | “Chưa đồng bộ được · Thử lại” | Biểu tượng cảnh báo | `statusError` |

**Bất biến nghiệp vụ:** UI không được đổi sang “Đã đồng bộ” chỉ vì người dùng chuyển từ light sang dark, vì app quay về foreground hay vì đã xếp hàng gửi. Chỉ hiển thị `Synced` khi repository có xác nhận phù hợp từ máy chủ.

### 2.3. Kiểm tra tương phản có căn cứ

Khi đánh giá, có thể dùng các tỷ lệ tham chiếu thường gặp từ WCAG: **4,5:1 cho chữ thông thường**, **3:1 cho chữ lớn**, và **3:1 cho nhiều thành phần đồ họa cần nhận biết** theo phạm vi áp dụng. Đây là mốc hỗ trợ đánh giá, không có nghĩa mọi thành phần của mọi nền tảng đều có cùng một điều kiện pháp lý. Hãy kiểm tra hướng dẫn trợ năng hiện hành và loại nội dung thực tế.

Thử **màu foreground trên đúng màu background**, bao gồm state disabled, selected, focused và overlay. Một màu riêng lẻ không có “tỷ lệ tương phản” nếu chưa xác định bề mặt phía sau.

## 3. Android: Theme và hệ tài nguyên của Jetpack Compose

Với Compose, ứng dụng thường dùng `MaterialTheme` để cung cấp `colorScheme`, `typography` và `shapes` cho cây `@Composable`. UI đọc các vai trò từ theme, thay vì tự gán màu cố định.

### 3.1. Tạo bảng màu sáng/tối Material 3

```kotlin
import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext

enum class AppearanceMode { SYSTEM, LIGHT, DARK }

// Các mã màu chỉ minh họa cấu trúc, phải đo lại contrast trước phát hành.
private val LightPalette = lightColorScheme(
    primary = Color(0xFF12695C),
    onPrimary = Color.White,
    background = Color(0xFFF7FAF8),
    onBackground = Color(0xFF1B2220),
    surface = Color.White,
    onSurface = Color(0xFF1B2220),
    error = Color(0xFFB3261E),
    onError = Color.White
)

private val DarkPalette = darkColorScheme(
    primary = Color(0xFF7DD8C4),
    onPrimary = Color(0xFF00382E),
    background = Color(0xFF101715),
    onBackground = Color(0xFFE0EAE6),
    surface = Color(0xFF18211E),
    onSurface = Color(0xFFE0EAE6),
    error = Color(0xFFFFB4AB),
    onError = Color(0xFF690005)
)

@Composable
fun InventoryTheme(
    mode: AppearanceMode = AppearanceMode.SYSTEM,
    useDynamicColor: Boolean = false,
    content: @Composable () -> Unit
) {
    val systemDark = isSystemInDarkTheme()
    val dark = when (mode) {
        AppearanceMode.SYSTEM -> systemDark
        AppearanceMode.LIGHT -> false
        AppearanceMode.DARK -> true
    }

    val context = LocalContext.current
    val colors = when {
        useDynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S ->
            if (dark) dynamicDarkColorScheme(context)
            else dynamicLightColorScheme(context)
        dark -> DarkPalette
        else -> LightPalette
    }
    MaterialTheme(colorScheme = colors, content = content)
}
```

**Điều kiện của ví dụ:** project cần thiết lập Compose và thư viện Material 3 phù hợp. Các màu trên là **mẫu cú pháp**, chưa được xác nhận tương phản cho mọi trạng thái; các vai trò không khai báo sẽ dùng giá trị mặc định từ cấu trúc `ColorScheme` nên cần rà soát đầy đủ khi thiết kế thật.

`dynamicDarkColorScheme`/`dynamicLightColorScheme` trên Android 12 (API 31) trở lên cho phép lấy bảng màu động dựa trên hệ thống khi được hỗ trợ. Nếu dùng dynamic color:

- Không kỳ vọng màu chủ đạo luôn trùng màu thương hiệu cố định.
- Đảm bảo logo, hình minh họa và các trạng thái nghiệp vụ vẫn dễ nhận biết.
- Có bảng màu dự phòng trên bản Android không hỗ trợ dynamic color.
- Kiểm tra lựa chọn sáng/tối của người dùng có tương tác đúng với dynamic color.

### 3.2. Component đọc vai trò thay vì mã hex

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun PendingDocumentCard(
    documentTitle: String,
    onOpen: () -> Unit
) {
    Surface(
        color = MaterialTheme.colorScheme.surface,
        contentColor = MaterialTheme.colorScheme.onSurface
    ) {
        Column(Modifier.padding(16.dp)) {
            Text(
                documentTitle,
                style = MaterialTheme.typography.titleMedium
            )
            Text(
                "Đã lưu trên thiết bị · Chờ đồng bộ",
                style = MaterialTheme.typography.bodyMedium
            )
            Button(onClick = onOpen) {
                Text("Mở phiếu")
            }
        }
    }
}
```

Trong bài minh họa, nhãn được viết trực tiếp để dễ đọc; ứng dụng thật phải đưa chuỗi hiển thị vào `strings.xml` và gọi `stringResource(...)`. `documentTitle` lấy từ state nghiệp vụ, không được đổi theo theme.

### 3.3. Nguồn của lựa chọn sáng/tối

Ứng dụng có thể cho người dùng ba lựa chọn:

- **Theo thiết bị (SYSTEM):** dùng cấu hình giao diện hiện tại của hệ thống.
- **Sáng (LIGHT):** ứng dụng ưu tiên light theme.
- **Tối (DARK):** ứng dụng ưu tiên dark theme.

Chọn **một nguồn sự thật** cho cấu hình này, thường là repository thiết lập lưu bằng Jetpack DataStore/Preferences hoặc cơ chế tương đương. UI quan sát nó như state và đưa vào `InventoryTheme(mode = ...)`. Ví dụ cấu trúc:

```kotlin
// Ví dụ giả định SettingsRepository cung cấp Flow<AppearanceMode>.
@Composable
fun AppRoot(settings: SettingsRepository) {
    val mode by settings.appearanceMode.collectAsStateWithLifecycle(
        initialValue = AppearanceMode.SYSTEM
    )
    InventoryTheme(mode = mode) {
        InventoryNavigation()
    }
}
```

Đoạn mã trên là **mẫu tích hợp**, không tự biên dịch độc lập: cần triển khai `SettingsRepository`, `InventoryNavigation` và import/dependency Lifecycle Compose. Bản thân việc ghi DataStore phải thực hiện **bất đồng bộ**, không chặn main thread. Nếu repository có giá trị trước khi Flow phát ra, tránh nhấp nháy theme khởi tạo bằng cách thiết kế splash/loading có chủ đích.

### 3.4. Resource qualifiers cho giao diện Android

Trong dự án có XML views hoặc thành phần native, Android còn hỗ trợ các thư mục tài nguyên theo cấu hình:

```text
app/src/main/res/
  values/colors.xml           # giá trị mặc định
  values-night/colors.xml     # biến thể cho night mode
  values/strings.xml          # ngôn ngữ mặc định
  values-vi/strings.xml       # chuỗi tiếng Việt
  drawable/                   # icon và ảnh chung
  drawable-night/             # hình chỉ nên dùng trong giao diện tối
  mipmap-*/                   # launcher icons theo cấu hình
```

`values-night` và `drawable-night` là cơ chế để Android **chọn tài nguyên theo chế độ UI**; chúng không thay trực tiếp bảng `MaterialTheme.colorScheme` đang được Compose cung cấp. Khi ứng dụng kết hợp Compose với XML Views, cần đảm bảo chúng đọc cùng **ý định theme**, kể cả nếu được ánh xạ bằng hai cơ chế khác nhau.

Ví dụ nội dung mặc định:

```xml
<!-- res/values/colors.xml -->
<resources>
    <color name="inventory_surface">#FFFFFF</color>
    <color name="inventory_text">#1B2220</color>
</resources>
```

Và biến thể:

```xml
<!-- res/values-night/colors.xml -->
<resources>
    <color name="inventory_surface">#18211E</color>
    <color name="inventory_text">#E0EAE6</color>
</resources>
```

**Không trộn tùy tiện** `colorResource(...)` với `MaterialTheme.colorScheme` khi cả hai cùng muốn biểu diễn vai trò `surface`: rất dễ xuất hiện hai bề mặt gần giống nhưng lệch màu giữa màn hình Compose và View. Nên định nghĩa một quy tắc ánh xạ dễ review từ design tokens sang hai phía.

### 3.5. Status bar, navigation bar và quyền kiểm soát hệ thống

Theme của một `Composable` không tự bảo đảm các biểu tượng status bar luôn dễ nhìn. Khi app dùng edge-to-edge, thanh hệ thống trong suốt hoặc nền thay đổi theo cuộn, cần kiểm tra chế độ icon sáng/tối, vùng inset, scrim và tương phản theo API Android được dự án hỗ trợ. Không dùng cách thay màu hệ thống quá cũ nếu ứng dụng đặt target mới mà chưa kiểm tra hành vi edge-to-edge hiện hành.

Kiểm thử cả khi bàn phím xuất hiện, chế độ cử chỉ và ba nút điều hướng, đặc biệt với nền động, dialog hoặc màn hình camera.

## 4. iOS: SwiftUI, Color Scheme và Asset Catalog

SwiftUI có các màu/kiểu chữ **ngữ nghĩa** như `.primary`, `.secondary` và các environment values để thích ứng giao diện. Với màu thương hiệu hoặc status riêng, nên khai báo trong **Asset Catalog** có biến thể Any/Dark thay vì hard-code một mã hex ở mỗi màn hình.

### 4.1. Tạo Color Set theo ngữ nghĩa

Trong `Assets.xcassets`, ứng dụng có thể tạo:

```text
Assets.xcassets/
  BrandPrimary.colorset/          # Any / Dark
  SurfaceCanvas.colorset/         # Any / Dark
  TextOnBrand.colorset/           # Any / Dark
  StatusPending.colorset/         # Any / Dark
  StatusSuccess.colorset/         # Any / Dark
  StatusError.colorset/           # Any / Dark
  InventoryMark.imageset/         # asset có biến thể nếu cần
```

Các tên trên là **quy ước ví dụ**, cần thống nhất và review trong design system. Khi có cùng tên color set với biến thể Any/Dark, iOS chọn giá trị phù hợp theo trait collection đang áp dụng. Mặc định có thể bổ sung biến thể phù hợp với cấu hình accessibility nếu dự án cần và SDK hỗ trợ.

### 4.2. SwiftUI dùng semantic colors và asset colors

```swift
import SwiftUI

struct LocalPendingCard: View {
    let documentTitle: String

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(documentTitle)
                .font(.headline)
                .foregroundStyle(.primary)

            Label(
                "Đã lưu trên thiết bị · Chờ đồng bộ",
                systemImage: "clock.arrow.circlepath"
            )
            .font(.subheadline)
            .foregroundStyle(Color("StatusPending"))
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color("SurfaceCanvas"))
        .clipShape(RoundedRectangle(cornerRadius: 14))
    }
}
```

`Color("StatusPending")` tham chiếu đến Color Set đã định nghĩa; `.primary` là màu nội dung theo ngữ cảnh hệ thống. Trong ứng dụng thật, chuỗi cần bản địa hóa, trạng thái nên do model cung cấp, và icon cần được thử trên các bản iOS mục tiêu. Đừng dựa riêng vào `foregroundStyle(Color(...))` để truyền nghĩa “đang chờ”: `Label` có cả nhãn lẫn icon.

### 4.3. Cho người dùng chọn System / Light / Dark

SwiftUI có `@Environment(\.colorScheme)` để **đọc** chế độ màu hiện tại, và `.preferredColorScheme(...)` để khai báo lựa chọn ưu tiên cho phần giao diện phù hợp. Ví dụ dưới là **một ứng dụng SwiftUI độc lập**, không đặt thêm `@main` thứ hai nếu project đã có entry point:

```swift
import SwiftUI

enum AppearanceChoice: String, CaseIterable, Identifiable {
    case system, light, dark

    var id: String { rawValue }

    var preferredScheme: ColorScheme? {
        switch self {
        case .system: return nil
        case .light: return .light
        case .dark: return .dark
        }
    }
}

@main
struct InventoryApp: App {
    @AppStorage("appearanceChoice")
    private var appearanceChoice = AppearanceChoice.system.rawValue

    var body: some Scene {
        WindowGroup {
            InventorySettings(appearanceChoice: $appearanceChoice)
                .preferredColorScheme(
                    AppearanceChoice(rawValue: appearanceChoice)?
                        .preferredScheme
                )
        }
    }
}

struct InventorySettings: View {
    @Binding var appearanceChoice: String

    var body: some View {
        Form {
            Picker("Giao diện", selection: $appearanceChoice) {
                Text("Theo hệ thống").tag("system")
                Text("Sáng").tag("light")
                Text("Tối").tag("dark")
            }
        }
    }
}
```

`@AppStorage` dùng cho thiết lập đơn giản dựa trên UserDefaults, **không** dùng lưu mật khẩu, token bí mật hoặc phiếu nghiệp vụ. Khi có nhiều scene, thay đổi một thiết lập dùng chung có thể khiến nhiều cửa sổ đổi giao diện; nếu sản phẩm muốn mỗi cửa sổ có sở thích riêng, phải thiết kế owner và nơi lưu theo scene thay vì dùng một khóa toàn app.

Khi app kết hợp UIKit/SwiftUI, `overrideUserInterfaceStyle` trên `UIViewController`/`UIWindow` có thể tương tác với lựa chọn SwiftUI. Tránh hai nơi cùng cưỡng ép các giá trị khác nhau; xác định **một nguồn sở thích** và ánh xạ nhất quán.

### 4.4. UIKit và Dynamic UIColor

Thành phần UIKit có thể lấy màu từ Asset Catalog hoặc các màu semantic như:

```swift
import UIKit

final class ReceiptViewController: UIViewController {
    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground

        let label = UILabel()
        label.text = "Đã lưu trên thiết bị"
        label.textColor = .label
        label.font = .preferredFont(forTextStyle: .body)
        label.adjustsFontForContentSizeCategory = true
        label.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(label)
        NSLayoutConstraint.activate([
            label.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            label.centerYAnchor.constraint(equalTo: view.centerYAnchor)
        ])
    }
}
```

`UIColor.label` và `UIColor.systemBackground` là màu động theo môi trường hiện tại. Nếu vẽ đồ họa vào bitmap/cache thủ công hoặc chuyển một UIColor động thành giá trị cố định một lần, cần xử lý thay đổi trait phù hợp; không giả định dữ liệu bitmap đã render sẽ tự đổi màu khi Dark Mode đổi.

## 5. Tài nguyên chung: màu, icon, ảnh, chuỗi và font

Một design system có thể được chia sẻ ở **mức đặc tả**, trong khi mỗi nền tảng sử dụng cách đóng gói tài nguyên riêng:

| Loại tài nguyên | Android | iOS | Điều phải đồng nhất |
| --- | --- | --- | --- |
| Màu và theme | Compose Material 3, `values/colors.xml`, `values-night`. | SwiftUI semantic colors, Asset Catalog Color Sets. | Vai trò và ý nghĩa, không nhất thiết mã RGB giống tuyệt đối. |
| Chuỗi hiển thị | `res/values/strings.xml`, `values-vi`, `stringResource`. | String Catalog hoặc `Localizable.strings`, `Text`/localization APIs. | Nội dung, tham số, số nhiều, hỗ trợ ngôn ngữ. |
| Icon | Vector drawable, Material icons hoặc asset đã phê duyệt. | SF Symbols hoặc image assets. | Ý nghĩa, kích thước chạm và trợ năng; không ép hai nền tảng giống từng pixel. |
| Ảnh/logo | `drawable`, các qualifier và image loader. | `Assets.xcassets`, image sets. | Khả năng hiển thị trên nền sáng/tối và asset licensing. |
| Typography | `MaterialTheme.typography`, `sp`, font resources. | Text styles `.body`, `.headline`, Dynamic Type, font assets. | Cấp bậc chữ, khả năng đọc, hỗ trợ font tăng cỡ. |
| Khoảng cách/shape | `Dp`, design-system objects, Material shapes. | SwiftUI padding/shape tokens, Assets nếu có. | Nhịp bố cục và tính nhất quán, nhưng tôn trọng idiom nền tảng. |
| Animation/haptics | Compose animations + Android haptic APIs. | SwiftUI animation + UIKit haptic APIs. | Mục đích phản hồi, giới hạn chuyển động và khả năng tắt. |

### 5.1. Chuỗi bản địa hóa là tài nguyên, không phải logic theme

Ví dụ trên Android:

```xml
<!-- res/values/strings.xml -->
<resources>
    <string name="sync_pending">Saved on device · Waiting to sync</string>
    <string name="sync_failed">Could not sync · Try again</string>
    <string name="open_document">Open document</string>
</resources>
```

```xml
<!-- res/values-vi/strings.xml -->
<resources>
    <string name="sync_pending">Đã lưu trên thiết bị · Chờ đồng bộ</string>
    <string name="sync_failed">Chưa đồng bộ được · Thử lại</string>
    <string name="open_document">Mở phiếu</string>
</resources>
```

Đối với giao diện Compose:

```kotlin
@Composable
fun PendingStatusText() {
    Text(
        text = stringResource(R.string.sync_pending),
        style = MaterialTheme.typography.bodyMedium
    )
}
```

Đoạn ví dụ giả định đã import `stringResource`, `Text`, `MaterialTheme` và `R` thuộc module ứng dụng. Chuỗi số lượng cần dùng cơ chế **pluralization** tương ứng, không nối số với một câu tiếng Anh rồi mong nó tự đúng mọi ngôn ngữ.

Trên iOS có thể dùng **String Catalog** và `Text("sync_pending")` khi khóa localization đã được cấu hình phù hợp. Một chuỗi chỉ đổi do locale, **không nên đổi ý nghĩa do dark mode**.

### 5.2. Icon và ảnh có biến thể theo nền

Khi thiết kế icon:

- Ưu tiên icon đơn sắc **tô màu theo semantic foreground** nếu phù hợp; một vector/icon có thể dùng cả hai chế độ.
- Dùng biến thể ảnh sáng/tối khi nội dung có nền hoặc nét cố định, ví dụ logo nhiều màu, hình minh họa, ảnh marketing.
- Tránh dùng ảnh chụp màn hình dạng PNG có cả nền trắng và chữ đen trong một màn hình tối mà không có thiết kế chủ đích.
- Kiểm tra hình ảnh có transparency, hiệu ứng viền/bóng hoặc anti-aliasing khó thấy trên dark surface.
- Không chỉ đổi asset dựa trên một Boolean toàn cục nếu một scene được ép light và scene khác được ép dark.

**Không tự ý đảo màu ảnh chụp sản phẩm hoặc ảnh từ camera.** Đó là nội dung dữ liệu thực, không phải thành phần trang trí; đảo màu có thể sai thông tin hàng hóa hoặc bằng chứng giao hàng.

### 5.3. Trạng thái icon và accessibility

Một biểu tượng dấu kiểm chỉ nên ẩn khỏi accessibility tree nếu đã có **nhãn tương đương**. Nếu icon đứng một mình và thực hiện hành động, phải có mô tả có ý nghĩa như “Mở cài đặt giao diện”, không chỉ “Biểu tượng bánh răng”.

Ví dụ SwiftUI:

```swift
Label("Đã đồng bộ", systemImage: "checkmark.circle.fill")
    .accessibilityLabel("Phiếu đã đồng bộ")
```

Ở Android Compose, icon trang trí có thể dùng `contentDescription = null` khi text kế bên đã truyền đủ ý nghĩa; icon hành động cần `contentDescription` được bản địa hóa.

## 6. Typography, spacing, shape và giao diện thích ứng

Dark mode thường được chú ý nhất, nhưng một **theme** thiếu typography/spacing đồng bộ vẫn tạo UI khó dùng. Khi người dùng bật chữ lớn hoặc thiết bị thay đổi kích thước, một card đang đẹp có thể bị cắt nhãn trạng thái và mất nút “Thử lại”.

### 6.1. Xây thang typography

| Vai trò | Mục đích | Android/Compose | iOS/SwiftUI |
| --- | --- | --- | --- |
| Tiêu đề màn hình | Phân biệt nơi người dùng đang ở. | `headlineMedium` hoặc vai trò hợp lý. | `.title`/`.headline`. |
| Tiêu đề phiếu/thẻ | Nêu đối tượng chính. | `titleMedium`. | `.headline`. |
| Nội dung thao tác | Mô tả, nút, kết quả. | `bodyMedium`/`bodyLarge`. | `.body`. |
| Nhãn phụ | Thời điểm, metadata ít quan trọng hơn. | `labelMedium`/`bodySmall` khi vẫn đọc được. | `.subheadline`/`.caption` theo ngữ cảnh. |

**Android:** dùng `sp` cho chữ và ưu tiên Material typography; tránh lấy `dp` làm kích thước chữ hoặc cố định chiều cao card chỉ vừa một dòng. **iOS:** dùng Dynamic Type/text styles, hỗ trợ co giãn bố cục; nếu cần font riêng, áp dụng cơ chế scaling phù hợp.

Một chữ nhỏ có tỷ lệ tương phản cao vẫn có thể khó đọc; kiểm tra đồng thời **kích thước, khoảng cách dòng, khả năng zoom và ngữ cảnh sử dụng**.

### 6.2. Khoảng cách và hình dạng

Token khoảng cách ví dụ: 4, 8, 12, 16, 24, 32 đơn vị thiết kế. Đội nên dùng thang có ý nghĩa, không phải để mọi chỗ đều dùng 16 bất kể nội dung.

```kotlin
// Android: ví dụ thang spacing để tái sử dụng.
object InventorySpacing {
    val xSmall = 4.dp
    val small = 8.dp
    val medium = 16.dp
    val large = 24.dp
}
```

Trong SwiftUI, có thể định nghĩa các hằng số `CGFloat` theo cùng vai trò, nhưng không nhất thiết sao chép mọi giá trị pixel 1:1 vì iOS và Android có idiom bố cục, mật độ và hành vi accessibility khác nhau.

Khi tăng cỡ chữ, **cho phép card phát triển chiều cao**, tránh ép nội dung vào một khung cố định. Kiểm tra nút điều khiển đủ diện tích chạm; đừng đánh đổi khả năng sử dụng chỉ để đạt bố cục giống mockup.

### 6.3. Shape và độ nổi

Card có thể dùng hình bo góc, viền và bề mặt phân tầng. Dark mode thường làm bóng đổ khó nhận thấy; có thể cần thay bằng ranh giới surface/outline rõ ràng. Tuy nhiên không nên tạo quá nhiều cấp bóng và màu gần nhau: người dùng khó nhận biết thứ tự ưu tiên nội dung.

Đối với input đang focus, lỗi nhập hoặc disabled, cần cả **trạng thái hình học/viền/icon và nhãn**, không chỉ thay sắc màu.

## 7. Dark mode, trợ năng và chuyển động

### 7.1. Không được truyền nghĩa chỉ bằng màu

Người dùng có thể:

- Không phân biệt một số màu.
- Sử dụng VoiceOver, TalkBack hoặc tăng độ tương phản hệ thống.
- Bật Dynamic Type/font scale lớn.
- Bật Reduce Motion.
- Dùng màn hình độ sáng thấp ngoài trời hoặc ban đêm.

Với phiếu cần đồng bộ, nhãn **“Chờ đồng bộ”** vẫn phải xuất hiện hoặc được đọc bởi screen reader. Khi trạng thái thay đổi sang lỗi, cần thông báo phù hợp nếu là sự kiện quan trọng, nhưng tránh lạm dụng live announcement gây liên tục ngắt lời.

### 7.2. Kiểm tra các chế độ trợ năng liên quan

| Chế độ | Rủi ro thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Font lớn/Dynamic Type | Chữ tràn, nút biến mất, dialog cắt nội dung. | Tăng cỡ chữ tối đa hợp lý; thử trên thiết bị và nhiều kích thước. |
| Tương phản tăng | Semantic token không đáp ứng khi dùng màu tùy chỉnh. | So sánh foreground/background từng trạng thái; bổ sung biến thể khi cần. |
| VoiceOver/TalkBack | Icon/label trùng lặp, thứ tự đọc sai, trạng thái không được thông báo. | Duyệt toàn bộ luồng lưu/đồng bộ bằng trình đọc màn hình. |
| Reduce Motion | Chuyển cảnh hoặc shimmer gây khó chịu. | Giảm hiệu ứng trang trí, giữ phản hồi cần thiết bằng nhãn/progress. |
| Differentiate Without Color | Success/error chỉ khác xanh/đỏ. | Cung cấp icon, text hoặc pattern độc lập màu. |
| Dark Mode trong môi trường sáng mạnh | Text nhạt hoặc viền mờ khó nhìn. | Thử trên độ sáng màn hình và ánh sáng khác nhau. |

Không giả định Material 3/SwiftUI sẽ tự giải quyết toàn bộ accessibility nếu sản phẩm thêm custom color, component và biểu đồ riêng.

### 7.3. Animation và haptic là tùy chọn, không thay nội dung

Khi theme đổi, có thể dùng một chuyển tiếp nhẹ nếu không gây giật hoặc mất phương hướng. Nhưng một thay đổi màu nền **không cần** làm chạy lại animation nghiệp vụ, khởi tạo request hay phát haptic như thể người dùng vừa lưu phiếu.

Nếu app có shimmer “Đang đồng bộ” hoặc progress animation:

- Ngừng khi công việc hoàn tất hoặc thất bại.
- Tôn trọng Reduce Motion và tiết kiệm pin.
- Giữ nhãn trạng thái rõ ràng, không bắt người dùng suy kết quả từ animation.

## 8. Cơ chế thay đổi giao diện khi ứng dụng đang chạy

### 8.1. Một nguồn sở thích, nhiều nơi tiêu thụ

```mermaid
flowchart TD
    A["Hệ thống hoặc lựa chọn người dùng"] --> B["Appearance settings repository"]
    B --> C["Ứng dụng Android: Compose MaterialTheme"]
    B --> D["Ứng dụng iOS: SwiftUI color scheme"]
    C --> E["Component và Resource Android"]
    D --> F["Component và Asset Catalog iOS"]
    G["Repository dữ liệu nghiệp vụ"] --> H["State: pending / synced / failed"]
    H --> E
    H --> F
```

Sơ đồ biểu thị **mẫu kiến trúc chung ở hai nền tảng**, không phải một repository hoặc tiến trình runtime duy nhất được dùng trực tiếp cho cả app Android và iOS. Dự án native có thể hiện thực settings riêng, cùng tuân theo một đặc tả design token.

Ở cả hai hệ:

1. Đọc lựa chọn người dùng từ nguồn thiết lập.
2. Nếu chọn SYSTEM, theo cấu hình màu của OS; nếu chọn LIGHT/DARK, áp dụng override ở phạm vi ứng dụng dự định.
3. Tính lại các semantic values phù hợp.
4. Cập nhật UI theo cơ chế framework mà **không tạo giao dịch nghiệp vụ mới**.
5. Khi app khởi động lại, khôi phục lựa chọn và render từ trạng thái hiện tại.

### 8.2. Không để đổi theme gây side effect không mong muốn

**Android Compose:** thay đổi `MaterialTheme` có thể làm composables recomposition. Mã trong composable nên mô tả UI; việc gọi mạng/ghi file cần đặt trong event handler, ViewModel hoặc effect được gắn identity và điều kiện rõ ràng.

**SwiftUI:** một thay đổi `colorScheme` có thể dẫn tới cập nhật `body`. Không để việc tính lại `body` tạo task mới không kiểm soát hoặc reset state của màn hình.

**Hai nền tảng:** nếu giao diện thay đổi khi người dùng quay về foreground sau khi chỉnh Dark Mode trong Settings, hãy đối chiếu màu và resource; không phải mọi foreground event đều buộc phải reload dữ liệu server.

### 8.3. Multi-window và state scope trên iPad

SwiftUI `WindowGroup` có thể có nhiều cửa sổ. Nếu dùng một lựa chọn theme toàn app qua `@AppStorage`, các cửa sổ thường cần phản ánh cùng sở thích. Nếu sản phẩm cho phép **mỗi scene chọn giao diện riêng**, phải có state/restore theo scene và không dùng một global bool để ép mọi cửa sổ.

Android có thể chạy nhiều cửa sổ/hoạt động trong một số chế độ; mỗi Activity/Compose tree nên đọc cài đặt và cấu hình hiện tại đúng ngữ cảnh. Không giữ một `Context` Activity cũ trong singleton chỉ để lấy màu.

### 8.4. Dữ liệu offline không phụ thuộc theme

Một phiếu offline cần được lưu trong repository/database, không giữ duy nhất trong state UI hoặc giá trị theme. Dù người dùng đổi chế độ sáng/tối, kết quả nghiệp vụ không đổi:

```text
Repository: Document #42 = LocalPending
   ↙                                ↘
Light UI                         Dark UI
"Chờ đồng bộ"                     "Chờ đồng bộ"
icon chờ + màu phù hợp           icon chờ + màu phù hợp
```

Khi máy chủ xác nhận, repository mới chuyển trạng thái thành `Synced`, và cả hai theme hiển thị nhãn/icon thành công theo palette tương ứng.

## 9. Tổ chức design system dùng chung theo dự án

### 9.1. Cấu trúc tham khảo

Một dự án có thể áp dụng cấu trúc khái niệm:

```text
Design specification
  tokens/
    color-roles
    typography-roles
    spacing-scale
    shapes
    state-semantics
  components/
    PrimaryButton
    DocumentCard
    SyncStatus

Android app
  theme/             # ColorScheme, Typography, Shapes
  ui/components/     # Composables tái sử dụng
  res/               # Strings, icons, images, XML resources

iOS app
  DesignSystem/      # SwiftUI components / theme adapters
  Assets.xcassets/   # Color Sets, Image Sets
  Localizable/       # String Catalog hoặc resources bản địa hóa
```

Đây là **sơ đồ tổ chức minh họa**, không phải yêu cầu tạo chính xác những folder đó. Với một dự án nhỏ, có thể gom các thành phần vào ít file hơn; với dự án lớn, chia module/package theo feature hoặc design system.

### 9.2. Chia sẻ ở cấp nào?

| Cấp chia sẻ | Ví dụ | Lợi ích | Rủi ro nếu áp dụng máy móc |
| --- | --- | --- | --- |
| **Đặc tả design token** | Vai trò màu, spacing, typography, trạng thái. | Hai nền tảng giữ ý nghĩa chung. | Ép đúng mã RGB/pixel khiến UI không hợp idiom hệ điều hành. |
| **Tài nguyên nguồn** | Logo, minh họa, file vector gốc được cấp phép. | Dễ cập nhật thương hiệu. | Asset cần xuất và tối ưu theo kích thước/định dạng mỗi nền tảng. |
| **Component API** | `SyncStatus(state)`, `PrimaryAction`. | Giao tiếp UI nhất quán. | Component native cần xử lý gesture, accessibility riêng. |
| **Logic nghiệp vụ** | State machine pending/synced/failed. | Tính đúng của trạng thái độc lập theme. | Không nên chứa mã UI/native ở domain chung. |
| **Mã runtime chung** | Flutter widgets, React Native components hoặc Kotlin Multiplatform phù hợp. | Giảm trùng lặp trong kiến trúc được chọn. | Bridge/plugin, phiên bản OS và theme native vẫn có khác biệt. |

Giữ **ngữ nghĩa** chung quan trọng hơn ép một UI Android và iOS giống từng pixel. Ví dụ Android Material 3 hỗ trợ dynamic color, còn iOS có semantic system colors và SF Symbols; cả hai có thể đáp ứng cùng một vai trò thiết kế theo cách riêng.

### 9.3. Đặt tên và quản trị token

- Dùng tên theo ý nghĩa: `surface`, `textMuted`, `statusPending`; tránh `green500` làm API duy nhất cho UI.
- Quy định trạng thái nào được dùng token nào; **không để mỗi feature tự chọn màu lỗi**.
- Có ảnh mẫu cả light/dark, bảng tương phản và reviewer chịu trách nhiệm khi token đổi.
- Khi xóa/đổi tên asset, tìm tất cả chỗ sử dụng và cập nhật test; thiếu asset có thể khiến UI bị trống hoặc fallback khó thấy.
- Ghi rõ token nào do OS cung cấp (semantic colors) và token nào do sản phẩm kiểm soát.
- Tài nguyên chứa logo, font và hình minh họa phải có quyền sử dụng/phân phối thích hợp.

Một thay đổi token trung tâm có thể ảnh hưởng hàng chục màn hình, vì vậy cần **kiểm thử hồi quy bằng ảnh và kiểm thử chức năng** trước khi phát hành.

## 10. Khi dùng Flutter hoặc React Native, theme có khác không?

Giải pháp đa nền tảng thường có **một lớp theme dùng chung trong runtime framework**, nhưng những phần native vẫn cần cấu hình nhất quán.

### 10.1. Flutter

Flutter cung cấp `ThemeData`, `ColorScheme` và `ThemeMode` cho Material UI. Một cách dựng khái niệm:

```dart
MaterialApp(
  themeMode: ThemeMode.system,
  theme: ThemeData(
    colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF12695C)),
  ),
  darkTheme: ThemeData(
    colorScheme: ColorScheme.fromSeed(
      seedColor: const Color(0xFF7DD8C4),
      brightness: Brightness.dark,
    ),
  ),
  home: const InventoryHome(),
)
```

Ví dụ giả định có `InventoryHome` và import Flutter Material. Khi sản phẩm cho người dùng chọn System/Light/Dark, `themeMode` phải đọc từ settings state thay vì cố định `ThemeMode.system`. Plugin native camera, system bars và các màn hình iOS/Android native vẫn cần kiểm thử riêng.

### 10.2. React Native

React Native có thể theo dõi giao diện hệ thống bằng `useColorScheme`, sau đó ánh xạ vào một bộ token và theme provider do dự án tổ chức.

```tsx
import { useColorScheme, Text, View } from "react-native";

export function PendingBadge() {
  const scheme = useColorScheme();
  const isDark = scheme === "dark";
  const background = isDark ? "#18211E" : "#F7FAF8";
  const foreground = isDark ? "#E0EAE6" : "#1B2220";

  return (
    <View style={{ backgroundColor: background, padding: 12 }}>
      <Text style={{ color: foreground }}>
        Đã lưu trên thiết bị · Chờ đồng bộ
      </Text>
    </View>
  );
}
```

Đây là **demo tối thiểu** để hiểu luồng theme, không phải cách tổ chức đề xuất cho ứng dụng lớn: mã màu nên nằm trong design tokens, state nghiệp vụ nên được truyền từ dữ liệu và các component native phải đồng bộ nếu có.

### 10.3. Cần đánh giá gì trước khi chọn đa nền tảng?

Một hệ theme dùng chung giúp tránh khác biệt màu và copy nhiều lần. Tuy nhiên vẫn cần kiểm tra:

- Native module và plugin camera/Photos có tạo UI riêng không?
- Có yêu cầu giữ giao diện theo Material trên Android nhưng theo idiom iOS trên iPhone?
- Chế độ Dynamic Color/semantic colors của hệ điều hành được hỗ trợ đến mức nào?
- Trợ năng và địa phương hóa của component tùy biến có nhất quán trên hai hệ không?
- Có thể kiểm thử light/dark, font scale, VoiceOver/TalkBack và bản Release trên thiết bị thật không?

Việc cùng dùng một framework không tự bảo đảm hai nền tảng có chất lượng dark mode tương đương.

## 11. Những lỗi thường gặp khi triển khai theme

| Lỗi | Triệu chứng | Cách sửa |
| --- | --- | --- |
| Hard-code màu trong màn hình | Chữ đen trên nền đen, card lệch màu khi đổi chế độ. | Dùng semantic color roles và bảng light/dark. |
| Chỉ thiết kế màu chủ đạo | Button đúng màu nhưng input, border, error và disabled khó đọc. | Kiểm kê toàn bộ state/component và kiểm tra từng cặp foreground–background. |
| Dùng màu làm ngôn ngữ duy nhất | Người dùng không biết phiếu đang chờ hay đã đồng bộ. | Thêm nhãn và icon; kiểm thử accessibility. |
| Chỉ cập nhật theme của SwiftUI/Compose | Status bar, native dialog hoặc SDK view giữ màu sai. | Kiểm tra bridge, system UI, assets và component ngoài framework. |
| Lưu lựa chọn theme trong một view tạm | Điều hướng/cold launch đưa app về màu mặc định. | Lưu setting ở scope phù hợp, khôi phục sớm và cấp cho toàn cây UI. |
| Đổi theme kích hoạt lại request | Mỗi lần bật dark lại gửi dữ liệu mạng hoặc lưu phiếu hai lần. | Tách render khỏi side effect; giữ stable identity và effect key hợp lý. |
| Chỉ kiểm tra ảnh trên light | Logo nền trắng thành mảng trắng khó thấy, chart mất legend. | Có assets hoặc xử lý riêng cho dark, kiểm thử ảnh và chart. |
| Quên localization | Màu/icon hợp lý nhưng nhãn trạng thái tiếng Việt bị cắt hoặc mất nghĩa. | Dùng localization resources, kiểm tra chuỗi dài và pluralization. |
| Tắt theme theo OS hoàn toàn | Không phản ánh lựa chọn SYSTEM, gây khó chịu khi hệ thống chuyển dark. | Có thiết kế ba chế độ và kiểm tra việc system change. |
| Hai nguồn cài đặt trái nhau | UIKit áp dark nhưng SwiftUI view ép light; iPad hai cửa sổ khác nhau ngoài ý muốn. | Chọn owner duy nhất và xác định override theo app/scene. |

### 11.1. Điều tra lỗi “dark mode vừa đổi thì app bị mất trạng thái”

Không kết luận theme trực tiếp làm mất dữ liệu. Đặt câu hỏi:

1. Có **Activity recreation** (Android) hoặc thay đổi identity/cây view (SwiftUI) không?
2. Dữ liệu nào đang ở `remember`/`@State`, dữ liệu nào đã ghi vào repository?
3. State UI có thể restore được không, có dùng `rememberSaveable` hoặc state restoration thích hợp?
4. Có effect chạy lại vì tham số/identity thay đổi và gửi request trùng không?
5. Ứng dụng có dùng `AppStorage`/DataStore nhưng đọc giá trị bất đồng bộ khiến theme nhấp nháy lúc khởi động không?
6. Nền và màu chữ của một SDK native có khác theme của Compose/SwiftUI không?

**Nguyên tắc:** chức năng lưu phiếu phải đúng ngay cả khi người dùng đổi theme, chuyển nền, mất mạng hoặc bị hệ điều hành chấm dứt tiến trình. Theme là **trạng thái trình bày** và không được làm thay đổi giao dịch nghiệp vụ.

## 12. Quy trình xây, review và kiểm thử theme

### 12.1. Quy trình thực hiện

1. **Kiểm kê màn hình và trạng thái**: danh sách, chi tiết, form, camera, màn hình quyền, lỗi, loading, offline, đồng bộ.
2. **Định nghĩa semantic token**: background, surface, content, action, error, pending, success, disabled, outline.
3. **Lập hai palette** light/dark; xác định hệ thống/brand override và dynamic color nếu dùng.
4. **Tạo component dùng chung**: button, card, field, status badge và progress indicator đọc token.
5. **Bản địa hóa chuỗi/icon**, chuẩn hóa tên asset và bổ sung biến thể dark khi cần.
6. **Tạo giao diện cài đặt** cho chế độ System/Light/Dark và nguồn lưu ở scope thích hợp.
7. **Kiểm tra trợ năng**: tương phản, font lớn, screen reader, Reduce Motion, khác biệt không chỉ bằng màu.
8. **Chạy kiểm thử device và Release**, quan sát cả UI native lẫn component của framework.
9. **Review diff và ảnh mẫu** ở light/dark, kiểm tra không phát sinh side effect khi đổi theme.

### 12.2. Ma trận kiểm thử đề xuất

| Tình huống | Android | iOS | Kết quả mong đợi |
| --- | --- | --- | --- |
| Hệ thống ở Light, app chọn SYSTEM | Compose áp light, XML views cùng ý định. | SwiftUI/UIColor áp light. | Nền, chữ, icon và native component cùng chế độ. |
| Hệ thống chuyển Dark khi app đang mở | Recomposition hoặc configuration change được xử lý. | Scene/view nhận trait/color scheme mới. | Không mất phiếu, không gửi request dư, không tràn chữ. |
| App chọn DARK nhưng OS Light | Cấu hình theme ứng dụng ưu tiên dark. | `preferredColorScheme` hoặc cơ chế UIKit phù hợp. | App thể hiện dark nhất quán theo phạm vi thiết kế. |
| Android 12+ dynamic color | Có màu động nếu chọn; palette dự phòng khi không hỗ trợ. | Không áp dụng trực tiếp cơ chế Android. | Semantic roles và contrast được bảo toàn. |
| Chữ lớn / font scale cao | Text không cắt trên card/button. | Dynamic Type không che hành động. | Đọc, cuộn và xác nhận thao tác được. |
| VoiceOver / TalkBack | Icon hành động có description. | Trạng thái Label được đọc đúng. | “Đã đồng bộ” không chỉ được biểu đạt bằng màu. |
| Mất mạng giữa lúc lưu | Đọc state local, không đổi thành synced giả. | Tương tự. | Nhãn pending tồn tại trong cả hai theme. |
| Chuyển nền và quay lại sau đổi giao diện OS | Kiểm tra cấu hình/theme mới. | Kiểm tra colorScheme/trait của scene. | Theme đúng mà không reset route hoặc dữ liệu. |
| Ảnh logo / chart / map | Biến thể light/dark, legend dễ đọc. | Asset catalog và native view phù hợp. | Không biến mất nội dung và không đảo ảnh chứng cứ. |
| Debug và Release trên thiết bị thật | Không dựa vào debug-only theme. | Archive/TestFlight giữ resources. | Không thiếu asset, font hoặc lộ dữ liệu qua log. |

### 12.3. Kiểm thử bằng ảnh có đủ không?

**Screenshot/snapshot tests** hữu ích để phát hiện đổi màu, lệch bố cục hoặc thiếu asset. Nhưng ảnh đẹp không chứng minh:

- VoiceOver/TalkBack đọc đúng.
- Tỷ lệ tương phản đạt mức yêu cầu khi có overlay/font lớn.
- State “Đã đồng bộ” được cập nhật đúng theo backend.
- DataStore/UserDefaults khôi phục lựa chọn sau cold launch.
- Tài nguyên camera hay tác vụ nền không bị khởi tạo lại khi đổi mode.

Vì vậy cần kết hợp **snapshot, unit test cho state/theme mapping, UI automation và thử thủ công trên thiết bị**.

### 12.4. Tiêu chí nghiệm thu đo được

Một feature có thể được nghiệm thu khi:

- Các semantic role bắt buộc có giá trị light/dark và cặp foreground/background được kiểm tra.
- Không có nhãn hoặc icon mang ý nghĩa nghiệp vụ chỉ thể hiện bằng màu.
- Không có màn hình quan trọng bị cắt nội dung ở mức chữ lớn được chọn để kiểm thử.
- Toàn bộ trạng thái nghiệp vụ (empty, loading, pending, success, error, disabled) được thử trong hai theme.
- Thay đổi theme và chuyển app background/foreground không làm mất dữ liệu hoặc tạo request/giao dịch lặp ngoài ý muốn.
- Asset, localization, crash/analytics metadata và tài nguyên của bản Release đủ để điều tra lỗi.

## 13. Tình huống xuyên suốt: ứng dụng kiểm kê offline

### 13.1. Bối cảnh

Một đội làm ứng dụng kiểm kê trên Android (Compose) và iOS (SwiftUI). Người dùng có thể:

- Xem danh sách phiếu, chụp ảnh sản phẩm và lưu phiếu khi mạng yếu.
- Chọn theo hệ thống, giao diện sáng hoặc tối.
- Nhận trạng thái **chờ đồng bộ**, **đang đồng bộ**, **đã đồng bộ** hoặc **lỗi đồng bộ**.
- Dùng ứng dụng ngoài trời, trong kho thiếu sáng và với chữ hệ thống cỡ lớn.

Hiện tại đội có những lỗi sau:

1. Khi Dark Mode bật, nhãn trạng thái pending có màu vàng quá nhạt trên card trắng của một SDK native.
2. Màn hình Compose dùng `MaterialTheme` còn một màn hình XML giữ nền trắng cố định.
3. Trên iPhone, logo chỉ có phiên bản nền đen nên gần như không thấy ở Dark Mode.
4. Sau khi người dùng đổi giao diện, một `.task` SwiftUI chạy lại và ghi đè state local pending bằng dữ liệu server cũ.
5. Ngôn ngữ tiếng Việt hiển thị “Đã lưu trên thiết bị · Chờ đồng bộ” thành hai dòng nhưng card lại chỉ cao cố định một dòng.

### 13.2. Phân tích và phương án sửa

| Lỗi | Tầng cần sửa | Cách chứng minh đã khắc phục |
| --- | --- | --- |
| 1. Pending khó thấy | Semantic color mapping ở native SDK/card. | Kiểm tra đúng background/content trong light/dark, có label và icon. |
| 2. XML lệch Compose | Hợp đồng theme giữa Compose và Android resources/theme. | Đi qua mọi màn hình ở cả hai mode; không có surface cố định vô ý. |
| 3. Logo mất | Image set với biến thể hoặc thiết kế logo dùng được hai nền. | Chụp screenshot trên iPhone light/dark và kiểm tra độ sắc nét. |
| 4. Request cũ ghi đè | ViewModel/repository và cancellation/versioning. | Gây response sai thứ tự; pending local vẫn được giữ đúng. |
| 5. Nhãn bị cắt | Typography, height và responsive layout. | Tăng font scale/Dynamic Type, không cắt nhãn hoặc nút. |

### 13.3. Quy ước trạng thái chung

```text
State nghiệp vụ         Ý nghĩa UI không đổi
----------------------------------------------------
LocalPending            Đã lưu trên thiết bị; chờ gửi
Syncing                 Đang gửi dữ liệu
Synced                  Máy chủ đã xác nhận
SyncFailed              Chưa gửi được; có thể thử lại

Theme SYSTEM/LIGHT/DARK  → chọn màu, bề mặt, icon/asset
Locale vi/en             → chọn chuỗi bản địa hóa
Font scale/Dynamic Type  → chọn bố cục có thể co giãn
```

Quy ước này giúp hai đội Android/iOS đồng bộ **ý nghĩa và hành vi**, ngay cả khi giao diện tuân thủ idiom riêng của từng hệ. Khi dữ liệu được tải lại sau foreground, repository mới quyết định trạng thái nghiệp vụ; theme chỉ định dạng kết quả đã có.

## 14. Bài tập thực hành

### Đề bài

Bạn là thành viên đội triển khai một ứng dụng di động ghi nhận đơn giao hàng trên Android và iOS. Ứng dụng dùng Jetpack Compose, SwiftUI và một SDK quét mã native. Sản phẩm hỗ trợ giao diện theo hệ thống/sáng/tối, lưu đơn offline, thông báo chờ đồng bộ và cần đạt trải nghiệm đọc tốt khi người dùng bật chữ lớn.

Các tình huống kiểm thử giả định:

- Người dùng lưu đơn #42 khi không có mạng; local DB xác nhận đã ghi nhưng máy chủ chưa nhận.
- Khi đang mở màn hình chi tiết, người dùng đổi chế độ OS từ Light sang Dark.
- Sau đó bật Dynamic Type/font scale lớn và quay lại app.
- Ứng dụng nhận response server cũ nói đơn #42 đã được đồng bộ ở phiên bản trước, còn ảnh mới vẫn pending.
- Native camera scanner hiển thị một dialog lỗi có màu chữ cố định.

**Yêu cầu:**

1. Vẽ hệ token ba tầng **primitive → semantic → component**, gồm ít nhất sáu semantic roles và cặp giá trị light/dark tương ứng.
2. Thiết kế một `SyncStatusBadge` cho bốn state `LocalPending`, `Syncing`, `Synced`, `SyncFailed` với text, icon và màu semantic riêng.
3. Viết phần khung `MaterialTheme` Android và SwiftUI Color Sets hoặc `preferredColorScheme` iOS; chỉ rõ cách người dùng chọn SYSTEM/LIGHT/DARK được lưu.
4. Liệt kê tài nguyên cần có trong Android `res/` và iOS Asset/String Catalog cho logo, trạng thái đồng bộ và chuỗi Việt/Anh.
5. Giải thích tại sao đổi Dark Mode **không được** kích hoạt giao dịch lưu mới hoặc cho phép response cũ đè state pending.
6. Đề xuất tối thiểu tám ca kiểm thử gồm light/dark, dynamic color, chữ lớn, VoiceOver/TalkBack, mất mạng, camera native, foreground và Release.

### Gợi ý tự đối chiếu

- Cặp `surface/onSurface` và `primary/onPrimary` cần được đánh giá trên nền thật; chỉ chọn một màu đẹp là chưa đủ.
- `SyncStatusBadge` phải thể hiện **text/icon**, không chỉ xanh/đỏ; “Đã đồng bộ” chỉ khi server xác nhận ảnh/đơn phiên bản hiện hành.
- Android có `MaterialTheme.colorScheme`, qualifier `-night` cho tài nguyên XML/native và lựa chọn dynamic color khi hỗ trợ. iOS dùng semantic system colors/Asset Catalog và lựa chọn ưu tiên color scheme.
- Cấu hình giao diện là **presentation preference**; đơn và outbox phải ở kho bền vững, không nằm duy nhất trong UI state.
- Native scanner/dialog có thể không tự lấy theme của Compose/SwiftUI; kiểm tra bridge và SDK.
- Thử chữ lớn với chuỗi tiếng Việt dài, kiểm tra trạng thái offline sau khi app bị chấm dứt và khi mở lại.

## 15. Checklist trước khi phát hành theme

- [ ] Có bộ design tokens cho màu, typography, spacing, shape và semantic state.
- [ ] Light và Dark đã có bảng cặp **nền/nội dung** cùng quy tắc tương phản.
- [ ] Thành phần UI đọc theme thay vì hard-code mã màu riêng trong từng màn hình.
- [ ] Hỗ trợ rõ ba lựa chọn SYSTEM/LIGHT/DARK và khôi phục sở thích sau khởi động lại.
- [ ] Android Compose và XML/native views cùng tuân theo ý định theme; có fallback khi không dùng dynamic color.
- [ ] iOS SwiftUI, Asset Catalog và UIKit/native components nhất quán theo color scheme của scene/app.
- [ ] Chuỗi được bản địa hóa; hình ảnh, icon và logo có biến thể hợp lý trên nền sáng/tối.
- [ ] Trạng thái nghiệp vụ có nhãn/icon đủ nghĩa và không chỉ được phân biệt bằng màu.
- [ ] Typography, font scale/Dynamic Type, vùng chạm, VoiceOver/TalkBack và Reduce Motion được kiểm thử.
- [ ] Các trạng thái loading/error/empty/disabled/pending/synced đã được thử trong cả hai theme.
- [ ] Đổi theme không gây mất state, request trùng hoặc ghi đè dữ liệu offline chưa đồng bộ.
- [ ] Không đảo màu ảnh camera/chứng cứ nghiệp vụ chỉ để “theo dark mode”.
- [ ] Có ảnh kiểm chứng và kết quả kiểm thử trên thiết bị Android/iOS, cả Debug lẫn Release.
- [ ] Có nơi chịu trách nhiệm review token, tài nguyên và tác động chéo khi thay đổi design system.

**Ghi nhớ:** theme không chỉ là tập màu cho hai chế độ sáng/tối. Trong ứng dụng di động dùng giao diện khai báo, nó là **hợp đồng về vai trò ngữ nghĩa, tài nguyên tái sử dụng và khả năng thích ứng của UI**, tách biệt với trạng thái nghiệp vụ. Khi Compose, SwiftUI và các thành phần native cùng dùng một cách đặt tên và kiểm thử nhất quán, ứng dụng sẽ dễ đọc hơn, ít sai khác hơn và đáng tin cậy hơn khi người dùng đổi giao diện, tăng cỡ chữ, mất mạng hoặc quay lại sau khi hệ điều hành quản lý tiến trình.
