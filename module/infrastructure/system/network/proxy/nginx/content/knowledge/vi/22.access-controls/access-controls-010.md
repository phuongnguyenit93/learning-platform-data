# Header bảo mật, CSP và trách nhiệm của chủ sở hữu ứng dụng

Nginx thường đứng ở ranh giới giữa trình duyệt và ứng dụng, nên có thể bổ sung hoặc chuyển tiếp các HTTP response header liên quan đến bảo mật. Những header này giúp trình duyệt xử lý nội dung an toàn hơn, hạn chế một số kiểu nhúng trang, kiểm soát nguồn tài nguyên được phép tải và ghi nhớ chính sách HTTPS. Tuy nhiên, cấu hình header chỉ hiệu quả khi phù hợp với cách ứng dụng hoạt động.

**Content Security Policy (CSP)** là ví dụ điển hình. Nginx có thể phát một chính sách tĩnh, nhưng chỉ chủ sở hữu ứng dụng mới hiểu đầy đủ trang cần tải script, style, ảnh, API và nội dung nhúng từ đâu; họ cũng phải quản lý nonce hoặc hash nếu ứng dụng dùng script/style inline. Vì vậy, đội nền tảng và chủ sở hữu ứng dụng cần thống nhất ai chịu trách nhiệm cho từng header, cách thử nghiệm và quy trình thay đổi.

## 1. Header bảo mật bảo vệ điều gì?

HTTP response header truyền chỉ dẫn từ máy chủ tới user agent, thường là trình duyệt. Trình duyệt có thể dùng những chỉ dẫn đó để hạn chế hành vi rủi ro hoặc lựa chọn cách xử lý nội dung.

| Header | Mục đích | Lưu ý triển khai |
|---|---|---|
| **Strict-Transport-Security** (HSTS) | Yêu cầu trình duyệt ưu tiên HTTPS cho domain trong thời hạn chính sách | Chỉ phát trên HTTPS; cân nhắc kỹ trước khi áp dụng cho mọi subdomain |
| **Content-Security-Policy** (CSP) | Giới hạn nguồn script, style, ảnh, font, kết nối, frame và các loại tài nguyên khác | Phải dựa trên tài nguyên thực tế của ứng dụng |
| **X-Content-Type-Options: nosniff** | Ngăn trình duyệt tự suy đoán MIME type trong những ngữ cảnh được quy định | Ứng dụng vẫn phải trả Content-Type chính xác |
| **Referrer-Policy** | Kiểm soát thông tin URL được gửi trong Referer khi điều hướng/tải tài nguyên | Chọn mức phù hợp với yêu cầu phân tích và quyền riêng tư |
| **Permissions-Policy** | Giới hạn việc trang sử dụng một số tính năng trình duyệt như camera, microphone hoặc geolocation | Không cấp quyền thay người dùng; cần cấu hình theo tính năng thực sự sử dụng |
| **X-Frame-Options** | Hạn chế trang được hiển thị trong frame của website khác | CSP frame-ancestors linh hoạt hơn; header này chủ yếu hỗ trợ trình duyệt cũ |

Một cấu hình khởi đầu thường có nosniff, Referrer-Policy và Permissions-Policy được chọn theo ứng dụng. CSP cần được xây dựng và kiểm thử riêng. HSTS chỉ nên bật khi HTTPS đã hoạt động ổn định trên hostname liên quan.

Các header không thay thế xác thực, phân quyền, kiểm tra đầu vào, mã hóa đầu ra, bảo vệ CSRF hay cập nhật phần mềm. Chúng là một lớp bảo vệ ở phía trình duyệt và phải kết hợp với bảo mật của ứng dụng, API, backend và hạ tầng.

## 2. Những header thường dùng

### 2.1. X-Content-Type-Options

Ví dụ:

~~~http
X-Content-Type-Options: nosniff
~~~

Header này yêu cầu trình duyệt không tự suy đoán loại nội dung trong các ngữ cảnh mà cơ chế MIME sniffing bị chặn. Điều đó giúp giảm nguy cơ một tệp được phục vụ với MIME type không phù hợp bị diễn giải theo cách ngoài dự kiến.

Chủ ứng dụng vẫn phải trả đúng Content-Type, ví dụ text/html; charset=utf-8 cho HTML, application/javascript cho JavaScript và MIME type phù hợp cho ảnh, font hoặc JSON. nosniff không sửa được response có MIME type sai; trong một số trường hợp, trình duyệt sẽ từ chối tải tài nguyên đó.

### 2.2. Referrer-Policy

Ví dụ:

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

Chính sách này thường gửi đầy đủ URL nguồn khi điều hướng cùng origin, chỉ gửi origin khi đi sang origin khác qua HTTPS và không gửi referrer khi chuyển từ HTTPS xuống HTTP. Cách chọn chính sách cần cân bằng giữa quyền riêng tư và nhu cầu đo lường.

Nếu URL chứa token, mã định danh nhạy cảm hoặc dữ liệu cá nhân trong query string, ứng dụng nên tránh đưa các giá trị đó vào URL. Referrer policy giảm lượng thông tin có thể bị chia sẻ, nhưng không phải cơ chế che giấu bí mật cho URL.

### 2.3. Permissions-Policy

Ví dụ giới hạn một số tính năng cho toàn bộ tài liệu:

~~~http
Permissions-Policy: camera=(), microphone=(), geolocation=()
~~~

Giá trị () nghĩa là không cho phép các origin sử dụng tính năng tương ứng trong phạm vi chính sách. Nếu ứng dụng cần camera, microphone hoặc geolocation, chủ sở hữu ứng dụng phải xác định chính xác origin được phép và phạm vi cần thiết. Không sao chép một chính sách cấm toàn bộ tính năng vào mọi website nếu ứng dụng cần chúng để hoạt động.

### 2.4. X-Frame-Options và frame-ancestors

Hai lựa chọn thường gặp của X-Frame-Options là:

~~~http
X-Frame-Options: DENY
~~~

hoặc:

~~~http
X-Frame-Options: SAMEORIGIN
~~~

DENY cấm hiển thị trang trong frame; SAMEORIGIN chỉ cho phép cùng origin. Với ứng dụng hiện đại, CSP frame-ancestors cung cấp khả năng kiểm soát chi tiết hơn:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

Hoặc cấm mọi website nhúng trang:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

frame-ancestors phải được gửi bằng HTTP response header; khai báo trong thẻ meta không có tác dụng. Nếu cần hỗ trợ trình duyệt cũ, có thể phát thêm X-Frame-Options với chính sách tương thích. Tránh đặt hai header với giá trị mâu thuẫn.

### 2.5. Strict-Transport-Security (HSTS)

Ví dụ chính sách một năm cho hostname hiện tại:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

Trình duyệt ghi nhớ chính sách và tự chuyển các lần truy cập HTTP tiếp theo sang HTTPS trong thời hạn max-age. HSTS chỉ được trình duyệt chấp nhận từ response HTTPS hợp lệ; thêm header này vào virtual host HTTP không tạo ra hiệu lực tương đương.

Chỉ thêm includeSubDomains khi đã xác nhận **tất cả subdomain thuộc phạm vi** đều hỗ trợ HTTPS. Một subdomain cũ chỉ phục vụ HTTP có thể bị người dùng không truy cập được sau khi trình duyệt ghi nhớ chính sách. preload là cam kết vận hành rộng hơn, không nên bật theo thói quen; cần đáp ứng điều kiện của danh sách preload và có kế hoạch duy trì HTTPS lâu dài.

HSTS không thay thế redirect HTTP sang HTTPS. Virtual host cổng 80 thường chuyển hướng:

~~~nginx
server {
    listen 80;
    server_name app.example.com;

    return 301 https://$host$request_uri;
}
~~~

Đặt HSTS trong virtual host HTTPS sau khi chứng chỉ, gia hạn và toàn bộ luồng truy cập đã ổn định.

## 3. Xây dựng Content Security Policy

CSP cho phép chủ website khai báo nguồn nào được tải hoặc thực thi trong tài liệu. Nếu chính sách chặt hơn những gì ứng dụng đang cần, trình duyệt sẽ chặn tài nguyên hợp lệ; nếu quá rộng, CSP có thể không giảm đáng kể nguy cơ.

### 3.1. Các directive quan trọng

| Directive | Kiểm soát |
|---|---|
| default-src | Nguồn mặc định cho nhiều loại tài nguyên khi directive chuyên biệt không được khai báo |
| script-src | JavaScript được phép tải hoặc thực thi |
| style-src | CSS được phép tải hoặc áp dụng |
| img-src | Nguồn ảnh |
| font-src | Nguồn font |
| connect-src | Các đích mà script có thể kết nối, như fetch, XHR, WebSocket và EventSource |
| media-src | Nguồn audio/video |
| frame-src | Nguồn nội dung được nhúng bên trong frame |
| frame-ancestors | Website nào được phép nhúng trang hiện tại |
| object-src | Nguồn cho plugin/object; thường đặt none |
| base-uri | URL cơ sở hợp lệ cho thẻ base |
| form-action | Đích mà biểu mẫu được phép gửi dữ liệu |
| upgrade-insecure-requests | Yêu cầu trình duyệt nâng các URL tài nguyên không an toàn lên HTTPS trong những trường hợp được hỗ trợ |

Một chính sách khởi đầu cho ứng dụng chỉ tải tài nguyên cùng origin có thể là:

~~~http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'
~~~

Đây là **ví dụ để bắt đầu kiểm kê**, không phải chính sách có thể áp dụng nguyên xi cho mọi ứng dụng. Nếu ứng dụng tải ảnh từ CDN, gọi API ở origin khác, dùng WebSocket, nhúng bản đồ hoặc dùng nhà cung cấp thanh toán, chủ sở hữu ứng dụng phải bổ sung đúng nguồn vào directive tương ứng. Chỉ thêm origin cần thiết, tránh dùng wildcard rộng như *.

Các giá trị nguồn có ý nghĩa đặc biệt:

- **'self'**: cùng origin với tài liệu.
- **'none'**: không cho phép nguồn nào trong directive đó.
- **'unsafe-inline'**: cho phép inline script hoặc style tương ứng; làm suy yếu lợi ích của CSP và nên tránh nếu có thể.
- **'unsafe-eval'**: cho phép các cơ chế thực thi chuỗi mã như eval; không bật nếu ứng dụng không có yêu cầu đã được đánh giá.
- **data:**: cho phép tài nguyên dùng data URL ở directive được khai báo; chỉ thêm nếu thật sự cần.

Không dùng default-src 'self' như bằng chứng rằng mọi tài nguyên đều an toàn. Cần rà soát từng directive, vì chính sách có thể kế thừa mặc định ở một số loại tài nguyên nhưng không thay thế được mọi directive chuyên biệt.

### 3.2. Nonce và hash phải gắn với nội dung do ứng dụng tạo

Một số ứng dụng có script inline hoặc style inline. Cách làm an toàn hơn là chuyển mã sang file cùng origin hoặc dùng nonce/hash phù hợp.

- **Nonce:** giá trị ngẫu nhiên khó đoán được tạo riêng cho mỗi response HTML. Ứng dụng chèn cùng nonce vào thẻ script/style được tin cậy và vào CSP header của response đó.
- **Hash:** CSP chứa hash của chính xác nội dung inline được phép. Khi nội dung thay đổi, hash phải được tính lại và cập nhật.

Ví dụ về hình thức directive nonce:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<RANDOM_PER_RESPONSE>'
~~~

NONCE_NGAU_NHIEN_THEO_RESPONSE chỉ là chỗ giữ chỗ minh họa. Mỗi response cần giá trị nonce ngẫu nhiên, đủ mạnh và khớp chính xác giữa header với HTML. Không dùng một nonce cố định trong file cấu hình Nginx, không dùng timestamp hoặc request ID dễ đoán làm nonce. Nginx reverse proxy thông thường không có đủ ngữ cảnh để tự biết script nào trong HTML là đáng tin cậy; ứng dụng chịu trách nhiệm sinh nonce, gắn nonce vào markup và phát CSP tương ứng.

Hash cũng cần được đồng bộ giữa nội dung HTML và header. Đội nền tảng có thể hỗ trợ chuyển tiếp hoặc quan sát header, nhưng chủ sở hữu ứng dụng phải quản lý nội dung được cho phép.

### 3.3. Phân biệt CSP với CORS và kiểm soát truy cập

Các cơ chế này giải quyết những câu hỏi khác nhau:

- **CSP:** tài liệu được phép tải tài nguyên hoặc kết nối tới những nguồn nào.
- **CORS:** trình duyệt có cho phép JavaScript ở origin này đọc response từ origin khác hay không.
- **Xác thực/phân quyền:** người gọi là ai và họ có quyền thực hiện hành động hay đọc dữ liệu hay không.
- **Nginx allow/deny hoặc authentication:** request nào được phép đi qua lớp proxy theo IP hoặc cơ chế xác thực được cấu hình.

Ví dụ, thêm một API origin vào connect-src chỉ cho phép trang thử kết nối tới origin đó theo CSP; điều này không cấp quyền đọc dữ liệu của API. API vẫn phải thực hiện xác thực, phân quyền và CORS đúng cách.

CSP cũng không thay thế việc mã hóa đầu ra, kiểm tra và làm sạch dữ liệu, quản lý dependency hay phòng chống XSS trong code. Nếu ứng dụng có lỗ hổng chèn mã, CSP có thể giảm một phần khả năng khai thác nhưng không sửa được nguyên nhân.

## 4. Phân chia trách nhiệm giữa Nginx và chủ sở hữu ứng dụng

Cấu hình header thường đi qua nhiều lớp: ứng dụng, framework, reverse proxy, ingress hoặc CDN. Nếu không xác định chủ sở hữu, cùng một header có thể bị thêm hai lần, ghi đè hoặc mâu thuẫn.

| Công việc | Đội nền tảng/Nginx | Chủ sở hữu ứng dụng |
|---|---|---|
| Header mặc định dùng chung như nosniff | Đề xuất, triển khai và duy trì ở lớp proxy nếu được thống nhất | Xác nhận tương thích với response của ứng dụng |
| HSTS và chuyển hướng HTTPS | Quản lý virtual host, TLS, redirect và phạm vi domain | Xác nhận domain, subdomain và luồng tích hợp |
| CSP | Có thể chuyển tiếp, phát chính sách tĩnh đã được ứng dụng phê duyệt hoặc cung cấp môi trường thử | Kiểm kê nguồn tài nguyên, định nghĩa directive, nonce/hash, endpoint báo cáo và xử lý vi phạm |
| Referrer/Permissions Policy | Cung cấp cấu hình nền theo tiêu chuẩn chung | Xác định yêu cầu nghiệp vụ và tính năng trình duyệt cần dùng |
| Kiểm thử sau thay đổi | Kiểm tra response qua proxy, status code và log vận hành | Kiểm thử luồng giao diện, tích hợp bên thứ ba và lỗi trên trình duyệt |
| Duyệt ngoại lệ | Đánh giá ảnh hưởng ở lớp hạ tầng | Giải thích nhu cầu và chịu trách nhiệm về ngoại lệ nội dung |

Nguyên tắc thực tế là **mỗi header có một nguồn sự thật được xác định rõ**. Ví dụ, nếu ứng dụng sinh CSP động theo nonce, Nginx phải chuyển tiếp header đó và không phát thêm một CSP tĩnh mâu thuẫn. Nếu tổ chức chọn Nginx quản lý một số header tĩnh, ứng dụng cần biết chính sách đó để không phát bản trùng lặp.

Trước khi thay đổi, nên thống nhất:

1. Header nào do ứng dụng phát, header nào do proxy phát.
2. CSP đang ở chế độ enforce hay report-only.
3. Nguồn bên thứ ba nào được phép và ai phê duyệt nguồn mới.
4. Ai nhận và xử lý báo cáo vi phạm CSP.
5. Cách kiểm thử, thời điểm triển khai và cách rollback nếu giao diện bị chặn tài nguyên.

## 5. Cấu hình header tại Nginx

### 5.1. Ví dụ chính sách tĩnh ở virtual host HTTPS

Giả sử ứng dụng tại app.example.com chỉ tải script, style, ảnh và API từ cùng origin; không có script inline hay nội dung nhúng từ website khác. Có thể tạo file snippet:

**/etc/nginx/snippets/security-headers.conf**

~~~nginx
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
add_header X-Frame-Options "DENY" always;

add_header Content-Security-Policy "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'" always;

add_header Strict-Transport-Security "max-age=31536000" always;
~~~

Sau đó đưa snippet vào virtual host HTTPS:

~~~nginx
upstream app_backend {
    server 127.0.0.1:3000;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/letsencrypt/live/app.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/app.example.com/privkey.pem;

    include /etc/nginx/snippets/security-headers.conf;

    location / {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Các đường dẫn chứng chỉ và backend trong ví dụ chỉ là giá trị minh họa, cần thay bằng cấu hình của môi trường. Chỉ dùng chính sách CSP tĩnh này khi chủ ứng dụng xác nhận các nguồn tài nguyên phù hợp. Nếu ứng dụng có CSP động, bỏ dòng CSP tĩnh khỏi snippet và để Nginx chuyển tiếp chính sách do ứng dụng phát.

HSTS trong ví dụ áp dụng cho hostname hiện tại. Chỉ thêm includeSubDomains sau khi đã kiểm kê và bảo đảm toàn bộ subdomain đều hoạt động qua HTTPS. Nếu chưa sẵn sàng cam kết một năm, bắt đầu bằng max-age ngắn hơn trong giai đoạn triển khai và tăng dần sau khi xác nhận.

### 5.2. Chú ý về add_header và kế thừa trong location

Nginx chỉ kế thừa các add_header từ cấp cha khi cấp hiện tại **không khai báo bất kỳ add_header nào**. Vì vậy, nếu virtual host đặt nhiều header nhưng một location con tự khai báo add_header Cache-Control ..., các header ở cấp server có thể không còn được kế thừa trong location đó.

Ví dụ dễ gây thiếu header:

~~~nginx
server {
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    location /assets/ {
        add_header Cache-Control "public, max-age=3600";
    }
}
~~~

Trong location /assets/, việc khai báo Cache-Control có thể làm các add_header ở server không được kế thừa. Nếu location cần bộ header đó, include lại snippet trong location:

~~~nginx
location /assets/ {
    include /etc/nginx/snippets/security-headers.conf;
    add_header Cache-Control "public, max-age=3600";
}
~~~

Lưu ý: add_header được khai báo trực tiếp trong cùng một cấp vẫn áp dụng theo quy tắc của Nginx. Hãy kiểm tra tất cả location có header riêng, đặc biệt location phục vụ static file, trang lỗi hoặc endpoint đặc biệt.

Tham số always yêu cầu Nginx thêm header cho các response status code bất kể nhóm status mặc định của add_header. Nó hữu ích để header vẫn xuất hiện trên response lỗi do Nginx tạo. Tuy vậy, cần kiểm thử cả lỗi do upstream trả về và lỗi do proxy tự tạo.

### 5.3. Tránh phát trùng header từ upstream

Nếu backend đã phát X-Content-Type-Options, Referrer-Policy hoặc CSP, việc Nginx thêm một header cùng tên có thể khiến response có giá trị trùng hoặc chính sách kết hợp ngoài dự kiến. Trước hết hãy chọn một nơi làm chủ sở hữu cho header đó.

Nếu Nginx được xác định là nơi phát một header tĩnh, có thể chủ động ẩn header tương ứng từ upstream trong location proxy:

~~~nginx
location / {
    proxy_hide_header X-Content-Type-Options;
    proxy_hide_header Referrer-Policy;

    proxy_pass http://app_backend;
}
~~~

Chỉ ẩn đúng header mà Nginx sẽ thay thế. Không ẩn CSP do ứng dụng tạo theo nonce/hash hoặc theo nội dung trang. Không dùng proxy_hide_header như cách sửa nhanh khi chưa biết backend đang phát chính sách gì.

Nếu ứng dụng sở hữu CSP, để Nginx chuyển tiếp CSP từ upstream và không khai báo một CSP khác tại proxy. Điều này đặc biệt quan trọng với nonce: header và HTML phải khớp trong cùng response.

### 5.4. Thử nghiệm CSP ở chế độ Report-Only

Trước khi áp dụng CSP cưỡng chế, có thể phát Content-Security-Policy-Report-Only để trình duyệt ghi nhận vi phạm mà chưa chặn tài nguyên. Ví dụ chính sách thử:

~~~nginx
add_header Content-Security-Policy-Report-Only "default-src 'self'; object-src 'none'; base-uri 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'" always;
~~~

Trong thực tế, cần cấu hình cơ chế báo cáo phù hợp với trình duyệt và hệ thống của tổ chức, chẳng hạn report-to cùng Reporting-Endpoints, hoặc report-uri cho các trình duyệt còn hỗ trợ cơ chế cũ. Endpoint báo cáo phải được chủ ứng dụng vận hành, chấp nhận đúng định dạng, có giới hạn lưu lượng và tránh lưu dữ liệu nhạy cảm không cần thiết.

Report-Only không chặn tài nguyên. Đội ứng dụng cần duyệt các vi phạm trong Console và báo cáo, phân loại nguồn hợp lệ, nguồn không mong muốn và lỗi do chính sách quá chặt. Sau khi xử lý các phụ thuộc và kiểm thử đầy đủ, mới chuyển sang Content-Security-Policy để thực thi.

Không nên giữ song song một CSP enforce cũ và một CSP report-only mới mà không hiểu tác động: chính sách enforce hiện tại vẫn tiếp tục chặn tài nguyên, còn report-only chỉ bổ sung quan sát.

## 6. Kiểm tra header sau khi triển khai

### 6.1. Kiểm tra cú pháp và reload

Sau khi sửa cấu hình:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

nginx -t kiểm tra cú pháp và khả năng nạp cấu hình. Reload chỉ nên thực hiện sau khi kiểm tra thành công. Sau đó kiểm tra response qua hostname thật để xác nhận request đang đi qua đúng virtual host và proxy.

### 6.2. Đọc response header

Dùng GET và bỏ phần body để quan sát header:

~~~bash
curl -sS -D - -o /dev/null https://app.example.com/
~~~

Kiểm tra thêm một URL không tồn tại để xem header trên response 404:

~~~bash
curl -sS -D - -o /dev/null https://app.example.com/this-path-should-not-exist
~~~

Có thể kiểm tra redirect HTTP:

~~~bash
curl -sS -D - -o /dev/null http://app.example.com/
~~~

Response HTTP nên chuyển sang HTTPS theo thiết kế. HSTS cần được kiểm tra trên response HTTPS; trình duyệt không ghi nhớ HSTS từ một response HTTP thông thường.

Đừng chỉ kiểm tra trang chủ. Hãy kiểm tra cả HTML, static assets, API, trang lỗi, redirect và những location có khai báo add_header riêng. Xác nhận header xuất hiện đúng một lần và không có giá trị mâu thuẫn.

### 6.3. Kiểm tra trong trình duyệt

Mở Developer Tools:

- **Network:** chọn document HTML và xem Response Headers; kiểm tra status code, CSP, HSTS và các header khác.
- **Console:** tìm thông báo CSP violation, tài nguyên bị chặn, mixed content hoặc lỗi tích hợp.
- **Application/Security:** kiểm tra trạng thái kết nối HTTPS và chính sách bảo mật mà trình duyệt ghi nhận, tùy trình duyệt.

Một request có status 200 không có nghĩa CSP hoạt động đúng. Trang có thể tải thành công nhưng một số script, font, API hoặc iframe bị chặn; cần kiểm thử các luồng nghiệp vụ thực tế.

## 7. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
|---|---|---|
| Header xuất hiện hai lần | Cả ứng dụng và Nginx cùng phát | Chọn một chủ sở hữu; chỉ dùng proxy_hide_header khi proxy thực sự thay thế header upstream |
| Header có ở trang chủ nhưng thiếu ở một location | Location khai báo add_header riêng nên không kế thừa cấp cha | Include lại snippet hoặc tổ chức cấu hình header nhất quán tại location đó |
| Header thiếu trên 404/500 | Không dùng always, hoặc response được xử lý ở location khác | Kiểm tra status và location; dùng always khi phù hợp |
| Script/font/API bị chặn | CSP chưa cho phép origin hoặc directive cần thiết | Đọc CSP violation, xác minh nguồn hợp lệ rồi sửa đúng directive |
| CSP nonce không khớp | Nonce ở header khác nonce trong HTML, hoặc bị cache/tái sử dụng sai | Để ứng dụng sinh nonce riêng cho mỗi response; kiểm tra cache và quá trình render |
| HSTS làm subdomain không truy cập được | Bật includeSubDomains khi một số subdomain chưa hỗ trợ HTTPS | Kiểm kê domain trước khi bật; có kế hoạch khôi phục và chờ chính sách trình duyệt hết hạn |
| Trang không thể được nhúng | frame-ancestors 'none' hoặc X-Frame-Options: DENY không phù hợp nhu cầu | Xác minh origin nhúng được phép và cập nhật chính sách theo yêu cầu đã duyệt |
| CSP Report-Only không có báo cáo | Chưa khai báo endpoint báo cáo, endpoint sai hoặc trình duyệt không hỗ trợ cấu hình đó | Kiểm tra report-to/Reporting-Endpoints hoặc cơ chế tương thích, xác nhận endpoint nhận request |

Một số lỗi chỉ xuất hiện ở trình duyệt hoặc luồng tích hợp cụ thể. Không nên nới CSP bằng wildcard, unsafe-inline hoặc unsafe-eval ngay khi thấy lỗi. Trước tiên hãy xác định tài nguyên, nguồn gốc và lý do ứng dụng cần tài nguyên đó.

## 8. Bài thực hành: triển khai CSP theo từng giai đoạn

**Tình huống:** Một ứng dụng web chạy sau Nginx. Trang dùng JavaScript cùng origin, tải ảnh từ một CDN, gọi API ở api.example.com và chưa rõ có script inline từ một thư viện cũ hay không.

**Thực hiện:**

1. Chủ sở hữu ứng dụng lập danh sách tài nguyên cần thiết: script, style, ảnh, font, API, WebSocket, iframe và các dịch vụ bên thứ ba.
2. Xác định origin chính xác cho từng nhóm. Ví dụ, ảnh CDN thuộc img.example-cdn.com; API thuộc https://api.example.com. Không cho phép toàn bộ domain nếu chỉ cần một host.
3. Soạn CSP dự kiến với default-src 'self', object-src 'none', base-uri 'self', sau đó khai báo các directive chuyên biệt. Ví dụ thêm img-src 'self' https://img.example-cdn.com và connect-src 'self' https://api.example.com.
4. Phát Content-Security-Policy-Report-Only và cấu hình endpoint báo cáo. Dùng trình duyệt kiểm tra tất cả luồng nghiệp vụ quan trọng, không chỉ trang đăng nhập.
5. Phân loại từng vi phạm. Nếu script inline là cần thiết, ưu tiên chuyển ra file hoặc triển khai nonce/hash do ứng dụng quản lý. Nếu nguồn lạ không cần thiết, điều tra và loại bỏ thay vì đưa vào allowlist.
6. Chủ sở hữu ứng dụng duyệt chính sách cuối cùng. Đội nền tảng xác nhận Nginx chuyển tiếp đúng header, không tạo CSP trùng lặp và header vẫn xuất hiện ở các status/location cần thiết.
7. Chuyển sang Content-Security-Policy để enforce trong một đợt triển khai có theo dõi. Nếu phát sinh lỗi nghiệp vụ, rollback chính sách theo quy trình đã thống nhất và phân tích vi phạm trước lần thử tiếp theo.

**Tiêu chí hoàn thành:**

- Header bảo mật xuất hiện đúng trên response HTTPS dự kiến.
- Không có header trùng hoặc CSP mâu thuẫn.
- Tài nguyên hợp lệ của các luồng quan trọng được tải thành công.
- Vi phạm CSP đã được phân loại và có người chịu trách nhiệm xử lý.
- HSTS chỉ áp dụng trên phạm vi domain đã xác nhận sẵn sàng HTTPS.
- Ứng dụng vẫn thực hiện xác thực, phân quyền và kiểm tra đầu vào độc lập với các header.

## 9. Câu hỏi tự kiểm tra

1. Vì sao X-Content-Type-Options: nosniff không thể thay thế việc ứng dụng trả Content-Type chính xác?
2. Khi nào có thể bật includeSubDomains trong HSTS và rủi ro của việc bật quá sớm là gì?
3. frame-ancestors khác frame-src như thế nào?
4. Vì sao Nginx không nên tự đặt một nonce cố định cho CSP?
5. Nếu một location khai báo add_header Cache-Control, điều gì có thể xảy ra với header được khai báo ở cấp server?
6. CSP, CORS và xác thực/phân quyền giải quyết những vấn đề khác nhau nào?
7. Vì sao cần thử CSP ở chế độ Report-Only trước khi enforce?

Header bảo mật chỉ phát huy tác dụng khi chính sách phản ánh đúng ứng dụng và được kiểm tra trên response thực tế. Nginx có thể quản lý những header dùng chung, HTTPS và việc chuyển tiếp response; chủ sở hữu ứng dụng phải xác định tài nguyên hợp lệ, xây dựng CSP, quản lý nonce/hash và xử lý vi phạm. Sự phân công rõ ràng giúp tránh chính sách trùng lặp, giảm nguy cơ làm hỏng giao diện và giữ cho lớp proxy nhất quán với bảo mật của ứng dụng.
