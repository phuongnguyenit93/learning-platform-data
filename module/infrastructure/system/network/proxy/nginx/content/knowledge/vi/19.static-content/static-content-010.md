# Cache-Control, expires, ETag và Last-Modified cho nội dung tĩnh

## 1. Vì sao nội dung tĩnh cần chính sách cache?

Một website thường phục vụ nhiều loại tài nguyên: HTML, CSS, JavaScript, font, ảnh, biểu tượng và file tải xuống. Các tài nguyên này không thay đổi với cùng tần suất:

- HTML thường là điểm vào của ứng dụng và có thể trỏ tới phiên bản JavaScript/CSS mới sau mỗi lần deploy.
- File JavaScript, CSS đã gắn fingerprint vào tên có thể giữ nguyên nội dung trong thời gian dài.
- Ảnh và font có thể ít thay đổi nhưng đôi khi được thay thế tại cùng một URL.
- Nội dung cá nhân hóa hoặc file riêng tư cần chính sách cache chặt hơn.

Nếu trình duyệt phải tải lại toàn bộ tài nguyên trong mỗi lần truy cập, độ trễ và băng thông tăng lên. Nếu cache quá lâu cho một URL có nội dung thay đổi, người dùng có thể chạy mã JavaScript cũ hoặc nhìn thấy giao diện không đồng bộ.

Nginx cung cấp các cơ chế để kiểm soát hành vi này:

- **Cache-Control:** chỉ dẫn cho trình duyệt và các cache trung gian biết tài nguyên có thể được lưu, lưu trong bao lâu và khi nào phải xác minh lại.
- **expires:** directive của Nginx giúp sinh header Expires và Cache-Control theo thời gian cấu hình.
- **ETag:** validator nhận diện một phiên bản representation để client hỏi xem bản đang giữ có còn giống bản trên server không.
- **Last-Modified:** validator dựa trên thời điểm file được sửa đổi lần cuối.

Trong module **NETWORK_PROXY_NGINX**, các cơ chế này giúp tối ưu web server phục vụ nội dung tĩnh, giảm tải backend/CDN và triển khai phiên bản tài nguyên an toàn.

**Mục tiêu học tập:** sau bài này, người học có thể thiết kế Cache-Control cho HTML và static assets, cấu hình expires, giải thích ETag/Last-Modified, đọc conditional request, nhận diện response 304, kiểm tra header bằng curl và chẩn đoán tình trạng cache cũ sau deploy.

## 2. Hai khái niệm: freshness và validation

Cache có hai cách chính để tránh tải lại nội dung:

1. **Freshness (độ tươi):** cache biết bản sao còn trong thời hạn sử dụng nên có thể dùng ngay mà chưa hỏi origin server.
2. **Validation (xác minh):** khi bản sao hết thời hạn tươi, cache gửi request có validator. Server xác nhận bản cũ còn đúng hoặc trả representation mới.

~~~mermaid
flowchart TD
    A["Client có bản sao trong cache"] --> B{"Còn fresh?"}
    B -->|Có| C["Dùng bản sao, không cần request tới origin"]
    B -->|Không| D["Gửi conditional request"]
    D --> E{"Validator còn khớp?"}
    E -->|Có| F["304 Not Modified"]
    F --> G["Dùng body đã lưu, cập nhật metadata cache"]
    E -->|Không| H["200 OK + representation mới"]
    H --> I["Thay bản sao trong cache"]
~~~

`Cache-Control: max-age=3600` cho cache biết response có thể được xem là fresh trong 3.600 giây kể từ thời điểm được tạo theo quy tắc HTTP caching.

`Cache-Control: no-cache` vẫn cho phép lưu response, nhưng yêu cầu cache xác minh lại trước khi tái sử dụng.

`Cache-Control: no-store` yêu cầu cache không lưu response.

Ba chỉ dẫn này có ý nghĩa khác nhau; không dùng no-cache như từ đồng nghĩa của no-store.

## 3. Cache-Control và các directive thường gặp

Cache-Control là response header hiện đại để điều khiển cache HTTP. Một header có thể chứa nhiều directive, phân cách bằng dấu phẩy.

| Directive | Ý nghĩa |
| --- | --- |
| `public` | Response có thể được lưu bởi shared cache nếu các điều kiện khác cho phép |
| `private` | Response dành cho cache riêng của người dùng; shared cache không được lưu response này |
| `no-cache` | Có thể lưu, nhưng phải xác minh với origin trước khi dùng lại |
| `no-store` | Không lưu response trong cache |
| `max-age=N` | Thời gian freshness tối đa cho cache thông thường, tính bằng giây |
| `s-maxage=N` | Thời gian freshness cho shared cache; ghi đè max-age trong shared cache |
| `must-revalidate` | Khi response đã stale, cache phải xác minh lại trước khi dùng |
| `immutable` | Trong thời gian còn fresh, client không cần revalidate chỉ vì người dùng reload thông thường |
| `no-transform` | Cache trung gian không được tự ý chuyển đổi representation |
| `stale-while-revalidate=N` | Cho phép dùng bản stale trong một khoảng thời gian trong khi revalidation diễn ra nền, nếu cache hỗ trợ |
| `stale-if-error=N` | Cho phép dùng bản stale trong một khoảng thời gian khi origin gặp lỗi, nếu cache hỗ trợ |

### 3.1. max-age và s-maxage

~~~http
Cache-Control: public, max-age=600, s-maxage=3600
~~~

Trình duyệt có thể xem response fresh trong 600 giây. Shared cache như CDN có thể dùng thời gian 3.600 giây vì s-maxage có ưu tiên riêng cho shared cache.

Nếu response chứa dữ liệu người dùng đã đăng nhập, không nên thêm public hoặc s-maxage một cách máy móc. Shared cache có thể phục vụ lại nội dung cho người dùng khác nếu cache key và chính sách không được thiết kế đúng.

### 3.2. no-cache không có nghĩa là không lưu

~~~http
Cache-Control: no-cache
~~~

Trình duyệt có thể lưu body và validator. Khi cần dùng lại, nó gửi conditional request để server xác nhận bản sao còn hợp lệ. Nếu không thay đổi, server trả 304 và trình duyệt dùng body đã có.

### 3.3. no-store dành cho dữ liệu không nên được lưu

~~~http
Cache-Control: no-store
~~~

Directive này phù hợp với nội dung nhạy cảm hoặc response không được lưu theo chính sách ứng dụng. Nó không tự xóa những bản sao đã được lưu trước đó; cần cân nhắc URL, cache key và chính sách invalidation khi thay đổi yêu cầu bảo mật.

### 3.4. private và public

- private hạn chế việc shared cache lưu response, nhưng cache riêng của trình duyệt vẫn có thể lưu nếu các directive khác cho phép.
- public cho phép shared cache lưu response trong những trường hợp mà mặc định có thể không cho phép.

public không phải cơ chế xác thực hoặc phân quyền. Không dùng nó để biến một endpoint cá nhân hóa thành nội dung công khai.

### 3.5. immutable chỉ phù hợp với URL bất biến

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Chính sách này phù hợp với file có tên chứa fingerprint của nội dung, ví dụ `app.8c31e4ab.js`. Khi nội dung thay đổi, quá trình build tạo tên file mới và HTML mới tham chiếu tới URL mới.

Không dùng immutable một năm cho URL cố định như `/app.js` nếu file có thể được thay thế tại cùng đường dẫn. Client có thể giữ phiên bản cũ trong suốt thời gian freshness.

## 4. Expires và directive expires của Nginx

### 4.1. Expires là mốc thời gian tuyệt đối

Expires là HTTP response header chứa ngày giờ mà response trở nên stale. Ví dụ:

~~~http
Expires: Mon, 06 Dec 2027 10:00:00 GMT
~~~

Cache-Control max-age biểu diễn thời gian freshness tương đối bằng giây. Trong HTTP caching hiện đại, max-age có ưu tiên khi cùng tồn tại với Expires đối với cache hiểu Cache-Control.

### 4.2. expires tự sinh hai header

Trong Nginx, directive expires có thể thêm hoặc sửa Expires và Cache-Control:

~~~nginx
location /assets/ {
    expires 1h;
}
~~~

Nginx sẽ tạo thời điểm Expires tương ứng và Cache-Control có max-age=3600. Vì vậy không nên thêm một header Cache-Control thứ hai cùng mục đích trong cùng location nếu chưa hiểu cách các header trùng tên được kết hợp.

### 4.3. Các dạng giá trị thường dùng

| Cấu hình | Hành vi |
| --- | --- |
| `expires 1h;` | Freshness trong một giờ; tạo Expires và Cache-Control max-age |
| `expires 30d;` | Freshness trong 30 ngày |
| `expires modified +24h;` | Tính Expires từ thời điểm sửa file cộng 24 giờ |
| `expires -1;` | Expires ở quá khứ và Cache-Control no-cache |
| `expires epoch;` | Expires tại epoch và Cache-Control no-cache |
| `expires max;` | Expires ở mốc xa trong tương lai và max-age khoảng 10 năm |
| `expires off;` | Không thêm hoặc sửa hai header này |

Có thể dùng đơn vị s, m, h, d, w, M hoặc y theo cú pháp thời gian Nginx. Kiểm tra cú pháp directive theo phiên bản đang dùng trước khi triển khai.

### 4.4. Tính từ Last-Modified bằng modified

~~~nginx
location /downloads/ {
    expires modified +24h;
}
~~~

Nếu file được sửa lúc 10:00 ngày 1, Expires được tính từ mốc đó cộng 24 giờ, thay vì luôn tính 24 giờ kể từ lần response hiện tại.

Điều này có thể hữu ích khi muốn thời hạn cache gắn với tuổi của file, nhưng cần hiểu rằng file cũ đã gần hết freshness có thể được gửi với thời gian cache còn lại ngắn.

### 4.5. Không cấu hình expires và add_header Cache-Control trùng nhau

~~~nginx
location /assets/ {
    expires 1y;
    add_header Cache-Control "public, max-age=31536000, immutable";
}
~~~

expires 1y đã sinh Cache-Control max-age. add_header thêm một trường Cache-Control khác. Nhiều header cùng tên có thể gây cách diễn giải khó đoán giữa client và intermediary.

Chọn một cách:

- Dùng expires 1y khi chỉ cần Expires và max-age.
- Dùng expires off cùng add_header Cache-Control ... khi cần kiểm soát đầy đủ các directive như public, immutable hoặc s-maxage.

## 5. ETag và Last-Modified là hai validator

### 5.1. ETag

ETag là validator dạng opaque tag do server tạo. Ví dụ:

~~~http
ETag: "64f8a21c-2b70"
~~~

Client không nên tự suy diễn ý nghĩa bên trong ETag. Nó lưu giá trị và gửi lại trong request tiếp theo qua If-None-Match.

Nginx có directive:

~~~nginx
etag on;
~~~

Với static file, Nginx mặc định tạo ETag dựa trên metadata của file, gồm thời điểm sửa đổi và kích thước file. Đây không phải checksum nội dung hoặc hash mật mã của toàn bộ file.

Hệ quả: nếu nội dung file bị thay đổi nhưng quá trình deploy giữ nguyên cả mtime và kích thước, ETag dựa trên metadata có thể không đổi. Fingerprinted filename hoặc quy trình deploy bảo đảm metadata thay đổi sẽ giảm nguy cơ này.

Có thể tắt việc tạo ETag cho static response bằng etag off, nhưng cần cân nhắc vì client sẽ mất một cơ chế validator hữu ích.

### 5.2. Last-Modified

Last-Modified cho biết thời điểm representation được sửa đổi lần cuối:

~~~http
Last-Modified: Sun, 06 Dec 2026 09:30:00 GMT
~~~

Với static file, Nginx sử dụng thời gian sửa đổi của file làm Last-Modified. Client gửi lại giá trị này qua If-Modified-Since khi cần revalidate.

Last-Modified dễ hiểu và tương thích rộng, nhưng độ chính xác thời gian HTTP thường theo giây. Hai lần thay đổi file trong cùng một giây có thể khó phân biệt bằng validator thời gian.

### 5.3. So sánh

| Đặc điểm | ETag | Last-Modified |
| --- | --- | --- |
| Dạng | Opaque entity tag | HTTP date |
| Request validator | If-None-Match | If-Modified-Since |
| Độ phân giải | Phụ thuộc cách server tạo tag | Thường theo giây |
| Với Nginx static file | Dựa trên metadata như mtime và size | Dựa trên mtime |
| Có phải hash nội dung? | Không mặc định với ETag static của Nginx | Không |
| Mục đích | So sánh phiên bản representation | So sánh thời điểm sửa đổi |

Hai validator có thể cùng xuất hiện trong response. Client có thể lưu cả hai và gửi điều kiện tương ứng ở lần truy cập sau.

## 6. Conditional GET và response 304 Not Modified

### 6.1. Lần tải đầu tiên

Client chưa có bản sao nên gửi request bình thường:

~~~http
GET /assets/app.8c31e4ab.js HTTP/1.1
Host: static.example.test
~~~

Nginx trả:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
ETag: "64f8a21c-2b70"
Last-Modified: Sun, 06 Dec 2026 09:30:00 GMT
Content-Type: application/javascript

<file body>
~~~

Client lưu body, Cache-Control và validator.

### 6.2. Cache hết freshness và gửi validator

Khi response stale, client có thể gửi:

~~~http
GET /assets/app.8c31e4ab.js HTTP/1.1
Host: static.example.test
If-None-Match: "64f8a21c-2b70"
If-Modified-Since: Sun, 06 Dec 2026 09:30:00 GMT
~~~

Nếu representation chưa thay đổi, server trả:

~~~http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=31536000, immutable
ETag: "64f8a21c-2b70"
Last-Modified: Sun, 06 Dec 2026 09:30:00 GMT
~~~

Response 304 không gửi lại body. Client giữ body đã cache và cập nhật metadata freshness theo response.

Nếu representation đã thay đổi, server trả 200 cùng body và validator mới.

### 6.3. If-None-Match được ưu tiên khi có cả hai điều kiện

Nếu request chứa cả If-None-Match và If-Modified-Since, điều kiện ETag được ưu tiên theo ngữ nghĩa HTTP. Không nên giả định hai điều kiện được xử lý như hai bộ lọc độc lập bắt buộc cùng đúng.

Với GET/HEAD, nếu validator phù hợp, server trả 304. Nếu không phù hợp, server trả representation mới.

### 6.4. if_modified_since của Nginx

~~~nginx
if_modified_since exact;
~~~

Các lựa chọn:

| Giá trị | Ý nghĩa |
| --- | --- |
| `exact` | Chỉ coi representation chưa thay đổi khi thời điểm khớp chính xác; đây là mặc định |
| `before` | Coi chưa thay đổi khi thời điểm sửa file không mới hơn thời điểm client gửi |
| `off` | Không xử lý If-Modified-Since |

Directive này điều khiển việc xử lý If-Modified-Since; nó không tắt ETag validation. Chỉ thay đổi khỏi mặc định khi có yêu cầu tương thích cụ thể và đã kiểm thử client/cache.

## 7. Chính sách cache theo loại tài nguyên

Không nên đặt một TTL chung cho mọi URL. Hãy chọn chính sách theo khả năng thay đổi và mức độ nhạy cảm.

| Loại nội dung | Chính sách gợi ý | Lý do |
| --- | --- | --- |
| HTML entry point | Cache-Control no-cache hoặc freshness ngắn | Cần nhận bản tham chiếu asset mới sau deploy |
| JS/CSS có fingerprint trong tên | public, max-age=31536000, immutable | URL đổi khi nội dung đổi |
| Ảnh/font có URL versioned | TTL dài, có thể immutable | Nội dung được định danh bằng URL |
| File tĩnh không có fingerprint | TTL ngắn hoặc no-cache để revalidate | Nội dung có thể đổi tại cùng URL |
| JSON cấu hình công khai | TTL ngắn hoặc no-cache | Cần cập nhật cấu hình tương đối nhanh |
| API cá nhân hóa | private, no-cache hoặc no-store theo yêu cầu | Tránh shared cache dùng nhầm dữ liệu |
| Dữ liệu nhạy cảm | no-store | Không muốn cache lưu response |

### 7.1. HTML nên revalidate

HTML thường chứa đường dẫn tới asset đã build:

~~~html
<script src="/assets/app.8c31e4ab.js"></script>
<link rel="stylesheet" href="/assets/site.73bd90c1.css">
~~~

Nếu trình duyệt cache HTML quá lâu, nó có thể tiếp tục tham chiếu tới asset cũ hoặc bỏ lỡ release mới. Đặt HTML thành no-cache cho phép lưu bản sao nhưng yêu cầu revalidate trước khi dùng lại.

### 7.2. Asset có fingerprint có thể cache dài

~~~text
/assets/app.8c31e4ab.js
/assets/site.73bd90c1.css
/assets/logo.4e12f0aa.svg
~~~

Build pipeline tạo fingerprint từ nội dung. Khi file thay đổi, tên URL thay đổi. Vì vậy cache một năm với immutable không giữ nhầm phiên bản mới tại cùng URL; HTML mới sẽ trỏ tới URL mới.

Đảm bảo file cũ còn tồn tại đủ lâu cho người dùng đang mở HTML phiên bản trước, tab chưa reload hoặc CDN còn cache tài liệu tham chiếu cũ.

### 7.3. Tài nguyên không có fingerprint

Nếu URL là `/images/logo.png` và nội dung có thể thay đổi tại cùng đường dẫn, không nên gắn immutable dài hạn. Có thể dùng TTL ngắn, no-cache hoặc đổi URL theo phiên bản khi thay nội dung.

## 8. Cấu hình Nginx mẫu cho static site

Ví dụ sau minh họa chính sách HTML revalidate, asset fingerprint cache dài và file không fingerprint cache ngắn:

~~~nginx
http {
    server {
        listen 443 ssl;
        server_name static.example.test;

        root /srv/www/app/current/public;

        etag on;
        if_modified_since exact;

        # HTML là entry point, cần revalidate để nhận release mới.
        location ~* \.html$ {
            expires -1;
        }

        # Regex cho file đã gắn fingerprint phải đứng trước regex tổng quát.
        location ~* \.[0-9a-f]{8,}\.(?:css|js|woff2|png|jpg|jpeg|svg)$ {
            expires off;
            add_header Cache-Control "public, max-age=31536000, immutable";
        }

        # File không fingerprint chỉ cache trong thời gian ngắn.
        location ~* \.(?:css|js|woff2|png|jpg|jpeg|svg)$ {
            expires 1h;
        }

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

Đây là ví dụ phần HTTP server; khi triển khai thực tế cần cấu hình chứng chỉ TLS và các thiết lập bảo mật phù hợp.

Các điểm cần chú ý:

1. `etag on` bật ETag cho static response; đây cũng là mặc định thông thường của Nginx.
2. `if_modified_since exact` giữ hành vi mặc định cho conditional request theo Last-Modified.
3. HTML dùng `expires -1` để sinh Expires trong quá khứ và Cache-Control no-cache.
4. File fingerprint dùng `expires off` để tránh sinh Cache-Control khác, sau đó đặt chính sách đầy đủ bằng `add_header`.
5. Regex fingerprint đặt trước regex file tĩnh tổng quát vì Nginx chọn regex location phù hợp đầu tiên theo thứ tự khai báo.
6. File tĩnh không fingerprint dùng `expires 1h`, Nginx tự sinh Expires và Cache-Control max-age=3600.
7. `try_files` kiểm tra file tồn tại và trả 404 khi không có file phù hợp.

## 9. add_header, always và quy tắc kế thừa

### 9.1. add_header

~~~nginx
location /assets/ {
    add_header Cache-Control "public, max-age=3600";
}
~~~

Theo mặc định, `add_header` chỉ thêm header cho một nhóm status code được Nginx quy định, gồm các response thành công và một số redirect như 200, 201, 204, 206, 301, 302, 303, 304, 307 và 308.

### 9.2. always

~~~nginx
location /private/ {
    add_header Cache-Control "private, no-store" always;
}
~~~

Tham số `always` yêu cầu Nginx thêm header bất kể status code. Nó hữu ích khi muốn response lỗi cũng mang chính sách cache, ví dụ không lưu response 404/500 của một vùng nội dung nhạy cảm.

Không đặt `public, max-age=31536000, immutable` với `always` cho một regex rộng có thể trả 404. Nếu cache lưu lỗi 404 một năm, file mới được deploy tại cùng URL có thể vẫn không xuất hiện với người dùng.

### 9.3. Kế thừa add_header

Theo quy tắc truyền thống, các directive `add_header` ở cấp cha chỉ được kế thừa nếu cấp hiện tại không khai báo `add_header` nào. Vì vậy, khi thêm một header ở location con, các header khai báo ở server có thể không còn được kế thừa như mong đợi.

Hãy kiểm tra tất cả header cần có tại mỗi location và kiểm tra phiên bản Nginx trước khi dùng các tính năng kế thừa mới. Không giả định một header bảo mật ở cấp server luôn xuất hiện trong mọi location nếu location con có add_header riêng.

### 9.4. Tránh nhiều nguồn cùng sinh Cache-Control

Các nguồn có thể cùng thêm header:

- expires của Nginx.
- add_header Cache-Control.
- Header Cache-Control từ upstream nếu dùng reverse proxy.
- CDN hoặc gateway phía trước.

Kiểm tra response cuối cùng để phát hiện header trùng hoặc policy xung đột. Chọn một nơi chịu trách nhiệm chính cho mỗi nhóm response.

## 10. Cache-Control không đồng nghĩa với Nginx proxy_cache

Đây là hai cơ chế khác nhau:

| Cơ chế | Tác dụng |
| --- | --- |
| Response Cache-Control / Expires | Hướng dẫn browser, CDN và shared cache cách lưu/revalidate response |
| Nginx proxy_cache | Cấu hình Nginx lưu response của upstream vào cache nội bộ |
| Nginx open_file_cache | Cache metadata/file descriptor của file mở; không phải HTTP response cache |

Thêm `Cache-Control: max-age=3600` vào static response không tự bật Nginx proxy_cache. Ngược lại, cấu hình proxy_cache không tự bảo đảm browser nhận policy phù hợp; cần thiết kế header và cache key riêng.

Với nội dung tĩnh được phục vụ trực tiếp từ disk qua static module, trình duyệt/CDN là những cache downstream chính. Nginx có thể tối ưu việc mở file/metadata bằng các cơ chế riêng, nhưng điều đó không thay thế HTTP caching semantics.

## 11. Nén nội dung và Vary

Nếu Nginx phục vụ gzip tùy theo header Accept-Encoding, cache trung gian cần phân biệt representation nén và không nén.

~~~nginx
http {
    gzip on;
    gzip_vary on;
    gzip_types text/css application/javascript application/json image/svg+xml;
}
~~~

`gzip_vary on` yêu cầu Nginx thêm `Vary: Accept-Encoding` khi gzip có hiệu lực. Cache cần xem giá trị Accept-Encoding khi chọn representation, tránh trả bản nén cho client không hỗ trợ hoặc ngược lại.

Vary không phải cache lifetime; nó mô tả request header nào ảnh hưởng representation. Khi có CDN, kiểm tra cache key và cấu hình Vary để tránh trộn các biến thể.

## 12. Kiểm tra response và conditional request

### 12.1. Kiểm tra header bằng curl

~~~bash
curl -sSI https://static.example.test/index.html
curl -sSI https://static.example.test/assets/app.8c31e4ab.js
~~~

Kiểm tra các header:

- Cache-Control
- Expires
- ETag
- Last-Modified
- Vary
- Content-Type

### 12.2. Thử If-None-Match

Lấy ETag từ response đầu tiên, rồi gửi lại chính giá trị đó:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "64f8a21c-2b70"' \
  https://static.example.test/assets/app.8c31e4ab.js
~~~

Nếu validator vẫn khớp, response dự kiến là 304. Thay ETag bằng một giá trị khác để quan sát response 200 có body.

### 12.3. Thử If-Modified-Since

Lấy giá trị Last-Modified từ response, rồi gửi:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'If-Modified-Since: Sun, 06 Dec 2026 09:30:00 GMT' \
  https://static.example.test/assets/app.8c31e4ab.js
~~~

Nếu thời điểm phù hợp theo chế độ if_modified_since, server có thể trả 304. Thay ngày bằng một mốc cũ hơn để kiểm tra response 200.

### 12.4. Dùng -I và GET có điều kiện khác nhau

curl -I gửi HEAD request, không tải response body. Đây là cách nhanh để xem header nhưng không phải lúc nào cũng tái hiện hoàn toàn hành vi GET trong ứng dụng. Khi kiểm tra conditional GET, dùng GET với -D - -o /dev/null như ví dụ để quan sát status và headers mà không lưu body.

### 12.5. Đọc 304 đúng cách

Response 304:

- Không chứa representation body.
- Cho biết bản sao đã lưu có thể được tái sử dụng.
- Có thể cập nhật metadata cache như Cache-Control, Expires, ETag hoặc Last-Modified theo response.

Một dòng 304 trong log không phải lỗi. Nếu dashboard chỉ coi 2xx là thành công, cần tính cả 304 vào nhóm kết quả cache validation hợp lệ.

## 13. Logging để chẩn đoán cache

Có thể ghi request validator và response cache headers trong HTTP access log:

~~~nginx
http {
    log_format static_cache
        '$remote_addr "$request" status=$status '
        'bytes=$body_bytes_sent request_time=$request_time '
        'if_none_match="$http_if_none_match" '
        'if_modified_since="$http_if_modified_since" '
        'cache_control="$sent_http_cache_control" '
        'expires="$sent_http_expires" '
        'etag="$sent_http_etag" '
        'last_modified="$sent_http_last_modified"';

    server {
        access_log /var/log/nginx/static-cache.log static_cache;
    }
}
~~~

Các biến `$http_*` phản ánh request headers nhận từ client; `$sent_http_*` phản ánh response headers Nginx gửi đi.

Ví dụ:

~~~text
status=304 bytes=0
if_none_match="64f8a21c-2b70"
cache_control="public, max-age=3600"
etag="64f8a21c-2b70"
~~~

Điều này cho thấy client gửi validator và Nginx trả 304. Body byte bằng 0 là điều bình thường với response này.

Không ghi toàn bộ cookie, authorization hoặc query string chứa token chỉ để điều tra cache. Chọn trường tối thiểu và bảo vệ file log.

## 14. Chẩn đoán lỗi cache thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Người dùng vẫn thấy JavaScript cũ sau deploy | HTML hoặc asset URL không đổi; TTL quá dài | Kiểm tra fingerprint, Cache-Control và HTML tham chiếu |
| HTML không cập nhật release mới | HTML bị cache fresh quá lâu | Dùng no-cache hoặc TTL ngắn cho entry point |
| Asset fingerprint bị tải lại liên tục | Header thiếu freshness hoặc CDN không cache | Kiểm tra max-age, immutable, Vary và cache key |
| Response luôn 200 dù file không đổi | Client không gửi validator hoặc validator bị loại bỏ | Kiểm tra If-None-Match, If-Modified-Since, ETag, Last-Modified |
| Response 304 nhưng ứng dụng báo lỗi | Client/cache xử lý validator hoặc body lưu trữ sai | Kiểm tra request trước đó có body, cache implementation và response headers |
| Không thấy ETag | etag off, module/response khác hoặc header bị ẩn | Kiểm tra cấu hình location, static response và upstream header |
| ETag không đổi dù file thay nội dung | Mtime và size được giữ nguyên | Kiểm tra quy trình deploy; dùng fingerprint URL |
| Cache-Control xuất hiện hai lần | expires và add_header cùng tạo header | Chọn một nguồn sinh policy hoặc kiểm tra header hợp nhất |
| Header bảo mật biến mất ở location con | Quy tắc kế thừa add_header | Khai báo lại đầy đủ header tại location hoặc kiểm tra cơ chế kế thừa theo version |
| CDN phục vụ nội dung cho sai biến thể nén | Thiếu Vary: Accept-Encoding hoặc cache key sai | Bật gzip_vary và kiểm tra CDN |
| 404 bị cache lâu | Policy dài hạn áp dụng cả lỗi | Xem status, always, cache rules và purge |
| Browser không gửi request khi reload | Cache còn fresh hoặc browser memory/disk cache | Kiểm tra DevTools và chính sách freshness |

## 15. Thực hành lab: xác minh Cache-Control và validators

### 15.1. Chuẩn bị file tĩnh

Trong thư mục web root của môi trường lab, tạo:

~~~text
public/
  index.html
  assets/
    app.8c31e4ab.js
    site.73bd90c1.css
    logo.svg
~~~

index.html tham chiếu tới hai file đã fingerprint. Các file là nội dung lab, không sử dụng dữ liệu bí mật.

### 15.2. Áp dụng cấu hình

Dùng cấu hình ở mục 8 với web root trỏ tới thư mục public. Kiểm tra:

~~~bash
nginx -t
nginx -T
~~~

Sau khi kiểm tra hợp lệ, reload Nginx theo cách triển khai của môi trường:

~~~bash
nginx -s reload
~~~

### 15.3. Quan sát chính sách theo loại file

~~~bash
curl -sSI http://127.0.0.1/index.html
curl -sSI http://127.0.0.1/assets/app.8c31e4ab.js
curl -sSI http://127.0.0.1/assets/logo.svg
~~~

Kỳ vọng:

- HTML có Cache-Control no-cache và Expires trong quá khứ.
- File fingerprint có Cache-Control public, max-age=31536000, immutable.
- File không fingerprint có max-age=3600 do expires 1h.
- Static response có ETag và Last-Modified nếu các directive tương ứng được bật và không bị location/header khác ghi đè.

### 15.4. Kiểm tra 304

1. Gọi URL asset lần đầu và lưu giá trị ETag.
2. Gửi request GET lần hai với If-None-Match bằng ETag vừa nhận.
3. Quan sát status 304 và xác nhận không có body.
4. Thay nội dung file theo cách làm thay đổi metadata; gửi lại validator cũ.
5. Quan sát response 200 và ETag/Last-Modified mới.

Nếu thay nội dung nhưng giữ nguyên mtime và size, ETag metadata của Nginx có thể không đổi. Dùng fingerprint filename hoặc cập nhật metadata đúng trong quá trình deploy để tránh cache cũ.

### 15.5. Kiểm tra add_header và status lỗi

Tạm tạo một location trả 404 và thử hai cấu hình:

~~~nginx
location = /missing-test {
    add_header Cache-Control "no-store";
    return 404;
}
~~~

Sau đó thử:

~~~nginx
location = /missing-test {
    add_header Cache-Control "no-store" always;
    return 404;
}
~~~

So sánh response header. Cấu hình thứ hai thêm header ngay cả khi status là 404. Xóa route thử nghiệm sau lab.

## 16. Bài tập tình huống và lời giải

### Bài 1 — HTML cache một năm

Một ứng dụng đặt Cache-Control public, max-age=31536000, immutable cho /index.html. Sau deploy, người dùng vẫn mở bundle cũ.

**Đáp án:** HTML là entry point tham chiếu tới asset. Cache một năm khiến client có thể dùng HTML cũ. Chuyển HTML sang no-cache hoặc freshness ngắn; chỉ cache dài asset đã fingerprint.

### Bài 2 — No-cache có lưu body không?

Response có Cache-Control no-cache, ETag và body. Trình duyệt có thể lưu response không?

**Đáp án:** có. No-cache yêu cầu revalidate trước khi tái sử dụng, không cấm lưu. No-store mới là directive yêu cầu không lưu.

### Bài 3 — ETag không đổi sau deploy

File JS thay nội dung nhưng mtime và kích thước vẫn giữ nguyên. Nginx tiếp tục gửi cùng ETag.

**Đáp án:** ETag static của Nginx dựa trên metadata file, không phải hash nội dung. Quy trình deploy cần thay đổi metadata hoặc dùng fingerprint URL tạo từ nội dung.

### Bài 4 — Vì sao response là 304?

Client gửi If-None-Match và server trả 304 không có body.

**Đáp án:** validator khớp với representation hiện tại. Client dùng body đã cache và cập nhật metadata freshness theo response; đây là kết quả revalidation thành công.

### Bài 5 — expires 1h có sinh Cache-Control không?

Một người vận hành chỉ thấy cấu hình expires 1h và nghĩ nó chỉ tạo Expires.

**Đáp án:** Nginx tạo cả Expires và Cache-Control max-age tương ứng. Không thêm Cache-Control thứ hai cùng mục đích nếu chưa kiểm tra response cuối.

### Bài 6 — If-None-Match và If-Modified-Since cùng có mặt

Client gửi cả hai validator. ETag không khớp nhưng Last-Modified có vẻ không đổi.

**Đáp án:** If-None-Match có ưu tiên. Không dùng Last-Modified để bỏ qua điều kiện ETag đã gửi.

### Bài 7 — CDN cache asset gzip sai

Client A hỗ trợ gzip, client B không hỗ trợ. CDN phục vụ nhầm representation.

**Đáp án:** kiểm tra Vary: Accept-Encoding, bật gzip_vary on và cấu hình CDN cache key để phân biệt biến thể.

### Bài 8 — Vì sao 404 cũng có Cache-Control?

Location đặt add_header Cache-Control no-store always và trả 404.

**Đáp án:** always yêu cầu thêm header với mọi status, gồm 404. Điều này có thể hữu ích để ngăn cache lỗi, nhưng cần tránh dùng always với chính sách cache dài cho tài nguyên có thể chưa tồn tại.

## 17. Checklist trước khi triển khai

### Chính sách freshness

- [ ] HTML entry point dùng no-cache hoặc TTL ngắn.
- [ ] Asset có fingerprint dùng TTL dài và immutable.
- [ ] URL không fingerprint dùng TTL phù hợp với tần suất cập nhật.
- [ ] API cá nhân hóa có private/no-cache hoặc no-store theo yêu cầu.
- [ ] Không dùng public cho response chứa dữ liệu riêng tư.

### Validator

- [ ] ETag và Last-Modified được kiểm tra trên static response.
- [ ] Hiểu ETag static của Nginx dựa trên metadata file.
- [ ] Quy trình deploy không giữ nguyên mtime/size khi nội dung thay đổi ngoài ý muốn.
- [ ] Conditional GET với If-None-Match và If-Modified-Since được thử.
- [ ] Response 304 được tính là kết quả revalidation thành công.

### Cấu hình Nginx

- [ ] Không để expires và add_header Cache-Control tạo policy trùng.
- [ ] Kiểm tra add_header inheritance ở các location.
- [ ] Dùng always có chủ đích, nhất là với 404/5xx.
- [ ] Kiểm tra Vary nếu có gzip hoặc nhiều representation.
- [ ] Xác minh header cuối cùng bằng curl/DevTools/CDN response.

### Vận hành

- [ ] Có chiến lược đổi URL hoặc purge khi cần invalidation.
- [ ] Giữ asset cũ đủ lâu cho HTML phiên bản trước.
- [ ] Log status, request validators và response cache headers ở mức cần thiết.
- [ ] Không ghi token, cookie hoặc dữ liệu nhạy cảm vào log.
- [ ] Kiểm tra chính sách trên cả browser cache và shared cache/CDN.

## 18. Kết luận

Cache-Control quyết định response có thể được lưu và dùng lại trong bao lâu; expires của Nginx giúp sinh Expires và max-age; ETag và Last-Modified cho phép client xác minh representation mà không phải tải lại body. Khi validator còn khớp, Nginx có thể trả 304 và trình duyệt tiếp tục dùng bản sao đã lưu.

Chính sách nên đi theo vòng đời tài nguyên: HTML cần revalidate để nhận release mới, asset có fingerprint có thể cache dài với immutable, còn URL không fingerprint cần TTL ngắn hơn hoặc revalidation. Khi cấu hình, tránh để expires và add_header sinh Cache-Control xung đột, kiểm tra quy tắc kế thừa header và xác minh response thực tế bằng curl.

**Cache hiệu quả cần phối hợp URL versioning, freshness, validators và quy trình deploy.** Chỉ tăng TTL mà không quản lý phiên bản tài nguyên sẽ làm người dùng giữ nội dung cũ lâu hơn.

## 19. Tài liệu tham khảo

- [Nginx — Module ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): directive expires, add_header và add_header_inherit.
- [Nginx — Module ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): etag, if_modified_since, static file handling và các biến HTTP.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, validation, Cache-Control và cache behavior.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ETag, Last-Modified, conditional request và 304 Not Modified.
- [RFC 8246 — HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246): directive immutable.
