# Ý nghĩa của default_server và xử lý tên miền không mong đợi

Một Nginx instance có thể phục vụ nhiều tên miền trên cùng IP và cổng. Khi client gửi tên miền đã khai báo trong `server_name`, Nginx chọn virtual host phù hợp. Nhưng nếu người dùng truy cập trực tiếp bằng IP, gửi header `Host` tùy ý, sử dụng tên miền cũ, hoặc kết nối HTTPS không có SNI, câu hỏi quan trọng là: **request sẽ đi vào virtual host nào?**

Đó là vai trò của **`default_server`**. Trong module **NETWORK_PROXY_NGINX**, hiểu cơ chế này giúp triển khai Nginx làm web server và reverse proxy có chủ đích: định tuyến virtual host và `location` chính xác, không vô tình chuyển tên miền lạ vào backend, và xử lý đúng TLS/HTTPS trước khi áp dụng access control, cache, giới hạn lưu lượng và logging.

Bài học này tập trung vào cách Nginx chọn server mặc định, xử lý hostname không mong đợi và xác minh cấu hình thực tế. Các ví dụ sử dụng cổng `8080` và `8443` để có thể thực hành không phụ thuộc việc chiếm cổng 80/443.

Sau khi học, bạn có thể:

- Phân biệt **default server của một địa chỉ/cổng** với khối `server` có tên miền cụ thể.
- Giải thích mối quan hệ giữa DNS, địa chỉ IP, HTTP `Host`/`:authority`, TLS SNI và `server_name`.
- Cấu hình virtual host dự phòng để từ chối request không mong đợi thay vì chuyển nhầm đến website/backend.
- Chọn có chủ đích giữa `return 444`, phản hồi HTTP 4xx và `ssl_reject_handshake`, đồng thời hiểu giới hạn của từng cơ chế.
- Kiểm tra bằng `nginx -t`, `nginx -T`, `curl --resolve`, access/error log mà không nhầm lẫn chứng chỉ TLS với HTTP routing.

## 1. Virtual host và câu hỏi: khi không có tên miền khớp thì sao?

### 1.1. Một socket có thể phục vụ nhiều server

Ví dụ Nginx lắng nghe cổng `8080`:

~~~nginx
http {
    server {
        listen 8080;
        server_name app.example.test;
        location / { return 200 "app\n"; }
    }

    server {
        listen 8080;
        server_name api.example.test;
        location / { return 200 "api\n"; }
    }
}
~~~

Cùng một địa chỉ/cổng, request có `Host: app.example.test` chọn server ứng dụng; `Host: api.example.test` chọn server API. Nhưng một request có `Host: unknown.example.test` vẫn có thể đi tới Nginx. Nếu **không đặt `default_server` rõ ràng**, Nginx sẽ dùng **server đầu tiên được khai báo cho tổ hợp địa chỉ/cổng đang xét** làm server mặc định.

Trong ví dụ, một request đến cổng 8080 nhưng không khớp tên miền thường sẽ được xử lý trong server ứng dụng. Khi server ấy có `proxy_pass` đến backend, Nginx có thể vô tình gửi request có hostname không mong đợi tới ứng dụng.

Vì vậy, không nên dựa vào “server được viết trước” để quyết định số phận request lạ. Hãy khai báo một server mặc định có mục đích rõ ràng.

### 1.2. `default_server` là thuộc tính của `listen`

Cú pháp:

~~~nginx
server {
    listen 8080 default_server;
    server_name _;
    return 444;
}
~~~

`default_server` được gắn với **địa chỉ và cổng lắng nghe**, không phải một tính chất của `server_name`. Điều đó dẫn đến bốn hệ quả:

1. Mỗi nhóm listen tương ứng chỉ có **một default server**. Nếu khai báo `default_server` trùng cho cùng địa chỉ/cổng, `nginx -t` có thể báo `a duplicate default server`.
2. Các virtual host không có `default_server` vẫn được chọn nếu tên miền của request khớp với `server_name` của chúng.
3. `default_server` chỉ được chọn làm điểm dự phòng khi quá trình chọn server không tìm được tên phù hợp, hoặc vào những giai đoạn **chưa biết tên host**.
4. Cấu hình mặc định cho cổng `8080` không tự trở thành mặc định cho cổng `8443`, cho các địa chỉ IP khác hoặc cho listener IPv6 riêng biệt.

Điều thường gây nhầm lẫn là `server_name _;`. Dấu `_` **không phải cú pháp catch-all** của Nginx; nó chỉ là một tên ít có khả năng được client gửi. Chính `listen ... default_server` mới xác định vai trò server dự phòng.

### 1.3. Vì sao cần quan tâm đến tên miền không mong đợi?

Các request như vậy có thể đến từ:

- Người dùng mở `http://203.0.113.10:8080/` trực tiếp, trình duyệt gửi Host là địa chỉ IP.
- Tên miền cũ đã chuyển DNS, nhưng client vẫn trỏ đến IP Nginx hiện tại.
- Nhiều tên DNS cùng trỏ vào một IP trong lúc migrate hạ tầng.
- Bot hoặc công cụ quét gửi một giá trị `Host` tùy ý đến địa chỉ IP công khai.
- Một reverse proxy/load balancer phía trước gửi sai `Host` hoặc làm mất hostname ban đầu.
- Client HTTP/1.0 gửi request không có `Host`, hoặc request HTTP/1.1 không hợp lệ.
- Client TLS gửi tên SNI không khớp, hoặc không gửi SNI.

**DNS không phải bộ lọc request ở Nginx.** Việc bạn chỉ tạo bản ghi DNS cho `app.example.test` không ngăn người khác gửi `Host: anything.example.test` trực tiếp tới IP. Ngược lại, việc hostname khớp cũng **không chứng minh danh tính người gửi**: client tự điều khiển phần lớn header HTTP.

## 2. Nginx chọn server qua những bước nào?

### 2.1. Địa chỉ/cổng được xét trước tên miền

Một mô hình khái niệm cho HTTP thông thường:

~~~mermaid
flowchart TD
    A["Client kết nối địa chỉ IP và cổng"] --> B["Chọn nhóm listen tương ứng"]
    B --> C["Bắt đầu bằng default server của nhóm listen"]
    C --> D["Đọc request và xác định tên host"]
    D --> E{"Có tên khớp server_name?"}
    E -->|"Có"| F["Chọn virtual host phù hợp"]
    E -->|"Không"| G["Giữ default server"]
    F --> H["Xử lý location / rewrite / access / content"]
    G --> H
    H --> I["Trả response và ghi log"]
~~~

Trong quá trình tiếp nhận request, việc chọn cấu hình có thể xảy ra tại nhiều thời điểm: sau khi có địa chỉ/cổng kết nối, sau TLS SNI (nếu có), sau tên host ở request line dạng absolute-form, và sau header `Host`. Mô hình trên giúp hiểu kết quả thông thường; không nên hiểu việc chọn server chỉ diễn ra ở một dòng lệnh duy nhất.

Trường hợp HTTP/1.1 dùng request line phổ biến:

~~~http
GET /products HTTP/1.1
Host: app.example.test
~~~

Nginx định tuyến virtual host theo tên phù hợp với `Host` ở listener đó. Với HTTP/2 và HTTP/3, tên đích thường được biểu diễn qua pseudo-header `:authority`, thay cho mô hình request line và `Host` của HTTP/1.1.

### 2.2. Quy tắc ưu tiên `server_name`

Khi nhiều server cùng phục vụ một nhóm listen và nhiều tên có thể khớp, Nginx ưu tiên theo nhóm:

| Độ ưu tiên | Kiểu tên | Ví dụ |
|---|---|---|
| 1 | Tên chính xác | `server_name api.example.test;` |
| 2 | Wildcard bắt đầu bằng `*`, chọn mẫu dài nhất phù hợp | `server_name *.example.test;` |
| 3 | Wildcard kết thúc bằng `*`, chọn mẫu dài nhất phù hợp | `server_name mail.*;` |
| 4 | Regex phù hợp đầu tiên theo thứ tự cấu hình | `server_name ~^user[0-9]+\.example\.test$;` |
| 5 | Không khớp tên nào | Chọn server mặc định của listener |

Ví dụ `api.example.test` khớp cả tên chính xác và `*.example.test` thì tên **chính xác** thắng. `server_name _;` không phải wildcard, vì vậy nó không “bắt mọi tên” ở nhóm 2 hoặc 3.

Một số cú pháp như `server_name .example.test;` có thể khớp cả tên gốc `example.test` và các tên con theo quy tắc đặc biệt của Nginx. Chỉ dùng wildcard khi thực sự muốn phục vụ một nhóm tên; đừng dùng wildcard rộng để xử lý request lạ nếu mục tiêu là **từ chối chúng**.

### 2.3. Thiếu hoặc sai `Host` khác với hostname không khớp

Cần phân biệt ba tình huống:

| Request | Ý nghĩa | Hành vi có thể gặp |
|---|---|---|
| `Host: other.example.test` | Header hợp lệ nhưng không có `server_name` phù hợp | Đi vào default server của listener |
| HTTP/1.0 không có `Host` | Một số request HTTP/1.0 hợp lệ không mang host | Có thể dùng server tên rỗng nếu cấu hình phù hợp, nếu không thường dựa vào default server |
| HTTP/1.1 thiếu `Host` hoặc `Host` sai cú pháp | Vi phạm yêu cầu của giao thức hoặc bị Nginx xác định không hợp lệ | Có thể bị từ chối **400 Bad Request** rất sớm |

Không nên kỳ vọng mọi request “thiếu host” đều chạy đến `return 444` của default server. Nginx có thể từ chối ngay trong quá trình parse request. `server_name "";` được dùng khi muốn xử lý riêng tên server rỗng, nhưng nó không thay thế chính sách default server và không biến một request HTTP/1.1 sai chuẩn thành hợp lệ.

## 3. Thiết kế default virtual host cho HTTP

Một phương án thường dùng là tạo **server dự phòng chỉ để từ chối** và các virtual host rõ tên chỉ để phục vụ nội dung đã cho phép.

### 3.1. Cấu hình độc lập có thể thực hành

Đây là ví dụ `nginx.conf` tối giản trên cổng 8080. Cần điều chỉnh tên tài khoản, đường dẫn log và hệ thống quản lý Nginx theo môi trường thực tế; không dán cả khối `http { ... }` vào một file đã được include **bên trong** khối `http` khác.

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format host_route
        'remote=$remote_addr addr=$server_addr:$server_port '
        'request="$request" raw_host="$http_host" '
        'host="$host" server="$server_name" '
        'status=$status upstream="$upstream_addr"';

    # Cổng 8080: server mặc định cho request không khớp tên.
    server {
        listen 8080 default_server;
        listen [::]:8080 default_server;
        server_name _;

        access_log /var/log/nginx/unmatched-host.log host_route;
        return 444;
    }

    # Virtual host đã cho phép: website chính.
    server {
        listen 8080;
        listen [::]:8080;
        server_name app.example.test;

        access_log /var/log/nginx/app-access.log host_route;

        location = /health {
            default_type text/plain;
            return 200 "app ok\n";
        }

        location / {
            root /srv/www/app;
            index index.html;
            try_files $uri $uri/ =404;
        }
    }

    # Virtual host đã cho phép: API reverse proxy.
    server {
        listen 8080;
        listen [::]:8080;
        server_name api.example.test;

        access_log /var/log/nginx/api-access.log host_route;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

Cấu hình này giả định hệ thống hỗ trợ listen IPv6 và Nginx có thể tạo/ghi các file log tương ứng. Các request đến `app.example.test` truy cập web; request đến `api.example.test` mới được chuyển đến backend `127.0.0.1:9000`. Request có tên không khớp, nếu đã được parse thành request hợp lệ, đi vào khối mặc định.

Việc thêm `listen [::]:8080 default_server;` là có chủ đích: IPv4 và IPv6 có thể có **nhóm listener riêng**. Nếu máy không bật IPv6 hoặc dịch vụ không dùng IPv6, cần điều chỉnh những dòng đó cho phù hợp.

### 3.2. `return 444` có nghĩa gì?

`444` là mã **đặc thù của Nginx**, dùng để **đóng kết nối mà không gửi HTTP response**. Đây không phải mã trạng thái HTTP chuẩn để client nhận và phân tích như 404 hoặc 403.

Vì vậy:

- `curl` có thể báo `Empty reply from server` thay vì in ra dòng `HTTP/1.1 444`.
- Trình duyệt thường hiển thị lỗi kết nối hoặc phản hồi trống.
- Access log của Nginx vẫn có thể ghi `status=444` nếu request đã vào quá trình xử lý và logging được bật.
- Công cụ giám sát kỳ vọng status HTTP chuẩn có thể khó phân loại kết quả; khi cần phản hồi rõ ràng, nên cân nhắc `return 404;` hoặc `return 421;` theo chính sách.

`444` hữu ích cho một listener không muốn cung cấp nội dung đối với Host lạ. Tuy nhiên, nó không thể thay thế firewall, rate limiting, WAF hoặc kiểm soát truy cập nếu mục tiêu là chống lạm dụng tài nguyên.

### 3.3. Chọn 400, 403, 404, 421 hay 444?

| Kết quả | Ý nghĩa cho client | Tình huống có thể chọn |
|---|---|---|
| `400 Bad Request` | Request không hợp lệ | Thường do Nginx tự phát hiện request/Host sai chuẩn; có thể chọn nếu API muốn báo rõ request lỗi |
| `403 Forbidden` | Server hiểu request nhưng từ chối | Chính sách truy cập chủ động; không trực tiếp mang nghĩa “tên miền không tồn tại” |
| `404 Not Found` | Không cung cấp tài nguyên tương ứng | Default site muốn có phản hồi HTTP hợp lệ, dễ giám sát |
| `421 Misdirected Request` | Request đã đến server không phù hợp để xử lý authority đó | Hữu ích cho một số tình huống HTTP/2, TLS hoặc kết nối tái sử dụng và sai authority |
| `444` (Nginx riêng) | Đóng kết nối, không gửi phản hồi HTTP | Catch-all không muốn trả nội dung; client có thể xem là lỗi truyền tải |

Không có một mã duy nhất đúng cho mọi hệ thống. Với API public cần phản hồi chuẩn, `404` hoặc `421` có thể dễ vận hành hơn `444`. Với listener catch-all chống request Host không hợp lệ về mặt định tuyến, `444` là lựa chọn phổ biến.

**Lưu ý:** `421` là mã HTTP hợp lệ nhưng không có nghĩa Nginx sẽ tự kiểm tra mọi mâu thuẫn SNI/Host để trả `421` chỉ vì bạn tạo default server. Muốn chính sách đó phải có cơ chế phát hiện và cấu hình tương ứng; trong Nginx, việc chọn server, kiểm soát Host và hành vi phiên kết nối vẫn cần được kiểm tra cụ thể.

## 4. Default server trên mỗi địa chỉ IP, cổng và giao thức

`default_server` thuộc **listen address/port** nên những cấu hình sau là khác nhau:

~~~nginx
server {
    listen 8080 default_server;       # IPv4:8080 theo listen này
    server_name _;
    return 444;
}

server {
    listen [::]:8080 default_server;  # IPv6:8080
    server_name _;
    return 444;
}
~~~

Trong triển khai thực tế, bạn có thể đặt hai `listen` trong **cùng một khối `server`** như ví dụ phần 3. Chỉ khai báo một default server cho mỗi nhóm địa chỉ/cổng tương ứng.

Tương tự, nếu máy có IP riêng dành cho website, cấu hình `listen 192.0.2.10:8080 default_server;` (dùng IP tài liệu để minh họa) có thể khác với cấu hình trên wildcard address. Khi sử dụng nhiều IP cụ thể, phải kiểm tra Nginx chọn nhóm listener nào; không nên giả định một default server cho `0.0.0.0:8080` bao phủ mọi cách tổ chức listen theo cùng cổng.

Bảng kiểm tra:

| Client kết nối đến | Những gì phải kiểm tra |
|---|---|
| IPv4 cổng 80 | Khối listen IPv4 cổng 80 và default tương ứng |
| IPv4 cổng 443 | Khối listen HTTPS cổng 443 và default TLS |
| IPv6 cổng 80 | Khối `listen [::]:80` và cách triển khai IPv4/IPv6 trên hệ thống |
| IPv6 cổng 443 | Khối `listen [::]:443 ssl` và chứng chỉ/TLS |
| Một IP riêng khác | Các `listen IP:PORT` dành riêng IP đó |
| Cổng quản trị 8080/8443 | Default dành riêng cổng quản trị nếu public binding là cần thiết |

Chỉ tạo default server HTTP ở cổng 80 **không bảo vệ** HTTPS 443. Khi có cả hai giao thức, phải thiết kế mỗi listener theo đúng cơ chế của nó.

## 5. HTTPS: SNI và HTTP Host được xử lý ở hai thời điểm

### 5.1. TLS chọn cấu hình trước khi có HTTP request

Với HTTPS qua TCP, client bắt đầu bằng TCP rồi **TLS handshake**, sau đó mới gửi HTTP. TLS extension **SNI (Server Name Indication)** có thể cho Nginx biết tên miền client muốn liên hệ từ giai đoạn handshake. Nginx dùng thông tin này để chọn chứng chỉ và một phần cấu hình TLS phù hợp.

Sau handshake, request HTTP có `Host` (HTTP/1.1) hoặc `:authority` (HTTP/2/HTTP/3). Hai giá trị **có thể khác nhau**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend
    C->>N: TCP tới IP:8443
    C->>N: TLS ClientHello, SNI=app.example.test
    N-->>C: Chứng chỉ được chọn theo SNI
    C->>N: HTTP request, Host=app.example.test
    N->>N: Chọn virtual host HTTP và location
    N->>A: Chỉ khi location proxy_pass
    A-->>N: HTTP response
    N-->>C: HTTP response qua TLS
~~~

Mô hình trên minh họa trường hợp tên nhất quán. Nếu không có SNI hoặc SNI không khớp server nào, Nginx dùng TLS default server để thực hiện bước handshake ban đầu. Nếu ở giai đoạn HTTP xuất hiện Host không mong đợi, việc định tuyến/phản hồi HTTP vẫn cần được kiểm tra riêng.

**Chứng chỉ TLS phải khớp tên client dùng để kiểm chứng.** Một server trả về đúng status sau handshake không giải quyết được lỗi chứng chỉ, và một chứng chỉ hợp lệ cũng không chứng minh Nginx đã chọn đúng HTTP virtual host.

### 5.2. Default TLS server từ chối handshake không mong đợi

Trong các phiên bản Nginx hỗ trợ `ssl_reject_handshake` (directive xuất hiện từ Nginx 1.19.4), có thể cấu hình một server TLS mặc định chỉ để từ chối các handshake không khớp tên được phục vụ:

~~~nginx
# Ví dụ đặt bên trong http { ... }.

server {
    listen 8443 ssl default_server;
    listen [::]:8443 ssl default_server;
    server_name _;

    ssl_reject_handshake on;
    return 444;
}

server {
    listen 8443 ssl;
    listen [::]:8443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.crt;
    ssl_certificate_key /etc/nginx/tls/app.key;

    location / {
        root /srv/www/app;
        index index.html;
    }
}
~~~

Ý nghĩa:

- Client có SNI `app.example.test`: Nginx có thể chọn TLS context của virtual host ứng dụng, trả chứng chỉ `app.crt` rồi tiếp tục nhận HTTP.
- Client không có SNI, hoặc gửi SNI không khớp virtual host: default TLS server có thể **từ chối handshake**, nên HTTP chưa bắt đầu và `return 444` chưa có cơ hội tạo phản hồi.
- Client bắt tay thành công với SNI hợp lệ nhưng gửi HTTP Host không khớp: vẫn phải xét routing HTTP. `return 444` ở default server có thể chặn request nếu nó được định tuyến tới server mặc định; không được xem `ssl_reject_handshake` một mình là chính sách allowlist Host sau handshake.

Phải kiểm tra `nginx -v`/`nginx -V` và cấu hình hiện tại. Với Nginx cũ không hỗ trợ `ssl_reject_handshake`, có thể cần một **chứng chỉ dự phòng** ở TLS default server rồi từ chối ở lớp HTTP. Khi đó client có thể nhận lỗi chứng chỉ trước khi nhìn thấy response HTTP; đây là hành vi bình thường của TLS.

Nếu chia sẻ IP/cổng giữa nhiều website, default TLS server cũng ảnh hưởng các kết nối thiếu SNI. Chỉ bật chính sách từ chối khi chắc chắn các client cần hỗ trợ đều gửi SNI đúng.

### 5.3. SNI khác Host: vì sao khó dựa vào một giá trị?

Giả sử request được tạo với:

- SNI: `app.example.test`
- HTTP Host: `other.example.test`

TLS có thể chọn chứng chỉ `app.example.test` trong handshake, nhưng HTTP Host lại yêu cầu một authority khác. Trong một số cấu hình, Nginx có thể định tuyến HTTP sang server khác hoặc trả lỗi do sự không nhất quán của host/protocol. Một số client HTTP/2 còn có thể **tái sử dụng kết nối TLS** cho nhiều authority khi các điều kiện chứng chỉ và kết nối cho phép; vì vậy chính sách “SNI luôn phải bằng Host từng request” có thể chặn trường hợp hợp lệ.

Đối với một ứng dụng yêu cầu Host cố định, nên dùng virtual host chính xác, một default server từ chối hostname lạ, và cơ chế kiểm tra authority của tầng proxy/ứng dụng khi cần. Đừng chỉ so sánh giá trị SNI với Host bằng một quy tắc cứng mà chưa xét HTTP/2/HTTP/3, proxy phía trước và cách client tái sử dụng kết nối.

## 6. Chuyển hướng tên miền hợp lệ mà không mở cửa cho Host lạ

Một nhu cầu phổ biến là **redirect HTTP sang HTTPS**. Nếu viết trong default server:

~~~nginx
# Ví dụ nên tránh nếu áp dụng cho mọi Host chưa được kiểm soát:
return 301 https://$host$request_uri;
~~~

`$host` chịu ảnh hưởng bởi tên được client cung cấp (với quy tắc chuẩn hóa/fallback của Nginx). Một client có thể gửi Host không mong đợi; việc chèn Host đó vào `Location` có thể tạo redirect đến tên miền do bên ngoài chọn, làm phức tạp việc kiểm soát domain và các liên kết được ứng dụng sinh ra.

Thay vào đó, đặt redirect **chỉ tại server có tên được cho phép** và dùng domain đích cố định:

~~~nginx
# HTTP: host hợp lệ được redirect sang URL chuẩn.
server {
    listen 8080;
    server_name app.example.test www.app.example.test;

    return 308 https://app.example.test$request_uri;
}

# HTTP: host không được khai báo bị từ chối.
server {
    listen 8080 default_server;
    server_name _;

    return 444;
}
~~~

Ở môi trường production dùng 80/443, hãy thay cổng và URL cho phù hợp. Ví dụ trên giả định HTTPS chuẩn thực tế sẽ nghe ở cổng mặc định 443; nếu thực hành HTTPS ở cổng `8443`, URL redirect phải chỉ rõ `:8443`.

`301` và `308` đều là chuyển hướng vĩnh viễn; `308` giữ nguyên phương thức và body theo ngữ nghĩa HTTP tốt hơn cho request không phải GET, nhưng client có thể cache redirect. Cần chọn theo yêu cầu sử dụng và kiểm tra với các phương thức ứng dụng đang phục vụ.

Ngay cả khi default server đã chặn Host lạ, backend vẫn nên xây dựng các URL tuyệt đối, callback và liên kết đặt lại mật khẩu từ **tên miền tin cậy** hoặc cấu hình allowlist. Không được coi `Host` và `X-Forwarded-Host` từ bất kỳ client nào là nguồn danh tính đáng tin cậy.

## 7. Reverse proxy, upstream và tác động của Host sai

### 7.1. Default virtual host có thể vô tình lộ ứng dụng backend

Xét cấu hình:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Nếu đây là server đầu tiên và duy nhất trên cổng 8080, nó cũng trở thành default server. Request sau có thể đi đến backend dù Host **không** phải `app.example.test`:

~~~bash
curl -i -H 'Host: unintended.example.test' \
  http://127.0.0.1:8080/
~~~

Khi proxy, `proxy_set_header Host $host;` có thể chuyển tên Host mà client cung cấp xuống ứng dụng. Nếu ứng dụng dùng Host đó để tạo redirect, liên kết đăng nhập, URL xác nhận tài khoản hoặc cache key, lỗi cấu hình có thể trở thành vấn đề bảo mật hoặc tính đúng đắn.

Việc thêm một `server` có `listen 8080 default_server; return 444;` giúp ngăn **request có tên không khớp** đi vào proxy này. Tuy vậy, client vẫn có thể **tự gửi đúng Host được cho phép** dù kết nối trực tiếp bằng IP; nếu yêu cầu xác thực người gửi, cần thêm xác thực, access control, firewall hoặc mạng riêng.

### 7.2. Header chuyển tiếp cần có ranh giới tin cậy

Trong location reverse proxy, các header thường gặp:

~~~nginx
location / {
    proxy_set_header Host              $host;
    proxy_set_header X-Real-IP         $remote_addr;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    proxy_pass http://127.0.0.1:9000;
}
~~~

`$host` thường là hostname Nginx xác định được qua request; nó **không phải giá trị đã được chứng thực**. `$http_host` phản ánh header Host đến từ client ở dạng gần với header gốc hơn, có thể gồm port. Nếu ứng dụng cần dùng host để tạo URL hoặc xác thực callback, nó phải giới hạn vào danh sách domain hợp lệ.

`$proxy_add_x_forwarded_for` nối địa chỉ client mà Nginx nhìn thấy vào chuỗi `X-Forwarded-For` sẵn có. Nếu trước Nginx có proxy, cần cấu hình tin cậy nguồn proxy và Real IP đúng; nếu không, backend không nên tin mọi địa chỉ xuất hiện bên trái chuỗi là client thật.

Những cơ chế như `proxy_cache`, `limit_req` hay `auth_request` chạy tại location của request được chọn. Một default server chuyển nhầm Host lạ vào ứng dụng có thể khiến request đi vào chính sách cache, xác thực hoặc giới hạn không được thiết kế cho tên lạ. Chặn tại virtual host giúp đường đi rõ ràng hơn, nhưng mỗi cơ chế vẫn cần kiểm tra độc lập.

### 7.3. WebSocket và gRPC không bỏ qua lựa chọn virtual host

Đường đi ban đầu của WebSocket vẫn là một request HTTP (thường HTTP/1.1 với yêu cầu `Upgrade`). gRPC thường dùng HTTP/2 và cần handler `grpc_pass` tương ứng. Cả hai vẫn dựa trên listener và tên/authority để tìm cấu hình `server`.

Do vậy, default server phải được thiết kế cả cho cổng WebSocket hoặc gRPC công khai. Đừng giả định “không có trình duyệt truy cập” thì hostname không cần kiểm soát. Nếu TLS/HTTP2 được chia sẻ cho nhiều dịch vụ, cần tính đến SNI, `:authority`, chứng chỉ và các khả năng kết nối tái sử dụng.

## 8. Kiểm thử có hệ thống bằng curl và log

### 8.1. Kiểm tra cấu hình trước khi gửi request

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` kiểm tra cú pháp và một số tài nguyên cấu hình; `nginx -T` còn in cấu hình đã nạp từ nhiều tệp. Nếu môi trường dùng đường dẫn cấu hình tùy chỉnh, cần chạy lệnh với đúng `-c`/prefix và quyền tương ứng. `nginx -T` có thể in thông tin nhạy cảm đang nằm trực tiếp trong cấu hình; không chia sẻ toàn bộ đầu ra một cách tùy tiện.

Sau khi chỉnh cấu hình, nạp lại bằng cơ chế vận hành phù hợp:

~~~bash
sudo systemctl reload nginx
~~~

Lệnh trên chỉ áp dụng cho dịch vụ được quản lý bởi systemd và đã cấu hình reload. Nếu dùng container hoặc một Nginx instance độc lập, cần dùng cơ chế reload của chính instance đó.

### 8.2. Thử các trường hợp HTTP trên cổng 8080

Với ví dụ phần 3, chạy:

~~~bash
# Tên miền hợp lệ, cùng IP:8080
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/health

# Tên miền không mong đợi
curl -v -H 'Host: other.example.test' \
  http://127.0.0.1:8080/

# Truy cập trực tiếp IP, client thường gửi Host dạng IP:port
curl -v http://127.0.0.1:8080/

# Domain API đã khai báo (cần backend 9000 hoạt động)
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/
~~~

Đầu ra mong đợi:

| Trường hợp | Kết quả dự kiến |
|---|---|
| `app.example.test /health` | HTTP 200 với body `app ok` |
| `other.example.test` | Nginx đóng kết nối theo `444`, curl thường báo phản hồi trống |
| `127.0.0.1:8080` | Host dạng IP không khớp server app/api, nên rơi vào default |
| `api.example.test` | Request tới backend 9000; nếu backend chết, có thể là 502 |
| HTTP/1.1 thiếu Host hoặc Host sai cú pháp | Có thể bị trả 400 trước khi chạy logic catch-all |

Khi một case thất bại, hãy đọc **access log của đúng virtual host** và error log. Với `return 444`, đừng tìm dòng HTTP status 444 trong response vì Nginx không gửi response đó.

### 8.3. Với HTTPS, chỉ sửa header Host là chưa đủ để kiểm tra SNI

Câu lệnh:

~~~bash
curl -k -H 'Host: app.example.test' https://127.0.0.1:8443/
~~~

không phải phép thử hoàn chỉnh cho SNI `app.example.test`. URL dùng địa chỉ IP, nên client có thể không gửi SNI tương ứng với tên miền ứng dụng. Thêm `-k` bỏ kiểm tra chứng chỉ cũng có thể che lỗi chọn TLS server.

Cách kiểm thử tốt hơn là giữ **hostname trong URL**, nhưng ép địa chỉ kết nối bằng `--resolve`:

~~~bash
curl -v \
  --resolve app.example.test:8443:127.0.0.1 \
  https://app.example.test:8443/
~~~

Lệnh này giúp client kết nối IP `127.0.0.1` nhưng vẫn dùng `app.example.test` trong URL để xác định SNI và Host, đồng thời thực hiện xác minh chứng chỉ như bình thường. Muốn phép thử thành công, chứng chỉ phải tin cậy và hợp lệ cho tên miền đó; trong phòng lab dùng CA tự tạo có thể truyền `--cacert <duong-dan-CA.pem>` hoặc tạm dùng `-k` **chỉ khi muốn bỏ qua xác minh chứng chỉ để kiểm tra đường đi**.

Để thử trường hợp **SNI hợp lệ nhưng Host HTTP khác**, có thể dùng:

~~~bash
curl -vk \
  --resolve app.example.test:8443:127.0.0.1 \
  -H 'Host: other.example.test' \
  https://app.example.test:8443/
~~~

Để thử trường hợp **SNI không được khai báo**:

~~~bash
curl -vk \
  --resolve unknown.example.test:8443:127.0.0.1 \
  https://unknown.example.test:8443/
~~~

Với `ssl_reject_handshake on` ở default TLS server, trường hợp thứ hai thường thất bại tại **TLS handshake** và sẽ không có HTTP status. Trường hợp thứ nhất có thể bắt tay TLS thành công theo SNI app rồi rơi vào xử lý HTTP host không khớp. Kết quả chính xác cần đối chiếu log và cấu hình Nginx đang chạy.

Một cách quan sát TLS SNI độc lập với HTTP là:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername app.example.test
~~~

Lệnh này hữu ích để quan sát chứng chỉ, trạng thái TLS và lỗi bắt tay. Nó không tự chứng minh request HTTP sẽ được chọn vào virtual host nào sau handshake.

### 8.4. Ghi log đủ để phân biệt ba tên

Một log format thực hành có thể chứa:

~~~nginx
log_format vh_debug
    'remote=$remote_addr sni="$ssl_server_name" '
    'raw_host="$http_host" host="$host" '
    'server="$server_name" addr="$server_addr:$server_port" '
    'request="$request" status=$status';
~~~

| Biến | Cho biết điều gì? |
|---|---|
| `$ssl_server_name` | SNI client gửi trong TLS handshake; trống nếu không có/không áp dụng |
| `$http_host` | Giá trị header Host đầu vào (nếu có), thường có thể bao gồm port |
| `$host` | Host mà Nginx xác định từ request, có quy tắc chuẩn hóa và fallback; không nhất thiết y hệt `$http_host` |
| `$server_name` | Tên server được dùng trong cấu hình xử lý request; không phải bằng chứng người gọi sở hữu domain |
| `$server_addr`, `$server_port` | Địa chỉ local và cổng nơi request đến |
| `$status` | Trạng thái xử lý HTTP được Nginx ghi nhận, có thể là 444 |
| `$upstream_addr` | Backend đã được liên hệ nếu có, giúp nhận ra Host lạ có bị proxy nhầm hay không |

**Chú ý môi trường reverse proxy nhiều tầng:** phía trước Nginx có thể là CDN hoặc load balancer, và hostname ở phía Nginx sẽ phản ánh việc proxy đó giữ/thay header. Nếu thấy mọi request rơi vào default, hãy đối chiếu header Host và listener từ proxy phía trước trước khi thay `server_name` tùy tiện.

## 9. Những sai lầm phổ biến và cách sửa

### 9.1. “Đã có `server_name _;` nên mọi Host lạ sẽ vào khối này”

Sai khi khối không được đặt làm default của listener:

~~~nginx
server {
    listen 8080;
    server_name _;
    return 444;
}
~~~

Nếu một server khác đứng trước trên cùng nhóm listen, chính server trước có thể là default. Sửa bằng `listen 8080 default_server;` ở khối catch-all và bảo đảm không có default trùng.

### 9.2. “Đã đặt default ở 80 nên truy cập HTTPS cũng bị chặn”

Sai vì 80 và 443 là hai nhóm listener khác nhau. HTTPS còn có **TLS handshake và SNI** trước HTTP. Thiết kế riêng default TLS server; không sao chép máy móc cách trả 444 ở HTTP rồi kỳ vọng nó thay thế được việc chọn chứng chỉ.

### 9.3. “Chỉ cần đặt site chính đầu tiên”

Nếu không đặt explicit default, thứ tự xuất hiện có thể xác định server mặc định. Khi include thêm file hoặc đổi cách sắp xếp cấu hình, default có thể thay đổi ngoài ý muốn. Giải pháp là **đặt default có chủ đích** cho từng listener. Phần cấu hình HTTP còn lại nên đặt tên domain rõ ràng.

### 9.4. “Request đi vào server đúng nghĩa là DNS đã được xác minh”

Không đúng. DNS phân giải IP ở phía client; Nginx chọn server dựa trên listener và tên được truyền qua giao thức. Client có thể kết nối trực tiếp đến IP rồi gửi `Host: app.example.test`. Nếu backend yêu cầu bảo vệ nội bộ hoặc quyền truy cập theo người dùng, cần dùng xác thực, mạng riêng, mTLS, access policy hoặc cơ chế bảo vệ thích hợp.

### 9.5. “Trả redirect đến `https://$host` ở default là an toàn”

Không phải mặc định. Host có thể do client lựa chọn. Nếu một catch-all phản chiếu Host vào `Location`, hệ thống có thể tạo redirect đến domain không mong đợi. Chỉ redirect các tên đã khai báo, sử dụng **canonical hostname cố định** trong URL đích.

### 9.6. “TLS handshake thành công nghĩa là Host hợp lệ”

TLS chứng minh client đã bắt tay theo chứng chỉ và chính sách TLS của server được chọn; Host HTTP xuất hiện sau đó, có thể khác SNI. Trong hệ thống hỗ trợ HTTP/2, kết nối còn có thể mang nhiều authority hợp lệ theo điều kiện tái sử dụng. Cần xem riêng TLS, định tuyến HTTP và chính sách ứng dụng.

### 9.7. “404/444 chứng minh Nginx không hề dùng backend”

Để xác nhận, cần log `$upstream_addr`/`$upstream_status`. Một `404` có thể đến từ backend hoặc Nginx. Với `444` do default server trả trước `proxy_pass`, request thường không đến backend, nhưng nên dựa vào log/trace để xác nhận đường đi cụ thể.

### 9.8. “Cấu hình đúng cú pháp là cấu hình đúng hành vi”

`nginx -t` kiểm tra cú pháp, context và một số tài nguyên cần thiết; nó không tạo mọi request Host/SNI có thể có và không kiểm tra domain DNS, backend hay tất cả chính sách ứng dụng. Kết hợp **nginx -T**, **curl với Host/SNI đúng**, access log và error log.

## 10. Tình huống ứng dụng

### Tình huống A: server app trở thành catch-all sau khi thêm virtual host

Bạn thêm `app.example.test` trước `api.example.test`. Không server nào khai báo `default_server`. Sau deploy, quét IP thấy nội dung ứng dụng dù client gửi `Host: scanner.example.test`. Cách sửa: tạo server mặc định với `listen ... default_server` và hành vi từ chối rõ ràng, rồi xác minh lại bằng `curl -H 'Host: scanner.example.test'`.

### Tình huống B: HTTP bị chặn nhưng HTTPS vẫn trả chứng chỉ app

Bạn cấu hình catch-all chỉ ở 80. Client đến 443 không SNI vẫn thấy chứng chỉ app hoặc handshake hoàn tất với chứng chỉ không đúng host. Cách sửa: rà soát listener 443, default TLS server và chính sách `ssl_reject_handshake`/chứng chỉ dự phòng. Kiểm tra bằng hostname trong URL cùng `curl --resolve` hoặc `openssl s_client`.

### Tình huống C: chuyển từ CDN sang Nginx làm lộ lỗi Host

CDN trước đây luôn chuyển tiếp hostname canonical, nhưng proxy mới gửi `Host` bằng IP backend hoặc tên nội bộ. Các request rơi vào default 444. Đừng xóa default server để “cứu” request; hãy sửa cấu hình forward Host ở lớp proxy đã xác thực, đồng thời xác minh tên domain được phép và backend mong đợi header gì.

### Tình huống D: redirect domain lạ sang chính domain lạ

Một default virtual host dùng `return 301 https://$host$request_uri;`. Khi client gửi `Host: random.example.test`, Nginx trả `Location: https://random.example.test/...`. Muốn redirect tên hợp lệ về site chính, đặt redirect ở những `server_name` tương ứng và dùng tên đích cố định; với tên lạ, từ chối bằng default server.

### Tình huống E: hai địa chỉ IP cùng một cổng nhưng default không đúng

Máy có nhiều IP phục vụ tenant khác nhau. Một virtual host dùng `listen <IP_A>:8080`, một số khác dùng `listen <IP_B>:8080`. Cấu hình default ở một nhóm IP không giải thích hết request đến nhóm kia. Đọc `nginx -T` và xác định địa chỉ nhận request, rồi thiết lập default cho từng nhóm listen cần bảo vệ.

## 11. Bài tập tự kiểm tra

1. Có hai khối `server` cùng `listen 8080`, không khai báo `default_server`. Request `Host: other.example.test` sẽ chọn khối nào? Điều gì có thể thay đổi khi thêm một file include?
2. Vì sao `server_name _;` không phải wildcard? Nếu chỉ thêm dòng đó vào server cuối cùng, có bảo đảm chặn request Host lạ không?
3. Một máy phục vụ cả IPv4 và IPv6 trên 8080. Bạn cần kiểm tra những listener nào để chắc chắn request không khớp được xử lý ở cả hai họ địa chỉ?
4. Phân biệt kết quả của `return 404;` và `return 444;` trên client. Vì sao `curl` có thể báo “Empty reply from server” trong trường hợp thứ hai?
5. Khi client gửi SNI `app.example.test` và HTTP Host `other.example.test`, chứng chỉ thường được quyết định ở giai đoạn nào? Những bước gì quyết định HTTP response sau đó?
6. Vì sao `curl -H 'Host: app.example.test' https://127.0.0.1:8443/` không đủ để kiểm thử SNI? Viết lệnh dùng `--resolve` để giữ hostname trong URL nhưng kết nối đến `127.0.0.1`.
7. Một API public được Nginx proxy qua `proxy_pass`. Nếu không có default server riêng, lỗi gì có thể xảy ra khi bot gửi một Host không được khai báo? Những log variable nào giúp chứng minh request đã/không đến upstream?
8. Một cấu hình default server trả `return 301 https://$host$request_uri;`. Hãy phân tích nguy cơ và viết lại để chỉ chuyển hướng `app.example.test`/`www.app.example.test` về domain canonical.
9. Nginx báo `a duplicate default server` khi chạy `nginx -t`. Bạn sẽ đọc phần cấu hình nào để tìm xung đột? Vì sao `server_name` khác nhau không giải quyết được lỗi này?
10. Nêu lý do vì sao **Host hợp lệ không đồng nghĩa client đã được xác thực**, và đề xuất thêm ít nhất một cơ chế phù hợp khi backend chứa API nội bộ.

Khi thực hành, hãy đối chiếu từng test case theo bốn thông tin: **listener IP:port**, **SNI (nếu có)**, **Host/authority HTTP**, và **virtual host thực tế trong log**. Sự tách biệt đó giúp giải thích chính xác cả việc định tuyến request lẫn xử lý tên miền không mong đợi.
