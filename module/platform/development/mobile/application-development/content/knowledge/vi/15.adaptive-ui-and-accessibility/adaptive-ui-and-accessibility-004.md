# Thiết kế giao diện cho tablet và thiết bị có màn hình biến đổi

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **thiết kế responsive**, **adaptive**, kích thước thiết bị vật lý và **không gian cửa sổ thực sự khả dụng** cho ứng dụng.
- Xây dựng giao diện nhất quán từ màn hình điện thoại hẹp, tablet rộng đến chế độ **split-screen**, **cửa sổ có thể thay đổi kích thước** và **màn hình gập**.
- Chọn và chuyển đổi bố cục **một cột, hai vùng list–detail, navigation bar/rail/drawer**, giữ đúng ngữ cảnh điều hướng khi cửa sổ đổi kích thước.
- Hiểu ý nghĩa của **window size classes** và **folding features/posture**, đồng thời biết trường hợp nào không thể dựa vào breakpoint độ rộng đơn thuần.
- Áp dụng ví dụ **Jetpack Compose/Android** và **SwiftUI/iPadOS** để quản lý bố cục từ constraints, state và điều kiện nền tảng.
- Đảm bảo **khả năng tiếp cận**: chữ lớn, bố cục reflow, thứ tự đọc, focus, vùng chạm, bàn phím, trackpad và trợ năng màn hình.
- Lập ma trận thử nghiệm các kích thước, hướng thiết bị, trạng thái gập, cỡ chữ, quyền truy cập và dữ liệu ngoại tuyến.

## 1. Vì sao thiết kế chỉ theo “điện thoại hay tablet” không đủ?

Trong **MOBILE_APPLICATION_DEVELOPMENT**, một ứng dụng iOS/Android có thể được dùng trên điện thoại, tablet, thiết bị màn hình gập hoặc cửa sổ đa nhiệm. Nhiệm vụ vẫn là thiết kế, kiểm thử và phát hành sản phẩm có truy cập SDK gốc, quản lý vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền, nhưng **không gian giao diện không cố định chỉ vì model thiết bị cố định**.

Ví dụ, kỹ thuật viên sử dụng ứng dụng **Field Inspection** để xem danh sách phiếu và nhập ghi chú:

1. Trên điện thoại hẹp, người dùng mở **danh sách**, chạm một phiếu rồi chuyển sang **chi tiết**.
2. Trên tablet rộng, họ có thể xem **danh sách ở trái và chi tiết ở phải**.
3. Tablet vào chế độ hai ứng dụng cạnh nhau: cửa sổ Field Inspection thu hẹp, nên cần quay về một cột.
4. Thiết bị gập mở ra: vùng nội dung rộng hơn, nhưng **bản lề hoặc nếp gấp** có thể chia vùng có thể đọc.
5. Người dùng tăng cỡ chữ hoặc bật trình đọc màn hình: hai cột vẫn phải đọc được, không được cắt nội dung hay làm mất hành động.

**Mục tiêu không phải kéo giãn mọi thứ khi có nhiều pixel.** Mục tiêu là tổ chức **thứ bậc thông tin, tương tác và trạng thái** hợp lý trong mọi không gian ứng dụng có thể nhận.

### 1.1. Phân biệt responsive và adaptive

| Cách tiếp cận | Trọng tâm | Ví dụ |
| --- | --- | --- |
| **Responsive** | Thành phần co giãn, xuống hàng và phân bổ khoảng trống theo constraints | Form đổi từ hai ô cùng hàng thành hai hàng khi thiếu chỗ |
| **Adaptive** | Chuyển sang mẫu bố cục/điều hướng khác khi không gian hoặc khả năng thay đổi | Điện thoại dùng một vùng nội dung; tablet dùng list–detail |
| **Posture-aware** | Xem xét hình dạng/gập/bản lề của thiết bị khi phân chia nội dung | Đặt danh sách một bên bản lề và chi tiết bên còn lại |
| **Accessible** | Nội dung và thao tác vẫn sử dụng được với các khả năng và thiết lập trợ năng | Văn bản phóng to không bị cắt; VoiceOver đọc đúng thứ tự |

Trong thực tế, một màn hình tốt thường kết hợp cả bốn. **Breakpoint chỉ là một công cụ**, không tự quyết định một giao diện tốt.

### 1.2. Những giả định nguy hiểm

Không nên dựa vào:

- **“Tablet luôn rộng”**: tablet có thể chạy app trong một cửa sổ rất hẹp.
- **“Điện thoại luôn một cột”**: một điện thoại gập khi mở có thể có không gian phù hợp cho nhiều vùng.
- **“Landscape nghĩa là tablet”**: landscape chỉ là hướng tại thời điểm đó; thiết bị và cửa sổ vẫn có thể hẹp.
- **“Kích thước màn hình bằng kích thước app”**: system bars, cutout, cửa sổ đa nhiệm và inset làm giảm vùng khả dụng.
- **“Có đủ độ rộng là hiển thị hai cột được”**: chữ lớn, bản lề, bàn phím hoặc chiều cao thấp có thể khiến hai cột trở nên kém dùng.
- **“Chuyển bố cục là khởi động lại nghiệp vụ”**: dữ liệu đang nhập, lựa chọn phiếu và outbox không được biến mất khi cửa sổ đổi kích thước.

## 2. Đơn vị đo và nguồn thông tin bố cục

### 2.1. Pixel vật lý không phải đơn vị quyết định UI

Android thường sử dụng **dp** cho kích thước layout và **sp** cho cỡ chữ, có xét mật độ màn hình và thiết lập người dùng. iOS/SwiftUI thường sử dụng **point** cùng hệ thống Dynamic Type và layout constraints. Không lấy số pixel của ảnh chụp màn hình chia theo một tỉ lệ cứng rồi kết luận cần hai cột.

| Dữ liệu | Dùng để làm gì? | Điều cần tránh |
| --- | --- | --- |
| **Window width/height khả dụng** | Chọn mẫu điều hướng và phân chia cột | Lấy screen width vật lý thay vì window thực |
| **Constraints của container** | Xác định một thành phần con thực sự được cấp bao nhiêu chỗ | Cho rằng container luôn bằng toàn window |
| **Density/scale** | Quy đổi kích thước vật lý sang đơn vị bố cục thích hợp | Đặt kích thước bằng px tuyệt đối |
| **Font scale/Dynamic Type** | Tính khả năng đọc và reflow | Dùng fixed height khiến chữ bị cắt |
| **System insets/safe area** | Tránh che nội dung bởi status/navigation bars hoặc cutout | Cộng padding hai lần hoặc bỏ qua insets |
| **Window posture/folding features** | Tránh đặt nội dung quan trọng qua bản lề | Suy ra vị trí bản lề chỉ từ tỉ lệ màn hình |
| **Input capabilities** | Hỗ trợ keyboard, trackpad, mouse, touch | Thiết kế chỉ có thao tác chạm/hover |

### 2.2. Window size class là một mức trừu tượng

Thay vì kiểm tra tên model thiết bị, có thể phân nhóm cửa sổ theo các lớp độ rộng như:

| Lớp không gian | Ý nghĩa thiết kế thường gặp | Ứng dụng Field Inspection |
| --- | --- | --- |
| **Compact** | Không gian hẹp, ưu tiên từng tác vụ chính | Danh sách hoặc chi tiết một thời điểm |
| **Medium** | Có thêm không gian nhưng chưa chắc đủ cho hai vùng đọc thoải mái | Có thể dùng navigation rail và nội dung linh hoạt |
| **Expanded** | Có đủ chỗ để cân nhắc nhiều vùng | List–detail, hoặc form và hướng dẫn đặt cạnh nhau |

Trên Android, **window size classes** và những thư viện Compose adaptive giúp mô hình hóa không gian cửa sổ. Trên iOS/iPadOS, **horizontalSizeClass/verticalSizeClass**, constraints và các container như **NavigationSplitView** hỗ trợ cùng mục đích nhưng **không phải API một-một** với Android.

Các ngưỡng như khoảng **600 dp** hoặc **840 dp** thường xuất hiện trong ví dụ phân loại độ rộng Android, nhưng **không là luật cứng** cho mọi layout, phiên bản thư viện hay loại nội dung. Hãy dùng phân loại do thư viện/framework đang chọn cung cấp và kiểm tra chiều rộng hữu ích của chính component. Với một form có hai bảng phức tạp, ngưỡng cần hai vùng có thể lớn hơn một danh sách đơn giản.

### 2.3. Window nhỏ dù thiết bị lớn

Một tablet trong split-screen có thể cấp cho ứng dụng chiều rộng tương tự điện thoại. Khi người dùng kéo ranh giới đa nhiệm hoặc thay đổi cửa sổ, **bố cục cần thay đổi trong lúc app đang hoạt động**, không chỉ khi khởi chạy.

Trên iPadOS, các chế độ đa nhiệm/cửa sổ tùy model và phiên bản hệ thống có thể làm khung nội dung thay đổi. Với Android, split-screen, freeform và cửa sổ trên màn hình ngoài cũng làm giả định về kích thước thiết bị không còn hữu ích.

## 3. Thiết kế theo nội dung và hành vi, không chỉ breakpoint

Một breakpoint tốt nên xuất phát từ câu hỏi **“nội dung này cần tối thiểu bao nhiêu chỗ để sử dụng được?”** thay vì “model nào đang chạy?”.

### 3.1. Xác định độ rộng hữu ích cho từng vùng

Giả sử một màn hình có:

- Danh sách: cần hiển thị tên thiết bị, mã phiếu, trạng thái và mục được chọn.
- Chi tiết: cần form ghi chú, ảnh minh chứng và hành động Lưu nháp/Hoàn tất.
- Điều hướng: thanh tab, rail hoặc drawer theo không gian.

Khi quyết định hai vùng, phải trừ khoảng trống thực sự dùng bởi:

\[
W_{\mathrm{available}} =
W_{\mathrm{container}}
- W_{\mathrm{insets}}
- W_{\mathrm{navigation}}
- W_{\mathrm{spacing}}
- W_{\mathrm{hinge\;unusable}}
\]

Đây là biểu thức khái niệm; **không trừ hai lần inset** nếu hệ thống layout đã áp dụng chúng và không trừ toàn bộ nếp gấp khi nó không làm mất không gian thực. Dữ liệu từ framework nên là nguồn chuẩn cho constraints và folding feature.

Nếu một vùng danh sách có độ rộng quá nhỏ để hiển thị nhãn hoặc vùng chi tiết không đủ chỗ cho form, chuyển về một vùng sẽ tốt hơn **cố duy trì hai vùng chỉ vì window thuộc lớp expanded**.

### 3.2. Chọn bố cục cho ba tình huống

| Điều kiện thực tế | Bố cục có thể chọn | Cách người dùng thao tác |
| --- | --- | --- |
| Cửa sổ hẹp hoặc chữ phóng lớn khiến hai cột chật | Một vùng | Chạm hàng → sang màn hình chi tiết → Back về danh sách |
| Cửa sổ vừa, cần diện tích cho nội dung | Một vùng + navigation rail hoặc form co giãn | Điều hướng chính giữ ở mép, detail chiếm phần còn lại |
| Cửa sổ rộng, hai vùng đủ thoải mái | Hai vùng list–detail | Chọn hàng cập nhật detail, không cần pop màn hình |
| Cửa sổ rộng nhưng có bản lề chia đôi | Phân vùng theo hinge/posture khi phù hợp | Mỗi vùng tránh nếp gấp/bản lề |
| Chiều cao thấp, bàn phím ảo đang mở | Nội dung cuộn, hành động nằm trong vùng có thể tiếp cận | Không để nút Lưu bị che |

### 3.3. Progressive disclosure

Trên điện thoại, chỉ hiển thị những thao tác quan trọng và để thông tin phụ ở phần chi tiết. Trên tablet, không nhất thiết phải nhồi tất cả lên cùng một màn hình; nên **tăng ngữ cảnh** khi có không gian, ví dụ danh sách bên trái giúp chuyển nhanh giữa phiếu và phần chi tiết bên phải cho phép so sánh.

Nội dung có thứ bậc tốt vẫn cần:

- Tiêu đề và thông tin định danh phiếu rõ.
- Trạng thái lưu local và trạng thái đồng bộ tách biệt.
- Hành động chính có vị trí dễ tìm.
- Những lỗi validation được liên kết với trường tương ứng.
- Mốc cuộn/focus và lựa chọn hiện tại không tự thay đổi khi chuyển bố cục.

## 4. Thiết kế list–detail một vùng và hai vùng

**List–detail** là mẫu thích hợp cho email, ghi chú, quản lý phiếu, thư viện tài liệu và dashboard quản trị. Điểm cốt lõi là **một danh tính nội dung được chọn**, được trình bày theo hai cách khi không gian đổi.

### 4.1. Bố cục compact

~~~text
+-----------------------------+
| Điều hướng / Danh sách phiếu |
|-----------------------------|
| EQ-204     Chờ đồng bộ      |
| EQ-310     Đã lưu          |
| EQ-502     Cần xử lý       |
|-----------------------------|
| Tab hoặc hành động chính    |
+-----------------------------+

Chọn EQ-204:

+-----------------------------+
| < Danh sách | Phiếu EQ-204 |
|-----------------------------|
| Ghi chú                     |
| [Nội dung đang nhập ...]    |
| Ảnh minh chứng              |
| [Lưu nháp] [Hoàn tất]       |
+-----------------------------+
~~~

### 4.2. Bố cục expanded

~~~text
+------------------+----------------------------------+
| Danh sách phiếu  | Phiếu EQ-204                     |
|------------------|----------------------------------|
| EQ-204  [chọn]   | Ghi chú                          |
| EQ-310           | [Nội dung đang nhập ...]         |
| EQ-502           | Ảnh minh chứng                   |
|                  | [Lưu nháp] [Hoàn tất]             |
+------------------+----------------------------------+
~~~

Hai bố cục phải dùng **cùng draft ID**, cùng repository và cùng nguyên tắc lưu. Không tạo hai bản sao dữ liệu độc lập vì hiện tại đang có hai cột.

### 4.3. Quy tắc điều hướng khi số cột thay đổi

1. **Compact → Expanded:** nếu người dùng đang mở chi tiết EQ-204, hiển thị danh sách và chi tiết **EQ-204** cùng lúc.
2. **Expanded → Compact:** nếu EQ-204 đang được chọn, giữ chi tiết EQ-204 ở foreground khi đó là ngữ cảnh hợp lý; Back đưa về danh sách.
3. **Không có phiếu nào được chọn:** expanded có vùng trạng thái trống/hướng dẫn, thay vì tự động chọn phiếu đầu khiến người dùng mất ngữ cảnh.
4. **Phiếu đang nhập chưa lưu:** không xóa hoặc tạo mới form chỉ vì điều kiện twoPane thay đổi.
5. **Phiếu bị xóa hoặc quyền bị thu hồi:** xử lý selection không còn hợp lệ; không giữ mã phiếu cũ và hiển thị dữ liệu riêng tư sai.

### 4.4. Một state owner cho selection

~~~mermaid
flowchart TD
    EVT["Chọn phiếu / Back / Resize"] --> OWNER["Navigation + UI state owner"]
    OWNER --> ID["selectedDraftId ổn định"]
    ID --> LAYOUT{"Không gian hiện tại"}
    LAYOUT -->|Compact| ONE["Một vùng: list hoặc detail"]
    LAYOUT -->|Expanded| TWO["Hai vùng: list + detail"]
    ID --> REPO["Repository đọc phiếu"]
    REPO --> ONE
    REPO --> TWO
~~~

**Không biến sự kiện resize thành sự kiện tạo phiếu hoặc tải lại toàn bộ dữ liệu nghiệp vụ không cần thiết.** Layout là đầu ra của constraints và state; dữ liệu có chủ sở hữu riêng.

## 5. Jetpack Compose: ví dụ giao diện theo độ rộng container

Với Compose, có thể dùng **BoxWithConstraints** để thấy constraints tại một vùng cụ thể. Ví dụ sau dùng một ngưỡng **minh họa 840 dp** để chuyển list–detail sang hai vùng; đây không phải bộ quy tắc sản phẩm hoàn chỉnh.

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class InspectionSummary(
    val id: String,
    val title: String
)

@Composable
fun InspectionWorkspace(
    rows: List<InspectionSummary>,
    selectedId: String?,
    onSelect: (String) -> Unit,
    onBackToList: () -> Unit
) {
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val showTwoPanes = maxWidth >= 840.dp

        if (showTwoPanes) {
            Row(Modifier.fillMaxSize()) {
                InspectionListPane(
                    rows = rows,
                    selectedId = selectedId,
                    onSelect = onSelect,
                    modifier = Modifier.weight(1f)
                )
                Spacer(Modifier.width(12.dp))
                InspectionDetailPane(
                    selectedId = selectedId,
                    modifier = Modifier.weight(1.4f)
                )
            }
        } else if (selectedId == null) {
            InspectionListPane(rows, selectedId, onSelect)
        } else {
            Column {
                Button(onClick = onBackToList) {
                    Text("Về danh sách")
                }
                InspectionDetailPane(selectedId)
            }
        }
    }
}

@Composable
private fun InspectionListPane(
    rows: List<InspectionSummary>,
    selectedId: String?,
    onSelect: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(modifier) {
        items(rows, key = { row -> row.id }) { row ->
            Text(
                text = if (row.id == selectedId) {
                    "Đang chọn: " + row.title
                } else {
                    row.title
                },
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { onSelect(row.id) }
                    .padding(16.dp)
            )
        }
    }
}

@Composable
private fun InspectionDetailPane(
    selectedId: String?,
    modifier: Modifier = Modifier
) {
    Column(modifier.padding(16.dp)) {
        Text(
            if (selectedId == null) {
                "Chọn một phiếu để xem chi tiết"
            } else {
                "Chi tiết phiếu: " + selectedId
            }
        )
    }
}
~~~

### 5.1. Đọc ví dụ đúng phạm vi

- **BoxWithConstraints** cho biết độ rộng được cấp cho **container này**, không tự phát hiện bản lề hoặc phân loại thiết bị.
- **InspectionWorkspace** không sở hữu ID phiếu; selection thuộc owner bên ngoài. Khi đổi từ một vùng sang hai vùng, cùng ID được truyền vào cả hai cách hiển thị.
- **LazyColumn** sử dụng **key=row.id** thay vì index để tránh chuyển state hàng sang phiếu khác khi sắp xếp.
- Phần **InspectionDetailPane** chỉ là placeholder. Form thật cần ViewModel, validation, trạng thái Dirty/Saving/Saved và repository.
- **onBackToList** minh họa điều hướng compact; với ứng dụng thật, dùng Navigation Compose và xử lý back stack/unsaved changes theo quy tắc riêng, không tự tạo một navigation stack thứ hai cho expanded.
- **840 dp** là ngưỡng ví dụ; cần thay bằng thiết kế đã kiểm thử hoặc window size class/adaptive library phù hợp.

Trong sản phẩm có nhiều pane và folding feature, hãy đánh giá những thư viện **Material 3 Adaptive / Compose adaptive navigation**, thay vì tự viết lại toàn bộ quy tắc pane, posture và back handling. Tên API, artifact và điều kiện phiên bản cần kiểm tra theo SDK đang sử dụng.

### 5.2. State không được phụ thuộc vào số vùng

Không nên viết:

~~~text
if twoPane:
    tạo ViewModelTwoPane mới
else:
    tạo ViewModelPhone mới
~~~

nếu hai ViewModel này giữ **hai bản sao nội dung phiếu** không có quy tắc đồng bộ. Màn hình nên dùng **một mô hình dữ liệu và selectedDraftId** chung; các component được hủy/tạo khi đổi bố cục chỉ là biểu diễn.

Nếu form chứa input chưa lưu, chủ sở hữu state cần nằm ở phạm vi phù hợp để việc đổi pane không xóa ghi chú. Với dữ liệu đã commit, repository vẫn là nguồn sự thật; ViewModel không bảo đảm sống qua process death.

## 6. Android: window size class và adaptive navigation

Compose có thể tổ chức giao diện ở nhiều mức:

1. **Mức cửa sổ:** chọn navigation bar, navigation rail hoặc drawer; lựa chọn dạng list–detail theo size class và khả năng máy.
2. **Mức container:** sử dụng constraints/padding thực tế để component co giãn hay xuống hàng.
3. **Mức nội dung:** tránh độ rộng văn bản quá lớn, dùng giới hạn chiều rộng đọc và khoảng cách hợp lý.
4. **Mức trạng thái:** giữ selected ID, vị trí cuộn, draft input và navigation intent khi size class thay đổi.

### 6.1. Navigation bar, rail và drawer

| Mẫu | Khi cân nhắc | Rủi ro |
| --- | --- | --- |
| Bottom navigation bar | Cửa sổ hẹp, ít điểm đến chính | Chiếm chiều cao khi bàn phím mở; cần thử với insets |
| Navigation rail | Cửa sổ đủ rộng, cần tận dụng mép dọc | Chiếm độ rộng của nội dung, không nên dùng nếu pane quá hẹp |
| Permanent navigation drawer | Cửa sổ rất rộng và cấu trúc điều hướng lớn | Làm khu vực chi tiết bị bóp nếu bố cục còn thiếu chỗ |
| Contextual action bar | Các thao tác của một phiếu hoặc vùng được chọn | Không đặt hành động phá hủy nơi dễ bấm nhầm khi đổi bố cục |

Không phải mọi cửa sổ “expanded” đều cần drawer cố định; **nội dung vẫn là yếu tố quyết định**.

### 6.2. Layout chuyển đổi trong khi đang nhập

Trong Android, việc resize hoặc đổi cấu hình có thể khiến Activity bị tạo lại hoặc chỉ kích hoạt cập nhật layout, tùy nền tảng, cấu hình manifest và implementation. Một thiết kế tốt không cần giả định chính xác kiểu chuyển đổi đó để giữ dữ liệu:

- ID phiếu đang mở và một số UI state nhỏ có thể dùng **SavedStateHandle/rememberSaveable** khi hợp đồng phù hợp.
- Bản nháp nghiệp vụ và ảnh được ghi qua **repository/Room/SQLite/tệp** theo mốc lưu.
- Tránh lưu toàn bộ bitmap trong Bundle để “giữ khi xoay”.
- Không gọi API tạo phiếu mới trong composable chỉ vì composable được dựng lại.
- Nếu navigation chuyển từ list sang detail compact, phải giữ back behavior hợp lý sau khi quay về expanded.

### 6.3. Insets, cutout và hệ thống điều hướng

Trên Android, một cửa sổ có thể vẽ **edge-to-edge**; status bar, navigation bar, IME và cutout có thể chồng lên vùng app tùy cấu hình. Dùng hệ thống **WindowInsets** của Compose và Scaffold/insets của component phù hợp để tránh thanh hành động quan trọng bị che.

Các lỗi hay gặp:

- Tự cộng một khoảng top padding dù Scaffold đã đưa content padding phù hợp, làm nội dung bị cách mép quá nhiều.
- Đặt nút Lưu cố định sát cạnh dưới nhưng **bàn phím ảo** mở lên che mất nút.
- Bỏ qua gesture navigation inset khiến thao tác cạnh dưới/cạnh bên khó sử dụng.
- Tính kích thước hai pane từ full-screen width rồi quên trừ rail, spacing hoặc vùng không thể đặt nội dung.

Không có một công thức cộng inset đúng cho mọi container: cần hiểu **ai đang tiêu thụ insets**, component đang cung cấp padding nào và đường layout nội dung thật.

## 7. Android foldable: posture và bản lề là thông tin bổ sung

Một thiết bị gập có thể:

- Đang gập ở vùng màn hình nhỏ.
- Mở phẳng thành màn hình lớn.
- Ở trạng thái **half-opened/tabletop**.
- Dùng hai vùng hiển thị bị ngăn bởi một bản lề hoặc nếp gấp với đặc tính khác nhau.

**Độ rộng window không đủ để suy ra vị trí nếp gấp hoặc việc vùng giữa có thể hiển thị nội dung hay không.** Nếu bố cục hai cột đặt text hoặc nút đúng chỗ bản lề, phần quan trọng có thể khó đọc hoặc không chạm được.

### 7.1. FoldingFeature và WindowLayoutInfo

Android Jetpack WindowManager cung cấp những khái niệm như **WindowLayoutInfo** và **FoldingFeature** để quan sát thông tin về cấu trúc màn hình gập trong cửa sổ được hỗ trợ. Tùy phiên bản thư viện, có các thuộc tính liên quan:

| Thông tin | Ý nghĩa cho layout |
| --- | --- |
| **FoldingFeature.bounds** | Vùng vị trí của fold/hinge trong hệ tọa độ tương ứng |
| **orientation** | Hướng đặc trưng (ngang/dọc), không đồng nghĩa tự động với rotation máy |
| **state** | Chẳng hạn trạng thái mở phẳng hoặc gập một phần ở những API hỗ trợ |
| **isSeparating** | Cho biết đặc trưng chia vùng hiển thị thành các khu vực tách nhau theo hợp đồng API |
| **occlusionType** | Cho biết mức độ che khuất liên quan vùng gập |

Không phải mọi thiết bị đều có FoldingFeature; ngay cả thiết bị gập cũng cần kiểm tra thông tin cho **cửa sổ hiện hành**. Không hardcode “bản lề ở chính giữa” hoặc suy ra từ model name.

### 7.2. Luồng ra quyết định theo posture

~~~mermaid
flowchart TD
    W["Nhận constraints + window layout info"] --> F{"Có folding feature phù hợp?"}
    F -->|Không| S["Bố cục theo size class và nội dung"]
    F -->|Có| SEP{"Có vùng separating/occluding?"}
    SEP -->|Có| REGION["Tách pane theo vùng hữu ích, tránh hinge"]
    SEP -->|Không| P["Kiểm tra fold state và khả năng đọc"]
    P --> S
    REGION --> H{"Hinge ngang, chiều cao chia vùng?"}
    H -->|Có| TOP["Top/bottom theo use case, ví dụ preview trên và controls dưới"]
    H -->|Không| SIDE["List/detail ở hai phía nếu đủ chỗ"]
    S --> QA["Kiểm thử gesture, focus, reflow"]
    TOP --> QA
    SIDE --> QA
~~~

Sơ đồ là **quy trình phân tích**, không thay thế quy tắc của adaptive layout library. Khi có fold nhưng không chia vùng, vẫn cần kiểm thử xem text, drag gesture hoặc nút có bị ảnh hưởng bởi đường gập vật lý hay không.

### 7.3. Tabletop không có nghĩa luôn đặt điều khiển phía dưới

Ở trạng thái half-opened với bản lề ngang, một ứng dụng họp video có thể đặt preview phía trên và điều khiển phía dưới. Nhưng với **Field Inspection**:

- Nếu người dùng chụp ảnh thiết bị, preview có thể nằm ở một vùng và điều khiển chụp ở vùng kia khi trải nghiệm đủ thuận tiện.
- Nếu nhập phiếu dài, **chỉ vì máy ở tabletop** không bắt buộc chia form thành hai nửa khó cuộn.
- Nếu bàn phím vật lý hoặc IME xuất hiện, cần đánh giá lại vùng có thể nhập và thứ tự focus.

Chỉ chọn split-pane theo posture khi nó phục vụ tác vụ và phù hợp diện tích thật.

### 7.4. Cẩn trọng hệ tọa độ

**bounds** của folding feature không nên được áp dụng trực tiếp vào một View con mà không kiểm tra hệ tọa độ. Window, container và inset có thể có gốc tọa độ khác nhau. Khi tự dựng layout hinge-aware, cần chuyển đổi tọa độ chính xác hoặc dùng component hỗ trợ sẵn.

Không tự chia cửa sổ bằng hai phần đúng 50% và bỏ qua chiều rộng thực của hinge. Với fold không che khuất, việc trừ không gian cần dựa trên tính chất thật của feature.

### 7.5. Continuity khi gập/mở

Người dùng có thể bắt đầu ghi chú khi máy gập, mở màn hình và tiếp tục cùng phiếu. Yêu cầu:

1. **Giữ cùng draft ID** khi layout thay đổi.
2. **Không mất nội dung đã nhập** chỉ vì pane cũ bị hủy/tái tạo.
3. **Không tự gửi trùng** thao tác chỉ vì event layout mới.
4. Duy trì mốc cuộn và focus nếu có thể, nhưng không ép focus vào thành phần bị ẩn trong bố cục mới.
5. Khôi phục ảnh/đính kèm theo repository thay vì giữ bitmap lớn trong một Composable.

Nếu hệ thống tạo lại Activity hoặc kết thúc process ở nền, state UI nhỏ và kho dữ liệu bền vững phải cùng tham gia quy trình khôi phục.

## 8. SwiftUI trên iPad: NavigationSplitView và môi trường

**SwiftUI** có các container khai báo giúp giao diện thích ứng theo ngữ cảnh. Với ứng dụng có danh sách và chi tiết, **NavigationSplitView** là lựa chọn tự nhiên để xem xét trước khi tự viết toàn bộ breakpoint:

~~~swift
import SwiftUI

struct Inspection: Identifiable, Hashable {
    let id: UUID
    let title: String
}

struct InspectionWorkspace: View {
    let records: [Inspection]
    @State private var selectedID: Inspection.ID?

    var body: some View {
        NavigationSplitView {
            List(records, selection: $selectedID) { record in
                Text(record.title)
                    .tag(record.id)
            }
            .navigationTitle("Phiếu kiểm tra")
        } detail: {
            if let selectedID,
               let record = records.first(
                   where: { $0.id == selectedID }
               ) {
                VStack(alignment: .leading) {
                    Text(record.title)
                        .font(.title2)
                    Text("Chi tiết phiếu")
                }
                .padding()
            } else {
                ContentUnavailableView(
                    "Chọn một phiếu",
                    systemImage: "doc.text"
                )
            }
        }
    }
}
~~~

Ví dụ dùng **ContentUnavailableView**, phù hợp các phiên bản hệ điều hành có API đó; khi hỗ trợ iOS cũ hơn, thay bằng một trạng thái trống tự dựng phù hợp deployment target. Các kiểu **Inspection** và **selectedID** ở đây phục vụ demo, không thay thế ID từ database hoặc routing thực.

**NavigationSplitView** hỗ trợ tổ chức sidebar/detail và có khả năng thích ứng theo không gian/thiết bị mà SwiftUI quản lý. Hành vi presentation, danh sách selection, việc thu gọn column và Back cụ thể cần kiểm thử trên những phiên bản iPadOS/iOS được hỗ trợ. Không coi nó là một lời hứa luôn hiển thị hai cột trên mọi iPad.

### 8.1. Size class không thay cho mọi constraints

SwiftUI có thể đọc môi trường:

~~~swift
struct ResponsiveHeader: View {
    @Environment(\.horizontalSizeClass) private var widthClass
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        VStack(alignment: .leading) {
            Text("Phiếu kiểm tra")
                .font(.title)
            Text(widthClass == .compact
                 ? "Không gian hẹp"
                 : "Có thêm không gian")
                .font(.subheadline)
        }
    }
}
~~~

Ở ví dụ này, **dynamicTypeSize** được đọc để nhấn mạnh đầu vào trợ năng, nhưng chưa dùng trong nhánh layout. Trong thực tế, độ rộng phân loại có thể không phản ánh **chiều rộng thật của một View con**. Một panel đặt trong sheet hoặc vùng bên cạnh một sidebar có thể hẹp dù cửa sổ tổng thể rộng.

Khi cần đo constraints của container, sử dụng các API layout phù hợp của SwiftUI như **GeometryReader**, **ViewThatFits**, những layout container linh hoạt hoặc custom Layout ở các phiên bản có hỗ trợ.

### 8.2. ViewThatFits và cách reflow một nhóm điều khiển

Một ví dụ minh họa layout tự chọn dạng hàng hoặc cột:

~~~swift
struct DraftActions: View {
    let save: () -> Void
    let submit: () -> Void

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack {
                actionButtons
            }
            VStack {
                actionButtons
            }
        }
    }

    @ViewBuilder
    private var actionButtons: some View {
        Button("Lưu nháp", action: save)
        Button("Hoàn tất", action: submit)
    }
}
~~~

Đây là ví dụ ý tưởng. **ViewThatFits** đánh giá cách bố trí nào phù hợp không gian theo đề xuất kích thước; không nên coi nó thay thế toàn bộ kiểm thử Dynamic Type. Khi dùng action group, có thể cần xử lý nhãn dài, chiều cao có hạn, thứ tự hành động và accessibility riêng. Các API layout có điều kiện hỗ trợ theo deployment target.

Một giải pháp khác là **AnyLayout** chọn HStackLayout/VStackLayout khi condition được tính phù hợp; cần giữ các subview có identity ổn định nếu không muốn mất state.

### 8.3. GeometryReader: dùng có mục đích

**GeometryReader** hữu ích khi thật sự cần kích thước hoặc tọa độ vùng được cấp, nhưng nó cũng ảnh hưởng đề xuất kích thước layout. Nếu dùng để bao mọi View và đặt frame bằng một phần trăm màn hình vật lý, UI có thể khó xử lý chữ lớn, safe area và phân vùng.

Một cách phân tích đúng:

~~~text
width do container cung cấp
  -> trừ padding/safe area đã được xử lý theo vị trí thực
  -> xác định chiều rộng tối thiểu của từng nhóm nội dung
  -> chọn bố cục hàng/cột hoặc split view
  -> kiểm thử với Dynamic Type và nội dung dài
~~~

Không dùng **UIScreen.main.bounds.width** làm nguồn kích thước duy nhất cho một View trong cửa sổ iPad có thể thay đổi kích thước.

## 9. UIKit và các khả năng mở rộng trên iPad

Trong ứng dụng UIKit, **UISplitViewController** hỗ trợ mẫu sidebar/list/detail khi phù hợp. **Trait collections**, **size classes**, view constraints và safe area cho phép cập nhật bố cục theo thay đổi môi trường.

Không nhất thiết phải chuyển toàn bộ UIKit sang SwiftUI chỉ để làm tablet layout; có thể tổ chức:

- Navigation hierarchy có state owner rõ.
- UISplitViewController hoặc container theo nhu cầu.
- Auto Layout constraints ưu tiên/min/max phù hợp.
- Khả năng collapse/expand và quy tắc chọn màn hình khi cửa sổ thu hẹp.
- Tham chiếu bản ghi bằng ID, không bằng index của hàng trong bảng.

Khi ứng dụng hỗ trợ external display, nhiều window scene hoặc chế độ đa nhiệm, mỗi scene có thể được cấp kích thước khác nhau. State tương tác như selection, vị trí cuộn và panel đang mở có thể theo **scene**, còn repository và dữ liệu đã lưu thuộc tầng bền vững theo kiến trúc.

### 9.1. Không gộp tất cả cửa sổ vào một singleton selection

Trên iPad có thể có hai cửa sổ Field Inspection:

~~~text
Scene A: đang xem phiếu EQ-204
Scene B: đang xem phiếu EQ-310
~~~

Nếu toàn ứng dụng chỉ có biến singleton **selectedDraftId**, chọn EQ-310 ở Scene B có thể khiến Scene A tự nhảy sang cùng phiếu. Cần xác định **scene-scoped navigation state** và **shared domain repository**:

| Dữ liệu | Phạm vi phù hợp |
| --- | --- |
| Phiếu đang chọn ở Scene A | Scene A |
| Phiếu đang chọn ở Scene B | Scene B |
| Nội dung phiếu EQ-204 đã lưu | Repository dùng chung theo thiết kế |
| Trạng thái đồng bộ EQ-204 | Outbox/backend, không theo window |
| Draft đang sửa ở hai scene | Có version/concurrency control để tránh ghi đè |

**Nhiều scene không tự tạo concurrency an toàn.** Nếu hai cửa sổ chỉnh cùng bản ghi, cần optimistic locking, merge rule hoặc cảnh báo conflict theo nghiệp vụ.

## 10. Bàn phím, trackpad, chuột và thao tác đa phương thức

Tablet thường dùng được bàn phím vật lý, trackpad hoặc chuột. Giao diện chỉ được thiết kế cho chạm có thể gây khó sử dụng khi nhập nhiều hoặc chọn nhiều phiếu.

### 10.1. Bàn phím và focus

Người dùng có thể mong đợi:

- **Tab/Shift+Tab** chuyển focus theo thứ tự hợp lý.
- **Enter/Space** kích hoạt nút đang focus, tùy component.
- Shortcut phù hợp như tìm kiếm, lưu hoặc chuyển vùng khi thiết kế/SDK hỗ trợ.
- Có thể quay lại list từ detail mà không cần chạm màn hình.
- Khi mở bàn phím, không làm trường đang nhập hoặc nút Lưu bị che.

**Không tự phát minh tổ hợp phím hệ thống** trùng chức năng của nền tảng. Shortcut phải dễ khám phá và không phải con đường duy nhất để thực hiện hành động.

### 10.2. Mouse/trackpad và hover

Hover giúp cung cấp phản hồi bổ sung nhưng không nên là điều kiện duy nhất để hiện chức năng thiết yếu. Một nút “Xóa” chỉ xuất hiện khi hover sẽ khó khám phá bằng touch hoặc screen reader; phải có phương án tương đương.

Nên kiểm tra:

| Tương tác | Trên touch | Trên pointer/keyboard |
| --- | --- | --- |
| Chọn phiếu | Chạm hàng | Click/Enter trên hàng focus |
| Mở menu | Nút rõ ràng | Click hoặc phím phù hợp |
| Kéo/di chuyển ảnh | Drag gesture nếu có | Drag/drop hoặc nút thay thế |
| Cuộn danh sách | Vuốt | Wheel/trackpad/keyboard theo hỗ trợ |
| Xóa ảnh | Nút có nhãn đủ lớn | Focus + kích hoạt; không hover-only |

### 10.3. Drag and drop

Trên tablet, kéo tệp ảnh từ ứng dụng khác hoặc sắp xếp ảnh trong phiếu có thể cải thiện UX. Tuy nhiên:

- Không phải mọi nguồn thả đều là dữ liệu an toàn để xử lý ngay.
- Dùng API đọc item/provider và quyền truy cập tệp phù hợp từng nền tảng.
- Kiểm tra loại MIME/UTType, giới hạn kích thước, kiểm soát dung lượng.
- Có đường **Thêm ảnh bằng nút** cho người dùng không drag được.
- Chỉ đánh dấu ảnh đã lưu khi file và metadata được ghi thành công; drag thành công về mặt UI không phải commit dữ liệu.

## 11. Khả năng tiếp cận trong bố cục thích ứng

**Adaptive UI và accessibility phải được thiết kế cùng nhau.** Không nên tạo một bố cục đẹp ở font mặc định rồi coi chữ lớn hoặc screen reader là một bài kiểm tra cuối cùng.

### 11.1. Phóng to chữ và reflow

Khi người dùng tăng cỡ chữ:

- Text có thể chiếm nhiều dòng; không đặt chiều cao cứng cho những vùng chứa nội dung cần đọc.
- Một hàng có hai control có thể phải **xuống cột**.
- Nhãn dài trong tiếng Việt hoặc ngôn ngữ dịch khác cần được hiển thị đầy đủ hoặc có chiến lược cụ thể.
- Thanh nút ở cuối form phải còn truy cập được khi bàn phím mở.
- Hai pane đủ rộng ở font thường có thể không còn đủ rộng ở font lớn; thay đổi số pane khi cần.

**Điện thoại, tablet và màn hình gập đều có thể dùng cỡ chữ lớn**. Không suy ra người dùng có tablet thì có thể đặt chữ nhỏ hơn.

### 11.2. Vùng chạm và khoảng cách

Theo hướng dẫn thiết kế nền tảng thường dùng, mục tiêu chạm trên Android nên có vùng tương tác khoảng **48 × 48 dp**, còn trên Apple thường có mục tiêu khoảng **44 × 44 pt** khi phù hợp. Đây là nguyên tắc thiết kế thao tác, không phải lời khẳng định mọi icon vật lý phải có kích thước ấy.

Ví dụ một icon dấu ba chấm có thể nhỏ về mặt hiển thị nhưng cần **vùng hit target** đủ rộng và cách xa hành động phá hủy nguy hiểm. Trên tablet, khoảng trống dồi dào không phải lý do làm control khó chạm.

### 11.3. Thứ tự đọc của TalkBack và VoiceOver

Ở chế độ hai pane, screen reader cần có thứ tự duyệt hợp lý:

1. Nhận diện tiêu đề và vùng điều hướng.
2. Duyệt danh sách với thông tin đủ nhận biết phiếu.
3. Chuyển sang chi tiết của phiếu được chọn khi người dùng yêu cầu.
4. Đọc validation error gần trường nhập tương ứng.
5. Không lặp cùng một nhãn “Đã lưu” ở nhiều vị trí gây nhiễu.

**Thứ tự visual không luôn trùng thứ tự semantic/accessibility.** Khi bố cục chuyển từ một sang hai pane, phải kiểm tra thực tế bằng TalkBack và VoiceOver, không chỉ bằng mắt.

### 11.4. Semantics và nhãn có ngữ cảnh

Trong Compose, một hàng có nhiều thông tin cần nhãn hoặc semantics đủ rõ. Ví dụ:

~~~kotlin
@Composable
fun InspectionOpenButton(
    title: String,
    onOpen: () -> Unit
) {
    Button(onClick = onOpen) {
        Text("Mở phiếu: " + title)
    }
}
~~~

Nút có nhãn **“Mở phiếu: EQ-204”** rõ hơn nút chỉ ghi “Mở” lặp đi lặp lại trong danh sách nếu screen reader liệt kê các nút.

Trong SwiftUI, có thể bổ sung **accessibilityLabel, accessibilityHint, accessibilityValue** khi cần:

~~~swift
Button("Mở phiếu") {
    openInspection()
}
.accessibilityLabel("Mở phiếu EQ-204")
.accessibilityHint("Hiển thị chi tiết phiếu đã chọn")
~~~

Đoạn ví dụ giả định có hàm **openInspection()** do app cung cấp. Không thêm nhãn accessibility dài dòng cho mọi phần tử nếu nhãn hiện có đã đủ; cũng không dùng nó để che một UI thiếu văn bản rõ ràng.

### 11.5. Focus khi chuyển bố cục

Trạng thái focus có thể đổi khi:

- List/detail chuyển từ hai vùng về một vùng.
- Sheet/modal mở hoặc đóng.
- Một trường bị ẩn do breakpoint.
- Người dùng chọn một phiếu khác bằng bàn phím.

Không giữ focus trên View không còn tồn tại rồi để bàn phím hoặc screen reader “kẹt”. Khi cần, chuyển focus tới **tiêu đề chi tiết hoặc control tương ứng còn hiển thị** theo hỗ trợ của framework, nhưng tránh giành focus bất ngờ khi người dùng đang nhập.

### 11.6. Màu sắc, chuyển động và định hướng

- Không dùng **chỉ màu** để biểu thị trạng thái: thêm nhãn “Chờ đồng bộ”, biểu tượng có semantics và text phù hợp.
- Kiểm tra **độ tương phản** theo các tiêu chí accessibility mà sản phẩm áp dụng, đặc biệt ở dark mode và trạng thái disabled.
- Tôn trọng **reduced motion** khi animation chuyển giữa pane có thể gây khó chịu; vẫn giữ tín hiệu thay đổi trạng thái.
- Hỗ trợ **RTL** và bản địa hóa khi sản phẩm có ngôn ngữ tương ứng; không hardcode “trái luôn là list” mà bỏ qua hướng đọc.
- Không khóa orientation chỉ để tránh sửa layout nếu không có lý do nghiệp vụ/thiết bị chuyên dụng đã được đánh giá.

## 12. Form nhập liệu dài trên tablet

Một tablet có thể hiển thị nhiều trường cùng lúc, nhưng form dài không nên biến thành một bảng nhập với chữ nhỏ và focus khó theo dõi.

### 12.1. Chọn một hay hai cột trường nhập

| Trường hợp | Cách đặt nội dung |
| --- | --- |
| Hai trường ngắn, có liên hệ và đủ khoảng trống | Có thể đặt cùng hàng |
| Ghi chú dài hoặc hướng dẫn chi tiết | Ưu tiên vùng có chiều rộng đọc phù hợp |
| Validation error dài | Cho phép nhiều dòng và nằm sát trường |
| Ảnh minh chứng | Grid linh hoạt theo số cột; mỗi item có thao tác mở/xóa rõ |
| Chữ rất lớn | Chuyển về một cột để giữ khả năng đọc |
| Bàn phím mở, chiều cao ít | Cuộn tới trường focus; không che trạng thái lưu |

Một form hai cột không nên có thứ tự tab/đọc nhảy khó đoán. Nếu các trường có thứ tự nghiệp vụ, xác định luồng focus và semantic traversal theo cấu trúc logic.

### 12.2. Giới hạn độ rộng văn bản

Trên tablet rộng, một đoạn hướng dẫn dài chạy liên tục hết chiều ngang màn hình có thể khó đọc. Nên đặt **max width** hợp lý cho những vùng văn bản/form, căn chỉnh nhất quán và dùng khoảng trống cho ngữ cảnh chứ không kéo dài dòng vô hạn.

Không cần một giá trị max width áp dụng toàn bộ module: form, gallery ảnh, bản đồ và bảng số liệu có nhu cầu khác nhau.

## 13. Hiệu năng khi vùng hiển thị lớn và thay đổi liên tục

Tablet có thể hiển thị nhiều item hơn trong cùng một khung hình, đồng thời cửa sổ bị resize liên tục. Nếu code thực hiện một truy vấn database, decode toàn bộ ảnh hoặc tải lại cả danh sách mỗi lần kích thước đổi, giao diện có thể giật dù đã chia pane hợp lý.

### 13.1. Các nguồn chi phí phổ biến

| Nguồn chi phí | Dấu hiệu | Giải pháp cần đánh giá |
| --- | --- | --- |
| Decode ảnh độ phân giải gốc cho thumbnail | RAM tăng, cuộn gallery giật | Dùng kích thước ảnh phù hợp vùng hiển thị, cache có giới hạn |
| Render toàn bộ danh sách nhiều nghìn phiếu | Tạo nhiều item không cần thiết | LazyColumn/LazyVGrid/List và virtualization theo toolkit |
| Gọi API khi cửa sổ đổi size | Request trùng, dữ liệu nhảy trạng thái | Tách event resize khỏi tác vụ load; cache/repository theo ID |
| Tính lại filter/sort nặng trong render | Gõ tìm kiếm bị khựng | State dẫn xuất có cache hoặc tính trong model/repository |
| Hai pane tự tải cùng một phiếu độc lập | I/O trùng, trạng thái khác nhau | Một source of truth, stream repository dùng chung |
| Hoạt ảnh chuyển layout phức tạp | Frame chậm khi gập/mở | Giảm chi phí layout, thử reduced motion |
| Tham số/key không ổn định | Item reset focus/animation | Stable business ID và state snapshot |
| Layout cố định phải đo lại nhiều lần | Giao diện giật hoặc clipping | Dùng constraints hợp lý, tránh lồng layout đo không cần thiết |

### 13.2. Lazy không có nghĩa mọi chi phí tự biến mất

**LazyColumn** trên Compose hoặc **List/LazyVGrid** trong SwiftUI có thể hạn chế số phần tử cần dựng cùng lúc, nhưng:

- Image loader vẫn phải cấu hình kích thước/caching.
- Item phải có ID ổn định.
- Filtering hoặc sorting cả bộ dữ liệu có thể vẫn tốn CPU trước khi render.
- Nếu một hàng gọi network API mỗi lần hiển thị, virtualization có thể khiến side effect lặp khi scroll.
- Khi chữ lớn, chiều cao item thay đổi; cần kiểm tra vị trí cuộn và focus.

**Không dùng sự kiện đánh giá lại UI để tự động “lưu phiếu” hoặc “gửi phiếu”**, vì việc đổi size/zoom có thể kích hoạt nhiều lần không liên quan ý định nghiệp vụ.

### 13.3. Đo đúng thao tác

Với Android, có thể dùng **Layout Inspector**, profiler và những công cụ đo frame/jank như System Trace/Perfetto phù hợp. Với iOS/iPadOS, dùng **Xcode Instruments**, Time Profiler và công cụ SwiftUI tương ứng theo phiên bản.

Những kịch bản cần đo:

1. Kéo cửa sổ từ hẹp sang rộng liên tục.
2. Mở/đóng foldable khi form có ảnh.
3. Nhập tìm kiếm trong danh sách lớn.
4. Cuộn trong gallery khi font scale lớn.
5. Chuyển selection giữa nhiều phiếu ở giao diện hai vùng.
6. Mở bàn phím và xoay màn hình.

**Không điền số đo giả** vào báo cáo. Ghi thiết bị/runtime, build type, số phiếu, trạng thái cache và thời gian frame thực tế để so sánh trước/sau.

## 14. Bảo toàn state khi chuyển giữa một và hai vùng

Màn hình thay đổi kích thước là **thay đổi cách trình bày**, không phải yêu cầu hủy form, đăng xuất hoặc gửi lại dữ liệu.

### 14.1. Những trạng thái có phạm vi khác nhau

| Dữ liệu | Phạm vi nên cân nhắc | Vì sao |
| --- | --- | --- |
| selectedDraftId | Destination/scene navigation state | Một cửa sổ có thể xem phiếu khác cửa sổ kia |
| Tab, filter, vị trí cuộn | UI/scene state | Phục hồi trải nghiệm, không nhất thiết là nghiệp vụ |
| Text đang nhập chưa commit | Screen model/editor state | Không được mất chỉ vì pane được dựng lại |
| Nội dung phiếu đã lưu | Repository/database/tệp | Tồn tại qua process death khi commit thành công |
| Trạng thái outbox | Repository bền vững | Không phụ thuộc màn hình đang mở hay không |
| Server ack version | Backend và bản sao local hợp lệ | Không suy ra từ window width |
| Camera permission | API permission của OS | Có thể bị thay đổi ở Settings, không giữ cờ cũ vô thời hạn |

### 14.2. Hai dạng mất state

**Mất state khi chỉ resize:** một component có state cục bộ bị hủy khi layout chuyển từ Row sang NavigationStack hoặc từ một pane sang hai pane. Người dùng nhìn thấy form trống dù process chưa chết. Cần chuyển owner lên phạm vi còn tồn tại hoặc giữ draft buffer trong model phù hợp.

**Mất state khi process death:** toàn bộ object RAM biến mất; dù ViewModel/@StateObject được quản lý tốt trong cùng process, chúng không tự phục hồi dữ liệu chưa ghi. Cần kho local bền vững, saved state cho ID nhỏ và quy trình reload.

Hai lỗi này cần hai nhóm test khác nhau. **Việc dùng một ViewModel không thay thế local commit** và việc ghi database không tự đảm bảo selection UI được khôi phục theo ý muốn.

### 14.3. Hành vi Back khi hai pane xuất hiện

Khi hai pane được hiển thị, chạm một hàng thường **chỉ thay đổi selected ID**, không thêm một destination mới mỗi lần. Khi co về compact, người dùng phải có đường quay lại danh sách.

Nếu ứng dụng sử dụng một back stack cho compact và state selection cho expanded, cần một **chính sách chuyển đổi** rõ:

- Chuyển expanded → compact có thể giữ detail đang hiển thị.
- Back trong compact từ detail có thể về danh sách, không thoát app ngay.
- Chuyển compact → expanded không được pop dữ liệu hoặc xóa bản nháp.
- Khi detail Dirty, thay đổi lựa chọn phiếu là **yêu cầu rời editor**, cần guard/lưu theo chính sách.
- Đừng tạo cùng một màn hình chi tiết ở hai NavHost độc lập với hai bản state.

### 14.4. Một ví dụ state machine

~~~text
state:
  availableLayout = SinglePane | TwoPane
  selectedDraftId = "EQ-204"
  editor = Dirty | Saving | LocalSaved | SaveFailed
  sync = Pending | Syncing | Synced | Conflict

event: WindowResized(newWidth)
  -> cập nhật availableLayout
  -> KHÔNG thay đổi draftId/editor/sync

event: SelectDraft("EQ-310")
  -> nếu editor Dirty:
       hỏi Lưu nháp / Bỏ thay đổi / Ở lại
     nếu Clean:
       selectedDraftId = "EQ-310"

event: SaveSucceeded(revision)
  -> chỉ LocalSaved nếu revision hợp lệ với bản đang hiển thị
~~~

Đây là mô hình khái niệm. Trong ứng dụng thật, **availableLayout** có thể là state dẫn xuất từ constraints thay vì lưu vĩnh viễn; nếu lưu, phải tránh một bản sao kích thước cũ không còn đúng sau resize.

## 15. Ví dụ tình huống: phiếu hiện trường trên tablet và foldable

Giả sử kỹ thuật viên có:

- Danh sách phiếu kiểm tra, gồm **EQ-204, EQ-310, EQ-502**.
- Form ghi chú, lựa chọn tình trạng và ảnh minh chứng.
- Chức năng lưu nháp khi offline.
- Một outbox để gửi khi có mạng và hệ điều hành cho phép.

### 15.1. Trải nghiệm theo không gian

| Kịch bản | Bố cục | Điều người dùng phải giữ được |
| --- | --- | --- |
| Điện thoại ở portrait | Danh sách → chi tiết, một vùng | Phiếu đang chọn và nội dung đã nhập |
| Tablet toàn màn hình | Danh sách bên cạnh chi tiết | Đổi nhanh phiếu, không làm mất form Dirty |
| Tablet split-screen hẹp | Tự thu thành một vùng | Không reset draft ID hay form |
| Foldable mở phẳng | Có thể dùng hai vùng nếu đủ chỗ | Không trigger tạo phiếu mới |
| Foldable có separating hinge | Pane đặt ở vùng phù hợp, không xuyên hinge | Text/nút không bị che bởi hinge |
| Tabletop | Có thể bố trí preview và control theo hai vùng nếu phù hợp | Camera/input vẫn thao tác được |
| Font scale lớn | Form reflow, có thể một vùng dù window rộng | Không cắt nhãn và lỗi validation |
| iPad đa cửa sổ | Mỗi scene có phiếu được chọn riêng | Dữ liệu local chung, không rò nội dung giữa scene |

### 15.2. Trạng thái lưu và đồng bộ không phụ thuộc tablet

~~~mermaid
sequenceDiagram
    actor U as Kỹ thuật viên
    participant UI as UI một/hai vùng
    participant M as State owner
    participant DB as DB + ảnh + outbox
    participant W as Worker/BackgroundTask
    participant API as Backend
    U->>UI: Nhập ghi chú EQ-204
    UI->>M: NotesChanged
    M-->>UI: Dirty
    U->>UI: Mở màn hình rộng/resize
    UI->>M: LayoutChanged
    M-->>UI: Vẫn chọn EQ-204
    U->>UI: Lưu nháp
    UI->>M: SaveClicked
    M->>DB: Commit nội dung và ảnh theo quy trình
    DB-->>M: Thành công
    M-->>UI: LocalSaved
    U->>UI: Hoàn tất
    UI->>M: SubmitClicked
    M->>DB: Ghi operationID vào outbox
    DB-->>M: PendingSync
    M->>W: Yêu cầu cơ hội gửi
    Note over UI,W: Người dùng có thể gập máy hoặc app bị nền
    W->>DB: Đọc công việc đã lưu
    W->>API: Gửi cùng operationID
    alt Backend chấp nhận
        API-->>W: Ack đúng revision
        W->>DB: Ghi Synced
    else Mất phản hồi
        API-->>W: Không chắc đã nhận
        W->>DB: Giữ Pending để đối soát
    end
~~~

Sơ đồ thể hiện **layout change độc lập với save/sync event**. Không gọi repository.save hay enqueueUpload trực tiếp chỉ vì BoxWithConstraints hoặc SwiftUI body được đánh giá lại.

### 15.3. Vì sao cần outbox và idempotency?

Khi app đang ở nền hoặc process bị hệ điều hành kết thúc, task đồng bộ có thể bị trì hoãn hoặc chạy lại. Nếu server đã nhận phiếu nhưng client mất phản hồi, thử lại bằng **mã thao tác cố định** và cơ chế idempotency phía backend giúp tránh tạo phiếu trùng.

Không được hiển thị **Synced** chỉ vì:

- Thiết bị chuyển từ gập sang mở.
- Có Wi-Fi.
- Worker được enqueue.
- Layout trở lại hai cột.
- Người dùng quay lại foreground.

Chỉ phản ánh trạng thái Synced sau **xác nhận backend phù hợp bản dữ liệu đã gửi**.

### 15.4. Quyền camera và đổi bố cục

Khi màn hình camera hoặc picker mở trong lúc thiết bị xoay/gập:

- Kiểm tra quyền theo API nền tảng trước khi truy cập.
- Không tự gọi request permission từ hàm render sau mỗi resize.
- Giữ tham chiếu ảnh qua ID/tệp bền vững, không chỉ giữ bitmap lớn trong RAM.
- Nếu preview được đặt ở một vùng mới, đảm bảo nút chụp/thoát vẫn được thao tác bằng touch và accessibility.
- Nếu người dùng từ chối quyền, form vẫn có phương án tiếp tục mà không crash; không đánh dấu ảnh đã lưu khi chưa có tệp.

## 16. Ma trận kiểm thử thích ứng và khả năng tiếp cận

Không có một chiếc tablet “đại diện cho mọi tablet”. Cần test theo **những chiều điều kiện khác nhau**, ưu tiên các tổ hợp rủi ro:

| Mã | Môi trường/kích thước | Hành động kiểm thử | Kỳ vọng |
| --- | --- | --- | --- |
| ADP-01 | Điện thoại hẹp, portrait | Mở danh sách → phiếu | Một vùng, Back về danh sách |
| ADP-02 | Điện thoại landscape, chiều cao thấp | Mở bàn phím | Trường và nút Lưu còn tiếp cận được |
| ADP-03 | Tablet toàn màn hình | Chọn phiếu A rồi B | Hai vùng, detail cập nhật đúng ID |
| ADP-04 | Tablet split-screen thu hẹp | Kéo cửa sổ nhỏ dần | Chuyển bố cục hợp lý, không mất input |
| ADP-05 | Tablet mở rộng lại | Kéo cửa sổ rộng hơn | Giữ selected draft và vị trí hợp lý |
| ADP-06 | Android foldable đóng → mở | Chuyển posture khi đang nhập | Không tạo phiếu mới, không reset form |
| ADP-07 | Foldable có hinge separating | Xem danh sách/chi tiết | Text/nút không bị che ở hinge |
| ADP-08 | Foldable half-opened | Mở preview camera | UI phản ứng phù hợp với orientation/fold |
| ADP-09 | iPad đa nhiệm cửa sổ hẹp | Mở NavigationSplitView | Collapse/adapt và selection hợp lý |
| ADP-10 | iPad nhiều scene | Scene A xem EQ-204, B xem EQ-310 | Selection riêng, dữ liệu repository nhất quán |
| ADP-11 | Android chữ phóng lớn | Mở form dài | Nhãn/error không bị cắt, thao tác đủ chỗ |
| ADP-12 | iOS Dynamic Type rất lớn | Dùng các nút Lưu/Hoàn tất | Reflow, scroll, không che nút |
| ADP-13 | TalkBack | Duyệt list → detail | Thứ tự đọc, heading, trạng thái đúng |
| ADP-14 | VoiceOver | Duyệt NavigationSplitView | Focus không nhảy sang vùng ẩn |
| ADP-15 | Bàn phím vật lý | Tab/Shift+Tab, kích hoạt nút | Có focus rõ, thứ tự hợp lý |
| ADP-16 | Trackpad/chuột | Click, scroll, mở menu | Không có chức năng hover-only |
| ADP-17 | Drag/drop ảnh | Thả tệp không hợp lệ | Phản hồi lỗi, không commit sai |
| ADP-18 | RTL/localization dài | Đổi hướng đọc/ngôn ngữ | Điều hướng và văn bản không vỡ |
| ADP-19 | Reduced Motion | Resize/mở chi tiết | Không bắt buộc chuyển động gây khó chịu |
| ADP-20 | Dark mode/contrast cao | Xem badge Pending/Synced | Trạng thái không chỉ dựa vào màu |
| ADP-21 | IME + system insets | Nhập cuối form | Không bị che, không padding hai lần |
| ADP-22 | Resize khi đang Saving | Kéo cửa sổ trong lúc save | Không mất/sửa trạng thái commit |
| ADP-23 | Resize khi form Dirty | Chuyển một ↔ hai vùng | Không tự discard hoặc submit |
| ADP-24 | Process restart sau local commit | Mở lại draft | Dữ liệu/ảnh còn từ repository |
| ADP-25 | Backend ack bị mất | Retry sau mở lại | Không tạo phiếu trùng |
| ADP-26 | Thiết bị gần hết dung lượng | Lưu ảnh/form | Thông báo lỗi đúng, không báo Saved giả |
| ADP-27 | Quyền camera bị thu hồi | Quay lại form sau Settings | UI cập nhật quyền, không crash |
| ADP-28 | Danh sách lớn | Cuộn và tìm kiếm | Đo frame/CPU, không jank quá tiêu chí |

### 16.1. Chọn tổ hợp test có giá trị

Nếu chỉ thử từng điều kiện riêng, có thể bỏ lỡ lỗi **font rất lớn trong cửa sổ hẹp kèm bàn phím ảo**. Nên ưu tiên các tổ hợp:

1. **Tablet split-screen + Dynamic Type/Font Scale lớn.**
2. **Foldable half-opened + camera preview + accessibility.**
3. **Hai scene cùng sửa một phiếu + lưu bất đồng bộ.**
4. **Resize liên tục + form Dirty + lỗi ghi database.**
5. **Đổi layout + permission dialog + quay lại màn hình.**
6. **Process restart + outbox PendingSync.**

### 16.2. Simulator/emulator và thiết bị thật

Emulator/Simulator giúp tái hiện nhiều kích thước, orientation, window resize, locale, font scale và một số trạng thái fold được công cụ hỗ trợ. Nhưng các giới hạn thực tế về:

- Bản lề và cảm giác vật lý của fold.
- Bàn phím, trackpad, chuột và cử chỉ.
- Chạy nền, pin, áp lực bộ nhớ.
- Camera, kết nối và chính sách quyền.
- Hiệu năng giải mã ảnh và frame timing.

cần được kiểm tra trên **thiết bị thật** theo mức rủi ro của sản phẩm. Khi kiểm thử trên iPad, cân nhắc các chế độ cửa sổ mà model/iPadOS thực sự hỗ trợ; không giả định mọi iPad có cùng khả năng đa nhiệm.

### 16.3. Tiêu chí đo nên xác định trước

| Hạng mục | Cách kiểm chứng |
| --- | --- |
| Không mất trạng thái | So sánh draft ID, input và repository trước/sau resize |
| Không hiển thị nội dung sai | Selected ID và detail luôn khớp |
| Không che nội dung | Ảnh/screenshot, accessibility focus, IME và hinge |
| Không có tác vụ trùng | Correlation ID cho request và outbox, không log dữ liệu nhạy cảm |
| Độ mượt | Frame timing/jank đo trên thiết bị/build tương đương |
| Khả năng truy cập | TalkBack/VoiceOver, keyboard, font scale, contrast |
| Phục hồi | Phiếu đã commit vẫn đọc được sau process death |

Một test chỉ có kết quả “app không crash” **không chứng minh giao diện sử dụng được hoặc dữ liệu không mất**.

## 17. Sai lầm thường gặp

**“Nếu là tablet, luôn bật hai cột.”** Sai. Cửa sổ tablet có thể hẹp, chữ lớn hoặc bị chia bởi pane khác.

**“Chỉ cần kiểm tra landscape.”** Sai. Hướng màn hình không thay thế constraints và posture.

**“Đủ pixel thì đủ chỗ cho nội dung.”** Sai. Phải xét dp/point, scale, inset, chữ lớn và chiều rộng hữu ích.

**“Window size class đủ để phát hiện bản lề.”** Sai. FoldingFeature có thông tin tách vùng/che khuất riêng.

**“Bản lề luôn ở giữa và luôn che cùng một độ rộng.”** Sai. Phải lấy dữ liệu thực khi API hỗ trợ.

**“Một breakpoint dùng được cho mọi form.”** Sai. Nội dung quyết định ngưỡng thích hợp và khả năng reflow.

**“Chuyển sang hai cột nên tạo ViewModel thứ hai.”** Không cần nếu làm mất nguồn sự thật chung hoặc sinh hai bản form độc lập.

**“Khi đổi bố cục, chọn lại item đầu tiên.”** Có thể làm mất selection/ngữ cảnh và kích hoạt tải sai.

**“Chạy resize là gọi lại API tạo phiếu.”** Sai. Layout update không phải sự kiện nghiệp vụ.

**“NavigationSplitView luôn có hai cột trên iPad.”** Sai. Presentation phụ thuộc không gian và hệ thống.

**“horizontalSizeClass luôn bằng độ rộng View con.”** Sai. Container con có thể hẹp hơn nhiều.

**“GeometryReader giải quyết mọi bài toán layout.”** Sai. Dùng không đúng có thể gây ràng buộc kích thước và khó kiểm soát.

**“Đặt width/height cố định giúp chữ không vỡ.”** Sai. Có thể cắt nội dung khi Dynamic Type/phóng to chữ.

**“Có mouse thì có thể ẩn hành động sau hover.”** Không đủ. Touch, keyboard và screen reader vẫn phải truy cập được.

**“Hai pane nhìn đẹp nghĩa là TalkBack/VoiceOver đọc đúng.”** Sai. Cần kiểm tra semantics, focus và thứ tự thực.

**“Lưu @State/ViewModel sẽ qua mọi lần process death.”** Sai. Chỉ dữ liệu nghiệp vụ đã ghi bền vững mới có hợp đồng phục hồi đáng tin.

**“Có mạng sau khi mở foldable là phiếu đã đồng bộ.”** Sai. Cần backend ack đúng revision.

## 18. Quy trình triển khai giao diện thích ứng

1. **Tổng hợp nhiệm vụ người dùng**: xem danh sách, chọn phiếu, ghi chú, xem ảnh, lưu, đồng bộ.
2. **Vẽ bố cục compact trước**, đảm bảo tác vụ chính hoàn tất trong một vùng.
3. **Định nghĩa tối thiểu nội dung của từng pane**, thử ngưỡng chuyển hai vùng dựa trên constraints.
4. **Chọn adaptive library/container thích hợp** của Compose/SwiftUI/UIKit; chỉ custom khi có yêu cầu khác biệt thực.
5. **Đo window/container**, xử lý safe area/insets, không đọc kích thước màn hình vật lý làm chuẩn duy nhất.
6. **Thêm posture awareness** cho foldable, xử lý separating hinge và half-opened khi mang lại giá trị.
7. **Giữ state owner độc lập layout**: ID, editing buffer, repository, outbox và navigation policy.
8. **Thiết kế cho chữ lớn và nhiều phương thức input** ngay khi dựng UI.
9. **Kiểm thử liên tục resize, multi-window, orientation, fold/unfold** cùng các đường vòng đời.
10. **Đo hiệu năng và sửa theo bằng chứng**, không tối ưu theo phỏng đoán.
11. **Kiểm tra dữ liệu ngoại tuyến và quyền** trên thiết bị thật theo rủi ro sản phẩm.
12. **Chốt ma trận test trước phát hành**, gồm accessibility và những layout phức tạp.

### Checklist trước khi merge

- [ ] Layout dựa trên không gian được cấp, không dựa vào nhãn “tablet/phone”.
- [ ] Có bản compact sử dụng được, đủ thông tin và hành động chính.
- [ ] Hai pane có ranh giới nội dung hợp lý và không ép hẹp khi font lớn.
- [ ] Folding feature/separating hinge được xét nếu sản phẩm hỗ trợ foldable.
- [ ] System insets, safe area và bàn phím không che nút quan trọng.
- [ ] Selected ID không bị reset khi window thay đổi.
- [ ] Form Dirty không tự bị discard vì chuyển một/hai pane.
- [ ] Dữ liệu đã lưu nằm trong repository, không chỉ trong UI state.
- [ ] Không gọi save/submit/upload vì recomposition/body evaluation/resize.
- [ ] List dùng business ID ổn định, không dùng index làm identity khi sort.
- [ ] Hai scene có navigation state riêng khi cần, repository chia sẻ có kiểm soát.
- [ ] Keyboard, trackpad, touch và screen reader đều thao tác được.
- [ ] Font scale/Dynamic Type lớn, localization dài và RTL được kiểm thử.
- [ ] Trạng thái Pending/Synced không chỉ nhận biết bằng màu.
- [ ] Đã chạy ít nhất các test resize, fold, multi-window, process restart và offline.

## 19. Bài tập thực hành

### Bài 1 — Breakpoint theo thiết bị hay cửa sổ?

Một kỹ sư dùng quy tắc: **“Nếu chạy trên iPad thì luôn hiển thị hai pane, nếu chạy trên iPhone thì một pane.”** Hãy phân tích ít nhất ba trường hợp quy tắc này không phù hợp và đề xuất nguồn thông tin tốt hơn để chọn layout.

### Bài 2 — Mở màn hình gập khi đang nhập

Người dùng nhập ghi chú cho EQ-204 khi điện thoại gập, rồi mở phẳng thiết bị. Ứng dụng chuyển sang list–detail nhưng TextField bị trống và phiếu đang chọn chuyển về EQ-310. Xác định lỗi ownership/selection, cách giữ state và ca test cần có.

### Bài 3 — Bản lề chia vùng

Trên một foldable có folding feature vertical và separating, layout hai pane đang đặt một nút Lưu ở vùng bản lề. Hãy mô tả cách nhận thông tin fold, xử lý bounds theo hệ tọa độ đúng và bố trí nội dung an toàn mà không hardcode bản lề ở giữa.

### Bài 4 — Font rất lớn trên tablet

Form hai cột có nhãn dài, hai nút Lưu nháp/Hoàn tất cùng hàng. Khi phóng chữ lớn, nhãn và nút bị cắt. Hãy đề xuất reflow, vùng cuộn, thứ tự focus và cách kiểm tra với screen reader.

### Bài 5 — NavigationSplitView và selection

Ứng dụng iPad có hai scene: Scene A xem EQ-204, Scene B xem EQ-310. Hiện tại selection là singleton và khi B đổi phiếu, A tự đổi theo. Hãy chọn phạm vi sở hữu phù hợp cho selection và nội dung phiếu đã lưu. Nếu hai scene sửa cùng EQ-204, cần xử lý gì?

### Bài 6 — Dữ liệu ngoại tuyến và resize

Người dùng bấm Lưu nháp, repository đang ghi revision 7. Trong lúc chờ, họ đổi chế độ multi-window rồi nhập thêm một ký tự thành revision 8. Callback ghi revision 7 trả thành công. UI có thể hiển thị “Đã lưu” cho revision 8 không? Việc đổi layout có nên tự tạo thêm request lưu không?

### Bài 7 — Chọn phương pháp đo

Một danh sách 2.000 phiếu cuộn giật trên tablet nhưng ổn trên điện thoại. Hãy đề xuất ba giả thuyết, công cụ Android/iOS tương ứng, cách tạo điều kiện đo tương đương và tiêu chí xác nhận cải thiện.

### Bài 8 — Accessibility với hai pane

Trong giao diện list–detail, TalkBack/VoiceOver đọc chi tiết trước tiêu đề và nút Xóa chỉ hiện khi hover. Hãy đề xuất cách sửa semantics, reading order, nhãn action và phương án cho người dùng không dùng pointer.

### Bài 9 — Lập ma trận test

Hãy chọn tối thiểu tám trường hợp từ các chiều: compact/expanded, split-screen, foldable hinge, Dynamic Type, keyboard, RTL, camera permission và process restart. Với mỗi trường hợp, nêu một điều kiện PASS có thể kiểm chứng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** iPad có thể có cửa sổ split-screen hẹp; iPhone landscape hoặc màn hình gập mở có thể rộng; chữ lớn có thể buộc reflow dù cửa sổ rộng. Dùng constraints/window size class và nội dung, có tính tới posture/insets.

**Bài 2:** Không giữ draft buffer/selected ID ở owner đủ bền qua thay đổi layout. Chuyển owner lên screen model/navigation state, repository giữ nội dung đã commit; test gập/mở khi form Dirty và giữ đúng EQ-204.

**Bài 3:** Quan sát WindowLayoutInfo/FoldingFeature qua API phù hợp, xét isSeparating và bounds, chuyển hệ tọa độ khi cần; phân bố pane trên những vùng không bị hinge che thay vì chia đôi cứng.

**Bài 4:** Cho phép nhãn nhiều dòng, đổi HStack sang VStack khi cần, giới hạn độ rộng đọc, đảm bảo scroll và keyboard không che nút; kiểm tra keyboard focus, TalkBack/VoiceOver và trạng thái lỗi.

**Bài 5:** Selection nên theo scene/window; repository giữ dữ liệu đã lưu dùng chung. Hai scene sửa cùng bản ghi cần version check, locking/merge rule hoặc xử lý conflict.

**Bài 6:** SaveSucceeded(7) chỉ xác nhận revision 7; revision 8 vẫn Dirty. Resize không phải sự kiện SaveClicked. Chỉ hiển thị Saved(8) sau khi repository commit 8.

**Bài 7:** Giả thuyết: nhiều item hơn được dựng, decode ảnh gốc, lọc/sort trên main thread, key không ổn định hoặc I/O lặp. Dùng Layout Inspector/profiler/System Trace/Perfetto trên Android và Instruments/Time Profiler trên iOS; đo cùng dữ liệu, build, thiết bị tương đương và frame timing.

**Bài 8:** Tổ chức semantic heading/reading order theo luồng chọn list → detail; cung cấp nhãn “Xóa ảnh…” rõ, nút có thể focus/chạm, không hover-only; test bằng screen reader và bàn phím.

**Bài 9:** Các bài đo cần có ít nhất: compact Back, expanded selection, tablet thu hẹp không mất state, fold hinge không che nội dung, chữ lớn reflow, keyboard không che Lưu, camera denied có UI thay thế, process restart còn draft, RTL/VoiceOver/TalkBack đúng nếu sản phẩm hỗ trợ.

</details>

## Tổng kết

**Thiết kế tablet và thiết bị có màn hình biến đổi bắt đầu từ không gian cửa sổ thực và tác vụ người dùng, không bắt đầu từ tên thiết bị.** Responsive layout giúp component co giãn; adaptive layout giúp chuyển từ một sang nhiều vùng nội dung; thông tin folding feature bổ sung khả năng tránh bản lề và chọn bố cục theo posture. Trên Android, Compose, window size classes và Jetpack WindowManager hỗ trợ những quyết định này; trên iOS/iPadOS, SwiftUI NavigationSplitView, size classes và các hệ thống layout giúp ứng dụng thích ứng khi cửa sổ thay đổi. Tuy nhiên, **đổi bố cục không được đổi nguồn sự thật**: selection, form đang nhập, bản nháp đã lưu và outbox cần chủ sở hữu rõ, đồng thời dữ liệu chỉ được công bố Saved/Synced theo xác nhận thực. Kiểm thử chữ lớn, screen reader, bàn phím, trackpad, multi-window và fold/unfold là một phần của chất lượng sản phẩm, không phải phần trang trí sau cùng. Một giao diện thích ứng tốt phải **dễ đọc, dễ thao tác, giữ đúng ngữ cảnh và bảo vệ dữ liệu** ở mọi kích thước phù hợp.
