# Phân biệt DNS phía client với DNS Nginx dùng để tìm upstream

## 1. Một URL công khai, hai lần tìm địa chỉ rất khác nhau

Giả sử người dùng mở:

~~~text
https://shop.example.com/api/orders/42
~~~

Trình duyệt cần tìm **địa chỉ máy chủ nhận HTTPS công khai** cho `shop.example.com`. Sau khi kết nối tới Nginx, Nginx lại cần tìm **địa chỉ ứng dụng phía sau** cho `orders.service.internal` để thực hiện `proxy_pass`. Hai cái tên có thể thuộc hai vùng DNS, hai hệ thống quản trị và hai mạng hoàn toàn khác nhau.

~~~mermaid
flowchart LR
    C["Browser của người dùng"] -->|"DNS phía client:\nshop.example.com → 203.0.113.10"| PUB["Nginx public\n203.0.113.10:443"]
    PUB -->|"DNS phía Nginx:\norders.service.internal → 10.0.2.21"| APP["Backend API\n10.0.2.21:3000"]
    D1["DNS resolver của client"] -. "Trả IP public" .-> C
    D2["DNS nội bộ của Nginx"] -. "Trả IP backend" .-> PUB
~~~

**Điểm cốt lõi: DNS phía client giúp tìm Nginx; DNS phía Nginx giúp tìm upstream.** DNS không phải cơ chế tự chuyển HTTP request. Khi hai lần tìm địa chỉ hoàn tất, các bên vẫn phải mở kết nối TCP/TLS và trao đổi HTTP với nhau.

Trong ví dụ:

- Client truy vấn `shop.example.com` để kết nối tới `203.0.113.10:443`.
- Nginx xử lý HTTP request mang `Host: shop.example.com` hoặc HTTP/2 `:authority` tương ứng và chọn `server`/`location` phù hợp.
- Nginx dùng cấu hình `proxy_pass`/`upstream` để chọn backend `orders.service.internal:3000`.
- Một cơ chế phân giải DNS **ở phía Nginx** tìm IP nội bộ `10.0.2.21`, khi cần.
- Backend nhận HTTP request từ Nginx. Trình duyệt **không cần biết** `orders.service.internal` là gì.

Các IP trong sơ đồ chỉ để minh họa: `203.0.113.0/24` là dải dành cho tài liệu, còn `10.0.0.0/8` là địa chỉ private. Không áp dụng chúng nguyên xi cho mạng thật.

Bài thuộc chương **DNS của upstream** trong mô-đun **NETWORK_PROXY_NGINX**. Nội dung giúp người học thực hành Nginx làm web server và reverse proxy, liên kết virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **ai phân giải hostname nào** trên đường client → Nginx → backend.
2. Giải thích tại sao đổi DNS công khai không nhất thiết đổi backend, và đổi DNS backend không nhất thiết đổi địa chỉ mà client truy cập.
3. Phân biệt cơ chế phân giải tên trong **cấu hình tĩnh**, `proxy_pass` **có biến**, và `upstream server ... resolve` trên bản Nginx hỗ trợ.
4. Cấu hình `resolver`/`resolver_timeout` đúng phía, hiểu DNS TTL, cache và ảnh hưởng của reload.
5. Không nhầm DNS target với HTTP `Host`, TLS SNI, chứng chỉ và chính sách chọn virtual host.
6. Kiểm tra client DNS và upstream DNS độc lập bằng `curl --resolve`, `dig`, log Nginx và một DNS lab cục bộ.
7. Chẩn đoán 502/504, `host not found`, `no resolver defined`, DNS cũ, IPv6, container DNS và những lỗi không thực sự do DNS.

## 2. DNS phía client: tìm điểm vào Nginx

Giả sử public DNS có:

~~~dns
shop.example.com.  300  IN  A     203.0.113.10
~~~

Trình duyệt có thể lấy IP thông qua DNS resolver do hệ điều hành, trình duyệt, mạng doanh nghiệp hoặc một dịch vụ DNS-over-HTTPS sử dụng. Sau đó client kết nối tới IP được trả về và cổng của URL: với HTTPS mặc định là 443.

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant D as DNS phía client
    participant N as Nginx public
    participant B as Backend
    C->>D: A/AAAA shop.example.com?
    D-->>C: 203.0.113.10
    C->>N: TCP/TLS đến 203.0.113.10:443
    Note over C,N: SNI/Host: shop.example.com
    N->>B: HTTP request theo proxy_pass
    B-->>N: HTTP response
    N-->>C: HTTPS response
~~~

**Phân giải tên miền không đồng nghĩa lựa chọn virtual host.** DNS trả một địa chỉ để client kết nối, nhưng khi nhiều tên miền cùng dùng IP Nginx, Nginx còn dùng `listen`, `server_name` và thông tin HTTP để chọn cấu hình cho request.

Với HTTPS, **SNI** trong bắt tay TLS có thể giúp Nginx chọn certificate trước khi xử lý HTTP Host. Nếu client chỉ đổi địa chỉ IP mà gửi SNI/Host không phù hợp, request vẫn có thể nhận chứng chỉ hoặc virtual host không mong muốn.

### Client có thể có nhiều kết quả DNS

| Tình huống | Hành vi có thể xảy ra |
| --- | --- |
| Public DNS có nhiều A records | Client hoặc resolver có thể lựa chọn một trong nhiều IPv4 theo chính sách của chúng. |
| Có AAAA record | Client có thể thử IPv6; kết quả phụ thuộc hệ điều hành, kết nối và thuật toán chọn địa chỉ. |
| Host là CNAME | Client resolver có thể theo chuỗi CNAME để tìm A/AAAA cuối. |
| TTL còn hiệu lực trong cache | Client có thể tiếp tục dùng kết quả cũ cho tới khi cache được làm mới. |
| Browser dùng DoH hoặc DNS cache riêng | Kết quả trên browser có thể khác công cụ kiểm tra DNS ở shell. |
| Client sửa `/etc/hosts` hoặc Windows hosts | Một số cơ chế phân giải tên hệ thống có thể ưu tiên hosts file so với DNS. |

Khi client DNS trỏ sai IP, lỗi có thể xuất hiện **trước khi request tới đúng Nginx**: không kết nối được, kết nối tới server khác, certificate sai hoặc route vào reverse proxy khác. Lỗi này khác việc Nginx đã nhận request nhưng không kết nối được tới backend.

### DNS phía client không biết `upstream` của Nginx

Public DNS không cần xuất bản bản ghi cho `orders.service.internal`. Một backend chỉ có địa chỉ private thường **không nên** phơi ra Internet. Bảo mật phải được thực thi bằng firewall, xác thực, network policy và kiểm soát ingress; không coi tên DNS nội bộ tự nó là biện pháp bảo mật.

## 3. DNS phía Nginx: tìm backend của proxy_pass

Một server block có thể dùng:

~~~nginx
upstream orders_api {
    server orders.service.internal:3000;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate /etc/nginx/tls/shop.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/shop.example.com.key;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://orders_api;
    }
}
~~~

Trong ví dụ này:

- `shop.example.com` là **tên miền client dùng để tìm Nginx và yêu cầu virtual host**.
- `orders_api` là **tên một nhóm upstream do Nginx định nghĩa**, **không phải một tên DNS** cần đem hỏi resolver.
- `orders.service.internal` là **hostname của backend** nằm bên trong nhóm upstream; Nginx cần ánh xạ nó thành IP theo cơ chế phân giải đang được dùng.
- `:3000` là cổng ứng dụng upstream, không phải cổng HTTPS 443 của client.
- `proxy_set_header Host $host;` chuyển hostname Nginx xác định từ HTTP request tới ứng dụng; nó không thay đổi địa chỉ Nginx dùng để kết nối backend.

~~~text
URL client:
  https://shop.example.com/api/orders/42
         └───────────────┘
            hostname công khai; client phải tìm được Nginx

Nginx:
  server_name shop.example.com;
  proxy_pass http://orders_api;
                    └──────┘
                       tên nhóm upstream, không phải hostname DNS

  upstream orders_api {
      server orders.service.internal:3000;
             └─────────────────────┘
              hostname backend; Nginx phải tìm IP phù hợp
  }
~~~

Một ứng dụng có thể sử dụng nhiều hostname upstream khác nhau: `users.service.internal`, `orders.service.internal`, `billing.service.internal`. Trình duyệt vẫn chỉ nhìn thấy `shop.example.com` nếu Nginx là cổng vào duy nhất.

### DNS không thay thế logic route của location

Nếu Nginx có:

~~~nginx
location /api/orders/ {
    proxy_pass http://orders_api;
}

location /api/users/ {
    proxy_pass http://users_api;
}
~~~

Việc request nào đi tới `orders_api` hay `users_api` là quyết định của **location/handler**, không phải vì public DNS phân phối theo đường dẫn. DNS thông thường nhận câu hỏi về tên, không phân tích HTTP path như `/api/orders/42`.

## 4. Bảng so sánh hai phía DNS

| Câu hỏi | DNS phía client | DNS mà Nginx dùng để tìm upstream |
| --- | --- | --- |
| Ai cần kết quả? | Browser, mobile app, hoặc client HTTP. | Tiến trình Nginx trên host/container/pod. |
| Tên thường được hỏi | `shop.example.com`. | `orders.service.internal`. |
| IP thường nhận | IP public của Nginx/LB/CDN. | IP private hoặc service IP của backend. |
| Mạng và resolver | ISP, doanh nghiệp, DoH, OS/browser. | Cơ chế hệ thống tại lúc nạp cấu hình hoặc Nginx `resolver` runtime. |
| Cổng kết nối | Cổng từ URL, ví dụ 443. | Cổng từ `proxy_pass` hoặc `upstream server`, ví dụ 3000. |
| Có quyết định HTTP route không? | Không. | Không; Nginx `location`/`upstream` quyết định route. |
| Có tự chọn certificate không? | Không; SNI/certificate thuộc TLS. | Không; `proxy_ssl_*` điều khiển TLS tới backend. |
| DNS đổi thì ai cần cập nhật? | Cache DNS của client và những tầng liên quan. | Trạng thái phân giải tên backend trong Nginx, tùy cách cấu hình. |
| Công cụ xác minh | `dig shop.example.com`, `curl --resolve`, browser DevTools. | `getent`, `dig` từ môi trường Nginx, `resolver`, Nginx error/access log. |

**Một lỗi DNS client** có thể khiến người dùng không bao giờ đến đúng IP Nginx. **Một lỗi DNS upstream** thường chỉ xuất hiện **sau khi Nginx đã nhận request**, ví dụ Nginx báo 502 và error log ghi lỗi phân giải backend.

## 5. Ba cách Nginx tìm địa chỉ upstream: thời điểm rất quan trọng

Đây là phần dễ gây hiểu nhầm khi cấu hình chạy được một thời gian rồi backend đổi IP. Ba kiểu dưới đây **không có thời điểm phân giải giống nhau**.

### 5.1. Hostname tĩnh trong proxy_pass hoặc upstream server

Ví dụ một backend được viết cố định:

~~~nginx
location /api/ {
    proxy_pass http://orders.service.internal:3000;
}
~~~

Hoặc:

~~~nginx
upstream orders_api {
    server orders.service.internal:3000;
}

location /api/ {
    proxy_pass http://orders_api;
}
~~~

Trong các cấu hình **tĩnh thông thường**, Nginx phân giải hostname backend khi **đọc và nạp cấu hình** (khởi động hoặc reload), sử dụng cơ chế phân giải tên của môi trường chạy Nginx. Kết quả IP thu được thường được giữ để sử dụng theo cấu hình đã nạp, **không tự thay đổi ngay chỉ vì TTL DNS đã hết**.

Hệ quả:

- Nếu hostname không thể phân giải lúc khởi động/reload, `nginx -t` hoặc việc nạp cấu hình có thể thất bại với lỗi dạng `host not found in upstream`.
- Nếu IP backend đổi sau khi Nginx đã khởi động, những worker dùng cấu hình cũ có thể vẫn kết nối IP cũ.
- Reload cấu hình có thể khiến Nginx tra cứu lại hostname trong mô hình tĩnh, nhưng không nên coi reload liên tục là giải pháp DNS discovery lâu dài.
- Hành vi khi một hostname có nhiều A/AAAA record, số IP được đưa vào nhóm và cách chọn peer còn phụ thuộc ngữ nghĩa upstream và phiên bản, nên phải kiểm tra trên môi trường thực.

**Rất quan trọng:** chỉ thêm dòng `resolver 10.0.0.53;` vào `http` không nhất thiết biến một hostname **tĩnh** trong `proxy_pass` thành backend được cập nhật IP liên tục. Muốn cập nhật động cần dùng cơ chế mà Nginx hỗ trợ cho chính kiểu đích đó.

### 5.2. Hostname trong proxy_pass có biến

Ví dụ:

~~~nginx
server {
    listen 8080;
    server_name shop.example.com;

    # DNS resolver phải có thể truy cập được từ Nginx.
    resolver 10.0.0.53 valid=30s;
    resolver_timeout 2s;

    location /api/ {
        set $backend_host orders.service.internal;
        proxy_set_header Host $host;

        proxy_pass http://$backend_host:3000;
    }
}
~~~

Khi một biểu thức `proxy_pass` chứa biến và tạo ra hostname, Nginx thường phải xác định tên đó **khi xử lý request**. Nếu tên do biến tạo ra không khớp tên upstream group đã định nghĩa và không phải IP literal, Nginx cần **`resolver` của Nginx** để phân giải.

Nếu thiếu `resolver`:

- `nginx -t` có thể vẫn báo hợp lệ vì hostname chỉ xuất hiện khi biến được đánh giá.
- Request thực lại có thể thất bại, Nginx tạo **502** và error log ghi `no resolver defined to resolve ...`.
- DNS của máy vẫn có thể hoạt động với `getent hosts` nhưng Nginx vẫn thất bại trong cơ chế phân giải runtime, vì đây là hai đường giải tên khác nhau.

`resolver 10.0.0.53 valid=30s;` là **DNS IP minh họa**, phải thay bằng resolver thật trong mạng Nginx. `valid` điều chỉnh thời gian cache kết quả theo chính sách Nginx. `resolver_timeout` giới hạn thời gian chờ của quá trình phân giải.

Một cách viết giữ nguyên request URI gốc khi cần:

~~~nginx
location /api/ {
    set $backend_host orders.service.internal;
    proxy_pass http://$backend_host:3000$request_uri;
}
~~~

Nếu trước đó URI đã được `rewrite` thay đổi và backend cần **URI hiện tại**, hãy cân nhắc `$uri$is_args$args` thay vì `$request_uri`. Việc thêm URI vào `proxy_pass` **có biến** cũng đổi quy tắc ánh xạ tiền tố so với `proxy_pass` tĩnh có phần URI; phải kiểm thử riêng URI/query, không chỉ DNS.

### 5.3. Dynamic resolution trong một upstream group

Ở những phiên bản/sản phẩm Nginx có hỗ trợ `server ... resolve` trong HTTP upstream, có thể dùng mẫu:

~~~nginx
upstream orders_api {
    zone orders_api 64k;
    resolver 10.0.0.53 valid=30s;
    resolver_timeout 2s;

    server orders.service.internal:3000 resolve;
}

server {
    listen 8080;
    server_name shop.example.com;

    location /api/ {
        proxy_pass http://orders_api;
    }
}
~~~

Đây là **mẫu có điều kiện theo phiên bản/build**. Các phiên bản NGINX Plus và Nginx Open Source ở những mốc khác nhau có khả năng hỗ trợ `resolve`, `resolver` trong context `upstream` và cơ chế cập nhật động khác nhau. Trước khi dùng, phải kiểm tra **tài liệu chính xác cho phiên bản đang triển khai** và `nginx -t`; không mặc định mọi gói Nginx cũ đều chấp nhận các directive này.

Với bản hỗ trợ, mục tiêu của `resolve` là **theo dõi thay đổi DNS của hostname upstream** mà không cần viết biến trong `proxy_pass` cho mọi request. `zone` cung cấp shared memory zone cần thiết cho cơ chế quản lý/cập nhật cấu hình upstream tương ứng. Không coi nó là active health check hay một dịch vụ service discovery đầy đủ.

### Bảng quyết định

| Kiểu cấu hình | Thời điểm tìm IP | Có cần `resolver` runtime? | Điều cần nhớ |
| --- | --- | --- | --- |
| `proxy_pass http://api.internal:3000;` | Thường khi nạp cấu hình tĩnh. | Không tự động chỉ vì có tên. | IP có thể cũ đến khi reload. |
| `upstream pool { server api.internal:3000; }` | Thường khi nạp cấu hình tĩnh. | Không tự động. | Tên pool không phải DNS; member được phân giải theo cách tĩnh. |
| `proxy_pass http://$backend_host:3000;` | Khi request cần đánh giá biến, có cache DNS. | Thường **cần** nếu là hostname ngoài upstream group. | Thiếu resolver có thể gây 502 runtime. |
| `upstream ... server api.internal:3000 resolve;` | Theo cơ chế cập nhật DNS runtime của bản hỗ trợ. | **Cần cấu hình resolver** phù hợp. | Phụ thuộc version/build và shared zone. |
| `proxy_pass http://127.0.0.1:3000;` | Không cần tra DNS cho IP literal. | Không. | Loopback thuộc namespace mạng của Nginx. |
| `proxy_pass http://pool;` với `upstream pool` | Truy cập nhóm đã định nghĩa. | Không cần DNS để tìm **tên pool**. | Các thành viên của pool vẫn có cách phân giải riêng. |

## 6. Chọn DNS resolver đúng nơi Nginx chạy

`resolver` không phải một keyword bảo Nginx “dùng DNS công khai”. Nó cần **địa chỉ máy chủ DNS có thể kết nối được từ tiến trình Nginx**.

~~~nginx
resolver 10.0.0.53 valid=30s;
resolver_timeout 2s;
~~~

Nginx HTTP hỗ trợ `resolver` ở những context như `http`, `server` và `location` theo tính năng/module. Một số cách cấu hình upstream động có resolver riêng ở context `upstream`; kiểm tra version trước khi sao chép ví dụ.

### Host Linux hoặc VM

- Hệ điều hành thường có cấu hình DNS ở `/etc/resolv.conf`, dịch vụ systemd-resolved, NetworkManager hoặc resolver tương tự.
- `getent hosts orders.service.internal` quan sát cách **cơ chế phân giải tên của hệ thống** xử lý, có thể gồm `/etc/hosts` và NSS.
- `dig orders.service.internal` thường hỏi DNS theo thiết lập công cụ; **không tương đương** kiểm tra `/etc/hosts`.
- `dig @10.0.0.53 orders.service.internal A` kiểm tra một DNS server cụ thể.
- Nginx runtime `resolver` cần được khai báo đúng và không nên kỳ vọng nó tự đọc mọi alias trong `/etc/hosts`.

### Docker container

Trong một Docker network có DNS nhúng, thường thấy:

~~~nginx
resolver 127.0.0.11 valid=10s;
~~~

Địa chỉ `127.0.0.11` là DNS nhúng của nhiều cấu hình Docker networking, **không phải DNS mặc định của mọi máy chủ hoặc container runtime**. Đừng chép nguyên giá trị này lên host Linux bên ngoài container hoặc một Kubernetes pod rồi kỳ vọng nó tồn tại.

Khi Nginx chạy trong container:

- `127.0.0.1` trong `proxy_pass` là **loopback của container Nginx**, không phải host hoặc container backend.
- Tên service của Compose có thể phân giải **chỉ khi** các container cùng network và DNS có hỗ trợ.
- Một tên backend có thể không tồn tại lúc Nginx nạp cấu hình tĩnh, làm Nginx không khởi động được; khi có service discovery động, cần chọn cơ chế giải tên phù hợp.
- Container mới có thể nhận IP khác. Một tên service còn nguyên **không đảm bảo** IP tĩnh đã được Nginx nạp ban đầu vẫn đúng.

### Kubernetes

Một pod Nginx có thể cần phân giải tên như:

~~~text
orders-api.default.svc.cluster.local
~~~

Địa chỉ trên chỉ là **một mẫu FQDN service trong cluster**, không phải dịch vụ có sẵn trong máy của bạn. Resolver của pod có thể được cấu hình qua `/etc/resolv.conf`, DNS cluster và namespace/search domain. Không tự lấy DNS từ laptop rồi đưa vào Nginx trong pod.

Khi Kubernetes Service có ClusterIP ổn định, Nginx có thể kết nối tới **Service IP** thông qua việc phân giải tên tĩnh trong một số kiến trúc; Kubernetes chuyển tiếp tới các pod backend theo cơ chế riêng. Khi dùng **headless Service**, DNS có thể trả nhiều IP pod và thay đổi theo deployment, nên cách cập nhật DNS của Nginx trở nên quan trọng hơn.

**Phân biệt:** Kubernetes Service và Nginx HTTP upstream đều có thể làm cân bằng tải, nhưng chúng là hai tầng khác nhau. Không mặc định Nginx sẽ tự biết từng pod đã sẵn sàng chỉ vì nó thấy một tên Service.

## 7. TTL, cache và đổi IP backend

DNS có thể trả:

~~~dns
orders.service.internal.  30  IN  A  10.0.2.21
~~~

Sau khi deployment, record đổi thành:

~~~dns
orders.service.internal.  30  IN  A  10.0.2.22
~~~

**Điều gì xảy ra tiếp theo phụ thuộc cách Nginx tìm IP**:

1. Nếu Nginx dùng phân giải **tĩnh lúc nạp cấu hình**, cấu hình hiện tại có thể vẫn chứa `10.0.2.21` sau khi DNS thay đổi; TTL ở DNS không buộc Nginx tự nạp lại static config.
2. Nếu Nginx dùng biến và runtime `resolver`, nó có thể truy vấn lại khi cache DNS hết thời hạn áp dụng, rồi kết nối IP mới cho những request tiếp theo.
3. Nếu dùng `upstream server ... resolve` trên bản hỗ trợ, Nginx có thể cập nhật những địa chỉ thành viên theo kết quả DNS và shared zone.
4. Những kết nối TCP đang mở hoặc upstream keepalive hiện có **không tự biến thành kết nối đến IP mới** chỉ vì record thay đổi. Cần xét lifecycle/keepalive/draining của kết nối.

### `valid` không phải “cứ mỗi request hỏi DNS”

~~~nginx
resolver 10.0.0.53 valid=15s;
~~~

`valid=15s` cho phép điều chỉnh thời gian Nginx xem kết quả phân giải còn hợp lệ. Kết quả có thể được cache trong thời gian này, không phải mỗi request đều truy vấn DNS; ngược lại, thay đổi DNS cũng không thể được bảo đảm xuất hiện tức thì trong tất cả các kết nối.

### DNS failover khác HTTP failover

| Cơ chế | Dựa trên | Hạn chế |
| --- | --- | --- |
| Đổi A/AAAA record của hostname backend | Cập nhật tên → IP trong DNS. | TTL/cache, existing connections, DNS propagation và IP có thể không khỏe. |
| Nginx `upstream` nhiều server | Thuật toán chọn backend, trạng thái/passive failure, retry. | Không tự khắc phục DNS/ứng dụng nếu tất cả peer lỗi. |
| Nginx `backup` | Chỉ chọn standby khi primary không khả dụng theo thuật toán/trạng thái. | Không tự tạo active health check hoặc đồng bộ dữ liệu. |
| Nginx `proxy_next_upstream` | Thử peer khác khi gặp các điều kiện cho phép. | Không thể retry tùy ý sau khi response đã gửi client; rủi ro với POST. |
| Kubernetes Service / LB hạ tầng | Route theo endpoints/pods hoặc cơ chế LB riêng. | Có hành vi, readiness và failure semantics độc lập với Nginx. |

Đừng dùng DNS round robin như một giải pháp tương đương hoàn toàn cho upstream balancing có health/failure policy. Nhiều IP trong DNS không đồng nghĩa mọi IP đều khỏe, và một DNS resolver có thể trả/cached kết quả khác nhau theo thời điểm.

## 8. DNS target không phải HTTP Host và cũng không phải TLS SNI

Một request HTTPS có thể dùng **ba tên**:

~~~text
Client URL & SNI:
    shop.example.com

Backend DNS hostname:
    orders.service.internal

HTTP Host gửi upstream:
    shop.example.com  (nếu proxy_set_header Host $host;)
~~~

Những tên này có thể bằng nhau trong một thiết kế, nhưng **không bắt buộc**.

### 8.1. HTTP Host của request tới backend

Ví dụ:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_pass http://orders.service.internal:3000;
}
~~~

`$host` biểu diễn hostname mà Nginx xác định từ request. Backend có thể nhận `Host: shop.example.com`, trong khi socket được mở tới IP phân giải từ `orders.service.internal`.

Nếu backend dùng virtual host chỉ chấp nhận hostname nội bộ, có thể cần:

~~~nginx
proxy_set_header Host orders.service.internal;
~~~

Ngược lại, nếu backend tạo absolute URLs, tenant routing hoặc CORS theo hostname công khai, việc gửi hostname nội bộ có thể dẫn đến redirect sai và cookie domain sai. Chọn Host theo **hợp đồng ứng dụng**, không theo suy đoán từ DNS.

### 8.2. TLS giữa Nginx và backend

Giả sử upstream cũng dùng HTTPS:

~~~nginx
location /api/ {
    proxy_pass https://orders.service.internal:443;

    proxy_ssl_server_name on;
    proxy_ssl_name orders.service.internal;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    proxy_set_header Host $host;
}
~~~

Các file CA/chứng chỉ phải tồn tại và backend phải có TLS hợp lệ. `proxy_ssl_server_name on` bật gửi SNI tới upstream, `proxy_ssl_name` xác định tên dùng cho SNI và xác minh hostname khi cấu hình tương ứng. `proxy_ssl_verify on` yêu cầu xác minh chứng chỉ bằng CA tin cậy.

**Không nhầm hai chặng TLS**:

- `ssl_certificate`/`ssl_certificate_key` trong server HTTPS Nginx phục vụ **client → Nginx**.
- `proxy_ssl_*` phục vụ **Nginx → HTTPS backend**.

Nếu DNS backend đúng nhưng SNI không khớp certificate, bạn vẫn có thể nhận 502. **Không tắt xác minh chứng chỉ** để “sửa DNS” khi lỗi thực sự là TLS trust/name mismatch.

## 9. Bộ câu hỏi chẩn đoán theo đường đi thực tế

Khi người dùng báo “không vào được site” hoặc “Nginx trả 502”, hỏi theo thứ tự:

~~~mermaid
flowchart TD
    A["Client truy cập hostname public"] --> B{"Client có tìm được IP\nvà kết nối đúng Nginx?"}
    B -->|"Không"| C["DNS client / CDN / public LB / TLS ingress"]
    B -->|"Có"| D{"Nginx chọn đúng server/location?"}
    D -->|"Không"| E["listen, Host, SNI, server_name, location"]
    D -->|"Có"| F{"Backend là IP, upstream group\nhay hostname cần DNS?"}
    F --> G["Xem cách Nginx phân giải:\nstatic, variable resolver hoặc resolve"]
    G --> H{"Tìm được backend IP?"}
    H -->|"Không"| I["DNS runtime, resolver,\nTTL, service discovery"]
    H -->|"Có"| J{"Kết nối/TLS/HTTP backend tốt?"}
    J -->|"Không"| K["Firewall, port, container network,\nSNI, app health và timeout"]
    J -->|"Có"| L["Kiểm tra status, headers,\nURI và cache"]
~~~

### 9.1. Client không đến được đúng Nginx

Biểu hiện:

- Trình duyệt báo không phân giải được tên public.
- DNS client trỏ sang IP cũ, kết nối tới proxy khác.
- Certificate public sai vì client đến host/IP không đúng.

Kiểm tra ở phía client:

~~~bash
dig shop.example.com A
dig shop.example.com AAAA
curl -vk https://shop.example.com/
~~~

`curl -k` bỏ xác minh certificate và **chỉ nên dùng như thao tác chẩn đoán TLS trên môi trường kiểm soát**. Không dùng `-k` để khẳng định kênh HTTPS an toàn; nên chạy lại không `-k` và sửa certificate.

Nếu Nginx không có request tương ứng trong access log, cần điều tra DNS public, CDN, load balancer hoặc firewall trước khi sửa `proxy_pass`.

### 9.2. Client vào Nginx nhưng Nginx không tìm được backend

Dấu hiệu:

- Trang static hoặc `/health-nginx` trả 200, nhưng route proxy trả 502.
- Error log có `host not found in upstream` khi nạp cấu hình, hoặc `no resolver defined to resolve` khi request chạy.
- Nginx phân giải sai IP cũ vì cơ chế static hoặc cache runtime.

Kiểm tra **trên host/container/pod đang chạy Nginx**:

~~~bash
getent hosts orders.service.internal
dig orders.service.internal A
dig @10.0.0.53 orders.service.internal A
~~~

Không nhất thiết mọi máy đều có `getent` hoặc `dig`; trong container tối giản có thể phải dùng công cụ DNS phù hợp được cho phép. `dig` có thể hiển thị bản ghi DNS, còn `getent` có thể đọc cả hosts file theo chính sách NSS của hệ điều hành; vì vậy chúng **không nhất thiết cho cùng kết quả**.

### 9.3. Nginx tìm được IP nhưng không kết nối được

Đây **không còn là lỗi phân giải tên thuần túy**. Có thể là:

- Backend không lắng nghe port.
- Host firewall/network policy chặn cổng.
- IP thuộc container/pod/mạng khác không có route.
- Backend dùng HTTPS nhưng Nginx thử HTTP hoặc ngược lại.
- TLS upstream sai SNI/certificate.
- Backend hết connection slots hoặc xử lý request quá chậm.

Kiểm tra socket và backend trực tiếp từ nơi Nginx chạy:

~~~bash
curl -i --connect-timeout 2 http://10.0.2.21:3000/health
sudo ss -ltnp
~~~

Địa chỉ trên là minh họa. Với backend HTTPS, phải dùng đúng hostname/SNI và chứng chỉ khi test; kết nối trực tiếp tới IP rồi bỏ Host/SNI có thể tạo lỗi giả.

### 9.4. Nginx kết nối được nhưng backend trả 404/503

Một HTTP 404 hợp lệ từ ứng dụng thường là vấn đề URI/route hoặc resource không tồn tại, **không chứng minh DNS sai**. Một HTTP 503 hợp lệ có thể do app chủ động bảo trì hoặc dependency lỗi.

Để biết status từ đâu:

- `$status`: status phía client.
- `$upstream_addr`: địa chỉ peer Nginx đã thử.
- `$upstream_status`: status của các lần thử upstream, nếu có.
- `$upstream_connect_time`: thời gian thiết lập kết nối tới upstream.
- `$upstream_header_time`: thời gian nhận response headers.
- Error log: mô tả connect, DNS, TLS hoặc read header error.

Một status 502/504 do Nginx tạo cần được phân biệt với một backend HTTP gateway phía sau **tự trả** 502/504. Chỉ nhìn status code không đủ kết luận nguồn lỗi.

## 10. Thử bằng curl --resolve: chứng minh DNS client độc lập

Giả sử chưa có DNS public cho `front.lab.test` nhưng Nginx đã lắng nghe ở `127.0.0.1:18080`.

Lệnh:

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/
~~~

Nói với **curl phía client**: “đối với hostname `front.lab.test` và port 18080, kết nối tới IP `127.0.0.1`”. URL và Host vẫn là `front.lab.test`. Tên `front.lab.test` **không phải** được DNS public tạo ra chỉ vì curl chạy thành công.

`--resolve` hữu ích để:

- Kiểm thử virtual host trước khi cập nhật bản ghi DNS công khai.
- So sánh site trước/sau khi đổi public IP.
- Bypass DNS cache phía client để điều tra đường tới Nginx.
- Kiểm thử HTTPS **giữ hostname trong URL** để curl có thể dùng SNI/kiểm tra certificate đúng theo hostname, nếu certificate hợp lệ.

**`curl --resolve` chỉ ảnh hưởng địa chỉ mà curl dùng để tới Nginx. Nó không can thiệp vào Nginx resolver, backend IP hoặc DNS của upstream.**

Với HTTPS, ví dụ đúng ý nghĩa là:

~~~bash
curl -i --resolve shop.example.com:443:203.0.113.10 \
  https://shop.example.com/api/health
~~~

Địa chỉ 203.0.113.10 ở đây chỉ minh họa và sẽ không truy cập được trong lab thực nếu không có một máy ở IP đó. Bạn cần thay bằng IP server được phép thử. Tên hostname vẫn dùng cho SNI và kiểm tra certificate, khác với việc kết nối `https://203.0.113.10/` rồi chỉ đặt header Host.

## 11. Lab tự chứa: DNS client và DNS upstream trong hai ngữ cảnh riêng

Bài lab này sử dụng:

- Một **Nginx** lắng nghe `127.0.0.1:18080` cho client.
- Cùng Nginx lắng nghe `127.0.0.1:18181` để giả lập backend.
- Một DNS UDP server **chỉ chạy trong lab trên `127.0.0.1:15353`**, trả A record cho `api.backend.lab.test`.
- `curl --resolve` để ánh xạ **tên public `front.lab.test`** về `127.0.0.1` ở phía client.

Nhờ hai hostname và hai cơ chế phân giải tách biệt, ta có thể quan sát DNS upstream thật sự mà **không cần sửa DNS public hoặc sửa `/etc/hosts`**.

**Điều kiện:** Nginx và Node.js đã cài, các port 15353/18080/18181 chưa bị chiếm, có quyền sửa cấu hình Nginx trên **máy lab**, DNS UDP cục bộ không bị firewall chặn. Đây là ví dụ thực hành để người học tự tạo tệp bên ngoài dự án học liệu; bài học này **không yêu cầu worker tạo thêm bất kỳ tệp nào**.

### 11.1. DNS UDP server minh họa

Tạo tệp `dns-lab.js` trong thư mục thực hành, với nội dung:

~~~javascript
const dgram = require("node:dgram");

const dns = dgram.createSocket("udp4");
const allowedName = "api.backend.lab.test";

dns.on("message", (packet, peer) => {
  // Chỉ xử lý một câu hỏi A đơn giản, không dùng làm DNS production.
  if (packet.length < 17) return;

  let offset = 12;
  const labels = [];

  while (offset < packet.length && packet[offset] !== 0) {
    const len = packet[offset];
    if (len > 63 || offset + 1 + len >= packet.length) return;
    labels.push(packet.toString("ascii", offset + 1, offset + 1 + len));
    offset += 1 + len;
  }

  if (offset + 5 > packet.length) return;
  const qtype = packet.readUInt16BE(offset + 1);
  const qclass = packet.readUInt16BE(offset + 3);
  const name = labels.join(".").toLowerCase();
  const question = packet.subarray(12, offset + 5);

  const success = name === allowedName && qtype === 1 && qclass === 1;
  const knownName = name === allowedName;

  const header = Buffer.from(packet.subarray(0, 12));
  // QR=1, recursion available, no error for an AAAA query of known name.
  header.writeUInt16BE(knownName ? 0x8180 : 0x8183, 2);
  header.writeUInt16BE(1, 4);
  header.writeUInt16BE(success ? 1 : 0, 6);
  header.writeUInt16BE(0, 8);
  header.writeUInt16BE(0, 10);

  const answer = success
    ? Buffer.from([
        0xc0, 0x0c,  // Trỏ lại tên ở question
        0x00, 0x01,  // TYPE=A
        0x00, 0x01,  // CLASS=IN
        0x00, 0x00, 0x00, 0x05, // TTL=5 giây
        0x00, 0x04,  // IPv4 gồm 4 byte
        127, 0, 0, 1
      ])
    : Buffer.alloc(0);

  const response = Buffer.concat([header, question, answer]);
  dns.send(response, peer.port, peer.address);

  console.log("DNS:", name, "qtype=", qtype,
              "answer=", success ? "127.0.0.1" : "(none)");
});

dns.bind(15353, "127.0.0.1", () => {
  console.log("Lab DNS listening on 127.0.0.1:15353/udp");
});
~~~

Đây là **DNS server cực tối giản chỉ để học**: trả một A record đã định nghĩa và xử lý cơ bản câu hỏi khác; không có chống abuse, DNSSEC, forwarding, TCP fallback, nhiều question hay kiểm tra mọi trường hợp protocol. Không chạy nó trên interface công khai hoặc dùng làm DNS resolver production.

Chạy trong terminal lab:

~~~bash
node dns-lab.js
~~~

Trong terminal khác, nếu máy có `dig`:

~~~bash
dig @127.0.0.1 -p 15353 api.backend.lab.test A
~~~

Kỳ vọng nhận `127.0.0.1` với TTL minh họa 5 giây. Việc DNS lab biết `api.backend.lab.test` **không làm browser/client tự biết hostname `front.lab.test`**.

### 11.2. Cấu hình Nginx cho hai route

Đặt các khối sau trong một tệp được `http` include. Không thêm `http { ... }` bên ngoài nếu tệp đã nằm trong HTTP context:

~~~nginx
log_format dns_lab_trace
    'host="$host" request="$request_uri" '
    'server_ip="$server_addr" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect="$upstream_connect_time"';

server {
    listen 127.0.0.1:18080 default_server;
    server_name front.lab.test;

    access_log /var/log/nginx/dns-lab-access.log dns_lab_trace;
    error_log  /var/log/nginx/dns-lab-error.log warn;

    # Resolver động nằm ở phía Nginx.
    resolver 127.0.0.1:15353 valid=5s ipv6=off;
    resolver_timeout 2s;

    location = /health-nginx {
        default_type text/plain;
        return 200 "nginx-ok host=$host\n";
    }

    # Không cần DNS upstream vì proxy_pass dùng IP literal.
    location /direct/ {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:18181;
    }

    # Nginx phải dùng DNS runtime để tìm api.backend.lab.test.
    location /dynamic/ {
        set $backend_name api.backend.lab.test;

        proxy_set_header Host $host;
        proxy_pass http://$backend_name:18181;
    }
}

# Backend giả lập trả về hostname và URI thực sự nhận được.
server {
    listen 127.0.0.1:18181;
    server_name backend.lab.test;

    location / {
        default_type text/plain;
        return 200 "backend-ok host=$host uri=$request_uri\n";
    }
}
~~~

**Giải thích:** `proxy_pass http://127.0.0.1:18181;` không cần DNS. Trong `/dynamic/`, biến `$backend_name` tạo hostname và Nginx dùng `resolver 127.0.0.1:15353` để hỏi DNS lab. DNS lab trả `127.0.0.1`, Nginx nối `:18181` và kết nối đến backend giả lập.

Cả hai route đều dùng `proxy_pass` **không có phần URI**, nên với những request chưa rewrite, backend thấy path tương ứng `/direct/...` hoặc `/dynamic/...`. Đây là lựa chọn có chủ ý nhằm tách thử nghiệm DNS khỏi cơ chế thay prefix của `proxy_pass`.

### 11.3. Kiểm tra Nginx, rồi mới nạp cấu hình

Trong môi trường Linux có systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Chỉ reload nếu `nginx -t` thành công.** Nếu Nginx chưa chạy, khởi động theo môi trường. Trong container không dùng systemd, sử dụng cơ chế điều khiển Nginx tương ứng.

Tìm các listener `127.0.0.1:18080` và `127.0.0.1:18181`. DNS lab chạy UDP ở port `15353`, vì vậy `ss -ltnp` (chỉ TCP) **không hiển thị DNS UDP**; có thể dùng:

~~~bash
ss -lunp
~~~

Đừng cấu hình lab trên các cổng đang được một ứng dụng khác sử dụng. Kiểm tra Nginx đã include tệp bằng cách xem cấu hình hiệu lực trên máy lab nếu cần (`nginx -T`).

### 11.4. Kiểm tra client DNS mà không cần DNS public

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/health-nginx
~~~

Kết quả dự kiến:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

nginx-ok host=front.lab.test
~~~

Request này xác nhận client tới đúng Nginx listener với hostname công khai **`front.lab.test`**. DNS lab không cần phục vụ tên đó. Không có upstream, nên `$upstream_addr` của request thường rỗng/`-`.

### 11.5. Kiểm tra route dùng IP literal

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/direct/test?x=1
~~~

Dự kiến:

~~~text
backend-ok host=front.lab.test uri=/direct/test?x=1
~~~

Với route này, Nginx không cần gửi câu hỏi cho DNS `api.backend.lab.test`. Log upstream có thể chỉ `127.0.0.1:18181`, nhưng **đây là IP được cấu hình trực tiếp**, không phải kết quả từ DNS runtime.

### 11.6. Kiểm tra route phải hỏi DNS upstream

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/dynamic/test?x=2
~~~

Kỳ vọng:

~~~text
backend-ok host=front.lab.test uri=/dynamic/test?x=2
~~~

Trong terminal Node DNS lab, lúc Nginx chưa có kết quả còn hiệu lực, bạn sẽ thấy log tương tự:

~~~text
DNS: api.backend.lab.test qtype= 1 answer= 127.0.0.1
~~~

Hai điều xảy ra **độc lập**:

- Client `curl` dùng `--resolve` để tìm Nginx từ tên `front.lab.test`.
- Nginx dùng DNS server UDP của lab để tìm backend từ tên `api.backend.lab.test`.

Nếu `curl --resolve` vẫn đúng nhưng DNS lab tắt, request `/health-nginx` và `/direct/` có thể vẫn thành công, còn `/dynamic/` có thể lỗi sau khi cache runtime hết hạn hoặc Nginx cần phân giải lại. Đây là phép thử **phân tách hai hướng DNS** rõ ràng.

### 11.7. Gây lỗi DNS upstream một cách có kiểm soát

Chỉ trong lab, dừng tiến trình `node dns-lab.js` bằng Ctrl+C. Chờ cho cache Nginx hết hiệu lực theo `valid=5s`, hoặc dùng một instance/lượt thử mới để quan sát quá trình cần phân giải.

Gửi lại:

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/dynamic/test?x=3
~~~

Vì Nginx cần DNS runtime nhưng không còn DNS responder, request có thể kết thúc với **502** sau khoảng resolver timeout và error log về phân giải tên thất bại. Không ấn định chính xác một nội dung lỗi cho mọi phiên bản; khi phân giải hostname còn cache hoặc đã có kết nối khác, thời điểm thất bại có thể khác.

Thử đối chứng:

~~~bash
curl -i --resolve front.lab.test:18080:127.0.0.1 \
  http://front.lab.test:18080/direct/test?x=4
~~~

Route `/direct/` vẫn có thể chạy vì nó không cần tra DNS. **Public hostname chưa hề thay đổi trong cả hai lệnh.**

### 11.8. Kiểm tra tên không hợp lệ và thiếu resolver

Trong một môi trường lab **tách biệt hoặc sau khi đã sao lưu cấu hình**, có thể thử:

~~~nginx
location /no-resolver-demo/ {
    set $missing_backend unknown.backend.lab.test;
    proxy_pass http://$missing_backend:18181;
}
~~~

Nếu không có `resolver` có hiệu lực tại location/server/http, Nginx có thể trả 502 khi chạy request, dù `nginx -t` báo OK. Tuy nhiên trong lab chính, server đã khai báo resolver ở cấp server, nên chỉ thêm location trên **không chứng minh lỗi thiếu resolver**. Muốn kiểm chứng trường hợp này, phải dùng một server/listener thử nghiệm độc lập không có `resolver` được kế thừa hoặc tạm chỉnh cấu hình trong lab có kiểm soát.

Điểm quan trọng là **phạm vi kế thừa của directive**: không thể tạo một lỗi “thiếu resolver” ở location nếu resolver đã có hiệu lực từ server cha.

### 11.9. Quan sát access/error log

~~~bash
sudo tail -n 60 /var/log/nginx/dns-lab-access.log
sudo tail -n 60 /var/log/nginx/dns-lab-error.log
~~~

Với request thành công, `$upstream_addr` có thể là `127.0.0.1:18181` ở cả `/direct/` và `/dynamic/`. **Chỉ biến này không cho biết Nginx đã hỏi DNS hay chưa**; cần kết hợp **cấu hình route** và log của DNS server để phân biệt.

### 11.10. Thử hostname backend đổi IP

Nếu muốn thử cập nhật DNS theo TTL, có thể đổi DNS lab trả một IP loopback khác **và thiết lập backend riêng thực sự lắng nghe tại IP đó** trong môi trường Linux phù hợp. Chẳng hạn dùng một listener mới ở `127.0.0.2:18181` khi hệ điều hành hỗ trợ địa chỉ loopback này, cho response có marker khác. Sau khi thay địa chỉ DNS và chờ cache hết hiệu lực, các request mới tới `/dynamic/` có thể chuyển sang backend mới.

**Đừng chỉ sửa DNS trả 127.0.0.2 mà không tạo backend ở IP đó rồi kết luận DNS không cập nhật:** Nginx có thể phân giải chính xác nhưng socket đích không có service, tạo 502 vì **connection refused**.

## 12. Những nhầm lẫn thường gặp trong production

### 12.1. Đổi DNS public rồi mong backend đổi

Việc đổi:

~~~dns
shop.example.com.  IN  A  203.0.113.20
~~~

có thể chuyển **client sang một ingress/Nginx khác**, nhưng nếu Nginx đang proxy tới cùng `orders.service.internal` thì backend mà Nginx đó chọn còn phụ thuộc cấu hình và DNS nội bộ. Public DNS không phải cấu hình upstream của Nginx.

### 12.2. Đổi DNS backend rồi mong browser dùng IP mới

Nếu `orders.service.internal` đổi IP, client vẫn thường chỉ truy cập `https://shop.example.com`. IP backend mới có thể không bao giờ xuất hiện trong browser Network panel. Browser thấy địa chỉ IP của proxy/CDN hoặc connection endpoint, không nhất thiết thấy địa chỉ upstream mà Nginx gọi.

### 12.3. DNS đổi nhưng Nginx vẫn dùng IP cũ

Các nguyên nhân:

- Backend hostname dùng phân giải **tĩnh khi nạp cấu hình**, chưa reload.
- Runtime resolver còn cache theo TTL/`valid`.
- Worker hoặc upstream keepalive connection còn sống với peer cũ.
- Resolver của Nginx hỏi **một DNS server khác** với công cụ mà người vận hành đã kiểm tra.
- Record CNAME/A/AAAA tại resolver trung gian chưa cập nhật hoặc IPv6 trỏ địa chỉ khác.
- Đang nhìn log request của một instance Nginx khác sau load balancer.

Bắt đầu bằng việc ghi loại `proxy_pass` và backend IP thực trong `$upstream_addr`; sau đó mới kiểm tra DNS theo đúng môi trường Nginx.

### 12.4. Hostname backend trùng tên nhóm upstream

~~~nginx
upstream api_pool {
    server 127.0.0.1:4000;
}

location / {
    set $backend "api_pool";
    proxy_pass http://$backend;
}
~~~

Nginx có thể tìm `api_pool` là một **upstream group đã định nghĩa**, không cần hỏi DNS cho tên group. Nếu đổi biến thành một hostname ngoài group, hành vi phân giải có thể thay đổi và cần resolver runtime.

Không đặt một tên DNS và một tên upstream group trùng nhau mà không có thiết kế rõ ràng; nó làm debugging và đọc cấu hình dễ nhầm.

### 12.5. Có bản ghi AAAA nhưng backend không nghe IPv6

DNS trả được một AAAA record không bảo đảm backend lắng nghe IPv6 hoặc Nginx có route IPv6. Nginx runtime resolver có thể dùng A và AAAA theo phiên bản/cấu hình; có thể điều khiển `ipv6=off` khi phù hợp với hạ tầng **chỉ IPv4**, nhưng đó không phải cách sửa một backend IPv6 bị cấu hình sai về lâu dài.

### 12.6. Chỉ kiểm tra DNS từ laptop

Một laptop ở nhà có thể không phân giải `orders.service.internal` vì tên chỉ có trong DNS của VPN/Kubernetes/Docker. Ngược lại, laptop có VPN hoạt động vẫn không chứng minh **Nginx pod** có cùng DNS server, quyền truy vấn hoặc đường mạng.

**Luôn kiểm tra upstream DNS từ vị trí chạy Nginx**, đồng thời kiểm tra client DNS từ vị trí của client thật.

### 12.7. Dùng resolver công khai để hỏi DNS nội bộ

Không mặc định `8.8.8.8` hoặc `1.1.1.1` có thể tìm `*.svc.cluster.local` hoặc tên internal do doanh nghiệp quản trị. Những DNS công khai đó không nhất thiết được ủy quyền cho zone nội bộ, và gửi hostname nội bộ ra DNS ngoài có thể vi phạm chính sách bảo mật.

Dùng DNS nội bộ được tổ chức cho phép; nếu cần DNS split-horizon, biết rõ resolver nào trả kết quả cho **public** và **private** view.

## 13. Bảo mật và tính sẵn sàng khi dùng DNS upstream

### 13.1. Không lấy tên backend trực tiếp từ client

Ví dụ rủi ro:

~~~nginx
# Không sử dụng cho public reverse proxy.
location /proxy {
    proxy_pass http://$arg_backend;
}
~~~

Query parameter do client cung cấp có thể khiến Nginx thử truy cập host nội bộ, metadata endpoint, admin service hoặc một địa chỉ không được phép. **DNS resolver không ngăn được SSRF**; nó chỉ giúp tìm IP. Nếu cần chọn backend động, hãy dùng một danh sách đích được duyệt, kiểm soát scheme/port, network egress và trust boundary.

Ví dụ định tuyến từ allowlist:

~~~nginx
map $host $selected_backend {
    default          "";
    shop.example.com orders_api;
    users.example.com users_api;
}

upstream orders_api {
    server 10.0.2.21:3000;
}

upstream users_api {
    server 10.0.2.31:3000;
}
~~~

Chỉ cấu hình `proxy_pass http://$selected_backend;` ở một server/location đã **từ chối giá trị rỗng/hostname không hợp lệ** và đã kiểm tra bản Nginx xử lý tên upstream group như mong đợi. Nếu không cần chọn động, một `server`/`location` riêng với `proxy_pass` tĩnh thường đơn giản và an toàn hơn.

### 13.2. DNS bị trỏ sang IP sai có thể tạo rủi ro dữ liệu

Một DNS record nội bộ bị thay đổi có thể chuyển request chứa cookie, API token hoặc dữ liệu người dùng tới một máy khác. Vì vậy cần:

- Quyền quản trị DNS và service discovery hạn chế.
- NetworkPolicy, firewall và egress allowlist cho upstream.
- HTTPS tới backend có **xác minh certificate/hostname** khi ranh giới tin cậy đòi hỏi.
- Xác thực ứng dụng/backend, không tin chỉ vì IP nằm trong mạng private.
- Giám sát DNS changes, upstream IP thực, 502/504 và traffic khác thường.

DNS chỉ cho biết địa chỉ được công bố cho một tên; **DNS thành công không chứng minh đích là backend đúng hoặc đáng tin**.

### 13.3. Kết nối dài và DNS change

WebSocket, SSE, gRPC server streaming hoặc HTTP download lớn có thể giữ connection/stream lâu. Khi record backend đổi, những kết nối đã thiết lập có thể tiếp tục dùng backend cũ hoặc bị đóng theo vòng đời proxy và ứng dụng.

Nếu một backend phải được thay thế:

1. Đưa backend mới vào hoạt động và xác minh tương thích API/dữ liệu.
2. Cập nhật service discovery/DNS hoặc nhóm upstream.
3. Đợi/giám sát thời hạn cache và trạng thái kết nối thực tế.
4. Thực hiện drain các kết nối cũ nếu cần.
5. Cho client reconnect/replay hoặc hỗ trợ resume khi stream bị ngắt.
6. Không mặc định DNS TTL 5 giây sẽ di chuyển một SSE stream đang mở sau đúng 5 giây.

## 14. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Ưu tiên kiểm tra |
| --- | --- | --- |
| Browser báo không tìm thấy `shop.example.com` | Client DNS hoặc public record sai. | `dig`/browser DNS, public DNS records, VPN/DoH. |
| Browser kết nối sai IP, gặp certificate site khác | Public DNS/cache/LB sai, SNI/Host không khớp. | `curl --resolve` với IP đúng, TLS certificate, Host/SNI. |
| Nginx `nginx -t` báo `host not found in upstream` | Hostname upstream tĩnh không phân giải được lúc nạp config. | DNS/NSS từ host/container Nginx, tên backend và search domains. |
| `nginx -t` OK nhưng route dynamic trả 502 với `no resolver defined` | `proxy_pass` có biến dùng hostname runtime mà thiếu resolver. | Cấu hình `resolver` có hiệu lực, tên group/IP literal. |
| Route static chạy, dynamic lỗi | Runtime resolver, hostname động, DNS port/network hoặc URI mapping. | So sánh `proxy_pass` hai route, resolver và error log. |
| Nginx kết nối IP backend cũ sau DNS update | Static resolution, cache `valid`, keepalive hoặc resolver sai. | Loại config, `$upstream_addr`, DNS tại đúng resolver. |
| `dig` thành công nhưng `getent` khác kết quả | Hosts/NSS, split DNS, môi trường/namespace khác. | Kiểm tra cơ chế phân giải cụ thể Nginx sử dụng. |
| DNS upstream trả A nhưng Nginx vẫn 502 | Port sai, backend refused, firewall, protocol mismatch hoặc TLS lỗi. | TCP connect, error log, HTTPS/SNI, health backend. |
| Backend trả 404 sau DNS đổi | Có thể đã đến đúng IP nhưng URI/Host sai. | URI tới backend, `proxy_pass` slash, Host header. |
| Backend trả 503 | Backend chủ động không sẵn sàng hoặc gateway sau nó lỗi. | `$upstream_status`, log app, không gọi là DNS failure ngay. |
| IPv6 chỉ lỗi ở một môi trường | AAAA record, route/firewall, IPv6 listener không đúng. | `dig AAAA`, mạng IPv6, resolver flags. |
| Nginx trong container dùng `127.0.0.1` nhưng không tới backend | Loopback trỏ vào chính container. | Docker/Kubernetes network và service DNS. |
| Thêm `server ... resolve` báo lỗi cú pháp | Phiên bản/build không hỗ trợ hoặc thiếu context/zone. | Tài liệu Nginx tương ứng, `nginx -V`/`nginx -t`. |
| Backend được thay IP nhưng stream cũ vẫn ở IP cũ | Connection được thiết lập trước DNS change. | Keepalive/stream lifecycle, drain, reconnect/replay. |

## 15. Logging và quan sát cần thiết

Trong context `http`:

~~~nginx
log_format upstream_dns_debug
    'server=$server_name host=$host '
    'client=$remote_addr request="$request_uri" '
    'server_addr=$server_addr status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time"';

server {
    listen 127.0.0.1:8080;
    server_name shop.example.test;

    access_log /var/log/nginx/upstream-dns-debug.log upstream_dns_debug;
    error_log /var/log/nginx/upstream-dns-error.log warn;

    location /api/ {
        proxy_pass http://orders_api;
    }
}
~~~

Ví dụ cuối đòi hỏi `upstream orders_api` được định nghĩa trong `http` ở nơi khác của **cùng cấu hình hợp lệ**, và chỉ dùng để minh họa log; không phải bản cấu hình hoàn chỉnh có thể copy chạy độc lập.

Biến `$upstream_addr` hiển thị peer thực mà Nginx đã liên hệ, nhưng **không ghi trực tiếp hostname DNS đã được truy vấn hay resolver đã trả lời**. Để phân biệt DNS tĩnh/runtime, kết hợp cấu hình, DNS resolver logs, query counters và thời điểm cache refresh.

Một request có thể có **nhiều `$upstream_addr`** nếu Nginx thử nhiều peer theo `proxy_next_upstream`. Khi đó đừng coi toàn bộ chuỗi như một IP duy nhất. Nếu response được phục vụ từ `proxy_cache`, có thể không có upstream mới ở request đó.

Log có thể tiết lộ IP private, hostname backend hoặc query string chứa token. Hạn chế quyền truy cập và lưu trữ log theo chính sách, nhất là khi debug trên production.

## 16. Bài tập tư duy

**Tình huống A.** Public DNS của `shop.example.com` thay từ `203.0.113.10` sang `203.0.113.20`. Hai Nginx tương ứng đều dùng `proxy_pass http://orders.service.internal:3000;`. Backend có bắt buộc thay IP không?

**Tình huống B.** Client gọi `curl --resolve shop.example.com:443:203.0.113.10 https://shop.example.com` thành công, nhưng API route vẫn trả 502. Điều đó chứng minh gì, và không chứng minh gì?

**Tình huống C.** Một container Nginx dùng `proxy_pass http://$backend_host:3000;`, `$backend_host=orders-api`; `getent hosts orders-api` chạy tốt trong container nhưng error log của Nginx ghi `no resolver defined to resolve orders-api`. Tại sao?

**Tình huống D.** DNS backend đổi `10.0.2.21` sang `10.0.2.22`, TTL 30 giây, nhưng Nginx với hostname tĩnh vẫn gọi IP cũ sau một phút. Phải kiểm tra gì?

**Tình huống E.** `dig @10.0.0.53 orders.service.internal A` trả đúng IP, nhưng Nginx kết nối tới đó bị refused. Đây có phải lỗi DNS không?

**Tình huống F.** Trình duyệt thấy certificate của `shop.example.com` hợp lệ. Điều này có chứng minh certificate HTTPS của `orders.service.internal` hợp lệ khi Nginx dùng `proxy_pass https://...` không?

**Tình huống G.** Dùng tên Kubernetes headless service trả nhiều A records. Nginx với `upstream server name resolve` trên bản hỗ trợ có thể theo dõi IP đổi. Như vậy có thay thế hoàn toàn readiness checks và retry không?

**Tình huống H.** Dữ liệu SSE đang stream trên một kết nối đã mở tới IP backend cũ. DNS đổi record sang IP mới. Có thể bảo đảm client tự chuyển sang IP mới mà không ngắt stream không?

### Đáp án gợi ý

- **A:** Không. Public DNS chỉ quyết định client đến Nginx nào. Tên backend được giải riêng theo cấu hình từng Nginx.
- **B:** Cho biết có thể đến đúng Nginx với hostname/địa chỉ public được chỉ định. Không chứng minh DNS upstream, TLS backend hoặc ứng dụng phía sau khỏe.
- **C:** `getent` dùng cơ chế phân giải của hệ thống; hostname phát sinh từ biến ở Nginx cần `resolver` runtime hoặc một upstream group khớp tên.
- **D:** Xem kiểu phân giải tĩnh và thời điểm reload, IP cached của worker, `nginx -T`, DNS server mà Nginx thực sự sử dụng.
- **E:** DNS đã giải tên được nhưng socket/backend/firewall có vấn đề. Không được coi connection refused là lỗi tra cứu DNS.
- **F:** Không. TLS đầu vào và TLS tới backend độc lập; cần kiểm tra SNI, CA, certificate và verify policy upstream.
- **G:** Không. DNS update không bảo đảm mỗi peer xử lý API khỏe hoặc dữ liệu nhất quán; vẫn cần readiness/health, retry, network policy và quan sát.
- **H:** Không. DNS change không di chuyển kết nối TCP/HTTP stream đã tồn tại. Cần drain, reconnect, replay/resume khi nghiệp vụ đòi hỏi.

## 17. Checklist khi triển khai một upstream bằng hostname

1. **Xác định hostname công khai** mà client dùng: public DNS, CDN/LB, HTTPS SNI và `server_name` đã đúng chưa?
2. **Xác định hostname backend** và ai quản lý record: doanh nghiệp, Docker, Kubernetes, service discovery hay external DNS?
3. **Chọn thời điểm phân giải**: tĩnh khi nạp cấu hình, dynamic `proxy_pass` có biến, hoặc `upstream server ... resolve` trên bản có hỗ trợ.
4. **Cấu hình resolver đúng mạng Nginx** nếu dùng runtime DNS: địa chỉ DNS thật, kết nối UDP/TCP phù hợp, quyền query và timeout.
5. **Thử A/AAAA/CNAME và TTL** từ nơi Nginx chạy, không chỉ từ laptop.
6. **Xác minh port và giao thức** backend: IP đúng chưa đủ nếu `:3000` sai hoặc backend yêu cầu HTTPS.
7. **Tách HTTP Host và TLS SNI** khỏi DNS target; xác minh certificate upstream và hợp đồng host của ứng dụng.
8. **Kiểm tra URI** khi chuyển từ `proxy_pass` tĩnh sang dạng có biến, đặc biệt dấu slash, `$request_uri` và `$uri$is_args$args`.
9. **Quan sát upstream IP thực** qua `$upstream_addr` và backend logs; xem cả resolver log nếu có.
10. **Thử DNS thay đổi, timeout và NXDOMAIN** trong môi trường test; không làm mất DNS production để kiểm chứng.
11. **Dự phòng cho kết nối dài** và các request có side effects: drain, retry an toàn, idempotency, reconnect/replay.
12. **Áp dụng cấu hình an toàn**: kiểm tra `nginx -t`, reload đúng instance, giám sát và có rollback rõ ràng.

**Kết luận:** DNS của client và DNS của upstream phục vụ **hai quyết định địa chỉ khác nhau**. Client chỉ cần biết nơi tiếp nhận dịch vụ public; Nginx phải biết backend đích theo `proxy_pass` và mô hình phân giải đã chọn. Khi có lỗi, hãy tách lần lượt **client DNS → kết nối/SNI/Host tới Nginx → server/location → cơ chế phân giải backend của Nginx → TCP/TLS upstream → HTTP response**. Phân tích theo từng chặng giúp tránh sửa nhầm DNS công khai khi lỗi nằm ở backend hoặc ngược lại, đồng thời vận hành reverse proxy và cân bằng tải ổn định hơn.
