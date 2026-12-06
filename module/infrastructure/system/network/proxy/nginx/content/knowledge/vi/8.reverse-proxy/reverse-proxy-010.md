# Dùng proxy_redirect để xử lý Location và Refresh từ upstream

Một Nginx reverse proxy đứng trước ứng dụng có thể nhận phản hồi như sau từ backend:

```http
HTTP/1.1 302 Found
Location: http://backend.internal:9000/login
```

Nếu Nginx trả nguyên header `Location` này cho trình duyệt, người dùng bị chuyển tới tên máy nội bộ `backend.internal`, có thể không truy cập được và làm lộ cấu trúc mạng. Một tình huống khác là ứng dụng được xuất bản ở `https://app.example.test/portal/` nhưng backend chỉ biết đường dẫn `/`; nó trả `Location: /login`, làm trình duyệt rời khỏi tiền tố `/portal/`. Đôi khi backend không trả HTTP 3xx mà dùng header `Refresh` để yêu cầu chuyển trang sau vài giây.

Directive **`proxy_redirect`** của Nginx giải quyết một phần quan trọng của các vấn đề này: **chỉnh sửa các URL trong header `Location` và `Refresh` của response do HTTP upstream gửi về**. Nó không phải directive chuyển hướng request đi tới backend, cũng không phải công cụ viết lại mọi URL trong HTML.

Bài học thuộc chương **Reverse proxy** của module **`NETWORK_PROXY_NGINX`**. Module tập trung vào cấu hình Nginx làm web server và reverse proxy, virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và xử lý lỗi trước backend. Chủ đề này giúp duy trì URL công khai chính xác khi Nginx đứng trước nhiều ứng dụng, phía sau TLS terminator hoặc xuất bản backend dưới một path prefix.

Sau bài này, bạn có thể:

- Nhận biết redirect do **Nginx tự tạo** và redirect do **upstream HTTP tạo**.
- Viết `proxy_redirect` với quy tắc **tường minh**, `default`, `off` và **regex**.
- Dự đoán kết quả xử lý `Location` và `Refresh`, kể cả khi nhiều quy tắc cùng có thể khớp.
- Hiểu tác động của `location`, phần URI trong `proxy_pass` và path prefix công khai.
- Tránh đưa scheme, host, port nội bộ hoặc hostname chưa được tin cậy vào URL chuyển hướng.
- Kiểm chứng kết quả bằng `curl`, access log, `nginx -t`, `nginx -T` và một upstream lab.

## 1. Đặt proxy_redirect đúng vị trí trong luồng request/response

Xét hệ thống:

```mermaid
sequenceDiagram
    participant C as Trình duyệt
    participant N as Nginx reverse proxy
    participant B as Backend ứng dụng
    C->>N: GET /portal/start
    N->>B: GET /start (proxy_pass thay prefix)
    B-->>N: 302 Location: http://backend.internal:9000/login
    Note over N: proxy_redirect biến đổi Location
    N-->>C: 302 Location: https://app.example.test/portal/login
    C->>N: GET /portal/login
```

Nginx có thể thay URL của backend bằng URL mà trình duyệt thực sự truy cập được. Điểm cần phân biệt:

| Cơ chế | Tác động lên đâu? | Mục đích điển hình |
| --- | --- | --- |
| `proxy_pass` | **Request** Nginx gửi đến HTTP backend | Chọn upstream và có thể đổi URI gửi upstream |
| `proxy_set_header` | **Request header** gửi tới backend | Chuyển Host, thông tin protocol/client và request ID |
| `proxy_redirect` | **Response header `Location`/`Refresh`** từ HTTP backend | Viết lại URL chuyển hướng trước khi Nginx trả client |
| `return 301/302/307/308` | Response do **Nginx tự tạo** | Chuyển hướng ngay tại Nginx, không cần backend |
| `rewrite ... redirect/permanent` | Response do **Nginx tự tạo** từ quy tắc URI | Chuyển hướng URL theo regex ở Nginx |
| `proxy_cookie_domain`/`proxy_cookie_path` | Header `Set-Cookie` từ upstream | Chỉnh Domain/Path của cookie, không phải `Location` |

`proxy_redirect` thuộc **ngx_http_proxy_module** và liên quan đến response của request đi qua `proxy_pass`. Đừng áp dụng cùng cách suy luận cho `grpc_pass`, `fastcgi_pass` hay proxy TCP/UDP qua module `stream`: các cơ chế đó có ngữ nghĩa/protocol và directive khác.

Một phản hồi HTTP 201 cũng có thể chứa `Location`, và header `Refresh` có thể xuất hiện với 200. Vì vậy không nên nghĩ rằng `proxy_redirect` chỉ tồn tại cho response có status 301/302; nó làm việc với các **header thích hợp trên response proxy**, không phải chỉ thay status code.

## 2. Location và Refresh mang thông tin gì?

### 2.1. Location trong HTTP redirect

Backend có thể trả:

```http
HTTP/1.1 302 Found
Location: http://backend.internal:9000/login
```

hoặc:

```http
HTTP/1.1 307 Temporary Redirect
Location: /login
```

Hai dạng này khác nhau:

- **URL tuyệt đối** (`http://backend.internal:9000/login`) chỉ rõ scheme, hostname, port và path.
- **Đường dẫn tương đối theo origin** (`/login`) không chỉ rõ scheme/hostname/port; trình duyệt giải nó theo origin công khai của URL đang truy cập.
- Có những dạng tham chiếu tương đối khác như `../login`, `login` hoặc `//other.example/login`. Phải phân tích chính xác, không coi mọi dạng đều bắt đầu bằng dấu `/` và không coi `//host` là đường dẫn nội bộ thông thường.

Khi proxy ứng dụng ở root của domain, `Location: /login` thường đã đúng. Nhưng nếu client đang truy cập `https://app.example.test/portal/start`, `/login` sẽ dẫn tới **`https://app.example.test/login`**, không phải `/portal/login`.

### 2.2. Refresh không phải HTML meta refresh

Backend có thể trả:

```http
HTTP/1.1 200 OK
Refresh: 5; url=http://backend.internal:9000/login
Content-Type: text/html
```

Header `Refresh` này yêu cầu client có hỗ trợ cơ chế đó mở URL sau thời gian chỉ định. `proxy_redirect` có thể biến đổi phần URL trong header, ví dụ thành `https://app.example.test/portal/login`, mà không cần thay nội dung HTML.

Phân biệt:

| Nội dung backend trả về | `proxy_redirect` xử lý? |
| --- | --- |
| `Location: http://backend.internal:9000/login` | Có thể, khi khớp quy tắc |
| `Refresh: 5; url=http://backend.internal:9000/login` | Có thể, khi khớp quy tắc |
| `Location: /login` | Chỉ khi có quy tắc phù hợp với dạng relative này; đừng giả định mặc nhiên sửa |
| `<meta http-equiv="refresh" ...>` trong body HTML | **Không** |
| `window.location = "http://backend.internal/..."` trong JavaScript | **Không** |
| URL trong JSON, HTML `href`, CSS hoặc API payload | **Không** |
| `Set-Cookie: Domain=backend.internal; Path=/` | **Không**; dùng xử lý cookie riêng nếu cần |

Header `Refresh` không phải cơ chế thay thế lý tưởng cho HTTP 3xx trong mọi ứng dụng và trình duyệt. Nếu kiểm soát backend, thường nên sử dụng HTTP status/`Location` phù hợp cho một redirect HTTP thông thường. Dù vậy, reverse proxy vẫn cần biết cách xử lý header Refresh khi ứng dụng cũ phụ thuộc vào nó.

### 2.3. Mã redirect vẫn do ứng dụng hoặc Nginx quyết định

Các status 301/302/303/307/308 không được `proxy_redirect` tự đổi sang status khác. `proxy_redirect` đổi **giá trị header chứa URL**, không chuyển 302 thành 301 hay biến 200 Refresh thành 302.

- 301/308 nói về chuyển hướng vĩnh viễn và có thể bị cache.
- 302/307 thường dùng khi redirect tạm thời.
- 307/308 giữ phương thức HTTP và body theo ngữ nghĩa redirect; 301/302 có lịch sử client chuyển POST sang GET.
- Redirect sang host khác cần cân nhắc cookie, credentials, authorization và chính sách ứng dụng.

## 3. Cú pháp và các chế độ proxy_redirect

Cú pháp khái quát:

```nginx
proxy_redirect default;
proxy_redirect off;
proxy_redirect <redirect> <replacement>;
```

Directive có thể đặt tại các context **`http`, `server` hoặc `location`** phù hợp của HTTP module.

| Dạng | Tác dụng | Khi nên dùng |
| --- | --- | --- |
| `proxy_redirect default;` | Tính quy tắc thay thế dựa trên `location` và `proxy_pass` | URI upstream được ánh xạ đơn giản và URL public cùng scheme/host phù hợp với cách Nginx dựng |
| `proxy_redirect http://internal/ https://public/;` | Thay URL khớp mẫu đầu bằng mẫu sau | Khi muốn origin public tường minh, ví dụ TLS offload hoặc port public khác port nội bộ |
| `proxy_redirect ~^regex replacement;` | Khớp bằng regex, có thể dùng capture | Nhiều hostname upstream hoặc URL cần nhận diện theo mẫu |
| `proxy_redirect off;` | Tắt rewriting và hủy hiệu lực các quy tắc kế thừa | Muốn giữ nguyên Location/Refresh upstream hoặc ứng dụng đã phát URL đúng |

**Quy tắc quan trọng:** nếu **nhiều `proxy_redirect`** trong bộ quy tắc hiệu lực cùng khớp một header, Nginx dùng **quy tắc khớp đầu tiên**. Đừng viết regex quá rộng lên trước một quy tắc chuyên biệt rồi chờ Nginx chọn quy tắc “cụ thể hơn”.

Các quy tắc không khớp không có nghĩa Nginx trả lỗi. Header `Location`/`Refresh` thường được chuyển tiếp với giá trị gốc khi không có thay thế phù hợp, trừ các cơ chế xử lý header khác.

## 4. Cách dùng tường minh: đổi host nội bộ sang origin công khai

Giả sử:

```text
URL client truy cập: https://app.example.test/login
Backend upstream:     http://backend.internal:9000
Backend trả Location: http://backend.internal:9000/signin
URL client cần nhận:  https://app.example.test/signin
```

Quy tắc:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_pass http://backend.internal:9000;

        proxy_redirect http://backend.internal:9000/
                       https://app.example.test/;
    }
}
```

Khi backend trả:

```http
Location: http://backend.internal:9000/signin?next=/dashboard
```

Nginx có thể gửi:

```http
Location: https://app.example.test/signin?next=/dashboard
```

Trong ví dụ này, phần `/signin?next=/dashboard` được giữ sau tiền tố đã được thay. Không cần đoán public origin từ `$scheme`, `$host` hay `$server_port` của Nginx đang nhận HTTP nội bộ.

### 4.1. Khớp cả scheme, host, port và dấu slash

Mẫu `http://backend.internal:9000/` không đồng nghĩa tất cả những dạng sau:

```text
http://backend.internal:9000/login       ← mẫu ở trên nhận
http://backend.internal/login            ← thiếu :9000, không cùng mẫu
https://backend.internal:9000/login      ← khác scheme
http://other-backend.internal:9000/login ← khác hostname
/login                                   ← relative Location, không cùng mẫu
```

Khi backend phát nhiều dạng khác nhau, phải xác định nguyên nhân và lựa chọn **một tập quy tắc có chủ đích**. Không nên tạo regex quá rộng để thay mọi URL có chữ “backend” trong đó, vì có thể vô tình sửa URL ngoài hệ thống.

### 4.2. Sửa path prefix khi public URL khác URI nội bộ

Giả sử người dùng nhìn thấy:

```text
https://app.example.test/portal/login
```

nhưng backend chạy dưới root `/` và trả `Location: http://backend.internal:9000/login`. Nginx có:

```nginx
location /portal/ {
    # /portal/start  →  /start ở upstream trong trường hợp thông thường
    proxy_pass http://backend.internal:9000/;

    # Backend /login  →  public /portal/login
    proxy_redirect http://backend.internal:9000/
                   https://app.example.test/portal/;
}
```

Đường đi:

```mermaid
flowchart LR
    C["Client<br/>/portal/start"] --> N["Nginx<br/>location /portal/"]
    N -->|"proxy_pass có URI /"| B["Backend<br/>/start"]
    B -->|"Location: http://backend.internal:9000/login"| N
    N -->|"proxy_redirect"| C2["Client<br/>Location: https://app.example.test/portal/login"]
```

Hai quy tắc là **hai việc riêng**:

1. `proxy_pass http://backend.internal:9000/;` có URI phần `/` và thay prefix `/portal/` của request khi gửi upstream trong trường hợp location prefix thông thường.
2. `proxy_redirect ... https://app.example.test/portal/;` viết lại URL trong **response header** để client quay về đúng public namespace.

Nếu backend trả `Location: /login`, quy tắc chỉ khớp `http://backend.internal:9000/` **không đủ** để tự thêm `/portal`. Cần cấu hình backend theo public base path hoặc thêm một quy tắc relative được kiểm soát.

## 5. proxy_redirect default: tiện lợi nhưng cần hiểu cách suy ra URL

`proxy_redirect default;` lấy thông tin từ `location` và `proxy_pass` để tính phép thay thế. Ví dụ trong tài liệu Nginx, hai cấu hình sau có ý nghĩa thay thế tương đương đối với mapping liên quan:

```nginx
location /one/ {
    proxy_pass http://upstream:9000/two/;
    proxy_redirect default;
}
```

Về ý tưởng tương đương:

```nginx
location /one/ {
    proxy_pass http://upstream:9000/two/;
    proxy_redirect http://upstream:9000/two/ /one/;
}
```

Khi upstream phát `Location: http://upstream:9000/two/login`, Nginx tính cách biến đổi URL về prefix phía proxy tương ứng với `/one/login`.

**Không nên diễn giải ví dụ thành lời hứa rằng `default` sẽ luôn tạo `https://public-domain/...`.** Khi replacement không ghi rõ server name, Nginx có thể tự dựng một absolute URL bằng thông tin của virtual server và chặng kết nối, chịu ảnh hưởng các directive liên quan tới redirect. Nếu Nginx ở sau TLS terminator mà chỉ thấy HTTP :8080, URL dựng tự động có thể không đúng scheme hoặc port mà browser cần.

### 5.1. Khi nào default phù hợp?

Dùng `default` khi:

- Host, scheme, port và đường dẫn public được Nginx suy ra đúng trong topology đang chạy.
- Mapping `location` ↔ URI của `proxy_pass` đơn giản, dễ đọc.
- Bạn đã kiểm tra header `Location`/`Refresh` thực nhận từ backend và kết quả trên client.

Chọn quy tắc **tường minh** khi:

- TLS bị kết thúc ở CDN/load balancer trước Nginx và Nginx nhận HTTP nội bộ.
- Public host khác `server_name`, có nhiều alias hoặc port public khác.
- Backend publish dưới một prefix khác và cần trả URL public không thể tự suy ra chắc chắn.
- Cần tránh để Host header không được kiểm soát tham gia tạo redirect.

### 5.2. Một giới hạn quan trọng của default

Khi `proxy_pass` sử dụng **biến**, `proxy_redirect default;` không được hỗ trợ theo giới hạn của directive:

```nginx
# Ví dụ không hợp lệ; chỉ để minh họa:
# location /api/ {
#     set $target http://127.0.0.1:9000;
#     proxy_pass $target;
#     proxy_redirect default;
# }
```

Nếu routing upstream cần biến, thiết kế quy tắc `proxy_redirect` riêng theo những URL upstream thực sự phát và chạy `nginx -t` để xác nhận. Đừng dựa vào suy đoán từ một `proxy_pass` động.

## 6. proxy_redirect off: giữ nguyên upstream hoặc vô hiệu rule kế thừa

Có trường hợp backend đã biết chính xác public origin, trả `Location: https://app.example.test/login`. Lúc đó không cần ép thêm một phép biến đổi. Ví dụ:

```nginx
location /already-correct/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_redirect off;
}
```

`off` tắt rewriting của `proxy_redirect` cho context này. Nó cũng là cách rõ ràng để **hủy tác dụng các rule `proxy_redirect` được kế thừa từ context cha**.

Ví dụ tổ chức:

```nginx
http {
    # Quy tắc chung cho các backend cũ trả về host legacy.
    proxy_redirect http://legacy.internal/ https://app.example.test/;

    server {
        listen 8080;
        server_name app.example.test;

        location /legacy/ {
            proxy_pass http://legacy.internal;
            # Không khai báo proxy_redirect ở đây:
            # có thể kế thừa quy tắc từ http.
        }

        location /external/ {
            proxy_pass http://127.0.0.1:9000;

            # Ứng dụng đã quản lý redirect đúng; không dùng rule cha.
            proxy_redirect off;
        }
    }
}
```

Ngược lại, nếu **location tự khai báo một tập `proxy_redirect` mới**, không nên giả định mọi rule của cha được tự động cộng vào tập mới. Tổ chức các rule cần dùng tại đúng context hoặc include snippet phù hợp.

`off` **không** có nghĩa “chặn redirect”: upstream vẫn có thể trả 301/302 và `Location`, chỉ là Nginx không sửa chúng bằng `proxy_redirect`. Nếu mục tiêu là **ngăn** client truy cập một URL hoặc chặn redirect tới domain độc hại, phải dùng chính sách validation/ứng dụng phù hợp; đừng coi `off` là một rule bảo mật.

## 7. Nhiều quy tắc: thứ tự khớp, regex và capture

Một backend cũ có thể trả Location từ nhiều node:

```text
http://api-a.internal:9001/login
http://api-b.internal:9002/login
http://legacy.internal/v1/help
https://docs.example.test/help
```

Bạn chỉ muốn thay những URL nội bộ thuộc dịch vụ mình sở hữu, giữ nguyên URL ngoài như `https://docs.example.test/help`.

### 7.1. Nhiều rule literal

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_redirect http://api-a.internal:9001/
                   https://app.example.test/api/;

    proxy_redirect http://api-b.internal:9002/
                   https://app.example.test/api/;
}
```

Nginx thử các rule đã khai báo; rule đầu tiên khớp sẽ được áp dụng. Với URL không khớp cả hai, `proxy_redirect` không tự sửa nó.

### 7.2. Regex cho nhóm hostname có quy luật

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_redirect ~^http://api-(a|b)\.internal:900[12](/.*)$
                   https://app.example.test/api$2;
}
```

Ví dụ:

```text
Location upstream: http://api-b.internal:9002/users?view=short
Location public:   https://app.example.test/api/users?view=short
```

Giải thích:

- `~` bật regex phân biệt hoa/thường; `~*` dùng khi có lý do cần regex không phân biệt chữ hoa/thường.
- `^` và `$` giúp khống chế toàn bộ URL, tránh sửa nhầm chuỗi nằm giữa một URL khác.
- `\.` khớp dấu chấm thực trong hostname; dấu chấm không escape sẽ khớp rộng hơn dự định.
- `(a|b)` là nhóm capture số 1, `(/.*)` là capture số 2.
- `$2` trong replacement đưa đường dẫn sau host vào URL công khai.

Regex ví dụ chỉ hợp lệ cho hai nhóm host/port nêu trên. Nếu cần kiểm soát chặt host-port pairing (api-a chỉ 9001, api-b chỉ 9002), hãy dùng **hai rule literal** thay vì regex `900[12]` cho phép mọi tổ hợp. Điều này quan trọng khi một backend có thể trả URL từ hệ thống khác không được phép chỉnh sửa.

### 7.3. Quy tắc hẹp phải đứng trước quy tắc rộng

```nginx
location / {
    proxy_pass http://127.0.0.1:9000;

    # Rule chuyên biệt
    proxy_redirect http://legacy.internal/private/
                   https://app.example.test/protected/;

    # Rule tổng quát
    proxy_redirect http://legacy.internal/
                   https://app.example.test/;
}
```

Với `Location: http://legacy.internal/private/report`, hai rule đều có thể khớp phần đầu, nhưng **rule đầu tiên** thắng. Nếu đảo chúng, URL có thể thành `https://app.example.test/private/report` thay vì `.../protected/report`.

Không có thuật toán “regex dài nhất thắng” trong danh sách `proxy_redirect`. Với nhiều rule, hãy lập bảng URL input/output và kiểm tra thứ tự như đang viết một bộ router riêng cho header.

### 7.4. Biến trong redirect/replacement

`proxy_redirect` có thể hỗ trợ biến trong các tham số phù hợp; tuy nhiên cần phân biệt **biến Nginx** với **capture regex** và kiểm soát nguồn dữ liệu.

Ví dụ kỹ thuật:

```nginx
# Chỉ an toàn khi public_origin được xác định từ cấu hình đáng tin/allowlist.
proxy_redirect http://backend.internal:9000/ $public_origin/;
```

Đoạn trên **chưa phải cấu hình chạy độc lập**: `$public_origin` phải được tạo tại context thích hợp, ví dụ bằng `map` theo một tập hostname được chấp nhận. Không lấy trực tiếp `$http_host` hoặc `$http_x_forwarded_host` chưa kiểm chứng làm public origin.

Nếu backend trả Location có hostname động tùy ý, không nên dùng một regex `~^https?://(.+)$` để biến đổi mọi URL: bạn có nguy cơ chiếm và sửa cả redirect hợp lệ sang dịch vụ bên thứ ba.

## 8. Sửa relative Location khi ứng dụng được mount dưới path prefix

Đây là tình huống thường làm `proxy_redirect default` không giải quyết đúng mọi trường hợp. Mô hình:

```text
URL public:       https://app.example.test/portal/start
URI backend:      /start
Response backend: Location: /login
URL cần có:       https://app.example.test/portal/login
URL sai nếu giữ:  https://app.example.test/login
```

Nếu backend không thể cấu hình base path công khai, có thể đặt rule chỉ sửa **những relative Location cụ thể đã biết**.

```nginx
location /portal/ {
    proxy_pass http://backend.internal:9000/;

    # Absolute URL do backend cũ tạo.
    proxy_redirect http://backend.internal:9000/
                   https://app.example.test/portal/;

    # Chỉ các relative endpoint được phép trong ví dụ này.
    proxy_redirect ~^/(login|logout|account)(/.*)?$
                   https://app.example.test/portal/$1$2;
}
```

Khi backend gửi `Location: /login`, regex thứ hai khớp và cho URL `https://app.example.test/portal/login`. Khi backend trả `Location: /account/settings`, kết quả là `https://app.example.test/portal/account/settings`. Nếu nó gửi `Location: /external-callback`, rule thứ hai **không khớp**; phải xác định trước đường dẫn nào cần map và xử lý thêm trong app/edge nếu cần.

**Tại sao không thay mọi `Location: /...` bằng `/portal/...`?**

- Một số redirect có thể cố tình đi ra root của domain, ví dụ `/logout-global`.
- Các đường dẫn `//some-host/path` có thể được browser hiểu là URL theo host `some-host` chứ không phải path thông thường.
- Ứng dụng có thể phát URL không chuẩn hóa hoặc đường dẫn chứa ký tự mã hóa cần xem xét.
- Dịch vụ xác thực, callback OAuth/OIDC và endpoint thanh toán có hợp đồng URL nghiêm ngặt; thay prefix sai sẽ làm hỏng luồng.
- Một regex nhận rộng mọi path có thể biến một ứng dụng đã hoạt động đúng thành đường chuyển hướng vòng lặp.

Ưu tiên **sửa cấu hình public base URL của backend** (và trusted proxy settings của framework) khi có quyền chỉnh ứng dụng. Dùng `proxy_redirect` như lớp thích nghi có phạm vi rõ ràng, không phải công cụ chữa mọi URL mà backend sinh ra.

## 9. Xử lý Refresh: tình huống 200 không kèm Location

Giả sử backend trả:

```http
HTTP/1.1 200 OK
Refresh: 5; url=http://backend.internal:9000/login
Content-Type: text/plain

Bạn sẽ được chuyển sang trang login.
```

Nếu cấu hình Nginx có:

```nginx
location /portal/ {
    proxy_pass http://backend.internal:9000/;

    proxy_redirect http://backend.internal:9000/
                   https://app.example.test/portal/;
}
```

Response public dự kiến chứa:

```http
HTTP/1.1 200 OK
Refresh: 5; url=https://app.example.test/portal/login
```

Điểm kiểm tra:

1. **Status vẫn là 200** vì `proxy_redirect` không tự sửa status thành 302.
2. **Thời gian 5 giây** là một phần của header Refresh, không phải thông số timeout của proxy.
3. Cần xem **response header thực tế** bằng `curl -D -`; browser có thể hành xử khác nhau tùy chính sách, loại nội dung hoặc hỗ trợ header.
4. `proxy_redirect` không viết lại thẻ HTML `<meta http-equiv="refresh">`. Nếu app dùng meta refresh, sửa app/template hoặc cơ chế sửa nội dung riêng được kiểm soát.
5. Đừng vô ý thay cả URL của backend trỏ đến một ứng dụng khác; chỉ đổi hostname/path đã xác minh là thuộc dịch vụ public.

Một thực hành tốt là bổ sung test cho **hai loại header**, không chỉ test `Location` trong 302. Một proxy rule hoạt động đúng với 302 không phải bằng chứng rằng ứng dụng cũ không còn rò rỉ URL qua `Refresh`.

## 10. Mối quan hệ giữa proxy_redirect và TLS termination

Khi Nginx nằm sau CDN/load balancer kết thúc TLS:

```mermaid
flowchart LR
    C["Client<br/>HTTPS :443"] -->|"TLS"| E["Edge / TLS terminator"]
    E -->|"HTTP :8080"| N["Nginx origin"]
    N -->|"HTTP :9000"| B["Backend"]
    B -->|"Location: http://backend.internal:9000/login"| N
    N -->|"proxy_redirect → https://app.example.test/login"| E
    E --> C
```

Nginx origin có thể thấy:

```text
$scheme      = http
$server_port = 8080
$host        = app.example.test   (nếu edge đã giữ/đặt Host tương ứng)
```

Do đó:

```nginx
# Nguy hiểm về logic nếu origin chỉ thấy HTTP của edge:
# proxy_redirect http://backend.internal:9000/ $scheme://$host:$server_port/;
```

Quy tắc trên có thể tạo `Location: http://app.example.test:8080/login`, không phải URL công khai. Tốt hơn:

```nginx
proxy_redirect http://backend.internal:9000/
               https://app.example.test/;
```

Nếu một site được truy cập qua nhiều hostname public, dùng **origin canonical cố định** hoặc mapping whitelist từ hostname được tin cậy; không đưa `X-Forwarded-Host` tùy ý vào Location. Edge phải **ghi đè/chuẩn hóa** các header forwarding nhận từ client, và origin không được truy cập trực tiếp từ mạng không tin cậy nếu nó phụ thuộc vào các header đó.

### 10.1. proxy_redirect không sửa vòng lặp redirect do Nginx tự phát

Nginx origin có thể có:

```nginx
# Mẫu lỗi trong môi trường đã TLS offload phía trước:
if ($scheme = http) {
    return 301 https://app.example.test$request_uri;
}
```

Nó luôn thấy `$scheme=http` nên có thể chuyển hướng liên tục cùng URL HTTPS. `proxy_redirect` **không** sửa response do `return` tạo. Cần đặt logic HTTP→HTTPS ở edge biết giao thức thực bên ngoài, hoặc dựa vào public origin/trusted forwarded scheme theo thiết kế.

### 10.2. HSTS, SNI và certificate không thuộc trách nhiệm của proxy_redirect

`proxy_redirect` không lựa chọn certificate, không kiểm chứng TLS và không bật HTTPS. Với CDN/edge TLS, hostname phải hợp lệ theo certificate và routing thực tế. Header `Strict-Transport-Security` (nếu dùng) là một chính sách HTTPS khác; không xem việc sửa `Location` là thay thế cho cấu hình TLS/HSTS.

### 10.3. Trường hợp nhiều proxy hop

Nếu:

```text
Client --HTTPS--> Edge --HTTP--> Nginx origin --HTTP--> Backend
```

thì header `X-Forwarded-Proto: https` ở origin chỉ đáng tin nếu edge đã xác thực và ghi đè nó, và origin chỉ nhận lưu lượng từ edge hợp lệ. Nếu Nginx origin tiếp tục thiết lập `proxy_set_header X-Forwarded-Proto $scheme;`, backend có thể thấy `http` thay vì `https`. Kết quả backend tự phát Location sai, dù `proxy_redirect` đang cố sửa một vài URL.

Nên khắc phục **nguồn thông tin sai** trước khi thêm ngày càng nhiều quy tắc sửa Location. Với app hỗ trợ trusted proxies và public base URL, có thể giải quyết tận gốc.

## 11. Phân biệt các lỗi proxy_redirect không chữa được

| Triệu chứng | `proxy_redirect` có giúp không? | Nơi cần xử lý |
| --- | --- | --- |
| Backend trả `Location: http://backend.internal:9000/login` | Có, nếu URL khớp rule | Cấu hình app base URL hoặc `proxy_redirect` |
| Backend trả `Refresh: 5; url=http://backend.internal:9000/login` | Có, nếu URL khớp rule | `proxy_redirect` hoặc sửa app |
| Backend trả `Location: /login` nhưng public app nằm dưới `/portal/` | Có thể, với rule relative đủ hẹp | App base path hoặc `proxy_redirect` được kiểm thử |
| Nginx `return 301 http://internal/...` | **Không** | Sửa `return`/`rewrite` hoặc redirect policy Nginx |
| Backend sinh `href="http://backend.internal/..."` trong HTML | **Không** | App public base URL, template/content |
| Backend gửi `Set-Cookie: Domain=internal` | **Không** | App cookies hoặc `proxy_cookie_domain`/`proxy_cookie_path` |
| Client nhận 502 do backend down | **Không** | Backend/network/upstream/timeouts |
| `proxy_pass` chuyển `/portal/a` thành `/a` sai ý định | **Không sửa request URI** | Cú pháp `proxy_pass` và rewrite |
| Response qua gRPC `grpc_pass` có metadata đặc thù | **Không trực tiếp** | Cấu hình gRPC/module tương ứng |
| Host header độc hại làm backend phát open redirect | Chỉ vá một số URL, không sửa trust boundary | Edge hostname allowlist, app trusted hosts, origin cố định |
| Browser thấy URL cũ dù đã sửa rule | Có thể do cache hoặc rule chưa được nạp | `nginx -T`, reload, 301/308 cache, CDN/browser |

Với backend có quyền cấu hình, **public base URL** và **trust proxy** của ứng dụng thường là giải pháp lâu dài. `proxy_redirect` hữu ích cho adapter giữa proxy và ứng dụng legacy, nhưng sửa ở lớp header không thay thế thiết kế bảo mật/URL đúng ở nguồn.

## 12. Cấu hình lab tự chứa: upstream phát Location và Refresh

Phần này tạo **một upstream giả lập bằng chính Nginx** và một reverse proxy phía trước. Nhờ đó, bạn có thể quan sát `proxy_redirect` mà không phụ thuộc ứng dụng Node/PHP/Java bên ngoài.

**Điều kiện:** chạy trong một Nginx lab không có server khác dùng cổng 8080 hoặc 9000. Các khối `server` sau được đặt trong context `http` của file cấu hình đang được include. Hostname `app.example.test` chỉ là tên cho thử nghiệm, không cần DNS thật khi sử dụng `curl -H 'Host: ...'`.

### 12.1. Upstream giả lập trên cổng 9000

```nginx
# Giả lập backend HTTP trả các dạng redirect.
server {
    listen 127.0.0.1:9000;
    server_name backend.internal;

    # Giữ relative Location của test /relative-start
    # ở dạng /login, thay vì tự dựng absolute URL.
    absolute_redirect off;

    location = /absolute-start {
        return 302 http://backend.internal:9000/login?via=location;
    }

    location = /refresh-start {
        add_header Refresh "5; url=http://backend.internal:9000/login" always;
        default_type text/plain;
        return 200 "refresh from backend\n";
    }

    location = /relative-start {
        return 307 /login;
    }

    location = /login {
        default_type text/plain;
        return 200 "login backend\n";
    }
}
```

Khi gọi trực tiếp upstream (nếu đã chuẩn bị lab):

```bash
curl -i -H 'Host: backend.internal' \
  http://127.0.0.1:9000/absolute-start

curl -i -H 'Host: backend.internal' \
  http://127.0.0.1:9000/refresh-start

curl -i -H 'Host: backend.internal' \
  http://127.0.0.1:9000/relative-start
```

Các header kỳ vọng lần lượt gồm:

```text
Location: http://backend.internal:9000/login?via=location
Refresh: 5; url=http://backend.internal:9000/login
Location: /login
```

Đây là **trạng thái upstream trước khi đi qua reverse proxy**.

### 12.2. Reverse proxy lab trên cổng 8080

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location /portal/ {
        # Request /portal/absolute-start → upstream /absolute-start
        proxy_pass http://127.0.0.1:9000/;
        proxy_http_version 1.1;
        proxy_set_header Host backend.internal;

        # Absolute URL do backend phát.
        proxy_redirect http://backend.internal:9000/
                       https://app.example.test/portal/;

        # Relative URL được chọn lọc; demo /login.
        proxy_redirect ~^/login$ https://app.example.test/portal/login;
    }
}
```

Tại reverse proxy, tên public `app.example.test` và path prefix `/portal/` được **ấn định tường minh**. Lab dùng HTTP trực tiếp ở :8080 để quan sát header; URL HTTPS trong `Location` là URL mà một edge public thực tế cần cung cấp, **không có nghĩa lab cổng 8080 tự hỗ trợ TLS**.

### 12.3. Dùng curl kiểm tra ba tình huống

Trước khi nạp cấu hình, kiểm tra:

```bash
sudo nginx -t
# Chỉ sau khi kiểm tra thành công và đúng instance:
sudo nginx -s reload
```

Quan sát Location của 302:

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  http://127.0.0.1:8080/portal/absolute-start
```

Kỳ vọng:

```http
HTTP/1.1 302 Moved Temporarily
Location: https://app.example.test/portal/login?via=location
```

Kiểm tra Refresh của 200:

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  http://127.0.0.1:8080/portal/refresh-start
```

Kỳ vọng:

```http
HTTP/1.1 200 OK
Refresh: 5; url=https://app.example.test/portal/login
```

Kiểm tra relative Location của 307:

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  http://127.0.0.1:8080/portal/relative-start
```

Kỳ vọng:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://app.example.test/portal/login
```

Các header khác như `Server`, `Date`, `Content-Length` sẽ phụ thuộc vào bản build/cấu hình. Mục đích là xác minh **status được giữ** và **URL trong header được đổi**. Không nên thêm `-L` ở giai đoạn đầu: `curl` khi theo redirect sẽ cố kết nối tới domain HTTPS public, chưa chắc tồn tại trong môi trường lab.

### 12.4. Thử thay thế và nhận diện lỗi

Thực hành trên Nginx lab, mỗi lần sửa xong chạy `nginx -t` rồi reload:

1. Thay `proxy_redirect` absolute thành `proxy_redirect off;` và thử `/portal/absolute-start`. Quan sát backend hostname xuất hiện lại trong Location.
2. Chỉ giữ rule absolute và thử `/portal/relative-start`. Kết quả `Location: /login` không còn được map thành `/portal/login`.
3. Dùng `proxy_redirect default;` thay cho bộ rule explicit, so sánh kết quả và giải thích vì sao nó có thể dựng host/scheme của Nginx lab thay vì HTTPS origin mong muốn.
4. Đảo thứ tự hai rule có cùng phạm vi khớp (nếu bạn tạo thêm một rule rộng trong lab) và quan sát **rule đầu tiên khớp** thắng.
5. Đổi upstream tạo `Refresh` sang một URL từ domain ngoài không thuộc backend, xác minh rule hiện tại **không tự sửa** URL ngoài đó.

Đừng dùng các thay đổi lab này trực tiếp cho production; chúng được thiết kế để thấy rõ cơ chế.

## 13. Quan sát bằng log và cấu hình hiệu lực

### 13.1. Đọc cấu hình thực tế

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

`nginx -T` in các file đã được include, giúp tìm:

- `proxy_pass` trong location đang xử lý URI.
- Các `proxy_redirect` ở `http`, `server` và `location`, thứ tự rule.
- `proxy_redirect off;` có làm mất rule kế thừa không.
- Header forwarding, `server_name`, `listen` và đường dẫn log.

Nếu máy có nhiều Nginx binary/instance, phải xác minh đang kiểm tra **đúng instance nhận traffic**. `nginx -t` kiểm tra cú pháp và một số lỗi cấu hình nhưng không chứng minh quy tắc sửa URL tạo đúng public Location ở runtime.

### 13.2. Log Location do backend gửi và Location Nginx trả

Trong context `http`, có thể cấu hình log dành cho lab:

```nginx
log_format proxy_redirect_trace
    'host="$host" req="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'upstream_location="$upstream_http_location" '
    'sent_location="$sent_http_location" '
    'upstream_refresh="$upstream_http_refresh" '
    'sent_refresh="$sent_http_refresh" rt=$request_time';

access_log /var/log/nginx/proxy-redirect-trace.log proxy_redirect_trace;
```

Bảng diễn giải:

| Biến | Ý nghĩa |
| --- | --- |
| `$upstream_addr` | Backend được gọi để xử lý request |
| `$upstream_status` | Mã HTTP Nginx nhận từ upstream |
| `$upstream_http_location` | Header Location do upstream gửi |
| `$sent_http_location` | Header Location Nginx đã gửi về phía client |
| `$upstream_http_refresh` | Header Refresh do upstream gửi |
| `$sent_http_refresh` | Header Refresh Nginx đã gửi |
| `$status` | HTTP status cuối cùng của Nginx |
| `$request_time` | Tổng thời gian xử lý request tại Nginx |

Ví dụ log minh họa khi proxy đã thay URL:

```text
status=302 upstream="127.0.0.1:9000" upstream_status="302" upstream_location="http://backend.internal:9000/login" sent_location="https://app.example.test/portal/login" upstream_refresh="-" sent_refresh="-" rt=0.004
status=200 upstream="127.0.0.1:9000" upstream_status="200" upstream_location="-" sent_location="-" upstream_refresh="5; url=http://backend.internal:9000/login" sent_refresh="5; url=https://app.example.test/portal/login" rt=0.003
```

Không xem các giá trị ví dụ là số đo thật. Với proxy có nhiều upstream/retry, biến `$upstream_status` và `$upstream_addr` có thể chứa nhiều giá trị. Log có thể chứa URL và query nhạy cảm; phải giới hạn quyền truy cập và thời gian lưu giữ.

### 13.3. Đọc chuỗi redirect trên client

```bash
# Chỉ đọc response header; không tự theo redirect.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  http://127.0.0.1:8080/portal/absolute-start
```

Khi chạy qua edge HTTPS thật, dùng URL với hostname thực để SNI/Host đúng:

```bash
# Ví dụ chỉ khi edge HTTPS lab nghe tại 127.0.0.1:443.
curl -v --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/portal/absolute-start

# Nếu cần theo chain, đặt giới hạn chống loop.
curl -v -L --max-redirs 5 \
  --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/portal/absolute-start
```

Phải có certificate phù hợp (hoặc dùng `--cacert` cho CA nội bộ). `-k` chỉ nên dùng cho lab có chủ đích bỏ kiểm tra certificate, không xem đó là kiểm thử HTTPS production đạt yêu cầu.

## 14. Các lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra/khắc phục |
| --- | --- | --- |
| Trình duyệt thấy `backend.internal:9000` trong Location | Không có rule phù hợp, `off`, hoặc upstream phát URL khác mẫu | Xem `$upstream_http_location`, `$sent_http_location` và rule cụ thể |
| Location đã đổi host nhưng vẫn là `http://` | Rule dùng `$scheme` ở Nginx nhận HTTP sau TLS offload, hoặc `default` dựng sai origin | Dùng HTTPS public cố định hoặc mapping origin tin cậy |
| Redirect mang `:8080` dù browser đi qua cổng 443 | Replacement lấy `$server_port` nội bộ | Dùng port public đúng; tránh nội suy port chặng nội bộ |
| `/portal/start` redirect tới `/login`, mất `/portal` | Backend trả relative Location; rule chỉ bắt absolute URL | Cấu hình backend base path hoặc rule relative đủ hẹp |
| Backend trả `Refresh` nội bộ nhưng test 302 đều ổn | Chỉ test `Location`, backend có Refresh | Xem `$upstream_http_refresh`, `$sent_http_refresh` và test 200 |
| URL nội bộ trong HTML không đổi | `proxy_redirect` chỉ sửa header | Sửa ứng dụng/template/base URL |
| Cookie Domain/Path vẫn là giá trị nội bộ | Không thuộc trách nhiệm `proxy_redirect` | Xem `proxy_cookie_domain`/`proxy_cookie_path` |
| Chỉ một vài host upstream được sửa | Mẫu literal quá hẹp hoặc regex thiếu host/port | Lập danh sách dạng Location thực tế và rule rõ ràng |
| Rule chuyên biệt không có tác dụng | Rule tổng quát đứng trước đã khớp | Đặt rule hẹp trước; kiểm tra thứ tự với `nginx -T` |
| `proxy_redirect default` báo lỗi cấu hình | `proxy_pass` dùng biến hoặc tổ hợp không được hỗ trợ | Chuyển sang rule explicit, chạy `nginx -t` |
| `proxy_redirect off` ở location khiến URL nội bộ lộ ra | Đã vô hiệu rule cần thiết từ context cha | Khôi phục rule tại đúng location hoặc sửa app |
| Redirect đến domain của người gửi request | Replacement dựa trên Host/X-Forwarded-Host chưa kiểm soát | Dùng canonical host hoặc allowlist và edge trusted |
| Redirect tạo vòng lặp HTTPS | Origin hoặc backend không hiểu TLS public, tự redirect lặp lại | Định tuyến HTTP→HTTPS tại edge, cấu hình trusted scheme |
| Response 301/308 vẫn hiện sau khi sửa | Redirect đã cache ở browser/CDN | Thử bằng client/cache mới và 302/307 trước khi áp permanent |
| API trả 502/504 thay vì Location mong đợi | Backend/network/upstream lỗi, chưa có response redirect | Kiểm tra error log, kết nối và health của backend |
| Redirect nằm ở response Nginx tự trả | `return`/`rewrite` tạo response, không có upstream | Sửa directive tạo response, không dùng `proxy_redirect` |

## 15. Tình huống thực hành có lời giải

**Tình huống 1 — Backend rò rỉ hostname nội bộ.**

Backend trả `Location: http://auth.internal:9000/login`, public domain là `https://auth.example.test`. Bạn nên đặt rule nào khi Nginx dùng `proxy_pass` tới backend?

**Gợi ý giải:** Dùng `proxy_redirect http://auth.internal:9000/ https://auth.example.test/;` trong location proxy phù hợp. Kiểm tra response cuối bằng `curl -D -`.

**Tình huống 2 — Application prefix bị mất.**

Client ở `https://app.example.test/portal/start`; backend trả `Location: /login`. Nếu giữ nguyên header, browser sẽ đến đâu?

**Đáp án:** `https://app.example.test/login`, mất `/portal`. Nên sửa base path tại backend hoặc áp dụng rule chỉ dành cho các relative Location thực sự thuộc ứng dụng `/portal/`.

**Tình huống 3 — default không đúng HTTPS public.**

Nginx nội bộ nghe HTTP :8080 sau TLS terminator. Vì sao `proxy_redirect default;` có thể trả URL sai dù mapping path đúng?

**Đáp án:** Thông tin host/scheme/port được Nginx suy ra ở chặng nội bộ có thể không trùng public origin. Dùng explicit `https://public-host/...` hoặc cấu hình public origin tin cậy.

**Tình huống 4 — Regex quá rộng.**

Rule `proxy_redirect ~^http://(.+)$ https://app.example.test/;` có vấn đề gì?

**Đáp án:** Mẫu rộng có thể khớp cả URL hợp lệ của hệ thống khác, và replacement không bảo toàn path theo ý định. Chỉ cho phép nhóm hostname upstream được sở hữu và thiết kế capture/mapping cụ thể.

**Tình huống 5 — Rule đầu tiên khớp.**

Có rule `http://legacy.internal/ → https://app.example.test/` đứng trước rule `http://legacy.internal/private/ → https://app.example.test/protected/`. Backend trả `http://legacy.internal/private/a`. Kết quả nào dễ xảy ra?

**Đáp án:** Rule tổng quát đứng trước có thể biến thành `https://app.example.test/private/a`; rule riêng không được thử tiếp. Đưa rule hẹp lên trước.

**Tình huống 6 — Refresh trong 200.**

Backend trả `200` và `Refresh: 3; url=http://auth.internal:9000/login`. Thêm `proxy_redirect` có tự chuyển status thành 302 không?

**Đáp án:** Không. Status vẫn 200; URL trong Refresh có thể được sửa khi khớp quy tắc.

**Tình huống 7 — Meta refresh trong HTML.**

Body HTML có `<meta http-equiv="refresh" content="0;url=http://internal/">`. Vì sao URL không đổi?

**Đáp án:** `proxy_redirect` chỉ xử lý header response phù hợp, không sửa body HTML. Cần sửa nguồn/template của ứng dụng hoặc biện pháp xử lý nội dung khác được kiểm soát.

**Tình huống 8 — Nginx tự trả redirect.**

`location = /old { return 302 http://internal/new; }` không có `proxy_pass`. Thêm `proxy_redirect` ở `http` có sửa được không?

**Đáp án:** Không. Redirect do Nginx tự tạo; sửa chính giá trị `return` sang URL public đúng.

**Tình huống 9 — Cookie không theo Location.**

Sau khi sửa `Location` thành công, cookie vẫn có `Domain=backend.internal`. Nên dùng directive gì?

**Đáp án:** Ưu tiên sửa cấu hình cookie ở backend; nếu cần proxy có thể dùng `proxy_cookie_domain` và `proxy_cookie_path` trong phạm vi HTTP proxy thích hợp.

**Tình huống 10 — Có hai node upstream.**

Node A trả `http://api-a.internal:9001/orders`, node B trả `http://api-b.internal:9002/orders`. Bạn nên viết thế nào?

**Đáp án:** Hai rule literal cho hai nguồn cụ thể, hoặc một regex được giới hạn chặt với capture path. Kiểm tra cả hai trường hợp bằng request đến backend và log, tránh regex sửa nhầm domain ngoài.

**Tình huống 11 — Forwarded Host bị giả mạo.**

Rule thay host công khai bằng `$http_x_forwarded_host` mà origin có thể nhận request trực tiếp từ Internet. Nguy cơ?

**Đáp án:** Người gửi có thể giả mạo header, gây open redirect đến domain tùy ý. Giới hạn ingress, chuẩn hóa header ở edge, dùng canonical URL hoặc whitelist hostname được phép.

**Tình huống 12 — Sự khác nhau giữa request và response.**

Một request `/portal/a` đến Nginx, backend nhận `/a` rồi trả 302 về `http://backend.internal:9000/login`. Directive nào làm mỗi phép biến đổi?

**Đáp án:** `proxy_pass` với phần URI `/` thay prefix của **request**; `proxy_redirect` biến đổi `Location` của **response** về URL public, ví dụ `https://app.example.test/portal/login`.

## 16. Checklist triển khai cho hệ thống thực

1. **Xác định URL công khai:** scheme, host, port, base path và domain canonical mà client phải nhìn thấy.
2. **Liệt kê các chặng:** client → edge/CDN → Nginx → backend; ghi rõ chỗ TLS kết thúc và Host/scheme thực ở mỗi chặng.
3. **Thu thập Location/Refresh thật từ backend:** bao gồm absolute URL, relative URL, status 200/3xx, query string và path prefix.
4. **Ưu tiên sửa nguồn:** cấu hình public base URL, trusted proxy và cookie policy của ứng dụng nếu có thể.
5. **Chọn rule proxy_redirect tối thiểu:** explicit URL nếu có scheme/host/port khác; `default` nếu topology phù hợp; regex chỉ khi thật sự cần mẫu.
6. **Quản lý thứ tự và kế thừa:** rule hẹp trước rule rộng, biết `off` hủy rule kế thừa, không giả định child luôn cộng rule của parent.
7. **Bảo vệ hostname:** tránh dựa vào Host/X-Forwarded-Host từ client chưa xác minh; không sửa redirect đến các domain ngoài không thuộc ứng dụng.
8. **Kiểm tra ngoài phạm vi:** HTML meta refresh, URL trong body, Set-Cookie, redirect do `return`, gRPC và các cơ chế không dùng HTTP `proxy_pass`.
9. **Thử cả Location và Refresh:** dùng `curl -D -`, so sánh upstream/sent header, xem loop và cache của 301/308.
10. **Kiểm tra trước và sau reload:** `nginx -t`, `nginx -T`, đọc log, thử các endpoint đại diện, các URL không nên bị viết lại, và callback đăng nhập/thanh toán nếu có.

Nguyên tắc cốt lõi: **`proxy_redirect` là phép biến đổi có điều kiện trên response header `Location`/`Refresh` của HTTP upstream**, không phải phép đổi hướng request và không phải bộ máy viết lại mọi URL. Khi hiểu rõ URL public, URI nội bộ và nguồn tạo redirect, bạn có thể sửa hostname, scheme và path prefix một cách có kiểm soát mà không làm lộ backend hoặc tạo đường chuyển hướng ngoài ý muốn.

## Tài liệu tham khảo

- [Nginx — ngx_http_proxy_module: proxy_redirect](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_redirect)
- [Nginx — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx — ngx_http_proxy_module: proxy_cookie_domain](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cookie_domain)
- [Nginx — ngx_http_rewrite_module: return và rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#return)
- [Nginx — ngx_http_core_module: absolute_redirect](https://nginx.org/en/docs/http/ngx_http_core_module.html#absolute_redirect)
