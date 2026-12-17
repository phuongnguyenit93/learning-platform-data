# Xây dựng design system với màu, kiểu chữ, spacing và component

> **Chương:** Thiết kế trải nghiệm  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích design system là gì và phân biệt **quy tắc thiết kế**, **design token**, **thư viện component** và **màn hình sản phẩm**.
2. Thiết lập hệ màu có vai trò ngữ nghĩa, hỗ trợ light/dark theme, trạng thái tương tác và khả năng tiếp cận.
3. Xây dựng thang kiểu chữ, spacing và kích thước phù hợp với Android/iOS, đồng thời hỗ trợ chữ phóng to và nhiều kích thước màn hình.
4. Viết đặc tả component với API, biến thể, trạng thái, hành vi, nội dung, khả năng tiếp cận và tình huống lỗi.
5. Liên kết thiết kế với hiện thực Kotlin/Jetpack Compose, SwiftUI hoặc giải pháp đa nền tảng mà vẫn tôn trọng quy ước từng hệ điều hành.
6. Tổ chức quy trình kiểm thử, quản trị thay đổi và đo hiệu quả tái sử dụng design system.

## 1. Design system là gì và tại sao ứng dụng di động cần nó?

**Design system** là tập hợp có chủ đích gồm nguyên tắc thiết kế, quy tắc sử dụng, giá trị nền tảng, component có thể tái sử dụng, mẫu tương tác, hướng dẫn nội dung và quy trình duy trì nhằm tạo ra trải nghiệm nhất quán.

Design system không chỉ là một bộ màu đẹp hoặc một tệp các nút bấm. Một hệ thống tốt phải trả lời được:

- **Dùng cái gì?** Màu, kiểu chữ, kích thước, khoảng cách, biểu tượng, component và pattern có sẵn.
- **Dùng khi nào?** Quy tắc chọn component cho hành động chính, biểu mẫu, thông báo lỗi, trạng thái dữ liệu, điều hướng.
- **Hoạt động thế nào?** Trạng thái được bật/tắt, đang tải, thành công/thất bại; xử lý bàn phím, mạng yếu, chế độ nền, phóng to chữ.
- **Ai duy trì?** Quyền sở hữu, quy trình đề xuất thay đổi, kiểm thử và phiên bản áp dụng trên Android/iOS.

Ví dụ ứng dụng nhân viên bảo trì có ba màn hình: danh sách phiếu, tạo phiếu và chi tiết phiếu. Nếu mỗi màn hình dùng một cỡ chữ, một kiểu nút “Lưu”, ba màu cảnh báo khác nhau, người dùng phải học lại quy tắc. Design system giúp cả ba màn hình sử dụng cùng cách biểu đạt và phản hồi.

Trong phạm vi học phần **MOBILE_APPLICATION_DEVELOPMENT**, design system còn phải sống được trong điều kiện đặc thù của điện thoại: màn hình nhỏ, thao tác cảm ứng, bàn phím ảo, vùng an toàn của hệ điều hành, quyền truy cập camera/vị trí, dữ liệu ngoại tuyến, trạng thái đồng bộ và vòng đời ứng dụng có thể bị gián đoạn.

### Bốn tầng của hệ thống

~~~mermaid
flowchart TD
    A["Nguyên tắc và mục tiêu trải nghiệm"] --> B["Foundation: màu, kiểu chữ, spacing, icon, motion"]
    B --> C["Design token: giá trị gốc và token ngữ nghĩa"]
    C --> D["Component: nút, ô nhập, card, badge, dialog"]
    D --> E["Pattern: biểu mẫu, danh sách, trạng thái lỗi/ngoại tuyến"]
    E --> F["Màn hình Android, iOS và đa nền tảng"]
    F -.-> G["Kiểm thử, phản hồi và cải tiến"]
    G -.-> B
~~~

Mỗi tầng có mức ổn định khác nhau. Việc đổi màu nhận diện thường nên được xử lý tại token rồi lan đến các component. Việc sửa luồng gửi phiếu ngoại tuyến có thể tác động đến pattern và màn hình mà không đòi thay tất cả các token.

## 2. Bắt đầu bằng nguyên tắc và kiểm kê giao diện

Không nên mở công cụ thiết kế và định nghĩa ngay hàng chục màu. Hãy khảo sát **ngữ cảnh sử dụng** và **những điểm chưa thống nhất** trong sản phẩm trước.

### 2.1. Đặt nguyên tắc rõ ràng

Với ứng dụng bảo trì hiện trường, có thể chọn bốn nguyên tắc minh họa:

1. **Rõ trạng thái:** người dùng luôn biết phiếu đang là nháp, đã lưu cục bộ, chờ đồng bộ hay đã đồng bộ.
2. **Dễ dùng khi di chuyển:** hành động quan trọng có vùng chạm thuận tiện, thông tin ưu tiên nổi bật, không dựa vào thao tác hover.
3. **Không mất việc:** đóng/mở app hoặc mất mạng không làm mất dữ liệu đã cam kết lưu trên thiết bị.
4. **Tiếp cận được:** chữ có thể phóng to, thành phần có nhãn đọc bằng trình đọc màn hình, trạng thái không chỉ dựa vào màu sắc.

Các nguyên tắc này là tiêu chí để quyết định dùng component nào, thay vì chỉ là khẩu hiệu.

### 2.2. Làm bảng kiểm kê giao diện

Kiểm kê các màn hình đang có hoặc dự kiến xây dựng; ghi tên, vị trí xuất hiện và vấn đề cần thống nhất.

| Nhóm | Ví dụ hiện có | Câu hỏi phải thống nhất |
|---|---|---|
| Màu | Nút “Lưu” xanh; màn hình khác dùng tím | Màu nào biểu thị hành động chính? |
| Chữ | Tiêu đề 20/22/24; mô tả lúc đậm lúc nhạt | Các cấp thông tin được định nghĩa ra sao? |
| Khoảng cách | Card có padding 12/16/20 | Có thang spacing dùng chung không? |
| Component | Hai kiểu ô tìm kiếm, ba kiểu nút | Trường hợp nào cần biến thể riêng? |
| Trạng thái | Thông báo đồng bộ chỉ bằng chấm xanh | Người dùng không phân biệt trạng thái khi không thấy màu? |
| Nền tảng | Android và iOS dùng hai kiểu điều hướng | Có phần nào cần theo quy ước hệ điều hành? |

Kết quả của bước kiểm kê là **danh sách quyết định cần tiêu chuẩn hóa**, không nhất thiết là thư viện component hoàn chỉnh. Ưu tiên những thành phần xuất hiện nhiều và ảnh hưởng trực tiếp đến thao tác nghiệp vụ.

## 3. Design token: nguồn giá trị dùng chung

**Design token** là tên có ý nghĩa đặt cho một giá trị hoặc quyết định thiết kế, chẳng hạn màu chữ chính, khoảng cách giữa các trường nhập, kiểu chữ tiêu đề và bán kính card. Token giúp tránh viết lặp các giá trị cứng trong hàng chục màn hình.

### 3.1. Token gốc, ngữ nghĩa và component

| Tầng | Ví dụ | Ý nghĩa |
|---|---|---|
| **Primitive token** | blue-600, space-4, radius-8 | Giá trị gốc trong một thang |
| **Semantic token** | color.action.primary, color.text.default, space.form.gap | Quyết định dùng giá trị cho mục đích nào |
| **Component token** | button.primary.background, input.error.border | Điều chỉnh riêng cho thành phần cụ thể |

Ví dụ, primitive **blue-600** có thể là màu xanh thương hiệu, semantic **color.action.primary** trỏ đến nó ở giao diện sáng và một sắc độ khác ở giao diện tối; token **button.primary.background** lại tham chiếu đến **color.action.primary**. Khi đổi chủ đề sáng/tối, component không cần tự quyết định mã màu.

### 3.2. Quy ước đặt tên

Chọn một chuẩn dễ đoán, chẳng hạn:

~~~text
color.background.canvas
color.background.surface
color.text.primary
color.text.secondary
color.action.primary
color.action.onPrimary
color.border.default
color.feedback.error
color.feedback.success

type.body.medium
type.title.large
type.label.small

space.1
space.2
space.3
space.4
space.6
space.8

radius.card
radius.button
~~~

Từ “primary” có thể mang nghĩa khác nhau theo ngữ cảnh; tách **text.primary**, **action.primary**, **background.surface** để tránh nhầm. Không dùng tên như “mau-xanh-nut-trang-dang-nhap” cho token dùng toàn hệ thống.

### 3.3. Ví dụ bảng token giả định

Đây là bộ giá trị **minh họa** để học cách tổ chức. Các mã màu, kích thước, tỷ lệ tương phản và mức độ phù hợp cần được kiểm chứng cho sản phẩm thực tế.

~~~json
{
  "color": {
    "light": {
      "surface": "#FFFFFF",
      "onSurface": "#1B1B1F",
      "actionPrimary": "#2457A7",
      "onActionPrimary": "#FFFFFF",
      "error": "#B3261E"
    },
    "dark": {
      "surface": "#15151B",
      "onSurface": "#F3F2F7",
      "actionPrimary": "#B3C8FF",
      "onActionPrimary": "#0D2C61",
      "error": "#FFB4AB"
    }
  },
  "spacing": {
    "1": 4,
    "2": 8,
    "3": 12,
    "4": 16,
    "6": 24,
    "8": 32
  },
  "radius": {
    "small": 8,
    "medium": 12,
    "large": 20
  }
}
~~~

Bảng trên mô tả **ý tưởng nguồn dữ liệu chung**, chưa phải schema được mọi công cụ hiểu trực tiếp. Khi triển khai, cần định nghĩa đơn vị, kiểu dữ liệu, ánh xạ sang nền tảng, nguồn sở hữu và quy trình sinh code nếu dùng tự động hóa. Không được giả định một con số thiết kế luôn có cùng ý nghĩa vật lý trên Android và iOS.

## 4. Xây dựng hệ màu theo vai trò ngữ nghĩa

### 4.1. Phân biệt màu nhận diện và màu chức năng

Một bảng màu cho ứng dụng di động thường cần nhiều vai trò hơn “primary, secondary, red, green”:

| Vai trò | Dùng cho | Không nên dùng để |
|---|---|---|
| **Brand/action** | Hành động chính, điểm nhấn nhận diện | Tô mọi đoạn chữ hoặc mọi nút bất kể mức ưu tiên |
| **Surface/background** | Nền ứng dụng, card, sheet | Dùng một giá trị cố định cho mọi chế độ sáng/tối |
| **On-surface/text** | Chữ hoặc icon đặt trên nền tương ứng | Chỉ dựa vào độ trong suốt để tạo mọi cấp chữ |
| **Border/outline** | Phân ranh giới, đường viền ô nhập | Thay hoàn toàn nhãn và mô tả |
| **Success** | Hoàn thành thao tác được hệ thống xác nhận | Báo “đồng bộ xong” khi mới lưu local |
| **Warning** | Cảnh báo có nguy cơ hoặc cần chú ý | Thay cho mọi lỗi nghiêm trọng |
| **Error** | Lỗi xác thực, lưu dữ liệu hoặc thao tác | Đánh dấu một thông tin trung tính |
| **Info/pending** | Đang xử lý, chờ đồng bộ, nội dung hướng dẫn | Tạo cảm giác công việc chắc chắn đã thành công |

Mỗi màu nền cần có cặp màu **chữ/icon đặt trên nó**. Ví dụ **actionPrimary + onActionPrimary** là một cặp, **surface + onSurface** là cặp khác. Cặp màu phải được đo tương phản trong từng theme.

### 4.2. Light mode, dark mode và màu động

**Light/dark theme** không chỉ là đảo nền trắng thành đen. Cần xem lại đồng thời màu nền, chữ, icon, đường viền, bóng/độ cao, hình ảnh, biểu đồ và trạng thái lỗi. Màu sáng dùng tốt trên nền trắng có thể mất độ rõ trên nền tối.

- **Android:** Material 3 và các API theme cung cấp hệ màu có vai trò ngữ nghĩa; một số thiết bị/phiên bản hỗ trợ màu động theo hệ thống. Sản phẩm cần quyết định phạm vi cho phép màu động thay đổi nhận diện.
- **iOS:** ưu tiên màu ngữ nghĩa và cơ chế thích ứng với môi trường giao diện; dùng asset có biến thể theo appearance khi cần giữ nhận diện.
- **Đa nền tảng:** định nghĩa token ngữ nghĩa dùng chung, sau đó ánh xạ sang theme của framework và kiểm tra thật trên từng OS.

Màu động, chế độ tương phản cao và cấu hình trợ năng có thể khiến kết quả khác bản thiết kế tĩnh. Thiết kế phải được kiểm thử trong các trạng thái đó.

### 4.3. Tương phản và giao tiếp không chỉ qua màu sắc

Để tham khảo mục tiêu **WCAG mức AA** cho nội dung số, tỷ lệ tương phản màu thường được đánh giá với các ngưỡng:

- Chữ thông thường: **ít nhất 4,5:1**.
- Chữ lớn theo định nghĩa của tiêu chí: **ít nhất 3:1**.
- Thành phần phi văn bản cần thiết để hiểu hoặc thao tác (ví dụ ranh giới input, biểu tượng trạng thái): **ít nhất 3:1** so với màu liền kề khi tiêu chí áp dụng.

Tỷ lệ tương phản được tính từ độ chói tương đối của hai màu:

\[
\text{Contrast ratio} = \frac{L_{\text{sáng hơn}} + 0{,}05}{L_{\text{tối hơn}} + 0{,}05}
\]

Phải tính độ chói theo cách chuẩn hóa của phép đo tương phản, **không** lấy trung bình ba giá trị RGB thô. Những ngưỡng trên là điểm tham chiếu phổ biến; tiêu chí cụ thể còn phụ thuộc loại nội dung, trạng thái component và mức yêu cầu tiếp cận của sản phẩm.

**Ví dụ về trạng thái phiếu ngoại tuyến:**

| Trạng thái thật | Nội dung hiển thị | Biểu đạt bổ trợ |
|---|---|---|
| Đã lưu trên máy | “Đã lưu trên thiết bị” | Icon lưu + thông tin thời điểm |
| Chờ đồng bộ | “Chờ đồng bộ” | Icon đồng hồ/chờ + mô tả chưa có xác nhận máy chủ |
| Đang đồng bộ | “Đang đồng bộ” | Chỉ báo tiến trình phù hợp + nhãn trạng thái |
| Đồng bộ thành công | “Đã đồng bộ” | Icon xác nhận + thời điểm xác nhận |
| Không thể đồng bộ | “Đồng bộ thất bại” | Icon lỗi + nguyên nhân và hành động thử lại nếu có |

Một chấm đỏ hoặc xanh đứng riêng là không đủ: người dùng mù màu, dùng màn hình kém chất lượng hoặc trình đọc màn hình có thể không hiểu ý nghĩa.

## 5. Hệ kiểu chữ: phân cấp rõ và thích ứng với người dùng

Typography là **hệ thống cấp bậc thông tin và cách chữ vận hành**, không chỉ là chọn font. Nó gồm font family, kích thước, độ đậm, chiều cao dòng, khoảng cách chữ, cách xuống dòng và khả năng mở rộng.

### 5.1. Xây dựng typography scale theo vai trò

Ví dụ thang vai trò minh họa cho ứng dụng quản lý công việc:

| Vai trò | Mức kích thước tham khảo ở thiết kế cơ sở | Trường hợp dùng |
|---|---:|---|
| Display / headline | 28–32 | Tiêu đề trang đặc biệt, ít xuất hiện |
| Title large | 22–24 | Tiêu đề màn hình/section quan trọng |
| Title medium | 18–20 | Tiêu đề card, nhóm dữ liệu |
| Body | 16 | Nội dung phiếu, hướng dẫn, giá trị quan trọng |
| Body small | 14 | Thông tin phụ có ý nghĩa |
| Label | 14–16 | Nút, nhãn trường nhập, trạng thái |
| Caption | 12–13 | Metadata thật sự phụ, không chứa yêu cầu bắt buộc |

**Các con số là ví dụ để bắt đầu, không phải thang tiêu chuẩn bắt buộc.** Đơn vị sử dụng khi lập trình phụ thuộc hệ sinh thái: Android thường dùng **sp** cho chữ để tôn trọng cỡ chữ do người dùng chọn; iOS dùng **point** cùng kiểu chữ có khả năng thích ứng theo Dynamic Type. Không suy rằng 16 sp và 16 pt luôn hiển thị giống nhau trên mọi máy.

### 5.2. Luôn dự tính chữ phóng to

Nếu người dùng tăng cỡ chữ trong phần cài đặt hệ thống, một layout dùng độ cao cố định có thể cắt mất nhãn hoặc che nút. Vì vậy:

- Ưu tiên style chữ **ngữ nghĩa và có hỗ trợ scaling** từ hệ thống/framework.
- Cho phép nội dung xuống dòng ở vùng cần thiết; tránh đặt chiều cao cứng cho một hàng có nhiều chữ.
- Kiểm tra nội dung tiếng Việt có dấu, chuỗi dài, ngày giờ, số tiền, mã phiếu và các ngôn ngữ khác nếu ứng dụng hỗ trợ.
- Không dựa duy nhất vào chữ quá nhỏ để “nhét vừa” nhiều thông tin.
- Đảm bảo **nội dung cốt lõi vẫn đọc và thao tác được** khi kích thước chữ lớn, trong khi cho phép màn hình cuộn.

Ví dụ một card có dòng “Thiết bị cần bảo trì khẩn cấp tại khu nhà A” không nên bị cắt thành một từ không có nghĩa chỉ vì người dùng tăng cỡ chữ.

### 5.3. Font chữ và khả năng đọc

Khi cân nhắc font thương hiệu:

1. Kiểm tra hỗ trợ đầy đủ dấu tiếng Việt và các glyph cần thiết.
2. Kiểm tra trọng lượng font, khả năng đọc ở cỡ nhỏ, số và ký hiệu.
3. Cân nhắc thời gian tải font, kích thước asset và cách fallback khi thiếu.
4. Đảm bảo trọng lượng chữ và chiều cao dòng nhất quán theo token.
5. Kiểm thử bằng VoiceOver/TalkBack vì ngữ nghĩa heading/label không được quyết định chỉ bởi việc chữ nhìn to hơn.

Không nên ép ứng dụng Android và iOS phải dùng một bộ kiểu chữ y hệt nếu điều đó làm mất lợi ích về quy ước hệ thống hoặc Dynamic Type. Có thể giữ **cùng vai trò thông tin** nhưng ánh xạ sang font/style hợp với từng nền tảng.

## 6. Spacing và bố cục: tạo nhịp thị giác ổn định

Spacing là khoảng cách giữa các phần tử: lề màn hình, padding trong card, gap giữa nhãn và ô nhập, khoảng cách giữa các nhóm. Hệ spacing giúp người dùng nhận ra nhóm nào liên quan với nhau.

### 6.1. Ví dụ spacing scale

Một hệ đơn giản thường bắt đầu từ bước cơ sở **4 đơn vị thiết kế**:

| Token | Giá trị minh họa | Cách dùng thường gặp |
|---|---:|---|
| space.1 | 4 | Khoảng rất nhỏ giữa icon và thông tin bổ trợ |
| space.2 | 8 | Icon–text, nhãn–nội dung gần nhau |
| space.3 | 12 | Các thành phần trong nhóm nhỏ |
| space.4 | 16 | Padding card, khoảng cách form |
| space.6 | 24 | Khoảng cách giữa hai section |
| space.8 | 32 | Phân tách nhóm nội dung lớn |

Giá trị này cần được **ánh xạ sang dp trên Android, point trong bố cục iOS hoặc đơn vị thích hợp của framework**. Không có nghĩa 16 đơn vị sẽ tạo cùng khoảng cách vật lý tính bằng milimét trên mọi thiết bị.

**Quy tắc nhóm:** các thành phần thuộc cùng một nhóm nên có khoảng cách nội bộ nhỏ hơn khoảng cách đến nhóm khác. Ví dụ nhãn trường nhập và ô nhập cách nhau 8; các trường nhập cách nhau 16; hai phần lớn của form cách nhau 24.

### 6.2. Padding, margin và gap khác nhau

- **Padding:** khoảng trống **bên trong** ranh giới của component (ví dụ khoảng từ viền card đến nội dung).
- **Margin / khoảng cách ngoài:** khoảng trống giữa component và thành phần khác; trong các hệ layout hiện đại có thể được quản lý bằng container thay vì thuộc tính margin của từng component.
- **Gap / spacing trong layout:** khoảng cách đồng nhất giữa các phần tử cùng cấp.

Ở cấp thiết kế, cần quy định **ai sở hữu khoảng cách**. Nếu cả component con và container cha đều tự thêm padding 16, tổng khoảng cách có thể bị nhân đôi.

### 6.3. Kích thước màn hình và vùng an toàn

Một design system di động cần quy tắc cho:

- Màn hình nhỏ, màn hình lớn, tablet và chế độ ngang.
- **Safe area / window insets:** vùng có camera notch, thanh trạng thái, thanh điều hướng, chỉ báo thao tác hoặc bàn phím ảo.
- **Responsive/adaptive layout:** danh sách một cột trên điện thoại và bố cục hai pane trên tablet khi phù hợp.
- Bàn phím xuất hiện, thay đổi kích thước vùng hiển thị hoặc che nút hành động.
- Chữ lớn gây tăng chiều cao card, chuyển từ hai cột sang một cột.
- Thay đổi hướng thiết bị, theme hoặc kích thước cửa sổ khi ứng dụng đang chạy.

Không tạo một màn hình cố định theo ảnh thiết kế ở đúng một độ phân giải rồi kỳ vọng nền tảng tự xử lý các vùng hệ thống.

### 6.4. Vùng chạm không đồng nhất với kích thước icon

Một icon có thể được vẽ ở 20–24 đơn vị thiết kế nhưng vùng nhận chạm phải đủ thuận tiện. Các hướng dẫn nền tảng thường dùng mốc tham khảo như **48 × 48 dp** cho mục tiêu cảm ứng Android và **44 × 44 point** cho mục tiêu cảm ứng iOS; hãy kiểm tra lại yêu cầu của thành phần cụ thể, phiên bản nền tảng và các trường hợp ngoại lệ. Vùng chạm của hai nút liền kề cũng không được chồng lấn gây bấm nhầm.

Đặc tả cần phân biệt **kích thước hình vẽ**, **padding** và **vùng chạm hiệu dụng**.

## 7. Component: từ một hình vẽ thành hợp đồng sử dụng

Một **component** có thể tái sử dụng không chỉ là hình chữ nhật có màu và chữ. Nó là một **hợp đồng** gồm diện mạo, API dữ liệu, trạng thái, phản hồi sự kiện, hành vi với người dùng và yêu cầu tiếp cận.

### 7.1. Đặc tả mẫu: nút hành động

| Thuộc tính | Ví dụ đặc tả |
|---|---|
| Tên | **PrimaryButton** |
| Vai trò | Thực hiện hành động quan trọng nhất tại một vùng giao diện |
| Input | Nhãn, callback khi bấm, trạng thái loading, enabled, icon tùy chọn |
| Token | action.primary, onActionPrimary, label, spacing và radius tương ứng |
| Trạng thái | Mặc định, được nhấn, nhận focus, vô hiệu hóa, đang xử lý |
| Kích thước | Hỗ trợ chữ mở rộng, vùng chạm theo yêu cầu của nền tảng |
| Phản hồi | Khi nhấn hiển thị trạng thái có phản hồi; khi đang xử lý tránh gửi trùng |
| Accessibility | Có nhãn hành động, trạng thái vô hiệu hóa/đang xử lý có ngữ nghĩa phù hợp |
| Cảnh báo sử dụng | Không dùng nhiều PrimaryButton tranh nhau cùng một vị trí ưu tiên |

Có thể dùng các biến thể:

- **Primary:** hành động chính trong màn hình hoặc bước hiện tại.
- **Secondary:** hành động hỗ trợ nhưng vẫn có ý nghĩa.
- **Tertiary/text:** hành động ít ưu tiên như “Xem chi tiết”.
- **Destructive:** hành động xóa hoặc thay đổi không dễ khôi phục, có thông báo và xác nhận phù hợp với mức rủi ro.

Biến thể không đồng nghĩa với việc cần xây bốn lớp code hoàn toàn khác. Một component có thể nhận **variant** rồi chọn token và hành vi thích hợp.

### 7.2. Ma trận trạng thái của component

| Trạng thái | Hình thức | Hành vi | Yêu cầu nội dung/trợ năng |
|---|---|---|---|
| Default | Dùng token theo theme | Có thể thao tác | Nhãn có nghĩa |
| Pressed | Phản hồi thị giác/haptic nếu phù hợp | Bắt đầu hành động | Không phát ra nhiều yêu cầu ngoài ý muốn |
| Focused | Có dấu hiệu focus rõ | Nhận bàn phím/phương tiện hỗ trợ | Thứ tự focus hợp lý |
| Disabled | Thể hiện không tương tác | Không phát hành động | Trạng thái được mô tả khi phương tiện hỗ trợ cần |
| Loading | Spinner hoặc thông điệp tiến trình | Chống thao tác trùng khi đang xử lý | “Đang lưu…” thay vì chỉ spinner |
| Success | Thông báo hoặc trạng thái kết quả | Không giả định thành công trước xác nhận | “Đã lưu trên thiết bị” khác “Đã đồng bộ” |
| Error | Thông điệp lỗi sát hành động | Có lối sửa hoặc thử lại | Nêu điều gì không thành công và người dùng nên làm gì |

Một component nút không nhất thiết phải tự xử lý toàn bộ nghiệp vụ. Ví dụ **SaveButton** chỉ phát sự kiện yêu cầu lưu; tầng xử lý nghiệp vụ quyết định ghi dữ liệu local, chống thao tác lặp, gửi server và trả về trạng thái phù hợp. Thiết kế component phải mô tả cách thể hiện các trạng thái do nghiệp vụ cung cấp.

### 7.3. Các component cần ưu tiên trong ứng dụng di động

| Component | Điểm thiết kế cần kiểm tra |
|---|---|
| Text field | Nhãn vẫn có khi có nội dung, bàn phím phù hợp, lỗi rõ, mô tả và hỗ trợ nhập dài |
| Search field | Trạng thái rỗng, nhập liệu, xóa từ khóa, kết quả không có dữ liệu |
| Card/list item | Mật độ thông tin, vùng chạm, trạng thái được chọn, skeleton nếu cần |
| Top app bar/navigation | Điều hướng, tiêu đề dài, nút quay lại và hành vi của hệ thống |
| Bottom navigation/tab | Số mục và nhãn rõ ràng, trạng thái chọn, khả năng phóng to chữ |
| Dialog/bottom sheet | Khi nào dùng, đóng, hành động chính, độ cao thay đổi khi mở bàn phím |
| Snackbar/banner/inline error | Mức độ quan trọng, khả năng thấy/đọc lại, hành động khôi phục |
| Empty state | Vì sao chưa có dữ liệu, đề xuất bước tiếp theo |
| Progress indicator | Không mơ hồ giữa “đang chờ” và “đã hoàn tất” |
| Status badge/chip | Luôn có chữ/icon có nghĩa, không lệ thuộc màu |

Không phải mọi nơi cần nhiều component mới. Hãy ưu tiên **component chuẩn của nền tảng** và chỉ tạo thành phần tùy biến khi có nhu cầu rõ, tránh mất khả năng hỗ trợ trợ năng hoặc hành vi mà hệ điều hành đã cung cấp.

## 8. Pattern: phối hợp component để giải quyết một luồng nghiệp vụ

**Pattern** là cách nhiều component hoạt động cùng nhau trong một tình huống lặp lại. Một trang form bao gồm nhãn, input, cảnh báo lỗi, nút lưu và trạng thái đồng bộ là một pattern; riêng ô nhập không thể quyết định toàn bộ luồng.

### Ví dụ: mẫu phiếu bảo trì hoạt động offline

Màn hình có:

1. App bar “Tạo phiếu bảo trì”.
2. Các trường “Mã thiết bị”, “Thời điểm”, “Ghi chú”.
3. Khu vực ảnh minh chứng; chỉ yêu cầu quyền camera khi người dùng chọn chụp.
4. Nút chính “Lưu trên thiết bị”.
5. Status component hiển thị **“Đã lưu cục bộ — chờ đồng bộ”** sau khi ghi thành công.
6. Tùy chọn “Đồng bộ ngay” khi có điều kiện; phản hồi lỗi nếu không thực hiện được.

~~~mermaid
flowchart TD
    A["Người dùng bấm Lưu trên thiết bị"] --> B{"Dữ liệu hợp lệ?"}
    B -->|"Chưa"| C["Input hiển thị lỗi cạnh trường cần sửa"]
    B -->|"Có"| D["Nút chuyển sang Đang lưu"]
    D --> E{"Lưu local thành công?"}
    E -->|"Không"| F["Thông báo lỗi và hướng khôi phục"]
    E -->|"Có"| G["Status: Đã lưu trên thiết bị, chờ đồng bộ"]
    G --> H["Bộ đồng bộ làm việc khi điều kiện cho phép"]
    H --> I{"Máy chủ xác nhận?"}
    I -->|"Có"| J["Status: Đã đồng bộ"]
    I -->|"Chưa / lỗi"| K["Giữ trạng thái chờ hoặc lỗi có thể xử lý"]
~~~

Tính nhất quán của design system ở đây giúp người dùng hiểu đúng **hành động đã hoàn tất đến bước nào**. Màu và icon chỉ bổ trợ cho thông điệp. Hệ thống không hứa tác vụ nền sẽ chạy đúng một thời điểm, vì Android/iOS đều có giới hạn về chạy nền, trạng thái pin và vòng đời ứng dụng.

### Lỗi và quyền truy cập là trạng thái thiết kế bắt buộc

Khi camera bị từ chối, màn hình không nên chỉ đóng hoặc hiển thị nút bị mờ. Một pattern phù hợp giải thích “Chưa thể chụp ảnh vì chưa có quyền truy cập camera”, đề xuất mở cài đặt khi cần và cung cấp phương án chọn ảnh/ghi chú nếu nghiệp vụ cho phép. Cần thiết kế cả trường hợp người dùng cho phép rồi sau đó thu hồi quyền.

Tương tự, khi dữ liệu offline chưa đồng bộ, trạng thái đó phải được giữ và khôi phục sau khi ứng dụng bị hệ điều hành kết thúc. Đó là sự phối hợp giữa **thiết kế trải nghiệm**, **lưu trữ bền vững**, **vòng đời** và **xử lý tác vụ nền**.

## 9. Triển khai trên Android, iOS và giải pháp đa nền tảng

### 9.1. Dùng token để chia sẻ ý nghĩa, không ép mọi nền tảng giống hệt

Cùng một quy tắc “hành động chính nổi bật, nhãn đọc được, mục tiêu cảm ứng đủ lớn” có thể được thực hiện bằng các thành phần gốc khác nhau. Lợi ích là giữ trải nghiệm và trạng thái thống nhất, đồng thời tôn trọng Material/Android và quy ước giao diện iOS.

| Mục tiêu | Android/Jetpack Compose | iOS/SwiftUI | Đa nền tảng |
|---|---|---|---|
| Màu ngữ nghĩa | Color scheme/theme, có thể hỗ trợ màu động | Color/asset thích ứng appearance | Theme/token chung ánh xạ theo OS |
| Typography | Text style với cỡ chữ sp và hỗ trợ cỡ chữ hệ thống | Font theo vai trò và Dynamic Type | Mapping role → style thích ứng OS |
| Spacing | Dp, Modifier padding và layout | Point, padding và stack spacing | Giá trị token quy đổi sang đơn vị layout của framework |
| Component | Button, TextField, Card… theo Compose | Button, TextField, List… theo SwiftUI | Widget/component có biến thể và tầng tích hợp native khi cần |
| Safe area | Insets / edge-to-edge và xử lý bàn phím | Safe area, keyboard avoidance phù hợp | Kiểm tra các API tương ứng trên cả hai OS |
| Accessibility | Semantics, TalkBack, target touch | Accessibility modifiers, VoiceOver | Cơ chế của framework cộng kiểm thử trên thiết bị thật |

Nếu dùng giải pháp đa nền tảng, các trạng thái và token có thể chia sẻ, nhưng cần kiểm tra các chi tiết như cỡ chữ hệ thống, điều hướng quay lại, thông báo, quyền camera và màn hình nhập liệu trên từng OS.

### 9.2. Ví dụ Kotlin với Jetpack Compose

Đoạn code minh họa một nút lưu có sử dụng component của nền tảng và token spacing. Nó giả định ứng dụng đã cấu hình Material theme.

~~~kotlin
object AppSpacing {
    val small = 8.dp
    val medium = 16.dp
    val large = 24.dp
}

@Composable
fun SaveDraftButton(
    isSaving: Boolean,
    onSave: () -> Unit
) {
    Button(
        onClick = onSave,
        enabled = !isSaving,
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 48.dp),
        contentPadding = PaddingValues(
            horizontal = AppSpacing.medium,
            vertical = AppSpacing.small
        )
    ) {
        if (isSaving) {
            CircularProgressIndicator(
                modifier = Modifier.size(16.dp),
                strokeWidth = 2.dp
            )
            Spacer(modifier = Modifier.width(AppSpacing.small))
        }
        Text(
            text = if (isSaving) "Đang lưu..." else "Lưu bản nháp"
        )
    }
}
~~~

**Ý tưởng cần học:** nút dùng theme và style của component, còn spacing là token tái sử dụng. Đây là đoạn thân component: khi đưa vào dự án Kotlin thực tế, cần khai báo import phù hợp cho Compose, Material 3 và Dp. Trạng thái **isSaving** do tầng gọi component điều khiển, không được tự suy từ việc người dùng vừa bấm nút. Nếu hành động có thể hoàn thành bất đồng bộ, tầng nghiệp vụ cần chặn request trùng theo yêu cầu nghiệp vụ. Khi kiểm thử, xác nhận thông điệp “Đang lưu…” được TalkBack đọc đúng và chữ phóng to không bị cắt.

### 9.3. Ví dụ SwiftUI

~~~swift
import SwiftUI

struct SaveDraftButton: View {
    let isSaving: Bool
    let onSave: () -> Void

    var body: some View {
        Button(action: onSave) {
            HStack(spacing: 8) {
                if isSaving {
                    ProgressView()
                }
                Text(isSaving ? "Đang lưu..." : "Lưu bản nháp")
            }
            .frame(maxWidth: .infinity, minHeight: 44)
        }
        .buttonStyle(.borderedProminent)
        .disabled(isSaving)
    }
}
~~~

SwiftUI ở ví dụ này dùng kiểu nút của hệ thống; các thiết lập theme, accessibility và kiểm thử Dynamic Type cần thực hiện trong ứng dụng cụ thể. Hai đoạn code **không được kỳ vọng cho ra pixel giống hệt nhau**. Chúng minh họa cùng một hợp đồng về tên hành động, trạng thái và mục tiêu cảm ứng.

### 9.4. Tránh biến design system thành một lớp bọc quá dày

Không cần tự viết lại mọi button, navigation bar hay dialog từ đầu. Ưu tiên component gốc hoặc component framework ổn định, áp dụng token và API chung ở mức đủ dùng. Nếu bọc quá nhiều lớp, ứng dụng dễ mất cập nhật từ hệ điều hành, khó hỗ trợ accessibility và tăng chi phí duy trì.

## 10. Cấu trúc tài liệu cho mỗi component

Một component nên có mô tả ngắn để cả người thiết kế, lập trình, QA và người viết nội dung cùng sử dụng được.

### Mẫu đặc tả

~~~text
Tên: SyncStatus
Mục đích: Cho biết trạng thái đồng bộ của một phiếu
Input:
  - status: LOCAL_SAVED | PENDING | SYNCING | SYNCED | FAILED
  - lastUpdatedAt: thời điểm tùy chọn
  - onRetry: hành động tùy chọn khi lỗi có thể thử lại
Visual:
  - màu và icon dựa trên semantic token
  - có chữ cho mọi trạng thái
  - cho phép xuống dòng khi phóng to chữ
Behavior:
  - không tự chuyển PENDING -> SYNCED nếu chưa có xác nhận
  - FAILED có thông điệp và nút thử lại khi phù hợp
Accessibility:
  - nhãn có đầy đủ ý nghĩa
  - thay đổi trạng thái cần được truyền đạt theo mức ưu tiên thích hợp
Platform:
  - tối ưu vị trí/nội dung theo Android và iOS
Tests:
  - mỗi trạng thái ở light/dark theme
  - chữ lớn, VoiceOver/TalkBack
  - offline, chuyển nền, mở lại ứng dụng
~~~

Các mục thông thường nên có thêm: **do/don't**, ví dụ màn hình đúng/sai, biến thể, nội dung mặc định, token dùng, giới hạn, người sở hữu và lịch sử thay đổi.

## 11. Accessibility là một phần của token và component

Các tính năng tiếp cận nên được thiết kế từ đầu, vì sửa lại sau khi có nhiều màn hình sẽ tốn kém.

### Kiểm tra theo từng lớp

| Lớp | Kiểm tra cần thực hiện |
|---|---|
| Màu | Tương phản văn bản và thành phần chính; nội dung không chỉ thể hiện qua màu |
| Typography | Chữ có khả năng scale; không bị cắt; nhãn/nội dung đọc được |
| Spacing/layout | Vùng chạm đủ lớn; khoảng cách giảm bấm nhầm; cho phép nội dung cuộn |
| Icon/ảnh | Có tên/diễn giải khi mang thông tin; ẩn khỏi trình đọc nếu chỉ trang trí |
| Component | Trạng thái disabled, selected, error, loading và focus được biểu đạt |
| Điều hướng | Thứ tự focus hợp lý; tiêu đề có cấu trúc; không tạo bẫy focus |
| Motion | Hạn chế hiệu ứng gây khó chịu; tôn trọng tùy chọn giảm chuyển động khi phù hợp |
| Hệ điều hành | Thử TalkBack trên Android, VoiceOver trên iOS, cỡ chữ lớn và các chế độ hiển thị liên quan |

**Ví dụ:** nút chỉ có icon hình máy ảnh cần nhãn “Chụp ảnh thiết bị” cho công nghệ hỗ trợ. Nếu icon chỉ trang trí cạnh chữ “Chụp ảnh”, không nên khiến trình đọc màn hình lặp thừa cùng ý nghĩa. Lựa chọn chi tiết phụ thuộc API accessibility của component và cây ngữ nghĩa thực tế.

### Trạng thái lỗi của biểu mẫu

Một lỗi nên xuất hiện **gần trường gây lỗi**, nêu nguyên nhân cụ thể và chỉ ra cách sửa. “Sai dữ liệu” quá chung; “Mã thiết bị phải gồm 8 ký tự” rõ hơn. Không dùng mỗi viền đỏ để biểu thị lỗi vì người dùng có thể không phân biệt được hoặc không thấy khi phóng to nội dung.

Đối với nghiệp vụ quan trọng, thông báo lỗi không nên biến mất quá nhanh khiến người dùng không đọc kịp.

## 12. Kiểm thử design system trên thiết bị thực

Đánh giá hệ thống cần đi qua **ảnh tĩnh**, **component chạy được** và **luồng nghiệp vụ hoàn chỉnh**.

### 12.1. Ma trận tối thiểu

| Tình huống | Điều cần quan sát |
|---|---|
| Light theme, dark theme | Màu chữ, icon, ranh giới, trạng thái và hình ảnh đều nhìn rõ |
| Thay cỡ chữ hệ thống | Form, button và card không bị cắt; nội dung quan trọng vẫn hiện |
| Điện thoại nhỏ và lớn | Layout không tràn ngang; vùng chạm thuận tiện |
| Tablet / chia cửa sổ khi hỗ trợ | Khoảng cách và bố cục thích ứng, không kéo giãn vô lý |
| Mở bàn phím | Trường đang nhập, lỗi và hành động có thể tiếp cận |
| TalkBack / VoiceOver | Nhãn, trạng thái, thứ tự đọc và hành động phù hợp |
| Giảm chuyển động | Animation không cản trở thao tác hoặc truyền thông tin thiết yếu |
| Mạng yếu/mất mạng | Có trạng thái local, pending, failed và đồng bộ rõ ràng |
| Từ chối/thu hồi quyền | Có thông điệp và hướng xử lý, component không rơi vào trạng thái vô nghĩa |
| Chuyển nền/khởi động lại | Dữ liệu và trạng thái thật được khôi phục; không hiển thị thành công giả |
| Nhiều ngôn ngữ nếu hỗ trợ | Chuỗi dài hơn, định dạng ngày/giờ, chữ có dấu và hướng bố cục được thử |

**Snapshot test** hoặc so sánh hình ảnh có thể phát hiện lỗi về màu/spacing, nhưng không thể thay thế kiểm thử bằng trình đọc màn hình và thao tác thật. **Unit test** hữu ích cho logic chọn token, trạng thái component; **UI test** xác nhận luồng khi lỗi và điều hướng; kiểm thử thủ công bằng thiết bị thực giúp kiểm tra khả năng cảm nhận và thao tác.

### 12.2. Định nghĩa tiêu chí chấp nhận

Ví dụ với **PrimaryButton**:

- Đúng màu và nội dung trên light/dark theme.
- Không cắt nhãn ở các mức chữ tăng đã chọn để thử.
- Hỗ trợ vùng chạm theo quy định nền tảng áp dụng.
- Không gửi nhiều thao tác lưu trùng khi người dùng bấm lặp trong lúc xử lý.
- Khi đang tải có thông báo; khi lỗi có cách khôi phục.
- Trình đọc màn hình nhận biết đúng nhãn và trạng thái.

Khi tiêu chí chấp nhận được ghi cùng đặc tả, việc chỉnh sửa component sẽ ít gây lỗi lan sang hàng chục màn hình.

## 13. Quản trị thay đổi và cộng tác giữa thiết kế – phát triển – QA

Design system chỉ có giá trị lâu dài nếu mọi thay đổi có đường đi rõ ràng.

### Quy trình đề xuất

1. **Phát hiện nhu cầu:** một nhóm cần trạng thái mới hoặc component hiện tại không đáp ứng.
2. **Kiểm tra tái sử dụng:** có thể mở rộng component hiện có hay thực sự cần component mới?
3. **Thống nhất thiết kế:** token, biến thể, hành vi, accessibility và khác biệt Android/iOS.
4. **Thử nghiệm prototype:** trên các màn hình và tình huống rủi ro cao, nhất là chữ lớn, quyền bị từ chối và offline.
5. **Triển khai/thử nghiệm:** bổ sung tài liệu, component, ví dụ sử dụng và kiểm tra tác động.
6. **Phát hành phiên bản:** thông báo thay đổi, kế hoạch chuyển đổi nếu API hoặc token cũ bị thay.
7. **Theo dõi phản hồi:** tìm trường hợp khó dùng, lỗi và mức độ sử dụng component.

### Ai chịu trách nhiệm?

| Vai trò | Trách nhiệm tiêu biểu |
|---|---|
| Product/UX | Bảo đảm quy tắc bám nhu cầu người dùng, nội dung và mục tiêu sản phẩm |
| UI designer | Duy trì token, trạng thái, hình thức và hướng dẫn dùng |
| Android/iOS engineer | Xây component đúng hành vi hệ điều hành, hiệu năng và khả năng tiếp cận |
| Cross-platform engineer nếu có | Ánh xạ token chung, kiểm tra plugin, UI và API native trên cả hai nền tảng |
| QA | Xây kịch bản kiểm thử biến thể, theme, thiết bị và vòng đời |
| Nhóm sản phẩm | Ghi nhận vấn đề và đề xuất thay đổi dựa trên dữ liệu sử dụng |

Có thể duy trì một **nguồn token được phiên bản hóa** và thư viện component cho mỗi nền tảng. Khi token thay đổi, cần biết màn hình nào đang dùng, phiên bản nào bị ảnh hưởng và có cần cập nhật hướng dẫn hay không.

### Phân biệt ba loại thay đổi

- **Bổ sung tương thích:** thêm token hoặc biến thể mà code cũ không phải sửa.
- **Sửa hành vi:** đổi trạng thái hoặc cách thông báo lỗi; cần đánh giá lại giao diện và test.
- **Phá tương thích:** xóa/đổi tên token hay API component; cần hướng dẫn migration.

Tránh đổi toàn bộ bảng màu, kiểu chữ hoặc tên token cùng lúc nếu không có kế hoạch đưa tất cả ứng dụng Android/iOS sang phiên bản mới.

## 14. Các lỗi thường gặp khi xây dựng design system

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ có tệp thiết kế, không có component code và quy tắc sử dụng | Mỗi màn hình hiện thực khác nhau | Xây tài liệu và component tương ứng cho các trường hợp ưu tiên |
| Dùng trực tiếp mã màu ở mọi màn hình | Đổi theme hoặc màu thương hiệu rất khó | Chuyển sang token ngữ nghĩa |
| Tên token dựa vào giá trị (ví dụ chữ-xanh) thay vì mục đích | Dark mode hoặc đổi brand làm tên mất nghĩa | Phân biệt primitive và semantic token |
| Giữ font size và chiều cao nút cố định | Chữ lớn bị cắt, giảm trợ năng | Dùng kiểu chữ thích ứng và layout co giãn |
| Mọi khoảng cách đều “16” | Nhóm nội dung không có thứ bậc | Xây spacing scale và quy tắc nhóm |
| Tạo component mới cho từng màn hình | Khó bảo trì, hành vi không thống nhất | Tái dùng component với variant và slot khi cần |
| Ép Android và iOS giống nhau từng pixel | Mất trải nghiệm quen thuộc của nền tảng | Chia sẻ vai trò và nguyên tắc, ánh xạ UI phù hợp OS |
| Chỉ thiết kế trạng thái thành công | Gặp lỗi quyền, mạng yếu sẽ thiếu cách xử lý | Tạo ma trận trạng thái đầy đủ ngay khi đặc tả |
| Truyền đạt lỗi hoặc tiến độ chỉ bằng màu | Người dùng có thể không hiểu | Kết hợp chữ, icon và ngữ nghĩa accessibility |
| Đặt loading thành success quá sớm | Người dùng tin dữ liệu đã lên server nhưng thực tế chưa | Tách local save, pending và server confirmed |
| Không kiểm thử dark theme/chữ lớn/reader | UI đẹp trong mockup nhưng khó dùng trên máy thật | Dùng ma trận kiểm thử và tiêu chí chấp nhận |
| Thay đổi token không version | Phá giao diện nhiều màn hình | Có owner, release note và quy trình migration |

## 15. Bài tập thực hành: tạo design system mini cho ứng dụng hiện trường

**Tình huống giả định:** Một nhóm xây ứng dụng quản lý bảo trì cho Android và iOS. Ba màn hình đầu tiên gồm **danh sách phiếu**, **tạo phiếu** và **chi tiết phiếu**. Nhân viên có thể mất mạng; lưu dữ liệu trên máy là thao tác chính, còn gửi dữ liệu đến máy chủ có thể diễn ra sau.

Yêu cầu:

- Hành động lưu phải dễ nhận biết và đủ vùng chạm.
- Phiếu có ba trạng thái: **chờ đồng bộ**, **đã đồng bộ**, **đồng bộ thất bại**.
- Giao diện có light/dark theme và hoạt động khi tăng cỡ chữ.
- Nhân viên có thể chụp ảnh bằng camera; nếu không cấp quyền, cần thông báo có ích.

### Nhiệm vụ

1. Đề xuất **6–8 token màu có tên theo vai trò**, ít nhất hai cặp màu nền–chữ.
2. Đề xuất **5 mức spacing** và mô tả vị trí dùng trong form tạo phiếu.
3. Đề xuất ít nhất **4 vai trò typography** và cách kiểm tra chữ dài.
4. Viết đặc tả **PrimaryButton** và **SyncStatus**, gồm input, variant/trạng thái, phản hồi và accessibility.
5. Vẽ sơ đồ trạng thái từ “Lưu trên máy” đến “Đã đồng bộ”, có nhánh lỗi. Chỉ rõ tại bước nào **không được** thông báo “Đã đồng bộ”.
6. Chọn phương pháp dùng chung design system cho Android/iOS (hai bộ component native hoặc framework đa nền tảng), nêu **hai chỗ vẫn cần kiểm tra riêng trên mỗi OS**.
7. Liệt kê năm kịch bản kiểm thử tối thiểu liên quan đến theme, cỡ chữ, quyền và offline.

### Gợi ý tự đối chiếu

<details>
<summary>Mở gợi ý sau khi tự làm bài</summary>

**Token:** có thể chọn surface, onSurface, actionPrimary, onActionPrimary, borderDefault, error, success, pending. Mỗi cặp phải kiểm tra tương phản ở light/dark theme; pending không được chỉ biểu thị bằng màu.

**Spacing:** ví dụ 4, 8, 12, 16, 24. Nhãn cách trường nhập 8; các trường cách nhau 16; nhóm ảnh cách nhóm thông tin 24. Đây là minh họa có thể điều chỉnh theo layout.

**Typography:** title, body, bodySmall, label. Kiểm thử tên thiết bị dài, lời cảnh báo dài, chữ phóng to và tiếng Việt có dấu.

**PrimaryButton:** nhãn “Lưu trên thiết bị”, loading/disabled/pressed, phản hồi khi đang lưu, vùng chạm và nhãn trợ năng. **SyncStatus:** PENDING/SYNCING/SYNCED/FAILED có chữ và icon, thời điểm nếu cần, hành động thử lại khi lỗi có thể khắc phục.

**Đồng bộ:** chỉ thông báo “Đã đồng bộ” sau khi server xác nhận. Lưu local thành công phải được mô tả là “Đã lưu trên thiết bị — chờ đồng bộ”; lỗi lưu cục bộ cũng không được coi là thành công.

**Android/iOS:** cùng token ngữ nghĩa và quy tắc component; kiểm tra cỡ chữ, safe area, hành vi quay lại, quyền camera, thông báo, bàn phím và trình đọc màn hình trên từng OS.

**Kiểm thử:** light/dark, cỡ chữ lớn, TalkBack/VoiceOver, từ chối camera, mất mạng khi lưu/đồng bộ và khôi phục sau khi đóng/mở ứng dụng đều là các lựa chọn hợp lý.

</details>

## 16. Danh sách kiểm tra trước khi đưa design system vào sản phẩm

- [ ] Các nguyên tắc được liên hệ với nhiệm vụ người dùng cụ thể.
- [ ] Có danh sách token màu ngữ nghĩa, cặp on-color và theme sáng/tối.
- [ ] Màu và trạng thái đáp ứng tiêu chí tương phản; không truyền ý nghĩa chỉ bằng màu.
- [ ] Typography có vai trò nhất quán, hỗ trợ scale và văn bản tiếng Việt.
- [ ] Spacing và radius có scale, có quy ước ai chịu trách nhiệm đặt khoảng cách.
- [ ] Vùng chạm, bàn phím và safe area được xử lý theo Android/iOS.
- [ ] Component có API, biến thể, ma trận trạng thái và hướng dẫn sử dụng.
- [ ] Form, trạng thái ngoại tuyến, quyền truy cập và các nhánh lỗi đã có pattern.
- [ ] Trợ năng được kiểm tra trên TalkBack/VoiceOver và kích thước chữ tăng.
- [ ] Có kiểm thử giao diện và hành vi trên máy thật cho cả Android/iOS.
- [ ] Quy trình thay đổi token/component có owner, phiên bản và migration khi cần.

**Ghi nhớ:** Một design system hiệu quả biến các quyết định lặp lại về **màu, chữ, khoảng cách và component** thành quy tắc có thể dùng lại và kiểm chứng. Với ứng dụng di động, nhất quán hình ảnh phải đi cùng **tính thích ứng với hệ điều hành, khả năng tiếp cận, phản hồi khi bị gián đoạn và thông tin trạng thái dữ liệu chính xác**. Thiết kế đẹp nhưng báo “đã đồng bộ” khi mới lưu local vẫn là trải nghiệm sai; design system phải giúp tránh chính những sai lệch như vậy.
