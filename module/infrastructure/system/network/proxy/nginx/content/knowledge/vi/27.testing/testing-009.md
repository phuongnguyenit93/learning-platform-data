# Mô phỏng upstream lỗi, phản hồi chậm và ngắt kết nối

Trong module **NETWORK_PROXY_NGINX**, Nginx đứng giữa client và một hoặc nhiều backend. Khi backend khỏe mạnh, reverse proxy thường chỉ cần chuyển tiếp request và response. Khi upstream lỗi, phản hồi chậm hoặc đóng kết nối bất ngờ, Nginx phải quyết định trả lỗi cho client, chờ thêm hay thử một upstream khác. Những quyết định này ảnh hưởng trực tiếp tới latency, error rate và tính đúng đắn của thao tác nghiệp vụ.

Kiểm thử fault behavior cần tạo được các tình huống có thể tái hiện: cổng upstream không lắng nghe, backend chấp nhận socket rồi đóng, trả HTTP 5xx, chậm gửi response header, gửi body theo từng đoạn với khoảng nghỉ dài hoặc ngắt kết nối giữa body. Mỗi tình huống có thể tạo ra status và log khác nhau. Đặc biệt, **502, 504 và 499 mô tả các lớp lỗi khác nhau**: upstream trả lời không hợp lệ/kết nối thất bại, upstream vượt timeout, và client tự đóng request.

Nginx có thể retry sang upstream khác theo directive **proxy_next_upstream**, nhưng retry có điều kiện. Nginx không thể chuyển một response đã gửi một phần tới client sang backend khác mà vẫn giữ response như chưa từng xảy ra. Retry request ghi dữ liệu cũng có thể tạo side effect trùng nếu backend đã xử lý request nhưng response bị mất. Vì vậy, kiểm thử cần quan sát cả response client, access log, error log và log của backend.

Bài học tập trung vào **mô phỏng upstream lỗi, phản hồi chậm và ngắt kết nối**, cách đặt timeout, điều kiện retry, passive health checks, xử lý request không idempotent, kiểm thử bằng curl và xây dựng fault server cục bộ. Nội dung gắn với reverse proxy, upstream/load balancing, HTTP status, logging, request latency và chẩn đoán lỗi production.

Sau bài này, bạn có thể:

- Phân loại lỗi kết nối, lỗi response, timeout và client abort.
- Phân biệt HTTP 502, 503, 504 và log status 499 của Nginx.
- Mô phỏng connection refused, reset/close, invalid response, HTTP 5xx và response chậm.
- Phân biệt timeout kết nối với timeout giữa các lần đọc/ghi.
- Cấu hình proxy_connect_timeout, proxy_send_timeout và proxy_read_timeout.
- Hiểu giới hạn của proxy_next_upstream và điều kiện Nginx được retry.
- Thiết kế retry an toàn cho request idempotent và tránh retry side effect không an toàn.
- Giới hạn số lần retry và thời gian retry.
- Quan sát upstream_addr, upstream_status, upstream_response_time và error log.
- Phân biệt passive failure handling của NGINX Open Source với active health checks của NGINX Plus.
- Dựng fault server Python và Nginx primary/backup để kiểm thử.
- Lập checklist kiểm thử lỗi upstream trước khi triển khai production.

## 1. Bản đồ lỗi giữa client, Nginx và upstream

### 1.1. Các điểm có thể phát sinh lỗi

```mermaid
flowchart LR
    C[HTTP client] --> N[Nginx reverse proxy]
    N -->|Connect| U[Upstream backend]
    U -->|HTTP response| N
    N -->|HTTP response| C
    U -.->|Refused / reset / no route| N
    U -.->|Slow headers or body| N
    C -.->|Client timeout / abort| N
```

Lỗi có thể xảy ra trước khi Nginx kết nối được backend, trong lúc chờ header, khi đang đọc body, sau khi response đã bắt đầu gửi tới client hoặc do client tự hủy request.

### 1.2. Connection refused

Nginx cố kết nối tới địa chỉ/port upstream nhưng không có process lắng nghe hoặc firewall chủ động từ chối. Thường Nginx trả **502 Bad Gateway** và error log có thông tin như connection refused.

Nguyên nhân thường gặp:

- Backend chưa start hoặc đã crash.
- Sai port hoặc địa chỉ upstream.
- Container/service chưa sẵn sàng.
- Firewall reject kết nối.
- Backend chỉ bind loopback trong network namespace khác.

### 1.3. Connection reset hoặc upstream đóng sớm

Backend chấp nhận kết nối rồi đóng socket trước khi gửi response hợp lệ. Nginx có thể trả 502 nếu chưa gửi response cho client. Error log thường mô tả upstream prematurely closed connection hoặc connection reset.

Nếu backend đóng sau khi đã gửi response header/body một phần, Nginx có thể đã bắt đầu gửi dữ liệu tới client. Khi đó Nginx không thể thay response bằng một backend khác; client có thể nhận body thiếu, connection reset hoặc lỗi đọc response.

### 1.4. HTTP 5xx từ backend

Backend có thể trả một response HTTP hợp lệ như 500, 502, 503 hoặc 504. Đây là response do upstream gửi; Nginx có thể chuyển tiếp nguyên status đó nếu không cấu hình retry/interception phù hợp.

Không đồng nhất mọi HTTP 5xx với connection failure. Một HTTP 503 hợp lệ cho biết upstream đã trả response; cần kiểm tra body/header và log của ứng dụng để hiểu lý do.

### 1.5. Upstream timeout

Nginx kết nối được backend nhưng chờ dữ liệu vượt timeout đã cấu hình. Nếu chưa gửi response cho client, Nginx thường trả **504 Gateway Timeout**.

Timeout có thể xảy ra ở các giai đoạn:

- Kết nối tới upstream.
- Ghi request body/request tới upstream.
- Chờ response header hoặc dữ liệu tiếp theo.
- Đọc response body giữa các lần nhận dữ liệu.

Các timeout này có semantics khác nhau; cần chọn đúng directive.

### 1.6. Client abort và status 499

Client có thể đóng socket, hủy tab, timeout ở SDK hoặc ngắt mạng trước khi Nginx gửi xong response. Nginx thường ghi **499** trong access log cho trường hợp client closed request.

499 là mã log nội bộ thường thấy của Nginx, không phải HTTP status chuẩn mà Nginx gửi cho client. Khi client đã đóng kết nối, không còn client để nhận response 499.

Nếu thấy 499 tăng, kiểm tra client timeout, retry policy, mạng, thời gian backend và proxy timeout. Không tự động kết luận backend lỗi.

## 2. Phân biệt các status thường gặp

| Mã/trạng thái | Nguồn/ý nghĩa thường gặp | Hướng điều tra |
|---|---|---|
| 200/2xx | Response thành công từ upstream hoặc Nginx | Kiểm tra body và business result |
| 500 | Backend trả lỗi ứng dụng hoặc Nginx xử lý lỗi nội bộ | Backend log, Nginx error log |
| 502 | Upstream không kết nối được, đóng sớm hoặc trả response không hợp lệ | Connect/reset/header parsing |
| 503 | Backend chủ động báo unavailable hoặc policy/service không sẵn sàng | Readiness, maintenance, capacity |
| 504 | Nginx timeout khi giao tiếp với upstream | Connect/read/write timeout |
| 499 | Client đóng request trước khi Nginx hoàn tất | Client deadline, abort, network |
| 404 | Route/resource không tồn tại ở lớp xử lý | URI mapping, location, backend route |

Status cuối cùng phụ thuộc request đã đi tới giai đoạn nào, Nginx có retry được không và response header đã được gửi tới client hay chưa.

### 2.1. 502 không nhất thiết là backend trả HTTP 502

Nginx có thể tự tạo 502 khi không thiết lập được kết nối upstream hoặc upstream đóng kết nối trước response hợp lệ. Trong trường hợp khác, backend cũng có thể trả HTTP 502 và Nginx chuyển tiếp status đó.

Đọc access log cùng error log để phân biệt hai trường hợp.

### 2.2. 504 không nhất thiết là request chạy quá một deadline tổng

Nginx có timeout theo giai đoạn. Ví dụ proxy_read_timeout thường đo khoảng thời gian giữa hai lần đọc liên tiếp từ upstream. Nếu backend gửi một phần dữ liệu đều đặn trong khoảng timeout, tổng thời gian response có thể dài hơn giá trị đó.

### 2.3. 499 có thể xuất hiện cùng upstream timeout

Client có thể timeout trước khi Nginx hết proxy_read_timeout. Khi client đóng socket, Nginx có thể hủy hoặc kết thúc xử lý request và ghi 499. Vì vậy, hãy so sánh client timing, request_time, error log và backend log.

## 3. Các timeout khi proxy tới upstream

### 3.1. proxy_connect_timeout

Directive **proxy_connect_timeout** giới hạn thời gian thiết lập kết nối tới upstream:

```nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_pass http://api_backend;
}
```

Nếu backend không accept hoặc network không hoàn tất kết nối trong khoảng này, Nginx báo lỗi kết nối. Connection refused thường xảy ra gần như tức thời; timeout thường cần một network path bị drop/blackhole hoặc backend không phản hồi handshake.

### 3.2. proxy_send_timeout

Directive **proxy_send_timeout** đặt khoảng thời gian tối đa giữa hai lần ghi liên tiếp khi Nginx gửi request tới upstream:

```nginx
proxy_send_timeout 15s;
```

Nó hữu ích khi Nginx gửi request body lớn hoặc backend đọc request quá chậm. Đây không phải tổng thời gian tối đa để gửi toàn bộ request; khoảng nghỉ giữa các lần write mới là yếu tố được kiểm soát.

### 3.3. proxy_read_timeout

Directive **proxy_read_timeout** đặt khoảng thời gian tối đa giữa hai lần đọc liên tiếp từ upstream:

```nginx
proxy_read_timeout 30s;
```

Nếu backend không gửi byte response tiếp theo trong thời gian này, Nginx kết thúc upstream request. Đây không phải deadline tổng của toàn bộ response.

Ví dụ, nếu timeout là 10 giây và backend gửi một chunk mỗi 8 giây, response có thể kéo dài hơn 10 giây tổng mà không vượt read timeout. Nếu backend im lặng 11 giây giữa hai chunk, Nginx có thể timeout.

### 3.4. proxy_timeout không phải directive thay thế

Không có một directive proxy_timeout chung để đặt mọi timeout của HTTP proxy. Hãy chọn đúng proxy_connect_timeout, proxy_send_timeout và proxy_read_timeout theo giai đoạn.

### 3.5. Timeout phía client

Client cũng có deadline riêng. Nếu client timeout sau 5 giây nhưng Nginx proxy_read_timeout là 30 giây, client có thể đóng kết nối trước. Nginx có thể log 499 và hủy upstream operation.

Thiết kế deadline nên có thứ tự hợp lý giữa client, load balancer, Nginx và backend. Ví dụ, client deadline thường nên lớn hơn tổng thời gian mà backend được phép xử lý cộng overhead mạng; Nginx cần đủ thời gian để trả lỗi có kiểm soát trước khi client tự bỏ request.

### 3.6. Timeout và streaming

Với streaming, long polling, WebSocket hoặc gRPC, một khoảng im lặng dài có thể là behavior bình thường. Tăng timeout khi cần, nhưng cũng cần heartbeat/keepalive ở tầng ứng dụng và giới hạn thời gian kết nối. Không đặt timeout vô hạn chỉ để tránh log timeout.

## 4. proxy_next_upstream và điều kiện retry

### 4.1. Cấu hình retry

Directive **proxy_next_upstream** quyết định trường hợp nào Nginx có thể chuyển request sang upstream server kế tiếp:

```nginx
location /api/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;

    proxy_pass http://api_backend;
}
```

Các điều kiện phổ biến:

| Điều kiện | Ý nghĩa |
|---|---|
| error | Lỗi khi kết nối hoặc giao tiếp với upstream |
| timeout | Timeout khi kết nối/gửi/đọc theo directive liên quan |
| invalid_header | Upstream trả response header không hợp lệ |
| http_500 | Upstream trả HTTP 500 |
| http_502 | Upstream trả HTTP 502 |
| http_503 | Upstream trả HTTP 503 |
| http_504 | Upstream trả HTTP 504 |
| http_403/http_404 | Có thể cấu hình retry cho các status này khi semantics ứng dụng phù hợp |

Mặc định Nginx chỉ retry một số tình huống như error và timeout. Hãy khai báo rõ policy mong muốn, không thêm mọi status chỉ vì muốn request luôn có response.

### 4.2. Chỉ retry khi còn có thể thay response

Nginx chỉ có thể chuyển sang upstream khác khi response chưa được gửi tới client. Nếu Nginx đã bắt đầu gửi response header/body cho client, việc chuyển sang backend khác sẽ tạo một response không nhất quán. Khi đó request thường kết thúc với lỗi/truncated response thay vì retry.

Đây là lý do test slow body và drop-after-header khác test delay-before-header.

### 4.3. Giới hạn số lần thử

**proxy_next_upstream_tries** giới hạn số lần thử chuyển request qua upstream. Giới hạn này giúp tránh một request đi qua quá nhiều backend và làm latency tăng không kiểm soát.

**proxy_next_upstream_timeout** giới hạn khoảng thời gian Nginx được phép chuyển request sang upstream tiếp theo. Cần chọn cả số lần thử và tổng thời gian retry.

### 4.4. Retry không phải health check chủ động

Một request có thể thất bại và được retry. Điều này không đồng nghĩa Nginx đã chạy probe định kỳ để xác nhận backend healthy. NGINX Open Source chủ yếu có passive failure handling; NGINX Plus cung cấp active health checks trong các cấu hình phù hợp.

### 4.5. Request không idempotent

Các method như POST/PATCH thường tạo side effect. Nếu Nginx gửi request tới backend A, backend A commit dữ liệu rồi connection bị reset trước khi response tới Nginx, retry sang backend B có thể thực hiện side effect lần thứ hai.

Theo mặc định, Nginx không chuyển request không idempotent tới upstream khác sau khi request đã được gửi tới upstream, trừ khi cấu hình tham số **non_idempotent**. Không bật tham số này một cách tùy tiện.

Để retry nghiệp vụ an toàn:

- Ưu tiên retry GET/HEAD hoặc thao tác có semantics idempotent.
- Dùng idempotency key ở application cho thao tác tạo/cập nhật.
- Lưu kết quả thao tác theo idempotency key để request lặp không tạo side effect mới.
- Xác định backend có thể đã commit trước khi mất response hay chưa.
- Không dùng retry proxy để thay thế transaction design.

### 4.6. Retry có thể làm tăng tải khi backend đang quá tải

Khi một backend chậm, retry tạo thêm request tới backend khác. Nếu mọi request đều retry nhiều lần, hệ thống có thể khuếch đại tải (retry storm). Giới hạn số lần, đặt timeout, dùng backoff ở client và có circuit breaker/rate limiting ở tầng phù hợp.

## 5. Passive health checks và upstream failover

### 5.1. NGINX Open Source

NGINX Open Source có passive failure handling với các tham số upstream như **max_fails** và **fail_timeout**:

```nginx
upstream app_backend {
    server 10.20.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=2 fail_timeout=10s;
}
```

Nginx quan sát lỗi từ các request thật. Sau số lần thất bại được cấu hình trong khoảng fail_timeout, server có thể được coi là unavailable trong một khoảng thời gian.

Nếu upstream group chỉ có một server, max_fails và fail_timeout có thể không có tác dụng đánh dấu server unavailable như khi có nhiều server. Cần kiểm tra behavior theo group và phiên bản.

### 5.2. Backup server

```nginx
upstream app_backend {
    server 10.20.0.11:8080 max_fails=1 fail_timeout=10s;
    server 10.20.0.12:8080 backup;
}
```

Server backup chỉ được chọn khi các server chính không thể xử lý request theo trạng thái upstream. Backup không phải một active health checker; request thật vẫn là nguồn quan sát failure trong OSS.

### 5.3. NGINX Plus active health checks

NGINX Plus hỗ trợ active health checks với cấu hình phù hợp. Probe có thể kiểm tra backend định kỳ mà không phải chờ user request thất bại. Cú pháp, context và khả năng phụ thuộc release/edition; tham khảo tài liệu NGINX Plus tương ứng.

Không sao chép directive Plus vào NGINX Open Source nếu binary không hỗ trợ.

### 5.4. Health endpoint nên kiểm tra gì?

Endpoint readiness có thể xác nhận:

- Process đã khởi động.
- Application có thể nhận request.
- Dependency thiết yếu sẵn sàng.
- Instance không ở trạng thái drain.
- Phiên bản/config hiện tại có thể phục vụ.

Health endpoint không nên làm một request nặng hoặc phụ thuộc mọi hệ thống phụ không thiết yếu nếu điều đó khiến toàn bộ fleet bị loại khi dependency phụ chập chờn.

## 6. Quan sát lỗi bằng access log và error log

### 6.1. Log upstream variables

Một access log hữu ích cho chẩn đoán:

```nginx
log_format upstream_diag
    'time="$time_iso8601" '
    'request_id="$request_id" '
    'client="$remote_addr" '
    'method="$request_method" '
    'uri="$uri" '
    'status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time"';

access_log /var/log/nginx/upstream-diag.log upstream_diag;
```

Trong môi trường production, dùng JSON format với escape=json nếu cần ingest có cấu trúc; bài này dùng format dễ đọc cho lab.

### 6.2. Các biến upstream

| Biến | Ý nghĩa |
|---|---|
| $upstream_addr | Địa chỉ server được thử |
| $upstream_status | Status nhận từ từng lần thử |
| $upstream_connect_time | Thời gian kết nối upstream |
| $upstream_header_time | Thời gian nhận response header |
| $upstream_response_time | Thời gian nhận response |
| $request_time | Tổng thời gian request tại Nginx |

Khi retry, các biến upstream có thể chứa nhiều giá trị tương ứng với nhiều lần thử. Giữ nguyên chuỗi trong log; đừng giả định mỗi request chỉ có một upstream address/status.

### 6.3. Error log

Có thể tạm tăng mức log trong lab:

```nginx
error_log /var/log/nginx/error.log info;
```

Error log có thể cho biết connection refused, upstream timed out, prematurely closed connection, invalid header hoặc no live upstreams.

Không bật debug log rộng trong production nếu chưa kiểm soát dung lượng và dữ liệu nhạy cảm. Sau khi điều tra, đưa log level về mức vận hành đã chọn.

### 6.4. Đối chiếu ba nguồn

Khi một request lỗi, đối chiếu:

1. Client: status, total time, connect time, start-transfer time và lỗi curl.
2. Nginx: access log, error log, upstream address/status/timing.
3. Backend: request có tới process không, bắt đầu xử lý lúc nào, có commit side effect không, đóng socket vì lý do gì.

Chỉ một nguồn log thường không đủ để phân biệt client abort với upstream failure.

## 7. Công cụ kiểm thử từ client

### 7.1. curl cơ bản

```bash
curl -i http://127.0.0.1:18083/single/ok
```

Tùy chọn **-i** hiển thị response headers cùng body. **-v** hiển thị chi tiết kết nối và trao đổi HTTP:

```bash
curl -v http://127.0.0.1:18083/single/ok
```

### 7.2. Đo thời gian

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} connect=%{time_connect} starttransfer=%{time_starttransfer} total=%{time_total}\n' \
  http://127.0.0.1:18083/single/ok
```

- time_connect: thời gian hoàn tất kết nối tới Nginx.
- time_starttransfer: thời gian tới byte response đầu tiên.
- time_total: tổng thời gian curl nhận response.

Các giá trị này đo từ client tới Nginx, không phải chỉ riêng thời gian backend.

### 7.3. Giới hạn thời gian phía client

```bash
curl --max-time 2 -i \
  http://127.0.0.1:18083/single/delay-header?seconds=8
```

curl sẽ hủy thao tác khi vượt max-time. Nginx có thể ghi 499 nếu client đóng trước khi Nginx hoàn tất. Dùng timeout này để kiểm tra client abort, không dùng nó để kết luận upstream trả 504.

### 7.4. Gửi nhiều request

Có thể dùng vòng lặp shell để tạo nhiều request:

```bash
for i in 1 2 3 4 5; do
  curl -sS -o /dev/null -w '%{http_code}\n' \
    http://127.0.0.1:18083/retry/drop-before
done
```

Không tạo tải lớn trên production khi chưa có test window và giới hạn rõ. Lab chỉ bind loopback.

## 8. Thiết kế test matrix

Trước khi viết test, xác định tình huống, điều kiện và kết quả mong đợi.

| Tình huống | Cách tạo | Kết quả mong đợi khi không retry |
|---|---|---|
| Backend khỏe | GET /ok | 200 |
| Connection refused | Dừng listener hoặc dùng port không có process | Thường 502 |
| Đóng trước response header | Backend accept rồi close | Thường 502 |
| HTTP 503 | Backend trả status 503 hợp lệ | 503 |
| Chậm response header | Backend sleep trước send_response | 504 nếu vượt proxy_read_timeout |
| Body chậm giữa các chunk | Khoảng nghỉ giữa chunk vượt read timeout | Response có thể bị truncate nếu đã gửi một phần |
| Đóng sau response header | Backend gửi header/body một phần rồi close | Client có thể thấy response thiếu/reset |
| Client abort | curl --max-time nhỏ hơn thời gian backend | Nginx thường log 499 |
| Primary fail, backup healthy | Retry condition cho phép | Response từ backup, thường 2xx |

### 8.1. Test riêng từng loại lỗi

Không gộp nhiều fault vào một lần test đầu tiên. Test một tình huống mỗi lần để biết status và log nào thuộc nguyên nhân nào.

### 8.2. Test cả retry off và retry on

Mỗi fault nên có hai phép thử:

- Retry off: xác nhận lỗi gốc và response Nginx.
- Retry on: xác nhận Nginx có thử server kế tiếp hay không.

Nếu chỉ test retry on, backend backup có thể che mất lỗi primary và khiến người vận hành không biết backend đầu tiên đang hỏng.

### 8.3. Test khi response đã bắt đầu

So sánh delay-header với slow-body/drop-after-header. Delay trước header có thể retry nếu điều kiện phù hợp. Khi header/body đã được gửi tới client, retry không thể thay thế response một cách an toàn.

## 9. Cấu hình Nginx cho fault testing

Ví dụ lab dùng một primary backend và một backup. Các địa chỉ chỉ bind loopback ở lab.

```nginx
worker_processes 1;
pid /tmp/nginx-upstream-fault-lab/nginx.pid;
error_log /tmp/nginx-upstream-fault-lab/logs/error.log info;

events {
    worker_connections 512;
}

http {
    log_format upstream_diag
        'time="$time_iso8601" '
        'request="$request" '
        'status=$status '
        'request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time"';

    access_log /tmp/nginx-upstream-fault-lab/logs/access.log upstream_diag;

    upstream primary_only {
        server 127.0.0.1:19090;
    }

    upstream fault_pool {
        server 127.0.0.1:19090 max_fails=1 fail_timeout=10s;
        server 127.0.0.1:19091 backup;
    }

    server {
        listen 127.0.0.1:18083;
        server_name upstream-fault-lab.local;

        location /single/ {
            proxy_connect_timeout 1s;
            proxy_send_timeout 3s;
            proxy_read_timeout 2s;
            proxy_next_upstream off;
            proxy_pass http://primary_only/;
        }

        location /retry/ {
            proxy_connect_timeout 1s;
            proxy_send_timeout 3s;
            proxy_read_timeout 2s;

            proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            proxy_pass http://fault_pool/;
        }
    }
}
```

Ở location /single/, retry bị tắt để quan sát lỗi primary. Ở /retry/, Nginx được phép thử backup khi gặp lỗi/timeout hoặc các HTTP status được liệt kê, miễn là response chưa bắt đầu được gửi tới client và request đáp ứng điều kiện retry.

## 10. Lab: Python fault server và Nginx primary/backup

Lab tạo hai Python backend:

- **Primary** trên port 19090: có endpoint bình thường và endpoint mô phỏng lỗi.
- **Backup** trên port 19091: trả response khỏe mạnh để kiểm tra failover.

Nginx nghe trên port 18083. Các file nằm trong /tmp/nginx-upstream-fault-lab. Không dùng port, PID, config hoặc log path của Nginx production.

**Yêu cầu:** Linux lab có Nginx với HTTP proxy module, Python 3 và curl. Các server chỉ bind 127.0.0.1.

### 10.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-upstream-fault-lab/logs
```

### 10.2. Tạo Python fault server

Lưu file /tmp/nginx-upstream-fault-lab/fault_server.py:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import json
import socket
import sys
import time

ROLE = sys.argv[1]
PORT = int(sys.argv[2])

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        # Chỉ log path, không ghi query string hoặc credential.
        path = urlsplit(self.path).path
        print("role=%s method=%s path=%s" %
              (ROLE, self.command, path), flush=True)

    def send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True

    def close_socket(self):
        self.close_connection = True
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.connection.close()
        except OSError:
            pass

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # Backup luôn trả response khỏe mạnh để kiểm tra failover.
        if ROLE == "backup":
            self.send_json(200, {
                "role": ROLE,
                "result": "served_by_backup",
                "path": path
            })
            return

        if path == "/ok":
            self.send_json(200, {
                "role": ROLE,
                "result": "ok"
            })
            return

        if path == "/drop-before":
            # Accept TCP rồi đóng trước khi gửi HTTP response.
            self.close_socket()
            return

        if path == "/delay-header":
            try:
                delay = float(query.get("seconds", ["5"])[0])
            except ValueError:
                delay = 5.0
            time.sleep(max(0.0, min(delay, 20.0)))
            self.send_json(200, {
                "role": ROLE,
                "result": "delayed_header",
                "delay": delay
            })
            return

        if path == "/slow-body":
            try:
                gap = float(query.get("gap", ["5"])[0])
            except ValueError:
                gap = 5.0

            first = b"first-"
            second = b"second"
            body_length = len(first) + len(second)

            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(body_length))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(first)
            self.wfile.flush()

            time.sleep(max(0.0, min(gap, 20.0)))

            try:
                self.wfile.write(second)
                self.wfile.flush()
            except OSError:
                pass

            self.close_connection = True
            return

        if path == "/drop-after-header":
            # Gửi header và một phần body rồi đóng socket.
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", "20")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(b"partial")
            self.wfile.flush()
            self.close_socket()
            return

        if path == "/status":
            try:
                status = int(query.get("code", ["503"])[0])
            except ValueError:
                status = 503

            if status < 400 or status > 599:
                status = 503

            self.send_json(status, {
                "role": ROLE,
                "result": "configured_status",
                "status": status
            })
            return

        self.send_json(404, {
            "role": ROLE,
            "error": "not_found"
        })

server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
server.daemon_threads = True
print("role=%s listening=127.0.0.1:%s" % (ROLE, PORT), flush=True)
server.serve_forever()
```

Server primary mô phỏng lỗi trước header, delay header, gap giữa các chunk và close sau khi đã gửi một phần response. Server backup trả 200 để chứng minh failover. Đây là fault fixture cục bộ, không phải server production.

### 10.3. Chạy primary

Mở terminal A:

```bash
python3 /tmp/nginx-upstream-fault-lab/fault_server.py primary 19090
```

### 10.4. Chạy backup

Mở terminal B:

```bash
python3 /tmp/nginx-upstream-fault-lab/fault_server.py backup 19091
```

Giữ hai terminal mở. Kiểm tra cả hai server đang bind loopback.

### 10.5. Tạo Nginx config

Lưu nội dung ở mục 9 vào file /tmp/nginx-upstream-fault-lab/nginx.conf. Đảm bảo các đường dẫn PID, error log và access log đều nằm trong thư mục lab.

### 10.6. Kiểm tra và khởi động Nginx

```bash
nginx -t \
  -c /tmp/nginx-upstream-fault-lab/nginx.conf \
  -p /tmp/nginx-upstream-fault-lab/
```

Nếu hợp lệ:

```bash
nginx \
  -c /tmp/nginx-upstream-fault-lab/nginx.conf \
  -p /tmp/nginx-upstream-fault-lab/
```

Nếu lỗi unknown directive, kiểm tra binary/module và version. Không dùng lệnh này để thay đổi Nginx service đang chạy trên host.

### 10.7. Test backend khỏe mạnh

```bash
curl -i http://127.0.0.1:18083/single/ok
```

Kỳ vọng HTTP 200 và JSON có role primary.

### 10.8. Test connection đóng trước response

```bash
curl -i http://127.0.0.1:18083/single/drop-before
```

Vì /single/ tắt retry, Nginx thường trả 502. Đối chiếu error log để thấy upstream đóng connection trước response header.

### 10.9. Test failover khi primary đóng socket

```bash
curl -i http://127.0.0.1:18083/retry/drop-before
```

Nginx có thể retry backup theo error condition. Kỳ vọng response 200 với role backup. Access log có thể thể hiện nhiều upstream attempt trong các biến upstream.

### 10.10. Test HTTP 503

```bash
curl -i 'http://127.0.0.1:18083/single/status?code=503'
```

Retry đang tắt nên client nhận HTTP 503 từ primary.

Bật đường retry:

```bash
curl -i 'http://127.0.0.1:18083/retry/status?code=503'
```

Vì http_503 được liệt kê trong proxy_next_upstream, Nginx có thể chuyển sang backup nếu response chưa được gửi tới client và còn thời gian/số lần thử. Kỳ vọng 200 từ backup.

### 10.11. Test response header chậm

```bash
curl -i 'http://127.0.0.1:18083/single/delay-header?seconds=5'
```

Location /single/ có proxy_read_timeout 2s. Primary chờ 5 giây trước khi gửi header; Nginx thường trả 504.

Thử failover:

```bash
curl -i 'http://127.0.0.1:18083/retry/delay-header?seconds=5'
```

Nginx có thể timeout primary rồi retry backup trong proxy_next_upstream_timeout đã cấu hình. Kỳ vọng response 200 từ backup nếu thời gian retry còn đủ.

### 10.12. Test body bị ngắt giữa chừng

```bash
curl -i http://127.0.0.1:18083/single/drop-after-header
```

Primary gửi HTTP 200 header và một phần body rồi đóng socket. Nginx không thể thay response bằng backup sau khi response đã bắt đầu được gửi tới client. Client có thể thấy body thiếu hoặc lỗi kết nối; log Nginx cho biết upstream đóng sớm.

Test gap giữa các chunk:

```bash
curl -i 'http://127.0.0.1:18083/single/slow-body?gap=5'
```

Với proxy_read_timeout 2s, khoảng nghỉ 5 giây giữa hai chunk vượt timeout. Vì response header và chunk đầu có thể đã được chuyển tới client, kết quả thường là response bị truncate/connection close chứ không phải một response 504 hoàn chỉnh. Đây là test quan trọng để phân biệt timeout trước header và timeout giữa body.

### 10.13. Test client abort

```bash
curl --max-time 1 -i \
  'http://127.0.0.1:18083/single/delay-header?seconds=8'
```

curl hủy request sau một giây trong khi primary chờ tám giây. Nginx thường ghi 499 nếu phát hiện client đóng request trước khi hoàn tất. So sánh thời điểm trong access log và log primary.

### 10.14. Test connection refused

Dừng terminal primary bằng Ctrl+C. Sau đó gọi:

```bash
curl -i http://127.0.0.1:18083/single/ok
```

Nginx không kết nối được primary và thường trả 502. Qua retry pool:

```bash
curl -i http://127.0.0.1:18083/retry/ok
```

Nginx có thể chọn backup nếu primary được đánh dấu failed/unavailable hoặc retry condition cho phép. Quan sát error log và upstream variables.

Khởi động lại primary sau test để tiếp tục các bài khác.

### 10.15. Đọc access và error log

```bash
tail -n 50 /tmp/nginx-upstream-fault-lab/logs/access.log
tail -n 50 /tmp/nginx-upstream-fault-lab/logs/error.log
```

Đối chiếu status cuối, upstream address/status, connect/header/response time. Khi retry xảy ra, upstream fields có thể chứa nhiều attempt. Log primary/backup cho biết backend nào thực sự nhận request.

### 10.16. Dừng lab

Dừng đúng Nginx lab:

```bash
nginx -s quit \
  -c /tmp/nginx-upstream-fault-lab/nginx.conf \
  -p /tmp/nginx-upstream-fault-lab/
```

Sau khi Nginx thoát, dừng Python primary và backup bằng Ctrl+C ở terminal tương ứng. Xác nhận process lab đã dừng trước khi dọn thư mục. Không dùng nginx -s stop để kết luận behavior graceful.

## 11. Kiểm thử request có side effect và retry an toàn

### 11.1. Vì sao GET dễ retry hơn POST?

GET/HEAD thường được thiết kế idempotent hoặc safe theo HTTP semantics. Nếu response bị mất, client/proxy có thể thử lại mà không tạo thêm thay đổi nghiệp vụ.

POST thường tạo resource hoặc thực hiện thao tác. Nếu backend đã commit nhưng response bị mất, retry có thể tạo hai resource hoặc trừ tiền hai lần.

### 11.2. Không bật non_idempotent tùy tiện

Ví dụ không nên dùng mặc định:

```nginx
proxy_next_upstream error timeout non_idempotent;
```

Tham số non_idempotent cho phép retry một số request không idempotent đã được gửi tới upstream. Chỉ cân nhắc khi ứng dụng có idempotency protection và đã chứng minh retry semantics.

### 11.3. Idempotency key ở application

Client có thể gửi một Idempotency-Key duy nhất cho một thao tác. Backend lưu key cùng kết quả thao tác trong transaction. Khi request lặp lại với cùng key, backend trả kết quả đã lưu thay vì thực hiện side effect lần nữa.

Nginx chỉ chuyển tiếp header; nó không tự thực hiện idempotency logic.

### 11.4. Test mất response sau commit

Một bài kiểm thử có giá trị là backend ghi transaction, sau đó cố ý đóng kết nối trước response. Kiểm tra:

- Dữ liệu nghiệp vụ được ghi bao nhiêu lần.
- Client có retry không.
- Proxy có retry không.
- Idempotency key có ngăn duplicate không.
- Log có liên kết được các lần thử bằng request ID không.

Không chỉ nhìn status 502/504; cần xác minh state trong hệ thống nghiệp vụ.

## 12. Kiểm thử nâng cao và fault injection

### 12.1. Test theo lớp

| Lớp test | Ví dụ | Mục tiêu |
|---|---|---|
| Config validation | nginx -t | Bắt lỗi cú pháp và file reference |
| Component test | Python fault handler | Tạo response/status có kiểm soát |
| Proxy integration | curl qua Nginx | Xác minh status, retry, timeout |
| End-to-end | Client → LB → Nginx → app | Kiểm tra toàn bộ timeout chain |
| Resilience test | Dừng một backend | Kiểm tra failover và capacity |
| Load/fault test | Delay + concurrent requests | Phát hiện retry storm và queue saturation |

### 12.2. Network fault injection

Trong môi trường kiểm thử riêng, có thể dùng công cụ như Toxiproxy hoặc Linux traffic control để mô phỏng latency, packet loss, bandwidth limit và connection reset. Không áp dụng network impairment trên host production hoặc interface dùng chung nếu chưa có test window và isolation.

### 12.3. Kiểm thử đồng thời

Một fault có thể tác động khác nhau khi nhiều request đồng thời:

- Primary chậm khiến nhiều request retry cùng lúc.
- Backup bị quá tải do traffic dồn.
- Connection pool đầy.
- Queue depth tăng.
- Client retry đồng loạt.

Theo dõi p95/p99 latency, 5xx, active connections, backend CPU/memory và queue depth. Không chỉ kiểm thử một curl đơn lẻ.

### 12.4. Chaos testing có giới hạn

Chaos test cần blast radius rõ ràng, thời gian chạy, tiêu chí dừng và owner. Bắt đầu ở local/staging, giới hạn số instance và có rollback. Không cố tình kill backend production để kiểm tra một giả thuyết chưa được xác nhận.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| 502 ngay lập tức | Connection refused hoặc reset | Error log, port/listener, backend process |
| 502 sau khi backend nhận kết nối | Backend đóng trước response/header lỗi | Backend log, upstream prematurely closed |
| 504 sau khoảng thời gian cố định | proxy_connect/read timeout | So sánh timeout và timing |
| 503 từ backend | Ứng dụng báo unavailable/maintenance | Upstream status/body, readiness |
| 499 trong access log | Client đóng request | Client timeout, abort, browser/network |
| Retry không xảy ra | Condition không khớp hoặc response đã gửi | proxy_next_upstream, timing, error log |
| POST bị thực hiện hai lần | Retry non-idempotent hoặc client retry | Idempotency key, backend transaction |
| Backup nhận toàn bộ request | Primary bị đánh dấu unavailable hoặc không healthy | max_fails/fail_timeout, primary log |
| Primary vẫn nhận request sau lỗi | Passive failure window hoặc failure không được tính | Upstream group, fail condition, request logs |
| Slow header trả 504 | Backend chưa gửi header trong read timeout | upstream_header_time, app logs |
| Slow body trả 200 nhưng body thiếu | Timeout/close sau khi header đã gửi | curl output, Content-Length, error log |
| Curl timeout và Nginx log 499 | Client deadline ngắn hơn proxy deadline | curl --max-time, request_time |
| Retry làm tăng latency | Nhiều lần thử hoặc timeout mỗi lần quá dài | proxy_next_upstream_tries/timeout |
| Retry storm | Mọi request cùng retry vào backup | Error rate, retry count, backend saturation |
| Nginx báo no live upstreams | Không còn server khả dụng trong group | Health/failure state, upstream config |
| Test không tái hiện lỗi | Fault server không đúng network namespace/path | Bind address, container network, route |
| Nginx không hiểu directive | Version/module không hỗ trợ | nginx -V, package/module |
| Upstream fields có nhiều giá trị | Request đã thử nhiều peer | Giữ nguyên chuỗi và đối chiếu error log |

### 13.1. Đọc error log trước khi tăng timeout

Nếu thấy upstream timed out, xác định timeout ở connect, send hay read. Tăng tất cả timeout có thể chỉ làm request treo lâu hơn và chiếm connection lâu hơn.

### 13.2. Phân biệt lỗi backend và lỗi network

Connection refused thường gợi ý không có listener hoặc reject. Timeout thường gợi ý packet bị drop, backend không accept/response kịp hoặc network path chậm. Reset có thể do backend crash, process đóng socket, firewall hoặc intermediary. Kết hợp packet/network telemetry với application logs nếu cần.

### 13.3. Xác minh retry bằng upstream variables

Nếu status cuối là 200 nhưng upstream_status chứa nhiều attempt, request có thể đã fail ở primary rồi thành công ở backup. Đây là thông tin quan trọng; nếu chỉ nhìn status cuối, sự cố primary sẽ bị che khuất.

### 13.4. Không tăng timeout để che backend treo

Timeout phải phản ánh SLO và thời gian xử lý hợp lệ. Backend treo cần được điều tra; tăng timeout không chữa được deadlock, queue saturation hay dependency failure.

## 14. Bài tập vận dụng có đáp án

### Bài 1. Connection refused

Nginx không kết nối được tới port upstream vì không có listener. Status thường gặp là gì?

**Đáp án:** 502 Bad Gateway. Kiểm tra process, port, network namespace và error log.

### Bài 2. Response header chậm

Backend kết nối thành công nhưng không gửi header trong thời gian proxy_read_timeout. Status thường gặp?

**Đáp án:** 504 Gateway Timeout nếu chưa gửi response tới client.

### Bài 3. Client abort

Curl dùng --max-time và đóng kết nối trước khi Nginx hoàn tất. Nginx có thể ghi status nào?

**Đáp án:** 499 trong access log. Đây là log status nội bộ, không phải HTTP response gửi cho client.

### Bài 4. 502 và HTTP 502

Hai trường hợp này có luôn cùng nguồn không?

**Đáp án:** Không. Nginx có thể tự tạo 502 do upstream connection/response failure hoặc upstream có thể trả HTTP 502 hợp lệ.

### Bài 5. proxy_read_timeout

Directive này đo tổng thời gian response hay khoảng cách giữa các lần đọc?

**Đáp án:** Khoảng thời gian giữa hai lần đọc liên tiếp từ upstream.

### Bài 6. proxy_send_timeout

Directive này giới hạn gì?

**Đáp án:** Khoảng thời gian giữa hai lần ghi liên tiếp khi Nginx gửi request tới upstream.

### Bài 7. Retry sau header

Backend đã gửi response header và một phần body rồi đóng socket. Nginx có thể retry sang backup để thay response không?

**Đáp án:** Không thể retry nếu response đã bắt đầu được gửi tới client; client có thể nhận response thiếu/reset.

### Bài 8. proxy_next_upstream

Directive này có tự chạy health probe định kỳ không?

**Đáp án:** Không. Nó quyết định khi nào request hiện tại có thể chuyển sang upstream khác.

### Bài 9. POST retry

Vì sao retry POST có thể tạo side effect trùng?

**Đáp án:** Backend có thể đã commit nhưng response bị mất. Retry cần idempotency protection ở application.

### Bài 10. non_idempotent

Có nên thêm non_idempotent vào mọi location API không?

**Đáp án:** Không. Chỉ dùng khi nghiệp vụ có idempotency protection và retry semantics đã được kiểm thử.

### Bài 11. max_fails

max_fails/fail_timeout trong NGINX OSS thuộc loại health check nào?

**Đáp án:** Passive failure handling dựa trên request thật, không phải active probe định kỳ.

### Bài 12. Backup server

Tham số backup có nghĩa gì?

**Đáp án:** Server chỉ được dùng khi các server chính không khả dụng theo trạng thái upstream.

### Bài 13. Retry storm

Tại sao retry nhiều lần có thể làm hệ thống tệ hơn?

**Đáp án:** Nó khuếch đại traffic sang backend còn sống, tăng queue/latency và có thể làm backend dự phòng quá tải.

### Bài 14. Slow body

Backend gửi chunk mỗi 8 giây, proxy_read_timeout là 10 giây. Response có thể kéo dài hơn 10 giây tổng không?

**Đáp án:** Có, vì timeout đo khoảng nghỉ giữa các lần đọc liên tiếp, không phải tổng thời gian response.

### Bài 15. upstream_status

Vì sao upstream_status có thể chứa nhiều status?

**Đáp án:** Nginx đã thử nhiều upstream peer qua retry hoặc nhiều upstream group; mỗi lần thử có thể đóng góp một giá trị.

### Bài 16. 503

Backend trả HTTP 503 hợp lệ. Có nên coi đây là connection failure không?

**Đáp án:** Không. Đây là HTTP response từ backend; có thể cấu hình retry http_503 nếu semantics và khả năng retry phù hợp.

### Bài 17. Error log

Access log chỉ ghi 502. Cần xem gì để biết nguyên nhân?

**Đáp án:** Error log, upstream address/status/timing và backend logs để phân biệt refused, reset, invalid header hoặc timeout.

### Bài 18. Fault test

Một test failover chỉ kiểm tra response 200 từ backup đã đủ chưa?

**Đáp án:** Chưa. Cần xác nhận primary đã thực sự lỗi, Nginx đã retry, upstream variables/log thể hiện attempt và backend không nhận side effect trùng.

## 15. Checklist kiểm thử upstream failure

### Môi trường và test data

- [ ] Fault server chỉ bind loopback hoặc network lab cô lập.
- [ ] Có endpoint healthy baseline.
- [ ] Có endpoint connection close trước response.
- [ ] Có endpoint delay header.
- [ ] Có endpoint slow body theo chunk.
- [ ] Có endpoint drop sau khi gửi header/body một phần.
- [ ] Có endpoint trả HTTP 5xx.
- [ ] Có backup backend để kiểm tra retry/failover.
- [ ] PID/config/log path tách khỏi Nginx production.

### Timeout và retry

- [ ] proxy_connect_timeout được kiểm tra riêng.
- [ ] proxy_send_timeout được hiểu đúng theo khoảng cách giữa write.
- [ ] proxy_read_timeout được hiểu đúng theo khoảng cách giữa read.
- [ ] Client deadline được so sánh với proxy/backend deadline.
- [ ] proxy_next_upstream conditions được khai báo rõ.
- [ ] proxy_next_upstream_tries và proxy_next_upstream_timeout có giới hạn.
- [ ] Đã test retry off và retry on.
- [ ] Đã xác minh không retry sau khi response đã gửi tới client.
- [ ] Request non-idempotent có policy riêng.
- [ ] Retry storm và backup saturation được đánh giá.

### Quan sát và kết quả

- [ ] Access log có status và request_time.
- [ ] Log có upstream_addr/status/connect/header/response time.
- [ ] Error log đủ chi tiết trong test window.
- [ ] Backend log cho biết request có tới server nào.
- [ ] Đã phân biệt 502, 503, 504 và 499.
- [ ] Đã xác minh retry thực sự diễn ra qua upstream variables.
- [ ] Đã kiểm tra client abort và response truncation.
- [ ] Đã kiểm tra side effect/idempotency cho request ghi dữ liệu.
- [ ] Đã xác minh status, latency và backend health sau khi khôi phục.

### An toàn vận hành

- [ ] Không chạy fault injection trên production khi chưa có phê duyệt/test window.
- [ ] Có blast radius, thời gian test và điều kiện dừng.
- [ ] Không bật debug log rộng ngoài thời gian cần thiết.
- [ ] Không ghi token/password/request body nhạy cảm vào log.
- [ ] Đã dừng fault server và Nginx lab sau test.
- [ ] Không để test port hoặc process tồn tại ngoài lab.

## 16. Tổng kết

Kiểm thử upstream phải phân biệt được lỗi kết nối, response không hợp lệ, HTTP 5xx, timeout và client abort. **502** thường liên quan tới kết nối/response upstream thất bại; **504** thường xuất hiện khi upstream vượt timeout; **499** thường được Nginx ghi khi client đóng request trước khi hoàn tất. Một HTTP 503 hợp lệ từ backend là một response khác với việc không kết nối được backend.

Các timeout của Nginx kiểm soát từng giai đoạn: proxy_connect_timeout cho kết nối, proxy_send_timeout cho khoảng nghỉ giữa các lần ghi request và proxy_read_timeout cho khoảng nghỉ giữa các lần đọc response. proxy_read_timeout không phải deadline tổng. Với streaming, hãy kiểm tra khoảng im lặng giữa các chunk và chính sách reconnect.

proxy_next_upstream có thể retry một số lỗi/status khi response chưa bắt đầu gửi tới client. Retry cần giới hạn số lần/thời gian và phù hợp với semantics của request. Đặc biệt, không retry thao tác có side effect một cách tùy tiện; dùng idempotency key và transaction logic ở application. Retry storm có thể làm backend còn khỏe bị quá tải.

Một test tốt kiểm tra cả response client, Nginx access/error log, upstream variables và backend logs. Lab fault server giúp tái hiện lỗi trước header, slow header, slow body, connection close, HTTP 503 và failover primary/backup. Sau khi khôi phục, xác nhận error rate/latency trở lại baseline và dừng toàn bộ process lab.

## Tài liệu tham khảo

- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — Logging](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [NGINX — Debugging log](https://nginx.org/en/docs/debugging_log.html)
- [NGINX — NGINX Plus health checks](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/)
- [curl — man page](https://curl.se/docs/manpage.html)
- [Python — http.server](https://docs.python.org/3/library/http.server.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
