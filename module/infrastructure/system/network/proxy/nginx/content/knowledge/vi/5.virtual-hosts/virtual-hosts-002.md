# Quan hệ giữa socket lắng nghe, server block và virtual host

## 1. Ba khái niệm dễ bị nhầm lẫn

Giả sử một máy Nginx có địa chỉ IPv4 `203.0.113.10` và phục vụ hai website:

- `app.example.test`: chuyển tiếp request đến ứng dụng web.
- `docs.example.test`: phục vụ tài liệu tĩnh.

Cả hai tên miền có thể trỏ đến **cùng một địa chỉ IP**, client kết nối đến **cùng cổng 443**, nhưng Nginx vẫn trả nội dung tương ứng từng website. Điều này được thực hiện nhờ sự phối hợp của **socket lắng nghe**, **khối `server`** và **virtual host**.

| Khái niệm | Ý nghĩa | Trả lời câu hỏi |
| --- | --- | --- |
| **Socket lắng nghe** (*listening socket*) | Tài nguyên của hệ điều hành để Nginx chấp nhận kết nối đến một địa chỉ/cổng, với giao thức vận chuyển phù hợp. | Client kết nối Nginx qua **IP, cổng, giao thức** nào? |
| **Khối `server { ... }`** (*server block*, trong ngữ cảnh HTTP) | Đơn vị cấu hình Nginx xác định các điều kiện nhận request và cách xử lý chúng. | Request được xử lý theo **bộ quy tắc** nào? |
| **Virtual host** (*virtual server*, website logic) | Website hoặc nhóm tên miền được phân biệt và phục vụ trên cùng hạ tầng. | Người dùng đang truy cập **website** nào? |

**Quan hệ cốt lõi:** nhiều HTTP server block có thể cùng khai báo một cặp địa chỉ/cổng lắng nghe; Nginx chọn server block phù hợp sau khi biết request đến địa chỉ/cổng nào và tên host mà client yêu cầu. Một website logic có thể cần nhiều server block, ví dụ một block chuyển hướng HTTP và một block phục vụ HTTPS.

Bài thuộc chương **Virtual host** của mô-đun **NETWORK_PROXY_NGINX**. Kiến thức này là nền tảng để cấu hình Nginx làm web server và reverse proxy, định tuyến `location` tới `upstream`, cân bằng tải backend, thiết lập TLS/HTTPS, cache, WebSocket, gRPC, giới hạn truy cập và logging.

## 2. Từ địa chỉ mạng đến virtual host

Nhìn request theo từng lớp:

~~~mermaid
flowchart TB
    C["Client\napp.example.test"] --> DNS["DNS: phân giải tên thành IP"]
    DNS --> TCP["Kết nối đến Nginx\n203.0.113.10:443 (TCP)"]
    TCP --> S["Listening socket\nNginx chấp nhận kết nối"]
    S --> H{"Xác định virtual server\nSNI / tên host HTTP"}
    H -->|"app.example.test"| A["server block: app"]
    H -->|"docs.example.test"| D["server block: docs"]
    H -->|"Không có tên phù hợp"| F["default server của địa chỉ:cổng"]
    A --> LA["location /api/\nproxy_pass đến backend"]
    D --> LD["location /\nphục vụ tệp tĩnh"]
~~~

Sơ đồ mô tả **luồng xử lý logic**. Nginx không nhất thiết tạo một socket hệ điều hành riêng cho từng server block. Với các server block HTTP có cùng địa chỉ/cổng, chúng thường sử dụng chung listener; việc chọn virtual server xảy ra ở tầng xử lý HTTP và, với HTTPS, một phần trong quá trình bắt tay TLS.

Một request đi qua các bước chính:

1. **DNS** (nếu được dùng) giúp client tìm IP đích. DNS không trực tiếp chỉ định server block của Nginx.
2. Client tạo kết nối đến **địa chỉ IP và cổng** Nginx đang lắng nghe. Với HTTP/1.1/HTTP/2 thông thường, chặng này sử dụng TCP; HTTPS còn có TLS.
3. Nginx xác định tập virtual server ứng viên theo **địa chỉ/cổng nhận kết nối**.
4. Nginx dùng thông tin tên host ở các giai đoạn thích hợp, chẳng hạn **TLS SNI** hoặc HTTP `Host`/`:authority`, để xác định cấu hình virtual server.
5. Sau khi server block HTTP được chọn, Nginx đối chiếu **`location`** và thực hiện xử lý: trả tệp, chuyển hướng, proxy hoặc trả lỗi.

Vì vậy, **đường dẫn `/api/users` không phải căn cứ đầu tiên để chọn virtual host**. Nginx phải biết request thuộc server block nào rồi mới áp dụng các `location` của block đó.

## 3. Socket lắng nghe: địa chỉ, cổng và giao thức

### 3.1. Phân biệt listener với kết nối đã chấp nhận

Trong mạng TCP, server tạo một **listening socket** để chờ các kết nối mới. Khi client kết nối, hệ điều hành/Nginx quản lý **kết nối đã được chấp nhận** riêng với listener. Có thể hình dung:

~~~text
Listening endpoint: 203.0.113.10:443/TCP
       |
       +-- 198.51.100.25:53001 -> 203.0.113.10:443
       +-- 198.51.100.26:53002 -> 203.0.113.10:443
       +-- 198.51.100.27:53003 -> 203.0.113.10:443
~~~

Các IP trên là địa chỉ minh họa. Cả ba client cùng kết nối đến **một endpoint phía server**, nhưng mỗi kết nối TCP có tổ hợp địa chỉ/cổng hai đầu riêng. Nginx có thể xử lý những kết nối này bằng các worker khác nhau, còn cấu hình virtual host được lựa chọn cho request ở bên trong từng kết nối.

**Không nhầm** cổng Nginx nhận từ client với cổng backend. Ví dụ Nginx nghe `:443` rồi `proxy_pass http://127.0.0.1:3000;` thì `3000` là đích **upstream** mà Nginx kết nối tới, không phải cổng công khai của virtual host.

### 3.2. Chỉ thị `listen`

Trong HTTP server block, `listen` khai báo cách Nginx tiếp nhận kết nối:

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    # ...
}
~~~

Đây là cách phổ biến để nghe HTTP trên cổng 80 ở phía IPv4 theo thiết lập chuẩn. Một số biến thể:

| Chỉ thị | Ý nghĩa thực tế |
| --- | --- |
| `listen 80;` | Lắng nghe cổng 80, thường trên địa chỉ IPv4 wildcard khi không nêu IP cụ thể. |
| `listen 0.0.0.0:80;` | Lắng nghe cổng 80 trên mọi địa chỉ IPv4 cục bộ thích hợp. |
| `listen 127.0.0.1:8080;` | Giới hạn listener ở IPv4 loopback của máy/container hiện tại. |
| `listen 192.0.2.10:80;` | Nhắm đến địa chỉ IPv4 cụ thể (máy phải có địa chỉ đó và cấu hình mạng phù hợp). |
| `listen [::]:80;` | Khai báo listener trên địa chỉ IPv6 wildcard. |
| `listen 443 ssl;` | Nhận kết nối HTTPS/TLS qua TCP ở cổng 443 theo cấu hình TLS của HTTP server. |

`0.0.0.0` là địa chỉ **wildcard cho phía local** khi bind socket; không phải địa chỉ để client từ Internet truy cập. `127.0.0.1` chỉ cho kết nối loopback trong namespace mạng tương ứng. Nếu Nginx chạy trong container, `127.0.0.1` là loopback của **container Nginx**, không phải mặc nhiên của host hay container backend.

Khai báo `listen [::]:80;` dành cho IPv6. Tùy tùy chọn `ipv6only` và môi trường, listener IPv6 có thể chỉ nhận IPv6 hoặc có quan hệ khác với IPv4; để hỗ trợ hai họ địa chỉ một cách rõ ràng, cấu hình và kiểm tra **cả IPv4 lẫn IPv6** theo nền tảng thực tế.

### 3.3. Một `listen` có tương ứng một socket vật lý không?

**Không nên suy ra số socket hệ điều hành từ số dòng `listen`.** Nginx tối ưu cách bind listener: nhiều server block cùng cặp địa chỉ/cổng thường được nhóm lại, và cấu hình wildcard hoặc địa chỉ cụ thể có thể ảnh hưởng số socket thực tế. Các tùy chọn như `bind` hoặc `reuseport` cũng tác động cách tạo socket.

Ví dụ `reuseport` có thể khiến Nginx tạo các listening socket riêng cho từng worker trên cùng địa chỉ/cổng, dựa trên cơ chế của hệ điều hành. Dù số socket hệ điều hành khác đi, ý nghĩa chọn **virtual host theo địa chỉ/cổng và tên host** vẫn giữ nguyên. Đây là chi tiết nâng cao, không phải lý do tạo thêm nhiều server block.

Để quan sát socket đang nghe:

~~~bash
sudo ss -ltnp
~~~

Các cờ `-l`, `-t`, `-n`, `-p` tương ứng hiển thị listener TCP, địa chỉ dạng số và tiến trình. Đối với HTTP/3/QUIC (khi Nginx và cấu hình hỗ trợ), QUIC sử dụng **UDP** nên phải kiểm tra thêm listener UDP:

~~~bash
sudo ss -lunp
~~~

Có listener trên máy chưa bảo đảm kết nối từ ngoài được phép: firewall, container port mapping, security group và load balancer vẫn ảnh hưởng đường đi của client.

## 4. Server block: nơi khai báo virtual server HTTP

Một **HTTP server block** được đặt trong ngữ cảnh `http`:

~~~nginx
http {
    server {
        listen 80;
        server_name app.example.test;

        location / {
            return 200 "Hello from app\n";
        }
    }
}
~~~

Đây là **cấu trúc minh họa của tệp cấu hình chính**. Khi đặt nội dung trong tệp đã được `include` bên trong `http { ... }`, chỉ viết `server { ... }`; không lồng thêm khối `http` lần nữa.

Trong một server block:

- `listen` xác định địa chỉ/cổng mà block có thể xử lý.
- `server_name` khai báo tên host HTTP mà block khớp.
- `location` xác định cách xử lý URI bên trong server block đã chọn.
- `root`, `try_files`, `proxy_pass`, các chính sách TLS, header và access log có thể được cấu hình tại ngữ cảnh tương ứng.

Có thể có nhiều server block cùng `listen 80;`:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        return 200 "application\n";
    }
}

server {
    listen 80;
    server_name docs.example.test;

    location / {
        return 200 "documentation\n";
    }
}
~~~

Hai block cùng nhắm tới một **endpoint lắng nghe**, nhưng được phân biệt bằng tên host của request. Đổi URL từ `http://app.example.test/` thành `http://docs.example.test/` có thể khiến cùng một IP/cổng trả nội dung khác nhau mà không cần thay đổi backend hay tạo cổng riêng cho mỗi website.

Một số cách dùng từ “server” cần phân biệt:

| Từ trong Nginx | Vai trò |
| --- | --- |
| `server { ... }` nằm trong `http` | HTTP virtual server / server block. |
| `server_name` | Tên host dùng để so khớp request với HTTP server block. |
| `server 127.0.0.1:3000;` nằm trong `upstream` | Khai báo **backend** của nhóm upstream. |
| Máy chủ Nginx | Máy vật lý, máy ảo hoặc container chạy tiến trình Nginx. |

Một upstream có nhiều backend không có nghĩa Nginx tự có thêm virtual host. Ngược lại, hai virtual host có thể dùng chung một backend.

## 5. Quy trình chọn server block theo địa chỉ/cổng và hostname

Nginx xử lý yêu cầu HTTP qua hai nhóm điều kiện quan trọng:

**Nhóm 1 — địa chỉ/cổng đích:** kết nối đã được chấp nhận trên tập `listen` nào? Những server block ứng viên là các block phù hợp với địa chỉ/cổng đó.

**Nhóm 2 — tên máy chủ:** request muốn đến hostname nào? Khi HTTP request mang `Host` (HTTP/1.1) hoặc `:authority` (HTTP/2/HTTP/3), Nginx tìm `server_name` khớp trong các server block ứng viên.

Với HTTPS, còn có **TLS SNI** ở giai đoạn bắt tay; chi tiết này được giải thích riêng bên dưới.

### 5.1. `server_name` và các kiểu so khớp

Một ví dụ khai báo tên chính và bí danh:

~~~nginx
server {
    listen 80;
    server_name app.example.test www.app.example.test;
    # ...
}
~~~

Cả hai hostname có thể vào cùng server block. Nginx hỗ trợ tên chính xác, tên wildcard và biểu thức chính quy theo cú pháp `server_name`:

~~~nginx
# Tên chính xác:
server_name api.example.test;

# Wildcard theo một phía tên:
server_name *.example.test;

# Biểu thức chính quy:
server_name ~^user[0-9]+\.example\.test$;
~~~

Đây là **các dòng ví dụ độc lập**, không phải ba dòng `server_name` cần ghép lại cho cùng một server block. Khi có nhiều tên cùng khớp trong tập virtual server ứng viên, Nginx ưu tiên theo thứ tự đã định: **tên chính xác**, **wildcard dài nhất bắt đầu bằng `*`**, **wildcard dài nhất kết thúc bằng `*`**, rồi **biểu thức chính quy khớp đầu tiên theo thứ tự cấu hình**.

Vì thế không nên dùng wildcard rộng nếu có thể dùng tên chính xác; đồng thời cần kiểm tra khi các site khác nhau có quy tắc tên chồng lấn.

### 5.2. Chọn server block rồi mới xét `location`

Giả sử hai server block đều có:

~~~nginx
location /api/ {
    # ...
}
~~~

Một request `GET /api/users` với `Host: app.example.test` được xử lý theo `location` **của server block `app.example.test`**, không tự động chạy qua `location` của `docs.example.test`. `server_name` chủ yếu phân biệt website; `location` phân biệt những đường dẫn và kiểu xử lý **bên trong** website đó.

Trình tự thường dùng khi chẩn đoán:

1. Kiểm tra request đến đúng IP và cổng chưa.
2. Xác định virtual server mặc định/ứng viên của địa chỉ/cổng.
3. Kiểm tra hostname trong request và tên khai báo bằng `server_name`.
4. Xác định `location` nào thực sự được chọn.
5. Kiểm tra `root`, `proxy_pass`, `grpc_pass` hoặc cách tạo response.

Làm ngược thứ tự dễ khiến bạn sửa `location` của một virtual host mà request thực tế **chưa từng đi vào**.

## 6. Default server: nơi request đi vào khi không khớp tên

Trong mỗi nhóm lắng nghe theo **địa chỉ/cổng**, Nginx có một HTTP virtual server mặc định (*default server*). Có thể khai báo tường minh:

~~~nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;

    return 404 "Unknown host\n";
}
~~~

Nếu client gửi hostname không khớp các `server_name` của các server block ứng viên, Nginx dùng default server tương ứng. Default server **gắn với `listen`**, không phải thuộc tính chung của mọi tên miền trên máy.

Có hai điểm quan trọng:

- `default_server` là **tham số của `listen`**. Không khai báo `default_server` ở `server_name`.
- `server_name _;` chỉ là một **tên bất thường thường được dùng làm placeholder**. Dấu `_` **không phải wildcard đặc biệt** và tự nó không khiến block trở thành default server.

Nếu không khai báo `default_server` tường minh, Nginx chọn default server theo quy tắc dành cho tập `listen`, thường là server block đầu tiên được nạp cho địa chỉ/cổng đó. Đừng dựa vào thứ tự tệp để thiết kế chính sách bảo mật; khai báo default server rõ ràng khi cần.

### Default server là theo IP và cổng, không chỉ theo hostname

Ví dụ:

~~~nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;
    return 404;
}

server {
    listen 127.0.0.1:8081 default_server;
    server_name _;
    return 403;
}
~~~

Cùng một request với hostname lạ có thể nhận **404** trên cổng 8080 và **403** trên cổng 8081. Đây là hai tập listener khác nhau, có default server khác nhau.

Với cấu hình có cả IPv4 và IPv6, các nhóm `listen` tương ứng cũng cần được kiểm tra riêng. Trên cùng một địa chỉ/cổng, khai báo **hai** server block đều `default_server` có thể khiến `nginx -t` báo lỗi trùng default server.

### Request không có `Host`

HTTP/1.1 yêu cầu header `Host`; request thiếu hoặc không hợp lệ có thể bị Nginx từ chối. Một số định dạng request khác có thể không cung cấp hostname như dự kiến. Khả năng chọn một server block bằng tên rỗng (ví dụ `server_name "";`) thuộc trường hợp cấu hình đặc biệt và phụ thuộc vào cách request được xử lý.

Không dùng một request thiếu `Host` để kết luận quy tắc chọn server của một browser bình thường. Hãy kiểm tra bằng request có tên host rõ ràng.

## 7. Virtual host và server block không nhất thiết là quan hệ một-một

Trong tài liệu thực hành, người ta thường gọi một khối `server` là “một virtual host”. Cách nói đó tiện dụng, nhưng về mô hình, **virtual host là website/dịch vụ logic**, còn **server block là một đơn vị cấu hình**.

### Một server block phục vụ nhiều hostname

~~~nginx
server {
    listen 80;
    server_name docs.example.test www.docs.example.test;
    return 200 "Same documentation site\n";
}
~~~

Hai hostname là các bí danh trong cùng cấu hình. Một server block đủ xử lý cả hai.

### Một website logic dùng nhiều server block

Website `app.example.test` thường cần một block HTTP để chuyển hướng và một block HTTPS để xử lý nội dung:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    return 301 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app.example.test.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.test.key;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Hai server block có thể cùng đại diện cho **một** website logic, nhưng phục vụ các endpoint và giai đoạn giao thức khác nhau. Đây là cấu hình **minh họa**: tệp chứng chỉ và khóa phải tồn tại, backend phải chạy, đường dẫn có thể khác tùy hệ thống; cần thêm chính sách TLS phù hợp khi triển khai công khai.

### Một socket lắng nghe phục vụ nhiều website

Một IP/cổng phía client có thể phục vụ nhiều tên miền nhờ **name-based virtual hosting**. Điều đó không đòi hỏi mỗi tên miền có một IP hoặc một socket listener riêng. Tuy nhiên, nếu cần tách dịch vụ theo IP hoặc cổng, bạn cũng có thể dùng **IP-based** hoặc **port-based** virtual hosting thông qua các dòng `listen` khác nhau.

~~~mermaid
flowchart LR
    S["127.0.0.1:8080\nMột endpoint"] --> A["server app.example.test"]
    S --> B["server docs.example.test"]
    S --> D["default server"]
    T["127.0.0.1:8081\nEndpoint khác"] --> E["server admin.example.test"]
~~~

Trong thực tế, sơ đồ là quan hệ logic giữa listener và các server block ứng viên; số socket hệ điều hành có thể thay đổi theo cách Nginx bind listener.

## 8. HTTPS: SNI và HTTP Host đóng vai trò ở hai thời điểm

Với HTTPS, cần phân biệt **chọn chứng chỉ trong bắt tay TLS** và **định tuyến HTTP request sau khi giải mã TLS**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx :443
    participant B as Backend
    C->>N: TCP connect
    C->>N: TLS ClientHello (SNI: app.example.test)
    N-->>C: Chứng chỉ TLS phù hợp nếu có
    C->>N: HTTP request đã mã hóa (Host / :authority)
    Note over N: Chọn xử lý HTTP theo virtual server
    N->>B: Proxy request nếu location yêu cầu
    B-->>N: HTTP response
    N-->>C: HTTPS response
~~~

**TLS SNI (Server Name Indication)** là tên mà client thường gửi trong ClientHello để máy chủ có thể chọn chứng chỉ phù hợp khi nhiều HTTPS website dùng cùng IP/cổng. Đây là thông tin ở giai đoạn **trước khi Nginx đọc nội dung HTTP request**.

**HTTP `Host` hoặc `:authority`** là thông tin về tên máy chủ được yêu cầu ở tầng HTTP. Hai giá trị này thường giống nhau, nhưng về kỹ thuật có thể không nhất quán. Nginx có thể dùng thông tin tên ở nhiều giai đoạn; một số chỉ thị SSL được quyết định trước khi biết HTTP Host, và server có thể từ chối kết hợp tên không hợp lệ hoặc gây ra lỗi như chứng chỉ không khớp.

Bởi vậy, khi kiểm tra một virtual host HTTPS, **chỉ sửa header `Host` trong request đến địa chỉ IP không đảm bảo kiểm tra đúng SNI và chứng chỉ**.

### Thử nghiệm đúng hostname và SNI

Khi Nginx chạy ở `127.0.0.1:443` và có chứng chỉ phù hợp:

~~~bash
curl -i --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
~~~

`--resolve` cho phép chỉ định IP đích cho một hostname/cổng khi thử nghiệm, nhưng URL vẫn dùng `app.example.test`. Nhờ vậy, client có thể gửi tên máy chủ thích hợp trong TLS SNI và HTTP Host.

Nếu đang dùng CA riêng trong môi trường thử nghiệm, có thể yêu cầu curl tin cậy CA đó:

~~~bash
curl -i --cacert /path/to/test-ca.pem \
  --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
~~~

Không sử dụng tùy chọn bỏ kiểm tra chứng chỉ làm bằng chứng cho thấy cấu hình TLS đã đúng.

Có thể quan sát bước bắt tay độc lập với HTTP bằng:

~~~bash
openssl s_client -connect 127.0.0.1:443 \
  -servername app.example.test
~~~

Để đánh giá tính hợp lệ chứng chỉ, cần kiểm tra hostname, chuỗi CA và kết quả xác minh phù hợp, không chỉ nhìn thấy kết nối TLS đã được thiết lập.

### Cùng hostname nhưng hai cổng vẫn có thể khác website

`https://app.example.test:443` và `http://app.example.test:80` đi qua hai tập `listen` khác nhau. Một block ở cổng 80 có thể redirect, còn block ở 443 proxy đến backend. **`server_name` giống nhau không khiến hai block có cùng cấu hình hay chia sẻ cùng cổng.**

Nếu triển khai HTTP/3/QUIC, còn cần lưu ý QUIC sử dụng UDP và yêu cầu listener/cấu hình phù hợp với bản Nginx hỗ trợ HTTP/3. Không suy luận Nginx đã nhận QUIC chỉ vì cổng TCP 443 đang mở.

## 9. Phân biệt cổng vào Nginx với upstream và location

Một reverse proxy có thể nhận request từ client ở một địa chỉ/cổng, rồi gửi request mới đến backend ở một địa chỉ/cổng khác:

~~~mermaid
flowchart LR
    C["Client\napp.example.test:443"] -->|"HTTPS"| N["Nginx\nlisten 443 ssl"]
    N -->|"location /api/"| U["Upstream API\n127.0.0.1:3000"]
    N -->|"location /assets/"| F["Tệp tĩnh hoặc cache"]
~~~

Ví dụ HTTP đơn giản để quan sát sự tách biệt này:

~~~nginx
upstream api_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}

server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_pass http://api_backend;
    }

    location /health-nginx {
        default_type text/plain;
        return 200 "Nginx alive\n";
    }
}
~~~

Ví dụ giả định được đặt trong `http`, có hai backend HTTP ở cổng 3000/3001 và Nginx thực sự nghe cổng 8080. Cần hiểu bốn tầng:

1. `listen 8080;` quy định phía **client ↔ Nginx**.
2. `server_name app.example.test;` chọn website logic trong nhóm server block phù hợp.
3. `location /api/` chọn cách xử lý request có URI phù hợp.
4. `proxy_pass http://api_backend;` chọn đích kết nối **Nginx ↔ backend**; `upstream` khai báo các backend trong nhóm.

**Hai backend không phải hai virtual host.** Backend không cần có hostname public của site, và client không cần biết backend lắng nghe cổng nào.

Khi bật các tính năng nâng cao, quy tắc chọn virtual host vẫn tương tự:

| Tính năng | Liên hệ với server block và listener |
| --- | --- |
| **Cân bằng tải** | Thường cấu hình nhóm `upstream` trong `http`, rồi tham chiếu từ `location` bằng `proxy_pass`. |
| **Cache** | Cấu hình vùng cache trong `http` và áp dụng chính sách theo `server`/`location`; không tạo virtual host mới. |
| **WebSocket** | Đi vào virtual host HTTP/HTTPS, sau đó `location` proxy kết nối nâng cấp giao thức theo cấu hình đúng. |
| **gRPC** | Đi vào listener hỗ trợ HTTP/2/TLS hoặc giao thức thích hợp, rồi `grpc_pass` tới backend gRPC. |
| **Giới hạn lưu lượng** | Có thể định nghĩa zone tại `http` và áp dụng `limit_req` ở server/location thích hợp. |
| **Logging** | Có thể ghi tên virtual server đã chọn, host client yêu cầu và upstream để chẩn đoán định tuyến. |

Khi cần các header chuyển tiếp như `X-Forwarded-For`, không được tin các giá trị do client tùy ý khai báo làm danh tính bảo mật nếu chưa xác định chuỗi proxy đáng tin cậy.

## 10. Thực hành: ba server block, một địa chỉ và cổng

Mục tiêu: quan sát trực tiếp một listener phục vụ **hai hostname** và **một default server**. Bài thực hành không cần backend để loại bỏ yếu tố phụ thuộc ứng dụng.

### 10.1. Chuẩn bị môi trường

Giả sử bạn đã cài Nginx trên Linux và có quyền sửa cấu hình của môi trường lab. Đặt **ba khối `server` dưới đây bên trong ngữ cảnh `http`**; ví dụ có thể đặt trong một tệp được `include` bởi `http`, như `conf.d/vhost-lab.conf` nếu bản cài có dòng `include /etc/nginx/conf.d/*.conf;`.

**Không chèn thêm khối `http { ... }`** khi tệp đích đã được include bên trong `http`. Nếu cổng 8080 đã có server block khác, cần chọn cổng riêng phù hợp và cập nhật lệnh thử nghiệm cho đồng nhất.

~~~nginx
# Nhận request không khớp hostname ở listener 127.0.0.1:8080.
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;

    default_type text/plain;
    return 404 "No matching virtual host\n";
}

# Virtual host ứng dụng.
server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    location / {
        default_type text/plain;
        return 200 "VHOST=app\n";
    }
}

# Virtual host tài liệu.
server {
    listen 127.0.0.1:8080;
    server_name docs.example.test;

    location / {
        default_type text/plain;
        return 200 "VHOST=docs\n";
    }
}
~~~

**Điểm quan sát:** cả ba block đều `listen 127.0.0.1:8080;`. Nginx không cần ba cổng cho ba website. Chỉ block mặc định thêm `default_server` vào `listen`.

### 10.2. Kiểm tra và áp dụng

Với service Nginx được systemd quản lý:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Chỉ reload **khi `nginx -t` thành công**. Trong container hoặc môi trường không có systemd, dùng cơ chế quản lý Nginx của môi trường đó. Không reload một production instance chưa kiểm tra xem cấu hình thử nghiệm có xung đột với các site đang chạy hay không.

Kiểm tra listener trên Linux:

~~~bash
sudo ss -ltnp
~~~

Trong kết quả, tìm `127.0.0.1:8080`. Nếu không thấy, hãy kiểm tra service, cấu hình và thông báo trong error log.

### 10.3. Gửi ba request đến cùng IP:cổng

~~~bash
# Host 1: ứng dụng.
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/

# Host 2: tài liệu.
curl -i -H 'Host: docs.example.test' \
  http://127.0.0.1:8080/

# Không khớp: đi đến default server.
curl -i -H 'Host: unknown.example.test' \
  http://127.0.0.1:8080/
~~~

Kết quả mong đợi:

| Request Host | HTTP status | Body ví dụ | Server block xử lý |
| --- | --- | --- | --- |
| `app.example.test` | `200` | `VHOST=app` | Block ứng dụng |
| `docs.example.test` | `200` | `VHOST=docs` | Block tài liệu |
| `unknown.example.test` | `404` | `No matching virtual host` | Default server |

**Tất cả request đều đến `127.0.0.1:8080`.** Sự khác biệt trong kết quả xuất phát từ tên Host và lựa chọn server block.

Có thể thử tương đương bằng `--resolve` để URL sử dụng hostname:

~~~bash
curl -i --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/

curl -i --resolve docs.example.test:8080:127.0.0.1 \
  http://docs.example.test:8080/
~~~

`--resolve` không sửa DNS của hệ điều hành; nó yêu cầu curl dùng ánh xạ tên/địa chỉ/cổng được chỉ định cho lần thử.

### 10.4. Thử thay đổi cổng hoặc địa chỉ

Trong môi trường lab riêng, thử đổi `listen 127.0.0.1:8080;` của **một** server block thành `listen 127.0.0.1:8081;`, kiểm tra cấu hình rồi reload. Lúc này server block được chuyển cổng không còn là ứng viên của các request đến `:8080`. Request mang đúng hostname nhưng gửi đến **cổng sai** vẫn có thể đi vào default server hoặc một server block khác của cổng đó.

Đây là cách chứng minh rằng **hostname đúng là chưa đủ**: địa chỉ và cổng phải phù hợp trước.

Nếu đổi `127.0.0.1` thành địa chỉ IP của máy, cần kiểm tra địa chỉ có tồn tại, quyền bind, firewall và interface. Không mở listener của lab ra Internet khi chưa có chính sách truy cập phù hợp.

## 11. Log: chứng minh request đã vào server block nào

Khi một website trả nội dung sai, việc thấy process Nginx `active` chưa cho biết request đã đi vào đâu. Các biến log giúp quan sát cả phía listener lẫn virtual server:

| Biến | Thông tin cung cấp |
| --- | --- |
| `$server_addr` | Địa chỉ local nhận kết nối theo ngữ cảnh xử lý. |
| `$server_port` | Cổng local Nginx nhận request. |
| `$server_name` | Tên server chính của virtual server được chọn. |
| `$host` | Host mà Nginx suy ra từ request (có thứ tự ưu tiên và fallback theo biến), không nhất thiết nguyên văn từ header. |
| `$http_host` | Giá trị header HTTP `Host` nếu được gửi. |
| `$ssl_server_name` | Tên SNI nhận trong bắt tay TLS (có thể rỗng nếu không áp dụng). |
| `$request_uri` | URI gốc client yêu cầu, gồm query string nếu có. |
| `$upstream_addr` | Backend đã được liên hệ, nếu request được chuyển tới upstream. |
| `$status` | Mã HTTP Nginx trả cho client. |

Ví dụ khai báo trong ngữ cảnh `http`:

~~~nginx
log_format vhost_debug
    'local=$server_addr:$server_port '
    'host=$host http_host=$http_host '
    'sni=$ssl_server_name chosen=$server_name '
    'uri=$request_uri status=$status upstream=$upstream_addr';

access_log /var/log/nginx/vhost-debug.log vhost_debug;
~~~

Nếu có `access_log` khác ở cấp `server` hoặc `location`, hãy kiểm tra tính kế thừa/cách ghi log để biết request thực sự được ghi ở đâu. Tệp log cần thư mục tồn tại và quyền ghi phù hợp.

Một dòng log minh họa cho HTTP request tới `app.example.test`:

~~~text
local=127.0.0.1:8080 host=app.example.test http_host=app.example.test sni=- chosen=app.example.test uri=/ status=200 upstream=-
~~~

`sni=-` phù hợp với kết nối HTTP không dùng TLS trong ví dụ; `upstream=-` vì response được trả trực tiếp bằng `return`, không đi qua backend. Khi định tuyến reverse proxy, `$upstream_addr` có thể giúp xác nhận backend nào đã được chọn.

Phân biệt:

- **`$http_host`**: giá trị client gửi trong header Host (có thể gồm cổng).
- **`$host`**: tên được Nginx chuẩn hóa/suy ra theo quy tắc của biến, có thể fallback.
- **`$server_name`**: tên chính trong cấu hình virtual server đã chọn.
- **`$ssl_server_name`**: thông tin TLS SNI; không phải bản sao đảm bảo của Host.

So sánh những giá trị này có thể phát hiện request được gửi đến đúng socket nhưng **sai hostname**, hoặc TLS SNI khác HTTP Host.

## 12. Các lỗi thường gặp và cách suy luận

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Truy cập hostname mới nhưng thấy trang mặc định | Tên không khớp `server_name` trong tập `listen`; request tới sai IP/cổng; block mới chưa nạp | Kiểm tra DNS/đích kết nối, `listen`, `server_name`, `nginx -T` và Host của request. |
| Hai tên miền luôn hiện cùng website | Cả hai đang vào default server hoặc cùng block có nhiều `server_name` | Xem log `$server_name`, tên thật trong request và nội dung từng block. |
| `curl` vào `127.0.0.1:8080` hoạt động nhưng máy khác không kết nối được | Listener chỉ bind loopback; hoặc firewall/network chặn | Kiểm tra `ss -ltnp`, địa chỉ `listen`, port mapping và firewall. |
| Cấu hình báo `duplicate default server` | Nhiều block cùng đánh dấu mặc định cho một nhóm địa chỉ/cổng | Chỉ giữ một `default_server` thích hợp cho từng nhóm. |
| Cảnh báo `conflicting server name ... ignored` | Tên virtual server xung đột trên cùng nhóm `listen` | Kiểm tra tệp được include và định nghĩa `server_name` trùng nhau. |
| Truy cập HTTPS nhận chứng chỉ của site khác | TLS SNI hoặc cấu hình certificate/default server không phù hợp | Thử bằng `curl --resolve`, kiểm tra SNI, certificate và `listen 443 ssl`. |
| `nginx -t` thành công nhưng gặp `502 Bad Gateway` | Server block đã nhận request nhưng upstream lỗi hoặc không kết nối được | Xem `proxy_pass`, trạng thái backend, error log, `$upstream_addr`. |
| Tên miền hoạt động trên HTTP nhưng không hoạt động trên HTTPS | Có block cổng 80 nhưng thiếu/misconfig block cổng 443 hoặc TLS | Kiểm tra listener TCP 443, chứng chỉ, SNI và firewall. |
| IPv4 hoạt động, IPv6 thất bại | Thiếu listener IPv6, DNS AAAA sai hoặc firewall IPv6 | Kiểm tra `listen [::]:...`, `ss`, AAAA và đường mạng IPv6. |
| Đúng Host nhưng request sai `location` | Quy tắc so khớp location hoặc biến đổi URI có vấn đề | Trước hết xác minh server block rồi xem `location` và URI thực tế. |
| Request bị chặn bởi Nginx dù backend khỏe | Default server, chính sách access control/rate limit hoặc location trả lỗi | Kiểm tra status và log trong block được chọn; đối chiếu `allow`, `deny`, `limit_req`. |
| Mọi thứ đúng trong file nhưng chưa thấy thay đổi | Sửa file chưa được include hoặc chưa reload đúng instance Nginx | Dùng `nginx -T`, `nginx -t`, unit/process và log reload. |

### Hai lỗi tư duy quan trọng

**Lỗi 1 — “Đã khai báo `server_name` thì cổng nào cũng nhận.”** Một server block chỉ là ứng viên trên các địa chỉ/cổng mà `listen` của nó bao phủ. Nếu block có `listen 8080;`, request đến `:443` được xử lý theo tập server block của `:443`, không tự nhảy sang block cổng 8080 chỉ vì hostname giống nhau.

**Lỗi 2 — “Mỗi virtual host phải có socket riêng.”** Name-based virtual hosting cho phép nhiều website dùng chung một endpoint. Ngược lại, một site có thể cần nhiều listener, chẳng hạn HTTP cổng 80 và HTTPS cổng 443. Cần tách rõ **socket mạng**, **server block cấu hình** và **website logic**.

## 13. Bài tập suy luận

**Bài 1.** Có ba block cùng `listen 80;`, lần lượt có `server_name a.example.test`, `server_name b.example.test` và một block `default_server`. Client kết nối cùng IP/cổng, lần lượt gửi `Host: a.example.test` và `Host: other.example.test`. Block nào xử lý mỗi request?

**Bài 2.** Website `app.example.test` có một block `listen 80` dùng redirect sang HTTPS, một block `listen 443 ssl` proxy backend. Có bao nhiêu website logic và bao nhiêu server block?

**Bài 3.** Bạn tạo block `listen 127.0.0.1:8080; server_name api.example.test;`. Đồng nghiệp trên máy khác không kết nối được tới IP public:8080, dù bạn curl localhost thành công. Vì sao?

**Bài 4.** Client dùng `https://docs.example.test/` nhưng bạn chỉ cấu hình block `listen 80; server_name docs.example.test;`. Nginx có tự nhận HTTPS trên cổng 443 không?

**Bài 5.** Một request đến `app.example.test` bị trả 502. Trình tự nên kiểm tra thế nào để biết lỗi do virtual host hay do backend?

**Bài 6.** Tại sao cấu hình `server_name _;` chưa đủ để tạo default server, và phải khai báo gì rõ ràng?

**Bài 7.** Trên một IP/cổng HTTPS, SNI của client là `a.example.test` nhưng HTTP Host gửi `b.example.test`. Có thể mặc định chứng chỉ và xử lý HTTP sẽ đều theo `b.example.test` không?

**Bài 8.** Khi Nginx nghe cả IPv4 và IPv6, vì sao việc kiểm tra chỉ `curl http://127.0.0.1:8080` chưa đủ chứng minh client dùng IPv6 cũng truy cập được?

### Đáp án tham khảo

1. Request có `Host: a.example.test` vào block `a.example.test`; hostname khác không khớp đi vào default server của tập `listen` đó.
2. Một website logic và hai HTTP server block, thường phục vụ các giai đoạn HTTP và HTTPS riêng.
3. `127.0.0.1` là loopback; listener đó không bind địa chỉ public. Còn phải xét firewall và port mapping.
4. Không. Phải có listener/cấu hình HTTPS phù hợp trên cổng cần nhận, kèm TLS certificate và các điều kiện triển khai.
5. Xác nhận địa chỉ/cổng, `Host`/SNI, `server_name`, `location`; sau đó xem `proxy_pass`, `$upstream_addr`, kết nối/backend và error log.
6. `_` chỉ là tên thường dùng làm placeholder. Dùng `listen ... default_server;` để đánh dấu mặc định cho nhóm địa chỉ/cổng mong muốn.
7. Không. SNI được dùng trong bắt tay TLS trước khi HTTP Host được đọc; sự không nhất quán có thể gây sai chứng chỉ hoặc bị xử lý/từ chối theo cấu hình.
8. Vì IPv4 và IPv6 dùng các listener, địa chỉ mạng và chính sách firewall có thể khác nhau; cần thử địa chỉ IPv6 và xác nhận listener tương ứng.

Khi triển khai một virtual host, hãy tự hỏi theo thứ tự: **Client kết nối đến IP/cổng/giao thức nào? Nginx chọn server block nào? Nginx chọn `location` nào? Request có đi tiếp đến backend hay được Nginx trả trực tiếp?** Bốn câu hỏi này giúp tách rõ nguyên nhân ở tầng kết nối, TLS/hostname, định tuyến HTTP và upstream — nền tảng để vận hành Nginx làm web server và reverse proxy một cách có thể kiểm chứng.
