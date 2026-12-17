# Phân đoạn hiệu quả theo truy vấn, trang, quốc gia và thiết bị

Báo cáo Hiệu suất (Performance) trong Google Search Console cho biết website xuất hiện và nhận lượt nhấp như thế nào trên Google Search. Tổng số lượt nhấp hoặc lượt hiển thị giúp theo dõi xu hướng chung, nhưng thường chưa đủ để giải thích điều gì đang xảy ra. Một nhóm truy vấn có thể tăng trong khi nhóm khác giảm; một trang có thể mất hiển thị dù các trang còn lại ổn định; một thị trường có thể tăng trưởng trong khi thị trường khác suy yếu; và hiệu quả trên thiết bị di động có thể khác máy tính.

Phân đoạn dữ liệu giúp tách các nhóm này để tìm ra vị trí biến động, xác định giả thuyết và chọn hành động SEO phù hợp. Bốn chiều chính của bài học là:

- **Truy vấn (Query):** người dùng tìm kiếm điều gì và website xuất hiện cho nhu cầu nào.
- **Trang (Page):** URL nào nhận lượt hiển thị và lượt nhấp từ kết quả tìm kiếm.
- **Quốc gia (Country):** hiệu suất khác nhau ra sao giữa các thị trường tìm kiếm.
- **Thiết bị (Device):** hiệu suất trên mobile, desktop và tablet có khác biệt không.

Bài học thuộc chương **Search Console** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn đọc các chỉ số, phân đoạn theo từng chiều, kết hợp nhiều bộ lọc, so sánh thời gian, hiểu giới hạn dữ liệu, chẩn đoán biến động và chuyển phát hiện thành kế hoạch tối ưu.

## 1. Vai trò của Performance report

Performance report trong Search Console giúp theo dõi cách website xuất hiện trên Google Search và cách người dùng tương tác với kết quả. Báo cáo cung cấp các chỉ số về clicks, impressions, CTR và average position; có thể nhóm dữ liệu theo query, page, country, device, search appearance và date.

Báo cáo này trả lời những câu hỏi như:

- Người dùng tìm kiếm bằng những truy vấn nào để thấy website?
- Trang nào nhận nhiều hoặc ít lượt nhấp?
- Quốc gia nào đang đóng góp lượt hiển thị và lượt nhấp?
- Mobile, desktop và tablet có hiệu suất khác nhau không?
- Nhóm truy vấn hoặc trang nào thay đổi mạnh so với kỳ trước?
- Có cơ hội cải thiện CTR hoặc nội dung nào cần kiểm tra thêm?

Báo cáo phản ánh hoạt động tìm kiếm tự nhiên trên Google theo cách đo lường của Search Console. Nó không thay thế analytics về phiên truy cập, hành vi sau khi vào website hoặc chuyển đổi kinh doanh.

Tài liệu chính thức: [Performance report – Overview and basic setup](https://support.google.com/webmasters/answer/7576553).

## 2. Hiểu các chỉ số trước khi phân đoạn

Cần hiểu đúng từng chỉ số vì cùng một thay đổi có thể mang ý nghĩa khác nhau tùy clicks, impressions, CTR và position.

### Clicks

Số lần người dùng nhấp vào kết quả dẫn đến website từ Google Search theo cách tính của Search Console.

Clicks phản ánh lượt truy cập bắt đầu từ kết quả tìm kiếm, không phải tổng sessions trong GA4. Một click không nhất thiết tương ứng một session được analytics ghi nhận.

### Impressions

Số lần kết quả của website được hiển thị trên Google Search theo quy tắc tính impression của loại kết quả tương ứng.

Impressions có thể tăng dù clicks không tăng nếu website xuất hiện nhiều hơn nhưng chưa thu hút được lượt nhấp.

### CTR

Tỷ lệ nhấp:

~~~text
CTR = Clicks / Impressions × 100%
~~~

Ví dụ:

- 1.000 impressions.
- 50 clicks.

~~~text
CTR = 50 / 1.000 × 100% = 5%
~~~

CTR chịu ảnh hưởng bởi vị trí, loại truy vấn, tiêu đề, snippet, thương hiệu, thiết bị và các thành phần khác trên trang kết quả tìm kiếm. Không nên đánh giá CTR mà bỏ qua ngữ cảnh.

### Average position

Vị trí trung bình của kết quả cao nhất từ website trong các lần hiển thị được tính theo quy tắc của Google.

Đây không phải thứ hạng cố định của một từ khóa. Vị trí thay đổi theo truy vấn, thời gian, vị trí địa lý, thiết bị, lịch sử và ngữ cảnh tìm kiếm.

Trong biểu đồ, position được tổng hợp ở cấp property. Trong bảng Pages, position được tính cho URL cụ thể. Do đó, không nên so sánh hai con số nếu chưa hiểu cách tổng hợp.

### Không đọc một chỉ số riêng lẻ

Ví dụ:

| Tình huống | Diễn giải ban đầu |
|---|---|
| Impressions tăng, clicks tăng | Khả năng hiển thị và lượt truy cập cùng tăng |
| Impressions tăng, clicks không tăng | Có thể CTR giảm hoặc nhóm truy vấn mới chưa phù hợp |
| Impressions ổn định, clicks giảm | Kiểm tra CTR, position, snippet và thành phần SERP |
| Impressions giảm, position ổn định | Có thể nhu cầu tìm kiếm hoặc phạm vi truy vấn thay đổi |
| Position tốt hơn, clicks giảm | Kiểm tra lượng tìm kiếm, CTR và cơ cấu truy vấn |
| CTR tăng, clicks giảm | Có thể impressions giảm mạnh hơn mức tăng CTR |

Đây là giả thuyết ban đầu. Cần phân đoạn sâu hơn trước khi kết luận.

## 3. Phân đoạn theo truy vấn (Query)

Query là cụm từ người dùng tìm kiếm khiến website xuất hiện trên Google Search.

Đây là chiều quan trọng để hiểu nhu cầu tìm kiếm, mức độ phù hợp của nội dung và cơ hội mở rộng từ khóa.

### Những câu hỏi cần trả lời

- Website đang nhận hiển thị cho những truy vấn nào?
- Truy vấn có đúng chủ đề và mục tiêu kinh doanh không?
- Có truy vấn mới xuất hiện không?
- Nhóm truy vấn nào đang tăng hoặc giảm?
- Truy vấn nào có impressions cao nhưng CTR thấp?
- Có truy vấn thương hiệu và phi thương hiệu khác nhau không?
- Một truy vấn có nhiều trang của website cùng xuất hiện không?

### Phân loại truy vấn theo ý định

Có thể xây taxonomy nội bộ:

| Nhóm ý định | Mục đích tìm kiếm | Ví dụ minh họa |
|---|---|---|
| Informational | Tìm hiểu kiến thức | cách chọn máy pha cà phê |
| Navigational | Tìm thương hiệu hoặc website cụ thể | thương hiệu ABC |
| Commercial investigation | So sánh trước khi mua | máy pha cà phê gia đình tốt |
| Transactional | Có ý định thực hiện giao dịch | mua máy pha cà phê ABC |
| Local | Tìm sản phẩm hoặc dịch vụ tại khu vực | sửa máy pha cà phê gần đây |

Một truy vấn có thể mang nhiều sắc thái ý định. Taxonomy này là cách phân tích nội bộ, không phải nhãn ý định được Search Console cung cấp sẵn.

### Phân nhóm truy vấn theo chủ đề

Ví dụ website bán thiết bị pha cà phê có thể nhóm:

- Máy pha cà phê gia đình.
- Máy pha cà phê văn phòng.
- Máy xay cà phê.
- Cách vệ sinh và bảo trì.
- So sánh thương hiệu.
- Giá và chi phí.
- Sửa chữa và phụ kiện.

Có thể dùng query filters hoặc regex để lọc nhiều biến thể truy vấn có cùng mẫu.

### Truy vấn có impressions cao nhưng CTR thấp

Đây là nhóm đáng kiểm tra vì website đã có khả năng xuất hiện nhưng người dùng chưa nhấp tương xứng.

Cần kiểm tra:

- Vị trí trung bình của nhóm truy vấn.
- Trang đang được hiển thị.
- Tiêu đề và snippet.
- Search appearance.
- Đối thủ và loại kết quả cạnh tranh.
- Thiết bị và quốc gia.
- Ý định truy vấn có khớp nội dung không.

Không áp dụng một ngưỡng CTR chung cho mọi truy vấn. CTR phụ thuộc mạnh vào vị trí, loại truy vấn, SERP và ngành.

### Truy vấn mới và truy vấn bất thường

Truy vấn mới có thể cho thấy nhu cầu mới hoặc nội dung đang mở rộng phạm vi hiển thị.

Truy vấn không liên quan, đặc biệt các từ khóa bất thường về dược phẩm, cờ bạc hoặc nội dung người lớn, có thể là tín hiệu cần kiểm tra bảo mật. Tuy nhiên, một truy vấn lạ đơn lẻ chưa đủ để kết luận website bị hack. Hãy kiểm tra thêm nội dung, URL, redirect và Search Console Security Issues.

## 4. Phân đoạn theo trang (Page)

Chiều Page cho biết URL nào được ghi nhận hiệu suất từ kết quả tìm kiếm.

Nó giúp chuyển từ câu hỏi “người dùng tìm gì?” sang “website đang trả lời nhu cầu đó bằng trang nào?”.

### Các câu hỏi cần phân tích

- Trang nào nhận nhiều clicks nhất?
- Trang nào có impressions cao nhưng CTR thấp?
- Trang nào mất impressions hoặc clicks?
- Trang mới có bắt đầu nhận hiển thị không?
- Trang nào nhận truy vấn không đúng mục tiêu?
- Một nhóm trang có cùng template đang giảm không?
- Một truy vấn có đang phân tán trên nhiều URL không?

### Nhóm trang theo loại nội dung

Có thể phân nhóm URL theo:

- Homepage.
- Category pages.
- Product pages.
- Service pages.
- Blog hoặc editorial.
- Documentation.
- Location pages.
- Landing pages.
- Tool hoặc resource pages.

Nhóm trang nên dựa trên cấu trúc URL hoặc taxonomy nội bộ để so sánh những trang có mục tiêu tương tự.

### Trang có impressions cao nhưng clicks thấp

Kiểm tra:

- Trang có xuất hiện đúng truy vấn mục tiêu không?
- Title có mô tả rõ lợi ích và nội dung không?
- Snippet có phù hợp ý định không?
- Có nhiều kết quả khác nổi bật hơn không?
- Position có đủ tốt để kỳ vọng CTR cao không?
- Search appearance có thay đổi không?

Nếu trang xuất hiện cho các truy vấn không phù hợp, vấn đề có thể nằm ở nội dung hoặc cấu trúc chủ đề, không chỉ ở title.

### Trang mất impressions

Kiểm tra theo thứ tự:

1. Trang còn index được không?
2. URL có thay đổi hoặc redirect không?
3. Canonical có bị chuyển sang URL khác không?
4. Trang có bị noindex hoặc robots block không?
5. Nội dung hoặc template có thay đổi không?
6. Các query trước đây có còn nhu cầu không?
7. Các trang cạnh tranh có tăng khả năng hiển thị không?
8. Có thay đổi kỹ thuật hoặc Search appearance không?

Không kết luận trang mất thứ hạng chỉ từ impressions giảm. Nhu cầu tìm kiếm và cơ cấu truy vấn cũng có thể thay đổi.

### Query và Page phải được phân tích cùng nhau

Chọn một query rồi mở tab Pages để xem URL nào được ghi nhận cho truy vấn đó.

Chọn một page rồi mở tab Queries để xem trang nhận hiển thị từ những cụm từ nào.

Nếu một truy vấn hiển thị nhiều URL, hãy kiểm tra:

- Các trang có cùng mục đích không?
- Nội dung có chồng lấn không?
- Google có chọn URL canonical phù hợp không?
- Trang nào thực sự đáp ứng ý định tìm kiếm?
- Internal links có làm rõ trang chủ đề chính không?

Nhiều URL xuất hiện cho cùng query không tự động chứng minh keyword cannibalization. Cần kiểm tra mức độ trùng ý định, sự ổn định và kết quả thực tế trước khi hợp nhất hoặc thay đổi nội dung.

### Lưu ý về canonical và URL được ghi nhận

Search Console thường gán dữ liệu hiệu suất cho canonical URL thay vì URL trùng lặp. Khi người dùng nhấp một URL trùng lặp, dữ liệu có thể được ghi nhận cho canonical. Page dimension cũng thể hiện URL cuối cùng liên kết từ kết quả sau redirect theo quy tắc báo cáo.

Vì vậy, URL trong bảng Pages có thể khác URL mà đội ngũ dự kiến. Dùng URL Inspection để kiểm tra canonical khi cần. [Dimensions and data groupings](https://support.google.com/webmasters/answer/17011259).

## 5. Phân đoạn theo quốc gia (Country)

Country dimension nhóm hiệu suất theo quốc gia nơi truy vấn tìm kiếm bắt nguồn.

Đây là chiều quan trọng khi website phục vụ nhiều thị trường hoặc có kế hoạch SEO quốc tế.

### Những câu hỏi cần trả lời

- Quốc gia nào đóng góp nhiều clicks và impressions?
- Thị trường nào đang tăng hoặc giảm?
- Một nhóm query có hiệu suất khác nhau giữa các quốc gia không?
- Trang nào được hiển thị tại từng thị trường?
- Có quốc gia nhận nhiều impressions nhưng CTR thấp?
- Trang ngôn ngữ hoặc phiên bản địa phương có được hiển thị đúng không?

### So sánh các thị trường

Ví dụ website có phiên bản cho Việt Nam, Singapore và Australia.

Có thể so sánh:

- Clicks và impressions theo quốc gia.
- Query phổ biến ở từng quốc gia.
- Pages nhận traffic ở từng quốc gia.
- CTR và average position theo thị trường.
- Mobile/desktop mix của từng quốc gia.

Không nên chỉ nhìn tổng clicks. Một thị trường có thể ít traffic nhưng có giá trị chuyển đổi hoặc doanh thu cao hơn.

### Country không đồng nghĩa với ngôn ngữ

Người dùng tìm kiếm từ một quốc gia có thể dùng nhiều ngôn ngữ. Ngược lại, một trang ngôn ngữ tiếng Anh có thể nhận traffic từ nhiều nước.

Khi phân tích quốc gia, kết hợp thêm:

- Ngôn ngữ truy vấn.
- Ngôn ngữ trang.
- Phiên bản website.
- Hreflang.
- Currency và giá.
- Shipping và availability.
- Thông tin địa phương.
- Analytics và dữ liệu kinh doanh.

### Tìm thị trường có cơ hội

Một quốc gia có impressions tăng nhưng clicks thấp có thể là cơ hội để kiểm tra:

- Website đã có trang phù hợp chưa?
- Nội dung có đúng ngôn ngữ và bối cảnh không?
- Title và snippet có thể hiện đúng giá trị không?
- Trang có đáp ứng thông tin về giá, giao hàng hoặc dịch vụ không?
- Có phiên bản địa phương phù hợp không?

Không tạo một bản dịch máy đơn giản cho từng quốc gia nếu nội dung không có giá trị địa phương thực sự.

### Tìm thị trường bị suy giảm

Nếu một quốc gia giảm trong khi các quốc gia khác ổn định, hãy kiểm tra riêng:

- Nhu cầu tìm kiếm và mùa vụ tại thị trường đó.
- Query mix.
- Trang đích.
- Hreflang và canonical.
- Server/CDN hoặc khả năng truy cập.
- Cạnh tranh địa phương.
- Chính sách sản phẩm, giá và tồn kho.
- Thay đổi nội dung theo thị trường.

## 6. Phân đoạn theo thiết bị (Device)

Search Console nhóm thiết bị thành:

- Mobile.
- Desktop.
- Tablet.

Thiết bị cho biết người dùng tìm kiếm bằng loại thiết bị nào. Đây là chiều hữu ích để phát hiện chênh lệch hiển thị và CTR giữa các nhóm.

### Những câu hỏi cần trả lời

- Mobile có nhiều impressions nhưng CTR thấp hơn desktop không?
- Desktop có tăng trưởng trong khi mobile giảm không?
- Tablet có quy mô nhỏ nhưng biến động lớn không?
- Một nhóm query chỉ giảm trên mobile?
- Một trang có sự khác biệt về hiệu suất theo thiết bị?

### So sánh mobile và desktop

Có thể so sánh:

- Clicks.
- Impressions.
- CTR.
- Average position.
- Query.
- Page.
- Country.

Nếu mobile có CTR thấp hơn desktop, hãy kiểm tra SERP trên mobile: cách title hiển thị, snippet, tên website, các thành phần kết quả và đối thủ. Search Console cho biết hiệu suất từ kết quả tìm kiếm, không đo trực tiếp trải nghiệm sau khi người dùng vào trang.

### Kết hợp với kiểm tra trải nghiệm trang

Khi phát hiện vấn đề mobile, cần dùng thêm công cụ và dữ liệu khác để kiểm tra:

- Responsive layout.
- Nội dung bị che hoặc tràn.
- Font và kích thước nút.
- Tốc độ tải.
- Core Web Vitals.
- Menu và điều hướng.
- Form và checkout.
- Lỗi JavaScript.
- Nội dung chính có sẵn trên mobile không.

Search Console Performance không cho biết trực tiếp người dùng có gặp khó khăn khi thao tác trên trang. Kết hợp PageSpeed Insights, Chrome DevTools, Core Web Vitals và analytics để kiểm tra trải nghiệm sau click.

### Không suy luận thứ hạng chỉ từ thiết bị

Nếu average position khác nhau giữa mobile và desktop, điều đó không có nghĩa website có một thứ hạng cố định cho mỗi thiết bị. Cần xét query, country, thời gian, search appearance và cơ cấu trang.

## 7. Kết hợp bốn chiều phân đoạn

Giá trị lớn nhất xuất hiện khi kết hợp nhiều chiều thay vì đọc từng bảng riêng lẻ.

Ví dụ một phân tích:

- Query: máy pha cà phê mini.
- Country: Việt Nam.
- Device: Mobile.
- Page: trang danh mục máy pha cà phê mini.

Câu hỏi:

- Truy vấn có đúng ý định không?
- Trang nào được ghi nhận?
- Mobile có CTR khác desktop không?
- Quốc gia có đủ nội dung và thông tin địa phương không?
- Có trang khác đang cạnh tranh cho cùng query không?

### Ma trận phân đoạn

| Chiều chính | Chiều kết hợp | Câu hỏi phân tích |
|---|---|---|
| Query | Page | Truy vấn đang dẫn đến URL nào? |
| Query | Country | Nhu cầu theo thị trường khác nhau ra sao? |
| Query | Device | Truy vấn có hiệu suất khác nhau trên mobile không? |
| Page | Country | Trang nào hoạt động tốt tại từng thị trường? |
| Page | Device | Trang nào có chênh lệch theo thiết bị? |
| Country | Device | Thị trường nào có cơ cấu thiết bị khác biệt? |
| Query + Page | Country + Device | Nhóm truy vấn và trang nào đang gặp vấn đề trong một thị trường và thiết bị cụ thể? |

### Quy tắc phân tích

Không thêm tất cả bộ lọc ngay từ đầu. Hãy bắt đầu từ biến động quan sát được, sau đó thêm từng chiều để thu hẹp phạm vi.

Ví dụ:

1. Toàn website clicks giảm.
2. Chọn Country để xác định thị trường giảm.
3. Chọn Device để xác định nhóm thiết bị.
4. Chọn Queries để tìm nhu cầu bị ảnh hưởng.
5. Chọn Pages để xác định URL nhận dữ liệu.
6. Mở URL Inspection hoặc kiểm tra nội dung để xác minh giả thuyết.

## 8. Sử dụng filter và comparison

Search Console cho phép kết hợp nhiều bộ lọc trên Performance report.

### Bộ lọc thường dùng

- Date.
- Search type.
- Query.
- Page.
- Country.
- Device.
- Search appearance.

Có thể lọc theo một giá trị hoặc kết hợp nhiều dimension.

Ví dụ:

~~~text
Country = Vietnam
AND Device = Mobile
AND Query contains "máy pha cà phê"
~~~

Khi đó, bảng Query hoặc Page sẽ hiển thị dữ liệu trong phạm vi đã lọc.

### Lọc theo chuỗi

Có thể lọc Query hoặc Page theo chuỗi chứa hoặc không chứa một đoạn văn bản.

Ví dụ:

- Query contains "máy pha".
- Page contains "/products/".
- Query not contains "thương hiệu".

Bộ lọc chuỗi không phân biệt chữ hoa/thường và so khớp theo đoạn chuỗi đã nhập.

### Lọc bằng regular expression

Search Console hỗ trợ regex theo cú pháp RE2 cho Query và Page.

Ví dụ nhóm các truy vấn liên quan:

~~~text
(máy pha cà phê|máy xay cà phê|máy pha espresso)
~~~

Ví dụ nhóm URL sản phẩm:

~~~text
^https://www\.example\.com/products/
~~~

Mặc định regex là partial match và không phân biệt chữ hoa/thường. Có thể dùng dấu ^ và $ để giới hạn đầu hoặc cuối chuỗi. Hãy kiểm tra regex trên một nhóm dữ liệu nhỏ trước khi dùng để phân tích.

### Comparison

Có thể so sánh:

- Hai khoảng thời gian.
- Mobile và desktop.
- Hai quốc gia.
- Hai search types.
- Hai search appearances.
- Hai nhóm trang hoặc truy vấn.

Bảng có thể hiển thị cột Difference để cho biết chênh lệch giữa hai nhóm.

Search Console chỉ cho phép một comparison tại một thời điểm. Khi thêm comparison khác, comparison hiện tại có thể bị thay thế. Một số giá trị hiếm có thể hiển thị dấu ~ khi dữ liệu của một nhóm quá ít để so sánh ở hàng đó. [Advanced filtering and comparison](https://support.google.com/webmasters/answer/17011165).

## 9. Chọn khoảng thời gian so sánh hợp lý

Một phân đoạn chỉ có ý nghĩa khi khoảng thời gian được chọn phù hợp với câu hỏi.

### So sánh kỳ liền trước

Ví dụ:

- 28 ngày gần nhất.
- 28 ngày ngay trước đó.

Phù hợp để phát hiện biến động ngắn hạn, nhưng cần xem xét ngày lễ, chiến dịch và tính mùa vụ.

### So sánh cùng kỳ năm trước

Phù hợp với ngành có mùa vụ:

- Du lịch.
- Giáo dục.
- Thời trang.
- Quà tặng.
- Thiết bị theo mùa.
- Sản phẩm liên quan sự kiện.

Cần so sánh cùng độ dài và cùng giai đoạn lịch nếu có thể.

### Dùng weekly hoặc monthly granularity

So sánh theo ngày có thể bị ảnh hưởng bởi khác biệt ngày trong tuần. Ví dụ so thứ Hai với thứ Bảy có thể tạo ra chênh lệch không phản ánh xu hướng dài hạn.

Dùng tuần hoặc tháng để làm mượt biến động ngắn hạn và quan sát xu hướng tổng thể.

### Kiểm tra ngày dữ liệu mới nhất

Dữ liệu gần nhất có thể là preliminary và thay đổi trong những giờ tiếp theo. Báo cáo thường mặc định hiển thị các ngày đã hoàn tất; dữ liệu chưa hoàn chỉnh cần được diễn giải thận trọng.

Ngoại trừ chế độ 24 giờ, ngày trong Performance report được tính theo Pacific Time (PT). Chế độ 24 giờ dùng múi giờ địa phương của trình duyệt. Điều này quan trọng khi đối chiếu với GA4 hoặc log server theo múi giờ khác. [About the data](https://support.google.com/webmasters/answer/17011364).

## 10. Hiểu giới hạn dữ liệu truy vấn

Không phải tất cả query đều xuất hiện trong bảng.

### Anonymized queries

Một số truy vấn bị ẩn để bảo vệ quyền riêng tư người dùng.

Các truy vấn ẩn danh vẫn được tính trong tổng biểu đồ, trừ khi áp dụng bộ lọc query. Khi lọc theo query, dữ liệu ẩn danh có thể không còn nằm trong tổng của báo cáo.

### Data truncation

Search Console có giới hạn nội bộ về số dòng dữ liệu được lưu và hiển thị. Bảng có thể chỉ hiển thị những dòng quan trọng nhất; một số truy vấn khác không xuất hiện.

Do đó:

- Tổng clicks của bảng Query có thể thấp hơn tổng biểu đồ.
- Tỷ lệ branded/non-branded tự tính từ bảng query có thể không đầy đủ.
- Không nên cộng tất cả dòng query rồi xem đó là tổng tuyệt đối.
- Không nên coi một truy vấn không xuất hiện là chắc chắn không có impressions.

### Khi cần dữ liệu sâu hơn

Có thể cân nhắc:

- Export dữ liệu từ Search Console.
- Search Console API cho truy vấn phân tích có cấu trúc.
- Bulk data export sang BigQuery nếu website cần phân tích dữ liệu lớn và có cấu hình phù hợp.

API cũng có giới hạn về dữ liệu và số dòng trả về; không mặc định API cung cấp toàn bộ mọi truy vấn. Bulk export phù hợp hơn khi cần phân tích dài hạn hoặc kết hợp nhiều bảng dữ liệu. [Dimensions and data groupings](https://support.google.com/webmasters/answer/17011259) và [Search Analytics API](https://developers.google.com/webmaster-tools/v1/searchanalytics/query).

## 11. Hiểu khác biệt aggregation giữa biểu đồ và bảng

Đây là một nguyên nhân quan trọng khiến số liệu không khớp.

### Property aggregation

Khi tổng hợp ở cấp property, Google tính dữ liệu theo website/property.

Ví dụ, nếu cùng một property có hai kết quả xuất hiện cho một query, biểu đồ có thể tính một impression cho property thay vì hai impression riêng cho từng URL. Position là vị trí cao nhất của property trong kết quả.

### Page aggregation

Khi tổng hợp theo page, từng URL duy nhất trong kết quả được tính riêng. Một người có thể thấy nhiều URL cùng property và mỗi URL được ghi nhận riêng.

### Khác biệt theo dimension

Trong Search results Performance report:

- Query, Country, Device và Date thường được tổng hợp theo property.
- Pages và Search appearance được tổng hợp theo page.
- Biểu đồ luôn tổng hợp theo property.

Vì vậy, tổng bảng Pages có thể khác tổng biểu đồ. Đây không nhất thiết là lỗi dữ liệu.

### Ví dụ minh họa

Một người dùng tìm kiếm một query và thấy ba URL từ cùng website:

| URL | Impressions theo page | Clicks theo page |
|---|---:|---:|
| /products/a/ | 1 | 1 |
| /products/b/ | 1 | 1 |
| /guides/c/ | 1 | 1 |

Trong tổng hợp theo property, website có thể được tính một impression và một click theo quy tắc gộp của Google trong tình huống này.

Không cộng số liệu page-level rồi so trực tiếp với tổng property-level mà không điều chỉnh cách hiểu. [Performance report – About the data](https://support.google.com/webmasters/answer/17011364).

## 12. Phân tích CTR theo từng phân đoạn

CTR thấp không tự động có nghĩa title kém. Cần xét vị trí, loại query, thiết bị, quốc gia và search appearance.

### CTR theo Query

Tìm các truy vấn:

- Có impressions cao.
- CTR thấp hơn các truy vấn tương tự.
- Position tương đối ổn định.
- Ý định phù hợp với trang đích.

Sau đó kiểm tra snippet và SERP.

### CTR theo Page

Tìm các URL:

- Có nhiều impressions.
- Clicks thấp.
- CTR giảm so với kỳ trước.
- Nội dung có thể chưa phù hợp với truy vấn đang hiển thị.

Mở tab Queries của page để xem query mix.

### CTR theo Country

Nếu CTR thấp ở một quốc gia:

- Kiểm tra ngôn ngữ.
- Kiểm tra title và snippet.
- Kiểm tra giá, shipping và thông tin địa phương.
- Kiểm tra đối thủ trong thị trường đó.
- Kiểm tra search appearance.

### CTR theo Device

Nếu CTR mobile thấp:

- Kiểm tra cách tiêu đề hiển thị trên màn hình nhỏ.
- Xem snippet có bị cắt hoặc kém hấp dẫn không.
- Kiểm tra các thành phần SERP trên mobile.
- So sánh cùng query và country nếu có thể.

Không sửa title chỉ dựa trên một tỷ lệ CTR tổng hợp. Hãy kiểm tra xem thay đổi có thể ảnh hưởng đến đúng nhóm truy vấn và trang nào.

## 13. Chẩn đoán clicks giảm theo bốn chiều

Khi tổng clicks giảm, hãy xác định phần giảm đến từ đâu.

### Bước 1: Xác định thời điểm

- Chọn khoảng thời gian có giảm.
- So sánh với kỳ trước hoặc cùng kỳ.
- Dùng weekly/monthly để kiểm tra xu hướng.
- Xác nhận dữ liệu gần nhất không còn preliminary.

### Bước 2: Tìm quốc gia đóng góp mức giảm

Mở tab Countries và so sánh clicks/impressions.

Nếu một quốc gia giảm mạnh, tiếp tục lọc quốc gia đó để phân tích query và page.

### Bước 3: Tìm thiết bị bị ảnh hưởng

Mở tab Devices hoặc so sánh mobile và desktop.

Nếu chỉ mobile giảm, tiếp tục kiểm tra query và page trong mobile segment.

### Bước 4: Tìm query và page

- Query nào giảm clicks?
- Impressions có giảm theo không?
- CTR có giảm không?
- Position thay đổi không?
- URL nào nhận dữ liệu?
- Có trang thay thế hoặc URL mới không?

### Bước 5: Xác minh nguyên nhân

Dùng URL Inspection, crawl, analytics, log server và kiểm tra nội dung để xác minh giả thuyết. Search Console cho biết điều gì thay đổi trong hiệu suất tìm kiếm, nhưng không tự xác định nguyên nhân kỹ thuật hoặc kinh doanh.

## 14. Chẩn đoán impressions giảm

Impressions giảm có thể do nhiều nguyên nhân.

### Query coverage giảm

- Nội dung không còn xuất hiện cho một số truy vấn.
- Một chủ đề mất nhu cầu.
- Trang bị thay đổi hoặc xóa.
- Trang mới chưa được crawl hoặc index.
- Đối thủ đáp ứng nhu cầu tốt hơn.

### Country mix thay đổi

Một thị trường có thể giảm nhu cầu hoặc không còn nhận được nội dung phù hợp.

### Device mix thay đổi

Nếu một nhóm thiết bị giảm impressions, cần kiểm tra hiệu suất theo query/page trong nhóm đó. Không kết luận ngay là lỗi responsive.

### Kiểm tra kỹ thuật

- Indexing status.
- Canonical.
- Robots.txt.
- Noindex.
- Redirect.
- Server errors.
- Rendering.
- Internal links.
- Sitemap.

### Kiểm tra mùa vụ

So sánh cùng kỳ năm trước và xem dữ liệu xu hướng tìm kiếm khi phù hợp. Không coi biến động theo mùa là lỗi SEO nếu nhu cầu tìm kiếm thực tế giảm.

## 15. Chẩn đoán position thay đổi

Average position là chỉ số tổng hợp nên có thể thay đổi do cơ cấu query.

### Position giảm

Có thể do:

- Một số query cạnh tranh hơn.
- Website bắt đầu xuất hiện cho nhiều query ở vị trí thấp.
- Trang đích thay đổi.
- Nội dung mất mức độ phù hợp.
- Một thị trường hoặc thiết bị có kết quả yếu hơn.
- Search appearance thay đổi.

### Position tăng nhưng clicks giảm

Điều này có thể xảy ra khi:

- Nhu cầu tìm kiếm giảm.
- Query có lượng tìm kiếm thấp hơn.
- CTR giảm do SERP.
- Một nhóm truy vấn mới có vị trí tốt nhưng ít clicks.
- Cơ cấu country/device thay đổi.

### Phân tích position đúng cách

- So sánh cùng query và cùng page.
- Giữ nguyên country và device khi có thể.
- Dùng cùng search type.
- So sánh cùng khoảng thời gian.
- Kiểm tra số impressions.
- Tránh kết luận từ average position tổng.

## 16. Phân tích branded và non-branded queries

Branded queries thường chứa tên thương hiệu hoặc sản phẩm riêng. Non-branded queries không chứa tên thương hiệu theo quy ước phân loại.

### Vì sao cần tách?

- Branded traffic có thể phản ánh nhận biết thương hiệu.
- Non-branded traffic giúp đánh giá khả năng tiếp cận nhu cầu mới.
- Hai nhóm có thể có CTR và position rất khác nhau.
- Một chiến dịch truyền thông có thể làm branded searches tăng mà nội dung SEO không thay đổi.

### Phương pháp phân loại

Có thể dùng:

- Query filter chứa tên thương hiệu.
- Regex cho nhiều biến thể thương hiệu.
- Danh sách alias, lỗi chính tả và tên sản phẩm.
- Branded/non-branded classification filter nếu property đủ điều kiện và tính năng khả dụng.

### Lưu ý

Anonymized queries bị loại khi lọc query, vì vậy tỷ lệ branded/non-branded tự tính từ bảng query chỉ là ước lượng. Bộ lọc branded classification cũng có giới hạn khả dụng và có thể phân loại sai một số truy vấn.

Không xem branded classification là nhãn chính thức ảnh hưởng thứ hạng. Nó chỉ phục vụ phân tích. [Dimensions and data groupings](https://support.google.com/webmasters/answer/17011259).

## 17. Tìm cơ hội nội dung từ query-page mapping

Kết hợp Query và Page giúp tìm khoảng trống nội dung.

### Trường hợp 1: Query phù hợp nhưng page chưa tốt

- Query có impressions.
- Trang nhận hiển thị chưa trả lời đầy đủ.
- CTR hoặc position thấp.
- Có thể cải thiện nội dung hoặc cấu trúc.

### Trường hợp 2: Query không phù hợp với page

- Trang nhận impressions từ truy vấn ngoài mục tiêu.
- Nội dung chưa giải quyết ý định.
- Cần xem lại chủ đề, internal links hoặc cấu trúc trang.

### Trường hợp 3: Query có nhu cầu nhưng chưa có trang phù hợp

- Có truy vấn liên quan.
- Không có URL chuyên biệt đáp ứng nhu cầu.
- Có thể cần tạo nội dung mới nếu nhu cầu đủ rõ và có giá trị.

Không tạo trang mới chỉ vì tìm thấy một query. Hãy đánh giá ý định, mức độ khác biệt và khả năng nội dung mới bổ sung giá trị.

### Trường hợp 4: Nhiều URL cùng nhận query

Kiểm tra nội dung trùng lặp về ý định, canonical, internal linking và cấu trúc topic cluster. Có thể cần hợp nhất hoặc phân vai rõ hơn, nhưng chỉ sau khi xác minh.

## 18. Ví dụ thực hành: một nhóm query giảm clicks

Các số liệu dưới đây là giả định để minh họa cách phân tích, không phải dữ liệu thực tế từ website.

### Dữ liệu tổng hợp

| Chỉ số | Kỳ trước | Kỳ hiện tại | Thay đổi |
|---|---:|---:|---:|
| Clicks | 1.200 | 930 | -22,5% |
| Impressions | 40.000 | 39.000 | -2,5% |
| CTR | 3,00% | 2,38% | -0,62 điểm % |
| Average position | 4,8 | 4,9 | Xấu đi nhẹ |

Cách tính:

~~~text
Clicks change
= (930 - 1.200) / 1.200 × 100%
= -22,5%

Impressions change
= (39.000 - 40.000) / 40.000 × 100%
= -2,5%

CTR kỳ hiện tại
= 930 / 39.000 × 100%
= 2,3846% ≈ 2,38%
~~~

### Nhận định ban đầu

Clicks giảm mạnh hơn impressions, trong khi average position chỉ thay đổi nhẹ. Điều này gợi ý cần kiểm tra CTR và cơ cấu SERP.

### Phân đoạn tiếp theo

| Phân đoạn | Phát hiện giả định | Hành động kiểm tra |
|---|---|---|
| Country | Việt Nam đóng góp phần lớn mức giảm | So sánh query và page tại Việt Nam |
| Device | Mobile giảm nhiều hơn desktop | So sánh cùng query trên mobile và desktop |
| Query | Nhóm truy vấn sản phẩm giảm CTR | Kiểm tra snippet, vị trí và SERP |
| Page | Trang danh mục nhận phần lớn impressions | Kiểm tra query mix và nội dung trang |

### Kết luận có thể đưa ra

Chưa đủ bằng chứng để kết luận website mất thứ hạng hoặc gặp lỗi mobile. Cần kiểm tra cùng query, country và device; sau đó xem SERP thực tế, title/snippet và trang đích.

Nếu CTR giảm chủ yếu trên mobile trong khi position ổn định, ưu tiên kiểm tra kết quả tìm kiếm trên mobile. Nếu impressions giảm ở một quốc gia, kiểm tra nhu cầu và khả năng hiển thị của trang tại thị trường đó.

## 19. Ví dụ thực hành: phân đoạn thị trường quốc tế

Giả sử một website có nội dung tiếng Việt và tiếng Anh, phục vụ Việt Nam, Singapore và Australia.

### Câu hỏi

- Quốc gia nào có impressions tăng?
- Quốc gia nào có CTR thấp?
- Truy vấn nào phổ biến ở từng thị trường?
- Trang ngôn ngữ nào được hiển thị?
- Mobile và desktop có khác biệt?
- Có URL canonical hoặc hreflang sai không?

### Bảng phân tích minh họa

| Country | Ngôn ngữ query chủ đạo | Page nhận hiển thị | Vấn đề cần kiểm tra |
|---|---|---|---|
| Việt Nam | Tiếng Việt | /vi/ | Nội dung và giá nội địa |
| Singapore | Tiếng Anh và ngôn ngữ khác | /en/ | Thông tin thị trường và dịch vụ |
| Australia | Tiếng Anh | /en-au/ | Phiên bản địa phương và shipping |

Không suy ra ngôn ngữ của người dùng chỉ từ country. Cần kết hợp query, URL, hreflang và dữ liệu analytics.

## 20. Ví dụ thực hành: khác biệt giữa mobile và desktop

Giả sử một trang sản phẩm có:

| Chỉ số | Mobile | Desktop |
|---|---:|---:|
| Impressions | 25.000 | 12.000 |
| Clicks | 500 | 420 |
| CTR | 2,00% | 3,50% |
| Average position | 5,2 | 4,9 |

Các con số giả định cho thấy mobile có impressions cao hơn nhưng CTR thấp hơn.

### Cách kiểm tra

1. So sánh cùng query và country.
2. Xem title/snippet trên mobile.
3. Kiểm tra search appearance.
4. Kiểm tra vị trí và loại kết quả cạnh tranh.
5. Mở trang trên thiết bị di động thật.
6. Kiểm tra responsive, tốc độ và Core Web Vitals.
7. Đối chiếu conversion và hành vi trong analytics.

Không kết luận CTR thấp do giao diện mobile. Giao diện sau click có thể ảnh hưởng chuyển đổi, nhưng CTR được tính từ lượt nhấp trên kết quả tìm kiếm.

## 21. Phân đoạn theo search appearance

Search appearance cho biết loại tính năng hoặc cách trình bày kết quả mà website được ghi nhận.

Ví dụ có thể bao gồm:

- Product snippets.
- Review snippets.
- Merchant listings.
- Video.
- Job listings.
- Recipe rich results.
- Discussion forums.
- Một số loại kết quả đặc biệt khác.

Chỉ những loại có dữ liệu trên website mới xuất hiện trong bộ lọc. Đây là chiều hữu ích để kiểm tra CTR khi kết quả có rich results hoặc thành phần đặc biệt.

Khi so sánh Search appearance, lưu ý bảng có thể được tổng hợp theo page. Cách tính clicks, impressions và CTR có thể khác với property aggregation.

Không phải website nào cũng có tất cả loại appearance. Việc có structured data không bảo đảm Google sẽ hiển thị rich result.

## 22. Quy trình phân tích chuẩn trong Search Console

Có thể dùng quy trình sau để điều tra một biến động.

### Bước 1: Chọn Search type

Chọn đúng loại tìm kiếm cần phân tích:

- Web dạng văn bản.
- Web đa phương thức (multimodal), nếu có dữ liệu.
- Image.
- Video.
- News.

Không trộn dữ liệu của các loại tìm kiếm khác nhau nếu mục tiêu là so sánh một kênh cụ thể.

Với Web đa phương thức, người dùng có thể tìm bằng hình ảnh qua Google Lens, Circle to Search hoặc tải ảnh lên. Dimension Query không khả dụng cho loại tìm kiếm này vì dữ liệu truy vấn văn bản cụ thể không được cung cấp theo cách thông thường.

### Bước 2: Chọn date range

- Kỳ hiện tại.
- Kỳ so sánh.
- Cùng độ dài.
- Cân nhắc mùa vụ.
- Xác nhận dữ liệu mới nhất.

### Bước 3: Đọc tổng quan

Ghi lại clicks, impressions, CTR và average position.

### Bước 4: Chọn dimension đầu tiên

- Query nếu cần hiểu nhu cầu.
- Page nếu cần hiểu URL.
- Country nếu cần hiểu thị trường.
- Device nếu cần hiểu thiết bị.

### Bước 5: Thêm bộ lọc

Kết hợp query, page, country và device theo giả thuyết.

### Bước 6: So sánh

So sánh kỳ trước, cùng kỳ hoặc nhóm thiết bị/quốc gia.

### Bước 7: Export và lưu dữ liệu

Lưu báo cáo, bộ lọc, thời gian và ghi chú. Không chỉ lưu ảnh chụp biểu đồ vì có thể thiếu bảng chi tiết.

### Bước 8: Xác minh nguyên nhân

Dùng URL Inspection, crawl, analytics, logs và kiểm tra nội dung. Search Console cho biết thay đổi hiệu suất, không tự xác minh mọi nguyên nhân.

### Bước 9: Tạo action item

Mỗi phát hiện cần có:

- Evidence.
- Hypothesis.
- Validation.
- Action.
- Owner.
- Due date.
- Success metric.

## 23. Mẫu báo cáo phân đoạn

Có thể dùng mẫu sau cho mỗi lần phân tích.

~~~text
Analysis ID:
Website/property:
Search type:
Date range:
Comparison range:
Date granularity:
Data last updated:
Primary metric:
Observed change:

Query segment:
Page segment:
Country segment:
Device segment:
Search appearance:

Key findings:
1.
2.
3.

Evidence:
- Search Console filters:
- Export:
- URL Inspection:
- Analytics:
- Crawl/logs:

Hypotheses:
1.
2.

Validation required:
1.
2.

Actions:
- Action:
- Owner:
- Due date:
- Success metric:

Limitations:
- Anonymized queries:
- Data truncation:
- Aggregation:
- Preliminary data:
~~~

### Phân biệt phát hiện, giả thuyết và kết luận

- **Phát hiện:** clicks mobile tại Việt Nam giảm 25% trong khoảng thời gian đã chọn.
- **Giả thuyết:** một nhóm truy vấn sản phẩm có CTR thấp hơn trên mobile.
- **Xác minh:** so sánh cùng query và page, kiểm tra SERP mobile.
- **Kết luận:** chỉ nêu nguyên nhân khi bằng chứng đủ hỗ trợ.

Không ghi giả thuyết thành kết luận.

## 24. Từ phân đoạn đến ưu tiên hành động

Không phải mọi thay đổi đều đáng xử lý ngay. Có thể chấm mức ưu tiên nội bộ.

### Tiêu chí

| Tiêu chí | Câu hỏi |
|---|---|
| Impact | Có bao nhiêu clicks/impressions hoặc trang quan trọng bị ảnh hưởng? |
| Confidence | Bằng chứng có đủ rõ để xác định vấn đề? |
| Business value | Phân đoạn có liên quan đến mục tiêu kinh doanh? |
| Feasibility | Có thể sửa trong nguồn lực hiện có? |
| Risk | Có rủi ro gây ảnh hưởng các trang khác không? |

### Ví dụ ưu tiên

| Phát hiện | Mức ưu tiên gợi ý | Lý do |
|---|---|---|
| Một trang doanh thu chính mất impressions sau migration | Cao | Có khả năng là lỗi URL/canonical/redirect |
| Nhóm query có CTR thấp nhưng position ổn định | Trung bình | Cần kiểm tra snippet và SERP |
| Tablet có biến động nhỏ ở vài query | Thấp | Quy mô dữ liệu có thể nhỏ |
| Một thị trường mới có impressions tăng mạnh | Cao nếu phù hợp chiến lược | Có cơ hội mở rộng nội dung địa phương |

Đây là quy tắc ưu tiên nội bộ, không phải điểm đánh giá của Google.

## 25. Kết hợp Search Console với GA4 và dữ liệu kinh doanh

Search Console và GA4 đo các phần khác nhau của hành trình.

### Search Console

- Clicks từ Google Search.
- Impressions.
- CTR.
- Average position.
- Query.
- Page.
- Country.
- Device.

### GA4 hoặc analytics

- Sessions.
- Engaged sessions.
- Landing page sessions.
- Events.
- Conversions.
- Revenue.
- User journeys.

### Vì sao số liệu không khớp?

- Click không nhất thiết tạo một session được analytics ghi nhận.
- Người dùng có thể rời trang trước khi analytics chạy.
- Consent và ad blockers có thể ảnh hưởng tracking.
- Timezone và attribution khác nhau.
- Search Console và analytics có cách định nghĩa dimension khác nhau.
- Search Console ghi nhận dữ liệu theo cách riêng về canonical URL.

### Phân tích kết hợp

Ví dụ:

- Search Console clicks tăng.
- GA4 organic sessions không tăng tương ứng.
- Cần kiểm tra tracking, consent, redirect và thời gian tải analytics.

Hoặc:

- Search Console clicks ổn định.
- GA4 conversions giảm.
- Cần kiểm tra trải nghiệm trang, form, giá, tồn kho, checkout và chất lượng traffic.

Không dùng GA4 để thay thế query data trong Search Console; hai hệ thống không cung cấp cùng một bộ dữ liệu.

## 26. Tự động hóa phân đoạn bằng Search Analytics API

Khi cần lặp lại báo cáo hoặc xử lý nhiều tổ hợp phân đoạn, có thể dùng Search Analytics API.

API cho phép:

- Chọn date range.
- Group theo query, page, country, device và date.
- Lọc theo dimension.
- Lấy clicks, impressions, CTR và position.
- Xuất dữ liệu để phân tích tiếp.

Ví dụ request minh họa:

~~~json
{
  "startDate": "2026-11-01",
  "endDate": "2026-11-30",
  "dimensions": ["query", "page", "country", "device"],
  "dimensionFilterGroups": [
    {
      "groupType": "and",
      "filters": [
        {
          "dimension": "country",
          "operator": "equals",
          "expression": "VNM"
        },
        {
          "dimension": "device",
          "operator": "equals",
          "expression": "MOBILE"
        }
      ]
    }
  ],
  "rowLimit": 1000
}
~~~

Đây là cấu trúc minh họa cho Search Analytics API. Cần xác thực quyền truy cập, dùng mã quốc gia ISO alpha-3 và kiểm tra giới hạn dữ liệu trước khi triển khai.

### Lưu ý về API

- API trả dữ liệu theo các dimension được yêu cầu.
- Kết quả thường được sắp theo clicks giảm dần.
- Một số query có thể bị ẩn hoặc không được trả về.
- API có giới hạn rowLimit và giới hạn nội bộ.
- Không giả định kết quả là toàn bộ dữ liệu.
- Với nhu cầu phân tích toàn diện và dài hạn, cân nhắc Bulk Data Export.

Tài liệu: [Search Analytics: query API](https://developers.google.com/webmaster-tools/v1/searchanalytics/query).

## 27. Những sai lầm thường gặp

- **Chỉ xem tổng clicks:** không tìm được nhóm query, page, country hoặc device gây biến động.
- **Đọc CTR mà bỏ qua position:** so sánh không cùng ngữ cảnh.
- **Coi average position là thứ hạng cố định:** hiểu sai chỉ số tổng hợp.
- **Coi country là ngôn ngữ:** bỏ qua người dùng đa ngôn ngữ.
- **Đổ lỗi cho mobile UX khi CTR thấp:** nhầm SERP click với hành vi sau click.
- **Cộng tất cả query thành tổng tuyệt đối:** bỏ qua anonymized queries và truncation.
- **So sánh bảng Pages với biểu đồ:** không hiểu property và page aggregation.
- **Bỏ qua canonical:** gán nhầm dữ liệu cho URL trùng lặp.
- **So sánh kỳ không tương đương:** bỏ qua mùa vụ và ngày trong tuần.
- **Dùng dữ liệu preliminary để kết luận:** số liệu có thể thay đổi.
- **Lọc quá nhiều dimension ngay từ đầu:** làm khó xác định nguyên nhân.
- **Coi nhiều URL cho một query là cannibalization:** chưa kiểm tra ý định và nội dung.
- **Dùng regex không kiểm tra:** lọc nhầm hoặc bỏ sót dữ liệu.
- **Nhầm Search Console clicks với GA4 sessions:** kết luận sai về traffic.
- **Không lưu bộ lọc và thời gian:** không thể tái lập phân tích.
- **Chỉ báo cáo số liệu mà không có action:** không chuyển insight thành công việc.
- **Khẳng định tương quan là nguyên nhân:** vượt quá bằng chứng.

## 28. Checklist nghiệm thu phân tích

### Phạm vi và thời gian

- Đã chọn đúng Search Console property.
- Đã chọn đúng Search type.
- Đã chọn date range phù hợp.
- Đã chọn comparison range tương đương.
- Đã xác nhận data freshness.
- Đã chọn granularity phù hợp.

### Phân đoạn

- Đã xem Query.
- Đã xem Page.
- Đã xem Country.
- Đã xem Device.
- Đã kết hợp các dimension cần thiết.
- Đã kiểm tra Search appearance khi liên quan.
- Đã xác định nhóm đóng góp biến động.

### Chất lượng dữ liệu

- Đã lưu ý anonymized queries.
- Đã lưu ý data truncation.
- Đã hiểu property/page aggregation.
- Đã kiểm tra canonical khi cần.
- Đã lưu ý preliminary data.
- Đã hiểu giới hạn của API/export.

### Chẩn đoán và hành động

- Đã tách finding, hypothesis và conclusion.
- Đã kiểm tra query-page mapping.
- Đã xác minh kỹ thuật khi cần.
- Đã kết hợp analytics hoặc dữ liệu kinh doanh.
- Có action item, owner và deadline.
- Có success metric và ngày review.

## 29. Quy trình tổng thể

~~~mermaid
flowchart TD
    A["Mở Search Console Performance report"] --> B["Chọn Search type và date range"]
    B --> C["Đọc clicks, impressions, CTR, position"]
    C --> D["Phân đoạn Query, Page, Country, Device"]
    D --> E["Kết hợp filters và comparisons"]
    E --> F["Kiểm tra giới hạn dữ liệu và aggregation"]
    F --> G["Xác định nhóm tạo ra biến động"]
    G --> H["Đặt giả thuyết"]
    H --> I["Xác minh bằng URL Inspection, crawl, analytics và logs"]
    I --> J{"Có đủ bằng chứng?"}
    J -->|Chưa| H
    J -->|Có| K["Tạo action, owner, deadline và KPI"]
    K --> L["Triển khai và theo dõi"]
~~~

## 30. Nguồn tham khảo chính thức

- Google Search Console Help – [Performance report: Overview and basic setup](https://support.google.com/webmasters/answer/7576553): các chỉ số, dimension, date range và cách đọc biểu đồ/bảng.
- Google Search Console Help – [Performance report: Dimensions and data groupings](https://support.google.com/webmasters/answer/17011259): Query, Page, Country, Device, canonical aggregation và anonymized queries.
- Google Search Console Help – [Performance report: Advanced filtering and comparison](https://support.google.com/webmasters/answer/17011165): bộ lọc nhiều dimension, regex và comparison.
- Google Search Console Help – [Performance report: About the data](https://support.google.com/webmasters/answer/17011364): property/page aggregation, preliminary data và export.
- Google for Developers – [Search Analytics API](https://developers.google.com/webmaster-tools/v1/searchanalytics/query): truy vấn dữ liệu bằng dimension và filter.

## Kết luận

Phân đoạn hiệu suất theo query, page, country và device giúp chuyển báo cáo tổng quan thành chẩn đoán có thể hành động. Query cho biết nhu cầu tìm kiếm; page cho biết URL đang đáp ứng nhu cầu; country cho biết thị trường; device cho biết bối cảnh thiết bị. Kết hợp các chiều này với date comparison và search appearance để xác định nhóm thực sự tạo ra biến động.

Khi phân tích, cần hiểu clicks, impressions, CTR và average position; đồng thời lưu ý truy vấn ẩn danh, data truncation, canonical và khác biệt giữa property aggregation với page aggregation. Search Console giúp chỉ ra điều gì thay đổi trong hiệu suất tìm kiếm, còn nguyên nhân cần được xác minh bằng URL Inspection, crawl, analytics, logs và dữ liệu kinh doanh.

Một báo cáo tốt không kết thúc ở biểu đồ. Mỗi phát hiện cần có bằng chứng, giả thuyết, bước xác minh, hành động, người phụ trách và chỉ số theo dõi để đội SEO có thể cải thiện nội dung, trang đích và hiệu suất theo từng thị trường và thiết bị.
