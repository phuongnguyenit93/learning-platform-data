# Vòng đời kết nối và yêu cầu HTTP qua các giai đoạn xử lý

Trong kiến trúc Nginx, một yêu cầu HTTP đi qua nhiều bước trước khi Nginx trả tài nguyên tĩnh, gọi backend hoặc từ chối truy cập. Hiểu thứ tự này giúp giải thích vì sao một cấu hình `rewrite` đổi `location`, vì sao yêu cầu bị chặn trước khi tới ứng dụng, và vì sao lỗi 502/504 xuất hiện dù client vẫn kết nối được với Nginx.

Bài học thuộc module **NETWORK_PROXY_NGINX**, tập trung vào Nginx trong vai trò **web server** và **reverse proxy**. Các cơ chế virtual host, location, upstream, cân bằng tải, TLS/HTTPS, giới hạn lưu lượng, logging và chẩn đoán lỗi được đặt vào đúng thời điểm trong vòng đời kết nối và yêu cầu.

Sau khi học, bạn cần có khả năng:

- Phân biệt **kết nối mạng** với **yêu cầu HTTP**, kể cả khi một kết nối phục vụ nhiều yêu cầu.
- Lần theo các bước Nginx tiếp nhận, phân tích, chọn `server`/`location`, xử lý HTTP phase, gọi upstream và trả phản hồi.
- Giải thích được các nhánh rẽ như `return`, `rewrite`, `try_files`, từ chối truy cập và internal redirect.
- Dùng cấu hình, access log và error log để xác định yêu cầu dừng ở đâu và lỗi nằm phía client, Nginx hay backend.

## 1. Hai vòng đời có liên quan nhưng không đồng nhất

**Vòng đời kết nối** bắt đầu từ khi client thiết lập đường truyền đến địa chỉ và cổng mà Nginx lắng nghe. **Vòng đời yêu cầu** bắt đầu khi Nginx nhận và phân tích một HTTP request trên đường truyền đó. Một kết nối HTTP/1.1 có thể xử lý nhiều yêu cầu nhờ keep-alive; HTTP/2 hoặc HTTP/3 còn có thể mang nhiều luồng yêu cầu đồng thời.

Ví dụ, trình duyệt mở kết nối HTTPS đến `app.example.test:443`, gửi `GET /api/products` rồi tiếp tục gửi một yêu cầu khác. Quá trình bắt tay TLS thường chỉ diễn ra khi thiết lập kết nối; việc chọn `location` và kiểm tra quyền diễn ra cho **từng yêu cầu**.

~~~mermaid
flowchart TD
    A["Client thiết lập kết nối"] --> B["Nginx nhận kết nối và thương lượng giao thức"]
    B --> C["Nhận, phân tích HTTP request"]
    C --> D["Chọn virtual server và location"]
    D --> E["HTTP phase: rewrite, kiểm soát truy cập, chọn nội dung"]
    E --> F{"Kết quả xử lý"}
    F -->|"Tệp / return"| G["Tạo HTTP response"]
    F -->|"proxy_pass / grpc_pass"| H["Giao tiếp upstream"]
    H --> G
    F -->|"Internal redirect"| D
    G --> I["Header/body filters và gửi response"]
    I --> J["Ghi log, giải phóng trạng thái request"]
    J --> K{"Giữ kết nối?"}
    K -->|"Có yêu cầu tiếp theo"| C
    K -->|"Đóng / timeout"| L["Kết thúc kết nối"]
~~~

Sơ đồ là mô hình khái niệm: Nginx thực thi bằng **xử lý sự kiện không chặn** và callback, không tạo một luồng xử lý riêng cho mỗi kết nối. Các yêu cầu HTTP/2/HTTP/3 trên những stream khác nhau có thể tiến triển xen kẽ; không nên hiểu sơ đồ như một hàng đợi tuần tự toàn cục.

## 2. Từ socket đến HTTP request

### 2.1. Master, worker và sự kiện I/O

Khi khởi động, tiến trình **master** đọc cấu hình và quản lý các tiến trình **worker**. Worker tiếp nhận kết nối trên listening socket, đọc/ghi dữ liệu và xử lý request. Trên Linux, Nginx thường dùng `epoll`; trên các hệ BSD có thể dùng `kqueue`. Khi chờ client hoặc backend gửi thêm dữ liệu, worker có thể phục vụ những kết nối khác.

Một worker có thể quản lý nhiều kết nối. Giá trị `worker_connections` giới hạn số kết nối worker có thể mở đồng thời, bao gồm cả những kết nối như kết nối đến upstream; không được hiểu trực tiếp là số HTTP request mỗi giây.

Trình tự ở lớp truyền tải:

1. Với HTTP qua TCP, hệ điều hành hoàn tất bắt tay TCP, sau đó kết nối được Nginx chấp nhận và quản lý.
2. Với HTTPS qua TCP, Nginx còn thực hiện **TLS handshake** trước khi có thể đọc HTTP request ở dạng rõ. TLS SNI có thể giúp chọn chứng chỉ và một phần cấu hình virtual server ngay trong handshake; ALPN có thể thương lượng HTTP/1.1 hoặc HTTP/2.
3. Nếu triển khai HTTP/3, nền tảng là **QUIC trên UDP**, có bắt tay và quản lý stream riêng; không có bước bắt tay TCP. Quy tắc xử lý request HTTP ở cấp cao vẫn có nhiều điểm tương tự.

TLS được xử lý **trước** các HTTP phase. Một lỗi chứng chỉ, sai phiên bản TLS hoặc bắt tay thất bại có thể khiến request chưa bao giờ đi tới `location` hay `proxy_pass`.

### 2.2. Đọc request line, header và body

Trên kết nối đã thiết lập, Nginx nhận request line và header, ví dụ:

~~~http
GET /api/orders?status=open HTTP/1.1
Host: demo.test
Accept: application/json
Connection: keep-alive
~~~

Nginx phân tích phương thức, URI, phiên bản giao thức, các header và kiểm tra cú pháp, giới hạn kích thước cần thiết. Request không hợp lệ có thể bị từ chối bằng 4xx rất sớm. Phần **request body không nhất thiết được đọc hết ngay khi header vừa hoàn tất**: các module như proxy hoặc ứng dụng đọc body theo nhu cầu; cấu hình buffering và cơ chế luồng quyết định thời điểm đọc, lưu tạm hoặc truyền tiếp.

Phân biệt các biến thường gặp:

| Biến | Ý nghĩa | Ví dụ |
|---|---|---|
| `$request_uri` | URI ban đầu client gửi, thường gồm cả query string | `/api/orders?status=open` |
| `$uri` | URI hiện tại đã được chuẩn hóa; có thể đổi sau rewrite/internal redirect | `/api/orders` |
| `$args` | Query string hiện tại | `status=open` |
| `$request_method` | Phương thức HTTP | `GET` |
| `$host` | Tên host Nginx xác định từ request hoặc tên server dự phòng | `demo.test` |

`location` được so khớp theo **URI đã chuẩn hóa, không bao gồm query string**. Do đó `/api/orders?status=open` và `/api/orders?status=closed` thường đi vào cùng `location`. URI có thể thay đổi trong lúc xử lý; vì thế `$uri` và `$request_uri` không luôn bằng nhau.

## 3. Nginx chọn virtual host và location như thế nào?

### 3.1. Virtual server có thể được xác định qua nhiều thời điểm

Một cổng lắng nghe có thể phục vụ nhiều khối `server`. Nginx bắt đầu với server mặc định của tổ hợp địa chỉ/cổng (`default_server` hoặc server mặc định theo cấu hình), rồi có thể xác định server thích hợp hơn khi biết **SNI**, tên host trong request line hoặc header `Host`.

~~~nginx
server {
    listen 8080 default_server;
    server_name demo.test;
    # ...
}

server {
    listen 8080;
    server_name api.demo.test;
    # ...
}
~~~

Một số quyết định diễn ra **trước khi có header Host**, đặc biệt là chứng chỉ TLS. Vì vậy không thể giả định mọi directive được áp dụng ngay từ đầu theo `server_name` trong header. Header `Host` cũng là dữ liệu client cung cấp, cần được kiểm soát khi ứng dụng dùng nó để tạo URL hoặc xác minh nguồn.

### 3.2. Chọn location sau khi có URI

Nginx xác định `location` phù hợp từ URI. Với cấu hình location thông thường ở cùng cấp, thứ tự quyết định cốt lõi là:

1. `location = /path` khớp **chính xác**: chọn ngay.
2. Ghi nhớ **prefix dài nhất** trong những `location /prefix` hoặc `location ^~ /prefix` khớp URI.
3. Nếu prefix dài nhất có `^~`, bỏ qua kiểm tra regex và dùng prefix đó.
4. Nếu không, thử các `location ~ ...` hoặc `location ~* ...` theo thứ tự xuất hiện; regex khớp đầu tiên được chọn.
5. Không regex nào khớp thì dùng prefix dài nhất đã ghi nhớ.

Ví dụ:

~~~nginx
location = /health {
    return 200 "ok";
}

location ^~ /api/ {
    proxy_pass http://api_backend;
}

location ~* \.(css|js)$ {
    root /srv/assets;
}

location / {
    root /srv/www;
}
~~~

| URI | Location được chọn | Lý do |
|---|---|---|
| `/health` | `= /health` | Khớp chính xác |
| `/api/orders` | `^~ /api/` | Prefix dành cho API |
| `/api/app.js` | `^~ /api/` | `^~` ngăn regex cho file `.js` giành request |
| `/css/site.css` | `~* \.(css\|js)$` | Regex khớp phần mở rộng |
| `/about` | `/` | Prefix dự phòng |

Nếu đổi `location ^~ /api/` thành `location /api/`, request `/api/app.js` trong ví dụ có thể bị regex `.js` chọn. Đây là lỗi định tuyến thường gặp khi thêm location phục vụ tài nguyên tĩnh. Các cấu hình `location` lồng nhau có thêm quy tắc; nên phân tích riêng thay vì áp dụng máy móc bảng trên.

## 4. Các HTTP processing phase của Nginx

Sau khi phân tích request, Nginx gọi các handler được những HTTP module đăng ký vào **phase engine**. Các phase là các điểm mở rộng có thứ tự; một số phase do Nginx core xử lý, một số cho module đăng ký handler, và không phải request nào cũng thực hiện công việc ở mọi phase.

| Thứ tự | Phase (tên trong Nginx) | Công việc tiêu biểu |
|---|---|---|
| 1 | `POST_READ` | Xử lý thông tin ngay sau khi đọc header, ví dụ xác định địa chỉ client thực từ proxy tin cậy (Real IP, tùy cấu hình). |
| 2 | `SERVER_REWRITE` | Thực hiện các chỉ thị rewrite/return tại phạm vi `server` trước khi tìm location. |
| 3 | `FIND_CONFIG` | Tìm `location` tương ứng với URI hiện tại, xác định cấu hình location áp dụng. |
| 4 | `REWRITE` | Chạy `rewrite`/`return` thuộc location đang chọn. |
| 5 | `POST_REWRITE` | Kiểm tra sự thay đổi URI do rewrite và chuyển sang chọn location lại khi cần. |
| 6 | `PREACCESS` | Một số kiểm soát trước xác thực/phân quyền, thường gồm giới hạn tốc độ (`limit_req`), giới hạn kết nối (`limit_conn`). |
| 7 | `ACCESS` | Kiểm tra cho phép/từ chối IP (`allow`/`deny`), Basic Auth (`auth_basic`), subrequest xác thực (`auth_request`), theo cấu hình. |
| 8 | `POST_ACCESS` | Tổng hợp kết quả xử lý access, quyết định tiếp tục hay trả lỗi tùy chính sách `satisfy`. |
| 9 | `PRECONTENT` | Các bước trước khi sinh nội dung, ví dụ kiểm tra tệp và chuyển hướng theo `try_files`. |
| 10 | `CONTENT` | Tạo response hoặc chuyển đến handler nội dung: tệp tĩnh, `proxy_pass`, `fastcgi_pass`, `grpc_pass`, v.v. |
| 11 | `LOG` | Chạy log handler khi request kết thúc, phục vụ access log và thống kê. |

Các tên đầy đủ trong mã nguồn có dạng `NGX_HTTP_POST_READ_PHASE`, `NGX_HTTP_SERVER_REWRITE_PHASE`, ..., `NGX_HTTP_LOG_PHASE`. Bảng mô tả **thứ tự logic**, không có nghĩa mỗi phase tương ứng một dòng cấu hình và cũng không có nghĩa tất cả directive đều là phase handler.

Có ba điểm đặc biệt quan trọng:

- **Một handler có thể kết thúc request sớm.** `return 301` ở `SERVER_REWRITE` hoặc `return 403` ở `REWRITE` có thể tạo phản hồi mà không gọi backend.
- **URI có thể khiến chuỗi xử lý lặp lại.** Một lần rewrite với cờ `last` hoặc internal redirect từ `try_files` có thể dẫn đến chọn `location` mới. Vì vậy request không nhất thiết đi qua bảng đúng một lần.
- **Header filter và body filter không phải các HTTP phase trong bảng.** Sau khi handler nội dung tạo response, Nginx còn áp dụng bộ lọc header/body, có thể nén, thay đổi header hoặc truyền dữ liệu theo từng phần trước khi gửi ra socket.

### 4.1. Rewrite và internal redirect

Giả sử client gọi `GET /old/items?id=2`:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /api/$1 last;
}

location /api/ {
    proxy_pass http://api_backend;
}
~~~

Nginx chọn location `/old/`, chạy rewrite đổi URI hiện tại thành `/api/items`, sau đó với cờ `last` **tìm lại location**. Request đi vào `/api/` và được proxy đến backend, query string `id=2` vẫn được giữ trong trường hợp này.

Phân biệt:

- `rewrite ... last`: kết thúc bộ quy tắc rewrite hiện tại và tìm location lại cho URI mới.
- `rewrite ... break`: dừng bộ quy tắc rewrite hiện tại, **tiếp tục xử lý trong location đang dùng**; không tự khởi động một lượt tìm location mới.
- `return 301/302/307/308 ...`: gửi **redirect cho client**; trình duyệt/client phải tạo request mới đến URL trả về.
- `try_files $uri $uri/ /index.html`: nếu không tìm thấy đường dẫn thử nghiệm thì có thể **internal redirect** tới `/index.html`; đây không phải redirect HTTP 3xx.
- `error_page`, `index` và một số cơ chế khác cũng có thể tạo internal redirect hoặc chuyển đến named location.

Nginx có giới hạn số lần internal redirect để phát hiện vòng lặp; cấu hình tạo vòng lặp có thể dẫn đến lỗi 500 và thông báo liên quan trong error log. Khi xử lý một lỗi từ **upstream**, muốn Nginx tự áp dụng `error_page` cho mã phản hồi đó cần xem thêm `proxy_intercept_errors`; mặc định các phản hồi lỗi do backend trả thường được chuyển tiếp cho client.

### 4.2. Preaccess khác access

Ở `PREACCESS`, `limit_req` có thể quyết định trì hoãn hoặc từ chối yêu cầu vượt mức cho phép. Ở `ACCESS`, `allow`/`deny` hoặc module xác thực mới kiểm tra quyền truy cập. Vì vậy:

- Trả về 429 từ `limit_req` (nếu đã đặt `limit_req_status 429`) có thể xảy ra **trước khi xác thực**.
- Trả về 403 do `deny`, hoặc 401 từ Basic Auth, xảy ra trong đường kiểm tra access và thường **không cần gọi upstream**.
- Khi có nhiều module access, `satisfy all` (mặc định) và `satisfy any` ảnh hưởng cách phối hợp kết quả. Không nên suy rằng một directive `allow` luôn bỏ qua mọi cơ chế xác thực khác.

Tùy handler và cấu hình, một request có thể kết thúc ở phase sớm, hoặc chuyển sang phase nội dung mà không có bước kiểm tra access cụ thể nào.

## 5. Phase nội dung: Nginx trả trực tiếp hay gọi backend?

Đến `CONTENT`, Nginx cần một handler sinh phản hồi:

**Phục vụ tệp tĩnh:** `root` hoặc `alias` xác định cách ánh xạ URI ra đường dẫn; module tệp tĩnh mở tệp, xác định metadata và chuẩn bị phản hồi. `try_files` có thể đã xác minh tệp hoặc chọn đường dự phòng ở `PRECONTENT`. Việc hệ thống dùng cache của hệ điều hành, `sendfile` hoặc gửi dữ liệu theo từng phần là chi tiết I/O sau quyết định chọn nội dung.

**Trả kết quả trực tiếp:** `return 200 "ok"`, `return 403`, `return 301 ...` có thể hoàn tất request ngay ở phase rewrite tương ứng, không nhất thiết chờ `CONTENT`.

**Reverse proxy:** `proxy_pass` chọn upstream, chuẩn bị request cho backend, kết nối hoặc tái sử dụng kết nối đến backend, chuyển request, đọc response rồi chuyển về client. Các thao tác chờ socket không buộc worker dừng phục vụ các kết nối khác.

Ví dụ:

~~~nginx
upstream api_backend {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    keepalive 16;
}

location /api/ {
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://api_backend;
}
~~~

Nginx có thể cân bằng các request qua các server trong nhóm `upstream` theo thuật toán đã cấu hình (mặc định thường là round robin). `keepalive 16` cho phép mỗi worker giữ các kết nối upstream nhàn rỗi để tái sử dụng; cặp `proxy_http_version 1.1` và `proxy_set_header Connection ""` giúp tránh yêu cầu backend đóng kết nối HTTP/1.1 sau mỗi request.

**Đường dẫn gửi đến backend cần được kiểm tra kỹ.** Với `location /api/` và `proxy_pass http://api_backend;` **không có phần URI** sau tên upstream, request `/api/orders?id=2` thường được chuyển tiếp cùng đường dẫn `/api/orders?id=2` (trong trường hợp chưa rewrite URI theo cách làm thay đổi URI chuyển tiếp). Nếu dùng `proxy_pass http://api_backend/;`, phần `/api/` khớp với prefix location sẽ được thay bằng `/` trong trường hợp prefix location thông thường, nên backend nhận `/orders?id=2`. Khi phối hợp regex location, named location hoặc rewrite, phải đọc quy tắc `proxy_pass` tương ứng vì việc xác định phần URI thay thế có những hạn chế.

### 5.1. Điều gì xảy ra trong lúc chờ upstream?

Một vòng proxy có thể gồm: chọn backend → mở/tái sử dụng kết nối → gửi request → chờ header → truyền response body → hoàn tất. Một số tùy chọn điều chỉnh hành vi:

| Cấu hình | Tác động |
|---|---|
| `proxy_connect_timeout` | Thời gian tối đa được phép cho thao tác thiết lập kết nối với upstream. |
| `proxy_read_timeout` | Giới hạn khoảng chờ **giữa hai lần đọc** từ upstream, không phải giới hạn tuyệt đối cho toàn bộ request. |
| `proxy_request_buffering` | Quyết định việc Nginx đọc/lưu request body trước khi chuyển tiếp hay cố gắng stream đến upstream. |
| `proxy_buffering` | Quyết định việc Nginx đệm response từ upstream; ảnh hưởng bộ nhớ, tệp tạm và độ trễ truyền từng phần. |
| `proxy_next_upstream` | Quy tắc thử upstream tiếp theo ở các tình huống nhất định; số lần thử và tính an toàn của việc gửi lại request cần được cân nhắc. |
| `proxy_cache` | Cho phép cache response theo các điều kiện cấu hình; cache hit có thể tránh liên hệ backend. |

Kết nối **client → Nginx** và kết nối **Nginx → backend** là hai kết nối riêng. Một lỗi kết nối backend có thể khiến Nginx trả 502 hoặc 504 dù client đã hoàn tất TLS handshake với Nginx. Tương tự, `proxy_read_timeout 30s` không có nghĩa mọi request chạy trên 30 giây đều thất bại: timeout này liên quan đến khoảng cách giữa các lần đọc liên tiếp từ upstream.

### 5.2. Từ response đến socket client

Khi Nginx đã có status, header và các phần body, **header filter** rồi **body filter** có thể áp dụng tùy cấu hình: thêm/sửa header phù hợp, nén `gzip`, thực thi các bộ lọc hoặc chuyển body thành từng khối. Nginx gửi dữ liệu qua socket khi có thể ghi; với client chậm, cơ chế I/O và buffering ảnh hưởng tiến độ truyền.

Sau khi request hoàn tất hoặc bị hủy, Nginx ghi thông tin vào access log theo cấu hình. Nếu kết nối client còn phù hợp để tái sử dụng, worker có thể tiếp tục nhận request khác. Với HTTP/2/HTTP/3, việc đóng một stream không đồng nghĩa đóng toàn bộ kết nối.

## 6. Ví dụ cấu hình hoàn chỉnh và lần theo một request

Cấu hình dưới đây mô phỏng Nginx trên cổng 8080. Hai ứng dụng backend lắng nghe tại `127.0.0.1:9001` và `127.0.0.1:9002`; thư mục `/srv/www` chứa nội dung tĩnh. Đây là cấu hình thực hành: cần bảo đảm backend, thư mục và quyền truy cập tồn tại trong môi trường thử nghiệm.

~~~nginx
events {}

http {
    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;
    limit_req_status 429;

    log_format lifecycle
        'id=$request_id client=$remote_addr host=$host '
        'request="$request" status=$status '
        'time=$request_time upstream=$upstream_addr '
        'upstream_status=$upstream_status upstream_time=$upstream_response_time';

    upstream api_backend {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 16;
    }

    server {
        listen 8080 default_server;
        server_name demo.test;

        access_log /var/log/nginx/lifecycle_access.log lifecycle;
        error_log /var/log/nginx/lifecycle_error.log warn;
        client_max_body_size 2m;

        location = /health {
            default_type text/plain;
            return 200 "ok";
        }

        location ^~ /api/ {
            limit_req zone=api_rate burst=20 nodelay;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
            proxy_pass http://api_backend;
        }

        location / {
            root /srv/www;
            index index.html;
            try_files $uri $uri/ =404;
        }
    }
}
~~~

Để quan sát đường đi, gửi một request (sau khi cấu hình đã được nạp và backend thử nghiệm đang chạy):

~~~bash
curl -i -H "Host: demo.test" \
  "http://127.0.0.1:8080/api/orders?status=open"
~~~

**Diễn tiến mong đợi:**

1. **Kết nối:** client mở TCP đến `127.0.0.1:8080`. Cổng này trong ví dụ dùng HTTP, nên không có bước TLS.
2. **Parse request:** Nginx nhận `GET`, URI ban đầu `/api/orders?status=open`, header `Host: demo.test`; query là `status=open`.
3. **Chọn server/location:** listener `8080` chọn server tương ứng, `location ^~ /api/` khớp với `/api/orders` và được giữ lại.
4. **Rewrite:** không có rewrite nào thay URI, nên không cần tìm location lại.
5. **Preaccess:** `limit_req` kiểm tra lưu lượng; khi vượt mức cho phép có thể trả 429 ngay tại Nginx. Nếu không vượt mức thì tiếp tục.
6. **Access/precontent:** ví dụ không cấu hình xác thực hay `try_files` trong location API, nên request tiếp tục đến handler nội dung.
7. **Content/upstream:** `proxy_pass` chọn một backend; request được gửi với đường dẫn `/api/orders?status=open` và các header đã cấu hình. Header `X-Request-ID` mang cùng mã yêu cầu được ghi trong log.
8. **Response/log:** Nginx chuyển status, header và body của backend về client, rồi ghi access log với `$status`, `$upstream_addr`, `$upstream_status` và thời gian xử lý.

Thử đối chiếu với hai đường đi khác:

- `GET /health` khớp location chính xác; `return 200` tạo nội dung ngay trong xử lý rewrite của location, **không gọi backend**.
- `GET /missing.html` chọn `location /`; `try_files` thử đường dẫn ở `/srv/www` và trả 404 nếu không tồn tại, **không có upstream**.

Nếu backend cần URL `/orders` thay cho `/api/orders`, cần điều chỉnh việc chuyển URI có chủ đích, chẳng hạn dùng `proxy_pass http://api_backend/;` trong prefix location phù hợp.

### Thêm TLS/HTTPS thì thứ tự thay đổi ở đâu?

Với `listen 443 ssl`, Nginx xử lý TLS handshake (SNI, chứng chỉ, phiên bản TLS, ALPN) **trước khi** phân tích request và chọn `location`. Sau khi có HTTP request, các phase rewrite/access/content/log vẫn áp dụng. Khi backend cũng dùng HTTPS, Nginx còn đóng vai trò TLS client trên **kết nối upstream** (`proxy_pass https://...`), là một phiên TLS độc lập với client. Việc xác minh chứng chỉ backend phải được cấu hình phù hợp; HTTPS ở phía client không tự bảo đảm kết nối tới backend đã được xác minh.

## 7. Quan sát và chẩn đoán request bị dừng ở đâu

Để quan sát, cần ghép **status code**, **access log**, **error log** và tình trạng backend. Một status đơn lẻ chưa đủ để kết luận nguyên nhân.

| Hiện tượng | Vị trí cần kiểm tra trước | Điểm cần đối chiếu |
|---|---|---|
| TLS handshake thất bại, client không nhận HTTP response | Trước khi có request/HTTP phase | Chứng chỉ, SNI, listener, phiên bản TLS, error log |
| 400 hoặc header quá lớn | Phân tích request/header | Cú pháp request, giới hạn header, error log |
| 413 Request Entity Too Large | Kiểm tra giới hạn body | `client_max_body_size`, kích thước upload |
| 301/302 bất ngờ | Rewrite hoặc logic ứng dụng | `return`, `rewrite`, header `Location`, upstream status |
| 403 hoặc 401 trước backend | Access | `deny`, `auth_basic`, `auth_request`, error log |
| 429 trong ví dụ | Preaccess | `limit_req`, `limit_req_status`, mức request đến theo thời gian |
| 404 từ Nginx, không có upstream | Location/precontent/content tĩnh | URI chuẩn hóa, `root`/`alias`, `try_files` |
| 404 nhưng có `$upstream_status=404` | Handler proxy/backend | Đường dẫn truyền tới backend, routing ứng dụng |
| 502 Bad Gateway | Giao tiếp backend | Backend chết, lỗi kết nối, response upstream không hợp lệ, error log |
| 504 Gateway Timeout | Giao tiếp backend | Timeout kết nối/đọc, độ trễ và tiến độ phản hồi upstream |
| 499 trong access log Nginx | Client đóng trước khi request hoàn tất | Client timeout/hủy request, thời gian chờ, tải và trạng thái upstream |

Trong ví dụ, các biến log nên được hiểu như sau:

- `$status` là trạng thái cuối cùng Nginx gửi/ghi nhận cho request.
- `$upstream_addr` chỉ địa chỉ backend đã liên hệ; có thể xuất hiện nhiều giá trị khi có thử lại, hoặc dấu `-` khi request không đi đến upstream.
- `$upstream_status` và `$upstream_response_time` cho thấy kết quả và thời gian liên quan đến upstream; nhiều giá trị có thể tương ứng nhiều lần thử.
- `$request_time` đo thời gian xử lý request nhìn từ phía Nginx, bao gồm các hoạt động liên quan client và backend; không đồng nhất với `$upstream_response_time`.
- `$request_id` giúp liên kết access log của Nginx với log ứng dụng nếu Nginx truyền ID này và ứng dụng ghi lại.

Một quy trình điều tra ngắn:

1. Kiểm tra cấu hình bằng `nginx -t`; khi cần nhìn cấu hình đã gộp, dùng `nginx -T` theo quyền quản trị phù hợp.
2. Tái hiện bằng `curl -i` hoặc `curl -v` với Host và URI đúng. Với HTTPS có nhiều virtual host, kiểm tra **cả SNI và Host**; chỉ đổi header Host không nhất thiết đổi SNI.
3. Tìm access log theo thời điểm, request path hoặc `request_id`; so sánh `status` với `upstream_status`.
4. Nếu không có `upstream_addr`, kiểm tra virtual host, location, rewrite, access, `try_files` và việc trả trực tiếp. Nếu có upstream, đối chiếu error log và log backend, timeout, health và đường dẫn gửi lên.
5. Chỉ sau khi xác định vị trí lỗi mới sửa directive tương ứng rồi kiểm tra lại trên chính request đã tái hiện.

**Lưu ý về địa chỉ client:** `X-Forwarded-For` có thể chứa giá trị do client hoặc proxy phía trước đưa vào. Nếu dùng nó để giới hạn lưu lượng hoặc phân quyền, phải cấu hình danh sách proxy đáng tin cậy cùng cơ chế Real IP cho đúng; không mặc nhiên tin mọi header do bên ngoài gửi đến.

## 8. Các biến thể thực tế vẫn đi qua cùng kiến trúc

**WebSocket.** Client thường bắt đầu bằng HTTP/1.1 request với header yêu cầu nâng cấp. Nginx kiểm tra location và access như request HTTP khác; khi proxy WebSocket, cần chuyển đúng các header `Upgrade` và `Connection` để backend chấp nhận. Sau phản hồi `101 Switching Protocols`, kết nối được dùng để trao đổi dữ liệu hai chiều, và cách đóng/timeout khác với một response body ngắn thông thường.

**gRPC.** gRPC thường chạy trên HTTP/2; Nginx dùng `grpc_pass` làm handler nội dung. Vẫn có lựa chọn virtual server/location và các bước kiểm soát tương ứng, nhưng định dạng trao đổi và kết nối upstream cần cấu hình theo gRPC/HTTP/2, không thể coi như một request HTTP/1.1 đơn giản.

**Cache.** Khi có `proxy_cache` phù hợp, handler proxy có thể phục vụ nội dung từ cache thay vì tạo yêu cầu tới backend. Request vẫn được chọn location, áp dụng các kiểm soát đã cấu hình và ghi log; dấu hiệu không có kết nối upstream trong một request cache hit không tự động là lỗi. Nếu cần phân tích rõ, thêm `$upstream_cache_status` vào định dạng log.

**Subrequest.** Các module như `auth_request` có thể tạo request nội bộ để hỏi dịch vụ xác thực. Subrequest có vòng xử lý riêng; số dòng access log không nhất thiết bằng số hoạt động nội bộ vì logging subrequest phụ thuộc cấu hình. Vì vậy cần phân biệt request chính với yêu cầu con khi phân tích lưu lượng.

## 9. Bài tập tự kiểm tra

1. Vì sao một trình duyệt có thể gửi nhiều request qua cùng một kết nối HTTPS nhưng Nginx vẫn cần chọn `location` cho từng request?
2. Với cấu hình có `location /api/` và regex `location ~* \.js$`, điều gì có thể xảy ra với `/api/app.js`? Thêm `^~` vào đâu để bảo vệ định tuyến API?
3. Một request nhận 429 và access log không có `$upstream_addr`. Hãy chỉ ra phase nhiều khả năng kết thúc request và lý do backend không ghi log.
4. Khi đổi `rewrite ... last` thành `rewrite ... break`, handler nội dung cuối cùng có thể thay đổi ra sao?
5. Nếu client nhận 504 nhưng bắt tay TLS thành công, bạn sẽ kiểm tra kết nối nào và những loại timeout nào trước?
6. Với `proxy_pass http://api_backend;` và `proxy_pass http://api_backend/;` trong `location /api/`, hãy dự đoán URI backend nhận cho `GET /api/orders?page=2` rồi kiểm chứng bằng log ứng dụng.
7. Một request `/health` trả 200, một request `/api/orders` trả 502, cả hai cùng vào cổng 8080. Hãy chỉ ra các giai đoạn chung và điểm hai đường đi tách nhau.

Có thể thực hành bằng cách viết một request ID vào access log, gửi ba loại request `/health`, `/missing.html` và `/api/orders`, rồi giải thích từng dòng log dựa trên phase mà request đã đi qua.
