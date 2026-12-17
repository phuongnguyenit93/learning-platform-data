# Xây dựng chiến lược cải thiện hiệu quả crawl cho website lớn

Website lớn có thể chứa hàng trăm nghìn hoặc hàng triệu URL từ sản phẩm, danh mục, bài viết, bộ lọc, tìm kiếm nội bộ, biến thể, phân trang và các phiên bản ngôn ngữ. Khi số URL tăng nhanh hơn khả năng quản trị, crawler có thể dành nhiều yêu cầu cho trang trùng lặp, URL tham số, trang lỗi hoặc nội dung ít giá trị. Trong khi đó, những trang quan trọng vừa xuất bản hoặc vừa cập nhật có thể được phát hiện chậm.

Chiến lược crawl hiệu quả giúp công cụ tìm kiếm khám phá các URL quan trọng, truy cập nội dung cần thiết với chi phí máy chủ hợp lý và giảm việc lặp lại trên những URL không cần thiết. Công việc này không đơn giản là yêu cầu Googlebot crawl nhiều hơn hoặc chặn càng nhiều URL càng tốt. Nhóm cần hiểu cấu trúc URL, nhu cầu cập nhật nội dung, khả năng đáp ứng của máy chủ, tín hiệu liên kết nội bộ và cách Google đang phân bổ hoạt động thu thập dữ liệu.

Trong SEO, crawl là một bước của quá trình tìm kiếm. Trang được crawl không đồng nghĩa với trang được lập chỉ mục, và trang được lập chỉ mục không đồng nghĩa sẽ có thứ hạng tốt. Vì vậy, cần tách mục tiêu crawl khỏi mục tiêu indexing và hiệu suất tìm kiếm. Một chiến lược tốt ưu tiên URL có giá trị, giúp crawler tiếp cận chúng qua cấu trúc website rõ ràng, đồng thời xử lý nguồn URL dư thừa ngay từ kiến trúc và hệ thống xuất bản.

Sau bài học, người học có thể:

- Giải thích mối quan hệ giữa crawl capacity, crawl demand, crawlability và indexing.
- Xác định khi nào website thực sự cần quản trị crawl budget.
- Đánh giá hiệu quả crawl từ log máy chủ, crawl nội bộ, sitemap và Search Console.
- Phân nhóm URL theo mẫu trang, giá trị tìm kiếm và khả năng lập chỉ mục.
- Nhận diện nguồn lãng phí crawl từ tham số, bộ lọc, trang trùng lặp, redirect và URL phát sinh.
- Thiết kế quy tắc URL, điều hướng, phân trang và sitemap để hỗ trợ khám phá nội dung.
- Chọn đúng vai trò của robots.txt, noindex, canonical, redirect và mã trạng thái HTTP.
- Cải thiện hiệu năng máy chủ, caching và khả năng phục vụ crawler.
- Ưu tiên triển khai theo tác động, rủi ro và công sức.
- Theo dõi kết quả bằng các chỉ số phù hợp và duy trì quy trình kiểm soát crawl lâu dài.

## 1. Hiểu mục tiêu của chiến lược crawl

Chiến lược crawl là tập hợp quyết định về kiến trúc URL, liên kết, khả năng truy cập, phản hồi máy chủ và tín hiệu kỹ thuật nhằm giúp crawler khám phá các trang cần thiết một cách hiệu quả. Với website lớn, chiến lược này còn phải kiểm soát số lượng URL có thể được tạo ra và giảm yêu cầu lặp lại trên các biến thể không mang lại giá trị.

### Crawl, indexing và ranking là ba việc khác nhau

| Giai đoạn | Câu hỏi chính | Điều nhóm có thể tác động |
|---|---|---|
| Crawl | Crawler có thể phát hiện và tải URL không? | Liên kết, sitemap, robots.txt, máy chủ, URL, mã phản hồi và rendering. |
| Indexing | Công cụ tìm kiếm có chọn lưu trang trong chỉ mục không? | Nội dung, canonical, noindex, chất lượng, tính duy nhất và khả năng truy cập. |
| Ranking/Serving | Trang có được hiển thị cho truy vấn phù hợp không? | Mức đáp ứng nhu cầu, chất lượng, mức liên quan, uy tín và nhiều hệ thống xếp hạng khác. |

Một trang trả 200 và được crawl vẫn có thể không được index vì nội dung trùng lặp, chất lượng thấp, canonical trỏ sang URL khác hoặc những lý do hệ thống khác. Ngược lại, một URL bị chặn crawl có thể vẫn được biết đến qua liên kết bên ngoài và xuất hiện dưới dạng URL không có nội dung trong kết quả tìm kiếm. Do đó, không dùng báo cáo crawl như báo cáo index.

### Crawl budget gồm khả năng crawl và nhu cầu crawl

Có thể hiểu crawl budget qua hai thành phần:

- **Crawl capacity limit:** mức độ crawler có thể gửi yêu cầu đến website mà không gây quá tải hoặc làm giảm trải nghiệm người dùng. Nó phụ thuộc vào khả năng đáp ứng của máy chủ, phản hồi lỗi, thời gian phản hồi và cách hệ thống tìm kiếm điều chỉnh tốc độ.
- **Crawl demand:** mức độ công cụ tìm kiếm muốn thu thập lại các URL. Nhu cầu có thể chịu ảnh hưởng bởi mức độ phổ biến, tầm quan trọng, độ mới, thay đổi nội dung và mức độ quan tâm của hệ thống tìm kiếm.

Nếu máy chủ ổn định, crawler có thể tăng hoặc duy trì hoạt động trong giới hạn phù hợp. Nếu máy chủ thường trả 5xx, 429 hoặc phản hồi chậm, crawler có thể giảm tần suất để bảo vệ website. Nếu website tạo quá nhiều URL gần giống nhau, crawler có thể dành nhiều yêu cầu cho các biến thể thay vì tập trung vào những trang quan trọng.

### Không phải website nào cũng cần tối ưu crawl budget

Với website nhỏ, có cấu trúc đơn giản và ít URL, việc cải thiện nội dung, liên kết nội bộ và khả năng lập chỉ mục thường quan trọng hơn việc tối ưu một khái niệm crawl budget riêng. Crawl budget trở nên đáng quan tâm hơn khi website có quy mô rất lớn, cập nhật thường xuyên, tạo nhiều URL tự động hoặc quan sát thấy crawler dành nhiều yêu cầu cho URL dư thừa trong khi trang quan trọng được khám phá chậm.

Không nên lấy một ngưỡng số URL duy nhất làm quy tắc cho mọi website. Một website có vài trăm nghìn URL ổn định có thể ít gặp vấn đề hơn một website nhỏ hơn nhưng liên tục tạo tổ hợp bộ lọc, tham số và session ID.

### Mục tiêu của chiến lược crawl

Một chiến lược phù hợp thường hướng đến:

1. Crawler phát hiện được URL quan trọng qua các đường dẫn rõ ràng.
2. URL cần index có thể truy cập và trả nội dung ổn định.
3. Sitemap tập trung vào URL chuẩn, có giá trị và có thể lập chỉ mục.
4. URL trùng lặp, tham số và trạng thái giao diện không tạo không gian crawl vô hạn.
5. Máy chủ đáp ứng tốt khi crawler truy cập.
6. Trang mới và trang cập nhật được phát hiện qua tín hiệu phù hợp.
7. Nhóm có thể đo lường và phát hiện sớm thay đổi bất thường.

## 2. Đánh giá hiện trạng trước khi thay đổi

Không nên bắt đầu bằng cách chặn một loạt tham số trong robots.txt. Trước hết cần biết crawler đang truy cập URL nào, trang nào có giá trị và nguồn nào đang tạo ra URL dư thừa.

### Xác định phạm vi website

Ghi nhận:

- Domain, subdomain và giao thức đang hoạt động.
- Các thư mục chính như sản phẩm, danh mục, kiến thức, hỗ trợ và tài khoản.
- Các hệ thống tạo URL: CMS, thương mại điện tử, bộ lọc, tìm kiếm, cá nhân hóa và API.
- Những nhóm trang cần được crawl và index.
- Những nhóm trang cần truy cập cho người dùng nhưng không cần index.
- Các khu vực cần đăng nhập hoặc chứa dữ liệu riêng tư.
- Thời điểm cập nhật thường xuyên và các mùa cao điểm.

Phân biệt host theo phạm vi vận hành thực tế. Một subdomain có thể là hệ thống độc lập với máy chủ, sitemap và log riêng. Nếu chỉ phân tích domain gốc mà bỏ sót host sản phẩm hoặc blog, kết luận về crawl có thể thiếu.

### Crawl website từ nhiều điểm bắt đầu

Chạy crawler nội bộ với seed URL phù hợp, thường gồm trang chủ, các hub chính, danh mục và sitemap. Cấu hình cần phản ánh cách crawler tìm kiếm thực tế:

- Phạm vi host và thư mục.
- JavaScript rendering nếu điều hướng hoặc nội dung quan trọng được render phía client.
- Quy tắc query parameter và fragment.
- Giới hạn crawl depth, số URL và thời gian.
- Cách xử lý robots.txt, canonical, redirect và nofollow.
- User-agent và tốc độ crawl thử nghiệm.

Xuất URL, source URL, inlink, outlink, anchor text, depth, HTTP status, canonical, robots, indexability, content type, kích thước phản hồi và thời gian tải nếu công cụ hỗ trợ.

Một lần crawl nội bộ không giống Googlebot hoàn toàn. Crawler của nhóm giúp phân tích cấu trúc có kiểm soát; log máy chủ và dữ liệu Search Console bổ sung bằng chứng về hoạt động của Google.

### Thu thập dữ liệu từ Google Search Console

Các báo cáo có thể hỗ trợ đánh giá gồm:

- **Crawl stats:** tổng quan yêu cầu crawl, loại phản hồi, loại file, mục đích crawl, host và thời gian phản hồi nếu property có báo cáo.
- **Page indexing:** nhóm URL đã/không được lập chỉ mục và lý do được báo cáo.
- **URL Inspection:** trạng thái của một URL cụ thể, canonical và kết quả kiểm tra trực tiếp.
- **Sitemaps:** trạng thái xử lý sitemap và số URL được phát hiện theo báo cáo.
- **Performance:** URL nhận hiển thị, lượt nhấp, truy vấn và xu hướng.
- **Links:** một phần dữ liệu liên kết nội bộ và bên ngoài.

Các báo cáo có phạm vi và độ trễ riêng. Không phải property nào cũng có mọi báo cáo hoặc dữ liệu chi tiết như nhau. GSC cũng không cung cấp bản đồ đầy đủ tất cả URL mà Google từng crawl.

### Phân tích log máy chủ

Log là bằng chứng trực tiếp về yêu cầu đến máy chủ. Một bản ghi hữu ích thường có:

- Thời gian yêu cầu.
- Host và URL path/query.
- User-agent.
- Mã HTTP.
- Thời gian xử lý hoặc thời gian phản hồi.
- Kích thước phản hồi.
- IP nguồn nếu chính sách lưu trữ cho phép.
- Cache status, upstream hoặc thông tin CDN nếu có.

Không tin user-agent đơn lẻ để kết luận yêu cầu là Googlebot vì có thể bị giả mạo. Khi cần xác minh crawler của Google, dùng quy trình xác thực chính thức dựa trên DNS/IP theo hướng dẫn hiện hành. Phân biệt Googlebot Smartphone, Googlebot Desktop, Googlebot-Image và các crawler khác khi phân tích.

### Tạo baseline

Ghi nhận một giai đoạn đủ đại diện, bao gồm ngày thường, cuối tuần và thời điểm cập nhật lớn nếu có. Baseline có thể gồm:

| Nhóm | Chỉ số ban đầu |
|---|---|
| Hoạt động crawler | Requests/ngày, requests theo host và user-agent đã xác minh. |
| Phân bổ URL | Requests theo template, thư mục, loại URL và nhóm tham số. |
| Phản hồi | Tỷ lệ 2xx, 3xx, 4xx, 5xx, 429 và timeout. |
| Hiệu năng | Thời gian phản hồi trung vị và phân vị cao, bytes/request. |
| Chất lượng URL | Tỷ lệ request đến URL chuẩn, URL trùng, URL redirect và URL lỗi. |
| Khám phá | URL quan trọng được crawl, crawl depth và trạng thái sitemap. |
| Indexing | Trạng thái index của các nhóm URL mục tiêu. |

Không chỉ nhìn tổng số request. Website có thể có nhiều request hơn nhưng hiệu quả thấp nếu phần lớn yêu cầu dành cho URL tham số hoặc lỗi.

## 3. Phân loại URL theo mục tiêu crawl và index

Website lớn cần một chính sách URL có chủ đích. Mỗi loại trang nên được phân loại theo giá trị với người dùng, vai trò tìm kiếm và cách công cụ tìm kiếm nên xử lý.

### Ma trận phân loại URL

| Nhóm URL | Giá trị người dùng | Mục tiêu crawl/index thường gặp | Hướng quản trị |
|---|---|---|---|
| Trang chủ, hub, danh mục chính | Cao | Crawl và thường index | Liên kết nội bộ rõ, sitemap chuẩn, canonical tự tham chiếu. |
| Trang sản phẩm còn kinh doanh | Cao | Crawl và thường index nếu có nội dung riêng | Danh mục, bộ lọc có kiểm soát, sitemap, dữ liệu cập nhật. |
| Bài viết và hướng dẫn hữu ích | Cao | Crawl và thường index | Topic cluster, hub, liên kết ngữ cảnh, sitemap. |
| Trang phân trang | Hữu ích để khám phá danh sách | Có thể crawl; index tùy nội dung và cấu trúc | URL riêng, liên kết next/previous qua anchor, nội dung có thể truy cập. |
| Trang lọc có nhu cầu tìm kiếm riêng | Có thể cao | Chỉ chọn landing page được quản trị để index | URL ổn định, nội dung và danh mục phù hợp, sitemap khi đủ điều kiện. |
| Tổ hợp lọc vô hạn hoặc ít giá trị | Thấp hoặc lặp | Hạn chế khám phá/crawl | Kiểm soát liên kết, tham số và quy tắc URL. |
| Tìm kiếm nội bộ | Hữu ích cho người dùng tại website | Thường không cần index đại trà | Hạn chế crawl URL kết quả tìm kiếm, tránh đưa vào sitemap. |
| Giỏ hàng, checkout, tài khoản | Chỉ phục vụ phiên người dùng | Không cần index công khai | Xác thực truy cập, không liên kết công khai ngoài nhu cầu. |
| URL tracking/session | Không tạo nội dung độc lập | Không cần index | Tránh phát sinh URL; dùng cookie hoặc cơ chế tracking phù hợp. |
| URL đã xóa hoặc thay thế | Không còn giá trị tại URL cũ | Không cần crawl lặp lại lâu dài | 404/410 hoặc redirect tương đương, cập nhật inlink và sitemap. |

Đây là khung định hướng. Một số trang hỗ trợ hoặc tài liệu có thể cần được crawl nhưng không index; một số landing page chiến dịch có thời hạn; một số trang lọc có giá trị thực. Quyết định phải dựa trên nhiệm vụ người dùng và chiến lược nội dung.

### Phân biệt crawlable, indexable và canonical

- **Crawlable:** crawler có thể truy cập và tải URL theo các quy tắc hiện tại.
- **Indexable:** URL đáp ứng các điều kiện kỹ thuật để được xem xét lập chỉ mục, chẳng hạn không bị `noindex` và không bị chặn theo cách ngăn đọc nội dung.
- **Canonical:** URL được đề xuất là phiên bản đại diện cho nhóm nội dung trùng lặp hoặc tương tự.

Một trang có thể crawlable nhưng không indexable vì `noindex`. Một trang có thể crawlable và indexable nhưng Google chọn canonical khác. Canonical là tín hiệu, không phải lệnh tuyệt đối; nó không ngăn crawler truy cập URL được khai báo canonical khác.

### Xác định URL nào thực sự cần được index

Trước khi đưa URL vào nhóm ưu tiên crawl, hãy hỏi:

- Trang có đáp ứng một nhu cầu tìm kiếm hoặc nhiệm vụ người dùng riêng không?
- Nội dung có đủ khác biệt so với URL khác không?
- Có dữ liệu, mô tả, hình ảnh hoặc chức năng hữu ích riêng không?
- Trang có ổn định và còn tồn tại lâu dài không?
- Có trang khác phù hợp hơn để đại diện cho cùng nhu cầu không?
- Có người chịu trách nhiệm cập nhật không?

Không cố index mọi URL mà hệ thống có thể tạo ra. Mục tiêu là giữ một tập URL hữu ích, nhất quán và có thể quản trị.

## 4. Giảm lãng phí crawl từ không gian URL

Nguồn lãng phí phổ biến trên website lớn là số lượng URL phát sinh vượt xa số lượng nội dung thực. Một danh mục có thể tạo hàng triệu tổ hợp URL từ màu sắc, kích thước, thương hiệu, mức giá, sắp xếp, phân trang và từ khóa tìm kiếm.

### Faceted navigation và bộ lọc

Faceted navigation giúp người dùng thu hẹp danh sách sản phẩm. Nhưng nếu mọi tổ hợp lọc đều tạo URL crawlable, không gian URL có thể tăng theo cấp số nhân.

Ví dụ, một danh mục có:

- 8 thương hiệu.
- 6 màu sắc.
- 5 mức giá.
- 4 kích thước.
- 3 kiểu sắp xếp.

Nếu hệ thống cho phép kết hợp tự do, số tổ hợp lý thuyết có thể rất lớn trước cả khi tính phân trang. Nhiều URL chỉ khác thứ tự tham số hoặc tạo ra tập kết quả gần như giống nhau.

### Xây chính sách cho URL bộ lọc

Chia bộ lọc thành ba nhóm:

1. **Landing page có nhu cầu rõ:** ví dụ danh mục “máy lọc nước RO” hoặc “máy giặt cửa trước”. Có thể tạo URL ổn định, nội dung đủ khác biệt và cho phép index khi có nhu cầu thực.
2. **Bộ lọc phục vụ trải nghiệm:** người dùng cần lọc theo giá, màu, kích thước nhưng không cần mỗi tổ hợp trở thành trang tìm kiếm. Có thể dùng điều khiển giao diện không tạo liên kết crawlable cho mọi kết hợp hoặc quản trị URL bằng quy tắc có kiểm soát.
3. **Tổ hợp ít giá trị hoặc trùng lặp:** không cần được khám phá thường xuyên. Tránh tạo liên kết nội bộ crawlable, giới hạn tham số và xử lý canonical/indexing phù hợp.

Không nên chọn một cách chặn duy nhất cho mọi bộ lọc. Cần xác định trang nào cần được tìm kiếm, trang nào chỉ phục vụ người dùng tại phiên hiện tại và trang nào không cần tồn tại như tài liệu độc lập.

### Tham số sắp xếp và hiển thị

Các tham số như `sort=price_asc`, `view=grid`, `page_size=48` thường thay đổi cách trình bày hơn là nội dung chính. Nếu chúng tạo URL riêng, crawler có thể truy cập nhiều biến thể không cần thiết.

Hướng xử lý có thể gồm:

- Giữ trạng thái sắp xếp trong giao diện hoặc session/cookie nếu phù hợp, không tạo URL có thể crawl cho mọi trạng thái.
- Nếu tham số cần tồn tại trong URL, xác định canonical và quy tắc indexability rõ ràng.
- Không đưa các biến thể trình bày vào sitemap.
- Tránh liên kết nội bộ hàng loạt đến tất cả biến thể.
- Kiểm tra công cụ phân tích và quảng cáo có cần tham số tracking riêng hay không.

### URL tìm kiếm nội bộ

URL kết quả tìm kiếm nội bộ thường tạo vô số truy vấn khác nhau và có nội dung mỏng hoặc trùng với danh mục. Thông thường không cần index đại trà các trang này.

Có thể kiểm soát bằng cách không tạo liên kết crawlable đến truy vấn tùy ý, không đưa URL tìm kiếm vào sitemap và sử dụng chính sách index phù hợp. Nếu robots.txt chặn crawler khỏi URL tìm kiếm, crawler không thể đọc `noindex` trong HTML của những URL bị chặn; cần chọn phương án dựa trên mục tiêu thực tế.

### Session ID và tracking parameter

Không nên gắn session ID vào URL công khai nếu có thể quản lý phiên bằng cookie hoặc cơ chế phù hợp khác. Session ID trong URL có thể tạo vô số URL cho cùng nội dung, làm lộ thông tin phiên và khiến URL bị chia sẻ ngoài ý muốn.

Với UTM và tham số attribution, giữ chúng cho đo lường khi cần nhưng tránh để liên kết nội bộ tạo thêm biến thể. Canonical về URL sạch có thể là tín hiệu hợp nhất, nhưng không ngăn crawler yêu cầu từng URL có tham số.

### Thứ tự tham số và tổ hợp tương đương

Nếu hệ thống cho phép `?color=black&brand=A` và `?brand=A&color=black`, hai URL có thể trả cùng nội dung. Nên chuẩn hóa thứ tự tham số ở tầng ứng dụng hoặc redirect về một dạng chuẩn khi an toàn. Không tạo nhiều URL khác nhau chỉ do thứ tự query string.

### Kiểm soát URL vô hạn

Các nguyên nhân khác có thể gồm:

- Calendar hoặc archive có thể điều hướng vô hạn về tương lai.
- Trang phân trang tạo số trang rất lớn do lỗi dữ liệu.
- URL có nhiều tham số kết hợp không giới hạn.
- Internal search cho phép truy vấn bất kỳ.
- Session ID hoặc token được gắn vào mọi liên kết.
- Soft 404 vẫn sinh ra nhiều URL có mã 200.
- Redirect hoặc canonical chain làm crawler phải đi qua nhiều bước.

Giải quyết tại nguồn tạo URL thường bền vững hơn việc chỉ chặn crawler sau khi URL đã phát sinh.

## 5. Thiết kế kiến trúc liên kết để ưu tiên trang quan trọng

Crawler thường khám phá URL qua liên kết. Một trang quan trọng nhưng chỉ xuất hiện trong sitemap có thể được phát hiện, nhưng không có ngữ cảnh điều hướng và mối quan hệ chủ đề như một trang được liên kết từ hub hoặc danh mục phù hợp.

### Tổ chức hub và cụm chủ đề

Với website nội dung, dùng trang hub để nhóm các bài theo chủ đề. Hub nên có liên kết đến nội dung quan trọng, còn các bài liên quan có thể liên kết ngược về hub hoặc đến nhau khi giúp người đọc.

Với thương mại điện tử, liên kết từ trang chủ đến danh mục, từ danh mục đến nhóm sản phẩm và từ sản phẩm đến các nội dung hỗ trợ phù hợp giúp hình thành đường dẫn khám phá rõ.

### Giảm độ sâu crawl cho trang quan trọng

Độ sâu crawl là số bước liên kết từ seed hoặc điểm bắt đầu đến URL. Trang quan trọng nằm quá sâu trong cấu trúc có thể khó được tìm thấy hoặc ít được ưu tiên trong hệ thống điều hướng.

Không có một con số độ sâu tối ưu áp dụng cho mọi website. Hãy tìm những trang có giá trị cao nhưng chỉ có thể đến qua nhiều bước, sau đó thêm liên kết từ hub, danh mục hoặc trang cha phù hợp.

### Dùng liên kết HTML có URL rõ ràng

Ưu tiên liên kết dạng:

```html
<a href="/kien-thuc/kiem-ke-hang-ton-kho/">
  Hướng dẫn kiểm kê hàng tồn kho
</a>
```

Không chỉ dựa vào sự kiện click JavaScript trên `div` hoặc `button` mà không có `href`. Kiểm tra HTML render và cách crawler xử lý nội dung JavaScript. Các nút hành động vẫn có thể dùng cho thao tác giao diện, nhưng đường dẫn đến trang nội dung cần có URL thực sự.

### Phân trang có thể khám phá

Với danh sách dài, crawler cần đường dẫn đến các trang tiếp theo. Có thể dùng liên kết HTML đến URL phân trang và đảm bảo mỗi URL có nội dung danh sách phù hợp.

Không chỉ dựa vào nút “Tải thêm” nếu URL trang tiếp theo không thể được truy cập hoặc khám phá. Nếu dùng infinite scroll, cần cung cấp các URL phân trang có thể truy cập và liên kết tương ứng để nội dung không phụ thuộc hoàn toàn vào thao tác cuộn.

Các thuộc tính `rel="next"` và `rel="prev"` không còn là tín hiệu lập chỉ mục mà Google sử dụng như trước; liên kết thực tế và cấu trúc URL có thể truy cập vẫn quan trọng.

### Breadcrumb và điều hướng phân cấp

Breadcrumb giúp người dùng và crawler hiểu mối quan hệ giữa trang hiện tại với các cấp nội dung. Chỉ dùng khi cấu trúc phân cấp phản ánh thực tế; không tạo breadcrumb giả hoặc một đường dẫn khác với điều hướng chính.

### Tránh chỉ liên kết từ footer

Footer có thể hỗ trợ truy cập các trang quan trọng, nhưng không nên dùng footer như cách duy nhất để nối hàng nghìn URL. Hãy đặt liên kết tại vị trí ngữ cảnh, theo danh mục hoặc cụm nội dung. Liên kết toàn site không thay thế cấu trúc điều hướng tốt.

## 6. Dùng sitemap để hỗ trợ khám phá URL quan trọng

Sitemap là tín hiệu giúp công cụ tìm kiếm phát hiện URL, đặc biệt hữu ích với website lớn hoặc các trang không dễ được tìm thấy qua liên kết. Sitemap không thay thế liên kết nội bộ và không bảo đảm URL được crawl hoặc index.

### Chỉ đưa URL chuẩn và có giá trị vào sitemap

Thông thường, sitemap nên tập trung vào URL:

- Trả mã 200.
- Là URL chuẩn mà website muốn công cụ tìm kiếm xem xét index.
- Không bị `noindex`.
- Không chuyển hướng sang URL khác.
- Có nội dung hữu ích và còn tồn tại.
- Thuộc đúng host và phạm vi sitemap.

Không đưa URL tham số, session, trang tìm kiếm nội bộ, URL redirect, trang lỗi hoặc bản sao canonical sang URL khác vào sitemap một cách tùy tiện.

### Chia sitemap theo nhóm nội dung

Website lớn có thể chia sitemap theo loại hoặc khu vực:

```text
/sitemap_index.xml
  /sitemap-products-1.xml
  /sitemap-products-2.xml
  /sitemap-categories.xml
  /sitemap-guides.xml
  /sitemap-brands.xml
```

Việc chia nhỏ giúp quản lý và chẩn đoán nhóm URL dễ hơn. Mỗi sitemap XML có giới hạn số URL và kích thước theo chuẩn sitemap; cần tuân thủ giới hạn hiện hành, nén gzip khi phù hợp và dùng sitemap index khi có nhiều tệp.

### Quản lý lastmod chính xác

`lastmod` nên phản ánh lần cập nhật nội dung có ý nghĩa, không phải thời điểm crawler chạy hoặc hệ thống build file. Nếu chỉ đổi thứ tự sản phẩm tự động hoặc cập nhật timestamp mà nội dung không thay đổi đáng kể, không nên làm giả tín hiệu cập nhật.

Với sản phẩm, thay đổi giá, tình trạng còn hàng hoặc thông số quan trọng có thể là cập nhật đáng kể tùy mục tiêu trang. Với bài viết, sửa lỗi chính tả nhỏ không nhất thiết tương đương một lần cập nhật nội dung lớn.

### Sitemap động và quy trình xuất bản

Với website lớn, sitemap thường được sinh tự động từ cơ sở dữ liệu hoặc CMS. Cần thiết kế điều kiện đưa URL vào/ra rõ ràng:

- Khi xuất bản trang mới, URL chuẩn được thêm vào sitemap.
- Khi trang bị gỡ, URL được loại khỏi sitemap.
- Khi đổi URL, sitemap cập nhật sang URL mới và redirect được thiết lập.
- Khi trang chuyển `noindex`, URL không còn nằm trong sitemap indexable.
- Khi nội dung thay đổi có ý nghĩa, `lastmod` cập nhật chính xác.

Đừng chỉ tạo sitemap từ toàn bộ bản ghi database. Một bản ghi sản phẩm chưa xuất bản, hết quyền truy cập hoặc URL lỗi không nên tự động trở thành URL công khai trong sitemap.

## 7. Chọn đúng công cụ: robots.txt, noindex, canonical và redirect

Các cơ chế này có mục đích khác nhau. Dùng sai có thể khiến crawler không đọc được chỉ thị cần thiết hoặc làm mất khả năng khám phá trang quan trọng.

| Cơ chế | Mục đích chính | Điều cần nhớ |
|---|---|---|
| robots.txt | Quản lý crawler có được phép yêu cầu đường dẫn hay không. | Không phải công cụ bảo đảm loại URL khỏi chỉ mục; URL vẫn có thể được biết qua liên kết khác. |
| meta robots `noindex` | Yêu cầu công cụ tìm kiếm không đưa trang vào chỉ mục sau khi crawl và đọc được chỉ thị. | Crawler phải được phép truy cập trang để thấy `noindex`. |
| X-Robots-Tag | Cung cấp chỉ thị indexing qua HTTP header, có thể áp dụng cho tài liệu không phải HTML. | Crawler cần truy cập phản hồi để đọc header. |
| rel=canonical | Đề xuất URL đại diện cho nhóm nội dung trùng lặp/tương tự. | Là tín hiệu, không phải lệnh; URL biến thể vẫn có thể được crawl. |
| Redirect 301/308 | Chuyển URL cũ sang URL thay thế lâu dài. | Cập nhật liên kết và sitemap về URL đích; tránh chuỗi redirect. |
| 404/410 | Báo tài nguyên không tồn tại hoặc đã bị gỡ. | Dùng khi trang thực sự không còn và không có nội dung thay thế tương đương. |

### Khi dùng robots.txt

Robots.txt phù hợp để hạn chế crawler truy cập một số khu vực hoặc mẫu URL không cần crawl, chẳng hạn một số URL tìm kiếm nội bộ hoặc không gian tham số vô hạn sau khi đã đánh giá hệ quả. Nó không bảo vệ dữ liệu riêng tư và không phải cơ chế xác thực.

Nếu URL bị chặn nhưng được liên kết từ website khác, công cụ tìm kiếm vẫn có thể biết URL tồn tại và có thể hiển thị URL mà không có nội dung. Nếu cần loại một trang khỏi chỉ mục, phải để crawler truy cập để đọc `noindex` hoặc dùng cơ chế phù hợp khác; không chặn robots trước khi crawler đọc được chỉ thị.

### Khi dùng noindex

`noindex` phù hợp khi trang cần truy cập được nhưng không nên xuất hiện trong kết quả tìm kiếm, ví dụ một số trang kết quả tìm kiếm nội bộ hoặc trang tiện ích. Tuy nhiên, nếu nhóm URL có số lượng rất lớn và không cần crawl thường xuyên, `noindex` có thể vẫn khiến crawler phải tải chúng để đọc chỉ thị. Cần xử lý nguồn URL dư thừa và điều hướng để giảm phát sinh.

### Khi dùng canonical

Canonical giúp chỉ ra URL đại diện cho nội dung trùng lặp hoặc gần tương đương. Nó không ngăn crawler truy cập biến thể. Nếu mục tiêu là giảm số URL được tạo và crawl, cần xử lý tham số, liên kết và quy tắc URL ở tầng ứng dụng, không chỉ thêm canonical.

Không canonical tất cả trang bộ lọc về trang danh mục nếu trang lọc có nội dung và nhu cầu tìm kiếm riêng. Canonical chỉ nên dùng khi các URL thực sự trùng lặp hoặc rất tương đương.

### Khi dùng redirect

Redirect phù hợp khi URL đã chuyển sang địa chỉ thay thế tương đương. Cần cập nhật liên kết nội bộ, sitemap, canonical và các tham chiếu khác để dùng URL đích trực tiếp. Không dùng redirect để che URL phát sinh vô hạn nếu hệ thống vẫn tiếp tục tạo chúng.

## 8. Cải thiện khả năng đáp ứng của máy chủ

Máy chủ và CDN ảnh hưởng đến mức crawler có thể truy cập website. Nếu phản hồi thường chậm, lỗi hoặc bị giới hạn, hệ thống tìm kiếm có thể giảm hoạt động crawl.

### Theo dõi phản hồi HTTP

| Trạng thái | Ý nghĩa | Hướng xử lý trong chiến lược crawl |
|---|---|---|
| 200 | Nội dung được phục vụ thành công. | Kiểm tra nội dung có đúng, không phải soft 404 hoặc HTML lỗi không. |
| 301/308 | Chuyển hướng lâu dài. | Cập nhật inlink và sitemap về đích cuối; giảm chuỗi redirect. |
| 302/307 | Chuyển hướng tạm thời. | Xác minh có đúng là tạm thời và đích có phù hợp không. |
| 304 | Nội dung không thay đổi so với bản cache được yêu cầu có điều kiện. | Có thể giảm tải truyền dữ liệu; cần cấu hình validator chính xác. |
| 404/410 | URL không tồn tại/đã bị gỡ. | Loại khỏi sitemap, sửa inlink và ngừng tạo URL lỗi. |
| 429 | Máy chủ giới hạn số yêu cầu. | Kiểm tra rate limit/WAF; tránh chặn crawler hợp lệ ngoài chủ đích. |
| 5xx | Lỗi máy chủ hoặc dịch vụ. | Điều tra capacity, ứng dụng, database, CDN; ưu tiên khôi phục ổn định. |
| Timeout | Không có phản hồi trong thời gian cho phép. | Tối ưu backend, query, cache và hạ tầng. |

### Giảm lỗi 5xx và 429 không chủ đích

Kiểm tra các lớp có thể gây lỗi:

- Web server và application server.
- Database connection pool và query chậm.
- API phụ thuộc hoặc dịch vụ bên thứ ba.
- CDN, WAF, bot management và rate limiting.
- Tài nguyên máy chủ trong thời điểm crawl tăng.
- Cache miss hoặc invalidation quá thường xuyên.

Không nên whitelist mọi request chỉ dựa trên user-agent. Xác minh crawler hợp lệ và thiết kế giới hạn phù hợp với năng lực hệ thống. Nếu website đang bảo trì, dùng trạng thái tạm thời phù hợp và thông tin retry khi cần; không trả 200 với trang lỗi.

### Cải thiện caching và conditional request

Cache có thể giảm tải backend khi crawler yêu cầu cùng nội dung nhiều lần. Dùng cache-control phù hợp, ETag hoặc Last-Modified khi hệ thống hỗ trợ. Khi nội dung thay đổi, cơ chế invalidation cần chính xác để không tiếp tục phục vụ bản cũ quá lâu.

Conditional GET có thể giúp máy chủ trả 304 khi tài nguyên không đổi, giảm dữ liệu truyền. Tuy nhiên, request vẫn diễn ra; đây là cách tối ưu băng thông và tải xử lý, không phải cách loại bỏ URL khỏi crawl.

### Tối ưu thời gian phản hồi

- Tối ưu query và index cơ sở dữ liệu.
- Tránh render server-side các truy vấn quá nặng cho mọi URL biến thể.
- Cache các trang ổn định và tài nguyên dùng chung.
- Giảm phụ thuộc vào API chậm trong quá trình render nội dung chính.
- Dùng CDN cho tài nguyên tĩnh khi phù hợp.
- Theo dõi p50, p95 và p99 thay vì chỉ xem trung bình.
- Tách lỗi do crawler khỏi lỗi ảnh hưởng đến người dùng để không bỏ sót vấn đề chung.

### Giữ HTML quan trọng có thể truy cập

Với nội dung cốt lõi, bảo đảm máy chủ trả HTML hữu ích và các liên kết chính có thể được khám phá. JavaScript có thể bổ sung tương tác, nhưng không nên khiến nội dung và đường dẫn quan trọng chỉ xuất hiện sau thao tác mà crawler không thực hiện.

## 9. Quản lý JavaScript và rendering

Website dùng JavaScript có thể tạo nội dung, liên kết và phân trang sau khi tải trang. Crawler có thể phải xử lý thêm giai đoạn rendering để đọc nội dung. Nếu rendering thất bại hoặc phụ thuộc vào tương tác, khả năng khám phá và hiểu nội dung có thể bị ảnh hưởng.

### Kiểm tra HTML ban đầu và HTML render

So sánh:

- View-source hoặc response HTML ban đầu.
- DOM sau khi JavaScript thực thi.
- Nội dung và liên kết mà crawler nội bộ có thể phát hiện khi bật rendering.
- Kết quả URL Inspection/live test nếu cần.

Nếu một trang quan trọng chỉ có nội dung sau khi chạy script phụ thuộc API, cookie hoặc thao tác người dùng, hãy đánh giá khả năng phục vụ HTML đầy đủ hơn.

### Ưu tiên server-side rendering hoặc static rendering khi phù hợp

Server-side rendering (SSR) hoặc static rendering có thể cung cấp HTML ban đầu đầy đủ cho nội dung quan trọng. Đây không phải yêu cầu bắt buộc cho mọi website; lựa chọn phụ thuộc kiến trúc, tốc độ, tính động và khả năng bảo trì.

Điều quan trọng là nội dung chính, title, canonical, robots và liên kết có thể được crawler nhận biết ổn định. Tránh triển khai hai phiên bản nội dung khác nhau cho người dùng và crawler.

### Liên kết cần có href

Các liên kết điều hướng nên được thể hiện bằng phần tử `<a href="...">` với URL hợp lệ. Một phần tử chỉ có `onclick` hoặc handler JavaScript mà không có URL đích có thể khó được crawler khám phá và khó truy cập bằng bàn phím hoặc mở tab mới.

### Infinite scroll và nội dung tải thêm

Nếu danh sách dùng infinite scroll, cần cung cấp URL phân trang có thể truy cập để crawler khám phá các phần tiếp theo. Mỗi trang phân trang cần có nội dung tương ứng và liên kết đến các trang liền kề. Đừng giả định crawler sẽ cuộn vô hạn như người dùng.

### Tránh phụ thuộc vào tương tác để lộ liên kết

Menu, tab hoặc accordion có thể dùng JavaScript cho trải nghiệm, nhưng cần kiểm tra liên kết và nội dung có sẵn trong HTML hoặc được render ổn định. Không bắt crawler phải gửi biểu mẫu, chọn bộ lọc hoặc đăng nhập để khám phá các trang công khai.

## 10. Quản lý crawl theo mẫu trang và vòng đời nội dung

Với website lớn, sửa từng URL riêng lẻ không mở rộng tốt. Hãy nhóm theo template, loại URL và hệ thống tạo trang để tìm nguyên nhân ở quy mô.

### Phân tích theo template

Ví dụ nhóm:

- Trang chủ và trang hub.
- Danh mục và danh mục con.
- Trang sản phẩm.
- Trang thương hiệu.
- Bài viết và hướng dẫn.
- Trang phân trang.
- Trang lọc và tham số.
- Trang tìm kiếm nội bộ.
- Trang tài khoản và giao dịch.

So sánh số URL được crawl, inlink, trạng thái HTTP, canonical, indexability, thời gian phản hồi và tỷ lệ URL có giá trị trong từng nhóm. Nếu 70% request đến URL lọc nhưng chỉ một phần nhỏ là landing page cần index, đó là dấu hiệu cần xem lại kiến trúc lọc.

### Ưu tiên theo vòng đời

| Sự kiện nội dung | Hành động hệ thống cần thực hiện |
|---|---|
| Xuất bản URL mới | Tạo URL chuẩn, liên kết từ hub/danh mục, thêm sitemap nếu đủ điều kiện. |
| Cập nhật nội dung quan trọng | Cập nhật nội dung và `lastmod` khi thay đổi có ý nghĩa; giữ URL ổn định. |
| Thay URL | Thiết lập redirect, cập nhật canonical, inlink và sitemap. |
| Hết hàng tạm thời | Giữ URL nếu sản phẩm sẽ trở lại; cung cấp trạng thái và sản phẩm thay thế phù hợp. |
| Ngừng kinh doanh vĩnh viễn | Đánh giá trang thay thế, redirect tương đương hoặc 404/410; cập nhật liên kết và sitemap. |
| Hết chiến dịch | Cập nhật thành trang thường xuyên, lưu trang lịch sử hoặc gỡ theo giá trị và chính sách. |
| Xóa bản ghi | Gỡ khỏi sitemap, sửa liên kết và bảo đảm phản hồi HTTP phù hợp. |

### Quản trị URL từ CMS

CMS cần có quy tắc rõ cho:

- URL slug và tính duy nhất.
- Trạng thái xuất bản, nháp, hết hạn và riêng tư.
- Canonical và robots.
- Sitemap inclusion.
- Điều hướng và liên kết liên quan.
- Redirect khi slug thay đổi.
- Xử lý bản ghi bị xóa hoặc hợp nhất.

Tránh để mỗi plugin tự tạo một quy tắc URL khác nhau. Cần xác định nguồn dữ liệu chuẩn và người chịu trách nhiệm thay đổi.

## 11. Phân bổ nguồn lực crawl theo mức ưu tiên

Không thể điều khiển trực tiếp mọi quyết định của crawler, nhưng website có thể cung cấp tín hiệu tốt hơn về URL quan trọng và giảm nhiễu.

### Xếp hạng nhóm URL

Có thể đánh giá mỗi nhóm theo:

- Giá trị tìm kiếm và kinh doanh.
- Mức độ mới hoặc tần suất thay đổi.
- Tính độc đáo và nhu cầu người dùng.
- Khả năng phục vụ ổn định.
- Tỷ lệ URL chuẩn so với URL biến thể.
- Mức độ cần phát hiện nhanh sau khi xuất bản.

Ví dụ, trang sản phẩm còn hàng và trang danh mục chính có thể cần được khám phá thường xuyên hơn trang archive cũ. Tuy nhiên, đừng dùng `lastmod` giả hoặc tạo liên kết hàng loạt để ép crawler crawl. Cần ưu tiên bằng cấu trúc và dữ liệu chính xác.

### Đánh giá mức lãng phí crawl

Nhóm có thể tạo một chỉ số nội bộ như:

```text
Tỷ lệ request lãng phí =
  Request đến URL không cần crawl thường xuyên
  / Tổng request crawler đã xác minh
  × 100%
```

Định nghĩa nhóm “không cần crawl thường xuyên” phải rõ, ví dụ URL tham số trùng lặp, redirect cũ, trang tìm kiếm nội bộ hoặc URL lỗi được tạo lặp. Đây là KPI chẩn đoán nội bộ, không phải chỉ số crawl budget chính thức của Google. Không nên gắn nhãn mọi request đến trang noindex là lãng phí nếu trang đó vẫn cần crawler truy cập để đọc chỉ thị hoặc phục vụ một mục đích hợp lệ.

### Dùng mức ưu tiên theo tác động và rủi ro

| Tình huống | Mức ưu tiên gợi ý | Lý do |
|---|---|---|
| Máy chủ trả 5xx/429 tăng mạnh | Rất cao | Có thể ảnh hưởng toàn website và khiến crawler giảm hoạt động. |
| URL quan trọng bị robots chặn nhầm | Rất cao | Crawler không thể truy cập nội dung cần khám phá. |
| Sitemap chứa nhiều URL lỗi/redirect/noindex | Cao | Làm tín hiệu URL mục tiêu thiếu chính xác. |
| Faceted navigation tạo hàng triệu tổ hợp | Cao | Có thể tiêu tốn request vào biến thể ít giá trị. |
| Trang quan trọng nằm quá sâu và không có inlink phù hợp | Cao | Khả năng khám phá và điều hướng yếu. |
| Một số URL cũ redirect qua nhiều bước | Trung bình đến cao | Tạo thêm request và làm chậm đường đến đích. |
| Một nhóm trang nhỏ có title chưa tối ưu | Theo kế hoạch nội dung | Không phải vấn đề crawl trực tiếp. |

## 12. Ví dụ xây dựng chiến lược cho website thương mại điện tử lớn

### Bối cảnh giả định

Một website bán thiết bị gia dụng có:

- 120.000 URL sản phẩm.
- 4.000 URL danh mục và trang thương hiệu.
- 8.000 bài hướng dẫn, tin tức và tài liệu.
- Hệ thống bộ lọc tạo hàng triệu tổ hợp URL.
- Tham số sắp xếp, phân trang và tracking.
- Nhiều URL sản phẩm cũ redirect đến model thay thế.

Log 30 ngày cho thấy crawler truy cập nhiều URL lọc và URL tracking. Tỷ lệ 5xx tăng vào giờ đồng bộ tồn kho. Một số bài hướng dẫn quan trọng chỉ được liên kết từ trang bài viết cũ và không có liên kết từ hub chủ đề.

### Phân tích hiện trạng

| Quan sát | Nguyên nhân cần kiểm tra | Hệ quả có thể có |
|---|---|---|
| Request đến URL lọc rất cao | Mỗi tổ hợp bộ lọc tạo URL crawlable | Crawler dành nhiều request cho các biến thể ít giá trị. |
| URL có UTM xuất hiện trong log | Liên kết nội bộ hoặc chiến dịch tạo URL tracking | Cùng nội dung được yêu cầu nhiều lần. |
| 5xx tăng khi đồng bộ tồn kho | Tác vụ nền tranh chấp tài nguyên database/API | Máy chủ giảm khả năng đáp ứng crawler và người dùng. |
| Nhiều URL sản phẩm cũ redirect | Inlink và sitemap chưa cập nhật sau thay model | Crawler đi qua redirect không cần thiết. |
| Bài hướng dẫn quan trọng có ít inlink | Thiếu hub và liên kết ngữ cảnh | Nội dung khó khám phá và thiếu mối quan hệ chủ đề. |

### Chiến lược xử lý theo nhóm

**1. Bộ lọc:** xác định những landing page có nhu cầu tìm kiếm và tạo URL ổn định cho chúng. Các tổ hợp còn lại phục vụ trải nghiệm người dùng nhưng không tạo liên kết crawlable đại trà. Chuẩn hóa thứ tự tham số và tránh tổ hợp trùng.

**2. Tracking:** loại tham số tracking khỏi liên kết nội bộ. Giữ dữ liệu attribution ở nơi phù hợp và bảo đảm URL chuẩn không chứa UTM. Kiểm tra canonical nhưng không coi canonical là biện pháp ngăn crawl.

**3. Sản phẩm cũ:** cập nhật sitemap và liên kết danh mục để trỏ trực tiếp đến model mới. Giữ redirect từ URL cũ khi có trang thay thế tương đương; tránh chuỗi redirect.

**4. Hạ tầng:** phân tích query đồng bộ tồn kho, cache và giới hạn tài nguyên. Giảm 5xx/429 không chủ đích, theo dõi p95/p99 và kiểm tra lại log sau khi tối ưu.

**5. Nội dung:** xây hub “Hướng dẫn thiết bị gia dụng”, liên kết đến bài quan trọng theo chủ đề và thêm liên kết từ các bài liên quan. Kiểm tra URL chuẩn, sitemap và trạng thái index.

### Kế hoạch triển khai

| Giai đoạn | Công việc | Bằng chứng hoàn thành |
|---|---|---|
| 1. Baseline | Crawl, xuất sitemap, GSC và log; phân nhóm URL. | Báo cáo phân bổ request, trạng thái và template. |
| 2. Kiểm soát URL | Sửa bộ lọc, tham số, UTM và quy tắc URL. | Số biến thể crawlable giảm; URL landing page vẫn truy cập được. |
| 3. Sửa sitemap/inlink | Cập nhật URL chuẩn, liên kết đến trang quan trọng. | Sitemap sạch, crawl phát hiện các trang mục tiêu. |
| 4. Hạ tầng | Giảm 5xx/429, cải thiện cache và query. | Phản hồi ổn định, thời gian phản hồi cải thiện. |
| 5. Theo dõi | Crawl lại, xem log và GSC theo chu kỳ. | Có so sánh trước/sau và danh sách vấn đề còn lại. |

### Cách đánh giá

Không đặt mục tiêu tổng request phải giảm bằng mọi giá. Nếu sau thay đổi, request đến URL lọc trùng giảm nhưng request đến sản phẩm và bài hướng dẫn quan trọng ổn định hoặc tăng, trong khi lỗi máy chủ giảm, đó có thể là cải thiện có ý nghĩa. Cần đồng thời xác minh các trang cần index vẫn được khám phá và có thể truy cập.

## 13. Quy trình xây dựng chiến lược crawl theo từng bước

### Bước 1: Xác định mục tiêu kinh doanh và SEO

Chọn nhóm trang quan trọng, nhu cầu cập nhật và mục tiêu lập chỉ mục. Tránh mục tiêu chung chung như “tăng crawl budget”.

### Bước 2: Kiểm kê URL và hệ thống tạo URL

Lập danh sách template, tham số, bộ lọc, phân trang, subdomain, sitemap và hệ thống CMS. Xác định nơi URL được sinh ra.

### Bước 3: Thu thập baseline

Kết hợp crawl nội bộ, log, GSC, sitemap và dữ liệu hiệu suất. Ghi thời điểm, phạm vi và giới hạn dữ liệu.

### Bước 4: Phân loại URL

Gắn nhóm: crawl và index, crawl nhưng không index, hạn chế crawl, URL cần redirect/gỡ và URL chỉ phục vụ phiên người dùng. Xác minh theo mẫu trang.

### Bước 5: Tìm nguyên nhân gây lãng phí

Phân tích request theo template, tham số, status code, host, user-agent và thời gian phản hồi. Xác định các nhóm URL chiếm nhiều request nhưng ít giá trị.

### Bước 6: Thiết kế chính sách URL và điều hướng

Chuẩn hóa URL, bộ lọc, phân trang, canonical, sitemap và liên kết nội bộ. Tạo landing page indexable có chủ đích và hạn chế tổ hợp không cần thiết.

### Bước 7: Sửa hạ tầng và khả năng truy cập

Giải quyết lỗi 5xx/429, timeout, cache, CDN, JavaScript rendering và các chặn crawler ngoài chủ đích.

### Bước 8: Triển khai theo giai đoạn

Bắt đầu với nhóm có tác động cao và rủi ro thấp. Kiểm tra staging, URL mẫu và quy tắc sinh URL trước khi áp dụng toàn site.

### Bước 9: Xác minh sau triển khai

Chạy crawl lại, kiểm tra log, sitemap, URL Inspection và trạng thái HTTP. Đảm bảo trang quan trọng vẫn truy cập được.

### Bước 10: Theo dõi và cải tiến

So sánh với baseline, xem xu hướng theo template và cập nhật chính sách khi website thêm loại nội dung hoặc tính năng mới.

### Sơ đồ chiến lược

```mermaid
flowchart TD
    A[Xác định URL quan trọng] --> B[Thu thập crawl, sitemap, GSC và log]
    B --> C[Phân loại URL và request]
    C --> D{Nguồn lãng phí chính?}
    D --> E[URL tham số/bộ lọc]
    D --> F[Redirect, lỗi và URL cũ]
    D --> G[Máy chủ chậm hoặc 5xx/429]
    D --> H[Liên kết và rendering yếu]
    E --> I[Thiết kế quy tắc URL]
    F --> J[Sửa redirect, sitemap và inlink]
    G --> K[Tối ưu hạ tầng và cache]
    H --> L[Cải thiện HTML và kiến trúc liên kết]
    I --> M[Kiểm tra và triển khai]
    J --> M
    K --> M
    L --> M
    M --> N[Crawl lại, phân tích log và theo dõi GSC]
    N --> O[Điều chỉnh chiến lược theo dữ liệu]
```

## 14. Đo lường hiệu quả crawl

Không có một KPI đơn lẻ đại diện đầy đủ cho hiệu quả crawl. Nên dùng nhóm chỉ số kỹ thuật, cấu trúc, indexing và kết quả tìm kiếm.

### Chỉ số hoạt động crawler

- Số request crawler đã xác minh theo ngày/tuần.
- Phân bổ request theo host, loại crawler và template.
- Tỷ lệ request đến URL chuẩn so với URL biến thể.
- Tỷ lệ phản hồi 2xx, 3xx, 4xx, 5xx, 429 và timeout.
- Thời gian phản hồi p50, p95, p99.
- Bytes được truyền và cache hit/miss nếu có.

### Chỉ số chất lượng URL

- Số URL chuẩn được phát hiện trong crawl.
- Tỷ lệ URL indexable có trong sitemap.
- Tỷ lệ sitemap URL trả 200 và canonical phù hợp.
- Số URL tham số, redirect, soft 404 và lỗi được crawl lặp lại.
- Số URL quan trọng không có inlink hoặc có crawl depth quá sâu.
- Số URL trùng lặp hoặc gần trùng trong mỗi template.

### Chỉ số khám phá và lập chỉ mục

- Thời gian từ khi xuất bản đến khi crawler phát hiện URL, nếu có dữ liệu đo.
- Thời gian từ khi xuất bản đến lần Google crawl đầu tiên, khi có thể xác minh qua log.
- Trạng thái Page indexing của nhóm URL mục tiêu.
- Tỷ lệ URL được index trong tập URL thực sự cần index.
- Tỷ lệ URL canonical được Google chọn trùng với canonical mong muốn.

Không đặt KPI 100% URL được index. Một số URL không nên index hoặc có thể bị Google chọn canonical khác hợp lý. Mẫu số cần là tập URL mục tiêu đã được xác định có giá trị.

### Định nghĩa chỉ số nội bộ

Có thể dùng một số tỷ lệ để theo dõi nội bộ:

```text
Tỷ lệ crawl URL mục tiêu =
  Số URL mục tiêu được crawler truy cập trong kỳ
  / Tổng số URL mục tiêu
  × 100%

Tỷ lệ URL sitemap hợp lệ =
  Số URL sitemap trả 200, canonical phù hợp và không noindex
  / Tổng URL sitemap đã kiểm tra
  × 100%

Tỷ lệ request biến thể =
  Request đến URL trùng lặp/tham số không cần thiết
  / Tổng request crawler đã xác minh
  × 100%
```

Các công thức trên là KPI nội bộ cần định nghĩa nhất quán, không phải chỉ số chuẩn của Google. Cần ghi rõ cách lấy mẫu, thời gian và nhóm URL được tính.

### Kết nối crawl với hiệu suất tìm kiếm

Sau thay đổi, theo dõi GSC Performance và Page indexing của các nhóm trang mục tiêu. Nếu crawl tăng nhưng impressions/clicks không đổi, không nhất thiết chiến lược thất bại; có thể nội dung hoặc nhu cầu chưa đủ. Nếu crawl giảm tổng thể nhưng URL mục tiêu vẫn được phát hiện, lỗi máy chủ giảm và indexability ổn định, đó có thể là hiệu quả tốt hơn.

## 15. Những sai lầm thường gặp khi tối ưu crawl cho website lớn

- **Tập trung vào crawl budget dù website nhỏ:** phân tán công sức khỏi nội dung và cấu trúc. Chỉ ưu tiên khi có bằng chứng về quy mô hoặc vấn đề crawl.
- **Chặn robots.txt mọi URL tham số:** có thể chặn cả trang lọc hữu ích hoặc ngăn crawler đọc noindex. Phân loại tham số và mục tiêu trước.
- **Dùng canonical để ngăn crawl:** canonical chỉ là tín hiệu chọn URL đại diện. Giảm URL phát sinh và liên kết đến biến thể ở nguồn.
- **Dùng noindex cho mọi URL dư thừa:** crawler vẫn phải truy cập để đọc chỉ thị. Kiểm soát URL và điều hướng để tránh phát sinh.
- **Chặn URL trước khi gỡ khỏi sitemap:** crawler có thể không đọc được trạng thái hoặc chỉ thị cần thiết. Lập trình tự thay đổi phù hợp.
- **Đưa mọi URL vào sitemap:** sitemap chứa redirect, noindex hoặc bản sao làm tín hiệu kém chính xác. Chỉ đưa URL chuẩn có giá trị.
- **Cập nhật lastmod giả:** làm dữ liệu mất độ tin cậy. Chỉ cập nhật khi nội dung thay đổi đáng kể.
- **Tạo liên kết cho mọi tổ hợp bộ lọc:** mở rộng không gian URL không kiểm soát. Chỉ index landing page có nhu cầu rõ.
- **Dùng JavaScript click thay cho href:** crawler và công nghệ hỗ trợ khó khám phá đường dẫn. Dùng liên kết HTML có URL thực.
- **Dựa vào sitemap thay cho internal linking:** trang được khai báo nhưng thiếu ngữ cảnh điều hướng. Xây hub và liên kết liên quan.
- **Bỏ qua log máy chủ:** không biết crawler thực tế đang yêu cầu gì. Phân tích log đã xác minh theo template và status.
- **Tin user-agent là Googlebot:** bot giả có thể làm sai dữ liệu. Xác minh crawler hợp lệ khi cần.
- **Nới giới hạn truy cập của máy chủ chỉ để ép crawl:** có thể gây quá tải mà không bảo đảm crawler sẽ tăng tần suất. Tối ưu năng lực máy chủ và theo dõi phản hồi.
- **Chỉ đo tổng request:** bỏ qua request đang dành cho URL nào. Phân tích theo loại URL và giá trị.
- **Redirect tất cả URL cũ về trang chủ:** tạo đích không tương đương. Chỉ redirect khi có trang thay thế phù hợp.
- **Không kiểm tra sau khi đổi URL:** redirect chain, canonical và sitemap có thể không đồng bộ. Crawl lại và xác minh URL mẫu.
- **Coi crawl là bảo đảm index:** bỏ qua chất lượng và canonical. Đánh giá crawl, index và ranking riêng.
- **Thay đổi nhiều quy tắc cùng lúc:** khó xác định nguyên nhân khi có sự cố. Triển khai theo giai đoạn và lưu baseline.

## 16. Checklist xây dựng và duy trì chiến lược crawl

### Kiểm kê và đo hiện trạng

- [ ] Phạm vi domain, subdomain và thư mục đã rõ.
- [ ] Các template và hệ thống sinh URL đã được lập danh sách.
- [ ] Crawl nội bộ được cấu hình theo phạm vi và JavaScript phù hợp.
- [ ] Sitemap index và sitemap con đã được kiểm tra.
- [ ] GSC được xem theo đúng property và khoảng thời gian.
- [ ] Log crawler được thu thập và xác minh khi cần.
- [ ] Có baseline request, status, response time và phân bổ URL.

### Quản trị URL và nội dung

- [ ] URL cần crawl/index được phân loại rõ.
- [ ] Trang lọc có nhu cầu được chọn làm landing page riêng.
- [ ] Tổ hợp lọc ít giá trị không tạo URL crawlable đại trà.
- [ ] Tham số tracking và session không làm phát sinh URL nội dung dư thừa.
- [ ] URL sắp xếp, phân trang và biến thể được quản lý có chủ đích.
- [ ] Trang tìm kiếm nội bộ không được index đại trà.
- [ ] Trang cũ, hết hạn hoặc trùng lặp có quy tắc xử lý.

### Liên kết và sitemap

- [ ] Trang quan trọng được liên kết từ hub/danh mục phù hợp.
- [ ] Liên kết nội bộ dùng URL chuẩn và có `href`.
- [ ] Phân trang có URL có thể truy cập.
- [ ] Breadcrumb phản ánh cấu trúc thực tế.
- [ ] Sitemap chỉ chứa URL chuẩn, có giá trị và có thể index.
- [ ] `lastmod` phản ánh thay đổi nội dung có ý nghĩa.
- [ ] URL redirect, noindex và lỗi được loại khỏi sitemap.

### Kỹ thuật và hạ tầng

- [ ] Robots.txt không chặn nhầm trang hoặc tài nguyên quan trọng.
- [ ] Noindex được dùng khi crawler có thể đọc chỉ thị.
- [ ] Canonical phù hợp với quan hệ nội dung.
- [ ] Redirect đi thẳng đến đích và không tạo vòng lặp.
- [ ] Tỷ lệ 5xx/429 và timeout được theo dõi.
- [ ] Cache, CDN, WAF và rate limit không chặn crawler hợp lệ ngoài chủ đích.
- [ ] HTML và liên kết quan trọng có thể được crawler nhận biết.
- [ ] Tốc độ phản hồi máy chủ được theo dõi theo phân vị.

### Theo dõi và cải tiến

- [ ] Có KPI nội bộ với định nghĩa và mẫu số rõ ràng.
- [ ] Crawl lại sau mỗi thay đổi kiến trúc URL lớn.
- [ ] So sánh log và phân bổ request trước/sau.
- [ ] Theo dõi trạng thái index của tập URL mục tiêu.
- [ ] Lưu thay đổi, người phụ trách và ngày triển khai.
- [ ] Có quy trình kiểm tra khi xuất hiện URL mới hoặc template mới.

## 17. Bài tập thực hành

### Bối cảnh

Một website thương mại điện tử bán thiết bị gia dụng có 80.000 URL sản phẩm, 3.500 danh mục, 6.000 bài hướng dẫn và hệ thống lọc theo thương hiệu, màu, giá và công suất. Nhóm SEO ghi nhận trong log 30 ngày:

- 46% request Googlebot đã xác minh đến URL có tham số lọc hoặc sắp xếp.
- 18% request đến URL có UTM hoặc tham số tracking khác.
- 12% request đến URL sản phẩm cũ đang redirect.
- 4% request trả 5xx, tập trung vào thời gian đồng bộ tồn kho.
- Một nhóm bài hướng dẫn quan trọng không có liên kết từ hub chủ đề.
- Sitemap có một số URL redirect và URL sản phẩm đã ngừng kinh doanh.

Các tỷ lệ là dữ liệu giả định của tình huống học tập, không phải chuẩn ngành. Nhóm có thể truy cập crawl report, sitemap XML, GSC và log đã xác minh.

### Nhiệm vụ

1. Xác định ba nguồn lãng phí hoặc rủi ro crawl có mức ưu tiên cao nhất và giải thích.
2. Phân loại các nhóm URL cần crawl/index, cần crawl nhưng không index, hoặc nên hạn chế khám phá.
3. Đề xuất chính sách cho landing page bộ lọc và các tổ hợp lọc ít giá trị.
4. Đề xuất cách xử lý UTM, tham số sắp xếp và URL sản phẩm cũ.
5. Nêu cách điều tra lỗi 5xx trong thời gian đồng bộ tồn kho.
6. Thiết kế sitemap và liên kết nội bộ để ưu tiên sản phẩm, danh mục và bài hướng dẫn quan trọng.
7. Chọn công cụ phù hợp giữa robots.txt, noindex, canonical, redirect và 404/410 cho các tình huống.
8. Đề xuất baseline và ít nhất bốn KPI theo dõi sau triển khai.
9. Xây kế hoạch triển khai theo giai đoạn và cách kiểm tra rủi ro trước khi áp dụng toàn site.

### Sản phẩm cần nộp

- Ma trận phân loại URL.
- Bảng nguyên nhân, mức ưu tiên và hành động.
- Quy tắc URL cho bộ lọc và tracking.
- Đề xuất sitemap, internal links và xử lý redirect.
- Kế hoạch cải thiện máy chủ.
- Bộ KPI và lịch theo dõi.
- Checklist kiểm thử trước/sau triển khai.

### Gợi ý tự đối chiếu

Một lời giải tốt cần xử lý nguồn URL phát sinh trước khi chỉ dùng robots.txt để chặn. UTM và tham số sắp xếp không nên tạo liên kết nội bộ dư thừa; landing page lọc có nhu cầu thực cần URL ổn định và có nội dung phù hợp. URL sản phẩm cũ cần redirect tương đương hoặc trạng thái gỡ phù hợp, đồng thời cập nhật sitemap và inlink. Lỗi 5xx cần được xử lý ở tầng máy chủ. Bài hướng dẫn quan trọng cần liên kết từ hub chủ đề. Các chỉ số phải đo cả tổng request lẫn phân bổ request đến URL mục tiêu.

## 18. Tự kiểm tra kiến thức

1. Crawl capacity và crawl demand khác nhau như thế nào?
2. Vì sao website nhỏ thường không cần tối ưu crawl budget như website rất lớn?
3. Crawl, indexing và ranking có quan hệ nhưng khác nhau ra sao?
4. Log máy chủ bổ sung bằng chứng gì mà crawl nội bộ không có?
5. Vì sao không nên tin user-agent đơn lẻ khi xác định Googlebot?
6. Làm thế nào phát hiện lãng phí crawl từ faceted navigation?
7. Vì sao canonical không ngăn crawler truy cập URL biến thể?
8. Khi nào dùng robots.txt và khi nào dùng noindex?
9. Sitemap nên chứa những loại URL nào và không nên chứa những loại nào?
10. Vì sao liên kết HTML có `href` quan trọng với khả năng khám phá?
11. Caching và conditional request giúp giảm tải như thế nào?
12. Làm sao đo hiệu quả chiến lược crawl mà không chỉ nhìn tổng request?

Người học đạt yêu cầu khi có thể phân tích dữ liệu crawl, sitemap và log, xác định nguồn URL dư thừa, chọn đúng cơ chế kỹ thuật và xây kế hoạch ưu tiên có thể đo lường.

## 19. Nguyên tắc áp dụng vào SEO kỹ thuật

Với website lớn, hãy bắt đầu từ dữ liệu thực tế: URL nào được crawler yêu cầu, nhóm URL nào chiếm nhiều request, máy chủ phản hồi ra sao và những trang nào thực sự cần được khám phá. Phân loại URL theo giá trị và mục tiêu index; xử lý nguồn tạo URL dư thừa trong bộ lọc, tham số, session và hệ thống xuất bản. Xây liên kết nội bộ có ngữ cảnh, duy trì sitemap sạch và chọn đúng vai trò của robots.txt, noindex, canonical, redirect cùng mã trạng thái HTTP.

Kết hợp crawl nội bộ, log máy chủ, sitemap và Search Console để xác minh trước/sau. Tối ưu khả năng đáp ứng của máy chủ, rendering và caching; triển khai thay đổi theo giai đoạn để phát hiện tác động ngoài dự kiến. Theo dõi cả request đến URL mục tiêu, tỷ lệ lỗi, chất lượng sitemap, trạng thái indexing và hành vi người dùng.

Một chiến lược crawl hiệu quả không nhằm làm crawler truy cập mọi URL nhiều nhất có thể. Nó giúp crawler tiếp cận đúng nội dung, đúng thời điểm và trong điều kiện máy chủ ổn định, đồng thời giữ cho không gian URL có thể quản trị khi website tiếp tục phát triển.
