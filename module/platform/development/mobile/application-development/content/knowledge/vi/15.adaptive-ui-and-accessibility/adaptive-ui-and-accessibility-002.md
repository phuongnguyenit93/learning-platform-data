# Hỗ trợ xoay màn hình, split screen và thay đổi kích thước

## Mục tiêu và phạm vi

Một màn hình kiểm kê trông tốt trên điện thoại cầm dọc có thể trở nên khó dùng khi xoay ngang: nhãn bị cắt, nút **Lưu** nằm ngoài vùng hiển thị, bàn phím che ô nhập hoặc danh sách quá rộng. Trên máy tính bảng, người dùng còn có thể đặt ứng dụng cạnh một ứng dụng khác, kéo thay đổi chiều rộng cửa sổ hoặc mở nhiều cửa sổ. Một thiết bị gập có thể cung cấp vùng hiển thị thay đổi liên tục. Vì vậy, **thiết kế thích ứng không đồng nghĩa với việc kiểm tra máy đang portrait hay landscape**.

Bài thuộc chương **Thích ứng và tiếp cận** của module **MOBILE_APPLICATION_DEVELOPMENT**, tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS sử dụng SDK gốc, xử lý vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền; những nguyên tắc cũng hữu ích khi đánh giá giải pháp đa nền tảng. Chủ đề trực tiếp là **hỗ trợ xoay, chia đôi màn hình, đa cửa sổ và thay đổi kích thước thực tế** trong khi giữ giao diện dễ sử dụng, có khả năng tiếp cận và không làm mất dữ liệu.

Sau bài, người học có thể:

- Phân biệt **hướng thiết bị**, **kích thước cửa sổ**, **vùng nội dung khả dụng**, **size class**, **insets** và **cấu hình giao diện**.
- Thiết kế một layout chuyển từ danh sách một cột sang bố cục danh sách–chi tiết hai vùng khi đủ chỗ, không suy luận máy tính bảng luôn rộng.
- Xây UI thích ứng bằng Jetpack Compose và Android Views, hiểu cách `Activity` có thể bị tạo lại khi cấu hình đổi.
- Thiết kế bằng SwiftUI và UIKit, hiểu `NavigationSplitView`, size class, Auto Layout và scene trên iPadOS.
- Giữ chọn lựa, dữ liệu nhập, back stack và dữ liệu đã lưu khi cửa sổ co giãn hoặc tiến trình được tạo lại.
- Xử lý bàn phím, safe area, system bars, font lớn, ngôn ngữ dài, VoiceOver/TalkBack và phương thức nhập khác nhau.
- Lập ma trận kiểm thử trên điện thoại, máy tính bảng, split-screen, cửa sổ nổi, thiết bị gập và một số giới hạn của simulator.

## 1. Năm khái niệm cần phân biệt trước khi viết layout

| Khái niệm | Câu hỏi | Ví dụ thực tế |
|---|---|---|
| **Device orientation** | Thiết bị đang được cầm/đặt theo hướng nào? | Điện thoại được xoay ngang |
| **Window size** | Ứng dụng đang có cửa sổ rộng và cao bao nhiêu? | App nằm một nửa màn hình tablet |
| **Available content size** | Sau khi tính vùng hệ thống, lề và pane cha, phần UI này còn bao nhiêu chỗ? | Form chỉ còn 320dp sau khi mở sidebar |
| **Window size class / trait** | Nền tảng phân loại không gian giao diện ra sao? | Compact/medium/expanded hoặc compact/regular |
| **Posture / display feature** | Có bản lề, vùng bị che hoặc cách mở/gập đặc biệt không? | Thiết bị gập có hinge chia vùng hiển thị |

Một thiết bị **đang xoay ngang** không bảo đảm app có không gian rộng: nếu người dùng đặt ứng dụng trong cửa sổ hẹp hoặc chia màn hình, vùng dành cho app có thể vẫn rất nhỏ. Ngược lại, một tablet đặt dọc vẫn có thể đủ chỗ cho hai cột. Vì vậy:

> **Quyết định bố cục dựa trên vùng thực sự dành cho nội dung và khả năng truy cập, không dựa vào tên thiết bị hoặc orientation đơn lẻ.**

### 1.1. Screen, window, safe area và pane không cùng kích thước

Giả sử màn hình vật lý rộng 1.200 đơn vị logic. Người dùng mở hai ứng dụng cạnh nhau; app kiểm kê nhận một cửa sổ rộng khoảng 550. Bên trong app còn có thanh điều hướng, lề, panel và bàn phím. Nếu code lấy kích thước **màn hình vật lý** để quyết định hiển thị hai cột, một bảng sẽ tràn ra ngoài cửa sổ.

```mermaid
flowchart TD
    DISP["Thiết bị / display"] --> WINDOW["Cửa sổ của ứng dụng"]
    WINDOW --> INSETS["System bars, safe area, keyboard, cutout"]
    INSETS --> CONTENT["Vùng nội dung có thể bố trí"]
    CONTENT --> PANE["Không gian của từng pane/composable/view"]
    PANE --> RULE["Chọn cấu trúc: 1 cột, 2 cột, reflow, scroll"]
    RULE --> UI["Render UI từ state hiện tại"]
```

Sơ đồ thể hiện cách **suy luận kích thước**, không phải công thức trừ số học cố định. Android có các loại WindowInsets khác nhau; iOS có safe area và layout guides. Việc tính kích thước hiệu dụng phải dùng API layout thực tế để tránh cộng/trừ inset hai lần.

### 1.2. Responsive, adaptive và resizable

- **Responsive:** kích thước, khoảng cách, số dòng, tỷ lệ và vị trí các phần tử điều chỉnh trong cùng cấu trúc. Ví dụ ô nhập tự giãn theo chiều rộng của form.
- **Adaptive:** cấu trúc hoặc cách điều hướng đổi theo điều kiện không gian. Ví dụ ở cửa sổ hẹp chỉ thấy danh sách hoặc chi tiết, còn cửa sổ rộng thấy đồng thời cả hai.
- **Resizable:** app vẫn hoạt động khi hệ thống hoặc người dùng thay đổi kích thước cửa sổ, kể cả **nhiều lần liên tục** khi đang tương tác.

Một giao diện tốt thường dùng **cả ba**: các control co giãn, cấu trúc có thể chuyển một–hai pane, và state của người dùng không mất khi thay đổi cửa sổ.

## 2. Bắt đầu từ bất biến nghiệp vụ, không bắt đầu từ breakpoint

Ứng dụng **Kiểm Kê Nhanh** sẽ dùng xuyên suốt bài:

- Mở danh sách phiếu, chọn một phiếu để xem chi tiết.
- Tạo phiếu gồm mã hàng, số lượng, ghi chú; có nút **Lưu**.
- Hỗ trợ quét mã bằng camera hoặc nhập thủ công nếu thiếu quyền/phần cứng.
- Lưu phiếu trên thiết bị khi offline, hiển thị **Chờ đồng bộ** trước khi có xác nhận server.
- Có màn hình trạng thái đồng bộ và khả năng xử lý xung đột.
- Chạy trên điện thoại, tablet Android, iPhone, iPad; cửa sổ có thể thay đổi kích thước.

### 2.1. Các yêu cầu không được mất khi giao diện đổi

| Bất biến | Cách kiểm tra |
|---|---|
| Nội dung nhập chưa được xác nhận **không bị xóa chỉ vì xoay** | Nhập mã, số lượng, ghi chú rồi xoay hoặc co giãn cửa sổ |
| Phiếu đã lưu tồn tại độc lập với UI | Lưu offline, đóng màn, hệ thống tạo lại Activity/scene, mở lại |
| Một phiếu có **ID ổn định** | Chuyển một–hai pane không chọn nhầm phiếu |
| Nút Lưu và lỗi validation còn tiếp cận được | Bật chữ lớn, mở bàn phím, thu hẹp cửa sổ |
| Chuyển layout không tự lưu/gửi lại phiếu | Theo dõi số transaction và operation ID |
| Không dùng quyền camera đã cache làm sự thật | Thu hồi quyền trong Settings rồi quay về màn quét |
| Đa cửa sổ không làm hỏng state của nhau | Mỗi cửa sổ điều hướng độc lập, dữ liệu dùng chung qua repository |
| Người dùng hiểu trạng thái mạng | Offline → Pending; server ACK → Synced; conflict → Needs attention |

**Breakpoint chỉ là công cụ bố trí.** Nếu đổi breakpoint làm mất draft hoặc gửi dữ liệu hai lần, lỗi nằm ở **ownership/state**, không phải ở lựa chọn 600 hay 720 đơn vị chiều rộng.

## 3. Chọn cấu trúc giao diện theo không gian khả dụng

### 3.1. Ba phương án từ một màn hình

| Không gian thực của app | Cấu trúc phù hợp thường gặp | Ví dụ |
|---|---|---|
| Hẹp | Một cột, điều hướng danh sách → chi tiết, form cuộn | iPhone; một cửa sổ nhỏ trên tablet |
| Trung bình | Một cột rộng có lề, grid hai item nếu đủ; giữ điều hướng rõ | Tablet chia đôi, điện thoại ngang tùy kích thước |
| Rộng | Hai pane danh sách–chi tiết, sidebar + nội dung, grid nhiều cột | Tablet toàn màn hoặc cửa sổ đủ lớn |

Đây là **mô tả thiết kế**, không phải quy định bắt buộc mọi ứng dụng có ba breakpoint. Một form có nhiều nhãn dài có thể cần duy trì một cột ngay cả ở cửa sổ tương đối rộng; một gallery có thể chia nhiều cột sớm hơn. Phải dựa trên **chiều rộng tối thiểu mà từng pane cần**.

### 3.2. Ví dụ tính điều kiện hai pane

Giả sử thiết kế yêu cầu:

- Pane danh sách phải còn tối thiểu **280dp**.
- Pane chi tiết cần tối thiểu **360dp**.
- Khoảng phân chia và lề chung cần thêm khoảng **32dp**.

Khi đó điều kiện khả dụng sơ bộ là **280 + 360 + 32 = 672dp**. Nhóm có thể chọn breakpoint thử nghiệm **720dp** để thêm độ dự phòng cho nội dung dài, nhưng cần kiểm thử với font lớn và ngôn ngữ thật. Con số này là **giả định của ví dụ**, không phải quy chuẩn Android hay iOS.

Trên iOS cùng phép suy luận có thể dùng **point (pt)**, không coi dp và pt là một đơn vị vật lý giống hệt nhau. Khi chuyển thiết kế giữa hai nền tảng, xác định hệ layout/typography và thử trên kích thước thực của từng platform.

### 3.3. Cách chuyển cấu trúc không làm mất selection

```mermaid
flowchart TD
    DATA["Repository: danh sách phiếu"] --> OWNER["Screen/Navigation owner: selectedFormID"]
    OWNER --> SIZE{"Vùng nội dung đủ cho 2 pane?"}
    SIZE -->|"Có"| TWO["Danh sách bên trái + Chi tiết bên phải"]
    SIZE -->|"Không"| ONE{"Đang chọn phiếu?"}
    ONE -->|"Chưa"| LIST["Danh sách toàn vùng"]
    ONE -->|"Có"| DETAIL["Chi tiết toàn vùng và Back"]
    TWO --> OWNER
    LIST --> OWNER
    DETAIL --> OWNER
```

`selectedFormID` không nên được tạo mới trong từng nhánh `if (wide)`/ `if (compact)`; chủ sở hữu nằm **ngoài phần UI thay cấu trúc**. Khi chuyển từ hai pane về một pane, ứng dụng có thể giữ phiếu đang chọn làm màn chi tiết, hoặc trở về danh sách theo quyết định sản phẩm. Hãy viết và kiểm thử quy tắc đó thay vì để identity của view tự quyết định ngẫu nhiên.

### 3.4. Reflow thay vì thu nhỏ mọi thứ

Một lỗi thường thấy là giữ hai cột ở mọi độ rộng rồi giảm font, thu nút và cắt nhãn để cố làm vừa. Hướng tốt hơn:

1. Cho text xuống dòng hợp lý.
2. Chuyển hàng ngang thành cột dọc khi cần.
3. Cho nội dung dài cuộn.
4. Giữ vùng thao tác đủ lớn.
5. Ưu tiên nội dung và hành động quan trọng, đưa phần phụ vào menu/section nếu hợp lý.
6. Không dùng thu nhỏ chữ như phương án thay thế cho layout có khả năng tiếp cận.

## 4. Android: orientation change và multi-window khác nhau thế nào?

Android có thể thay đổi cấu hình Activity do xoay, đổi chế độ hiển thị, cỡ chữ, ngôn ngữ, kích thước cửa sổ hoặc các thay đổi khác. **Một số thay đổi có thể khiến Activity bị hủy rồi tạo lại** theo cơ chế mặc định. Điều này khác với việc Compose đơn thuần **recompose** sau một thay đổi state.

### 4.1. Bảng sự kiện Android

| Tình huống | Điều cần xử lý | Không nên giả định |
|---|---|---|
| Xoay portrait ↔ landscape | Tính lại layout theo bounds hiện có; bảo vệ UI state | Máy ngang luôn đủ rộng cho hai pane |
| Split-screen vào/ra | Cửa sổ hẹp/rộng theo phân bổ hiện tại | App được toàn bộ chiều rộng display |
| Kéo mép cửa sổ | Bounds có thể đổi liên tục | Chỉ có một callback duy nhất sau khi kéo xong |
| Thiết bị gập mở/đóng | Bounds và posture có thể thay đổi | Mọi máy gập có cùng bản lề/cách chia vùng |
| Font scale/locale đổi | Text đo lại, Activity có thể được tạo lại | Text/cell vẫn đủ với height cố định |
| App chuyển foreground/background | Quản lý lifecycle và tài nguyên | Window visible luôn đồng nghĩa Activity đang resumed |
| Hệ thống kết thúc tiến trình | Mất state RAM; khôi phục nếu có snapshot hoặc database | `ViewModel` hay singleton vẫn còn |

Trong multi-window, Activity có thể **đang hiển thị nhưng không có focus** hoặc không ở trạng thái tương tác như cửa sổ khác; từ các phiên bản Android hỗ trợ nhiều Activity resumed, nhiều Activity có thể ở resumed cùng lúc. Vì vậy không dùng duy nhất `onPause()` làm định nghĩa mọi trường hợp “không nhìn thấy”. Điều phối camera, âm thanh và phần cứng cần xem **lifecycle, visibility, focus và quyền sử dụng** theo API liên quan.

### 4.2. Không khóa orientation để che layout lỗi

Một số ứng dụng cũ đặt `android:screenOrientation="portrait"` hoặc tắt resize để tránh phải xử lý màn hình ngang. Đây **không phải giải pháp thay thế** cho thiết kế thích ứng. Trên thiết bị màn hình lớn, chế độ tương thích và các chính sách theo Android version/target SDK có thể ảnh hưởng cách hệ thống áp dụng hạn chế orientation hoặc resize; cần kiểm tra tài liệu nền tảng tương ứng khi phát hành.

Một sản phẩm có lý do nghiệp vụ thật sự (chẳng hạn camera đặc thù) có thể đặt giới hạn phù hợp, nhưng phải có bằng chứng, xử lý thiết bị ngoại lệ và trải nghiệm người dùng rõ ràng. Mục tiêu chung là **màn hình hoạt động khi hệ điều hành cấp kích thước mới**, không tìm cách từ chối thay đổi.

### 4.3. Android Window Size Classes

Các thư viện Material/Android hỗ trợ **window size classes** giúp phân loại kích thước **cửa sổ của app**, chẳng hạn Compact, Medium, Expanded ở chiều ngang. Trong hệ hướng dẫn Material 3 thường gặp các ngưỡng chiều rộng Compact dưới 600dp, Medium từ 600dp đến dưới 840dp, Expanded từ 840dp trở lên; phiên bản thư viện và cách phân nhóm mở rộng có thể phát triển theo thời gian.

**Không biến các ngưỡng này thành kích thước tối thiểu của mọi component.** Window size class hỗ trợ quyết định ở **mức scaffold/navigation**; bên trong một pane, `BoxWithConstraints` hoặc thông số đo layout thật giúp quyết định row/grid cụ thể. Nếu pane chỉ rộng 300dp bên trong một cửa sổ Expanded, component vẫn phải reflow theo **300dp**.

### 4.4. Foldable và vùng hinge

Trên thiết bị gập, không phải chỉ có số đo width/height: hinge hoặc nếp gập có thể chia vùng nhìn hoặc ảnh hưởng tư thế sử dụng. Nếu tính năng cần bố trí theo vùng hai bên bản lề, có thể đọc **display features/window layout information** qua Jetpack WindowManager trên nền tảng hỗ trợ. Không tự đoán vị trí hinge từ số model hoặc từ việc chiều rộng vượt một ngưỡng.

Nếu app không cần tối ưu riêng cho gập, việc hỗ trợ **resize/reflow tốt** vẫn là nền tảng quan trọng; khi có hinge gây che nội dung, phải kiểm thử vị trí điều khiển và cửa sổ thật.

## 5. Android Jetpack Compose: thay layout theo kích thước thật

### 5.1. Tách state khỏi nhánh giao diện

Hãy đặt `selectedFormID` ở owner màn hình hoặc navigation state. `InventoryRepository` cung cấp danh sách phiếu đã commit. Compose chỉ chọn **cách biểu diễn** dữ liệu dựa trên vùng có sẵn.

Ví dụ hoàn chỉnh về **bố cục demo** dùng `BoxWithConstraints`:

```kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class InventorySummary(
    val id: String,
    val code: String,
    val syncStatus: String
)

@Composable
fun InventoryListPane(
    forms: List<InventorySummary>,
    onSelect: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(modifier) {
        items(forms, key = { it.id }) { form ->
            Column(
                Modifier
                    .clickable { onSelect(form.id) }
                    .padding(16.dp)
            ) {
                Text(form.code)
                Text(form.syncStatus)
            }
            HorizontalDivider()
        }
    }
}

@Composable
fun InventoryDetailPane(
    selectedID: String?,
    showBack: Boolean,
    onBack: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (showBack) {
            Button(onClick = onBack) {
                Text("Danh sách phiếu")
            }
        }
        if (selectedID == null) {
            Text("Chọn một phiếu để xem chi tiết")
        } else {
            Text("Chi tiết phiếu ID: " + selectedID)
            // Trong sản phẩm: quan sát repository theo selectedID.
        }
    }
}

@Composable
fun AdaptiveInventoryScreen(
    forms: List<InventorySummary>,
    selectedID: String?,
    onSelect: (String) -> Unit,
    onBackToList: () -> Unit
) {
    BoxWithConstraints(
        Modifier.fillMaxSize().safeDrawingPadding()
    ) {
        // Ngưỡng 720dp là giả định thiết kế cần kiểm thử.
        val twoPane = maxWidth >= 720.dp

        if (twoPane) {
            Row(Modifier.fillMaxSize()) {
                InventoryListPane(
                    forms = forms,
                    onSelect = onSelect,
                    modifier = Modifier
                        .weight(2f)
                        .fillMaxHeight()
                )
                InventoryDetailPane(
                    selectedID = selectedID,
                    showBack = false,
                    onBack = onBackToList,
                    modifier = Modifier
                        .weight(3f)
                        .fillMaxHeight()
                )
            }
        } else if (selectedID == null) {
            InventoryListPane(
                forms = forms,
                onSelect = onSelect,
                modifier = Modifier.fillMaxSize()
            )
        } else {
            InventoryDetailPane(
                selectedID = selectedID,
                showBack = true,
                onBack = onBackToList,
                modifier = Modifier.fillMaxSize()
            )
        }
    }
}
```

Ví dụ cần các dependency Jetpack Compose tương ứng và một **owner bên ngoài** cấp `forms`, `selectedID` cùng callback. Nó chưa triển khai repository, accessibility semantics đầy đủ, loading/error hoặc navigation back stack thật; những phần đó được tách có chủ đích để làm rõ kỹ thuật layout. `Spacer` và `width` trong danh sách import là tùy chọn, không cần cho logic demo.

**Điều cần quan sát:**

- `BoxWithConstraints` cho biết kích thước **được cấp cho composable** sau khi áp các modifier phù hợp, không phải chiều rộng toàn thiết bị.
- `safeDrawingPadding()` giúp tránh một số vùng hệ thống khi thiết kế edge-to-edge. Không áp thêm cùng inset ở nhiều cấp mà chưa kiểm tra hiệu ứng.
- Khi rộng, cả danh sách và chi tiết hiện; khi hẹp, cùng `selectedID` quyết định hiện pane nào.
- `items(..., key = { it.id })` dùng ID ổn định, tránh state của hàng bị gán nhầm khi danh sách sắp xếp.
- Vì state **đến từ ngoài**, chuyển nhánh không mặc nhiên xóa lựa chọn.

**Quan trọng về điều hướng:** trong app thực, màn chi tiết trên điện thoại thường là một destination trong Navigation Compose. Đoạn demo dùng `selectedID == null` để mô phỏng chuyển màn; với deep link, tab và system Back, cần mô hình back stack và quy tắc một–hai pane rõ ràng. Có thể cân nhắc các adaptive navigation components được hỗ trợ trong phiên bản thư viện dự án, thay vì tự đồng bộ hai hệ thống điều hướng khác nhau.

### 5.2. Giữ lựa chọn khi Activity bị tạo lại

Ví dụ owner dùng ViewModel với `SavedStateHandle`:

```kotlin
class InventoryScreenViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {
    private val key = "selected_form_id"

    val selectedFormId: StateFlow<String> =
        savedStateHandle.getStateFlow(key, "")

    fun selectForm(id: String?) {
        savedStateHandle[key] = id.orEmpty()
    }
}
```

Trong UI, chuỗi rỗng có thể được chuyển thành `null` để hiện danh sách. Ví dụ cần import ViewModel, SavedStateHandle và StateFlow từ AndroidX/Kotlin tương ứng và factory/DI phù hợp. `ViewModel` thường sống qua configuration change của owner, còn `SavedStateHandle` giúp khôi phục **giá trị nhỏ khi Android đã lưu được snapshot**. Cả hai **không thay thế database** cho bản ghi kiểm kê quan trọng.

### 5.3. Chiều rộng đủ không có nghĩa chiều cao đủ

Khi điện thoại xoay ngang, vùng ngang có thể tăng nhưng **chiều cao giảm** mạnh. Với biểu mẫu, đừng chỉ quan sát `maxWidth` mà bỏ qua `maxHeight`, bàn phím và kích thước chữ. Một layout hai cột có thể cần:

- Hai pane cuộn độc lập theo nội dung.
- Thanh hành động Lưu có vị trí dễ tiếp cận.
- Không khóa height cho TextField hay thông báo lỗi.
- Không bắt người dùng cuộn một trang quá dài để thấy phản hồi validation.

Nếu bố cục có nút cố định phía dưới, kiểm tra **IME/system bars** và tránh để chúng che hành động.

## 6. Android Views: resource qualifiers, ConstraintLayout và bố cục thích ứng

Ứng dụng Android cũ có thể dùng XML Views/Fragments. Dù khác Compose, nguyên tắc **dựa vào kích thước container và giữ state ngoài view** vẫn giống nhau.

### 6.1. ConstraintLayout và ràng buộc mềm dẻo

Với `ConstraintLayout`, ràng buộc các cạnh theo parent hoặc view khác, dùng kích thước match-constraint thích hợp, guidelines, chains và barriers thay vì tọa độ pixel cứng. Ví dụ:

```xml
<androidx.constraintlayout.widget.ConstraintLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:layout_width="match_parent"
    android:layout_height="match_parent">

    <TextView
        android:id="@+id/title"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:text="@string/inventory_title"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintTop_toTopOf="parent" />

</androidx.constraintlayout.widget.ConstraintLayout>
```

Ví dụ chỉ biểu diễn **một TextView ràng buộc ngang**; cần tạo string resource và thêm các view/constraints còn lại của màn hình. `layout_width="0dp"` trong ConstraintLayout thường mang nghĩa **match constraints**, không phải view có chiều rộng bằng 0 pixel. Tránh dùng kích thước tuyệt đối cho layout phức tạp khi có thể dùng constraints và scroll container.

### 6.2. `layout-sw600dp` khác một breakpoint runtime

Android resource qualifiers như `layout-sw600dp` có thể chọn một cấu trúc thay thế dựa trên **smallest-width configuration** phù hợp. Điều này hữu ích để hỗ trợ một số nhóm thiết bị hoặc configuration, nhưng **không nên dùng duy nhất qualifier tĩnh để suy luận chiều rộng pane hiện tại** trong mọi trường hợp multi-window/freeform.

Nếu cửa sổ có thể co giãn và app cần đổi cấu trúc liên tục, hãy kiểm tra kích thước container/window mà hệ thống đang cấp, dùng cơ chế layout thích ứng tương ứng và lưu state ở owner ổn định. Nếu sử dụng Fragment hoặc ViewBinding, không giữ reference tới view cũ sau `onDestroyView()`.

### 6.3. Layout động theo vùng có sẵn

Với Views có thể:

1. Dùng một layout chịu được thay đổi kích thước với ConstraintLayout, LinearLayout/scroll views.
2. Chọn cấu trúc list–detail khi vùng chứa đủ rộng; trong không gian hẹp chỉ hiển thị một destination.
3. Thay đổi constraints/visibility có kiểm soát, không liên tục tái tạo toàn bộ Activity chỉ vì một điều kiện đo cục bộ.
4. Giữ selection/draft ở ViewModel hoặc repository, không giấu trong `TextView.text` duy nhất.

Khi đặt RecyclerView trong các layout, dùng adapter với **stable item identity**; nếu view holder chứa request/animation, cleanup khi tái sử dụng, tránh hiển thị dữ liệu của hàng khác sau resize hoặc cuộn.

## 7. Android lifecycle: không sửa lỗi xoay bằng cách lưu mọi thứ trong Activity

### 7.1. Configuration change, recomposition và process death

| Cơ chế | Có thể giữ gì? | Không bảo đảm |
|---|---|---|
| Compose `remember` | State qua recomposition khi identity còn | Giữ qua Activity recreation |
| Compose `rememberSaveable` | Giá trị UI nhỏ qua saved state khi hỗ trợ | Dữ liệu quan trọng qua mọi lần app thoát |
| ViewModel | State/logic của màn hình qua nhiều configuration change của owner | Sống qua process death |
| `SavedStateHandle` | Key/value nhỏ nếu snapshot được hệ thống lưu | Thay database hoặc giữ mọi draft khi force-stop |
| Room/SQLite | Dữ liệu nghiệp vụ đã commit bền vững | Tự điều hướng hoặc tự kiểm tra quyền camera |
| WorkManager | Công việc có điều kiện/khả năng retry khi nền tảng cho phép | Chạy vào một thời điểm chính xác hoặc giữ màn hình sống |

Khi app chuyển từ một cột sang hai pane trong cùng composition, bạn có thể chỉ thấy **recomposition**. Khi cấu hình Activity đổi, Android có thể **tạo lại Activity**, kéo theo vòng đời riêng. Khi process death, mọi object RAM mất. Vì vậy cần kiểm thử **từng loại thay đổi**, không dùng xoay làm đại diện cho tất cả.

### 7.2. Vì sao tránh `android:configChanges` như bản vá phổ quát?

Cấu hình `android:configChanges` có thể khiến app tự xử lý một số thay đổi cấu hình, nhưng nó chuyển thêm trách nhiệm vào ứng dụng và **không** bảo đảm không bao giờ có Activity recreation hay process death. Nếu mục tiêu chỉ là tránh mất text form, hãy sửa ownership/state và persistence, không cố vô hiệu hóa vòng đời để che lỗi.

Khi dự án thực sự cần tự xử lý một số configuration changes, phải cập nhật resources, kích thước, locale, content và các API liên quan đúng cách. Không giả định callback `onConfigurationChanged` thay thế mọi xử lý resize hoặc rằng các cửa sổ không thể thay đổi bounds thêm lần nữa.

### 7.3. Dữ liệu đã lưu phải khác lựa chọn màn hình

Một `selectedFormId` dùng để chọn pane có thể giữ trong SavedStateHandle. Nhưng `InventoryForm` đã được người dùng bấm Lưu phải ghi vào repository:

```text
SaveForm:
    validate draft
    transaction {
        upsert form(localID, fields, syncStatus = PENDING)
        enqueue outbox(operationID, localID, action)
    }
    return SavedLocally after commit
```

Phần UI được dựng lại ở bất kỳ chiều rộng nào đều có thể **đọc phiếu theo ID**. Một thao tác đồng bộ thất bại vì mất mạng không được xóa phiếu hay chuyển trạng thái thành “chưa lưu” nếu transaction cục bộ đã thành công.

## 8. iOS và iPadOS: cửa sổ, size class và scene

Trên iOS, việc xoay iPhone hoặc thay đổi kích thước cửa sổ trên iPad có thể làm thay đổi layout bounds, safe area và traits. Một ứng dụng iPadOS hỗ trợ nhiều cửa sổ có thể có **hai scene cùng lúc**, mỗi scene ở kích thước và trạng thái khác nhau.

### 8.1. Horizontal size class không phải tên thiết bị

SwiftUI có `@Environment(\.horizontalSizeClass)` với những phân loại quen thuộc như `.compact` và `.regular`. UIKit có `UITraitCollection` và các trait liên quan. Chúng giúp điều chỉnh giao diện nhưng không cho bạn **chiều rộng chính xác** của một view.

| Điều kiện | Nên suy luận | Không nên suy luận |
|---|---|---|
| `.compact` | Không gian thường hạn chế, xem xét bố cục dọc | “Chắc chắn là iPhone” |
| `.regular` | Có thể dùng bố cục rộng nếu nội dung đủ chỗ | “Chắc chắn đủ chỗ cho hai pane 400pt” |
| Scene được resize | Cần đáp ứng bounds/insets/trait mới | Tất cả scene khác cũng đổi |
| Orientation đổi | Layout/geometry có thể thay đổi | Đủ để thay toàn bộ mô hình navigation |

Một view nằm trong container hẹp của cửa sổ lớn vẫn có thể chỉ đủ cho **một cột**. Hãy ưu tiên **layout container thích ứng và đo vùng dành cho component** khi quyết định một cấu trúc cụ thể.

### 8.2. Split View, Stage Manager và nhiều scene

Trên các phiên bản iPadOS và thiết bị hỗ trợ, người dùng có thể đặt ứng dụng cạnh app khác, thay đổi kích thước hoặc quản lý nhiều cửa sổ qua các chế độ multitasking khác nhau. Những tính năng cụ thể tùy thiết bị/iPadOS; không giả định một danh sách chế độ cố định có mặt trên mọi máy.

Trong app:

- Mỗi `UIWindowScene` có bounds, traits, safe area và navigation state riêng.
- Một scene có thể active trong khi scene khác inactive/background.
- Database và domain services có thể được chia sẻ qua app container khi thiết kế concurrency đúng.
- Không đặt một biến toàn cục `isLandscape` hoặc `currentScreenWidth` rồi dùng để layout mọi cửa sổ.
- Khôi phục scene state là tiện ích UI, không phải cam kết giữ phiếu chưa được lưu.

## 9. SwiftUI: dùng NavigationSplitView khi phù hợp

Khi bài toán là **danh sách và chi tiết**, nên đánh giá component navigation thích ứng có sẵn trước khi tự tạo hai hệ thống điều hướng song song. `NavigationSplitView` được giới thiệu từ iOS 16 và hỗ trợ tổ chức nhiều cột, thích ứng với không gian hệ thống theo khả năng nền tảng.

```swift
import SwiftUI

struct InventoryItem: Identifiable, Hashable {
    let id: UUID
    let title: String
}

struct InventorySplitScreen: View {
    let forms: [InventoryItem]
    @State private var selectedID: UUID?

    var body: some View {
        NavigationSplitView {
            List(forms, selection: $selectedID) { form in
                Text(form.title)
                    .tag(form.id)
            }
            .navigationTitle("Phiếu kiểm kê")
        } detail: {
            if let selectedID {
                InventoryDetailScreen(formID: selectedID)
            } else {
                Text("Chọn một phiếu để xem")
                    .foregroundStyle(.secondary)
            }
        }
    }
}

// Ví dụ view chi tiết; ứng dụng thật tải bản ghi qua repository.
struct InventoryDetailScreen: View {
    let formID: UUID

    var body: some View {
        Text("Mã phiếu: " + formID.uuidString)
            .navigationTitle("Chi tiết phiếu")
    }
}
```

Đây là ví dụ **SwiftUI theo API iOS 16+**, không phải giải pháp thay thế cho authentication hoặc repository. `@State selectedID` chỉ giữ lựa chọn trong vòng đời view; nếu sản phẩm cần khôi phục chọn lựa theo scene, sử dụng cơ chế scene/navigation state có giới hạn rõ và chỉ lưu ID nhỏ. Một link ngoài tới phiếu vẫn phải qua router/guard và repository.

**Điểm mạnh của container thích ứng:** trên vùng lớn, hệ thống có thể hiện danh sách và chi tiết theo cấu trúc cột; khi vùng thu hẹp, nó điều chỉnh cách điều hướng theo khả năng. Cần kiểm thử thực tế vì hành vi còn phụ thuộc phiên bản OS, cấu hình column visibility, scene và UX cần có.

### 9.1. Khi cần breakpoint của một component cụ thể

Không phải mọi nội dung nên đặt trong NavigationSplitView. Một hàng thống kê có thể tự chuyển từ ngang sang dọc khi vùng chứa hẹp. `ViewThatFits` (iOS 16+) cho phép thử các cấu trúc theo không gian được cấp:

```swift
import SwiftUI

struct InventoryMetrics: View {
    let pending: Int
    let synced: Int

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 24) {
                pendingLabel
                syncedLabel
            }
            VStack(alignment: .leading, spacing: 12) {
                pendingLabel
                syncedLabel
            }
        }
    }

    private var pendingLabel: some View {
        Text("Chờ đồng bộ: " + String(pending))
    }

    private var syncedLabel: some View {
        Text("Đã đồng bộ: " + String(synced))
    }
}
```

Thay đổi cấu trúc từ `HStack` sang `VStack` giúp thông tin **không bị cắt chỉ để giữ một hàng**. Cần kiểm tra nội dung/line limits của children; nếu cả hai cấu trúc không thể vừa một vùng quá nhỏ, vẫn phải thiết kế scroll hoặc cho nội dung co giãn hợp lý. `ViewThatFits` không lưu dữ liệu và không thay thế state model.

### 9.2. GeometryReader để đọc kích thước thực được cấp

Khi có một tiêu chí thiết kế rõ, có thể dùng `GeometryReader`:

```swift
struct ResponsiveEditorContainer: View {
    var body: some View {
        GeometryReader { proxy in
            let isWide = proxy.size.width >= 700

            Group {
                if isWide {
                    Text("Có chỗ cho bố cục hai vùng")
                } else {
                    Text("Sử dụng bố cục một cột")
                }
            }
            .frame(
                maxWidth: .infinity,
                maxHeight: .infinity,
                alignment: .topLeading
            )
        }
    }
}
```

Đây là mẫu **đọc vùng bố cục**, không phải ví dụ đầy đủ của editor. Ngưỡng **700pt là giả định**; với nội dung dài và Dynamic Type lớn, có thể phải đổi cấu trúc sớm hơn. Không lạm dụng `GeometryReader` ở mọi view vì nó ảnh hưởng cách nhận đề xuất kích thước; dùng container có sẵn và các API layout thích ứng trước nếu chúng đã giải quyết nhu cầu.

### 9.3. Không dùng `UIScreen.main.bounds` để bố trí đa cửa sổ

Một cửa sổ iPad đang có chiều rộng 500pt không thể dựa vào màn hình vật lý rộng hơn để hiển thị hai pane. Lấy geometry từ **scene/view hiện tại** qua SwiftUI layout system; với UIKit, lấy `view.bounds`, layout guides hoặc scene window bounds khi đúng mục đích. `UIScreen` không phải nguồn đo kích thước content của mọi scene.

## 10. UIKit: Auto Layout, size classes và cập nhật cấu trúc

Với ứng dụng UIKit, **Auto Layout** nên là nền tảng trước khi thêm các nhánh điều kiện:

- `leading/trailing` và `safeAreaLayoutGuide` cho lề không bị che.
- `UILayoutGuide`, `UIStackView` và constraints để nội dung co giãn.
- `UIScrollView.contentLayoutGuide` và `frameLayoutGuide` cho biểu mẫu cuộn đúng.
- Content hugging/compression resistance để nhãn dài và text field phân chia chỗ hợp lý.
- Size class/traits hoặc kích thước thực của container khi cần đổi cấu trúc.

### 10.1. Ví dụ thay trục của stack khi cửa sổ đổi kích thước

```swift
import UIKit

@MainActor
final class AdaptiveInfoViewController: UIViewController {
    private let stack = UIStackView()
    private let summary = UILabel()
    private let details = UILabel()

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground

        summary.text = "Phiếu đang chờ đồng bộ"
        details.text = "Nội dung thích ứng với chiều rộng"
        summary.numberOfLines = 0
        details.numberOfLines = 0
        summary.font = .preferredFont(forTextStyle: .body)
        details.font = .preferredFont(forTextStyle: .body)
        summary.adjustsFontForContentSizeCategory = true
        details.adjustsFontForContentSizeCategory = true

        stack.axis = .vertical
        stack.spacing = 16
        stack.alignment = .fill
        stack.addArrangedSubview(summary)
        stack.addArrangedSubview(details)

        stack.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(stack)

        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.leadingAnchor,
                constant: 20
            ),
            stack.trailingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.trailingAnchor,
                constant: -20
            ),
            stack.topAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.topAnchor,
                constant: 24
            ),
            stack.bottomAnchor.constraint(
                lessThanOrEqualTo: view.safeAreaLayoutGuide.bottomAnchor,
                constant: -16
            )
        ])
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        // Threshold minh họa, tính theo vùng safe area thực.
        let width = view.safeAreaLayoutGuide.layoutFrame.width
        let newAxis: NSLayoutConstraint.Axis =
            width >= 650 ? .horizontal : .vertical
        if stack.axis != newAxis {
            stack.axis = newAxis
        }
    }
}
```

Ví dụ đổi trục của **hai nhãn**, không phải một hệ thống điều hướng list–detail hoàn chỉnh. Với nội dung có thể cao hơn cửa sổ hoặc khi bàn phím mở, phải đặt nó trong scroll container phù hợp. `viewDidLayoutSubviews()` có thể được gọi nhiều lần, nên **chỉ cập nhật khi trạng thái khác** để tránh vòng layout liên tục; không tạo thêm một tập constraints mới ở mọi lần callback.

### 10.2. Traits và transition callbacks

UIKit có `viewWillTransition(to:with:)` để phối hợp thay đổi kích thước và transition, cùng các API theo dõi trait changes. `traitCollectionDidChange` có mặt trong các codebase cũ; các phiên bản iOS mới hơn hỗ trợ cơ chế đăng ký trait changes có kiểm soát. Chọn API theo deployment target và tài liệu SDK dự án.

Không chỉ xử lý **rotation callback**: iPad window có thể được resize mà không xoay thiết bị, và view con có thể đổi kích thước do container của chính nó. Auto Layout phải xử lý phần lớn trường hợp, còn callback chỉ phục vụ **thay đổi cấu trúc hoặc hiệu ứng đặc biệt**.

### 10.3. Đừng tái tạo toàn bộ controller khi đổi một ngưỡng

Nếu co giãn cửa sổ khiến app xóa rồi tạo lại một `InventoryEditorViewController` mới ở mỗi lần vượt breakpoint, nội dung nhập, focus và delegate có thể bị mất hoặc lặp. Hãy ưu tiên:

- Giữ controller/model ổn định và đổi constraints/presentation.
- Nếu phải thay cấu trúc controller, chuyển state qua owner ở ngoài UI.
- Giữ `formID` và draft ID ổn định, không tạo ID mới theo mỗi lần resize.
- Xem lại ownership của camera session, observers và async tasks để không tăng theo số lần chuyển layout.

## 11. State, navigation và dữ liệu quan trọng khi resize

### 11.1. Phân biệt state theo thời gian sống

| Trạng thái | Ví dụ | Owner phù hợp |
|---|---|---|
| UI thoáng qua | Animation, tooltip, vị trí focus có thể tái tạo | View/composable |
| Lựa chọn của màn hình | `selectedFormID`, tab, bộ lọc | Screen/ViewModel/navigation owner |
| Nháp cần phục hồi khi người dùng đang sửa | Mã hàng, số lượng, ghi chú | ViewModel + saved UI state nhỏ; database nếu không được phép mất |
| Phiếu đã lưu | Form và các dòng chi tiết | Repository + database |
| Trạng thái đồng bộ | PENDING/SYNCED/CONFLICT | Repository/outbox |
| Quyền camera | Authorized/denied/restricted | Hệ điều hành, truy vấn lại khi dùng |
| Navigation trong nhiều cửa sổ | Stack/tab mỗi scene | Owner theo scene/task |

**Thay kích thước cửa sổ không phải sự kiện nghiệp vụ.** Nó không được tự gửi phiếu, đánh dấu đã đọc, xóa draft, tăng số lượng hoặc phát sinh operation ID mới.

### 11.2. Vì sao draft phải nằm ngoài nhánh one-pane/two-pane?

Ví dụ sai về ý định:

```text
if (windowWide):
    create WideEditor(with empty local draft)
else:
    create CompactEditor(with another empty local draft)
```

Khi cửa sổ đổi từ rộng sang hẹp, component có thể bị tháo khỏi cây UI. Nếu toàn bộ draft chỉ nằm trong `@State`/`remember` của một nhánh, giá trị có thể mất. Cách đúng:

```text
EditorOwner:
    draftID
    code, quantityText, note
    validation / saving state
    onSave -> repository

AdaptiveLayout:
    if wide: render WideEditor(owner)
    else: render CompactEditor(owner)
```

Với nháp dài hoặc công việc bắt buộc không mất, **autosave vào storage** theo chính sách xác định, không chỉ đặt model ở ViewModel/`@StateObject`.

### 11.3. Navigation qua breakpoint

Ở vùng hẹp:

```text
InventoryList -> FormDetail(formID)
Android Back / iOS Back -> InventoryList
```

Ở vùng rộng:

```text
InventoryList | FormDetail(formID)
Chọn phiếu khác -> đổi nội dung pane phải
```

Khi chuyển từ rộng sang hẹp, phải xác định **điều gì thành destination trên back stack**, thay vì chỉ thay `if` rồi coi nút Back tự hiểu. Với deep link tới `FormDetail(formID)` khi cửa sổ đang hẹp, cần mở chi tiết mà không buộc người dùng phải bấm vào danh sách trước. Với cửa sổ rộng, có thể chọn record và hiển thị cả danh sách.

Trong app đa tab, chỉ giữ history **theo tab** nếu UX yêu cầu; trong app nhiều scene, không dùng một navigation path global khiến mọi cửa sổ cùng nhảy đích.

### 11.4. Không nhầm layout state với dữ liệu ngoại tuyến

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as UI adaptive (hẹp / rộng)
    participant VM as Editor owner
    participant DB as Repository + DB
    participant Q as Outbox
    participant BG as Sync service
    participant API as Backend
    U->>UI: Nhập phiếu
    UI->>VM: Cập nhật draft
    U->>UI: Xoay / resize / split screen
    UI->>VM: Đọc lại cùng draft state
    U->>UI: Bấm Lưu
    UI->>VM: Save
    VM->>DB: Transaction phiếu + outbox
    DB->>Q: Ghi thao tác PENDING cùng transaction
    DB-->>VM: Commit thành công
    VM-->>UI: Đã lưu trên thiết bị
    Note over UI,Q: UI có thể đóng, resize hoặc process kết thúc
    BG->>Q: Đọc thao tác chờ khi được chạy
    BG->>API: Gửi operationID ổn định
    API-->>BG: ACK / lỗi / xung đột
    BG->>DB: Cập nhật trạng thái bền vững
```

Sơ đồ tách DB và outbox để giải thích vai trò, nhưng hai bản ghi phải được ghi trong **cùng một transaction thực sự** theo khả năng storage. Retry có thể xảy ra khi server đã xử lý nhưng ACK bị mất: dùng **cùng operation ID** và có idempotency phía server, không tạo bản ghi trùng chỉ vì người dùng xoay màn hình hoặc mở lại app.

### 11.5. Tác vụ nền không được gắn vào kích thước cửa sổ

Android có `WorkManager` cho các tác vụ bền vững có điều kiện. iOS có những API nền phù hợp theo từng loại công việc như `BGTaskScheduler`/background transfer. Không có cơ chế nào ở đây hứa đồng bộ đúng mốc thời gian nếu app bị nền tảng hoãn hoặc người dùng force-stop/force-quit trong hoàn cảnh tương ứng.

Một màn hình chuyển một–hai pane chỉ thay **presentation**. Sync service phải đọc outbox từ repository, không giữ reference tới Activity, ViewController hoặc một composable đang hiện.

## 12. System bars, safe areas, notches và màn hình có bản lề

### 12.1. Android: edge-to-edge và WindowInsets

App hiện đại có thể vẽ phía sau system bars; điều đó đòi hỏi xử lý **insets** đúng để nội dung tương tác không nằm dưới status bar, navigation bar hay keyboard.

Trong Compose, các modifier như `safeDrawingPadding()`, `windowInsetsPadding(...)`, `navigationBarsPadding()` và `imePadding()` giúp bố trí theo nhu cầu. Nhưng:

- Không áp **cùng một loại inset** ở cả Scaffold và component con nếu nó làm khoảng trắng bị nhân đôi.
- Không bỏ qua horizontal insets ở thiết bị có cutout hoặc thay đổi orientation.
- Không mặc định keyboard luôn chiếm trọn chiều ngang trên tablet.
- Kiểm thử cả navigation gesture và chế độ thanh điều hướng khác nhau.

Trong Android Views, dùng `WindowInsetsCompat`/listener hoặc cơ chế thích hợp với thư viện/target SDK để bố trí layout. Đừng chỉ tăng padding bằng một hằng số `24px` sau khi thử trên một điện thoại.

### 12.2. iOS: safeAreaLayoutGuide và bàn phím

SwiftUI có các container/modifier liên quan safe area, như `.safeAreaInset(edge:)` khi cần đặt thanh hành động vào một vùng bố cục có tính đến safe area. UIKit có `safeAreaLayoutGuide` và, trên iOS hỗ trợ, `keyboardLayoutGuide`.

```swift
import SwiftUI

struct InventorySaveBarExample: View {
    var body: some View {
        ScrollView {
            Text("Nội dung biểu mẫu có thể cuộn")
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding()
        }
        .safeAreaInset(edge: .bottom) {
            Button("Lưu phiếu") {
                // Gọi use case lưu thật qua owner màn hình.
            }
            .frame(maxWidth: .infinity)
            .padding()
            .background(.regularMaterial)
        }
    }
}
```

Ví dụ chỉ minh họa **thanh hành động liên kết với safe area**, không phải form hoàn chỉnh. Cần kiểm thử thực tế khi keyboard bật, cửa sổ nhỏ, Dynamic Type lớn, floating keyboard trên iPad hoặc scene bị co giãn. Một nút được “ghim” mà che toàn bộ nội dung không phải kết quả tốt hơn cuộn.

### 12.3. Đừng coi cutout/hinge là vùng nội dung bình thường

Ở những thiết bị có vùng không thể hiển thị liên tục (cutout, hinge vật lý), kiểm tra API insets/display features thay vì tự vẽ một thanh nội dung chạy xuyên qua chỗ bị che. Nếu bố cục hai pane đặt đúng hai phía của hinge, phải cân nhắc khoảng cách và tương tác tại ranh giới; một animation kéo item qua hinge không nên làm người dùng mất dấu vị trí.

## 13. Bàn phím, focus và phương thức nhập trong cửa sổ hẹp

Khi bàn phím bật, chiều cao khả dụng có thể giảm đáng kể. Trong landscape trên điện thoại, phần còn lại cho form đôi khi chỉ đủ vài hàng. Trên tablet, bàn phím có thể là bàn phím rời hoặc dạng nổi. Không nên dựa vào một công thức “keyboard cao X pixel”.

### 13.1. Các yêu cầu với form

1. Ô đang nhập vẫn được nhìn thấy hoặc có thể cuộn tới.
2. Nút Lưu và thông báo validation có đường truy cập hợp lý.
3. Không đẩy nội dung ra ngoài viewport rồi khóa scroll.
4. Chuyển focus giữa các trường được bằng bàn phím, touch và công cụ trợ năng.
5. Khi người dùng resize trong lúc đang gõ, nội dung và vị trí con trỏ không mất một cách vô lý.
6. Các màn hình có hardware keyboard vẫn dùng được, không đợi sự kiện IME mới thực hiện validation.

### 13.2. Android Compose: scroll + IME đúng owner

```kotlin
@Composable
fun CompactFormLayout(content: @Composable () -> Unit) {
    Column(
        Modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
    ) {
        content()
    }
}
```

Đây là **mẫu layout lược giản** cần import `Column`, `Modifier`, `fillMaxSize`, `imePadding`, `verticalScroll`, `rememberScrollState` và `padding` từ Compose. Trong ứng dụng dùng Scaffold/WindowInsets, kiểm tra có áp inset trùng không. Với danh sách lớn, dùng LazyColumn thay vì Column cuộn chứa quá nhiều thành phần; focus/BringIntoView và navigation giữa trường có thể cần xử lý riêng.

### 13.3. UIKit: scroll view và keyboard layout guide

Trong UIKit, form có thể nằm trong `UIScrollView` với `contentLayoutGuide` và `frameLayoutGuide` được ràng buộc đầy đủ. Khi hỗ trợ iOS 15+, `UIKeyboardLayoutGuide` giúp đặt vùng cuộn/nút tương đối với bàn phím.

**Không kích hoạt cùng lúc hai constraints required mâu thuẫn** cho đáy scroll view, một bám safe area và một bám keyboard layout guide. Cần thay đổi/điều phối constraints theo thiết kế cụ thể. Với iOS cũ hơn, cơ chế keyboard notifications và content inset phải được thực hiện với tọa độ đã chuyển đúng, cleanup observer và kiểm tra trường hợp bàn phím phần cứng.

## 14. Font lớn, văn bản dài và khả năng tiếp cận

Chương này đề cập **Thích ứng và tiếp cận**, nên mục tiêu không chỉ là layout vừa với màn hình. Khi người dùng bật phóng to chữ hoặc sử dụng VoiceOver/TalkBack, vùng cần thiết cho text và cách tương tác có thể thay đổi.

### 14.1. Nguyên tắc reflow cho nội dung

| Tình huống | Thiết kế phù hợp | Tránh |
|---|---|---|
| Font scale lớn | Cho label xuống dòng, cho view tăng chiều cao và cuộn | Khóa height của nhãn chỉ vì màn hình trước đây vừa |
| Nút có tiêu đề dài | Tăng chiều cao, dùng text nhiều dòng khi hợp lý | Giảm chữ đến mức khó đọc |
| Hai cột quá hẹp | Chuyển thành một cột, giữ thứ tự đọc | Ép bảng có chữ nhỏ không thể đọc |
| Ngôn ngữ RTL | Dùng leading/trailing và kiểm tra thứ tự điều hướng | Xem left luôn là leading |
| VoiceOver/TalkBack | Tên, vai trò và trạng thái control rõ ràng | Chỉ dùng icon/màu để báo lỗi |
| Hardware keyboard | Focus order và phím điều hướng hợp lý | Mọi thao tác bắt buộc chạm màn hình |
| Độ tương phản cao | Màu/tương phản và feedback đủ rõ | Phân biệt pending/synced chỉ bằng màu |
| Reduce Motion | Giảm animation không thiết yếu khi người dùng yêu cầu | Animation dài gây mất phương hướng sau resize |

### 14.2. Android: sp, semantics và mục tiêu chạm

- Dùng **sp** cho cỡ chữ để phản ánh font scale; dùng **dp** cho kích thước bố cục theo hệ layout Android.
- Tránh các trường `height = 40.dp` cứng nếu nội dung có thể cần nhiều dòng.
- Đặt semantics/content description phù hợp cho icon có tác dụng; không lặp mô tả cho icon trang trí khi text đã đủ.
- Các hướng dẫn Material/Android thường khuyến nghị mục tiêu tương tác **tối thiểu khoảng 48 × 48dp**; đó là mục tiêu thiết kế, vẫn cần test với màn hình thật và công cụ trợ năng.
- Dùng layout reflow khi văn bản và navigation cần thêm chỗ, không yêu cầu người dùng tắt font lớn.

Ví dụ một nhãn thích ứng:

```kotlin
@Composable
fun SyncStatusText(status: String) {
    Text(
        text = status,
        style = MaterialTheme.typography.bodyLarge,
        modifier = Modifier.fillMaxWidth()
    )
}
```

Giá trị `status` nên là thông điệp đã được bản địa hóa dựa trên **trạng thái nghiệp vụ**, không là raw error từ SDK. Khi trạng thái thay đổi, cân nhắc cách TalkBack thông báo mà không tạo tiếng nói lặp mỗi lần recomposition.

### 14.3. iOS: Dynamic Type và VoiceOver

SwiftUI dùng các kiểu typography động như `.body`, `.headline`; UIKit dùng `UIFont.preferredFont(forTextStyle:)` và `adjustsFontForContentSizeCategory`. Với custom font, dùng scaling API thích hợp và kiểm thử size category lớn.

```swift
import UIKit

let statusLabel = UILabel()
statusLabel.numberOfLines = 0
statusLabel.font = .preferredFont(forTextStyle: .body)
statusLabel.adjustsFontForContentSizeCategory = true
statusLabel.accessibilityLabel =
    "Phiếu đã lưu trên thiết bị, đang chờ đồng bộ"
```

Nhãn phải có **chiều rộng được ràng buộc** và đủ không gian dọc để xuống dòng; `numberOfLines = 0` không tự sửa constraint mâu thuẫn. Với VoiceOver, kiểm tra thứ tự đọc khi giao diện chuyển từ hai cột sang một cột. Một app có thể đổi vị trí trực quan hợp lý nhưng thứ tự accessibility vẫn không phản ánh đúng luồng thao tác.

### 14.4. Trạng thái được truyền bằng nhiều kênh

Đừng chỉ tô **xanh** cho `Synced`, **vàng** cho `Pending` và **đỏ** cho `Conflict`. Dùng thêm:

- Text rõ nghĩa: “Đã đồng bộ”, “Đã lưu trên máy — Chờ đồng bộ”, “Cần giải quyết xung đột”.
- Biểu tượng hỗ trợ, có label accessibility thích hợp.
- Điều hướng tới hành động khắc phục với văn bản nút rõ ràng.
- Không hiển thị “Đã lưu” trước khi repository commit.

Khi giao diện hẹp, có thể xuống dòng hoặc rút gọn phần mô tả phụ, nhưng **không được rút gọn tới mức trạng thái trở nên sai hoặc mơ hồ**.

## 15. Hiệu năng, hình ảnh và thay đổi kích thước liên tục

Một cửa sổ có thể được kéo giãn nhiều lần mỗi giây. Nếu app tải API, lưu database hoặc khởi tạo camera **mỗi khi width đổi**, hiệu năng sẽ xuống nhanh và dễ phát sinh lỗi nghiệp vụ.

### 15.1. Những thao tác không nên gắn vào layout measurement

| Không nên làm khi đo/resize | Vì sao | Nên làm |
|---|---|---|
| Gọi REST API mỗi lần `maxWidth` đổi | Tạo request trùng, kết quả tới sai thứ tự | Fetch theo ID/query và lifecycle của screen owner |
| Ghi database khi chuyển one-pane/two-pane | Layout không phải sự kiện Save | Commit theo user action/autosave policy |
| Tạo operation ID mới cho mỗi render | Gây phiếu trùng khi đồng bộ | ID ổn định trong outbox |
| Tạo lại camera session trong `body` | Lặp session và callback, dễ tắc UI | Scanner adapter có owner và điều kiện visibility/scene |
| Decode ảnh full-size cho thumbnail nhỏ | Tốn RAM khi danh sách lớn | Decode/cache/thumbnail theo kích thước hiển thị |
| Lấy `UIScreen`/display metrics rồi ép width | Sai trong split/multiwindow | Đo container thực và dùng adaptive layout |
| Thay toàn bộ back stack khi breakpoint đổi | Mất navigation state | Giữ route/selection ở owner và chỉ đổi presentation |

### 15.2. Mục tiêu với danh sách dài

Android dùng `LazyColumn`/`LazyVerticalGrid` hoặc RecyclerView; iOS dùng `List`, `LazyVGrid`, UITableView/UICollectionView theo yêu cầu. Các component tái sử dụng/lazy giảm chi phí hiển thị số lượng item lớn.

Giữ **stable identity** khi chuyển grid ↔ list: sử dụng ID từ repository, không dùng vị trí index hoặc UUID được tạo mới ở mỗi lần render. Nếu một cell đang nhập liệu hoặc giữ download task, xác định owner và chính sách cleanup khi cell tái sử dụng.

### 15.3. Không đoán chất lượng chỉ từ simulator

Simulator/emulator hữu ích để thử nhiều kích thước và kịch bản resize, nhưng chưa đại diện đầy đủ cho:

- Tốc độ CPU/GPU, RAM và nhiệt độ thiết bị thật.
- Hành vi keyboard nổi/phần cứng và accessibility services.
- Camera và quyền runtime thực.
- Cửa sổ, bản lề và các chế độ multitasking cụ thể của thiết bị.
- Các giới hạn background và việc hệ thống thu hồi tiến trình.

Lập danh sách thiết bị mục tiêu, chạy một số ca trên thiết bị thực và quan sát CPU, memory, crash, frame rendering, battery khi thực tế cần.

## 16. Những lỗi thiết kế thường gặp và hướng khắc phục

| Lỗi | Biểu hiện | Hướng sửa |
|---|---|---|
| `if (landscape) twoPane` | Tablet split-window vẫn bị ép hai pane | Chọn theo vùng content khả dụng |
| Dựa vào chiều rộng display | Bố cục tràn khỏi cửa sổ | Đọc bounds/constraints của app window/pane |
| Cứng kích thước theo một model máy | App hỏng khi resize hoặc đổi font | Dùng layout co giãn, reflow, scroll |
| Breakpoint đổi làm reset selected ID | Màn chi tiết quay về mặc định | Giữ selection ở screen/navigation owner |
| Giữ form trong state nhánh layout | Nhập dở mất khi chuyển một–hai pane | Hoist state, autosave draft quan trọng |
| Khóa orientation để tránh lỗi | Không đáp ứng thiết bị lớn, UX hạn chế | Thiết kế thích ứng đúng điều kiện |
| Dùng `ViewModel` như database | Mất phiếu sau process death | Commit Room/SQLite/repository |
| Dùng `@SceneStorage` như kho nháp duy nhất | Mất nháp khi scene không restore | Autosave bền vững theo nghiệp vụ |
| Không tính insets | Nút bị status/nav bar hoặc keyboard che | Safe area/WindowInsets và thử thiết bị |
| Áp padding insets ở nhiều tầng | Khoảng trắng lớn bất thường | Xác định thành phần nào sở hữu inset |
| Hai pane với chiều rộng cố định quá lớn | Text cắt, button tràn | Ràng buộc min-width hợp lý, fallback một cột |
| Font lớn vẫn ép một hàng | Không đọc được thông tin | Cho xuống dòng/chuyển trục/scroll |
| Nhánh rộng và hẹp có hai ViewModel khác | Lỗi state không đồng nhất | Một owner, nhiều cách render |
| Resize kích hoạt network hoặc lưu dữ liệu | Tăng request/phiếu trùng | Tách side effect khỏi đo layout |
| Hai scene cùng giữ navigation global | Cửa sổ B đổi màn theo A | Router/state theo scene, dữ liệu qua repo chung |
| Giao diện chỉ dùng màu phân trạng thái | Không tiếp cận được | Text, semantics, VoiceOver/TalkBack |
| Chỉ test xoay trên một điện thoại | Lỗi split/fold/Stage Manager không được phát hiện | Ma trận cửa sổ, thiết bị và state |

## 17. Chiến lược kiểm thử có thể tái hiện

### 17.1. Ma trận theo kích thước và hành vi

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| ADP-01 | Android phone dọc, màn danh sách | Một pane, không tràn cạnh, hành động rõ |
| ADP-02 | Android phone ngang, form và bàn phím mở | Có thể cuộn tới trường và nút Lưu |
| ADP-03 | Tablet Android full-screen đủ rộng | Hai pane nếu đáp ứng minimum widths |
| ADP-04 | Tablet Android vào split-screen hẹp | Chuyển một pane, selection/draft không mất |
| ADP-05 | Kéo resize liên tục qua breakpoint | Không crash, không tạo request/transaction trùng |
| ADP-06 | Android configuration recreation | UI nhỏ được khôi phục khi hỗ trợ; DB giữ phiếu |
| ADP-07 | Android process death sau khi lưu offline | Phiếu/outbox còn, load lại theo ID |
| ADP-08 | Thiết bị gập đổi posture | Không đặt action vào hinge/cutout, layout không vỡ |
| ADP-09 | iPhone dọc → ngang khi đang nhập | Text/draft và focus hợp lý, không mất dữ liệu |
| ADP-10 | iPad cửa sổ rộng rồi thu hẹp | Split/detail chuyển thích ứng, không chọn nhầm phiếu |
| ADP-11 | iPad hai scene mở phiếu khác nhau | Navigation độc lập, dữ liệu chung nhất quán |
| ADP-12 | iPad multitasking với bàn phím rời/nổi | Form và nút Lưu có thể truy cập |
| ADP-13 | Dynamic Type/font scale rất lớn | Text không mất nghĩa, có reflow/scroll |
| ADP-14 | RTL hoặc chuỗi bản địa hóa dài | Leading/trailing, thứ tự đọc và layout hợp lý |
| ADP-15 | VoiceOver/TalkBack duyệt danh sách → chi tiết | Focus/role/label rõ sau chuyển một–hai pane |
| ADP-16 | Thu hồi camera permission trong Settings | Màn quét kiểm tra lại, có nhập thủ công |
| ADP-17 | Offline lưu phiếu rồi resize/đóng màn | Trạng thái SavedLocally/Pending đúng, không double-save |
| ADP-18 | Server nhận thao tác nhưng ACK mất | Retry cùng operation ID, không tạo phiếu trùng |
| ADP-19 | Đổi tab khi đang chọn phiếu, rồi resize | History/selection theo chính sách sản phẩm |
| ADP-20 | Chuyển foreground/background trong đa cửa sổ | Tài nguyên UI pause/resume đúng owner |
| ADP-21 | Bản Release trên máy nhỏ và tablet | Không missing resources, không vỡ constraints, hiệu năng ổn |
| ADP-22 | Thay kích thước khi đã có lỗi validation | Thông báo lỗi vẫn gần field, không bị cắt hay bị reset |
| ADP-23 | Scroll danh sách dài rồi đổi cấu trúc | Stable IDs, không đổi nhầm nội dung/cell |
| ADP-24 | Thử force-stop/force-quit riêng với system kill | Không suy diễn sai cam kết restore hoặc background work |

### 17.2. Kiểm thử đúng cấp độ

- **Unit layout decision:** hàm chọn cấu trúc theo available width/height trả one-pane hoặc two-pane tại các biên, kể cả giá trị vừa dưới/trên breakpoint.
- **Unit state owner:** `selectedFormID` và draft không đổi khi chỉ có sự kiện resize.
- **Unit validation:** số lượng không hợp lệ vẫn bị chặn dù keyboard mode hay orientation khác.
- **Component/UI:** render cửa sổ hẹp/rộng, chữ lớn và scroll; kiểm tra số pane, thành phần có thể chạm.
- **Integration persistence:** save local trong transaction rồi khởi tạo lại repository, xác minh dữ liệu còn.
- **Integration sync:** mất mạng/ACK, retry theo operation ID, không duplicate.
- **Device/instrumented:** Activity recreation, iPad scene resize, camera permission, accessibility và performance thực tế.

### 17.3. Unit test quyết định breakpoint

Tách quyết định đơn giản thành hàm thuần để kiểm thử:

```kotlin
enum class InventoryLayoutMode {
    SINGLE_PANE, TWO_PANE
}

// availableWidthDp đo ở vùng bố cục đã trừ insets cần thiết.
fun chooseInventoryLayout(availableWidthDp: Float): InventoryLayoutMode {
    return if (availableWidthDp >= 720f) {
        InventoryLayoutMode.TWO_PANE
    } else {
        InventoryLayoutMode.SINGLE_PANE
    }
}
```

Kiểm thử:

```kotlin
@Test
fun mode_uses_availableWidth_insteadOfDeviceOrientation() {
    assertEquals(
        InventoryLayoutMode.SINGLE_PANE,
        chooseInventoryLayout(719f)
    )
    assertEquals(
        InventoryLayoutMode.TWO_PANE,
        chooseInventoryLayout(720f)
    )
}
```

Đây là kiểm thử minh họa dùng JUnit và imports phù hợp. **Cảnh báo:** hàm thuần với ngưỡng chỉ kiểm tra quyết định của sản phẩm, chưa chứng minh UI thật có đủ chỗ cho font lớn hoặc pane content. Nếu yêu cầu thay đổi theo chiều cao, font scale, hinge, hãy mở rộng đầu vào bằng một **layout context** có tên trường rõ và test từng điều kiện.

### 17.4. Kiểm thử widget/screenshot phải đi cùng hành vi

Ảnh chụp có thể trông đúng nhưng nút nằm dưới keyboard, VoiceOver focus sai, hoặc selected ID bị reset sau resize. Do đó test cần xác nhận:

1. Nội dung thật đang được hiển thị.
2. Có thể chạm/điều hướng tới điều khiển.
3. Event không bị gọi lặp khi layout đổi.
4. Dữ liệu người dùng không mất hoặc bị lưu sai.
5. Các trạng thái permission/mạng/truy cập vẫn đúng.

Ghi rõ OS, target SDK, model, kích thước cửa sổ, font scale, keyboard mode và locale trong báo cáo để người khác tái hiện lỗi.

## 18. Bài thực hành: sửa ứng dụng kiểm kê chỉ hoạt động trên điện thoại dọc

### Đề bài

Đội phát triển có ứng dụng **Kiểm Kê Nhanh** với màn hình danh sách phiếu và form nhập mã hàng. Phiên bản hiện tại dùng một trong hai lối viết:

```kotlin
// Android: minh họa cách chọn layout sai về ý định.
val useTwoPane = resources.configuration.orientation ==
    Configuration.ORIENTATION_LANDSCAPE
```

```swift
// iOS: minh họa cách chọn layout sai trong multiwindow.
let useTwoPane = UIScreen.main.bounds.width > 700
```

Khi app chạy full-screen trên điện thoại dọc, mọi thứ có vẻ ổn. Nhưng các lỗi sau được báo:

- Android tablet ở split-screen vẫn hiện hai pane chồng chéo, trong khi tablet portrait đủ rộng lại chỉ hiện một cột.
- iPad dùng cửa sổ nhỏ vẫn bị ép hai cột vì mã nhìn vào màn hình vật lý.
- Khi kéo qua breakpoint, `selectedFormID` bị xóa; nội dung draft đã nhập trở về rỗng.
- Khi mở bàn phím ở landscape, nút Lưu bị che; với font lớn, thông báo lỗi bị cắt.
- Một observer bắt sự kiện layout còn gọi `saveForm()` và tạo nhiều phiếu giống nhau.
- Đổi từ hai pane về một pane khiến TalkBack/VoiceOver đọc nhầm thứ tự.
- Khi offline, app báo “Đã đồng bộ” ngay sau khi thêm form vào mảng RAM.

Hãy giải quyết:

1. Phân biệt **device orientation**, **window width** và **available content width** trong hai đoạn mã.
2. Tính điều kiện tối thiểu cho hai pane khi danh sách cần 280dp, chi tiết 360dp và khoảng lề/chia vùng 32dp. Giải thích vì sao đội có thể thử ngưỡng 720dp nhưng không được xem là chân lý cho mọi font/locale.
3. Đề xuất giao diện one-pane/two-pane và chính sách Back khi cửa sổ co giãn từ rộng sang hẹp lúc đã chọn `formID`.
4. Xây một màn hình Jetpack Compose dùng `BoxWithConstraints` hoặc adaptive navigation component phù hợp; giữ selected ID ở owner ngoài nhánh layout.
5. Xây một màn hình iOS bằng `NavigationSplitView` hoặc UIKit Auto Layout; giải thích cách chọn theo **scene/available width**, không theo `UIScreen.main.bounds`.
6. Đề xuất cách xử lý Android configuration recreation, saved-state snapshot và iOS scene restoration; dữ liệu nào bắt buộc phải ghi database?
7. Thiết kế scroll/keyboard avoidance, reflow khi Dynamic Type/font scale lớn và các label trợ năng cần có.
8. Sửa đường lưu phiếu thành transaction **form + outbox**, phân biệt `SavedLocally`, `PendingSync` và `Synced`.
9. Viết **ba unit tests, hai integration tests và sáu UI/device tests**, bao gồm ít nhất một ca tablet split-screen, một ca iPad resize, một ca màn hình chữ rất lớn và một ca mất ACK.
10. Chỉ ra ít nhất năm cách đo hoặc quan sát để xác định lỗi đến từ layout, lifecycle, concurrency hay data layer.

### Gợi ý tự đối chiếu

**Tính toán:** 280 + 360 + 32 = **672dp** là mức sơ bộ chưa tính toàn bộ yêu cầu nội dung. 720dp là breakpoint demo có thêm dự phòng, phải thử với text thật, insets, font và điều kiện thiết bị. Không chọn two-pane chỉ vì landscape.

**Owner đề xuất:**

```text
Screen/navigation owner:
    selectedFormID
    selectedTab, back stack / scene history

Editor model:
    code, quantityText, note, validation, saving state
    autosave draft nếu sản phẩm yêu cầu không mất

Repository:
    form đã commit, syncStatus, outbox
    atomic transaction: form + operationID

Adaptive UI:
    nhận model và available size
    chỉ chọn số pane, spacing, reflow, scroll, focus
```

**Điều hướng:** cửa sổ rộng hiển thị List + Detail; cửa sổ hẹp hiện Detail khi đang chọn một phiếu, có Back hợp lý về List. Việc dùng navigation stack thật cần bảo toàn lịch sử theo ý định sản phẩm. Nếu record bị xóa hoặc user mất quyền, Detail hiển thị trạng thái tương ứng; không dùng selected ID để vượt authorization.

**Dữ liệu:** khi user bấm Lưu, repository commit cục bộ trước khi báo `SavedLocally`; tác vụ nền đọc outbox khi OS cho phép, retry cùng operation ID và chờ ACK mới báo `Synced`. Không khởi động save/network khi `onSizeChanged`, `GeometryReader` hay `viewDidLayoutSubviews` chỉ đổi bố cục.

**Kiểm thử:** unit test breakpoint 719/720 và việc đổi layout không đổi draft; integration test atomic transaction và retry mất ACK; UI/device test Android phone landscape + keyboard, Android tablet split, iPad resize, font cực lớn, VoiceOver/TalkBack và offline/process death.

## 19. Checklist và kết luận

Trước khi phát hành màn hình có thể xoay hoặc thay đổi kích thước, hãy kiểm tra:

1. **Không nhầm orientation với width:** hai pane chỉ xuất hiện khi vùng thực đủ chỗ.
2. **Đo đúng phạm vi:** quyết định từ app window/scene và pane, không từ kích thước display vật lý.
3. **Có cấu trúc thay thế:** one-pane, two-pane, reflow hoặc scroll phù hợp với nội dung.
4. **Bounds thay đổi liên tục vẫn ổn:** resize không tạo request, observer, timer hay transaction lặp.
5. **State có owner:** selection/draft ở ngoài nhánh layout; navigation được xác định khi chuyển cấu trúc.
6. **Vòng đời được xử lý:** Activity recreation, process death, scene restoration và multiwindow không bị đánh đồng.
7. **Dữ liệu đã lưu bền vững:** repository/transaction giữ phiếu, outbox độc lập với màn hình.
8. **Insets đúng:** status/nav bars, safe area, cutout, hinge và IME không che hành động.
9. **Accessibility được kiểm thử:** font lớn, xuống dòng, vùng chạm, nhãn, thứ tự đọc và focus.
10. **Đa cửa sổ đúng:** mỗi scene/task có navigation riêng; shared data đồng bộ qua repository.
11. **Thiết bị thật đã được thử:** không chỉ dựa vào screenshot của một emulator/simulator.
12. **Thông điệp nghiệp vụ chính xác:** `PendingSync` không bị báo thành `Synced` do đổi layout hoặc mạng không ổn định.

**Điểm cần nhớ:** Hỗ trợ xoay, split-screen và thay đổi kích thước là khả năng **đáp ứng một vùng giao diện có thể biến đổi**, không phải viết hai thiết kế “portrait/landscape” cố định. Android Compose/Views và SwiftUI/UIKit đều có công cụ đo, ràng buộc và chuyển cấu trúc; thành công phụ thuộc vào cách **tách state khỏi layout**, giữ dữ liệu nghiệp vụ bền vững, bảo đảm điều khiển luôn tiếp cận được và kiểm thử đủ các cửa sổ, cỡ chữ, bàn phím cùng vòng đời thực tế.
