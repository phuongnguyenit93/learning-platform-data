# Giải thích cách bộ nhớ đệm, CDN và máy chủ gốc cùng cung cấp một trang

Khi một người dùng mở trang web, yêu cầu không phải lúc nào cũng đi thẳng tới ứng dụng để tạo lại toàn bộ nội dung. Trình duyệt, proxy, CDN và chính máy chủ gốc có thể lưu các bản sao dữ liệu đã được tạo trước đó. Nếu bản sao còn phù hợp, hệ thống trả nó ngay thay vì xử lý lại từ đầu. Cơ chế này gọi là bộ nhớ đệm (cache).

CDN (Content Delivery Network) thường đặt các điểm lưu nội dung ở nhiều vị trí địa lý. Máy chủ gốc (origin server) vẫn là nơi cung cấp nội dung khi cache không có bản phù hợp hoặc cần lấy dữ liệu mới. Các tầng cache phối hợp giúp trang tải nhanh hơn, giảm số lần xử lý tại origin và chịu tải tốt hơn. Tuy nhiên, cấu hình sai có thể khiến người dùng hoặc crawler nhận nội dung cũ, nội dung cá nhân bị lưu nhầm hoặc chỉ thị SEO chưa được cập nhật.

Sau bài học, bạn có thể:

- Phân biệt cache trình duyệt, cache dùng chung, cache tại CDN và cache phía ứng dụng.
- Mô tả cách một yêu cầu được phục vụ từ cache hoặc chuyển tiếp tới origin.
- Đọc các chỉ thị HTTP phổ biến để hiểu nội dung nào được lưu và trong bao lâu.
- Giải thích cache key, cache hit, cache miss, revalidation và purge.
- Chẩn đoán một số tình huống cache ảnh hưởng tới tốc độ, nội dung và hoạt động crawl/index.

## 1. Cache là gì và vì sao cần nhiều tầng?

Cache là nơi lưu tạm một bản sao của dữ liệu để lần truy cập sau có thể dùng lại. Một bản sao có thể là HTML, ảnh, CSS, JavaScript, phản hồi API hoặc kết quả truy vấn cơ sở dữ liệu. Cache cần có quy tắc xác định:

- Dữ liệu nào được phép lưu.
- Bản sao được dùng cho những yêu cầu nào.
- Bản sao được xem là còn mới trong bao lâu.
- Khi nào phải kiểm tra lại với nơi cung cấp dữ liệu.
- Khi nội dung thay đổi, làm sao loại bỏ hoặc thay thế bản sao cũ.

Một website thường có nhiều tầng cache:

| Tầng | Vị trí | Phạm vi sử dụng | Ví dụ |
|---|---|---|---|
| Cache trình duyệt | Thiết bị người dùng | Thường riêng cho một hồ sơ trình duyệt | Ảnh, CSS, JavaScript, HTML được phép cache |
| Cache proxy dùng chung | Proxy của doanh nghiệp hoặc nhà cung cấp mạng | Có thể phục vụ nhiều người dùng | Tài nguyên công khai được cache qua proxy |
| Cache CDN/edge | Điểm CDN gần người truy cập | Dùng chung cho các yêu cầu khớp cache key tại điểm đó | Ảnh, file tĩnh, đôi khi cả HTML |
| Cache reverse proxy | Lớp proxy trước ứng dụng | Phục vụ nhiều yêu cầu tới cùng hệ thống | HTML hoặc phản hồi API |
| Cache ứng dụng/dữ liệu | Trong ứng dụng hoặc dịch vụ dữ liệu | Theo khóa và chính sách do ứng dụng quản lý | Kết quả truy vấn, dữ liệu sản phẩm, cấu hình |

Không phải website nào cũng triển khai đủ các tầng. Cache trình duyệt và CDN thường được nhắc tới nhiều trong tối ưu tốc độ, còn cache ứng dụng và cơ sở dữ liệu giúp giảm công việc phía máy chủ. CDN không thay thế origin: khi không có bản sao phù hợp, CDN thường cần lấy phản hồi từ origin hoặc một tầng cache trung gian.

## 2. Một yêu cầu được phục vụ như thế nào?

Giả sử người dùng mở URL https://www.example.com/bai-viet/cache. Trình duyệt có thể dùng bản sao đang còn mới trong cache cục bộ. Nếu cần gửi yêu cầu qua mạng, yêu cầu tới điểm CDN; edge kiểm tra cache của nó. Khi edge không có bản sao phù hợp, CDN chuyển tiếp yêu cầu tới origin, có thể thông qua một điểm cache trung gian gọi là shield. Origin xử lý yêu cầu rồi trả phản hồi; CDN có thể lưu phản hồi theo chính sách và gửi lại cho trình duyệt.

~~~mermaid
flowchart TD
    A[Người dùng mở URL] --> B{Cache trình duyệt còn mới?}
    B -- Có --> C[Trình duyệt dùng bản sao]
    B -- Không --> D[Gửi yêu cầu qua mạng]
    D --> E{CDN edge có bản sao phù hợp?}
    E -- Có: cache hit --> F[CDN trả phản hồi]
    E -- Không: cache miss --> G[Cache shield hoặc proxy trung gian]
    G --> H{Có bản sao phù hợp?}
    H -- Có --> I[Trả phản hồi từ tầng trung gian]
    H -- Không --> J[Máy chủ gốc xử lý yêu cầu]
    J --> K[Ứng dụng và cache dữ liệu tạo phản hồi]
    K --> L[Phản hồi đi ngược qua CDN]
    L --> M[CDN lưu nếu chính sách cho phép]
    I --> M
    F --> N
    M --> N
    N --> O[Trình duyệt hiển thị và có thể cache]
    C --> O
~~~

Sơ đồ mô tả một kiến trúc phổ biến. Trình duyệt có thể kiểm tra cache bằng cách tái xác thực với máy chủ; CDN có thể dùng nhiều điểm trung gian; một số yêu cầu được chuyển thẳng tới origin theo quy tắc bypass. Không phải mỗi lượt truy cập đều đi qua tất cả các bước.

### Cache hit và cache miss

- **Cache hit:** tầng cache tìm thấy bản sao có cache key phù hợp và được phép sử dụng. Tầng đó trả nội dung mà không cần tạo lại phản hồi ở origin.
- **Cache miss:** không có bản sao phù hợp, bản sao đã hết hạn hoặc chính sách yêu cầu không dùng bản sao hiện có. Cache phải hỏi tầng tiếp theo hoặc origin.
- **Revalidation:** bản sao đã hết thời gian tươi, nhưng cache có thể hỏi origin xem bản sao có thay đổi không. Nếu chưa đổi, origin trả 304 Not Modified để cache tiếp tục dùng bản sao đã lưu.
- **Bypass:** yêu cầu được chuyển qua cache theo quy tắc, thường vì nội dung riêng tư, dữ liệu thay đổi liên tục hoặc yêu cầu cần xử lý trực tiếp.

Cache hit giúp giảm độ trễ và tải origin. Cache miss có thể tốn thời gian hơn do phải truy xuất dữ liệu từ tầng phía sau. Tỷ lệ hit cao thường có lợi, nhưng không nên tăng tỷ lệ hit bằng cách cache nhầm nội dung riêng tư hoặc nội dung cần cập nhật ngay.

## 3. Cache trình duyệt và cache dùng chung

Cache trình duyệt lưu bản sao trên thiết bị của người dùng. Khi quay lại trang hoặc tải lại tài nguyên, trình duyệt có thể dùng bản sao còn mới mà không tải lại toàn bộ nội dung. Cache này thường được điều khiển bởi header HTTP như Cache-Control, Expires, ETag và Last-Modified.

Cache dùng chung (shared cache) phục vụ nhiều người dùng, ví dụ proxy hoặc CDN. Do nhiều người có thể nhận cùng một bản sao, chỉ nên lưu phản hồi phù hợp để chia sẻ. Trang tài khoản, giỏ hàng, trang quản trị hoặc nội dung cá nhân hóa cần chính sách riêng; nếu cache dùng chung lưu phản hồi có thông tin của một người rồi phát cho người khác, đó là lỗi nghiêm trọng về quyền riêng tư.

Một điểm cần phân biệt: chỉ thị private trong Cache-Control cho phép cache riêng như trình duyệt lưu phản hồi nhưng ngăn shared cache lưu phản hồi đó; no-store yêu cầu không lưu phản hồi trong cache. no-cache có nghĩa là cache phải tái xác thực trước khi dùng lại bản sao, chứ không đồng nghĩa với cấm lưu.

## 4. CDN và máy chủ gốc phối hợp

CDN là mạng lưới các điểm hiện diện (Point of Presence, PoP) đặt tại nhiều khu vực. Khi người dùng truy cập website đã cấu hình CDN, DNS hoặc cơ chế định tuyến đưa yêu cầu tới một điểm CDN phù hợp. Điểm này có thể:

- Trả nội dung đã cache ngay tại edge.
- Kiểm tra một cache trung gian hoặc shield trước khi gọi origin.
- Chuyển tiếp yêu cầu tới origin nếu nội dung chưa có hoặc phải lấy phiên bản mới.
- Áp dụng các quy tắc như nén, tối ưu tài nguyên, lọc yêu cầu hoặc giới hạn tốc độ.

Origin là nguồn phản hồi cho các yêu cầu cần xử lý phía sau CDN. Origin có thể là web server, nền tảng ứng dụng, cụm máy chủ hoặc một dịch vụ lưu trữ. Bản thân origin cũng có thể dùng reverse proxy, cache ứng dụng và cache dữ liệu.

Ví dụ, một trang danh mục sản phẩm có thể được tạo từ dữ liệu trong cơ sở dữ liệu. Ứng dụng lấy danh sách sản phẩm, dùng cache dữ liệu để tránh truy vấn lặp lại, tạo HTML rồi trả về CDN. Nếu chính sách cho phép cache HTML công khai, edge có thể lưu phản hồi đó và phục vụ nhiều lượt truy cập tiếp theo. Khi giá hoặc nội dung sản phẩm đổi, hệ thống phải có cách cập nhật hoặc hết hạn bản sao ở các tầng liên quan.

CDN không nhất thiết chỉ cache file tĩnh. HTML và phản hồi API cũng có thể được cache nếu cấu hình cho phép và dữ liệu an toàn để chia sẻ. Việc cache HTML cần cân nhắc kỹ hơn vì trang có thể chứa thông tin theo tài khoản, cookie, vị trí, ngôn ngữ hoặc trạng thái đăng nhập.

## 5. Cache key quyết định bản sao nào được dùng

Cache key là khóa mà cache dùng để nhận diện một bản sao. Một cache key có thể được tạo từ:

- Giao thức và tên máy chủ.
- Đường dẫn URL.
- Query string, toàn bộ hoặc một số tham số được chọn.
- Một số header được chỉ định trong Vary hoặc quy tắc riêng của CDN.
- Cookie hoặc thông tin khác nếu cấu hình chủ động đưa chúng vào khóa.

Ví dụ, nếu cache key chỉ gồm tên máy chủ và đường dẫn, hai URL có query string khác nhau có thể dùng chung một bản sao. Điều này phù hợp với tham số theo dõi không làm thay đổi nội dung, nhưng nguy hiểm nếu tham số đó chọn ngôn ngữ, bộ lọc hoặc dữ liệu sản phẩm khác nhau.

Ngược lại, nếu cache key đưa quá nhiều cookie hoặc tham số vào, cùng một trang có thể tạo hàng nghìn biến thể và ít khi có cache hit. Cần chọn các thành phần thực sự làm thay đổi nội dung.

Header Vary thông báo rằng phản hồi thay đổi theo một hoặc nhiều request header. Ví dụ Vary: Accept-Encoding cho phép cache phân biệt phản hồi nén gzip với phản hồi không dùng kiểu nén đó. Nếu nội dung thực sự thay đổi theo ngôn ngữ, hệ thống có thể dùng Vary: Accept-Language hoặc một chiến lược URL riêng cho từng ngôn ngữ. Không nên dùng Vary rộng hoặc thêm cookie vào cache key nếu không cần thiết.

Cache key cấu hình sai có thể gây hai loại vấn đề:

1. **Cache collision:** hai yêu cầu cần nội dung khác nhau lại dùng chung một bản sao, dẫn đến sai ngôn ngữ, sai giá, sai trạng thái hoặc lộ dữ liệu.
2. **Cache fragmentation:** một nội dung bị chia thành quá nhiều khóa, khiến tỷ lệ hit thấp và origin vẫn phải xử lý nhiều yêu cầu.

Vì vậy, khi điều tra cache, hãy xác định chính xác thành phần nào làm nội dung thay đổi và kiểm tra cache key thực tế tại CDN.

## 6. Header HTTP điều khiển việc lưu và tái sử dụng

Máy chủ có thể gửi chỉ thị cache qua header Cache-Control. CDN cũng có thể áp dụng quy tắc riêng, ghi đè hoặc điều chỉnh thời gian cache theo cấu hình. Do đó, cần kiểm tra phản hồi thực tế tại edge, không chỉ đọc cấu hình ứng dụng.

### Các chỉ thị Cache-Control thường gặp

| Chỉ thị | Ý nghĩa | Tình huống thường gặp |
|---|---|---|
| max-age=3600 | Cache riêng có thể xem phản hồi còn mới trong 3.600 giây | Nội dung có thể tái sử dụng trong một giờ |
| s-maxage=600 | Thời gian tươi áp dụng cho shared cache là 600 giây | CDN dùng TTL ngắn hơn cache trình duyệt |
| public | Cho phép shared cache lưu phản hồi nếu các điều kiện khác cho phép | Nội dung công khai có thể dùng chung |
| private | Chỉ cache riêng được lưu; shared cache không lưu phản hồi | Nội dung phụ thuộc người dùng |
| no-store | Yêu cầu không lưu phản hồi trong cache | Dữ liệu nhạy cảm hoặc phản hồi không nên lưu |
| no-cache | Có thể lưu nhưng phải tái xác thực trước khi sử dụng lại | HTML cần kiểm tra với origin mỗi lần tái sử dụng |
| must-revalidate | Khi đã hết hạn, cache phải xác thực lại trước khi dùng | Nội dung không được phục vụ cũ khi không thể xác thực |
| stale-while-revalidate=30 | Có thể tạm dùng bản cũ trong tối đa 30 giây trong khi xác thực nền | Ưu tiên tốc độ và cập nhật ngay sau đó |
| stale-if-error=300 | Có thể dùng bản cũ tối đa 300 giây khi gặp lỗi phù hợp ở máy chủ | Duy trì khả năng phục vụ khi origin gặp sự cố |

Các giá trị thời gian trong bảng chỉ là ví dụ. Cần chọn TTL theo mức độ thay đổi của nội dung và khả năng chấp nhận dữ liệu cũ.

### Ví dụ header

Một tài nguyên công khai ít thay đổi như ảnh có thể dùng:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Thời gian một năm chỉ phù hợp khi URL được thay đổi mỗi lần nội dung file thay đổi, chẳng hạn thêm mã phiên bản hoặc hash vào tên file. Nếu ghi đè nội dung nhưng giữ nguyên URL, trình duyệt có thể tiếp tục dùng bản cũ cho tới khi hết hạn.

Một trang HTML công khai cần kiểm tra lại trước khi dùng bản lưu có thể dùng:

~~~http
Cache-Control: public, max-age=0, s-maxage=300, must-revalidate
ETag: "page-v42"
~~~

Ví dụ này cho phép shared cache dùng phản hồi trong thời gian ngắn, trong khi cache riêng phải tái xác thực trước khi sử dụng lại do max-age=0. Cấu hình thực tế còn phụ thuộc quy tắc CDN và header khác.

Với nội dung tài khoản riêng:

~~~http
Cache-Control: private, no-store
~~~

Chỉ thị phù hợp cần được xác định theo dữ liệu và yêu cầu bảo mật của ứng dụng. Không nên sao chép một cấu hình mẫu cho mọi loại trang.

## 7. Revalidation với ETag, Last-Modified và phản hồi 304

Khi một bản sao hết thời gian tươi, cache không nhất thiết phải tải lại toàn bộ nội dung. Nó có thể gửi validator để hỏi origin xem tài nguyên có thay đổi không.

- ETag là mã định danh phiên bản của một biểu diễn tài nguyên. Cache gửi lại giá trị đó qua If-None-Match.
- Last-Modified cho biết thời điểm tài nguyên được sửa lần cuối. Cache có thể gửi thời điểm này qua If-Modified-Since.
- Nếu tài nguyên chưa thay đổi theo validator, origin trả 304 Not Modified. Phản hồi 304 không cần gửi lại toàn bộ body; cache dùng body đã lưu và cập nhật metadata theo phản hồi.
- Nếu tài nguyên đã thay đổi, origin trả phản hồi mới, thường là 200 OK cùng body mới và validator mới.

Ví dụ trao đổi:

~~~http
GET /assets/site.css HTTP/1.1
Host: www.example.com
If-None-Match: "css-v12"
~~~

Nếu bản CSS chưa đổi:

~~~http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=3600
ETag: "css-v12"
~~~

304 là kết quả bình thường của cơ chế xác thực cache, không phải lỗi tải trang. Với SEO, điều quan trọng là crawler nhận được phản hồi hợp lệ và bản body đang được dùng thực sự tương ứng với phiên bản mới nhất theo validator.

## 8. TTL, hết hạn và làm mới cache

TTL (Time To Live) là khoảng thời gian một bản ghi hoặc bản sao được giữ theo chính sách cache. Khi TTL còn hiệu lực, cache có thể dùng bản sao mà không cần hỏi lại origin, tùy các chỉ thị khác. Khi TTL hết, cache thường phải revalidate hoặc lấy bản mới.

TTL nên phụ thuộc loại nội dung:

| Loại nội dung | Chiến lược thường cân nhắc |
|---|---|
| Ảnh, font, CSS/JS có tên file kèm phiên bản | TTL dài vì URL đổi khi nội dung đổi |
| HTML trang thông tin công khai | TTL ngắn hoặc revalidate nếu nội dung cần cập nhật tương đối nhanh |
| Giá, tồn kho hoặc dữ liệu thay đổi thường xuyên | TTL ngắn, cache theo quy tắc rõ ràng hoặc bypass một số endpoint |
| Trang đăng nhập, giỏ hàng, tài khoản | Không đưa phản hồi riêng tư vào shared cache |
| API công khai, ít thay đổi | Cache theo TTL và cache key được xác định cẩn thận |

Có ba cách phổ biến để cập nhật bản sao:

1. **Chờ TTL hết hạn:** dễ vận hành nhưng người dùng có thể tiếp tục nhận nội dung cũ trong khoảng thời gian đã cấu hình.
2. **Purge hoặc invalidation:** yêu cầu CDN/proxy loại bỏ bản sao theo URL, tag, nhóm hoặc toàn bộ vùng cache. Phạm vi và thời gian lan truyền tùy nhà cung cấp.
3. **Đổi URL phiên bản:** phát hành file mới với URL mới, thường dùng cho CSS, JavaScript, ảnh và font. Cách này giúp tránh phụ thuộc vào việc xóa bản cũ ở mọi cache trình duyệt.

Purge không phải lúc nào cũng đồng thời trên mọi PoP và mọi tầng cache. Một số hệ thống cần thời gian để cập nhật; cache trình duyệt của người dùng cũng có thể giữ bản sao theo TTL riêng. Khi triển khai thay đổi, cần kiểm tra lại phản hồi từ nhiều điểm hoặc công cụ chẩn đoán mà nhà cung cấp CDN hỗ trợ.

## 9. Những lỗi cache thường gặp

### Nội dung mới đã lên origin nhưng CDN vẫn trả bản cũ

Nguyên nhân có thể là TTL còn hiệu lực, purge chưa hoàn tất, URL không đổi hoặc CDN đang cache theo một khóa khác dự kiến. Kiểm tra header Age, Cache-Control, ETag, trạng thái cache của CDN và phản hồi từ origin. Sau đó purge đúng URL hoặc tag, hoặc phát hành URL phiên bản mới nếu phù hợp.

### Người dùng đăng nhập thấy dữ liệu của người khác

Đây có thể là lỗi cache key hoặc chính sách lưu phản hồi. Shared cache có thể đã lưu HTML/API cá nhân hóa rồi trả cho yêu cầu khác vì không phân biệt cookie, phiên hoặc trạng thái đăng nhập. Kiểm tra Cache-Control: private hoặc no-store, quy tắc bypass và cách CDN xử lý cookie. Cần xử lý ngay vì đây là vấn đề rò rỉ dữ liệu.

### Cache hit thấp dù trang ít thay đổi

Cache key có thể chứa nhiều query string, cookie hoặc header không cần thiết. Các biến thể URL cũng có thể bị tạo ra bởi tham số theo dõi. Phân tích các khóa phổ biến, chuẩn hóa tham số không ảnh hưởng nội dung và chỉ phân biệt những chiều thực sự cần thiết.

### CDN trả lỗi đã được cache

Một số nền tảng có thể cache phản hồi lỗi hoặc chuyển hướng theo chính sách riêng. Nếu lỗi tạm thời 404/5xx hoặc redirect sai bị lưu lâu, người dùng tiếp tục gặp lỗi dù origin đã phục hồi. Kiểm tra TTL cho mã trạng thái, cache rule và purge phản hồi lỗi sau khi sửa nguyên nhân.

### Các điểm CDN trả nội dung không giống nhau

Có thể do purge chưa lan truyền, cấu hình PoP khác nhau, cache key khác nhau hoặc một số điểm chưa lấy được bản mới từ origin. So sánh header, thời gian phản hồi và nội dung tại nhiều vị trí; kiểm tra trạng thái phân phối của nhà cung cấp.

## 10. Tác động của cache và CDN tới SEO

Cache và CDN thường hỗ trợ SEO gián tiếp bằng cách giảm thời gian phản hồi, cải thiện khả năng phục vụ ổn định và giảm tải origin. Tuy nhiên, công cụ tìm kiếm xử lý nội dung mà crawler thực sự nhận được. Nếu edge trả bản HTML cũ hoặc chỉ thị sai, crawler có thể đọc tín hiệu SEO đã lỗi thời.

Những yếu tố cần chú ý:

- **Nội dung HTML cũ:** bài viết, tiêu đề, liên kết nội bộ hoặc dữ liệu sản phẩm đã cập nhật ở origin nhưng CDN vẫn trả bản trước.
- **Canonical hoặc hreflang cũ:** URL chuẩn hay quan hệ ngôn ngữ chưa được cập nhật trong bản HTML cache.
- **Noindex cũ hoặc thiếu noindex mới:** crawler có thể tiếp tục nhận chỉ thị lập chỉ mục không còn đúng mục tiêu.
- **Robots.txt bị cache:** thay đổi cho phép hoặc chặn crawler có thể chưa tới mọi điểm CDN. Cần xem header cache và kiểm tra nội dung robots.txt được phục vụ thực tế.
- **Redirect bị cache:** chuyển hướng cũ có thể tiếp tục đưa crawler tới URL sai sau khi cấu hình origin đã sửa.
- **Mã trạng thái bị cache:** lỗi 404 hoặc 5xx có thể còn xuất hiện ở edge sau khi tài nguyên đã được khôi phục.
- **Nội dung theo vị trí hoặc thiết bị:** nếu CDN phân phối phiên bản khác nhau, cần bảo đảm crawler nhận được phiên bản phù hợp và nội dung không bị phân biệt nhằm thao túng kết quả tìm kiếm.

Một trang trả 200 OK từ CDN chưa đủ để kết luận trang có thể được lập chỉ mục. Cần xem body, canonical, meta robots, X-Robots-Tag, liên kết và các nội dung quan trọng mà crawler nhận được. Tương tự, purge cache chỉ làm mới bản sao phân phối; nó không tự động yêu cầu công cụ tìm kiếm crawl hoặc index URL.

Đối với tài nguyên tĩnh, URL có phiên bản và TTL dài thường giúp tận dụng cache tốt. Đối với HTML quan trọng cho SEO, chọn TTL và cơ chế revalidation phù hợp để nội dung, canonical và chỉ thị robots được cập nhật đúng lúc. Không đặt TTL quá dài cho những trang thường xuyên đổi trạng thái lập chỉ mục hoặc chuyển hướng.

## 11. Quy trình kiểm tra cache khi có vấn đề SEO

Khi crawler hoặc người dùng nhận nội dung không như mong đợi, hãy kiểm tra theo thứ tự:

1. **Xác định URL và thời điểm:** ghi lại URL đầy đủ, tham số, khu vực truy cập và thời điểm thấy lỗi.
2. **Đọc phản hồi từ edge:** xem status code, Cache-Control, Age, ETag, Last-Modified, Vary, Location và header riêng của CDN như X-Cache nếu nhà cung cấp có.
3. **Phân biệt hit, miss và bypass:** xác định phản hồi được lấy từ cache hay origin. Tên và giá trị header chẩn đoán tùy nhà cung cấp.
4. **So sánh nội dung:** kiểm tra body HTML, title, canonical, robots directive, liên kết và dữ liệu có cấu trúc mà edge đang trả.
5. **Kiểm tra origin:** so sánh phản hồi tại origin với phản hồi edge bằng phương pháp quản trị được cấp phép; tránh suy luận từ một lần truy cập trình duyệt.
6. **Kiểm tra cache key:** xác định query string, cookie, header hoặc biến thể thiết bị/ngôn ngữ nào làm thay đổi nội dung.
7. **Làm mới đúng phạm vi:** purge URL hoặc tag cần thiết, sửa TTL/cache rule hoặc phát hành URL phiên bản mới.
8. **Xác minh lại:** kiểm tra phản hồi từ edge sau thay đổi và theo dõi log crawl hoặc báo cáo quản trị tìm kiếm để xác nhận crawler có nhận được nội dung mới.

### Lệnh xem header phản hồi

Có thể dùng curl để xem header mà một điểm truy cập trả về:

~~~bash
curl -sSI https://www.example.com/bai-viet/cache
~~~

Các header hữu ích có thể gồm:

| Header | Cách đọc |
|---|---|
| Cache-Control | Chính sách cache do phản hồi công bố |
| Age | Số giây phản hồi đã nằm trong cache dùng chung, nếu có |
| ETag | Validator của phiên bản tài nguyên |
| Last-Modified | Thời điểm sửa đổi được công bố |
| Vary | Request header có thể làm thay đổi biến thể phản hồi |
| Via | Thông tin proxy trung gian theo chuẩn |
| X-Cache, CF-Cache-Status hoặc header tương tự | Dấu hiệu cache riêng của nhà cung cấp; ý nghĩa cụ thể cần xem tài liệu của họ |

Lệnh trên cho biết phản hồi từ đường truy cập đang kiểm tra; nó không chứng minh mọi PoP đều có cùng bản sao. Gửi Cache-Control: no-cache từ client cũng không bảo đảm mọi CDN sẽ bỏ qua cache. Muốn so sánh trực tiếp với origin hoặc purge, hãy dùng công cụ và quyền quản trị phù hợp của hệ thống.

## Checklist vận hành

- [ ] Phân loại rõ tài nguyên công khai, nội dung cá nhân hóa và dữ liệu nhạy cảm.
- [ ] Xác định cache key theo đúng những yếu tố làm thay đổi nội dung.
- [ ] Chọn TTL riêng cho HTML, tài nguyên tĩnh và API theo tốc độ thay đổi dữ liệu.
- [ ] Dùng private hoặc no-store cho phản hồi không được chia sẻ; hiểu đúng ý nghĩa của no-cache.
- [ ] Dùng URL có phiên bản cho tài nguyên tĩnh khi áp dụng TTL dài.
- [ ] Có quy trình purge/invalidation khi cập nhật nội dung, canonical, robots directive hoặc redirect.
- [ ] Kiểm tra phản hồi tại edge thay vì chỉ xem cấu hình ở origin.
- [ ] Xác minh robots.txt, HTML, canonical và mã trạng thái crawler nhận được sau khi triển khai.
- [ ] Theo dõi cache hit/miss, độ trễ, lỗi origin và sự khác biệt giữa các điểm CDN.

## Ghi nhớ

Trình duyệt, proxy, CDN và ứng dụng có thể lưu các bản sao ở những phạm vi khác nhau. Khi có cache hit, yêu cầu được phục vụ từ bản sao phù hợp; khi miss hoặc cần xác thực lại, yêu cầu đi tiếp tới tầng sau và có thể tới máy chủ gốc. TTL, cache key, validator và quy tắc purge quyết định bản sao nào được dùng và khi nào được cập nhật. Với SEO, cần xác minh nội dung, canonical, robots directive, redirect và mã trạng thái mà crawler nhận từ edge, vì phản hồi thực tế được phân phối mới là điều crawler xử lý.
