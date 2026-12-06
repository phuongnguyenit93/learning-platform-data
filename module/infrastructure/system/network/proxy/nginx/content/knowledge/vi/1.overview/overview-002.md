# Phân biệt máy chủ web, reverse proxy, forward proxy và bộ cân bằng tải

## 1. Bốn vai trò trong một hệ thống web

Khi người dùng truy cập một trang web, yêu cầu HTTP có thể đi qua nhiều thành phần trước khi đến ứng dụng. **Máy chủ web (web server)**, **reverse proxy**, **forward proxy** và **bộ cân bằng tải (load balancer)** đều có thể nhận và chuyển tiếp lưu lượng, nhưng chúng giải quyết những vấn đề khác nhau.

- **Web server** phục vụ nội dung hoặc tiếp nhận yêu cầu cho một website.
- **Reverse proxy** đứng trước một hay nhiều máy chủ phía sau, nhận yêu cầu từ người dùng rồi chuyển đến đích phù hợp.
- **Forward proxy** đứng về phía người dùng hoặc mạng nội bộ, thay người dùng truy cập các dịch vụ bên ngoài.
- **Load balancer** phân phối lưu lượng đến nhiều máy chủ để chia tải và cải thiện khả năng sẵn sàng.

Bốn khái niệm trên mô tả **vai trò**, không nhất thiết là bốn máy vật lý hay bốn phần mềm khác nhau. Một tiến trình Nginx có thể vừa phục vụ tệp tĩnh, vừa reverse proxy cho API, đồng thời cân bằng tải giữa nhiều backend.

Trong module `NETWORK_PROXY_NGINX`, Nginx là công cụ thực hành chính để hiểu web server, virtual host, `location`, `upstream`, HTTPS/TLS và định tuyến đến backend. Các chủ đề mở rộng như cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging đều dựa trên việc xác định đúng vai trò của Nginx trong đường đi của yêu cầu.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ đường đi của yêu cầu và xác định thành phần nào đại diện cho client, thành phần nào đại diện cho server.
2. Phân biệt reverse proxy với forward proxy ngay cả khi cả hai đều được gọi là “proxy”.
3. Giải thích vì sao một reverse proxy có thể kiêm load balancer, nhưng không phải reverse proxy nào cũng cân bằng tải.
4. Viết cấu hình Nginx cơ bản cho web server, reverse proxy và cân bằng tải HTTP.
5. Chọn đúng thành phần và khoanh vùng lỗi khi triển khai nhiều backend.

## 2. Nhìn từ đường đi của một yêu cầu

```text
Trường hợp truy cập trực tiếp:

Trình duyệt ──HTTP/HTTPS──> Web server / ứng dụng


Trường hợp có các lớp trung gian:

 Trình duyệt
     │
     ▼
 [Forward proxy]       ← tùy chọn: do phía client / tổ chức sử dụng
     │
     ▼
 Internet
     │
     ▼
 [Reverse proxy]       ← điểm vào của website / hệ thống
     │
     ▼
 [Load balancing]      ← chức năng phân phối yêu cầu, có thể nằm
     │                    ngay trong reverse proxy
     ├──────────────┬──────────────┐
     ▼              ▼              ▼
 Backend A      Backend B      Backend C
```

Sơ đồ trên minh họa các **vai trò logic**. Trong triển khai thực tế:

- Nếu Nginx reverse proxy sử dụng `upstream` với nhiều backend thì hộp “reverse proxy” và “load balancing” có thể là **cùng một Nginx**.
- Một backend có thể là ứng dụng Node.js, Java, Python, PHP-FPM qua giao thức thích hợp, hoặc một web server khác.
- Hệ thống nhỏ có thể không dùng proxy; Nginx phục vụ trang tĩnh và trả nội dung trực tiếp.
- Trình duyệt thường không biết địa chỉ các backend nội bộ. Nó chỉ biết tên miền công khai và cổng dịch vụ.
- Forward proxy không phải một lớp bắt buộc khi vào website; nó thường xuất hiện khi thiết bị hoặc mạng của client được cấu hình sử dụng.

Ví dụ, khi mở `https://shop.example.com/products`, trình duyệt kết nối đến điểm vào của `shop.example.com`. Reverse proxy có thể kết thúc TLS, đọc đường dẫn `/products`, chọn backend API và trả kết quả về trình duyệt. Nếu tổ chức của người dùng sử dụng forward proxy, yêu cầu trước tiên đi qua proxy của tổ chức đó.

## 3. Web server: nơi phục vụ tài nguyên web

**Web server** nhận yêu cầu HTTP/HTTPS và trả phản hồi. Trường hợp đơn giản nhất là phục vụ nội dung tĩnh như HTML, CSS, JavaScript, ảnh và tệp tải xuống.

Ví dụ, website có tệp `/srv/www/site/index.html`. Cấu hình sau có thể đặt trong một file thuộc `/etc/nginx/conf.d/` khi cấu hình Nginx chính đã include thư mục này trong khối `http`:

```nginx
server {
    listen 80;
    server_name static.example.test;

    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Ý nghĩa:

- `server` định nghĩa một virtual host; `server_name` chọn website dựa trên tên host của yêu cầu.
- `root` xác định thư mục nội dung; `index` xác định tệp trang chủ.
- `location /` khớp các đường dẫn HTTP trong phạm vi server này.
- `try_files` tìm tệp hoặc thư mục thực tế; nếu không có, trả `404`.

Trong ví dụ, nếu tệp tồn tại, Nginx đọc từ hệ thống tệp và **trả phản hồi trực tiếp**. Không cần backend ứng dụng phía sau.

Web server cũng có thể làm việc với nội dung động. Chẳng hạn, Nginx thường chuyển yêu cầu PHP đến PHP-FPM bằng `fastcgi_pass`; hoặc chuyển HTTP đến một ứng dụng khác bằng `proxy_pass`. Bản thân Nginx không tự thực thi mã nghiệp vụ của các framework Node.js, Django hay Spring Boot.

**Dấu hiệu nhận biết:** khi một thành phần tự tạo hoặc trực tiếp phục vụ HTTP response cho tài nguyên được yêu cầu, nó đang làm vai trò web server. Nó có thể đồng thời đảm nhiệm vai trò proxy cho các đường dẫn khác.

## 4. Reverse proxy: đại diện cho các máy chủ phía sau

**Reverse proxy** đứng ở phía hệ thống cung cấp dịch vụ. Client gửi yêu cầu đến tên miền của dịch vụ mà không cần biết máy chủ backend thật sự nằm ở đâu.

Ví dụ:

```text
Client ──GET /orders──> Nginx :80 ──GET /orders──> API :3000
Client <─────────────── Nginx <────────────────── API
```

Một cấu hình reverse proxy cơ bản:

```nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Ứng dụng đang lắng nghe ở `127.0.0.1:3000`. Khi nhận yêu cầu với host `app.example.test`, Nginx chuyển yêu cầu HTTP đến ứng dụng và chuyển phản hồi của ứng dụng trở lại client.

Những khả năng quan trọng của reverse proxy gồm:

- **Định tuyến:** `/api/` đến API, `/admin/` đến dịch vụ quản trị, còn `/` có thể phục vụ tệp tĩnh.
- **Ẩn cấu trúc nội bộ:** client chỉ thấy điểm vào công khai; backend có thể đặt trong mạng riêng. Đây không phải cơ chế bảo mật thay thế cho firewall, xác thực hay phân quyền.
- **TLS termination:** Nginx nhận HTTPS và giải mã tại điểm vào, sau đó có thể dùng HTTP hoặc HTTPS để gọi backend.
- **Xử lý chung tại biên:** kiểm soát truy cập, giới hạn tốc độ, cache, nén, header và ghi log.
- **Hỗ trợ giao thức:** chuyển tiếp WebSocket khi cấu hình header nâng cấp kết nối phù hợp; chuyển tiếp gRPC bằng các directive chuyên dụng như `grpc_pass`.

Các header trong ví dụ mang ý nghĩa khác nhau:

| Header | Mục đích |
|---|---|
| `Host` | Cho backend biết host được client yêu cầu |
| `X-Real-IP` | Chuyển địa chỉ IP mà Nginx nhìn thấy là phía gửi trực tiếp |
| `X-Forwarded-For` | Ghi chuỗi địa chỉ IP qua các proxy; proxy thường nối thêm một địa chỉ |
| `X-Forwarded-Proto` | Cho backend biết giao thức mà client dùng với proxy hiện tại, ví dụ `http` hoặc `https` |

**Lưu ý về độ tin cậy:** client có thể tự gửi header `X-Forwarded-For` giả. Backend chỉ nên dùng thông tin IP do những proxy đáng tin cậy cung cấp, theo cấu hình tin cậy rõ ràng. Nếu Nginx đứng sau một load balancer khác, `$remote_addr` thường là IP của load balancer đó trừ khi cấu hình cơ chế real IP phù hợp.

Một chi tiết thường gây nhầm lẫn là dấu `/` cuối `proxy_pass`. Chẳng hạn, với `location /api/`:

- `proxy_pass http://127.0.0.1:3000;` thường giữ nguyên đường dẫn `/api/users` khi chuyển tiếp.
- `proxy_pass http://127.0.0.1:3000/;` thay phần tiền tố `/api/` được khớp bằng `/`, nên backend nhận `/users` trong trường hợp URI thông thường.

Quy tắc thay thế URI của Nginx còn phụ thuộc dạng `location` và cách dùng biến; cần kiểm tra cụ thể khi định tuyến phức tạp.

## 5. Forward proxy: đại diện cho phía người dùng

**Forward proxy** được client hoặc tổ chức của client chọn làm trung gian để truy cập các máy chủ bên ngoài. Trong mô hình này, website đích thường không cần biết rằng proxy đang được dùng.

```text
Máy nhân viên ──> Forward proxy của công ty ──> Website ngoài Internet
                             │
                   Chính sách truy cập,
                   nhật ký, kiểm soát đích
```

Các trường hợp sử dụng:

- Doanh nghiệp muốn kiểm soát website mà máy trạm được truy cập.
- Phòng thí nghiệm cần cho một nhóm máy đi Internet qua một điểm ra chung.
- Tổ chức muốn ghi nhận, lọc hoặc cache một số lưu lượng HTTP theo chính sách.

Với **HTTP thông thường**, client có thể gửi yêu cầu qua proxy, trong đó proxy biết máy chủ đích và chuyển tiếp yêu cầu. Với **HTTPS qua proxy HTTP truyền thống**, client thường dùng phương thức `CONNECT` để yêu cầu tạo đường hầm TCP tới máy chủ đích. Sau khi tunnel được thiết lập, TLS diễn ra qua đường hầm giữa client và máy chủ đích. Proxy không mặc nhiên nhìn thấy nội dung HTTP bên trong TLS.

Ví dụ lệnh kiểm tra khi **đã có một forward proxy phù hợp**:

```bash
curl -v -x http://proxy.corp.example:3128 https://www.example.org/
```

`curl` kết nối tới proxy và yêu cầu tunnel tới đích HTTPS. Địa chỉ `proxy.corp.example` chỉ là tên minh họa, không phải một dịch vụ có sẵn.

**Phân biệt với Nginx:** Nginx thông thường được sử dụng làm web server và reverse proxy. Bản Nginx mã nguồn mở tiêu chuẩn không cung cấp sẵn một forward proxy HTTPS hoàn chỉnh có xử lý `CONNECT` theo cách của các phần mềm chuyên dụng. Muốn triển khai forward proxy cho mạng người dùng, cần chọn công cụ thích hợp, chẳng hạn Squid, hoặc giải pháp có hỗ trợ chức năng này; không nên giả định rằng chỉ thêm `proxy_pass` vào cấu hình Nginx là đủ.

Điểm mấu chốt của forward proxy là **ai cấu hình và sử dụng proxy**: client/mạng của client chủ động gửi lưu lượng ra ngoài qua proxy; còn reverse proxy do phía dịch vụ đích triển khai để nhận lưu lượng đi vào.

## 6. Load balancer: phân phối yêu cầu tới nhiều đích

**Load balancer** lựa chọn một trong nhiều máy chủ đủ điều kiện để xử lý kết nối hoặc yêu cầu. Mục tiêu chính là phân phối tải, hỗ trợ mở rộng ngang và giảm ảnh hưởng khi một backend gặp sự cố.

```text
                      ┌──> App A :3000
Client ──> Nginx ─────┼──> App B :3000
                      └──> App C :3000
```

Khác với reverse proxy chỉ chuyển đến một backend, load balancer phải có **tập đích và cách chọn đích**. Nginx thực hiện cân bằng tải HTTP ở lớp ứng dụng bằng `upstream`:

```nginx
upstream app_pool {
    server 10.0.0.11:3000 weight=2 max_fails=3 fail_timeout=10s;
    server 10.0.0.12:3000 weight=1 max_fails=3 fail_timeout=10s;
}

server {
    listen 80;
    server_name scale.example.test;

    location / {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

`upstream` và `server` trong ví dụ đều đặt bên trong ngữ cảnh `http`. Hai IP `10.0.0.11`, `10.0.0.12` là địa chỉ minh họa, cần thay bằng backend thực tế có thể kết nối được.

Với cấu hình trên:

- Nginx mặc định sử dụng **weighted round-robin** để lần lượt chọn backend theo trọng số. Backend A có `weight=2` và backend B có `weight=1` nên A thường nhận tỷ lệ yêu cầu cao hơn theo thời gian; không có bảo đảm chính xác 2:1 ở mọi nhóm ba yêu cầu.
- `max_fails=3 fail_timeout=10s` cung cấp cơ chế đánh giá lỗi thụ động theo tham số upstream. Đây không phải phép kiểm tra sức khỏe chủ động chạy liên tục.
- `proxy_pass http://app_pool;` biến Nginx thành một **reverse proxy đồng thời có chức năng load balancing**.

Một số thuật toán và đặc điểm thường gặp:

| Cách chọn backend | Nguyên lý | Phù hợp khi |
|---|---|---|
| Round-robin | Luân phiên theo các backend, có thể gán trọng số | Các backend tương đối đồng đều |
| `least_conn` | Ưu tiên backend đang có ít kết nối hoạt động hơn theo cơ chế của Nginx | Thời gian giữ kết nối khác nhau nhiều |
| `ip_hash` | Ánh xạ theo IP client để tăng khả năng quay lại cùng backend | Có yêu cầu affinity đơn giản, chấp nhận giới hạn do NAT/proxy |

Để dùng `least_conn`, có thể thêm directive `least_conn;` ở đầu khối `upstream` thay cho cách chọn mặc định. `ip_hash` không thay thế cho thiết kế session phù hợp: nhiều client có thể cùng một IP NAT, IP có thể đổi, và backend vẫn có thể lỗi. Ứng dụng stateless hoặc dùng kho session chia sẻ thường thuận lợi hơn cho việc mở rộng.

### Cân bằng tải lớp 4 và lớp 7

- **Lớp 4 (L4):** phân phối kết nối TCP/UDP dựa trên thông tin kết nối và địa chỉ, không cần hiểu đường dẫn HTTP. Nginx có thể xử lý TCP/UDP qua module `stream` khi bản cài đặt hỗ trợ.
- **Lớp 7 (L7):** hiểu HTTP, có thể chọn backend theo host, đường dẫn, header hoặc thuộc tính request. Các ví dụ `http` và `upstream` trong bài thuộc nhóm này.

Một load balancer L4 không nhất thiết là HTTP reverse proxy. Ngược lại, Nginx reverse proxy có thể phục vụ một backend duy nhất mà không cần cân bằng tải.

**Giới hạn về khả năng sẵn sàng:** có nhiều backend không tự động làm hệ thống đạt high availability. Nếu chỉ có một Nginx làm điểm vào và Nginx đó ngừng hoạt động, toàn bộ đường truy cập vẫn có thể bị gián đoạn. Muốn tránh điểm lỗi đơn này cần có phương án dự phòng cho lớp entry point và cơ chế định tuyến/failover phù hợp.

## 7. Bảng phân biệt nhanh

| Tiêu chí | Web server | Reverse proxy | Forward proxy | Load balancer |
|---|---|---|---|---|
| Vị trí điển hình | Tại hệ thống phục vụ website | Phía trước các dịch vụ backend | Phía client hoặc mạng sử dụng Internet | Phía trước một nhóm máy chủ |
| Đại diện chủ yếu cho | Tài nguyên/dịch vụ web | Phía máy chủ đích | Phía client | Nhóm đích cần phân phối tải |
| Việc chính | Trả HTTP response, phục vụ nội dung | Nhận yêu cầu vào và chuyển đến backend | Nhận yêu cầu đi ra rồi truy cập đích thay client | Chọn một backend để xử lý |
| Có cần nhiều backend? | Không | Không | Không | Thông thường có từ hai đích trở lên |
| Client thường biết gì? | Tên miền website | Tên miền reverse proxy, không cần biết backend | Địa chỉ proxy mà client được cấu hình dùng | Tên miền/địa chỉ dịch vụ chung |
| Ví dụ công cụ | Nginx, Apache HTTP Server | Nginx, HAProxy, Envoy | Squid và các proxy chuyên dụng | Nginx, HAProxy, load balancer mạng/đám mây |
| Nginx thường dùng cho vai trò này? | Có | Có | Không phải lựa chọn mặc định cho HTTPS forward proxy | Có, với HTTP hoặc TCP/UDP phù hợp |

Cách nhận diện khi đọc sơ đồ kiến trúc:

1. **Thành phần trực tiếp phục vụ HTML/CSS/ảnh?** Có vai trò web server.
2. **Thành phần nhận request đến website rồi gọi API phía sau?** Có vai trò reverse proxy.
3. **Thành phần mà máy nhân viên dùng để đi ra Internet?** Là forward proxy.
4. **Thành phần chọn giữa nhiều instance cùng phục vụ một ứng dụng?** Đang thực hiện load balancing.

Một thành phần có thể đáp ứng nhiều câu hỏi cùng lúc; khi đó, cần gọi tên từng **chức năng**, thay vì buộc hệ thống vào một nhãn duy nhất.

## 8. Ghép các vai trò trong một triển khai Nginx

Giả sử dịch vụ thương mại điện tử có:

- Website tĩnh được phục vụ từ `/srv/shop/frontend`.
- Hai instance API tại `10.0.0.21:8080` và `10.0.0.22:8080`.
- Một tên miền công khai `shop.example.test`.

Kiến trúc mong muốn:

```text
Trình duyệt ──> Nginx: shop.example.test
                  ├── /assets/...  ──> tệp tĩnh tại Nginx
                  └── /api/...     ──> upstream api_pool
                                            ├── API 1
                                            └── API 2
```

Cấu hình minh họa:

```nginx
upstream api_pool {
    server 10.0.0.21:8080;
    server 10.0.0.22:8080;
}

server {
    listen 80;
    server_name shop.example.test;

    root /srv/shop/frontend;
    index index.html;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /assets/ {
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Đây là cấu hình có chủ đích cho **ứng dụng trang đơn (SPA)**, nên yêu cầu không khớp tệp tĩnh được trả về `/index.html`. Nếu không dùng SPA, cần chọn quy tắc `try_files` phù hợp để tránh trả HTML cho một đường dẫn không tồn tại.

Đọc từng đường đi:

- `GET /assets/logo.svg`: Nginx phục vụ file trực tiếp → **web server**.
- `GET /api/products`: Nginx chuyển đến một instance trong `api_pool` → **reverse proxy + load balancer**.
- `GET /cart`: Nginx trả `index.html` để SPA phía trình duyệt điều hướng → **web server**.

Không có forward proxy trong sơ đồ này. Nó chỉ xuất hiện nếu client hoặc mạng của client được cấu hình sử dụng thêm một proxy phía ngoài.

### Bổ sung HTTPS/TLS

Ở môi trường thật, điểm vào công khai thường dùng HTTPS. Trong khối `server` của reverse proxy, cấu hình TLS cơ bản có dạng:

```nginx
listen 443 ssl;
ssl_certificate     /etc/nginx/tls/site.fullchain.pem;
ssl_certificate_key /etc/nginx/tls/site.key;
```

Ba dòng trên là **minh họa cho vị trí cấu hình**: cần thay chứng chỉ/khóa bằng file thực, hợp lệ cho tên miền triển khai; cần cấu hình chuyển hướng HTTP sang HTTPS và các chính sách TLS phù hợp trước khi sử dụng công khai.

Khi kết thúc TLS tại Nginx, đoạn **client → Nginx** được mã hóa. Đoạn **Nginx → backend** là một kết nối độc lập: nếu `proxy_pass` dùng `http://` thì đoạn đó là HTTP, còn `https://` yêu cầu cấu hình TLS đến upstream thích hợp. Cần bảo vệ kết nối nội bộ theo mô hình mạng và yêu cầu bảo mật của hệ thống.

Khi có WebSocket, không nên dùng nguyên cấu hình proxy HTTP đơn giản rồi mặc nhiên kỳ vọng nâng cấp giao thức thành công: phải xử lý các header `Upgrade`, `Connection` và timeout liên quan. Với gRPC, cơ chế chuyển tiếp là `grpc_pass`, có yêu cầu HTTP/2 phù hợp. Những cấu hình chuyên sâu này được xử lý ở các bài thực hành tương ứng.

## 9. Kiểm tra thực tế và khoanh vùng lỗi

Sau khi tạo file cấu hình, quy trình cơ bản trên máy cài Nginx là:

```bash
sudo nginx -t
sudo nginx -s reload

curl -i -H 'Host: static.example.test' http://127.0.0.1/
curl -i -H 'Host: app.example.test' http://127.0.0.1/
curl -i -H 'Host: scale.example.test' http://127.0.0.1/
```

Các lệnh `curl` giả định đúng cấu hình `server_name` tương ứng đã được nạp trên **cùng máy** và backend đang chạy. `nginx -t` kiểm tra cú pháp và khả năng tải cấu hình; chỉ reload sau khi kết quả hợp lệ. Những địa chỉ `.test` là tên minh họa cho môi trường kiểm thử, cần có cấu hình DNS hoặc dùng header Host/`--resolve` khi thử cục bộ.

Để quan sát phân phối giữa hai backend, cho mỗi API trả về một dấu hiệu riêng, ví dụ header `X-Backend: api-1` hoặc `X-Backend: api-2`, rồi gọi nhiều request:

```bash
curl -i -H 'Host: scale.example.test' http://127.0.0.1/
curl -i -H 'Host: scale.example.test' http://127.0.0.1/
curl -i -H 'Host: scale.example.test' http://127.0.0.1/
```

Việc một số request liên tiếp đi vào cùng backend không đủ chứng minh load balancer lỗi: thuật toán, trọng số, kết nối, số worker và tình trạng backend đều ảnh hưởng kết quả. Nếu cần kết luận chính xác, kiểm tra phản hồi từ backend và log qua nhiều yêu cầu.

| Triệu chứng | Kiểm tra trước |
|---|---|
| `404 Not Found` | Có khớp đúng `server_name` và `location`? `root`/`try_files` có đúng? Backend có nhận URI mong đợi? |
| `502 Bad Gateway` | Backend có chạy, đúng host/port, đúng giao thức và kết nối được từ Nginx? |
| `504 Gateway Timeout` | Backend trả chậm hay không phản hồi? Timeout và đường mạng ra sao? |
| Header IP client không đúng | Có proxy/LB đứng trước? Chuỗi `X-Forwarded-For` và danh sách proxy tin cậy đã cấu hình đúng? |
| Các request không chia tải như dự kiến | `upstream` có nhiều backend hoạt động? Trọng số, thuật toán, affinity và log từng backend thế nào? |
| HTTPS đến proxy được nhưng backend lỗi | TLS chỉ được thiết lập đến Nginx hay Nginx còn phải thiết lập HTTPS tới backend? `proxy_pass` và cấu hình upstream có phù hợp? |

Log mặc định thường nằm tại `access.log` và `error.log` của Nginx, tùy hệ điều hành và cấu hình cài đặt. Khi cần đo hiệu năng qua proxy, có thể cấu hình log để quan sát thêm `$upstream_addr`, `$upstream_status`, `$request_time` và `$upstream_response_time`. Các giá trị này giúp xác định yêu cầu đã chuyển đến backend nào và mất thời gian ở đâu.

Đối với lỗi proxy, nên lần theo ba chặng: **client → điểm vào Nginx → backend → phản hồi quay về**. Chặng nào thất bại sẽ quyết định kiểm tra DNS, virtual host, TLS, định tuyến `location`, `upstream`, ứng dụng hay mạng.

## 10. Tình huống lựa chọn và tự kiểm tra

**Tình huống A:** Công ty cần ghi log và kiểm soát website mà máy trạm truy cập ra Internet. Thành phần chính là **forward proxy** vì chính sách áp dụng cho lưu lượng của phía client.

**Tình huống B:** Website chỉ có HTML, CSS và ảnh, chưa có API. Một **web server Nginx** là đủ để phục vụ nội dung.

**Tình huống C:** Website dùng `/api` cho một ứng dụng tại cổng 3000 và muốn client truy cập qua cổng 443. Dùng **Nginx reverse proxy** và cấu hình TLS ở điểm vào.

**Tình huống D:** API có bốn instance giống nhau, cần chia yêu cầu để mở rộng. Dùng **load balancing**; nếu xử lý ở HTTP, Nginx reverse proxy với `upstream` có thể đảm nhiệm cả hai vai trò.

**Tình huống E:** Muốn chuyển tiếp TCP tới một nhóm dịch vụ không dùng HTTP. Cân nhắc **load balancer L4** thay vì yêu cầu một reverse proxy HTTP hiểu các đường dẫn ứng dụng.

Tự trả lời các câu hỏi sau trước khi chuyển bài:

1. **Một Nginx có thể vừa là web server vừa là reverse proxy không?** Có. Nó có thể phục vụ file tĩnh tại `/assets/` và chuyển `/api/` đến backend.
2. **Reverse proxy có nhất thiết là load balancer không?** Không. Reverse proxy có thể chỉ chuyển đến một backend; cân bằng tải cần một cơ chế lựa chọn giữa nhiều đích.
3. **Forward proxy HTTPS thông thường có đọc được đường dẫn `/orders` bên trong TLS tunnel không?** Không, nếu chỉ dùng `CONNECT` để tạo đường hầm và không can thiệp vào phiên TLS.
4. **Hai backend khỏe mạnh có đủ bảo đảm website luôn sẵn sàng không?** Không. Điểm vào proxy, mạng, dữ liệu dùng chung và các phụ thuộc khác vẫn có thể gây gián đoạn.
5. **Khi Nginx báo `502`, bước đầu nên kiểm tra gì?** Kiểm tra backend được cấu hình trong `proxy_pass`/`upstream` có đang chạy, truy cập được và nói đúng giao thức hay không.

Điều cần ghi nhớ khi thiết kế là **phía nào sở hữu proxy và proxy quyết định điều gì**: web server cung cấp nội dung; reverse proxy đại diện cho dịch vụ nhận yêu cầu; forward proxy đại diện cho client gửi yêu cầu; load balancer lựa chọn backend. Trong Nginx, các vai trò này được thể hiện cụ thể qua `server`, `location`, `proxy_pass` và `upstream`.
