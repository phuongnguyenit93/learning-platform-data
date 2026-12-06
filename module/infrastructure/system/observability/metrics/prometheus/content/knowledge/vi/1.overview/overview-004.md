# Mô hình thu thập chủ động qua HTTP và các trường hợp nhận dữ liệu đẩy

Prometheus là hệ thống giám sát lưu trữ **metrics dưới dạng chuỗi thời gian** (time series). Trong module `OBSERVABILITY_METRICS_PROMETHEUS`, việc nắm vững cách metrics đi từ ứng dụng vào Prometheus là nền tảng để cấu hình scrape, service discovery, relabeling, truy vấn PromQL, xây dựng recording/alerting rules, tích hợp Grafana và kiểm soát chi phí TSDB, cardinality. Bài này tập trung vào **thu thập chủ động qua HTTP (pull)**, lý do Prometheus chọn mô hình đó và các trường hợp cần tiếp nhận metrics theo hướng **đẩy (push)**.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Giải thích đường đi của một sample từ endpoint `/metrics` đến TSDB và phân biệt **target**, **job**, **scrape** và **time series**.
2. Cấu hình một scrape job qua HTTP, kiểm tra `up` và nhận biết sự khác nhau giữa target hỏng với target đã biến mất khỏi danh sách discovery.
3. Chọn đúng hướng cho ứng dụng chạy lâu dài, batch job ngắn, công việc gắn với một máy và hạ tầng bị ngăn cách bởi mạng.
4. Mô tả chính xác vai trò của Pushgateway, `remote_write` và OTLP receiver, bao gồm giới hạn và rủi ro vận hành.

## 2. Luồng mặc định: Prometheus chủ động lấy metrics

Trong mô hình pull, **ứng dụng hoặc exporter mở một HTTP endpoint để công bố trạng thái hiện tại**; Prometheus chủ động gửi yêu cầu HTTP đến endpoint này theo chu kỳ. Ứng dụng không cần biết địa chỉ Prometheus và cũng không phải chủ động gửi từng sự kiện.

```mermaid
flowchart LR
    SD["Static config /<br/>service discovery"] -->|"Danh sách target"| P["Prometheus<br/>scrape manager"]
    P -->|"1. HTTP GET /metrics"| A["Ứng dụng có instrument<br/>/metrics"]
    A -->|"2. Metrics response"| P
    P -->|"1. HTTP GET /metrics"| E["Exporter<br/>/metrics"]
    E -->|"2. Metrics response"| P
    P --> TSDB["TSDB cục bộ<br/>samples + labels"]
    TSDB --> Q["PromQL / rules"]
    Q --> G["Grafana, API, cảnh báo"]
```

> **Chú ý chiều mũi tên:** Prometheus khởi tạo yêu cầu `GET /metrics`; ứng dụng/exporter chỉ phản hồi nội dung metrics khi được hỏi.

Một vòng scrape diễn ra như sau:

1. **Xác định target.** Prometheus nhận danh sách địa chỉ từ `static_configs` hoặc cơ chế discovery như Kubernetes, Consul, file-based discovery. `relabel_configs` có thể giữ, loại bỏ hoặc thay đổi nhãn/địa chỉ target **trước khi scrape**.
2. **Gửi HTTP request.** Khi đến lịch, Prometheus gọi `GET` tới `scheme://host:port/metrics` (mặc định dùng HTTP và đường dẫn `/metrics`). Giao thức, xác thực, TLS, path, timeout đều có thể cấu hình.
3. **Đọc phản hồi.** Endpoint trả các metric family dưới dạng Prometheus exposition format hoặc OpenMetrics/định dạng được phiên bản Prometheus hỗ trợ. Mỗi sample có tên metric, giá trị số và tập nhãn.
4. **Gắn nhãn và nạp mẫu.** Prometheus gắn nhãn target như `job`, `instance`, xử lý `metric_relabel_configs` nếu có, kiểm tra giới hạn và ghi các sample hợp lệ vào TSDB. Mẫu được ghi nhận theo thời điểm scrape theo mặc định; một số định dạng có thể mang timestamp tường minh.
5. **Truy vấn và sử dụng.** PromQL đọc chuỗi thời gian; recording rules có thể lưu kết quả tính toán thành metrics mới, alerting rules đánh giá điều kiện và gửi cảnh báo, Grafana truy vấn dữ liệu qua Prometheus API.

**Ví dụ một lần scrape.** Dịch vụ đơn hàng công bố:

```text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{method="GET",status="200"} 1527
http_requests_total{method="POST",status="500"} 8
# HELP process_resident_memory_bytes Resident memory in bytes.
# TYPE process_resident_memory_bytes gauge
process_resident_memory_bytes 22523904
```

Khi Prometheus scrape target `orders-api:8080` thuộc job `orders_api`, một series có thể được lưu dưới dạng:

```promql
http_requests_total{job="orders_api",instance="orders-api:8080",method="GET",status="200"}
```

Số `1527` là **giá trị counter tại thời điểm đo**, không phải số request chỉ xảy ra trong khoảng scrape. Muốn tính tốc độ request mỗi giây trong 5 phút, sử dụng:

```promql
sum by (status) (rate(http_requests_total{job="orders_api"}[5m]))
```

Hai sample có cùng tên metric và cùng toàn bộ tập nhãn thuộc **cùng một time series**. Chỉ cần một giá trị nhãn thay đổi, chẳng hạn `status="500"` thay cho `status="200"`, đó là series khác. Vì vậy thiết kế nhãn ảnh hưởng trực tiếp đến số lượng series mà TSDB phải quản lý.

### Các khái niệm dễ nhầm

| Khái niệm | Ý nghĩa trong cơ chế pull |
|---|---|
| **Exporter / instrumented app** | Tiến trình cung cấp HTTP endpoint xuất metrics. Exporter có thể chuyển số liệu từ hệ thống chưa có Prometheus instrumentation (ví dụ node exporter). |
| **Target** | Một endpoint cụ thể mà Prometheus sẽ scrape, thường được nhận dạng bằng nhãn `instance`. |
| **Job** | Nhóm target có cùng mục đích, cấu hình bởi `job_name`; tên job thường trở thành nhãn `job`. |
| **Scrape** | Một lần Prometheus lấy và xử lý metrics từ một target. |
| **Scrape interval** | Khoảng thời gian giữa các lần lấy metrics được lập lịch cho target. |
| **Scrape timeout** | Thời gian tối đa cho một lần scrape; không được lớn hơn scrape interval. |
| **Sample** | Một giá trị metric tại một timestamp, thuộc một time series cụ thể. |
| **Service discovery** | Cơ chế tìm target khi địa chỉ IP, pod hoặc instance có thể thay đổi. |

Ví dụ với interval **15 giây**, Prometheus cố gắng lấy ảnh chụp trạng thái ở các mốc gần `00:00`, `00:15`, `00:30`... Nếu counter tăng hàng trăm lần giữa hai lần scrape, ứng dụng chỉ công bố **giá trị tích lũy hiện tại**; Prometheus không tiếp nhận hàng trăm sự kiện riêng lẻ. Một công việc chỉ sống 2 giây có thể khởi chạy rồi kết thúc giữa hai lần scrape, khiến Prometheus không quan sát được endpoint của nó.

## 3. Vì sao pull qua HTTP là lựa chọn mặc định?

**Dễ kiểm tra target:** Prometheus biết một target cần được lấy dữ liệu vào lúc nào và lần lấy có thành công hay không. Với mỗi target được scrape, Prometheus tạo metric `up`: bằng `1` nếu scrape thành công và `0` nếu thất bại. Điều này hỗ trợ phân biệt lỗi kết nối/endpoint với các vấn đề ở tầng nghiệp vụ.

**Quản lý lịch thu thập tập trung:** đội vận hành kiểm soát `scrape_interval`, `scrape_timeout`, auth/TLS và số target ở phía Prometheus. Cùng một endpoint có thể được nhiều Prometheus scrape độc lập, hữu ích khi thử rule hoặc dựng một hệ thống giám sát dự phòng.

**Khả năng khám phá và kiểm tra thủ công:** có thể dùng trình duyệt hoặc `curl` để đọc ngay metrics của target. Khi một pod bị thay thế, discovery cập nhật danh sách target; các time series cũ cuối cùng không còn trả về trong truy vấn tức thời theo cơ chế staleness/lookback, dù dữ liệu lịch sử vẫn được lưu theo retention.

**Ít phụ thuộc hai chiều:** ứng dụng chỉ cần phục vụ endpoint. Không phải cấu hình địa chỉ Prometheus trong từng ứng dụng và không cần dồn toàn bộ trạng thái gửi đi vào một collector trung tâm.

Mô hình pull vẫn có điều kiện tiên quyết: Prometheus **phải kết nối được tới endpoint**, và endpoint cần tồn tại đủ lâu để được scrape. NAT, firewall, mạng tách biệt hoặc tiến trình quá ngắn là những trường hợp cần thiết kế bổ sung.

## 4. Cấu hình và quan sát một scrape job HTTP

Ví dụ `prometheus.yml` dưới đây thu thập từ chính Prometheus, dịch vụ đơn hàng và một Pushgateway để chuẩn bị cho phần sau:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: orders_api
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets: ["orders-api:8080"]
        labels:
          environment: lab

  - job_name: pushgateway
    honor_labels: true
    static_configs:
      - targets: ["pushgateway:9091"]
```

`orders-api:8080` và `pushgateway:9091` là **địa chỉ minh họa**, cần thay bằng hostname/IP truy cập được **từ tiến trình Prometheus**. Nếu Prometheus chạy trong container, `localhost` trỏ về chính container đó; chỉ giữ `localhost:9090` khi Prometheus có thể tự truy cập mình qua địa chỉ này. Job `pushgateway` sẽ có ý nghĩa khi Pushgateway thực sự chạy.

Một vài thao tác kiểm tra:

```bash
# Đọc trực tiếp endpoint của ứng dụng.
curl --fail --silent --show-error http://orders-api:8080/metrics

# Kiểm tra cấu hình trước khi nạp vào Prometheus.
promtool check config prometheus.yml

# API kiểm tra target hiện tại; hoặc mở Prometheus UI > Status > Targets.
curl --fail --silent --show-error http://localhost:9090/api/v1/targets
```

Trong Prometheus Expression Browser, có thể chạy:

```promql
# Trạng thái từng target thuộc job.
up{job="orders_api"}

# Thời gian của lần scrape gần nhất, tính bằng giây.
scrape_duration_seconds{job="orders_api"}

# Số sample đọc được trước bước metric relabeling.
scrape_samples_scraped{job="orders_api"}
```

Các dòng chú thích ở khối trên chỉ dùng để giải thích; khi nhập vào ô query, hãy nhập **từng biểu thức**. `up == 1` khẳng định **scrape thành công**, không đảm bảo API đang phục vụ đúng yêu cầu nghiệp vụ. `up == 0` cho biết scrape thất bại (ví dụ timeout, kết nối lỗi hoặc phản hồi metrics không hợp lệ). Nếu target bị loại khỏi discovery thì bản thân series `up` của target đó có thể **biến mất**, nên chỉ lọc `up == 0` sẽ không bao quát mọi tình huống mất target.

Ví dụ phân biệt hai tình huống:

```promql
# Target còn trong danh sách scrape nhưng lần lấy thất bại.
up{job="orders_api"} == 0

# Không còn series up nào cho toàn bộ job tại thời điểm truy vấn.
absent(up{job="orders_api"})
```

`absent()` chỉ báo thiếu toàn bộ tập series khớp selector; nó **không** tự phát hiện thiếu một replica cụ thể nếu job vẫn còn các replica khác. Muốn giám sát số replica kỳ vọng cần thêm tín hiệu từ Kubernetes/service discovery hoặc quy tắc so sánh theo nhóm.

### Scrape interval không phải độ trễ cảnh báo cuối cùng

Một sự cố có thể xuất hiện giữa hai lần scrape. Độ trễ phát hiện phụ thuộc chu kỳ scrape, thời gian xử lý, evaluation interval của alerting rules và thời gian `for` (nếu cấu hình). Giảm interval có thể phát hiện nhanh hơn nhưng tăng số lần gửi HTTP request, lượng sample nạp, CPU, mạng và chi phí lưu trữ. Vì vậy cần chọn interval theo yêu cầu SLO và đặc tính hệ thống, đồng thời theo dõi `scrape_duration_seconds`, `scrape_samples_scraped` và độ trễ query.

## 5. Khi nào cần nhận dữ liệu đẩy? Pushgateway cho batch job ngắn

Giả sử job `nightly_cleanup` chạy lúc 02:00, hoàn tất trong 3 giây và thoát. Nếu scrape mỗi 15 giây, Prometheus có thể không bao giờ thấy tiến trình đang chạy. Với **batch job ở cấp dịch vụ** (kết quả đại diện cho cả dịch vụ, không gắn với một máy hoặc pod cụ thể), mô hình phù hợp là:

```mermaid
flowchart LR
    B["Batch job<br/>chạy ngắn"] -->|"HTTP PUT/POST<br/>metrics sau khi chạy"| PG["Pushgateway<br/>giữ kết quả gần nhất"]
    P["Prometheus"] -->|"GET /metrics<br/>theo lịch"| PG
    PG -->|"Metrics response"| P
    P --> D["TSDB / PromQL<br/>dashboard + alert"]
```

**Điểm cốt lõi:** batch job **đẩy vào Pushgateway**, sau đó **Prometheus vẫn scrape Pushgateway bằng HTTP**. Pushgateway là một điểm trung gian lưu lại lần đẩy gần nhất theo nhóm metric; nó không phải hàng đợi sự kiện, không ghi lịch sử thay Prometheus và không làm mọi target trở thành hệ thống push.

Ví dụ sau được chạy **sau khi batch xác nhận thành công** và Pushgateway đã có sẵn trên `localhost:9091`:

```bash
printf '# TYPE batch_last_success_timestamp_seconds gauge\nbatch_last_success_timestamp_seconds %s\n' "$(date +%s)" \
  | curl --fail --show-error --request PUT --data-binary @- \
      'http://localhost:9091/metrics/job/nightly_cleanup'
```

Trong ví dụ này:

- `batch_last_success_timestamp_seconds` là gauge giữ **Unix timestamp của lần chạy thành công gần nhất**, không phải counter.
- Đường dẫn `/metrics/job/nightly_cleanup` tạo **grouping key** `job="nightly_cleanup"`. Không gắn `instance` hoặc `pod` cho công việc vốn có ý nghĩa ở mức dịch vụ.
- HTTP `PUT` thay thế metric group tại grouping key đó bằng nội dung vừa gửi. Với `POST`, hành vi cập nhật theo metric family khác `PUT`; cần lựa chọn phù hợp vòng đời cập nhật, tránh lưu lại metric cũ ngoài ý muốn.
- Prometheus lấy mẫu giá trị mới trong lần scrape kế tiếp. Những lần scrape tiếp theo vẫn thấy cùng giá trị nếu chưa có lượt push mới.

Với `honor_labels: true` ở job scrape Pushgateway, các nhãn `job`/`instance` từ metrics đã push được giữ lại khi trùng nhãn server gắn; điều này thường cần thiết để không đánh mất danh tính job batch. Kiểm tra tài liệu cấu hình trước khi bật tùy chọn này cho các exporter thông thường.

Có thể xây dựng phép đo độ trễ của lịch chạy:

```promql
# Bao nhiêu giây đã trôi qua từ lần batch thành công gần nhất?
time() - batch_last_success_timestamp_seconds{job="nightly_cleanup"}

# Với job dự kiến thành công ít nhất mỗi 24 giờ,
# vượt 26 giờ thì cần điều tra (ví dụ có 2 giờ dung sai).
time() - batch_last_success_timestamp_seconds{job="nightly_cleanup"} > 26 * 60 * 60

# Job chưa từng push, metric đã bị xóa hoặc không được scrape.
absent(batch_last_success_timestamp_seconds{job="nightly_cleanup"})
```

Các câu query có chú thích là **ví dụ độc lập**. Trong production, alert cần xét cả việc Pushgateway có `up == 1` hay không, tránh hiểu nhầm lỗi Pushgateway thành lỗi thực thi batch. Metric `push_time_seconds` được Pushgateway cung cấp ghi thời điểm **push thành công vào gateway**, không đồng nghĩa batch đã hoàn thành **thành công**; vì vậy nên có metric riêng phản ánh kết quả nghiệp vụ.

### Những rủi ro phải chủ động quản lý

1. **Dữ liệu cũ không tự biến mất.** Pushgateway tiếp tục công bố series đã push dù batch, pod hoặc máy nguồn không còn tồn tại. Cần kế hoạch xóa khi job bị bỏ hoặc nhóm nhãn thay đổi.
2. **`up` chỉ phản ánh gateway.** `up{job="pushgateway"} == 1` nghĩa là Prometheus scrape được Pushgateway; nó **không chứng minh** batch vẫn đang chạy hoặc vừa chạy thành công.
3. **Cardinality tăng vì nhãn thay đổi.** Nếu mỗi lần chạy dùng `run_id`, `pod_uid` hoặc `timestamp` làm label, Pushgateway tích lũy nhiều grouping key và series. Hãy giữ nhóm nhãn ổn định.
4. **Gateway là điểm phụ thuộc.** Cần giám sát availability, khả năng tiếp nhận push, persistence (nếu cần) và dung lượng; đừng dùng một gateway chung như điểm tập trung mặc định cho mọi instance.

Khi một job bị loại bỏ vĩnh viễn, có thể xóa nhóm metrics bằng API (chỉ khi chắc chắn không còn dùng):

```bash
curl --fail --show-error --request DELETE \
  'http://localhost:9091/metrics/job/nightly_cleanup'
```

Xóa khỏi Pushgateway **không xóa dữ liệu lịch sử trong TSDB**. Dữ liệu đã scrape vẫn được Prometheus giữ đến khi hết thời hạn lưu trữ và các truy vấn thời điểm hiện tại sẽ tuân theo cơ chế staleness/lookback.

### Không dùng Pushgateway cho mọi công việc ngắn

Một cron job **gắn với máy cụ thể** (ví dụ cập nhật bảo mật trên từng server) nên xuất metrics thông qua **node exporter textfile collector**: script viết file `.prom` theo dạng exposition format vào thư mục textfile collector; node exporter đọc file đó ở lần Prometheus scrape kế tiếp. Như vậy vòng đời và nhãn máy được giữ đúng.

Nếu chỉ gặp vấn đề **NAT/firewall**, hãy cân nhắc đặt Prometheus ở cùng phía mạng với target, dùng một Prometheus/agent ở mạng đó để scrape rồi gửi dữ liệu đi, hoặc dùng cơ chế proxy phù hợp như **PushProx**. Việc dùng Pushgateway cho hàng nghìn ứng dụng chạy liên tục chỉ để tránh kết nối vào không giải quyết tốt việc kiểm tra sức khỏe của từng instance và vòng đời series.

## 6. Các cơ chế push khác và hướng dữ liệu của chúng

Từ “push” thường được dùng cho nhiều giao thức khác nhau. Cần phân biệt **ứng dụng đẩy metrics vào một receiver** với **Prometheus chuyển dữ liệu đã scrape sang kho lưu trữ khác**:

| Cơ chế | Ai khởi tạo việc gửi? | Nơi nhận | Vai trò thông thường |
|---|---|---|---|
| **HTTP scrape (pull)** | Prometheus | Endpoint `/metrics` của ứng dụng/exporter | Phương án mặc định cho dịch vụ sống lâu và target truy cập được. |
| **Pushgateway** | Batch job push vào gateway; Prometheus pull từ gateway | Pushgateway rồi Prometheus | Lưu kết quả batch ngắn **ở cấp dịch vụ** để lần scrape sau không bỏ lỡ. |
| **Prometheus `remote_write` (gửi ra)** | Prometheus hoặc Prometheus Agent | Remote storage/receiver tương thích | Gửi dữ liệu đã thu thập sang hệ thống khác để lưu trữ/tổng hợp; **không thay đổi bản chất pull của nguồn ban đầu**. |
| **Remote Write receiver của Prometheus** | Một remote-write sender | `/api/v1/write` trên Prometheus | Tiếp nhận remote write trong các tình huống có chủ đích; không được khuyến nghị làm đường nạp metrics mặc định thay scrape. |
| **OTLP HTTP receiver của Prometheus** | OpenTelemetry SDK/Collector tương thích OTLP HTTP | `/api/v1/otlp/v1/metrics` | Tích hợp nguồn OpenTelemetry khi kiến trúc cần gửi OTLP trực tiếp vào Prometheus. |
| **Node exporter textfile collector** | Script ghi file cục bộ; Prometheus scrape node exporter | Node exporter `/metrics` | Kết quả job liên quan đến trạng thái **một host**. |

Trong các phiên bản Prometheus có hỗ trợ, hai receiver sau **không bật mặc định**:

```bash
# Ví dụ tùy chọn khởi động Prometheus khi kiến trúc thực sự cần nhận OTLP HTTP.
prometheus --config.file=prometheus.yml --web.enable-otlp-receiver

# Nếu cần nhận Prometheus Remote Write tại /api/v1/write.
prometheus --config.file=prometheus.yml --web.enable-remote-write-receiver
```

**Không mặc định mở các endpoint nhận dữ liệu ra Internet.** Prometheus có thể được triển khai không kèm xác thực ở tầng HTTP; khi bật receiver, cần giới hạn mạng truy cập, dùng TLS/xác thực hoặc reverse proxy phù hợp và cân nhắc tải nạp. OTLP receiver ở đây là **HTTP**, không phải cổng OTLP gRPC mặc định của nhiều công cụ OpenTelemetry. Việc mapping resource attributes thành labels phải được thiết kế cẩn thận để tránh phát sinh series vô hạn.

Một collector có thể **nhận OTLP push từ ứng dụng** nhưng lại **expose endpoint để Prometheus scrape**; hướng dữ liệu ở từng chặng không nhất thiết giống nhau. Tương tự, Prometheus có thể **pull từ ứng dụng rồi remote-write ra backend khác** trong cùng kiến trúc.

## 7. Chọn phương án cho một hệ thống thực tế

| Tình huống | Cách làm nên cân nhắc | Vì sao |
|---|---|---|
| API/worker chạy liên tục, endpoint truy cập được | Instrument và scrape trực tiếp qua HTTP | `up` theo từng instance, discovery/relabeling, vòng đời target rõ ràng. |
| MySQL, Linux host, dịch vụ chưa có `/metrics` | Dùng exporter phù hợp rồi scrape | Chuyển chỉ số hệ thống sẵn có sang format Prometheus. |
| Job xóa dữ liệu dùng chung mỗi đêm, chạy vài giây | Pushgateway với grouping key ổn định | Giữ kết quả đến lần scrape kế tiếp; theo dõi thời điểm thành công gần nhất. |
| Cron job cập nhật trên từng máy | Node exporter textfile collector | Metrics giữ ngữ nghĩa vòng đời của host; không để lại nhiều grouping key cũ. |
| Target nằm sau NAT/firewall | Prometheus/agent gần target hoặc giải pháp proxy thích hợp | Vẫn giám sát được từng instance và nhận biết scrape lỗi. |
| Nguồn quan sát phát OTLP từ OpenTelemetry | Collector/exporter phù hợp; có thể cân nhắc OTLP HTTP receiver | Bổ sung luồng ingest khi cần, kèm kiểm soát nhãn, bảo mật và tải. |
| Muốn tập trung lưu metrics nhiều cụm lâu dài | Scrape cục bộ rồi `remote_write` tới backend tương thích | Tách việc thu thập gần ứng dụng khỏi nơi lưu trữ và tổng hợp. |

Không nên mặc định chọn push vì nó có vẻ “nhanh hơn”: độ tươi của dữ liệu còn phụ thuộc chu kỳ scrape, hàng đợi/receiver, thời gian truyền, rule evaluation và dashboard refresh. Hãy xác định **mục tiêu quan sát, vòng đời workload, khả năng kết nối mạng và cách phát hiện mất dữ liệu** trước khi chọn.

## 8. Bài thực hành: quan sát pull và push trên cùng Prometheus

**Điều kiện:** có Prometheus, Pushgateway, `curl`, và cấu hình `prometheus.yml` đã điều chỉnh địa chỉ theo môi trường của bạn. Có thể thực hành ngay trên laptop bằng binary hoặc container; nếu dùng container, phải bảo đảm DNS/network cho các target trong cấu hình.

1. **Bật job `prometheus` tự scrape** theo cấu hình mục 4. Mở `http://localhost:9090/targets` và xác nhận target của Prometheus ở trạng thái **UP**; truy vấn `up{job="prometheus"}` trả `1`.
2. **Quan sát nội dung HTTP** bằng `curl http://localhost:9090/metrics`. Tìm `prometheus_http_requests_total` hoặc một metric tự giám sát khác. Đối chiếu tên, labels và giá trị với dữ liệu truy vấn trong UI.
3. **Bật Pushgateway** và xác nhận target `pushgateway` ở trạng thái **UP**. Lúc này `up{job="pushgateway"} == 1` chỉ cho biết scrape gateway thành công.
4. **Giả lập batch chạy thành công** bằng lệnh `printf | curl --request PUT` ở mục 5; chờ qua ít nhất một chu kỳ scrape. Truy vấn `batch_last_success_timestamp_seconds{job="nightly_cleanup"}`, rồi `time() - batch_last_success_timestamp_seconds{job="nightly_cleanup"}`.
5. **Kiểm tra vòng đời series:** ngừng batch (không push mới) và tiếp tục truy vấn. Giá trị timestamp vẫn giữ nguyên trong khi thời gian kể từ lần thành công tăng lên. Thực hiện lệnh `DELETE` trong môi trường lab, chờ scrape tiếp theo và quan sát series không còn hiện diện như một series hiện hành.
6. **Thử trường hợp lỗi scrape:** ngừng Pushgateway trong lab. Quan sát `up{job="pushgateway"}` chuyển từ `1` sang `0` nếu target vẫn nằm trong cấu hình. Khởi động lại gateway và xác nhận khôi phục. Nếu đã xóa target khỏi cấu hình/discovery, kiểm tra sự khác nhau giữa `up == 0` và không còn series `up`.

Sau bài thực hành, hãy tự giải thích ba câu hỏi vận hành: **(a)** batch đã thất bại hay chỉ có gateway không truy cập được, **(b)** đâu là dấu hiệu batch chưa chạy đúng lịch, và **(c)** điều gì xảy ra với series khi một nhóm Pushgateway bị bỏ quên? Câu trả lời phải dựa trên metric thể hiện **kết quả batch**, `up` của gateway và việc series cũ có thể còn lưu trong gateway.

## 9. Kiểm soát rủi ro khi đưa vào production

- **Chất lượng nhãn:** dùng nhãn có tập giá trị hữu hạn (ví dụ `service`, `environment`, `method`, `status`), tránh gắn trực tiếp `request_id`, `user_id`, timestamp hoặc đường dẫn URL chứa ID. Mỗi tổ hợp nhãn mới tạo thêm series; cardinality cao gây tốn RAM, CPU, dung lượng TSDB và có thể làm truy vấn PromQL chậm.
- **Giới hạn scrape:** theo dõi số sample, thời gian scrape và tỷ lệ thất bại; cân nhắc `sample_limit`, `label_limit` và relabeling theo nhu cầu. Nếu một scrape vượt giới hạn sau metric relabeling, **cả scrape có thể bị coi là thất bại**, nên phải thử cấu hình và quan sát `up`.
- **Phân biệt hai bước relabel:** `relabel_configs` chạy ở **mức target trước scrape**; `metric_relabel_configs` xử lý **mức sample trước ingestion** và không áp dụng cho những chuỗi tự sinh như `up`. Không dùng metric relabeling để cố giữ hay loại target.
- **Bảo vệ endpoint:** chỉ mở `/metrics` cho các mạng được phép, bảo vệ endpoint có thông tin nhạy cảm bằng TLS/auth/network policy; quản lý quyền đẩy/xóa trên Pushgateway vì người gửi có thể ghi đè kết quả batch.
- **Mức tin cậy của quan sát:** metrics là dữ liệu lấy mẫu; chúng rất tốt để đánh giá xu hướng, cảnh báo và SLO, nhưng không phù hợp để làm nguồn đếm tuyệt đối cho thanh toán hoặc audit yêu cầu không mất sự kiện.
- **Định nghĩa alert đúng:** kết hợp `up`, kỳ vọng về số target, mức trễ của lần batch thành công và thời gian ổn định (`for`) phù hợp để giảm cảnh báo giả. Với dashboard, ghi chú ý nghĩa của dữ liệu push lâu ngày không được cập nhật.

## 10. Tài liệu tham khảo chính thức

- [Prometheus — Overview and architecture](https://prometheus.io/docs/introduction/overview/): mô hình pull, thành phần và nơi lưu metrics.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `static_configs`, relabeling, `honor_labels`, giới hạn scrape.
- [Prometheus — Frequently asked questions](https://prometheus.io/docs/introduction/faq/): lý do dùng pull.
- [Prometheus — When to use the Pushgateway](https://prometheus.io/docs/practices/pushing/): trường hợp nên dùng, nhãn và các vấn đề về vòng đời series.
- [Prometheus — Pushing metrics](https://prometheus.io/docs/instrumenting/pushing/): đưa số liệu batch vào Pushgateway.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): các endpoint receiver.
- [Prometheus — Using Prometheus as your OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): OTLP HTTP receiver và cách kích hoạt.

**Ghi nhớ:** Luồng chuẩn của Prometheus là **tìm target → HTTP scrape → gắn nhãn/lưu TSDB → PromQL/rules/Grafana**. Khi nguồn sống quá ngắn, Pushgateway giữ lại trạng thái để Prometheus tiếp tục scrape; với OTLP hoặc remote write, hãy nhận diện chính xác ai gửi, ai nhận và ai chịu trách nhiệm vòng đời time series.
