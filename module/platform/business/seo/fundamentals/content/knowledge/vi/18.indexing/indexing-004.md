# Chẩn đoán xung đột giữa robots.txt, noindex, mã HTTP và canonical

Trong chương **Lập chỉ mục**, bài học này hướng dẫn phân tích các tín hiệu kỹ thuật khi một URL không được lập chỉ mục như mong đợi hoặc xuất hiện trong Google dù website muốn loại bỏ. Bốn thành phần thường gây nhầm lẫn là `robots.txt`, chỉ thị `noindex`, mã phản hồi HTTP và thẻ canonical. Mỗi thành phần có nhiệm vụ khác nhau; nếu phối hợp sai, crawler có thể không đọc được chỉ thị, nhận nhiều tín hiệu mâu thuẫn hoặc chọn một URL chuẩn khác với dự định.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Vì vậy, chẩn đoán indexing cần bắt đầu từ trạng thái HTTP và khả năng crawl, sau đó kiểm tra chỉ thị robots, canonical, sitemap, liên kết nội bộ và quyết định canonical của Google. Không thể kết luận nguyên nhân chỉ bằng một dòng trong robots.txt hoặc một thẻ HTML.

Sau bài học, bạn có thể:

- Phân biệt crawl control, indexing directive, HTTP response và canonicalization.
- Giải thích vì sao `Disallow` có thể khiến crawler không đọc được `noindex` hoặc canonical.
- Nhận diện các cấu hình mâu thuẫn như `noindex` nhưng vẫn có trong sitemap, hoặc canonical khác URL nhưng internal link vẫn trỏ URL cũ.
- Đọc các mã HTTP thường gặp và xác định tác động của chúng đến crawl/index.
- Phân biệt canonical do website khai báo với canonical Google chọn.
- Chẩn đoán URL bị loại khỏi chỉ mục, URL trùng lặp và URL xuất hiện ngoài ý muốn.
- Chọn giải pháp phù hợp: cho phép crawl, noindex, redirect, trả 404/410 hoặc hợp nhất canonical.
- Xây dựng quy trình kiểm tra và xác minh sau khi triển khai.

## 1. Bốn cơ chế, bốn câu hỏi khác nhau

Trước khi sửa một URL, hãy xác định mỗi cơ chế đang trả lời câu hỏi nào.

| Cơ chế | Câu hỏi chính | Vai trò |
|---|---|---|
| `robots.txt` | Crawler có được yêu cầu URL này không? | Hướng dẫn crawler về phạm vi crawl |
| `noindex` | Nếu crawler đọc được trang/tài nguyên, có nên đưa nó vào chỉ mục không? | Chỉ thị loại nội dung khỏi kết quả tìm kiếm |
| HTTP status | Máy chủ đang trả về điều gì cho yêu cầu? | Cho biết nội dung thành công, chuyển hướng, không tồn tại, bị từ chối hay gặp lỗi |
| `rel="canonical"` | URL nào nên được xem là phiên bản chuẩn trong nhóm trang trùng hoặc tương tự? | Tín hiệu hợp nhất URL và chọn URL đại diện |

Các tín hiệu có thể cùng xuất hiện trên một URL, nhưng không thay thế lẫn nhau. Một trang có thể được phép crawl, trả `200`, có `noindex` và canonical tự trỏ về chính nó. Cấu hình đó có nghĩa crawler được phép đọc trang nhưng được yêu cầu không lập chỉ mục. Ngược lại, nếu trang bị `Disallow`, crawler có thể không đọc được `noindex` hoặc canonical bên trong.

### 1.1. Crawling không đồng nghĩa với indexing

Crawler có thể tải được một URL nhưng công cụ tìm kiếm vẫn không lập chỉ mục URL đó. Nguyên nhân có thể là `noindex`, canonical sang URL khác, nội dung trùng lặp, chất lượng không phù hợp hoặc quyết định xử lý của công cụ tìm kiếm.

### 1.2. Indexing không đồng nghĩa với ranking

URL được lập chỉ mục chưa chắc có thứ hạng hoặc lượt hiển thị đáng kể. Indexing là việc nội dung được đưa vào chỉ mục; ranking phụ thuộc truy vấn, mức liên quan, chất lượng, cạnh tranh và nhiều tín hiệu khác.

### 1.3. Canonical không phải redirect

Canonical là tín hiệu khai báo phiên bản chuẩn. Người dùng vẫn có thể truy cập URL không chuẩn. Redirect điều hướng yêu cầu sang URL khác. Khi URL cũ đã được thay thế vĩnh viễn và không cần tiếp tục phục vụ nội dung riêng, redirect thường là lựa chọn phù hợp hơn canonical.

## 2. Crawler xử lý URL theo trình tự nào?

Một mô hình đơn giản giúp xác định thứ tự kiểm tra:

1. Crawler phát hiện URL qua liên kết, sitemap hoặc nguồn khác.
2. Crawler kiểm tra quy tắc crawl áp dụng trong `robots.txt`.
3. Nếu được phép, crawler gửi yêu cầu HTTP đến URL.
4. Máy chủ trả mã trạng thái, header và nội dung.
5. Crawler xử lý redirect, đọc meta robots, `X-Robots-Tag`, canonical và nội dung nếu có thể.
6. Công cụ tìm kiếm đánh giá các tín hiệu, chọn URL chuẩn và quyết định có lập chỉ mục hay không.

Đây là mô hình khái quát; hệ thống tìm kiếm có thể xử lý nhiều bước nội bộ phức tạp hơn. Điểm quan trọng là crawler phải truy cập được URL mới có thể đọc các chỉ thị nằm trong response hoặc HTML.

### 2.1. Khi `robots.txt` chặn URL

Nếu URL khớp `Disallow`, crawler tuân thủ quy tắc sẽ không tải nội dung URL đó. Do không tải trang, crawler có thể không đọc được:

- `<meta name="robots" content="noindex">`.
- `<link rel="canonical" href="...">`.
- Nội dung trang và liên kết nội bộ.
- Header `X-Robots-Tag` trong phản hồi của tài nguyên.

URL vẫn có thể được biết đến qua liên kết hoặc sitemap. Trong một số trường hợp, URL bị chặn vẫn có thể xuất hiện trong kết quả tìm kiếm mà không có nội dung mô tả đầy đủ. Vì vậy, `Disallow` không phải cách đáng tin cậy để loại một URL đã được biết đến khỏi chỉ mục.

### 2.2. Khi crawler được phép và nhận `noindex`

Nếu URL không bị chặn, máy chủ trả nội dung và crawler đọc được `noindex`, công cụ tìm kiếm có thể loại URL khỏi chỉ mục sau khi xử lý lại. Đây là cách thông thường để loại một trang công khai khỏi kết quả tìm kiếm.

Ví dụ trong HTML:

```html
<meta name="robots" content="noindex, follow">
```

Hoặc qua HTTP header, thường hữu ích với PDF và tài nguyên không phải HTML:

```http
X-Robots-Tag: noindex
```

### 2.3. Khi máy chủ trả lỗi HTTP

Nếu URL trả `404`, `410`, `403` hoặc `5xx`, crawler không nhận được một trang HTML bình thường để đọc meta robots hay canonical. Mã trạng thái là tín hiệu chính cần phân tích. Ví dụ, một URL không tồn tại nên trả `404` hoặc `410` phù hợp thay vì trả `200` cùng một trang báo lỗi.

## 3. Hiểu `robots.txt` trong chẩn đoán indexing

`robots.txt` là tệp hướng dẫn crawler tại thư mục gốc của từng origin. Nó điều khiển việc crawler tuân thủ có gửi request đến các đường dẫn hay không, chứ không phải chỉ thị lập chỉ mục.

### 3.1. Ví dụ `Disallow`

```text
User-agent: Googlebot
Disallow: /tim-kiem-noi-bo/

User-agent: *
Disallow: /preview/
```

Trong ví dụ, nhóm Googlebot được yêu cầu không crawl khu vực tìm kiếm nội bộ; nhóm crawler khác áp dụng quy tắc cho `/preview/` nếu không có nhóm cụ thể phù hợp hơn. Cần kiểm tra chính xác cách crawler mục tiêu chọn nhóm và xử lý pattern.

### 3.2. `Allow` và `Disallow` có thể tạo ngoại lệ

```text
User-agent: Googlebot
Disallow: /catalog/
Allow: /catalog/public-guide/
```

Quy tắc này nhằm chặn phần `/catalog/` nhưng cho phép đường dẫn cụ thể bên trong. Các pattern giao nhau cần được kiểm tra bằng công cụ phù hợp, tránh giả định mọi crawler xử lý giống hệt nhau.

### 3.3. Những lỗi robots thường ảnh hưởng indexing

- Chặn nhầm toàn bộ website bằng `Disallow: /`.
- Chặn một thư mục nội dung quan trọng sau khi đổi cấu trúc URL.
- Chặn URL cần được crawl để đọc `noindex`.
- Chặn tài nguyên CSS/JavaScript cần cho việc kết xuất nội dung.
- Chặn URL chuẩn nhưng vẫn để URL biến thể được crawl.
- Khai báo quy tắc ở hostname hoặc protocol khác với URL đang kiểm tra.
- Đọc nhầm robots của `www` thay vì non-www hoặc ngược lại.

### 3.4. `robots.txt` không bảo đảm URL biến mất khỏi chỉ mục

Nếu mục tiêu là loại một trang công khai khỏi chỉ mục, không nên chỉ thêm `Disallow`. Crawler cần được phép truy cập để đọc `noindex` hoặc nhận trạng thái cho biết tài nguyên đã bị xóa. Nếu mục tiêu là bảo vệ thông tin, phải dùng kiểm soát truy cập phía máy chủ.

## 4. Hiểu `noindex` và các trường hợp sử dụng

`noindex` yêu cầu công cụ tìm kiếm không đưa trang hoặc tài nguyên vào chỉ mục sau khi crawler đọc được chỉ thị. Nó phù hợp với nội dung công khai không cần xuất hiện trong tìm kiếm, chẳng hạn trang kết quả tìm kiếm nội bộ hoặc một số trang xác nhận.

### 4.1. Meta robots

```html
<head>
  <meta name="robots" content="noindex, follow">
</head>
```

`noindex` là chỉ thị loại trang khỏi chỉ mục. `follow` mô tả việc tiếp tục theo các liên kết trên trang theo cách công cụ tìm kiếm hỗ trợ; không nên dựa vào `follow` như một bảo đảm rằng mọi liên kết sẽ được crawl mãi mãi. Khi URL đã bị loại khỏi chỉ mục trong thời gian dài, cách công cụ xử lý liên kết có thể thay đổi.

### 4.2. `X-Robots-Tag`

Header này có thể áp dụng cho tài nguyên không phải HTML, ví dụ PDF:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
X-Robots-Tag: noindex
```

Crawler cần được phép yêu cầu tài nguyên để đọc header. Nếu robots.txt chặn file PDF, crawler có thể không nhìn thấy `X-Robots-Tag`.

### 4.3. Chọn đúng phạm vi user-agent

Có thể dùng chỉ thị cho tất cả crawler hoặc một crawler cụ thể. Cần tránh vô tình áp dụng `noindex` toàn site do template dùng chung hoặc cấu hình môi trường staging bị đưa lên production.

Ví dụ cần kiểm tra kỹ:

```html
<meta name="robots" content="noindex, nofollow">
```

Nếu đoạn này bị đưa vào layout chung, mọi trang dùng layout có thể bị loại khỏi chỉ mục. Kiểm tra HTML đã kết xuất của nhiều loại trang, không chỉ xem cấu hình CMS.

### 4.4. Noindex không phải biện pháp bảo mật

Trang `noindex` vẫn có thể truy cập công khai. Không dùng nó để bảo vệ dữ liệu khách hàng, hợp đồng, hồ sơ nhân viên hoặc tài liệu riêng tư. Nội dung cần bảo mật phải yêu cầu xác thực và phân quyền.

## 5. Hiểu các mã HTTP và tác động đến indexing

Mã HTTP cho biết máy chủ trả lời yêu cầu như thế nào. Nó là tín hiệu nền tảng trong chẩn đoán crawl và indexing.

| Mã/trạng thái | Ý nghĩa | Cách diễn giải trong SEO |
|---|---|---|
| `200 OK` | Yêu cầu thành công | Trang có thể được xem xét lập chỉ mục; vẫn cần kiểm tra nội dung, canonical và robots |
| `204 No Content` | Yêu cầu thành công nhưng không có body | Thường không phù hợp cho URL HTML nội dung cần index |
| `301` / `308` | Chuyển hướng vĩnh viễn | Google thường xử lý URL đích như phiên bản thay thế; cần kiểm tra đích và cập nhật liên kết |
| `302` / `307` | Chuyển hướng tạm thời | Dùng khi thay đổi thực sự tạm thời; cần tránh giữ lâu ngoài chủ đích |
| `304 Not Modified` | Tài nguyên không thay đổi theo điều kiện cache | Phản hồi xác thực cache, không phải lỗi và không gửi lại body mới |
| `401 Unauthorized` | Cần xác thực | Nội dung không công khai; crawler không thể đọc phần được bảo vệ |
| `403 Forbidden` | Máy chủ từ chối truy cập | Kiểm tra quyền, WAF, chặn bot hoặc cấu hình server |
| `404 Not Found` | Không tìm thấy | URL có thể được loại khỏi chỉ mục sau khi công cụ tìm kiếm xử lý lại |
| `410 Gone` | Tài nguyên đã bị loại bỏ | Tín hiệu tài nguyên không còn; cần dùng khi phù hợp với trạng thái thực tế |
| `429 Too Many Requests` | Giới hạn tốc độ | Có thể khiến crawler giảm yêu cầu nếu lặp lại |
| `5xx` | Lỗi phía máy chủ | Lỗi tạm thời có thể làm gián đoạn crawl; lặp lại có thể ảnh hưởng khả năng crawl và indexing |

### 5.1. `200 OK` không bảo đảm được lập chỉ mục

Một trang `200` có thể:

- Có `noindex`.
- Canonical sang URL khác.
- Là nội dung trùng lặp hoặc gần trùng.
- Trả một trang rỗng hoặc soft 404.
- Yêu cầu đăng nhập ở giao diện nhưng máy chủ vẫn trả mã 200 cho trang login.
- Có nội dung chính không thể kết xuất hoặc không đáp ứng nhu cầu.

Vì vậy, `200` chỉ xác nhận yêu cầu được xử lý thành công ở tầng HTTP, không xác nhận trạng thái index.

### 5.2. `404` và `410` cần được crawl để nhận biết

Nếu một URL đã bị xóa, crawler cần truy cập được URL để nhận `404` hoặc `410`. Nếu robots.txt chặn URL đó, crawler có thể không nhìn thấy trạng thái xóa và URL có thể tiếp tục được biết đến từ nguồn khác.

Không nên chuyển mọi URL 404 về trang chủ. Chỉ redirect khi có trang thay thế thực sự tương đương. Nếu không có, trả trạng thái không tồn tại phù hợp.

### 5.3. `403` có thể là lỗi cấu hình hoặc chủ đích

Nếu trang công khai cần index nhưng Googlebot nhận `403`, kiểm tra WAF, firewall, rate limit, CDN và xác minh bot. Nếu trang riêng tư, việc từ chối crawler có thể là đúng; tuy nhiên cần bảo đảm nội dung thật sự được bảo vệ và không trả dữ liệu cho người không có quyền.

### 5.4. `5xx` lặp lại cần xử lý ở hạ tầng

Một đợt `503` ngắn có thể là bảo trì; lỗi 5xx kéo dài có thể khiến crawler giảm tần suất hoặc tạm ngừng crawl một số URL. Kiểm tra thời gian, phạm vi, log ứng dụng, CDN, database và các dịch vụ phụ thuộc. Không thêm `noindex` để xử lý lỗi máy chủ.

### 5.5. Soft 404

Soft 404 là trường hợp URL trả `200` nhưng nội dung thể hiện trang không tồn tại hoặc không có nội dung hữu ích. Ví dụ, một URL sản phẩm đã xóa vẫn trả `200` với thông báo “không tìm thấy sản phẩm”. Hãy sửa response thành `404`/`410` nếu nội dung thực sự không tồn tại, hoặc cung cấp trang thay thế có giá trị nếu sản phẩm được thay bằng mẫu tương đương.

## 6. Hiểu canonical và cách Google chọn URL chuẩn

Canonical giúp chỉ ra URL đại diện trong nhóm trang trùng hoặc tương tự. Nó đặc biệt hữu ích khi cùng nội dung có thể truy cập qua nhiều URL, ví dụ tham số tracking, sắp xếp hoặc biến thể đường dẫn.

### 6.1. Canonical trong HTML

```html
<link rel="canonical" href="https://www.example.com/san-pham/model-a/">
```

Canonical thường được đặt trong `<head>` và nên dùng URL tuyệt đối, chính xác, có thể truy cập. Với tài nguyên không phải HTML như PDF, có thể khai báo canonical qua HTTP header trong các trường hợp phù hợp.

### 6.2. Canonical là tín hiệu, không phải lệnh tuyệt đối

Google có thể chọn canonical khác với URL website khai báo nếu các tín hiệu khác cho thấy URL khác phù hợp hơn. Những tín hiệu có thể bao gồm:

- Redirect.
- Canonical do website khai báo.
- Liên kết nội bộ.
- Sitemap.
- Mức độ giống nhau của nội dung.
- URL mà website thường xuyên sử dụng trong điều hướng.

Không có một tín hiệu đơn lẻ bảo đảm Google sẽ chọn đúng URL mong muốn. Cần làm cho các tín hiệu nhất quán.

### 6.3. Canonical tự trỏ về chính nó

Trang độc lập nên thường có canonical self-referencing để xác nhận URL chuẩn dự kiến. Điều này đặc biệt hữu ích khi URL có thể nhận tham số tracking hoặc biến thể không cần thiết.

Ví dụ:

```html
<link rel="canonical" href="https://www.example.com/bai-viet/">
```

Nếu URL thực tế là `/bai-viet/?utm_source=newsletter`, canonical có thể trỏ về URL không có tham số nếu tham số chỉ dùng theo dõi và không làm thay đổi nội dung chính.

### 6.4. Canonical sang URL khác

Khi nhiều URL chứa nội dung trùng hoặc rất giống nhau, website có thể chọn một URL đại diện và canonical các biến thể về URL đó. Trang canonical đích cần:

- Trả trạng thái phù hợp, thường là `200`.
- Có thể crawl và không bị `noindex` ngoài chủ đích.
- Có nội dung đại diện cho nhóm trang.
- Không chuyển hướng sang một URL khác không dự kiến.
- Có canonical nhất quán, thường tự trỏ về chính nó.

Không canonical hàng loạt trang khác chủ đề về trang chủ hoặc một trang danh mục rộng. Canonical không phải công cụ thay thế việc hợp nhất nội dung không liên quan.

### 6.5. Canonical khác với URL Google chọn

Search Console có thể hiển thị canonical do người dùng khai báo và canonical Google chọn khi dữ liệu có sẵn. Nếu hai giá trị khác nhau, Google đang chọn một URL khác làm đại diện. Hãy xem đây là dấu hiệu để kiểm tra tín hiệu, không phải lỗi tự động cần sửa bằng cách lặp lại thẻ canonical.

## 7. Ma trận xung đột giữa robots, noindex, HTTP và canonical

Bảng dưới đây giúp nhận diện các tổ hợp thường gặp. Hành vi cuối cùng còn phụ thuộc việc crawler có thể truy cập URL, nội dung phản hồi và các tín hiệu khác.

| Cấu hình | Điều crawler có thể quan sát | Rủi ro/diễn giải | Hướng xử lý |
|---|---|---|---|
| `Disallow` + meta `noindex` | Crawler không tải trang nên có thể không đọc được meta | URL vẫn có thể được biết đến hoặc xuất hiện mà không có nội dung mô tả đầy đủ | Nếu muốn deindex trang công khai, cho phép crawl để đọc noindex |
| `Disallow` + canonical trong HTML | Crawler không đọc được canonical trên trang bị chặn | Canonical không được truyền qua lần crawl đó | Cho phép crawl nếu cần Google xử lý canonical; thống nhất các tín hiệu |
| Cho phép crawl + `noindex` | Crawler đọc được chỉ thị loại khỏi chỉ mục | Phù hợp với trang công khai không muốn xuất hiện trong tìm kiếm | Giữ noindex, kiểm tra không có tín hiệu mâu thuẫn khác |
| `noindex` + canonical sang URL khác | Crawler thấy cả hai chỉ thị có mục tiêu khác nhau | Noindex yêu cầu loại URL; canonical yêu cầu hợp nhất URL vào trang khác | Chọn mục tiêu rõ: dùng canonical cho bản trùng cần hợp nhất, hoặc noindex cho trang cần loại riêng |
| `200` + `noindex` + URL nằm trong sitemap | Sitemap đề xuất URL để khám phá, trang lại yêu cầu không index | Tín hiệu không nhất quán và gây lãng phí crawl | Loại URL khỏi sitemap nếu không muốn index; giữ noindex nếu đó là chủ đích |
| `200` + canonical URL khác + sitemap vẫn liệt kê URL nguồn | Sitemap quảng bá URL nguồn nhưng canonical chỉ sang URL khác | Tín hiệu URL chuẩn không nhất quán | Đưa URL canonical vào sitemap và sửa liên kết nội bộ |
| `200` + canonical URL khác + internal link trỏ URL nguồn | Liên kết nội bộ ủng hộ URL nguồn, canonical chọn URL khác | Google có thể khó xác định URL đại diện | Cập nhật internal link đến URL canonical khi phù hợp |
| `301`/`308` + canonical trên trang nguồn | Crawler theo redirect; HTML nguồn thường không được dùng như trang bình thường | Canonical trên trang nguồn thường không cần thiết và có thể gây nhiễu cấu hình | Giữ redirect đúng đích; canonical đặt trên trang đích |
| `404`/`410` + canonical | Trạng thái cho biết tài nguyên không tồn tại/đã xóa | Canonical không biến URL lỗi thành trang hợp lệ | Bỏ canonical; giữ status đúng hoặc redirect nếu có thay thế tương đương |
| `403` + URL trong sitemap | Crawler biết URL nhưng bị từ chối | Sitemap không cấp quyền và không làm URL index được | Nếu trang công khai cần SEO, sửa quyền/WAF; nếu riêng tư, bỏ khỏi sitemap và bảo vệ đúng |
| `5xx` + noindex/canonical trong HTML | Crawler có thể không nhận được HTML để đọc chỉ thị | Chỉ thị trong trang không giúp xử lý lỗi máy chủ | Khắc phục 5xx trước, sau đó kiểm tra chỉ thị |
| `Disallow` + URL trong sitemap | Sitemap đề xuất URL nhưng robots chặn crawl | Tín hiệu discovery và crawl không nhất quán | Quyết định URL có cần crawl/index không; sửa robots hoặc loại khỏi sitemap |

### 7.1. Nguyên tắc chọn một mục tiêu rõ ràng

Với mỗi URL, hãy xác định một trong các mục tiêu:

- **Muốn URL được lập chỉ mục:** cho phép crawl, trả `200`, không có `noindex`, canonical phù hợp, có thể đưa vào sitemap và liên kết nội bộ nhất quán.
- **Muốn hợp nhất URL trùng vào URL khác:** cho phép crawler đọc canonical hoặc dùng redirect khi URL cũ được thay thế; sitemap và internal link ưu tiên URL chuẩn.
- **Muốn loại trang công khai khỏi chỉ mục:** cho phép crawler truy cập để đọc `noindex`; loại URL khỏi sitemap.
- **Trang đã bị xóa:** trả `404` hoặc `410`, hoặc redirect đến trang thay thế thực sự tương đương; không chặn crawler khỏi việc nhận trạng thái.
- **Trang riêng tư:** bảo vệ bằng xác thực/phân quyền; robots, noindex và sitemap không thay thế quyền truy cập.

## 8. Các tình huống chẩn đoán thường gặp

### 8.1. URL không được index vì bị robots chặn

**Dấu hiệu:** Search Console cho biết URL bị chặn bởi robots.txt; trang có thể có `noindex` nhưng crawler không đọc được.

**Kiểm tra:**

1. Mở robots.txt đúng hostname và protocol.
2. Xác định dòng `Disallow` khớp URL.
3. Kiểm tra URL có thực sự cần index hay không.
4. Kiểm tra response và nội dung khi crawler được phép truy cập.

**Xử lý:** Nếu trang cần index, sửa quy tắc để cho phép crawl. Nếu trang cần noindex, cho phép crawl và giữ chỉ thị noindex. Nếu trang riêng tư, khóa quyền ở server.

### 8.2. URL vẫn xuất hiện dù đã có `noindex`

**Nguyên nhân có thể:**

- Robots.txt chặn crawler nên noindex chưa được đọc.
- Google chưa crawl lại sau khi chỉ thị được thêm.
- Noindex chỉ xuất hiện trong DOM sau JavaScript nhưng không được render đúng.
- Header `X-Robots-Tag` hoặc meta robots bị xóa bởi cache/CDN.
- URL được kiểm tra không phải URL canonical đang xuất hiện.
- Một phiên bản hostname hoặc URL khác vẫn được index.

**Xử lý:** Xác minh URL chính xác, cho phép crawl, kiểm tra HTML phản hồi và header thực tế, kiểm tra cache, canonical và các biến thể URL. Sau đó yêu cầu kiểm tra lại khi phù hợp và chờ hệ thống xử lý.

### 8.3. URL có canonical nhưng Google chọn URL khác

**Nguyên nhân có thể:**

- Nội dung URL khai báo canonical khác nhau không đủ tương đồng.
- Canonical đích redirect, trả lỗi hoặc bị noindex.
- Internal link và sitemap vẫn ưu tiên URL nguồn.
- URL có nhiều biến thể HTTP/HTTPS, www/non-www hoặc slash/no-slash.
- Canonical không nhất quán giữa HTML, HTTP header hoặc phiên bản render.

**Xử lý:** Chọn URL đại diện đúng, đảm bảo URL đích trả `200`, có thể crawl và index; cập nhật canonical, sitemap và internal link. Nếu URL cũ được thay thế vĩnh viễn, cân nhắc redirect.

### 8.4. URL trả 200 nhưng được báo soft 404

**Nguyên nhân có thể:** Nội dung quá ít, trang không tồn tại nhưng template vẫn trả 200, sản phẩm bị xóa hoặc trang chỉ có thông báo lỗi.

**Xử lý:** Nếu nội dung thực sự không tồn tại, trả `404`/`410`; nếu có trang thay thế tương đương, redirect; nếu trang vẫn cần tồn tại, bổ sung nội dung hữu ích và bảo đảm trang thực hiện đúng nhiệm vụ.

### 8.5. URL quan trọng trả 403 hoặc 5xx

**Nguyên nhân có thể:** WAF chặn crawler hợp lệ, rate limit quá chặt, lỗi server, lỗi CDN hoặc cấu hình quyền sai.

**Xử lý:** Xác minh bot, kiểm tra log và response header, phân biệt lỗi theo IP/region/user-agent, sau đó điều chỉnh chính sách hoặc khắc phục hạ tầng. Không dùng noindex để xử lý lỗi truy cập.

## 9. Quy trình chẩn đoán một URL từ đầu đến cuối

Khi một URL không được lập chỉ mục hoặc xuất hiện ngoài dự kiến, thực hiện theo thứ tự sau.

### Bước 1: Ghi nhận URL và mục tiêu

Ghi URL chính xác, loại trang, mục tiêu mong muốn (index, noindex, canonical sang URL khác, redirect hoặc private), ngày phát hiện và nguồn báo lỗi.

Không kiểm tra chung chung một slug mà bỏ qua protocol, hostname, chữ hoa/thường, dấu `/` cuối và query string. Mỗi biến thể có thể được xử lý khác nhau.

### Bước 2: Kiểm tra trạng thái HTTP

Gửi yêu cầu đến URL và ghi:

- Status ban đầu.
- Các bước redirect nếu có.
- URL cuối và status cuối.
- Header liên quan như `X-Robots-Tag`, `Location`, `Content-Type`.
- Nội dung body hoặc thông báo lỗi.

Nếu có lỗi 4xx/5xx, xác minh nguyên nhân trước khi đọc các chỉ thị trong HTML.

### Bước 3: Kiểm tra robots.txt

- Dùng đúng robots.txt của origin.
- Xác định user-agent và nhóm quy tắc áp dụng.
- Kiểm tra `Allow`, `Disallow` và pattern.
- Xác nhận crawler mục tiêu có thể truy cập URL hay không.

Nếu URL bị chặn nhưng cần kiểm tra noindex/canonical, cần sửa phạm vi crawl phù hợp trước.

### Bước 4: Kiểm tra noindex

Kiểm tra cả:

- Meta robots trong HTML phản hồi.
- Meta robots trong DOM sau render nếu trang dùng JavaScript.
- `X-Robots-Tag` trong response header.
- Quy tắc áp dụng theo user-agent nếu có.

Không chỉ tìm từ khóa `noindex` trong source; cần xác định nó có nằm trong HTML/head hợp lệ hoặc header thực tế hay không.

### Bước 5: Kiểm tra canonical

- Canonical có tồn tại và chỉ đến URL hợp lệ không?
- URL canonical có trả `200` và có thể index không?
- Có nhiều canonical hoặc canonical mâu thuẫn giữa HTML và HTTP header không?
- Canonical có trỏ nhầm sang trang chủ, danh mục hoặc phiên bản ngôn ngữ khác không?

### Bước 6: Đối chiếu sitemap và liên kết nội bộ

- URL có trong sitemap không?
- Nếu có, nó có phải URL canonical và indexable không?
- Internal link có trỏ đến URL chuẩn không?
- Có liên kết đến URL bị redirect hoặc noindex không?
- Các biến thể URL có được tạo bởi filter, tracking hoặc session không?

### Bước 7: Kiểm tra Search Console

Dùng URL Inspection để xem trạng thái index, lần crawl gần nhất, canonical do website khai báo và canonical Google chọn khi dữ liệu có sẵn. So sánh với kết quả kiểm tra trực tiếp ở bước trước.

Lưu ý dữ liệu Search Console có thể chưa phản ánh ngay thay đổi vừa phát hành. URL Inspection trực tiếp và dữ liệu lập chỉ mục trong báo cáo có thể có độ trễ hoặc phạm vi khác nhau.

### Bước 8: Xác định nguyên nhân gốc và hành động

Không sửa đồng thời nhiều thành phần nếu chưa biết nguyên nhân. Ghi lại:

- Tín hiệu mâu thuẫn nào đang tồn tại?
- Cấu hình nào tạo ra tín hiệu đó?
- URL nào bị ảnh hưởng và số lượng bao nhiêu?
- Hành động sửa ở template, CMS, server, robots hay sitemap?
- Kết quả mong đợi và cách xác minh?

### Bước 9: Kiểm tra sau triển khai

Kiểm tra response, robots, meta/header, canonical, sitemap và internal link trên production. Sau đó theo dõi crawl lại và trạng thái indexing. Yêu cầu lập chỉ mục không bảo đảm Google sẽ xử lý ngay hoặc chấp nhận lựa chọn canonical của website.

## 10. Ví dụ cấu hình và cách sửa

### 10.1. Trang công khai muốn được lập chỉ mục

Mục tiêu: trang bài viết có thể crawl và index.

```text
# robots.txt
User-agent: *
Allow: /

Sitemap: https://www.example.com/sitemap.xml
```

HTML:

```html
<head>
  <title>Hướng dẫn chọn máy lọc không khí</title>
  <link rel="canonical" href="https://www.example.com/huong-dan-chon-may-loc/">
</head>
```

Response mong đợi: `200 OK`, không có `noindex`, canonical trỏ đúng URL, sitemap và internal link dùng URL chuẩn. `Allow: /` không bắt buộc nếu không có quy tắc Disallow; ví dụ chỉ minh họa mục tiêu cho phép crawl.

### 10.2. Trang công khai muốn loại khỏi chỉ mục

Mục tiêu: trang tìm kiếm nội bộ không cần xuất hiện trên Google nhưng vẫn có thể truy cập công khai.

```text
# robots.txt không chặn URL này
User-agent: *
Allow: /tim-kiem/
```

HTML:

```html
<meta name="robots" content="noindex, follow">
```

Response: `200 OK`. Không đưa URL tìm kiếm nội bộ vào sitemap. Nếu có nhiều tham số, xem xét cách giới hạn URL sinh ra và tín hiệu canonical phù hợp; không chặn crawl trước khi Google đọc noindex nếu mục tiêu là deindex.

### 10.3. URL tham số cần hợp nhất về URL chuẩn

URL gốc:

`https://www.example.com/san-pham/model-a/?utm_source=email`

Canonical:

```html
<link rel="canonical" href="https://www.example.com/san-pham/model-a/">
```

URL không tham số trả `200`, canonical tự trỏ về chính nó, sitemap và internal link ưu tiên URL không tham số. Nếu tham số làm thay đổi nội dung thực chất, không tự động canonical bỏ tham số mà chưa phân tích.

### 10.4. URL cũ đã được thay thế vĩnh viễn

URL cũ trả:

```http
HTTP/1.1 301 Moved Permanently
Location: https://www.example.com/san-pham/model-a-moi/
```

URL mới trả `200`, không `noindex`, canonical self-referencing. Cập nhật sitemap và internal link sang URL mới. Không cần đặt canonical trong HTML của URL cũ nếu nó chỉ còn redirect.

### 10.5. URL đã xóa và không có nội dung thay thế

```http
HTTP/1.1 410 Gone
```

Không chặn URL bằng robots nếu cần crawler nhận biết tài nguyên đã bị xóa. Loại URL khỏi sitemap và sửa các liên kết nội bộ còn trỏ đến URL đó. Nếu chỉ dùng `404`, đó cũng là trạng thái hợp lệ cho tài nguyên không tồn tại.

### 10.6. Trang riêng tư

Trang hồ sơ khách hàng cần yêu cầu xác thực và kiểm tra quyền ở server. Không dùng robots hoặc noindex làm lớp bảo vệ. Nếu người chưa đăng nhập nhận được `200` với nội dung riêng tư, đó là vấn đề bảo mật cần xử lý ngay.

## 11. Ma trận lựa chọn theo mục tiêu URL

| Mục tiêu URL | HTTP | Robots | Noindex | Canonical | Sitemap |
|---|---|---|---|---|---|
| Trang công khai cần index | `200` | Cho phép crawl | Không | Self hoặc URL chuẩn phù hợp | Có thể đưa vào nếu canonical/indexable |
| Trang trùng cần hợp nhất | Thường `200` | Cho phép crawl | Không dùng như giải pháp chính | Trỏ đến URL đại diện | Chỉ URL canonical |
| URL cũ đã thay thế vĩnh viễn | `301`/`308` | Không chặn việc nhận redirect | Không cần trên URL nguồn | Đặt trên URL đích | Chỉ URL đích |
| Trang công khai không cần index | `200` | Cho phép crawl để đọc chỉ thị | Có | Thường self nếu không hợp nhất | Không đưa vào sitemap indexable |
| Trang đã xóa | `404`/`410` | Không chặn crawler nhận status | Không cần | Không dùng để che lỗi | Không |
| Trang riêng tư | `401`/`403` hoặc kiểm soát tương ứng | Không dùng làm bảo mật | Có thể bổ sung nhưng không đủ | Không phải cơ chế bảo vệ | Không |
| URL tham số trùng nội dung | Thường `200` | Cho phép crawl khi cần đọc canonical | Không nếu cần hợp nhất | Trỏ URL chuẩn | Chỉ URL chuẩn |
| Trang bị lỗi máy chủ | `5xx` | Không giải quyết bằng robots | Không giải quyết bằng noindex | Không giải quyết bằng canonical | Kiểm tra và khắc phục trước |

Bảng là hướng dẫn lựa chọn ban đầu. Cần xác minh mục tiêu nội dung và cấu trúc website trước khi áp dụng đồng loạt.

## 12. Những sai lầm thường gặp

**Thêm `Disallow` để loại URL khỏi Google.** Crawler có thể không đọc được noindex hoặc status của URL. Nếu cần deindex trang công khai, cho phép crawl để đọc chỉ thị phù hợp.

**Đặt `noindex` trên trang nhưng robots vẫn chặn.** Hai tín hiệu xung đột về khả năng thực thi. Hãy quyết định muốn chặn crawl hay muốn crawler đọc noindex.

**Giữ URL noindex trong sitemap.** Sitemap đề xuất URL để khám phá trong khi noindex yêu cầu loại khỏi chỉ mục. Hãy loại URL khỏi sitemap nếu đó là chủ đích.

**Canonical sang trang đang noindex hoặc bị chặn.** URL đích không phải ứng viên canonical tốt nếu crawler không thể xử lý hoặc trang được yêu cầu loại khỏi chỉ mục. Hãy chọn URL đích có thể crawl và index.

**Canonical mọi trang về trang chủ.** Điều này không hợp nhất nội dung không liên quan. Canonical phải phản ánh quan hệ trùng hoặc tương tự có thật.

**Dùng canonical thay redirect cho URL đã bị xóa hoàn toàn.** Người dùng vẫn có thể mở URL cũ. Nếu URL được thay thế vĩnh viễn, redirect phù hợp hơn.

**Chặn URL 404 bằng robots.** Crawler có thể không nhận được trạng thái xóa. Nếu muốn công cụ xử lý URL đã biến mất, hãy để nó truy cập và nhận `404`/`410`.

**Coi `200` là bằng chứng indexable.** Trang có thể noindex, canonical sang URL khác, soft 404 hoặc không đủ chất lượng.

**Coi canonical là lệnh bắt buộc.** Google có thể chọn URL khác. Hãy thống nhất canonical, redirect, sitemap và internal link.

**Chỉ kiểm tra source HTML mà bỏ qua header hoặc bản render.** `X-Robots-Tag`, JavaScript và cache có thể làm trạng thái thực tế khác với giả định. Kiểm tra response thực tế và rendered DOM khi cần.

**Yêu cầu index ngay sau khi sửa rồi kết luận thất bại.** Google cần crawl và xử lý lại. Yêu cầu lập chỉ mục không bảo đảm thời gian hoặc kết quả.

## 13. Checklist chẩn đoán xung đột indexing

### Xác định mục tiêu

- [ ] Đã xác định URL cần index, noindex, canonical sang URL khác, redirect, xóa hay bảo vệ riêng tư.
- [ ] Đã ghi URL đầy đủ gồm protocol, hostname, path và query string.
- [ ] Đã xác định page type và vai trò URL trong website.

### HTTP và crawl

- [ ] Đã kiểm tra status ban đầu và URL cuối sau redirect.
- [ ] Đã ghi lại redirect chain và đích cuối.
- [ ] Đã kiểm tra 4xx, 5xx, 429 và soft 404.
- [ ] Đã mở robots.txt đúng origin và kiểm tra nhóm user-agent.
- [ ] Đã xác định crawler có được phép đọc URL hay không.

### Chỉ thị indexing và canonical

- [ ] Đã kiểm tra meta robots trong HTML thực tế.
- [ ] Đã kiểm tra `X-Robots-Tag` trong response header.
- [ ] Đã kiểm tra canonical trong HTML hoặc HTTP header.
- [ ] Không có noindex/canonical mâu thuẫn với mục tiêu URL.
- [ ] URL canonical đích có thể crawl, trả `200` và không noindex ngoài chủ đích.
- [ ] Canonical, sitemap và internal link nhất quán.

### Đối chiếu và xác minh

- [ ] URL được đưa vào sitemap nếu phù hợp và là URL chuẩn indexable.
- [ ] Không còn liên kết nội bộ ưu tiên URL sai hoặc URL redirect không cần thiết.
- [ ] Đã kiểm tra URL Inspection và canonical Google chọn khi dữ liệu có sẵn.
- [ ] Đã kiểm tra cả HTML phản hồi và DOM render khi website dùng JavaScript.
- [ ] Đã ghi nguyên nhân gốc, hành động, người phụ trách và ngày triển khai.
- [ ] Đã kiểm tra lại production sau thay đổi.

## 14. Bài tập tự kiểm tra

Một website có năm URL với cấu hình sau:

| URL | Robots | HTTP | Chỉ thị/canonical | Sitemap |
|---|---|---|---|---|
| `/blog/seo-co-ban/` | Allow | `200` | Không noindex; canonical self | Có |
| `/tim-kiem/?q=seo` | Allow | `200` | `noindex, follow`; canonical self | Có |
| `/san-pham/model-a-cu/` | Allow | `301` đến `/san-pham/model-a/` | URL nguồn còn canonical về chính nó | Có cả URL cũ và mới |
| `/tai-lieu/huong-dan.pdf` | Disallow | Không có request mới từ crawler | Header `X-Robots-Tag: noindex` | Không |
| `/danh-muc/may-loc/` | Allow | `200` | Canonical sang `/` | Có |

**Yêu cầu:**

1. Phân loại xung đột hoặc cấu hình chưa nhất quán của từng URL.
2. Đề xuất mục tiêu và cách sửa cho từng trường hợp.
3. Giải thích vì sao URL PDF bị chặn có thể chưa được crawler đọc `X-Robots-Tag`.
4. Nêu các tín hiệu cần thống nhất sau khi sửa.
5. Xác định cách kiểm tra kết quả trong Search Console và trên website.

**Gợi ý tự đối chiếu:**

- `/blog/seo-co-ban/` có cấu hình phù hợp với mục tiêu index nếu nội dung và các tín hiệu khác cũng đáp ứng.
- `/tim-kiem/?q=seo` có noindex nhưng vẫn nằm trong sitemap. Nếu không muốn index, loại URL khỏi sitemap; giữ crawl được để crawler đọc noindex. Cần kiểm tra các biến thể query khác.
- URL sản phẩm cũ redirect nhưng vẫn có canonical self và nằm trong sitemap. Bỏ URL cũ khỏi sitemap; giữ redirect đến URL mới; canonical self đặt trên trang mới. Cập nhật internal link đến URL mới.
- PDF bị Disallow nên crawler có thể không đọc được `X-Robots-Tag`. Nếu PDF công khai và muốn noindex, cho phép crawl để đọc header. Nếu PDF riêng tư, khóa quyền truy cập ở server thay vì dựa vào robots/noindex.
- Danh mục canonical về trang chủ là tín hiệu đáng ngờ nếu hai trang không trùng hoặc tương tự. Kiểm tra vì sao canonical bị đặt như vậy; nếu danh mục cần index, dùng canonical self và thống nhất sitemap/internal link. Nếu danh mục không cần tồn tại, chọn xử lý phù hợp với trạng thái nội dung.
- Sau sửa, kiểm tra status, robots, header, HTML, canonical, sitemap, internal link và URL Inspection; chờ crawl lại trước khi đánh giá trạng thái index cuối cùng.

### Câu hỏi củng cố

**Câu 1.** Vì sao `Disallow` kết hợp `noindex` có thể không loại được URL khỏi chỉ mục?

**Gợi ý trả lời:** Crawler bị chặn có thể không tải trang để đọc noindex. URL vẫn có thể được biết đến qua nguồn khác và có khả năng xuất hiện mà không có nội dung mô tả đầy đủ.

**Câu 2.** Một URL trả `200` và có canonical self có chắc chắn được index không?

**Gợi ý trả lời:** Không. Cần kiểm tra noindex, robots, chất lượng, nội dung, tính trùng lặp và quyết định của công cụ tìm kiếm.

**Câu 3.** Khi nào nên dùng redirect thay vì canonical?

**Gợi ý trả lời:** Khi URL cũ đã được thay thế vĩnh viễn và người dùng nên được đưa đến URL mới. Canonical phù hợp hơn khi các URL vẫn tồn tại nhưng cần chỉ ra phiên bản đại diện.

**Câu 4.** Vì sao URL `noindex` thường không nên nằm trong sitemap indexable?

**Gợi ý trả lời:** Sitemap nên ưu tiên URL chuẩn mà website muốn công cụ tìm kiếm xem xét lập chỉ mục. Đưa URL noindex vào sitemap tạo tín hiệu không nhất quán.

**Câu 5.** Nếu Google chọn canonical khác với canonical website khai báo, cần làm gì?

**Gợi ý trả lời:** Kiểm tra tính tương đồng nội dung, status URL đích, canonical, internal link, sitemap, redirect và các biến thể URL. Sau đó thống nhất tín hiệu thay vì chỉ lặp lại thẻ canonical.

## 15. Nguồn tham khảo

- **Google Search Central – Introduction to robots.txt:** https://developers.google.com/search/docs/crawling-indexing/robots/intro — vai trò và giới hạn của robots.txt trong việc kiểm soát crawl.
- **Google Search Central – Block search indexing with noindex:** https://developers.google.com/search/docs/crawling-indexing/block-indexing — cách dùng noindex và yêu cầu crawler truy cập để đọc chỉ thị.
- **Google Search Central – How to specify a canonical URL:** https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls — canonical, tín hiệu URL chuẩn và các cách hợp nhất URL.
- **Google Search Central – HTTP status codes, and network and DNS errors:** https://developers.google.com/search/docs/crawling-indexing/http-network-errors — cách Google xử lý status HTTP và lỗi mạng.
- **Google Search Central – Build and submit a sitemap:** https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap — nguyên tắc chọn URL đưa vào sitemap.
- **Google Search Console Help – URL Inspection tool:** https://support.google.com/webmasters/answer/9012289 — kiểm tra URL, trạng thái crawl và thông tin canonical có sẵn.
- **Google Search Console Help – Page indexing report:** https://support.google.com/webmasters/answer/7440203 — phân tích các nhóm trạng thái lập chỉ mục.

Tài liệu của Google mô tả cách crawler xử lý robots, noindex, canonical và status. Hãy kiểm tra tài liệu hiện hành và phản hồi thực tế của URL trước khi thay đổi hàng loạt; các chỉ thị có thể được xử lý lại sau lần crawl tiếp theo chứ không nhất thiết cập nhật tức thời.

## Kết luận

Chẩn đoán indexing cần tách bốn câu hỏi: crawler có được phép truy cập URL không, máy chủ trả trạng thái gì, trang có chỉ thị noindex nào và URL nào được chọn làm canonical. `Disallow` điều khiển crawl chứ không thay thế noindex; noindex cần crawler đọc được; mã HTTP phản ánh trạng thái tài nguyên; canonical là tín hiệu hợp nhất URL chứ không phải lệnh tuyệt đối hoặc redirect. Hãy xác định mục tiêu cho từng URL, thống nhất robots, response, noindex, canonical, sitemap và internal link, sau đó xác minh trên production và Search Console sau khi công cụ tìm kiếm xử lý lại.
