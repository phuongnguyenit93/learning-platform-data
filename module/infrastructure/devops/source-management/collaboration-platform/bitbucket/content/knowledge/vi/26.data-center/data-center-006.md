# Thiết lập base URL, reverse proxy, TLS và SSH

Khi triển khai **Bitbucket Data Center** trong mạng doanh nghiệp, người dùng thường truy cập qua một hostname chung như `https://bitbucket.example.com`, trong khi ứng dụng chạy trên một hoặc nhiều node nội bộ ở cổng riêng. Để URL, redirect, email notification, liên kết tích hợp và Git clone hoạt động chính xác, quản trị viên cần cấu hình đồng bộ **Base URL**, **reverse proxy/load balancer**, **TLS/HTTPS** và **SSH base URL**.

Bốn cấu hình này có liên quan nhưng không thay thế nhau. Base URL xác định địa chỉ web công khai mà Bitbucket dùng để tạo liên kết. Reverse proxy chuyển tiếp HTTP(S) từ client tới Tomcat và thông báo cho Bitbucket biết hostname, scheme, port bên ngoài. TLS bảo vệ đường truyền web; TLS có thể kết thúc tại proxy hoặc được cấu hình trực tiếp trên Tomcat. SSH là kênh Git riêng, có cổng, hostname và cơ chế cân bằng tải riêng.

Bài học thuộc chương **Data Center** của mô-đun **COLLABORATION_BITBUCKET**: tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; áp dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm. Trong môi trường Data Center, cấu hình mạng đúng giúp các nhóm truy cập repository ổn định, review thay đổi và thực hiện Git operations qua HTTP(S) hoặc SSH.

> **Phạm vi:** Bài tập trung vào **Bitbucket Data Center tự quản lý (self-managed)**, không dùng cấu hình của Bitbucket Cloud. Hostname, IP, project key và repository trong ví dụ là giả lập. Thuộc tính và giao diện có thể thay đổi theo phiên bản; đối chiếu tài liệu đúng phiên bản trước khi áp dụng. Ví dụ cấu hình chỉ để minh họa luồng, cần thay thông số, kiểm tra cú pháp và thử trên staging trước khi đưa vào production.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của **Bitbucket Base URL**, **context path**, **reverse proxy**, **load balancer**, **TLS certificate** và **SSH base URL**.
2. Phân biệt cổng web mặc định của Bitbucket với cổng SSH dùng cho Git.
3. Đặt Base URL khớp hostname, scheme, port và context path mà người dùng thực sự truy cập.
4. Cấu hình thuộc tính proxy của Bitbucket trong `shared/bitbucket.properties`.
5. Phân biệt TLS termination tại reverse proxy với HTTPS trực tiếp hoặc TLS giữa proxy và Tomcat.
6. Cấu hình reverse proxy để chuyển tiếp đúng request, host, scheme và địa chỉ client.
7. Hiểu yêu cầu HTTP mode, TCP mode và session affinity khi dùng load balancer cho Bitbucket Data Center cluster.
8. Bật SSH access, chọn SSH port và SSH base URL đúng với port forwarding/load balancer.
9. Kiểm tra chứng thư TLS, redirect, URL trong email, Git clone/fetch/push và SSH host key.
10. Chẩn đoán redirect loop, URL nội bộ bị lộ, 404 do context path, lỗi TLS, 413 khi push Git và SSH timeout.

## 2. Mô hình truy cập và các địa chỉ cần phân biệt

Một triển khai Bitbucket Data Center thường có client, load balancer/reverse proxy và một hoặc nhiều application nodes:

~~~mermaid
flowchart LR
    U["Browser / Git client"]
    LB["Load balancer / reverse proxy"]
    N1["Bitbucket node 1<br/>HTTP 7990 / SSH 7999"]
    N2["Bitbucket node 2<br/>HTTP 7990 / SSH 7999"]
    U -->|"HTTPS 443"| LB
    U -->|"SSH TCP 7999"| LB
    LB -->|"HTTP mode + sticky session"| N1
    LB -->|"HTTP mode + sticky session"| N2
    LB -->|"TCP mode"| N1
    LB -->|"TCP mode"| N2
~~~

Sơ đồ mô tả hai luồng web và SSH. Với Data Center cluster, load balancer cần hỗ trợ **HTTP mode cho web**, **TCP mode cho SSH** và **session affinity** để một phiên web tiếp tục đi đến đúng node.

### 2.1. Bốn địa chỉ khác nhau

| Khái niệm | Ví dụ | Dùng cho |
| --- | --- | --- |
| **Base URL** | `https://bitbucket.example.com` | URL web công khai, liên kết trong email và URL được Bitbucket sinh ra. |
| **Context path** | `/bitbucket` | Đường dẫn ứng dụng khi không chạy ở root hostname. |
| **Proxy/backend address** | `http://10.0.10.11:7990` | Địa chỉ nội bộ mà proxy chuyển request đến. |
| **SSH base URL** | `ssh://git@bitbucket.example.com:7999` | Host và port được dùng để tạo Git clone URL qua SSH. |

**Base URL không phải địa chỉ backend.** Người dùng không nên nhận URL nội bộ như `http://bb-node-01:7990` nếu điểm truy cập chuẩn là `https://bitbucket.example.com`.

**SSH base URL không phải Base URL web.** Web có thể dùng HTTPS 443 trong khi Git SSH dùng TCP 7999. Đổi context path của web cũng không tự thêm context path vào SSH clone URL.

### 2.2. Các cổng thường gặp

| Thành phần | Cổng mặc định/thường gặp | Ý nghĩa |
| --- | ---: | --- |
| Bitbucket HTTP connector | `7990` | Tomcat nhận HTTP từ proxy hoặc mạng nội bộ. |
| Bitbucket SSH | `7999` | Embedded SSH server nhận Git operations. |
| HTTPS public endpoint | `443` | Người dùng truy cập qua TLS termination tại proxy/LB. |
| HTTP public endpoint | `80` | Thường chỉ dùng redirect sang HTTPS. |
| Hazelcast cluster communication | `5701` mặc định | Giao tiếp nội bộ giữa cluster nodes; không công khai ra Internet. |

Các cổng có thể thay đổi theo triển khai. Mở firewall đúng nguồn/đích và đúng protocol; không công khai cổng nội bộ chỉ vì nó là giá trị mặc định.

## 3. Bitbucket Base URL

**Base URL** là URL gốc của Bitbucket Data Center. Bitbucket dùng URL này để tạo những liên kết không được sinh trực tiếp từ một web request, ví dụ URL trong email notification. Vì vậy Base URL phải trùng với địa chỉ mà người dùng và hệ thống tích hợp sử dụng.

Ví dụ:

~~~text
https://bitbucket.example.com
~~~

Nếu Bitbucket được publish dưới context path:

~~~text
https://tools.example.com/bitbucket
~~~

### 3.1. Đặt Base URL trong giao diện quản trị

Theo hướng dẫn Atlassian:

1. Đăng nhập Bitbucket bằng tài khoản **System admin**.
2. Mở **Administration → Settings → Server settings**.
3. Tìm trường **Base URL**.
4. Nhập URL công khai đầy đủ.
5. Chọn **Save**.
6. Kiểm tra trang được mở qua hostname công khai và các liên kết do Bitbucket sinh ra.

Ví dụ với hostname công khai:

~~~text
https://bitbucket.example.com
~~~

Nếu public endpoint dùng port khác 443, URL phải có port:

~~~text
https://bitbucket.example.com:8443
~~~

Nếu có context path:

~~~text
https://tools.example.com/bitbucket
~~~

**Không nhập URL nội bộ của Tomcat** vào trường Base URL khi người dùng truy cập qua proxy. Base URL sai có thể khiến email, link PR, clone URL hoặc Application Links trỏ về hostname/port không thể truy cập.

### 3.2. Những hệ thống phụ thuộc Base URL

Sau khi thay Base URL, kiểm tra:
- Email notification gửi từ Bitbucket.
- Link repository, branch, commit, pull request.
- Clone URL được hiển thị trong giao diện.
- Application Links và tích hợp với Jira.
- Webhook consumers hoặc automation lưu URL cũ.
- Bookmark, reverse proxy route, DNS và chứng thư TLS.
- Tài liệu nội bộ, CI scripts, developer remotes và API clients.

Nếu Application Links đã được tạo trước khi đổi URL hoặc context path, có thể cần cập nhật hoặc thiết lập lại theo tài liệu tích hợp tương ứng.

## 4. Context path

Context path là phần đường dẫn đứng sau hostname, ví dụ `/bitbucket`. Nó hữu ích khi:
- Bitbucket dùng chung hostname với ứng dụng web khác.
- Reverse proxy publish Bitbucket ở một đường dẫn riêng.
- Tổ chức muốn giữ nhiều ứng dụng sau một domain chung.

### 4.1. Đổi context path

Theo tài liệu Bitbucket Data Center:

1. Xác định Bitbucket home directory và backup file cấu hình hiện tại.
2. Dừng Bitbucket theo quy trình vận hành của phiên bản đang dùng.
3. Mở `shared/bitbucket.properties` trong Bitbucket home.
4. Thêm hoặc cập nhật:

~~~properties
server.context-path=/bitbucket
~~~

5. Lưu file và khởi động Bitbucket.
6. Mở **Administration → Settings → Server settings**.
7. Cập nhật Base URL, thêm context path:

~~~text
https://bitbucket.example.com/bitbucket
~~~

8. Cập nhật reverse proxy để route đúng đường dẫn `/bitbucket`.
9. Kiểm tra URL đăng nhập, repository, PR, email và Application Links.

Thay đổi context path cần **restart Bitbucket**. Trong cluster, thực hiện theo quy trình restart/rolling restart được hỗ trợ cho phiên bản và kiến trúc cụ thể; không tự sửa riêng từng node theo cách làm cấu hình không đồng nhất.

### 4.2. Những điểm phải khớp

| Nơi cấu hình | Giá trị mẫu |
| --- | --- |
| `server.context-path` | `/bitbucket` |
| Bitbucket Base URL | `https://bitbucket.example.com/bitbucket` |
| Reverse proxy location | Route `/bitbucket/` đến đúng backend context path |
| Người dùng | Truy cập `https://bitbucket.example.com/bitbucket` |

Nếu proxy strip prefix nhưng Bitbucket vẫn mong đợi context path, hoặc proxy thêm prefix lần thứ hai, có thể phát sinh 404, redirect sai hoặc tài nguyên giao diện không tải.

**SSH không dùng context path của web.** SSH clone URL vẫn theo host/port SSH đã cấu hình, không tự thêm `/bitbucket`.

## 5. Reverse proxy và các thuộc tính Tomcat connector

Reverse proxy nhận kết nối từ client, sau đó chuyển tiếp request đến Bitbucket. Ví dụ:
- Client truy cập `https://bitbucket.example.com`.
- Nginx lắng nghe HTTPS trên 443.
- Nginx chuyển request qua HTTP nội bộ đến Bitbucket trên 7990.
- Bitbucket cần biết client ban đầu đã truy cập qua HTTPS và hostname công khai là `bitbucket.example.com`.

Nếu Tomcat chỉ nhìn thấy kết nối HTTP từ Nginx, nó có thể tạo redirect hoặc absolute URL với scheme `http` và hostname nội bộ. Các thuộc tính proxy giúp Bitbucket dựng URL bên ngoài chính xác.

### 5.1. Các thuộc tính thường dùng

Trong `shared/bitbucket.properties`:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `server.port` | Cổng Tomcat/Bitbucket lắng nghe, mặc định thường là 7990. |
| `server.proxy-name` | Hostname public mà reverse proxy phục vụ. |
| `server.proxy-port` | Port public của proxy, thường là 443 khi HTTPS chuẩn. |
| `server.scheme` | Scheme bên ngoài mà connector cần thể hiện, HTTP hoặc HTTPS. |
| `server.secure` | Cho Bitbucket biết connector được xem là secure; hữu ích khi TLS kết thúc ở proxy. |
| `server.require-ssl` | Yêu cầu SSL và chuyển hướng kết nối không an toàn sang redirect port. |
| `server.redirect-port` | Port dùng khi redirect từ non-SSL sang SSL. |
| `server.context-path` | Context path của ứng dụng, nếu không publish ở root. |

**Phân biệt quan trọng:** `server.secure=true` **không bật SSL/TLS trên Tomcat**. Thuộc tính này đánh dấu connector là secure, chẳng hạn khi TLS đã được kết thúc tại reverse proxy. SSL trên connector Tomcat được điều khiển bằng `server.ssl.enabled` cùng cấu hình keystore/truststore liên quan.

### 5.2. Ví dụ reverse proxy kết thúc TLS

Giả sử:
- Public URL: `https://bitbucket.example.com/bitbucket`.
- Nginx nhận HTTPS trên 443.
- Bitbucket lắng nghe HTTP nội bộ trên 7990.
- Bitbucket được cấu hình context path `/bitbucket`.

Ví dụ thuộc tính trong `shared/bitbucket.properties`:

~~~properties
server.port=7990
server.proxy-name=bitbucket.example.com
server.proxy-port=443
server.scheme=https
server.secure=true
server.require-ssl=true
server.context-path=/bitbucket
~~~

Ý nghĩa:
- `server.proxy-name` và `server.proxy-port` mô tả host/port public.
- `server.scheme=https` giúp Bitbucket tạo URL theo HTTPS.
- `server.secure=true` cho biết request bên ngoài được xem là secure dù proxy chuyển HTTP nội bộ.
- `server.require-ssl=true` yêu cầu kết nối không an toàn được redirect theo cấu hình redirect port.
- `server.context-path` khớp đường dẫn public.

Trong một số phiên bản, `server.scheme` có thể mặc định thành HTTPS khi `server.secure=true`. Đối chiếu configuration properties của phiên bản triển khai; không sao chép mọi thuộc tính vào file nếu không cần.

Các thay đổi trong `bitbucket.properties` cần **restart Bitbucket** để có hiệu lực.

### 5.3. Ví dụ Nginx reverse proxy

Đây là cấu hình minh họa cho Nginx; thay hostname, đường dẫn chứng thư và backend theo môi trường thực:

~~~nginx
server {
    listen 443 ssl;
    server_name bitbucket.example.com;

    ssl_certificate     /etc/nginx/tls/bitbucket-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/bitbucket-private.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    # Kiểm soát giới hạn upload theo nhu cầu Git push và policy.
    # Atlassian có ví dụ client_max_body_size 0 cho các push lớn.
    client_max_body_size 0;

    location /bitbucket/ {
        proxy_pass http://127.0.0.1:7990/bitbucket/;
        proxy_http_version 1.1;

        proxy_set_header Host               $host;
        proxy_set_header X-Forwarded-Host   $host;
        proxy_set_header X-Forwarded-Server $host;
        proxy_set_header X-Forwarded-For    $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP          $remote_addr;
        proxy_set_header X-Forwarded-Proto  $scheme;
        proxy_set_header X-Forwarded-Port   $server_port;

        proxy_redirect off;
        proxy_read_timeout 3600;
        proxy_send_timeout 3600;
    }
}
~~~

Lưu ý khi áp dụng:
- Chọn cấu hình `proxy_pass` khớp chính xác với context path. Cách xử lý dấu slash cuối URL có thể làm thay đổi URI được chuyển tiếp.
- Nếu public path là root, điều chỉnh `location` và `proxy_pass` tương ứng, đồng thời bỏ `server.context-path` nếu không cần.
- Chỉ tin các forwarded headers từ proxy/LB được kiểm soát. Chặn truy cập trực tiếp từ client vào backend để người dùng không tự giả mạo header.
- TLS certificate và private key phải được bảo vệ quyền đọc, có quy trình gia hạn và thay thế.
- Atlassian có ví dụ đặt `client_max_body_size 0` để tránh lỗi Git push với chunked body lớn. Trong production, đánh giá giới hạn upload, timeout và kiểm soát tài nguyên thay vì áp dụng giới hạn vô hạn mà không xem xét rủi ro.
- Kiểm tra cấu hình Nginx trước khi reload:

~~~bash
nginx -t
nginx -s reload
~~~

Không reload proxy trước khi xác nhận cấu hình hợp lệ và backend sẵn sàng.

## 6. TLS: chọn đúng mô hình bảo vệ

TLS bảo vệ dữ liệu truyền giữa Git developer/browser và Bitbucket. Có ba mô hình thường gặp.

### 6.1. TLS termination tại reverse proxy/load balancer

~~~mermaid
flowchart LR
    C["Browser / Git over HTTPS"]
    P["Reverse proxy<br/>TLS certificate"]
    B["Bitbucket Tomcat<br/>HTTP nội bộ"]
    C -->|"HTTPS"| P
    P -->|"HTTP trong mạng tin cậy"| B
~~~

- Client kết nối HTTPS đến proxy.
- Proxy giữ certificate/private key và giải mã TLS.
- Proxy chuyển request bằng HTTP đến Bitbucket.
- Bitbucket được cấu hình các thuộc tính proxy như `server.proxy-name`, `server.proxy-port`, `server.secure` và `server.scheme`.

Atlassian khuyến nghị mô hình terminate SSL tại load balancer và dùng HTTP từ load balancer đến application nodes trong một mạng nội bộ được bảo vệ, vì đây là kiến trúc thường phù hợp cho Data Center. Điều đó **không có nghĩa** có thể để backend mở cho toàn mạng: giới hạn firewall để chỉ proxy/LB được kết nối vào cổng HTTP nội bộ.

### 6.2. TLS trực tiếp trên Tomcat

Bitbucket có thể nhận HTTPS trực tiếp bằng connector Tomcat. Khi đó cần:
- Certificate và private key hợp lệ.
- Keystore được tạo/import đúng định dạng.
- `server.ssl.enabled=true`.
- Đường dẫn keystore, key alias và mật khẩu được cấu hình phù hợp.
- Base URL dùng `https://` và port thực tế.
- Firewall mở đúng HTTPS connector, không phơi HTTP không cần thiết.

Một số thuộc tính thường gặp:

~~~properties
server.ssl.enabled=true
server.ssl.key-store=/var/atlassian/application-data/bitbucket/shared/config/ssl-keystore
server.ssl.key-store-password=<SECRET_FROM_SECURE_CONFIGURATION>
server.ssl.key-alias=tomcat
~~~

Đây là ví dụ thuộc tính, không phải file hoàn chỉnh. Bảo vệ keystore và mật khẩu bằng quyền filesystem, secret-management policy và quy trình rotation. Không commit keystore, private key hoặc mật khẩu vào Git.

### 6.3. TLS từ proxy tới Tomcat (re-encryption)

Nếu policy yêu cầu mã hóa cả hai chặng:
- Client → proxy: HTTPS.
- Proxy → Bitbucket: HTTPS.
- Proxy phải tin certificate backend và xác minh hostname/CA.
- Bitbucket Tomcat phải bật SSL và phục vụ certificate hợp lệ cho hostname nội bộ.
- Health checks, proxy upstream và firewall phải được cập nhật.

Không chỉ đặt `server.secure=true` rồi cho rằng chặng proxy-to-Tomcat đã mã hóa. Thuộc tính này không thay thế cấu hình SSL connector.

### 6.4. Chọn mô hình theo yêu cầu

| Mô hình | Certificate nằm ở đâu? | Proxy/backend | Khi phù hợp |
| --- | --- | --- | --- |
| TLS termination | Proxy/LB | HTTP trong mạng nội bộ được giới hạn | Mô hình phổ biến cho Data Center |
| Direct Tomcat TLS | Tomcat keystore | Client kết nối trực tiếp HTTPS | Triển khai nhỏ hoặc không dùng reverse proxy |
| Re-encryption | Proxy và Tomcat | HTTPS cả hai chặng | Chính sách yêu cầu mã hóa end-to-end |

### 6.5. Kiểm tra certificate

Certificate public cần:
- SAN chứa hostname public mà người dùng truy cập.
- Chuỗi intermediate/full chain đầy đủ.
- Thời hạn còn hiệu lực.
- Issuer được client tin cậy.
- Private key khớp certificate và không bị đọc bởi user không cần thiết.

Kiểm tra TLS endpoint:

~~~bash
openssl s_client -connect bitbucket.example.com:443 \
  -servername bitbucket.example.com -showcerts
~~~

Có thể dùng browser hoặc công cụ TLS scanner được phê duyệt để xác nhận chain, hostname, expiry và protocol. Không bỏ qua lỗi certificate bằng cách tắt xác minh TLS trong Git client.

## 7. Load balancer cho Bitbucket Data Center

Trong kiến trúc cluster, load balancer phải hỗ trợ cả web traffic và SSH traffic. Atlassian nêu các yêu cầu:
- **HTTP mode** cho web.
- **TCP mode** cho SSH.
- **Session affinity (sticky sessions)** để các request của cùng phiên web tiếp tục đến cùng node.
- Health checks để ngừng gửi request đến node không khỏe.

### 7.1. Luồng và cổng tham khảo

| Luồng | Listener phía LB | Backend node | Mode |
| --- | ---: | ---: | --- |
| HTTP (nếu dùng redirect) | 80 | 7990 | HTTP |
| HTTPS web sau TLS termination | 443 | 7990 | HTTP |
| Git SSH | 7999 | 7999 | TCP |
| Hazelcast giữa nodes | Không public | 5701 mặc định | Nội bộ cluster |

Không dùng Apache HTTP proxy để cân bằng TCP SSH nếu giải pháp không hỗ trợ TCP mode. Chọn load balancer phù hợp, ví dụ HAProxy hoặc thiết bị mạng doanh nghiệp có hỗ trợ TCP.

### 7.2. Session affinity

Bitbucket Data Center yêu cầu load balancer duy trì session affinity. Atlassian hướng dẫn dùng cookie `BITBUCKETSESSIONID` để gắn các request web của một người dùng với cùng node.

Nếu sticky session không hoạt động:
- Người dùng có thể bị logout bất thường.
- Thông tin trong web session có thể bị mất.
- Một số thao tác nhiều bước không ổn định dù node riêng lẻ vẫn trả HTTP 200.

Kiểm tra cấu hình cookie và thử login, mở repository, tạo PR, chuyển trang nhiều lần qua LB.

### 7.3. Health check

Atlassian hướng dẫn health check node bằng HTTP GET:

~~~text
http://<bitbucket-node>:7990/status
~~~

Endpoint trả:
- `200 OK` khi node sẵn sàng.
- `500 Internal Server Error` khi node không sẵn sàng.

LB chỉ nên gửi traffic tới node trả trạng thái healthy theo chính sách. Thực hiện health check trực tiếp tới node nội bộ, không dùng endpoint public làm bằng chứng duy nhất cho từng node.

### 7.4. Mẫu HAProxy cho SSH TCP

Đoạn minh họa dưới đây cho thấy SSH cần TCP mode:

~~~haproxy
frontend bitbucket_ssh
    bind *:7999
    mode tcp
    default_backend bitbucket_ssh_nodes

backend bitbucket_ssh_nodes
    mode tcp
    balance roundrobin
    server bb-node-01 10.0.10.11:7999 check
    server bb-node-02 10.0.10.12:7999 check
~~~

Đây là skeleton để hiểu cấu trúc, chưa phải cấu hình HAProxy production hoàn chỉnh. Bổ sung timeouts, logging, health checks, network policies và thông số theo hướng dẫn load balancer đang dùng. Không thêm node vào pool trước khi SSH server trên node đó đã hoạt động và có thể truy cập nội bộ.

## 8. Bật SSH access cho Git repositories

SSH cho phép người dùng thêm public key vào tài khoản Bitbucket và dùng private key tương ứng để clone/fetch/push Git. Đây là luồng riêng với HTTPS web UI.

### 8.1. Bật SSH trong Server settings

1. Đăng nhập Bitbucket bằng tài khoản quản trị.
2. Mở **Administration → Settings → Server settings**.
3. Tìm phần SSH.
4. Bật **SSH enabled**.
5. Đặt **SSH port**.
6. Đặt **SSH base URL** theo host/port mà developer sẽ truy cập.
7. Chọn **Save**.
8. Xác nhận ứng dụng **Bitbucket Server - SSH** đang được bật nếu tùy chọn không xuất hiện.

Trong Data Center, cần có load balancer được cấu hình cho SSH; chỉ bật SSH trên application node chưa đủ để người dùng truy cập qua hostname công khai.

### 8.2. Port SSH mặc định

Bitbucket Data Center thường lắng nghe SSH trên cổng `7999`. Ví dụ clone URL:

~~~text
ssh://git@bitbucket.example.com:7999/PROJ/payments-api.git
~~~

Nếu load balancer forward public port 22 đến backend 7999, URL có thể không cần port:

~~~text
ssh://git@bitbucket.example.com/PROJ/payments-api.git
~~~

Nếu dùng port không chuẩn, SSH base URL nên bắt đầu bằng `ssh://`. Nếu dùng cú pháp SCP-like `git@host:path`, Git có thể hiểu phần port/path không như mong muốn vì cú pháp đó không thể hiện port theo cách URL thông thường.

### 8.3. SSH base URL sau reverse proxy

Có ba trường hợp:

| Kiến trúc | SSH base URL nên trỏ tới |
| --- | --- |
| Client kết nối trực tiếp tới node SSH | Host/port SSH của node |
| Load balancer forward port 22 tới node 7999 | Host public của LB, không cần ghi port nếu public port là 22 |
| Load balancer public port 7999 tới backend 7999 | Host public của LB và port 7999 |

Nếu reverse proxy HTTP chạy trên máy riêng và không chuyển tiếp TCP SSH, SSH **không tự xuất hiện** trên host reverse proxy đó. Trong Data Center cluster, cấu hình load balancer TCP để đưa SSH đến các node.

### 8.4. SSH properties

Tài liệu Bitbucket Data Center 11.0 liệt kê các thuộc tính:

~~~properties
plugin.ssh.port=7999
plugin.ssh.baseurl=ssh://bitbucket.example.com:7999
~~~

- `plugin.ssh.port` là cổng SSH mà ứng dụng lắng nghe, mặc định 7999.
- `plugin.ssh.baseurl` là URL dùng để tạo SSH clone URL.
- Port listener và port trong base URL không bắt buộc phải giống nhau nếu có port forwarding.
- Nếu SSH port/base URL được thay đổi trong **global Server settings**, giá trị tương ứng trong properties file không còn được sử dụng.

Vì vậy chọn **một nơi quản lý cấu hình có chủ đích**, tránh để admin UI và file properties mang giá trị khác nhau rồi khó xác định giá trị có hiệu lực.

### 8.5. SSH keys

Mỗi user cần thêm public key của mình vào tài khoản Bitbucket:
1. Tạo key pair trên máy cá nhân hoặc key-management environment được phê duyệt.
2. Lưu private key ở vị trí bảo vệ, không gửi cho admin hoặc commit vào repository.
3. Thêm public key vào Bitbucket account.
4. Kiểm tra fingerprint của SSH host key với nguồn tin cậy do admin cung cấp.
5. Kiểm tra Git operation trên một repository được phép.

Tài liệu Bitbucket Data Center 11.0 liệt kê các loại key hỗ trợ như ED25519, RSA2, ECDSA, ED25519-SK và ECDSA-SK; DSA được liệt kê nhưng không được Atlassian khuyến nghị. Chọn thuật toán tương thích với client và policy bảo mật của tổ chức.

### 8.6. SSH server không phải shell của máy chủ

Bitbucket sử dụng embedded SSH server để phục vụ Git. SSH server này không phải OpenSSH login vào operating system. Các lệnh được hỗ trợ giới hạn cho Git hosting như:
- `git upload-pack` cho fetch/clone.
- `git receive-pack` cho push.
- `git archive-pack`.
- `whoami` theo triển khai Bitbucket.

Người dùng **không thể mở shell tùy ý** trên máy Bitbucket qua SSH Git endpoint. Đây là ranh giới bảo mật có chủ đích.

## 9. Kiểm tra sau cấu hình

Sau khi đặt Base URL, proxy, TLS và SSH, kiểm tra từng luồng độc lập.

### 9.1. Kiểm tra web

1. Mở URL public trong browser.
2. Xác nhận không có redirect sang hostname/port nội bộ.
3. Xác nhận browser không cảnh báo certificate.
4. Login/logout và điều hướng giữa project/repository/PR.
5. Mở static assets và trang repository; không có lỗi 404 do context path.
6. Kiểm tra email notification chứa URL public đúng.
7. Kiểm tra Application Links với Jira và các integrations.
8. Kiểm tra HTTP được redirect sang HTTPS nếu policy yêu cầu.
9. Xác nhận direct access vào backend connector bị firewall chặn từ client networks.

Có thể kiểm tra response header/status bằng:

~~~bash
curl -I https://bitbucket.example.com/bitbucket/
~~~

Không dùng tùy chọn bỏ qua certificate validation để che lỗi TLS trong bài nghiệm thu.

### 9.2. Kiểm tra certificate/TLS

~~~bash
openssl s_client -connect bitbucket.example.com:443 \
  -servername bitbucket.example.com -verify_return_error
~~~

Xác minh:
- Certificate SAN khớp hostname.
- Chain xác minh thành công.
- Chứng thư còn hạn.
- TLS protocol/cipher phù hợp security baseline.
- Gia hạn certificate không làm mất private key hoặc khiến proxy không reload được.

### 9.3. Kiểm tra health của từng node

~~~bash
curl -i http://10.0.10.11:7990/status
curl -i http://10.0.10.12:7990/status
~~~

Thực hiện từ mạng quản trị/LB được phép. Kết quả mong đợi là 200 khi node sẵn sàng. Nếu node trả 500, không đưa node vào pool cho tới khi điều tra xong.

### 9.4. Kiểm tra SSH

Kiểm tra kết nối:

~~~bash
ssh -T -p 7999 git@bitbucket.example.com
~~~

Sau khi xác minh host key và user SSH key, thử đọc refs:

~~~bash
git ls-remote ssh://git@bitbucket.example.com:7999/PROJ/payments-api.git
~~~

Tiếp theo clone một repository test:

~~~bash
git clone ssh://git@bitbucket.example.com:7999/PROJ/payments-api.git
~~~

Và push một branch thử nếu tài khoản có quyền Write:

~~~bash
git switch -c test/ssh-connectivity
git push -u origin test/ssh-connectivity
~~~

Nếu SSH đã xác thực nhưng clone/push bị từ chối, kiểm tra **repository permissions** và branch restrictions. Không kết luận đó là lỗi mạng chỉ dựa trên một thông báo permission denied.

## 10. Quy trình triển khai thay đổi trong production

Thay đổi Base URL hoặc reverse proxy ảnh hưởng tới toàn bộ người dùng và các hệ thống tích hợp. Thực hiện theo change window đã duyệt.

### 10.1. Chuẩn bị

- Xác định URL public mới, DNS, context path và cổng.
- Kiểm tra certificate, SAN, full chain và thời hạn.
- Ghi lại Base URL, context path, proxy properties, SSH port/base URL hiện tại.
- Backup file `shared/bitbucket.properties` và cấu hình proxy/LB.
- Liệt kê Application Links, webhooks, CI remotes và integrations dùng URL cũ.
- Kiểm tra firewall, backend ports, LB health checks và SSH TCP route.
- Xác định phương án rollback và người phê duyệt.

### 10.2. Thực hiện

1. Cài certificate và cấu hình TLS tại proxy/LB hoặc Tomcat theo mô hình đã chọn.
2. Cấu hình proxy route và forwarded headers.
3. Cập nhật các proxy properties trong shared home.
4. Nếu đổi context path, cập nhật `server.context-path` và route tương ứng.
5. Restart Bitbucket theo quy trình của phiên bản; trong cluster thực hiện thứ tự/rolling restart được hỗ trợ.
6. Cập nhật Base URL trong **Server settings**.
7. Cập nhật SSH enabled, port và SSH base URL.
8. Cấu hình load balancer HTTP/TCP và sticky sessions.
9. Chạy health checks và kiểm tra các URL web/SSH.
10. Cập nhật Application Links/integrations cần URL mới.
11. Thử clone/fetch/push và PR workflow bằng tài khoản test.
12. Chỉ mở rộng cho người dùng sau khi nghiệm thu.

### 10.3. Rollback

Nếu redirect, login, Git hoặc integrations lỗi:
1. Dừng rollout hoặc ngừng đưa node/proxy mới vào pool.
2. Khôi phục cấu hình proxy và properties đã backup.
3. Đặt lại Base URL/SSH base URL cũ nếu URL cũ còn hợp lệ.
4. Restart/reload theo thứ tự đúng.
5. Kiểm tra sticky sessions, health và Git operations.
6. Thông báo người dùng về URL/remote cần dùng trong thời gian khôi phục.
7. Ghi log, nguyên nhân và thời điểm thử lại.

Không xóa cấu hình cũ hoặc thu hồi certificate cũ trước khi cutover được xác nhận.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Sau login bị redirect từ HTTPS về HTTP | Sai `server.scheme`, `server.secure` hoặc proxy headers | Kiểm tra proxy-name/port, scheme, forwarded headers và Base URL. |
| Redirect loop giữa HTTP và HTTPS | Proxy/LB và Bitbucket hiểu khác nhau về trạng thái TLS; `server.require-ssl` bật sai | Xác nhận nơi TLS termination, connector secure flag và redirect port. |
| Email link trỏ đến hostname nội bộ | Base URL sai hoặc chưa được cập nhật | Đặt Base URL theo public endpoint. |
| Trang UI tải nhưng ảnh/CSS trả 404 | Context path không khớp proxy route | So `server.context-path`, Base URL và `proxy_pass`. |
| URL chứa port 7990 | Bitbucket đang tạo URL theo backend connector | Kiểm tra `server.proxy-name` và `server.proxy-port`. |
| Browser báo certificate name mismatch | SAN không có hostname public hoặc proxy dùng nhầm certificate | Cấp/cấu hình certificate đúng hostname. |
| TLS handshake failure | Chain, key, protocol hoặc truststore sai | Kiểm tra certificate chain, keystore và protocol được hỗ trợ. |
| Git push trả 413 Request Entity Too Large | Proxy upload limit quá thấp | Điều chỉnh request-body limit theo policy và thử push lớn trên repo test. |
| Git push timeout khi file lớn | Proxy/LB timeout hoặc backend timeout | Kiểm tra body buffering, proxy timeout, network và node logs. |
| SSH URL hiển thị host backend | SSH base URL chưa được cấu hình đúng | Đặt SSH base URL theo endpoint công khai mà client kết nối. |
| SSH clone dùng port sai | SSH listener và public forwarded port khác nhau | Đối chiếu SSH port, LB TCP mapping và SSH base URL. |
| SSH timeout nhưng web hoạt động | LB chỉ cấu hình HTTP, thiếu TCP mode hoặc firewall 7999 | Bật TCP forwarding và mở đúng network path. |
| SSH xác thực được nhưng clone bị từ chối | Thiếu repository permission hoặc key gắn sai user | Kiểm tra public key/account và Read/Write permission. |
| SSH clone URL có context path /bitbucket | Nhầm Base URL web với SSH base URL | SSH URL không dùng context path web. |
| Người dùng liên tục bị logout | LB không giữ sticky session | Cấu hình session affinity theo cookie `BITBUCKETSESSIONID`. |
| Một node trả 500 | Node chưa healthy, lỗi cấu hình hoặc cluster | Kiểm tra /status, logs và cluster health trước khi đưa vào LB. |
| SSH host key warning sau đổi LB | Host key/fingerprint thay đổi hoặc DNS trỏ sang endpoint khác | Xác minh fingerprint qua admin, không tin key mới mù quáng. |
| Jira/Application Links lỗi sau đổi URL | App Link vẫn lưu Base URL cũ | Cập nhật hoặc thiết lập lại liên kết theo URL mới. |

## 12. Ma trận kiểm thử nghiệm thu

Chỉ chạy thao tác có ghi (push, tạo PR, merge test) trên repository test và bằng tài khoản được cấp quyền.

| ID | Hạng mục | Kiểm tra | Kết quả mong đợi |
| --- | --- | --- | --- |
| **T01** | Base URL | Mở public URL | Browser dùng đúng scheme/host/port/context path. |
| **T02** | Redirect | Truy cập HTTP nếu HTTP public được mở | Redirect sang HTTPS đúng hostname. |
| **T03** | Email | Gửi notification test | Link trong email trỏ đến public Base URL. |
| **T04** | Context path | Mở login, repository, PR và static assets | Không có redirect loop hoặc 404. |
| **T05** | Proxy | Kiểm tra URL sinh ra | Không lộ node hostname/port nội bộ. |
| **T06** | TLS | Xác minh certificate | SAN, chain và expiry hợp lệ. |
| **T07** | TLS policy | Kiểm tra protocol/cipher | Phù hợp security baseline. |
| **T08** | Backend isolation | Thử truy cập node từ mạng người dùng | Bị chặn nếu policy yêu cầu chỉ proxy được truy cập. |
| **T09** | LB health | GET /status trên từng node | Node healthy trả 200, unhealthy bị loại khỏi pool. |
| **T10** | Sticky sessions | Login và điều hướng qua LB | Session ổn định qua các request. |
| **T11** | SSH enabled | Kết nối tới SSH public endpoint | Kết nối tới đúng Bitbucket SSH server. |
| **T12** | SSH authentication | Dùng key của user test | Xác thực đúng user. |
| **T13** | SSH Read | git ls-remote/clone repo được cấp Read | Thành công. |
| **T14** | SSH Write | Push branch test bằng user Write | Thành công theo branch policy. |
| **T15** | SSH permission | Push bằng user chỉ có Read | Bị từ chối. |
| **T16** | SSH routing | Kiểm tra LB TCP port | Kết nối được tới node SSH trong pool. |
| **T17** | HTTP Git | Clone/fetch qua HTTPS | Thành công qua Base URL công khai. |
| **T18** | Large push | Push payload test phù hợp | Không bị proxy 413/timeout ngoài policy. |
| **T19** | Application Links | Mở Jira/Bitbucket link | Hai phía dùng URL đúng sau thay đổi. |
| **T20** | Rollback | Diễn tập trên staging | Có thể quay về cấu hình trước mà không mất dữ liệu. |

## 13. Bài tập thực hành: công bố Bitbucket Data Center qua một domain

### 13.1. Bối cảnh

Công ty Acme triển khai Bitbucket Data Center với hai application nodes:
- `bb-node-01`: `10.0.10.11`.
- `bb-node-02`: `10.0.10.12`.
- HTTP connector mỗi node: `7990`.
- SSH listener mỗi node: `7999`.
- Public hostname: `bitbucket.acme.example`.
- Nginx/HAProxy load balancer nhận HTTPS 443 và SSH TCP 7999.
- Bitbucket được publish tại root path, không dùng context path.

Nhóm Platform cần công bố hệ thống để developer clone qua HTTPS/SSH, tạo PR và tích hợp Jira.

### 13.2. Nhiệm vụ

1. Vẽ luồng browser HTTPS tới load balancer và HTTP tới application nodes.
2. Vẽ luồng Git SSH qua TCP load balancer đến SSH listener.
3. Chọn Base URL public và giải thích vì sao không dùng hostname nội bộ.
4. Lập port matrix và firewall allowlist.
5. Chọn TLS termination tại LB hoặc end-to-end TLS; nêu lý do và trust boundary.
6. Ghi cấu hình `server.proxy-name`, `server.proxy-port`, `server.secure`, `server.scheme`.
7. Cấu hình sticky sessions bằng `BITBUCKETSESSIONID`.
8. Cấu hình health check /status cho từng node.
9. Bật SSH, cấu hình port 7999 và SSH base URL.
10. Thêm public key của user test, xác minh SSH host key.
11. Thử clone/fetch qua HTTPS và SSH.
12. Thử push branch test bằng user Write, xác minh user Read không push được.
13. Kiểm tra email notification, Application Links và clone URLs.
14. Thử large push trên repo test, quan sát proxy limits/timeouts.
15. Lập checklist cutover và rollback.

### 13.3. Tiêu chí đạt

| Tiêu chí | Kết quả |
| --- | --- |
| Base URL | Dùng đúng public HTTPS endpoint |
| Proxy properties | Host/port/scheme/secure đồng nhất |
| Context path | Khớp giữa Bitbucket, Base URL và proxy |
| TLS | Certificate hợp lệ, client xác minh được |
| Load balancer | HTTP/TCP modes và sticky sessions hoạt động |
| Health check | Node không healthy không nhận traffic |
| SSH | Public URL/port đúng và key authentication thành công |
| Git permissions | Read/Write được kiểm tra riêng |
| Integrations | Email/Application Links dùng URL mới |
| Security | Backend không bị public trái policy, secrets/key được bảo vệ |
| Rollback | Có cấu hình trước và diễn tập được |

## 14. Checklist trước khi đưa vào production

**Base URL và context path**
- [ ] Base URL là URL người dùng thực sự truy cập.
- [ ] Scheme, hostname, port và context path chính xác.
- [ ] URL trong email/PR/repository không lộ hostname nội bộ.
- [ ] Nếu đổi context path, đã restart theo quy trình và cập nhật proxy route.
- [ ] Application Links, Jira và CI integrations đã được rà soát.

**Reverse proxy/load balancer**
- [ ] Proxy chuyển request đến đúng node/cổng.
- [ ] Host và forwarded headers được đặt đúng.
- [ ] Chỉ tin proxy/LB được kiểm soát; backend được firewall giới hạn.
- [ ] Upload limit và timeout đã được kiểm thử bằng Git push lớn.
- [ ] Data Center LB hỗ trợ HTTP và TCP mode.
- [ ] Sticky sessions dùng cookie BITBUCKETSESSIONID.
- [ ] Health checks /status được cấu hình và xác minh.

**TLS**
- [ ] Certificate SAN khớp hostname public.
- [ ] Full chain và thời hạn certificate hợp lệ.
- [ ] TLS protocol/cipher theo security baseline.
- [ ] Xác định rõ TLS termination hay re-encryption.
- [ ] Không nhầm server.secure với việc bật SSL trên Tomcat.
- [ ] Private key/keystore được bảo vệ và có lịch rotation.

**SSH**
- [ ] SSH enabled và ứng dụng SSH được bật.
- [ ] SSH listener port và SSH base URL khớp load balancer mapping.
- [ ] Data Center dùng TCP load balancing cho SSH.
- [ ] SSH URL không chứa context path web.
- [ ] Public keys được gắn đúng user, private keys không chia sẻ.
- [ ] Host key fingerprint được xác minh qua kênh tin cậy.
- [ ] Clone/fetch/push đã được thử với user Read/Write.

**Thay đổi và nghiệm thu**
- [ ] Có backup cấu hình cũ và change approval.
- [ ] Có staging validation và rollback plan.
- [ ] Các node đều healthy trước khi mở traffic.
- [ ] Git HTTP/SSH, PR và Application Links được kiểm tra.
- [ ] Có owner vận hành DNS, certificate, proxy, LB và SSH.

## 15. Tài liệu Atlassian tham khảo

1. [Specify the Bitbucket base URL — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/specify-the-bitbucket-base-url-776640392.html) — Base URL, nơi cấu hình trong Server settings và liên kết do Bitbucket sinh ra.
2. [Configuration properties — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/configuration-properties-1904481439.html) — server.proxy-name, server.proxy-port, server.scheme, server.secure, server.require-ssl, server.ssl.enabled và server.context-path.
3. [Secure Bitbucket behind nginx using SSL — Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/secure-bitbucket-behind-nginx-using-ssl-1791788565.html) — cấu hình Tomcat connector, context path, Base URL và Nginx proxy.
4. [Proxy and secure Bitbucket — Bitbucket Data Center 10.0](https://confluence.atlassian.com/bitbucketserver100/proxy-and-secure-bitbucket-1680279253.html) — các topology proxy và HTTPS.
5. [Secure Bitbucket with Tomcat using SSL — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/secure-bitbucket-with-tomcat-using-ssl-1904481597.html) — HTTPS trực tiếp trên Tomcat và keystore.
6. [Change Bitbucket's context path — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/change-bitbucket-s-context-path-1822591805.html) — đổi context path, restart, Base URL và ảnh hưởng Application Links/SSH.
7. [Enable SSH access to Git repositories — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-access-776640358.html) — SSH enabled, user keys, SSH base URL, port forwarding và giới hạn embedded SSH server.
8. [Configuration properties — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html) — plugin.ssh.address, plugin.ssh.port, plugin.ssh.baseurl và SSH security.
9. [Install Bitbucket Data Center — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html) — load balancer HTTP/TCP, sticky sessions, health checks và cluster topology.
10. [Setting up SSH port forwarding — Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/setting-up-ssh-port-forwarding-1791788502.html) — port forwarding và cách công bố SSH URL.

## 16. Ghi nhớ

**Base URL, reverse proxy, TLS và SSH là bốn cấu hình liên quan nhưng có nhiệm vụ khác nhau.** Base URL phải phản ánh URL web công khai mà người dùng truy cập; reverse proxy và các thuộc tính connector giúp Bitbucket sinh redirect/link đúng hostname, scheme và port; TLS bảo vệ kết nối web; SSH base URL xác định endpoint Git qua SSH. Trong Data Center cluster, load balancer cần hỗ trợ **HTTP mode cho web, TCP mode cho SSH và sticky sessions**. Cổng web mặc định thường là 7990, SSH thường là 7999, nhưng public port có thể được forward. Nếu dùng context path, phải đồng bộ `server.context-path`, Base URL và proxy route; SSH URL không dùng context path web. Sau cấu hình, kiểm tra certificate, redirect, email links, /status, clone/fetch/push và quyền Read/Write trên repository test. **Chỉ nghiệm thu khi người dùng truy cập đúng URL công khai, Git operations hoạt động và backend vẫn được bảo vệ theo trust boundary của hệ thống.**

