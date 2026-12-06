# Đánh giá hành vi khi IP dịch vụ thay đổi mà Nginx vẫn đang chạy

Trong chương **DNS của upstream** thuộc module **NETWORK_PROXY_NGINX**, một tình huống rất thường gặp khi triển khai reverse proxy là: tên miền nội bộ của backend vẫn giữ nguyên nhưng địa chỉ IP đằng sau tên miền đã thay đổi. Điều này xảy ra khi thay pod, thay container, di chuyển máy ảo, failover dịch vụ, đổi load balancer hoặc triển khai rolling update.

Ví dụ:

```text
api.service.internal → 10.20.0.11  (trước khi triển khai)
api.service.internal → 10.20.0.12  (sau khi triển khai)
```

Câu hỏi quan trọng là: **Nginx đang chạy có tự dùng IP mới không?**

**Không có một câu trả lời chung cho mọi cấu hình.** Nếu dùng tên miền theo kiểu phân giải lúc nạp cấu hình, Nginx thường tiếp tục kết nối đến tập IP đã phân giải trước đó cho đến khi cấu hình được tải lại. Nếu dùng cơ chế phân giải động thích hợp, Nginx có thể cập nhật các IP đích trong lúc vẫn chạy, theo cache DNS, TTL, trạng thái upstream và khả năng của phiên bản Nginx.

Bài học này giúp người học dự đoán, đo đạc và xử lý sự khác biệt đó khi sử dụng Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Kiến thức còn quan trọng với cache, WebSocket, gRPC, logging, timeout, giới hạn lưu lượng và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Phân biệt **phân giải tên khi nạp cấu hình** với **phân giải tên động trong runtime**.
- Giải thích vì sao DNS record đã thay nhưng Nginx vẫn có thể gửi request đến IP cũ.
- So sánh tên cố định trong `proxy_pass`/`upstream server`, `server ... resolve` và `proxy_pass` có biến.
- Hiểu vai trò của `resolver`, `valid`, DNS TTL, vùng nhớ `zone` và giới hạn theo phiên bản.
- Phân biệt thay đổi DNS với việc thay thế kết nối TCP đang mở và lưu lượng đang xử lý.
- Thiết kế phép thử đổi IP có kiểm soát, dùng `$upstream_addr` và log để xác minh Nginx thực sự chọn IP nào.
- Xây dựng quy trình cutover có overlap, rollback và quan sát lỗi 502/504.

## 1. Phân biệt tên dịch vụ và địa chỉ IP

Một hostname như `api.service.internal` có thể được ánh xạ tới một hoặc nhiều địa chỉ IP thông qua hệ thống tên miền DNS:

```mermaid
flowchart LR
    C["Client"] --> N["Nginx reverse proxy"]
    N --> D["DNS: api.service.internal"]
    D --> A["IP A: 10.20.0.11"]
    D --> B["IP B: 10.20.0.12"]
    N --> U["Kết nối HTTP đến backend"]
```

Sơ đồ chỉ minh họa **tra cứu tên** và **kết nối ứng dụng**. Trong thực tế, Nginx có thể sử dụng IP đã được phân giải và lưu trong cấu hình/cache mà không hỏi DNS cho mỗi request.

Ba thành phần phải tách riêng:

1. **Tên logic:** `api.service.internal` — thứ mà người vận hành đưa vào cấu hình.
2. **Bản ghi DNS:** `A`/`AAAA` hoặc cơ chế service discovery khác xác định những IP có thể dùng cho tên đó.
3. **Địa chỉ upstream thật:** ví dụ `10.20.0.11:9000` — đích TCP mà Nginx kết nối trong một lần thử request.

DNS không vận chuyển HTTP request. Sau khi biết IP, Nginx kết nối tới địa chỉ đó; request tiếp theo có dùng lại IP cũ hay tra cứu lại phụ thuộc cấu hình và trạng thái.

### 1.1. Những nguyên nhân làm IP dịch vụ thay đổi

| Tình huống | Địa chỉ có thể thay thế | Hệ quả nếu Nginx giữ IP cũ |
|---|---|---|
| Container được tạo lại | IP container A → IP container B | Kết nối tới container đã mất |
| Kubernetes pod được thay | Pod IP cũ → Pod IP mới | Nếu gọi trực tiếp pod name/IP thay vì Service ổn định, cần cập nhật địa chỉ |
| Máy ảo/backend failover | VM cũ → VM mới | Có thể tiếp tục gửi vào node đã rời hệ thống |
| DNS load distribution | Tập A records thay đổi | Danh sách peer đang dùng có thể không còn phản ánh DNS hiện tại |
| Chuyển cụm qua tên CNAME | CNAME/target IP đổi | Cần chuỗi phân giải mới theo cache và cơ chế đã chọn |
| Blue–green deployment | old pool → new pool | Có thể xuất hiện lưu lượng còn đi về old pool |
| Thay đổi địa chỉ do DNS nội bộ | A/AAAA đổi | IPv4/IPv6 hoặc tuyến mạng có thể không còn thích hợp |

Không nên đánh đồng mọi DNS name với pod IP. Trong Kubernetes, **Service ClusterIP** có thể giữ địa chỉ ổn định trong khi các pod phía sau thay đổi; ở mô hình đó, kube-proxy/eBPF/service routing có thể chuyển tới pod mới mà Nginx không phải phân giải lại hostname. Ngược lại, một **headless Service** có thể trả trực tiếp nhiều Pod IP và membership thay đổi theo thời gian.

## 2. Mặc định quen thuộc: Nginx phân giải hostname khi nạp cấu hình

Xét cấu hình HTTP proxy đơn giản:

```nginx
http {
    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api.service.internal:9000;
        }
    }
}
```

Với cách dùng hostname cố định như trên (không có cơ chế runtime resolution đặc biệt), Nginx thường **phân giải tên khi nạp cấu hình**. Nếu tên có nhiều địa chỉ, Nginx có thể sử dụng các địa chỉ đã phân giải để chọn peer.

Giả sử lúc Nginx khởi động:

```text
api.service.internal A 10.20.0.11
```

Nginx nạp cấu hình thành công và bắt đầu chuyển request tới `10.20.0.11:9000`.

Sau đó, DNS được đổi thành:

```text
api.service.internal A 10.20.0.12
```

Điều quan trọng: **bản ghi DNS mới không tự thay đổi tập IP đã được Nginx nạp trước đó.** Với mẫu static này, Nginx đang chạy có thể tiếp tục thử `10.20.0.11:9000` cho request mới, dù một lệnh `dig` tại thời điểm hiện tại đã trả `10.20.0.12`.

### 2.1. Sơ đồ dòng thời gian

```mermaid
sequenceDiagram
    participant O as Người vận hành
    participant D as DNS
    participant N as Nginx static
    participant A as Backend cũ 10.20.0.11
    participant B as Backend mới 10.20.0.12
    O->>D: A record = 10.20.0.11
    O->>N: Start hoặc reload config
    N->>D: Phân giải tên
    D-->>N: 10.20.0.11
    N->>A: Proxy request
    O->>D: Đổi A record = 10.20.0.12
    Note over N: Chưa reload, vẫn giữ IP đã nạp
    N->>A: Request mới vẫn có thể đến IP cũ
    O->>N: Reload config
    N->>D: Phân giải lại trong quá trình nạp
    D-->>N: 10.20.0.12
    N->>B: Worker/cấu hình mới dùng IP mới
```

Sơ đồ mô tả một mô hình static điển hình, không phải cam kết thời gian chính xác. Khi reload, worker cũ và worker mới có thể cùng tồn tại một thời gian; những request/kết nối đang xử lý có thể còn gắn với peer cũ.

### 2.2. Một bản ghi TTL ngắn không tự làm static Nginx đổi IP

Giả sử DNS server trả:

```text
api.service.internal.  5  IN  A  10.20.0.12
```

TTL 5 giây khuyến nghị thời gian lưu cache cho **DNS client thực sự thực hiện truy vấn và tôn trọng TTL**. Nếu cấu hình Nginx đã phân giải một lần khi nạp config và không sử dụng cơ chế phân giải động, chờ thêm 5 giây, 30 giây hay 10 phút **không buộc Nginx tự hỏi DNS lại**.

Đây là lỗi suy luận phổ biến: *“TTL đã hết thì Nginx chắc chắn dùng IP mới.”* Điều đó chỉ đúng khi **cách cấu hình Nginx có cơ chế tái phân giải** phù hợp.

### 2.3. `upstream server` dùng hostname không tự đồng nghĩa với dynamic DNS

Ví dụ:

```nginx
http {
    upstream app_pool {
        server api.service.internal:9000;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
```

Nếu không có `resolve` hoặc cơ chế thay đổi membership tương ứng, hostname của dòng `server` cũng thường được phân giải lúc nạp cấu hình. Đổi DNS sau đó không mặc nhiên cập nhật upstream peer đang chạy.

Đặt tên upstream là `app_pool` **không phải** bật service discovery; nó chỉ tạo nhóm logic để `proxy_pass` tham chiếu.

## 3. Ba chiến lược cập nhật địa chỉ upstream

| Chiến lược | Mẫu cấu hình | Thay DNS khi Nginx đang chạy | Điểm cần lưu ý |
|---|---|---|---|
| Static proxy URL | `proxy_pass http://api.service.internal:9000;` | Thường không đổi IP đã nạp, cần reload | Đơn giản, nhưng dễ stale DNS |
| Static upstream group | `server api.service.internal:9000;` | Thường không cập nhật nếu thiếu `resolve` | Có thể cấu hình weight/failover nhưng membership không tự thay theo DNS |
| Dynamic upstream peer | `server api.service.internal:9000 resolve;` | Có thể cập nhật peer theo DNS trong runtime | Cần `zone`, resolver và phiên bản/module hỗ trợ |
| Dynamic proxy URL bằng biến | `proxy_pass http://$backend_target;` | Có thể truy vấn/cập nhật DNS qua `resolver` ở runtime | Cẩn thận URI, biến, bảo mật và khác biệt với upstream group |

**Không tự chuyển toàn bộ ứng dụng sang một chiến lược chỉ vì một lỗi DNS.** Cần biết backend thay IP theo mô hình nào và phiên bản Nginx đang chạy hỗ trợ những directive gì.

## 4. `resolver` là gì và không phải là gì?

`resolver` cho phép Nginx dùng DNS server chỉ định khi một cơ chế runtime resolution yêu cầu:

```nginx
http {
    resolver 10.20.0.53 valid=10s ipv6=off;
    resolver_timeout 3s;

    server {
        listen 8080;
        # ... các location ...
    }
}
```

Ý nghĩa:

- `10.20.0.53`: địa chỉ DNS server mà Nginx có thể hỏi khi thực hiện phân giải động.
- `valid=10s`: thời gian hiệu lực cache DNS theo cấu hình Nginx; có thể ghi đè thời hạn từ response DNS.
- `ipv6=off`: chỉ khi muốn tắt tra cứu AAAA cho môi trường không hỗ trợ IPv6; không phải mặc định phải dùng trong mọi hệ thống.
- `resolver_timeout 3s`: thời gian chờ khi thực hiện phân giải DNS theo cơ chế resolver.

Các địa chỉ trên chỉ minh họa. **Không dùng IP DNS server đó nếu nó không phải resolver thực tế của môi trường.** Trong Kubernetes, Docker, máy ảo hay mạng doanh nghiệp, DNS server có thể khác và DNS split-horizon có thể trả kết quả khác theo vị trí mạng.

### 4.1. Khai báo `resolver` không tự sửa mọi hostname static

Một lỗi thường thấy:

```nginx
http {
    resolver 10.20.0.53 valid=5s;

    server {
        listen 8080;

        location / {
            proxy_pass http://api.service.internal:9000;
        }
    }
}
```

Chỉ thêm `resolver` **không phải lúc nào cũng làm hostname cố định trong `proxy_pass` được phân giải lại khi DNS đổi**. Muốn runtime resolution, phải có **cơ chế sử dụng resolver** phù hợp, như `server ... resolve` được phiên bản hỗ trợ hoặc `proxy_pass` có biến theo mô hình được quản lý.

### 4.2. DNS cache và TTL

Giả sử runtime DNS trả `TTL=30s`. Nếu không ghi `valid`, Nginx resolver có thể cache theo TTL/điều kiện từ DNS. Nếu đặt `valid=5s`, thời hạn hiệu lực có thể được ghi đè thành 5 giây theo cấu hình.

Tuy nhiên:

- `valid=5s` **không đảm bảo** Nginx chọn IP mới đúng 5 giây sau khi bản ghi được sửa.
- Trình phân giải trung gian, DNS authoritative, kết quả còn cache ở các tầng và lỗi query đều có thể ảnh hưởng.
- Thay IP của một backend không đồng nghĩa đóng ngay TCP connection đang mở tới IP cũ.
- Tần suất query có thể phụ thuộc cache, traffic, thuật toán và cơ chế runtime.

Kết luận chính xác là **runtime resolver có thể cập nhật theo thời hạn cache**, không phải “mỗi request đều query DNS” hay “đúng 5 giây chắc chắn cutover xong”.

### 4.3. Resolver của Nginx và resolver của hệ điều hành

Khi hostname được phân giải lúc nạp cấu hình, Nginx có thể đi qua cơ chế tên của hệ điều hành và các nguồn như `/etc/hosts`, NSS và DNS tùy nền tảng.

Khi phân giải động bằng `resolver` của Nginx, DNS server được chỉ định là nguồn quan trọng; **không nên giả định** nội dung `/etc/hosts` được dùng theo cùng cách như tra cứu lúc khởi động.

Do đó hai công cụ trên cùng máy có thể quan sát khác nhau:

```bash
getent ahostsv4 api.service.internal
dig @10.20.0.53 api.service.internal A
```

`getent` đi theo cách tra cứu tên của hệ điều hành, còn `dig @...` truy vấn DNS server cụ thể. Nếu hai kết quả khác nhau, cần điều tra nguồn phân giải thay vì kết luận một bên chắc chắn sai.

## 5. Dynamic upstream bằng `server ... resolve`

Trong các phiên bản Nginx hỗ trợ, upstream có thể được cấu hình để **theo dõi thay đổi địa chỉ IP của hostname** và cập nhật peer khi DNS đổi.

Ví dụ HTTP:

```nginx
http {
    resolver 10.20.0.53 valid=10s ipv6=off;
    resolver_timeout 3s;

    upstream api_pool {
        zone api_pool 64k;

        server api.service.internal:9000 resolve;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://api_pool;
        }
    }
}
```

Đây là mẫu quan trọng vì nó giữ được khái niệm **nhóm upstream** và dùng `resolve` để cập nhật peer theo hostname.

### 5.1. Điều kiện phiên bản và giấy phép

Trong **NGINX Open Source từ phiên bản 1.27.3**, tham số `resolve` của `upstream server` đã được công bố hỗ trợ rộng rãi hơn; **trước 1.27.3**, tính năng này chủ yếu thuộc sản phẩm thương mại NGINX Plus. Một bản build hoặc bản phân phối có thay đổi riêng vẫn có thể có khác biệt.

Trước khi dùng:

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
```

Nếu `nginx -t` báo tham số `resolve` không hợp lệ hoặc directive `zone`/`resolver` không được hỗ trợ ở context đó, cần đối chiếu phiên bản và tài liệu của binary đang chạy. Không kết luận chỉ từ một mẫu trên Internet.

### 5.2. Vì sao cần `zone`?

```nginx
upstream api_pool {
    zone api_pool 64k;
    server api.service.internal:9000 resolve;
}
```

`zone` đặt cấu hình và trạng thái runtime phù hợp của upstream group vào vùng nhớ chia sẻ giữa worker. Tính năng thay đổi địa chỉ peer động yêu cầu nhóm upstream có vùng nhớ chia sẻ.

Không coi `64k` là kích thước bắt buộc cho mọi cluster. Số peer, loại tính năng và tải thay đổi có thể đòi hỏi sizing phù hợp; phải xem thông báo `nginx -t` và tài liệu phiên bản khi thiết kế nhiều backend.

### 5.3. Nhiều A/AAAA record

Nếu DNS của `api.service.internal` trả:

```text
api.service.internal. 10 IN A 10.20.0.11
api.service.internal. 10 IN A 10.20.0.12
```

dynamic upstream có thể duy trì nhiều peer từ những địa chỉ được phân giải theo cách module hỗ trợ. Khi DNS bỏ `10.20.0.11` và thêm `10.20.0.13`, tập peer có thể được cập nhật trong runtime.

Việc **phân phối request** giữa các địa chỉ còn phụ thuộc thuật toán cân bằng tải, trọng số, trạng thái lỗi và các yếu tố khác. **DNS trả hai A record không có nghĩa chắc chắn mỗi IP nhận đúng 50% request**.

Nếu hạ tầng chỉ hỗ trợ IPv4 mà DNS có AAAA, cần xem có nên đặt `ipv6=off` cho resolver; tốt nhất là giải quyết hỗ trợ mạng đúng theo thiết kế hơn là tắt IPv6 không có lý do.

### 5.4. DNS đổi không bảo đảm mọi kết nối lập tức chuyển IP

Ngay cả với `resolve`:

- Những HTTP request đã được chuyển tới peer cũ có thể vẫn đang chạy.
- Các upstream keepalive connection đã mở có thể tiếp tục tồn tại cho đến khi đóng/hết hạn hoặc cơ chế quản lý thay đổi peer xử lý chúng.
- Cache DNS và chu kỳ cập nhật không đồng nghĩa với việc rút sạch kết nối ngay.
- Khi một bản ghi đổi sang IP mới nhưng backend chưa sẵn sàng, Nginx có thể chọn peer mới và nhận lỗi.

Vì vậy, cần thiết kế **thời gian overlap** để backend cũ và mới cùng phục vụ đủ lâu, đặc biệt khi có upload/download lớn hoặc kết nối kéo dài.

## 6. Dynamic DNS bằng `proxy_pass` có biến

Một cơ chế khác là khiến hostname được đánh giá như **biến trong URL proxy**:

```nginx
http {
    resolver 10.20.0.53 valid=10s ipv6=off;
    resolver_timeout 3s;

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            set $backend_target "api.service.internal:9000";

            proxy_set_header Host $host;
            proxy_pass http://$backend_target;
        }
    }
}
```

Khi `proxy_pass` chứa biến và giá trị cho ra một hostname không khớp với một upstream group đã khai báo, Nginx có thể dùng `resolver` để tìm địa chỉ ở runtime, rồi cache theo cấu hình.

**Khác biệt quan trọng:** Đây không hoàn toàn tương đương `upstream ... server ... resolve`:

- `proxy_pass` với biến có quy tắc xử lý URI khác trường hợp URL tĩnh.
- Các tham số upstream như `weight`, `max_fails`, `fail_timeout`, `backup` và khả năng chia sẻ trạng thái peer không có cách vận hành giống hệt chỉ vì biến chứa một hostname.
- Với backend được chọn từ dữ liệu request, có nguy cơ proxy đến host ngoài ý định.
- Phải thiết kế chính sách resolver, timeout, địa chỉ tin cậy và cách chuyển tiếp Host/URI.

### 6.1. Đừng lỡ thay đổi URI khi thêm biến

So sánh:

```nginx
# Một URL proxy có hostname cố định và URI:
location /api/ {
    proxy_pass http://api.service.internal:9000/v1/;
}
```

với:

```nginx
# Hostname động, không chỉ định phần URI trong proxy_pass:
location /api/ {
    set $backend_target "api.service.internal:9000";
    proxy_pass http://$backend_target;
}
```

Trong trường hợp đơn giản, cấu hình đầu có thể thay prefix `/api/` bằng `/v1/`; cấu hình thứ hai thường chuyển URI request theo cách khác vì `proxy_pass` có biến nhưng không viết URI đích.

Nếu viết:

```nginx
proxy_pass http://$backend_target/v1/;
```

thì phần `/v1/` có thể được chuyển nguyên theo quy tắc của `proxy_pass` có biến, **không phải** tự động thay prefix giống URL tĩnh.

**Cách kiểm chứng:** log request path ở backend, dùng test `/api/items`, `/api/items?id=42` và request có rewrite. Không sửa DNS runtime bằng cách biến hóa `proxy_pass` rồi cho rằng request path chắc chắn không đổi.

### 6.2. Không cho client tùy ý chọn hostname đích

Ví dụ rủi ro:

```nginx
# KHÔNG dùng nếu $arg_target do client tự nhập:
location /proxy/ {
    proxy_pass http://$arg_target;
}
```

Dù Nginx có DNS resolver, thiết kế trên có nguy cơ trở thành một dạng **server-side request forgery (SSRF)**, proxy mở hoặc đường truy cập mạng nội bộ ngoài ý định.

Nếu cần chọn một trong nhiều dịch vụ, chỉ sử dụng **mapping có danh sách cho phép và nguồn khóa được tin cậy**, ví dụ `map` từ route cố định tới hostname do người vận hành quản lý. Không coi một header tùy ý của client là backend đã được xác minh.

### 6.3. Ví dụ map backend đích được kiểm soát

```nginx
http {
    resolver 10.20.0.53 valid=10s ipv6=off;

    map $uri $backend_target {
        default                 "api.service.internal:9000";
        ~^/reports/             "reports.service.internal:9100";
    }

    server {
        listen 8080;

        location / {
            proxy_pass http://$backend_target;
        }
    }
}
```

Mẫu này minh họa cách sử dụng hostname **được định nghĩa trong cấu hình** thay vì do client cung cấp trực tiếp. Tuy vậy, route và URI cần được kiểm thử đầy đủ; `map` ở `http` không tự tạo cơ chế xác thực hoặc phân quyền. Với số dịch vụ nhỏ, các block `location` và `upstream` tách biệt có thể dễ bảo trì hơn.

## 7. So sánh cấu hình theo từng trường hợp

| Điều bạn viết | IP được cập nhật khi DNS đổi? | Cần điều kiện gì? | Rủi ro chính |
|---|---|---|---|
| `proxy_pass http://service:9000;` | Thường chỉ khi nạp lại config | OS/name resolution lúc load | IP cũ bị giữ |
| `upstream pool { server service:9000; }` | Thường chỉ khi nạp lại config | Hostname phân giải được lúc load | Membership stale |
| `upstream pool { zone pool 64k; server service:9000 resolve; }` | Có thể tự cập nhật | Nginx hỗ trợ `resolve` và `resolver` hợp lệ | DNS/cache, endpoint readiness, thời điểm cập nhật |
| `proxy_pass http://$backend_target;` | Có thể cập nhật qua runtime resolver | Biến hostname, `resolver`, DNS hoạt động | URI khác, SSRF, khác cách quản lý peer |
| `proxy_pass http://10.20.0.11:9000;` | Không liên quan DNS | IP tĩnh vẫn hoạt động | IP không còn đúng |
| `proxy_pass http://stable-service-vip:9000;` | Tùy resolution của VIP | VIP hoặc Service IP phải ổn định | Dịch vụ phía sau VIP có thể lỗi dù IP không đổi |

## 8. Thời gian DNS cập nhật khác thời gian cutover hoàn tất

Giả sử một DNS record có TTL 30 giây. Tại thời điểm `T0`, người vận hành đổi nó từ `10.20.0.11` sang `10.20.0.12`.

Một request tại `T0+40s` **không nhất thiết** phải đi vào IP mới vì:

1. Nginx có thể dùng static resolution đã nạp từ trước.
2. DNS resolver trung gian có cache, thời điểm bắt đầu TTL khác nhau.
3. Nginx runtime resolver có `valid` ghi đè TTL.
4. Upstream peer list có thể được cập nhật theo chu kỳ hoặc thay đổi trạng thái.
5. Request có thể đã được gắn với connection đến peer cũ.
6. Backend cũ có thể vẫn là một IP trong nhiều A records.
7. Có thể có nhiều Nginx instance/worker được cập nhật không đồng thời.

**DNS propagation, việc Nginx dùng địa chỉ mới và việc tất cả request đã rời địa chỉ cũ là ba mốc khác nhau.**

### 8.1. Kế hoạch chuyển IP có overlap

Một lộ trình an toàn khi backend thay IP:

```mermaid
flowchart TD
    A["Chuẩn bị backend mới và readiness"] --> B["Chạy song song IP cũ và IP mới"]
    B --> C["Đổi DNS hoặc membership"]
    C --> D["Đợi TTL/cache + quan sát upstream IP"]
    D --> E{"Còn request/connection tới IP cũ?"}
    E -->|Có| F["Tiếp tục overlap và theo dõi"]
    F --> E
    E -->|Không| G["Drain và ngừng backend cũ"]
    G --> H["Xác minh lỗi, latency và rollback"]
```

Nếu ứng dụng có kết nối dài như WebSocket/SSE hoặc phản hồi download lớn, thời gian overlap có thể dài hơn thời gian cache DNS. Phải tách **không nhận kết nối mới** và **đóng kết nối hiện hữu** trong kế hoạch draining.

### 8.2. Khi nào reload là hợp lý?

Nếu Nginx sử dụng static resolution, một `reload` có thể là bước cần thiết sau khi DNS đổi:

```bash
nginx -t
nginx -s reload
```

Tuy nhiên:

- `nginx -t` chỉ xác minh cấu hình, không cập nhật tiến trình đang phục vụ.
- `nginx -s reload` phải nhắm **đúng instance**; Nginx container, systemd hoặc custom prefix có thể dùng cách reload riêng.
- Khi reload thành công, master có thể khởi chạy worker mới với cấu hình/IP mới rồi cho worker cũ hoàn tất công việc theo cơ chế graceful.
- Nếu DNS không phân giải được ở lúc reload, nạp cấu hình mới có thể thất bại; cấu hình/worker cũ có thể tiếp tục phục vụ trong lúc cần xử lý sự cố.
- Đừng bỏ IP cũ ngay chỉ vì lệnh reload đã được gọi.

Thực hiện reload theo quy trình thay đổi của môi trường, nhất là với cấu hình TLS/HTTPS, nhiều virtual hosts, streaming hoặc upstream dài hạn.

## 9. Vì sao `dig` và `nginx -t` không đủ để chứng minh IP mới đã được dùng?

Đây là một tình huống thực tế:

```bash
dig api.service.internal A
```

cho thấy `10.20.0.12`. Đồng thời:

```bash
nginx -t
```

trả thành công.

Hai điều trên **chưa chứng minh** một Nginx process đang phục vụ request đã cập nhật upstream thành `10.20.0.12`.

- `dig` cho biết DNS trả gì cho truy vấn do công cụ thực hiện tại thời điểm đó.
- `nginx -t` đọc và kiểm tra cấu hình trong một lần kiểm thử, không thay trực tiếp trạng thái peer của những worker đang chạy.
- `nginx -T` giúp xem cấu hình và file include, nhưng không phải bản ghi đầy đủ về IP runtime mà mọi connection đang dùng.

**Bằng chứng thực tế tốt hơn** là quan sát `$upstream_addr` của request đi qua đúng Nginx instance đang phục vụ.

### 9.1. Định dạng log theo dõi IP upstream

Khai báo ở `http`:

```nginx
log_format dns_trace
    '$remote_addr "$request" '
    'status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'response="$upstream_response_time" '
    'request_time=$request_time';
```

Áp dụng tại `server` hoặc `location` phù hợp:

```nginx
access_log /var/log/nginx/upstream-dns.log dns_trace;
```

Khi request được proxy tới `10.20.0.11:9000`, log có thể ghi:

```text
upstream="10.20.0.11:9000" upstream_status="200"
```

Sau khi cutover thành công, request mới có thể ghi:

```text
upstream="10.20.0.12:9000" upstream_status="200"
```

Các dòng trên chỉ minh họa. Nếu có retry, `$upstream_addr` và `$upstream_status` có thể chứa **nhiều giá trị**. Nếu response được trả từ Nginx cache hoặc một `return` tại location mà không dùng upstream, biến upstream có thể trống/khác kỳ vọng.

### 9.2. Bảng công cụ đối chiếu

| Công cụ | Nó trả lời câu hỏi nào? | Điều không được kết luận |
|---|---|---|
| `dig @DNS service A` | DNS server cụ thể hiện trả IP nào? | Nginx đang kết nối IP đó |
| `getent ahostsv4 service` | Host resolver của OS hiện thấy gì? | Runtime `resolver` của Nginx nhất thiết cùng kết quả |
| `nginx -t` | Config có nạp kiểm thử được không? | Worker đang chạy đã thay IP |
| `nginx -T` | Directive/include thực tế là gì? | Mọi upstream peer runtime đang giữ IP nào |
| `curl -i URL qua Nginx` | Request client được xử lý với status/body nào? | Peer cụ thể nếu backend không gắn dấu vết |
| `$upstream_addr` | Những địa chỉ upstream request thực sự được thử | DNS cache TTL hoặc policy readiness đầy đủ |
| Nginx error log | Lỗi name resolution, connect, timeout, peer | Một dòng lỗi là toàn bộ tình trạng cụm |
| Connection/socket metrics | Kết nối còn tới IP cũ không | Mỗi connection chắc chắn là request mới |

## 10. Lab A: mô phỏng hostname static đã thay địa chỉ nhưng Nginx chưa reload

Lab này nên thực hiện trong **VM/container/mạng thử nghiệm** có quyền quản lý hostname và hai backend riêng. Không sửa `/etc/hosts` hoặc DNS của production.

### 10.1. Topology

```text
Nginx front: 127.0.0.1:18080
Tên backend: api.dns-lab.test
Backend A:   10.20.0.11:9000  → response "backend=A"
Backend B:   10.20.0.12:9000  → response "backend=B"
```

Các IP dùng trong sơ đồ là ví dụ, **không phải địa chỉ được tạo sẵn trên máy**. Có thể thay chúng bằng hai container/VM đã khởi động trong mạng lab. Đảm bảo firewall/routing/port và thời gian sống backend phù hợp.

### 10.2. Cấu hình Nginx static

```nginx
worker_processes 1;

events {
    worker_connections 512;
}

http {
    log_format dns_lab
        '"$request" status=$status upstream="$upstream_addr"';

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        access_log /var/log/nginx/dns-lab.log dns_lab;

        location / {
            proxy_set_header Host api.dns-lab.test;
            proxy_pass http://api.dns-lab.test:9000;
        }
    }
}
```

Khi nạp cấu hình, hostname `api.dns-lab.test` phải được hệ điều hành trên máy chạy Nginx phân giải tới backend A. Có thể dùng DNS lab hoặc một mapping hostname trong **container/VM cô lập**. Không sửa hệ thống DNS thật phục vụ người dùng để làm bài tập.

### 10.3. Các bước kiểm tra

**Bước 1:** Chuẩn bị hostname trong OS resolver trỏ tới A và bảo đảm A đang trả response.

```bash
getent ahostsv4 api.dns-lab.test
curl -i http://10.20.0.11:9000/
```

**Bước 2:** Chạy `nginx -t` rồi khởi chạy đúng instance lab và gửi request qua front:

```bash
curl -i http://127.0.0.1:18080/
```

Dự kiến backend A trả lời; log `$upstream_addr` hiển thị IP của A.

**Bước 3:** Trong vùng DNS/mapping lab, đổi hostname sang B. Kiểm tra OS lookup mới thật sự ra IP B:

```bash
getent ahostsv4 api.dns-lab.test
curl -i http://10.20.0.12:9000/
```

**Bước 4:** **Chưa reload Nginx**, tiếp tục request qua front:

```bash
curl -i http://127.0.0.1:18080/
```

Điều quan sát chính: config static có thể **tiếp tục chuyển tới A**, dù OS lookup hiện đã ra B.

**Bước 5:** Kiểm tra và reload đúng instance lab, rồi gửi request mới:

```bash
nginx -t
nginx -s reload
curl -i http://127.0.0.1:18080/
```

Với môi trường có nhiều Nginx instances, các lệnh kiểm tra/reload cần chỉ định đúng `-c`/`-p` hoặc dùng công cụ quản lý service. Chỉ reload sau khi xác nhận config lab và đường dẫn PID; không gọi nhầm process production.

Sau reload, new workers thường chọn IP B nếu lookup mới thành công. Nếu vẫn ra A, kiểm tra nguồn resolver, DNS cache ngoài, PID/config và log, thay vì thử reload vô hạn.

### 10.4. Phép thử “tắt backend cũ”

Sau khi đã kiểm chứng và **chỉ trong lab**, có thể tắt backend A trước reload, rồi gửi request qua front. Khi static Nginx còn giữ A, request có thể gặp 502/504 hoặc lỗi kết nối tương ứng. Mở A trở lại hoặc reload để Nginx dùng B theo DNS mới.

Việc client nhận mã nào còn tùy lỗi upstream và cấu hình `proxy_next_upstream`; không suy rằng cứ IP cũ là 502 trong mọi hoàn cảnh.

### 10.5. Lab này chứng minh điều gì?

- Nginx static resolution có thể giữ IP cũ khi DNS/mapping thay đổi.
- TTL hoặc việc `getent` trả IP mới **không tự cập nhật** process đang phục vụ.
- Reload có thể làm Nginx nạp danh sách IP mới, với điều kiện lookup và cấu hình đúng.

Nó **không** chứng minh hành vi runtime `resolver`, vì trường hợp này cố ý không sử dụng cách phân giải động.

## 11. Lab B: quan sát runtime DNS với `resolve` hoặc biến

Để đánh giá việc cập nhật IP **không cần reload Nginx**, cần một DNS server thử nghiệm có thể đổi A record của `api.dns-lab.test` và được Nginx truy vấn lúc runtime.

### 11.1. Điều kiện chuẩn bị

Cần có:

- Một DNS resolver lab, ví dụ `10.20.0.53`, thực sự phục vụ vùng `dns-lab.test`.
- Backend A `10.20.0.11:9000` trả text `A`.
- Backend B `10.20.0.12:9000` trả text `B`.
- Quyền đổi A record trong vùng DNS lab.
- Một Nginx phiên bản hỗ trợ `server ... resolve`, hoặc cấu hình biến `proxy_pass` nếu không có tính năng đó.
- Access log ghi địa chỉ upstream thật.

Nếu không có DNS lab, **không thể khẳng định đã kiểm tra dynamic resolution chỉ bằng cách thay `/etc/hosts`**. Nginx runtime resolver có thể truy vấn DNS server riêng và không dùng mapping hosts như OS.

### 11.2. Phương án 1: dynamic upstream group

```nginx
http {
    resolver 10.20.0.53 valid=5s ipv6=off;
    resolver_timeout 2s;

    upstream dns_lab_pool {
        zone dns_lab_pool 64k;
        server api.dns-lab.test:9000 resolve;
    }

    log_format dns_lab
        '"$request" upstream="$upstream_addr" '
        'upstream_status="$upstream_status" status=$status';

    server {
        listen 127.0.0.1:18080;
        access_log /var/log/nginx/dns-lab.log dns_lab;

        location / {
            proxy_pass http://dns_lab_pool;
        }
    }
}
```

Đây là một **đoạn cấu hình trong HTTP**; cần ghép vào một cấu hình Nginx có đủ `main` và `events` nếu chạy instance độc lập.

Yêu cầu phiên bản như đã nói ở mục 5. Nên chạy `nginx -t` trước; nếu thiếu tính năng `resolve`, chuyển sang phương án khác hoặc nâng cấp theo quy trình an toàn, không xóa `zone` rồi mặc định cơ chế vẫn hoạt động.

### 11.3. Phương án 2: URL động với biến

```nginx
http {
    resolver 10.20.0.53 valid=5s ipv6=off;
    resolver_timeout 2s;

    log_format dns_lab
        '"$request" upstream="$upstream_addr" '
        'upstream_status="$upstream_status" status=$status';

    server {
        listen 127.0.0.1:18080;
        access_log /var/log/nginx/dns-lab.log dns_lab;

        location / {
            set $backend_target "api.dns-lab.test:9000";
            proxy_pass http://$backend_target;
        }
    }
}
```

Khác với cấu hình đầu, phương án này không khai báo `upstream dns_lab_pool` mà để URL proxy có biến dùng runtime resolver. Phải kiểm thử đầy đủ URI và các policy backend.

### 11.4. Kịch bản kiểm tra theo thời gian

| Mốc | DNS authoritative trong lab | Hành động | Kết quả mong đợi |
|---|---|---|---|
| T0 | `api.dns-lab.test → A` | Nạp config Nginx, gọi front | Request vào A |
| T1 | `A` | Lặp lại vài request | Log chỉ A nếu không có peer khác |
| T2 | Đổi sang `B` | Xác minh DNS trả B | DNS đã đổi, chưa chắc Nginx đổi ngay |
| T3 | `B` | Tiếp tục gọi front mà **không reload** | Trong một khoảng phù hợp cache, request mới có thể vào B |
| T4 | `B` | Đối chiếu `$upstream_addr` | Xác nhận IP đích thực tế |
| T5 | Đổi về `A` (nếu cần) | Quan sát phục hồi và rollback | Request mới có thể quay về A theo cơ chế runtime |

Các mốc không gắn với con số giây tuyệt đối. Nếu Nginx vẫn gửi vào A sau thời hạn dự kiến, kiểm tra DNS query thực sự, `valid`, cấu hình có hiệu lực và nguồn tên, không giả định dynamic DNS “luôn hỏng”.

### 11.5. Lệnh quan sát

```bash
# Truy vấn đúng DNS lab:
dig @10.20.0.53 api.dns-lab.test A

# Request qua front:
curl -i http://127.0.0.1:18080/

# Quan sát log Nginx:
tail -n 30 /var/log/nginx/dns-lab.log
```

Đường log phải phù hợp với môi trường chạy. Nếu Nginx đang trong container, đường dẫn log và command quan sát có thể khác.

Để xác minh backend mới **thật sự sẵn sàng**, dùng một request trực tiếp tới backend B tại địa chỉ kiểm thử, không chỉ nhìn DNS A record:

```bash
curl -i http://10.20.0.12:9000/
```

Nếu DNS ra B nhưng B chưa nghe cổng, việc Nginx phân giải đúng vẫn có thể tạo lỗi upstream.

### 11.6. Kiểm tra stale DNS và lỗi khi query thất bại

Trong lab, có thể tạm dừng DNS server **theo cách được phép** rồi quan sát:

- Runtime resolver có báo timeout hoặc lỗi phân giải không?
- Những địa chỉ còn nằm trong cache có tiếp tục dùng một thời gian không?
- Khi DNS phục hồi, request mới có được phân giải lại không?
- Access/error log ghi gì khi không thể tìm địa chỉ?

Không tiến hành thử mất DNS trên production. Khả năng giữ IP đã cache, trạng thái upstream khi DNS lỗi và thời gian retry là **chi tiết theo phiên bản/cơ chế runtime**; không kết luận Nginx lúc nào cũng giữ IP cũ hoặc lúc nào cũng xóa ngay.

## 12. DNS trả nhiều IP: cập nhật membership không đồng nghĩa load balancing đều

Một DNS name có thể trả nhiều A records:

```text
api.service.internal A 10.20.0.11
api.service.internal A 10.20.0.12
api.service.internal A 10.20.0.13
```

Khi kết hợp với upstream, Nginx có thể coi các địa chỉ đã phân giải là nhiều ứng viên kết nối theo cơ chế được cấu hình.

Tuy nhiên, cần phân biệt:

- **Tập DNS answers:** danh sách địa chỉ từ DNS.
- **Tập upstream peers:** địa chỉ Nginx đang quản lý tại một thời điểm.
- **Peer được chọn cho một request:** kết quả thuật toán cân bằng tải và trạng thái lỗi.
- **Địa chỉ TCP đang kết nối:** đích của socket hiện hữu.

Nếu DNS đổi từ A/B/C thành B/C/D, một dynamic upstream có thể thêm D và loại A khỏi tập peer khi cập nhật. Nhưng không có cam kết rằng traffic B/C/D sẽ chính xác 1/3; trọng số, khả dụng, số request và session affinity đều ảnh hưởng phân bố.

### 12.1. DNS Round Robin và Nginx load balancing là hai lớp khác nhau

DNS server có thể trả thứ tự A records khác nhau cho từng query. Nginx lại chọn peer theo thuật toán của nó khi tập địa chỉ đã được phân giải.

Khi phân tích tải, không dùng thứ tự một lần chạy `dig` để khẳng định Nginx sẽ chọn IP đầu tiên cho mọi request.

### 12.2. Lỗi IP cũ chưa bị xóa khỏi tất cả record

Khi vận hành thay service, DNS có thể tạm trả **cả A cũ và B mới**. Khi đó Nginx kết nối đến A không nhất thiết là “stale DNS”; A vẫn có thể là một địa chỉ hợp lệ trong câu trả lời.

Để kết luận đúng, cần xác nhận tất cả A/AAAA, chuỗi CNAME, TTL, split-horizon và nguồn resolver đang dùng.

## 13. DNS lỗi: NXDOMAIN, SERVFAIL, timeout và IP không reachable

Một tên dịch vụ không phân giải được có thể ảnh hưởng khác nhau tùy cách cấu hình.

| Tình huống | Với static resolution | Với runtime resolution |
|---|---|---|
| Hostname không tồn tại khi nạp config | Nginx có thể không nạp được config mới | Request hoặc trạng thái peer có thể lỗi theo resolver |
| DNS timeout khi reload | Reload/config validation có thể thất bại | Có thể thất bại khi query runtime; cache còn hạn không đồng nghĩa mất ngay |
| DNS trả IP mới nhưng port đóng | Nginx có thể dùng IP cũ đến reload | Nginx có thể đến IP mới và gặp connection refused |
| DNS trả nhiều IP, một IP lỗi | Nginx chọn trong tập peer đã nạp | Tập peer cập nhật theo DNS, nhưng peer lỗi vẫn cần cơ chế failover |
| NXDOMAIN sau khi đổi record | Có thể ảnh hưởng lần nạp config tiếp theo | Có thể gây lỗi phân giải trong runtime |
| AAAA trả địa chỉ không có route | Có thể có lỗi kết nối IPv6 | Cần kiểm tra chính sách IPv6, resolver và route |

### 13.1. Một số thông báo cần nhận biết

Ví dụ ở thời điểm nạp cấu hình:

```text
host not found in upstream "api.service.internal"
```

Ví dụ khi dùng runtime resolver nhưng chưa cấu hình nguồn DNS phù hợp:

```text
no resolver defined to resolve api.service.internal
```

Ví dụ khi đã có IP nhưng backend không nhận kết nối:

```text
connect() failed (111: Connection refused) while connecting to upstream
```

Ba lỗi này có nguyên nhân rất khác:

1. **Tên không được phân giải** trong giai đoạn nạp cấu hình.
2. **Không có runtime resolver** khi Nginx cần phân giải động.
3. **Đã chọn được địa chỉ** nhưng TCP connection tới backend bị từ chối.

Không nên “sửa” lỗi loại 3 bằng cách hạ DNS TTL trước khi kiểm tra service có đang chạy và nghe đúng port hay không.

### 13.2. Phân biệt `502` và `504`

Khi Nginx không thể kết nối tới upstream vì connection refused hoặc kết nối bị đóng sai cách, client có thể nhận 502. Khi chờ kết nối/response quá lâu, client có thể nhận 504 tùy loại timeout và cấu hình.

Cần đọc **error log và `$upstream_addr`** để biết Nginx đang cố tới IP nào. Chỉ nhìn status cuối không đủ phân biệt DNS stale, lỗi mạng, process backend, TLS handshake hay timeout đọc response.

### 13.3. `proxy_next_upstream` không tự làm DNS resolve lại

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
}
```

Các directive retry giúp Nginx có thể thử peer khác **trong tập upstream đang biết**, nếu điều kiện cho phép. Nó **không phải** cơ chế yêu cầu DNS luôn lấy địa chỉ mới sau một lần kết nối thất bại.

Nếu tập peer chỉ có IP cũ `10.20.0.11`, retry không tự tạo IP mới `10.20.0.12` từ DNS. Cần thiết kế runtime resolution hoặc reload/membership update.

## 14. Kết nối dài và thời gian cạn lưu lượng từ IP cũ

### 14.1. HTTP keepalive

Nginx có thể giữ kết nối HTTP upstream để tái sử dụng theo cấu hình. Sau khi DNS đổi, một socket đang mở tới IP A vẫn có thể tồn tại. Phụ thuộc cách cập nhật peers và quản lý keepalive, việc chuyển dần sang B không nhất thiết hoàn tất tức thì.

Nếu cần ngừng máy cũ, xem số socket và request thực tế còn đến IP A, rồi thực hiện draining/timeout hợp lý.

### 14.2. WebSocket

WebSocket được thiết lập qua HTTP Upgrade rồi trở thành một kết nối hai chiều dài hạn. DNS thay IP chỉ ảnh hưởng đến khả năng **chọn backend cho kết nối mới**. Nó không tự chuyển các WebSocket frame của kết nối đã có từ A sang B.

Nếu A bị dừng đột ngột, client có thể mất kết nối và cần reconnect; ứng dụng phải quản lý state/resubscribe.

### 14.3. SSE và tải xuống file lớn

Một response SSE hoặc download file lớn có thể kéo dài nhiều phút. Khi Nginx đã bắt đầu nhận/gửi dữ liệu từ upstream A, đổi DNS sang B không có nghĩa nội dung đang truyền phải chuyển giữa chừng sang B.

Với các hệ thống này, giai đoạn chạy song song cần xét **thời gian response dài nhất thực tế**, timeout và các chính sách đóng kết nối.

### 14.4. gRPC

Nginx dùng `grpc_pass` và các cấu hình giao thức gRPC/HTTP2 tương ứng. Không giả định toàn bộ hành vi `proxy_pass` có biến và HTTP `server ... resolve` được áp dụng nguyên xi cho mọi gRPC route mà chưa kiểm tra module/phiên bản và routing upstream thực tế.

Đặc biệt với gRPC streaming, một stream đang chạy có thể vẫn dùng kết nối/backend cũ cho đến khi stream kết thúc.

## 15. Docker và Kubernetes: tên ổn định nhưng địa chỉ thay đổi

### 15.1. Docker Compose và embedded DNS

Trong một số mạng Docker Compose, hostname dịch vụ được phân giải bởi embedded DNS của Docker (thường có địa chỉ resolver đặc thù bên trong container). Khi container backend được tạo lại, IP của nó có thể thay đổi.

Một Nginx container dùng static hostname resolution có thể giữ IP cũ sau khi container backend thay. Dynamic DNS có thể cần cấu hình `resolver` phù hợp với **mạng container thực sự**.

Không tự chép `resolver 127.0.0.11;` sang máy vật lý hoặc Kubernetes chỉ vì nó quen thuộc trong Docker. Địa chỉ DNS đó có ý nghĩa trong môi trường Docker tương ứng, không phải một public resolver.

### 15.2. Kubernetes Service và headless Service

Có hai mô hình đáng phân biệt:

**ClusterIP Service:**

```text
Nginx → my-api.default.svc.cluster.local (ClusterIP ổn định)
                                   → Pod A/B/C qua Service routing
```

Pod IP thay đổi nhưng Nginx có thể vẫn kết nối tới **ClusterIP ổn định**, còn Kubernetes lo membership ở tầng Service.

**Headless Service:**

```text
Nginx → my-api-headless.default.svc.cluster.local
      → nhiều Pod IP trong DNS answer
```

Nếu Nginx gọi trực tiếp tập Pod IP được trả về từ DNS, cần xem khả năng runtime DNS refresh khi pod được tạo/hủy.

Không suy rằng tên kết thúc bằng `.svc.cluster.local` luôn yêu cầu Nginx `resolve`; phải kiểm tra **record nào thực sự được trả**, topology mạng và cách Service được định nghĩa.

### 15.3. Ingress/controller có thể quản lý membership khác DNS

Một số hệ thống Kubernetes dùng ingress controller theo dõi API endpoints và cập nhật cấu hình/upstream theo cơ chế riêng. Khi đó chuyển pod không nhất thiết dựa trên việc Nginx tự truy vấn DNS của backend.

Vì vậy, khi chẩn đoán, phải xác định:

- Nginx proxy đến ClusterIP?
- Nginx query DNS headless Service?
- Controller cập nhật trực tiếp danh sách endpoints?
- Một load balancer khác đang nằm giữa Nginx và pod?

Chỉ khi hiểu đường đi mới chọn được giải pháp phù hợp. Không bật đồng thời nhiều cơ chế update trùng lặp khi chưa kiểm chứng.

## 16. DNS, TLS đến upstream và Host header

Nginx có thể kết nối tới upstream bằng HTTPS:

```nginx
location /api/ {
    proxy_pass https://api.service.internal:9443;
    proxy_ssl_server_name on;
    proxy_ssl_name api.service.internal;
    proxy_ssl_verify on;
}
```

Đây là ví dụ minh họa các directive TLS upstream; để xác thực certificate thực sự, cần cấu hình trust store và các tham số TLS phù hợp, chẳng hạn `proxy_ssl_trusted_certificate` khi môi trường yêu cầu. Không xem snippet này là cấu hình production hoàn chỉnh.

Khi DNS đổi từ A sang B:

- IP kết nối có thể đổi.
- **Hostname logic** của upstream và tên dùng cho SNI/xác minh certificate có thể vẫn giữ nguyên.
- Backend mới phải có certificate hợp lệ cho hostname đã chọn hoặc được định tuyến qua một TLS endpoint phù hợp.
- Nếu backend mới chỉ nghe HTTP còn Nginx dùng HTTPS, lỗi TLS sẽ xuất hiện dù DNS đã phân giải đúng.
- `proxy_set_header Host` và `proxy_ssl_name` là hai cấu hình có vai trò khác nhau: HTTP Host header và tên TLS/SNI.

Đừng sửa hostname xác thực TLS thành IP tùy ý chỉ vì DNS thay địa chỉ. Thay đổi IP không đồng nghĩa thay đổi danh tính dịch vụ.

## 17. Chẩn đoán theo từng câu hỏi

### 17.1. “DNS đã đổi nhưng Nginx vẫn vào IP cũ”

Thứ tự điều tra:

1. Kiểm tra config `proxy_pass`/`upstream server`: hostname static, `resolve` hay biến?
2. Xác minh đúng binary và instance Nginx đang nhận traffic.
3. Đọc `nginx -T` để xem include và scope `resolver`, nhưng không coi đây là runtime IP dump.
4. Xem `$upstream_addr` cho các request mới.
5. Hỏi đúng DNS server mà Nginx sử dụng và so sánh A/AAAA/CNAME.
6. Nếu static, cân nhắc reload đúng instance sau khi xác minh DNS/config.
7. Nếu dynamic, kiểm tra `zone`, `resolver`, `valid` và khả năng phiên bản.
8. Kiểm tra request/connection cũ còn gắn IP A hay không.
9. Kiểm tra backend B đã ready và nghe đúng port chưa.
10. Giữ overlap/rollback cho đến khi lưu lượng cũ đã giảm an toàn.

### 17.2. “Sau deploy xuất hiện lỗi 502”

Câu hỏi đầu tiên: Nginx đang cố tới IP nào?

- Nếu vẫn tới **A đã tắt**: xem stale static resolution, dynamic cache và quá trình drain.
- Nếu tới **B mới**: xem port listener, firewall, TLS, readiness và backend logs.
- Nếu không có upstream address hợp lệ: xem lỗi DNS, resolver hoặc tên không phân giải.
- Nếu đã retry nhiều peer: xem `$upstream_status`, số attempts và trạng thái từng node.

Một cấu hình có DNS refresh đúng vẫn có thể trả 502 nếu B chưa hoạt động. Ngược lại, một ứng dụng hoạt động ở B không giúp Nginx static tự biết IP của B.

### 17.3. “`nginx -t` thành công nhưng traffic không đổi”

`nginx -t` **không reload**. Nếu chưa áp dụng cấu hình, process đang phục vụ tiếp tục dùng trạng thái cũ. Kiểm tra đúng tiến trình/chế độ khởi chạy rồi reload đúng nơi.

### 17.4. “DNS test ra IP khác nhau giữa host và container”

Hãy chạy DNS query trong **network namespace/container nơi Nginx thực sự hoạt động** và hỏi resolver tương ứng. DNS nội bộ, search suffix và split-horizon có thể làm query từ host khác kết quả query trong container.

### 17.5. “Chỉ một phần request đi vào IP cũ”

Có thể do:

- Nhiều A records vẫn chứa IP cũ.
- Nhiều Nginx instances chưa đồng bộ config/reload.
- DNS cache hết hạn ở các thời điểm khác nhau.
- Worker cũ đang drain request.
- Upstream keepalive hoặc kết nối dài.
- Một upstream path/location khác vẫn sử dụng hostname hoặc IP cũ.
- Retry/failover chọn peer cũ hoặc một service trung gian vẫn forward sang A.

Đừng kết luận một trong số đó là nguyên nhân chỉ từ một dòng log; cần đối chiếu topology và dữ liệu theo thời gian.

## 18. Ma trận kiểm thử chuyển IP trước khi production

Một kế hoạch kiểm thử nên ghi rõ hành vi mong đợi:

| Test case | Dữ liệu đầu vào | Kết quả cần kiểm tra |
|---|---|---|
| DNS A record ổn định | A duy nhất | Request đi A |
| DNS đổi A → B, không reload static | Static config | Có thể tiếp tục A; ghi bằng log |
| DNS đổi A → B, reload static | Reload đúng instance | New workers/request bắt đầu đi B |
| DNS đổi A → B, dynamic resolve | `resolve` + `zone` + `resolver` | Sau thời hạn thích hợp, request mới đi B |
| DNS đổi A → B, proxy_pass biến | `resolver` + biến hostname | Sau thời hạn thích hợp, request mới đi B và URI đúng |
| DNS trả A và B cùng lúc | Hai A records | Quan sát phân bố và peer list |
| B có DNS nhưng chưa mở cổng | B:port không lắng nghe | Lỗi kết nối/upstream có thể xảy ra |
| DNS NXDOMAIN | Tên bị xóa trong lab | Log lỗi phân giải, behavior theo mode |
| DNS chậm/timeout | Resolver bị giới hạn trong lab | Phân biệt thời gian DNS và upstream timeout |
| IPv6 AAAA sai route | DNS trả AAAA không reachable | Kiểm tra IPv6, resolver và kết nối |
| WebSocket đang mở | A đang phục vụ kết nối dài | Không chuyển giữa kết nối sang B tự động |
| Nhiều instance Nginx | Reload một phần | Tìm instance còn dùng A |
| Backend B có TLS sai | HTTPS upstream tới B | DNS đúng nhưng handshake/cert lỗi |
| Rollback B → A | DNS/membership rollback | Quan sát request mới trở lại A sau thời hạn phù hợp |

### 18.1. Chỉ đo response status là chưa đủ

Giả sử A và B cùng trả `200 OK`. Chỉ dùng:

```bash
curl -I https://app.example.test/api/health
```

không chứng minh request đã chuyển tới B. Cần một dấu vết backend được phép dùng trong lab hoặc log `$upstream_addr` ở front Nginx.

Đối với production, ưu tiên log/metrics và ID backend nội bộ thay vì phát thông tin hạ tầng nhạy cảm cho client.

### 18.2. So sánh trước/sau bằng thời gian thực

Trong môi trường thử nghiệm, có thể gọi nhiều request với khoảng cách thời gian phù hợp, ghi lại `$upstream_addr` cùng timestamp. Sau khi thay DNS, tính thời gian từ lúc DNS server trả B đến lúc request mới đầu tiên đi B và đến lúc lưu lượng tới A không còn.

**Đây là hai chỉ số khác nhau.** Với static resolution, thời gian đầu tiên đi B có thể phụ thuộc thời điểm reload; với dynamic, phụ thuộc cache/refresh; với kết nối dài, thời gian ngừng toàn bộ lưu lượng A có thể còn lâu hơn.

## 19. Rủi ro bảo mật và vận hành khi dùng DNS động

Dynamic resolution tăng tính linh hoạt nhưng cũng thay đổi mô hình tin cậy.

### 19.1. DNS server phải đáng tin

Khi `resolver` trả IP cho hostname backend, Nginx có thể kết nối đến IP đó. Nếu DNS server bị cấu hình sai hoặc bị tấn công, backend có thể bị chuyển sang địa chỉ ngoài ý định.

Đặt `resolver` tới DNS server quản lý trong network tin cậy, kiểm soát thay đổi bản ghi và giám sát kết quả. Với dịch vụ nhạy cảm, xác thực TLS upstream hoặc cơ chế mTLS phù hợp giúp giảm rủi ro kết nối sai đích.

### 19.2. Không dùng hostname từ request làm upstream tùy ý

Ngay cả khi backend chỉ là HTTP internal, một `proxy_pass` có biến lấy từ query/header chưa xác minh có thể biến Nginx thành proxy tới mạng nội bộ ngoài ý muốn. Dùng mapping tĩnh/allowlist và chính sách mạng.

### 19.3. Log DNS/IP và dữ liệu cá nhân

`$upstream_addr` thường là thông tin hạ tầng; `$remote_addr` và URL request có thể chứa dữ liệu cá nhân hoặc token. Khi chẩn đoán, nên ghi những biến cần thiết, giới hạn truy cập và thời hạn lưu, tránh chia sẻ nguyên bản log nhạy cảm.

### 19.4. Kiểm soát tần suất cập nhật

TTL/`valid` cực ngắn có thể tăng DNS query load mà không giúp backend cutover nếu vẫn giữ các kết nối dài. TTL quá dài lại làm chuyển đổi chậm. Chọn giá trị từ yêu cầu triển khai, năng lực DNS và thời gian overlap, không chỉ theo cảm giác.

## 20. Bài tập và đáp án

### Bài 1. TTL đã hết nhưng vẫn kết nối IP cũ

```nginx
location / {
    proxy_pass http://api.service.internal:9000;
}
```

DNS đổi từ A sang B, TTL chỉ 5 giây. Sau 30 giây không reload, request vẫn tới A. Có bất thường không?

**Đáp án:** Không nhất thiết. Với hostname static, Nginx thường giữ địa chỉ đã phân giải khi nạp config; TTL không buộc nó truy vấn lại. Kiểm tra bằng `$upstream_addr` và cân nhắc reload hoặc cơ chế DNS động.

### Bài 2. Thêm `resolver` là đủ?

```nginx
http {
    resolver 10.20.0.53 valid=5s;

    server {
        listen 8080;
        location / {
            proxy_pass http://api.service.internal:9000;
        }
    }
}
```

**Câu hỏi:** Nginx chắc chắn cập nhật IP sau 5 giây?

**Đáp án:** Không. `resolver` riêng không biến mọi hostname tĩnh thành runtime DNS lookup. Cần thiết kế `server ... resolve` hoặc `proxy_pass` có biến đúng cách.

### Bài 3. Khác biệt giữa hai dạng upstream

So sánh:

```nginx
upstream a {
    server api.service.internal:9000;
}

upstream b {
    zone b 64k;
    server api.service.internal:9000 resolve;
}
```

Giả sử `http` đã khai báo resolver phù hợp và binary hỗ trợ `resolve`.

**Đáp án:** Nhóm `a` thường giữ danh sách IP từ lúc nạp config, còn `b` có cơ chế cập nhật IP hostname trong runtime theo DNS. `zone` là điều kiện của dynamic upstream group. Hai nhóm vẫn chịu ảnh hưởng trạng thái backend và kết nối đang chạy.

### Bài 4. IP mới đã sẵn sàng?

DNS trả `10.20.0.12`, Nginx runtime cũng log `upstream="10.20.0.12:9000"`, nhưng client nhận 502. DNS có nhất thiết sai không?

**Đáp án:** Không. DNS đã cung cấp IP đích và Nginx đã thử IP đó. Cần kiểm tra listener, firewall, backend readiness, protocol, TLS và error log.

### Bài 5. Tại sao `nginx -t` chưa giải quyết vấn đề?

Sau khi đổi DNS, `nginx -t` thành công nhưng request vẫn tới IP cũ.

**Đáp án:** `-t` kiểm tra cấu hình, không reload Nginx đang chạy. Nếu dùng static resolution, cần áp dụng cấu hình mới qua quy trình reload phù hợp và quan sát worker/connection.

### Bài 6. Biến trong `proxy_pass`

```nginx
set $backend_target "api.service.internal:9000";
proxy_pass http://$backend_target;
```

**Câu hỏi:** Điều gì phải kiểm tra thêm sau khi đổi từ URL tĩnh sang biến?

**Đáp án:** Phải có runtime resolver phù hợp, kiểm tra request URI/query ở backend, TLS/Host nếu có, và tránh hostname lấy từ dữ liệu client tùy ý. Biến có thể thay semantics của URI part và upstream selection.

### Bài 7. Đổi DNS cho WebSocket

Một client đã có WebSocket connection tới backend A. DNS cập nhật sang B. Kết nối đó có tự chuyển sang B không?

**Đáp án:** Không. Kết nối đang tồn tại vẫn gắn với endpoint đã chọn, trừ khi ngắt và thiết lập kết nối mới. Ứng dụng phải hỗ trợ reconnect và state recovery.

### Bài 8. Nhiều A records

DNS trả `10.20.0.11` và `10.20.0.12`. Một nửa request có chắc tới mỗi IP không?

**Đáp án:** Không. Tập DNS answers không quyết định trực tiếp tỷ lệ request. Nginx dùng thuật toán upstream, trọng số, tình trạng peer và tải thực tế.

### Bài 9. Nhầm Kubernetes Service và pod

Nginx proxy tới hostname của một ClusterIP Service. Pod A được thay bằng Pod B nhưng ClusterIP không đổi. Nginx có nhất thiết phải resolve lại để dùng pod B không?

**Đáp án:** Không nhất thiết. Kubernetes Service routing có thể chọn pod mới phía sau ClusterIP ổn định. Cần xác định Nginx gọi Service IP hay trực tiếp headless/pod IP trước khi kết luận.

### Bài 10. Reload khi DNS mới lỗi

DNS đổi sang tên chưa phân giải được trong vùng mạng của Nginx. Lúc reload có thể gặp gì?

**Đáp án:** Nếu cấu hình yêu cầu static name resolution ngay khi nạp, reload/config validation có thể thất bại. Phải giữ cơ chế rollback, sửa nguồn DNS và xác minh instance cũ còn phục vụ, thay vì dừng backend cũ ngay.

### Bài 11. Vì sao cần overlap?

Backend A phục vụ SSE kéo dài 30 phút; DNS đã chuyển toàn bộ A records sang B sau vài giây. Có thể dừng A ngay không?

**Đáp án:** Không nên nếu còn stream/kết nối hiện hữu tới A. DNS mới ảnh hưởng lựa chọn kết nối mới, không di chuyển stream đã mở. Cần drain và chờ điều kiện ngắt kết nối an toàn.

### Bài 12. Vì sao `proxy_next_upstream` không giải quyết stale DNS?

Nginx static chỉ nạp IP A. A dừng, DNS đã có IP B. Bật retry có đảm bảo Nginx tìm ra B?

**Đáp án:** Không. Retry chọn trong các peer Nginx đang biết; nó không tự refresh DNS để có B. Cần cập nhật địa chỉ/membership.

### Bài 13. Kiểm tra DNS nào?

`getent` trên host trả A; `dig @10.20.0.53` trong container trả B. Nên tin kết quả nào?

**Đáp án:** Phải kiểm tra cơ chế resolution Nginx đang sử dụng và chạy phép đo trong đúng môi trường process. Static resolution có thể đi qua OS resolver khi nạp config; runtime resolution sử dụng `resolver` đã khai báo. Hai lệnh không cùng nguồn thì không thể chọn một kết quả làm “sự thật của Nginx” khi chưa kiểm tra.

### Bài 14. Nguy cơ dùng input làm backend đích

```nginx
proxy_pass http://$http_x_backend;
```

**Câu hỏi:** Vì sao không an toàn nếu client được quyền gửi `X-Backend`?

**Đáp án:** Client có thể chọn hostname hoặc IP ngoài danh sách dịch vụ được phép, gây SSRF/proxy mở hoặc vượt kiểm soát mạng. Dùng mapping/allowlist và kiểm soát topology thay vì một biến không tin cậy.

## 21. Checklist trước khi chuyển IP upstream

- [ ] Đã xác định **hostname có phân giải tĩnh hay động** ở cấu hình hiệu lực.
- [ ] Đã kiểm tra phiên bản Nginx và hỗ trợ `server ... resolve`/`zone` nếu dùng.
- [ ] Có DNS server tin cậy thực sự truy cập được từ process/container Nginx.
- [ ] Đã xác minh tất cả A/AAAA/CNAME và tác động của TTL/`valid`.
- [ ] Đã phân biệt DNS của OS và `resolver` của Nginx.
- [ ] Nếu dùng `proxy_pass` có biến, đã kiểm tra path/query/TLS/Host và rủi ro SSRF.
- [ ] Đã chuẩn bị backend mới và xác minh readiness trước khi đổi record.
- [ ] Đã bảo đảm backend cũ vẫn phục vụ trong giai đoạn overlap đủ dài.
- [ ] Đã phân biệt thời điểm **new request bắt đầu dùng IP mới** với thời điểm **không còn kết nối cũ**.
- [ ] Đã theo dõi `$upstream_addr`, `$upstream_status`, latency, 502/504 và error log.
- [ ] Đã kiểm thử tình huống DNS timeout/NXDOMAIN, backend port đóng và lỗi TLS.
- [ ] Đã xác nhận các Nginx instances cùng dùng chính sách phù hợp.
- [ ] Với WebSocket/SSE/gRPC streaming, đã có phương án draining và reconnect.
- [ ] Đã kiểm tra kube Service/VIP/proxy khác có thay membership ở tầng dưới không.
- [ ] Đã chạy `nginx -t` và áp dụng thay đổi đúng instance khi cần reload.
- [ ] Đã có rollback và quy trình xử lý nếu DNS mới trả IP sai hoặc backend mới lỗi.

## 22. Kết luận

**Đổi DNS record không có nghĩa Nginx đang chạy tự động đổi upstream IP.** Với cấu hình hostname static trong `proxy_pass` hoặc `upstream server`, Nginx thường dùng địa chỉ đã phân giải khi nạp cấu hình cho đến khi reload. TTL ngắn không tự làm các worker hiện hữu tra cứu lại.

Để cập nhật địa chỉ trong runtime, có thể dùng `server ... resolve` cùng `zone` và `resolver` trên những phiên bản hỗ trợ, hoặc dùng `proxy_pass` có biến với runtime resolver phù hợp. Cả hai đều có ràng buộc về DNS cache, tính sẵn sàng của backend, URI, kết nối lâu dài và bảo mật.

**Phép đo quyết định là địa chỉ upstream thật sự được thử**, ví dụ `$upstream_addr`, kết hợp lỗi/latency, chứ không chỉ là `dig` trả IP mới hay `nginx -t` thành công. Một cutover an toàn cần backend mới sẵn sàng, overlap đủ lâu, quan sát traffic đang chạy và khả năng rollback.

## Tài liệu tham khảo

- [NGINX — ngx_http_upstream_module: server và resolve](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server)
- [NGINX — ngx_http_upstream_module: zone](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#zone)
- [NGINX — ngx_http_core_module: resolver và resolver_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver)
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [NGINX — ngx_http_proxy_module: proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [NGINX — Dynamic Configuration of Upstreams](https://docs.nginx.com/nginx/admin-guide/load-balancer/dynamic-configuration-api/)
