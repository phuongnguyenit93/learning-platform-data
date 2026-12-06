# Tách virtual host công khai, nội bộ và phục vụ kiểm tra trong Nginx

## 1. Bối cảnh và mục tiêu

Trong một hệ thống, Nginx có thể đồng thời phục vụ website cho khách hàng, giao diện quản trị dành riêng cho nhân viên và endpoint kiểm tra dành cho người vận hành. Ba nhóm này đều có thể sử dụng HTTP, `server`, `location` và `proxy_pass`, nhưng **đối tượng được phép kết nối, địa chỉ lắng nghe và chính sách bảo vệ không giống nhau**.

Ví dụ:

- **Công khai:** `app.example.com` cho khách hàng trên Internet, dùng HTTPS và chuyển tiếp đến ứng dụng tại `127.0.0.1:3000`.
- **Nội bộ:** `admin.int.example.net` chỉ cho phép truy cập qua mạng riêng hoặc VPN, dùng HTTPS và chuyển tiếp đến backend quản trị tại `127.0.0.1:3001`.
- **Phục vụ kiểm tra:** `test.local` chỉ mở trên loopback của máy Nginx, dùng để kiểm tra sức khỏe hoặc thử một backend tại `127.0.0.1:3002`.

Đây là bài trong chương **Virtual host** của module **NETWORK_PROXY_NGINX**. Kiến thức được áp dụng khi Nginx làm web server, reverse proxy với nhiều `location`, `upstream` và cân bằng tải. Các nguyên tắc phân tách cũng cần thiết khi thêm TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, rate limiting, logging và chẩn đoán lỗi.

Mục tiêu của bài:

1. Phân biệt **phạm vi truy cập** với **tên virtual host**.
2. Hiểu cách Nginx chọn `server` theo địa chỉ/cổng, SNI và `Host`.
3. Thiết kế ba kiểu virtual host: public, private và test.
4. Viết được cấu hình thực hành, kiểm tra bằng `curl` và xác định đường kết nối có thực sự bị hạn chế hay không.
5. Tránh những sai sót khiến giao diện quản trị hoặc endpoint kiểm tra vô tình bị mở ra Internet.

Các tên miền, địa chỉ và dịch vụ backend trong bài đều là ví dụ. `203.0.113.10` và `10.20.0.10` là địa chỉ minh họa; cần dùng địa chỉ thực của môi trường khi triển khai.

## 2. Virtual host là lựa chọn xử lý, không phải ranh giới bảo mật tự thân

Một Nginx có thể nhận nhiều HTTP request trên cùng IP và cổng, sau đó dùng tên host để chọn khối `server` phù hợp. Tuy nhiên, **nếu client đã kết nối được đến cổng của Nginx, client có thể tự gửi giá trị `Host` tùy ý**. Vì vậy:

> Chỉ đặt `server_name admin.int.example.net;` hoặc không công bố bản ghi DNS public **không đủ để bảo vệ** giao diện quản trị.

Nên nhìn hệ thống theo ba lớp:

| Lớp | Câu hỏi cần trả lời | Biện pháp phù hợp |
| --- | --- | --- |
| **Kết nối mạng** | Ai có thể đến địa chỉ IP và cổng? | Bind địa chỉ `listen`, firewall, security group, routing, VPN/private network |
| **Chọn virtual host** | Request sẽ vào khối `server` nào? | `listen`, `default_server`, `server_name`, TLS SNI, HTTP `Host` hoặc `:authority` |
| **Quyền truy cập ứng dụng** | Client được phép sử dụng tài nguyên nào? | `allow`/`deny`, authentication, mTLS, authorization tại backend, rate limit |

Một cấu hình vững thường kết hợp nhiều lớp: **private interface + firewall/VPN + xác thực**, hoặc **loopback-only + quyền truy cập host** cho endpoint test. Tên miền là một phần của định tuyến, không thay thế kiểm soát mạng.

### Sơ đồ kiến trúc mục tiêu

```mermaid
flowchart TB
    PUB["Khách Internet"]
    VPN["Người vận hành qua VPN"]
    HOST["Người vận hành trên máy Nginx"]
    FW["Firewall / security group"]
    N["Nginx: ba listen endpoint"]
    P["Public: 0.0.0.0:443<br/>app.example.com"]
    I["Private: 10.20.0.10:8443<br/>admin.int.example.net"]
    T["Test: 127.0.0.1:18080<br/>test.local"]
    B1["Backend app: 127.0.0.1:3000"]
    B2["Backend admin: 127.0.0.1:3001"]
    B3["Backend test: 127.0.0.1:3002"]

    PUB --> FW --> N --> P --> B1
    VPN --> FW --> N --> I --> B2
    HOST --> T --> B3
```

Sơ đồ mô tả **một máy Nginx** có IP public và IP riêng. Trong triển khai thực, public IP có thể nằm trên load balancer hoặc NAT; khi đó phải kiểm tra IP đích mà máy Nginx thực sự sở hữu trước khi đặt `listen`. Không cấu hình `listen 203.0.113.10:443` nếu IP công khai chỉ tồn tại ở load balancer phía trước.

## 3. Nginx chọn virtual host theo thứ tự nào?

Để hiểu cách cô lập ba nhóm, cần nắm cơ chế chọn `server`.

### Bước 1 — Kết nối vào một địa chỉ IP và cổng

Ví dụ Nginx có:

```nginx
server {
    listen 80;
    server_name app.example.com;
}

server {
    listen 127.0.0.1:18080;
    server_name test.local;
}
```

Client từ Internet có thể thử `app.example.com:80` nếu mạng cho phép. Nhưng nó không thể trực tiếp kết nối tới listener `127.0.0.1:18080` **từ một máy khác** theo mô hình mạng thông thường: loopback chỉ có ý nghĩa trong chính network namespace của host Nginx.

Ngược lại, `listen 18080;` thường có nghĩa lắng nghe ở địa chỉ wildcard IPv4 cho cổng đó, làm tăng nguy cơ lộ endpoint kiểm tra nếu firewall cho phép.

### Bước 2 — Chọn virtual host trong nhóm địa chỉ/cổng tương ứng

Nếu nhiều `server` cùng nhận một cặp địa chỉ/cổng, Nginx dùng tên host để chọn cấu hình phù hợp. Trong HTTP/1.1, tên thường nằm ở header `Host`; trong HTTP/2 và HTTP/3, thông tin tương ứng thường ở `:authority`.

```nginx
server {
    listen 80;
    server_name app.example.com;
    return 200 "app\n";
}

server {
    listen 80;
    server_name docs.example.com;
    return 200 "docs\n";
}
```

Hai tên miền có thể cùng trỏ vào một IP nhưng được phục vụ bởi hai virtual host khác nhau.

**`server_name _;` không phải cú pháp wildcard đặc biệt.** Nó chỉ là một tên ít có khả năng được client sử dụng. Một `server` xử lý request không khớp tên vì nó là **default server** của cặp địa chỉ/cổng, không phải do ký tự `_` tự động bắt mọi tên.

### Bước 3 — Xử lý tên không khớp bằng `default_server`

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}
```

`default_server` được xác định **theo địa chỉ/cổng lắng nghe**, không phải “default cho toàn Nginx”. Nếu không ghi `default_server`, khối `server` đầu tiên cho địa chỉ/cổng tương ứng thường là mặc định. Mã `444` là mã đặc biệt của Nginx để đóng kết nối mà không trả response HTTP bình thường; `curl` có thể hiện thông báo “Empty reply from server”.

Cấu hình default giúp giảm việc host lạ vô tình vào đúng ứng dụng, nhưng **không phải tường lửa**. Một client vẫn có thể gửi `Host: app.example.com` để vào đúng virtual host công khai nếu kết nối được đến cổng của nó.

### TLS SNI xuất hiện trước HTTP Host

Với HTTPS, Nginx phải xử lý bắt tay TLS trước khi có request HTTP:

```text
Client --> TCP tới IP:443
       --> TLS ClientHello (SNI: app.example.com)
       --> Nginx chọn chứng chỉ / tham số TLS khả dụng
       --> Kết nối TLS được thiết lập
       --> HTTP request (Host / :authority)
       --> Nginx chọn cách xử lý HTTP
```

SNI giúp chọn chứng chỉ trong các cấu hình cùng địa chỉ/cổng. `Host`/`:authority` phục vụ lựa chọn và kiểm tra ở lớp HTTP sau đó. Hai tên có thể khác nhau; Nginx và các lớp proxy có thể từ chối hoặc xử lý theo chính sách và giao thức thực tế.

Do đó, thử HTTPS bằng cách đổi duy nhất header `Host` có thể kiểm tra sai tình huống TLS. Muốn chỉ định một IP nhưng vẫn giữ đúng hostname để kiểm tra cả SNI và Host, nên dùng `curl --resolve`.

## 4. Ma trận thiết kế ba phạm vi truy cập

Trước khi viết Nginx, hãy mô tả rõ mục đích từng virtual host:

| Tiêu chí | Công khai | Nội bộ | Phục vụ kiểm tra |
| --- | --- | --- | --- |
| Ví dụ hostname | `app.example.com` | `admin.int.example.net` | `test.local` |
| Listener | `0.0.0.0:443` hoặc địa chỉ public thực tế | `10.20.0.10:8443` trên NIC/private IP | `127.0.0.1:18080` |
| DNS | Public DNS | DNS riêng/VPN, nếu có | Không cần DNS public; dùng `--resolve`/hosts local |
| Đối tượng | Khách Internet | Nhân viên/ops trên mạng được phép | Process/operator trên chính máy Nginx |
| TLS | Bắt buộc cho website công khai có dữ liệu thực | Nên dùng, nhất là có đăng nhập | Có thể HTTP ở loopback cho lab; TLS nếu qua mạng |
| Bảo vệ chính | Firewall/ingress, TLS, xác thực ứng dụng | Private network, firewall, xác thực/mTLS | Loopback bind, hạn chế quyền truy cập host |
| Backend | `127.0.0.1:3000` | `127.0.0.1:3001` | `127.0.0.1:3002` |
| Log | Access/error log cho traffic công khai | Log truy cập quản trị và audit theo chính sách | Log tối thiểu, không lộ secret/debug |
| Cache | Có thể cache nội dung public an toàn | Tránh cache chung dữ liệu theo người dùng | Thường tắt cache để tránh che giấu trạng thái thật |

**Không có DNS public** chỉ làm tên miền khó được phát hiện tự động. Nếu listener nội bộ vẫn lắng nghe trên IP public, người ngoài có thể truy cập bằng IP và `Host`/SNI tự chọn. Muốn cô lập phải kiểm tra **địa chỉ đích, routing và firewall**.

## 5. Chuẩn bị môi trường thực hành

Giả định Nginx chạy **trực tiếp trên một máy Linux** với:

- Một interface/cổng phục vụ request public qua IP do môi trường cấp.
- Một địa chỉ riêng `10.20.0.10` được gán thực sự cho máy; mạng VPN hoặc mạng nội bộ có thể đến IP này.
- Backend công khai nghe tại `127.0.0.1:3000`; backend quản trị tại `127.0.0.1:3001`; backend thử nghiệm tại `127.0.0.1:3002`.
- Chứng chỉ và khóa riêng hợp lệ cho `app.example.com` và `admin.int.example.net` đã được chuẩn bị ở những đường dẫn được sử dụng trong cấu hình.

Trước khi chạy cấu hình, người học phải thay địa chỉ private, hostname, file chứng chỉ và cổng backend theo hệ thống thực tế. Ví dụ dùng đường dẫn chứng chỉ kiểu `/etc/ssl/nginx/...` và yêu cầu tệp đó tồn tại trước khi kiểm tra `nginx -t`.

### Kiểm tra máy có sở hữu IP nội bộ hay không

```bash
ip -br addr
sudo ss -lntp
```

Nếu máy không có `10.20.0.10` mà cấu hình `listen 10.20.0.10:8443;`, Nginx có thể không bind được socket. Trường hợp mạng private chỉ được gắn vào container, pod hoặc load balancer, phải thiết kế bind cho **network namespace đang chạy Nginx**, không sao chép địa chỉ của hệ thống khác.

### Các chính sách mạng nên có

- TCP 80/443 từ Internet đến endpoint công khai, tùy cách cấp chứng chỉ và chính sách redirect.
- TCP 8443 tới **private IP** chỉ từ các dải VPN/mạng quản trị được phép.
- Không expose TCP 18080 ra IP public; bind loopback đủ để giới hạn trên máy trong tình huống thông thường.
- Backend 3000/3001/3002 chỉ listen loopback hoặc mạng backend riêng; không mở trực tiếp ra Internet.

Nếu dùng IPv6, cần thiết kế `listen [::]:...`, DNS `AAAA` và firewall IPv6 riêng. Bỏ sót IPv6 có thể tạo đường truy cập khác với chính sách IPv4.

## 6. Cấu hình public virtual host

Trong ví dụ, public host phục vụ `https://app.example.com` và reverse proxy đến backend ứng dụng. Các khối `server` nằm trong context `http` (ví dụ file `conf.d/public.conf` được `nginx.conf` include).

```nginx
# Request HTTP với hostname hợp lệ được chuyển sang HTTPS.
server {
    listen 80;
    server_name app.example.com;

    return 301 https://app.example.com$request_uri;
}

# Website công khai.
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/ssl/nginx/app-fullchain.pem;
    ssl_certificate_key /etc/ssl/nginx/app-privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/app-access.log;
    error_log  /var/log/nginx/app-error.log warn;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
    }
}
```

Giải thích:

1. `server_name app.example.com` chọn virtual host khi request có tên phù hợp trong nhóm listener.
2. HTTPS có chứng chỉ bao phủ tên `app.example.com`, có chuỗi CA và ngày hiệu lực hợp lệ.
3. `proxy_pass` trỏ đến backend đang listen tại loopback của **chính máy Nginx**.
4. Các header `X-Forwarded-*` truyền ngữ cảnh gốc cho backend; backend chỉ nên tin chúng khi được cấu hình tin reverse proxy này.
5. `access_log` và `error_log` tách dữ liệu chẩn đoán website public khỏi những host khác.

Nếu Nginx đứng sau CDN/load balancer, `$remote_addr` có thể là IP của tầng proxy trước, và `$scheme` có thể là HTTP ở chặng nội bộ. Cần thiết kế real IP/trusted proxy và truyền scheme đúng ở **điểm tin cậy**, tránh nhận header do client tùy ý tự tạo.

### Bắt hostname lạ trên cổng công khai

Có thể thêm một khối mặc định trên HTTP:

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}
```

Với HTTPS, trước khi xử lý `Host` đã có bước TLS. Trên phiên bản Nginx hỗ trợ `ssl_reject_handshake`, có thể thiết kế default TLS server từ chối handshake đối với SNI không mong muốn:

```nginx
# Chỉ dùng khi Nginx hỗ trợ ssl_reject_handshake (từ 1.19.4).
server {
    listen 443 ssl default_server;
    ssl_reject_handshake on;
}
```

Không thêm ví dụ tùy chọn này nếu Nginx đang dùng không hỗ trợ directive, vì `nginx -t` sẽ thất bại. Trong hệ thống nhiều tên miền HTTPS hợp lệ trên cùng cổng 443, phải thiết kế default và chứng chỉ của từng `server` một cách nhất quán; fallback TLS không thay biện pháp xác thực hay chặn truy cập trên mạng.

## 7. Cấu hình internal virtual host: ranh giới mạng và quyền

Ví dụ sau dành cho giao diện quản trị chỉ truy cập được qua private IP `10.20.0.10` cổng `8443`. Chọn cổng riêng giúp dễ áp dụng firewall và dễ xác minh rằng các quy tắc không bị trộn với dịch vụ public.

```nginx
server {
    listen 10.20.0.10:8443 ssl;
    server_name admin.int.example.net;

    ssl_certificate     /etc/ssl/nginx/admin-fullchain.pem;
    ssl_certificate_key /etc/ssl/nginx/admin-privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/admin-access.log;
    error_log  /var/log/nginx/admin-error.log warn;

    location / {
        # Chỉ các dải private/VPN được phép.
        satisfy all;
        allow 10.20.0.0/16;
        allow 10.30.0.0/16;
        deny all;

        # Thêm lớp xác thực HTTP Basic qua TLS cho lab.
        auth_basic "Nginx internal administration";
        auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

        proxy_pass http://127.0.0.1:3001;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Giải thích ba tầng:

- **`listen 10.20.0.10:8443 ssl;`:** Nginx chỉ bind socket ở địa chỉ riêng tương ứng, nếu địa chỉ thuộc máy. Đây là rào cản ở mức listener, khác với `server_name`.
- **Firewall/VPN:** chỉ mở đường đến private IP/port cho nguồn đáng tin cậy. `allow`/`deny` trong Nginx kiểm tra **IP mà Nginx nhìn thấy**; khi có proxy/load balancer trung gian, IP này có thể là IP của proxy, không phải IP client cuối.
- **`auth_basic`:** yêu cầu mật khẩu hợp lệ; file `admin.htpasswd` phải tồn tại và được Nginx đọc được. Với `satisfy all;`, các điều kiện hạn chế địa chỉ và xác thực đều cần được đáp ứng.

HTTP Basic gửi thông tin xác thực dưới dạng có thể giải mã từ header, vì vậy chỉ dùng qua HTTPS đáng tin cậy. Trong hệ thống sản xuất, nên sử dụng cơ chế SSO/OIDC, mTLS hoặc cơ chế quản trị xác thực phù hợp với hạ tầng và chính sách truy cập. Xác thực ở Nginx không thay thế phân quyền chi tiết tại backend.

**Lưu ý:** Ví dụ chỉ bảo vệ `location /` theo cấu hình trên. Nếu thêm các `location` mới (như `/api/` hoặc `/debug/`), phải kiểm tra quyền truy cập tương ứng. Một `location` cụ thể hơn có cấu hình riêng có thể làm mất hiệu lực các quy tắc dự kiến nếu tổ chức cấu hình thiếu nhất quán.

### DNS nội bộ và chứng chỉ

`admin.int.example.net` nên được phân giải bằng DNS riêng hoặc cơ chế phân phối tên trong VPN đến `10.20.0.10`. Chứng chỉ TLS vẫn phải bao phủ hostname theo SAN, kể cả khi dùng CA nội bộ; client cần tin cậy CA đó.

Không nên dùng chứng chỉ “cho IP public” để phục vụ `admin.int.example.net` nếu SAN không chứa tên này. Ngược lại, việc có chứng chỉ hợp lệ cũng **không chứng minh** client có quyền truy cập trang quản trị.

Nếu tổ chức chỉ dùng một IP public trên máy và không có địa chỉ private thực sự, cần thay kiến trúc: VPN/zero-trust ingress, bastion, private load balancer hoặc firewall giới hạn nguồn. Không nên chuyển nguyên listener nội bộ sang `listen 8443;` rồi dựa vào `server_name` để coi nó đã an toàn.

## 8. Cấu hình test virtual host: chỉ lắng nghe loopback

Endpoint test được dùng để xác nhận Nginx đang chạy, xem thử route đến một backend hoặc kiểm tra thay đổi cấu hình ngay trên máy. Nó không nên vô tình trở thành một kênh bypass xác thực hoặc lộ thông tin chẩn đoán.

```nginx
server {
    listen 127.0.0.1:18080;
    server_name test.local;

    access_log /var/log/nginx/test-access.log;
    error_log  /var/log/nginx/test-error.log warn;

    # Endpoint kiểm tra tối thiểu, không tiết lộ phiên bản/secret.
    location = /_health {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    # Đường thử backend chỉ có thể truy cập qua loopback.
    location / {
        proxy_pass http://127.0.0.1:3002;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Điểm cần hiểu:

- `127.0.0.1` là địa chỉ loopback **của network namespace Nginx đang chạy**. Không dùng `listen 18080;` nếu mục tiêu chỉ mở tại loopback.
- `/_health` trả lời ngay từ Nginx, chứng minh Nginx có thể xử lý request ở listener này; **không chứng minh backend 3002 đã khỏe**.
- `location /` đi qua backend 3002, cho phép thử đường reverse proxy. Nếu muốn healthcheck backend, thiết kế endpoint riêng với ý nghĩa rõ ràng.
- `test.local` chỉ là tên dùng cho khâu chọn virtual host; không cần bản ghi DNS public.

### Cần phân biệt loopback host với loopback container

Trong Docker, `127.0.0.1:18080` bên trong container là loopback của **container**, không phải loopback của máy host. Mapping `127.0.0.1:18080:18080` ở Docker chỉ xuất bản port host local, nhưng listener trong container phải tương thích với cách NAT/port forwarding của Docker. Vì vậy ví dụ trên dành cho Nginx chạy trực tiếp trên host.

Khi chạy Nginx trong container, muốn tạo endpoint test chỉ mở từ host, có thể cho Nginx listen trên interface container phù hợp, publish port **chỉ tại `127.0.0.1` của host**, rồi áp dụng network policy tương ứng. Cần xác minh bằng thực nghiệm vì bridge networking, host networking và orchestrator có hành vi khác nhau.

### Khi nào nên dùng host test riêng?

Một vài ứng dụng cần test bản release mới theo hostname/route trước khi đổi DNS public. Có thể dùng host `preview.example.test` trên private network hoặc loopback, tách backend staging và cấu hình log riêng. Khi đó vẫn áp dụng nguyên tắc: không biến staging thành endpoint công khai do hostname khó đoán, và không đưa dữ liệu thực/secret vào trang test.

## 9. Thực hành kiểm tra từng virtual host bằng curl

Các lệnh dưới đây dùng đúng hostname để kiểm tra routing. Chỉ chạy trong môi trường được phép; thay địa chỉ và đường dẫn CA theo hệ thống thật.

### 9.1 Kiểm tra public host

Kiểm tra DNS:

```bash
dig +short app.example.com A
dig +short app.example.com AAAA
```

Nếu DNS chưa trỏ đúng nhưng biết IP của điểm nhận HTTPS, có thể kiểm tra bằng:

```bash
curl -Iv --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/
```

Lệnh `--resolve` cho phép kết nối tới IP đã chỉ định trong khi URL vẫn giữ `app.example.com` để kiểm tra chứng chỉ TLS/SNI và HTTP Host. `203.0.113.10` chỉ là IP minh họa; không sử dụng như IP dịch vụ thực.

Nếu hệ thống có load balancer/CDN, IP dùng trong `--resolve` phải là **điểm nhận kết nối phù hợp với kiến trúc**, không mặc định là IP của backend.

Kiểm tra redirect trên HTTP:

```bash
curl -I http://app.example.com/
```

Kỳ vọng nhận `301` chuyển sang HTTPS khi cổng 80 được mở và request khớp hostname. Nếu client không kết nối được cổng 80, không thể nhận redirect dù Nginx có cấu hình `return 301`.

### 9.2 Kiểm tra internal host từ VPN/mạng riêng

Với máy đang ở trong mạng có route đến `10.20.0.10:8443`:

```bash
curl -Iv \
  --resolve admin.int.example.net:8443:10.20.0.10 \
  https://admin.int.example.net:8443/
```

Nếu chứng chỉ do CA nội bộ cấp và chưa được hệ điều hành tin cậy, dùng `--cacert` với file CA phù hợp:

```bash
curl -Iv \
  --cacert /path/to/internal-ca.pem \
  --resolve admin.int.example.net:8443:10.20.0.10 \
  https://admin.int.example.net:8443/
```

Nếu network được phép nhưng chưa cung cấp thông tin xác thực, request có thể nhận `401 Unauthorized` do HTTP Basic; đây là dấu hiệu **lớp mạng/TLS đã hoạt động và lớp xác thực đang chặn**, không phải bằng chứng backend gặp lỗi.

Để kiểm thử chính sách xác thực, chỉ sử dụng tài khoản lab được cấp quyền. Tránh đưa mật khẩu thật trực tiếp vào command lưu trong shell history, log hay tài liệu chia sẻ.

Kiểm thử **từ mạng không thuộc VPN/private route** phải cho thấy không thiết lập được kết nối tới `10.20.0.10:8443` hoặc bị firewall chặn. Nếu từ Internet vẫn mở được giao diện quản trị, dù yêu cầu mật khẩu, cần xem lại yêu cầu phân tách mạng trước khi coi triển khai hoàn thành.

### 9.3 Kiểm tra test host trên chính máy Nginx

```bash
curl -i \
  --resolve test.local:18080:127.0.0.1 \
  http://test.local:18080/_health

curl -i \
  --resolve test.local:18080:127.0.0.1 \
  http://test.local:18080/
```

Request đầu dự kiến nhận `200` và body `ok` nếu Nginx đang chạy đúng cấu hình. Request thứ hai phụ thuộc backend 3002.

Kiểm tra listener trên máy:

```bash
sudo ss -lntp | grep -E ':(80|443|8443|18080)\b'
```

Dự kiến:

- 80/443 lắng nghe ở địa chỉ được thiết kế cho public.
- 8443 chỉ ở IP private `10.20.0.10`.
- 18080 chỉ ở `127.0.0.1`.

Không chỉ dựa vào `ss`: cần kết hợp kiểm tra firewall và thử kết nối từ mạng bên ngoài để xác nhận việc cô lập thật.

### 9.4 Không nhầm kiểm tra HTTP Host với HTTPS SNI

Một phép thử như:

```bash
curl -k -H 'Host: admin.int.example.net' https://203.0.113.10/
```

**không phải** phép thử đầy đủ cho vhost TLS admin: tùy cách dùng URL/IP, client có thể không gửi SNI tương ứng; `-k` còn bỏ qua kiểm tra chứng chỉ. Cách này dễ che giấu cấu hình sai và không kiểm chứng đúng người dùng sẽ truy cập ra sao.

Ưu tiên URL hostname thật cùng `--resolve` và CA đúng, rồi quan sát HTTP status, certificate subject/SAN, route và log.

## 10. Xác minh ranh giới bằng ma trận thử nghiệm

Một ma trận thử nghiệm giúp tránh trường hợp “trang vẫn mở được” nhưng sai phạm vi truy cập:

| Nguồn kết nối | Đích | Kết quả mong đợi | Vì sao |
| --- | --- | --- | --- |
| Internet | `app.example.com:443` | Trả response HTTPS hợp lệ | Public được phép |
| Internet | `10.20.0.10:8443` | Không có đường tới private IP hoặc bị chặn | Private listener + mạng/VPN |
| Internet | IP public cổng 8443 | Bị chặn hoặc không có listener | Không xuất bản admin ra public |
| VPN/mạng quản trị | `admin.int.example.net:8443` | TLS hợp lệ, rồi xác thực/quyền | Chỉ người có mạng và quyền mới vào |
| VPN nhưng không có tài khoản | Admin host | `401` hoặc từ chối theo chính sách | Xác thực độc lập với mạng |
| Trên chính máy Nginx | `127.0.0.1:18080/_health` | `200 ok` | Local test hoạt động |
| Máy ngoài | IP Nginx cổng 18080 | Không kết nối được | Chỉ bind loopback |
| Bất kỳ nguồn tới public | Hostname không cấu hình | Từ chối hoặc vào default site có chủ đích | Có default server rõ ràng |

**Kiểm tra từ nhiều vị trí khác nhau** là bắt buộc nếu muốn chứng minh private/test không bị lộ. Một lệnh `curl` chạy ngay trên máy Nginx không thay thế được phép thử từ Internet hoặc từ một client VPN.

Nếu tổ chức dùng reverse proxy lớp ngoài, phải thử từ cả đường đi công khai và đường private thực tế; chỉ kiểm tra Nginx trực tiếp có thể bỏ sót một route sai ở load balancer.

## 11. Tách logging, cache, rate limiting và quyền

Tách listener và backend chưa đủ để tránh rò rỉ dữ liệu vận hành. Cần xác định chính sách cho từng host.

### Logging

Các `access_log` riêng giúp theo dõi request có đến đúng host không:

```nginx
# Đặt trong từng server tương ứng:
access_log /var/log/nginx/app-access.log;
access_log /var/log/nginx/admin-access.log;
access_log /var/log/nginx/test-access.log;
```

Trong triển khai thực, mỗi dòng chỉ xuất hiện ở context tương ứng; ví dụ trên trình bày ba lựa chọn để so sánh, không đặt cả ba `access_log` vào cùng một `server`.

- Với host public, ghi nhận status, thời gian xử lý, upstream và thông tin phục vụ chẩn đoán.
- Với host admin, cần log phù hợp để điều tra truy cập trái phép nhưng không ghi cookie, mật khẩu, token hoặc dữ liệu nhạy cảm tùy tiện.
- Với host test, có thể tắt access log cho `/_health` để giảm nhiễu; vẫn giữ khả năng quan sát lỗi quan trọng.

Có thể dùng `$server_name`, `$host` và `$server_port` trong log để phân biệt **virtual host thực xử lý** với hostname mà client đưa vào; không dùng mỗi `$host` làm bằng chứng đã chọn đúng vhost hoặc đã xác thực nguồn request.

### Cache và dữ liệu nhạy cảm

Public host có thể áp dụng `proxy_cache` cho ảnh và nội dung công khai. Internal host có thể chứa dashboard cá nhân, session và dữ liệu quản trị; không dùng cache key chung thiếu ngữ cảnh xác thực cho những response này.

Ví dụ chính sách tránh cache response theo cookie/token:

```nginx
# Chỉ là một phần chính sách cho location có cache.
proxy_cache_bypass $http_authorization $http_cookie;
proxy_no_cache    $http_authorization $http_cookie;
```

Hai directive này không tự biến toàn bộ ứng dụng thành an toàn để cache; phải đánh giá header upstream, key, route, quyền người dùng và sự thay đổi của dữ liệu.

### Rate limiting

Host public thường cần giới hạn số request theo IP hoặc định danh tin cậy để bảo vệ backend. Host admin có thể cần chính sách chặt hơn, kết hợp authentication/mTLS và kiểm soát phiên. Host test có thể chỉ cần đóng ở loopback.

```nginx
# Trong context http:
limit_req_zone $binary_remote_addr zone=public_per_ip:10m rate=20r/s;

# Trong location của public server:
limit_req zone=public_per_ip burst=40 nodelay;
limit_req_status 429;
```

Không nên sao chép vùng `limit_req_zone` và quy tắc public cho tất cả host mà không cân nhắc traffic VPN tập trung qua một IP NAT. Nếu mọi nhân viên cùng xuất hiện dưới một IP, giới hạn theo `$binary_remote_addr` có thể gây chặn nhầm.

### Header reverse proxy và danh tính client

Trong nhiều lớp proxy, backend có thể dùng `X-Forwarded-For` hoặc `X-Forwarded-Proto`. Chỉ nên tin thông tin về IP/giao thức gốc từ những proxy đã xác định rõ và cấu hình danh sách tin cậy. Nếu không, client có thể gửi header giả làm người dùng nội bộ.

Nếu muốn kiểm soát truy cập theo client IP thật đằng sau load balancer, hãy cấu hình `set_real_ip_from`, `real_ip_header` và chuỗi proxy một cách chính xác; **không đặt `set_real_ip_from 0.0.0.0/0;`** chỉ để giải quyết nhanh một lỗi log hoặc ACL.

## 12. Tình huống triển khai nhiều lớp và container

### Public ingress đứng trước Nginx

```text
Internet -> CDN/LB :443 -> Nginx public listener -> app backend
                            |
VPN ----> private LB/VPN -> Nginx internal listener -> admin backend
Operator local ---------> Nginx loopback listener -> test backend
```

Khi có CDN/load balancer, DNS public có thể trỏ đến LB, còn Nginx chỉ sở hữu IP private phía sau. Do đó, địa chỉ `listen` phải xét **địa chỉ đích tại Nginx**, trong khi firewall của LB đảm nhận phần giới hạn ở điểm vào.

Nếu LB chỉ expose public host nhưng vô tình cấu hình route đến backend admin, việc Nginx có `server_name admin.int.example.net` và DNS riêng chưa đủ. Cần kiểm soát rule của LB, Nginx và backend.

### Một Nginx trong container

Trong Docker Compose hoặc Kubernetes, địa chỉ `127.0.0.1` của container là loopback trong namespace, còn các service backend thường được gọi bằng DNS service (ví dụ `http://api:3000`). Bind Nginx vào IP riêng `10.20.0.10` chỉ có ý nghĩa nếu IP đó tồn tại **trong namespace mà Nginx sử dụng**.

Với container, tách phạm vi thường cần kết hợp:

- Cổng publish/ingress chỉ dành cho public host.
- Service nội bộ và network policy chỉ cho phép nguồn tin cậy.
- Endpoint test/metrics không đưa vào public ingress; dùng port-forward được kiểm soát hoặc cách truy cập dành cho vận hành.
- Xác thực và phân quyền tại admin application/identity provider.

**Không được hiểu rằng ba khối `server` trong cùng file tự tạo thành ba mạng tách biệt.** Network isolation được quyết định bởi các lớp networking và cách expose service.

## 13. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Truy cập IP public thấy nội dung admin | Listener/virtual host admin vô tình có trên port public, route LB sai hoặc default server sai | `nginx -T`, `ss -lntp`, route ingress, `Host`/SNI thử nghiệm |
| Tên `admin.int.example.net` không phân giải | DNS private/VPN chưa cấu hình hoặc client dùng DNS công khai | `dig` từ client VPN, `curl --resolve` |
| `curl` từ VPN timeout tới 8443 | Route VPN, firewall hoặc Nginx chưa bind private IP | `ip addr`, `ss -lntp`, firewall và thử TCP |
| `nginx -t` báo `bind() ... cannot assign requested address` | Địa chỉ ở `listen` không có trên host/namespace | Kiểm tra IP thực tế, NAT/container networking |
| Admin trả `401` | Chưa xác thực hoặc thông tin Basic Auth sai | Xem `auth_basic`, file htpasswd, log an toàn |
| Admin trả `403` | ACL IP từ chối hoặc quyền ứng dụng | Xem `allow`/`deny`, IP Nginx quan sát, log |
| HTTPS hiển thị chứng chỉ host khác | SNI, default TLS server, DNS/IP hoặc cấu hình certificate sai | `curl -Iv --resolve ...`, SAN, chain và file cert |
| Test host truy cập được từ Internet | Listener dùng wildcard, port được publish hoặc firewall mở sai | `ss`, port mapping, thử từ mạng ngoài |
| `/_health` trả `200` nhưng backend hỏng | Endpoint chỉ kiểm tra Nginx, không gọi backend | Gọi route proxy, quan sát `502`/`504` và backend |
| `404` dù đã có đúng `server_name` | Request vào `location` khác, URI rewrite, backend route không tồn tại | `nginx -T`, access log, `location`/`proxy_pass` |
| `502 Bad Gateway` trên một host | Backend đích sai IP/port/protocol hoặc đã dừng | `proxy_pass`, log, curl tới backend từ môi trường Nginx |
| Sửa cấu hình nhưng vẫn thấy host cũ | Nginx chưa reload hợp lệ, file include khác, LB còn route cũ | `nginx -t`, `nginx -T`, reload, kiểm tra đường đến |

Quy trình hữu ích khi gặp sự cố là đi theo thứ tự: **DNS → IP/cổng/route → TLS/SNI → virtual host/Host → ACL/auth → location → upstream → ứng dụng**. Mỗi bước chỉ kết luận bằng phép thử phù hợp với chính lớp đó.

### Lệnh kiểm tra cấu hình

```bash
sudo nginx -t
sudo nginx -T
sudo ss -lntp
```

Sau khi cấu hình hợp lệ mới reload bằng cơ chế dịch vụ:

```bash
sudo systemctl reload nginx
```

`nginx -T` có thể in đường dẫn nội bộ và những giá trị cấu hình nhạy cảm; cần lưu kết quả theo chính sách quản trị thay vì đăng lên hệ thống công khai.

## 14. Checklist trước khi đưa vào sử dụng

Một triển khai được xem là phân tách đúng khi đáp ứng đồng thời:

1. **Public:** tên miền public đến đúng IP/ingress; HTTPS có chứng chỉ hợp lệ; request đi đến đúng public backend; host không khớp được xử lý theo chính sách.
2. **Internal:** chỉ có đường truy cập qua mạng/VPN đã phê duyệt; listener bind đúng private IP, firewall giới hạn nguồn; xác thực và quyền của admin hoạt động; chứng chỉ nội bộ được client tin cậy.
3. **Test:** listener kiểm tra chỉ mở cho phạm vi cần thiết; không có secret/debug endpoint công khai; log và endpoint kiểm tra được định nghĩa rõ.
4. **Backend:** không mở trực tiếp ra Internet nếu chỉ được Nginx proxy; mỗi host trỏ đúng backend/port/protocol.
5. **TLS và Host:** thử bằng URL hostname thật và `--resolve` khi cần; kiểm tra certificate/SNI và HTTP routing riêng.
6. **Giám sát:** log riêng giúp nhận biết request đến nhầm host, lỗi upstream, lỗi ACL và các kết nối bị từ chối.
7. **Kiểm thử từ nhiều nguồn:** ít nhất một client Internet, một client VPN và một thao tác ngay trên máy Nginx để xác nhận ranh giới mạng.

Không coi “trang hoạt động từ máy nội bộ” là hoàn tất triển khai. Cần thử cả các trường hợp **đáng lẽ không được phép truy cập**.

## 15. Bài tập thực hành và câu hỏi kiểm tra

**Bài 1 — Đọc listener.** Một Nginx có hai cấu hình:

```nginx
server { listen 8080; server_name internal.example.test; }
server { listen 127.0.0.1:18080; server_name test.local; }
```

Theo thiết kế nào có nguy cơ bị truy cập từ mạng ngoài nếu firewall cho phép? Vì sao?

*Đáp án gợi ý:* `listen 8080;` thường mở wildcard IPv4 nên có thể nhận kết nối từ các địa chỉ mạng của máy. `listen 127.0.0.1:18080;` bị giới hạn trong loopback của namespace tương ứng.

**Bài 2 — DNS có phải tường lửa?** Admin chỉ có bản ghi DNS private nhưng Nginx nghe `0.0.0.0:8443`, firewall mở 8443 từ Internet. Admin có được bảo vệ nhờ DNS private không?

*Đáp án gợi ý:* Không. Client vẫn có thể kết nối IP public và tự chọn tên host/SNI; cần chặn ở network/ingress và yêu cầu xác thực.

**Bài 3 — SNI và Host.** Trên cùng IP có `app.example.com` và `docs.example.com` dùng hai certificate. Chỉ thay header `Host` khi gọi URL HTTPS theo IP có đủ để kiểm tra certificate của `docs.example.com` không?

*Đáp án gợi ý:* Không. TLS SNI được gửi trước HTTP Host. Dùng URL `https://docs.example.com/` kết hợp `--resolve docs.example.com:443:<IP>` để giữ đúng SNI/Host và kiểm tra chứng chỉ.

**Bài 4 — HTTP 401 từ VPN.** Client đã kết nối được `admin.int.example.net:8443` và certificate hợp lệ nhưng Nginx trả 401. Đây có phải lỗi routing/TLS không?

*Đáp án gợi ý:* Không nhất thiết. 401 có thể là kết quả đúng khi `auth_basic` yêu cầu xác thực; cần kiểm tra quyền và log.

**Bài 5 — Healthcheck.** Endpoint `/_health` trả `200 ok` bằng `return 200`. Có khẳng định backend 3002 khỏe không?

*Đáp án gợi ý:* Không. Đây chỉ là phép thử lớp Nginx. Cần thiết kế phép thử backend riêng và giải thích rõ nó kiểm tra gì.

**Bài 6 — Container namespace.** Nginx chạy trong container, backend ở một container khác. `proxy_pass http://127.0.0.1:3000;` không kết nối. Nguyên nhân thường gặp?

*Đáp án gợi ý:* Loopback thuộc chính container Nginx. Cần gọi backend qua DNS service và port trong network phù hợp, hoặc thiết kế host networking có chủ đích.

**Bài 7 — Rà soát quyền.** Internal server chặn IP lạ và yêu cầu mật khẩu ở `location /`, sau đó người khác thêm `location /debug/` với `return 200`. Cần kiểm tra điều gì?

*Đáp án gợi ý:* Quy tắc xác thực/ACL có áp dụng cho `/debug/` không, hay location mới bỏ qua chúng? Cần kiểm tra kế thừa, quy tắc bảo vệ ở mức server hoặc từng location và đảm bảo debug không tiết lộ dữ liệu.

## 16. Kết luận

Tách virtual host công khai, nội bộ và phục vụ kiểm tra bắt đầu từ việc **phân biệt tên host với phạm vi mạng**. `server_name` giúp Nginx chọn cách xử lý HTTP; `listen` quyết định socket nhận kết nối; DNS giúp client tìm địa chỉ; TLS bảo vệ kết nối và chọn chứng chỉ; firewall/VPN cùng xác thực mới tạo ranh giới truy cập thực tế.

Một hệ thống có thể dùng ba `server` trong cùng Nginx, nhưng mỗi `server` cần rõ **ai được phép đến**, **đến qua IP/cổng nào**, **tên miền và certificate nào**, **được xử lý theo location nào** và **backend nào sẽ nhận request**. Thiết kế và kiểm thử theo các câu hỏi này giúp tránh lộ dashboard nội bộ, endpoint test và dữ liệu quản trị khi mở rộng hệ thống reverse proxy.

### Tài liệu tham khảo chính thức

- [NGINX — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): lựa chọn default server, hostname và virtual host.
- [NGINX — Server names](https://nginx.org/en/docs/http/server_names.html): cú pháp và thứ tự khớp `server_name`.
- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS, SNI và chứng chỉ.
- [NGINX — Core HTTP module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `listen`, `location`, `return`.
- [NGINX — Access module](https://nginx.org/en/docs/http/ngx_http_access_module.html): `allow` và `deny`.
- [NGINX — Auth basic module](https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html): bảo vệ route bằng HTTP Basic.
