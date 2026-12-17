# Điều tra tình huống sụt giảm lưu lượng bằng cây giả thuyết và bằng chứng

Khi lưu lượng tìm kiếm tự nhiên giảm, nhóm SEO thường nhận được một câu hỏi gấp: điều gì đã xảy ra và cần sửa gì trước? Nếu bắt đầu bằng một phỏng đoán như “Google vừa cập nhật thuật toán”, “website bị mất backlink” hoặc “nội dung đã cũ”, nhóm có thể dành nhiều ngày xử lý sai nguyên nhân. Một đợt giảm traffic có thể xuất phát từ dữ liệu đo lường, nhu cầu tìm kiếm, thứ hạng, tỷ lệ nhấp, khả năng thu thập dữ liệu, thay đổi website, chất lượng nội dung hoặc nhiều yếu tố cùng lúc.

Bài tập này rèn luyện cách điều tra theo cây giả thuyết. Người học bắt đầu bằng việc xác nhận mức giảm có thật, chia nhỏ dữ liệu theo nguồn và nhóm trang, đưa ra các giả thuyết có thể kiểm chứng, thu thập bằng chứng ủng hộ hoặc bác bỏ, rồi lập kế hoạch hành động theo mức độ ảnh hưởng. Mục tiêu là tạo được một kết luận có căn cứ và có thể bàn giao cho đội nội dung, kỹ thuật, phân tích dữ liệu hoặc quản lý.

Tình huống và dữ liệu trong bài hoàn toàn giả định. Chúng được tạo để luyện tập cách suy luận; không mô tả một website hoặc sự cố thực tế.

## 1. Mục tiêu học tập

Sau bài tập, người học có thể:

- Xác nhận phạm vi và mức độ sụt giảm bằng cách kiểm tra nguồn dữ liệu, khoảng thời gian và định nghĩa chỉ số.
- Phân biệt giảm impressions, clicks, CTR, sessions và chuyển đổi.
- Xây dựng cây giả thuyết từ biểu hiện tổng thể đến nguyên nhân có thể kiểm tra.
- Phân đoạn theo truy vấn, URL, thiết bị, quốc gia, loại trang và thời điểm triển khai.
- Sử dụng Search Console, analytics, log máy chủ, công cụ crawl và lịch sử thay đổi đúng mục đích.
- Đánh giá chất lượng bằng chứng, mức độ chắc chắn và tác động của từng giả thuyết.
- Đề xuất hành động có thứ tự ưu tiên, người phụ trách, tiêu chí nghiệm thu và cách theo dõi sau sửa.
- Viết báo cáo sự cố SEO ngắn gọn, tách biệt dữ kiện, giả thuyết, kết luận và việc còn cần xác minh.

## 2. Tình huống thực hành

Bạn là người phụ trách SEO cho một website thương mại điện tử bán thiết bị gia dụng. Trong cuộc họp tuần, quản lý báo rằng organic sessions giảm mạnh so với 28 ngày trước. Nhóm cần xác định liệu đây có phải là sự cố đo lường, biến động nhu cầu, mất khả năng hiển thị, giảm CTR hay lỗi website.

Website có ba nhóm trang chính: danh mục, bài viết hướng dẫn và trang sản phẩm. Phạm vi báo cáo là tìm kiếm tự nhiên trên Google tại thị trường Việt Nam. Dữ liệu dưới đây được trích xuất cho hai khoảng 28 ngày liên tiếp, đã hoàn tất:

- **Kỳ trước:** 28 ngày ngay trước kỳ hiện tại.
- **Kỳ hiện tại:** 28 ngày gần nhất đã hoàn tất.
- Các bộ lọc quốc gia, thiết bị và loại tìm kiếm được giữ giống nhau.
- Không có thay đổi định nghĩa chuyển đổi trong hai kỳ theo nhật ký analytics được cung cấp.

### Dữ liệu tổng quan

| Chỉ số | Kỳ trước | Kỳ hiện tại | Thay đổi |
|---|---:|---:|---:|
| Organic sessions (Analytics) | 120.000 | 90.000 | -25,0% |
| Search clicks (Search Console) | 78.000 | 60.000 | -23,1% |
| Search impressions | 2.400.000 | 2.250.000 | -6,25% |
| CTR | 3,25% | 2,67% | -0,58 điểm phần trăm |
| Average position | 9,1 | 10,4 | Giảm 1,3 vị trí về mức hiển thị |
| Organic leads (Analytics) | 2.400 | 1.800 | -25,0% |
| Lead conversion rate | 2,0% | 2,0% | Không đổi |

CTR được tính bằng clicks chia cho impressions. Average position là chỉ số tổng hợp theo báo cáo, không phải vị trí cố định của một từ khóa trong mọi lần tìm kiếm. Organic sessions và Search clicks là hai chỉ số khác định nghĩa; không yêu cầu chúng bằng nhau.

### Phân đoạn theo loại trang

| Nhóm trang | Clicks kỳ trước | Clicks hiện tại | Impressions kỳ trước | Impressions hiện tại | CTR kỳ trước | CTR hiện tại | Average position kỳ trước | Average position hiện tại |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Danh mục | 30.000 | 24.000 | 960.000 | 900.000 | 3,13% | 2,67% | 7,8 | 8,2 |
| Bài hướng dẫn | 24.000 | 18.000 | 900.000 | 850.000 | 2,67% | 2,12% | 9,8 | 11,6 |
| Sản phẩm | 24.000 | 18.000 | 540.000 | 500.000 | 4,44% | 3,60% | 9,1 | 9,8 |
| **Tổng** | **78.000** | **60.000** | **2.400.000** | **2.250.000** | **3,25%** | **2,67%** | — | — |

Các nhóm trang đều giảm clicks. Bài hướng dẫn có mức giảm average position rõ hơn hai nhóm còn lại. CTR giảm ở cả ba nhóm. Vì vậy, chỉ xem tổng traffic sẽ không đủ để xác định nhóm URL hoặc tín hiệu nào đóng góp nhiều nhất.

### Phân đoạn theo thiết bị

| Thiết bị | Clicks kỳ trước | Clicks hiện tại | Impressions kỳ trước | Impressions hiện tại | CTR kỳ trước | CTR hiện tại | Average position kỳ trước | Average position hiện tại |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Mobile | 58.000 | 42.000 | 1.650.000 | 1.500.000 | 3,52% | 2,80% | 9,2 | 10,9 |
| Desktop | 20.000 | 18.000 | 750.000 | 750.000 | 2,67% | 2,40% | 8,9 | 9,4 |
| **Tổng** | **78.000** | **60.000** | **2.400.000** | **2.250.000** | **3,25%** | **2,67%** | — | — |

Mức giảm clicks và CTR trên mobile lớn hơn desktop. Đây là dấu hiệu để điều tra theo thiết bị, chưa đủ để kết luận hiệu suất mobile là nguyên nhân duy nhất.

### Phân đoạn theo loại truy vấn

| Nhóm truy vấn | Clicks kỳ trước | Clicks hiện tại | Impressions kỳ trước | Impressions hiện tại | CTR kỳ trước | CTR hiện tại | Average position kỳ trước | Average position hiện tại |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Thương hiệu | 12.500 | 12.000 | 180.000 | 180.000 | 6,94% | 6,67% | 2,0 | 2,1 |
| Không thương hiệu | 65.500 | 48.000 | 2.220.000 | 2.070.000 | 2,95% | 2,32% | 9,8 | 11,7 |
| **Tổng** | **78.000** | **60.000** | **2.400.000** | **2.250.000** | **3,25%** | **2,67%** | — | — |

Nhóm truy vấn thương hiệu tương đối ổn định. Mức giảm tập trung ở truy vấn không thương hiệu, nơi clicks, CTR và average position đều xấu đi. Điều này gợi ý cần kiểm tra khả năng cạnh tranh và mức phù hợp của nội dung với nhu cầu tìm kiếm không thương hiệu.

### Dữ liệu kỹ thuật và lịch sử thay đổi

Thông tin được đội kỹ thuật và quản trị website cung cấp:

| Hạng mục | Kỳ trước | Kỳ hiện tại | Ghi chú |
|---|---|---|---|
| Canonical URL quan trọng trả `200` | 99,2% | 99,1% | Không thấy lỗi diện rộng |
| Số URL canonical được lập chỉ mục | 824 | 820 | Gần như ổn định |
| URL trong sitemap chính | 1.000 | 1.000 | Không có thay đổi lớn về phạm vi |
| Crawl requests trung bình/ngày | 25.200 | 24.900 | Tương đối ổn định |
| URL quan trọng bị `noindex` ngoài ý muốn | 0 | 0 | Chưa phát hiện qua mẫu kiểm tra |
| Mobile LCP p75 | 2,6 giây | 3,8 giây | Xấu đi sau lần phát hành giao diện |
| Mobile INP p75 | 190 ms | 260 ms | Xấu đi sau lần phát hành giao diện |
| Desktop LCP p75 | 2,1 giây | 2,2 giây | Gần như ổn định |

Lịch sử thay đổi trong kỳ hiện tại:

- **Ngày thứ 11 của kỳ:** phát hành phiên bản giao diện mobile mới. Sau phát hành, LCP và INP mobile xấu đi theo dữ liệu đo thực tế.
- **Ngày thứ 14 của kỳ:** thay đổi mẫu tạo title cho khoảng 140 URL sản phẩm. Title mới dùng cấu trúc chung, giảm phần mô tả thuộc tính sản phẩm; nội dung thân trang không đổi theo ghi chú phát hành.
- Không có migration domain, thay đổi robots toàn site, thay CMS hoặc thay đổi consent banner trong hai kỳ.
- Nhật ký không ghi nhận manual action hoặc cảnh báo bảo mật trong Search Console tại thời điểm kiểm tra.

Thông tin kỹ thuật là bằng chứng ban đầu từ báo cáo nội bộ. Người điều tra vẫn cần kiểm tra URL mẫu, HTML, log, báo cáo Search Console và dữ liệu thực tế trước khi kết luận.

### Dữ liệu analytics và chuyển đổi

- GA4 ghi nhận organic sessions giảm 25%, gần với mức giảm 23,1% của Search clicks.
- Tỷ lệ lead trên organic sessions giữ ở mức 2,0% trong cả hai kỳ.
- Không có thay đổi trong cấu hình channel grouping hoặc định nghĩa lead event theo nhật ký được bàn giao.
- Một mẫu kiểm tra tag trên các template chính cho thấy page_view vẫn được gửi; chưa có bằng chứng về việc mất tag diện rộng.

Các điểm này làm giả thuyết “chỉ do lỗi analytics” kém thuyết phục hơn, nhưng vẫn cần kiểm tra phạm vi tag, consent, attribution và các trang có biến động lớn.

## 3. Nhiệm vụ của người học

Hãy đóng vai người phụ trách điều tra sự cố SEO. Không được kết luận nguyên nhân chỉ từ dữ liệu tổng quan. Hãy tạo một hồ sơ điều tra có thể bàn giao cho quản lý và các nhóm liên quan.

### Nhiệm vụ A: Xác nhận mức giảm và chất lượng dữ liệu

1. Tính phần trăm thay đổi của sessions, clicks, impressions, CTR và leads.
2. Xác định chỉ số nào cho thấy mức giảm thực tế ở tìm kiếm và chỉ số nào phản ánh hành vi sau khi người dùng vào website.
3. Đánh giá xem chênh lệch giữa Search clicks và Analytics sessions có gợi ý lỗi đo lường diện rộng không.
4. Liệt kê những điều kiện cần giữ giống nhau khi so sánh hai kỳ.
5. Nêu những giới hạn còn lại của dữ liệu, chẳng hạn chưa có so sánh cùng kỳ năm trước hoặc dữ liệu theo từng truy vấn.

### Nhiệm vụ B: Xây dựng cây giả thuyết

Tạo cây nguyên nhân có ít nhất các nhánh:

- Sai lệch đo lường hoặc thay đổi analytics.
- Nhu cầu tìm kiếm hoặc mùa vụ giảm.
- Giảm impressions do mất thứ hạng hoặc giảm phạm vi truy vấn.
- CTR giảm do snippet, SERP hoặc thay đổi loại kết quả.
- Lỗi crawl, indexing, canonical, robots hoặc render.
- Thay đổi nội dung, metadata, internal links hoặc trải nghiệm trang.
- Cạnh tranh, backlink, thay đổi thị trường hoặc yếu tố bên ngoài.

Với mỗi nhánh, ghi ít nhất hai giả thuyết cụ thể có thể kiểm tra. Tránh dùng một nguyên nhân quá rộng như “SEO bị ảnh hưởng” làm giả thuyết.

### Nhiệm vụ C: Ghép bằng chứng với giả thuyết

Với từng giả thuyết, ghi:

- Dữ kiện hiện có ủng hộ.
- Dữ kiện hiện có phản đối hoặc chưa đủ.
- Báo cáo, URL, log hoặc phân đoạn tiếp theo cần kiểm tra.
- Kết quả nào sẽ khiến bạn chấp nhận hoặc bác bỏ giả thuyết.
- Mức tin cậy hiện tại: thấp, trung bình hoặc cao.

### Nhiệm vụ D: Khoanh vùng nguyên nhân có khả năng cao

Chọn tối đa ba giả thuyết ưu tiên điều tra. Giải thích tại sao chúng có thứ tự ưu tiên đó. Phân biệt rõ:

- Nguyên nhân đã được chứng minh.
- Yếu tố có tương quan về thời gian nhưng chưa chứng minh quan hệ nhân quả.
- Giả thuyết cần thêm dữ liệu.

### Nhiệm vụ E: Đề xuất kế hoạch hành động

Với từng hành động, nêu người phụ trách, mức ưu tiên, phạm vi URL, tiêu chí nghiệm thu, cách rollback nếu cần và chỉ số theo dõi sau khi sửa. Chia hành động thành xác minh ngay, sửa sau khi xác nhận và theo dõi dài hạn.

### Nhiệm vụ F: Viết báo cáo điều tra

Viết một bản tóm tắt dành cho quản lý trong khoảng 200–300 từ. Báo cáo cần nêu mức giảm, nhóm bị ảnh hưởng, bằng chứng quan trọng, nguyên nhân có khả năng cao, điểm chưa chắc chắn và bước tiếp theo.

## 4. Phương pháp điều tra theo từng bước

### Bước 1: Xác nhận đây là sụt giảm thực hay lỗi báo cáo

Trước tiên, kiểm tra:

- Khoảng thời gian có đủ ngày và đã hoàn tất dữ liệu chưa?
- Hai kỳ có cùng số ngày, quốc gia, thiết bị, loại tìm kiếm và bộ lọc không?
- Property Search Console có bao phủ đúng domain và phiên bản URL không?
- Analytics có thay đổi tag, consent, channel grouping, attribution, múi giờ hoặc định nghĩa event không?
- Có thay đổi bộ lọc internal traffic, referral exclusions hoặc cấu hình cross-domain không?
- Báo cáo có đang so sánh sessions với clicks hoặc users với sessions như thể chúng là cùng một chỉ số không?

Search Console đo tương tác trên kết quả tìm kiếm của Google; analytics đo phiên hoặc hành vi trên website theo cấu hình theo dõi. Hai nguồn có thể khác nhau do consent, trình chặn theo dõi, chuyển hướng, thời gian tải, attribution và cách định nghĩa. Hãy dùng xu hướng cùng chiều để kiểm tra tín hiệu, không yêu cầu số tuyệt đối phải khớp.

Nếu Analytics giảm mạnh nhưng Search clicks ổn định, hãy ưu tiên điều tra tracking, consent, redirect, tốc độ tải hoặc phân loại channel. Nếu cả Search clicks và Analytics sessions cùng giảm, cần tiếp tục điều tra tìm kiếm, đồng thời vẫn xác minh tracking.

### Bước 2: Phân rã traffic thành các thành phần

Một mô hình đơn giản giúp định hướng điều tra:

\[
\text{Clicks} \approx \text{Impressions} \times \text{CTR}
\]

Với website:

\[
\text{Organic sessions} \approx \text{Search clicks} \times \text{Tỷ lệ click được ghi nhận thành session}
\]

Đây là mô hình chẩn đoán, không phải đẳng thức tuyệt đối. Impressions phụ thuộc cả nhu cầu lẫn khả năng hiển thị; CTR phụ thuộc vị trí, loại truy vấn, snippet, SERP và thiết bị. Tỷ lệ clicks thành sessions có thể thay đổi do consent, tốc độ tải, chuyển hướng hoặc cấu hình analytics.

Từ đó, phân biệt các biểu hiện:

| Biểu hiện | Nhóm nguyên nhân cần điều tra |
|---|---|
| Impressions giảm mạnh, CTR tương đối ổn định | Nhu cầu, phạm vi truy vấn, thứ hạng, indexing hoặc mất URL |
| Impressions ổn định, clicks giảm | CTR, vị trí, snippet, SERP features hoặc thay đổi truy vấn |
| Impressions và CTR cùng giảm | Có thể vừa mất hiển thị vừa giảm sức hấp dẫn kết quả; cần phân đoạn sâu hơn |
| Search clicks ổn định nhưng sessions giảm | Analytics, consent, redirect, tải trang hoặc phân loại channel |
| Sessions ổn định nhưng leads giảm | Form, CTA, trải nghiệm chuyển đổi, chất lượng traffic hoặc tracking event |
| Chỉ một nhóm URL giảm | Template, loại trang, nội dung, internal links hoặc vấn đề kỹ thuật cục bộ |

### Bước 3: Phân đoạn để tìm nơi bắt đầu biến động

Không chỉ xem toàn site. Tạo các lát cắt:

- **Theo URL và nhóm trang:** trang chủ, danh mục, sản phẩm, bài viết, trang địa phương và landing page.
- **Theo truy vấn:** thương hiệu/không thương hiệu, truy vấn chính, nhóm chủ đề, truy vấn mới và truy vấn mất clicks.
- **Theo thiết bị:** mobile, desktop và tablet nếu dữ liệu đủ lớn.
- **Theo quốc gia/ngôn ngữ:** thị trường chính và các thị trường phụ.
- **Theo thời gian:** ngày, tuần, trước/sau lần deploy hoặc thay đổi nội dung.
- **Theo template:** URL cùng loại có giảm đồng thời hay chỉ một số mẫu.

Hãy xác định nhóm đóng góp lớn nhất vào số clicks bị mất. Một URL giảm 80% nhưng trước đó chỉ có 20 clicks có thể ít quan trọng hơn một nhóm trang giảm 15% trên nền 30.000 clicks.

### Bước 4: Kiểm tra crawl và indexing

Đối với URL quan trọng, kiểm tra:

1. URL có trả về mã HTTP phù hợp không? Có 4xx, 5xx, timeout hoặc chuỗi chuyển hướng không?
2. `robots.txt`, meta robots và `X-Robots-Tag` có thay đổi không?
3. Canonical có trỏ về URL đúng và nhất quán không?
4. Trang có trong sitemap và có liên kết nội bộ có thể crawl không?
5. Nội dung chính có xuất hiện trong HTML hoặc sau kết xuất không?
6. Có thay đổi template làm mất nội dung, title, heading, liên kết hoặc dữ liệu có cấu trúc không?
7. Search Console báo URL bị loại khỏi chỉ mục vì lý do gì? Có tăng đột ngột ở một nhóm cụ thể không?

Đừng đồng nhất số URL trong báo cáo indexing với tổng URL tồn tại trên website. Hãy so sánh cùng phạm vi, canonical và loại trang. Một số URL được crawl nhưng không lập chỉ mục có thể là bình thường nếu chúng trùng lặp, ít giá trị hoặc không cần xuất hiện trong tìm kiếm.

### Bước 5: Kiểm tra nội dung và mức phù hợp với truy vấn

Với nhóm truy vấn bị mất clicks hoặc vị trí, kiểm tra:

- Nội dung còn trả lời đúng ý định tìm kiếm không?
- Trang có thiếu dữ liệu, ví dụ, hướng dẫn hoặc thông tin cập nhật quan trọng không?
- Title, H1 và đoạn mở đầu có mô tả đúng nội dung không?
- Có hai hoặc nhiều URL cùng nhắm một ý định và luân phiên xuất hiện không?
- Nội dung có bị rút gọn, chuyển vị trí hoặc ẩn sau tương tác sau lần deploy không?
- Trang có bị thay đổi giá, tồn kho, thông số, chính sách hoặc phạm vi phục vụ không?
- Các trang cạnh tranh có bổ sung thông tin, định dạng hoặc bằng chứng mới không?

Không kết luận nội dung kém chỉ vì traffic giảm. Hãy so sánh các truy vấn cụ thể, trang đang xếp hạng, nội dung hiện tại và loại kết quả đang xuất hiện. Nếu truy vấn thay đổi ý định hoặc SERP thay đổi loại trang ưu tiên, có thể cần điều chỉnh loại nội dung thay vì chỉ thêm từ khóa.

### Bước 6: Kiểm tra SERP, CTR và đối thủ

Khi impressions không giảm nhiều nhưng clicks giảm, kiểm tra:

- Title và snippet có thay đổi sau khi cập nhật metadata không?
- Vị trí trung bình có giảm ở nhóm truy vấn nào?
- SERP có thêm quảng cáo, bản đồ, video, hình ảnh, AI Overviews hoặc tính năng khác làm thay đổi hành vi nhấp không?
- Đối thủ có thay đổi tiêu đề, giá, ưu đãi, đánh giá, nội dung hoặc định dạng kết quả không?
- Truy vấn có chuyển từ ý định tìm website sang tìm câu trả lời trực tiếp không?
- Có thay đổi về thiết bị hoặc vị trí địa lý làm kết quả khác đi không?

Ghi lại truy vấn, thị trường, thiết bị, thời điểm và ảnh chụp SERP khi so sánh. Không dùng một lần tìm kiếm cá nhân làm bằng chứng cho xu hướng toàn bộ thị trường.

### Bước 7: Đối chiếu lịch sử thay đổi và yếu tố bên ngoài

Tập hợp lịch sử:

- Deploy giao diện, template, CMS, JavaScript, CDN, robots, sitemap hoặc canonical.
- Thay đổi nội dung hàng loạt, title, H1, internal links, redirect hoặc schema.
- Chiến dịch thương hiệu, quảng cáo, giá, khuyến mại, tồn kho và phạm vi kinh doanh.
- Thay đổi tracking, consent, analytics và hệ thống chuyển đổi.
- Thay đổi backlink đáng kể, nội dung bị gỡ hoặc đối tác ngừng liên kết.
- Biến động mùa vụ, ngày lễ, nhu cầu thị trường, đối thủ và cập nhật hệ thống tìm kiếm.

Đặt các sự kiện lên cùng dòng thời gian với clicks, impressions, CTR, sessions và lỗi kỹ thuật. Sự kiện xảy ra trước khi traffic giảm là manh mối để kiểm tra, chưa phải bằng chứng nhân quả.

## 5. Cây giả thuyết điều tra

Sử dụng cây sau làm khung. Có thể bổ sung nhánh tùy loại website và dấu hiệu ban đầu.

```mermaid
flowchart TD
    A[Organic traffic giảm] --> B{Dữ liệu đo lường có đáng tin?}
    B -- Không --> B1[Kiểm tra tag, consent, attribution, redirect và bộ lọc]
    B -- Có --> C{Search clicks có giảm?}
    C -- Không --> C1[Điều tra analytics, tải trang và phân loại channel]
    C -- Có --> D{Impressions có giảm?}
    D -- Có --> E[Điều tra nhu cầu, thứ hạng, indexing và phạm vi truy vấn]
    D -- Không hoặc giảm ít --> F[Điều tra CTR, snippet và SERP]
    E --> G{Giảm trên toàn site hay một phân đoạn?}
    G -- Toàn site --> H[Kiểm tra thay đổi rộng, thuật toán, domain và thị trường]
    G -- Một phân đoạn --> I[Kiểm tra template, nội dung, canonical và liên kết]
    F --> J{Có thay đổi metadata hoặc SERP?}
    J -- Có --> K[Đối chiếu trước/sau và kiểm tra truy vấn mẫu]
    J -- Chưa rõ --> L[So sánh đối thủ, thiết bị và loại truy vấn]
    H --> M[Tổng hợp bằng chứng và mức tin cậy]
    I --> M
    K --> M
    L --> M
    B1 --> M
    C1 --> M
    M --> N[Ưu tiên hành động, nghiệm thu và theo dõi]
```

### Danh mục giả thuyết mẫu

| Mã | Giả thuyết | Dấu hiệu có thể quan sát | Bằng chứng cần thu thập |
|---|---|---|---|
| H1 | Analytics ghi nhận thiếu sessions | Search clicks ổn định nhưng sessions giảm; tag hoặc consent thay đổi | Tag coverage, debug events, consent logs, redirect và channel grouping |
| H2 | Nhu cầu tìm kiếm giảm | Impressions giảm trên nhiều URL/truy vấn cùng chủ đề; dữ liệu thị trường cũng giảm | So sánh cùng kỳ năm trước, Trends, dữ liệu quảng cáo và truy vấn theo chủ đề |
| H3 | Website mất thứ hạng ở truy vấn không thương hiệu | Average position xấu đi và clicks giảm ở nhóm non-brand | Query/page report, SERP theo thị trường và lịch sử thứ hạng |
| H4 | CTR giảm do snippet hoặc SERP thay đổi | Impressions ít đổi hơn clicks; CTR giảm theo truy vấn | Title trước/sau, ảnh chụp SERP, loại kết quả và thiết bị |
| H5 | Một nhóm URL gặp lỗi indexing | URL quan trọng bị loại, canonical/noindex/robots thay đổi | URL Inspection, Page indexing, crawl và HTML response |
| H6 | Deploy làm giảm trải nghiệm mobile | Mobile giảm mạnh hơn desktop; CWV hoặc lỗi tương tác xấu đi sau deploy | RUM, Core Web Vitals, kiểm tra template, JS errors và waterfall |
| H7 | Thay đổi nội dung làm giảm mức phù hợp | Trang bị rút gọn, thiếu nội dung hoặc thay đổi ý định | Diff nội dung, phiên bản CMS, query mapping và đánh giá SERP |
| H8 | Thay đổi title làm giảm sức hấp dẫn snippet | Nhóm URL được đổi title có CTR giảm tương đối nhiều | Danh sách URL bị đổi, title cũ/mới, CTR theo URL/query và SERP |
| H9 | Backlink quan trọng bị mất | Một số trang mất referring domains hoặc liên kết có liên quan | Báo cáo backlink theo URL, trang nguồn, thời điểm và tình trạng liên kết |
| H10 | Đối thủ hoặc tính năng SERP chiếm thêm sự chú ý | Thứ hạng không đổi nhiều nhưng CTR giảm | SERP snapshot, loại tính năng và thay đổi của trang cạnh tranh |

Một giả thuyết có thể cùng tồn tại với giả thuyết khác. Ví dụ, vị trí giảm làm CTR giảm; thay đổi snippet có thể làm CTR giảm thêm. Hãy tìm đóng góp tương đối của từng yếu tố thay vì ép chọn một nguyên nhân duy nhất.

## 6. Đọc dữ liệu tình huống và xác định hướng điều tra

Phần này là hướng dẫn tự đối chiếu sau khi người học đã tự lập cây giả thuyết. Nó minh họa cách diễn giải bằng chứng hiện có, không phải kết luận về một website thật.

### Tín hiệu 1: Sụt giảm tìm kiếm là có thật

Search clicks giảm 23,1% trong khi Analytics sessions giảm 25,0%. Hai nguồn có định nghĩa khác nhau nhưng cùng cho thấy xu hướng giảm đáng kể. Leads cũng giảm 25%, trong khi lead conversion rate giữ ở mức 2,0%. Điều này cho thấy số lead giảm chủ yếu đi cùng mức giảm lượng truy cập tự nhiên trong bộ dữ liệu, chưa có dấu hiệu rõ rằng tỷ lệ chuyển đổi sau khi vào site bị suy giảm.

Giả thuyết chỉ do analytics bị lỗi không được dữ liệu hiện có hỗ trợ mạnh. Tuy vậy, vẫn nên kiểm tra tag trên các template có traffic lớn và các trang bị giảm mạnh trước khi đóng nhánh đo lường.

### Tín hiệu 2: CTR và thứ hạng đều xấu đi

Impressions giảm 6,25%, ít hơn nhiều so với clicks giảm 23,1%. CTR giảm từ 3,25% xuống 2,67%, còn average position chuyển từ 9,1 xuống 10,4. Điều này cho thấy giảm lượt nhấp không chỉ đi cùng việc mất số lần hiển thị. Cần điều tra cả vị trí lẫn sức hấp dẫn của kết quả.

Nhóm non-brand giảm mạnh hơn nhóm thương hiệu: clicks non-brand giảm từ 65.500 xuống 48.000, trong khi impressions giảm khoảng 6,8% và CTR giảm từ 2,95% xuống 2,32%. Đây là phân đoạn nên được ưu tiên vì phần lớn mức giảm nằm ở nhu cầu không thương hiệu.

### Tín hiệu 3: Mobile và bài hướng dẫn cần được kiểm tra sâu

Mobile giảm 27,6% clicks, trong khi desktop giảm 10%. Mobile LCP và INP cùng xấu đi sau lần phát hành giao diện. Mối liên hệ thời gian này tạo ra giả thuyết đáng kiểm tra về trải nghiệm mobile, JavaScript và template. Tuy nhiên, cần xem dữ liệu theo URL và truy vấn, kiểm tra RUM và lỗi thực tế; Core Web Vitals xấu đi không tự chứng minh đó là nguyên nhân duy nhất của giảm thứ hạng.

Bài hướng dẫn có average position giảm từ 9,8 xuống 11,6, lớn hơn nhóm danh mục và sản phẩm. Hãy kiểm tra thay đổi nội dung, tính đầy đủ, ý định tìm kiếm, cạnh tranh và liên kết nội bộ ở nhóm URL này.

### Tín hiệu 4: Metadata sản phẩm là một nhánh có thể kiểm chứng

Khoảng 140 URL sản phẩm đổi sang mẫu title chung trong kỳ. Nhóm sản phẩm giảm CTR từ 4,44% xuống 3,60%, đồng thời average position xấu đi từ 9,1 xuống 9,8. Vì thay đổi title chỉ áp dụng cho một tập URL xác định, có thể so sánh các URL bị đổi với nhóm URL tương đồng không bị đổi.

Không nên khẳng định title mới gây ra toàn bộ mức giảm sản phẩm. Cần đối chiếu danh sách URL, ngày thay đổi, truy vấn, vị trí, CTR và SERP. Nếu nhóm bị đổi có CTR giảm mạnh hơn nhóm đối chứng trong cùng điều kiện, giả thuyết sẽ được củng cố.

### Tín hiệu 5: Chưa có bằng chứng về lỗi indexing diện rộng

Số URL canonical được lập chỉ mục, sitemap và crawl requests gần như ổn định. Mẫu kiểm tra chưa phát hiện `noindex` diện rộng hoặc lỗi canonical phổ biến. Vì vậy, giả thuyết toàn website bị chặn crawl hoặc mất index không phải nhánh ưu tiên cao nhất hiện tại.

Điều này không loại trừ lỗi cục bộ. Cần kiểm tra URL thuộc nhóm mất clicks, nhất là các trang sản phẩm và bài hướng dẫn quan trọng, để tìm lỗi theo template hoặc một nhóm URL cụ thể.

### Hướng điều tra ưu tiên từ dữ liệu hiện có

1. Đối chiếu nhóm non-brand theo URL và truy vấn, đặc biệt bài hướng dẫn có mức giảm vị trí lớn.
2. Kiểm tra ảnh hưởng của phát hành mobile trên cùng nhóm URL, so sánh mobile/desktop và trước/sau deploy.
3. Đánh giá 140 URL sản phẩm có title thay đổi bằng nhóm đối chứng tương đồng.
4. Kiểm tra SERP, đối thủ và biến động nhu cầu để tách ảnh hưởng thị trường khỏi thay đổi nội bộ.
5. Hoàn tất kiểm tra tracking và indexing ở cấp URL để đóng các nhánh rủi ro nền tảng.

## 7. Cách đánh giá bằng chứng và mức tin cậy

Không phải bằng chứng nào cũng có trọng lượng như nhau. Một lời nhận xét trong cuộc họp là tín hiệu để điều tra; báo cáo gốc, log hoặc phép thử có đối chứng thường có sức thuyết phục cao hơn.

### Thang mức tin cậy

| Mức | Tiêu chí | Cách ghi trong báo cáo |
|---|---|---|
| Thấp | Chỉ có tương quan thời gian, dữ liệu ít hoặc chưa kiểm tra nguồn | “Có dấu hiệu”, “cần xác minh”, “chưa đủ căn cứ” |
| Trung bình | Có nhiều dữ kiện cùng hướng và phạm vi ảnh hưởng tương ứng, nhưng chưa loại trừ được yếu tố khác | “Nhiều khả năng góp phần”, kèm giới hạn |
| Cao | Có bằng chứng trực tiếp, tái hiện được hoặc phép so sánh hợp lý; các giả thuyết thay thế chính đã được kiểm tra | “Được xác nhận trong phạm vi kiểm tra”, nêu rõ phạm vi |

Tránh dùng từ “nguyên nhân chắc chắn” khi chỉ có một lần deploy xảy ra trước khi traffic giảm. Để củng cố quan hệ nhân quả, hãy tìm dấu hiệu cụ thể trong template bị thay đổi, so sánh nhóm bị ảnh hưởng với nhóm tương đồng không bị ảnh hưởng và kiểm tra xem kết quả có thay đổi sau khi sửa hay không.

### Mẫu bảng bằng chứng

| Giả thuyết | Bằng chứng ủng hộ | Bằng chứng phản đối/thiếu | Kiểm tra tiếp theo | Tin cậy |
|---|---|---|---|---|
| H1 – Lỗi analytics | Sessions giảm cùng chiều với clicks | Tỷ lệ lead giữ nguyên; tag mẫu vẫn gửi page_view | Kiểm tra template và consent theo URL giảm mạnh | Thấp |
| H3 – Mất thứ hạng non-brand | Clicks non-brand và average position xấu đi | Chưa có dữ liệu query-level đầy đủ | Xuất query/page theo thiết bị và nhóm chủ đề | Trung bình |
| H6 – Deploy mobile | Mobile giảm mạnh hơn; LCP/INP xấu đi sau deploy | Chưa chứng minh tác động lên từng URL và thứ hạng | RUM, kiểm tra template và nhóm đối chứng desktop | Trung bình |
| H8 – Title sản phẩm | 140 URL đổi title; CTR nhóm sản phẩm giảm | Chưa có so sánh URL bị đổi và không bị đổi | Phân tích cohort URL theo thời điểm đổi title | Trung bình |
| H5 – Lỗi indexing diện rộng | Không có bằng chứng trực tiếp | Index count, crawl và sitemap ổn định | Kiểm tra URL trọng yếu và lý do loại trừ theo nhóm | Thấp |

Các mức tin cậy trong bảng chỉ là đánh giá ban đầu từ dữ liệu bài tập. Người học có thể đưa ra mức khác nếu giải thích rõ cách cân nhắc bằng chứng.

## 8. Thiết kế kiểm tra để xác nhận nguyên nhân

### Kiểm tra cohort URL bị thay title

Tạo hai nhóm:

- **Nhóm thử nghiệm quan sát:** URL sản phẩm nằm trong 140 trang được đổi title.
- **Nhóm so sánh:** URL sản phẩm tương đồng không đổi title trong kỳ, nếu có.

Ghép cặp theo loại sản phẩm, mức clicks trước thay đổi, vị trí, impressions và thiết bị. So sánh CTR và clicks trước/sau, đồng thời ghi nhận biến động vị trí và tồn kho. Nếu chỉ nhóm đổi title giảm CTR rõ hơn trong khi vị trí và điều kiện khác tương đương, giả thuyết title có thêm bằng chứng. Nếu cả hai nhóm giảm tương tự, cần xem nguyên nhân rộng hơn như SERP hoặc nhu cầu.

Đây là phân tích quan sát, không phải thử nghiệm ngẫu nhiên hoàn hảo. Kết luận cần nêu các yếu tố không kiểm soát được.

### Kiểm tra ảnh hưởng của phát hành mobile

- Lấy danh sách template và URL được phát hành.
- Kiểm tra LCP element, tài nguyên chặn hiển thị, ảnh, font, JavaScript và thời gian phản hồi máy chủ.
- Kiểm tra INP theo tương tác thực tế, đặc biệt bộ lọc, menu, tìm kiếm và nút mua hàng.
- So sánh RUM theo nhóm URL, thiết bị và phiên bản giao diện.
- Kiểm tra HTML ban đầu và nội dung sau kết xuất để xác định nội dung chính có bị trì hoãn hoặc mất không.
- So sánh các URL mobile bị ảnh hưởng với URL cùng loại ít bị ảnh hưởng hoặc template desktop tương ứng.

Nếu cần rollback hoặc tối ưu, thực hiện theo quy trình phát hành của đội kỹ thuật, lưu phiên bản và kiểm tra sau deploy. Không thay đổi đồng thời nhiều thành phần khiến không thể xác định sửa đổi nào tạo ra khác biệt.

### Kiểm tra nhóm bài hướng dẫn

Với các URL có mức giảm vị trí rõ:

1. Xuất truy vấn, clicks, impressions, CTR và vị trí theo từng URL.
2. Xác định truy vấn nào mất nhiều clicks nhất và liệu trang có còn đúng ý định không.
3. So sánh phiên bản nội dung trước/sau các lần sửa gần nhất.
4. Kiểm tra title, H1, phần mở đầu, dữ liệu, nguồn, ngày cập nhật và internal links.
5. Xem SERP tại cùng thị trường, ngôn ngữ và thiết bị để xác định loại nội dung đang được ưu tiên.
6. Kiểm tra trang có bị cannibalization, canonical sai hoặc liên kết nội bộ suy yếu không.

Chỉ đề xuất cập nhật nội dung sau khi xác định khoảng trống cụ thể. Tránh viết lại toàn bộ bài chỉ vì average position giảm.

### Kiểm tra nhu cầu và yếu tố bên ngoài

So sánh nhóm truy vấn với cùng kỳ năm trước nếu có dữ liệu, đồng thời xem dữ liệu xu hướng thị trường, quảng cáo tìm kiếm, nhu cầu sản phẩm và mùa vụ. Dùng nhiều nguồn hỗ trợ vì công cụ xu hướng và ước lượng volume có sai số. Kiểm tra đối thủ và tính năng SERP theo một tập truy vấn cố định.

Nếu nhu cầu giảm trên toàn thị trường, website có thể giảm impressions mà không có lỗi kỹ thuật. Khi đó, hành động phù hợp có thể là điều chỉnh dự báo, nội dung theo mùa, danh mục hoặc thị trường; không nhất thiết sửa hàng loạt metadata.

## 9. Kế hoạch hành động và ưu tiên

Một kế hoạch điều tra tốt phải chuyển bằng chứng thành công việc có thể nghiệm thu. Phân loại hành động theo mức cấp thiết:

| Thời điểm | Hành động | Chủ sở hữu gợi ý | Tiêu chí hoàn tất |
|---|---|---|---|
| Ngay | Xác nhận dữ liệu Search Console và Analytics, bộ lọc, ngày hoàn tất và cấu hình tracking | SEO + Analytics | Có bản baseline đã kiểm tra và ghi giới hạn dữ liệu |
| Ngay | Kiểm tra URL trọng yếu bị giảm mạnh: status, robots, canonical, render và sitemap | Technical SEO + Dev | Không có lỗi chặn crawl/index ngoài ý muốn hoặc có ticket xử lý rõ |
| 1–2 ngày | Phân đoạn non-brand theo URL, truy vấn, thiết bị và loại trang | SEO Analyst | Có danh sách nhóm đóng góp lớn nhất vào clicks bị mất |
| 1–3 ngày | Phân tích cohort 140 URL đổi title | SEO + Content | Có so sánh URL đổi/không đổi và khuyến nghị có bằng chứng |
| 1–3 ngày | Kiểm tra RUM, LCP/INP và lỗi giao diện mobile | Frontend + QA | Xác định thành phần gây suy giảm và kế hoạch sửa/rollback |
| Sau xác minh | Sửa metadata hoặc giao diện theo phạm vi đã chứng minh | Content/Dev | Kiểm tra trước/sau trên URL mẫu và không phát sinh lỗi mới |
| Theo dõi | Đánh giá clicks, impressions, CTR, vị trí, sessions và leads | SEO + Analytics | Báo cáo theo cùng định nghĩa, phân đoạn và khoảng thời gian |

### Quy tắc hành động

- Xử lý trước lỗi kỹ thuật rõ ràng có thể làm mất quyền truy cập hoặc lập chỉ mục.
- Với thay đổi metadata, thử nghiệm hoặc khôi phục theo cohort nếu có thể; tránh sửa đồng loạt khi chưa biết phạm vi ảnh hưởng.
- Với cải thiện Core Web Vitals, ưu tiên sửa nguyên nhân kỹ thuật có thể tái hiện và xác nhận bằng dữ liệu thực tế.
- Với nội dung, bổ sung thông tin còn thiếu và nguồn xác minh; không chỉ tăng số từ.
- Không mua backlink, disavow hàng loạt, xóa nội dung hoặc thay URL diện rộng chỉ vì traffic giảm nếu chưa có bằng chứng phù hợp.
- Mọi thay đổi có phạm vi lớn cần owner, kế hoạch kiểm thử, tiêu chí rollback và change log.

### Tiêu chí nghiệm thu

Một hành động chỉ nên đóng khi:

1. Phạm vi URL hoặc template đã được ghi rõ.
2. Thay đổi đã được triển khai và có bằng chứng như ticket, commit, ảnh chụp hoặc log.
3. Kiểm tra sau triển khai xác nhận nội dung, status code, canonical, robots và liên kết đúng.
4. Chỉ số kỹ thuật liên quan đã được đo lại nếu hành động nhắm tới hiệu suất.
5. Có ngày đánh giá lại và người theo dõi kết quả tìm kiếm.

Không yêu cầu traffic phục hồi ngay lập tức mới được đóng một ticket sửa lỗi kỹ thuật. Ticket có thể được đóng khi lỗi đã sửa và kiểm thử đạt; hiệu suất SEO cần được theo dõi riêng theo thời gian.

## 10. Mẫu báo cáo điều tra

Sử dụng mẫu dưới đây để bàn giao cho quản lý:

```text
SỰ CỐ: Organic traffic giảm
PHẠM VI: Domain / thị trường / thiết bị / khoảng thời gian
MỨC ĐỘ: Cao / Trung bình / Thấp

1. Biểu hiện
- Sessions:
- Search clicks:
- Impressions:
- CTR:
- Average position:
- Leads hoặc chuyển đổi:

2. Phân đoạn bị ảnh hưởng
- Nhóm URL:
- Nhóm truy vấn:
- Thiết bị:
- Thị trường:

3. Bằng chứng đã xác minh
- Dữ kiện:
- Nguồn và thời điểm:
- Phạm vi kiểm tra:

4. Giả thuyết
- H1 / mức tin cậy / bằng chứng:
- H2 / mức tin cậy / bằng chứng:
- H3 / mức tin cậy / bằng chứng:

5. Kết luận hiện tại
- Nguyên nhân đã xác nhận:
- Yếu tố có thể góp phần:
- Điểm chưa đủ dữ liệu:

6. Hành động
- Việc cần làm / owner / hạn:
- Tiêu chí nghiệm thu:
- Rollback nếu cần:

7. Theo dõi
- Chỉ số:
- Phân đoạn:
- Ngày đánh giá lại:
```

### Ví dụ tóm tắt điều tra từ dữ liệu giả định

Trong kỳ hiện tại, organic sessions giảm 25% và Search clicks giảm 23,1%, cho thấy sụt giảm không chỉ xuất hiện trong analytics. Impressions giảm 6,25%, trong khi CTR và average position cùng xấu đi. Mức giảm tập trung ở truy vấn không thương hiệu và thiết bị mobile; bài hướng dẫn có mức giảm vị trí lớn hơn các nhóm trang còn lại. Số URL được lập chỉ mục, sitemap và crawl requests tương đối ổn định nên chưa có bằng chứng về lỗi indexing diện rộng. Hai thay đổi nội bộ cần ưu tiên kiểm tra là phát hành giao diện mobile, sau đó LCP/INP xấu đi, và mẫu title mới áp dụng cho khoảng 140 URL sản phẩm. Cần đối chiếu RUM và template để xác định tác động mobile, đồng thời so sánh cohort URL đổi title với nhóm tương đồng không đổi. Hiện chưa đủ bằng chứng để quy toàn bộ mức giảm cho một thay đổi duy nhất. Trong lúc điều tra, kiểm tra URL quan trọng và tracking, sau đó triển khai sửa theo phạm vi được xác nhận và theo dõi clicks, CTR, vị trí, sessions cùng leads.

## 11. Bài làm cần nộp

Hồ sơ thực hành cần có:

1. **Bảng xác nhận dữ liệu:** phép tính thay đổi, định nghĩa, nguồn và giới hạn.
2. **Cây giả thuyết:** các nhánh nguyên nhân và giả thuyết cụ thể.
3. **Bảng bằng chứng:** dữ kiện ủng hộ, phản đối, kiểm tra tiếp theo và mức tin cậy.
4. **Phân đoạn ưu tiên:** URL, truy vấn, thiết bị và nhóm trang đóng góp nhiều nhất vào mức giảm.
5. **Kế hoạch hành động:** việc làm, owner, ưu tiên, tiêu chí nghiệm thu, rollback và ngày đánh giá lại.
6. **Báo cáo quản lý:** tóm tắt 200–300 từ, tách kết luận đã xác nhận khỏi giả thuyết.

### Rubric đánh giá

| Tiêu chí | Trọng số | Đạt tốt khi |
|---|---:|---|
| Xác nhận dữ liệu | 20% | Tính đúng mức thay đổi, phân biệt chỉ số và nêu giới hạn so sánh |
| Cây giả thuyết | 20% | Có nhánh đo lường, demand, ranking, CTR, technical, content và external |
| Phân đoạn và bằng chứng | 25% | Dùng dữ liệu theo URL/query/device/page type và không suy luận vượt quá bằng chứng |
| Kết luận và ưu tiên | 15% | Xác định được nhánh đáng kiểm tra trước, thể hiện mức tin cậy và giả thuyết thay thế |
| Kế hoạch hành động | 10% | Có owner, acceptance criteria, rollback và cách theo dõi |
| Báo cáo | 10% | Ngắn gọn, rõ dữ kiện, nguyên nhân, giới hạn và bước tiếp theo |

Một bài làm chưa đạt nếu chỉ nêu “Google cập nhật thuật toán” mà không có phân đoạn, không kiểm tra dữ liệu và không đưa ra bằng chứng. Một bài làm tốt phải cho người khác khả năng tái hiện các bước kiểm tra và hiểu tại sao một giả thuyết được ưu tiên.

## 12. Lỗi thường gặp khi điều tra sụt giảm

| Lỗi | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Chỉ xem tổng sessions | Không biết giảm đến từ URL, truy vấn hay thiết bị nào | Kết hợp Analytics và Search Console, phân đoạn nhiều chiều |
| So sánh hai kỳ khác số ngày hoặc khác bộ lọc | Tạo kết luận sai | Chuẩn hóa khoảng thời gian, thị trường, thiết bị và loại tìm kiếm |
| Coi clicks bằng sessions | Hiểu nhầm dữ liệu tracking | Giữ định nghĩa riêng và dùng xu hướng để đối chiếu |
| Quy ngay cho cập nhật thuật toán | Bỏ qua lỗi kỹ thuật hoặc thay đổi nội bộ | Kiểm tra lịch deploy, query/page, indexing và SERP trước |
| Chỉ nhìn average position | Bỏ qua CTR, impressions và cơ cấu truy vấn | Phân tích từng nhóm truy vấn và URL |
| Thấy deploy trước khi giảm thì kết luận deploy gây ra | Nhầm tương quan thời gian với nhân quả | Kiểm tra phạm vi ảnh hưởng, cohort và khả năng tái hiện |
| Sửa title toàn site ngay lập tức | Khó xác định tác động và tăng rủi ro | Kiểm tra nhóm URL, thử có kiểm soát và lưu phiên bản cũ |
| Xóa hoặc gộp nhiều bài để giảm cannibalization | Có thể làm mất traffic và backlink đang có | Xác minh URL nào cạnh tranh cùng ý định rồi mới quyết định |
| Disavow backlink hàng loạt | Có thể loại bỏ tín hiệu liên kết hữu ích và không giải quyết nguyên nhân | Chỉ xử lý khi có bằng chứng về vấn đề liên kết và theo chính sách hiện hành |
| Không ghi change log | Khó truy nguyên nếu traffic tiếp tục biến động | Ghi ngày, phạm vi, người thực hiện, mục đích và kết quả |

## 13. Checklist điều tra

### Xác nhận tín hiệu

- [ ] Hai kỳ có cùng số ngày và đã hoàn tất dữ liệu.
- [ ] Bộ lọc Search Console và analytics giống nhau.
- [ ] Định nghĩa sessions, clicks, leads và key events đã được xác nhận.
- [ ] Tag, consent, attribution, múi giờ và channel grouping đã được kiểm tra.
- [ ] Mức giảm đã được đối chiếu giữa ít nhất hai nguồn phù hợp.

### Khoanh vùng

- [ ] Đã phân đoạn theo URL, truy vấn, thiết bị, quốc gia và loại trang.
- [ ] Đã xác định nhóm đóng góp lớn nhất vào clicks hoặc sessions bị mất.
- [ ] Đã so sánh brand và non-brand.
- [ ] Đã đặt mốc thời gian biến động cạnh lịch sử deploy và thay đổi nội dung.
- [ ] Đã kiểm tra nhu cầu, mùa vụ, đối thủ và thay đổi SERP.

### Kiểm tra kỹ thuật và nội dung

- [ ] URL trọng yếu trả mã HTTP phù hợp.
- [ ] Robots, noindex, canonical, sitemap và redirect đúng.
- [ ] Nội dung chính có thể được crawl và render.
- [ ] Không có lỗi template, JavaScript hoặc mobile diện rộng chưa được xử lý.
- [ ] Title, H1, nội dung và internal links được so sánh với phiên bản trước.
- [ ] Các tuyên bố và dữ liệu nội dung có nguồn xác minh.

### Kết luận và xử lý

- [ ] Mỗi giả thuyết có bằng chứng ủng hộ và phản đối.
- [ ] Mức tin cậy và giới hạn được ghi rõ.
- [ ] Nguyên nhân đã xác nhận được tách khỏi giả thuyết.
- [ ] Hành động có owner, priority, hạn và tiêu chí nghiệm thu.
- [ ] Thay đổi lớn có phương án rollback và change log.
- [ ] Có lịch đánh giá lại theo cùng nguồn và định nghĩa dữ liệu.

## Kết luận

Điều tra sụt giảm lưu lượng cần bắt đầu bằng việc xác nhận dữ liệu, sau đó phân rã clicks, impressions, CTR và sessions để biết vấn đề nằm ở đâu. Cây giả thuyết giúp nhóm kiểm tra có hệ thống các khả năng về đo lường, nhu cầu, thứ hạng, SERP, kỹ thuật, nội dung và thay đổi bên ngoài. Bằng chứng theo URL, truy vấn, thiết bị và thời điểm giúp thu hẹp nguyên nhân; kế hoạch hành động có owner và tiêu chí nghiệm thu giúp chuyển kết luận thành việc làm cụ thể. Khi phân biệt rõ điều đã xác nhận với điều mới chỉ tương quan, nhóm SEO có thể xử lý đúng vấn đề và tránh những thay đổi diện rộng thiếu căn cứ.
