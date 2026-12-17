# Kiểm tra giới hạn theo IP và khu vực có cản trở crawler truy cập từng phiên bản hay không

Website đa ngôn ngữ hoặc đa thị trường thường dùng CDN, tường lửa ứng dụng web (WAF), dịch vụ chống bot và cơ chế định tuyến theo quốc gia. Những lớp này giúp giảm tấn công, đáp ứng yêu cầu pháp lý hoặc đưa người dùng đến đúng phiên bản nội dung. Tuy nhiên, nếu quy tắc được cấu hình quá rộng, crawler của công cụ tìm kiếm có thể nhận phản hồi bị chặn, bị chuyển hướng hoặc chỉ nhìn thấy một phiên bản ngôn ngữ. Khi đó, một trang có thể hoạt động bình thường với người dùng ở địa phương nhưng không được thu thập dữ liệu ổn định.

Vấn đề thường gặp là website quyết định nội dung theo địa chỉ IP, cookie hoặc tiêu đề ngôn ngữ trên cùng một URL. Googlebot thường gửi yêu cầu mà không có tiêu đề Accept-Language và phần lớn lượt crawl mặc định xuất phát từ IP tại Mỹ. Google cũng có các lượt crawl phân tán địa lý từ những quốc gia khác. Công cụ tìm kiếm không cam kết sẽ đi qua từng quốc gia để khám phá mọi biến thể của một URL. Vì vậy, nếu cùng một URL trả tiếng Việt cho người ở Việt Nam nhưng trả tiếng Anh hoặc chuyển hướng cho người ở Mỹ, crawler có thể không nhìn thấy đầy đủ các phiên bản mà doanh nghiệp muốn lập chỉ mục.

Bài học này hướng dẫn kiểm tra giới hạn theo IP và khu vực ở lớp DNS, CDN, WAF, máy chủ, ứng dụng, cache và nội dung. Trọng tâm là xác định crawler thực sự nhận được phản hồi nào, phân biệt giới hạn truy cập hợp pháp với lỗi cấu hình, kiểm tra từng URL locale và xây dựng quy trình xử lý có thể xác minh bằng log cùng công cụ quản trị tìm kiếm.

## 1. Phân biệt ba khái niệm: địa lý của người dùng, phiên bản locale và quyền truy cập

Ba khái niệm này có liên quan nhưng không nên dùng thay thế nhau.

- **Vị trí người dùng:** quốc gia hoặc khu vực mà hệ thống suy đoán từ IP, GPS hoặc thông tin do người dùng cung cấp.
- **Phiên bản locale:** URL hoặc nội dung dành cho một ngôn ngữ và/hoặc thị trường, ví dụ tiếng Việt tại Việt Nam hoặc tiếng Anh tại Singapore.
- **Quyền truy cập:** quyết định một người dùng hoặc crawler có được phép nhận nội dung hay không, dựa trên chính sách bảo mật, vận hành hoặc pháp lý.

Một người đang ở Mỹ vẫn có thể cần xem trang tiếng Việt. Một crawler có IP tại Mỹ vẫn cần có khả năng truy cập URL tiếng Việt công khai nếu nội dung đó được phép truy cập từ Mỹ. Ngược lại, nếu một nội dung thực sự bị giới hạn theo luật tại một quốc gia, crawler có nguồn IP tại quốc gia đó cần được xử lý theo cùng chính sách áp dụng cho người dùng ở đó.

### 1.1. Bản địa hóa không phải là chặn địa lý

Bản địa hóa nhằm đưa nội dung phù hợp đến đúng người dùng. Chặn địa lý nhằm ngăn truy cập từ một vùng nhất định. Ví dụ:

- Chọn tiếng Việt cho URL /vi-vn/ là định tuyến locale.
- Hiển thị gợi ý chọn phiên bản Việt Nam khi người dùng có vẻ đang ở Việt Nam là hỗ trợ trải nghiệm.
- Từ chối truy cập vào một dịch vụ không được phép cung cấp tại một quốc gia là giới hạn quyền truy cập.
- Chặn toàn bộ IP ngoài Việt Nam khỏi website công khai là một quy tắc địa lý rất rộng và có thể vô tình chặn crawler.

Trước khi sửa kỹ thuật, cần xác định mục đích của từng quy tắc. Không nên xóa một giới hạn pháp lý chỉ để crawler truy cập, và cũng không nên dùng giới hạn pháp lý làm lý do giữ một quy tắc WAF sai phạm vi.

### 1.2. Crawler cần nhận được nội dung nào?

Với một URL công khai dành cho thị trường Việt Nam, crawler cần truy cập được URL đó và nhận nội dung đại diện cho phiên bản Việt Nam. URL dành cho Đức cần trả phiên bản Đức. Nội dung không nên thay đổi tùy tiện chỉ vì IP của crawler đến từ quốc gia khác.

Nếu một phiên bản không được phép cung cấp cho một khu vực cụ thể, hãy xác định rõ quy tắc đó áp dụng cho người dùng và crawler từ khu vực ấy. Không nên tạo ngoại lệ giả danh crawler để vượt qua hạn chế pháp lý.

## 2. Những lớp có thể áp dụng giới hạn IP và khu vực

Một yêu cầu HTTP có thể đi qua nhiều lớp trước khi đến ứng dụng. Một lớp duy nhất trả 403 hoặc redirect cũng đủ làm crawler không nhận được trang.

| Lớp | Cách áp dụng giới hạn | Dấu hiệu cần kiểm tra |
|---|---|---|
| DNS hoặc DNS firewall | Trả lời DNS khác nhau, từ chối truy vấn hoặc định tuyến theo vùng | DNS lookup lỗi, IP đích khác nhau |
| CDN/edge network | Chặn theo quốc gia, ASN, IP reputation hoặc bot score | Edge status, rule ID, country code |
| WAF | Chặn user-agent, IP, request pattern hoặc challenge | 403, 429, CAPTCHA, challenge page |
| Load balancer/firewall | Chặn dải IP, vùng mạng hoặc cổng | Connection reset, timeout, 403 |
| Web server | Rewrite, deny hoặc redirect theo IP | Access log, rewrite log |
| Ứng dụng | Chọn ngôn ngữ, quốc gia, giá hoặc nội dung theo IP/cookie | Response body khác nhau theo nguồn |
| API/backend | API dữ liệu sản phẩm hoặc nội dung từ chối truy cập | HTML tải được nhưng dữ liệu trống |
| Cache | Lưu nhầm phiên bản theo IP hoặc header | Người dùng nhận locale của người khác |
| Robots và metadata | Chặn crawl hoặc đặt noindex không đồng nhất | Robots disallow, meta robots, X-Robots-Tag |

### 2.1. Kiểm tra từ ngoài vào trong

Bắt đầu từ DNS và CDN, sau đó xem WAF, máy chủ, ứng dụng, API và cache. Nếu chỉ kiểm tra code ứng dụng, có thể bỏ sót việc CDN đã chặn request trước khi code được chạy.

### 2.2. Một URL có thể bị ảnh hưởng qua tài nguyên phụ

Trang HTML có thể trả 200 nhưng crawler không lấy được:
- CSS cần để render.
- JavaScript tạo nội dung chính.
- API trả danh mục sản phẩm.
- Ảnh sản phẩm hoặc ảnh địa điểm.
- Font hoặc dữ liệu cấu hình.
- Tệp JSON chứa thông tin locale.

Cần kiểm tra toàn bộ tài nguyên quan trọng cho nội dung và khả năng render, không chỉ URL HTML.

## 3. Googlebot truy cập từ đâu và vì sao điều đó quan trọng?

Google công bố rằng Googlebot thường sử dụng IP xuất phát từ Mỹ và request crawl không thiết lập Accept-Language. Google cũng triển khai geo-distributed crawling, nghĩa là có các lượt crawl từ IP ngoài Mỹ. Google không cam kết thay đổi nguồn crawler để khám phá mọi biến thể locale của cùng một website.

Điều này tạo ra hai tình huống dễ bị nhầm:

1. Website trả nội dung khác nhau theo quốc gia của IP. Crawler có thể chỉ thấy phiên bản ứng với vị trí nguồn của request.
2. Website chặn một số quốc gia. Googlebot từ quốc gia bị chặn có thể nhận cùng phản hồi chặn như người dùng tại quốc gia đó, trong khi crawler từ quốc gia được phép có thể truy cập.

### 3.1. Không giả định Googlebot luôn ở Mỹ

Phần lớn lượt crawl mặc định có thể xuất phát từ Mỹ, nhưng log có thể xuất hiện các IP Googlebot ở quốc gia khác. Không nên chỉ allowlist một số IP Mỹ hoặc kết luận request giả chỉ vì IP không nằm ở Mỹ.

### 3.2. Không giả định Googlebot sẽ gửi Accept-Language

Nếu ứng dụng chỉ trả tiếng Việt khi request có Accept-Language: vi-VN, crawler có thể không nhận phiên bản đó. URL riêng cho từng locale giúp crawler khám phá nội dung mà không cần phụ thuộc header này.

### 3.3. Không dùng IP crawler để quyết định ngôn ngữ duy nhất

IP geolocation có thể sai do VPN, proxy, mạng di động, NAT, địa chỉ IPv6 hoặc cơ sở dữ liệu vị trí chưa cập nhật. Ngay cả khi vị trí IP chính xác, nó vẫn không chứng minh ngôn ngữ người dùng muốn đọc.

## 4. Cách nhận diện lỗi locale-adaptive

Locale-adaptive page là trang trả nội dung khác nhau dựa trên quốc gia hoặc ngôn ngữ được suy đoán từ request. Cách này có thể hữu ích cho trải nghiệm người dùng, nhưng gây rủi ro crawl khi nhiều phiên bản được ẩn sau cùng một URL.

### 4.1. Ví dụ cùng một URL nhưng trả nhiều nội dung

Giả sử URL:

~~~text
https://www.example.com/product/
~~~

Có thể trả:
- IP Việt Nam: nội dung tiếng Việt, giá VND.
- IP Mỹ: nội dung tiếng Anh, giá USD.
- IP Singapore: nội dung tiếng Anh, giá SGD.
- Request không có cookie: redirect sang trang chọn quốc gia.
- Googlebot từ IP Mỹ: nội dung mặc định tiếng Anh.

Trong trường hợp này, crawler không nhất thiết phát hiện được phiên bản tiếng Việt và Singapore. Các phiên bản cũng không có URL độc lập để được liên kết nội bộ, khai báo hreflang và kiểm tra riêng.

### 4.2. Dấu hiệu nhận biết

- Một URL có nội dung khác nhau theo IP.
- Cùng một URL redirect sang các path khác nhau tùy quốc gia.
- Trang chỉ đổi locale sau khi chạy JavaScript dựa trên vị trí.
- Nội dung chỉ xuất hiện sau khi có cookie.
- Crawler không gửi Accept-Language nên nhận sai ngôn ngữ.
- Search Console chỉ thấy một phiên bản dù doanh nghiệp có nhiều locale.
- Người dùng và crawler nhận response khác nhau mà không có lý do hợp lệ.

### 4.3. Cách kiểm tra ban đầu

So sánh cùng một URL trong các điều kiện:
- Request không cookie.
- Request có cookie locale.
- Accept-Language khác nhau.
- IP nguồn tại các quốc gia khác nhau.
- User-agent trình duyệt.
- User-agent crawler mô phỏng.
- Request từ crawler đã xác minh trong access log.

Mục tiêu là tìm quy tắc nào làm response thay đổi và response thực tế gồm status code, redirect, header và body gì.

## 5. Dùng URL riêng cho từng phiên bản locale

Với website đa ngôn ngữ hoặc đa thị trường, cách ổn định là tạo URL riêng cho từng phiên bản cần được khám phá và lập chỉ mục.

Ví dụ:

~~~text
https://www.example.com/vi-vn/san-pham/
https://www.example.com/en-us/product/
https://www.example.com/en-sg/product/
https://www.example.com/de-de/produkt/
~~~

Mỗi URL cần trả đúng nội dung locale tương ứng bất kể IP crawler đến từ đâu, trừ khi có giới hạn truy cập hợp pháp được áp dụng rõ ràng.

### 5.1. Lợi ích của URL riêng

- Crawler có thể khám phá từng phiên bản qua liên kết.
- Mỗi phiên bản có thể có canonical phù hợp.
- Có thể khai báo hreflang.
- Sitemap có thể liệt kê các URL cần crawl.
- Người dùng có thể chia sẻ đúng phiên bản.
- Có thể đo lường theo path hoặc property.
- Dễ kiểm tra nội dung và lỗi theo thị trường.

### 5.2. Tránh phụ thuộc query parameter không rõ nghĩa

Cấu trúc như /product/?country=vn có thể hoạt động nếu được thiết kế rõ ràng, nhưng thường khó quản trị hơn URL locale dễ nhận biết. Google khuyến nghị dùng URL riêng cho các phiên bản và không dựa vào tham số định vị như phương pháp duy nhất để phân đoạn thị trường.

### 5.3. Không gộp các sản phẩm khác nhau vào một cụm hreflang

Hreflang dùng cho các phiên bản ngôn ngữ hoặc vùng tương đương của cùng một trang. Nếu model, cấu hình, mục đích hoặc nội dung khác nhau đáng kể, không liên kết chúng chỉ vì cùng tên thương hiệu.

## 6. Hreflang, canonical và liên kết phiên bản

Hreflang giúp công cụ tìm kiếm hiểu quan hệ giữa các phiên bản ngôn ngữ hoặc vùng. Nó không thay thế URL riêng và không sửa được lỗi truy cập do IP/WAF.

### 6.1. Ví dụ khai báo hreflang

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://www.example.com/vi-vn/san-pham/" />
<link rel="alternate" hreflang="en-US"
      href="https://www.example.com/en-us/product/" />
<link rel="alternate" hreflang="en-SG"
      href="https://www.example.com/en-sg/product/" />
<link rel="alternate" hreflang="x-default"
      href="https://www.example.com/product/" />
~~~

Các URL trong ví dụ là giả định. Các trang tương ứng cần có khai báo qua lại nhất quán, bao gồm URL tự tham chiếu theo cấu hình triển khai.

### 6.2. Canonical phải phù hợp với từng phiên bản

Nếu trang tiếng Việt và tiếng Anh là hai phiên bản riêng có nội dung hữu ích, mỗi trang thường cần canonical trỏ về URL đại diện của chính phiên bản đó. Không đặt canonical của mọi locale về một URL tiếng Anh duy nhất nếu muốn từng phiên bản được lập chỉ mục.

### 6.3. Hreflang không mở khóa một trang bị chặn

Nếu CDN trả 403 cho /vi-vn/san-pham/, khai báo hreflang không thể khiến Google đọc nội dung. Cần sửa khả năng truy cập trước, sau đó kiểm tra hreflang và tín hiệu lập chỉ mục.

### 6.4. Liên kết chọn ngôn ngữ

Mỗi phiên bản nên có liên kết rõ ràng đến các phiên bản khác khi có trang tương đương. Không buộc người dùng chuyển locale chỉ theo IP. Có thể hiển thị gợi ý chọn khu vực, nhưng người dùng cần giữ quyền lựa chọn.

## 7. Kiểm tra giới hạn quốc gia ở CDN và WAF

CDN/WAF là nơi thường áp dụng quy tắc theo quốc gia, IP, ASN, bot score và tần suất request. Một rule chặn toàn bộ IP ngoài quốc gia kinh doanh có thể chặn crawler hợp lệ.

### 7.1. Những rule cần rà soát

- Block country hoặc region.
- Allowlist IP cố định.
- Block datacenter IP.
- Bot protection hoặc browser challenge.
- Rate limiting.
- Managed challenge/CAPTCHA.
- Rule theo user-agent.
- Rule theo ASN.
- Rule theo reputation.
- Rule chống scraping.
- Rule bảo vệ API hoặc file tĩnh.

### 7.2. Đọc rule theo phạm vi URL

Không chỉ xem rule có bật hay không. Kiểm tra:
- Rule áp dụng toàn host hay chỉ một path?
- Có áp dụng cho /robots.txt và sitemap không?
- Có áp dụng cho ảnh, CSS, JS và API không?
- Có áp dụng cho mọi locale không?
- Có ngoại lệ cho URL công khai không?
- Có thứ tự ưu tiên rule nào ghi đè rule khác không?

### 7.3. Phân biệt block với challenge

Một số hệ thống không trả 403 mà yêu cầu JavaScript challenge hoặc CAPTCHA. Trình duyệt người dùng có thể hoàn tất thử thách, nhưng crawler không nhất thiết làm được. Log có thể cho thấy 200 nhưng body thực tế là trang challenge thay vì nội dung sản phẩm.

### 7.4. Không allowlist theo user-agent đơn thuần

User-agent có thể bị giả mạo. Nếu WAF cho phép mọi request có chuỗi Googlebot hoặc Bingbot, bot độc hại có thể giả danh crawler. Nếu WAF chỉ cho phép một dải IP cũ, crawler thật dùng IP mới có thể bị chặn.

Cần xác minh danh tính crawler bằng phương pháp chính thức và áp dụng ngoại lệ theo mục đích, phạm vi nội dung và chính sách truy cập.

## 8. Phân biệt giới hạn địa lý hợp pháp và lỗi cấu hình

Không phải mọi giới hạn quốc gia đều là lỗi SEO. Một số sản phẩm, dịch vụ hoặc nội dung phải giới hạn theo quy định pháp luật, hợp đồng phân phối hoặc giấy phép.

### 8.1. Trường hợp cần giới hạn thật

Ví dụ:
- Sản phẩm không được phép bán ở một quốc gia.
- Nội dung chỉ dành cho người dùng trong khu vực có quyền truy cập.
- Dịch vụ tài chính hoặc y tế chỉ được cung cấp tại thị trường được cấp phép.
- Quyền phát sóng hoặc phân phối nội dung bị giới hạn lãnh thổ.

Trong các trường hợp này, hệ thống phải thực thi chính sách với cả người dùng và crawler từ khu vực tương ứng. Không tạo ngoại lệ crawler để tiết lộ nội dung bị cấm.

### 8.2. Trường hợp thường là lỗi cấu hình

- Website công khai toàn cầu nhưng chặn mọi IP ngoài quốc gia đặt máy chủ.
- URL tiếng Việt bị chặn vì crawler có IP ở Mỹ.
- WAF chặn toàn bộ datacenter IP mà không xác minh crawler.
- Geo redirect đưa crawler vào vòng lặp.
- Rule chống bot chặn API cần thiết để render nội dung công khai.
- CDN cache phiên bản sai theo IP.

### 8.3. Nguyên tắc xử lý

- Xác định chính sách truy cập cho từng quốc gia.
- Xác định URL nào công khai và URL nào bị giới hạn.
- Đối xử với crawler như người dùng ở cùng vị trí nguồn khi chính sách yêu cầu.
- Không bypass yêu cầu pháp lý.
- Không chặn crawler khỏi nội dung công khai chỉ vì IP của nó không thuộc thị trường URL.
- Dùng URL locale và hreflang để chỉ định phiên bản thay vì dựa vào IP.

### 8.4. Nếu nội dung không được phép lập chỉ mục

Không dựa riêng vào robots.txt để bảo vệ nội dung. Robots.txt là quy tắc crawl, không phải cơ chế xác thực hay kiểm soát quyền truy cập. Nội dung cần bảo vệ phải dùng kiểm soát truy cập thích hợp. Nếu cần loại URL khỏi kết quả tìm kiếm, phải chọn phương pháp phù hợp với khả năng crawler truy cập và đọc chỉ thị noindex; trang bị chặn trước khi crawler đọc được noindex có thể không được xử lý như dự định.

## 9. Kiểm tra redirect theo IP, quốc gia và ngôn ngữ

Redirect tự động có thể khiến crawler không bao giờ đến được URL locale mà doanh nghiệp muốn lập chỉ mục.

### 9.1. Các dạng redirect rủi ro

- IP ở Việt Nam chuyển mọi trang sang /vi-vn/.
- IP ở Mỹ chuyển mọi trang sang /en-us/.
- URL tiếng Đức bị redirect về tiếng Anh nếu không có cookie.
- Trang chọn quốc gia chuyển về trang chủ thay vì trang tương ứng.
- Redirect HTTP/HTTPS hoặc www kết hợp với locale redirect tạo vòng lặp.
- Redirect phụ thuộc cookie khiến crawler và người dùng mới nhận đích khác nhau.

### 9.2. Vì sao redirect theo IP có thể làm mất phiên bản?

Crawler có thể xuất phát từ quốc gia khác với thị trường của URL. Nếu /vi-vn/product/ tự động chuyển sang /en-us/product/ vì IP crawler ở Mỹ, Google có thể không lấy được phiên bản tiếng Việt tại URL đó.

### 9.3. Cách triển khai thân thiện hơn

- Giữ URL locale ổn định.
- Cho phép người dùng chọn ngôn ngữ hoặc thị trường.
- Hiển thị gợi ý thay vì ép chuyển.
- Nếu có redirect, bảo đảm không tạo vòng lặp và không làm URL locale không thể truy cập.
- Giữ link nội bộ dẫn đến đúng phiên bản.
- Kiểm tra redirect từ nhiều quốc gia và không cookie.

### 9.4. Redirect không thay thế hreflang

Redirect đưa request từ URL này sang URL khác. Hreflang mô tả quan hệ giữa các phiên bản. Không dùng redirect động để thay thế toàn bộ hệ thống phiên bản locale.

## 10. Robots.txt, meta robots và giới hạn truy cập

Ba cơ chế này có vai trò khác nhau.

| Cơ chế | Mục đích | Điều cần nhớ |
|---|---|---|
| robots.txt | Hướng dẫn crawler URL nào không nên crawl | Không phải cơ chế bảo mật và không bảo đảm URL biến mất khỏi kết quả |
| meta robots/noindex | Chỉ thị về lập chỉ mục khi crawler đọc được trang | Trang cần được crawl để crawler đọc noindex |
| Authentication/authorization | Bảo vệ nội dung khỏi người không có quyền | Dùng cho nội dung thực sự riêng tư hoặc bị giới hạn |

### 10.1. Kiểm tra robots ở từng host

Mỗi hostname có robots.txt riêng. Nếu các locale dùng subdomain khác nhau, cần kiểm tra robots của từng subdomain. Nếu dùng subdirectory trên cùng host, quy tắc ở robots.txt gốc có thể áp dụng theo path.

### 10.2. Đồng nhất quy tắc giữa các locale

Nếu các phiên bản có cùng chính sách crawl, hãy bảo đảm robots.txt và meta robots nhất quán. Tránh để bản tiếng Việt được index nhưng bản tiếng Anh vô tình có noindex do template mặc định.

### 10.3. Không chặn tài nguyên cần render

Nếu CSS, JS hoặc API quan trọng bị chặn, crawler có thể không hiểu nội dung được hiển thị. Kiểm tra tài nguyên cần thiết trên từng phiên bản.

### 10.4. Không dùng robots.txt để che nội dung nhạy cảm

Robots.txt công khai và không ngăn người khác truy cập URL. Dùng xác thực, phân quyền hoặc cơ chế bảo vệ phù hợp cho nội dung riêng tư.

## 11. Hiểu các mã phản hồi khi crawler bị giới hạn

Mã HTTP và nội dung body giúp phân biệt lỗi mạng với lỗi chính sách.

| Phản hồi | Ý nghĩa thường gặp | Tác động cần xem xét |
|---|---|---|
| 200 | Request được phục vụ | Kiểm tra body có đúng nội dung hay chỉ là challenge |
| 301/308 | Redirect lâu dài | Kiểm tra đích có đúng locale và không tạo vòng lặp |
| 302/307 | Redirect tạm thời | Kiểm tra redirect theo IP/cookie/ngôn ngữ |
| 401 | Cần xác thực | Nội dung không công khai với crawler |
| 403 | Bị từ chối truy cập | Kiểm tra WAF, firewall, quyền và geo rule |
| 404 | Không tìm thấy URL | Kiểm tra URL locale và routing |
| 410 | Nội dung đã bị gỡ | Phù hợp khi trang thực sự bị loại bỏ |
| 429 | Quá nhiều request | Kiểm tra rate limit và bot protection |
| 5xx | Máy chủ hoặc dịch vụ gặp lỗi | Kiểm tra tải, backend, CDN và API |

### 11.1. HTTP 200 không đủ để kết luận crawl thành công

Một trang có thể trả 200 nhưng body chứa:
- CAPTCHA.
- Trang chọn quốc gia không có link.
- Thông báo bị chặn.
- Nội dung rỗng.
- Trang lỗi ứng dụng.
- Nội dung của locale khác.

Cần kiểm tra response body và rendered content.

### 11.2. 403 và 429 cần xác định nguồn trả

403 có thể đến từ CDN, WAF, máy chủ hoặc ứng dụng. 429 có thể đến từ rate limit ở edge hoặc API. Ghi lại request ID, rule ID và timestamp để tìm đúng lớp.

### 11.3. 5xx lặp lại có thể ảnh hưởng crawl

Nếu server thường xuyên trả 5xx hoặc timeout cho crawler, khả năng truy cập và cập nhật nội dung có thể giảm. Cần kiểm tra cả HTML lẫn API và tài nguyên phụ.

## 12. Kiểm tra cache và biến thể response

Geo routing thường dùng header hoặc metadata từ CDN để chọn locale. Nếu cache không phân biệt đúng biến thể, một người dùng hoặc crawler có thể nhận nội dung dành cho quốc gia khác.

### 12.1. Cache key cần phản ánh biến thể thực sự

Nếu cùng URL cố ý trả nội dung theo một header hoặc cookie, cache phải phân biệt biến thể đó. Tuy nhiên, dùng IP để thay nội dung trên cùng URL vẫn khiến việc crawl và index khó dự đoán. URL riêng vẫn là phương án ổn định hơn.

### 12.2. Vary header

Nếu response thực sự thay đổi theo Accept-Language, header Vary có thể giúp cache phân biệt request theo header đó. Nhưng Googlebot không gửi Accept-Language theo tài liệu locale-adaptive, nên Vary không giúp crawler tự khám phá mọi phiên bản. Nó cũng không thay thế URL riêng và hreflang.

### 12.3. Kiểm tra cache sau khi đổi locale

Thực hiện:
- Request từ nhiều quốc gia.
- Request với cookie và không cookie.
- Request lần đầu và lần lặp.
- Kiểm tra Age, Cache-Control, Vary và header CDN nếu có.
- Kiểm tra body hoặc dấu nhận diện locale.
- Purge cache sau khi sửa rule hoặc nội dung.

### 12.4. Không cache nhầm trang chặn

Một response 403 hoặc challenge bị cache sai có thể khiến nhiều request tiếp theo bị chặn dù rule gốc đã được sửa. Kiểm tra cache status và thời gian tồn tại của response.

## 13. Kiểm tra tài nguyên và API theo từng phiên bản

Một số website chỉ trả shell HTML ban đầu; nội dung chính được tải qua API. Nếu API có geo restriction riêng, crawler có thể nhìn thấy trang thiếu nội dung.

### 13.1. Danh sách tài nguyên cần kiểm tra

- API sản phẩm.
- API danh mục.
- API giá và tồn kho.
- API nội dung CMS.
- API bản dịch.
- CSS/JS.
- Ảnh và video.
- Tệp cấu hình locale.
- Dữ liệu đánh giá hoặc thông tin địa điểm.

### 13.2. Phân biệt lỗi render và lỗi index

Nếu HTML nguồn có nội dung nhưng rendered page thiếu, hãy kiểm tra JavaScript và API. Nếu rendered page đúng nhưng URL không được index, cần kiểm tra thêm canonical, robots, chất lượng nội dung và tín hiệu khám phá.

### 13.3. Không phụ thuộc cookie để tải nội dung cốt lõi

Nếu người dùng chỉ thấy nội dung sau khi chấp nhận cookie hoặc chọn quốc gia, crawler có thể không nhận được dữ liệu. Nội dung chính cần truy cập được mà không cần thao tác tương tác không cần thiết.

### 13.4. Kiểm tra ngôn ngữ trong API

API phải trả đúng locale theo URL hoặc cấu hình ổn định. Tránh để URL /vi-vn/ nhưng API trả dữ liệu tiếng Anh do cookie hoặc IP của request API khác với request HTML.

## 14. Xác minh request thực sự đến từ crawler

Không nên tin một request chỉ vì user-agent ghi Googlebot hoặc Bingbot. User-agent có thể bị giả mạo.

### 14.1. Googlebot

Google cung cấp hai cách xác minh:
- Reverse DNS lookup địa chỉ IP nguồn, sau đó forward lookup hostname để xác nhận trả lại cùng IP.
- Đối chiếu IP với danh sách dải IP crawler chính thức của Google.

Google phân biệt common crawlers, special-case crawlers và user-triggered fetchers. Không nên coi mọi request từ một dịch vụ Google là Googlebot dùng cho Search.

### 14.2. Bingbot

Bing cung cấp công cụ Verify Bingbot và hướng dẫn xác minh bằng reverse DNS rồi forward DNS. Hostname reverse DNS hợp lệ của Bingbot kết thúc bằng search.msn.com. Không dùng một danh sách IP cứng tự lưu lâu dài nếu nhà cung cấp có thể thay đổi dải địa chỉ.

### 14.3. Không xác minh bằng user-agent đơn thuần

Request giả mạo có thể dùng chuỗi user-agent hợp lệ. Nếu allowlist chỉ dựa trên chuỗi này, website có thể mở cửa cho bot không đáng tin. Nếu block dựa trên chuỗi sai, crawler thật cũng có thể bị chặn.

### 14.4. Không thực hiện DNS lookup nặng trên mọi request

Với lưu lượng lớn, nên dùng danh sách IP chính thức hoặc cơ chế xác minh có cache và cập nhật. Reverse/forward DNS cho từng request có thể tăng độ trễ và tạo tải không cần thiết.

## 15. Cách đọc access log để tìm lỗi theo quốc gia

Access log là bằng chứng quan trọng nhất về request mà máy chủ đã nhận. Log nên đủ thông tin để kết nối request với quyết định của CDN/WAF và response cuối.

### 15.1. Trường log nên có

- Timestamp có timezone.
- Client IP sau khi xử lý trusted proxy đúng cách.
- User-agent.
- Request method và URL.
- Hostname.
- HTTP status.
- Redirect location.
- Response bytes.
- Request ID hoặc trace ID.
- Country/region do CDN xác định.
- WAF rule ID/action.
- Cache status.
- Upstream status.
- Response time.
- Locale hoặc language marker nếu có.

Không lưu dữ liệu cá nhân không cần thiết. Log cần tuân thủ chính sách lưu trữ và quyền riêng tư.

### 15.2. Cẩn thận với IP sau proxy

Nếu website nằm sau CDN hoặc load balancer, địa chỉ kết nối trực tiếp đến origin có thể là IP của proxy. Chỉ tin header chuyển tiếp IP từ proxy được cấu hình tin cậy. Không để client tự gửi header X-Forwarded-For rồi dùng giá trị đó làm cơ sở chặn/mở truy cập.

### 15.3. Nhóm log theo URL locale

Tạo báo cáo theo:
- /vi-vn/
- /en-us/
- /en-sg/
- /de-de/

So sánh request của trình duyệt, crawler đã xác minh và các quốc gia. Tìm tỷ lệ 403, 429, 5xx, redirect và challenge theo từng path.

### 15.4. Dùng response marker để nhận diện locale

Trong môi trường kiểm thử, có thể thêm một dấu nhận diện không nhạy cảm như locale code hoặc content version vào log. Khi so sánh, biết response body thuộc phiên bản nào mà không cần lưu toàn bộ nội dung trang.

## 16. Quy trình kiểm tra từ góc nhìn người dùng và crawler

Không nên dựa vào một lần kiểm tra từ máy của đội SEO. Cần kiểm tra từ nhiều vị trí và với điều kiện request khác nhau.

### 16.1. Kiểm tra bằng trình duyệt thật

Từ từng thị trường:
- Mở URL locale trực tiếp.
- Mở bằng cửa sổ riêng tư.
- Xóa cookie hoặc dùng profile sạch.
- Thử ngôn ngữ trình duyệt khác.
- Thử mạng di động và mạng cố định nếu cần.
- Chọn lại locale bằng liên kết.
- Kiểm tra trang sản phẩm, danh mục và chính sách.

### 16.2. Kiểm tra từ nhiều điểm mạng

Dùng máy kiểm thử hoặc dịch vụ synthetic monitoring có egress ở các quốc gia liên quan. Ghi rõ vị trí egress và thời gian. Không chỉ thay header X-Forwarded-For từ máy tại một quốc gia rồi kết luận đã mô phỏng được GeoIP của CDN; header này chỉ có ý nghĩa khi được gửi từ proxy đáng tin và được hệ thống cấu hình đúng.

### 16.3. Kiểm tra bằng HTTP client

Có thể dùng curl để xem status và header:

~~~bash
curl -sS -D - -o /dev/null https://www.example.com/vi-vn/san-pham/
~~~

Lệnh trên cho biết response header từ vị trí mạng đang chạy lệnh. Có thể dùng thêm header Accept-Language để kiểm tra hành vi của ứng dụng:

~~~bash
curl -sS -H "Accept-Language: vi-VN,vi;q=0.9" -D - -o /dev/null https://www.example.com/
~~~

Đây là mô phỏng request có header ngôn ngữ, không phải request thật của Googlebot.

### 16.4. User-agent giả lập không chứng minh crawler thật được phép

Có thể mô phỏng user-agent để phát hiện rule dựa trên chuỗi UA, nhưng kết quả không xác minh danh tính crawler:

~~~bash
curl -sS -A "Googlebot" -D - -o /dev/null https://www.example.com/vi-vn/san-pham/
~~~

Nếu lệnh này trả 200, chỉ chứng minh request giả lập được phục vụ trong điều kiện mạng hiện tại. Muốn xác nhận crawler thật, đối chiếu IP trong log bằng phương pháp chính thức.

## 17. Dùng Search Console kiểm tra khả năng truy cập

Search Console giúp kiểm tra cách Google nhìn thấy một URL, nhưng cần kết hợp với log máy chủ và thử nghiệm từ các quốc gia.

### 17.1. URL Inspection

Với từng URL locale:
- Kiểm tra URL có được Google biết đến không.
- Xem trạng thái lập chỉ mục.
- Kiểm tra canonical Google chọn.
- Chạy Live Test nếu có thể.
- Xem kết quả fetch và tài nguyên.
- So sánh nội dung được Google nhận với nội dung dự kiến.

Live Test là một phép kiểm tra tại thời điểm thực hiện, không bảo đảm URL sẽ được lập chỉ mục hoặc xếp hạng.

### 17.2. Page indexing report

Tìm các nhóm vấn đề:
- Crawled - currently not indexed.
- Discovered - currently not indexed.
- Blocked by robots.txt.
- Excluded by noindex.
- Page with redirect.
- Server error.
- Access denied hoặc các lỗi truy cập được báo cáo.

Tên nhóm và giao diện báo cáo có thể thay đổi. Hãy đọc lý do cụ thể trong Search Console.

### 17.3. Crawl Stats

Kiểm tra:
- Tổng số request crawl.
- Phân nhóm theo response code.
- Host status.
- Loại file.
- Mục đích crawl.
- Thời gian phản hồi.
- Các đợt tăng lỗi.

Nếu có nhiều host locale, kiểm tra từng host. Với subdirectory, lọc log hoặc dữ liệu URL để phân tích theo path vì báo cáo có thể không tách mọi locale như mong muốn.

### 17.4. So sánh URL tương đương

Chọn một trang sản phẩm có phiên bản Việt, Anh và Đức. Kiểm tra từng URL riêng. Không chỉ kiểm tra trang chủ rồi suy ra toàn bộ site locale đều truy cập được.

## 18. Kiểm tra crawler của Bing và công cụ tìm kiếm khác

Không áp dụng máy móc quy tắc xác minh Googlebot cho Bingbot hoặc crawler khác.

### 18.1. Bingbot

Dùng:
- Bing Webmaster Tools.
- URL Inspection hoặc công cụ kiểm tra URL hiện có.
- Crawl Information và Crawl Error Alerts.
- Verify Bingbot.
- Reverse DNS và forward DNS.
- Log máy chủ theo response code.

Bing hướng dẫn kiểm tra hostname reverse DNS kết thúc bằng search.msn.com và xác nhận forward DNS quay lại đúng IP.

### 18.2. Không dùng danh sách IP cũ làm allowlist vĩnh viễn

Dải IP crawler có thể thay đổi. Nếu dùng allowlist, cần có cơ chế cập nhật theo tài liệu chính thức của từng nhà cung cấp. Theo dõi 403 và các lỗi crawl sau mỗi thay đổi WAF.

### 18.3. Các crawler khác

Mỗi công cụ tìm kiếm hoặc nền tảng có:
- User-agent riêng.
- Cơ chế xác minh riêng.
- Quy tắc robots riêng.
- Dải IP hoặc DNS riêng.
- Tần suất crawl và mục đích khác nhau.

Chỉ mở truy cập cho crawler mà doanh nghiệp có lý do hỗ trợ. Không cho phép mọi bot hoặc mọi ASN chỉ vì muốn tăng crawl.

## 19. Ma trận kiểm thử theo quốc gia và phiên bản

Một ma trận giúp đội SEO, developer và security cùng nhìn một trạng thái thống nhất.

| URL | Người dùng VN | Người dùng US | Googlebot từ US | Googlebot geo-distributed | Kỳ vọng |
|---|---|---|---|---|---|
| /vi-vn/ | Tiếng Việt | Tiếng Việt hoặc gợi ý chuyển | Tiếng Việt | Tiếng Việt | URL locale ổn định nếu được phép truy cập |
| /en-us/ | Tiếng Anh | Tiếng Anh | Tiếng Anh | Tiếng Anh | URL locale ổn định nếu được phép truy cập |
| /de-de/ | Tiếng Đức | Tiếng Đức | Tiếng Đức | Tiếng Đức | URL locale ổn định nếu được phép truy cập |
| /restricted/ | Theo quyền | Theo quyền | Theo vị trí crawler và chính sách | Theo vị trí crawler và chính sách | Không vượt giới hạn pháp lý |

Bảng này giả định các URL locale công khai. Nếu có hạn chế pháp lý, response phải tuân thủ chính sách truy cập theo từng khu vực và được ghi rõ trong ma trận.

### 19.1. Các cột nên thêm vào bảng kiểm thử

- Thời điểm.
- Điểm egress.
- IP nguồn.
- Bot đã xác minh hay chưa.
- User-agent.
- Cookie state.
- Accept-Language.
- Status code.
- Redirect chain.
- Locale marker.
- WAF action.
- Cache status.
- Kết quả render.
- Người kiểm tra.

### 19.2. Tiêu chí PASS

Một URL locale công khai được xem là đạt kiểm tra truy cập khi:
- DNS phân giải đúng.
- TLS hoạt động.
- Không bị chặn bởi rule ngoài ý muốn.
- Response ổn định.
- Nội dung đúng locale.
- Tài nguyên quan trọng tải được.
- Không có redirect loop.
- Không yêu cầu cookie hoặc challenge để lấy nội dung chính.
- Robots và canonical phù hợp.
- Hreflang tham chiếu đúng các phiên bản.

## 20. Ví dụ chẩn đoán: WAF chặn Googlebot có IP tại Mỹ

Một website bán hàng tại Việt Nam dùng CDN với rule chỉ cho phép request từ Việt Nam và một số quốc gia Đông Nam Á. Người dùng tại Việt Nam truy cập bình thường. URL /vi-vn/may-loc-khong-khi/ trả 403 khi request đến từ một IP Googlebot ở Mỹ.

### 20.1. Dấu hiệu

- Browser tại Việt Nam nhận 200.
- Request crawler xác minh được từ Mỹ nhận 403.
- WAF log ghi rule country restriction.
- URL Inspection báo không fetch được hoặc phản hồi truy cập bị từ chối.
- Một số lượt crawl từ IP ngoài Mỹ có thể thành công, nhưng không ổn định.

### 20.2. Phân tích

Cần hỏi URL này có thực sự bị cấm truy cập từ Mỹ không. Nếu trang sản phẩm là nội dung công khai và không có yêu cầu pháp lý chặn Mỹ, rule đang rộng hơn mục đích kinh doanh.

### 20.3. Hướng xử lý

- Thu hẹp rule địa lý vào tài nguyên hoặc giao dịch thật sự cần giới hạn.
- Cho phép URL nội dung công khai được truy cập theo chính sách đã định.
- Xác minh crawler bằng IP/DNS chính thức nếu cần áp dụng rule bot.
- Không chỉ allowlist một IP Googlebot đơn lẻ.
- Kiểm tra cả CSS, JS, API và ảnh.
- Purge cache lỗi nếu response 403 đã bị cache.
- Chạy lại URL Inspection và theo dõi log.

### 20.4. Kiểm chứng

So sánh request trước và sau khi thay đổi:
- Status code.
- WAF rule.
- Response body.
- Locale marker.
- Rendered page.
- Tình trạng crawl trong Search Console.

Không kết luận thành công chỉ vì trang mở được trên trình duyệt của đội SEO.

## 21. Ví dụ chẩn đoán: URL locale bị chuyển hướng theo IP

Một website có ba phiên bản /vi-vn/, /en-us/ và /de-de/. Ứng dụng có middleware tự chuyển người dùng sang locale dựa trên GeoIP.

### 21.1. Hiện tượng

Googlebot từ Mỹ truy cập /vi-vn/san-pham/ nhưng nhận redirect 302 sang /en-us/product/. Trang tiếng Việt vẫn mở được khi người dùng Việt Nam truy cập trực tiếp, nhưng crawler không nhận được nội dung đó.

### 21.2. Nguyên nhân

Middleware áp dụng định tuyến theo IP cho mọi URL, bao gồm cả URL locale đã xác định rõ. Cùng một URL không còn ổn định theo nội dung dự kiến.

### 21.3. Hướng xử lý

- Không tự động đổi locale của URL đã chỉ định.
- Giữ /vi-vn/ luôn trả nội dung tiếng Việt.
- Đặt liên kết chọn ngôn ngữ rõ ràng.
- Chỉ dùng GeoIP để gợi ý phiên bản nếu cần.
- Kiểm tra hreflang và canonical.
- Kiểm tra redirect ở middleware, CDN và cache.

### 21.4. Kiểm chứng

Dùng nhiều điểm egress truy cập trực tiếp cùng một URL. URL /vi-vn/ phải trả nội dung tiếng Việt ổn định, /en-us/ phải trả tiếng Anh và /de-de/ phải trả tiếng Đức, trừ trường hợp có giới hạn truy cập thực sự được áp dụng.

## 22. Ví dụ chẩn đoán: HTML mở được nhưng API bị chặn

Một website đa ngôn ngữ trả HTML 200 cho mọi quốc gia. Tuy nhiên, API danh mục sản phẩm chỉ cho phép IP Việt Nam. Googlebot ở Mỹ tải shell HTML nhưng không lấy được dữ liệu sản phẩm.

### 22.1. Dấu hiệu

- View-source chỉ có khung trang.
- Rendered HTML thiếu tên sản phẩm và thông số.
- Browser tại Việt Nam hiển thị đầy đủ.
- Request API từ ngoài Việt Nam nhận 403.
- Log WAF ghi rule geo restriction trên endpoint API.

### 22.2. Hướng xử lý

- Xác định API có chứa dữ liệu công khai hay dữ liệu riêng.
- Nếu là dữ liệu công khai, điều chỉnh quyền truy cập theo chính sách phù hợp.
- Nếu dữ liệu thực sự bị giới hạn, tạo nội dung công khai phù hợp và không phụ thuộc API bị chặn.
- Kiểm tra JavaScript và tài nguyên phụ.
- Kiểm tra cache theo locale.
- Dùng URL Inspection để xem rendered result.

### 22.3. Kết luận

Không thể kết luận crawler truy cập tốt chỉ từ status 200 của HTML. Cần kiểm tra cả dữ liệu mà trang phụ thuộc để hiển thị nội dung chính.

## 23. Quy trình xử lý sự cố theo thứ tự

Khi phát hiện một locale không được crawl hoặc được crawl sai, thực hiện theo trình tự:

1. Xác định URL và locale bị ảnh hưởng.
2. Xác nhận URL có được phép công khai ở quốc gia nguồn request hay không.
3. Kiểm tra DNS và TLS.
4. Xem access log và CDN/WAF log.
5. Xác minh crawler nếu request được nhận diện là bot.
6. Ghi status, redirect, response body và rule ID.
7. Kiểm tra robots.txt và meta robots.
8. Kiểm tra API, CSS, JS, ảnh và các tài nguyên phụ.
9. Kiểm tra GeoIP redirect và cookie.
10. Kiểm tra cache key, Vary và cache status.
11. Kiểm tra URL Inspection và Crawl Stats.
12. Sửa rule hoặc routing ở đúng lớp.
13. Kiểm tra lại từ nhiều quốc gia và với crawler đã xác minh.
14. Theo dõi log và Search Console sau khi thay đổi.

### 23.1. Ưu tiên theo phạm vi ảnh hưởng

Ưu tiên cao:
- Tất cả URL locale bị 403/5xx.
- Redirect loop.
- Trang chính hoặc API quan trọng bị chặn.
- Nội dung nhạy cảm bị lộ do ngoại lệ crawler.
- Cache trả sai phiên bản trên diện rộng.

Ưu tiên tiếp:
- Một nhóm URL bị ảnh hưởng.
- Một số ảnh hoặc tài nguyên phụ bị chặn.
- Hreflang sai nhưng URL vẫn truy cập được.
- Một số request 429 không liên tục.

### 23.2. Không sửa đồng loạt khi chưa có bằng chứng

Tránh xóa toàn bộ WAF, tắt bot protection hoặc mở mọi quốc gia khi chưa biết rule gây lỗi. Hãy tìm request cụ thể, rule ID và path bị ảnh hưởng rồi sửa phạm vi nhỏ nhất phù hợp.

## 24. Checklist kiểm tra giới hạn IP và khu vực

### URL và phiên bản locale
- [ ] Mỗi phiên bản cần index có URL riêng.
- [ ] URL locale không đổi nội dung theo IP ngoài ý muốn.
- [ ] Không ép redirect chỉ dựa trên GeoIP.
- [ ] Có liên kết chọn ngôn ngữ/thị trường.
- [ ] Hreflang và canonical đúng.
- [ ] Sitemap và internal links dẫn đến đúng URL.

### CDN, WAF và firewall
- [ ] Đã kiểm tra rule country/region.
- [ ] Đã kiểm tra IP allowlist và ASN rule.
- [ ] Đã kiểm tra bot score, CAPTCHA và challenge.
- [ ] Đã kiểm tra rate limiting.
- [ ] Đã kiểm tra rule áp dụng cho HTML, API và media.
- [ ] Có cách xác minh crawler chính thức.
- [ ] Không allowlist chỉ dựa trên user-agent.
- [ ] Không mở ngoại lệ vượt giới hạn pháp lý.

### HTTP và rendering
- [ ] URL trả status code dự kiến.
- [ ] Không có 403/429/5xx ngoài ý muốn.
- [ ] Không có redirect loop.
- [ ] HTTP 200 trả nội dung thật, không phải challenge.
- [ ] API và tài nguyên quan trọng tải được.
- [ ] Trang render đúng locale.
- [ ] Cache không trả nhầm phiên bản.
- [ ] Robots và noindex nhất quán.

### Log và kiểm thử
- [ ] Log có timestamp, IP, UA, URL và status.
- [ ] Có request ID và WAF rule ID.
- [ ] IP sau proxy được xử lý từ trusted proxy.
- [ ] Crawler được xác minh bằng DNS/IP chính thức.
- [ ] Đã thử từ nhiều điểm egress.
- [ ] Đã thử cookie/no-cookie và Accept-Language khác nhau.
- [ ] Đã chạy URL Inspection.
- [ ] Đã kiểm tra Crawl Stats và crawl errors.
- [ ] Có người phụ trách và thời điểm kiểm tra lại.

## 25. Tài liệu tham khảo chính thức

- [Google Search Central – Managing multi-regional and multilingual sites](https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites): URL locale, hreflang, tránh phụ thuộc IP và chuyển hướng ngôn ngữ tự động.
- [Google Search Central – How Google crawls locale-adaptive pages](https://developers.google.com/search/docs/specialty/international/locale-adaptive-pages): hành vi crawl với IP và Accept-Language, geo-distributed crawling và cách xử lý theo quốc gia.
- [Google Crawling Infrastructure – Verify requests from Google crawlers and fetchers](https://developers.google.com/crawling/docs/crawlers-fetchers/verify-google-requests): xác minh crawler bằng reverse/forward DNS hoặc dải IP chính thức.
- [Google Search Central – Googlebot](https://developers.google.com/search/docs/crawling-indexing/googlebot): cách Googlebot truy cập và những khác biệt giữa crawl, index và chặn truy cập.
- [Google Search Console – Crawl Stats report](https://support.google.com/webmasters/answer/9679690): kiểm tra hoạt động crawl và phản hồi máy chủ.
- [Google Search Console – URL Inspection tool](https://support.google.com/webmasters/answer/9012289): kiểm tra cách Google truy cập và xử lý một URL.
- [Bing Webmaster Tools – Verifying Bingbot](https://www.bing.com/webmasters/help/how-to-verify-bingbot-3905dc26): xác minh Bingbot bằng reverse và forward DNS.
- [Bing Webmaster Tools – Verify Bingbot](https://www.bing.com/webmasters/help/verify-bingbot-2195837f): công cụ xác minh địa chỉ IP crawler.
- [Bing Webmaster Tools – Crawl Error Alerts](https://www.bing.com/webmasters/help/crawl-error-alerts-e29a3f3e): giải thích các lỗi crawl như 403, 5xx và vấn đề DNS.

Giới hạn IP và khu vực có thể làm crawler không truy cập được một phiên bản, nhưng không phải mọi giới hạn đều sai. Cần phân biệt nội dung công khai với nội dung bị giới hạn hợp pháp, xác minh request crawler, đọc log ở đúng lớp và kiểm tra từng URL locale. Với website đa ngôn ngữ, URL riêng, hreflang và liên kết rõ ràng giúp công cụ tìm kiếm khám phá các phiên bản ổn định hơn so với việc phụ thuộc vào GeoIP, cookie hoặc redirect tự động.
