# Thiết lập màu sắc, kiểu chữ và hình dạng bằng Material 3

Trong ứng dụng Android xây dựng bằng **Kotlin và Jetpack Compose**, một biểu mẫu thêm ghi chú có thể có nhiều thành phần: tiêu đề, ô nhập nội dung, nhãn trạng thái, nút Lưu và thẻ xem trước. Nếu mỗi thành phần tự chọn mã màu, cỡ chữ và bán kính bo góc, giao diện nhanh chóng thiếu nhất quán. Khi bật chế độ tối hoặc đổi bảng màu hệ thống, việc sửa từng thành phần càng khó khăn.

**Material 3 (Material You)** cung cấp hệ thống **design token** để các thành phần sử dụng chung màu sắc, kiểu chữ và hình dạng. Trong Compose, điểm tập trung là `MaterialTheme` với ba nhóm thuộc tính:

- `colorScheme`: màu theo **vai trò ngữ nghĩa** như `primary`, `surface`, `onSurface`, `error`.
- `typography`: kiểu chữ cho vai trò hiển thị như `headlineSmall`, `titleMedium`, `bodyLarge`, `labelLarge`.
- `shapes`: hình dạng theo mức như `small`, `medium`, `large`.

Bài thuộc chương **Material và biểu mẫu** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Bạn sẽ tạo theme dùng lại được cho ứng dụng ghi chú, hiển thị bằng Compose, tổ chức trạng thái qua ViewModel và luồng dữ liệu; sau đó kiểm tra màu/typography/shapes khi dữ liệu đến từ Room hoặc quá trình đồng bộ nền qua WorkManager. Trọng tâm ở đây là **thiết lập hệ thống giao diện**, chưa triển khai cơ sở dữ liệu hoặc đồng bộ.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Phân biệt **màu gốc** với **vai trò màu** và dùng cặp màu nền/nội dung đúng mục đích.
2. Tạo bảng màu sáng/tối bằng `lightColorScheme()` và `darkColorScheme()`.
3. Cấu hình `Typography` với vai trò phù hợp, thay vì đặt `fontSize` riêng lẻ cho mọi `Text`.
4. Cấu hình `Shapes` và áp dụng vào `Card`, `Button` hoặc `Surface`.
5. Gói màn hình ứng dụng bằng một composable theme, hỗ trợ **dynamic color** từ Android 12 (API 31) trở lên nếu sản phẩm lựa chọn.
6. Áp dụng các token vào biểu mẫu nhập ghi chú và kiểm tra lỗi nhập liệu không chỉ qua màu.
7. Dùng Preview và thiết bị thật để xác minh màu sáng/tối, cỡ chữ lớn, độ tương phản và trạng thái tương tác.

## 2. Material 3 là một hệ thống token, không phải bộ mã màu tùy ý

Khi thiết kế một biểu mẫu, dễ viết:

```kotlin
// Ví dụ thiếu nhất quán: mã màu nằm trực tiếp trong màn hình.
Text(
    text = "Ghi chú mới",
    color = Color(0xFF006B5B),
    fontSize = 26.sp
)

Button(
    onClick = onSave,
    colors = ButtonDefaults.buttonColors(
        containerColor = Color(0xFF006B5B)
    )
) {
    Text("Lưu")
}
```

Nếu mỗi màn hình lặp lại cách này, việc thay thương hiệu hoặc hỗ trợ Dark Mode đòi hỏi tìm/sửa rất nhiều vị trí. Mã màu được chọn trực tiếp còn dễ khiến **chữ không đủ tương phản** với nền.

Thay vào đó, sử dụng các token:

```kotlin
Text(
    text = "Ghi chú mới",
    color = MaterialTheme.colorScheme.onSurface,
    style = MaterialTheme.typography.headlineSmall
)

Button(onClick = onSave) {
    Text("Lưu")
}
```

Ở ví dụ thứ hai, màu sắc và typography được đọc từ theme hiện hành. `Button` của Material 3 dùng màu và hình dạng theo các quy tắc mặc định của thành phần, phù hợp với `MaterialTheme`. Bạn chỉ cần tùy biến khi thiết kế thực sự yêu cầu.

### Sơ đồ phân phối cấu hình

```mermaid
flowchart TD
    A["Bảng màu + Kiểu chữ + Hình dạng"] --> B["NotesTheme"]
    B --> C["MaterialTheme"]
    C --> D["Scaffold / TopAppBar"]
    C --> E["Text / OutlinedTextField"]
    C --> F["Button / Card / Surface"]
    G["StateFlow từ ViewModel"] --> H["Biểu mẫu ghi chú"]
    H --> D
    H --> E
    H --> F
```

**Theme cung cấp cách vẽ. ViewModel cung cấp trạng thái và sự kiện.** Không nên đặt quyết định lưu dữ liệu hay gọi Room bên trong theme.

## 3. Chuẩn bị dự án Compose với Material 3

Trong Android Studio, tạo dự án **Empty Activity** có Kotlin và Jetpack Compose, hoặc dùng dự án đang học. Đảm bảo module Android đã cấu hình Compose và sử dụng dependency:

```kotlin
dependencies {
    // Thay bằng alias hoặc cấu hình phiên bản do dự án quản lý.
    implementation("androidx.compose.material3:material3")
}
```

Đoạn trên mang tính mô tả tọa độ artifact: khi dùng Gradle thông thường, cần cung cấp **phiên bản hợp lệ qua version catalog hoặc BOM của Compose**, và không để một dependency thiếu phiên bản nếu dự án không có cơ chế quản lý phiên bản. Nếu dự án đã có Material 3 từ mẫu Android Studio, không thêm trùng khai báo.

Các API trong bài thuộc `androidx.compose.material3.*`. Tránh nhập nhầm thành phần hoặc `MaterialTheme` từ `androidx.compose.material.*` (Material 2), vì hai bộ thư viện có kiểu `ColorScheme`/`Colors` và token khác nhau.

Một cấu trúc mã nguồn có thể tổ chức như sau:

```text
app/src/main/java/com/example/notes/
├── MainActivity.kt
├── ui/
│   ├── NotesForm.kt
│   └── theme/
│       ├── Color.kt
│       ├── Type.kt
│       ├── Shape.kt
│       └── Theme.kt
└── data/
    └── ... (Repository/Room khi bổ sung)
```

Đây là gợi ý cách tổ chức; không có yêu cầu Android bắt buộc đặt tên chính xác các tệp `Color.kt`, `Type.kt`, `Shape.kt`. Trong các ví dụ bên dưới, thay dòng `package` bằng package thực của dự án.

## 4. Thiết lập bảng màu theo vai trò

Một `ColorScheme` của Material 3 có nhiều vai trò màu. Những vai trò gặp thường xuyên:

| Vai trò | Dùng cho | Cặp màu nội dung nên đi cùng |
| --- | --- | --- |
| `primary` | Hành động chính, điểm nhấn | `onPrimary` |
| `primaryContainer` | Vùng nhấn màu rộng hơn | `onPrimaryContainer` |
| `secondary` | Hành động phụ hoặc phân cấp bổ trợ | `onSecondary` |
| `background` | Nền chung | `onBackground` |
| `surface` | Bề mặt chứa nội dung | `onSurface` |
| `surfaceVariant` | Bề mặt biến thể cho thành phần phụ | `onSurfaceVariant` |
| `error` | Nội dung/thành phần báo lỗi | `onError` |
| `errorContainer` | Bề mặt chứa thông tin lỗi | `onErrorContainer` |
| `outline` | Đường viền phân cách, ô nhập chưa focus | Không dùng như màu chữ chính nếu thiếu độ tương phản |

Tên có tiền tố **`on`** biểu thị màu **nội dung trên một vai trò nền tương ứng**. Ví dụ, với nút có nền `primary`, chữ thường dùng `onPrimary`; với vùng báo lỗi nền `errorContainer`, chữ dùng `onErrorContainer`.

Không nên lấy `primary` để tô mọi loại chữ, hoặc dùng `onPrimary` trên nền `surface` mà không kiểm tra. Mỗi vai trò có ý nghĩa và được thiết kế để phối hợp với các vai trò khác.

### 4.1. Định nghĩa màu cho giao diện sáng và tối

Ví dụ ứng dụng ghi chú dùng sắc xanh lá. Tạo nhóm màu tùy biến theo một palette thống nhất:

```kotlin
// ui/theme/Color.kt
package com.example.notes.ui.theme

import androidx.compose.ui.graphics.Color

val LeafPrimaryLight = Color(0xFF176B52)
val LeafOnPrimaryLight = Color(0xFFFFFFFF)
val LeafPrimaryContainerLight = Color(0xFFA5F2D0)
val LeafOnPrimaryContainerLight = Color(0xFF002116)

val LeafSecondaryLight = Color(0xFF48645A)
val LeafOnSecondaryLight = Color(0xFFFFFFFF)
val LeafBackgroundLight = Color(0xFFF5FBF6)
val LeafOnBackgroundLight = Color(0xFF171D1A)
val LeafSurfaceLight = Color(0xFFF5FBF6)
val LeafOnSurfaceLight = Color(0xFF171D1A)
val LeafSurfaceVariantLight = Color(0xFFDCE5DE)
val LeafOnSurfaceVariantLight = Color(0xFF414A44)

val LeafPrimaryDark = Color(0xFF8AD7B4)
val LeafOnPrimaryDark = Color(0xFF003829)
val LeafPrimaryContainerDark = Color(0xFF00513C)
val LeafOnPrimaryContainerDark = Color(0xFFA5F2D0)

val LeafSecondaryDark = Color(0xFFB0CCBD)
val LeafOnSecondaryDark = Color(0xFF1B352B)
val LeafBackgroundDark = Color(0xFF0F1512)
val LeafOnBackgroundDark = Color(0xFFDEE5DF)
val LeafSurfaceDark = Color(0xFF0F1512)
val LeafOnSurfaceDark = Color(0xFFDEE5DF)
val LeafSurfaceVariantDark = Color(0xFF414A44)
val LeafOnSurfaceVariantDark = Color(0xFFC1C9C2)
```

Các mã màu trên là **bảng màu ví dụ dùng trong bài thực hành**. Khi dùng trong sản phẩm, cần đánh giá độ tương phản và nhận diện thương hiệu trên thiết bị thực tế, không mặc định một mã màu minh họa đã đạt mọi tiêu chí accessibility.

### 4.2. Xây dựng `lightColorScheme` và `darkColorScheme`

```kotlin
// ui/theme/Theme.kt (phần khai báo màu)
package com.example.notes.ui.theme

import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme

internal val NotesLightColorScheme = lightColorScheme(
    primary = LeafPrimaryLight,
    onPrimary = LeafOnPrimaryLight,
    primaryContainer = LeafPrimaryContainerLight,
    onPrimaryContainer = LeafOnPrimaryContainerLight,
    secondary = LeafSecondaryLight,
    onSecondary = LeafOnSecondaryLight,
    background = LeafBackgroundLight,
    onBackground = LeafOnBackgroundLight,
    surface = LeafSurfaceLight,
    onSurface = LeafOnSurfaceLight,
    surfaceVariant = LeafSurfaceVariantLight,
    onSurfaceVariant = LeafOnSurfaceVariantLight
)

internal val NotesDarkColorScheme = darkColorScheme(
    primary = LeafPrimaryDark,
    onPrimary = LeafOnPrimaryDark,
    primaryContainer = LeafPrimaryContainerDark,
    onPrimaryContainer = LeafOnPrimaryContainerDark,
    secondary = LeafSecondaryDark,
    onSecondary = LeafOnSecondaryDark,
    background = LeafBackgroundDark,
    onBackground = LeafOnBackgroundDark,
    surface = LeafSurfaceDark,
    onSurface = LeafOnSurfaceDark,
    surfaceVariant = LeafSurfaceVariantDark,
    onSurfaceVariant = LeafOnSurfaceVariantDark
)
```

Các vai trò **chưa truyền** sẽ dùng giá trị mặc định của `lightColorScheme()` hoặc `darkColorScheme()`. Ví dụ cố ý chỉ định một tập vai trò cốt lõi; ở sản phẩm thật, hãy bảo đảm các vai trò khác như `tertiary`, `error`, `outline`, `surfaceContainer` cũng phù hợp toàn bộ bảng màu, thường thông qua một quy trình tạo palette đầy đủ.

**Không cần tự chuyển từng composable sang màu tối.** Màn hình đọc `MaterialTheme.colorScheme` và các Material 3 components tự cập nhật khi theme được thay đổi.

## 5. Thiết lập kiểu chữ (Typography)

Material 3 tổ chức văn bản theo **vai trò**. Không phải mọi `Text` lớn đều là tiêu đề chính. Khi cấu hình token, lựa chọn đầu tiên là **chức năng của văn bản**:

| Vai trò Typography | Tình huống trong ứng dụng ghi chú |
| --- | --- |
| `headlineSmall` | Tiêu đề lớn ở màn hình chi tiết ghi chú |
| `titleLarge` | Tên màn hình/tiêu đề section |
| `titleMedium` | Tiêu đề thẻ ghi chú trong danh sách |
| `bodyLarge` | Nội dung ghi chú cần đọc nhiều |
| `bodyMedium` | Dòng mô tả thông thường |
| `labelLarge` | Nhãn trong nút hành động chính |
| `labelSmall` | Nhãn phụ hoặc thông tin ngày cập nhật |

`Typography` chứa các `TextStyle` với `fontSize`, `fontWeight`, `lineHeight`, `letterSpacing` và font family nếu cần. Với ứng dụng tiếng Việt, phải thử các từ có dấu để bảo đảm font hiển thị rõ, dấu không bị cắt vì `lineHeight` quá nhỏ.

### Tạo Typography tùy biến

```kotlin
// ui/theme/Type.kt
package com.example.notes.ui.theme

import androidx.compose.material3.Typography
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

val NotesTypography = Typography(
    headlineSmall = TextStyle(
        fontSize = 24.sp,
        fontWeight = FontWeight.SemiBold,
        lineHeight = 32.sp
    ),
    titleLarge = TextStyle(
        fontSize = 22.sp,
        fontWeight = FontWeight.SemiBold,
        lineHeight = 30.sp
    ),
    titleMedium = TextStyle(
        fontSize = 16.sp,
        fontWeight = FontWeight.SemiBold,
        lineHeight = 24.sp
    ),
    bodyLarge = TextStyle(
        fontSize = 16.sp,
        fontWeight = FontWeight.Normal,
        lineHeight = 24.sp
    ),
    bodyMedium = TextStyle(
        fontSize = 14.sp,
        fontWeight = FontWeight.Normal,
        lineHeight = 20.sp
    ),
    labelLarge = TextStyle(
        fontSize = 14.sp,
        fontWeight = FontWeight.Medium,
        lineHeight = 20.sp
    )
)
```

Những vai trò không ghi trong constructor sử dụng token mặc định của `Typography()`. Bạn có thể cấu hình `FontFamily` riêng nếu ứng dụng thực sự có font phù hợp và giấy phép sử dụng, nhưng không cần thêm font bên ngoài chỉ để dùng Material 3.

### Áp dụng qua role

```kotlin
Text(
    text = note.title,
    style = MaterialTheme.typography.titleMedium,
    color = MaterialTheme.colorScheme.onSurface
)

Text(
    text = note.body,
    style = MaterialTheme.typography.bodyLarge,
    color = MaterialTheme.colorScheme.onSurfaceVariant
)
```

Đổi `NotesTypography.bodyLarge` trong một nơi có thể thay đổi cách hiển thị của mọi vùng nội dung dùng token đó. Với trường hợp đặc biệt, có thể sao chép một token và chỉnh có chủ đích, ví dụ `MaterialTheme.typography.bodyLarge.copy(fontWeight = FontWeight.Medium)`; tránh tạo hàng chục biến thể không có hệ thống.

### Cỡ chữ trong Android

Đơn vị `sp` phản ánh thiết lập cỡ chữ và mật độ hiển thị phù hợp. Không ép toàn ứng dụng dùng pixel hoặc vô hiệu hóa font scale để giữ bố cục cố định. Khi cỡ chữ hệ thống tăng, văn bản có thể dài thêm nhiều dòng, nên bố cục phải **cho phép tăng chiều cao và cuộn**, thay vì cắt chữ.

## 6. Thiết lập hình dạng (Shapes)

`Shapes` định nghĩa cách bo góc cho các bề mặt và thành phần. Một ứng dụng ghi chú có thể dùng góc vừa phải cho thẻ và nút, hoặc góc tròn hơn cho biểu mẫu tùy định hướng thiết kế.

```kotlin
// ui/theme/Shape.kt
package com.example.notes.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Shapes
import androidx.compose.ui.unit.dp

val NotesShapes = Shapes(
    extraSmall = RoundedCornerShape(4.dp),
    small = RoundedCornerShape(8.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(24.dp),
    extraLarge = RoundedCornerShape(28.dp)
)
```

Các token hình dạng mô tả **đường viền vật lý** của thành phần. Một số Material 3 component áp dụng hình dạng riêng theo token của component; khi cần biểu đạt thiết kế rõ ràng, bạn có thể truyền `shape = MaterialTheme.shapes.medium`.

```kotlin
Card(
    shape = MaterialTheme.shapes.medium,
    modifier = Modifier.fillMaxWidth()
) {
    Text(
        text = "Một ghi chú mẫu",
        modifier = Modifier.padding(16.dp)
    )
}
```

**Đừng nhầm màu, typography và shape với spacing:** `Shapes` chỉ định đường viền/góc, còn khoảng cách như `padding(16.dp)`, `Arrangement.spacedBy(12.dp)` là phần bố cục. Trong Material 3 Compose, đối tượng `MaterialTheme` có ba nhóm token chính; hệ thống khoảng cách thường do ứng dụng tổ chức riêng khi cần quy chuẩn.

## 7. Kết hợp thành composable `NotesTheme`

Khi đã có `Color.kt`, `Type.kt` và `Shape.kt`, tạo composable cung cấp theme cho toàn bộ cây UI.

```kotlin
// ui/theme/Theme.kt (thêm vào sau khai báo ColorScheme)
package com.example.notes.ui.theme

import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

// NotesLightColorScheme và NotesDarkColorScheme
// đã được định nghĩa trong cùng Theme.kt ở mục 4.

@Composable
fun NotesTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    dynamicColor: Boolean = true,
    content: @Composable () -> Unit
) {
    val colors = when {
        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {
            val context = LocalContext.current
            if (darkTheme) dynamicDarkColorScheme(context)
            else dynamicLightColorScheme(context)
        }

        darkTheme -> NotesDarkColorScheme
        else -> NotesLightColorScheme
    }

    MaterialTheme(
        colorScheme = colors,
        typography = NotesTypography,
        shapes = NotesShapes,
        content = content
    )
}
```

**Cách đặt code:** Trong cùng tệp Kotlin, chỉ có **một dòng `package`** và gộp các `import` lên đầu file. Hai đoạn ở mục 4 và mục 7 trình bày theo thứ tự học tập; khi sao chép vào `Theme.kt` phải gộp chúng thành **một tệp hợp lệ**, không lặp `package` ở giữa.

Giải thích hành vi:

1. `darkTheme` mặc định đọc chế độ sáng/tối của hệ thống.
2. Khi `dynamicColor = true` và thiết bị chạy Android 12 (API 31) trở lên, Compose lấy bảng màu động từ môi trường Android.
3. Nếu dynamic color không được dùng hoặc nền tảng không hỗ trợ, theme dùng bảng màu sáng/tối của ứng dụng.
4. `MaterialTheme` cung cấp `colorScheme`, `typography` và `shapes` qua CompositionLocal cho các composable con.

**Điểm dễ bỏ sót:** Nếu bật dynamic color, các giá trị màu `NotesLightColorScheme` và `NotesDarkColorScheme` **không nhất thiết được dùng trên Android 12+**, vì dynamic color được ưu tiên. Khi muốn luôn giữ màu thương hiệu cố định, truyền `dynamicColor = false`.

### Material 3 Compose khác theme hệ thống của Android

`MaterialTheme` quyết định phần lớn cách các Material 3 composables được vẽ. Nó **không tự động bảo đảm** màu thanh trạng thái, thanh điều hướng hệ thống, cửa sổ Activity hoặc splash screen có đúng thiết kế. Với ứng dụng edge-to-edge, các phần hệ thống còn phụ thuộc WindowInsets/cấu hình Activity và cách nền UI được vẽ dưới system bars. Đây là phần kiểm tra tích hợp riêng, không phải lý do sửa `ColorScheme` tùy tiện.

## 8. Áp dụng theme ở gốc ứng dụng

Trong một Activity dùng Compose, gói UI dưới `NotesTheme`:

```kotlin
// MainActivity.kt: mã minh họa vị trí áp dụng theme.
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            NotesTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background
                ) {
                    NotesForm(
                        onSave = { title, content ->
                            // Gửi sự kiện đến ViewModel thực tế.
                        }
                    )
                }
            }
        }
    }
}
```

Trong dự án cần import `android.os.Bundle`, `ComponentActivity`, `setContent`, `MaterialTheme`, `Surface` và `Modifier` tương ứng. `NotesForm` được định nghĩa trong mục tiếp theo.

Nên đặt theme ở **gốc cây Compose** để mọi màn hình đi qua một cấu hình nhất quán. Không bọc từng nút bằng một `MaterialTheme` mới trừ khi có chủ đích tạo một vùng theme khác.

## 9. Biểu mẫu ghi chú dùng token Material 3

Biểu mẫu sau cho thấy ba nhóm token trong thực tế:

- **Màu:** `primary`, `onSurface`, `onSurfaceVariant` và các màu lỗi mặc định do `OutlinedTextField` cung cấp.
- **Chữ:** `titleLarge`, `bodyMedium`, `labelLarge`.
- **Hình dạng:** `shapes.medium` cho phần xem trước.

Khi bấm **Lưu**, biểu mẫu kiểm tra tiêu đề. Đây là ví dụ thao tác UI: callback `onSave` sẽ được nối với ViewModel/repository ở ứng dụng thực.

```kotlin
// NotesForm.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesForm(
    onSave: (title: String, content: String) -> Unit,
    modifier: Modifier = Modifier
) {
    var title by rememberSaveable { mutableStateOf("") }
    var content by rememberSaveable { mutableStateOf("") }
    var attemptedSave by rememberSaveable { mutableStateOf(false) }

    val titleHasError = attemptedSave && title.isBlank()

    Column(
        modifier = modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text(
            text = "Ghi chú mới",
            style = MaterialTheme.typography.titleLarge,
            color = MaterialTheme.colorScheme.onSurface
        )

        Text(
            text = "Thêm tiêu đề và nội dung cho ghi chú.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tiêu đề") },
            isError = titleHasError,
            supportingText = {
                if (titleHasError) {
                    Text("Vui lòng nhập tiêu đề")
                } else {
                    Text("Trường bắt buộc")
                }
            },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = content,
            onValueChange = { content = it },
            label = { Text("Nội dung") },
            minLines = 4,
            modifier = Modifier.fillMaxWidth()
        )

        Card(
            shape = MaterialTheme.shapes.medium,
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(
                    text = "Xem trước",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = title.ifBlank { "Chưa có tiêu đề" },
                    style = MaterialTheme.typography.titleMedium
                )
                Text(
                    text = content.ifBlank { "Chưa có nội dung" },
                    style = MaterialTheme.typography.bodyMedium
                )
            }
        }

        Button(
            onClick = {
                attemptedSave = true
                if (title.isNotBlank()) {
                    onSave(title.trim(), content.trim())
                }
            },
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Lưu ghi chú")
        }

        TextButton(
            onClick = {
                title = ""
                content = ""
                attemptedSave = false
            }
        ) {
            Text("Xóa bản nháp trên biểu mẫu")
        }
    }
}
```

### Vì sao biểu mẫu dùng token thay vì màu thủ công?

`OutlinedTextField` tự có cách hiển thị khác nhau khi được focus, bị lỗi, được bật hoặc vô hiệu hóa. Thay đổi bảng màu của `NotesTheme` làm các vai trò liên quan được cập nhật đồng bộ.

`Card` sử dụng nền và màu nội dung của Material 3; có thể truyền `shape = MaterialTheme.shapes.medium` khi muốn dùng rõ token hình dạng của ứng dụng. Nút Lưu dùng phong cách mặc định của `Button`; bạn không cần tự gán màu `primary` nếu thiết kế mặc định đã phù hợp.

**Thông báo lỗi phải có chữ.** `isError = true` giúp Material 3 hiển thị trạng thái lỗi theo màu/semantics, nhưng không nên chỉ chuyển đường viền sang đỏ. Dòng `"Vui lòng nhập tiêu đề"` làm nguyên nhân có thể hiểu được ngay cả với người không phân biệt được các màu.

### Hạn chế của ví dụ UI

`rememberSaveable` giữ bản nháp nhỏ qua các lần tái tạo trong những điều kiện saved state phù hợp, nhưng không phải lưu trữ bền vững. Nếu ứng dụng yêu cầu bản nháp không mất sau hệ thống hủy tiến trình hoặc người dùng Force stop, hãy thiết kế autosave bằng Room/DataStore tùy loại dữ liệu. Callback `onSave` cần dẫn tới ViewModel, kiểm tra dữ liệu và thông báo **thành công sau khi lưu thật sự hoàn tất**.

Với biểu mẫu dài, phần `Column.verticalScroll` giúp truy cập các thành phần ở dưới khi nội dung vượt màn hình; vẫn cần thử thiết bị nhỏ, bàn phím và window insets thực tế.

## 10. Đổi theme mà không trộn với trạng thái nghiệp vụ

Trong kiến trúc dùng ViewModel và luồng dữ liệu, có thể tách:

```mermaid
flowchart LR
    A["Sự kiện nhập trong Compose"] --> B["ViewModel"]
    B --> C["Repository / Room"]
    C --> D["StateFlow<UiState>"]
    D --> E["Compose đọc uiState"]
    F["NotesTheme"] --> E
    E --> G["Biểu mẫu được vẽ"]
```

Tầng dữ liệu quyết định giá trị tiêu đề/nội dung, trạng thái lưu và thông báo lỗi. Theme quyết định **cách** hiển thị những giá trị đó. Ví dụ, `isSaving` từ ViewModel có thể vô hiệu hóa nút Lưu; khi disabled, Material 3 dùng quy tắc màu tương ứng trong theme.

Đừng để color token biểu đạt sự thật nghiệp vụ. Ví dụ: ghi chú đồng bộ chưa xong phải có trạng thái như `"Đang chờ đồng bộ"`, không chỉ đổi một chấm sang màu vàng. Sau khi Room cập nhật hoặc WorkManager xác nhận đồng bộ, ViewModel phát trạng thái mới; Compose render với cùng token của theme.

### Dữ liệu Room có thể đổi độ dài văn bản

Khi ghi chú từ Room có tiêu đề dài hơn dữ liệu mẫu, `Typography` và `Shapes` không tự chống tràn bố cục. Cần kết hợp `maxLines`/`TextOverflow.Ellipsis` ở mục tóm tắt, hoặc cho xuống dòng và cuộn được ở màn hình chi tiết. Theme tạo sự nhất quán thị giác; **layout constraints** vẫn do composable quyết định.

## 11. Xem trước bảng màu sáng, tối và chữ lớn

Compose Preview giúp bạn so sánh giao diện trong nhiều cấu hình mà không cần đổi cài đặt hệ thống mỗi lần. Với dynamic color, Preview cần sử dụng bảng màu cố định để dễ so sánh giữa các phiên bản và môi trường.

```kotlin
// ui/theme/ThemePreview.kt
package com.example.notes.ui.theme

import android.content.res.Configuration
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview
import com.example.notes.ui.NotesForm

@Preview(
    name = "Sáng - 360dp",
    showBackground = true,
    widthDp = 360
)
@Composable
private fun NotesFormLightPreview() {
    NotesTheme(darkTheme = false, dynamicColor = false) {
        NotesForm(onSave = { _, _ -> })
    }
}

@Preview(
    name = "Tối - 360dp",
    uiMode = Configuration.UI_MODE_NIGHT_YES,
    showBackground = true,
    widthDp = 360
)
@Composable
private fun NotesFormDarkPreview() {
    NotesTheme(darkTheme = true, dynamicColor = false) {
        NotesForm(onSave = { _, _ -> })
    }
}

@Preview(
    name = "Chữ lớn - 320dp",
    showBackground = true,
    widthDp = 320,
    heightDp = 480,
    fontScale = 2f
)
@Composable
private fun NotesFormLargeFontPreview() {
    NotesTheme(darkTheme = false, dynamicColor = false) {
        NotesForm(onSave = { _, _ -> })
    }
}
```

Khi nhìn Preview, hãy kiểm tra:

1. Nền và chữ có phù hợp trong cả **sáng** và **tối**.
2. TextField, Card, Button có cùng ngôn ngữ màu và góc bo không.
3. Nhãn và phần mô tả có tự xuống dòng khi chiều rộng hẹp hoặc cỡ chữ tăng không.
4. Người dùng còn có thể tìm thấy nút Lưu trên màn hình nhỏ không; cần cuộn đến cuối trong app thật để xác nhận.
5. Nếu Material 3 có màu động trên thiết bị thật, giao diện vẫn giữ **phân cấp trực quan** dù màu khác palette mẫu.

Preview không thay thế kiểm thử trên thiết bị: màu động phụ thuộc thiết bị/hệ điều hành, còn trạng thái focus, bàn phím, TalkBack và nhiều system insets cần kiểm tra trong môi trường thật.

## 12. Kiểm tra độ tương phản và khả năng tiếp cận

Material 3 cung cấp hệ thống màu theo vai trò, nhưng **tự định nghĩa palette** vẫn có thể tạo ra cặp nền/chữ thiếu độ tương phản. Hãy kiểm tra ít nhất:

| Vùng giao diện | Cặp màu cần kiểm tra | Điều cần quan sát |
| --- | --- | --- |
| Nút chính | `primary` + `onPrimary` | Nhãn Lưu đọc rõ ở sáng/tối |
| Văn bản thông thường | `surface` + `onSurface` | Dễ đọc khi cỡ chữ tiêu chuẩn |
| Nhãn phụ | `surface` + `onSurfaceVariant` | Vẫn đọc được, không quá nhạt |
| Thẻ nhấn mạnh | `primaryContainer` + `onPrimaryContainer` | Phân biệt được vùng và nội dung |
| Thông báo lỗi | `errorContainer` + `onErrorContainer` | Vừa nhận ra lỗi vừa đọc được nội dung |
| Trường nhập | Màu nhãn, đường viền, con trỏ và nền | Focus/error/disabled không bị nhầm |

Với tiêu chí WCAG thường dùng, văn bản thông thường cần tỷ lệ tương phản ít nhất **4,5:1**, văn bản lớn ít nhất **3:1**; các yếu tố giao diện không phải văn bản quan trọng thường cần **3:1** so với màu liền kề. Đây là ngưỡng kiểm tra tham khảo cho thiết kế, cần đánh giá đúng loại nội dung và trạng thái theo tiêu chuẩn áp dụng của sản phẩm.

### Không truyền ý nghĩa chỉ bằng màu

Ví dụ không nên chỉ hiển thị một icon đỏ khi tiêu đề rỗng. Hãy cung cấp:

- Nội dung lỗi rõ ràng: `"Vui lòng nhập tiêu đề"`.
- `isError` và semantics liên quan nếu component hỗ trợ.
- Trạng thái focus và hành động sửa dễ thực hiện.
- Văn bản hiển thị được ở font scale lớn và TalkBack.

### Kiểm tra font scale và vùng tương tác

Tăng cỡ chữ Android lên mức cao được thiết bị hỗ trợ, ví dụ 150–200%, để xác định:

- Tiêu đề, helper text và nhãn nút không bị cắt do chiều cao cố định.
- Các trường nhập có đủ khoảng trống cho văn bản nhiều dòng.
- Nút, icon và điều khiển có vùng chạm phù hợp; không làm thao tác khó chỉ để giữ giao diện một hàng.
- Nội dung có thể cuộn đến cuối và không bị bàn phím hoặc thanh điều hướng hệ thống che.

Không dùng `TextOverflow.Ellipsis` ở thông tin bắt buộc phải đọc đầy đủ, trừ khi có đường mở nội dung trọn vẹn.

## 13. Những lỗi thường gặp khi thiết lập Material 3

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Đổi màu trong `Color.kt` nhưng app không đổi trên Android mới | `dynamicColor = true` đang ưu tiên bảng màu hệ thống | Tắt dynamicColor khi cần palette thương hiệu cố định, hoặc chấp nhận màu động |
| Theme chỉ áp dụng cho một màn hình | `MaterialTheme` được đặt ở composable con quá thấp | Gói toàn bộ ứng dụng trong `NotesTheme` |
| Chữ trên nền tối khó đọc | Dùng mã màu hard-code hoặc nhầm cặp `on...` | Dùng vai trò màu theo nền và kiểm tra tương phản |
| Nút dùng kiểu khác những thành phần xung quanh | Import nhầm Material 2/Material 3 hoặc override tùy tiện | Đồng nhất import `androidx.compose.material3.*` |
| Tên giao diện thay cỡ chữ nhưng một số nhãn vẫn giữ nguyên | Mỗi Text tự đặt `fontSize`/`fontFamily` | Áp dụng token `MaterialTheme.typography` theo vai trò |
| Card có góc bo không nhất quán | Mỗi Card tự đặt `RoundedCornerShape` khác nhau | Dùng `MaterialTheme.shapes.medium` hoặc token phù hợp |
| Preview sáng/tối trông giống nhau | Theme preview đang để mặc định theo môi trường hoặc dynamicColor | Truyền rõ `darkTheme` và `dynamicColor = false` trong Preview |
| Chữ phụ quá nhạt | Tự phối cặp màu không đủ tương phản | Kiểm tra `onSurfaceVariant` trên nền thực tế |
| Lỗi biểu mẫu chỉ hiện viền đỏ | Không có mô tả lỗi bằng chữ | Thêm `supportingText`/error message, kiểm tra semantics |
| Layout vỡ khi font lớn | Giới hạn chiều cao cứng hoặc thiếu vùng cuộn | Tăng tính linh hoạt của layout, dùng cuộn khi cần |

Lỗi “không giống mockup” cần được xác định đúng tầng: do **color role**, **typography**, **shape** hay do **ràng buộc bố cục**. Sửa đúng tầng giúp mọi màn hình liên quan nhận được cải thiện nhất quán.

## 14. Quy trình kiểm thử trước khi phát hành

Một chu trình kiểm tra thực hành:

1. **Bảng màu:** xem cả theme sáng và tối; xác minh các cặp `primary/onPrimary`, `surface/onSurface` và màu lỗi.
2. **Kiểu chữ:** mở form có tiêu đề dài, văn bản tiếng Việt nhiều dấu, nhãn và thông báo lỗi; thử font scale cao.
3. **Hình dạng:** so sánh Card, Button, Surface và các container custom; tránh bo góc không có quy luật.
4. **Tương tác:** thử TextField khi focus, có lỗi, được bật, bị vô hiệu hóa; kiểm tra bàn phím và điều hướng.
5. **Dynamic color:** nếu hỗ trợ, xem trên Android 12+; kiểm tra màu động không làm mất ý nghĩa trạng thái.
6. **Dữ liệu thật:** cho ViewModel phát ghi chú dài từ Room và trạng thái chờ đồng bộ; xác minh layout vẫn đọc được.
7. **Thiết bị:** thử màn hình nhỏ, xoay ngang, hệ thống chữ lớn và chế độ tối trên máy ảo/thiết bị thật.
8. **Ghi nhận lỗi:** kèm cấu hình thiết bị, phiên bản Android, dark mode, font scale, dữ liệu thử và ảnh màn hình để tái hiện.

Khi đo hiệu năng, tránh tạo lại những đối tượng theme lớn theo từng dòng dữ liệu và tránh làm việc nặng trong composable hiển thị. Định nghĩa `ColorScheme`, `Typography`, `Shapes` ở nơi thích hợp để dùng lại; xem recomposition trong **Layout Inspector** hoặc công cụ profiling khi thực sự có vấn đề.

Theme không thay thế kiểm thử nghiệp vụ của ViewModel, Room hay WorkManager. Một nút có màu đúng vẫn có thể gọi logic lưu sai; cần kiểm thử các tầng độc lập để có kết quả đáng tin cậy.

## 15. Bài thực hành

### Bài 1 — Nhận diện cặp màu đúng

Bạn cần thiết kế nút **Lưu** có nền `MaterialTheme.colorScheme.primary`. Hãy chọn màu chữ phù hợp và giải thích vì sao không nên mặc định dùng `onSurface` trên nút đó. Sau đó thử thay đổi theme sáng/tối và nhận xét.

### Bài 2 — Thiết lập typography theo vai trò

Một màn hình có ba loại chữ: tên màn hình **“Ghi chú mới”**, nội dung ghi chú và nhãn nút **“Lưu ghi chú”**. Hãy chọn ba vai trò `Typography` phù hợp. Thay đổi một token để làm toàn bộ nội dung ghi chú dễ đọc hơn, không chỉnh trực tiếp từng `Text`.

### Bài 3 — Áp dụng shape nhất quán

Hai thẻ ghi chú dùng `RoundedCornerShape(6.dp)` và `RoundedCornerShape(21.dp)` không có lý do thiết kế. Hãy tạo `NotesShapes` và sửa Card dùng một token phù hợp. Quan sát kết quả trong Preview sáng/tối.

### Bài 4 — Giải thích dynamic color

Bản thiết kế yêu cầu nút chính luôn mang màu xanh lá thương hiệu. Trên thiết bị Android 13, app lại dùng một sắc màu khác trích từ giao diện hệ thống. Hãy xác định nhánh logic cần thay đổi trong `NotesTheme` và nêu tình huống phù hợp để vẫn cho phép màu động.

### Bài 5 — Phát hiện lỗi accessibility trong biểu mẫu

Biểu mẫu có đường viền đỏ khi thiếu tiêu đề nhưng không có dòng giải thích. Ở font scale 200%, nút Lưu bị cắt một phần. Hãy đề xuất thay đổi ở **hai tầng riêng biệt** và cách kiểm tra lại.

### Tự đối chiếu

- **Bài 1:** Dùng `MaterialTheme.colorScheme.onPrimary` cho chữ trên nền `primary`; đây là cặp token ngữ nghĩa tương ứng. Kiểm tra tương phản ở cả hai theme.
- **Bài 2:** Có thể chọn `titleLarge` cho tên màn hình, `bodyLarge` cho nội dung, `labelLarge` cho nhãn nút. Sửa `NotesTypography.bodyLarge` một lần rồi quan sát các vị trí dùng role này.
- **Bài 3:** Chọn `shapes.medium` hoặc role đã được hệ thống thiết kế quy định. Thẻ cùng mục đích nên có hình dạng nhất quán, trừ khi có lý do phân cấp rõ ràng.
- **Bài 4:** `dynamicColor = true` trên Android 12+ làm dynamic scheme được ưu tiên. Truyền `dynamicColor = false` khi bắt buộc giữ màu thương hiệu; bật khi muốn giao diện hòa với màu hệ thống theo thiết kế sản phẩm.
- **Bài 5:** Thêm nội dung lỗi như `supportingText` kết hợp `isError`. Bố cục phải cho nút tăng chiều cao/đủ vùng tương tác hoặc cuộn được; xem lại trên thiết bị với font scale lớn, không chỉ đổi mã màu.

## 16. Ghi nhớ

**Material 3 trong Jetpack Compose được thiết lập tập trung bằng `MaterialTheme(colorScheme, typography, shapes)`.** Màu cần được chọn theo **vai trò nền/nội dung**, kiểu chữ theo **vai trò văn bản**, và hình dạng theo **token nhất quán**. Theme có thể hỗ trợ chế độ sáng/tối và dynamic color trên Android 12+; nếu bật màu động, bảng màu thương hiệu không nhất thiết được dùng.

Trong ứng dụng Android có **Compose + ViewModel + Room + WorkManager**, dữ liệu và trạng thái đến từ những tầng nghiệp vụ khác nhau nhưng có thể được hiển thị bằng cùng một hệ thống token. Cấu hình theme đúng giúp biểu mẫu đồng nhất và dễ bảo trì; kiểm tra thêm **độ tương phản, lỗi nhập liệu, cỡ chữ lớn, bố cục cuộn và trạng thái tương tác** để giao diện thực sự dùng được trước khi phát hành qua Google Play.
