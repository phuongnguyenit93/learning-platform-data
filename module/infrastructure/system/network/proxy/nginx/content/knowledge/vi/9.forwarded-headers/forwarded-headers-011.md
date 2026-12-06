# Ẩn hoặc cho phép header phản hồi bằng proxy_hide_header và proxy_pass_header

## 1. Bài toán và mục tiêu

Trong chương **Header và IP gốc** của module **NETWORK_PROXY_NGINX**, Nginx được sử dụng làm web server và reverse proxy: chọn virtual host, xử lý `location`, chuyển tiếp tới `upstream`, cân bằng tải, kết thúc TLS/HTTPS, cache, hỗ trợ WebSocket/gRPC, áp chính sách truy cập và ghi log để chẩn đoán lỗi trước backend.

Khi Nginx nhận **phản hồi** từ backend, nó có thể chuyển các HTTP response header về client, ẩn một số trường do upstream trả, hoặc thêm những trường mới. Ví dụ, backend trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Powered-By: Framework/Example
X-Internal-Node: backend-03
X-Request-ID: abcd-1234
Cache-Control: private, no-store

{"ok":true}
```

Hệ thống có thể muốn **không lộ** tên framework hay node nội bộ, đồng thời **giữ** `Content-Type`, `X-Request-ID` và `Cache-Control` để ứng dụng khách hoạt động đúng. Hai directive của Nginx liên quan trực tiếp:

- `proxy_hide_header`: chỉ định **tên response header từ upstream không được chuyển tới client**.
- `proxy_pass_header`: cho phép chuyển **một response header từ upstream vốn bị Nginx ngăn mặc định hoặc bị đánh dấu ẩn** theo chính sách hiệu lực.

Sau bài này, bạn có thể:

1. Phân biệt header của **request Nginx gửi upstream** với header của **response upstream gửi về client**.
2. Viết đúng cú pháp, context và tác dụng của `proxy_hide_header` và `proxy_pass_header`.
3. Hiểu các header Nginx ẩn mặc định, đặc biệt `Date`, `Server`, `X-Pad` và nhóm `X-Accel-*`.
4. Xác định vì sao ẩn một response header không nhất thiết tắt chức năng mà header ấy điều khiển, chẳng hạn cache hoặc `X-Accel-Redirect`.
5. Thiết kế chính sách response header an toàn cho API, CORS, authentication, cookie, redirect và logging.
6. Kiểm chứng kết quả bằng một lab **hai virtual host Nginx** và các lệnh `curl`, thay vì suy luận từ cấu hình đơn thuần.

> **Phạm vi:** Các directive này thuộc HTTP reverse proxy với `proxy_pass` trong `ngx_http_proxy_module`. Đối với gRPC, FastCGI hoặc các giao thức khác, dùng directive của module tương ứng; không giả định `proxy_hide_header` tác động lên tất cả kiểu upstream.

## 2. Header phản hồi nằm ở chặng nào?

```mermaid
flowchart LR
    C["Client"] -->|"HTTP request"| N["Nginx reverse proxy"]
    N -->|"HTTP request; proxy_set_header có thể sửa header"| B["Backend"]
    B -->|"HTTP response + response headers"| N
    N -->|"HTTP response sau lọc; hide/pass/add"| C
```

Có hai hướng dữ liệu riêng biệt:

| Chiều | Ví dụ header | Directive liên quan |
| --- | --- | --- |
| **Client → Nginx → upstream** (request) | `Host`, `Authorization`, `X-Forwarded-For`, `X-Request-ID` | `proxy_set_header`, `proxy_pass_request_headers` |
| **Upstream → Nginx → client** (response) | `Set-Cookie`, `Cache-Control`, `Location`, `X-Powered-By` | `proxy_hide_header`, `proxy_pass_header`, `proxy_redirect`, `add_header` |
| **Do Nginx tạo ở response** | `Server`, `Date`, `X-Request-ID` do `add_header` | Các bộ lọc và directive ở tầng response của Nginx |

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    # Chiều REQUEST: Nginx gửi giá trị này tới backend.
    proxy_set_header X-Request-ID $request_id;

    # Chiều RESPONSE: giấu trường backend trả về.
    proxy_hide_header X-Powered-By;

    # Chiều RESPONSE: Nginx tạo trường để gửi client.
    add_header X-Request-ID $request_id always;
}
```

`proxy_hide_header X-Powered-By;` không làm mất trường đó trong bộ nhớ hay log của backend, cũng không cấm client tự gửi `X-Powered-By` trong request. Nó chỉ tác động tới **quá trình tạo response từ upstream đi qua Nginx**.

Một lỗi thiết kế thường gặp là muốn giấu `Authorization` **trong request tới backend** nhưng lại viết `proxy_hide_header Authorization;`. Muốn thay đổi request, cần xem `proxy_set_header Authorization "";` trong ngữ cảnh và hợp đồng xác thực phù hợp; còn `proxy_hide_header` xử lý response.

## 3. Cú pháp của proxy_hide_header

Cấu trúc:

```nginx
proxy_hide_header ten-truong;
```

Directive này nhận **một tên response header mỗi lần khai báo** và kết thúc bằng dấu `;`. Nó có thể xuất hiện trong context `http`, `server` hoặc `location`.

Ví dụ:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            proxy_pass http://app_backend;

            proxy_hide_header X-Powered-By;
            proxy_hide_header X-Internal-Node;
            proxy_hide_header X-Internal-Debug;
        }
    }
}
```

Nếu upstream trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Powered-By: Framework/Example
X-Internal-Node: backend-03
X-Internal-Debug: verbose-detail
X-Request-ID: req-456
Cache-Control: no-store
```

thì ba trường `X-Powered-By`, `X-Internal-Node` và `X-Internal-Debug` được cấu hình ẩn sẽ không được Nginx chuyển nguyên trạng tới client; các trường khác còn phụ thuộc cấu hình và xử lý HTTP liên quan.

### 3.1. Quy tắc sử dụng

- Tên header HTTP được so khớp **không phân biệt chữ hoa/chữ thường**. `X-Powered-By` và `x-powered-by` chỉ cùng một trường theo giao thức.
- Cần khai báo **từng tên header**. `proxy_hide_header` không phải bộ lọc regex, không hỗ trợ wildcard theo kiểu `X-Internal-*` để tự chặn mọi tên cùng tiền tố.
- Nếu header được yêu cầu ẩn **không tồn tại trong response upstream**, directive không tạo lỗi hay tự thêm trường mới.
- Nếu upstream gửi nhiều field line cùng tên, chẳng hạn nhiều `Set-Cookie`, chính sách ẩn theo **tên trường**; đừng dựa vào nó để lọc riêng từng cookie hoặc một giá trị cụ thể.
- Đặt directive ở context của tuyến proxy cần kiểm soát. Không cần áp một tập chặn giống nhau cho tất cả API khi hợp đồng response khác nhau.

Để ẩn nhiều tên, khai báo nhiều directive:

```nginx
location /reports/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_hide_header X-Powered-By;
    proxy_hide_header X-Backend-Node;
    proxy_hide_header X-Internal-Trace;
}
```

Nginx **không** tự che giá trị cùng nội dung ở một header khác, trong body JSON hoặc trang lỗi do ứng dụng tạo. Việc ẩn header giảm thông tin lộ ra ở response, nhưng không thay thế thiết kế và cấu hình bảo mật của backend.

## 4. Những header Nginx ẩn mặc định

Với HTTP proxy, Nginx không chuyển một số trường từ response upstream theo mặc định, trong đó có:

- `Date`.
- `Server`.
- `X-Pad`.
- Nhóm header `X-Accel-*`, ví dụ `X-Accel-Redirect`, `X-Accel-Expires`, `X-Accel-Buffering`.

Đây là **chính sách đối với header có nguồn gốc từ upstream**; các header do Nginx tự sinh và logic xử lý riêng là chuyện khác.

| Header upstream | Hành vi thường gặp khi đi qua Nginx mặc định | Lưu ý |
| --- | --- | --- |
| `X-Powered-By` | Thường được chuyển nếu không ẩn riêng | Có thể tiết lộ framework/version |
| `X-Request-ID` | Thường được chuyển nếu không ẩn riêng | Cần thống nhất nguồn tạo ID |
| `Content-Type` | Được dùng/chuyển theo xử lý response HTTP | Đừng ẩn tùy tiện: client cần biết kiểu nội dung |
| `Cache-Control` | Thường được chuyển và còn ảnh hưởng logic cache | Ẩn khỏi client không tương đương bỏ ảnh hưởng tại proxy |
| `Set-Cookie` | Thường được chuyển và có tác động đến caching | Ẩn có thể làm hỏng login/session |
| `Date`, `Server` | Upstream header mặc định không đi qua nguyên trạng | Nginx có thể tự tạo `Date`/`Server` của mình |
| `X-Pad` | Mặc định không chuyển nguyên trạng | Có thể cho phép bằng `proxy_pass_header X-Pad;` |
| `X-Accel-*` | Mặc định không chuyển nguyên trạng | Một số trường có **tác dụng điều khiển Nginx**; phải phân biệt “ẩn” với “không xử lý” |

### 4.1. Ẩn Server của upstream có xóa Server của Nginx không?

**Không.** Ví dụ backend trả `Server: backend-framework`; Nginx thường giấu header `Server` từ upstream nhưng vẫn có thể phát:

```http
Server: nginx
Date: Sun, 06 Dec 2026 06:00:00 GMT
```

Đây chỉ là **ví dụ dạng header**, không phải kết quả của một lần chạy. `proxy_hide_header Server;` không phải cơ chế xóa mọi header `Server` do Nginx tạo.

Directive `server_tokens off;` thường dùng để không đưa **số phiên bản Nginx** vào header `Server` và một số trang lỗi do Nginx tạo, nhưng nó không đồng nghĩa xóa hoàn toàn tên sản phẩm khỏi response. Nếu tổ chức yêu cầu một chính sách output header cụ thể, cần xét phiên bản/build/module, các proxy khác và kiểm thử kết quả thực tế.

### 4.2. Vì sao Date và X-Accel không giống X-Powered-By?

`X-Powered-By` thường chỉ là metadata. Trong khi đó, `Date` liên quan đến thời điểm phản hồi và xử lý HTTP, còn nhiều header `X-Accel-*` là tín hiệu mà Nginx hiểu để thực hiện chức năng nội bộ. Vì vậy “không thấy header ở client” **không chứng minh Nginx đã bỏ qua ý nghĩa của nó**.

## 5. Cú pháp của proxy_pass_header

Dạng cơ bản:

```nginx
proxy_pass_header ten-truong;
```

Cũng giống `proxy_hide_header`, directive này dùng trong context `http`, `server` hoặc `location` và nhận một tên header mỗi lần.

Ví dụ:

```nginx
location /debug/ {
    proxy_pass http://127.0.0.1:9000;

    # X-Pad vốn thuộc nhóm Nginx không chuyển mặc định.
    proxy_pass_header X-Pad;
}
```

Nếu upstream có `X-Pad: lab-marker`, việc cho phép tương ứng giúp header này xuất hiện trong response phía client (trừ khi còn cơ chế/lớp khác thay đổi kết quả). Nếu upstream không gửi `X-Pad`, directive không tự tạo nó.

### 5.1. “Pass” không có nghĩa “thêm header”

`proxy_pass_header` **không** giống `add_header`:

```nginx
# Chỉ cho phép một trường thực sự có trong upstream response được chuyển qua.
proxy_pass_header X-Pad;

# Tạo response header do Nginx sở hữu.
add_header X-Edge-Name "nginx-edge" always;
```

Cũng không nên hiểu `proxy_pass_header` là “whitelist chỉ cho phép những header được liệt kê”: **các header upstream thông thường vốn đã có thể được chuyển tiếp**. Directive chủ yếu dùng cho những trường Nginx mặc định giấu hoặc được áp quy tắc ẩn mà bạn có lý do cụ thể để cho phép.

### 5.2. Khi nào nên dùng?

- Một backend hoặc một bài lab dùng `X-Pad` và client thật sự cần thấy trường ấy.
- Chính sách hệ thống yêu cầu giữ một header upstream có ý nghĩa, nhưng trong tuyến proxy hiện tại header đó bị ẩn theo cấu hình hiệu lực.
- Cần kiểm thử đường đi của một header vốn thường bị Nginx ẩn, để hiểu hành vi và xác nhận quy tắc đang áp dụng.

**Không mặc định bật `proxy_pass_header` cho `X-Accel-*` trong hệ thống thực.** Một số trường thuộc nhóm này mang ý nghĩa điều khiển Nginx; việc lộ chúng tới client không tự vô hiệu hóa hành vi nội bộ, thậm chí có thể tiết lộ thông tin về cấu trúc backend. Chỉ làm khi có hợp đồng giao thức rõ ràng.

### 5.3. Tránh khai báo mâu thuẫn cùng một tên ở cùng context

Ví dụ khó hiểu:

```nginx
# Không nên tạo cấu hình nhập nhằng kiểu này mà thiếu kiểm thử:
proxy_hide_header X-Debug-Tag;
proxy_pass_header X-Debug-Tag;
```

Khi cần thay đổi chính sách, hãy xác định **hành vi mong muốn cuối cùng** tại location cụ thể và chỉ cấu hình những directive cần thiết. Trường hợp kế thừa từ `http` hoặc `server` rồi đổi hành vi ở `location` cần được xác minh bằng `nginx -T` và thử HTTP thực tế. Đừng dựa vào suy luận “dòng cuối luôn thắng” như đang xử lý một file khóa–giá trị thông thường.

## 6. Chọn đúng directive cho đúng vấn đề

Nginx có nhiều directive liên quan header và proxy. Chúng không thể thay thế cho nhau:

| Mong muốn | Cơ chế phù hợp | Chiều hoặc hiệu ứng |
| --- | --- | --- |
| Đặt `Host`, `X-Forwarded-For` gửi backend | `proxy_set_header` | Thay đổi **request tới upstream** |
| Không gửi `Authorization` từ request sang backend | `proxy_set_header Authorization "";` | Loại bỏ request header ở upstream, nếu hợp đồng cho phép |
| Không chuyển `X-Powered-By` từ backend về client | `proxy_hide_header X-Powered-By;` | Lọc **response header từ upstream** |
| Cho phép `X-Pad` của backend xuất hiện phía client | `proxy_pass_header X-Pad;` | Cho qua response header vốn bị ẩn |
| Thêm `X-Request-ID` vào response do Nginx tạo | `add_header X-Request-ID $request_id always;` | Tạo response header |
| Thay đổi header `Location`/`Refresh` của upstream redirect | `proxy_redirect` | Rewrite đích redirect theo quy tắc |
| Không xử lý một số header điều khiển upstream | `proxy_ignore_headers` với tên được hỗ trợ | Ảnh hưởng **cách Nginx diễn giải header**, không chỉ hiển thị |
| Chặn hoặc xử lý response lỗi từ upstream | `proxy_intercept_errors` và `error_page` | Ảnh hưởng nội dung/định tuyến của response |
| Ẩn trường trong body JSON | Sửa backend hoặc cơ chế xử lý nội dung được thiết kế riêng | Không phải nhiệm vụ `proxy_hide_header` |

**Ví dụ:** ứng dụng trả:

```http
HTTP/1.1 302 Found
Location: http://backend.internal/login
X-Powered-By: ExampleApp
```

Để không lộ framework, dùng `proxy_hide_header X-Powered-By;`. Nhưng để client được chuyển tới đúng tên miền public, cần xem `proxy_redirect` hoặc để ứng dụng tạo redirect tuyệt đối phù hợp. Nếu chỉ `proxy_hide_header Location;`, client có thể nhận 302 **không có đích chuyển hướng**, làm hỏng luồng đăng nhập.

## 7. Lab tự chứa: hai virtual host trên cùng một Nginx

Lab sau **không cần cài một web framework riêng**: Nginx ở cổng `18081` đóng vai backend trả các header mẫu; Nginx ở cổng `18080` đóng vai reverse proxy lọc và cho phép một số header.

Lưu cấu hình này vào **một tệp Nginx riêng trong môi trường lab**, rồi chạy một tiến trình Nginx thử nghiệm với tệp đó. Đây là cấu hình cấp `main` hoàn chỉnh; không dán cả khối `events`/`http` vào bên trong `http` của cấu hình production hiện có.

```nginx
# nginx-response-headers-lab.conf — chỉ dùng trong lab
worker_processes 1;
pid /tmp/nginx-response-headers-lab.pid;
error_log /tmp/nginx-response-headers-lab-error.log notice;

events {
    worker_connections 1024;
}

http {
    access_log /tmp/nginx-response-headers-lab-access.log;

    # Backend giả lập: chỉ nhận kết nối loopback ở cổng 18081.
    server {
        listen 127.0.0.1:18081;
        server_name backend.example.test;

        location = /demo {
            default_type text/plain;

            add_header X-Powered-By "DemoBackend/1" always;
            add_header X-Internal-Trace "internal-only" always;
            add_header X-Pad "pad-from-backend" always;
            add_header X-Lab-Feature "visible-by-default" always;

            return 200 "backend ok\n";
        }
    }

    # Reverse proxy: client truy cập loopback cổng 18080.
    server {
        listen 127.0.0.1:18080;
        server_name api.example.test;

        location = /demo {
            proxy_pass http://127.0.0.1:18081;

            # Ẩn hai trường không muốn công bố.
            proxy_hide_header X-Powered-By;
            proxy_hide_header X-Internal-Trace;

            # Cho phép X-Pad, vốn bị Nginx giấu mặc định.
            proxy_pass_header X-Pad;
        }
    }
}
```

### 7.1. Kiểm tra và chạy trên máy lab

Ví dụ tệp được lưu ở đường dẫn tuyệt đối `/tmp/nginx-response-headers-lab.conf`. Nếu máy đã có Nginx service khác, cần đảm bảo **cổng 18080/18081 chưa dùng** và file PID riêng không trùng dịch vụ khác.

```bash
# Kiểm tra cú pháp từ chính file cấu hình lab.
sudo nginx -t -c /tmp/nginx-response-headers-lab.conf

# Khởi động tiến trình lab; chỉ làm khi cú pháp hợp lệ.
sudo nginx -c /tmp/nginx-response-headers-lab.conf

# Gọi trực tiếp backend giả lập.
curl -i http://127.0.0.1:18081/demo

# Gọi qua reverse proxy.
curl -i http://127.0.0.1:18080/demo

# Kết thúc đúng tiến trình lab khi không dùng nữa.
sudo nginx -s quit -c /tmp/nginx-response-headers-lab.conf
```

Trên máy có cấu hình mặc định hoặc container đặc thù, đường dẫn tệp/công cụ quản lý tiến trình có thể khác. Không khởi động thêm một daemon cùng PID/cổng với dịch vụ đang chạy. Nếu dùng image Nginx trong container, có thể đưa tệp vào container lab và chạy theo cách quản lý container thay vì chạy thêm một daemon trên máy.

### 7.2. Kết quả dự kiến

| Header | Gọi trực tiếp `18081` | Gọi qua proxy `18080` |
| --- | --- | --- |
| `X-Powered-By: DemoBackend/1` | Có | **Không có** |
| `X-Internal-Trace: internal-only` | Có | **Không có** |
| `X-Pad: pad-from-backend` | Có | **Có**, nhờ `proxy_pass_header X-Pad;` |
| `X-Lab-Feature: visible-by-default` | Có | **Có**, vì không bị ẩn |
| `Server` | Do Nginx backend giả lập phát | Do lớp Nginx gửi client phát; không suy ra là header Server upstream được chuyển nguyên |
| `Content-Type: text/plain` | Có | Thường có, giúp client hiểu body |

Body `backend ok` phải vẫn xuất hiện khi cả hai đường gọi hoạt động đúng. `proxy_hide_header` chỉ tác động lên tên header, không xóa body.

Muốn xác nhận vai trò của `proxy_pass_header`, hãy tạm bỏ dòng `proxy_pass_header X-Pad;` trong **cấu hình lab**, chạy `nginx -t -c ...`, reload đúng instance lab rồi gọi `curl` lại. Kỳ vọng `X-Pad` không còn xuất hiện qua proxy, trong khi backend trực tiếp vẫn trả nó.

Để reload tiến trình lab sau khi sửa tệp:

```bash
sudo nginx -t -c /tmp/nginx-response-headers-lab.conf
sudo nginx -s reload -c /tmp/nginx-response-headers-lab.conf
```

Chỉ reload khi kiểm tra thành công; kiểm tra log và request sau reload. Các lệnh này là hướng dẫn để **người học** thực hành trong môi trường kiểm soát, không phải một bước triển khai production.

## 8. Thiết kế chính sách cho API thực tế

Ở API công khai, bộ header trả về client là một phần hợp đồng HTTP. Không nên ẩn mọi thứ trông “nội bộ” mà chưa xác định client hoặc proxy khác có dùng tới chúng hay không.

### 8.1. Metadata nội bộ

Các trường như `X-Powered-By`, `X-Backend-Node`, `X-Internal-Trace` có thể tiết lộ framework, hostname, topology hoặc mã lỗi nội bộ. Một cấu hình minh họa:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_hide_header X-Powered-By;
    proxy_hide_header X-Backend-Node;
    proxy_hide_header X-Internal-Trace;
}
```

Nếu ứng dụng vẫn ghi framework/version trong body hoặc header khác, thông tin vẫn lộ. Cần kiểm tra response thực tế với nhiều mã trạng thái: 200, 301/302, 400, 401, 404, 500 và các trang lỗi đặc biệt.

**Đừng nhầm xóa metadata với bảo đảm an toàn hệ thống.** Bản vá, cập nhật phụ thuộc, bảo vệ backend khỏi truy cập trực tiếp và chính sách quyền vẫn cần được thực hiện.

### 8.2. Request ID và tracing

Một API có thể sinh `X-Request-ID` trong backend, còn edge Nginx cũng sinh ID riêng. Nếu có hai ID không thống nhất, log khó đối chiếu.

Một chiến lược cụ thể là để Nginx sở hữu ID trên cả hai chiều:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    # Request tới backend: luôn gửi ID do edge chọn.
    proxy_set_header X-Request-ID $request_id;

    # Response về client: không chuyển ID backend tự tạo,
    # mà phát lại ID của chính request tại edge.
    proxy_hide_header X-Request-ID;
    add_header X-Request-ID $request_id always;
}
```

Cách này phù hợp khi backend ghi lại `X-Request-ID` từ request được edge gửi. Nếu backend có hệ thống trace ID riêng, hãy xác định cách liên kết thay vì tự động vứt bỏ ID đó.

Lưu ý `add_header ... always` cần được đặt và kiểm thử ở đúng context; cách kế thừa `add_header` cũng có quy tắc riêng. Không dùng request ID làm thông tin xác thực hoặc phân quyền.

### 8.3. CORS: sửa một header có thể thay đổi hành vi trình duyệt

Giả sử backend trả:

```http
Access-Control-Allow-Origin: *
```

Nếu chính sách API chỉ cho phép frontend `https://app.example.test`, có thể cần để một lớp duy nhất chịu trách nhiệm CORS. Một ví dụ đơn giản cho API chỉ phục vụ **một origin cố định**, sau khi đã xác định preflight và credentials:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    # Không chuyển CORS origin do backend trả.
    proxy_hide_header Access-Control-Allow-Origin;

    # Dùng chính sách origin do edge quản lý.
    add_header Access-Control-Allow-Origin "https://app.example.test" always;
}
```

Ví dụ **chưa hoàn chỉnh cho mọi API dùng CORS**. Khi dùng cookie/credentials, origin động, `OPTIONS` preflight hoặc nhiều frontend, cần cấu hình đầy đủ `Access-Control-Allow-Credentials`, methods, headers, `Vary: Origin` và cache behavior phù hợp. CORS là chính sách của trình duyệt, **không thay thế xác thực/ủy quyền** của API. Không vừa để backend trả cùng header vừa thêm một bản khác ở edge rồi giả định browser sẽ chọn đúng giá trị.

### 8.4. Cookie và authentication

Hãy cân nhắc kỹ trước khi ẩn:

```nginx
# CẢNH BÁO: có thể làm hỏng phiên đăng nhập!
proxy_hide_header Set-Cookie;

# CẢNH BÁO: có thể làm hỏng thông báo auth HTTP 401!
proxy_hide_header WWW-Authenticate;
```

`Set-Cookie` có thể chứa session ID, CSRF token, chính sách `Secure`, `HttpOnly` và `SameSite`. Nếu không chuyển nó, trình duyệt có thể không thiết lập được session. `WWW-Authenticate` mô tả cơ chế/challenge xác thực cho phản hồi 401; ẩn có thể làm client không biết cách xác thực.

Nếu cần sửa thuộc tính cookie hoặc tên miền/path của cookie do upstream trả, xem các directive proxy cookie tương ứng (`proxy_cookie_domain`, `proxy_cookie_path`, `proxy_cookie_flags` tùy phiên bản hỗ trợ) và hợp đồng ứng dụng. `proxy_hide_header Set-Cookie;` chỉ là **chặn toàn bộ trường** theo tên, không chọn một cookie cụ thể.

### 8.5. Redirect và Location

Một backend có thể trả:

```http
HTTP/1.1 302 Found
Location: http://backend.internal/login
```

Nếu client truy cập qua `https://api.example.test`, URL nội bộ có thể không truy cập được hoặc tiết lộ topology. Chỗ cần sửa thường là cấu hình sinh URL ở backend hoặc `proxy_redirect`:

```nginx
location /api/ {
    proxy_pass http://backend.internal;

    # Minh họa rewrite header Location/Refresh theo đích đã biết.
    proxy_redirect http://backend.internal/ https://api.example.test/;
}
```

Chính sách thực tế còn phụ thuộc đường dẫn và ý định redirect. **Không** dùng `proxy_hide_header Location;` như cách sửa redirect sai địa chỉ: trình duyệt có thể nhận HTTP 3xx mà không biết chuyển đến đâu. Ngoài ra, cần kiểm soát open redirect từ dữ liệu client; `proxy_redirect` không mặc nhiên xử lý mọi URL nguy hiểm.

## 9. Cache-Control, Vary, Set-Cookie và X-Accel: ẩn khác với bỏ qua

Một phản hồi từ upstream có thể mang:

```http
Cache-Control: private, no-store
Vary: Authorization
Set-Cookie: session=example
X-Accel-Expires: 0
```

Các trường này không chỉ để hiển thị: proxy, trình duyệt và các cache trung gian có thể dựa vào chúng để quyết định lưu dữ liệu, phân tách biến thể response hoặc kiểm soát timeout.

**`proxy_hide_header` tác động lên việc chuyển field sang client.** Nó không đồng nghĩa xóa field trước khi Nginx xem xét chính sách cache, và không tự làm Nginx bỏ qua một tín hiệu mà module proxy hiểu.

Ví dụ **không nên làm chỉ để “giúp cache chạy”**:

```nginx
# KHÔNG nên xem đây là cách bật cache:
proxy_hide_header Cache-Control;
proxy_hide_header Set-Cookie;
```

Hệ quả tiềm ẩn:

- Nếu ẩn `Cache-Control: private, no-store`, trình duyệt/cache phía sau có thể **không nhận được giới hạn lưu trữ** mà backend đã chủ động gửi. Đây có thể là lỗi nghiêm trọng khi response chứa dữ liệu riêng tư.
- `Set-Cookie` bị ẩn sẽ làm mất hành vi đăng nhập/session ở client, còn Nginx có thể vẫn xử lý ý nghĩa cookie đối với proxy cache.
- `Vary` bị ẩn có thể khiến cache phía client/CDN xử lý các biến thể không đúng.
- Một số header `X-Accel-*` được Nginx dùng để điều khiển buffering, cache hoặc internal redirect dù nó không chuyển nguyên field ấy sang client.

### 9.1. proxy_ignore_headers điều khiển hành vi khác

`proxy_ignore_headers` cho phép Nginx **bỏ qua việc xử lý một số header upstream nhất định**. Chỉ một tập tên được module hỗ trợ cho mục đích này, chẳng hạn `X-Accel-Redirect`, `X-Accel-Expires`, `X-Accel-Buffering`, `X-Accel-Limit-Rate`, `X-Accel-Charset`, `Expires`, `Cache-Control`, `Set-Cookie`, `Vary` theo khả năng của phiên bản đang chạy.

Ví dụ cần hiểu sự khác nhau:

```nginx
location /download/ {
    proxy_pass http://file_backend;

    # Ẩn field X-Accel-Redirect khỏi client:
    proxy_hide_header X-Accel-Redirect;

    # Chỉ khi chính sách thực sự yêu cầu không làm internal redirect:
    # proxy_ignore_headers X-Accel-Redirect;
}
```

`X-Accel-Redirect` thường đã nằm trong nhóm header Nginx không chuyển mặc định. Tuy nhiên, một upstream response mang trường này **có thể khiến Nginx thực hiện internal redirect** để phục vụ file theo cấu hình. Chỉ “không thấy field ở client” không chứng minh internal redirect đã bị tắt. Nếu backend không đáng tin cậy được phép điều khiển đường dẫn nội bộ, cần thiết kế rõ các location `internal`, quyền truy cập và việc xử lý `X-Accel-Redirect`.

**Cảnh báo:** `proxy_ignore_headers Cache-Control Set-Cookie;` hoặc các biến thể cho phép bỏ qua hướng dẫn cache từ upstream có thể khiến Nginx lưu dữ liệu không được phép nếu cache key/quyền bị thiết kế sai. Không dùng các directive này để “chữa” một vấn đề hiển thị header khi chưa đánh giá rủi ro dữ liệu.

### 9.2. Cache có nhiều tầng

```text
Browser → CDN → Nginx → Backend
```

Nếu Nginx ẩn `Cache-Control` upstream nhưng CDN vẫn cache dựa trên những header khác hoặc quy tắc riêng, hành vi không thể suy ra chỉ từ Nginx. Khi sửa response header có ý nghĩa với cache, cần thử:

1. Request có và không có `Authorization` hoặc session.
2. Response cho các người dùng khác nhau.
3. Lệnh gọi trực tiếp backend, qua Nginx và qua CDN.
4. Header response cuối cùng: `Cache-Control`, `Vary`, `Set-Cookie`, `ETag`, `Age` nếu có.
5. Cache hit/miss ở từng tầng và chính sách purge/invalidation khi thay đổi.

Không kết luận một API riêng tư được cache an toàn chỉ vì Nginx không phát `Set-Cookie` tới trình duyệt.

## 10. Header giao thức và các ranh giới kỹ thuật

Không phải mọi HTTP response header đều là metadata có thể lọc tùy ý.

### 10.1. Content-Type và các header mô tả body

`Content-Type` cho biết kiểu nội dung. `Content-Encoding` mô tả nén; `Content-Length` và `Transfer-Encoding` liên quan truyền tải/framing HTTP; `ETag`, `Last-Modified` và `Vary` ảnh hưởng kiểm tra lại nội dung và cache.

Ví dụ, nếu upstream trả JSON nhưng Nginx loại bỏ `Content-Type`, một số client có thể xử lý dữ liệu sai hoặc áp chính sách bảo mật khác dự kiến. Tương tự, thao tác trên `Content-Length` không phải cách thay đổi body; Nginx có thể có các bộ lọc/hành vi riêng về framing, và việc sửa tùy tiện có nguy cơ gây lỗi giữa các hop.

**Nguyên tắc:** ẩn những trường được xác định rõ là không nên công bố; giữ nguyên hoặc chuyển đổi có chủ đích những header thuộc hợp đồng HTTP.

### 10.2. Hop-by-hop header, WebSocket và gRPC

`Connection`, `Upgrade` và các header hop-by-hop liên quan tới từng chặng kết nối, không có ý nghĩa “chuyển nguyên mọi trường qua mọi proxy” như metadata ứng dụng. WebSocket cần quy trình nâng cấp đúng và thường có cấu hình request-side riêng; một số header của handshake do Nginx xử lý theo giao thức. Không dùng `proxy_pass_header` như giải pháp tổng quát cho WebSocket handshake hỏng.

gRPC qua Nginx dùng `grpc_pass` cùng module gRPC; những directive quản lý header tương ứng như `grpc_hide_header` và `grpc_pass_header` thuộc nhóm riêng. Các ví dụ `proxy_hide_header`/`proxy_pass_header` trong bài không được coi là áp dụng cho `grpc_pass`.

### 10.3. Cấu hình có thể tạo nhiều bản cùng tên

Ví dụ backend đã trả `X-Request-ID` và Nginx dùng:

```nginx
add_header X-Request-ID $request_id always;
```

Nếu không ẩn trường upstream, client có thể thấy **nhiều dòng cùng tên**, hoặc cách thư viện client trình bày giá trị ghép, tùy giao thức và ứng dụng. Tình trạng này khó chẩn đoán nếu chỉ nhìn một API abstraction của client. Nếu Nginx là nơi sở hữu giá trị cuối cùng, nên ẩn bản upstream rồi thêm bản mới như phần 8.2.

Trường hợp `Set-Cookie` đặc biệt: nhiều field cùng tên là hợp lệ để phát nhiều cookie; **không** gộp chúng theo kiểu chuỗi phân cách dấu phẩy rồi coi là một header bình thường.

## 11. Vị trí cấu hình và cách tổ chức chính sách

`proxy_hide_header` và `proxy_pass_header` có context `http`, `server`, `location`. Về nguyên tắc, bạn có thể áp chính sách chung cho một cụm route hoặc áp cho một endpoint cụ thể.

### 11.1. Chính sách theo một route

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /public/ {
        proxy_pass http://public_backend;
        proxy_hide_header X-Powered-By;
        proxy_hide_header X-Internal-Debug;
    }

    location /admin/ {
        proxy_pass http://admin_backend;
        proxy_hide_header X-Powered-By;
        proxy_hide_header X-Internal-Debug;
        proxy_hide_header X-Backend-Node;
    }
}
```

Hai endpoint có yêu cầu khác nhau nên có thể ẩn các tên khác nhau. Khi thêm nhiều chính sách ở các context cha/con, cách Nginx hợp nhất cấu hình phụ thuộc directive và module; **đừng coi các danh sách ở cấp cha/con đương nhiên được cộng dồn theo trực giác**. Dùng `nginx -T` để kiểm tra cấu hình trên đĩa đã include và kiểm chứng response thật ở từng route.

### 11.2. Dùng snippet cho nhiều location

```nginx
# Nội dung file /etc/nginx/snippets/hide-internal-response-headers.conf
proxy_hide_header X-Powered-By;
proxy_hide_header X-Internal-Debug;
proxy_hide_header X-Backend-Node;
```

Áp dụng:

```nginx
location /api/ {
    proxy_pass http://api_backend;
    include /etc/nginx/snippets/hide-internal-response-headers.conf;
}

location /reports/ {
    proxy_pass http://report_backend;
    include /etc/nginx/snippets/hide-internal-response-headers.conf;
}
```

Snippet giúp nhìn rõ từng policy khi review. Các file include chỉ có hiệu lực tại context gọi, nên snippet phải chứa directive hợp lệ ở `location` và cần được quản lý phiên bản cùng config Nginx.

### 11.3. Cấu hình từ Ingress Controller hoặc API Gateway

Khi Nginx được một Ingress Controller, API Gateway hoặc hệ thống template quản lý, file cấu hình thực tế có thể được **sinh tự động**. Thay file đang chạy bằng tay dễ bị controller ghi đè hoặc gây lệch giữa các instance. Cần áp chính sách response header qua cơ chế cấu hình chính thức của controller hoặc công cụ phát hành, sau đó xác minh header ở đường truy cập public.

Trong mô hình có nhiều hop, một header không xuất hiện ở client có thể bị lọc bởi Nginx, CDN, gateway hoặc backend. Cần xác định chính xác nơi đã thay đổi header trước khi chỉnh sai tầng.

## 12. Kiểm thử và chẩn đoán kết quả

### 12.1. Kiểm tra cú pháp và các tệp include

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` giúp phát hiện sai cú pháp, context, tên directive hoặc file include chưa tải được. `nginx -T` in cấu hình đã đọc, giúp tìm các `proxy_hide_header`/`proxy_pass_header` ở nhiều nơi.

**Cả hai lệnh đều không chứng minh** header cuối cùng đã đúng: cần gửi request và xem phản hồi thực tế. `nginx -T` có thể chứa thông tin cấu hình nhạy cảm, nên kiểm soát cách lưu/chia sẻ output.

### 12.2. Quan sát header với curl

Với lab phần 7:

```bash
# In cả status line, headers và body.
curl -i http://127.0.0.1:18081/demo
curl -i http://127.0.0.1:18080/demo

# Chỉ xem headers để dễ so sánh; vẫn gửi GET.
curl -sS -D - -o /dev/null http://127.0.0.1:18080/demo
```

Vì `curl -I` gửi **HEAD request** (có thể được backend xử lý khác GET), nên khi kiểm chứng hành vi của một API, `curl -sS -D - -o /dev/null` thường tiện hơn để xem header của một lần GET.

Để thử virtual host trên cổng khác, dùng header Host khi HTTP hoặc `--resolve` khi HTTPS và cần giữ tên miền/SNI:

```bash
# Giả sử API có listener HTTPS ở cổng 443 và chứng chỉ hợp lệ:
curl -sS -D - -o /dev/null \
  --resolve api.example.test:443:127.0.0.1 \
  https://api.example.test/api/health
```

Tránh dùng `-k` làm cách mặc định bỏ qua lỗi chứng chỉ trong bài test production.

### 12.3. Kiểm tra nhiều mã trạng thái

Không chỉ thử 200. Một backend có thể thêm header trong response lỗi hoặc redirect mà không có ở response thành công:

| Request hoặc tình huống | Điều cần xem |
| --- | --- |
| 200 JSON bình thường | `Content-Type`, `X-Powered-By`, request ID, cache header |
| 302 chuyển hướng | `Location` và hostname đích, header metadata còn sót |
| 401/403 | `WWW-Authenticate`, cookie, CORS, thông tin nội bộ trong error response |
| 404 backend | Metadata/framework trong trang lỗi, header của Nginx hay backend |
| 502/504 do Nginx tạo | `proxy_hide_header` có thể không tác động vì **không có response upstream hợp lệ** |
| Response có `Set-Cookie` | Cookie có tới browser không, cache có chính sách đúng không |
| Response từ cache hit | Header được tạo/lọc ra sao ở lần cache hit so với cache miss |

Đặc biệt, một error page **do Nginx tự tạo** (ví dụ 502 khi không kết nối được upstream) không được giải quyết bằng cách “ẩn header response upstream” vì lúc ấy không có header upstream tương ứng. Đặt mục tiêu kiểm thử theo **nguồn phát response**.

### 12.4. Ma trận chẩn đoán

| Triệu chứng | Khả năng cần kiểm tra | Bước xác minh |
| --- | --- | --- |
| `X-Powered-By` vẫn xuất hiện | Response không đi qua location đã cấu hình, header do hop sau thêm, hoặc policy chưa được reload | So sánh từng hop, kiểm tra `nginx -T`, log route |
| Không thấy `X-Pad` dù đã cho phép | Upstream không gửi field, policy khác ẩn, header bị tầng sau lọc | Gọi trực tiếp backend và Nginx, xem header raw |
| Vẫn có `Server: nginx` sau `proxy_hide_header Server;` | Header do Nginx phát, không phải bản upstream | Xác định lớp tạo response; hiểu phạm vi `server_tokens` |
| Login/session đột nhiên hỏng | `Set-Cookie` hoặc auth-related header bị ẩn | So sánh luồng login, 302, 401 và cookie jar |
| Trình duyệt báo lỗi CORS | Header `Access-Control-Allow-*` bị ẩn/ghi trùng hoặc preflight không đúng | Xem response OPTIONS và request thực, Origin và credentials |
| Redirect không hoạt động | `Location` bị ẩn, rewrite sai | Xem status + Location ở phản hồi 3xx đầu tiên |
| Cache phân phối dữ liệu nhầm | Ẩn `Cache-Control`/`Vary` hoặc hiểu sai proxy cache | Đối chiếu backend, proxy, CDN và cache key |
| File tải về không theo dự kiến | `X-Accel-Redirect` được xử lý nội bộ hoặc URI nội bộ sai | Xem log và cấu hình `internal`/`proxy_ignore_headers` |
| Header chỉ thiếu ở một instance | Không đồng bộ release hoặc template | So sánh config/version và thử từng instance |
| Header xuất hiện khi gọi backend nhưng mất ngoài Internet | Bị ẩn ở Nginx hoặc gateway/CDN kế tiếp | Kiểm tra tuần tự từng chặng |

Có thể ghi request ID ở Nginx và backend để đối chiếu từng phản hồi. Nếu ghi chi tiết header, phải **loại bỏ cookie, token và dữ liệu nhạy cảm** khỏi log chia sẻ.

## 13. Bài tập thực hành

### Bài tập 1: dự đoán header cuối

Backend trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Powered-By: Example/1
X-Internal-Node: node-a
X-App-Status: ready
```

Nginx:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_hide_header X-Powered-By;
    proxy_hide_header X-Internal-Node;
}
```

**Câu hỏi:** Những trường nào còn có thể được gửi tới client? Có chắc client không thấy `Server`?

**Đáp án định hướng:** `Content-Type` và `X-App-Status` thường vẫn được chuyển; `X-Powered-By` và `X-Internal-Node` bị ẩn. Client vẫn có thể thấy `Server: nginx` do Nginx phát, dù bản `Server` của upstream mặc định không được chuyển nguyên trạng.

### Bài tập 2: phân biệt hide và pass

Backend giả lập trả `X-Pad: test-marker`. Nginx có:

```nginx
location /demo {
    proxy_pass http://127.0.0.1:18081;
}
```

**Yêu cầu:** giải thích vì sao client thường không thấy `X-Pad`; thêm đúng một directive để cho phép nó.

**Đáp án:** `X-Pad` thuộc nhóm Nginx mặc định không chuyển từ upstream. Thêm `proxy_pass_header X-Pad;` vào location và kiểm thử response thực.

### Bài tập 3: nhận diện directive sai chiều

Nhóm backend đề nghị “không gửi `Authorization` của client cho backend”. Một người đề xuất:

```nginx
proxy_hide_header Authorization;
```

**Yêu cầu:** sửa và giải thích.

**Đáp án:** `proxy_hide_header` xử lý **response từ upstream**, nên không giải quyết đề bài. Để không chuyển request header `Authorization` tới upstream (với điều kiện backend không cần nó), dùng `proxy_set_header Authorization "";` trong location. Nếu backend cần danh tính, phải thay bằng cơ chế tin cậy được xác minh, không xóa tùy tiện.

### Bài tập 4: đánh giá chính sách cache

Backend trả `Cache-Control: private, no-store` và `Set-Cookie: session=...`. Nhóm vận hành đề nghị thêm:

```nginx
proxy_hide_header Cache-Control;
proxy_hide_header Set-Cookie;
```

**Câu hỏi:** vì sao đây không phải cách đơn giản để bật cache và có thể làm hỏng hệ thống?

**Đáp án định hướng:** ẩn field ở response không tương đương thay quy tắc proxy cache. Mất `Cache-Control` có thể làm cache downstream bỏ qua hạn chế lưu trữ; mất `Set-Cookie` khiến browser không thiết lập session. Muốn cache an toàn phải thiết kế cache key, dữ liệu công khai/riêng tư, `Vary`, authorization, cookie và chính sách invalidation.

### Bài tập 5: trace request xuyên các tầng

Một API trả `X-Request-ID` do backend tạo; Nginx muốn phát ID của mình để người dùng gửi mã hỗ trợ, nhưng backend vẫn cần một ID để đối chiếu log.

**Yêu cầu:** đề xuất cấu hình đồng nhất.

**Đáp án gợi ý:**

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header X-Request-ID $request_id;
    proxy_hide_header X-Request-ID;
    add_header X-Request-ID $request_id always;
}
```

Backend phải log ID từ request đã nhận; Nginx phát cùng ID về client. Nếu hệ thống trace có ID riêng, cần lưu mapping hoặc truyền theo chuẩn tracing được dùng.

### Bài tập 6: tự kiểm tra

1. Vì sao `proxy_pass_header X-Foo;` không tự thêm `X-Foo` nếu upstream không trả?
2. Tại sao `proxy_hide_header Server;` không chắc làm mất `Server` trên response phía client?
3. `proxy_hide_header X-Accel-Redirect;` có tự ngăn Nginx xử lý internal redirect không?
4. Khi bị 302 nhưng không có `Location`, bạn cần kiểm tra directive nào và phần nào của backend?
5. Khi API dùng WebSocket/gRPC, có thể coi hai directive HTTP proxy trong bài là giải pháp chung cho mọi header giao thức không?

**Đáp án định hướng:** (1) `proxy_pass_header` chỉ cho phép chuyển một trường có thật; (2) Nginx có thể tự phát `Server`; (3) không, ẩn header và bỏ qua tác dụng điều khiển là hai vấn đề; (4) `proxy_hide_header Location`, `proxy_redirect` và logic tạo redirect của backend; (5) không, giao thức và module proxy có cơ chế riêng.

## 14. Checklist áp dụng

- [ ] Xác định chính xác header thuộc **request**, **upstream response** hay do Nginx tự tạo.
- [ ] Dùng `proxy_hide_header` để chặn những **tên response header từ upstream** đã được xác định.
- [ ] Dùng `proxy_pass_header` khi thật sự cần cho phép một trường mà Nginx đang ẩn; kiểm tra upstream có gửi trường ấy.
- [ ] Không dùng `proxy_hide_header` để sửa request header hoặc xóa dữ liệu khỏi body.
- [ ] Không nhầm ẩn header với bỏ qua tác dụng nội bộ của `X-Accel-*`, `Cache-Control`, `Set-Cookie` hoặc `Vary`.
- [ ] Đánh giá kỹ các trường `Set-Cookie`, `WWW-Authenticate`, `Location`, `Content-Type`, `Content-Length` và CORS.
- [ ] Xác định nơi sở hữu cuối cùng của `X-Request-ID`, CORS và các metadata do Nginx sinh.
- [ ] Kiểm tra cấu hình `http`, `server`, `location` và mọi `include`/controller liên quan.
- [ ] Chạy `nginx -t` rồi reload theo quy trình; kiểm thử response qua proxy bằng `curl -i` hoặc `curl -D -`.
- [ ] So sánh 200, 3xx, 4xx, 5xx, response từ cache và các đường đi qua CDN/API Gateway.
- [ ] Giữ cấu hình trong hệ thống quản lý phiên bản và có phương án rollback nếu việc ẩn header làm hỏng hợp đồng client.

---

### Ghi nhớ

**`proxy_hide_header` lọc những response header mà Nginx nhận từ HTTP upstream; `proxy_pass_header` cho phép các trường upstream bị giấu được chuyển sang client khi có chủ đích.** Chúng không tương đương `proxy_set_header` của request hoặc `add_header` do Nginx tạo. Nginx cũng có các trường bị giấu **mặc định**, đặc biệt `Date`, `Server`, `X-Pad` và `X-Accel-*`.

Quan trọng hơn, **không nhìn thấy header ở client không có nghĩa Nginx đã bỏ qua tác dụng của nó**. Khi thay các header liên quan cache, cookie, redirect hoặc điều khiển nội bộ, hãy xác minh hành vi toàn bộ đường đi và kiểm thử phản hồi thực tế; đó là cách áp chính sách header vừa rõ ràng vừa an toàn cho web server và reverse proxy.
