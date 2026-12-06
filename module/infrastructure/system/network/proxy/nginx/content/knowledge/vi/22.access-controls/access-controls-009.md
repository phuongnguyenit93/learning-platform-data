# CORS, preflight và phối hợp với chính sách CORS tại ứng dụng

Một frontend chạy tại `https://app.example.com` gọi API ở `https://api.example.com`. Dù hai địa chỉ thuộc cùng một hệ thống sản phẩm, browser xem chúng là hai origin khác nhau vì hostname khác nhau. JavaScript phía frontend có thể gửi request, nhưng browser chỉ cho phép script đọc response khi API trả các header Cross-Origin Resource Sharing (CORS) phù hợp.

CORS là cơ chế do browser thực thi dựa trên các response header của server. Với một số request, browser gửi trước một request `OPTIONS` gọi là **preflight** để hỏi API có cho phép origin, method và request headers dự kiến hay không. Nginx có thể thêm CORS headers hoặc trả lời preflight, nhưng chính sách đó cần phối hợp với ứng dụng để tránh header trùng lặp, cache sai hoặc mở quyền rộng hơn dự định.

Bài thuộc chương **Kiểm soát truy cập** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trọng tâm ở đây là **hiểu CORS và preflight, cấu hình response headers ở Nginx khi phù hợp, và xác định ranh giới trách nhiệm với chính sách CORS của ứng dụng**.

Sau khi học, bạn có thể:

- Giải thích origin gồm scheme, host và port.
- Phân biệt same-origin policy, CORS và xác thực/ủy quyền.
- Nhận biết request đơn giản và request cần preflight.
- Đọc các header Origin, Access-Control-Request-Method và Access-Control-Request-Headers.
- Cấu hình Access-Control-Allow-Origin, Allow-Methods, Allow-Headers, Allow-Credentials và Expose-Headers.
- Dùng `map` để allowlist origin chính xác thay vì phản chiếu origin tùy ý.
- Xử lý OPTIONS preflight bằng Nginx hoặc ứng dụng.
- Thiết kế CORS khi có cookie/credential và cache response theo Origin.
- Tránh phát CORS headers trùng lặp giữa Nginx và backend.
- Kiểm thử bằng curl, browser DevTools và checklist production.

## 1. Origin và same-origin policy

Một origin được xác định bởi bộ ba:

- Scheme: `http` hoặc `https`.
- Host: tên miền hoặc địa chỉ máy chủ.
- Port: cổng kết nối.

Ba URL sau không cùng origin:

| URL A | URL B | Khác biệt |
| --- | --- | --- |
| `https://app.example.com` | `https://api.example.com` | Host |
| `https://app.example.com` | `http://app.example.com` | Scheme |
| `https://app.example.com` | `https://app.example.com:8443` | Port |

Path không tham gia vào định nghĩa origin. Vì vậy `https://app.example.com/page-a` và `https://app.example.com/page-b` cùng origin.

Same-origin policy (SOP) là quy tắc bảo vệ browser, giới hạn cách một document hoặc script đọc tài nguyên từ origin khác. CORS là cơ chế để server nới quyền đọc response cross-origin theo một chính sách được browser kiểm tra.

### 1.1. CORS không phải firewall

CORS không ngăn mọi request cross-origin được gửi đi. Một số request có thể được browser gửi mà không cần preflight, nhưng JavaScript không được đọc response nếu response thiếu CORS headers hợp lệ.

CORS cũng không áp dụng như một cơ chế kiểm soát cho:

- Request từ curl, Postman hoặc chương trình server-to-server.
- Client native không thực thi chính sách CORS của browser.
- Người dùng truy cập API trực tiếp bằng công cụ mạng.
- Việc xác thực danh tính và kiểm tra quyền trong backend.

Do đó, API vẫn phải xác thực token/session, kiểm tra authorization, validate input và chống CSRF khi dùng cookie theo kiến trúc phù hợp. Không dùng CORS thay cho access control.

### 1.2. Request và response trong một lần gọi API

Giả sử frontend gọi:

```javascript
fetch("https://api.example.com/v1/profile", {
  method: "GET"
});
```

Browser có thể thêm header Origin:

```http
GET /v1/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
```

API cho phép origin này có thể trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json
```

Browser kiểm tra header trước khi cho JavaScript đọc response. Nếu header không có hoặc giá trị không hợp lệ, request có thể đã tới server và server vẫn xử lý, nhưng script nhận lỗi CORS và không đọc được response.

### 1.3. Header Origin

Browser gửi `Origin` trong các request cross-origin liên quan. Giá trị thường là scheme + host + port, không có path hoặc trailing slash.

Ví dụ:

```http
Origin: https://app.example.com
```

Một số request có thể có `Origin: null`, chẳng hạn từ opaque origin hoặc một số ngữ cảnh sandbox/file. Không tự động cho phép `null` nếu không có yêu cầu nghiệp vụ rõ ràng. Cho phép origin null có thể mở quyền cho các tài liệu có nguồn gốc không như mong đợi.

Origin header là dữ liệu do client gửi. Khi dùng để quyết định ACAO, server phải so khớp với allowlist tin cậy, không phản chiếu nguyên giá trị chưa kiểm tra.

## 2. Request đơn giản và preflight

Không phải mọi request cross-origin đều cần preflight. Browser phân loại request theo method, request headers và Content-Type.

### 2.1. Request đơn giản

Một request có thể được gửi mà không cần preflight khi đáp ứng các điều kiện của CORS safelisted request, thường gồm:

- Method là GET, HEAD hoặc POST.
- Các request headers nằm trong danh sách safelisted và đáp ứng giới hạn giá trị.
- Nếu dùng Content-Type, giá trị thuộc một trong các loại safelisted: `application/x-www-form-urlencoded`, `multipart/form-data` hoặc `text/plain`.
- Không có điều kiện khác khiến request không còn là safelisted.

Ví dụ GET đơn giản:

```javascript
fetch("https://api.example.com/public/news", {
  method: "GET"
});
```

Browser gửi request trực tiếp kèm Origin. API vẫn phải trả ACAO để browser cho phép script đọc response.

### 2.2. Khi nào cần preflight?

Các trường hợp thường kích hoạt preflight:

- Method như PUT, PATCH hoặc DELETE.
- Request có header tùy chỉnh như Authorization, X-Request-ID hoặc X-Client-Version.
- Content-Type là application/json.
- Request dùng các header không nằm trong safelist hoặc có giá trị vượt giới hạn cho phép.

Ví dụ:

```javascript
fetch("https://api.example.com/v1/profile", {
  method: "PUT",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer example-token"
  },
  body: JSON.stringify({ displayName: "An" })
});
```

Trước PUT, browser gửi OPTIONS để hỏi API có cho phép origin, method và headers này hay không.

### 2.3. Request preflight

Một preflight có dạng:

```http
OPTIONS /v1/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type
```

Ý nghĩa:

| Header | Mục đích |
| --- | --- |
| `Origin` | Origin của frontend |
| `Access-Control-Request-Method` | Method mà browser muốn dùng ở request thật |
| `Access-Control-Request-Headers` | Các request headers mà browser muốn gửi |

Preflight không phải request PUT thật. Nó là câu hỏi của browser về chính sách CORS. Nếu preflight hợp lệ, browser mới gửi request thật.

### 2.4. Response preflight

API có thể trả:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Browser kiểm tra:

- Origin request có được cho phép không.
- Method PUT có nằm trong danh sách cho phép không.
- Authorization và Content-Type có được phép không.
- Nếu request dùng credentials, response có cho phép credentials không.

Nếu một điều kiện không đạt, browser không gửi request thật hoặc không cho JavaScript đọc response theo quy tắc CORS.

### 2.5. Preflight không mang theo credentials như request thật

Preflight thường không mang credentials của request thật. Vì vậy server không nên yêu cầu session cookie hoặc bearer token của người dùng trên OPTIONS preflight. Server có thể quyết định chính sách preflight dựa trên Origin, requested method và requested headers; request thật vẫn phải được xác thực và kiểm tra quyền đầy đủ.

Không mở endpoint OPTIONS thành đường truy cập dữ liệu. Preflight chỉ trả metadata chính sách, không trả thông tin profile hoặc dữ liệu riêng tư.

## 3. Các CORS response headers

CORS không phải một header duy nhất. Server cần trả các header phù hợp với loại request và mức quyền muốn cấp.

### 3.1. Access-Control-Allow-Origin

`Access-Control-Allow-Origin` (ACAO) chỉ định origin được phép đọc response.

Cho phép một origin cụ thể:

```http
Access-Control-Allow-Origin: https://app.example.com
```

Cho phép mọi origin:

```http
Access-Control-Allow-Origin: *
```

Wildcard phù hợp với dữ liệu công khai không cần credentials. Không dùng `*` khi request cần credentials; browser yêu cầu origin cụ thể trong response.

ACAO không nhận danh sách origin phân tách bằng dấu phẩy. Nếu cần nhiều origin, server phải kiểm tra Origin request với allowlist và trả lại đúng một origin được phép.

Không làm kiểu phản chiếu mù:

```nginx
# Không an toàn: phản chiếu mọi Origin
add_header Access-Control-Allow-Origin $http_origin always;
```

Cấu hình trên có thể cho phép bất kỳ website nào yêu cầu đọc response. Thay vào đó, dùng allowlist và chỉ phát ACAO khi origin khớp.

### 3.2. Access-Control-Allow-Methods

`Access-Control-Allow-Methods` liệt kê các method mà preflight có thể cho phép:

```http
Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS
```

Đây là metadata CORS cho browser. Nó không thay thế method routing hoặc authorization ở backend. API vẫn phải từ chối method không được hỗ trợ hoặc không được phép theo nghiệp vụ.

### 3.3. Access-Control-Allow-Headers

`Access-Control-Allow-Headers` liệt kê request headers mà browser được phép gửi trong request cross-origin:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
```

Header names không phân biệt chữ hoa/chữ thường. Chỉ liệt kê các header frontend thực sự cần; không phản chiếu toàn bộ `Access-Control-Request-Headers` mà chưa kiểm tra.

### 3.4. Access-Control-Allow-Credentials

`Access-Control-Allow-Credentials: true` cho phép browser chia sẻ response với request dùng credentials khi các điều kiện khác hợp lệ.

Credentials có thể gồm cookie, HTTP authentication và client certificate theo cơ chế Fetch/browser. Ví dụ frontend dùng cookie session:

```javascript
fetch("https://api.example.com/v1/profile", {
  credentials: "include"
});
```

Response cần có:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

Hai lưu ý quan trọng:

- Giá trị hợp lệ cho ACA-Credentials là chuỗi chính xác `true` (phân biệt chữ hoa/thường).
- Khi cho phép credentials, ACAO phải là origin cụ thể; `Access-Control-Allow-Origin: *` không hợp lệ.

Không trả ACAC true nếu không có nhu cầu. Cookie cross-site còn chịu các chính sách SameSite, Secure và chính sách third-party cookies của browser; CORS không ghi đè các chính sách cookie đó.

### 3.5. Access-Control-Expose-Headers

Browser chỉ cho JavaScript đọc một số response headers safelisted theo mặc định. Nếu frontend cần đọc header khác, API có thể khai báo:

```http
Access-Control-Expose-Headers: X-Request-ID, Content-Disposition, ETag
```

Ví dụ frontend cần đọc request ID để hỗ trợ chẩn đoán hoặc Content-Disposition để hiển thị tên file tải xuống.

Với request có credentials, không dựa vào wildcard `*` như một cách expose mọi header; hãy liệt kê rõ header cần thiết.

### 3.6. Access-Control-Max-Age

`Access-Control-Max-Age` quy định thời gian browser có thể cache kết quả preflight:

```http
Access-Control-Max-Age: 600
```

Giá trị là số giây. Browser có thể áp dụng giới hạn tối đa riêng, nên không đảm bảo luôn cache đúng bằng giá trị server đưa ra.

Max-Age chỉ cache quyết định preflight, không cache response API và không kéo dài session. Khi thay đổi CORS policy, browser có thể tiếp tục dùng preflight result cũ cho tới khi hết thời hạn hoặc cache bị xóa.

### 3.7. Vary: Origin

Nếu server trả ACAO khác nhau tùy Origin, shared cache cần biết response phụ thuộc request header Origin.

Ví dụ:

```http
Vary: Origin
```

Với preflight response được cache bởi intermediary, representation có thể phụ thuộc thêm requested method và requested headers. Có thể cần:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Hãy giữ các giá trị Vary khác do ứng dụng hoặc upstream tạo ra. Không ghi đè tùy tiện Vary có sẵn, vì nó có thể còn chứa Accept-Encoding hoặc header ảnh hưởng representation.

### 3.8. Bảng tra nhanh các CORS headers

| Viết tắt | Header đầy đủ | Vai trò |
| --- | --- | --- |
| ACAO | Access-Control-Allow-Origin | Origin được phép đọc response |
| ACAM | Access-Control-Allow-Methods | Method được phép trong preflight |
| ACAH | Access-Control-Allow-Headers | Request headers được phép trong preflight |
| ACAC | Access-Control-Allow-Credentials | Cho phép chia sẻ response khi request dùng credentials |
| ACEH | Access-Control-Expose-Headers | Response headers được JavaScript đọc |
| ACMA | Access-Control-Max-Age | Thời gian browser cache kết quả preflight |

Không dùng `Access-Control-Allow-Headers: *` để thay thế allowlist nếu request cần Authorization. Header Authorization là một CORS non-wildcard request-header name và cần được liệt kê rõ. Với credentials, nên liệt kê rõ cả các request headers khác để policy dễ kiểm tra.

## 4. Chính sách CORS khi có credentials

CORS với cookie hoặc authorization cần chính xác hơn cấu hình public API không dùng credentials.

### 4.1. Wildcard và credentials không kết hợp

Cấu hình sau không hợp lệ cho credentialed browser request:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Browser từ chối chia sẻ response vì server dùng wildcard origin cùng credentials.

Cấu hình cần trả origin cụ thể:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

Không trả nhiều ACAO trong cùng response. Ví dụ sau không hợp lệ:

```http
Access-Control-Allow-Origin: https://app.example.com, https://admin.example.com
```

Nếu cần nhiều frontend, server kiểm tra origin theo allowlist rồi trả một giá trị duy nhất cho request hiện tại.

### 4.2. Credentials không tự động gửi

Frontend phải chọn chế độ credentials phù hợp, ví dụ Fetch `credentials: "include"`. Cookie còn phải đáp ứng domain/path, Secure, SameSite và chính sách browser.

Ngay cả khi server trả ACAC true, browser vẫn có thể không gửi cookie nếu cookie policy không cho phép. CORS chỉ quyết định việc chia sẻ response; nó không thay thế quy tắc cookie.

### 4.3. Không tin Origin như danh tính người dùng

Origin giúp server áp dụng chính sách browser-facing. Nó không phải bằng chứng xác thực user. Client ngoài browser có thể tự đặt header Origin; một website độc hại cũng có thể gửi request tới API, dù không đọc được response.

Backend vẫn cần:

- Xác thực token/session.
- Kiểm tra quyền trên từng tài nguyên và thao tác.
- Kiểm tra CSRF khi dùng cookie tự động gửi.
- Kiểm tra dữ liệu đầu vào và giới hạn rate.
- Ghi log sự kiện bảo mật theo request ID.

### 4.4. CORS và CSRF

CORS và CSRF giải quyết hai vấn đề khác nhau. CORS chủ yếu kiểm soát việc browser cho JavaScript đọc response cross-origin. CSRF là việc website khác khiến browser gửi request có hiệu lực dưới session của người dùng.

Một request đơn giản có thể được gửi mà không preflight. Vì vậy, không được cho rằng “preflight bị chặn thì API không nhận request” hoặc “CORS đã bật thì không cần CSRF token”. Với cookie authentication, hãy dùng SameSite phù hợp, CSRF token hoặc cơ chế xác minh Origin/Referer theo threat model.

### 4.5. Origin null và subdomain wildcard

Không dùng quy tắc rộng như cho phép mọi subdomain nếu không có nhu cầu rõ. Một subdomain bị chiếm quyền hoặc có nội dung do người dùng kiểm soát có thể trở thành origin được tin cậy.

Tránh allowlist `null` theo mặc định. Với các origin cần thiết, liệt kê host cụ thể, scheme và port. Khi có staging, local development hoặc nhiều môi trường, quản lý từng origin trong cấu hình môi trường thay vì mở wildcard ở production.

## 5. Cấu hình CORS tại Nginx bằng allowlist

Nginx có thể quản lý CORS tập trung tại reverse proxy khi chính sách giống nhau cho một nhóm API hoặc khi ứng dụng không tự phát CORS headers. Cách an toàn là kiểm tra Origin với allowlist, phát một ACAO duy nhất và chỉ trả các method/header mà frontend cần.

### 5.1. Dùng map để allowlist origin

Directive `map` phải đặt trong context `http`. Ví dụ:

```nginx
http {
    map $http_origin $cors_allow_origin {
        default "";
        "https://app.example.com"   $http_origin;
        "https://admin.example.com" $http_origin;
    }

    map $cors_allow_origin $cors_allow_credentials {
        default "";
        ~.+ "true";
    }

    map "$request_method:$http_origin:$http_access_control_request_method" $cors_preflight {
        default 0;
        ~^OPTIONS:.+:.+$ 1;
    }

    map $cors_preflight $cors_allow_methods {
        default "";
        1 "GET, POST, PUT, PATCH, DELETE, OPTIONS";
    }

    map $cors_preflight $cors_allow_headers {
        default "";
        1 "Authorization, Content-Type, X-Request-ID";
    }

    map $cors_preflight $cors_max_age {
        default "";
        1 "600";
    }

    map $cors_preflight $cors_vary {
        default "Origin";
        1 "Origin, Access-Control-Request-Method, Access-Control-Request-Headers";
    }

    upstream api_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 443 ssl;
        server_name api.example.com;
        ssl_certificate /etc/nginx/tls/api.example.com.crt;
        ssl_certificate_key /etc/nginx/tls/api.example.com.key;

        location /api/ {
            proxy_pass http://api_backend;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;

            add_header Access-Control-Allow-Origin $cors_allow_origin always;
            add_header Access-Control-Allow-Credentials $cors_allow_credentials always;
            add_header Access-Control-Allow-Methods $cors_allow_methods always;
            add_header Access-Control-Allow-Headers $cors_allow_headers always;
            add_header Access-Control-Max-Age $cors_max_age always;
            add_header Access-Control-Expose-Headers "X-Request-ID, Content-Disposition, ETag" always;
            add_header Vary $cors_vary always;

            if ($cors_preflight = 1) {
                return 204;
            }
        }
    }
}
```

Hai đường dẫn certificate/key là ví dụ; thay bằng file TLS hợp lệ đang dùng cho virtual host. Phần CORS có thể đặt trong server HTTPS hiện hữu của API.

Giải thích:

- Origin chỉ được chấp nhận nếu khớp một trong hai giá trị map. Origin khác tạo ra chuỗi rỗng.
- Nginx không phản chiếu tùy ý `$http_origin`. Biến chỉ được dùng làm ACAO sau khi map đã xác nhận allowlist.
- `$cors_allow_credentials` chỉ có giá trị true khi origin được phép.
- Các map theo biến `$cors_preflight` chỉ tạo Allow-Methods, Allow-Headers và Max-Age cho request được nhận diện là preflight; giá trị rỗng được bỏ khỏi response.
- `Vary` thay đổi theo method: response bình thường phụ thuộc Origin; preflight còn phụ thuộc requested method và requested headers.
- `if` ở ví dụ chỉ thực hiện `return 204`; không dùng if để viết lại proxy routing hoặc thực hiện logic phức tạp.

Nginx trả 204 cho OPTIONS trong location mà không chuyển preflight tới upstream. Nếu Origin không thuộc allowlist, ACAO rỗng nên không được phát; browser sẽ không chấp nhận preflight. Request không phải OPTIONS vẫn được chuyển tới backend và backend tiếp tục xác thực/ủy quyền như bình thường.

Mẫu này giả định upstream không tự phát CORS headers. Nếu ứng dụng hiện đã thêm chúng, áp dụng cách ẩn upstream headers ở mục 5.7 hoặc chuyển toàn bộ policy về ứng dụng để tránh ACAO trùng.

### 5.2. Vì sao dùng giá trị rỗng trong map?

`add_header` không phát header nếu giá trị được tính ra là chuỗi rỗng. Nhờ đó origin không được phép không nhận ACAO. Cách này tránh lỗi phổ biến là trả nguyên Origin request cho mọi client.

Hãy kiểm tra behavior với đúng phiên bản Nginx đang chạy. Không thay map allowlist bằng regex rộng như `~^https://.*example.com` nếu chưa ràng buộc hostname và dấu chấm; regex rộng dễ cho phép tên miền giả mạo kiểu `example.com.attacker.test`.

### 5.3. Allowlist chính xác và subdomain

Nếu có nhiều subdomain do cùng tổ chức kiểm soát, có thể dùng regex anchored và escape dấu chấm:

```nginx
map $http_origin $cors_allow_origin {
    default "";
    ~^https://[a-z0-9-]+\.apps\.example\.com$ $http_origin;
}
```

Chỉ dùng quy tắc này nếu mọi subdomain phù hợp đều được quản trị và không cho người dùng bên ngoài tự tạo nội dung có thể chạy script. Nếu không, liệt kê origin cụ thể sẽ dễ đánh giá hơn.

Không dùng regex thiếu dấu neo cuối hoặc thiếu escape dấu chấm. Origin cần được so khớp theo scheme, host và port; `https://app.example.com:8443` khác `https://app.example.com`.

### 5.4. Preflight trả 204 hay proxy tới ứng dụng?

Có hai mô hình hợp lệ:

1. **Nginx trả preflight:** phù hợp khi CORS policy tĩnh, tập trung ở gateway và không phụ thuộc user/session.
2. **Ứng dụng trả preflight:** phù hợp khi policy phụ thuộc tenant, route, user role hoặc cấu hình runtime.

Nếu Nginx trả OPTIONS bằng 204, ứng dụng không nhận preflight. Điều này không có nghĩa request thật được bỏ qua authorization; PUT/POST/DELETE sau preflight vẫn đi tới backend và phải được bảo vệ.

### 5.5. Add_header always và status lỗi

Mặc định `add_header` chỉ áp dụng cho một số status code. Thêm `always` để header được gắn cả trên response lỗi như 401, 403 hoặc 500, nếu policy cho phép:

```nginx
add_header Access-Control-Allow-Origin $cors_allow_origin always;
```

Nếu thiếu `always`, browser có thể chỉ hiển thị lỗi CORS thay vì cho frontend đọc status/error body của API. Điều này làm việc chẩn đoán khó hơn.

Không phải mọi error response đều nên chia sẻ với mọi origin. Hãy dùng cùng allowlist và tránh đưa thông tin nhạy cảm vào body lỗi.

### 5.6. Add_header inheritance

Các directive `add_header` được kế thừa từ cấp cấu hình cha khi cấp hiện tại không định nghĩa add_header riêng. Nếu location có một add_header mới, các add_header ở server/http cha có thể không còn được kế thừa theo quy tắc mặc định.

Vì vậy, khi thêm CORS vào location đã có header bảo mật như HSTS, X-Content-Type-Options hoặc Cache-Control, hãy kiểm tra cấu hình đầy đủ và đặt lại những header cần thiết tại cùng location hoặc dùng snippet/include được quản lý thống nhất. Đừng giả định thêm một add_header ở location sẽ giữ nguyên tất cả header ở cấp cha.

### 5.7. Tránh header CORS trùng lặp từ upstream

Nếu backend đã trả ACAO hoặc các CORS headers khác, thêm chúng lần nữa ở Nginx có thể tạo nhiều giá trị ACAO. Browser có thể từ chối response vì ACAO không phải danh sách origin.

Chọn một nơi sở hữu chính sách. Nếu Nginx là nơi duy nhất phát CORS, có thể ẩn các CORS headers upstream:

```nginx
location /api/ {
    proxy_hide_header Access-Control-Allow-Origin;
    proxy_hide_header Access-Control-Allow-Credentials;
    proxy_hide_header Access-Control-Allow-Methods;
    proxy_hide_header Access-Control-Allow-Headers;
    proxy_hide_header Access-Control-Expose-Headers;
    proxy_hide_header Access-Control-Max-Age;

    proxy_pass http://api_backend;

    # CORS headers được Nginx thêm tại đây.
}
```

Chỉ dùng `proxy_hide_header` khi Nginx thực sự là policy owner. Nếu ứng dụng cần quyết định CORS theo tenant hoặc user, hãy để ứng dụng phát header và bỏ cấu hình CORS tương ứng ở Nginx. Giữ các header Vary khác của upstream; không xóa Vary một cách mù quáng.

### 5.8. Không dùng Access-Control-Allow-Origin dạng danh sách

Nhiều origin không được biểu diễn bằng một header có nhiều URL. Với request có Origin được allowlist, trả đúng origin đó. Với origin không được cho phép, bỏ ACAO hoặc từ chối preflight theo policy.

Nếu cần hỗ trợ các origin động từ database hoặc tenant settings, cân nhắc để ứng dụng làm policy owner. Nginx map tĩnh phù hợp với danh sách origin triển khai cùng cấu hình; không nên biến cấu hình gateway thành một hệ thống authorization động phức tạp.

## 6. Phối hợp chính sách CORS giữa Nginx và ứng dụng

CORS có thể được triển khai ở gateway, ứng dụng hoặc một lớp API management. Điều quan trọng là xác định **một policy owner rõ ràng cho từng route**. Khi Nginx và ứng dụng cùng phát headers mà không phối hợp, response có thể có ACAO trùng hoặc các policy mâu thuẫn.

### 6.1. Khi nào để ứng dụng quản lý CORS?

Nên để ứng dụng làm policy owner khi:

- Quyền truy cập phụ thuộc tenant hoặc workspace.
- Danh sách origin được cấu hình bởi quản trị viên và thay đổi runtime.
- Các route có chính sách khác nhau theo user role hoặc dữ liệu.
- Ứng dụng cần xử lý OPTIONS theo framework/router và trả lỗi theo cùng contract.
- Backend cần quyết định expose headers hoặc credentials theo loại tài nguyên.

Trong mô hình này, Nginx chuyển tiếp OPTIONS và các response headers CORS từ ứng dụng. Không thêm ACAO/ACAC ở Nginx lần nữa. Hãy bảo đảm backend phát headers trên cả response thành công lẫn lỗi mà frontend cần đọc.

### 6.2. Khi nào để Nginx quản lý CORS?

Nginx có thể là policy owner khi:

- CORS policy tĩnh và giống nhau cho các route trong một API.
- Gateway là nơi tập trung danh sách origin được phê duyệt.
- Preflight có thể trả lời mà không cần session hoặc tenant lookup.
- Nhiều backend phía sau cùng dùng một browser-facing policy.

Khi Nginx sở hữu policy, hãy tắt/ẩn CORS headers do upstream phát để tránh trùng lặp. Giữ backend chịu trách nhiệm authentication, authorization, CSRF và validation.

### 6.3. Không chia một policy thành hai nửa không đồng bộ

Ví dụ Nginx cho phép PUT nhưng ứng dụng chỉ cho GET và POST. Browser preflight thành công rồi request PUT tới backend bị 405. Điều này không phải lỗi CORS; đó là sự khác biệt giữa policy CORS và method routing thực tế.

Tương tự, nếu Nginx cho phép Authorization trong ACA-Headers nhưng backend gateway loại header này, browser có thể gửi request thật nhưng backend không nhận được credential như mong đợi.

Hãy quản lý các giá trị sau cùng một nguồn cấu hình hoặc kiểm tra đồng bộ khi deploy:

- Allowed origins.
- Allowed methods.
- Allowed request headers.
- Credentials policy.
- Exposed response headers.
- Preflight max-age.

### 6.4. Forwarding headers tới upstream

Nginx thường chuyển request headers tới upstream theo mặc định, bao gồm Origin và Access-Control-Request-* nếu có. Nếu ứng dụng tự xử lý preflight, không chặn hoặc ghi đè những header này.

Ví dụ cấu hình proxy cơ bản:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

Không cần tự tạo lại Origin bằng cách lấy Host của API. Origin là origin của frontend; Host là host đích của request. Hai giá trị có ý nghĩa khác nhau.

### 6.5. Xử lý CORS trên response lỗi

Nếu Nginx tự trả 401/403/404/502 trước khi request tới ứng dụng, ứng dụng không thể thêm CORS headers cho response đó. Khi muốn frontend đọc status lỗi do gateway tạo, gateway cần áp dụng CORS policy tương ứng với `always`.

Nếu ứng dụng sở hữu CORS nhưng Nginx tạo error page riêng, cần một thiết kế nhất quán: chuyển error response cho ứng dụng xử lý khi phù hợp, hoặc để gateway thêm đúng headers đã được policy owner thống nhất. Không dùng error page để vô tình bỏ mất CORS headers.

## 7. CORS và cache

Response có ACAO phụ thuộc Origin cần được cache theo cách giữ đúng representation. Nếu CDN cache response từ origin A rồi trả lại cho origin B, browser có thể từ chối response hoặc cache có thể chia sẻ metadata sai.

### 7.1. Vary: Origin

Khi ACAO được chọn theo Origin, thêm `Vary: Origin`. Intermediary cache có thể dùng header này để phân biệt response theo request Origin.

Nếu cùng URL trả response khác nhau theo ngôn ngữ, encoding hoặc tenant header, phải giữ các chiều Vary khác tương ứng. Đừng thay toàn bộ Vary bằng Origin nếu upstream đã khai báo thêm chiều khác.

### 7.2. Preflight cache khác HTTP response cache

`Access-Control-Max-Age` điều khiển cache preflight của browser. Nó không đồng nghĩa với `Cache-Control: max-age` cho response API và không tự cấu hình CDN cache OPTIONS.

Nếu intermediary cache preflight, cache key cần xét ít nhất:

- Request URI.
- Origin.
- Access-Control-Request-Method.
- Access-Control-Request-Headers.

Dùng Vary tương ứng và xác nhận CDN thực sự tôn trọng OPTIONS/Vary. Nếu không chắc, không cache OPTIONS ở shared cache.

### 7.3. Thay đổi CORS policy và thời gian hiệu lực

Nếu origin bị thu hồi nhưng browser vẫn giữ preflight result trong thời gian Max-Age, browser có thể tiếp tục dùng preflight result cũ cho tới khi cache hết hạn. Request thật vẫn phải được backend xác thực và authorization. Vì vậy, không đặt Max-Age quá dài nếu danh sách origin thường xuyên thay đổi hoặc việc thu hồi cần có hiệu lực nhanh.

### 7.4. Không cache response riêng tư chỉ vì CORS hợp lệ

CORS cho phép browser đọc response; nó không nói response có thể được chia sẻ giữa người dùng. Response chứa profile, đơn hàng hoặc dữ liệu theo session vẫn cần cache policy riêng như private/no-store, và Nginx proxy cache cần bypass/no-cache phù hợp.

Không đưa token hoặc session cookie vào CORS allowlist. CORS policy và cache privacy là hai quyết định độc lập.

## 8. Kiểm thử CORS và preflight

Dùng curl để quan sát request/response headers, nhưng nhớ rằng curl không thực thi CORS. Browser mới là nơi áp dụng SOP/CORS và quyết định JavaScript có thể đọc response hay không.

### 8.1. Kiểm tra preflight bằng curl

Mô phỏng browser muốn gửi PUT với Authorization và Content-Type:

```bash
curl -i -X OPTIONS https://api.example.com/v1/profile \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type'
```

Kiểm tra response:

- Status thường là 200 hoặc 204.
- ACAO phải là origin được allowlist.
- ACAM phải có PUT.
- ACAH phải có Authorization và Content-Type.
- Nếu dùng credentials, ACAC phải là true và ACAO không được là wildcard.
- Vary cần bao gồm Origin và các requested headers nếu response preflight được cache theo các chiều đó.

### 8.2. Kiểm tra origin không được phép

```bash
curl -i -X OPTIONS https://api.example.com/v1/profile \
  -H 'Origin: https://evil.example' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type'
```

Nếu Nginx dùng map allowlist trong ví dụ, response không có ACAO. curl vẫn hiển thị status 204 vì curl không kiểm tra CORS; browser sẽ từ chối preflight do không có ACAO hợp lệ.

Không nhầm “curl nhận 204” với “origin được browser cho phép”.

### 8.3. Kiểm tra response request thật

```bash
curl -i https://api.example.com/v1/profile \
  -H 'Origin: https://app.example.com'
```

Kiểm tra ACAO và Vary trên response thực tế. Nếu endpoint cần cookie, curl có thể gửi cookie để kiểm tra header, nhưng kết quả không chứng minh browser chấp nhận credentialed CORS.

### 8.4. Kiểm tra browser DevTools

Mở Developer Tools → Network:

1. Lọc request API theo URL.
2. Tìm OPTIONS preflight và xem Request Headers.
3. Xem Origin, Access-Control-Request-Method và Access-Control-Request-Headers.
4. Xem Response Headers của OPTIONS.
5. Tìm request thật ngay sau preflight.
6. Nếu request thật có response, kiểm tra CORS headers trên response đó.
7. Đọc Console để xem browser nêu rõ origin, method hoặc header nào không được phép.

Một preflight thành công không đảm bảo request thật thành công. Request thật vẫn có thể trả 401, 403, 404, 405 hoặc 500; CORS headers cần được trả trên response đó nếu frontend cần đọc lỗi.

### 8.5. Phân biệt lỗi preflight và lỗi request thật

| Triệu chứng | Khả năng |
| --- | --- |
| Không thấy request thật sau OPTIONS | Preflight thất bại hoặc browser không gửi request thật |
| OPTIONS trả 404/405 | Gateway/backend không xử lý preflight |
| OPTIONS không có ACAO | Origin không được phép hoặc CORS policy chưa được thêm |
| ACAO là * nhưng request dùng credentials | Wildcard không hợp lệ với credentialed request |
| ACA-Headers thiếu Authorization | Preflight không cho phép header frontend yêu cầu |
| OPTIONS thành công nhưng PUT trả 405 | CORS đã qua; backend không hỗ trợ method hoặc route |
| API trả 401 và browser báo CORS | Error response thiếu CORS headers hoặc credentials không hợp lệ |
| curl hoạt động nhưng browser lỗi | curl không thực thi CORS; kiểm tra browser preflight/response headers |
| ACAO xuất hiện hai lần | Nginx và upstream cùng phát header hoặc nhiều middleware cùng thêm |
| Chỉ CDN lỗi | CDN cache/forward Vary, OPTIONS hoặc Origin chưa đúng |

### 8.6. Kiểm tra cấu hình Nginx

Trước khi reload:

```bash
nginx -t
nginx -T
```

Dùng `nginx -T` để kiểm tra cấu hình hợp nhất, đặc biệt các map trong http context, add_header inheritance, proxy_hide_header và location xử lý OPTIONS. Cẩn trọng khi chia sẻ output vì cấu hình có thể chứa hostname nội bộ hoặc thông tin nhạy cảm.

Sau khi reload, kiểm tra lại preflight cho origin hợp lệ, origin không hợp lệ, method và headers thực tế.

## 9. Lab: Nginx xử lý CORS cho API phía sau

Lab dùng một Python origin đơn giản và Nginx reverse proxy riêng trên loopback. Nginx là nơi sở hữu CORS policy, trả preflight 204 và chuyển request thật tới ứng dụng. Backend không tự thêm CORS headers để tránh hai lớp cùng phát header.

Lab chạy trên Linux VM/container có Nginx và Python 3. Không thay đổi cấu hình Nginx production.

### 9.1. Tạo backend API mẫu

Tạo file `cors_origin.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def _send_json(self):
        body = b'{"message":"api response"}'

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Request-ID", "lab-123")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send_json()

    def do_PUT(self):
        self._send_json()


server = ThreadingHTTPServer(("127.0.0.1", 18083), Handler)
print("API origin listening on 127.0.0.1:18083", flush=True)
server.serve_forever()
```

Chạy backend:

```bash
python3 cors_origin.py
```

Backend chỉ trả JSON để quan sát reverse proxy. Nó không xác thực token và không phải mẫu ứng dụng production.

### 9.2. Tạo Nginx lab

Tạo thư mục:

```bash
mkdir -p cors-lab/logs
```

Tạo file `cors-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log info;

events {
    worker_connections 256;
}

http {
    map $http_origin $cors_allow_origin {
        default "";
        "https://app.example.com" $http_origin;
        "https://admin.example.com" $http_origin;
    }

    map $cors_allow_origin $cors_allow_credentials {
        default "";
        ~.+ "true";
    }

    map "$request_method:$http_origin:$http_access_control_request_method" $cors_preflight {
        default 0;
        ~^OPTIONS:.+:.+$ 1;
    }

    map $cors_preflight $cors_allow_methods {
        default "";
        1 "GET, PUT, OPTIONS";
    }

    map $cors_preflight $cors_allow_headers {
        default "";
        1 "Authorization, Content-Type, X-Request-ID";
    }

    map $cors_preflight $cors_max_age {
        default "";
        1 "600";
    }

    map $cors_preflight $cors_vary {
        default "Origin";
        1 "Origin, Access-Control-Request-Method, Access-Control-Request-Headers";
    }

    upstream cors_app {
        server 127.0.0.1:18083;
    }

    server {
        listen 127.0.0.1:18084;
        server_name localhost;

        location /api/ {
            proxy_pass http://cors_app;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;

            add_header Access-Control-Allow-Origin $cors_allow_origin always;
            add_header Access-Control-Allow-Credentials $cors_allow_credentials always;
            add_header Access-Control-Allow-Methods $cors_allow_methods always;
            add_header Access-Control-Allow-Headers $cors_allow_headers always;
            add_header Access-Control-Max-Age $cors_max_age always;
            add_header Access-Control-Expose-Headers "X-Request-ID" always;
            add_header Vary $cors_vary always;

            if ($cors_preflight = 1) {
                return 204;
            }
        }
    }
}
```

Lab dùng hai origin được phép. Các origin khác không nhận ACAO. Cả hai listener chỉ bind vào loopback.

### 9.3. Kiểm tra và khởi động Nginx lab

Từ thư mục cha chứa `cors-lab`:

```bash
nginx -p "$PWD/cors-lab/" -c nginx.conf -t
nginx -p "$PWD/cors-lab/" -c nginx.conf
```

Nếu Nginx yêu cầu prefix tuyệt đối, dùng đường dẫn tuyệt đối tới thư mục lab. Xác nhận listener `127.0.0.1:18084` và Python origin `127.0.0.1:18083` đang hoạt động.

### 9.4. Gửi preflight từ origin được phép

```bash
curl -i -X OPTIONS http://127.0.0.1:18084/api/profile \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type'
```

Kết quả mong đợi:

- Status 204 No Content.
- ACAO là `https://app.example.com`.
- ACAC là true.
- ACAM chứa PUT.
- ACAH chứa Authorization và Content-Type.
- ACMA là 600.
- Vary chứa Origin, Access-Control-Request-Method và Access-Control-Request-Headers.

Python backend không ghi nhận OPTIONS vì Nginx đã trả preflight tại gateway.

### 9.5. Gửi request thật

```bash
curl -i -X PUT http://127.0.0.1:18084/api/profile \
  -H 'Origin: https://app.example.com' \
  -H 'Authorization: Bearer sample-token' \
  -H 'Content-Type: application/json' \
  --data '{"displayName":"An"}'
```

Kết quả mong đợi là response JSON từ Python backend cùng ACAO, ACAC và Vary do Nginx thêm. Token chỉ là dữ liệu mẫu; backend lab không xác thực token.

### 9.6. Thử origin không được phép

```bash
curl -i -X OPTIONS http://127.0.0.1:18084/api/profile \
  -H 'Origin: https://evil.example' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type'
```

Nginx vẫn trả 204 cho OPTIONS preflight nhưng không có ACAO hoặc ACAC. Browser sẽ từ chối preflight. curl vẫn hiển thị response vì nó không thực thi CORS.

### 9.7. Kiểm tra header thực tế và lỗi

Gọi GET từ origin được phép:

```bash
curl -i http://127.0.0.1:18084/api/profile \
  -H 'Origin: https://admin.example.com'
```

Sau đó gọi từ origin khác và so sánh response headers. Origin không được phép vẫn có thể gọi tới backend bằng curl hoặc client khác; CORS chỉ quyết định browser có chia sẻ response cho script hay không.

Mở browser DevTools để xác nhận browser gửi OPTIONS, chấp nhận preflight và sau đó gửi request thật. Dùng frontend chạy tại origin được allowlist để thử nghiệm đầy đủ.

### 9.8. Dừng lab

Dừng Nginx lab:

```bash
nginx -p "$PWD/cors-lab/" -c nginx.conf -s quit
```

Dừng Python origin bằng Ctrl+C. Chỉ xóa thư mục lab sau khi xác nhận đúng đường dẫn và không còn dữ liệu cần giữ.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Browser báo CORS nhưng API trả 200 | Response thiếu ACAO hoặc origin không khớp allowlist | Kiểm tra Origin và ACAO trên response thật |
| OPTIONS trả 404/405 | Backend/gateway không route OPTIONS hoặc preflight chưa được xử lý | Kiểm tra location, proxy_pass và preflight handler |
| OPTIONS trả 204 nhưng browser vẫn chặn | Thiếu ACAO, ACAM, ACAH hoặc ACAC không phù hợp | So sánh request preflight với response headers |
| PUT bị chặn dù OPTIONS thành công | ACAM thiếu PUT hoặc method thật không được backend hỗ trợ | Kiểm tra cả CORS policy và method routing |
| Authorization bị chặn | ACAH không có Authorization | Thêm đúng request header vào allowlist |
| Wildcard không hoạt động với cookie | ACAO là * cùng credential mode include | Trả origin cụ thể và ACAC true |
| Cookie không được gửi | Fetch credentials mode, SameSite, Secure hoặc third-party cookie policy | Kiểm tra browser cookie settings và request credentials |
| Response lỗi 401/403 không đọc được | CORS headers không có trên error status | Dùng add_header always hoặc sửa app middleware |
| ACAO xuất hiện hai lần | Nginx và app cùng phát CORS headers | Chọn policy owner; bỏ một lớp hoặc proxy_hide_header |
| CORS hoạt động ở GET nhưng không ở PUT | PUT cần preflight; ACAM không có PUT hoặc OPTIONS bị chặn | Kiểm tra OPTIONS và requested method |
| Chỉ CDN lỗi | CDN không forward Origin hoặc không tôn trọng Vary | Kiểm tra cache key, Vary và OPTIONS behavior |
| Origin null được cho phép ngoài ý muốn | Allowlist quá rộng hoặc wildcard/regex không an toàn | Bỏ null khỏi allowlist trừ khi có yêu cầu được đánh giá |
| Nginx trả 204 cho OPTIONS nghiệp vụ | Điều kiện preflight chỉ kiểm tra method OPTIONS | Kiểm tra Origin và Access-Control-Request-Method trước khi intercept |
| Một số header bảo mật biến mất sau khi thêm CORS | add_header inheritance tại location thay đổi | Kiểm tra nginx -T và khai báo lại header cần thiết |
| curl thành công nhưng browser thất bại | curl không áp dụng CORS | Kiểm tra DevTools, preflight cache và response headers |

### 10.1. Trình tự chẩn đoán

1. Xác định frontend origin chính xác gồm scheme, host và port.
2. Kiểm tra request có cần preflight hay không.
3. Nếu có, đọc OPTIONS request và ba header Origin/Access-Control-Request-*.
4. Xác nhận preflight response status và các Access-Control-Allow-* tương ứng.
5. Kiểm tra request thật có được gửi và backend trả status nào.
6. Kiểm tra CORS headers trên response thật, kể cả error response.
7. Tìm ACAO trùng lặp và các header bị proxy_hide_header.
8. Kiểm tra Vary, CDN cache và Access-Control-Max-Age.
9. Xác nhận authorization/CSRF vẫn được xử lý ở ứng dụng.

## 11. Checklist triển khai production

1. **Origin model:** xác định chính xác scheme, host và port của từng frontend.
2. **Allowlist:** liệt kê origin tin cậy; tránh phản chiếu Origin tùy ý.
3. **Wildcard:** chỉ dùng ACAO * cho tài nguyên public không dùng credentials.
4. **Credentials:** khi cần cookie/credential, trả origin cụ thể và ACAC true.
5. **Methods:** chỉ cho phép method frontend thực sự sử dụng.
6. **Request headers:** chỉ liệt kê Authorization, Content-Type và custom headers cần thiết.
7. **Expose headers:** chỉ expose response headers frontend cần đọc.
8. **Preflight:** xử lý OPTIONS trước request thật khi cần; không yêu cầu session credential trên preflight.
9. **Preflight cache:** chọn Max-Age phù hợp với chu kỳ thay đổi policy.
10. **Vary:** thêm Origin khi ACAO phụ thuộc origin; giữ các chiều Vary khác.
11. **Shared cache:** kiểm tra CDN/proxy cache cả OPTIONS và response thật.
12. **Policy owner:** chọn Nginx hoặc ứng dụng cho từng route; tránh hai lớp cùng phát headers.
13. **Error responses:** bảo đảm response lỗi cần đọc có CORS headers phù hợp.
14. **Nginx inheritance:** kiểm tra add_header ở mọi cấp cấu hình.
15. **Security:** CORS không thay authorization, CSRF protection, rate limit hoặc input validation.
16. **Origin null:** không cho phép nếu không có use case rõ ràng.
17. **Subdomains:** chỉ cho phép wildcard subdomain khi mọi subdomain đều được quản trị tin cậy.
18. **Testing:** thử origin hợp lệ, không hợp lệ, simple request, preflight và request thật.
19. **Observability:** log request ID, Origin đã chuẩn hóa/được phép, method và upstream status; tránh ghi token/cookie.
20. **Change management:** kiểm tra nginx -t, staging, canary và rollback trước khi triển khai rộng.

## 12. Bài tập vận dụng có đáp án

**Câu 1.** Một origin gồm những thành phần nào?

**Đáp án:** Scheme, host và port. Path không thuộc origin.

**Câu 2.** Vì sao app.example.com và api.example.com là cross-origin?

**Đáp án:** Vì hostname khác nhau dù có cùng scheme và có thể thuộc cùng một tổ chức.

**Câu 3.** CORS do ai thực thi?

**Đáp án:** Browser thực thi chính sách CORS dựa trên response headers do server gửi.

**Câu 4.** Request nào thường cần preflight?

**Đáp án:** Request dùng method như PUT/PATCH/DELETE, custom request headers hoặc Content-Type không nằm trong CORS safelist, ví dụ application/json.

**Câu 5.** Header nào cho biết method mà browser muốn gửi sau preflight?

**Đáp án:** Access-Control-Request-Method.

**Câu 6.** Header nào trong preflight liệt kê request headers dự kiến?

**Đáp án:** Access-Control-Request-Headers.

**Câu 7.** Vì sao preflight thường trả 204?

**Đáp án:** Preflight chỉ cần trả metadata CORS, không cần response body. 204 No Content phù hợp cho mục đích này.

**Câu 8.** Có thể dùng Access-Control-Allow-Origin: * cùng credentials không?

**Đáp án:** Không. Credentialed CORS cần ACAO là origin cụ thể và ACAC true.

**Câu 9.** Vì sao không phản chiếu $http_origin trực tiếp?

**Đáp án:** Vì client có thể gửi origin tùy ý; phản chiếu mù sẽ cấp quyền đọc response cho origin không được phê duyệt.

**Câu 10.** Vì sao cần Vary: Origin?

**Đáp án:** Vì response có thể khác theo Origin. Shared cache cần phân biệt representation theo header này.

**Câu 11.** Access-Control-Max-Age có cache response API không?

**Đáp án:** Không. Nó cache kết quả preflight trong browser, không phải body response API.

**Câu 12.** CORS có ngăn curl hoặc server khác gọi API không?

**Đáp án:** Không. CORS là chính sách browser; API vẫn cần authentication và authorization.

**Câu 13.** CORS có thay thế CSRF protection không?

**Đáp án:** Không. Request đơn giản có thể được gửi cross-origin mà không preflight; cookie authentication vẫn cần biện pháp chống CSRF phù hợp.

**Câu 14.** Vì sao ACAO xuất hiện hai lần có thể gây lỗi?

**Đáp án:** ACAO không phải danh sách nhiều origin. Nginx và upstream cùng phát header có thể khiến browser từ chối response.

**Câu 15.** Khi nào nên để ứng dụng sở hữu CORS policy?

**Đáp án:** Khi policy phụ thuộc tenant, user, route, runtime configuration hoặc nghiệp vụ của ứng dụng.

**Câu 16.** curl nhận 204 từ preflight có chứng minh browser chấp nhận CORS không?

**Đáp án:** Không. curl chỉ hiển thị response; browser mới kiểm tra ACAO, ACAM, ACAH và credentials theo quy tắc CORS.

## 13. Ghi nhớ khi vận hành

```text
Frontend browser
      |
      | Cross-origin request + Origin
      v
Nginx / API gateway
      |
      +--> Simple request ----------------------+
      |                                         |
      +--> Preflight OPTIONS                    |
              |                                 |
              v                                 |
        Check origin/method/headers             |
              |                                 |
        +-----+-----+                           |
        |           |                           |
      Allow        Deny                          |
        |           |                           |
      204 + CORS   No valid ACAO                 |
        |           |                           |
        v           v                           |
   Browser sends   Browser blocks                |
   actual request                                |
        |                                         |
        v                                         |
Application authentication + authorization <----+
        |
        v
Response + CORS headers
        |
        v
Browser checks CORS and exposes response to JS
```

Ba điều cần giữ rõ:

- **CORS là browser policy:** server trả headers, browser quyết định script có đọc được response cross-origin hay không.
- **Nginx và ứng dụng cần một policy owner:** tránh ACAO trùng, method/header không đồng bộ và lỗi trên response status.
- **CORS không phải authorization:** mọi request thật vẫn phải xác thực, kiểm tra quyền và chống CSRF theo threat model.

**Kết luận:** CORS cho phép frontend khác origin đọc response khi server công bố đúng origin, method, request headers và credentials policy. Preflight OPTIONS giúp browser kiểm tra trước những request không đơn giản. Nginx có thể xử lý CORS tập trung bằng map allowlist, add_header và response 204, hoặc chuyển trách nhiệm cho ứng dụng khi chính sách phụ thuộc nghiệp vụ. Dù chọn mô hình nào, hãy giữ một policy owner rõ ràng, bảo toàn Vary/cache behavior và luôn thực hiện authorization ở backend.

## Tài liệu tham khảo

- [Nginx — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html)
- [Nginx — ngx_http_headers_module: add_header](https://nginx.org/en/docs/http/ngx_http_headers_module.html)
- [Nginx — ngx_http_proxy_module: proxy_hide_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — CORS-safelisted request header](https://developer.mozilla.org/en-US/docs/Glossary/CORS-safelisted_request_header)
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin)
- [Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol)
