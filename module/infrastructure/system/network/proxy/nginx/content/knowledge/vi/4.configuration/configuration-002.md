# Các ngữ cảnh main, events, http, server, location và upstream trong Nginx

## 1. Ngữ cảnh cấu hình là gì?

Nginx dùng **chỉ thị** (*directive*) để mô tả cách hoạt động. Chỉ thị đơn kết thúc bằng dấu chấm phẩy, ví dụ **worker_processes auto;**. Chỉ thị dạng khối dùng cặp ngoặc nhọn, ví dụ **http { ... }**, tạo ra một **ngữ cảnh** (*context*). Ngữ cảnh xác định chỉ thị nào được đặt ở vị trí nào, phạm vi mà chỉ thị tác động và cách một số cấu hình được kế thừa.

Trong module **NETWORK_PROXY_NGINX**, hiểu các ngữ cảnh là nền tảng để cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi giữa proxy và backend.

Một cấu hình ngắn:

~~~nginx
worker_processes auto;        # Chỉ thị tại main.

events {                      # Khối events.
    worker_connections 1024;
}

http {                        # Khối http.
    server {                  # HTTP virtual host.
        listen 8080;
        server_name example.test;

        location / {          # Quy tắc xử lý đường dẫn URI.
            return 200 "Hello from Nginx";
        }
    }
}
~~~

**Điểm cốt lõi:** cấu trúc ngữ cảnh là cấu trúc logic của tệp cấu hình. Nhiều virtual host hoặc location vẫn có thể được cùng các Nginx worker phục vụ; không có một tiến trình riêng cho mỗi khối.

### Kết quả học tập

Sau bài này, bạn có thể xác định vị trí hợp lệ của các chỉ thị phổ biến, đọc cây cấu hình, giải thích lựa chọn virtual host và location, viết reverse proxy có upstream, nhận diện các lỗi phạm vi chỉ thị và kiểm tra cấu hình trước khi reload.

## 2. Cây ngữ cảnh của HTTP reverse proxy

~~~mermaid
flowchart TB
    M["main<br/>ngoài mọi khối"]
    E["events<br/>kết nối của worker"]
    H["http<br/>thiết lập HTTP chung"]
    U["upstream app_pool<br/>nhóm backend"]
    S1["server A<br/>virtual host"]
    S2["server B<br/>virtual host"]
    L1["location /"]
    L2["location /api/"]
    M --> E
    M --> H
    H --> U
    H --> S1
    H --> S2
    S1 --> L1
    S1 --> L2
~~~

| Ngữ cảnh | Vị trí thường dùng | Chức năng | Chỉ thị / khối đặc trưng |
| --- | --- | --- | --- |
| **main** | Cấp ngoài cùng, không có ngoặc riêng | Điều khiển tiến trình, tải module, log chung, chứa các khối lớn | **user**, **worker_processes**, **pid**, **events**, **http** |
| **events** | Bên trong **main** | Cách worker quản lý kết nối và sự kiện I/O | **worker_connections**, **multi_accept**, **use** |
| **http** | Bên trong **main** | Cấu hình chung cho HTTP và khai báo các tài nguyên dùng chung | **log_format**, **map**, **limit_req_zone**, **proxy_cache_path**, **upstream**, **server** |
| **server** | Trực tiếp trong **http** | Virtual host dựa vào địa chỉ/cổng và tên host | **listen**, **server_name**, **root**, **access_log**, **location** |
| **location** | Bên trong HTTP **server** ở cấu trúc cơ bản | Chọn cách xử lý đường dẫn, trả file, proxy hoặc gRPC | **try_files**, **return**, **proxy_pass**, **grpc_pass**, **limit_req** |
| **upstream** | Trực tiếp trong **http**, ngang hàng với **server** | Tập hợp backend và chọn phương pháp cân bằng tải | **server** (backend), **least_conn**, **ip_hash**, **keepalive** |

**main** là tên gọi của phạm vi cấp cao nhất: không viết một khối **main { ... }**. Ngoài HTTP, Nginx còn hỗ trợ những khối cấp cao như **stream** cho TCP/UDP khi module tương ứng được cài, nhưng bài này chỉ xét cấu trúc HTTP.

Từ khóa **server** có hai nghĩa theo ngữ cảnh:

~~~nginx
http {
    upstream app_pool {
        server 127.0.0.1:3001;  # Một backend.
        server 127.0.0.1:3002;  # Một backend khác.
    }

    server {                    # Một HTTP virtual host.
        listen 8080;
        server_name app.example.test;
    }
}
~~~

Dòng **server 127.0.0.1:3001;** bên trong upstream là khai báo điểm đến. Khối **server { ... }** bên trong http là cấu hình tiếp nhận và phục vụ client. Chúng không thể thay thế cho nhau.

## 3. main: cấu hình vòng đời và tài nguyên tiến trình

Những chỉ thị tại **main** ảnh hưởng đến toàn bộ Nginx:

~~~nginx
user nginx;
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    # HTTP configuration.
}
~~~

- **user nginx** xác định tài khoản worker trong mô hình chạy có đủ quyền để thay đổi danh tính tiến trình. Tài khoản và quyền thực tế phụ thuộc bản phân phối hoặc container.
- **worker_processes auto** cho phép Nginx xác định số worker dựa trên CPU mà nó nhận diện; không có một worker riêng cho mỗi website.
- **pid** là đường dẫn tệp chứa PID master, dùng trong một số thao tác điều khiển.
- **error_log** ở cấp main thiết lập nơi ghi log lỗi chung; có thể có cấu hình log ở các cấp được hỗ trợ khác.

Đặt **worker_processes** bên trong **http** hoặc **server** là sai phạm vi, bởi số worker là đặc tính của Nginx ở cấp tiến trình, không phải riêng từng virtual host.

Nginx thường đọc tệp cấu hình chính, chẳng hạn **/etc/nginx/nginx.conf**, nhưng tên và đường dẫn có thể khác theo cách cài đặt. Tệp cấu hình cấp main thường chứa một khối **events** và một khối **http**.

## 4. events: cơ chế xử lý kết nối của worker

~~~nginx
events {
    worker_connections 2048;
    # multi_accept on;
}
~~~

**worker_connections** quy định số kết nối tối đa mà một worker có thể mở theo giới hạn cấu hình. Đây không phải số request/giây, cũng không đồng nghĩa số client đồng thời được bảo đảm.

Ví dụ, với bốn worker và **worker_connections 2048**, phép nhân là 8.192 kết nối theo cấu hình. Nhưng request reverse proxy thường cần cả kết nối từ client tới Nginx và từ Nginx tới backend. Keep-alive, WebSocket, thời gian chờ backend, giới hạn file descriptor, bộ nhớ và CPU tiếp tục ảnh hưởng đến năng lực thực tế.

**multi_accept** điều khiển cách worker nhận nhiều kết nối mới trong mỗi lần thông báo sự kiện. Chỉ thị **use** có thể lựa chọn cơ chế sự kiện như epoll trên Linux, nhưng Nginx thường tự chọn cơ chế thích hợp; ép chọn thủ công chỉ nên làm khi có lý do rõ ràng.

Đặt nhầm:

~~~nginx
http {
    # SAI: worker_connections không được đặt trong http.
    # worker_connections 2048;
}
~~~

Các thiết lập trong **events** chi phối cách các worker xử lý kết nối cho toàn Nginx. Không đặt **server** hay **location** HTTP bên trong **events**.

## 5. http: nơi khai báo chính sách và tài nguyên HTTP dùng chung

Khối **http** chứa các thiết lập ảnh hưởng đến HTTP, gồm định dạng log, giới hạn request, cache, nhóm backend và các virtual host.

~~~nginx
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    log_format gateway '$remote_addr "$request" $status '
                       'rt=$request_time urt=$upstream_response_time';
    access_log /var/log/nginx/access.log gateway;

    # Định nghĩa vùng giới hạn dùng chung.
    limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;

    # Định nghĩa nhóm backend dùng chung.
    upstream app_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            # Áp dụng vùng giới hạn đã khai báo ở http.
            limit_req zone=per_ip burst=20 nodelay;
            proxy_pass http://app_pool;
        }
    }
}
~~~

Ví dụ thể hiện rõ hai tầng: **limit_req_zone** được **định nghĩa** tại http; **limit_req** được **áp dụng** ở nơi hợp lệ như http, server hoặc location. Tương tự, **proxy_cache_path** là chỉ thị tạo vùng cache tại http; **proxy_cache** có thể bật cache trong một server hoặc location cụ thể.

**log_format** cũng được khai báo trong http, trong khi **access_log** có thể được cấu hình tại http, server hoặc location theo mức độ chi tiết mong muốn.

### Include có ngữ cảnh của nơi chèn

~~~nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
~~~

Nginx xử lý nội dung tệp được include như thể nội dung đó xuất hiện ngay tại dòng **include**. Nếu include nằm bên trong http, các tệp con có thể khai báo **server { ... }** hoặc **upstream { ... }**. Chúng không được tự bao thêm khối **http { ... }** tại vị trí ấy.

Nếu include nằm trong server thì nội dung được chèn phải hợp lệ ở ngữ cảnh server. Các tên thư mục **conf.d**, **sites-enabled** chỉ là quy ước tổ chức; vị trí của câu lệnh include mới quyết định phạm vi.

Đây là nguyên nhân thường gặp của lỗi **directive is not allowed here** khi sao chép một cấu hình đầy đủ vào tệp con đang được include ở cấp http.

## 6. server: virtual host và lựa chọn tên miền

Một HTTP **server** quyết định xử lý các request đến một địa chỉ/cổng và tên host. Nhiều server có thể nghe cùng cổng:

~~~nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        location / {
            return 200 "application";
        }
    }

    server {
        listen 8080;
        server_name docs.example.test;

        location / {
            return 200 "documentation";
        }
    }
}
~~~

Thử request tới cùng một IP/cổng với hai Host khác nhau:

~~~bash
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/
curl -i -H 'Host: docs.example.test' http://127.0.0.1:8080/
~~~

Nginx dựa vào socket lắng nghe và tên host để chọn server thích hợp. Nếu không có tên khớp, request được xử lý bởi **default server** của địa chỉ/cổng tương ứng. Có thể khai báo rõ bằng **listen 8080 default_server;**.

**server_name không tự tạo bản ghi DNS**. Muốn client thật truy cập bằng tên miền, tên đó vẫn cần được phân giải đến địa chỉ Nginx.

Đối với HTTPS, TLS handshake có thể chọn chứng chỉ dựa vào SNI trước khi HTTP request được phân tích; cần cấu hình phù hợp giữa địa chỉ/cổng lắng nghe, SNI, chứng chỉ và HTTP Host. Chỉ có **server_name** không đủ để bật TLS.

Các chỉ thị thường nằm tại server gồm **listen**, **server_name**, **root**, **index**, **access_log**, **error_page** và các khối **location**. Không đặt **worker_processes** hay **upstream { ... }** trong một HTTP virtual host.

## 7. location: quyết định cách xử lý đường dẫn URI

**location** đối chiếu với đường dẫn URI của request để chọn một nhánh xử lý. Phần query string như **?page=2** không tham gia so khớp location. Nginx dùng URI đã chuẩn hóa theo các quy tắc xử lý URI của nó.

| Mẫu location | Cách so khớp |
| --- | --- |
| **location = /health** | Khớp chính xác đường dẫn /health. |
| **location /api/** | Khớp prefix /api/. |
| **location ^~ /assets/** | Khi đây là prefix dài nhất khớp, bỏ qua regex location ở mức đang xét. |
| **location ~ \.php$** | Regex phân biệt hoa/thường. |
| **location ~* \.(png\|jpg)$** | Regex không phân biệt hoa/thường. |
| **location /** | Prefix dự phòng cho request HTTP thông thường. |

### Thứ tự lựa chọn ở cấu trúc location cùng mức

1. Kiểm tra location khớp **chính xác** (**=**). Nếu có, dùng ngay.
2. Tìm **prefix dài nhất** khớp URI.
3. Nếu prefix dài nhất có **^~**, chọn prefix này, không xét regex cùng mức.
4. Nếu không, kiểm tra regex theo **thứ tự khai báo**; regex khớp đầu tiên được chọn.
5. Nếu không có regex khớp, dùng prefix dài nhất.

Ví dụ:

~~~nginx
server {
    listen 8080;
    server_name match.example.test;

    location = /health {
        return 200 "exact";
    }

    location ^~ /assets/ {
        return 200 "assets";
    }

    location /api/ {
        return 200 "api";
    }

    location ~* \.png$ {
        return 200 "png";
    }

    location / {
        return 200 "fallback";
    }
}
~~~

| Request | Nhánh được chọn | Lý do |
| --- | --- | --- |
| **/health** | **= /health** | Exact match. |
| **/assets/logo.png** | **^~ /assets/** | Prefix ưu tiên bỏ qua regex .png. |
| **/api/users** | **/api/** | Prefix dài nhất, không có regex khớp. |
| **/api/photo.png** | **~* \.png$** | Regex khớp, prefix /api/ không có ^~. |
| **/other** | **/** | Prefix dự phòng. |

Thuật toán trên dành cho các location cùng mức, đủ cho phần lớn cấu hình thông dụng. Nginx còn hỗ trợ những hình thức location lồng nhau có giới hạn và location có tên (**@name**) dùng cho chuyển hướng nội bộ; chúng có quy tắc bổ sung.

### location và proxy_pass có hai nhiệm vụ khác nhau

~~~nginx
# A: không khai báo phần URI sau địa chỉ backend.
location /api/ {
    proxy_pass http://app_pool;
}

# B: có dấu / làm phần URI của proxy_pass.
location /service/ {
    proxy_pass http://app_pool/;
}
~~~

Ở A, một request **/api/users?id=1** thường đến backend với đường dẫn **/api/users?id=1**. Ở B, request **/service/users?id=1** thường đến backend thành **/users?id=1**: phần URI khớp prefix location được thay bằng phần URI trong proxy_pass. Có những ngoại lệ với regex location, biến, rewrite và việc chuẩn hóa URI, nên cần thử thực tế sau khi thay đổi proxy_pass.

**location chọn khối xử lý; proxy_pass có thể quyết định đường dẫn thực sự gửi đến backend.**

## 8. upstream: nhóm backend và cân bằng tải

**upstream** được khai báo trực tiếp trong http, ngang cấp với server, rồi được tham chiếu bằng tên từ location.

~~~nginx
http {
    upstream orders_pool {
        server 127.0.0.1:9001 weight=2;
        server 127.0.0.1:9002 weight=1;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name orders.example.test;

        location /orders/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_pass http://orders_pool;
        }
    }
}
~~~

Cách cân bằng tải mặc định của Nginx cho upstream HTTP là **weighted round-robin**. Trong ví dụ, trọng số 2:1 hướng đến phân bổ nhiều request hơn cho backend 9001 khi các điều kiện tương đương, chứ không bảo đảm đúng hai request trên mỗi ba request.

Có thể đổi thuật toán ở cấp upstream:

~~~nginx
upstream least_busy_pool {
    least_conn;
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}

upstream sticky_by_ip_pool {
    ip_hash;
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
~~~

- **least_conn** ưu tiên backend có ít kết nối hoạt động, đồng thời xét trọng số.
- **ip_hash** cố duy trì phân bổ theo địa chỉ client; không nên coi đây là bảo đảm tuyệt đối cho session, đặc biệt khi nhiều người dùng đi qua NAT/proxy.
- **keepalive 16** đặt giới hạn cache kết nối upstream nhàn rỗi **theo mỗi worker**; không giới hạn tổng kết nối đang hoạt động hoặc số request đồng thời ở mức 16.
- Các tham số như **max_fails**, **fail_timeout**, **backup** hỗ trợ xử lý backend lỗi theo tính năng và phiên bản Nginx.

**Sai ngữ cảnh thường gặp:** viết **upstream { ... }** bên trong server hoặc location. Phải đưa khai báo upstream ra cấp http và giữ tham chiếu **proxy_pass http://orders_pool;** ở location.

Nhóm upstream là **định nghĩa logic**, không phải một tiến trình riêng đứng giữa Nginx worker và các backend. Worker tự chọn backend và mở hoặc tái sử dụng kết nối.

## 9. Ví dụ đầy đủ: HTTP web server cùng reverse proxy

Ví dụ sau dành cho môi trường thử nghiệm. Giả định có tài khoản **nginx**, các đường dẫn log/PID phù hợp, thư mục **/srv/www**, hai backend HTTP đang nghe ở cổng 3001 và 3002. Điều chỉnh theo máy thực tế; cấu hình này dùng cổng 8080 và chưa bật TLS.

~~~nginx
# main
user nginx;
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

# events
events {
    worker_connections 2048;
}

# http
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    log_format gateway '$remote_addr - $host "$request" '
                       '$status rt=$request_time upstream=$upstream_addr '
                       'urt=$upstream_response_time';
    access_log /var/log/nginx/access.log gateway;

    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;

    # upstream là anh em của server trong http.
    upstream app_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name app.example.test;
        root /srv/www;

        # Nginx tự trả phản hồi.
        location = /health {
            default_type text/plain;
            return 200 "ok";
        }

        # Phục vụ tài nguyên tĩnh.
        location ^~ /assets/ {
            try_files $uri =404;
            expires 1h;
        }

        # Reverse proxy API đến app_pool.
        location /api/ {
            limit_req zone=api_rate burst=20 nodelay;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://app_pool;
        }

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

Dòng thời gian khi client gọi **GET /api/products**:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as Nginx worker
    participant B as Backend 3001 hoặc 3002
    C->>W: GET /api/products; Host: app.example.test
    Note over W: Chọn server theo listen và Host
    Note over W: Chọn location /api/
    Note over W: Áp dụng limit_req và proxy headers
    W->>B: Chọn backend từ upstream app_pool
    B-->>W: HTTP response
    W-->>C: HTTP response; ghi access log
~~~

Kết quả:

- **/health** do location chính xác trả trực tiếp từ Nginx.
- **/assets/logo.png** được tìm dưới **/srv/www/assets/logo.png**; nếu không tồn tại thì trả 404.
- **/api/products** đi tới một trong hai backend của **app_pool**.
- Các request khác được xử lý bởi location **/**, có thể trả file tương ứng hoặc 404.

Chỉ cần **một** nhóm worker để vận hành các nhánh này; số server, location và backend không xác định số worker.

## 10. Kế thừa cấu hình giữa http, server và location

Một số chỉ thị có thể khai báo ở nhiều cấp, nhưng việc kế thừa phụ thuộc **từng module và từng chỉ thị**. Không thể giả định mọi giá trị cấp cha đều tự động cộng dồn với giá trị cấp con.

Ví dụ đáng chú ý là **proxy_set_header**:

~~~nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Với **proxy_set_header**, các chỉ thị của cấp trên chỉ được kế thừa nếu cấp hiện tại **không khai báo bất kỳ proxy_set_header nào**. Vì location đã đặt X-Request-ID, không thể mặc nhiên cho rằng Host và X-Forwarded-Proto ở http vẫn được áp dụng. Khi cần cả ba, khai báo đầy đủ trong location:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://127.0.0.1:3000;
}
~~~

Một số cặp khai báo/áp dụng quan trọng:

| Chỉ thị | Ngữ cảnh phù hợp | Điều cần nhớ |
| --- | --- | --- |
| **worker_processes** | main | Điều khiển số worker Nginx. |
| **worker_connections** | events | Giới hạn kết nối trên mỗi worker. |
| **log_format** | http | Định nghĩa mẫu log. |
| **access_log** | http, server, location | Áp dụng đích/mẫu log theo phạm vi. |
| **root** | http, server, location | Ảnh hưởng đường dẫn tìm nội dung tĩnh. |
| **listen**, **server_name** | HTTP server | Chọn virtual host. |
| **limit_req_zone** | http | Tạo vùng giới hạn tốc độ. |
| **limit_req** | http, server, location | Áp dụng vùng đã tạo. |
| **proxy_cache_path** | http | Định nghĩa đường dẫn và vùng cache. |
| **proxy_cache** | http, server, location | Chọn dùng vùng cache. |
| **proxy_pass** | Thông thường trong location | Định nghĩa proxy tới backend. |
| **grpc_pass** | Thông thường trong location | Chuyển tiếp đến gRPC backend. |

Có những ngữ cảnh bổ sung như **if in location** hoặc **limit_except**, với ràng buộc riêng. Không suy luận quyền đặt chỉ thị chỉ từ một ví dụ: kiểm tra tài liệu của chính chỉ thị và chạy **nginx -t**.

## 11. Mở rộng ngữ cảnh với HTTPS, WebSocket, gRPC và cache

Những tính năng nâng cao vẫn dựa trên cùng sơ đồ ngữ cảnh:

| Tính năng | Khai báo và áp dụng thường dùng | Chú ý |
| --- | --- | --- |
| TLS/HTTPS | **listen 443 ssl**, **ssl_certificate**, **ssl_certificate_key** ở server (một số chỉ thị SSL hỗ trợ http) | Cần chứng chỉ, khóa, SNI và quyền truy cập tệp hợp lệ. |
| WebSocket | **map** tại http; **proxy_set_header Upgrade/Connection**, **proxy_http_version** và **proxy_pass** tại location | Cần header nâng cấp và timeout phù hợp cho kết nối dài. |
| gRPC | server có HTTP/2 phù hợp; **grpc_pass** tại location | Backend gRPC cần giao thức tương ứng; cấu hình HTTP/2 phụ thuộc phiên bản. |
| HTTP cache | **proxy_cache_path** ở http; **proxy_cache** tại http/server/location | Cần chính sách key, TTL và bảo vệ dữ liệu người dùng. |
| Kiểm soát truy cập | **allow**, **deny** tại http/server/location | Nếu có reverse proxy phía trước, cần xử lý IP client thực đúng mô hình tin cậy. |
| Giới hạn tốc độ | **limit_req_zone** tại http; **limit_req** tại http/server/location | Phân biệt khai báo vùng với áp dụng giới hạn. |
| Logging | **log_format** tại http; **access_log** tại http/server/location; **error_log** ở các cấp được hỗ trợ | Log upstream giúp xác định timeout hoặc lỗi backend. |

Ví dụ WebSocket:

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    upstream ws_pool {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;
            proxy_pass http://ws_pool;
        }
    }
}
~~~

**map** phải ở cấp http. Nó tạo biến dùng tại location; không đặt map bên trong location. Với gRPC dùng HTTP/2, một số phiên bản Nginx khai báo HTTP/2 qua tham số listen, còn các phiên bản mới có chỉ thị **http2 on;**; cần dùng đúng cú pháp của phiên bản đang chạy.

## 12. Kiểm tra và chẩn đoán lỗi do ngữ cảnh

Kiểm tra trước khi thay cấu hình đang chạy:

~~~bash
# Kiểm tra cú pháp và khả năng nạp tài nguyên cấu hình.
sudo nginx -t

# Xem cấu hình đã mở rộng các include.
sudo nginx -T

# Chỉ reload khi nginx -t thành công.
sudo nginx -s reload

# Kiểm tra virtual host bằng header Host.
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/health
~~~

Tùy cách cài đặt, các lệnh có thể cần đường dẫn Nginx, tệp cấu hình hay quyền phù hợp. **nginx -T** có thể hiện thông tin cấu hình nhạy cảm; kiểm tra trước khi chia sẻ.

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra hoặc khắc phục |
| --- | --- | --- |
| **worker_connections directive is not allowed here** | Đặt worker_connections trong http/server. | Chuyển vào events. |
| **upstream directive is not allowed here** | Đặt upstream trong server/location. | Chuyển upstream ra trực tiếp trong http. |
| **server directive is not allowed here** | Đặt HTTP server bên trong location hoặc một cấp không hợp lệ. | Đặt HTTP virtual host trực tiếp trong http. |
| **http directive is not allowed here** | Tệp chứa http block lại được include trong http. | Sửa cấu trúc tệp include theo ngữ cảnh gọi. |
| Vào sai virtual host | Sai listen, Host, server_name, default server hoặc SNI. | Dùng curl với Host thích hợp; xem nginx -T và cấu hình TLS. |
| Request đi sai location | Prefix, ^~ hoặc regex có thứ tự ưu tiên khác kỳ vọng. | Đối chiếu thuật toán chọn location và URI thực tế. |
| Backend nhận sai đường dẫn | Khác nhau giữa proxy_pass có và không có phần URI cuối. | Thử request có prefix, xem log phía backend. |
| Nhiều HTTP 502 hoặc 504 | Backend không sẵn sàng, sai cổng/giao thức, timeout. | Kiểm tra error log, upstream, kết nối, thời gian phản hồi. |

### Bài tập thực hành

Với yêu cầu một virtual host có ba endpoint: **/health** trả trực tiếp, **/assets/** phục vụ file tĩnh và **/api/** reverse proxy đến hai backend, hãy:

1. Xác định ngữ cảnh đặt **worker_processes** và **worker_connections**.
2. Đặt **upstream** sao cho server có thể dùng tên nhóm backend.
3. Định nghĩa giới hạn request theo IP và áp dụng riêng cho **/api/**.
4. Giải thích vì sao **location ^~ /assets/** vẫn được chọn cho **/assets/logo.png** dù có regex location khớp đuôi .png.
5. So sánh request phía backend khi **proxy_pass** có và không có phần URI **/** ở cuối.
6. Kiểm tra cấu hình bằng **nginx -t** và dùng **curl -H 'Host: ...'** để chứng minh virtual host được chọn đúng.

## 13. Kiến thức cần ghi nhớ

- **main** điều phối cấu hình toàn cục; **events** đặt giới hạn/mô hình kết nối; **http** chứa cấu hình HTTP.
- **server** là virtual host; **location** chọn cách xử lý URI; **upstream** là tập backend. Ở HTTP, **server** và **upstream** là hai khối ngang cấp trong **http**.
- **include** sử dụng ngữ cảnh của nơi được gọi; thư mục tệp không quyết định phạm vi.
- **Chọn server**, **chọn location** và **kế thừa chỉ thị** là những cơ chế khác nhau. Một server/location được chọn đúng vẫn có thể chuyển sai URI do proxy_pass.
- Trước khi reload, dùng **nginx -t** và khi cần dùng **nginx -T** để đọc cây cấu hình thực sự được nạp.
