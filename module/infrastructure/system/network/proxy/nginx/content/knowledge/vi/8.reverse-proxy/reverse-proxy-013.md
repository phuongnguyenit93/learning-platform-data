# Ranh giới trách nhiệm giữa Nginx và ứng dụng về định tuyến, phiên và lỗi nghiệp vụ

## 1. Vấn đề: reverse proxy đứng trước ứng dụng nhưng không thay thế ứng dụng

Khi Nginx đứng trước một dịch vụ web, client thường chỉ nhìn thấy một địa chỉ công khai như `https://app.example.test`. Nginx có thể nhận TLS, chọn virtual host và `location`, chuyển tiếp HTTP đến một nhóm `upstream`, giới hạn lưu lượng và ghi log. Tuy nhiên, việc Nginx nhận request **không có nghĩa Nginx phải hiểu toàn bộ nghiệp vụ** như ai được xem đơn hàng, giỏ hàng thuộc người dùng nào hoặc khi nào được hoàn tiền.

Ví dụ, cùng một request `POST /api/orders` có thể trải qua nhiều trách nhiệm:

1. Nginx xác định request có được gửi tới dịch vụ API hay không.
2. Nginx thiết lập kết nối đến backend và chuyển các header cần thiết.
3. Ứng dụng xác thực người dùng, kiểm tra quyền tạo đơn hàng và kiểm tra dữ liệu.
4. Ứng dụng thực hiện nghiệp vụ, ghi dữ liệu theo giao dịch và quyết định response như `201`, `409` hoặc `422`.
5. Nginx chuyển response trở lại client và ghi nhận status cùng thời gian xử lý.

Nếu backend không thể kết nối, Nginx có thể trả `502` hoặc `504`; đó là **lỗi hạ tầng/giao tiếp upstream**, không phải quyết định rằng đơn hàng không hợp lệ. Nếu ứng dụng trả `409 Conflict` vì đơn hàng đã tồn tại, Nginx không nên tự biến lỗi nghiệp vụ này thành trang lỗi chung `502`.

Trong module **NETWORK_PROXY_NGINX**, việc phân tách trách nhiệm là cơ sở để triển khai virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, rate limiting, logging và chẩn đoán sự cố trước backend.

**Mục tiêu học tập:** sau bài này, người học có thể phân chia đúng trách nhiệm định tuyến, xác thực/phiên, phân quyền, lỗi nghiệp vụ và lỗi gateway; xây cấu hình reverse proxy không vô tình thay đổi hợp đồng API; giải thích vai trò của header tin cậy, cache, retry, session stickiness và log xuyên các tầng.

## 2. Mô hình trách nhiệm giữa các lớp

~~~mermaid
flowchart LR
    C["Client / trình duyệt"] --> E["Nginx ở biên"]
    E -->|"Chọn location, proxy HTTP"| A["Ứng dụng API"]
    A --> D["Cơ sở dữ liệu / dịch vụ phụ thuộc"]
    A --> S["Kho phiên / token verification"]
    E -.-> L["Edge access và error log"]
    A -.-> M["Application log và tracing"]
    E -->|"HTTP response"| C
~~~

Sơ đồ mô tả một kiến trúc tham khảo. Không phải hệ thống nào cũng cần kho phiên riêng: ứng dụng có thể dùng token tự xác minh, session server-side hoặc phương án kết hợp. Nginx cũng có thể có khả năng xác thực hoặc kiểm soát ở biên, nhưng các quyết định liên quan trực tiếp đến dữ liệu và vai trò nghiệp vụ vẫn phải được quản lý nhất quán ở tầng thích hợp.

| Vấn đề | Nginx thường chịu trách nhiệm | Ứng dụng thường chịu trách nhiệm |
| --- | --- | --- |
| Tiếp nhận HTTP/HTTPS | Cổng, virtual host, chứng chỉ TLS ở biên | Đường dẫn API và hợp đồng đầu vào |
| Định tuyến | Chọn `location`, `upstream`, thay URI khi cần | Chọn controller/handler, phân giải resource ID |
| Cân bằng tải | Chọn backend có khả năng phục vụ | Xử lý nghiệp vụ trên bất cứ bản sao phù hợp nào |
| Xác thực | Có thể thực hiện bước kiểm tra chung hoặc chuyển tới dịch vụ xác thực | Xác minh danh tính theo hợp đồng dịch vụ và ngữ cảnh |
| Phân quyền | Chặn IP, mTLS hoặc một số chính sách biên nếu được thiết kế | Quyền trên đối tượng, tổ chức, đơn hàng, thao tác |
| Phiên đăng nhập | Chuyển cookie/header, có thể có affinity | Tạo, xác minh, làm mới và thu hồi phiên |
| Kiểm tra dữ liệu | Giới hạn kích thước request, định dạng/giao thức ở mức biên | Validate schema, ràng buộc miền nghiệp vụ |
| Rate limit | Giới hạn thô theo IP/route để bảo vệ hệ thống | Hạn mức theo tài khoản, gói dịch vụ, quyền và nghiệp vụ |
| Cache | Cache HTTP khi chính sách cho phép | Xác định dữ liệu nào công khai, riêng tư và thời hạn đúng |
| Lỗi giao tiếp backend | Timeout, lỗi kết nối, retry có kiểm soát | Xử lý lỗi phụ thuộc và trả response nhất quán |
| Lỗi nghiệp vụ | Giữ nguyên mã/status và nội dung theo chính sách proxy | Xác định `400/401/403/404/409/422` phù hợp |
| Giám sát | Log request, upstream, thời gian, tỷ lệ gateway error | Log nghiệp vụ, trace và nguyên nhân trong ứng dụng |

Đây là **phân chia trách nhiệm mặc định hữu ích**, không phải quy định rằng Nginx tuyệt đối không được xác thực hoặc ứng dụng tuyệt đối không được điều khiển HTTP cache. Một quyết định có thể được triển khai ở nhiều lớp, nhưng phải có **chủ sở hữu chính** và hợp đồng dữ liệu/response rõ ràng, tránh hai lớp tự đưa ra các quy tắc mâu thuẫn.

## 3. Ranh giới thứ nhất: định tuyến ở biên và định tuyến nghiệp vụ

### 3.1. Nginx quyết định request đi đến dịch vụ nào

Giả sử một website có frontend, API và dịch vụ media:

~~~nginx
# Các upstream nằm bên trong context http.
upstream app_api {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

upstream media_api {
    server 10.0.0.21:9000;
}

server {
    listen 80;
    server_name app.example.test;

    root /srv/www/frontend;

    location /assets/ {
        try_files $uri =404;
    }

    location /api/ {
        proxy_pass http://app_api;
    }

    location /media/ {
        proxy_pass http://media_api;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Trong ví dụ, Nginx chọn **đích phục vụ request**: file frontend, nhóm backend API hay nhóm backend media. Nginx không cần biết bảng cơ sở dữ liệu nào chứa hình ảnh, trạng thái thanh toán hoặc quyền truy cập một tệp riêng tư.

Lưu ý cấu hình trên chỉ minh họa định tuyến HTTP cổng 80. Để phục vụ công khai, thường bổ sung HTTPS với chứng chỉ hợp lệ, chính sách redirect và bảo vệ tài nguyên phù hợp.

### 3.2. Ứng dụng quyết định endpoint và hành vi nghiệp vụ

Sau khi request `GET /api/orders/123` đến backend `app_api`, ứng dụng mới biết:

- Có route `GET /api/orders/{id}` hay không.
- Đơn hàng `123` có tồn tại không.
- Người dùng hiện tại có được đọc đơn hàng ấy không.
- Có cần che giấu sự tồn tại của đơn hàng vì lý do bảo mật không.
- Phải trả JSON nào, mã trạng thái nào và ghi nhận audit log gì.

Việc `location /api/` cho phép route này **không phải là bằng chứng client được phép xem mọi đơn hàng dưới `/api/`**. Nginx chỉ chọn khu vực xử lý chung, còn ứng dụng áp dụng quy tắc truy cập gắn với danh tính và tài nguyên.

### 3.3. URI mà Nginx gửi sang backend là một hợp đồng

Xem hai cấu hình **thay thế nhau**:

~~~nginx
# A: giữ /api/ trong URI gửi backend
location /api/ {
    proxy_pass http://app_api;
}

# B: bỏ /api/ khỏi URI gửi backend
location /api/ {
    proxy_pass http://app_api/;
}
~~~

| Client yêu cầu | A: backend nhận | B: backend nhận |
| --- | --- | --- |
| `/api/orders/123` | `/api/orders/123` | `/orders/123` |
| `/api/users?page=2` | `/api/users?page=2` | `/users?page=2` |

Trong prefix location thông thường, **dấu `/` ở cuối `proxy_pass` quyết định việc thay phần URI khớp location**. Nếu ứng dụng đăng ký route `/api/orders/{id}` nhưng Nginx vô tình dùng dạng B, request có thể trả `404` dù backend khỏe.

Quy tắc thay URI có ngoại lệ khi dùng regex/named location, biến trong `proxy_pass` hoặc `rewrite ... break`. Vì vậy cần kiểm tra URI thực nhận tại backend, không chỉ đọc URI client gửi.

### 3.4. Chọn phiên bản API: chia trách nhiệm thế nào?

Nginx có thể điều phối `/api/v1/` tới nhóm backend cũ, `/api/v2/` tới nhóm backend mới:

~~~nginx
location /api/v1/ {
    proxy_pass http://legacy_api;
}

location /api/v2/ {
    proxy_pass http://modern_api;
}
~~~

Nhưng **hợp đồng và semantics của phiên bản API** vẫn thuộc ứng dụng/dịch vụ: schema, validation, cách phân trang, trạng thái và quy tắc tương thích. Không nên dùng regex rewrite tại Nginx để tự biến một endpoint v1 thành v2 nếu hai phiên bản có ý nghĩa nghiệp vụ khác nhau.

## 4. Ranh giới thứ hai: xác thực, phân quyền và phiên

### 4.1. Ba khái niệm không thể thay thế nhau

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Xác thực (authentication) | Người gọi là ai? | Xác minh session cookie, access token, mTLS |
| Phân quyền (authorization) | Người đó được làm gì với tài nguyên này? | Chủ đơn hàng được đọc, quản trị viên được duyệt |
| Phiên (session) | Trạng thái đăng nhập được duy trì qua nhiều request ra sao? | Session ID, hạn phiên, làm mới/thu hồi |

Nginx có thể thêm một lớp kiểm soát ở biên, ví dụ chỉ nhận request từ một dải IP:

~~~nginx
location /internal/ {
    allow 10.0.0.0/8;
    deny all;
    proxy_pass http://app_api;
}
~~~

Điều này **không thay thế** việc ứng dụng xác minh quyền của người gọi. Người dùng từ IP trong dải được phép vẫn có thể thiếu quyền cập nhật đơn hàng, xem thông tin khách hàng hoặc thay đổi cấu hình tài khoản.

Khi Nginx đứng sau CDN/load balancer, `$remote_addr` có thể là IP của proxy phía trước, không phải client ban đầu. Muốn dùng allowlist hay rate limit theo IP thật, cần cấu hình real IP với **danh sách proxy đáng tin cậy**; không được tin mọi `X-Forwarded-For` do client tự gửi.

### 4.2. Session cookie được sử dụng ở đâu?

Xét luồng đăng nhập bằng phiên lưu phía server:

~~~mermaid
sequenceDiagram
    participant C as Trình duyệt
    participant N as Nginx
    participant A as Ứng dụng
    participant S as Session store
    C->>N: POST /api/login
    N->>A: Chuyển request
    A->>S: Tạo phiên sau khi xác thực
    S-->>A: Session ID
    A-->>N: 200 + Set-Cookie
    N-->>C: 200 + Set-Cookie
    C->>N: GET /api/me + Cookie
    N->>A: Chuyển Cookie
    A->>S: Xác minh phiên
    S-->>A: Dữ liệu phiên
    A-->>N: 200 JSON hoặc 401
    N-->>C: Response
~~~

Thông thường:

- **Ứng dụng/hệ thống xác thực** quyết định khi nào tạo, hết hạn, làm mới và thu hồi phiên; session ID phải đủ khó đoán.
- **Nginx** chuyển tiếp các header `Cookie` và `Set-Cookie` theo cơ chế proxy và các cấu hình liên quan. Nó không tự tạo session store chỉ vì được đặt trước ứng dụng.
- **Client** lưu cookie và gửi lại theo các điều kiện `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite` cùng chính sách trình duyệt.

Nếu dùng JWT, ứng dụng hoặc một dịch vụ xác thực được ủy quyền phải kiểm tra chữ ký, issuer, audience, thời hạn, chính sách thu hồi (nếu có) và quyền liên quan. Nginx chỉ chuyển header `Authorization` không có nghĩa token đã được xác minh.

### 4.3. TLS termination ảnh hưởng cookie và redirect

Khi client kết nối HTTPS tới Nginx nhưng Nginx dùng HTTP tới backend, ứng dụng cần biết **scheme công khai** để quyết định cookie `Secure`, sinh URL tuyệt đối hoặc tránh vòng lặp redirect. Ví dụ:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://app_api;
}
~~~

Nếu TLS kết thúc ngay tại Nginx, `$scheme` của server HTTPS thường là `https`. Nếu TLS đã kết thúc ở một proxy **trước Nginx**, Nginx có thể nhìn thấy HTTP và `$scheme` là `http`; khi đó phải thiết kế cách xác định public scheme qua các proxy tin cậy. Không tự tin `X-Forwarded-Proto` bất kỳ do client đặt.

Ứng dụng vẫn chịu trách nhiệm phát hành cookie phù hợp (`Secure`, `HttpOnly`, `SameSite`, `Path`, thời hạn) và phòng chống CSRF khi dùng cookie cho các hành động thay đổi trạng thái. Không phải mọi request qua HTTPS đều mặc nhiên an toàn về session.

### 4.4. Sticky session không phải session management

Hai backend sau Nginx có thể được lựa chọn luân phiên:

~~~nginx
upstream app_api {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
~~~

Nếu ứng dụng lưu phiên **chỉ trong bộ nhớ của backend A**, request tiếp theo đi tới backend B có thể bị coi là chưa đăng nhập. Một số cấu hình upstream có affinity (ví dụ thuật toán `ip_hash`) giúp cùng IP có xu hướng vào cùng máy, nhưng đó **không phải giải pháp lưu phiên đáng tin cậy**:

- Nhiều client có thể dùng chung IP do NAT.
- Client có thể đổi IP hoặc một backend có thể chết.
- Scale/deploy có thể đổi cách ánh xạ IP sang server.
- Token/phiên vẫn cần kiểm tra và thu hồi theo chính sách hệ thống.

Để cân bằng tải linh hoạt, ứng dụng thường cần **stateless authentication được thiết kế đúng** hoặc **session store dùng chung** (kèm cơ chế đồng bộ và hết hạn). Affinity có thể được áp dụng như tối ưu bổ sung trong những hệ thống phù hợp, không nên là điều kiện duy nhất để tính đúng đắn của đăng nhập.

### 4.5. Nginx có thể xác thực ở biên, nhưng phải có hợp đồng rõ

Một gateway có thể sử dụng mTLS, cơ chế HTTP Basic cho môi trường nội bộ hoặc `auth_request` để hỏi dịch vụ xác thực bên ngoài. Việc đó hữu ích để chặn sớm request không hợp lệ, nhưng phải xác định:

1. Ai là nơi xác minh danh tính chính thức?
2. Dịch vụ backend nhận thông tin danh tính bằng header nào, và header đó có thể bị giả mạo không?
3. Backend có cần kiểm tra lại quyền truy cập đối tượng hay không?
4. Khi Nginx hoặc dịch vụ auth lỗi, hệ thống **fail closed** hay được phép bỏ qua bước kiểm tra?

Ngay cả khi gateway xác nhận "người này đã đăng nhập", chỉ ứng dụng/authorization service đủ ngữ cảnh mới có thể quyết định "người này có được hoàn tiền cho đơn hàng 123 không".

## 5. Ranh giới thứ ba: HTTP status và lỗi nghiệp vụ

### 5.1. Đừng đồng nhất mọi mã 4xx/5xx với lỗi Nginx

| HTTP status | Nguồn hay gặp | Cách hiểu và xử lý |
| --- | --- | --- |
| `400 Bad Request` | Nginx hoặc ứng dụng | Request không hợp lệ; cần xem tầng nào phát hiện |
| `401 Unauthorized` | Ứng dụng/auth gateway | Chưa xác thực hợp lệ; ứng dụng thường điều khiển yêu cầu xác thực |
| `403 Forbidden` | Nginx access rule hoặc ứng dụng | Có thể bị chặn IP hoặc thiếu quyền nghiệp vụ |
| `404 Not Found` | Nginx hoặc ứng dụng | Không có file/route hoặc resource không tồn tại/không được công bố |
| `409 Conflict` | Ứng dụng | Xung đột trạng thái như cập nhật phiên bản cũ, tài nguyên đã tồn tại |
| `413 Content Too Large` | Thường Nginx, cũng có thể ứng dụng | Body vượt giới hạn của một tầng |
| `422 Unprocessable Content` | Ứng dụng | Request có thể parse nhưng dữ liệu không thỏa ràng buộc |
| `429 Too Many Requests` | Nginx hoặc ứng dụng | Vượt giới hạn tại biên hoặc hạn mức theo tài khoản |
| `500 Internal Server Error` | Thường ứng dụng; Nginx cũng có thể tạo | Lỗi không mong muốn ở tầng xử lý |
| `502 Bad Gateway` | Thường Nginx | Upstream không thể kết nối/đóng sớm/trả phản hồi không hợp lệ |
| `503 Service Unavailable` | Nginx hoặc ứng dụng | Không có năng lực phục vụ, bảo trì hoặc backend chủ động thông báo |
| `504 Gateway Timeout` | Thường Nginx | Chờ kết nối/đọc upstream quá điều kiện timeout |

Không thể xác định nguồn lỗi chỉ từ mỗi mã HTTP. Phải xem **`$status`, `$upstream_status`, `$upstream_addr`**, error log Nginx và application log để biết response do tầng nào sinh ra.

Ví dụ, ứng dụng trả:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{"code":"ORDER_ALREADY_EXISTS","message":"Đơn hàng đã tồn tại"}
~~~

Đây là một **quyết định nghiệp vụ**. Nginx thường nên chuyển status/body phù hợp về client; không nên tự biến nó thành 200 hoặc 500 chỉ để thống nhất hình thức response. API nên có hợp đồng về mã lỗi, mã máy đọc được và định danh request; Nginx không thể suy ra ý nghĩa `ORDER_ALREADY_EXISTS` từ đường dẫn URL.

### 5.2. Response 4xx/5xx từ upstream thường được chuyển tiếp

Với HTTP proxy, mặc định `proxy_intercept_errors off;`: response có mã từ 300 trở lên do backend trả thường được chuyển tới client thay vì bị Nginx bắt lại để xử lý bằng `error_page`.

~~~nginx
location /api/ {
    proxy_intercept_errors off;
    proxy_pass http://app_api;
}
~~~

Đây là lựa chọn phù hợp khi client API cần **JSON lỗi nghiệp vụ do ứng dụng xác định**. Nginx vẫn có thể điều chỉnh một số header theo cơ chế proxy được cấu hình, nhưng không tự thay nội dung lỗi nghiệp vụ thành trang HTML.

Nếu bật `proxy_intercept_errors on;` và khai báo `error_page` cho status tương ứng, Nginx có thể chặn response upstream và trả nội dung khác:

~~~nginx
# Minh họa tác động, KHÔNG khuyến nghị mặc định cho API.
location /api/ {
    proxy_intercept_errors on;
    error_page 404 /generic-404.html;
    proxy_pass http://app_api;
}
~~~

Trong trường hợp này, JSON 404 ứng dụng trả có thể bị thay bằng HTML của Nginx. Client mất mã lỗi có cấu trúc, và việc phân biệt "route không có" với "đơn hàng không có" trở nên khó khăn. Muốn dùng trang lỗi tùy chỉnh, nên phân biệt rõ website HTML với API JSON và kiểm tra mã trạng thái cuối cùng.

### 5.3. Lỗi gateway khác lỗi ứng dụng

So sánh hai request:

**Trường hợp A — nghiệp vụ từ chối:**

~~~text
Client -> Nginx -> API
                 API trả 422 JSON: INVALID_ORDER_TOTAL
Client <- Nginx <- API
~~~

**Trường hợp B — không kết nối được backend:**

~~~text
Client -> Nginx -> [API connection refused]
Client <- Nginx trả 502 Bad Gateway
~~~

Ở trường hợp B, Nginx không thể khẳng định đơn hàng đã bị từ chối hay đã được ghi thành công. Nếu request là POST và xảy ra mất kết nối giữa chừng, nghiệp vụ **có thể đã thực hiện ở backend** trước khi Nginx phát hiện lỗi. Điều này đặc biệt quan trọng với thanh toán, tạo đơn, gửi email và các thao tác không thể thực hiện hai lần tùy ý.

## 6. Retry ở reverse proxy không thay thế idempotency nghiệp vụ

Một upstream có nhiều backend cho phép Nginx thử kết nối tới server khác trong những tình huống nhất định:

~~~nginx
upstream app_api {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

location /api/catalog/ {
    proxy_connect_timeout 2s;
    proxy_read_timeout 15s;
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_pass http://app_api;
}
~~~

Ví dụ giả định nằm trong `server` của context `http` và được áp dụng cho route đọc danh mục. Nó cho Nginx thử chuyển upstream theo **một số điều kiện lỗi**, nhưng không bảo đảm backend luôn trả 200 hoặc request luôn được thực thi một lần duy nhất.

Đối với `POST /api/orders`, câu hỏi quan trọng là: **backend đã ghi đơn hàng trước khi kết nối bị hỏng chưa?** Nginx ở biên không đủ ngữ cảnh để kết luận. Khi một thao tác cần chống trùng lặp, ứng dụng nên thiết kế idempotency key, unique constraint hoặc giao dịch phù hợp.

Lưu ý về Nginx:

- Chính sách `proxy_next_upstream` quyết định các điều kiện có thể chuyển sang backend khác; một số method không idempotent có giới hạn retry riêng khi request đã được gửi tới upstream.
- Tùy chọn `non_idempotent` có thể thay đổi điều kiện đó, nhưng sử dụng tùy tiện sẽ làm tăng rủi ro xử lý nghiệp vụ trùng.
- Nếu một phần response đã được gửi về client, Nginx không thể âm thầm thay response đó bằng phản hồi hoàn toàn mới.
- Retry ở tầng mạng không thay thế circuit breaker, kiểm soát tải và giao dịch ở các tầng khác.

Vì vậy: **Nginx quyết định có thể thử kết nối nào; ứng dụng quyết định ý nghĩa thực thi một lần của thao tác nghiệp vụ**.

## 7. Rate limiting và giới hạn nghiệp vụ là hai lớp khác nhau

Nginx có thể giảm tải tại biên bằng giới hạn theo IP:

~~~nginx
# Context http:
limit_req_zone $binary_remote_addr zone=per_ip_api:10m rate=10r/s;

# Bên trong server:
location /api/ {
    limit_req zone=per_ip_api burst=20 nodelay;
    limit_req_status 429;
    proxy_pass http://app_api;
}
~~~

Giới hạn này có thể bảo vệ backend trước lưu lượng quá cao. Nhưng Nginx theo IP **không biết**:

- Tài khoản nào đang ở gói miễn phí hay trả phí.
- Một tổ chức được xuất báo cáo tối đa bao nhiêu lần/ngày.
- Tài khoản nào đã vượt quota lưu trữ.
- Hành động nào có chi phí nghiệp vụ cao hơn hành động khác.

Những giới hạn dựa trên người dùng, tổ chức, subscription hoặc hành vi nghiệp vụ nên được thực hiện ở ứng dụng hoặc dịch vụ chính sách có đầy đủ danh tính và trạng thái liên quan. Có thể dùng cả hai lớp: Nginx chặn tải bất thường thô, ứng dụng kiểm soát hạn mức chính xác.

Chú ý **rate limit theo IP** có thể ảnh hưởng nhiều người dùng chia sẻ NAT, và có thể trở nên vô hiệu hoặc sai lệch nếu Nginx nằm sau proxy mà chưa xử lý IP thật đúng cách. Quy tắc `limit_req` còn có cơ chế kế thừa theo context; khai báo mới tại location có thể khiến nhóm `limit_req` ở cấp cha không được kế thừa như mong đợi.

## 8. Cache, CORS và header: ai là chủ sở hữu chính sách?

### 8.1. Cache ở Nginx phải tôn trọng tính riêng tư của dữ liệu

Nginx có thể cache response HTTP để giảm tải backend:

~~~nginx
# Context http:
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:10m
    levels=1:2
    max_size=512m
    inactive=10m;

# Bên trong server:
location /api/public/catalog/ {
    proxy_cache catalog_cache;
    proxy_cache_valid 200 30s;
    proxy_pass http://app_api;
}
~~~

Ví dụ chỉ áp dụng cho **danh mục công khai** sau khi đã xác minh chính sách cache. Ứng dụng biết response có chứa thông tin cá nhân, phụ thuộc `Authorization`, cookie hoặc quyền truy cập hay không. Nginx có khả năng xử lý cache key, header và điều kiện bypass; nhưng nếu người cấu hình không biết phạm vi dữ liệu thì việc cache có thể làm lộ response giữa các người dùng.

Với `/api/me`, `/api/orders` hoặc những dữ liệu phụ thuộc phiên, nên mặc định **không bật shared proxy cache** trước khi có thiết kế cách ly và kiểm chứng rõ ràng. Những header như `Cache-Control: private, no-store` do ứng dụng đặt có ý nghĩa giúp các tầng trung gian biết chính sách, nhưng cần xác minh cấu hình Nginx không cố tình bỏ qua chúng.

### 8.2. CORS cần một chủ sở hữu nhất quán

CORS là cơ chế trình duyệt kiểm soát việc JavaScript từ một origin truy cập response thuộc origin khác. Nginx có thể thêm các header `Access-Control-Allow-*` hoặc xử lý một số preflight, nhưng ứng dụng có thể cần quyết định origin nào được phép truy cập tài nguyên theo user/tenant.

Một nguyên tắc thực tế là **chọn một tầng làm chủ sở hữu cấu hình CORS cho từng API**, thay vì để Nginx và backend cùng thêm các giá trị mâu thuẫn. Không được trả `Access-Control-Allow-Origin: *` kèm cho phép credentials như một cách bật CORS phổ quát; kết hợp này không hợp lệ theo chính sách trình duyệt.

CORS cũng **không phải cơ chế xác thực hoặc phân quyền cho API**: client ngoài trình duyệt có thể gọi API trực tiếp. Quyền truy cập vẫn phải được kiểm tra tại ứng dụng/gateway được ủy quyền.

### 8.3. Header tin cậy không phải bằng chứng xác thực

Nginx có thể chuyển thông tin request:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Request-ID $request_id;
~~~

Những header này hỗ trợ backend hiểu host, IP, scheme và correlation ID. Tuy nhiên:

- `X-Forwarded-For` có thể đã tồn tại từ phía client; phải có chính sách xác định hop tin cậy và không lấy IP bất kỳ làm căn cứ phân quyền.
- `$host` đến từ ngữ cảnh request/virtual host và phải được dùng thận trọng khi sinh URL tuyệt đối hoặc redirect.
- `X-Request-ID` hỗ trợ tương quan log, **không phải mã xác thực**.
- Những header thông báo user/role do gateway tạo ra chỉ được tin khi backend **không thể bị client truy cập trực tiếp để giả mạo chúng**, và có cơ chế bảo vệ đường truyền giữa các thành phần.

Một bẫy cấu hình quan trọng: `proxy_set_header` được kế thừa **theo nhóm**. Khi khai báo một `proxy_set_header` mới trong location, nhóm header tùy chỉnh ở cấp cha không tự được kế thừa vào location đó. Cần khai báo đầy đủ tại location hoặc dùng snippet được include đúng context.

## 9. Cấu hình tham khảo: gateway rõ trách nhiệm

Ví dụ giả định Nginx nhận HTTPS cho một SPA và API. Các backend dùng HTTP trong mạng nội bộ, hai bản sao ứng dụng cùng xử lý mọi route API và có cách xác thực/phiên phù hợp với cân bằng tải.

~~~nginx
# Ví dụ hoàn chỉnh về cấu trúc context http.
# Không bọc lại http nếu file đã được include bên trong http.
http {
    log_format edge_trace
        'rid=$request_id host=$host method=$request_method '
        'uri=$uri status=$status upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'request_time=$request_time upstream_time=$upstream_response_time';

    upstream app_api {
        server 10.0.0.11:8080;
        server 10.0.0.12:8080;
    }

    server {
        listen 80;
        server_name app.example.test;
        return 308 https://app.example.test$request_uri;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        root /srv/www/frontend;
        index index.html;
        access_log /var/log/nginx/app.access.log edge_trace;
        error_log /var/log/nginx/app.error.log warn;

        # Giữ mã/response nghiệp vụ của backend.
        proxy_intercept_errors off;

        # Header chung cho các location proxy không tự khai báo
        # proxy_set_header ở cấp thấp hơn.
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;

        # Tình trạng riêng của Nginx, KHÔNG đại diện backend.
        location = /edge-health {
            allow 127.0.0.1;
            deny all;
            return 200 "nginx edge ready\n";
        }

        # Static frontend: Nginx chịu trách nhiệm tra file.
        location /assets/ {
            try_files $uri =404;
        }

        # API: ứng dụng chịu trách nhiệm route chi tiết, auth,
        # session, dữ liệu và lỗi nghiệp vụ.
        location /api/ {
            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
            proxy_pass http://app_api;
        }

        # Bảo vệ bổ sung theo IP, không thay thế RBAC trong app.
        location /admin-api/ {
            allow 10.0.0.0/8;
            deny all;
            proxy_pass http://app_api;
        }

        # Frontend SPA; không bắt nhầm API.
        location / {
            try_files $uri $uri/ /index.html;
        }
    }
}
~~~

**Điều kiện của ví dụ:** các tệp TLS, thư mục frontend và file log tồn tại; mọi backend đang lắng nghe cổng 8080; cấu hình được đặt ở đúng context. `/api/` và `/admin-api/` đều **giữ nguyên tiền tố URI** khi chuyển sang app vì `proxy_pass http://app_api;` không có phần URI. Ứng dụng phải định nghĩa các route tương ứng.

Một số điều cần đọc đúng:

1. **`/edge-health` chỉ xác minh Nginx có thể trả response**, không đảm bảo backend, cơ sở dữ liệu hay session store sẵn sàng. Nên có endpoint readiness riêng ở ứng dụng và giám sát phù hợp.
2. `/admin-api/` chỉ thêm hạn chế mạng. Người từ IP được phép vẫn phải được ứng dụng xác thực và phân quyền; nếu Nginx ở sau load balancer, cần xem lại mô hình IP thật.
3. `proxy_intercept_errors off` giúp API giữ các response lỗi ứng dụng; lỗi kết nối upstream vẫn có thể được Nginx tạo thành 502/504.
4. `X-Request-ID` được Nginx chuyển cho app để đối chiếu log. Ứng dụng phải thực sự ghi lại ID đó thì mới truy vết xuyên các tầng.
5. HTTPS ở client **không đồng nghĩa** HTTP tới backend đã được mã hóa. Nếu yêu cầu TLS ở chặng nội bộ, cần cấu hình upstream HTTPS cùng xác minh chứng chỉ và mô hình mạng phù hợp.
6. Địa chỉ `example.test`, IP và file path là minh họa, không tự trở thành môi trường chạy được. Không chạy ví dụ này lên production khi chưa thay bằng cấu hình thực.

### Nơi nào nên đặt một chính sách mới?

| Yêu cầu mới | Nơi xử lý chính | Giải thích |
| --- | --- | --- |
| Chuyển toàn bộ HTTP sang HTTPS | Nginx | Hành vi transport/edge rõ ràng |
| Chuyển request `/api/` tới một cụm backend | Nginx | Định tuyến ở biên |
| Chỉ chủ đơn hàng được xem `/api/orders/123` | Ứng dụng/authorization service | Cần danh tính và dữ liệu đối tượng |
| Phiên hết hạn sau 30 phút không hoạt động | Ứng dụng/session service | Quản lý vòng đời phiên |
| Body HTTP lớn hơn ngưỡng cho phép | Nginx và/hoặc ứng dụng | Nginx bảo vệ tài nguyên; app vẫn validate nội dung |
| Tài khoản gói miễn phí chỉ xuất 5 báo cáo/ngày | Ứng dụng/policy service | Cần tài khoản, quota và trạng thái bền vững |
| Tạo đơn hàng trùng `Idempotency-Key` | Ứng dụng và dữ liệu | Chống lặp khi retry/timeout |
| Không cache response có dữ liệu cá nhân | Ứng dụng định nghĩa chính sách, Nginx thực thi | Phối hợp hợp đồng HTTP và cache key |
| Quan sát upstream trả 502 hay app trả 409 | Log cả Nginx và app | Hai tầng có dữ liệu chẩn đoán khác nhau |

## 10. WebSocket và gRPC: ranh giới vẫn giữ nguyên

### WebSocket

Khi client mở WebSocket, Nginx có nhiệm vụ proxy quá trình upgrade và chuyển tiếp dữ liệu qua kết nối đã được thiết lập. Ứng dụng vẫn chịu trách nhiệm xác thực, phân quyền kênh, trạng thái phòng chat và thông điệp nghiệp vụ.

~~~nginx
# Context http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Trong HTTP server:
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
    proxy_pass http://app_api;
}
~~~

`map` ở context `http`, còn `location` nằm trong `server`. Do location này tự khai báo `proxy_set_header`, phải viết đủ những header cần chuyển tới backend. WebSocket giữ kết nối lâu có thể cần thiết kế phân phối event/pub-sub giữa các bản sao ứng dụng; upstream affinity không tự đồng bộ trạng thái kênh chat.

### gRPC

Nếu ứng dụng dùng gRPC, Nginx cần `grpc_pass` và giao thức HTTP/2 phù hợp; backend chịu trách nhiệm tên service/method, xác thực và status gRPC. Một response gRPC có thể dùng HTTP/2 status `200` nhưng chứa **gRPC status khác 0 trong trailer**; không nên chỉ nhìn mã HTTP mà kết luận thao tác nghiệp vụ thành công.

Ngược lại, lỗi kết nối giữa Nginx và gRPC server có thể sinh ra lỗi gateway/transport. Cần kết hợp log Nginx, gRPC status/trailer phía client và application tracing để xác định nguồn lỗi.

## 11. Từ status và log tìm ra tầng có vấn đề

### 11.1. Các dấu vết nên liên kết

Trong Nginx có thể dùng một log format ở `http`:

~~~nginx
log_format request_trace
    'rid=$request_id host=$host method=$request_method '
    'uri=$uri status=$status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'upstream_connect=$upstream_connect_time '
    'upstream_response=$upstream_response_time '
    'request_time=$request_time';
~~~

Sau đó khai báo `access_log ... request_trace;` trong server phù hợp. Với cùng ID, application log nên có tên route/controller, người gọi theo định danh nội bộ được bảo vệ, thông tin lỗi nghiệp vụ và trace liên quan (không ghi token, cookie, mật khẩu hay thông tin nhạy cảm không cần thiết).

| Dấu hiệu | Giải thích khả dĩ | Bước kiểm tra |
| --- | --- | --- |
| `status=403`, `upstream_status` trống | Có thể bị Nginx chặn trước khi proxy | `allow`/`deny`, WAF/auth module, error log |
| `status=403`, `upstream_status=403` | Backend có thể từ chối | App log, RBAC, danh tính và resource |
| `status=404`, không có upstream | Có thể do Nginx tra file hoặc không khớp location | `root`, `alias`, `try_files` và route |
| `status=404`, `upstream_status=404` | Backend trả 404 | URI backend nhận và app routing/resource |
| `status=409`, `upstream_status=409` | Ứng dụng báo conflict | Log và quy tắc nghiệp vụ |
| `status=502`, upstream connect failed | Nginx không thể giao tiếp backend | IP/port, network, trạng thái app, error log |
| `status=504` với thời gian upstream cao | Backend chậm hoặc timeout | Timeout, CPU, DB, dependency, trace |
| `status=429`, không có upstream | Có thể là Nginx rate limit | `limit_req`, IP thật, cấu hình status |
| `status=429`, `upstream_status=429` | Ứng dụng có thể áp quota theo tài khoản | App quota và log |

Một request có thể đi qua nhiều backend do retry hoặc nhiều lần internal redirect; `$upstream_addr` và `$upstream_status` có thể chứa **nhiều giá trị**. Đây là dấu hiệu cần đọc kỹ, không phải chắc chắn một request chỉ gặp một backend.

Nginx còn có mã log riêng như **499** khi client đóng kết nối trước lúc Nginx hoàn tất response. Đây là giá trị ghi nhận trong access log Nginx, không phải mã HTTP tiêu chuẩn được gửi đến client trong tình huống đó.

### 11.2. Quy trình kiểm tra từ ngoài vào trong

**Bước 1 — Xác minh binary và cấu hình**

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` cho biết phiên bản và cách build; `nginx -t` kiểm tra cú pháp/điều kiện cấu hình; `nginx -T` in các file đã include. `nginx -T` có thể chứa thông tin nội bộ hoặc bí mật trong cấu hình, nên bảo vệ đầu ra. Không dùng `nginx -t` PASS làm bằng chứng backend khỏe.

**Bước 2 — Gửi request đến đúng host và port**

Các lệnh chỉ là ví dụ nếu Nginx thử nghiệm nghe HTTPS cổng 443 trên `127.0.0.1` và đã có chứng chỉ phù hợp:

~~~bash
curl -i --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/api/orders/123

curl -i --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/edge-health
~~~

Nếu chứng chỉ thử nghiệm dùng CA riêng, chỉ định CA tin cậy bằng `--cacert /path/to/lab-ca.pem`; không vô hiệu hóa kiểm tra TLS theo thói quen. Request thứ hai có thể trả `403` nếu IP được Nginx nhìn thấy không thuộc allowlist, và dù trả 200 cũng chỉ phản ánh edge.

**Bước 3 — Kiểm tra request backend thực nhận**

Quan sát application log theo correlation ID, xác nhận URL, method, `Host`, scheme, IP tin cậy và thông tin phiên. Nếu ứng dụng trả 404, cần biết đó là "không có route" hay "đối tượng không tồn tại/không được tiết lộ".

**Bước 4 — Xác định tầng sinh mã lỗi**

Kết hợp mã client nhận, upstream status, địa chỉ upstream và error log Nginx. Nếu Nginx trả 502, kiểm tra kết nối; nếu backend trả 409/422, kiểm tra nghiệp vụ; nếu 403 do edge, kiểm tra access policy; nếu 401 do ứng dụng, kiểm tra phiên/token.

**Bước 5 — Kiểm tra tác động khi deploy/retry**

Thử request với cùng cookie qua nhiều lần và nhiều bản sao backend để phát hiện session local không được chia sẻ. Với endpoint thay đổi dữ liệu, xác minh idempotency, hành vi timeout và retry; không lặp request thanh toán thật chỉ để kiểm tra.

## 12. Những sai lầm kiến trúc thường gặp

| Sai lầm | Hậu quả | Hướng thiết kế |
| --- | --- | --- |
| Đặt toàn bộ luật nghiệp vụ vào `location`/regex | Khó kiểm soát quyền và phiên bản API, cấu hình quá phức tạp | Nginx định tuyến biên; app quản lý domain route |
| Tin allowlist IP = đã xác thực user | Người từ cùng IP có thể truy cập vượt quyền | App xác thực/kiểm tra RBAC và quyền đối tượng |
| Lưu session chỉ trong RAM một backend | Đăng nhập chập chờn khi cân bằng tải | Shared session store hoặc thiết kế stateless phù hợp |
| Dùng `ip_hash` để sửa mọi lỗi session | Lỗi khi NAT, scale hoặc backend lỗi | Sửa quản lý phiên trước; affinity chỉ là bổ sung |
| Bật `proxy_intercept_errors` cho mọi API | JSON lỗi nghiệp vụ có thể biến thành HTML | Giữ nguyên response app khi cần, tùy chỉnh có chủ đích |
| Retry POST không có idempotency | Có thể tạo đơn/thu tiền hai lần | Idempotency key và ràng buộc dữ liệu |
| Coi 502/504 là lỗi validate nghiệp vụ | Điều tra sai tầng, client retry sai | Phân biệt gateway/transport với app status |
| Cache chung endpoint phụ thuộc phiên | Nguy cơ lộ dữ liệu giữa user | Chính sách cache do app định nghĩa, Nginx kiểm tra/áp dụng |
| Tin trực tiếp `X-Forwarded-For` từ Internet | Giả IP để né rate limit hoặc vượt kiểm tra IP | Chỉ tin hop proxy được cấu hình rõ |
| Chỉ đo mã HTTP cho gRPC | Bỏ sót lỗi trong gRPC trailer | Theo dõi gRPC status và log/tracing của app |
| Một endpoint `/health` Nginx đại diện toàn hệ thống | Nginx khỏe nhưng app/DB chết | Phân biệt edge liveness, app readiness và dependency |

## 13. Bài tập tình huống

### Bài 1 — Ai chịu trách nhiệm?

Với các yêu cầu sau, hãy chọn nơi xử lý chính:

1. Chuyển kết nối HTTP cổng 80 sang HTTPS.
2. Điều hướng `/api/` đến hai bản sao backend.
3. Xác minh người gọi là chủ đơn hàng `123`.
4. Trả lỗi khi số lượng đặt vượt tồn kho.
5. Giới hạn tối đa 10 request/giây từ một IP ở cổng công khai.
6. Giới hạn 5 lượt export/ngày cho tài khoản miễn phí.
7. Duy trì đăng nhập khi một backend ngừng hoạt động.
8. Ghi lại server nào trả lời và route nghiệp vụ nào chạy.

**Gợi ý đáp án:** (1) Nginx; (2) Nginx; (3) ứng dụng/authorization service; (4) ứng dụng; (5) Nginx là lớp bảo vệ phù hợp, cần xét IP tin cậy; (6) ứng dụng/policy service; (7) ứng dụng/session architecture; (8) cả Nginx và ứng dụng với chung correlation ID.

### Bài 2 — Phân biệt ba lỗi có cùng biểu hiện "không lấy được đơn hàng"

Giả sử client gọi `GET /api/orders/123`:

- **Tình huống A:** Nginx log `status=404`, không có upstream.
- **Tình huống B:** Nginx log `status=404 upstream_status=404`.
- **Tình huống C:** Nginx log `status=502`, error log có lỗi kết nối upstream.

**Phân tích:**

- A: kiểm tra việc Nginx chọn `server`/`location`, `try_files` hoặc trả 404 trực tiếp; không vội kết luận đơn hàng không tồn tại.
- B: request đã tới backend và backend trả 404; kiểm tra URI mà Nginx đã gửi, app route và quyền truy cập của người gọi.
- C: lỗi giao tiếp tới backend; kiểm tra IP/port, mạng, app listener và log lỗi. Không đổi 502 thành 404 chỉ để hiển thị "đơn hàng không tồn tại".

### Bài 3 — Phiên đăng nhập không ổn định sau khi mở rộng

Ứng dụng có hai backend A/B trong cùng upstream. Một số request `GET /api/me` trả 200, số khác trả 401, dù client gửi cùng session cookie.

**Câu hỏi:** Nginx có đang chọn sai upstream không? Có nên bật `ip_hash` ngay?

**Gợi ý:** chưa thể kết luận Nginx sai. Kiểm tra backend có sử dụng cùng session store, khóa ký token, cấu hình cookie, đồng hồ, issuer/audience và logic thu hồi phiên không. `ip_hash` có thể làm giảm tần suất lỗi trong một số điều kiện nhưng không giải quyết tính đúng đắn khi backend thay đổi hoặc client dùng NAT.

### Bài 4 — Một POST timeout nhưng đơn đã được tạo

Client gửi `POST /api/orders`; Nginx ghi 504; người dùng bấm lại và có hai đơn.

**Phân tích:** 504 chỉ cho biết tầng gateway không có response đúng thời hạn, không chứng minh lần đầu chưa ghi dữ liệu. Ứng dụng nên có cơ chế idempotency và unique constraint/giao dịch để xử lý request lặp an toàn. Nginx có thể được cấu hình timeout và retry thích hợp, nhưng không thể thay thế quyết định nghiệp vụ "một yêu cầu tạo đơn chỉ được thực hiện một lần".

### Bài 5 — Backend trả 409 nhưng client nhận HTML 404

Một API vốn trả JSON lỗi có cấu trúc. Sau thay đổi cấu hình, client nhận HTML trang lỗi chung cho một số mã từ backend.

**Hướng kiểm tra:** xem `proxy_intercept_errors`, `error_page`, redirect nội bộ và response thực của backend; kiểm tra cách Nginx chuyển status và body. Nếu yêu cầu giữ nguyên JSON nghiệp vụ, tránh áp dụng trang HTML lỗi chung trên route API. Không suy đoán chỉ bằng một header `Content-Type`.

## 14. Nguyên tắc vận hành và kết luận

Ranh giới trách nhiệm có thể kiểm tra qua sáu câu hỏi trước mỗi thay đổi:

1. **Đây là quyết định ở biên hay quyết định miền nghiệp vụ?** Chọn backend khác với quyết định người dùng được làm gì.
2. **Ai sở hữu danh tính và phiên?** Chuyển cookie/token không đồng nghĩa xác minh hoặc lưu phiên.
3. **Ai quyết định mã và cấu trúc lỗi?** 409/422 nghiệp vụ khác 502/504 giao tiếp backend.
4. **Có tạo ra dữ liệu hay tác dụng phụ không?** Nếu có, retry phải được thiết kế cùng idempotency ở ứng dụng.
5. **Cache, CORS và forwarded headers có chủ sở hữu rõ không?** Tránh áp dụng hai chính sách mâu thuẫn hoặc tin dữ liệu giả mạo.
6. **Log nào chứng minh nguồn lỗi?** Ghép request ID, status Nginx, upstream status và application trace để tìm đúng tầng.

Một reverse proxy đáng tin cậy **làm tốt phần biên**: nhận kết nối, định tuyến, cân bằng tải, giới hạn tài nguyên phù hợp, bảo vệ transport, chuyển response và cung cấp khả năng quan sát. Ứng dụng **làm tốt phần nghiệp vụ**: định danh, quyền trên tài nguyên, phiên, validation, giao dịch, tính đúng đắn khi retry và hợp đồng lỗi. Khi hai lớp phối hợp bằng URI, header, status, cookie và log được thiết kế rõ ràng, hệ thống dễ mở rộng mà không đánh mất tính đúng đắn hoặc bảo mật.
