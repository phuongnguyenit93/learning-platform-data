# Áp dụng cache, CDN và phân phối tài nguyên phù hợp

Một website có thể có nội dung tốt, máy chủ ổn định và giao diện được tối ưu nhưng vẫn tải chậm nếu mỗi request đều phải quay về máy chủ gốc, tải lại những file không thay đổi hoặc truyền tài nguyên lớn qua khoảng cách mạng dài. Cache và Content Delivery Network (CDN) giúp giảm số lần xử lý lặp lại, rút ngắn đường truyền và phân phối tài nguyên từ vị trí gần người dùng hơn.

Tuy nhiên, bật cache không đồng nghĩa mọi nội dung đều nên được lưu lâu. Một file JavaScript có tên chứa mã phiên bản có thể được cache cả năm; trang giá sản phẩm cần cập nhật nhanh hơn; trang tài khoản có dữ liệu riêng tư không được đưa vào cache dùng chung. Nếu thiết lập sai, CDN có thể phục vụ nội dung cũ, hiển thị dữ liệu của người này cho người khác, giữ lại redirect lỗi hoặc khiến công cụ tìm kiếm nhìn thấy phiên bản HTML không còn đúng.

Áp dụng cache và CDN cần bắt đầu từ việc phân loại tài nguyên, xác định mức độ thay đổi, độ nhạy dữ liệu và yêu cầu cập nhật. Sau đó mới thiết kế HTTP headers, cache key, TTL, cơ chế xác thực lại, purge và giám sát.

Bài học này thuộc chương **Hiệu năng trang** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn cách phân biệt các lớp cache, thiết lập Cache-Control, ETag và Last-Modified, chọn CDN và cache key, version hóa tài nguyên, tối ưu hình ảnh và nén, xử lý cache HTML và dữ liệu cá nhân, vô hiệu hóa nội dung cũ, kiểm tra tác động đến SEO và Core Web Vitals.

## 1. Vì sao cần cache và CDN?

Cache lưu tạm một bản response hoặc tài nguyên để request sau có thể dùng lại trong thời gian phù hợp. CDN phân phối nội dung qua mạng lưới máy chủ biên (edge) ở nhiều khu vực, giúp người dùng lấy tài nguyên từ điểm gần họ hơn thay vì luôn kết nối đến origin.

### Lợi ích về hiệu năng

- Giảm số request phải xử lý tại máy chủ gốc.
- Giảm thời gian chờ khi tải ảnh, CSS, JavaScript, font và nội dung công khai.
- Giảm băng thông giữa người dùng và origin.
- Giảm tải cho ứng dụng và database.
- Hỗ trợ website phục vụ lượng truy cập tăng đột biến.
- Tăng khả năng phục vụ ổn định khi origin tạm thời chậm, nếu chính sách cho phép dùng response cũ.
- Giảm độ trễ cho người dùng ở xa trung tâm dữ liệu.

### Lợi ích với SEO

- Trang và tài nguyên tải nhanh hơn có thể cải thiện trải nghiệm người dùng.
- HTML và tài nguyên ổn định giúp crawler nhận được response nhất quán.
- Origin ít bị quá tải hơn, giảm nguy cơ lỗi 5xx trong thời điểm crawl.
- Tài nguyên được phân phối tốt hơn có thể cải thiện LCP.
- Cache có thể giảm thời gian chờ cho những lần truy cập lặp lại.

Cache và CDN không tự bảo đảm thứ hạng tìm kiếm. Tốc độ chỉ là một phần của trải nghiệm và hệ thống tìm kiếm còn đánh giá nội dung, mức liên quan, khả năng truy cập và nhiều tín hiệu khác.

### Không phải mọi response đều nên cache

Một website thường có nhiều loại nội dung:

- File CSS và JavaScript đã version hóa.
- Ảnh sản phẩm và ảnh bài viết.
- HTML của bài viết công khai.
- API trả danh sách sản phẩm.
- Giá và tình trạng tồn kho.
- Giỏ hàng và trang tài khoản.
- Kết quả tìm kiếm nội bộ.
- Nội dung preview hoặc staging.
- Response lỗi và redirect.

Mỗi nhóm có mức độ thay đổi và yêu cầu riêng. Cần thiết kế chính sách theo loại tài nguyên thay vì áp một TTL chung cho toàn website.

## 2. Phân biệt các lớp cache

Một request có thể đi qua nhiều lớp cache trước khi đến ứng dụng. Mỗi lớp có phạm vi, thời gian lưu và cách xác thực khác nhau.

### Browser cache

Browser cache nằm trên thiết bị người dùng. Trình duyệt lưu tài nguyên đã tải và có thể sử dụng lại khi người dùng mở trang khác hoặc quay lại website.

Phù hợp với:

- CSS, JavaScript, font và ảnh tĩnh.
- Tài nguyên có URL phiên bản ổn định.
- Response công khai có chính sách cache rõ ràng.
- HTML có thể lưu nhưng cần xác thực lại thường xuyên.

### Shared cache và reverse proxy

Shared cache có thể nằm ở reverse proxy, gateway hoặc lớp hạ tầng dùng chung. Nó có thể phục vụ cùng một response cho nhiều người dùng nếu response được phép chia sẻ và cache key phù hợp.

Cần đặc biệt cẩn trọng với:

- Cookie đăng nhập.
- Header Authorization.
- Dữ liệu theo người dùng.
- Nội dung theo vai trò hoặc quyền truy cập.
- Giá, giỏ hàng và trạng thái đơn hàng.

### CDN edge cache

CDN edge cache lưu tài nguyên ở các điểm phân phối gần người dùng. Khi có cache hit, edge có thể trả response mà không cần gọi origin.

Nếu chưa có bản lưu phù hợp, CDN gửi request về origin, nhận response và có thể lưu lại tùy chính sách.

### Origin shield hoặc tiered cache

Một số CDN có lớp cache trung gian giữa edge và origin. Nhiều edge có thể lấy cùng một tài nguyên từ lớp trung gian, giúp giảm số request trực tiếp đến origin.

### Application cache và database cache

Ứng dụng có thể cache kết quả truy vấn, object, fragment hoặc dữ liệu tính toán. Database cũng có buffer và cơ chế cache riêng.

Các lớp này không thay thế HTTP cache. Chúng giải quyết những phần khác nhau trong đường xử lý request.

### Service worker cache

Service worker có thể dùng Cache API để lưu response và chủ động quyết định khi nào dùng cache, khi nào gọi mạng. Cơ chế này hoạt động ở lớp ứng dụng trình duyệt và có thể tiếp tục phục vụ nội dung ngay cả khi HTTP cache đã hết freshness.

- Version hóa tên cache hoặc dữ liệu cache theo lần phát hành.
- Xóa cache cũ khi service worker kích hoạt phiên bản mới.
- Không cache response riêng tư hoặc response đã xác thực để dùng chung.
- Kiểm tra chiến lược update, offline fallback và cache invalidation.
- Không giả định xóa CDN cache sẽ tự xóa Cache API của trình duyệt.

Khi người dùng vẫn thấy nội dung cũ sau deploy, cần kiểm tra cả HTTP cache, CDN và service worker cache.

### Sơ đồ luồng request

~~~mermaid
flowchart TD
    A["Trình duyệt yêu cầu URL"] --> B{"Browser cache còn dùng được?"}
    B -->|Có| C["Dùng response đã lưu"]
    B -->|Không| D["Gửi request đến CDN"]
    D --> E{"Edge cache HIT?"}
    E -->|Có| F["CDN trả response"]
    E -->|Không| G["Origin shield hoặc reverse proxy"]
    G --> H{"Có bản cache phù hợp?"}
    H -->|Có| I["Trả response từ lớp trung gian"]
    H -->|Không| J["Ứng dụng và database xử lý"]
    J --> K["Origin trả response và cache headers"]
    K --> L["CDN lưu nếu được phép"]
    L --> F
    I --> F
    F --> M["Trình duyệt nhận tài nguyên"]
    C --> M
~~~

Không phải request nào cũng đi qua đủ các lớp trên. Kiến trúc thực tế phụ thuộc CDN, hosting, reverse proxy và ứng dụng.

## 3. Hiểu freshness, TTL và revalidation

TTL (Time to Live) là khoảng thời gian một response được xem là còn mới theo chính sách cache. Khi response hết hạn, cache có thể phải xác thực lại với origin trước khi tiếp tục sử dụng.

### Fresh response

Response còn trong thời hạn freshness có thể được dùng lại mà không cần gọi origin, nếu các điều kiện cache key và request phù hợp.

### Stale response

Response đã hết hạn freshness. Nó không nhất thiết phải bị xóa ngay. Cache có thể:

- Gửi request xác thực lại với origin.
- Nhận bản mới và thay response đã lưu.
- Nhận 304 Not Modified và giữ lại body cũ.
- Phục vụ response cũ trong một số trường hợp nếu chính sách cho phép.
- Bỏ response và lấy bản mới.

### Revalidation

Revalidation là quá trình hỏi origin xem bản đã lưu có còn hợp lệ không. Nếu nội dung không đổi, origin có thể trả 304 Not Modified, giúp tránh truyền lại toàn bộ body.

### TTL không phải thời gian tồn tại tuyệt đối

TTL chỉ xác định khoảng thời gian freshness theo cache policy. Response có thể bị xóa sớm do eviction, purge hoặc dung lượng cache. Ngược lại, response stale có thể được phục vụ trong phạm vi mà directive hoặc cấu hình cho phép.

### Hai cách sử dụng cache

- **Freshness caching:** dùng lại response khi còn mới.
- **Validation caching:** lưu response nhưng xác thực với origin trước khi dùng lại sau khi hết hạn.

Một website thường kết hợp cả hai. File có URL chứa content hash phù hợp với freshness dài; HTML thường cần TTL ngắn hoặc revalidation.

## 4. Các HTTP Cache-Control directive quan trọng

Cache-Control là header chính để điều khiển việc lưu và sử dụng response trong browser cache và shared cache như CDN.

| Directive | Ý nghĩa | Khi sử dụng |
|---|---|---|
| max-age | Thời gian response còn mới tính bằng giây | Thiết lập freshness cho cache |
| s-maxage | TTL riêng cho shared cache, ghi đè max-age ở shared cache | Điều khiển TTL CDN/reverse proxy |
| public | Cho phép shared cache lưu response trong những trường hợp phù hợp | Chỉ dùng với nội dung có thể chia sẻ |
| private | Response chỉ dành cho cache riêng của một người dùng | Nội dung cá nhân không được lưu ở shared cache |
| no-cache | Có thể lưu nhưng phải xác thực lại trước khi dùng | HTML cần cập nhật hoặc revalidate thường xuyên |
| no-store | Không được lưu response trong cache | Nội dung nhạy cảm hoặc không nên lưu |
| must-revalidate | Khi response stale, phải xác thực lại trước khi dùng | Dữ liệu không được phép dùng cũ |
| immutable | Trong thời hạn freshness, nội dung được coi là không thay đổi | File có URL version/hash |
| stale-while-revalidate | Có thể phục vụ response stale trong lúc xác thực lại | Nội dung công khai chấp nhận cũ ngắn hạn |
| stale-if-error | Có thể phục vụ response stale khi origin gặp lỗi | Nội dung ít rủi ro khi tạm thời cũ |

### Phân biệt no-cache và no-store

Đây là khác biệt rất quan trọng:

- no-cache không có nghĩa là không lưu. Cache có thể lưu response nhưng phải hỏi lại origin trước khi dùng.
- no-store yêu cầu cache không lưu request/response theo phạm vi directive.

Ví dụ:

~~~http
Cache-Control: no-cache
~~~

Response có thể được lưu, nhưng cache cần xác thực lại trước khi tái sử dụng.

~~~http
Cache-Control: no-store
~~~

Response không nên được lưu trong cache.

Theo RFC 9111, no-store không phải cơ chế bảo đảm quyền riêng tư tuyệt đối. Header này là chỉ dẫn cho cache tuân thủ; nó không thay thế authentication, authorization, TLS, bảo vệ thiết bị hoặc kiểm soát truy cập tại origin.

### Phân biệt private và public

- private ngăn shared cache lưu response theo quy tắc HTTP; browser cache riêng vẫn có thể lưu nếu các directive khác cho phép.
- public cho phép shared cache lưu response trong các trường hợp mà mặc định có thể không được phép, chẳng hạn một số response gắn với Authorization.

Không thêm public cho trang có dữ liệu cá nhân chỉ để tăng cache hit. Phải xác minh nội dung response có thực sự giống nhau cho mọi request cùng cache key.

### s-maxage và max-age

Ví dụ:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

Trong ví dụ này:

- Browser cache dùng max-age 60 giây.
- Shared cache như CDN dùng s-maxage 300 giây.
- s-maxage có ưu tiên đối với freshness của shared cache.

### stale-while-revalidate và stale-if-error

Ví dụ:

~~~http
Cache-Control: public, max-age=60, s-maxage=300, stale-while-revalidate=30, stale-if-error=300
~~~

Các directive stale là phần mở rộng được quy định trong RFC 5861. Khả năng hỗ trợ và cách áp dụng có thể khác giữa CDN. Chỉ dùng khi nội dung chấp nhận được việc cũ trong khoảng thời gian cho phép.

Không dùng stale cho dữ liệu cần chính xác tức thời như trạng thái thanh toán, quyền truy cập hoặc thao tác tài chính.

## 5. Chọn TTL theo loại tài nguyên

Không nên chọn TTL chỉ theo phần mở rộng file. Cần xem nội dung thay đổi thường xuyên đến đâu, có thể phục vụ cũ trong bao lâu và cách cập nhật khi deploy.

| Loại tài nguyên | Chính sách gợi ý | Lý do |
|---|---|---|
| CSS/JS có content hash | max-age dài, immutable | URL thay đổi khi nội dung thay đổi |
| Font có version | max-age dài, immutable | Ít thay đổi và có URL phiên bản |
| Ảnh sản phẩm công khai | TTL dài hoặc trung bình tùy quy trình cập nhật | Có thể purge hoặc version hóa ảnh |
| Ảnh chiến dịch | TTL theo thời gian chiến dịch hoặc URL version | Cần cập nhật đúng thời điểm |
| HTML bài viết công khai | TTL ngắn hoặc revalidation | Nội dung có thể được biên tập |
| HTML landing page | TTL ngắn, có thể dùng s-maxage riêng | Cần cân bằng tốc độ và cập nhật |
| API danh mục công khai | TTL ngắn hoặc trung bình | Dữ liệu thay đổi theo catalog |
| API tồn kho/giá | TTL rất ngắn hoặc bypass | Dữ liệu có thể ảnh hưởng quyết định mua |
| Trang tài khoản/giỏ hàng | private, no-store tùy dữ liệu | Có nội dung theo người dùng |
| Trang staging riêng tư | Bảo vệ truy cập, thường no-store | Không được chia sẻ qua cache |
| robots.txt và sitemap | TTL ngắn hoặc revalidation | Cần phản ánh thay đổi crawl và URL |

Các con số TTL phải được điều chỉnh theo tần suất cập nhật, lưu lượng, khả năng purge và mức độ chấp nhận nội dung cũ. Bảng trên là định hướng, không phải cấu hình bắt buộc cho mọi website.

## 6. Ví dụ Cache-Control cho các nhóm tài nguyên

### File tĩnh đã version hóa

Ví dụ CSS có tên chứa mã hash:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable
~~~

Chính sách này phù hợp khi URL thay đổi mỗi lần nội dung file thay đổi. Nếu website ghi đè nội dung tại cùng URL, cache dài có thể giữ bản cũ đến hết TTL.

### HTML công khai cần cập nhật thường xuyên

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: public, max-age=0, s-maxage=300, must-revalidate
ETag: "page-v42"
~~~

Ví dụ này yêu cầu browser xác thực lại, trong khi shared cache có thể dùng response trong 300 giây. Sau khi hết hạn, CDN cần revalidate theo chính sách.

Chỉ dùng public nếu HTML không chứa dữ liệu cá nhân hoặc nội dung khác nhau theo người dùng.

### API công khai thay đổi vừa phải

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=30
ETag: "catalog-v18"
~~~

Có thể phù hợp với danh sách danh mục hoặc nội dung công khai ít thay đổi trong thời gian ngắn.

### Trang cá nhân hoặc response nhạy cảm

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: private, no-store
~~~

Không đưa response chứa thông tin tài khoản, đơn hàng hoặc dữ liệu riêng tư vào shared cache.

### Trang cần lưu nhưng luôn kiểm tra phiên bản mới

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: no-cache
ETag: W/"article-2026-12-15"
Last-Modified: Mon, 15 Dec 2026 04:00:00 GMT
~~~

Browser có thể giữ bản response và gửi validator ở lần tiếp theo. Nếu nội dung không đổi, origin có thể trả 304.

## 7. ETag và Last-Modified giúp giảm truyền dữ liệu

Cache validator cho phép client hoặc shared cache hỏi origin xem tài nguyên có thay đổi hay không.

### ETag

ETag là mã nhận diện một phiên bản của resource. Server có thể tạo ETag từ hash nội dung, version hoặc cơ chế riêng.

Ví dụ:

~~~http
ETag: "article-42"
~~~

Khi response stale, cache gửi:

~~~http
If-None-Match: "article-42"
~~~

Nếu tài nguyên chưa thay đổi, server trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "article-42"
Cache-Control: public, max-age=0, s-maxage=300
~~~

Response 304 không gửi lại body. Client dùng body đã lưu trước đó cùng metadata được cập nhật.

### Last-Modified

Last-Modified cho biết thời điểm resource được sửa gần nhất.

~~~http
Last-Modified: Mon, 15 Dec 2026 04:00:00 GMT
~~~

Request xác thực lại có thể gửi:

~~~http
If-Modified-Since: Mon, 15 Dec 2026 04:00:00 GMT
~~~

Nếu nội dung chưa thay đổi kể từ thời điểm đó, server có thể trả 304 Not Modified.

### ETag và Last-Modified

| Tiêu chí | ETag | Last-Modified |
|---|---|---|
| Giá trị | Mã phiên bản do server tạo | Thời gian sửa |
| Độ chính xác | Có thể phản ánh chính xác phiên bản | Phụ thuộc độ chính xác timestamp |
| Conditional request | If-None-Match | If-Modified-Since |
| Phù hợp | File build, HTML, API | Nội dung có timestamp cập nhật rõ |
| Kết hợp | Có thể dùng đồng thời | Có thể dùng đồng thời |

Nếu cả If-None-Match và If-Modified-Since được gửi, If-None-Match có mức ưu tiên trong cơ chế xác thực theo HTTP.

### 304 không có nghĩa là không có request

Client vẫn gửi request đến server hoặc cache để xác thực. Lợi ích là không cần truyền lại body khi nội dung không đổi. Với tài nguyên lớn, điều này giảm băng thông đáng kể.

### Không tạo validator sai

- Không giữ ETag cũ sau khi body đã thay đổi.
- Không dùng Last-Modified giả hoặc luôn là thời điểm deploy gần nhất nếu nội dung không đổi.
- Không tạo ETag giống nhau cho các response có nội dung khác nhau.
- Nếu response phụ thuộc ngôn ngữ hoặc định dạng, validator cần phù hợp với biến thể đó.

## 8. CDN hoạt động như thế nào?

CDN gồm các điểm hiện diện (PoP) phân phối nội dung tại nhiều khu vực. Người dùng được định tuyến đến một điểm phù hợp dựa trên DNS, mạng và cơ chế điều phối của nhà cung cấp.

### Luồng cơ bản

1. Người dùng yêu cầu URL.
2. DNS hoặc lớp điều phối đưa request đến CDN.
3. Edge kiểm tra cache key.
4. Nếu có response còn mới và phù hợp, edge trả cache hit.
5. Nếu không có, edge chuyển request về origin hoặc lớp cache trung gian.
6. Origin trả response cùng cache headers.
7. CDN quyết định có lưu response hay không.
8. Request sau có thể nhận cache hit.

### Cache HIT và MISS

- HIT: response được lấy từ cache phù hợp.
- MISS: CDN không có response phù hợp và cần lấy từ upstream/origin.
- BYPASS: request không được đưa vào cache theo rule hoặc điều kiện.
- EXPIRED: response đã hết freshness và cần xác thực hoặc lấy bản mới.
- STALE: response cũ được phục vụ theo chính sách cho phép.

Tên trạng thái cụ thể tùy nhà cung cấp. Một MISS đầu tiên là bình thường; nếu mọi request đều MISS, cần kiểm tra cache key, TTL, rule và header.

### CDN không tự động cache mọi nội dung

Nhiều CDN có quy tắc mặc định theo loại file, status code hoặc Cache-Control. HTML và API động có thể không được cache nếu chưa cấu hình. Không giả định chỉ cần bật proxy DNS là toàn bộ website đã được cache.

### CDN và origin

CDN giảm request đến origin nhưng không thay thế origin. Những request cache bypass, nội dung động hoặc cache miss vẫn cần backend xử lý.

Cần theo dõi:

- Số request đến origin.
- Tỷ lệ hit/miss.
- Origin response time.
- Lỗi upstream.
- Băng thông.
- Số lần purge.
- Tình trạng kết nối edge–origin.

## 9. Thiết kế cache key chính xác

Cache key là định danh mà cache dùng để xác định response nào có thể được tái sử dụng cho request tiếp theo.

Theo HTTP, cache key tối thiểu dựa trên method và target URI; CDN có thể thêm các thành phần khác như host, scheme, query string, header hoặc cookie.

### Các thành phần thường gặp

- Scheme: HTTP hoặc HTTPS.
- Hostname.
- Path.
- Query string.
- Một số request headers.
- Cookie hoặc trạng thái người dùng nếu được cấu hình.
- Biến thể theo ngôn ngữ, thiết bị hoặc quốc gia.

### Cache key quá rộng

Nếu cache key đưa vào quá nhiều giá trị không cần thiết, mỗi request có thể tạo một bản cache khác nhau.

Ví dụ:

~~~text
/san-pham/abc/?utm_source=email
/san-pham/abc/?utm_source=social
/san-pham/abc/?utm_source=ads
~~~

Nếu UTM không làm thay đổi nội dung response, mỗi giá trị có thể tạo một cache entry riêng, làm giảm hit ratio.

Khi loại tracking parameter khỏi cache key, cần xác minh CDN vẫn chuyển tiếp hoặc xử lý request theo cách phù hợp với analytics và ứng dụng. Cách xử lý query string giữa cache key và origin khác nhau theo nhà cung cấp.

### Cache key quá hẹp

Nếu cache key bỏ qua tham số hoặc header làm thay đổi nội dung, cache có thể trả sai phiên bản.

Ví dụ:

~~~text
/danh-muc/?brand=abc
/danh-muc/?brand=xyz
~~~

Nếu brand thay đổi danh sách sản phẩm nhưng cache bỏ qua query string, người dùng có thể nhận danh sách sai.

### Quy tắc thiết kế

- Giữ hostname và scheme đúng theo kiến trúc.
- Giữ các query parameter thực sự làm thay đổi nội dung.
- Chỉ loại bỏ tracking parameter khi response không phụ thuộc vào chúng.
- Đưa biến thể ngôn ngữ vào URL hoặc cache key phù hợp.
- Không đưa cookie cá nhân vào cache key nếu mục tiêu là cache công khai.
- Bypass cache cho request đã xác thực nếu response mang dữ liệu cá nhân.
- Chuẩn hóa URL giữa cache key và request đến origin.
- Kiểm thử cả các tổ hợp query string, header và cookie.

Không thay đổi cache key chỉ để tăng hit ratio. Tính đúng đắn của response luôn quan trọng hơn tỷ lệ hit.

## 10. Dùng Vary đúng cách

Vary cho biết response có thể khác nhau theo một hoặc nhiều request headers. Cache phải phân biệt các biến thể tương ứng.

### Nén theo Accept-Encoding

Nếu server trả gzip hoặc Brotli tùy khả năng client, có thể dùng:

~~~http
Vary: Accept-Encoding
~~~

Cache cần phân biệt response đã nén và chưa nén để không gửi sai định dạng.

### Nội dung theo ngôn ngữ

Nếu cùng một URL trả tiếng Việt hoặc tiếng Anh theo Accept-Language:

~~~http
Vary: Accept-Language
~~~

Tuy nhiên, nếu website có URL riêng cho từng ngôn ngữ, chẳng hạn /vi/ và /en/, URL thường đã thể hiện biến thể rõ hơn và thuận lợi cho SEO quốc tế.

### Không Vary theo mọi thứ

Các header như User-Agent, Cookie hoặc header chứa giá trị cá nhân có thể tạo quá nhiều biến thể. Điều này làm giảm cache hit ratio và tăng nguy cơ cấu hình sai.

### Lưu ý

- Chỉ dùng Vary khi response thực sự phụ thuộc vào header đó.
- Kiểm tra CDN có hỗ trợ và áp dụng Vary như mong muốn không.
- Tránh Vary: * nếu muốn response được tái sử dụng qua cache.
- Với nội dung cá nhân, ưu tiên private/no-store hoặc bypass thay vì cố cache theo từng cookie.
- Khi tối ưu ảnh theo Accept, bảo đảm cache key phân biệt đúng định dạng.

## 11. Quản lý query string và cookie

Query string thường được dùng cho tracking, bộ lọc, sắp xếp, phân trang và biến thể nội dung. Không thể loại bỏ tất cả query string một cách an toàn.

### Nhóm query parameter

| Nhóm | Ví dụ | Cách xử lý cache |
|---|---|---|
| Tracking | utm_source, utm_campaign | Có thể loại khỏi cache key nếu không đổi nội dung |
| Sorting | sort=price | Giữ nếu thứ tự làm thay đổi response |
| Filter | brand=abc, color=black | Giữ nếu tập dữ liệu thay đổi |
| Pagination | page=2 | Giữ vì nội dung trang khác |
| Search query | q=may-loc | Thường không cache lâu; cân nhắc bypass |
| Session ID | session=... | Không dùng làm cache key công khai; cần kiểm tra thiết kế session |
| Preview token | preview=... | Không cache dùng chung; cần kiểm soát truy cập |

### Cookie

Cookie có thể thể hiện trạng thái đăng nhập, giỏ hàng, ngôn ngữ hoặc lựa chọn người dùng. Nếu response thay đổi theo cookie, không được dùng chung cache entry cho những request khác nhau.

Không mặc định mọi request có cookie đều phải bypass; cần xem cookie đó có ảnh hưởng nội dung hay không và CDN hỗ trợ cấu hình thế nào. Với cookie đăng nhập hoặc dữ liệu riêng tư, lựa chọn an toàn thường là bypass shared cache.

### Tránh cache poisoning

Cache poisoning có thể xảy ra khi response phụ thuộc vào một request header hoặc tham số mà cache key không tính đến. Kẻ tấn công có thể làm cache lưu một response bị ảnh hưởng rồi phục vụ lại cho request khác.

Cần:

- Chỉ chấp nhận hostname hợp lệ.
- Chuẩn hóa URL và header nhất quán.
- Kiểm tra X-Forwarded-Host, Forwarded và các header điều khiển origin.
- Không dùng dữ liệu header không tin cậy để tạo link canonical hoặc redirect.
- Không bỏ qua tham số có ảnh hưởng nội dung.
- Kiểm tra các rule cache deception và path normalization của CDN.

## 12. Cache HTML và trang động

HTML thường khó cache hơn ảnh hoặc file CSS vì nội dung có thể chứa dữ liệu mới, liên kết đến tài nguyên version mới và thông tin phụ thuộc người dùng.

### HTML công khai, ít thay đổi

Có thể dùng TTL ngắn ở CDN và revalidation ở browser. Khi nội dung được cập nhật, purge hoặc thay đổi version/validator để cache lấy bản mới.

### HTML công khai, cập nhật thường xuyên

Có thể dùng max-age thấp hoặc no-cache để xác thực lại. CDN có thể có TTL riêng nhưng phải phù hợp với độ trễ cập nhật chấp nhận được.

### HTML cá nhân hóa

Nếu trang có tên người dùng, giỏ hàng, đơn hàng, giá riêng hoặc nội dung theo quyền:

- Không cache response đó trong shared cache.
- Dùng private/no-store khi nội dung nhạy cảm.
- Tách phần công khai và phần cá nhân hóa nếu kiến trúc cho phép.
- Không chỉ dựa vào Cookie để phân biệt cache nếu cache key chưa được kiểm tra.
- Kiểm thử bằng hai tài khoản khác nhau.

### Edge-side caching cho HTML

CDN có thể cache HTML công khai nếu cấu hình rõ:

- Chỉ cache route được phép.
- Bypass khi có session hoặc authorization.
- Xử lý query string đúng.
- Dùng TTL phù hợp.
- Purge khi nội dung cập nhật.
- Không cache staging hoặc preview.
- Kiểm tra canonical, robots, hreflang và structured data trong response cache.

### Không cache app shell thay cho nội dung cần index

Nếu HTML chỉ chứa app shell và nội dung chính phụ thuộc API, cache HTML nhanh không giải quyết được việc crawler không nhìn thấy nội dung. Cần kiểm tra cả API, render và URL.

## 13. Bảo vệ dữ liệu cá nhân và response có xác thực

Cache sai có thể trở thành sự cố bảo mật nghiêm trọng nếu response của một người dùng được phục vụ cho người khác.

### Những response cần tránh cache dùng chung

- Trang tài khoản.
- Giỏ hàng.
- Lịch sử đơn hàng.
- Kết quả tìm kiếm riêng.
- Trang quản trị.
- API có thông tin cá nhân.
- Response chứa token hoặc mã xác thực.
- Trang có giá hoặc quyền lợi theo từng khách hàng.

### Header cho response nhạy cảm

~~~http
Cache-Control: private, no-store
~~~

Header này là một lớp chỉ dẫn cho cache. Nó không thay thế xác thực, phân quyền, TLS hoặc kiểm soát ở CDN và origin.

### Authorization

Theo quy tắc HTTP, shared cache có giới hạn khi lưu response của request mang Authorization. Một số directive như public có thể cho phép chia sẻ trong điều kiện nhất định. Vì vậy, không thêm public hoặc cấu hình CDN cache mọi response mà chưa kiểm tra dữ liệu và quyền truy cập.

### Set-Cookie

Một response có Set-Cookie cần được xem xét kỹ. Hành vi mặc định của CDN với Set-Cookie khác nhau theo nhà cung cấp và rule. Không giả định chỉ cần có Set-Cookie là CDN sẽ tự động bỏ cache.

Nếu response mang dữ liệu cá nhân, cấu hình bypass/private/no-store rõ ràng và kiểm tra bằng nhiều tài khoản.

### Kiểm thử chéo tài khoản

1. Đăng nhập tài khoản A và mở URL cần kiểm tra.
2. Ghi response headers và nội dung.
3. Đăng nhập tài khoản B trên phiên độc lập.
4. Mở cùng URL.
5. Xác nhận không nhận dữ liệu của A.
6. Kiểm tra cache status và cache key.
7. Kiểm tra CDN có bypass khi request đã xác thực không.

Không thử nghiệm trên dữ liệu khách hàng thật nếu không có phê duyệt và môi trường kiểm thử phù hợp.

## 14. Version hóa tài nguyên tĩnh

Version hóa tài nguyên là cách quan trọng để dùng TTL dài mà vẫn bảo đảm người dùng nhận bản mới khi nội dung thay đổi.

### Tên file có content hash

Ví dụ:

~~~text
/app.7f31c9.js
/styles.4ab210.css
/logo.9d8c2e.svg
~~~

Khi nội dung thay đổi, build tạo URL mới:

~~~text
/app.b8a4d11.js
~~~

URL mới tạo cache key mới nên cache cũ không còn được dùng cho bản phát hành mới.

### Chính sách cache

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Phù hợp với tài nguyên có URL đổi theo nội dung. immutable cho biết client không cần revalidate trong thời hạn freshness.

### Quy trình deploy an toàn

1. Build file mới với tên chứa hash.
2. Upload tài nguyên mới lên origin và CDN.
3. Xác minh tài nguyên mới truy cập được.
4. Publish HTML tham chiếu đến file mới.
5. Giữ tài nguyên cũ đủ lâu để HTML cũ hoặc tab đang mở vẫn tải được.
6. Dọn tài nguyên cũ theo chính sách lưu giữ.

Nếu publish HTML trước khi upload file mới, người dùng có thể nhận HTML tham chiếu đến tài nguyên chưa tồn tại.

### Không version hóa bằng cách ghi đè URL

Nếu URL giữ nguyên nhưng nội dung thay đổi, cache dài có thể tiếp tục dùng bản cũ. Trong trường hợp không thể đổi URL, cần TTL ngắn, revalidation hoặc purge.

## 15. Phân phối hình ảnh và video qua CDN

Ảnh thường chiếm tỷ trọng lớn trong dung lượng trang. CDN có thể lưu và phân phối ảnh gần người dùng, đồng thời hỗ trợ chuyển đổi kích thước và định dạng.

### Tối ưu ảnh trước khi cache

- Chọn kích thước phù hợp với vùng hiển thị.
- Dùng srcset và sizes cho responsive images.
- Dùng AVIF hoặc WebP khi phù hợp, có fallback.
- Nén ảnh với chất lượng phù hợp.
- Khai báo width và height để giảm layout shift.
- Dùng alt mô tả ảnh có ý nghĩa.
- Không lazy-load ảnh LCP quan trọng ở màn hình đầu tiên.
- Lazy-load ảnh nằm ngoài viewport khi phù hợp.

### Ví dụ responsive image

~~~html
<img
  src="/images/san-pham-800.webp"
  srcset="/images/san-pham-400.webp 400w,
          /images/san-pham-800.webp 800w,
          /images/san-pham-1200.webp 1200w"
  sizes="(max-width: 600px) 100vw, 50vw"
  width="800"
  height="600"
  alt="Máy lọc không khí ABC"
>
~~~

Trình duyệt chọn ảnh phù hợp với viewport và mật độ điểm ảnh.

### CDN image transformation

Một số CDN có thể tạo ảnh theo tham số như:

- width.
- height.
- quality.
- format.
- crop.
- device pixel ratio.

Cần giới hạn tập giá trị hợp lệ để tránh tạo vô số biến thể cache. Không cho phép request tùy ý tạo ảnh kích thước cực lớn hoặc chất lượng không giới hạn.

### Content negotiation

Nếu CDN hoặc origin chọn AVIF, WebP hay JPEG dựa trên Accept header, cache phải phân biệt đúng biến thể. Có thể dùng Vary: Accept hoặc cơ chế cache variant tương ứng của nhà cung cấp.

### Video

Video lớn có thể cần streaming, byte range và CDN phù hợp. Không cache một response partial hoặc range như thể đó là toàn bộ video. Kiểm tra hỗ trợ Range, Content-Range, status 206 và cache behavior theo tài liệu CDN.

## 16. Nén và phân phối CSS, JavaScript, font

Nén giảm số byte truyền qua mạng. CDN hoặc origin có thể phục vụ gzip hoặc Brotli tùy khả năng client.

### Gzip và Brotli

- Gzip có hỗ trợ rộng.
- Brotli thường nén tốt cho text-based assets.
- Content-Encoding cho biết định dạng đã nén.
- Vary: Accept-Encoding giúp cache phân biệt response theo khả năng giải nén của client.

Ví dụ:

~~~http
Content-Type: text/css
Content-Encoding: br
Vary: Accept-Encoding
Cache-Control: public, max-age=31536000, immutable
~~~

Không nén lại JPEG, WebP, AVIF, MP4 hoặc WOFF2 nếu tài nguyên đã được nén hiệu quả. Nén hai lần có thể tăng tải CPU mà không giảm đáng kể dung lượng.

### CSS và JavaScript

- Minify để giảm dung lượng truyền.
- Tách bundle theo route khi phù hợp.
- Loại bỏ code không dùng.
- Tránh tải nhiều thư viện chỉ cho một chức năng nhỏ.
- Dùng content hash cho file build.
- Không cache lỗi hoặc file build chưa hoàn tất.
- Kiểm tra MIME type và Content-Encoding.

### Font

- Chỉ tải các font weight cần thiết.
- Ưu tiên WOFF2.
- Dùng font-display phù hợp để tránh văn bản bị ẩn quá lâu.
- Preload đúng font thực sự cần cho nội dung đầu trang.
- Đảm bảo CORS nếu font được phân phối từ hostname khác.
- Cache font version hóa với TTL dài.

### HTTP/2 và HTTP/3

CDN có thể hỗ trợ HTTP/2 hoặc HTTP/3 để cải thiện việc truyền nhiều tài nguyên và giảm độ trễ kết nối. Giao thức mới không thay thế việc giảm dung lượng, tối ưu cache key hoặc giảm số request không cần thiết.

Không cần chia tài nguyên sang quá nhiều hostname chỉ để tạo kết nối song song; cần kiểm tra lợi ích thực tế trong kiến trúc HTTP hiện tại.

## 17. Ưu tiên phân phối tài nguyên quan trọng

Cache giúp tái sử dụng tài nguyên; thứ tự tải quyết định tài nguyên nào được ưu tiên trong lần tải đầu.

### Tài nguyên quan trọng

- HTML chính.
- CSS cần cho phần đầu trang.
- Ảnh LCP.
- Font cần hiển thị nội dung đầu trang.
- JavaScript cần thiết cho tương tác ban đầu.

### Preload và fetchpriority

Có thể dùng preload cho tài nguyên chắc chắn cần sớm, hoặc fetchpriority="high" cho ảnh LCP phù hợp.

Ví dụ:

~~~html
<link
  rel="preload"
  as="image"
  href="/images/hero-1200.webp"
  fetchpriority="high"
>
~~~

Không preload quá nhiều file. Nếu ưu tiên tất cả tài nguyên, trình duyệt không còn cơ sở để ưu tiên tài nguyên quan trọng nhất.

### Không lazy-load ảnh LCP

Ảnh lớn nhất trong viewport thường đóng vai trò quan trọng với LCP. Nếu lazy-load ảnh này, trình duyệt có thể phát hiện và tải ảnh muộn hơn. Dùng URL có thể phát hiện sớm, kích thước phù hợp và ưu tiên tải khi cần.

## 18. Purge, invalidation và cập nhật cache

Khi nội dung thay đổi, cần bảo đảm cache không tiếp tục phục vụ bản cũ lâu hơn mức chấp nhận được.

### Các phương pháp cập nhật

- Chờ TTL hết hạn.
- Revalidate bằng ETag hoặc Last-Modified.
- Purge theo URL.
- Purge theo tag hoặc surrogate key.
- Purge theo prefix hoặc hostname.
- Thay URL bằng content hash mới.
- Dùng stale-while-revalidate nếu nội dung cho phép.

### Purge theo URL

Phù hợp khi chỉ một số trang hoặc ảnh thay đổi. Cần bảo đảm purge đúng mọi biến thể cache key, gồm query string, header hoặc cookie nếu có.

### Purge theo tag

Nếu CDN hỗ trợ cache tag, có thể gắn tag theo nhóm nội dung, ví dụ:

~~~http
Cache-Tag: product-abc, category-air-purifier
~~~

Khi sản phẩm ABC thay đổi, hệ thống có thể purge các response liên quan đến tag đó. Tên header và cách purge phụ thuộc nhà cung cấp.

### Purge toàn bộ cache

Chỉ dùng khi có sự cố diện rộng hoặc cần xóa mọi response. Purge all có thể làm cache lạnh, khiến nhiều request đồng thời quay về origin và gây tải đột biến.

### Cache stampede

Khi một tài nguyên hết hạn, nhiều request cùng lúc có thể gọi origin để lấy bản mới. Có thể giảm hiện tượng này bằng:

- Request coalescing hoặc collapsed forwarding nếu CDN hỗ trợ.
- Stale-while-revalidate.
- Làm mới cache chủ động trước khi hết hạn.
- TTL có jitter ở lớp application cache.
- Origin shield hoặc tiered cache.

### Sau khi purge

- Kiểm tra response mới từ origin.
- Kiểm tra cache status.
- Kiểm tra nội dung HTML, canonical và robots.
- Kiểm tra tài nguyên con.
- Theo dõi tải origin trong giai đoạn cache được làm nóng lại.

## 19. Xử lý cache cho redirect, lỗi, robots.txt và sitemap

Không chỉ nội dung 200 mới có thể được cache. Redirect và response lỗi cũng có thể được lưu tùy status, header và cấu hình CDN.

### Redirect

- Redirect 301/308 có thể được cache lâu.
- Redirect 302/307 cần TTL phù hợp với tính tạm thời.
- Nếu redirect mapping sai, cache có thể giữ đường dẫn sai.
- Sau khi sửa, purge response redirect cũ nếu cần.
- Không redirect mọi URL lỗi về trang chủ.

### 404 và lỗi máy chủ

Có thể có negative caching cho 404 hoặc một số lỗi. TTL quá dài có thể khiến URL vừa được tạo vẫn tiếp tục trả 404 từ cache.

Không cache 5xx lâu nếu lỗi chỉ là tạm thời. Kiểm tra CDN có cache response lỗi theo rule riêng hay không.

### robots.txt

Robots.txt ảnh hưởng đến hướng dẫn crawl. Khi thay đổi quy tắc, cần bảo đảm CDN không giữ bản cũ quá lâu.

- Dùng TTL hợp lý.
- Purge sau thay đổi quan trọng.
- Kiểm tra response đúng hostname.
- Không chặn tài nguyên cần crawl ngoài ý muốn.
- Không dùng robots.txt như biện pháp bảo mật.

### XML sitemap

Sitemap cần được cập nhật khi URL được thêm, xóa hoặc thay đổi. Dùng cache TTL phù hợp và validator nếu có. Không để CDN tiếp tục phục vụ sitemap cũ quá lâu sau một đợt migration hoặc thay đổi cấu trúc URL.

## 20. Cấu hình CDN, DNS, TLS và bảo vệ origin

CDN thường được đưa vào đường truy cập thông qua DNS hoặc cấu hình proxy. Việc chuyển đổi cần bảo đảm hostname, chứng chỉ và origin hoạt động nhất quán.

### Các bước cấu hình tổng quát

1. Xác minh domain và hostname.
2. Cấu hình origin server và cổng kết nối.
3. Thiết lập DNS hoặc proxy theo hướng dẫn nhà cung cấp.
4. Cài chứng chỉ TLS hợp lệ.
5. Bảo đảm kết nối CDN đến origin được mã hóa và xác thực đúng.
6. Cấu hình cache rules và cache key.
7. Cấu hình WAF và rate limit.
8. Kiểm tra header và response.
9. Kiểm thử trước khi chuyển toàn bộ traffic.
10. Theo dõi lỗi và rollback nếu cần.

### TLS end-to-end

Nếu người dùng kết nối HTTPS đến CDN nhưng CDN kết nối origin qua HTTP, dữ liệu trên chặng CDN–origin không được mã hóa. Nên cấu hình TLS đến origin và xác minh chứng chỉ theo mô hình bảo mật của nhà cung cấp.

### Bảo vệ origin

Nếu origin vẫn mở công khai, người khác có thể truy cập trực tiếp và bỏ qua CDN, WAF hoặc cache rules. Có thể giới hạn origin chỉ nhận kết nối từ CDN, dùng authenticated origin pull hoặc cơ chế private connectivity nếu nhà cung cấp hỗ trợ.

Cần bảo đảm không khóa nhầm hệ thống giám sát, deploy hoặc dịch vụ nội bộ được phép kết nối.

### DNS và hostname

- Giữ canonical host nhất quán.
- Chuyển hướng HTTP sang HTTPS nếu đó là chính sách website.
- Không để staging và production dùng chung cache key.
- Kiểm tra wildcard DNS và hostname cũ.
- Theo dõi chứng chỉ hết hạn.
- Kiểm tra redirect loop sau khi thay đổi proxy hoặc SSL mode.

## 21. Cache và SEO: những điểm cần đặc biệt lưu ý

Cache giúp phân phối response hiệu quả hơn, nhưng nội dung công cụ tìm kiếm nhận được vẫn phải chính xác.

### Googlebot nhận response từ CDN

Crawler có thể đi qua CDN giống các request khác. Nếu CDN trả cache hit, crawler nhận bản đang được cache phục vụ.

Cần bảo đảm:

- Nội dung cache là nội dung đúng cho URL.
- HTML không bị cá nhân hóa sai.
- Canonical và robots directives chính xác.
- Structured data phản ánh nội dung hiện tại.
- Redirect và status code không bị lưu sai.
- CDN không phân biệt bot và người dùng để phục vụ nội dung khác nhau ngoài mục đích hợp lệ.

### Cập nhật nội dung và crawl

Nếu bài viết hoặc sản phẩm vừa cập nhật nhưng CDN còn phục vụ bản cũ, crawler có thể chưa thấy nội dung mới. Dùng purge, TTL ngắn hoặc revalidation phù hợp với mức độ cập nhật.

Không cần purge toàn bộ website sau mỗi lần sửa một đoạn nội dung. Có thể purge URL hoặc nhóm tài nguyên liên quan.

### Canonical và redirect

- Cache canonical sai có thể khiến crawler nhận tín hiệu không đúng.
- Cache redirect cũ có thể tiếp tục đưa crawler đến URL không mong muốn.
- Cache HTML và sitemap cần đồng bộ với URL chuẩn.
- Sau migration, kiểm tra cache của redirect và response ở cả URL cũ lẫn mới.

### Robots và noindex

Nếu đã gỡ noindex nhưng CDN vẫn phục vụ HTML cũ, crawler có thể tiếp tục thấy chỉ thị noindex. Ngược lại, nếu vừa thêm noindex nhưng cache vẫn giữ bản cũ, URL có thể tiếp tục được phục vụ với tín hiệu cũ.

Sau thay đổi quan trọng về robots hoặc index directive, purge hoặc xác thực lại response liên quan.

### Tính nhất quán giữa thiết bị và vùng địa lý

Không để cache key khiến mobile nhận nội dung thiếu so với desktop hoặc crawler nhận phiên bản không đầy đủ. Responsive design thường nên dùng cùng nội dung và URL, với CSS và ảnh phù hợp thiết bị.

Nếu nội dung thực sự thay đổi theo ngôn ngữ hoặc thị trường, hãy dùng URL và tín hiệu quốc tế hóa rõ ràng; cache cần phân biệt đúng các phiên bản.

## 22. Cache và Core Web Vitals

Cache và CDN có thể hỗ trợ hiệu năng, nhưng mỗi chỉ số phản ánh một phần khác nhau của trải nghiệm.

| Chỉ số | Đo lường | Cache/CDN có thể hỗ trợ |
|---|---|---|
| LCP | Thời gian hiển thị phần tử nội dung lớn nhất | Giảm TTFB, phân phối ảnh LCP, CSS và font nhanh hơn |
| INP | Độ phản hồi với tương tác | Giảm tải mạng cho tài nguyên có thể hỗ trợ gián tiếp; không thay thế tối ưu JavaScript và main thread |
| CLS | Mức dịch chuyển bố cục bất ngờ | Phân phối ảnh/font ổn định; cần khai báo kích thước và bố cục trước |

### Mốc Core Web Vitals

Ở phân vị thứ 75 của dữ liệu thực tế:

- LCP tốt: không quá 2,5 giây.
- INP tốt: không quá 200 mili giây.
- CLS tốt: không quá 0,1.

Đây là ngưỡng đánh giá trải nghiệm, không phải TTL cache. Cần đo theo thiết bị và nhóm URL.

### TTFB

Time to First Byte là thời gian từ lúc client gửi request đến khi nhận byte đầu tiên. Cache hit ở CDN có thể giảm TTFB, đặc biệt khi origin ở xa hoặc xử lý chậm.

Tuy nhiên, TTFB tốt không bảo đảm LCP tốt nếu ảnh chính quá lớn, CSS chặn render hoặc JavaScript chiếm nhiều thời gian.

### Field data và lab data

- Field data phản ánh trải nghiệm người dùng thật.
- Lab data giúp tái hiện và chẩn đoán trong điều kiện kiểm soát.
- Search Console Core Web Vitals report giúp theo dõi nhóm URL dựa trên dữ liệu thực tế.
- Lighthouse và PageSpeed Insights hỗ trợ kiểm tra từng trang.

Không kết luận CDN thành công chỉ dựa vào một lần đo Lighthouse hoặc cache hit ratio.

## 23. Đo lường cache hit ratio và hiệu quả phân phối

Cache cần được đo bằng cả hiệu quả cache và chất lượng response.

### Cache hit ratio

Công thức khái quát:

\[
\text{Hit ratio} =
\frac{\text{Cache HIT}}
{\text{Cache HIT}+\text{Cache MISS}}
\times 100\%
\]

Cần xác định rõ mẫu số. Một số hệ thống tính thêm revalidated hit, stale hit hoặc bỏ qua request BYPASS. Hãy dùng định nghĩa của nhà cung cấp để so sánh nhất quán.

### Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Cache hit ratio | Tỷ lệ request được phục vụ từ cache |
| Origin request volume | Số request còn phải về origin |
| Origin bandwidth | Dung lượng truyền từ origin |
| Edge TTFB | Thời gian phản hồi tại CDN |
| Origin response time | Thời gian xử lý ở origin |
| Cache age | Tuổi response trong cache |
| Revalidation rate | Tần suất cache phải xác thực lại |
| Purge volume | Số lượng response bị xóa khỏi cache |
| Error rate | Tỷ lệ 4xx/5xx theo lớp edge và origin |
| Stale response rate | Tỷ lệ response cũ được phục vụ nếu có số liệu |
| LCP/INP/CLS | Trải nghiệm người dùng thực tế |

### Phân đoạn dữ liệu

Theo dõi theo:

- Hostname và môi trường.
- Loại tài nguyên.
- Đường dẫn hoặc nhóm URL.
- Thiết bị.
- Khu vực.
- Status code.
- Cache status.
- Có cookie hoặc Authorization.
- Query string variant.
- Origin hoặc CDN PoP.

Một hit ratio cao không có ý nghĩa nếu CDN đang phục vụ sai nội dung. Tính chính xác của response là điều kiện trước khi tối ưu tỷ lệ hit.

## 24. Kiểm tra response headers bằng công cụ

Có thể dùng curl để kiểm tra header từ CDN và origin.

### Xem header của tài nguyên

~~~bash
curl -sSI https://www.example.com/assets/app.7f31c9.js
~~~

Lệnh trên dùng HEAD để xem header. Nếu cần kiểm tra hành vi của GET, có thể tải response headers và bỏ body:

~~~bash
curl -sS -D - -o /dev/null https://www.example.com/assets/app.7f31c9.js
~~~

Trong Windows PowerShell, gọi curl.exe để tránh alias curl trỏ đến Invoke-WebRequest.

### Gửi request yêu cầu xác thực lại

~~~bash
curl -sSI -H "Cache-Control: no-cache" https://www.example.com/
~~~

### Kiểm tra biến thể nén

~~~bash
curl -sSI -H "Accept-Encoding: br,gzip" https://www.example.com/assets/app.7f31c9.js
~~~

### Các header cần đọc

| Header | Mục đích |
|---|---|
| Cache-Control | Chính sách cache |
| Age | Tuổi response trong shared cache nếu được cung cấp |
| ETag | Validator của phiên bản |
| Last-Modified | Thời điểm cập nhật |
| Vary | Các request header tạo biến thể |
| Date | Thời điểm response được tạo |
| Expires | Thời điểm hết hạn theo cơ chế cũ |
| Content-Encoding | Định dạng nén |
| Content-Type | Loại nội dung |
| Content-Length | Kích thước body nếu được gửi |
| Via | Thông tin proxy trung gian nếu có |
| Server-Timing | Thời gian xử lý theo thành phần nếu được cấu hình |
| X-Cache / CF-Cache-Status | Header cache status riêng của nhà cung cấp |

Tên header cache status không phải chuẩn chung. Một số CDN dùng HIT, MISS, BYPASS, DYNAMIC hoặc các giá trị khác.

### Kiểm tra nhiều lần

- Gửi cùng URL nhiều lần từ cùng khu vực.
- So sánh cache status và Age.
- Thử URL có query string khác.
- Thử request có và không có cookie.
- Thử bằng tài khoản đăng nhập và chưa đăng nhập.
- Kiểm tra từ nhiều khu vực nếu website phục vụ nhiều thị trường.
- So sánh edge response với origin response khi có quyền truy cập.

Một MISS đầu tiên có thể là bình thường. Hai request đến hai PoP khác nhau cũng có thể có kết quả cache khác nhau.

## 25. Quy trình triển khai cache và CDN

### Bước 1: Kiểm kê tài nguyên

Nhóm URL theo:

- HTML.
- CSS/JavaScript.
- Font.
- Ảnh và video.
- API.
- Redirect.
- robots.txt và sitemap.
- Nội dung cá nhân.
- Preview và staging.

### Bước 2: Xác định yêu cầu cập nhật

Với mỗi nhóm, xác định:

- Nội dung thay đổi thường xuyên đến đâu?
- Có thể chấp nhận stale trong bao lâu?
- Có chứa dữ liệu cá nhân không?
- Có URL version hóa không?
- Có thể purge theo URL hoặc tag không?
- Ai chịu trách nhiệm khi response sai?

### Bước 3: Thiết kế HTTP headers

Thiết lập Cache-Control, validators và Vary ở origin hoặc lớp được chọn làm nguồn chính sách.

Không để origin và CDN ghi đè lẫn nhau mà không có tài liệu. Ghi rõ lớp nào quyết định browser TTL và shared cache TTL.

### Bước 4: Cấu hình CDN

- Cache eligibility.
- Cache key.
- TTL theo status và resource type.
- Bypass theo cookie hoặc Authorization.
- Vary và content negotiation.
- Origin shield hoặc tiered cache nếu cần.
- Purge API hoặc cache tags.
- TLS và origin access.

### Bước 5: Version hóa tài nguyên

Tạo tên file có hash cho CSS, JavaScript, font và ảnh cần cache lâu. Giữ tài nguyên cũ trong thời gian deploy chuyển tiếp.

### Bước 6: Kiểm thử

- Cache hit/miss.
- Response headers.
- URL query variants.
- Người dùng đăng nhập.
- Nội dung theo ngôn ngữ.
- Mobile và desktop.
- Redirect, 404 và 5xx.
- Canonical, robots và sitemap.
- Tải từ nhiều khu vực.

### Bước 7: Triển khai từng phần

Bắt đầu với tài nguyên tĩnh có rủi ro thấp, sau đó mới mở rộng sang HTML hoặc API công khai. Theo dõi hit ratio, lỗi và nội dung stale trước khi áp dụng rộng.

### Bước 8: Thiết lập vận hành

- Quy trình purge.
- Lịch review TTL.
- Người chịu trách nhiệm cache rules.
- Cảnh báo cache status bất thường.
- Quy trình rollback.
- Kiểm tra sau deploy.
- Nhật ký thay đổi cấu hình.

~~~mermaid
flowchart TD
    A["Kiểm kê tài nguyên"] --> B["Phân loại công khai, động, cá nhân"]
    B --> C["Xác định freshness và độ nhạy"]
    C --> D["Thiết kế Cache-Control và validators"]
    D --> E["Cấu hình CDN và cache key"]
    E --> F["Version hóa tài nguyên"]
    F --> G["Kiểm thử hit/miss, query, cookie và vùng"]
    G --> H{"Response đúng và hiệu năng đạt?"}
    H -->|Không| I["Sửa TTL, cache key hoặc bypass"]
    I --> G
    H -->|Có| J["Triển khai từng phần"]
    J --> K["Giám sát, purge và review định kỳ"]
~~~

## 26. Ví dụ thực hành: website thương mại điện tử

Một website bán thiết bị gia dụng có trang danh mục, trang sản phẩm, ảnh và API tồn kho.

### Hiện trạng

- Ảnh sản phẩm tải từ origin ở một khu vực.
- CSS và JavaScript không có content hash.
- HTML sản phẩm được cache 30 phút.
- Giá và tồn kho thay đổi thường xuyên.
- Một số trang tài khoản có cookie nhưng CDN vẫn cache theo URL.
- Sau deploy, người dùng vẫn thấy file JavaScript cũ.

### Phân tích

- Ảnh sản phẩm công khai phù hợp với CDN và TTL dài nếu có version hoặc purge.
- CSS/JS cần content hash để tránh URL cũ giữ nội dung cũ.
- HTML sản phẩm có thể dùng TTL ngắn hơn hoặc revalidation.
- API tồn kho cần TTL rất ngắn hoặc bypass tùy yêu cầu chính xác.
- Trang tài khoản phải bypass shared cache hoặc dùng private/no-store.
- Cache key không được bỏ qua tham số làm thay đổi biến thể sản phẩm.

### Hướng xử lý

1. Đưa ảnh và tài nguyên tĩnh lên CDN.
2. Version hóa CSS/JS bằng content hash.
3. Thiết lập Cache-Control riêng cho HTML, ảnh và API.
4. Bypass cache với request đã xác thực.
5. Giữ query parameter filter và variant trong cache key.
6. Loại UTM khỏi cache key chỉ khi xác minh nội dung không đổi.
7. Purge các URL sản phẩm khi cập nhật nội dung quan trọng.
8. Kiểm tra giá, tồn kho và response giữa hai tài khoản.
9. Theo dõi LCP, TTFB và origin request volume.

### Kết quả cần xác nhận

- Ảnh và asset tĩnh có cache hit ổn định.
- HTML sản phẩm cập nhật trong thời hạn đã định.
- Giá và tồn kho không bị stale quá mức chấp nhận.
- Không có response tài khoản bị chia sẻ.
- Sau deploy, HTML tham chiếu đúng file version mới.
- CDN giảm tải origin mà không làm sai nội dung.

## 27. Ví dụ thực hành: website tin tức và nội dung biên tập

Một website tin tức có nhiều bài viết được cập nhật liên tục. Trang chủ và chuyên mục thay đổi thường xuyên, còn ảnh và font ít thay đổi.

### Chính sách có thể áp dụng

| Loại | Chính sách |
|---|---|
| Ảnh bài viết đã version | TTL dài, purge theo URL hoặc tag khi thay ảnh |
| Font và asset build | TTL dài, immutable |
| HTML bài viết | TTL ngắn và revalidation |
| Trang chủ | TTL ngắn, purge khi có tin nổi bật |
| API live update | TTL rất ngắn hoặc bypass |
| Sitemap tin tức | TTL ngắn, cập nhật theo nội dung mới |
| robots.txt | TTL hợp lý, purge khi thay đổi quy tắc |

### Điểm cần theo dõi

- CDN không phục vụ title hoặc nội dung cũ sau khi biên tập sửa bài.
- Canonical vẫn trỏ đúng URL.
- lastmod trong sitemap phản ánh thay đổi thực chất.
- Trang chủ không giữ bản cache cũ sau khi thay tin nổi bật.
- Ảnh LCP được phân phối nhanh.
- Cache không làm sai phiên bản ngôn ngữ hoặc khu vực.

Không cần purge toàn bộ website mỗi khi xuất bản một bài. Có thể purge bài viết, trang chuyên mục và trang chủ có liên quan.

## 28. Những sai lầm thường gặp

- **Dùng cùng TTL cho mọi tài nguyên:** HTML, ảnh, API và dữ liệu cá nhân có yêu cầu khác nhau.
- **Nhầm no-cache với no-store:** no-cache yêu cầu revalidation; no-store ngăn lưu.
- **Cache trang đăng nhập:** có nguy cơ chia sẻ dữ liệu cá nhân.
- **Bỏ query string khỏi cache key:** có thể trả sai bộ lọc, phân trang hoặc biến thể.
- **Đưa mọi cookie vào cache key:** tạo quá nhiều cache entry và giảm hit ratio.
- **Bỏ qua Vary:** cache có thể trả sai định dạng nén hoặc ngôn ngữ.
- **Dùng TTL dài cho URL không version hóa:** người dùng có thể nhận file cũ.
- **Publish HTML trước asset mới:** HTML tham chiếu file chưa được upload.
- **Purge all sau mỗi lần sửa:** tạo cache lạnh và tăng tải origin.
- **Không purge redirect cũ:** người dùng và crawler tiếp tục bị chuyển sai.
- **Cache 404 quá lâu:** URL mới tạo vẫn bị coi là không tồn tại.
- **Cache 5xx dài:** lỗi tạm thời có thể tiếp tục được phục vụ.
- **Dùng stale cho dữ liệu giao dịch:** người dùng có thể nhận trạng thái sai.
- **Không kiểm tra origin bypass:** request trực tiếp có thể bỏ qua WAF và cache policy.
- **Chỉ nhìn hit ratio:** hit cao không chứng minh response đúng.
- **Không kiểm tra cache ở nhiều PoP:** hành vi cache có thể khác theo khu vực.
- **Không theo dõi robots và sitemap:** crawler có thể nhận bản cũ sau thay đổi.
- **Cho rằng CDN tự cải thiện mọi Core Web Vitals:** INP và CLS còn phụ thuộc JavaScript, bố cục và tương tác.

## 29. Checklist nghiệm thu cache và CDN

### Phân loại và chính sách

- Đã kiểm kê HTML, asset, ảnh, API và response cá nhân.
- Mỗi nhóm có TTL phù hợp.
- Đã phân biệt browser cache và shared cache.
- Đã hiểu đúng no-cache, no-store, private và public.
- Có quy tắc stale phù hợp mức rủi ro.
- Có chủ sở hữu và quy trình thay đổi cache rules.

### Cache key và bảo mật

- Cache key giữ host, path và query có ý nghĩa.
- Tracking parameter chỉ bị loại khi response không phụ thuộc.
- Vary được cấu hình đúng.
- Request có Authorization hoặc cookie cá nhân được xử lý an toàn.
- Không có dữ liệu người dùng bị chia sẻ qua cache.
- Không có dấu hiệu cache poisoning hoặc cache deception.
- Staging và production không dùng chung cache namespace ngoài ý muốn.

### Tài nguyên và phân phối

- CSS/JS có content hash.
- Asset mới được upload trước khi publish HTML.
- Ảnh có kích thước và định dạng phù hợp.
- Ảnh LCP không bị lazy-load sai.
- Nén và Content-Encoding hoạt động đúng.
- CDN có TLS đến origin.
- Origin được bảo vệ phù hợp.
- Font và tài nguyên bên thứ ba được kiểm soát.

### SEO và nội dung

- HTML cache có canonical đúng.
- Robots directives cập nhật sau deploy.
- Sitemap không bị cache quá lâu.
- Redirect và status code đúng.
- CDN không phục vụ nội dung khác nhau cho bot và người dùng ngoài mục đích hợp lệ.
- Nội dung mới được cập nhật trong thời hạn đã đặt.
- Trang staging và preview không bị cache công khai ngoài ý muốn.

### Đo lường và vận hành

- Đã kiểm tra HIT, MISS, BYPASS và Age.
- Có hit ratio theo nhóm tài nguyên.
- Theo dõi origin request và TTFB.
- Theo dõi Core Web Vitals ở dữ liệu thực tế.
- Có quy trình purge theo URL/tag.
- Có kế hoạch rollback và xử lý cache stampede.
- Đã kiểm thử sau deploy và từ nhiều khu vực.

## 30. Nguồn tham khảo chính thức

Khi triển khai thực tế, cần đối chiếu tiêu chuẩn HTTP và tài liệu của nhà cung cấp CDN đang sử dụng:

- IETF – [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): quy tắc cache key, freshness, validation, Cache-Control, shared cache và response stale.
- IETF – [RFC 5861: HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html): stale-while-revalidate và stale-if-error.
- IETF – [RFC 8246: HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246.html): directive immutable cho response không thay đổi trong thời hạn freshness.
- MDN – [HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): cách browser và shared cache sử dụng freshness, validation và conditional requests.
- MDN – [Cache-Control header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control): các directive trong request và response.
- MDN – [ETag header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/ETag): validator và cơ chế 304 Not Modified.
- web.dev – [General HTML performance considerations](https://web.dev/learn/performance/general-html-performance): cache HTML, version hóa tài nguyên và tối ưu phân phối tài nguyên.
- Cloudflare – [Cache keys](https://developers.cloudflare.com/cache/how-to/cache-keys/): query string, header, cookie, host và các thành phần của cache key.
- Cloudflare – [Cache Rules](https://developers.cloudflare.com/cache/how-to/cache-rules/): cấu hình cache eligibility, TTL và rule theo request.
- Google Search Central – [Understanding Core Web Vitals and Google Search results](https://developers.google.com/search/docs/appearance/core-web-vitals): mối liên hệ giữa trải nghiệm trang và các chỉ số LCP, INP, CLS.
- Search Console Help – [Core Web Vitals report](https://support.google.com/webmasters/answer/9205520): ngưỡng và dữ liệu thực tế ở phân vị thứ 75.

## Kết luận

Áp dụng cache và CDN hiệu quả bắt đầu từ việc hiểu tài nguyên nào có thể chia sẻ, tài nguyên nào thay đổi thường xuyên và response nào chứa dữ liệu riêng tư. Dùng TTL dài cho asset có content hash; dùng TTL ngắn hoặc revalidation cho HTML và API công khai; bypass hoặc dùng private/no-store cho nội dung cá nhân. Cache key và Vary phải phản ánh đúng những yếu tố làm thay đổi response.

CDN giúp phân phối nội dung gần người dùng hơn và giảm tải origin, nhưng cần cấu hình TLS, cache rules, purge, query string và quyền truy cập cẩn thận. Sau mỗi lần deploy hoặc thay đổi nội dung quan trọng, kiểm tra response headers, cache status, canonical, robots, sitemap và nội dung thực tế. Đo cả cache hit ratio, TTFB, origin load và Core Web Vitals; một cache hit chỉ có giá trị khi response được phục vụ nhanh và vẫn chính xác.
