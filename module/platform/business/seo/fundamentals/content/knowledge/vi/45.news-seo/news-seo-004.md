# Đo hiệu quả Google News theo nguồn hiển thị và tách khỏi lưu lượng Search, Discover

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt dữ liệu từ Google News, thẻ News trong Google Search, Google Discover và kết quả Web Search.
- Chọn đúng báo cáo Search Console cho từng nguồn hiển thị.
- Giải thích đúng clicks, impressions, CTR và average position theo cách Google ghi nhận ở từng bề mặt.
- Tạo bộ chỉ số theo nguồn, trang, quốc gia, thiết bị và khoảng thời gian để so sánh có ý nghĩa.
- Đối chiếu dữ liệu Search Console với GA4 mà không nhầm lượt nhấp với phiên truy cập.
- Chẩn đoán một đợt tăng hoặc giảm traffic bằng cách xác định nguồn nào thay đổi trước khi đưa ra giả thuyết SEO hoặc biên tập.

## 1. Vì sao phải tách nguồn hiển thị?

Một bài báo có thể được Google đưa tới người đọc qua nhiều bề mặt khác nhau. Người đọc có thể tìm một chủ đề rồi chọn bài trong kết quả Search; mở thẻ News trong Google Search; nhìn thấy bài trong Google News trên web hoặc ứng dụng; hoặc gặp bài trong Discover khi duyệt nội dung theo sở thích.

Các bề mặt này có cách phân phối, ngữ cảnh người dùng và quy tắc ghi nhận impression khác nhau. Search thường gắn với truy vấn cụ thể. Discover chủ động đề xuất nội dung theo mối quan tâm của người dùng. Google News có các luồng tin và cách tổ chức nội dung riêng. Vì vậy, cùng một URL có thể có kết quả rất khác giữa các nguồn.

Nếu gộp tất cả thành một dòng “Google organic”, báo cáo sẽ che mất câu trả lời quan trọng: traffic giảm vì bài ít được hiển thị trên Google News, vì thứ hạng trong Search thay đổi, vì Discover phân phối ít hơn, hay vì người đọc vẫn nhìn thấy bài nhưng ít nhấp hơn?

Mục tiêu đo lường là xác định đúng nguồn tạo ra lượt hiển thị và lượt nhấp, sau đó nối dữ liệu đó với hành vi trên website. Không nên dùng một chỉ số tổng hợp để thay thế việc phân tích từng bề mặt.

## 2. Bản đồ các bề mặt Google

Trước khi mở báo cáo, hãy thống nhất tên nguồn và báo cáo tương ứng.

| Nguồn hiển thị | Người đọc gặp bài ở đâu? | Báo cáo Search Console cần dùng | Dữ liệu chính |
|---|---|---|---|
| Google News | news.google.com và ứng dụng Google News trên Android/iOS | Google News performance | Clicks, impressions, average CTR; phân tích theo trang, quốc gia, ngày, thiết bị và Google News appearance |
| News trong Google Search | Thẻ News và giao diện kết quả tìm kiếm tin tức trong Google Search | Search results, Search type = News | Clicks, impressions, CTR, average position; có thể phân tích truy vấn, trang, quốc gia, thiết bị và search appearance |
| Google Discover | Luồng nội dung Discover trên thiết bị người dùng | Discover performance | Clicks, impressions, CTR; phân tích theo trang, quốc gia, ngày và Discover appearance |
| Web Search | Kết quả Web thông thường trong Google Search | Search results, Search type = Web | Clicks, impressions, CTR, average position và các chiều truy vấn, trang, quốc gia, thiết bị |

Điểm dễ nhầm nhất là tên bộ lọc News trong Search Console. Bộ lọc Search type = News của báo cáo Search results đo lượt truy cập từ thẻ News và giao diện kết quả tìm kiếm tin tức trong Google Search. Nó không đo lượt truy cập từ news.google.com hoặc ứng dụng Google News. Hai nguồn này nằm trong báo cáo Google News performance riêng.

Discover cũng có báo cáo riêng. Một bài xuất hiện trong Discover không vì thế mà trở thành traffic Google News hoặc Search. Khi làm dashboard, hãy lưu bề mặt hiển thị thành một chiều dữ liệu độc lập.

## 3. Google News performance đo những gì?

Báo cáo Google News performance trong Search Console ghi nhận hiệu suất trên news.google.com và ứng dụng Google News cho Android, iOS. Báo cáo không bao gồm thẻ News trong Google Search. Báo cáo có thể không xuất hiện nếu property chưa đạt lượng impressions cần thiết; Google không công bố trong tài liệu báo cáo một ngưỡng số cố định để người quản trị tự áp dụng.

Ba chỉ số chính là:

- **Clicks:** số lượt nhấp từ Google News dẫn người dùng tới property.
- **Impressions:** số lần liên kết tới website được nhìn thấy trên Google News. Với báo cáo này, liên kết phải được cuộn vào vùng nhìn thấy mới được tính impression. Cuộn đi rồi quay lại hoặc chuyển trang rồi quay lại trong cùng phiên không tạo thêm impression cho cùng kết quả.
- **Average CTR:** clicks chia cho impressions. Nếu một dòng không có impressions, CTR được hiển thị bằng dấu gạch ngang vì không thể chia cho 0.

Báo cáo cho phép nhóm dữ liệu theo các chiều sau:

- **Page:** URL canonical của trang được hiển thị.
- **Country:** quốc gia nơi nội dung được xem hoặc nhấp.
- **Dates:** ngày, tuần hoặc tháng.
- **Device:** loại thiết bị mà mục Google News được xem.
- **Google News appearance:** loại kết quả hoặc tính năng hiển thị. Một giá trị được tài liệu nêu rõ là News Showcase, dành cho bài xuất hiện trong bảng News Showcase do nhà xuất bản tuyển chọn.

Google News performance không cung cấp truy vấn tìm kiếm và không có average position. Không nên cố suy ra từ báo cáo này người đọc đã gõ từ khóa nào hoặc bài đứng ở vị trí thứ mấy. Nếu cần phân tích truy vấn và vị trí cho thẻ News trong Google Search, chuyển sang Search results với Search type = News.

Search Console gộp dữ liệu Google News từ news.google.com và ứng dụng Android/iOS trong cùng báo cáo. Chiều Device cho biết loại thiết bị, không phải một chiều phân tách chính xác giữa website Google News và ứng dụng. Vì vậy, không được diễn giải số liệu mobile là số liệu riêng của ứng dụng.

## 4. Tách News trong Search khỏi Google News

Mở Search Console, chọn property chứa URL canonical của bài, rồi mở Performance > Search results. Tại bộ lọc Search type, chọn News.

Báo cáo này đo kết quả trong thẻ News của Google Search và giao diện kết quả tìm kiếm tin tức. Nó có các chỉ số Search thông thường:

- Clicks: lượt nhấp từ kết quả Search dẫn tới website.
- Impressions: số lần kết quả được ghi nhận xuất hiện theo quy tắc của Search.
- CTR: clicks chia cho impressions.
- Average position: vị trí trung bình của kết quả cao nhất từ property hoặc URL, tùy cách nhóm dữ liệu.

Các tab truy vấn, trang, quốc gia, thiết bị, search appearance và ngày giúp trả lời những câu hỏi mà báo cáo Google News không trả lời được:

- Truy vấn nào mang lại impressions hoặc clicks?
- Trang nào nhận traffic từ thẻ News?
- Một nhóm chủ đề hoặc URL giảm vị trí hay giảm CTR?
- Thị trường hoặc thiết bị nào thay đổi mạnh?
- Kết quả giảm trên nhiều truy vấn hay chỉ ở một nhóm truy vấn?

Khi cần phân biệt traffic News với Web Search thông thường, giữ nguyên khoảng ngày và property, sau đó đổi Search type từ News sang Web. Không cộng hai nhóm rồi gọi toàn bộ là “Google News”. Đây là hai loại kết quả khác nhau, dù cùng nằm trong Google Search.

## 5. Tách Discover khỏi hai nguồn News

Discover là luồng thẻ nội dung được hiển thị dựa trên mối quan tâm của người dùng. Người dùng không nhất thiết nhập truy vấn trước khi nhìn thấy bài. Vì cách phân phối này khác Search, Discover có thể biến động mạnh hơn theo chủ đề, thời điểm và mức độ quan tâm.

Mở Performance > Discover trong Search Console. Báo cáo cung cấp clicks, impressions và CTR. Có thể nhóm dữ liệu theo trang, quốc gia, ngày và Discover appearance. Discover không có average position hoặc danh sách truy vấn tương đương báo cáo Search.

Discover performance chỉ xuất hiện khi property đạt mức impressions tối thiểu trong khoảng thời gian được Google quy định. Từng dòng trang cũng cần đạt ngưỡng impressions để xuất hiện trong bảng. Dữ liệu của các dòng dưới ngưỡng vẫn được tính vào tổng của website, nên tổng biểu đồ có thể lớn hơn tổng các dòng nhìn thấy trong bảng.

Impression Discover được tính khi thẻ được cuộn vào vùng nhìn thấy. Một kết quả chỉ được tính một lần trong mỗi phiên, kể cả khi người dùng cuộn qua rồi quay lại. Click được tính khi người dùng nhấn vào thẻ để mở nội dung; thao tác chia sẻ hoặc hành động khác không được tính là click.

Khi so sánh Discover với Google News, hãy nhớ rằng đây là hai báo cáo, hai cơ chế phân phối và hai cách tính impression riêng. Một bài có thể tăng Discover trong khi Google News giảm, hoặc ngược lại.

## 6. Hiểu đúng clicks, impressions, CTR và position

### Clicks

Click trong Search Console là lượt tương tác đưa người dùng từ một bề mặt Google tới nội dung của website theo quy tắc của loại kết quả đó. Click không đồng nghĩa với một phiên GA4, một người dùng duy nhất hoặc một lượt đọc có tương tác. Người dùng có thể nhấp nhưng trang không tải xong, phiên không được ghi nhận, hoặc hệ thống phân tích không nhận được dữ liệu.

### Impressions

Impression không có cùng điều kiện hiển thị ở mọi bề mặt:

| Bề mặt | Điều kiện impression cần nhớ |
|---|---|
| Google News | Liên kết phải được cuộn vào vùng nhìn thấy; cuộn đi rồi quay lại trong cùng phiên không tạo thêm impression cho cùng kết quả |
| News trong Google Search | Các liên kết trên trang kết quả hiện tại được tính theo quy tắc trang kết quả; không cần cuộn tới liên kết như thẻ trong luồng cuộn vô hạn |
| Discover | Thẻ phải được cuộn vào vùng nhìn thấy; cùng một kết quả chỉ được tính một lần trong một phiên |

Do quy tắc khác nhau, impressions của Google News, Search News và Discover không phải ba đại lượng có cùng cách đo. Không cộng chúng để tuyên bố có bao nhiêu người duy nhất đã tiếp cận nội dung. Impression là số lần hiển thị được ghi nhận, không phải số người.

### CTR

CTR cho biết tỷ lệ clicks trên impressions:

~~~text
CTR (%) = Clicks / Impressions × 100
~~~

CTR cần được tính riêng theo từng bề mặt. Không lấy trung bình cộng CTR của các URL hoặc các nguồn để tạo ra một CTR chung. Khi tổng hợp nhiều dòng trong cùng một bề mặt, dùng tổng clicks chia tổng impressions:

~~~text
CTR tổng hợp = SUM(Clicks) / SUM(Impressions) × 100
~~~

Không nên tạo “Google CTR” bằng cách gộp impressions của Google News, Search News và Discover, vì cách ghi nhận impression giữa các bề mặt khác nhau. Một con số gộp như vậy khó giải thích và có thể làm sai quyết định.

### Average position

Average position chỉ có trong báo cáo Search results. Đây là trung bình vị trí của kết quả cao nhất từ website hoặc URL trong các lần hiển thị được ghi nhận. Nó không phải thứ hạng cố định mà mọi người dùng đều nhìn thấy. Vị trí có thể thay đổi theo truy vấn, quốc gia, thiết bị, thời điểm và ngữ cảnh tìm kiếm.

Google News performance và Discover performance không có average position. Không điền 0, không ước lượng vị trí từ thứ tự trong ứng dụng, và không đưa một giá trị position giả định vào dashboard cho hai nguồn này.

## 7. Canonical URL quyết định nơi dữ liệu được ghi nhận

Trong báo cáo Google News, dữ liệu theo trang được gán cho URL canonical mà Google chọn, không nhất thiết là URL cuối cùng mà trình duyệt mở sau khi nhấp. Nếu nhiều URL là bản trùng lặp, dữ liệu có thể tập trung vào URL canonical; các URL trùng lặp có thể hiển thị 0 clicks và 0 impressions.

Điều này ảnh hưởng trực tiếp tới việc đối chiếu dashboard biên tập. Ví dụ, CMS tạo URL có tham số theo chiến dịch, phiên bản mobile và URL bài viết chuẩn. Nếu nhóm phân tích chỉ lọc URL tham số hoặc URL redirect, có thể kết luận nhầm rằng bài không có traffic.

Khi một bài không xuất hiện trong bảng:

1. Kiểm tra property đang xem có chứa URL canonical hay không.
2. Dùng URL Inspection để xem Google-selected canonical.
3. Kiểm tra trang có bị chuyển hướng, trùng lặp hoặc được khai báo canonical sang URL khác không.
4. Đối chiếu đúng URL canonical trong báo cáo và trong dữ liệu GA4.
5. Kiểm tra ngưỡng hiển thị của báo cáo và giới hạn số dòng trước khi kết luận dữ liệu bằng 0.

URL Inspection giúp kiểm tra trạng thái crawl, fetch, indexing và canonical của URL trong Google Search. Kết quả “URL is on Google” không bảo đảm trang sẽ xuất hiện trên Google News hoặc Discover; nó chỉ cung cấp thông tin về trạng thái trang trong hệ thống Search.

## 8. Thiết lập quy trình lấy dữ liệu

### Bước 1: Chọn đúng property

Chọn Domain property hoặc URL-prefix property bao phủ URL canonical cần đo. Nếu website dùng nhiều subdomain, CDN hoặc host ảnh riêng, hãy xác định property nào thực sự chứa URL đích. Search Console chỉ hiển thị dữ liệu cho các liên kết dẫn tới property đang xem.

### Bước 2: Lấy dữ liệu Google News

1. Mở Performance > Google News.
2. Chọn cùng khoảng ngày với các báo cáo sẽ đối chiếu.
3. Chọn clicks, impressions và CTR.
4. Nhóm lần lượt theo Page, Country, Device, Dates và Google News appearance.
5. Dùng bộ lọc Page để xem một URL hoặc một nhóm URL.
6. Nếu muốn phân tích News Showcase, lọc Google News appearance theo News Showcase.
7. Xuất dữ liệu để lưu lại snapshot phục vụ so sánh.

Không thấy báo cáo Google News không đồng nghĩa với việc website không có traffic. Property có thể chưa đạt ngưỡng impressions để báo cáo xuất hiện. Cần ghi trạng thái là “chưa đủ dữ liệu báo cáo” thay vì tự ghi 0.

### Bước 3: Lấy dữ liệu News trong Search

1. Mở Performance > Search results.
2. Đặt Search type = News.
3. Chọn khoảng ngày trùng với báo cáo Google News.
4. Lấy clicks, impressions, CTR và average position.
5. Nhóm theo Queries, Pages, Countries, Devices và Dates.
6. Lưu lại các truy vấn và trang có thay đổi lớn.

Sau đó đổi Search type = Web để có đường cơ sở cho kết quả Web thông thường. Giữ các bộ lọc còn lại giống nhau để phép so sánh không bị lệch.

### Bước 4: Lấy dữ liệu Discover

1. Mở Performance > Discover.
2. Chọn cùng khoảng ngày.
3. Lấy clicks, impressions và CTR.
4. Nhóm theo Page, Country, Dates và Discover appearance.
5. Ghi nhận những trang hoặc nhóm chủ đề thay đổi lớn.

### Bước 5: Chuẩn hóa trước khi tổng hợp

Trước khi đưa dữ liệu vào bảng tính hoặc dashboard, thống nhất:

- Múi giờ và định nghĩa ngày báo cáo.
- Khoảng ngày so sánh.
- Property và URL canonical.
- Cách chuẩn hóa URL, gồm chữ hoa/thường, dấu gạch, tham số và dấu / cuối.
- Nhãn bề mặt: Google News, Search News, Discover, Search Web.
- Quy tắc xử lý dòng thiếu dữ liệu hoặc dưới ngưỡng.
- Đơn vị phân tích: URL, nhóm bài, chuyên mục, tác giả, thị trường hoặc thiết bị.

Không thay đổi nhiều định nghĩa giữa các kỳ báo cáo. Nếu dashboard đổi quy tắc chuẩn hóa URL hoặc property, hãy ghi lại ngày thay đổi để người đọc không hiểu nhầm biến động do dữ liệu.

## 9. Mô hình dữ liệu đề xuất cho dashboard

Một bảng dữ liệu chuẩn có thể dùng các trường sau:

| Trường | Ý nghĩa | Ghi chú |
|---|---|---|
| date | Ngày ghi nhận | Lưu rõ múi giờ; dữ liệu ngày của các báo cáo thường theo Pacific Time |
| surface | Bề mặt Google | Google News, Search News, Discover hoặc Search Web |
| canonical_url | URL được ghi nhận | Chuẩn hóa về URL canonical |
| country | Quốc gia | Dùng mã hoặc tên thống nhất |
| device | Thiết bị | Chỉ lưu khi báo cáo có chiều này |
| appearance | Loại hiển thị | Google News appearance hoặc Discover appearance |
| query | Truy vấn | Chỉ dùng với Search results khi dữ liệu có sẵn |
| clicks | Lượt nhấp | Không gọi là người dùng duy nhất |
| impressions | Lượt hiển thị | Hiểu theo quy tắc của từng surface |
| ctr | Tỷ lệ nhấp | Tính từ tổng clicks và impressions |
| average_position | Vị trí trung bình | Chỉ áp dụng cho Search results |
| article_id | Mã bài trong CMS | Dùng để nối URL canonical với dữ liệu biên tập |
| publish_time | Thời điểm xuất bản | Lấy từ CMS hoặc hệ thống biên tập, không suy ra từ ngày GSC |
| topic | Nhóm chủ đề | Dùng taxonomy thống nhất |

Trong mô hình dữ liệu, average_position nên để trống hoặc null cho Google News và Discover. Không dùng 0 vì 0 có thể bị hiểu là một giá trị đo thực tế.

Nếu một URL xuất hiện trên nhiều bề mặt, lưu nhiều dòng với cùng canonical_url nhưng khác surface. Không ghi đè số liệu của bề mặt này bằng số liệu của bề mặt kia.

## 10. Chọn KPI và công thức

### CTR theo bề mặt

~~~text
CTR_surface = SUM(clicks của surface) / SUM(impressions của surface) × 100
~~~

Đây là cách tính phù hợp khi tổng hợp nhiều URL trong cùng một bề mặt. Tránh lấy trung bình CTR từng bài vì bài có 10 impressions và bài có 100.000 impressions không có trọng số tương đương.

### Tỷ trọng clicks theo bề mặt

~~~text
Click share_surface = Clicks_surface / SUM(Clicks của nhóm surface đang phân tích) × 100
~~~

Mẫu số phải được định nghĩa rõ. Ví dụ, nếu muốn xem tỷ trọng trong bốn nguồn Google, mẫu số gồm Google News, Search News, Discover và Search Web. Đây là tỷ trọng lượt nhấp được ghi nhận, không phải tỷ trọng người dùng duy nhất.

### Mức thay đổi giữa hai kỳ

~~~text
Change (%) = (Giá trị kỳ hiện tại - Giá trị kỳ trước) / Giá trị kỳ trước × 100
~~~

Nếu kỳ trước bằng 0, không tính phần trăm thay đổi theo công thức trên. Hãy ghi “không có cơ sở so sánh” hoặc trình bày chênh lệch tuyệt đối.

### Impressions trên mỗi bài đủ điều kiện

~~~text
Impressions/article = Tổng impressions của cohort / Số bài trong cohort
~~~

Chỉ số này hữu ích khi số lượng bài xuất bản giữa hai kỳ khác nhau. Cohort phải có tiêu chí rõ ràng, chẳng hạn bài xuất bản trong cùng tuần, cùng chuyên mục và cùng khoảng tuổi bài. Không chia impressions cho tổng số URL trong CMS nếu tập URL đó gồm trang không phải bài báo hoặc bài không thuộc phạm vi phân tích.

### Chỉ số kinh doanh

Search Console không đo trực tiếp thời gian đọc, lượt đăng ký, doanh thu quảng cáo, lượt đăng ký nhận bản tin hoặc chuyển đổi. Những chỉ số này cần lấy từ GA4 hoặc hệ thống phân tích sản phẩm, quảng cáo và subscription. Hãy giữ nguồn dữ liệu và định nghĩa KPI riêng biệt.

## 11. Ví dụ tính toán và diễn giải

Giả sử một tòa soạn so sánh hai kỳ có độ dài bằng nhau. Số liệu dưới đây chỉ là dữ liệu minh họa.

| Bề mặt | Kỳ trước: Impressions | Kỳ trước: Clicks | CTR kỳ trước | Kỳ này: Impressions | Kỳ này: Clicks | CTR kỳ này |
|---|---:|---:|---:|---:|---:|---:|
| Google News | 150.000 | 12.000 | 8,0% | 100.000 | 8.000 | 8,0% |
| Search News | 100.000 | 5.000 | 5,0% | 130.000 | 6.500 | 5,0% |
| Discover | 300.000 | 9.000 | 3,0% | 330.000 | 9.900 | 3,0% |
| Search Web | 200.000 | 10.000 | 5,0% | 210.000 | 10.500 | 5,0% |

Tính riêng Google News:

- Impressions giảm từ 150.000 xuống 100.000, tương đương giảm 33,3%.
- Clicks giảm từ 12.000 xuống 8.000, tương đương giảm 33,3%.
- CTR giữ ở mức 8,0%.

Trong khi đó, Search News tăng 30% impressions và clicks; Discover tăng 10%; Search Web tăng 5%. Tổng clicks của bốn bề mặt giảm từ 36.000 xuống 34.900, tức giảm khoảng 3,1%.

Diễn giải đúng là Google News giảm phân phối hoặc giảm cơ hội hiển thị trong kỳ này, còn các bề mặt khác tăng một phần và bù lại phần lớn mức giảm. Vì CTR Google News ổn định, dữ liệu chưa cho thấy người dùng ít nhấp hơn khi đã nhìn thấy kết quả. Không nên kết luận ngay rằng tiêu đề Google News kém hấp dẫn. Cần tiếp tục xem nhóm trang, quốc gia, thiết bị, loại hiển thị, số bài xuất bản và biến động chủ đề.

Không cộng impressions của bốn dòng để tuyên bố có tổng số người tiếp cận. Các bề mặt có quy tắc impression khác nhau và một người có thể nhìn thấy cùng bài ở nhiều bề mặt. Có thể cộng clicks để mô tả tổng lượt nhấp được ghi nhận trong phạm vi đã định nghĩa, nhưng không gọi kết quả đó là số người dùng duy nhất.

## 12. Đối chiếu Search Console với GA4

Search Console và GA4 trả lời hai câu hỏi khác nhau:

| Công cụ | Câu hỏi chính | Chỉ số tiêu biểu |
|---|---|---|
| Search Console | Nội dung được hiển thị và được nhấp trên bề mặt Google như thế nào? | Impressions, clicks, CTR, average position ở Search |
| GA4 | Sau khi người dùng tới website, họ tạo phiên và thực hiện hành động gì? | Sessions, engaged sessions, engagement rate, key events/conversions, revenue nếu đã cấu hình |

Không yêu cầu clicks trong Search Console phải bằng sessions trong GA4. Một click có thể không tạo phiên được ghi nhận nếu trang tải lỗi, người dùng rời đi trước khi mã phân tích chạy, consent không cho phép ghi nhận, chuyển hướng gặp vấn đề hoặc trình duyệt chặn request. Ngược lại, GA4 có thể ghi nhận phiên từ nguồn khác hoặc theo cách phân bổ nguồn khác với cách nhóm dữ liệu trong Search Console.

Khi đối chiếu, thực hiện theo thứ tự:

1. Dùng cùng khoảng ngày và kiểm tra múi giờ của hai hệ thống.
2. Đối chiếu landing page với URL canonical, không chỉ so URL có tham số.
3. Trong GA4, xem báo cáo Traffic acquisition với Session source / medium và landing page.
4. Kiểm tra các giá trị referrer/source thực tế đang xuất hiện trong property; không giả định mọi lượt từ Google News đều được gắn một chuỗi source duy nhất.
5. Phân đoạn theo quốc gia và thiết bị nếu lượng dữ liệu đủ lớn.
6. Sau khi xác định phiên, mới xem engaged sessions, key events, subscription hoặc doanh thu.

Search Console ghi nhận lượt nhấp trên bề mặt Google. GA4 ghi nhận hành vi sau khi người dùng vào website. Tỷ lệ sessions/clicks có thể dùng như một chỉ báo vận hành để tìm sai lệch, nhưng không phải tỷ lệ chuyển đổi chuẩn giữa hai hệ thống và không nên dùng một ngưỡng cố định cho mọi website.

Đặc biệt, tài liệu Google News performance nêu rằng thao tác vuốt từ bài này sang bài khác trong ứng dụng và thông báo không được tính vào clicks hoặc impressions của báo cáo. Do đó, số liệu từ hệ thống analytics có thể có những lượt truy cập không đối chiếu được trực tiếp với báo cáo Google News.

## 13. Chẩn đoán theo mẫu biến động

| Dấu hiệu quan sát | Giả thuyết cần kiểm tra | Bước kiểm tra tiếp theo |
|---|---|---|
| Google News impressions giảm, CTR gần như ổn định; Search News và Discover ổn định | Cơ hội hiển thị trên Google News giảm hoặc cơ cấu bài được phân phối thay đổi | Phân đoạn theo page, country, device, Google News appearance; kiểm tra số bài xuất bản, chủ đề và thời điểm |
| Google News impressions ổn định nhưng clicks và CTR giảm | Người dùng nhìn thấy liên kết nhưng ít chọn hơn | Xem nhóm bài, thiết bị, quốc gia, tiêu đề, ảnh đại diện và mức khớp giữa thông tin hiển thị với nội dung |
| Google News clicks ổn định nhưng GA4 sessions giảm | Có thể có vấn đề đo lường, tải trang hoặc chuyển hướng | Kiểm tra source/medium thực tế, landing page, consent, tag, redirect, lỗi tải trang và thay đổi cấu hình GA4 |
| Search News giảm nhưng Google News ổn định | Thay đổi tập truy vấn hoặc hiệu suất trong thẻ News của Search | Xem Queries, Pages, average position, CTR, quốc gia và thiết bị trong Search type = News |
| Discover giảm nhưng Google News ổn định | Biến động riêng của luồng đề xuất theo sở thích | Xem Discover appearance, cohort bài, chủ đề, ngày xuất bản và quốc gia; không ghi nhận thành suy giảm Google News |
| Cả Google News, Search News, Discover và Search Web cùng giảm | Có thể là nhu cầu chủ đề giảm, thay đổi sản lượng bài, vấn đề kỹ thuật hoặc vấn đề toàn website | Kiểm tra baseline, lịch xuất bản, indexing, crawl, canonical, server, manual action và xu hướng thị trường |
| Bài có traffic trong GA4 nhưng không thấy trong bảng Google News | Có thể URL được gán sang canonical khác, dữ liệu dưới ngưỡng hoặc nguồn traffic không phải Google News | Kiểm tra canonical, property, landing page, referrer và phạm vi báo cáo |

Các dấu hiệu trên chỉ tạo giả thuyết. Một báo cáo giảm impressions không tự chứng minh nguyên nhân là thuật toán, chất lượng nội dung, ảnh đại diện hoặc chính sách. Cần dùng phân đoạn và dữ liệu kiểm chứng để loại trừ các nguyên nhân khác.

## 14. Đi sâu từ nguồn xuống từng bài

Sau khi phát hiện bề mặt giảm, hãy phân tích theo từng lớp thay vì sửa hàng loạt:

### Lớp 1: Thị trường và thiết bị

Xác định biến động tập trung ở quốc gia, ngôn ngữ hoặc thiết bị nào. Nếu chỉ một thị trường giảm, kiểm tra chủ đề, mùa vụ, lịch sự kiện, độ phủ biên tập và mức phù hợp của nội dung với độc giả tại thị trường đó. Nếu chỉ mobile giảm, kiểm tra trải nghiệm mobile và cách trang hiển thị trên thiết bị nhỏ.

### Lớp 2: Nhóm bài và chủ đề

Chia bài thành các nhóm có ý nghĩa: tin nóng, tin cập nhật, phân tích, hướng dẫn, evergreen, địa phương, thể thao, tài chính hoặc các nhóm chuyên mục của tòa soạn. So sánh cùng loại bài với cùng khoảng tuổi bài. Một kỳ có nhiều bài về sự kiện lớn có thể có impressions cao hơn kỳ ít sự kiện, dù chất lượng kỹ thuật không đổi.

### Lớp 3: URL và canonical

Xác định bài nào mất impressions, bài nào giữ ổn định, bài nào nhận traffic thay thế. Kiểm tra canonical, redirect, trạng thái indexing, khả năng crawl, phản hồi máy chủ và nội dung mà Google có thể truy cập. Với bài cập nhật liên tục, bảo đảm URL chuẩn và cách ghi nhận thời điểm cập nhật nhất quán.

### Lớp 4: Bao bì biên tập

Nếu impressions ổn định nhưng CTR giảm, kiểm tra tiêu đề, ảnh, mô tả và tính rõ ràng của nội dung được giới thiệu. Tiêu đề phải phản ánh đúng nội dung; tránh phóng đại hoặc tạo kỳ vọng không được bài viết đáp ứng. Không đổi tiêu đề chỉ để tăng CTR khi vấn đề thực tế là nội dung không còn phù hợp với nhu cầu độc giả.

### Lớp 5: Hành vi sau nhấp

Nếu clicks ổn định nhưng engaged sessions hoặc chuyển đổi giảm, phân tích trải nghiệm trên trang: tốc độ tải, quảng cáo che nội dung, lỗi giao diện, nội dung thiếu thông tin, liên kết nội bộ, paywall và luồng đăng ký. Lúc này, vấn đề có thể nằm sau lượt nhấp chứ không phải ở khả năng được hiển thị.

## 15. Phân biệt biến động phân phối và biến động nhu cầu

Impressions giảm có thể xảy ra vì Google hiển thị ít hơn, nhưng cũng có thể vì nhu cầu với chủ đề giảm hoặc tòa soạn xuất bản ít nội dung liên quan. Hai tình huống này cần cách xử lý khác nhau.

Để phân biệt, hãy kết hợp:

- **Sản lượng:** số bài đủ điều kiện trong từng chủ đề và từng ngày.
- **Tuổi bài:** số giờ hoặc ngày từ lúc xuất bản đến lúc đo.
- **Nhu cầu:** xu hướng tìm kiếm và mức quan tâm tới sự kiện trong cùng thời gian.
- **Cơ cấu:** tỷ trọng tin nóng, tin thường, evergreen và các chuyên mục.
- **Độ phủ:** số bài có impressions và số bài không có dữ liệu trong từng cohort.
- **Hiệu suất:** impressions/bài, clicks/bài và CTR theo bề mặt.

Không so sánh một tuần có sự kiện lớn với một tuần bình thường chỉ bằng tổng clicks. Hãy so sánh các ngày tương đương, cùng loại nội dung hoặc cùng cohort bài. Nếu sản lượng bài giảm 40% mà impressions giảm 25%, impressions trên mỗi bài có thể đã tăng; kết luận từ tổng impressions đơn lẻ sẽ sai.

## 16. Chọn khoảng thời gian và xử lý độ trễ

Google News performance mặc định hiển thị ba tháng gần nhất và cho phép thay đổi date range. Có thể chọn mức giờ, ngày, tuần hoặc tháng:

- **24 giờ:** dùng để theo dõi diễn biến gần thời gian thực. Dữ liệu theo giờ hiển thị theo múi giờ local của trình duyệt và có thể là preliminary.
- **Ngày:** phù hợp để phát hiện spike hoặc dip, nhưng phải chờ ngày hoàn chỉnh.
- **Tuần:** làm mượt biến động từng ngày và phù hợp để xem xu hướng ngắn hạn.
- **Tháng:** phù hợp để nhìn xu hướng dài hơn và giảm ảnh hưởng của dao động cuối tuần.

Trong các chế độ không phải 24 giờ, ngày của báo cáo Google News được tính theo Pacific Time. Nếu dashboard nội bộ dùng giờ Việt Nam, ranh giới ngày có thể không trùng nhau. Hãy chuẩn hóa múi giờ hoặc ghi rõ hai hệ thống đang dùng múi giờ nào.

Google cho biết dữ liệu mới nhất có thể là preliminary và thay đổi trong vài giờ tiếp theo. Thông thường dữ liệu được thu thập sẽ có trong Search Console sau khoảng 2–3 ngày; hai ngày gần nhất có thể vẫn là preliminary. Khi đánh giá kết quả cuối kỳ, dùng ngày hoàn chỉnh và lưu lại thời điểm trích xuất.

Đối với tin nóng, có thể xem báo cáo 24 giờ để theo dõi nhịp tăng giảm, nhưng không dùng dữ liệu preliminary làm số liệu chốt. Đối với đánh giá tuần hoặc tháng, so sánh những khoảng thời gian có độ dài và cơ cấu ngày tương đương.

## 17. Những giới hạn của bảng và tổng số

Không phải lúc nào tổng trong biểu đồ cũng bằng tổng các dòng trong bảng. Một số nguyên nhân thường gặp:

- Bảng có giới hạn tối đa 1.000 dòng; các dòng ngoài giới hạn không được hiển thị.
- Dữ liệu có thể được tổng hợp theo property ở biểu đồ nhưng theo page ở bảng.
- Bộ lọc URL và các tổ hợp nhóm dữ liệu có thể khiến kết quả bị cắt ngưỡng khác nhau.
- Một số ngày hoặc dòng dữ liệu có giá trị thấp không được hiển thị riêng trong bảng hoặc biểu đồ, dù vẫn có thể được tính vào tổng.
- Dữ liệu mới có thể đang preliminary.

Vì vậy, không cộng tất cả dòng đang nhìn thấy trong bảng rồi coi đó là tổng đầy đủ của property. Dùng tổng trên biểu đồ cho tổng kỳ khi tài liệu báo cáo xác định đó là tổng chính xác của khoảng ngày; dùng bảng để phân tích các nhóm được hiển thị. Khi xuất dữ liệu, ghi lại bộ lọc, cách nhóm và thời điểm xuất.

Trong Search results, việc nhóm theo property và nhóm theo page cũng cho kết quả khác nhau. Khi một property xuất hiện nhiều lần trong cùng một kết quả tìm kiếm, tổng theo property có thể chỉ tính một impression, trong khi tổng theo page ghi nhận từng URL riêng. Vì thế, chart total và page table total không nhất thiết khớp.

## 18. Quy trình theo dõi định kỳ cho đội SEO và biên tập

### Hằng ngày

- Theo dõi báo cáo 24 giờ để phát hiện thay đổi bất thường ở bài đang có sự kiện.
- Ghi nhận thời điểm trích xuất và đánh dấu dữ liệu preliminary.
- Kiểm tra một số URL trọng yếu nếu clicks giảm đột ngột.
- Đối chiếu sự kiện biên tập, thay đổi URL hoặc sự cố kỹ thuật cùng thời điểm.

### Hằng tuần

- So sánh tuần vừa qua với tuần trước hoặc tuần tương đương.
- Tách Google News, Search News, Discover và Search Web.
- Xem page, country, device và appearance cho từng bề mặt.
- Xác định nhóm bài đóng góp phần lớn vào tăng giảm.
- Đối chiếu GA4 để xem lượt nhấp có chuyển thành phiên và hành vi mong muốn không.
- Ghi lại giả thuyết, bằng chứng và hành động tiếp theo.

### Hằng tháng

- So sánh xu hướng theo chuyên mục, thị trường, thiết bị và loại bài.
- Tính impressions/bài và clicks/bài theo cohort.
- Đánh giá đóng góp của từng bề mặt vào lượt nhấp và chuyển đổi.
- Kiểm tra thay đổi canonical, cấu trúc URL, template, tracking và property.
- Cập nhật định nghĩa dashboard nếu quy trình đo lường thay đổi.

### Khi có traffic drop lớn

1. Xác nhận ngày bắt đầu và độ lớn của thay đổi.
2. Tách từng bề mặt Google.
3. Xác định thay đổi nằm ở impressions, clicks, CTR hay average position.
4. Phân đoạn theo page, country, device, query và appearance khi báo cáo hỗ trợ.
5. Đối chiếu lịch xuất bản, sự kiện, thay đổi website và dữ liệu analytics.
6. Kiểm tra canonical, crawl, fetch, indexing và các cảnh báo liên quan.
7. Viết giả thuyết có thể kiểm chứng, chỉ thay đổi một nhóm yếu tố trong mỗi lần thử.
8. Đặt thời gian đánh giá lại và lưu kết quả vào decision log.

## 19. Mẫu dashboard quản trị

Một dashboard vận hành nên có ba lớp.

### Lớp tổng quan theo bề mặt

| Surface | Clicks | Impressions | CTR | Average position | Thay đổi clicks | Trạng thái dữ liệu |
|---|---:|---:|---:|---:|---:|---|
| Google News | Có | Có | Có | Không áp dụng | So với kỳ trước | Đủ dữ liệu / chưa đủ dữ liệu |
| Search News | Có | Có | Có | Có | So với kỳ trước | Có dữ liệu |
| Discover | Có | Có | Có | Không áp dụng | So với kỳ trước | Đủ dữ liệu / chưa đủ dữ liệu |
| Search Web | Có | Có | Có | Có | So với kỳ trước | Có dữ liệu |

### Lớp nội dung

Theo dõi URL canonical, mã bài, chuyên mục, tác giả, thời điểm xuất bản, tuổi bài, topic và surface. Lớp này trả lời bài nào tạo ra thay đổi.

### Lớp hành vi và giá trị

Nối clicks từ Search Console với sessions, engaged sessions, key events, đăng ký, subscription hoặc doanh thu trong GA4 và hệ thống kinh doanh. Giữ rõ nguồn và định nghĩa từng chỉ số để tránh hiểu sessions là clicks hoặc impressions là người dùng.

Dashboard nên có bộ lọc kỳ hiện tại/kỳ so sánh, country, device, topic và nhóm tuổi bài. Nếu property chưa đủ ngưỡng cho một báo cáo, hiển thị “chưa đủ dữ liệu” thay vì một ô 0 gây hiểu lầm.

## 20. Những lỗi diễn giải thường gặp

1. **Dùng Search type = News để đại diện cho toàn bộ Google News.** Bộ lọc này đo thẻ News trong Google Search, không đo news.google.com và ứng dụng Google News.
2. **Gộp Discover vào Google News.** Discover là bề mặt riêng, có báo cáo và cách phân phối riêng.
3. **Cộng impressions giữa các bề mặt để tính reach.** Impression không phải người dùng duy nhất và quy tắc đếm khác nhau.
4. **So sánh CTR giữa các bề mặt như thể cùng điều kiện.** Điều kiện ghi nhận impression khác nhau; hãy phân tích CTR theo từng nguồn.
5. **Dùng average position cho Google News hoặc Discover.** Hai báo cáo này không có chỉ số position.
6. **Lấy trung bình cộng CTR của từng bài.** Dùng tổng clicks chia tổng impressions trong cùng bề mặt.
7. **Đòi Search Console clicks phải bằng GA4 sessions.** Hai công cụ đo các bước khác nhau trong hành trình.
8. **Xem báo cáo không xuất hiện là traffic bằng 0.** Có thể property chưa đạt ngưỡng impressions.
9. **Chỉ nhìn tổng biểu đồ hoặc tổng bảng.** Cách nhóm property/page, giới hạn 1.000 dòng và ngưỡng hiển thị có thể tạo chênh lệch.
10. **Bỏ qua canonical URL.** Dữ liệu có thể được gán vào URL khác với URL mà nhóm biên tập đang lọc.
11. **So sánh ngày theo hai múi giờ khác nhau.** Ranh giới ngày có thể lệch, nhất là với tin nóng.
12. **Kết luận từ dữ liệu preliminary.** Số liệu gần nhất có thể thay đổi khi Google hoàn tất xử lý.
13. **Sửa tiêu đề ngay khi impressions giảm.** Nếu CTR ổn định nhưng impressions giảm, trước tiên cần kiểm tra cơ hội hiển thị, sản lượng và cơ cấu bài.
14. **Quy mọi thay đổi cho thuật toán.** Nhu cầu chủ đề, mùa vụ, lịch xuất bản, kỹ thuật và cách đo lường đều có thể ảnh hưởng.

## 21. Bài tập thực hành

Một website tin tức có dữ liệu trong hai tuần liên tiếp như sau:

| Bề mặt | Tuần A: Clicks | Tuần A: Impressions | Tuần B: Clicks | Tuần B: Impressions |
|---|---:|---:|---:|---:|
| Google News | 6.000 | 75.000 | 4.200 | 52.500 |
| Search News | 2.000 | 40.000 | 2.400 | 48.000 |
| Discover | 5.000 | 200.000 | 5.500 | 220.000 |

Hãy trả lời:

1. CTR của từng bề mặt trong mỗi tuần là bao nhiêu?
2. Clicks và impressions Google News thay đổi bao nhiêu phần trăm?
3. CTR Google News thay đổi hay giữ nguyên?
4. Có thể kết luận toàn bộ traffic Google giảm mạnh hay không?
5. Cần kiểm tra những phân đoạn nào trước khi đề xuất thay đổi tiêu đề?

### Đáp án tự đối chiếu

- Google News: Tuần A có CTR 8%; tuần B cũng 8%. Clicks và impressions cùng giảm 30%.
- Search News: CTR hai tuần đều là 5%; clicks và impressions tăng 20%.
- Discover: CTR hai tuần đều là 2,5%; clicks và impressions tăng 10%.
- Chưa thể kết luận toàn bộ traffic Google giảm mạnh. Google News giảm, nhưng Search News và Discover tăng. Cần tính tổng clicks nếu muốn mô tả lượt nhấp được ghi nhận trong ba bề mặt, đồng thời giữ từng bề mặt riêng trong phân tích.
- Trước khi đổi tiêu đề, hãy xem page, country, device, Google News appearance, số lượng bài xuất bản, tuổi bài và cơ cấu chủ đề. Vì CTR Google News ổn định, giả thuyết đầu tiên nên tập trung vào thay đổi impressions/cơ hội hiển thị.

## 22. Checklist trước khi công bố báo cáo

- [ ] Đã chọn đúng Search Console property chứa URL canonical.
- [ ] Google News, Search News, Discover và Search Web được lưu thành các surface riêng.
- [ ] Search type = News chỉ được dùng cho News trong Google Search.
- [ ] Google News performance được hiểu là dữ liệu từ news.google.com và ứng dụng Google News.
- [ ] Discover được lấy từ báo cáo Discover riêng.
- [ ] Khoảng ngày, múi giờ và trạng thái preliminary được ghi rõ.
- [ ] Clicks, impressions và CTR được tính riêng theo từng bề mặt.
- [ ] Không tạo average position cho Google News hoặc Discover.
- [ ] CTR tổng hợp được tính bằng tổng clicks chia tổng impressions trong cùng bề mặt.
- [ ] Không dùng impressions để tuyên bố số người dùng duy nhất.
- [ ] URL canonical và property đã được kiểm tra khi số liệu bài không khớp.
- [ ] Chênh lệch giữa biểu đồ và bảng đã được giải thích bằng cách nhóm hoặc giới hạn dữ liệu.
- [ ] GA4 sessions và chuyển đổi được trình bày như dữ liệu hành vi sau nhấp.
- [ ] Giả thuyết nguyên nhân có bằng chứng và bước kiểm tra tiếp theo.
- [ ] Các hành động biên tập hoặc kỹ thuật được ghi lại để đánh giá ở kỳ sau.

## 23. Tài liệu tham khảo

- [Performance report (Google News) — Search Console Help](https://support.google.com/webmasters/answer/10083653): phạm vi dữ liệu Google News, metrics, dimensions, canonical URL, múi giờ, preliminary data và các sai khác khi tổng hợp.
- [Performance report (Search results): Overview and basic setup — Search Console Help](https://support.google.com/webmasters/answer/7576553): các chỉ số Search, Search type, dimensions, cách đọc biểu đồ và bảng.
- [Performance report (Discover) — Search Console Help](https://support.google.com/webmasters/answer/9216516): phạm vi Discover, điều kiện impressions, dimensions, cách tính metrics và preliminary data.
- [How are you performing on Google? — Search Console Help](https://support.google.com/webmasters/answer/10268906): tổng quan các báo cáo Search, Discover và Google News.
- [What are impressions, position, and clicks? — Search Console Help](https://support.google.com/webmasters/answer/7042828): định nghĩa clicks, impressions, average position và quy tắc theo từng loại kết quả.
- [Performance report (Search results): About the data — Search Console Help](https://support.google.com/webmasters/answer/17011364): khác biệt giữa tổng hợp theo property và theo page.

---

**Nguyên tắc thực hành:** Luôn xác định bề mặt trước khi đọc KPI. Dùng Google News performance cho news.google.com và ứng dụng Google News; dùng Search results với Search type = News cho thẻ News trong Google Search; dùng Discover performance cho Discover. Sau đó mới phân tích theo trang, thị trường, thiết bị, thời gian và hành vi trên website.
