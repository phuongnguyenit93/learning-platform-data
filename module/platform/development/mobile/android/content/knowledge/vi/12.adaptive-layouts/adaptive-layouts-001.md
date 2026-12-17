# Chọn bố cục theo không gian cửa sổ thay vì tên loại thiết bị

## 1. Vì sao “điện thoại hay máy tính bảng?” là câu hỏi chưa đúng?

Giả sử bạn phát triển ứng dụng học Android bằng **Kotlin và Jetpack Compose**. Màn hình **Danh sách bài học** có thể hiển thị theo hai cách:

- Khi không gian hẹp, người dùng chọn một bài trong danh sách để chuyển sang màn hình chi tiết.
- Khi không gian rộng, danh sách nằm bên trái, nội dung bài được chọn nằm bên phải.

Người mới thường viết điều kiện: **“Nếu là tablet thì hiện hai cột, nếu là phone thì hiện một cột.”** Cách nghĩ này dễ sai, vì một thiết bị có thể cung cấp nhiều kích thước cửa sổ khác nhau cho ứng dụng:

- Một máy tính bảng chạy app ở **split-screen** hoặc cửa sổ nổi có thể chỉ cấp phần diện tích nhỏ.
- Một điện thoại gập khi mở rộng có thể cấp đủ chỗ cho hai khung nội dung.
- Một ứng dụng chạy trong cửa sổ có thể **thay đổi kích thước liên tục** trên thiết bị hỗ trợ desktop windowing hoặc ChromeOS.
- Một chiếc điện thoại xoay ngang có thể có **chiều rộng lớn hơn** nhưng **chiều cao thấp**, khiến bố cục hai khung vẫn chật.
- Cùng một thiết bị có thể chuyển đổi giữa nhiều trạng thái gập, xoay hoặc đa nhiệm mà không cần cài lại ứng dụng.

Vì vậy, câu hỏi phù hợp hơn là:

> **“Cửa sổ mà ứng dụng đang được cấp có bao nhiêu không gian sử dụng được, và bố cục nào phù hợp với không gian đó?”**

Đây là bài học thuộc chương **Bố cục thích ứng** của module **ANDROID_APPLICATION_DEVELOPMENT**. Mô-đun xây dựng ứng dụng Android bằng Kotlin và Compose, tổ chức UI bằng ViewModel và luồng dữ liệu, lưu trong Room, đồng bộ khi mất mạng bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và chuẩn bị phát hành qua Google Play. Bố cục thích ứng giúp toàn bộ các màn hình ấy hoạt động nhất quán trên nhiều kích thước cửa sổ.

**Sau bài học**, bạn có thể giải thích vì sao tên thiết bị không đủ để quyết định bố cục; hiểu **window size classes** và các điểm ngắt; dùng API Material 3 Adaptive trong Compose; tạo màn hình một khung/hai khung cùng dùng một nguồn state; và thiết kế các ca kiểm thử resize, xoay, split-screen và foldable.

## 2. Phân biệt thiết bị, màn hình, cửa sổ và vùng của composable

Bốn khái niệm này dễ bị đánh đồng:

| Khái niệm | Ý nghĩa | Có nên dùng để quyết định bố cục? |
| --- | --- | --- |
| **Loại thiết bị** | Phone, tablet, foldable, Chromebook... | Không dùng như điều kiện chính: không phản ánh cửa sổ app đang được cấp |
| **Màn hình vật lý** | Kích thước tấm nền và mật độ điểm ảnh của thiết bị | Không đủ: app có thể chỉ chiếm một phần màn hình |
| **Cửa sổ ứng dụng** | Phần màn hình Android đang cấp cho app, có thể thay đổi khi đa nhiệm, xoay hoặc gập | **Phù hợp để chọn cấu trúc bố cục cấp màn hình** |
| **Kích thước khả dụng của composable** | Không gian parent thực sự cấp cho một thành phần sau padding, insets, navigation rail... | **Phù hợp để bố trí thành phần bên trong**, ví dụ card đổi từ hàng ngang sang dọc |

Sơ đồ tư duy:

~~~mermaid
flowchart TD
    A["Thiết bị vật lý"] --> B["Màn hình của thiết bị"]
    B --> C["Cửa sổ được cấp cho app"]
    C --> D["Window size class<br/>quyết định bố cục cấp màn hình"]
    C --> E["Insets / thanh điều hướng / padding"]
    E --> F["Không gian thực tế của composable"]
    F --> G["BoxWithConstraints / Modifier<br/>quyết định bố cục cục bộ"]
~~~

**Điểm quan trọng:** width/height size class liên quan tới **cửa sổ**, không phải tên phần cứng. Còn khi thiết kế một ô thẻ bên trong navigation rail và pane phụ, **kích thước thực của ô thẻ** mới là yếu tố cần xét; không nên bắt mọi card dùng một quy tắc dựa vào chiều rộng cửa sổ tổng.

### Responsive khác adaptive như thế nào?

- **Responsive:** cùng cấu trúc nội dung nhưng co giãn theo không gian, ví dụ một card giãn chiều ngang, text xuống dòng hoặc padding thay đổi.
- **Adaptive:** thay đổi rõ cấu trúc và cách điều hướng khi đủ chỗ, ví dụ từ **một pane** sang **list–detail hai pane**, hoặc từ thanh điều hướng dưới sang navigation rail.

Trong ứng dụng Compose thực tế, hai kỹ thuật thường đi cùng nhau. Một màn hình có thể dùng **adaptive decision** để chọn một/hai pane, còn các thành phần bên trong mỗi pane vẫn dùng **responsive sizing**.

## 3. Window size classes: chuẩn hóa quyết định theo không gian

Android cung cấp hệ thống **window size classes** để phân loại kích thước cửa sổ theo các khoảng **dp (density-independent pixel)**. Chiều rộng và chiều cao được đánh giá **độc lập**.

Theo hướng dẫn Android Developers hiện tại:

| Nhóm chiều rộng cửa sổ | Khoảng width | Ví dụ chính sách UI khả thi |
| --- | --- | --- |
| **Compact** | width < 600 dp | Thường một pane; navigation bar ở dưới |
| **Medium** | 600 ≤ width < 840 dp | Một pane thoáng hơn; tùy nội dung có thể dùng rail |
| **Expanded** | 840 ≤ width < 1200 dp | Thường cân nhắc list–detail hai pane |
| **Large** | 1200 ≤ width < 1600 dp | Hai pane có không gian rộng; có thể thêm supporting content |
| **Extra-large** | width ≥ 1600 dp | Bố cục desktop/khung lớn nếu phù hợp |

Bên cạnh chiều rộng, nhóm chiều cao là:

| Nhóm chiều cao | Khoảng height | Ý nghĩa thực tế |
| --- | --- | --- |
| **Compact** | height < 480 dp | Không đủ chiều dọc cho nhiều dạng layout phức tạp |
| **Medium** | 480 ≤ height < 900 dp | Không gian dọc thông thường |
| **Expanded** | height ≥ 900 dp | Có nhiều chiều cao cho nội dung và điều hướng |

**Các breakpoint trên được tính bằng dp, không phải px.** Nếu cửa sổ có chiều rộng 1.200 pixel vật lý, điều đó **không có nghĩa** cửa sổ rộng 1.200 dp. Mật độ hiển thị ảnh hưởng tới phép quy đổi.

Những khoảng size class là **quy ước để thiết kế và thử nghiệm**, không phải lệnh bắt buộc rằng mọi ứng dụng ở width ≥ 840 dp phải hiện hai pane. Nếu nội dung chỉ có một form hẹp, dùng một cột với giới hạn max width có thể tốt hơn.

### Size class không phải nhãn cố định của thiết bị

Một tablet có thể lần lượt rơi vào **Expanded**, **Medium**, rồi **Compact** khi thu nhỏ app. Một foldable có thể chuyển từ Compact ở màn hình ngoài sang Expanded trên màn hình trong. Hãy coi size class là **trạng thái môi trường của ứng dụng tại thời điểm hiện tại**, không lưu cố định theo máy.

Nếu dùng điều kiện kiểu `isTablet`, `Build.MODEL` hay `screenWidthDp` giả định là bề ngang vật lý, ứng dụng dễ chọn layout sai trong chế độ đa nhiệm. Các resource qualifier như `sw600dp` có giá trị trong những mục đích phân phối tài nguyên nhất định, nhưng không thay cho việc đánh giá **cửa sổ đang cấp cho app** khi phải thay layout động.

### Khi nào cần xét thêm chiều cao?

Ví dụ một cửa sổ có **900 dp chiều rộng nhưng chỉ 420 dp chiều cao**. Chỉ xét chiều rộng sẽ chọn Expanded và có thể đặt hai pane cạnh nhau; tuy nhiên vùng đọc bị thấp, toolbar và bàn phím có thể chiếm nhiều không gian. Với ứng dụng học tập, bạn có thể quyết định chỉ hiện một pane trong trạng thái **height Compact**.

Đây là **quy tắc thiết kế có chủ đích của bài học**, không phải quy tắc cứng do Android bắt buộc.

## 4. Vì sao phải cập nhật layout khi cửa sổ đang chạy thay đổi?

Ứng dụng không được giả định kích thước cửa sổ chỉ được xác định một lần lúc `Activity.onCreate()`.

Các sự kiện có thể gây thay đổi:

1. Người dùng **xoay điện thoại**.
2. Người dùng mở **split-screen** rồi kéo ranh giới chia màn hình.
3. Người dùng **thả app vào cửa sổ có thể co giãn** trong desktop windowing.
4. Người dùng **gập/mở foldable** hoặc chuyển sang màn hình khác.
5. Bàn phím, system bars và thanh điều hướng thay đổi vùng còn lại cho thành phần cục bộ.
6. Activity có thể được hệ thống **tạo lại** do thay đổi cấu hình hoặc tiếp tục chạy theo cách Android xử lý cấu hình hiện tại.

Luồng phản ứng mong muốn:

~~~mermaid
flowchart LR
    A["Window resize / rotate / fold"] --> B["Thông tin cửa sổ thay đổi"]
    B --> C["Compose quan sát<br/>WindowAdaptiveInfo"]
    C --> D["Chọn layout mode mới"]
    D --> E["Recomposition đúng phần UI"]
    E --> F["Giữ bài được chọn<br/>và tiến độ học"]
~~~

Điều **không** nên xảy ra: mỗi lần chuyển từ một pane sang hai pane, ViewModel bị tạo mới không cần thiết, một request mạng bị gọi lại vì một `if` layout, hoặc bài đang chọn biến mất.

**Nguyên tắc tách biệt:** môi trường màn hình quyết định **hình thức hiển thị**, còn state nghiệp vụ quyết định **nội dung gì đang được hiển thị**.

## 5. API Compose phù hợp: `currentWindowAdaptiveInfoV2()`

Trong Material 3 Adaptive hiện nay, API được khuyến nghị cho ứng dụng Compose là **`currentWindowAdaptiveInfoV2()`**. Nó cung cấp `WindowAdaptiveInfo`, trong đó có `windowSizeClass` và thông tin tư thế gập (`windowPosture`).

Ví dụ sử dụng ở composable cấp màn hình:

~~~kotlin
import androidx.compose.material3.adaptive.currentWindowAdaptiveInfoV2
import androidx.compose.runtime.Composable
import androidx.window.core.layout.WindowSizeClass

@Composable
fun CurrentLayoutDescription() {
    val info = currentWindowAdaptiveInfoV2()
    val windowSizeClass = info.windowSizeClass

    val widthLabel = when {
        windowSizeClass.isWidthAtLeastBreakpoint(
            WindowSizeClass.WIDTH_DP_EXTRA_LARGE_LOWER_BOUND
        ) -> "Extra-large"
        windowSizeClass.isWidthAtLeastBreakpoint(
            WindowSizeClass.WIDTH_DP_LARGE_LOWER_BOUND
        ) -> "Large"
        windowSizeClass.isWidthAtLeastBreakpoint(
            WindowSizeClass.WIDTH_DP_EXPANDED_LOWER_BOUND
        ) -> "Expanded"
        windowSizeClass.isWidthAtLeastBreakpoint(
            WindowSizeClass.WIDTH_DP_MEDIUM_LOWER_BOUND
        ) -> "Medium"
        else -> "Compact"
    }

    androidx.compose.material3.Text("Width class: " + widthLabel)
}
~~~

**Thứ tự kiểm tra từ lớn xuống nhỏ là quan trọng.** Nếu kiểm tra `width ≥ 600` trước rồi mới kiểm tra `width ≥ 840`, mọi cửa sổ rộng 900 dp đều khớp điều kiện Medium và không bao giờ tới nhánh Expanded.

`currentWindowAdaptiveInfoV2()` là API **Composable**: gọi trong composition để nhận thông tin cập nhật khi môi trường cửa sổ thay đổi. Không nên chỉ tính một giá trị trong lúc khởi tạo Activity rồi lưu như trạng thái thiết bị cố định.

### Phụ thuộc thư viện

Ứng dụng cần các dependency Material 3 Adaptive tương thích với phiên bản Compose và AndroidX Window đang dùng. Ví dụ tọa độ thư viện trong cấu hình Gradle Kotlin DSL:

~~~kotlin
dependencies {
    // Chọn phiên bản phù hợp qua version catalog/BOM hoặc cấu hình dự án.
    implementation("androidx.compose.material3.adaptive:adaptive:<version>")
}
~~~

`<version>` là **placeholder tài liệu**, không phải chuỗi để dán nguyên xi rồi build. `WindowSizeClass` thuộc package **`androidx.window.core.layout`** và có trong tập phụ thuộc AndroidX Window phù hợp.

Một số tài liệu hoặc dự án cũ dùng `currentWindowAdaptiveInfo()` hoặc `calculateWindowSizeClass(activity)`/những lớp size class cũ. Chúng có thể vẫn xuất hiện trong codebase, nhưng các phiên bản AndroidX mới đã **đánh dấu một số API cũ deprecated**. Khi bắt đầu dự án mới, hãy ưu tiên V2 và đối chiếu bản thư viện thực tế thay vì trộn ví dụ từ nhiều thế hệ API.

### Chọn chính sách theo breakpoint thay vì theo tên thiết bị

Ví dụ hàm thuần trả về quyết định hai pane:

~~~kotlin
import androidx.window.core.layout.WindowSizeClass

enum class LearningLayoutMode {
    OnePane,
    TwoPanes
}

fun chooseLearningLayout(
    sizeClass: WindowSizeClass
): LearningLayoutMode {
    val wideEnough = sizeClass.isWidthAtLeastBreakpoint(
        WindowSizeClass.WIDTH_DP_EXPANDED_LOWER_BOUND
    )
    val tallEnough = sizeClass.isHeightAtLeastBreakpoint(
        WindowSizeClass.HEIGHT_DP_MEDIUM_LOWER_BOUND
    )

    return if (wideEnough && tallEnough) {
        LearningLayoutMode.TwoPanes
    } else {
        LearningLayoutMode.OnePane
    }
}
~~~

Ở đây hai pane chỉ xuất hiện khi **width ≥ 840 dp và height ≥ 480 dp**. Lý do: màn hình học cần cả diện tích ngang cho danh sách/chi tiết lẫn chiều cao đủ đọc. Ngưỡng chiều cao có thể điều chỉnh sau kiểm thử UX; không nên xem đây là điều kiện chuẩn cho mọi sản phẩm.

Hàm `chooseLearningLayout` không truy cập model máy, không cần biết điện thoại hay tablet và **rất dễ kiểm thử bằng dữ liệu size class giả lập**.

## 6. Thiết kế list–detail cho ứng dụng học tập

Một bố cục **list–detail** thích hợp với dữ liệu khóa học: bên trái chọn bài, bên phải đọc mô tả/tiến độ.

**Một pane (compact hoặc cửa sổ ngắn):**

~~~text
┌────────────────────────────┐
│ DANH SÁCH BÀI HỌC          │
│                            │
│ Kotlin căn bản             │
│ Coroutines                 │
│ State trong Compose        │
│                            │
└────────────────────────────┘
         nhấn bài
              ↓
┌────────────────────────────┐
│ ←  CHI TIẾT BÀI            │
│                            │
│ State trong Compose        │
│ Nội dung học tập...        │
│                            │
└────────────────────────────┘
~~~

**Hai pane (cửa sổ đủ rộng và đủ cao):**

~~~text
┌──────────────────┬───────────────────────────────────┐
│ DANH SÁCH BÀI    │ CHI TIẾT BÀI                       │
│                  │                                   │
│ Kotlin căn bản   │ State trong Compose               │
│ Coroutines       │ Nội dung học tập...               │
│ ► Compose State  │                                   │
└──────────────────┴───────────────────────────────────┘
~~~

Đây là **hai cách trình bày của cùng dữ liệu**. Nếu người dùng chọn bài số 3 rồi mở rộng cửa sổ, chi tiết bài số 3 vẫn nên được hiển thị; không tự động trở về bài số 1 chỉ vì cửa sổ chuyển sang hai pane.

### Quy tắc UX đề xuất

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Một pane, chưa chọn bài | Hiện danh sách |
| Một pane, đã chọn bài | Hiện chi tiết; Back quay về danh sách |
| Hai pane, chưa chọn bài | Hiện danh sách + vùng hướng dẫn “Chọn một bài” |
| Hai pane, đã chọn bài | Hiện danh sách và chi tiết đồng thời |
| Một pane → hai pane | Giữ bài đang chọn, nếu có |
| Hai pane → một pane khi đã chọn bài | Ưu tiên hiện chi tiết của bài đang chọn; Back để trở về danh sách |
| Dữ liệu từ Room đổi | Pane đang hiện cập nhật theo state, không lệ thuộc việc resize |
| Chuyển nền rồi quay lại | Nội dung/selection cần được phục hồi theo cơ chế state phù hợp |

## 7. Ví dụ Compose: chuyển một pane ↔ hai pane bằng size class

Đoạn mã sau là **ví dụ sư phạm có thể ghép vào một dự án Compose/Material 3** với dependency Material 3 Adaptive tương ứng. Phần chọn bài dùng `rememberSaveable` để tập trung minh họa việc giữ selection qua thay đổi cấu hình có saved state; khi phát triển ứng dụng nhiều màn hình, selection nên được đưa lên state holder hoặc ViewModel theo kiến trúc thực tế.

~~~kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.VerticalDivider
import androidx.compose.material3.adaptive.currentWindowAdaptiveInfoV2
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class Lesson(
    val id: Long,
    val title: String,
    val description: String
)

@Composable
fun AdaptiveLessonsScreen(lessons: List<Lesson>) {
    val sizeClass = currentWindowAdaptiveInfoV2().windowSizeClass
    val layoutMode = chooseLearningLayout(sizeClass)

    // Giữ một nguồn state cho bài đang chọn, không đặt trong từng pane.
    var selectedId by rememberSaveable {
        mutableStateOf<Long?>(null)
    }

    // Tránh dùng đối tượng đã lỗi thời nếu dữ liệu list thay đổi.
    val selected = lessons.firstOrNull { it.id == selectedId }

    if (layoutMode == LearningLayoutMode.TwoPanes) {
        Row(modifier = Modifier.fillMaxSize()) {
            LessonList(
                lessons = lessons,
                selectedId = selectedId,
                onSelect = { selectedId = it },
                modifier = Modifier.weight(2f)
            )

            VerticalDivider(modifier = Modifier.fillMaxHeight())

            LessonDetails(
                lesson = selected,
                modifier = Modifier.weight(3f)
            )
        }
    } else {
        if (selected != null) {
            BackHandler {
                selectedId = null
            }

            LessonDetails(
                lesson = selected,
                modifier = Modifier.fillMaxSize()
            )
        } else {
            LessonList(
                lessons = lessons,
                selectedId = null,
                onSelect = { selectedId = it },
                modifier = Modifier.fillMaxSize()
            )
        }
    }
}

@Composable
private fun LessonList(
    lessons: List<Lesson>,
    selectedId: Long?,
    onSelect: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(
        modifier = modifier,
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        items(
            items = lessons,
            key = { it.id }
        ) { lesson ->
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { onSelect(lesson.id) },
                tonalElevation = if (selectedId == lesson.id) 3.dp else 0.dp
            ) {
                Text(
                    text = lesson.title,
                    modifier = Modifier.padding(16.dp)
                )
            }
        }
    }
}

@Composable
private fun LessonDetails(
    lesson: Lesson?,
    modifier: Modifier = Modifier
) {
    Column(modifier = modifier.padding(20.dp)) {
        if (lesson == null) {
            Text("Hãy chọn một bài trong danh sách.")
        } else {
            Text(
                text = lesson.title,
                style = MaterialTheme.typography.headlineSmall
            )
            Text(
                text = lesson.description,
                modifier = Modifier.padding(top = 12.dp)
            )
        }
    }
}
~~~

Để dùng ví dụ, hãy gọi `AdaptiveLessonsScreen` trong `setContent { ... }` với một danh sách bài học. Hàm `chooseLearningLayout` nằm ở mục 5 và phải cùng package hoặc được import đúng.

### Điểm nào khiến code trở thành adaptive?

- `currentWindowAdaptiveInfoV2()` được đọc **bên trong composition**, không kiểm tra tên thiết bị.
- `chooseLearningLayout` chỉ dựa vào **width/height size class**.
- Hai nhánh `if` mô tả **bố cục**; chúng không thay đổi dữ liệu nghiệp vụ.
- `selectedId` được lưu **bên ngoài hai nhánh**, nên không bị đặt lại khi chuyển layout.
- Trường hợp một pane có `BackHandler` để quay lại danh sách; trường hợp hai pane không cần Back để đổi pane vì danh sách đã hiện.
- `LazyColumn` dùng `key = { it.id }` ổn định cho từng row. Điều này đặc biệt hữu ích khi dữ liệu sắp xếp lại hoặc mỗi row có state UI riêng.

### Vì sao không tự gọi repository mỗi khi layout thay đổi?

Không nên đặt `repository.reload()` bên trong `if (layoutMode == TwoPanes)` hoặc trực tiếp trong thân composable. Recomposition có thể chạy nhiều lần vì resize hoặc thay đổi state khác. Tải dữ liệu nên được ViewModel/repository quản lý, dùng `viewModelScope`, Flow và chính sách refresh rõ ràng.

Trong bản thật, nguồn bài học thường là **`StateFlow` từ ViewModel**, có thể lấy từ Room. `AdaptiveLessonsScreen(lessons)` chỉ nhận model cần hiển thị. Thay layout không đồng nghĩa gọi lại mạng hoặc mất bài đang học.

### Khi ứng dụng có Navigation Compose

Ví dụ một pane ở trên dùng `BackHandler` đơn giản nhằm minh họa list–detail. Nếu ứng dụng thật có graph Navigation Compose, deep link, nested navigation và Predictive Back, bạn cần điều phối Back bằng navigator của ứng dụng, tránh gắn nhiều BackHandler xung đột.

Thư viện Material 3 Adaptive cung cấp **`NavigableListDetailPaneScaffold`**, **`ListDetailPaneScaffold`** và navigator để xử lý những trường hợp một/hai pane phức tạp hơn. Với app lớn, nên xem xét các thành phần chuẩn thay vì tự xây lại mọi logic về pane, folding, state saving và Back.

## 8. Biến quyết định bố cục thành hàm có thể kiểm thử

Một lợi ích của `chooseLearningLayout(sizeClass)` là **tách phép quyết định giao diện khỏi Compose**. Có thể kiểm tra bằng unit test trên JVM mà không cần Android emulator, nếu project đã cấu hình JUnit và phiên bản AndroidX Window tương ứng.

Ví dụ với `WindowSizeClass` của AndroidX Window:

~~~kotlin
import androidx.window.core.layout.WindowSizeClass
import org.junit.Assert.assertEquals
import org.junit.Test

class LearningLayoutTest {

    @Test
    fun narrowWindowUsesOnePane() {
        val size = WindowSizeClass(
            minWidthDp = 599,
            minHeightDp = 800
        )
        assertEquals(
            LearningLayoutMode.OnePane,
            chooseLearningLayout(size)
        )
    }

    @Test
    fun expandedWidthAndEnoughHeightUsesTwoPanes() {
        val size = WindowSizeClass(
            minWidthDp = 840,
            minHeightDp = 480
        )
        assertEquals(
            LearningLayoutMode.TwoPanes,
            chooseLearningLayout(size)
        )
    }

    @Test
    fun wideButShortWindowUsesOnePane() {
        val size = WindowSizeClass(
            minWidthDp = 900,
            minHeightDp = 420
        )
        assertEquals(
            LearningLayoutMode.OnePane,
            chooseLearningLayout(size)
        )
    }

    @Test
    fun mediumWidthUsesOnePaneByChosenPolicy() {
        val size = WindowSizeClass(
            minWidthDp = 700,
            minHeightDp = 900
        )
        assertEquals(
            LearningLayoutMode.OnePane,
            chooseLearningLayout(size)
        )
    }
}
~~~

Những giá trị này mô phỏng **kích thước cửa sổ trong dp**, không mô phỏng tên của một thiết bị cụ thể. API constructor được hỗ trợ ở thế hệ AndroidX Window mới; nếu dự án dùng thư viện cũ, hãy nâng/căn chỉnh dependency theo tài liệu phiên bản đang sử dụng hoặc test một hàm nhận boolean/breakpoint thuần Kotlin.

### Bảng biên nên tự kiểm tra

| Width × Height (dp) | Nhóm width | Nhóm height | Kết quả theo ví dụ |
| --- | --- | --- | --- |
| 599 × 800 | Compact | Medium | Một pane |
| 600 × 800 | Medium | Medium | Một pane |
| 839 × 800 | Medium | Medium | Một pane |
| 840 × 800 | Expanded | Medium | Hai pane |
| 900 × 420 | Expanded | Compact | Một pane |
| 1200 × 800 | Large | Medium | Hai pane |
| 1600 × 1000 | Extra-large | Expanded | Hai pane |

Cần kiểm tra **ngay trước, tại và ngay sau breakpoint**, ví dụ 839/840 dp, vì lỗi `>` và `>=` dễ khiến một kích thước cụ thể rơi sai nhánh.

## 9. Kích thước composable cục bộ: dùng `BoxWithConstraints`

Window size class phù hợp để chọn **bố cục cấp màn hình**, nhưng một card đang nằm trong pane bên trái chỉ được cấp một phần nhỏ của cửa sổ. Nếu card nhìn vào tổng chiều rộng window và tự cho rằng nó luôn rộng, nó có thể đặt nội dung quá chật.

Ví dụ một card học tập đổi giữa hai dạng hiển thị **dựa vào maxWidth của chính card**:

~~~kotlin
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun ProgressSummaryCard(
    completed: Int,
    total: Int,
    modifier: Modifier = Modifier
) {
    BoxWithConstraints(modifier = modifier.fillMaxWidth()) {
        val enoughLocalWidth = maxWidth >= 320.dp

        if (enoughLocalWidth) {
            Row(modifier = Modifier.padding(12.dp)) {
                Text("Tiến độ: ")
                Text(completed.toString() + "/" + total.toString())
            }
        } else {
            Column(modifier = Modifier.padding(12.dp)) {
                Text("Tiến độ")
                Text(completed.toString() + "/" + total.toString())
            }
        }
    }
}
~~~

**320 dp chỉ là ngưỡng minh họa dành cho thành phần này**, không phải breakpoint window size class chuẩn. Hãy điều chỉnh bằng kết quả thử nghiệm text, font scaling và không gian thật.

Tránh dùng `BoxWithConstraints` bừa bãi cho mọi composable nhỏ nếu không cần đo constraints: nó có chi phí bố cục. Với nhiều trường hợp, `Modifier.weight`, `fillMaxWidth`, `widthIn`, `FlowRow` hoặc text wrapping đã đủ.

### Quan tâm đến insets, bàn phím và phóng to chữ

Ngay cả cửa sổ Expanded, vùng nội dung thật có thể bị ảnh hưởng bởi:

- System bars, display cutouts, navigation bars.
- Navigation rail hoặc navigation drawer của ứng dụng.
- Thanh công cụ, panel phụ và padding.
- Bàn phím ảo (IME) và kích thước font/accessibility.

Vì vậy, đừng chỉ dùng window width để suy ra card có thể chứa ba cột. Hãy để hệ thống constraints của Compose quyết định bố cục cục bộ và kiểm thử với cỡ chữ lớn, bàn phím đang mở.

## 10. Foldable: kích thước cửa sổ không nói hết về bản lề

Một thiết bị gập có thể mở thành cửa sổ rất rộng, nhưng không phải mọi vùng nằm trong cửa sổ đều thích hợp để đặt nội dung liên tục.

**Bản lề hoặc nếp gập** có thể:

- Chia cửa sổ thành hai vùng logic.
- Che khuất một dải pixel.
- Tạo tư thế **tabletop** (gập một nửa theo trục ngang).
- Ảnh hưởng tới việc đặt nút điều khiển, video, nội dung đọc và vị trí pane.

Material 3 Adaptive có thể cung cấp `windowPosture`; AndroidX WindowManager cung cấp `FoldingFeature` để biết các đặc tính như `isSeparating`, `orientation` và `occlusionType`.

Ví dụ đọc tư thế:

~~~kotlin
import androidx.compose.material3.adaptive.currentWindowAdaptiveInfoV2
import androidx.compose.runtime.Composable

@Composable
fun TabletopHint() {
    val adaptiveInfo = currentWindowAdaptiveInfoV2()
    val isTabletop = adaptiveInfo.windowPosture.isTabletop

    if (isTabletop) {
        androidx.compose.material3.Text(
            "Gợi ý: bố trí nội dung và điều khiển theo hai vùng gập."
        )
    }
}
~~~

Ví dụ trên chỉ phát hiện tư thế, **chưa tự xây bố cục tránh bản lề**. Với ứng dụng cần chính xác vị trí hai pane và tránh các vùng bị che, dùng các scaffold adaptive hoặc WindowManager folding features thích hợp.

**Điểm rút ra:** tên “foldable” cũng không đủ để quyết định một hay hai pane; kích thước cửa sổ là nền tảng, còn **posture/hinge** là thông tin bổ sung khi bố cục bị ảnh hưởng về mặt vật lý.

## 11. Giữ state và luồng dữ liệu khi thay đổi layout

Hãy xem ứng dụng có danh sách bài lấy từ Room và chi tiết bài đang chọn. Khi người dùng thu nhỏ cửa sổ:

- **Room** vẫn là nguồn dữ liệu bền vững của danh sách và tiến độ.
- **ViewModel** vẫn giữ state màn hình khi vòng đời cho phép, và được giữ qua các thay đổi cấu hình thông thường.
- **StateFlow** tiếp tục cung cấp dữ liệu cho Compose khi được thu thập theo lifecycle.
- **Selection** (ID bài đang chọn) nên là state tách khỏi nhánh layout.
- **WorkManager** tiếp tục điều phối công việc đồng bộ đã được enqueue theo ràng buộc, không phụ thuộc việc hiện một hay hai pane.

Sơ đồ:

~~~mermaid
flowchart LR
    A["Room DAO Flow"] --> B["Repository"]
    B --> C["ViewModel StateFlow"]
    C --> D["Compose UI state"]
    E["WindowAdaptiveInfoV2"] --> F["Chọn OnePane / TwoPanes"]
    F --> G["Render layout"]
    D --> G
    H["Selected lesson ID"] --> G
    I["WorkManager đồng bộ"] --> A
~~~

**Phân biệt state nào cần lưu lâu:**

| State | Ví dụ | Nơi lưu gợi ý |
| --- | --- | --- |
| Bố cục hiện tại | OnePane/TwoPanes | **Tính lại từ kích thước cửa sổ**, không lưu như cài đặt cố định của máy |
| Bài đang chọn | `selectedLessonId = 12` | `rememberSaveable` hoặc ViewModel + `SavedStateHandle` |
| Danh sách bài học | Kết quả DAO | Room/repository → Flow → StateFlow |
| Tiến độ hoàn thành | Bài số 12 đã học | Room; không chỉ giữ trong `remember` |
| Trạng thái yêu cầu mạng | Loading/Success/Error | ViewModel/StateFlow theo yêu cầu UI |
| Công việc đồng bộ offline | Hàng đợi gửi tiến độ | WorkManager cùng dữ liệu bền vững phù hợp |

**Không lưu tên size class vào Room để quyết định bố cục lần sau.** Lần khởi động sau, app có thể mở trong một cửa sổ khác. Bố cục là kết quả của môi trường **hiện tại**, cần tính lại từ window metrics.

### Nếu Activity bị tạo lại vì thay đổi cấu hình?

Với cấu hình Android thông thường, rotate hoặc resize có thể làm Activity được tạo lại. `rememberSaveable` có thể phục hồi một số state UI nhỏ khi hệ thống cung cấp saved state; ViewModel thường sống qua configuration change nhưng **không sống qua process death**. Với dữ liệu nghiệp vụ, Room mới là nơi lưu bền vững.

Khi sử dụng Navigation Compose với nhiều destination, lưu ID bài đang đọc trong **SavedStateHandle** hoặc state của back stack/navigator phù hợp để tránh mất vị trí khi cửa sổ chuyển từ hai pane về một pane. Không giữ hai biến `selectedId` độc lập ở list pane và detail pane.

### Khi resize, có cần chạy lại API mạng?

Không mặc nhiên. Thay đổi không gian cửa sổ không có nghĩa dữ liệu bài học đã cũ. Nếu một composable gọi tải mạng trong thân hàm hoặc effect có key là width class mà không có lý do nghiệp vụ, resize có thể gây request lặp.

Nếu cần điều chỉnh ảnh độ phân giải lớn theo viewport, hãy định nghĩa chính sách tải tài nguyên có chủ đích; còn dữ liệu khóa học và tiến độ thường nên giữ nguồn dữ liệu chung, độc lập với layout.

## 12. Điều hướng thích ứng: không chỉ là số cột

Khi cửa sổ rộng hơn, cấu trúc điều hướng có thể thay đổi:

| Không gian cửa sổ | Điều hướng gợi ý | Nội dung chính |
| --- | --- | --- |
| Compact | Navigation bar dưới hoặc một luồng trang | Một pane |
| Medium | Có thể cân nhắc navigation rail tùy UI | Một pane hoặc thiết kế trung gian |
| Expanded/Large | Navigation rail/drawer hoặc nhiều pane | List–detail hoặc supporting pane |
| Extra-large | Có thể thêm vùng phụ trợ nếu hữu ích | Nhiều pane theo nhu cầu nội dung |

Đừng xem đây là bảng bắt buộc. **NavigationSuiteScaffold** trong Material 3 Adaptive giúp thay đổi dạng điều hướng theo size class và posture. **ListDetailPaneScaffold** và **SupportingPaneScaffold** là các mẫu canonical layout giúp quản lý pane. Khi có Back, deep link và khôi phục navigation phức tạp, ưu tiên API navigator sẵn có như **`NavigableListDetailPaneScaffold`**.

Các nguyên tắc UX vẫn cần giữ:

1. Một thao tác chọn bài có ý nghĩa giống nhau ở mọi bố cục.
2. Back đưa người dùng tới nơi hợp lý, không vô tình thoát ứng dụng khi mới chuyển một pane.
3. Focus, TalkBack, touch targets và thứ tự điều hướng bàn phím phù hợp khi pane thay đổi.
4. Nội dung quan trọng không nằm dưới bản lề, hệ thống thanh điều hướng hoặc bàn phím.
5. Phần chi tiết không bị reset mỗi khi chiều rộng vượt qua breakpoint.

## 13. Kiểm thử adaptive layout trên thiết bị và emulator

Kiểm thử đúng phải thay đổi **không gian cửa sổ**, không chỉ chạy một lần trên một điện thoại và một tablet rồi kết luận.

### Ma trận kiểm thử gợi ý

| Tình huống | Hành động | Điều mong đợi |
| --- | --- | --- |
| Compact | Mở app trong cửa sổ hẹp dưới 600 dp | Danh sách/chi tiết hiện lần lượt |
| Medium | Resize tới khoảng 600–839 dp | Không ép hai pane nếu thiếu chỗ theo policy |
| Expanded | Resize tới 840 dp trở lên, height đủ | Danh sách và chi tiết cùng hiện |
| Height compact | Width 900 dp nhưng height dưới 480 dp | Quay về một pane theo policy ví dụ |
| Tablet split-screen | Chia cửa sổ tablet thành hai phần | Bố cục theo **chiều rộng app thực nhận**, không theo nhãn tablet |
| Foldable gập/mở | Thay đổi trạng thái gập | Layout cập nhật, giữ bài đang chọn |
| Desktop windowing | Kéo cạnh cửa sổ liên tục | Không crash, không mất state, không tràn nội dung |
| Xoay thiết bị | Đổi portrait ↔ landscape | Không mất selection và tiến độ hợp lệ |
| Font scale lớn | Tăng cỡ chữ qua Accessibility | Text không bị cắt và nút vẫn dùng được |
| Bật bàn phím | Mở nhập tìm kiếm trong cửa sổ thấp | Vùng nhập và nút chính vẫn truy cập được |

### Quy trình kiểm thử thủ công

1. Chạy ứng dụng ở kích thước Compact, chọn bài **Compose State** và xác nhận chi tiết xuất hiện.
2. Giữ bài đang chọn rồi thay đổi cửa sổ tới Expanded: kiểm tra danh sách và chi tiết cùng hiện.
3. Thu nhỏ cửa sổ trở lại Compact: kiểm tra chi tiết bài đang chọn vẫn hiện, Back trở về danh sách.
4. Xoay thiết bị hoặc dùng resizable emulator; lặp lại để tìm lỗi mất state.
5. Chạy app ở chế độ split-screen trên tablet: kiểm tra điều kiện **cửa sổ** thay vì đoán loại thiết bị.
6. Quan sát Logcat để phát hiện crash và log tải dữ liệu; xác nhận resize **không gây gọi API trùng** ngoài chính sách mong muốn.
7. Đọc tiến độ từ Room trước/sau resize, xác nhận dữ liệu nghiệp vụ không bị ảnh hưởng.

### Kiểm thử UI bằng Compose

Ngoài unit test của `chooseLearningLayout`, có thể thêm UI test kiểm tra sự hiện diện của danh sách/chi tiết. Một cách thiết kế dễ kiểm thử là:

- Gắn `Modifier.testTag("lesson-list")` cho danh sách.
- Gắn `Modifier.testTag("lesson-detail")` cho chi tiết.
- Cho root composable nhận **`LearningLayoutMode` như tham số** từ một wrapper đọc `currentWindowAdaptiveInfoV2()`.
- Trong test, inject `OnePane` hoặc `TwoPanes` thay vì phụ thuộc kích thước emulator không ổn định.
- Kiểm tra trường hợp click bài, đổi mode, selection vẫn đúng và Back hoạt động khi một pane.

Ví dụ chữ ký tách policy khỏi hiển thị:

~~~kotlin
@Composable
fun LearningRoute(lessons: List<Lesson>) {
    val sizeClass = currentWindowAdaptiveInfoV2().windowSizeClass
    val mode = chooseLearningLayout(sizeClass)

    // Truyền mode vào composable hiển thị; trong test có thể inject mode.
    LearningContent(
        lessons = lessons,
        layoutMode = mode
    )
}

// LearningContent(lessons, layoutMode) là phần bạn tách từ
// AdaptiveLessonsScreen ở mục 7 để phục vụ kiểm thử.
~~~

Đoạn trên là **phác thảo refactor**, không phải mẫu standalone hoàn chỉnh vì `LearningContent` cần được định nghĩa theo cùng logic ở mục 7. Mục tiêu là chỉ ra điểm đưa **layout mode** vào để test có thể điều khiển mà không phải giả lập cả Activity window.

### Đo hiệu năng khi thay đổi kích thước

Việc tăng số pane có thể làm nhiều thành phần cùng được composition và draw hơn. Với màn hình lớn, cần:

- Dùng `LazyColumn` thay vì render tất cả item trong `Column` cho danh sách dài.
- Duy trì khóa item ổn định để tránh tráo state giữa các row.
- Không tạo object lớn hoặc truy vấn DB trực tiếp trong thân composable mỗi lần recomposition.
- Dùng Android Studio Profiler/trace khi đo jank trong lúc resize; so sánh build variant và thiết bị tương ứng.
- Kiểm tra nhiều lần với dữ liệu thực tế, không kết luận từ một lần chạy giả lập.

## 14. Sai lầm phổ biến và cách sửa

| Sai lầm | Vấn đề | Cách xử lý |
| --- | --- | --- |
| `if (isTablet) TwoPanes else OnePane` | Cửa sổ tablet có thể rất hẹp ở split-screen | Dựa vào **window size class hiện tại** |
| Chỉ kiểm tra model hoặc tên thiết bị | Không phản ánh resize, foldable và desktop windowing | Dùng `currentWindowAdaptiveInfoV2()` |
| Chỉ tính width một lần trong Activity `onCreate` | Cửa sổ có thể thay đổi khi app đang chạy | Quan sát thông tin cửa sổ trong Compose |
| Kiểm tra Medium trước Expanded | Điều kiện Medium bắt cả những width lớn hơn | Đặt kiểm tra breakpoint **từ lớn xuống nhỏ** |
| Dùng pixel làm dp | Mốc 600/840 không đúng trên màn hình density khác | Dùng API size class/dp đúng chuẩn |
| Width Expanded ⇒ bắt buộc hai pane | Có thể không đủ chiều cao hoặc nội dung không phù hợp | Xét height, posture và UX thực tế |
| Cả list và detail giữ một selected ID riêng | Resize có thể làm lệch bài đang chọn | Hoist **một nguồn selection** ở root/ViewModel |
| Resize khiến API mạng chạy lại | Layout bị trộn với việc fetch dữ liệu | Tách ViewModel/repository khỏi quyết định layout |
| Dựa vào window class cho mọi card nhỏ | Card có thể chỉ nhận một phần rất hẹp của cửa sổ | Dùng constraints cục bộ, ví dụ `BoxWithConstraints` |
| Bỏ qua bản lề foldable | Nội dung có thể nằm dưới vùng gập/hinge | Xét `windowPosture` hoặc WindowManager feature |
| Bỏ qua cỡ chữ và accessibility | Text tràn, nút quá nhỏ, focus sai | Test font scale, TalkBack, keyboard và insets |
| Chỉ kiểm thử một phone và một tablet | Không bao phủ split-screen, resize, tư thế gập | Test **ma trận window sizes và chuyển đổi khi đang chạy** |

## 15. Bài thực hành tự giải

### Đề bài A — Quyết định layout từ cửa sổ

Ứng dụng có policy:

- **TwoPanes** khi width ≥ 840 dp **và** height ≥ 480 dp.
- Các trường hợp còn lại dùng **OnePane**.

Xét các kích thước cửa sổ độc lập:

| Ca | Width (dp) | Height (dp) | Bạn tự điền |
| --- | ---: | ---: | --- |
| A1 | 430 | 850 | ? |
| A2 | 700 | 900 | ? |
| A3 | 839 | 600 | ? |
| A4 | 840 | 600 | ? |
| A5 | 900 | 420 | ? |
| A6 | 1280 | 720 | ? |

Hãy giải thích vì sao **A5 có width Expanded nhưng không chọn TwoPanes theo policy này**.

### Đề bài B — Tablet chạy split-screen

Một thiết bị tablet có màn hình lớn. Khi app chạy toàn màn hình, không gian cửa sổ đo được là 1.200 × 800 dp. Người dùng chuyển split-screen khiến cửa sổ app còn 540 × 800 dp.

1. Cách làm `if (isTablet) TwoPanes` sẽ có nguy cơ gì?
2. Layout mode nào hợp lý theo policy bài học trước và sau khi chia cửa sổ?
3. Khi thu nhỏ, người dùng đang đọc bài ID 42. Làm sao giữ đúng bài đó?
4. Có cần gọi lại API danh sách bài chỉ vì chuyển sang OnePane không?

### Đề bài C — Dữ liệu, posture và Back

Khi app đang mở ở TwoPanes, người dùng chọn bài ID 12. Sau đó người dùng gập thiết bị, làm cửa sổ hẹp lại và còn OnePane.

1. UI nên hiển thị list hay detail?
2. Khi nhấn Back trong OnePane, nên đưa người dùng tới đâu?
3. Nếu tiến độ đã học được lưu trong Room, thao tác gập có được phép xóa tiến độ không?
4. Khi bản lề che một phần màn hình, chỉ xét `width ≥ 840` có đủ để đặt hai pane chính xác không?
5. Nêu một phép kiểm thử cho trường hợp height Compact.

### Tự đối chiếu

**A.** A1 = OnePane, A2 = OnePane, A3 = OnePane, A4 = TwoPanes, A5 = OnePane, A6 = TwoPanes. **A5** có height 420 dp, thấp hơn ngưỡng 480 dp, nên quy tắc thiết kế của bài chọn một pane dù width vượt 840 dp.

**B.** Kiểm tra `isTablet` có thể tiếp tục ép hai pane trong cửa sổ chỉ rộng 540 dp, làm nội dung chật hoặc tràn. Toàn màn hình 1.200 × 800 dp là **TwoPanes**; sau split-screen 540 × 800 dp là **OnePane**. Lưu `selectedLessonId = 42` ở state chung (ví dụ `rememberSaveable`/ViewModel + SavedStateHandle) và dùng cùng ID ở cả hai nhánh UI. Không cần fetch lại danh sách chỉ vì layout đổi.

**C.** Khi còn OnePane và có bài được chọn, tiếp tục hiển thị **detail bài ID 12**; Back chuyển về danh sách. Dữ liệu Room đã ghi thành công không bị xóa chỉ vì thay đổi layout. Nếu bản lề che nội dung, cần thêm posture/hinge hoặc dùng adaptive scaffold phù hợp. Một phép thử height Compact là cấp cửa sổ **900 × 420 dp** và kiểm tra policy trả OnePane.

## 16. Tổng kết và nguồn tham khảo chính thức

**Công thức ghi nhớ:**

~~~text
Không chọn bố cục theo:
    "Đây là tablet" / "Đây là phone" / tên model thiết bị.

Chọn theo:
    cửa sổ app thực nhận
    -> WindowSizeClass (width và height)
    -> xét thêm posture/hinge nếu cần
    -> layout mode cấp màn hình (OnePane / TwoPanes)
    -> constraints cục bộ của từng composable
    -> giữ state và dữ liệu độc lập với thay đổi layout.
~~~

Đối với ứng dụng học tập Kotlin/Jetpack Compose:

- **Material 3 Adaptive** cung cấp thông tin kích thước cửa sổ cập nhật và các scaffold để thích ứng với nhiều form factor.
- **ViewModel/StateFlow** giữ dữ liệu và sự kiện ở tầng UI; không để resize làm thay đổi nguồn sự thật về tiến độ.
- **Room** lưu dữ liệu nghiệp vụ bền vững; **WorkManager** xử lý đồng bộ chờ mạng, không phụ thuộc số pane đang hiển thị.
- **Kiểm thử** tập trung vào kích thước cửa sổ, breakpoint và quá trình chuyển đổi khi app đang chạy, chứ không chỉ tên thiết bị.

Tài liệu Android Developers:

1. [Use window size classes](https://developer.android.com/develop/adaptive-apps/guides/use-window-size-classes) — các breakpoint width/height và nguyên tắc không phân loại layout theo thiết bị.
2. [Adaptive do's and don'ts](https://developer.android.com/develop/adaptive-apps/guides/adaptive-dos-and-donts) — ưu tiên API cửa sổ hiện đại, `currentWindowAdaptiveInfoV2` và adaptive components.
3. [Support different display sizes](https://developer.android.com/develop/adaptive-apps/guides/support-different-display-sizes) — khác biệt giữa window cấp màn hình và constraints của composable con.
4. [Get started with adaptive apps](https://developer.android.com/develop/adaptive-apps/guides/get-started-with-adaptive-apps) — bố cục thích ứng và thư viện Material 3 Adaptive.
5. [Build a list-detail layout](https://developer.android.com/develop/adaptive-apps/guides/list-detail) — `ListDetailPaneScaffold`, `NavigableListDetailPaneScaffold` và điều hướng.
6. [Make your app fold aware](https://developer.android.com/develop/adaptive-apps/guides/foldables/make-your-app-fold-aware) — folding features, tư thế và bản lề.
7. [WindowSizeClass API reference](https://developer.android.com/reference/kotlin/androidx/window/core/layout/WindowSizeClass) — các breakpoint và `isWidthAtLeastBreakpoint`/`isHeightAtLeastBreakpoint`.
8. [State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — giữ state đúng cách khi bố cục thay đổi.
9. [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states) — `rememberSaveable`, ViewModel và `SavedStateHandle`.

*Ghi chú tích hợp:* Ví dụ dùng API Compose Material 3 Adaptive V2 và AndroidX Window thế hệ mới; cần đồng bộ phiên bản dependency theo dự án. Các code block minh họa nguyên tắc và có thể cần theme, import hoặc cấu hình build/test bổ sung khi ghép vào ứng dụng hoàn chỉnh. Việc chọn hai pane từ 840 × 480 dp là chính sách sư phạm của bài, cần thử nghiệm theo nội dung và đặc điểm sản phẩm thực tế.
