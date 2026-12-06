# Cấu hình resolver, resolver_timeout và thời hạn lưu kết quả phân giải trong Nginx

Một Nginx reverse proxy chuyển request đến tên `api.service.test`. Khi container backend được thay mới, DNS trỏ tên ấy từ `10.10.1.21` sang `10.10.1.34`. Bạn đã kiểm tra DNS và thấy địa chỉ mới, nhưng Nginx vẫn gọi IP cũ; sau một lần reload, mọi thứ lại hoạt động. Ở dịch vụ khác, Nginx liên tục phân giải DNS và sinh nhiều truy vấn đến mức DNS nội bộ quá tải. Hai tình huống trông trái ngược này đều bắt nguồn từ việc hiểu chưa đúng **Nginx phân giải tên ở thời điểm nào, dùng resolver nào và giữ kết quả trong bao lâu**.

Trong Nginx, không phải cứ viết `resolver ... valid=10s;` là mọi hostname trong `proxy_pass` hoặc `upstream` sẽ được cập nhật sau mỗi 10 giây. Cần phân biệt **phân giải khi nạp cấu hình**, **phân giải lúc xử lý request**, và **theo dõi thay đổi IP của một upstream server**. Chỉ những cơ chế thực sự sử dụng DNS resolver tại runtime mới có ý nghĩa cập nhật theo TTL/`valid`.

Bài thuộc chương **DNS của upstream** trong module `NETWORK_PROXY_NGINX`. Module tập trung thực hành Nginx làm web server và reverse proxy qua virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS và các tình huống nâng cao về cache, WebSocket, gRPC, truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Chủ đề bài này là **`resolver`, `resolver_timeout` và thời hạn lưu kết quả phân giải**, với ví dụ áp dụng cho container, Kubernetes, backend có IP thay đổi và proxy nhiều node.

Sau bài học, bạn có thể:

- Phân biệt DNS lookup của hệ điều hành khi nạp cấu hình với DNS resolver bất đồng bộ của Nginx lúc runtime.
- Cấu hình `resolver` đúng context, chọn DNS server tin cậy, chọn IPv4/IPv6 và quyết định `valid`.
- Hiểu `resolver_timeout` giới hạn chờ DNS, không phải timeout kết nối, gửi hay đọc HTTP từ upstream.
- Cấu hình cập nhật IP động qua `server ... resolve` trong `upstream` khi phiên bản hỗ trợ, hoặc qua `proxy_pass` có biến trong những tình huống phù hợp.
- Dự đoán tác động của DNS TTL, cache, thay đổi bản ghi A/AAAA, NXDOMAIN và DNS server lỗi đến khả dụng.
- Phân biệt tình huống Nginx vẫn dùng IP cũ với tình huống backend đã trả lỗi sau khi DNS được phân giải đúng.
- Thiết lập phép thử có thể tái hiện sự thay đổi địa chỉ DNS, quan sát kết quả bằng log, `dig`, `curl` và cấu hình hiệu lực.

## 1. DNS là một bước riêng trước khi kết nối upstream

Giả sử client gọi `https://app.example.test/catalog`. Edge hoặc Nginx phía trước chọn virtual host rồi định tuyến tới upstream `catalog.service.test:8080`. Nginx cần biết **địa chỉ IP** của tên này trước khi mở kết nối TCP đến backend.

```mermaid
flowchart LR
    C["Client"] --> N["Nginx<br/>reverse proxy"]
    N -->|"Hỏi địa chỉ catalog.service.test<br/>khi cơ chế runtime cần"| D["DNS resolver"]
    D -->|"A/AAAA + TTL"| N
    N -->|"TCP/TLS đến địa chỉ IP"| B["Backend service"]
```

Ba thành phần có vai trò khác nhau:

| Thành phần | Quyết định điều gì? | Ví dụ |
| --- | --- | --- |
| DNS | Tên `catalog.service.test` hiện trỏ tới những IP nào | `10.10.1.21`, `10.10.1.34` |
| Resolver/cache của Nginx | Khi nào hỏi DNS, giữ câu trả lời bao lâu | `resolver 10.96.0.10 valid=10s;` |
| HTTP upstream/proxy | Chọn backend, kết nối, gửi request, nhận response | `proxy_pass`, `upstream`, `proxy_connect_timeout` |

DNS **không** kiểm tra backend có đang trả HTTP 200 hay không. Một IP vẫn xuất hiện trong DNS dù app ở IP đó không mở cổng 8080, trả 503 hoặc gặp lỗi chứng chỉ TLS. Ngược lại, một backend khỏe hoàn toàn vẫn không thể được gọi nếu Nginx không phân giải được hostname.

Cần làm rõ ba mốc:

1. **Tên được phân giải lúc nào?** Khi nạp/reload cấu hình hay trong runtime?
2. **Kết quả được lưu ở đâu và trong bao lâu?** OS/Nginx resolver cache hay cache tầng DNS trung gian?
3. **Có được phép cập nhật danh sách peer không?** Chỉ có TTL ngắn không đồng nghĩa upstream group tự cập nhật IP.

## 2. Ba cách dùng hostname trong HTTP reverse proxy

### 2.1. Tên cố định: phân giải khi nạp cấu hình

Ví dụ quen thuộc:

```nginx
server {
    listen 8080;

    location /api/ {
        proxy_pass http://api.service.test:9000;
    }
}
```

Với hostname literal trong `proxy_pass`, Nginx thông thường phân giải tên khi tải cấu hình. Kết quả có thể được dùng cho các worker đang chạy đến khi cấu hình được nạp lại; một thay đổi DNS về sau **không tự khiến dạng này tra cứu lại theo `valid`**.

Tương tự:

```nginx
upstream api_pool {
    server api.service.test:9000;
}

server {
    listen 8080;
    location /api/ {
        proxy_pass http://api_pool;
    }
}
```

Nếu `server api.service.test:9000;` **không có `resolve`**, địa chỉ thường được xác định khi cấu hình được nạp. Thêm `resolver 10.0.0.53 valid=5s;` ở `http` không tự biến một cấu hình upstream tĩnh thành DNS dynamic.

**Hệ quả vận hành:** nếu hostname không phân giải được khi startup/reload, cấu hình tĩnh có thể báo lỗi và không nạp được. Nếu DNS đổi sau khi Nginx đã nạp, bạn có thể thấy địa chỉ cũ tiếp tục được dùng cho đến khi reload.

### 2.2. Biến trong proxy_pass: phân giải trong runtime

Có thể tạo hostname từ một **biến được cấu hình cố định hoặc lấy từ nguồn đã kiểm soát**:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 3s;

    set $backend_host api.service.test;

    location /api/ {
        proxy_pass http://$backend_host:9000;
        proxy_set_header Host $backend_host;
    }
}
```

Khi `proxy_pass` có biến và hostname không trùng một upstream group đã khai báo, Nginx sử dụng resolver đã cấu hình để phân giải tên tại runtime. `valid=10s` có thể ảnh hưởng thời gian giữ câu trả lời DNS trong cache của resolver Nginx; sau khi cache hết hiệu lực, request tiếp theo có thể dẫn tới tra cứu mới.

**Không tự động sử dụng ví dụ `127.0.0.11` trên mọi máy.** Đây là địa chỉ DNS nhúng thường gặp trong container trên **Docker user-defined network**, không phải DNS mặc định của Linux, Windows, Kubernetes hay mọi môi trường Docker. Cần xác nhận DNS server thực sự có thể truy cập từ chính namespace mạng của Nginx.

Một số khác biệt khi dùng `proxy_pass` có biến:

- Cách thay thế phần URI theo `location` có thể khác với `proxy_pass` literal; cần thử path/query thực tế.
- `proxy_redirect default;` không được hỗ trợ khi `proxy_pass` chứa biến.
- Nếu không có upstream group, bạn không tự nhiên có đầy đủ các hành vi cấu hình nhóm peer của một `upstream` tĩnh.
- Tuyệt đối không lấy hostname/backend trực tiếp từ một header hoặc tham số do client kiểm soát, vì có thể tạo **SSRF** hoặc proxy mở đến mạng nội bộ.

### 2.3. Upstream server resolve: cập nhật peer theo DNS

Trên Nginx OSS **từ phiên bản 1.27.3**, tham số `resolve` cho `server` trong HTTP `upstream` hỗ trợ giám sát thay đổi địa chỉ và cập nhật danh sách peer mà **không cần reload**. Trước phiên bản đó, chức năng này thuộc gói thương mại trong HTTP upstream module.

Ví dụ với phiên bản hỗ trợ:

```nginx
upstream api_pool {
    zone api_pool 64k;

    resolver 10.0.0.53 valid=10s ipv6=off;
    resolver_timeout 3s;

    server api.service.test:9000 resolve;
}

server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_set_header Host api.service.test;
    }
}
```

Ở đây:

- `zone api_pool 64k;` cấp **shared-memory zone** cho upstream group, điều kiện cần cho thay đổi DNS động của peer.
- `server ... resolve;` yêu cầu giám sát thay đổi địa chỉ ứng với hostname đã khai báo.
- `resolver` chỉ DNS server mà tính năng dynamic dùng, còn `valid` kiểm soát thời hạn cache câu trả lời khi phù hợp.
- `resolver_timeout` giới hạn thời gian chờ phân giải hostname.
- `proxy_pass http://api_pool;` tiếp tục dùng **tên upstream group**, giúp quản lý backend và chính sách cân bằng tải trong group.

Ở phiên bản hỗ trợ, `resolver`/`resolver_timeout` có thể đặt ngay trong `upstream`. Ở cấu hình HTTP thông thường, hai directive này cũng có context `http`, `server` và `location` theo HTTP core module. Đừng chuyển một directive sang context tùy ý nếu bản Nginx cụ thể không hỗ trợ.

### 2.4. Bảng so sánh quan trọng nhất

| Mẫu cấu hình | DNS được tra lại khi runtime? | Cần gì để hoạt động? | Rủi ro cần nhớ |
| --- | --- | --- | --- |
| `proxy_pass http://api.service.test:9000;` | **Không mặc định** theo TTL trong Nginx proxy | Tên phân giải được khi nạp cấu hình | Có thể dùng IP cũ đến lần reload |
| `upstream { server api.service.test:9000; }` | **Không mặc định** nếu thiếu `resolve` | DNS khi nạp cấu hình | Thêm `resolver` riêng chưa làm peer tự đổi |
| `proxy_pass http://$backend_host:9000;` | Có thể tra DNS runtime qua resolver nội bộ | `resolver`, biến có giá trị phù hợp | Cú pháp URI/Host và nguy cơ host do client điều khiển |
| `upstream { zone ...; server api.service.test:9000 resolve; }` | **Có**, ở phiên bản hỗ trợ | `zone`, `resolve`, `resolver` | Phụ thuộc phiên bản và trạng thái DNS/peer |
| `proxy_pass http://10.10.1.21:9000;` | Không cần DNS | IP backend được cấu hình đúng | Đổi IP phải đổi cấu hình hoặc cơ chế khác |

**Bài học đầu tiên:** phải xác định **cơ chế sử dụng hostname** trước khi điều chỉnh TTL. Nếu vẫn dùng tên tĩnh nạp lúc startup, cấu hình `valid=5s` không sửa được hiện tượng IP không đổi.

## 3. Cấu hình resolver: cú pháp, context và nguồn DNS

Cú pháp trong HTTP core module, tóm lược:

```nginx
resolver <dns-server> ... [valid=<time>] [ipv4=on|off] [ipv6=on|off];
resolver_timeout <time>;
```

Ví dụ dùng resolver nội bộ (địa chỉ minh họa, cần thay theo môi trường):

```nginx
http {
    resolver 10.0.0.53 10.0.0.54 valid=20s ipv6=off;
    resolver_timeout 4s;

    server {
        listen 8080;

        set $backend_host api.service.test;
        location / {
            proxy_pass http://$backend_host:9000;
        }
    }
}
```

Có thể chỉ định nhiều DNS server; Nginx truy vấn giữa những server được cấu hình theo cơ chế của resolver. Nếu không khai cổng, DNS thường dùng **port 53**. Có thể chỉ định cổng rõ, ví dụ:

```nginx
resolver 127.0.0.1:15353 valid=5s ipv6=off;
```

Nginx hỗ trợ địa chỉ DNS IPv6 ở dạng phù hợp, ví dụ `[::1]:5353` khi môi trường có DNS server tương ứng.

### 3.1. Context hợp lệ cần phân biệt

| Vị trí khai báo | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `http { resolver ...; }` | Mặc định DNS resolver cho những nơi HTTP cần runtime lookup | Áp dụng theo quy tắc kế thừa của directive |
| `server { resolver ...; }` | Chính sách DNS cho virtual host | Hữu ích nếu các server có DNS environment khác nhau |
| `location { resolver ...; }` | Chính sách DNS cho handler cụ thể | Có thể kiểm soát endpoint proxy động |
| `upstream { resolver ...; }` | Resolver cho các peer `resolve` thuộc group, **Nginx OSS từ 1.27.3** | Không dùng trên phiên bản chưa hỗ trợ |
| `stream { ... }` | Là **module khác** với directive và quy tắc riêng | Không sao chép context HTTP sang TCP/UDP proxy mà không đọc tài liệu stream |

Trong một cấu hình có nhiều cấp, hãy tìm directive **có hiệu lực tại nơi lookup được thực hiện**. `nginx -T` in toàn bộ file include để bạn xác nhận resolver có thực sự được khai báo ở đúng phạm vi không.

### 3.2. Nginx runtime resolver không đồng nhất với resolver của hệ điều hành

Khi chạy `getent hosts api.service.test`, bạn thường dùng cơ chế name-service của hệ điều hành. Nginx runtime resolver lại dùng **các nameserver chỉ định bởi `resolver`**. Vì vậy:

- `getent` thành công **không bảo đảm** `resolver 127.0.0.11;` hoạt động trong Nginx.
- `/etc/hosts` có thể giúp việc phân giải tên ở một số đường nạp cấu hình, nhưng **không nên kỳ vọng** Nginx runtime DNS resolver sẽ đọc `/etc/hosts` để giải tên tùy ý.
- `/etc/resolv.conf` mô tả DNS của hệ điều hành/container, nhưng Nginx runtime lookup cần có `resolver` phù hợp; không tự suy ra rằng mọi tên tĩnh/dynamic đều theo một cache thống nhất.
- Một container Nginx có namespace mạng khác host. DNS server `127.0.0.1` trong container thường là **chính container đó**, không phải localhost của máy chạy container.

**Cách kiểm tra:** xác nhận DNS server có thể được truy cập **từ nơi Nginx thực sự chạy**, bằng cùng namespace/container khi thích hợp.

### 3.3. Không đưa resolver tùy ý từ Internet vào hạ tầng nội bộ

DNS server quyết định Nginx sẽ kết nối đến IP nào khi hostname đổi. Đây là phần của trust boundary, không chỉ tối ưu hiệu năng.

- Ưu tiên DNS nội bộ được quản lý và bảo vệ, hoặc DNS của nền tảng container/orchestrator đã được xác minh.
- Giới hạn quyền thay đổi bản ghi DNS cho tên backend quan trọng.
- Tránh cho request client tự chọn hostname rồi Nginx đi hỏi DNS; nếu bắt buộc proxy động, phải có allowlist tên miền/IP và chính sách chống SSRF.
- Xác định rõ fallback khi DNS không sẵn sàng; không giả định thêm nhiều nameserver luôn an toàn nếu chúng trả dữ liệu không nhất quán.
- Kiểm tra cơ chế xác thực TLS upstream khi dùng `https://`, vì **phân giải đúng theo DNS không chứng minh backend là đối tượng đáng tin cậy**.

## 4. resolver_timeout: giới hạn chờ DNS, không phải chờ HTTP backend

Cú pháp:

```nginx
resolver_timeout 5s;
```

Giá trị mặc định theo HTTP core module là **30 giây**. Directive này xác định **timeout của thao tác phân giải tên** đối với các đường lookup dùng resolver Nginx.

Ví dụ:

```nginx
server {
    listen 8080;

    resolver 10.0.0.53 valid=15s;
    resolver_timeout 2s;

    set $backend_host api.service.test;
    location / {
        proxy_pass http://$backend_host:9000;
        proxy_connect_timeout 3s;
        proxy_send_timeout 10s;
        proxy_read_timeout 15s;
    }
}
```

Các timeout thực hiện việc khác nhau:

| Directive | Chờ điều gì? | Không quyết định điều gì? |
| --- | --- | --- |
| `resolver_timeout 2s` | Tối đa chờ hoạt động DNS resolution theo cơ chế Nginx | Không giới hạn thời gian backend chạy xử lý request |
| `proxy_connect_timeout 3s` | Thiết lập kết nối TCP/TLS tới upstream | Không quyết định khi nào DNS cache hết hạn |
| `proxy_send_timeout 10s` | Khoảng giữa các thao tác gửi request tới upstream | Không phải deadline toàn bộ upload |
| `proxy_read_timeout 15s` | Khoảng giữa các lần đọc dữ liệu response upstream | Không phải deadline toàn bộ response |
| `proxy_next_upstream_timeout` | Cửa sổ thời gian cho việc chuyển sang peer khác khi retry | Không thay `resolver_timeout` |
| `proxy_next_upstream_tries` | Số attempts upstream tối đa | Không điều chỉnh số lần DNS lookup |

Một request có thể:

1. Đợi DNS resolution khi cache chưa có kết quả hợp lệ.
2. Có được IP và thử kết nối upstream.
3. Chờ upstream nhận request.
4. Chờ response headers/body.

Nếu DNS thất bại trước khi chọn được upstream, việc tăng `proxy_read_timeout` không sửa được vấn đề. Ngược lại, nếu DNS trả IP đúng nhưng TCP connect timeout, thay `resolver_timeout` cũng không làm IP đó mở cổng.

### 4.1. Chọn resolver_timeout theo SLA, không mặc định càng dài càng tốt

Đặt quá cao khiến request đầu tiên cần DNS khi resolver đang lỗi có thể đợi lâu trước khi báo lỗi. Đặt quá thấp có thể sinh lỗi khi DNS nội bộ chậm tạm thời.

Ví dụ định hướng:

```text
Ngân sách latency client:         2.0 giây
DNS resolution không cache:       một phần của ngân sách này
TCP connect và TLS handshake:     một phần khác
Backend xử lý + response:         phần còn lại
```

Không có một giá trị `resolver_timeout` đúng cho mọi hạ tầng. Hãy đo latency DNS thực, tỷ lệ cache miss, thời gian connect và deadline client, sau đó chọn timeout đủ ngắn để không nuốt hết SLO nhưng đủ dài cho DNS hợp lệ đáp ứng trong điều kiện vận hành.

### 4.2. DNS timeout không tương đương một mã HTTP duy nhất ở mọi tình huống

Khi lookup thất bại, Nginx có thể trả lỗi gateway thích hợp và ghi thông điệp trong error log. Kết quả cụ thể chịu ảnh hưởng của thời điểm lỗi, nơi gọi resolver, cơ chế retry và phiên bản. **Đừng dự đoán chỉ từ `resolver_timeout` rằng client luôn nhận chính xác 502 hay 504.** Hãy dùng error log, upstream log và phép thử tại môi trường thực để xác định nguồn lỗi.

## 5. TTL, valid và bộ nhớ đệm DNS của Nginx

DNS A/AAAA response thường mang **TTL (Time To Live)**. TTL cho biết một câu trả lời DNS có thể được cache trong bao lâu theo giao thức DNS.

Theo tài liệu Nginx, **mặc định Nginx giữ câu trả lời DNS theo TTL của response**. Tham số tùy chọn `valid=<time>` cho phép **ghi đè thời gian giữ cache**.

```nginx
resolver 10.0.0.53;
```

Cấu hình trên tôn trọng TTL DNS mà resolver nhận trong điều kiện tương ứng. Khi thêm:

```nginx
resolver 10.0.0.53 valid=10s;
```

Nginx dùng khoảng hợp lệ do `valid` quyết định cho cache câu trả lời, thay vì đơn giản dùng TTL gốc của record. Đây **không phải** chỉ là một giới hạn tối đa thụ động; nó có thể làm Nginx giữ câu trả lời lâu hơn TTL ngắn hoặc hỏi lại sớm hơn TTL dài trong những trường hợp liên quan.

### 5.1. Dòng thời gian minh họa

Giả sử DNS trả:

```text
t = 00s: api.service.test -> 10.10.1.21, TTL=30s
t = 12s: DNS authoritative đổi sang 10.10.1.34
t = 30s: hết thời hạn cache theo TTL ban đầu ở Nginx
t >= 30s: lookup tiếp theo có thể nhận IP mới
```

```mermaid
flowchart LR
    A["t=0: DNS trả IP A<br/>TTL 30s"] --> B["Nginx dùng kết quả cache"]
    B --> C["t=12: bản ghi đổi IP B"]
    C --> D["Cache chưa hết hạn<br/>có thể vẫn dùng IP A"]
    D --> E["Sau thời gian hợp lệ<br/>lookup tiếp theo"]
    E --> F["DNS có thể trả IP B"]
```

Đây là **mô hình minh họa**, không phải đồng hồ cam kết Nginx gửi truy vấn đúng tại giây 30. Thực tế còn phụ thuộc thời điểm có request/cơ chế theo dõi peer, DNS server trung gian, kết quả được cache ở nhiều lớp, độ trễ mạng và những kết nối đang mở.

### 5.2. valid ngắn và valid dài ảnh hưởng khác nhau

| DNS trả TTL | Nginx cấu hình | Tác động có thể có |
| --- | --- | --- |
| `5s` | `resolver 10.0.0.53;` | Hết hạn theo TTL nhận được, cần lookup mới khi cần |
| `5s` | `valid=30s` | Có thể giữ địa chỉ cũ lâu hơn ý định của DNS |
| `60s` | `valid=10s` | Có thể hỏi DNS thường xuyên hơn, tăng tải truy vấn |
| `300s` | Không đặt `valid` | Có thể dùng đáp án nhiều phút nếu không có cơ chế làm mới khác |
| `10s` | `valid=10s` | Thời hạn Nginx gần với TTL DNS trong ví dụ, vẫn không bảo đảm mốc chuyển IP chính xác |

Cần chọn `valid` dựa trên **tốc độ thay đổi IP**, **độ tin cậy DNS**, **lưu lượng** và **mức độ chấp nhận dùng địa chỉ cũ**, không chỉ vì “càng ít giây càng realtime”.

### 5.3. valid không phải tần suất bắt buộc gửi DNS request

Những suy luận sai phổ biến:

- `valid=5s` **không có nghĩa** Nginx phải gửi đúng một DNS query mỗi năm giây cho mọi hostname.
- `valid=5s` **không có nghĩa** một hostname literal chỉ được phân giải lúc startup sẽ tự thay đổi sau năm giây.
- `valid=5s` **không có nghĩa** Nginx dừng ngay mọi keepalive connection đã tồn tại tới IP cũ.
- `valid=5s` **không có nghĩa** DNS authoritative đổi thì mọi recursive resolver/cache trung gian đã biết địa chỉ mới.
- `valid=5s` **không có nghĩa** request đang chạy được chuyển giữa hai IP.

Với request-driven runtime resolution, lookup có thể xảy ra **khi có nhu cầu sau khi cache hết hạn**. Với upstream `resolve`, cơ chế giám sát cập nhật peer phụ thuộc thời hạn bản ghi và triển khai. Không nên coi `valid` là một scheduler chính xác từng giây.

### 5.4. Caching DNS không giống proxy_cache response

| Bộ nhớ đệm | Lưu cái gì? | Directive liên quan |
| --- | --- | --- |
| DNS resolver cache | Tên → địa chỉ A/AAAA và thông tin DNS theo cơ chế resolver | `resolver`, `valid` |
| HTTP proxy cache | Nội dung response HTTP, headers, status theo cache key/policy | `proxy_cache`, `proxy_cache_valid`, `proxy_cache_path` |
| Keepalive connection pool | Các kết nối TCP/TLS đã thiết lập để tái sử dụng | `keepalive` và cấu hình proxy/upstream |
| Cache của DNS recursive | Record DNS và TTL ở resolver ngoài Nginx | Cấu hình DNS server nội bộ; Nginx không điều khiển hoàn toàn |

Giảm `proxy_cache_valid` **không** làm địa chỉ upstream được phân giải lại nhanh hơn. Ngược lại, giảm `valid` của DNS không có nghĩa file HTML/JSON từ proxy cache sẽ tự thay đổi.

## 6. A, AAAA, IPv4, IPv6 và nhiều địa chỉ trong DNS

Một hostname có thể có nhiều record:

```text
api.service.test.  30 IN A     10.10.1.21
api.service.test.  30 IN A     10.10.1.34
api.service.test.  30 IN AAAA  2001:db8::21
```

Khi phân giải hostname, Nginx mặc định có thể tìm cả IPv4 và IPv6. Nếu Nginx không có route IPv6 hoặc backend chỉ lắng nghe IPv4, lookup AAAA và việc thử địa chỉ IPv6 có thể gây triệu chứng khó hiểu.

Có thể giới hạn ở IPv4:

```nginx
resolver 10.0.0.53 valid=15s ipv6=off;
```

Hoặc giới hạn ở IPv6 trong môi trường thực sự phù hợp và phiên bản hỗ trợ:

```nginx
resolver 10.0.0.53 valid=15s ipv4=off;
```

Các tham số `ipv4=off` và `ipv6=off` có lịch sử hỗ trợ theo phiên bản; với môi trường cũ, luôn kiểm tra `nginx -v`/`nginx -t`. Cấu hình IPv6-only không làm một mạng IPv4-only tự kết nối được backend qua IPv6.

### 6.1. Nhiều IP không bảo đảm phân phối đều

Tên `api.service.test` có hai A records không đồng nghĩa tất cả request sẽ chia đúng 50/50. Phân phối còn phụ thuộc:

- Cơ chế proxy chọn địa chỉ/peer.
- Kết nối upstream keepalive đã tồn tại.
- Trọng số và chính sách trong `upstream`.
- Các địa chỉ bị đánh dấu lỗi, thử lại và failover.
- Những bản ghi DNS thực sự được Nginx thấy trong cache tại từng thời điểm.
- Nhiều instance Nginx cập nhật DNS ở những mốc khác nhau.

Nếu cần cân bằng tải theo trọng số và theo tình trạng backend, cấu hình rõ ràng trong upstream và có cơ chế health/availability thích hợp, thay vì xem một tập A records là bộ quản lý backend đầy đủ.

### 6.2. DNS TTL không đồng nghĩa thời hạn sống kết nối

Giả sử IP A hết TTL và DNS trả IP B. Một HTTP keepalive connection đến A đã được thiết lập có thể chưa biến mất chỉ vì record DNS thay đổi. Những request mới có thể chịu tác động của chính sách giữ kết nối, cập nhật peer và trạng thái connection pool.

**Đừng diễn giải TTL như lệnh đóng toàn bộ socket đang mở.** Khi cần ngừng một backend để bảo trì, hãy dùng quy trình drain/health phù hợp và tính tới request/stream đang chạy, không chỉ đổi DNS.

## 7. Cấu hình trong Docker và Kubernetes

### 7.1. Docker user-defined network

Trong các container Docker trên user-defined bridge network, DNS nhúng thường xuất hiện tại `127.0.0.11`. Nếu Nginx **chạy trong chính container ấy** và DNS nhúng đang hoạt động, có thể dùng:

```nginx
resolver 127.0.0.11 valid=5s ipv6=off;
resolver_timeout 2s;

set $backend_host api;
location /api/ {
    proxy_pass http://$backend_host:9000;
}
```

Ở đây `api` phải là tên dịch vụ/alias có thể được DNS của Docker network phân giải và network policy cho phép kết nối. Không phải mọi image, network mode hoặc môi trường Docker đều có cùng DNS. Kiểm tra bên trong container Nginx thay vì giả định địa chỉ DNS từ cấu hình host.

### 7.2. Kubernetes Service DNS

Trong Kubernetes, Nginx có thể cần gọi một Service DNS như:

```text
catalog.default.svc.cluster.local
```

Đó là mẫu tên thường gặp, nhưng **cluster domain**, namespace và địa chỉ DNS server phụ thuộc cluster. Không có một địa chỉ CoreDNS cố định cho mọi Kubernetes deployment.

Ví dụ nếu môi trường xác nhận cluster DNS reachable là `10.96.0.10` và Nginx hỗ trợ upstream `resolve`:

```nginx
upstream catalog_pool {
    zone catalog_pool 64k;
    resolver 10.96.0.10 valid=10s ipv6=off;
    resolver_timeout 3s;

    server catalog.default.svc.cluster.local:8080 resolve;
}

server {
    listen 8080;
    location /catalog/ {
        proxy_pass http://catalog_pool;
        proxy_set_header Host catalog.default.svc.cluster.local;
    }
}
```

Hai mô hình DNS Kubernetes cần phân biệt:

- **Service ClusterIP thông thường:** DNS thường trả **một virtual IP ổn định** trong khi pods backend có thể thay đổi phía sau Service. Nginx không cần biết IP từng pod để load balance qua ClusterIP; runtime DNS có thể không mang lại lợi ích lớn nếu ClusterIP không thay đổi.
- **Headless Service:** DNS có thể trả **tập IP endpoint/pod**, thay đổi theo số lượng pods và trạng thái. Nếu Nginx cần trực tiếp quản lý peer/pod, cập nhật DNS động sẽ quan trọng hơn, nhưng còn phải xét readiness, termination và connection draining.

Đừng kỳ vọng DNS của một ClusterIP Service thường xuyên đổi theo từng pod mới, hoặc kỳ vọng một DNS cache ngắn giải quyết toàn bộ sự cố readiness/termination của Kubernetes.

### 7.3. Không dùng hostname tùy ý do client gửi làm backend

Ví dụ nguy hiểm:

```nginx
# KHÔNG dùng để proxy tới host do client chỉ định:
# proxy_pass http://$http_x_backend_host:9000;
```

Kẻ gọi có thể khai `X-Backend-Host` trỏ tới dịch vụ riêng như metadata service, database proxy hoặc nội bộ chưa được bảo vệ. DNS resolver hợp lệ **không biến đích đó thành an toàn**.

Cần đưa hostname qua allowlist do người vận hành kiểm soát, bảo vệ egress, kiểm tra IP private/link-local/loopback theo chính sách, phòng DNS rebinding và không gửi token/authorization tới đích không tin cậy.

## 8. Thí nghiệm tư duy: ba tình huống IP thay đổi

### Tình huống A — Tên tĩnh, reload mới thấy IP mới

```nginx
location / {
    proxy_pass http://api.service.test:9000;
}
```

Dù DNS `api.service.test` đổi sang IP mới và ở nơi khác đã hỏi DNS ra đúng địa chỉ, Nginx dạng literal có thể tiếp tục dùng IP đã phân giải lúc nạp cấu hình.

**Sửa theo nhu cầu:** nếu chấp nhận reload có kiểm soát, quản lý reload khi discovery đổi. Nếu cần cập nhật IP tự động, chuyển sang cơ chế runtime phù hợp như `upstream ... resolve` (phiên bản hỗ trợ) hoặc `proxy_pass` có biến.

### Tình huống B — Có valid ngắn, nhưng DNS trung gian vẫn trả IP cũ

```nginx
resolver 10.0.0.53 valid=5s;
```

Khi cache Nginx hết hạn, nó hỏi DNS `10.0.0.53`. Nếu resolver này còn cache địa chỉ cũ (theo TTL upstream của chính nó) hoặc dữ liệu authoritative chưa đồng bộ, Nginx có thể **nhận lại IP cũ** và tiếp tục giữ theo khoảng hợp lệ mới.

**Sửa theo nguyên nhân:** quan sát authoritative DNS, resolver trung gian, TTL thực được nhận, cập nhật zone/endpoint và mức độ đồng bộ. Không chỉ giảm `valid` xuống 1 giây rồi kỳ vọng giải quyết mọi tầng cache.

### Tình huống C — DNS đúng, nhưng TCP connect tới IP mới lỗi

DNS trả `10.10.1.34`, Nginx đã chuyển sang IP này, nhưng backend chưa mở `:9000`. Client có thể nhận 502/504 hoặc retry sang peer khác tùy cấu hình.

**Sửa theo nguyên nhân:** kiểm tra readiness, port, firewall/network policy, protocol HTTP/HTTPS, timeout kết nối, passive failure tracking, upstream peer health. DNS resolution không tự bảo đảm dịch vụ sẵn sàng.

## 9. NXDOMAIN, SERVFAIL, DNS timeout và cache âm

Không phải mọi DNS query đều trả địa chỉ A/AAAA:

| Kết quả DNS / tình trạng | Ý nghĩa | Triệu chứng tại Nginx có thể gặp |
| --- | --- | --- |
| A/AAAA hợp lệ | Có địa chỉ để thử kết nối | Nếu peer/network tốt, request có thể thành công |
| NXDOMAIN | Tên được hỏi không tồn tại theo DNS server | Không có IP cho lookup mới; error log liên quan phân giải |
| NOERROR nhưng không có A/AAAA phù hợp | Tên tồn tại nhưng không có địa chỉ đúng loại được hỏi | Không chọn được IP theo nhu cầu hiện tại |
| SERVFAIL | DNS server không trả lời thành công do lỗi xử lý/phụ thuộc | Lỗi resolution tạm thời, có thể cần kiểm tra DNS infrastructure |
| DNS timeout | Resolver không nhận được câu trả lời kịp hạn | Request lookup có thể bị thất bại theo `resolver_timeout` |
| DNS trả IP đã lỗi | DNS hoạt động nhưng dữ liệu service discovery không khớp khả dụng | Kết nối upstream fail, không đơn thuần là lỗi resolver |

Với negative caching như NXDOMAIN, hành vi lưu cache cụ thể có thể phụ thuộc phiên bản/cơ chế Nginx và các DNS server trung gian. **Không tự suy rằng mọi NXDOMAIN đều được Nginx cache chính xác theo `valid` như một A record hợp lệ.** Cần thử tình huống thiếu service rồi xuất hiện lại trên đúng phiên bản đang chạy.

### 9.1. Service chưa tồn tại lúc startup

Khi bạn triển khai đồng thời Nginx và một backend mới:

- Với hostname literal tĩnh, Nginx có thể **không nạp được cấu hình** nếu tên chưa phân giải khi startup.
- Với runtime resolution, Nginx có thể nạp cấu hình nhưng một số request đầu có thể lỗi cho đến khi service có bản ghi hợp lệ.
- Với upstream `resolve`, điều kiện cụ thể phụ thuộc phiên bản, DNS resolver và trạng thái peer; cần xác minh trước khi áp dụng trên môi trường có tên service xuất hiện muộn.

Do đó, startup order, readiness và discovery là ba vấn đề khác nhau. Đừng giải quyết chúng bằng cách tăng `resolver_timeout` thật lớn để “đợi service lên” nếu thực chất bản ghi không tồn tại.

### 9.2. DNS bị lỗi một phần

Có thể có nhiều DNS server cấu hình, một server trả IP A còn server khác trả IP B hoặc TTL khác. Triệu chứng sẽ phụ thuộc máy trả lời thực tế, thời điểm cache và chính sách chọn DNS. Nên đảm bảo DNS servers **cùng phục vụ dữ liệu nhất quán** và đo truy vấn trực tiếp tới từng server, thay vì chỉ thử một lệnh lookup qua hệ điều hành.

## 10. Lab tự chứa: mô phỏng DNS TTL thay đổi và upstream resolve

Bài lab này mô phỏng **hai HTTP backend** trên hai địa chỉ loopback khác nhau, một DNS server UDP tối giản và một Nginx đang theo dõi hostname. DNS server trong lab **đổi A record sau mỗi khoảng 20 giây** và trả TTL 5 giây. Nginx có thể cập nhật lựa chọn peer sau khi cache hết hạn và lấy được câu trả lời mới.

**Phạm vi và điều kiện:**

- Ví dụ dành cho Linux lab (loopback `127.0.0.0/8` hoạt động với các địa chỉ `127.0.0.2` và `127.0.0.3`); trên các OS/môi trường container khác cần kiểm tra lại routing/bind.
- Node.js có sẵn để chạy một chương trình demo duy nhất, không cần package ngoài.
- Nginx **OSS từ 1.27.3** hoặc bản thương mại hỗ trợ `server ... resolve` trong HTTP upstream.
- Các cổng `15353/UDP`, `19080/TCP` và `18080/TCP` còn trống. Chỉ bind loopback, **không đưa DNS stub này ra Internet hoặc production**.
- Đặt cấu hình Nginx lab trong context `http`, không sao chép vào một file site đã có các directive trùng tên/cổng.

### 10.1. Node.js: tạo hai backend và DNS stub đổi địa chỉ

Trong thư mục lab riêng của người học, tạo file `dns-lab.js` từ đoạn sau. Đây là **DNS stub tối giản cho đúng tên A record demo**, không hỗ trợ đầy đủ DNS, bảo mật, recursion, EDNS hoặc DNSSEC:

```javascript
const dgram = require('node:dgram');
const http = require('node:http');

function startBackend(ip, label) {
  http.createServer((req, res) => {
    res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('backend=' + label + '\nlocal=' + ip +
            '\npath=' + req.url + '\n');
  }).listen(19080, ip, () => {
    console.log('HTTP ' + label + ': http://' + ip + ':19080');
  });
}

startBackend('127.0.0.2', 'A');
startBackend('127.0.0.3', 'B');

const dns = dgram.createSocket('udp4');
const domain = 'demo.svc.test';

dns.on('message', (packet, peer) => {
  if (packet.length < 17) return;

  // Đọc đúng một DNS question, không giải đầy đủ DNS wire format.
  let pos = 12;
  const labels = [];
  while (pos < packet.length && packet[pos] !== 0) {
    const len = packet[pos++];
    if (len > 63 || pos + len > packet.length) return;
    labels.push(packet.subarray(pos, pos + len).toString('ascii'));
    pos += len;
  }
  if (pos + 5 > packet.length) return;

  pos += 1; // Bỏ byte kết thúc QNAME.
  const type = packet.readUInt16BE(pos);
  const qclass = packet.readUInt16BE(pos + 2);
  const question = packet.subarray(12, pos + 4);
  const matches = labels.join('.').toLowerCase() === domain &&
                  type === 1 && qclass === 1;

  const header = Buffer.alloc(12);
  packet.copy(header, 0, 0, 2);           // DNS transaction ID.
  header.writeUInt16BE(matches ? 0x8180 : 0x8183, 2);
  header.writeUInt16BE(1, 4);             // QDCOUNT.
  header.writeUInt16BE(matches ? 1 : 0, 6); // ANCOUNT.

  let answer = Buffer.alloc(0);
  if (matches) {
    answer = Buffer.alloc(16);
    answer.writeUInt16BE(0xc00c, 0); // Pointer về QNAME.
    answer.writeUInt16BE(1, 2);      // TYPE A.
    answer.writeUInt16BE(1, 4);      // CLASS IN.
    answer.writeUInt32BE(5, 6);      // TTL 5 giây.
    answer.writeUInt16BE(4, 10);     // RDLENGTH.
    answer[12] = 127;
    answer[13] = 0;
    answer[14] = 0;
    answer[15] = Math.floor(Date.now() / 20000) % 2 ? 3 : 2;
  }

  const response = Buffer.concat([header, question, answer]);
  dns.send(response, peer.port, peer.address);
});

dns.bind(15353, '127.0.0.1', () => {
  console.log('DNS stub: 127.0.0.1:15353, A demo.svc.test TTL=5s');
});
```

Chạy:

```bash
node dns-lab.js
```

DNS stub chọn `127.0.0.2` hoặc `127.0.0.3` theo cửa sổ 20 giây dựa trên đồng hồ hiện tại. **Đây không phải DNS server chuẩn dùng trong thực tế**: nó cố ý chỉ nhận một DNS question thông thường, không xử lý mọi request/option và không có bảo vệ chống DNS abuse. Dùng đúng trong lab chỉ trên loopback.

### 10.2. Kiểm tra DNS stub trực tiếp

Ở terminal khác trên cùng máy:

```bash
dig @127.0.0.1 -p 15353 demo.svc.test A +noall +answer
```

Kết quả minh họa:

```text
demo.svc.test.   5   IN   A   127.0.0.2
```

Sau khoảng 20 giây, cùng câu hỏi có thể cho `127.0.0.3`. Vì đồng hồ đổi theo khung tuyệt đối, đừng đoán đúng giây chuyển dựa trên thời điểm bắt đầu chạy chương trình; quan sát trực tiếp.

Nếu `dig` không có sẵn, có thể dùng một DNS client kiểm tra tương đương. Lưu ý `getent hosts demo.svc.test` không tự biết stub đang nghe ở **port 15353**; đây không phải DNS server mặc định của hệ điều hành.

### 10.3. Cấu hình Nginx tự cập nhật upstream

Ví dụ HTTP Nginx 1.27.3+:

```nginx
upstream dynamic_dns_lab {
    zone dynamic_dns_lab 64k;

    resolver 127.0.0.1:15353 valid=5s ipv6=off;
    resolver_timeout 2s;

    server demo.svc.test:19080 resolve;
}

log_format dns_lab
    'status=$status request="$request" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time';

server {
    listen 127.0.0.1:18080;
    server_name dns-lab.example;

    access_log /var/log/nginx/dns-lab.log dns_lab;

    location / {
        proxy_pass http://dynamic_dns_lab;
        proxy_set_header Host demo.svc.test;
        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;
    }
}
```

Tại đây, Nginx được cấu hình theo dõi `demo.svc.test` ở DNS stub, giữ A record theo `valid=5s` và có khả năng cập nhật peer mà không reload khi DNS thay đổi. **Không** khai `server 127.0.0.2:19080;` nếu mục đích là thử DNS; một IP literal sẽ bỏ qua hoàn toàn bước phân giải.

Sau khi đảm bảo instance đúng và file hợp lệ:

```bash
sudo nginx -t
sudo nginx -s reload
```

Nếu `nginx -t` báo directive `resolve` hoặc `resolver` sai context, kiểm tra **phiên bản/bản build** trước khi sửa bằng cách đặt tên tĩnh và kết luận DNS dynamic không hoạt động.

### 10.4. Quan sát backend trong 60 giây

```bash
# Linux shell; gửi request đều đặn trong một phút.
for i in $(seq 1 30); do
  date '+%H:%M:%S'
  curl -sS -H 'Host: dns-lab.example' \
    http://127.0.0.1:18080/
  sleep 2
done
```

Body dự kiến có dạng:

```text
backend=A
local=127.0.0.2
path=/
```

và ở giai đoạn khác:

```text
backend=B
local=127.0.0.3
path=/
```

Các điểm cần quan sát:

1. Trong một khoảng ngắn, nhiều request có thể liên tục đến cùng backend do DNS cache còn hợp lệ.
2. Khi A record đổi và Nginx có dữ liệu DNS mới, upstream có thể chuyển sang IP còn lại **không cần reload**.
3. **Không hứa backend phải đổi đúng mỗi 20 giây**: cache `valid=5s`, lịch query và thời gian request tạo độ lệch.
4. Nếu một backend không nhận request, kiểm tra cả DNS stub, port listener, địa chỉ loopback, error log và upstream log.
5. Nếu DNS trả IP mới nhưng Nginx không đổi, kiểm tra phiên bản, `zone`, `server ... resolve` và resolver đang được dùng.

### 10.5. Thử TTL dài hơn rồi so sánh

Trong cấu hình lab, đổi:

```nginx
resolver 127.0.0.1:15353 valid=30s ipv6=off;
```

Sau khi `nginx -t` và reload, so sánh khi DNS stub vẫn đổi A record mỗi khoảng 20 giây. Nginx có thể giữ IP cũ xuyên qua một hoặc nhiều lần thay đổi của DNS server vì cache valid lâu hơn.

Sau đó thử:

```nginx
resolver 127.0.0.1:15353 valid=2s ipv6=off;
```

Quan sát sự thay đổi có thể nhanh hơn nhưng DNS query phát sinh nhiều hơn. Kết quả đo được tùy traffic và lịch đổi record; **đừng biến lab thành tuyên bố rằng giá trị 2s luôn tốt hơn 30s**.

### 10.6. Phân biệt DNS lookup timeout với TCP backend failure

- Dừng DNS stub sau khi record cache hết hạn: request cần phân giải mới có thể lỗi theo `resolver_timeout`. Kiểm tra error log.
- Chạy lại DNS stub nhưng dừng HTTP backend ở IP hiện được DNS trả: DNS có thể thành công, TCP connect có thể thất bại và được báo bởi proxy/connect handling.
- Tăng `resolver_timeout` mà backend TCP vẫn không mở: không giải quyết được.
- Giảm `proxy_connect_timeout` mà DNS server không đáp ứng: không tự làm DNS nhanh hơn.

Không cần thực hiện phá mạng trên production để thấy sự khác biệt; lab loopback đủ để minh họa hai loại lỗi.

## 11. Khi chưa thể dùng upstream resolve: proxy_pass với biến

Đối với bản Nginx không hỗ trợ HTTP upstream `server ... resolve` trong gói đang dùng, hoặc ứng dụng cần chọn hostname qua mapping cố định, `proxy_pass` với biến là lựa chọn thường gặp:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    resolver 10.0.0.53 valid=10s ipv6=off;
    resolver_timeout 3s;

    set $catalog_host catalog.service.test;

    location /catalog/ {
        proxy_pass http://$catalog_host:9000;
        proxy_set_header Host $catalog_host;
    }
}
```

Khác biệt cần nhớ:

- `proxy_pass` có biến được đánh giá tại runtime, nên có thể cần resolver Nginx; không chỉ phụ thuộc hệ thống DNS lúc nạp config.
- **URI có thể được giữ nguyên** nếu không thêm thành phần URI sau hostname; nếu thêm path vào `proxy_pass` chứa biến thì ý nghĩa thay URI khác với mapping prefix literal. Phải thử `/catalog/products?id=7` tới backend.
- `proxy_redirect default;` không tương thích với `proxy_pass` có biến; dùng rule explicit khi backend trả Location nội bộ cần sửa.
- Nếu hostname trùng tên một upstream group, Nginx có thể dùng group thay vì DNS resolver như bạn kỳ vọng.
- Cấu hình này không tự cho phép runtime quản lý một danh sách peer cùng metadata/trọng số/health như một upstream group có `zone` và `resolve`.

### 11.1. Một lỗi phổ biến: chỉ thêm resolver vào tên tĩnh

```nginx
server {
    listen 8080;

    resolver 10.0.0.53 valid=5s;

    location / {
        proxy_pass http://catalog.service.test:9000;
    }
}
```

Nhiều người nghĩ rằng Nginx sẽ tự truy vấn DNS sau năm giây. Nhưng `proxy_pass` ở đây là **literal hostname**, không phải runtime variable và không dùng upstream server `resolve`. Việc đặt `resolver` bên cạnh **không bảo đảm** nó được dùng để cập nhật hostname này.

Cần thay đổi **cơ chế resolution** nếu muốn cập nhật động, không chỉ thay TTL cache.

### 11.2. Không đổi thành biến client không kiểm soát

Đoạn nguy hiểm:

```nginx
# KHÔNG làm: client quyết định địa chỉ upstream qua query.
# set $target $arg_backend;
# proxy_pass http://$target;
```

Nó có thể biến Nginx thành proxy truy cập mạng nội bộ trái phép. Ngay cả whitelist hostname cũng cần kiểm soát DNS rebinding, private address và kết nối egress theo yêu cầu bảo mật.

Nếu chỉ cần một nhóm backend của dịch vụ nội bộ, ưu tiên cấu hình hostname do operator kiểm soát và updater/dynamic upstream thay vì client tự tạo đích.

## 12. HTTPS upstream: DNS đúng chưa đủ để tin backend

Khi Nginx kết nối đến upstream HTTPS, không nên coi DNS resolution là một thay thế cho xác thực TLS.

Ví dụ về mặt nguyên tắc:

```nginx
server {
    listen 8080;

    resolver 10.0.0.53 valid=10s;

    set $backend_host secure-api.service.test;

    location / {
        proxy_pass https://$backend_host:9443;

        proxy_ssl_server_name on;
        proxy_ssl_name $backend_host;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        proxy_ssl_verify_depth 2;
    }
}
```

Trong ví dụ:

- `resolver` giúp lấy địa chỉ đích ở runtime khi hostname dynamic.
- `proxy_ssl_server_name on;` bật việc gửi SNI tới upstream TLS.
- `proxy_ssl_name $backend_host;` đặt tên dùng trong TLS SNI/xác minh chứng chỉ theo cơ chế module.
- `proxy_ssl_verify on;` và CA đáng tin giúp tránh gửi dữ liệu tới endpoint giả có chứng chỉ không hợp lệ.

Đường dẫn CA, hostname và cổng là ví dụ; cần cấu hình theo PKI của môi trường. Việc chỉ chỉnh `resolver valid` **không** ngăn DNS poisoning; trong hạ tầng nhạy cảm phải kiểm soát DNS server, CA, policy egress và tính nhất quán giữa host DNS với TLS identity.

## 13. Troubleshooting: các lỗi DNS thường bị nhầm với lỗi backend

| Triệu chứng | Nguyên nhân có thể | Cách xác minh / xử lý |
| --- | --- | --- |
| `nginx -t` báo host not found in upstream | Hostname tĩnh không phân giải được lúc nạp cấu hình | Kiểm tra DNS dùng khi startup, tên/namespace và sự tồn tại record |
| Nginx vẫn gọi IP cũ dù DNS đã thay | Hostname literal/upstream tĩnh, hoặc runtime cache còn hợp lệ | Xác định literal vs variable vs `resolve`; xem TTL/`valid` |
| `nginx -t` báo `no resolver defined to resolve` trong runtime hoặc error log | `proxy_pass` có biến dùng hostname nhưng không có resolver phù hợp | Khai `resolver` trong đúng context, DNS reachable |
| DNS lookup rất lâu rồi request lỗi | DNS không đáp ứng hoặc mạng tới DNS bị chặn | Kiểm tra `resolver_timeout`, DNS queries, firewall |
| Đặt `resolver_timeout 2s` nhưng TCP connect vẫn chờ lâu | DNS đã thành công, lỗi ở giai đoạn kết nối | Kiểm tra `proxy_connect_timeout`/network/backend port |
| `valid=5s` nhưng tên tĩnh không cập nhật | `valid` không bật runtime resolution cho static hostname | Dùng `server ... resolve` hoặc variable `proxy_pass` theo hỗ trợ |
| `valid=1s` làm DNS QPS tăng rõ | Cache hết hạn thường xuyên khi nhiều request | Chọn TTL/valid theo mục tiêu, capacity DNS |
| DNS A thay nhưng nhiều kết nối vẫn tới IP cũ | Keepalive/stream đang chạy, TTL không hủy socket | Quản lý drain và connection lifecycle |
| DNS trả cả IPv6, backend IPv6 không reachable | Không có route IPv6/port listen phù hợp | Kiểm tra AAAA, route, policy; cân nhắc `ipv6=off` nếu đúng nhu cầu |
| Docker Nginx không phân giải tên `api` | Sai network/alias hoặc không có Docker DNS ở namespace hiện tại | Kiểm tra network thật và DNS trong container |
| Kubernetes Service đổi pods nhưng DNS ClusterIP không đổi | Service type thường dùng virtual IP ổn định | Kiểm tra EndpointSlices/Service readiness; không đổ lỗi DNS TTL |
| Headless Service đổi endpoints nhưng upstream không cập nhật | Thiếu `resolve`/`zone` hoặc DNS cache lâu | Kiểm tra Nginx version, DNS TTL, config hiệu lực |
| `server ... resolve` bị báo invalid parameter | Build/phiên bản không hỗ trợ | Kiểm tra `nginx -v`/`nginx -V`; từ OSS 1.27.3 hỗ trợ |
| `resolver` khai trong upstream báo unknown directive/context | Nginx cũ chưa hỗ trợ vị trí đó | Đối chiếu phiên bản; dùng context được hỗ trợ |
| Nginx chọn IP mới nhưng HTTP 502/503 | Backend ở IP mới chưa sẵn sàng hoặc trả lỗi | Log `$upstream_addr`, kết nối, readiness, port |
| DNS server A và B trả địa chỉ khác nhau | Zone/cache trung gian không đồng bộ | `dig` trực tiếp từng resolver, đối chiếu TTL |
| HTTPS upstream báo certificate error | DNS hợp lệ nhưng SNI/CA/certificate khác | Kiểm tra `proxy_ssl_*` và PKI |
| `getent hosts` đúng nhưng Nginx runtime fail | OS resolver khác DNS được cấu hình trong Nginx | Thử query trực tiếp tới `resolver` của Nginx |

### 13.1. Nên kiểm tra theo từng lớp

1. **Tên chính xác:** hostname, suffix, namespace và port đúng chưa?
2. **Cơ chế resolve:** static startup, variable proxy_pass hay upstream `resolve`?
3. **Nơi Nginx chạy:** host, container, pod; DNS server ở network namespace đó là ai?
4. **DNS response:** A/AAAA, TTL, trạng thái NXDOMAIN/SERVFAIL, thời gian đáp ứng và độ nhất quán?
5. **Nginx cache:** có `valid` không, còn giữ IP cũ không, có đang sử dụng runtime resolver không?
6. **Peer/connectivity:** IP đã phân giải có listen port, route/firewall, TLS đúng không?
7. **Ứng dụng:** backend đã phục vụ đúng URI/Host, trả status gì; có bị retry/health policy ảnh hưởng không?

Trình tự này giúp tránh sửa `resolver_timeout` khi lỗi thật lại nằm ở backend port, hoặc reload Nginx mãi khi DNS server đang trả NXDOMAIN.

## 14. Quan sát bằng lệnh và access/error log

### 14.1. Kiểm tra bản build và cấu hình

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

- `nginx -v` cho biết version cơ bản; `nginx -V` bổ sung các build options.
- `nginx -t` phát hiện lỗi cú pháp và một số trường hợp không thể nạp cấu hình.
- `nginx -T` in cấu hình hiệu lực và các file include, giúp xác nhận `resolver`, `resolver_timeout`, `zone`, `server ... resolve`, `proxy_pass` và các timeout khác nằm ở đâu.

Đừng tự suy rằng một worker mới đã chạy trên bản cấu hình vừa sửa; chỉ reload đúng instance khi kiểm tra hợp lệ và quy trình quản lý hệ thống cho phép.

### 14.2. Hỏi DNS server trực tiếp

```bash
# Ví dụ DNS của môi trường; thay bằng IP/port thực tế.
dig @10.0.0.53 api.service.test A +noall +answer
dig @10.0.0.53 api.service.test AAAA +noall +answer

# Nếu DNS lab chạy cổng khác 53:
dig @127.0.0.1 -p 15353 demo.svc.test A +noall +answer

# OS resolver (có thể khác Nginx runtime resolver):
getent hosts api.service.test
```

Ghi lại tên truy vấn, DNS server đã hỏi, IP nhận được, TTL và thời điểm. Lệnh `dig` đơn lẻ không cho biết **Nginx có thực sự hỏi DNS hay đang dùng cache**; cần quan sát cả cấu hình và proxy request.

### 14.3. Log upstream thực sự được chọn

Trong `http` có thể cấu hình:

```nginx
log_format dns_route
    'time="$time_iso8601" req="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'upstream_connect="$upstream_connect_time" '
    'upstream_response="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/dns-route.log dns_route;
```

| Trường log | Câu hỏi hỗ trợ |
| --- | --- |
| `$upstream_addr` | IP:port nào thực sự được kết nối hoặc thử? Có nhiều peer vì retry không? |
| `$upstream_status` | HTTP status từng attempt upstream là gì? |
| `$upstream_connect_time` | Có bất thường khi kết nối IP được chọn không? |
| `$upstream_response_time` | Backend có phản hồi chậm sau khi DNS thành công không? |
| `$request_time` | Client phải chờ tổng cộng bao lâu tại Nginx? |
| `$status` | Response cuối là gì? Đừng dựa duy nhất vào status để kết luận DNS lỗi |

Biến `$upstream_addr` giúp phân biệt “Nginx dùng IP cũ” với “Nginx dùng IP mới nhưng backend chưa sẵn sàng”. Nhiều giá trị có thể xuất hiện nếu request được thử qua nhiều upstream peers; khi đó phải đối chiếu `$upstream_status`.

### 14.4. Error log có thông tin DNS mà access log không có

Ví dụ các nhóm thông điệp cần tìm:

```text
host not found in upstream
no resolver defined to resolve ...
... could not be resolved ...
... timed out ...
connect() failed ... while connecting to upstream
```

Đây là **mẫu loại lỗi minh họa**, không phải cam kết từng thông điệp đúng nguyên văn trên mọi phiên bản. Error log ở mức phù hợp cho phép phân biệt không phân giải được tên, hết thời gian DNS, không có cấu hình resolver và lỗi kết nối TCP sau khi có IP.

Không bật mức `debug` đại trà trên production lâu dài vì chi phí và dữ liệu nhạy cảm. Chỉ dùng tăng log tạm thời trên môi trường/test scope được phép.

## 15. Chọn TTL và timeout theo mục tiêu vận hành

Một hệ thống backend động có thể cần khả năng chuyển IP tương đối nhanh, nhưng việc hỏi DNS quá thường xuyên cũng tạo tải.

| Mục tiêu | Hướng cấu hình cần đánh giá | Trade-off |
| --- | --- | --- |
| DNS record hiếm đổi, backend ổn định | Tôn trọng TTL mặc định, hoặc dùng cấu hình static + reload có quản lý | Đơn giản; không cập nhật động nếu static |
| Container/pod đổi IP thường xuyên | Runtime resolve hoặc `server ... resolve`, TTL/`valid` phù hợp | Thêm phụ thuộc vào DNS availability |
| Muốn phát hiện thay đổi trong vài giây | `valid` tương đối ngắn, kiểm thử resolver đáp ứng | DNS QPS tăng; không bảo đảm chuyển chính xác tức thì |
| DNS server lúc cao điểm có độ trễ | `resolver_timeout` theo SLO và latency DNS thực | Quá ngắn gây false failure; quá dài tăng tail latency |
| Có IPv6 DNS record nhưng upstream không reachable qua IPv6 | Kiểm tra route; có thể `ipv6=off` nếu phù hợp | Không tận dụng IPv6 |
| Backend HTTPS chứa dữ liệu nhạy cảm | DNS trusted + xác minh chứng chỉ/SNI, egress policy | Thêm quản lý PKI/CA |
| Cần tránh lỗi khi pod restart | Readiness, drain, retries có giới hạn, connection lifecycle | DNS TTL riêng lẻ không xử lý đủ |

### 15.1. Vì sao valid 1s không chắc tốt hơn valid 30s?

Khi nhiều request mỗi giây dùng cùng hostname, cache ngắn làm hệ thống phụ thuộc DNS thường xuyên hơn. Nếu resolver bị lỗi trong thời gian ngắn, nhiều lookup mới có thể thất bại. Ngược lại, cache dài có thể tiếp tục dùng một IP backend đã ngừng.

Một hướng cân bằng là:

1. Biết **TTL thực của service discovery**.
2. Đo thời gian backend thay IP và thời gian sẵn sàng/thu hồi endpoint.
3. Đo tỷ lệ DNS errors/latency trong workload thật.
4. Chọn `valid` để giảm chênh lệch giữa tính mới và độ ổn định.
5. Có cơ chế retry/failover trong giới hạn hợp lý, không dựa duy nhất vào TTL.

Không nên đặt `valid` thấp theo bản năng nếu không có chứng cứ workload cần cập nhật nhanh như vậy.

### 15.2. Tính khả dụng không chỉ là DNS

Khi pod A bị thay bởi B:

- DNS có thể đã trỏ sang B.
- B có thể chưa hoàn thành readiness.
- Nginx có thể vẫn có kết nối mở đến A.
- Client có thể đang có SSE/WebSocket dài không thể chuyển kết nối giữa chừng.
- Retry có thể cứu GET nhưng gây side effect nếu phát lại POST.

Do đó phải phối hợp DNS với upstream health, timeout, connection draining, retry policy, session state và cơ chế phục hồi ứng dụng.

## 16. Bài tập vận dụng có đáp án

**Câu 1.** Trong `location / { proxy_pass http://api.service.test:9000; }`, thêm `resolver 10.0.0.53 valid=5s;` có chắc khiến IP của backend được cập nhật sau năm giây không?

**Đáp án:** Không. Hostname trong `proxy_pass` literal thường được phân giải khi nạp cấu hình. Cần cơ chế runtime như variable `proxy_pass` hoặc upstream `server ... resolve` phù hợp nếu muốn cập nhật DNS tự động.

**Câu 2.** `resolver_timeout 2s;` có làm TCP connect đến IP backend phải hoàn tất trong hai giây không?

**Đáp án:** Không. Nó giới hạn DNS name resolution. Để kiểm soát connect upstream, dùng `proxy_connect_timeout`, kết hợp deadline tổng thể.

**Câu 3.** DNS trả TTL 60 giây, Nginx có `resolver ... valid=10s;`. Địa chỉ có bắt buộc giữ đủ 60 giây không?

**Đáp án:** Không. `valid` có thể ghi đè thời hạn cache của Nginx thành khoảng 10 giây cho câu trả lời thích hợp, dẫn đến lookup mới sớm hơn TTL gốc.

**Câu 4.** DNS trả TTL 5 giây nhưng Nginx đặt `valid=30s`. Backend đổi IP ở giây thứ 10; request giây thứ 20 có chắc dùng IP mới không?

**Đáp án:** Không. Cache Nginx có thể còn giữ IP cũ tới hết khoảng valid, và DNS trung gian cũng có cache riêng. Cần thử thực tế.

**Câu 5.** Vì sao `getent hosts api.service.test` thành công nhưng `proxy_pass http://$backend_host:9000;` vẫn báo lỗi DNS?

**Đáp án:** `getent` dùng name-service OS, còn Nginx runtime resolver dùng DNS được cấu hình trong `resolver`. Có thể thiếu resolver, sai IP/cổng DNS hoặc DNS server không reachable từ container/Nginx.

**Câu 6.** Upstream có `server api.service.test:9000 resolve;` nhưng thiếu `zone`. Điều cần kiểm tra?

**Đáp án:** Dynamic resolve của HTTP upstream yêu cầu upstream group trong shared memory zone. Cần thêm `zone <name> <size>;` và resolver đúng nơi, đồng thời kiểm tra phiên bản hỗ trợ.

**Câu 7.** Nginx OSS 1.26 không chấp nhận `resolve` trong HTTP `upstream` giống ví dụ. Có phải cú pháp YAML của worker bị lỗi không?

**Đáp án:** Không liên quan YAML. Theo tài liệu, tham số `resolve` của HTTP upstream chỉ có trong OSS từ 1.27.3; các bản OSS cũ hơn có thể cần cách runtime proxy_pass có biến, reload có quản lý, hoặc sản phẩm tính năng tương ứng.

**Câu 8.** Một Service Kubernetes ClusterIP không đổi DNS khi pod mới được tạo. Điều đó có chứng minh Nginx cache DNS quá lâu không?

**Đáp án:** Không. DNS của Service thường trỏ tới virtual ClusterIP ổn định; pod endpoints có thể đổi phía sau Service. Cần kiểm tra Service, EndpointSlice và readiness.

**Câu 9.** `resolver ... ipv6=off;` có ngăn Nginx dùng mọi địa chỉ IPv6 từng thấy trong hệ thống không?

**Đáp án:** Không. Nó điều khiển lookup IPv6 ở resolver tương ứng, không phải lệnh cấm IPv6 toàn hệ thống hoặc mọi kết nối IP literal khác.

**Câu 10.** DNS đã đổi A record nhưng một WebSocket cũ vẫn nói chuyện với backend A. Có phải `valid` không hoạt động?

**Đáp án:** Chưa chắc. DNS TTL không tự chuyển một TCP/WebSocket connection đang sống sang backend khác. Cần quản lý drain và reconnect.

**Câu 11.** Một backend HTTPS có DNS hợp lệ nhưng chứng chỉ không khớp hostname. Chỉ sửa `resolver` có đủ không?

**Đáp án:** Không. Cần xác minh SNI, CA và hostname certificate bằng `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify` cùng PKI hợp lệ.

**Câu 12.** Nginx runtime lookup `api.service.test` bị NXDOMAIN. Thêm `proxy_next_upstream_tries 3;` có tự tạo địa chỉ backend để thử không?

**Đáp án:** Không. Retry upstream không thay DNS record bị thiếu. Trước tiên phải có địa chỉ/peer khả dụng; xử lý name resolution và service discovery đúng nguồn.

**Câu 13.** Đặt `valid=1s` có luôn tăng tính khả dụng khi DNS server chập chờn không?

**Đáp án:** Không. Nó có thể làm Nginx phải hỏi DNS thường xuyên, tăng khả năng bị tác động bởi DNS outage. Cần đo tải và độ trễ DNS, chọn valid hợp lý.

**Câu 14.** Một request vào IP backend mới nhưng trả 503. Nên điều chỉnh `resolver_timeout` hay kiểm tra gì?

**Đáp án:** Phân giải tên đã thành công. Cần kiểm tra app readiness/health, port, resource, upstream policy và nguyên nhân 503; DNS timeout không giải quyết logic backend.

## 17. Checklist khi triển khai Nginx với DNS upstream động

1. **Xác định version/bản build:** tính năng `server ... resolve` ở HTTP upstream có được hỗ trợ không; context nào chấp nhận `resolver`/`resolver_timeout`?
2. **Chọn cơ chế resolution:** hostname tĩnh lúc startup, variable `proxy_pass` runtime hay `upstream server ... resolve`. Không cố sửa static DNS bằng `valid`.
3. **Định danh DNS server chính xác:** IP/cổng thực, route từ namespace/container Nginx, kết quả nhất quán và trust boundary.
4. **Kiểm tra bản ghi và TTL:** A/AAAA, loại record, NXDOMAIN/SERVFAIL, khả năng query đúng DNS server.
5. **Chọn valid có lý do:** tránh cả stale IP quá lâu và DNS queries quá dày.
6. **Đặt resolver_timeout theo SLO:** phân biệt DNS lookup time với TCP connect và HTTP response time.
7. **Cấu hình upstream động đủ điều kiện:** `zone` + `server ... resolve` + resolver trong context hợp lệ, nếu dùng hình thức này.
8. **Kiểm tra load balancing/failover:** nhiều IP, peer down, health/readiness, retry và keepalive connection.
9. **Bảo vệ hostname và TLS:** không nhận upstream host tùy ý từ client; whitelist, network egress, xác minh certificate/SNI.
10. **Thử service đổi IP:** quan sát `$upstream_addr` trước/sau thay DNS, không chỉ kết quả `dig`.
11. **Thử lỗi thật:** DNS timeout, NXDOMAIN, IP không listen, TLS sai và DNS servers không đồng bộ.
12. **Quan sát khi thay đổi:** Nginx error log, upstream status, kết nối lỗi, response latency, DNS QPS và cache behavior.
13. **Tôn trọng kết nối đang chạy:** DNS đổi không làm WebSocket/SSE/upload đang hoạt động tự chuyển node.
14. **Nạp cấu hình an toàn:** chạy `nginx -t` trước reload, xác nhận đúng instance qua `nginx -T`, ghi nhận rollback khi cần.

**Kết luận:** `resolver` chọn **DNS server và cách lưu kết quả phân giải**, `valid` điều chỉnh **thời hạn cache của câu trả lời DNS**, còn `resolver_timeout` giới hạn **thời gian chờ name resolution**. Nhưng cả ba chỉ phát huy tác dụng cập nhật IP khi Nginx thực sự sử dụng **cơ chế DNS lookup tại runtime**, chẳng hạn `proxy_pass` có biến hoặc upstream `server ... resolve` trên phiên bản phù hợp. Muốn hạ tầng reverse proxy ổn định khi IP backend đổi, phải kết hợp **DNS đúng, trust boundary đúng, DNS cache hợp lý, health/readiness, retries và quan sát upstream thực sự**.

## Tài liệu tham khảo chính thức

- [Nginx — ngx_http_core_module: resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver)
- [Nginx — ngx_http_core_module: resolver_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver_timeout)
- [Nginx — ngx_http_upstream_module: server và resolve](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server)
- [Nginx — ngx_http_upstream_module: resolver trong upstream](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#resolver)
- [Nginx — ngx_http_upstream_module: resolver_timeout trong upstream](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#resolver_timeout)
- [Nginx — ngx_http_proxy_module: proxy_pass và biến](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx — ngx_http_proxy_module: proxy_connect_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_connect_timeout)
- [Nginx — ngx_http_proxy_module: proxy_ssl_verify](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify)
- [Nginx — ngx_http_upstream_module: zone](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#zone)
- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html)
