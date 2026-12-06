# Xác định bề mặt công khai, nội bộ và ranh giới tin cậy

## 1. Bắt đầu từ luồng truy cập, không bắt đầu từ directive

Trước khi cấu hình Nginx, cần xác định **ai có thể kết nối tới dịch vụ nào, qua listener nào, trên đường mạng nào và với danh tính nào**. Đây là bước lập bản đồ bề mặt công khai, bề mặt nội bộ và các ranh giới tin cậy.

Một hệ thống web thường có nhiều loại endpoint:

- Website và API dành cho người dùng Internet.
- API nội bộ chỉ dành cho các service khác.
- Trang quản trị dành cho đội vận hành.
- Endpoint health check dành cho load balancer.
- Metrics và status dành cho hệ thống giám sát.
- Backend, database và hệ thống lưu trữ không dành cho client bên ngoài.
- Management plane như SSH, control panel và giao diện điều khiển hạ tầng.

Nếu tất cả endpoint được đặt chung trên một listener public và chỉ dựa vào tên URL để phân biệt, một lỗi định tuyến hoặc cấu hình có thể làm lộ giao diện nội bộ. Nếu backend vẫn mở cổng public, việc bảo vệ Nginx cũng không ngăn client bỏ qua Nginx để gọi thẳng backend.

**Bề mặt công khai** là toàn bộ đường truy cập mà một nguồn bên ngoài phạm vi kiểm soát có thể thực sự chạm tới. **Bề mặt nội bộ** là những endpoint chỉ được mở cho một tập nguồn, mạng hoặc workload đã xác định. **Ranh giới tin cậy** là nơi dữ liệu hoặc danh tính đi từ một miền kiểm soát sang miền khác và cần được xác minh, chuẩn hóa hoặc giới hạn.

~~~mermaid
flowchart LR
    I["Internet / Client"] --> E["Edge CDN / WAF / Load balancer"]
    E -->|TLS hoặc HTTP nội bộ| N["Nginx ingress"]
    N -->|Public route| A["Public application"]
    N -->|Private route| P["Internal API"]
    P --> D["Database / private services"]
    V["VPN / Bastion / Management network"] --> M["Admin listener"]
    M --> O["Operations service"]
    H["Monitoring / Load balancer"] --> Q["Health / metrics endpoint"]
~~~

Mỗi mũi tên là một đường truy cập cần được xem xét. Cần biết bên nào mở kết nối, bên nào có thể giả mạo metadata, nơi TLS kết thúc, và thành phần nào chịu trách nhiệm xác thực/ủy quyền.

Bài học thuộc chương **Kiểm soát truy cập** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lập danh mục public, internal, administrative và monitoring endpoints.
2. Vẽ đường đi của request từ Internet tới Nginx và backend.
3. Xác định ranh giới tin cậy ở CDN, load balancer, Nginx, ứng dụng và mạng dữ liệu.
4. Phân biệt địa chỉ private với endpoint thực sự không thể truy cập từ Internet.
5. Cấu hình listener public và listener nội bộ theo interface phù hợp.
6. Dùng default virtual server để xử lý Host/SNI không mong đợi.
7. Hiểu cách bảo vệ client IP và forwarded headers qua proxy chain.
8. Phân biệt allow/deny, internal, authentication, authorization và mTLS.
9. Giới hạn đường truy cập tới admin, health, metrics và backend.
10. Kiểm tra cấu hình và log để xác minh bề mặt truy cập thực tế.

## 2. Lập danh mục tài sản và endpoint

Không thể bảo vệ một endpoint mà chưa biết endpoint đó tồn tại. Hãy lập inventory trước khi viết server block.

### 2.1. Phân loại theo mục đích và người gọi

| Nhóm | Ví dụ | Ai được gọi? | Mức phơi bày phù hợp |
| --- | --- | --- | --- |
| Public website | Trang chủ, trang sản phẩm, static assets | Người dùng Internet | Public |
| Public API | API tra cứu, API dành cho ứng dụng khách | Client theo chính sách API | Public, có thể yêu cầu authentication |
| Private API | Service-to-service API, internal webhook | Workload đã được cấp quyền | Private network hoặc mTLS |
| Admin / operations | Dashboard quản trị, deploy console, cấu hình hệ thống | Nhân sự vận hành qua VPN/bastion | Management network |
| Health check | Liveness/readiness của backend | Load balancer hoặc orchestrator | Chỉ nguồn kiểm tra được phép |
| Metrics / status | Nginx status, Prometheus metrics | Monitoring system | Private monitoring network |
| Backend protocol | Database, queue, cache, internal RPC | Chỉ service được chỉ định | Private, không public trực tiếp |
| Management plane | SSH, API điều khiển hạ tầng | Admin/bastion | Management network riêng |

Một endpoint có thể được đặt tại một path như /admin/ hoặc /healthz/, nhưng tên path không xác định được nó là public hay internal. Phải kiểm tra listener, route, network path, ACL và xác thực thực tế.

### 2.2. Ghi rõ thuộc tính cho từng endpoint

Với mỗi endpoint, ghi tối thiểu:

- Tên dịch vụ và chủ sở hữu.
- Hostname, port, protocol và interface bind.
- Nguồn được phép kết nối.
- Người dùng hoặc workload được phép gọi.
- Dữ liệu có thể đọc/ghi.
- Có cần TLS, client certificate hay token không.
- Có đi qua CDN/load balancer/WAF không.
- Backend nào nhận request.
- Health check và monitoring nào truy cập.
- Log nào ghi nhận kết nối và quyết định truy cập.
- Cách thu hồi quyền hoặc đóng endpoint.

Ví dụ inventory:

| Endpoint | Listener | Nguồn cho phép | Backend | Bảo vệ chính |
| --- | --- | --- | --- | --- |
| app.example.com | Public TCP/443 | Internet qua edge | web-app | TLS, application auth |
| api.internal.example | Private TCP/8443 | Nginx/service subnet | internal-api | Firewall, mTLS |
| admin.internal.example | Management TCP/8443 | VPN/bastion subnet | admin-console | Private bind, IP ACL, auth |
| /healthz | Private TCP/8080 | Load balancer | app health handler | Source ACL, response tối thiểu |
| /metrics | Private TCP/9100 | Monitoring subnet | metrics handler | Private bind, monitoring ACL |

Bảng là ví dụ minh họa. Thay hostname, CIDR, interface và backend bằng giá trị thực của hệ thống.

### 2.3. Phân loại theo hành động và dữ liệu

Không chỉ phân loại endpoint theo người gọi. Hãy xác định khả năng của endpoint:

- Chỉ đọc dữ liệu public.
- Đọc dữ liệu theo tài khoản.
- Thay đổi cấu hình hoặc trạng thái hệ thống.
- Tải lên/tải xuống file riêng tư.
- Kích hoạt job, deploy hoặc thao tác quản trị.
- Trả metadata về topology, version, dependency hoặc thông tin debug.

Một endpoint chỉ đọc vẫn có thể nhạy cảm nếu trả thông tin khách hàng, nội bộ hoặc cấu hình. Endpoint health có thể công khai một trạng thái đơn giản nhưng không nên trả stack trace, hostname backend, connection string hoặc danh sách dependency chi tiết.

## 3. Vẽ trust boundary theo từng hop

Một request có thể đi qua nhiều proxy. Không phải mọi hop đều có cùng mức tin cậy.

~~~mermaid
flowchart LR
    C["Client không tin cậy"] --> B["CDN / WAF"]
    B -->|Chỉ edge được kết nối origin| L["Load balancer"]
    L -->|Header/PROXY metadata đã chuẩn hóa| N["Nginx"]
    N -->|Request đã áp policy| A["Application"]
    A -->|Service identity| D["Database"]
    V["VPN / Bastion"] --> G["Admin gateway"]
    G --> N
~~~

Ở mỗi ranh giới, trả lời bốn câu hỏi:

1. **Ai đang kết nối trực tiếp?** Nginx thấy socket peer nào?
2. **Metadata nào được gửi?** Host, X-Forwarded-For, X-Forwarded-Proto, PROXY protocol, client certificate hay token?
3. **Sender nào được tin?** Có danh sách IP/CIDR, certificate identity hoặc workload identity không?
4. **Nếu metadata sai hoặc bị giả mạo thì hậu quả gì?** Log sai, bypass ACL, chọn nhầm tenant, lộ dữ liệu hay truy cập admin?

### 3.1. Ranh giới Internet và edge proxy

Nếu có CDN/WAF/load balancer ở trước Nginx, hãy quyết định:

- Origin Nginx chỉ nhận kết nối từ edge hay vẫn nhận Internet trực tiếp?
- Edge có xóa và ghi lại forwarded headers từ client không?
- TLS kết thúc ở edge hay ở Nginx?
- Edge có truyền PROXY protocol không?
- Nguồn nào được phép gọi origin khi edge gặp sự cố?
- Có đường DNS, IP trực tiếp hoặc cổng phụ bỏ qua edge không?

Một cấu hình WAF đúng không bảo vệ origin nếu client vẫn có thể kết nối trực tiếp tới IP origin qua một listener khác. Dùng firewall/security group để giới hạn origin ingress theo dải nguồn của edge, đồng thời kiểm tra IPv4 và IPv6.

### 3.2. Ranh giới Nginx và backend

Backend thường nên nhận traffic từ Nginx hoặc từ các workload được cho phép rõ ràng. Không nên để backend service mở public port chỉ vì Nginx đã có auth.

- Bind backend vào loopback nếu cùng host và chỉ Nginx cần gọi.
- Dùng private interface hoặc private service network nếu backend ở máy khác.
- Firewall/security group chỉ cho phép Nginx hoặc service caller hợp lệ.
- Dùng TLS/mTLS giữa các service khi mạng hoặc threat model yêu cầu.
- Không tin X-Forwarded-For hoặc header danh tính nếu backend có thể bị gọi trực tiếp và caller tự gửi header.
- Xác minh backend không có listener phụ trên 0.0.0.0 hoặc IPv6 wildcard ngoài dự kiến.

### 3.3. Ranh giới management plane

Admin UI, SSH, API quản trị và control plane có khả năng thay đổi hệ thống. Hãy đặt chúng trên management network hoặc sau VPN/bastion/identity-aware gateway.

Không coi việc đổi path từ /admin/ thành /hidden-admin-2026/ là bảo vệ. URL khó đoán không thay thế network isolation, authentication và authorization.

## 4. Public IP, private IP và khả năng truy cập thực tế

Các dải RFC 1918 như 10.0.0.0/8, 172.16.0.0/12 và 192.168.0.0/16 là private IPv4. IPv6 có các dải ULA và link-local với semantics riêng. Tuy nhiên, **địa chỉ private không tự chứng minh dịch vụ không thể truy cập từ Internet**.

Một service private có thể bị phơi bày qua:

- Port forwarding hoặc NAT.
- Load balancer public.
- Ingress controller.
- VPN route cấp quá rộng.
- Firewall rule mở nhầm.
- Host có cả interface private và public.
- Container port được publish ra host.
- IPv6 listener mở public dù IPv4 đã giới hạn.
- Một proxy khác có route tới service.

Tương tự, hostname có chữ internal hoặc admin không làm endpoint trở thành private. DNS chỉ giúp phân giải tên; firewall, routing, listener và authentication mới quyết định khả năng truy cập.

### 4.1. Kiểm tra listener đang bind ở đâu

Trên Linux:

~~~bash
ss -lntup
ip addr
ip route
~~~

Các kiểu bind thường gặp:

| Listen address | Ý nghĩa thường gặp |
| --- | --- |
| 127.0.0.1:8080 | Chỉ nhận kết nối IPv4 loopback trong network namespace đó |
| 10.20.0.10:8080 | Chỉ nhận trên interface có địa chỉ private này |
| 0.0.0.0:8080 | Nhận trên mọi interface IPv4 phù hợp |
| [::1]:8080 | Chỉ IPv6 loopback |
| [::]:8080 | Wildcard IPv6; hành vi dual-stack phụ thuộc OS/socket option |

Nginx chỉ có thể bind một địa chỉ IP đã được hệ điều hành cấp, trừ các tùy chọn đặc biệt như bind deferred trên một số nền tảng. Kiểm tra cả IPv4 và IPv6; không giả định giới hạn IPv4 tự động áp dụng cho IPv6.

### 4.2. Loopback trong container

Địa chỉ 127.0.0.1 bên trong container là loopback của **network namespace container**, không phải loopback của host hoặc container khác.

- Nginx và backend cùng container: bind backend vào 127.0.0.1 có thể phù hợp.
- Nginx và backend ở hai container khác nhau: backend bind loopback sẽ không nhận kết nối từ container Nginx; cần bind vào interface container/private network thích hợp.
- Container publish port ra host: kiểm tra host binding và firewall; một service chỉ bind nội bộ trong container vẫn có thể được expose qua proxy hoặc port mapping tùy cấu hình.

Không dùng một địa chỉ bind mẫu mà chưa đối chiếu topology thật.

## 5. Tách listener public và listener nội bộ

Cách rõ ràng để biểu đạt ranh giới là dùng listener riêng cho các miền truy cập.

~~~nginx
http {
    upstream public_app {
        server 127.0.0.1:8080;
    }

    upstream admin_app {
        server 10.20.1.20:9000;
    }

    # Public listener: phục vụ website.
    server {
        listen 0.0.0.0:80;
        server_name app.example.com;

        return 301 https://app.example.com$request_uri;
    }

    server {
        listen 0.0.0.0:443 ssl;
        server_name app.example.com;

        ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app.key;

        location / {
            proxy_pass http://public_app;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }

    # Chỉ bind vào private interface đã tồn tại trên host.
    server {
        listen 10.20.0.10:8443 ssl;
        server_name admin.internal.example;

        ssl_certificate     /etc/nginx/tls/admin.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/admin.key;

        allow 10.20.0.0/16;
        deny all;

        auth_basic "Operations";
        auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

        location / {
            proxy_pass http://admin_app;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

Trong ví dụ:

- Website public lắng nghe trên cổng 80/443.
- Admin lắng nghe trên địa chỉ private 10.20.0.10 và cổng 8443.
- Admin có thêm IP ACL và HTTP Basic Authentication.
- Backend admin không được public trực tiếp; firewall cần chỉ cho Nginx kết nối.
- CIDR và IP chỉ là ví dụ, phải thay bằng network thực tế.

Nếu private interface không tồn tại, Nginx có thể báo lỗi bind khi khởi động/reload. Kiểm tra địa chỉ bằng **ip addr** trước khi dùng listener bind cụ thể.

### 5.1. Public và internal có thể dùng cùng hostname?

Có thể dùng split-horizon DNS hoặc listener khác nhau, nhưng cần kiểm tra mọi đường truy cập:

- Public DNS trả địa chỉ edge/public.
- Internal DNS có thể trả private address.
- Client nội bộ có thể vẫn truy cập public endpoint nếu policy cho phép.
- Một hostname không bảo đảm cùng một network path cho mọi client.

Đừng dựa vào DNS nội bộ như một cơ chế xác thực. Dịch vụ vẫn phải kiểm tra nguồn, danh tính và quyền.

## 6. Default virtual server: xử lý Host không mong đợi

Nginx chọn virtual server theo địa chỉ/cổng listener và tên server. Nếu không có server name phù hợp, request được xử lý bởi **default server** của địa chỉ/cổng đó.

Điểm quan trọng: **default_server là thuộc tính của listen directive, không phải của server_name**. Giá trị **server_name _;** không có ý nghĩa đặc biệt; dấu gạch dưới chỉ là một tên không hợp lệ thường được dùng trong ví dụ.

### 6.1. Default server cho HTTP

~~~nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}

server {
    listen 80;
    server_name app.example.com www.app.example.com;

    location / {
        proxy_pass http://public_app;
    }
}
~~~

Khi Host không khớp virtual host hợp lệ, Nginx dùng default server. Mã **444** là hành vi riêng của Nginx để đóng kết nối mà không gửi HTTP response thông thường.

Nếu cần trả lỗi chuẩn cho client hoặc hệ thống kiểm thử, có thể dùng **return 400** hoặc **return 421** tùy yêu cầu. Điều quan trọng là không để request Host không xác định rơi vào một ứng dụng nội bộ ngoài ý muốn.

### 6.2. Host header không phải danh tính người dùng

Host chỉ giúp chọn virtual server. Client có thể tự gửi Host header. Không dùng Host làm bằng chứng user đã được xác thực hoặc được phép truy cập admin.

Hãy kiểm tra:

- Host có nằm trong danh sách domain được phục vụ không?
- Backend có dùng Host để tạo absolute URL, redirect hoặc chọn tenant không?
- Có virtual host mặc định nào trả nội dung nhạy cảm không?
- Có thể truy cập backend bằng IP trực tiếp với Host giả không?
- Ứng dụng có kiểm tra allowed hosts riêng không?

### 6.3. Default server cho TLS/SNI

Với TLS, Nginx có thể chọn virtual server theo SNI trong handshake. Có thể từ chối handshake khi SNI không khớp:

~~~nginx
server {
    listen 443 ssl default_server;
    ssl_reject_handshake on;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.key;

    location / {
        proxy_pass http://public_app;
    }
}
~~~

**ssl_reject_handshake** xuất hiện từ Nginx 1.19.4. Nó từ chối TLS handshake trên default server. Nếu phải hỗ trợ client không gửi SNI hoặc cần một certificate fallback, hãy thiết kế default TLS server phù hợp thay vì bật reject một cách máy móc.

SNI và HTTP Host là hai trường khác nhau. SNI được gửi trong TLS ClientHello; Host nằm trong HTTP request sau handshake. Cần kiểm tra cả hai, đặc biệt khi một listener phục vụ nhiều hostname.

## 7. Forwarded headers: metadata từ proxy trước không tự đáng tin

Khi Nginx đứng sau CDN hoặc load balancer, socket peer mà Nginx nhìn thấy thường là địa chỉ của proxy trước. Proxy có thể gửi metadata client qua:

- X-Forwarded-For.
- X-Real-IP.
- Forwarded theo RFC 7239.
- PROXY protocol ở đầu TCP connection.

Các header này là **lời khai của proxy**. Nếu client có thể gửi trực tiếp header giả tới Nginx và Nginx tin nó, client có thể giả địa chỉ nguồn trong log, ACL, rate limit hoặc quyết định của ứng dụng.

### 7.1. Không tin X-Forwarded-For từ mọi client

Giả sử client gửi:

~~~http
GET /account HTTP/1.1
Host: app.example.com
X-Forwarded-For: 10.20.0.15
~~~

Nếu Nginx tin mọi X-Forwarded-For, client có thể tự nhận mình đến từ mạng nội bộ. Header không được xác thực chỉ vì tên của nó bắt đầu bằng X-Forwarded.

Nếu Nginx nhận request trực tiếp từ Internet và không có proxy trước đáng tin cậy, không cấu hình RealIP để tin header do client gửi. Có thể ghi nhận địa chỉ socket thực từ **$remote_addr** và ghi đè header gửi tới backend:

~~~nginx
location / {
    proxy_pass http://public_app;

    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

Ở đây Nginx xóa giá trị X-Forwarded-For mà client tự cung cấp bằng cách đặt lại một giá trị chuẩn hóa. Backend chỉ cần dùng một địa chỉ client đã được Nginx xác định.

### 7.2. Nginx đứng sau load balancer đáng tin cậy

Nếu chỉ load balancer được phép kết nối tới Nginx và load balancer luôn ghi lại X-Forwarded-For theo policy đã thống nhất, có thể dùng HTTP RealIP module:

~~~nginx
http {
    # Chỉ khai báo địa chỉ của load balancer/proxy thật sự được tin.
    set_real_ip_from 10.20.0.5;
    set_real_ip_from 10.20.1.0/24;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 10.20.2.10:8080;
        server_name app.internal.example;

        location / {
            proxy_pass http://public_app;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
        }
    }
}
~~~

Các điểm quan trọng:

- **set_real_ip_from** xác định peer nào được phép cung cấp địa chỉ thay thế.
- **real_ip_header** chọn header chứa địa chỉ được dùng.
- **real_ip_recursive on** khi tìm qua chuỗi địa chỉ sẽ chọn địa chỉ không tin cậy cuối cùng sau khi loại các proxy đã khai báo tin cậy.
- **$remote_addr** được thay bằng client address đã xác định theo trust chain.
- **$realip_remote_addr** giữ địa chỉ peer ban đầu trước khi thay đổi.

HTTP RealIP module không được build mặc định trong mọi Nginx Open Source binary; build source cần **--with-http_realip_module**. Kiểm tra **nginx -V** nếu directive không được nhận diện.

Chỉ thêm CIDR của proxy thực tế. Không dùng **set_real_ip_from 0.0.0.0/0** hoặc một dải quá rộng để “cho chạy được”.

### 7.3. real_ip_recursive chọn địa chỉ nào?

Ví dụ header:

~~~text
X-Forwarded-For: 198.51.100.25, 10.20.1.10, 10.20.0.5
~~~

Giả sử socket peer trực tiếp là 10.20.0.5 và các proxy 10.20.0.5, 10.20.1.10 đều thuộc trust list. Với **real_ip_recursive on**, Nginx duyệt chuỗi từ phải sang trái qua các địa chỉ được tin và chọn địa chỉ không tin cậy cuối cùng theo quy tắc module.

Địa chỉ 198.51.100.25 chỉ có thể được tin là client source nếu proxy chain thực sự đã ghi header đúng, Nginx chỉ nhận traffic từ các proxy được khai báo và các proxy đó không cho client tự chèn một prefix giả mạo mà không chuẩn hóa.

Đừng chỉ nhìn một giá trị X-Forwarded-For rồi tự kết luận địa chỉ đầu tiên luôn là client thật. Cần biết từng proxy nối thêm hay ghi đè header, thứ tự hop và chính sách loại bỏ giá trị do client gửi.

### 7.4. Cẩn thận với proxy_add_x_forwarded_for

Biến **$proxy_add_x_forwarded_for** nối header X-Forwarded-For có sẵn từ request với địa chỉ **$remote_addr**. Nếu client public tự gửi một chuỗi giả, giá trị giả có thể vẫn nằm ở phần đầu chuỗi khi Nginx nối thêm địa chỉ.

Ví dụ:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

Cấu hình này hữu ích khi tất cả hop đã có trust policy rõ và backend biết cách đọc đúng phần địa chỉ. Nó không tự làm sạch dữ liệu đầu vào.

Nếu ứng dụng chỉ cần một client IP chuẩn hóa, có thể ghi đè bằng:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
~~~

Nếu cần giữ toàn bộ proxy chain, hãy định nghĩa rõ proxy nào được tin, proxy nào ghi đè/nối thêm, và backend phải chọn địa chỉ nào. Không dùng chuỗi header chưa xác minh làm cơ sở authorization.

### 7.5. X-Forwarded-Proto và TLS termination

Nếu TLS kết thúc trực tiếp tại Nginx, **$scheme** phản ánh scheme của request ở Nginx và có thể dùng để gửi X-Forwarded-Proto.

Nếu TLS kết thúc tại CDN/load balancer rồi hop tới Nginx bằng HTTP, **$scheme** tại Nginx sẽ là http dù client đã dùng HTTPS. Khi đó chỉ dùng X-Forwarded-Proto từ edge nếu:

- Nginx chỉ nhận kết nối từ proxy tin cậy.
- Proxy luôn ghi đè header từ client.
- Firewall chặn đường truy cập trực tiếp có thể giả header.
- Nginx/ứng dụng có policy xác định giá trị hợp lệ.

Không tin X-Forwarded-Proto do client Internet gửi trực tiếp.

## 8. PROXY protocol cũng cần trust boundary

PROXY protocol truyền metadata kết nối ở đầu TCP stream. Nó có thể chứa source/destination address và port, nhưng bản thân header không xác thực sender.

Nếu listener cấu hình **listen ... proxy_protocol**, mọi peer kết nối tới listener phải tuân theo protocol đó. Một client không tin cậy có thể tự tạo header nếu nó được phép truy cập cổng.

Với Nginx HTTP listener:

~~~nginx
server {
    listen 10.20.2.10:8443 proxy_protocol;

    set_real_ip_from 10.20.0.0/16;
    real_ip_header proxy_protocol;

    location / {
        proxy_pass http://public_app;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
~~~

Cần đồng thời:

- Load balancer được cấu hình gửi PROXY protocol.
- Firewall chỉ cho load balancer hợp lệ truy cập listener.
- **set_real_ip_from** chỉ tin địa chỉ của proxy trực tiếp.
- Backend chỉ nhận địa chỉ đã được Nginx chuẩn hóa.
- Không dùng listener PROXY protocol cho client TCP/HTTP thuần.

Nếu Nginx Stream nhận PROXY protocol, Stream RealIP module và **set_real_ip_from** có semantics riêng trong Stream context. Không nhầm HTTP RealIP module với Stream RealIP module.

## 9. Kiểm soát đường truy cập theo lớp

Không có một directive duy nhất thay thế toàn bộ bảo vệ. Mỗi lớp giải quyết một câu hỏi khác nhau.

| Lớp | Cơ chế | Câu hỏi được trả lời |
| --- | --- | --- |
| Network | Firewall, security group, route, private subnet | Ai có thể mở kết nối tới IP/port? |
| Listener | Bind interface, port, default server | Nginx nhận traffic ở địa chỉ nào? |
| Virtual host | server_name, SNI, default_server | Request thuộc hostname nào? |
| Location | URI matching, internal | Path nào được xử lý và path nào chỉ dùng nội bộ? |
| Network ACL | allow/deny | Địa chỉ nguồn nào được phép? |
| Authentication | Basic Auth, JWT, auth_request, mTLS | Caller là ai hoặc có credential hợp lệ không? |
| Authorization | Policy trong ứng dụng/gateway | Caller được phép thực hiện hành động nào trên tài nguyên nào? |
| Backend network | Firewall, service identity, private bind | Ai có thể bỏ qua Nginx và gọi thẳng backend? |
| Observability | Access log, error log, audit, metrics | Có thể chứng minh ai truy cập và quyết định nào đã xảy ra không? |

### 9.1. allow và deny theo IP

HTTP access module hỗ trợ:

~~~nginx
location /_ops/ {
    allow 10.20.0.0/16;
    allow 192.0.2.10;
    deny all;
}
~~~

Các rule được kiểm tra theo thứ tự; rule khớp đầu tiên quyết định cho phép hay từ chối. Trong ví dụ, chỉ mạng 10.20.0.0/16 và host 192.0.2.10 được phép.

Một số lưu ý:

- IPv4, IPv6, CIDR và Unix-domain socket có thể được chỉ định.
- Rule được kế thừa từ cấp cấu hình trước nếu cấp hiện tại không định nghĩa allow/deny.
- Khi thêm một rule ở location, cần kiểm tra việc kế thừa rule từ server/http.
- ACL theo IP không xác định user hoặc role.
- IP có thể thay đổi qua NAT, VPN, mobile network hoặc proxy.
- Nếu dùng RealIP, ACL đánh giá địa chỉ sau khi RealIP module xử lý; trust chain phải chính xác.

HTTP access module: [ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html).

### 9.2. internal location

Directive **internal** giới hạn location chỉ được dùng bởi request nội bộ do Nginx tạo ra hoặc chuyển hướng nội bộ:

~~~nginx
location /_private/ {
    internal;
    alias /srv/app/private/;
}
~~~

Client gọi trực tiếp /_private/report.pdf sẽ nhận 404. Tuy nhiên, Nginx có thể truy cập location này thông qua các luồng nội bộ hợp lệ như:

- internal redirect từ error_page, index, try_files hoặc rewrite.
- Header X-Accel-Redirect từ upstream.
- Subrequest do auth_request, mirror hoặc một số module tạo.

**internal không phải firewall và không thay thế authentication.** Nó bảo vệ một location khỏi request trực tiếp từ client theo semantics Nginx. Nếu file backend hoặc thư mục vẫn được phục vụ bởi một listener khác, client có thể đi vòng qua location này.

### 9.3. Authentication và authorization

HTTP Basic Authentication có thể bảo vệ endpoint quản trị:

~~~nginx
location /_ops/ {
    auth_basic "Operations";
    auth_basic_user_file /etc/nginx/auth/ops.htpasswd;

    allow 10.20.0.0/16;
    deny all;

    proxy_pass http://admin_backend;
}
~~~

Basic Auth yêu cầu credential nhưng không tự mã hóa request. Chỉ dùng qua TLS. File password cần được bảo vệ quyền đọc và có quy trình tạo/thu hồi tài khoản.

Có thể dùng **auth_request** để Nginx gọi một service xác thực qua subrequest trước khi cho request đi tiếp. Tuy nhiên, xác thực thành công chưa đồng nghĩa user được phép truy cập mọi tài nguyên; authorization theo tenant, role và resource thường cần được xử lý bởi ứng dụng hoặc policy service.

Directive **satisfy** điều khiển kết hợp các phương thức như IP ACL và Basic Auth. Mặc định là **all**: mọi điều kiện liên quan phải cho phép. **satisfy any** cho phép request nếu một trong các phương thức cho phép; cấu hình này có thể tạo đường bypass nếu dùng thiếu cẩn trọng.

### 9.4. Mutual TLS cho service nội bộ

mTLS yêu cầu client chứng minh sở hữu certificate được CA tin cậy cấp:

~~~nginx
server {
    listen 10.20.0.10:8443 ssl;
    server_name api.internal.example;

    ssl_certificate     /etc/nginx/tls/internal-server.crt;
    ssl_certificate_key /etc/nginx/tls/internal-server.key;

    ssl_client_certificate /etc/nginx/ca/service-clients-ca.pem;
    ssl_verify_client on;

    location / {
        proxy_pass http://internal_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
~~~

Ở đây Nginx yêu cầu client certificate và xác minh certificate chain theo CA đã cấu hình. mTLS hữu ích cho service-to-service traffic, nhưng cần quản lý:

- CA được tin và mục đích cấp certificate.
- SAN/subject hoặc identity mapping.
- Hạn sử dụng, thu hồi và rotation.
- Phân quyền theo service identity.
- TLS ở chặng Nginx → backend nếu cần bảo vệ hop tiếp theo.

Client certificate hợp lệ chứng minh client sở hữu credential do CA tin cậy cấp; nó không tự chứng minh client được phép gọi mọi API hoặc thao tác mọi dữ liệu.

## 10. Bảo vệ admin, health và metrics endpoint

### 10.1. Admin endpoint

Admin endpoint nên có các lớp bảo vệ độc lập:

1. Chỉ bind trên private/management interface hoặc đi qua gateway quản trị.
2. Firewall chỉ cho VPN/bastion/management subnet.
3. Xác thực mạnh; ưu tiên identity provider hoặc mTLS khi phù hợp.
4. Authorization theo role và thao tác.
5. Audit log cho hành động thay đổi trạng thái.
6. Không public debug console, file browser, profiler hoặc config dump.
7. Có quy trình break-glass và thu hồi credential.

Không để trang admin chỉ được bảo vệ bằng một URL khó đoán hoặc một allowlist IP không được duy trì.

### 10.2. Health check

Health endpoint có thể được gọi thường xuyên bởi load balancer/orchestrator. Tách rõ:

- **Liveness:** process có còn sống và có thể tiếp tục chạy không?
- **Readiness:** instance có thể nhận traffic nghiệp vụ không?
- **Dependency health:** database/queue/service phụ thuộc có hoạt động không?

Một endpoint readiness có thể cần kiểm tra dependency nhưng không nên trả thông tin nhạy cảm. Chỉ trả status tối thiểu như healthy/unhealthy hoặc mã trạng thái cần thiết.

Ví dụ:

~~~nginx
location = /healthz {
    allow 10.20.0.0/16;
    deny all;

    proxy_pass http://app_backend/healthz;
    proxy_set_header Host $host;
}
~~~

Nếu load balancer kết nối qua một proxy trung gian, ACL phải dùng địa chỉ peer hoặc client address đã được chuẩn hóa theo trust chain. Không đoán IP nguồn từ header do client tự gửi.

### 10.3. Metrics và Nginx status

Endpoint status/metrics có thể tiết lộ số connection, request, upstream hoặc trạng thái worker. Hãy bind trên private interface hoặc giới hạn nguồn monitoring.

Ví dụ với stub_status:

~~~nginx
server {
    listen 10.20.0.10:8082;

    location = /nginx_status {
        stub_status;
        allow 10.20.5.0/24;
        deny all;
    }
}
~~~

Directive stub_status cần module tương ứng được build hoặc load; kiểm tra nginx -V và cấu hình module của gói đang dùng trước khi triển khai.

Không expose status endpoint public nếu không có yêu cầu rõ. Metrics có thể tiết lộ tên upstream, tải, pattern traffic và tình trạng hệ thống.

## 11. Backend phải được bảo vệ khi có thể gọi trực tiếp

Nginx có thể thực hiện TLS, auth, ACL và rate limit, nhưng các lớp này mất tác dụng nếu client có thể gọi trực tiếp backend.

Một topology nên hướng tới:

~~~text
Internet
   |
   v
Public firewall / Load balancer
   |
   v
Nginx ingress
   |
   +----> Public application network
   |
   +----> Internal service network
                 |
                 +----> Database
                 +----> Queue
                 +----> Internal API

VPN / Bastion
   |
   v
Management listener
   |
   +----> Admin service
~~~

### 11.1. Quy tắc backend ingress

- Backend chỉ mở port cho Nginx hoặc service caller cụ thể.
- Database chỉ nhận kết nối từ application tier cần dùng.
- Không publish database, Redis, admin port hoặc debug port ra public.
- Dùng service network/NetworkPolicy hoặc firewall theo workload.
- Nếu backend cần xác thực Nginx, dùng mTLS hoặc service credential; không chỉ dựa trên source IP.
- Nếu có nhiều Nginx node, cập nhật allowlist theo inventory được quản lý.
- Kiểm tra IPv6, node port, host port và ingress phụ.

### 11.2. Container và Kubernetes

Trong Docker hoặc container platform:

- Không publish port nếu service không cần truy cập từ host/public.
- Tách public ingress network khỏi private application network.
- Dùng network policy hoặc firewall để giới hạn pod/service caller.
- Không coi mọi container cùng bridge network đều đáng tin.
- Bảo vệ Docker socket, orchestrator API và control plane.
- Kiểm tra Service type, NodePort, LoadBalancer và ingress route có thể expose endpoint.
- Bind 127.0.0.1 trong container chỉ giới hạn trong network namespace của container đó.

## 12. Threat scenarios: các lỗi ranh giới tin cậy thường gặp

| Tình huống | Rủi ro | Kiểm soát nên có |
| --- | --- | --- |
| Origin Nginx vẫn nhận Internet trực tiếp ngoài CDN | Bỏ qua WAF/rate limit/edge policy | Firewall origin chỉ nhận edge; xác minh IPv4 và IPv6 |
| Client tự gửi X-Forwarded-For giả | Log, ACL, rate limit hoặc app tin IP sai | Chỉ tin proxy trực tiếp được khai báo; chuẩn hóa header |
| Nginx dùng set_real_ip_from quá rộng | Client trong dải đó có thể giả client IP | Trust CIDR nhỏ, quản lý theo inventory |
| Default vhost phục vụ app nội bộ | Host lạ/IP trực tiếp có thể vào sai ứng dụng | default_server riêng, từ chối Host không khớp |
| Admin path cùng listener public | Endpoint quản trị bị dò và tấn công từ Internet | Listener/private gateway riêng, ACL và auth |
| Health/metrics endpoint public | Lộ topology, version, trạng thái dependency | Private bind, source ACL, response tối thiểu |
| Backend có public listener riêng | Client bỏ qua Nginx và auth/ACL | Firewall, private bind, mTLS/service identity |
| Dùng private IP nhưng route/NAT vẫn mở public | Nhầm địa chỉ private với tính riêng tư | Kiểm tra route, NAT, LB, firewall và port mapping |
| PROXY protocol nhận từ nguồn tùy ý | Giả mạo source address trong metadata | Network ACL và set_real_ip_from |
| Basic Auth qua HTTP không mã hóa | Credential có thể bị nghe lén | Bắt buộc TLS, quản lý credential |
| CORS được coi là access control | Non-browser client vẫn gọi endpoint | Authentication, authorization và network policy |
| Chỉ dùng allow/deny IP cho dữ liệu user | NAT/VPN/proxy làm IP không đại diện user | Xác thực user/service và authorization |
| Admin hostname chỉ ẩn trong DNS | Người biết IP/Host vẫn có thể truy cập | Listener/firewall/auth thực sự |

### 12.1. CORS không phải ranh giới mạng

CORS là cơ chế browser kiểm soát việc JavaScript từ origin này đọc response của origin khác. Nó không ngăn curl, ứng dụng native, server khác hoặc attacker tự tạo HTTP request. Không dùng CORS thay authentication, authorization, firewall hoặc ACL.

### 12.2. Ẩn thông tin không phải kiểm soát truy cập

Đổi port, đổi path, giấu hostname hoặc tắt server_tokens có thể giảm một số tín hiệu, nhưng không chứng minh endpoint đã được bảo vệ. Kiểm soát truy cập phải được xác minh bằng cách thử từ cả nguồn được phép và nguồn không được phép.

## 13. Logging và bằng chứng về quyết định truy cập

Để điều tra ranh giới truy cập, log cần phân biệt:

- Socket peer trực tiếp.
- Client address sau RealIP nếu dùng proxy tin cậy.
- Host và URI.
- Kết quả HTTP status.
- Virtual host/location hoặc request ID.
- Upstream được chọn và thời gian upstream.
- TLS protocol/SNI/client certificate status nếu cần.
- Quyết định ACL/auth ở tầng có thể ghi nhận.

Ví dụ HTTP log:

~~~nginx
http {
    log_format access_boundary
        '$time_iso8601 '
        'peer=$realip_remote_addr '
        'client=$remote_addr '
        'host=$host '
        'request="$request" '
        'status=$status '
        'request_id=$request_id '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'request_time=$request_time '
        'upstream_time=$upstream_response_time';

    access_log /var/log/nginx/access-boundary.log access_boundary;
}
~~~

Khi không dùng RealIP, **$remote_addr** là địa chỉ peer socket và **$realip_remote_addr** có thể không mang giá trị hữu ích. Khi dùng RealIP, ghi cả hai giúp phân biệt client address đã chuẩn hóa với proxy peer ban đầu.

Không log Authorization token, cookie session, password, private key hoặc dữ liệu nhạy cảm của request body. Log cũng cần retention, access control, integrity và đồng bộ thời gian phù hợp.

### 13.1. Quan sát từ nhiều lớp

Một dòng access log ở Nginx chưa đủ để chứng minh toàn bộ đường đi an toàn. Đối chiếu:

- Firewall/security group flow logs.
- Load balancer access logs.
- Nginx access/error logs.
- Application authentication/audit logs.
- Backend network logs.
- DNS và certificate inventory.
- Metrics về listener, connection và error rate.

Khi điều tra truy cập trái phép, cần xác định request đã vào qua listener nào, Host/SNI nào được chọn, RealIP đã rewrite hay chưa, location nào xử lý và backend nào nhận request.

## 14. Lab: phân biệt default vhost, public listener và internal location

Lab chạy trên loopback để người học kiểm tra routing và semantics mà không mở dịch vụ ra mạng. Nó không mô phỏng đầy đủ firewall giữa nhiều máy. Khi triển khai thật, thay loopback bằng private interface đã được cấp và kiểm thử từ một host ngoài vùng tin cậy.

### 14.1. Tạo thư mục

~~~bash
mkdir -p /tmp/nginx-access-lab/conf
mkdir -p /tmp/nginx-access-lab/private
mkdir -p /tmp/nginx-access-lab/logs
printf 'private report for internal redirect\n' > /tmp/nginx-access-lab/private/report.txt
~~~

### 14.2. Tạo upstream phát X-Accel-Redirect

Tạo file **server.js**:

~~~javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  if (req.url === "/download/report") {
    res.writeHead(200, {
      "X-Accel-Redirect": "/_private/report.txt"
    });
    res.end();
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("not found\n");
});

server.listen(18082, "127.0.0.1", () => {
  console.log("private-file app on 127.0.0.1:18082");
});
~~~

Chạy:

~~~bash
node server.js
~~~

Upstream chỉ yêu cầu Nginx chuyển hướng nội bộ tới file private. Nginx sẽ phục vụ file qua internal location.

### 14.3. Cấu hình Nginx lab

Tạo file **/tmp/nginx-access-lab/conf/nginx.conf** với nội dung đầy đủ sau:

~~~nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log notice;

events {
    worker_connections 512;
}

http {
    upstream access_lab_app {
        server 127.0.0.1:18082;
    }

    # Default server: Host không khớp sẽ bị đóng kết nối.
    server {
        listen 127.0.0.1:18080 default_server;
        server_name _;
        return 444;
    }

    # Public virtual host.
    server {
        listen 127.0.0.1:18080;
        server_name public.lab.test;

        access_log /tmp/nginx-access-lab/logs/public.log;

        location = / {
            default_type text/plain;
            return 200 "public endpoint\n";
        }

        location /download/ {
            proxy_pass http://access_lab_app;
        }

        # File private chỉ được truy cập qua internal redirect.
        location /_private/ {
            internal;
            alias /tmp/nginx-access-lab/private/;
        }
    }

    # Admin listener chỉ bind loopback của môi trường lab.
    server {
        listen 127.0.0.1:18081;
        server_name admin.lab.test;

        allow 127.0.0.1;
        deny all;

        location = / {
            default_type text/plain;
            return 200 "admin endpoint on loopback\n";
        }
    }
}
~~~

Đây là file cấu hình đầy đủ cho instance lab. Nếu đưa các server/upstream block vào file được include từ cấu hình khác, đặt chúng bên trong context http có sẵn và không lồng thêm một block http. Không dùng cấu hình lab này trên production; nó không thiết lập TLS, authentication hay firewall thật.

### 14.4. Kiểm tra cấu hình và khởi động

~~~bash
nginx -p /tmp/nginx-access-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-access-lab/ -c conf/nginx.conf
ss -lntp
~~~

Xác nhận Nginx lab chỉ nghe 127.0.0.1:18080 và 127.0.0.1:18081; Node app nghe 127.0.0.1:18082.

### 14.5. Host hợp lệ và Host không hợp lệ

Gọi virtual host hợp lệ:

~~~bash
curl -i -H 'Host: public.lab.test' http://127.0.0.1:18080/
~~~

Kỳ vọng HTTP 200 và body **public endpoint**.

Gọi Host lạ:

~~~bash
curl -i -H 'Host: unknown.lab.test' http://127.0.0.1:18080/
~~~

Kỳ vọng Nginx đóng kết nối theo hành vi 444 của default server. Client có thể báo empty reply vì 444 không phải HTTP status response thông thường.

Điều này chứng minh default server là fallback cho listener khi không có server name phù hợp.

### 14.6. Truy cập internal location trực tiếp

Gọi trực tiếp:

~~~bash
curl -i -H 'Host: public.lab.test' http://127.0.0.1:18080/_private/report.txt
~~~

Kỳ vọng 404 vì location có directive **internal**.

Gọi qua endpoint được upstream cho phép:

~~~bash
curl -i -H 'Host: public.lab.test' http://127.0.0.1:18080/download/report
~~~

Kỳ vọng Nginx xử lý header X-Accel-Redirect, chuyển nội bộ tới /_private/report.txt và trả nội dung file. Đây là luồng internal redirect; client không được quyền gọi trực tiếp location private.

### 14.7. Kiểm tra listener admin

Gọi từ cùng máy lab:

~~~bash
curl -i -H 'Host: admin.lab.test' http://127.0.0.1:18081/
~~~

Kỳ vọng HTTP 200. Vì listener chỉ bind loopback, host khác không thể kết nối trực tiếp tới cổng này qua interface mạng thông thường.

Để kiểm chứng ranh giới thật, hãy thử từ một máy khác trong mạng và xác nhận không thể mở kết nối. Trong production, thay loopback bằng địa chỉ management/private interface, giới hạn firewall/VPN/bastion và bật authentication mạnh. ACL 127.0.0.1 trong lab không đại diện cho policy production.

### 14.8. Đọc log và xác nhận listener

~~~bash
cat /tmp/nginx-access-lab/logs/public.log
ss -lntp
~~~

Đối chiếu:

- Host hợp lệ được chọn đúng public server.
- Host lạ đi vào default server.
- Direct request tới internal location bị 404.
- Request từ upstream qua X-Accel-Redirect được phục vụ nội bộ.
- Admin listener chỉ bind loopback.

### 14.9. Dọn dẹp

~~~bash
nginx -p /tmp/nginx-access-lab/ -c conf/nginx.conf -s quit
~~~

Sau khi xác nhận Nginx lab đã dừng:

- Dừng Node.js server.
- Xóa thư mục /tmp/nginx-access-lab theo chính sách môi trường.
- Kiểm tra không còn listener 18080, 18081 hoặc 18082.
- Không gửi lệnh stop tới Nginx production.

## 15. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Host lạ vào nhầm ứng dụng | Default server đang phục vụ ứng dụng hoặc thiếu default_server rõ ràng | Kiểm tra listen default_server, server_name và curl Host giả |
| Truy cập IP trực tiếp vẫn thấy website | Virtual host mặc định trả website hoặc IP route vẫn public | Test Host IP/Host lạ và kiểm tra default server |
| Admin path truy cập được từ Internet | Admin cùng public listener hoặc ACL không đúng | Kiểm tra listener, firewall, server/location và log |
| Admin hostname private nhưng vẫn public | DNS không phải access control; listener vẫn route public | Thử từ mạng ngoài, kiểm tra public IP/LB/NAT |
| Nginx ghi client IP là load balancer | Chưa cấu hình RealIP hoặc peer không nằm trong trust list | Kiểm tra $remote_addr, $realip_remote_addr và set_real_ip_from |
| Client giả X-Forwarded-For và được tin | Trust list quá rộng hoặc origin cho truy cập trực tiếp | Kiểm tra socket peer, firewall và header overwrite ở edge |
| Backend nhận nhiều địa chỉ XFF không rõ nguồn | proxy_add_x_forwarded_for giữ lại chuỗi client gửi | Chuẩn hóa header tại trust boundary và quy định parser |
| RealIP directive báo unknown | Thiếu http_realip module hoặc binary khác | Kiểm tra nginx -V và package/module |
| Tất cả client bị ACL chặn | Nginx thấy IP proxy/NAT thay vì IP mong muốn, hoặc CIDR sai | Kiểm tra peer thực, RealIP và thứ tự allow/deny |
| User nội bộ bị chặn sau VPN | VPN egress IP không nằm trong allowlist hoặc NAT thay đổi nguồn | Kiểm tra source IP ở Nginx và route VPN |
| Internal URL trả 404 khi gọi từ app | Request không đi qua luồng internal redirect hợp lệ hoặc URI sai | Kiểm tra X-Accel-Redirect, alias và internal location |
| Internal file vẫn bị lộ | Có listener/path khác phục vụ file trực tiếp hoặc backend public | Kiểm tra root/alias khác, static server, backend và filesystem permissions |
| Health check fail nhưng website hoạt động | ACL không cho LB, path/Host sai hoặc health dependency lỗi | Kiểm tra LB source, health route và application log |
| Nginx không bind private IP | IP chưa tồn tại trong namespace hoặc sai interface | Kiểm tra ip addr, container network và error log |
| IPv4 đã giới hạn nhưng IPv6 vẫn public | Listener/firewall IPv6 khác policy | Kiểm tra ss, ip6tables/nftables và IPv6 security group |
| Backend vẫn gọi được trực tiếp | Port backend public hoặc network policy mở rộng | Quét listener, firewall và service exposure |
| mTLS từ service hợp lệ thất bại | CA, chain, expiry, SAN hoặc trust store không đúng | Kiểm tra client certificate và error log TLS |
| Certificate hợp lệ nhưng service vẫn truy cập được quá rộng | TLS authentication không có authorization theo resource | Kiểm tra policy user/service và route |

### 15.1. Quy trình xác minh một endpoint

1. Xác định DNS trả địa chỉ nào từ mạng public và private.
2. Kiểm tra listener bind trên interface/port nào.
3. Kiểm tra firewall, security group, NAT, load balancer và container port mapping.
4. Gửi request với Host/SNI hợp lệ, Host/SNI lạ và IP trực tiếp.
5. Kiểm tra default virtual server và location matching.
6. Xác định socket peer và client address sau RealIP.
7. Kiểm tra allow/deny, authentication, mTLS và authorization.
8. Thử gọi backend trực tiếp từ nguồn không được phép.
9. Đối chiếu log của edge, Nginx, ứng dụng và firewall.
10. Lặp lại từ IPv4, IPv6, VPN, mạng nội bộ và một mạng bên ngoài.

## 16. Checklist thiết kế bề mặt truy cập

### Inventory và phân loại

1. Liệt kê mọi hostname, port, listener, path và protocol.
2. Phân loại endpoint public, internal, admin, health, metrics và management.
3. Ghi owner, caller, dữ liệu, hành động và authentication requirement.
4. Vẽ luồng từ client qua edge, Nginx tới backend.
5. Xác định nơi TLS kết thúc và nơi danh tính được xác thực.

### Network và listener

6. Bind public listener vào interface/port cần thiết.
7. Bind internal/admin listener vào private/management interface.
8. Kiểm tra IPv4, IPv6, NAT, port forwarding và container port publish.
9. Chặn truy cập trực tiếp tới backend không cần public.
10. Chỉ cho phép edge/load balancer tới origin nếu kiến trúc yêu cầu.
11. Tách management plane khỏi public data plane.

### Trust và identity

12. Xác định peer trực tiếp tại từng hop.
13. Chỉ tin X-Forwarded-For/Forwarded từ proxy được quản lý.
14. Dùng set_real_ip_from với CIDR chính xác.
15. Chuẩn hóa forwarded headers trước khi gửi tới backend.
16. Chỉ nhận PROXY protocol từ sender tin cậy.
17. Dùng TLS/mTLS khi yêu cầu xác thực service hoặc bảo vệ hop.
18. Không coi Host, private IP, CORS hoặc URL khó đoán là identity.

### Nginx policy

19. Cấu hình default_server riêng cho từng listener/address/port.
20. Kiểm tra Host và SNI không mong đợi.
21. Dùng allow/deny cho network ACL phù hợp.
22. Dùng internal cho location chỉ được gọi qua internal redirect.
23. Bảo vệ admin bằng network restriction và authentication mạnh.
24. Giới hạn health/metrics theo nguồn và trả dữ liệu tối thiểu.
25. Xác định authorization ở ứng dụng/gateway theo user, role và resource.

### Verification và vận hành

26. Kiểm tra nginx -t trước reload.
27. Kiểm tra listener bằng ss và route/interface bằng công cụ hệ điều hành.
28. Test từ nguồn được phép và nguồn bị từ chối.
29. Test Host/SNI hợp lệ, không hợp lệ và truy cập bằng IP.
30. Test backend trực tiếp để phát hiện đường bypass.
31. Ghi log peer gốc và client address đã chuẩn hóa.
32. Không ghi credential/token/cookie vào log.
33. Theo dõi thay đổi CIDR, certificate, DNS, LB và network policy.
34. Có quy trình thu hồi quyền và rollback listener.

~~~mermaid
flowchart TD
    A["Một endpoint mới"] --> B["Phân loại: public / internal / admin / health"]
    B --> C["Xác định caller và dữ liệu"]
    C --> D["Vẽ network path và trust boundary"]
    D --> E["Chọn listener/interface/firewall"]
    E --> F["Chọn Host/SNI và default server"]
    F --> G["Chọn ACL + authentication + authorization"]
    G --> H["Chuẩn hóa forwarded identity"]
    H --> I["Giới hạn đường tới backend"]
    I --> J["Test từ nguồn được phép và không được phép"]
    J --> K{"Có đường bypass hoặc spoof?"}
    K -->|"Có"| D
    K -->|"Không"| L["Ghi log, giám sát và vận hành"]
~~~

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Bề mặt công khai của một dịch vụ được xác định bởi những yếu tố nào?

**Câu 2.** Vì sao một hostname có chữ internal không chứng minh endpoint là private?

**Câu 3.** Phân biệt public website, internal API, admin endpoint và health endpoint.

**Câu 4.** Ranh giới tin cậy xuất hiện ở những vị trí nào trong chuỗi CDN → load balancer → Nginx → backend?

**Câu 5.** Vì sao private IP không tự bảo đảm dịch vụ không thể truy cập từ Internet?

**Câu 6.** listen 127.0.0.1 khác listen 0.0.0.0 như thế nào?

**Câu 7.** Vì sao bind 127.0.0.1 trong container chỉ giới hạn trong network namespace của container?

**Câu 8.** default_server thuộc tính của listen hay server_name?

**Câu 9.** server_name _ có ý nghĩa đặc biệt để bắt mọi hostname không?

**Câu 10.** SNI và HTTP Host khác nhau thế nào?

**Câu 11.** Vì sao không nên tin X-Forwarded-For từ client Internet?

**Câu 12.** set_real_ip_from có tác dụng gì?

**Câu 13.** real_ip_recursive on chọn địa chỉ nào trong proxy chain?

**Câu 14.** Vì sao proxy_add_x_forwarded_for không tự làm sạch header client gửi?

**Câu 15.** Khi TLS kết thúc ở load balancer, vì sao $scheme tại Nginx có thể là http?

**Câu 16.** PROXY protocol có tự xác thực sender không?

**Câu 17.** allow/deny theo IP khác authentication và authorization thế nào?

**Câu 18.** internal location bảo vệ nội dung theo cách nào và giới hạn ra sao?

**Câu 19.** satisfy any có thể tạo rủi ro gì khi kết hợp IP ACL và Basic Auth?

**Câu 20.** mTLS xác minh điều gì và không tự quyết định điều gì?

**Câu 21.** Vì sao health/metrics endpoint cần được giới hạn nguồn?

**Câu 22.** Vì sao CORS không thay thế authentication?

**Câu 23.** Làm thế nào kiểm tra backend có thể bị gọi trực tiếp để bỏ qua Nginx?

**Câu 24.** Khi Nginx ghi địa chỉ load balancer thay vì client, cần kiểm tra những gì?

### Đáp án tham khảo

1. Các địa chỉ/port có thể kết nối, route, listener, NAT/LB, firewall và endpoint thực tế có thể truy cập từ ngoài.
2. DNS name chỉ là tên; listener, routing và firewall mới quyết định khả năng truy cập.
3. Public dành cho người dùng bên ngoài; internal dành cho workload được phép; admin dành cho management identity; health dành cho LB/orchestrator.
4. Tại mỗi proxy hop, TLS termination, network boundary, metadata forwarding và service-to-service connection.
5. Vì private service vẫn có thể được NAT, publish qua LB/ingress hoặc route từ một interface public.
6. 127.0.0.1 chỉ nhận loopback trong namespace; 0.0.0.0 nhận trên mọi interface IPv4 phù hợp.
7. Mỗi container có network namespace riêng, nên loopback của nó không phải loopback của host hoặc container khác.
8. default_server là thuộc tính của listen directive cho một address/port.
9. Không. Dấu gạch dưới chỉ là một server name; default_server mới xác định server mặc định.
10. SNI nằm trong TLS ClientHello; Host nằm trong HTTP request sau TLS handshake.
11. Client có thể tự tạo header để giả địa chỉ, gây sai log, ACL, rate limit hoặc policy ứng dụng.
12. Khai báo peer được tin cậy để gửi địa chỉ thay thế cho RealIP module.
13. Với recursive on, Nginx loại các proxy được tin từ phải sang trái và chọn địa chỉ không tin cậy cuối cùng theo chuỗi.
14. Nó nối header có sẵn với remote_addr, nên giá trị giả do client gửi có thể còn ở đầu chuỗi.
15. Vì Nginx nhận hop HTTP sau khi LB đã giải mã TLS; scheme của kết nối trực tiếp tới Nginx là http.
16. Không. Header metadata không có xác thực sender tích hợp; cần network trust và allowlist sender.
17. ACL cho phép/chặn theo network address; authentication xác minh identity; authorization quyết định identity được làm gì.
18. Client gọi trực tiếp location bị 404; internal redirect hợp lệ có thể dùng nó. Nó không thay firewall hoặc bảo vệ đường truy cập khác.
19. Nếu một trong hai điều kiện đủ cho phép, client có thể đi qua bằng ACL hoặc credential dù điều kiện còn lại không đạt.
20. mTLS xác minh client sở hữu certificate được CA tin cấp; authorization theo role/resource vẫn cần policy riêng.
21. Vì chúng có thể tiết lộ topology, version, dependency và trạng thái vận hành.
22. CORS chủ yếu giới hạn browser đọc response cross-origin; client non-browser vẫn có thể gửi request.
23. Kiểm tra listener, firewall, NAT, container port publish và thử kết nối backend từ mạng không được phép.
24. Kiểm tra RealIP module, trusted proxy CIDR, real_ip_header, real_ip_recursive, peer socket và firewall.

## 18. Tài liệu tham khảo

- [Nginx HTTP RealIP module](https://nginx.org/en/docs/http/ngx_http_realip_module.html) — set_real_ip_from, real_ip_header, real_ip_recursive và địa chỉ peer ban đầu.
- [Nginx HTTP access module](https://nginx.org/en/docs/http/ngx_http_access_module.html) — allow/deny, thứ tự rule và kế thừa.
- [Nginx server names](https://nginx.org/en/docs/http/server_names.html) — chọn virtual server, default_server, Host và SNI.
- [Nginx HTTP core module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — internal location và các luồng internal redirect.
- [Nginx HTTP SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html) — TLS listener, client certificate và ssl_reject_handshake.
- [Nginx HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — proxy_set_header và X-Forwarded-For.
- [Nginx Stream RealIP module](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html) — trust boundary cho PROXY protocol trong Stream.
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918) — địa chỉ IPv4 private.
- [RFC 7239](https://www.rfc-editor.org/rfc/rfc7239) — Forwarded HTTP extension.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — tham khảo các yêu cầu xác thực, authorization và kiểm soát truy cập ứng dụng.

**Kết luận:** xác định bề mặt truy cập bằng đường mạng thực tế, listener, hostname, caller và dữ liệu mà endpoint xử lý. Tách public, internal và management bằng network path và listener; dùng default server để xử lý Host/SNI ngoài dự kiến; chỉ tin forwarded headers hoặc PROXY protocol từ proxy đã xác thực ở network boundary; bảo vệ backend khỏi đường truy cập trực tiếp. ACL, authentication, authorization, mTLS và internal location giải quyết các lớp khác nhau, nên cần kết hợp đúng vai trò và kiểm chứng từ cả nguồn được phép lẫn nguồn không được phép.
