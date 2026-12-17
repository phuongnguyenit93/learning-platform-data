# Thiết kế layout theo không gian khả dụng thay vì mẫu thiết bị cố định

> **Chương:** Thích ứng và tiếp cận  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng.

## Mục tiêu học tập

Kết thúc bài, người học có thể:

1. Phân biệt **kích thước thiết bị**, **độ phân giải pixel**, **mật độ hiển thị**, **kích thước cửa sổ ứng dụng**, **vùng nội dung thực sự khả dụng** và **kích thước cần để nội dung đọc được**.
2. Giải thích vì sao kiểm tra tên máy, đường chéo màn hình, orientation hoặc một cờ isTablet không đủ để quyết định bố cục.
3. Thiết kế thay đổi bố cục theo **constraints, window size class, insets, chiều cao, cỡ chữ và nhu cầu nội dung**.
4. Tổ chức giao diện **một cột / hai cột**, điều hướng danh sách–chi tiết và ưu tiên nội dung mà không làm mất lựa chọn khi cửa sổ đổi kích thước.
5. Triển khai ví dụ responsive bằng **Jetpack Compose BoxWithConstraints** và **Android Views**, đồng thời nhận diện API window size class của Android.
6. Triển khai ví dụ **SwiftUI GeometryReader**, hiểu **horizontalSizeClass**, **ViewThatFits**, **NavigationSplitView** và safe area trên iOS.
7. Nhận diện các tình huống **split-screen, freeform window, iPad multiwindow, màn hình gập/hinge, bàn phím, màn hình ngoài, font scale, Dynamic Type** và công nghệ trợ năng.
8. Tạo ma trận kiểm thử đa kích thước có tiêu chí **không che dữ liệu, không mất thao tác, không chặn khả năng truy cập và không phụ thuộc mẫu thiết bị**.

## 1. Một thiết bị, nhiều không gian hiển thị

Ứng dụng bảo trì đang có ba phần:

- **Danh sách phiếu:** các phiếu chờ xử lý, tên thiết bị và trạng thái đồng bộ.
- **Chi tiết phiếu:** mô tả lỗi, hình ảnh và trường ghi chú.
- **Thanh thao tác:** Lưu trên thiết bị, thử đồng bộ, lọc danh sách.

Nếu chỉ viết quy tắc **điện thoại = một cột, tablet = hai cột**, ứng dụng có thể sai ngay trên cùng một máy:

- Một điện thoại gập được mở rộng nhưng app chỉ chiếm **nửa cửa sổ**.
- Một iPad lớn dùng **Split View** hoặc Stage Manager với cửa sổ rất hẹp.
- Một tablet xoay ngang nhưng màn hình bị **bàn phím** chiếm nhiều chiều cao.
- Một điện thoại nối màn hình ngoài có cửa sổ lớn.
- Cùng kích thước cửa sổ, người dùng tăng cỡ chữ lên rất lớn khiến hai cột không còn đủ chỗ.
- Một màn hình gập có **bản lề chia vùng hiển thị**, khiến tổng chiều rộng lớn nhưng một control không thể trải qua vùng bản lề.

**Bài toán đúng:** tại thời điểm render, component có **bao nhiêu không gian hữu dụng** và nội dung cần **bao nhiêu không gian** để tiếp cận được?

### Tình huống xuyên suốt

Trong ví dụ, nhân viên chọn phiếu **#42 / EQ-042** để kiểm tra. Ứng dụng có một source dữ liệu local để vẫn mở được phiếu khi mất mạng.

- Cửa sổ hẹp → hiện danh sách hoặc chi tiết riêng, có đường quay lại.
- Cửa sổ rộng và đủ cao → hiện danh sách bên trái, chi tiết bên phải.
- Khi đổi chế độ → **giữ ID phiếu đang chọn** và dữ liệu đang sửa; chỉ thay đổi cách trình bày.
- Nếu một nguồn dữ liệu chậm hoặc offline → giữ trạng thái local, không tự đặt “Đã đồng bộ” chỉ vì bố cục chuyển sang hai cột.

Đây là yêu cầu UX và quản lý state, không chỉ là phép so sánh một con số width.

## 2. Thiết bị, cửa sổ, vùng nội dung và kích thước chữ

### 2.1. Các lớp kích thước không giống nhau

| Khái niệm | Ý nghĩa | Sai lầm thường gặp |
|---|---|---|
| **Độ phân giải vật lý** | Số pixel phần cứng của tấm nền | Dùng trực tiếp pixel để chọn số cột |
| **Density / scale** | Quan hệ giữa pixel vật lý và đơn vị bố cục | Tưởng hai máy cùng pixel luôn có cùng diện tích UI |
| **Android dp** | Đơn vị độc lập tương đối với mật độ để dựng layout | Coi dp là cùng kích thước chữ thực tế ở mọi font scale |
| **iOS point (pt)** | Đơn vị logic của giao diện UIKit/SwiftUI | Lấy số pixel ảnh màn hình thay cho point |
| **Window bounds** | Khu vực mà cửa sổ app được hệ thống phân cho | Mặc định toàn bộ màn hình luôn thuộc app |
| **Content bounds** | Vùng UI có thể dùng sau khi tính safe area, insets, thanh điều hướng và các thành phần UI khác | Dùng full window width cho component nằm trong panel hẹp |
| **Text size / intrinsic content size** | Diện tích thực tế nội dung cần để đọc được | Chọn hai cột theo width mà không xét chữ lớn hoặc bản dịch dài |

**Android:** kích thước layout thường dùng **dp**, chữ dùng **sp** ở Android Views, hoặc **sp** thông qua text style thích hợp trong Compose. **iOS:** layout theo point; Dynamic Type điều chỉnh kích thước chữ qua text styles.

Không nên dùng giá trị **pixel phần cứng** làm ngưỡng hai cột. Một ngưỡng như 840 **dp** trên Android là giá trị logic cho một loại layout, không phải 840 pixel vật lý.

### 2.2. Không gian khả dụng thay đổi trong khi app đang chạy

Một cửa sổ có thể đổi kích thước vì:

- Xoay thiết bị.
- Chuyển từ toàn màn hình sang split-screen/freeform.
- Kéo mép cửa sổ trên tablet, desktop hoặc môi trường hỗ trợ.
- Mở/đóng bàn phím ảo; vùng chiều cao có thể bị thay đổi tùy cấu hình xử lý IME.
- Hiện một thanh điều hướng, panel, bottom sheet hoặc sidebar trong chính app.
- Safe area/system bar/display cutout thay đổi do cấu hình hệ thống.
- Màn hình gập thay đổi posture, bản lề tách vùng sử dụng.
- Người dùng thay cỡ chữ, cỡ hiển thị hoặc bật tính năng trợ năng.

Kích thước thiết bị và tên model hầu như **không thay đổi** trong các thao tác này. Vì vậy chúng không phải nguồn quyết định bố cục đáng tin cậy.

## 3. Responsive và adaptive: cùng mục tiêu, công cụ khác nhau

**Responsive layout** điều chỉnh kích thước, khoảng cách và cách các component tự co giãn trong không gian đang có.

**Adaptive layout** có thể đổi cả cấu trúc trình bày khi điều kiện thay đổi: từ danh sách/chi tiết theo từng màn hình sang hai panel song song, từ thanh điều hướng dưới sang thanh bên, hoặc thay mật độ card.

| Bối cảnh | Điều chỉnh responsive | Điều chỉnh adaptive |
|---|---|---|
| Cửa sổ 360dp | Text và button co giãn theo chiều rộng, form scroll dọc | Chỉ hiện danh sách **hoặc** chi tiết |
| Cửa sổ 720dp | Content có max width, khoảng trắng hợp lý | Có thể giữ một panel nhưng thêm thông tin phụ nếu đủ chỗ |
| Cửa sổ 1080dp | Giới hạn bề ngang dòng chữ để dễ đọc | Danh sách + chi tiết đồng thời |
| Font scale rất lớn | Chữ và hàng tự tăng chiều cao | Có thể quay về một panel dù width không đổi |
| Cửa sổ có hinge ở giữa | Padding vùng bên, không đặt nút trên hinge | Phân bố panel sang hai vùng không bị che |

Hai cách có thể kết hợp. Không bắt buộc mọi màn hình rộng đều chuyển hai cột; một form nhập dài có thể vẫn hiệu quả hơn nếu giới hạn bề ngang và giữ một luồng đọc.

### Ưu tiên nội dung thay vì số cột

Ở màn hình bảo trì, thao tác quan trọng là **đọc chi tiết và lưu phiếu**. Nếu không gian thiếu, ưu tiên form và nút lưu dễ tìm, thay vì cố giữ sidebar rộng chỉ để giao diện giống bản desktop.

Một câu hỏi thiết kế hữu ích: *Nếu loại bớt 30% chiều rộng hoặc tăng cỡ chữ gấp đôi, người dùng còn hoàn thành được tác vụ chính không?*

## 4. Chọn breakpoint theo nội dung, không theo thương hiệu máy

**Breakpoint** là điểm quy tắc layout đổi chế độ. Ví dụ minh họa của bài:

| Chiều rộng khả dụng | Mô hình gợi ý | Không phải yêu cầu bắt buộc |
|---|---|---|
| Dưới **600dp** | Một panel | Không ép một máy cụ thể vào loại này |
| **600–839dp** | Một panel rộng, hoặc hai panel nếu nội dung thực sự vừa | Tùy form, font scale và chiều cao |
| Từ **840dp** | Cân nhắc danh sách–chi tiết hai panel | Chỉ khi panel tối thiểu và thao tác đều đủ chỗ |

Các ngưỡng này phù hợp tư duy phân lớp width phổ biến của Android Material 3 (**compact/medium/expanded**) nhưng là **gợi ý**, không phải tiêu chuẩn bất biến cho mọi sản phẩm hoặc API. Các thư viện adaptive mới có thể có nhiều lớp chi tiết hơn. Với iOS, kích thước tính bằng **point** và ngưỡng được chọn theo nội dung, không chuyển máy móc 840dp sang 840pt.

### Khi nào breakpoint có ý nghĩa?

Giả sử danh sách phiếu tối thiểu cần 280dp và chi tiết cần 440dp, thêm khoảng chia 16dp. Tổng nhu cầu tối thiểu:

\[
280 + 440 + 16 = 736 \text{ dp}
\]

Dù vậy, đặt breakpoint đúng 736dp vẫn có thể kém thực tế vì còn safe padding, font scale, icon, sidebar và lỗi làm tròn. Có thể chọn 840dp để có khoảng dự phòng; sau đó **kiểm thử bằng nội dung thật**.

**Không thiết kế theo chiều rộng duy nhất:** một cửa sổ 860 × 390dp rộng nhưng rất thấp có thể cần bố cục một panel để form không bị chia vụn. Breakpoint hai chiều hoặc kiểm tra constraints cục bộ có thể thích hợp hơn.

### Ngưỡng nội dung thay đổi theo bản dịch

Một nhãn tiếng Anh ngắn có thể trở thành chuỗi tiếng Việt hoặc ngôn ngữ khác dài hơn. Nếu layout chỉ được thử với dữ liệu ngắn, nó có thể tràn khi chuỗi được bản địa hóa.

Các ngưỡng cần có **dự phòng**, và khi không gian không đủ, UI phải biết xuống dòng, xếp dọc hoặc có cơ chế cuộn tiếp cận được.

## 5. Thiết kế theo constraints của component

Cần phân biệt hai câu hỏi:

1. **Window** rộng bao nhiêu?
2. **Component cụ thể** được parent cấp bao nhiêu chỗ?

Một app có window rộng 1100dp nhưng card đang nằm trong panel trái 300dp. Nếu card tự quyết định hai cột dựa vào window width, nó sẽ bị tràn trong panel.

**Nguyên tắc:** component tái sử dụng nên ưu tiên **constraints do parent trao** khi quyết định bố cục nội bộ. Window size class hữu ích cho quyết định **cấu trúc màn hình**; BoxWithConstraints/GeometryReader hữu ích cho quyết định **bố cục tại chỗ**.

~~~mermaid
flowchart TD
    A["Window / safe area"] --> B["Screen chọn một hay hai panel"]
    B --> C["Parent phân không gian"]
    C --> D["Component đo constraints của chính nó"]
    D --> E{"Đủ chỗ cho nội dung dạng ngang?"}
    E -->|"Có"| F["Hàng ngang / thông tin mở rộng"]
    E -->|"Không"| G["Cột dọc / text wrap / scroll"]
~~~

### Không cố làm mọi thứ linh hoạt bằng cách thu nhỏ chữ

Thu nhỏ chữ chỉ để nhét đủ ba nút cạnh nhau thường làm giảm khả năng đọc và không đáp ứng người dùng cần chữ lớn. Ưu tiên:

- Cho text **xuống dòng**.
- Xếp button **theo cột** khi hẹp.
- Chia hành động chính/phụ có thứ tự rõ.
- Bật scroll dọc thay vì làm biến mất nội dung.
- Dùng dấu ba chấm/ellipsis **chỉ** cho nội dung phụ khi có đường xem nội dung đầy đủ.

## 6. Safe area, system bars, gesture navigation và keyboard

### 6.1. Các vùng không phải nội dung tự do

Trên Android, hệ thống có thể hiển thị status bar, navigation bar, vùng camera cutout và bàn phím. Trên iOS có safe area quanh góc bo, notch/Dynamic Island, home indicator và keyboard.

Một app edge-to-edge có thể vẽ nền phía dưới system bars, nhưng **nội dung tương tác phải được đặt/điều chỉnh insets** phù hợp.

| Nội dung | Cách tổ chức |
|---|---|
| Nền trang hoặc ảnh trang trí | Có thể vẽ edge-to-edge theo thiết kế |
| Nút Lưu, Back, Retry | Không để bị thanh hệ thống hoặc bàn phím che |
| TextField đang focus | Cuộn/đưa vào vùng nhìn thấy khi IME hiện |
| Thanh bottom action | Cân nhắc navigation bar/gesture inset và IME |
| Nội dung kéo dài | Dùng scrolling content inset và padding phù hợp |
| UI ở iPhone có home indicator | Tôn trọng safe area cho điều khiển chạm |

### 6.2. Android Compose insets

Trong Jetpack Compose, các API thường gặp:

- **WindowInsets** để đọc insets.
- **statusBarsPadding()**, **navigationBarsPadding()** trong những bố cục phù hợp.
- **imePadding()** để xử lý vùng bàn phím trong cấu hình thích hợp.
- **Scaffold** cung cấp **innerPadding** cho nội dung khi dùng app bars/bottom bars.
- **consumeWindowInsets** và các modifier insets cần được phối hợp để tránh áp padding hai lần.

Không cộng **systemBarsPadding** một cách máy móc cho cả parent lẫn child, nếu không các khoảng trống có thể bị nhân đôi. Cần hiểu thư viện Material/Scaffold đã xử lý insets nào.

### 6.3. iOS safe area

SwiftUI thường tự tôn trọng safe area theo container thích hợp. **ignoresSafeArea** dùng khi thật sự muốn nền hoặc media phủ ra ngoài, không có nghĩa mọi button cũng nên bỏ qua safe area.

Có thể dùng **safeAreaInset(edge:content:)** cho thanh thao tác và bố cục điều chỉnh theo keyboard theo hành vi hệ thống. Đừng cố định tọa độ nút Lưu bằng khoảng cách tính từ đáy toàn màn hình rồi cho rằng nó luôn còn nhìn thấy khi bàn phím bật.

## 7. Android: window size class không phải loại thiết bị

Android cung cấp các công cụ ở tầng Jetpack/Material để phân loại **kích thước cửa sổ hiện tại** theo các lớp chiều rộng/chiều cao, cũng như thông tin về màn hình gập và posture ở những API phù hợp.

Đối với bài học, cần nhớ:

- **Width size class** dựa trên không gian cửa sổ được hệ thống cấp, không phải tên máy hoặc đường chéo màn hình.
- **Compact/Medium/Expanded** là nhóm giúp ra quyết định bố cục tổng thể, không phải bảng “điện thoại/tablet”.
- **Height** cũng quan trọng, nhất là landscape hẹp chiều cao hoặc khi bàn phím chiếm vùng nhìn thấy.
- **WindowInfoTracker/WindowManager** hữu ích khi cần biết folding feature/hinge và trạng thái thiết bị gập.
- Các API tính size class và thông tin cửa sổ phụ thuộc phiên bản thư viện; cần chọn hướng dẫn phù hợp với dependencies thực tế.

### Quy ước tham khảo

| Android width class truyền thống | Khoảng giá trị minh họa | Thiết kế có thể cân nhắc |
|---|---|---|
| Compact | Nhỏ hơn 600dp | Single pane, bottom navigation |
| Medium | Từ 600dp đến dưới 840dp | Single pane thoáng hơn hoặc chọn lọc hai panel |
| Expanded | Từ 840dp trở lên | Danh sách–chi tiết, navigation rail/sidebar khi đủ chỗ |

Không dùng bảng này để ép UI thành hai cột nếu mỗi panel không có diện tích đủ dùng. Một thiết bị có thể đổi từ Expanded sang Compact khi người dùng thu nhỏ cửa sổ.

### Cấu trúc screen và component

- **Screen/navigation owner** có thể dùng window class để quyết định single/dual pane.
- **Component con** dùng constraints riêng để quyết định horizontal/vertical alignment.
- **Repository/ViewModel** giữ state chung để chuyển chế độ mà không mất phiếu đang chọn.
- **Window posture** điều chỉnh layout nếu bản lề cắt qua vùng content.

## 8. Jetpack Compose: BoxWithConstraints theo vùng được cấp

**BoxWithConstraints** cho phép component nhìn thấy ràng buộc kích thước của chính vùng bố trí đó, biểu diễn bằng các giá trị như **maxWidth** và **maxHeight** trong phạm vi scope.

Ví dụ đơn giản:

~~~kotlin
@Composable
fun ResponsiveActionBar(
    onSave: () -> Unit,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    BoxWithConstraints(modifier.fillMaxWidth()) {
        if (maxWidth >= 420.dp) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Button(onClick = onSave) {
                    Text("Lưu trên thiết bị")
                }
                OutlinedButton(onClick = onRetry) {
                    Text("Thử đồng bộ")
                }
            }
        } else {
            Column(
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Button(
                    onClick = onSave,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Lưu trên thiết bị")
                }
                OutlinedButton(
                    onClick = onRetry,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Thử đồng bộ")
                }
            }
        }
    }
}
~~~

**Điều kiện chạy:** project có Jetpack Compose, Material 3, import Foundation layout, Modifier, dp, Button/OutlinedButton/Text. Đây là component độc lập; caller phải cung cấp callback và đặt trong parent có ràng buộc chiều rộng hữu hạn.

**Ý nghĩa:** khi parent cho đủ chỗ, hai nút xếp ngang. Khi bị đặt trong panel hẹp, chúng xếp dọc. Component không cần biết người dùng đang cầm điện thoại hay tablet.

### Hạn chế của chỉ dùng width threshold

Nhãn lớn và font scale cao có thể khiến hai nút vẫn tràn khi width vừa qua 420dp. Vì vậy cần thử nhiều kích thước chữ và bản dịch. Một layout có thể dùng intrinsic measurement hoặc cơ chế thích nghi khác nếu cần, thay vì tin tuyệt đối rằng mọi nội dung luôn vừa một ngưỡng.

### Tránh BoxWithConstraints vô hạn

Một số parent có thể đưa ràng buộc không hữu hạn (đặc biệt khi kết hợp scroll containers sai cách). Khi cần quyết định bố cục, đảm bảo component nằm trong vùng được đo với constraints có nghĩa; không thiết kế vòng lặp đo/intrinsic measurement nặng chỉ để phân lớp layout.

## 9. Ví dụ Android Compose: danh sách–chi tiết thích ứng

Ứng dụng bảo trì có một owner cho **selectedTicketId**. Dù UI chuyển từ một panel sang hai panel, ID vẫn được giữ. Demo dùng dữ liệu local giả lập để tập trung vào layout; trong app thật, danh sách phải đến từ ViewModel/repository.

### 9.1. Model và list

~~~kotlin
data class TicketSummary(
    val id: Long,
    val deviceCode: String,
    val status: String
)

@Composable
private fun TicketList(
    tickets: List<TicketSummary>,
    selectedId: Long?,
    onSelect: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(modifier) {
        items(
            items = tickets,
            key = { it.id }
        ) { ticket ->
            ListItem(
                headlineContent = {
                    Text(ticket.deviceCode)
                },
                supportingContent = {
                    Text(ticket.status)
                },
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { onSelect(ticket.id) }
                    .semantics {
                        selected = ticket.id == selectedId
                    }
            )
        }
    }
}
~~~

**Giải thích:** khóa **ticket.id** giúp gắn identity row với bản ghi, không dựa vị trí. Khi người dùng chọn, list phát event **onSelect(id)**. List không nắm bản sao selectedId riêng.

**Các import:** Compose runtime/foundation lazy list và items, Material 3 ListItem/Text, Modifier/clickable, semantics selected và những API tương ứng. Với dữ liệu giả lập, status chỉ là nhãn; không được tự chuyển thành “Đã đồng bộ” nếu chưa có xác nhận backend.

### 9.2. Detail pane

~~~kotlin
@Composable
private fun TicketDetail(
    ticket: TicketSummary?,
    onBack: () -> Unit,
    showBack: Boolean,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (showBack) {
            TextButton(onClick = onBack) {
                Text("Về danh sách")
            }
        }

        if (ticket == null) {
            Text("Chọn một phiếu để xem chi tiết")
        } else {
            Text(
                text = ticket.deviceCode,
                style = MaterialTheme.typography.headlineSmall
            )
            Text(ticket.status)
            Text("Chi tiết phiếu có thể mở tại đây.")
        }
    }
}
~~~

Ở demo này, detail chỉ đọc model; trong ứng dụng thật, note, ảnh, quyền sửa và trạng thái lưu được cung cấp từ state holder, không nằm trong biến tự tạo bên trong composable khi mỗi lần resize.

### 9.3. Owner chuyển một hoặc hai panel

~~~kotlin
@Composable
fun AdaptiveTicketWorkspace(
    tickets: List<TicketSummary>,
    modifier: Modifier = Modifier
) {
    var selectedId by rememberSaveable {
        mutableStateOf<Long?>(null)
    }

    BoxWithConstraints(modifier.fillMaxSize()) {
        // Ngưỡng minh họa cho nội dung phiếu, không phải loại thiết bị.
        val useTwoPanes =
            maxWidth >= 840.dp && maxHeight >= 480.dp

        BackHandler(
            enabled = !useTwoPanes && selectedId != null
        ) {
            selectedId = null
        }

        val selectedTicket = tickets.firstOrNull {
            it.id == selectedId
        }

        if (useTwoPanes) {
            Row(Modifier.fillMaxSize()) {
                TicketList(
                    tickets = tickets,
                    selectedId = selectedId,
                    onSelect = { selectedId = it },
                    modifier = Modifier.weight(0.40f)
                )

                TicketDetail(
                    ticket = selectedTicket,
                    onBack = { selectedId = null },
                    showBack = false,
                    modifier = Modifier.weight(0.60f)
                )
            }
        } else if (selectedId == null) {
            TicketList(
                tickets = tickets,
                selectedId = selectedId,
                onSelect = { selectedId = it },
                modifier = Modifier.fillMaxSize()
            )
        } else {
            TicketDetail(
                ticket = selectedTicket,
                onBack = { selectedId = null },
                showBack = true,
                modifier = Modifier.fillMaxSize()
            )
        }
    }
}
~~~

**Yêu cầu kỹ thuật:** import **androidx.activity.compose.BackHandler**, **rememberSaveable**, các composable phần trên, dp và modifier layout. Project có Activity gọi setContent và cấp một List<TicketSummary>; không phải app hoàn chỉnh với repository/đăng nhập.

**Vì sao mẫu này hữu ích?**

1. **BoxWithConstraints** quyết định dựa trên không gian thực sự cấp cho Workspace.
2. **840dp + chiều cao 480dp** là rule minh họa của sản phẩm, không phải phát hiện máy tablet.
3. Cả single pane lẫn dual pane dùng **một selectedId** ở owner.
4. Chuyển sang dual pane không tự bỏ lựa chọn phiếu.
5. Back trên single pane đưa người dùng từ chi tiết trở lại danh sách; trong app lớn nên tích hợp Navigation thay vì một state machine tự tạo quá phức tạp.
6. Nếu ID không còn trong dataset, detail có trạng thái không tìm thấy/chưa chọn thay vì crash.

**Giới hạn:** hai panel đang chia theo tỷ lệ 40/60 mà chưa đặt min width cho từng panel, chưa xử lý hinge, font scale đặc biệt, content loading hay chính sách scroll retention chi tiết. Mục tiêu là minh họa nguyên tắc chuyển cấu trúc theo constraints. Sản phẩm phải test và tinh chỉnh tối thiểu width/padding của từng pane.

### 9.4. Đừng tạo repository riêng mỗi khi đổi mode

Layout switching thay đổi **cách trình bày**. ViewModel/repository cần có lifecycle phù hợp và dữ liệu nằm ngoài nhánh if của composable nếu không muốn mất state khi nhánh UI thay đổi.

Nếu một form con giữ ghi chú chưa lưu trong remember mà chỉ hiện ở dual pane, khi app chuyển về single pane và composable đó bị tháo, state có thể biến mất. Khi nghiệp vụ yêu cầu giữ form, hoist state lên owner thích hợp hoặc lưu bản nháp bền vững.

## 10. Android Views: phản ứng với vùng được bố trí

Trong Android XML Views truyền thống, bạn có các công cụ:

- **ConstraintLayout** để ràng buộc vị trí và chiều rộng theo parent.
- **0dp match constraints** trong ConstraintLayout để phần tử chiếm không gian giữa những constraints.
- **LinearLayout weight** cho bố cục chia tỷ lệ ở những trường hợp đơn giản.
- **resource qualifiers** như width-based smallestWidth hoặc available width theo yêu cầu tài nguyên.
- **WindowMetrics/WindowManager** hoặc dữ liệu kích thước layout để chọn cấu trúc ở runtime.
- **View.OnLayoutChangeListener** hoặc kích thước sau layout khi một component thực sự phải thay theo vùng parent.

### Ví dụ XML không khóa chiều rộng theo thiết bị

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<androidx.constraintlayout.widget.ConstraintLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:padding="16dp">

    <TextView
        android:id="@+id/title"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:text="Phiếu bảo trì EQ-042"
        android:textSize="18sp"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintTop_toTopOf="parent" />

    <Button
        android:id="@+id/save"
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:text="Lưu trên thiết bị"
        app:layout_constraintStart_toStartOf="parent"
        app:layout_constraintEnd_toEndOf="parent"
        app:layout_constraintTop_toBottomOf="@id/title" />

</androidx.constraintlayout.widget.ConstraintLayout>
~~~

Tại đây text/button lấy chiều rộng từ parent sau padding, không lấy một giá trị pixel cố định hoặc số cột “dành cho Galaxy/Pixel”. Cần có dependency ConstraintLayout và theme thích hợp.

### width qualifiers có giới hạn

Các thư mục resource với qualifier theo chiều rộng có thể giúp chọn layout, nhưng phải hiểu **điều kiện qualifier** và cơ chế thay đổi cấu hình của Android. Không dùng cách phân nhánh kiểu “nếu manufacturer là X thì inflate layout A”. Với cửa sổ có thể resize hoặc multiwindow, code và dữ liệu UI phải chịu được nhiều lần resource/layout thay đổi.

Đối với thiết kế mới, Window size class và UI tính theo constraints thường dễ giải thích hơn việc tự xây danh sách tên thiết bị.

## 11. Foldable: tổng chiều rộng không phải vùng liên tục

Một thiết bị gập có thể có:

- Màn hình nhỏ khi gập.
- Vùng rộng khi mở.
- Bản lề/hinge chia màn hình thành hai phần.
- Một số posture đặc biệt, như đặt máy ở trạng thái bàn.
- App chỉ chạy trên một phần màn hình trong multiwindow.

Một ví dụ minh họa: cửa sổ tổng **960dp** có hinge dọc **40dp** chính giữa. Hai vùng còn lại mỗi vùng khoảng:

\[
(960 - 40) / 2 = 460\text{ dp}
\]

Dù tổng width vượt ngưỡng 840dp, **không nên trải một TextField hoặc nút Lưu ngang qua hinge**. Có thể đặt list ở vùng trái, detail ở vùng phải nếu cả hai pane đủ chỗ, hoặc chuyển single pane nếu nội dung không đọc được.

### Thông tin cần biết từ nền tảng

- Hinge có **occluding** nội dung không?
- Hinge có **separating** không gian bố trí hay chỉ là một đường gập không che pixel?
- Posture hiện tại có ảnh hưởng đến hướng tổ chức UI không?
- Vùng của app có thật sự phủ qua hinge không, hay chỉ nằm một phía?
- Khi gập/mở, state của người dùng có còn không?

Trên Android, các API Jetpack WindowManager/WindowInfoTracker giúp quan sát folding features phù hợp. Không suy thông tin hinge chỉ từ model thiết bị hoặc width. Trên iOS/iPad, tập trung vào scene/window bounds và safe areas; không giả định cơ chế gập vật lý giống Android.

### Quy tắc cho hai panel có hinge

~~~mermaid
flowchart TD
    A["Có chiều rộng tổng đủ lớn"] --> B{"Có vùng che/hinge tách pane?"}
    B -->|"Không"| C["Xem min width/height từng pane"]
    B -->|"Có"| D["Tính vùng usable mỗi bên hinge"]
    D --> C
    C --> E{"Nội dung mỗi pane có đủ chỗ?"}
    E -->|"Có"| F["Đặt list/detail cạnh nhau"]
    E -->|"Không"| G["Single pane hoặc điều hướng khác"]
~~~

Đừng chỉ trừ kích thước hinge và tiếp tục đặt một Row liên tục trên toàn window nếu control vẫn có thể bị cắt bởi vùng che. Layout phải **phân bố nội dung theo vùng thực sự có thể dùng**.

## 12. iOS: point, safe area và size class

Trong iOS, SwiftUI/UIKit dùng **point** để bố trí giao diện. **UIScreen** mô tả màn hình, nhưng một scene của ứng dụng trên iPad có thể chỉ có một cửa sổ nhỏ trong Split View/Stage Manager. Do đó, dùng **UIScreen.main.bounds** làm ngưỡng cho toàn bộ UI thường không phản ánh vùng cửa sổ hiện tại.

Các nguồn thông tin hữu ích:

| API/khái niệm | Dùng khi nào | Cảnh báo |
|---|---|---|
| **GeometryReader** | Cần kích thước local của parent/view trong SwiftUI | Không suy rằng nó luôn phản ánh toàn bộ màn hình |
| **horizontalSizeClass** | Cần phân nhóm compact/regular theo môi trường | Không tương đương breakpoint nội dung chính xác |
| **ViewThatFits** | Chọn phương án View đầu tiên phù hợp với không gian được cấp | Không tự xử lý mọi overflow của nội dung phức tạp |
| **AnyLayout / HStackLayout / VStackLayout** | Thay cách bố trí các child theo điều kiện | Giữ identity/state đúng khi cấu trúc đổi |
| **NavigationSplitView** | Danh sách–chi tiết có hành vi adapt navigation phù hợp | Cần hiểu selection, navigation và collapse |
| **safeAreaInset** | Thanh thao tác gắn cạnh nhưng không che content | Tránh dùng ignoresSafeArea cho control quan trọng |
| **UIView/UITraitCollection** | UIKit layout và trait theo window/scene | Không dựa hoàn toàn vào UIScreen toàn cục |

**Horizontal size class** thường có các giá trị compact/regular. Nó giúp chọn một số quyết định UI, nhưng hai cửa sổ cùng regular vẫn có thể khác đáng kể chiều rộng thực tế; dùng local geometry khi component cần biết chỗ trống chính xác.

## 13. SwiftUI: responsive action bar theo local geometry

Ví dụ thanh hành động chuyển ngang/dọc theo chiều rộng parent:

~~~swift
import SwiftUI

struct ResponsiveActions: View {
    let onSave: () -> Void
    let onRetry: () -> Void

    var body: some View {
        GeometryReader { geometry in
            if geometry.size.width >= 420 {
                HStack(spacing: 12) {
                    Button("Lưu trên thiết bị", action: onSave)
                    Button("Thử đồng bộ", action: onRetry)
                }
            } else {
                VStack(spacing: 12) {
                    Button("Lưu trên thiết bị", action: onSave)
                    Button("Thử đồng bộ", action: onRetry)
                }
                .frame(maxWidth: .infinity)
            }
        }
        .frame(height: 110)
    }
}
~~~

**Giới hạn của ví dụ:** chiều cao cố định 110pt chỉ minh họa cách cấp vùng cho GeometryReader; **không phù hợp mặc định với Dynamic Type cực lớn hoặc nhiều dòng**. Trong sản phẩm, cần đặt container tự co giãn theo nội dung hoặc một layout API phù hợp; không khóa height khi content có thể cao hơn.

**GeometryReader** là một container tham gia vào layout, không phải một hàm chỉ trả chiều rộng. Nếu đặt nó trong ScrollView hoặc một stack có constraints không mong muốn, nó có thể mở rộng khác dự tính. Chỉ dùng khi thật sự cần kích thước local, và kiểm thử vòng đo layout.

### Khi chỉ cần tự đổi hướng

SwiftUI có **ViewThatFits** hoặc **AnyLayout** trong các phiên bản hỗ trợ. Bạn có thể dùng một layout HStack khi đủ chỗ, chuyển sang VStack khi hẹp, thay vì gắn mọi quyết định vào mẫu iPhone/iPad.

**ViewThatFits** xét kích thước do các View đề xuất, không phải bộ đo hoàn hảo cho mọi tổ hợp text/bản dịch. Phải thử thực tế với text rất dài và accessibility sizes.

## 14. SwiftUI: danh sách–chi tiết không phụ thuộc iPad/iPhone

Ví dụ dưới dùng **GeometryReader** chọn giữa một và hai panel. ID được lưu ở owner để chuyển kích thước không làm mất lựa chọn.

### 14.1. Model và danh sách

~~~swift
import SwiftUI

struct TicketRowModel: Identifiable {
    let id: Int
    let code: String
    let status: String
}

struct TicketChoices: View {
    let tickets: [TicketRowModel]
    @Binding var selectedID: Int?

    var body: some View {
        List(tickets) { ticket in
            Button {
                selectedID = ticket.id
            } label: {
                VStack(alignment: .leading, spacing: 4) {
                    Text(ticket.code)
                        .font(.headline)
                    Text(ticket.status)
                        .font(.subheadline)
                }
            }
        }
    }
}

struct TicketDetails: View {
    let ticket: TicketRowModel?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                if let ticket {
                    Text(ticket.code)
                        .font(.title2)
                    Text(ticket.status)
                    Text("Thông tin chi tiết phiếu bảo trì.")
                } else {
                    Text("Chọn một phiếu để xem")
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(20)
        }
    }
}
~~~

Danh sách chỉ phát event qua Binding, không giữ một selected ID riêng. Trong app thật, model phải đến từ một nguồn dữ liệu phù hợp; text status phải phản ánh dữ liệu local/server, không do component tự đoán.

### 14.2. Workspace thích ứng

~~~swift
import SwiftUI

struct AdaptiveTicketsView: View {
    @State private var selectedID: Int?

    private let tickets: [TicketRowModel] = [
        .init(id: 42, code: "EQ-042", status: "Chờ đồng bộ"),
        .init(id: 43, code: "EQ-043", status: "Đang xử lý")
    ]

    var body: some View {
        GeometryReader { geometry in
            let twoPanes =
                geometry.size.width >= 720 &&
                geometry.size.height >= 480

            if twoPanes {
                HStack(spacing: 0) {
                    TicketChoices(
                        tickets: tickets,
                        selectedID: $selectedID
                    )
                    .frame(
                        width: min(320, geometry.size.width * 0.42)
                    )

                    Divider()

                    TicketDetails(
                        ticket: tickets.first {
                            $0.id == selectedID
                        }
                    )
                    .frame(maxWidth: .infinity)
                }
            } else if selectedID != nil {
                VStack {
                    Button("Về danh sách") {
                        selectedID = nil
                    }

                    TicketDetails(
                        ticket: tickets.first {
                            $0.id == selectedID
                        }
                    )
                }
            } else {
                TicketChoices(
                    tickets: tickets,
                    selectedID: $selectedID
                )
            }
        }
    }
}
~~~

**Điều kiện:** app có một SwiftUI entry point để hiển thị AdaptiveTicketsView, project dùng Swift/SwiftUI tương thích với cú pháp trong ví dụ. **720pt/480pt** là quy tắc minh họa của feature, không phải định nghĩa size class của Apple.

**Giới hạn của mẫu:** demo tự tổ chức điều hướng bằng selectedID. Sản phẩm nhiều màn hình nên cân nhắc **NavigationStack/NavigationSplitView**, state restoration và deep links để giữ hành vi Back/Up và history có nghĩa. Kết quả trạng thái trong @State cũng không phải bản nháp bền vững qua mọi loại process termination.

### Khi dùng NavigationSplitView

SwiftUI có NavigationSplitView được thiết kế cho cấu trúc sidebar/content/detail và khả năng collapse phù hợp. Nó thường là lựa chọn tốt cho list-detail trên nhiều kích thước nếu yêu cầu điều hướng trùng với mô hình của API.

Nhưng ngay cả khi dùng NavigationSplitView, vẫn cần:

- ID ổn định và một nguồn state lựa chọn.
- Thiết kế form khi keyboard hiện.
- Giữ data từ repository, không dựa vào View tồn tại mãi.
- Xử lý window resizing, Dynamic Type và multiwindow.
- Kiểm tra Back/navigation state khi collapse từ nhiều cột sang một cột.

## 15. Layout không được làm mất state khi đổi kích thước

Bố cục là cách trình bày của cùng một nghiệp vụ.

Ví dụ đang sửa phiếu #42 khi ở hai panel:

~~~text
Window rộng:
[Danh sách #42 selected] | [Form #42: ghi chú "Kiểm tra dây điện"]
            ↓ Thu nhỏ cửa sổ
Window hẹp:
[Form #42: ghi chú "Kiểm tra dây điện"]
            ↓ Quay lại danh sách
[Danh sách, #42 giữ lựa chọn phù hợp]
~~~

Nếu form được tạo lại trong một nhánh if mới và giữ ghi chú duy nhất trong local state của component cũ, việc đổi mode có thể khiến ghi chú biến mất.

### Tầng state phù hợp

| State | Nơi giữ gợi ý |
|---|---|
| ID phiếu đang chọn | Screen-level ViewModel/state holder hoặc Navigation state |
| Text nhập tạm cần giữ khi chuyển mode | Form owner ở mức bao cả hai layout, ViewModel hoặc cơ chế state có phạm vi phù hợp |
| Vị trí cuộn của list | Scroll state/lazy list state với owner thích hợp |
| Phiếu đã được lưu local | Repository/database bền vững |
| Ảnh chưa đồng bộ | File storage + metadata và quyền truy cập phù hợp |
| Công việc gửi server | Hàng đợi bền vững và nền tảng background APIs |

**ViewModel, rememberSaveable, @State hay SceneStorage không phải database.** Dữ liệu người dùng đã được báo lưu thành công phải nằm trong storage đúng hợp đồng, không phụ thuộc branch bố cục hay process còn chạy.

### Không reset network khi từ một cột sang hai cột

Layout change không đồng nghĩa phải lấy lại toàn bộ phiếu từ server. Dữ liệu nên đến từ repository/observable state; chỉ refresh khi có điều kiện sản phẩm rõ ràng.
## 16. Ưu tiên nội dung và progressive disclosure

Không gian khả dụng không chỉ quyết định số cột; nó quyết định **nội dung nào cần hiện ngay, nội dung nào có thể mở thêm**.

Ví dụ một phiếu bảo trì có:

1. Mã thiết bị, trạng thái lưu/đồng bộ.
2. Ghi chú của nhân viên và nút Lưu.
3. Lịch sử chỉnh sửa.
4. Ảnh, tệp đính kèm.
5. Dữ liệu chẩn đoán dài và metadata kỹ thuật.

Với cửa sổ hẹp, có thể:

- Giữ mã, ghi chú và Lưu ở vị trí rõ.
- Đặt lịch sử và thông tin phụ trong các section có thể mở rộng.
- Cho phép cuộn dọc để xem hết dữ liệu.
- Bỏ trang trí chiếm diện tích nhưng giữ nhãn, lỗi và trạng thái nghiệp vụ.
- Dùng một màn hình danh sách–một màn hình chi tiết thay vì ghép hai pane chật chội.

Với cửa sổ rộng, có thể trình bày list + detail, đồng thời giới hạn bề ngang của phần ghi chú để không tạo những dòng text quá dài khó đọc.

### Không được giấu chức năng chỉ vì cửa sổ hẹp

**Progressive disclosure** không phải cắt bỏ quyền truy cập. Nếu một tính năng quan trọng được đưa vào menu hoặc section ẩn, người dùng vẫn phải tìm thấy, thao tác và hoàn thành tác vụ đó.

Ví dụ **nút Lưu** không nên biến mất trên màn hình hẹp chỉ vì thanh action từ hai cột chuyển về một cột. Nếu cần, cho nội dung scroll và giữ một action bar thích hợp theo insets, thay vì cắt nút ngoài viewport.

## 17. Font scale, Dynamic Type và chữ dài

Hai cửa sổ đều rộng 600dp/pt nhưng **không có cùng diện tích nội dung cần thiết** nếu một người dùng dùng chữ 100% và người còn lại dùng cỡ rất lớn.

### 17.1. Android

Trong Android Views, text size thường dùng **sp** và style phù hợp. Trong Compose, sử dụng text style và đơn vị thích hợp với font scale. Không cố chuyển văn bản thành kích thước pixel cố định để ép vừa một row.

Ví dụ màn hình phiếu cần test:

- Chữ mặc định.
- Font scale lớn theo các mức được thiết bị hỗ trợ.
- **Display size** thay đổi.
- Ghi chú 200 ký tự có dấu tiếng Việt và xuống dòng.
- Mã thiết bị dài, ví dụ **EQ-2026-AREA-BLOCK-0042**.
- Chuỗi bản dịch dài hơn tiếng Việt nếu app đa ngôn ngữ.

### 17.2. iOS

SwiftUI hỗ trợ **Dynamic Type** khi dùng các font/text style phù hợp, chẳng hạn:

~~~swift
Text("Chi tiết phiếu bảo trì")
    .font(.headline)

Text("Ghi chú bảo trì có thể gồm nhiều dòng.")
    .font(.body)
    .fixedSize(horizontal: false, vertical: true)
~~~

Các modifier chỉ minh họa. **fixedSize(horizontal:false,vertical:true)** có thể hữu ích khi cần nội dung text mở rộng chiều cao, nhưng vẫn phải được test với parent constraints, ScrollView và các control bên cạnh. Không áp dụng mặc định cho mọi Text khi không hiểu hệ quả layout.

Trên iOS, kiểm tra **Dynamic Type accessibility sizes** chứ không chỉ các cỡ thường. Với UIKit cần dùng text styles và cơ chế tự điều chỉnh font tương ứng.

### 17.3. Quy tắc chống cắt chữ

- Để nhãn xuống dòng khi có thể.
- Tránh đặt height cố định cho card chứa text.
- Cân nhắc xếp icon–text–button theo cột ở độ rộng nhỏ.
- Nếu chỉ có chỗ cho một hàng, dùng nhãn ngắn nhưng có nghĩa; phần thông tin bị rút gọn phải có cách xem đầy đủ.
- Không dùng màu hoặc icon không nhãn làm cách duy nhất để tiết kiệm chỗ.
- Với form, không giấu thông báo validation khi người dùng zoom text hoặc bàn phím hiện.

**Chiều rộng đủ không bảo đảm nội dung đủ chỗ:** font scale và bản dịch là một phần của bài toán layout, không phải phần kiểm thử bổ sung tùy chọn.

## 18. Trợ năng là một dạng thay đổi constraints

Một layout được xem là thích ứng nếu vẫn hoạt động khi người dùng sử dụng công cụ trợ năng.

| Nhu cầu | Hệ quả cho layout | Cách đáp ứng |
|---|---|---|
| Cỡ chữ lớn | Item cao hơn, nhãn dài hơn | Wrap text, scroll và thay bố cục khi cần |
| TalkBack/VoiceOver | Thứ tự đọc, focus và tên hành động quan trọng | Semantics/Accessibility labels và focus order hợp lý |
| Điều khiển bằng bàn phím ngoài | Focus và phím tắt có ý nghĩa | Nút nhận focus, tránh mắc kẹt trong panel |
| Switch Control/Voice Control | Control phải có tên và vùng chạm đủ | Nhãn ngắn, phân biệt các nút cùng tên |
| Người dùng khó nhìn màu | Phân biệt trạng thái mà không chỉ dựa vào màu | Text/icon/nhãn trạng thái |
| Reduce Motion | Hoạt ảnh/transition có thể gây khó chịu | Tôn trọng cài đặt giảm chuyển động khi phù hợp |
| Tăng tương phản | Icon, border và text phải nhận diện được | Màu theo theme và thử contrast |
| Phóng to màn hình | Vùng hữu dụng nhỏ đi | Tránh điều khiển theo tọa độ cố định |

### 18.1. Touch targets

Trên Android, hướng dẫn thiết kế thường đề xuất vùng chạm tối thiểu khoảng **48 × 48dp** cho các control tương tác. Trên iOS, hướng dẫn giao diện thường đề xuất khoảng **44 × 44pt**. Đây là các mốc **thiết kế nền tảng**, không phải lý do để bỏ qua kiểm thử người dùng hay gộp mọi quy định accessibility của web vào native theo tỉ lệ 1:1.

- Không đặt hai icon action sát nhau khiến người dùng bấm nhầm.
- Có thể làm vùng chạm lớn hơn hình vẽ icon.
- Khi form chuyển về một cột, giữ khoảng cách giữa các action có ý nghĩa đối lập, ví dụ **Lưu** và **Xóa**.

### 18.2. Thứ tự đọc

Khi hai panel nằm cạnh nhau, thứ tự đọc cho TalkBack/VoiceOver phải theo nhiệm vụ: điều hướng danh sách, chọn phiếu, sau đó đọc chi tiết. Khi chuyển về một panel, focus nên ở heading hoặc nội dung mới có ý nghĩa.

Không mặc định thứ tự đọc chỉ dựa vào x/y vật lý là đủ. Nếu dùng API điều chỉnh thứ tự accessibility hoặc focus, phải kiểm tra trên công cụ trợ năng thật.

### 18.3. Semantics khi một item được chọn

Một row **EQ-042 – Chờ đồng bộ – Đang chọn** cần công bố cả trạng thái nghiệp vụ và trạng thái selected. Không nên chỉ đổi nền xanh hoặc icon viền rồi kỳ vọng mọi người hiểu.

Trong Compose có thể dùng semantics selected và nội dung phù hợp; trong Android Views có thuộc tính/accessibility delegate tương ứng; SwiftUI có accessibility labels/traits phù hợp. Đừng thêm contentDescription lặp lại cả nhãn vốn đã có mà khiến screen reader đọc hai lần.

## 19. Bàn phím, IME và chiều cao rất thấp

Ở form bảo trì, bàn phím ảo có thể chiếm phần lớn chiều cao. Khi đó cửa sổ vẫn có thể rộng nhưng **vùng đọc được phía trên bàn phím** rất thấp.

### Kịch bản

~~~text
Trước khi mở bàn phím:
┌────────────────────────────────┐
│ Danh sách     │ Chi tiết       │
│               │ Mã thiết bị    │
│               │ Ghi chú        │
│               │ [Lưu]          │
└────────────────────────────────┘

Sau khi mở bàn phím:
┌────────────────────────────────┐
│ Chi tiết: ghi chú đang focus   │
│ [Lưu] và validation vẫn cần tới│
├────────────────────────────────┤
│ BÀN PHÍM ẢO                    │
└────────────────────────────────┘
~~~

Nếu một layout dùng Row hai panel chỉ dựa chiều rộng, vùng chi tiết có thể không đủ cao để xem lỗi validation hoặc nút Lưu.

### Cách thiết kế

1. Form có **scroll container** phù hợp.
2. TextField đang focus có thể được đưa vào vùng nhìn thấy.
3. Không đặt button submit bằng vị trí tuyệt đối cách đáy màn hình vật lý 40px.
4. Xử lý insets/IME/safe area theo platform và container.
5. Quyết định có nên chuyển sang một panel hoặc giữ hai panel với scroll độc lập theo chiều cao thực tế.
6. Không xóa form khi IME hiện/ẩn gây thay đổi layout.
7. Kiểm thử cả bàn phím phần cứng và bàn phím ảo khi app hỗ trợ.

**Đừng đặt chiều cao screen bằng một con số cố định** được đo trên thiết bị phát triển. Bàn phím khác nhau theo ngôn ngữ, kích cỡ máy, trạng thái floating keyboard và tính năng trợ năng.

## 20. Landscape, short windows và bản đồ quyết định hai chiều

Orientation có thể hữu ích để mô tả hiện tượng, nhưng **không đủ** để chọn layout.

Ví dụ:

| Kịch bản | Width | Height | Gợi ý |
|---|---:|---:|---|
| A — cửa sổ hẹp, cao | 360dp | 780dp | Một panel |
| B — cửa sổ trung bình | 720dp | 900dp | Một panel rộng hoặc bố cục trung gian |
| C — cửa sổ rộng, đủ cao | 1024dp | 768dp | Hai panel khi mỗi panel đủ rộng |
| D — ngang nhưng rất thấp | 860dp | 390dp | Ưu tiên một panel/scroll thay vì chỉ dựa width |
| E — cửa sổ rộng có hinge dọc | 960dp | 780dp | Cân nhắc hai vùng usable riêng, không vẽ qua hinge |

Các con số trên là **fixtures kiểm thử**, không phải dữ liệu một mẫu điện thoại cụ thể.

Trong Compose demo, điều kiện hai panel là:

~~~kotlin
val useTwoPanes =
    maxWidth >= 840.dp && maxHeight >= 480.dp
~~~

Kết quả với A/B/C/D: **A không, B không, C có, D không**. Với E, phép kiểm width/height đơn giản trả có, nhưng app thực tế **phải kiểm tra folding feature/hinge** và từng vùng usable; không được chấp nhận kết quả có một cách máy móc.

### Mật độ dữ liệu không phụ thuộc một chiều

Danh sách 100 dòng không đồng nghĩa cần hai panel; nếu người dùng đang dùng một form dài, một cột có thể dễ theo dõi hơn. Hãy quan sát tác vụ chính, min sizes của các pane và khả năng cuộn.

## 21. Đổi kích thước ở runtime và tránh mất dữ liệu

Một app tốt không chỉ khởi động đúng ở vài kích thước; nó còn **thay đổi bố cục khi đang hoạt động** mà giữ được ngữ cảnh.

### Các state cần giữ

- Phiếu đang chọn: **#42**.
- Ghi chú vừa nhập nhưng chưa lưu: ví dụ **Đã thay bộ lọc**.
- Vị trí cuộn trong danh sách.
- Bộ lọc **Chờ đồng bộ**.
- Trạng thái lưu local hoặc đồng bộ bất đồng bộ.
- Lỗi validation nếu input chưa hợp lệ.

### Android

Việc thay đổi cửa sổ có thể kích hoạt thay đổi configuration và đôi khi tạo lại Activity. Có trường hợp kích thước component thay đổi qua constraints mà không cần cùng một luồng recreate. Kiến trúc phải chịu được cả hai:

- State UI nhỏ dùng **rememberSaveable/SavedStateHandle** khi phù hợp.
- State nghiệp vụ dùng ViewModel/repository và nguồn bền vững.
- Không đưa mọi dữ liệu vào Activity member variable.
- Không dùng manifest configChanges chỉ để tránh sửa lỗi mất state mà không hiểu trách nhiệm xử lý UI.

### iOS

SwiftUI có thể đánh giá lại View body và thay cấu trúc khi cửa sổ resize. State của view có phạm vi identity riêng, scene restoration có quy tắc riêng. Với form cần sống qua layout branch, giữ owner ổn định hoặc lưu vào dữ liệu bền vững theo yêu cầu.

**Quy tắc chung:** thay đổi **cách hiển thị** không được tự ý thay đổi **giá trị nghiệp vụ**. Hai cột chuyển thành một cột không có nghĩa phiếu đã bị xóa, gửi server, hoặc người dùng đã đăng xuất.

## 22. Multiwindow, màn hình ngoài và desktop mode

Một thiết bị có thể mở app ở nhiều cửa sổ hoặc môi trường tương thích desktop, và người dùng có thể di chuyển/resize cửa sổ liên tục.

### Android multiwindow

- Cùng điện thoại/tablet, app có thể nằm trong cửa sổ nhỏ hơn màn hình vật lý.
- Khi resize, width/height classes có thể đổi.
- Nếu Android có resize restrictions, hệ thống còn có các chế độ tương thích tùy platform và cấu hình app; đừng dựa vào việc một lần test app luôn full screen.
- Trên môi trường desktop hoặc external display, vùng content có thể khác kích thước màn hình gốc.

### iPad multiwindow

- Một scene có thể ở cửa sổ hẹp, scene khác ở cửa sổ rộng.
- Navigation/selection state của từng scene có thể cần độc lập.
- Dữ liệu local chung phải được quản lý bởi repository có concurrency phù hợp.
- Không đóng session toàn app vì một scene bị thu nhỏ hoặc inactive.
- Không sử dụng iPad detection để mặc định luôn có sidebar.

### Một quy tắc cần tránh

~~~text
if device.isTablet:
    showTwoPanes()
else:
    showOnePane()
~~~

Đây là **pseudocode phản ví dụ**. Nó không xét window, keyboard, text scale, folding feature hay nhu cầu của component.

**Đúng hơn:** quyết định layout từ vùng và constraints đang có, với dữ liệu và navigation state được giữ tại owner thích hợp.

## 23. Nội dung, hình ảnh và media trong layout thích ứng

Không gian rộng không có nghĩa mọi ảnh nên phóng to vô hạn.

### 23.1. Ảnh phiếu bảo trì

- Giữ tỷ lệ ảnh theo nội dung/thiết kế.
- Dùng container max width/max height hoặc contentScale hợp lý.
- Có thể cho xem ảnh lớn qua chế độ riêng khi người dùng cần quan sát chi tiết.
- Tránh tải ảnh gốc rất lớn vào bộ nhớ chỉ vì cửa sổ được mở rộng.
- Nếu ảnh là bằng chứng nghiệp vụ, không cắt mất vùng quan trọng bằng crop vô điều kiện.

### 23.2. Bảng dữ liệu

Một bảng nhiều cột như Mã thiết bị, Loại lỗi, Trạng thái, Người phụ trách và Thời gian có thể phù hợp màn hình rộng. Khi hẹp, thường tốt hơn nếu chuyển thành card list theo từng phiếu thay vì giảm font đến mức khó đọc.

Nhưng nếu sản phẩm yêu cầu so sánh ngang, có thể cần scroll ngang trong vùng bảng, với tiêu đề và focus trợ năng phù hợp. Không phải lúc nào “chuyển thành card” cũng thay thế được chức năng bảng.

### 23.3. Form và validation

Màn hình hẹp thường đặt nhãn/trường theo cột; màn hình rộng có thể dùng nhãn bên trái và input bên phải **nếu** thứ tự đọc/phím Tab và screen reader rõ. Khi font lớn, nhãn có thể cần chuyển về phía trên input.

Một form không được làm mất thông báo lỗi chỉ vì layout dùng ellipsis hoặc một vùng fixed height quá nhỏ.

## 24. RTL, localization và định dạng dữ liệu

**RTL** là hướng đọc từ phải sang trái với những ngôn ngữ tương ứng; nó không chỉ là phép đảo vị trí hai panel bằng cách đổi chuỗi.

Cần kiểm tra:

- Start/end thay vì left/right khi ý nghĩa là hướng logic.
- Thứ tự điều hướng và focus theo ngôn ngữ.
- Icon định hướng (mũi tên, Back) theo quy tắc platform.
- Số, ngày tháng, đơn vị được format theo locale.
- Chuỗi bản địa hóa dài, dấu tiếng Việt, chữ ghép, emoji.
- Layout có hỗ trợ text wrap và dynamic sizing.

**Android:** ưu tiên paddingStart/paddingEnd và layoutDirection-aware APIs khi phù hợp. **iOS:** dùng leading/trailing alignment và những API layout chịu ảnh hưởng environment layoutDirection.

Không suy người dùng Việt Nam luôn dùng một font size hoặc thiết bị duy nhất. Bài toán thích ứng là thuộc tính **của nội dung và môi trường**, không phải danh sách thiết bị tại một quốc gia.

## 25. Kiểm thử layout trên nhiều kích thước

Thay vì một ảnh chụp trên điện thoại mẫu, hãy lập ma trận theo **window dimensions + font scale + input method + posture + lifecycle**.

### Ma trận đề xuất

| ID | Điều kiện | Thao tác | Kỳ vọng |
|---|---|---|---|
| ADP-01 | 360 × 780dp | Mở danh sách | Single pane, không tràn ngang |
| ADP-02 | 720 × 900dp | Mở chi tiết | Form đọc được; điều hướng rõ |
| ADP-03 | 1024 × 768dp | Chọn phiếu #42 | Hai pane hợp lý; danh sách và detail cùng hiện |
| ADP-04 | 860 × 390dp | Mở form dài | Không ép hai pane chỉ vì width |
| ADP-05 | Cửa sổ lớn, resize hẹp | Giữ phiếu #42 đang chọn | Không mất ID, không mở phiếu khác |
| ADP-06 | Resize rộng trở lại | Quan sát UI | Selection/state không bị reset |
| ADP-07 | Font scale rất lớn | Xem action bar | Nút còn chạm được; không cắt nhãn |
| ADP-08 | Dynamic Type accessibility size | Mở form trên iPhone/iPad | Text và validation tiếp cận được |
| ADP-09 | Bàn phím ảo đang mở | Nhập ghi chú và bấm Lưu | Trường đang focus và hành động reachable |
| ADP-10 | Landscape chiều cao thấp | Mở chi tiết | Có scroll, không mất dữ liệu |
| ADP-11 | Android split-screen | Kéo tỷ lệ cửa sổ | Bố cục thay theo window, không theo device name |
| ADP-12 | iPad Stage Manager/cửa sổ hẹp | Mở list | Không mặc định sidebar chỉ vì thiết bị là iPad |
| ADP-13 | Android foldable có hinge | Hiển thị list-detail | Không đặt control trên vùng bị che |
| ADP-14 | Gập/mở khi đang nhập | Quan sát form | Không mất bản nháp/selection theo policy |
| ADP-15 | TalkBack | Duyệt list và detail | Thứ tự đọc/focus hợp lý |
| ADP-16 | VoiceOver | Duyệt action bar | Nhãn/hành động có nghĩa, không trùng khó hiểu |
| ADP-17 | Bàn phím ngoài | Dùng Tab/Shift-Tab, Enter | Không mắc kẹt focus |
| ADP-18 | Nút có icon nhỏ | Kiểm tra touch target | Vùng chạm đủ lớn theo platform |
| ADP-19 | Chuyển RTL | Xem layout/Back | Hướng và thứ tự hợp lý |
| ADP-20 | Ghi chú tiếng Việt rất dài | Xem form | Wrap/scroll, không mất nội dung |
| ADP-21 | Server offline | Resize rồi bấm Lưu local | Dữ liệu vẫn được lưu local; không báo synced sai |
| ADP-22 | Database trả danh sách rỗng | Resize | Empty state đúng ở cả một/hai panel |
| ADP-23 | Cập nhật dữ liệu khi đang resize | Quan sát #42 | Không hiển thị dữ liệu cũ hoặc nhân callback |
| ADP-24 | Background → foreground | Mở lại trên kích thước khác | State được khôi phục theo hợp đồng; dữ liệu local còn |
| ADP-25 | Chế độ contrast/reduce motion | Dùng screen | Trạng thái rõ, animation hợp lý |

Mỗi ca cần được **chạy thật** mới đánh dấu PASS. Kết quả preview/simulator chỉ là một loại bằng chứng; không thay toàn bộ test trên phần cứng thật và công cụ trợ năng.

### 25.1. Công cụ Android

- **Android Studio Preview** để xem các kích thước và font scale.
- **Resizable emulator** để thử một thiết bị ở nhiều kích thước cửa sổ.
- **Android Emulator/thiết bị thật** với split-screen, orientation, keyboard, TalkBack.
- **Layout Inspector** để xem constraints và hierarchy.
- **Accessibility Scanner** hoặc công cụ hỗ trợ đánh giá accessibility phù hợp.
- **Macrobenchmark, profiler, System Trace** khi có vấn đề hiệu năng lúc resize/scroll.

Ví dụ các preview có kích thước rõ ràng:

~~~kotlin
@Preview(
    name = "Hẹp",
    widthDp = 360,
    heightDp = 780,
    showBackground = true
)
@Preview(
    name = "Rộng",
    widthDp = 1024,
    heightDp = 768,
    showBackground = true
)
@Composable
fun WorkspacePreview() {
    val tickets = listOf(
        TicketSummary(42, "EQ-042", "Chờ đồng bộ"),
        TicketSummary(43, "EQ-043", "Đang xử lý")
    )

    MaterialTheme {
        AdaptiveTicketWorkspace(tickets = tickets)
    }
}
~~~

**Điều kiện:** cần Compose tooling Preview/Material và các import liên quan. Đây là ví dụ ở scope preview, không phải một instrumentation test. Preview không mô phỏng đầy đủ quyền, màn hình gập, hiệu năng GPU hoặc hành vi lifecycle của thiết bị thật.

### 25.2. Công cụ iOS

- **Xcode Previews** cho các cấu hình kích thước và Dynamic Type khi công cụ hỗ trợ.
- **iOS Simulator** nhiều model, orientation và chế độ cửa sổ khả dụng.
- **iPhone/iPad thật** với Dynamic Type accessibility, VoiceOver, bàn phím và đa cửa sổ.
- **Accessibility Inspector**, Instruments và công cụ debug UI theo phiên bản Xcode.

Một preview SwiftUI kiểm tra chữ lớn có thể có dạng:

~~~swift
#Preview("Chữ lớn") {
    AdaptiveTicketsView()
        .environment(
            \.dynamicTypeSize,
            .accessibility3
        )
}
~~~

Cú pháp macro **#Preview** yêu cầu Xcode/Swift tooling hỗ trợ. Chọn kích thước accessibility thực tế dựa trên yêu cầu app; đây là ví dụ kiểm tra một mức chứ không thay tất cả các mức.

### 25.3. Cách ghi kết quả

~~~text
Test ID: ADP-09
Platform: Android / iOS
Device/emulator: [model thực tế]
OS/version: [phiên bản]
Window available size: [width x height, dp hoặc pt]
Font/Dynamic Type: [mức]
Input mode: [bàn phím ảo / phần cứng / none]
Posture/multiwindow: [nếu có]
Trạng thái phiếu trước test: [ID và bản nháp đã lưu/chưa lưu]
Hành động: [resize, focus TextField, Save]
Kỳ vọng: [đọc được/chạm được/không mất dữ liệu]
Thực tế: [mô tả]
Kết quả: PASS / FAIL / BLOCKED / NOT RUN
Bằng chứng: [ảnh/video/log đã che dữ liệu riêng tư]
~~~

Tránh ghi dữ liệu nhân viên, ảnh khách hàng hoặc token vào tài liệu kiểm thử nếu không được phép.

## 26. Những sai lầm phổ biến

| Sai lầm | Tại sao không đáng tin cậy | Hướng sửa |
|---|---|---|
| Chọn layout bằng tên model hoặc manufacturer | Cửa sổ thay đổi trên cùng máy | Dựa vào window/constraints |
| Coi iPad luôn đủ chỗ cho sidebar | Split View/Stage Manager có cửa sổ hẹp | Dùng scene/window size |
| Coi landscape luôn phải hai pane | Height có thể quá thấp | Xét width + height + content |
| Dùng pixel vật lý làm breakpoint | Pixel không phản ánh diện tích logic | Dùng dp/pt và constraints |
| Một component hẹp nhưng đọc width toàn màn hình | Pane 300dp có thể ở trong window 1100dp | Đo width component được cấp |
| Không trừ/điều chỉnh system insets | Nút nằm dưới status/navigation bar | Dùng insets/safe area đúng |
| Cộng insets hai lần | Padding lớn bất thường | Hiểu parent đã áp insets gì |
| Đặt nút Lưu bằng tọa độ tuyệt đối | Bàn phím/gesture bar che nút | Scroll và action inset phù hợp |
| Cố giữ 3 cột bằng font nhỏ | Không tiếp cận được với chữ lớn | Reflow về ít cột hơn |
| Lock height cho form có Dynamic Type | Text bị cắt | Wrap height + scroll |
| Dùng ellipsis cho thông báo lỗi | Người dùng không đọc được nguyên nhân | Hiển thị validation đầy đủ |
| Đổi layout làm reset form | Local state thuộc nhánh view bị tháo | Hoist state/repository |
| Đổi layout khiến gọi mạng lại vô hạn | Side effect gắn vào render/nhánh UI | Để refresh trong state holder và policy |
| Đặt control trải qua hinge | Hinge có thể che hoặc chia vùng | Dùng folding feature và vùng usable |
| Chỉ test portrait trên một model | Bỏ sót split-screen/zoom/text scale | Ma trận kích thước + trợ năng |
| Coi Preview là test toàn diện | Preview không thay hành vi OS/phần cứng | Simulator + thiết bị thật |
| Chỉ dùng màu chỉ trạng thái SYNCED | Người mù màu/screen reader khó hiểu | Text/icon/semantics |
| Bỏ focus order khi chuyển hai sang một pane | Điều hướng trợ năng khó | Test TalkBack/VoiceOver/bàn phím |
| Đánh dấu synced khi màn hình chuyển layout | Bố cục không liên quan xác nhận server | Repository chỉ xác nhận khi có phản hồi backend |
| Tạo width class rồi coi là device type | Window class có thể đổi runtime | Xử lý adaptive liên tục |
| Mọi thiết bị rộng đều dùng nhiều panel | Nội dung có thể chỉ cần một luồng đọc | Giới hạn content width, ưu tiên tác vụ |

## 27. Bài thực hành: một phiếu bảo trì qua năm vùng hiển thị

**Tình huống học tập:** một ứng dụng Android/iOS có danh sách phiếu, chi tiết phiếu, ghi chú và nút **Lưu trên thiết bị**. Nhân viên đang sửa **#42 / EQ-042**; ghi chú là **Đã kiểm tra dây nguồn**. Bản nháp có thể được lưu local khi offline, chỉ chuyển thành **Đã đồng bộ** sau xác nhận server.

Sản phẩm muốn:

- Khi hẹp, dùng một panel có điều hướng List → Detail → Back.
- Khi rộng và đủ cao, dùng hai panel nếu mỗi bên đủ khả năng đọc.
- Giữ lựa chọn #42 và nội dung đang sửa khi resize.
- Không che form hoặc nút Lưu khi có bàn phím.
- Tôn trọng Dynamic Type/font scale, screen reader, và bản lề nếu có.

### Dữ liệu kích thước kiểm thử

| Mẫu | Width | Height | Điều kiện thêm |
|---|---:|---:|---|
| A | 360dp | 780dp | Font bình thường |
| B | 720dp | 900dp | Font bình thường |
| C | 1024dp | 768dp | Font bình thường |
| D | 860dp | 390dp | Landscape chiều cao thấp |
| E | 960dp | 780dp | Hinge dọc ở giữa, rộng 40dp và che nội dung |
| F | 420pt | 820pt | Cửa sổ iPad hẹp, Dynamic Type lớn |

Với demo Compose, quy tắc hai panel là **width từ 840dp và height từ 480dp**, nhưng với E phải xét lại các vùng **usable** tách bởi hinge. Với SwiftUI demo, quy tắc tạm dùng **width từ 720pt và height từ 480pt**. Hai quy tắc là **minh họa riêng cho mỗi UI**, không được coi tương đương 1:1 giữa các nền tảng.

### Nhiệm vụ

1. Giải thích vì sao **isTablet** hoặc tên model không đủ để chọn layout cho A–F.
2. Áp dụng điều kiện của Compose demo cho A, B, C, D; ghi single/dual theo từng mẫu và lý do.
3. Với E, giả định hinge nằm chính giữa và rộng 40dp: tính bề rộng mỗi vùng usable. Tại sao không cho TextField trải ngang hinge dù tổng width 960dp?
4. Với F, tại sao việc app chạy trên iPad không đồng nghĩa đủ chỗ cho hai panel? Dynamic Type làm thay đổi quyết định như thế nào?
5. Đề xuất bố cục single pane và dual pane cho phiếu #42; xác định vị trí nút Lưu, thông báo lỗi và đường quay lại.
6. Dùng BoxWithConstraints xây logic chọn mode; nêu nơi giữ selectedTicketId và note để đổi mode không làm mất dữ liệu.
7. Đối chiếu cùng giải pháp bằng GeometryReader hoặc NavigationSplitView trong SwiftUI. Lưu ý khác biệt giữa @State, Binding và repository.
8. Mô tả cách xử lý khi bàn phím chiếm hơn một nửa chiều cao nhưng nhân viên cần lưu ghi chú.
9. Viết hai yêu cầu accessibility cụ thể cho row phiếu và nút Lưu; cách kiểm chứng bằng TalkBack/VoiceOver.
10. Lập ít nhất **tám test case** bao gồm resize, hinge, font scale, keyboard, screen reader, offline save và khôi phục state.
11. Nếu ghi chú đã được báo **Đã lưu trên thiết bị** trước khi resize nhưng app bị kết thúc process ngay sau đó, dữ liệu phải được khôi phục từ đâu?
12. Nêu một trường hợp nên giữ một cột trên cửa sổ rất rộng, và giải thích theo độ dài dòng/tác vụ.

### Gợi ý tự đối chiếu

<details>
<summary>Chỉ mở đáp án gợi ý sau khi tự thực hiện</summary>

**1.** Các mẫu mô tả không gian khả dụng chứ không mô tả model; cùng iPad có thể ở cửa sổ hẹp F. Cần đo constraints/window, height, insets và nội dung.

**2.** Theo quy tắc mẫu: **A single, B single, C dual, D single**. D đủ width nhưng height 390dp nhỏ hơn 480dp.

**3.** Nếu hinge chính giữa và chiếm 40dp, mỗi vùng còn khoảng **(960 − 40)/2 = 460dp**. Có thể xem mỗi vùng như một nơi đặt pane, nhưng phải đánh giá min width cho list/detail; không được vẽ control xuyên vùng che.

**4.** F chỉ rộng 420pt và còn Dynamic Type lớn, nên cần một panel/scroll hoặc layout tự thích nghi. Tên thiết bị iPad không giải quyết bài toán.

**5.** Hẹp: List hoặc Detail riêng, nút Back rõ, form có scroll. Rộng: List trái/Detail phải; nút Lưu vẫn gần form và nằm trong safe area, không bị IME che.

**6.** BoxWithConstraints đo vùng parent; screen/ViewModel giữ selectedId và form state có vòng đời phù hợp. Bản nháp đã commit nằm trong repository.

**7.** SwiftUI có GeometryReader, size class hoặc NavigationSplitView; @State/@Binding giữ UI state theo owner, không tự bảo đảm ghi file/database.

**8.** Form có scroll và cơ chế đưa field focused vào vùng nhìn thấy, action tránh IME inset; nếu cần giảm số pane khi chiều cao thấp.

**9.** Row có nhãn mã/trạng thái và trạng thái selected rõ; nút Lưu có tên hành động và touch target đủ. Kiểm tra thứ tự focus, chữ lớn và thao tác kích hoạt bằng screen reader.

**10.** Có thể chọn ADP-01/03/05/07/09/13/15/16/21/24, ghi điều kiện, kỳ vọng, kết quả và thiết bị.

**11.** Từ repository/database bền vững, không chỉ từ biến ViewModel hoặc @State của UI.

**12.** Một form văn bản dài hoặc màn hình đọc nội dung tuyến tính có thể giới hạn max width và giữ một cột để tăng khả năng đọc; không nhất thiết tận dụng mọi pixel bằng nhiều pane.

</details>

## 28. Checklist thiết kế trước phát hành

- [ ] Bố cục quyết định theo **window/content constraints**, không theo tên thiết bị.
- [ ] Hiểu đúng pixel, density, Android dp/sp, iOS point và Dynamic Type.
- [ ] Có quy tắc breakpoint dựa trên min width/height của nội dung.
- [ ] Window size class là công cụ ra quyết định, không là nhãn phone/tablet tuyệt đối.
- [ ] Component con thích ứng với vùng parent cấp, không giả định full screen.
- [ ] Có xử lý safe area, system bars, display cutout và keyboard.
- [ ] Action chính/validation vẫn nhìn thấy và chạm được khi cửa sổ hẹp.
- [ ] Text có thể wrap hoặc scroll, không bị ép nhỏ khi font scale tăng.
- [ ] Layout hoạt động ở short landscape và cửa sổ multiwindow.
- [ ] Foldable được xử lý theo folding feature/hinge, không chỉ tổng width.
- [ ] Chuyển single/dual pane không làm mất selected ID, form state hoặc vị trí điều hướng cần thiết.
- [ ] Dữ liệu đã lưu local vẫn ở repository; thay đổi layout không tự gọi network hoặc đánh dấu synced.
- [ ] Android Compose chọn constraints/window classes và quản lý state/lifecycle phù hợp.
- [ ] Android Views dùng constraints, resource/window handling phù hợp, không khóa pixel.
- [ ] SwiftUI dùng GeometryReader/size class/ViewThatFits/NavigationSplitView đúng scope.
- [ ] Có kiểm thử iPad multiwindow, Android split-screen, ngoại cảnh keyboard và external display khi áp dụng.
- [ ] Touch targets và trạng thái hành động phù hợp theo platform.
- [ ] TalkBack/VoiceOver đọc được nhãn, status, selection và thứ tự thao tác.
- [ ] Có kiểm thử Dynamic Type/font scale lớn, RTL, bản dịch dài và Reduce Motion.
- [ ] Kết quả test ghi đúng PASS/FAIL/BLOCKED/NOT RUN và có bằng chứng phù hợp.
- [ ] Không thu thập hoặc đính kèm dữ liệu cá nhân thật trong log/ảnh kiểm thử nếu không được phép.

## 29. Tài liệu chính thức để nghiên cứu thêm

- [Android Developers — Adaptive layouts in Compose](https://developer.android.com/develop/ui/compose/layouts/adaptive): bố cục Compose thích ứng.
- [Android Developers — Window size classes](https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes): lựa chọn bố cục theo loại kích thước cửa sổ.
- [Android Developers — Adaptive navigation](https://developer.android.com/develop/ui/compose/layouts/adaptive/build-adaptive-navigation): chuyển đổi navigation patterns theo không gian.
- [Android Developers — Compose WindowInsets](https://developer.android.com/develop/ui/compose/system/insets): xử lý vùng hệ thống/IME.
- [Android Developers — Large screens](https://developer.android.com/guide/topics/large-screens/support-different-screen-sizes): ứng dụng trên nhiều cửa sổ và kích thước.
- [Android Developers — Multi-window support](https://developer.android.com/guide/topics/large-screens/multi-window-support): hành vi cửa sổ Android.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics, focus và kiểm thử trợ năng.
- [Apple Developer — Layout](https://developer.apple.com/design/human-interface-guidelines/layout): định hướng bố cục của Apple.
- [Apple Developer — Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility): tiếp cận cho iPhone/iPad.
- [Apple Developer — GeometryReader](https://developer.apple.com/documentation/swiftui/geometryreader): local geometry trong SwiftUI.
- [Apple Developer — ViewThatFits](https://developer.apple.com/documentation/swiftui/viewthatfits): chọn View phù hợp constraints.
- [Apple Developer — NavigationSplitView](https://developer.apple.com/documentation/swiftui/navigationsplitview): navigation nhiều cột thích ứng.
- [Apple Developer — DynamicTypeSize](https://developer.apple.com/documentation/swiftui/dynamictypesize): cỡ chữ theo người dùng.

## 30. Kết luận

**Thiết kế layout theo không gian khả dụng** nghĩa là quyết định cách trình bày dựa trên kích thước **cửa sổ và vùng được cấp cho component**, sau khi xét insets, chiều cao, bàn phím, bản lề và nhu cầu thực của nội dung. Nó không phải viết riêng một layout theo từng tên điện thoại hoặc gắn nhãn tablet là “luôn hai cột”.

Ở Android, window size class giúp định hướng cấu trúc màn hình còn **BoxWithConstraints/Views constraints** giúp component tự điều chỉnh. Ở iOS, **GeometryReader, size class, ViewThatFits và NavigationSplitView** hỗ trợ các tầng quyết định tương ứng. Trên cả hai nền tảng, tiêu chí thành công là **nội dung còn đọc được, hành động còn thực hiện được, trợ năng còn dùng được và dữ liệu/selection không mất khi cửa sổ đổi kích thước**. Layout đúng phải tiếp tục hỗ trợ dữ liệu offline và trạng thái đồng bộ trung thực, bất kể ứng dụng được viết native hay dùng một công nghệ đa nền tảng.

