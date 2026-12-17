# Phân biệt trang lỗi 404, tài nguyên đã xóa và lỗi máy chủ

Khi một URL không tải được, nguyên nhân có thể là trang chưa từng tồn tại, nội dung đã bị xóa, đường dẫn bị đổi, một tài nguyên phụ bị thiếu hoặc máy chủ đang gặp sự cố. Các tình huống này có thể tạo ra những phản hồi HTTP khác nhau, nhưng trên giao diện người dùng đôi khi đều chỉ hiện một trang báo lỗi. Nếu xử lý tất cả bằng một trang 404 chung hoặc chuyển hướng về trang chủ, website có thể che giấu lỗi thật, làm mất đường dẫn đến nội dung hữu ích và gây khó khăn cho crawler.

Trong SEO kỹ thuật, cần phân biệt **404 Not Found**, **410 Gone**, các lỗi máy chủ **5xx**, giới hạn truy cập **429**, và **soft 404**. 404 cho biết tài nguyên không được tìm thấy tại URL được yêu cầu; 410 thể hiện rõ tài nguyên đã bị gỡ và không còn sẵn có; 5xx cho biết máy chủ hoặc dịch vụ phụ thuộc không thể hoàn thành yêu cầu; còn soft 404 xảy ra khi trang trông như không tồn tại nhưng máy chủ lại trả mã thành công như 200. Mỗi loại cần cách xử lý khác nhau.

Một URL trả 404 không tự động khiến toàn bộ website bị phạt hoặc mất thứ hạng. Website có thể có những URL cũ, URL nhập sai hoặc tài nguyên đã bị xóa một cách bình thường. Vấn đề SEO xuất hiện khi URL quan trọng bị lỗi ngoài ý muốn, liên kết nội bộ tiếp tục dẫn đến trang không tồn tại, sitemap còn khai báo URL lỗi, trang đã xóa bị chuyển hướng không liên quan hoặc sự cố máy chủ kéo dài làm crawler không thể truy cập nội dung.

Sau bài học, người học có thể:

- Giải thích ý nghĩa của 404, 410, 5xx, 429 và soft 404.
- Phân biệt lỗi của tài liệu HTML với lỗi của ảnh, CSS, JavaScript, font và API.
- Chọn giữa khôi phục trang, redirect, trả 404 hoặc 410 theo vòng đời nội dung.
- Thiết kế trang 404 hữu ích nhưng vẫn trả đúng mã HTTP.
- Xử lý sản phẩm hết hàng, ngừng kinh doanh, bài viết bị gỡ và URL đổi cấu trúc.
- Nhận diện lỗi 5xx do ứng dụng, database, CDN, proxy hoặc dịch vụ phụ thuộc.
- Dùng 503 và Retry-After phù hợp khi dịch vụ tạm thời không khả dụng.
- Phát hiện soft 404, lỗi cache và phản hồi sai từ SPA/CDN.
- Kiểm tra URL lỗi bằng crawler, log máy chủ, Search Console và analytics.
- Xây quy trình ưu tiên, khắc phục và theo dõi để tránh lỗi tái diễn.

## 1. Hiểu ý nghĩa của mã trạng thái HTTP

HTTP status code cho biết kết quả xử lý một request. Công cụ tìm kiếm, trình duyệt, CDN và hệ thống giám sát dùng mã này để quyết định cách xử lý tiếp theo. Vì vậy, mã trạng thái cần phản ánh đúng tình trạng của tài nguyên, không chỉ được chọn để làm giao diện trông thân thiện.

### Các nhóm mã trạng thái

| Nhóm | Ý nghĩa khái quát | Ví dụ |
|---|---|---|
| 2xx | Request được xử lý thành công | 200 OK, 204 No Content |
| 3xx | Cần hoặc đã chuyển hướng | 301, 302, 307, 308 |
| 4xx | Request có vấn đề hoặc tài nguyên không thể được cung cấp theo yêu cầu | 400, 401, 403, 404, 410, 429 |
| 5xx | Máy chủ không thể hoàn thành một request có vẻ hợp lệ | 500, 502, 503, 504 |

Đối với SEO, không nên chỉ nhìn trang hiển thị trong trình duyệt. Cần kiểm tra status của response tài liệu, response cuối sau redirect và response của các tài nguyên phụ.

### Phân biệt trang HTML và tài nguyên phụ

Một trang sản phẩm có thể trả 200 trong khi ảnh sản phẩm trả 404. Khi đó URL tài liệu vẫn tồn tại, nhưng một tài nguyên được nhúng trong trang bị thiếu. Ngược lại, HTML có thể trả 404 dù CSS và JavaScript của website vẫn tải thành công.

| Đối tượng | Ví dụ | Hệ quả có thể có |
|---|---|---|
| HTML document | `/san-pham/may-loc-a/` | Trang không tồn tại hoặc không thể truy cập. |
| Image | `/media/may-loc-a.webp` | Thiếu hình ảnh; có thể ảnh hưởng trải nghiệm và khả năng khám phá ảnh. |
| CSS | `/assets/product.css` | Bố cục hoặc trạng thái hiển thị bị lỗi. |
| JavaScript | `/assets/product.js` | Nội dung hoặc chức năng phụ thuộc script có thể không render. |
| API | `/api/products/123` | Dữ liệu động như giá, tồn kho hoặc nội dung có thể không tải. |
| Font | `/assets/site.woff2` | Kiểu chữ hoặc bố cục thay đổi, thường không làm tài liệu HTML biến mất. |

Khi báo cáo lỗi, luôn ghi rõ URL nào trả mã lỗi và URL đó là tài liệu hay tài nguyên. Không gọi một ảnh 404 là “trang 404” nếu HTML của trang vẫn trả 200.

## 2. Phân biệt 404 Not Found và 410 Gone

404 và 410 đều thuộc nhóm 4xx và cho biết tài nguyên không được cung cấp tại URL hiện tại. Điểm khác biệt nằm ở thông điệp về vòng đời tài nguyên.

### 404 Not Found

404 cho biết máy chủ không tìm thấy tài nguyên được yêu cầu. Mã này phù hợp khi:

- URL bị nhập sai hoặc không tồn tại.
- Trang chưa từng được tạo.
- Không xác định chắc chắn tài nguyên đã bị xóa vĩnh viễn hay chỉ tạm thời không tìm thấy.
- Một route không có bản ghi tương ứng.
- Trang cũ đã bị gỡ và website không cần thể hiện một trạng thái “đã xóa vĩnh viễn” riêng.

404 không có nghĩa toàn bộ website có lỗi. Một số URL 404 là kết quả bình thường của việc người dùng nhập sai đường dẫn, website khác liên kết nhầm hoặc tài nguyên đã hết vòng đời.

### 410 Gone

410 cho biết tài nguyên đã bị gỡ và việc không còn cung cấp tài nguyên đó là có chủ đích. Mã này phù hợp khi website biết URL đã bị loại bỏ vĩnh viễn và không có trang thay thế tương đương.

Ví dụ:

- Một chương trình khuyến mãi đã kết thúc và trang được gỡ hoàn toàn.
- Một tài liệu đã bị thu hồi, không còn phiên bản thay thế công khai.
- Một trang thử nghiệm được xóa vĩnh viễn và không cần chuyển người dùng sang nội dung khác.

Không dùng 410 chỉ vì một trang tạm thời không tải được hoặc một sản phẩm đang hết hàng. Nếu tài nguyên dự kiến trở lại, cần giữ trang hoặc sử dụng phản hồi phù hợp với trạng thái tạm thời.

### So sánh 404 và 410

| Tiêu chí | 404 Not Found | 410 Gone |
|---|---|---|
| Thông điệp | Không tìm thấy tài nguyên tại URL | Tài nguyên đã bị gỡ có chủ đích |
| Trường hợp phù hợp | URL sai, không tồn tại hoặc tình trạng xóa chưa cần phân biệt rõ | URL được xác nhận đã gỡ vĩnh viễn |
| Có cần redirect? | Chỉ khi có trang thay thế thực sự phù hợp | Chỉ khi có trang thay thế thực sự phù hợp |
| Sitemap | Không nên tiếp tục liệt kê như URL cần index | Không nên tiếp tục liệt kê như URL cần index |
| Internal links | Sửa hoặc loại liên kết trỏ đến URL không tồn tại | Sửa hoặc loại liên kết trỏ đến URL đã gỡ |

Đối với Google Search, cả 404 và 410 đều là tín hiệu URL không còn nội dung để lập chỉ mục. Không nên chọn 410 với kỳ vọng chắc chắn được loại khỏi chỉ mục nhanh hơn trong mọi tình huống. Hãy chọn mã phản ánh đúng trạng thái tài nguyên và duy trì tín hiệu nhất quán.

### 404/410 không phải hình phạt SEO

Google có thể loại URL trả 404 hoặc 410 khỏi chỉ mục theo thời gian. Điều đó không đồng nghĩa website bị phạt. Cần tập trung xử lý các URL đáng lẽ phải hoạt động, các liên kết nội bộ bị hỏng và các URL quan trọng còn giá trị nhưng bị xóa nhầm.

Không cần cố biến mọi URL 404 thành 200. Nếu trang không tồn tại và không có nội dung thay thế, trả 404/410 đúng là lựa chọn chính xác.

## 3. Phân biệt lỗi máy chủ 5xx

Mã 5xx cho biết máy chủ không thể hoàn thành request. Khác với 404/410, lỗi 5xx thường hàm ý sự cố ở máy chủ hoặc dịch vụ mà máy chủ phụ thuộc, có thể chỉ tạm thời.

### Các mã 5xx thường gặp

| Mã | Tên | Ý nghĩa và nguyên nhân thường gặp |
|---|---|---|
| 500 | Internal Server Error | Ứng dụng phát sinh exception, cấu hình sai hoặc lỗi không được xử lý. |
| 501 | Not Implemented | Máy chủ không hỗ trợ chức năng hoặc phương thức được yêu cầu. |
| 502 | Bad Gateway | Proxy/gateway nhận phản hồi không hợp lệ từ upstream. |
| 503 | Service Unavailable | Dịch vụ tạm thời không khả dụng, bảo trì hoặc quá tải. |
| 504 | Gateway Timeout | Proxy/gateway không nhận được phản hồi upstream đúng hạn. |

Một số CDN có mã mở rộng riêng như 520 hoặc 522. Khi gặp mã không chuẩn, cần tra tài liệu của nhà cung cấp và kiểm tra log ở cả CDN lẫn máy chủ gốc.

### Vì sao 5xx ảnh hưởng đến SEO?

Nếu crawler liên tục nhận 5xx, công cụ tìm kiếm có thể giảm tốc độ crawl để tránh gây thêm tải cho website. Nếu lỗi kéo dài, URL có thể được crawl lại ít hơn, nội dung mới khó được cập nhật và trạng thái lập chỉ mục có thể bị ảnh hưởng. Người dùng cũng không thể truy cập nội dung, dẫn đến mất cơ hội kinh doanh.

Một vài response 5xx ngắn hạn không tự động khiến toàn bộ website mất index. Cần đánh giá tần suất, thời gian kéo dài, số URL bị ảnh hưởng và nhóm trang gặp lỗi.

### Nguyên nhân thường gặp

- CPU, RAM hoặc connection pool quá tải.
- Database chậm, hết kết nối hoặc query lỗi.
- Deploy chứa lỗi runtime hoặc cấu hình thiếu.
- API bên thứ ba không phản hồi.
- Proxy/CDN không kết nối được origin.
- Timeout giữa các tầng ứng dụng.
- WAF hoặc rate limit cấu hình sai và trả mã không phù hợp.
- Cache hoặc object storage thiếu tài nguyên cần thiết.
- Tác vụ đồng bộ dữ liệu làm nghẽn hệ thống trong giờ cao điểm.

### 5xx khác 404 như thế nào?

404 nói rằng tài nguyên không được tìm thấy tại URL đó. 5xx nói rằng máy chủ không thể hoàn thành request. Nếu một trang sản phẩm tồn tại nhưng database tạm thời không truy cập được, không nên trả 404 vì điều đó mô tả sai vòng đời nội dung. Cần trả mã lỗi máy chủ phù hợp, khắc phục sự cố và cho phép crawler thử lại sau.

## 4. Hiểu 503 Service Unavailable và Retry-After

503 phù hợp khi website hoặc một dịch vụ tạm thời không thể phục vụ request, ví dụ bảo trì có kế hoạch hoặc quá tải cần thời gian phục hồi.

### Khi nào dùng 503?

- Bảo trì toàn website trong một khoảng thời gian dự kiến.
- Dịch vụ đang phục hồi sau sự cố.
- Một hệ thống phụ thuộc tạm thời không khả dụng và trang không thể cung cấp nội dung đúng.
- Máy chủ cần giảm tải tạm thời và không thể phục vụ request an toàn.

Không dùng 503 cho URL đã bị xóa vĩnh viễn. Không dùng 404 để che giấu tình trạng quá tải. Chọn mã theo trạng thái thật của tài nguyên.

### Retry-After

Response 503 có thể kèm header `Retry-After` để chỉ thời điểm hoặc khoảng thời gian mà client nên chờ trước khi thử lại.

Ví dụ:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3600
Content-Type: text/html; charset=utf-8
```

Giá trị `3600` biểu thị số giây chờ. Header cũng có thể dùng một ngày HTTP hợp lệ. Chỉ cung cấp thời gian có cơ sở; không đặt một mốc tùy tiện quá dài hoặc đã qua.

### Bảo trì có kế hoạch

Khi bảo trì:

1. Ước lượng thời gian gián đoạn và chuẩn bị trang thông báo ngắn gọn.
2. Trả 503 cho các URL tạm thời không thể phục vụ.
3. Dùng Retry-After nếu có thời gian dự kiến đáng tin cậy.
4. Giữ các tài nguyên hoặc endpoint không bị ảnh hưởng hoạt động bình thường nếu có thể.
5. Khôi phục 200 cho trang hoạt động ngay sau khi bảo trì kết thúc.
6. Theo dõi log để xác nhận crawler và người dùng truy cập bình thường.

Không trả 200 cho trang thông báo bảo trì nếu nội dung thật không thể truy cập. Phản hồi 200 có thể khiến trang bảo trì bị xem như nội dung hợp lệ hoặc gây soft 404.

### Không duy trì 503 vô thời hạn

503 là tín hiệu tạm thời. Nếu website ngừng hoạt động trong thời gian dài, cần đánh giá phương án phục hồi, di chuyển hoặc kết thúc dịch vụ. Không để URL quan trọng trả 503 kéo dài mà không có kế hoạch.

## 5. Phân biệt 429 Too Many Requests và lỗi 5xx

429 cho biết server hoặc một lớp trung gian đang giới hạn số lượng request. Dù thuộc nhóm 4xx, 429 có thể ảnh hưởng hoạt động crawl tương tự một vấn đề năng lực phục vụ nếu crawler hợp lệ bị giới hạn quá mức.

### Nguyên nhân phổ biến

- Rate limit đặt quá thấp.
- WAF nhận diện nhầm crawler là bot độc hại.
- API quota bị dùng hết.
- Một số URL tạo ra lượng request lớn bất thường.
- Retry từ ứng dụng tạo vòng lặp request.
- CDN giới hạn theo IP hoặc vùng mà không phân biệt hợp lý.

### Cách xử lý

- Kiểm tra response header và log rate limiter.
- Phân biệt request crawler hợp lệ với bot giả mạo bằng quy trình xác minh.
- Điều chỉnh ngưỡng dựa trên năng lực thực tế của máy chủ.
- Giảm request trùng, cache dữ liệu và sửa client retry quá mức.
- Dùng `Retry-After` khi cần hướng dẫn thời điểm thử lại.
- Theo dõi 429 theo endpoint, host, IP và thời gian.

Không nên bỏ mọi giới hạn truy cập để crawler có thể gửi request không kiểm soát. Mục tiêu là phục vụ crawler hợp lệ trong phạm vi hạ tầng chịu được.

## 6. Nhận diện soft 404

Soft 404 là tình huống trang có vẻ như không tồn tại hoặc không có nội dung hữu ích nhưng máy chủ lại trả mã thành công, thường là 200. Công cụ tìm kiếm có thể nhận diện đây là soft 404 và không lập chỉ mục URL.

### Ví dụ soft 404

- URL sản phẩm không có bản ghi nhưng template vẫn trả 200 với nội dung “Không tìm thấy sản phẩm”.
- Trang tìm kiếm không có kết quả trả 200 với nội dung gần như trống.
- Trang bài viết đã bị xóa nhưng route SPA vẫn trả app shell 200.
- URL sai slug trả trang chủ với mã 200.
- Một trang lỗi chung trả 200 thay vì status 404.

### Vì sao soft 404 gây vấn đề?

Mã HTTP nói tài liệu được phục vụ thành công trong khi nội dung lại thể hiện tài nguyên không tồn tại. Điều này tạo tín hiệu không nhất quán, có thể khiến crawler tiếp tục xử lý URL như trang hợp lệ hoặc phải tự phân loại thành soft 404.

### Cách khắc phục

| Tình trạng thực tế | Phản hồi phù hợp |
|---|---|
| Trang không tồn tại | 404 |
| Trang đã bị gỡ vĩnh viễn | 410 |
| Trang có nội dung thay thế tương đương | Redirect đến URL thay thế |
| Trang tạm thời không thể phục vụ | 503 hoặc mã lỗi tạm thời phù hợp |
| Trang tồn tại nhưng kết quả tìm kiếm nội bộ không có kết quả | Xác định chính sách nội dung; không mặc định trả 404 nếu đây vẫn là trang tìm kiếm hợp lệ cho người dùng |

Không dùng `noindex` để che soft 404 trong khi vẫn trả 200 nếu nội dung thực tế là trang không tồn tại. Hãy sửa status code hoặc cung cấp nội dung hữu ích thực sự.

## 7. Thiết kế trang 404 hữu ích và đúng mã HTTP

Trang 404 tùy chỉnh có thể giúp người dùng tìm lại nội dung, nhưng vẫn phải trả HTTP 404. Nội dung trang thân thiện không làm thay đổi ý nghĩa của mã trạng thái.

### Thành phần nên có

- Thông báo rõ trang không tìm thấy.
- Liên kết về trang chủ.
- Liên kết đến danh mục hoặc chủ đề phổ biến có liên quan.
- Ô tìm kiếm nội bộ nếu chức năng tìm kiếm hoạt động tốt.
- Gợi ý kiểm tra URL hoặc quay lại trang trước.
- Thiết kế phù hợp với giao diện website và thiết bị di động.
- Không hiển thị stack trace, thông tin máy chủ hoặc dữ liệu nội bộ.

### Ví dụ trang 404

```html
<main>
  <h1>Không tìm thấy trang</h1>
  <p>Đường dẫn này có thể đã thay đổi hoặc nội dung không còn tồn tại.</p>
  <a href="/">Về trang chủ</a>
  <a href="/san-pham/">Khám phá sản phẩm</a>
</main>
```

Máy chủ hoặc ứng dụng cần trả response tương tự:

```http
HTTP/1.1 404 Not Found
Content-Type: text/html; charset=utf-8
```

### Không để trang 404 trả 200

Một số website dùng JavaScript để thay nội dung trang lỗi nhưng server vẫn trả 200. Đây có thể trở thành soft 404. Cần cấu hình tầng server/router để trả đúng status ngay cả khi dùng trang lỗi tùy chỉnh.

### Tránh biến trang 404 thành trang điều hướng quá tải

Không cần liệt kê hàng trăm liên kết hoặc nhồi từ khóa vào trang lỗi. Hãy giúp người dùng quay lại hành trình phù hợp bằng một số lựa chọn rõ ràng. Trang 404 không phải landing page SEO để cố xếp hạng.

## 8. Phân biệt lỗi trang HTML và lỗi tài nguyên đã xóa

Một website có thể trả 404 cho một file ảnh, script hoặc stylesheet mà trang HTML chính vẫn hoạt động. Cần đánh giá tác động của tài nguyên trước khi quyết định phục hồi, thay thế hay loại bỏ tham chiếu.

### Ảnh bị xóa hoặc đổi tên

Nếu ảnh sản phẩm quan trọng trả 404:

- Kiểm tra ảnh có được chuyển sang URL mới không.
- Cập nhật `src`, `srcset`, CSS background và sitemap hình ảnh nếu có.
- Nếu có ảnh thay thế đúng sản phẩm, cập nhật trực tiếp tham chiếu.
- Nếu ảnh không còn và không có thay thế, loại tham chiếu khỏi trang.
- Không redirect mọi ảnh mất sang một ảnh mặc định không liên quan.

Ảnh có thể được Google Images khám phá riêng. Nếu ảnh còn giá trị và được thay URL, cập nhật liên kết đến file mới; redirect có thể dùng khi cần duy trì URL cũ và có ảnh thay thế tương ứng.

### JavaScript hoặc CSS bị xóa

Nếu HTML vẫn tham chiếu bundle cũ đã bị xóa, người dùng có thể thấy trang lỗi hoặc thiếu nội dung. Kiểm tra thứ tự deploy, cache HTML/CDN và manifest asset. Cần phục hồi file hoặc cập nhật HTML sang bundle hiện hành.

Nếu tài nguyên đã bị loại bỏ có chủ đích, xóa tham chiếu khỏi HTML và stylesheet. Không để trang liên tục yêu cầu file 404.

### API endpoint bị xóa

Nếu endpoint API không còn được sử dụng, frontend cần ngừng gọi endpoint đó. Nếu endpoint là nguồn dữ liệu chính của trang, việc trả 404 có thể làm nội dung không render. Kiểm tra API contract, route và trạng thái dữ liệu trước khi kết luận tài nguyên không cần thiết.

### Font hoặc tài nguyên phụ

Font hoặc icon bị xóa thường không khiến URL HTML bị loại khỏi chỉ mục, nhưng có thể ảnh hưởng bố cục và trải nghiệm. Sửa nếu nó ảnh hưởng khả năng đọc hoặc chức năng; nếu đã bỏ khỏi thiết kế, loại tham chiếu cũ.

## 9. Xử lý nội dung đã xóa hoặc không còn kinh doanh

Quyết định với trang đã xóa cần dựa trên vòng đời nội dung, mức độ tương đương của trang thay thế và giá trị còn lại của URL cũ.

### Sản phẩm tạm thời hết hàng

Nếu sản phẩm dự kiến có hàng trở lại:

- Giữ URL sản phẩm hoạt động.
- Trả 200 với thông tin hết hàng rõ ràng.
- Hiển thị thời gian dự kiến nếu có dữ liệu đáng tin cậy.
- Đề xuất sản phẩm thay thế nhưng không thay toàn bộ nội dung trang.
- Giữ nội dung, đánh giá và thông số có giá trị.

Không trả 404 chỉ vì tồn kho hiện bằng 0.

### Sản phẩm ngừng kinh doanh vĩnh viễn

Đánh giá các trường hợp:

| Tình huống | Hướng xử lý |
|---|---|
| Có model mới thay thế trực tiếp, cùng mục đích và phù hợp người dùng | Redirect đến model mới hoặc trang thay thế tương đương. |
| Trang cũ còn giá trị tham khảo, hướng dẫn hoặc thông tin hỗ trợ | Có thể giữ trang 200 với trạng thái ngừng kinh doanh và nội dung hữu ích. |
| Không có sản phẩm thay thế, không còn giá trị và không có nhu cầu duy trì | Trả 404 hoặc 410; gỡ khỏi sitemap và sửa internal links. |
| Có danh mục thay thế nhưng không tương đương trực tiếp | Cân nhắc giữ trang lưu trữ hoặc trả 404/410; không tự động redirect về danh mục chung. |

Không redirect toàn bộ sản phẩm đã ngừng bán về trang chủ hoặc danh mục rộng chỉ để tránh 404. Redirect cần có đích thực sự đáp ứng nhu cầu thay thế.

### Bài viết hoặc tài liệu bị gỡ

- Nếu nội dung chỉ chuyển URL: redirect một-một đến URL mới.
- Nếu nội dung được hợp nhất vào bài khác: redirect đến bài mới nếu nội dung mới bao phủ hợp lý chủ đề cũ.
- Nếu nội dung vẫn hữu ích nhưng cần cập nhật: khôi phục hoặc cập nhật trang thay vì xóa.
- Nếu nội dung không còn giá trị và không có thay thế: 404/410.
- Nếu tài liệu bị gỡ vì quyền riêng tư hoặc pháp lý: xử lý theo yêu cầu truy cập và chính sách liên quan, không để bản sao công khai còn truy cập được.

### Trang chiến dịch hết hạn

Tùy giá trị:

- Giữ trang và cập nhật thành thông tin chiến dịch đã kết thúc nếu người dùng vẫn có nhu cầu tra cứu.
- Chuyển nội dung sang trang sự kiện/lịch sử có ý nghĩa.
- Redirect đến chiến dịch hiện tại chỉ khi đó là lựa chọn thay thế hợp lý.
- Trả 404/410 nếu trang không còn giá trị và không có nội dung thay thế.

## 10. Khi nào nên redirect thay vì trả 404/410?

Redirect phù hợp khi có một URL đích thay thế thực sự tương đương hoặc đáp ứng cùng nhiệm vụ người dùng. Nó không phải cách mặc định để xử lý mọi URL lỗi.

### Trường hợp nên redirect

- URL đổi slug nhưng nội dung vẫn là cùng trang.
- Website chuyển host hoặc giao thức.
- Một bài cũ được hợp nhất vào bài mới bao phủ nội dung cũ.
- Sản phẩm cũ được thay bằng model kế nhiệm tương đương.
- URL danh mục được thay bằng cấu trúc mới có cùng phạm vi.

### Trường hợp không nên redirect

- URL nhập sai không có đích tương đương.
- Trang bị xóa và không có nội dung thay thế.
- Mọi URL lỗi đều bị chuyển về trang chủ.
- URL sản phẩm cũ bị chuyển đến một sản phẩm không liên quan.
- URL spam hoặc URL ngẫu nhiên bị chuyển về landing page chỉ để tránh 404.

### Tránh redirect chain và loop

Sau khi redirect, kiểm tra URL cũ đi thẳng đến đích cuối. Không để nhiều bước qua HTTP, www, dấu gạch chéo và slug mới. Cập nhật internal links và sitemap để dùng URL đích, thay vì phụ thuộc redirect lâu dài.

### Redirect tạm thời và lâu dài

- 301/308 thường dùng cho chuyển đổi lâu dài.
- 302/307 thường dùng khi thay đổi tạm thời và URL cũ dự kiến quay lại.

Không chọn mã chỉ theo thói quen; cần xác định vòng đời URL và hành vi ứng dụng.

## 11. Phát hiện lỗi bằng crawler, Search Console và log

Mỗi nguồn dữ liệu có một góc nhìn riêng. Kết hợp chúng để phân biệt URL lỗi thực sự, URL bị gỡ có chủ đích và sự cố tạm thời.

### Crawl website

Chạy crawler nội bộ từ trang chủ, sitemap và các hub chính. Thu thập:

- URL và source URL.
- HTTP status và response cuối.
- Redirect target và số bước redirect.
- Loại tài nguyên: HTML, image, CSS, JS, API.
- Canonical và meta robots.
- Inlinks, anchor text và crawl depth.
- URL có trong sitemap hay không.

Phân tích theo template và nguồn liên kết để xác định lỗi phát sinh từ đâu. Một URL 404 không có inlink có thể là URL cũ bên ngoài; một URL 404 được liên kết từ menu là lỗi cần sửa ngay.

### Google Search Console

Các báo cáo hữu ích gồm:

- **Page indexing:** nhóm URL không được index, ví dụ Not found (404), Soft 404, Server error (5xx) hoặc trạng thái liên quan.
- **URL Inspection:** trạng thái cụ thể của URL, lần crawl được báo cáo và khả năng kiểm tra trực tiếp.
- **Crawl stats:** phản hồi máy chủ, loại file và hoạt động crawl nếu property có dữ liệu.
- **Sitemaps:** trạng thái đọc sitemap và số URL được phát hiện.
- **Performance:** URL còn nhận impressions/clicks hay không trước và sau sự cố.

Tên nhóm và giao diện có thể thay đổi. Không kết luận mọi URL xuất hiện trong báo cáo 404 đều là lỗi cần khôi phục. Kiểm tra xem URL có thuộc tập nội dung cần tồn tại hay đã được gỡ đúng chủ đích.

### Log máy chủ

Log giúp xác định crawler đã yêu cầu URL nào và máy chủ trả mã gì. Ghi nhận:

- Thời gian request.
- URL và query string.
- User-agent và IP nguồn nếu được lưu hợp lệ.
- HTTP status.
- Response time và kích thước response.
- Host, upstream hoặc CDN edge.
- Request ID/correlation ID nếu có.

Không tin user-agent đơn lẻ để xác nhận Googlebot. Khi cần xác minh crawler, dùng quy trình chính thức dựa trên DNS/IP.

### Analytics và dữ liệu kinh doanh

Analytics có thể cho biết URL lỗi còn nhận traffic từ organic, referral, email hoặc quảng cáo không. Dữ liệu backlink giúp xác định URL cũ còn liên kết bên ngoài có giá trị. Dữ liệu chuyển đổi hoặc hỗ trợ giúp đánh giá tác động nếu trang biến mất.

Không phải mọi URL có backlink đều cần redirect. Cần xác định backlink có liên quan và có trang thay thế thực sự phù hợp hay không.

## 12. Chẩn đoán lỗi 5xx theo tầng hạ tầng

Khi nhiều URL trả 5xx, cần xác định lỗi bắt đầu ở tầng nào. Một trang có thể đi qua CDN, reverse proxy, web server, application server, database và API phụ thuộc.

### Phân tầng kiểm tra

| Tầng | Dấu hiệu | Bằng chứng cần kiểm tra |
|---|---|---|
| CDN/WAF | 5xx hoặc mã riêng của nhà cung cấp, lỗi theo edge | CDN logs, origin health, cache status, WAF events. |
| Reverse proxy/load balancer | 502/503/504 | Upstream status, connection reset, timeout và health check. |
| Web server | 500 hoặc lỗi route | Error log, rewrite rules, worker/process status. |
| Application | Exception, lỗi code hoặc deploy | Stack trace, release ID, application logs. |
| Database | Query timeout, hết connection | Slow query, connection pool, lock và tài nguyên. |
| API phụ thuộc | Một endpoint bên ngoài không phản hồi | Request ID, latency, timeout, circuit breaker. |
| Storage/cache | File hoặc object không sẵn sàng | Cache hit/miss, object availability, permission và invalidation. |

### Phân biệt lỗi diện rộng và lỗi theo URL

- Nếu mọi trang cùng trả 503, kiểm tra hạ tầng hoặc dịch vụ dùng chung.
- Nếu chỉ một template trả 500, kiểm tra logic ứng dụng của template.
- Nếu chỉ một số URL trả 404, kiểm tra dữ liệu và route tương ứng.
- Nếu lỗi chỉ xảy ra ở một CDN edge, kiểm tra cache và đồng bộ tài nguyên.
- Nếu lỗi tăng vào giờ đồng bộ dữ liệu, kiểm tra tranh chấp CPU, database và API.

### Theo dõi thời gian phản hồi

Không chỉ đếm status. Một endpoint có thể trả 200 nhưng phản hồi quá chậm khiến request bị timeout ở proxy hoặc crawler. Theo dõi p50, p95, p99, timeout rate và tải hệ thống theo thời gian.

### Kiểm tra cache

CDN có thể cache trang 404 hoặc response lỗi. Nếu nội dung vừa được khôi phục nhưng edge vẫn trả 404 cũ, cần kiểm tra TTL và invalidation. Ngược lại, cache một response 200 lỗi có thể làm soft 404 tiếp tục xuất hiện sau khi ứng dụng đã sửa.

Cache status và `Age` header có thể giúp nhận diện response được phục vụ từ cache. Khi purge, chỉ làm theo phạm vi cần thiết và xác minh lại từ nhiều edge nếu website dùng CDN phân tán.

## 13. Xử lý lỗi trong website dùng SPA và JavaScript routing

Single Page Application (SPA) có thể trả cùng một app shell cho nhiều route rồi để JavaScript quyết định nội dung. Nếu server luôn trả 200 cho mọi path, URL không tồn tại có thể trở thành soft 404.

### Catch-all route trả 200

Ví dụ người dùng truy cập `/bai-viet-khong-ton-tai/`. Server trả HTML ứng dụng 200, sau đó client router hiển thị “Không tìm thấy trang”. Nếu status ban đầu vẫn là 200, crawler có thể nhận phản hồi không phản ánh đúng tình trạng URL.

### Cách khắc phục

- Cấu hình server hoặc framework xác định route không tồn tại và trả 404.
- Với SSR, trả status 404 cùng HTML trang lỗi.
- Với static hosting, cấu hình error document và status theo khả năng nền tảng; tránh rewrite mọi URL về 200 nếu không có logic status đúng.
- Bảo đảm route hợp lệ trả 200 và route không tồn tại trả 404.
- Kiểm tra trực tiếp URL sâu, không chỉ điều hướng từ trang chủ.

### Kiểm tra nội dung render

Trang lỗi có thể được render bằng JavaScript nhưng status vẫn do server quyết định. Kiểm tra cả response HTML ban đầu, DOM sau render và status cuối. Không chỉ nhìn giao diện 404 trên trình duyệt.

## 14. Quản lý 404 trong sitemap và liên kết nội bộ

Sitemap nên chứa URL chuẩn, công khai, trả 200 và được chọn để index. URL 404/410 không nên tiếp tục được liệt kê như URL mục tiêu.

### Khi URL bị xóa

1. Gỡ URL khỏi sitemap.
2. Cập nhật sitemap index nếu shard hoặc nhóm sitemap thay đổi.
3. Sửa internal links trỏ đến URL đã xóa.
4. Chọn redirect nếu có nội dung thay thế tương đương; nếu không, trả 404/410.
5. Kiểm tra breadcrumb, menu, related links và dữ liệu có cấu trúc.
6. Lưu quyết định và thời điểm gỡ để đối chiếu báo cáo sau này.

### Khi URL được khôi phục

- Phục hồi nội dung và trả 200.
- Kiểm tra canonical, robots và khả năng truy cập.
- Thêm URL vào sitemap nếu cần index.
- Khôi phục internal links phù hợp.
- Kiểm tra cache/CDN không còn giữ response 404 cũ.
- Dùng URL Inspection cho một số URL quan trọng nếu phù hợp, sau khi đã xác minh.

### Sửa liên kết nội bộ bị hỏng

Không chỉ xử lý URL đích. Tìm source URL và anchor text đã dẫn đến 404. Nếu trang đích có URL mới, cập nhật liên kết để trỏ trực tiếp đến URL mới. Nếu nội dung bị gỡ, xóa liên kết hoặc thay bằng tài nguyên khác phù hợp.

## 15. Quy trình ưu tiên xử lý lỗi

Không nên xử lý theo thứ tự URL xuất hiện trong báo cáo. Hãy đánh giá tác động, tính khẩn cấp, nguyên nhân và phạm vi ảnh hưởng.

### Mức ưu tiên gợi ý

| Mức | Tình huống | Hành động |
|---|---|---|
| P0 – Khẩn cấp | Nhiều trang quan trọng trả 5xx; trang chủ/sản phẩm chính không truy cập được; deploy gây lỗi diện rộng. | Khôi phục dịch vụ, rollback hoặc sửa hạ tầng ngay; cập nhật người phụ trách sự cố. |
| P1 – Cao | Trang có traffic/chuyển đổi hoặc backlink quan trọng bị 404 nhầm; sitemap lớn chứa URL lỗi; template tạo soft 404 hàng loạt. | Sửa nguyên nhân gốc, phục hồi hoặc redirect đúng và kiểm tra toàn nhóm. |
| P2 – Trung bình | Internal links đến URL cũ, tài nguyên quan trọng bị thiếu hoặc lỗi 404 theo một nhóm nhỏ. | Lập kế hoạch sửa theo template và cập nhật tham chiếu. |
| P3 – Thấp | URL nhập sai không có inlink, URL spam hoặc tài nguyên phụ không còn được dùng. | Giữ 404/410 đúng, ghi nhận và không cần phục hồi nếu không có giá trị. |

### Các yếu tố đánh giá

- Giá trị traffic, chuyển đổi hoặc hỗ trợ của trang.
- Backlink và referral còn trỏ đến URL.
- Số lượng URL và template bị ảnh hưởng.
- Lỗi là tạm thời hay nội dung đã bị gỡ vĩnh viễn.
- Có trang thay thế tương đương hay không.
- URL còn trong sitemap hoặc có internal links không.
- Mức độ ảnh hưởng người dùng và hoạt động kinh doanh.
- Khả năng sửa nhanh và rủi ro phát sinh khi redirect/khôi phục.

### Sửa theo nhóm nguyên nhân

Nếu hàng nghìn URL trả soft 404 vì một route SPA, sửa router/server response. Nếu nhiều trang sản phẩm trả 5xx vì database connection pool, sửa tầng dữ liệu. Nếu sitemap chứa URL bị gỡ do pipeline xuất bản không đồng bộ, sửa pipeline thay vì xóa thủ công từng dòng.

## 16. Ví dụ thực hành: website thương mại điện tử

### Bối cảnh giả định

Một website bán thiết bị gia dụng ghi nhận các trường hợp sau trong một đợt audit:

| Nhóm | Dữ liệu | Giá trị và tình trạng |
|---|---|---|
| A. Trang sản phẩm đang bán | 120 URL trả 404 sau deploy route mới | Cần hoạt động; có impressions và đơn hàng trước đó. |
| B. Sản phẩm tạm hết hàng | 340 URL vẫn có bản ghi sản phẩm, tồn kho bằng 0 | Dự kiến nhập lại trong vài tuần. |
| C. Sản phẩm ngừng kinh doanh | 85 URL không còn bản ghi; 20 URL có model kế nhiệm tương đương | Cần phân biệt URL có trang thay thế và URL không có. |
| D. Bài viết cũ | 12 URL bị xóa; 5 URL đã được hợp nhất vào bài hướng dẫn mới | Cần cập nhật redirect và sitemap. |
| E. Lỗi máy chủ | 5xx tăng trong giờ đồng bộ tồn kho, ảnh hưởng nhiều template | Sự cố có tính tạm thời và lặp lại. |
| F. URL sai ngẫu nhiên | Nhiều URL không có inlink hoặc dữ liệu trong CMS | Không có nội dung thay thế. |

Các số liệu trên là giả định học tập. Nhóm cần xác minh log, CMS, Search Console và tình trạng nội dung trước khi chọn hành động.

### Phân loại và hướng xử lý

| Nhóm | Mã/hành động phù hợp | Việc cần làm |
|---|---|---|
| A | Khôi phục và trả 200 | Kiểm tra route, rewrite và deploy; xác nhận 120 URL hoạt động lại. |
| B | Giữ 200 | Hiển thị trạng thái hết hàng và thông tin hữu ích; không xóa URL chỉ vì tồn kho bằng 0. |
| C | Redirect một phần; 404/410 phần còn lại | Chuyển 20 URL đến model thay thế tương đương; URL không có thay thế trả 404/410. |
| D | Redirect 5 URL; 404/410 7 URL còn lại tùy vòng đời | Cập nhật sitemap và internal links; giữ redirect đến nội dung hợp nhất. |
| E | 503 khi thực sự tạm thời không thể phục vụ; sửa nguyên nhân 5xx | Điều tra database, tác vụ nền và timeout; theo dõi sau deploy. |
| F | 404 | Không redirect hàng loạt về trang chủ; theo dõi nếu phát sinh nhiều bất thường. |

### Kế hoạch triển khai

1. Khôi phục route của nhóm A và xác minh bằng crawl theo danh sách URL.
2. Giữ trang sản phẩm nhóm B, cập nhật trạng thái hết hàng và sản phẩm thay thế nếu phù hợp.
3. Lập mapping một-một cho 20 sản phẩm có model kế nhiệm; redirect trực tiếp đến URL đích.
4. Với 65 sản phẩm không có thay thế, trả 404/410 theo quyết định vòng đời và gỡ khỏi sitemap.
5. Với 5 bài viết được hợp nhất, redirect đến bài mới; 7 bài còn lại trả 404/410 nếu không còn giá trị.
6. Điều tra lỗi 5xx theo thời điểm đồng bộ tồn kho, tối ưu database và kiểm soát tải.
7. Giữ 404 cho URL sai ngẫu nhiên, sửa các internal links nếu phát hiện nguồn tạo URL đó.
8. Crawl lại, kiểm tra sitemap, log và Search Console theo nhóm.

### Kết quả cần xác minh

- URL sản phẩm đang bán trả 200 và nội dung đúng.
- Sản phẩm hết hàng vẫn truy cập được và không bị gỡ nhầm.
- Redirect có đích tương đương, không tạo chain/loop.
- URL bị gỡ không còn trong sitemap hoặc internal links.
- Lỗi 5xx giảm và không tái diễn trong các kỳ đồng bộ.
- URL sai ngẫu nhiên tiếp tục trả 404 đúng.
- Page indexing và Performance được theo dõi sau khi crawler xử lý lại.

## 17. Quy trình xử lý từ phát hiện đến xác minh

### Bước 1: Xác định đối tượng lỗi

Ghi URL, loại tài nguyên, template, thời gian và mã trạng thái. Xác định lỗi thuộc HTML document, image, script, CSS, API hay endpoint khác.

### Bước 2: Xác minh response thực tế

Kiểm tra status cuối, redirect chain, response body, content type và header. Phân biệt lỗi từ origin với lỗi do CDN hoặc proxy.

### Bước 3: Xác định vòng đời tài nguyên

Kiểm tra CMS/database để biết trang chưa từng tồn tại, tạm thời không có, bị đổi URL hay đã bị gỡ vĩnh viễn. Không suy luận vòng đời chỉ từ một response 404.

### Bước 4: Kiểm tra nguồn tham chiếu

Đối chiếu sitemap, internal links, backlink, campaign URL và nguồn phát sinh. Xác định URL lỗi có còn được website hoặc bên ngoài sử dụng không.

### Bước 5: Chọn hành động

Khôi phục 200, redirect đến nội dung tương đương, trả 404/410 hoặc dùng 503 khi tạm thời không thể phục vụ. Không dùng một hành động chung cho mọi URL.

### Bước 6: Sửa tại nguồn

Sửa route, CMS, template, sitemap generator, internal links, CDN, database hoặc ứng dụng. Nếu URL được thay thế, cập nhật mọi tham chiếu về đích cuối.

### Bước 7: Kiểm thử

Kiểm tra URL trực tiếp, status, body, canonical, robots và nội dung. Chạy crawl lại theo mẫu hoặc toàn bộ nhóm tùy quy mô.

### Bước 8: Theo dõi sau triển khai

Theo dõi log, CDN, GSC Page indexing, Crawl stats và Performance. Kiểm tra xem lỗi có tái diễn theo thời điểm, host hoặc template không.

### Bước 9: Đóng việc có bằng chứng

Đóng khi URL hoạt động đúng, redirect đúng, hoặc trạng thái 404/410 được xác nhận là có chủ đích. Nếu đang chờ Google xử lý lại, ghi rõ trạng thái website đã sửa và trạng thái index còn chờ.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A[URL hoặc tài nguyên không tải được] --> B[Kiểm tra status, response và loại tài nguyên]
    B --> C{Tài nguyên còn cần tồn tại?}
    C -->|Có| D{Lỗi tạm thời hay route/dữ liệu sai?}
    D -->|Tạm thời| E[Điều tra 5xx/503/429, hạ tầng và Retry-After]
    D -->|Route hoặc dữ liệu| F[Khôi phục nội dung và trả 200]
    C -->|Không| G{Có nội dung thay thế tương đương?}
    G -->|Có| H[Redirect trực tiếp đến URL thay thế]
    G -->|Không| I[Trả 404 hoặc 410 đúng vòng đời]
    E --> J[Kiểm tra log, crawl và Search Console]
    F --> J
    H --> K[Cập nhật sitemap và internal links]
    I --> K
    K --> J
    J --> L[Xác minh và theo dõi lỗi tái diễn]
```

## 18. Đo lường và theo dõi

Không đánh giá sức khỏe website chỉ bằng tổng số URL 404. Cần phân biệt lỗi ngoài ý muốn với URL đã bị gỡ đúng chủ đích và theo dõi riêng sự cố 5xx.

### Chỉ số 404/410

- Số URL HTML trả 404/410 theo ngày.
- Số URL có internal links trỏ đến.
- Số URL còn trong sitemap.
- Số URL có traffic, backlink hoặc referral đáng kể.
- Tỷ lệ URL 404 do lỗi route/deploy so với URL không tồn tại có chủ đích.
- Số URL được khôi phục hoặc redirect đúng.

### Chỉ số 5xx/429

- Tỷ lệ response 5xx và 429 theo host/template/endpoint.
- Thời lượng sự cố và số URL bị ảnh hưởng.
- Thời gian phản hồi p50/p95/p99.
- Số request crawler đã xác minh nhận 5xx/429.
- Tỷ lệ lỗi theo CDN edge hoặc thời điểm đồng bộ.
- Thời gian khôi phục dịch vụ (MTTR) nếu tổ chức theo dõi.

### Chỉ số chất lượng tham chiếu

- Số internal links bị hỏng.
- Số URL lỗi còn trong sitemap.
- Số redirect chain và loop.
- Số soft 404 theo template.
- Số tài nguyên phụ lỗi nhưng còn được tham chiếu.
- Số URL quan trọng được khôi phục sau sự cố.

### KPI nội bộ tham khảo

```text
Tỷ lệ URL lỗi có nguồn tham chiếu nội bộ =
  Số URL 404/410 có ít nhất một internal link
  / Tổng URL 404/410 được kiểm tra
  × 100%

Tỷ lệ sitemap sạch =
  Số URL sitemap trả 200 và đáp ứng canonical/indexability
  / Tổng URL sitemap đã kiểm tra
  × 100%

Tỷ lệ lỗi máy chủ =
  Số response 5xx
  / Tổng response của nhóm endpoint được theo dõi
  × 100%
```

Đây là KPI vận hành nội bộ, không phải chỉ số xếp hạng của Google. Xác định rõ phạm vi URL, khoảng thời gian và cách xử lý URL không cần index để so sánh nhất quán.

### Theo dõi theo nhóm

Phân tích theo:

- HTML page, image, CSS, JavaScript và API.
- Sản phẩm, danh mục, bài viết và trang tĩnh.
- Host, ngôn ngữ và thị trường.
- CMS/template và phiên bản deploy.
- CDN/origin và thời điểm trong ngày.

Nếu lỗi tăng đột ngột sau một lần phát hành, đối chiếu release ID và thời điểm bắt đầu để xác định nguyên nhân. Nếu 404 tăng do bot quét URL ngẫu nhiên nhưng không có internal links, không nên đánh đồng với lỗi route của website.

## 19. Những sai lầm thường gặp

- **Redirect mọi 404 về trang chủ:** đích không tương đương và có thể tạo soft 404. Giữ 404/410 nếu không có nội dung thay thế.
- **Trả 200 cho trang lỗi tùy chỉnh:** có thể tạo soft 404. Giữ giao diện thân thiện nhưng trả status 404.
- **Dùng 404 cho sản phẩm tạm hết hàng:** làm URL biến mất dù sản phẩm có thể trở lại. Giữ trang 200 với trạng thái tồn kho chính xác.
- **Dùng 410 cho sự cố máy chủ:** mô tả sai vòng đời tài nguyên. Dùng mã 5xx phù hợp khi dịch vụ tạm thời lỗi.
- **Dùng 503 cho URL đã xóa vĩnh viễn:** kéo dài trạng thái tạm thời cho tài nguyên không còn. Dùng 404/410 hoặc redirect phù hợp.
- **Cho rằng 410 luôn được loại nhanh hơn 404:** không có bảo đảm chung như vậy. Chọn mã đúng ngữ nghĩa.
- **Coi mọi URL 404 trong GSC là lỗi cần sửa:** nhiều URL có thể chưa từng tồn tại hoặc đã gỡ đúng. Phân loại theo mục tiêu nội dung.
- **Không sửa internal links đến URL lỗi:** crawler và người dùng tiếp tục gặp lỗi. Cập nhật source links.
- **Giữ URL redirect trong sitemap:** sitemap gửi URL trung gian. Chỉ liệt kê URL đích chuẩn.
- **Không kiểm tra cache 404:** CDN có thể tiếp tục phục vụ lỗi cũ sau khi trang được khôi phục. Kiểm tra TTL và purge.
- **Chỉ kiểm tra HTML, bỏ qua tài nguyên:** ảnh, JS hoặc CSS có thể bị thiếu. Ghi rõ loại tài nguyên lỗi.
- **Coi status 200 là nội dung hợp lệ:** trang có thể rỗng hoặc trả thông báo lỗi. Kiểm tra response body và soft 404.
- **Bỏ qua SPA catch-all:** mọi URL có thể trả 200 dù route không tồn tại. Cấu hình status theo route thực tế.
- **Dùng redirect đến trang gần giống nhưng không tương đương:** người dùng không tìm được thông tin cần thiết. Chỉ redirect khi đích thay thế phù hợp.
- **Để 5xx kéo dài mà không theo dõi crawler:** sự cố có thể làm giảm khả năng crawl và cập nhật nội dung. Giám sát theo host và template.
- **Whitelist bot dựa trên user-agent:** bot giả có thể lợi dụng. Xác minh crawler hợp lệ và áp dụng rule có giới hạn.
- **Đóng sự cố ngay sau deploy:** cache hoặc edge vẫn có thể trả lỗi. Kiểm tra production và nhiều điểm phục vụ.

## 20. Checklist kiểm tra và xử lý

### Phân loại lỗi

- [ ] Đã xác định URL lỗi là HTML document hay tài nguyên phụ.
- [ ] Đã kiểm tra status cuối cùng sau redirect.
- [ ] Đã đọc response body và Content-Type.
- [ ] Đã phân biệt 404, 410, 5xx, 429 và soft 404.
- [ ] Đã xác định tài nguyên còn cần tồn tại hay đã bị gỡ.
- [ ] Đã kiểm tra CMS/database và vòng đời nội dung.

### Chọn hành động

- [ ] Trang cần tồn tại đã được khôi phục và trả 200.
- [ ] URL cũ có trang thay thế tương đương được redirect trực tiếp.
- [ ] URL không tồn tại trả 404.
- [ ] URL đã gỡ vĩnh viễn trả 410 khi phù hợp.
- [ ] Dịch vụ tạm thời không khả dụng dùng 503 hoặc phản hồi phù hợp.
- [ ] Retry-After chỉ được dùng khi có thời điểm thử lại đáng tin cậy.
- [ ] Trang lỗi tùy chỉnh vẫn trả status đúng.
- [ ] Không redirect hàng loạt về trang chủ.

### Đồng bộ website

- [ ] Sitemap đã loại URL 404/410/redirect/noindex không còn là mục tiêu.
- [ ] Internal links đã được sửa hoặc gỡ.
- [ ] Canonical trỏ đến URL chuẩn hoạt động.
- [ ] Redirect chain và loop đã được kiểm tra.
- [ ] Tài nguyên ảnh/JS/CSS/API bị lỗi đã được phục hồi hoặc bỏ tham chiếu.
- [ ] Cache/CDN không còn phục vụ response lỗi cũ.
- [ ] SPA/server trả status phù hợp cho route không tồn tại.

### Theo dõi

- [ ] Crawler nội bộ đã kiểm tra lại nhóm URL.
- [ ] Log máy chủ/CDN được đối chiếu theo thời điểm.
- [ ] Search Console được kiểm tra theo nhóm lỗi.
- [ ] URL có traffic/backlink được đánh giá riêng.
- [ ] Có cảnh báo cho 5xx/429 và tỷ lệ lỗi tăng bất thường.
- [ ] Đã lưu quyết định, owner và thời điểm xử lý.

## 21. Bài tập thực hành

### Bối cảnh

Một website bán thiết bị gia dụng vừa thay đổi hệ thống CMS và có các phát hiện sau:

| Mã | Trường hợp | Dữ liệu ban đầu |
|---|---|---|
| A | Trang sản phẩm đang bán | 60 URL trả 404 sau khi đổi route; trước đó có traffic organic và đơn hàng. |
| B | Sản phẩm hết hàng tạm thời | 210 URL còn bản ghi, dự kiến nhập lại trong 10–20 ngày; hiện template trả 404 khi tồn kho bằng 0. |
| C | Sản phẩm đã ngừng kinh doanh | 35 URL bị xóa; 12 URL có model kế nhiệm cùng dòng và chức năng tương đương. |
| D | Bài hướng dẫn cũ | 8 URL bị xóa; 3 bài đã hợp nhất vào một bài mới, 5 bài không còn nội dung thay thế. |
| E | Sự cố máy chủ | Trang danh mục và sản phẩm trả 503 trong đợt đồng bộ dữ liệu; lỗi kéo dài khoảng 40 phút. |
| F | URL sai ngẫu nhiên | 4.000 URL trả 404, không có trong sitemap và không có internal links. |
| G | Trang lỗi SPA | URL không tồn tại trả 200 với nội dung “Không tìm thấy trang”. |

Đây là dữ liệu giả định. Người học cần xác minh thêm trạng thái nội dung, log và các liên kết trước khi quyết định hành động.

### Nhiệm vụ

1. Phân loại A–G thành lỗi ngoài ý muốn, trạng thái vòng đời hợp lệ hoặc vấn đề cần điều tra thêm.
2. Chọn mã HTTP hoặc hành động phù hợp cho từng nhóm và giải thích.
3. Xác định nhóm nào cần khôi phục, redirect, 404 hoặc 410.
4. Đề xuất cách xử lý sản phẩm hết hàng để không xóa URL quá sớm.
5. Đề xuất cách cập nhật sitemap và internal links cho nhóm C, D.
6. Nêu cách điều tra 503 ở nhóm E và trường hợp nào dùng Retry-After.
7. Sửa logic status cho SPA ở nhóm G.
8. Đề xuất cách theo dõi 4.000 URL sai ngẫu nhiên để phân biệt bot noise với lỗi route.
9. Xây KPI và checklist xác minh sau triển khai.

### Sản phẩm cần nộp

- Ma trận phân loại URL và mã trạng thái.
- Bảng quyết định khôi phục/redirect/404/410.
- Kế hoạch xử lý sự cố 503.
- Quy tắc cập nhật sitemap và internal links.
- KPI, cảnh báo và quy trình theo dõi.

### Gợi ý tự đối chiếu

Một lời giải tốt cần khôi phục A, giữ B ở trạng thái 200 với thông tin hết hàng, redirect 12 URL ở C đến model tương đương và xử lý 23 URL còn lại theo vòng đời thực tế. Ba bài viết đã hợp nhất có thể redirect đến bài mới nếu nội dung bao phủ phù hợp; năm bài không có thay thế có thể trả 404/410. Nhóm E cần điều tra hạ tầng và dùng 503 chỉ trong thời gian không thể phục vụ tạm thời. Nhóm F có thể giữ 404 nếu không có nguồn tham chiếu nội bộ. Nhóm G cần trả 404 thật cho route không tồn tại.

## 22. Tự kiểm tra kiến thức

1. 404 và 410 khác nhau về ý nghĩa vòng đời tài nguyên như thế nào?
2. Vì sao 404/410 không tự động là hình phạt SEO?
3. Khi nào một lỗi nên trả 5xx thay vì 404?
4. 503 và Retry-After phù hợp trong tình huống nào?
5. 429 khác 5xx ra sao và có thể ảnh hưởng crawl như thế nào?
6. Soft 404 là gì? Vì sao trả 200 cho trang không tồn tại gây vấn đề?
7. Trang 404 tùy chỉnh cần đáp ứng yêu cầu nào về status và trải nghiệm?
8. Khi nào nên redirect URL đã xóa và khi nào nên trả 404/410?
9. Cách xử lý sản phẩm tạm hết hàng khác sản phẩm ngừng kinh doanh vĩnh viễn ra sao?
10. Làm thế nào phân biệt lỗi HTML document với lỗi ảnh/JS/CSS/API?
11. Cần kiểm tra những tầng nào khi website trả 5xx?
12. Vì sao SPA catch-all có thể tạo soft 404?
13. Nguồn dữ liệu nào giúp xác định URL 404 có còn giá trị traffic hoặc backlink?
14. Những chỉ số nào giúp theo dõi lỗi máy chủ và liên kết hỏng?

Người học đạt yêu cầu khi có thể xác định đúng trạng thái vòng đời tài nguyên, chọn mã HTTP phù hợp, xử lý URL thay thế có căn cứ và chứng minh sự cố đã được khắc phục qua response, crawl, log và Search Console.

## 23. Nguyên tắc áp dụng vào HTTP và hạ tầng

Khi URL không tải được, hãy xác định trước đối tượng bị lỗi là tài liệu HTML hay một tài nguyên phụ. Đọc status, response body, Content-Type và redirect chain; sau đó kiểm tra CMS để hiểu tài nguyên còn tồn tại, tạm thời không khả dụng hay đã bị gỡ vĩnh viễn. Dùng 404 cho tài nguyên không tìm thấy, 410 khi đã gỡ có chủ đích, redirect khi có nội dung thay thế tương đương và 5xx/503 khi máy chủ thực sự gặp sự cố tạm thời.

Trang 404 tùy chỉnh vẫn phải trả 404. Không chuyển mọi URL lỗi về trang chủ và không trả 200 cho trang không tồn tại. Với sản phẩm tạm hết hàng, giữ URL hoạt động nếu trang vẫn có giá trị; với sản phẩm đã ngừng kinh doanh, đánh giá model thay thế và vòng đời nội dung trước khi redirect hoặc gỡ. Đồng bộ sitemap, canonical và internal links sau mọi thay đổi.

Khi gặp 5xx/429, kiểm tra CDN, proxy, ứng dụng, database và dịch vụ phụ thuộc; theo dõi thời lượng, phạm vi URL và crawler bị ảnh hưởng. Dùng 503 cùng Retry-After khi có gián đoạn tạm thời và thời điểm thử lại đáng tin cậy. Kết hợp crawler, Search Console, log và analytics để ưu tiên lỗi quan trọng, xác minh sau triển khai và phát hiện nguyên nhân tái diễn.

## 24. Tài liệu tham khảo

- Google Search Central, [HTTP status codes, and network and DNS errors](https://developers.google.com/search/docs/crawling-indexing/http-network-errors): cách Google xử lý các mã HTTP và lỗi mạng.
- Google Search Central, [Fix soft 404 errors](https://support.google.com/webmasters/answer/181708): nhận diện và khắc phục soft 404.
- Google Search Central, [Ask Google to recrawl your URLs](https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl): cách yêu cầu thu thập lại URL sau khi sửa.
- MDN Web Docs, [HTTP response status codes](https://developer.mozilla.org/docs/Web/HTTP/Status): ý nghĩa các nhóm mã trạng thái HTTP.
- MDN Web Docs, [503 Service Unavailable](https://developer.mozilla.org/docs/Web/HTTP/Status/503): hành vi 503 và Retry-After.
