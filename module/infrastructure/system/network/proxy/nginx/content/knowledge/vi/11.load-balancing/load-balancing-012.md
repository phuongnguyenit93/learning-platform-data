# Nhận diện tính năng cân bằng tải thuộc bản Open Source, Plus hoặc mô-đun ngoài

## 1. Vì sao cùng một cấu hình Nginx có nơi chạy được, nơi khác báo lỗi?

Giả sử một kỹ sư thấy ví dụ cân bằng tải:

```nginx
upstream api_backend {
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`least_conn` sử dụng được trong **NGINX Open Source (OSS)** hiện đại. Nhưng nếu thêm `health_check`, `queue`, `slow_start` hay `sticky` trên một bản Nginx cũ, trình kiểm tra có thể trả `unknown directive` hoặc `invalid parameter`. Để biết nguyên nhân, phải xét **ba trục độc lập**:

1. **Dòng sản phẩm:** NGINX Open Source hay **F5 NGINX Plus**, bản có các tính năng/dịch vụ thương mại.
2. **Phiên bản của binary:** có chức năng từng chỉ có trong Plus nhưng đã được đưa sang OSS ở những phiên bản mới.
3. **Module thực sự được build/nạp:** directive có thể nằm trong module chính thức, module tùy chọn hoặc **module bên thứ ba**; việc tìm thấy mã nguồn trên Internet không chứng minh tính năng hiện diện trong binary đang chạy.

Bài học thuộc chương **Cân bằng tải** của module **NETWORK_PROXY_NGINX**. Phạm vi module gồm Nginx làm web server và reverse proxy, virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán trước backend.

**Mục tiêu:** phân loại chính xác các tính năng cân bằng tải HTTP/L4, nhận diện những khả năng OSS/Plus/module ngoài, kiểm tra phiên bản/build và cách thử nghiệm an toàn. Bài không coi mua license, thêm plugin hay chạy `nginx -t` là bằng chứng đã cân tải tốt: cần kiểm tra runtime.

> Mốc tham chiếu: tài liệu module NGINX tại **tháng 12/2026**. Không suy luận rằng mọi NGINX Open Source được phát hành trước ngày này đều có các directive liệt kê cho bản OSS mới.

## 2. Tên sản phẩm, nhánh phát hành và module là ba câu hỏi khác nhau

```mermaid
flowchart TD
    A["Cần một khả năng LB"]
    B["Xác định binary: OSS hay Plus"]
    C["Phiên bản: stable/mainline, số release"]
    D{"Directive thuộc đâu?"}
    E["Module chính thức<br/>hỗ trợ trong OSS version này"]
    F["Module / khả năng<br/>thuộc Plus"]
    G["Module bên thứ ba<br/>build và cài riêng"]
    H["Thử nginx -t và hành vi trên staging"]
    A --> B --> C --> D
    D --> E --> H
    D --> F --> H
    D --> G --> H
```

Một bản **OSS mainline** và một bản **OSS stable** khác nhau ở lịch phát hành, không phải cấp quyền thương mại. **NGINX Plus** lại là dòng sản phẩm khác, với các khả năng mở rộng và hỗ trợ đi kèm gói thương mại.

Các module cần phân biệt:

| Thành phần | Phạm vi chính | Nguồn |
| --- | --- | --- |
| `ngx_http_upstream_module` | Nhóm backend HTTP, thuật toán, weight, keepalive và trạng thái | Module NGINX chính thức |
| `ngx_stream_upstream_module` | Cân bằng TCP/UDP trong `stream` | Module NGINX chính thức, có thể cần build/load |
| `ngx_http_upstream_hc_module` | Active HTTP health checks định kỳ bằng `health_check` | Module NGINX chính thức, thuộc commercial subscription |
| `nginx_upstream_check_module` của cộng đồng | Mở rộng kiểm tra health cho Nginx nếu tích hợp tương thích | Module ngoài |
| Bộ điều khiển Ingress/orchestrator | Lập trình Nginx hoặc kiểm soát endpoint bằng control plane bên ngoài | Không mặc nhiên là directive NGINX core |

Một yêu cầu nghiệp vụ có thể được giải quyết bằng nhiều kiến trúc, nhưng **cách cung cấp năng lực** và rủi ro khi vận hành không giống nhau.

## 3. Ma trận nhanh: chức năng nào đã có trong OSS?

Bảng xét **HTTP upstream** với binary và version đủ điều kiện. “Có” không có nghĩa bất kỳ bản cũ nào cũng hỗ trợ.

| Tính năng | NGINX Open Source | NGINX Plus | Lưu ý |
| --- | --- | --- | --- |
| Round robin và `weight` | Có | Có | Mặc định nếu không đặt thuật toán khác |
| `least_conn` | Có | Có | Chọn ít kết nối upstream đang hoạt động, có xét weight |
| `ip_hash` | Có | Có | Affinity theo địa chỉ, không phải session cookie |
| `hash $key consistent` | Có trên bản hỗ trợ `hash` | Có | Chọn theo key với consistent hashing |
| `random two least_conn` | Có từ 1.15.1 | Có | Thuật toán ngẫu nhiên 2 lựa chọn |
| `zone` | Có từ 1.9.0 | Có | Shared state giữa worker trong cùng Nginx instance |
| `keepalive` | Có | Có | Giữ socket upstream idle, không phải giới hạn active |
| `max_conns` | Có từ 1.11.5 | Có | Trước đó từng là commercial-only |
| `max_fails`, `fail_timeout` | Có | Có | Passive failure handling |
| `backup`, `down` | Có, theo giới hạn tổ hợp thuật toán | Có | Không tự động là active health checking |
| `resolve` / DNS SRV upstream | Có từ 1.27.3 | Có | Trước mốc này chỉ thương mại trong ngữ cảnh tương ứng |
| `sticky cookie` | Có từ 1.29.6 | Có | Không còn đúng nếu nói luôn Plus-only |
| `sticky route`, `sticky learn` | Directive `sticky` có trong OSS mới; kiểm tra option/version | Có | `sticky learn ... sync` vẫn thuộc subscription |
| `route` và `drain` trên upstream peer | Có từ 1.29.6 | Có | Trước đó thuộc thương mại |
| `least_time header` / `last_byte` | Có từ 1.31.0 | Có | **Không** suy ra nhánh stable 1.30.x có sẵn |
| `health_check` định kỳ chính thức | Không trong OSS tiêu chuẩn | Có | Cần module upstream health check của Plus |
| `queue` upstream | Không trong OSS tiêu chuẩn | Có | Chờ khi chưa thể chọn server |
| `slow_start` | Không trong OSS tiêu chuẩn | Có | Tăng dần weight khi server phục hồi |
| API REST chỉnh peer/upstream động | Không có NGINX Plus API mặc định | Có | Khác DNS re-resolution |
| `state` cho nhóm upstream quản lý động | Không trong OSS tiêu chuẩn | Có | Liên quan API động |
| `ntlm` upstream | Không trong OSS tiêu chuẩn | Có | NTLM affinity theo kết nối |
| Module cộng đồng bổ sung thuật toán/health | Chỉ nếu cài đúng module | Tùy khả năng module | Không đồng nghĩa core OSS hay Plus |

### Ba mốc phiên bản rất dễ nhầm

- **1.27.3:** `resolve` và một số khả năng DNS trong `upstream` có mặt ở OSS, không còn chỉ Plus.
- **1.29.6:** `sticky`, cookie session persistence, `route` và `drain` xuất hiện ở OSS theo ghi chú version của module.
- **1.31.0:** `least_time` được tài liệu chính thức ghi là có trong OSS, trước đó chỉ có ở bản thương mại.

Tài liệu release 2026 cũng ghi **1.29.7** chuyển mặc định proxy HTTP upstream sang HTTP/1.1 với keepalive. Vì vậy một số hướng dẫn cũ cấu hình `proxy_http_version 1.1` và header `Connection` như điều kiện tiên quyết trên mọi bản có thể không còn phản ánh đúng mặc định, dù vẫn có thể khai báo rõ ý định.

**Đừng lấy một bài tổng quan cũ làm ma trận license bất biến.** Khi tài liệu tổng quan mâu thuẫn với ghi chú “prior to version ... commercial subscription” trong tài liệu directive, đối chiếu module reference, release notes và binary thực tế.

## 4. Thuật toán phân phối cơ bản: đã là OSS từ lâu

### Weighted round robin

```nginx
upstream app_rr {
    server 10.0.0.11:8080 weight=2;
    server 10.0.0.12:8080 weight=1;
}
```

Không đặt directive khác thì Nginx dùng round robin có trọng số. Tỷ lệ phân phối trung bình có thể gần 2:1 trong điều kiện ổn định, nhưng không bảo đảm ở từng nhóm request nhỏ vì còn retry, failure, sự kiện backend thay đổi và các cơ chế khác.

### Least connections

```nginx
upstream app_least {
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`least_conn` ưu tiên peer có ít **active upstream connections** có xét trọng số. Thời gian xử lý lệch nhau có thể làm kết quả phân phối request khác round robin. Thuật toán không trực tiếp đo CPU, database queue hay request latency tương lai, và **không yêu cầu Plus** cho chức năng nền tảng này.

### IP hash

```nginx
upstream app_ip {
    ip_hash;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`ip_hash` có thể khiến request cùng IP có xu hướng đi cùng backend, nhưng NAT/CDN có thể làm nhiều user có chung IP. Nếu Nginx nằm sau proxy, phải xử lý **Real IP/trusted proxy** đúng trước khi tin rằng địa chỉ dùng cho affinity là client thực. Đây không phải “sticky cookie”.

### Generic hash và consistent hashing

```nginx
upstream app_hash {
    hash $request_uri consistent;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`hash` chọn peer dựa trên key; `consistent` giảm việc chuyển key khi peer thêm/bớt so với một số chiến lược hash khác. `$request_uri` chỉ là ví dụ: nhiều người dùng có thể gọi cùng URI, nên **không thể dùng đoạn trên làm bằng chứng affinity theo session người dùng**.

### Random two choices

```nginx
upstream app_random {
    random two least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
    server 10.0.0.13:8080;
}
```

`random` xuất hiện từ bản 1.15.1, và dạng `random two least_conn` là thuật toán OSS có trên bản hỗ trợ. Những tùy chọn kết hợp với `least_time` cần kiểm tra version/module cụ thể, không suy luận toàn bộ biến thể từ tên `random`.

**Không dùng đồng thời nhiều phương pháp chọn upstream** trong cùng nhóm chỉ vì mỗi phương pháp tự nó hợp lệ. Một số tham số như `backup` còn bị hạn chế khi dùng với `hash`, `ip_hash`, `random` theo tài liệu.

## 5. OSS còn có shared state, keepalive và passive failure handling

### Shared zone

```nginx
upstream app_pool {
    zone app_pool_zone 64k;
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`zone` có trong OSS từ 1.9.0, cho phép chia sẻ trạng thái nhóm upstream giữa các worker trong **một Nginx instance**. Nó không tự đồng bộ giữa nhiều máy Nginx và **không đồng nghĩa** có quyền chỉnh peer qua Plus API.

### Keepalive

```nginx
upstream app_pool {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
    keepalive 32;
}
```

`keepalive 32` giới hạn số **idle upstream sockets được cache trên mỗi worker**, không phải giới hạn 32 request/giây hoặc 32 active connections. Từ bản 1.29.7, tài liệu Nginx ghi keepalive đã có mặc định mới; trên các bản cũ hơn cần chú ý cấu hình HTTP version và header `Connection`.

### `max_conns` và passive failure

```nginx
upstream app_pool {
    zone app_pool_zone 64k;
    least_conn;
    server 10.0.0.11:8080 max_conns=100 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_conns=100 max_fails=2 fail_timeout=10s;
}
```

`max_conns` là ngưỡng active upstream connections theo phạm vi worker/zone và điều kiện module. Có trong OSS từ 1.11.5, do đó **không phải Plus-only ở bản hiện đại**.

`max_fails`/`fail_timeout` xử lý **passive failures** dựa trên những attempt không thành công khi giao tiếp với backend. HTTP status nào được xem là unsuccessful attempt phụ thuộc `proxy_next_upstream` và quy tắc module. Khi chỉ có một server, một số giới hạn failure không hoạt động như nhóm nhiều server.

**Không đánh đồng:**

- `max_conns` = active connection cap.
- `keepalive` = idle connection cache.
- `max_fails`/`fail_timeout` = phản ứng khi request thật gặp lỗi.
- `health_check` = probe chủ động theo lịch, thuộc module chính thức thương mại.

## 6. Các tính năng đã chuyển từ Plus sang OSS ở bản mới

### `resolve`: DNS upstream được cập nhật theo runtime

```nginx
# OSS >= 1.27.3 hoặc Plus có hỗ trợ.
upstream api_dynamic {
    zone api_dynamic_zone 64k;
    resolver 10.0.0.53 valid=30s;
    server api.internal.example:8080 resolve;
}
```

Ví dụ giả định Nginx truy cập được DNS `10.0.0.53` và backend `api.internal.example` tồn tại. `resolve` làm mới địa chỉ upstream khi DNS đổi trong điều kiện phù hợp, không thay thế active health checking hoặc hệ thống discovery có kiểm soát.

### `sticky cookie`: phiên bản nay quan trọng hơn tên sản phẩm

```nginx
# OSS >= 1.29.6 hoặc Plus có hỗ trợ.
upstream session_pool {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;

    sticky cookie srv_id expires=1h httponly samesite=lax;
}
```

Trong các bản OSS cũ, `sticky` chính thức chưa có. Từ 1.29.6, cookie session persistence đã được mở vào OSS. Nếu ứng dụng yêu cầu giữ phiên, vẫn phải xem việc lưu session ở đâu, thuộc tính cookie, peer failover và hành vi browser.

Tài liệu `sticky` còn có `route`, `learn`; **không suy ra mọi option đều miễn phí**: `sticky learn ... sync` vẫn được đánh dấu thuộc commercial subscription. Cần đối chiếu chính xác tùy chọn và phiên bản.

### `route` và `drain`

Tài liệu upstream hiện hành ghi `route` và `drain` trên peer trước 1.29.6 thuộc subscription. `drain` liên quan việc để peer ngừng nhận request mới **không gắn với session**, trong khi request đã ràng buộc có thể tiếp tục đi tới peer đó theo quy tắc module. Đây không phải cơ chế tự sao chép session hoặc tự di chuyển kết nối đang mở.

### `least_time`: thay đổi quan trọng từ 1.31.0

```nginx
# OSS >= 1.31.0 hoặc Plus phù hợp.
upstream latency_pool {
    least_time header;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}
```

`least_time` dựa trên thời gian response trung bình cùng số active connections; `header` nhấn vào thời gian nhận header, `last_byte` dựa trên thời gian nhận toàn response theo tài liệu. Nó **không phải một biến thể tên khác của `least_conn`**.

OSS 1.31.0 là mốc cụ thể. **Bản OSS stable 1.30.x không tự nhiên có tính năng chỉ vì có số version bắt đầu bằng 1.3**. Khi đổi thuật toán, phải quan sát latency/error rate thật; số liệu trung bình ít mẫu có thể đánh lừa lựa chọn.

## 7. Các khả năng vẫn thuộc NGINX Plus trong tài liệu hiện hành

### Active health checks chính thức

`ngx_http_upstream_hc_module` tạo request kiểm tra định kỳ tới backend, ví dụ health endpoint, và đánh dấu peer unhealthy dựa trên kết quả.

```nginx
# Ví dụ NGINX Plus; không dùng nguyên trạng trên OSS tiêu chuẩn.
upstream plus_api {
    zone plus_api_zone 64k;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 127.0.0.1:8080;

    location /api/ {
        proxy_pass http://plus_api;
        health_check uri=/health interval=5s fails=2 passes=2;
    }
}
```

Có `health_check` không có nghĩa ứng dụng chắc chắn khỏe; endpoint probe phải phản ánh readiness đủ tốt. `zone` trong upstream là yêu cầu của module active health check chính thức.

### Slow start

```nginx
# NGINX Plus.
upstream plus_api {
    zone plus_api_zone 64k;
    least_conn;

    server 10.0.0.11:8080 slow_start=30s;
    server 10.0.0.12:8080;
}
```

`slow_start` tăng dần trọng số hiệu lực khi peer trở lại khả dụng, tránh dồn tải tức thời. Tùy chọn này có giới hạn kết hợp với một số thuật toán, không phải cứ thêm vào `hash`/`ip_hash`/`random` là hợp lệ.

### Upstream queue

```nginx
# NGINX Plus.
upstream plus_api {
    zone plus_api_zone 64k;
    least_conn;

    server 10.0.0.11:8080 max_conns=100;
    server 10.0.0.12:8080 max_conns=100;

    queue 200 timeout=10s;
}
```

`queue` đưa request vào hàng chờ có giới hạn khi chưa chọn được peer ngay. Nếu queue đầy hoặc đợi quá lâu, Nginx có thể trả HTTP `502` theo mô tả module. Đây **không phải message queue bền vững** hay hàng đợi job nghiệp vụ.

### Dynamic upstream API, `state` và monitoring

NGINX Plus cung cấp REST API để thêm, sửa, đưa xuống hoặc xóa peer khi đang chạy, với phạm vi và quyền quản trị phải được bảo vệ. `state` hỗ trợ lưu trạng thái nhóm được thay đổi động. Điều này **khác với `resolve` của OSS** chỉ cập nhật địa chỉ theo DNS.

Các capability mở rộng khác có thể gồm telemetry upstream chi tiết và `ntlm` connection affinity. Không nên mở NGINX Plus API write ra Internet hoặc cho rằng mọi nhóm upstream đều tự động có metric/health check chi tiết khi chưa cấu hình.

**Bảng tóm tắt khả năng còn thương mại trong module chính thức:** `health_check`, `queue`, `slow_start`, NGINX Plus API/`state`, `ntlm` và những option được ghi là subscription, ví dụ `sticky learn ... sync`.

## 8. Passive failure và active health checking là hai cơ chế khác nhau

```nginx
# OSS: dựa vào các attempt thất bại khi có traffic thật.
upstream api_pool {
    server 10.0.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=3 fail_timeout=10s;
}
```

```nginx
# NGINX Plus: ví dụ dùng nhóm plus_api có zone từ mục 7.
location /api/ {
    proxy_pass http://plus_api;
    health_check uri=/health;
}
```

| Vấn đề | OSS passive | Plus active |
| --- | --- | --- |
| Khi phát hiện lỗi | Qua request thật thất bại theo quy tắc module | Qua probe định kỳ độc lập request client |
| Có cần traffic thật? | Thường có | Không |
| Xác minh nội dung body/header readiness | Không qua `max_fails` | Có thể dùng `match` trong health module |
| Backend trả 200 nhưng sai nghiệp vụ | Có thể không phát hiện | Có thể phát hiện nếu health match phù hợp |
| Chi phí | Gắn với traffic thật | Phát sinh probe riêng |
| Có cần mua Plus chỉ để dùng `max_fails`? | Không | Không |

Nếu OSS cần active check, có thể cân nhắc monitoring/orchestrator ngoài Nginx hoặc module cộng đồng tương thích; đó **không phải chính directive `health_check` chính thức** nếu chưa có module thương mại.

## 9. Cân bằng HTTP và TCP/UDP: đừng nhầm ngữ cảnh module

`http { upstream ... }` xử lý cân bằng tải HTTP ở Layer 7. `stream { upstream ... }` phục vụ TCP/UDP ở Layer 4. OSS hỗ trợ `stream` nếu build hoặc gói dynamic module tương ứng được cài và nạp.

```nginx
# Cấp main, KHÔNG đặt trong http { }.
stream {
    upstream tcp_pool {
        least_conn;
        server 10.0.0.11:9000;
        server 10.0.0.12:9000;
    }

    server {
        listen 9000;
        proxy_pass tcp_pool;
    }
}
```

Một bản Nginx OSS tối giản thiếu `ngx_stream_module` có thể báo `unknown directive "stream"`. Điều đó **không chứng minh** cân bằng TCP/UDP là Plus-only; cần xem `nginx -V`, package và `load_module`.

Các cơ chế health/monitoring cho `stream` có module và phạm vi riêng, không lấy nguyên `health_check` HTTP rồi đặt tùy ý vào `stream`.

## 10. Module bên thứ ba không phải tính năng “mặc định OSS”

Một ví dụ cộng đồng là dự án `yaoweibin/nginx_upstream_check_module`, cung cấp cơ chế health checking riêng khi được tích hợp phù hợp. Một số phiên bản cần patch mã nguồn Nginx theo đúng upstream internals, vì vậy rủi ro bảo trì khác module chính thức.

**Phân biệt rõ:**

- Có repository GitHub ≠ module đã được cài đặt.
- Có module ngoài cung cấp health check ≠ NGINX OSS mặc định có `health_check` chính thức.
- Một module hoạt động ở Nginx 1.20 ≠ chắc chắn tương thích 1.30.
- Module ngoài có thể được compile tĩnh hoặc nạp động, nhưng không phải module nào cũng hỗ trợ cả hai cách.
- Nguồn mở không tự chứng minh an toàn, chất lượng hoặc tương thích ABI.

Trước khi sử dụng module ngoài, cần kiểm tra release/commit, license, người bảo trì, lỗ hổng đã công bố, patch tương ứng, hành vi multi-worker, khả năng reload và rollback.

Các phương án bên ngoài Nginx khác như **Kubernetes readiness probe**, service discovery, service mesh hoặc OpenResty/Lua có thể giải quyết một phần nhu cầu, nhưng phải gắn chính xác năng lực đó với **thành phần thực hiện**, không quảng bá sai thành directive native của NGINX OSS.

## 11. Module tĩnh và module động: cùng chức năng, cách kiểm tra khác nhau

- **Tĩnh:** module được build cùng Nginx, có thể thấy dấu hiệu qua configure arguments trong `nginx -V`.
- **Động:** module ở dạng `.so` và được nạp bằng `load_module` trong **main context** (trước `events`/`http`).

Ví dụ chỉ minh họa cú pháp; tên file là placeholder, **không phải module có thể nạp ngay**:

```nginx
load_module modules/ngx_example_extra_module.so;

events {
    worker_connections 1024;
}

http {
    # ...
}
```

Đừng thêm `load_module` bên trong `http` hoặc `location`. Nếu dynamic module được build cho binary khác, Nginx có thể báo lỗi binary incompatibility. `--with-compat` có ích trong các trường hợp được thiết kế nhưng **không đảm bảo** mọi file `.so` tương thích mọi bản.

Một số module cộng đồng yêu cầu patch core, vì vậy **thay binary Nginx** có thể là bước bắt buộc thay vì chỉ copy file module. Phải đánh giá quy trình security update và trách nhiệm bảo trì lâu dài.

## 12. Kiểm tra sản phẩm, version và build đang thực sự chạy

Trên Linux hoặc shell phù hợp:

```bash
nginx -v
nginx -V 2>&1
command -v nginx
ps -ef | grep '[n]ginx'
```

`nginx -V` cung cấp phiên bản, flags và thông tin build; không phải mọi module động đã nạp đều hiện trong configure arguments, nên phải kết hợp `nginx -T` và file `load_module`.

Nếu Nginx thật chạy trong container `edge-nginx`, lệnh ở host có thể đang kiểm tra **binary khác**:

```bash
docker exec edge-nginx nginx -V
docker exec edge-nginx nginx -t
```

Với hệ thống có nhiều installation/config path, cần xác minh chính xác tiến trình phục vụ traffic đang dùng binary và file cấu hình nào. Không dựa vào kết quả một lệnh `nginx -v` ngẫu nhiên trên máy có nhiều phiên bản.

Đọc config hiệu lực:

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` kiểm tra cú pháp và một số tài nguyên; `nginx -T` in file include/config thực được đọc. **Đừng công bố toàn bộ kết quả `nginx -T` nếu có đường dẫn chứng chỉ hoặc thông tin nội bộ nhạy cảm.** Đặt lệnh theo đúng binary/config path của tiến trình được kiểm tra.

### Kết luận tạm trước khi thử tính năng

Một cấu hình không nhận `sticky` trên OSS cũ không chứng minh Nginx OSS **vĩnh viễn** không có sticky cookie. Một bản OSS thiếu `stream` không chứng minh L4 balancing yêu cầu Plus. Và một binary Plus không bảo đảm active health check tốt nếu cấu hình probe sai.

## 13. Quy trình nhận diện một directive lạ

Khi gặp `unknown directive` hoặc `invalid parameter`, không nên kết luận ngay “phải mua Plus” hoặc “cài module ngoài”. Hãy đi theo chuỗi bằng chứng:

```mermaid
flowchart TD
    A["Nhận cấu hình mới"]
    B["Tra tài liệu module và mốc version"]
    C["Kiểm tra binary OSS / Plus và build flags"]
    D["Module có sẵn hay cần cài riêng?"]
    E["Thử nginx -t trên staging"]
    F{"Cú pháp đạt?"}
    G["Đọc error + đúng dòng + đúng context"]
    H["Test request / failure / session affinity"]
    I["Đo log và SLO trước rollout"]
    A --> B --> C --> D --> E --> F
    F -->|Không| G --> B
    F -->|Có| H --> I
```

| Triệu chứng | Hướng điều tra |
| --- | --- |
| `unknown directive "least_time"` | Kiểm tra OSS đã tới **1.31.0** chưa; không suy ra mọi OSS thiếu tính năng |
| `unknown directive "sticky"` | Kiểm tra mốc **1.29.6**, đúng `upstream` và tùy chọn được hỗ trợ |
| `unknown directive "health_check"` | Kiểm tra có module health check thương mại chính thức không |
| `unknown directive "queue"` | Xem đây có phải binary Plus hỗ trợ hay chỉ OSS tiêu chuẩn |
| `invalid parameter "resolve"` | Kiểm tra mốc **1.27.3**, `zone`, `resolver` và ngữ cảnh |
| `unknown directive "stream"` | Có thể thiếu module stream hoặc khối `stream` đặt sai scope |
| `module ... is not binary compatible` | Dừng deploy; tìm bản module tương thích ABI/binary |
| `"sticky" directive is not allowed here` | Sai context, không đủ chứng cứ về license |
| `nginx -t` đạt nhưng request `502` | Runtime lỗi backend, DNS, network, TLS hoặc hết peer khả dụng |

**Dữ liệu cần ghi lại:** phiên bản `nginx -V` từ đúng tiến trình, cấu hình hiệu lực `-T`, tài liệu directive có version note, lỗi thực của `nginx -t` và kết quả thử request. Kiểm tra cú pháp là điều kiện cần nhưng không chứng minh chức năng vận hành tốt.

## 14. Cấu hình lab OSS: `least_conn`, logging và failover thụ động

Giả sử hai backend HTTP tại `127.0.0.1:9001` và `127.0.0.1:9002` đều hiểu URI `/api/items`. Ví dụ dùng các directive HTTP upstream OSS thông dụng trên phiên bản phù hợp:

```nginx
# File được include trong http context.
upstream api_pool {
    zone api_pool_zone 64k;
    least_conn;

    server 127.0.0.1:9001 weight=1 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9002 weight=1 max_fails=2 fail_timeout=10s;

    keepalive 16;
}

log_format lb_trace
    '$remote_addr "$request" status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

server {
    listen 127.0.0.1:8080;
    server_name lb.example.test;

    access_log /var/log/nginx/lb-access.log lb_trace;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
```

Không đặt một khối `http { ... }` mới nếu file site đã được include vào `http` trong `nginx.conf`. Đảm bảo đường log có quyền ghi, hai backend đã chạy và port không bị chiếm. `proxy_pass http://api_pool;` **không có phần URI**, do đó trong request thông thường `/api/items` vẫn được gửi tới backend bằng đường dẫn ấy.

`proxy_http_version 1.1` và `Connection ""` được viết tường minh để người học nhận ra ý định HTTP keepalive; trong OSS từ 1.29.7, những mặc định đã thay đổi nên một số dòng có thể trở thành dư thừa. Trên Docker Compose, `127.0.0.1` trong container Nginx **không trỏ tới backend container khác**; dùng tên service và mạng nội bộ phù hợp.

Kiểm tra và áp dụng có điều kiện:

```bash
sudo nginx -t
sudo nginx -T
# Chỉ reload khi nginx -t PASS:
sudo systemctl reload nginx
```

Gọi thử:

```bash
curl -i -H 'Host: lb.example.test' \
  http://127.0.0.1:8080/api/items
```

Không lấy một response 200 làm bằng chứng thuật toán đang phân phối đúng. Cần backend trả instance ID và gửi nhiều request có concurrency để quan sát.

## 15. Lab Node.js: hai backend báo danh tính

Đoạn mã sau là **mẫu người học tự tạo trong thư mục lab riêng**, không phải file mà bài học sẽ viết lên project.

```javascript
const http = require("node:http");

const port = Number(process.argv[2] || 9001);
const id = process.argv[3] || "A";
let active = 0;

http.createServer((req, res) => {
  active += 1;
  const atStart = active;

  if (req.url.startsWith("/api/health")) {
    res.writeHead(200, {"Content-Type": "text/plain"});
    res.end("ok\n");
    active -= 1;
    return;
  }

  const delayMs = req.url.includes("slow=1") ? 750 : 40;
  const task = setTimeout(() => {
    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8",
      "X-Backend-ID": id
    });
    res.end(JSON.stringify({
      backend: id,
      uri: req.url,
      activeAtStart: atStart,
      delayMs
    }) + "\n");
    active -= 1;
  }, delayMs);

  res.on("close", () => {
    if (!res.writableEnded) {
      clearTimeout(task);
      active -= 1;
    }
  });
}).listen(port, "127.0.0.1", () => {
  console.log("Backend " + id + " listening on " + port);
});
```

Chạy ở **hai terminal riêng**:

```bash
node backend-demo.js 9001 A
node backend-demo.js 9002 B
```

Và gửi request:

```bash
curl -i http://127.0.0.1:9001/api/items
curl -i http://127.0.0.1:9002/api/items
curl -i -H 'Host: lb.example.test' \
  'http://127.0.0.1:8080/api/items?slow=1'
```

`X-Backend-ID` cho biết peer đã trả response. Nếu gửi hoàn toàn tuần tự, sau mỗi response số active có thể quay về 0; kết quả của `least_conn` có thể giống round robin. Để phân biệt, thử request chồng lấn trong lab được cấp quyền, quan sát cả log Nginx và counters ở backend.

Timer của Node ở ví dụ chỉ mô phỏng delay; nó không đại diện đầy đủ CPU, database, connection pool hay workload thật.

## 16. Hai ví dụ chỉ chạy trên phiên bản OSS mới phù hợp

### A. Cookie affinity từ bản 1.29.6

```nginx
# OSS >= 1.29.6 hoặc Plus hỗ trợ.
upstream session_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;

    sticky cookie srv_id expires=1h httponly samesite=lax;
}

server {
    listen 127.0.0.1:8081;

    location /app/ {
        proxy_pass http://session_pool/;
    }
}
```

Với `proxy_pass .../` có URI `/`, request `/app/hello` thông thường thành `/hello` tại backend. Trong lab, ứng dụng trả URI đã nhận để người học kiểm tra.

Dùng cookie jar cho hai lượt request:

```bash
curl -i -c cookies.txt http://127.0.0.1:8081/app/hello
curl -i -b cookies.txt http://127.0.0.1:8081/app/hello
```

Kiểm tra `Set-Cookie` và ID backend. **Hai lần ngẫu nhiên cùng backend chưa chứng minh đã sticky**; cần cookie và thử nhiều lượt, kể cả lỗi peer. Với HTTPS public, chọn cookie `Secure`/`SameSite` phù hợp, và nhớ rằng affinity không thay thế kho session dùng chung.

### B. Cập nhật IP upstream theo DNS từ 1.27.3

```nginx
upstream dynamic_pool {
    zone dynamic_pool_zone 64k;
    resolver 10.0.0.53 valid=30s;

    server api.internal.example:8080 resolve;
}
```

Tên DNS và resolver trong ví dụ chỉ để minh họa; phải tồn tại trong mạng thực thì mới test được. `resolve` cập nhật IP qua DNS, không tương đương REST API thay đổi weight/peer của Plus và cũng không tự phát probe `/health`.

## 17. Ví dụ Plus: phân loại từng dòng, không đánh đồng toàn khối

```nginx
# NGINX Plus, module upstream health-check chính thức.
upstream plus_pool {
    zone plus_pool_zone 64k;
    least_conn;

    server 10.0.0.11:8080 max_conns=100 slow_start=30s;
    server 10.0.0.12:8080 max_conns=100 slow_start=30s;

    queue 200 timeout=10s;
}

server {
    listen 127.0.0.1:8080;

    location /api/ {
        proxy_pass http://plus_pool;
        health_check uri=/health interval=5s fails=2 passes=2;
    }
}
```

| Thành phần | Phân loại |
| --- | --- |
| `zone` | Cũng có trong OSS hiện đại |
| `least_conn` | Cũng có trong OSS |
| `max_conns` | Cũng có trong OSS từ 1.11.5 |
| `slow_start` | Còn thuộc Plus theo tài liệu hiện hành |
| `queue` | Còn thuộc Plus theo tài liệu hiện hành |
| `health_check` | Module chính thức của Plus |

Đây là ví dụ **nhận diện**, không được copy sang OSS tiêu chuẩn mà kỳ vọng `nginx -t` thành công. Dù chạy trên Plus, nó chỉ hữu dụng khi `/health` phản ánh readiness thật và giới hạn `max_conns`/`queue` thích hợp workload. NGINX Plus API dùng để chỉnh peer động là một khả năng khác, không tự bật chỉ vì có `zone`.

## 18. Module cộng đồng: bài toán bảo trì quan trọng ngang tính năng

Nếu dùng OSS cũ nhưng cần active health probe, có thể nghiên cứu module `nginx_upstream_check_module` bên thứ ba. Không nên chép cú pháp `check` từ blog chưa rõ phiên bản rồi gán cho NGINX core.

Quy trình đánh giá:

1. Ghi chính xác Nginx version/build, package vendor và môi trường cần triển khai.
2. Chọn đúng commit/release module, xác minh license và tài liệu tương thích.
3. Kiểm tra module yêu cầu patch upstream core hay có thể nạp dynamic.
4. Build một artifact riêng, test `nginx -t`, reload, graceful shutdown và nhiều worker.
5. Cố tình làm một backend mất kết nối, khôi phục nó và kiểm tra thời gian phát hiện/loại peer.
6. Đo memory, CPU, log và rủi ro crash; thiết kế upgrade và rollback.
7. Ghi rõ rằng chức năng là **module ngoài** trong runbook, không phải bản OSS tiêu chuẩn.

Một orchestrator như Kubernetes cũng có thể dùng readiness probes để không gửi traffic tới pod chưa sẵn sàng. Nhưng readiness của orchestrator **không tự biến thành directive `health_check` trong Nginx**. Các giải pháp khác nhau về control plane, quy tắc failover và phạm vi điều khiển.

## 19. Bảng quyết định theo yêu cầu nghiệp vụ

| Nhu cầu | Khởi đầu hợp lý | Khi cần cân nhắc khác |
| --- | --- | --- |
| Chia request giữa 2 backend HTTP | OSS `upstream`, round robin/`least_conn` | Không cần Plus chỉ để cân bằng cơ bản |
| Session affinity theo IP | OSS `ip_hash` | NAT/CDN có thể gom user; xem Real IP |
| Session affinity bằng cookie | OSS >= 1.29.6 với `sticky cookie` | Trên OSS cũ: nâng version, Plus hoặc giải pháp ngoài |
| Chọn peer theo latency | OSS >= 1.31.0 với `least_time` | Bản stable cũ không tự hỗ trợ |
| Upstream IP thay đổi theo DNS | OSS >= 1.27.3 với `resolve` | Trên bản cũ cần giải pháp khác |
| Passive failover | OSS `max_fails`/`fail_timeout` | Không thay active probing |
| Probe định kỳ kiểm tra status/header/body | Plus `health_check`/`match` | Hoặc health controller/module ngoài đã được xác minh |
| Chậm rãi đưa peer phục hồi trở lại | Plus `slow_start` | Hoặc thay đổi weight bằng hệ quản lý riêng |
| Queue khi chưa chọn được peer | Plus `queue` | Hoặc hàng đợi ứng dụng có mục tiêu khác |
| Chỉnh danh sách peer qua NGINX REST API | NGINX Plus API | OSS `resolve`/reload khác cơ chế |
| TCP/UDP load balancing | OSS `stream` khi module có mặt | Plus nếu cần khả năng nâng cao khác |
| Custom thuật toán hoặc health đặc thù | Module ngoài/OpenResty hoặc proxy khác | Kiểm tra ABI, bảo mật và support |

Không có một phương án tốt nhất cho mọi tổ chức. Chi phí của module ngoài gồm xây dựng, kiểm thử, cập nhật bảo mật và xử lý lỗi. Chi phí Plus gồm license và điều kiện triển khai. Nhu cầu cụ thể cùng SLO mới là cơ sở lựa chọn.

## 20. Log và thước đo nghiệm thu

Trong ngữ cảnh `http`, có thể ghi:

```nginx
log_format lb_diag
    '$remote_addr "$request" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time=$request_time';
```

`$upstream_addr` cho biết peer được liên hệ; nếu có retry có thể chứa nhiều giá trị. `$upstream_response_time` cho biết thời gian trao đổi với upstream, `$request_time` là tổng thời gian xử lý request nhìn từ Nginx. Không biến nào trong số đó tự chứng minh “OSS hay Plus”, cũng không bảo đảm backend có đủ tài nguyên CPU/DB.

Để nghiệm thu `least_conn`/`least_time`, so sánh:

- Error rate và tỉ lệ timeout.
- P50/P95/P99 latency và tổng throughput.
- Tải CPU, memory, queue, active connections của từng backend.
- Sự cân bằng khi có request nhanh/chậm, burst và streaming.
- Hành vi khi peer down/recover và sau reload/scale worker.
- Với `sticky`, số request giữ đúng session và khả năng failover.
- Với active health, false positive/false negative của endpoint probe.

`nginx -t` PASS là bắt đầu của nghiệm thu, không phải kết thúc.

## 21. Những ngộ nhận cần tránh

| Nhận định | Điều chỉnh |
| --- | --- |
| “`least_conn` chỉ có ở Plus.” | Sai: OSS hỗ trợ. |
| “`least_time` vĩnh viễn là Plus-only.” | Không còn đúng từ OSS 1.31.0. |
| “Cookie sticky bắt buộc module ngoài trên OSS.” | Không còn đúng từ OSS 1.29.6. |
| “`resolve` trong upstream chỉ dành cho Plus.” | Không còn đúng từ OSS 1.27.3. |
| “`max_conns`/`zone` luôn chỉ Plus mới có.” | Không đúng trên OSS đủ mới. |
| “`max_fails` chính là active health check.” | Không; đó là passive failure handling. |
| “`zone` bật REST API sửa peer.” | Không; shared state khác management API. |
| “`stream` không chạy trên OSS.” | Có thể chạy nếu module được cài/build/nạp. |
| “Mọi module GitHub đều có sẵn trong OSS.” | Không; phải tích hợp và kiểm thử. |
| “`unknown directive` luôn do thiếu license.” | Cũng có thể do version, module hoặc context. |
| “Bản stable 1.30.x mặc nhiên có tính năng 1.31.0.” | Không; so sánh số version cụ thể. |
| “Plus có health check thì ứng dụng chắc chắn khỏe.” | Endpoint probe vẫn có thể thiết kế sai. |
| “Một request 200 chứng minh thuật toán hiệu quả.” | Cần tải/độ trễ/health và logging đầy đủ. |

## 22. Câu hỏi kiểm tra và đáp án gợi ý

**Câu 1.** Dùng `least_conn`, `weight` và passive failover cho hai backend. Có bắt buộc Plus?

*Gợi ý:* Không. Chúng là các khả năng OSS nền tảng ở bản phù hợp.

**Câu 2.** OSS 1.26 không hiểu `server host:8080 resolve;` trong upstream. Nguyên nhân có thể là gì?

*Gợi ý:* `resolve` upstream có trong OSS từ 1.27.3; bản 1.26 chưa có quyền/cú pháp này theo lịch sử module.

**Câu 3.** OSS 1.30.x không nhận `least_time header;` nhưng tài liệu mới ghi OSS có. Mâu thuẫn không?

*Gợi ý:* Không. `least_time` mở OSS từ 1.31.0, không tự có trên 1.30.x stable.

**Câu 4.** OSS 1.29.6 có sticky cookie, vậy `sticky learn ... sync` chắc chắn không còn commercial?

*Gợi ý:* Không. `sync` vẫn được tài liệu gắn nhãn subscription.

**Câu 5.** `max_fails=3` có khiến Nginx tự gửi health probe khi không có traffic không?

*Gợi ý:* Không. Passive failure cần request thật theo cơ chế module.

**Câu 6.** Thấy `unknown directive "stream"`, liệu chứng minh phải mua Plus mới cân bằng TCP?

*Gợi ý:* Không. Kiểm tra stream module và context của binary OSS.

**Câu 7.** `ip_hash` sau CDN khi Nginx chỉ thấy IP CDN có thể gây vấn đề gì?

*Gợi ý:* Nhiều client chung một key, phân phối dồn vào một peer. Cần xử lý Real IP/trust hoặc chọn affinity khác.

**Câu 8.** `zone app_zone 64k;` có cho phép dùng NGINX Plus API ở OSS không?

*Gợi ý:* Không. Shared state không tạo REST API quản trị.

**Câu 9.** Một bản build OSS có thêm module cộng đồng cung cấp health checking. Nên mô tả tính năng thuộc nguồn nào?

*Gợi ý:* Module bên thứ ba được tích hợp; không nói built-in OSS.

**Câu 10.** Cấu hình `slow_start` và `health_check`, nhưng `least_conn` cũng được bật. Những directive nào còn thuộc Plus?

*Gợi ý:* `slow_start` và `health_check`; `least_conn` không cần Plus.

**Câu 11.** `nginx -t` PASS nhưng vài request sau gặp `502`. Nên kết luận “license không phù hợp” chứ?

*Gợi ý:* Không. Cần kiểm tra upstream reachable, DNS, TLS, timeout và log.

**Câu 12.** Vì sao không mua Plus chỉ vì một bài blog cũ nói sticky chỉ thương mại?

*Gợi ý:* Chính sách sản phẩm đã thay đổi theo phiên bản; kiểm tra ghi chú version chính thức và khả năng trên binary thực.

## 23. Checklist, kết luận và tài liệu tham khảo

- [ ] Ghi rõ mục tiêu: thuật toán, sticky session, health probe, queue, DNS hay API quản lý động.
- [ ] Kiểm tra binary của đúng tiến trình, OSS/Plus, mainline/stable và `nginx -V`.
- [ ] Đối chiếu mốc OSS `resolve` **1.27.3**, `sticky` **1.29.6**, `least_time` **1.31.0**.
- [ ] Kiểm tra module/ABI/context: `http`, `stream`, `upstream`, `location`, `main`.
- [ ] Không nhầm `max_fails` passive với `health_check` active.
- [ ] Không nhầm `keepalive` idle với `max_conns` active.
- [ ] Không nhầm `zone`, `resolve` với management API động của NGINX Plus.
- [ ] Nếu dùng module ngoài, xác minh nguồn, license, patch, build, bảo mật và rollback.
- [ ] Dùng `nginx -t`, đọc config hiệu lực và test request thực trước rollout.
- [ ] Đo log/metrics peer, latency P95/P99, error rate, failure và session behavior.
- [ ] Nếu dùng Plus, hạn chế truy cập API quản trị và xác minh subscription/version.
- [ ] Với WebSocket/gRPC, xem protocol/module riêng; cân bằng HTTP không tự áp dụng cho mọi transport.

**Kết luận:** NGINX Open Source có nhiều tính năng cân bằng tải mạnh: round robin, `least_conn`, `ip_hash`, `hash`, `random`, shared state và passive failover. Các bản mới còn có những tính năng trước đây thuộc thương mại như `resolve`, `sticky` và `least_time` ở các mốc cụ thể. NGINX Plus vẫn có các khả năng vận hành nâng cao, gồm active health checks chính thức, `slow_start`, `queue` và API quản trị peer. Module ngoài có thể đáp ứng nhu cầu đặc biệt nhưng làm tăng trách nhiệm tương thích/bảo mật.

**Cách phân loại đúng:** xác định mục tiêu → kiểm tra sản phẩm/version → xác định module → kiểm tra cấu hình → thử nghiệm hành vi dưới workload thật.

### Tài liệu tham khảo

- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): cú pháp, chú thích phiên bản và phạm vi subscription.
- [NGINX — Using nginx as HTTP load balancer](https://nginx.org/en/docs/http/load_balancing.html): phương pháp cân bằng HTTP.
- [NGINX — News 2026](https://nginx.org/2026.html): lịch phát hành 1.29.x, 1.30 và 1.31.
- [NGINX Community Blog — Open-sourced Session Persistence](https://blog.nginx.org/blog/nginx-oss-1-29-6-and-1-29-7-open-sourced-session-persistence-multipath-tcp-and-more): sticky cookie mới trong OSS.
- [NGINX — ngx_http_upstream_hc_module](https://nginx.org/en/docs/http/ngx_http_upstream_hc_module.html): active health checking chính thức thuộc subscription.
- [NGINX Plus — Dynamic Configuration API](https://docs.nginx.com/nginx/admin-guide/load-balancer/dynamic-configuration-api/): chỉnh peer qua API và state.
- [NGINX — TCP and UDP Load Balancing](https://docs.nginx.com/nginx/admin-guide/load-balancer/tcp-udp-load-balancer/): stream module cho L4.
- [GitHub — yaoweibin/nginx_upstream_check_module](https://github.com/yaoweibin/nginx_upstream_check_module): ví dụ module health check cộng đồng.

