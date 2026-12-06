# Cấu trúc mô-đun, mô-đun tĩnh và mô-đun động trong Nginx

## 1. Vì sao cần hiểu kiến trúc mô-đun?

Khi cấu hình Nginx làm web server và reverse proxy, ta thường gặp các directive như `server`, `location`, `proxy_pass`, `upstream`, `ssl_certificate`, `limit_req` hoặc `grpc_pass`. Chúng không phải tất cả đều được xử lý bởi một khối chương trình duy nhất. **Nginx được tổ chức thành các mô-đun (module)**; mỗi mô-đun đăng ký một phần chức năng, các directive tương ứng và các điểm tham gia vào quá trình xử lý kết nối hoặc request.

Cách tổ chức này giải thích ba tình huống rất thực tế:

- Một máy Nginx hiểu `stream { ... }`, trong khi máy khác báo `unknown directive "stream"`.
- Một cấu hình sử dụng mô-đun mở rộng hoạt động sau khi cài gói và thêm `load_module`, nhưng báo lỗi nếu chỉ sao chép tệp cấu hình sang máy mới.
- Hai bản Nginx đều làm reverse proxy HTTP, nhưng một bản có thể nhận gRPC, áp dụng bộ lọc bổ sung hoặc sử dụng tính năng được biên dịch riêng.

Trong module học **NETWORK_PROXY_NGINX**, chủ đề này là nền tảng để chọn đúng thành phần cho virtual host, location, upstream, TLS/HTTPS, cache, WebSocket, gRPC, giới hạn lưu lượng, logging và chẩn đoán lỗi phía trước backend.

**Kết quả mong đợi:** sau bài học, người học phân biệt được mô-đun với directive/context, mô-đun tĩnh với mô-đun động, biết cách kiểm tra Nginx đang chạy có hỗ trợ chức năng nào, biết đặt `load_module` đúng vị trí và xử lý các lỗi triển khai thường gặp.

## 2. Module, directive, context và tiến trình là bốn khái niệm khác nhau

Để đọc cấu hình đúng, cần tách bốn lớp:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Module** | Mã thực thi cung cấp một nhóm chức năng Nginx | `ngx_http_proxy_module`, `ngx_http_ssl_module` |
| **Directive** | Chỉ thị cấu hình do module định nghĩa và xử lý | `proxy_pass`, `ssl_certificate`, `limit_req` |
| **Context** | Phạm vi mà directive hoặc khối cấu hình được phép xuất hiện | `main`, `events`, `http`, `server`, `location`, `stream` |
| **Process** | Tiến trình hệ điều hành chạy mã Nginx | Master process, worker process |

Một directive có thể chỉ hợp lệ trong một số context. Chẳng hạn, `load_module` phải nằm ở **main context** (cấp cao nhất trong cấu hình), trong khi `proxy_pass` dùng cho HTTP thường được đặt trong `location`; với proxy TCP/UDP, `proxy_pass` thuộc module `stream` và được đặt trong `server` của `stream`.

**Module không phải là tệp cấu hình.** Một tệp `/etc/nginx/conf.d/app.conf` chỉ chứa directive. Việc `include` tệp đó không tự cài đặt module mà các directive yêu cầu. Ngược lại, module đã tồn tại trong Nginx cũng không tự kích hoạt tất cả hành vi: cần cấu hình directive phù hợp.

**Module cũng không đồng nghĩa với worker.** Master quản lý cấu hình và vòng đời worker; worker nhận và xử lý kết nối bằng cơ chế sự kiện. Các module cung cấp logic thực thi trong vòng đời đó, không nhất thiết tạo ra một tiến trình riêng cho mỗi module.

## 3. Các nhóm module trong kiến trúc Nginx

Nginx gồm các thành phần lõi và nhiều nhóm module phục vụ giao thức, định tuyến, nội dung và bộ lọc. Phân loại dưới đây giúp chọn đúng tầng mở rộng:

| Nhóm | Vai trò | Ví dụ ứng dụng |
| --- | --- | --- |
| Core / cấu hình | Khởi tạo hệ thống, đọc cấu hình, quản lý tiến trình và tài nguyên | Cấu trúc cấu hình, worker, log lỗi |
| Events | Nhận và theo dõi sự kiện trên socket, hỗ trợ nhiều kết nối đồng thời | `events`, cơ chế `epoll` trên Linux khi có hỗ trợ |
| HTTP core / routing | Phân tích request HTTP, chọn virtual host và location | `server_name`, `location`, `root` |
| HTTP upstream / proxy | Chọn backend, mở kết nối và chuyển tiếp HTTP | `upstream`, `proxy_pass`, `proxy_set_header` |
| HTTP SSL / giao thức | Xử lý HTTPS, HTTP/2 hoặc giao thức liên quan khi được xây dựng vào bản Nginx | `listen ... ssl`, `ssl_certificate`, HTTP/2 |
| HTTP content / filter | Phục vụ nội dung và biến đổi header/body trong quá trình trả response | Static file, `gzip`, `proxy_cache`, `grpc_pass` |
| HTTP access / limit / log | Hạn chế truy cập, giới hạn request, ghi nhật ký | `allow`, `deny`, `limit_req`, `access_log` |
| Stream | Proxy kết nối TCP/UDP ở tầng vận chuyển | Chuyển tiếp TCP đến dịch vụ nội bộ |
| Mail | Proxy cho một số giao thức thư như IMAP/POP3/SMTP khi được xây dựng và cấu hình | Mail proxy, khác với HTTP reverse proxy |
| Bên thứ ba / tùy chọn | Mở rộng khả năng mà bản phân phối có thể chưa đóng gói sẵn | njs, GeoIP2 hoặc bộ lọc chuyên dụng tùy hệ sinh thái |

Tên module kỹ thuật thường có dạng `ngx_<nhóm>_<chức_năng>_module`. Ví dụ:

- `ngx_http_core_module`: cung cấp nhiều directive HTTP cơ sở, gồm `server` và `location`.
- `ngx_http_proxy_module`: cung cấp cơ chế HTTP reverse proxy như `proxy_pass`.
- `ngx_http_upstream_module`: cấu hình nhóm máy backend.
- `ngx_http_ssl_module`: hỗ trợ TLS cho HTTP khi được biên dịch.
- `ngx_http_limit_req_module`: giới hạn tốc độ request HTTP.
- `ngx_http_log_module`: ghi access log HTTP.
- `ngx_stream_core_module` và các module `stream`: tổ chức xử lý kết nối TCP/UDP khi thành phần stream có sẵn.

**Tên module không phải lúc nào cũng trùng tên tệp được tải.** Nhiều module HTTP tiêu chuẩn được biên dịch chung trong một Nginx binary; một số thành phần động như `stream` có thể được đóng gói thành `ngx_stream_module.so`. Không suy ra chắc chắn sự tồn tại của tệp `.so` từ tên directive.

## 4. Module tham gia xử lý request ở đâu?

Xét request `GET /api/users` qua Nginx trước backend:

~~~mermaid
flowchart TD
    Client["Client gửi HTTP/HTTPS"] --> Conn["Nhận kết nối<br/>core + events"]
    Conn --> TLS["TLS nếu có<br/>HTTP SSL module"]
    TLS --> Parse["Đọc HTTP request<br/>HTTP core"]
    Parse --> Route["Chọn server / location"]
    Route --> Guard["Kiểm soát truy cập và tốc độ<br/>access / limit_req"]
    Guard --> Content{"Nguồn nội dung?"}
    Content -->|"/api/"| Proxy["HTTP proxy + upstream<br/>gửi đến backend"]
    Content -->|"/static/"| Static["Phục vụ tệp tĩnh"]
    Proxy --> Resp["Response qua các header/body filter"]
    Static --> Resp
    Resp --> Log["Ghi access log"]
    Log --> ClientOut["Trả kết quả cho client"]
~~~

Sơ đồ trình bày **luồng khái niệm**, không phải tất cả các bước luôn diễn ra đúng một lần và theo một chuỗi tuyến tính cố định. Nginx có hệ thống phase cho HTTP request (chẳng hạn rewrite, access, content và log), đồng thời có chuỗi header/body filter. Một module có thể đăng ký xử lý tại một phase, cung cấp content handler hoặc tham gia filter.

Ví dụ:

1. HTTP core xác định `server` và `location` phù hợp.
2. Module giới hạn request có thể từ chối request vượt ngưỡng trước khi proxy gọi backend.
3. Module proxy tạo kết nối tới upstream, chuyển request và đọc phản hồi.
4. Module filter có thể nén hoặc chỉnh sửa phản hồi theo điều kiện cấu hình.
5. Module logging ghi thông tin về request và upstream để vận hành, chẩn đoán.

Đó là lý do việc **cài một module** và việc **đặt directive kích hoạt module đó** là hai bước tách biệt. Ví dụ, chỉ có `ngx_http_limit_req_module` trong binary chưa tạo giới hạn nếu không có `limit_req_zone` và `limit_req` thích hợp.

### Cấu trúc phân cấp của cấu hình

Một Nginx có thể dùng HTTP và stream trong cùng tệp cấu hình chính:

~~~nginx
# Main context: các directive cấp cao nhất
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream web_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 80;
        server_name app.example.test;

        location / {
            proxy_pass http://web_backend;
        }
    }
}

# stream là context cùng cấp với http nếu Nginx hỗ trợ stream.
# Một cấu hình stream riêng có thể được thêm tại đây.
~~~

Trong cấu hình này, `upstream`, `server`, `location` không đại diện cho các file vật lý hoặc tiến trình mới. Chúng tạo các cấu trúc cấu hình để module thực thi khi request đến. Một số tên directive được dùng trong nhiều nhóm module nhưng có ngữ nghĩa và context khác nhau: `server` trong `http` là virtual host HTTP, còn `server` trong `stream` xử lý kết nối TCP/UDP.

## 5. Mô-đun tĩnh (static module)

**Mô-đun tĩnh là mã module được liên kết vào tệp thực thi Nginx khi biên dịch.** Khi chạy binary đó, module đã là một phần của chương trình; cấu hình không cần và cũng không thể `load_module` cho bản static ấy như một tệp `.so` riêng.

Một số module HTTP tiêu chuẩn có mặt trong cách build Nginx thông dụng, trừ khi người đóng gói chủ động vô hiệu hóa. Những module khác phải được bật bằng tùy chọn build. Ví dụ, có thể gặp các cờ:

~~~text
--with-http_ssl_module
--with-http_v2_module
--with-stream
~~~

Ý nghĩa:

- `--with-http_ssl_module`: xây dựng hỗ trợ TLS cho HTTP.
- `--with-http_v2_module`: xây dựng hỗ trợ HTTP/2.
- `--with-stream`: xây dựng hỗ trợ stream ở dạng tĩnh.

Các cờ mang tính minh họa; bản binary thực tế còn phụ thuộc phiên bản Nginx, hệ điều hành, thư viện và cách phân phối đóng gói. Không phải mọi module đều hỗ trợ hai kiểu build tĩnh và động.

### Điểm mạnh và giới hạn của static

Module tĩnh phù hợp khi bộ chức năng tương đối ổn định và được đóng gói cùng binary. Không cần quản lý tệp module rời ở thời điểm triển khai. Đổi thành phần đã biên dịch tĩnh thường đòi hỏi **một bản Nginx binary khác**, được build hoặc cung cấp qua gói cập nhật.

Ngược lại, module tĩnh không thể tùy ý bật bằng việc thêm `load_module` vào cấu hình. Một directive thuộc module vắng mặt trong binary có thể gây `unknown directive` dù cú pháp và context trên một máy khác đều đúng.

## 6. Mô-đun động (dynamic module)

**Mô-đun động được biên dịch thành thư viện chia sẻ** (thường là tệp `.so` trên Linux). Nginx tải tệp này lúc khởi động hoặc đọc lại cấu hình thông qua directive `load_module` trong main context.

Ví dụ, nếu bản Nginx được đóng gói cùng stream ở dạng động và tệp thực tế tồn tại ở đường dẫn minh họa:

~~~nginx
load_module /usr/lib/nginx/modules/ngx_stream_module.so;

events {
    worker_connections 1024;
}

http {
    server {
        listen 80;
        server_name app.example.test;

        location / {
            return 200 "HTTP server is ready\n";
        }
    }
}

stream {
    upstream tcp_backend {
        server 10.0.0.21:9000;
    }

    server {
        listen 127.0.0.1:19000;
        proxy_pass tcp_backend;
    }
}
~~~

**Giả thiết của ví dụ:** file `ngx_stream_module.so` đã được cài ở đúng đường dẫn và tương thích với Nginx binary; không có cấu hình khác đang tải module ấy. Chặng stream ở đây chuyển tiếp kết nối TCP từ cổng `127.0.0.1:19000` tới `10.0.0.21:9000`. Đó là proxy TCP, **không định tuyến theo URL, HTTP method hay `location`**.

Ở một bản Nginx biên dịch stream tĩnh, bỏ dòng `load_module` và vẫn có thể dùng `stream { ... }`. Ở một bản không có stream, thêm block `stream` không tự tạo ra khả năng này: cần cài module tương thích hoặc dùng một binary có hỗ trợ.

Trong các bản phân phối Linux, vị trí module có thể là `/usr/lib/nginx/modules/`, một đường dẫn khác hoặc được khai báo thông qua các file như `modules-enabled/*.conf`. **Không thêm dòng `load_module` thứ hai nếu gói hệ điều hành đã tự nạp module.**

### Module động có phải tải vào khi gặp request đầu tiên?

Không. Nginx không tìm kiếm tệp `.so` theo từng request rồi tải module tùy ý. `load_module` là một chỉ thị cấu hình cấp cao; module được tải trong quá trình khởi tạo/đọc cấu hình để Nginx đăng ký directive và handler, sau đó được worker sử dụng khi xử lý request hoặc kết nối.

Muốn thay đổi tập module được nạp, cần kiểm tra cấu hình và thực hiện quy trình áp dụng cấu hình/binary phù hợp. **Dynamic không có nghĩa có thể bật/tắt module bất kỳ mà không có bước nạp lại hoặc thay tiến trình.**

## 7. So sánh module tĩnh và module động

| Tiêu chí | Static module | Dynamic module |
| --- | --- | --- |
| Dạng phân phối | Đã liên kết vào Nginx executable | Thư viện chia sẻ riêng, thường `.so` |
| Được chọn khi nào? | Khi build/đóng gói binary | Khi build module **và** nạp qua cấu hình |
| Cách kích hoạt code module | Có sẵn khi binary chạy; directive điều khiển hành vi | Dùng `load_module` nếu chưa được đóng gói nạp sẵn, rồi khai báo directive |
| Đổi tập module | Thường cần binary/package build khác | Có thể thêm/bỏ module bằng bản build tương thích và thay đổi cấu hình nạp |
| Phụ thuộc file rời | Không cần file module riêng | Cần file module và các thư viện phụ thuộc tại vị trí phù hợp |
| Rủi ro tương thích | Nằm trong cùng binary khi build | Phải tương thích binary, phiên bản/build, ABI và thư viện |
| Triển khai hàng loạt | Phân phối binary đã chốt chức năng | Phân phối binary cùng gói module phù hợp và cấu hình |
| Hiệu năng | Không mặc nhiên nhanh hơn | Không mặc nhiên chậm hơn đáng kể; hiệu năng phụ thuộc chức năng và cách cấu hình |

Không thể suy từ tên chức năng rằng nó luôn là static hay dynamic. Ví dụ, stream có thể được build dạng tĩnh với `--with-stream` hoặc dạng động với `--with-stream=dynamic` trên bản Nginx hỗ trợ. Một module bên thứ ba có thể chỉ hỗ trợ một hình thức build nhất định.

### Tương thích binary là ràng buộc quan trọng

Module động không giống script có thể chép từ máy bất kỳ rồi chạy. Nginx kiểm tra thông tin tương thích của module; bản Nginx, các tùy chọn build, kiến trúc máy, thư viện hệ thống và module bên thứ ba có thể ảnh hưởng việc nạp thành công.

Khi build, tùy chọn `--with-compat` hỗ trợ khả năng tương thích của **những dynamic module được xây dựng cho cơ chế đó**, nhưng không bảo đảm mọi tệp module từ mọi phiên bản hoặc nhà cung cấp đều tải được. Cách triển khai đáng tin cậy là dùng binary và module từ cùng hệ sinh thái gói/phiên bản tương thích, sau đó kiểm tra thực tế.

## 8. Kiểm tra module hiện có trên một máy Nginx

Trước khi đưa directive mới vào cấu hình, hãy xác định **bản Nginx cụ thể** đang dùng và cách build của nó.

### Bước 1: Xem phiên bản và tùy chọn biên dịch

~~~bash
nginx -V 2>&1
~~~

Thông tin thường có:

- Phiên bản Nginx và compiler.
- Các thư viện sử dụng, chẳng hạn OpenSSL nếu bản build có liên quan.
- Dòng `configure arguments`, ví dụ `--with-http_ssl_module`, `--with-stream=dynamic`, `--modules-path=...` hoặc `--with-compat`.

Ví dụ kết quả rút gọn, chỉ nhằm minh họa:

~~~text
nginx version: nginx/1.x.y
configure arguments: ... --with-http_ssl_module --with-stream=dynamic --with-compat ...
~~~

Nếu có `--with-stream=dynamic`, biết rằng bản build hỗ trợ module stream động; vẫn phải xác minh module đã được cài và nạp. Nếu không thấy một module trong `nginx -V`, **chưa đủ kết luận nó vắng mặt**: các module tiêu chuẩn được build mặc định không nhất thiết xuất hiện thành một cờ `--with-...`.

### Bước 2: Xác định module động có được nạp hay chưa

Xem các directive `load_module` trong cấu hình thực tế, chú ý các tệp `include` cấp cao. Khi được phép đọc cấu hình máy:

~~~bash
sudo nginx -T
~~~

`nginx -T` vừa kiểm tra cấu hình vừa in nội dung cấu hình đã include; thông tin có thể chứa đường dẫn nội bộ, endpoint hoặc dữ liệu nhạy cảm, vì vậy không đăng nguyên đầu ra lên nơi công cộng. `nginx -T` cho biết những lệnh tải module đã khai báo, **không phải danh sách đầy đủ của mọi module tĩnh**.

### Bước 3: Xác minh cấu hình trước khi áp dụng

~~~bash
sudo nginx -t
~~~

Lệnh trên kiểm tra cú pháp, các directive không hợp lệ trong cấu hình đã đọc và những điều kiện cần thiết mà Nginx kiểm tra được, gồm lỗi mở file module được nạp. Chạy qua cấu hình không chứng minh upstream đang khỏe hoặc lưu lượng thật chắc chắn hoạt động.

Sau khi kiểm tra thành công, trên hệ Linux chạy Nginx bằng systemd có thể áp dụng cấu hình bằng:

~~~bash
sudo systemctl reload nginx
~~~

Reload thành công có thể khiến master tạo worker mới với cấu hình mới và cho các worker cũ hoàn tất kết nối theo cơ chế graceful; đây không phải lời hứa rằng mọi kết nối dài đều kết thúc tức thì. Cần kiểm tra log và các request quan trọng sau reload.

### Quy trình chẩn đoán hỗ trợ module

1. Xác định directive bị lỗi thuộc nhóm module nào.
2. Dùng `nginx -V` để xem phiên bản, cờ build và đường dẫn module được chỉ định.
3. Kiểm tra gói/tệp module tương ứng có hiện diện và đã được nạp đúng một lần hay chưa; đừng suy đoán đường dẫn `.so`.
4. Đảm bảo directive ở đúng context và dùng đúng cú pháp của phiên bản đang chạy.
5. Chạy `nginx -t`; chỉ sau khi PASS mới reload và thử kết nối thực.

## 9. Một cấu hình kết hợp các module HTTP

Ví dụ ứng dụng có static assets và API dùng hai bản sao backend:

~~~nginx
# Các directive sau nằm bên trong context http.
limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;

upstream api_backend {
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 80;
    server_name app.example.test;

    access_log /var/log/nginx/app.access.log;

    location /assets/ {
        alias /srv/app/assets/;
        expires 1h;
    }

    location /api/ {
        limit_req zone=api_rate burst=20 nodelay;
        limit_req_status 429;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://api_backend;
    }
}
~~~

Ví dụ là đoạn cấu hình **bên trong `http`**, phù hợp với những bản Nginx có các module HTTP cần thiết. Không chèn `http { ... }` lồng bên trong một `http` đã có sẵn.

| Directive | Module/nhóm chịu trách nhiệm | Hành vi |
| --- | --- | --- |
| `server`, `location`, `alias` | HTTP core | Chọn đường xử lý và ánh xạ tệp tĩnh |
| `upstream`, `least_conn` | HTTP upstream | Định nghĩa nhóm backend và thuật toán phân phối |
| `proxy_pass`, `proxy_set_header` | HTTP proxy | Chuyển request, bổ sung header cho backend |
| `limit_req_zone`, `limit_req` | HTTP limit request | Giới hạn request theo khóa IP được cấu hình |
| `access_log` | HTTP log | Ghi log request |
| `expires` | HTTP headers | Thiết lập header liên quan đến cache phía client |

Lưu ý:

- Ví dụ này nhận HTTP ở cổng 80 để tập trung vào cấu trúc module. Khi triển khai công khai, có thể bổ sung TLS bằng HTTP SSL module, certificate, redirect và cấu hình bảo mật phù hợp.
- `proxy_pass http://api_backend;` **giữ tiền tố `/api/`** trong URI gửi sang backend vì không khai báo thành phần URI ở cuối đích proxy.
- `limit_req` không tự hiểu tài khoản người dùng; ví dụ giới hạn theo IP mà Nginx nhận diện. Nếu đứng sau CDN hoặc proxy khác, cần cấu hình nguồn IP đáng tin cậy trước khi dùng giới hạn theo IP.
- Nếu chuyển proxy sang gRPC, không chỉ đổi tên upstream: cần module và directive `grpc_pass`, backend gRPC đúng giao thức và cấu hình HTTP/2 ở phía client khi cần.
- WebSocket dùng HTTP reverse proxy nhưng cần chuyển header Upgrade/Connection và cấu hình timeout phù hợp; nó không yêu cầu một loại `stream` proxy chỉ vì có kết nối kéo dài.

## 10. Module được xây dựng và đóng gói như thế nào?

Ba kiểu tình huống thường gặp:

**(A) Module HTTP tiêu chuẩn đã có trong binary.** Ví dụ bản cài hỗ trợ HTTP proxy, người vận hành chỉ cần khai báo `proxy_pass` tại context hợp lệ. Không có bước thêm `load_module`.

**(B) Module chính thức được build dạng động.** Người vận hành cài gói module tương thích, xác nhận file tồn tại, cấu hình `load_module` nếu gói chưa tự thực hiện, rồi dùng directive tương ứng. Stream là ví dụ dễ thấy.

**(C) Module mở rộng từ bên thứ ba.** Module cần có mã nguồn/gói đã build theo đúng môi trường Nginx. Phải xét nguồn gốc, khả năng bảo trì, hỗ trợ phiên bản, tài nguyên, bảo mật và cách triển khai nhất quán trên các máy.

Ở cấp độ build từ mã nguồn, cú pháp tùy chọn có thể giống:

~~~bash
# Minh họa tham số configure, KHÔNG phải hướng dẫn chạy
# ngay trên Nginx đang phục vụ production.
./configure \
  --with-http_ssl_module \
  --with-stream=dynamic \
  --with-compat \
  --add-dynamic-module=/path/to/custom-module
~~~

Trong đó:

- `--with-stream=dynamic` yêu cầu build thành phần stream theo hình thức động nếu phiên bản và môi trường hỗ trợ.
- `--add-dynamic-module=...` thêm một module ngoài cây nguồn hỗ trợ kiểu dynamic; nếu module chỉ hỗ trợ tĩnh, cơ chế build và tùy chọn phải khác.
- `--with-compat` hỗ trợ tương thích module động trong những giới hạn của Nginx và bản build; không thay thế kiểm tra tương thích.

Đây là **đoạn minh họa cách lựa chọn kiểu module**, không phải một quy trình cài Nginx hoàn chỉnh. Trong hệ thống đang chạy, ưu tiên package/bản build nhất quán và có khả năng cập nhật; không tùy ý ghi đè binary hay thư viện của Nginx đang hoạt động.

### Phân biệt nâng cấp module và nâng cấp cấu hình

Thay `limit_req` hoặc `proxy_pass` là thay đổi hành vi qua cấu hình đối với module đã hiện diện. Cài một `.so` mới thay đổi thành phần mã được Nginx nạp. Nâng cấp binary Nginx thay đổi chương trình thực thi và có thể ảnh hưởng tương thích của tất cả dynamic module. Ba thao tác này cần các bước kiểm chứng khác nhau và nên được quản lý như các thay đổi triển khai tách biệt.

## 11. Các lỗi thường gặp khi dùng module

| Thông báo/hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `unknown directive "stream"` | Binary không có hỗ trợ stream hoặc dynamic module chưa được nạp | Xem `nginx -V`, gói module và `load_module` |
| `"stream" directive is not allowed here` | Context `stream` đặt sai cấp, chẳng hạn bên trong `http` | Chuyển `stream` thành block cấp main |
| `"load_module" directive is not allowed here` | `load_module` đặt bên trong `http` hoặc `server` | Đưa lên main context |
| `dlopen() ... cannot open shared object file` | Sai đường dẫn, thiếu file, quyền đọc hoặc thư viện phụ thuộc | Kiểm tra file module, phụ thuộc và quyền truy cập theo hệ điều hành |
| `module ... is not binary compatible` | Module động không tương thích với Nginx binary/bản build | Dùng gói hoặc build module tương thích với Nginx hiện hành |
| `module ... is already loaded` | Một module được khai báo `load_module` lặp lại | Tìm trong cấu hình chính và các file include, giữ một chỗ nạp |
| `unknown directive` với module bên thứ ba | Module chưa được build/cài/nạp hoặc phiên bản thiếu directive đó | Xác nhận package, phiên bản và tài liệu module |
| `directive is not allowed here` với directive đã biết | Sai context mặc dù module tồn tại | Kiểm tra directive hợp lệ trong `http`, `server`, `location` hoặc `stream` |
| `nginx -t` PASS nhưng request lỗi 502/504 | Backend, mạng, giao thức hoặc timeout có vấn đề | Kiểm tra upstream, error log, thời gian phản hồi; đừng quy lỗi ngay cho việc nạp module |

Hai thông báo **`unknown directive`** và **`directive is not allowed here`** đặc biệt có ích. Trường hợp đầu tiên hướng tới việc Nginx không nhận diện tên directive; trường hợp thứ hai cho biết Nginx có biết directive nhưng nó xuất hiện ở nơi không hợp lệ. Cũng cần kiểm tra khác biệt phiên bản nếu tài liệu và bản Nginx thực tế không trùng nhau.

### Ví dụ phân tích lỗi

Giả sử cấu hình chứa:

~~~nginx
http {
    load_module /usr/lib/nginx/modules/ngx_stream_module.so;
}
~~~

Dù file `.so` tồn tại, đây vẫn là cấu hình sai vì `load_module` không được đặt trong `http`. Sửa bằng cách chuyển `load_module` lên main context:

~~~nginx
load_module /usr/lib/nginx/modules/ngx_stream_module.so;

events {}

http {
    # HTTP config...
}

stream {
    # TCP/UDP proxy config...
}
~~~

Cấu hình sửa đúng **về mặt cấu trúc context** nếu file module có thật, chưa bị nạp trước đó và tương thích. Vẫn cần chạy `nginx -t`; một đường dẫn `.so` chỉ mang tính ví dụ không khiến module xuất hiện trên hệ thống.

## 12. Thiết kế và vận hành theo hướng module

Khi chọn chức năng cho Nginx ở phía trước backend, có thể đi từ yêu cầu đến nhóm module:

| Nhu cầu triển khai | Nhóm module liên quan | Việc cần xác minh |
| --- | --- | --- |
| Phục vụ frontend và API theo URL | HTTP core, proxy, upstream | Virtual host/location và URI backend nhận |
| Cân bằng tải API | HTTP upstream | Thuật toán, số backend và cách quản lý session |
| Bật HTTPS | HTTP SSL; HTTP/2 nếu yêu cầu | Cờ build/module, chứng chỉ và giao thức backend |
| Giữ phản hồi trong cache | HTTP proxy cache và các thành phần liên quan | Cache key, nội dung riêng tư, thời gian hết hạn |
| Proxy WebSocket | HTTP proxy và cấu hình Upgrade | Header chuyển tiếp, timeout và hỗ trợ ở backend |
| Nhận gRPC | HTTP gRPC và hỗ trợ HTTP/2 phù hợp | Giao thức client, `grpc_pass`, dịch vụ gRPC đích |
| Chặn hoặc giới hạn request | HTTP access/limit modules | Danh tính/IP tin cậy, ngưỡng và cách ghi log |
| Proxy TCP/UDP | Stream modules | Bản build có stream, module tĩnh/động, cổng và transport |
| Phân tích độ trễ | HTTP log và biến upstream | `request_time`, `upstream_response_time` và log backend |

Không nên tải mọi module có thể tìm thấy chỉ để “đủ tính năng”. Mỗi module mới bổ sung mã và phần phụ thuộc cần cập nhật, theo dõi và kiểm thử. Chọn những module thực sự phục vụ mục tiêu, kiểm tra tương thích trong quy trình phát hành và giữ cấu hình nhất quán giữa các môi trường.

## 13. Bài tập ứng dụng

Một nhóm triển khai có ba môi trường:

- **Môi trường A:** `nginx -V` có `--with-http_ssl_module` và `--with-stream`.
- **Môi trường B:** `nginx -V` có `--with-http_ssl_module` và `--with-stream=dynamic`; gói stream đã được cài.
- **Môi trường C:** `nginx -V` không thể hiện hỗ trợ stream, và không tìm thấy module stream phù hợp.

Nhóm cần nhận HTTPS cho web application và proxy một dịch vụ TCP nội bộ. Hãy trả lời:

1. Ở môi trường nào không cần `load_module` để dùng `stream`, với giả định cấu hình đúng?
2. Ở môi trường nào cần kiểm tra tệp dynamic module và chỉ thị nạp module?
3. Vì sao không thể chỉ sao chép block `stream` từ A sang C rồi mong `nginx -t` thành công?
4. Nếu dịch vụ HTTPS nhận request nhưng API trả 502, vì sao chưa đủ căn cứ kết luận module SSL hoặc proxy đã bị thiếu?

**Gợi ý tự kiểm tra:** A có stream tĩnh; B có stream động nên cần xác nhận module đã được nạp (có thể qua cấu hình do package cung cấp); C cần binary hoặc module tương thích trước khi dùng stream. Lỗi 502 phát sinh sau khi Nginx đã nhận được request và thường cần xem kết nối tới upstream, giao thức, log và trạng thái backend.

### Bài thực hành kiểm tra nhanh

Trên một môi trường thử nghiệm có Nginx, ghi lại kết quả của:

~~~bash
nginx -V 2>&1
sudo nginx -t
~~~

Sau đó xác định: phiên bản Nginx, những tùy chọn build liên quan HTTPS và stream, nơi các file `load_module` được khai báo trong cấu hình hiện dùng, và ít nhất hai directive trong cấu hình ánh xạ tới module nào. Nếu cần xem toàn bộ cấu hình, sử dụng `nginx -T` trong môi trường được phép và bảo vệ dữ liệu nhạy cảm trong đầu ra.

Kết quả của bài không chỉ là biết gọi tên static và dynamic. Người học cần có khả năng **lần theo một tính năng từ yêu cầu → module cung cấp → cách module được build/nạp → context đặt directive → hành vi khi có request → log dùng để xác minh**. Đây là cơ sở để mở rộng Nginx một cách có kiểm soát trong các hệ thống web server, reverse proxy và cân bằng tải.
