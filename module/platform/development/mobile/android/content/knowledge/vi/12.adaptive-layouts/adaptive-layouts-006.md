# Hỗ trợ thiết bị gập mà không đặt nội dung vào vùng khó tương tác

**Chương:** Bố cục thích ứng  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose.  
**Trọng tâm:** Nhận biết nếp gập/bản lề, bố trí nội dung và thao tác chạm trong những vùng nhìn thấy, dễ tiếp cận; kiểm tra giao diện khi gập, mở, xoay và thay đổi kích thước cửa sổ.

Một ứng dụng Android có thể hiển thị hoàn hảo trên điện thoại thông thường nhưng gặp vấn đề trên thiết bị gập: nút **Lưu** nằm ngay trên bản lề, ô nhập kéo dài qua vùng không thể chạm, đoạn văn bị đứt ở nếp gập hoặc cửa sổ thay đổi kích thước làm thao tác quan trọng biến mất. Điều này đáng chú ý với ứng dụng học tập có danh sách bài học, trang chi tiết, ghi chú, ViewModel và luồng dữ liệu.

Giải pháp không đơn thuần là kiểm tra “thiết bị này có gập được không?”. Cần quan sát **cửa sổ hiện tại**, đặc điểm của vùng gập và thiết kế các vùng giao diện hợp lệ. Bài này đi từ khái niệm đến một màn hình **list–detail** bằng Material 3 Adaptive, rồi thực hành tính vùng an toàn khi cần tự viết layout.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt màn hình gập linh hoạt, thiết bị hai màn hình có bản lề vật lý và máy tính bảng thông thường.
2. Đọc `FoldingFeature` của Jetpack WindowManager: `bounds`, `orientation`, `state`, `occlusionType` và `isSeparating`.
3. Hiểu vì sao kích thước cửa sổ lớn chưa đủ để kết luận mọi pixel đều hiển thị và chạm được.
4. Dùng Compose Material 3 Adaptive để bố trí danh sách và chi tiết mà vẫn tôn trọng vùng bản lề.
5. Thiết kế layout riêng theo các hình chữ nhật an toàn nếu có nhu cầu đặc biệt, kể cả khi nếp gập không nằm đúng giữa.
6. Đảm bảo nút bấm, ô nhập, nội dung chữ, trạng thái màn hình và đường điều hướng vẫn sử dụng được khi người dùng thay đổi tư thế gập.
7. Kiểm thử được cấu hình phẳng, tư thế **book**, **tabletop**, xoay thiết bị, resize/multi-window và trường hợp không có `FoldingFeature`.

**Điều kiện thực hành:** Một dự án Android Studio sử dụng Kotlin, Jetpack Compose, Material 3, có thể chạy trên emulator hoặc thiết bị Android. Để thử thực tế, nên có emulator thiết bị gập và một emulator điện thoại thường.

## 2. Vì sao thiết bị gập cần thiết kế khác?

### 2.1. Cùng một cửa sổ lớn nhưng khả năng tương tác khác nhau

Hai thiết bị cùng báo chiều rộng cửa sổ gần 900 dp có thể rất khác nhau:

- **Tablet:** vùng màn hình lớn, liên tục; hai pane có thể nằm cạnh nhau nếu đủ không gian.
- **Foldable màn hình liền:** vùng gập có thể nhìn thấy nhưng khó đọc hoặc khó nhấn khi máy gập nửa chừng.
- **Thiết bị hai màn hình:** bản lề vật lý tạo khoảng không hiển thị/chạm được dù ứng dụng chạy trên cả hai panel.
- **Ứng dụng chạy multi-window:** cửa sổ ứng dụng chỉ chiếm một phần của thiết bị; số dp thực tế sẵn có thay đổi khi người dùng kéo viền cửa sổ.

Do đó có **hai lớp quyết định**:

1. **Window size class:** bố cục có bao nhiêu không gian hữu dụng? Có nên hiển thị một pane hay hai pane?
2. **Folding feature:** bên trong không gian đó có dải gập/bản lề cần tránh hoặc dùng làm ranh giới giữa các pane không?

Thiết kế thích ứng đúng cần xét cả hai, thay vì dùng tên thiết bị hoặc một giá trị `screenWidthDp` cố định.

### 2.2. Các tư thế phổ biến

| Tư thế/tình trạng | Đặc điểm | Bố cục thường phù hợp |
| --- | --- | --- |
| **Flat / mở phẳng** | Hai nửa gần như cùng mặt phẳng; có thể còn bản lề thật giữa hai màn hình. | Theo kích thước cửa sổ; vẫn tránh dải bản lề nếu chia tách/che khuất. |
| **Book posture** | Gập một phần theo trục **dọc**, như một cuốn sách mở. | Danh sách ở vùng trái, nội dung ở vùng phải; không đặt nút/chuỗi chữ kéo ngang qua nếp gập. |
| **Tabletop posture** | Gập một phần theo trục **ngang**, nửa trên dựng và nửa dưới nằm. | Nội dung chính ở nửa trên; nút điều khiển hoặc tương tác ở nửa dưới, cách xa nếp gập. |
| **Gập đóng, dùng màn hình ngoài** | Cửa sổ có thể chuyển sang màn hình nhỏ hơn. | Một cột, có thể cuộn; trạng thái đã chọn/đã nhập được duy trì. |

`FLAT` và `HALF_OPENED` là hai giá trị trạng thái của `FoldingFeature`; chúng không đồng nghĩa với “app rộng” hoặc “app hẹp”. Đặc biệt, thiết bị **hai màn hình** vẫn có thể có `isSeparating == true` khi `state == FLAT`.

### 2.3. Hình dung vùng khó tương tác

**Book posture — nếp gập dọc:**

```text
┌────────────────────┬──────┬────────────────────┐
│  DANH SÁCH         │      │  CHI TIẾT          │
│  • Kotlin          │ BẢN  │  Coroutine         │
│  • Compose         │ LỀ   │  Nội dung bài...   │
│  • Room            │      │  [Đánh dấu đã học] │
└────────────────────┴──────┴────────────────────┘
       vùng an toàn     tránh     vùng an toàn
```

**Tabletop posture — nếp gập ngang:**

```text
┌──────────────────────────────────────────┐
│           NỘI DUNG BÀI HỌC              │
│           Video / đoạn văn              │
├──────────────────────────────────────────┤
│       NẾP GẬP / DẢI CẦN TRÁNH          │
├──────────────────────────────────────────┤
│  [Tạm dừng]    [Tiếp tục]    [Ghi chú]   │
└──────────────────────────────────────────┘
```

Các sơ đồ chỉ minh họa định hướng. **Không mặc định nếp gập chính xác ở 50% bề ngang/chiều cao.** Khi cần căn theo vùng gập thực, phải dùng thông tin `bounds` do WindowManager cung cấp.

## 3. Đọc FoldingFeature bằng Jetpack WindowManager

Jetpack WindowManager cung cấp dữ liệu về những đặc điểm hình học của **cửa sổ ứng dụng**, trong đó `FoldingFeature` là một loại `DisplayFeature`. Compose Material 3 Adaptive cung cấp `collectFoldingFeaturesAsState()` để đọc các dữ liệu này dưới dạng Compose `State`.

| Thuộc tính | Giá trị/ý nghĩa | Cách dùng trong thiết kế |
| --- | --- | --- |
| `state` | `FLAT`, `HALF_OPENED` | Nhận diện tư thế gập một phần. |
| `orientation` | `VERTICAL`, `HORIZONTAL` | Xác định nếp gập chạy dọc hay ngang, từ đó chia pane trái/phải hoặc trên/dưới. |
| `bounds` | `android.graphics.Rect`, tọa độ **pixel trong hệ tọa độ window** | Xác định dải cần tránh khi đặt nội dung. |
| `occlusionType` | `FULL`, `NONE` | `FULL`: vùng có thể che khuất hoàn toàn; tránh đặt chữ/nút trong đó. |
| `isSeparating` | `true`/`false` | Có tách cửa sổ thành hai vùng hiển thị logic hay không; khi `true` nên cân nhắc chia pane và tránh đặt điều khiển sát nếp gập. |

Điểm phân biệt quan trọng:

- **`occlusionType == FULL`** là tín hiệu mạnh: nội dung trong `bounds` có thể **không nhìn thấy hoặc không tương tác được**. Vùng này phải được loại khỏi vị trí nội dung quan trọng.
- **`occlusionType == NONE`** nghĩa là nếp gập **không che khuất hoàn toàn**; nhưng nếu `isSeparating == true`, các điều khiển quá gần nếp gập vẫn khó chạm hoặc đọc.
- **`isSeparating == true`** không bắt buộc `bounds.width > 0` hoặc `bounds.height > 0`. Một đường gập logic có thể có bề rộng bằng **0 pixel** nhưng vẫn nên chừa vùng đệm cho điều khiển.
- **`FoldingFeature` không cung cấp góc gập chính xác**. `HALF_OPENED` giúp nhận diện tư thế tương đối; không suy ra góc 90° cố định từ enum này.

### 3.1. Đọc dữ liệu trong Compose

Thêm các thư viện Compose Material 3 Adaptive tương thích vào module app. Ví dụ tên artifact:

```kotlin
dependencies {
    implementation("androidx.compose.material3.adaptive:adaptive:1.3.0")
    implementation("androidx.compose.material3.adaptive:adaptive-layout:1.3.0")
    implementation("androidx.compose.material3.adaptive:adaptive-navigation:1.3.0")
}
```

Đây là các dòng minh họa trong `build.gradle.kts`, dùng **Material 3 Adaptive 1.3.0** (bản ổn định phát hành tháng 8/2026). Trong dự án đang có version catalog hoặc phiên bản khác, dùng cùng một phiên bản tương thích cho cả ba artifact và đối chiếu release notes. API `currentWindowAdaptiveInfoV2()` và `calculatePaneScaffoldDirective(...)` trong ví dụ phía sau có trong phiên bản này; dự án cũ có thể cần cập nhật dependency.

Một composable quan sát nếp gập:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.material3.adaptive.collectFoldingFeaturesAsState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.window.layout.FoldingFeature

@Composable
fun FoldingFeatureStatus() {
    val features by collectFoldingFeaturesAsState()
    val feature: FoldingFeature? = features.firstOrNull()

    val status = when {
        feature == null -> "Cửa sổ không báo vùng gập"
        feature.occlusionType == FoldingFeature.OcclusionType.FULL ->
            "Vùng gập che khuất: " + feature.bounds
        feature.isSeparating ->
            "Vùng gập chia màn hình: " + feature.bounds
        else -> "Có vùng gập không che khuất hoàn toàn"
    }
    Text(status)
}
```

`collectFoldingFeaturesAsState()` thu thập thông tin cập nhật từ WindowManager; khi trạng thái gập thay đổi, thành phần đọc state có thể recompose mà không phải tự đăng ký listener theo cách thủ công trong ví dụ Compose.

**Không giả định luôn có một feature.** API trả về danh sách; trên điện thoại thông thường danh sách thường rỗng. Với UI cần hỗ trợ nhiều folding features, chọn và xử lý tất cả những feature ảnh hưởng đến vùng nội dung, không mặc định `firstOrNull()` là thuật toán bố cục tổng quát.

### 3.2. Nhận diện book và tabletop

```kotlin
fun isBookPosture(feature: FoldingFeature?): Boolean =
    feature != null &&
        feature.state == FoldingFeature.State.HALF_OPENED &&
        feature.orientation == FoldingFeature.Orientation.VERTICAL

fun isTabletopPosture(feature: FoldingFeature?): Boolean =
    feature != null &&
        feature.state == FoldingFeature.State.HALF_OPENED &&
        feature.orientation == FoldingFeature.Orientation.HORIZONTAL
```

Hai hàm trên nhận diện **tư thế gập một phần**. Nếu thiết bị hai màn hình có bản lề dọc và `state == FLAT`, hàm `isBookPosture` trả `false`, nhưng bạn vẫn **phải tránh bản lề** khi `isSeparating` hoặc `occlusionType == FULL`. Vì thế:

1. Dùng `state + orientation` để quyết định trải nghiệm đặc thù theo tư thế.
2. Dùng `occlusionType + isSeparating + bounds` để quyết định **vùng không nên chứa nội dung**.

Đừng thay câu 2 bằng câu 1.

## 4. Nguyên tắc bố trí nội dung và thao tác an toàn

### 4.1. Điều khiển quan trọng nằm trọn trong vùng tương tác

Các nút **Lưu**, **Gửi**, **Tiếp tục**, ô nhập, điều khiển media và thao tác điều hướng cần nằm **hoàn toàn** trong một vùng hiển thị có thể chạm. Không chỉ kiểm tra tâm của nút; nếu hình chữ nhật của nút giao với bản lề, một phần nhãn hoặc vùng chạm có thể không tiếp cận được.

Điều kiện hình học cơ bản với một nút `C` và vùng bản lề cần tránh `H`:

```text
Không đặt C giao với H (kể cả khoảng đệm bảo vệ quanh H).

Giao hai hình chữ nhật:
left   = max(C.left,   H.left)
right  = min(C.right,  H.right)
top    = max(C.top,    H.top)
bottom = min(C.bottom, H.bottom)

Nếu right > left và bottom > top, hai vùng chồng nhau.
```

Trong ứng dụng thật, nên chừa thêm khoảng đệm hợp lý quanh mép gập để dễ thao tác. Khoảng đệm đó phụ thuộc thiết kế và thiết bị; ví dụ thực hành dùng **16 dp** ở mỗi phía để dễ kiểm tra, không phải một giá trị Android bắt buộc.

### 4.2. Không kéo một nội dung quan trọng xuyên qua bản lề

Những tình huống cần tránh:

- nút duy nhất nằm giữa hai panel;
- một câu/hàng chữ chạy ngang qua dải bị che;
- ô nhập một dòng trải dài qua bản lề khiến caret hoặc dấu chọn bị khuất;
- biểu đồ có nhãn hoặc nút thao tác nhỏ đúng vùng gập;
- đường kéo/thả đòi thao tác liên tục đi qua dải không nhận input.

Trong tư thế book, hãy coi hai nửa như **hai pane**. Trong tabletop, đặt nội dung xem/đọc và điều khiển thành **các khu vực riêng** để tránh người dùng phải với vào nếp gập. Nếu không có đủ không gian cho hai pane hữu dụng, **quay về một pane** có thể cuộn thay vì cố nhồi đủ mọi thành phần.

### 4.3. Vùng chạm, insets và kích thước chữ

Tránh bản lề chưa đủ để bảo đảm UI tốt. Vẫn cần:

- vùng chạm cho điều khiển quan trọng thường nên từ **48 × 48 dp** theo hướng dẫn khả năng tiếp cận;
- khoảng cách giữa các mục đủ để người dùng chạm đúng, đặc biệt gần nếp gập;
- tránh đè vào status bar, navigation bar và vùng cắt màn hình bằng window insets thích hợp;
- nội dung có thể cuộn khi font scale lớn hoặc cửa sổ bị thu nhỏ;
- kiểm tra TalkBack, thứ tự focus và thao tác bàn phím ngoài nếu ứng dụng hỗ trợ.

**Phân biệt hai tập vùng:** system bars/cutout là vùng liên quan **window insets**; bản lề/nếp gập được mô tả bởi **folding feature**. Áp dụng `safeDrawingPadding()` chỉ cho insets không mặc định giải quyết được vùng bản lề nằm giữa cửa sổ.

## 5. Cách khuyến nghị cho màn hình danh sách–chi tiết: Material 3 Adaptive

Với ứng dụng học tập, mẫu **list–detail** phù hợp: một pane hiển thị danh sách khóa học/bài học, một pane hiển thị chi tiết hoặc nút tương tác.

Compose Material 3 Adaptive có thể tính directive về số pane, khoảng cách, vùng bản lề cần loại trừ và điều hướng khi cửa sổ thay đổi. Cách này giảm nguy cơ tự tính sai kích thước hoặc mặc định hinge luôn nằm giữa cửa sổ.

### 5.1. HingePolicy

`HingePolicy` diễn đạt cách scaffold xử lý bản lề:

| Chính sách | Ý nghĩa | Cân nhắc |
| --- | --- | --- |
| `HingePolicy.AvoidSeparating` | Tránh vùng gập chia tách hai khu vực. | Lựa chọn hợp lý cho bố cục có điều khiển tương tác; đây là mặc định ở nhiều API directive hiện hành. |
| `HingePolicy.AvoidOccluding` | Tránh các bản lề che khuất nội dung. | Chưa nhất thiết tránh mọi nếp gập chia đôi nhưng không che khuất. |
| `HingePolicy.AlwaysAvoid` | Tránh mọi vùng bản lề được báo. | Có thể dành nhiều chỗ hơn cần thiết trên nếp gập mảnh/không che. |
| `HingePolicy.NeverAvoid` | Không tự tránh bản lề. | Không phù hợp nếu nội dung/nút quan trọng có thể rơi vào vùng bị che. |

Với màn hình có nút tương tác, thường chọn `AvoidSeparating` hoặc chính sách thận trọng hơn tùy yêu cầu. Không bật `NeverAvoid` chỉ để tăng diện tích pane.

### 5.2. Ví dụ Compose: list–detail thay đổi theo cửa sổ và bản lề

Ví dụ sau sử dụng các artifact `adaptive`, `adaptive-layout` và `adaptive-navigation`. Tạo tệp Kotlin, ví dụ `FoldAwareLessons.kt`, trong dự án đã cấu hình các thư viện tương ứng.

```kotlin
package com.example.learning

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.adaptive.ExperimentalMaterial3AdaptiveApi
import androidx.compose.material3.adaptive.currentWindowAdaptiveInfoV2
import androidx.compose.material3.adaptive.layout.HingePolicy
import androidx.compose.material3.adaptive.layout.ListDetailPaneScaffoldRole
import androidx.compose.material3.adaptive.layout.calculatePaneScaffoldDirective
import androidx.compose.material3.adaptive.navigation.NavigableListDetailPaneScaffold
import androidx.compose.material3.adaptive.navigation.rememberListDetailPaneScaffoldNavigator
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3AdaptiveApi::class)
@Composable
fun FoldAwareLessons(
    onMarkCompleted: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    val scope = rememberCoroutineScope()
    val navigator = rememberListDetailPaneScaffoldNavigator<String>(
        scaffoldDirective = calculatePaneScaffoldDirective(
            windowAdaptiveInfo = currentWindowAdaptiveInfoV2(),
            verticalHingePolicy = HingePolicy.AvoidSeparating
        )
    )

    val lessons = listOf(
        "Kotlin thực hành",
        "Jetpack Compose",
        "Coroutine và ViewModel",
        "Room và lưu trữ",
        "WorkManager"
    )

    NavigableListDetailPaneScaffold(
        navigator = navigator,
        modifier = modifier.fillMaxSize(),
        listPane = {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    "Danh sách bài học",
                    style = MaterialTheme.typography.titleLarge
                )
                lessons.forEach { lesson ->
                    TextButton(
                        onClick = {
                            scope.launch {
                                navigator.navigateTo(
                                    ListDetailPaneScaffoldRole.Detail,
                                    lesson
                                )
                            }
                        }
                    ) {
                        Text(lesson)
                    }
                }
            }
        },
        detailPane = {
            val selected = navigator.currentDestination?.contentKey
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = selected ?: "Chọn một bài học",
                    style = MaterialTheme.typography.titleLarge
                )
                Text("Nội dung bài học và tiến độ của bạn.")
                Button(
                    onClick = {
                        selected?.let(onMarkCompleted)
                    },
                    enabled = selected != null
                ) {
                    Text("Đánh dấu đã học")
                }
            }
        }
    )
}
```

Gọi trong Activity:

```kotlin
setContent {
    MaterialTheme {
        FoldAwareLessons(
            onMarkCompleted = { lesson ->
                // Chuyển event vào ViewModel ở ứng dụng thật.
                println("Đã chọn đánh dấu: " + lesson)
            }
        )
    }
}
```

Đoạn `setContent` là ví dụ vị trí gọi trong `ComponentActivity`, không phải một tệp Kotlin độc lập. Ở sản phẩm thật, chuyển `onMarkCompleted` đến ViewModel và repository để lưu bằng Room hoặc API; không dùng `println` làm lưu trữ.

**Vì sao ví dụ này phù hợp thiết bị gập?**

1. `currentWindowAdaptiveInfoV2()` lấy thông tin cửa sổ và tư thế để tính layout thích ứng.
2. `calculatePaneScaffoldDirective(...)` tạo directive; với `verticalHingePolicy = AvoidSeparating`, scaffold tránh các bản lề dọc chia tách khi bố trí pane theo API tương ứng.
3. `rememberListDetailPaneScaffoldNavigator` cùng `NavigableListDetailPaneScaffold` xử lý chuyển đổi một/hai pane khi cửa sổ thay đổi.
4. Danh sách và nút **Đánh dấu đã học** nằm **trong các pane**; bạn không dùng `Modifier.offset(x = width / 2)` để căn nút lên đường gập.
5. Phần điều khiển truy cập bằng callback rõ ràng, có thể chuyển cho ViewModel; giao diện có thể được dựng lại khi thay đổi cấu hình mà không phát sự kiện đánh dấu thêm lần nào.

**Giới hạn của ví dụ:** Đây là bố cục **list–detail**, phù hợp nhất với pane cạnh nhau theo trục ngang. Trong tư thế **tabletop** có nếp gập ngang, một trải nghiệm chia phần nội dung phía trên và điều khiển phía dưới có thể cần custom layout hoặc pattern phù hợp hơn; phần tiếp theo hướng dẫn xử lý hình học khi tự xây layout. Việc dùng scaffold không thay thế kiểm thử thực tế tại mọi tư thế.

### 5.3. Trạng thái UI và vòng đời

Trong ứng dụng Android có ViewModel, thường lưu `selectedLessonId`, dữ liệu bài, tiến độ vào ViewModel/`SavedStateHandle` hoặc nguồn dữ liệu bền vững tương ứng. Bản thân thay đổi posture có thể kéo theo thay đổi cấu hình hoặc thay đổi thông tin folding mà không tạo lại Activity; **không gắn thao tác lưu/đánh dấu vào recomposition**.

Ví dụ:

```text
Người dùng chọn bài "Compose"
   -> navigator/VM cập nhật selectedLessonId
   -> UI hiển thị chi tiết
Người dùng mở/gập thiết bị
   -> WindowAdaptiveInfo thay đổi
   -> scaffold bố trí lại pane
   -> selectedLessonId vẫn là "Compose"
   -> không tự gọi save() hoặc markCompleted() một lần nữa
```

Khi hoạt động có tải mạng hoặc Room, ViewModel và `StateFlow` giữ vai trò quản lý state và dữ liệu. Thay đổi layout **không** phải một tín hiệu để tạo tác vụ mạng mới nếu không có yêu cầu nghiệp vụ.

## 6. Khi phải tự làm layout: tính vùng an toàn theo tọa độ thực

Một ứng dụng camera, media, trình soạn thảo hình ảnh hoặc bảng điều khiển có thể cần layout riêng. Khi ấy, đừng dùng:

```kotlin
// Cách suy đoán không an toàn:
val hingeX = screenWidthPx / 2
```

`bounds` do WindowManager trả về nằm trong **hệ tọa độ window** và dùng **pixel**. Trong khi Compose có các composable bắt đầu bên dưới status bar, dùng padding hoặc có offset riêng, nên **tọa độ gốc của vùng nội dung** có thể khác (0,0) của window.

### 6.1. Hai hệ tọa độ cần phân biệt

| Giá trị | Đơn vị/hệ tọa độ | Lưu ý |
| --- | --- | --- |
| `feature.bounds` | Pixel trong window | Không phải dp và không mặc nhiên là tọa độ tương đối của một Box con. |
| `LayoutCoordinates.positionInWindow()` | Pixel trong window | Dùng xác định vị trí gốc của container Compose trong window. |
| `LayoutCoordinates.size` | Pixel của container đã được đo | Xác định hình chữ nhật thực tế container chiếm. |
| `LocalDensity` | Chuyển đổi px ↔ dp | Cần khi thiết kế kích thước Compose từ hình học pixel. |
| `Modifier.offset { IntOffset(...) }` | Offset pixel khi đặt layout | Phù hợp khi tính được vị trí từ feature bounds; phải quản lý constraints. |

Hãy **đưa cả hai hình chữ nhật về cùng một hệ tọa độ** trước khi tính giao nhau. Nếu có system bars, multi-window hay màn hình xoay, lấy số liệu ở thời điểm hiện tại.

### 6.2. Hàm thuần Kotlin tính hai miền an toàn

Để tách vấn đề hình học khỏi Compose, định nghĩa một hình chữ nhật pixel đơn giản; mã bên dưới **không phụ thuộc Android UI**, nên dễ unit test:

```kotlin
data class PixelRect(
    val left: Int,
    val top: Int,
    val right: Int,
    val bottom: Int
) {
    val width: Int get() = (right - left).coerceAtLeast(0)
    val height: Int get() = (bottom - top).coerceAtLeast(0)
}

enum class FoldAxis { VERTICAL, HORIZONTAL }

fun calculateSafeRegions(
    container: PixelRect,
    fold: PixelRect,
    axis: FoldAxis,
    extraMarginPx: Int
): List<PixelRect> {
    require(extraMarginPx >= 0)
    if (container.width == 0 || container.height == 0) return emptyList()

    return when (axis) {
        FoldAxis.VERTICAL -> {
            // Nếp gập dọc: cần cắt từ trái sang phải.
            if (fold.right < container.left ||
                fold.left > container.right ||
                fold.bottom <= container.top ||
                fold.top >= container.bottom
            ) {
                listOf(container)
            } else {
                val leftEnd =
                    (fold.left - extraMarginPx)
                        .coerceIn(container.left, container.right)
                val rightStart =
                    (fold.right + extraMarginPx)
                        .coerceIn(container.left, container.right)

                listOf(
                    PixelRect(
                        container.left, container.top,
                        leftEnd, container.bottom
                    ),
                    PixelRect(
                        rightStart, container.top,
                        container.right, container.bottom
                    )
                ).filter { it.width > 0 && it.height > 0 }
            }
        }
        FoldAxis.HORIZONTAL -> {
            // Nếp gập ngang: cần cắt từ trên xuống dưới.
            if (fold.bottom < container.top ||
                fold.top > container.bottom ||
                fold.right <= container.left ||
                fold.left >= container.right
            ) {
                listOf(container)
            } else {
                val topEnd =
                    (fold.top - extraMarginPx)
                        .coerceIn(container.top, container.bottom)
                val bottomStart =
                    (fold.bottom + extraMarginPx)
                        .coerceIn(container.top, container.bottom)

                listOf(
                    PixelRect(
                        container.left, container.top,
                        container.right, topEnd
                    ),
                    PixelRect(
                        container.left, bottomStart,
                        container.right, container.bottom
                    )
                ).filter { it.width > 0 && it.height > 0 }
            }
        }
    }
}
```

Hàm trên mô tả **một feature chính** chạy ngang/dọc qua container, phù hợp tình huống thực hành. Nó vẫn tạo khoảng trống nếu nếp gập có **bề rộng bằng 0** nhưng `isSeparating` yêu cầu chia pane: `extraMarginPx` chừa khoảng cách khỏi đường gập. Với nhiều feature, các vùng safe phải được xử lý và cắt tiếp theo từng feature, không chỉ gọi hàm một lần.

Không tự dùng `calculateSafeRegions` cho **mọi** feature:

- Nếu `occlusionType == FULL`, luôn loại trừ dải bị che; việc thêm margin là lựa chọn an toàn cho UI.
- Nếu `isSeparating == true`, tránh để các nút quan trọng băng qua đường gập và cân nhắc chia pane, kể cả `occlusionType == NONE`.
- Nếu `occlusionType == NONE` và `isSeparating == false`, có thể không cần chia pane; bố cục bình thường có thể tiếp tục khi không có yêu cầu trải nghiệm riêng.

### 6.3. Tự đối chiếu phép tính

**Ví dụ A — book posture với bản lề rộng 20 px:**

```text
Container (window): [0, 0, 1000, 1600]
Fold dọc:          [490, 0, 510, 1600]
Margin:            20 px mỗi phía

Miền trái:         [0,   0, 470, 1600]
Miền phải:         [530, 0, 1000, 1600]

Vùng tránh: x từ 470 đến 530 (rộng 60 px).
```

**Ví dụ B — tabletop với bản lề cao 20 px:**

```text
Container (window): [0, 0, 800, 1200]
Fold ngang:        [0, 590, 800, 610]
Margin:            16 px mỗi phía

Miền trên:         [0, 0, 800, 574]
Miền dưới:         [0, 626, 800, 1200]

Vùng tránh: y từ 574 đến 626 (cao 52 px).
```

**Ví dụ C — nếp gập dọc không có bề rộng:**

```text
Container: [0, 0, 1000, 1600]
Fold:      [500, 0, 500, 1600]
Margin:    20 px

Miền trái:  [0, 0, 480, 1600]
Miền phải:  [520, 0, 1000, 1600]
```

Các giá trị trong ví dụ là **dữ liệu mô phỏng**, không phải thông số chung của thiết bị gập nào. Để lấy margin tương đương **16 dp** trong code Android, dùng `LocalDensity` chuyển `16.dp` sang pixel thay vì mặc định 16 dp bằng 16 px trên mọi màn hình.

### 6.4. Gắn hình học vào Compose

Nếu bạn tự triển khai một container:

1. Nhận `FoldingFeature` từ `collectFoldingFeaturesAsState()`.
2. Dùng `Modifier.onGloballyPositioned { coordinates -> ... }` lấy `positionInWindow()` và `size` của **container thực sự**.
3. Đưa container và `feature.bounds` về cùng hệ tọa độ pixel window.
4. Dùng `calculateSafeRegions(...)` tạo các vùng có thể đặt nội dung.
5. Đặt các pane con bằng một layout tôn trọng kết quả đo/constraints, hoặc chuyển các vùng pixel thành kích thước và offset phù hợp trong Compose.
6. Nếu một miền quá hẹp để chứa nút/text tối thiểu, chọn một pane khác hoặc hiển thị một màn hình cuộn thay thế.

Ví dụ lấy tọa độ container:

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInWindow
import kotlin.math.roundToInt

@Composable
fun WindowCoordinateExample() {
    var containerRect by remember { mutableStateOf<PixelRect?>(null) }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .onGloballyPositioned { coordinates ->
                val offset = coordinates.positionInWindow()
                val left = offset.x.roundToInt()
                val top = offset.y.roundToInt()
                val next = PixelRect(
                    left = left,
                    top = top,
                    right = left + coordinates.size.width,
                    bottom = top + coordinates.size.height
                )
                if (containerRect != next) containerRect = next
            }
    ) {
        // containerRect là vùng Box trong window, đơn vị pixel.
        // Từ đây kết hợp với FoldingFeature.bounds để tính vùng an toàn.
    }
}
```

**Đây là ví dụ đo vị trí**, chưa phải layout hai pane hoàn chỉnh. Hàm thuần ở mục 6.2 quyết định hình học; bước bố trí child phải tính thêm constraints, hệ tọa độ cục bộ, window insets và khả năng cuộn. Không đặt trực tiếp `feature.bounds.left` vào `Modifier.offset(x = ...dp)`, bởi đó là **pixel trong window**, không phải dp tương đối với Box.

Với ứng dụng thông thường, ưu tiên scaffold thích ứng của Material 3 để tránh gánh nặng này. Chỉ tự xây layout nếu thiết kế cần điều khiển cụ thể không được scaffold hỗ trợ.

## 7. Tư thế book và tabletop trong ứng dụng học tập

### 7.1. Book: danh sách bên trái, nội dung bên phải

Với nếp gập **dọc** và tách hai panel:

- Pane trái: danh sách chủ đề, ô tìm kiếm, bộ lọc.
- Pane phải: nội dung bài, nút lưu ghi chú/đánh dấu đã học.
- Mỗi pane có padding trong, tránh mép bản lề.
- Dòng chữ và ô nhập của pane phải **không** kéo qua đường gập.

Khi màn hình quá hẹp, chuyển sang **một pane** và điều hướng danh sách → chi tiết. Việc giữ `selectedLessonId` cho phép chuyển hai pane ↔ một pane mà không mất bài đang đọc.

### 7.2. Tabletop: nội dung ở trên, điều khiển ở dưới

Với nếp gập **ngang** khi thiết bị ở trạng thái `HALF_OPENED`:

- Pane trên: video/flashcard/tài liệu đang xem.
- Pane dưới: nút phát, tua, chuyển bài, nhập câu trả lời.
- Các điều khiển có kích thước đủ bấm, nằm trong **miền dưới**; không neo một thanh công cụ cố định đúng tọa độ trung tâm.
- Khi thiết bị trở lại phẳng, bố cục có thể thay đổi sang dạng một cột hoặc hai cột tùy **window size**.

Nếu chiều cao miền dưới không đủ cho một form dài, dùng vùng có thể cuộn; tránh ép toàn bộ nội dung khiến nút cuối mất khỏi màn hình. Không dựa vào mỗi `WindowSizeClass` để xác định tabletop: cần `FoldingFeature`.

### 7.3. Khi không có FoldingFeature

Điện thoại thường, tablet hay một cửa sổ không giao với nếp gập có thể không báo feature:

```kotlin
val fold = features.firstOrNull()
if (fold == null) {
    // Bố cục thông thường dựa trên kích thước cửa sổ.
} else {
    // Xét isSeparating, occlusionType, bounds và orientation.
}
```

Đừng giả định danh sách luôn có phần tử rồi gọi `features[0]`. Khi người dùng di chuyển app sang một display khác, thu nhỏ cửa sổ hoặc đổi posture, dữ liệu feature có thể thay đổi; UI nên phản ánh trạng thái hiện tại.

## 8. Bảo toàn state và tránh phát lại thao tác khi đổi tư thế

Thay đổi tư thế có thể thay đổi kích thước cửa sổ, kích hoạt re-layout hoặc tái tạo Activity nếu xảy ra configuration change. Mục tiêu trải nghiệm là **giữ công việc người dùng đang làm**:

- bài học đang mở;
- ô nhập ghi chú dở;
- vị trí cuộn hợp lý;
- trạng thái phát video nếu có;
- thao tác lưu đang được ViewModel/repository xử lý.

Quy tắc triển khai:

1. Giữ state nghiệp vụ có vòng đời phù hợp trong **ViewModel**, quan sát bằng `StateFlow` hoặc loại state tương đương.
2. Với những state UI có thể lưu qua cơ chế saved instance state, dùng `rememberSaveable` hoặc `SavedStateHandle` tùy chủ sở hữu.
3. Khi cập nhật cấu trúc layout, **không gọi `save()`, gửi API, hay tạo Job mới từ thân composable** chỉ vì màn hình chuyển một pane sang hai pane.
4. Dùng callback sự kiện người dùng để bắt đầu lưu/đánh dấu. Nếu cần một tác vụ dài phải tiếp tục khi ứng dụng mất tiến trình, cân nhắc **WorkManager** cùng lưu trạng thái bền vững; `viewModelScope` chỉ sống cùng ViewModel.

Ví dụ luồng:

```text
Đang nhập ghi chú trong màn hình hẹp
        |
Mở thiết bị gập
        |
WindowAdaptiveInfo/FoldingFeature đổi
        |
Compose bố trí lại list–detail
        |
Ghi chú vẫn là dữ liệu đang nhập
        |
Chỉ khi người dùng bấm Lưu mới gọi repository
```

Nếu dữ liệu được lưu trong **Room**, Room Flow có thể phát bản ghi mới, khiến Compose recompose. Đây là cập nhật thông tin bình thường, không phải lý do để phát thêm thao tác lưu. Khi đang offline và cần đồng bộ với server, vẫn phải tách riêng trạng thái **đã lưu cục bộ** và **đã đồng bộ**.

## 9. Kiểm thử trên emulator và thiết bị thật

### 9.1. Cấu hình thử nghiệm

Trong Android Studio Device Manager, chọn một AVD hỗ trợ gập như Pixel Fold hoặc một mẫu foldable tương ứng với bản Android/System Image bạn đang sử dụng. Có thể dùng **Resizable Emulator** để kiểm tra thay đổi kích thước và thêm một AVD điện thoại thường để kiểm tra fallback.

Các thao tác cụ thể phụ thuộc phiên bản Android Emulator:

- **Fold / Unfold** trong thanh điều khiển emulator hoặc Extended Controls để chuyển màn hình ngoài/trong.
- Với emulator có cấu hình cảm biến thích hợp, dùng mục posture/virtual sensors để thử trạng thái gập một phần.
- **Rotate** để kiểm tra hướng dọc/ngang.
- Kéo thay đổi kích thước cửa sổ (trên cấu hình hỗ trợ), chạy split screen hoặc multi-window.

Trong bản Emulator hiện hành có hỗ trợ các lệnh console, có thể chạy:

```text
adb emu fold
adb emu unfold
adb emu rotate
```

Các lệnh này **chỉ có tác dụng trên emulator tương thích**, không phải lệnh điều khiển cơ cấu gập của điện thoại vật lý. Nếu đang có nhiều emulator, dùng `adb -s <serial> emu ...` để chỉ rõ thiết bị. Thử qua UI emulator thường dễ hơn khi bắt đầu.

### 9.2. Ma trận kiểm tra

| Trường hợp | Bố cục mong đợi | Thao tác cần kiểm tra |
| --- | --- | --- |
| Điện thoại thường, cửa sổ compact | Một pane, danh sách/chi tiết qua điều hướng. | Mở bài, quay lại, nút Lưu/Đánh dấu dễ bấm. |
| Foldable mở phẳng, cửa sổ rộng | Có thể hiện hai pane khi phù hợp. | Không mất lựa chọn khi đổi bố cục. |
| Bản lề dọc chia tách, `isSeparating == true` | Nội dung quan trọng nằm ở hai phía, tránh dải gập. | Chạm mép các pane; không có nút phủ vùng bản lề. |
| Bản lề che khuất, `occlusionType == FULL` | Không có text/click target trong `bounds`. | Nhãn và vùng chạm vẫn đọc/bấm được. |
| Tabletop, nếp gập ngang | Nội dung và điều khiển nằm ở vùng thích hợp. | Chuyển bài/phát/tạm dừng, dùng bàn phím nếu có. |
| Gập đóng, chuyển sang màn hình ngoài | Bố cục một cột/hẹp. | Giữ bài đang mở, text chưa lưu và scroll khi có thể. |
| Xoay / resize / split screen | Layout đo lại theo vùng cửa sổ mới. | Không tràn nút, không tạo sự kiện lưu lặp. |
| Font scale lớn / TalkBack | UI có thể cuộn và nhãn rõ ràng. | Focus, vùng chạm, thứ tự đọc, nội dung không bị cắt. |
| Không báo FoldingFeature | Fallback theo window size, không crash. | Các chức năng chính vẫn dùng được. |

**Đừng dùng duy nhất một ảnh chụp màn hình để kết luận tương tác đúng.** Cần thật sự nhấn nút, nhập liệu, cuộn, chuyển bài và dùng công cụ accessibility trên từng tư thế.

### 9.3. Quan sát thông tin gập để chẩn đoán

Trong môi trường debug, có thể hiển thị hoặc ghi log:

```kotlin
val feature = features.firstOrNull()
val text = if (feature == null) {
    "Không có FoldingFeature"
} else {
    "state=" + feature.state +
        ", orientation=" + feature.orientation +
        ", separating=" + feature.isSeparating +
        ", occlusion=" + feature.occlusionType +
        ", bounds=" + feature.bounds
}
```

Đoạn trên nằm trong scope có biến `features` (ví dụ composable ở mục 3), không phải chương trình độc lập. Khi layout bị cắt bất thường, so sánh `bounds` với **vùng thực tế của container**. Không giả định mọi emulator có bản lề vật lý đều báo `occlusionType == FULL` trong mọi chế độ.

## 10. Kiểm thử logic vùng an toàn bằng unit test

Hàm `calculateSafeRegions` ở mục 6.2 chỉ dùng kiểu Kotlin thuần, nên có thể kiểm tra bằng JUnit mà **không cần emulator**:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class FoldSafeRegionTest {
    @Test
    fun verticalHingeCreatesTwoRegions() {
        val result = calculateSafeRegions(
            container = PixelRect(0, 0, 1000, 1600),
            fold = PixelRect(490, 0, 510, 1600),
            axis = FoldAxis.VERTICAL,
            extraMarginPx = 20
        )
        assertEquals(
            listOf(
                PixelRect(0, 0, 470, 1600),
                PixelRect(530, 0, 1000, 1600)
            ),
            result
        )
    }

    @Test
    fun zeroWidthSeamStillGetsMargin() {
        val result = calculateSafeRegions(
            PixelRect(0, 0, 1000, 1600),
            PixelRect(500, 0, 500, 1600),
            FoldAxis.VERTICAL,
            extraMarginPx = 20
        )
        assertEquals(480, result.first().right)
        assertEquals(520, result.last().left)
    }

    @Test
    fun horizontalHingeCreatesTopAndBottomRegions() {
        val result = calculateSafeRegions(
            PixelRect(0, 0, 800, 1200),
            PixelRect(0, 590, 800, 610),
            FoldAxis.HORIZONTAL,
            extraMarginPx = 16
        )
        assertEquals(
            listOf(
                PixelRect(0, 0, 800, 574),
                PixelRect(0, 626, 800, 1200)
            ),
            result
        )
    }

    @Test
    fun featureOutsideWindowKeepsWholeContainer() {
        val whole = PixelRect(0, 0, 400, 800)
        val result = calculateSafeRegions(
            whole,
            PixelRect(900, 0, 920, 800),
            FoldAxis.VERTICAL,
            extraMarginPx = 16
        )
        assertEquals(listOf(whole), result)
    }
}
```

Đặt test trong `src/test` của module có dependency JUnit 4. Bốn test kiểm tra **thuật toán tách vùng**, không chứng minh rằng các nút Compose đã nằm đúng vị trí. Để kiểm tra layout cuối, cần thêm **instrumented Compose UI test** hoặc kiểm thử thủ công trên emulator.

### 10.1. Một phép assert cần có trong UI test

Với một nút quan trọng, có thể gắn `Modifier.testTag("markCompleted")` và dùng Compose UI test kiểm tra nút hiện diện, được enable, sau đó nhấn để xác nhận callback. Muốn chứng minh nó **không giao vùng gập**, cần đo bounds trên màn hình trong hệ tọa độ phù hợp và so sánh với vùng tránh đã tính.

Ví dụ điều kiện mang tính thuật toán:

```kotlin
fun overlaps(a: PixelRect, b: PixelRect): Boolean =
    maxOf(a.left, b.left) < minOf(a.right, b.right) &&
        maxOf(a.top, b.top) < minOf(a.bottom, b.bottom)

// Kỳ vọng trong test:
// assertFalse(overlaps(markButtonBoundsInWindow, excludedHingeRect))
```

**Cả hai đối số phải là pixel trong hệ tọa độ window.** Nếu lấy bounds qua Compose UI testing API ở hệ tọa độ root và lấy `FoldingFeature.bounds` ở hệ tọa độ window, phải chuyển đổi trước; nếu không test có thể “pass” nhưng vị trí thực tế vẫn sai.

## 11. Những lỗi thiết kế và triển khai dễ gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Nút nằm giữa hai màn hình, chạm không được. | Tính layout chỉ theo tổng width, bỏ qua `FoldingFeature`. | Dùng adaptive scaffold hoặc loại trừ vùng hinge từ `bounds`. |
| Nút vẫn gần vùng gập dù `occlusionType == NONE`. | Tin rằng `NONE` nghĩa là dễ thao tác mọi vị trí. | Kiểm tra `isSeparating` và thêm khoảng đệm cho điều khiển. |
| Máy hai màn hình mở phẳng nhưng app không chia pane. | Chỉ kiểm tra `state == HALF_OPENED`. | Xét `isSeparating` và orientation kể cả khi `FLAT`. |
| Nút bị lệch khi bật status bar/edge-to-edge. | Dùng pixel window như dp cục bộ của Compose. | Chuyển về cùng hệ tọa độ với `positionInWindow()` và density. |
| UI chỉ đúng khi gập nằm ở chính giữa. | Hardcode `screenWidth / 2`. | Dùng `feature.bounds` thực tế, thử nhiều thiết bị và resize. |
| Nửa dưới tabletop không đủ chỗ. | Ép form dài trong một vùng nhỏ. | Dùng scrolling, bố cục thay thế hoặc thay thứ tự ưu tiên nội dung. |
| Text dài chạy qua bản lề. | Dùng một hàng full-window chứa văn bản quan trọng. | Chia thành pane có width riêng, wrap text trong mỗi pane. |
| Mất bài đã chọn khi xoay/gập. | Selected ID chỉ nằm trong state không được giữ thích hợp. | Đưa state vào ViewModel/`rememberSaveable` theo vòng đời và nhu cầu. |
| Vừa gập/mở thì gửi lại thao tác Lưu. | Lưu từ thân composable hoặc effect khởi phát sai. | Chỉ gửi qua event người dùng hoặc quy trình có hợp đồng rõ, giữ trạng thái ViewModel. |
| Máy thường crash vì feature rỗng. | Dùng `features[0]` không kiểm tra. | Dùng `firstOrNull()` và fallback. |
| UI ổn trong Preview nhưng lỗi trên máy gập thật. | Preview không mô phỏng đầy đủ hinge/occlusion/touch. | Kiểm tra AVD foldable, posture và thiết bị thực nếu có. |
| Thêm `safeDrawingPadding()` nhưng hinge vẫn phủ chữ. | Nhầm window insets với vùng fold. | Xử lý riêng folding feature và safe insets. |

## 12. Bài thực hành: màn hình học bài trên thiết bị gập

**Tình huống:** Bạn đang phát triển ứng dụng học Android. Màn hình có danh sách 5 bài học, pane chi tiết và nút **Đánh dấu đã học**. Khi mở trên điện thoại nhỏ, người dùng xem danh sách rồi vào chi tiết. Khi mở máy gập có nếp dọc, có thể đặt danh sách bên trái và chi tiết bên phải. Trong tư thế tabletop, nút thao tác phải nằm ở vùng dễ tiếp cận và không che bởi đường gập ngang.

**Dữ kiện bài thực hành:**

- Danh sách: `Kotlin`, `Compose`, `Coroutine`, `Room`, `WorkManager`.
- Bắt đầu với bài `Compose` được chọn; người dùng có thể chọn bài khác.
- Mỗi nút thao tác nên có vùng chạm tối thiểu khoảng **48 dp** và nhãn đọc được.
- Trong phần kiểm tra hình học, dùng margin bảo vệ **16 dp** quanh nếp gập.
- Có thể dùng một emulator foldable, một emulator phone. Nếu không có phần cứng gập, sử dụng các trường hợp `PixelRect` mô phỏng và giải thích giới hạn của kiểm thử đó.

**Yêu cầu:**

1. Tạo màn hình Compose list–detail bằng `NavigableListDetailPaneScaffold` hoặc một bố cục thích ứng phù hợp.
2. Quan sát `collectFoldingFeaturesAsState()` để hiển thị thông tin về orientation, state, `isSeparating` và `occlusionType` trong chế độ debug.
3. Khi có bản lề dọc chia pane, giữ danh sách và chi tiết **không chồng** lên vùng bản lề; dùng `HingePolicy.AvoidSeparating` hoặc xử lý safe region tương đương.
4. Đặt nút **Đánh dấu đã học** trong pane chi tiết, cách mép bản lề và không bị cắt khi phóng chữ. Không gắn nút vào tọa độ cố định dựa trên kích thước toàn màn hình.
5. Với tư thế tabletop, đề xuất và triển khai layout gồm vùng xem bài và vùng điều khiển phía dưới, dùng `bounds` để tránh nếp gập ngang nếu thiết kế tùy biến.
6. Ghi lại khi mở phẳng → gập một phần → đóng → mở lại, ứng dụng vẫn hiển thị đúng **bài đang chọn** và không tự gửi lại sự kiện đánh dấu.
7. Chạy bốn unit test của `calculateSafeRegions`; thêm ít nhất một kiểm tra tương tác thực tế trên emulator.
8. Lập bảng bằng chứng gồm tư thế, trạng thái `FoldingFeature`, vị trí vùng tránh, nút có nhấn được hay không và ảnh chụp tương ứng.

### Tiêu chí tự đối chiếu

| Tiêu chí | Đạt khi |
| --- | --- |
| Thu thập feature | Không crash khi `features` rỗng; cập nhật thông tin khi thay posture. |
| Hinge/occlusion | Không có text hoặc nút quan trọng nằm trong vùng `FULL`; có khoảng cách phù hợp với nếp gập chia tách. |
| Tương tác | Nút quan trọng nhấn được ở mỗi posture, có nhãn và kích thước phù hợp. |
| Bố cục | Cửa sổ hẹp hiển thị một pane; cửa sổ rộng có thể hiện hai pane, tôn trọng bản lề. |
| State | Bài học đang chọn không mất khi thay đổi kích thước/tư thế trong những trường hợp được hỗ trợ. |
| Logic hình học | Hai miền an toàn được tính đúng với hinge dọc, ngang và dải gập mỏng. |
| Thử nghiệm | Đã quan sát bằng emulator/thiết bị; không chỉ dựa vào một ảnh Preview. |

### Gợi ý xử lý tình huống khó

- Nếu `bounds` báo dải rộng **0 px** nhưng `isSeparating == true`, vẫn chừa một khoảng đệm logic để không đặt nút chính ngay trên đường gập.
- Nếu vùng còn lại chỉ đủ chứa một nút nhưng không đủ cho form, cho phép cuộn hoặc chuyển sang một pane.
- Nếu thay đổi posture không làm Activity recreate, Compose vẫn có thể recompose khi folding features thay đổi; không đợi callback cấu hình mới để cập nhật.
- Nếu một pane nằm dưới system bars trong chế độ edge-to-edge, áp window insets ngoài cơ chế tránh hinge.
- Nếu danh sách dài, dùng `LazyColumn` và key ổn định; trường hợp bài thực hành 5 mục có thể dùng `Column` để tập trung vào bản lề.

## 13. Câu hỏi tự kiểm tra

**1. Vì sao một layout hai cột dùng `Row(Modifier.fillMaxWidth())` có thể không an toàn trên foldable?**  
Vì hai cột có thể được chia theo chiều rộng tổng nhưng vẫn đè lên dải bản lề. Cần xem `FoldingFeature` và tránh vùng giao nhau, hoặc dùng adaptive scaffold thích hợp.

**2. `occlusionType == NONE` có nghĩa là đặt nút ở ngay đường gập luôn ổn không?**  
Không. Nó chỉ nói vùng đó không che khuất hoàn toàn; khi `isSeparating == true`, vùng gập vẫn có thể khó tiếp cận.

**3. Nếu `state == FLAT`, có thể bỏ qua bản lề không?**  
Không. Thiết bị hai màn hình có thể báo `FLAT` nhưng vẫn là hai khu vực vật lý chia tách.

**4. Vì sao `feature.bounds.left` không thể dùng trực tiếp làm `Modifier.offset(x = ...dp)`?**  
Vì `bounds` là pixel trong tọa độ window; `offset` theo dp là tọa độ cục bộ của composable và bị ảnh hưởng bởi density, vị trí container.

**5. Dựa vào `HALF_OPENED` và `orientation == HORIZONTAL` nhận diện tư thế gì?**  
Thường là **tabletop posture**; bố cục có thể chia phần nội dung trên và điều khiển dưới.

**6. `HingePolicy.AvoidSeparating` và `AvoidOccluding` khác nhau ở đâu?**  
`AvoidSeparating` tránh các bản lề chia tách hai miền logic; `AvoidOccluding` chỉ tránh bản lề che khuất. Một nếp gập chia tách có thể không che khuất hoàn toàn.

**7. Vì sao cần kiểm thử trên emulator dù các unit test hình học đã pass?**  
Unit test chỉ xác nhận phép tính vùng, không đảm bảo Compose đặt các nút đúng, không bị hệ thống che, không tràn text và nhận chạm thật.

**8. Khi gập máy làm Compose recompose, có nên tự gửi lại thao tác “Đánh dấu đã học” không?**  
Không. Recomposition là cập nhật giao diện; đánh dấu nên khởi phát khi người dùng bấm, sau đó ViewModel/repository xử lý.

**9. Vì sao WorkManager không giúp giải quyết việc nút bị khuất trong bản lề?**  
WorkManager xử lý tác vụ nền bền vững. Vị trí nút và khả năng tương tác là trách nhiệm của layout/WindowManager/Compose; đây là hai vấn đề khác nhau.

## 14. Nguồn tài liệu Android chính thức

Các API thích ứng có thể tiếp tục thay đổi theo phiên bản Jetpack Compose và AndroidX. Khi sử dụng trong một dự án đang triển khai, đối chiếu với tài liệu và release notes tương ứng:

- [Make your app fold aware — Android Developers](https://developer.android.com/develop/adaptive-apps/guides/foldables/make-your-app-fold-aware): `collectFoldingFeaturesAsState`, tư thế book/tabletop, bản lề và `bounds`.
- [Learn about foldables](https://developer.android.com/develop/adaptive-apps/guides/foldables/learn-about-foldables): các kiểu thiết bị, trạng thái gập và vùng che khuất.
- [FoldingFeature API reference](https://developer.android.com/reference/kotlin/androidx/window/layout/FoldingFeature): `isSeparating`, `orientation`, `occlusionType`, `bounds` và `state`.
- [HingePolicy API reference](https://developer.android.com/reference/kotlin/androidx/compose/material3/adaptive/layout/HingePolicy): các chính sách tránh bản lề trong adaptive layout.
- [Build a list-detail layout](https://developer.android.com/develop/adaptive-apps/guides/list-detail): Material 3 Adaptive, pane scaffold, navigation và chuyển đổi bố cục.
- [Canonical layouts](https://developer.android.com/develop/adaptive-apps/guides/canonical-layouts): list–detail, supporting pane và feed theo kích thước cửa sổ.
- [Test different screen and window sizes](https://developer.android.com/training/testing/different-screens): kiểm thử resize, trạng thái thiết bị và thay đổi cấu hình.
- [Libraries and tools to test different screen sizes](https://developer.android.com/training/testing/different-screens/tools): emulator và Espresso Device để kiểm thử nhiều tư thế.
- [Android Emulator control for adaptive app development](https://developer.android.com/blog/posts/emulator-control-for-adaptive-app-development): lệnh fold/unfold/rotate trong môi trường emulator hỗ trợ.

**Kết quả cần nhớ:** **Đặt điều khiển trong vùng thực sự nhìn thấy và chạm được của cửa sổ hiện tại.** Dùng `FoldingFeature` để nhận diện vị trí, mức che và việc chia tách; dùng Material 3 Adaptive khi phù hợp; nếu tự xây layout, tính toán theo tọa độ window và chừa khoảng an toàn quanh bản lề. Kiểm thử bằng gập/mở, xoay, resize và tương tác thật, đồng thời giữ trạng thái bài học nhất quán khi bố cục thay đổi.
