# Hỗ trợ tăng cỡ chữ và tránh cắt nội dung

> **Chương:** Thích ứng và tiếp cận  
> **Phạm vi:** Thiết kế, triển khai và kiểm thử giao diện Android/iOS khi người dùng tăng cỡ chữ hệ thống, cần chữ dễ đọc, sử dụng công cụ trợ năng hoặc làm việc trên cửa sổ hẹp. Ví dụ dùng Jetpack Compose, Android Views/XML, SwiftUI và UIKit; bổ sung cách áp dụng trong ứng dụng đa nền tảng. Các ví dụ nghiệp vụ là tình huống giả định để học tập.

Một giao diện biên bản có thể trông hoàn hảo trên điện thoại của lập trình viên, nhưng khi người dùng tăng cỡ chữ lên mức lớn, nút **Lưu trên thiết bị** chỉ còn chữ **“Lưu...”**, dòng **“Đồng bộ thất bại”** bị cắt mất phần quan trọng, hoặc trường nhập liệu bị bàn phím che. Đây không chỉ là vấn đề thẩm mỹ: người dùng có thể hiểu sai trạng thái lưu trữ, bỏ sót cảnh báo, nhấn nhầm thao tác hoặc không thể hoàn tất công việc.

Trong ứng dụng di động, **hỗ trợ cỡ chữ lớn** có nghĩa là tôn trọng lựa chọn hiển thị của người dùng và **cho nội dung/điều khiển có khả năng thích ứng**. Không đủ để tăng một giá trị fontSize. Bố cục phải có chỗ cho nhiều dòng, cho phép xuống hàng, cuộn khi cần, giữ vùng chạm, xử lý bàn phím/insets và không giấu thông tin thiết yếu sau dấu ba chấm.

Bài học lấy ví dụ **FieldNotes**, ứng dụng giả định cho kỹ thuật viên lập biên bản thiết bị trên Android và iOS. Người dùng cần xem mã thiết bị, ghi chú, trạng thái **“Đã lưu trên thiết bị — Chờ đồng bộ”**, lỗi quyền camera và hành động **Lưu** ngay cả khi đang dùng chữ lớn, chế độ ngang hoặc một cửa sổ nhỏ. Biên bản và ảnh có thể lưu ngoại tuyến; kết quả lưu hoặc đồng bộ **chỉ được thông báo khi tầng dữ liệu xác nhận**, không do cách trình bày UI tự quyết định.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **text scaling** trên Android và **Dynamic Type** trên iOS phải được xử lý như một điều kiện thiết kế, không phải tùy chọn phóng to thủ công.
2. Phân biệt **nội dung bị cắt**, **chữ tràn**, **thành phần chồng nhau**, **nội dung bị che do bàn phím/insets** và **nội dung không thể cuộn tới**.
3. Thiết kế typography dựa trên semantic text styles, tránh cố định chiều cao, giảm chữ quá mức hoặc dùng ellipsis cho thông tin nghiệp vụ quan trọng.
4. Xây bố cục linh hoạt trong **Jetpack Compose** và **Android Views**, hỗ trợ co giãn, xuống hàng và cuộn phù hợp.
5. Áp dụng **SwiftUI Dynamic Type**, **UIFont.preferredFont**, **UIFontMetrics** và Auto Layout cho UIKit.
6. Kiểm tra tác động của **ngôn ngữ, nội dung dài, trạng thái lỗi, màn hình hẹp, orientation, keyboard và safe area/window insets**.
7. Kết hợp **TalkBack/VoiceOver, semantics/accessibility labels** với cỡ chữ lớn mà không phụ thuộc hoàn toàn vào màu hay biểu tượng.
8. Xây ma trận kiểm thử và chẩn đoán lỗi, dựa trên bằng chứng hiển thị và thao tác thực trên nhiều thiết bị.

## 1. Bài toán thực sự: đọc được, hiểu đúng, thao tác được

### 1.1. Bốn kiểu thất bại cần phân biệt

| Loại lỗi | Triệu chứng | Hậu quả | Hướng điều tra |
| --- | --- | --- | --- |
| **Truncation (cắt chữ)** | Nhãn “Đồng bộ thất bại” thành “Đồng bộ…”. | Mất thông tin quan trọng; người dùng tưởng đã hoàn tất. | maxLines/lineLimit, ellipsize, width/height, ưu tiên nội dung. |
| **Overflow (tràn khung)** | Chữ thoát khỏi thẻ, đè icon ở cạnh phải. | Nội dung khó đọc và vùng chạm bị lẫn. | Constraints, layout weight, stack, wrap content. |
| **Overlap/occlusion (bị che)** | Nút Lưu nằm dưới bàn phím hoặc navigation bar. | Không thể thực hiện tác vụ. | WindowInsets/safe area, keyboard, vùng cuộn, layout resize. |
| **Unreachable content** | Trang có thể cao hơn màn hình nhưng không cuộn được. | Người dùng không đến được điều khoản, lỗi, nút tiếp tục. | ScrollView/LazyColumn/List/Form, nested scrolling, vùng chạm. |

Chữ không bị cắt vẫn có thể **không truy cập được**. Ví dụ một form dài được phép vẽ thêm nhiều dòng nhưng nằm trong Column không cuộn: phần cuối rơi khỏi màn hình. Ngược lại, một màn hình cuộn được nhưng nút quan trọng chỉ hiện biểu tượng không có nhãn cũng chưa đáp ứng nhu cầu tiếp cận.

### 1.2. Điều kiện chấp nhận cho FieldNotes

Với những trạng thái cỡ chữ người dùng chọn trong hệ điều hành mà ứng dụng hỗ trợ, người học cần kiểm tra:

- **Thông tin thiết yếu đọc đủ nghĩa:** mã thiết bị, nội dung cảnh báo, trạng thái lưu, lý do lỗi, tên/nội dung nút.
- **Nhiệm vụ hoàn tất được:** người dùng vẫn nhập ghi chú, chọn ảnh nếu có quyền, lưu biên bản và quay lại danh sách.
- **Nội dung bố trí lại khi cần:** nhãn và giá trị có thể xếp dọc thay vì cố giữ trên một hàng.
- **Không phóng nhỏ lại để né vấn đề:** không tự đặt fontScale = 1 hoặc minimumScaleFactor quá thấp cho mọi nhãn.
- **Vùng tương tác đủ lớn:** cỡ chữ lớn không làm nút chồng nhau hay vùng chạm quá nhỏ.
- **Trạng thái thật đáng tin:** “Đã lưu trên thiết bị” không được hiển thị nếu repository chưa commit; “Đã đồng bộ” không xuất hiện chỉ vì người dùng vừa nhấn Gửi.

Để tuyên bố PASS, không chỉ chụp screenshot ở một kích thước chữ. Cần kiểm tra **không cắt thông tin, có thể cuộn/focus/chạm, có đường phục hồi** khi lỗi, và không gây lỗi nghiệp vụ do giao diện bị tái tạo.

### 1.3. Một câu hỏi UX quan trọng: “tăng chữ” hay “phóng to mọi thứ”?

**Text scaling** điều chỉnh kích thước chữ theo lựa chọn người dùng; **display size/zoom** có thể thay đổi mật độ hiệu dụng hoặc kích thước hiển thị của giao diện; **screen magnifier** phóng to một vùng nhìn; **screen reader** đọc thông tin theo semantics. Chúng giải quyết các nhu cầu khác nhau.

Một thiết kế tốt không suy rằng có TalkBack/VoiceOver thì không cần font lớn, hoặc đã hỗ trợ zoom thì có thể khóa font. Cần kiểm tra những tổ hợp hữu ích như **font lớn + cửa sổ hẹp + bàn phím mở**. Đặc biệt, người dùng có thể tăng cỡ chữ mà không sử dụng trình đọc màn hình.

## 2. Android font scaling và iOS Dynamic Type

### 2.1. Android: sp, typography và font scaling

Android cho phép người dùng thay đổi cỡ chữ thông qua Settings. Với **TextView**, cỡ chữ thường được khai báo bằng **sp** hoặc semantic textAppearance; với **Jetpack Compose**, **TextStyle/fontSize** thường dùng **sp** hoặc typography từ **MaterialTheme**. Framework áp dụng cơ chế scale của nền tảng khi hiển thị.

~~~xml
<TextView
    android:id="@+id/reportStatus"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:textAppearance="?attr/textAppearanceBodyLarge"
    android:text="@string/sync_pending" />
~~~

**Lưu ý:** thuộc tính textAppearance trong ví dụ phụ thuộc theme và tài nguyên mà dự án đang dùng; với Material Components/AppCompat, hãy chọn đúng style thực có trong theme. Bản chất cần giữ là **chiều cao wrap_content và text style có khả năng scale**, không phải một chuỗi tên style duy nhất.

Không nên cố thay **sp thành dp** cho chữ để tránh thay đổi bố cục. **dp** phù hợp cho kích thước layout và khoảng cách, còn **sp/typography** thích hợp cho text khi muốn tôn trọng cài đặt cỡ chữ. Với các phiên bản Android hiện đại, **font scaling có thể phi tuyến tính** ở những mức lớn; không nên tự chuyển đổi theo công thức “sp × fontScale” cho mọi trường hợp và coi đó là chiều cao chữ chính xác.

### 2.2. Android: không ép toàn ứng dụng về một fontScale cố định

Một workaround sai là can thiệp **Configuration.fontScale** để làm mọi TextView luôn dùng tỉ lệ chữ mặc định, chỉ vì một màn hình chưa đáp ứng layout. Cách này phủ nhận cài đặt tiếp cận của người dùng và có thể làm hành vi khác nhau giữa hệ điều hành, Compose, WebView và view từ thư viện.

**Cách đúng:** giữ cơ chế scale của hệ thống và sửa nguyên nhân layout: fixed height, one-line, hardcoded constraints, clipping, vùng cuộn hoặc cách xếp nội dung.

### 2.3. iOS: Dynamic Type dùng kiểu chữ mang ngữ nghĩa

Trên iOS, **Dynamic Type** cho phép người dùng chọn các mức kích thước chữ, bao gồm các mức Accessibility. **SwiftUI** có semantic fonts như **.body**, **.headline**, **.title3**, **.caption**; **UIKit** có **UIFont.preferredFont(forTextStyle:)**. Các kiểu chữ đó cho phép hệ thống điều chỉnh phù hợp thay vì dựa vào fontSize cố định.

~~~swift
import SwiftUI

struct ReportStatusView: View {
    let message: String

    var body: some View {
        Text(message)
            .font(.body)
    }
}
~~~

Trong UIKit:

~~~swift
let statusLabel = UILabel()
statusLabel.font = UIFont.preferredFont(forTextStyle: .body)
statusLabel.adjustsFontForContentSizeCategory = true
statusLabel.numberOfLines = 0
~~~

**numberOfLines = 0** cho phép UILabel hiển thị nhiều dòng; nhưng UILabel vẫn cần **constraints phù hợp** để tăng chiều cao. Nếu parent/stack giữ một chiều cao cứng và clip view, nhãn vẫn có thể bị che.

### 2.4. Cần kiểm tra những mức chữ nào?

Không nên đặt một con số duy nhất rồi kết luận đã hỗ trợ. Một bộ thử có thể bao gồm:

| Điều kiện | Android | iOS | Mục đích |
| --- | --- | --- | --- |
| **Mặc định** | Text size mặc định của thiết bị. | Dynamic Type mặc định. | Đường cơ sở. |
| **Lớn** | Tăng Font size trong Settings. | Chọn mức lớn hơn trong Display & Text Size. | Phát hiện thiếu chiều cao/chỗ xuống dòng. |
| **Rất lớn** | Mức cao nhất hoặc gần cao nhất mà thiết bị/OS hỗ trợ. | Một mức Accessibility lớn. | Kiểm tra reflow và vùng cuộn. |
| **Cửa sổ hẹp** | Split screen, device hẹp hoặc cửa sổ co lại. | iPhone hẹp hoặc iPad Split View. | Phát hiện hàng ngang bị vỡ. |
| **Kết hợp** | Font lớn + display size lớn + keyboard. | Dynamic Type lớn + keyboard + safe area. | Phát hiện nội dung không thể chạm/đọc. |

Mỗi hệ điều hành có tập mức và cách scale riêng. Thử **bằng cài đặt hệ thống hoặc công cụ mô phỏng đúng môi trường**, không coi một screenshot phóng lớn nhân tạo là bằng chứng Dynamic Type hoạt động.

## 3. Xác định thứ gì được xuống dòng và thứ gì không được mất

### 3.1. Phân tầng nội dung theo mức độ quan trọng

| Thành phần | Ví dụ FieldNotes | Quy tắc đề xuất khi cỡ chữ tăng |
| --- | --- | --- |
| **Cảnh báo/lỗi** | “Không lưu được; bản nháp chưa được ghi vào thiết bị.” | Giữ nguyên ý nghĩa, cho nhiều dòng, cho cuộn, có hành động xử lý. |
| **Trạng thái đồng bộ** | “Đã lưu trên thiết bị — Chờ đồng bộ”. | Không rút thành “Đã lưu” nếu làm mất ý nghĩa chờ gửi. |
| **Tên nút chính** | “Lưu trên thiết bị”. | Cho nút tăng chiều cao, hoặc chuyển bố cục; không thay bằng ký hiệu khó hiểu. |
| **Mã thiết bị** | “A-17”. | Có thể ngắn, nhưng nhãn “Mã thiết bị” phải đọc được. |
| **Ghi chú người dùng** | Một đoạn mô tả dài nhiều câu. | Cho cuộn/mở chi tiết; không làm mất dữ liệu do maxLines trên editor. |
| **Metadata phụ** | Ngày tạo, người phụ trách, phiên bản. | Có thể rút gọn có chủ đích ở card nếu có đường xem đầy đủ. |
| **Decoration** | Icon chỉ dùng trang trí. | Có thể ẩn hoặc thu nhỏ khi thiếu không gian, không mất thông tin độc nhất. |

Điều quan trọng là **nội dung được cắt có thể làm sai quyết định** hay chỉ làm gọn một bản xem trước? Ở card danh sách, hai dòng tiêu đề cùng dấu ba chấm đôi khi chấp nhận được nếu người dùng có thể mở chi tiết để đọc toàn bộ. Ở một thông báo lỗi trước khi gửi dữ liệu, giấu phần cuối có thể khiến người dùng không biết thao tác nào cần thực hiện.

### 3.2. Tránh hardcode singleLine và maxLines = 1

Một màn hình có thể dùng một dòng cho nhãn ngắn ở mức chữ thường, nhưng khi tăng chữ cần đánh giá lại layout. Các thuộc tính:

- **Android TextView**: singleLine, maxLines, ellipsize, layout_height.
- **Jetpack Compose Text**: maxLines, overflow, softWrap.
- **SwiftUI Text**: lineLimit, truncationMode, fixedSize.
- **UIKit UILabel**: numberOfLines, lineBreakMode, Auto Layout constraints.

Không phải các thuộc tính này xấu. Vấn đề là dùng chúng **không phân loại nội dung**. Ví dụ có thể dùng **maxLines = 2** cho bản xem trước ghi chú trong danh sách; phần ghi chú ở màn chi tiết phải có cách đọc đầy đủ.

### 3.3. Chữ ngắn không có nghĩa width cố định

Một nút “Lưu” trong tiếng Việt có thể dài hơn trong bản dịch khác hoặc khi UI đổi thông điệp thành “Lưu trên thiết bị”. Một nhãn **“Chờ đồng bộ”** có thể cần nhiều dòng ở cỡ chữ lớn.

Vì vậy:

- Ưu tiên **wrap content / intrinsic height** cho thành phần chứa chữ.
- Đặt **min height** hoặc **min touch target** thay vì cố định **height = đúng một hàng text**.
- Dùng **width constraints và padding** để nội dung xuống dòng, không ép chồng lên icon.
- Cho phép thành phần kề bên **xuống hàng hoặc chuyển sang bố cục dọc** khi không gian hẹp.
- Nếu phải cắt phần phụ, cung cấp cách đọc đầy đủ bằng mở chi tiết và nhãn trợ năng phù hợp.

### 3.4. Ví dụ đối chiếu kết quả thiết kế

~~~text
KHÓ DÙNG KHI CHỮ LỚN

┌────────────────────────────────────┐
│ Van A-17        Đã lưu trên thi... │
│ [Lưu...] [Đồng bộ...] [Thêm...]    │
└────────────────────────────────────┘

DỄ DÙNG HƠN (CHO REFLOW)

┌────────────────────────────────────┐
│ Van A-17                           │
│ Đã lưu trên thiết bị               │
│ Chờ đồng bộ                        │
│                                    │
│ [ Lưu trên thiết bị              ] │
│ [ Xem trạng thái đồng bộ         ] │
│ [ Thêm ảnh minh chứng            ] │
└────────────────────────────────────┘
~~~

Đây là **sơ đồ chữ** mô tả ý tưởng, không đại diện kích thước pixel thật. Thiết kế lại không nhất thiết phải xếp mọi nút thành cột ở mọi cỡ chữ, mà nên có **chiến lược thay đổi bố cục khi width/typography không còn đủ chỗ**.

## 4. Quy tắc bố cục co giãn để tránh cắt chữ

### 4.1. Đo theo nội dung, không chỉ theo khung mẫu

Khi một nhãn từ một dòng thành ba dòng, chiều cao thực của nó tăng. Bố cục phải cho phép thay đổi đó:

~~~mermaid
flowchart LR
    A["Cài đặt chữ lớn hơn"] --> B["Text cần nhiều diện tích"]
    B --> C{"Bố cục có chỗ tăng không?"}
    C -->|Có| D["Wrap/reflow theo constraints"]
    D --> E["Cuộn nếu chiều cao màn hình không đủ"]
    C -->|Không| F["Clip, overlap hoặc ellipsis"]
    F --> G["Mất thông tin/không thể thao tác"]
~~~

Một **parent fixed-height** có thể làm content bị cắt dù child đã được cấu hình nhiều dòng. Cần xem toàn bộ chuỗi parent-child: container, constraint, padding, clipping, scroll và vùng bàn phím.

### 4.2. Ưu tiên những mẫu bố cục sau

- **Nhãn + giá trị:** khi đủ chỗ có thể nằm cùng hàng; khi chật chuyển thành **nhãn trên, giá trị dưới**.
- **Tiêu đề + badge:** badge có thể xuống hàng dưới tiêu đề hoặc thành một vùng riêng.
- **Nút hành động:** các nút phụ có thể chuyển sang cột, overflow menu hoặc bố cục phù hợp, miễn tác vụ quan trọng vẫn tìm được.
- **Biểu mẫu dài:** dùng ScrollView/Form/LazyColumn theo nền tảng để có thể tới các trường và nút cuối.
- **Danh sách nhiều dòng:** item height được đo theo nội dung, không ép row cố định 56dp cho tất cả văn bản.
- **Thông báo dài:** dùng vùng trình bày cho phép xuống dòng hoặc một màn hình/chi tiết giải thích; không giấu cảnh báo đằng sau tooltip chỉ có thể nhấn chính xác.

### 4.3. Vẫn phải kiểm tra touch target

**Cỡ chữ** và **kích thước vùng chạm** là hai yêu cầu có liên quan nhưng không đồng nhất. Nút có thể vẽ text rất lớn mà vùng click không đủ do container clip hoặc overlay cản. Sử dụng Material/SwiftUI/UIKit controls đã có hỗ trợ interaction/accessibility, rồi thử thực tế; những chỉ dẫn như 48dp trên Android hoặc 44pt trên iOS là mốc thiết kế thông dụng nhưng cần đối chiếu quy định nền tảng và tình huống.

Không nên kéo dài phần chữ bằng cách tăng kích thước icon trang trí quá lớn khiến text bị ép hẹp hơn. Khi thiếu chỗ, **giữ nhãn có nghĩa** thường quan trọng hơn giữ biểu tượng trang trí ở đúng vị trí ban đầu.

### 4.4. Kích thước viewport thay đổi khi có bàn phím

Người dùng đang chỉnh sửa một ghi chú dài có thể bật bàn phím trên màn hình hẹp. Nếu nút **Lưu** đặt ở cuối một Column không cuộn, nó có thể bị che. Giải pháp cần phối hợp:

1. Có **vùng cuộn** chứa nội dung nhập liệu.
2. Hệ thống có chính sách **window insets/safe area** phù hợp.
3. Trường đang focus có thể được cuộn vào vùng nhìn.
4. Thao tác lưu quan trọng vẫn có thể truy cập bằng cuộn/focus, kể cả khi phông chữ lớn.

Không chỉ thêm padding đáy 100dp cố định: bàn phím, thanh điều hướng và các thiết bị có kích thước khác nhau.

## 5. Android Jetpack Compose: typography và reflow

Jetpack Compose là UI framework khai báo; component vẽ theo **state + constraints**, nhưng không phải mọi bố cục tự thích ứng hoàn hảo với cỡ chữ lớn. Nếu dùng **Row** chứa hai chuỗi dài và hai nút cố định, Compose vẫn có thể thiếu không gian.

### 5.1. Dùng semantic typography của Material 3

~~~kotlin
@Composable
fun ReportHeadline(
    reportCode: String,
    deviceName: String,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Text(
            text = "Biên bản " + reportCode,
            style = MaterialTheme.typography.titleLarge
        )
        Text(
            text = deviceName,
            style = MaterialTheme.typography.bodyLarge
        )
    }
}
~~~

Đoạn mã giả định dự án dùng **Material 3** với các import Compose cần thiết. Các Text không bị ép vào một dòng hoặc một chiều cao cố định. **MaterialTheme.typography** cung cấp text styles nhất quán; với sản phẩm thật, nên định nghĩa theme/tokens theo hệ thiết kế, thử cả chế độ sáng/tối và bản địa hóa.

Không nên viết **fontSize = 14.dp** cho Text hoặc tự chia fontSize theo cài đặt chữ lớn. Để tạo typography custom, dùng kiểu **TextUnit** phù hợp và **sp**, đồng thời hiểu font family/lineHeight/weight khi thay font.

### 5.2. Một layout có thể tự đổi từ ngang sang dọc

Giả sử thẻ biên bản hiển thị tên và trạng thái đồng bộ. Với chữ lớn, Row có thể trở nên khó đọc. Ta có thể chọn cách bố trí theo **không gian và cỡ chữ hiện tại**:

~~~kotlin
@Composable
fun FlexibleReportHeader(
    title: String,
    syncStatus: String,
    modifier: Modifier = Modifier
) {
    val fontScale = LocalDensity.current.fontScale

    BoxWithConstraints(modifier = modifier.fillMaxWidth()) {
        val useVerticalLayout =
            maxWidth < 360.dp || fontScale >= 1.3f

        if (useVerticalLayout) {
            Column(
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(
                    title,
                    style = MaterialTheme.typography.titleMedium
                )
                Text(
                    syncStatus,
                    style = MaterialTheme.typography.bodyMedium
                )
            }
        } else {
            Row(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    title,
                    modifier = Modifier.weight(1f),
                    style = MaterialTheme.typography.titleMedium
                )
                Text(
                    syncStatus,
                    style = MaterialTheme.typography.bodyMedium
                )
            }
        }
    }
}
~~~

**360.dp và 1.3f là ngưỡng giả định để minh họa, không phải quy định Android.** Hãy quyết định breakpoint từ số đo nội dung, thiết kế và thử nhiều mức chữ. **fontScale** ở đây chỉ dùng làm tín hiệu để chuyển layout, **không** dùng để nhân cỡ chữ thủ công. Vì có thể có scaling phi tuyến, một tỷ lệ không dự đoán chính xác mọi chiều cao text.

Trong Row, **weight(1f)** cho tiêu đề nhận phần không gian còn lại, giảm nguy cơ đè trạng thái; nhưng với các chuỗi dài hoặc màn hình rất hẹp, **Column** vẫn dễ đọc hơn. **BoxWithConstraints** nên dùng khi quyết định cấu trúc bố cục thực sự phụ thuộc constraints, không đặt khắp ứng dụng chỉ vì thói quen.

### 5.3. Giữ nội dung quan trọng nhiều dòng

~~~kotlin
@Composable
fun SaveResultMessage(
    succeededLocally: Boolean,
    modifier: Modifier = Modifier
) {
    Text(
        text = if (succeededLocally) {
            "Đã lưu trên thiết bị. Biên bản đang chờ đồng bộ."
        } else {
            "Biên bản chưa được lưu. Vui lòng kiểm tra thông tin và thử lại."
        },
        style = MaterialTheme.typography.bodyLarge,
        softWrap = true,
        modifier = modifier.fillMaxWidth()
    )
}
~~~

Không đặt **maxLines = 1** hoặc **TextOverflow.Ellipsis** cho thông điệp kết quả này. Nếu nội dung kéo dài vì cỡ chữ/ngôn ngữ, cho parent tăng chiều cao hoặc cuộn. **succeededLocally** trong ví dụ phải đến từ kết quả **repository commit**, không tự đặt true ngay khi người dùng bấm nút.

Với bản xem trước ghi chú:

~~~kotlin
Text(
    text = notePreview,
    maxLines = 3,
    overflow = TextOverflow.Ellipsis,
    style = MaterialTheme.typography.bodyMedium
)
~~~

Mẫu cắt chữ trên chỉ hợp lý nếu đây là **preview** và người dùng có thể mở **toàn bộ ghi chú** ở màn hình chi tiết; không dùng nó để rút ngắn thông báo lỗi, điều khoản bắt buộc hoặc trạng thái quan trọng.

### 5.4. Nút quan trọng cần chiều cao tự điều chỉnh

~~~kotlin
@Composable
fun SaveOnDeviceButton(
    isSaving: Boolean,
    onSave: () -> Unit,
    modifier: Modifier = Modifier
) {
    Button(
        onClick = onSave,
        enabled = !isSaving,
        modifier = modifier.fillMaxWidth()
    ) {
        Text(
            text = if (isSaving) {
                "Đang lưu trên thiết bị"
            } else {
                "Lưu trên thiết bị"
            },
            softWrap = true,
            textAlign = TextAlign.Center
        )
    }
}
~~~

Không ép **Button.height(48.dp)** như một chiều cao tối đa bất biến: văn bản có thể cần hai hoặc ba dòng ở mức chữ rất lớn. Material Button thường có chính sách kích thước tối thiểu; vẫn phải thử **nút có tự cao lên và không che phần dưới hay không**. Không lạm dụng chữ không xuống dòng hoặc thu nhỏ font để ép vừa nút.

### 5.5. Form dài có thể cuộn và tránh bàn phím

~~~kotlin
@Composable
fun ReportNoteForm(
    note: String,
    onNoteChange: (String) -> Unit,
    isSaving: Boolean,
    onSave: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text(
            text = "Ghi chú kiểm tra thiết bị",
            style = MaterialTheme.typography.titleLarge
        )

        OutlinedTextField(
            value = note,
            onValueChange = onNoteChange,
            label = { Text("Mô tả hiện trạng") },
            minLines = 3,
            modifier = Modifier.fillMaxWidth()
        )

        Text(
            text = "Nội dung sẽ được lưu trên thiết bị trước khi đồng bộ.",
            style = MaterialTheme.typography.bodyMedium
        )

        SaveOnDeviceButton(
            isSaving = isSaving,
            onSave = onSave
        )
    }
}
~~~

**Đây là UI stateless**: caller cung cấp note và xử lý onSave; chưa có repository. **imePadding()** là một công cụ để tránh bàn phím trong bố cục phù hợp. Nếu màn hình đã nằm trong **Scaffold** hay parent đã tiêu thụ WindowInsets, cần **kiểm tra việc cộng padding** để không sinh khoảng trống kép. Việc tự cuộn tới TextField đang focus hoặc kết hợp bottom bar có thể cần API focus/bring-into-view tương ứng trong dự án.

Không nên dùng Column.verticalScroll cho hàng nghìn biên bản. Với danh sách lớn, dùng LazyColumn; với biểu mẫu có số trường nhỏ và chiều cao động, Column cuộn thường phù hợp.

### 5.6. LazyColumn cho item cao lên tự nhiên

~~~kotlin
data class ReportRowUi(
    val id: String,
    val title: String,
    val status: String
)

@Composable
fun ReportList(
    reports: List<ReportRowUi>,
    onOpenReport: (String) -> Unit
) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        items(reports, key = { it.id }) { report ->
            Card(
                onClick = { onOpenReport(report.id) },
                modifier = Modifier.fillMaxWidth()
            ) {
                FlexibleReportHeader(
                    title = report.title,
                    syncStatus = report.status,
                    modifier = Modifier.padding(16.dp)
                )
            }
        }
    }
}
~~~

**Không đặt chiều cao cố định cho mỗi Card/item**. Khi text cần thêm dòng, item có thể cao lên; LazyColumn vẫn cuộn theo vùng nhìn. **key = report.id** giúp identity ổn định khi lọc/reorder, không phụ thuộc vị trí. Nếu danh sách lớn, repository/Paging vẫn chịu trách nhiệm cung cấp dữ liệu phù hợp; LazyColumn chỉ tối ưu bố cục danh sách.

### 5.7. Không dùng font scale để tự phát nghiệp vụ

Khi người dùng đổi kích thước chữ, Activity/Composable có thể được đo hoặc tạo lại theo lifecycle. Vì vậy:

~~~kotlin
@Composable
fun BadReportScreen(viewModel: ReportViewModel) {
    // Không nên: recomposition có thể gọi lại hàm này nhiều lần.
    viewModel.uploadPendingReports()
    Text("Biên bản")
}
~~~

Việc upload phải do **hành động người dùng hoặc scheduler/repository** điều phối theo chính sách; màn hình chỉ quan sát state. **Thử cỡ chữ lớn có thể làm lộ các lỗi chạy trùng** nếu code chứa side effect ngay trong Composable body. Chỉnh UI không được làm một thao tác Lưu thành nhiều yêu cầu mạng.

## 6. Android Views/XML: chiều cao linh hoạt và TextView

Trong giao diện XML truyền thống, **TextView/EditText/Button** được đo theo **LayoutParams** và constraints của ViewGroup. View Binding giúp truy cập View bằng kiểu, nhưng **không sửa được XML bị khóa chiều cao**.

### 6.1. Một ví dụ XML không ép chữ trong khung cứng

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<ScrollView xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:fillViewport="true">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="vertical"
        android:padding="16dp">

        <TextView
            android:id="@+id/reportTitle"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="@string/report_editor_title"
            android:textSize="22sp" />

        <TextView
            android:id="@+id/syncStatus"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:paddingTop="12dp"
            android:text="@string/sync_pending_long"
            android:textSize="16sp" />

        <EditText
            android:id="@+id/reportNote"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginTop="16dp"
            android:hint="@string/report_note_hint"
            android:inputType="textMultiLine|textCapSentences"
            android:minLines="3" />

        <Button
            android:id="@+id/saveButton"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:minHeight="48dp"
            android:layout_marginTop="20dp"
            android:text="@string/save_on_device" />
    </LinearLayout>
</ScrollView>
~~~

Các **@string** cần được khai báo và dịch trong resources dự án. **textSize bằng sp** giúp minh họa nguyên tắc text scaling; khi dùng Material/AppCompat hãy ưu tiên **semantic textAppearance** nhất quán hơn nhiều literal size. Ví dụ này chưa xử lý mọi inset/keyboard; các điều đó phụ thuộc cấu hình Activity và target SDK.

**Điều đáng chú ý:** chiều cao TextView, EditText, Button là **wrap_content** (nút có minHeight), parent có thể **cuộn**. Cỡ chữ tăng có thể làm trang dài hơn mà không bắt buộc cắt chữ.

### 6.2. TextView: bỏ những ràng buộc gây mất chữ

Những thuộc tính dễ khiến nội dung bị cắt:

~~~xml
<!-- Ví dụ phản diện: không phù hợp cho cảnh báo dài. -->
<TextView
    android:layout_width="180dp"
    android:layout_height="32dp"
    android:maxLines="1"
    android:ellipsize="end"
    android:text="@string/sync_error_long" />
~~~

Một phương án linh hoạt hơn:

~~~xml
<TextView
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:text="@string/sync_error_long"
    android:textSize="16sp" />
~~~

**Không áp một lần thay thế này cho mọi row**: nếu TextView nằm trong ConstraintLayout hoặc RecyclerView, width có thể nên là **0dp theo constraints** hoặc một vùng khác do parent cấp. Điều cốt lõi là phần text quan trọng được phép **đo đủ nhiều dòng trong không gian ngang hữu hạn**.

### 6.3. ConstraintLayout: tránh khóa chiều cao dây chuyền

Trong ConstraintLayout, **0dp** ở một chiều thường có nghĩa **match constraints** theo các ràng buộc đã thiết lập. Đây là cơ chế khác với **0dp** trong LinearLayout dùng kèm weight.

Ví dụ header có nhãn dài:

~~~xml
<TextView
    android:id="@+id/deviceName"
    android:layout_width="0dp"
    android:layout_height="wrap_content"
    android:text="@string/long_device_name"
    app:layout_constraintStart_toStartOf="parent"
    app:layout_constraintEnd_toEndOf="parent"
    app:layout_constraintTop_toTopOf="parent" />
~~~

Đây là **đoạn con trong ConstraintLayout có namespace app**, không phải layout độc lập; khai báo đúng root/namespaces khi triển khai. Nếu có badge bên cạnh, cần xem xét **chain, available width hoặc chuyển badge xuống hàng**, thay vì ép TextView giữ một dòng để bảo vệ hình mẫu ban đầu.

### 6.4. TextView tự thu nhỏ chữ không phải giải pháp chung

Android hỗ trợ **auto-size text** ở những thành phần/API thích hợp, có thể giảm cỡ chữ trong một vùng giới hạn. Auto-size có thể hữu ích cho một số trường hiển thị phụ hoặc thành phần đặc biệt, nhưng nếu dùng nó cho **cảnh báo, nội dung nút chính và ghi chú** thì thường đi ngược yêu cầu người dùng đã tăng chữ.

Ưu tiên theo thứ tự:

1. **Cho text xuống dòng**.
2. **Cho container tăng chiều cao hoặc reflow**.
3. **Cho phần màn hình có thể cuộn**.
4. **Chỉ khi có lý do UX rõ ràng**, mới cân nhắc rút gọn nội dung phụ hoặc điều chỉnh hiển thị trong giới hạn, có cách xem đầy đủ.

### 6.5. View Binding và vòng đời khi layout thay đổi

Nếu một Fragment dùng View Binding, khi xoay máy hoặc thay đổi cấu hình, cây View có thể bị hủy rồi tạo lại. Giao diện phải:

- Inflate binding từ **layout đúng cấu hình**.
- Chỉ truy cập binding trong **view lifecycle**.
- Với Fragment, thường **_binding = null ở onDestroyView**.
- Quan sát ViewModel qua **viewLifecycleOwner**, rồi render text đã được scale theo theme/hệ điều hành.
- Không lưu **TextView/Activity Context** trong ViewModel để cố giữ layout cũ.

Nếu ứng dụng có **res/layout** và **res/layout-land** hoặc layout theo vùng tablet, các ID/kiểu View cần tương thích để binding được sinh và sử dụng đúng. Có thể quyết định bỏ một vài chi tiết phụ ở thiết bị hẹp, nhưng không được âm thầm bỏ thông báo lỗi hay thao tác bắt buộc.

## 7. SwiftUI: Dynamic Type, line wrapping và layout linh hoạt

Trong SwiftUI, dùng **semantic fonts** là cách thuận tiện để áp dụng Dynamic Type. Tuy nhiên, một **HStack** chứa những phần tử không thể co giãn vẫn có thể ép chữ thành một dòng hoặc đẩy nút ra khỏi vùng hiển thị.

### 7.1. Ưu tiên font có vai trò ngữ nghĩa

~~~swift
import SwiftUI

struct ReportTitleView: View {
    let reportCode: String
    let deviceName: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Biên bản " + reportCode)
                .font(.title2)

            Text(deviceName)
                .font(.body)
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}
~~~

**.font(.title2)** và **.font(.body)** là semantic styles mà SwiftUI có thể điều chỉnh theo Dynamic Type. **.fixedSize(horizontal: false, vertical: true)** có thể giúp Text lấy chiều cao cần thiết để hiển thị nhiều dòng trong những layout nhất định. Tuy vậy, nếu parent vẫn có **frame(height:) cố định, clipping hoặc chiều rộng quá nhỏ**, một modifier đơn lẻ không bảo đảm giao diện hoàn hảo.

### 7.2. Không coi lineLimit(1) là phương án mặc định

Ví dụ không thích hợp cho trạng thái lưu quan trọng:

~~~swift
Text("Đã lưu trên thiết bị — Chờ đồng bộ")
    .font(.body)
    .lineLimit(1)
    .truncationMode(.tail)
~~~

Nội dung có thể chỉ còn “Đã lưu trên thiết bị…” và gây hiểu lầm rằng server đã nhận. Phiên bản ưu tiên hiển thị đủ:

~~~swift
Text("Đã lưu trên thiết bị — Chờ đồng bộ")
    .font(.body)
    .fixedSize(horizontal: false, vertical: true)
    .frame(maxWidth: .infinity, alignment: .leading)
~~~

Với **tiêu đề bản xem trước** trong danh sách, **lineLimit(2)** có thể hợp lý nếu toàn bộ thông tin còn truy cập được khi mở detail. Không dùng **minimumScaleFactor** thấp để thu nhỏ mọi nội dung mà người dùng đã chủ động yêu cầu phóng lớn.

### 7.3. Chuyển từ HStack sang VStack với mức Accessibility

SwiftUI có giá trị môi trường **dynamicTypeSize**. Dùng nó để chọn một bố cục thích hợp hơn ở các mức Accessibility:

~~~swift
import SwiftUI

struct ReportActionHeader: View {
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    let status: String
    let onSave: () -> Void

    var body: some View {
        let layout = dynamicTypeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 12))
            : AnyLayout(HStackLayout(alignment: .center, spacing: 12))

        layout {
            Text(status)
                .font(.body)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)

            Button("Lưu trên thiết bị", action: onSave)
                .buttonStyle(.borderedProminent)
        }
    }
}
~~~

**AnyLayout** thuộc những phiên bản SwiftUI hỗ trợ API đó (ví dụ iOS 16+). Các project hỗ trợ iOS cũ hơn có thể dùng điều kiện rẽ nhánh và hai stack riêng. **isAccessibilitySize** giúp nhận biết nhóm cỡ chữ Accessibility, nhưng **không bảo đảm HStack đủ chỗ cho mọi bản dịch ở cỡ chữ thường**; ở màn hình hẹp có thể cần dùng **ViewThatFits**, đo chiều rộng hoặc thiết kế bố cục dọc mặc định.

Một breakpoint không nên được chọn chỉ vì kích thước iPhone cụ thể. Hãy kiểm tra độ dài text, font weight, hướng ngôn ngữ và không gian thực trong Split View.

### 7.4. ViewThatFits và giới hạn thực tế

**ViewThatFits** có thể thử nhiều bố cục theo vùng khả dụng rồi chọn nội dung phù hợp với cách đo tương ứng. Nhưng Text có thể **tự truncate** và vì vậy một bố cục ngang vẫn có vẻ vừa theo phép đo. Khi dùng công cụ này, phải thiết kế các candidate sao cho việc **mất chữ không bị nhầm là đã fit**.

Ví dụ ý tưởng:

~~~swift
ViewThatFits(in: .horizontal) {
    HStack(spacing: 12) {
        Text("Trạng thái đồng bộ")
            .fixedSize()
        Text("Đang chờ gửi lên máy chủ")
            .fixedSize()
    }

    VStack(alignment: .leading, spacing: 8) {
        Text("Trạng thái đồng bộ")
        Text("Đang chờ gửi lên máy chủ")
    }
}
~~~

Ở đây **fixedSize()** trong candidate ngang là một cách bộc lộ nhu cầu kích thước nội dung với ViewThatFits, tránh cho text tùy tiện co đến mức bị cắt mà vẫn được coi là vừa. Tùy layout, các modifier còn có thể cần điều chỉnh. Với thông tin dài, bố cục dọc ổn định thường đơn giản và đáng tin hơn.

### 7.5. Font tùy biến vẫn cần Dynamic Type

Nếu dùng font thương hiệu, tránh:

~~~swift
Text("Trạng thái biên bản")
    .font(.custom("BrandFont", size: 18))
~~~

Nếu muốn cỡ chữ của font custom có quan hệ với **text style**, SwiftUI có API cho phép chỉ định vai trò tham chiếu:

~~~swift
Text("Trạng thái biên bản")
    .font(.custom("BrandFont", size: 18, relativeTo: .body))
~~~

**BrandFont là tên minh họa**; font phải được nhúng và đăng ký đúng dự án. Trong nhiều trường hợp, dùng **font semantic của hệ thống** đơn giản hơn và dễ hỗ trợ ngôn ngữ/chữ lớn. Không nên can thiệp font custom mà không thử dấu tiếng Việt, text metrics và fallback font.

### 7.6. Kích thước phụ trang trí với ScaledMetric

Một icon hoặc khoảng cách mang ý nghĩa gần với text có thể cần điều chỉnh cùng Dynamic Type. SwiftUI cung cấp **@ScaledMetric** để tạo các đại lượng scale tương ứng:

~~~swift
struct ReportIconLabel: View {
    @ScaledMetric(relativeTo: .body)
    private var iconSide: CGFloat = 20

    let title: String

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: "doc.text")
                .resizable()
                .scaledToFit()
                .frame(width: iconSide, height: iconSide)
                .accessibilityHidden(true)

            Text(title)
                .font(.body)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}
~~~

Chỉ dùng scale cho kích thước có liên quan đến text. Không phóng mọi icon trang trí đến mức nó chiếm không gian mà nhãn cần. **Icon được ẩn khỏi accessibility** vì Text đã truyền đầy đủ ý nghĩa; nếu icon mang thông tin độc nhất, phải cung cấp nhãn tương ứng.

### 7.7. Form và vùng cuộn trong SwiftUI

~~~swift
struct ReportEditorForm: View {
    @State private var note = ""
    let onSave: (String) -> Void

    var body: some View {
        Form {
            Section("Nội dung biên bản") {
                TextField(
                    "Mô tả hiện trạng",
                    text: $note,
                    axis: .vertical
                )
                .lineLimit(3...8)
            }

            Section {
                Text("Biên bản được lưu trên thiết bị trước khi đồng bộ.")
                    .font(.body)

                Button("Lưu trên thiết bị") {
                    onSave(note)
                }
            }
        }
    }
}
~~~

**TextField với axis: .vertical và lineLimit dạng range** cần phiên bản SwiftUI/iOS hỗ trợ tương ứng (ví dụ iOS 16+). Với dự án khác, có thể chọn TextEditor hoặc editor phù hợp. **Form** có khả năng cuộn và hỗ trợ cấu trúc mục, nhưng cần kiểm tra bàn phím, safe area, font rất lớn và focus. Callback onSave của ví dụ **chưa lưu thật**; tầng nghiệp vụ phải xác nhận commit trước khi UI báo thành công.

### 7.8. Preview cỡ chữ Accessibility

~~~swift
#Preview("Cỡ chữ Accessibility") {
    ReportTitleView(
        reportCode: "R-101",
        deviceName: "Van điều áp cần kiểm tra và ghi nhận kết quả chi tiết"
    )
    .padding()
    .environment(\.dynamicTypeSize, .accessibility3)
}
~~~

**#Preview** yêu cầu toolchain/Xcode hỗ trợ macro Preview (ví dụ Xcode 15+). Nếu project dùng PreviewProvider, có thể thiết lập environment tương đương. **Preview cho thấy kết cấu**, nhưng không thay thế kiểm tra VoiceOver, bàn phím, màn hình thật hoặc thay đổi cỡ chữ trong Settings.

## 8. UIKit: preferredFont, Auto Layout và UIStackView

UIKit có mô hình View mệnh lệnh, vì vậy cần kết hợp **font được hệ thống scale** với **Auto Layout constraints cho phép chiều cao thay đổi**. Tăng font trong UILabel nhưng giữ một fixed-height constraint nhỏ thường vẫn bị cắt.

### 8.1. UILabel được phép có nhiều dòng

~~~swift
import UIKit

let statusLabel = UILabel()
statusLabel.text = "Đã lưu trên thiết bị — Chờ đồng bộ"
statusLabel.font = UIFont.preferredFont(forTextStyle: .body)
statusLabel.adjustsFontForContentSizeCategory = true
statusLabel.numberOfLines = 0
statusLabel.lineBreakMode = .byWordWrapping
~~~

**numberOfLines = 0** không tự giải quyết mọi constraint. Parent phải cấp **chiều rộng hữu hạn** và cho Label tăng chiều cao. Khi UILabel được bố trí trong UIStackView dọc hoặc constraints phù hợp, Auto Layout mới có chỗ để tăng chiều cao theo số dòng.

### 8.2. Font tùy biến dùng UIFontMetrics

~~~swift
let baseFont = UIFont(name: "BrandFont-Regular", size: 18)
    ?? UIFont.systemFont(ofSize: 18)

let scaled = UIFontMetrics(forTextStyle: .body)
    .scaledFont(for: baseFont)

statusLabel.font = scaled
statusLabel.adjustsFontForContentSizeCategory = true
~~~

Đây là cách hướng tới **font custom có scale theo text style**; cần thử lại khi nội dung thay đổi hoặc UI trait cập nhật theo thiết kế. Trong nhiều UI, semantic font được hệ thống cung cấp là lựa chọn đơn giản hơn. Không khẳng định một font tùy biến có đủ glyph tiếng Việt/emoji nếu chưa kiểm tra fallback.

### 8.3. Dùng UIStackView để chuyển từ hàng sang cột

~~~swift
final class ReportStatusController: UIViewController {
    private let statusLabel = UILabel()
    private let saveButton = UIButton(type: .system)
    private let actionsStack = UIStackView()

    override func viewDidLoad() {
        super.viewDidLoad()

        statusLabel.text = "Đã lưu trên thiết bị — Chờ đồng bộ"
        statusLabel.font = .preferredFont(forTextStyle: .body)
        statusLabel.adjustsFontForContentSizeCategory = true
        statusLabel.numberOfLines = 0

        saveButton.setTitle("Lưu trên thiết bị", for: .normal)
        saveButton.titleLabel?.font =
            UIFont.preferredFont(forTextStyle: .body)
        saveButton.titleLabel?.adjustsFontForContentSizeCategory = true
        saveButton.titleLabel?.numberOfLines = 0
        saveButton.titleLabel?.textAlignment = .center

        actionsStack.spacing = 12
        actionsStack.alignment = .fill
        actionsStack.addArrangedSubview(statusLabel)
        actionsStack.addArrangedSubview(saveButton)

        view.addSubview(actionsStack)
        actionsStack.translatesAutoresizingMaskIntoConstraints = false

        NSLayoutConstraint.activate([
            actionsStack.leadingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.leadingAnchor,
                constant: 16
            ),
            actionsStack.trailingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.trailingAnchor,
                constant: -16
            ),
            actionsStack.topAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.topAnchor,
                constant: 16
            )
        ])

        updateAxis()
    }

    private func updateAxis() {
        actionsStack.axis =
            traitCollection.preferredContentSizeCategory.isAccessibilityCategory
            ? .vertical : .horizontal
    }

    override func traitCollectionDidChange(
        _ previousTraitCollection: UITraitCollection?
    ) {
        super.traitCollectionDidChange(previousTraitCollection)
        updateAxis()
    }
}
~~~

**Đây là ví dụ dạy bố cục, chưa phải màn hình production:** chưa gắn save action, không có vùng cuộn và không bảo đảm hàng ngang luôn vừa trong mọi ngôn ngữ/kích thước cửa sổ. **traitCollectionDidChange** vẫn minh họa mô hình truyền thống; trên các phiên bản iOS mới hơn, Apple có API **đăng ký thay đổi trait** thay thế ở những trường hợp phù hợp, nên đối chiếu SDK đang dùng.

Điểm cần học là **UILabel nhiều dòng + Auto Layout không khóa chiều cao + UIStackView có thể đổi axis**. Nếu chiều rộng thực vẫn hẹp, chọn layout dọc kể cả chưa đến Accessibility size. Không để việc đổi kích thước chữ vô tình tạo nhiều listener/gesture handlers khi view được bố trí lại.

### 8.4. Content hugging, compression resistance và constraints

Khi hai UILabel cùng nằm trong HStack/UIStackView ngang, Auto Layout quyết định **view nào có thể co** và **view nào được ưu tiên giữ kích thước** dựa trên constraints và các priority liên quan. Nếu cả hai đều yêu cầu chiều rộng lớn, hệ thống có thể tạo **ambiguous/unsatisfiable constraints** hoặc cắt chữ.

| Vấn đề | Chỗ cần xem |
| --- | --- |
| Text bị nén thành dấu ba chấm | numberOfLines, lineBreakMode, available width, compression resistance. |
| Button đè nhãn | Stack distribution, spacing, chiều rộng tối thiểu, layout axis. |
| Chữ xuống dòng nhưng không tăng chiều cao | Height constraint, parent clipping, top/bottom constraints. |
| Chỉ lỗi ở landscape | Width class/size, safe area, constraints theo hướng màn hình. |
| Chỉ lỗi khi dịch ngôn ngữ | Chuỗi dài hơn, intrinsic content size, ưu tiên bố cục dọc. |

Không dùng **priority = 1000 cho mọi constraint** rồi cố sửa bằng cách tăng priority chỗ khác. Cần xác định **ràng buộc nào thực sự bắt buộc** và những thành phần nào nên xuống hàng/đổi bố cục.

### 8.5. UIScrollView với Auto Layout

Với một màn hình form dài trong UIKit, có thể dùng UIScrollView chứa UIStackView. Những điểm chính:

1. Cố định **scrollView** với safe area hoặc vùng bố cục theo thiết kế.
2. Ràng buộc **contentStack** với **scrollView.contentLayoutGuide**.
3. Ràng buộc chiều rộng **contentStack** bằng **scrollView.frameLayoutGuide.widthAnchor** cho form dọc, để text có chiều rộng đo được.
4. Tránh fixed-height cho contentStack; để nội dung tính chiều cao từ các arrangedSubviews và spacing.
5. Khi bàn phím hiện, xử lý **keyboardLayoutGuide** (nếu SDK hỗ trợ) hoặc keyboard/safe-area insets phù hợp, bảo đảm trường đang focus nhìn thấy.

Ví dụ skeleton:

~~~swift
let scrollView = UIScrollView()
let contentStack = UIStackView()
contentStack.axis = .vertical
contentStack.spacing = 16

scrollView.addSubview(contentStack)
contentStack.translatesAutoresizingMaskIntoConstraints = false

NSLayoutConstraint.activate([
    contentStack.leadingAnchor.constraint(
        equalTo: scrollView.contentLayoutGuide.leadingAnchor
    ),
    contentStack.trailingAnchor.constraint(
        equalTo: scrollView.contentLayoutGuide.trailingAnchor
    ),
    contentStack.topAnchor.constraint(
        equalTo: scrollView.contentLayoutGuide.topAnchor
    ),
    contentStack.bottomAnchor.constraint(
        equalTo: scrollView.contentLayoutGuide.bottomAnchor
    ),
    contentStack.widthAnchor.constraint(
        equalTo: scrollView.frameLayoutGuide.widthAnchor
    )
])
~~~

Đây **chỉ là phần constraints bên trong scrollView**, còn cần add scrollView vào view cha và ràng buộc bốn cạnh, tạo các field/nút, xử lý keyboard và trạng thái form. Nó minh họa cách tránh một content view có chiều rộng vô hạn hoặc không tính được content size.

### 8.6. Không dùng adjustsFontSizeToFitWidth để chặn Dynamic Type

**UILabel.adjustsFontSizeToFitWidth** và **minimumScaleFactor** có thể giúp một số nhãn đặc biệt vừa một dòng; nhưng nếu giảm chữ một cách mạnh tay cho cảnh báo/nút chính, ứng dụng đang **đi ngược lựa chọn cỡ chữ lớn**. Ưu tiên nhiều dòng, tăng chiều cao, ScrollView và stack dọc.

Khi iOS có accessibility sizes rất lớn, thiết kế có thể cần **thay bố cục**, chứ không chỉ giữ nguyên layout thường và thu chữ cho vừa.

## 9. Những mẫu UI dễ lỗi khi tăng cỡ chữ

Các lỗi cắt nội dung không chỉ xảy ra ở TextView hoặc Text đơn lẻ. Chúng thường xuất hiện khi nhiều thành phần **cạnh tranh cùng một chiều rộng/chiều cao**. Dưới đây là những mẫu cần kiểm tra đầu tiên trong ứng dụng di động.

### 9.1. Badge trạng thái nằm cạnh tiêu đề

**Trường hợp khó:** tiêu đề biên bản dài và badge “Đồng bộ thất bại” cạnh nó. Nếu badge cố giữ trên cùng một hàng, tiêu đề có thể bị rút quá ngắn, còn badge cũng bị cắt.

Giải pháp:

- Cho tiêu đề và badge **xếp dọc** khi chiều rộng hoặc cỡ chữ làm hàng ngang không còn hữu ích.
- Giữ **cả chữ lẫn mã trạng thái/biểu tượng**; không dùng màu đỏ hoặc xanh là thông tin duy nhất.
- Badge không nên có **height cố định** nhỏ hơn chiều cao text nhiều dòng.
- Không dùng một ID của trạng thái cũ sau khi người dùng chuyển biên bản; UI phải render state đúng nguồn.

### 9.2. Nút chính cạnh hai nút phụ

**Trường hợp khó:** ba nút “Lưu”, “Thêm ảnh”, “Đồng bộ ngay” nằm trong một Row/HStack; khi cỡ chữ tăng, ba nút đều không đủ rộng.

Giải pháp khả thi:

1. Ưu tiên nút chính **Lưu trên thiết bị** ở một hàng/vùng độc lập.
2. Đưa các nút phụ xuống dòng hoặc một nhóm hành động có nhãn rõ.
3. Chỉ sử dụng menu overflow cho tác vụ phụ khi chúng vẫn dễ khám phá và truy cập bằng assistive technology.
4. Không ẩn nút Lưu để giữ hàng ngang đẹp.
5. Khi người dùng chưa được cấp quyền camera, nút Thêm ảnh có thể mở lời giải thích; không bị che khuất hoặc biến thành icon không rõ nghĩa.

### 9.3. Form có nhãn nằm trái và ô nhập bên phải

Trong một màn hình rộng, một hàng **“Mã thiết bị” | “A-17”** có thể dễ đọc. Trên điện thoại hẹp với chữ lớn, nhãn có thể chiếm quá nhiều chiều rộng và làm ô nhập quá nhỏ.

Một cách chuyển bố cục:

~~~text
Khi đủ chiều rộng:
Mã thiết bị      [A-17                 ]

Khi hẹp hoặc chữ rất lớn:
Mã thiết bị
[A-17                                ]
~~~

Với nhiều trường, một **cột nhãn trên – input dưới** có thể phù hợp mặc định. Chọn layout không phải theo sở thích lập trình viên, mà theo khả năng đọc, nhập, di chuyển focus và xử lý lỗi.

### 9.4. Dialog, sheet và banner lỗi

Dialog có chiều cao tự nhiên hữu hạn; với chữ lớn và đoạn mô tả dài, nội dung có thể không còn vừa. Cần kiểm tra:

- Dialog/body có thể **cuộn** khi nội dung vượt vùng.
- Tên và chức năng **các nút** không bị cắt.
- Không có nút xác nhận nằm dưới navigation bar/safe area.
- Không buộc người dùng phải dùng cử chỉ khó để đóng trong lúc phần chữ giải thích bị khuất.
- Nếu nội dung dài là phần quan trọng, cân nhắc **màn hình riêng** thay vì cố nhét vào alert nhỏ.

Các component tiêu chuẩn của Material/SwiftUI/UIKit thường có hỗ trợ nhất định, nhưng **không nên mặc định mọi custom dialog/sheet tự hỗ trợ chữ cực lớn**. Đặc biệt cần kiểm tra những dialog do thư viện thứ ba tạo.

### 9.5. Bảng dữ liệu trên điện thoại

Một bảng ba cột “Thiết bị | Thời gian | Trạng thái” có thể không còn dùng được nếu mọi cột chỉ rộng vài ký tự. Với dữ liệu ít cột, có thể chuyển từng row thành **card nhãn – giá trị**:

~~~text
┌──────────────────────────────────────┐
│ Thiết bị                             │
│ Van A-17                             │
│ Thời gian                            │
│ 08:30, ngày kiểm tra                 │
│ Trạng thái                           │
│ Chờ đồng bộ                          │
└──────────────────────────────────────┘
~~~

Không cần luôn luôn chuyển mọi bảng sang card: có những tác vụ so sánh dữ liệu ngang cần bảng/cuộn ngang hợp lý. Nhưng **cuộn ngang** không thể thay thế việc đọc được nội dung; phải kiểm tra dấu hiệu cuộn, tiêu đề cột, focus/trợ năng và độ dài text thực.

### 9.6. Bottom navigation, tab và thanh công cụ

Một số thành phần điều hướng do hệ thống thiết kế có thể có hành vi riêng với label dài và font scale. Nếu dùng **custom bottom bar**, cần:

- Xác định nhãn được hiển thị đầy đủ hay có chiến lược tên ngắn không mơ hồ.
- Không cho các icon/nút chồng vùng chạm của nhau.
- Kiểm tra khi có thêm badge số lượng thông báo.
- Cân nhắc **navigation rail/drawer** hoặc bố cục khác khi vùng ngang quá hẹp.
- Đảm bảo TalkBack/VoiceOver đọc được tên đích và trạng thái đang chọn.

**Không dùng text bé cố định để nhét năm tab vào một điện thoại hẹp**. Nếu chức năng điều hướng quá dày đặc, vấn đề còn thuộc về **kiến trúc thông tin**, không chỉ font size.

## 10. Dịch ngôn ngữ, số liệu và nội dung thực tế

Một thiết kế “không bị cắt” với chuỗi mẫu ngắn có thể vỡ khi dữ liệu và bản dịch dài hơn. Bài kiểm tra phải dùng những câu **có nội dung thật**, không chỉ lặp chữ “ABC”.

### 10.1. Dùng string resources và hệ thống bản địa hóa

Android XML:

~~~xml
<resources>
    <string name="sync_pending">
        Đã lưu trên thiết bị. Biên bản đang chờ đồng bộ.
    </string>
    <string name="save_on_device">Lưu trên thiết bị</string>
    <string name="report_note_hint">Mô tả hiện trạng</string>
</resources>
~~~

SwiftUI sử dụng hệ thống localization qua **String Catalog** hoặc các tài nguyên phù hợp trong dự án; đoạn text literal dùng dạng hỗ trợ localization cần tuân theo thiết kế Apple. Với UIKit, dùng **String(localized:)**, **NSLocalizedString** hoặc cơ chế bản địa hóa của project.

Không hardcode thông điệp lỗi vào ViewModel nếu hệ thống phải hỗ trợ nhiều ngôn ngữ. Một hướng thiết kế là **domain/UI error code + tham số** được giải thích và chuyển thành chuỗi hiển thị tại tầng UI.

### 10.2. Dịch có thể dài hơn rất nhiều

Ví dụ:

| Loại nội dung | Chuỗi ngắn | Chuỗi dài cần thử |
| --- | --- | --- |
| Trạng thái | “Lỗi” | “Đồng bộ không thành công; hãy kết nối mạng và thử lại.” |
| Nút | “Lưu” | “Lưu biên bản trên thiết bị này”. |
| Nhãn form | “Ghi chú” | “Mô tả hiện trạng thiết bị tại thời điểm kiểm tra”. |
| Tên thiết bị | “Van A-17” | “Bộ điều khiển áp suất khu vực kiểm định phía Đông”. |
| Thông báo quyền | “Cần camera” | “Cần cấp quyền sử dụng camera để chụp ảnh minh chứng cho biên bản”. |

Không rút gọn những chuỗi dài bằng cách sửa bản dịch cho vừa **một chiều rộng giả định** nếu điều đó làm mất ý nghĩa. Phần nội dung thiết yếu nên được giữ và layout phải đủ linh hoạt.

### 10.3. Unicode, dấu tiếng Việt và xuống dòng

Tiếng Việt sử dụng dấu, có nhiều ký tự Unicode và cách kết hợp glyph khác nhau theo font. Các ngôn ngữ khác còn có chữ dài không ngắt, chữ viết RTL và quy tắc ngắt dòng riêng.

Khi kiểm thử:

- Chữ **có dấu** không bị cắt phía trên/dưới do line height quá nhỏ hoặc parent clipping.
- Tên thiết bị dài **không có dấu cách** có thể cần chiến lược wrap/scroll hợp lý thay vì đè lên nút.
- Không tự dùng substring theo số **UTF-16 code units** để cắt văn bản mà làm hỏng emoji hoặc grapheme cluster.
- Số lượng, ngày, giờ và đơn vị dùng **formatting theo locale** khi nội dung thật có yêu cầu; không tự nối số với câu mẫu một cách tùy tiện.
- Với RTL, dùng **start/end** hoặc leading/trailing và thử thứ tự biểu tượng, vùng tương tác, không khóa vị trí theo left/right nếu sản phẩm hỗ trợ.

### 10.4. Nội dung có cấu trúc phải giữ ngữ nghĩa

“Đã lưu trên thiết bị” và “Đã đồng bộ lên máy chủ” không chỉ là hai nhãn thay thế nhau. Chúng đại diện cho **hai kết quả nghiệp vụ khác nhau**. Một label bị cắt khiến trạng thái mơ hồ là lỗi sản phẩm.

Tương tự, với form có các trường bắt buộc, ký hiệu dấu sao màu đỏ không phải tín hiệu duy nhất. Cần có **nhãn trường, thông báo lỗi và hướng xử lý** mà người dùng có thể đọc ở cỡ chữ lớn và nhận biết qua screen reader.

## 11. Màn hình hẹp, landscape, multi-window và insets

Tăng cỡ chữ khiến **chiều cao và chiều rộng hữu dụng** có thể thay đổi trong trải nghiệm, đặc biệt khi người dùng mở bàn phím hoặc chạy ứng dụng trong cửa sổ nhỏ.

### 11.1. Tư duy theo cửa sổ hiện tại

Không nên gắn quy tắc “tablet thì hai cột, điện thoại thì một cột” mà bỏ qua **Split View/multi-window**. Kích thước cửa sổ ứng dụng mới là dữ kiện quan trọng.

| Điều kiện | Thay đổi UX có thể cần |
| --- | --- |
| Điện thoại dọc, chữ mặc định | Hai thông tin ngắn có thể cùng hàng, danh sách hiển thị nhiều item. |
| Điện thoại dọc, chữ rất lớn | Nhãn và trạng thái chuyển sang nhiều dòng, ít item hơn nhưng vẫn cuộn. |
| Điện thoại ngang, chữ lớn | Chiều cao ít; ưu tiên vùng cuộn, giảm phần trang trí, giữ nút truy cập được. |
| Tablet split screen hẹp | Reflow giống điện thoại, không giữ hai cột chỉ vì thiết bị là tablet. |
| iPad nhiều scene | Mỗi scene có vùng layout/trạng thái cuộn riêng, nội dung dữ liệu có thể chia sẻ qua repository. |
| Thiết bị gập thay đổi kích thước | Cập nhật bố cục theo không gian thực và tránh mất dữ liệu form khi Activity recreation. |

### 11.2. Safe area và WindowInsets không tự giải quyết clipping

**Android WindowInsets** và **iOS safe area** cho biết những vùng ảnh hưởng bởi thanh hệ thống/cắt màn hình/bàn phím theo API tương ứng. Chúng không tự thay đổi **maxLines = 1** thành nhiều dòng.

Một màn hình cần cả hai:

1. **Layout có thể co giãn/scroll** theo nội dung chữ.
2. **Inset handling** để không che nội dung ở rìa màn hình.

Ví dụ lỗi thường gặp là áp padding từ Scaffold/WindowInsets **hai lần** rồi làm không gian cho text nhỏ hơn không cần thiết. Lỗi đối nghịch là không áp inset, khiến nút dưới cùng bị navigation bar che.

### 11.3. Bàn phím và focus có thể làm lỗi nghiêm trọng hơn

Ở cỡ chữ lớn, mỗi field cần nhiều dòng hơn; khi người dùng focus ô ghi chú, bàn phím chiếm thêm chiều cao. Một phép thử đúng nên:

1. Mở màn hình nhập, tăng font.
2. Cuộn tới trường cuối.
3. Gõ một đoạn dài gồm nhiều dòng.
4. Đưa con trỏ vào giữa đoạn để kiểm tra scroll/focus.
5. Tìm nút Lưu và thực hiện tác vụ.
6. Đóng bàn phím rồi xác minh trạng thái và nội dung không bị mất.

Nếu nút không thể chạm vì bàn phím che, chỉ tăng zIndex/elevation của nút có thể làm nó che nội dung khác. Cần sửa **bố cục cuộn và inset**.

### 11.4. Trạng thái màn hình và vòng đời

Thay đổi cỡ chữ hoặc cấu hình có thể kích hoạt update/recreation tùy framework. Màn hình phải tách:

- **Trạng thái UI ngắn hạn:** vị trí cuộn, tab được chọn, text chưa commit theo đặc tả; dùng state restoration phù hợp.
- **Dữ liệu nghiệp vụ đã cam kết:** bản ghi biên bản, ảnh và trạng thái đồng bộ; nằm trong repository/storage.
- **Ý định nghiệp vụ cần tiếp tục:** hàng đợi gửi khi mạng trở lại; có thể dùng WorkManager trên Android hoặc API nền phù hợp với iOS.

**Không gọi lại chức năng lưu hoặc upload chỉ vì render/recomposition diễn ra sau thay đổi cỡ chữ**. Người dùng tăng font là thay đổi nhu cầu hiển thị, không phải một yêu cầu gửi dữ liệu mới.

## 12. TalkBack, VoiceOver và nội dung được đọc đầy đủ

**Chữ lớn** và **screen reader** thường được kiểm thử cùng nhau nhưng không thay thế nhau. Một Text có thể được TalkBack đọc đầy đủ trong khi mắt người dùng chỉ thấy một nửa câu bị clip; đó vẫn là lỗi hiển thị. Ngược lại, text nhìn thấy đầy đủ nhưng một IconButton không có nhãn sẽ gây khó khăn cho người dùng screen reader.

### 12.1. Android: semantics và contentDescription

Ví dụ Compose:

~~~kotlin
@Composable
fun CameraAction(onOpenCamera: () -> Unit) {
    IconButton(onClick = onOpenCamera) {
        Icon(
            imageVector = Icons.Default.CameraAlt,
            contentDescription = "Chụp ảnh minh chứng"
        )
    }
}
~~~

Các icon phải được cung cấp bởi thư viện icon tương ứng của dự án; code chỉ minh họa cách đặt nhãn. Nếu màn hình đã có một nút text **“Chụp ảnh minh chứng”**, một icon nằm cạnh chỉ để trang trí có thể dùng **contentDescription = null** để tránh đọc lặp.

Trong Android Views:

~~~xml
<ImageButton
    android:id="@+id/cameraButton"
    android:layout_width="48dp"
    android:layout_height="48dp"
    android:src="@drawable/ic_camera"
    android:contentDescription="@string/camera_action_description" />
~~~

Ví dụ cần resource **ic_camera** và **camera_action_description**. Đối với nội dung nghiệp vụ quan trọng như trạng thái đồng bộ, đừng thay bằng icon xanh/đỏ mà không có **văn bản có nghĩa**.

### 12.2. Không ép một semantics label thay cho text hiển thị bị cắt

Giả sử UI chỉ vẽ “Đã lưu...” nhưng accessibilityLabel là “Đã lưu trên thiết bị; chờ đồng bộ”. Screen reader có thể đọc đầy đủ, song người dùng **không dùng screen reader mà cần chữ lớn** vẫn không nhận đủ thông tin.

Thứ tự ưu tiên:

1. Cho **văn bản nhìn thấy** đủ nghĩa khi có thể.
2. Cấu trúc semantics/accessibility label **không thiếu/không lặp**.
3. Thử cỡ chữ lớn và screen reader **độc lập rồi phối hợp**.
4. Với các preview được cắt có chủ ý, cung cấp hành động xem toàn văn có nhãn rõ.

### 12.3. iOS: VoiceOver, label và hint

SwiftUI có thể dùng accessibilityLabel/hint cho control có hành vi đặc biệt:

~~~swift
Button {
    onOpenCamera()
} label: {
    Image(systemName: "camera")
}
.accessibilityLabel("Chụp ảnh minh chứng")
.accessibilityHint("Mở chức năng chụp ảnh cho biên bản hiện tại")
~~~

Đây là một đoạn **SwiftUI nằm trong View có onOpenCamera**, không phải file độc lập. Với Button đã có text rõ ràng, thường không cần override label một cách không cần thiết. Nhãn/hint nên được bản địa hóa theo tài nguyên iOS tương ứng.

Trong UIKit, **accessibilityLabel**, **accessibilityHint** và các traits có thể cần cấu hình cho control tự tạo. Nhưng **UILabel/Text** vốn có ngữ nghĩa nên không nên tùy tiện gộp tất cả khiến screen reader mất cấu trúc hoặc khả năng tương tác từng trường.

### 12.4. Thông báo lỗi và thay đổi trạng thái

Khi từ **“Đang lưu”** sang **“Lưu thất bại”**, người dùng cần nhận biết kết quả; không thể chỉ đổi màu. Có thể dùng semantics/live region/announcement theo API của nền tảng khi thực sự cần thông báo chủ động, nhưng tránh đọc liên tục các trạng thái thay đổi từng phần trăm hoặc mọi recomposition.

Với Android, **accessibilityLiveRegion** trong XML hoặc semantics thích hợp trong Compose có thể hỗ trợ tình huống thông tin thay đổi. Với iOS, VoiceOver announcements và APIs liên quan có những giới hạn/phạm vi riêng. **Hãy kiểm tra hành vi thật trên thiết bị**, không giả định cứ set thuộc tính là một thông điệp chắc chắn được phát cho mọi người dùng.

### 12.5. Focus và thứ tự đọc khi bố cục đổi

Khi giao diện đổi từ Row sang Column:

- Thứ tự đọc nên theo **trình tự ý nghĩa**: tên biên bản → trạng thái → hành động.
- Chuyển bố cục không được đưa focus nhảy vào control bị ẩn hoặc trùng.
- Nút được chuyển xuống dòng vẫn cần có thể truy cập bằng bàn phím, Switch Access và touch.
- Dialog xuất hiện do lỗi quyền phải có **focus** và đường đóng/quay lại hợp lý.
- Với hai vùng trên tablet, kiểm tra thứ tự chuyển giữa list/detail khi text scale lớn.

**Không ép thứ tự accessibility thủ công nếu cấu trúc giao diện tự nhiên đã đúng.** Chỉ điều chỉnh khi đo/thử chứng minh thứ tự mặc định khó hiểu, vì override quá nhiều có thể tạo trải nghiệm khác lạ ở các kích thước màn hình khác.

### 12.6. Phóng đại màn hình và độ tương phản

Người dùng có thể vừa bật chữ lớn vừa dùng **magnification/zoom**, **Bold Text**, tăng tương phản hoặc giảm chuyển động. Một UI được thiết kế cho text wrapping, touch target lớn và cuộn hợp lý thường chịu được các thay đổi này tốt hơn UI dựa trên tọa độ tuyệt đối.

Kiểm tra những trạng thái đặc biệt:

- Dùng **chữ đậm** không làm tiêu đề tràn hoặc đẩy status ra khỏi màn hình.
- Dùng **contrast cao** không làm nhãn và icon mất phân biệt.
- **Magnification** không làm các control chính nằm trong vùng không thể tiếp cận.
- Không dùng animation/phản hồi hình ảnh là nguồn thông tin duy nhất; thông điệp trạng thái cần có từ ngữ rõ ràng.

## 13. Kiểm thử cỡ chữ lớn: từ Preview đến thiết bị thật

### 13.1. Vì sao test cần nhiều lớp?

| Lớp kiểm thử | Có thể chứng minh | Không thể kết luận chỉ từ lớp này |
| --- | --- | --- |
| **Compose/SwiftUI Preview** | Layout với dữ liệu giả, cỡ chữ/màn hình được cấu hình. | Keyboard thật, VoiceOver/TalkBack, persistence, mọi font fallback trên thiết bị. |
| **Unit test** | UI model có nội dung lỗi đầy đủ, phân loại trạng thái, không tự rút gọn dữ liệu. | Text có bị clip khi render thật hay không. |
| **Compose UI Test/Espresso/XCTest UI** | Element tồn tại, có thể tìm/chạm/nhập liệu, điều hướng và cập nhật state trong test. | Mọi glyph có bị cắt theo pixel hay không nếu không có đo/screenshot. |
| **Screenshot/golden/visual review** | Phát hiện clipping/overlap trên cấu hình đã chụp và so sánh. | Hành vi focus/VoiceOver, trạng thái sau keyboard, quá trình backend. |
| **Device test và assistive tech** | Đọc, chạm, cuộn, keyboard/insets, text scale của OS trên phần cứng thực. | Tất cả loại thiết bị/ngôn ngữ nếu ma trận thử còn hẹp. |

**Mỗi lớp cung cấp bằng chứng khác nhau.** Một UI test có assert text “Lưu trên thiết bị” xuất hiện trong cây semantics vẫn có thể PASS khi hình ảnh của text bị cắt nửa câu. Cần có **visual inspection hoặc kiểm tra bounds/layout phù hợp**, bên cạnh kiểm thử tương tác.

### 13.2. Compose Preview với cỡ chữ lớn

~~~kotlin
@Preview(
    name = "Narrow - large text",
    showBackground = true,
    widthDp = 320,
    fontScale = 2.0f
)
@Composable
private fun LargeTextReportPreview() {
    MaterialTheme {
        FlexibleReportHeader(
            title = "Bộ điều khiển áp suất khu vực kiểm định phía Đông",
            syncStatus = "Đã lưu trên thiết bị; đang chờ đồng bộ"
        )
    }
}
~~~

Đoạn này dùng các Composable đã định nghĩa ở mục 5 và yêu cầu import **androidx.compose.ui.tooling.preview.Preview**/thư viện tương ứng. **fontScale = 2.0f** là cấu hình mô phỏng trong Preview, không bảo đảm mọi hành vi scale phi tuyến/thiết bị thật giống hệt. Cũng nên Preview **font mặc định, night mode, ngôn ngữ khác và layout có lỗi**.

### 13.3. SwiftUI Preview nhiều Dynamic Type sizes

~~~swift
#Preview("Default") {
    ReportTitleView(
        reportCode: "R-101",
        deviceName: "Van A-17"
    )
    .padding()
}

#Preview("Accessibility large") {
    ReportTitleView(
        reportCode: "R-101",
        deviceName: "Bộ điều khiển áp suất khu vực kiểm định phía Đông"
    )
    .padding()
    .environment(\.dynamicTypeSize, .accessibility4)
}
~~~

Đây là ví dụ dùng **#Preview** của toolchain hỗ trợ. Nếu project target iOS thấp hoặc dùng hệ preview cũ, có thể dùng phương án tương ứng. Sau Preview, vẫn cần **Simulator/thiết bị thật** để kiểm tra truy cập của VoiceOver, bàn phím và thay đổi hệ thống.

### 13.4. Test thao tác, không chỉ assert text

Đối với FieldNotes, một UI test có thể:

1. Mở editor với cỡ chữ lớn đã cấu hình trong môi trường test.
2. Xác minh tiêu đề, nhãn, trạng thái lưu và nút **Lưu trên thiết bị** hiện đầy đủ.
3. Gõ một đoạn ghi chú dài và mở bàn phím.
4. Cuộn đến nút Lưu rồi chạm được.
5. Cho repository giả trả lỗi; xác minh **thông báo lỗi đầy đủ và cách thử lại**.
6. Cho repository trả thành công; xác minh thông điệp **đã lưu cục bộ, chờ đồng bộ**, không gộp nhầm thành synced.

Với Compose UI Test, có thể dùng **onNodeWithText, onNodeWithTag, performClick, performTextInput, assertIsDisplayed** theo semantics tree. Với Android Views có thể dùng **Espresso onView/withId/typeText/scrollTo/click**; với iOS dùng **XCTest/XCUITest**. Những assertion này phải được kết hợp **ảnh chụp/đo bounds hoặc quan sát bằng mắt** để phát hiện clipping thật.

### 13.5. Kiểm tra qua Settings của hệ điều hành

Một kịch bản manual đáng tin:

1. Ghi nhận **model máy, OS, kích thước cửa sổ, locale và phiên bản app**.
2. Vào Settings của thiết bị, chọn một cỡ chữ lớn theo API/UX của hệ điều hành.
3. Quay lại app, xác minh Activity/scene nhận thay đổi hoặc được tạo lại theo cách nền tảng cho phép.
4. Mở các màn hình quan trọng; cuộn đến cuối mọi form và dialog.
5. Chụp ảnh màn hình và ghi nhận điểm cắt/tràn/che bằng mô tả vị trí cụ thể.
6. Lặp lại ở mức chữ cao hơn và ở cửa sổ hẹp/landscape.
7. Khôi phục lại cài đặt máy sau khi kiểm thử nếu cần, để các phép thử tiếp theo có điều kiện đầu vào rõ.

**Không gọi đây là kiểm thử của toàn bộ thị trường thiết bị** nếu mới dùng một máy. Hãy chọn ma trận đại diện theo min/max Android/iOS hỗ trợ, màn hình hẹp/rộng, các locale chính và một số thiết bị thật.

### 13.6. Ma trận kiểm thử gợi ý

| Mã | Điều kiện | Kịch bản | Tiêu chí PASS |
| --- | --- | --- | --- |
| **T01** | Android mặc định | Danh sách + editor. | Chữ, nút và trạng thái hiển thị đủ nghĩa. |
| **T02** | Android font lớn | Card có tiêu đề dài và badge. | Reflow hoặc xuống dòng; không overlap/clip. |
| **T03** | Android font rất lớn | Form nhiều trường + bàn phím. | Cuộn đến nút Lưu; ô nhập, lỗi và nút còn dùng được. |
| **T04** | Android TextView/XML | Nhãn cảnh báo dài. | wrap_content, dòng chữ không bị che bởi parent cố định. |
| **T05** | iOS Dynamic Type thường | Màn hình danh sách. | Semantic fonts scale, bố cục rõ ràng. |
| **T06** | iOS Accessibility size | Header trạng thái + nút. | Stack chuyển cách bố trí phù hợp, nội dung không bị cắt. |
| **T07** | iOS UIKit | UILabel trong UIStackView/Auto Layout. | Có đủ nhiều dòng, không warning constraint không giải quyết. |
| **T08** | Cửa sổ hẹp/landscape | Mở trạng thái lỗi và dialog. | Nội dung quan trọng đọc được, nút xác nhận/đóng chạm được. |
| **T09** | Locale dài + font lớn | Dịch thông điệp lỗi, nhãn form, tên thiết bị. | Không che/tràn; giữ ý nghĩa và ngắt dòng. |
| **T10** | Font lớn + TalkBack | Đọc card, field và nút Lưu. | Thứ tự focus, nhãn/role, trạng thái đúng và không đọc lặp vô nghĩa. |
| **T11** | Font lớn + VoiceOver | Mở SwiftUI/UIKit detail. | Nhãn và hint đúng; vùng chạm và focus hợp lý. |
| **T12** | Offline + font lớn | Lưu biên bản với 2 ảnh thử. | UI chỉ báo saved locally sau commit; status đầy đủ, không mất ảnh. |
| **T13** | Thất bại đồng bộ | Hiển thị lỗi dài và nút Retry. | Không giấu nguyên nhân/đường xử lý bằng ellipsis. |
| **T14** | Thay cỡ chữ giữa phiên | Quay lại app khi editor đang có state. | UI reflow, draft không bị mất trái đặc tả, không gửi request trùng. |
| **T15** | Chữ rất lớn + content scroll | Mở một danh sách dài, nhập form, quay lại. | Vị trí/focus và điều hướng có thể phục hồi; thao tác cuối vẫn tới được. |
| **T16** | Font lớn + display zoom/magnification | Mở các control chính. | Có thể nhìn/tìm/chạm, không bị clip/overlap nghiêm trọng. |

Với các trạng thái **chưa chạy**, ghi **NOT RUN** thay vì tự đánh dấu PASS. Nếu T12/T13 dùng fake repository, ghi rõ mức kiểm thử; để kết luận persistence/đồng bộ thật phải kiểm tra storage và response server tương ứng.

## 14. Giải pháp đa nền tảng và các thành phần nhúng

Khi dùng Flutter, React Native, Compose Multiplatform hoặc hybrid WebView, không nên nghĩ rằng framework tự tạo ra một chuẩn scaling **giống nhau trên mọi hệ điều hành**. Android và iOS vẫn có cài đặt cỡ chữ, screen reader, bàn phím và yêu cầu tương tác riêng. Các plugin native cho camera, ảnh, permission hoặc thông báo cũng cần được kiểm tra như phần UI tương ứng.

### 14.1. Flutter: TextScaler và bố cục có thể co giãn

Flutter dùng các **Text widget** trong layout tree. Phiên bản framework mới cung cấp **TextScaler** để mô tả cách scale text, bao gồm trường hợp hệ điều hành có cơ chế không tuyến tính. Cần tránh code tự nhân một font size cố định rồi gán cho mọi Text như một phép thay thế cho scaling nền tảng.

~~~dart
import 'package:flutter/material.dart';

class ReportStatusCard extends StatelessWidget {
  const ReportStatusCard({
    super.key,
    required this.status,
  });

  final String status;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Text(
          status,
          style: Theme.of(context).textTheme.bodyLarge,
          softWrap: true,
        ),
      ),
    );
  }
}
~~~

Đoạn này dùng theme của ứng dụng và **không ép maxLines = 1**, cho Text có khả năng xuống dòng. Nếu card nằm trong một Row có chỗ ngang rất hạn chế, có thể cần **Flexible/Expanded hoặc chuyển Column**. Trên Flutter, các control và container vẫn tuân thủ constraints; **TextScaler không sửa một Row bố trí sai**.

Khi cần đọc scaler của môi trường, Flutter có **MediaQuery.textScalerOf(context)** ở các phiên bản hỗ trợ API. Không nên tùy tiện override MediaQuery cho toàn app để buộc **noScaling** vì layout bị tràn; cần điều chỉnh bố cục và kiểm tra phiên bản Flutter thực.

### 14.2. React Native: cho phép font scaling và flex layout

Trong React Native, **Text/TextInput** có các thuộc tính liên quan tới **allowFontScaling**; đừng vô hiệu hóa font scaling toàn ứng dụng chỉ để tránh một hàng bị vỡ. Ví dụ:

~~~tsx
import React from 'react';
import {Text, View, StyleSheet} from 'react-native';

export function ReportStatus({status}: {status: string}) {
  return (
    <View style={styles.panel}>
      <Text allowFontScaling style={styles.message}>
        {status}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  panel: {
    padding: 16,
    width: '100%',
  },
  message: {
    flexShrink: 1,
    fontSize: 16,
  },
});
~~~

Đây là ví dụ TypeScript/React Native, không phải màn hình hoàn chỉnh. **allowFontScaling** chỉ thể hiện chủ đích cho phép scaling; cần xem phiên bản framework, fontSize, lineHeight, các props liên quan và cấu trúc flex parent. Với một Row/HStack phức tạp, **flexShrink** có thể giúp text nhận phần không gian khả dụng nhưng không tự bảo đảm mọi thông điệp dài hiển thị đủ; có thể cần chuyển thành **View xếp dọc**.

### 14.3. Kotlin Multiplatform/Compose Multiplatform

Nếu dùng Compose ở cả Android và iOS, cùng một component có thể chia sẻ phần mô tả UI. Nhưng **font metrics, input method, accessibility integration và hệ thống scale** vẫn có khác biệt. Một Preview Android không đủ chứng minh bản iOS không clip; cần thử cùng nội dung và điều kiện chữ lớn trên iPhone.

Những đoạn code dùng Android lifecycle hoặc quyền truy cập đặc thù không nên được “chia sẻ” mù quáng; thay vào đó, chia sẻ UI model và quy tắc hiển thị khi thích hợp, còn **permission, camera, text scaling/insets và hệ thống trợ năng** được kiểm tra ở host nền tảng.

### 14.4. Hybrid WebView và nội dung HTML

WebView hiển thị HTML/CSS bên trong ứng dụng native, có thêm những biến số như **viewport, font CSS, rem/em, user text scaling, zoom và kích thước WebView**.

Một cấu trúc web dễ thích ứng hơn pixel cứng:

~~~css
.report-status {
  font-size: 1rem;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.report-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.report-actions button {
  min-height: 2.75rem;
  white-space: normal;
}
~~~

Đoạn CSS này minh họa **đơn vị tương đối, wrap và nút nhiều dòng**, nhưng không tự chứng minh WebView tuân thủ mọi cài đặt chữ lớn của Android/iOS. Cần thử trên runtime WebView thực, kiểm tra cấu hình text zoom, viewport và bridge native khi user tăng cỡ chữ. Các CSS như **overflow: hidden** và **text-overflow: ellipsis** trên cảnh báo lỗi có thể làm mất thông tin quan trọng.

### 14.5. Khi phải chọn native hay đa nền tảng

| Yếu tố | Câu hỏi đánh giá |
| --- | --- |
| **Hệ thống chữ lớn** | Framework/plugin có tôn trọng font scaling Android và Dynamic Type iOS không? |
| **Trợ năng** | Có semantics/labels/focus rõ, tích hợp TalkBack và VoiceOver đúng không? |
| **Tùy biến UI** | Có chuyển layout, wrap text và quản lý keyboard/insets dễ kiểm thử không? |
| **SDK gốc** | Camera/ảnh/permission có dialog hoặc màn hình native riêng cần kiểm thử cỡ chữ không? |
| **Kiểm thử** | Có visual tests theo cấu hình và chạy trên Android/iOS thật không? |
| **Bảo trì** | Khi OS/framework thay đổi scaling hay layout, đội có thể sửa phần UI/native adapter không? |

Sự lựa chọn không nên dựa vào việc Flutter/React Native/Compose **“có tự động scale font”** như một checkbox duy nhất. Cần đánh giá **khả năng hoàn thành tác vụ thực** trong nhiều cấu hình trợ năng, và chi phí duy trì code native khi các yêu cầu hệ điều hành thay đổi.

## 15. Quy trình chẩn đoán khi một màn hình bị cắt chữ

Một bug report “chữ bị mất trên điện thoại của khách hàng” cần được điều tra từ **dữ liệu, cỡ chữ, constraints và trạng thái**. Thêm một padding ngẫu nhiên có thể che lỗi ở thiết bị này nhưng làm vỡ thiết bị khác.

### 15.1. Cây quyết định

~~~mermaid
flowchart TD
    A["Người dùng báo không đọc/thao tác được"] --> B{"Hiện tượng cụ thể?"}
    B -->|Có dấu ba chấm| C["maxLines/lineLimit/ellipsize"]
    B -->|Chữ đè nội dung| D["Width constraints / Row HStack"]
    B -->|Chữ bị cắt mép trên/dưới| E["Fixed height / lineHeight / clipping"]
    B -->|Nút nằm ngoài màn hình| F["Scroll / keyboard / safe area / insets"]
    B -->|Chỉ xảy ra khi đổi ngôn ngữ| G["Chuỗi dài, Unicode, locale, RTL"]
    C --> H["Chọn reflow, wrap, cuộn hoặc preview có detail"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["Thử lại cùng cấu hình + nhiều mức chữ"]
    I --> J["Kiểm tra thao tác & screen reader"]
~~~

### 15.2. Cần thu những dữ kiện nào?

Trước khi sửa, ghi:

- **Nền tảng:** Android hay iOS; phiên bản OS và framework nếu biết.
- **Môi trường:** model thiết bị, orientation, kích thước cửa sổ, display zoom và cỡ chữ người dùng.
- **Ngôn ngữ và nội dung:** locale, độ dài text, trạng thái screen (success/error/empty/pending).
- **Bố cục:** parent là Row/Column, ConstraintLayout, HStack/VStack, ScrollView hay dialog; có fixed height, maxLines, ellipsis, clipping không?
- **Tình trạng bàn phím và insets:** IME có mở không, nút bị che ở đáy hay mất khỏi content?
- **Khả năng thao tác:** người dùng có cuộn tới nội dung không, focus vào nút được không?
- **Bằng chứng:** screenshot/screen recording đã ẩn nội dung nhạy cảm, view hierarchy/constraints hoặc log layout phù hợp.

**Không dùng ảnh chụp có ghi chú, địa chỉ, ảnh khách hàng hay token thật** khi gửi bug report. Sử dụng dữ liệu thử có cấu trúc tương đương để tái hiện.

### 15.3. Công cụ điều tra theo nền tảng

| Nền tảng | Công cụ/điểm quan sát | Dấu hiệu cần tìm |
| --- | --- | --- |
| **Android Compose** | Preview nhiều fontScale, Layout Inspector, Compose tools, screenshot. | Constraints, height, modifier clip, row overflow, text wrapping. |
| **Android Views** | Layout Inspector, View hierarchy, constraint warnings, Logcat. | Fixed height, ellipsize, parent clipping, visibility, overlay. |
| **iOS SwiftUI** | Xcode Previews/Simulator, environment Dynamic Type, Accessibility Inspector. | Text rút gọn, HStack thiếu width, frame cố định, safe area. |
| **iOS UIKit** | Debug View Hierarchy, Auto Layout warnings, Accessibility Inspector. | Unsatisfiable constraints, intrinsic content size, numberOfLines, clipping. |
| **Đa nền tảng** | Framework inspector + trình xem native trên từng OS. | Bridge/native dialog có scaling khác với UI chung, font fallback. |

**Memory Profiler** có thể hữu ích nếu màn hình giữ view/bitmap cũ gây áp lực bộ nhớ, nhưng không nên gọi mọi lỗi cắt chữ là memory leak. Với chữ bị cắt, **layout/measurement evidence** thường quan trọng hơn heap dump.

### 15.4. Những cách sửa nhanh thường gây hại

| Workaround | Vì sao chưa đúng? | Cách giải quyết có cơ sở |
| --- | --- | --- |
| **Khóa fontScale = 1** trên Android. | Vô hiệu nhu cầu chữ lớn của người dùng. | Sửa constraints, wrap, reflow và scroll. |
| **Đặt .dynamicTypeSize giới hạn thấp** cho toàn SwiftUI app. | Chặn mức Accessibility chỉ vì layout chưa linh hoạt. | Dùng semantic fonts và bố cục thích ứng. |
| **minimumScaleFactor(0.5)** cho mọi nút. | Thu chữ quá nhỏ so với yêu cầu người dùng. | Nút nhiều dòng, xếp dọc hoặc content ưu tiên. |
| **maxLines = 1 + ellipsis** trên cảnh báo lỗi. | Giấu nguyên nhân và hành động cần làm. | Cho nhiều dòng/vùng cuộn, có thể mở giải thích đầy đủ. |
| **Fixed height lớn hơn một chút**. | Chỉ phù hợp một mức chữ; mức lớn hơn lại vỡ. | Chiều cao theo nội dung, constraints và scroll. |
| **Tăng padding không kiểm tra inset**. | Có thể giảm không gian và tạo padding kép. | Kiểm tra safe area/WindowInsets và cấu trúc parent. |
| **Giấu label, để icon thôi**. | Khó hiểu và có thể không accessible. | Giữ nhãn hoặc thiết kế control có tên/hint hợp lệ. |
| **Chỉ đổi bản dịch ngắn đi**. | Dịch mất nghĩa và khó duy trì. | UI được thiết kế cho chuỗi dài. |
| **Chỉ kiểm tra screenshot ở mặc định**. | Bỏ sót font lớn, keyboard, locale, screen reader. | Ma trận kiểm thử và bằng chứng đa cấu hình. |

### 15.5. Một ví dụ phân tích lỗi cụ thể

**Báo cáo giả định:** “Ở cỡ chữ Accessibility, nút Lưu trên iPhone không thể bấm.”

Các bước điều tra:

1. Tái hiện trong iOS Simulator/thiết bị với Dynamic Type lớn.
2. Xem nút có hiện nhưng **bị overlay che**, hay thực sự nằm ngoài vùng ScrollView.
3. Kiểm tra HStack của màn hình có bị thiếu chiều cao do **frame(height:)** hoặc toolbar bị khóa hay không.
4. Kiểm tra **safe area, keyboard và screen bounds** khi có focus.
5. Chuyển nhóm control sang **VStack**, cho nội dung cuộn và text nhiều dòng khi thích hợp.
6. Thử lại cỡ chữ mặc định, accessibility lớn, landscape và một bản dịch dài.
7. Chạm nút thật, kiểm tra callback đúng một lần và repository trả kết quả; không chỉ nhìn thấy nút đã hiện.

**Ví dụ đối chiếu khác trên Android:** nếu TextView có nhiều dòng nhưng chữ cuối vẫn biến mất, hãy kiểm tra **parent có fixed height/clipChildren hoặc được đặt trong row chiều cao cố định** trước khi chỉnh textSize. Không có ích khi chỉ bỏ ellipsize ở child nếu parent vẫn cắt vùng hiển thị.

### 15.6. Đánh giá mức độ ưu tiên sửa lỗi

Một nhãn phụ của metadata bị cắt khi người dùng mở card còn đủ nội dung có thể có mức ưu tiên khác với lỗi **không thể nhấn nút cấp cứu, lưu dữ liệu hoặc xem cảnh báo lỗi**. Khi phân loại lỗi:

- **Cao:** mất nội dung quan trọng dẫn tới hành động sai, thao tác chính không thể thực hiện, cảnh báo và quyền bị che, dữ liệu có nguy cơ không được lưu.
- **Trung bình:** thông tin phụ bị rút gọn không đúng thiết kế nhưng có đường xem đầy đủ, cần điều chỉnh để tiếp cận nhất quán.
- **Cần đánh giá cụ thể:** yếu tố trang trí, preview có chủ đích, khoảng cách không đẹp nhưng không ảnh hưởng đọc/chạm.

Đây là **khung tham khảo**, không thay thế chính sách ưu tiên, tiêu chuẩn pháp lý hoặc yêu cầu tiếp cận cụ thể của tổ chức. Dù lỗi chưa gây mất dữ liệu, vẫn không nên mặc định nhu cầu chữ lớn chỉ là vấn đề thẩm mỹ.

## 16. Bài thực hành: sửa một màn hình FieldNotes bị cắt chữ

### 16.1. Đề bài và dữ liệu giả định

Nhóm phát triển FieldNotes đang chuẩn bị một màn hình **chi tiết biên bản kiểm tra** trên Android và iOS. Màn hình dùng để xem báo cáo, sửa ghi chú và lưu dữ liệu cục bộ. Dữ liệu thử:

| Thuộc tính | Giá trị |
| --- | --- |
| **Mã biên bản** | R-101 |
| **Tên thiết bị** | Bộ điều khiển áp suất khu vực kiểm định phía Đông |
| **Mã thiết bị** | A-17 |
| **Ghi chú** | Sau khi kiểm tra van, kỹ thuật viên cần xác nhận tình trạng hoạt động và chụp ảnh minh chứng trước khi chuyển báo cáo cho người phụ trách. |
| **Trạng thái khi chưa gửi** | Đã lưu trên thiết bị — Chờ đồng bộ |
| **Thông báo lỗi đồng bộ giả định** | Không thể đồng bộ biên bản. Máy chủ chưa xác nhận dữ liệu; hãy kiểm tra kết nối và thử lại. |
| **Hành động chính** | Lưu trên thiết bị |
| **Hành động phụ** | Thêm ảnh minh chứng, Xem trạng thái đồng bộ |

Các ID và chuỗi là **dữ liệu giả cho bài tập**; không phải dữ liệu khách hàng hay kết quả đo thực. Một phiên bản UI hiện tại có các vấn đề:

1. Tên thiết bị và trạng thái nằm cùng một hàng, có **height = 56dp/56pt** cố định.
2. Trạng thái dùng **một dòng và dấu ba chấm**, đôi lúc chỉ còn chữ “Đã lưu…”.
3. Ba nút nằm ngang, tên nút bị rút gọn khi người dùng tăng chữ.
4. Trường ghi chú có nhiều dòng nhưng nút Lưu bị bàn phím che.
5. Lỗi đồng bộ được hiển thị màu đỏ, không có văn bản đầy đủ khi font lớn.
6. Trên một số màn hình có hình camera không có accessibility label.

**Yêu cầu:** thiết kế lại để văn bản quan trọng vẫn đọc được, thao tác được và không làm sai ngữ nghĩa lưu/đồng bộ. Không được “sửa” bằng cách vô hiệu hóa cỡ chữ người dùng chọn.

### 16.2. Nhiệm vụ A — Phân tích và ưu tiên lỗi

Hãy phân loại mỗi triệu chứng vào một hoặc nhiều nhóm:

- **Truncation**, **overflow**, **overlap/occlusion**, **unreachable content**.
- Lỗi **semantics/accessibility**.
- Lỗi **ngữ nghĩa nghiệp vụ** nếu trạng thái bị rút gọn khiến người dùng hiểu sai.

Nêu ít nhất **ba dữ kiện** cần thu khi tái hiện: font size/Dynamic Type level, cửa sổ, orientation, keyboard, locale, hình ảnh hoặc view constraints. Giải thích vì sao thay mọi text thành một dòng và giảm font không phải lời giải.

### 16.3. Nhiệm vụ B — Jetpack Compose

Xây một màn hình có:

1. **ReportHeader** nhận tên thiết bị và trạng thái dưới dạng String/state, không hardcode.
2. **Bố cục ngang khi vừa**, có thể **chuyển dọc** khi chữ hoặc vùng cửa sổ làm text không đủ chỗ.
3. **Text** cho phép nhiều dòng, dùng MaterialTheme typography.
4. **Nút Lưu** với chiều cao theo nội dung, một hoặc hai nút phụ có thể chuyển xuống hàng.
5. **Column cuộn hoặc LazyColumn phù hợp** cho ghi chú dài và bàn phím.
6. **Icon camera có contentDescription**; trạng thái có chữ, không chỉ biểu tượng/màu.

Tạo ít nhất **ba @Preview**: mặc định, màn hình hẹp/chữ lớn và cỡ chữ rất lớn với chuỗi lỗi đầy đủ. Nếu chỉ có code preview mà chưa chạy thiết bị, ghi rõ điều đó trong báo cáo.

### 16.4. Nhiệm vụ C — Android XML/View Binding

Nếu nhóm còn dùng XML/Views cho cùng màn hình:

- Thay **layout_height cố định của label** bằng giá trị cho nội dung tăng chiều cao.
- Cho **TextView nhiều dòng**, không dùng ellipsize trên thông báo lỗi.
- Bố trí **ScrollView** hoặc một giải pháp cuộn phù hợp với form.
- Dùng **sp/semantic textAppearance**; không khóa fontScale ở cấu hình.
- Nếu dùng ConstraintLayout, xem **ràng buộc chiều rộng và chiều cao** của TextView/badge; không để constraint mâu thuẫn.
- Với Fragment, quản lý binding trong **view lifecycle** và render state mới khi Activity/Fragment được tạo lại; không giữ View cũ qua configuration change.

Thử trường hợp **mở bàn phím + cỡ chữ lớn**; chỉ kiểm tra XML Inspector mà chưa tương tác sẽ chưa đáp ứng nhiệm vụ.

### 16.5. Nhiệm vụ D — SwiftUI hoặc UIKit

Chọn **một** hướng:

**SwiftUI**

- Dùng **.body/.title** hoặc font custom có scaling theo text style.
- Cho Text trạng thái xuống dòng và dùng VStack/AnyLayout khi phù hợp.
- Đảm bảo Form/ScrollView cho nội dung và nút truy cập được.
- Dùng Preview một mức **Accessibility Dynamic Type** và thử VoiceOver.

**UIKit**

- Dùng **UIFont.preferredFont(forTextStyle:)**, **adjustsFontForContentSizeCategory** và **UILabel.numberOfLines = 0**.
- Kiểm tra Auto Layout không có fixed-height constraint chặn chữ.
- Dùng UIStackView đổi axis khi cần và UIScrollView cho form.
- Thử màn hình iPhone hẹp cùng mức Accessibility size, kiểm tra VoiceOver và bàn phím.

Giải thích một khác biệt giữa cơ chế **Android sp/font scaling** và **iOS Dynamic Type**; không cố ép hai hệ điều hành dùng cùng một con số cỡ chữ như tiêu chuẩn chung.

### 16.6. Nhiệm vụ E — State, quyền và dữ liệu ngoại tuyến

Một màn hình sửa UI có thể làm tăng số lần render hoặc thay đổi lifecycle. Hãy đảm bảo:

1. Khi người dùng tăng chữ, không tự gửi yêu cầu **upload** chỉ vì Compose recompose hoặc UIKit/SwiftUI cập nhật layout.
2. Nút Lưu chỉ hiển thị **“Đã lưu trên thiết bị”** sau khi repository xác nhận commit.
3. Trạng thái **“Chờ đồng bộ”** vẫn còn đủ nghĩa dù label nhiều dòng.
4. Nếu cần chụp ảnh, xử lý quyền camera theo API thực; dialog giải thích từ chối có thể cuộn/đọc đầy đủ.
5. Ghi chú và ảnh đã được hứa lưu bền vững phải tồn tại sau process recreation theo thiết kế; không đặt dữ liệu chỉ trong state view.

Nhiệm vụ này liên hệ UI accessibility với **chức năng ứng dụng di động thực tế**, nhưng không yêu cầu triển khai backend thật nếu chưa có. Khi dùng fake repository, cần ghi rõ mức độ kiểm thử.

### 16.7. Nhiệm vụ F — Viết ma trận kiểm thử

Chọn **tối thiểu tám ca** từ T01–T16 ở mục 13, với ít nhất:

- Một ca **cỡ chữ rất lớn trên Android**.
- Một ca **Dynamic Type Accessibility trên iOS**.
- Một ca **lỗi đồng bộ có câu dài**.
- Một ca **bàn phím mở và nút Lưu ở cuối form**.
- Một ca **font lớn + TalkBack hoặc VoiceOver**.
- Một ca **ngôn ngữ/bản dịch dài**.
- Một ca **thay đổi cỡ chữ khi màn hình đang mở**.
- Một ca **lưu ngoại tuyến** với thông điệp trạng thái đầy đủ.

Mỗi ca lập bảng:

| Trường báo cáo | Nội dung |
| --- | --- |
| **Test ID** | Mã duy nhất, ví dụ T03. |
| **Thiết bị/OS** | Model, phiên bản Android/iOS, framework/build khi có. |
| **Cấu hình** | Font scale/Dynamic Type, orientation, viewport, locale, keyboard. |
| **Bước thực hiện** | Các thao tác có thể tái hiện. |
| **Kết quả mong đợi** | Văn bản, vùng chạm, cuộn, focus, state nghiệp vụ. |
| **Bằng chứng** | Screenshot, UI assertion, Accessibility Inspector, video hoặc DB/log giả lập. |
| **Kết quả thực** | PASS, FAIL hoặc NOT RUN; không tự suy ra PASS. |

Đặc biệt cần kiểm tra **bằng mắt hoặc phép đo layout** để chứng minh text không bị cắt. UI test chỉ tìm thấy đúng text trong semantics tree chưa đủ cho kết luận đó.

### 16.8. Gợi ý tự đối chiếu

Một phương án đáng tin có các đặc điểm:

- **Cỡ chữ được hệ thống điều khiển**, không có đoạn code cố vô hiệu hóa nhu cầu người dùng.
- Các thông điệp quan trọng như **“Đã lưu trên thiết bị — Chờ đồng bộ”** và lỗi lưu được phép hiển thị đầy đủ, không sử dụng ellipsis gây hiểu nhầm.
- Header, badge và nhóm nút **chuyển bố cục** khi cần, ưu tiên nhãn và thao tác hơn phần trang trí.
- Form có **scroll**, keyboard/safe area/insets được xử lý, trường đang focus và nút Lưu vẫn truy cập được.
- Với Android, dùng **sp/Material typography + wrap content/Compose adaptive layout**; với iOS, dùng **Dynamic Type + Auto Layout/SwiftUI layout**.
- TalkBack/VoiceOver có nhãn, role và thứ tự đọc phù hợp; text quan trọng vẫn **nhìn thấy đầy đủ**, không chỉ đọc qua screen reader.
- Test có nhiều mức font, màn hình hẹp, trạng thái lỗi, bản dịch dài, input dài và kiểm chứng thao tác cuối.
- Thao tác lưu/đồng bộ vẫn ở **repository và scheduler thích hợp**, không bị lặp vì giao diện reflow hoặc activity recreation.

**Một lời giải chưa đạt:** giảm font mọi Text xuống mức nhỏ hơn cài đặt người dùng, giới hạn số dòng cho cảnh báo và ghi “đã hỗ trợ accessibility” chỉ vì dùng một contentDescription trên IconButton.

## 17. Checklist thực thi và bàn giao

### 17.1. Typography và nội dung

- [ ] Text dùng **sp/semantic typography** trên Android và **Dynamic Type** trên iOS khi phù hợp.
- [ ] Không can thiệp toàn ứng dụng để tắt font scaling hoặc giới hạn cứng các mức Accessibility chỉ vì layout.
- [ ] Cảnh báo, trạng thái lưu, lỗi quyền và tên thao tác chính **không mất ý nghĩa** khi chữ lớn.
- [ ] Ellipsis/maxLines chỉ dùng có chủ đích cho **preview/nội dung phụ**, có đường xem đầy đủ.
- [ ] Font custom, dấu tiếng Việt, chữ đậm, số liệu và Unicode được kiểm tra ở cỡ chữ lớn.
- [ ] Chuỗi hiển thị lấy từ hệ thống localization phù hợp; đã thử bản dịch dài và nội dung thật.

### 17.2. Bố cục và tương tác

- [ ] Không khóa chiều cao một dòng cho Text có thể xuống dòng.
- [ ] Text trong Row/HStack/ConstraintLayout có constraints rõ, không đè badge hoặc nút.
- [ ] Có phương án **xếp dọc/reflow** khi width hoặc font size làm layout ngang quá chật.
- [ ] Form/danh sách dài có thể **cuộn tới mọi nội dung và nút bắt buộc**.
- [ ] WindowInsets/safe area/keyboard được kiểm tra; không padding kép hoặc che nút.
- [ ] Nút có vùng chạm phù hợp và chiều cao có thể tăng theo text.
- [ ] Dialog, banner, bottom navigation/tab và màn hình phụ cũng được thử cỡ chữ lớn.
- [ ] Hoạt động trong portrait/landscape, màn hình hẹp, multi-window và kích thước cửa sổ thay đổi.

### 17.3. Trợ năng và nghiệp vụ

- [ ] Icon chức năng có accessible name; icon trang trí không gây đọc lặp.
- [ ] Trạng thái có chữ, không dựa duy nhất vào màu hoặc icon.
- [ ] TalkBack/VoiceOver đọc đúng, focus không mất sau khi bố cục chuyển từ ngang sang dọc.
- [ ] Cỡ chữ lớn + screen reader + bàn phím được thử cùng nhau ở các luồng trọng yếu.
- [ ] Giao diện thay đổi kích thước không kích hoạt side effect gửi/lưu nghiệp vụ trùng.
- [ ] “Đã lưu trên thiết bị” chỉ xuất hiện sau commit, “Đã đồng bộ” chỉ sau xác nhận hợp lệ.
- [ ] Dữ liệu ngoại tuyến, quyền và tác vụ nền thuộc tầng phù hợp, không phụ thuộc đời sống của View.

### 17.4. Bằng chứng kiểm thử

- [ ] Có Preview theo ít nhất **mặc định, lớn và mức Accessibility** nếu công cụ hỗ trợ.
- [ ] Có test tương tác cho màn hình chính, thông điệp lỗi và nút lưu khi cần cuộn.
- [ ] Có kiểm tra trực quan/đo layout, không chỉ assertion về sự tồn tại của text.
- [ ] Có thử các điều kiện **chữ lớn + viewport hẹp + keyboard**.
- [ ] Có thử tiếng Việt dài/dấu đầy đủ, bản dịch khác và text từ dữ liệu thật hoặc dữ liệu thử tương đương.
- [ ] Có kết quả thử trên thiết bị Android/iOS phù hợp; tách rõ những tình huống chỉ dùng Preview hoặc simulator.
- [ ] Báo cáo ghi cấu hình cụ thể và bằng chứng; **NOT RUN** không được coi là PASS.

## 18. Tài liệu tham khảo và định hướng đọc thêm

Các tài liệu chính thức cần được đối chiếu với **phiên bản Android, AndroidX/Compose, Xcode, iOS SDK, Flutter hoặc React Native mà dự án thực tế đang dùng**. Một số API và cách tạo Preview thay đổi theo công cụ:

- [Android Developers – Support different font sizes](https://developer.android.com/develop/ui/views/text-and-emoji/scaling) — nguyên tắc font scaling và cỡ chữ trên Android.
- [Android Developers – Android 14 non-linear font scaling](https://developer.android.com/about/versions/14/features#non-linear-font-scaling) — bối cảnh scale chữ lớn và những lưu ý khi tính kích thước.
- [Android Developers – Text in Compose](https://developer.android.com/develop/ui/compose/text) và [Styling text](https://developer.android.com/develop/ui/compose/text/style-text) — text, typography, line wrapping và style.
- [Android Developers – Compose layouts](https://developer.android.com/develop/ui/compose/layouts/basics) và [Modifiers](https://developer.android.com/develop/ui/compose/modifiers) — constraints, Row/Column/Box và thứ tự modifier.
- [Android Developers – Lists and grids](https://developer.android.com/develop/ui/compose/lists) và [Window insets](https://developer.android.com/develop/ui/compose/system/insets) — vùng cuộn, item height và bàn phím/thanh hệ thống.
- [Android Developers – Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility) — semantics và kiểm tra tương tác.
- [Android Developers – Accessibility guidelines](https://developer.android.com/guide/topics/ui/accessibility) và [Test for accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing) — nhãn, thao tác và kiểm thử trên thiết bị.
- [Apple Developer – Dynamic Type](https://developer.apple.com/documentation/uikit/scaling-fonts-automatically) — nguyên tắc scale font và UIFontMetrics trong UIKit.
- [Apple Developer – UIFont.preferredFont](https://developer.apple.com/documentation/uikit/uifont/preferredfont(fortextstyle:)) — text styles của UIKit.
- [Apple Developer – DynamicTypeSize](https://developer.apple.com/documentation/swiftui/dynamictypesize) và [ScaledMetric](https://developer.apple.com/documentation/swiftui/scaledmetric) — kích thước chữ và biến scale trong SwiftUI.
- [Apple Developer – ViewThatFits](https://developer.apple.com/documentation/swiftui/viewthatfits) và [AnyLayout](https://developer.apple.com/documentation/swiftui/anylayout) — lựa chọn/reflow bố cục.
- [Apple Developer – Supporting Dynamic Type](https://developer.apple.com/design/human-interface-guidelines/typography) — thiết kế typography có thể tiếp cận và Dynamic Type.
- [Apple Developer – Accessibility](https://developer.apple.com/accessibility/) và [Accessibility Inspector](https://developer.apple.com/documentation/accessibility/accessibility-inspector) — kiểm tra VoiceOver và khả năng truy cập.
- [Flutter – Adaptive and responsive design](https://docs.flutter.dev/ui/adaptive-responsive) và [TextScaler](https://api.flutter.dev/flutter/painting/TextScaler-class.html) — bố cục và scaling trong Flutter.
- [React Native – Text](https://reactnative.dev/docs/text) và [Accessibility](https://reactnative.dev/docs/accessibility) — font scaling, nhãn và tương tác.
- [W3C – WCAG 2.2](https://www.w3.org/TR/WCAG22/) — tiêu chí về Resize Text, Reflow, Text Spacing và những yêu cầu tiếp cận khác. Khi áp dụng cho app native, cần diễn giải cùng hướng dẫn và tiêu chuẩn pháp lý áp dụng.

**Kết luận:** Hỗ trợ tăng cỡ chữ không phải là làm mọi nhãn “vừa trong một hàng”. Đó là thiết kế giao diện để người dùng **đọc đủ thông tin, hiểu đúng trạng thái và hoàn tất thao tác** khi kích thước chữ, cửa sổ, ngôn ngữ hoặc phương thức tương tác thay đổi. Trên Android, hãy kết hợp **font scaling, sp/typography, constraints linh hoạt và vùng cuộn**; trên iOS, áp dụng **Dynamic Type, Auto Layout/SwiftUI reflow và safe area**. Với cả hai nền tảng, đo đúng hiện tượng, thử cả **trợ năng và thao tác thật**, đồng thời giữ dữ liệu và tác vụ nền ở tầng nghiệp vụ bền vững, không phụ thuộc việc màn hình có còn vừa một dòng hay không.
