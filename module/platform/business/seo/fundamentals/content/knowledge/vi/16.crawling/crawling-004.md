# Phân tích crawl budget qua crawl capacity, crawl demand, quy mô và đặc điểm website

Crawl budget (ngân sách thu thập dữ liệu) mô tả tập hợp URL mà công cụ tìm kiếm có thể và muốn thu thập dữ liệu trên một website trong một khoảng thời gian. Khái niệm này giúp đội SEO hiểu vì sao bot có thể truy cập một số trang thường xuyên, trong khi những trang khác được phát hiện hoặc cập nhật chậm hơn.

Crawl budget không phải một hạn mức cố định mà chủ website có thể tự đặt cho từng URL. Với Google, nó được quyết định chủ yếu bởi hai thành phần: **crawl capacity limit** (giới hạn năng lực thu thập dữ liệu mà máy chủ có thể phục vụ) và **crawl demand** (nhu cầu mà Google có đối với các URL). Quy mô, tốc độ cập nhật, chất lượng nội dung, mức độ phổ biến, tình trạng máy chủ và số lượng URL trùng lặp đều có thể ảnh hưởng đến cách Google thu thập dữ liệu.

Không phải website nào cũng cần tối ưu crawl budget chuyên sâu. Website nhỏ, ít URL và cập nhật không thường xuyên thường chỉ cần duy trì sitemap chính xác, liên kết nội bộ tốt và theo dõi báo cáo lập chỉ mục. Phân tích sâu trở nên quan trọng hơn khi website có hàng chục nghìn đến hàng triệu URL, cập nhật nhanh, có nhiều trang lọc hoặc nhận thấy bot dành nhiều yêu cầu cho URL ít giá trị.

Bài học này hướng dẫn cách phân tích crawl capacity, crawl demand, quy mô và đặc điểm URL; xác định khi nào crawl budget thực sự là vấn đề; đọc dữ liệu từ Search Console và log máy chủ; ưu tiên hành động và theo dõi hiệu quả mà không nhầm lẫn giữa crawl, index và ranking.

## 1. Crawl budget là gì và có ý nghĩa gì?

Google mô tả crawl budget là tập hợp URL mà Google có thể và muốn thu thập dữ liệu trên một website. Hai thành phần chính là:

- **Crawl capacity limit:** mức thu thập dữ liệu mà hệ thống máy chủ có thể phục vụ mà không bị quá tải.
- **Crawl demand:** mức độ Google muốn thu thập lại hoặc khám phá các URL dựa trên những tín hiệu như quy mô kho URL, mức phổ biến, độ mới và chất lượng nội dung.

Có thể hình dung:

    Crawl budget
       = URL Google có khả năng crawl
       ∩ URL Google có nhu cầu crawl

Nếu máy chủ khỏe nhưng Google không thấy lý do cần thu thập thêm URL, hoạt động crawl vẫn có thể thấp. Nếu nhu cầu cao nhưng máy chủ thường xuyên chậm, lỗi hoặc giới hạn truy cập, Google có thể giảm tốc độ để bảo vệ máy chủ.

### 1.1. Crawl budget không phải số trang được bảo đảm crawl mỗi ngày

Không nên hiểu crawl budget là một con số cố định, ví dụ “website được crawl 10.000 URL mỗi ngày”. Mức crawl có thể thay đổi theo tình trạng máy chủ, nhu cầu cập nhật, mức độ phổ biến của URL, sự kiện di chuyển website và cách Google đánh giá kho URL.

Crawl budget cũng không phải quota có thể mua hoặc tăng trực tiếp bằng một nút cấu hình. Chủ website có thể cải thiện điều kiện phục vụ, quản lý URL và nội dung để Google có thể sử dụng tài nguyên crawl hiệu quả hơn.

### 1.2. Crawl không đồng nghĩa với index

Cần phân biệt bốn giai đoạn:

1. **Discovery:** công cụ tìm kiếm biết một URL tồn tại.
2. **Crawling:** bot truy cập URL và tải nội dung hoặc tài nguyên.
3. **Indexing:** hệ thống xử lý, đánh giá và có thể đưa nội dung vào chỉ mục.
4. **Ranking:** hệ thống lựa chọn và sắp xếp kết quả cho một truy vấn.

Một trang được crawl không có nghĩa là chắc chắn được index. Sau khi tải nội dung, Google vẫn đánh giá tính hữu ích, mức độ trùng lặp, canonical và khả năng phù hợp với chỉ mục. Tăng crawl rate không tự động làm thứ hạng tốt hơn.

### 1.3. Crawl nhiều không phải yếu tố xếp hạng

Crawl là điều kiện để nội dung có cơ hội được xử lý và xuất hiện trong kết quả tìm kiếm, nhưng tần suất crawl cao không phải tín hiệu xếp hạng độc lập. Một URL phổ biến hoặc thường xuyên thay đổi có thể được crawl thường xuyên hơn; điều đó không có nghĩa việc crawl thường xuyên tự tạo ra vị trí cao hơn.

Vì vậy, mục tiêu của tối ưu crawl budget là giúp bot tiếp cận URL quan trọng và cập nhật thông tin hợp lý, giảm việc lãng phí vào URL không cần thiết, đồng thời không gây tải quá mức cho máy chủ.

## 2. Hai thành phần của crawl budget

### 2.1. Crawl capacity limit: năng lực máy chủ có thể phục vụ

Google muốn thu thập dữ liệu mà không làm giảm trải nghiệm của người dùng truy cập website. Hệ thống crawl vì vậy điều chỉnh giới hạn dựa trên tình trạng phục vụ của máy chủ. Google gọi khái niệm này là crawl capacity limit hoặc hostload.

Các yếu tố có thể ảnh hưởng:

- Thời gian phản hồi máy chủ.
- Độ trễ mạng và thời gian đến byte đầu tiên (TTFB).
- Thời gian giữ kết nối và số kết nối đồng thời.
- Tỷ lệ lỗi máy chủ như 5xx.
- Tín hiệu giới hạn tốc độ như HTTP 429.
- Timeout hoặc tình trạng máy chủ không ổn định.
- Khả năng phục vụ HTML và các tài nguyên cần thiết để render trang.

Khi website phản hồi ổn định và nhanh, hệ thống có thể tăng giới hạn crawl theo thời gian nếu có nhu cầu. Khi website chậm, phát sinh lỗi hoặc chủ động giới hạn bot, Google có thể giảm hoạt động crawl.

### 2.2. Crawl demand: nhu cầu thu thập dữ liệu

Ngay cả khi máy chủ còn nhiều năng lực, Google không nhất thiết crawl mọi URL thường xuyên. Nhu cầu crawl của Googlebot chịu ảnh hưởng bởi:

- **Perceived inventory:** kho URL mà Google biết hoặc suy đoán website có, bao gồm các URL trùng lặp hoặc ít giá trị.
- **Popularity:** URL được nhiều người biết đến hoặc có mức độ phổ biến cao có thể được crawl thường xuyên hơn để duy trì tính mới.
- **Staleness:** Google muốn thu thập lại trang đủ thường xuyên để nhận biết những thay đổi có ý nghĩa.
- **Quy mô website và nhịp cập nhật:** website có nhiều trang và thay đổi thường xuyên có thể tạo nhu cầu crawl lớn hơn.
- **Chất lượng và mức liên quan của nội dung:** nội dung độc đáo, hữu ích và có giá trị với sản phẩm tìm kiếm có thể tạo lý do để Google tiếp tục khám phá.
- **Sự kiện toàn website:** di chuyển domain, thay đổi cấu trúc URL hoặc triển khai lớn có thể làm tăng nhu cầu xử lý lại các trang.

Trong các yếu tố trên, quản lý kho URL là phần chủ website có thể tác động rõ nhất. Nếu website tạo ra hàng triệu biến thể URL không mang lại nội dung mới, Google có thể phải xem xét một không gian URL lớn hơn nhiều so với số trang thực sự có ích.

Google có nhiều crawler phục vụ các sản phẩm khác nhau và nhu cầu crawl của từng crawler có thể khác nhau. Tuy nhiên, giới hạn năng lực phục vụ của host được chia sẻ giữa các crawler; hoạt động crawl lớn từ một crawler có thể ảnh hưởng phần năng lực còn lại cho crawler khác. Vì vậy, khi phân tích log, cần phân loại đúng bot và sản phẩm thay vì gộp mọi request thành crawl của Google Search.

### 2.3. Crawl capacity và crawl demand có quan hệ nhưng không thay thế nhau

| Tình trạng | Crawl capacity | Crawl demand | Diễn giải |
|---|---|---|---|
| Máy chủ khỏe, nhiều URL quan trọng cần cập nhật | Cao | Cao | Có điều kiện để crawl nhiều hơn |
| Máy chủ chậm, lỗi thường xuyên | Thấp | Cao | Nhu cầu có thể bị giới hạn bởi năng lực phục vụ |
| Máy chủ khỏe, ít nội dung cần cập nhật | Cao | Thấp | Crawl thấp có thể hoàn toàn bình thường |
| Máy chủ chậm, kho URL nhiều biến thể ít giá trị | Thấp | Không rõ hoặc bị phân tán | Cần xử lý cả sức khỏe máy chủ và kho URL |

Không nên kết luận crawl budget thấp chỉ từ một biểu đồ request. Cần xác định vấn đề nằm ở năng lực phục vụ, nhu cầu, khả năng khám phá, chất lượng URL hay chính sách index.

## 3. Khi nào website cần phân tích crawl budget chuyên sâu?

Crawl budget là chủ đề nâng cao, đặc biệt hữu ích cho website lớn hoặc thay đổi nhanh. Google đưa ra các mốc tham khảo để nhận diện nhóm website có thể cần quan tâm:

- Website có khoảng **1 triệu URL duy nhất trở lên** và nội dung thay đổi ở mức vừa phải, chẳng hạn khoảng một lần mỗi tuần.
- Website vừa hoặc lớn có khoảng **10.000 URL duy nhất trở lên** và nội dung thay đổi rất nhanh, chẳng hạn hằng ngày.
- Website có tỷ lệ đáng kể URL được Search Console ghi nhận ở trạng thái “Discovered – currently not indexed”.

Các con số này chỉ là ước lượng định hướng, không phải ngưỡng cứng. Một website ít URL hơn vẫn có thể gặp vấn đề do URL vô hạn, máy chủ yếu hoặc cấu trúc điều hướng tạo quá nhiều biến thể. Ngược lại, một website có hàng trăm nghìn URL nhưng crawl và cập nhật ổn định có thể không cần dự án tối ưu crawl budget riêng.

### 3.1. Website nhỏ và ổn định

Ví dụ:
- Website giới thiệu doanh nghiệp.
- Website dịch vụ có vài trăm trang.
- Blog cập nhật một số bài mỗi tuần.
- Website có taxonomy đơn giản và ít tham số URL.

Với nhóm này, ưu tiên thường là:
- Sitemap chứa URL chuẩn và cập nhật.
- Liên kết nội bộ đến trang quan trọng.
- Không vô tình chặn trang cần index.
- Xử lý lỗi 404, 5xx và canonical.
- Theo dõi Page Indexing và URL Inspection.

Không cần cố tăng số lần Googlebot crawl nếu trang mới được phát hiện và xử lý trong khoảng thời gian phù hợp với nhu cầu website.

### 3.2. Website thương mại điện tử

Đặc điểm:
- Nhiều danh mục, sản phẩm và biến thể.
- Giá, tồn kho và khuyến mại thay đổi.
- Bộ lọc theo thương hiệu, kích cỡ, màu, giá hoặc thuộc tính.
- Có thể phát sinh URL từ sắp xếp, phân trang và tìm kiếm nội bộ.

Rủi ro chính là số URL có thể crawl lớn hơn nhiều số trang có nội dung độc đáo. Ví dụ một danh mục có nhiều bộ lọc có thể tạo ra hàng nghìn tổ hợp dù chỉ có một nhóm sản phẩm cốt lõi.

Cần phân biệt:
- Trang danh mục có nhu cầu tìm kiếm riêng.
- Trang lọc có giá trị cho người dùng nhưng không nhất thiết cần index.
- Tổ hợp lọc tạm thời hoặc sắp xếp không tạo nội dung mới.
- URL theo dõi hoặc session không nên trở thành biến thể nội dung.

### 3.3. Website tin tức hoặc nội dung cập nhật nhanh

Đặc điểm:
- Nhiều URL mới mỗi ngày.
- Tin có vòng đời ngắn.
- Trang chủ, chuyên mục và bài mới thay đổi liên tục.
- Nhu cầu cập nhật có thể cao trong sự kiện nóng.

Với nhóm này, thời điểm khám phá và cập nhật có ý nghĩa lớn. Sitemap tin tức khi phù hợp, liên kết từ trang chủ/chuyên mục, thời gian xuất bản chính xác và năng lực máy chủ ổn định đều quan trọng.

Không nên kỳ vọng mọi website đều được crawl trong vài phút. Tốc độ crawl phụ thuộc vào nhu cầu, mức độ quan trọng, tình trạng máy chủ và cách hệ thống tìm kiếm phân bổ tài nguyên.

### 3.4. Website đa ngôn ngữ hoặc nhiều hostname

Google mô tả mỗi hostname duy nhất như một site riêng trong hạ tầng crawl. Ví dụ, www.example.com và docs.example.com có thể có ngân sách crawl riêng. Website có nhiều subdomain hoặc domain theo quốc gia cần phân tích riêng từng hostname, đồng thời kiểm tra các liên kết và phiên bản ngôn ngữ giữa chúng.

Cần chú ý:
- Mỗi hostname có sitemap và cấu trúc URL phù hợp.
- Hreflang trỏ đến các phiên bản tương đương thực sự.
- Không tạo vô số URL ngôn ngữ hoặc tham số trùng lặp.
- Liên kết giữa các phiên bản dễ khám phá.
- Năng lực máy chủ của từng hostname được theo dõi riêng.

### 3.5. Website dùng JavaScript hoặc hệ thống lọc động

Các trang JavaScript có thể cần tải thêm CSS, JavaScript, API hoặc tài nguyên khác để render. Một số tài nguyên và URL bổ sung cũng có thể phát sinh yêu cầu crawl. Cần bảo đảm nội dung quan trọng có thể được truy cập và render, đồng thời không tạo vô số trạng thái hoặc URL không có giá trị.

Không nên chặn tài nguyên quan trọng để render trang chỉ nhằm giảm request. Hãy phân biệt tài nguyên cần thiết để hiểu nội dung với tài nguyên trang trí hoặc chức năng không cần thiết cho việc crawl.

## 4. Phân tích quy mô website và kho URL thực tế

Số lượng URL trong CMS không đồng nghĩa với số trang độc đáo mà công cụ tìm kiếm cần xử lý. Phân tích crawl budget nên bắt đầu bằng việc xác định kho URL và các biến thể.

### 4.1. Phân biệt số URL với số trang nội dung độc đáo

Một sản phẩm có thể được truy cập qua:
- URL sản phẩm chuẩn.
- URL có tham số theo dõi.
- URL có tham số sắp xếp.
- URL có bộ lọc.
- URL có session ID.
- URL có biến thể hostname hoặc chữ hoa/chữ thường.
- URL có hoặc không có dấu gạch chéo cuối.

Những URL này có thể dẫn đến nội dung giống hoặc gần giống nhau. Vì vậy cần phân biệt:

- Tổng số URL mà hệ thống tạo ra.
- Số URL bot đã biết.
- Số URL có thể crawl.
- Số URL canonical duy nhất.
- Số URL thực sự cần được index.
- Số URL quan trọng cần cập nhật thường xuyên.

Không lấy tổng số dòng trong database làm số trang cần crawl.

### 4.2. Phân loại kho URL

Có thể chia thành các nhóm:

| Nhóm URL | Ví dụ | Cách xem xét |
|---|---|---|
| Trang nội dung chính | Trang dịch vụ, bài hướng dẫn, sản phẩm | Thường cần crawl và xem xét index |
| Trang danh mục | Danh mục sản phẩm, trang hub | Đánh giá nhu cầu và giá trị riêng |
| Trang phân trang | Trang 2, 3 của danh mục | Cần cấu trúc liên kết crawlable phù hợp |
| URL lọc | Thương hiệu + kích cỡ + màu | Chọn tổ hợp có giá trị; kiểm soát phần còn lại |
| URL sắp xếp | Giá tăng dần, mới nhất | Thường không tạo nội dung tìm kiếm mới |
| URL tìm kiếm nội bộ | ?q=giay+trail | Cân nhắc crawl/index theo mục đích |
| URL session/tracking | Mã phiên, UTM | Tránh tạo biến thể nội dung |
| URL đã xóa | Sản phẩm ngừng kinh doanh | Trả 404/410 hoặc xử lý thay thế phù hợp |
| URL trùng lặp | HTTP/HTTPS, hostname, tham số | Hợp nhất và chuẩn hóa |

### 4.3. Xác định kho URL ưu tiên

Lập danh sách URL quan trọng theo:
- Mục tiêu kinh doanh.
- Giá trị với khách hàng.
- Nhu cầu tìm kiếm.
- Lượt hiển thị, lượt nhấp hoặc chuyển đổi hiện có.
- Mức độ cập nhật.
- Tính độc đáo và khả năng duy trì nội dung.
- Vai trò trong kiến trúc website.

Không phải mọi URL trong sitemap đều quan trọng như nhau. Cần xác định trang nào cần được khám phá nhanh, trang nào chỉ cần crawl khi có thay đổi và trang nào không nên được crawl.

### 4.4. Ước tính tỷ lệ URL biến thể

Có thể dùng chỉ số nội bộ để hiểu mức độ phình to của kho URL:

    Tỷ lệ URL biến thể
      = Tổng URL crawlable / Số URL canonical duy nhất

Ví dụ minh họa:
- Có 80.000 URL canonical duy nhất.
- Hệ thống tạo 1.200.000 URL có thể crawl do bộ lọc, sắp xếp và tham số.
- Tỷ lệ URL biến thể = 1.200.000 / 80.000 = 15.

Điều này nghĩa là trung bình có khoảng 15 URL crawlable cho mỗi URL canonical trong tập dữ liệu giả định. Đây không phải chỉ số chính thức của Google và không cho biết chính xác Google đã crawl từng URL bao nhiêu lần. Nó là chỉ báo nội bộ để tìm các nguồn tạo URL không cần thiết.

## 5. Phân tích crawl capacity qua sức khỏe máy chủ

Nếu máy chủ không thể phục vụ bot ổn định, Google có thể giảm crawl. Cần kết hợp báo cáo Crawl Stats, log máy chủ và giám sát hạ tầng.

### 5.1. Các tín hiệu cần kiểm tra

- Tỷ lệ phản hồi 5xx tăng.
- HTTP 429 xuất hiện khi bot gửi yêu cầu.
- Timeout hoặc kết nối bị đóng.
- TTFB tăng bất thường.
- Thời gian phản hồi thay đổi lớn theo giờ.
- Máy chủ hoặc CDN thường xuyên quá tải.
- Lỗi chỉ xảy ra ở một nhóm template, hostname hoặc vùng địa lý.
- Trang cần render có nhiều tài nguyên và thời gian xử lý cao.

Không phải mọi mã lỗi đều có ý nghĩa giống nhau. Lỗi 5xx thường cho biết máy chủ gặp vấn đề; 429 thể hiện giới hạn tốc độ; 404/410 thường cho biết tài nguyên không tồn tại hoặc đã bị gỡ. Cần xem nguyên nhân và phạm vi trước khi kết luận.

### 5.2. Đọc báo cáo Crawl Stats

Báo cáo Crawl Stats trong Google Search Console cung cấp thông tin về hoạt động crawl của Googlebot, gồm:
- Tổng số yêu cầu crawl theo thời gian.
- Dung lượng tải xuống.
- Thời gian phản hồi trung bình.
- Tình trạng khả dụng của host.
- Phân loại theo mã phản hồi, loại tệp, mục đích hoặc loại Googlebot trong phạm vi báo cáo.

Có thể dùng báo cáo để tìm thời điểm request giảm, lỗi tăng hoặc thời gian phản hồi xấu đi. Dữ liệu này cần được đối chiếu với log máy chủ và các sự kiện triển khai.

Không coi Crawl Stats là một đồng hồ đo crawl budget chính xác hoặc danh sách toàn bộ URL. Đây là dữ liệu chẩn đoán hoạt động crawl, cần kết hợp với những nguồn khác.

### 5.3. Đối chiếu với log máy chủ

Log có thể cho biết:
- Thời điểm yêu cầu.
- URL được yêu cầu.
- User-agent.
- Mã trạng thái.
- Thời gian phản hồi nếu hệ thống ghi nhận.
- Dung lượng phản hồi.
- Host hoặc máy chủ xử lý.

Ví dụ log rút gọn:

~~~text
2026-12-10T09:15:02Z GET /san-pham/giay-trail/ 200 185ms Googlebot
2026-12-10T09:15:03Z GET /san-pham/giay-trail/?sort=price 200 172ms Googlebot
2026-12-10T09:15:05Z GET /api/products 503 3200ms Googlebot
2026-12-10T09:15:07Z GET /huong-dan/chon-size/ 200 210ms Googlebot
~~~

Đây là dữ liệu giả định để minh họa cách đọc. Trong thực tế cần xác minh bot thật, không chỉ tin vào chuỗi user-agent vì bot giả có thể tự nhận là Googlebot. Có thể xác minh bằng quy trình DNS ngược/thuận hoặc danh sách IP chính thức của Google.

### 5.4. Phân tích theo nhóm template và hostname

Đừng chỉ nhìn thời gian phản hồi trung bình toàn website. Có thể một template sản phẩm chậm trong khi bài viết vẫn nhanh. Hãy phân tách:
- Trang chủ.
- Danh mục.
- Trang sản phẩm.
- Bài viết.
- API hoặc tài nguyên render.
- Trang lọc.
- Từng hostname hoặc subdomain.

Nếu chỉ một template có nhiều lỗi 5xx, cần kiểm tra truy vấn database, cache, dịch vụ bên thứ ba hoặc mã ứng dụng của template đó.

### 5.5. Cải thiện năng lực phục vụ

Tùy nguyên nhân, có thể:
- Tối ưu truy vấn database và template.
- Dùng cache cho nội dung ít thay đổi.
- Tối ưu CDN và cấu hình máy chủ.
- Giảm tài nguyên không cần thiết.
- Khắc phục timeout và lỗi ứng dụng.
- Điều chỉnh rate limiting để không vô tình chặn bot hợp lệ.
- Bổ sung tài nguyên máy chủ nếu dữ liệu cho thấy hostload thực sự là giới hạn.

Không tăng máy chủ chỉ vì muốn Google crawl nhiều hơn. Nếu nhu cầu crawl thấp hoặc kho URL quá nhiều trang trùng lặp, thêm tài nguyên có thể không giải quyết vấn đề.

## 6. Phân tích crawl demand và mức độ ưu tiên URL

Khi máy chủ khỏe nhưng URL quan trọng vẫn được crawl chậm, cần xem Google có biết các URL đó, chúng có đáng để crawl và có được kết nối trong website hay không.

### 6.1. Perceived inventory và chất lượng kho URL

Perceived inventory là tập hợp URL mà Google biết hoặc suy đoán website có. Nếu website tạo nhiều URL trùng lặp, ít giá trị hoặc không cần xuất hiện trong tìm kiếm, bot có thể dành yêu cầu cho những URL đó.

Ví dụ:
- Một danh mục có 20 thương hiệu, 10 size, 8 màu và nhiều mức giá.
- Mỗi tổ hợp tạo ra URL riêng.
- Người dùng có thể chọn nhiều bộ lọc cùng lúc.
- Tham số sắp xếp tạo thêm biến thể.
- URL tracking hoặc session được gắn vào đường dẫn.

Kho URL có thể phình ra rất nhanh dù số danh mục và sản phẩm độc đáo không thay đổi.

### 6.2. Popularity và liên kết

URL có mức độ phổ biến cao trên Internet có thể được crawl thường xuyên hơn. Liên kết nội bộ cũng giúp bot khám phá và hiểu mối quan hệ giữa các trang.

Để cải thiện khả năng khám phá:
- Liên kết trang quan trọng từ trang chủ, hub hoặc danh mục phù hợp.
- Dùng anchor text mô tả điểm đến.
- Không để trang quan trọng chỉ có trong CMS hoặc sitemap mà không có đường dẫn nội bộ.
- Duy trì liên kết crawlable bằng HTML.
- Tránh liên kết đến URL trùng lặp hoặc URL chuyển hướng không cần thiết.

Không có số lượng liên kết cố định bảo đảm crawl. Chất lượng, vị trí và mối quan hệ của liên kết quan trọng hơn việc tăng số lượng một cách máy móc.

### 6.3. Staleness và nhịp cập nhật

Google muốn thu thập lại trang đủ thường xuyên để nhận biết thay đổi. Website cần cân nhắc:
- Trang nào thay đổi thường xuyên?
- Thay đổi có ảnh hưởng đến người dùng hoặc giao dịch không?
- Trang nào ít thay đổi và có thể được crawl thưa hơn?
- Có cập nhật giả tạo ngày sửa đổi không?
- Sitemap có lastmod chính xác không?

Sử dụng lastmod khi nội dung thực sự được cập nhật. Không thay ngày hàng loạt chỉ để tạo tín hiệu mới. Giá trị thời gian sai làm giảm độ tin cậy của dữ liệu cập nhật.

### 6.4. Chất lượng và mức liên quan

Nhiều URL mỏng, trùng hoặc ít giá trị có thể làm kho URL trở nên kém hiệu quả. Cần đánh giá:
- Trang có nội dung riêng hay chỉ thay đổi một thuộc tính?
- Trang có giải quyết nhu cầu tìm kiếm cụ thể không?
- Có đủ sản phẩm hoặc thông tin để hữu ích không?
- Trang có khác biệt rõ với URL khác không?
- Nội dung có được duy trì không?
- Có nên hợp nhất, loại bỏ hoặc không cho crawl một số biến thể?

Cải thiện chất lượng nội dung không bảo đảm crawl demand tăng ngay lập tức. Đây là một phần của việc xây dựng kho URL hữu ích và đáng để hệ thống khám phá.

## 7. Quản lý URL không cần crawl

Một trong những cách hiệu quả nhất để giảm lãng phí là kiểm soát những URL mà website tạo ra và liên kết.

### 7.1. Hợp nhất nội dung trùng lặp

Nếu nhiều URL cung cấp cùng nội dung, hãy xem xét:
- Chuẩn hóa URL.
- Chuyển hướng URL trùng sang URL chính khi phù hợp.
- Dùng canonical cho các biến thể tương đương nếu có lý do giữ URL.
- Cập nhật liên kết nội bộ để trỏ thẳng đến URL chuẩn.
- Loại URL không cần thiết khỏi sitemap.

Canonical là tín hiệu cho URL chuẩn, không phải lệnh tuyệt đối. Cần kết hợp với liên kết nội bộ, sitemap, chuyển hướng và cấu trúc URL nhất quán.

### 7.2. Quản lý URL bộ lọc và tham số

Với faceted navigation:
- Chỉ cho phép các trang lọc có nhu cầu và giá trị riêng được khám phá rộng rãi.
- Hạn chế tổ hợp không có sản phẩm hoặc không tạo nội dung mới.
- Tránh tạo URL khác nhau chỉ vì thứ tự tham số.
- Không liên kết đến mọi tổ hợp lọc.
- Xác định chính sách cho sort, filter, pagination và tracking.
- Duy trì canonical phù hợp cho các biến thể tương đương.

Ví dụ, trang “Giày trail” có thể có giá trị riêng; URL “Giày trail + size 40 + màu đen + giá tăng dần” thường là trạng thái lọc cụ thể, không nhất thiết cần một trang tìm kiếm độc lập.

### 7.3. Robots.txt và noindex có mục đích khác nhau

Cần phân biệt hai công cụ:

- **robots.txt** kiểm soát việc bot có được crawl URL hoặc tài nguyên hay không. Dùng để chặn những URL mà website thực sự không muốn Google crawl, chẳng hạn không gian URL vô hạn hoặc các biến thể sắp xếp không có giá trị.
- **noindex** yêu cầu loại trang khỏi chỉ mục. Google phải crawl trang để đọc chỉ thị noindex trong HTML hoặc HTTP header.

Nếu mục tiêu là không cho trang xuất hiện trong kết quả tìm kiếm, dùng noindex phù hợp và bảo đảm Google có thể truy cập để đọc chỉ thị. Nếu mục tiêu là ngăn crawl URL không cần thiết, robots.txt có thể phù hợp trong những trường hợp đã đánh giá.

Không chặn robots.txt một trang rồi kỳ vọng Google đọc được noindex trên chính trang đó. Khi bot bị chặn crawl, nó không thể đọc nội dung hoặc chỉ thị noindex của URL.

Noindex không ngăn request crawl ngay lập tức; Google phải truy cập URL để nhận biết chỉ thị. Khi URL đã được loại khỏi chỉ mục, tần suất crawl lại có thể giảm theo thời gian, nhưng không nên chọn noindex như biện pháp chặn crawl tức thời. Ngược lại, URL bị robots.txt chặn vẫn có thể còn trong hàng đợi crawl và được kiểm tra lại sau này; khi bỏ chặn, Google có thể tiếp tục crawl URL đó.

### 7.4. Không dùng robots.txt như cách tạm thời chuyển ngân sách

Chặn một nhóm URL không có nghĩa Google sẽ tự động chuyển toàn bộ request đó sang các trang khác. Google lưu ý rằng việc giải phóng crawl chỉ có thể làm tăng crawl ở phần khác nếu website đang chạm giới hạn năng lực crawl.

Hãy dùng robots.txt để kiểm soát những URL không muốn crawl lâu dài và có lý do rõ ràng, không dùng như nút tăng crawl budget tức thời.

### 7.5. Xử lý URL đã xóa

Với nội dung hoặc sản phẩm đã bị xóa vĩnh viễn:
- Trả 404 hoặc 410 nếu không có trang thay thế phù hợp.
- Dùng chuyển hướng khi có tài nguyên thay thế tương đương.
- Cập nhật sitemap và liên kết nội bộ.
- Không chặn URL đã xóa bằng robots.txt nếu cần Google nhìn thấy mã 404/410.

404/410 giúp Google hiểu tài nguyên đã không còn. Không nên chuyển mọi URL đã xóa về trang chủ vì đó có thể tạo soft 404 hoặc trải nghiệm sai kỳ vọng.

### 7.6. Xử lý soft 404

Soft 404 xảy ra khi URL trả về mã 200 nhưng nội dung thể hiện rằng trang không tồn tại hoặc không có giá trị. Ví dụ trang sản phẩm hết hàng chỉ hiển thị thông báo trống nhưng vẫn trả 200.

Các trang soft 404 có thể tiếp tục được crawl. Hãy:
- Trả đúng 404/410 khi tài nguyên không còn.
- Cung cấp trang thay thế thực sự liên quan nếu chuyển hướng.
- Bổ sung nội dung hữu ích nếu trang vẫn cần tồn tại.
- Kiểm tra Page Indexing report để tìm nhóm lỗi.

### 7.7. Tránh redirect chain dài

Nếu URL A chuyển đến B, B chuyển đến C, hãy cập nhật liên kết và cấu hình để A chuyển trực tiếp đến URL cuối khi phù hợp. Redirect chain dài làm tăng yêu cầu, thời gian và độ phức tạp khi crawl.

Không cần loại bỏ mọi redirect hợp lệ, nhưng nên giảm chuỗi không cần thiết và kiểm tra vòng lặp.

## 8. Sitemap, lastmod và ưu tiên URL

Sitemap là tín hiệu giúp Google biết các URL mà chủ website muốn công cụ tìm kiếm khám phá. Sitemap không buộc Google crawl hoặc index tất cả URL.

### 8.1. Sitemap nên chứa URL nào?

Ưu tiên:
- URL chuẩn.
- Trang có thể truy cập.
- Trang có nội dung hữu ích.
- Trang muốn được xem xét lập chỉ mục.
- URL trả về trạng thái phù hợp.
- Trang mới hoặc đã cập nhật thực chất.

Tránh đưa vào sitemap:
- URL chuyển hướng.
- URL lỗi 404/410.
- URL bị noindex.
- Biến thể tham số không cần thiết.
- Trang trùng lặp hoặc canonical sang URL khác.
- Trang thử nghiệm hoặc trang không dành cho tìm kiếm.

### 8.2. Dùng lastmod chính xác

lastmod nên phản ánh thời điểm nội dung được cập nhật đáng kể. Không thay đổi giá trị chỉ vì sitemap được tạo lại hoặc hệ thống tự động ghi thời gian hiện tại.

Ví dụ XML rút gọn:

~~~xml
<url>
  <loc>https://example.com/huong-dan/kiem-ke-kho/</loc>
  <lastmod>2026-12-12</lastmod>
</url>
~~~

Ngày trên chỉ là ví dụ. Hệ thống thực tế phải ghi thời điểm cập nhật có căn cứ và thống nhất định dạng.

### 8.3. Không gửi lại sitemap không thay đổi nhiều lần

Sitemap nên được cập nhật khi URL hoặc thông tin cần thiết thay đổi. Gửi cùng một sitemap không đổi liên tục không buộc Google crawl nhanh hơn.

### 8.4. Sitemap và liên kết nội bộ cần nhất quán

Nếu URL có trong sitemap nhưng không có liên kết từ trang nào, hãy kiểm tra xem đó có phải trang mồ côi hay không. Nếu URL được liên kết nội bộ nhưng không nên index, cần xác định lại vai trò và chỉ thị. Sitemap, canonical và internal links nên phản ánh cùng một cấu trúc URL mong muốn.

## 9. Hiểu vai trò của response code và HTTP caching

Các mã phản hồi giúp bot hiểu trạng thái tài nguyên và ảnh hưởng đến cách crawl tiếp theo.

| Mã/trạng thái | Ý nghĩa | Cách xem xét |
|---|---|---|
| 200 | Yêu cầu thành công | Xác minh nội dung thật sự hữu ích, không phải soft 404 |
| 301/308 | Chuyển hướng vĩnh viễn | Cập nhật liên kết đến URL đích và tránh chuỗi dài |
| 302/307 | Chuyển hướng tạm thời | Dùng đúng khi thay đổi thực sự tạm thời |
| 304 | Không thay đổi kể từ lần truy cập được kiểm tra | Hỗ trợ cache, giảm tải truyền dữ liệu |
| 404 | Không tìm thấy | Phù hợp khi tài nguyên không tồn tại |
| 410 | Đã bị gỡ vĩnh viễn | Có thể dùng khi xác nhận nội dung bị loại bỏ |
| 429 | Quá nhiều yêu cầu | Có thể làm Google giảm crawl; kiểm tra rate limit |
| 5xx | Lỗi máy chủ | Điều tra tình trạng phục vụ và độ ổn định |

### 9.1. HTTP 304 và cache

Nếu trang không thay đổi kể từ lần crawl trước, server có thể trả 304 Not Modified khi điều kiện cache phù hợp. Điều này giúp Google tái sử dụng nội dung đã lưu và giảm băng thông cũng như tài nguyên máy chủ.

304 không có nghĩa là không phát sinh yêu cầu crawl; bot vẫn gửi request để xác định nội dung không đổi. Lợi ích chính là giảm lượng dữ liệu phải tải và xử lý.

### 9.2. Không coi mọi 4xx là lãng phí crawl như nhau

404/410 là phản hồi cho biết URL không tồn tại hoặc đã bị gỡ; chúng giúp hệ thống xử lý URL đó. Google cho biết các mã 4xx nói chung (ngoại trừ 429) không tiêu tốn crawl budget theo cùng cách với các trang trả nội dung cần xử lý, dù request đã xảy ra.

Điều này không có nghĩa nên để hàng nghìn liên kết nội bộ trỏ đến 404. Trải nghiệm người dùng và tính nhất quán vẫn cần được sửa. Hãy phân biệt lỗi liên kết trên website với phản hồi hợp lệ cho URL đã bị xóa.

## 10. Phân tích crawl budget bằng dữ liệu

Không có một chỉ số công khai duy nhất cho biết “crawl budget còn lại”. Cần kết hợp nhiều nguồn để xác định vấn đề và xu hướng.

### 10.1. Google Search Console – Crawl Stats

Dùng báo cáo Crawl Stats để:
- Theo dõi tổng request theo thời gian.
- Xem thời gian phản hồi trung bình.
- Kiểm tra host availability.
- Phân tích mã phản hồi.
- Nhận biết thay đổi lớn về hoạt động crawl.
- Tìm nhóm URL hoặc tài nguyên có lỗi.

Hãy đánh dấu thời điểm deploy, di chuyển website, thay đổi CDN, lỗi máy chủ hoặc thay đổi cấu trúc URL để đối chiếu.

### 10.2. Page Indexing report

Báo cáo Page Indexing giúp hiểu trạng thái URL trong quá trình lập chỉ mục. Một số trạng thái cần phân biệt:

- **Discovered – currently not indexed:** Google biết URL nhưng chưa crawl tại thời điểm báo cáo. Có thể liên quan đến ưu tiên crawl, nhưng không đủ để kết luận chắc chắn website hết crawl budget.
- **Crawled – currently not indexed:** Google đã crawl nhưng chưa lập chỉ mục. Cần xem chất lượng, tính độc đáo, canonical và giá trị nội dung; tăng crawl không giải quyết trực tiếp vấn đề này.
- **Duplicate hoặc alternate canonical:** kiểm tra URL trùng lặp và canonical.
- **Blocked by robots.txt:** xác minh có chặn nhầm URL cần crawl không.
- **Excluded by noindex:** xác minh chỉ thị có đúng mục tiêu không.
- **Server error hoặc soft 404:** kiểm tra hạ tầng và nội dung phản hồi.

Tên và cách hiển thị trạng thái có thể thay đổi theo giao diện Search Console. Hãy đọc chi tiết từng nhóm URL thay vì chỉ nhìn tổng số.

### 10.3. URL Inspection

URL Inspection giúp kiểm tra một URL cụ thể:
- Lần crawl gần nhất nếu có dữ liệu.
- Trạng thái cho phép crawl và index.
- Canonical do website khai báo và canonical Google chọn khi được báo cáo.
- Khả năng truy cập hoặc lỗi fetch.
- Kết quả kiểm tra trực tiếp khi cần xác minh thay đổi.

URL Inspection phù hợp để chẩn đoán URL quan trọng, không phải công cụ đo tổng crawl budget hoặc dự báo chính xác thời điểm Google sẽ crawl lại.

### 10.4. Server logs

Log máy chủ là nguồn quan trọng để biết bot thực sự yêu cầu URL nào và máy chủ phản hồi ra sao. Có thể phân tích:
- Request theo ngày/giờ.
- Request theo hostname.
- Request theo template hoặc nhóm URL.
- Tỷ lệ mã phản hồi.
- Thời gian phản hồi.
- Tỷ lệ request đến URL tham số hoặc URL trùng.
- Tần suất crawl các trang quan trọng.

Cần xác minh Googlebot thật trước khi phân tích. Một user-agent tự khai báo Googlebot không đủ chứng minh request đến từ Google.

### 10.5. Phân biệt Googlebot Search và crawler khác

Google có nhiều crawler phục vụ các sản phẩm khác nhau. Crawl demand có thể khác theo crawler, trong khi giới hạn năng lực phục vụ của host được chia sẻ trong hạ tầng crawl. Khi phân tích, cần xác định request nào thuộc Googlebot phục vụ Search và request nào thuộc AdsBot, Googlebot-Image, GoogleOther hoặc crawler khác.

Không gộp tất cả bot vào một con số rồi kết luận về crawl budget của Google Search. Phân loại theo user-agent đã xác minh và mục tiêu sản phẩm.

## 11. Chỉ số nội bộ để theo dõi hiệu quả crawl

Ngoài dữ liệu có sẵn trong Search Console, nhóm có thể xây các chỉ số nội bộ từ log và inventory. Các chỉ số này không phải metric chính thức của Google, nhưng giúp so sánh theo thời gian.

### 11.1. Tỷ lệ request đến URL không cần crawl

    Tỷ lệ request không cần thiết
      = Request đến URL không cần crawl
        / Tổng request Googlebot được xác minh
        × 100%

Ví dụ giả định: trong một tuần có 100.000 request Googlebot được xác minh, trong đó 35.000 request đến URL sắp xếp, session và tổ hợp lọc không có giá trị. Tỷ lệ nội bộ là 35%.

Cần định nghĩa rõ nhóm URL được coi là không cần crawl. Một số URL lọc có thể có giá trị tìm kiếm riêng và không nên tự động xếp vào nhóm lãng phí.

### 11.2. Tỷ lệ bao phủ crawl của URL ưu tiên

    Tỷ lệ bao phủ crawl
      = Số URL ưu tiên được crawl trong kỳ mục tiêu
        / Tổng số URL ưu tiên
        × 100%

Ví dụ giả định: có 2.000 URL quan trọng, 1.600 URL được ghi nhận đã crawl trong cửa sổ thời gian nội bộ. Tỷ lệ là 80%.

Đây là chỉ số vận hành do nhóm tự định nghĩa. Không có nghĩa Google phải crawl 100% URL trong cùng một khoảng thời gian. Cửa sổ đánh giá cần phù hợp với nhịp cập nhật của từng nhóm trang.

### 11.3. Tỷ lệ lỗi phục vụ bot

    Tỷ lệ lỗi phục vụ
      = Request Googlebot gặp 5xx, 429 hoặc timeout
        / Tổng request Googlebot được xác minh
        × 100%

Nên phân tách 5xx, 429 và timeout thay vì chỉ gộp một tỷ lệ, vì nguyên nhân và cách xử lý khác nhau.

### 11.4. Tần suất crawl theo nhóm template

Có thể theo dõi:
- Trang chủ.
- Danh mục.
- Trang sản phẩm.
- Bài hướng dẫn.
- Trang địa phương.
- Trang lọc.
- Trang API hoặc tài nguyên render.

Nếu trang sản phẩm được cập nhật giá hằng ngày nhưng bot chỉ crawl rất thưa, cần kiểm tra URL discovery, sitemap, popularity, log và khả năng phục vụ. Nếu bài viết ổn định nhiều tháng nhưng được crawl ít, điều đó có thể bình thường.

### 11.5. Đọc số liệu theo bối cảnh

Không đặt mục tiêu tăng tổng request bằng mọi giá. Request tăng có thể do URL tham số hoặc lỗi tạo vòng lặp; request giảm có thể do website đã loại bỏ URL trùng lặp hoặc Google không cần crawl lại nội dung ổn định.

Mục tiêu nên là:
- URL quan trọng được khám phá.
- Trang thay đổi được cập nhật hợp lý.
- Máy chủ phục vụ ổn định.
- URL không cần thiết không chiếm tỷ lệ lớn.
- Nội dung được crawl có khả năng mang lại giá trị.

## 12. Quy trình phân tích crawl budget

Có thể thực hiện theo trình tự sau để tránh sửa sai nguyên nhân.

### Bước 1: Xác định phạm vi hostname

Liệt kê domain, subdomain và hostname cần phân tích. Google có thể xem từng hostname là một site riêng trong hạ tầng crawl. Không gộp dữ liệu của nhiều hostname nếu chưa chuẩn hóa phạm vi.

### Bước 2: Kiểm kê quy mô và URL inventory

Thu thập:
- URL từ CMS.
- URL trong sitemap.
- URL được crawler phát hiện.
- URL trong Search Console.
- URL từ server logs.
- Số URL canonical duy nhất.
- Các nguồn tạo tham số, bộ lọc, session và URL trùng.

Phân biệt số URL được tạo ra với số trang nội dung độc đáo.

### Bước 3: Xác định URL ưu tiên

Chọn các URL cần được crawl và cập nhật dựa trên mục tiêu kinh doanh, nhu cầu tìm kiếm, giá trị nội dung, nhịp thay đổi và vai trò trong website.

### Bước 4: Đánh giá crawl capacity

Kiểm tra Crawl Stats, log và monitoring:
- TTFB và thời gian phản hồi.
- 5xx, 429, timeout.
- Host availability.
- Tải server theo giờ.
- Lỗi theo template hoặc hostname.

Nếu có dấu hiệu hostload exceeded hoặc máy chủ không thể phục vụ bot ổn định, xử lý hạ tầng trước.

### Bước 5: Đánh giá crawl demand

Kiểm tra:
- Google đã biết URL quan trọng chưa?
- URL có liên kết nội bộ không?
- Sitemap có chính xác không?
- Trang có nội dung độc đáo và hữu ích không?
- Trang có thay đổi thực chất không?
- Có URL phổ biến hoặc mới được xuất bản mà chưa được khám phá không?
- Có sự kiện di chuyển hoặc thay đổi lớn không?

### Bước 6: Tìm URL gây lãng phí

Phân tích:
- Faceted navigation.
- URL sắp xếp.
- Session ID và tracking.
- Duplicate content.
- Soft 404.
- Infinite spaces.
- Redirect chain.
- URL tìm kiếm nội bộ không cần index.
- Trang mỏng hoặc tổ hợp không có sản phẩm.

### Bước 7: Chọn biện pháp phù hợp

Tùy nguyên nhân:
- Sửa server và cache.
- Hợp nhất URL.
- Kiểm soát bộ lọc.
- Cập nhật robots.txt hoặc noindex đúng mục đích.
- Trả 404/410 cho tài nguyên đã xóa.
- Cập nhật sitemap và lastmod.
- Bổ sung internal links.
- Cải thiện chất lượng trang quan trọng.

### Bước 8: Kiểm tra sau triển khai

Crawl lại website, kiểm tra log, Search Console, URL Inspection và các trang mẫu. Xác minh thay đổi không chặn nhầm tài nguyên cần crawl hoặc làm hỏng đường dẫn.

### Bước 9: Theo dõi theo chu kỳ

So sánh theo tuần hoặc tháng tùy quy mô và nhịp cập nhật. Ghi lại thay đổi kỹ thuật, mùa vụ và chiến dịch để giải thích biến động.

## 13. Ma trận chẩn đoán và hành động

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra tiếp | Hành động |
|---|---|---|---|
| Request crawl giảm, 5xx tăng | Máy chủ không ổn định | Crawl Stats, log, monitoring | Sửa lỗi máy chủ và giới hạn tốc độ |
| TTFB tăng, host availability xấu | Tải máy chủ hoặc truy vấn chậm | Theo template, hostname và thời điểm | Tối ưu cache, database, CDN, hạ tầng |
| Server khỏe nhưng nhiều URL quan trọng chưa được crawl | Discovery hoặc demand thấp | Internal links, sitemap, log, URL Inspection | Bổ sung đường khám phá và kiểm tra giá trị nội dung |
| Nhiều request đến URL tham số | Bộ lọc hoặc sắp xếp tạo URL lớn | Log theo pattern và inventory | Quản lý URL, liên kết và crawl rules |
| Discovered – currently not indexed tăng | URL chưa được crawl hoặc có vấn đề ưu tiên | Sitemap, liên kết, inventory, crawl stats | Xác minh discovery, capacity và kho URL |
| Crawled – currently not indexed tăng | Vấn đề indexability hoặc chất lượng | Nội dung, canonical, duplicate, soft 404 | Cải thiện nội dung và tín hiệu index |
| Nhiều soft 404 | URL trả 200 nhưng không có nội dung hữu ích | Page Indexing và kiểm tra template | Trả 404/410 hoặc cung cấp nội dung thật |
| Crawl nhiều URL chuyển hướng | URL cũ còn nhiều liên kết | Crawl report và log | Cập nhật link trực tiếp đến URL cuối |
| URL quan trọng không có liên kết nội bộ | Trang mồ côi | Crawl graph và sitemap | Liên kết từ hub hoặc danh mục phù hợp |
| Sitemap có URL noindex hoặc redirect | Sitemap không đồng bộ | Sitemap report và crawler | Chỉ giữ URL chuẩn, có thể index |
| Request tăng đột biến sau migration | Google xử lý lại URL mới/cũ | Log, redirect map, sitemap | Theo dõi và bảo đảm redirect, canonical đúng |
| Crawl thấp ở website nhỏ, ổn định | Không có nhu cầu crawl lớn | Page Indexing, sitemap, thời gian cập nhật | Không cần tối ưu crawl budget chuyên sâu |

Một dấu hiệu đơn lẻ không đủ để xác nhận nguyên nhân. Hãy tìm bằng chứng từ ít nhất hai nguồn khi có thể.

## 14. Ví dụ thực hành: website thương mại điện tử có nhiều URL lọc

Giả sử một cửa hàng thiết bị thể thao có:
- 80.000 URL canonical duy nhất.
- Khoảng 1,2 triệu URL có thể crawl do các tổ hợp bộ lọc, sắp xếp và tham số.
- Máy chủ trả lời ổn định, TTFB tương đối thấp.
- Log cho thấy nhiều request đến URL sort và tổ hợp lọc ít sản phẩm.
- Một số trang danh mục và sản phẩm mới được liên kết nội bộ yếu.
- Search Console có nhiều URL ở trạng thái Discovered – currently not indexed.

Các số liệu trên là giả định để minh họa, không đại diện cho website thực tế.

### 14.1. Đặt giả thuyết

Có hai nhóm vấn đề cần kiểm tra:
1. URL inventory lớn hơn nhiều số trang độc đáo, làm bot khám phá nhiều biến thể ít giá trị.
2. Một số trang quan trọng chưa có đường liên kết và tín hiệu ưu tiên đủ rõ.

Vì máy chủ đang ổn định, chưa có bằng chứng cho thấy crawl capacity là nút thắt chính. Cần ưu tiên phân tích crawl demand và URL inventory.

### 14.2. Phân loại URL lọc

- Trang danh mục “Giày chạy bộ” là URL chính.
- Trang “Giày trail” có nhu cầu và sản phẩm riêng, có thể cần index.
- Trang “Giày trail + thương hiệu A” cần đánh giá riêng dựa trên nhu cầu và số lượng sản phẩm.
- Trang “Giày trail + size 40 + màu đen + giá tăng dần” chủ yếu là trạng thái lọc, không nhất thiết cần index.
- URL có session ID hoặc tham số tracking không nên tạo nội dung độc lập.

### 14.3. Hành động

1. Lập danh sách pattern URL từ log và crawler.
2. Xác định nhóm tổ hợp lọc có nhu cầu tìm kiếm riêng.
3. Giữ các trang danh mục có giá trị và chuẩn hóa URL.
4. Hạn chế liên kết đến các tổ hợp lọc không cần crawl.
5. Dùng robots.txt cho các không gian URL không muốn Google crawl sau khi đánh giá tác động.
6. Dùng noindex cho trang cần loại khỏi chỉ mục nhưng vẫn cần Google đọc chỉ thị.
7. Cập nhật sitemap để chỉ chứa URL chuẩn, quan trọng.
8. Bổ sung liên kết nội bộ đến danh mục và sản phẩm ưu tiên.
9. Theo dõi log và Search Console sau triển khai.

### 14.4. Đánh giá kết quả

Theo dõi:
- Tỷ lệ request đến URL lọc không cần thiết.
- Tỷ lệ crawl của URL ưu tiên.
- Tỷ lệ lỗi server và thời gian phản hồi.
- Trạng thái Discovered/Crawled trong Page Indexing.
- Lượt hiển thị và nhấp của danh mục, sản phẩm.
- Tỷ lệ chuyển đổi của các trang quan trọng.

Không đặt mục tiêu tổng request phải giảm một mức cố định. Nếu URL không cần thiết giảm nhưng trang quan trọng vẫn được crawl và cập nhật phù hợp, đó có thể là cải thiện dù tổng request thấp hơn.

## 15. Những hiểu lầm thường gặp về crawl budget

### 15.1. Website nào cũng cần tăng crawl budget

Không đúng. Website nhỏ hoặc ít cập nhật thường không bị giới hạn crawl theo cách ảnh hưởng đáng kể. Trước tiên hãy xác định có trang quan trọng nào thực sự bị chậm khám phá hoặc cập nhật hay không.

### 15.2. Tăng crawl rate sẽ tăng thứ hạng

Không đúng. Crawl nhiều hơn không phải yếu tố xếp hạng. Trang vẫn cần nội dung hữu ích, phù hợp truy vấn và đáp ứng các yêu cầu khác để có cơ hội xuất hiện.

### 15.3. Chặn robots.txt sẽ chuyển toàn bộ ngân sách sang URL khác

Không đúng. Google không bảo đảm chuyển request được giải phóng sang phần khác của website. Điều này chỉ có thể giúp tăng crawl ở nơi khác nếu hệ thống đang chạm giới hạn năng lực crawl.

### 15.4. Dùng noindex để tiết kiệm crawl budget

Không đúng nếu mục tiêu là tránh crawl. Google phải truy cập URL để đọc chỉ thị noindex. Hãy dùng noindex để loại trang khỏi chỉ mục; dùng robots.txt cho URL không muốn crawl sau khi đánh giá đúng mục đích.

### 15.5. URL có trong sitemap chắc chắn được crawl

Không đúng. Sitemap là gợi ý về URL mà chủ website muốn Google biết đến. Nó không bảo đảm mọi URL sẽ được crawl ngay hoặc được index.

### 15.6. Máy chủ nhanh sẽ tự động được crawl nhiều

Không đúng. Máy chủ khỏe cải thiện crawl capacity, nhưng crawl demand vẫn phụ thuộc vào kho URL, mức phổ biến, độ mới và chất lượng. Nếu không có nhu cầu crawl thêm, Google có thể không sử dụng hết năng lực phục vụ.

### 15.7. Crawl thấp luôn là lỗi kỹ thuật

Không đúng. Website ổn định, ít cập nhật hoặc có ít URL mới có thể được crawl thưa hơn một cách bình thường. Cần so sánh với nhu cầu cập nhật và trạng thái index.

## 16. Kế hoạch ưu tiên tối ưu crawl budget

Có thể chia công việc thành bốn nhóm:

| Nhóm ưu tiên | Công việc | Khi nào thực hiện |
|---|---|---|
| P0 – Sự cố phục vụ | Sửa 5xx, 429 ngoài ý muốn, timeout, host availability | Khi bot hoặc người dùng không truy cập ổn định |
| P1 – Kho URL | Giảm URL trùng, infinite spaces, tham số và soft 404 | Khi bot crawl nhiều URL ít giá trị |
| P2 – Khám phá trang quan trọng | Cập nhật sitemap, lastmod, internal links và taxonomy | Khi URL quan trọng khó được phát hiện |
| P3 – Tối ưu liên tục | Theo dõi template, cache, crawl logs và nhịp cập nhật | Sau khi nền tảng ổn định |

Thứ tự có thể thay đổi theo nguyên nhân. Nếu website có migration đang diễn ra hoặc trang quan trọng bị chặn robots, cần xử lý ngay dù chưa hoàn thành audit toàn diện.

## 17. Checklist phân tích crawl budget

### Quy mô và inventory
- [ ] Đã xác định phạm vi hostname.
- [ ] Đã phân biệt URL tổng với URL canonical duy nhất.
- [ ] Đã phân loại URL theo template và mục đích.
- [ ] Đã nhận diện URL filter, sort, session, tracking và duplicate.
- [ ] Đã xác định nhóm URL quan trọng cần crawl và cập nhật.

### Crawl capacity
- [ ] Đã xem Crawl Stats và host availability.
- [ ] Đã kiểm tra 5xx, 429 và timeout.
- [ ] Đã phân tích TTFB và thời gian phản hồi theo template.
- [ ] Đã đối chiếu log máy chủ với thời điểm lỗi.
- [ ] Đã xác minh request từ Googlebot thật.

### Crawl demand
- [ ] URL quan trọng có liên kết nội bộ phù hợp.
- [ ] Sitemap chứa URL chuẩn và được cập nhật.
- [ ] lastmod phản ánh thay đổi thực chất.
- [ ] Nội dung có giá trị và khác biệt.
- [ ] Nhịp cập nhật phù hợp mức độ thay đổi của trang.
- [ ] Đã kiểm tra các trạng thái Discovered/Crawled trong Search Console.

### Quản lý URL
- [ ] URL trùng lặp được hợp nhất hoặc chuẩn hóa.
- [ ] Bộ lọc và tham số có chính sách crawl/index rõ.
- [ ] robots.txt và noindex được dùng đúng mục đích.
- [ ] Trang đã xóa trả 404/410 hoặc chuyển hướng phù hợp.
- [ ] Không có soft 404 và redirect chain dài.
- [ ] Tài nguyên quan trọng để render không bị chặn nhầm.

### Theo dõi
- [ ] Có baseline về crawl request, response time và lỗi.
- [ ] Có chỉ số nội bộ cho URL ưu tiên và request không cần thiết.
- [ ] Đã kiểm tra lại sau triển khai.
- [ ] Có lịch rà soát theo quy mô và nhịp cập nhật website.
- [ ] Không dùng tăng tổng crawl request làm mục tiêu độc lập.

## 18. Tài liệu tham khảo chính thức

- [Google Crawling Infrastructure – Optimize your crawl budget](https://developers.google.com/crawling/docs/crawl-budget): định nghĩa crawl budget, crawl capacity limit, crawl demand, đối tượng website cần quan tâm và các thực hành quản lý URL.
- [Google Crawling Infrastructure – Myths and facts about crawling](https://developers.google.com/crawling/docs/myths-about-crawling): làm rõ các hiểu lầm về crawl rate, ranking, robots.txt, noindex và response code.
- [Google Search Central – Troubleshoot Google Search crawling errors](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors): cách kiểm tra availability, URL chưa được crawl, tốc độ phản hồi và hiệu quả crawl.
- [Google Search Central – Get started with Search](https://developers.google.com/search/docs/fundamentals/get-started): các thực hành tổng quan về crawlable links, sitemap và quản lý crawl budget.

Phân tích crawl budget cần bắt đầu bằng việc xác định website có thực sự gặp giới hạn crawl hay không. Khi phân biệt rõ crawl capacity với crawl demand, đo đúng quy mô URL độc đáo, nhận diện các biến thể không cần thiết và đối chiếu Search Console với log máy chủ, đội SEO có thể tìm đúng nguyên nhân và ưu tiên hành động. Mục tiêu là giúp Google khám phá và cập nhật những trang có giá trị trong điều kiện máy chủ ổn định, đồng thời giữ kho URL gọn và dễ quản lý; không phải tối đa hóa số lần bot truy cập website.
