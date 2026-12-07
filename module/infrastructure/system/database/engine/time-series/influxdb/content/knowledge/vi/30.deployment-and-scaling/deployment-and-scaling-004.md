# Reverse proxy, cân bằng tải và kiểm tra trạng thái sẵn sàng

> **Chương:** Triển khai và mở rộng  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Đặt InfluxDB sau reverse proxy/load balancer, định tuyến request đọc/ghi, kiểm tra liveness/readiness theo đúng API của từng thế hệ, xử lý timeout, TLS, draining và failover. Ví dụ tập trung InfluxDB Enterprise v1 và InfluxDB 3 Enterprise; đồng thời chỉ rõ giới hạn của OSS 1.x, OSS 2.x và InfluxDB 3 Core.

## 1. Vai trò của reverse proxy và load balancer

Ứng dụng telemetry thường cần một địa chỉ ổn định để gửi dữ liệu và truy vấn, dù phía sau có nhiều node hoặc cần thay node khi bảo trì. Reverse proxy và load balancer đứng giữa client với InfluxDB để cung cấp điểm truy cập đó.

**Reverse proxy** nhận HTTP/HTTPS từ client rồi chuyển tiếp request tới upstream. Nó có thể kết thúc TLS, chuẩn hóa hostname/header, giới hạn request, timeout và tốc độ, ghi access log, đo latency và ẩn địa chỉ backend.

**Load balancer** phân phối request tới một hoặc nhiều backend dựa trên thuật toán và trạng thái node. Nó có thể chia tải giữa các node cùng vai trò, ngừng gửi traffic tới node không còn sẵn sàng, đưa node trở lại sau các lần health check thành công và hỗ trợ connection draining khi bảo trì.

Hai chức năng có thể nằm trong cùng một sản phẩm như HAProxy, NGINX Plus, Envoy, cloud load balancer hoặc Kubernetes ingress/service. NGINX Open Source cũng reverse proxy và cân bằng tải cơ bản, nhưng cơ chế active health check khác NGINX Plus.

~~~mermaid
flowchart LR
    A["Telegraf / SDK / Grafana"] --> B["DNS + TLS endpoint"]
    B --> C["Reverse proxy / load balancer"]
    C --> D["Write pool"]
    C --> E["Query pool"]
    D --> F["InfluxDB ingest/data nodes"]
    E --> G["InfluxDB query/data nodes"]
    F --> H["Storage / shared object store"]
    G --> H
    I["Health probes + metrics"] --> C
    I --> F
    I --> G
~~~

Một proxy chỉ chuyển tiếp traffic. Nó không tự tạo replication, consensus, shard placement hay storage failover. Nếu phía sau chỉ có một InfluxDB OSS instance, proxy không thể biến instance đó thành cluster HA.

## 2. Phân biệt liveness, readiness và health

| Kiểm tra | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| Liveness | Tiến trình còn sống và có thể phản hồi không? | Có thể cần restart nếu tiến trình bị treo |
| Readiness | Node có thể nhận loại request cụ thể ngay lúc này không? | Tạm thời loại node khỏi pool traffic |
| Health/diagnostic | Thành phần nội bộ nào đang lỗi và vì sao? | Gửi cảnh báo, điều tra và quyết định hành động |

Không dùng một phép thử duy nhất cho cả ba mục đích.

Ví dụ, node vừa khởi động nhưng đang replay WAL có thể còn sống nhưng chưa sẵn sàng nhận query. Node query vẫn phản hồi health endpoint trong khi object storage đang lỗi; query thật có thể thất bại. Node compactor có thể không nhận client query/write; việc nó không nằm trong write/query pool không có nghĩa node bị lỗi.

**Health check phải gắn với vai trò của node.** Với InfluxDB 3 Enterprise, ingester và querier phục vụ công việc khác nhau; compactor là node nền và thường không được đưa vào client pool.

## 3. Ranh giới HA theo thế hệ InfluxDB

Trước khi thêm backend, xác định chính xác sản phẩm và topology:

| Sản phẩm | Mô hình triển khai | Vai trò của reverse proxy/load balancer |
| --- | --- | --- |
| InfluxDB OSS 1.x | Một instance; OSS 1.13 không hỗ trợ clustering | TLS, một endpoint ổn định, bảo vệ backend; không tạo HA dữ liệu |
| InfluxDB Enterprise 1.x | Cluster meta nodes và data nodes; có replication factor | Cân bằng client traffic tới data nodes trên HTTP API port 8086 |
| InfluxDB OSS 2.x | Một instance OSS | Proxy/TLS và endpoint ổn định; không cân bằng giữa nhiều instance OSS độc lập |
| InfluxDB 3 Core | Một server Core | Proxy/TLS và endpoint ổn định; Core không phải multi-node Enterprise cluster |
| InfluxDB 3 Enterprise | Single-node hoặc multi-node; node có mode ingest/query/compact/process | Có thể tách pool ingest và query, phân phối traffic qua các node cùng vai trò |
| InfluxDB Clustered | Kiến trúc triển khai Kubernetes với router/ingester/querier/compactor/GC | Dùng service/ingress và topology theo sản phẩm Clustered; không tự thay bằng cấu hình Enterprise multi-server |

InfluxDB OSS 1.13 không hỗ trợ clustering. InfluxDB Enterprise v1 yêu cầu load balancer riêng để gửi traffic client tới data nodes. InfluxDB 3 Enterprise hỗ trợ node chuyên biệt và hướng dẫn gửi write tới ingester, query tới querier. Xem tài liệu chính thức ở cuối bài.

### 3.1. Proxy trước một OSS instance

~~~text
Client -> TLS endpoint -> Reverse proxy -> InfluxDB OSS node
~~~

Mô hình này hữu ích khi cần TLS termination tập trung, endpoint ổn định, kiểm soát request size/timeout, access log và network policy.

Nó không cung cấp failover dữ liệu nếu backend duy nhất dừng. Có thể đặt standby host hoặc quy trình restore phía sau, nhưng chuyển traffic sang standby chỉ an toàn khi dữ liệu, WAL, metadata và write recovery đã được xử lý theo kiến trúc đó.

Không cấu hình nhiều OSS 1.x hoặc 2.x độc lập cùng nhận write chỉ vì chúng nằm sau một pool. Chúng có database state riêng; client có thể ghi một điểm vào node A rồi query trúng node B và không thấy điểm đó.

### 3.2. InfluxDB Enterprise 1.x

Cluster Enterprise v1 có meta nodes quản lý metastore và data nodes lưu shard, phục vụ query/write. Load balancer nhận client HTTP traffic và chuyển tới data nodes trên port mặc định 8086.

Các điểm thiết kế:
- Chỉ đưa data nodes vào HTTP client pool.
- Meta nodes không phải backend HTTP query/write của ứng dụng.
- Cluster cần ít nhất hai data nodes; HA metadata thường dùng ba meta nodes để duy trì quorum.
- Replication factor của retention policy quyết định mức dư thừa dữ liệu; load balancer không thay thế replication factor.
- Một data node khỏe về HTTP chưa chắc mọi shard đều sẵn sàng nếu replication/cluster state có vấn đề.

Không coi việc có ba meta nodes là bằng chứng mọi write đều được bảo vệ. Phải cấu hình replication factor phù hợp và kiểm tra khả năng truy vấn đủ shard khi một data node mất.

### 3.3. InfluxDB 3 Enterprise

Trong multi-node Enterprise, các node dùng chung object store và được cấu hình với mode riêng:
- `ingest`: nhận write và phân tích line protocol.
- `query`: thực thi query và trả dữ liệu.
- `compact`: chạy compaction.
- `process`: chạy Processing Engine plugin.

Một topology có thể có nhiều ingester và nhiều querier. Gửi write tới pool ingester và query tới pool querier. Nếu node chạy nhiều mode như `ingest,query`, nó có thể tham gia cả hai pool.

Compactor chuyên biệt không nhận client traffic thông thường. Theo hướng dẫn cluster hiện hành, chỉ một node trong cluster chạy compaction tại một thời điểm; theo dõi riêng node này và không đưa nó vào write/query backend pool chỉ để tăng số backend.

~~~mermaid
flowchart TD
    A["Clients"] --> B["Public proxy"]
    B --> C["Write virtual host / path"]
    B --> D["Query virtual host / path"]
    C --> E["Ingester A"]
    C --> F["Ingester B"]
    D --> G["Querier A"]
    D --> H["Querier B"]
    E --> I["Shared object store"]
    F --> I
    G --> I
    H --> I
    J["Compactor"] --> I
~~~

## 4. Thiết kế endpoint và phân loại request

Mỗi thế hệ InfluxDB có API path khác nhau. Proxy phải giữ nguyên method, path, query string và body.

| Thế hệ/API | Write endpoint phổ biến | Query endpoint phổ biến |
| --- | --- | --- |
| InfluxDB 1.x | `POST /write`; v2-compatible `POST /api/v2/write` | `GET/POST /query` |
| InfluxDB 2.x | `POST /api/v2/write` | `POST /api/v2/query`; InfluxQL compatibility `/query` |
| InfluxDB 3 Core/Enterprise | `POST /api/v3/write_lp` | `GET/POST /api/v3/query_sql` hoặc `/api/v3/query_influxql` |
| InfluxDB 3 compatibility API | `POST /api/v2/write`; v1 compatibility `POST /write` | Compatibility query path tùy API được bật |

Các path trên là API của server, không phải đường dẫn tùy ý do proxy đặt ra. Nếu client dùng API compatibility, giữ nguyên path đó và kiểm tra endpoint được hỗ trợ trong version đang chạy.

### 4.1. Tách pool đọc và ghi

Với Enterprise 3, có thể tách theo API path:

- `/api/v3/write_lp`, `/api/v2/write`, `/write` → ingester pool.
- `/api/v3/query_sql`, `/api/v3/query_influxql`, `/api/v2/query`, `/query` → querier pool.

Chỉ route các path mà topology hỗ trợ. Các API quản trị, health, metrics, backup hoặc cấu hình cần route theo chính sách quản trị riêng; không mặc định mọi path đều phù hợp với querier.

Nếu dùng một virtual host cho cả read và write, proxy cần path-based routing. Một cách đơn giản hơn là dùng hai hostname:
- `write.influx.example.internal` trỏ tới ingester pool.
- `query.influx.example.internal` trỏ tới querier pool.

Hai hostname giúp cấu hình client và quyền mạng rõ ràng, nhưng không bắt buộc nếu proxy có routing theo path.

### 4.2. Giữ nguyên query string

Các tham số query thường chứa database, bucket, organization, precision, time range hoặc output format. Ví dụ:
- InfluxDB 2.x write: `?org=...&bucket=...&precision=ns`.
- InfluxDB 3 Core compatibility write: `?bucket=...&precision=...`.
- InfluxDB 3 SQL: tham số database/query/format tùy endpoint.

Nếu proxy rewrite URI hoặc loại query string, server có thể nhận request nhưng ghi vào sai database hoặc trả lỗi thiếu tham số. Dùng upstream proxy không kèm URI thay thế để giữ nguyên request URI khi phù hợp.

## 5. Các nguyên tắc reverse proxy HTTP

Một proxy InfluxDB cần xử lý đúng các đặc điểm sau:

1. **Method:** giữ GET, POST, HEAD và DELETE/PATCH khi API cần; không đổi POST write thành GET.
2. **Path:** không xóa prefix hoặc thêm slash ngoài ý muốn.
3. **Query string:** giữ nguyên đầy đủ tham số.
4. **Body:** chuyển toàn bộ Line Protocol, Flux, SQL hoặc InfluxQL request body.
5. **Content-Type:** không đổi media type của query/write.
6. **Content-Encoding:** giữ header gzip nếu client nén Line Protocol.
7. **Authorization:** chuyển header Authorization nguyên vẹn tới InfluxDB.
8. **Host và forwarded headers:** chuyển Host phù hợp và ghi nhận scheme/client IP.
9. **Status code:** giữ mã lỗi 4xx/5xx để client phân biệt lỗi auth, dữ liệu và backend.
10. **Response streaming:** cho phép query response lớn truyền dần nếu workload cần.

Không cache request ghi, query có dữ liệu động, response chứa credential hoặc endpoint quản trị. Một HTTP cache ở trước InfluxDB có thể trả dữ liệu cũ, làm sai nhận định về độ trễ và freshness.

## 6. Ví dụ NGINX cho InfluxDB 3 Enterprise

Ví dụ sau minh họa hai pool riêng. Các địa chỉ backend và certificate là ví dụ; thay bằng hostname/IP thật của cluster.

~~~nginx
upstream influxdb_ingesters {
    least_conn;
    server 10.20.1.11:8181 max_fails=3 fail_timeout=10s;
    server 10.20.1.12:8181 max_fails=3 fail_timeout=10s;
    keepalive 64;
}

upstream influxdb_queriers {
    least_conn;
    server 10.20.2.11:8181 max_fails=3 fail_timeout=10s;
    server 10.20.2.12:8181 max_fails=3 fail_timeout=10s;
    keepalive 64;
}

server {
    listen 443 ssl;
    server_name influx.example.internal;

    ssl_certificate     /etc/nginx/tls/influx.crt;
    ssl_certificate_key /etc/nginx/tls/influx.key;

    client_max_body_size 64m;

    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";

    proxy_connect_timeout 3s;
    proxy_send_timeout 300s;
    proxy_read_timeout 300s;

    location = /api/v3/write_lp {
        proxy_pass http://influxdb_ingesters;
        proxy_request_buffering off;
    }

    location = /api/v2/write {
        proxy_pass http://influxdb_ingesters;
        proxy_request_buffering off;
    }

    location = /api/v3/query_sql {
        proxy_pass http://influxdb_queriers;
        proxy_buffering off;
    }

    location = /api/v3/query_influxql {
        proxy_pass http://influxdb_queriers;
        proxy_buffering off;
    }

    location / {
        return 404;
    }
}
~~~

Các điểm cần hiểu:
- `least_conn` phân phối request tới backend đang có ít kết nối hơn; phù hợp khi query có thời lượng rất khác nhau, nhưng không đảm bảo cân bằng chính xác theo CPU hay bytes.
- `max_fails` và `fail_timeout` trong NGINX Open Source là cơ chế passive failure handling; chúng không thay thế active readiness probes.
- `proxy_request_buffering off` cho phép stream body tới backend. Khi body đã được gửi, proxy không thể tùy tiện chuyển request đó sang node khác nếu upstream lỗi.
- `proxy_buffering off` trên query location giúp response được chuyển tiếp dần; đo tác động tới client và NGINX worker trước khi bật rộng.
- `client_max_body_size` phải khớp batch size tối đa của Telegraf/SDK và giới hạn API; 64 MB chỉ là ví dụ.
- `proxy_read_timeout` là thời gian chờ giữa các lần đọc dữ liệu upstream, không phải giới hạn tổng thời gian query. Chọn theo query SLA và streaming behavior.

Trong production, route các compatibility paths mà ứng dụng thực sự sử dụng; bổ sung location cho endpoint quản trị theo network ACL riêng. Không để default route vô tình chuyển tất cả API quản trị vào query pool.

## 7. Cân bằng tải: chọn thuật toán theo workload

| Thuật toán | Cách phân phối | Phù hợp khi | Hạn chế |
| --- | --- | --- | --- |
| Round robin | Luân phiên backend | Node đồng cấu hình, request có chi phí gần nhau | Query nặng và nhẹ không có cùng chi phí |
| Least connections | Chọn backend ít kết nối đang mở | Query chạy lâu, kết nối có thời gian khác nhau | Số kết nối không phản ánh chính xác CPU hoặc dung lượng query |
| Weighted round robin | Backend có trọng số nhận nhiều/ít request hơn | Node khác cấu hình hoặc capacity | Trọng số tĩnh không tự thích nghi với tải biến động |
| Least requests / EWMA | Dựa vào request đang chạy hoặc latency quan sát | Proxy hỗ trợ và workload biến động | Cần đo và hiệu chỉnh; không có ở mọi proxy |
| Consistent hash | Dựa trên key như tenant hoặc client | Cần locality/cache hoặc affinity có chủ đích | Một số key có thể tạo hotspot; node thay đổi làm remap |

Khuyến nghị thực tế:
- Bắt đầu round robin cho node đồng cấu hình và request tương đối đồng đều.
- Dùng least connections cho pool query khi một số query chạy lâu.
- Dùng weighted routing nếu node có capacity khác nhau và đã đo throughput thực.
- Không dùng source-IP affinity chỉ vì dễ cấu hình; nhiều agent sau NAT có thể dồn vào một node.
- Chỉ bật sticky session nếu ứng dụng hoặc tính năng cụ thể yêu cầu. API write/query InfluxDB thông thường được xác thực bằng token và không cần sticky session mặc định.

Với Enterprise 3, cân bằng tải phải giữ đúng role. Một querier không trở thành ingester chỉ vì proxy gửi write tới đó.

## 8. Cấu hình HAProxy và active health check

HAProxy có thể thực hiện active HTTP health checks. Ví dụ cho InfluxDB 2.x dùng readiness endpoint:

~~~haproxy
frontend influxdb_https
    bind :443 ssl crt /etc/haproxy/certs/influx.pem
    mode http
    default_backend influxdb_v2_nodes

backend influxdb_v2_nodes
    mode http
    balance leastconn
    option httpchk
    http-check send meth GET uri /ready ver HTTP/1.1 hdr Host influx.internal
    http-check expect status 200

    default-server inter 2s fall 3 rise 2
    server influx-v2-a 10.30.1.11:8086 check
    server influx-v2-b 10.30.1.12:8086 check
~~~

`/ready` của InfluxDB OSS 2.x trả 200 khi instance sẵn sàng và 503 khi đang startup hoặc shutdown. Nếu phiên bản/cấu hình triển khai có yêu cầu auth cho chi tiết health, kiểm tra behavior thực tế và dùng probe credential phù hợp.

Ví dụ InfluxDB 1.x dùng `/ping` mặc định trả 204:

~~~haproxy
backend influxdb_enterprise_v1_data
    mode http
    balance roundrobin
    option httpchk GET /ping
    http-check expect status 204

    default-server inter 2s fall 3 rise 2
    server data-a 10.40.1.11:8086 check
    server data-b 10.40.1.12:8086 check
~~~

Nếu cloud load balancer chỉ chấp nhận HTTP 200, InfluxDB 1.x/Enterprise v1 hỗ trợ `/ping?verbose=true` để trả 200. Kiểm tra yêu cầu của provider trước khi đổi health path.

InfluxDB 3 Core/Enterprise mặc định yêu cầu authentication cho `/health`. Ví dụ khai báo health check HAProxy về mặt ý tưởng:

~~~haproxy
backend influxdb3_ingesters
    mode http
    balance leastconn
    option httpchk
    http-check send meth GET uri /health ver HTTP/1.1 hdr Host influx.internal hdr Authorization "Bearer HEALTH_CHECK_TOKEN"
    http-check expect status 200

    default-server inter 2s fall 3 rise 2
    server ingest-a 10.50.1.11:8181 check
    server ingest-b 10.50.1.12:8181 check
~~~

Cú pháp chi tiết của `http-check send` phụ thuộc phiên bản HAProxy; xác minh bằng `haproxy -c` trước khi reload. Thay `HEALTH_CHECK_TOKEN` bằng credential lấy từ secret store. Bảo vệ file cấu hình khỏi người dùng không có quyền; không dùng admin token dùng chung với ứng dụng. Token dạng database-scoped có thể không đủ quyền gọi health endpoint trong Enterprise, vì vậy phải kiểm tra endpoint bằng đúng loại token được hỗ trợ.

Tạo backend riêng tương tự cho query nodes. Không đưa compactor vào các backend client.

## 9. Health endpoint theo từng thế hệ

Tên endpoint và status code khác nhau; không cấu hình probe theo thói quen của phiên bản khác.

| Phiên bản | Endpoint | Kết quả thành công | Ý nghĩa và lưu ý |
| --- | --- | --- | --- |
| InfluxDB 1.x / Enterprise v1 | `GET /ping` | 204 mặc định | Xác nhận server phản hồi; có thể dùng HEAD; `?verbose=true` trả 200 |
| InfluxDB 1.x / Enterprise v1 | `GET /health` | 200 khỏe, 503 không khỏe theo API health | Có thông tin trạng thái JSON; kiểm tra behavior của bản cụ thể |
| InfluxDB OSS 2.x | `GET /ping` | 204 | Uptime/status và version header; không thay thế readiness |
| InfluxDB OSS 2.x | `GET /health` | 200 khỏe, 503 không khỏe | JSON gồm status/checks; 2.10+ có health-auth-mode |
| InfluxDB OSS 2.x | `GET /ready` | 200 ready, 503 starting/shutting down | Phù hợp readiness ở startup/shutdown |
| InfluxDB 3 Core/Enterprise | `GET /health` | 200 OK; 401/403 nếu auth/permission sai; 500 khi unavailable | Kiểm tra service đang chạy; auth yêu cầu mặc định |
| InfluxDB 3 Core/Enterprise | `GET /ping` | 200 với thông tin server | Dùng GET; HEAD trả 404; endpoint trả version/build, không phải readiness |

### 9.1. InfluxDB 1.x

`/ping` trả 204 No Content mặc định. Tham số `verbose=true` đổi status sang 200 và trả thêm chi tiết; tài liệu chỉ rõ tùy chọn này cần cho Google Cloud Load Balancing health checks.

Probe liveness đơn giản:

~~~bash
curl -sS -o /dev/null -w "%{http_code}\n" \
  http://127.0.0.1:8086/ping
~~~

Kỳ vọng là 204. Nếu dùng health check yêu cầu 200:

~~~bash
curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://127.0.0.1:8086/ping?verbose=true"
~~~

InfluxDB OSS 1.13 không hỗ trợ clustering. Enterprise v1 có data/meta cluster và external load balancer. Không trộn OSS node độc lập vào pool Enterprise data nodes.

### 9.2. InfluxDB OSS 2.x

`/ping` kiểm tra availability và trả 204. `/ready` kiểm tra instance đã sẵn sàng sau startup hay chưa; trả 503 trong lúc startup hoặc shutdown. `/health` cung cấp các health checks và trả 503 nếu instance unhealthy.

Ví dụ readiness probe:

~~~bash
curl -sS -i http://127.0.0.1:8086/ready
~~~

Ví dụ xem health details:

~~~bash
curl -sS http://127.0.0.1:8086/health \
  -H "Authorization: Token $INFLUX_HEALTH_TOKEN"
~~~

Từ OSS 2.10, `health-auth-mode` điều khiển việc ẩn check messages, measure groups, version và commit với caller không có operator permission. Cấu hình này không đổi HTTP status code. Vì thế proxy có thể dựa vào status code để kiểm tra, trong khi nhóm vận hành cần credential đủ quyền để đọc chi tiết lỗi.

### 9.3. InfluxDB 3 Core và Enterprise

`/health` trả `OK` khi service đang chạy; endpoint này yêu cầu authentication mặc định. `/ping` trả version/build trong header và JSON body, nhưng phải dùng GET; HEAD trả 404.

Ví dụ kiểm tra health của Core:

~~~bash
curl -i https://influxdb-node:8181/health \
  -H "Authorization: Bearer $INFLUX_HEALTH_TOKEN"
~~~

Ví dụ kiểm tra build/version:

~~~bash
curl -i https://influxdb-node:8181/ping \
  -H "Authorization: Bearer $INFLUX_HEALTH_TOKEN"
~~~

Không dùng `/ping` làm readiness nếu mục tiêu là biết node có xử lý được query/write không. Nó chủ yếu cung cấp thông tin server. Với Enterprise, kiểm tra từng node theo vai trò và bổ sung synthetic query/write để xác nhận đường đi tới shared object store.

## 10. Readiness thực tế cần kiểm tra những gì?

Một HTTP 200 không nhất thiết chứng minh node có thể phục vụ workload của ứng dụng. Thiết kế readiness theo nhiều tầng:

| Tầng | Kiểm tra | Ví dụ |
| --- | --- | --- |
| Process | Tiến trình phản hồi | `/ping` hoặc `/health` |
| Startup | Đã hoàn thành recovery và startup gates | `/ready` trên OSS 2.x |
| Role | Node có đúng mode cho pool không? | Ingester nhận write; querier nhận query |
| Dependency | Storage, metadata và cluster communication sẵn sàng | Query smoke test đọc một table nhỏ |
| Application | Token, route và API mà client dùng thực sự hoạt động | Gửi write test và query lại dữ liệu |
| Capacity | Node chưa bị quá tải đến mức không thể nhận thêm request | Queue, latency, memory và concurrency |

Không đưa node vào pool chỉ vì TCP port mở. TCP connect chỉ chứng minh socket đang accept connection; nó không xác minh auth, object storage, query engine hay role.

### 10.1. Synthetic query check

Với query pool, có thể chạy định kỳ một query rất nhỏ tới database/table probe đã chuẩn bị:

~~~sql
SELECT COUNT(*)
FROM readiness_probe
WHERE time >= now() - INTERVAL '5 minutes'
~~~

Nếu table chưa có dữ liệu, query vẫn có thể thành công và trả 0; mục tiêu là xác minh query path và storage access. Đừng chạy query scan lớn trong mỗi health check vì probe có thể tự tạo tải khi hệ thống đang quá tải.

### 10.2. Synthetic write check

Với write pool, có thể gửi một điểm probe vào database riêng, dùng measurement và tag ổn định, timestamp có kiểm soát. Sau đó query lại để xác minh end-to-end.

Không tạo một point mới mỗi giây với tag ngẫu nhiên trong database production; điều đó có thể tăng cardinality và làm nhiễu dữ liệu. Dùng database probe riêng, retention ngắn và dọn dữ liệu theo lịch.

### 10.3. Tránh health-check storm

Nếu có hàng trăm proxy/agent cùng probe mỗi 1 giây, health endpoint có thể tạo tải không cần thiết. Chọn interval phù hợp, jitter thời điểm probe và tránh probe sâu quá thường xuyên.

Một cấu hình khởi đầu thường gặp:
- Probe HTTP nhẹ mỗi 2–5 giây.
- Đánh dấu unhealthy sau 2–3 lần thất bại liên tiếp.
- Chỉ đưa node trở lại sau 2–3 lần thành công liên tiếp.
- Synthetic query/write sâu chạy ít thường xuyên hơn, ví dụ mỗi 30–60 giây tùy SLA.

Đây là giá trị minh họa. Đo thời gian phát hiện lỗi, thời gian phục hồi và tải probe trong môi trường thật.

## 11. TLS, authentication và giới hạn mạng

Reverse proxy thường kết thúc TLS ở cổng public/internal endpoint. Có thể dùng TLS tiếp tục tới backend để bảo vệ traffic trong mạng nội bộ.

Các nguyên tắc:
- Chỉ mở cổng backend cho proxy, health monitor và thành phần cluster cần thiết.
- Dùng certificate có SAN khớp hostname backend.
- Không tắt certificate verification để xử lý lỗi upstream.
- Giữ header Authorization khi proxy chuyển request.
- Không ghi Authorization hoặc token vào access log.
- Tách token của Telegraf, Grafana, query service và health monitor.
- Health endpoint không nên mở công khai chỉ vì nó không trả dữ liệu time-series.
- Với InfluxDB Enterprise v1, có thể dùng HTTPS/mTLS theo khả năng phiên bản và cấu hình data/meta nodes.
- Với InfluxDB 3 Enterprise, token và RBAC cần phù hợp endpoint và vai trò; không dùng admin token cho mọi ứng dụng.

Ví dụ các header cần chuyển tiếp trong NGINX:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header Authorization $http_authorization;
~~~

NGINX thường chuyển tiếp request headers mặc định; dòng Authorization ở trên giúp thể hiện rõ yêu cầu. Không tạo header Authorization mới bằng cách ghép token trong cấu hình proxy nếu client đã gửi token của chính nó.

Nếu TLS được terminate ở proxy, giới hạn đường mạng từ proxy tới InfluxDB. Nếu threat model yêu cầu mã hóa end-to-end, cấu hình HTTPS giữa proxy và backend và xác minh chứng chỉ upstream.

## 12. Timeout, body size và streaming

Các timeout phải dựa trên workload thực tế:

- **Connect timeout:** thời gian thiết lập TCP/TLS tới backend.
- **Send timeout:** thời gian proxy gửi request body tới backend.
- **Read timeout:** khoảng thời gian proxy chờ dữ liệu tiếp theo từ backend.
- **Client timeout:** thời gian client chờ response.
- **Query timeout:** giới hạn thực thi ở server hoặc API nếu có cấu hình.

Nếu proxy read timeout ngắn hơn query hợp lệ, client sẽ nhận 504 dù InfluxDB vẫn đang thực thi. Nếu timeout quá dài, kết nối bị treo có thể chiếm tài nguyên proxy. Đặt timeout theo nhóm workload: dashboard tương tác, truy vấn báo cáo dài và write batch không nhất thiết cùng một giá trị.

### 12.1. Request body lớn

Telegraf có thể gom nhiều điểm thành một batch. Nếu proxy giới hạn body thấp hơn batch size, request bị từ chối trước khi đến InfluxDB.

- Đo kích thước batch p95 và maximum.
- Đặt `client_max_body_size` hoặc giới hạn tương đương cao hơn mức hợp lệ.
- Bảo đảm giới hạn này không mở đường cho request quá lớn không kiểm soát.
- Theo dõi 413 Request Entity Too Large.
- Giữ Content-Encoding nếu client gửi gzip.

### 12.2. Query response lớn

Query có thể trả nhiều dòng hoặc stream trong thời gian dài. Proxy buffering có thể làm tăng độ trễ trước khi client thấy dữ liệu và tiêu thụ disk tạm.

Tùy API/client:
- Bật streaming response khi phù hợp.
- Cân nhắc tắt response buffering ở query location.
- Đặt read timeout đủ dài cho query hợp lệ.
- Giới hạn concurrency và output size ở tầng query/server.
- Không để một báo cáo lịch sử lớn làm cạn connection pool của dashboard.

### 12.3. Request buffering và retry

Tắt request buffering có thể giảm disk staging và truyền body ngay tới backend. Tuy nhiên, khi proxy đã gửi một phần body, nó thường không thể phát lại an toàn sang node khác nếu upstream mất kết nối.

Với write API, không bật cơ chế retry non-idempotent một cách tùy tiện. Phải hiểu server có thể đã ghi dữ liệu nhưng response bị mất; retry không kiểm soát có thể tạo dữ liệu lặp hoặc thay đổi giá trị.

## 13. Retry và tính idempotent của write

Client, proxy và load balancer có thể gặp timeout sau khi backend đã nhận request. Không biết response đã tới client hay chưa không đồng nghĩa write thất bại.

Nguyên tắc retry:
- Không retry 400, 401 hoặc 403; sửa payload hoặc quyền.
- Với 429, tôn trọng Retry-After nếu có và dùng exponential backoff có jitter.
- Với 502/503/504 hoặc lỗi kết nối, retry có giới hạn khi operation an toàn.
- Query đọc thường có thể retry, nhưng phải tính chi phí và tải lặp.
- Write chỉ retry khi có thiết kế idempotency phù hợp và client kiểm soát được timestamp/identity của điểm.
- Không retry vô hạn khi cả pool đang unhealthy.

Trong InfluxDB, point identity dựa trên measurement, tag set và timestamp. Gửi lại đúng cùng point identity thường cập nhật/ghép field theo semantics ghi của engine. Nếu mỗi lần retry tạo timestamp mới, request có thể tạo point mới và làm dữ liệu đếm đôi.

Với sự kiện, cần giữ event time hoặc sequence ổn định từ nguồn. Nếu dùng event ID làm tag, cân nhắc cardinality và schema; có thể dùng field để lưu mã sự kiện nếu truy vấn và yêu cầu dedup cho phép. Proxy không thể tự suy ra hai request là cùng một sự kiện.

## 14. Connection pooling và keep-alive

HTTP keep-alive giảm chi phí TCP/TLS handshake và giúp client gửi nhiều batch qua kết nối tái sử dụng.

Cần:
- Bật keep-alive giữa proxy và backend.
- Cấu hình số connection phù hợp với concurrency.
- Theo dõi connection limit và file descriptor.
- Tránh mở một connection mới cho mỗi point.
- Đặt idle timeout của proxy/client/backend tương thích.
- Khi backend bị drain, ngừng cấp connection mới và cho request đang chạy hoàn tất trong thời hạn.

Đối với query dài, least connections có thể giúp tránh dồn các query đang chạy vào một node. Đối với write batch ngắn, round robin có thể đủ tốt nếu các ingester có capacity tương đương.

Không đặt keep-alive quá cao mà bỏ qua giới hạn file descriptor hoặc memory. Quan sát active connections, connection errors và request queue trước khi tăng giới hạn.

## 15. Draining node trước bảo trì và rolling deployment

Một lần nâng cấp hoặc thay node không nên làm request đang chạy bị cắt đột ngột.

Trình tự drain tham khảo:

1. Đánh dấu node không nhận request mới trong load balancer.
2. Chờ connection/request đang chạy hoàn tất trong drain timeout.
3. Xác nhận write queue và client retry không bị dồn bất thường.
4. Dừng hoặc nâng cấp node theo runbook của phiên bản.
5. Khởi động node và đợi readiness pass.
6. Chạy smoke test đúng role.
7. Đưa node trở lại pool với slow start hoặc trọng số thấp ban đầu.
8. Theo dõi latency, error rate và throughput trước khi tăng traffic.

Với Enterprise v1, quy trình nâng cấp rolling có thể cần ngừng route traffic tới data node, restart, chờ hinted handoff queue xử lý dữ liệu bị bỏ lỡ rồi mới nâng cấp node kế tiếp. Không drain đồng thời tất cả data nodes.

Với Enterprise 3, nâng cấp từng node theo đúng hướng dẫn storage engine/version. Không thay đổi node role hoặc compactor assignment tùy ý trong lúc cluster đang phục vụ workload.

## 16. Theo dõi proxy và backend

Cần quan sát cả lớp proxy lẫn InfluxDB. Chỉ theo dõi backend CPU không đủ để phát hiện lỗi routing, TLS hoặc timeout ở proxy.

| Nhóm metric | Chỉ số cần theo dõi | Dấu hiệu bất thường |
| --- | --- | --- |
| Proxy traffic | Request rate, bytes in/out, status code | 4xx/5xx tăng đột ngột |
| Upstream | Connect time, response time, retry count | 502/503/504 hoặc connect timeout |
| Backend health | Healthy/unhealthy count, flapping | Backend liên tục bị loại/đưa lại |
| Connection | Active/idle connections, queue | Connection pool cạn hoặc backlog tăng |
| InfluxDB write | Write rate, write errors, batch latency | Telegraf retry tăng, write latency cao |
| InfluxDB query | Query rate, p95/p99, timeout, memory | Query chậm hoặc bị từ chối |
| Enterprise roles | Ingest/query node availability | Một pool mất quorum capacity |
| Storage dependency | Object-store latency/errors | Health process pass nhưng query/write fail |
| Capacity | CPU, RAM, disk, network | Một node thành hotspot |

Log nên ghi timestamp, request ID/correlation ID, client address đã chuẩn hóa, upstream node, request path/method, status code, request time, upstream connect/header/response time và bytes gửi/nhận.

Không ghi query string đầy đủ nếu nó có thể chứa dữ liệu nhạy cảm, cũng không ghi Authorization header hoặc token. Có thể che các tham số nhạy cảm và chỉ log path.

## 17. Các tình huống lỗi và cách phân tích

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Client nhận 502 | Backend reset connection, proxy không kết nối được | Kiểm tra upstream connect error, backend log và network |
| Client nhận 503 | Không còn backend healthy hoặc readiness fail | Kiểm tra health check path, status code và pool membership |
| Client nhận 504 | Query vượt proxy read timeout hoặc backend không trả dữ liệu kịp | So sánh client timeout, proxy timeout và server query duration |
| Write trả 413 | Proxy body limit thấp hơn batch | Đo batch size và điều chỉnh giới hạn |
| Write trả 401/403 | Token bị mất hoặc không có quyền | Kiểm tra Authorization forwarding và permission |
| Query chỉ thấy một phần dữ liệu | Load balancer gửi query tới node độc lập hoặc sai cluster | Xác minh shared cluster/object store và topology |
| Node liên tục flapping | Probe quá nhạy, timeout ngắn hoặc startup chưa xong | Tăng fall/rise threshold hợp lý, dùng readiness thay liveness |
| Query pool khỏe nhưng query fail | Object store, catalog hoặc query engine gặp lỗi | Synthetic query và backend logs |
| Write pool khỏe nhưng dữ liệu không xuất hiện | Client gửi sai endpoint, database hoặc precision | Kiểm tra path, query string, precision và response body |
| Một node quá tải | Thuật toán không phù hợp, weight sai hoặc request nặng dồn node | So sánh per-node latency, CPU, connection và request size |

Nếu mọi backend đều unhealthy, không tiếp tục retry vô hạn vào cùng pool. Dùng circuit breaker hoặc client backoff để giảm áp lực, đồng thời phát cảnh báo rõ ràng.

## 18. Quy trình triển khai từng bước

**Bước 1 — Xác định topology**
- Ghi version, edition, storage engine và node role.
- Xác định backend nào được phép nhận write/query.
- Xác định API path mà Telegraf, SDK, Grafana và ứng dụng đang sử dụng.

**Bước 2 — Chốt readiness contract**
- Chọn endpoint đúng version.
- Xác định status code được xem là healthy/ready.
- Cấp probe credential nếu endpoint yêu cầu.
- Thêm synthetic query/write cho dependency quan trọng.

**Bước 3 — Cấu hình proxy**
- Thiết lập TLS certificate và upstream TLS nếu cần.
- Giữ nguyên method/path/query/body/header.
- Đặt body size, timeout, keep-alive và buffering theo workload.
- Tạo pool riêng cho write/query nếu cluster có role tách biệt.

**Bước 4 — Kiểm thử failover**
- Tạm ngừng một backend trong môi trường test.
- Xác nhận health checker loại đúng node.
- Gửi write/query tới pool còn lại.
- Khởi động lại backend và xác nhận chỉ đưa node trở lại sau readiness pass.

**Bước 5 — Kiểm thử tải và giới hạn**
- Tăng dần concurrent writers và queries.
- Theo dõi proxy queue, upstream latency, CPU, memory và object-store.
- Kiểm tra request lớn, query dài và client retry.
- Đặt ngưỡng cảnh báo theo baseline.

**Bước 6 — Vận hành**
- Lưu cấu hình proxy trong version control có kiểm soát.
- Quản lý token/certificate bằng secret manager.
- Diễn tập drain, failover và rollback.
- Rà soát lại topology khi tăng số node hoặc đổi version.

## 19. Bài thực hành có đáp án

**Bài 1 — OSS và load balancing.** Có hai InfluxDB OSS 2.x độc lập, cùng được thêm vào round-robin pool. Vì sao query có thể thiếu dữ liệu vừa ghi?

**Đáp án:** Hai instance có storage/state riêng. Write có thể vào node A trong khi query được gửi tới node B. Reverse proxy không đồng bộ dữ liệu giữa các instance.

**Bài 2 — InfluxDB 1.x.** Health checker chỉ chấp nhận HTTP 200 nhưng `/ping` mặc định trả 204. Cách xử lý là gì?

**Đáp án:** Dùng `/ping?verbose=true` nếu provider cần HTTP 200, hoặc cấu hình checker chấp nhận 204. Không đánh dấu backend hỏng chỉ vì checker mong status sai.

**Bài 3 — InfluxDB 2.x.** Khi server đang khởi động, endpoint nào phù hợp để xác định node có thể nhận traffic?

**Đáp án:** `/ready`. Endpoint này trả 503 khi đang startup/shutdown và 200 khi ready; `/ping` chỉ kiểm tra availability.

**Bài 4 — InfluxDB 3 Enterprise.** Có hai ingester và hai querier. Nên tạo pool thế nào?

**Đáp án:** Một write pool gồm hai ingester và một query pool gồm hai querier. Không gửi write tới querier-only node.

**Bài 5 — Compactor.** Có nên đưa compactor vào query pool để tăng số backend không?

**Đáp án:** Không. Compactor xử lý compaction nền, không phải client query node. Theo dõi và mở rộng theo hướng dẫn role riêng.

**Bài 6 — Retry.** Client timeout sau khi POST write. Có nên gửi lại batch với timestamp mới không?

**Đáp án:** Không. Nếu server đã ghi batch trước khi response bị mất, timestamp mới sẽ tạo point khác. Giữ identity/timestamp ổn định và retry có giới hạn.

**Bài 7 — 504.** Query hoàn tất trong 90 giây nhưng proxy read timeout là 30 giây. Người dùng thấy gì?

**Đáp án:** Proxy có thể trả 504 trước khi server hoàn tất. Điều chỉnh timeout theo query SLA hoặc giới hạn query để phù hợp.

**Bài 8 — Readiness.** `/health` InfluxDB 3 trả 200 nhưng query smoke test lỗi object store. Có nên đưa node vào query pool không?

**Đáp án:** Chưa. `/health` xác nhận service đang chạy; cần kiểm tra dependency/query path trước khi xem node sẵn sàng cho workload thực.

**Bài 9 — NGINX.** `max_fails` và `fail_timeout` trong NGINX Open Source có tương đương active health check không?

**Đáp án:** Không. Đây là passive failure handling dựa trên lỗi khi proxy request. Active readiness cần health checker riêng hoặc sản phẩm hỗ trợ active checks.

**Bài 10 — Drain.** Trước khi nâng cấp một data node Enterprise v1, cần làm gì với load balancer?

**Đáp án:** Ngừng gửi request mới tới node, chờ request đang chạy, restart/nâng cấp, xác minh node và hinted handoff đã xử lý rồi mới đưa lại vào pool.

## 20. Checklist production

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Product | Đã xác định OSS/Enterprise/Core/Clustered và version? | Không nhầm mô hình HA |
| Topology | Backend có chung cluster/storage đúng cách? | Không cân bằng giữa instance độc lập |
| Role routing | Write/query vào đúng role? | Ingester và querier pool riêng khi cần |
| Compactor | Node compactor nằm ngoài client pool? | Có monitoring riêng |
| Health endpoint | Path và status code đúng phiên bản? | Probe pass khi node thực sự phù hợp |
| Auth | Health probe có quyền phù hợp? | Không dùng token quản trị chia sẻ |
| Readiness | Có startup/readiness và synthetic checks? | Không dựa riêng TCP connect |
| Fail threshold | Có fall/rise và interval phù hợp? | Không flapping |
| TLS | TLS client-to-proxy và upstream theo yêu cầu? | Certificate được xác minh |
| HTTP forwarding | Method/path/query/body/header được giữ? | API compatibility không bị phá |
| Body size | Batch size phù hợp proxy limit? | Không có 413 ngoài dự kiến |
| Timeout | Proxy/client/query timeout nhất quán? | Không 504 giả |
| Streaming | Query response lớn được xử lý phù hợp? | Không buffer quá mức |
| Retry | Write retry có idempotency và backoff? | Không tạo dữ liệu trùng do timestamp mới |
| Connection | Keep-alive và pool capacity phù hợp? | Không cạn socket/file descriptor |
| Drain | Có quy trình bảo trì/rolling upgrade? | Request đang chạy được xử lý |
| Observability | Có proxy metrics và per-node metrics? | Tìm được upstream gây lỗi |
| Security | Log không chứa token/query nhạy cảm? | Credential được redacted |
| Failover drill | Đã thử backend down và recover? | Có bằng chứng failover hoạt động |
| Runbook | Có rollback và người chịu trách nhiệm? | Khôi phục dịch vụ có thể lặp lại |

## 21. Tài liệu chính thức để tra cứu

1. [InfluxDB 1 OSS — High availability](https://docs.influxdata.com/influxdb/v1/high_availability/) — OSS 1.13 không hỗ trợ clustering.
2. [InfluxDB Enterprise v1 — Install data nodes](https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation/data_node_installation/) — tối thiểu hai data nodes và yêu cầu external load balancer tới port 8086.
3. [InfluxDB 1.x — System information](https://docs.influxdata.com/influxdb/v1/api/system-information/) — ping endpoint, 204 mặc định và verbose mode.
4. [InfluxDB OSS 2.x — Health](https://docs.influxdata.com/influxdb/v2/api/health/) — health endpoint và status 200/503.
5. [InfluxDB OSS 2.x — Ready](https://docs.influxdata.com/influxdb/v2/api/ready/) — readiness 200/503 trong startup/shutdown.
6. [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/) — health, ping, authentication và GET/HEAD behavior.
7. [InfluxDB 3 Enterprise — Multi-node cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/) — ingest/query/compactor topology và hướng định tuyến client.
8. [InfluxDB 3 Enterprise — Configure specialized cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/) — node modes, scale ingest/query và monitoring.
9. [InfluxDB 3 Clustered — Customize cluster scale](https://docs.influxdata.com/influxdb3/clustered/install/customize-cluster/scale/) — router, ingester, querier, compactor và GC scale.
10. [InfluxDB 3 Core — All API endpoints](https://docs.influxdata.com/influxdb3/core/api/all-endpoints/) — v1/v2 compatibility và native v3 API paths.

> **Nguyên tắc vận hành:** proxy phải giữ nguyên hợp đồng HTTP của InfluxDB; load balancer chỉ gửi request tới node đúng vai trò và đang sẵn sàng; health check phải đúng endpoint/version; failover cần được diễn tập. Một endpoint ổn định chỉ hữu ích khi topology phía sau thực sự có dữ liệu nhất quán và năng lực phục vụ request được kiểm chứng.
