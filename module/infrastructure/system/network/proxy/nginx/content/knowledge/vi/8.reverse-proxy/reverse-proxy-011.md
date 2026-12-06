# Xử lý cookie bằng `proxy_cookie_domain`, `proxy_cookie_path` và `proxy_cookie_flags`

Trong chương **Reverse proxy** của module **NETWORK_PROXY_NGINX**, Nginx thường đứng trước một hoặc nhiều backend và trả response dưới tên miền công khai. Backend có thể gửi header `Set-Cookie` với `Domain`, `Path` hoặc các thuộc tính bảo vệ không phù hợp với URL mà trình duyệt đang truy cập. Ba directive `proxy_cookie_domain`, `proxy_cookie_path` và `proxy_cookie_flags` cho phép Nginx chỉnh sửa những thuộc tính này **trên header `Set-Cookie` từ upstream HTTP** trước khi response đến client.

Đây là một kỹ năng thiết thực khi triển khai virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Nó cũng liên quan đến đăng nhập qua API, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Tuy nhiên, cần hiểu ranh giới: **việc sửa thuộc tính cookie không tự giải quyết xác thực, phân quyền, CORS hay CSRF**.

Ví dụ, backend trả:

```http
HTTP/1.1 200 OK
Set-Cookie: session=abc123; Domain=backend.internal; Path=/internal/; HttpOnly
```

Người dùng đang truy cập `https://app.example.test/app/login`. Trình duyệt không nên được yêu cầu lưu cookie cho tên nội bộ `backend.internal`, và path `/internal/` không khớp khu vực public `/app/`. Nginx có thể sửa response thành:

```http
Set-Cookie: session=abc123; Domain=app.example.test; Path=/app/; Secure; HttpOnly; SameSite=Lax
```

Để đạt hành vi đó, ta có thể dùng:

```nginx
location /app/ {
    proxy_pass http://backend;

    proxy_cookie_domain backend.internal app.example.test;
    proxy_cookie_path /internal/ /app/;
    proxy_cookie_flags session secure httponly samesite=lax;
}
```

Ví dụ trên giả định backend thật sự gửi `Domain=backend.internal` và `Path=/internal/`; nếu thuộc tính không tồn tại, directive đổi giá trị tương ứng không tự tạo thuộc tính đó.

Sau bài học, người học có thể:

- Phân biệt request header `Cookie` và response header `Set-Cookie`.
- Giải thích ý nghĩa của `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`.
- Viết cấu hình ba directive cho cookie từ backend, hiểu cách khớp tên cookie và thứ tự các quy tắc.
- Xác định giới hạn của cookie host-only, cookie prefixes, browser policy và HTTPS.
- Thực hành bằng một backend mô phỏng, quan sát header trước/sau proxy và kiểm tra lỗi lưu/gửi cookie.
- Biết khi nào nên sửa backend thay vì cố xử lý toàn bộ hành vi cookie ở reverse proxy.

## 1. Cookie nằm ở đâu trong luồng reverse proxy?

Một ứng dụng có thể yêu cầu trình duyệt duy trì phiên đăng nhập bằng cookie. Luồng tiêu biểu:

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant N as Nginx reverse proxy
    participant A as Backend ứng dụng
    B->>N: GET /app/login
    N->>A: Proxy HTTP request
    A-->>N: Set-Cookie: session=...; Domain=backend.internal; Path=/internal/
    Note over N: Đổi Domain, Path và flags khi cấu hình
    N-->>B: Set-Cookie: session=...; Domain=app.example.test; Path=/app/; Secure...
    Note over B: Trình duyệt tự đánh giá chính sách cookie
    B->>N: Request tiếp theo kèm Cookie: session=... nếu phù hợp
    N->>A: Chuyển request và Cookie tới backend khi cấu hình cho phép
```

Hai header khác nhau:

| Header | Chiều truyền | Vai trò |
|---|---|---|
| `Set-Cookie` | Backend → Nginx → client | Yêu cầu trình duyệt tạo/cập nhật/xóa cookie theo các thuộc tính |
| `Cookie` | Client → Nginx → backend | Gửi các cặp tên/giá trị cookie mà trình duyệt chọn cho request |

**Ba directive `proxy_cookie_*` trong bài tác động lên response `Set-Cookie` do `proxy_pass` nhận từ upstream HTTP.** Chúng không đổi tên hoặc giá trị cookie trong request `Cookie` đi từ trình duyệt vào Nginx, cũng không thay thế chức năng quản lý session của backend.

Nginx thông thường chuyển tiếp request header `Cookie` tới upstream nếu không có cấu hình bỏ hoặc ghi đè nó. Nếu cần thay đổi request header, đó là chủ đề khác và cần cân nhắc rất kỹ vì ứng dụng có thể phụ thuộc vào nhiều cookie.

## 2. Hiểu thuộc tính cookie trước khi cấu hình

Một response có thể chứa:

```http
Set-Cookie: session=abc123; Domain=app.example.test; Path=/app/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: theme=dark; Path=/; SameSite=Lax
```

Mỗi dòng `Set-Cookie` mô tả **một cookie riêng**; server có thể gửi nhiều dòng. Không nên tự gộp thành một dòng phân tách bằng dấu phẩy: thuộc tính `Expires` cũng có thể chứa dấu phẩy.

| Thành phần | Ý nghĩa chính | Rủi ro khi đặt sai |
|---|---|---|
| `session=abc123` | Tên và giá trị cookie | Backend không nhận ra session hoặc lộ dữ liệu trong giá trị |
| `Domain` | Host/domain mà trình duyệt cho phép gửi cookie | Cookie bị từ chối hoặc gửi tới nhiều subdomain hơn dự định |
| `Path` | Phạm vi đường dẫn mà trình duyệt dùng để gửi cookie | Request đúng ứng dụng không mang cookie, hoặc cookie được gửi quá rộng |
| `Secure` | Chỉ gửi cookie qua kênh được trình duyệt coi là an toàn, thông thường HTTPS | Cookie phiên có thể bị truyền qua HTTP nếu thiếu cờ và không có cơ chế bảo vệ khác |
| `HttpOnly` | Hạn chế truy cập cookie qua JavaScript như `document.cookie` | Cookie nhạy cảm dễ bị script đọc khi thiếu cờ |
| `SameSite=Strict` | Giới hạn mạnh việc gửi cookie trong ngữ cảnh cross-site | Một số luồng đăng nhập/chuyển trang cross-site không hoạt động |
| `SameSite=Lax` | Cho phép một số điều hướng cross-site phù hợp và hạn chế nhiều request cross-site khác | Có thể không phù hợp luồng iframe/cross-site API |
| `SameSite=None` | Cho phép gửi trong ngữ cảnh cross-site khi các điều kiện khác thỏa | Trình duyệt hiện đại thường yêu cầu thêm `Secure` |

### 2.1. `Domain` bị ràng buộc bởi hostname phản hồi

Giả sử người dùng nhận response từ `https://app.example.test`. Cookie có `Domain=app.example.test` thường hợp lệ; cookie có `Domain=backend.internal` thường bị trình duyệt từ chối vì không thuộc miền của host đã gửi response.

Một cookie có `Domain=example.test` có thể có phạm vi rộng hơn, bao gồm các subdomain phù hợp. Điều đó có thể cần thiết với đăng nhập chia sẻ, nhưng cũng tăng bề mặt ảnh hưởng nếu các subdomain khác bị xâm nhập.

Không được dùng tên miền hoàn toàn không liên quan hoặc public suffix như `com` để “chia sẻ cookie giữa mọi site”: trình duyệt áp dụng quy tắc chấp nhận Domain.

### 2.2. Cookie không có `Domain` là host-only

Nếu backend trả:

```http
Set-Cookie: session=abc123; Path=/; HttpOnly
```

thì trình duyệt thường lưu cookie kiểu **host-only**, gắn với hostname thực sự đã gửi response tới client. Đây thường là lựa chọn ít quyền hơn so với đặt Domain cho toàn bộ subdomain.

Điểm cần nhớ: `proxy_cookie_domain` **thay giá trị Domain đang có**; không phải một directive tổng quát để thêm Domain vào cookie thiếu thuộc tính hoặc loại bỏ Domain để tạo host-only. Nếu muốn host-only, ưu tiên sửa ứng dụng để backend không phát hành thuộc tính `Domain`.

### 2.3. `Path` là phạm vi gửi cookie, không phải cơ chế ủy quyền

Một cookie với `Path=/app/` sẽ được trình duyệt gửi tới những URL phù hợp với đường dẫn đó theo quy tắc cookie-path, nhưng không mặc nhiên được gửi tới `/admin/` hay `/api/` nằm ngoài phạm vi.

`Path` không phải ranh giới bảo mật chắc chắn giữa các ứng dụng cùng origin. Tài nguyên nhạy cảm vẫn cần session validation và authorization ở backend.

Ngoài ra, `Path=/api` và `Path=/api/` có thể có phạm vi khác nhau. Không thêm/bỏ dấu `/` cuối một cách tùy ý khi proxy đã rewrite URI.

### 2.4. Các cờ bảo vệ không thay thế nhau

`Secure` hạn chế kênh truyền, `HttpOnly` hạn chế JavaScript đọc cookie, còn `SameSite` tác động đến việc gửi cookie theo ngữ cảnh site. Không cờ nào mã hóa nội dung cookie, bảo vệ hoàn toàn khỏi CSRF hoặc thay thế kiểm tra quyền.

Trong HTTPS thực tế, nên phối hợp chúng với TLS hợp lệ, xác thực/ủy quyền và chính sách session phù hợp. Với `SameSite=None`, nhiều trình duyệt sẽ từ chối cookie nếu thiếu `Secure`. Một số môi trường localhost có ngoại lệ riêng cho cookie Secure; không lấy đó làm tiêu chuẩn triển khai Internet.

## 3. `proxy_cookie_domain`: đổi thuộc tính Domain

Directive được cung cấp bởi HTTP proxy module, với cú pháp:

```nginx
proxy_cookie_domain off;
proxy_cookie_domain domain replacement;
```

Context thường dùng: `http`, HTTP `server` và `location`. Mặc định `off`, tức là không thay Domain từ upstream theo directive này.

Ví dụ:

```nginx
location /app/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_cookie_domain backend.internal app.example.test;
}
```

Nếu upstream trả:

```http
Set-Cookie: session=abc; Domain=backend.internal; Path=/
```

response qua Nginx có thể chứa:

```http
Set-Cookie: session=abc; Domain=app.example.test; Path=/
```

Chỉ `Domain` được thay đổi ở bước này; tên/giá trị cookie, `Path` và các cờ khác giữ nguyên trừ khi được xử lý bởi directive khác.

### 3.1. Đổi domain giúp giải quyết vấn đề nào?

Ví dụ một backend phục vụ tại `http://backend.internal:9000` nhưng public URL là `https://app.example.test`. Ứng dụng backend được cấu hình sẵn `Domain=backend.internal`. Trình duyệt nhận response từ `app.example.test` sẽ không coi `backend.internal` là Domain hợp lệ cho response này. Nginx có thể đổi Domain thành tên public:

```nginx
proxy_cookie_domain backend.internal app.example.test;
```

Kết quả mong muốn là browser chấp nhận Domain phù hợp với public host, **với điều kiện** các chính sách cookie khác cũng thỏa.

### 3.2. Domain trong cookie không chứa scheme hay port

**Đúng:**

```nginx
proxy_cookie_domain backend.internal app.example.test;
```

**Sai về ý nghĩa Domain:**

```nginx
# Không dùng URL hoặc cổng làm cookie Domain:
# proxy_cookie_domain http://backend.internal:9000 https://app.example.test;
```

Cookie Domain không được viết thành `https://app.example.test:443`. Scheme và port thuộc URL/kết nối; không phải thành phần của thuộc tính `Domain`.

### 3.3. Domain có thể chứa biến hoặc regex

Ngoài giá trị chuỗi cố định, directive hỗ trợ biến trong chuỗi thay thế và cú pháp regular expression cho domain, dùng dấu `~` hoặc `~*`. Những rule này phù hợp khi có nhiều hostname, nhưng phải thiết kế để không tạo Domain không thuộc public host.

Ví dụ với biến:

```nginx
proxy_cookie_domain backend.internal $host;
```

Về mặt cú pháp, `$host` có thể được dùng làm giá trị thay thế. Tuy nhiên, **không nên tự động áp dụng cho mọi client Host chưa được giới hạn**, nhất là hệ thống nhiều domain hoặc virtual host mặc định: kết quả Domain có thể không đúng ý định. Tên public cố định hoặc mapping được kiểm soát thường dễ kiểm thử hơn.

Khi có nhiều `proxy_cookie_domain`, Nginx chọn **quy tắc đầu tiên khớp** với thuộc tính Domain trong response. Hãy đặt quy tắc cụ thể trước quy tắc tổng quát và thử các biến thể thực tế của backend.

### 3.4. Khi nào Domain rewrite không giúp được?

- Backend **không gửi `Domain`**: cookie host-only được tạo theo hostname client nhìn thấy; không có Domain để thay.
- Backend gửi Domain không khớp với vế `domain` của directive: không có thay đổi.
- Replacement không phù hợp public hostname: trình duyệt vẫn có thể từ chối.
- Backend hoặc Nginx phát hành cookie `__Host-...` có thuộc tính Domain: cookie dạng `__Host-` phải **không có Domain**; chỉ đổi giá trị Domain là chưa đúng chính sách tên này.

## 4. `proxy_cookie_path`: đổi thuộc tính Path

Cú pháp:

```nginx
proxy_cookie_path off;
proxy_cookie_path path replacement;
```

Context thường dùng: `http`, HTTP `server` và `location`. Mặc định `off`.

Ví dụ ứng dụng ở backend có đường dẫn `/internal/` nhưng public reverse proxy đặt nó dưới `/app/`:

```nginx
location /app/ {
    proxy_pass http://backend;
    proxy_cookie_path /internal/ /app/;
}
```

Backend trả:

```http
Set-Cookie: session=abc; Path=/internal/; HttpOnly
```

Client nhận:

```http
Set-Cookie: session=abc; Path=/app/; HttpOnly
```

Trình duyệt sẽ dùng path mới trong việc lựa chọn có gửi cookie cho request tiếp theo hay không.

### 4.1. Path rewrite độc lập với URI chuyển đến backend

Hai directive sau làm **hai việc khác nhau**:

```nginx
location /app/ {
    proxy_pass http://backend/internal/;
    proxy_cookie_path /internal/ /app/;
}
```

- `proxy_pass http://backend/internal/;` với URI phía sau upstream có thể thay phần prefix `/app/` của request bằng `/internal/` trong trường hợp proxy đơn giản.
- `proxy_cookie_path /internal/ /app/;` thay **thuộc tính Path của cookie trên response**.

Nginx không tự suy rằng path cookie cần đổi chỉ vì đã rewrite request URI. Khi public path và backend path khác nhau, người vận hành phải thiết kế cả routing và cookie policy phù hợp.

Ví dụ flow:

```text
Client:  GET /app/profile
Nginx:  proxy_pass .../internal/  → Backend nhận /internal/profile
Backend: Set-Cookie: sid=abc; Path=/internal/
Nginx:  proxy_cookie_path ...      → Client nhận Path=/app/
```

Một số cấu hình `proxy_pass` đặc biệt với regex, biến, `rewrite ... break` có quy tắc thay URI khác; không áp dụng phép thay prefix trên cho mọi trường hợp.

### 4.2. Đừng dùng Path để giải quyết vấn đề Domain

Nếu browser từ chối cookie vì `Domain=backend.internal`, việc chỉ đổi `Path` không làm cookie hợp lệ. Ngược lại, sửa Domain đúng nhưng giữ Path sai có thể khiến cookie được lưu mà không được gửi khi người dùng truy cập `/app/`.

Có thể cần **cả `proxy_cookie_domain` và `proxy_cookie_path`** trong cùng location.

### 4.3. Tương tự Domain, Path cần thuộc tính đầu vào

Nếu backend không phát hành `Path`, `proxy_cookie_path` không phải công cụ để tự thêm Path mặc định. Trình duyệt sẽ áp dụng quy tắc default-path của cookie; giá trị này có thể khác mong muốn của ứng dụng.

Để đặt rõ `Path=/` cho cookie không có Path, nên sửa cách backend phát hành cookie. Khi dùng cookie đặc biệt `__Host-`, đây còn là yêu cầu bắt buộc.

### 4.4. Regex và thứ tự quy tắc

`proxy_cookie_path` cũng hỗ trợ biểu thức chính quy bắt đầu bằng `~` hoặc `~*` và biến/capture trong replacement. Những trường hợp phức tạp cần kiểm tra nhiều path đầu vào, nhất là dấu `/`, chữ hoa/thường và escape.

Khi khai báo nhiều quy tắc, **quy tắc đầu tiên khớp** được áp dụng. Các cookie có path khác nhau vẫn có thể được phát hành đồng thời; browser có thể giữ nhiều cookie trùng tên nếu Domain/Path khác nhau.

## 5. `proxy_cookie_flags`: thêm, sửa hoặc bỏ cờ cookie

Cú pháp khái quát:

```nginx
proxy_cookie_flags off;
proxy_cookie_flags cookie flags ...;
```

Context: `http`, HTTP `server`, `location`. Directive này xuất hiện từ **Nginx 1.19.3** trong nhánh Nginx tương ứng; với những bản build cũ hơn cần kiểm tra hỗ trợ trước khi sao chép cấu hình.

Ví dụ:

```nginx
location /app/ {
    proxy_pass http://backend;

    proxy_cookie_flags session secure httponly samesite=lax;
}
```

Khi upstream trả cookie tên `session`, Nginx có thể thêm hoặc điều chỉnh thuộc tính để có `Secure`, `HttpOnly` và `SameSite=Lax`.

### 5.1. Các flag thường dùng

| Flag | Tác động lên `Set-Cookie` | Khi nào cân nhắc |
|---|---|---|
| `secure` | Bật `Secure` | Session/auth cookie phục vụ trên HTTPS |
| `httponly` | Bật `HttpOnly` | Cookie phiên không cần JavaScript đọc |
| `samesite=strict` | Đặt `SameSite=Strict` | Muốn hạn chế mạnh cross-site |
| `samesite=lax` | Đặt `SameSite=Lax` | Luồng web thông thường cần cân bằng khả năng sử dụng |
| `samesite=none` | Đặt `SameSite=None` | Luồng cross-site cần gửi cookie; phải xét `Secure` |
| `nosecure` | Bỏ thuộc tính `Secure` | Chỉ dùng khi thật sự có yêu cầu và đã đánh giá rủi ro |
| `nohttponly` | Bỏ thuộc tính `HttpOnly` | Khi JavaScript buộc phải đọc cookie, sau khi đánh giá rủi ro |
| `nosamesite` | Bỏ thuộc tính `SameSite` | Khi cần ứng dụng/browser tự áp dụng chính sách mặc định |

Các flag phủ định thay đổi chính sách bảo mật, nên không dùng chỉ để “làm cookie xuất hiện” khi nguyên nhân thật là Domain/Path sai hoặc HTTPS chưa đúng.

### 5.2. Chọn cookie theo tên

`proxy_cookie_flags` nhận tên cookie hoặc một regex tên cookie. Ví dụ:

```nginx
proxy_cookie_flags session secure httponly samesite=lax;
proxy_cookie_flags ~^auth_ secure httponly samesite=strict;
```

- Cookie tên chính xác `session` nhận nhóm flag thứ nhất.
- Các cookie có tên bắt đầu bằng `auth_` nhận nhóm thứ hai khi không bị quy tắc trước khớp.
- Những cookie khác không bị hai quy tắc này sửa flag.

Khi nhiều quy tắc có thể khớp cùng một cookie, Nginx áp dụng **quy tắc đầu tiên khớp**. Đặt quy tắc cụ thể trước một regex rộng. Kiểm thử với nhiều `Set-Cookie` trong một response để xác nhận cookie nào được thay.

### 5.3. `SameSite=None` phải đi cùng bảo vệ phù hợp

Một cấu hình dùng cho cookie trong iframe hoặc một số API cross-site có thể cần:

```nginx
proxy_cookie_flags cross_site_session secure httponly samesite=none;
```

Nhưng cookie cross-site còn phụ thuộc:

- Response được trình duyệt đánh giá là từ một secure context phù hợp, thường HTTPS.
- Trình duyệt có thể áp dụng chính sách chặn third-party cookies riêng; `SameSite=None` không bảo đảm cookie được lưu/gửi.
- Với `fetch`/XHR cross-origin, client cần cấu hình gửi credentials và server cần CORS phù hợp khi giao thức yêu cầu. Không thể chỉ thêm cookie flag để vượt qua CORS.
- Backend phải kiểm soát CSRF hoặc có cơ chế bảo vệ tương ứng khi cookie được gửi trong nhiều ngữ cảnh.

CORS phân biệt **origin** (scheme/host/port), còn SameSite dựa vào khái niệm **site** của trình duyệt. Hai mô hình có liên quan nhưng không đồng nhất.

### 5.4. Không phải cookie nào cũng nên dùng cùng flag

Ví dụ cookie `session` cần `HttpOnly`, nhưng một cookie `theme` mà frontend cố ý đọc bằng JavaScript có thể không muốn `HttpOnly`. Cookie `csrf_token` cũng cần được thiết kế theo mô hình CSRF của ứng dụng; có trường hợp JavaScript phải đọc một token, có trường hợp không.

Không dùng một regex bắt tất cả cookie rồi bật hoặc tắt mọi flag khi chưa kiểm kê chức năng của từng cookie.

## 6. Kết hợp ba directive trong reverse proxy

Giả sử:

- Public site: `https://app.example.test/app/`.
- Backend nội bộ: `http://127.0.0.1:9000/internal/`.
- Backend trả `Set-Cookie: session=abc; Domain=backend.internal; Path=/internal/; HttpOnly`.
- Yêu cầu: cookie phải được chấp nhận tại public host, gửi cho đường dẫn `/app/` và mang các thuộc tính bảo vệ cơ bản.

Cấu hình minh họa:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/private.key;

        location /app/ {
            proxy_pass http://app_backend/internal/;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_cookie_domain backend.internal app.example.test;
            proxy_cookie_path /internal/ /app/;
            proxy_cookie_flags session secure httponly samesite=lax;
        }
    }
}
```

Trong cấu hình này, các directive được đặt ở **HTTP `location`**, nơi `proxy_pass` thực hiện reverse proxy. Cần có backend thật, DNS/network phù hợp và certificate/key hợp lệ. Đoạn ví dụ không tự thiết lập các điều kiện đó.

Giải thích:

1. Client yêu cầu `/app/login` trên public host.
2. Nginx chuyển URI tới backend `/internal/login` trong trường hợp thay prefix thông thường.
3. Backend phát hành cookie theo domain/path nội bộ.
4. Nginx đổi `Domain` thành `app.example.test`, `Path` thành `/app/` và bật các flag cho cookie tên `session`.
5. Trình duyệt đánh giá response theo chính sách cookie của nó rồi quyết định lưu hay từ chối.
6. Trong request phù hợp tiếp theo, trình duyệt gửi `Cookie: session=abc`; backend vẫn phải xác thực phiên đó.

**Quan trọng:** Cookie chỉ được trình duyệt gửi khi URL, chính sách cookie và trạng thái phiên phù hợp; Nginx không bảo đảm cookie sẽ được gửi chỉ vì đã thêm các thuộc tính.

## 7. Phạm vi khai báo, kế thừa và nhiều quy tắc

Ba directive có thể khai báo tại `http`, `server` hoặc `location`. Ví dụ:

```nginx
http {
    proxy_cookie_flags session secure httponly samesite=lax;

    server {
        listen 8080;

        location /app/ {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Trong trường hợp thông thường, chính sách flag ở `http` có thể được kế thừa xuống `server`/`location` nếu cấp con không khai báo các `proxy_cookie_flags` thay thế.

### 7.1. Quy tắc kế thừa không có nghĩa cộng dồn tự động

Với các nhóm directive `proxy_cookie_domain`, `proxy_cookie_path` và `proxy_cookie_flags`, cấu hình ở cấp trên thường chỉ được kế thừa nếu **không có directive cùng nhóm ở cấp hiện tại**. Ví dụ:

```nginx
http {
    proxy_cookie_flags session secure httponly samesite=lax;

    server {
        listen 8080;

        location /special/ {
            proxy_cookie_flags theme secure samesite=none;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Không nên tự giả định policy `session` tại `http` được cộng thêm vào rule `theme` của `location /special/`. Hãy khai báo lại đầy đủ các rule cần áp dụng ở cấp con nếu muốn một tập chính sách nhất quán.

### 7.2. `off` trong các directive này có nghĩa gì?

`off` tắt việc rewrite **của chính nhóm directive đó** ở cấp tương ứng và có thể dùng để hủy kế thừa:

```nginx
location /legacy/ {
    proxy_cookie_domain off;
    proxy_cookie_path off;
    proxy_cookie_flags off;

    proxy_pass http://127.0.0.1:9000;
}
```

Điều này **không xóa** thuộc tính `Domain`, `Path`, `Secure`, `HttpOnly` hoặc `SameSite` đã được upstream gửi. Nó có nghĩa là Nginx không áp dụng các quy tắc sửa cookie tương ứng của mình cho location này.

Đừng nhầm `proxy_cookie_flags off;` với `proxy_cookie_flags session nosecure nohttponly nosamesite;`. Câu đầu dừng chỉnh sửa flag; câu sau chủ động gỡ flag khỏi cookie phù hợp, có thể làm yếu bảo vệ.

### 7.3. Ưu tiên quy tắc khi có nhiều khai báo

Ví dụ một backend có nhiều Domain/Path hoặc cookie names:

```nginx
location / {
    proxy_pass http://backend;

    proxy_cookie_domain special.backend.internal special.example.test;
    proxy_cookie_domain backend.internal app.example.test;

    proxy_cookie_path /internal/admin/ /admin/;
    proxy_cookie_path /internal/ /app/;

    proxy_cookie_flags session secure httponly samesite=lax;
    proxy_cookie_flags ~^auth_ secure httponly samesite=strict;
}
```

Đặt rule cụ thể trước rule tổng quát. Nginx dùng quy tắc khớp đầu tiên trong mỗi nhóm directive. Các ví dụ thực tế phải xác minh cách rule so khớp chuỗi/regex và đường dẫn backend.

## 8. Cookie prefixes và giới hạn phải xử lý ở backend

Một số trình duyệt dùng tiền tố tên cookie để áp dụng yêu cầu nghiêm ngặt hơn.

| Prefix | Điều kiện phổ biến | Hệ quả khi proxy |
|---|---|---|
| `__Secure-` | Cookie được gửi từ nguồn HTTPS phù hợp và có `Secure` | Cần TLS và cờ `Secure` hợp lệ |
| `__Host-` | Có `Secure`, `Path=/`, **không có `Domain`** và từ nguồn HTTPS phù hợp | Không thể sửa chỉ bằng thay Domain nếu backend đã phát hành Domain |
| `__Http-` / `__Host-Http-` | Một số môi trường hỗ trợ quy tắc prefix bổ sung liên quan `HttpOnly` | Kiểm tra hỗ trợ trình duyệt và chính sách tương ứng |

Nếu ứng dụng gửi:

```http
Set-Cookie: __Host-session=abc; Domain=backend.internal; Path=/internal/; Secure
```

thì cookie không thỏa quy tắc `__Host-`. Thay Domain thành `app.example.test` cũng **không loại bỏ thuộc tính Domain**, và Path vẫn phải bằng `/`. Cách đáng tin cậy là sửa backend phát hành:

```http
Set-Cookie: __Host-session=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

Không dựa vào reverse proxy để vá những cookie có tên hoặc ngữ nghĩa mâu thuẫn với cách browser xác thực prefix.

## 9. Mô hình bảo mật khi Nginx đứng sau proxy TLS khác

Không phải lúc nào Nginx cũng trực tiếp kết thúc HTTPS. Ví dụ:

```text
Browser --HTTPS--> Cloud load balancer --HTTP--> Nginx --HTTP--> Backend
```

Lúc này biến `$scheme` mà Nginx nhìn thấy có thể là `http`, dù public URL của client là HTTPS. Nếu backend dựa vào `X-Forwarded-Proto` để quyết định `Secure` hoặc URL redirect, hệ thống phải có **quy tắc tin cậy header từ proxy phía trước**.

Không lấy một `X-Forwarded-Proto` do client bất kỳ cung cấp làm nguồn sự thật. Proxy tin cậy nên ghi đè hoặc chuẩn hóa các forwarding headers; backend chỉ tin những hop đã được kiểm soát.

Với `proxy_cookie_flags session secure ...;`, Nginx có thể thêm `Secure` vào `Set-Cookie` ngay cả khi hop Nginx → backend hoặc load balancer → Nginx dùng HTTP. Trình duyệt đánh giá cookie dựa trên **response mà nó nhận trên public connection**, nhưng bảo mật của các hop nội bộ vẫn phải được quản lý riêng.

## 10. Bài lab tự chứa: so sánh Set-Cookie trước và sau Nginx

Bài lab dùng **hai HTTP server block trong cùng Nginx**:

- Backend mô phỏng nghe `127.0.0.1:18081` và cố ý gửi cookie với Domain/Path nội bộ.
- Reverse proxy nghe `127.0.0.1:18080`, gọi backend mô phỏng và sửa ba thuộc tính cookie.

Bài lab chỉ nhằm **quan sát response header** trên loopback HTTP. Nó không chứng minh trình duyệt sẽ lưu cookie có `Secure` trên một public HTTP site. Để xác minh việc lưu/gửi cookie thực sự trong browser, cần chạy ứng dụng trên HTTPS và hostname phù hợp.

### 10.1. File cấu hình Nginx mẫu

```nginx
worker_processes 1;

events {
    worker_connections 512;
}

http {
    upstream mock_backend {
        server 127.0.0.1:18081;
    }

    # Backend mô phỏng: cố ý phát hành cookie chưa phù hợp.
    server {
        listen 127.0.0.1:18081;
        server_name backend.internal;
        default_type text/plain;

        location / {
            add_header Set-Cookie
                "session=abc123; Domain=backend.internal; Path=/internal/; HttpOnly"
                always;
            add_header Set-Cookie
                "theme=dark; Path=/; SameSite=Strict"
                always;
            return 200 "mock backend\n";
        }
    }

    # Public reverse proxy mô phỏng.
    server {
        listen 127.0.0.1:18080;
        server_name app.example.test;

        location /app/ {
            proxy_pass http://mock_backend;

            proxy_cookie_domain backend.internal app.example.test;
            proxy_cookie_path /internal/ /app/;
            proxy_cookie_flags session secure httponly samesite=lax;
        }

        location / {
            return 404;
        }
    }
}
```

Đây là cấu hình **đầy đủ** cho một instance thử nghiệm (không phải đoạn dùng để include vào `http` đã tồn tại). Tránh nạp nó đồng thời vào production hoặc một instance Nginx khác đang chiếm các cổng 18080/18081.

### 10.2. Kiểm tra và chạy đúng instance

Giả sử đã lưu file tại `/opt/lab/nginx-cookie.conf`:

```bash
nginx -t -c /opt/lab/nginx-cookie.conf
```

`nginx -t` kiểm tra cấu hình nhưng **không khởi động Nginx**. Cần chạy một instance thử nghiệm với file này, bảo đảm prefix/PID/log riêng khi môi trường đang có Nginx khác. Với một instance đã khởi động và nạp cấu hình hợp lệ, mới thực hiện các lệnh HTTP sau.

Kiểm tra trực tiếp backend:

```bash
curl -i --noproxy '*' http://127.0.0.1:18081/
```

Dự kiến thấy hai dòng `Set-Cookie`, trong đó cookie `session` còn `Domain=backend.internal` và `Path=/internal/`.

Kiểm tra qua proxy, sử dụng hostname mô phỏng:

```bash
curl -i --noproxy '*' \
  --resolve app.example.test:18080:127.0.0.1 \
  http://app.example.test:18080/app/login
```

Dự kiến thấy:

```http
HTTP/1.1 200 OK
Set-Cookie: session=abc123; Domain=app.example.test; Path=/app/; HttpOnly; Secure; SameSite=Lax
Set-Cookie: theme=dark; Path=/; SameSite=Strict

mock backend
```

**Thứ tự và cách trình bày thuộc tính có thể khác** giữa các phiên bản. Điều cần kiểm tra là giá trị có/không của từng thuộc tính và sự khác biệt giữa cookie `session` với cookie `theme`.

Nếu chạy dưới HTTPS thật, sử dụng chứng chỉ/hostname đúng mới có thể tiếp tục thử cookie jar trong browser. Đừng coi `curl -i` như phép thử browser cookie policy: nó chỉ hiển thị header mà server gửi.

### 10.3. Ma trận kiểm tra lab

| Kiểm tra | Kỳ vọng | Điều được chứng minh |
|---|---|---|
| Backend trực tiếp cổng 18081 | `session` có Domain nội bộ, Path nội bộ | Dữ liệu gốc upstream |
| Proxy cổng 18080 | Domain của `session` là `app.example.test` | `proxy_cookie_domain` có hiệu lực |
| Proxy cổng 18080 | Path của `session` là `/app/` | `proxy_cookie_path` có hiệu lực |
| Proxy cổng 18080 | `session` có Secure/HttpOnly/SameSite=Lax | `proxy_cookie_flags` có hiệu lực |
| Proxy cổng 18080 | `theme` giữ Path=/ và SameSite=Strict | Rule theo tên cookie không sửa `theme` |
| `/other` trên proxy | 404 | Chỉ `/app/` được chuyển tiếp trong ví dụ |

### 10.4. Thử bỏ từng directive

Chỉ trong môi trường lab, lần lượt bỏ hoặc tắt một directive rồi kiểm tra lại:

1. Bỏ `proxy_cookie_domain`: Domain của cookie `session` có thể vẫn là `backend.internal`.
2. Bỏ `proxy_cookie_path`: Path có thể vẫn là `/internal/`.
3. Bỏ `proxy_cookie_flags`: Nginx không thêm các flag theo rule đã chỉ định, nhưng các flag đã có sẵn từ backend như `HttpOnly` vẫn còn.

Các phép thử giúp phân biệt tác dụng của từng directive, không phụ thuộc việc trình duyệt có lưu cookie trong môi trường HTTP thử nghiệm hay không.

## 11. Các lỗi thường gặp khi sửa cookie

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Có `Set-Cookie` ở response nhưng browser không lưu | Domain không hợp lệ, SameSite=None thiếu Secure, chính sách third-party, HTTPS hoặc prefix không đúng | Browser DevTools → Network/Cookies và lý do bị từ chối |
| Cookie được lưu nhưng không gửi tới `/app/profile` | Path không bao phủ `/app/`, Domain/Host không đúng, Secure/SameSite không phù hợp | Xem request header `Cookie` và thuộc tính cookie đang lưu |
| `proxy_cookie_domain` không làm gì | Backend không có Domain hoặc giá trị không khớp rule | So sánh `Set-Cookie` upstream và response qua proxy |
| `proxy_cookie_path` không làm gì | Backend thiếu Path hoặc rule không khớp | Ghi raw `Set-Cookie` và kiểm tra dấu `/` cuối |
| `proxy_cookie_flags` bị `unknown directive` | Nginx quá cũ hoặc binary không hỗ trợ tính năng | `nginx -v`, `nginx -V`, tài liệu theo phiên bản |
| Cookie `__Host-` bị browser từ chối | Có Domain, thiếu Secure hoặc Path không phải `/` | Kiểm tra toàn bộ `Set-Cookie`, sửa backend phát hành |
| Cookie đăng nhập không hoạt động sau HTTPS offload | Backend suy sai scheme/host, cookie Secure/SameSite hoặc redirect sai | Kiểm tra header forwarding trên các hop tin cậy |
| Một cookie bị sửa, cookie khác không bị sửa | Rule chỉ khớp tên cookie được chọn hoặc rule ưu tiên trước | Đối chiếu mọi `Set-Cookie` và thứ tự quy tắc |
| Cookie trùng tên, trạng thái đăng nhập không ổn định | Nhiều cookie cùng tên nhưng khác Domain/Path, chính sách backend không đồng nhất | DevTools Application/Cookies, kiểm tra request Cookie |
| Cookie xuất hiện ở tab Network nhưng JavaScript không đọc được | Có `HttpOnly` | Đây có thể là hành vi bảo vệ mong muốn |
| Cookie cross-origin không gửi | `fetch` thiếu credentials, CORS, SameSite/Secure hoặc third-party policy | Kiểm tra cả request, response và browser console |
| Backend trả 502/504 | Sai upstream/timeout, không liên quan trực tiếp đến Domain/Path | Nginx error log, trạng thái backend và `proxy_pass` |

### 11.1. Phân biệt header Nginx gửi với cookie browser đã nhận

Có ba bước khác nhau:

1. Nginx nhận và (có thể) chỉnh sửa `Set-Cookie`.
2. Browser quyết định **chấp nhận và lưu** cookie hay từ chối.
3. Browser quyết định **gửi** cookie nào trong mỗi request tiếp theo.

`curl -i` giúp xác minh bước 1; DevTools ở trình duyệt giúp quan sát bước 2 và 3. Nếu header đã được sửa đúng nhưng browser từ chối, cần xem nguyên nhân bị chặn trong công cụ của browser thay vì sửa lại rule Nginx một cách mù quáng.

### 11.2. Lỗi không nằm ở cookie rewrite

Nếu `proxy_pass` sai và Nginx trả 502, điều tra backend connection, cổng, DNS và timeout. Nếu HTTPS thất bại từ bước TLS handshake, client còn chưa nhận được response `Set-Cookie`; cần sửa certificate, SNI hoặc listener trước.

Nếu server gửi 301 đến hostname khác, cookie có thể thuộc hostname cũ hoặc mới tùy response đã tạo ra; kiểm tra chuỗi redirect thay vì chỉ nhìn URL cuối.

## 12. Kiểm tra cấu hình và logging có kiểm soát

### 12.1. Xác nhận binary và module

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
```

`proxy_cookie_domain`, `proxy_cookie_path` và `proxy_cookie_flags` thuộc HTTP proxy module; sự có mặt của các directive và cú pháp cụ thể có thể phụ thuộc phiên bản. Nếu `nginx -t` báo `unknown directive "proxy_cookie_flags"`, trước tiên đối chiếu phiên bản Nginx và binary đang được service sử dụng.

`nginx -V` có thể cho biết cách binary được build, nhưng không thay thế việc kiểm tra cấu hình thực tế và response runtime. Khi service dùng file chính khác với đường dẫn mặc định, kiểm tra tham số `-c`/`-p` hoặc cách khởi động container.

### 12.2. Kiểm tra đúng phạm vi `location`

Các directive trong `location /app/` không tự áp dụng cho response đi qua `location /api/`. Nginx có thể thay đổi location sau `rewrite ... last`, `try_files`, `error_page` hoặc các internal redirect khác. Khi route đang xử lý cuối khác route ban đầu, cần kiểm tra chính sách cookie được áp dụng tại handler/proxy nào.

Nên dùng `nginx -T` khi cần rà soát các file include và cấu hình hiệu lực, sau khi cân nhắc rằng output có thể chứa các dữ liệu nhạy cảm.

### 12.3. Không ghi giá trị session cookie vào log tùy tiện

Access log thông thường có thể ghi URI và status. Ghi toàn bộ `Cookie` hoặc `Set-Cookie` có thể làm lộ session token hoặc dữ liệu người dùng. Khi chẩn đoán, ưu tiên:

- Dùng cookie giả trong môi trường thử nghiệm.
- Xem response header cục bộ bằng `curl -i` hoặc DevTools.
- Che các giá trị session trước khi chia sẻ log/chụp màn hình.
- Chỉ bật logging header chi tiết khi có mục đích, quyền truy cập và thời gian lưu phù hợp.

`$upstream_http_set_cookie` và `$sent_http_set_cookie` có thể hỗ trợ điều tra trong một số tình huống, nhưng việc có nhiều header `Set-Cookie` và chính sách bảo mật khiến chúng không phù hợp làm log mặc định cho production. Khi cần so sánh, kiểm tra raw headers ở cả upstream và proxy sẽ rõ hơn.

### 12.4. Quy trình xử lý một lỗi cookie

1. Ghi lại public URL có **scheme, host, path** và request method.
2. Chụp response `Set-Cookie` từ backend bằng công cụ nội bộ an toàn.
3. So sánh `Set-Cookie` qua Nginx sau khi áp dụng các directive.
4. Xác nhận các rule Domain/Path/flags đúng tên cookie và đúng location.
5. Kiểm tra trình duyệt đã **lưu** cookie hay chưa; nếu chưa, đọc lý do bị từ chối.
6. Gửi request đến đường dẫn cần đăng nhập, kiểm tra browser có thêm request header `Cookie` hay không.
7. Nếu Cookie có mặt nhưng backend vẫn coi chưa đăng nhập, kiểm tra session store, khóa ký, cân bằng tải hoặc cấu hình xác thực backend.
8. Xác minh mọi thay đổi bằng `nginx -t`, reload đúng instance và thử lại các bước trước khi triển khai rộng.

## 13. Cookie, cache và load balancing

Trong hệ thống có nhiều backend, cookie có thể được dùng để nhận diện session, nhưng **cookie rewrite không tự tạo session affinity** hoặc chia sẻ session giữa các server.

Ví dụ:

```nginx
upstream app_backend {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
```

Nginx cân bằng request giữa hai backend theo cơ chế đang cấu hình. Nếu session chỉ được lưu cục bộ trên một backend, request tiếp theo đến server khác có thể mất trạng thái đăng nhập dù cookie Domain/Path/flags hoàn toàn đúng. Cần cân nhắc shared session store, stateless session hoặc cơ chế định tuyến phiên được hỗ trợ và phù hợp.

Với cache HTTP, dữ liệu gắn với người dùng hoặc response có `Set-Cookie` phải được xử lý thận trọng. Nginx HTTP proxy cache theo mặc định có những quy tắc tránh cache response mang `Set-Cookie`, nhưng cấu hình như `proxy_ignore_headers` hoặc các thay đổi cache khác có thể làm khác hành vi. Không cố cache response cá nhân chỉ vì đã thêm `Secure`/`HttpOnly`. Cookie flags không biến response thành dữ liệu an toàn để chia sẻ qua cache.

## 14. Liên hệ WebSocket và gRPC

WebSocket có thể bắt đầu bằng một HTTP handshake rồi chuyển sang kết nối hai chiều. Cookie có thể được gửi trong handshake nếu browser cho phép. Các directive cookie rewrite ở đây xử lý **response `Set-Cookie` từ HTTP upstream theo cơ chế proxy HTTP**; chúng không phải công cụ để sửa mọi frame WebSocket sau khi upgrade.

Với gRPC, Nginx sử dụng cơ chế và directive proxy giao thức khác (như `grpc_pass`). Không tự suy rằng các directive `proxy_cookie_*` sẽ áp dụng cho gRPC response như khi dùng `proxy_pass`. Muốn quản lý metadata/session của gRPC, phải đánh giá giao thức, client và module hỗ trợ cụ thể.

Chính sách cookie được trình duyệt quyết định theo URL/giao thức mà trình duyệt thấy, không chỉ theo cấu hình TCP giữa Nginx và backend.

## 15. Bài tập vận dụng

### Bài 1. Chọn directive đúng

Backend trả:

```http
Set-Cookie: sid=xyz; Domain=api.internal; Path=/v1/; HttpOnly
```

Public URL là `https://gateway.example.test/api/`. Muốn sửa Domain thành `gateway.example.test`, Path thành `/api/` và thêm `Secure`, `SameSite=Lax`, cấu hình nào cần có?

**Đáp án:**

```nginx
proxy_cookie_domain api.internal gateway.example.test;
proxy_cookie_path /v1/ /api/;
proxy_cookie_flags sid secure httponly samesite=lax;
```

Cần đặt các directive ở context proxy HTTP phù hợp và kiểm tra header backend thật có đúng giá trị ban đầu hay không.

### Bài 2. Cookie host-only

Backend trả:

```http
Set-Cookie: sid=xyz; Path=/; Secure; HttpOnly
```

**Câu hỏi:** Có nên thêm `proxy_cookie_domain internal.example public.example.test;` để cookie được lưu trên public host?

**Đáp án:** Không cần. Backend không gửi Domain, nên trình duyệt áp dụng cơ chế host-only theo host của response mà nó nhìn thấy. Directive đổi Domain không có thuộc tính đầu vào để sửa.

### Bài 3. SameSite=None

```nginx
proxy_cookie_flags session httponly samesite=none;
```

**Câu hỏi:** Tại sao browser có thể từ chối cookie dù header hiển thị?

**Đáp án:** Nhiều browser hiện đại yêu cầu `SameSite=None` đi cùng `Secure` và HTTPS phù hợp; ngoài ra còn chính sách chặn third-party cookies và yêu cầu CORS/credentials trong trường hợp cross-origin.

### Bài 4. Phạm vi Path

Backend phát hành `Path=/internal/` nhưng người dùng truy cập `/app/profile` qua reverse proxy. Cookie có thể được lưu nhưng request tiếp theo thiếu Cookie. Nên kiểm tra gì?

**Đáp án:** So sánh request URL với `Path` đã lưu, kiểm tra `proxy_cookie_path /internal/ /app/;`, sau đó kiểm tra Domain, Secure, SameSite và location hiệu lực.

### Bài 5. Cookie có prefix `__Host-`

Backend trả:

```http
Set-Cookie: __Host-sid=abc; Domain=backend.internal; Path=/internal/; Secure; HttpOnly
```

**Câu hỏi:** Chỉ dùng `proxy_cookie_domain` và `proxy_cookie_path` có bảo đảm cookie hợp lệ không?

**Đáp án:** Không. Cookie `__Host-` không được có Domain, bắt buộc `Path=/` và `Secure` từ nguồn HTTPS phù hợp. Cần sửa backend phát hành cookie đúng các yêu cầu đó.

### Bài 6. `off` có xóa flag không?

**Câu hỏi:** Nếu upstream trả `Set-Cookie: session=abc; Secure; HttpOnly`, đặt `proxy_cookie_flags off;` có xóa hai flag không?

**Đáp án:** Không. `off` dừng quy tắc chỉnh flag của Nginx, không xóa các flag upstream gửi. Muốn chủ động gỡ có các flag phủ định, nhưng phải đánh giá rủi ro bảo mật trước.

### Bài 7. Hai cookie cùng tên

**Câu hỏi:** Browser có thể giữ cả `sid` với `Path=/` và `sid` với `Path=/app/` không?

**Đáp án:** Có thể. Phạm vi lưu cookie liên quan đến tên, Domain/host và Path. Nếu nhiều cookie cùng tên được gửi vào một request, backend cần xử lý cẩn thận; sửa path vô tình có thể làm xuất hiện trạng thái khó hiểu.

### Bài 8. Cookie và cân bằng tải

**Câu hỏi:** Vì sao đăng nhập vẫn mất sau khi đã sửa đúng Domain, Path và flags khi có hai backend?

**Đáp án:** Có thể backend lưu session cục bộ và request được cân bằng đến backend khác. Cần kiểm tra session store, khóa ký, stateless session hoặc cách giữ phiên phù hợp. Ba directive trong bài không cung cấp cơ chế session affinity.

## 16. Checklist triển khai

Trước khi hoàn thành một thay đổi cookie tại reverse proxy, hãy xác minh:

1. **Nguồn:** backend nào tạo `Set-Cookie`, cho endpoint nào và trong `location` nào?
2. **Public host:** Domain mới có phù hợp hostname mà browser thực sự truy cập không?
3. **Path:** path sau proxy có đúng tuyến public và có dấu `/` phù hợp không?
4. **Cookie name:** `proxy_cookie_flags` khớp đúng cookie cần sửa hay một regex quá rộng?
5. **TLS:** public connection có HTTPS hợp lệ? Nếu `SameSite=None`, có `Secure` và các điều kiện browser cần không?
6. **Host-only/prefix:** cookie có thuộc loại `__Host-` hoặc `__Secure-` cần backend thay đổi cách phát hành không?
7. **Kế thừa:** rule ở `http`/`server` có bị rule cùng nhóm ở `location` ghi đè không?
8. **Nhiều Set-Cookie:** từng cookie có được xử lý đúng? Cookie cá nhân có bị cache ngoài ý muốn không?
9. **Kiểm thử:** header upstream và proxy đã được đối chiếu; browser đã lưu cookie và gửi lại trong request phù hợp?
10. **Backend:** session validation, CORS, CSRF, auth và load balancing vẫn hoạt động đúng?
11. **Bảo mật:** token/cookie có bị ghi vào log hoặc chia sẻ ra ngoài không?
12. **Triển khai:** `nginx -t` thành công, nạp đúng instance, kiểm tra lại response và login flow?

## 17. Tổng kết

`proxy_cookie_domain` sửa **thuộc tính Domain**, `proxy_cookie_path` sửa **thuộc tính Path**, còn `proxy_cookie_flags` đặt hoặc gỡ những **flag của cookie** do HTTP backend gửi qua Nginx. Ba directive giúp giữ cho `Set-Cookie` phù hợp public URL sau reverse proxy mà không cần sửa mọi backend ngay lập tức.

Chúng hoạt động trong phạm vi **response header** và tuân theo context, thứ tự rule và quy tắc kế thừa của Nginx. Khi cookie vẫn không hoạt động, cần kiểm tra cả browser policy, TLS, Host/Path, CORS, phiên đăng nhập và backend. Sửa cookie header đúng là một bước của hệ thống xác thực đáng tin cậy, không phải thay thế cho xác thực/ủy quyền.

## Tài liệu tham khảo

- [NGINX — ngx_http_proxy_module: proxy_cookie_domain](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cookie_domain)
- [NGINX — ngx_http_proxy_module: proxy_cookie_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cookie_path)
- [NGINX — ngx_http_proxy_module: proxy_cookie_flags](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cookie_flags)
- [MDN — Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies)
