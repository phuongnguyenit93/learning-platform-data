# Phân tích cách crawler khám phá và truy cập URL

Crawler là chương trình tự động truy cập các URL để thu thập nội dung và phát hiện những đường dẫn khác. Trong SEO, crawler của công cụ tìm kiếm giúp khám phá trang, tải tài nguyên, đọc phản hồi máy chủ và thu thập thông tin cần thiết cho các hệ thống xử lý tiếp theo. Muốn website có cơ hội xuất hiện trong tìm kiếm, trước hết URL cần có thể được phát hiện và truy cập phù hợp.

Tuy nhiên, “Google chưa thấy trang”, “trang chưa được crawl” và “trang chưa được lập chỉ mục” là ba tình huống khác nhau. Một URL có thể đã được phát hiện nhưng chưa được tải; đã được tải nhưng nội dung chưa được kết xuất đầy đủ; đã crawl nhưng chưa được lập chỉ mục; hoặc đã được lập chỉ mục nhưng không xuất hiện cho truy vấn mục tiêu. Việc chẩn đoán cần xác định URL đang dừng ở giai đoạn nào thay vì chỉ gửi yêu cầu lập chỉ mục nhiều lần.

Bài học này giải thích cách crawler khám phá URL, cách yêu cầu truy cập được thực hiện, những yếu tố ảnh hưởng tới crawl và rendering, vai trò của robots.txt, mã HTTP, sitemap, liên kết nội bộ, JavaScript và năng lực máy chủ. Phần cuối hướng dẫn thu thập bằng chứng, đọc log, dùng công cụ kiểm tra và xử lý các tình huống phổ biến trên website nội dung, thương mại điện tử và dịch vụ.

## 1. Crawler, crawling và indexing là gì?

**Crawler** (còn gọi là bot, spider hoặc robot) là chương trình tự động gửi yêu cầu tới website để lấy tài nguyên và khám phá URL. Crawler có thể thuộc công cụ tìm kiếm, công cụ kiểm tra website, dịch vụ giám sát hoặc hệ thống bên thứ ba.

**Crawling** là quá trình crawler truy cập URL, nhận phản hồi và thu thập nội dung hoặc đường dẫn. **Indexing** là quá trình xử lý và lựa chọn thông tin để đưa vào chỉ mục phục vụ truy vấn. Hai quá trình có liên quan nhưng không đồng nghĩa.

Trong SEO, khi nói “Googlebot crawl trang”, thường đang nói tới việc crawler của Google truy cập URL. Việc Googlebot tải được trang không đảm bảo trang sẽ được lập chỉ mục hoặc xếp hạng.

### Phân biệt các trạng thái

| Trạng thái | Ý nghĩa | Câu hỏi cần kiểm tra |
|---|---|---|
| URL chưa được phát hiện | Hệ thống chưa biết URL từ những nguồn có thể truy cập | Có liên kết, sitemap hoặc nguồn khám phá phù hợp không? |
| Đã phát hiện, chưa crawl | URL đã được biết nhưng chưa được tải trong thời điểm quan sát | Có lý do ưu tiên thấp, hạn chế truy cập hoặc trì hoãn không? |
| Đã crawl | Crawler đã gửi yêu cầu và nhận nội dung/phản hồi | HTTP, nội dung và tài nguyên có đúng không? |
| Đã kết xuất | Nội dung phụ thuộc JavaScript đã được xử lý trong môi trường render | Nội dung chính và liên kết có xuất hiện sau render không? |
| Đã lập chỉ mục | URL hoặc nội dung được hệ thống chọn đưa vào chỉ mục | Canonical, chất lượng và tính trùng lặp có phù hợp không? |
| Có hiển thị tìm kiếm | Trang được chọn cho một số truy vấn | Intent, nội dung, cạnh tranh và các hệ thống xếp hạng ra sao? |

Các trạng thái có thể thay đổi theo thời gian. Báo cáo trong công cụ tìm kiếm cũng có độ trễ và có thể phản ánh một lần crawl trước đó.

### Không phải mọi crawler đều hoạt động giống nhau

Crawler của công cụ tìm kiếm, crawler audit SEO và bot giám sát có mục đích, giới hạn và khả năng khác nhau. Một công cụ audit có thể được cấu hình để render JavaScript, đi qua liên kết nofollow hoặc bỏ qua robots.txt; crawler công cụ tìm kiếm có quy tắc riêng. Vì vậy, kết quả crawl từ công cụ bên thứ ba không tự động đại diện chính xác cho cách Google truy cập website.

Khi so sánh, cần ghi rõ:
- Tên crawler và user-agent.
- Cấu hình robots và rendering.
- Điểm bắt đầu crawl.
- Giới hạn độ sâu, số URL và tốc độ.
- Có dùng cookie hoặc xác thực không.
- Thời điểm thực hiện.

## 2. Các giai đoạn từ khám phá URL đến lập chỉ mục

Có thể mô tả quá trình ở mức khái quát thành các bước: phát hiện URL, xếp hàng và lên lịch crawl, gửi yêu cầu, nhận phản hồi, kết xuất khi cần, phân tích nội dung và liên kết, sau đó xử lý cho indexing. Hệ thống tìm kiếm thực tế phức tạp hơn và có thể thực hiện một số bước song song hoặc lặp lại.

### Giai đoạn 1: Khám phá URL (URL discovery)

Crawler có thể biết một URL thông qua:
- Liên kết nội bộ trên trang đã biết.
- Sitemap XML.
- Liên kết từ website bên ngoài.
- Chuyển hướng từ URL cũ.
- Các nguồn dữ liệu và cơ chế khám phá khác mà công cụ tìm kiếm hỗ trợ.

URL trong sitemap là gợi ý về những trang website muốn công cụ tìm kiếm biết tới. Sitemap không bảo đảm URL sẽ được crawl hoặc lập chỉ mục.

### Giai đoạn 2: Lên lịch và lựa chọn crawl

Sau khi biết URL, hệ thống quyết định khi nào và có nên truy cập URL hay không. Quyết định có thể phụ thuộc vào nhiều yếu tố như khả năng truy cập máy chủ, mức độ thay đổi, mức độ quan trọng được suy ra từ cấu trúc website và nhu cầu thu thập dữ liệu của hệ thống.

Không phải URL được phát hiện sẽ được crawl ngay lập tức. Việc gửi yêu cầu lập chỉ mục không bảo đảm URL được tải ngay hoặc được chọn vào chỉ mục.

### Giai đoạn 3: Gửi yêu cầu và nhận phản hồi

Crawler kết nối tới máy chủ và yêu cầu tài nguyên. Máy chủ có thể trả về:
- Nội dung HTML thành công.
- Chuyển hướng.
- Trang không tồn tại.
- Lỗi máy chủ.
- Giới hạn tốc độ.
- Yêu cầu xác thực hoặc phản hồi bị chặn.

Mã trạng thái, header và nội dung phản hồi cung cấp bằng chứng quan trọng về khả năng truy cập.

### Giai đoạn 4: Kết xuất và phân tích

Nếu trang phụ thuộc JavaScript, crawler có thể cần xử lý thêm để xem nội dung được tạo ở phía trình duyệt. Hệ thống phân tích HTML, nội dung, metadata, liên kết và các tín hiệu liên quan.

Một trang trả về HTML ban đầu gần như trống nhưng chỉ hiển thị nội dung sau khi chạy JavaScript có thể tạo ra khoảng cách giữa nội dung người dùng nhìn thấy và nội dung crawler đọc được. Cần kiểm tra cả HTML ban đầu và DOM sau render.

### Giai đoạn 5: Xử lý và lập chỉ mục

Sau khi crawl, hệ thống có thể phân tích canonical, nội dung trùng lặp, khả năng lập chỉ mục, ngôn ngữ, chất lượng và nhiều yếu tố khác. Không phải URL nào crawl thành công cũng được lập chỉ mục.

### Sơ đồ tổng quát

~~~mermaid
flowchart TD
    A["Nguồn khám phá URL"] --> B["URL được phát hiện"]
    B --> C["Lên lịch và lựa chọn crawl"]
    C --> D["Kiểm tra quyền truy cập và gửi request"]
    D --> E{"Phản hồi máy chủ"}
    E -- "2xx" --> F["Nhận HTML và tài nguyên"]
    E -- "3xx" --> G["Theo dõi redirect phù hợp"]
    E -- "4xx" --> H["Xử lý URL lỗi hoặc bị hạn chế"]
    E -- "5xx / 429" --> I["Gặp lỗi máy chủ hoặc giới hạn tốc độ"]
    G --> F
    F --> J["Render khi cần và phân tích"]
    J --> K["Đánh giá canonical, nội dung và indexability"]
    K --> L["Quyết định lập chỉ mục"]
    L --> M["Có thể xuất hiện trong tìm kiếm"]
~~~

Sơ đồ là mô hình giải thích, không phải bản mô tả nội bộ đầy đủ về kiến trúc crawler của một công cụ tìm kiếm cụ thể.

## 3. Crawler khám phá URL từ liên kết nội bộ

Liên kết nội bộ là một trong những con đường quan trọng để crawler tìm URL mới. Khi crawler tải một trang, nó có thể phân tích các liên kết trong HTML và thêm những URL phù hợp vào tập URL cần xử lý.

### Liên kết HTML có href

Một liên kết thông thường có thể được thể hiện như sau:

~~~html
<a href="/kien-thuc/kiem-tra-mang-loc/">
  cách kiểm tra màng lọc
</a>
~~~

Phần tử a với thuộc tính href cung cấp đích URL rõ ràng. Cần bảo đảm:
- href chứa URL hợp lệ.
- Đích liên kết tồn tại và trả về phản hồi phù hợp.
- Anchor mô tả đúng nội dung đích.
- Liên kết không bị tạo chỉ sau một thao tác mà crawler không thể thực hiện.
- URL đích là phiên bản chuẩn mà website muốn sử dụng.

### Nút JavaScript không tương đương liên kết

Ví dụ sau là một nút gọi hàm:

~~~html
<button onclick="openArticle()">
  Đọc bài hướng dẫn
</button>
~~~

Nút phù hợp cho thao tác giao diện như mở hộp thoại hoặc gửi biểu mẫu. Nếu mục đích là điều hướng tới một URL nội dung, hãy dùng liên kết có href. Không nên dựa hoàn toàn vào sự kiện click để crawler phát hiện trang.

### Liên kết cần tồn tại trong cấu trúc có thể khám phá

Các URL quan trọng nên có đường dẫn từ những trang đã được biết:
- Trang chủ tới danh mục chính.
- Danh mục tới danh mục con hoặc sản phẩm.
- Hub chủ đề tới bài viết chuyên sâu.
- Bài viết tới tài nguyên bổ trợ liên quan.
- Trang sản phẩm tới phụ kiện hoặc hướng dẫn sử dụng.

Không cần liên kết mọi URL từ trang chủ. Cấu trúc cần giúp người dùng và crawler đi theo các quan hệ hợp lý.

### Liên kết trong menu, breadcrumb và nội dung

Menu giúp truy cập khu vực chính; breadcrumb thể hiện phân cấp; liên kết theo ngữ cảnh giúp khám phá trang liên quan. Mỗi loại có vai trò khác nhau.

Một URL chỉ xuất hiện trong khối “bài liên quan” có thể vẫn được khám phá, nhưng cần kiểm tra khối đó có thực sự hiển thị, chứa href và không bị ẩn khỏi HTML hoặc chỉ tạo sau tương tác không tương thích.

## 4. Sitemap XML hỗ trợ khám phá URL như thế nào?

Sitemap XML là tệp liệt kê các URL mà website muốn công cụ tìm kiếm biết tới. Sitemap hữu ích khi website có nhiều trang, nội dung mới thường xuyên hoặc cấu trúc liên kết phức tạp.

Ví dụ đơn giản:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://www.example.com/kien-thuc/kiem-tra-mang-loc/</loc>
    <lastmod>2026-12-10</lastmod>
  </url>
</urlset>
~~~

Đây là ví dụ cấu trúc. Trong thực tế, URL và ngày sửa đổi phải phản ánh dữ liệu thật.

### URL nào nên đưa vào sitemap?

Thông thường, ưu tiên URL:
- Trả về trạng thái thành công.
- Là URL chuẩn mà website muốn công cụ tìm kiếm xem xét.
- Có nội dung hữu ích và mục tiêu lập chỉ mục rõ ràng.
- Không bị chặn crawl hoặc đặt noindex ngoài dự kiến.
- Không phải URL chuyển hướng, lỗi hoặc biến thể trùng lặp không cần thiết.

Sitemap nên phản ánh trạng thái mong muốn của website. Nếu sitemap chứa nhiều URL redirect, 404, noindex hoặc canonical sang URL khác, dữ liệu khai báo sẽ thiếu nhất quán.

### Vai trò của lastmod

**lastmod** nên phản ánh thời điểm nội dung tại URL thực sự được cập nhật đáng kể. Không nên đổi ngày mỗi lần chạy build hoặc mỗi lần sitemap được tạo nếu nội dung không thay đổi. Giá trị không chính xác làm giảm độ hữu ích của tín hiệu cập nhật.

### Sitemap không thay thế liên kết nội bộ

Sitemap có thể giúp phát hiện URL, nhưng không giải thích đầy đủ mối quan hệ giữa các trang và không giúp người dùng điều hướng. Một trang quan trọng vẫn cần liên kết nội bộ phù hợp.

### Sitemap index và chia tệp

Website lớn có thể chia sitemap theo loại nội dung hoặc thư mục và dùng sitemap index để tham chiếu các tệp con. Cần tuân thủ giới hạn định dạng và kích thước hiện hành của giao thức sitemap, đồng thời tránh tạo sitemap quá lớn hoặc không thể xử lý.

## 5. URL chuẩn hóa và các biến thể URL

Crawler có thể gặp nhiều URL khác nhau nhưng cùng dẫn tới nội dung giống hoặc gần giống. Nếu website không quản lý URL nhất quán, hệ thống có thể phải xử lý nhiều biến thể không cần thiết.

### Những nguồn tạo URL biến thể

- HTTP và HTTPS.
- www và non-www.
- Dấu gạch cuối và không có dấu gạch cuối.
- Chữ hoa và chữ thường.
- Tham số tracking.
- Tham số lọc, sắp xếp và phân trang.
- Session ID.
- Bộ lọc nhiều tổ hợp.
- URL có hoặc không có mã hóa ký tự.
- Các đường dẫn cũ sau khi đổi cấu trúc.

Ví dụ:
~~~text
https://example.com/may-loc/
https://www.example.com/may-loc/
http://example.com/may-loc
https://example.com/may-loc/?utm_source=newsletter
https://example.com/may-loc/?sort=price
~~~

Các URL này có thể có ý nghĩa khác nhau tùy hệ thống. Không được xóa mọi tham số theo một quy tắc chung.

### Chọn URL chuẩn (canonical URL)

Canonical là tín hiệu giúp website chỉ ra URL đại diện khi có các trang trùng lặp hoặc rất tương tự. Canonical không phải lệnh tuyệt đối buộc công cụ tìm kiếm phải chọn URL đó.

Cần giữ nhất quán:
- Liên kết nội bộ trỏ tới URL chuẩn.
- Sitemap chứa URL chuẩn.
- Canonical tự tham chiếu hoặc khai báo đúng theo chiến lược.
- Redirect đưa URL cũ tới URL mới khi thực sự cần.
- Các phiên bản ngôn ngữ/khu vực được cấu hình phù hợp.

Không dùng canonical thay cho redirect khi người dùng truy cập URL cũ cần được chuyển sang URL mới. Không dùng canonical để giải quyết những trang có nội dung và ý định thực sự khác nhau.

### Tham số tracking và tham số chức năng

UTM thường dùng để đo nguồn truy cập và không nhất thiết đại diện cho nội dung mới. Tham số lọc hoặc phân trang có thể thay đổi tập sản phẩm và cần được xem xét riêng.

Trước khi quyết định canonical hoặc kiểm soát crawl, hãy xác định:
- URL có nội dung khác biệt không?
- Người dùng có cần chia sẻ hoặc lưu URL đó không?
- Trang có nhu cầu tìm kiếm riêng không?
- Có thể tạo vô hạn tổ hợp không?
- Nội dung có đủ độc lập để được lập chỉ mục không?

## 6. Robots.txt kiểm soát truy cập của crawler

Robots.txt là tệp đặt tại thư mục gốc của host, dùng để đưa ra quy tắc crawler được phép hoặc không được phép truy cập những đường dẫn nhất định. Đây là cơ chế quản lý crawl, không phải công cụ bảo mật.

Ví dụ:

~~~text
User-agent: *
Disallow: /admin/
Disallow: /cart/
Allow: /cart/help/

Sitemap: https://www.example.com/sitemap.xml
~~~

Ví dụ trên chỉ minh họa cú pháp. Cần kiểm tra quy tắc thực tế và cách crawler mục tiêu diễn giải.

### Robots.txt không bảo vệ dữ liệu riêng tư

Nếu một trang cần bảo mật, phải dùng xác thực và kiểm soát quyền truy cập ở máy chủ. Robots.txt là tệp công khai; URL bị chặn vẫn có thể được người khác biết và truy cập trực tiếp nếu máy chủ không bảo vệ.

### Disallow không đồng nghĩa noindex

Hai cơ chế có mục tiêu khác nhau:
- **Disallow** trong robots.txt hạn chế crawler truy cập URL.
- **noindex** là chỉ thị trên trang hoặc header mà crawler cần đọc được để biết không đưa trang vào chỉ mục.

Nếu robots.txt chặn URL, crawler có thể không tải trang để đọc meta robots hoặc header noindex. Vì vậy, chỉ chặn crawl không bảo đảm URL biến mất khỏi chỉ mục; URL vẫn có thể được biết từ liên kết bên ngoài hoặc nguồn khác.

### Ví dụ meta robots

~~~html
<meta name="robots" content="noindex,follow">
~~~

Với trang cần loại khỏi chỉ mục, phải bảo đảm crawler có thể truy cập để đọc chỉ thị này. Khi mục tiêu đã đạt và chính sách crawl phù hợp, cần đánh giá lại cách quản lý URL.

### Kiểm tra quy tắc theo user-agent

Robots.txt có thể có nhóm quy tắc riêng cho từng user-agent. Một URL có thể bị chặn với crawler này nhưng không bị chặn với crawler khác. Khi audit, hãy kiểm tra đúng bot mục tiêu và toàn bộ quy tắc có hiệu lực.

### Những lỗi robots.txt thường gặp

- Chặn nhầm thư mục nội dung quan trọng.
- Dùng wildcard quá rộng.
- Đặt tệp sai host hoặc sai đường dẫn gốc.
- Chặn tài nguyên cần thiết để render trang.
- Coi robots.txt là biện pháp bảo mật.
- Đưa URL noindex vào sitemap nhưng không rà soát.
- Thêm quy tắc mới mà không kiểm tra tác động tới các URL hiện có.

## 7. Mã trạng thái HTTP và khả năng truy cập URL

Khi crawler yêu cầu một URL, máy chủ trả về mã trạng thái HTTP. Mã này giúp phân biệt trang thành công, chuyển hướng, lỗi phía client, lỗi máy chủ và giới hạn tốc độ.

### Nhóm mã thường gặp

| Mã | Ý nghĩa khái quát | Hướng kiểm tra SEO |
|---|---|---|
| 200 | Thành công | Kiểm tra nội dung, canonical, robots và chất lượng |
| 201/204 | Tạo thành công/không có nội dung | Thường không phải phản hồi HTML mong muốn cho trang nội dung |
| 301/308 | Chuyển hướng vĩnh viễn | Cập nhật liên kết và sitemap tới URL đích |
| 302/307 | Chuyển hướng tạm thời | Xác minh có đúng là tạm thời không |
| 304 | Không thay đổi theo cơ chế cache | Không phải lỗi nội dung; cần hiểu ngữ cảnh request |
| 400 | Yêu cầu không hợp lệ | Kiểm tra URL, request hoặc quy tắc máy chủ |
| 401/403 | Chưa xác thực/bị từ chối | Kiểm tra quyền truy cập và cấu hình bảo vệ |
| 404 | Không tìm thấy | Cập nhật liên kết, quyết định giữ, chuyển hướng hay gỡ |
| 410 | Tài nguyên đã bị gỡ | Dùng khi tài nguyên thực sự không còn và chính sách phù hợp |
| 429 | Quá nhiều yêu cầu | Kiểm tra giới hạn tốc độ và tải crawler |
| 500/502/503/504 | Lỗi máy chủ hoặc gateway | Kiểm tra log, ứng dụng, hạ tầng và khả năng chịu tải |

Không thể kết luận chỉ từ mã trạng thái mà không xem nội dung phản hồi và mục tiêu URL. Ví dụ, một URL trả 200 nhưng hiển thị thông báo “không tìm thấy” có thể là soft 404.

### Soft 404

Soft 404 xảy ra khi URL trả mã thành công nhưng nội dung cho thấy tài nguyên không tồn tại hoặc không có giá trị như một trang thực. Ví dụ:
- Trang sản phẩm đã hết và không có nội dung thay thế nhưng vẫn trả 200.
- Trang tìm kiếm không có kết quả hiển thị thông báo trống nhưng trả 200.
- Mẫu trang lỗi được render với HTTP 200.

Cần trả mã phù hợp hoặc cung cấp nội dung thực sự hữu ích theo mục tiêu URL.

### Redirect cần có đích hợp lý

Khi chuyển trang:
- Chuyển tới trang thay thế tương đương khi có.
- Tránh redirect chain dài.
- Tránh vòng lặp redirect.
- Không đưa mọi URL lỗi về trang chủ.
- Cập nhật liên kết nội bộ và sitemap về URL đích cuối.
- Kiểm tra redirect hoạt động trên cả HTTP/HTTPS và host chuẩn.

### Lỗi máy chủ và giới hạn tốc độ

Lỗi 5xx hoặc 429 lặp lại có thể khiến crawler giảm tần suất truy cập hoặc không lấy được nội dung trong một số lần thử. Cần kiểm tra:
- Tải CPU, bộ nhớ và database.
- Timeout ứng dụng.
- CDN, WAF và firewall.
- Rate limit.
- Lỗi theo vùng địa lý hoặc IP.
- Tác vụ nền và thời điểm tải cao.

Không nên nới giới hạn vô điều kiện. Cần phân biệt bot hợp lệ với lưu lượng giả mạo hoặc tấn công.

## 8. JavaScript, rendering và nội dung crawler nhìn thấy

Nhiều website hiện đại dùng JavaScript để tải dữ liệu, xây dựng giao diện và tạo liên kết. Điều đó không tự động khiến trang không thể crawl, nhưng cách triển khai có thể tạo ra khác biệt giữa HTML ban đầu, DOM sau render và nội dung người dùng nhìn thấy.

### Client-side rendering

Trong mô hình client-side rendering, máy chủ có thể trả HTML khung, sau đó JavaScript tải dữ liệu và tạo nội dung.

Rủi ro có thể gồm:
- Nội dung chính chưa có trong HTML ban đầu.
- JavaScript lỗi hoặc phụ thuộc API không truy cập được.
- Liên kết chỉ được tạo sau một thao tác người dùng.
- Nội dung cần cookie hoặc trạng thái phiên.
- Tài nguyên JS/CSS bị chặn hoặc tải lỗi.
- Render mất nhiều thời gian hoặc vượt giới hạn xử lý.

### Server-side rendering và prerendering

Server-side rendering có thể trả nội dung HTML đã được tạo từ máy chủ. Prerendering hoặc các mô hình kết xuất kết hợp có thể giúp nội dung quan trọng sẵn sàng trong HTML ban đầu.

Không phải website nào cũng cần chuyển toàn bộ sang server-side rendering. Hãy chọn kiến trúc phù hợp, nhưng bảo đảm nội dung chính và liên kết quan trọng có thể được truy cập và xử lý ổn định.

### Kiểm tra HTML ban đầu và DOM sau render

So sánh:
- View Source hoặc phản hồi HTML ban đầu.
- DOM sau khi JavaScript chạy.
- Nội dung hiển thị trên trình duyệt.
- Kết quả render bằng công cụ kiểm tra phù hợp.

Kiểm tra các thành phần:
- Title và meta robots.
- Nội dung chính.
- Heading.
- Canonical.
- Liên kết href.
- Dữ liệu có cấu trúc.
- Ảnh và tài nguyên cần thiết.
- Nội dung được tải từ API.

Nếu trang hiển thị tốt cho người dùng nhưng nội dung chính vắng trong HTML và render, cần xác định nguyên nhân trước khi kết luận crawler không thể xử lý JavaScript.

### Không dựa vào sự kiện click để tải nội dung cốt lõi

Nội dung quan trọng không nên chỉ xuất hiện sau khi người dùng bấm nút, cuộn đặc biệt hoặc tương tác không được crawler thực hiện. Nếu nội dung cần được khám phá, hãy cung cấp đường dẫn và nội dung theo cách có thể truy cập.

### Lazy loading

Lazy loading giúp tải ảnh hoặc nội dung khi cần để tiết kiệm tài nguyên. Tuy nhiên:
- Ảnh quan trọng cần có URL nguồn có thể khám phá.
- Nội dung không nên chỉ được tải sau một thao tác không thể tự động thực hiện.
- Kiểm tra vùng nội dung ở cuối trang và phân trang.
- Dùng cơ chế phù hợp để nội dung có thể tiếp cận khi cuộn hoặc render.

## 9. Tài nguyên cần thiết và lỗi tải trang

Crawler không chỉ lấy HTML. Để kết xuất trang, trình duyệt hoặc hệ thống render có thể cần CSS, JavaScript, ảnh, font và dữ liệu từ API.

### Những tài nguyên cần kiểm tra

- CSS điều khiển bố cục và khả năng hiển thị.
- JavaScript tạo nội dung hoặc liên kết.
- Ảnh sản phẩm và hình minh họa.
- Font và biểu tượng.
- API cung cấp dữ liệu.
- Tài nguyên từ CDN hoặc host bên thứ ba.

Nếu các tài nguyên cần thiết bị chặn hoặc trả lỗi, trang có thể được hiển thị khác với trải nghiệm dự kiến.

### Phân biệt tài nguyên quan trọng và không quan trọng

Không phải mọi ảnh trang trí hoặc script phân tích đều cần crawler tải để hiểu nội dung. Ưu tiên kiểm tra tài nguyên ảnh hưởng tới:
- Nội dung chính.
- Liên kết điều hướng.
- Metadata.
- Thông tin sản phẩm hoặc dịch vụ.
- Trạng thái hiển thị và khả năng sử dụng.

### Kiểm tra lỗi tài nguyên

Dùng trình duyệt, công cụ kiểm tra URL và log để xác định:
- Request nào trả 403/404/5xx?
- Có lỗi CORS hoặc API không?
- Có tài nguyên bị robots chặn không?
- Có lỗi JavaScript trong console không?
- Có khác biệt giữa thiết bị hoặc user-agent không?
- CDN có trả phiên bản cũ hoặc nội dung không nhất quán không?

Không mở quyền truy cập toàn bộ tài nguyên một cách máy móc. Chỉ điều chỉnh những tài nguyên cần thiết và không chứa dữ liệu riêng tư.

## 10. Khả năng máy chủ và tốc độ phản hồi

Crawler cần truy cập máy chủ ổn định. Nếu máy chủ thường xuyên timeout, trả lỗi hoặc phản hồi chậm, việc thu thập dữ liệu có thể bị ảnh hưởng.

### Những yếu tố ảnh hưởng

- Thời gian phản hồi máy chủ.
- Tải CPU, RAM và database.
- Số request đồng thời.
- Cache và CDN.
- Truy vấn database nặng.
- API phụ thuộc dịch vụ bên ngoài.
- WAF, firewall và rate limit.
- Lỗi mạng, DNS hoặc TLS.
- Tác vụ nền chạy cùng thời điểm.

### Phân biệt tốc độ trang với khả năng crawl

Một trang tải chậm với người dùng không nhất thiết luôn bị crawler bỏ qua; ngược lại, trang có chỉ số trải nghiệm tốt vẫn có thể bị lỗi truy cập do firewall hoặc máy chủ. Cần kiểm tra cả:
- Thời gian phản hồi HTML.
- Tỷ lệ mã 5xx/429.
- Timeout và reset kết nối.
- Tài nguyên cần render.
- Core Web Vitals và trải nghiệm thực tế.

Core Web Vitals đo trải nghiệm tải và tương tác của người dùng; chúng không thay thế việc kiểm tra crawler có truy cập được URL hay không.

### Điều chỉnh tốc độ crawl

Với website lớn, cần theo dõi mức tải do bot tạo ra. Nếu phát hiện bot hợp lệ gửi quá nhiều request trong thời điểm máy chủ yếu, phối hợp giữa SEO và kỹ thuật để:
- Xác định bot và nguồn request.
- Kiểm tra pattern URL đang được crawl.
- Tối ưu cache và phản hồi.
- Loại bỏ URL sinh vô hạn.
- Khắc phục endpoint chậm.
- Duy trì khả năng truy cập cho người dùng thật.

Không nên chặn toàn bộ crawler để xử lý vấn đề tải nếu có thể sửa nguyên nhân cụ thể. Nếu cần giới hạn, phải hiểu tác động tới crawl và chính sách của công cụ tìm kiếm.

## 11. Crawl budget và khi nào cần quan tâm

Crawl budget là cách nói về lượng tài nguyên thu thập dữ liệu mà crawler có thể dành cho một website trong một khoảng thời gian. Với website lớn, có hàng triệu URL hoặc thay đổi liên tục, việc quản lý URL và khả năng máy chủ có thể ảnh hưởng tới việc crawler phân bổ lượt truy cập.

Không phải website nhỏ nào cũng cần tối ưu crawl budget như một dự án riêng. Nếu website có vài trăm trang, phần lớn URL quan trọng được crawl và không có dấu hiệu máy chủ quá tải, ưu tiên thường là cấu trúc, liên kết, chất lượng và indexability.

### Khi nào crawl budget đáng chú ý?

- Website có số lượng URL rất lớn.
- Bộ lọc tạo ra nhiều tổ hợp URL.
- Lịch, tìm kiếm nội bộ hoặc session sinh URL không giới hạn.
- Nội dung thay đổi liên tục.
- Nhiều URL trùng lặp hoặc chất lượng thấp.
- Máy chủ gặp lỗi hoặc giới hạn tốc độ.
- Các URL quan trọng được crawl không thường xuyên dù đã có đường dẫn tốt.

### Hai nhóm yếu tố cần xem xét

Ở mức khái quát:
- **Crawl capacity:** mức độ crawler có thể truy cập website mà không gây quá tải và không bị máy chủ từ chối.
- **Crawl demand:** mức độ hệ thống muốn thu thập URL dựa trên nhiều tín hiệu như tầm quan trọng, tính mới và nhu cầu cập nhật.

Đây là cách giải thích tổng quát. Không thể xác định một con số crawl budget cố định chỉ bằng cách nhìn số URL trong sitemap.

### Cách cải thiện hiệu quả crawl

- Giảm URL trùng lặp hoặc biến thể không cần thiết.
- Kiểm soát faceted navigation và tham số.
- Cập nhật liên kết nội bộ tới URL chuẩn.
- Loại URL lỗi và redirect khỏi sitemap.
- Cải thiện tốc độ và độ ổn định máy chủ.
- Đảm bảo trang quan trọng có đường dẫn rõ.
- Dùng robots và canonical đúng mục đích.
- Tránh tạo crawl trap từ lịch, tìm kiếm nội bộ và bộ lọc.

Không chặn URL chỉ vì nó có ít traffic. Cần xác định trang có mục đích, giá trị và khả năng lập chỉ mục mong muốn hay không.

## 12. Crawl trap và các nguồn URL tăng không kiểm soát

Crawl trap là cấu trúc hoặc chức năng tạo ra rất nhiều URL mà crawler có thể tiếp tục khám phá, thường không có điểm dừng hoặc không mang lại nội dung khác biệt đáng kể.

### Bộ lọc và faceted navigation

Một danh mục có thể cho lọc theo:
- Thương hiệu.
- Giá.
- Màu sắc.
- Kích thước.
- Tính năng.
- Sắp xếp.
- Nhiều tổ hợp thuộc tính.

Nếu mỗi tổ hợp sinh một URL có thể crawl, số lượng URL tăng theo cấp số nhân. Cần quyết định tổ hợp nào có nhu cầu tìm kiếm và giá trị độc lập; những tổ hợp còn lại cần được quản lý phù hợp.

### Lịch và phân trang vô hạn

Một hệ thống lịch có thể sinh URL cho mọi ngày trong tương lai; trang phân trang có thể tạo liên kết vô hạn hoặc lỗi. Cần giới hạn phạm vi hợp lý và bảo đảm chỉ có URL thực sự có nội dung được tạo.

### Tìm kiếm nội bộ

URL tìm kiếm nội bộ thường tạo nhiều biến thể truy vấn, có thể dẫn crawler vào hàng nghìn trang kết quả gần giống nhau. Phần lớn website không cần đưa mọi trang tìm kiếm nội bộ vào chỉ mục. Hãy kiểm soát liên kết và chính sách crawl/index phù hợp.

### Session ID và tham số động

Không nên đưa session ID vào URL công khai nếu có thể dùng cookie hoặc cơ chế khác. Session trong URL có thể tạo nhiều biến thể của cùng trang và làm lộ thông tin phiên nếu thiết kế không an toàn.

### Trang vô nghĩa hoặc không có kết quả

Nếu bộ lọc tạo trang trống, trang lỗi hoặc trang không có sản phẩm, cần trả trạng thái và nội dung phù hợp. Không tạo hàng loạt URL trả 200 với thông báo trống.

### Cách nhận diện crawl trap

- Crawl số lượng URL tăng bất thường so với số trang nội dung.
- Nhiều URL chỉ khác tham số.
- Độ sâu crawl tăng mà không khám phá thêm nội dung có ích.
- Bot dành nhiều request cho trang tìm kiếm, lọc hoặc lịch.
- Log cho thấy cùng một pattern URL được truy cập lặp lại.
- Sitemap hoặc liên kết tự động tạo URL không giới hạn.

## 13. Xác minh crawler và đọc server log

Server log ghi lại các request tới máy chủ, thường bao gồm thời gian, IP, phương thức, URL, mã trạng thái, user-agent và dữ liệu truyền tải. Log giúp biết bot nào thực sự truy cập URL, vào thời điểm nào và nhận phản hồi gì.

### Những trường log hữu ích

| Trường | Ý nghĩa |
|---|---|
| Timestamp | Thời điểm request |
| Client IP | Địa chỉ IP gửi request |
| Method | GET, HEAD hoặc phương thức khác |
| URL/path | Tài nguyên được yêu cầu |
| Status code | Phản hồi máy chủ |
| User-agent | Chuỗi nhận diện client |
| Response size | Kích thước phản hồi |
| Response time | Thời gian xử lý nếu log có |
| Referer | Nguồn giới thiệu nếu được gửi |

Không phải log nào cũng có đủ trường. Cần phối hợp với đội hạ tầng để xác định định dạng và múi giờ.

### Không tin user-agent đơn lẻ

Một request có thể tự khai user-agent là Googlebot nhưng thực tế không phải bot của Google. Nếu cần xác minh bot, dùng phương pháp xác thực được nhà cung cấp công bố, chẳng hạn kiểm tra IP theo hướng dẫn chính thức và đối chiếu DNS ngược/tra cứu xuôi khi áp dụng.

Không chặn bot chỉ dựa vào tên user-agent hoặc một IP không rõ nguồn. Cũng không cho phép mọi request tự nhận là crawler truy cập không giới hạn.

### Phân tích log theo URL và nhóm trạng thái

Có thể nhóm request theo:
- URL quan trọng.
- Thư mục.
- Loại trang.
- User-agent.
- Mã trạng thái.
- Thời gian phản hồi.
- Pattern tham số.
- Tần suất truy cập theo ngày hoặc giờ.

Ví dụ:
- Googlebot liên tục yêu cầu URL tham số nhưng ít truy cập URL sản phẩm chuẩn: xem liên kết lọc và canonical.
- Nhiều request tới trang quan trọng trả 503: ưu tiên xử lý hạ tầng.
- Bot không truy cập URL mới: kiểm tra nguồn discovery, liên kết và sitemap.
- Bot truy cập URL nhưng nhận 403: kiểm tra WAF, quyền và cấu hình máy chủ.

### Log không cho biết toàn bộ quá trình indexing

Log có thể xác nhận request và phản hồi ở máy chủ. Nó không chứng minh trang đã được lập chỉ mục, canonical nào được chọn hoặc trang có xếp hạng. Cần kết hợp công cụ tìm kiếm và dữ liệu khác.

## 14. Dùng công cụ kiểm tra crawl và báo cáo Search Console

Một quy trình audit tốt kết hợp crawler của bên thứ ba, công cụ kiểm tra URL của công cụ tìm kiếm và dữ liệu máy chủ.

### Crawl website bằng công cụ SEO

Cấu hình trước khi chạy:
- User-agent phù hợp với mục đích kiểm tra.
- Điểm bắt đầu là trang chủ hoặc URL danh mục quan trọng.
- Cho phép hoặc tắt JavaScript rendering theo mục tiêu so sánh.
- Thiết lập tốc độ crawl an toàn.
- Ghi nhận robots.txt và canonical.
- Chọn phạm vi host và thư mục.
- Xác định có crawl sitemap hay không.

Kết quả thường cho biết URL được khám phá, mã phản hồi, title, robots, canonical, liên kết vào/ra, độ sâu và một số dữ liệu nội dung.

### URL Inspection trong Google Search Console

Công cụ kiểm tra URL có thể cung cấp thông tin về trạng thái URL trong hệ thống Google, bao gồm dữ liệu lập chỉ mục và một số thông tin về lần crawl được ghi nhận. Khi cần, có thể dùng kiểm tra trực tiếp (live test) để xem Google có thể truy cập và xử lý trang tại thời điểm kiểm tra hay không.

Cần phân biệt:
- Dữ liệu đã được Google xử lý trước đó.
- Kết quả live test tại thời điểm hiện tại.
- Yêu cầu lập chỉ mục sau khi sửa.

Live test thành công không bảo đảm URL sẽ được lập chỉ mục. Gửi yêu cầu lập chỉ mục không bảo đảm có kết quả tức thời.

### Báo cáo crawl stats

Với tài sản phù hợp, báo cáo Crawl Stats trong Search Console có thể giúp quan sát request crawl, kích thước tải, thời gian phản hồi và phân loại phản hồi theo thời gian. Dùng báo cáo để nhận diện xu hướng hoặc vấn đề hạ tầng; không diễn giải từng dao động nhỏ như thay đổi thuật toán.

### Đối chiếu các nguồn dữ liệu

| Nguồn | Trả lời câu hỏi |
|---|---|
| Crawler audit | Công cụ có khám phá và truy cập URL từ điểm bắt đầu không? |
| Sitemap | Website đang khai báo URL nào cần được biết tới? |
| Search Console | Google ghi nhận URL và trạng thái indexing ra sao? |
| Server log | Bot thực tế gửi request nào và nhận mã gì? |
| Trình duyệt/render test | Người dùng và môi trường render nhìn thấy nội dung gì? |
| Analytics | Người dùng có truy cập và tương tác với trang không? |

Không nguồn đơn lẻ nào giải thích toàn bộ quá trình. Cần đối chiếu theo thời điểm và phạm vi tương ứng.

## 15. Chẩn đoán các tình huống crawler không truy cập được URL

Khi một URL không được crawl hoặc không xuất hiện trong chỉ mục, hãy xác định giai đoạn và kiểm tra bằng chứng theo thứ tự.

### URL không được phát hiện

Kiểm tra:
- Có liên kết nội bộ từ trang đã biết không?
- Sitemap có chứa URL chuẩn không?
- Sitemap có được khai báo hoặc gửi tới công cụ phù hợp không?
- Liên kết có href trong HTML không?
- URL có chỉ xuất hiện sau tương tác JavaScript không?
- Có đường dẫn từ trang chủ đề hoặc danh mục không?
- Có trang nguồn nào đang bị noindex hoặc chặn crawl khiến đường khám phá bị hạn chế không?

Hướng xử lý: bổ sung đường dẫn nội bộ có ý nghĩa, sửa liên kết và cập nhật sitemap.

### URL được phát hiện nhưng chưa crawl

Kiểm tra:
- Máy chủ có ổn định không?
- URL có quá nhiều biến thể không?
- Trang có giá trị và cập nhật không?
- Có nhiều URL ưu tiên thấp cạnh tranh tài nguyên crawl không?
- Có dấu hiệu crawler giảm request do lỗi hoặc giới hạn không?
- Sitemap và internal links có nhất quán không?

Không thể biết chính xác lý do ưu tiên crawl của hệ thống chỉ từ một URL. Cần tìm pattern trên nhóm URL và bằng chứng máy chủ.

### URL crawl nhưng không được lập chỉ mục

Kiểm tra:
- URL có noindex không?
- Robots.txt có chặn crawler đọc nội dung không?
- Canonical được khai báo và canonical Google chọn có khác nhau không?
- Nội dung có trùng lặp hoặc quá ít giá trị không?
- URL có redirect hoặc soft 404 không?
- Trang có trả nội dung đúng trong HTML/render không?
- Trang có phù hợp để lập chỉ mục hay chỉ là URL chức năng?

Hướng xử lý: sửa nguyên nhân cụ thể, không chỉ gửi yêu cầu index lại.

### URL crawl nhưng nội dung không đầy đủ

Kiểm tra:
- HTML ban đầu có nội dung chính không?
- JavaScript có lỗi không?
- API có trả dữ liệu không?
- Tài nguyên cần thiết có bị chặn không?
- Nội dung có phụ thuộc cookie hoặc đăng nhập không?
- Nội dung có xuất hiện sau thao tác người dùng không?
- Có khác biệt giữa mobile và desktop không?

Hướng xử lý: cung cấp nội dung và liên kết quan trọng theo cách ổn định, kiểm tra render và sửa lỗi tài nguyên.

### URL trả lỗi máy chủ

Kiểm tra:
- Tỷ lệ 5xx theo thời gian.
- Log ứng dụng và database.
- CDN, WAF, firewall và rate limit.
- Lỗi theo user-agent hoặc vùng IP.
- Thời điểm bot truy cập so với tải máy chủ.
- Endpoint hoặc template gây lỗi.

Hướng xử lý: khôi phục khả năng phản hồi, kiểm tra bot hợp lệ và theo dõi sau sửa.

### Ma trận chẩn đoán nhanh

| Triệu chứng | Bằng chứng cần xem | Nhóm nguyên nhân |
|---|---|---|
| Không thấy URL trong crawl audit | Sitemap, link graph, điểm bắt đầu | Discovery và cấu trúc |
| URL có trong sitemap nhưng chưa được crawl | Log, robots, phản hồi máy chủ | Lịch crawl, truy cập hoặc ưu tiên |
| Crawl thành công nhưng không index | URL Inspection, noindex, canonical, nội dung | Indexability và chất lượng |
| Trang trắng trong render | HTML ban đầu, JS, API, tài nguyên | Rendering |
| 403 với bot | Log, WAF, user-agent/IP | Quyền truy cập và bảo vệ |
| 429 hoặc 5xx tăng | Log, tải máy chủ, rate limit | Capacity và hạ tầng |
| Crawl rất nhiều URL tham số | URL patterns, internal links, log | Crawl trap và URL explosion |
| URL cũ được crawl liên tục | Redirect, internal links, sitemap | Di chuyển URL chưa hoàn tất |

## 16. Ví dụ thực hành: audit crawler cho website thương mại điện tử

Giả sử một website bán máy lọc không khí có:
- Trang danh mục /may-loc-khong-khi/.
- Trang sản phẩm /san-pham/x200/.
- Trang phụ kiện /phu-kien/mang-loc-x200/.
- Trang lọc theo giá và thương hiệu.
- Các bài hướng dẫn sử dụng và bảo trì.

Search Console cho thấy một số trang sản phẩm quan trọng chưa được lập chỉ mục; server log cho thấy bot truy cập rất nhiều URL tham số.

### Quan sát ban đầu

- Sitemap có URL sản phẩm chuẩn.
- Trang danh mục có bộ lọc giá, thương hiệu và công suất.
- Mỗi tổ hợp lọc sinh URL khác nhau.
- Một số liên kết sản phẩm được tạo bằng JavaScript sau khi người dùng thao tác.
- Một vài URL lọc trả 200 nhưng không có sản phẩm.
- Một số URL sản phẩm có canonical về phiên bản khác.

### Cách chẩn đoán

**1. Kiểm tra discovery**

Xác nhận URL sản phẩm có liên kết href từ danh mục hoặc trang thương hiệu không. Nếu chỉ được tạo sau thao tác lọc, bổ sung đường dẫn crawlable từ danh mục phù hợp.

**2. Kiểm tra URL biến thể**

Nhóm URL tham số theo loại bộ lọc. Xác định những landing page có nhu cầu tìm kiếm riêng và các tổ hợp không cần lập chỉ mục.

**3. Kiểm tra phản hồi**

Các URL lọc không có sản phẩm cần trả nội dung/trạng thái phù hợp, tránh tạo trang trống trả 200.

**4. Kiểm tra canonical**

Đối chiếu canonical của sản phẩm với URL chuẩn trong sitemap và internal links. Nếu canonical trỏ nhầm phiên bản, sửa template hoặc dữ liệu sản phẩm.

**5. Kiểm tra rendering**

So sánh HTML ban đầu với DOM sau render để xác định tên sản phẩm và liên kết có sẵn cho crawler hay không.

**6. Kiểm tra log**

Theo dõi bot có dành phần lớn request cho URL lọc không và những URL sản phẩm quan trọng có nhận request thành công không.

### Kế hoạch khắc phục

- Bổ sung liên kết HTML từ danh mục và trang thương hiệu tới sản phẩm quan trọng.
- Chuẩn hóa canonical và cập nhật internal links.
- Chỉ giữ URL lọc có giá trị tìm kiếm và nội dung đủ khác biệt.
- Kiểm soát các tổ hợp lọc còn lại.
- Sửa URL trống trả 200 không phù hợp.
- Kiểm tra rendering và API.
- Cập nhật sitemap với URL chuẩn, thành công.
- Theo dõi log và Search Console sau triển khai.

Không nên chặn toàn bộ URL có tham số trước khi hiểu tham số nào tạo trang có giá trị và cơ chế nào đang dùng. Quyết định phải phù hợp kiến trúc website và nhu cầu người dùng.

## 17. Quy trình audit crawler theo từng bước

Có thể dùng quy trình dưới đây khi kiểm tra một nhóm URL quan trọng hoặc khi website có dấu hiệu crawl bất thường.

**Bước 1: Xác định phạm vi**

Chọn host, thư mục, loại trang và danh sách URL trọng yếu. Ghi mục tiêu: tìm URL chưa được khám phá, kiểm tra phản hồi hay điều tra vấn đề index.

**Bước 2: Thu thập nguồn URL**

Lấy URL từ sitemap, crawl nội bộ, CMS, Search Console, analytics và danh sách URL do đội sản phẩm cung cấp trong phạm vi được phép.

**Bước 3: Chuẩn hóa URL**

Chuẩn hóa giao thức, host, dấu gạch cuối, chữ hoa/thường và tham số theo quy tắc của website. Giữ lại những tham số có ý nghĩa.

**Bước 4: Crawl website**

Chọn cấu hình crawler, user-agent, tốc độ và chế độ render. Lưu thời điểm và cấu hình để có thể so sánh lần sau.

**Bước 5: Đối chiếu URL**

So sánh URL có trong nguồn nhưng không xuất hiện trong crawl. Đánh dấu ứng viên cần kiểm tra, chưa kết luận ngay là orphan.

**Bước 6: Kiểm tra truy cập**

Đọc mã HTTP, redirect, robots, canonical, header, nội dung và tài nguyên. Xác minh bot có bị WAF hoặc xác thực chặn không.

**Bước 7: Kiểm tra rendering**

So sánh HTML ban đầu, DOM sau render và giao diện. Xác định nội dung hoặc liên kết quan trọng có phụ thuộc JavaScript không.

**Bước 8: Đọc log và dữ liệu Search Console**

Xác minh request thực tế, phản hồi, tần suất và trạng thái URL. Đối chiếu theo cùng khoảng thời gian.

**Bước 9: Phân loại nguyên nhân**

Tách vấn đề discovery, access, rendering, indexability, crawl trap và capacity. Một URL có thể gặp nhiều vấn đề đồng thời.

**Bước 10: Ưu tiên sửa**

Ưu tiên URL có giá trị kinh doanh, nhu cầu tìm kiếm và mức độ ảnh hưởng cao. Sửa nguồn gốc trong template hoặc kiến trúc nếu lỗi lặp trên nhiều URL.

**Bước 11: Kiểm tra lại**

Crawl lại nhóm URL sau thay đổi, kiểm tra log, phản hồi và live test phù hợp.

**Bước 12: Theo dõi**

Ghi nhận thay đổi theo thời gian; chờ hệ thống tìm kiếm xử lý và đánh giá bằng dữ liệu phù hợp. Không coi việc crawl lại là bảo đảm index hoặc thứ hạng.

## 18. Những sai lầm thường gặp khi phân tích crawler

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Đồng nhất crawl với index | Chẩn đoán sai nguyên nhân | Theo dõi riêng discovery, crawl, render và index |
| Nghĩ sitemap bảo đảm index | Bỏ qua chất lượng và trạng thái URL | Dùng sitemap như nguồn khám phá |
| Coi robots.txt là noindex | URL có thể vẫn xuất hiện trong chỉ mục | Hiểu đúng vai trò robots và meta robots |
| Chặn URL riêng tư bằng robots | Dữ liệu vẫn có thể truy cập trực tiếp | Dùng xác thực và kiểm soát máy chủ |
| Dựa vào user-agent để tin bot | Bot giả có thể vượt hạn chế | Xác minh crawler theo hướng dẫn chính thức |
| Dùng công cụ crawl bên thứ ba làm bằng chứng duy nhất | Khả năng crawler khác nhau | Đối chiếu Search Console và server log |
| Chỉ kiểm tra HTML sau render | Bỏ qua nội dung hoặc liên kết ban đầu | So sánh HTML, DOM và giao diện |
| Dùng JavaScript click thay cho liên kết | URL khó được khám phá | Dùng thẻ a có href |
| Chặn mọi URL tham số | Có thể chặn landing page hữu ích | Phân loại từng loại tham số |
| Chỉ nhìn mã 200 | Có thể bỏ sót soft 404 | Kiểm tra nội dung phản hồi |
| Gửi yêu cầu index liên tục | Không sửa nguyên nhân gốc | Kiểm tra crawl, canonical, noindex và nội dung |
| Tối ưu crawl budget cho website nhỏ không có vấn đề | Lãng phí nguồn lực | Ưu tiên cấu trúc và nội dung |
| Bỏ qua log máy chủ | Không biết bot thực sự truy cập gì | Đối chiếu log với crawl và GSC |
| Chỉ xem một lần crawl | Bỏ qua biến động theo thời gian | Lưu lịch sử và so sánh theo nhóm URL |

## 19. Checklist kiểm tra khả năng khám phá và truy cập URL

- [ ] Phạm vi host, thư mục và nhóm URL cần audit đã được xác định.
- [ ] Đã ghi rõ crawler, user-agent, tốc độ và cấu hình render.
- [ ] URL quan trọng có liên kết nội bộ với href hợp lệ.
- [ ] Menu, breadcrumb, hub và danh mục dẫn tới trang cần khám phá.
- [ ] URL chuẩn được khai báo trong sitemap.
- [ ] Sitemap không chứa URL lỗi, redirect hoặc noindex ngoài dự kiến.
- [ ] Robots.txt được kiểm tra theo đúng user-agent.
- [ ] Robots.txt không được dùng làm biện pháp bảo mật.
- [ ] Meta robots và X-Robots-Tag phù hợp mục tiêu index.
- [ ] Canonical, redirect, sitemap và internal links nhất quán.
- [ ] URL trả mã HTTP phù hợp với nội dung.
- [ ] Không có redirect chain, loop hoặc soft 404 ngoài dự kiến.
- [ ] Trang quan trọng có nội dung trong HTML hoặc được render ổn định.
- [ ] JavaScript, API, CSS và tài nguyên cần thiết không bị lỗi.
- [ ] Liên kết điều hướng không phụ thuộc hoàn toàn vào thao tác click.
- [ ] Bộ lọc, lịch, tìm kiếm nội bộ và session không tạo URL vô hạn.
- [ ] Máy chủ không thường xuyên trả 429 hoặc 5xx cho crawler hợp lệ.
- [ ] Bot quan trọng được xác minh khi cần.
- [ ] Server log được đối chiếu với báo cáo crawl và Search Console.
- [ ] Đã phân biệt URL chưa crawl với URL crawl nhưng chưa index.
- [ ] Đã ghi nguyên nhân, hành động, người phụ trách và ngày kiểm tra lại.

## Kết luận

Crawler khám phá URL thông qua các nguồn như liên kết nội bộ, sitemap và liên kết bên ngoài; sau đó lên lịch truy cập, gửi request, nhận phản hồi và phân tích nội dung. JavaScript, mã HTTP, robots.txt, canonical, cấu trúc URL và khả năng máy chủ đều có thể ảnh hưởng tới việc URL được khám phá và truy cập như thế nào. Crawl thành công vẫn chưa đồng nghĩa với lập chỉ mục hoặc có thứ hạng.

Khi audit, hãy tách riêng discovery, access, rendering và indexing. Đối chiếu crawl nội bộ, sitemap, Search Console, server log và kiểm tra trình duyệt để tìm đúng giai đoạn gặp vấn đề. Ưu tiên sửa nguyên nhân trong liên kết, URL, robots, phản hồi máy chủ hoặc cách render; sau đó crawl và kiểm tra lại. Một quy trình tốt giúp crawler tiếp cận những URL có giá trị một cách ổn định, đồng thời giúp người dùng đi tới nội dung đúng qua cấu trúc website rõ ràng.
