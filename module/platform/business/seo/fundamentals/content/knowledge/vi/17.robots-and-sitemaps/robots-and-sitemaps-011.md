## Kiểm tra trạng thái tải sitemap và các lỗi được báo cáo

Sitemap là tệp hoặc tập hợp tệp liệt kê những URL mà website muốn công cụ tìm kiếm khám phá. Sitemap giúp crawler tìm tài nguyên, hiểu một số thông tin về URL và xử lý các website có nhiều trang hoặc cấu trúc phức tạp. Tuy nhiên, việc gửi sitemap thành công không đồng nghĩa mọi URL trong đó đã được crawl, lập chỉ mục hoặc có thứ hạng.

Khi kiểm tra sitemap, cần phân biệt ít nhất bốn giai đoạn: công cụ tìm kiếm có tải được tệp hay không, có phân tích được cấu trúc hay không, có chấp nhận từng URL hay không và các URL đó có được lập chỉ mục hay không. Một báo cáo có thể cho biết sitemap đã đọc thành công nhưng vẫn chứa URL không hợp lệ; hoặc sitemap hoàn toàn hợp lệ nhưng nhiều URL chưa được index vì chất lượng, canonical, noindex, trạng thái HTTP hay lý do khác.

Bài học này hướng dẫn cách đọc trạng thái trong báo cáo sitemap, kiểm tra phản hồi HTTP và nội dung XML, phân loại lỗi tải, lỗi cú pháp và lỗi URL, xác minh sitemap index và sitemap con, đối chiếu dữ liệu trong Search Console hoặc Bing Webmaster Tools, rồi theo dõi sau khi sửa. Mục tiêu là tìm đúng tầng gây lỗi và xử lý có căn cứ, thay vì gửi lại cùng một tệp nhiều lần mà không thay đổi nguyên nhân.

## 1. Sitemap giúp công cụ tìm kiếm khám phá URL như thế nào?

Sitemap là tín hiệu khám phá URL do chủ website cung cấp. Nó thường hữu ích khi website có nhiều trang, nội dung mới được xuất bản thường xuyên, cấu trúc liên kết sâu hoặc có tài nguyên cần được công cụ tìm kiếm biết đến.

Sitemap có thể giúp:

- Liệt kê URL chuẩn mà website muốn công cụ tìm kiếm xem xét.
- Giúp crawler khám phá trang mới hoặc trang ít liên kết nội bộ.
- Cung cấp mốc cập nhật gần nhất qua trường lastmod khi giá trị được quản lý chính xác.
- Tổ chức nhiều sitemap theo loại nội dung, ngôn ngữ hoặc nhóm URL.
- Khai báo sitemap con qua sitemap index khi website có nhiều tệp.
- Cung cấp thông tin bổ sung cho một số loại tài nguyên như hình ảnh, video hoặc tin tức theo định dạng được hỗ trợ.

Sitemap không:

- Bảo đảm URL sẽ được crawl ngay.
- Bảo đảm URL sẽ được lập chỉ mục.
- Bảo đảm thứ hạng hoặc lượt truy cập.
- Thay thế liên kết nội bộ và kiến trúc website.
- Làm cho URL lỗi, trùng lặp hoặc không có giá trị trở thành URL phù hợp để index.
- Ghi đè chỉ thị robots.txt, meta robots, X-Robots-Tag hoặc canonical.

Một URL được liệt kê trong sitemap vẫn cần có thể truy cập, trả về trạng thái phù hợp, có nội dung hữu ích và không bị loại khỏi lập chỉ mục bởi chỉ thị hoặc tín hiệu khác. Vì vậy, sitemap cần phản ánh chính xác tập URL mà website muốn đề xuất.

## 2. Phân biệt trạng thái tải, phân tích, xử lý URL và lập chỉ mục

Khi xem báo cáo sitemap, không nên gộp mọi trạng thái thành “Google đã nhận sitemap”. Có các tầng xử lý khác nhau:

| Tầng | Câu hỏi cần trả lời | Dấu hiệu thường thấy |
|---|---|---|
| Phát hiện và gửi | Công cụ tìm kiếm đã biết địa chỉ sitemap chưa? | Sitemap được gửi trong công cụ quản trị hoặc được phát hiện qua robots.txt. |
| Tải (fetch) | Crawler có truy cập và nhận được tệp không? | Thời điểm đọc gần nhất, lỗi HTTP, DNS, TLS hoặc máy chủ. |
| Phân tích (parse) | Tệp có đúng định dạng và cấu trúc không? | XML hợp lệ, root element đúng, namespace và các phần tử cần thiết. |
| Xác thực URL | Từng URL có hợp lệ và thuộc phạm vi được phép không? | URL tuyệt đối, đúng host/path, không lỗi định dạng hoặc vượt giới hạn. |
| Khám phá và lên lịch crawl | URL có được đưa vào hàng đợi xem xét không? | Số URL được phát hiện hoặc số URL crawler ghi nhận. |
| Lập chỉ mục | URL có được chọn đưa vào chỉ mục không? | Báo cáo index, trạng thái URL inspection và các lý do loại trừ. |

Một sitemap có thể được tải và đọc thành công nhưng một phần URL bị bỏ qua do không hợp lệ. Một sitemap hoàn toàn hợp lệ cũng có thể có nhiều URL chưa được index. Hai kết quả này cần được chẩn đoán khác nhau.

**Nguyên tắc:** trạng thái sitemap phản ánh khả năng tiếp nhận và xử lý tệp; trạng thái lập chỉ mục phản ánh quyết định đối với từng URL. Hãy dùng báo cáo sitemap để tìm lỗi ở cấp tệp và dùng URL Inspection hoặc báo cáo lập chỉ mục để điều tra URL cụ thể.

## 3. Các loại sitemap và cách tổ chức

### 3.1. Sitemap XML cho URL thông thường

Sitemap XML phổ biến nhất liệt kê các URL chuẩn của website. Một tệp có thể chứa nhiều phần tử url, mỗi phần tử có một loc và các trường tùy chọn như lastmod.

Ví dụ tối giản:

    <?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url>
        <loc>https://www.example.com/huong-dan/</loc>
        <lastmod>2026-11-18</lastmod>
      </url>
      <url>
        <loc>https://www.example.com/san-pham/model-a/</loc>
        <lastmod>2026-12-02T09:30:00+07:00</lastmod>
      </url>
    </urlset>

URL trong loc phải là URL tuyệt đối. Trong sitemap URL, lastmod là tùy chọn và nếu có phải phản ánh thời điểm nội dung của URL được cập nhật đáng kể theo cách website quản lý dữ liệu.

### 3.2. Sitemap index

Khi website có nhiều sitemap, có thể dùng sitemap index để liệt kê địa chỉ các tệp sitemap con.

Ví dụ:

    <?xml version="1.0" encoding="UTF-8"?>
    <sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <sitemap>
        <loc>https://www.example.com/sitemaps/pages.xml</loc>
        <lastmod>2026-12-01</lastmod>
      </sitemap>
      <sitemap>
        <loc>https://www.example.com/sitemaps/products.xml</loc>
        <lastmod>2026-12-03</lastmod>
      </sitemap>
      <sitemap>
        <loc>https://www.example.com/sitemaps/articles.xml</loc>
        <lastmod>2026-12-05</lastmod>
      </sitemap>
    </sitemapindex>

Sitemap index chỉ liệt kê sitemap con; nó không chứa trực tiếp danh sách URL nội dung như sitemap XML thông thường. Khi index được tải thành công, crawler vẫn cần tải và phân tích từng sitemap con.

Trong sitemap index, lastmod có nghĩa là thời điểm tệp sitemap con được sửa đổi, không phải thời điểm một trang bất kỳ bên trong sitemap được cập nhật. Hệ thống tạo sitemap nên cập nhật giá trị này khi nội dung của tệp sitemap con thay đổi.

### 3.3. Sitemap dạng văn bản

Một sitemap dạng văn bản đơn giản có thể chứa một URL tuyệt đối trên mỗi dòng. Định dạng này chỉ hỗ trợ danh sách URL và không cung cấp các trường XML như lastmod hoặc thông tin mở rộng.

    https://www.example.com/
    https://www.example.com/huong-dan/
    https://www.example.com/san-pham/model-a/

Nếu cần quản lý nhiều loại metadata, sitemap XML thường linh hoạt hơn.

### 3.4. Sitemap mở rộng theo loại tài nguyên

Một số định dạng mở rộng cho phép mô tả hình ảnh, video, tin tức hoặc thông tin ngôn ngữ thay thế. Cần tuân thủ namespace và cấu trúc của từng phần mở rộng, đồng thời xác minh công cụ tìm kiếm mục tiêu còn hỗ trợ trường đó.

Không nên thêm metadata mở rộng chỉ vì có thể. Chỉ dùng khi website có dữ liệu chính xác và định dạng giúp crawler hiểu tài nguyên tốt hơn.

## 4. Giới hạn kích thước và số lượng

Theo giao thức sitemap phổ biến, một tệp sitemap đơn lẻ không nên vượt quá 50 MB khi chưa nén và không chứa quá 50.000 URL. Sitemap index cũng bị giới hạn tối đa 50.000 tham chiếu sitemap con và 50 MB nội dung chưa nén cho mỗi tệp. Nếu vượt giới hạn, cần chia tệp thành nhiều sitemap và dùng sitemap index.

Một số lưu ý:

- Giới hạn kích thước áp dụng cho nội dung chưa nén; gzip giúp giảm dung lượng truyền nhưng không làm tăng giới hạn cấu trúc của tệp sau giải nén.
- Đếm số URL thực tế trong tệp, không chỉ số dòng hoặc số phần tử theo ước lượng.
- Kiểm tra cả sitemap index lẫn từng sitemap con.
- Không tạo một sitemap quá lớn chỉ vì máy chủ có thể phục vụ tệp.
- Chia theo nhóm có ý nghĩa như sản phẩm, bài viết, trang tĩnh hoặc ngôn ngữ để dễ chẩn đoán.

Khi website có hàng triệu URL, tổ chức sitemap theo nhóm giúp xác định nhóm nào tăng bất thường, lỗi ở template nào hoặc tệp nào không còn được cập nhật.

## 5. Điều kiện cơ bản của một URL trong sitemap

Một URL nên được đưa vào sitemap khi website thực sự muốn công cụ tìm kiếm khám phá và xem xét lập chỉ mục. Trước khi thêm, kiểm tra:

- URL là dạng tuyệt đối và dùng giao thức, host mong muốn.
- URL là phiên bản chuẩn mà website muốn xuất hiện trong kết quả tìm kiếm.
- Trang trả về mã HTTP thành công phù hợp, thường là 200.
- Trang không chuyển hướng sang URL khác.
- Trang không có noindex nếu mục tiêu là index.
- Trang không bị chặn crawl ngoài ý muốn.
- Nội dung có giá trị và không phải bản sao không cần thiết.
- URL không chứa tham số theo dõi hoặc biến thể kỹ thuật không cần index.

Không đưa URL đăng nhập, giỏ hàng, trang tìm kiếm nội bộ, URL lọc vô hạn, bản xem trước, trang lỗi hoặc URL canonical sang trang khác vào sitemap như thể chúng là trang chuẩn.

Sitemap không phải nơi liệt kê tất cả URL mà hệ thống có thể sinh ra. Nó nên là danh sách có chủ đích của những URL công khai và có khả năng index.

## 6. Trường lastmod và cách dùng chính xác

lastmod cho biết thời điểm nội dung của URL được cập nhật đáng kể gần nhất. Giá trị này có thể giúp crawler hiểu URL nào đã thay đổi và cần được xem xét lại.

Ví dụ:

    <lastmod>2026-12-03</lastmod>

hoặc:

    <lastmod>2026-12-03T14:25:00+07:00</lastmod>

Nên:

- Cập nhật lastmod khi nội dung chính, dữ liệu quan trọng hoặc thông tin có ý nghĩa thực sự thay đổi.
- Dùng định dạng ngày hoặc ngày giờ hợp lệ theo chuẩn được hỗ trợ.
- Duy trì múi giờ rõ ràng nếu dùng timestamp.
- Giữ giá trị nhất quán giữa hệ thống quản trị nội dung và sitemap.
- Không đổi lastmod chỉ vì sitemap được tạo lại hoặc trang được crawl.

Không nên:

- Gán ngày hiện tại cho mọi URL mỗi lần build.
- Dùng ngày xuất bản thay cho ngày cập nhật gần nhất nếu nội dung đã thay đổi sau đó.
- Cập nhật lastmod khi chỉ đổi tracking, thứ tự HTML hoặc thành phần không ảnh hưởng nội dung.
- Tự động tăng ngày để cố yêu cầu crawler crawl thường xuyên hơn.

Nếu lastmod thiếu chính xác trên toàn website, crawler có thể giảm mức tin cậy vào tín hiệu này. Tốt hơn là bỏ trường nếu không thể duy trì đúng còn hơn gửi ngày giả.

## 7. Sitemap và các tín hiệu kỹ thuật khác

Sitemap cần nhất quán với những tín hiệu URL còn lại:

| Tín hiệu | Mối quan hệ với sitemap |
|---|---|
| Canonical | URL trong sitemap nên khớp URL canonical mà website muốn ưu tiên. |
| Meta robots noindex | Không nên đưa URL noindex vào sitemap nếu mục tiêu là index. |
| X-Robots-Tag | Cần kiểm tra header phản hồi của URL; sitemap không ghi đè chỉ thị này. |
| Robots.txt | Sitemap không mở quyền crawl cho URL đang bị Disallow. |
| HTTP status | URL redirect, 404, 410 hoặc lỗi máy chủ thường không nên nằm trong sitemap URL chuẩn. |
| Hreflang | Các URL ngôn ngữ cần được mô tả và liên kết nhất quán theo quy tắc hreflang nếu triển khai. |
| Liên kết nội bộ | Trang quan trọng nên có đường dẫn nội bộ; sitemap không thay thế điều hướng. |

Nếu một URL trong sitemap canonical sang URL khác, hãy xem lại vì sitemap đang đề xuất một URL còn canonical lại đề xuất URL khác. Tương tự, URL bị chặn crawl nhưng vẫn có trong sitemap tạo ra tín hiệu không nhất quán.

## 8. Khai báo và gửi sitemap

Có một số cách để công cụ tìm kiếm phát hiện sitemap:

- Gửi trực tiếp trong Google Search Console hoặc Bing Webmaster Tools.
- Khai báo dòng Sitemap trong robots.txt.
- Dùng quy trình khám phá sitemap mà công cụ tìm kiếm hỗ trợ.

Ví dụ trong robots.txt:

    Sitemap: https://www.example.com/sitemap-index.xml

Địa chỉ cần là URL tuyệt đối và phải tải được từ bên ngoài. Nếu website dùng nhiều sitemap, có thể khai báo sitemap index thay vì liệt kê từng tệp con.

Khi gửi sitemap:

1. Chọn đúng property hoặc website trong công cụ quản trị.
2. Nhập URL sitemap hoặc sitemap index.
3. Gửi và kiểm tra trạng thái sau khi công cụ đọc.
4. Ghi nhận thời điểm gửi, lần đọc gần nhất và số URL được phát hiện.
5. Điều tra thông báo lỗi hoặc cảnh báo nếu có.

Không cần gửi lại liên tục cùng một sitemap nếu nội dung không thay đổi và công cụ đã đọc thành công. Việc gửi lại không sửa được lỗi XML, lỗi HTTP hoặc URL sai.

## 9. Đọc báo cáo sitemap trong Google Search Console

Trong báo cáo Sitemaps, thông tin thường giúp xác định:

- URL sitemap đã gửi.
- Loại sitemap hoặc sitemap index.
- Thời điểm gửi và lần đọc gần nhất.
- Trạng thái xử lý.
- Số URL được phát hiện trong sitemap.
- Lỗi hoặc cảnh báo mà công cụ ghi nhận.

Tên trạng thái và giao diện có thể thay đổi theo phiên bản sản phẩm hoặc loại sitemap. Hãy đọc mô tả lỗi hiển thị trong báo cáo hiện tại thay vì dựa vào ảnh chụp hoặc hướng dẫn cũ.

### 9.1. Trạng thái thành công

Trạng thái thành công thường cho biết Google đã tải và xử lý sitemap. Điều đó không đồng nghĩa toàn bộ URL đã được index. Tiếp theo, cần:

- So sánh số URL được phát hiện với số URL dự kiến.
- Kiểm tra URL mẫu trong URL Inspection.
- Xem báo cáo lập chỉ mục để hiểu vì sao URL chưa được index.
- Kiểm tra sitemap con nếu đang dùng sitemap index.

### 9.2. Không thể tải (Couldn't fetch)

Thông báo này thường chỉ ra Google không thể tải sitemap tại thời điểm thử. Nguyên nhân có thể gồm:

- URL sitemap sai hoặc không còn tồn tại.
- Máy chủ trả 404, 403, 5xx hoặc lỗi khác.
- DNS, TLS, timeout hoặc kết nối mạng gặp sự cố.
- CDN, WAF hoặc cơ chế chống bot chặn crawler.
- Chuyển hướng sai hoặc chuỗi chuyển hướng không hợp lệ.
- Sitemap yêu cầu đăng nhập hoặc cookie.
- Máy chủ trả HTML thay vì nội dung sitemap.

Hãy bắt đầu bằng cách mở chính URL sitemap từ mạng bên ngoài và kiểm tra phản hồi HTTP. Không vội sửa XML nếu crawler chưa tải được tệp.

### 9.3. Sitemap có lỗi hoặc không thể đọc

Nếu tệp được tải nhưng parser không đọc được, hãy kiểm tra:

- XML có well-formed không.
- Root element có đúng là urlset hoặc sitemapindex không.
- Namespace có chính xác không.
- Các thẻ có đóng và lồng đúng không.
- Ký tự đặc biệt có được escape không.
- Encoding có đúng UTF-8 không.
- Có nội dung HTML, cảnh báo PHP hoặc thông báo debug chen vào XML không.

Nếu báo cáo chỉ ra lỗi ở một dòng hoặc một URL cụ thể, kiểm tra vùng đó trước khi viết lại toàn bộ sitemap.

### 9.4. Sitemap đọc được nhưng có lỗi URL

Trường hợp này có nghĩa cấu trúc tệp có thể hợp lệ nhưng một số URL không được chấp nhận. Các nguyên nhân thường gặp:

- URL không hợp lệ hoặc không phải URL tuyệt đối.
- URL thuộc host hoặc path ngoài phạm vi property.
- URL chuyển hướng hoặc trả về mã lỗi.
- URL bị chặn crawl hoặc có chỉ thị noindex.
- URL canonical sang trang khác.
- Có URL trùng lặp hoặc định dạng không được hỗ trợ.

Hãy lấy danh sách URL lỗi từ báo cáo nếu có, phân loại theo mẫu và kiểm tra URL đại diện. Không nhất thiết phải thay toàn bộ sitemap nếu lỗi chỉ nằm trong một nhóm dữ liệu.

### 9.5. Số URL được phát hiện thấp hơn dự kiến

Nếu báo cáo ghi nhận ít URL hơn số website dự kiến, có thể:

- Một phần sitemap con chưa được tải.
- Tệp có URL trùng hoặc phần tử sai định dạng.
- Sitemap index thiếu sitemap con.
- Một số URL nằm ngoài phạm vi hoặc không hợp lệ.
- Tệp đang được cache ở phiên bản cũ.
- Hệ thống tạo sitemap chưa xuất đủ dữ liệu.

Đối chiếu số URL ở từng tầng: hệ thống CMS, sitemap con, sitemap index và báo cáo công cụ tìm kiếm. Không so sánh một con số tổng duy nhất mà không xác định nó đếm URL duy nhất, URL hợp lệ hay URL được phát hiện.

## 10. Đọc báo cáo sitemap trong Bing Webmaster Tools

Bing Webmaster Tools có khu vực quản lý sitemap và báo cáo trạng thái gửi/đọc. Tên trường, loại cảnh báo và cách hiển thị có thể khác Google Search Console.

Khi kiểm tra Bing:

- Xác nhận đúng website/property.
- Kiểm tra URL sitemap đã gửi và thời điểm cập nhật.
- Đọc thông báo fetch hoặc parsing.
- Xem số URL được phát hiện và các URL có vấn đề nếu công cụ cung cấp.
- Đối chiếu URL mẫu bằng công cụ kiểm tra tương ứng.
- Kiểm tra crawler Bingbot có bị robots.txt, WAF hoặc máy chủ chặn không.

Không giả định thông báo lỗi của Bing có cùng tên hoặc cùng ngưỡng với Search Console. Dùng tài liệu và mô tả lỗi trong giao diện hiện tại làm căn cứ.

## 11. Phân loại lỗi tải sitemap theo HTTP và kết nối

Trước khi kiểm tra nội dung XML, cần biết crawler nhận được gì khi yêu cầu sitemap.

| Phản hồi hoặc tình huống | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| 200 OK | Tệp có thể đã tải thành công. | Đọc body, Content-Type, encoding và kiểm tra XML. |
| 301/302/307/308 | URL sitemap chuyển hướng. | Xác minh đích cuối, số bước và host đích; ưu tiên khai báo URL cuối ổn định. |
| 400 | Request hoặc cấu hình URL bị máy chủ từ chối. | Kiểm tra URL, query string và quy tắc ứng dụng. |
| 401/403 | Cần xác thực hoặc bị quyền truy cập/WAF chặn. | Kiểm tra quyền công khai, firewall và chính sách bot. |
| 404 | Tệp không tồn tại hoặc sai đường dẫn. | Kiểm tra vị trí triển khai và sitemap index tham chiếu. |
| 429 | Rate limit hoặc chống bot giới hạn request. | Kiểm tra giới hạn, cache, tần suất crawler và log. |
| 5xx | Máy chủ, ứng dụng, CDN hoặc upstream gặp lỗi. | Kiểm tra log, timeout, tải máy chủ và tính ổn định. |
| DNS/TLS/timeout | Không phân giải host, chứng chỉ hoặc kết nối không hoàn tất. | Kiểm tra DNS, chứng chỉ, chain TLS, mạng và thời gian phản hồi. |
| 200 nhưng body là HTML | Trang lỗi, login hoặc route ứng dụng trả sai nội dung. | Kiểm tra body và Content-Type thay vì chỉ nhìn status. |

Một request từ trình duyệt của nhân viên thành công không bảo đảm crawler cũng truy cập được. WAF hoặc CDN có thể xử lý user-agent, địa chỉ IP và tần suất khác nhau. Cần đối chiếu log máy chủ và công cụ quản trị của công cụ tìm kiếm.

## 12. Kiểm tra phản hồi HTTP thực tế

Có thể dùng trình duyệt, công cụ dòng lệnh hoặc HTTP client để xem phản hồi. Ví dụ:

    curl -I https://www.example.com/sitemap.xml
    curl -sS https://www.example.com/sitemap.xml

Lệnh đầu xem header; lệnh thứ hai lấy body. Nếu cần kiểm tra gzip hoặc redirect, hãy dùng tùy chọn phù hợp và xác nhận dữ liệu sau giải nén.

Các trường nên xem:

- Status code.
- Chuỗi redirect và URL cuối.
- Content-Type.
- Content-Encoding.
- Content-Length nếu có.
- Cache-Control, Age hoặc header CDN liên quan.
- Nội dung body có đúng định dạng sitemap không.

Không chỉ dựa vào Content-Type để kết luận XML hợp lệ. Một máy chủ có thể trả Content-Type XML nhưng body vẫn bị lỗi cú pháp; ngược lại, cấu hình MIME có thể chưa tối ưu dù XML đọc được. Kiểm tra cả header và nội dung.

## 13. Kiểm tra XML và cấu trúc sitemap

### 13.1. Root element và namespace

Sitemap URL thông thường dùng root urlset và namespace sitemap chuẩn. Sitemap index dùng root sitemapindex.

Các lỗi phổ biến:

- Dùng nhầm sitemapindex cho danh sách URL.
- Dùng urlset để liệt kê sitemap con.
- Thiếu namespace hoặc gõ sai URI namespace.
- Namespace mở rộng không được khai báo.
- Đặt phần tử loc ngoài phần tử url hoặc sitemap.

### 13.2. Cấu trúc phần tử

Trong sitemap URL thông thường, mỗi phần tử url cần có loc. lastmod và các phần tử mở rộng là tùy chọn theo loại sitemap và chuẩn tương ứng.

Trong sitemap index, mỗi phần tử sitemap cần có loc trỏ đến một sitemap con. Không lồng một sitemap index khác bên trong sitemap index nếu định dạng mục tiêu không hỗ trợ cấu trúc đó.

### 13.3. XML well-formed

Kiểm tra:

- Mỗi thẻ mở có thẻ đóng tương ứng.
- Thẻ được lồng đúng thứ tự.
- Thuộc tính có dấu nháy hợp lệ.
- Không có nhiều root element.
- Không có ký tự điều khiển không hợp lệ.
- Không có phần nội dung debug trước XML declaration hoặc sau root element.

Ví dụ sai:

    <urlset>
      <url>
        <loc>https://www.example.com/a?x=1&y=2</loc>
      </url>
    </urlset>

Trong XML, dấu ampersand trong giá trị cần được escape. Dạng đúng:

    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url>
        <loc>https://www.example.com/a?x=1&amp;y=2</loc>
      </url>
    </urlset>

### 13.4. Encoding và ký tự đặc biệt

Sitemap XML cần được mã hóa UTF-8 theo cách công cụ tìm kiếm hỗ trợ. Với URL chứa ký tự đặc biệt, cần escape theo quy tắc XML. Không đưa trực tiếp ký tự ampersand chưa escape vào nội dung thẻ.

Nếu file được tạo từ nhiều nguồn dữ liệu, kiểm tra các ký tự như dấu ngoặc nhọn, dấu nháy, dấu và, ký tự điều khiển và ký tự Unicode bất thường. Một giá trị tên sản phẩm có thể hợp lệ trong CMS nhưng làm XML lỗi nếu được chèn mà không escape.

### 13.5. XML declaration

XML declaration thường được đặt ở đầu tệp:

    <?xml version="1.0" encoding="UTF-8"?>

Không để khoảng trắng, HTML hoặc nội dung debug trước declaration nếu parser yêu cầu declaration ở đầu. Tuy nhiên, sitemap vẫn có thể được phân tích nếu XML không có declaration mà nội dung còn lại hợp lệ; cần kiểm tra thông báo lỗi thực tế thay vì coi thiếu declaration luôn là nguyên nhân.

## 14. Kiểm tra URL trong sitemap

Sau khi XML hợp lệ, cần xác minh từng URL hoặc nhóm URL.

### 14.1. URL tuyệt đối và đúng host

Giá trị loc phải là URL tuyệt đối, có scheme và host. Không dùng đường dẫn tương đối như /san-pham/a/ hoặc URL không có host.

Kiểm tra URL có thuộc website/property đang gửi hay nằm ngoài phạm vi được phép. Nếu website dùng nhiều subdomain hoặc sitemap chéo host, xác minh yêu cầu xác minh quyền sở hữu và phạm vi của công cụ tìm kiếm.

### 14.2. URL chuẩn và URL chuyển hướng

URL trong sitemap nên trỏ trực tiếp đến phiên bản canonical:

- Dùng HTTPS nếu đó là phiên bản chuẩn.
- Dùng host chuẩn, ví dụ www hoặc non-www theo cấu hình website.
- Dùng quy tắc slash thống nhất.
- Tránh URL chuyển hướng.
- Tránh tham số tracking.
- Không đưa bản in, bản preview hoặc biến thể trùng lặp nếu không có lý do index.

Nếu URL A chuyển hướng sang URL B, hãy cân nhắc đưa B vào sitemap và cập nhật liên kết nội bộ. Không dùng sitemap để duy trì URL cũ chỉ vì nó từng tồn tại.

### 14.3. Trạng thái HTTP và nội dung

Mỗi URL nên được kiểm tra bằng GET hoặc URL Inspection khi cần. Đừng chỉ dùng HEAD nếu máy chủ xử lý HEAD khác GET hoặc công cụ không hỗ trợ đúng.

Những trường hợp cần điều tra:

- 3xx: URL chuyển hướng.
- 4xx: URL không tồn tại, bị từ chối hoặc yêu cầu xác thực.
- 5xx: lỗi máy chủ.
- Soft 404: trả 200 nhưng nội dung thể hiện trang không tồn tại hoặc gần như rỗng.
- Trang lỗi nội bộ hoặc trang bảo trì được trả mã 200.

Một URL trả 200 vẫn có thể không đủ điều kiện index nếu nội dung mỏng, trùng lặp hoặc không có giá trị độc lập.

### 14.4. Robots, noindex và canonical

Kiểm tra URL có bị Disallow trong robots.txt, có meta robots noindex hoặc X-Robots-Tag noindex hay không. Nếu URL cần được index, các tín hiệu này phải nhất quán.

Nếu canonical trỏ đến URL khác, sitemap nên được cập nhật để dùng URL canonical. Không đưa URL noindex hoặc URL bị chặn vào sitemap như thể website muốn index chúng.

### 14.5. URL trùng lặp và biến thể

Một sitemap có thể chứa cùng một tài nguyên ở nhiều dạng:

- HTTP và HTTPS.
- www và non-www.
- Có và không có dấu slash cuối.
- Chữ hoa và chữ thường.
- URL có tham số theo dõi.
- Các biến thể phân trang hoặc lọc.

Hãy chuẩn hóa trước khi xuất sitemap. Trùng URL có thể làm báo cáo số lượng khó diễn giải và khiến crawler phải xử lý các biến thể không cần thiết.

## 15. Kiểm tra sitemap index và sitemap con

Với sitemap index, cần kiểm tra hai tầng:

1. Tệp index có tải được và phân tích được không?
2. Mỗi sitemap con được liệt kê có tải được và phân tích được không?

Một sitemap index có thể đọc thành công trong khi một sitemap con trả 404 hoặc chứa XML lỗi. Khi đó, không nên kết luận toàn bộ hệ thống sitemap đã hoạt động tốt.

Tạo bảng đối chiếu:

| Sitemap con | HTTP | XML | Số URL | Trạng thái báo cáo | Hành động |
|---|---|---|---:|---|---|
| pages.xml | 200 | Hợp lệ | 120 | Thành công | Theo dõi. |
| products.xml | 200 | Hợp lệ | 8.500 | Có URL lỗi | Kiểm tra nhóm URL lỗi. |
| articles.xml | 404 | Không tải được | — | Fetch error | Khôi phục tệp hoặc sửa loc trong index. |

Ví dụ này chỉ minh họa cách ghi nhận. Dữ liệu thực tế cần lấy từ phản hồi máy chủ và báo cáo công cụ tìm kiếm.

Nếu sitemap con đã đổi tên hoặc di chuyển, cập nhật sitemap index. Không để index trỏ đến URL cũ rồi chỉ sửa tệp ở vị trí mới.

## 16. Phân tích các lỗi nội dung thường gặp

| Lỗi | Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|---|
| XML không well-formed | Parser báo lỗi cú pháp hoặc dòng/cột. | Thẻ chưa đóng, lồng sai, ký tự đặc biệt chưa escape. | Sửa XML tại nguồn tạo tệp và validate lại. |
| Sai root hoặc namespace | Tệp tải được nhưng không nhận dạng là sitemap. | Dùng sai urlset/sitemapindex hoặc namespace. | Dùng đúng cấu trúc theo loại sitemap. |
| URL không tuyệt đối | URL bị từ chối hoặc không nhận dạng. | loc chỉ chứa path tương đối. | Sinh URL đầy đủ với scheme và host chuẩn. |
| URL ngoài phạm vi | Một số URL không được chấp nhận. | Sai host, subdomain hoặc property. | Đưa URL vào sitemap đúng phạm vi và xác minh ownership nếu cần. |
| lastmod không hợp lệ | Báo lỗi ngày hoặc bỏ qua trường. | Định dạng sai, giá trị không tồn tại hoặc timestamp không rõ. | Dùng định dạng ngày giờ hợp lệ và dữ liệu thực. |
| URL redirect | URL được phát hiện nhưng dẫn sang địa chỉ khác. | Sitemap còn URL cũ hoặc route thay đổi. | Thay bằng URL đích canonical. |
| URL noindex | URL không được lập chỉ mục dù có trong sitemap. | Metadata hoặc header chặn index. | Loại URL khỏi sitemap hoặc bỏ noindex nếu trang cần index. |
| URL bị robots chặn | Crawler không đọc được trang. | Disallow chặn đường dẫn. | Điều chỉnh robots nếu URL cần crawl; kiểm tra tác động trước khi mở. |
| Vượt giới hạn | Tệp hoặc index quá lớn. | Quá nhiều URL hoặc dung lượng. | Chia sitemap và dùng sitemap index. |
| URL trùng lặp | Số URL hoặc báo cáo không khớp kỳ vọng. | Nhiều biến thể cùng tài nguyên. | Chuẩn hóa URL và loại bản sao. |
| Sitemap con lỗi | Index được đọc nhưng một nhánh không xử lý được. | Tệp con thiếu, sai URL hoặc XML lỗi. | Kiểm tra từng sitemap con. |
| Body không phải XML | HTTP 200 nhưng parser thất bại. | HTML login, WAF, trang lỗi hoặc debug. | Sửa routing, quyền truy cập hoặc middleware. |

## 17. Quy trình chẩn đoán từ thông báo lỗi

Khi nhận thông báo lỗi, hãy đi theo thứ tự để tránh kiểm tra sai tầng:

**Bước 1 — Ghi nhận chính xác lỗi.** Lưu tên sitemap, thông báo, thời điểm báo cáo, lần đọc gần nhất và số URL được phát hiện. Không diễn giải lại thông báo theo trí nhớ.

**Bước 2 — Xác định lỗi thuộc tầng nào.** Lỗi tải, lỗi phân tích, lỗi URL hay lỗi lập chỉ mục? Chọn đúng nhánh kiểm tra.

**Bước 3 — Tải URL sitemap từ bên ngoài.** Kiểm tra status code, redirect, header và body. Xác nhận không cần cookie hoặc đăng nhập.

**Bước 4 — Validate cấu trúc.** Kiểm tra XML, namespace, encoding, root element, thẻ loc và các trường tùy chọn.

**Bước 5 — Kiểm tra URL đại diện.** Chọn một số URL đầu, giữa, cuối và URL thuộc nhóm template khác nhau. Kiểm tra HTTP, canonical, robots và noindex.

**Bước 6 — Kiểm tra sitemap index.** Nếu có index, tải từng sitemap con và đối chiếu số URL.

**Bước 7 — Đối chiếu dữ liệu nguồn.** So sánh URL trong CMS/database với URL được sinh ra, tìm lỗi ở template hoặc job tạo sitemap.

**Bước 8 — Sửa nguyên nhân.** Sửa đúng nơi sinh dữ liệu, cấu hình máy chủ hoặc URL tham chiếu. Tránh sửa thủ công một bản sinh tự động nếu lần build tiếp theo sẽ ghi đè.

**Bước 9 — Validate lại và triển khai.** Chạy lại test, xác minh URL production và kiểm tra cache.

**Bước 10 — Gửi hoặc chờ xử lý lại.** Gửi lại sitemap nếu URL/tệp thay đổi hoặc cần yêu cầu công cụ đọc lại theo quy trình của nó. Theo dõi báo cáo sau đó; không kỳ vọng trạng thái thay đổi tức thì.

## 18. Công cụ và cách kiểm tra thực tế

### 18.1. Trình duyệt

Mở URL sitemap trực tiếp để xem tệp có truy cập được không. Cách này phù hợp với kiểm tra nhanh, nhưng trình duyệt có thể hiển thị XML đã định dạng và che khuất một số header hoặc lỗi cache.

### 18.2. Công cụ HTTP

Dùng curl hoặc HTTP client để xem status, header, redirect và body. Ví dụ:

    curl -I https://www.example.com/sitemap.xml
    curl -sS -L https://www.example.com/sitemap.xml

Tùy chọn theo dõi redirect giúp kiểm tra đích cuối. Nếu máy chủ có gzip, kiểm tra nội dung sau giải nén để xác nhận XML thực tế.

### 18.3. XML validator

Dùng XML parser hoặc validator để kiểm tra well-formed XML. Với sitemap mở rộng, validator cần hiểu namespace và schema tương ứng. Một XML parser thành công chỉ xác nhận cú pháp XML cơ bản, chưa xác nhận mọi URL đều hợp lệ theo yêu cầu công cụ tìm kiếm.

### 18.4. Google Search Console

Dùng báo cáo Sitemaps để xem trạng thái đọc, số URL được phát hiện và lỗi cấp sitemap. Dùng URL Inspection để kiểm tra từng URL khi cần hiểu canonical do Google chọn, khả năng crawl và trạng thái index.

### 18.5. Bing Webmaster Tools

Dùng khu vực Sitemaps để theo dõi việc gửi và xử lý sitemap theo thông tin mà Bing cung cấp. Đối chiếu URL lỗi và trạng thái crawl bằng các công cụ tương ứng của Bing.

### 18.6. Log máy chủ và CDN

Log giúp xác định crawler có thực sự yêu cầu sitemap hay không, thời điểm request, status code, user-agent, IP, cache hit/miss và thời gian phản hồi. Xác minh danh tính crawler bằng phương pháp chính thức khi cần; không tin user-agent tự khai báo vì bot giả có thể dùng cùng chuỗi.

## 19. Ví dụ thực hành: sitemap index có một sitemap con không tải được

Giả sử website có sitemap index với ba tệp:

    https://www.example.com/sitemaps/pages.xml
    https://www.example.com/sitemaps/products.xml
    https://www.example.com/sitemaps/articles.xml

Báo cáo cho biết index đã được đọc nhưng có một sitemap con không thể tải.

### 19.1. Kiểm tra từng tệp

| Tệp | Phản hồi | Nhận xét |
|---|---|---|
| pages.xml | 200 | Có thể tải; cần validate XML và URL. |
| products.xml | 200 | Có thể tải; cần kiểm tra số lượng và URL. |
| articles.xml | 404 | Không tồn tại tại URL được khai báo. |

### 19.2. Tìm nguyên nhân

Kiểm tra hệ thống xuất bản cho thấy job tạo sitemap đã chuyển articles.xml sang articles-2026.xml nhưng sitemap index chưa được cập nhật. Crawler tiếp tục yêu cầu URL cũ và nhận 404.

### 19.3. Sửa và xác minh

1. Cập nhật loc trong sitemap index để trỏ đến URL sitemap con đang tồn tại.
2. Tải URL mới và xác nhận phản hồi 200.
3. Validate XML và kiểm tra một số URL bên trong.
4. Xác nhận URL trong sitemap con là URL chuẩn, không redirect hoặc noindex.
5. Kiểm tra sitemap index trên production.
6. Gửi lại hoặc chờ công cụ đọc lại theo cơ chế của nó.
7. Theo dõi báo cáo và log để xác nhận crawler đã tải URL mới.

Không cần tạo lại toàn bộ nội dung trang chỉ vì một tham chiếu sitemap con bị sai. Cần sửa đúng tầng tạo sitemap index.

## 20. Ví dụ thực hành: sitemap đọc thành công nhưng URL chưa được index

Giả sử Search Console báo sitemap thành công và phát hiện 12.000 URL. Báo cáo lập chỉ mục cho thấy một số URL sản phẩm chưa được index.

Điều tra một nhóm URL cho thấy:

- Một số URL trả 200 nhưng canonical trỏ đến trang sản phẩm khác.
- Một số URL là biến thể màu sắc không có nội dung hoặc giá trị độc lập.
- Một số URL đang có noindex do cấu hình từ template.
- Một số trang sản phẩm hết hàng vẫn có thông tin hữu ích và có thể được giữ lại, nhưng một số trang đã bị gỡ hoàn toàn.

Hướng xử lý:

1. Xác định URL chuẩn cho từng nhóm sản phẩm và biến thể.
2. Loại URL trùng lặp hoặc canonical sang trang khác khỏi sitemap.
3. Sửa noindex trên trang cần index sau khi xác minh mục đích xuất bản.
4. Xử lý trang đã gỡ bằng 404/410 hoặc chuyển hướng tương đương khi có trang thay thế thực sự.
5. Giữ trang hết hàng nếu nó vẫn hữu ích và có chính sách phù hợp; không tự động xóa chỉ vì hết hàng.
6. Tạo lại sitemap từ dữ liệu đã chuẩn hóa.
7. Theo dõi từng nhóm URL bằng URL Inspection và báo cáo lập chỉ mục.

Trạng thái sitemap thành công vẫn đúng: công cụ đã đọc được tệp. Vấn đề nằm ở chất lượng, tính chuẩn hóa hoặc chỉ thị của từng URL.

## 21. Theo dõi số lượng URL được phát hiện và URL được index

Số URL được phát hiện trong sitemap và số URL được lập chỉ mục là hai số liệu khác nhau. Không nên kỳ vọng chúng luôn bằng nhau.

Chênh lệch có thể đến từ:

- URL mới được phát hiện nhưng chưa được crawl.
- URL đã crawl nhưng chưa được index.
- URL trùng lặp hoặc canonical sang URL khác.
- URL bị noindex hoặc bị loại do chất lượng.
- URL không còn tồn tại hoặc trả lỗi.
- Sitemap chứa URL ngoài phạm vi hoặc URL không chuẩn.

Khi theo dõi, nên phân nhóm:

| Nhóm URL | Số lượng | Mục tiêu |
|---|---:|---|
| URL chuẩn trong sitemap | Theo hệ thống tạo sitemap | Tập URL website đề xuất. |
| URL được công cụ phát hiện | Theo báo cáo sitemap | Tập URL công cụ ghi nhận từ sitemap. |
| URL đã crawl | Theo log hoặc báo cáo crawl | Tập URL crawler đã truy cập. |
| URL được lập chỉ mục | Theo báo cáo index | Tập URL được đưa vào chỉ mục. |
| URL chưa index có lý do | Theo URL Inspection/báo cáo index | Tập cần phân tích theo nguyên nhân. |

Không dùng tỷ lệ index đơn lẻ làm KPI chất lượng. Một website có thể chủ động chỉ đưa URL quan trọng vào sitemap; việc các trang lọc hoặc trang tiện ích không index có thể là kết quả đúng.

## 22. Quản lý sitemap tự động và dữ liệu nguồn

Với website lớn, sitemap thường được sinh tự động từ CMS, database hoặc pipeline xuất bản. Khi lỗi lặp lại, cần tìm nguyên nhân trong dữ liệu và quy trình tạo tệp.

Kiểm tra:

- Trường canonical có được lưu đúng trong CMS không.
- Trạng thái xuất bản có loại trừ draft, preview và nội dung đã gỡ không.
- Bộ lọc URL có loại bỏ query string không cần thiết không.
- Job tạo sitemap có xử lý phân trang và giới hạn không.
- XML được escape đúng khi dữ liệu chứa ký tự đặc biệt không.
- lastmod có dựa trên cập nhật nội dung thực tế không.
- Sitemap index có được cập nhật khi sitemap con đổi tên hoặc số lượng thay đổi không.
- Cache/CDN có phục vụ phiên bản mới sau khi build không.

Nên tạo kiểm tra tự động trước khi deploy:

1. Parse XML.
2. Kiểm tra root element và namespace.
3. Đếm URL và kích thước từng tệp.
4. Kiểm tra URL tuyệt đối và host hợp lệ.
5. Phát hiện URL trùng.
6. Kiểm tra URL redirect, noindex hoặc canonical không nhất quán nếu pipeline có dữ liệu.
7. Kiểm tra sitemap index trỏ đến các tệp tồn tại.

Tự động hóa giúp ngăn lỗi lặp lại ở nguồn thay vì chỉ sửa từng báo cáo sau khi crawler phát hiện.

## 23. Các sai lầm thường gặp khi xử lý báo cáo sitemap

| Sai lầm | Vì sao không hiệu quả | Cách làm phù hợp |
|---|---|---|
| Thấy sitemap thành công rồi kết luận URL đã index | Trạng thái tệp và trạng thái URL khác nhau. | Kiểm tra báo cáo index và URL Inspection. |
| Gửi lại sitemap nhiều lần mà không sửa lỗi | Không thay đổi nguyên nhân fetch hoặc parse. | Xác định lỗi ở tầng HTTP, XML hay URL trước. |
| Chỉ kiểm tra sitemap index | Sitemap con có thể lỗi hoặc không tải được. | Kiểm tra từng tệp con. |
| Chỉ xem status 200 | Body có thể là HTML lỗi hoặc XML sai. | Kiểm tra header và body thực tế. |
| Đưa mọi URL CMS vào sitemap | Tạo URL trùng, redirect, noindex hoặc không có giá trị. | Chỉ xuất URL chuẩn và có mục tiêu index. |
| Tăng lastmod hàng loạt | Gửi tín hiệu cập nhật không chính xác. | Chỉ cập nhật khi nội dung thay đổi đáng kể. |
| Bỏ qua lỗi URL vì tổng sitemap vẫn thành công | Một nhóm URL quan trọng có thể bị bỏ qua. | Phân tích lỗi và nhóm URL bị ảnh hưởng. |
| So sánh số URL sitemap với số URL index như phải bằng nhau | Hai số liệu đo hai giai đoạn khác nhau. | Theo dõi riêng phát hiện, crawl và index. |
| Sửa file sinh ra nhưng không sửa nguồn | Lần build sau tái tạo lỗi. | Sửa CMS, database hoặc job xuất sitemap. |
| Không kiểm tra CDN/cache | Crawler có thể vẫn nhận bản cũ. | Xác minh response production và cache. |

## 24. Mẫu ghi nhận và phân công xử lý lỗi

Có thể dùng bảng audit sau:

| Trường | Nội dung cần ghi |
|---|---|
| Property | Website hoặc property trong công cụ quản trị. |
| Sitemap URL | Địa chỉ sitemap hoặc sitemap index. |
| Loại tệp | Sitemap URL, sitemap index, text hoặc mở rộng. |
| Trạng thái báo cáo | Nguyên văn trạng thái hoặc lỗi. |
| Lần đọc gần nhất | Thời điểm công cụ ghi nhận. |
| HTTP status | Mã phản hồi và redirect. |
| Content-Type/Encoding | Header và charset thực tế. |
| XML validation | Kết quả parser, root và namespace. |
| Số URL trong tệp | Số URL đếm trực tiếp. |
| Số URL được phát hiện | Số từ báo cáo công cụ. |
| URL lỗi mẫu | Một số URL đại diện và nguyên nhân. |
| Sitemap con | Trạng thái từng tệp nếu dùng index. |
| Nguyên nhân gốc | HTTP, XML, URL, dữ liệu nguồn hoặc index. |
| Hành động | Sửa, loại URL, cập nhật index, rollback hoặc theo dõi. |
| Người phụ trách | Chủ sở hữu kỹ thuật/nội dung. |
| Ngày kiểm tra lại | Mốc xác nhận kết quả sau xử lý. |

Ghi lại nguyên văn lỗi từ công cụ và giữ một số URL mẫu giúp người khác tái hiện vấn đề. Tránh ghi chung chung như “Google không nhận sitemap” khi thực tế lỗi là một sitemap con trả 404 hoặc một nhóm URL canonical sai.

## 25. Danh sách kiểm tra trước khi kết luận sitemap đã hoạt động tốt

- [ ] Đã kiểm tra đúng sitemap URL và đúng property.
- [ ] Sitemap tải được từ bên ngoài mà không cần cookie hoặc đăng nhập.
- [ ] HTTP status, redirect và body phản hồi đúng mong đợi.
- [ ] Content-Type, encoding và gzip được xử lý đúng.
- [ ] XML hợp lệ, root element và namespace chính xác.
- [ ] Mỗi URL hoặc sitemap con có loc tuyệt đối.
- [ ] Không vượt giới hạn số URL hoặc kích thước.
- [ ] Sitemap index và mọi sitemap con đều tải được.
- [ ] URL trong sitemap là URL chuẩn, trả về trạng thái phù hợp.
- [ ] Không có URL noindex, redirect, lỗi hoặc bị chặn crawl ngoài ý muốn.
- [ ] lastmod chính xác và chỉ thay đổi khi nội dung cập nhật đáng kể.
- [ ] Sitemap nhất quán với canonical, robots.txt và liên kết nội bộ.
- [ ] Đã đọc trạng thái và lỗi trong Search Console hoặc Bing Webmaster Tools.
- [ ] Đã phân biệt số URL được phát hiện với số URL được lập chỉ mục.
- [ ] Đã sửa nguyên nhân ở nguồn tạo sitemap và xác minh trên production.
- [ ] Có người phụ trách và thời điểm kiểm tra lại.

## Kết luận

Kiểm tra sitemap cần phân biệt khả năng tải tệp, khả năng phân tích cấu trúc, tính hợp lệ của URL và quyết định lập chỉ mục. Hãy bắt đầu từ thông báo cụ thể trong Search Console hoặc Bing Webmaster Tools, xác minh phản hồi HTTP, kiểm tra XML và namespace, rồi kiểm tra từng URL hoặc sitemap con có vấn đề. Sitemap nên liệt kê URL chuẩn, có thể truy cập và thực sự cần được xem xét lập chỉ mục; lastmod phải phản ánh cập nhật nội dung đáng kể. Trạng thái sitemap thành công không bảo đảm URL đã được index, cũng như số URL được phát hiện không cần bằng số URL được lập chỉ mục. Khi sửa lỗi, hãy xử lý ở đúng tầng và xác minh lại trên môi trường production, dữ liệu nguồn và báo cáo công cụ tìm kiếm.
