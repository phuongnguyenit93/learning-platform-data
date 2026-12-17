# Phân biệt khả năng crawl với quyền được lập chỉ mục

Một URL có thể truy cập được bằng trình duyệt nhưng vẫn không xuất hiện trên Google. Có nhiều nguyên nhân: crawler không phát hiện được URL, máy chủ từ chối yêu cầu, robots.txt chặn truy cập, trang khai báo không cho lập chỉ mục, canonical trỏ sang URL khác hoặc công cụ tìm kiếm quyết định không đưa trang vào chỉ mục. Những tình huống này liên quan đến hai khái niệm thường bị nhầm lẫn: khả năng thu thập dữ liệu (*crawlability*) và khả năng được lập chỉ mục (*indexability*).

**Crawlability** mô tả khả năng crawler phát hiện và truy cập tài nguyên để lấy nội dung. **Indexability** mô tả việc trang có đủ điều kiện kỹ thuật và tín hiệu phù hợp để được xem xét đưa vào chỉ mục. Hai khái niệm liên quan nhưng không đồng nghĩa: crawler có thể truy cập một trang mà trang đó không được phép lập chỉ mục; ngược lại, một trang được thiết kế để lập chỉ mục nhưng crawler không thể truy cập thì cũng không thể xử lý nội dung theo cách thông thường.

Hiểu đúng sự khác biệt giúp chẩn đoán lỗi SEO theo đúng tầng. Nếu URL chưa được crawl, cần kiểm tra khả năng phát hiện và truy cập. Nếu URL đã được crawl nhưng chưa được index, cần kiểm tra chỉ thị robots, canonical, chất lượng và tính độc đáo của nội dung, trạng thái phản hồi và quyết định lập chỉ mục của công cụ tìm kiếm.

## 1. Phân biệt crawlability và indexability

| Khái niệm | Câu hỏi chính | Những yếu tố thường ảnh hưởng |
|---|---|---|
| Crawlability | Crawler có phát hiện và lấy được URL/tài nguyên không? | Liên kết, sitemap, robots.txt, DNS, máy chủ, firewall, mã phản hồi, JavaScript và tài nguyên cần thiết |
| Indexability | Sau khi truy cập, trang có được phép và có khả năng được chọn vào chỉ mục không? | Meta robots, X-Robots-Tag, canonical, nội dung trùng lặp, chất lượng, trạng thái trang và tín hiệu khác |
| Index status | Công cụ tìm kiếm hiện ghi nhận URL như thế nào? | Kết quả xử lý và quyết định của công cụ tìm kiếm tại thời điểm kiểm tra |

Có thể hiểu theo ba câu hỏi liên tiếp:

1. Công cụ tìm kiếm có biết URL tồn tại không?
2. Crawler có thể truy cập và xử lý trang không?
3. Trang có được phép và được chọn để lập chỉ mục không?

Một URL chỉ vượt qua câu hỏi thứ hai chưa chắc vượt qua câu hỏi thứ ba. Việc crawler tải được HTML không có nghĩa trang chắc chắn xuất hiện trong kết quả tìm kiếm.

### Crawlability không phải là quyền lập chỉ mục

Robots.txt chủ yếu quy định crawler được phép yêu cầu những đường dẫn nào. Tệp này không phải cơ chế bảo đảm loại URL khỏi chỉ mục. Nếu URL bị chặn crawl nhưng được phát hiện từ liên kết bên ngoài hoặc nguồn khác, công cụ tìm kiếm vẫn có thể biết URL tồn tại và trong một số trường hợp hiển thị URL mà không có nội dung mô tả đầy đủ.

Muốn ngăn một trang được lập chỉ mục, crawler cần có khả năng truy cập trang để đọc chỉ thị **noindex** trong meta robots hoặc HTTP header **X-Robots-Tag**. Nếu robots.txt đồng thời chặn URL, crawler có thể không đọc được chỉ thị **noindex** đó.

### Indexability không phải là cam kết được index

Một trang có thể:

- Cho phép crawl.
- Không có chỉ thị **noindex**.
- Trả về HTTP 200.
- Có canonical tự tham chiếu.
- Có nội dung hiển thị được.

Nhưng công cụ tìm kiếm vẫn có thể không lập chỉ mục trang. Công cụ tìm kiếm lựa chọn URL dựa trên nhiều tín hiệu, gồm chất lượng, tính độc đáo, mức độ hữu ích, cấu trúc website, canonicalization và nhu cầu của hệ thống. Không có một thẻ HTML hoặc cấu hình đơn lẻ nào bảo đảm mọi trang sẽ được index.

## 2. Luồng từ phát hiện URL đến lập chỉ mục

Để chẩn đoán chính xác, cần hiểu các giai đoạn thường gặp trong quy trình xử lý của công cụ tìm kiếm:

1. **Phát hiện (*discovery*):** Công cụ tìm kiếm tìm thấy URL qua liên kết nội bộ, sitemap, liên kết bên ngoài hoặc nguồn khác.
2. **Lập lịch crawl:** Crawler quyết định khi nào và có nên truy cập URL hay không.
3. **Thu thập dữ liệu (*crawling*):** Crawler gửi yêu cầu đến máy chủ và lấy phản hồi.
4. **Render và xử lý (*rendering/processing*):** Hệ thống xử lý HTML, tài nguyên và JavaScript khi cần.
5. **Đánh giá chỉ mục (*indexing*):** Công cụ phân tích nội dung, chỉ thị robots, canonical, trùng lặp và các tín hiệu liên quan.
6. **Lưu và phục vụ kết quả:** URL được chọn có thể được sử dụng để trả lời truy vấn phù hợp.

**Luồng khái quát:**

~~~mermaid
flowchart TD
    A[URL được phát hiện] --> B{Crawler có thể truy cập?}
    B -- Không --> C[Kiểm tra robots, DNS, máy chủ, firewall, link]
    B -- Có --> D[Thu thập phản hồi]
    D --> E{Trang có thể được xử lý?}
    E -- Không --> F[Kiểm tra HTTP, tài nguyên và render]
    E -- Có --> G[Đọc robots, canonical và nội dung]
    G --> H{Có chỉ thị không index?}
    H -- Có --> I[Không đưa nội dung vào chỉ mục theo chỉ thị]
    H -- Không --> J[Đánh giá chất lượng, trùng lặp và tín hiệu]
    J --> K{Được chọn lập chỉ mục?}
    K -- Không --> L[URL chưa được index hoặc chọn URL khác]
    K -- Có --> M[Đưa URL được chọn vào chỉ mục]
~~~

Đây là mô hình khái quát để phân tích. Quy trình nội bộ của từng công cụ tìm kiếm có thể phức tạp hơn và không phải mọi URL đều đi qua các bước theo một lịch trình giống nhau.

### Phân biệt discovered, crawled và indexed

- **Discovered, currently not indexed:** URL đã được biết đến nhưng chưa được crawl hoặc chưa được đưa vào chỉ mục. Có thể cần thời gian, ưu tiên crawl hoặc tín hiệu khám phá tốt hơn.
- **Crawled, currently not indexed:** Crawler đã truy cập nhưng URL chưa được chọn lập chỉ mục tại thời điểm báo cáo. Cần xem nội dung, canonical, trùng lặp và chất lượng.
- **Indexed:** URL được ghi nhận trong chỉ mục, nhưng vẫn có thể không xếp hạng hoặc không hiển thị cho truy vấn cụ thể.

Tên trạng thái và cách nhóm báo cáo có thể thay đổi theo công cụ. Khi đọc báo cáo, hãy kiểm tra mô tả trạng thái hiện hành thay vì chỉ dựa vào tên.

## 3. Những điều kiện ảnh hưởng đến khả năng crawl

Crawler cần biết URL, có quyền truy cập theo quy tắc robots và nhận được phản hồi mà nó có thể xử lý. Một trang có thể bị cản trở ở bất kỳ bước nào.

### Khả năng phát hiện URL

Crawler thường khám phá URL qua:

- Liên kết HTML từ trang khác.
- XML sitemap.
- Liên kết từ website bên ngoài.
- URL đã biết từ lần crawl trước.
- Các nguồn khám phá khác của công cụ tìm kiếm.

Liên kết nội bộ có href thực giúp crawler và người dùng hiểu đích đến. Một nút chỉ gọi JavaScript mà không tạo URL điều hướng rõ ràng có thể khó được khám phá hơn. Sitemap hỗ trợ khai báo URL nhưng không thay thế cấu trúc liên kết nội bộ.

### robots.txt

Robots.txt là tệp văn bản ở thư mục gốc của host, ví dụ https://example.com/robots.txt, dùng để hướng dẫn crawler về những đường dẫn được hoặc không được phép truy cập theo nhóm user-agent.

Ví dụ:

~~~text
User-agent: *
Disallow: /admin/
Disallow: /cart/
Allow: /

Sitemap: https://example.com/sitemap.xml
~~~

Ví dụ trên chỉ minh họa cú pháp. Quy tắc thực tế phải được kiểm tra theo cấu trúc website và crawler mục tiêu. Robots.txt không phải cơ chế bảo mật; nội dung bị chặn vẫn có thể bị người khác truy cập nếu không có xác thực hoặc kiểm soát quyền.

Những lỗi thường gặp:

- Đặt nhầm **Disallow: /** làm chặn toàn bộ website.
- Chặn thư mục chứa trang cần crawl.
- Chặn CSS hoặc JavaScript cần thiết để render nội dung.
- Dùng sai user-agent hoặc cú pháp.
- Tạo robots.txt trên sai host hoặc giao thức.
- Chặn URL cần đọc **noindex**.

Robots.txt điều khiển quyền crawl theo quy tắc của crawler, không trực tiếp bảo đảm trang bị loại khỏi chỉ mục.

### Mã phản hồi HTTP và tình trạng máy chủ

| Phản hồi | Ý nghĩa thường gặp | Tác động cần kiểm tra |
|---|---|---|
| 200 | Yêu cầu thành công | Kiểm tra nội dung có thực sự tồn tại và không phải soft 404 |
| 301/308 | Chuyển hướng vĩnh viễn | Kiểm tra đích cuối và tránh chuỗi redirect |
| 302/307 | Chuyển hướng tạm thời | Xác minh tính chủ đích và thời gian tồn tại |
| 404 | Không tìm thấy tài nguyên | Kiểm tra link nội bộ, sitemap và URL đã bị xóa |
| 410 | Tài nguyên không còn tồn tại | Xác nhận việc loại bỏ là có chủ đích |
| 401/403 | Yêu cầu xác thực hoặc bị từ chối | Kiểm tra quyền truy cập và firewall |
| 429 | Quá nhiều yêu cầu | Kiểm tra rate limit và phản hồi với crawler |
| 5xx | Lỗi máy chủ | Kiểm tra độ ổn định, timeout, ứng dụng và hạ tầng |

Một trang trả về 200 nhưng nội dung báo “không tìm thấy sản phẩm” có thể bị nhận diện là soft 404. Do đó, chỉ nhìn mã HTTP chưa đủ; cần kiểm tra cả nội dung và trạng thái thực tế.

### DNS, CDN, firewall và chống bot

Crawler cần phân giải tên miền và kết nối đến máy chủ. Những thành phần như DNS, CDN, WAF, firewall, hệ thống chống bot và giới hạn tốc độ có thể vô tình chặn crawler hợp lệ.

Kiểm tra:

- DNS có phân giải ổn định không?
- TLS/SSL có lỗi chứng chỉ hoặc cấu hình không?
- CDN có trả về trang thử thách hoặc CAPTCHA cho crawler không?
- WAF có chặn theo user-agent, IP hoặc hành vi không?
- Rate limit có gây phản hồi 429 không?
- Máy chủ có timeout hoặc lỗi 5xx theo thời điểm không?
- Có yêu cầu đăng nhập hoặc cookie bắt buộc để xem nội dung chính không?

Không nên cho phép mọi bot giả danh Googlebot chỉ dựa trên chuỗi user-agent. Khi cần xác minh crawler, dùng quy trình xác thực IP hoặc reverse/forward DNS theo tài liệu chính thức của công cụ.

## 4. Những điều kiện ảnh hưởng đến indexability

Sau khi crawler truy cập được trang, công cụ tìm kiếm cần xử lý nội dung và đánh giá xem URL nào phù hợp để lưu trong chỉ mục.

### Meta robots

Thẻ meta robots có thể chỉ định cách crawler xử lý trang:

~~~html
<meta name="robots" content="noindex, follow">
~~~

**noindex** yêu cầu công cụ tìm kiếm không đưa trang vào chỉ mục. **follow** mô tả cách xử lý liên kết trên trang theo chỉ thị tương ứng, nhưng không nên dựa vào thẻ này như một cách bảo đảm mọi liên kết sẽ được crawl trong mọi hoàn cảnh.

Nếu không có chỉ thị hạn chế, trang thường được xử lý theo hành vi mặc định của crawler. Không cần thêm **index, follow** vào mọi trang chỉ để “bật SEO”; các giá trị mặc định thường đã cho phép.

### X-Robots-Tag

Với tài nguyên không phải HTML như PDF hoặc ảnh, có thể gửi chỉ thị robots qua HTTP header:

~~~http
X-Robots-Tag: noindex
~~~

Header cũng có thể áp dụng cho HTML. Khi chẩn đoán, kiểm tra cả HTML meta robots lẫn HTTP response headers, vì một trong hai nơi có thể đang đặt chỉ thị.

### Canonical

Canonical giúp chỉ ra URL đại diện ưu tiên trong nhóm trang trùng hoặc gần giống:

~~~html
<link rel="canonical" href="https://example.com/huong-dan/">
~~~

Canonical là tín hiệu, không phải lệnh tuyệt đối buộc công cụ tìm kiếm chọn URL đó. Google có thể chọn canonical khác nếu các tín hiệu không nhất quán hoặc URL khác phù hợp hơn.

Kiểm tra:

- Canonical có trỏ đến URL đúng và có thể truy cập không?
- URL canonical có trả về 200 và không có **noindex** ngoài chủ đích không?
- Các biến thể tham số có canonical nhất quán không?
- Sitemap và internal links có ưu tiên URL canonical không?
- Có xung đột giữa canonical, redirect và hreflang không?

Nếu một trang cần được index riêng nhưng canonical trỏ sang trang khác, công cụ tìm kiếm có thể chọn URL đích làm đại diện. Đó là vấn đề canonicalization, không đơn thuần là lỗi crawl.

### Nội dung trùng lặp hoặc gần giống

Nhiều URL có nội dung giống nhau có thể khiến công cụ tìm kiếm chọn một URL đại diện thay vì lập chỉ mục tất cả. Đây không đồng nghĩa website tự động bị phạt vì duplicate content.

Các nguồn trùng lặp phổ biến:

- Tham số tracking hoặc bộ lọc tạo URL khác nhau.
- Phiên bản HTTP/HTTPS hoặc www/non-www.
- Trang in hoặc phiên bản có định dạng khác.
- Trang danh mục và tag có nội dung gần giống.
- Biến thể sản phẩm chỉ khác thuộc tính nhỏ.
- Nội dung được syndicate hoặc sao chép trên nhiều URL.

Hãy xác định những URL có nhiệm vụ khác nhau và những URL chỉ là biến thể kỹ thuật. Chọn canonical, redirect hoặc cấu trúc nội dung phù hợp theo mục tiêu; không dùng **noindex** cho mọi trang trùng lặp một cách máy móc.

### Chất lượng và giá trị nội dung

Trang có thể được crawl và cho phép index nhưng vẫn không được chọn lập chỉ mục. Các nguyên nhân có thể gồm:

- Nội dung quá mỏng hoặc không giải quyết nhu cầu riêng.
- Nội dung gần giống nhiều trang khác mà không có giá trị bổ sung.
- Trang chỉ chứa bộ lọc hoặc danh sách tự động không hữu ích.
- Nội dung chính không truy cập được khi render.
- Trang là soft 404 hoặc không còn nội dung thực.
- URL không phải phiên bản đại diện trong nhóm canonical.
- Công cụ tìm kiếm chưa thấy đủ lý do để lưu trang riêng trong chỉ mục.

Không có một ngưỡng số từ phổ quát quyết định trang có được index hay không. Đánh giá theo mục đích, mức hữu ích, tính chính xác, sự khác biệt và khả năng hoàn thành nhiệm vụ.

## 5. So sánh các tình huống thường gặp

| Tình huống | Crawlability | Indexability | Hướng xử lý |
|---|---|---|---|
| Trang 200, cho phép crawl, không noindex, canonical phù hợp | Có thể crawl | Có thể được xem xét index | Kiểm tra chất lượng và trạng thái thực tế |
| Trang bị Disallow trong robots.txt | Bị hạn chế crawl | Không thể đánh giá chỉ từ robots; URL vẫn có thể được biết đến | Nếu cần index, mở crawl; nếu cần noindex, cho crawler đọc chỉ thị |
| Trang 200 và có noindex | Có thể crawl | Không được index theo chỉ thị khi crawler đọc được | Giữ noindex nếu trang không nên xuất hiện |
| Trang 200 canonical sang URL khác | Có thể crawl | URL hiện tại có thể không được chọn làm canonical | Kiểm tra URL đích và tính nhất quán tín hiệu |
| Trang trả về 404 | Crawler có thể truy cập và nhận phản hồi | Không phải trang nội dung hợp lệ để index | Sửa link hoặc xác nhận xóa |
| Trang trả về 5xx | Crawl bị gián đoạn hoặc thất bại | Không thể xử lý ổn định | Sửa lỗi máy chủ |
| Trang 200 nhưng nội dung rỗng sau render | Có thể tải HTML nhưng xử lý nội dung thất bại | Khả năng index thấp hoặc không như mong muốn | Kiểm tra render và nội dung chính |
| Trang có nội dung tốt nhưng chưa có liên kết nội bộ | Khó được phát hiện hơn | Có thể chưa được crawl/index | Thêm liên kết có ngữ cảnh và sitemap phù hợp |
| Trang bị chặn robots nhưng có backlink ngoài | Crawler không lấy được nội dung | URL có thể được biết đến mà không có snippet đầy đủ | Điều chỉnh robots theo mục tiêu và dùng biện pháp phù hợp |

## 6. Robots.txt và noindex: tránh cấu hình mâu thuẫn

Đây là một trong những nhầm lẫn quan trọng nhất khi quản trị crawl và index.

### Khi muốn trang không được lập chỉ mục nhưng crawler vẫn có thể đọc

Để crawler truy cập URL và đọc **noindex**:

- Không chặn URL bằng robots.txt.
- Đặt meta robots **noindex** trong HTML hoặc **X-Robots-Tag: noindex** trong HTTP header.
- Kiểm tra phản hồi thực tế của URL.
- Chờ crawler truy cập lại và xử lý chỉ thị.

### Khi vừa chặn robots vừa đặt noindex

Nếu robots.txt chặn URL, crawler không thể tải nội dung để đọc thẻ **noindex**. Do đó, không nên dùng đồng thời hai cách này với kỳ vọng rằng công cụ tìm kiếm sẽ đọc được noindex.

Nếu URL đã từng được index, chặn crawl có thể khiến công cụ tìm kiếm không nhìn thấy chỉ thị loại bỏ. URL có thể tiếp tục được biết đến qua tín hiệu bên ngoài hoặc dữ liệu cũ.

### Khi cần giữ trang truy cập cho người dùng nhưng không muốn index

Ví dụ trang kết quả tìm kiếm nội bộ, trang tài khoản hoặc trang quy trình:

- Giữ quyền truy cập của người dùng theo thiết kế.
- Cho crawler truy cập nếu cần đọc **noindex**.
- Đặt **noindex** phù hợp.
- Không đưa URL không cần index vào sitemap.
- Tránh tạo liên kết điều hướng rộng đến các URL tham số không có giá trị.

Trang có thông tin riêng tư cần được bảo vệ bằng xác thực và phân quyền. **noindex** không phải biện pháp bảo mật và không ngăn người khác truy cập URL.

## 7. JavaScript rendering và khả năng xử lý nội dung

Website sử dụng JavaScript có thể tải khung HTML ban đầu rồi mới hiển thị nội dung chính sau khi chạy script. Nếu nội dung và liên kết quan trọng chỉ xuất hiện sau một tương tác hoặc API không ổn định, crawler có thể không xử lý được như mong đợi.

### Những vấn đề cần kiểm tra

- Nội dung chính có xuất hiện trong HTML ban đầu hay sau khi render?
- JavaScript có lỗi hoặc phụ thuộc API bị chặn không?
- Có yêu cầu cookie, đăng nhập hoặc tương tác để hiển thị nội dung không?
- Các liên kết điều hướng có href thực không?
- Dữ liệu có được tải đủ nhanh và ổn định không?
- Nội dung hiển thị cho crawler có nhất quán với người dùng không?
- Có nội dung quan trọng bị thay bằng placeholder hoặc skeleton khi crawler xử lý không?

### Server-side rendering và các cách render khác

Server-side rendering (SSR) có thể cung cấp HTML chứa nội dung chính ngay từ máy chủ. Static rendering hoặc prerendering cũng có thể giúp nội dung ổn định và dễ xử lý. Client-side rendering vẫn có thể được công cụ tìm kiếm xử lý trong nhiều trường hợp, nhưng cần kiểm tra khả năng render, tài nguyên và hành vi thực tế.

Không phải website nào cũng cần chuyển sang SSR. Hãy xác định vấn đề có thật bằng cách so sánh HTML phản hồi, DOM sau render và kết quả URL Inspection. Chọn phương án phù hợp với kiến trúc, hiệu năng và khả năng bảo trì.

### Tài nguyên bị chặn

Nếu CSS, JavaScript hoặc API quan trọng bị chặn, crawler có thể không hiểu đầy đủ cách trang hiển thị hoặc không lấy được nội dung. Không mở quyền crawl vô điều kiện cho mọi endpoint; chỉ bảo đảm tài nguyên cần thiết cho việc render và hiểu nội dung được truy cập theo cách phù hợp.

## 8. Sitemap và liên kết nội bộ hỗ trợ khám phá URL

Sitemap và liên kết nội bộ có vai trò khác nhau:

- **Sitemap** khai báo những URL mà website muốn công cụ tìm kiếm biết đến.
- **Liên kết nội bộ** tạo đường đi giữa các trang, cung cấp ngữ cảnh và giúp người dùng khám phá.

Sitemap không bảo đảm URL được crawl hoặc index. Một URL có trong sitemap nhưng trả về 404, noindex hoặc canonical sang trang khác vẫn có vấn đề.

### Quy tắc sitemap

- Chỉ đưa URL chuẩn, có trạng thái phù hợp và muốn được xem xét lập chỉ mục.
- Dùng URL tuyệt đối và đúng giao thức/host.
- Cập nhật khi URL mới được xuất bản, chuyển hướng hoặc xóa.
- Không đưa URL noindex, URL redirect hoặc URL lỗi vào sitemap như thể chúng là trang đích chuẩn.
- Dùng **lastmod** khi thời điểm sửa nội dung thực sự có ý nghĩa và dữ liệu đáng tin.
- Với website lớn, chia sitemap theo loại nội dung hoặc khu vực để dễ quản lý.

### Quy tắc liên kết nội bộ

- Liên kết từ trang có liên quan đến URL cần khám phá.
- Dùng anchor mô tả đích đến.
- Đảm bảo liên kết điều hướng có href thực.
- Tránh để trang quan trọng chỉ có thể đến bằng tìm kiếm nội bộ hoặc tương tác khó crawl.
- Kiểm tra link đến URL redirect, 404 hoặc canonical sai.
- Xem xét độ sâu click của các trang quan trọng.

Trang quan trọng cần có vị trí hợp lý trong kiến trúc liên kết. Không nên dựa hoàn toàn vào sitemap để thay thế việc kết nối nội dung trong website.

## 9. Phân biệt crawl budget với khả năng index

Crawl budget là khái niệm liên quan đến lượng và tần suất crawler có thể hoặc muốn thu thập trên một website trong một khoảng thời gian. Nó thường đáng quan tâm hơn với website rất lớn, nhiều URL, nội dung thay đổi thường xuyên hoặc có nhiều URL ít giá trị do tham số và bộ lọc tạo ra.

Đối với website nhỏ và vừa có cấu trúc tốt, crawl budget thường không phải vấn đề cần ưu tiên đầu tiên. Trước hết hãy sửa link hỏng, robots, máy chủ, sitemap, canonical và nội dung.

### Các yếu tố có thể làm lãng phí crawl

- URL tham số vô hạn hoặc bộ lọc tạo nhiều biến thể.
- Calendar, tìm kiếm nội bộ hoặc phân trang không giới hạn.
- Redirect chain và URL trùng lặp.
- Trang lỗi hoặc nội dung tự động không có giá trị.
- Hệ thống tạo nhiều URL phiên hoặc tracking.
- Máy chủ phản hồi chậm hoặc không ổn định.

### Không dùng robots.txt như công cụ giải quyết mọi vấn đề crawl budget

Chặn crawl có thể giảm yêu cầu đến một số đường dẫn, nhưng cũng có thể khiến crawler không đọc được chỉ thị hoặc nội dung cần thiết. Với URL trùng lặp, cần xem xét canonical, quy tắc URL, internal links và sitemap. Với trang không cần index nhưng vẫn cần cho người dùng, dùng chỉ thị index phù hợp thay vì mặc định chặn robots.

## 10. Quy trình kiểm tra crawlability và indexability

Một quy trình có thứ tự giúp tránh thay đổi sai tầng. Hãy kiểm tra URL cụ thể trước, sau đó mở rộng sang nhóm template nếu phát hiện lỗi có tính hệ thống.

### Bước 1: Xác nhận URL và mục tiêu

Ghi URL chuẩn dự kiến, loại trang, mục đích, ngôn ngữ, trạng thái xuất bản và việc trang có nên được index hay không. Không phải mọi URL đều cần index.

### Bước 2: Kiểm tra khả năng phát hiện

- URL có trong sitemap không?
- Có liên kết nội bộ đến URL không?
- Liên kết có href thực không?
- Trang nguồn có thể crawl và index không?
- URL có bị mồ côi hoặc nằm quá sâu không?

### Bước 3: Kiểm tra robots.txt

Xác định quy tắc áp dụng cho user-agent tương ứng. Kiểm tra đường dẫn URL và tài nguyên cần thiết có bị chặn không. Đảm bảo không có quy tắc rộng vô tình chặn thư mục quan trọng.

### Bước 4: Kiểm tra phản hồi HTTP

Gửi yêu cầu đến URL và ghi:

- Mã phản hồi.
- Chuỗi redirect và URL cuối.
- Header liên quan, đặc biệt **X-Robots-Tag**.
- Thời gian phản hồi và lỗi máy chủ.
- Nội dung trả về có đúng trang dự kiến không.

Kiểm tra cả biến thể có và không có dấu gạch chéo, host và giao thức theo quy tắc chuẩn của website.

### Bước 5: Kiểm tra nội dung và render

- HTML có chứa nội dung chính không?
- DOM sau render có đúng với nội dung người dùng nhìn thấy không?
- JavaScript, CSS và API cần thiết có tải được không?
- Nội dung có bị ẩn sau tương tác hoặc đăng nhập không?
- Trang có phải soft 404 không?

### Bước 6: Kiểm tra chỉ thị index

- Meta robots có **noindex** không?
- Header có **X-Robots-Tag: noindex** không?
- Có quy tắc theo user-agent khác nhau không?
- Chỉ thị có được render hoặc gửi đúng trên URL cuối không?

### Bước 7: Kiểm tra canonical và trùng lặp

So sánh canonical khai báo với URL chuẩn dự kiến. Kiểm tra nội dung trùng, URL tham số, liên kết nội bộ và sitemap có cùng ưu tiên một phiên bản không.

### Bước 8: Đánh giá giá trị nội dung

Kiểm tra trang có mục đích riêng, đủ hữu ích, chính xác và khác biệt so với những URL khác không. Xác định nội dung có bị rỗng, lỗi thời hoặc không đáp ứng nhu cầu không.

### Bước 9: Đối chiếu trạng thái trong công cụ tìm kiếm

Dùng báo cáo lập chỉ mục và URL Inspection để xem trạng thái được ghi nhận, canonical do công cụ chọn, thời điểm crawl gần nhất và kết quả kiểm tra trực tiếp nếu có.

### Bước 10: Sửa đúng nguyên nhân và kiểm tra lại

Chỉ thay đổi cấu hình có liên quan. Sau khi phát hành, kiểm tra URL thực tế, cập nhật sitemap/liên kết nếu cần và theo dõi lần crawl tiếp theo.

## 11. Công cụ chẩn đoán thường dùng

### Google Search Console – URL Inspection

URL Inspection giúp xem thông tin Google ghi nhận cho một URL, gồm trạng thái lập chỉ mục, lần crawl gần nhất, canonical do người dùng khai báo và canonical Google chọn khi có dữ liệu. Kiểm tra trực tiếp (*live test*) có thể giúp xác định URL hiện tại có thể được truy cập và xử lý theo một số điều kiện kỹ thuật hay không.

Lưu ý:

- Kết quả live test không đồng nghĩa URL chắc chắn sẽ được index.
- Dữ liệu trong báo cáo có thể chưa phản ánh thay đổi vừa phát hành.
- URL Inspection có giới hạn sử dụng và không thay thế crawl toàn website.
- Kiểm tra một URL không đại diện cho mọi URL cùng template.

### Page Indexing report

Báo cáo lập chỉ mục trang giúp xem các nhóm URL đã index hoặc chưa index theo trạng thái mà Google ghi nhận. Dùng báo cáo để phát hiện xu hướng, nhóm lỗi và thay đổi theo thời gian.

Không nên cố đưa mọi URL vào chỉ mục. Hãy đối chiếu danh sách URL cần index với mục đích của website và trạng thái mong muốn.

### Crawl Stats

Crawl Stats trong Search Console có thể cung cấp thông tin về hoạt động crawl của Googlebot, phản hồi máy chủ, loại tệp và các nhóm yêu cầu. Dữ liệu này hữu ích hơn khi chẩn đoán vấn đề crawl ở cấp website, đặc biệt với website lớn.

### Crawler SEO

Công cụ crawl bên thứ ba có thể giúp kiểm tra:

- Link nội bộ và link hỏng.
- Mã phản hồi và redirect.
- Canonical và robots meta.
- Title, heading và metadata.
- Độ sâu click và URL mồ côi khi kết hợp dữ liệu.
- Trang trùng lặp hoặc gần giống.
- Khả năng render JavaScript theo cấu hình crawler.

Crawler bên thứ ba không nhất thiết mô phỏng hoàn toàn Googlebot. Cần cấu hình user-agent, render, robots và giới hạn tốc độ phù hợp; không coi kết quả của một công cụ là trạng thái index chính thức.

### Log máy chủ và công cụ kiểm tra HTTP

Log giúp biết crawler có yêu cầu URL hay không, thời điểm, phản hồi và tần suất. Công cụ HTTP header giúp kiểm tra mã trạng thái, redirect và **X-Robots-Tag**. Khi cần, kết hợp log với URL Inspection để phân biệt vấn đề ở hạ tầng với quyết định lập chỉ mục.

## 12. Ma trận chẩn đoán theo trạng thái

| Dấu hiệu | Tầng cần kiểm tra trước | Hành động ưu tiên |
|---|---|---|
| URL không được phát hiện | Discovery | Thêm link nội bộ phù hợp, cập nhật sitemap |
| URL bị robots.txt chặn ngoài chủ đích | Crawlability | Sửa quy tắc robots và kiểm tra lại |
| URL trả về 5xx/429 | Crawlability/server | Sửa hạ tầng, rate limit hoặc WAF |
| URL chuyển hướng nhiều bước | Crawl path | Cập nhật link đến URL cuối, rút ngắn redirect |
| URL crawl được nhưng có noindex ngoài chủ đích | Indexability | Gỡ noindex ở HTML/header đúng nơi |
| URL crawl được nhưng canonical sang URL khác | Canonicalization | Kiểm tra nhóm trùng và tín hiệu URL chuẩn |
| Crawled, currently not indexed | Index selection | Đánh giá nội dung, khác biệt, internal links và trạng thái trang |
| URL được index nhưng không có impressions | Search visibility | Kiểm tra nhu cầu, truy vấn, mức phù hợp và khả năng xếp hạng |
| URL hiển thị nhưng CTR thấp | SERP presentation | Kiểm tra title, snippet, ý định và đối thủ |
| URL index sai phiên bản ngôn ngữ | Internationalization/canonical | Kiểm tra canonical, hreflang và link locale |

Không áp dụng cùng một cách sửa cho mọi trạng thái “not indexed”. Trước khi sửa, xác định URL có nên được index hay không. Nếu đó là trang tìm kiếm nội bộ, tài khoản hoặc trang giao dịch riêng, trạng thái không index có thể hoàn toàn đúng.

## 13. Ví dụ thực hành: một trang crawl được nhưng không được index

Tình huống giả định: website thương mại điện tử có URL:

https://example.com/may-loc-nuoc/model-a?color=white

Trang trả về HTTP 200 và hiển thị sản phẩm. Crawler có thể truy cập URL nhưng Search Console ghi nhận URL chưa được lập chỉ mục.

### Kiểm tra theo thứ tự

**1. Kiểm tra crawl**

- URL có bị robots.txt chặn không? Không.
- Máy chủ trả về mã gì? HTTP 200.
- Nội dung có được render không? Có.
- Có lỗi 5xx, 429 hoặc CAPTCHA không? Không phát hiện trong lần kiểm tra.

Kết luận tạm thời: không thấy dấu hiệu cản trở crawl ở thời điểm kiểm tra.

**2. Kiểm tra chỉ thị index**

- Meta robots có **noindex** không? Không.
- X-Robots-Tag có **noindex** không? Không.
- Trang có thể được xem xét index về mặt chỉ thị không? Có.

**3. Kiểm tra canonical**

Canonical của URL tham số trỏ đến:

https://example.com/may-loc-nuoc/model-a

Nếu màu trắng không tạo ra nội dung hoặc nhu cầu tìm kiếm đủ khác biệt, việc canonical về trang sản phẩm chính có thể là chủ đích. Khi đó URL tham số không được chọn làm URL đại diện là hành vi phù hợp.

**4. Kiểm tra mục tiêu**

Nếu doanh nghiệp muốn chỉ trang sản phẩm chính được index, không cần cố làm URL màu trắng xuất hiện riêng. Hãy bảo đảm liên kết nội bộ và sitemap ưu tiên URL chuẩn, còn bộ lọc vẫn phục vụ người dùng.

Nếu màu sắc là biến thể có nhu cầu tìm kiếm riêng và trang có nội dung, giá, tồn kho hoặc thông tin thực sự khác biệt, cần đánh giá lại kiến trúc URL và canonical. Không tự xóa canonical chỉ để thử tăng số URL được index.

Ví dụ này cho thấy “crawled, currently not indexed” không nhất thiết là lỗi. URL có thể đã được crawl nhưng được gộp vào một URL canonical khác theo thiết kế.

## 14. Ví dụ thực hành: một trang không crawl được vì robots.txt

Tình huống giả định: các trang hướng dẫn trong **/huong-dan/** đột nhiên mất hiển thị. Kiểm tra cho thấy robots.txt có quy tắc:

~~~text
User-agent: *
Disallow: /huong-dan/
~~~

Nhóm kỹ thuật xác nhận thư mục này chứa các bài hướng dẫn cần được crawl và index. Quy tắc chặn được thêm trong một đợt triển khai nhằm hạn chế crawler truy cập một khu vực thử nghiệm, nhưng phạm vi đường dẫn quá rộng.

### Cách xử lý

1. Xác định chính xác thư mục cần chặn và thư mục cần mở.
2. Sửa robots.txt theo phạm vi URL thực tế.
3. Kiểm tra robots trên đúng host và giao thức.
4. Kiểm tra các URL hướng dẫn bằng URL Inspection live test.
5. Xác nhận trang không có **noindex** hoặc canonical sai ngoài chủ đích.
6. Kiểm tra sitemap và liên kết nội bộ.
7. Theo dõi crawl và index sau khi Google truy cập lại.

Không nên chỉ gửi yêu cầu lập chỉ mục rồi giữ nguyên quy tắc robots đang chặn. Cần sửa nguyên nhân trước; yêu cầu crawl lại không thể vượt qua một chỉ thị chặn đang có hiệu lực.

## 15. Kiểm soát theo template và nhóm URL

Một lỗi ở template có thể ảnh hưởng hàng trăm URL. Thay vì kiểm tra từng trang một cách rời rạc, hãy nhóm theo loại trang và so sánh các tín hiệu quan trọng.

### Các trường hợp cần lấy mẫu

- Trang chủ và trang hub.
- Danh mục cấp cao và danh mục con.
- Trang sản phẩm còn hàng, hết hàng và ngừng bán.
- Bài viết mới, bài cũ và bài đã cập nhật.
- Trang địa phương theo từng thị trường.
- Trang có tham số, bộ lọc và phân trang.
- Trang đa ngôn ngữ.
- Trang hỗ trợ và tài liệu tải xuống.

### Các lỗi template thường gặp

- Meta robots **noindex** được thêm nhầm cho toàn bộ loại trang.
- Canonical của mọi trang trỏ về trang chủ hoặc một URL cố định.
- Robots.txt chặn toàn bộ thư mục chứa nội dung quan trọng.
- Template tạo trang 200 nhưng nội dung rỗng khi thiếu dữ liệu.
- Liên kết nội bộ dùng URL tham số thay vì URL chuẩn.
- JavaScript không render nội dung chính hoặc liên kết.
- Sitemap chứa URL redirect, noindex hoặc URL đã xóa.
- Locale switcher dẫn đến phiên bản sai ngôn ngữ.

Khi phát hiện lỗi ở một trang, kiểm tra các URL cùng template trước khi kết luận là lỗi cá biệt. Nếu lỗi có phạm vi rộng, ưu tiên sửa nguồn tạo ra lỗi thay vì sửa thủ công từng URL.

## 16. Theo dõi sau khi thay đổi

Sửa crawlability hoặc indexability không đồng nghĩa kết quả lập chỉ mục sẽ thay đổi ngay. Cần theo dõi sau khi crawler có cơ hội truy cập và xử lý lại.

Ghi lại:

- URL hoặc nhóm URL bị ảnh hưởng.
- Nguyên nhân đã xác minh.
- Thay đổi robots, header, canonical, template, sitemap hoặc liên kết.
- Ngày và phiên bản phát hành.
- Kết quả kiểm tra trực tiếp sau thay đổi.
- Thời điểm crawler truy cập lại nếu có dữ liệu.
- Trạng thái index trước và sau.
- Impressions, clicks và truy vấn sau khi có đủ thời gian.

Không đánh giá thành công chỉ bằng việc URL Inspection live test báo truy cập được. Cần phân biệt kiểm tra trực tiếp với trạng thái đã được ghi nhận trong chỉ mục.

### Dùng mốc so sánh phù hợp

Với thay đổi nhỏ trên một URL, theo dõi URL đó và các URL tương tự. Với thay đổi template, theo dõi nhóm trang đại diện và tổng số URL bị ảnh hưởng. Với migration, cần so sánh mapping URL cũ-mới, redirect, canonical, sitemap và trạng thái index theo từng nhóm.

Không đưa ra một thời hạn cố định cho mọi website. Tốc độ crawl và xử lý phụ thuộc quy mô, tần suất thay đổi, trạng thái máy chủ, cấu trúc liên kết và nhiều yếu tố khác.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Nghĩ crawl được là chắc chắn được index | Bỏ qua canonical, noindex và chất lượng | Chẩn đoán riêng từng giai đoạn |
| Dùng robots.txt để loại URL khỏi chỉ mục | Crawler không đọc được noindex | Cho crawler truy cập và dùng chỉ thị phù hợp |
| Chặn tài nguyên cần render | Công cụ khó xử lý nội dung | Mở quyền crawl tài nguyên cần thiết |
| Đưa mọi URL vào sitemap | Sitemap chứa URL không chuẩn hoặc không nên index | Chỉ khai báo URL canonical phù hợp |
| Canonical tất cả trang về trang chủ | Tín hiệu canonical sai và mất URL đại diện | Đặt canonical theo nhóm nội dung thực |
| Gỡ noindex hàng loạt | Trang tài khoản, bộ lọc hoặc nội dung riêng có thể bị index | Xác định mục tiêu index của từng loại trang |
| Cho rằng URL 200 luôn có nội dung tốt | Bỏ sót soft 404 và nội dung rỗng | Kiểm tra nội dung phản hồi và render |
| Chỉ dựa vào một công cụ crawl | Kết quả không phản ánh đầy đủ Google | Kết hợp crawler, Search Console và log |
| Yêu cầu index nhiều lần khi lỗi chưa sửa | Không giải quyết được nguyên nhân | Sửa robots, server, canonical hoặc nội dung trước |
| Coi mọi trang chưa index là lỗi | Tốn nguồn lực cho URL không cần xuất hiện | Xác định URL nào thực sự cần index |
| Dùng noindex như bảo mật | Nội dung vẫn có thể truy cập trực tiếp | Dùng xác thực và phân quyền |
| Kết luận ngay sau khi phát hành | Dữ liệu chưa được crawler cập nhật | Theo dõi crawl và index qua thời gian |

## 18. Checklist kiểm tra crawlability và indexability

### Mục tiêu và URL

- [ ] Đã xác định URL có cần được lập chỉ mục hay không.
- [ ] Đã xác định URL chuẩn và các biến thể liên quan.
- [ ] Đã xác định loại trang, template, thị trường và ngôn ngữ.

### Crawlability

- [ ] URL có thể được phát hiện qua liên kết nội bộ hoặc sitemap phù hợp.
- [ ] Liên kết điều hướng dùng href thực và trỏ đến đúng URL.
- [ ] robots.txt không chặn URL hoặc tài nguyên cần thiết ngoài chủ đích.
- [ ] DNS, TLS, CDN, firewall và máy chủ hoạt động ổn định.
- [ ] HTTP status và redirect chain phù hợp.
- [ ] Không có lỗi 429/5xx hoặc CAPTCHA chặn crawler hợp lệ.
- [ ] Nội dung chính và liên kết quan trọng có thể được render.

### Indexability

- [ ] Không có meta robots **noindex** ngoài chủ đích.
- [ ] Không có **X-Robots-Tag: noindex** ngoài chủ đích.
- [ ] Canonical trỏ đến URL đại diện phù hợp.
- [ ] Không có xung đột giữa canonical, redirect, sitemap và internal links.
- [ ] Nội dung có giá trị riêng, chính xác và đáp ứng nhu cầu.
- [ ] Trang không phải soft 404, nội dung rỗng hoặc bản trùng không cần index.
- [ ] URL được đưa vào sitemap khi phù hợp với mục tiêu index.

### Chẩn đoán và theo dõi

- [ ] Đã kiểm tra URL Inspection và báo cáo lập chỉ mục.
- [ ] Đã ghi nhận thời điểm crawl và kết quả kiểm tra.
- [ ] Đã kiểm tra nhóm URL cùng template nếu lỗi có thể mang tính hệ thống.
- [ ] Đã lưu thay đổi và người chịu trách nhiệm.
- [ ] Có kế hoạch kiểm tra lại sau khi crawler xử lý thay đổi.

## 19. Tài liệu tham khảo và nguyên tắc cập nhật

Khi triển khai thực tế, cần đối chiếu tài liệu chính thức của Google Search Central vì quy tắc crawl, robots và báo cáo Search Console có thể được cập nhật:

- Google Search Central, Introduction to robots.txt: https://developers.google.com/search/docs/crawling-indexing/robots/intro
- Google Search Central, Block search indexing with noindex: https://developers.google.com/search/docs/crawling-indexing/block-indexing
- Google Search Central, How to specify a canonical URL: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
- Google Search Central, Build and submit a sitemap: https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview
- Google Search Central, JavaScript SEO basics: https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics
- Google Search Console Help, URL Inspection tool: https://support.google.com/webmasters/answer/9012289

Các nguyên tắc cần nhớ:

- Robots.txt điều khiển crawl; nó không phải chỉ thị noindex.
- Noindex cần crawler truy cập để đọc.
- Canonical là tín hiệu chọn URL đại diện, không phải bảo đảm tuyệt đối.
- Sitemap giúp phát hiện URL nhưng không bảo đảm crawl hoặc index.
- Crawl được không đồng nghĩa được index.
- Có thể index không đồng nghĩa có thứ hạng hoặc lượt truy cập.
- Trạng thái trong báo cáo có thể có độ trễ so với thay đổi vừa phát hành.

## Kết luận

Khả năng crawl và khả năng index là hai lớp khác nhau trong quá trình công cụ tìm kiếm xử lý website. Crawlability quyết định crawler có thể phát hiện và truy cập URL, còn indexability liên quan đến việc trang có được phép và có đủ điều kiện để được xem xét đưa vào chỉ mục hay không. Một trang có thể crawl được nhưng mang **noindex**, canonical sang URL khác hoặc không được chọn vì nội dung trùng lặp và thiếu giá trị riêng.

Khi chẩn đoán, hãy đi theo thứ tự: xác định mục tiêu index, kiểm tra phát hiện URL, robots.txt, phản hồi máy chủ, render, chỉ thị robots, canonical và chất lượng nội dung; sau đó đối chiếu với Search Console và theo dõi sau thay đổi. Phân biệt đúng từng tầng giúp sửa đúng nguyên nhân, tránh cấu hình robots/noindex mâu thuẫn và tập trung nguồn lực vào những URL thực sự cần được khám phá, crawl và lập chỉ mục.
