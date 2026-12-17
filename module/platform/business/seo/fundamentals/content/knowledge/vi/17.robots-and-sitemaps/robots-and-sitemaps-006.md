# Phân biệt nofollow trong meta robots hoặc X-Robots-Tag với rel=nofollow cấp liên kết

Trong SEO kỹ thuật, từ nofollow xuất hiện ở nhiều vị trí nhưng không phải lúc nào cũng có cùng phạm vi. Một trang có thể khai báo nofollow trong thẻ meta robots hoặc HTTP header X-Robots-Tag; một liên kết riêng lẻ cũng có thể mang thuộc tính rel="nofollow". Cả hai cách đều liên quan đến việc công cụ tìm kiếm xử lý liên kết, nhưng một cách áp dụng ở phạm vi toàn trang, cách còn lại áp dụng cho đúng liên kết được đánh dấu.

Nếu nhầm lẫn hai phạm vi, đội ngũ có thể vô tình ảnh hưởng đến tất cả liên kết trên trang khi chỉ muốn xử lý một liên kết quảng cáo, hoặc thêm rel="nofollow" vào một link rồi kỳ vọng toàn bộ trang sẽ không được crawl. Tương tự, nofollow không đồng nghĩa với noindex, và robots.txt không phải cách thay thế cho hai chỉ thị này.

Bài học tập trung vào cách đọc, lựa chọn, triển khai và kiểm tra ba dạng khai báo:

- nofollow trong meta robots: chỉ thị ở cấp trang trong HTML.
- X-Robots-Tag: nofollow: chỉ thị ở cấp tài nguyên trong HTTP response header.
- rel="nofollow": thuộc tính ở cấp một liên kết cụ thể.

Sau bài học này, người học có thể:

- Phân biệt phạm vi áp dụng của page-level nofollow và link-level nofollow.
- Nhận diện cú pháp meta robots, X-Robots-Tag và thuộc tính rel trong HTML.
- Chọn đúng cơ chế cho trang HTML, tài liệu PDF và liên kết trả phí hoặc nội dung do người dùng tạo.
- Phân biệt nofollow với noindex, robots.txt và các thuộc tính sponsored/ugc.
- Hiểu giới hạn của nofollow đối với crawl, index và tín hiệu liên kết.
- Kiểm tra chỉ thị trong HTML, HTTP header, rendered DOM và Search Console.
- Tránh các lỗi phổ biến như dùng nofollow để bảo vệ dữ liệu hoặc chặn lập chỉ mục.

## 1. Ba vị trí có thể xuất hiện nofollow

### Nofollow ở cấp trang trong meta robots

Thẻ meta robots nên được đặt trong phần head của tài liệu HTML. Khi khai báo nofollow, chỉ thị áp dụng cho các liên kết trên trang đó:

~~~html
<head>
  <meta name="robots" content="nofollow">
</head>
~~~

Đây là page-level directive (chỉ thị cấp trang). Trong tài liệu của Google, quy tắc nofollow ở cấp trang được mô tả là “không theo các liên kết trên trang này”. Nó áp dụng cho toàn bộ liên kết trên trang, không chỉ một đường dẫn riêng lẻ. Google Search có thể đọc meta robots ngay cả khi thẻ nằm trong body, nhưng đặt trong head vẫn là cách triển khai rõ ràng và phù hợp cấu trúc HTML.

Có thể khai báo rõ hơn:

~~~html
<meta name="robots" content="index, nofollow">
~~~

Trong đó index nói về việc lập chỉ mục trang, còn nofollow nói về việc theo các liên kết trên trang. Index thường là mặc định nên không cần thêm nếu không có lý do cụ thể. Chỉ thị nofollow không có nghĩa trang không được index.

### Nofollow ở cấp tài nguyên trong X-Robots-Tag

X-Robots-Tag là HTTP response header. Nó có thể truyền các chỉ thị robots cho tài nguyên mà máy chủ trả về:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
X-Robots-Tag: nofollow
~~~

Về phạm vi, X-Robots-Tag: nofollow là chỉ thị cấp tài nguyên/trang được trả về, tương tự nofollow trong meta robots. Khác biệt quan trọng là header được gửi ở tầng HTTP nên có thể dùng cho tài nguyên không phải HTML, chẳng hạn PDF hoặc hình ảnh, nơi không thể chèn thẻ meta HTML.

Ví dụ với tài liệu PDF:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
X-Robots-Tag: noindex, nofollow
~~~

Header chỉ có tác dụng khi crawler có thể yêu cầu và đọc response. Nếu robots.txt chặn crawler truy cập URL, crawler có thể không nhận được header để xử lý.

### Nofollow ở cấp một liên kết bằng rel

Thuộc tính rel nằm trên thẻ liên kết HTML và áp dụng cho chính liên kết đó:

~~~html
<a href="https://partner.example/review" rel="nofollow">
  Xem trang đối tác
</a>
~~~

Đây là link-level attribute (thuộc tính cấp liên kết). Những liên kết khác trên cùng trang không bị đánh dấu bởi thuộc tính này. Trang vẫn có thể có các liên kết nội bộ bình thường, liên kết ngoài bình thường và các liên kết có rel khác.

### Bảng so sánh nhanh

| Cách khai báo | Vị trí | Phạm vi | Ví dụ sử dụng |
|---|---|---|---|
| Meta robots nofollow | HTML head | Các liên kết trên toàn trang | Trang có nhiều liên kết mà chủ website không muốn xác nhận việc theo liên kết ở cấp trang |
| X-Robots-Tag: nofollow | HTTP response header | Các liên kết trên tài nguyên được trả về | Áp dụng chỉ thị robots cho PDF hoặc tài nguyên không phải HTML; cũng có thể áp dụng cho HTML |
| rel="nofollow" | Thẻ a cụ thể | Chỉ liên kết được đánh dấu | Một liên kết ngoài không được xác nhận hoặc không muốn truyền tín hiệu liên kết theo cách thông thường |

Điểm cần nhớ: meta robots và X-Robots-Tag đặt chỉ thị ở cấp trang/tài nguyên; rel="nofollow" đặt thuộc tính ở cấp một link.

## 2. Phân biệt phạm vi trang và phạm vi liên kết

Giả sử một bài viết có bốn liên kết:

~~~html
<a href="/danh-muc/may-loc-nuoc/">Danh mục máy lọc nước</a>
<a href="/huong-dan/chon-cong-suat/">Hướng dẫn chọn công suất</a>
<a href="https://advertiser.example/">Nhà tài trợ</a>
<a href="https://community.example/topic/123">Thảo luận cộng đồng</a>
~~~

Nếu thêm:

~~~html
<meta name="robots" content="nofollow">
~~~

thì chỉ thị nofollow được đặt ở cấp toàn trang và liên quan đến tất cả liên kết trên trang, bao gồm hai liên kết nội bộ và các liên kết ngoài. Người quản trị không thể dùng thẻ này để chỉ xử lý riêng liên kết nhà tài trợ.

Nếu chỉ muốn đánh dấu liên kết nhà tài trợ, có thể dùng thuộc tính phù hợp trên link đó:

~~~html
<a href="https://advertiser.example/" rel="sponsored">
  Nhà tài trợ
</a>
~~~

Các liên kết khác vẫn giữ thuộc tính và cách xử lý riêng.

### Bảng tình huống

| Tình huống | Phạm vi cần kiểm soát | Cơ chế thường phù hợp |
|---|---|---|
| Một link trả phí trong bài | Một liên kết | rel="sponsored"; có thể kết hợp nofollow nếu cần |
| Một link do người dùng đăng trong bình luận | Một liên kết | rel="ugc"; có thể kết hợp nofollow |
| Một link ngoài không được xác nhận | Một liên kết | rel="nofollow" |
| Muốn áp dụng nofollow cho các liên kết của toàn trang | Toàn bộ liên kết trên trang | Meta robots nofollow hoặc X-Robots-Tag nofollow |
| PDF không nên được index và không muốn crawler theo liên kết trong tài liệu | Tài nguyên PDF | X-Robots-Tag với các chỉ thị phù hợp |
| Trang phải không xuất hiện trong kết quả tìm kiếm | Trạng thái index của trang | noindex khi crawler có thể đọc chỉ thị |

Không chọn cơ chế chỉ dựa trên tên gọi. Hãy xác định rõ đối tượng cần kiểm soát là trang, tài nguyên hay một liên kết.

## 3. Cách hoạt động của meta robots nofollow

### Vị trí và cú pháp

Thẻ meta robots nên nằm trong phần head của HTML:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="robots" content="nofollow">
  <title>Trang ví dụ</title>
</head>
<body>
  <a href="/huong-dan/">Hướng dẫn</a>
</body>
</html>
~~~

Giá trị name="robots" áp dụng chung cho crawler tuân theo chỉ thị robots. Google Search hỗ trợ các token user-agent như googlebot và googlebot-news; có thể nhắm đến một crawler cụ thể khi có yêu cầu rõ ràng:

~~~html
<meta name="googlebot" content="nofollow">
~~~

Chỉ dùng chỉ thị riêng cho crawler khi có yêu cầu rõ ràng. Nếu khai báo nhiều thẻ hoặc các chỉ thị mâu thuẫn, việc diễn giải có thể trở nên khó kiểm soát. Nên duy trì một nguồn cấu hình rõ ràng và kiểm tra HTML cuối cùng sau khi render.

### Phạm vi áp dụng

Meta robots nofollow áp dụng ở cấp trang. Nó không phải một thuộc tính được kế thừa sang mọi trang mà trang đó liên kết đến. Nếu trang A có meta nofollow và liên kết đến trang B, chỉ thị đó không tự động biến tất cả liên kết trên trang B thành nofollow.

Tương tự, nếu một trang khác C liên kết bình thường đến B, chỉ thị trên A không áp dụng lên liên kết từ C.

### Trang vẫn có thể được phát hiện từ nguồn khác

Nofollow ở cấp trang không phải cơ chế bảo vệ URL khỏi mọi hình thức khám phá. Một URL có thể được tìm thấy qua:

- Liên kết từ trang khác không mang nofollow.
- Sitemap XML.
- Backlink từ website bên ngoài.
- URL đã biết từ lần crawl trước hoặc nguồn dữ liệu khác.

Vì vậy, không nên kết luận rằng một trang đích chắc chắn không được khám phá chỉ vì một trang nguồn khai báo meta nofollow. Cũng không dùng chỉ thị này để bảo vệ nội dung riêng tư.

## 4. Cách hoạt động của X-Robots-Tag

### Chỉ thị nằm trong HTTP response header

Không cần sửa nội dung HTML để thêm X-Robots-Tag; máy chủ hoặc tầng phân phối nội dung có thể gửi header cùng response:

~~~http
X-Robots-Tag: nofollow
~~~

Có thể kết hợp nhiều chỉ thị:

~~~http
X-Robots-Tag: noindex, nofollow
~~~

Hoặc chỉ định crawler:

~~~http
X-Robots-Tag: googlebot: nofollow
~~~

Tên crawler và cú pháp cụ thể cần tuân theo tài liệu của công cụ tìm kiếm. Nếu áp dụng trên CDN, reverse proxy hoặc máy chủ, cần kiểm tra header cuối cùng mà client thực sự nhận được, không chỉ kiểm tra file cấu hình.

### Khi nào dùng X-Robots-Tag?

X-Robots-Tag hữu ích khi cần gửi chỉ thị robots cho:

- PDF và tài liệu tải xuống.
- Tệp hình ảnh hoặc tài nguyên có thể xuất hiện trong kết quả tìm kiếm.
- Tài nguyên không có phần head HTML để chèn meta robots.
- Nhóm URL được quản lý ở tầng máy chủ hoặc CDN.

Nó cũng có thể áp dụng cho HTML. Nếu trang đã có meta robots, nên tránh tạo ra các chỉ thị xung đột giữa HTML và header.

### Header áp dụng cho response, không phải quy tắc bảo mật

Header chỉ được crawler đọc khi crawler truy cập và nhận response. Nếu nội dung cần bảo vệ, phải dùng xác thực và kiểm soát truy cập ở máy chủ. noindex hoặc nofollow không ngăn người dùng truy cập URL công khai.

### Kiểm tra header

Có thể kiểm tra bằng công cụ mạng trong trình duyệt hoặc lệnh HTTP HEAD:

~~~bash
curl -I https://example.com/files/guide.pdf
~~~

Tìm header X-Robots-Tag trong response. Với redirect, cần kiểm tra cả response của URL ban đầu và response ở đích cuối. Một số công cụ hoặc máy chủ xử lý HEAD khác GET; khi có nghi vấn, kiểm tra response GET thực tế và xác minh bằng công cụ crawler.

## 5. Cách hoạt động của rel=nofollow

### Thuộc tính chỉ gắn với liên kết cụ thể

Ví dụ:

~~~html
<p>
  Tài liệu tham khảo:
  <a href="https://source.example/report" rel="nofollow">
    Báo cáo bên ngoài
  </a>
</p>
~~~

Thuộc tính rel mô tả quan hệ của liên kết với tài liệu đích. nofollow báo cho công cụ tìm kiếm rằng website không muốn xác nhận liên kết theo cách thông thường hoặc không muốn link được xử lý như một liên kết được biên tập xác nhận.

Nếu cùng trang có liên kết nội bộ:

~~~html
<a href="/dich-vu/">Dịch vụ</a>
<a href="/lien-he/">Liên hệ</a>
<a href="https://external.example/" rel="nofollow">Nguồn ngoài</a>
~~~

thì chỉ liên kết ngoài cuối cùng được gắn nofollow. Hai liên kết nội bộ đầu tiên không tự động nhận thuộc tính này.

### Nofollow là hint trong hệ thống Google

Google công bố thay đổi cách xử lý các thuộc tính rel vào năm 2019. Với mục đích xếp hạng, các thuộc tính này được xem là hint từ thời điểm công bố; với crawl và lập chỉ mục, cách xử lý dạng hint có hiệu lực từ ngày 01/03/2020. Vì vậy, rel="nofollow" là tín hiệu gợi ý để Google cân nhắc, không phải lệnh tuyệt đối trong mọi trường hợp. Google có thể dùng hoặc không dùng hint này tùy tình huống.

Do đó:

- Không thể bảo đảm URL đích sẽ không bao giờ được crawl.
- Không thể bảo đảm URL đích không được index.
- Không nên dựa vào rel=nofollow như biện pháp bảo mật.
- Không nên coi rel=nofollow là công cụ chính để điều khiển toàn bộ kiến trúc crawl nội bộ.

Các công cụ tìm kiếm khác có thể diễn giải thuộc tính theo chính sách riêng. Khi tối ưu cho nhiều công cụ, hãy kiểm tra tài liệu chính thức của từng nền tảng.

### Một liên kết không quyết định trạng thái của URL đích

URL đích có thể vẫn được khám phá từ liên kết khác, sitemap hoặc nguồn bên ngoài. Nếu cần ngăn URL xuất hiện trong kết quả tìm kiếm, phải xử lý trạng thái index của chính URL đó bằng chỉ thị phù hợp và bảo đảm crawler có thể đọc chỉ thị.

## 6. Phân biệt nofollow với noindex và robots.txt

Ba khái niệm này thường bị nhầm lẫn vì đều liên quan đến việc công cụ tìm kiếm xử lý trang.

| Cơ chế | Phạm vi | Mục tiêu | Điều không bảo đảm |
|---|---|---|---|
| nofollow trong meta robots/X-Robots-Tag | Cấp trang/tài nguyên | Chỉ dẫn xử lý các liên kết trên trang/tài nguyên | Không bảo đảm URL không được khám phá hoặc không được index |
| rel="nofollow" | Một liên kết | Đánh dấu link không được website xác nhận theo cách thông thường | Không bảo đảm URL đích không được crawl hoặc index |
| noindex | Cấp trang/tài nguyên | Yêu cầu không đưa URL vào chỉ mục của công cụ hỗ trợ chỉ thị | Không có tác dụng nếu crawler không thể đọc chỉ thị; không phải kiểm soát truy cập |
| robots.txt Disallow | URL hoặc mẫu đường dẫn | Hạn chế crawler truy cập URL | Không bảo đảm URL bị loại khỏi chỉ mục nếu URL được biết từ nguồn khác |

### Ví dụ: không muốn trang xuất hiện trong kết quả tìm kiếm

Nếu trang công khai nhưng không muốn được lập chỉ mục, có thể dùng:

~~~html
<meta name="robots" content="noindex">
~~~

Hoặc dùng header:

~~~http
X-Robots-Tag: noindex
~~~

Crawler cần truy cập được URL để đọc chỉ thị. Nếu đồng thời chặn URL trong robots.txt, crawler có thể không nhìn thấy noindex.

### Ví dụ: không muốn crawler truy cập một vùng

Robots.txt có thể hạn chế crawl:

~~~text
User-agent: *
Disallow: /private-search/
~~~

Đây không phải phương pháp bảo vệ dữ liệu riêng tư. Nội dung nhạy cảm cần xác thực, phân quyền và kiểm soát truy cập ở tầng ứng dụng/máy chủ.

### Ví dụ: chỉ muốn đánh dấu một liên kết ngoài

Nếu trang vẫn cần được index và các liên kết nội bộ vẫn cần hoạt động bình thường, đánh dấu riêng liên kết:

~~~html
<a href="https://partner.example/" rel="nofollow">
  Website đối tác
</a>
~~~

Không cần thêm meta robots nofollow cho toàn trang nếu chỉ có một liên kết cần đánh dấu.

## 7. Phân biệt nofollow, sponsored và ugc

Google hỗ trợ một số giá trị rel để mô tả loại quan hệ của liên kết:

- nofollow: đánh dấu liên kết mà website không muốn xác nhận theo cách thông thường.
- sponsored: dùng cho liên kết quảng cáo, tài trợ hoặc thỏa thuận thương mại.
- ugc: dùng cho liên kết xuất hiện trong nội dung do người dùng tạo, như bình luận hoặc bài đăng diễn đàn.

### Liên kết trả phí hoặc tài trợ

Với liên kết được trả tiền hoặc có thỏa thuận thương mại, giá trị phù hợp là sponsored:

~~~html
<a href="https://brand.example/product" rel="sponsored">
  Sản phẩm được tài trợ
</a>
~~~

Có thể kết hợp nhiều giá trị:

~~~html
<a href="https://brand.example/product" rel="sponsored nofollow">
  Sản phẩm được tài trợ
</a>
~~~

### Liên kết do người dùng tạo

Ví dụ bình luận:

~~~html
<a href="https://user-site.example/" rel="ugc">
  Website do người bình luận chia sẻ
</a>
~~~

Website có thể kết hợp ugc nofollow tùy chính sách và hệ thống:

~~~html
<a href="https://user-site.example/" rel="ugc nofollow">
  Website do người bình luận chia sẻ
</a>
~~~

### Khi nào dùng nofollow chung?

nofollow có thể phù hợp khi liên kết không được xác nhận, không thuộc nhóm tài trợ/UGC rõ ràng hoặc người quản trị có lý do hợp lệ để đánh dấu quan hệ đó. Không cần gắn nofollow cho mọi liên kết ngoài. Một liên kết biên tập đến nguồn đáng tin cậy có thể được giữ bình thường.

## 8. Chọn đúng cơ chế theo tình huống

### Tình huống 1: Một liên kết affiliate trong bài đánh giá

Mục tiêu là mô tả mối quan hệ thương mại của liên kết. Dùng rel="sponsored" cho liên kết đó; có thể kết hợp nofollow. Không cần đặt meta robots nofollow trên toàn bài nếu các liên kết nội bộ và nguồn biên tập khác vẫn cần được xử lý bình thường.

### Tình huống 2: Trang có nhiều liên kết do người dùng đăng

Nếu một trang diễn đàn hoặc trang tổng hợp chứa nhiều liên kết do người dùng tạo, có thể áp dụng rel="ugc" cho từng liên kết. Nếu hệ thống không thể phân loại từng link và chủ website muốn áp dụng nofollow cho tất cả link trên trang, cần đánh giá meta robots nofollow hoặc X-Robots-Tag. Tuy nhiên, phải cân nhắc rằng cách cấp trang cũng ảnh hưởng đến các liên kết nội bộ hữu ích trên cùng trang.

### Tình huống 3: Một tài liệu PDF không nên xuất hiện trong tìm kiếm

Nếu mục tiêu là không index PDF, dùng X-Robots-Tag: noindex trong response của PDF. Nếu còn muốn chỉ dẫn về liên kết trong tài liệu, có thể kết hợp nofollow. Nếu PDF cần bảo mật, phải đặt xác thực; chỉ thị robots không bảo vệ file.

### Tình huống 4: Trang tìm kiếm nội bộ không nên index

Nếu trang kết quả tìm kiếm nội bộ không có giá trị như landing page công khai, có thể dùng noindex theo chính sách của website. Không dùng nofollow với kỳ vọng trang sẽ biến mất khỏi chỉ mục. Cân nhắc crawl trap và quy tắc URL riêng.

### Tình huống 5: Trang biên tập có liên kết nội bộ và một link ngoài chưa được xác minh

Đánh dấu riêng link ngoài bằng rel="nofollow" nếu website không muốn xác nhận liên kết đó. Giữ các liên kết nội bộ và liên kết biên tập khác ở trạng thái phù hợp.

### Tình huống 6: Muốn Google không theo bất kỳ link nào trên một trang

Nếu đây thực sự là yêu cầu ở cấp trang, meta robots nofollow hoặc X-Robots-Tag nofollow có thể diễn đạt ý định đó. Trước khi triển khai, kiểm tra xem trang có liên kết nội bộ quan trọng hay không và liệu yêu cầu có đang nhầm với nhu cầu noindex, kiểm soát crawl hoặc bảo mật.

## 9. Các ví dụ HTML và HTTP hoàn chỉnh

### Trang HTML chỉ định nofollow cấp trang

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="robots" content="nofollow">
  <title>Trang tổng hợp liên kết</title>
</head>
<body>
  <h1>Trang tổng hợp</h1>
  <a href="/huong-dan/">Hướng dẫn nội bộ</a>
  <a href="https://external.example/">Nguồn ngoài</a>
</body>
</html>
~~~

Chỉ thị nằm trong head và áp dụng ở phạm vi trang.

### Trang HTML chỉ đánh dấu một liên kết

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Đánh giá sản phẩm</title>
</head>
<body>
  <h1>Đánh giá sản phẩm</h1>
  <a href="/san-pham/model-a/">Thông tin Model A</a>
  <a href="https://seller.example/" rel="sponsored">
    Mua qua đối tác
  </a>
</body>
</html>
~~~

Liên kết nội bộ không mang rel=nofollow; link đối tác được đánh dấu là sponsored.

### Response header cho PDF

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
X-Robots-Tag: noindex, nofollow
Content-Disposition: inline; filename="catalog.pdf"
~~~

Header áp dụng cho response của file PDF. Nếu cần bảo vệ tài liệu, phải kiểm soát quyền truy cập riêng.

### Nhiều chỉ thị trong một response

~~~http
X-Robots-Tag: noindex
X-Robots-Tag: nofollow
~~~

Một số hệ thống cho phép nhiều header hoặc gộp các giá trị trong một header. Cách triển khai phải tuân theo máy chủ/CDN và được xác minh trên response cuối. Để dễ vận hành, nên giữ cấu hình rõ ràng, tránh nhiều lớp cùng thêm các chỉ thị mâu thuẫn.

## 10. Tương tác giữa các chỉ thị

### Meta robots và X-Robots-Tag cùng tồn tại

Một trang có thể nhận chỉ thị từ cả HTML meta và HTTP header. Theo tài liệu Google, khi có các quy tắc robots xung đột, quy tắc hạn chế hơn được áp dụng. Ví dụ, noindex sẽ hạn chế hơn index. Tuy vậy, không nên dựa vào việc crawler tự giải quyết một cấu hình mâu thuẫn. Hãy chọn một nguồn quản lý rõ ràng và xác minh response cuối.

Ví dụ cấu hình khó kiểm soát:

~~~html
<meta name="robots" content="index, follow">
~~~

~~~http
X-Robots-Tag: noindex, nofollow
~~~

Hai nguồn truyền ý định khác nhau. Cần xác định yêu cầu đúng rồi loại bỏ xung đột.

### Crawler không thể đọc chỉ thị nếu bị chặn truy cập

Nếu robots.txt disallow URL, crawler có thể không tải HTML để đọc meta robots hoặc không nhận HTTP response chứa X-Robots-Tag. Vì vậy, kết hợp Disallow với noindex có thể khiến crawler không nhìn thấy chỉ thị noindex.

Nếu mục tiêu là loại URL khỏi chỉ mục, hãy bảo đảm crawler có thể truy cập để đọc noindex. Nếu mục tiêu là ngăn truy cập nội dung riêng tư, dùng xác thực thay vì robots directive.

### Chỉ thị ở trang nguồn không chuyển thành chỉ thị ở trang đích

Meta robots nofollow trên trang A áp dụng cho các liên kết trên A. Nó không tự động đặt noindex hoặc nofollow lên trang B. Trang B cần có cấu hình riêng nếu muốn kiểm soát index hoặc các liên kết trên chính trang B.

### Link-level nofollow không thay đổi toàn bộ trang nguồn

rel="nofollow" trên một liên kết không làm các link khác trong trang thành nofollow. Nó cũng không thay đổi meta robots của trang hoặc HTTP header của trang nguồn.

## 11. Tác động và giới hạn đối với crawl, index và tín hiệu liên kết

### Đối với crawl

Page-level nofollow trong meta robots hoặc X-Robots-Tag là chỉ thị ở cấp trang/tài nguyên, được Google mô tả là không theo các liên kết trên trang đó. Link-level rel="nofollow" áp dụng cho một liên kết riêng lẻ và được Google xử lý như hint từ ngày 01/03/2020 cho mục đích crawl và lập chỉ mục. Không nên đánh đồng hai cơ chế này khi diễn giải chính sách của Google.

Dù một nguồn liên kết có nofollow, URL đích vẫn có thể được tìm thấy qua nguồn khác. Nofollow không phải công tắc bảo đảm URL đích sẽ không bao giờ được crawl hoặc index.

### Đối với index

Nofollow không phải noindex. Trang có nofollow vẫn có thể được lập chỉ mục nếu đáp ứng các điều kiện khác. URL đích cũng có thể được index từ các nguồn khám phá khác.

Nếu cần yêu cầu không index một URL, dùng noindex ở cấp URL và bảo đảm crawler có thể đọc chỉ thị. Nếu cần bảo vệ nội dung, dùng xác thực.

### Đối với tín hiệu liên kết

Google xem các thuộc tính rel như hint để hiểu mối quan hệ và quyết định cách xử lý liên kết. Không nên dùng nofollow để điêu khắc PageRank (PageRank sculpting) bằng cách tùy tiện gắn nofollow vào liên kết nội bộ nhằm dồn tín hiệu sang URL khác. Hãy thiết kế liên kết nội bộ theo nhu cầu điều hướng, mức độ liên quan và kiến trúc nội dung.

Không suy ra rằng mỗi link nofollow sẽ làm mất một lượng PageRank xác định hoặc tạo ra lợi ích xếp hạng chắc chắn khi bỏ nofollow. Công cụ tìm kiếm không công bố một phép tính đơn giản như vậy cho từng liên kết.

### Đối với công cụ tìm kiếm khác

Ý nghĩa và cách xử lý thuộc tính có thể khác nhau giữa các công cụ tìm kiếm. Nếu website phục vụ nhiều công cụ, hãy xem tài liệu của từng nền tảng và tránh diễn đạt cam kết tuyệt đối.

## 12. Quy trình kiểm tra và xác minh

Để kiểm tra đúng, phải nhìn đúng nơi khai báo:

1. **Xác định yêu cầu:** muốn áp dụng cho một liên kết, toàn trang hay một tài nguyên không phải HTML?
2. **Kiểm tra HTML gốc:** xem thẻ meta robots trong phần head.
3. **Kiểm tra HTTP response:** xem X-Robots-Tag, status code và redirect.
4. **Kiểm tra DOM sau render:** xác nhận JavaScript hoặc CMS không thêm/xóa/sửa thẻ và liên kết.
5. **Kiểm tra từng liên kết:** xem href và giá trị rel trên đúng thẻ a.
6. **Kiểm tra robots.txt:** bảo đảm crawler có thể truy cập để đọc chỉ thị khi cần.
7. **Kiểm tra URL đích:** xác nhận trạng thái index cần thiết và nguồn khám phá khác.
8. **Dùng Search Console:** URL Inspection để xem dữ liệu Google ghi nhận cho URL quan trọng.
9. **Lưu bằng chứng:** URL, thời điểm, response header, HTML, cấu hình và kết quả kiểm tra.

### Kiểm tra HTML meta

Trong trình duyệt, mở View Source hoặc công cụ Developer Tools, tìm:

~~~html
<meta name="robots" content="nofollow">
~~~

Kiểm tra thẻ nằm trong head và không bị tạo hai lần bởi CMS, plugin hoặc template. Nếu trang render bằng JavaScript, kiểm tra cả HTML ban đầu và DOM sau render.

### Kiểm tra HTTP header

Dùng tab Network hoặc lệnh:

~~~bash
curl -I https://example.com/document.pdf
~~~

Kiểm tra X-Robots-Tag, Content-Type, status và các bước redirect. Nếu CDN hoặc reverse proxy thêm header, response cuối từ môi trường production mới là bằng chứng cần xác nhận.

### Kiểm tra rel của liên kết

Kiểm tra đúng thẻ a và giá trị rel:

~~~html
<a href="https://partner.example/" rel="sponsored nofollow">
  Đối tác
</a>
~~~

Nếu liên kết được tạo động, kiểm tra DOM sau khi tương tác và sau khi script chạy. Không chỉ dựa vào giao diện hiển thị vì thuộc tính rel có thể không nhìn thấy bằng mắt thường.

### Kiểm tra với Search Console

URL Inspection có thể cho biết Google đã biết và xử lý URL như thế nào, bao gồm trạng thái index và canonical được chọn khi dữ liệu có sẵn. Công cụ này không phải trình xem toàn bộ link graph và không bảo đảm cho biết mọi liên kết nofollow đã được crawler xử lý ra sao.

Search Console có độ trễ. Một thay đổi vừa triển khai có thể chưa xuất hiện ngay trong báo cáo. Cần lưu thời điểm và kiểm tra lại sau khi crawler có cơ hội truy cập.

## 13. Checklist triển khai theo mục tiêu

### Nếu muốn đánh dấu một liên kết

- [ ] Xác định đúng URL đích và quan hệ của liên kết.
- [ ] Chọn nofollow, sponsored hoặc ugc theo bản chất liên kết.
- [ ] Gắn rel vào đúng thẻ a.
- [ ] Không thêm meta robots nofollow nếu các link khác trên trang không cần bị ảnh hưởng.
- [ ] Kiểm tra DOM cuối cùng và thuộc tính rel.
- [ ] Kiểm tra liên kết vẫn hoạt động và anchor mô tả đúng đích.

### Nếu muốn áp dụng nofollow cho toàn trang HTML

- [ ] Xác nhận đây là yêu cầu cấp trang, không phải chỉ một link.
- [ ] Kiểm tra tác động đến liên kết nội bộ và các đường đi quan trọng.
- [ ] Đặt meta robots trong head hoặc dùng X-Robots-Tag.
- [ ] Kiểm tra không có chỉ thị mâu thuẫn từ header, CMS hoặc plugin.
- [ ] Bảo đảm crawler có thể truy cập để đọc chỉ thị.
- [ ] Kiểm tra một số URL và theo dõi sau khi công cụ tìm kiếm xử lý.

### Nếu muốn áp dụng cho PDF hoặc tài nguyên không phải HTML

- [ ] Xác định chính xác response và loại tài nguyên.
- [ ] Cấu hình X-Robots-Tag ở đúng URL hoặc nhóm tài nguyên.
- [ ] Kiểm tra header cuối cùng sau CDN/proxy.
- [ ] Kiểm tra redirect và response của file đích.
- [ ] Dùng xác thực nếu tài liệu cần bảo mật.

### Nếu mục tiêu là không index

- [ ] Dùng noindex, không dùng nofollow thay thế.
- [ ] Bảo đảm crawler có thể truy cập URL để đọc chỉ thị.
- [ ] Kiểm tra meta robots hoặc X-Robots-Tag trong response thực tế.
- [ ] Kiểm tra URL Inspection sau khi Google xử lý.
- [ ] Không kỳ vọng robots.txt Disallow tự loại URL khỏi chỉ mục.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Nhầm meta robots nofollow với rel=nofollow | Áp dụng sai phạm vi | Xác định trang hay liên kết là đối tượng cần kiểm soát |
| Thêm meta nofollow chỉ vì có một link affiliate | Ảnh hưởng ý định xử lý tất cả liên kết trên trang | Dùng rel sponsored/nofollow cho đúng link |
| Dùng rel=nofollow để ngăn URL đích được index | URL vẫn có thể được khám phá từ nguồn khác | Dùng noindex trên URL đích nếu mục tiêu là không index |
| Dùng robots.txt để thay thế noindex | Crawler có thể không đọc được chỉ thị noindex | Cho phép crawl để đọc noindex khi cần loại URL khỏi chỉ mục |
| Dùng nofollow để bảo vệ tài liệu riêng tư | Người khác vẫn có thể truy cập URL công khai | Dùng xác thực và kiểm soát truy cập |
| Đánh dấu mọi liên kết ngoài là nofollow | Làm mất ngữ cảnh về liên kết biên tập và quan hệ thật | Chỉ đánh dấu khi bản chất liên kết yêu cầu |
| Không dùng sponsored cho liên kết trả phí | Không mô tả đúng quan hệ thương mại | Dùng rel sponsored; có thể kết hợp nofollow |
| Dùng meta nofollow để PageRank sculpting | Tạo cấu trúc link không tự nhiên và không có bảo đảm lợi ích | Xây liên kết nội bộ theo nhu cầu và mức liên quan |
| Cấu hình header nhưng chỉ kiểm tra file cấu hình | CDN hoặc proxy có thể thay đổi response cuối | Kiểm tra HTTP response thực tế |
| Chặn robots.txt trước khi crawler đọc noindex | Crawler có thể không nhận được chỉ thị | Phân biệt crawl control và index directive |

## 15. Ví dụ thực hành: trang đánh giá có liên kết tài trợ

Một website xuất bản bài đánh giá máy lọc nước. Bài có:

- Liên kết nội bộ đến danh mục máy lọc nước.
- Liên kết nội bộ đến hướng dẫn thay lõi.
- Liên kết đến nhà bán lẻ theo thỏa thuận affiliate.
- Liên kết đến một nguồn tài liệu kỹ thuật của nhà sản xuất.

Mục tiêu của biên tập viên:

1. Giữ các liên kết nội bộ để người đọc tiếp tục tìm hiểu.
2. Mô tả rõ liên kết affiliate là quan hệ thương mại.
3. Giữ liên kết biên tập đến tài liệu kỹ thuật nếu nguồn phù hợp.
4. Không áp dụng nofollow cho toàn bộ trang.

### Cách triển khai phù hợp

~~~html
<a href="/danh-muc/may-loc-nuoc/">
  Xem danh mục máy lọc nước
</a>

<a href="/huong-dan/thay-loi/">
  Hướng dẫn thay lõi
</a>

<a href="https://retailer.example/model-a"
   rel="sponsored">
  Xem giá tại nhà bán lẻ
</a>

<a href="https://manufacturer.example/specification.pdf">
  Tài liệu thông số của nhà sản xuất
</a>
~~~

Không cần thêm meta robots nofollow. Chỉ link affiliate được đánh dấu sponsored; các link khác được giữ theo quan hệ thực tế.

### Nếu biên tập viên thêm meta robots nofollow

~~~html
<meta name="robots" content="nofollow">
~~~

thì chỉ thị cấp trang có phạm vi rộng hơn yêu cầu ban đầu. Nó cũng tác động đến cách xử lý liên kết nội bộ và link tài liệu kỹ thuật. Vì vậy, đây là lựa chọn không phù hợp với mục tiêu đã nêu.

### Tự kiểm tra kết quả

- Link danh mục và hướng dẫn có href đúng không?
- Link affiliate có rel="sponsored" không?
- Link tài liệu kỹ thuật có đúng nguồn và còn hoạt động không?
- Trang có vô tình nhận meta nofollow từ template hoặc plugin không?
- HTTP response có X-Robots-Tag ngoài dự kiến không?
- Trang có trạng thái index phù hợp với mục tiêu xuất bản không?

## 16. Bài tập tự kiểm tra

Một website có ba URL:

**Trang A:** bài viết HTML có 12 liên kết nội bộ, một liên kết affiliate và một liên kết đến tài liệu nhà sản xuất. Nhóm biên tập chỉ muốn đánh dấu liên kết affiliate.

**Trang B:** một file PDF công khai có nội dung hướng dẫn cũ, doanh nghiệp muốn file không xuất hiện trong kết quả tìm kiếm nhưng vẫn cần người có URL truy cập được.

**Trang C:** trang kết quả tìm kiếm nội bộ có nhiều liên kết đến sản phẩm; doanh nghiệp muốn trang kết quả này không được index.

Hãy tự trả lời:

1. Trang A nên dùng meta robots nofollow hay rel trên liên kết affiliate? Vì sao?
2. Trang B cần dùng chỉ thị nào trong HTTP header? Có cần nofollow không?
3. Trang C cần nofollow hay noindex? Vì sao?
4. Điều gì xảy ra nếu URL của Trang B bị Disallow trong robots.txt trước khi crawler đọc header?
5. Những công cụ hoặc bước nào giúp xác minh các chỉ thị đã được triển khai đúng?

**Gợi ý đối chiếu:** Trang A chỉ cần đánh dấu liên kết affiliate bằng rel="sponsored"; không áp dụng nofollow cấp trang vì các link khác cần giữ nguyên. Trang B dùng X-Robots-Tag: noindex trong response PDF; chỉ thêm nofollow nếu có lý do kiểm soát liên kết trong tài liệu, còn mục tiêu không index đã được giải quyết bởi noindex. Trang C dùng noindex ở cấp trang/tài nguyên; nofollow không thay thế noindex. Nếu robots.txt chặn URL B, crawler có thể không nhận response header nên không đọc được noindex. Xác minh bằng response header, HTML/DOM, crawler, robots.txt và URL Inspection sau khi công cụ tìm kiếm xử lý.

## 17. Ghi nhớ

- Meta robots nofollow và X-Robots-Tag nofollow là chỉ thị ở cấp trang/tài nguyên.
- rel="nofollow" là thuộc tính ở cấp một liên kết cụ thể.
- X-Robots-Tag hữu ích cho PDF và các tài nguyên không có HTML head.
- Nofollow không đồng nghĩa noindex và không phải biện pháp bảo mật.
- Robots.txt điều khiển truy cập crawl; crawler bị chặn có thể không đọc được meta/header.
- Dùng sponsored cho liên kết trả phí/tài trợ và ugc cho liên kết do người dùng tạo.
- Google xem rel values là hint trong việc xử lý liên kết; không coi đó là bảo đảm tuyệt đối.
- Kiểm tra HTML, HTTP response, DOM sau render và trạng thái URL trong Search Console.
- Chọn phạm vi nhỏ nhất phù hợp với mục tiêu: một liên kết, toàn trang hay tài nguyên.

## Tài liệu tham khảo

Các tài liệu dưới đây là hướng dẫn chính thức của Google Search Central. Cách diễn giải của công cụ tìm kiếm có thể thay đổi; kiểm tra tài liệu hiện hành khi triển khai:

1. [Google Search Central: Robots Meta Tag, Data-nosnippet, and X-Robots-Tag](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag) — cú pháp và phạm vi của meta robots và X-Robots-Tag.
2. [Google Search Central: Qualify Your Outbound Links to Google](https://developers.google.com/search/docs/crawling-indexing/qualify-outbound-links) — cách dùng nofollow, sponsored và ugc cho liên kết.
3. [Google Search Central: Links Best Practices](https://developers.google.com/search/docs/crawling-indexing/links-crawlable) — liên kết có thể thu thập và cách tạo anchor text hữu ích.
4. [Google Search Central: Introduction to Robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro) — vai trò và giới hạn của robots.txt.
5. [Google Search Central: Evolving nofollow – new ways to identify the nature of links](https://developers.google.com/search/blog/2019/09/evolving-nofollow-new-ways-to-identify) — mốc thay đổi cách Google dùng rel="nofollow", rel="sponsored" và rel="ugc" như hint.
6. [Google Search Central: How to Specify a Canonical URL](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) — cách quản lý URL chuẩn và tín hiệu hợp nhất URL.
