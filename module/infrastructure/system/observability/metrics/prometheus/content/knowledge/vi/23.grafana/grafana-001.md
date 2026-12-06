# Kết nối nguồn dữ liệu Prometheus và kiểm tra khả năng truy vấn

## 1. Bối cảnh và mục tiêu

Một nhóm vận hành đã có Prometheus scrape ứng dụng `checkout` và muốn xem metrics trong Grafana. Trình duyệt mở được `http://localhost:3000` nhưng dashboard báo **No data**. Tình huống này không nhất thiết là lỗi Grafana: Prometheus có thể chưa ingest metrics, dữ liệu đang ở một môi trường khác, PromQL dùng sai nhãn, hoặc Grafana không kết nối được backend.

Bài thuộc chương **Grafana** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nó nối kiến thức vận hành Prometheus (scrape, discovery, relabeling, metrics chuỗi thời gian, PromQL, thiết kế nhãn, recording/alerting rules, TSDB, cardinality và hiệu năng) với quá trình cấu hình và kiểm thử một **Prometheus data source** trong Grafana.

Sau bài học, bạn có thể:

1. Giải thích luồng Grafana → Prometheus HTTP API và trách nhiệm riêng của scraper/query engine/dashboard.
2. Chọn đúng URL truy cập Prometheus từ **Grafana server**, không chỉ từ laptop.
3. Thêm data source bằng UI, cấu hình Name, URL, backend type, HTTP method và scrape interval.
4. Dùng **Save & test**, Explore, PromQL và Query inspector để phân biệt kết nối tốt với ingest dữ liệu thật.
5. Đọc và xử lý các lỗi DNS, `localhost`, auth, TLS, timeout, label mismatch và No data.
6. Provision Prometheus data source qua YAML, giữ UID ổn định và bảo vệ credential.
7. Kiểm chứng một metric ứng dụng thật và một biểu đồ theo thời gian trước khi nghiệm thu.

### Tiêu chí nghiệm thu

Ba tầng cần **đạt riêng**:

| Tầng | Kiểm thử | Kết luận |
| --- | --- | --- |
| Kết nối | Grafana **Save & test** thành công | Grafana gọi được API bằng URL và credential hiện tại |
| Query engine | Explore chạy `vector(1)` ra giá trị 1 | PromQL có thể được thực thi |
| Dữ liệu giám sát | Explore có `up` và metric checkout | Prometheus ingest được targets/metrics mong muốn |

Nút **Save & test** không tự chứng minh có metrics của checkout. Ngược lại, `up=0` là một **mẫu dữ liệu scrape lỗi**, khác hoàn toàn với một kết quả **không có series**.

## 2. Kiến trúc Prometheus–Grafana

~~~mermaid
flowchart LR
    A["Ứng dụng và exporters<br/>HTTP /metrics"] -->|"Scrape"| P["Prometheus<br/>TSDB + PromQL + API"]
    SD["Service Discovery<br/>Relabeling"] --> P
    P -->|"/api/v1/query<br/>/api/v1/query_range"| G["Grafana backend<br/>Prometheus data source"]
    G --> U["Browser<br/>Explore / Dashboards"]
    P --> R["Recording / Alerting rules"]
~~~

- **Prometheus** tìm targets, scrape metrics, lưu các time series và đánh giá PromQL.
- **Grafana** lưu cấu hình data source, dashboards, users và gửi các query tới Prometheus.
- **Explore** dùng để kiểm tra trực tiếp metric names, labels và kết quả biểu thức.
- **Dashboard** là lớp trực quan hóa; nó không tự scrape thêm một ứng dụng.
- **Recording/alerting rules** và quá trình scrape của Prometheus không được tạo ra chỉ bằng cách thêm data source ở Grafana.

Trong cách triển khai phổ biến, **Grafana backend** kết nối tới Prometheus. Vì thế **URL phải có nghĩa từ máy chủ/container/Pod chạy Grafana**. Địa chỉ mà người dùng có thể mở trong trình duyệt chưa chắc khả dụng từ môi trường này.

## 3. Chuẩn bị trước khi thao tác

Cần làm rõ:

- Grafana đang chạy trên cùng host với Prometheus, Docker Compose, Kubernetes hay Grafana Cloud?
- Prometheus được phục vụ ở host, DNS và port nào? Port mặc định thường là 9090.
- Có reverse proxy/base path hay không? API `/api/v1/query` có được chuyển tiếp không?
- Backend cần Basic Auth, bearer token, gateway-specific auth, CA hoặc mTLS không?
- Tài khoản Grafana có quyền tạo data source không? Trên Grafana hiện hành, thông thường cần vai trò **Organization administrator** hoặc quyền tương đương.
- Prometheus đang có targets nào và metric `up` có tồn tại không?
- Đây là Prometheus OSS hay một backend compatible như Mimir/Thanos? Cấu hình capability có thể khác.

Không tự đoán tên `job` từ tên service trong tài liệu; khi cấu hình scrape, relabeling có thể đã đổi nhãn.

### 3.1. Các URL dùng để xác minh

~~~text
http://prometheus:9090/-/healthy
http://prometheus:9090/-/ready
http://prometheus:9090/api/v1/query
http://prometheus:9090/api/v1/query_range
http://prometheus:9090/api/v1/targets
~~~

Trong Grafana data source, thông thường nhập **base URL**:

~~~text
http://prometheus:9090
~~~

Không nhập sẵn `/api/v1/query?query=up` vào URL vì Grafana tự chọn các HTTP API endpoints khác nhau theo loại truy vấn.

## 4. Chọn Prometheus server URL đúng môi trường

| Nơi chạy Grafana | Nơi chạy Prometheus | URL ví dụ trong Grafana |
| --- | --- | --- |
| Tiến trình cùng host | Host đó, cổng 9090 | `http://127.0.0.1:9090` |
| Docker Compose | Service `prometheus` trong cùng network | `http://prometheus:9090` |
| Docker container | Prometheus ở host Docker | `http://host.docker.internal:9090` nếu môi trường hỗ trợ |
| Kubernetes | Service `prometheus-server`, namespace `monitoring` | `http://prometheus-server.monitoring.svc.cluster.local:9090` |
| Grafana trên VM A | Prometheus trên VM B | `http://prometheus.internal.example:9090` |
| Grafana Cloud | Prometheus nằm trong private network | Đường kết nối riêng an toàn, có thể dùng PDC |
| Qua reverse proxy TLS | API được xuất trên URL công khai có auth | `https://metrics.example.com` hoặc base path theo proxy |

Các tên trên chỉ là **ví dụ**, phải thay bằng Service, namespace, domain và port thực tế.

### 4.1. Bẫy `localhost` trong Docker

Bên trong container Grafana:

~~~text
localhost:3000 → Grafana trong chính container ấy
localhost:9090 → cổng 9090 của chính container Grafana
~~~

Nó **không** tự trỏ tới Prometheus container khác. Khi hai containers cùng một Compose network, nên dùng Docker DNS:

~~~text
http://prometheus:9090
~~~

Nếu Prometheus ở host chứ không phải container cùng network, `host.docker.internal` có thể phù hợp. Tuy nhiên trên Linux thường cần cấu hình host gateway/DNS; không xem địa chỉ ấy là luôn tồn tại.

Port mapping `9090:9090` giúp host truy cập container, **không tạo** DNS `localhost` giữa các containers.

### 4.2. Kubernetes và DNS nội bộ

Ví dụ:

~~~text
http://prometheus-server.monitoring.svc.cluster.local:9090
~~~

Chỉ dùng nếu Service thực sự có tên `prometheus-server`, namespace `monitoring`, HTTP Service port 9090 và NetworkPolicy cho phép. Nếu Grafana nằm ngoài cluster, DNS `*.svc.cluster.local` thường không hoạt động.

Nếu Prometheus có Service khác như `prometheus-operated` hoặc `kube-prometheus-stack-prometheus`, phải dùng **tên thật** của Service. Đừng sao chép ví dụ vào production rồi kết luận Prometheus chưa chạy.

### 4.3. Grafana Cloud và private Prometheus

Grafana Cloud không nằm trong private network của cluster theo mặc định, nên không thể truy cập trực tiếp DNS nội bộ hay `localhost` của Prometheus. Có thể sử dụng **Private data source connect (PDC)** nếu được cấp, hoặc đường kết nối có TLS, authentication và routing được tổ chức phê duyệt.

Không mở API Prometheus ra Internet không bảo vệ chỉ để vượt qua Save & test.

## 5. Kiểm tra Prometheus trước khi tạo data source

### 5.1. Readiness

Từ một vị trí mạng đại diện cho **Grafana backend**, thử:

~~~bash
curl --fail --silent --show-error \
  'http://prometheus:9090/-/ready'
~~~

Nếu lỗi DNS/connection/timeout, hãy kiểm tra Service/route/firewall/network trước; chưa cần sửa PromQL.

Readiness thành công chưa chứng minh `/api/v1/query` được proxy định tuyến đúng hoặc credential có quyền truy vấn. Cần thử HTTP API thực.

### 5.2. Query không phụ thuộc metrics scrape

~~~bash
curl --fail --silent --show-error --get \
  'http://prometheus:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)'
~~~

Một response điển hình:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {},
        "value": [1704067200, "1"]
      }
    ]
  }
}
~~~

Timestamp là **dữ liệu ví dụ**; kết quả thật dùng evaluation time hiện hành. `vector(1)` tạo một sample giá trị 1 trực tiếp trong PromQL, nên nó chỉ chứng minh **API và query engine hoạt động**.

### 5.3. Kiểm tra target scrape

~~~bash
curl --fail --silent --show-error --get \
  'http://prometheus:9090/api/v1/query' \
  --data-urlencode 'query=up'
~~~

Ý nghĩa:

- `up=1`: scrape target thành công ở lần đo tương ứng.
- `up=0`: target được biết nhưng scrape thất bại.
- Không có series `up`: có thể không có targets, selector/backend sai hoặc dữ liệu đã stale.

Kiểm tra tiếp trang **Status → Targets** và **Service Discovery** của Prometheus để biết nhãn `job/instance` thực tế và thông báo lỗi scrape.

### 5.4. Tại sao thử từ laptop có thể gây hiểu lầm?

Một lệnh `curl localhost:9090` trên laptop có thể thành công nhờ port forwarding, nhưng container Grafana vẫn không thể phân giải địa chỉ của Prometheus.

Nên test từ:

- VM chạy Grafana nếu Grafana được cài trực tiếp.
- Một container debug trên cùng Docker network.
- Pod debug ở namespace/policy tương tự Grafana trong Kubernetes.
- Phía Grafana Cloud/PDC nếu đang dùng Cloud.

Không bắt buộc container Grafana production phải có sẵn `curl`; dùng công cụ debug được phép thay vì chỉnh image đang chạy.

## 6. Thêm Prometheus data source trong UI Grafana

Grafana có sẵn plugin Prometheus, thường **không cần cài thêm**. Theo giao diện được tài liệu Grafana mô tả:

1. Đăng nhập bằng tài khoản có quyền quản trị nguồn dữ liệu.
2. Chọn **Connections** trong thanh bên.
3. Chọn **Add new connection**.
4. Tìm `Prometheus` và chọn **Prometheus data source**.
5. Bấm **Add new data source**.
6. Trong tab **Settings**, nhập Name, URL, authentication và các thông số quan trọng.
7. Nhấn **Save & test**.

Một số phiên bản dùng đường dẫn **Connections → Data sources → Add data source**. Tên menu thay đổi không làm thay đổi nguyên tắc cấu hình.

### 6.1. Đặt tên và URL

Ví dụ:

~~~text
Name: Prometheus - Production
Prometheus server URL: http://prometheus:9090
Default: tùy quy ước của tổ chức
Prometheus type: Prometheus
~~~

- **Name:** tên hiển thị trong Explore/panel.
- **Default:** nguồn mặc định cho một số trường hợp tạo query/panel mới.
- **Prometheus server URL:** **base URL** có thể truy cập từ Grafana.
- **Prometheus type:** đúng backend Prometheus-compatible đang dùng, vì tính năng metadata, exemplars, native histogram và tối ưu truy vấn có thể khác.
- **UID:** định danh ổn định; quan trọng khi provision qua YAML hoặc tham chiếu dashboard JSON.

Nên phân biệt rõ `Prometheus - Dev`, `Prometheus - Staging`, `Prometheus - Production` để tránh xem nhầm hệ thống.

### 6.2. HTTP method

Grafana hỗ trợ GET và POST. Cấu hình hiện hành thường **khuyến nghị POST** và dùng nó làm mặc định. POST phù hợp PromQL dài vì tránh giới hạn độ dài URL/query string.

Nếu gateway/WAF chặn POST tới các endpoint API, cần cấu hình network policy hoặc chọn GET có chủ đích; không tự kết luận PromQL sai chỉ từ HTTP 405/403.

### 6.3. Scrape interval trong Grafana

Nếu Prometheus có:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
~~~

có thể đặt **Scrape interval / Time interval** trong Grafana bằng `15s` để Grafana chọn độ phân giải và cửa sổ rate thích hợp.

Đây là **thông số query ở Grafana**, không phải cấu hình gửi lệnh cho Prometheus đổi scrape interval. Nếu các jobs dùng scrape interval khác nhau, có thể cần Min step/setting theo panel.

### 6.4. Query timeout

Cấu hình timeout phải phù hợp với server/gateway. Timeout quá thấp gây lỗi cho range query dài; timeout quá cao có thể khiến query nặng tiêu tốn tài nguyên lâu.

Đừng tăng timeout ngay khi query chậm: cần xem time range, số series, `step`, regex, histogram aggregation và refresh interval trước.

### 6.5. Editor và hiệu năng

- **Builder mode:** giao diện trực quan chọn metric, label và phép toán.
- **Code mode:** viết PromQL trực tiếp, thích hợp khi học `rate`, `sum by(...)` và vector matching.
- **Disable metrics lookup:** có thể giảm tải metadata/autocomplete trong các backend rất nhiều series, nhưng không phải phương án đầu tiên khi query cơ bản trả No data.

Dù chọn Builder hay Code, luôn xem biểu thức cuối trong Query inspector khi nghi ngờ sai label/macro.

## 7. Authentication và TLS

### 7.1. Không có authentication

Ở lab nội bộ, Prometheus có thể phục vụ HTTP không auth trên một mạng riêng. Khi đó Grafana chỉ cần URL phù hợp.

Không suy rộng cấu hình lab sang production. Metrics có thể lộ tên host, path, team hoặc metadata hạ tầng; phải có network isolation và chính sách truy cập.

### 7.2. Basic authentication

Nếu Prometheus nằm sau reverse proxy yêu cầu Basic Auth:

- Bật **Basic authentication**.
- Cung cấp username/password ở những trường auth phù hợp.
- Dùng HTTPS trong mạng không tin cậy.
- Xác minh proxy cho phép query endpoints.

HTTP 401 thường là thiếu hoặc sai credential; HTTP 403 thường liên quan authorization/policy. Hai lỗi đều khác với `No data` do selector.

### 7.3. TLS, CA và mTLS

Nếu URL là:

~~~text
https://metrics.example.com
~~~

có thể cần CA certificate để xác minh TLS, và client cert/private key nếu proxy yêu cầu mTLS.

Các lỗi cần phân biệt:

- Hostname không khớp certificate SAN.
- CA chưa được tin cậy.
- Intermediate certificate thiếu.
- Certificate hết hạn.
- Gateway yêu cầu client certificate nhưng Grafana không có.
- Proxy đang chuyển request vào sai backend.

**Không bật Skip TLS verify ở production** chỉ để Save & test thành công. Cần sửa trust chain và server name.

### 7.4. Bearer token hoặc custom HTTP header

Một số gateways/backend yêu cầu `Authorization: Bearer ...` hoặc header tenant. Grafana cho phép cấu hình custom HTTP headers và lưu giá trị nhạy cảm ở vùng secret/secure JSON data.

Không đưa token vào URL query string, dashboard variables hoặc label values. Không commit token thật trong YAML provisioning.

### 7.5. Backend managed và quyền tenant

Các backend như Mimir, Thanos hoặc cloud managed có khả năng/query/auth khác Prometheus OSS. Chọn đúng loại backend và đúng plugin/auth flow mà nhà cung cấp hỗ trợ; không tự kết luận mọi API tương thích có thể dùng cùng một username/password.

## 8. Save & test: hiểu chính xác thành công

Nhấn **Save & test** sau khi nhập settings. Grafana có thể hiển thị:

~~~text
Successfully queried the Prometheus API.
~~~

Điều này xác nhận Grafana đã truy vấn được API tại URL với cấu hình hiện hành. Nó **không** xác nhận:

- Có bất kỳ target `checkout` nào đang được scrape.
- Các metric HTTP cụ thể có tồn tại.
- Mọi panel đều dùng đúng datasource UID.
- Có dữ liệu lịch sử trong toàn bộ retention mong muốn.
- Mọi PromQL expressions đều hợp lệ.
- Truy vấn nặng không timeout.
- Grafana Alerting đã hoạt động.

Vì vậy ngay sau Save & test phải thực hiện các thử nghiệm trong **Explore**.

## 9. Kiểm tra khả năng truy vấn bằng Explore

### 9.1. Kiểm tra `vector(1)`

1. Vào **Explore**.
2. Chọn data source **Prometheus - Production**.
3. Chọn **Code** trong query editor.
4. Nhập:

~~~promql
vector(1)
~~~

5. Chọn **Instant** để xem một sample và chạy query.

Nếu nhận giá trị 1, query engine đã hoạt động. Nếu lỗi, quay lại URL/auth/TLS hoặc xem thông báo trong inspector.

### 9.2. Kiểm tra metric `up`

~~~promql
up
~~~

Ví dụ output giả định:

~~~text
up{job="prometheus",instance="prometheus:9090"} 1
up{job="checkout",instance="checkout-a:8080"} 1
up{job="checkout",instance="checkout-b:8080"} 0
~~~

- `1`: scrape thành công.
- `0`: scrape thất bại.
- Không có series: target không tồn tại trong instant selector hoặc metric bị thiếu/stale.

Bật **Table** để đọc nhãn và giá trị. Đừng coi một biểu đồ up thiếu điểm là target đã được scrape thành công.

### 9.3. Kiểm tra một job cụ thể

~~~promql
up{job="checkout"}
~~~

Nếu rỗng nhưng `up` chung có series, kiểm tra tên job thật. Có thể target mang nhãn `job="spring-boot"` hoặc namespace/service labels sau relabeling.

Đếm số series target:

~~~promql
count by(job) (up)
~~~

Đếm các targets scrape thành công:

~~~promql
sum by(job) (up)
~~~

Với metric `up` 0/1, tổng cho biết số series có scrape thành công trong nhóm. Không tự tạo một hàng 0 cho job hoàn toàn không có series.

### 9.4. Target lỗi so với target biến mất

~~~promql
up{job="checkout"} == 0
~~~

trả các target có `up=0`. Nhưng nếu cả job biến mất khỏi discovery, biểu thức này có thể rỗng. Để biết **cả job** không còn series:

~~~promql
absent(up{job="checkout"})
~~~

`absent(...)` không phát hiện được **từng Pod bị thiếu** khi vẫn còn Pod khác của job. Muốn giám sát tập instances kỳ vọng cần inventory hoặc desired replicas metric.

### 9.5. Kiểm tra metric ứng dụng thực tế

Sau `up`, thử một counter ứng dụng:

~~~promql
http_requests_total{job="checkout"}
~~~

Khi metric tồn tại, tính throughput:

~~~promql
sum by(job) (
  rate(http_requests_total{job="checkout"}[$__rate_interval])
)
~~~

Macro `$__rate_interval` chỉ được thay trong **Grafana**; nếu chạy trực tiếp tại Prometheus Expression Browser/API, phải dùng duration cụ thể như `[5m]`.

Trong Spring Boot/Micrometer, một tên metric HTTP có thể là `http_server_requests_seconds_count`. Phải kiểm tra `/actuator/prometheus` hoặc Metrics browser của chính môi trường trước khi dùng tên trong ví dụ.

## 10. PromQL mẫu để chứng minh luồng dữ liệu hoạt động

| Mục tiêu | Truy vấn | Kết quả đúng nghĩa |
| --- | --- | --- |
| Query engine | `vector(1)` | Sample số 1 |
| Targets | `up` | Series 0/1 của scrape targets |
| Targets khỏe theo job | `sum by(job)(up)` | Số targets scrape thành công |
| Request rate | `sum by(job)(rate(http_requests_total[$__rate_interval]))` | Request/giây |
| Memory resident | `process_resident_memory_bytes` | Bytes |
| Active TSDB head series | `prometheus_tsdb_head_series` | Count (khi metric được ingest) |

### 10.1. HTTP 5xx ratio

~~~promql
sum by(service) (
  rate(http_requests_total{status=~"5.."}[$__rate_interval])
)
/
on(service)
sum by(service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Đây là tỷ lệ từ 0 đến 1 khi dữ liệu phù hợp. Nếu nguồn không có nhãn `service` hoặc `status`, phải sửa selectors. Nếu counter 5xx chưa tạo series, numerator có thể rỗng; đừng gọi kết quả rỗng là 0% lỗi.

### 10.2. P95 request latency từ classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(http_server_requests_seconds_bucket[$__rate_interval])
  )
)
~~~

Giữ nhãn `le` cho classic histogram; kết quả có đơn vị **giây**. Nếu ứng dụng chưa bật buckets/histogram cho HTTP duration, query có thể trả No data dù Grafana và Prometheus kết nối bình thường.

### 10.3. Native histogram

Khi nguồn có native histogram samples phù hợp:

~~~promql
histogram_quantile(
  0.95,
  sum by(service) (
    rate(http_request_duration_seconds[$__rate_interval])
  )
)
~~~

Không dùng `le` kiểu classic cho native histograms. Các phép tổng hợp chỉ đáng tin khi sample types và bucket schemas phù hợp; query có thể kèm info/warn annotations khi một số nhóm kết quả bị loại.

### 10.4. Đơn vị Grafana cần chọn đúng

| Dữ liệu PromQL | Unit nên hiển thị |
| --- | --- |
| `up` | State 0/1 |
| `rate(http_requests_total[5m])` | Requests/sec |
| `histogram_quantile(...seconds...)` | Seconds (Grafana có thể format thành ms) |
| `process_resident_memory_bytes` | Bytes |
| `prometheus_tsdb_head_series` | Count |
| HTTP error ratio 0–1 | Percent (0–1) hoặc nhân 100 rồi Percent (0–100), không nhân đôi |

Không coi việc một panel hiển thị nhiều chữ số là bằng chứng cấu hình nguồn đúng; cần kiểm tra metric units từ instrumentation.

## 11. Instant, Range và cửa sổ rate

### 11.1. Instant

Một query như:

~~~promql
up{job="checkout"}
~~~

ở chế độ **Instant** lấy giá trị ở một evaluation time. HTTP API tương ứng là `/api/v1/query`, thích hợp xem tình trạng hiện hành hoặc panel Stat.

### 11.2. Range

Ở chế độ **Range**, Grafana gọi endpoint tương ứng `/api/v1/query_range` với:

~~~text
query=<PromQL>
start=<start>
end=<end>
step=<duration>
~~~

Prometheus đánh giá cùng biểu thức tại các mốc:

~~~text
start, start+step, start+2×step, ... <= end
~~~

Kết quả là matrix time series. Không phải Prometheus “trả mọi sample đã scrape” mà không qua engine.

### 11.3. Ba khoảng thời gian phải phân biệt

Ví dụ:

~~~promql
rate(http_requests_total[5m])
~~~

với:

~~~text
Prometheus scrape interval = 15s
Grafana query step         = 60s
PromQL rate window         = 5m
~~~

- **Scrape interval**: thu thập metrics 15 giây/lần.
- **Query step**: đánh giá biểu thức một lần mỗi 60 giây trong đồ thị.
- **Rate window**: ở mỗi điểm, lấy counter samples trong cửa sổ năm phút.

`rate` trả **đơn vị/giây** bất kể step 15s hay 60s.

### 11.4. `$__interval` và `$__rate_interval`

`$__interval` thường liên quan độ phân giải theo panel time range và số điểm. `$__rate_interval` được thiết kế cho `rate()/increase()` để có cửa sổ đủ mẫu dựa trên interval và scrape settings.

Không thay `$__rate_interval` bằng `$__interval` khi scrape thưa: một cửa sổ quá ngắn có thể thiếu hai counter samples, làm rate rỗng.

### 11.5. Query inspector giúp thấy macro đã thay thành gì

Dashboard có thể chứa:

~~~promql
sum(rate(http_requests_total[$__rate_interval]))
~~~

nhưng một lần chạy thực đã thay thành:

~~~promql
sum(rate(http_requests_total[1m]))
~~~

Trường hợp đó cần kiểm tra scrape interval và Min step. Khi báo lỗi, ghi lại **PromQL đã được Grafana render**, không chỉ mã macro ban đầu.

## 12. Query inspector: xác định lỗi ở đâu

Mở **Query inspector** trong Explore hoặc panel editor. Những vùng thông tin có thể gồm **Query**, **Data**, **JSON**, **Stats** tùy phiên bản.

### 12.1. Query

Kiểm tra:

- Data source name/UID đang dùng.
- PromQL cuối cùng sau khi thay dashboard variables/macros.
- Instant hay Range.
- Time range và query step.
- HTTP error hoặc thông báo timeout.

Ví dụ panel có:

~~~promql
up{job="$job"}
~~~

Nếu biến `$job` đổi thành `unknown`, query cuối có thể là:

~~~promql
up{job="unknown"}
~~~

Mọi thao tác Save & test đều có thể PASS, nhưng panel này No data. Phải sửa variable/value, không phải URL.

### 12.2. Data / JSON

Một matrix response Prometheus minh họa:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"job": "checkout"},
        "values": [
          [1704067200, "12.5"],
          [1704067260, "14.1"]
        ]
      }
    ]
  }
}
~~~

Timestamps là dữ liệu ví dụ ở 2024-01-01 UTC. Giá trị Prometheus HTTP API như `"12.5"` là **chuỗi JSON**, còn Grafana thường chuyển thành frames cho visualization.

Nếu raw data có series nhưng panel vẫn rỗng, xem **transforms, field selection, format, overrides và panel visualization**. Nếu raw data rỗng, quay lại selectors, time range, ingestion và staleness.

### 12.3. Stats

Stats hỗ trợ xem query duration, response size và các phép đo khác được phiên bản hỗ trợ. Một data source có thể test rất nhanh nhưng dashboard nặng vẫn timeout; đây là hai phép kiểm tra khác nhau.

### 12.4. So sánh với Prometheus API trực tiếp

Nếu Grafana inspector gửi:

~~~promql
sum by(job)(rate(http_requests_total{job="checkout"}[5m]))
~~~

gọi trực tiếp:

~~~bash
curl --fail --silent --show-error --get \
  'http://prometheus:9090/api/v1/query' \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total{job="checkout"}[5m]))'
~~~

So sánh **cùng evaluation time, backend, labels và time range**. Nếu Prometheus có data nhưng Grafana không có, nghi ngờ sai data source, variables, auth/tenant hoặc query mode.

## 13. Provision data source bằng YAML

Trong môi trường IaC, có thể cấu hình Grafana bằng YAML thường đặt tại:

~~~text
/etc/grafana/provisioning/datasources/
~~~

Ví dụ file `prometheus.yaml`:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus - Production
    uid: prometheus-prod
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      httpMethod: POST
      prometheusType: Prometheus
      timeInterval: 15s
~~~

| Trường | Vai trò |
| --- | --- |
| `apiVersion` | Schema provisioning |
| `name` | Tên hiển thị |
| `uid` | Định danh ổn định cho dashboards/references |
| `type: prometheus` | Chọn plugin Prometheus |
| `access: proxy` | Dùng Grafana backend làm proxy |
| `url` | Base URL nhìn từ Grafana server |
| `isDefault` | Chọn nguồn mặc định |
| `editable: false` | Hạn chế chỉnh qua UI |
| `httpMethod: POST` | HTTP method |
| `prometheusType: Prometheus` | Backend kind |
| `timeInterval: 15s` | Scrape/query interval sử dụng trong Grafana |

Đây là **nội dung minh họa**, không được ghi vào repo ngoài file bài học đã giao.

### 13.1. Vì sao UID quan trọng?

Nếu dashboard JSON tham chiếu UID `prometheus-prod`, việc tái tạo Grafana với YAML giữ cùng UID giúp dashboard trỏ đúng nguồn. Không dùng cùng UID cho hai nguồn khác nhau trong cùng một Grafana organization.

Có thể phân chia:

~~~text
prometheus-dev
prometheus-staging
prometheus-prod
~~~

### 13.2. Provisioned data source không nhất thiết chỉnh UI được

Với `editable: false` hoặc data source do provisioning quản lý, UI có thể khóa chỉnh sửa. Sửa YAML/IaC và reload/redeploy phù hợp, thay vì cố chỉnh một giá trị sẽ bị ghi đè sau restart.

Nếu data source chưa xuất hiện, kiểm tra đường dẫn provisioning, quyền đọc file, cú pháp YAML và Grafana server logs.

### 13.3. Bảo vệ secrets

Không commit mật khẩu thật trong provisioning file. Một cấu hình Basic Auth minh họa:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus - Secure
    uid: prometheus-secure
    type: prometheus
    access: proxy
    url: https://metrics.example.com
    basicAuth: true
    basicAuthUser: grafana-reader
    secureJsonData:
      basicAuthPassword: REPLACE_WITH_SECRET
    jsonData:
      httpMethod: POST
~~~

`REPLACE_WITH_SECRET` chỉ là placeholder, **không dùng trong hệ thống thật**. Inject credential từ secret management và bảo vệ file, runtime environment, logs, backups.

Nếu gateway dùng bearer header, Grafana provisioning có thể dùng:

~~~yaml
jsonData:
  httpHeaderName1: Authorization
secureJsonData:
  httpHeaderValue1: "Bearer REPLACE_WITH_SECRET"
~~~

Không bật OAuth identity forwarding một cách tùy tiện nếu nó làm header Authorization mong muốn bị ghi đè.

## 14. Bảo mật và phân quyền

Hai lớp khác nhau:

1. **Grafana RBAC**: ai được tạo, dùng hoặc sửa data source và dashboards.
2. **Prometheus/gateway auth**: Grafana có thể gọi endpoint nào và với credential/tenant nào.

Một Prometheus đơn lẻ không nhất thiết có label-level tenant isolation giống các hệ thống metrics đa thuê. Cần backend/gateway hỗ trợ phân quyền phù hợp khi nhiều nhóm dữ liệu có độ nhạy cảm khác nhau.

Tối thiểu:

- Không phơi Prometheus HTTP API không auth ra Internet.
- Dùng TLS trong các vùng mạng không tin cậy.
- Xác minh CA/server cert và mTLS khi được yêu cầu.
- Giới hạn egress/network policy tới endpoints cần thiết.
- Không ghi token vào logs, labels, URLs hoặc dashboard variables.
- Cấu hình nhóm quyền Grafana theo nguyên tắc tối thiểu.
- Nếu dùng Grafana Cloud tới nguồn private, chọn PDC hoặc kết nối bảo vệ được cho phép.

## 15. Troubleshooting kết nối mạng và HTTP

| Triệu chứng | Nguyên nhân phổ biến | Cách xử lý |
| --- | --- | --- |
| `connection refused` | Host/port không nghe | Kiểm tra server, Service, container port |
| `no such host` | DNS không phân giải từ Grafana backend | Kiểm tra Docker network hoặc K8s DNS |
| `i/o timeout` | Firewall, network policy, route lỗi hoặc backend treo | Kiểm tra từ vị trí Grafana server |
| `401 Unauthorized` | Credential thiếu/sai | Kiểm tra auth fields/headers |
| `403 Forbidden` | Backend/gateway từ chối quyền | Kiểm tra policy/tenant |
| `404 Not Found` | Base URL hoặc proxy path rewrite sai | Thử `/api/v1/query` từ base URL |
| `502/503` | Proxy/upstream/query engine có lỗi | Kiểm tra logs và readiness |
| `context deadline exceeded` | Network/query timeout | Khoanh URL, giảm range/series và kiểm tra timeout |
| `x509 unknown authority` | Grafana không tin CA | Cấp CA hợp lệ |
| TLS hostname mismatch | Certificate SAN/hostname không trùng | Dùng hostname và cert đúng |
| Save & test PASS nhưng Explore No data | Sai job/metric/time range | Thử `vector(1)` → `up` → metric thật |
| Grafana Cloud không tới private DNS | Không có private connectivity | Dùng PDC hoặc đường truy cập bảo vệ |
| POST lỗi nhưng GET chạy | Gateway policy chặn method | Cấu hình proxy hoặc cân nhắc GET |
| Data source không sửa được | Provisioning quản lý/`editable: false` | Sửa cấu hình gốc rồi reload |

### 15.1. Quy trình khoanh lỗi URL

1. Đọc URL mà data source đang dùng.
2. Kiểm tra DNS từ **môi trường Grafana**.
3. Kiểm tra port và readiness.
4. Gọi `/api/v1/query?query=vector(1)` qua URL/auth tương ứng.
5. Kiểm tra HTTP status code và response body.
6. Nếu reverse proxy dùng path prefix, xác minh rewrite chính xác.
7. Sau khi HTTP hoạt động mới chuyển sang phân tích PromQL/ingestion.

### 15.2. Khi Grafana Save & test PASS nhưng panel rỗng

1. Trong Explore, chọn đúng source rồi chạy `vector(1)`.
2. Chạy `up` không filter.
3. Đọc nhãn `job/instance/service/cluster` thật.
4. Chọn time range gần đây có dữ liệu.
5. Chạy metric raw trước khi dùng `rate`/aggregation.
6. Với histogram, kiểm tra `_bucket` và `le`.
7. Mở Query inspector của panel để xem variable expansion, mode và step.
8. Nếu raw response có data, xem transformations/field selection.
9. Nếu data source thực đang trỏ staging, sửa UID/selection.
10. Không gán No data thành 0 để che vấn đề scrape.

### 15.3. Khi vector(1) PASS nhưng up rỗng

Điều này chỉ ra query engine vẫn hoạt động. Kiểm tra:

- Prometheus có scrape jobs không?
- Targets đang trong Service Discovery?
- Nhãn bị relabel/drop không?
- Dữ liệu có bị stale/hết retention không?
- Bạn có đang truy vấn một Prometheus khác với hệ thống mong đợi không?
- Data source/backend có tenant restriction không?

Không nên kết luận chính Grafana mất kết nối chỉ vì `up` rỗng.

## 16. Dashboard variables và sự khác nhau giữa query thực và query trên editor

Grafana dashboards có thể dùng `$cluster`, `$namespace`, `$job`, `$instance`.

Ví dụ:

~~~promql
up{job="$job"}
~~~

Nếu biến `$job` thay thành `does-not-exist`, PromQL vẫn hợp lệ nhưng trả vector rỗng.

Một số biến hỗ trợ multiple values và All; matcher `=~` có thể cần thiết tùy cách Grafana escape values:

~~~promql
up{job=~"$job"}
~~~

Không thay tất cả `=` bằng `=~` thiếu kiểm soát: regex quá rộng có thể tạo hàng nghìn series. Xem **Query inspector** để biết selector cuối cùng được gửi.

### 16.1. Data source variable

Một panel có thể dùng data source variable đang chọn **Prometheus - Staging** dù người cấu hình vừa Save & test **Prometheus - Production** thành công.

Kiểm tra UID/tên nguồn trong panel editor và inspector, nhất là sau import dashboard JSON hoặc đổi UID lúc redeploy.

### 16.2. Time range và Min step

Nếu panel nhìn Last 6 hours nhưng bạn dùng instant query tại hiện tại để đối chiếu, kết quả có thể khác. Với range query, Grafana còn có thể align start/end với step; phải xem request thực.

Min step quá lớn có thể bỏ qua các thay đổi ngắn; min step quá nhỏ có thể khiến query quá nặng mà không thêm raw scrape samples.

## 17. Hiệu năng: kết nối tốt chưa chắc dashboard tốt

### 17.1. Ước lượng points

Một khoảng 24 giờ và step=1m:

~~~text
N = floor(86400 / 60) + 1 = 1441 điểm trên mỗi series
~~~

Với 200 series có dữ liệu đầy đủ:

~~~text
200 × 1441 ≈ 288.200 điểm
~~~

Chỉ riêng kết quả trả về đã đáng kể. Nếu có 20 panels chạy các truy vấn tương tự, Prometheus/Grafana có thể chịu tải lớn.

### 17.2. Chọn step và rate window

- Tăng step phù hợp khi vẽ lịch sử dài/khung biểu đồ hẹp.
- Không coi step=5m tự động là max/avg trong mỗi 5 phút.
- Nếu muốn thấy đỉnh gauge trong cửa sổ, dùng biểu thức như `max_over_time(metric[5m])`.
- Với counters, dùng cửa sổ rate đủ samples và thường `$__rate_interval` thích hợp trong Grafana.

### 17.3. Cardinality không được sửa bằng tăng step

Nếu `uri` chứa IDs như `/orders/12345`, số series có thể tăng theo traffic. Query:

~~~promql
rate(http_requests_total[5m])
~~~

có thể trả vô số series. Tăng step giảm số **điểm kết quả**, không giảm số **series ingest**.

Chuẩn hóa labels tại nguồn, ví dụ `uri="/orders/{orderId}"`, loại nhãn `request_id` hoặc `user_id` khỏi metrics và aggregate theo service/route hữu hạn.

### 17.4. Recording rules

Các truy vấn lặp nhiều lần như:

~~~promql
sum by(service) (rate(http_requests_total[5m]))
~~~

có thể được lưu trong recording rule nếu hệ thống thực sự dùng thường xuyên, đã kiểm chứng semantics và cardinality output chấp nhận được. Recording rules tạo **thêm series**, không tự xóa TSDB cost của raw metrics.

### 17.5. Query inspector làm bằng chứng tuning

Ghi lại:

~~~text
Final PromQL:
Time range:
Step:
Datasource UID:
Number of series:
Query duration:
Warnings / errors:
~~~

Tối ưu từng yếu tố có kiểm soát. Đừng tăng timeouts và refresh rate chỉ để che một biểu thức có cardinality quá lớn.

## 18. Runbook nghiệm thu từ đầu tới cuối

### Bước 1 — Sơ đồ đường kết nối

~~~text
Grafana deployment
  └── URL / DNS / firewall / TLS / auth
       └── Prometheus HTTP API
            └── scrape jobs + targets + TSDB
~~~

Ghi URL từ **Grafana backend**, không phải từ trình duyệt.

### Bước 2 — Kiểm tra HTTP

~~~bash
curl --fail --silent --show-error \
  'http://prometheus:9090/-/ready'
~~~

Nếu không reachable, sửa network/DNS/auth/TLS trước.

### Bước 3 — Kiểm tra query engine

~~~bash
curl --fail --silent --show-error --get \
  'http://prometheus:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)'
~~~

Nếu lỗi, kiểm tra HTTP status/body và quyền API.

### Bước 4 — Thêm data source + Save & test

Đặt đúng Name/URL/backend type, HTTP method, scrape interval và authentication. Bấm Save & test; ghi kết quả cụ thể.

### Bước 5 — Explore theo ba mức

~~~promql
vector(1)
~~~

~~~promql
up
~~~

~~~promql
up{job="checkout"}
~~~

Ghi nhãn/giá trị, phân biệt `up=0` với No data.

### Bước 6 — Query nghiệp vụ

~~~promql
sum by(job) (
  rate(http_requests_total{job="checkout"}[$__rate_interval])
)
~~~

Nếu raw counter không có, kiểm tra exporter và scrape trước.

### Bước 7 — Query inspector

Ghi nhận data source, PromQL cuối, start/end/step và series count. Nếu panel và Explore khác nhau, so sánh time range, variables và transforms.

### Bước 8 — Kiểm tra production readiness

Xác minh credential/secrets, TLS, Grafana RBAC, URL private, UID ổn định, query cost, interval và runbook. Chỉ coi công việc hoàn tất khi **kết nối + query + metric thực của dịch vụ** đều đạt.

## 19. Bài tập thực hành có đáp án

### Bài 1 — Docker localhost

Grafana và Prometheus nằm ở hai containers cùng Compose network; Prometheus service tên `prometheus`. URL đúng là gì?

**Đáp án:** `http://prometheus:9090`. `localhost:9090` trong container Grafana chỉ trỏ về container đó.

### Bài 2 — Save & test và scrape

Save & test PASS, `vector(1)` trả 1, nhưng `up` trống. Đã chứng minh checkout được scrape chưa?

**Đáp án:** Chưa. Kết nối và query engine hoạt động, cần kiểm tra Prometheus scrape configuration, targets và nhãn.

### Bài 3 — `up=0` khác No data

Một series `up{job="checkout",instance="a"} 0` có ý nghĩa gì so với không có series?

**Đáp án:** `0` là target đã được biết nhưng scrape lỗi; thiếu series có thể do target không còn trong discovery, metric stale hoặc selector sai.

### Bài 4 — Kubernetes URL

Service tên `prometheus-server`, namespace `monitoring`, port 9090. URL mẫu?

**Đáp án:** `http://prometheus-server.monitoring.svc.cluster.local:9090` nếu Service và network policy tương ứng đúng.

### Bài 5 — Base URL

Người dùng nhập `http://prometheus:9090/api/v1/query?query=up` vào Prometheus server URL. Sửa thế nào?

**Đáp án:** Nhập base URL `http://prometheus:9090`. Grafana sẽ tự gọi các endpoints API cần thiết.

### Bài 6 — Query engine

Vì sao `vector(1)` có thể thành công dù không có exporter?

**Đáp án:** Nó tạo sample từ PromQL chứ không đọc metrics đã scrape.

### Bài 7 — Request throughput

Viết query request/s theo service cho counter `http_requests_total` trong Grafana.

**Đáp án:**

~~~promql
sum by(service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Phải có nhãn `service` trên metric thực. Khi chạy trực tiếp trên Prometheus, thay macro bằng duration cụ thể như `[5m]`.

### Bài 8 — Biểu đồ rỗng vì biến

Explore query `up{job="checkout"}` có dữ liệu, panel query `up{job="$job"}` rỗng. Kiểm tra gì?

**Đáp án:** Dùng Query inspector để xem giá trị thực thay cho `$job`, datasource UID và time range; biến có thể trỏ tới job khác.

### Bài 9 — Scrape interval và step

Prometheus scrape 15s, Grafana query step 1m. Có làm Prometheus scrape chậm còn 1m không?

**Đáp án:** Không. Step điều khiển các mốc đánh giá query range; scrape_interval vẫn 15s.

### Bài 10 — P95 trống

`up` có dữ liệu nhưng `histogram_quantile(...)` trống. Có phải lỗi mạng Grafana?

**Đáp án:** Không nhất thiết. Kiểm tra histogram buckets, metric name, labels, cửa sổ rate và dữ liệu request thực tế.

### Bài 11 — TLS

Grafana báo x509 unknown authority. Có nên bật Skip TLS verify để sửa production?

**Đáp án:** Không. Cần cài CA chain và xác minh certificate/server name.

### Bài 12 — Provisioned data source

UI không cho sửa URL vì `editable: false`. Nên sửa ở đâu?

**Đáp án:** Sửa YAML/IaC nguồn, sau đó reload/redeploy Grafana theo cơ chế được hỗ trợ.

### Bài 13 — UID

Vì sao khai báo `uid: prometheus-prod` trong provisioning?

**Đáp án:** Giữ định danh ổn định cho dashboards, panels và hệ thống quản lý cấu hình sau redeploy.

### Bài 14 — Grafana Cloud

Grafana Cloud không truy cập được K8s Service DNS nội bộ. Có nên mở cổng Prometheus 9090 công khai?

**Đáp án:** Không. Dùng PDC hoặc đường kết nối riêng có auth/TLS theo chính sách tổ chức.

### Bài 15 — Cardinality

Metric HTTP có nhãn `request_id` tạo rất nhiều series. Tăng step lên 5m có giảm ingest cardinality không?

**Đáp án:** Không. Chỉ giảm số mốc query/output; phải sửa nhãn ngay từ instrumentation/exporter.

### Bài 16 — Ratio nhãn

Hai metric numerator và denominator của error ratio dùng nhãn `job` khác nhau. Vì sao query có thể rỗng?

**Đáp án:** Vector matching không tìm được cặp. Cần thống nhất khóa/aggregation theo service/job thực tế.

### Bài 17 — HTTP 401

Save & test báo 401. Lỗi ở scrape hay data source authentication?

**Đáp án:** Thường là Grafana chưa xác thực đúng với API backend/gateway. Cần kiểm tra credentials và headers trước; scrape application là một lớp khác.

### Bài 18 — Panel No data nhưng response có series

Query inspector có data frames nhưng panel vẫn No data. Cần xem gì?

**Đáp án:** Kiểm tra visualization type, field selection, transforms, overrides và query format chứ không tự kết luận network lỗi.

## 20. Checklist trước khi nghiệm thu

- [ ] Xác định đúng vị trí chạy Grafana và Prometheus.
- [ ] Chọn base URL truy cập được từ Grafana backend.
- [ ] Không dùng `localhost` sai network namespace trong Docker.
- [ ] Kiểm tra K8s Service DNS/port/policy nếu có.
- [ ] Test `/-/ready` và `/api/v1/query` từ môi trường phù hợp.
- [ ] Có quyền tạo/chỉnh data source trong Grafana.
- [ ] Chọn đúng plugin và Prometheus-compatible backend type.
- [ ] Name giúp phân biệt environments, UID ổn định.
- [ ] HTTP method GET/POST phù hợp proxy và độ dài truy vấn.
- [ ] Scrape interval của Grafana hợp với cấu hình Prometheus.
- [ ] Hiểu Grafana setting không thay đổi Prometheus scrape thực.
- [ ] Credential/auth/TLS/CA được cấu hình đúng và bảo mật.
- [ ] Không bỏ qua TLS verification ở production.
- [ ] Save & test thành công và lưu lại thông báo.
- [ ] Explore `vector(1)` trả 1.
- [ ] Explore `up` trả targets với nhãn thật.
- [ ] Xác minh đúng `up{job="checkout"}` hoặc job thật tương ứng.
- [ ] Phân biệt `up=0` với missing series.
- [ ] Kiểm tra metric ứng dụng raw trước khi dùng rate/aggregation.
- [ ] Dùng `$__rate_interval` đúng ngữ cảnh Grafana.
- [ ] Phân biệt query step, scrape interval và PromQL range window.
- [ ] Dùng Query inspector khi No data/sai label/variable.
- [ ] Chọn đúng time range, unit và visualization.
- [ ] Không làm No data thành 0 để che lỗi scrape.
- [ ] Nếu provision qua YAML, kiểm tra file, UID và chính sách secret.
- [ ] Giới hạn time range, số series, query cost và refresh rate.
- [ ] Giảm cardinality của nhãn động tại nguồn.
- [ ] Khi Grafana Cloud dùng nguồn private, có đường truy cập bảo vệ.
- [ ] Kiểm tra khả năng truy vấn thật, không chỉ nút Save & test.
- [ ] Có runbook cho DNS/auth/TLS/PromQL/ingestion.
- [ ] Xác nhận data source đủ tin cậy trước khi dùng cho dashboard/alert production.

**Ghi nhớ:** Thêm Prometheus vào Grafana là thiết lập **đường truy vấn từ Grafana backend tới Prometheus HTTP API**, không phải cấu hình scrape. **Save & test** xác minh kết nối API; **Explore với `vector(1)`, `up` và một metric ứng dụng thật** xác minh query engine và dữ liệu. Khi có No data, hãy tách kết nối, quyền truy cập, nhãn/PromQL, time range và trạng thái ingest trước khi sửa bất kỳ thứ gì.

## Tài liệu tham khảo

- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/)
- [Grafana — Prometheus query editor và Query inspector](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana — Troubleshoot Prometheus data source issues](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
- [Grafana — Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/)
- [Grafana — Provision Grafana/data sources](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — PromQL basics và staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
