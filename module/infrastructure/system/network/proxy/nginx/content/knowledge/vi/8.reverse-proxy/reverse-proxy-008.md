# Proxy đến địa chỉ IP, tên DNS và Unix domain socket

## 1. Ba cách Nginx kết nối với backend

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành như một **web server và reverse proxy**: nhận HTTP/HTTPS từ client, chọn virtual host và location, chuyển tiếp đến upstream, cân bằng tải, ghi log và xử lý lỗi. Nginx có thể chuyển tiếp đến backend qua **địa chỉ IP**, **tên DNS** hoặc **Unix domain socket**. Việc lựa chọn ảnh hưởng đến khả năng triển khai, cập nhật địa chỉ backend, quyền truy cập, xử lý TLS và chẩn đoán lỗi.

Giả sử client gửi:

~~~http
GET /api/orders/42?lang=vi HTTP/1.1
Host: shop.example.test
~~~

Nginx có thể kết nối tới cùng một ứng dụng bằng một trong ba cách:

~~~text
1. IP/TCP:             127.0.0.1:3000
2. DNS/TCP:            api.internal.example:3000
3. Unix domain socket: /run/myapp/api.sock
~~~

Về phía client, điểm truy cập vẫn có thể là **https://shop.example.test/api/orders/42?lang=vi**. Khác biệt nằm ở **cách worker Nginx kết nối với backend**.

~~~mermaid
flowchart LR
    C["Client<br/>HTTPS request"]
    N["Nginx<br/>reverse proxy"]
    I["Backend IP<br/>127.0.0.1:3000"]
    D["Backend DNS<br/>api.internal.example:3000"]
    U["Backend Unix socket<br/>/run/myapp/api.sock"]
    C --> N
    N -->|TCP| I
    N -->|DNS rồi TCP| D
    N -->|AF_UNIX| U
~~~

Sơ đồ thể hiện ba **phương án kết nối**, không có nghĩa mỗi request được gửi đồng thời tới cả ba đích. Nginx chọn upstream dựa trên cấu hình location và các quy tắc của nhóm upstream.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Cấu hình **proxy_pass** đến IP, DNS và Unix domain socket.
- Giải thích sự khác nhau giữa phân giải DNS lúc nạp cấu hình và phân giải động lúc chạy.
- Phân biệt **địa chỉ đích kết nối**, **Host header** và **tên máy dùng để xác minh TLS**.
- Dự đoán đường dẫn URI mà backend nhận khi **proxy_pass** có hoặc không có phần URI.
- Sử dụng **upstream** để nhóm backend và giảm lặp cấu hình.
- Kiểm tra kết nối TCP, DNS, socket cục bộ và xử lý lỗi **502/504** dựa trên log.

## 2. Cấu trúc chung của một reverse proxy

Một Nginx HTTP reverse proxy có thể gồm:

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name shop.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://app_backend;
        }
    }
}
~~~

Ở đây:

1. Nginx nhận request trên cổng **8080** và chọn server theo địa chỉ/cổng lắng nghe và tên host.
2. **location /api/** khớp URI path có tiền tố **/api/**.
3. **proxy_pass** yêu cầu worker mở hoặc tái sử dụng kết nối đến đích thuộc nhóm **app_backend**.
4. Worker gửi HTTP request sang backend rồi chuyển response về client.

Khối **upstream** là cấu hình của một nhóm backend, **không phải tiến trình proxy thứ hai**. Worker Nginx thực hiện kết nối trực tiếp. Tên nhóm **app_backend** là tên logic nội bộ của Nginx, khác tên DNS.

### Những thành phần dễ nhầm

| Thành phần | Ví dụ | Chức năng |
| --- | --- | --- |
| **Client-facing host** | shop.example.test | Tên client truy cập vào Nginx. |
| **Listening socket** | 0.0.0.0:8080 | Địa chỉ/cổng Nginx nhận kết nối từ client. |
| **Backend endpoint** | 127.0.0.1:3000 | Địa chỉ/cổng Nginx kết nối đến ứng dụng. |
| **Tên upstream** | app_backend | Tên nhóm backend trong cấu hình Nginx. |
| **Host header gửi đi** | shop.example.test | Tên host mà ứng dụng backend nhận trong HTTP header; có thể được điều chỉnh. |
| **URI gửi sang backend** | /api/orders/42?lang=vi | Đường dẫn request backend nhận; chịu ảnh hưởng của proxy_pass/rewrite. |

Thay IP bằng DNS hoặc Unix socket không tự thay đổi HTTP Host header hay request URI theo mong muốn của ứng dụng. Cần thiết kế cả ba phần: **đích kết nối, header HTTP và đường dẫn yêu cầu**.

## 3. Proxy trực tiếp đến địa chỉ IP

### 3.1. Cấu hình IPv4

Với backend HTTP đã lắng nghe tại **127.0.0.1:3000**, có thể dùng:

~~~nginx
server {
    listen 8080;
    server_name shop.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

URL trong **proxy_pass** có các phần:

~~~text
http://127.0.0.1:3000
|      |         |
scheme  IP      port
~~~

- **http://** nói rằng Nginx giao tiếp HTTP với backend. Điều này độc lập với việc client kết nối HTTPS vào Nginx.
- **127.0.0.1** là địa chỉ loopback theo **network namespace của chính tiến trình Nginx**.
- **3000** là cổng mà backend phải đang lắng nghe và chấp nhận kết nối.

Không có phần URI sau cổng, Nginx thông thường chuyển URI gốc tới backend nếu URI chưa bị rewrite. Ví dụ **/api/orders/42?lang=vi** sẽ đi qua với prefix **/api/** còn nguyên.

### 3.2. Khi nào IP phù hợp?

Cấu hình IP thường phù hợp khi backend cùng máy, dùng địa chỉ tĩnh hoặc khi kết nối tới một dịch vụ ổn định có IP được quản lý rõ ràng. Ưu điểm là không cần DNS lookup cho đích tĩnh. Đổi lại, mỗi lần backend đổi IP, cấu hình hoặc cơ chế quản lý upstream cần được cập nhật.

**127.0.0.1 trong container cần hiểu đúng:** nếu Nginx ở container A còn backend ở container B, **127.0.0.1** trong Nginx container trỏ về **container A**, thường không phải container B. Khi hai container ở cùng mạng container thích hợp, nên dùng tên dịch vụ hoặc địa chỉ được cung cấp bởi nền tảng.

Cấu hình một IP có thể hoạt động tốt khi thử trên host nhưng thất bại khi chuyển vào Docker/Kubernetes vì thay đổi network namespace. Đừng sửa firewall hoặc đổi cổng tùy ý trước khi xác định Nginx và backend đang chạy ở đâu.

### 3.3. IPv6 và IP không phải loopback

Khi kết nối IPv6 trực tiếp qua URL, địa chỉ IPv6 phải được đặt trong dấu ngoặc vuông để phân biệt với dấu hai chấm chỉ cổng:

~~~nginx
location /api/ {
    proxy_pass http://[::1]:3000;
}
~~~

Ví dụ này chỉ hoạt động nếu backend thực sự lắng nghe trên IPv6 loopback **::1**. Với IP riêng trong mạng nội bộ, thay bằng địa chỉ backend phù hợp và kiểm tra firewall, route, ACL. Địa chỉ IP không chứng minh được backend là dịch vụ đáng tin cậy; kiểm soát mạng và TLS upstream vẫn có thể cần thiết.

## 4. Proxy đến tên DNS

Tên DNS cho phép cấu hình theo **tên dịch vụ** thay vì gắn chặt vào một IP:

~~~nginx
server {
    listen 8080;
    server_name shop.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://api.internal.example:3000;
    }
}
~~~

Giả định **api.internal.example** là tên được cấu hình trong DNS nội bộ của môi trường triển khai. Tên này không tự tồn tại chỉ vì xuất hiện trong nginx.conf.

Luồng xử lý khái niệm:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant D as DNS resolver
    participant B as Backend
    C->>N: GET /api/orders
    Note over N,D: Tên được phân giải theo cơ chế cấu hình
    N->>D: Tra api.internal.example (khi cần tra cứu)
    D-->>N: IP backend
    N->>B: Kết nối TCP đến IP:3000
    B-->>N: HTTP response
    N-->>C: HTTP response
~~~

Sơ đồ DNS là **khái niệm**: với cấu hình hostname tĩnh, Nginx thường phân giải tên khi nạp cấu hình, nên **không có một truy vấn DNS mới cho mỗi request**. Với cấu hình phân giải động, truy vấn và cache DNS diễn ra theo cơ chế resolver và thời hạn hiệu lực.

### 4.1. Tên DNS tĩnh: thường phân giải lúc khởi động hoặc reload

Trong cấu hình truyền thống:

~~~nginx
http {
    upstream api_pool {
        server api.internal.example:3000;
    }

    server {
        listen 8080;
        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
~~~

Tên host của backend tĩnh thường được phân giải khi Nginx đọc/nạp cấu hình. Hệ quả:

- Nếu DNS không phân giải được tại thời điểm Nginx khởi động hoặc kiểm tra cấu hình, có thể gặp lỗi kiểu **host not found in upstream**.
- Nếu địa chỉ DNS đổi trong khi Nginx vẫn chạy, nhóm upstream tĩnh có thể tiếp tục sử dụng IP đã nhận cho đến khi nạp lại cấu hình hoặc áp dụng cơ chế cập nhật DNS riêng.
- Một DNS record có nhiều địa chỉ không đồng nghĩa Nginx sẽ thực hiện health check chủ động như một load balancer chuyên dụng; cần hiểu hành vi cân bằng tải và retry của phiên bản đang dùng.

**Câu hỏi quan trọng:** khi bạn đổi bản ghi DNS, Nginx có tự chuyển sang IP mới không? Đáp án phụ thuộc **cơ chế phân giải** trong cấu hình, không phụ thuộc việc tên có đuôi nội bộ hay công cộng.

### 4.2. Phân giải động khi đích trong proxy_pass chứa biến

Trong trường hợp cần phân giải tên ở runtime, một kỹ thuật là dùng **resolver** cùng biến Nginx:

~~~nginx
http {
    # Thay 10.0.0.53 bằng DNS resolver thực sự truy cập được từ Nginx.
    resolver 10.0.0.53 valid=30s ipv6=off;
    resolver_timeout 5s;

    server {
        listen 8080;
        server_name shop.example.test;

        location /api/ {
            set $backend_address "api.internal.example:3000";
            proxy_set_header Host $host;
            proxy_pass http://$backend_address;
        }
    }
}
~~~

Khi **proxy_pass** cần tra cứu một hostname được tạo qua biến mà không trùng tên upstream group đã định nghĩa, Nginx dùng **resolver** được cấu hình để phân giải. **valid=30s** đặt thời hạn hiệu lực kết quả theo cách Nginx quản lý cache của resolver; nó không có nghĩa mọi request đều chạy DNS lookup. **ipv6=off** ở ví dụ để chỉ dùng IPv4, không phải khuyến nghị tắt IPv6 trong mọi hệ thống.

Các điểm cần lưu ý:

1. **10.0.0.53 chỉ là ví dụ**; dùng DNS server đúng với mạng hiện tại. Với Docker, DNS nội bộ có thể dùng địa chỉ riêng do runtime cung cấp, nhưng không áp dụng địa chỉ Docker cho môi trường khác.
2. Khi dùng **biến trong proxy_pass**, quy tắc xử lý URI có những khác biệt quan trọng nếu bạn thêm phần URI vào chỉ thị. Đừng tự thêm dấu **/** cuối theo thói quen; cần xác minh backend thực sự nhận path nào.
3. Nếu không có resolver phù hợp, log có thể báo lỗi dạng **no resolver defined to resolve ...** và request trả lỗi gateway.
4. Đích DNS động không bảo đảm backend đang khỏe. Khi DNS trả địa chỉ mới, Nginx vẫn phải mở kết nối, xử lý timeout và lỗi HTTP theo cấu hình.
5. Đừng lấy hostname tùy ý từ query/header do client điều khiển rồi ghép thẳng vào proxy_pass: cách đó có thể mở ra rủi ro **server-side request forgery (SSRF)** hoặc chuyển tiếp tới mạng nội bộ ngoài ý muốn.

Một số phiên bản Nginx hỗ trợ **server ... resolve** trong upstream kết hợp shared memory zone và resolver. Phạm vi hỗ trợ khác nhau theo phiên bản/edition; khi muốn thay IP động mà vẫn giữ các đặc tính của upstream group, cần kiểm tra tài liệu phiên bản Nginx đang dùng trước khi áp dụng.

### 4.3. DNS của máy và DNS resolver của Nginx không phải lúc nào cũng là một

Ví dụ **getent hosts api.internal.example** trên Linux có thể kiểm tra cách hệ thống phân giải hostname, trong khi **resolver** cấu hình trực tiếp ở Nginx sẽ gửi DNS query đến máy chủ được chỉ định. Chúng có thể khác nhau về nguồn dữ liệu, cache và đường mạng. Đừng kết luận “DNS chắc chắn hoạt động trong Nginx” chỉ từ việc lệnh DNS trên máy quản trị thành công.

### 4.4. DNS không quyết định HTTP Host header

Giả sử Nginx kết nối đến **api.internal.example:3000** nhưng client yêu cầu **shop.example.test**. Hai tên phục vụ mục đích khác nhau:

- **api.internal.example** giúp tìm địa chỉ kết nối backend.
- **shop.example.test** là host client sử dụng khi gọi Nginx.
- **Host header** Nginx gửi backend phụ thuộc **proxy_set_header Host ...**, không tự bị DNS thay đổi theo hostname bạn muốn.

Nếu ứng dụng backend nhận nhiều virtual host, cần quyết định rõ nó mong đợi Host là tên công khai hay tên nội bộ.

## 5. Proxy đến Unix domain socket

### 5.1. Unix domain socket là gì?

**Unix domain socket (UDS)** là cơ chế giao tiếp giữa các tiến trình trên cùng hệ điều hành (hoặc cùng môi trường có thể truy cập socket), sử dụng một socket cục bộ. Thay vì kết nối TCP đến **127.0.0.1:3000**, Nginx kết nối đến một đường dẫn như **/run/myapp/api.sock**.

Ví dụ ứng dụng backend được cấu hình lắng nghe HTTP trên Unix socket:

~~~text
Backend listen: /run/myapp/api.sock
Nginx connect:  /run/myapp/api.sock
Client URL:     http://shop.example.test:8080/api/orders
~~~

Đường dẫn socket là **điểm kết nối IPC**, không phải thư mục chứa file web hoặc nơi Nginx ghi body HTTP như một file thông thường.

UDS thường phù hợp khi Nginx và ứng dụng cùng host, muốn tránh phải mở thêm cổng TCP, hoặc khi dùng ứng dụng/gateway được triển khai theo mô hình local socket. Tuy nhiên, hai container tách biệt sẽ không tự nhìn thấy socket của nhau; muốn chia sẻ UDS cần thiết kế volume/path và quyền truy cập tương thích.

### 5.2. Khuyến nghị: khai báo Unix socket trong upstream

Cách rõ ràng, dễ quản lý:

~~~nginx
http {
    upstream local_api {
        server unix:/run/myapp/api.sock;
    }

    server {
        listen 8080;
        server_name shop.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://local_api;
        }
    }
}
~~~

Nginx kết nối tới socket **/run/myapp/api.sock** và trao đổi HTTP qua kết nối cục bộ. Phần **http://** trong **proxy_pass** chỉ giao thức HTTP ở tầng ứng dụng; việc dùng tên upstream cho phép địa chỉ backend ở bên dưới là Unix socket.

Từ góc nhìn client, **/api/orders** vẫn là URI HTTP bình thường. Nginx có thể gửi nó đến backend cùng prefix **/api/** nếu proxy_pass không kèm URI thay thế và URI chưa bị sửa. Hãy kiểm tra route mà ứng dụng lắng nghe.

### 5.3. Cú pháp proxy_pass trực tiếp tới Unix socket

Nginx cũng hỗ trợ cú pháp URL Unix socket trực tiếp:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_pass http://unix:/run/myapp/api.sock:/;
}
~~~

Trong cú pháp này:

~~~text
http://unix:/run/myapp/api.sock:/
       |---- socket path ----| URI /
~~~

Dấu **:** trước **/** cuối phân tách đường dẫn Unix socket với phần URI dùng trong proxy_pass. Vì location là **/api/** và proxy_pass có phần URI **/**, request **/api/orders** thường được gửi đến backend thành **/orders**, tương tự cơ chế thay prefix khi proxy_pass dùng backend TCP.

Sự khác nhau giữa hai ví dụ là có chủ ý:

- **proxy_pass http://local_api;**: không có URI thay thế, thường giữ **/api/**.
- **proxy_pass http://unix:/run/myapp/api.sock:/;**: có phần URI **/**, thường bỏ prefix **/api/**.

Với hệ thống cần tách biệt logic kết nối và xử lý đường dẫn, cách định nghĩa **upstream local_api** thường dễ đọc và mở rộng hơn.

### 5.4. Quyền truy cập Unix socket

Unix socket dạng pathname chịu ảnh hưởng của quyền hệ thống tệp và các cơ chế bảo mật của hệ điều hành:

- Tệp socket phải tồn tại khi backend lắng nghe; Nginx không tự tạo socket backend.
- **Worker Nginx** cần đủ quyền kết nối đến socket và quyền đi qua các thư mục cha.
- Backend cần quyền tạo socket ở thư mục tương ứng, và cần dọn socket cũ khi quy trình khởi động yêu cầu.
- SELinux/AppArmor, sandbox của service manager hoặc cơ chế bảo mật container có thể chặn kết nối dù mode file nhìn có vẻ đúng.

Ví dụ kiểm tra trên Linux:

~~~bash
# Quan sát file socket và quyền trên đường dẫn.
ls -l /run/myapp/api.sock
namei -l /run/myapp/api.sock

# Xem các Unix socket đang được lắng nghe.
sudo ss -xlpn

# Xem tiến trình Nginx và tài khoản worker thực tế.
ps -o pid,ppid,user,cmd -C nginx
~~~

Không nên khắc phục lỗi socket bằng cách đặt quyền **777** bừa bãi. Hãy cấp quyền đọc/ghi/truy cập đúng nhóm cần thiết, kiểm tra quyền trên thư mục cha và cơ chế bảo mật của hệ thống.

### 5.5. Thử backend trực tiếp qua Unix socket

Nếu backend thực sự phục vụ HTTP trên socket và phiên bản curl hỗ trợ Unix socket:

~~~bash
curl --unix-socket /run/myapp/api.sock \
  -i http://localhost/health
~~~

Trong lệnh này, **localhost** là phần host của HTTP request; kết nối thực tế đi đến **/run/myapp/api.sock** nhờ tùy chọn **--unix-socket**, không phải TCP tới localhost. Nếu ứng dụng yêu cầu Host cụ thể, hãy đặt header Host phù hợp.

Một số ứng dụng có thể dùng Unix socket cho giao thức khác HTTP; Nginx **proxy_pass http://...** chỉ hoạt động khi giao thức phía sau tương thích HTTP proxy module.

## 6. So sánh IP, DNS và Unix socket

| Tiêu chí | IP/TCP | DNS/TCP | Unix domain socket |
| --- | --- | --- | --- |
| Ví dụ endpoint | 127.0.0.1:3000 | api.internal.example:3000 | /run/myapp/api.sock |
| Phạm vi kết nối | Cùng host hoặc qua mạng IP | Cùng host hoặc qua mạng IP sau phân giải tên | Thông thường cùng host / không gian socket được chia sẻ |
| Phụ thuộc DNS | Không cho IP literal | Có | Không |
| Khi backend đổi địa chỉ | Cần đổi IP cấu hình/đích | Có thể đổi DNS, nhưng cần hiểu thời điểm Nginx cập nhật | Cùng pathname có thể được backend tạo lại |
| Kiểm soát truy cập | Firewall, bind address, mạng và ứng dụng | Như TCP/IP, kèm kiểm soát DNS | Quyền socket, thư mục, sandbox và ứng dụng |
| Dễ quan sát bằng công cụ | **ss -lntp**, curl TCP | DNS lookup, **ss -lntp**, curl | **ss -xlpn**, ls/namei, curl --unix-socket |
| Giới hạn thường gặp | Sai IP/port, firewall, namespace | DNS không phân giải, IP cũ, sai resolver | Socket không tồn tại, permission denied, không được mount |
| Khi nào phù hợp | Backend ổn định hoặc same-host TCP | Backend có thể di chuyển, hệ thống có service discovery | Backend cục bộ cần kết nối IPC qua socket |

Không nên khẳng định Unix socket luôn nhanh hơn TCP loopback trong mọi workload. Hiệu năng phụ thuộc ứng dụng, hệ điều hành, chi phí serialization, số kết nối và môi trường vận hành; đo benchmark mới đủ để kết luận.

**Lựa chọn theo kiến trúc:** với các replica ứng dụng phân tán hoặc container được điều phối, tên dịch vụ DNS thường thuận tiện; với một backend nằm trên cùng máy, IP loopback hoặc Unix socket đều có thể phù hợp. Không có một phương án tối ưu cho mọi hệ thống.

## 7. Đích kết nối khác với URI mà backend nhận

Khi đổi đích proxy từ IP sang DNS/Unix socket, URI vẫn có thể bị thay đổi bởi cú pháp **proxy_pass**. Hãy xét:

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;

        # Không có phần URI ở proxy_pass.
        location /original/ {
            proxy_pass http://api_pool;
        }

        # Có URI "/" ở proxy_pass.
        location /stripped/ {
            proxy_pass http://api_pool/;
        }
    }
}
~~~

| Request từ client | Location | Cấu hình | URI backend thường nhận |
| --- | --- | --- | --- |
| /original/users?id=1 | /original/ | **proxy_pass http://api_pool;** | /original/users?id=1 |
| /stripped/users?id=1 | /stripped/ | **proxy_pass http://api_pool/;** | /users?id=1 |

- Khi **proxy_pass** không có phần URI, Nginx thường gửi URI gốc nếu request chưa bị rewrite.
- Khi **proxy_pass** có phần URI **/** trong location kiểu prefix, Nginx thay phần path chuẩn hóa khớp location bằng URI đó.
- Query string được giữ trong các trường hợp điển hình trên.
- Với **rewrite**, regex location, named location hoặc biến trong proxy_pass, quy tắc URI có ngoại lệ; phải kiểm tra cụ thể.

Cơ chế thay URI có thể áp dụng với **IP**, **DNS** hoặc **Unix socket**: lựa chọn transport backend và cách thay path là hai quyết định tách biệt.

### Ví dụ kết hợp ba đích

~~~nginx
http {
    upstream by_ip {
        server 127.0.0.1:3001;
    }

    upstream by_dns {
        server api.internal.example:3002;
    }

    upstream by_socket {
        server unix:/run/myapp/api.sock;
    }

    server {
        listen 8080;
        server_name proxy.example.test;

        # Cả ba location đều bỏ prefix bên ngoài.
        location /ip/ {
            proxy_pass http://by_ip/;
        }

        location /dns/ {
            proxy_pass http://by_dns/;
        }

        location /socket/ {
            proxy_pass http://by_socket/;
        }
    }
}
~~~

Đối với **GET /ip/health**, **GET /dns/health** hoặc **GET /socket/health**, mỗi backend thường thấy **GET /health**. Kết quả thực tế phụ thuộc backend có lắng nghe không, DNS có phân giải được không và socket có tồn tại với quyền hợp lệ không.

Đây là ví dụ học tập để so sánh transport, **không** phải cấu hình phục vụ production nếu chưa có logging, timeout, TLS/ACL và xử lý backend tương ứng.

## 8. Host header, địa chỉ IP và TLS upstream

### 8.1. Host header không phải địa chỉ socket

Nếu client gọi Nginx bằng **shop.example.test** và Nginx proxy đến **127.0.0.1:3000**, ứng dụng có thể cần biết tên host công khai. Khi đó:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://127.0.0.1:3000;
}
~~~

**$host** thường thể hiện host request theo quy tắc Nginx. Với **proxy_set_header Host $host**, backend nhận Host phía client, không nhất thiết là 127.0.0.1. Trái lại, nếu backend yêu cầu virtual host nội bộ, có thể cần gửi một giá trị Host nội bộ được cho phép, chẳng hạn **api.internal.example**, hoặc sử dụng **$proxy_host** trong ngữ cảnh phù hợp.

Khi không ghi đè Host, Nginx HTTP proxy có giá trị mặc định theo proxy host; do đó đừng đoán backend nhận Host nào chỉ từ URL client gửi. Hãy xem cấu hình thực tế và kiểm tra log/backend.

**Lưu ý bảo mật:** Host từ client có thể bị lợi dụng nếu ứng dụng dùng nó để tạo redirect/link hoặc quyết định quyền; hãy giới hạn những host hợp lệ và thiết lập default server phù hợp.

### 8.2. Client HTTPS không có nghĩa backend HTTPS

Có hai chặng kết nối:

~~~text
Client -- HTTPS/TLS --> Nginx -- HTTP hoặc HTTPS/UDS --> Backend
~~~

Nếu Nginx kết thúc TLS ở cổng 443 nhưng proxy sang **http://127.0.0.1:3000**, kết nối giữa Nginx và backend là HTTP. Điều này có thể phù hợp với backend cục bộ hoặc mạng đáng tin cậy, nhưng không tương đương TLS đầu cuối.

Muốn Nginx mã hóa và xác thực kết nối đến backend qua tên DNS:

~~~nginx
location /secure-api/ {
    proxy_pass https://api.internal.example:8443;

    # SNI và kiểm tra chứng chỉ của backend.
    proxy_ssl_server_name on;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

Ví dụ giả định backend có chứng chỉ được CA trong file xác thực ký và chứng chỉ phù hợp tên **api.internal.example**. File CA phải tồn tại, có quyền đọc thích hợp, và kết nối DNS/port 8443 phải hoạt động.

Khi proxy TLS qua **địa chỉ IP** nhưng chứng chỉ backend cấp cho **tên DNS**, cần điều chỉnh tên xác minh/SNI bằng chỉ thị thích hợp, ví dụ **proxy_ssl_name api.internal.example;**, đồng thời bật **proxy_ssl_server_name on** và **proxy_ssl_verify on**. Việc gửi HTTP Host header khác không tự điều chỉnh tên được xác minh trong TLS.

Tránh tắt **proxy_ssl_verify** để che lỗi sai tên/cert trong production. Nếu backend dùng gRPC, dùng **grpc_pass** và các chỉ thị TLS tương ứng của module gRPC thay vì giả định **proxy_pass** dành cho HTTP có thể chuyển mọi giao thức.

## 9. Ví dụ cấu hình thực hành có log và timeout

Bài lab này cho phép so sánh ba loại backend qua cùng Nginx. Giả định:

- HTTP backend 1 lắng nghe **127.0.0.1:3001**.
- HTTP backend 2 được phân giải tại **api.internal.example:3002**, có kết nối TCP phù hợp.
- HTTP backend 3 lắng nghe Unix socket **/run/myapp/api.sock**, worker Nginx có quyền kết nối.
- Người thực hành có quyền chỉnh cấu hình Nginx và đường dẫn log đã tồn tại.

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format backend_trace
        '$remote_addr "$request" status=$status '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'connect=$upstream_connect_time response=$upstream_response_time '
        'request_time=$request_time';

    upstream ip_api {
        server 127.0.0.1:3001;
    }

    upstream dns_api {
        server api.internal.example:3002;
    }

    upstream uds_api {
        server unix:/run/myapp/api.sock;
    }

    server {
        listen 8080;
        server_name proxy.example.test;

        access_log /var/log/nginx/backend-trace.log backend_trace;

        # Các header chung được các location kế thừa nếu không
        # tự khai báo proxy_set_header tại location.
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok";
        }

        location /ip/ {
            proxy_pass http://ip_api/;
        }

        location /dns/ {
            proxy_pass http://dns_api/;
        }

        location /socket/ {
            proxy_pass http://uds_api/;
        }
    }
}
~~~

Trong ví dụ, **proxy_set_header** ở cấp **server** được kế thừa vào ba proxy location vì các location đó không tự khai báo proxy_set_header. Nếu một location thêm bất kỳ **proxy_set_header** nào, quy tắc kế thừa của module có thể khiến nhóm header cấp cha không còn được kế thừa; khi đó nên khai báo đầy đủ ở location hoặc include một đoạn header chuẩn.

**Giới hạn timeout:** **proxy_connect_timeout** liên quan đến việc thiết lập kết nối; **proxy_send_timeout** giới hạn khoảng chờ giữa các lần gửi dữ liệu sang upstream; **proxy_read_timeout** giới hạn khoảng chờ giữa những lần đọc dữ liệu từ upstream. Chúng không có nghĩa toàn bộ request phải hoàn tất trong tổng thời gian bằng những tham số đó.

### 9.1. Kiểm tra theo từng bước

~~~bash
# 1) Kiểm tra cấu hình trước khi nạp.
sudo nginx -t

# 2) Xem cấu hình đã nạp, bao gồm các tệp include.
sudo nginx -T

# 3) Khi nginx -t thành công, reload tại môi trường được phép.
sudo nginx -s reload

# 4) Request tới Nginx, kiểm tra từng đích.
curl -i -H 'Host: proxy.example.test' \
  http://127.0.0.1:8080/health

curl -i -H 'Host: proxy.example.test' \
  http://127.0.0.1:8080/ip/health

curl -i -H 'Host: proxy.example.test' \
  http://127.0.0.1:8080/dns/health

curl -i -H 'Host: proxy.example.test' \
  http://127.0.0.1:8080/socket/health
~~~

Ba request cuối đều được thiết kế để backend thấy **/health** (không còn prefix **/ip/**, **/dns/** hoặc **/socket/**). Nếu route **/health** không tồn tại ở backend, ứng dụng có thể trả 404 dù Nginx chuyển tiếp đúng.

Không xem phản hồi HTTP 200 của **/health** do Nginx tạo là bằng chứng cả ba backend đang khỏe. Nó chỉ chứng minh Nginx đã trả được response trên listener thử nghiệm.

### 9.2. Kiểm tra backend mà không qua Nginx

~~~bash
# Kết nối trực tiếp đến IP/TCP trên cùng network namespace.
curl -i http://127.0.0.1:3001/health

# Kiểm tra tên và HTTP backend DNS (nếu môi trường hỗ trợ).
getent hosts api.internal.example
curl -i http://api.internal.example:3002/health

# Kiểm tra endpoint Unix socket trực tiếp.
ls -l /run/myapp/api.sock
curl --unix-socket /run/myapp/api.sock \
  -i http://localhost/health
~~~

Các lệnh phải chạy ở môi trường có cùng góc nhìn mạng/namespace và filesystem với Nginx. Chạy **curl** trên laptop khác có thể cho kết quả khác so với chạy bên trong container Nginx.

### 9.3. Đọc log để biết backend thật sự được thử

Sau khi gửi request, quan sát access log:

~~~bash
sudo tail -f /var/log/nginx/backend-trace.log
~~~

Các biến hữu ích:

| Biến | Mục đích |
| --- | --- |
| **$upstream_addr** | Backend/IP/socket mà Nginx thực sự sử dụng hoặc đã thử. |
| **$upstream_status** | Status upstream, có thể có nhiều giá trị khi retry. |
| **$upstream_connect_time** | Thời gian kết nối upstream theo cách Nginx đo. |
| **$upstream_response_time** | Thời gian nhận phản hồi từ upstream. |
| **$request_time** | Thời gian xử lý request của Nginx. |
| **$status** | HTTP status Nginx trả về client. |

Nếu một request được retry qua nhiều backend, biến upstream có thể chứa nhiều giá trị tương ứng. Nếu request được Nginx trả trực tiếp, những biến upstream có thể hiển thị **-**. Kết hợp với error log mới đủ để phân biệt lỗi kết nối, backend timeout, HTTP 404 từ ứng dụng và lỗi tại proxy.

## 10. Lỗi thường gặp với IP, DNS và Unix socket

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra / xử lý |
| --- | --- | --- |
| **connect() failed (111: Connection refused)** khi dùng IP | Không có tiến trình lắng nghe IP/port, hoặc backend bind địa chỉ khác | **ss -lntp**, thử curl trực tiếp trong đúng namespace |
| Request treo hoặc **504 Gateway Timeout** | Kết nối/tốc độ backend hoặc mạng bị timeout | Kiểm tra route, firewall, **proxy_connect_timeout**, **proxy_read_timeout**, độ trễ backend |
| **host not found in upstream** | Tên DNS tĩnh không phân giải được lúc nạp cấu hình | Kiểm tra DNS từ môi trường Nginx, tên và mạng |
| **no resolver defined to resolve ...** | Dùng hostname động qua biến mà thiếu resolver runtime phù hợp | Cấu hình **resolver** đúng ngữ cảnh và DNS server |
| DNS đổi IP nhưng Nginx vẫn dùng IP cũ | Cơ chế tĩnh chưa nạp lại hostname | Kiểm tra cách phân giải, reload hợp lệ hoặc chuyển sang cơ chế dynamic phù hợp |
| **connect() to unix:/... failed (2: No such file or directory)** | Socket không tồn tại tại path Nginx nhìn thấy | Kiểm tra backend có tạo socket, tên đường dẫn, mount và vòng đời dịch vụ |
| **connect() to unix:/... failed (13: Permission denied)** | Worker không đủ quyền hoặc cơ chế bảo mật chặn | Kiểm tra user worker, quyền socket/thư mục, SELinux/AppArmor |
| Backend trả 404 cho API | Proxy chuyển sai prefix path | So sánh **proxy_pass** có/không có phần URI **/** và log backend |
| Backend trả 400 do Host không hợp lệ | Host header không khớp virtual host/backend mong đợi | Kiểm tra **proxy_set_header Host** và cấu hình backend |
| HTTPS upstream lỗi chứng chỉ hoặc SNI | Sai CA, tên xác minh hoặc SNI | Kiểm tra **proxy_ssl_verify**, **proxy_ssl_server_name**, **proxy_ssl_name**, chứng chỉ backend |
| Nginx trả 502 dù **nginx -t** thành công | Cấu hình hợp lệ nhưng đích không hoạt động khi request đến | Đọc error log, kiểm tra endpoint thực tế và log backend |
| Nginx trong container không gọi được **127.0.0.1** của ứng dụng ở container khác | Loopback thuộc network namespace của Nginx | Dùng service discovery/DNS hoặc mạng container phù hợp |

**502** thường có liên quan đến lỗi kết nối, phản hồi upstream không hợp lệ hoặc đóng kết nối bất thường; **504** thường gắn với timeout chờ upstream. Tuy nhiên, không phải cứ gặp 502/504 là backend đã “chết”; phải dựa vào thông báo cụ thể trong error log và các thời điểm timeout để kết luận.

### Ví dụ một chuỗi chẩn đoán

Nếu **/dns/health** trả **502**:

1. Xác nhận request đã đi đúng virtual host/location (Host, URI, cấu hình qua **nginx -T**).
2. Xem log **upstream_addr**, status và error log để biết Nginx đã thử đến đâu.
3. Kiểm tra cách phân giải **api.internal.example** từ môi trường Nginx.
4. Kiểm tra ứng dụng thực sự lắng nghe cổng **3002**, khả năng kết nối TCP và firewall.
5. Nếu upstream dùng HTTPS, kiểm tra SNI/CA/cert; nếu dùng HTTP, xác nhận backend nói HTTP trên cổng đó.
6. Xác minh backend nhận đúng URI **/health**; backend trả 404 có thể là lỗi route, không phải DNS.

Tương tự với Unix socket, thay các bước DNS/TCP bằng kiểm tra pathname, quyền truy cập và backend listener.

## 11. Bài thực hành và câu hỏi tự kiểm tra

### Bài tập 1 – Chọn đúng đích

Có ba ứng dụng:

| Ứng dụng | Endpoint backend | Yêu cầu |
| --- | --- | --- |
| Admin API trên cùng host | 127.0.0.1:4000 | Nginx proxy **/admin/**, giữ nguyên prefix |
| Catalog ở mạng nội bộ | catalog.internal.example:5000 | Nginx proxy **/catalog/** và bỏ prefix |
| Worker dashboard cùng host | /run/dashboard/web.sock | Nginx proxy **/dashboard/**, bỏ prefix |

Hãy viết các khối **upstream** và **location** để phục vụ yêu cầu. Giải thích vì sao cấu hình **proxy_pass http://name;** và **proxy_pass http://name/;** cho kết quả URI khác nhau.

### Bài tập 2 – Phân giải DNS

Giả sử Nginx đã khởi động khi **api.internal.example** trỏ đến **10.20.1.10**. Sau đó DNS chuyển sang **10.20.1.20** nhưng request vẫn đi IP cũ.

Hãy giải thích khác biệt giữa:

- Hostname tĩnh trong **upstream server**.
- Hostname trong **proxy_pass** dùng biến và **resolver**.
- Cơ chế cập nhật DNS động của upstream nếu phiên bản Nginx hỗ trợ.

Đề xuất cách kiểm tra cấu hình hiện tại và xác nhận backend thực sự được chọn qua **$upstream_addr**.

### Bài tập 3 – Unix socket trong container

Nginx ở container A, backend ở container B và backend tạo **/run/app/api.sock**. Nginx báo “No such file or directory”.

Hãy giải thích vì sao đường dẫn tồn tại trong container B chưa đủ, những điều kiện để Nginx có thể dùng socket đó và cách kiểm tra quyền/người dùng của worker.

### Bài tập 4 – Backend HTTPS

Nginx proxy đến IP **10.20.1.30:8443**, còn backend có chứng chỉ cho **api.internal.example**. Hãy chỉ ra phần cấu hình cần thay đổi để dùng HTTPS, bật xác minh chứng chỉ và dùng tên phù hợp cho SNI/xác minh danh tính. Giải thích tại sao chỉ đặt **proxy_set_header Host api.internal.example;** chưa đủ thay cho cấu hình TLS.

### Câu hỏi kiểm tra

1. Vì sao **127.0.0.1** có thể trỏ đến hai nơi khác nhau khi Nginx và ứng dụng nằm trong hai container?
2. Với DNS hostname tĩnh, vì sao đổi bản ghi DNS chưa chắc đổi ngay IP mà Nginx dùng?
3. **resolver** trong Nginx dùng trong trường hợp nào, và khi nào không cần khai báo để phân giải IP literal?
4. Vì sao **upstream app_pool** không đồng nghĩa DNS hostname **app_pool**?
5. Unix socket cần những loại quyền nào ngoài việc file socket có tồn tại?
6. Vì sao một backend có thể trả 404 dù kết nối Nginx → backend đã thành công?
7. Client dùng HTTPS có bảo đảm Nginx → backend dùng HTTPS hay không?
8. **proxy_ssl_name**, **proxy_ssl_server_name** và **proxy_set_header Host** khác nhau ở tầng nào?
9. Điều gì xảy ra với URI **/api/users** nếu **location /api/** dùng **proxy_pass http://backend/;**?
10. Khi gặp 502/504, vì sao cần quan sát **$upstream_addr** và error log trước khi tăng timeout?

## 12. Kiến thức cần ghi nhớ

- Nginx có thể kết nối đến backend HTTP qua **IP/TCP**, **tên DNS/TCP** hoặc **Unix domain socket**. Client không cần biết transport nội bộ được chọn.
- **IP literal** đơn giản và tránh DNS lookup nhưng phụ thuộc địa chỉ ổn định; **DNS** hỗ trợ định danh dịch vụ nhưng cần hiểu phân giải tĩnh so với runtime; **Unix socket** phù hợp với giao tiếp cục bộ và cần quyền hệ thống tệp thích hợp.
- **proxy_pass** có thể dùng trực tiếp địa chỉ hoặc tham chiếu nhóm **upstream**; nhóm upstream là cấu hình logic, không phải một tiến trình proxy riêng.
- **Địa chỉ kết nối**, **HTTP Host header**, **URI backend nhận** và **tên xác minh TLS** là những quyết định khác nhau. Không thể chỉ đổi IP sang DNS/socket và mặc định mọi hành vi còn lại đều đúng.
- Khi triển khai trong container, phải xét **network namespace**, DNS của runtime, mount socket và quyền của worker Nginx.
- Khi chẩn đoán, theo thứ tự **location → URI chuyển tiếp → đích kết nối → DNS/socket/TLS → response backend → log**; phối hợp **nginx -t**, **nginx -T**, **curl**, **ss**, quyền file và các biến upstream.
