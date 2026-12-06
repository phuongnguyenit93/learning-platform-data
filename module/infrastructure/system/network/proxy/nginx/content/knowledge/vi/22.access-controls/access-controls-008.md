# Giới hạn phương thức HTTP và kiểm tra hành vi của ứng dụng

Một API hoặc web server thường chỉ cần một tập phương thức HTTP nhất định cho mỗi route. Trang đọc dữ liệu có thể chỉ chấp nhận GET và HEAD; endpoint tạo tài nguyên cần POST; endpoint cập nhật có thể dùng PUT hoặc PATCH; endpoint xóa dùng DELETE. Nếu server nhận những phương thức không thuộc hợp đồng của ứng dụng, bề mặt tấn công và nguy cơ thay đổi dữ liệu ngoài ý muốn sẽ tăng lên.

Nginx có thể giới hạn phương thức ở lớp reverse proxy bằng `limit_except`, hoặc kiểm tra `$request_method` để trả mã trạng thái phù hợp. Nhưng giới hạn phương thức chỉ là một lớp kiểm soát. Backend vẫn phải xác thực người dùng, kiểm tra quyền trên từng tài nguyên, chống CSRF với cookie session và xác nhận nghiệp vụ. Một request dùng POST không tự động hợp lệ chỉ vì POST nằm trong allowlist.

Bài học thuộc chương **Kiểm soát truy cập** của module **NETWORK_PROXY_NGINX**. Bạn sẽ thiết kế allowlist phương thức theo route, hiểu quan hệ GET/HEAD, xử lý OPTIONS và CORS preflight, phân biệt 403 với 405, kiểm soát method override và kiểm thử hành vi thực tế giữa Nginx với backend.

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của các phương thức HTTP phổ biến và chọn phương thức phù hợp theo route.
- Dùng `limit_except` để giới hạn phương thức tại một location.
- Hiểu vì sao cho phép GET cũng cho phép HEAD trong Nginx.
- Phân biệt request bị từ chối bởi access policy (403) với phương thức không được tài nguyên hỗ trợ (405).
- Xử lý OPTIONS/CORS preflight mà vẫn bảo vệ request thực tế.
- Nhận diện rủi ro từ `X-HTTP-Method-Override` và các header tương tự.
- Kết hợp method allowlist với authentication, authorization, CSRF và kiểm tra nghiệp vụ.
- Xây dựng test matrix cho phương thức hợp lệ, không hợp lệ và hành vi của backend.

## 1. Phương thức HTTP và hợp đồng của ứng dụng

### 1.1. Phương thức mô tả hành động của request

HTTP method cho biết client muốn thực hiện loại hành động nào trên target resource. Một số phương thức thường gặp:

| Method | Ý nghĩa phổ biến | Ví dụ sử dụng |
|---|---|---|
| GET | Đọc representation của resource | Lấy danh sách sản phẩm |
| HEAD | Như GET nhưng không trả response body | Kiểm tra header hoặc metadata |
| POST | Gửi dữ liệu để xử lý hoặc tạo hành động | Tạo đơn hàng |
| PUT | Tạo hoặc thay thế representation tại URI đích | Thay toàn bộ cấu hình |
| PATCH | Cập nhật một phần resource | Đổi trạng thái một trường |
| DELETE | Yêu cầu xóa resource | Xóa một bản ghi |
| OPTIONS | Hỏi khả năng giao tiếp/phương thức được hỗ trợ; cũng dùng cho CORS preflight | Browser kiểm tra trước request cross-origin |
| TRACE | Chẩn đoán vòng lặp request | Thường không cần mở cho API công khai |
| CONNECT | Thiết lập tunnel tới đích | Thường chỉ dùng ở proxy forward chuyên biệt |

Các phương thức mở rộng như WebDAV có thể gồm PROPFIND, PROPPATCH, MKCOL, COPY, MOVE, LOCK và UNLOCK. Chỉ cho phép chúng nếu ứng dụng thực sự cung cấp chức năng tương ứng.

### 1.2. Safe và idempotent

Hai khái niệm quan trọng khi thiết kế API:

- **Safe method:** theo semantics HTTP, client không yêu cầu thay đổi trạng thái ứng dụng. GET, HEAD và OPTIONS là các phương thức safe.
- **Idempotent method:** thực hiện cùng request nhiều lần có hiệu ứng dự kiến tương đương một lần. GET, HEAD, PUT và DELETE được định nghĩa là idempotent; POST thường không idempotent.

Idempotent không có nghĩa response phải giống hệt nhau hoặc thao tác không có log/audit. Nó mô tả hiệu ứng dự kiến trên trạng thái của resource.

Không triển khai hành động thay đổi dữ liệu bằng GET. Ví dụ, `/delete?id=42` không nên xóa bản ghi chỉ vì request là GET. Browser, crawler, prefetcher hoặc cache có thể gửi GET tự động; hành động ghi phải dùng method và kiểm soát phù hợp.

### 1.3. Method allowlist phụ thuộc route

Không có một allowlist duy nhất phù hợp với mọi endpoint. Ví dụ:

| Route | Phương thức dự kiến | Ghi chú |
|---|---|---|
| `/healthz` | GET, HEAD | Health check chỉ đọc trạng thái |
| `/public/catalog/` | GET, HEAD, OPTIONS | Nội dung công khai |
| `/api/products/` | GET, HEAD, POST, OPTIONS | Đọc và tạo sản phẩm |
| `/api/products/42` | GET, HEAD, PUT, PATCH, DELETE, OPTIONS | Đọc/cập nhật/xóa một sản phẩm |
| `/auth/login` | POST, OPTIONS | Gửi thông tin đăng nhập |
| `/admin/` | Theo nghiệp vụ | Cần authentication và authorization bổ sung |

Bảng chỉ là ví dụ. Hợp đồng thực tế phải xuất phát từ API và backend. Nếu một endpoint không hỗ trợ PUT, đừng thêm PUT chỉ vì một location rộng đang cho phép nó.

## 2. Giới hạn phương thức bằng limit_except

### 2.1. Cú pháp và cách hoạt động

`limit_except` chỉ dùng trong `location`. Cấu trúc:

~~~nginx
location /api/ {
    limit_except GET POST {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

Directive này áp dụng các quy tắc bên trong block cho những method **không được liệt kê** sau `limit_except`. Trong ví dụ, GET và POST được phép đi tiếp; những method khác bị `deny all` từ chối tại access phase.

Điểm cần nhớ: `limit_except GET POST` không phải directive tự trả 405. Kết hợp với `deny all`, request không nằm trong danh sách thường nhận HTTP 403 Forbidden. Đây là kết quả của access control ở Nginx.

### 2.2. GET tự bao gồm HEAD

Theo hành vi của Nginx, khi GET được liệt kê trong `limit_except`, HEAD cũng được cho phép. Ví dụ:

~~~nginx
location /public/ {
    limit_except GET {
        deny all;
    }

    proxy_pass http://public_backend;
}
~~~

Location này cho phép GET và HEAD; các method khác bị từ chối. Không cần thêm HEAD vào danh sách để Nginx cho phép HEAD, dù có thể ghi rõ trong tài liệu API để người vận hành dễ đọc.

Nếu cần trả HEAD từ upstream, backend phải xử lý đúng semantics HEAD. Nginx có thể chuyển tiếp request; không được giả định backend sẽ tạo response header đúng chỉ vì method đã qua allowlist.

### 2.3. Cho phép tập method cụ thể

Ví dụ API đọc và tạo dữ liệu:

~~~nginx
location ^~ /api/ {
    limit_except GET POST {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

Ví dụ endpoint chỉ đọc:

~~~nginx
location ^~ /reports/ {
    limit_except GET {
        deny all;
    }

    proxy_pass http://report_backend;
}
~~~

Ví dụ API cập nhật có cả PUT, PATCH và DELETE:

~~~nginx
location ^~ /api/items/ {
    limit_except GET POST PUT PATCH DELETE OPTIONS {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

Với GET được liệt kê, HEAD cũng được phép. OPTIONS được liệt kê nếu endpoint cần xử lý preflight hoặc cung cấp khả năng giao tiếp. Không thêm method vào danh sách khi backend không hỗ trợ.

### 2.4. Kết hợp giới hạn method với IP allow/deny

`limit_except` có thể áp dụng access rule cho những method ngoài danh sách. Ví dụ: GET công khai, nhưng chỉ mạng nội bộ mới được gọi các method ghi:

~~~nginx
location ^~ /admin-api/ {
    limit_except GET {
        allow 10.20.0.0/16;
        allow 192.0.2.40;
        deny all;
    }

    proxy_pass http://admin_backend;
}
~~~

Trong ví dụ:
- GET và HEAD không bị giới hạn bởi các rule bên trong `limit_except`.
- Các method khác chỉ được phép từ các địa chỉ được liệt kê.
- Địa chỉ không khớp bị từ chối.

IP allowlist không thay thế authentication. Nếu ứng dụng quản trị có người dùng và vai trò, backend vẫn phải kiểm tra danh tính, quyền và quyền sở hữu tài nguyên.

### 2.5. Phạm vi location quyết định chính sách

Method policy được gắn với location xử lý request. Nếu cùng API có nhiều location exact, prefix hoặc regex, một request có thể rơi vào location không có allowlist mà người cấu hình dự định.

Ví dụ, giới hạn ở `location /api/` nhưng lại có `location ~ \.php$` hoặc một location exact riêng có thể khiến một số URL được xử lý theo chính sách khác. Dùng `nginx -T` để xem cấu hình sau include và kiểm tra location thực sự được chọn cho từng URL.

Ưu tiên tổ chức API theo prefix rõ ràng, dùng `^~` khi cần bảo vệ prefix khỏi regex location, và không tạo location chồng lấn mà thiếu test.

### 2.6. Method token có phân biệt chữ hoa và chữ thường

Tên method HTTP là token phân biệt chữ hoa/chữ thường theo semantics giao thức. Dùng dạng chuẩn viết hoa như GET, POST, PATCH và DELETE trong client, backend và Nginx. Không giả định `get` hoặc `post` là cùng method với GET/POST; request có token khác chuẩn cần được kiểm thử và xử lý theo allowlist thực tế.

## 3. Phân biệt 403, 405 và 501

Ba status code này thể hiện các nguyên nhân khác nhau: policy từ chối, resource không hỗ trợ method, hoặc server không triển khai method.

| Status | Ý nghĩa | Nơi thường quyết định |
|---|---|---|
| 403 Forbidden | Server hiểu request nhưng policy không cho phép thực hiện | Nginx access rule, WAF hoặc authorization layer |
| 405 Method Not Allowed | Resource không hỗ trợ method được dùng | Router/backend của ứng dụng |
| 501 Not Implemented | Server không hỗ trợ hoặc không nhận diện chức năng method cần thiết | HTTP server hoặc tầng xử lý giao thức |

`limit_except` kết hợp `deny all` thường trả 403. Đây là lựa chọn phù hợp khi Nginx đang thực hiện access policy, chẳng hạn chặn mọi method ngoài GET/POST.

Nếu muốn diễn đạt rằng một resource không hỗ trợ method, để router/backend trả 405 và gửi header `Allow` liệt kê những method được resource hỗ trợ. Theo semantics HTTP, response 405 phải có `Allow`. Ví dụ:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, POST, OPTIONS
Content-Type: application/json
~~~

Không đổi mọi 403 thành 405 bằng một `error_page` toàn cục. Một 403 có thể đến từ IP policy, authentication hoặc quyền truy cập; chuyển nó thành 405 sẽ làm sai ý nghĩa và che nguyên nhân.

### 3.1. Khi nào dùng kiểm tra method tường minh?

Nếu gateway phải tự trả 405 thay vì 403, có thể tạo map trong context `http`:

~~~nginx
http {
    map $request_method $api_method_rejected {
        default 1;
        GET     0;
        HEAD    0;
        POST    0;
        OPTIONS 0;
    }
}
~~~

Trong location, chỉ dùng `if` để return:

~~~nginx
location ^~ /api/read-write/ {
    if ($api_method_rejected) {
        add_header Allow "GET, HEAD, POST, OPTIONS" always;
        return 405;
    }

    proxy_pass http://api_backend;
}
~~~

Nếu gateway tự phát 405, phải bổ sung header `Allow` phù hợp cho chính response 405 và kiểm thử header ở cấu hình đang chạy. Một cách khác là để backend trả 405 cùng `Allow`, đặc biệt khi danh sách method phụ thuộc từng resource.

## 4. OPTIONS và CORS preflight

### 4.1. OPTIONS không chỉ là một method phụ

Browser thường gửi CORS preflight trước một request cross-origin khi request dùng method hoặc header không thuộc nhóm đơn giản. Preflight là request OPTIONS có các header như:

~~~http
OPTIONS /api/items/42 HTTP/1.1
Origin: https://console.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

Server trả lời bằng các header CORS, ví dụ:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://console.example.test
Access-Control-Allow-Methods: GET, HEAD, POST, PATCH, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
~~~

Nếu `limit_except` chặn OPTIONS, preflight có thể nhận 403 và browser sẽ không gửi request PATCH tiếp theo. Vì vậy, khi API dùng CORS, phải quyết định OPTIONS được xử lý bởi backend hay Nginx.

### 4.2. Chuyển OPTIONS tới backend

Cách đơn giản là cho phép OPTIONS trong allowlist và để backend xử lý CORS:

~~~nginx
location ^~ /api/ {
    limit_except GET POST OPTIONS {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

Với GET được liệt kê, HEAD cũng được cho phép. Nếu API thực sự hỗ trợ PUT, PATCH hoặc DELETE, thêm đúng những method đó vào allowlist và cấu hình Access-Control-Allow-Methods ở backend tương ứng.

OPTIONS được phép ở Nginx không tự động cho phép PUT hoặc PATCH. Preflight chỉ là bước browser hỏi; request thực tế vẫn phải vượt qua method policy của Nginx và authorization của backend.

### 4.3. Trả lời preflight tại Nginx

Có thể xử lý OPTIONS ở edge nếu danh sách origin, method và header được kiểm soát rõ ràng:

~~~nginx
location ^~ /api/ {
    add_header Access-Control-Allow-Origin "https://console.example.test" always;
    add_header Access-Control-Allow-Methods "GET, HEAD, POST, OPTIONS" always;
    add_header Access-Control-Allow-Headers "Authorization, Content-Type" always;
    add_header Access-Control-Allow-Credentials "true" always;
    add_header Access-Control-Max-Age 600 always;
    add_header Vary "Origin" always;

    # Preflight được trả tại Nginx; request thực tế vẫn qua limit_except.
    if ($request_method = OPTIONS) {
        return 204;
    }

    limit_except GET POST {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

Trong ví dụ này, preflight được trả trước access phase, còn các request khác tiếp tục chịu `limit_except`. CORS allow methods chỉ liệt kê GET, HEAD, POST và OPTIONS vì đó là các method thực tế được cho phép tại location này. Nếu cần PATCH, phải cập nhật cả CORS policy lẫn allowlist Nginx.

Nếu cho phép credentials, không dùng `Access-Control-Allow-Origin: *`; phải trả origin cụ thể đã được allowlist. Nếu hỗ trợ nhiều origin, dùng `map` kiểm tra `$http_origin` và chỉ phản hồi các giá trị được chấp nhận. Không phản chiếu mọi Origin do client gửi.

Chọn một tầng làm chủ việc phát CORS headers. Nếu Nginx phát header nhưng backend cũng gửi cùng header, browser có thể nhận giá trị trùng hoặc không hợp lệ. Khi Nginx là nơi quyết định, có thể dùng `proxy_hide_header` để ẩn header CORS tương ứng từ upstream trước khi Nginx thêm giá trị của mình. Kiểm tra quy tắc kế thừa `add_header` khi cấu hình ở nhiều location.

### 4.4. CORS không thay thế authorization

CORS là cơ chế browser kiểm soát việc JavaScript đọc response cross-origin. Nó không ngăn curl, ứng dụng native hoặc client tùy chỉnh gọi API. Do đó:
- Nginx vẫn giới hạn method theo route.
- Backend vẫn xác thực user và quyền trên resource.
- Request ghi dữ liệu vẫn cần kiểm tra CSRF nếu dùng cookie tự động gửi.
- CORS origin allowlist không phải danh sách user được phép truy cập.

Nếu browser preflight thành công nhưng request thực tế bị Nginx chặn, cần sửa cho CORS method list và method allowlist khớp nhau. Nếu preflight trả 204 nhưng thiếu Allow-Origin/Allow-Headers, browser vẫn có thể từ chối request.

## 5. Method override và cách backend diễn giải request

### 5.1. Header override có thể thay đổi method hiệu lực

Một số framework hỗ trợ method override, ví dụ client gửi POST nhưng kèm header:

~~~http
POST /api/items/42 HTTP/1.1
X-HTTP-Method-Override: DELETE
Content-Type: application/json
~~~

Nginx mặc định không biến POST thành DELETE chỉ vì header này. Tuy nhiên, ứng dụng hoặc middleware backend có thể đọc header và thực hiện hành động DELETE. Khi đó, gateway chỉ thấy POST và allowlist POST không còn phản ánh hành động thực tế mà backend thực hiện.

Một số framework còn hỗ trợ tham số form như `_method=DELETE` thay vì header. Nginx không tự diễn giải field trong request body thành method mới. Nếu middleware backend hỗ trợ kiểu này, hãy tắt hoặc giới hạn nó tại ứng dụng, và kiểm thử method hiệu lực sau middleware. Xóa header bằng `proxy_set_header` không loại bỏ được field trong body.

### 5.2. Nếu không dùng override, hãy xóa header

Trong location API, có thể bỏ các header override mà backend không cần:

~~~nginx
location ^~ /api/ {
    proxy_set_header X-HTTP-Method-Override "";
    proxy_set_header X-Method-Override "";
    proxy_set_header X-HTTP-Method "";

    limit_except GET POST {
        deny all;
    }

    proxy_pass http://api_backend;
}
~~~

Nginx sẽ không gửi các header này tới upstream. Chỉ xóa các header đã thống nhất với ứng dụng; kiểm tra middleware/framework có dùng tên header khác hay không.

### 5.3. Nếu ứng dụng bắt buộc dùng method override

Nếu client cũ hoặc một giao thức tích hợp cần override:
- Xác định chính xác header và tập method đích được phép.
- Backend chỉ xử lý override sau khi request đã được xác thực.
- Không cho phép override sang method ghi nếu gateway chỉ cho phép method đọc.
- Áp dụng CSRF protection nếu authentication dựa trên cookie.
- Ghi audit method ban đầu và method hiệu lực, nhưng không ghi credential.
- Kiểm thử cả request method gốc và method sau override.

Tốt nhất, để gateway và backend có cùng hợp đồng method. Tránh để Nginx cho phép POST rộng nhưng backend âm thầm biến POST thành DELETE/PUT mà không có policy tương ứng.

## 6. Nginx giới hạn method, backend kiểm tra hành vi

### 6.1. Allowlist không phải authorization

Nginx chỉ nhìn thấy method, URI, header và một số thuộc tính của request. Nó không biết user hiện tại có quyền sửa đúng bản ghi này hay không. Ví dụ, Nginx có thể cho phép PATCH trên `/api/orders/42`, nhưng backend vẫn phải xác minh:
- User đã đăng nhập và token/session còn hiệu lực.
- User có quyền thao tác với đơn hàng 42.
- Đơn hàng thuộc tenant mà user được phép truy cập.
- Trạng thái đơn hàng cho phép thay đổi.
- Các trường trong payload được phép cập nhật.
- Request thỏa các quy tắc nghiệp vụ và kiểm tra dữ liệu.

Không dựa vào việc URL khó đoán hoặc method đã qua Nginx để thay thế authorization theo từng resource.

### 6.2. Method không đảm bảo hành vi backend đúng semantics

Backend có thể mắc lỗi dù Nginx chỉ cho phép GET:
- GET thay đổi dữ liệu, ví dụ kích hoạt thao tác bằng query parameter.
- HEAD được xử lý như GET nhưng vẫn phát sinh side effect.
- POST được dùng để đọc dữ liệu riêng mà không kiểm tra quyền.
- DELETE xóa tài nguyên mà user không sở hữu.
- PUT/PATCH cho phép mass assignment, cập nhật các trường nhạy cảm.
- OPTIONS vô tình tiết lộ thông tin nội bộ không cần thiết.

Kiểm tra hành vi ứng dụng bằng integration test, audit log và quan sát response. Với GET/HEAD/OPTIONS, xác nhận không có side effect ngoài ý nghĩa safe. Với method ghi, xác nhận authorization, validation, CSRF và audit.

### 6.3. CSRF khi xác thực bằng cookie

Browser tự gửi cookie phù hợp theo domain/path/SameSite khi gọi request. Nếu ứng dụng dùng cookie session, một trang độc hại có thể tìm cách khiến browser gửi request ghi dữ liệu tới ứng dụng đã đăng nhập.

Các biện pháp thường cần phối hợp:
- CSRF token được backend xác minh cho request thay đổi trạng thái.
- Kiểm tra Origin/Referer theo chính sách phù hợp.
- Cookie session có Secure, HttpOnly và SameSite thích hợp.
- Không thực hiện thao tác ghi bằng GET.
- CORS không được xem là biện pháp CSRF duy nhất.

Nginx có thể giới hạn method hoặc chặn một số route, nhưng backend phải xác minh CSRF token và quyền của user.

### 6.4. Authentication và authorization theo route

Có thể dùng Nginx Basic Auth hoặc `auth_request` để thêm lớp xác thực ở gateway, nhưng backend vẫn cần kiểm tra quyền trên tài nguyên. Ví dụ một route admin có thể yêu cầu gateway xác thực trước khi proxy:

~~~nginx
location ^~ /admin-api/ {
    auth_request /_auth_check;
    limit_except GET POST {
        allow 10.20.0.0/16;
        deny all;
    }
    proxy_pass http://admin_backend;
}

location = /_auth_check {
    internal;
    proxy_pass http://auth_service/verify;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
    proxy_set_header X-Original-URI $request_uri;
    proxy_set_header X-Original-Method $request_method;
}
~~~

Đây là ví dụ khung; auth service phải kiểm tra credential và trả status phù hợp. Nginx không tự hiểu vai trò admin nếu auth service không cung cấp quyết định đó.

## 7. Thiết kế method policy theo loại endpoint

Mỗi route nên có danh sách method tối thiểu phù hợp với hợp đồng API. Ví dụ static assets chỉ đọc, API read cho GET/HEAD, API write chỉ mở những method cập nhật thực sự cần.

### 7.1. Static content chỉ đọc

Với static website, thường chỉ cần GET và HEAD:

~~~nginx
location ^~ /assets/ {
    limit_except GET {
        deny all;
    }
    try_files $uri =404;
}
~~~

Request POST, PUT, PATCH, DELETE hoặc method khác bị access policy từ chối. Nếu site cần OPTIONS cho CORS hoặc một công cụ kiểm tra, xác định rõ nơi xử lý thay vì mở tất cả method.

### 7.2. API đọc dữ liệu

~~~nginx
location ^~ /api/read/ {
    limit_except GET {
        deny all;
    }
    proxy_pass http://api_backend;
}
~~~

GET và HEAD được phép. Backend vẫn kiểm tra quyền đọc dữ liệu theo user, tenant và resource.

### 7.3. API ghi dữ liệu

~~~nginx
location ^~ /api/write/ {
    limit_except POST PUT PATCH DELETE OPTIONS {
        deny all;
    }
    proxy_pass http://api_backend;
}
~~~

Ví dụ này cho phép các method ghi và OPTIONS. Không có GET trong danh sách nên GET/HEAD bị giới hạn. Hãy xác định từng endpoint có thật sự cần tất cả method trên; nếu không, tạo location hẹp hơn theo route.

### 7.4. Endpoint đăng nhập

~~~nginx
location = /auth/login {
    limit_except POST OPTIONS {
        deny all;
    }
    proxy_pass http://auth_backend;
}
~~~

GET/HEAD không được cho phép ở endpoint login. OPTIONS có thể cần nếu frontend gọi cross-origin. Backend phải giới hạn tốc độ đăng nhập, xác thực thông tin, quản lý session và trả lỗi phù hợp.

### 7.5. Không cho phép TRACE, CONNECT hoặc WebDAV nếu không dùng

Với API thông thường, không đưa TRACE, CONNECT hoặc các method WebDAV vào allowlist. Nếu ứng dụng có WebDAV, phải xác định chính xác method cần thiết và bảo vệ theo authentication, authorization, path và quyền ghi. Không mở rộng method chỉ để làm một client không rõ nguồn gốc hoạt động.

Các method không được liệt kê trong `limit_except` kết hợp `deny all` sẽ bị từ chối. Hãy kiểm tra cả request qua proxy và request trực tiếp tới backend nếu backend có thể truy cập từ mạng khác.

## 8. Kiểm thử method policy bằng curl và integration test

Không chỉ kiểm tra trang chủ hoặc một request GET. Cần gửi từng method tới đúng route, quan sát status, Allow header, upstream và side effect ở backend.

### 8.1. Kiểm tra method được phép

~~~bash
curl -i https://api.example.test/api/items
curl -I https://api.example.test/api/items
curl -i -X POST https://api.example.test/api/items \
  -H "Content-Type: application/json" \
  --data '{"name":"test-item"}'
~~~

Kỳ vọng:
- GET trả dữ liệu theo quyền của user.
- HEAD trả header phù hợp và không có body.
- POST chỉ tạo dữ liệu nếu backend xác thực và validate thành công.
- Response status và body tuân theo hợp đồng API.

### 8.2. Kiểm tra method bị chặn

~~~bash
curl -i -X PUT https://api.example.test/api/read/
curl -i -X DELETE https://api.example.test/api/read/
curl -i -X TRACE https://api.example.test/api/read/
~~~

Với cấu hình `limit_except GET` kết hợp `deny all`, các request ngoài GET/HEAD thường nhận 403. Nếu muốn 405, router/backend hoặc một policy return riêng phải phát đúng status và header Allow.

### 8.3. Kiểm tra OPTIONS

~~~bash
curl -i -X OPTIONS https://api.example.test/api/items \
  -H "Origin: https://console.example.test" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: authorization,content-type"
~~~

Kỳ vọng: OPTIONS tới đúng nơi xử lý; response có CORS headers phù hợp với origin, method và request headers được cho phép. Sau đó gửi PATCH thực tế để xác minh nó cũng qua method policy và backend authorization.

### 8.4. Kiểm tra method override

~~~bash
curl -i -X POST https://api.example.test/api/items/42 \
  -H "X-HTTP-Method-Override: DELETE" \
  -H "Content-Type: application/json" \
  --data '{}'
~~~

Nếu ứng dụng không hỗ trợ method override, backend test endpoint phải xác nhận header không được nhận hoặc không được xử lý. Nếu ứng dụng hỗ trợ, test phải chứng minh method hiệu lực được xác thực và được policy cho phép.

### 8.5. Test matrix

| Route | Method | Kết quả mong đợi |
|---|---|---|
| `/assets/app.js` | GET | 200 nếu file tồn tại |
| `/assets/app.js` | HEAD | Header tương ứng, không có body |
| `/assets/app.js` | POST | 403 theo policy chỉ đọc |
| `/api/read/items` | GET | Backend xử lý quyền đọc |
| `/api/read/items` | DELETE | 403 theo policy |
| `/api/write/items` | POST | Backend validate và tạo |
| `/api/write/items` | PATCH | Chỉ được phép nếu route hỗ trợ |
| `/api/write/items` | TRACE | 403 theo policy |
| `/api/items` | OPTIONS | Preflight được xử lý theo CORS policy |
| `/auth/login` | GET | Bị chặn |
| `/auth/login` | POST | Backend xử lý đăng nhập |
| `/api/items/42` | POST + method override DELETE | Không được âm thầm vượt policy |

Dùng dữ liệu test giả lập. Với method ghi/xóa, kiểm tra database hoặc backend audit log để xác nhận side effect thực tế, không chỉ dựa vào HTTP status.

## 9. Những lỗi thường gặp khi giới hạn HTTP method

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ cấu hình `limit_except` ở một location nhưng có location khác trùng URL | Request đi qua location không có policy | Kiểm tra location matching bằng `nginx -T` |
| Quên HEAD khi cho phép GET | Người vận hành nghĩ HEAD bị chặn dù Nginx tự cho phép HEAD cùng GET | Kiểm tra semantics GET/HEAD và test bằng curl -I |
| Chặn OPTIONS | CORS preflight bị 403 | Cho phép OPTIONS hoặc xử lý preflight tại Nginx |
| CORS cho phép PATCH nhưng Nginx chặn PATCH | Preflight có thể thành công nhưng request thực tế thất bại | Đồng bộ CORS method list và allowlist |
| Dùng 403 như thể là 405 | Client không biết resource hỗ trợ method nào | Trả 405 cùng Allow khi đúng semantics |
| Dùng `error_page` đổi mọi 403 thành 405 | Che lỗi IP/authz thành lỗi method | Giữ nguyên nguyên nhân và status |
| Cho phép POST nhưng backend xử lý method override | POST có thể biến thành PUT/DELETE ở middleware | Strip hoặc kiểm soát override header |
| Cho phép method ghi nhưng không kiểm tra CSRF | Request từ browser có thể kích hoạt hành động ngoài ý muốn | CSRF token và kiểm tra Origin/Referer ở backend |
| Cho phép DELETE nhưng không kiểm tra ownership | User xóa tài nguyên của người khác | Authorization theo từng resource |
| Chỉ bảo vệ Nginx, backend vẫn truy cập trực tiếp | Client đi vòng qua gateway | Giới hạn mạng backend chỉ nhận traffic từ proxy tin cậy |

### 9.1. Kiểm tra cấu hình sau include

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` kiểm tra cú pháp và tham chiếu file. `nginx -T` in cấu hình đã nạp sau include. Khi điều tra method policy, tìm server block, location, `limit_except`, `allow/deny`, `auth_request` và các quy tắc rewrite có thể ảnh hưởng request.

Sau khi kiểm tra thành công, reload Nginx theo cách quản lý dịch vụ của môi trường. Với container, dùng cơ chế reload phù hợp với process/container thay cho giả định rằng systemd đang quản lý Nginx.

### 9.2. Quan sát access log

Có thể ghi method và status để phân tích policy:

~~~nginx
log_format method_audit
    'time=$time_iso8601 method=$request_method '
    'uri="$uri" status=$status '
    'host="$host" upstream_status="$upstream_status" '
    'request_time=$request_time';

access_log /var/log/nginx/method-audit.log method_audit;
~~~

Log giúp xác định method nào bị từ chối tại Nginx và method nào tới upstream. Không ghi Authorization, cookie, session ID hoặc body nhạy cảm. `$upstream_status` rỗng có thể cho biết request chưa tới backend, nhưng cần đối chiếu error log và location thực tế trước khi kết luận.

## 10. Checklist triển khai

Trước khi áp dụng method restriction trên production:

1. Đã lập danh sách route và method hợp lệ theo API contract chưa?
2. GET có thực sự chỉ đọc và không gây side effect không?
3. HEAD có trả header phù hợp và không tạo side effect không?
4. Các method ghi có yêu cầu authentication và authorization theo resource không?
5. Có dùng cookie session không? CSRF protection đã được kiểm tra chưa?
6. OPTIONS được xử lý ở backend hay Nginx?
7. CORS Allow-Methods có khớp với method allowlist thực tế không?
8. Response 405 có header Allow đúng với resource không?
9. Có nhầm 403 access denial với 405 method unsupported không?
10. Có header method override mà backend hiểu nhưng Nginx không kiểm soát không?
11. Các location exact, prefix và regex có áp dụng cùng policy không?
12. TRACE, CONNECT và WebDAV có bị chặn nếu không cần không?
13. Backend có thể bị truy cập trực tiếp ngoài Nginx không?
14. Integration test có kiểm tra status, header, body và side effect không?
15. Log có đủ method/status/upstream để điều tra mà không lộ credential không?

## 11. Bài tập thực hành và tự kiểm tra

1. Giải thích khác biệt giữa GET, HEAD, POST, PUT, PATCH và DELETE.
2. Phân biệt safe method và idempotent method. Vì sao POST thường không idempotent?
3. Viết location chỉ cho phép GET và HEAD bằng `limit_except`.
4. Vì sao `limit_except GET` của Nginx cũng cho phép HEAD?
5. Viết location cho phép GET và POST, chặn method khác bằng `deny all`.
6. Vì sao cấu hình `limit_except GET POST` thường trả 403 thay vì 405?
7. Phân biệt 403, 405 và 501 bằng một ví dụ API.
8. Vì sao response 405 cần header Allow?
9. Viết map để đánh dấu method ngoài GET, HEAD, POST và OPTIONS.
10. Một API có nhiều location chồng lấn. Làm thế nào xác định location nào thực thi method policy?
11. Vì sao OPTIONS cần được cho phép khi browser gửi CORS preflight?
12. OPTIONS được cho phép có đồng nghĩa PATCH được phép không? Giải thích.
13. Viết CORS preflight response chỉ cho phép một origin cụ thể và một tập method.
14. Vì sao không dùng `Access-Control-Allow-Origin: *` khi cho phép credentials?
15. CORS có ngăn curl gọi API không? Vì sao?
16. Một backend hỗ trợ `X-HTTP-Method-Override`. Rủi ro khi Nginx chỉ allow POST là gì?
17. Viết `proxy_set_header` để loại bỏ header method override mà backend không sử dụng.
18. Vì sao GET không được thực hiện hành động ghi dữ liệu?
19. Một user gọi DELETE `/orders/42`. Backend cần kiểm tra những quyền nào?
20. Khi xác thực bằng cookie, vì sao method allowlist không thay thế CSRF token?
21. Thiết kế method policy cho static assets, API đọc, API ghi và endpoint login.
22. Viết cấu hình giới hạn các method ghi ở `/admin-api/` cho mạng nội bộ.
23. Dùng curl kiểm tra GET, HEAD, POST, PUT, DELETE và OPTIONS. Những header/status nào cần lưu?
24. Vì sao cần kiểm tra side effect ở database hoặc audit log chứ không chỉ HTTP response?
25. Một API trả 405 nhưng thiếu Allow. Bạn sẽ sửa ở Nginx hay backend, và vì sao?

Khi hoàn tất lab, lưu lại **route**, **method gốc**, **method hiệu lực sau middleware**, **status**, **Allow/CORS headers**, **upstream status** và **side effect** quan sát được. Dùng user và dữ liệu test giả lập; không lưu token, cookie hay session ID thật vào báo cáo. Mục tiêu là chứng minh Nginx và backend cùng thực thi một hợp đồng method rõ ràng, trong khi quyền truy cập vẫn được xác minh tại ứng dụng.
