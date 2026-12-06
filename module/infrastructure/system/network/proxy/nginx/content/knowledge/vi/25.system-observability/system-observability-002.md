# Trang stub_status và ý nghĩa của các số liệu kết nối

## 1. stub_status cung cấp tín hiệu gì?

Nginx có module `ngx_http_stub_status_module` để công bố một trang trạng thái HTTP dạng văn bản. Trang này hiển thị số kết nối client đang hoạt động, số kết nối đã chấp nhận/đã xử lý và tổng số request đã nhận. Nó cũng chia kết nối hiện tại thành ba trạng thái: `Reading`, `Writing` và `Waiting`.

Các số liệu này hữu ích khi cần trả lời nhanh:

- Nginx hiện đang giữ bao nhiêu kết nối client?
- Kết nối đang ở giai đoạn đọc request, gửi response hay chờ request tiếp theo?
- Số kết nối mới và số request tăng nhanh tới mức nào?
- Có dấu hiệu giới hạn tài nguyên khiến Nginx không xử lý hết kết nối đã chấp nhận hay không?
- Kết nối keep-alive có đang chiếm phần lớn số kết nối hiện tại không?

`stub_status` là một bề mặt quan sát cơ bản. Nó không thay thế access log, error log, metrics hệ điều hành hoặc kiểm tra sức khỏe từng upstream. Một trang trạng thái cho biết Nginx đang có bao nhiêu kết nối; các log và công cụ khác mới giúp xác định request nào chậm, backend nào lỗi hoặc máy chủ đang thiếu CPU, RAM, socket hay file descriptor.

Bài thuộc chương **Quan sát hệ thống** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Kiểm tra Nginx có hỗ trợ `stub_status` hay không.
2. Tạo endpoint trạng thái chỉ cho phép nguồn giám sát truy cập.
3. Giải thích `Active connections`, `Reading`, `Writing`, `Waiting`.
4. Phân biệt bộ đếm `accepts`, `handled` và `requests`.
5. Tính tốc độ kết nối/request từ hai lần lấy mẫu.
6. Diễn giải các mẫu số liệu phổ biến mà không kết luận vội.
7. Hiểu giới hạn của stub status với keep-alive, HTTP/2 và upstream.
8. Kết hợp stub status với access log, error log và metrics hệ điều hành.

## 2. Kiểm tra module và cú pháp

Module `ngx_http_stub_status_module` không được build mặc định trong mọi bản Nginx. Tài liệu chính thức chỉ ra module này cần tùy chọn build `--with-http_stub_status_module`. Một số bản phân phối cung cấp module dưới dạng package riêng hoặc dynamic module.

Kiểm tra thông tin build:

```bash
nginx -V 2>&1
```

Tìm `--with-http_stub_status_module` trong các tham số configure. Nếu hệ thống dùng dynamic module, kiểm tra cấu hình `load_module` và package module tương ứng. Không tải module từ một phiên bản hoặc build khác với binary Nginx đang chạy.

Nếu directive `stub_status` bị báo `unknown directive`, hãy kiểm tra:

- Binary đang chạy có module stub status hay không.
- Module dynamic đã được cài và load trước khi dùng directive hay chưa.
- Service đang chạy có đúng binary và file cấu hình mà bạn vừa kiểm tra không.

Cú pháp hiện đại:

```nginx
stub_status;
```

Directive này được phép trong context `server` và `location`. Từ Nginx 1.7.5, cú pháp không còn cần tham số `on`; cú pháp cũ `stub_status on` chỉ dành cho phiên bản rất cũ. Với hệ thống hiện đại, dùng `stub_status;`.

## 3. Tạo endpoint trạng thái an toàn

Một endpoint trạng thái không nên mở công khai trên Internet. Dù không chứa dữ liệu nghiệp vụ, số kết nối và nhịp request có thể tiết lộ thông tin vận hành. Hãy chỉ cho phép localhost, mạng quản trị hoặc máy giám sát truy cập.

### 3.1. Chỉ phục vụ trên loopback

Ví dụ dành cho Nginx và collector chạy cùng máy:

```nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /basic_status {
        stub_status;
        access_log off;

        allow 127.0.0.1;
        allow ::1;
        deny all;
    }
}
```

`listen 127.0.0.1:8081` giới hạn socket vào loopback. `location = /basic_status` là exact match cho một endpoint duy nhất. `allow` và `deny` là lớp kiểm soát bổ sung; `access_log off` tránh ghi một dòng access log cho mỗi lần scraper lấy mẫu.

Kiểm tra cấu hình và tải lại:

```bash
sudo nginx -t
sudo nginx -s reload
curl -i http://127.0.0.1:8081/basic_status
```

Kết quả mong đợi là HTTP 200 với nội dung trạng thái dạng text. Nếu nhận 404, kiểm tra server block/port và exact location. Nếu nhận 403, kiểm tra địa chỉ nguồn và thứ tự allow/deny. Nếu nhận 500 hoặc lỗi cấu hình, đọc error log và chạy `nginx -t`.

### 3.2. Collector ở máy khác

Nếu hệ thống giám sát ở máy khác, không bind endpoint vào địa chỉ public. Hãy bind vào địa chỉ private dành cho quản trị, cho phép đúng CIDR hoặc IP scraper, đồng thời giới hạn bằng firewall/security group:

```nginx
server {
    listen 10.20.0.10:8081;
    server_name nginx-metrics.internal;

    location = /basic_status {
        stub_status;
        access_log off;

        allow 10.20.5.25;
        deny all;
    }
}
```

Thay địa chỉ ví dụ bằng IP thực của Nginx và collector. Bảo đảm route quản trị không đi qua Internet công cộng. Nếu Nginx đứng sau proxy, `allow`/`deny` kiểm tra địa chỉ client mà Nginx nhìn thấy; chỉ cấu hình Real IP khi chuỗi proxy được kiểm soát và các proxy tin cậy được khai báo chính xác.

Không dùng `allow all` cho endpoint trạng thái công khai. Nếu cần xác thực bổ sung, có thể đặt Basic Authentication hoặc cơ chế xác thực ở lớp mạng quản trị, nhưng vẫn nên giữ allowlist và firewall.

### 3.3. Kiểm tra phản hồi

Một phản hồi mẫu có dạng:

```text
Active connections: 3
server accepts handled requests
 10 10 14
Reading: 0 Writing: 1 Waiting: 2
```

Dòng tiêu đề thứ hai mô tả ba bộ đếm theo đúng thứ tự:

1. `accepts`
2. `handled`
3. `requests`

Dòng cuối là ảnh chụp số kết nối hiện tại ở ba trạng thái. Đây là snapshot tại thời điểm lấy mẫu; vài mili giây sau các giá trị có thể đã thay đổi.

## 4. Ý nghĩa của các số liệu kết nối hiện tại

### 4.1. Active connections

`Active connections` là số kết nối client hiện đang hoạt động, bao gồm cả kết nối ở trạng thái `Waiting`.

Một cách kiểm tra trực giác là so sánh:

```text
Active connections ≈ Reading + Writing + Waiting
```

Các trạng thái được lấy mẫu tại cùng thời điểm nên tổng thường tương ứng với active connections. Khi đọc số liệu, coi đây là quan hệ kiểm tra tính hợp lý; đừng dùng một snapshot đơn lẻ để kết luận có rò rỉ kết nối.

Active cao không tự động có nghĩa hệ thống quá tải. Một Nginx phục vụ nhiều client keep-alive hoặc kết nối dài có thể có active cao nhưng CPU thấp và latency tốt. Cần xem xu hướng theo thời gian, số worker, giới hạn connection, file descriptor và độ trễ.

### 4.2. Reading

`Reading` là số kết nối mà Nginx đang đọc request header từ client.

Reading tăng ngắn trong lúc có traffic là bình thường. Nếu số này thường xuyên cao hoặc tồn tại lâu, kiểm tra:

- Client gửi header chậm hoặc không hoàn tất.
- Nhiều kết nối mới tới cùng lúc.
- Kết nối mạng có độ trễ hoặc packet loss.
- `client_header_timeout` và cấu hình xử lý header.
- Tình trạng bất thường như slow-header traffic.

`Reading` không phải số request body đang upload. Chỉ số này mô tả giai đoạn đọc request header.

### 4.3. Writing

`Writing` là số kết nối mà Nginx đang ghi response về client.

Writing có thể tăng khi Nginx đang gửi nhiều response, phục vụ file lớn, streaming hoặc khi client nhận dữ liệu chậm. Nếu Writing cao kéo dài, đối chiếu:

- Kích thước response và tốc độ client.
- `$request_time` và `$body_bytes_sent` trong access log.
- Response buffering và temporary file nếu dùng reverse proxy.
- Network throughput, retransmission và send queue của hệ điều hành.
- Các kết nối dài như WebSocket hoặc streaming theo thiết kế ứng dụng.

Writing cao không chứng minh backend chậm. Nginx có thể đã nhận response nhanh nhưng phải mất nhiều thời gian gửi dữ liệu tới client.

### 4.4. Waiting

`Waiting` là số kết nối client idle đang chờ request tiếp theo, thường là kết nối keep-alive.

Waiting cao có thể là dấu hiệu tích cực: client tái sử dụng kết nối thay vì tạo TCP/TLS handshake mới cho mọi request. Tuy nhiên, keep-alive cũng giữ connection slot và file descriptor trong một khoảng thời gian.

Khi Waiting tăng bất thường, xem xét:

- `keepalive_timeout` và `keepalive_requests`.
- Số lượng client đồng thời và hành vi tái sử dụng kết nối.
- `worker_connections`, `worker_rlimit_nofile` và giới hạn file descriptor của hệ điều hành.
- Số kết nối ở trạng thái ESTABLISHED trên hệ điều hành.

Không giảm `keepalive_timeout` chỉ để làm số Waiting thấp đi. Keep-alive quá ngắn có thể làm tăng connection churn, TCP handshake và TLS handshake. Điều chỉnh dựa trên capacity và workload thực tế.
## 5. Ý nghĩa của accepts, handled và requests

Ba bộ đếm ở dòng giữa là tổng tích lũy, khác với ba số kết nối hiện tại.

### 5.1. accepts

`accepts` là tổng số kết nối client mà Nginx đã chấp nhận kể từ khi bộ đếm bắt đầu. Nó đếm kết nối, không đếm HTTP request.

Một client có thể mở một kết nối rồi gửi nhiều request trên cùng kết nối. Vì vậy, accepts không nhất thiết tăng một đơn vị cho mỗi lần người dùng tải trang hoặc gọi API.

### 5.2. handled

`handled` là tổng số kết nối Nginx đã xử lý. Thông thường `handled` bằng `accepts`. Hai giá trị có thể khác nhau khi một số giới hạn tài nguyên bị chạm tới, ví dụ `worker_connections`.

Nếu `accepts` tăng nhanh hơn `handled`, đó là tín hiệu cần điều tra capacity và giới hạn kết nối. Tuy nhiên, stub status không cung cấp một bộ đếm `dropped` riêng; không diễn giải chênh lệch này như một số dropped chính xác. Hãy đối chiếu error log, giới hạn worker và socket/file descriptor của hệ điều hành.

### 5.3. requests

`requests` là tổng số HTTP request client đã gửi tới Nginx.

Một kết nối keep-alive có thể mang nhiều request. HTTP/2 còn cho phép nhiều stream/request đồng thời trên cùng một kết nối. Do đó:

- `requests` thường lớn hơn `accepts` khi kết nối được tái sử dụng.
- Tỷ lệ `requests / accepts` là một chỉ báo thô về số request trên mỗi kết nối trong một khoảng đo.
- Active connections không phải số request đang được xử lý đồng thời.
- `stub_status` không hiển thị số HTTP/2 stream đang chạy hoặc phân rã theo từng virtual host.

Không so sánh trực tiếp requests với active connections như hai đại lượng cùng loại.

### 5.4. Phân biệt snapshot và bộ đếm tích lũy

| Dòng | Trường | Loại số liệu | Ý nghĩa |
|---|---|---|---|
| 1 | Active connections | Hiện tại | Số kết nối client đang hoạt động |
| 2 | Reading | Hiện tại | Đang đọc request header |
| 2 | Writing | Hiện tại | Đang gửi response |
| 2 | Waiting | Hiện tại | Kết nối idle keep-alive |
| 3 | accepts | Tổng tích lũy | Kết nối client được chấp nhận |
| 3 | handled | Tổng tích lũy | Kết nối đã được xử lý |
| 3 | requests | Tổng tích lũy | HTTP request đã nhận |

Snapshot có thể dao động lên xuống liên tục. Bộ đếm tích lũy thường tăng; nếu một bộ đếm giảm so với lần đọc trước, có thể đã có restart/redeploy hoặc một lần reset bộ đếm. Không tính delta qua ranh giới reset như thể đó là traffic âm.

## 6. Tính tốc độ từ hai lần lấy mẫu

Một trang `stub_status` không hiển thị trực tiếp request/giây hoặc connection/giây. Muốn tính tốc độ, cần đọc hai snapshot cách nhau một khoảng thời gian đã biết.

Giả sử tại thời điểm `t1`:

```text
accepts  = 10000
handled  = 10000
requests = 25000
```

Sau 10 giây, tại `t2`:

```text
accepts  = 10200
handled  = 10200
requests = 28600
```

Khi đó:

```text
new connections per second
= (10200 - 10000) / 10
= 20 connections/s

requests per second
= (28600 - 25000) / 10
= 360 requests/s

requests per accepted connection
= (28600 - 25000) / (10200 - 10000)
= 18 requests/connection
```

Đây là số trung bình trên cửa sổ 10 giây. Tăng hoặc giảm thời gian lấy mẫu sẽ thay đổi độ mịn và độ nhạy của số liệu. Khoảng lấy mẫu quá ngắn dễ dao động; quá dài có thể che mất burst ngắn.

### 6.1. Cách tính tổng quát

Với hai snapshot cách nhau `Δt` giây:

```text
accepts_per_second
= (accepts_t2 - accepts_t1) / Δt

requests_per_second
= (requests_t2 - requests_t1) / Δt

handled_per_second
= (handled_t2 - handled_t1) / Δt
```

Nếu bộ đếm tại `t2` nhỏ hơn `t1`, đánh dấu khoảng đo không hợp lệ và lấy baseline mới. Không dùng delta âm để tạo metric.

### 6.2. Đọc tỷ lệ requests/accepts

Nếu trong một khoảng đo có 1.000 request và 100 kết nối mới, tỷ lệ thô là 10 request trên mỗi kết nối mới. Tỷ lệ tăng có thể phản ánh keep-alive hoặc HTTP/2 đang tái sử dụng kết nối tốt hơn.

Đây không phải tỷ lệ hiệu quả tuyệt đối. Kết quả còn chịu ảnh hưởng của kết nối tồn tại từ trước cửa sổ đo, request kéo dài qua ranh giới lấy mẫu, HTTP/2 multiplexing và client reconnect. Hãy dùng nó như tín hiệu xu hướng thay vì KPI độc lập.

Nếu số kết nối mới trong cửa sổ đo bằng 0, tỷ lệ này không xác định; request vẫn có thể đi qua các kết nối đã được mở từ trước. Không thay mẫu số 0 bằng 1 để tạo ra một con số giả.

## 7. Diễn giải mẫu số liệu và chẩn đoán

| Quan sát | Cách hiểu ban đầu | Điều cần kiểm tra tiếp |
|---|---|---|
| Active tăng, Reading tăng | Nhiều kết nối mới hoặc client gửi header chậm | Connection rate, client header timeout, network |
| Active tăng, Writing tăng | Nhiều response đang được gửi hoặc client nhận chậm | Response size, request time, network send queue |
| Active tăng, Waiting tăng | Nhiều kết nối keep-alive idle | Keep-alive policy, client population, worker connection capacity |
| Waiting cao nhưng CPU/latency ổn định | Có thể là tái sử dụng kết nối bình thường | File descriptor, worker_connections và xu hướng dài hạn |
| accepts tăng nhưng handled không tăng tương ứng | Có thể chạm giới hạn tài nguyên | Error log, worker_connections, file descriptor limit |
| requests/s tăng nhưng accepts/s ổn định | Có thể nhiều request hơn trên kết nối hiện có | Keep-alive, HTTP/2, workload client |
| Active luôn tăng và không giảm sau đỉnh tải | Kết nối dài, client chậm hoặc kết nối không được giải phóng | WebSocket/stream, timeout, OS socket state |
| stub_status không truy cập được | Endpoint, module hoặc ACL có vấn đề | nginx -t, nginx -V, listener, allow/deny và error log |

### 7.1. Kết nối client không đồng nghĩa kết nối upstream

`stub_status` báo trạng thái kết nối client tới Nginx. Khi Nginx proxy request, nó còn có thể mở một kết nối riêng tới upstream. Trang này không cho biết trực tiếp số kết nối backend, số peer đang lỗi hay số request đang chờ upstream.

Để điều tra backend, kết hợp access log với `$upstream_addr`, `$upstream_status`, `$upstream_connect_time`, `$upstream_header_time` và `$upstream_response_time`. Nếu cần số liệu chi tiết theo upstream peer, cần cơ chế giám sát upstream phù hợp với phiên bản/edition Nginx và kiến trúc triển khai.

### 7.2. Active connections và worker_connections

`worker_connections` giới hạn số kết nối đồng thời mà một worker có thể mở; giới hạn này bao gồm kết nối tới client và upstream. Một request proxy có thể tiêu thụ một connection slot phía client và một slot phía upstream trong lúc hai kết nối cùng tồn tại.

Vì vậy, không lấy `Active connections` chia thẳng cho `worker_processes × worker_connections` rồi coi kết quả là phần trăm capacity chính xác. Cần tính cả kết nối upstream, listener, keep-alive, kết nối nội bộ và giới hạn file descriptor của hệ điều hành. `stub_status` chỉ cho biết phía client nên không thể thay thế phép đo connection usage đầy đủ.

### 7.3. Keep-alive và kết nối dài

Waiting là idle keep-alive, trong khi WebSocket hoặc stream có thể giữ kết nối lâu ở trạng thái đang hoạt động. Các ứng dụng này làm thay đổi phân bố Reading/Writing/Waiting theo cách khác API request/response ngắn.

Khi thấy active cao, hãy phân loại workload trước khi điều chỉnh timeout. Giảm timeout có thể giải phóng connection slot nhưng cũng làm client phải kết nối lại thường xuyên, tăng CPU và handshake. Tăng timeout có thể cải thiện tái sử dụng kết nối nhưng cần nhiều connection slot và file descriptor hơn.

## 8. Kết hợp stub_status với log và metrics hệ điều hành

### 8.1. Log các biến trạng thái

Module cung cấp các biến có thể dùng trong `log_format`:

- `$connections_active`
- `$connections_reading`
- `$connections_writing`
- `$connections_waiting`

Các biến này có từ Nginx 1.3.14. Có thể ghi một mẫu trạng thái mỗi khi endpoint được gọi:

```nginx
http {
    log_format connection_sample
        '$time_iso8601 '
        'active=$connections_active '
        'reading=$connections_reading '
        'writing=$connections_writing '
        'waiting=$connections_waiting';

    server {
        listen 127.0.0.1:8081;

        location = /basic_status {
            stub_status;
            access_log /var/log/nginx/connection-sample.log connection_sample;
            allow 127.0.0.1;
            deny all;
        }
    }
}
```

Trong ví dụ này, access log được bật cho endpoint để tạo một mẫu mỗi lần collector gọi. Nếu không cần log mẫu, dùng `access_log off` như cấu hình trước. Tránh scrape quá dày chỉ để tạo nhiều dòng log; chọn chu kỳ phù hợp với độ phân giải giám sát.

### 8.2. Đối chiếu với hệ điều hành

Trên Linux, các lệnh sau giúp xem giới hạn và trạng thái socket:

```bash
ss -s
ss -tan state established
ulimit -n
cat /proc/$(cat /run/nginx.pid)/limits
```

Tùy hệ thống, đường dẫn PID có thể khác; dùng đúng `pid` path trong cấu hình Nginx và quyền đọc tương ứng. `ulimit -n` hiển thị giới hạn của shell hiện tại, không nhất thiết là giới hạn process Nginx đang chạy. `/proc/<pid>/limits` cho biết giới hạn process cụ thể.

Có thể dùng thêm:

```bash
pidstat -u -r -d -p ALL 1
iostat -xz 1
vmstat 1
```

Các công cụ này cho CPU, memory, I/O, run queue và trạng thái hệ thống. Chúng giúp phân biệt số kết nối cao do traffic hợp lệ với tình trạng máy chủ bị nghẽn tài nguyên.

### 8.3. Tích hợp collector

Một collector có thể poll `/basic_status`, parse các dòng số liệu và xuất time series. Ví dụ các metric nên lưu:

| Metric | Nguồn | Loại |
|---|---|---|
| `nginx_connections_active` | Active connections | Gauge |
| `nginx_connections_reading` | Reading | Gauge |
| `nginx_connections_writing` | Writing | Gauge |
| `nginx_connections_waiting` | Waiting | Gauge |
| `nginx_connections_accepted_total` | accepts | Counter |
| `nginx_connections_handled_total` | handled | Counter |
| `nginx_http_requests_total` | requests | Counter |

Gauge là giá trị hiện tại, có thể tăng hoặc giảm. Counter là tổng tích lũy; hệ thống metrics nên tính rate từ delta/counter function và xử lý counter reset. Tên metric ở bảng là tên gợi ý cho collector, không phải tên endpoint hoặc tên biến Nginx bắt buộc.

Nếu dùng Prometheus, một exporter có thể đọc stub status và chuyển dữ liệu sang định dạng metrics. Hãy bảo vệ endpoint nguồn và exporter; không công khai trang trạng thái chỉ để scraper bên ngoài truy cập trực tiếp.
## 9. Những giới hạn cần nhớ

`stub_status` chỉ cung cấp một tập nhỏ số liệu kết nối và bộ đếm request. Nó không hiển thị:

- CPU, RAM, disk I/O hoặc file descriptor usage.
- Số response theo mã 2xx/3xx/4xx/5xx.
- Latency p50/p95/p99.
- Số request đang xử lý theo từng location hoặc virtual host.
- Trạng thái và latency của từng upstream peer.
- Cache hit ratio, byte in/out hoặc request queue.
- Số HTTP/2 stream đồng thời.

Muốn có các dữ liệu này, kết hợp access log, error log, metrics hệ điều hành, application metrics và exporter/API giám sát phù hợp. Nginx Plus có API trạng thái mở rộng; đó là tính năng khác với `stub_status` cơ bản trong Nginx Open Source. Không suy diễn dữ liệu không có trong trang stub status.

## 10. Lab: quan sát trạng thái khi có kết nối và request

Lab chạy một Nginx listener riêng trên loopback, sau đó gửi request để quan sát bộ đếm. Các lệnh là hướng dẫn thực hành; chưa chạy trên môi trường thật trong lúc biên soạn bài.

### 10.1. Thêm status endpoint

Trong cấu hình Nginx, thêm server block sau vào context `http`:

```nginx
server {
    listen 127.0.0.1:18081;
    server_name localhost;

    location = /basic_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }

    location / {
        default_type text/plain;
        return 200 "nginx lab\n";
    }
}
```

Nếu module chưa có, cài/build đúng module trước. Nếu Nginx đã có `http`, không tạo một block `http` lồng nhau.

### 10.2. Kiểm tra và lấy snapshot đầu tiên

```bash
sudo nginx -t
sudo nginx -s reload
curl -s http://127.0.0.1:18081/basic_status
```

Ghi lại ba counter và các trạng thái hiện tại. Gửi một số request:

```bash
for n in 1 2 3 4 5; do
    curl -s http://127.0.0.1:18081/
done

curl -s http://127.0.0.1:18081/basic_status
```

`requests` sẽ tăng theo các request được gửi. `accepts` chỉ tăng khi có kết nối client mới được chấp nhận; curl trong vòng lặp có thể mở kết nối mới cho từng lần gọi vì mỗi tiến trình curl riêng không dùng chung connection pool.

### 10.3. Quan sát keep-alive

Có thể dùng một client giữ kết nối hoặc công cụ HTTP hỗ trợ keep-alive để gửi nhiều request trên cùng kết nối. So sánh `accepts` và `requests` trước/sau.

Khi kết nối được tái sử dụng, requests có thể tăng nhiều hơn accepts. Sau khi client ngừng gửi request, kết nối keep-alive có thể xuất hiện trong `Waiting` cho tới khi timeout hoặc client đóng kết nối.

### 10.4. Quan sát kết nối đang chờ

Mở một kết nối TCP tới listener và giữ nó mở mà chưa gửi request header hoàn chỉnh. Ví dụ dùng `nc` nếu hệ thống có cài:

```bash
nc 127.0.0.1 18081
```

Trong terminal khác, gọi status endpoint. Kết nối đang gửi dở header có thể làm `Reading` tăng. Kết quả phụ thuộc cách client và hệ điều hành gửi dữ liệu; không giữ kết nối thử nghiệm quá lâu trên môi trường dùng chung.

Sau đó gửi một request HTTP hoàn chỉnh hoặc đóng kết nối bằng `Ctrl+C`, rồi quan sát lại trạng thái.

### 10.5. Dọn lab

Gỡ riêng server block lab đã thêm, chạy `nginx -t` rồi reload cấu hình hợp lệ. Chỉ dừng hoặc xóa tài nguyên do bạn tạo cho lab. Không thay đổi listener hoặc endpoint status của môi trường production.

## 11. Bài tập tự kiểm tra

1. **Active connections:** Active có bao gồm Waiting không?  
   **Đáp án:** Có. Active là tổng kết nối client đang hoạt động, bao gồm kết nối idle keep-alive ở trạng thái Waiting.

2. **Reading:** Reading mô tả giai đoạn nào?  
   **Đáp án:** Nginx đang đọc request header từ client; không phải số upload body đang truyền.

3. **Writing:** Writing cao kéo dài có thể gợi ý điều gì?  
   **Đáp án:** Nhiều response đang gửi, client nhận chậm, response lớn hoặc streaming; cần đối chiếu request time và network.

4. **Waiting:** Waiting cao luôn là lỗi không?  
   **Đáp án:** Không. Nó có thể phản ánh keep-alive đang tái sử dụng kết nối tốt; cần xem thêm connection capacity và file descriptor.

5. **accepts và requests:** Vì sao requests có thể lớn hơn accepts?  
   **Đáp án:** Một kết nối keep-alive có thể mang nhiều request; HTTP/2 còn multiplex nhiều stream/request trên một kết nối.

6. **handled:** accepts tăng nhanh hơn handled gợi ý điều gì?  
   **Đáp án:** Có thể Nginx chạm giới hạn tài nguyên như worker_connections; stub status không cung cấp bộ đếm dropped riêng.

7. **Tốc độ:** requests tăng từ 5.000 lên 8.000 trong 15 giây. Request rate trung bình là bao nhiêu?  
   **Đáp án:** (8.000 − 5.000) / 15 = 200 request/giây.

8. **Counter reset:** Nếu counter hiện tại nhỏ hơn snapshot trước thì nên làm gì?  
   **Đáp án:** Xem khoảng đo là bị reset, lấy baseline mới và không tính delta qua ranh giới đó.

9. **Upstream:** stub_status có cho biết backend nào đang chậm không?  
   **Đáp án:** Không. Cần dùng `$upstream_*` trong access log hoặc cơ chế giám sát upstream khác.

10. **HTTP/2:** Active connections có bằng số HTTP request đang chạy không?  
    **Đáp án:** Không. Một kết nối HTTP/2 có thể chứa nhiều stream/request đồng thời.

## 12. Checklist và tài liệu tham khảo

Trước khi dùng `stub_status` trong vận hành, hãy kiểm tra:

- [ ] Binary Nginx có `ngx_http_stub_status_module`.
- [ ] Dùng cú pháp hiện đại `stub_status;`.
- [ ] Endpoint dùng exact location và chỉ mở trên loopback hoặc mạng quản trị.
- [ ] Có allowlist và firewall phù hợp; không mở status page ra Internet.
- [ ] Collector có thể truy cập và parse phản hồi.
- [ ] Đã phân biệt gauge hiện tại với counter tích lũy.
- [ ] Đã tính requests/s và accepts/s bằng delta theo thời gian.
- [ ] Đã xử lý counter reset trước khi tính rate.
- [ ] Hiểu `Active = Reading + Writing + Waiting` như kiểm tra snapshot.
- [ ] Không coi Waiting cao là lỗi nếu keep-alive đang hoạt động bình thường.
- [ ] Đã đối chiếu `accepts` và `handled` với giới hạn worker/file descriptor.
- [ ] Không dùng active connections làm số request đồng thời, nhất là với HTTP/2.
- [ ] Đã kết hợp access log, error log và metrics hệ điều hành.
- [ ] Không kỳ vọng stub status cung cấp latency hoặc trạng thái từng upstream.
- [ ] `nginx -t` thành công trước reload.

Tài liệu tham khảo chính thức:

- [Nginx — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): cú pháp, context, các bộ đếm và biến kết nối.
- [Nginx — ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html): giới hạn truy cập theo địa chỉ client.
- [Nginx — Beginner’s Guide](https://nginx.org/en/docs/beginners_guide.html): kiểm tra cấu hình và reload an toàn.
- [Nginx — ngx_http_api_module](https://nginx.org/en/docs/http/ngx_http_api_module.html): tham khảo sự khác biệt giữa stub status cơ bản và API trạng thái mở rộng của Nginx Plus.

**Ghi nhớ:** `stub_status` là ảnh chụp kết nối client cùng ba counter tổng. `Active` bao gồm `Reading`, `Writing` và `Waiting`; `accepts` đếm kết nối, `requests` đếm HTTP request. Hãy lấy mẫu theo thời gian để tính rate, đọc xu hướng thay vì một snapshot, bảo vệ endpoint và kết hợp log/metrics khác trước khi kết luận Nginx đang thiếu tài nguyên.
