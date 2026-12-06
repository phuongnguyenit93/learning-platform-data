# Cho phép hoặc chặn địa chỉ bằng allow và deny

## 1. Kiểm soát truy cập theo địa chỉ IP

Một web server thường công khai nội dung cho mọi người, nhưng một số đường dẫn chỉ dành cho mạng nội bộ, nhóm quản trị hoặc hệ thống giám sát. Nginx có thể giới hạn nguồn truy cập ở tầng HTTP bằng hai directive của module `ngx_http_access_module`:

- `allow` cho phép địa chỉ hoặc mạng khớp với quy tắc.
- `deny` từ chối địa chỉ hoặc mạng khớp với quy tắc.

Hai directive này tạo danh sách kiểm soát truy cập (Access Control List, ACL) theo địa chỉ peer mà Nginx nhận diện. Chúng thường dùng để giới hạn trang quản trị, endpoint nội bộ, dashboard vận hành hoặc vùng tài liệu chỉ dành cho VPN.

`ngx_http_access_module` được build mặc định trong Nginx tiêu chuẩn, trừ khi bản build chủ động tắt module này. Nếu gặp lỗi `unknown directive "allow"` hoặc `"deny"`, hãy kiểm tra binary/package và các tham số build bằng `nginx -V`.

```mermaid
flowchart TD
    R["HTTP request đến Nginx"]
    A["Xác định địa chỉ client hiệu lực"]
    L["Duyệt allow / deny theo thứ tự"]
    M{"Quy tắc đầu tiên khớp?"}
    G["allow: tiếp tục xử lý request"]
    D["deny: trả HTTP 403"]
    F["Không có quy tắc nào khớp<br/>mặc định cho phép"]
    R --> A --> L --> M
    M -->|allow| G
    M -->|deny| D
    M -->|không khớp quy tắc nào| F
```

Bài thuộc chương **Kiểm soát truy cập** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Viết ACL bằng `allow` và `deny` cho một IP, subnet IPv4 hoặc subnet IPv6.
- Giải thích thứ tự kiểm tra, quy tắc khớp đầu tiên và hành vi mặc định.
- Đặt ACL trong đúng context và hiểu quy tắc kế thừa giữa `http`, `server` và `location`.
- Áp dụng ACL cho một virtual host, một đường dẫn hoặc một nhóm HTTP method.
- Cấu hình đúng địa chỉ client khi Nginx đứng sau reverse proxy/load balancer.
- Kiểm thử kết quả, đọc access/error log và nhận biết giới hạn của kiểm soát truy cập bằng IP.

## 2. Cú pháp allow và deny

Hai directive có cú pháp:

```nginx
allow address | CIDR | all | unix:;
deny  address | CIDR | all | unix:;
```

Có thể khai báo một hoặc nhiều directive trong cùng context. Các dạng địa chỉ phổ biến:

| Dạng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| IPv4 đơn | `allow 192.0.2.10;` | Cho phép đúng địa chỉ IPv4 đó |
| IPv4 CIDR | `allow 192.0.2.0/24;` | Cho phép mạng IPv4 có prefix /24 |
| IPv6 đơn | `deny 2001:db8::10;` | Chặn đúng địa chỉ IPv6 đó |
| IPv6 CIDR | `allow 2001:db8:1200::/40;` | Cho phép subnet IPv6 |
| Mọi địa chỉ | `deny all;` | Khớp mọi địa chỉ client |
| Unix domain socket | `allow unix:;` | Khớp kết nối qua Unix-domain socket |

`all` là từ khóa, không phải địa chỉ IP. `unix:` hữu ích khi Nginx nhận request qua Unix domain socket; không nhầm với socket TCP loopback `127.0.0.1`.

### Ví dụ whitelist subnet nội bộ

```nginx
location /admin/ {
    allow 192.0.2.0/24;
    allow 2001:db8:1200::/40;
    deny all;
}
```

Chỉ client thuộc một trong hai subnet được cho phép. Những địa chỉ còn lại khớp `deny all` và bị từ chối.

Các địa chỉ trong ví dụ dùng dải dành cho tài liệu, không phải địa chỉ mạng thật. Khi triển khai, thay bằng CIDR của VPN, mạng quản trị hoặc subnet đã được xác nhận.

## 3. Quy tắc quan trọng: kiểm tra theo thứ tự, quy tắc khớp đầu tiên quyết định

Nginx duyệt các quy tắc `allow`/`deny` theo thứ tự xuất hiện trong cấu hình và dừng tại **quy tắc đầu tiên khớp địa chỉ**. Nếu không có quy tắc nào khớp, truy cập được cho phép.

Ví dụ:

```nginx
location /reports/ {
    deny 192.0.2.17;
    allow 192.0.2.0/24;
    deny all;
}
```

Kết quả:

- `192.0.2.17` khớp quy tắc deny đầu tiên nên bị chặn.
- Các địa chỉ còn lại trong `192.0.2.0/24` khớp allow và được phép.
- Địa chỉ thuộc mạng khác không khớp hai quy tắc đầu, sau đó khớp `deny all` và bị chặn.

Nếu đảo hai dòng đầu:

```nginx
location /reports/ {
    allow 192.0.2.0/24;
    deny 192.0.2.17;
    deny all;
}
```

`192.0.2.17` sẽ được cho phép bởi subnet rule trước khi Nginx xét tới dòng deny cụ thể. Quy tắc deny phía sau không ghi đè quy tắc allow đã khớp.

### Mẫu whitelist an toàn

Khi chỉ muốn một số mạng truy cập, dùng mẫu:

```nginx
allow <trusted-cidr>;
deny all;
```

Đặt các quy tắc ngoại lệ deny cụ thể **trước** quy tắc allow subnet rộng hơn. Kết thúc bằng `deny all` để địa chỉ chưa được liệt kê bị từ chối.

### Vì sao không có deny all thì mạng lạ vẫn truy cập được?

Nếu cấu hình chỉ có:

```nginx
location /internal/ {
    allow 192.0.2.0/24;
}
```

Nginx cho phép subnet đã nêu, nhưng các địa chỉ khác không khớp quy tắc nào nên cũng được cho phép theo mặc định. Đây không phải whitelist. Muốn chỉ cho subnet đã định truy cập, phải có `deny all` sau các quy tắc allow.

## 4. Giới hạn theo context: http, server, location và limit_except

Directive `allow` và `deny` được hỗ trợ trong các context:

- `http`: áp dụng ở phạm vi HTTP chung.
- `server`: áp dụng cho một virtual host.
- `location`: áp dụng cho URI/location cụ thể.
- `limit_except`: áp dụng cho các HTTP method bị giới hạn trong location.

Ví dụ giới hạn cả virtual host quản trị:

```nginx
server {
    listen 443 ssl;
    server_name admin.example.test;

    allow 192.0.2.0/24;
    deny all;

    location / {
        root /srv/www/admin;
    }
}
```

Mọi URI trong server block này đều chịu ACL, trừ khi có cấu hình ở context con thay thế tập quy tắc theo cơ chế kế thừa.

Ví dụ chỉ giới hạn đường dẫn:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    location / {
        proxy_pass http://app_backend;
    }

    location /admin/ {
        allow 192.0.2.0/24;
        deny all;

        proxy_pass http://admin_backend;
    }
}
```

Người dùng vẫn có thể truy cập các URI công khai khác, nhưng `/admin/` chỉ cho phép subnet được khai báo.

## 5. Quy tắc kế thừa allow và deny

Các directive `allow`/`deny` được kế thừa từ cấp cấu hình trước đó **chỉ khi cấp hiện tại không khai báo directive allow hoặc deny nào**. Khi một location có ít nhất một directive trong nhóm này, danh sách ACL từ cấp cha không được tự động ghép vào.

Ví dụ:

```nginx
server {
    allow 192.0.2.0/24;
    deny all;

    location / {
        # Không khai allow/deny nên kế thừa ACL từ server.
        proxy_pass http://app_backend;
    }

    location /status/ {
        allow 198.51.100.10;
        # Có allow ở đây nên danh sách ACL của server không được kế thừa.
        proxy_pass http://status_backend;
    }
}
```

Trong `/status/`, chỉ có quy tắc allow cho `198.51.100.10`. Các địa chỉ khác không khớp quy tắc nào trong context này và mặc định được cho phép. Điều này có thể tạo lỗ hổng nếu người viết tưởng rằng `deny all` ở server vẫn được giữ lại.

Nếu muốn `/status/` kế thừa cùng chính sách whitelist, hãy khai báo lại đầy đủ:

```nginx
location /status/ {
    allow 198.51.100.10;
    allow 192.0.2.0/24;
    deny all;

    proxy_pass http://status_backend;
}
```

### Nguyên tắc khi chia ACL nhiều location

- Nếu location không cần chính sách riêng, đừng khai báo allow/deny; để nó kế thừa.
- Nếu location cần ngoại lệ, viết lại toàn bộ ACL mong muốn tại location đó.
- Kiểm tra location regex, prefix và `^~` để xác định request thực sự rơi vào context nào.
- Dùng `nginx -T` để xem cấu hình đã include và rà các ACL ở cấp cha/con.

Không giả định ACL ở server tự động được cộng với ACL trong location.

## 6. Kết hợp địa chỉ IPv4 và IPv6

Nếu website phục vụ cả IPv4 và IPv6, hãy khai báo cả hai dạng mạng mà tổ chức sử dụng. Ví dụ:

```nginx
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name private.example.test;

    location / {
        allow 192.0.2.0/24;
        allow 2001:db8:1200::/40;
        deny all;

        proxy_pass http://private_backend;
    }
}
```

Khi request tới qua IPv6, Nginx đánh giá địa chỉ IPv6 của peer với các rule IPv6. Không nên giả định rule IPv4 tự động bao phủ IPv6.

Một máy dual-stack có thể được truy cập bằng IPv4 hoặc IPv6 tùy DNS, client và mạng. Nếu chỉ allow IPv4 nhưng quên IPv6, kết quả kiểm soát có thể khác nhau giữa hai đường kết nối. Hãy thử nghiệm riêng cả hai family nếu listener phục vụ cả hai.

### CIDR cần chính xác

Prefix CIDR xác định phạm vi địa chỉ được khớp. Ví dụ `192.0.2.0/24` bao gồm dải từ `192.0.2.0` đến `192.0.2.255`. Prefix càng ngắn thì mạng càng rộng.

Không dùng subnet quá rộng như `0.0.0.0/0` hoặc `::/0` trong whitelist nội bộ. Hai prefix đó lần lượt bao phủ toàn bộ không gian địa chỉ IPv4 và IPv6, làm mất ý nghĩa giới hạn nguồn.

## 7. Giới hạn theo HTTP method với limit_except

`limit_except` cho phép áp dụng ACL cho những method không nằm trong danh sách ngoại lệ của location. Directive `allow` và `deny` có thể đặt trong block này.

Ví dụ cho phép GET/HEAD công khai, nhưng chỉ subnet nội bộ được dùng các method khác:

```nginx
location /documents/ {
    limit_except GET {
        allow 192.0.2.0/24;
        deny all;
    }

    root /srv/www/public;
}
```

Với cấu hình này, các method khác GET (HEAD được xử lý cùng GET trong ngữ cảnh này) bị giới hạn theo ACL. Các client thuộc subnet nội bộ có thể dùng method còn lại; client khác bị từ chối.

Một ứng dụng có thể cần POST để gửi form, PUT/PATCH để cập nhật, DELETE để xóa. Đừng áp dụng ví dụ trên cho API production nếu chưa xác định method hợp lệ và luồng nghiệp vụ. ACL theo IP cũng không thay thế kiểm tra quyền theo user/role ở ứng dụng.

## 8. Kết hợp allow/deny với xác thực bằng satisfy

ACL IP thường được kết hợp với Basic Authentication hoặc cơ chế xác thực khác. Directive `satisfy` quyết định cách Nginx kết hợp kết quả từ access module với các access module khác.

- `satisfy all` (mặc định): mọi cơ chế kiểm tra áp dụng phải thành công.
- `satisfy any`: chỉ cần một cơ chế kiểm tra cho phép là request được tiếp tục.

Ví dụ chỉ cho phép mạng nội bộ **hoặc** người dùng có Basic Authentication hợp lệ:

```nginx
location /ops/ {
    satisfy any;

    allow 192.0.2.0/24;
    deny all;

    auth_basic "Operations";
    auth_basic_user_file /etc/nginx/.htpasswd;

    proxy_pass http://ops_backend;
}
```

Với `satisfy any`, request từ mạng allow có thể qua ACL mà không cần vượt qua Basic Auth; request từ mạng khác vẫn có thể được cho phép nếu xác thực Basic Auth thành công. Nếu dùng `satisfy all`, request phải thỏa cả ACL IP và xác thực.

Đây là quyết định bảo mật quan trọng. Nếu yêu cầu mọi người dùng đều phải đăng nhập, không dùng `satisfy any` theo ví dụ trên. Hãy dùng `satisfy all` hoặc bỏ directive để giữ mặc định.

## 9. Nginx đứng sau reverse proxy hoặc load balancer

Một điểm rất dễ cấu hình sai là địa chỉ nguồn mà Nginx nhìn thấy. Khi client kết nối qua load balancer, socket TCP tới Nginx thường có peer address là IP của load balancer. Khi đó `$remote_addr` có thể là địa chỉ của proxy trung gian, không phải IP client cuối cùng.

Ví dụ:

- Client có IP `198.51.100.25`.
- Load balancer có IP `10.0.0.10`.
- Nginx nhận kết nối TCP từ `10.0.0.10`.
- Nếu chưa cấu hình Real IP module, ACL có thể chỉ nhìn thấy `10.0.0.10`.

Nếu allow IP load balancer ở mọi nơi để "cho qua", mọi client đi qua load balancer có thể được xem như cùng một địa chỉ. Nếu Nginx tin header do client tự gửi, client có thể giả mạo IP nguồn. Cần cấu hình Real IP module để chỉ tin proxy nằm trong trust boundary.

### Ví dụ dùng X-Forwarded-For từ proxy tin cậy

Module `ngx_http_realip_module` cho phép thay địa chỉ client hiệu lực dựa trên header do proxy đáng tin cậy gửi:

```nginx
http {
    set_real_ip_from 10.0.0.10;
    set_real_ip_from 10.0.0.11;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 8080;

        location /admin/ {
            allow 198.51.100.0/24;
            deny all;

            proxy_pass http://admin_backend;
        }
    }
}
```

- `set_real_ip_from` khai báo địa chỉ hoặc CIDR của proxy được phép cung cấp IP client.
- `real_ip_header X-Forwarded-For` chỉ định header mang địa chỉ client.
- `real_ip_recursive on` yêu cầu Nginx tìm địa chỉ không đáng tin cậy cuối cùng trong chuỗi địa chỉ khi header có nhiều hop.

Chỉ thêm các IP/CIDR của proxy thực sự do tổ chức kiểm soát. Không đặt `set_real_ip_from 0.0.0.0/0;` hoặc tin mọi nguồn Internet. Proxy biên cần ghi đè hoặc làm sạch header X-Forwarded-For nhận từ client để chuỗi không thể bị giả mạo.

`ngx_http_realip_module` không được build mặc định trong mọi bản Nginx; kiểm tra `nginx -V` và package/module trước khi dùng. Khi module đã xử lý địa chỉ, access module đánh giá địa chỉ client hiệu lực. Biến `$realip_remote_addr` có thể giúp log địa chỉ peer ban đầu nếu cần so sánh.

### Dùng PROXY protocol

Một số load balancer truyền địa chỉ client bằng PROXY protocol ở tầng kết nối thay vì X-Forwarded-For. Khi đó listener Nginx cần bật `proxy_protocol` và Real IP module cần được cấu hình để đọc header này:

```nginx
server {
    listen 10.0.0.20:8080 proxy_protocol;

    set_real_ip_from 10.0.0.10;
    real_ip_header proxy_protocol;

    location /admin/ {
        allow 198.51.100.0/24;
        deny all;

        proxy_pass http://admin_backend;
    }
}
```

Listener có `proxy_protocol` mong đợi peer phía trước gửi PROXY header. Chỉ dùng khi load balancer được cấu hình tương ứng và cổng đó không mở trực tiếp cho client TCP thông thường. Bảo vệ listener bằng firewall/security group và giới hạn nguồn tới địa chỉ proxy tin cậy.

Nếu cấu hình Real IP chưa có hoặc không đúng, đừng lấy header X-Forwarded-For do client gửi làm căn cứ ACL.

## 10. ACL theo IP không thay thế xác thực và phân quyền

`allow`/`deny` trả lời câu hỏi: "Kết nối từ địa chỉ này có được đi tiếp tới resource không?" Chúng không xác định danh tính người dùng và không biết người dùng có role admin hay quyền xem bản ghi cụ thể.

Các giới hạn cần nhớ:

- Nhiều người dùng có thể cùng xuất hiện dưới một IP công cộng do NAT, VPN hoặc corporate proxy.
- IP nhà/di động có thể thay đổi; whitelist theo IP cá nhân có thể gây gián đoạn.
- Client có thể đi qua IPv4 hoặc IPv6 tùy đường mạng.
- Khi có proxy trung gian, IP peer của Nginx có thể là proxy chứ không phải client.
- ACL không bảo vệ endpoint nếu có đường truy cập khác bỏ qua Nginx.
- ACL không thay thế authentication, authorization, MFA hoặc firewall.

Một mô hình thường dùng là nhiều lớp: firewall/security group giới hạn nguồn ở network edge; Nginx allow/deny giảm bề mặt truy cập ở reverse proxy; ứng dụng xác thực user và kiểm tra quyền cho từng hành động. Các lớp cần có cùng trust model và không được mâu thuẫn.

## 11. Kiểm tra cấu hình và xác minh kết quả

### Kiểm tra cú pháp và cấu hình thực tế

```bash
sudo nginx -t
sudo nginx -T
```

- `nginx -t` kiểm tra cú pháp và khả năng mở các file cấu hình cần thiết.
- `nginx -T` in cấu hình đã nạp, gồm các file include; tìm tất cả dòng `allow`, `deny`, `satisfy` và Real IP directives để rà thứ tự/context.
- Chỉ reload sau khi test thành công.

```bash
sudo systemctl reload nginx
```

Nếu chạy trong container hoặc không dùng systemd, dùng cơ chế reload của môi trường đó.

### Kiểm tra từ nguồn được phép và nguồn bị chặn

Từ một máy nằm trong subnet được allow:

```bash
curl -i https://admin.example.test/admin/
```

Từ một máy nằm ngoài subnet:

```bash
curl -i https://admin.example.test/admin/
```

Kết quả dự kiến:

| Nguồn | Kết quả |
| --- | --- |
| IP khớp rule allow đầu tiên | Request tiếp tục; status do upstream/application quyết định |
| IP khớp rule deny đầu tiên | Nginx trả HTTP 403 |
| IP không khớp rule nào, không có deny all | Được phép theo mặc định |
| IP không khớp allow và gặp deny all | HTTP 403 |

Không thể kiểm tra whitelist từ một máy duy nhất chỉ bằng cách thêm `X-Forwarded-For` vào curl nếu Nginx không có Real IP module và trust proxy được cấu hình. Header đó không đổi địa chỉ peer TCP. Chỉ thử X-Forwarded-For qua proxy đã được cấu hình tin cậy, hoặc thực hiện test từ host/interface có địa chỉ nguồn thật phù hợp.

### Quan sát access log

Có thể ghi lại địa chỉ client hiệu lực, peer ban đầu và status để hỗ trợ điều tra. Ví dụ:

```nginx
http {
    log_format access_audit
        '$remote_addr peer=$realip_remote_addr '
        '[$time_local] "$request" status=$status';

    server {
        access_log /var/log/nginx/access-audit.log access_audit;
    }
}
```

`$realip_remote_addr` chỉ có khi Real IP module được build/nạp; nếu không dùng module, bỏ biến đó khỏi log format. Hạn chế quyền đọc log vì log có thể chứa URI, query string hoặc thông tin vận hành nhạy cảm.

Request bị deny thường tạo response 403 và được ghi vào access log. Error log có thể hữu ích để tìm lỗi cấu hình/module, nhưng không nhất thiết có một dòng riêng cho mọi lần ACL deny ở mọi log level.

## 12. Chẩn đoán lỗi allow/deny

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Địa chỉ ngoài subnet vẫn truy cập được | Thiếu `deny all` hoặc rule allow rộng khớp trước deny cụ thể | Kiểm tra thứ tự; thêm deny all cuối whitelist |
| IP đáng lẽ bị chặn lại được phép | Một rule allow rộng hơn đứng trước deny cụ thể | Đưa deny ngoại lệ lên trước rule subnet |
| Tất cả client bị chặn sau khi thêm ACL | Nginx nhìn thấy IP proxy/LB hoặc subnet allow sai | Kiểm tra `$remote_addr`, peer TCP và cấu hình Real IP |
| ACL ở server không áp dụng trong một location | Location khai allow/deny riêng nên thay toàn bộ ACL kế thừa | Khai lại đầy đủ policy tại location hoặc bỏ ACL con để kế thừa |
| Chỉ IPv4 bị chặn, IPv6 vẫn truy cập | Chỉ cấu hình một address family hoặc listener IPv6 chưa được kiểm tra | Khai báo CIDR IPv4 và IPv6 phù hợp; thử riêng hai đường |
| `unknown directive "set_real_ip_from"` | Real IP module không có trong binary/package | Kiểm tra `nginx -V` và module package |
| Client giả mạo X-Forwarded-For vượt ACL | Tin header từ nguồn không đáng tin hoặc trust proxy quá rộng | Chỉ tin proxy cụ thể; làm sạch header tại proxy biên |
| Listener báo lỗi khi client kết nối trực tiếp | Listener bật `proxy_protocol` nhưng client không gửi PROXY header | Chỉ dùng listener đó sau load balancer tương thích; tách listener public nếu cần |
| IP được allow nhưng vẫn nhận 401 | ACL cho qua nhưng authentication ở module khác chưa thành công | Kiểm tra `satisfy`, Basic Auth, `auth_request` và policy ứng dụng |
| IP ngoài whitelist vẫn truy cập khi bật `satisfy any` | Cơ chế xác thực khác đã cho phép request | Nếu bắt buộc cả IP và login, dùng `satisfy all` |
| `nginx -t` báo duplicate hoặc context error | Đặt directive sai context hoặc cấu hình include trùng | Kiểm tra `nginx -T`, vị trí khai báo và cấu trúc server/location |

### Trình tự khoanh vùng

1. Xác định request đi vào virtual host và location nào.
2. Kiểm tra địa chỉ peer thực tế và địa chỉ client hiệu lực sau Real IP.
3. Duyệt allow/deny theo thứ tự cho tới rule đầu tiên khớp.
4. Kiểm tra `deny all` và quy tắc kế thừa ở location.
5. Kiểm tra `satisfy` cùng Basic Auth hoặc auth_request nếu có.
6. Dùng access log, `nginx -T` và response status để xác minh.
7. Chạy `nginx -t` trước reload và thử lại từ nguồn IPv4/IPv6 phù hợp.

## 13. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Cấu hình `allow 192.0.2.0/24;` có tự động chặn mọi IP khác không?

*Gợi ý:* Không. Nếu không rule nào khớp, mặc định cho phép. Thêm `deny all;` sau allow để tạo whitelist.

**Bài 2.** Trong danh sách `deny 192.0.2.17; allow 192.0.2.0/24; deny all;`, IP `192.0.2.17` nhận kết quả nào?

*Gợi ý:* Bị chặn vì deny cụ thể là rule đầu tiên khớp.

**Bài 3.** Nếu đảo allow subnet lên trước deny cụ thể, chuyện gì xảy ra?

*Gợi ý:* IP trong subnet sẽ khớp allow trước và được phép; deny phía sau không được xét.

**Bài 4.** `deny all;` có ý nghĩa gì trong whitelist?

*Gợi ý:* Chặn mọi địa chỉ không khớp các rule allow đứng trước.

**Bài 5.** Server có allow/deny, location con khai một `allow` riêng. Location đó có giữ nguyên ACL server không?

*Gợi ý:* Không. Khi context con có bất kỳ allow/deny nào, danh sách cấp cha không được kế thừa; cần viết lại toàn bộ policy mong muốn.

**Bài 6.** Vì sao nên khai cả IPv4 và IPv6 khi server nghe hai address family?

*Gợi ý:* Client có thể truy cập qua một trong hai đường. Rule IPv4 không tự bao phủ địa chỉ IPv6.

**Bài 7.** Nginx nằm sau load balancer và `$remote_addr` là IP load balancer. Cần làm gì để ACL dựa trên client IP?

*Gợi ý:* Cấu hình Real IP module, chỉ tin địa chỉ load balancer thực sự và chọn header/protocol mà nó gửi.

**Bài 8.** Có an toàn khi dùng `set_real_ip_from 0.0.0.0/0;` không?

*Gợi ý:* Không. Điều đó khiến mọi nguồn có thể cung cấp địa chỉ giả qua header/protocol; chỉ tin proxy trong trust boundary.

**Bài 9.** `satisfy any` kết hợp allow/deny và Basic Auth có nghĩa gì?

*Gợi ý:* Chỉ cần một cơ chế cho phép request. Người từ IP ngoài whitelist vẫn có thể qua nếu Basic Auth thành công.

**Bài 10.** `limit_except GET` dùng để làm gì?

*Gợi ý:* Áp dụng giới hạn cho các method khác GET trong location; HEAD được xử lý cùng GET.

**Bài 11.** Vì sao thêm `X-Forwarded-For` vào curl không tự thay đổi IP mà Nginx dùng để kiểm tra ACL?

*Gợi ý:* Đây chỉ là HTTP header. Nó không đổi peer address của socket; chỉ Real IP module sau proxy tin cậy mới có thể dùng header đó.

**Bài 12.** Khi một request nhận 403, có thể kết luận chắc chắn allow/deny là nguyên nhân duy nhất không?

*Gợi ý:* Không. 403 cũng có thể do ứng dụng, filesystem permission hoặc một access module khác. Kiểm tra location, log và các module xác thực.

## 14. Checklist triển khai và kết luận

- [ ] Xác định rõ subnet/IP được phép và nguồn cần chặn; xác minh CIDR trước khi deploy.
- [ ] Dùng `allow` cho nguồn tin cậy và `deny all` cuối danh sách khi cần whitelist.
- [ ] Đặt deny ngoại lệ trước allow subnet rộng hơn vì Nginx dừng ở rule đầu tiên khớp.
- [ ] Chọn đúng context: `http`, `server`, `location` hoặc `limit_except`.
- [ ] Rà quy tắc kế thừa: location có allow/deny riêng sẽ không kế thừa danh sách từ cấp cha.
- [ ] Khai báo cả IPv4 và IPv6 nếu server phục vụ hai address family.
- [ ] Nếu đứng sau proxy/LB, xác định peer address và cấu hình Real IP chỉ cho proxy tin cậy.
- [ ] Không tin X-Forwarded-For từ client hoặc mở trust CIDR cho toàn Internet.
- [ ] Kiểm tra `satisfy all/any` khi kết hợp IP ACL với Basic Auth hoặc auth_request.
- [ ] Không xem ACL IP là thay thế authentication, authorization và firewall.
- [ ] Kiểm tra bằng `nginx -T`, `nginx -t`, access log và request từ nguồn thực tế.
- [ ] Reload sau khi test thành công; kiểm thử riêng IPv4, IPv6, nguồn được phép và nguồn bị chặn.

**Kết luận:** `allow` và `deny` tạo ACL theo địa chỉ mà Nginx nhận diện. Nginx xét các rule theo thứ tự và quyết định tại rule đầu tiên khớp; nếu không có rule nào khớp thì mặc định cho phép. Vì vậy whitelist thường kết thúc bằng `deny all`, còn deny ngoại lệ phải đặt trước allow subnet rộng. ACL có thể đặt ở `http`, `server`, `location` hoặc `limit_except`, nhưng một context con khai allow/deny sẽ thay danh sách kế thừa của cấp cha. Khi Nginx đứng sau load balancer, phải cấu hình Real IP và chỉ tin proxy đã xác thực trong trust boundary. IP ACL giúp thu hẹp bề mặt truy cập; authentication và authorization của ứng dụng vẫn quyết định ai được phép thực hiện hành động cụ thể.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html): cú pháp, context, thứ tự allow/deny và `satisfy`.
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): `set_real_ip_from`, `real_ip_header`, `real_ip_recursive` và PROXY protocol.
- [NGINX — ngx_http_core_module: limit_except](https://nginx.org/en/docs/http/ngx_http_core_module.html#limit_except): giới hạn HTTP method trong location.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): cấu hình access log và log format.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): header Forwarded và thông tin proxy trong HTTP.
- [HAProxy — The PROXY protocol specification](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt): metadata địa chỉ peer qua PROXY protocol.
