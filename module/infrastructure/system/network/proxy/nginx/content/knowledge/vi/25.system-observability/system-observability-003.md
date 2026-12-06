# Thu thập số liệu bằng exporter và phân biệt nguồn số liệu theo phiên bản

Khi Nginx đứng trước một hoặc nhiều backend, log giúp điều tra từng request nhưng chưa đủ để theo dõi xu hướng tải theo thời gian. Đội vận hành cần biết số kết nối đang hoạt động, tốc độ request, mức sử dụng tài nguyên, trạng thái upstream và khả năng thu thập dữ liệu ổn định qua nhiều máy chủ. Một cách phổ biến là dùng **exporter** để chuyển số liệu mà Nginx cung cấp thành định dạng Prometheus có thể scrape, lưu trữ và truy vấn.

Nguồn số liệu phụ thuộc vào edition và phiên bản Nginx. **NGINX Open Source** thường cung cấp số liệu cơ bản qua module **stub_status**. **NGINX Plus** có API giám sát với nhiều thông tin chi tiết hơn về upstream, cache và các tính năng khác. Exporter phải tương thích với nguồn dữ liệu và API schema đang dùng; tên metric và nhãn cũng cần được kiểm tra theo phiên bản exporter.

Bài học này trình bày kiến trúc thu thập, cách cấu hình endpoint trạng thái, triển khai NGINX Prometheus Exporter, phân biệt số liệu OSS và Plus, cách đọc metric và những nguồn bổ sung cần thiết để quan sát toàn hệ thống.

## 1. Kiến trúc thu thập số liệu

Một luồng thu thập thường có bốn thành phần:

1. **Nginx** cung cấp dữ liệu trạng thái qua stub_status hoặc NGINX Plus API.
2. **Exporter** đọc endpoint trạng thái, chuyển dữ liệu thành metric theo định dạng Prometheus và công bố endpoint /metrics.
3. **Prometheus** định kỳ scrape /metrics, gắn nhãn target và lưu chuỗi thời gian.
4. **Dashboard và cảnh báo** truy vấn dữ liệu để hiển thị xu hướng, phát hiện bất thường và thông báo cho người vận hành.

Sơ đồ tổng quát:

~~~mermaid
flowchart LR
    N[Nginx OSS: stub_status] --> E[NGINX Prometheus Exporter]
    P[NGINX Plus: Monitoring API] --> E
    E -->|/metrics| M[Prometheus]
    M --> G[Dashboard và Alerting]
    O[Node Exporter / cAdvisor] --> M
    A[Metrics của ứng dụng] --> M
~~~

Exporter không tự tạo ra mọi số liệu của hệ thống. Nó chỉ chuyển tiếp và chuẩn hóa những thông tin có sẵn từ nguồn mà nó đọc. Ví dụ, exporter đọc stub_status không thể tự biết CPU của máy chủ, thời gian truy vấn cơ sở dữ liệu hoặc p95 latency của từng API. Những dữ liệu đó cần được thu thập từ node exporter, container runtime, ứng dụng hoặc hệ thống tracing/APM.

### 1.1. Phân biệt metric, log và trace

| Loại dữ liệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Metric | Hệ thống đang hoạt động ở mức nào và xu hướng thay đổi ra sao? | Request/giây, kết nối active, CPU, memory |
| Log | Một sự kiện hoặc request cụ thể đã xảy ra điều gì? | Status 502, upstream timeout, lỗi TLS |
| Trace | Một request đi qua những thành phần nào và mất thời gian ở đâu? | Gateway, service, database, dependency |
| Profile | CPU hoặc bộ nhớ được tiêu thụ ở đoạn code nào? | Hàm xử lý chiếm CPU, allocation gây tăng RAM |

Metric phù hợp với dashboard và cảnh báo theo thời gian. Log hữu ích khi cần xem chi tiết một request. Trace cho thấy thời gian phân bổ qua các dịch vụ. Không nên cố thay thế cả ba bằng một exporter Nginx.

## 2. Phân biệt nguồn số liệu theo edition và phiên bản

Không phải mọi bản Nginx đều cung cấp cùng một tập dữ liệu. Trước khi cài exporter, xác định chính xác Nginx đang chạy edition nào, phiên bản nào và module nào có sẵn.

| Nguồn | Edition/phạm vi | Dữ liệu chính | Giới hạn cần biết |
|---|---|---|---|
| **stub_status** | NGINX Open Source và các bản build có module tương ứng | Tổng kết nối accepted/handled, request tổng, active, reading, writing, waiting | Chỉ cung cấp trạng thái tổng quan; không có latency theo endpoint hoặc thống kê chi tiết từng upstream peer |
| **NGINX Plus Monitoring API** | NGINX Plus có API giám sát được cấu hình | Kết nối, request, upstream peer, server zone, cache zone và các số liệu khác tùy API version/tính năng | Schema và tập metric phụ thuộc phiên bản API, edition và tính năng được bật |
| **Legacy status endpoint** | Một số cấu hình hoặc phiên bản cũ | Dữ liệu trạng thái theo module cũ | Không nên giả định schema giống NGINX Plus API hiện hành |
| **Application metrics** | Ứng dụng chạy sau Nginx | Request theo route, lỗi nghiệp vụ, latency histogram, queue, DB và dependency | Cần instrumentation ở ứng dụng |
| **Node/container metrics** | Máy chủ hoặc container chạy Nginx | CPU, RAM, network, disk, file descriptor, giới hạn cgroup | Không mô tả trực tiếp logic request của Nginx |

### 2.1. NGINX Open Source và stub_status

Module **ngx_http_stub_status_module** cung cấp một trang trạng thái ngắn. Module này không nhất thiết có trong mọi binary tự build; cần kiểm tra tham số build. Nhiều package phân phối đã bật sẵn, nhưng vẫn phải xác nhận thay vì giả định.

Kiểm tra phiên bản và tham số build:

~~~bash
nginx -v
nginx -V 2>&1
~~~

Tìm **--with-http_stub_status_module** trong configure arguments. Nếu module không có, cần dùng package phù hợp hoặc build Nginx với module này theo quy trình triển khai của môi trường.

stub_status cung cấp số liệu tổng quan cho instance Nginx. Nó hữu ích để theo dõi kết nối và request ở mức cơ bản, nhưng không phải API giám sát đầy đủ cho từng virtual host hoặc backend.

### 2.2. NGINX Plus và Monitoring API

NGINX Plus cung cấp API giám sát có cấu trúc, có thể trả về dữ liệu chi tiết hơn stub_status, chẳng hạn trạng thái upstream server, server zone, cache zone và các thống kê liên quan tới tính năng đang sử dụng.

API được bật trong một location thuộc cấu hình HTTP. Ví dụ read-only:

~~~nginx
server {
    listen 127.0.0.1:8082;
    server_name localhost;

    location /api/ {
        api;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Directive **api** ở chế độ mặc định cung cấp quyền đọc. Exporter chỉ cần đọc dữ liệu nên không bật quyền ghi. Không cấu hình **api write=on** cho endpoint chỉ phục vụ monitoring.

NGINX Plus API có phiên bản schema. Đường dẫn API và tập endpoint được hỗ trợ phải phù hợp với release đang chạy và phiên bản exporter. Khi kiểm tra, đọc thông tin phiên bản API mà instance công bố và đối chiếu với tài liệu của đúng release. Không sao chép một đường dẫn API version từ môi trường khác mà chưa xác minh.

Một số hệ thống cũ có thể còn dùng status module hoặc endpoint cũ. Khi chuyển sang API mới, cần kiểm tra tên trường, đơn vị, ý nghĩa counter/gauge và khả năng tương thích dashboard. Không ghép dữ liệu từ hai schema rồi coi chúng là cùng một metric nếu chưa xác minh định nghĩa.

### 2.3. Phân biệt phiên bản Nginx với phiên bản exporter

Có ít nhất ba phiên bản cần quản lý:

- **Nginx version/edition:** quyết định module, tính năng và nguồn số liệu có sẵn.
- **NGINX Plus API version:** quyết định schema dữ liệu mà API trả về.
- **Exporter version:** quyết định API/schema nào exporter có thể đọc và tên metric mà exporter công bố.

Khi nâng cấp một thành phần, hãy kiểm tra hai đầu của kết nối. Exporter mới có thể hỗ trợ API mới nhưng dashboard cũ vẫn truy vấn metric name cũ; Nginx Plus nâng API version có thể cần exporter tương thích; một binary OSS build thiếu stub_status sẽ khiến exporter không scrape được endpoint.

Ghi lại tối thiểu:

| Thành phần | Thông tin nên lưu |
|---|---|
| Nginx | Edition, version, build flags và module cần thiết |
| NGINX Plus API | API version đang bật và endpoint được phép đọc |
| Exporter | Phiên bản binary/container image và tham số scrape |
| Prometheus | Phiên bản, scrape interval, job name và labels |
| Dashboard/rules | Phiên bản dashboard, metric names và PromQL đang dùng |

Không dùng tag image trôi nổi như **latest** trong môi trường cần tái lập. Pin một phiên bản exporter đã kiểm thử, ghi lại thay đổi khi nâng cấp và xác minh metric endpoint sau mỗi lần cập nhật.

## 3. Cấu hình stub_status cho NGINX Open Source

### 3.1. Tạo endpoint nội bộ

Ví dụ cấu hình một server chỉ dùng để exporter đọc trạng thái:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /stub_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Endpoint chỉ listen trên loopback nên exporter chạy cùng máy có thể truy cập. Request từ mạng bên ngoài không thể kết nối tới socket loopback này.

Nếu exporter chạy trong container hoặc trên một máy khác, cần thiết kế mạng nội bộ riêng: Nginx listen trên địa chỉ private phù hợp, firewall chỉ cho phép địa chỉ exporter, và location vẫn có allow/deny đúng nguồn. Không mở endpoint trạng thái ra Internet.

Kiểm tra cấu hình và reload:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Truy vấn endpoint:

~~~bash
curl -sS http://127.0.0.1:8081/stub_status
~~~

Kết quả có dạng:

~~~text
Active connections: 12
server accepts handled requests
 1000 1000 2400
Reading: 1 Writing: 3 Waiting: 8
~~~

Các con số chỉ là ví dụ minh họa.

### 3.2. Ý nghĩa các trường stub_status

| Trường | Loại dữ liệu | Ý nghĩa |
|---|---|---|
| **Active connections** | Gauge | Số kết nối client đang hoạt động; bao gồm cả kết nối đang Waiting |
| **accepts** | Counter | Tổng số kết nối client được chấp nhận kể từ khi Nginx khởi động |
| **handled** | Counter | Tổng số kết nối đã được xử lý |
| **requests** | Counter | Tổng số request client đã phục vụ |
| **Reading** | Gauge | Số kết nối Nginx đang đọc header request |
| **Writing** | Gauge | Số kết nối Nginx đang gửi response tới client |
| **Waiting** | Gauge | Số kết nối keepalive đang idle, chờ request tiếp theo |

Một kết nối keepalive có thể phục vụ nhiều request; vì vậy **requests** có thể lớn hơn **accepts**. Với HTTP/2, một kết nối có thể mang nhiều stream request; số kết nối active không đồng nghĩa số request đang chạy.

Nếu **accepts** tăng nhanh hơn **handled** trong cùng khoảng thời gian, có thể Nginx đã gặp giới hạn tài nguyên như worker_connections hoặc giới hạn file descriptor. Đây là tín hiệu để kiểm tra thêm, không tự nó chứng minh nguyên nhân. Đối chiếu error log, giới hạn hệ điều hành và metrics của node.

### 3.3. Những điều stub_status không cho biết

stub_status không cung cấp trực tiếp:

- p50, p95 hoặc p99 latency.
- Status code theo route hoặc virtual host.
- Request rate theo từng location.
- Thời gian kết nối, nhận header và nhận response từ từng upstream.
- Trạng thái chi tiết từng peer trong upstream group.
- CPU, RAM, disk I/O hoặc network của máy chủ.
- Thông tin nghiệp vụ hoặc lỗi bên trong backend.

Không suy ra các chỉ số này từ active connections hoặc requests tổng. Hãy dùng access log, application instrumentation, NGINX Plus API hoặc exporter khác phù hợp với nguồn dữ liệu.

## 4. Triển khai NGINX Prometheus Exporter

### 4.1. Exporter làm nhiệm vụ gì?

NGINX Prometheus Exporter đọc nguồn trạng thái Nginx rồi chuyển thành các metric theo định dạng Prometheus. Với NGINX Open Source, nguồn thường là endpoint stub_status. Với NGINX Plus, exporter có thể đọc Monitoring API nếu phiên bản exporter hỗ trợ API version tương ứng.

Exporter thường mở một HTTP endpoint riêng, mặc định phổ biến là cổng **9113**, tại đường dẫn **/metrics**. Prometheus scrape endpoint này; Prometheus không cần đọc trực tiếp file access log hoặc truy cập endpoint quản trị của Nginx.

### 4.2. Chạy exporter cho stub_status

Ví dụ chạy exporter trên cùng máy với Nginx:

~~~bash
nginx-prometheus-exporter \
  --nginx.scrape-uri=http://127.0.0.1:8081/stub_status \
  --web.listen-address=127.0.0.1:9113
~~~

Tên tham số có thể thay đổi giữa các phiên bản exporter. Hãy kiểm tra trợ giúp và tài liệu của đúng phiên bản binary/container đã pin trước khi triển khai. Ví dụ trên minh họa cách chỉ định nguồn scrape và địa chỉ exporter listen.

Kiểm tra endpoint metric:

~~~bash
curl -sS http://127.0.0.1:9113/metrics
~~~

Tìm các metric liên quan tới connections và requests. Endpoint này là dữ liệu exporter công bố, không phải trang stub_status gốc.

Nếu exporter chạy ở container khác, không dùng loopback của container exporter để trỏ tới Nginx vì **127.0.0.1** khi đó là chính container exporter. Dùng DNS/service name hoặc địa chỉ private mà container exporter có thể truy cập; chỉ mở endpoint trạng thái trên mạng nội bộ và giới hạn nguồn.

### 4.3. Chạy exporter cho NGINX Plus

Với NGINX Plus, cấu hình API read-only trước, rồi đặt scrape URI của exporter trỏ tới API endpoint phù hợp. Ví dụ về hình thức chạy:

~~~bash
nginx-prometheus-exporter \
  --nginx.scrape-uri=http://127.0.0.1:8082/api \
  --web.listen-address=127.0.0.1:9113
~~~

Đây là ví dụ về endpoint; đường dẫn API cụ thể và các tham số exporter cần được xác nhận theo NGINX Plus API version và exporter release đang dùng. Một số release yêu cầu chọn đường dẫn API version cụ thể hoặc có quy tắc tương thích riêng. Kiểm tra tài liệu đi kèm exporter và kết quả endpoint API trước khi bật scrape.

Không mở API Plus ra mạng công cộng. Cho exporter quyền đọc tối thiểu, dùng mạng quản trị riêng hoặc xác thực phù hợp khi hai thành phần nằm trên các host khác nhau.

## 5. Cấu hình Prometheus scrape exporter

Một job Prometheus cơ bản:

~~~yaml
scrape_configs:
  - job_name: nginx
    scrape_interval: 15s
    static_configs:
      - targets:
          - 127.0.0.1:9113
        labels:
          environment: staging
          service: network-proxy-nginx
~~~

Nếu Prometheus ở máy khác, target phải là địa chỉ mà Prometheus có thể truy cập. Chỉ mở cổng exporter cho mạng monitoring. Exporter /metrics cũng có thể tiết lộ hostname, topology hoặc trạng thái hệ thống; không công khai endpoint này tùy tiện.

Sau khi cập nhật cấu hình Prometheus, kiểm tra trạng thái target trong trang Targets hoặc truy vấn:

~~~promql
up{job="nginx"}
~~~

Giá trị **1** nghĩa là lần scrape gần nhất thành công; **0** cho biết Prometheus không scrape được target. Nếu target down, kiểm tra exporter process, network, firewall, URI /metrics và log của Prometheus/exporter.

Scrape interval cần cân bằng giữa độ chi tiết và chi phí. 15 giây là ví dụ thường dùng cho bài thực hành, không phải giá trị bắt buộc. Với môi trường lớn hoặc metric ít thay đổi, có thể chọn khoảng dài hơn; với sự cố cần quan sát nhanh, chọn interval phù hợp nhưng vẫn theo dõi tải scrape.

## 6. Đọc metric và truy vấn PromQL

### 6.1. Counter và gauge

Hai loại metric phổ biến:

- **Counter** chỉ tăng theo thời gian, có thể reset khi process khởi động lại. Ví dụ tổng request hoặc tổng kết nối được chấp nhận.
- **Gauge** có thể tăng hoặc giảm. Ví dụ số kết nối active, reading, writing và waiting.

Không lấy hiệu giữa hai lần đọc counter để so sánh bằng tay trong hệ thống có restart hoặc scrape bị mất. Dùng hàm Prometheus như **rate()** hoặc **increase()** để xử lý counter reset và tính tốc độ theo cửa sổ thời gian.

### 6.2. Một số metric từ exporter

Các metric cơ bản của exporter cho stub_status thường có tên như:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| **nginx_connections_accepted** | Counter | Tổng kết nối đã accept |
| **nginx_connections_handled** | Counter | Tổng kết nối đã handled |
| **nginx_connections_active** | Gauge | Kết nối active hiện tại |
| **nginx_connections_reading** | Gauge | Kết nối đang đọc header |
| **nginx_connections_writing** | Gauge | Kết nối đang gửi response |
| **nginx_connections_waiting** | Gauge | Kết nối keepalive đang chờ |
| **nginx_http_requests_total** | Counter | Tổng request HTTP được phục vụ |

Tên metric có thể thay đổi theo phiên bản exporter hoặc nguồn scrape. Luôn kiểm tra trực tiếp /metrics và tài liệu release trước khi viết dashboard hoặc alert. Không giả định exporter Plus và exporter OSS có cùng tập metric hoặc cùng nhãn.

### 6.3. Request rate

Tính số request mỗi giây trong cửa sổ 5 phút:

~~~promql
rate(nginx_http_requests_total[5m])
~~~

Đây là tốc độ request tổng của instance theo counter mà exporter cung cấp. Nó không tự phân biệt route, status code hoặc request thành công nghiệp vụ. Nếu cần request rate theo endpoint/status, cần metric có nhãn phù hợp từ NGINX Plus, ứng dụng hoặc pipeline log đã thiết kế cẩn thận.

### 6.4. Kết nối hiện tại

Số kết nối active:

~~~promql
nginx_connections_active
~~~

Theo dõi kết nối đang chờ keepalive:

~~~promql
nginx_connections_waiting
~~~

Theo dõi tỷ lệ kết nối đang writing trên tổng active (bảo vệ phép chia cho 0):

~~~promql
nginx_connections_writing
/
clamp_min(nginx_connections_active, 1)
~~~

Active connections bao gồm waiting; không cộng active + reading + writing + waiting vì như vậy sẽ đếm trùng. Reading, writing và waiting là các trạng thái thành phần của active connections.

### 6.5. Kết nối được accept và handled

Số kết nối được accept trong 5 phút:

~~~promql
increase(nginx_connections_accepted[5m])
~~~

So sánh số accept và handled trong cùng khoảng:

~~~promql
increase(nginx_connections_accepted[5m])
-
increase(nginx_connections_handled[5m])
~~~

Nếu chênh lệch dương kéo dài, cần kiểm tra giới hạn kết nối, worker_connections, file descriptor và error log. Một mẫu ngắn hoặc scrape bị thiếu chưa đủ để kết luận hệ thống đã chạm giới hạn.

### 6.6. Kiểm tra exporter và target

Prometheus cung cấp metric **up** cho mỗi target:

~~~promql
up{job="nginx"} == 0
~~~

Truy vấn này tìm target có scrape thất bại. Cần phân biệt exporter process còn chạy với việc exporter có đọc được Nginx hay không: Prometheus có thể scrape exporter thành công trong khi exporter không kết nối được nguồn Nginx. Kiểm tra metric trạng thái do exporter release cung cấp, log exporter và thời gian scrape để phát hiện trường hợp này.

## 7. Bổ sung nguồn số liệu ngoài exporter Nginx

### 7.1. Node Exporter cho máy chủ

Node Exporter thu thập số liệu hệ điều hành, thường gồm CPU, memory, filesystem, disk I/O, network và các thông tin kernel. Đây là nguồn cần thiết để biết Nginx có bị giới hạn bởi tài nguyên máy hay không.

Ví dụ, request rate ổn định nhưng CPU tăng cao có thể liên quan đến TLS, nén, log hoặc workload backend. Kết nối active tăng cùng network throughput bão hòa có thể gợi ý giới hạn đường truyền. Cần đối chiếu nhiều metric thay vì nhìn một biểu đồ riêng lẻ.

### 7.2. Container và Kubernetes

Nếu Nginx chạy trong container, cần xem cả metric của container và node:

- CPU throttling và CPU usage của container.
- Memory working set, limit và OOM events.
- Network RX/TX.
- Restart count và trạng thái container.
- Pod readiness, replicas và scheduling nếu dùng Kubernetes.

cAdvisor hoặc nguồn metric tương đương có thể cung cấp số liệu container; kube-state-metrics cung cấp trạng thái đối tượng Kubernetes. Nginx exporter không thay thế các nguồn này.

### 7.3. Application metrics và latency

Để hiểu chất lượng dịch vụ, nên instrument backend với metric theo route hoặc nhóm API:

- Request total theo method, route template và status class.
- Request duration histogram để tính p50/p95/p99.
- Số request đang xử lý.
- Queue depth, worker pool, connection pool.
- Lỗi và thời gian truy vấn DB hoặc dependency.

Tránh dùng URL đầy đủ hoặc user ID làm label Prometheus vì cardinality có thể tăng rất nhanh. Dùng route template như /users/{id} thay cho URI có ID cụ thể.

stub_status chỉ có tổng request và trạng thái kết nối; nó không cung cấp latency histogram. NGINX Plus API có nhiều dữ liệu vận hành hơn, nhưng cũng không nên giả định nó tự cung cấp mọi percentile theo route. Khi cần latency p95/p99, dùng application histogram, APM hoặc log pipeline đã được thiết kế để tạo histogram phù hợp.

## 8. Bảo mật endpoint trạng thái và exporter

Endpoint status, API và /metrics đều có thể tiết lộ thông tin hạ tầng. Cần áp dụng nguyên tắc quyền tối thiểu:

1. Chỉ listen trên loopback hoặc mạng quản trị/private.
2. Giới hạn địa chỉ nguồn bằng allow/deny và firewall security group.
3. Không publish cổng stub_status hoặc NGINX Plus API ra Internet.
4. Giữ NGINX Plus API ở chế độ read-only khi dùng cho exporter.
5. Chỉ cho Prometheus truy cập endpoint /metrics của exporter.
6. Nếu truyền metric qua mạng không tin cậy, dùng TLS và cơ chế xác thực phù hợp.
7. Không đưa token, cookie, query string hoặc dữ liệu cá nhân vào label.
8. Theo dõi log truy cập endpoint monitoring và rà soát quyền định kỳ.

Đừng nhầm việc endpoint có đường dẫn khó đoán với kiểm soát truy cập. Bảo vệ bằng mạng, allowlist và xác thực; đường dẫn bí mật không phải biện pháp bảo mật đủ tin cậy.

## 9. Chẩn đoán lỗi thu thập số liệu

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Exporter không khởi động | Sai tham số hoặc phiên bản exporter không hỗ trợ flag | Kiểm tra --help, version và log exporter |
| Exporter báo lỗi scrape | Nginx không listen ở URI/port đã khai báo, firewall hoặc quyền truy cập chặn | curl trực tiếp endpoint nguồn từ môi trường exporter |
| stub_status trả 404 | Sai location, URI hoặc request đi vào virtual host khác | Kiểm tra server_name, listen và location chính xác |
| stub_status trả 403 | allow/deny không cho phép địa chỉ exporter | Xác minh địa chỉ nguồn exporter nhìn thấy và cập nhật allowlist |
| stub_status trả 500 hoặc lỗi nội bộ | Module không có, cấu hình sai hoặc lỗi runtime | Kiểm tra nginx -V, nginx -t và error log |
| Prometheus target down | Prometheus không truy cập được exporter /metrics | Kiểm tra Targets, DNS, route, firewall và exporter listener |
| Target up nhưng metric Nginx không cập nhật | Exporter scrape Nginx thất bại hoặc đang đọc endpoint khác | Xem log exporter, metric scrape status và scrape URI |
| Metric name không giống dashboard | Exporter version hoặc nguồn API khác | Kiểm tra /metrics, pin phiên bản và cập nhật dashboard/rules |
| Metric counter quay về 0 | Nginx hoặc exporter restart, counter reset | Dùng rate/increase và đối chiếu thời điểm restart |
| Không có upstream metrics | Đang dùng stub_status hoặc API/tính năng chưa bật | Xác định edition, nguồn scrape và API version |

### 9.1. Checklist kiểm tra theo lớp

**Lớp Nginx:**

~~~bash
nginx -v
nginx -V 2>&1
sudo nginx -t
curl -i http://127.0.0.1:8081/stub_status
~~~

Xác nhận edition, module, cấu hình hợp lệ và endpoint trả trạng thái. Nếu dùng NGINX Plus API, truy vấn đúng API endpoint read-only đã cấu hình.

**Lớp exporter:**

~~~bash
nginx-prometheus-exporter --version
curl -sS http://127.0.0.1:9113/metrics
~~~

Kiểm tra phiên bản, endpoint /metrics, tên metric và timestamp/scrape mới nhất trong Prometheus. Nếu exporter chạy container, thực hiện curl từ đúng network namespace hoặc container network có thể truy cập nguồn Nginx.

**Lớp Prometheus:**

- Mở trang Targets và xem trạng thái job.
- Kiểm tra scrape error và scrape duration.
- Chạy truy vấn up{job="nginx"}.
- Kiểm tra metric name có xuất hiện trong query browser.
- Xác nhận labels và job name khớp dashboard.

Không sửa dashboard trước khi xác nhận exporter đang phát đúng metric. Nếu metric không tồn tại ở nguồn, dashboard không thể tự tạo ra dữ liệu đó.

## 10. Bài thực hành: thu thập metric Nginx OSS với Prometheus

**Tình huống:** Một Nginx Open Source phục vụ website và reverse proxy tới backend. Nhóm vận hành muốn theo dõi request rate, số kết nối active và tình trạng exporter.

**Thực hiện:**

1. Kiểm tra Nginx version và build flags; xác nhận có module stub_status.
2. Tạo endpoint /stub_status chỉ listen trên loopback hoặc mạng monitoring riêng, giới hạn nguồn truy cập.
3. Chạy curl tới endpoint để xác nhận dữ liệu accepted, handled, requests, active, reading, writing và waiting.
4. Cài NGINX Prometheus Exporter ở phiên bản đã pin; cấu hình scrape URI tới stub_status và listen exporter trên địa chỉ private.
5. Truy cập /metrics; xác nhận các metric connections và requests xuất hiện.
6. Thêm job scrape vào Prometheus với nhãn environment và service.
7. Kiểm tra target up và truy vấn rate(nginx_http_requests_total[5m]), nginx_connections_active và nginx_connections_waiting.
8. Tạo một lượng request thử nghiệm có kiểm soát; quan sát request rate và trạng thái kết nối thay đổi.
9. Khởi động lại Nginx trong môi trường thử nghiệm để quan sát counter reset; xác nhận dashboard dùng rate/increase không tạo kết quả sai do reset.
10. Ghi lại giới hạn của stub_status: không có latency percentile hoặc metric chi tiết từng upstream. Đề xuất nguồn bổ sung phù hợp nếu dashboard cần các chỉ số đó.

Ví dụ cấu hình Nginx:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /stub_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Ví dụ chạy exporter:

~~~bash
nginx-prometheus-exporter \
  --nginx.scrape-uri=http://127.0.0.1:8081/stub_status \
  --web.listen-address=127.0.0.1:9113
~~~

Ví dụ Prometheus scrape job:

~~~yaml
scrape_configs:
  - job_name: nginx
    scrape_interval: 15s
    static_configs:
      - targets: ['127.0.0.1:9113']
~~~

**Tiêu chí hoàn thành:**

- Xác định được Nginx edition, version và module cung cấp metric.
- Phân biệt được stub_status với NGINX Plus Monitoring API.
- Exporter scrape đúng nguồn và công bố /metrics.
- Prometheus scrape target thành công.
- Truy vấn được request rate và connection gauges.
- Giải thích được counter reset và cách dùng rate/increase.
- Nêu được các metric mà stub_status không cung cấp và nguồn cần bổ sung.
- Endpoint monitoring không bị công khai ngoài phạm vi cho phép.

## 11. Câu hỏi tự kiểm tra

1. stub_status cung cấp những counter và gauge nào?
2. Vì sao active connections đã bao gồm waiting connections?
3. Vì sao requests có thể lớn hơn accepts?
4. NGINX Plus Monitoring API cung cấp lợi ích gì so với stub_status?
5. Vì sao cần ghi lại cả Nginx version, API version và exporter version?
6. Exporter /metrics khác endpoint stub_status ở điểm nào?
7. Vì sao không thể lấy stub_status để tính p95 latency theo route?
8. Khi Prometheus báo target up nhưng metric không cập nhật, cần kiểm tra lớp nào?
9. Vì sao cần bảo vệ NGINX Plus API và exporter endpoint?
10. Nên dùng nguồn metric nào để theo dõi CPU, RAM và p99 latency của ứng dụng?

Thu thập số liệu Nginx hiệu quả bắt đầu bằng việc chọn đúng nguồn dữ liệu cho edition và phiên bản đang chạy. stub_status cung cấp nền tảng quan sát kết nối và request tổng quan cho NGINX Open Source; NGINX Plus API cung cấp tập thống kê sâu hơn theo khả năng của release. Exporter chuyển dữ liệu thành metric Prometheus, còn node exporter và application instrumentation bổ sung bức tranh về tài nguyên máy chủ và chất lượng dịch vụ. Luôn kiểm tra metric thực tế, quản lý tương thích phiên bản và bảo vệ endpoint monitoring trước khi xây dashboard hoặc cảnh báo.
