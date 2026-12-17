# Báo cáo dự án đa ngôn ngữ theo trang sai thị trường, lưu lượng và chuyển đổi từng locale

Website đa ngôn ngữ cần được đánh giá theo từng phiên bản ngôn ngữ và thị trường. Một trang tiếng Việt có thể hoạt động tốt với người đọc ở Việt Nam nhưng chưa phù hợp với người dùng tại một thị trường khác; một trang tiếng Anh cũng có thể nhận lượt truy cập từ nhiều quốc gia mà vẫn phục vụ đúng mục tiêu. Vì vậy, báo cáo dự án không nên chỉ cộng traffic toàn website. Cần xác định URL nào đang phục vụ sai locale, người dùng đến từ đâu, họ có thực hiện hành động mục tiêu hay không và tín hiệu kỹ thuật có giúp công cụ tìm kiếm hiểu đúng các phiên bản tương đương hay không.

Trong SEO_FUNDAMENTALS, việc tối ưu theo thị trường phải kết hợp nhu cầu tìm kiếm, chất lượng nội dung, khả năng crawl và index, liên kết, đo hiệu quả và chẩn đoán biến động. Báo cáo đa ngôn ngữ cần nối được ba lớp: **độ chính xác của trang theo locale**, **lưu lượng tìm kiếm theo trang và quốc gia**, và **chuyển đổi theo locale**. Các lớp này cần được đọc cùng nhau nhưng không gộp thành một chỉ số duy nhất.

## 1. Xác định cấu trúc locale và mục tiêu thị trường

### 1.1. Phân biệt ngôn ngữ, locale và thị trường

- **Ngôn ngữ** là ngôn ngữ nội dung, ví dụ tiếng Việt (`vi`) hoặc tiếng Anh (`en`).
- **Locale** là phiên bản nội dung gắn với ngôn ngữ và có thể thêm khu vực, ví dụ `en-US`, `en-GB` hoặc `fr-CA`.
- **Thị trường mục tiêu** là khu vực website muốn phục vụ về nhu cầu, sản phẩm/dịch vụ, giá, phương thức liên hệ, quy định và hoạt động kinh doanh.
- **Quốc gia người dùng** trong báo cáo phân tích là vị trí địa lý được hệ thống ước lượng cho người truy cập. Quốc gia này không tự động xác định locale phù hợp hoặc thị trường mà website cần nhắm đến.

Một trang tiếng Anh có thể phục vụ người dùng ở nhiều quốc gia. Nếu nội dung, sản phẩm và cách phục vụ giống nhau, không nhất thiết phải tạo một URL riêng cho từng quốc gia. Chỉ tạo phiên bản khu vực khi có khác biệt thực chất như tiền tệ, giá, điều kiện giao hàng, luật áp dụng, thông tin liên hệ, thuật ngữ hoặc nhu cầu tìm kiếm.

### 1.2. Lập bản đồ URL theo locale

Trước khi đo lường, lập danh sách các URL chuẩn và nhóm chúng theo locale. Ví dụ một website có thể dùng cấu trúc thư mục:

| Locale | URL mẫu | Thị trường / người đọc chính | Khác biệt nội dung cần có |
|---|---|---|---|
| `vi-VN` | `/vi-vn/dich-vu/` | Người dùng tại Việt Nam | Tiếng Việt, VND, thông tin liên hệ và điều kiện phục vụ tại Việt Nam |
| `en-US` | `/en-us/services/` | Người dùng tại Hoa Kỳ | Tiếng Anh Mỹ, USD, thông tin và điều kiện áp dụng tại Hoa Kỳ |
| `en-GB` | `/en-gb/services/` | Người dùng tại Vương quốc Anh | Tiếng Anh Anh, GBP, thông tin và điều kiện áp dụng tại Vương quốc Anh |
| `fr-CA` | `/fr-ca/services/` | Người dùng nói tiếng Pháp tại Canada | Tiếng Pháp, CAD, thông tin và điều kiện áp dụng tại Canada |

Đây chỉ là ví dụ. Website có thể dùng subdomain hoặc domain riêng cho từng locale. Điều quan trọng là mỗi URL phải có quy ước nhất quán, dễ nhận biết và được ghi trong bản đồ URL.

Mỗi dòng trong bản đồ nên có các trường:

- URL đang dùng và URL chuẩn dự kiến.
- Mã ngôn ngữ/locale và thị trường mục tiêu.
- Loại trang: trang chủ, dịch vụ, sản phẩm, bài viết, hồ sơ, liên hệ hoặc loại khác.
- URL tương đương ở các locale khác, nếu có.
- Trạng thái mong muốn: index, noindex, redirect hoặc removed.
- Thị trường, ngôn ngữ, tiền tệ, đơn vị, thông tin liên hệ và điều kiện phục vụ cần thể hiện.
- Chuyển đổi chính và sự kiện đo lường liên quan.

### 1.3. Chọn mô hình URL có thể quản lý

Các mô hình thường gặp:

| Mô hình | Ví dụ | Điểm cần quản lý |
|---|---|---|
| Subdirectory | `example.com/fr-ca/` | Dễ gom quản trị trên một domain; cần quy ước thư mục và sitemap rõ |
| Subdomain | `fr.example.com` | Có thể tách hạ tầng hoặc nhóm vận hành; cần theo dõi property và cấu hình riêng phù hợp |
| Country-code domain | `example.fr` | Tín hiệu quốc gia rõ hơn; cần quản trị domain, nội dung và liên kết riêng |

Không có một mô hình phù hợp cho mọi website. Chọn cấu trúc dựa trên khả năng vận hành, nhu cầu thị trường và khả năng duy trì nội dung. Tránh thay đổi cấu trúc URL chỉ vì muốn tăng số locale nếu chưa có kế hoạch bản địa hóa và đo lường tương ứng.

## 2. Xác định trang sai thị trường

“Sai thị trường” là một trạng thái cần có tiêu chí, không nên suy ra chỉ từ việc người truy cập đến từ một quốc gia khác với thị trường dự kiến. Một người ở Singapore đọc trang tiếng Anh toàn cầu có thể hoàn toàn phù hợp. Một người ở Hoa Kỳ vào trang `en-US` nhưng nhìn thấy giá bằng VND và điều kiện chỉ áp dụng tại Việt Nam có thể là trường hợp không phù hợp.

### 2.1. Các nhóm dấu hiệu sai locale

| Nhóm | Dấu hiệu cần kiểm tra | Ví dụ |
|---|---|---|
| Ngôn ngữ | Ngôn ngữ trang không phù hợp với locale được khai báo hoặc URL | URL `/fr-ca/` nhưng nội dung chính là tiếng Anh |
| Nội dung khu vực | Thông tin pháp lý, địa chỉ, dịch vụ hoặc điều kiện phục vụ thuộc thị trường khác | Trang `en-US` hiển thị điều kiện giao hàng chỉ áp dụng tại Việt Nam |
| Giá và đơn vị | Tiền tệ, thuế, đơn vị đo hoặc định dạng ngày không phù hợp | Trang nhắm đến Anh nhưng giá và thông tin thanh toán chỉ có VND |
| Liên kết phiên bản | `hreflang` trỏ nhầm URL, thiếu phiên bản tương đương hoặc mã locale sai | Trang tiếng Anh Mỹ khai báo alternate sang trang tiếng Anh Anh không tồn tại |
| Canonical | Canonical trỏ sang locale khác dù nội dung là phiên bản khu vực độc lập | Trang `fr-CA` canonical sang `en-US` |
| Kết quả tìm kiếm | Trang được hiển thị ở quốc gia/locale không phù hợp với mục tiêu và người dùng không tìm thấy thông tin cần thiết | Người dùng tại Canada nhấp vào trang chỉ phục vụ Hoa Kỳ |
| Chuyển đổi | Người dùng đến trang nhưng không thể hoàn thành hành động do điều kiện thị trường | Form không hỗ trợ quốc gia của người truy cập |

Một dấu hiệu đơn lẻ chưa đủ để kết luận. Hãy kết hợp URL, nội dung thực tế, thiết lập locale, `hreflang`, canonical, quốc gia trong GSC/GA4 và hành vi chuyển đổi. Ghi rõ tiêu chí phân loại để các kỳ báo cáo sau dùng cùng một cách hiểu.

### 2.2. Phân biệt traffic xuyên biên giới hợp lệ với sai thị trường

Không gắn nhãn sai thị trường chỉ vì quốc gia người dùng khác với thị trường chính. Trước khi phân loại, hỏi:

1. Trang có chủ đích phục vụ người dùng quốc tế hay chỉ một thị trường cụ thể?
2. Nội dung và điều kiện dịch vụ có đáp ứng nhu cầu của người dùng ở quốc gia đó không?
3. Người dùng có thể hoàn thành hành động mục tiêu từ quốc gia đó không?
4. Có locale phù hợp hơn và tương đương về nội dung để chuyển người dùng sang không?
5. Dữ liệu có đủ lớn và ổn định để nhận diện xu hướng không?

Ví dụ, một bài hướng dẫn kỹ thuật bằng tiếng Anh có thể phục vụ toàn cầu. Lượt truy cập từ 15 quốc gia không đồng nghĩa có 14 quốc gia sai thị trường. Ngược lại, một trang báo giá chỉ áp dụng tại Hoa Kỳ có tỷ lệ truy cập đáng kể từ Canada và không có thông tin về điều kiện phục vụ Canada là dấu hiệu cần xem xét nội dung và trải nghiệm.

### 2.3. Xây dựng quy tắc gắn nhãn

Đề xuất các nhãn báo cáo:

- `MATCH`: locale, nội dung và thị trường mục tiêu phù hợp.
- `CROSS_MARKET_VALID`: người dùng đến từ thị trường khác nhưng nội dung vẫn phục vụ đúng nhu cầu.
- `MISMATCH_CONTENT`: nội dung hoặc điều kiện trên trang không phù hợp với locale được khai báo.
- `MISMATCH_TECHNICAL`: cấu hình URL, canonical, `hreflang` hoặc chuyển hướng có thể khiến công cụ tìm kiếm/người dùng nhận sai phiên bản.
- `REVIEW`: chưa đủ bằng chứng hoặc cần nhóm thị trường/biên tập xác minh.

Gắn nhãn ở cấp URL hoặc URL-quốc gia theo quy tắc được thống nhất. Không dùng một nhãn cho toàn bộ website nếu chỉ một nhóm trang bị ảnh hưởng.

## 3. Kiểm tra tín hiệu kỹ thuật giữa các locale

### 3.1. `hreflang` và quan hệ giữa các phiên bản

`hreflang` giúp Google hiểu các phiên bản ngôn ngữ hoặc khu vực tương đương để có thể hiển thị phiên bản phù hợp hơn. Đây là tín hiệu, không phải lệnh buộc Google hiển thị một URL cụ thể cho mọi người dùng ở quốc gia tương ứng.

Ví dụ một trang dịch vụ có ba phiên bản tương đương:

```html
<link rel="alternate" hreflang="vi-VN" href="https://example.com/vi-vn/dich-vu/">
<link rel="alternate" hreflang="en-US" href="https://example.com/en-us/services/">
<link rel="alternate" hreflang="en-GB" href="https://example.com/en-gb/services/">
<link rel="alternate" hreflang="x-default" href="https://example.com/services/">
```

Trong triển khai thực tế, các URL tương đương cần khai báo cùng một cụm alternate và có liên kết hai chiều. Mỗi trang nên tự tham chiếu đến chính nó trong cụm. Chỉ đưa vào cụm những URL thực sự là phiên bản thay thế của cùng nội dung hoặc cùng mục đích trang; không khai báo một trang chủ thay thế cho tất cả trang chi tiết.

Checklist kiểm tra:

- Mã ngôn ngữ/khu vực hợp lệ theo định dạng được Google hỗ trợ.
- URL đích là URL tuyệt đối, truy cập được và trả mã `200`.
- Các trang có thể crawl và đủ điều kiện lập chỉ mục.
- Mỗi URL tự tham chiếu và các phiên bản liên kết qua lại.
- Không có URL sai locale, URL chuyển hướng hoặc URL lỗi trong cụm.
- Mỗi phiên bản có canonical phù hợp với chính URL chuẩn của phiên bản đó.
- `x-default` chỉ được dùng khi có trang mặc định phù hợp, chẳng hạn trang chọn ngôn ngữ hoặc phiên bản mặc định cho người chưa khớp locale.

Không dùng `hreflang` thay cho bản địa hóa. Nếu hai trang khác nội dung và mục đích đáng kể, việc khai báo chúng là alternate có thể gây nhầm lẫn.

### 3.2. Canonical và khả năng lập chỉ mục

Mỗi phiên bản locale độc lập thường cần canonical tự tham chiếu đến URL chuẩn của chính phiên bản đó. Ví dụ trang `en-GB` không nên canonical sang `en-US` nếu đây là hai phiên bản thực sự khác nhau về giá, điều kiện hoặc nội dung khu vực.

Kiểm tra cùng lúc:

- URL trả mã HTTP mong muốn và không có chuỗi chuyển hướng bất thường.
- Trang không bị `noindex` ngoài dự kiến.
- `robots.txt` không chặn Googlebot đọc nội dung hoặc chỉ thị cần thiết.
- Canonical khai báo và canonical Google chọn có hợp lý với phiên bản locale.
- Nội dung chính xuất hiện sau khi render và không phụ thuộc vào thao tác người dùng mới tải.
- Sitemap chứa URL chuẩn phù hợp và không trộn các URL chuyển hướng, noindex hoặc lỗi.

Nếu nhiều locale có nội dung gần như giống nhau, cần đánh giá chúng có khác biệt thực chất và phục vụ người dùng riêng hay không. Chỉ đổi ký hiệu tiền tệ hoặc thay tên quốc gia trong template mà không có nội dung, điều kiện hay giá trị địa phương có thể tạo ra nhiều trang ít hữu ích.

### 3.3. Chuyển hướng theo IP hoặc ngôn ngữ trình duyệt

Không tự động ép mọi người dùng sang một locale chỉ dựa trên IP hoặc ngôn ngữ trình duyệt. Tín hiệu vị trí có thể sai, người dùng có thể đang đi du lịch hoặc muốn đọc phiên bản khác. Nếu website gợi ý một locale, hãy cho phép người dùng chọn và lưu lựa chọn phù hợp. Các URL locale nên có thể truy cập trực tiếp và không bị chặn bởi một quy tắc chuyển hướng khiến bot không thể crawl phiên bản.

Nếu có chuyển hướng theo vị trí, kiểm tra:

- Người dùng có thể bỏ qua gợi ý và chọn locale khác không?
- Googlebot có thể truy cập các URL locale ổn định không?
- Chuyển hướng có tạo vòng lặp giữa các phiên bản không?
- Trang đích có thực sự tương ứng với nhu cầu và điều kiện phục vụ của người dùng không?
- Có giữ được URL sau khi người dùng chọn locale để họ chia sẻ hoặc quay lại không?

## 4. Thu thập dữ liệu lưu lượng theo trang và thị trường

### 4.1. Google Search Console

GSC giúp phân tích hiệu suất tìm kiếm theo trang, truy vấn, quốc gia, thiết bị và loại tìm kiếm trong phạm vi dữ liệu sẵn có. Với dự án đa ngôn ngữ:

1. Chọn đúng property chứa các URL hoặc domain cần theo dõi.
2. Chọn loại tìm kiếm nhất quán, ví dụ Web.
3. Lọc theo nhóm URL/locale bằng tiền tố đường dẫn hoặc danh sách trang phù hợp.
4. Xem clicks, impressions, CTR và vị trí trung bình theo trang.
5. Phân đoạn theo quốc gia để xem trang locale nào nhận hiển thị và lượt nhấp từ từng thị trường.
6. Xuất dữ liệu theo cùng khoảng thời gian và bộ lọc cho các kỳ so sánh.

GSC cho biết quốc gia của người tìm kiếm theo dữ liệu báo cáo; chỉ số này không phải trường “thị trường mục tiêu” của URL. Cần kết hợp bản đồ URL để xác định lượt truy cập có phù hợp với locale dự kiến không.

### 4.2. Google Analytics 4

GA4 giúp xem hành vi sau khi người dùng vào website. Để báo cáo theo locale, có thể dùng một trong các cách sau:

- Nhóm Landing page theo tiền tố URL, ví dụ `/vi-vn/`, `/en-us/` hoặc `/fr-ca/`.
- Dùng dimension tùy chỉnh `locale` nếu website gửi giá trị locale nhất quán trong event hoặc user-scoped/event-scoped data phù hợp.
- Kết hợp Landing page + query string với Country, Session source/medium và key events.
- Tạo exploration hoặc báo cáo so sánh từng locale với các bộ lọc được lưu lại.

Không suy ra locale chỉ từ ngôn ngữ trình duyệt hoặc quốc gia của người dùng nếu URL và cấu hình trang đã cung cấp locale chính xác. Hãy dùng một trường locale có quy ước rõ ràng, đồng thời kiểm tra event có gửi đúng giá trị khi người dùng đổi ngôn ngữ trong phiên.

### 4.3. Ghép dữ liệu giữa GSC và GA4

GSC và GA4 không dùng cùng cách ghi nhận. GSC ghi nhận tương tác trên kết quả tìm kiếm; GA4 ghi nhận phiên và sự kiện trên website. Số clicks và sessions không nhất thiết bằng nhau do consent, trình chặn theo dõi, múi giờ, attribution, độ trễ và định nghĩa phiên.

Khi đối chiếu, dùng các khóa gần tương đương:

- URL chuẩn hoặc nhóm Landing page để nhận diện trang.
- Ngày hoặc khoảng thời gian tương đương, có xét múi giờ và độ trễ.
- Quốc gia ở GSC và GA4 để phân tích xu hướng theo thị trường, hiểu rằng cách xác định vị trí có thể khác nhau.
- Locale từ bản đồ URL hoặc dimension tùy chỉnh để nhóm phiên bản.

Không cộng trực tiếp clicks GSC với sessions GA4. Có thể trình bày chúng trong cùng báo cáo như hai bước của hành trình, nhưng ghi rõ nguồn và định nghĩa riêng.

## 5. Xây dựng bộ chỉ số theo locale

### 5.1. Chỉ số kỹ thuật và lập chỉ mục

| Chỉ số | Cách định nghĩa | Cách dùng |
|---|---|---|
| Số URL chuẩn mục tiêu | Số URL trong bản đồ locale được xác định cần index | Làm mẫu số quản trị |
| Số URL đã index | Số URL mục tiêu được xác nhận đã lập chỉ mục | Đánh giá độ bao phủ |
| Tỷ lệ bao phủ index | URL mục tiêu đã index / tổng URL mục tiêu đủ điều kiện × 100% | So sánh theo locale và kỳ |
| Tỷ lệ URL có canonical đúng | URL được kiểm tra có canonical khớp URL chuẩn dự kiến / tổng URL đã kiểm tra × 100% | Phát hiện lỗi chuẩn hóa |
| Tỷ lệ cụm hreflang hợp lệ | Số cụm được kiểm tra đạt các điều kiện đã định nghĩa / tổng cụm được kiểm tra × 100% | Theo dõi lỗi alternate |
| URL lỗi kỹ thuật | Số URL có lỗi crawl, response, noindex ngoài dự kiến hoặc alternate sai | Xác định khu vực cần xử lý |

Các tỷ lệ canonical và hreflang là KPI kiểm soát nội bộ; phải ghi rõ cách lấy mẫu và tiêu chí đạt. Chúng không phải chỉ số xếp hạng do Google công bố.

### 5.2. Chỉ số lưu lượng tìm kiếm

- **Impressions:** số lần kết quả của website được hiển thị trong phạm vi báo cáo.
- **Clicks:** số lượt nhấp từ kết quả tìm kiếm.
- **CTR:** clicks chia impressions, nhân 100%.
- **Average position:** vị trí trung bình theo định nghĩa của báo cáo GSC; cần đọc cùng truy vấn và phân đoạn, không diễn giải như một thứ hạng cố định của trang.
- **Organic sessions:** phiên từ nguồn tìm kiếm tự nhiên theo định nghĩa GA4 và bộ lọc đã chọn.
- **Landing page sessions:** số phiên bắt đầu từ từng URL hoặc nhóm URL locale.

### 5.3. Chỉ số chuyển đổi

Chọn chuyển đổi phù hợp với mục tiêu ở từng locale, ví dụ gửi form tư vấn, đặt lịch, đăng ký, gọi điện hoặc hoàn thành đơn hàng. Không phải locale nào cũng có cùng loại chuyển đổi nếu sản phẩm/dịch vụ không được cung cấp tại mọi thị trường.

Nếu dùng sessions làm mẫu số:

\[
\text{Conversion rate} = \frac{\text{Sessions có chuyển đổi}}{\text{Tổng sessions trong phạm vi}} \times 100\%
\]

Có thể bổ sung:

- Số chuyển đổi tuyệt đối theo locale.
- Tỷ lệ chuyển đổi theo landing page.
- Tỷ lệ hoàn thành biểu mẫu hoặc thanh toán.
- Giá trị chuyển đổi hoặc doanh thu nếu tracking và mô hình kinh doanh hỗ trợ.
- Số lead hợp lệ sau khi loại spam, gửi trùng hoặc yêu cầu ngoài phạm vi thị trường.

Định nghĩa key event, mẫu số và attribution phải nhất quán giữa các kỳ. Nếu một locale không cung cấp dịch vụ, không so sánh conversion rate của nó như thể mục tiêu giống locale đang kinh doanh.

### 5.4. Chỉ số trang sai thị trường

Có thể thiết lập KPI nội bộ:

\[
\text{Tỷ lệ clicks sai thị trường} = \frac{\text{Clicks được phân loại mismatch}}{\text{Tổng clicks trong phạm vi phân tích}} \times 100\%
\]

Hoặc theo impressions:

\[
\text{Tỷ lệ impressions sai thị trường} = \frac{\text{Impressions mismatch}}{\text{Tổng impressions trong phạm vi}} \times 100\%
\]

Đây là chỉ số do dự án định nghĩa, không phải metric có sẵn của GSC. Để tính chính xác, cần có quy tắc gắn nhãn URL-quốc gia hoặc một bảng đối chiếu được kiểm tra thủ công. Nếu chỉ có dữ liệu tổng hợp và không xác định được mismatch đáng tin cậy, báo cáo số trường hợp cần review thay vì tạo ra một tỷ lệ giả chính xác.

## 6. Phân tích chuyển đổi theo locale và quốc gia

Một locale có thể nhận nhiều traffic nhưng ít chuyển đổi vì nội dung không đáp ứng điều kiện thị trường, form không hỗ trợ quốc gia, giá không phù hợp hoặc thông điệp không đúng nhu cầu. Cũng có thể traffic đến từ người dùng đang nghiên cứu nhưng chưa có ý định liên hệ. Cần phân tích cả số lượng và tỷ lệ.

### 6.1. Bảng phân tích theo locale

| Locale | Thị trường mục tiêu | Organic sessions | Sessions có chuyển đổi | Conversion rate | Nhận định ban đầu |
|---|---|---:|---:|---:|---|
| `vi-VN` | Việt Nam | 1.200 | 72 | 6,0% | Phù hợp với mục tiêu nội địa |
| `en-US` | Hoa Kỳ | 900 | 27 | 3,0% | Cần xem landing page và truy vấn tạo phiên |
| `en-GB` | Vương quốc Anh | 500 | 10 | 2,0% | Kiểm tra thông tin giá và điều kiện phục vụ |
| `fr-CA` | Canada | 300 | 3 | 1,0% | Rà soát bản địa hóa, form và chất lượng traffic |

Các con số chỉ minh họa. Không kết luận `fr-CA` kém hiệu quả chỉ từ conversion rate thấp nếu số phiên ít, thời gian đo ngắn hoặc giá trị chuyển đổi khác. Xem số tuyệt đối, khoảng thời gian, chất lượng lead và mục tiêu thị trường.

### 6.2. Bảng phân tích theo quốc gia người dùng

Với mỗi locale, xem traffic theo quốc gia để trả lời:

- Người dùng từ thị trường mục tiêu có tìm thấy đúng phiên bản không?
- Người dùng từ thị trường khác có đang vào URL không phù hợp nhưng có nhu cầu hợp lệ không?
- Có quốc gia nào tạo nhiều impressions nhưng CTR thấp hoặc không thể chuyển đổi do điều kiện phục vụ không?
- Có trang locale nào nhận phần lớn traffic từ quốc gia không nằm trong mục tiêu mà vẫn tạo chuyển đổi hợp lệ không?

Ví dụ, trang `en-US` nhận traffic từ Canada không nhất thiết là lỗi. Nếu dịch vụ hỗ trợ cả hai nước, có thể đó là traffic hợp lệ; nếu không, cần xem trang có nêu rõ phạm vi phục vụ và điều hướng đến thông tin phù hợp không.

### 6.3. Đọc funnel từ tìm kiếm đến chuyển đổi

Phân tích theo chuỗi:

1. **Impressions:** URL locale có được hiển thị ở quốc gia và truy vấn phù hợp không?
2. **Clicks:** tiêu đề và mô tả có truyền đạt đúng nội dung, ngôn ngữ và lợi ích không?
3. **Landing page:** nội dung, giá, đơn vị, liên hệ và điều kiện có phù hợp với người dùng không?
4. **Engagement / hành động:** người dùng có xem nội dung quan trọng, mở form hoặc thực hiện bước tiếp theo không?
5. **Conversion:** hành động có hoàn tất và được ghi nhận đúng không?
6. **Lead quality:** yêu cầu có đến từ thị trường mà website có thể phục vụ và có phù hợp mục tiêu kinh doanh không?

Khi một bước giảm, khoanh vùng bước đó trước. Ví dụ, clicks ổn định nhưng sessions GA4 thấp có thể liên quan đến consent hoặc tracking. Sessions ổn định nhưng conversions thấp có thể liên quan đến form, offer hoặc điều kiện thị trường. Không quy mọi chênh lệch giữa hai hệ thống cho SEO.

## 7. Ví dụ phát hiện và xử lý trang sai thị trường

Giả sử website có hai locale `en-US` và `en-GB`. Trong kỳ 28 ngày, trang `/en-us/services/` nhận nhiều impressions và clicks từ Vương quốc Anh. Một phần người dùng không thể hoàn thành form vì form chỉ chấp nhận mã ZIP của Hoa Kỳ.

Quy trình phân tích:

1. Trong GSC, lọc URL `/en-us/services/`, xem clicks và impressions theo quốc gia. Xác nhận tỷ trọng traffic từ UK trong nhiều tuần, không chỉ một vài ngày.
2. Trong GA4, lọc landing page tương ứng và country=United Kingdom; xem sessions, form start, form submit và lead hợp lệ.
3. Kiểm tra nội dung trang: giá USD, thông tin phục vụ Hoa Kỳ, form ZIP và điều kiện dịch vụ.
4. Kiểm tra cụm `hreflang`: URL `en-US` và `en-GB` có liên kết hai chiều, tự tham chiếu và canonical đúng không?
5. Xác định dịch vụ có phục vụ UK không. Nếu có, sửa trải nghiệm locale `en-GB` và các liên kết dẫn đến nó. Nếu không, nêu rõ phạm vi phục vụ để người dùng không kỳ vọng sai.
6. Kiểm tra lại URL, form, canonical, `hreflang`, sitemap và tracking sau khi sửa.
7. So sánh dữ liệu sau một khoảng thời gian đủ để Google crawl lại và dữ liệu GA4 hoàn thiện.

Không tự động chuyển hướng tất cả IP tại UK sang `en-GB` nếu người dùng có thể muốn xem `en-US` hoặc trang không có phiên bản UK tương đương. Chọn cách xử lý dựa trên mục tiêu phục vụ, nội dung và quyền lựa chọn của người dùng.

## 8. Mẫu báo cáo dự án đa ngôn ngữ

Mẫu báo cáo nên có phần tổng quan và các bảng chi tiết có thể lọc theo locale, URL và quốc gia.

### 8.1. Thông tin kỳ báo cáo

```text
Tên dự án / website:
Mục tiêu thị trường:
Các locale đang vận hành:
Kỳ báo cáo:
Kỳ đối chiếu:
Ngày trích xuất dữ liệu:
Múi giờ:
GSC property / search type / filters:
GA4 property / conversion definitions:
Thay đổi đã triển khai trong kỳ:
Giới hạn dữ liệu:
```

### 8.2. Bảng tổng quan theo locale

| Locale | URL mục tiêu | URL đã index | Index coverage | Impressions | Clicks | CTR | Organic sessions | Conversions | Conversion rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `vi-VN` |  |  |  |  |  |  |  |  |  |
| `en-US` |  |  |  |  |  |  |  |  |  |
| `en-GB` |  |  |  |  |  |  |  |  |  |
| `fr-CA` |  |  |  |  |  |  |  |  |  |

### 8.3. Bảng trang sai thị trường

| URL | Locale khai báo | Quốc gia người dùng | Dấu hiệu mismatch | Ảnh hưởng | Nhãn | Hành động |
|---|---|---|---|---|---|---|
|  |  |  |  | Impressions / clicks / sessions / conversions |  |  |

### 8.4. Bảng lỗi kỹ thuật theo locale

| Locale | URL/cụm URL | Lỗi | Bằng chứng | Mức độ ảnh hưởng | Người phụ trách | Trạng thái |
|---|---|---|---|---|---|---|
|  |  | Hreflang / canonical / noindex / crawl / sitemap / redirect |  |  |  |  |

### 8.5. Kết luận và hành động

```text
Kết quả nổi bật theo locale:
Trang/nhóm trang sai thị trường đã xác nhận:
Trang/nhóm trang cần review thêm:
Thay đổi kỹ thuật cần xử lý:
Thay đổi nội dung/bản địa hóa cần xử lý:
Tác động đến chuyển đổi và chất lượng lead:
Giả thuyết chưa được xác minh:
Hành động ưu tiên:
Người phụ trách và hạn hoàn thành:
Ngày đánh giá lại:
```

## 9. So sánh trước và sau khi tối ưu

Khi đánh giá một lần sửa locale, chọn kỳ trước và sau có độ dài tương đương, giữ cùng danh sách URL hoặc ghi lại các URL được thêm/bỏ. Nếu URL thay đổi, lập bảng ánh xạ URL cũ sang URL mới để dữ liệu không bị tách.

Với chỉ số đếm như clicks, impressions hoặc conversions:

\[
\text{Thay đổi tương đối} = \frac{\text{Sau} - \text{Trước}}{\text{Trước}} \times 100\%
\]

Với CTR, index coverage và conversion rate, báo cáo cả chênh lệch điểm phần trăm và thay đổi tương đối khi mẫu số trước khác 0. Nếu kỳ trước bằng 0, báo cáo mức tăng tuyệt đối thay vì chia cho 0.

Ví dụ, một locale có 400 clicks trước tối ưu và 520 clicks sau tối ưu: tăng 120 clicks, tương đương 30%. Nếu conversion rate từ 2% lên 3%, đó là tăng 1 điểm phần trăm và tăng tương đối 50%.

Khi so sánh, ghi rõ các yếu tố có thể gây nhiễu:

- Nhu cầu tìm kiếm và tính mùa vụ ở từng quốc gia.
- Thay đổi ngân sách quảng cáo hoặc chiến dịch truyền thông.
- Thay đổi giá, sản phẩm, điều kiện phục vụ hoặc tồn kho.
- Nội dung mới, nội dung bị gỡ hoặc thay đổi đáng kể trên website.
- Thay đổi tracking, consent, attribution hoặc định nghĩa key event.
- Độ trễ crawl, lập chỉ mục và cập nhật báo cáo.

Nếu có thể, triển khai theo nhóm trang hoặc từng locale theo giai đoạn để dễ quan sát tác động. Tuy nhiên, không trì hoãn sửa lỗi quyền riêng tư, thông tin sai hoặc trải nghiệm gây hại chỉ để giữ nhóm đối chứng.

## 10. Quy trình xử lý khi phát hiện mismatch

1. **Ghi nhận:** lưu URL, locale khai báo, quốc gia, truy vấn hoặc nguồn traffic, thời gian và dấu hiệu phát hiện.
2. **Xác minh:** mở URL như người dùng, kiểm tra nội dung, giá, đơn vị, form, liên hệ và điều kiện phục vụ.
3. **Kiểm tra kỹ thuật:** xem HTTP, canonical, `hreflang`, robots, sitemap, redirect và URL Inspection.
4. **Đánh giá nhu cầu:** xác nhận người dùng từ thị trường đó có nhu cầu hợp lệ và website có thể phục vụ hay không.
5. **Chọn hành động:** sửa nội dung, sửa alternate, tạo locale khi có cơ sở, điều chỉnh liên kết, làm rõ phạm vi phục vụ hoặc giữ nguyên nếu traffic xuyên thị trường là hợp lệ.
6. **Kiểm thử:** xác nhận các URL liên quan trả đúng mã, hiển thị đúng locale, liên kết qua lại và ghi nhận conversion event đúng.
7. **Theo dõi:** so sánh traffic và chuyển đổi theo locale/quốc gia, kiểm tra lại lead quality và ghi nhận mọi giới hạn dữ liệu.

Không tạo locale mới chỉ để chuyển hướng traffic của một quốc gia nếu không có nội dung và khả năng phục vụ riêng. Một phiên bản khu vực cần có giá trị thực cho người dùng và được duy trì lâu dài.

## 11. Lỗi thường gặp khi lập báo cáo đa ngôn ngữ

- **Coi quốc gia truy cập là locale:** vị trí người dùng và phiên bản nội dung là hai thuộc tính khác nhau. Cần đối chiếu cả hai.
- **Coi mọi traffic ngoài thị trường là sai:** nội dung toàn cầu có thể phục vụ nhiều quốc gia. Chỉ gắn mismatch khi có tiêu chí cụ thể.
- **Cộng clicks GSC với sessions GA4:** hai hệ thống đo các bước khác nhau và không có cùng cách ghi nhận.
- **Gộp tất cả locale:** tăng trưởng ở một locale có thể che lấp lỗi index hoặc conversion ở locale khác.
- **So sánh kỳ không đồng nhất:** bộ lọc quốc gia, URL, loại tìm kiếm hoặc định nghĩa conversion thay đổi giữa các kỳ.
- **Chỉ kiểm tra mã `hreflang`:** không xác minh URL đích, liên kết hai chiều, khả năng index và canonical.
- **Canonical mọi locale về một trang:** có thể làm mất tín hiệu về phiên bản khu vực thực sự độc lập.
- **Chuyển hướng cưỡng bức theo IP:** có thể đưa người dùng và bot đến phiên bản không mong muốn hoặc không thể truy cập trực tiếp.
- **Tạo locale mỏng:** chỉ đổi tiền tệ hoặc tên quốc gia nhưng không cung cấp giá trị và thông tin thực sự phù hợp.
- **Đọc conversion rate khi mẫu quá nhỏ:** vài chuyển đổi có thể làm tỷ lệ dao động mạnh. Luôn trình bày số tuyệt đối và quy mô mẫu.
- **Không xác minh tracking theo locale:** sự kiện có thể thiếu hoặc gắn nhầm locale khi người dùng đổi ngôn ngữ trong phiên.

## 12. Checklist nghiệm thu báo cáo

Trước khi gửi báo cáo, xác nhận:

- [ ] Đã có bản đồ URL chuẩn và locale mục tiêu.
- [ ] Đã định nghĩa rõ thế nào là `MATCH`, `CROSS_MARKET_VALID`, `MISMATCH` và `REVIEW`.
- [ ] Đã kiểm tra `hreflang` hai chiều, self-reference và URL đích.
- [ ] Đã xác minh canonical, HTTP, robots, sitemap và trạng thái index của các URL quan trọng.
- [ ] Đã lọc GSC theo cùng property, loại tìm kiếm, khoảng ngày và nhóm URL.
- [ ] Đã nhóm GA4 theo locale đáng tin cậy và kiểm tra sự kiện chuyển đổi.
- [ ] Đã phân tích quốc gia người dùng tách biệt với locale của trang.
- [ ] Đã báo cáo clicks, impressions, CTR, sessions, conversions và conversion rate theo định nghĩa nhất quán.
- [ ] Đã xem số tuyệt đối cùng tỷ lệ và ghi giới hạn của mẫu dữ liệu.
- [ ] Đã liệt kê trang mismatch, bằng chứng, mức độ ảnh hưởng và người phụ trách.
- [ ] Đã ghi yếu tố gây nhiễu, thay đổi triển khai và kỳ đánh giá tiếp theo.

## 13. Nguồn tham khảo chính thức

- [Google Search Central: Quản lý các phiên bản ngôn ngữ và khu vực](https://developers.google.com/search/docs/specialty/international/localized-versions) — cách khai báo phiên bản ngôn ngữ/khu vực và sử dụng `hreflang`.
- [Google Search Central: Canonical URL](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) — cách chọn và khai báo URL chuẩn.
- [Google Search Central: Robots meta tag và X-Robots-Tag](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag) — kiểm soát việc lập chỉ mục và khả năng đọc chỉ thị.
- [Search Console Help: Báo cáo hiệu suất kết quả tìm kiếm](https://support.google.com/webmasters/answer/7576553?hl=vi) — phân tích clicks, impressions, CTR, quốc gia, thiết bị và trang.
- [Google Analytics: Báo cáo thu nạp lưu lượng truy cập](https://support.google.com/analytics/answer/12923437?hl=vi) — phân tích nguồn truy cập và kênh trong GA4.
- [Google Analytics: Sự kiện chính (key events)](https://support.google.com/analytics/answer/13128484?hl=vi) — đánh dấu các sự kiện quan trọng để đo chuyển đổi.

Giao diện và tên báo cáo có thể thay đổi theo phiên bản sản phẩm. Khi triển khai, đối chiếu tài liệu chính thức hiện hành, bản đồ URL thực tế và cấu hình đo lường đã được website phê duyệt.
