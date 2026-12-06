# Liên kết log, metric và trace; kiểm tra mô-đun truy vết được hỗ trợ

## 1. Vì sao cần kết hợp log, metric và trace?

Trong module **NETWORK_PROXY_NGINX**, Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Các phần mở rộng còn có cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Khi hệ thống có nhiều lớp proxy và backend, cần quan sát cả tình trạng tổng thể lẫn hành trình của từng request.

Ba tín hiệu quan sát thường dùng là:

- **Logs:** ghi lại sự kiện cụ thể, request nào xảy ra, status nào được trả và thông tin lỗi nào xuất hiện.
- **Metrics:** số liệu tổng hợp theo thời gian như request rate, tỷ lệ lỗi, latency, connection, CPU và memory.
- **Traces:** mô tả hành trình của một request qua nhiều service bằng các span có quan hệ cha/con và thời gian riêng.

```text
Client
  |
  v
Edge NGINX
  | access/error logs
  | request metrics
  | OpenTelemetry span
  |
  v
Gateway NGINX
  | access/error logs
  | upstream metrics
  | OpenTelemetry span
  |
  v
Application
  | application logs
  | application metrics
  | child spans
  |
  v
Database / internal services
  | dependency metrics and spans

        +----------------------+
        | OpenTelemetry        |
        | Collector            |
        +----------------------+
          ^        ^        ^
          |        |        |
        traces   metrics   logs
          |        |        |
          +--------+--------+
                   |
             Observability
                Backend
```

Mỗi tín hiệu trả lời một nhóm câu hỏi khác nhau. Metric cho thấy tỷ lệ 5xx tăng, log giúp tìm request cụ thể và nguyên nhân, trace chỉ ra hop nào chiếm phần lớn thời gian. Kết hợp chúng giúp chuyển từ cảnh báo tổng thể sang điều tra một request cụ thể.

Bài học tập trung vào ba phần: thiết kế schema log và correlation ID, thu thập metrics của Nginx, và bật distributed tracing bằng mô-đun OpenTelemetry được NGINX hỗ trợ. Phần kiểm tra module giúp xác định package có sẵn, phiên bản tương thích, cách nạp dynamic module và cách xử lý khi binary không có module.

Sau bài học, người học có thể:

1. Phân biệt logs, metrics và distributed traces.
2. Chọn các metric quan trọng để theo dõi Nginx và upstream.
3. Cấu hình access log JSON và liên kết log bằng request ID/trace ID.
4. Phân biệt request ID với W3C trace ID, span ID và traceparent.
5. Kiểm tra module ngx_otel_module được hỗ trợ cho NGINX Open Source hoặc NGINX Plus.
6. Kiểm tra package, phiên bản, ABI, kiến trúc và đường dẫn dynamic module.
7. Cấu hình OTLP/gRPC exporter và W3C trace context propagation.
8. Chọn sampling phù hợp và tránh tạo span/attribute có cardinality cao.
9. Phân biệt tracing module với cơ chế thu thập metrics như stub_status, exporter hoặc NGINX Agent.
10. Kết hợp log, metric và trace để điều tra latency, 5xx, retry và upstream failure.
11. Dựng lab Nginx, OpenTelemetry Collector và backend để quan sát dữ liệu.
12. Thiết kế bảo mật, retention, alert và kiểm tra sức khỏe pipeline telemetry.

## 2. Ba tín hiệu quan sát bổ sung cho nhau

### 2.1. Logs ghi lại sự kiện

Log là bản ghi của một sự kiện cụ thể. Với Nginx, access log thường ghi:

- Thời điểm request hoàn tất.
- Client address và virtual host.
- Method, URI, status.
- Request time và số byte.
- Upstream address/status/timing.
- Request ID hoặc trace ID nếu được cấu hình.

Error log ghi thông tin như kết nối upstream thất bại, timeout, reset, lỗi TLS hoặc lỗi cấu hình.

Ví dụ một access log có thể cho biết request trả 502 và mất 3 giây. Error log mới có thể cho biết Nginx không kết nối được upstream. Log hữu ích khi cần điều tra một request hoặc một sự kiện cụ thể.

### 2.2. Metrics cho biết xu hướng

Metric là số liệu có timestamp, thường được tổng hợp theo khoảng thời gian. Những metric quan trọng với Nginx gồm:

| Nhóm | Metric ví dụ | Câu hỏi |
| --- | --- | --- |
| Traffic | requests/s, connections/s | Lưu lượng có tăng đột biến không? |
| Errors | 4xx/s, 5xx/s, 429/s | Có lỗi hoặc request bị giới hạn tăng không? |
| Latency | p50, p95, p99 | Người dùng đang chờ bao lâu? |
| Upstream | active/failing servers, response time | Backend nào chậm hoặc không khỏe? |
| Connections | active, reading, writing, waiting | Nginx có quá tải connection không? |
| Resources | CPU, memory, disk, network | Host/container có thiếu tài nguyên không? |
| Cache | hit ratio, miss, bypass | Cache có giảm tải backend không? |
| TLS | handshake rate/failure, certificate expiry | HTTPS có vấn đề không? |

Metrics thích hợp để tạo dashboard và alert. Chúng không giữ đầy đủ nội dung từng request; khi cần biết request nào gây lỗi, hãy chuyển sang logs hoặc traces.

### 2.3. Traces mô tả hành trình request

Một trace gồm nhiều span. Mỗi span mô tả một thao tác hoặc một đoạn xử lý trong hệ thống, có:

- Trace ID: định danh toàn bộ hành trình.
- Span ID: định danh một span.
- Parent span ID: span cha.
- Start/end time và duration.
- Status và attributes.
- Events hoặc links nếu instrumentation hỗ trợ.

Ví dụ:

```text
Trace ID: T1
|
+-- Span A: Edge NGINX (35 ms)
    |
    +-- Span B: Gateway NGINX (28 ms)
        |
        +-- Span C: Application (20 ms)
            |
            +-- Span D: Database query (12 ms)
```

Các span có quan hệ cha/con giúp xác định phần thời gian nằm ở edge, gateway, application hay dependency. Một Nginx span đơn lẻ chỉ mô tả hoạt động Nginx; để thấy span của application và database, các thành phần đó cũng phải được instrument.

### 2.4. Khi nào dùng tín hiệu nào?

| Câu hỏi | Tín hiệu nên xem đầu tiên |
| --- | --- |
| 5xx tăng trong 10 phút vừa qua? | Metrics |
| Request ID cụ thể trả 502 vì sao? | Logs và error log |
| Request mất 2 giây ở service nào? | Trace |
| Upstream nào có p99 tăng? | Metrics, sau đó trace |
| Một rule WAF hoặc rate limit vừa chặn request? | Logs và metrics |
| Cache HIT có giảm traffic backend? | Metrics và access log |
| Một request bị retry qua nhiều upstream? | Access log và trace |

Không có tín hiệu nào thay thế hoàn toàn hai tín hiệu còn lại. Dashboard metric giúp phát hiện; trace định vị tầng chậm; log cung cấp dữ kiện request và lỗi.

## 3. Mô hình dữ liệu và định danh

### 3.1. Request ID

Nginx có biến $request_id để tạo một định danh request. ID này hữu ích để nối access log giữa edge, gateway và application khi các lớp truyền cùng một header.

Ví dụ:

```nginx
proxy_set_header X-Request-ID $request_id;
add_header X-Request-ID $request_id always;
```

Request ID không phải trace ID. Nó thường định danh một lần xử lý HTTP tại edge. Một trace có thể bao gồm nhiều request, message hoặc background operation; một request cũng có thể không được lấy mẫu trace.

### 3.2. W3C trace context

W3C Trace Context định nghĩa hai header chính:

- **traceparent:** mang trace ID, parent span ID và trace flags.
- **tracestate:** mang thông tin bổ sung theo vendor.

Ví dụ dạng traceparent:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Cấu trúc gồm version, trace ID, parent ID và flags. Không tự tạo traceparent tùy ý để giả lập trace đã được instrument; dùng SDK hoặc module tracing để quản lý context và span.

### 3.3. Trace ID và span ID khác nhau

| ID | Phạm vi | Mục đích |
| --- | --- | --- |
| Request ID | Một request theo quy ước hệ thống | Tìm request trong logs |
| Trace ID | Toàn bộ distributed trace | Ghép các span trong một hành trình |
| Span ID | Một thao tác trong trace | Phân biệt từng service/hop |
| Parent span ID | Quan hệ cha/con | Tạo cây span |
| Connection serial | Một connection trong một Nginx instance | Đối chiếu một số error log |

Không đưa request ID, trace ID hoặc user ID vào metric label nếu tạo cardinality không kiểm soát. Trace ID có số lượng giá trị gần như không giới hạn; nó phù hợp để gắn vào log/trace, không phù hợp làm label metric.

### 3.4. Các thuộc tính resource

OpenTelemetry resource mô tả thực thể phát telemetry, ví dụ:

- service.name: tên dịch vụ như edge-nginx hoặc api-gateway.
- service.instance.id: định danh replica.
- deployment.environment.name: môi trường dev/staging/prod.
- service.version: phiên bản cấu hình/phần mềm.
- cloud.region hoặc host.name nếu phù hợp.

Dùng service.name nhất quán để phân biệt edge Nginx, gateway Nginx và application. Mỗi replica cần instance ID riêng để phân tích node lệch tải.

### 3.5. Cardinality và dữ liệu nhạy cảm

Không nên đưa các giá trị sau thành metric labels hoặc span attributes rộng:

- Raw URL có ID người dùng hoặc order ID.
- Query string có token.
- Authorization hoặc Cookie.
- Email, số điện thoại hoặc dữ liệu cá nhân.
- Request ID hoặc trace ID làm metric label.
- Giá trị tùy ý do client gửi.

Dùng route template như /orders/{id} thay vì /orders/12345. Với logs, có thể giữ request ID/trace ID để tìm kiếm; với metrics, ưu tiên label có tập giá trị giới hạn như route, method, status class và upstream group.

## 4. Log có cấu trúc để liên kết với trace

### 4.1. Access log JSON

Nginx hỗ trợ log_format với escape=json. Khi OTel module đã được nạp, có thể ghi request ID, trace ID và span ID:

```nginx
http {
    log_format observability_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"service":"edge-nginx",'
          '"request_id":"$request_id",'
          '"trace_id":"$otel_trace_id",'
          '"span_id":"$otel_span_id",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /var/log/nginx/observability.json observability_json;
}
```

Các biến $otel_trace_id và $otel_span_id chỉ có khi ngx_otel_module được nạp. Nếu chưa cài module, cấu hình dùng các biến này có thể khiến nginx -t thất bại vì unknown variable. Khi chưa có module, dùng log format khác chỉ ghi $request_id và các trường core.

### 4.2. Không log query string mặc định

Ví dụ dùng $uri thay vì $request_uri. $request_uri và $request có thể chứa query string; query có thể mang access token, reset token hoặc dữ liệu cá nhân.

escape=json chỉ escape ký tự JSON. Nó không redact token, cookie hay thông tin nhạy cảm. Hãy chọn trường tối thiểu, lọc dữ liệu trước khi log và bảo vệ quyền truy cập log.

### 4.3. Liên kết logs với trace

Khi log có trace_id và span_id, người vận hành có thể:

1. Tìm trace theo trace ID trong tracing backend.
2. Tìm access log có cùng trace ID.
3. Đối chiếu span ID để biết log thuộc span nào nếu application ghi span context.
4. So sánh status, upstream và latency giữa các lớp.

Request ID vẫn hữu ích để hỗ trợ client ticket hoặc correlation theo HTTP request. Có thể ghi đồng thời request ID và trace ID.

### 4.4. Error log và access log

Access log có thể ghi trace ID nếu dùng biến module. Error log mặc định không có log_format tùy biến giống access log. Để nối error log:

- Dùng timestamp và node/instance.
- Ghi request ID/trace ID trong application logs.
- Đối chiếu connection serial và remote address nếu phù hợp.
- Kiểm tra upstream address và status trong access log.
- Bật debug log trong phạm vi hẹp khi cần.

Không bật debug log vô thời hạn; log có thể rất lớn và chứa dữ liệu nhạy cảm.

## 5. Metrics của Nginx

### 5.1. Metrics không tự xuất hiện từ tracing module

ngx_otel_module tạo và xuất distributed traces qua OTLP/gRPC. Nó không thay thế một metrics exporter cho Nginx.

Metrics có thể được thu thập qua các cách:

- **stub_status:** số liệu connection/request cơ bản từ Nginx.
- **NGINX Plus API:** số liệu nâng cao về server zones và upstreams trên NGINX Plus.
- **Prometheus exporter:** đọc stub_status hoặc API và chuyển thành Prometheus metrics.
- **NGINX Agent:** thu thập metrics của NGINX Open Source/Plus và host, có thể xuất qua OpenTelemetry Collector.
- **Log-derived metrics:** pipeline log có thể tổng hợp status/latency, nhưng không thay thế metrics native cho mọi trường hợp.

Chọn nguồn metrics theo edition, module, yêu cầu và hạ tầng hiện có.

### 5.2. stub_status

Module ngx_http_stub_status_module cung cấp số liệu cơ bản. Cần kiểm tra binary có hỗ trợ module này; tùy build, có thể cần tùy chọn --with-http_stub_status_module.

Ví dụ endpoint nội bộ:

```nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

Endpoint chỉ bind loopback trong ví dụ. Nếu exporter chạy ở host/container khác, dùng mạng private và ACL phù hợp. Không expose status endpoint công khai.

Các trường thường thấy:

```text
Active connections: 291
server accepts handled requests
 16630948 16630948 31070465
Reading: 6 Writing: 179 Waiting: 106
```

- Active connections: số connection đang hoạt động.
- accepts: tổng connection đã nhận.
- handled: tổng connection đã xử lý.
- requests: tổng request đã phục vụ.
- Reading: Nginx đang đọc request header.
- Writing: Nginx đang gửi response.
- Waiting: connection keepalive đang chờ request tiếp theo.

Các bộ đếm accepts, handled và requests là số tích lũy từ khi Nginx khởi động. Muốn có rate, exporter hoặc monitoring system cần tính delta theo thời gian. stub_status không cung cấp đầy đủ latency theo route hoặc upstream.

### 5.3. NGINX Plus API

NGINX Plus có API quản trị/monitoring để lấy số liệu chi tiết về upstream groups, server zones và hoạt động HTTP. Cần bật API theo tài liệu đúng release và bảo vệ endpoint bằng mạng nội bộ/ACL.

Không nhầm NGINX Plus API với stub_status; hai cơ chế có phạm vi dữ liệu khác nhau. Không giả định endpoint API có mặt trong Nginx Open Source.

### 5.4. Prometheus exporter

Một Prometheus exporter có thể scrape stub_status hoặc NGINX Plus API rồi cung cấp endpoint metrics cho Prometheus.

Luồng điển hình:

```text
NGINX stub_status / Plus API
             |
             v
    NGINX Prometheus Exporter
             |
             v
        /metrics
             |
             v
          Prometheus
             |
             v
      Grafana / Alerting
```

Exporter là thành phần riêng, không phải ngx_otel_module. Cần pin phiên bản exporter và cấu hình nguồn dữ liệu chính xác.

### 5.5. NGINX Agent và OpenTelemetry metrics

NGINX Agent có thể thu thập metrics từ NGINX Open Source và NGINX Plus cùng host metrics như CPU, memory, disk và network. Agent có thể dùng OpenTelemetry Collector tích hợp để xuất tới NGINX One hoặc nền tảng tương thích.

Đây là một lựa chọn vận hành có thành phần quản lý riêng. Kiểm tra yêu cầu phiên bản, quyền truy cập, management plane và cấu hình collector của môi trường. Không coi Agent là tính năng mặc định được bật trong mọi Nginx binary.

### 5.6. Các metric cần tạo dashboard

| Metric | Nhóm | Cách dùng |
| --- | --- | --- |
| requests per second | Traffic | Phát hiện burst và thay đổi tải |
| status 4xx/5xx rate | Errors | Theo dõi lỗi client và server |
| p95/p99 request latency | Latency | Đánh giá trải nghiệm |
| active connections | Capacity | Phát hiện connection tăng bất thường |
| upstream response time | Backend | Tìm backend chậm |
| upstream failure count | Reliability | Phát hiện server không khỏe |
| cache hit ratio | Cache | Đánh giá hiệu quả cache |
| rate limit rejects | Security/traffic | Theo dõi 429 và burst |
| WAF blocks | Security | Theo dõi block và false positive |
| CPU/memory | Host | Phát hiện thiếu tài nguyên |
| certificate expiry | TLS | Cảnh báo chứng thư sắp hết hạn |

Metrics nên có label giới hạn như environment, service, instance, route template, method, status class và upstream group. Tránh label chứa ID hoặc giá trị tự do.

## 6. Kiểm tra mô-đun truy vết ngx_otel_module

### 6.1. Vai trò của module

**ngx_otel_module** là dynamic module cung cấp distributed tracing cho Nginx. Module hỗ trợ:

- W3C trace context propagation qua traceparent/tracestate.
- Xuất span bằng OTLP/gRPC tới OpenTelemetry Collector hoặc endpoint tương thích.
- Bật/tắt tracing theo http, server hoặc location.
- Đặt service name, span name và span attributes.
- Điều khiển sampling bằng biến Nginx.

Module này tập trung vào traces. Metrics và logs vẫn cần cấu hình nguồn thu thập riêng.

### 6.2. Phiên bản và package được hỗ trợ

Theo tài liệu NGINX:

| Edition | Package | Mốc có package dựng sẵn |
| --- | --- | --- |
| NGINX Open Source | nginx-module-otel | Từ 1.25.3 |
| NGINX Plus | nginx-plus-module-otel | Từ 1.23.4 |

Các mốc trên là mốc package được tài liệu module nêu, không có nghĩa mọi binary hoặc repository đều tự cài module. Cần xác nhận repository, OS, kiến trúc và phiên bản Nginx đang chạy.

### 6.3. Thu thập thông tin binary

Chạy:

```bash
nginx -v
nginx -V 2>&1
nginx -t
```

Ghi nhận:

- Nginx version.
- Package source/repository.
- Configure arguments.
- OS và architecture.
- Dynamic module directory.
- Phiên bản module package nếu đã cài.

Không trộn module từ repository khác với Nginx binary hiện tại nếu chưa xác nhận tương thích.

### 6.4. Kiểm tra package

Trên Debian/Ubuntu, có thể kiểm tra:

```bash
apt-cache policy nginx nginx-module-otel
dpkg -l | grep -E 'nginx|otel'
```

Trên hệ RPM:

```bash
dnf info nginx nginx-module-otel
rpm -qa | grep -E 'nginx|otel'
```

Tên package và khả năng có sẵn tùy repository. Cài module từ repository chính thức phù hợp với binary Nginx đang dùng; package có cùng nguồn phát hành thường giảm rủi ro mismatch.

### 6.5. Kiểm tra file module và dependency

Sau khi cài, xác định file .so từ package metadata hoặc module directory đã cấu hình. Ví dụ:

```bash
file /usr/lib/nginx/modules/ngx_otel_module.so
ldd /usr/lib/nginx/modules/ngx_otel_module.so
```

Đường dẫn chỉ là ví dụ. Kiểm tra file tồn tại, đúng kiến trúc và không thiếu shared library.

Không tải file .so không rõ nguồn gốc rồi nạp vào Nginx. Dynamic module chạy trong tiến trình Nginx nên cần được lấy từ nguồn tin cậy và kiểm tra tương thích.

### 6.6. Nạp module

Đặt load_module trong main context, bên ngoài events và http:

```nginx
load_module modules/ngx_otel_module.so;

events {
    worker_connections 1024;
}

http {
    # HTTP configuration
}
```

Nếu package cài file ở đường dẫn khác, dùng đúng đường dẫn thực tế. Không đặt load_module trong server hoặc location.

### 6.7. Kiểm tra directive được hỗ trợ

Các directive chính:

| Directive | Context | Mục đích |
| --- | --- | --- |
| otel_exporter | http | Endpoint và batch export |
| otel_service_name | http | Resource attribute service.name |
| otel_resource_attr | http | Resource attributes bổ sung |
| otel_trace | http/server/location | Bật/tắt trace hoặc dùng biến |
| otel_trace_context | http/server/location | Extract/inject/propagate/ignore context |
| otel_span_name | http/server/location | Đặt tên span |
| otel_span_attr | http/server/location | Thêm span attribute |

Một số directive/resource attributes xuất hiện ở phiên bản module cụ thể. Đọc tài liệu đúng version thay vì copy config mới vào module cũ.

### 6.8. Nếu module không được hỗ trợ hoặc không load được

Các lỗi thường gặp:

- unknown directive otel_exporter: module chưa được load hoặc binary không có module.
- cannot open shared object file: sai path hoặc thiếu file.
- module is not binary compatible: module được build cho Nginx binary khác.
- undefined symbol: dependency hoặc module ABI không tương thích.
- connection refused khi export: Collector không listen đúng endpoint.
- TLS verification failed: CA, hostname hoặc certificate chain sai.
- Không thấy span: tracing đang off, sampling loại request hoặc exporter chưa gửi được batch.

Không bỏ qua TLS verification hoặc ép nạp module để xử lý lỗi tương thích. Xác định nguồn gốc và version của module trước.

## 7. Cấu hình OpenTelemetry exporter

### 7.1. Endpoint OTLP/gRPC

Ví dụ cơ bản:

```nginx
http {
    otel_exporter {
        endpoint 127.0.0.1:4317;
    }

    otel_service_name edge-nginx;
}
```

Port 4317 thường được dùng cho OTLP/gRPC. Collector phải bật receiver gRPC tại địa chỉ tương ứng. Nếu Nginx và Collector ở container khác nhau, localhost của container Nginx không phải localhost của Collector; dùng DNS/service name hoặc địa chỉ mạng đúng.

### 7.2. Batch export

Có thể cấu hình:

```nginx
otel_exporter {
    endpoint 127.0.0.1:4317;
    interval 5s;
    batch_size 256;
    batch_count 2;
}
```

- interval: khoảng thời gian tối đa giữa hai lần export.
- batch_size: số span tối đa trong một batch cho mỗi worker.
- batch_count: số batch đang chờ tối đa cho mỗi worker.

Nếu span vượt giới hạn batch đang chờ, module có thể drop span. Đây là lý do phải theo dõi Collector availability, exporter queue/drop và chọn sampling hợp lý.

### 7.3. TLS tới Collector

Nếu Collector nằm trên network, bảo vệ telemetry bằng TLS:

```nginx
otel_exporter {
    endpoint https://otel-collector.internal:4317;
    trusted_certificate /etc/nginx/otel/collector-ca.pem;
}
```

Đường dẫn CA là ví dụ. Kiểm tra SAN, hostname, certificate chain và thời hạn. Không tắt xác minh TLS để chữa lỗi certificate.

Có thể thêm header xác thực theo yêu cầu Collector:

```nginx
otel_exporter {
    endpoint https://otel-collector.internal:4317;
    trusted_certificate /etc/nginx/otel/collector-ca.pem;
    header Authorization "Bearer REPLACE_WITH_SECRET";
}
```

Không commit secret vào repository công khai hoặc ghi secret vào log. Dùng secret management/environment templating được kiểm soát và giới hạn quyền đọc file cấu hình.

### 7.4. Đặt service name và resource attributes

```nginx
http {
    otel_service_name edge-nginx;
    otel_resource_attr deployment.environment.name staging;
    otel_resource_attr service.version "1.0.0";
}
```

Resource attributes mô tả dịch vụ phát trace. Dùng service.name ổn định, không dùng request ID hoặc client IP làm service name.

Directive otel_resource_attr được bổ sung từ phiên bản module 0.1.2. Nếu module đang cài cũ hơn, kiểm tra tài liệu đúng version hoặc bỏ directive này để tránh lỗi unknown directive.

### 7.5. Collector receiver

Một cấu hình Collector tối thiểu để nhận OTLP/gRPC và in trace ra log có thể có dạng:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Đây là cấu hình lab để kiểm tra luồng. Trong production, thay debug exporter bằng backend tracing đã được phê duyệt và bổ sung TLS, authentication, memory limiter, retry/queue và monitoring theo tài liệu Collector version.

## 8. Bật tracing và truyền context

### 8.1. Bật trace ở location

```nginx
location / {
    otel_trace on;
    otel_trace_context propagate;

    proxy_pass http://app_backend;
}
```

otel_trace on tạo trace span cho request trong phạm vi location. otel_trace_context propagate nhận context từ request và cập nhật context khi gửi upstream để service phía sau tiếp tục cùng trace.

### 8.2. Các chế độ context

| Giá trị | Hành vi |
| --- | --- |
| extract | Đọc trace context hiện có từ request |
| inject | Tạo context mới và ghi đè header hiện có |
| propagate | Kết hợp extract và inject để tiếp tục context rồi truyền xuống upstream |
| ignore | Bỏ qua xử lý trace context header |

Mặc định là ignore. Chọn propagate khi Nginx nằm giữa các service trong một distributed trace và cần nối context từ caller tới upstream.

Inject có thể ghi đè context đã gửi đến. Chỉ dùng khi muốn Nginx tạo context mới theo thiết kế, không dùng inject một cách máy móc nếu cần tiếp tục trace từ upstream caller.

### 8.3. Tên span và route template

Mặc định span name dựa trên location. Có thể đặt tên rõ hơn:

```nginx
map $uri $otel_route {
    ~^/orders/[0-9]+$ /orders/{id};
    ~^/users/[0-9]+$ /users/{id};
    default other;
}

server {
    location / {
        otel_trace on;
        otel_trace_context propagate;
        otel_span_name "$request_method $otel_route";
        otel_span_attr nginx.route $otel_route;

        proxy_pass http://app_backend;
    }
}
```

map nằm trong http context. Route template giữ cardinality thấp và giúp dashboard gom các request cùng loại.

Không dùng raw URI chứa order ID hoặc user ID làm span name. Span name nên mô tả operation/route, không phải dữ liệu định danh từng request.

### 8.4. Span attributes

Module có thể thêm attributes:

```nginx
otel_span_attr nginx.virtual_host $server_name;
otel_span_attr nginx.status $status;
otel_span_attr nginx.upstream_addr $upstream_addr;
```

Chọn attributes giúp chẩn đoán. Tránh thêm raw authorization, cookie, query string hoặc body. Địa chỉ upstream có thể có nhiều giá trị và cần cân nhắc cardinality nếu số backend lớn.

Module cũng tự thêm một số span attributes mặc định như http.method, http.target, http.route, http.scheme, http.user_agent và http.status_code. Đặc biệt, http.target có thể phản ánh URI/query; kiểm tra policy redaction và không để token hoặc dữ liệu cá nhân lọt vào trace.

### 8.5. Sampling theo tỷ lệ

Trace toàn bộ traffic có thể làm tăng chi phí lưu trữ và export. Có thể lấy mẫu theo tỷ lệ:

```nginx
split_clients $otel_trace_id $trace_sample {
    10%     on;
    *       off;
}

server {
    location / {
        otel_trace $trace_sample;
        otel_trace_context propagate;
        proxy_pass http://app_backend;
    }
}
```

Ví dụ trên lấy mẫu khoảng 10% theo trace ID. Trong hệ thống đã có parent sampling decision, có thể dùng $otel_parent_sampled để tôn trọng quyết định của trace cha:

```nginx
location / {
    otel_trace $otel_parent_sampled;
    otel_trace_context propagate;
    proxy_pass http://app_backend;
}
```

Sampling phải nhất quán giữa các service nếu muốn giữ trace đầy đủ. Không lấy mẫu độc lập ở mỗi hop nếu điều đó làm mất các span cần thiết trong cùng trace.

### 8.6. Tracing và các route đặc biệt

Có thể tắt tracing cho health check hoặc static asset có tần suất cao:

```nginx
location = /healthz {
    otel_trace off;
    return 200 "ok\n";
}

location /assets/ {
    otel_trace off;
    root /srv/www;
}
```

Chỉ loại trừ khi không cần điều tra các request đó. Nếu health check gây tải hoặc lỗi, metrics và log vẫn cần ghi nhận dù trace bị tắt.

## 9. Kết hợp logs, metrics và traces trong vận hành

### 9.1. Correlation workflow

Một quy trình điều tra có thể bắt đầu từ metric:

1. Dashboard phát hiện p99 latency tăng.
2. Chọn service, route và khoảng thời gian bị ảnh hưởng.
3. Tìm trace chậm có route tương ứng.
4. Xác định span chiếm nhiều thời gian.
5. Dùng trace ID để tìm access/application log.
6. Đọc upstream status, error message và request metadata.
7. Kiểm tra metric upstream, host và dependency để xác nhận phạm vi ảnh hưởng.

```text
Metric alert
    |
    v
Select service + route + time window
    |
    v
Find slow/error trace
    |
    v
Identify slow span / failing hop
    |
    v
Search logs by trace_id / request_id
    |
    v
Compare upstream and host metrics
    |
    v
Root cause hypothesis + evidence
```

### 9.2. Một ví dụ lỗi upstream

Giả sử:

- Nginx 5xx rate tăng.
- p95 upstream response time tăng.
- Trace cho thấy span application mất 2.4 giây.
- Application log ghi database pool exhausted.
- Nginx access log ghi upstream status 504.

Các tín hiệu cùng chỉ ra application chờ database/pool thay vì vấn đề TLS hoặc client network. Metrics cho thấy quy mô, trace chỉ vị trí chậm, log chỉ nguyên nhân cụ thể.

### 9.3. Một ví dụ lỗi TLS

- Metric handshake failure tăng.
- Nginx error log ghi certificate verify failed khi gọi upstream HTTPS.
- Trace span ở Nginx không hoàn tất hoặc có error status.
- Upstream connect time có thể tăng hoặc request thất bại trước khi nhận header.

Kiểm tra CA, hostname, certificate expiry, SNI và trust chain. Không tắt verify để làm biến mất alert.

### 9.4. Một ví dụ cache HIT

- Nginx access log ghi upstream_cache_status HIT.
- Request latency thấp.
- Application metrics không có request tương ứng.
- Trace có thể chỉ chứa span tại Nginx và không có application span.

Đây là hành vi bình thường nếu cache phục vụ response. Không coi việc thiếu application log là lỗi nếu cache HIT là kết quả dự kiến.

### 9.5. Một ví dụ rate limit

- Metric 429 tăng theo route hoặc client group.
- Access log ghi status 429 và limit status.
- Request không có application upstream span.
- Error log có thể không ghi lỗi vì đây là policy decision bình thường.

Đối chiếu rate limit policy, key, burst và client distribution.

## 10. Kiểm tra sức khỏe telemetry pipeline

### 10.1. Kiểm tra từ Nginx tới Collector

Xác minh:

- Module đã được load.
- otel_exporter endpoint đúng.
- Collector đang listen đúng IP/port.
- Nginx worker kết nối được Collector.
- TLS và authentication thành công nếu có.
- Collector nhận spans.
- Exporter phía Collector gửi được tới backend.
- Không có queue overflow hoặc dropped spans.

Một span không xuất hiện trong UI có thể do sampling, module config, network, Collector processor hoặc backend ingestion. Điều tra từng chặng.

### 10.2. Batch và drop

Exporter module giữ batch theo worker. Nếu Collector chậm hoặc không khả dụng, batch pending có giới hạn; span vượt giới hạn có thể bị drop.

Theo dõi:

- Export errors.
- Queue/batch saturation.
- Collector receiver accepted/refused spans.
- Collector exporter send failures.
- Backend ingestion lag.
- Disk/memory pressure.

Không tăng batch vô hạn. Cần cân bằng memory, traffic, sampling và năng lực Collector.

### 10.3. Kiểm tra metrics pipeline riêng

Nếu dùng Prometheus exporter:

- Scrape target UP.
- Scrape duration.
- Sample count.
- Exporter scrape errors.
- Counter reset sau Nginx restart.
- Label cardinality.

Nếu dùng NGINX Agent, kiểm tra agent status, collector logs, pipeline config và management-plane connectivity.

### 10.4. Đồng bộ thời gian

Đồng bộ thời gian trên Nginx, Collector, application và observability backend bằng NTP hoặc cơ chế tương đương. Trace context giữ quan hệ span, nhưng clock lệch giữa host có thể làm timeline hiển thị khó hiểu.

Không chỉ dựa timestamp để nối log; dùng trace ID/request ID làm correlation key.

## 11. Bảo mật và chi phí observability

### 11.1. Bảo vệ telemetry endpoint

- Chỉ cho phép Nginx kết nối Collector qua private network hoặc loopback phù hợp.
- Dùng TLS khi telemetry đi qua network không tin cậy.
- Dùng authentication header/credential nếu Collector yêu cầu.
- Giới hạn firewall và listener.
- Không expose receiver OTLP công khai.
- Rotate credential và bảo vệ file cấu hình.

### 11.2. Bảo vệ dữ liệu trong spans/logs

Không gửi token, cookie, password, raw query chứa dữ liệu cá nhân hoặc request body nhạy cảm vào attributes/logs. Kiểm tra các default span attributes của module và policy redaction trong Collector/backend.

Ngay cả URI path cũng có thể chứa email, account ID hoặc reset token. Ưu tiên route template và attribute allowlist.

### 11.3. Sampling và retention

Sampling giảm chi phí nhưng có thể làm mất trace của sự kiện hiếm. Cân nhắc:

- Head sampling ở Nginx.
- Parent-based sampling để giữ trace context.
- Tail sampling tại Collector nếu cần quyết định sau khi thấy toàn bộ trace.
- Tỷ lệ lấy mẫu riêng cho route nhạy cảm.
- Giữ 100% error traces nếu hạ tầng hỗ trợ chính sách này.

NGINX module sampling theo biến không tự cung cấp tail sampling. Tail sampling cần Collector pipeline và đủ dữ liệu span.

### 11.4. Cardinality và chi phí

- Dùng route template thay raw URL.
- Tránh trace ID/request ID làm metric labels.
- Giới hạn span attributes.
- Chọn batch size và interval phù hợp.
- Đặt retention theo giá trị điều tra.
- Theo dõi dropped spans và log ingestion volume.
- Tắt tracing cho traffic ít giá trị nếu có cơ sở.

## 12. Lab: Nginx gửi trace tới OpenTelemetry Collector

Lab dùng Nginx có ngx_otel_module, OpenTelemetry Collector và Node.js backend. Cổng đều bind loopback để phục vụ thử nghiệm trên một máy.

### 12.1. Sơ đồ và cổng

```text
curl
 |
 v
NGINX 127.0.0.1:18089
 |  ngx_otel_module
 |  access log JSON
 |
 +----------------------> OTLP/gRPC Collector
 |                         127.0.0.1:4317
 |
 v
Node.js backend
127.0.0.1:3208

NGINX stub_status
127.0.0.1:18090/nginx_status
```

| Thành phần | Địa chỉ |
| --- | --- |
| Nginx HTTP | 127.0.0.1:18089 |
| Nginx status | 127.0.0.1:18090 |
| Collector OTLP/gRPC | 127.0.0.1:4317 |
| Node.js backend | 127.0.0.1:3208 |
| Nginx access log | /tmp/nginx-otel-access.json |

### 12.2. Kiểm tra prerequisite

Trước khi chạy:

```bash
nginx -v
nginx -V 2>&1
nginx -t
```

Xác nhận ngx_otel_module package phù hợp binary và file module tồn tại. Kiểm tra Collector đã cài hoặc có thể chạy trong lab. Nếu module không có, dừng ở bước kiểm tra package/build; không thêm directive otel vào một binary chưa hỗ trợ.

### 12.3. Tạo Collector config

Tạo file otel-collector.yaml:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Khởi chạy Collector bằng binary/distribution tương ứng:

```bash
otelcol --config ./otel-collector.yaml
```

Tên executable có thể là otelcol-contrib tùy distribution. Collector debug exporter in span ra stdout; đây là sink kiểm thử, không phải backend production.

### 12.4. Tạo Node.js backend

Tạo file app.js:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const record = {
    time: new Date().toISOString(),
    method: req.method,
    url: req.url,
    requestId: req.headers["x-request-id"] || null,
    traceparent: req.headers.traceparent || null,
    tracestate: req.headers.tracestate || null
  };

  console.log(JSON.stringify(record));

  res.writeHead(200, {
    "Content-Type": "application/json",
    "Cache-Control": "no-store"
  });

  res.end(JSON.stringify(record) + "\n");
});

server.listen(3208, "127.0.0.1", () => {
  console.log("observability lab backend listening on 127.0.0.1:3208");
});
```

Chạy:

```bash
node app.js
```

Backend ghi lại traceparent nhận từ Nginx. Bản lab này chưa instrument Node.js bằng OTel SDK nên Collector chỉ nhận span của Nginx; để có child span của application, cần instrument backend bằng OpenTelemetry SDK.

### 12.5. Cấu hình Nginx

Ở main context, nạp module:

```nginx
load_module modules/ngx_otel_module.so;
```

Trong HTTP context:

```nginx
worker_processes 1;

events {
    worker_connections 256;
}

http {
    upstream obs_backend {
        server 127.0.0.1:3208;
    }

    map $uri $otel_route {
        ~^/orders/[0-9]+$ "/orders/{id}";
        default other;
    }

    otel_exporter {
        endpoint 127.0.0.1:4317;
        interval 5s;
        batch_size 128;
        batch_count 2;
    }

    otel_service_name nginx-observability-lab;

    log_format observability_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"trace_id":"$otel_trace_id",'
          '"span_id":"$otel_span_id",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /tmp/nginx-otel-access.json observability_json;

    server {
        listen 127.0.0.1:18089;
        server_name obs.lab.test;

        location / {
            otel_trace on;
            otel_trace_context propagate;
            otel_span_name "$request_method $otel_route";
            otel_span_attr nginx.route $otel_route;

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://obs_backend;
        }
    }

    server {
        listen 127.0.0.1:18090;
        server_name localhost;

        location = /nginx_status {
            stub_status;
            allow 127.0.0.1;
            deny all;
        }
    }
}
```

Nếu module path khác, thay bằng file thực tế. Nếu stub_status không được build vào binary, bỏ server status khỏi lab hoặc cài/build Nginx có module phù hợp. Không đặt load_module trong HTTP context.

### 12.6. Kiểm tra cấu hình và khởi động

```bash
nginx -t -c ./nginx.conf
nginx -c ./nginx.conf
```

Nếu cấu hình lab cần prefix riêng, dùng -p trỏ tới thư mục lab. Kiểm tra listener:

```bash
ss -lntp | grep -E '18089|18090|4317|3208'
```

Xác nhận Collector, backend và Nginx đều đang lắng nghe trên đúng địa chỉ loopback.

### 12.7. Gửi request

```bash
curl --noproxy '*' -i \
  --resolve 'obs.lab.test:18089:127.0.0.1' \
  http://obs.lab.test:18089/hello
```

Kỳ vọng:

- Nginx trả HTTP 200.
- Response/backend log có X-Request-ID.
- Backend nhận traceparent được Nginx inject/propagate.
- Access log có request_id, trace_id và span_id.
- Collector debug output có span của Nginx sau khoảng batch interval.

### 12.8. Kiểm tra nhiều route

```bash
curl --noproxy '*' http://127.0.0.1:18089/orders/123
curl --noproxy '*' http://127.0.0.1:18089/orders/456
```

Hai request có trace ID khác nhau nhưng cùng span name route template /orders/{id}. Điều này giúp nhóm trace theo loại operation mà không tạo span name riêng cho từng order ID.

### 12.9. Kiểm tra status metrics cơ bản

```bash
curl --noproxy '*' http://127.0.0.1:18090/nginx_status
```

Kỳ vọng Nginx trả Active connections, accepts, handled, requests và Reading/Writing/Waiting. Đây là số liệu cơ bản; muốn Prometheus metrics cần exporter hoặc agent riêng.

### 12.10. Kiểm tra log và Collector

Xem access log:

```bash
cat /tmp/nginx-otel-access.json
```

Tìm trace ID trong Collector output và so sánh với trace_id trong access log. Kiểm tra backend log có traceparent tương ứng.

Nếu Collector chưa có span, kiểm tra:

1. otel_trace on đã áp dụng đúng location.
2. otel_exporter endpoint đúng.
3. Collector nhận OTLP/gRPC trên 4317.
4. Firewall/network cho phép kết nối.
5. Module version hỗ trợ directive đang dùng.
6. Batch interval đã trôi qua và Collector output đang được quan sát.

### 12.11. Dọn lab

Dừng Nginx lab theo PID file đã cấu hình, dừng Node.js bằng Ctrl+C và dừng Collector. Chỉ xóa file trong thư mục lab và access log lab sau khi không cần điều tra nữa. Không dừng hoặc xóa service production.

## 13. Kiểm tra module và chẩn đoán sự cố

### 13.1. Checklist tương thích

| Kiểm tra | Câu hỏi |
| --- | --- |
| Nginx edition | Open Source hay Plus? |
| Nginx version | Có nằm trong phạm vi package/module hỗ trợ? |
| Repository | Package đến từ nguồn nào? |
| Architecture | Module .so có đúng CPU architecture? |
| ABI/build | Có tương thích binary Nginx đang chạy? |
| Module path | load_module trỏ đúng file? |
| Dependency | Shared libraries có đủ? |
| Collector | OTLP/gRPC receiver có listen? |
| TLS | CA/hostname/credential đúng? |
| Config | nginx -t có thành công? |

### 13.2. Các lệnh kiểm tra

```bash
nginx -v
nginx -V 2>&1
nginx -t
file /usr/lib/nginx/modules/ngx_otel_module.so
ldd /usr/lib/nginx/modules/ngx_otel_module.so
ss -lntp
```

Thay module path theo package thực tế. Không gửi toàn bộ nginx -T hoặc log ra ngoài khi chưa kiểm duyệt thông tin nội bộ.

### 13.3. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| unknown directive otel_exporter | Module chưa load hoặc binary không hỗ trợ | Kiểm tra package, load_module và nginx -t |
| unknown variable otel_trace_id | Module chưa load nhưng log format tham chiếu biến | Dùng log format fallback hoặc cài module |
| cannot open ngx_otel_module.so | Sai đường dẫn hoặc thiếu file | Kiểm tra package/module directory |
| module not binary compatible | Module build cho Nginx binary khác | Cài package đúng repository/version hoặc build đúng target |
| undefined symbol | ABI/dependency mismatch | Kiểm tra binary, module và shared libraries |
| Collector connection refused | Collector không listen hoặc sai endpoint | Kiểm tra receiver và địa chỉ/port |
| Không thấy span | Tracing off, sampling off hoặc export lỗi | Kiểm tra otel_trace, parent sampling và Collector |
| Trace bị tách thành nhiều trace | Context không được propagate hoặc upstream bỏ header | Kiểm tra traceparent/tracestate và otel_trace_context |
| Trace không có application span | Application chưa được instrument | Cài OTel SDK/agent phù hợp trong application |
| Span name có hàng triệu giá trị | Dùng raw URI/ID làm tên span | Chuẩn hóa route template |
| Collector drop span | Queue/batch đầy hoặc Collector quá tải | Sampling, batch, Collector capacity và monitoring |
| TLS export lỗi | CA, SAN, hostname hoặc clock sai | Kiểm tra certificate chain và trusted_certificate |
| Metrics không có trong trace exporter | Nhầm tracing module với metrics exporter | Cấu hình stub_status, Plus API, exporter hoặc Agent |
| Metrics counter reset | Nginx restart/reload hoặc exporter reset | Xử lý counter reset trong query |
| 429/5xx tăng nhưng trace không có | Sampling hoặc request bị reject trước khi trace được tạo | Đối chiếu metrics và access log |

### 13.4. Điều tra theo thứ tự

1. Xác nhận Nginx version/edition và package nguồn.
2. Kiểm tra module file và dependency.
3. Chạy nginx -t.
4. Xác nhận otel_exporter và otel_trace được áp dụng.
5. Kiểm tra trace context mode.
6. Kiểm tra Collector receiver.
7. Kiểm tra exporter/backend của Collector.
8. Đối chiếu access log với trace ID.
9. Kiểm tra sampling và batch/drop.
10. Kiểm tra application instrumentation.
11. Kiểm tra metrics pipeline riêng.
12. Đánh giá redaction, cardinality và quyền truy cập telemetry.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| Log, metric và trace là cùng một loại dữ liệu | Chúng có cấu trúc và mục đích khác nhau |
| ngx_otel_module xuất metrics Nginx | Module này cung cấp distributed tracing; metrics cần nguồn riêng |
| NGINX Open Source không có OTel module chính thức | Có package nginx-module-otel từ mốc được tài liệu NGINX nêu |
| Mọi Nginx binary đều có module sẵn | Thường phải cài dynamic module và load_module |
| NGINX Plus và Open Source dùng cùng package name | Package name và mốc hỗ trợ khác nhau |
| Request ID là trace ID | Request ID dùng correlation log; trace ID liên kết các span |
| traceparent có thể tự tạo tùy ý | SDK/module phải quản lý trace context hợp lệ |
| otel_trace on tự tạo span ở application | Nó tạo span cho Nginx; application cần instrumentation riêng |
| otel_trace_context inject luôn tốt hơn propagate | Inject ghi đè context hiện có; chọn theo topology |
| Bật trace 100% luôn an toàn | Traffic lớn có thể tạo chi phí export/storage đáng kể |
| Trace ID là metric label tốt | Cardinality quá cao; dùng trace ID trong logs/traces |
| escape=json che dữ liệu nhạy cảm | Nó chỉ escape JSON, không redact secret |
| stub_status cung cấp đầy đủ upstream latency | Nó chỉ cung cấp trạng thái cơ bản |
| NGINX Plus API có trong OSS | API monitoring nâng cao là tính năng NGINX Plus |
| Collector nhận trace đồng nghĩa backend đã lưu trace | Collector còn phải xử lý và export tới backend |
| Không có application span chứng minh Nginx không forward request | Có thể application chưa được instrument |
| Access log và trace phải xuất hiện cùng lúc | Batch export/log buffering có thể làm trễ dữ liệu |
| Trace context thay thế request ID trong mọi tình huống | Hai định danh có mục tiêu và phạm vi khác nhau |

## 15. Bài tập thực hành

### Bài 1 — Chọn tín hiệu

Một dashboard báo p99 tăng và 5xx tăng. Nêu thứ tự dùng metrics, traces và logs để tìm nguyên nhân.

### Bài 2 — Phân biệt ID

Giải thích sự khác nhau giữa request ID, trace ID, span ID và connection serial. Nêu trường hợp một request không có trace nhưng vẫn có request ID.

### Bài 3 — Kiểm tra module

Một máy Nginx báo unknown directive otel_exporter. Viết quy trình kiểm tra edition, version, package, load_module, module path và ABI.

### Bài 4 — Cấu hình exporter

Viết cấu hình otel_exporter dùng OTLP/gRPC tại Collector nội bộ, đặt service.name và bật tracing cho một location.

### Bài 5 — Propagate trace context

Phân biệt extract, inject, propagate và ignore. Chọn mode phù hợp cho Nginx reverse proxy nằm giữa edge và application.

### Bài 6 — Sampling

Thiết kế lấy mẫu 10% request theo trace ID. Giải thích vì sao không nên lấy mẫu độc lập ở từng proxy và khi nào dùng parent-based sampling.

### Bài 7 — Metrics pipeline

So sánh stub_status, NGINX Plus API, Prometheus exporter và NGINX Agent. Xác định giải pháp phù hợp cho Nginx Open Source.

### Bài 8 — Phân tích upstream chậm

Một trace có Nginx span 1.8 giây và application span 1.6 giây. Application log ghi database pool timeout. Xác định bằng chứng nào chỉ ra dependency là nguyên nhân.

### Bài 9 — Cardinality

Một nhóm đề xuất đặt raw URI, user ID và trace ID làm labels trong Prometheus. Giải thích rủi ro và đề xuất route template/labels thay thế.

### Bài 10 — Bảo vệ telemetry

Thiết kế network/TLS/authentication cho OTLP receiver. Chỉ ra dữ liệu không được ghi vào span/log.

### Bài 11 — Lab

Dựng Nginx, Collector và Node.js backend. Gửi request, xác nhận traceparent ở backend, span tại Collector, trace ID trong access log và stub_status metrics.

### Bài 12 — Chẩn đoán không thấy trace

Một request có access log nhưng không xuất hiện trong tracing backend. Lập checklist kiểm tra sampling, exporter batch, network, Collector receiver và backend exporter.

### Tiêu chí nghiệm thu

- Phân biệt đúng logs, metrics và traces.
- Thiết kế được correlation giữa request ID, trace ID và span ID.
- Kiểm tra đúng module ngx_otel_module theo NGINX edition/version.
- Nạp dynamic module đúng main context và kiểm tra ABI/dependencies.
- Cấu hình OTLP/gRPC exporter và W3C context propagation.
- Chọn sampling và span attributes có cardinality phù hợp.
- Phân biệt tracing module với metrics pipeline.
- Dùng stub_status/Plus API/exporter/Agent đúng phạm vi.
- Kết hợp metrics, trace và log để điều tra upstream latency/5xx.
- Thực hiện lab và kiểm tra dữ liệu ở Nginx, Collector, backend.
- Bảo vệ telemetry endpoint và dữ liệu nhạy cảm.

## 16. Tài liệu tham khảo chính thức

- [NGINX Module ngx_otel_module](https://nginx.org/en/docs/ngx_otel_module.html): package availability, directives, trace context, span attributes và embedded variables.
- [NGINX Open Source installation](https://docs.nginx.com/nginx/admin-guide/installing-nginx/installing-nginx-open-source/): package và dynamic module cho NGINX Open Source.
- [NGINX Agent — Export NGINX instance metrics](https://docs.nginx.com/nginx-one-console/agent/configure-otel-metrics/): thu thập metrics NGINX Open Source/Plus và host qua OpenTelemetry Collector.
- [NGINX Stub Status Module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): trạng thái connection và request cơ bản.
- [NGINX Plus API](https://nginx.org/en/docs/http/ngx_http_api_module.html): API quản trị và số liệu NGINX Plus.
- [NGINX Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): access log, log_format và JSON escaping.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): signals, SDK, Collector, context propagation và semantic conventions.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/): receivers, processors, exporters và pipelines.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent và tracestate.
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/): metrics, scrape model và labels.
